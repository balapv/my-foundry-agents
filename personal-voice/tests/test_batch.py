"""Phase 3 offline tests: narration manifest, batch synthesis, and QC reports."""

from __future__ import annotations

import copy
import dataclasses
import json
from pathlib import Path

import pytest

from test_voice_polish import CONFIG, VALID_ENV, make_wav
from voice_polish import cli
from voice_polish.artifacts import (
    ARTIFACT_INDEX,
    ArtifactIndex,
    adopt_from_report,
    speaker_profile_digest,
    voice_fingerprint,
)
from voice_polish.batch import (
    OverallStatus,
    SegmentStatus,
    rewrite_diagnostics,
    run_batch,
)
from voice_polish.manifest import (
    ManifestError,
    NarrationSegment,
    PreserveSegment,
    format_timestamp,
    load_manifest,
    parse_manifest,
    parse_timestamp,
)
from voice_polish.matching import MatchResult, RateLimits, Status
from voice_polish.report import JSON_REPORT, MARKDOWN_REPORT, build_report, render_markdown, write_reports
from voice_polish.synthesis import SynthesisError

PROJECT_DIR = Path(__file__).resolve().parent.parent
CONTOSO = PROJECT_DIR / "manifests" / "contoso-air.json"


def manifest_data(*segments: dict) -> dict:
    return {"project": "demo", "segments": list(segments)}


def narration(seg_id: str, start: str, window: float, text: str | None = None, **extra) -> dict:
    return {"id": seg_id, "start": start, "max_duration": window, "text": text or f"Text of {seg_id}.", **extra}


def preserve(seg_id: str, start: str, end: str) -> dict:
    return {"id": seg_id, "start": start, "end": end, "preserve_original_audio": True}


def errors_of(data: dict) -> list[str]:
    with pytest.raises(ManifestError) as exc:
        parse_manifest(data)
    return exc.value.errors


class FakeVoice:
    """Speaks each text at its configured natural duration; ``duration = natural / rate``.

    ``naturals`` maps text to a natural duration, or to a list consumed one value per call to
    simulate run-to-run variation. Texts in ``failing`` raise ``SynthesisError``.
    """

    def __init__(self, naturals: dict[str, float | list[float]], failing: set[str] = frozenset()):
        self.naturals = {k: (list(v) if isinstance(v, list) else v) for k, v in naturals.items()}
        self.failing = failing
        self.calls: list[tuple[str, float | None]] = []

    def __call__(self, text: str, path: Path, rate: float | None) -> Path:
        self.calls.append((text, rate))
        if text in self.failing:
            raise SynthesisError("Personal Voice synthesis was canceled: speaker profile not found.")
        natural = self.naturals[text]
        if isinstance(natural, list):
            natural = natural.pop(0) if len(natural) > 1 else natural[0]
        path.parent.mkdir(parents=True, exist_ok=True)
        make_wav(path, natural / (rate or 1.0))
        return path


# --- manifest parsing and validation ------------------------------------------------------------


def test_contoso_manifest_is_valid():
    manifest = load_manifest(CONTOSO)
    assert manifest.project == "contoso-air"
    assert len(manifest.narration) == 20
    assert [s.id for s in manifest.preserve] == ["PRESERVE-01"]
    vo02b = next(s for s in manifest.narration if s.id == "VO-02B")
    assert vo02b.start_ms == 25_000 and vo02b.max_duration_seconds == 10.0
    assert "file search" in vo02b.required_concepts


def test_valid_manifest_parses_types_and_sorts_by_start():
    data = manifest_data(
        narration("B", "00:00:10", 5, required_concepts=["policy"]),
        preserve("KEEP", "00:00:05", "00:00:10"),
        narration("A", "00:00:00.000", 4.5),
    )
    manifest = parse_manifest(data)
    assert [s.id for s in manifest.segments] == ["A", "KEEP", "B"]
    a, keep, b = manifest.segments
    assert isinstance(a, NarrationSegment) and a.max_duration_ms == 4500 and a.end_ms == 4500
    assert isinstance(keep, PreserveSegment) and keep.end_ms == 10_000
    assert b.required_concepts == ("policy",)


def test_explicit_segment_type_is_supported():
    data = manifest_data(
        {**narration("A", "00:00:00", 2), "type": "narration"},
        {**preserve("P", "00:00:02", "00:00:03"), "type": "preserve"},
    )
    assert [s.kind for s in parse_manifest(data).segments] == ["narration", "preserve"]


@pytest.mark.parametrize(
    ("value", "ms"),
    [("00:00:00", 0), ("00:02:18", 138_000), ("01:00:01.5", 3_601_500), ("0:04:24.25", 264_250), ("00:00:07.123", 7123)],
)
def test_timestamp_parsing(value, ms):
    assert parse_timestamp(value) == ms


@pytest.mark.parametrize("value", ["2:18", "00:60:00", "00:00:61", "00:00:01.1234", "1:2:3", "", 12, None, "00:00:-1"])
def test_malformed_timestamps_are_rejected(value):
    with pytest.raises(ValueError):
        parse_timestamp(value)


def test_timestamp_round_trip():
    assert format_timestamp(parse_timestamp("00:05:07.250")) == "00:05:07.250"


def test_duplicate_ids_are_rejected_case_insensitively():
    errors = errors_of(manifest_data(narration("VO-01", "00:00:00", 2), narration("vo-01", "00:00:05", 2)))
    assert any("duplicate segment id 'vo-01'" in e for e in errors)


@pytest.mark.parametrize("window", [0, -3, "4", True, float("nan"), None])
def test_invalid_narration_windows(window):
    seg = narration("A", "00:00:00", 1)
    seg["max_duration"] = window
    if window is None:
        del seg["max_duration"]
    errors = errors_of(manifest_data(seg))
    assert any("max_duration" in e for e in errors)


def test_preserve_end_must_be_after_start():
    errors = errors_of(manifest_data(narration("A", "00:00:00", 1), preserve("P", "00:00:10", "00:00:10")))
    assert any("end 00:00:10 must be after start" in e for e in errors)


