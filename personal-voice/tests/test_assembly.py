"""Phase 4 offline tests: audio timeline, FFmpeg commands and end-to-end video assembly.

End-to-end tests build a tiny synthetic MP4 (test pattern + 440 Hz tone) and Phase 3 artifacts from
a fake synthesizer (1 kHz tone WAVs), so no Azure access is needed. They are skipped when FFmpeg is
unavailable (set VOICE_POLISH_FFMPEG or put ffmpeg on PATH).
"""

from __future__ import annotations

import json
import math
import shutil
import subprocess
import wave
from pathlib import Path

import numpy as np
import pytest

from test_batch import manifest_data, narration, preserve
from test_voice_polish import CONFIG
from voice_polish import cli
from voice_polish.artifacts import ARTIFACT_INDEX, ArtifactIndex, speaker_profile_digest, voice_fingerprint
from voice_polish.assembly import (
    ASSEMBLY_JSON,
    ASSEMBLY_MD,
    FAILED,
    READY,
    REVIEW_STATUS,
    Check,
    _validate_video,
    assemble,
    default_output_path,
    manual_review_items,
    write_float_wav,
)
from voice_polish.batch import run_batch
from voice_polish.ffmpeg import (
    SETUP_HELP,
    AudioInfo,
    FFmpegBackend,
    FFmpegError,
    FFmpegNotFoundError,
    FFmpegTools,
    MediaInfo,
    VideoInfo,
    decode_audio_command,
    locate_tools,
    mux_command,
    parse_probe,
    run,
    video_md5_command,
)
from voice_polish.manifest import ManifestError, parse_manifest
from voice_polish.matching import RateLimits
from voice_polish.report import JSON_REPORT, write_reports
from voice_polish.timeline import (
    NARRATION,
    PRESERVE,
    TimelineError,
    compose,
    fade_curve,
    leakage_gain,
    ms_to_samples,
    plan_timeline,
)

SR = 1000  # 1 sample per millisecond keeps the timeline arithmetic readable


def small_manifest():
    return parse_manifest(
        manifest_data(
            narration("N1", "00:00:00.500", 1.5),
            preserve("P1", "00:00:02.000", "00:00:04.000"),
            narration("N2", "00:00:04.200", 1.5),
        )
    )


# --- timeline (no FFmpeg) -----------------------------------------------------------------------


def test_manual_review_checklist_follows_the_manifest():
    with_preserve = manual_review_items(small_manifest())
    assert with_preserve[0] == "Opening narration (N1)" and "Closing narration (N2)" in with_preserve
    assert "Transition into preserved original audio P1 (00:00:02.000-00:00:04.000)" in with_preserve
    narration_only = manual_review_items(
        parse_manifest(manifest_data(narration("N1", "00:00:00.500", 1.5), narration("N2", "00:00:02.000", 1.5))),
        ["N2 peaks at 0 dBFS"],
    )
    assert not any("preserve" in item.lower() for item in narration_only)
    assert "Every segment named in Warnings" in narration_only
    assert not any("SDK" in item or "Trace" in item for item in with_preserve + narration_only)


def test_ms_to_samples_is_exact():
    assert ms_to_samples(47_000, 48_000) == 2_256_000
    assert ms_to_samples(1, 44_100) == 44  # 44.1 rounds down
    assert ms_to_samples(3, 44_100) == 132  # 132.3


def test_audio_timeline_calculation():
    timeline = plan_timeline(small_manifest(), SR, 6000, {"N1": 1200, "N2": 900})
    assert [(p.id, p.kind, p.start, p.end, p.limit) for p in timeline.placements] == [
        ("N1", NARRATION, 500, 1700, 2000),
        ("P1", PRESERVE, 2000, 4000, 4000),
        ("N2", NARRATION, 4200, 5100, 5700),
    ]
    assert timeline.silence_regions() == [(0, 500), (1700, 2000), (4000, 4200), (5100, 6000)]
    assert timeline.narration_samples == 2100
    assert timeline.preserved_samples == 2000
    assert timeline.silence_samples == 1900
    assert timeline.narration_samples + timeline.preserved_samples + timeline.silence_samples == timeline.total


def test_timeline_rejects_clip_longer_than_window_and_timeline_past_the_video():
    with pytest.raises(TimelineError) as exc:
        plan_timeline(small_manifest(), SR, 5000, {"N1": 1600, "N2": 900})
    assert any("N1" in e and "window" in e for e in exc.value.errors)
    assert any("N2" in e and "after the source video ends" in e for e in exc.value.errors)


