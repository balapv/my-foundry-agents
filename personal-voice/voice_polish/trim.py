"""Non-destructive post-assembly trimming of an assembled review video.

A cut list (JSON) names frame-aligned intervals to remove from an assembled MP4. Video and audio
are cut at the same frame boundaries, so everything after a cut shifts by exactly the same amount.

Because keyframes in assembled screen recordings are seconds apart, stream-copy cuts cannot land
on arbitrary frames. The retained frames are therefore re-encoded once (libx264, high quality) and
the retained audio is sliced sample-exactly from the decoded track and re-encoded as AAC.

Safety rules enforced before anything is written:

* cuts are frame-aligned, ordered, non-overlapping and inside the video;
* no cut touches a placed narration clip (so no speech can be truncated or separated from the
  visual it was placed against) or a protected range from the cut list;
* the removed audio is digitally silent in the input.

The input video is never modified; the output is validated before it replaces the output path,
and ``trim-report.json`` / ``.md`` are written either way.
"""

from __future__ import annotations

import functools
import json
import math
import re
import shutil
import subprocess
import tempfile
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Callable

import numpy as np

from .artifacts import sha256_file
from .assembly import (
    DEFAULT_AUDIO_BITRATE,
    FAILED,
    READY,
    REVIEW_STATUS,
    SILENCE_EDGE_MARGIN_MS,
    SILENCE_MAX_DBFS,
    Check,
    _media_dict,
    _now,
    _read_f32,
    _rms_dbfs,
    _same_file,
    _write_atomic,
    write_float_wav,
)
from .ffmpeg import _QUIET, FFmpegBackend, FFmpegError, FFmpegNotFoundError, _p, decode_audio_command, locate_tools, run
from .manifest import format_timestamp

TRIM_JSON = "trim-report.json"
TRIM_MD = "trim-report.md"
DEFAULT_CRF = 16
DEFAULT_PRESET = "slow"
FRAME_ALIGN_TOLERANCE = 0.05  # fraction of a frame allowed for 3-decimal second values
MIN_RETAINED_PAUSE_SECONDS = 0.5
MIN_FRAME_PSNR_DB = 35.0
MAX_SYNC_LAG_SECONDS = 0.001
MIN_SEGMENT_CORRELATION = 0.9
REMOVED_AUDIO_MAX_PEAK = 1e-6
JOIN_WARNING_FRACTION = 0.01
INSPECT_SIZE = (320, 180)
INSPECT_PIXEL_THRESHOLD = 6

Log = Callable[[str], None]


class TrimError(ValueError):
    """The cut list is invalid or unsafe for the given video."""


@dataclass(frozen=True)
class Cut:
    id: str
    original_start: float
    original_end: float
    remove_start: float
    remove_end: float
    reason: str
    note: str = ""


@dataclass(frozen=True)
class Protected:
    start: float
    end: float
    reason: str


@dataclass(frozen=True)
class CutList:
    project: str
    input_video: str
    output_video: str
    assembly_report: str
    fps: int
    cuts: list[Cut]
    protected: list[Protected] = field(default_factory=list)
    checkpoints: list[dict] = field(default_factory=list)
    expected_input_duration: float | None = None
    expected_output_duration: float | None = None
    source: Path | None = None


@dataclass(frozen=True)
class PlannedCut:
    cut: Cut
    start_frame: int  # first removed frame
    end_frame: int  # first retained frame after the cut (exclusive end)
    shift_before: float
    fps: int

    @property
    def frames(self) -> int:
        return self.end_frame - self.start_frame

    @property
    def removed_seconds(self) -> float:
        return self.frames / self.fps

    @property
    def shift_after(self) -> float:
        return self.shift_before + self.removed_seconds

    @property
    def output_time(self) -> float:
        """Where the join lands in the trimmed video."""
        return self.start_frame / self.fps - self.shift_before


@dataclass(frozen=True)
class SegmentSpan:
    id: str
    start: float  # placed clip start
    clip_end: float  # placed clip end (start + full WAV duration after padding trim)
    speech_start: float
    speech_end: float
    start_sample: int
    end_sample: int


@dataclass
class TrimResult:
    status: str
    output: Path | None
    report: dict
    json_report: Path
    md_report: Path
    checks: list[Check] = field(default_factory=list)


# --- cut list -----------------------------------------------------------------------------------


def _number(raw: dict, key: str, where: str) -> float:
    value = raw.get(key)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise TrimError(f"{where}: '{key}' must be a number of seconds")
    return float(value)