def test_overlapping_narration_is_rejected():
    errors = errors_of(manifest_data(narration("A", "00:00:00", 6), narration("B", "00:00:05", 2)))
    assert any("narration segments overlap" in e and "A" in e and "B" in e for e in errors)


def test_abutting_segments_do_not_overlap():
    data = manifest_data(narration("A", "00:00:00", 5), preserve("P", "00:00:05", "00:00:09"), narration("B", "00:00:09", 1))
    assert len(parse_manifest(data).segments) == 3


def test_narration_overlapping_preserve_is_rejected():
    errors = errors_of(manifest_data(narration("A", "00:00:40", 8), preserve("P", "00:00:47", "00:02:16")))
    assert any("narration overlaps a preserve segment" in e for e in errors)


@pytest.mark.parametrize("text", [None, "", "   "])
def test_missing_narration_text_is_rejected(text):
    seg = narration("A", "00:00:00", 2)
    seg["text"] = text
    if text is None:
        del seg["text"]
    assert any("missing narration text" in e for e in errors_of(manifest_data(seg)))


def test_missing_fields_and_unknown_types_are_all_reported():
    errors = errors_of(
        {
            "segments": [
                {"start": "00:00:00", "max_duration": 1, "text": "x"},
                {"id": "B", "max_duration": 1, "text": "x"},
                {"id": "C", "start": "00:00:09", "preserve_original_audio": True},
                {"id": "D", "start": "00:00:20", "type": "music"},
                {"id": "E", "start": "00:00:30", "max_duration": 1, "text": "x", "voice": "en-US-AvaNeural"},
            ]
        }
    )
    joined = "\n".join(errors)
    for expected in (
        "missing required field 'project'",
        "missing required field 'id'",
        "segment 'B': missing required field 'start'",
        "segment 'C': missing required field 'end'",
        "segment 'D': unsupported segment type 'music'",
        "segment 'E': unknown field 'voice'",
    ):
        assert expected in joined


def test_manifest_requires_narration_and_safe_ids():
    assert any("no narration segments" in e for e in errors_of(manifest_data(preserve("P", "00:00:00", "00:00:05"))))
    assert any("id may contain only" in e for e in errors_of(manifest_data(narration("../evil", "00:00:00", 1))))


def test_load_manifest_reports_unreadable_files(tmp_path):
    with pytest.raises(ManifestError, match="not found"):
        load_manifest(tmp_path / "missing.json")
    bad = tmp_path / "bad.json"
    bad.write_text("{not json", encoding="utf-8")
    with pytest.raises(ManifestError, match="not valid JSON"):
        load_manifest(bad)


# --- batch processing ---------------------------------------------------------------------------

FIT = "This fits naturally."
SLIGHTLY_LONG = "This is a little long."
TOO_LONG = "This is far too long for its window."
BROKEN = "This cannot be synthesized."


def mixed_manifest():
    return parse_manifest(
        manifest_data(
            narration("VO-01", "00:00:00", 4, FIT),
            narration("VO-02", "00:00:04", 10, SLIGHTLY_LONG),
            preserve("KEEP-01", "00:00:14", "00:00:20"),
            narration(
                "VO-03", "00:00:20", 12, TOO_LONG, required_concepts=["company policy", "live business systems"]
            ),
        )
    )


def test_successful_batch_is_ready_and_uses_deterministic_filenames(tmp_path):
    voice = FakeVoice({FIT: 3.5, SLIGHTLY_LONG: 9.0, TOO_LONG: 11.0})
    result = run_batch(mixed_manifest(), voice, tmp_path)
    assert result.overall_status is OverallStatus.READY
    assert all(r.status is SegmentStatus.ACCEPTED for r in result.narration)
    assert sorted(p.name for p in (tmp_path / "audio").iterdir()) == ["VO-01.wav", "VO-02.wav", "VO-03.wav"]
    assert [r.output_path for r in result.narration] == [tmp_path / "audio" / f"VO-0{i}.wav" for i in (1, 2, 3)]
    assert all(rate is None for _, rate in voice.calls), "fitting narration must stay at the natural rate"
    first = result.narration[0]
    assert first.match.unused_window == pytest.approx(0.5, abs=1e-3)


def test_preserve_segments_are_never_synthesized(tmp_path):
    voice = FakeVoice({FIT: 3.5, SLIGHTLY_LONG: 9.0, TOO_LONG: 11.0})
    result = run_batch(mixed_manifest(), voice, tmp_path)
    assert len(voice.calls) == 3
    assert [getattr(e, "id", None) or e.segment.id for e in result.timeline()] == ["VO-01", "VO-02", "KEEP-01", "VO-03"]
    report = build_report(result)
    keep = next(s for s in report["segments"] if s["id"] == "KEEP-01")
    assert keep == {
        "id": "KEEP-01",
        "type": "preserve",
        "start": "00:00:14.000",
        "end": "00:00:20.000",
        "status": "PRESERVE_ORIGINAL",
    }


def test_mixed_batch_continues_past_rewrite_required(tmp_path):
    voice = FakeVoice({FIT: 3.5, SLIGHTLY_LONG: 10.6, TOO_LONG: 13.64})
    result = run_batch(mixed_manifest(), voice, tmp_path)
    statuses = [r.status for r in result.narration]
    assert statuses == [SegmentStatus.ACCEPTED, SegmentStatus.ACCEPTED, SegmentStatus.REWRITE_REQUIRED]
    assert result.overall_status is OverallStatus.REWRITE_REQUIRED
    sped_up = result.narration[1].match
    assert 1.0 < sped_up.final_rate <= 1.10 and sped_up.final_duration <= 10.0
    rewrite = result.narration[2]
    assert rewrite.output_path is None and not (tmp_path / "audio" / "VO-03.wav").exists()
    assert rewrite.synthesis_calls == 1, "no hurried attempt is synthesized when a rewrite is required"
    assert result.synthesis_calls == len(voice.calls) == 1 + 2 + 1