def test_timeline_trims_only_resampler_rounding():
    timeline = plan_timeline(small_manifest(), SR, 6000, {"N1": 1502, "N2": 900})
    assert timeline.placements[0].end == 2000  # 2 ms of resampler slack trimmed to the window
    with pytest.raises(TimelineError):
        plan_timeline(small_manifest(), SR, 6000, {"N1": 1503, "N2": 900})



def test_wav_padding_may_run_into_free_time_after_the_window():
    # N2's speech (1.3 s) fits its 1.5 s window; its 1.7 s WAV runs 0.2 s into free time.
    timeline = plan_timeline(small_manifest(), SR, 6000, {"N1": 1200, "N2": 1700}, {"N2": 1300})
    n2 = timeline.placements[2]
    assert (n2.start, n2.end, n2.limit, n2.speech_end, n2.trimmed) == (4200, 5900, 5700, 5500, 0)
    assert n2.beyond_window == 200


def test_wav_padding_is_kept_off_the_next_segment_and_the_video_end():
    # N1's padding would run into P1 at 2.0 s; N2's would run past the 6.0 s video end.
    timeline = plan_timeline(small_manifest(), SR, 5800, {"N1": 1700, "N2": 1700}, {"N1": 1300, "N2": 1300})
    n1, p1, n2 = timeline.placements
    assert (n1.end, n1.speech_end, n1.trimmed) == (2000, 1800, 200)
    assert p1.start == 2000  # the preserve region starts exactly on time, no overlap
    assert (n2.end, n2.trimmed) == (5800, 100)


def test_real_spoken_overrun_is_rejected_even_when_the_wav_would_fit_in_free_time():
    with pytest.raises(TimelineError) as exc:
        plan_timeline(small_manifest(), SR, 6000, {"N1": 1200, "N2": 1700}, {"N2": 1600})
    assert any("N2: spoken narration runs 1.600s, longer than its 1.500s window" in e for e in exc.value.errors)


def test_padded_clip_never_overlaps_the_preserved_original_audio():
    timeline = plan_timeline(small_manifest(), SR, 6000, {"N1": 1700, "N2": 900}, {"N1": 1300})
    n1 = np.concatenate([np.zeros(50), tone(1250, 50), np.zeros(400)]).astype(np.float32)
    n2 = np.concatenate([np.zeros(50), tone(800, 70), np.zeros(50)]).astype(np.float32)
    source = np.repeat(tone(6000, 13, 0.25)[:, None], 2, axis=1)
    master, _ = compose(timeline, 2, {"N1": n1, "N2": n2}, source)
    assert np.array_equal(master[500:2000, 0], n1[:1500])  # unmodified up to the window end
    p1 = timeline.placements[1]
    inner = slice(p1.start + 10, p1.end - 10)  # away from the anti-click fades
    assert np.array_equal(master[inner], source[inner])  # no narration padding mixed in


def tone(n: int, freq: float, amplitude: float = 0.5, sr: int = SR) -> np.ndarray:
    return (amplitude * np.sin(2 * np.pi * freq * np.arange(n) / sr)).astype(np.float32)


def compose_small(fade_ms=5):
    timeline = plan_timeline(small_manifest(), SR, 6000, {"N1": 1200, "N2": 900})
    n1 = np.concatenate([np.zeros(50), tone(1100, 50), np.zeros(50)]).astype(np.float32)
    n2 = np.concatenate([np.zeros(50), tone(800, 70), np.zeros(50)]).astype(np.float32)
    source = np.repeat(tone(6000, 13, 0.25)[:, None], 2, axis=1)
    master, edges = compose(timeline, 2, {"N1": n1, "N2": n2}, source, fade_ms=fade_ms)
    return timeline, master, edges, {"N1": n1, "N2": n2}, source


def test_narration_is_placed_at_exact_start_without_stretching():
    timeline, master, _, clips, _ = compose_small()
    for p, clip in ((timeline.placements[0], clips["N1"]), (timeline.placements[2], clips["N2"])):
        assert np.array_equal(master[p.start : p.end, 0], clip)
        assert np.array_equal(master[p.start : p.end, 1], clip)  # mono at unity gain on every channel
    assert master.shape == (6000, 2)


