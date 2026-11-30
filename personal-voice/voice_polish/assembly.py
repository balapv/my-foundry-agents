"""Phase 4: assemble the polished demo video from the original MP4, a READY manifest and its accepted WAVs.

Pipeline (nothing is synthesized and the original video is never modified):

1. Pre-validate: READY synthesis report matching the manifest, readable source video, accepted
   WAVs present and unchanged (SHA-256, voice fingerprint, format, window, rate), valid preserve
   regions and a timeline that fits the video. Any failure stops here, before output is touched.
2. Build in a temporary folder next to the output: decode the source audio, resample each accepted
   WAV, compose the new track (narration at exact starts, original audio in preserve regions,
   silence elsewhere) and mux it with the stream-copied original video.
3. Post-validate the new MP4. Only if everything passes does it replace the output path.
4. Write ``assembly-report.json`` / ``.md`` (READY or FAILED) either way.
"""

from __future__ import annotations

import json
import math
import os
import shutil
import struct
import tempfile
import wave
from dataclasses import asdict, dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable, Sequence

import numpy as np

from .audio import AudioError, SpeechAnalysis, analyze_samples, analyze_speech
from .artifacts import (
    OUTPUT_FORMAT_NAME,
    SSML_LANG,
    ArtifactIndex,
    ArtifactRecord,
    describe_style,
    report_voice_matches_profile,
    sha256_file,
    style_fields,
)
from .ffmpeg import (
    SETUP_HELP,
    FFmpegBackend,
    FFmpegError,
    FFmpegNotFoundError,
    MediaInfo,
    locate_tools,
    packet_times_digest,
)
from .manifest import Manifest, NarrationSegment, format_timestamp
from .matching import NATURAL_RATE
from .report import JSON_REPORT as SYNTHESIS_REPORT
from .timeline import (
    NARRATION,
    PRESERVE,
    EdgeCheck,
    Timeline,
    TimelineError,
    compose,
    leakage_gain,
    levels,
    plan_timeline,
    snr_db,
)

READY = "READY"
FAILED = "FAILED"
REVIEW_STATUS = "TECHNICALLY_READY_FOR_REVIEW"

ASSEMBLY_JSON = "assembly-report.json"
ASSEMBLY_MD = "assembly-report.md"
OUTPUT_SUFFIX = "_PersonalVoice.mp4"
DEFAULT_AUDIO_BITRATE = "192k"
DEFAULT_SAMPLE_RATE = 48000
DEFAULT_CHANNELS = 2

DURATION_TOLERANCE_SECONDS = 0.05
MIN_REGION_CORRELATION = 0.9
MAX_LEAKAGE_GAIN = 0.05
SILENCE_MAX_DBFS = -50.0
SILENCE_EDGE_MARGIN_MS = 50
LEVEL_DIFFERENCE_WARNING_DB = 3.0
CLIP_WARNING_DBFS = -0.1

# Accepted narration format by Azure output format name.
_WAV_FORMATS = {"Riff24Khz16BitMonoPcm": (24000, 2, 1)}

Log = Callable[[str], None]


def manual_review_items(manifest: Manifest, warnings: Sequence[str] = ()) -> list[str]:
    """Listening checklist for a READY assembly, derived from this manifest rather than from one demo."""
    narration = manifest.narration
    items = [f"Opening narration ({narration[0].id})"] if narration else []
    for p in manifest.preserve:
        span = f"{format_timestamp(p.start_ms)}-{format_timestamp(p.end_ms)}"
        items += [
            f"Transition into preserved original audio {p.id} ({span})",
            f"Preserved original audio {p.id}",
            f"Transition out of {p.id} back to Personal Voice",
        ]
    if len(narration) > 1:
        items.append(f"Closing narration ({narration[-1].id})")
    if warnings:
        items.append("Every segment named in Warnings")
    return items + [
        "Narration pacing: no segment sounds rushed",
        "Overall volume consistency",
        "Absence of clicks, pops or audio leakage",
        "Whether the final result feels natural",
    ]


@dataclass
class Check:
    name: str
    passed: bool
    detail: str = ""


@dataclass
class ClipInput:
    segment: NarrationSegment
    record: ArtifactRecord
    wav: Path
    duration: float  # full WAV duration
    speech: SpeechAnalysis | None = None

    @property
    def padding_beyond_window(self) -> float:
        speech_end = self.speech.speech_end if self.speech else self.duration
        return max(0.0, self.duration - max(self.segment.max_duration_seconds, speech_end))


@dataclass
class AssemblyResult:
    status: str
    output: Path | None
    report: dict
    json_report: Path
    md_report: Path
    checks: list[Check] = field(default_factory=list)


def default_output_path(manifest: Manifest, video: Path, out_dir: Path) -> Path:
    return out_dir / (manifest.output_video or f"{Path(video).stem}{OUTPUT_SUFFIX}")


def _now() -> str:
    return datetime.now().astimezone().isoformat(timespec="seconds")


def _same_file(a: Path, b: Path) -> bool:
    try:
        if a.exists() and b.exists():
            return os.path.samefile(a, b)
    except OSError:
        pass
    return os.path.normcase(str(a.resolve())) == os.path.normcase(str(b.resolve()))


def _media_dict(info: MediaInfo | None) -> dict | None:
    if info is None:
        return None
    v, a = info.video, info.audio
    return {
        "path": str(info.path),
        "container": info.format_name,
        "duration": info.duration,
        "video": None
        if v is None
        else {
            "codec": v.codec,
            "profile": v.profile,
            "resolution": f"{v.width}x{v.height}",
            "width": v.width,
            "height": v.height,
            "pix_fmt": v.pix_fmt,
            "r_frame_rate": v.r_frame_rate,
            "avg_frame_rate": v.avg_frame_rate,
            "fps": None if v.fps is None else round(v.fps, 4),
            "frames": v.nb_frames,
            "duration": v.duration,
            "bit_rate": v.bit_rate,
        },
        "audio": None
        if a is None
        else {
            "codec": a.codec,
            "profile": a.profile,
            "sample_rate": a.sample_rate,
            "channels": a.channels,
            "channel_layout": a.channel_layout,
            "sample_fmt": a.sample_fmt,
            "bit_rate": a.bit_rate,
            "duration": a.duration,
        },
    }


