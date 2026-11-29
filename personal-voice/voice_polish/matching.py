"""Duration-aware Personal Voice synthesis: fit narration into an available speaking window.

The target duration is the *maximum* window available for the narration, not a length to fill:

* Narration that fits at the natural rate is accepted at 1.0x; the rest of the window is silence.
  Speech is never slowed down to fill the window.
* Narration that overruns is sped up conservatively, up to a quality limit (default 1.10x).
* If fitting the window needs a faster rate than the quality limit, the result is REWRITE_REQUIRED
  rather than hurried narration.

Model: speech_end ~= natural_speech_end / rate, where speech_end is the time from the start of the
WAV to the end of the last spoken word (trailing service padding is ignored for fitting; see
``audio.analyze_speech``). Each attempt yields one estimate, ``speech_end * rate``. Synthesis is
nondeterministic, so the required rate is computed from the *mean* of all estimates, which damps
run-to-run noise instead of chasing it:

    required_rate = mean(speech_end_i * rate_i) / available_window
"""

from __future__ import annotations

import math
import os
import shutil
import statistics
import tempfile
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from enum import Enum
from pathlib import Path

from .audio import AudioError, SpeechAnalysis, analyze_speech
from .synthesis import SynthesisError

NATURAL_RATE = 1.0
# Azure Speech accepts prosody rate multipliers up to 2.0. Listening tests: 1.09x sounded natural,
# 1.14x noticeably hurried, so automatic matching stops at 1.10x. The hard limit caps how far
# the quality limit may be raised.
SERVICE_MAX_RATE = 2.0
DEFAULT_QUALITY_MAX_RATE = 1.10
DEFAULT_HARD_MAX_RATE = 1.15
DEFAULT_MAX_ATTEMPTS = 6
RATE_DECIMALS = 2

# synthesize(text, output_path, rate) -> path; rate None means the natural/default rate.
SynthesizeFn = Callable[[str, Path, "float | None"], Path]


class Status(str, Enum):
    ACCEPTED = "ACCEPTED"
    REWRITE_REQUIRED = "REWRITE_REQUIRED"
    NOT_CONVERGED = "NOT_CONVERGED"
    SYNTHESIS_FAILED = "SYNTHESIS_FAILED"


def default_tolerance(available_seconds: float) -> float:
    """Default allowed overrun beyond the window, absorbing run-to-run synthesis noise."""
    return max(0.25, available_seconds * 0.05)


@dataclass(frozen=True)
class RateLimits:
    """``max_rate`` is the automatic quality limit; ``hard_max_rate`` is the safety ceiling for it."""

    max_rate: float = DEFAULT_QUALITY_MAX_RATE
    hard_max_rate: float = DEFAULT_HARD_MAX_RATE

    def __post_init__(self) -> None:
        if not NATURAL_RATE <= self.max_rate <= self.hard_max_rate <= SERVICE_MAX_RATE:
            raise ValueError(
                f"Rate limits must satisfy 1.0 <= max rate <= hard max rate <= {SERVICE_MAX_RATE}, "
                f"got max rate={self.max_rate}, hard max rate={self.hard_max_rate}."
            )