def test_preserve_region_is_the_original_audio():
    timeline, master, edges, _, source = compose_small()
    p = timeline.placements[1]
    inner = slice(p.start + 10, p.end - 10)  # away from the 5 ms edge fades
    assert np.array_equal(master[inner], source[inner])
    faded = {(e.id, e.edge) for e in edges if e.faded}
    assert faded == {("P1", "start"), ("P1", "end")}


def test_silence_is_inserted_everywhere_else():
    timeline, master, *_ = compose_small()
    for start, end in timeline.silence_regions():
        assert not master[start:end].any()


def test_no_original_presenter_audio_outside_preserve_regions():
    timeline, master, _, clips, source = compose_small()
    outside = np.ones(timeline.total, dtype=bool)
    outside[2000:4000] = False
    expected = np.zeros_like(master)
    expected[500:1700] = clips["N1"][:, None]
    expected[4200:5100] = clips["N2"][:, None]
    assert np.array_equal(master[outside], expected[outside])
    assert abs(leakage_gain(master[outside], source[outside])) < 0.01
    assert leakage_gain(master[outside] + source[outside], source[outside]) == pytest.approx(1.0, abs=0.01)


def test_boundary_fades_only_where_needed_and_never_move_audio():
    timeline, master, edges, _, source = compose_small()
    # Narration clips start/end in silence: no fade. Preserve cuts into a continuous tone: faded.
    assert {(e.id, e.edge): e.faded for e in edges} == {
        ("N1", "start"): False, ("N1", "end"): False,
        ("P1", "start"): True, ("P1", "end"): True,
        ("N2", "start"): False, ("N2", "end"): False,
    }  # fmt: skip
    start, end = 2000, 4000
    assert np.allclose(master[start : start + 5, 0], source[start : start + 5, 0] * fade_curve(5))
    assert np.allclose(master[end - 5 : end, 0], source[end - 5 : end, 0] * fade_curve(5)[::-1])
    assert abs(master[start, 0]) < abs(source[start, 0]) or source[start, 0] == 0
    assert not master[1700:2000].any() and not master[4000:4200].any()  # no overlap or duplicated audio

    # An abrupt narration edge is faded too.
    timeline = plan_timeline(small_manifest(), SR, 6000, {"N1": 1200, "N2": 900})
    _, edges = compose(timeline, 1, {"N1": tone(1200, 50), "N2": tone(900, 50)}, np.zeros((6000, 1), np.float32))
    assert {(e.id, e.edge) for e in edges if e.faded} == {("N1", "start"), ("N1", "end"), ("N2", "start"), ("N2", "end")}


def test_preserve_at_the_file_edges_is_not_faded():
    m = parse_manifest(manifest_data(preserve("P0", "00:00:00", "00:00:01"), narration("N", "00:00:01", 1.0)))
    timeline = plan_timeline(m, SR, 2000, {"N": 500})
    source = np.repeat(tone(2000, 13, 0.25)[:, None], 1, axis=1)
    master, edges = compose(timeline, 1, {"N": np.zeros(500, np.float32)}, source)
    assert {(e.id, e.edge): e.faded for e in edges}[("P0", "start")] is False
    assert {(e.id, e.edge): e.faded for e in edges}[("P0", "end")] is True
    assert master[0, 0] == source[0, 0]


def test_float_wav_round_trip(tmp_path):
    data = np.array([[0.5, -0.25], [0.0, 1.0]], dtype=np.float32)
    path = write_float_wav(tmp_path / "x.wav", data, 48000)
    raw = path.read_bytes()
    assert raw[:4] == b"RIFF" and raw[8:12] == b"WAVE"
    assert int.from_bytes(raw[20:22], "little") == 3  # IEEE float
    assert np.array_equal(np.frombuffer(raw[-16:], "<f4").reshape(2, 2), data)


def test_manifest_output_video_name():
    m = parse_manifest({**manifest_data(narration("N", "00:00:00", 1.0)), "output_video": "Demo_PV.mp4"})
    assert m.output_video == "Demo_PV.mp4"
    assert default_output_path(m, Path("in.mp4"), Path("out")) == Path("out") / "Demo_PV.mp4"
    plain = parse_manifest(manifest_data(narration("N", "00:00:00", 1.0)))
    assert default_output_path(plain, Path("x/Talk.mp4"), Path("out")) == Path("out") / "Talk_PersonalVoice.mp4"
    for bad in ("../evil.mp4", "demo.mov", 3):
        with pytest.raises(ManifestError):
            parse_manifest({**manifest_data(narration("N", "00:00:00", 1.0)), "output_video": bad})


