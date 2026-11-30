"""Synthesis/QC report for a batch run: machine-readable JSON and human-readable Markdown."""

from __future__ import annotations

import json
import os
from pathlib import Path

from .artifacts import describe_style, speaker_profile_digest, style_fields
from .audio import SPEECH_FRAME_MS, SPEECH_THRESHOLD_DBFS
from .batch import (
    BatchResult,
    EDITORIAL,
    FAILURES,
    NarrationResult,
    RewriteDiagnostics,
    SegmentStatus,
)
from .config import VoiceConfig
from .manifest import PreserveSegment, format_timestamp

JSON_REPORT = "synthesis-report.json"
MARKDOWN_REPORT = "synthesis-report.md"


def _r(value: float | None, digits: int = 3) -> float | None:
    return None if value is None else round(value, digits)


def _rewrite_dict(d: RewriteDiagnostics) -> dict:
    return {
        "available_duration": _r(d.available_seconds),
        "measured_natural_duration": _r(d.natural_seconds),
        "estimated_natural_duration": _r(d.estimated_natural_seconds),
        "estimated_required_rate": d.required_rate,
        "preferred_max_rate": d.preferred_max_rate,
        "recommended_max_natural_duration": _r(d.recommended_max_natural_seconds),
        "estimated_reduction_percent": {"low": d.reduction_low_percent, "high": d.reduction_high_percent},
        "estimated_reduction": d.reduction_label,
        "word_count": d.word_count,
        "suggested_max_words": d.suggested_max_words,
    }


def _narration_dict(item: NarrationResult, out_dir: Path, model: str | None = None) -> dict:
    seg, match = item.segment, item.match
    if item.reused:
        model = item.reused.record.voice.get("base_model", model)
    data = {
        "id": seg.id,
        "type": "narration",
        "start": format_timestamp(seg.start_ms),
        "start_seconds": seg.start_ms / 1000,
        "available_duration": seg.max_duration_seconds,
        "text": seg.text,
        "required_concepts": list(seg.required_concepts),
        "model": model,
        "status": item.status.value,
        "reason": item.reason,
        "natural_duration": _r(item.natural_duration),
        "final_duration": _r(item.final_duration),
        "audio_duration": _r(item.final_duration),
        "speech_duration": _r(item.speech_duration),
        "leading_silence": _r(item.leading_silence),
        "trailing_silence": _r(item.trailing_silence),
        "speech_end": _r(item.speech_end),
        "unused_window": _r(item.unused_window),
        "padding_beyond_window": _r(item.padding_beyond_window),
        "final_rate": item.final_rate,
        "overrun": _r(item.overrun),
        "synthesis_attempts": len(match.attempts) if match else 0,
        "attempts": [
            {
                "number": a.number,
                "rate": a.rate,
                "duration": _r(a.duration_seconds),
                "speech_duration": _r(a.speech_duration),
                "speech_end": _r(a.speech_end_seconds),
            }
            for a in match.attempts
        ]
        if match
        else [],
        "output": item.output_path.relative_to(out_dir).as_posix() if item.output_path else None,
        "previous_output_retained": item.previous_output_retained,
        "reused": item.reused is not None,
    }
    if item.reused:
        record = item.reused.record
        data["reused_artifact"] = {
            "accepted_at": record.accepted_at,
            "sha256": record.sha256,
            "attempts_when_accepted": record.attempts,
        }
    if item.rewrite:
        data["rewrite"] = _rewrite_dict(item.rewrite)
    return data


def _preserve_dict(seg: PreserveSegment) -> dict:
    return {
        "id": seg.id,
        "type": "preserve",
        "start": format_timestamp(seg.start_ms),
        "end": format_timestamp(seg.end_ms),
        "status": SegmentStatus.PRESERVE_ORIGINAL.value,
    }


