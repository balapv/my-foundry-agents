"""Target-versus-actual duration comparison."""

from __future__ import annotations

from dataclasses import dataclass

DEFAULT_TOLERANCE_SECONDS = 0.25


@dataclass(frozen=True)
class TimingComparison:
    target_seconds: float
    actual_seconds: float
    tolerance_seconds: float

    @property
    def delta_seconds(self) -> float:
        return self.actual_seconds - self.target_seconds

    @property
    def delta_percent(self) -> float:
        return self.delta_seconds / self.target_seconds * 100.0

    @property
    def within_tolerance(self) -> bool:
        return abs(self.delta_seconds) <= self.tolerance_seconds

    @property
    def verdict(self) -> str:
        if self.within_tolerance:
            return "ON TARGET"
        return "TOO LONG" if self.delta_seconds > 0 else "TOO SHORT"


def compare_duration(
    actual_seconds: float,
    target_seconds: float,
    tolerance_seconds: float = DEFAULT_TOLERANCE_SECONDS,
) -> TimingComparison:
    if target_seconds <= 0:
        raise ValueError("Target duration must be greater than 0 seconds.")
    if tolerance_seconds < 0:
        raise ValueError("Tolerance must not be negative.")
    if actual_seconds < 0:
        raise ValueError("Actual duration must not be negative.")
    return TimingComparison(target_seconds, actual_seconds, tolerance_seconds)