# --- FFmpeg commands and errors (no FFmpeg) -----------------------------------------------------

TOOLS = FFmpegTools(Path("/bin/ffmpeg"), Path("/bin/ffprobe"))


def test_ffmpeg_command_generation_uses_argument_lists_and_stream_copy(tmp_path):
    hostile = tmp_path / "-y; rm -rf ~ & echo.mp4"
    mux = mux_command(TOOLS.ffmpeg, hostile, tmp_path / "a.wav", tmp_path / "o.mp4", sample_rate=48000, channels=2, audio_bitrate="192k")
    assert mux[0] == str(TOOLS.ffmpeg)
    assert str(hostile.resolve()) in mux  # one argument, absolute, so never parsed as an option
    assert mux[mux.index("-c:v") + 1] == "copy"
    assert mux[mux.index("-c:a") + 1] == "aac"
    assert ["-map", "0:v:0", "-map", "1:a:0"] == mux[mux.index("-map") : mux.index("-map") + 4]
    assert all(not arg.startswith("-vf") and arg not in ("-s", "-r", "-filter:v") for arg in mux)

    dec = decode_audio_command(TOOLS.ffmpeg, hostile, tmp_path / "s.f32", sample_rate=48000, channels=2)
    assert dec[dec.index("-f") + 1] == "f32le" and dec[dec.index("-ar") + 1] == "48000" and dec[dec.index("-ac") + 1] == "2"
    assert "aresample=async=1:first_pts=0" in dec
    assert video_md5_command(TOOLS.ffmpeg, hostile)[-5:] == ["-c", "copy", "-f", "md5", "-"]


def fake_runner(returncode=0, stdout="", stderr="", exc=None):
    calls = []

    def runner(cmd, **kwargs):
        calls.append((cmd, kwargs))
        if exc:
            raise exc
        return subprocess.CompletedProcess(cmd, returncode, stdout, stderr)

    runner.calls = calls
    return runner


def test_ffmpeg_runs_without_a_shell_and_reports_errors():
    ok = fake_runner(stdout="done")
    assert run(["ffmpeg", "-version"], runner=ok) == "done"
    assert "shell" not in ok.calls[0][1] or ok.calls[0][1]["shell"] is False

    with pytest.raises(FFmpegError, match="(?s)exit code 1: .*Invalid data found"):
        run(["ffmpeg"], runner=fake_runner(1, stderr="line\nInvalid data found when processing input"))
    with pytest.raises(FFmpegNotFoundError, match="winget install"):
        run(["ffmpeg"], runner=fake_runner(exc=FileNotFoundError("no such file")))
    with pytest.raises(FFmpegError, match="timed out"):
        run(["ffmpeg"], runner=fake_runner(exc=subprocess.TimeoutExpired("ffmpeg", 1)), timeout=1)


def test_locate_tools(tmp_path):
    with pytest.raises(FFmpegNotFoundError, match="VOICE_POLISH_FFMPEG"):
        locate_tools(environ={}, which=lambda name: None)
    assert locate_tools(environ={}, which=lambda name: f"/usr/bin/{name}").ffprobe == Path("/usr/bin/ffprobe")
    suffix = ".exe"
    (tmp_path / f"ffmpeg{suffix}").write_bytes(b"")
    with pytest.raises(FFmpegNotFoundError, match="ffprobe"):
        locate_tools(tmp_path / f"ffmpeg{suffix}", environ={})
    (tmp_path / f"ffprobe{suffix}").write_bytes(b"")
    tools = locate_tools(environ={"VOICE_POLISH_FFMPEG": str(tmp_path / f"ffmpeg{suffix}")})
    assert tools.ffprobe == tmp_path / f"ffprobe{suffix}"


def test_parse_probe():
    info = parse_probe(
        Path("x.mp4"),
        json.dumps(
            {
                "format": {"duration": "10.5", "format_name": "mov,mp4"},
                "streams": [
                    {"codec_type": "video", "codec_name": "h264", "width": 1920, "height": 1080, "r_frame_rate": "30/1", "avg_frame_rate": "30/1", "nb_frames": "315"},
                    {"codec_type": "audio", "codec_name": "aac", "sample_rate": "48000", "channels": 2},
                ],
            }
        ),
    )
    assert (info.video.width, info.video.fps, info.video.nb_frames) == (1920, 30.0, 315)
    assert (info.audio.sample_rate, info.audio.channels, info.duration) == (48000, 2, 10.5)
    with pytest.raises(FFmpegError):
        parse_probe(Path("x.mp4"), "not json")