def test_batch_never_accepts_any_overrun_by_default(tmp_path):
    manifest = parse_manifest(manifest_data(narration("VO-13", "00:00:00", 1, "Thanks for watching.")))
    result = run_batch(manifest, FakeVoice({"Thanks for watching.": 1.2}), tmp_path)
    assert result.narration[0].status is SegmentStatus.REWRITE_REQUIRED
    assert result.overall_status is OverallStatus.REWRITE_REQUIRED


def test_batch_attempts_are_bounded(tmp_path):
    # Every rate change is cancelled out by noise, so the segment never fits.
    manifest = parse_manifest(manifest_data(narration("A", "00:00:00", 10, SLIGHTLY_LONG)))
    voice = FakeVoice({SLIGHTLY_LONG: [10.5, 10.9, 11.0, 11.0]})
    result = run_batch(manifest, voice, tmp_path, max_attempts=3)
    item = result.narration[0]
    assert item.status in (SegmentStatus.NOT_CONVERGED, SegmentStatus.REWRITE_REQUIRED)
    assert len(voice.calls) <= 3
    assert item.rewrite is not None, "editorial results always carry rewrite diagnostics"
    assert result.overall_status is OverallStatus.REWRITE_REQUIRED


def test_failed_synthesis_stops_batch_and_reports_failed(tmp_path):
    manifest = parse_manifest(
        manifest_data(
            narration("VO-01", "00:00:00", 4, FIT),
            narration("VO-02", "00:00:04", 4, BROKEN),
            narration("VO-03", "00:00:08", 4, FIT + " Again."),
        )
    )
    voice = FakeVoice({FIT: 3.0, FIT + " Again.": 3.0}, failing={BROKEN})
    result = run_batch(manifest, voice, tmp_path)
    assert [r.status for r in result.narration] == [
        SegmentStatus.ACCEPTED,
        SegmentStatus.SYNTHESIS_FAILED,
        SegmentStatus.NOT_PROCESSED,
    ]
    assert result.overall_status is OverallStatus.FAILED
    assert "speaker profile not found" in result.narration[1].reason
    assert "VO-02" in result.narration[2].reason
    assert len(voice.calls) == 2
    assert not (tmp_path / "audio" / "VO-02.wav").exists()


def test_unexpected_errors_fail_the_batch(tmp_path):
    manifest = parse_manifest(manifest_data(narration("A", "00:00:00", 4, FIT)))

    def explode(text, path, rate):
        raise RuntimeError("disk full")

    result = run_batch(manifest, explode, tmp_path)
    assert result.narration[0].status is SegmentStatus.SYNTHESIS_FAILED
    assert "disk full" in result.narration[0].reason
    assert result.overall_status is OverallStatus.FAILED


def test_failed_or_rewrite_segment_keeps_previously_accepted_wav(tmp_path):
    audio = tmp_path / "audio"
    audio.mkdir()
    accepted = make_wav(audio / "VO-03.wav", 11.5)
    broken_before = make_wav(audio / "VO-02.wav", 3.0)
    manifest = parse_manifest(
        manifest_data(
            narration("VO-01", "00:00:00", 4, FIT),
            narration("VO-03", "00:00:04", 12, TOO_LONG),
            narration("VO-02", "00:00:16", 4, BROKEN),
        )
    )
    result = run_batch(manifest, FakeVoice({FIT: 3.0, TOO_LONG: 14.0}, failing={BROKEN}), tmp_path)
    assert (audio / "VO-03.wav").read_bytes() == accepted
    assert (audio / "VO-02.wav").read_bytes() == broken_before
    by_id = {r.segment.id: r for r in result.narration}
    assert by_id["VO-03"].previous_output_retained and by_id["VO-02"].previous_output_retained
    assert not by_id["VO-01"].previous_output_retained


def test_output_directories_and_cleanup(tmp_path):
    out = tmp_path / "nested" / "project"
    voice = FakeVoice({FIT: 3.5, SLIGHTLY_LONG: 10.6, TOO_LONG: 13.64})
    result = run_batch(mixed_manifest(), voice, out)
    write_reports(result, CONFIG)
    assert sorted(p.name for p in out.iterdir()) == ["audio", JSON_REPORT, MARKDOWN_REPORT]
    assert sorted(p.name for p in (out / "audio").iterdir()) == ["VO-01.wav", "VO-02.wav"]


def test_debug_keeps_attempts_per_segment(tmp_path):
    voice = FakeVoice({FIT: 3.5, SLIGHTLY_LONG: 10.6, TOO_LONG: 13.64})
    run_batch(mixed_manifest(), voice, tmp_path, debug=True)
    attempts = tmp_path / "attempts"
    assert sorted(p.name for p in attempts.iterdir()) == ["VO-01", "VO-02", "VO-03"]
    assert len(list((attempts / "VO-02").glob("attempt_*.wav"))) == 2


# --- rewrite diagnostics ------------------------------------------------------------------------


def test_rewrite_diagnostics_recommend_headroom_not_the_theoretical_minimum():
    segment = NarrationSegment("VO-10", 0, 12_000, " ".join(["word"] * 30))
    match = MatchResult(Status.REWRITE_REQUIRED, "", 12.0, 0.0, RateLimits(), estimated_natural_seconds=13.64, required_rate=1.14)
    d = rewrite_diagnostics(segment, match, RateLimits())
    theoretical = (1 - 12.0 * 1.10 / 13.64) * 100  # ~3.2%: only fits at exactly the max rate, with no margin
    assert d.reduction_low_percent > theoretical
    assert (d.reduction_low_percent, d.reduction_high_percent) == (10, 13)
    assert d.reduction_label == "approximately 10-13%"
    assert d.recommended_max_natural_seconds == pytest.approx(12.0)
    assert d.required_rate == 1.14 and d.preferred_max_rate == 1.10
    assert d.word_count == 30 and d.suggested_max_words == 26


