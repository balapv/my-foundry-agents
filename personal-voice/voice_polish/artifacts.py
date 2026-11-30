"""Provenance for accepted narration WAVs, so a batch re-run reuses them instead of re-synthesizing.

Synthesis duration varies by about ±7% between identical calls, so re-synthesizing an accepted
segment that sits close to its window can turn a good artifact into REWRITE_REQUIRED for no
editorial reason. Each ACCEPTED WAV is therefore recorded in ``<out>/accepted-artifacts.json``
with the text and voice settings that produced it and its SHA-256.

An artifact is reused only when all of these still hold:

* the narration text is identical;
* the voice fingerprint (base model, speaker profile, language, output format, and any experimental
  expressive style/styledegree) is identical, so an artifact made with one base model (e.g.
  DragonLatestNeural) is never reused for a manifest that resolves to another (e.g. MAI-Voice-2),
  and neutral and styled artifacts are never interchanged;
* the WAV exists and its SHA-256 matches the record;
* its spoken content still ends within the segment's current window (+ tolerance); trailing
  service padding after the last word does not count (see ``audio.analyze_speech``);
* its rate is within the current policy (1.0x up to the preferred max rate).

Otherwise the segment is synthesized as usual.
"""

from __future__ import annotations

import hashlib
import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path

from .audio import SpeechAnalysis, analyze_speech, wav_duration_seconds
from .config import VoiceConfig
from .matching import NATURAL_RATE, RateLimits

ARTIFACT_INDEX = "accepted-artifacts.json"
INDEX_VERSION = 1
# Must match synthesis.OUTPUT_FORMAT and the SSML language; kept as plain strings so this module
# doesn't import the Speech SDK.
OUTPUT_FORMAT_NAME = "Riff24Khz16BitMonoPcm"
SSML_LANG = "en-US"
# Report durations are rounded to milliseconds.
_ADOPT_DURATION_MATCH_SECONDS = 0.002


def voice_fingerprint(config: VoiceConfig) -> dict:
    """The synthesis settings that determine what an accepted WAV sounds like.

    An expressive style (experimental) adds ``style``/``styledegree``; neutral fingerprints keep
    their original keys, so neutral and styled artifacts never match each other.
    """
    fingerprint = {
        "base_model": config.base_model,
        "speaker_profile_id": config.speaker_profile_id.lower(),
        "lang": SSML_LANG,
        "output_format": OUTPUT_FORMAT_NAME,
    }
    fingerprint.update(style_fields(config.style, config.style_degree))
    return fingerprint


def style_fields(style: str | None, style_degree: float | None) -> dict:
    """Fingerprint/report keys for an expressive style; empty for neutral synthesis."""
    return {"style": style, "styledegree": style_degree} if style else {}


def describe_style(fields: dict) -> str:
    style = fields.get("style")
    if not style:
        return "neutral"
    degree = fields.get("styledegree")
    return style if degree is None else f"{style} {degree:g}"


def speaker_profile_digest(profile_id: str) -> str:
    """Non-reversible identifier for a speaker profile, safe to write to shareable reports."""
    return hashlib.sha256(profile_id.strip().lower().encode("utf-8")).hexdigest()


def report_voice_matches_profile(reported_voice: dict, profile_id: str) -> bool:
    """Whether a synthesis report's voice section was produced with ``profile_id``.

    Current reports carry only ``speaker_profile_sha256``; older reports carry the raw ID.
    """
    digest = reported_voice.get("speaker_profile_sha256")
    if digest:
        return digest == speaker_profile_digest(profile_id)
    return str(reported_voice.get("speaker_profile_id", "")).lower() == profile_id.strip().lower()


def sha256_file(path: Path) -> str:
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1 << 16), b""):
            digest.update(chunk)
    return digest.hexdigest()


@dataclass(frozen=True)
class ArtifactRecord:
    id: str
    text: str
    voice: dict
    file: str  # relative to the output folder, posix style
    sha256: str
    duration: float
    natural_duration: float | None
    rate: float
    attempts: int
    accepted_at: str


@dataclass(frozen=True)
class Reuse:
    record: ArtifactRecord
    duration: float  # full WAV duration
    speech: SpeechAnalysis | None = None