def media(duration=10.0, width=1920, fps="30/1", frames=300, path="s.mp4"):
    video = VideoInfo("h264", "Main", width, 1080, "yuv420p", fps, fps, 0.0, duration, frames, None)
    audio = AudioInfo("aac", "LC", 48000, 2, "stereo", "fltp", 0.0, duration, None)
    return MediaInfo(Path(path), "mov", duration, video, audio)


class StubBackend:
    def __init__(self, md5=("a", "a")):
        self.md5 = dict(zip(("s.mp4", "o.mp4"), md5))

    def video_md5(self, path):
        return self.md5[Path(path).name]

    def video_packet_times(self, path):
        return [(i / 30, 1 / 30) for i in range(3)]


def checks_by_name(checks: list[Check]) -> dict[str, bool]:
    return {c.name: c.passed for c in checks}


def test_final_duration_validation():
    checks: list[Check] = []
    _validate_video(media(), media(duration=10.02, path="o.mp4"), StubBackend(), checks)
    assert checks_by_name(checks)["Output duration matches the source"]
    checks = []
    _validate_video(media(), media(duration=10.5, path="o.mp4"), StubBackend(), checks)
    assert not checks_by_name(checks)["Output duration matches the source"]


def test_video_property_preservation_is_checked():
    checks: list[Check] = []
    facts = _validate_video(media(), media(path="o.mp4"), StubBackend(), checks)
    assert all(c.passed for c in checks) and facts["stream_copied"]
    checks = []
    facts = _validate_video(media(), media(width=1280, fps="25/1", frames=250, path="o.mp4"), StubBackend(("a", "b")), checks)
    result = checks_by_name(checks)
    assert not result["Video codec and resolution preserved"]
    assert not result["Frame rate and frame count preserved"]
    assert not result["Video stream copied, not re-encoded"] and facts["stream_copied"] is False


# --- end-to-end assembly (needs FFmpeg) ---------------------------------------------------------


@pytest.fixture(scope="session")
def tools():
    try:
        return locate_tools()
    except FFmpegNotFoundError:
        pytest.skip("FFmpeg not available (set VOICE_POLISH_FFMPEG or add ffmpeg to PATH)")


def write_tone_wav(path: Path, seconds: float, freq: float) -> None:
    sr = 24000
    n = round(seconds * sr)
    pad = round(0.05 * sr)
    body = np.zeros(n)
    t = np.arange(n - 2 * pad) / sr
    body[pad : n - pad] = 0.3 * np.sin(2 * np.pi * freq * t)
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as handle:
        handle.setnchannels(1)
        handle.setsampwidth(2)
        handle.setframerate(sr)
        handle.writeframes((body * 32767).astype("<i2").tobytes())


class ToneVoice:
    def __init__(self, seconds: float = 1.2):
        self.seconds = seconds
        self.calls = 0

    def __call__(self, text: str, path: Path, rate: float | None) -> Path:
        self.calls += 1
        write_tone_wav(path, self.seconds / (rate or 1.0), 1000 + 200 * (len(text) % 5))
        return path


@pytest.fixture(scope="session")
def fixture_media(tools, tmp_path_factory):
    root = tmp_path_factory.mktemp("assembly")
    video = root / "source video.mp4"
    subprocess.run(
        [
            str(tools.ffmpeg), "-nostdin", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", "testsrc2=size=160x90:rate=30:duration=6",
            "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=6",
            "-ac", "2", "-c:v", "mpeg4", "-q:v", "5", "-c:a", "aac", "-b:a", "128k", str(video),
        ],
        check=True,
    )  # fmt: skip
    manifest = small_manifest()
    phase3 = root / "phase3"
    result = run_batch(
        manifest,
        ToneVoice(),
        phase3,
        limits=RateLimits(1.1, 1.15),
        tolerance_seconds=0.0,
        max_attempts=3,
        debug=False,
        log=lambda _m: None,
        artifacts=ArtifactIndex(phase3),
        voice=voice_fingerprint(CONFIG),
    )
    write_reports(result, CONFIG)
    return manifest, video, phase3


@pytest.fixture
def project(fixture_media, tmp_path):
    manifest, video, phase3 = fixture_media
    out = tmp_path / "out"
    shutil.copytree(phase3, out)
    return manifest, video, out