def parse_cut_list(data: object, source: Path | None = None) -> CutList:
    if not isinstance(data, dict):
        raise TrimError("cut list must be a JSON object")
    for key in ("project", "input_video", "output_video", "assembly_report"):
        if not isinstance(data.get(key), str) or not data[key].strip():
            raise TrimError(f"cut list needs a non-empty '{key}'")
    fps = data.get("fps")
    if isinstance(fps, bool) or not isinstance(fps, int) or fps <= 0:
        raise TrimError("cut list 'fps' must be a positive integer (constant-frame-rate input)")
    raw_cuts = data.get("cuts")
    if not isinstance(raw_cuts, list) or not raw_cuts:
        raise TrimError("cut list needs a non-empty 'cuts' array")
    cuts = []
    for i, raw in enumerate(raw_cuts):
        where = f"cuts[{i}]"
        if not isinstance(raw, dict):
            raise TrimError(f"{where} must be an object")
        original = raw.get("original_range")
        if not (isinstance(original, list) and len(original) == 2):
            raise TrimError(f"{where}: 'original_range' must be [start, end]")
        if not isinstance(raw.get("reason"), str) or not raw["reason"].strip():
            raise TrimError(f"{where}: 'reason' is required")
        cuts.append(
            Cut(
                id=str(raw.get("id") or f"cut-{i + 1}"),
                original_start=_number({"v": original[0]}, "v", f"{where}.original_range"),
                original_end=_number({"v": original[1]}, "v", f"{where}.original_range"),
                remove_start=_number(raw, "remove_start", where),
                remove_end=_number(raw, "remove_end", where),
                reason=raw["reason"].strip(),
                note=str(raw.get("note") or ""),
            )
        )
    protected = []
    for i, raw in enumerate(data.get("protected") or []):
        if not isinstance(raw, dict):
            raise TrimError(f"protected[{i}] must be an object")
        protected.append(Protected(_number(raw, "start", f"protected[{i}]"), _number(raw, "end", f"protected[{i}]"), str(raw.get("reason") or "")))
    checkpoints = data.get("checkpoints") or []
    if not isinstance(checkpoints, list) or not all(isinstance(c, dict) and isinstance(c.get("segments"), list) for c in checkpoints):
        raise TrimError("'checkpoints' must be a list of {label, segments: [...]} objects")
    expected = {k: _number(data, k, "cut list") if data.get(k) is not None else None for k in ("expected_input_duration", "expected_output_duration")}
    return CutList(
        project=data["project"], input_video=data["input_video"], output_video=data["output_video"],
        assembly_report=data["assembly_report"], fps=fps, cuts=cuts, protected=protected,
        checkpoints=checkpoints, source=source, **expected,
    )  # fmt: skip