@dataclass(frozen=True)
class Attempt:
    """One synthesis. ``duration_seconds`` is the full WAV; ``speech`` locates the spoken content.

    Fit is judged on ``speech_end_seconds`` (start of the WAV to the end of speech), so silence the
    service appends after the last word never forces a speed-up or a rewrite. The WAV itself is
    never cropped; padding beyond the window is reported separately and handled by assembly.
    """

    number: int
    rate: float
    duration_seconds: float
    available_seconds: float
    speech: SpeechAnalysis | None = None

    @property
    def speech_end_seconds(self) -> float:
        return self.speech.speech_end if self.speech else self.duration_seconds

    @property
    def speech_duration(self) -> float:
        return self.speech.speech_duration if self.speech else self.duration_seconds

    @property
    def leading_silence(self) -> float:
        return self.speech.leading_silence if self.speech else 0.0

    @property
    def trailing_silence(self) -> float:
        """Silence after the last word inside the WAV (service padding)."""
        return self.speech.trailing_silence if self.speech else 0.0

    @property
    def spare_seconds(self) -> float:
        """Positive: window left after the speech ends. Negative: spoken-speech overrun."""
        return self.available_seconds - self.speech_end_seconds

    @property
    def unused_window(self) -> float:
        """Window time not covered by the WAV file at all."""
        return max(0.0, self.available_seconds - self.duration_seconds)

    @property
    def speech_overrun(self) -> float:
        return max(0.0, self.speech_end_seconds - self.available_seconds)

    @property
    def padding_beyond_window(self) -> float:
        """Trailing WAV silence that extends past the window (harmless, unlike a speech overrun)."""
        return max(0.0, self.duration_seconds - max(self.available_seconds, self.speech_end_seconds))


@dataclass(frozen=True)
class RatePlan:
    estimated_natural_seconds: float
    required_rate: float
    rate: float
    feasible: bool


def estimate_natural_duration(observations: Sequence[tuple[float, float]]) -> float:
    """Mean natural-rate duration from ``(rate, measured_seconds)`` observations."""
    if not observations:
        raise ValueError("At least one observation is required.")
    return statistics.fmean(duration * rate for rate, duration in observations)


def plan_next_rate(
    observations: Sequence[tuple[float, float]], available_seconds: float, limits: RateLimits
) -> RatePlan:
    """Rate needed to fit the window; never below 1.0x, infeasible above the quality limit.

    The rate is rounded *up* to ``RATE_DECIMALS`` so rounding never leaves a planned overrun.
    """
    natural = estimate_natural_duration(observations)
    scale = 10**RATE_DECIMALS
    # round() first so float noise such as 1.0800000000000002 does not round up to 1.09.
    required = math.ceil(round(natural / available_seconds * scale, 6)) / scale
    return RatePlan(natural, required, max(NATURAL_RATE, required), required <= limits.max_rate)


@dataclass
class MatchResult:
    status: Status
    reason: str
    available_seconds: float
    tolerance_seconds: float
    limits: RateLimits
    attempts: list[Attempt] = field(default_factory=list)
    output_path: Path | None = None
    estimated_natural_seconds: float | None = None
    required_rate: float | None = None

    @property
    def final_attempt(self) -> Attempt | None:
        return self.attempts[-1] if self.attempts else None

    @property
    def natural_duration(self) -> float | None:
        first = self.attempts[0] if self.attempts else None
        return first.duration_seconds if first and first.rate == NATURAL_RATE else None

    @property
    def final_duration(self) -> float | None:
        """Full WAV duration of the final attempt (``audio_duration``)."""
        return self.final_attempt.duration_seconds if self.final_attempt else None

    @property
    def final_rate(self) -> float | None:
        return self.final_attempt.rate if self.final_attempt else None

    def _final(self, name: str) -> float | None:
        return getattr(self.final_attempt, name) if self.final_attempt else None

    @property
    def speech_duration(self) -> float | None:
        return self._final("speech_duration")

    @property
    def leading_silence(self) -> float | None:
        return self._final("leading_silence")

    @property
    def trailing_silence(self) -> float | None:
        return self._final("trailing_silence")

    @property
    def unused_window(self) -> float | None:
        return self._final("unused_window")

    @property
    def padding_beyond_window(self) -> float | None:
        return self._final("padding_beyond_window")

    @property
    def overrun(self) -> float | None:
        """Spoken-speech overrun beyond the window (padding is not an overrun)."""
        return self._final("speech_overrun")