def do_assemble(project, tools, **kwargs):
    manifest, video, out = project
    return assemble(manifest, video, out, backend=kwargs.pop("backend", FFmpegBackend(tools)), **kwargs)


def leftover_temp_dirs(out: Path) -> list[Path]:
    return list(out.glob(".assemble-*"))


def test_ready_manifest_is_assembled(project, tools):
    manifest, video, out = project
    source_bytes = video.read_bytes()
    result = do_assemble(project, tools)
    assert result.status == READY, result.report["errors"] + [c.detail for c in result.checks if not c.passed]
    assert result.output == (out / "source video_PersonalVoice.mp4").resolve()
    assert result.output.is_file()
    assert video.read_bytes() == source_bytes  # the original is never modified
    report = result.report
    assert report["review_status"] == REVIEW_STATUS
    assert report["video_stream_copied"] is True
    assert report["summary"]["personal_voice_clips_used"] == 2
    assert report["summary"]["preserved_intervals"] == ["00:00:02.000 - 00:00:04.000"]
    assert report["summary"]["silence_seconds"] == pytest.approx(6.0 - 2.4 - 2.0, abs=0.01)
    assert all(c["passed"] for c in report["validation"]["post_assembly"])
    assert report["video_verification"]["presenter_leakage_gain"] == pytest.approx(0.0, abs=0.01)
    narr = [s for s in report["segments"] if s["type"] == NARRATION]
    assert all(s["output_correlation"] > 0.99 for s in narr)  # decoded output aligned at lag 0
    assert [s for s in report["segments"] if s["type"] == PRESERVE][0]["output_correlation_with_original"] > 0.99


def test_video_properties_are_preserved_in_the_output(project, tools):
    result = do_assemble(project, tools)
    src, out = result.report["source"]["video"], result.report["output"]["video"]
    for key in ("codec", "resolution", "r_frame_rate", "avg_frame_rate", "frames", "pix_fmt"):
        assert src[key] == out[key], key
    md5 = result.report["video_verification"]["video_packet_md5"]
    assert md5["source"] == md5["output"]
    assert result.report["output"]["audio"]["codec"] == "aac"


def test_assembly_reports_are_generated(project, tools):
    _, _, out = project
    result = do_assemble(project, tools)
    data = json.loads((out / ASSEMBLY_JSON).read_text(encoding="utf-8"))
    for key in ("source_video", "output_video", "source", "output", "summary", "levels", "validation", "warnings", "status"):
        assert key in data
    assert data["levels"]["normalization_applied"] is False
    md = (out / ASSEMBLY_MD).read_text(encoding="utf-8")
    assert f"**Status: READY** — {REVIEW_STATUS}" in md
    assert "Manual review required" in md and "| Resolution | 160x90 | 160x90 |" in md
    assert result.json_report == out / ASSEMBLY_JSON


def set_report_status(out: Path, status: str) -> None:
    path = out / JSON_REPORT
    data = json.loads(path.read_text(encoding="utf-8"))
    data["overall_status"] = status
    path.write_text(json.dumps(data), encoding="utf-8")


def assert_failed_before_assembly(result, out: Path, check_name: str):
    assert result.status == FAILED and result.output is None
    assert not next(c for c in result.checks if c.name == check_name).passed
    assert result.report["validation"]["post_assembly"] == []
    assert not (out / "source video_PersonalVoice.mp4").exists()
    assert not leftover_temp_dirs(out)
    assert json.loads((out / ASSEMBLY_JSON).read_text(encoding="utf-8"))["status"] == FAILED


def test_non_ready_manifest_is_rejected(project, tools):
    _, _, out = project
    set_report_status(out, "REWRITE_REQUIRED")
    result = do_assemble(project, tools)
    assert_failed_before_assembly(result, out, "Synthesis report is READY")
    assert "refusing to assemble" in result.checks[1].detail


def test_missing_source_video(project, tools, tmp_path):
    manifest, _, out = project
    result = assemble(manifest, tmp_path / "nope.mp4", out, backend=FFmpegBackend(tools))
    assert_failed_before_assembly(result, out, "Source video exists and is readable")


def test_missing_accepted_wav(project, tools):
    _, _, out = project
    (out / "audio" / "N2.wav").unlink()
    result = do_assemble(project, tools)
    assert_failed_before_assembly(result, out, "Every narration segment has its accepted WAV")