def test_rewrite_diagnostics_for_a_tiny_window():
    segment = NarrationSegment("VO-13", 0, 1000, "Thanks for watching.")
    match = MatchResult(Status.REWRITE_REQUIRED, "", 1.0, 0.0, RateLimits(), estimated_natural_seconds=1.4, required_rate=1.4)
    d = rewrite_diagnostics(segment, match, RateLimits())
    assert d.reduction_label == "approximately 27-29%"
    assert d.suggested_max_words == 2


# --- reports ------------------------------------------------------------------------------------


def run_mixed(tmp_path):
    voice = FakeVoice({FIT: 3.5, SLIGHTLY_LONG: 10.6, TOO_LONG: 13.64})
    return run_batch(mixed_manifest(), voice, tmp_path)


def test_json_report_contents(tmp_path):
    result = run_mixed(tmp_path)
    json_path, _ = write_reports(result, CONFIG)
    report = json.loads(json_path.read_text(encoding="utf-8"))
    assert report["overall_status"] == "REWRITE_REQUIRED"
    assert report["voice"]["speaker_profile"] == "configured"
    assert report["voice"]["speaker_profile_sha256"] == speaker_profile_digest(CONFIG.speaker_profile_id)
    assert report["summary"] == {
        "narration_segments": 3,
        "accepted": 2,
        "reused": 0,
        "rewrite_required": 1,
        "not_converged": 0,
        "synthesis_failed": 0,
        "not_processed": 0,
        "preserve_segments": 1,
        "synthesis_calls": 4,
    }
    first = report["segments"][0]
    for key in (
        "id", "start", "available_duration", "text", "natural_duration", "final_duration", "final_rate",
        "model", "audio_duration", "speech_duration", "leading_silence", "trailing_silence", "unused_window",
        "padding_beyond_window", "synthesis_attempts", "status", "reason", "output",
    ):
        assert key in first
    assert first["output"] == "audio/VO-01.wav"
    assert first["final_rate"] == 1.0 and first["unused_window"] == pytest.approx(0.5, abs=1e-3)
    assert first["reason"] == "Natural narration fits within available window."


def test_report_preserves_required_concepts_and_rewrite_diagnostics(tmp_path):
    report = build_report(run_mixed(tmp_path), CONFIG)
    vo03 = next(s for s in report["segments"] if s["id"] == "VO-03")
    assert vo03["status"] == "REWRITE_REQUIRED" and vo03["output"] is None
    assert vo03["required_concepts"] == ["company policy", "live business systems"]
    rewrite = vo03["rewrite"]
    assert rewrite["estimated_required_rate"] == 1.14
    assert rewrite["preferred_max_rate"] == 1.10
    assert rewrite["recommended_max_natural_duration"] == 12.0
    assert rewrite["estimated_reduction"] == "approximately 10-13%"
    assert rewrite["measured_natural_duration"] == pytest.approx(13.64, abs=1e-3)

    markdown = render_markdown(report)
    assert "**Overall status: REWRITE_REQUIRED**" in markdown
    assert "## Rewrite required" in markdown
    assert "Estimated reduction required: approximately 10-13%" in markdown
    assert "Required concepts: company policy, live business systems" in markdown
    assert "| KEEP-01 | 00:00:14.000 | until 00:00:20.000 |" in markdown


def test_markdown_lists_failures(tmp_path):
    manifest = parse_manifest(manifest_data(narration("A", "00:00:00", 4, BROKEN), narration("B", "00:00:04", 4, FIT)))
    result = run_batch(manifest, FakeVoice({FIT: 3.0}, failing={BROKEN}), tmp_path)
    markdown = render_markdown(build_report(result))
    assert "**Overall status: FAILED**" in markdown
    assert "**A** SYNTHESIS_FAILED" in markdown and "**B** NOT_PROCESSED" in markdown


def test_reports_overwrite_previous_reports_atomically(tmp_path):
    (tmp_path / JSON_REPORT).write_text("stale", encoding="utf-8")
    write_reports(run_mixed(tmp_path), CONFIG)
    assert json.loads((tmp_path / JSON_REPORT).read_text(encoding="utf-8"))["project"] == "demo"
    assert not list(tmp_path.glob("*.partial"))


# --- CLI ----------------------------------------------------------------------------------------


@pytest.fixture
def cli_env(monkeypatch):
    for k, v in VALID_ENV.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setattr(cli, "load_dotenv_file", lambda path: None)


def write_manifest(tmp_path: Path, data: dict) -> Path:
    path = tmp_path / "manifest.json"
    path.write_text(json.dumps(data), encoding="utf-8")
    return path


@pytest.mark.parametrize(
    ("naturals", "failing", "code"),
    [
        ({FIT: 3.5, SLIGHTLY_LONG: 9.0, TOO_LONG: 11.0}, set(), cli.EXIT_OK),
        ({FIT: 3.5, SLIGHTLY_LONG: 9.0, TOO_LONG: 14.0}, set(), cli.EXIT_REWRITE_REQUIRED),
        ({FIT: 3.5, TOO_LONG: 11.0}, {SLIGHTLY_LONG}, cli.EXIT_FAILED),
    ],
)
def test_cli_batch_exit_codes_and_reports(cli_env, monkeypatch, tmp_path, capsys, naturals, failing, code):
    data = manifest_data(
        narration("VO-01", "00:00:00", 4, FIT),
        narration("VO-02", "00:00:04", 10, SLIGHTLY_LONG),
        preserve("KEEP-01", "00:00:14", "00:00:20"),
        narration("VO-03", "00:00:20", 12, TOO_LONG),
    )
    voice = FakeVoice(naturals, failing)
    monkeypatch.setattr(cli, "_make_synthesize", lambda config: voice)
    out = tmp_path / "out"
    assert cli.main(["batch", str(write_manifest(tmp_path, data)), "--out-dir", str(out)]) == code
    status = {cli.EXIT_OK: "READY", cli.EXIT_REWRITE_REQUIRED: "REWRITE_REQUIRED", cli.EXIT_FAILED: "FAILED"}[code]
    assert f"Overall status:    {status}" in capsys.readouterr().out
    assert json.loads((out / JSON_REPORT).read_text(encoding="utf-8"))["overall_status"] == status