# --- pre-validation -----------------------------------------------------------------------------


def _check_synthesis_report(manifest: Manifest, out_dir: Path, checks: list[Check]) -> dict | None:
    path = out_dir / SYNTHESIS_REPORT
    try:
        report = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        checks.append(Check("Synthesis report is READY", False, f"{path} not found; run the Phase 3 batch first"))
        return None
    except (OSError, ValueError) as exc:
        checks.append(Check("Synthesis report is READY", False, f"cannot read {path}: {exc}"))
        return None
    status = report.get("overall_status")
    if status != READY:
        checks.append(
            Check("Synthesis report is READY", False, f"overall status is {status!r}; refusing to assemble")
        )
        return None
    checks.append(Check("Synthesis report is READY", True, str(path)))

    problems = []
    if report.get("project") != manifest.project:
        problems.append(f"report is for project {report.get('project')!r}, manifest is {manifest.project!r}")
    by_id = {seg.get("id"): seg for seg in report.get("segments") or []}
    for seg in manifest.narration:
        entry = by_id.get(seg.id)
        if entry is None or entry.get("type") != NARRATION:
            problems.append(f"{seg.id} is not in the report")
            continue
        if entry.get("text") != seg.text:
            problems.append(f"{seg.id} text changed since synthesis")
        if round(float(entry.get("start_seconds", -1)) * 1000) != seg.start_ms:
            problems.append(f"{seg.id} start changed since synthesis")
        if round(float(entry.get("available_duration", -1)) * 1000) != seg.max_duration_ms:
            problems.append(f"{seg.id} window changed since synthesis")
        if entry.get("status") != "ACCEPTED":
            problems.append(f"{seg.id} status is {entry.get('status')}")
    for seg in manifest.preserve:
        entry = by_id.get(seg.id)
        if (
            entry is None
            or entry.get("type") != PRESERVE
            or entry.get("start") != format_timestamp(seg.start_ms)
            or entry.get("end") != format_timestamp(seg.end_ms)
        ):
            problems.append(f"{seg.id} preserve region differs from the report")
    extra = {k for k, v in by_id.items() if v.get("type") == NARRATION} - {s.id for s in manifest.narration}
    if extra:
        problems.append(f"report has narration not in the manifest: {', '.join(sorted(extra))}")
    checks.append(
        Check(
            "Synthesis report matches the manifest",
            not problems,
            "; ".join(problems) + ("; re-run the Phase 3 batch" if problems else "")
            or f"{len(manifest.narration)} narration and {len(manifest.preserve)} preserve segments match",
        )
    )
    return report if not problems else None


def _wav_problem(wav: Path, output_format: str) -> str | None:
    try:
        with wave.open(str(wav), "rb") as handle:
            actual = (handle.getframerate(), handle.getsampwidth(), handle.getnchannels())
    except (wave.Error, EOFError, OSError) as exc:
        return f"not a readable PCM WAV ({exc})"
    expected = _WAV_FORMATS.get(output_format)
    if expected and actual != expected:
        return f"format {actual[0]} Hz/{8 * actual[1]}-bit/{actual[2]}ch does not match {output_format}"
    return None