def test_changed_accepted_wav(project, tools):
    _, _, out = project
    write_tone_wav(out / "audio" / "N1.wav", 1.2, 700)
    result = do_assemble(project, tools)
    assert_failed_before_assembly(result, out, "Accepted WAVs are unchanged (SHA-256, text, format)")


def test_accepted_wav_for_another_speaker_profile_is_rejected(project, tools):
    _, _, out = project
    result = do_assemble(project, tools, expected_speaker_profile="11111111-2222-3333-4444-555555555555")
    assert_failed_before_assembly(result, out, "Accepted WAVs use the READY Personal Voice configuration")


def _set_report_voice(out: Path, voice: dict) -> None:
    path = out / JSON_REPORT
    data = json.loads(path.read_text(encoding="utf-8"))
    data["voice"] = {"type": "personal_voice", "base_model": CONFIG.base_model, **voice}
    path.write_text(json.dumps(data), encoding="utf-8")


def test_legacy_report_with_raw_profile_id_is_accepted(project, tools):
    _, _, out = project
    _set_report_voice(out, {"speaker_profile_id": CONFIG.speaker_profile_id})
    result = do_assemble(project, tools, expected_speaker_profile=CONFIG.speaker_profile_id)
    assert result.status == READY, [c.detail for c in result.checks if not c.passed]


def test_report_for_another_speaker_profile_is_rejected(project, tools):
    _, _, out = project
    _set_report_voice(out, {"speaker_profile_sha256": speaker_profile_digest("11111111-2222-3333-4444-555555555555")})
    result = do_assemble(project, tools)
    assert_failed_before_assembly(result, out, "Accepted WAVs use the READY Personal Voice configuration")
    assert CONFIG.speaker_profile_id not in json.dumps(result.report)


def test_missing_ffmpeg_fails_with_setup_instructions(project, tmp_path):
    manifest, video, out = project
    result = assemble(manifest, video, out, ffmpeg=tmp_path / "missing" / "ffmpeg.exe")
    assert result.status == FAILED
    assert SETUP_HELP in result.report["errors"]
    assert not result.checks[0].passed


def test_temporary_files_are_cleaned_up_unless_debugging(project, tools):
    _, _, out = project
    assert do_assemble(project, tools).status == READY
    assert not leftover_temp_dirs(out)
    result = do_assemble(project, tools, debug=True)
    kept = leftover_temp_dirs(out)
    assert len(kept) == 1 and (kept[0] / "master.wav").is_file()
    assert result.report["temporary_directory"] == str(kept[0])


class LeakyBackend(FFmpegBackend):
    """Simulates a broken mix: muxes the original audio instead of the constructed track."""

    def mux(self, video, audio, dst, **kwargs):
        return super().mux(video, video, dst, **kwargs)


def test_failed_post_validation_keeps_existing_output_and_reports_failed(project, tools):
    manifest, video, out = project
    output = out / "source video_PersonalVoice.mp4"
    output.write_bytes(b"previous good output")
    result = do_assemble(project, tools, backend=LeakyBackend(tools))
    assert result.status == FAILED and result.output is None
    post = checks_by_name(result.checks)
    assert not post["No original presenter audio outside preserve regions"]
    assert not post["Narration intervals contain the accepted Personal Voice narration"]
    assert output.read_bytes() == b"previous good output"
    assert not leftover_temp_dirs(out)
    assert result.report["review_status"] is None and result.report["manual_review"] == []


def test_existing_output_safety(project, tools):
    manifest, video, out = project
    refused = assemble(manifest, video, out, output=video, backend=FFmpegBackend(tools))
    assert refused.status == FAILED
    assert not checks_by_name(refused.checks)["Output path is safe"]
    output = out / "source video_PersonalVoice.mp4"
    output.write_bytes(b"old")
    replaced = do_assemble(project, tools)
    assert replaced.status == READY and output.stat().st_size > 1000


def test_cli_assemble(project, tools, monkeypatch, capsys):
    manifest, video, out = project
    manifest_path = out / "m.json"
    manifest_path.write_text(json.dumps(manifest_data(
        narration("N1", "00:00:00.500", 1.5),
        preserve("P1", "00:00:02.000", "00:00:04.000"),
        narration("N2", "00:00:04.200", 1.5),
    )), encoding="utf-8")  # fmt: skip
    monkeypatch.setenv("VOICE_POLISH_FFMPEG", str(tools.ffmpeg))
    monkeypatch.delenv("PERSONAL_VOICE_SPEAKER_PROFILE_ID", raising=False)
    monkeypatch.setattr(cli, "load_dotenv_file", lambda path: None)
    code = cli.main(["assemble", "--manifest", str(manifest_path), "--video", str(video), "--out-dir", str(out)])
    printed = capsys.readouterr().out
    assert code == cli.EXIT_OK and REVIEW_STATUS in printed
    set_report_status(out, "FAILED")
    assert cli.main(["assemble", "--manifest", str(manifest_path), "--video", str(video), "--out-dir", str(out)]) == cli.EXIT_FAILED
    assert cli.main(["assemble", "--manifest", str(out / "missing.json"), "--video", str(video)]) == cli.EXIT_CONFIG


