"""Narration manifest: a human-editable JSON timeline of narration and preserve-original segments.

The whole manifest is validated (every error collected) before any Azure call is made.
Times are held as integer milliseconds so window arithmetic and overlap checks are exact.
"""

from __future__ import annotations

import json
import math
import re
from dataclasses import dataclass
from pathlib import Path

from .config import ConfigError, is_personal_voice_base_model, validate_style

NARRATION = "narration"
PRESERVE = "preserve"

_TIMESTAMP = re.compile(r"^(\d{1,2}):([0-5]\d):([0-5]\d)(?:\.(\d{1,3}))?$")
# IDs and project names become file and folder names, so keep them portable.
_SAFE_NAME = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,63}$")

_TOP_LEVEL_KEYS = {"project", "voice", "segments", "notes", "output_video"}
_VOICE_KEYS = {"speaker_profile_id_env", "base_model", "style", "style_degree"}
_NARRATION_KEYS = {"id", "type", "start", "max_duration", "text", "required_concepts", "notes"}
_PRESERVE_KEYS = {"id", "type", "start", "end", "preserve_original_audio", "notes"}


class ManifestError(Exception):
    """The manifest is invalid. ``errors`` lists every problem found."""

    def __init__(self, errors: list[str]):
        self.errors = errors
        super().__init__("Invalid manifest:\n" + "\n".join(f"  - {e}" for e in errors))


def parse_timestamp(value: object) -> int:
    """Parse ``HH:MM:SS`` or ``HH:MM:SS.mmm`` into milliseconds."""
    if not isinstance(value, str):
        raise ValueError(f"timestamp must be a string like 00:01:05.250, got {value!r}")
    match = _TIMESTAMP.match(value.strip())
    if not match:
        raise ValueError(f"malformed timestamp {value!r}; use HH:MM:SS or HH:MM:SS.mmm")
    hours, minutes, seconds, fraction = match.groups()
    millis = int((fraction or "0").ljust(3, "0"))
    return ((int(hours) * 60 + int(minutes)) * 60 + int(seconds)) * 1000 + millis


def format_timestamp(ms: int) -> str:
    seconds, millis = divmod(ms, 1000)
    minutes, seconds = divmod(seconds, 60)
    hours, minutes = divmod(minutes, 60)
    return f"{hours:02d}:{minutes:02d}:{seconds:02d}.{millis:03d}"


@dataclass(frozen=True)
class NarrationSegment:
    id: str
    start_ms: int
    max_duration_ms: int
    text: str
    required_concepts: tuple[str, ...] = ()

    kind = NARRATION

    @property
    def end_ms(self) -> int:
        return self.start_ms + self.max_duration_ms

    @property
    def max_duration_seconds(self) -> float:
        return self.max_duration_ms / 1000

    @property
    def filename(self) -> str:
        return f"{self.id}.wav"


@dataclass(frozen=True)
class PreserveSegment:
    id: str
    start_ms: int
    end_ms: int

    kind = PRESERVE


Segment = NarrationSegment | PreserveSegment


@dataclass(frozen=True)
class Manifest:
    project: str
    segments: tuple[Segment, ...]  # sorted by start time
    speaker_profile_id_env: str | None = None
    source: Path | None = None
    output_video: str | None = None  # file name of the assembled video (Phase 4)
    # Pinned Personal Voice base model; None means "use the configured/default model".
    base_model: str | None = None
    # Pinned mstts:express-as style; None means neutral synthesis. EXPERIMENTAL with Personal Voice.
    style: str | None = None
    style_degree: float | None = None

    @property
    def narration(self) -> list[NarrationSegment]:
        return [s for s in self.segments if isinstance(s, NarrationSegment)]

    @property
    def preserve(self) -> list[PreserveSegment]:
        return [s for s in self.segments if isinstance(s, PreserveSegment)]