def _check_clips(
    manifest: Manifest,
    report: dict,
    out_dir: Path,
    expected_profile: str | None,
    checks: list[Check],
    expected_base_model: str | None = None,
    expected_style: dict | None = None,
) -> list[ClipInput] | None:
    index, warning = ArtifactIndex.load(out_dir)
    if warning or not index.path.exists():
        checks.append(
            Check("Accepted-artifacts metadata exists", False, warning or f"{index.path} not found; run the Phase 3 batch")
        )
        return None
    checks.append(Check("Accepted-artifacts metadata exists", True, f"{len(index.records)} records in {index.path.name}"))

    voice = report.get("voice") or {}
    policy = report.get("policy") or {}
    max_rate = float(policy.get("preferred_max_rate", NATURAL_RATE))
    overrun = float(policy.get("allowed_overrun_seconds", 0.0))
    expected_voice = {
        "base_model": voice.get("base_model"),
        "lang": SSML_LANG,
        "output_format": OUTPUT_FORMAT_NAME,
        **style_fields(voice.get("style"), voice.get("styledegree")),
    }
    report_outputs = {seg.get("id"): seg.get("output") for seg in report.get("segments") or []}

    clips: list[ClipInput] = []
    missing, changed, fingerprint, timing = [], [], [], []
    if expected_base_model and voice.get("base_model") != expected_base_model:
        fingerprint.append(
            f"the READY narration was synthesized with {voice.get('base_model')}, but this manifest resolves to "
            f"{expected_base_model}; re-run the batch (or pin voice.base_model) instead of reusing it"
        )
    wanted_style = describe_style(expected_style or {})
    if describe_style(voice) != wanted_style:
        fingerprint.append(
            f"the READY narration was synthesized with {describe_style(voice)} style, but {wanted_style} was "
            "requested; pass the matching --style/--style-degree or use the matching --out-dir"
        )
    for seg in manifest.narration:
        record = index.records.get(seg.id)
        expected_file = f"audio/{seg.filename}"
        wav = out_dir / expected_file
        if record is None:
            missing.append(f"{seg.id}: no accepted-artifact record")
            continue
        if record.file != expected_file or report_outputs.get(seg.id) != expected_file:
            missing.append(f"{seg.id}: recorded as {record.file}, expected {expected_file}")
            continue
        if not wav.is_file():
            missing.append(f"{seg.id}: {expected_file} is missing")
            continue
        if record.text != seg.text:
            changed.append(f"{seg.id}: accepted text differs from the manifest")
            continue
        if sha256_file(wav) != record.sha256:
            changed.append(f"{seg.id}: {expected_file} was modified after it was accepted (SHA-256 mismatch)")
            continue
        problem = _wav_problem(wav, str(record.voice.get("output_format")))
        if problem:
            changed.append(f"{seg.id}: {expected_file} {problem}")
            continue
        record_settings = {k: v for k, v in record.voice.items() if k != "speaker_profile_id"}
        record_profile = str(record.voice.get("speaker_profile_id", ""))
        if record_settings != expected_voice:
            fingerprint.append(f"{seg.id}: voice fingerprint {record_settings} differs from the READY report")
            continue
        if not report_voice_matches_profile(voice, record_profile):
            fingerprint.append(f"{seg.id}: speaker profile differs from the READY report")
            continue
        if expected_profile and record_profile.lower() != expected_profile.lower():
            fingerprint.append(f"{seg.id}: speaker profile differs from the configured Personal Voice")
            continue
        try:
            speech = analyze_speech(wav)
        except AudioError as exc:
            changed.append(f"{seg.id}: {expected_file} could not be analyzed ({exc})")
            continue
        duration = speech.audio_duration
        if speech.speech_end > seg.max_duration_seconds + overrun:
            timing.append(
                f"{seg.id}: spoken narration ends at {speech.speech_end:.3f}s, beyond its "
                f"{seg.max_duration_seconds:.3f}s window"
            )
            continue
        if not NATURAL_RATE <= record.rate <= max_rate:
            timing.append(f"{seg.id}: rate {record.rate:.2f}x is outside 1.00x-{max_rate:.2f}x")
            continue
        clips.append(ClipInput(seg, record, wav, duration, speech))

    padded = [c for c in clips if c.padding_beyond_window > 0]
    n = len(manifest.narration)
    checks.append(Check("Every narration segment has its accepted WAV", not missing, "; ".join(missing) or f"{n}/{n} present"))
    checks.append(
        Check(
            "Accepted WAVs are unchanged (SHA-256, text, format)",
            not changed,
            "; ".join(changed) or "all fingerprints match the accepted Phase 3 artifacts",
        )
    )
    checks.append(
        Check(
            "Accepted WAVs use the READY Personal Voice configuration",
            not fingerprint,
            "; ".join(fingerprint)
            or f"base model {expected_voice['base_model']}, {describe_style(voice)} synthesis, {OUTPUT_FORMAT_NAME}"
            + ("" if expected_profile else " (speaker profile env var not set; compared with the report only)"),
        )
    )
    checks.append(
        Check(
            "Narration fits each maximum window at an accepted rate",
            not timing,
            "; ".join(timing)
            or f"spoken content within window (+{overrun:.2f}s) at 1.00x-{max_rate:.2f}x"
            + (
                "; trailing WAV silence extends past the window for "
                + ", ".join(f"{c.segment.id} ({c.padding_beyond_window:.3f}s)" for c in padded)
                + " (placed only where the timeline is free; never overlaps the next segment)"
                if padded
                else ""
            ),
        )
    )
    return clips if len(clips) == n and not fingerprint else None


def _check_source(
    manifest: Manifest, video: Path, backend: FFmpegBackend, checks: list[Check]
) -> MediaInfo | None:
    if not video.is_file():
        checks.append(Check("Source video exists and is readable", False, f"{video} not found"))
        return None
    try:
        info = backend.probe(video)
    except FFmpegError as exc:
        checks.append(Check("Source video exists and is readable", False, str(exc)))
        return None
    if info.video is None or not info.video_duration:
        checks.append(Check("Source video exists and is readable", False, f"{video} has no video stream"))
        return None
    duration = info.video_duration
    checks.append(
        Check(
            "Source video exists and is readable",
            True,
            f"{info.video.codec} {info.video.width}x{info.video.height} @ {info.video.r_frame_rate}, {duration:.3f}s",
        )
    )

    preserve_problems = []
    for seg in manifest.preserve:
        if seg.end_ms / 1000 > duration:
            preserve_problems.append(f"{seg.id} ends at {seg.end_ms / 1000:.3f}s, after the video ({duration:.3f}s)")
    if manifest.preserve and info.audio is None:
        preserve_problems.append("the source video has no audio stream to preserve")
    elif manifest.preserve and info.audio.duration is not None:
        last = max(seg.end_ms for seg in manifest.preserve) / 1000
        if info.audio.duration + DURATION_TOLERANCE_SECONDS < last:
            preserve_problems.append(f"source audio ends at {info.audio.duration:.3f}s, before {last:.3f}s")
    checks.append(
        Check(
            "Preserve segments are valid and backed by source audio",
            not preserve_problems,
            "; ".join(preserve_problems)
            or (
                ", ".join(f"{s.id} {format_timestamp(s.start_ms)}-{format_timestamp(s.end_ms)}" for s in manifest.preserve)
                or "no preserve segments"
            ),
        )
    )

    overlaps = []
    ordered = sorted(manifest.segments, key=lambda s: s.start_ms)
    for first, second in zip(ordered, ordered[1:]):
        if second.start_ms < first.end_ms and PRESERVE in (first.kind, second.kind):
            overlaps.append(f"{first.id} overlaps {second.id}")
    checks.append(Check("No narration overlaps a preserve segment", not overlaps, "; ".join(overlaps) or "none"))

    end = max(seg.end_ms for seg in manifest.segments) / 1000
    checks.append(
        Check(
            "Timeline fits within the source video",
            end <= duration,
            f"timeline ends at {end:.3f}s, video is {duration:.3f}s",
        )
    )
    return info if not preserve_problems and not overlaps and end <= duration else None