def test_cli_batch_invalid_manifest_makes_no_synthesis_calls(cli_env, monkeypatch, tmp_path, capsys):
    called = []
    monkeypatch.setattr(cli, "_make_synthesize", lambda config: called.append(config))
    path = write_manifest(tmp_path, manifest_data(narration("A", "00:00:00", 6), narration("A", "00:00:05", 2)))
    assert cli.main(["batch", str(path), "--out-dir", str(tmp_path / "out")]) == cli.EXIT_CONFIG
    err = capsys.readouterr().err
    assert "duplicate segment id" in err and "narration segments overlap" in err
    assert not called and not (tmp_path / "out").exists()


def test_cli_batch_reads_speaker_profile_from_manifest_variable(cli_env, monkeypatch, tmp_path):
    seen = []
    monkeypatch.setattr(cli, "_make_synthesize", lambda config: seen.append(config) or FakeVoice({FIT: 3.0}))
    data = {**manifest_data(narration("A", "00:00:00", 4, FIT)), "voice": {"speaker_profile_id_env": "DEMO_PROFILE"}}
    path = write_manifest(tmp_path, data)

    monkeypatch.delenv("DEMO_PROFILE", raising=False)
    assert cli.main(["batch", str(path), "--out-dir", str(tmp_path / "out")]) == cli.EXIT_CONFIG

    other = "11111111-2222-3333-4444-555555555555"
    monkeypatch.setenv("DEMO_PROFILE", other)
    assert cli.main(["batch", str(path), "--out-dir", str(tmp_path / "out")]) == cli.EXIT_OK
    assert seen[-1].speaker_profile_id == other


