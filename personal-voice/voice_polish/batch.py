"""Batch narration synthesis: run Phase 2 window matching for every narration segment of a manifest.

Policy (see README):

* Each segment's ``max_duration`` is a hard maximum window. Adjacent segments abut on the timeline,
  so by default no overrun is allowed (``tolerance_seconds=0``).
* ``REWRITE_REQUIRED`` / ``NOT_CONVERGED`` segments are editorial findings: the batch continues so
  one run reports every segment that needs editing.
* A synthesis or system failure stops the batch. Remaining segments are reported as
  ``NOT_PROCESSED``: an auth/service failure would fail them all anyway, and stopping avoids
  burning calls against a broken setup.
* An accepted WAV is written to ``<out>/audio/<id>.wav`` only when the segment is ACCEPTED, so a
  previously accepted file is never replaced by a failed or rewrite-required result.
* With an artifact index (see ``artifacts.py``), a previously accepted WAV whose text and voice
  settings are unchanged, and which still fits its window, is reused without synthesis.
"""

from __future__ import annotations

import math
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum
from pathlib import Path

from .artifacts import ArtifactIndex, Reuse
from .manifest import Manifest, NarrationSegment, PreserveSegment, format_timestamp
from .matching import Attempt, MatchResult, RateLimits, Status, SynthesizeFn, match_duration

DEFAULT_BATCH_TOLERANCE = 0.0
# One natural take plus up to three rate corrections; never keep re-synthesizing hoping for luck.
DEFAULT_BATCH_MAX_ATTEMPTS = 4
# Observed run-to-run variation of natural duration for the same text.
REWRITE_VARIANCE_HEADROOM = 0.07


class SegmentStatus(str, Enum):
    ACCEPTED = "ACCEPTED"
    REWRITE_REQUIRED = "REWRITE_REQUIRED"
    NOT_CONVERGED = "NOT_CONVERGED"
    SYNTHESIS_FAILED = "SYNTHESIS_FAILED"
    NOT_PROCESSED = "NOT_PROCESSED"
    PRESERVE_ORIGINAL = "PRESERVE_ORIGINAL"


class OverallStatus(str, Enum):
    READY = "READY"
    REWRITE_REQUIRED = "REWRITE_REQUIRED"
    FAILED = "FAILED"


EDITORIAL = (SegmentStatus.REWRITE_REQUIRED, SegmentStatus.NOT_CONVERGED)
FAILURES = (SegmentStatus.SYNTHESIS_FAILED, SegmentStatus.NOT_PROCESSED)


@dataclass(frozen=True)
class RewriteDiagnostics:
    """What a rewrite must achieve, with headroom rather than the theoretical minimum.

    * ``recommended_max_natural_seconds`` = the window: narration that fits at its natural pace
      keeps the whole 1.0x-to-max-rate allowance as headroom for run-to-run variation.
    * The reduction range runs from the cut that should still fit at the max rate with
      ``REWRITE_VARIANCE_HEADROOM`` to spare, up to the cut that fits at the natural pace.
    """

    available_seconds: float
    natural_seconds: float | None
    estimated_natural_seconds: float
    required_rate: float
    preferred_max_rate: float
    recommended_max_natural_seconds: float
    reduction_low_percent: int
    reduction_high_percent: int
    word_count: int
    suggested_max_words: int

    @property
    def reduction_label(self) -> str:
        if self.reduction_low_percent == self.reduction_high_percent:
            return f"approximately {self.reduction_low_percent}%"
        return f"approximately {self.reduction_low_percent}-{self.reduction_high_percent}%"


def rewrite_diagnostics(
    segment: NarrationSegment, match: MatchResult, limits: RateLimits
) -> RewriteDiagnostics | None:
    estimated = match.estimated_natural_seconds or match.natural_duration
    if not estimated:
        return None
    window = segment.max_duration_seconds
    with_speedup = window * limits.max_rate * (1 - REWRITE_VARIANCE_HEADROOM)
    recommended = min(window, with_speedup)
    lenient = max(window, with_speedup)

    def cut(limit: float) -> int:
        return max(1, math.ceil(round((1 - limit / estimated) * 100, 6)))

    low, high = cut(lenient), cut(recommended)
    words = len(segment.text.split())
    return RewriteDiagnostics(
        available_seconds=window,
        natural_seconds=match.natural_duration,
        estimated_natural_seconds=estimated,
        required_rate=match.required_rate or round(estimated / window, 2),
        preferred_max_rate=limits.max_rate,
        recommended_max_natural_seconds=recommended,
        reduction_low_percent=low,
        reduction_high_percent=high,
        word_count=words,
        suggested_max_words=math.floor(words * (1 - high / 100)),
    )