def _segment_type(raw: dict) -> str | None:
    declared = raw.get("type")
    if declared is not None:
        return declared if declared in (NARRATION, PRESERVE) else None
    return PRESERVE if raw.get("preserve_original_audio") is True else NARRATION


def _parse_segment(raw: object, index: int, errors: list[str]) -> Segment | None:
    if not isinstance(raw, dict):
        errors.append(f"segments[{index}]: must be an object")
        return None
    seg_id = raw.get("id")
    label = f"segment {seg_id!r}" if isinstance(seg_id, str) and seg_id else f"segments[{index}]"
    before = len(errors)

    if not isinstance(seg_id, str) or not seg_id:
        errors.append(f"{label}: missing required field 'id'")
    elif not _SAFE_NAME.match(seg_id):
        errors.append(f"{label}: id may contain only letters, digits, '.', '_' and '-' (used as the file name)")

    kind = _segment_type(raw)
    if kind is None:
        errors.append(f"{label}: unsupported segment type {raw.get('type')!r}; use 'narration' or 'preserve'")
        return None

    allowed = _NARRATION_KEYS if kind == NARRATION else _PRESERVE_KEYS
    for key in sorted(set(raw) - allowed - {"preserve_original_audio"}):
        errors.append(f"{label}: unknown field {key!r} for a {kind} segment")

    start = None
    if "start" not in raw:
        errors.append(f"{label}: missing required field 'start'")
    else:
        try:
            start = parse_timestamp(raw["start"])
        except ValueError as exc:
            errors.append(f"{label}: start: {exc}")

    if kind == PRESERVE:
        if raw.get("preserve_original_audio") is not True:
            errors.append(f"{label}: preserve segments must set \"preserve_original_audio\": true")
        end = None
        if "end" not in raw:
            errors.append(f"{label}: missing required field 'end'")
        else:
            try:
                end = parse_timestamp(raw["end"])
            except ValueError as exc:
                errors.append(f"{label}: end: {exc}")
        if start is not None and end is not None and end <= start:
            errors.append(f"{label}: end {raw['end']} must be after start {raw['start']}")
        if len(errors) > before:
            return None
        return PreserveSegment(seg_id, start, end)

    if raw.get("preserve_original_audio") not in (None, False):
        errors.append(f"{label}: a narration segment cannot set preserve_original_audio")

    duration_ms = None
    duration = raw.get("max_duration")
    if duration is None:
        errors.append(f"{label}: missing required field 'max_duration'")
    elif isinstance(duration, bool) or not isinstance(duration, (int, float)) or not math.isfinite(duration):
        errors.append(f"{label}: max_duration must be a number of seconds, got {duration!r}")
    elif round(duration * 1000) <= 0:
        errors.append(f"{label}: max_duration must be greater than 0 seconds, got {duration!r}")
    else:
        duration_ms = round(duration * 1000)

    text = raw.get("text")
    if not isinstance(text, str) or not text.strip():
        errors.append(f"{label}: missing narration text")

    concepts = raw.get("required_concepts", [])
    if not isinstance(concepts, list) or not all(isinstance(c, str) and c.strip() for c in concepts):
        errors.append(f"{label}: required_concepts must be a list of non-empty strings")
        concepts = []

    if len(errors) > before:
        return None
    return NarrationSegment(seg_id, start, duration_ms, text.strip(), tuple(c.strip() for c in concepts))


def _span(segment: Segment) -> str:
    return f"{segment.id} [{format_timestamp(segment.start_ms)}-{format_timestamp(segment.end_ms)})"