def load_cut_list(path: str | Path) -> CutList:
    path = Path(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise TrimError(f"cut list not found: {path}") from exc
    except ValueError as exc:
        raise TrimError(f"cut list is not valid JSON: {exc}") from exc
    return parse_cut_list(data, path)


def _frame(seconds: float, fps: int, label: str) -> int:
    exact = seconds * fps
    frame = round(exact)
    if abs(exact - frame) > FRAME_ALIGN_TOLERANCE:
        raise TrimError(f"{label} {seconds:.3f}s is not on a frame boundary at {fps} fps")
    return frame


def plan_cuts(cuts: list[Cut], fps: int, total_frames: int) -> list[PlannedCut]:
    """Convert cuts to frame ranges with cumulative shifts; reject unaligned, overlapping or out-of-range cuts."""
    planned: list[PlannedCut] = []
    shift = 0.0
    previous_end = 0
    for cut in sorted(cuts, key=lambda c: c.remove_start):
        start = _frame(cut.remove_start, fps, f"{cut.id} remove_start")
        end = _frame(cut.remove_end, fps, f"{cut.id} remove_end")
        if end <= start:
            raise TrimError(f"{cut.id}: remove_end must be after remove_start")
        if start < previous_end:
            raise TrimError(f"{cut.id} overlaps the previous cut")
        if start < 1 or end > total_frames:
            raise TrimError(f"{cut.id} must start after the first frame and end within the video ({total_frames} frames)")
        if start == 0 and end == total_frames:
            raise TrimError(f"{cut.id} would remove the whole video")
        planned.append(PlannedCut(cut, start, end, shift, fps))
        shift += (end - start) / fps
        previous_end = end
    return planned


def map_time(seconds: float, plan: list[PlannedCut]) -> float | None:
    """Map an input time to the trimmed timeline; ``None`` if it falls inside a removed interval."""
    shift = 0.0
    for p in plan:
        start, end = p.start_frame / p.fps, p.end_frame / p.fps
        if seconds < start:
            break
        if seconds < end:
            return None
        shift = p.shift_after
    return seconds - shift


def kept_frame_ranges(plan: list[PlannedCut], total_frames: int) -> list[tuple[int, int]]:
    ranges, cursor = [], 0
    for p in plan:
        if p.start_frame > cursor:
            ranges.append((cursor, p.start_frame))
        cursor = p.end_frame
    if cursor < total_frames:
        ranges.append((cursor, total_frames))
    return ranges


def select_expression(plan: list[PlannedCut]) -> str:
    """FFmpeg ``select`` expression keeping every frame outside the removed (inclusive) frame ranges."""
    removed = "+".join(f"between(n,{p.start_frame},{p.end_frame - 1})" for p in plan)
    return f"not({removed})"


def segment_spans(assembly_report: dict) -> list[SegmentSpan]:
    rate = ((assembly_report.get("output") or {}).get("audio") or {}).get("sample_rate") or 48000
    spans = []
    for row in assembly_report.get("segments") or []:
        samples = row.get("placed_samples")
        if row.get("type") != "narration" or not samples:
            continue
        start = samples[0] / rate
        lead = row.get("leading_silence") or 0.0
        spans.append(
            SegmentSpan(
                id=row["id"], start=start, clip_end=samples[1] / rate,
                speech_start=start + lead, speech_end=start + (row.get("speech_end") or row.get("clip_seconds") or 0.0),
                start_sample=int(samples[0]), end_sample=int(samples[1]),
            )
        )  # fmt: skip
    return sorted(spans, key=lambda s: s.start)


def check_plan(plan: list[PlannedCut], spans: list[SegmentSpan], protected: list[Protected], video_end: float) -> tuple[list[Check], list[dict]]:
    """Hard safety checks of the planned cuts against placed narration and protected ranges."""
    checks: list[Check] = []
    rows = []
    overlaps, pauses, guarded = [], [], []
    for p in plan:
        start, end = p.start_frame / p.fps, p.end_frame / p.fps
        hit = [s.id for s in spans if s.start < end and s.clip_end > start]
        if hit:
            overlaps.append(f"{p.cut.id} overlaps {', '.join(hit)}")
        before = [s for s in spans if s.clip_end <= start]
        after = [s for s in spans if s.start >= end]
        prev, nxt = (before[-1] if before else None), (after[0] if after else None)
        pause_before = start - prev.speech_end if prev else start
        pause_after = (nxt.speech_start - end) if nxt else (video_end - end)
        retained = pause_before + pause_after
        if retained < MIN_RETAINED_PAUSE_SECONDS:
            pauses.append(f"{p.cut.id} keeps only {retained:.3f}s of pause")
        for r in protected:
            if r.start < end and r.end > start:
                guarded.append(f"{p.cut.id} overlaps protected {r.start:.3f}-{r.end:.3f} ({r.reason})")
        rows.append(
            {
                "id": p.cut.id,
                "reason": p.cut.reason,
                "note": p.cut.note,
                "original_range": [p.cut.original_start, p.cut.original_end],
                "original_range_seconds": round(p.cut.original_end - p.cut.original_start, 3),
                "removed": [round(start, 3), round(end, 3)],
                "removed_frames": [p.start_frame, p.end_frame - 1],
                "removed_frame_count": p.frames,
                "removed_seconds": round(p.removed_seconds, 3),
                "previous_segment": prev.id if prev else None,
                "previous_speech_end": round(prev.speech_end, 3) if prev else None,
                "previous_clip_end": round(prev.clip_end, 3) if prev else None,
                "next_segment": nxt.id if nxt else None,
                "next_segment_start": round(nxt.start, 3) if nxt else None,
                "next_speech_start": round(nxt.speech_start, 3) if nxt else None,
                "retained_before_seconds": round(pause_before, 3),
                "retained_after_seconds": round(pause_after, 3),
                "retained_pause_seconds": round(retained, 3),
                "retained_pause_end_of_video": nxt is None,
                "cumulative_shift_before": round(p.shift_before, 3),
                "cumulative_shift_after": round(p.shift_after, 3),
                "output_boundary": round(p.output_time, 3),
                "output_boundary_timestamp": format_timestamp(round(p.output_time * 1000)),
            }
        )
    checks.append(Check("No cut touches a placed narration clip (no speech truncated)", not overlaps, "; ".join(overlaps) or f"{len(plan)} cuts, {len(spans)} clips"))
    checks.append(Check("No cut touches a protected range", not guarded, "; ".join(guarded) or f"{len(protected)} protected ranges"))
    checks.append(Check(f"Every cut retains at least {MIN_RETAINED_PAUSE_SECONDS:.1f}s of natural pause", not pauses, "; ".join(pauses) or ", ".join(f"{r['id']} {r['retained_pause_seconds']:.3f}s" for r in rows)))
    return checks, rows


def expected_duration_checks(cut_list: CutList, input_frames: int, output_frames: int, fps: int) -> list[Check]:
    """Optional cut-list expectations: the input and planned output durations, each within half a frame."""
    checks = []
    for label, expected, frames in (
        ("Input duration matches the cut list", cut_list.expected_input_duration, input_frames),
        ("Planned output duration matches the cut list", cut_list.expected_output_duration, output_frames),
    ):
        if expected is not None:
            actual = frames / fps
            checks.append(Check(label, abs(actual - expected) <= 0.5 / fps, f"{actual:.3f}s vs expected {expected:.3f}s"))
    return checks


def segment_mapping(spans: list[SegmentSpan], plan: list[PlannedCut]) -> list[dict]:
    rows = []
    for s in spans:
        new_start, new_end = map_time(s.start, plan), map_time(s.clip_end - 1e-9, plan)
        rows.append(
            {
                "id": s.id,
                "original_start": round(s.start, 3),
                "original_start_timestamp": format_timestamp(round(s.start * 1000)),
                "new_start": None if new_start is None else round(new_start, 3),
                "new_start_timestamp": None if new_start is None else format_timestamp(round(new_start * 1000)),
                "shift": None if new_start is None else round(s.start - new_start, 3),
                "new_speech_start": None if new_start is None else round(new_start + s.speech_start - s.start, 3),
                "new_speech_end": None if new_start is None else round(new_start + s.speech_end - s.start, 3),
                "clip_intact": new_start is not None and new_end is not None and abs((s.start - new_start) - (s.clip_end - 1e-9 - new_end)) < 1e-6,
            }
        )
    return rows


# --- media helpers ------------------------------------------------------------------------------


def encode_command(
    ffmpeg: Path, video: Path, audio: Path, dst: Path, *, select: str, fps: int, crf: int, preset: str, audio_bitrate: str,
    sample_rate: int, channels: int,
) -> list[str]:
    """Re-encode the retained frames (frame-indexed select, contiguous CFR timestamps) and mux the cut audio."""
    cmd = [
        str(ffmpeg), *_QUIET, "-y", "-i", _p(video), "-i", _p(audio),
        "-map", "0:v:0", "-map", "1:a:0",
        "-vf", f"select='{select}',setpts=N/{fps}/TB",
        "-fps_mode", "cfr", "-r", str(fps),
        "-c:v", "libx264", "-profile:v", "main", "-preset", preset, "-crf", str(crf), "-pix_fmt", "yuv420p",
        "-color_range", "tv", "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709",
        "-c:a", "aac", "-b:a", audio_bitrate, "-ar", str(sample_rate), "-ac", str(channels),
        "-map_metadata", "0", "-movflags", "+faststart",
        "-f", "mp4", _p(dst),
    ]  # fmt: skip
    return cmd


def _inspect_frames(ffmpeg: Path, video: Path, frames: list[int], dst: Path) -> np.ndarray:
    """Decode the given frame indexes as small grayscale images (in index order)."""
    w, h = INSPECT_SIZE
    expr = "+".join(f"eq(n,{n})" for n in frames) if len(frames) < 50 else None
    if expr is None:
        ranges, start, prev = [], frames[0], frames[0]
        for n in frames[1:]:
            if n != prev + 1:
                ranges.append((start, prev))
                start = n
            prev = n
        ranges.append((start, prev))
        expr = "+".join(f"between(n,{a},{b})" for a, b in ranges)
    run([
        str(ffmpeg), *_QUIET, "-y", "-i", _p(video), "-map", "0:v:0",
        "-vf", f"select='{expr}',scale={w}:{h}:flags=area,format=gray", "-fps_mode", "passthrough",
        "-f", "rawvideo", _p(dst),
    ])  # fmt: skip
    data = np.fromfile(dst, dtype=np.uint8)
    count = len(data) // (w * h)
    return data[: count * w * h].reshape(count, h, w)


def _changed_fraction(a: np.ndarray, b: np.ndarray) -> float:
    diff = np.abs(a.astype(np.int16) - b.astype(np.int16))
    return float(np.count_nonzero(diff > INSPECT_PIXEL_THRESHOLD)) / diff.size


def inspect_cuts(ffmpeg: Path, video: Path, plan: list[PlannedCut], total_frames: int, tmp: Path) -> list[dict]:
    """Per cut: how much the removed frames change, and how different the two frames meeting at the join are."""
    wanted = sorted({n for p in plan for n in range(p.start_frame - 1, min(p.end_frame, total_frames - 1) + 1)})
    images = _inspect_frames(ffmpeg, video, wanted, tmp / "inspect.gray")
    if len(images) != len(wanted):
        raise FFmpegError(f"frame inspection decoded {len(images)} of {len(wanted)} frames")
    index = {n: i for i, n in enumerate(wanted)}
    rows = []
    for p in plan:
        prev_frame = p.start_frame - 1
        steps = [_changed_fraction(images[index[n - 1]], images[index[n]]) for n in range(p.start_frame, p.end_frame)]
        changed = [(n, f) for n, f in zip(range(p.start_frame, p.end_frame), steps) if f > 0]
        join = None
        if p.end_frame < total_frames:
            join = _changed_fraction(images[index[prev_frame]], images[index[p.end_frame]])
        rows.append(
            {
                "id": p.cut.id,
                "removed_frames_with_changes": len(changed),
                "removed_max_changed_fraction": round(max(steps) if steps else 0.0, 5),
                "removed_change_times": [round(n / p.fps, 3) for n, _ in changed][:20],
                "join_changed_fraction": None if join is None else round(join, 5),
                "join_frames": [prev_frame, p.end_frame if p.end_frame < total_frames else None],
            }
        )
    return rows


def _psnr_stats(ffmpeg: Path, output: Path, reference: Path, select: str, fps: int, tmp: Path) -> list[float]:
    """Per-frame PSNR of the trimmed video against the expected retained input frames."""
    stats = tmp / "psnr.log"
    graph = f"[1:v]select='{select}',setpts=N/{fps}/TB[ref];[0:v]setpts=N/{fps}/TB[out];[out][ref]psnr=stats_file=psnr.log"
    run(
        [str(ffmpeg), *_QUIET, "-i", _p(output), "-i", _p(reference), "-filter_complex", graph, "-f", "null", "-"],
        runner=functools.partial(subprocess.run, cwd=str(tmp)),
    )
    values = []
    for line in stats.read_text(encoding="utf-8").splitlines():
        m = re.search(r"psnr_avg:(\S+)", line)
        if m:
            values.append(math.inf if m.group(1) == "inf" else float(m.group(1)))
    return values


def _lag_and_correlation(reference: np.ndarray, actual: np.ndarray, search: int) -> tuple[int, float | None]:
    """Best lag (samples, positive = later in ``actual``) of ``reference`` inside ``actual`` padded by ``search``."""
    n = len(reference) + len(actual)
    nfft = 1 << (n - 1).bit_length()
    cc = np.fft.irfft(np.fft.rfft(actual, nfft) * np.conj(np.fft.rfft(reference, nfft)), nfft)[: len(actual) - len(reference) + 1]
    lag = int(np.argmax(cc)) - search
    seg = actual[search + lag : search + lag + len(reference)]
    denom = math.sqrt(float(np.dot(reference, reference)) * float(np.dot(seg, seg)))
    return lag, (None if denom == 0 else round(float(np.dot(reference, seg)) / denom, 4))


# --- run ----------------------------------------------------------------------------------------


def trim(
    cut_list: CutList,
    *,
    input_video: Path,
    output: Path,
    assembly_report: Path,
    out_dir: Path,
    ffmpeg: str | None = None,
    crf: int = DEFAULT_CRF,
    preset: str = DEFAULT_PRESET,
    audio_bitrate: str = DEFAULT_AUDIO_BITRATE,
    debug: bool = False,
    log: Log = lambda _m: None,
) -> TrimResult:
    checks: list[Check] = []
    warnings: list[str] = []
    errors: list[str] = []
    ctx: dict = {"cut_list": cut_list, "input": input_video, "output": output, "crf": crf, "preset": preset, "audio_bitrate": audio_bitrate}
    tmp: Path | None = None

    def finish(status: str, final: Path | None = None) -> TrimResult:
        if tmp is not None and not debug:
            shutil.rmtree(tmp, ignore_errors=True)
        report = build_trim_report(ctx, status, checks, warnings, errors, final)
        out_dir.mkdir(parents=True, exist_ok=True)
        json_path, md_path = out_dir / TRIM_JSON, out_dir / TRIM_MD
        _write_atomic(json_path, json.dumps(report, indent=2) + "\n")
        _write_atomic(md_path, render_trim_markdown(report))
        return TrimResult(status, final, report, json_path, md_path, checks)

    def fail(message: str) -> TrimResult:
        errors.append(message)
        return finish(FAILED)

    if _same_file(input_video, output):
        return fail("Output path is the input video; refusing to overwrite it")
    if not input_video.is_file():
        return fail(f"Input video not found: {input_video}")
    try:
        assembly = json.loads(assembly_report.read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        return fail(f"Assembly report unreadable: {exc}")
    if assembly.get("status") != READY:
        return fail(f"Assembly report status is {assembly.get('status')}, not READY")
    if not _same_file(Path(assembly.get("output_video") or ""), input_video):
        return fail("Assembly report does not describe the input video")

    log("Hashing input video")
    ctx["input_sha256_before"] = sha256_file(input_video)
    try:
        tools = locate_tools(ffmpeg)
        backend = FFmpegBackend(tools)
        info = backend.probe(input_video)
        ctx["input_media"] = info
        v, a = info.video, info.audio
        fps = cut_list.fps
        if v is None or a is None:
            return fail("Input must have a video and an audio stream")
        if v.r_frame_rate != f"{fps}/1" or v.avg_frame_rate != f"{fps}/1" or not v.nb_frames:
            return fail(f"Input must be constant {fps} fps with a frame count (got {v.r_frame_rate}/{v.avg_frame_rate}, {v.nb_frames} frames)")
        total = v.nb_frames
        packets = sorted(backend.video_packet_times(input_video))
        cfr = len(packets) == total and all(abs((b[0] - a_[0]) - 1 / fps) < 1e-4 for a_, b in zip(packets, packets[1:]))
        checks.append(Check("Input video is constant frame rate (evenly spaced, one packet per frame)", cfr, f"{len(packets)} packets, {total} frames"))
        if not cfr:
            return fail("Input video timestamps are not evenly spaced")
        rate, channels = a.sample_rate, a.channels
        if rate % fps:
            return fail(f"Audio rate {rate} is not a whole number of samples per frame at {fps} fps")
        spf = rate // fps
        ctx.update(fps=fps, total_frames=total, sample_rate=rate, channels=channels)
        video_end = total / fps

        plan = plan_cuts(cut_list.cuts, fps, total)
        spans = segment_spans(assembly)
        plan_checks, cut_rows = check_plan(plan, spans, cut_list.protected, video_end)
        plan_checks += expected_duration_checks(cut_list, total, total - sum(p.frames for p in plan), fps)
        checks.extend(plan_checks)
        mapping = segment_mapping(spans, plan)
        broken = [m["id"] for m in mapping if not m["clip_intact"]]
        plan_checks.append(Check("Every narration clip shifts together with the video under it (starts on its original visual)",
                                 not broken, ", ".join(broken) or f"{len(mapping)} clips"))  # fmt: skip
        checks.append(plan_checks[-1])
        ctx.update(plan=plan, cut_rows=cut_rows, mapping=mapping, spans=spans)
        if not all(c.passed for c in plan_checks):
            return fail("Cut plan is unsafe; nothing was written")

        output.parent.mkdir(parents=True, exist_ok=True)
        tmp = Path(tempfile.mkdtemp(prefix=".trim-", dir=output.parent))
        log("Decoding input audio")
        decoded = tmp / "input.f32"
        run(decode_audio_command(tools.ffmpeg, input_video, decoded, sample_rate=rate, channels=channels))
        audio = _read_f32(decoded, channels)
        if len(audio) < total * spf:
            audio = np.vstack([audio, np.zeros((total * spf - len(audio), channels), dtype=np.float32)])
        audio = audio[: total * spf]

        peaks = []
        for p, row in zip(plan, cut_rows):
            peak = float(np.max(np.abs(audio[p.start_frame * spf : p.end_frame * spf]))) if p.frames else 0.0
            row["removed_audio_peak"] = peak
            peaks.append(peak)
        silent = all(pk <= REMOVED_AUDIO_MAX_PEAK for pk in peaks)
        checks.append(Check("Removed audio is digitally silent in the input", silent, ", ".join(f"{r['id']} peak {r['removed_audio_peak']:.2e}" for r in cut_rows)))
        if not silent:
            return fail("A cut would remove audible audio")

        log("Inspecting frames at each cut")
        inspection = inspect_cuts(tools.ffmpeg, input_video, plan, total, tmp)
        ctx["inspection"] = inspection
        for row in inspection:
            if row["join_changed_fraction"] and row["join_changed_fraction"] > JOIN_WARNING_FRACTION:
                warnings.append(f"{row['id']}: visible jump at the join ({row['join_changed_fraction'] * 100:.2f}% of pixels change)")

        keep = kept_frame_ranges(plan, total)
        kept_audio = np.concatenate([audio[s * spf : e * spf] for s, e in keep])
        out_frames = sum(e - s for s, e in keep)
        ctx.update(kept_ranges=keep, expected_frames=out_frames, expected_duration=out_frames / fps)
        wav = write_float_wav(tmp / "trimmed.wav", kept_audio, rate)
        select = select_expression(plan)
        log(f"Re-encoding {out_frames} retained frames (libx264 crf {crf}, preset {preset}) and muxing AAC {audio_bitrate}")
        staged = tmp / "trimmed.mp4"
        run(encode_command(
            tools.ffmpeg, input_video, wav, staged, select=select, fps=fps, crf=crf, preset=preset,
            audio_bitrate=audio_bitrate, sample_rate=rate, channels=channels,
        ))  # fmt: skip
        del kept_audio

        log("Validating trimmed video")
        ok = _validate_output(tools.ffmpeg, backend, staged, input_video, ctx, select, audio, spf, checks, warnings, tmp)
        ctx["input_sha256_after"] = sha256_file(input_video)
        unchanged = ctx["input_sha256_after"] == ctx["input_sha256_before"]
        checks.append(Check("Input video unchanged (SHA-256)", unchanged, ctx["input_sha256_after"]))
        if not (ok and unchanged):
            return fail("Trimmed video failed validation; output not written")
        shutil.move(str(staged), str(output))
        ctx["output_media"] = backend.probe(output)
        ctx["output_sha256"] = sha256_file(output)
        return finish(READY, output)
    except (TrimError, FFmpegNotFoundError, FFmpegError, OSError) as exc:
        return fail(str(exc))


def _validate_output(
    ffmpeg: Path, backend: FFmpegBackend, staged: Path, input_video: Path, ctx: dict, select: str,
    input_audio: np.ndarray, spf: int, checks: list[Check], warnings: list[str], tmp: Path,
) -> bool:  # fmt: skip
    fps, rate, channels = ctx["fps"], ctx["sample_rate"], ctx["channels"]
    frames, duration = ctx["expected_frames"], ctx["expected_duration"]
    src = ctx["input_media"].video
    info = backend.probe(staged)
    ctx["staged_media"] = info
    v, a = info.video, info.audio
    start = len(checks)
    checks.append(Check("Output has one video and one audio stream", v is not None and a is not None))
    if v is None or a is None:
        return False
    checks.append(Check(f"Frame count = input minus removed ({frames})", v.nb_frames == frames, f"{v.nb_frames} frames"))
    checks.append(Check("Resolution, pixel format and frame rate match input",
                        (v.width, v.height, v.pix_fmt, v.r_frame_rate, v.avg_frame_rate) == (src.width, src.height, src.pix_fmt, src.r_frame_rate, src.avg_frame_rate),
                        f"{v.width}x{v.height} {v.pix_fmt} {v.r_frame_rate}"))  # fmt: skip
    vdur = v.duration or 0.0
    checks.append(Check("Video duration matches expected", abs(vdur - duration) <= 1 / fps / 2, f"{vdur:.3f}s vs {duration:.3f}s"))
    checks.append(Check("Audio is AAC at input rate and channels", (a.codec, a.sample_rate, a.channels) == ("aac", rate, channels), f"{a.codec} {a.sample_rate} Hz {a.channels} ch"))
    adur = a.duration or 0.0
    checks.append(Check("Audio duration matches video (within one AAC frame)", abs(adur - vdur) <= 1024 / rate + 1e-3, f"{adur:.3f}s vs {vdur:.3f}s"))

    packets = sorted(backend.video_packet_times(staged))
    steps = [round(b[0] - a_[0], 6) for a_, b in zip(packets, packets[1:])]
    even = len(packets) == frames and packets[0][0] == 0 and all(abs(s - 1 / fps) < 1e-4 for s in steps)
    checks.append(Check("Output timestamps contiguous: no gaps, duplicates or drift", even, f"{len(packets)} packets, first {packets[0][0] if packets else None}, steps {min(steps) if steps else 0:.6f}-{max(steps) if steps else 0:.6f}s"))

    psnr = _psnr_stats(ffmpeg, staged, input_video, select, fps, tmp)
    finite = [p for p in psnr if math.isfinite(p)]
    low = min(finite) if finite else math.inf
    ctx["psnr"] = {"frames": len(psnr), "min_db": None if not finite else round(low, 2), "mean_db": None if not finite else round(sum(finite) / len(finite), 2)}
    boundary_psnr = {}
    for p in ctx["plan"]:
        out_index = round(p.output_time * fps)
        if out_index < len(psnr):
            boundary_psnr[p.cut.id] = [None if not math.isfinite(x) else round(x, 2) for x in psnr[max(0, out_index - 1) : out_index + 1]]
    ctx["psnr"]["at_joins"] = boundary_psnr
    checks.append(Check(f"Every output frame matches the intended input frame (PSNR >= {MIN_FRAME_PSNR_DB:.0f} dB)",
                        len(psnr) == frames and low >= MIN_FRAME_PSNR_DB, f"{len(psnr)} frames, min {low:.2f} dB, mean {ctx['psnr']['mean_db']} dB"))  # fmt: skip

    decoded = tmp / "output.f32"
    run(decode_audio_command(ffmpeg, staged, decoded, sample_rate=rate, channels=channels))
    out = _read_f32(decoded, channels)
    out_mono = out.mean(axis=1).astype(np.float64)
    del out
    in_mono = input_audio.mean(axis=1).astype(np.float64)
    search = int(round(0.05 * rate))
    rows, bad_sync, bad_corr, missing, placed = [], [], [], [], []
    for span, m in zip(ctx["spans"], ctx["mapping"]):
        shift_frames = sum(p.frames for p in ctx["plan"] if p.end_frame * spf <= span.start_sample)
        new0 = span.start_sample - shift_frames * spf
        length = span.end_sample - span.start_sample
        placed.append((new0, new0 + length))
        ref = in_mono[span.start_sample : span.end_sample]  # the clip as placed in the untrimmed input
        act = np.zeros(length + 2 * search)
        lo, hi = max(0, new0 - search), min(len(out_mono), new0 + length + search)
        act[lo - (new0 - search) : hi - (new0 - search)] = out_mono[lo:hi]
        lag, corr = _lag_and_correlation(ref, act, search)
        level = _rms_dbfs(out_mono[new0 : new0 + length])
        rows.append({"id": span.id, "lag_ms": round(lag / rate * 1000, 3), "correlation": corr, "rms_dbfs": level})
        m.update(sync_lag_ms=round(lag / rate * 1000, 3), output_correlation=corr, output_rms_dbfs=level)
        if abs(lag) > MAX_SYNC_LAG_SECONDS * rate:
            bad_sync.append(f"{span.id} {lag / rate * 1000:+.2f} ms")
        if corr is None or corr < MIN_SEGMENT_CORRELATION:
            bad_corr.append(f"{span.id} {corr}")
        if level is None or level < -45:
            missing.append(span.id)
    lags = [abs(r["lag_ms"]) for r in rows]
    corrs = [r["correlation"] for r in rows if r["correlation"] is not None]
    checks.append(Check(f"Audio/video sync: every narration clip within {MAX_SYNC_LAG_SECONDS * 1000:.0f} ms of its mapped time",
                        not bad_sync, "; ".join(bad_sync) or f"max |lag| {max(lags) if lags else 0:.3f} ms over {len(rows)} clips"))  # fmt: skip
    checks.append(Check(f"Every narration clip present and intact (correlation >= {MIN_SEGMENT_CORRELATION})",
                        not bad_corr and not missing, "; ".join(bad_corr + [f"{i} silent" for i in missing]) or f"min correlation {min(corrs):.4f}"))  # fmt: skip

    margin = int(rate * SILENCE_EDGE_MARGIN_MS / 1000)
    gaps, loud = [], []
    edges = [0] + [x for pair in placed for x in pair] + [len(out_mono)]
    for i in range(0, len(edges) - 1, 2):
        g0, g1 = edges[i] + (margin if i else 0), edges[i + 1] - margin
        if g1 - g0 <= rate // 10:
            continue
        level = _rms_dbfs(out_mono[g0:g1])
        peak = float(np.max(np.abs(out_mono[g0:g1])))
        gaps.append({"start": round(g0 / rate, 3), "end": round(g1 / rate, 3), "rms_dbfs": level, "peak": peak})
        if level is not None and level > SILENCE_MAX_DBFS:
            loud.append(f"{g0 / rate:.3f}-{g1 / rate:.3f}s {level} dBFS")
    ctx["retained_silence"] = gaps
    digital = sum(1 for g in gaps if g["peak"] == 0.0)
    checks.append(Check(f"Retained silence stays silent (RMS <= {SILENCE_MAX_DBFS:.0f} dBFS, {SILENCE_EDGE_MARGIN_MS} ms edge margin)",
                        not loud, "; ".join(loud) or f"{len(gaps)} gaps, {digital} digitally zero"))  # fmt: skip
    total_seconds = sum(g["end"] - g["start"] for g in gaps)
    ctx["retained_silence_seconds"] = round(total_seconds, 3)
    return all(c.passed for c in checks[start:])


# --- reports ------------------------------------------------------------------------------------


def _checkpoints(cut_list: CutList, mapping: list[dict]) -> list[dict]:
    by_id = {m["id"]: m for m in mapping}
    rows = []
    for cp in cut_list.checkpoints:
        segs = [by_id[s] for s in cp["segments"] if s in by_id]
        rows.append(
            {
                "label": cp.get("label", ""),
                "segments": [
                    {"id": s["id"], "original": s["original_start_timestamp"], "new": s["new_start_timestamp"], "new_seconds": s["new_start"]}
                    for s in segs
                ],
            }
        )
    return rows


def build_trim_report(ctx: dict, status: str, checks: list[Check], warnings: list[str], errors: list[str], final: Path | None) -> dict:
    cl: CutList = ctx["cut_list"]
    plan: list[PlannedCut] = ctx.get("plan") or []
    removed = sum(p.removed_seconds for p in plan)
    total = ctx.get("total_frames")
    fps = ctx.get("fps") or cl.fps
    inspection = {r["id"]: r for r in ctx.get("inspection") or []}
    cuts = []
    for row in ctx.get("cut_rows") or []:
        cuts.append({**row, "inspection": inspection.get(row["id"])})
    return {
        "project": cl.project,
        "cut_list": str(cl.source) if cl.source else None,
        "generated_at": _now(),
        "status": status,
        "review_status": REVIEW_STATUS if status == READY else None,
        "input_video": str(ctx["input"]),
        "input_sha256_before": ctx.get("input_sha256_before"),
        "input_sha256_after": ctx.get("input_sha256_after"),
        "output_video": str(final) if final else None,
        "intended_output_video": str(ctx["output"]),
        "output_sha256": ctx.get("output_sha256"),
        "encoding": {
            "video": f"re-encoded: libx264 main, crf {ctx['crf']}, preset {ctx['preset']}, yuv420p, constant {fps} fps, bt709",
            "video_stream_copied": False,
            "why_not_stream_copy": "stream copy can only cut on keyframes, which in screen recordings are usually seconds "
            "apart; frame-exact cuts need the retained frames re-encoded, and one full re-encode avoids mixing copied and "
            "re-encoded GOPs.",
            "frame_selection": "frame-index select of the retained frames; timestamps regenerated as N/fps (no drift)",
            "audio": f"retained samples sliced from the decoded input track at the same frame boundaries "
            f"({(ctx.get('sample_rate') or 0) // fps if ctx.get('sample_rate') else '?'} samples per frame) and re-encoded as AAC {ctx['audio_bitrate']} "
            "(second-generation AAC)",
        },
        "summary": {
            "input_frames": total,
            "input_duration": None if total is None else round(total / fps, 3),
            "output_frames": ctx.get("expected_frames"),
            "output_duration": None if ctx.get("expected_frames") is None else round(ctx["expected_frames"] / fps, 3),
            "cuts": len(plan),
            "removed_frames": sum(p.frames for p in plan),
            "removed_seconds": round(removed, 3),
            "narration_segments": len(ctx.get("mapping") or []),
            "retained_silence_seconds": ctx.get("retained_silence_seconds"),
        },
        "cuts": cuts,
        "kept_frame_ranges": ctx.get("kept_ranges"),
        "protected": [asdict(p) for p in cl.protected],
        "segments": ctx.get("mapping") or [],
        "checkpoints": _checkpoints(cl, ctx.get("mapping") or []),
        "psnr": ctx.get("psnr"),
        "retained_silence": ctx.get("retained_silence"),
        "media": {"input": _media_dict(ctx.get("input_media")), "output": _media_dict(ctx.get("output_media") or ctx.get("staged_media"))},
        "validation": [asdict(c) for c in checks],
        "warnings": warnings,
        "errors": errors,
    }


def _ts(seconds: float | None) -> str:
    return "—" if seconds is None else format_timestamp(round(seconds * 1000))


def render_trim_markdown(report: dict) -> str:
    s, enc = report["summary"], report["encoding"]
    lines = [
        f"# Trim report: {report['project']}",
        "",
        f"- Status: **{report['status']}**" + (f" ({report['review_status']})" if report["review_status"] else ""),
        f"- Generated: {report['generated_at']}",
        f"- Input: `{report['input_video']}`",
        f"- Output: `{report['output_video'] or report['intended_output_video']}`",
        f"- Cut list: `{report['cut_list']}`",
        f"- Duration: {_ts(s['input_duration'])} ({s['input_duration']} s, {s['input_frames']} frames) → "
        f"{_ts(s['output_duration'])} ({s['output_duration']} s, {s['output_frames']} frames)",
        f"- Removed: {s['removed_seconds']} s ({s['removed_frames']} frames) in {s['cuts']} cuts",
        f"- Video: {enc['video']} (not stream-copied: {enc['why_not_stream_copy']})",
        f"- Audio: {enc['audio']}",
        "",
        "## Cuts",
        "",
        "| Cut | Original range | Removed (input) | Frames | Removed s | Kept before / after | Shift after | Join in output | Reason |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for c in report["cuts"]:
        after = "end of video" if c["retained_pause_end_of_video"] else f"{c['retained_after_seconds']:.3f}s"
        lines.append(
            f"| {c['id']} | {c['original_range'][0]:.3f}–{c['original_range'][1]:.3f} | {c['removed'][0]:.3f}–{c['removed'][1]:.3f} | "
            f"{c['removed_frames'][0]}–{c['removed_frames'][1]} | {c['removed_seconds']:.3f} | {c['retained_before_seconds']:.3f}s / {after} | "
            f"{c['cumulative_shift_after']:.3f} | {c['output_boundary_timestamp']} ({c['output_boundary']:.3f}) | {c['reason']} |"
        )
    lines += ["", "Kept before = after the previous segment's speech end; kept after = before the next segment's speech start.", ""]
    notes = [c for c in report["cuts"] if c.get("note") or c.get("inspection")]
    if notes:
        lines += ["### Cut inspection", ""]
        for c in notes:
            insp = c.get("inspection") or {}
            join = insp.get("join_changed_fraction")
            lines.append(
                f"- **{c['id']}** ({c['previous_segment']} → {c['next_segment'] or 'end'}): {c.get('note') or ''} "
                f"Removed frames with any change: {insp.get('removed_frames_with_changes', '?')} "
                f"(max {insp.get('removed_max_changed_fraction', 0) * 100:.2f}% of pixels); "
                f"join difference {'n/a (end of video)' if join is None else f'{join * 100:.2f}% of pixels'}."
            )
        lines.append("")
    lines += ["## Human-review checkpoints", "", "| Checkpoint | Segment | Original | Trimmed |", "|---|---|---|---|"]
    for cp in report["checkpoints"]:
        for seg in cp["segments"]:
            lines.append(f"| {cp['label']} | {seg['id']} | {seg['original']} | {seg['new']} |")
    lines += ["", "## Narration mapping", "", "| Segment | Original start | Trimmed start | Shift (s) | Sync lag (ms) | Correlation |", "|---|---|---|---|---|---|"]
    for m in report["segments"]:
        shift = "removed" if m["shift"] is None else f"{m['shift']:.3f}"
        lines.append(
            f"| {m['id']} | {m['original_start_timestamp']} | {m['new_start_timestamp'] or '—'} | {shift} | "
            f"{m.get('sync_lag_ms', '—')} | {m.get('output_correlation', '—')} |"
        )
    lines += ["", "## Validation", ""]
    for c in report["validation"]:
        lines.append(f"- {'PASS' if c['passed'] else 'FAIL'}: {c['name']}" + (f" — {c['detail']}" if c["detail"] else ""))
    if report["psnr"]:
        lines.append(f"- Frame PSNR at joins (frame before, frame at join): {report['psnr'].get('at_joins')}")
    if report["warnings"]:
        lines += ["", "## Warnings", ""] + [f"- {w}" for w in report["warnings"]]
    if report["errors"]:
        lines += ["", "## Errors", ""] + [f"- {e}" for e in report["errors"]]
    lines += ["", f"Input SHA-256 before/after: `{report['input_sha256_before']}` / `{report['input_sha256_after']}`", ""]
    return "\n".join(lines)