@dataclass
class NarrationResult:
    segment: NarrationSegment
    status: SegmentStatus
    reason: str
    match: MatchResult | None = None
    output_path: Path | None = None
    previous_output_retained: bool = False
    rewrite: RewriteDiagnostics | None = None
    synthesis_calls: int = 0
    reused: Reuse | None = None

    @property
    def final_attempt(self) -> Attempt | None:
        """The accepted/final take as an ``Attempt`` (synthesized now, or the reused artifact)."""
        if self.reused:
            r = self.reused
            return Attempt(0, r.record.rate, r.duration, self.segment.max_duration_seconds, r.speech)
        return self.match.final_attempt if self.match else None

    def _final(self, name: str) -> float | None:
        attempt = self.final_attempt
        return getattr(attempt, name) if attempt else None

    @property
    def natural_duration(self) -> float | None:
        if self.reused:
            return self.reused.record.natural_duration
        return self.match.natural_duration if self.match else None

    @property
    def final_duration(self) -> float | None:
        """Full WAV duration (``audio_duration``)."""
        return self._final("duration_seconds")

    @property
    def final_rate(self) -> float | None:
        return self._final("rate")

    @property
    def speech_duration(self) -> float | None:
        return self._final("speech_duration")

    @property
    def speech_end(self) -> float | None:
        return self._final("speech_end_seconds")

    @property
    def leading_silence(self) -> float | None:
        return self._final("leading_silence")

    @property
    def trailing_silence(self) -> float | None:
        """Silence after the last word inside the WAV (service padding)."""
        return self._final("trailing_silence")

    @property
    def unused_window(self) -> float | None:
        """Window time after the WAV ends (left as silence); only for accepted narration."""
        return self._final("unused_window") if self.status is SegmentStatus.ACCEPTED else None

    @property
    def padding_beyond_window(self) -> float | None:
        return self._final("padding_beyond_window")

    @property
    def overrun(self) -> float | None:
        """Spoken-speech overrun beyond the window."""
        return self._final("speech_overrun")


@dataclass
class BatchResult:
    manifest: Manifest
    out_dir: Path
    limits: RateLimits
    tolerance_seconds: float
    max_attempts: int
    started_at: datetime
    finished_at: datetime | None = None
    narration: list[NarrationResult] = field(default_factory=list)
    synthesis_calls: int = 0

    @property
    def audio_dir(self) -> Path:
        return self.out_dir / "audio"

    @property
    def overall_status(self) -> OverallStatus:
        statuses = [r.status for r in self.narration]
        if any(s in FAILURES for s in statuses):
            return OverallStatus.FAILED
        if all(s is SegmentStatus.ACCEPTED for s in statuses):
            return OverallStatus.READY
        return OverallStatus.REWRITE_REQUIRED

    def count(self, status: SegmentStatus) -> int:
        return sum(r.status is status for r in self.narration)

    @property
    def reused_count(self) -> int:
        return sum(r.reused is not None for r in self.narration)

    def timeline(self) -> list[NarrationResult | PreserveSegment]:
        by_id = {r.segment.id: r for r in self.narration}
        return [by_id.get(s.id, s) for s in self.manifest.segments]


def describe_attempt(attempt: Attempt, tolerance: float) -> str:
    spare = attempt.spare_seconds
    if spare >= 0:
        verdict = f"fits ({spare:.2f}s spare)"
    elif spare >= -tolerance:
        verdict = f"fits (speech overruns by {-spare:.2f}s, within tolerance)"
    else:
        verdict = f"too long (speech overruns by {-spare:.2f}s)"
    if attempt.padding_beyond_window > 0:
        verdict += f"; {attempt.padding_beyond_window:.2f}s trailing WAV silence beyond the window"
    return (
        f"Attempt {attempt.number}  Rate: {attempt.rate:.2f}x  WAV: {attempt.duration_seconds:.2f}s  "
        f"Speech: {attempt.speech_duration:.2f}s (lead {attempt.leading_silence:.2f}s, "
        f"trail {attempt.trailing_silence:.2f}s)  Result: {verdict}"
    )


def describe_accepted(item: "NarrationResult") -> str:
    return (
        f"{item.final_rate:.2f}x  WAV {item.final_duration:.2f}s  speech {item.speech_duration:.2f}s  "
        f"unused window {item.unused_window:.2f}s -> audio/{item.segment.filename}"
    )