def parse_manifest(data: object, source: Path | None = None) -> Manifest:
    """Validate a decoded manifest. Raises ``ManifestError`` listing every problem found."""
    errors: list[str] = []
    if not isinstance(data, dict):
        raise ManifestError(["manifest must be a JSON object"])

    for key in sorted(set(data) - _TOP_LEVEL_KEYS):
        errors.append(f"unknown top-level field {key!r}")

    project = data.get("project")
    if not isinstance(project, str) or not project:
        errors.append("missing required field 'project'")
    elif not _SAFE_NAME.match(project):
        errors.append("project may contain only letters, digits, '.', '_' and '-' (used as the output folder name)")

    profile_env = None
    base_model = None
    style = style_degree = None
    voice = data.get("voice", {})
    if not isinstance(voice, dict):
        errors.append("voice must be an object")
    else:
        for key in sorted(set(voice) - _VOICE_KEYS):
            errors.append(f"unknown voice field {key!r}")
        profile_env = voice.get("speaker_profile_id_env")
        if profile_env is not None and (not isinstance(profile_env, str) or not profile_env.strip()):
            errors.append("voice.speaker_profile_id_env must be an environment variable name")
            profile_env = None
        base_model = voice.get("base_model")
        if base_model is not None and not is_personal_voice_base_model(base_model):
            errors.append(
                f"voice.base_model {base_model!r} is not a Personal Voice base model "
                "(e.g. MAI-Voice-2, DragonLatestNeural)"
            )
            base_model = None
        raw_degree = voice.get("style_degree")
        if raw_degree is not None and (isinstance(raw_degree, bool) or not isinstance(raw_degree, (int, float))):
            errors.append("voice.style_degree must be a number")
        else:
            try:
                style, style_degree = validate_style(voice.get("style"), raw_degree)
            except ConfigError as exc:
                errors.append(f"voice: {exc}")

    output_video = data.get("output_video")
    if output_video is not None and (
        not isinstance(output_video, str)
        or not _SAFE_NAME.match(output_video)
        or not output_video.lower().endswith(".mp4")
    ):
        errors.append("output_video must be a plain .mp4 file name (letters, digits, '.', '_' and '-')")
        output_video = None

    raw_segments = data.get("segments")
    segments: list[Segment] = []
    if not isinstance(raw_segments, list) or not raw_segments:
        errors.append("missing required field 'segments' (a non-empty list)")
    else:
        seen: dict[str, str] = {}
        for index, raw in enumerate(raw_segments):
            segment = _parse_segment(raw, index, errors)
            raw_id = raw.get("id") if isinstance(raw, dict) else None
            if isinstance(raw_id, str) and raw_id:
                # Case-insensitive: VO-01.wav and vo-01.wav are the same file on Windows and macOS.
                key = raw_id.lower()
                if key in seen:
                    errors.append(f"duplicate segment id {raw_id!r} (also used as {seen[key]!r})")
                else:
                    seen[key] = raw_id
            if segment is not None:
                segments.append(segment)

    segments.sort(key=lambda s: (s.start_ms, s.end_ms))
    narration = [s for s in segments if isinstance(s, NarrationSegment)]
    if isinstance(raw_segments, list) and raw_segments and not narration and not errors:
        errors.append("manifest has no narration segments")

    for i, first in enumerate(segments):
        for second in segments[i + 1 :]:
            if second.start_ms >= first.end_ms:
                break
            if PRESERVE in (first.kind, second.kind) and first.kind != second.kind:
                errors.append(f"narration overlaps a preserve segment: {_span(first)} and {_span(second)}")
            elif first.kind == second.kind == NARRATION:
                errors.append(f"narration segments overlap: {_span(first)} and {_span(second)}")

    if errors:
        raise ManifestError(errors)
    return Manifest(
        project,
        tuple(segments),
        profile_env.strip() if profile_env else None,
        source,
        output_video,
        base_model,
        style,
        style_degree,
    )


def load_manifest(path: str | Path) -> Manifest:
    path = Path(path)
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        raise ManifestError([f"manifest file not found: {path}"]) from None
    except (OSError, UnicodeDecodeError) as exc:
        raise ManifestError([f"cannot read manifest {path}: {exc}"]) from None
    except json.JSONDecodeError as exc:
        raise ManifestError([f"{path} is not valid JSON: {exc}"]) from None
    return parse_manifest(data, source=path)