def _check_output(video: Path, output: Path, checks: list[Check]) -> bool:
    problems = []
    if output.suffix.lower() != ".mp4":
        problems.append(f"output must be an .mp4 file, got {output.name}")
    if _same_file(output, video):
        problems.append("output would overwrite the source video")
    checks.append(
        Check(
            "Output path is safe",
            not problems,
            "; ".join(problems)
            or f"{output}" + (" (existing file replaced only after the new one validates)" if output.exists() else ""),
        )
    )
    return not problems


# --- build helpers ------------------------------------------------------------------------------


def write_float_wav(path: Path, samples: np.ndarray, sample_rate: int) -> Path:
    """Write ``(n, channels)`` samples as a 32-bit IEEE-float WAV (a lossless mixing intermediate)."""
    data = np.ascontiguousarray(samples, dtype="<f4")
    frames, channels = data.shape
    size = data.nbytes
    if size + 58 > 0xFFFFFFFF:
        raise ValueError("audio too long for a WAV file")
    with open(path, "wb") as handle:
        handle.write(b"RIFF" + struct.pack("<I", 4 + 26 + 12 + 8 + size) + b"WAVE")
        handle.write(b"fmt " + struct.pack("<IHHIIHHH", 18, 3, channels, sample_rate, sample_rate * channels * 4, channels * 4, 32, 0))
        handle.write(b"fact" + struct.pack("<II", 4, frames))
        handle.write(b"data" + struct.pack("<I", size))
        data.tofile(handle)
    return path