class ArtifactIndex:
    """``<out>/accepted-artifacts.json``: one record per segment ID, written atomically."""

    def __init__(self, out_dir: Path, records: dict[str, ArtifactRecord] | None = None):
        self.out_dir = out_dir
        self.records: dict[str, ArtifactRecord] = records or {}

    @property
    def path(self) -> Path:
        return self.out_dir / ARTIFACT_INDEX

    @classmethod
    def load(cls, out_dir: Path) -> tuple["ArtifactIndex", str | None]:
        """Load the index. An unreadable index is ignored (nothing reused) and a warning returned."""
        index = cls(out_dir)
        if not index.path.exists():
            return index, None
        try:
            data = json.loads(index.path.read_text(encoding="utf-8"))
            if data.get("version") != INDEX_VERSION:
                raise ValueError(f"unsupported version {data.get('version')!r}")
            for raw in data["artifacts"]:
                record = ArtifactRecord(**raw)
                index.records[record.id] = record
        except (OSError, ValueError, KeyError, TypeError) as exc:
            return cls(out_dir), f"Ignoring unreadable {ARTIFACT_INDEX} ({exc}); nothing will be reused."
        return index, None

    def save(self) -> None:
        self.out_dir.mkdir(parents=True, exist_ok=True)
        payload = {
            "version": INDEX_VERSION,
            "artifacts": [asdict(self.records[key]) for key in sorted(self.records)],
        }
        staging = self.path.with_name(self.path.name + ".partial")
        staging.write_text(json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
        os.replace(staging, self.path)

    def record_accepted(
        self,
        segment_id: str,
        text: str,
        voice: dict,
        wav: Path,
        *,
        duration: float,
        natural_duration: float | None,
        rate: float,
        attempts: int,
        accepted_at: str,
    ) -> ArtifactRecord:
        record = ArtifactRecord(
            id=segment_id,
            text=text,
            voice=dict(voice),
            file=wav.relative_to(self.out_dir).as_posix(),
            sha256=sha256_file(wav),
            duration=round(duration, 6),
            natural_duration=None if natural_duration is None else round(natural_duration, 6),
            rate=rate,
            attempts=attempts,
            accepted_at=accepted_at,
        )
        self.records[segment_id] = record
        self.save()
        return record

    def check_reuse(
        self,
        segment_id: str,
        text: str,
        voice: dict,
        window_seconds: float,
        tolerance_seconds: float,
        limits: RateLimits,
        expected_file: str | None = None,
    ) -> tuple[Reuse | None, str | None]:
        """Return ``(Reuse, None)`` if the recorded artifact is still valid, else ``(None, why)``.

        ``why`` is None when there is simply no record for this segment.
        """
        record = self.records.get(segment_id)
        if record is None:
            return None, None
        if expected_file is not None and record.file != expected_file:
            return None, f"it was recorded as {record.file}, not {expected_file}"
        if record.text != text:
            return None, "narration text changed"
        if record.voice != voice:
            old, new = record.voice.get("base_model"), voice.get("base_model")
            if old != new:
                return None, f"base model changed ({old} -> {new}); an artifact is only reused for the model that made it"
            old_style, new_style = describe_style(record.voice), describe_style(voice)
            if old_style != new_style:
                return None, (
                    f"expressive style changed ({old_style} -> {new_style}); "
                    "an artifact is only reused for the style that made it"
                )
            return None, "voice configuration changed"
        wav = self.out_dir / record.file
        if not wav.is_file():
            return None, f"{record.file} is missing"
        if sha256_file(wav) != record.sha256:
            return None, f"{record.file} was modified since it was accepted"
        if not NATURAL_RATE <= record.rate <= limits.max_rate:
            return None, f"its rate {record.rate:.2f}x is outside the current 1.00x-{limits.max_rate:.2f}x policy"
        try:
            speech = analyze_speech(wav)
        except Exception as exc:
            return None, f"{record.file} could not be measured ({exc})"
        if speech.speech_end > window_seconds + tolerance_seconds:
            return None, f"its speech ({speech.speech_end:.2f}s) no longer fits the {window_seconds:.2f}s window"
        return Reuse(record, speech.audio_duration, speech), None


def adopt_from_report(out_dir: Path, voice: dict, report_name: str) -> ArtifactIndex | None:
    """Build an index from a previous synthesis report when no index exists yet.

    Only segments the report marks ACCEPTED, produced with the same voice, whose WAV still has the
    duration the report recorded, are adopted. Returns None if there is nothing to adopt.
    """
    report_path = out_dir / report_name
    try:
        report = json.loads(report_path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    reported_voice = report.get("voice") or {}
    if reported_voice.get("base_model") != voice["base_model"] or not report_voice_matches_profile(
        reported_voice, voice["speaker_profile_id"]
    ):
        return None
    if style_fields(reported_voice.get("style"), reported_voice.get("styledegree")) != style_fields(
        voice.get("style"), voice.get("styledegree")
    ):
        return None

    index = ArtifactIndex(out_dir)
    for seg in report.get("segments", []):
        if seg.get("type") != "narration" or seg.get("status") != "ACCEPTED" or not seg.get("output"):
            continue
        wav = out_dir / seg["output"]
        try:
            duration = wav_duration_seconds(wav)
        except Exception:
            continue
        recorded = seg.get("final_duration")
        if recorded is None or abs(duration - recorded) > _ADOPT_DURATION_MATCH_SECONDS:
            continue
        index.records[seg["id"]] = ArtifactRecord(
            id=seg["id"],
            text=seg["text"],
            voice=dict(voice),
            file=seg["output"],
            sha256=sha256_file(wav),
            duration=round(duration, 6),
            natural_duration=seg.get("natural_duration"),
            rate=seg["final_rate"],
            attempts=seg.get("synthesis_attempts", 0),
            accepted_at=report.get("generated_at", ""),
        )
    if not index.records:
        return None
    index.save()
    return index