def _publish(source: Path, destination: Path) -> None:
    """Atomically place the accepted WAV at ``destination``."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    staging = destination.with_name(destination.name + ".partial")
    shutil.copyfile(source, staging)
    os.replace(staging, destination)


def _accept_reason(attempt: Attempt) -> str:
    where = "within available window" if attempt.spare_seconds >= 0 else "within the window's overrun tolerance"
    padding = (
        f" (WAV has {attempt.padding_beyond_window:.2f}s of trailing silence beyond the window)"
        if attempt.padding_beyond_window > 0
        else ""
    )
    if attempt.rate == NATURAL_RATE:
        return f"Natural narration fits {where}{padding}."
    return f"Narration fits {where} at {attempt.rate:.2f}x{padding}."


def match_duration(
    text: str,
    available_seconds: float,
    output_path: str | Path,
    synthesize: SynthesizeFn,
    *,
    tolerance_seconds: float | None = None,
    limits: RateLimits | None = None,
    max_attempts: int = DEFAULT_MAX_ATTEMPTS,
    debug_dir: str | Path | None = None,
    analyze: Callable[[Path], SpeechAnalysis] = analyze_speech,
    on_attempt: Callable[[Attempt], None] | None = None,
) -> MatchResult:
    """Synthesize ``text`` so it fits within ``available_seconds`` (+ ``tolerance_seconds`` overrun).

    ``output_path`` is written only when the result is ACCEPTED, so a previously accepted file
    is never replaced by a failed run. Attempt WAVs are kept in ``debug_dir`` when given,
    otherwise they live in a temporary directory that is removed afterwards.
    """
    if not text or not text.strip():
        raise ValueError("Text to synthesize must not be empty.")
    if available_seconds <= 0:
        raise ValueError("Available duration must be greater than 0 seconds.")
    if max_attempts < 1:
        raise ValueError("max_attempts must be at least 1.")
    tolerance = default_tolerance(available_seconds) if tolerance_seconds is None else tolerance_seconds
    if tolerance < 0:
        raise ValueError("Tolerance must not be negative.")
    limits = limits or RateLimits()
    output_path = Path(output_path)

    result = MatchResult(Status.NOT_CONVERGED, "", available_seconds, tolerance, limits)

    if debug_dir is not None:
        work_dir = Path(debug_dir)
        work_dir.mkdir(parents=True, exist_ok=True)
        for stale in work_dir.glob("attempt_*.wav"):
            stale.unlink()
        cleanup = None
    else:
        output_path.parent.mkdir(parents=True, exist_ok=True)
        cleanup = tempfile.TemporaryDirectory(prefix=".voice_polish_", dir=output_path.parent)
        work_dir = Path(cleanup.name)

    try:
        rate = NATURAL_RATE
        for number in range(1, max_attempts + 1):
            attempt_path = work_dir / f"attempt_{number:02d}_rate_{rate:.2f}.wav"
            try:
                synthesize(text, attempt_path, None if rate == NATURAL_RATE else rate)
                speech = analyze(attempt_path)
            except (SynthesisError, AudioError) as exc:
                result.status = Status.SYNTHESIS_FAILED
                result.reason = str(exc)
                return result

            attempt = Attempt(number, rate, speech.audio_duration, available_seconds, speech)
            result.attempts.append(attempt)
            if on_attempt:
                on_attempt(attempt)

            if attempt.spare_seconds >= -tolerance:
                _publish(attempt_path, output_path)
                result.status = Status.ACCEPTED
                result.reason = _accept_reason(attempt)
                result.output_path = output_path
                return result

            plan = plan_next_rate(
                [(a.rate, a.speech_end_seconds) for a in result.attempts], available_seconds, limits
            )
            result.estimated_natural_seconds = plan.estimated_natural_seconds
            result.required_rate = plan.required_rate
            if not plan.feasible:
                result.status = Status.REWRITE_REQUIRED
                result.reason = (
                    f"Required speaking rate (~{plan.required_rate:.2f}x) exceeds the preferred "
                    f"{limits.max_rate:.2f}x quality threshold."
                )
                return result
            rate = plan.rate

        result.status = Status.NOT_CONVERGED
        result.reason = (
            f"No attempt fit within {available_seconds:.2f}s (+{tolerance:.2f}s) after {max_attempts} attempts."
        )
        return result
    finally:
        if cleanup is not None:
            cleanup.cleanup()