def build_report(result: BatchResult, config: VoiceConfig | None = None) -> dict:
    manifest = result.manifest
    return {
        "project": manifest.project,
        "manifest": str(manifest.source) if manifest.source else None,
        "generated_at": (result.finished_at or result.started_at).isoformat(timespec="seconds"),
        "overall_status": result.overall_status.value,
        "voice": (
            {
                "type": "personal_voice",
                "base_model": config.base_model,
                # The profile ID is never written to reports; accepted-artifacts.json keeps it for reuse.
                "speaker_profile": "configured",
                "speaker_profile_sha256": speaker_profile_digest(config.speaker_profile_id),
                **style_fields(config.style, config.style_degree),
                **(
                    {
                        "expressive_status": "EXPERIMENTAL: mstts:express-as with Personal Voice is accepted by the "
                        "service but not documented as supported; synthesis success does not prove the style was applied."
                    }
                    if config.style
                    else {}
                ),
            }
            if config
            else None
        ),
        "policy": {
            "window": "max_duration is the maximum speaking window; the spoken content (speech_end) must fit it. "
            "Unused window is silence. WAV trailing silence (service padding) may extend past the window; "
            "it is reported as padding_beyond_window, never cropped, and assembly keeps it from overlapping "
            "the next segment.",
            "silence_detection": {
                "method": "RMS over consecutive frames; speech spans the first to the last frame above the threshold",
                "threshold_dbfs": SPEECH_THRESHOLD_DBFS,
                "frame_ms": SPEECH_FRAME_MS,
            },
            "natural_rate": 1.0,
            "preferred_max_rate": result.limits.max_rate,
            "hard_max_rate": result.limits.hard_max_rate,
            "allowed_overrun_seconds": result.tolerance_seconds,
            "max_attempts": result.max_attempts,
        },
        "summary": {
            "narration_segments": len(result.narration),
            "accepted": result.count(SegmentStatus.ACCEPTED),
            "reused": result.reused_count,
            "rewrite_required": result.count(SegmentStatus.REWRITE_REQUIRED),
            "not_converged": result.count(SegmentStatus.NOT_CONVERGED),
            "synthesis_failed": result.count(SegmentStatus.SYNTHESIS_FAILED),
            "not_processed": result.count(SegmentStatus.NOT_PROCESSED),
            "preserve_segments": len(manifest.preserve),
            "synthesis_calls": result.synthesis_calls,
        },
        "segments": [
            _narration_dict(entry, result.out_dir, config.base_model if config else None)
            if isinstance(entry, NarrationResult)
            else _preserve_dict(entry)
            for entry in result.timeline()
        ],
    }


def _fmt(value: float | None, suffix: str = "s") -> str:
    return "—" if value is None else f"{value:.2f}{suffix}"


def _cell(text: str) -> str:
    return text.replace("|", "\\|").replace("\n", " ")