def _read_f32(path: Path, channels: int) -> np.ndarray:
    data = np.fromfile(path, dtype="<f4")
    return data[: len(data) // channels * channels].reshape(-1, channels)


def _correlation(reference: np.ndarray, actual: np.ndarray) -> float | None:
    ref = np.asarray(reference, dtype=np.float64).ravel()
    act = np.asarray(actual, dtype=np.float64).ravel()
    denominator = math.sqrt(float(np.dot(ref, ref)) * float(np.dot(act, act)))
    return None if denominator == 0 else round(float(np.dot(ref, act)) / denominator, 4)


def _rms_dbfs(samples: np.ndarray) -> float | None:
    x = np.asarray(samples, dtype=np.float64)
    if x.size == 0:
        return None
    rms = math.sqrt(float(np.mean(x * x)))
    return round(20 * math.log10(rms), 2) if rms > 0 else None


# --- post-validation ----------------------------------------------------------------------------


def _validate_video(source: MediaInfo, output: MediaInfo, backend: FFmpegBackend, checks: list[Check]) -> dict:
    sv, ov = source.video, output.video
    facts: dict = {}
    checks.append(Check("Output is readable with video and audio streams", ov is not None and output.audio is not None,
                        f"video={'yes' if ov else 'no'}, audio={'yes' if output.audio else 'no'}"))  # fmt: skip
    if ov is None or sv is None:
        return facts
    src_dur, out_dur = source.duration or source.video_duration, output.duration or output.video_duration
    checks.append(
        Check(
            "Output duration matches the source",
            src_dur is not None and out_dur is not None and abs(out_dur - src_dur) <= DURATION_TOLERANCE_SECONDS,
            f"source {src_dur:.3f}s, output {out_dur:.3f}s",
        )
    )
    checks.append(
        Check(
            "Video codec and resolution preserved",
            (sv.codec, sv.profile, sv.width, sv.height, sv.pix_fmt) == (ov.codec, ov.profile, ov.width, ov.height, ov.pix_fmt),
            f"{sv.codec}/{sv.profile} {sv.width}x{sv.height} {sv.pix_fmt} -> {ov.codec}/{ov.profile} {ov.width}x{ov.height} {ov.pix_fmt}",
        )
    )
    same_rate = sv.r_frame_rate == ov.r_frame_rate and sv.fps is not None and ov.fps is not None and abs(sv.fps - ov.fps) < 0.01
    checks.append(
        Check(
            "Frame rate and frame count preserved",
            same_rate and sv.nb_frames == ov.nb_frames,
            f"{sv.r_frame_rate} ({sv.avg_frame_rate}), {sv.nb_frames} frames -> {ov.r_frame_rate} ({ov.avg_frame_rate}), {ov.nb_frames} frames",
        )
    )
    src_md5, out_md5 = backend.video_md5(source.path), backend.video_md5(output.path)
    src_packets, out_packets = backend.video_packet_times(source.path), backend.video_packet_times(output.path)
    same_timing = len(src_packets) == len(out_packets) and all(
        abs(a[0] - b[0]) < 1e-6 and abs(a[1] - b[1]) < 1e-6 for a, b in zip(src_packets, out_packets)
    )
    facts.update(
        stream_copied=src_md5 == out_md5,
        video_packet_md5={"source": src_md5, "output": out_md5},
        video_packets=len(out_packets),
        video_packet_timing_sha256={"source": packet_times_digest(src_packets), "output": packet_times_digest(out_packets)},
    )
    checks.append(
        Check(
            "Video stream copied, not re-encoded",
            src_md5 == out_md5,
            f"video packet MD5 {'identical' if src_md5 == out_md5 else 'differs'} ({out_md5})",
        )
    )
    checks.append(
        Check(
            "Video packet timing unchanged",
            same_timing,
            f"{len(out_packets)} packets, timestamps {'identical' if same_timing else 'differ'}",
        )
    )
    return facts


def _validate_audio(
    timeline: Timeline,
    master: np.ndarray,
    source_audio: np.ndarray | None,
    decoded: np.ndarray,
    video_duration: float,
    checks: list[Check],
) -> tuple[dict, dict]:
    sr = timeline.sample_rate
    audio_seconds = len(decoded) / sr
    checks.append(
        Check(
            "Output audio duration matches the video",
            abs(audio_seconds - video_duration) <= DURATION_TOLERANCE_SECONDS,
            f"audio {audio_seconds:.3f}s, video {video_duration:.3f}s",
        )
    )
    n = min(len(decoded), len(master))
    out = np.zeros_like(master)
    out[:n] = decoded[:n]

    per_segment: dict[str, dict] = {}
    weak_narration, weak_preserve = [], []
    for p in timeline.placements:
        region = slice(p.start, p.end)
        if p.kind == NARRATION:
            corr = _correlation(master[region], out[region])
            per_segment[p.id] = {"output_correlation": corr, "output_snr_db": snr_db(master[region], out[region])}
            if corr is None or corr < MIN_REGION_CORRELATION:
                weak_narration.append(f"{p.id} ({corr})")
        else:
            original = source_audio[region] if source_audio is not None else None
            reference = np.zeros_like(master[region])
            if original is not None:
                reference[: len(original)] = original
            corr = _correlation(reference, out[region])
            per_segment[p.id] = {"output_correlation_with_original": corr, "output_snr_db": snr_db(reference, out[region])}
            if corr is None or corr < MIN_REGION_CORRELATION:
                weak_preserve.append(f"{p.id} ({corr})")
    narr_corrs = [v["output_correlation"] for v in per_segment.values() if "output_correlation" in v]
    checks.append(
        Check(
            "Narration intervals contain the accepted Personal Voice narration",
            not weak_narration,
            "; ".join(weak_narration)
            or f"{len(narr_corrs)} clips, waveform correlation >= {min(narr_corrs, default=0):.3f} (minimum {MIN_REGION_CORRELATION})",
        )
    )
    pres = [v["output_correlation_with_original"] for v in per_segment.values() if "output_correlation_with_original" in v]
    checks.append(
        Check(
            "Preserve intervals contain the original audio",
            not weak_preserve,
            "; ".join(weak_preserve)
            or (f"correlation with the original >= {min(pres):.3f}" if pres else "no preserve segments"),
        )
    )

    margin = round(SILENCE_EDGE_MARGIN_MS * sr / 1000)
    loudest, measured = None, 0
    for start, end in timeline.silence_regions():
        if end - start <= 2 * margin:
            continue
        measured += 1
        rms = _rms_dbfs(out[start + margin : end - margin])
        if rms is not None and (loudest is None or rms > loudest):
            loudest = rms
    checks.append(
        Check(
            "Silence regions are silent",
            loudest is None or loudest <= SILENCE_MAX_DBFS,
            f"{measured} regions measured, loudest RMS "
            + ("digital silence" if loudest is None else f"{loudest:.1f} dBFS")
            + f" (limit {SILENCE_MAX_DBFS:.0f} dBFS)",
        )
    )

    leak = None
    if source_audio is not None:
        mask = np.ones(len(master), dtype=bool)
        for p in timeline.of_kind(PRESERVE):
            mask[p.start : p.end] = False
        m = min(len(source_audio), len(master))
        mask = mask[:m]
        leak = leakage_gain((out[:m] - master[:m])[mask], source_audio[:m][mask])
    checks.append(
        Check(
            "No original presenter audio outside preserve regions",
            leak is None or abs(leak) < MAX_LEAKAGE_GAIN,
            "source has no audio"
            if source_audio is None
            else ("source is silent outside preserve regions" if leak is None else f"original-audio gain {leak:+.4f} (limit ±{MAX_LEAKAGE_GAIN})"),
        )
    )
    return per_segment, {"output_audio_seconds": round(audio_seconds, 6), "presenter_leakage_gain": leak}


# --- levels and warnings ------------------------------------------------------------------------


def _level_report(
    timeline: Timeline, clips: dict[str, np.ndarray], source_audio: np.ndarray | None
) -> tuple[dict, dict[str, dict], list[str]]:
    sr = timeline.sample_rate
    per_clip = {cid: levels(clip, sr) for cid, clip in clips.items()}
    all_narration = np.concatenate(list(clips.values())) if clips else np.zeros(0, dtype=np.float32)
    report = {
        "method": "peak and RMS in dBFS; active RMS averages 50 ms blocks above -50 dBFS (speech only)",
        "personal_voice_narration": levels(all_narration, sr),
        "personal_voice_clip_active_rms_range": _range([v["active_rms_dbfs"] for v in per_clip.values()]),
        "source_audio": levels(source_audio, sr) if source_audio is not None else None,
        "preserved_original_audio": None,
        "normalization_applied": False,
    }
    preserved = [source_audio[p.start : p.end] for p in timeline.of_kind(PRESERVE)] if source_audio is not None else []
    if preserved:
        report["preserved_original_audio"] = levels(np.concatenate(preserved), sr)
    warnings = []
    narr = report["personal_voice_narration"]["active_rms_dbfs"]
    kept = (report["preserved_original_audio"] or {}).get("active_rms_dbfs")
    if narr is not None and kept is not None:
        diff = round(narr - kept, 2)
        report["narration_minus_preserved_active_rms_db"] = diff
        if abs(diff) > LEVEL_DIFFERENCE_WARNING_DB:
            warnings.append(
                f"Personal Voice narration is {abs(diff):.1f} dB {'louder' if diff > 0 else 'quieter'} than the preserved "
                "original audio (speech-active RMS); review volume consistency. No normalization was applied."
            )
    hot = [cid for cid, v in per_clip.items() if v["peak_dbfs"] is not None and v["peak_dbfs"] >= CLIP_WARNING_DBFS]
    if hot:
        warnings.append(f"Narration peaks at or near 0 dBFS (possible clipping): {', '.join(hot)}")
    return report, per_clip, warnings


def _range(values: list[float | None]) -> dict | None:
    present = [v for v in values if v is not None]
    return {"min": min(present), "max": max(present)} if present else None


# --- report -------------------------------------------------------------------------------------


def _segment_rows(
    manifest: Manifest,
    timeline: Timeline | None,
    clips: dict[str, ClipInput],
    clip_levels: dict[str, dict],
    per_segment: dict[str, dict],
) -> list[dict]:
    placements = {p.id: p for p in timeline.placements} if timeline else {}
    rows = []
    for seg in manifest.segments:
        p = placements.get(seg.id)
        row: dict = {"id": seg.id, "type": seg.kind, "start": format_timestamp(seg.start_ms), "end": format_timestamp(seg.end_ms)}
        if isinstance(seg, NarrationSegment):
            clip = clips.get(seg.id)
            sp = clip.speech if clip else None
            row.update(
                window_seconds=seg.max_duration_seconds,
                model=clip.record.voice.get("base_model") if clip else None,
                style=describe_style(clip.record.voice) if clip else None,
                clip_seconds=round(clip.duration, 3) if clip else None,
                audio_duration=round(clip.duration, 3) if clip else None,
                speech_duration=round(sp.speech_duration, 3) if sp else None,
                leading_silence=round(sp.leading_silence, 3) if sp else None,
                trailing_silence=round(sp.trailing_silence, 3) if sp else None,
                speech_end=round(sp.speech_end, 3) if sp else None,
                unused_window_seconds=round(max(0.0, seg.max_duration_seconds - clip.duration), 3) if clip else None,
                padding_beyond_window=round(clip.padding_beyond_window, 3) if clip else None,
                padding_trimmed_seconds=round(p.trimmed / timeline.sample_rate, 3) if p and timeline else None,
                rate=clip.record.rate if clip else None,
                wav=clip.record.file if clip else None,
                sha256=clip.record.sha256 if clip else None,
                placed_samples=[p.start, p.end] if p else None,
                levels=clip_levels.get(seg.id),
            )
        else:
            row.update(duration_seconds=(seg.end_ms - seg.start_ms) / 1000, placed_samples=[p.start, p.end] if p else None)
        row.update(per_segment.get(seg.id, {}))
        rows.append(row)
    return rows


def build_assembly_report(ctx: dict) -> dict:
    timeline: Timeline | None = ctx.get("timeline")
    status = ctx["status"]
    report = {
        "project": ctx["manifest"].project,
        "manifest": str(ctx["manifest"].source) if ctx["manifest"].source else None,
        "generated_at": _now(),
        "status": status,
        "review_status": REVIEW_STATUS if status == READY else None,
        "source_video": str(ctx["video"]),
        "output_video": str(ctx["output"]) if status == READY else None,
        "intended_output_video": str(ctx["output"]),
        "source": _media_dict(ctx.get("source")),
        "output": _media_dict(ctx.get("output_info")) if status == READY else None,
        "video_stream_copied": ctx.get("video_facts", {}).get("stream_copied"),
        "video_verification": ctx.get("video_facts") or None,
        "audio_construction": {
            "sample_rate": timeline.sample_rate if timeline else None,
            "channels": ctx.get("channels"),
            "intermediate": "32-bit float WAV",
            "output_codec": f"aac {ctx['audio_bitrate']}",
            "narration_placement": "accepted WAV at the segment start, unity gain, mono copied to every channel",
            "preserve": "original audio copied sample-for-sample",
            "elsewhere": "digital silence",
            "edge_fade_ms": ctx.get("fade_ms"),
            "edges_faded": [asdict(e) for e in ctx.get("edges", []) if e.faded],
            "edges_checked": len(ctx.get("edges", [])),
        },
        "summary": {
            "narration_segments": len(ctx["manifest"].narration),
            "personal_voice_clips_used": len(timeline.of_kind(NARRATION)) if timeline else 0,
            "preserve_segments": len(ctx["manifest"].preserve),
            "preserved_intervals": [f"{s['start']} - {s['end']}" for s in ctx.get("rows", []) if s["type"] == PRESERVE],
            "timeline_seconds": round(timeline.seconds(timeline.total), 3) if timeline else None,
            "personal_voice_narration_seconds": round(timeline.seconds(timeline.narration_samples), 3) if timeline else None,
            "preserved_original_audio_seconds": round(timeline.seconds(timeline.preserved_samples), 3) if timeline else None,
            "silence_seconds": round(timeline.seconds(timeline.silence_samples), 3) if timeline else None,
            "silence_note": "time outside narration clips and preserve regions; the clips also contain their own short "
            "leading/trailing silence from synthesis",
        },
        "levels": ctx.get("levels"),
        "segments": ctx.get("rows", []),
        "validation": {
            "pre_assembly": [asdict(c) for c in ctx["pre"]],
            "post_assembly": [asdict(c) for c in ctx.get("post", [])],
        },
        "warnings": ctx.get("warnings", []),
        "errors": ctx.get("errors", []),
        "manual_review": manual_review_items(ctx["manifest"], ctx.get("warnings", [])) if status == READY else [],
        "temporary_directory": str(ctx["tmp"]) if ctx.get("debug") and ctx.get("tmp") else None,
    }
    return report


def _secs(value: float | None) -> str:
    return "—" if value is None else f"{value:.3f}s"


def render_assembly_markdown(report: dict) -> str:
    s, src, out = report["summary"], report["source"] or {}, report["output"] or {}

    def v(info: dict, key: str) -> str:
        video = info.get("video") or {}
        return "—" if video.get(key) is None else str(video[key])

    def a(info: dict) -> str:
        audio = info.get("audio")
        if not audio:
            return "—"
        return f"{audio['codec']} {audio['sample_rate']} Hz {audio['channels']}ch {audio['channel_layout'] or ''} {(audio['bit_rate'] or 0) // 1000} kbps".replace("  ", " ")

    lines = [
        f"# Assembly report: {report['project']}",
        "",
        f"**Status: {report['status']}**" + (f" — {report['review_status']}" if report["review_status"] else ""),
        "",
        f"- Generated: {report['generated_at']}",
        f"- Source video: `{report['source_video']}`",
        f"- Output video: `{report['output_video'] or 'not written'}`",
        f"- Video stream copied: {'yes (packet MD5 identical)' if report['video_stream_copied'] else ('no' if report['video_stream_copied'] is False else '—')}",
        "",
        "| Property | Source | Output |",
        "|---|---|---|",
        f"| Duration | {_secs(src.get('duration'))} | {_secs(out.get('duration'))} |",
        f"| Video codec | {v(src, 'codec')} ({v(src, 'profile')}) | {v(out, 'codec')} ({v(out, 'profile')}) |",
        f"| Resolution | {v(src, 'resolution')} | {v(out, 'resolution')} |",
        f"| Frame rate | {v(src, 'r_frame_rate')} (avg {v(src, 'avg_frame_rate')}) | {v(out, 'r_frame_rate')} (avg {v(out, 'avg_frame_rate')}) |",
        f"| Frames | {v(src, 'frames')} | {v(out, 'frames')} |",
        f"| Audio | {a(src)} | {a(out)} |",
        "",
        "## Timeline",
        "",
        f"- Narration segments: {s['narration_segments']} ({s['personal_voice_clips_used']} Personal Voice clips used)",
        f"- Preserve segments: {s['preserve_segments']} ({', '.join(s['preserved_intervals']) or 'none'})",
        f"- Personal Voice narration: {_secs(s['personal_voice_narration_seconds'])}",
        f"- Preserved original audio: {_secs(s['preserved_original_audio_seconds'])}",
        f"- Silence: {_secs(s['silence_seconds'])} ({s['silence_note']})",
    ]
    construction = report["audio_construction"]
    faded = construction["edges_faded"]
    lines.append(
        f"- Edge fades ({construction['edge_fade_ms']} ms, only where an edge was not already silent): "
        + (", ".join(f"{e['id']} {e['edge']} @ {e['at_seconds']:.3f}s" for e in faded) if faded else "none needed")
        + f" ({construction['edges_checked']} edges checked)"
    )
    if report["segments"]:
        lines += [
            "",
            "Clip = full WAV; Speech = spoken content; Trail = silence after the speech inside the WAV; Unused = window "
            "time after the WAV ends; Beyond = trailing WAV silence past the window (kept off the next segment).",
            "",
            "| ID | Type | Start | End | Window | Clip | Speech | Trail | Unused | Beyond | Rate | Active RMS | Output check |",
            "|---|---|---|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
        for row in report["segments"]:
            if row["type"] == PRESERVE:
                corr = row.get("output_correlation_with_original")
                lines.append(f"| {row['id']} | original audio | {row['start']} | {row['end']} | {row['duration_seconds']:.3f}s | — | — | — | — | — | — | — | {'—' if corr is None else f'r={corr:.3f}'} |")
                continue
            lv = (row.get("levels") or {}).get("active_rms_dbfs")
            corr = row.get("output_correlation")
            rate = "—" if row["rate"] is None else f"{row['rate']:.2f}x"
            level = "—" if lv is None else f"{lv:.1f} dBFS"
            check = "—" if corr is None else f"r={corr:.3f}"
            lines.append(
                f"| {row['id']} | narration | {row['start']} | {row['end']} | {row['window_seconds']:.3f}s | "
                f"{_secs(row['clip_seconds'])} | {_secs(row.get('speech_duration'))} | {_secs(row.get('trailing_silence'))} | "
                f"{_secs(row['unused_window_seconds'])} | {_secs(row.get('padding_beyond_window'))} | {rate} | {level} | {check} |"
            )
    lvl = report.get("levels")
    if lvl:
        def l(d: dict | None) -> str:
            if not d:
                return "—"
            f = lambda x: "—" if x is None else f"{x:.1f}"  # noqa: E731
            return f"peak {f(d['peak_dbfs'])} / RMS {f(d['rms_dbfs'])} / active RMS {f(d['active_rms_dbfs'])} dBFS"

        rng = lvl.get("personal_voice_clip_active_rms_range")
        lines += [
            "",
            "## Audio levels (no normalization applied)",
            "",
            f"- Personal Voice narration: {l(lvl['personal_voice_narration'])}"
            + (f"; per-clip active RMS {rng['min']:.1f} to {rng['max']:.1f} dBFS" if rng else ""),
            f"- Preserved original audio: {l(lvl['preserved_original_audio'])}",
            f"- Whole source audio: {l(lvl['source_audio'])}",
        ]
        if lvl.get("narration_minus_preserved_active_rms_db") is not None:
            lines.append(f"- Narration minus preserved (active RMS): {lvl['narration_minus_preserved_active_rms_db']:+.1f} dB")
    for title, key in (("Pre-assembly validation", "pre_assembly"), ("Post-assembly validation", "post_assembly")):
        checks = report["validation"][key]
        if checks:
            lines += ["", f"## {title}", ""]
            lines += [f"- {'PASS' if c['passed'] else 'FAIL'} — {c['name']}: {c['detail']}" for c in checks]
    if report["warnings"]:
        lines += ["", "## Warnings", ""] + [f"- {w}" for w in report["warnings"]]
    if report["errors"]:
        lines += ["", "## Errors", ""] + [f"- {e}" for e in report["errors"]]
    if report["manual_review"]:
        lines += ["", "## Manual review required", "", "Technical validation passed. Listen and confirm before treating this as final:", ""]
        lines += [f"- [ ] {item}" for item in report["manual_review"]]
    if report["temporary_directory"]:
        lines += ["", f"Debug: intermediate files kept in `{report['temporary_directory']}`."]
    return "\n".join(lines).rstrip() + "\n"


def _write_atomic(path: Path, content: str) -> None:
    staging = path.with_name(path.name + ".partial")
    staging.write_text(content, encoding="utf-8", newline="\n")
    os.replace(staging, path)


def write_assembly_reports(out_dir: Path, report: dict) -> tuple[Path, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path, md_path = out_dir / ASSEMBLY_JSON, out_dir / ASSEMBLY_MD
    _write_atomic(json_path, json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    _write_atomic(md_path, render_assembly_markdown(report))
    return json_path, md_path


# --- entry point --------------------------------------------------------------------------------


def assemble(
    manifest: Manifest,
    video: Path,
    out_dir: Path,
    *,
    output: Path | None = None,
    backend: FFmpegBackend | None = None,
    ffmpeg: str | Path | None = None,
    expected_speaker_profile: str | None = None,
    expected_base_model: str | None = None,
    expected_style: dict | None = None,
    audio_bitrate: str = DEFAULT_AUDIO_BITRATE,
    fade_ms: float = 5,
    debug: bool = False,
    log: Log = lambda _msg: None,
) -> AssemblyResult:
    """Validate, build and verify the polished video. Never synthesizes; never modifies ``video``."""
    video = Path(video).resolve()
    out_dir = Path(out_dir).resolve()
    output = Path(output or default_output_path(manifest, video, out_dir)).resolve()
    pre: list[Check] = []
    ctx: dict = dict(
        manifest=manifest, video=video, output=output, pre=pre, post=[], warnings=[], errors=[],
        audio_bitrate=audio_bitrate, fade_ms=fade_ms, debug=debug, status=FAILED,
    )  # fmt: skip

    def finish(status: str) -> AssemblyResult:
        ctx["status"] = status
        ctx.setdefault("rows", _segment_rows(manifest, ctx.get("timeline"), {}, {}, {}))
        report = build_assembly_report(ctx)
        json_path, md_path = write_assembly_reports(out_dir, report)
        return AssemblyResult(status, output if status == READY else None, report, json_path, md_path, pre + ctx["post"])

    if backend is None:
        try:
            backend = FFmpegBackend(locate_tools(ffmpeg))
        except FFmpegNotFoundError as exc:
            pre.append(Check("FFmpeg is available", False, str(exc)))
            ctx["errors"].append(SETUP_HELP)
            return finish(FAILED)
    pre.append(Check("FFmpeg is available", True, str(getattr(getattr(backend, "tools", None), "ffmpeg", "custom backend"))))

    log("Pre-assembly validation")
    report = _check_synthesis_report(manifest, out_dir, pre)
    clips = (
        _check_clips(manifest, report, out_dir, expected_speaker_profile, pre, expected_base_model, expected_style)
        if report
        else None
    )
    source = _check_source(manifest, video, backend, pre)
    ctx["source"] = source
    output_ok = _check_output(video, output, pre)
    for check in pre:
        log(f"  {'PASS' if check.passed else 'FAIL'}  {check.name}: {check.detail}")
    if not (report and clips is not None and source and output_ok) or not all(c.passed for c in pre):
        ctx["errors"].append("Pre-assembly validation failed; nothing was assembled and no output was modified.")
        return finish(FAILED)

    output.parent.mkdir(parents=True, exist_ok=True)
    tmp = Path(tempfile.mkdtemp(prefix=".assemble-", dir=output.parent))
    ctx["tmp"] = tmp
    succeeded = False
    try:
        sr = source.audio.sample_rate if source.audio else DEFAULT_SAMPLE_RATE
        channels = source.audio.channels if source.audio else DEFAULT_CHANNELS
        ctx["channels"] = channels
        source_audio = None
        if source.audio:
            log(f"Decoding source audio ({source.audio.codec} {sr} Hz {channels}ch)")
            source_audio = _read_f32(backend.decode_audio(video, tmp / "source.f32", sample_rate=sr, channels=channels), channels)
        log(f"Preparing {len(clips)} accepted Personal Voice clips at {sr} Hz")
        clip_by_id = {c.segment.id: c for c in clips}
        clip_audio = {
            c.segment.id: _read_f32(backend.decode_audio(c.wav, tmp / f"{c.segment.id}.f32", sample_rate=sr, channels=1), 1)[:, 0]
            for c in clips
        }
        total = round(source.video_duration * sr)
        # Where the speech ends in each resampled clip; trailing padding beyond it may be kept off the timeline.
        speech_ends = {k: analyze_samples(v, sr).speech_end_sample for k, v in clip_audio.items()}
        timeline = plan_timeline(manifest, sr, total, {k: len(v) for k, v in clip_audio.items()}, speech_ends)
        ctx["timeline"] = timeline
        master, edges = compose(timeline, channels, clip_audio, source_audio, fade_ms=fade_ms)
        ctx["edges"] = edges
        ctx["levels"], clip_levels, level_warnings = _level_report(timeline, clip_audio, source_audio)
        ctx["warnings"] += level_warnings
        master_wav = write_float_wav(tmp / "master.wav", master, sr)

        log(f"Muxing: video stream copy + AAC {audio_bitrate} audio")
        staged = backend.mux(video, master_wav, tmp / "output.mp4", sample_rate=sr, channels=channels, audio_bitrate=audio_bitrate)

        log("Post-assembly validation")
        post: list[Check] = ctx["post"]
        info = backend.probe(staged)
        ctx["output_info"] = info
        ctx["video_facts"] = _validate_video(source, info, backend, post)
        decoded = _read_f32(backend.decode_audio(staged, tmp / "output.f32", sample_rate=sr, channels=channels), channels)
        per_segment, audio_facts = _validate_audio(timeline, master, source_audio, decoded, source.video_duration, post)
        ctx["video_facts"].update(audio_facts)
        ctx["rows"] = _segment_rows(manifest, timeline, clip_by_id, clip_levels, per_segment)
        for check in post:
            log(f"  {'PASS' if check.passed else 'FAIL'}  {check.name}: {check.detail}")
        if not all(c.passed for c in post):
            ctx["errors"].append("Post-assembly validation failed; the output path was not modified.")
            return finish(FAILED)
        os.replace(staged, output)
        ctx["output_info"] = MediaInfo(output, info.format_name, info.duration, info.video, info.audio)
        succeeded = True
        return finish(READY)
    except (FFmpegError, TimelineError, OSError, ValueError) as exc:
        ctx["errors"].append(f"Assembly failed: {exc}")
        return finish(FAILED)
    finally:
        if not debug:
            shutil.rmtree(tmp, ignore_errors=True)
        elif not succeeded:
            log(f"Debug: intermediate files kept in {tmp}")