def test_cli_batch_rejects_standard_voice_configuration(cli_env, monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("PERSONAL_VOICE_BASE_MODEL", "en-US-AvaNeural")
    monkeypatch.setattr(cli, "_make_synthesize", lambda config: pytest.fail("must not synthesize"))
    path = write_manifest(tmp_path, manifest_data(narration("A", "00:00:00", 4, FIT)))
    assert cli.main(["batch", str(path), "--out-dir", str(tmp_path / "out")]) == cli.EXIT_CONFIG
    assert "CONFIG ERROR" in capsys.readouterr().err


def test_contoso_manifest_runs_offline(cli_env, monkeypatch, tmp_path):
    manifest = load_manifest(CONTOSO)
    voice = FakeVoice({s.text: s.max_duration_seconds * 0.9 for s in manifest.narration})
    monkeypatch.setattr(cli, "_make_synthesize", lambda config: voice)
    out = tmp_path / "contoso-air"
    assert cli.main(["batch", str(CONTOSO), "--out-dir", str(out)]) == cli.EXIT_OK
    assert len(list((out / "audio").glob("*.wav"))) == 20
    report = json.loads((out / JSON_REPORT).read_text(encoding="utf-8"))
    assert [s["id"] for s in report["segments"]][4] == "PRESERVE-01"
    assert report["summary"]["synthesis_calls"] == 20


def test_existing_single_segment_cli_is_unchanged(cli_env, monkeypatch, tmp_path):
    monkeypatch.setattr(cli, "_make_synthesize", lambda config: FakeVoice({FIT: 3.5}))
    assert cli.main(["--text", FIT, "--target-duration", "4", "--out", str(tmp_path / "a.wav")]) == cli.EXIT_OK


def test_copy_of_manifest_data_is_not_mutated():
    data = manifest_data(narration("A", "00:00:00", 4, FIT))
    snapshot = copy.deepcopy(data)
    parse_manifest(data)
    assert data == snapshot


# --- accepted artifact reuse ---------------------------------------------------------------------

VOICE = voice_fingerprint(CONFIG)
ACCEPTABLE = {FIT: 3.5, SLIGHTLY_LONG: 10.6, TOO_LONG: 11.0}


def run_tracked(manifest, fake, out, *, voice=VOICE, **kwargs):
    index, warning = ArtifactIndex.load(out)
    assert warning is None
    return run_batch(manifest, fake, out, artifacts=index, voice=voice, **kwargs)


def audio_bytes(out: Path) -> dict[str, bytes]:
    return {p.name: p.read_bytes() for p in sorted((out / "audio").glob("*.wav"))}


def test_unchanged_accepted_audio_is_reused_without_synthesis(tmp_path):
    first = run_tracked(mixed_manifest(), FakeVoice(ACCEPTABLE), tmp_path)
    assert first.overall_status is OverallStatus.READY and first.reused_count == 0
    before = audio_bytes(tmp_path)

    # A fresh take of VO-02 would now run long; the accepted artifact must not be put at risk.
    fresh = FakeVoice({FIT: 3.9, SLIGHTLY_LONG: 11.5, TOO_LONG: 14.0})
    second = run_tracked(mixed_manifest(), fresh, tmp_path)
    assert second.overall_status is OverallStatus.READY
    assert fresh.calls == [] and second.synthesis_calls == 0 and second.reused_count == 3
    assert audio_bytes(tmp_path) == before
    reused = {r.segment.id: r for r in second.narration}
    assert reused["VO-02"].final_rate == first.narration[1].match.final_rate == pytest.approx(1.06)
    assert reused["VO-01"].unused_window == pytest.approx(0.5, abs=1e-3)

    report = build_report(second, CONFIG)
    assert report["summary"]["reused"] == 3 and report["summary"]["synthesis_calls"] == 0
    seg = next(s for s in report["segments"] if s["id"] == "VO-02")
    assert seg["reused"] and seg["status"] == "ACCEPTED" and seg["final_duration"] == pytest.approx(10.0, abs=1e-3)
    assert seg["reused_artifact"]["attempts_when_accepted"] == 2
    assert "ACCEPTED (reused)" in render_markdown(report)


def test_changed_text_is_regenerated_and_other_segments_are_reused(tmp_path):
    run_tracked(mixed_manifest(), FakeVoice(ACCEPTABLE), tmp_path)
    before = audio_bytes(tmp_path)
    edited = manifest_data(
        narration("VO-01", "00:00:00", 4, FIT),
        narration("VO-02", "00:00:04", 10, "A shorter line."),
        preserve("KEEP-01", "00:00:14", "00:00:20"),
        narration("VO-03", "00:00:20", 12, TOO_LONG),
    )
    fake = FakeVoice({"A shorter line.": 6.0})
    result = run_tracked(parse_manifest(edited), fake, tmp_path)
    assert [text for text, _ in fake.calls] == ["A shorter line."]
    assert [r.reused is not None for r in result.narration] == [True, False, True]
    after = audio_bytes(tmp_path)
    assert after["VO-01.wav"] == before["VO-01.wav"] and after["VO-03.wav"] == before["VO-03.wav"]
    index, _ = ArtifactIndex.load(tmp_path)
    assert index.records["VO-02"].text == "A shorter line." and index.records["VO-02"].rate == 1.0


def test_changed_voice_configuration_regenerates_everything(tmp_path):
    run_tracked(mixed_manifest(), FakeVoice(ACCEPTABLE), tmp_path)
    other = voice_fingerprint(dataclasses.replace(CONFIG, speaker_profile_id="11111111-2222-3333-4444-555555555555"))
    fake = FakeVoice(ACCEPTABLE)
    result = run_tracked(mixed_manifest(), fake, tmp_path, voice=other)
    assert len({text for text, _ in fake.calls}) == 3 and result.reused_count == 0



def test_accepted_artifacts_record_the_base_model_that_made_them(tmp_path):
    run_tracked(mixed_manifest(), FakeVoice(ACCEPTABLE), tmp_path)
    records = ArtifactIndex.load(tmp_path)[0].records
    assert {r.voice["base_model"] for r in records.values()} == {"MAI-Voice-2"}
    dragon = voice_fingerprint(dataclasses.replace(CONFIG, base_model="DragonLatestNeural"))
    assert dragon != VOICE and dragon["base_model"] == "DragonLatestNeural"


def test_dragon_artifact_is_never_reused_for_mai_voice_2(tmp_path):
    dragon = voice_fingerprint(dataclasses.replace(CONFIG, base_model="DragonLatestNeural"))
    first = run_tracked(mixed_manifest(), FakeVoice(ACCEPTABLE), tmp_path, voice=dragon)
    assert first.overall_status is OverallStatus.READY

    log = []
    fake = FakeVoice(ACCEPTABLE)
    second = run_tracked(mixed_manifest(), fake, tmp_path, voice=VOICE, log=log.append)
    assert second.reused_count == 0 and len({text for text, _ in fake.calls}) == 3
    assert sum("base model changed (DragonLatestNeural -> MAI-Voice-2)" in line for line in log) == 3
    assert {r.voice["base_model"] for r in ArtifactIndex.load(tmp_path)[0].records.values()} == {"MAI-Voice-2"}
    report = build_report(second, CONFIG)
    assert {s["model"] for s in report["segments"] if s["type"] == "narration"} == {"MAI-Voice-2"}

    # The MAI artifacts that replaced them are in turn not reusable for a manifest pinned to Dragon.
    reuse, why = ArtifactIndex.load(tmp_path)[0].check_reuse(
        "VO-01", FIT, dragon, 4.0, 0.25, RateLimits()
    )
    assert reuse is None and "base model changed (MAI-Voice-2 -> DragonLatestNeural)" in why


def test_neutral_and_styled_artifacts_are_never_interchanged(tmp_path):
    assert voice_fingerprint(CONFIG) == VOICE  # neutral fingerprints keep their original keys
    happy_config = dataclasses.replace(CONFIG, style="happiness", style_degree=0.8)
    happy = voice_fingerprint(happy_config)
    assert happy == {**VOICE, "style": "happiness", "styledegree": 0.8}
    run_tracked(mixed_manifest(), FakeVoice(ACCEPTABLE), tmp_path)  # neutral

    log: list[str] = []
    second = run_tracked(mixed_manifest(), FakeVoice(ACCEPTABLE), tmp_path, voice=happy, log=log.append)
    assert second.reused_count == 0
    assert sum("expressive style changed (neutral -> happiness 0.8)" in line for line in log) == 3

    index = ArtifactIndex.load(tmp_path)[0]
    assert index.check_reuse("VO-01", FIT, happy, 4.0, 0.25, RateLimits())[0] is not None
    other_degree = {**happy, "styledegree": 0.4}
    reuse, why = index.check_reuse("VO-01", FIT, other_degree, 4.0, 0.25, RateLimits())
    assert reuse is None and "happiness 0.8 -> happiness 0.4" in why
    reuse, why = index.check_reuse("VO-01", FIT, VOICE, 4.0, 0.25, RateLimits())
    assert reuse is None and "happiness 0.8 -> neutral" in why

    report = build_report(second, happy_config)
    assert report["voice"]["style"] == "happiness" and report["voice"]["styledegree"] == 0.8
    assert "EXPERIMENTAL" in report["voice"]["expressive_status"]
    assert "style" not in build_report(second, CONFIG)["voice"]


def test_styled_report_is_not_adopted_for_neutral_synthesis(tmp_path):
    happy_config = dataclasses.replace(CONFIG, style="happiness", style_degree=0.8)
    result = run_batch(mixed_manifest(), FakeVoice(ACCEPTABLE), tmp_path)
    write_reports(result, happy_config)
    assert adopt_from_report(tmp_path, VOICE, JSON_REPORT) is None
    assert adopt_from_report(tmp_path, voice_fingerprint(happy_config), JSON_REPORT) is not None


def test_reused_artifact_reports_the_model_it_was_made_with(tmp_path):
    dragon_config = dataclasses.replace(CONFIG, base_model="DragonLatestNeural")
    dragon = voice_fingerprint(dragon_config)
    run_tracked(mixed_manifest(), FakeVoice(ACCEPTABLE), tmp_path, voice=dragon)
    second = run_tracked(mixed_manifest(), FakeVoice(ACCEPTABLE), tmp_path, voice=dragon)
    assert second.reused_count == 3
    report = build_report(second, dragon_config)
    assert report["voice"]["base_model"] == "DragonLatestNeural"
    assert {s["model"] for s in report["segments"] if s["type"] == "narration"} == {"DragonLatestNeural"}


def test_modified_or_missing_audio_is_regenerated(tmp_path):
    run_tracked(mixed_manifest(), FakeVoice(ACCEPTABLE), tmp_path)
    make_wav(tmp_path / "audio" / "VO-01.wav", 3.2)
    (tmp_path / "audio" / "VO-03.wav").unlink()
    fake = FakeVoice(ACCEPTABLE)
    log: list[str] = []
    result = run_tracked(mixed_manifest(), fake, tmp_path, log=log.append)
    assert sorted({text for text, _ in fake.calls}) == sorted([FIT, TOO_LONG])
    assert [r.reused is not None for r in result.narration] == [False, True, False]
    assert any("modified since it was accepted" in line for line in log)
    assert any("is missing" in line for line in log)


def test_reuse_respects_a_shrunk_window_and_keeps_the_old_artifact_on_rejection(tmp_path):
    run_tracked(mixed_manifest(), FakeVoice(ACCEPTABLE), tmp_path)
    old_wav = (tmp_path / "audio" / "VO-01.wav").read_bytes()
    old_record = ArtifactIndex.load(tmp_path)[0].records["VO-01"]
    shrunk = parse_manifest(manifest_data(narration("VO-01", "00:00:00", 3, FIT)))
    fake = FakeVoice({FIT: 3.5})
    result = run_tracked(shrunk, fake, tmp_path)
    item = result.narration[0]
    assert item.reused is None and item.status is SegmentStatus.REWRITE_REQUIRED and len(fake.calls) == 1
    assert (tmp_path / "audio" / "VO-01.wav").read_bytes() == old_wav
    assert ArtifactIndex.load(tmp_path)[0].records["VO-01"] == old_record


def test_reuse_respects_a_lowered_rate_limit(tmp_path):
    run_tracked(mixed_manifest(), FakeVoice(ACCEPTABLE), tmp_path)
    fake = FakeVoice(ACCEPTABLE)
    result = run_tracked(mixed_manifest(), fake, tmp_path, limits=RateLimits(max_rate=1.05))
    by_id = {r.segment.id: r for r in result.narration}
    assert by_id["VO-02"].reused is None and by_id["VO-02"].status is SegmentStatus.REWRITE_REQUIRED
    assert by_id["VO-01"].reused is not None


def test_regenerate_synthesizes_everything_and_refreshes_records(tmp_path):
    run_tracked(mixed_manifest(), FakeVoice(ACCEPTABLE), tmp_path)
    fake = FakeVoice({FIT: 3.0, SLIGHTLY_LONG: 9.0, TOO_LONG: 11.0})
    result = run_tracked(mixed_manifest(), fake, tmp_path, reuse=False)
    assert result.reused_count == 0 and len(fake.calls) == 3
    assert ArtifactIndex.load(tmp_path)[0].records["VO-02"].rate == 1.0


def test_unreadable_index_is_ignored(tmp_path):
    (tmp_path / ARTIFACT_INDEX).write_text("{not json", encoding="utf-8")
    index, warning = ArtifactIndex.load(tmp_path)
    assert index.records == {} and "nothing will be reused" in warning


def test_accepted_audio_is_adopted_from_a_previous_report(tmp_path):
    previous = run_batch(mixed_manifest(), FakeVoice({FIT: 3.5, SLIGHTLY_LONG: 10.6, TOO_LONG: 14.0}), tmp_path)
    write_reports(previous, CONFIG)
    other = voice_fingerprint(dataclasses.replace(CONFIG, base_model="OtherNeural"))
    assert adopt_from_report(tmp_path, other, JSON_REPORT) is None

    make_wav(tmp_path / "audio" / "VO-03.wav", 11.0)  # not accepted in that report: never adopted
    index = adopt_from_report(tmp_path, VOICE, JSON_REPORT)
    assert sorted(index.records) == ["VO-01", "VO-02"] and (tmp_path / ARTIFACT_INDEX).exists()
    assert index.records["VO-02"].rate == pytest.approx(1.06)

    (tmp_path / ARTIFACT_INDEX).unlink()
    make_wav(tmp_path / "audio" / "VO-02.wav", 9.0)  # duration no longer matches the report
    assert sorted(adopt_from_report(tmp_path, VOICE, JSON_REPORT).records) == ["VO-01"]


def test_cli_batch_reuses_accepted_audio_and_regenerate_flag(cli_env, monkeypatch, tmp_path, capsys):
    path = write_manifest(tmp_path, manifest_data(narration("A", "00:00:00", 4, FIT)))
    out = tmp_path / "out"
    first = FakeVoice({FIT: 3.5})
    monkeypatch.setattr(cli, "_make_synthesize", lambda config: first)
    assert cli.main(["batch", str(path), "--out-dir", str(out)]) == cli.EXIT_OK
    assert len(first.calls) == 1 and (out / ARTIFACT_INDEX).exists()

    second = FakeVoice({FIT: 3.5})
    monkeypatch.setattr(cli, "_make_synthesize", lambda config: second)
    assert cli.main(["batch", str(path), "--out-dir", str(out)]) == cli.EXIT_OK
    assert second.calls == [] and "ACCEPTED (reused)" in capsys.readouterr().out

    assert cli.main(["batch", str(path), "--out-dir", str(out), "--regenerate"]) == cli.EXIT_OK
    assert len(second.calls) == 1


def test_cli_batch_adopts_accepted_audio_from_an_earlier_report(cli_env, monkeypatch, tmp_path, capsys):
    out = tmp_path / "out"
    previous = run_batch(parse_manifest(manifest_data(narration("A", "00:00:00", 4, FIT))), FakeVoice({FIT: 3.5}), out)
    write_reports(previous, CONFIG)
    fake = FakeVoice({FIT: 3.5})
    monkeypatch.setattr(cli, "_make_synthesize", lambda config: fake)
    path = write_manifest(tmp_path, manifest_data(narration("A", "00:00:00", 4, FIT)))
    assert cli.main(["batch", str(path), "--out-dir", str(out)]) == cli.EXIT_OK
    assert fake.calls == [] and "adopted 1 accepted WAV(s)" in capsys.readouterr().out


def test_speaker_profile_id_is_kept_out_of_reports_and_console(cli_env, monkeypatch, tmp_path, capsys):
    path = write_manifest(tmp_path, manifest_data(narration("A", "00:00:00", 4, FIT)))
    out = tmp_path / "out"
    monkeypatch.setattr(cli, "_make_synthesize", lambda config: FakeVoice({FIT: 3.5}))
    assert cli.main(["batch", str(path), "--out-dir", str(out)]) == cli.EXIT_OK
    console = capsys.readouterr().out
    profile = CONFIG.speaker_profile_id.lower()
    assert "Speaker profile: configured (from PERSONAL_VOICE_SPEAKER_PROFILE_ID)" in console
    assert profile not in console.lower()
    for name in (JSON_REPORT, "synthesis-report.md"):
        assert profile not in (out / name).read_text(encoding="utf-8").lower()
    # The artifact index keeps the raw ID: it is the reuse fingerprint.
    assert ArtifactIndex.load(out)[0].records["A"].voice["speaker_profile_id"] == profile


def test_legacy_report_with_raw_profile_id_is_still_adopted(tmp_path):
    previous = run_batch(mixed_manifest(), FakeVoice({FIT: 3.5, SLIGHTLY_LONG: 10.6, TOO_LONG: 14.0}), tmp_path)
    json_path, _ = write_reports(previous, CONFIG)
    report = json.loads(json_path.read_text(encoding="utf-8"))
    report["voice"] = {"type": "personal_voice", "base_model": CONFIG.base_model, "speaker_profile_id": CONFIG.speaker_profile_id}
    json_path.write_text(json.dumps(report), encoding="utf-8")
    assert sorted(adopt_from_report(tmp_path, VOICE, JSON_REPORT).records) == ["VO-01", "VO-02"]

    (tmp_path / ARTIFACT_INDEX).unlink()
    other = voice_fingerprint(dataclasses.replace(CONFIG, speaker_profile_id="11111111-2222-3333-4444-555555555555"))
    assert adopt_from_report(tmp_path, other, JSON_REPORT) is None


@pytest.mark.parametrize(
    ("manifest_model", "env_model", "expected"),
    [
        (None, None, "MAI-Voice-2"),
        (None, "DragonLatestNeural", "DragonLatestNeural"),
        ("DragonLatestNeural", None, "DragonLatestNeural"),
        ("DragonLatestNeural", "MAI-Voice-2", "DragonLatestNeural"),
    ],
)
def test_cli_batch_resolves_base_model_default_and_explicit_overrides(
    cli_env, monkeypatch, tmp_path, manifest_model, env_model, expected
):
    if env_model:
        monkeypatch.setenv("PERSONAL_VOICE_BASE_MODEL", env_model)
    else:
        monkeypatch.delenv("PERSONAL_VOICE_BASE_MODEL", raising=False)
    seen = []
    monkeypatch.setattr(cli, "_make_synthesize", lambda config: seen.append(config) or FakeVoice({FIT: 3.0}))
    data = manifest_data(narration("A", "00:00:00", 4, FIT))
    if manifest_model:
        data["voice"] = {"base_model": manifest_model}
    out = tmp_path / "out"
    assert cli.main(["batch", str(write_manifest(tmp_path, data)), "--out-dir", str(out)]) == cli.EXIT_OK
    assert seen[-1].base_model == expected
    report = json.loads((out / JSON_REPORT).read_text(encoding="utf-8"))
    assert report["voice"]["base_model"] == expected and report["segments"][0]["model"] == expected


def test_manifest_rejects_a_non_personal_voice_base_model():
    data = {**manifest_data(narration("A", "00:00:00", 4, FIT)), "voice": {"base_model": "en-US-AvaNeural"}}
    with pytest.raises(ManifestError, match="not a Personal Voice base model"):
        parse_manifest(data)
    assert parse_manifest({**data, "voice": {"base_model": "MAI-Voice-2"}}).base_model == "MAI-Voice-2"
    assert parse_manifest(manifest_data(narration("A", "00:00:00", 4, FIT))).base_model is None


def test_manifest_style_pin_drives_batch_and_rejects_conflicting_flags(cli_env, monkeypatch, tmp_path):
    base = manifest_data(narration("A", "00:00:00", 4, FIT))
    for bad in ({"style_degree": 0.8}, {"style": "happiness", "style_degree": 3}, {"style": "happiness", "style_degree": "0.8"}):
        with pytest.raises(ManifestError, match="(?i)style"):
            parse_manifest({**base, "voice": bad})
    assert parse_manifest(base).style is None

    seen = []
    monkeypatch.setattr(cli, "_make_synthesize", lambda config: seen.append(config) or FakeVoice({FIT: 3.0}))
    path = write_manifest(tmp_path, {**base, "voice": {"style": "happiness", "style_degree": 0.8}})
    out = tmp_path / "out"
    assert cli.main(["batch", str(path), "--out-dir", str(out)]) == cli.EXIT_OK
    assert (seen[-1].style, seen[-1].style_degree) == ("happiness", 0.8)
    voice = json.loads((out / JSON_REPORT).read_text(encoding="utf-8"))["voice"]
    assert voice["style"] == "happiness" and voice["styledegree"] == 0.8

    calls = len(seen)
    assert cli.main(["batch", str(path), "--out-dir", str(out), "--style-degree", "0.4", "--style", "happiness"]) == cli.EXIT_CONFIG
    assert len(seen) == calls  # rejected before any synthesis