def render_markdown(report: dict) -> str:
    s = report["summary"]
    policy = report["policy"]
    lines = [
        f"# Synthesis report: {report['project']}",
        "",
        f"**Overall status: {report['overall_status']}**",
        "",
        f"- Generated: {report['generated_at']}",
    ]
    if report["manifest"]:
        lines.append(f"- Manifest: `{report['manifest']}`")
    if report["voice"]:
        voice = report["voice"]
        lines.append(f"- Voice: Personal Voice, base model `{voice['base_model']}`, {describe_style(voice)} synthesis")
        if voice.get("expressive_status"):
            lines.append(f"- {voice['expressive_status']}")
    lines += [
        f"- Policy: window is a maximum; natural rate 1.00x, speed-up up to {policy['preferred_max_rate']:.2f}x, "
        f"allowed overrun {policy['allowed_overrun_seconds']:.2f}s, max {policy['max_attempts']} attempts per segment",
        "",
        "| Narration segments | Accepted | Reused | Rewrite required | Not converged | Failed | Not processed | Preserve | Synthesis calls |",
        "|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
        f"| {s['narration_segments']} | {s['accepted']} | {s.get('reused', 0)} | {s['rewrite_required']} | {s['not_converged']} | "
        f"{s['synthesis_failed']} | {s['not_processed']} | {s['preserve_segments']} | {s['synthesis_calls']} |",
        "",
        "## Segments",
        "",
        "Audio = full WAV; Speech = spoken content; Lead/Trail = silence before/after the speech inside the WAV "
        "(service padding); Unused = window time after the WAV ends; Beyond = trailing WAV silence past the window.",
        "",
        "| ID | Start | Window | Model | Audio | Speech | Lead | Trail | Unused | Beyond | Rate | Attempts | Status | Output |",
        "|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---|---|",
    ]
    for seg in report["segments"]:
        if seg["type"] == "preserve":
            lines.append(
                f"| {seg['id']} | {seg['start']} | until {seg['end']} | — | — | — | — | — | — | — | — | — | "
                f"{seg['status']} | original audio |"
            )
            continue
        rate = "—" if seg["final_rate"] is None else f"{seg['final_rate']:.2f}x"
        status = seg["status"] + (" (reused)" if seg.get("reused") else "")
        lines.append(
            f"| {seg['id']} | {seg['start']} | {_fmt(seg['available_duration'])} | {seg.get('model') or '—'} | "
            f"{_fmt(seg.get('audio_duration'))} | {_fmt(seg.get('speech_duration'))} | "
            f"{_fmt(seg.get('leading_silence'))} | {_fmt(seg.get('trailing_silence'))} | "
            f"{_fmt(seg.get('unused_window'))} | {_fmt(seg.get('padding_beyond_window'))} | {rate} | "
            f"{seg['synthesis_attempts']} | {status} | {('`' + seg['output'] + '`') if seg['output'] else '—'} |"
        )

    editorial = [seg for seg in report["segments"] if seg["status"] in {st.value for st in EDITORIAL}]
    if editorial:
        lines += ["", "## Rewrite required", ""]
        for seg in editorial:
            lines += [f"### {seg['id']} ({seg['start']}, {seg['available_duration']:.2f}s window)", "", f"> {seg['text']}", ""]
            lines.append(f"- Status: {seg['status']} — {seg['reason']}")
            d = seg.get("rewrite")
            if d:
                lines += [
                    f"- Available window: {d['available_duration']:.2f}s",
                    f"- Measured natural duration: {_fmt(d['measured_natural_duration'])} "
                    f"(estimated {d['estimated_natural_duration']:.2f}s)",
                    f"- Estimated required rate: ~{d['estimated_required_rate']:.2f}x "
                    f"(preferred maximum {d['preferred_max_rate']:.2f}x)",
                    f"- Recommended maximum natural duration: {d['recommended_max_natural_duration']:.2f}s",
                    f"- Estimated reduction required: {d['estimated_reduction']} "
                    f"(about {d['word_count']} → {d['suggested_max_words']} words)",
                ]
            concepts = seg["required_concepts"]
            lines.append(
                "- Required concepts: " + (", ".join(concepts) if concepts else "none listed in the manifest")
            )
            if seg["previous_output_retained"]:
                lines.append(f"- Note: an earlier `audio/{seg['id']}.wav` was left untouched and may be stale.")
            lines.append("")

    failures = [seg for seg in report["segments"] if seg["status"] in {st.value for st in FAILURES}]
    if failures:
        lines += ["", "## Failures", ""]
        for seg in failures:
            lines.append(f"- **{seg['id']}** {seg['status']}: {_cell(seg['reason'])}")

    preserved = [seg for seg in report["segments"] if seg["type"] == "preserve"]
    if preserved:
        lines += ["", "## Preserved original audio", ""]
        for seg in preserved:
            lines.append(f"- **{seg['id']}** {seg['start']} – {seg['end']}: keep the original video audio.")

    return "\n".join(lines).rstrip() + "\n"


def _write_atomic(path: Path, content: str) -> None:
    staging = path.with_name(path.name + ".partial")
    staging.write_text(content, encoding="utf-8", newline="\n")
    os.replace(staging, path)


def write_reports(result: BatchResult, config: VoiceConfig | None = None) -> tuple[Path, Path]:
    report = build_report(result, config)
    result.out_dir.mkdir(parents=True, exist_ok=True)
    json_path = result.out_dir / JSON_REPORT
    md_path = result.out_dir / MARKDOWN_REPORT
    _write_atomic(json_path, json.dumps(report, indent=2, ensure_ascii=False) + "\n")
    _write_atomic(md_path, render_markdown(report))
    return json_path, md_path