# --- padded WAVs and base-model identity in assembly --------------------------------------------


class PaddedToneVoice:
    """Tone "speech" followed by long service-style padding that runs past the window."""

    def __call__(self, text: str, path: Path, rate: float | None) -> Path:
        sr = 24000
        t = np.arange(round(1.2 / (rate or 1.0) * sr)) / sr
        body = np.concatenate([np.zeros(round(0.05 * sr)), 0.3 * np.sin(2 * np.pi * 1000 * t), np.zeros(round(0.6 * sr))])
        path.parent.mkdir(parents=True, exist_ok=True)
        with wave.open(str(path), "wb") as handle:
            handle.setnchannels(1)
            handle.setsampwidth(2)
            handle.setframerate(sr)
            handle.writeframes((body * 32767).astype("<i2").tobytes())
        return path


def test_assembly_with_padded_wavs_is_ready_and_keeps_preserve_and_video_end_clean(fixture_media, tools, tmp_path):
    manifest, video, _ = fixture_media
    out = tmp_path / "padded"
    batch = run_batch(
        manifest,
        PaddedToneVoice(),
        out,
        limits=RateLimits(1.1, 1.15),
        tolerance_seconds=0.0,
        max_attempts=3,
        debug=False,
        log=lambda _m: None,
        artifacts=ArtifactIndex(out),
        voice=voice_fingerprint(CONFIG),
    )
    assert [r.final_rate for r in batch.narration] == [1.0, 1.0]  # speech fits; padding forced no speed-up
    assert all(r.padding_beyond_window == pytest.approx(0.35, abs=0.01) for r in batch.narration)
    write_reports(batch, CONFIG)
    original = {p.name: p.read_bytes() for p in (out / "audio").glob("*.wav")}

    result = assemble(manifest, video, out, backend=FFmpegBackend(tools))
    assert result.status == READY, result.report["errors"] + [c.detail for c in result.checks if not c.passed]
    rows = {s["id"]: s for s in result.report["segments"]}
    assert rows["N1"]["padding_beyond_window"] == pytest.approx(0.35, abs=0.01)
    assert rows["N1"]["padding_trimmed_seconds"] == pytest.approx(0.35, abs=0.01)  # stopped at P1's start
    assert rows["N2"]["padding_trimmed_seconds"] == pytest.approx(0.05, abs=0.01)  # stopped at the video end
    assert rows["P1"]["output_correlation_with_original"] > 0.99
    assert result.report["video_verification"]["presenter_leakage_gain"] == pytest.approx(0.0, abs=0.01)
    assert {p.name: p.read_bytes() for p in (out / "audio").glob("*.wav")} == original  # WAVs never cropped


def test_assembly_rejects_artifacts_from_a_different_base_model(project, tools):
    _, _, out = project  # artifacts were synthesized with the MAI-Voice-2 default
    result = do_assemble(project, tools, expected_base_model="DragonLatestNeural")
    assert_failed_before_assembly(result, out, "Accepted WAVs use the READY Personal Voice configuration")
    detail = next(c for c in result.checks if c.name == "Accepted WAVs use the READY Personal Voice configuration").detail
    assert "MAI-Voice-2" in detail and "DragonLatestNeural" in detail
    assert do_assemble(project, tools, expected_base_model="MAI-Voice-2").status == READY


def test_assembly_requires_the_requested_expressive_style(project, tools):
    _, _, out = project  # neutral artifacts
    happy = {"style": "happiness", "styledegree": 0.8}
    result = do_assemble(project, tools, expected_style=happy)
    assert_failed_before_assembly(result, out, "Accepted WAVs use the READY Personal Voice configuration")
    detail = next(c for c in result.checks if c.name == "Accepted WAVs use the READY Personal Voice configuration").detail
    assert "neutral style" in detail and "happiness 0.8 was requested" in detail