def run_batch(
    manifest: Manifest,
    synthesize: SynthesizeFn,
    out_dir: str | Path,
    *,
    limits: RateLimits | None = None,
    tolerance_seconds: float = DEFAULT_BATCH_TOLERANCE,
    max_attempts: int = DEFAULT_BATCH_MAX_ATTEMPTS,
    debug: bool = False,
    log: Callable[[str], None] | None = None,
    artifacts: ArtifactIndex | None = None,
    voice: dict | None = None,
    reuse: bool = True,
) -> BatchResult:
    """Process every narration segment.

    ``artifacts`` + ``voice`` enable provenance: accepted WAVs are recorded, and (unless ``reuse``
    is False) a recorded WAV that is still valid is reused instead of re-synthesized.
    """
    limits = limits or RateLimits()
    track = artifacts is not None and voice is not None
    out_dir = Path(out_dir)
    result = BatchResult(manifest, out_dir, limits, tolerance_seconds, max_attempts, datetime.now(timezone.utc))
    result.audio_dir.mkdir(parents=True, exist_ok=True)
    say = log or (lambda line: None)

    def counted(text: str, path: Path, rate: float | None) -> Path:
        result.synthesis_calls += 1
        return synthesize(text, path, rate)

    segments = manifest.narration
    stopped_by: str | None = None
    for index, segment in enumerate(segments, start=1):
        if stopped_by:
            result.narration.append(
                NarrationResult(
                    segment,
                    SegmentStatus.NOT_PROCESSED,
                    f"Not processed: the batch stopped after a synthesis failure in {stopped_by}.",
                )
            )
            continue

        say(
            f"[{index:>2}/{len(segments)}] {segment.id}  start {format_timestamp(segment.start_ms)}  "
            f"window {segment.max_duration_seconds:.2f}s"
        )
        output = result.audio_dir / segment.filename
        if track and reuse:
            found, why = artifacts.check_reuse(
                segment.id,
                segment.text,
                voice,
                segment.max_duration_seconds,
                tolerance_seconds,
                limits,
                expected_file=output.relative_to(out_dir).as_posix(),
            )
            if found:
                item = NarrationResult(
                    segment,
                    SegmentStatus.ACCEPTED,
                    "Reused previously accepted audio: text and voice are unchanged and it still fits the window.",
                    output_path=output,
                    reused=found,
                )
                result.narration.append(item)
                say(f"        ACCEPTED (reused)  {describe_accepted(item)}")
                continue
            if why:
                say(f"        Previously accepted audio not reused: {why}.")

        had_previous = output.exists()
        calls_before = result.synthesis_calls
        try:
            match = match_duration(
                segment.text,
                segment.max_duration_seconds,
                output,
                counted,
                tolerance_seconds=tolerance_seconds,
                limits=limits,
                max_attempts=max_attempts,
                debug_dir=out_dir / "attempts" / segment.id if debug else None,
                on_attempt=lambda a: say("        " + describe_attempt(a, tolerance_seconds)),
            )
            status = SegmentStatus(match.status.value)
            reason = match.reason
            if track and status is SegmentStatus.ACCEPTED:
                artifacts.record_accepted(
                    segment.id,
                    segment.text,
                    voice,
                    output,
                    duration=match.final_duration,
                    natural_duration=match.natural_duration,
                    rate=match.final_rate,
                    attempts=len(match.attempts),
                    accepted_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
                )
        except Exception as exc:  # any unexpected processing error is a system failure for the batch
            match, status, reason = None, SegmentStatus.SYNTHESIS_FAILED, f"Processing error: {exc}"

        item = NarrationResult(
            segment,
            status,
            reason,
            match=match,
            output_path=output if status is SegmentStatus.ACCEPTED else None,
            previous_output_retained=had_previous and status is not SegmentStatus.ACCEPTED,
            synthesis_calls=result.synthesis_calls - calls_before,
        )
        if status in EDITORIAL and match is not None:
            item.rewrite = rewrite_diagnostics(segment, match, limits)
        result.narration.append(item)

        summary = f"        {status.value}"
        if status is SegmentStatus.ACCEPTED:
            summary += f"  {describe_accepted(item)}"
        elif item.rewrite:
            summary += (
                f"  needs ~{item.rewrite.required_rate:.2f}x; reduce {item.rewrite.reduction_label}"
            )
        else:
            summary += f"  {reason}"
        say(summary)

        if status is SegmentStatus.SYNTHESIS_FAILED:
            stopped_by = segment.id

    result.finished_at = datetime.now(timezone.utc)
    return result
