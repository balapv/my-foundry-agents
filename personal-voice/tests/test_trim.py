"""Offline tests for post-assembly trimming: cut planning, timeline mapping and safety checks."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from test_assembly import ToneVoice, tools  # noqa: F401  (tools is a pytest fixture)
from test_batch import manifest_data, narration
from test_voice_polish import CONFIG
from voice_polish.artifacts import ArtifactIndex, voice_fingerprint
from voice_polish.assembly import ASSEMBLY_JSON, assemble
from voice_polish.batch import run_batch
from voice_polish.ffmpeg import FFmpegBackend
from voice_polish.manifest import parse_manifest
from voice_polish.matching import RateLimits
from voice_polish.report import write_reports

from voice_polish.trim import (
    Cut,
    Protected,
    SegmentSpan,
    TrimError,
    build_trim_report,
    check_plan,
    expected_duration_checks,
    kept_frame_ranges,
    map_time,
    parse_cut_list,
    plan_cuts,
    render_trim_markdown,
    select_expression,
    segment_mapping,
    trim,
)

FPS = 30


def cut(start: float, end: float, cid: str = "c") -> Cut:
    return Cut(cid, start, end, start, end, "static")


def span(sid: str, start: float, end: float) -> SegmentSpan:
    return SegmentSpan(sid, start, end, start, end, round(start * 48000), round(end * 48000))


def test_plan_accumulates_shift_and_maps_times():
    plan = plan_cuts([cut(10.0, 12.0, "b"), cut(2.0, 3.0, "a")], FPS, 600)  # unsorted input
    assert [p.cut.id for p in plan] == ["a", "b"]
    assert [(p.start_frame, p.end_frame) for p in plan] == [(60, 90), (300, 360)]
    assert [p.shift_before for p in plan] == [0.0, 1.0]
    assert plan[1].shift_after == pytest.approx(3.0)
    assert plan[1].output_time == pytest.approx(9.0)  # join position in the trimmed video
    assert map_time(1.0, plan) == 1.0
    assert map_time(2.5, plan) is None  # removed
    assert map_time(3.0, plan) == pytest.approx(2.0)
    assert map_time(15.0, plan) == pytest.approx(12.0)
    assert kept_frame_ranges(plan, 600) == [(0, 60), (90, 300), (360, 600)]
    assert select_expression(plan) == "not(between(n,60,89)+between(n,300,359))"


@pytest.mark.parametrize(
    "cuts, message",
    [
        ([cut(1.01, 2.0)], "frame boundary"),
        ([cut(1.0, 3.0), cut(2.0, 4.0)], "overlaps"),
        ([cut(1.0, 30.0)], "within the video"),
        ([cut(2.0, 2.0)], "after remove_start"),
    ],
)
def test_plan_rejects_unaligned_overlapping_or_out_of_range_cuts(cuts, message):
    with pytest.raises(TrimError, match=message):
        plan_cuts(cuts, FPS, 600)


def test_check_plan_blocks_cuts_into_narration_protected_ranges_or_too_short_pauses():
    spans = [span("A", 0.0, 4.0), span("B", 8.0, 12.0)]
    safe, rows = check_plan(plan_cuts([cut(5.0, 7.0)], FPS, 600), spans, [], 20.0)
    assert all(c.passed for c in safe)
    assert rows[0]["retained_before_seconds"] == 1.0 and rows[0]["retained_after_seconds"] == 1.0
    assert rows[0]["previous_segment"] == "A" and rows[0]["next_segment"] == "B"

    into_speech, _ = check_plan(plan_cuts([cut(3.0, 6.0)], FPS, 600), spans, [], 20.0)
    guarded, _ = check_plan(plan_cuts([cut(5.0, 7.0)], FPS, 600), spans, [Protected(6.5, 7.5, "agent wait")], 20.0)
    tight, _ = check_plan(plan_cuts([cut(4.1, 7.8)], FPS, 600), spans, [], 20.0)
    assert not into_speech[0].passed
    assert not guarded[1].passed
    assert not tight[2].passed


def test_segment_mapping_shifts_clips_after_each_cut():
    plan = plan_cuts([cut(5.0, 7.0)], FPS, 600)
    rows = segment_mapping([span("A", 0.0, 4.0), span("B", 8.0, 12.0)], plan)
    assert [(r["id"], r["new_start"], r["shift"], r["clip_intact"]) for r in rows] == [
        ("A", 0.0, 0.0, True),
        ("B", 6.0, 2.0, True),
    ]


def test_parse_cut_list_requires_reason_and_ranges():
    base = {"project": "p", "input_video": "in.mp4", "output_video": "out.mp4", "assembly_report": "a.json", "fps": 30}
    ok = parse_cut_list({**base, "cuts": [{"original_range": [1, 2], "remove_start": 1.0, "remove_end": 2.0, "reason": "static"}]})
    assert ok.cuts[0].id == "cut-1"
    with pytest.raises(TrimError, match="reason"):
        parse_cut_list({**base, "cuts": [{"original_range": [1, 2], "remove_start": 1.0, "remove_end": 2.0}]})
    with pytest.raises(TrimError, match="fps"):
        parse_cut_list({**base, "fps": 29.97, "cuts": []})


def test_expected_durations_in_the_cut_list_are_enforced_to_half_a_frame():
    base = {"project": "p", "input_video": "in.mp4", "output_video": "out.mp4", "assembly_report": "a.json", "fps": 30,
            "cuts": [{"original_range": [1, 2], "remove_start": 1.0, "remove_end": 2.0, "reason": "static"}]}  # fmt: skip
    cl = parse_cut_list({**base, "expected_input_duration": 20.0, "expected_output_duration": 19.0})
    assert all(c.passed for c in expected_duration_checks(cl, 600, 570, FPS))
    failed = expected_duration_checks(cl, 600, 569, FPS)
    assert [c.passed for c in failed] == [True, False]
    assert expected_duration_checks(parse_cut_list(base), 600, 1, FPS) == []  # optional


def test_failed_plan_report_renders_unmapped_segments():
    cl = parse_cut_list({"project": "p", "input_video": "in.mp4", "output_video": "out.mp4", "assembly_report": "a.json",
                         "fps": 30, "cuts": [{"original_range": [1, 3], "remove_start": 1.0, "remove_end": 3.0, "reason": "static"}]})  # fmt: skip
    plan = plan_cuts(cl.cuts, FPS, 600)
    spans = [span("A", 1.5, 2.5)]
    checks, rows = check_plan(plan, spans, [], 20.0)
    ctx = {"cut_list": cl, "input": "in.mp4", "output": "out.mp4", "crf": 16, "preset": "slow", "audio_bitrate": "192k",
           "fps": FPS, "total_frames": 600, "plan": plan, "cut_rows": rows, "mapping": segment_mapping(spans, plan)}  # fmt: skip
    report = build_trim_report(ctx, "FAILED", checks, [], ["Cut plan is unsafe; nothing was written"], None)
    assert report["segments"][0]["shift"] is None and report["output_video"] is None
    assert "| A | 00:00:01.500 | — | removed |" in render_trim_markdown(report)


# --- end-to-end trim of a synthetic narrated video (needs FFmpeg) -------------------------------


@pytest.fixture(scope="module")
def narrated(tools, tmp_path_factory):
    """A READY 6 s narrated MP4 (two tone clips at 0.5 s and 4.2 s, silence elsewhere) and its assembly report."""
    root = tmp_path_factory.mktemp("trim")
    video = root / "source.mp4"
    subprocess.run(
        [
            str(tools.ffmpeg), "-nostdin", "-loglevel", "error", "-y",
            "-f", "lavfi", "-i", "testsrc2=size=160x90:rate=30:duration=6",
            "-f", "lavfi", "-i", "sine=frequency=440:sample_rate=48000:duration=6",
            "-ac", "2", "-c:v", "mpeg4", "-q:v", "5", "-c:a", "aac", "-b:a", "128k", str(video),
        ],
        check=True,
    )  # fmt: skip
    manifest = parse_manifest(manifest_data(narration("N1", "00:00:00.500", 1.5), narration("N2", "00:00:04.200", 1.5)))
    out = root / "out"
    batch = run_batch(
        manifest, ToneVoice(), out, limits=RateLimits(1.1, 1.15), tolerance_seconds=0.0, max_attempts=3,
        debug=False, log=lambda _m: None, artifacts=ArtifactIndex(out), voice=voice_fingerprint(CONFIG),
    )  # fmt: skip
    write_reports(batch, CONFIG)
    result = assemble(manifest, video, out, backend=FFmpegBackend(tools))
    assert result.status == "READY", result.report["errors"]
    return result.output, out / ASSEMBLY_JSON


def cut_list_for(narrated, tmp_path, cuts):
    video, report = narrated
    data = {
        "project": "trim-e2e",
        "input_video": str(video),
        "output_video": str(tmp_path / "trimmed.mp4"),
        "assembly_report": str(report),
        "fps": FPS,
        "expected_input_duration": 6.0,
        "cuts": cuts,
        "protected": [{"start": 4.0, "end": 4.1, "reason": "visual transition"}],
    }
    return parse_cut_list(data)


def run_trim(cut_list, tmp_path, tools):
    return trim(
        cut_list,
        input_video=Path(cut_list.input_video),
        output=Path(cut_list.output_video),
        assembly_report=Path(cut_list.assembly_report),
        out_dir=tmp_path,
        ffmpeg=str(tools.ffmpeg),
        preset="ultrafast",
    )


def test_trim_removes_a_silent_gap_and_keeps_narration_in_sync(narrated, tmp_path, tools):
    source_bytes = narrated[0].read_bytes()
    cl = cut_list_for(narrated, tmp_path, [{"id": "gap", "original_range": [1.8, 3.9], "remove_start": 2.0, "remove_end": 3.5, "reason": "static"}])
    result = run_trim(cl, tmp_path, tools)
    failed = [f"{c.name}: {c.detail}" for c in result.checks if not c.passed]
    assert result.status == "READY", result.report["errors"] + failed
    assert result.output.is_file() and narrated[0].read_bytes() == source_bytes  # input never modified
    summary = result.report["summary"]
    assert (summary["output_frames"], summary["removed_frames"], summary["output_duration"]) == (135, 45, 4.5)
    starts = {s["id"]: (s["new_start"], s["shift"]) for s in result.report["segments"]}
    assert starts["N1"] == pytest.approx((0.5, 0.0)) and starts["N2"] == pytest.approx((2.7, 1.5))
    assert result.json_report.is_file() and result.md_report.is_file()


@pytest.mark.parametrize(
    "remove, check",
    [
        ((1.0, 2.5), "No cut touches a placed narration clip"),
        ((3.0, 4.1), "No cut touches a protected range"),
    ],
)
def test_trim_refuses_unsafe_cuts_without_writing_output(narrated, tmp_path, tools, remove, check):
    cl = cut_list_for(narrated, tmp_path, [{"id": "bad", "original_range": list(remove), "remove_start": remove[0], "remove_end": remove[1], "reason": "static"}])
    result = run_trim(cl, tmp_path, tools)
    assert result.status == "FAILED"
    assert not (tmp_path / "trimmed.mp4").exists()
    assert any(c.name.startswith(check) and not c.passed for c in result.checks)
