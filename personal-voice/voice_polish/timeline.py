"""Sample-accurate audio timeline built from the manifest.

The constructed track is, by design:

* the accepted Personal Voice WAV at each narration segment's exact start (never stretched, moved or
  regenerated; the rest of its window stays silent). Its spoken content must end inside the window;
  trailing service padding may continue past the window only while the timeline is free, and is left
  off the timeline (never cropped from the WAV) where it would reach the next segment;
* the original video's audio, copied sample-for-sample, inside each preserve segment;
* digital silence everywhere else, so no original presenter audio survives outside preserve regions.

Fades are added only at edges where the audio does not already start or end in silence: a cut into
continuous original audio (preserve boundaries) or a clip that starts/ends abruptly. They are a few
milliseconds long and sit inside the region, so no timing changes.
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Mapping

import numpy as np

from .manifest import Manifest, NarrationSegment

NARRATION = "narration"
PRESERVE = "preserve"

DEFAULT_FADE_MS = 5
# An edge quieter than this (-60 dBFS peak within the fade span) is already silent; no fade needed.
EDGE_SILENCE_PEAK = 10 ** (-60 / 20)
# A resampled clip may come out a sample or two longer than its window; trim at most this much.
RESAMPLE_SLACK_MS = 2
_ACTIVE_BLOCK_MS = 50
_ACTIVE_GATE_DBFS = -50.0


class TimelineError(Exception):
    def __init__(self, errors: list[str]):
        self.errors = errors
        super().__init__("; ".join(errors))


def ms_to_samples(ms: int, sample_rate: int) -> int:
    """Exact integer rounding of a millisecond timestamp to a sample index."""
    return (ms * sample_rate + 500) // 1000


@dataclass(frozen=True)
class Placement:
    id: str
    kind: str
    start: int  # first sample
    end: int  # one past the last sample of placed audio
    limit: int  # narration: end of the window; preserve: same as end
    speech_end: int | None = None  # narration: one past the last sample of spoken content
    trimmed: int = 0  # narration: trailing silent padding left off the timeline to avoid a collision

    @property
    def length(self) -> int:
        return self.end - self.start

    @property
    def beyond_window(self) -> int:
        """Placed samples (silent padding) past the end of the narration window."""
        return max(0, self.end - self.limit)


@dataclass(frozen=True)
class Timeline:
    sample_rate: int
    total: int
    placements: tuple[Placement, ...]  # sorted, non-overlapping

    def seconds(self, samples: int) -> float:
        return samples / self.sample_rate

    def of_kind(self, kind: str) -> list[Placement]:
        return [p for p in self.placements if p.kind == kind]

    def silence_regions(self) -> list[tuple[int, int]]:
        regions, cursor = [], 0
        for p in self.placements:
            if p.start > cursor:
                regions.append((cursor, p.start))
            cursor = max(cursor, p.end)
        if cursor < self.total:
            regions.append((cursor, self.total))
        return regions

    @property
    def narration_samples(self) -> int:
        return sum(p.length for p in self.of_kind(NARRATION))

    @property
    def preserved_samples(self) -> int:
        return sum(p.length for p in self.of_kind(PRESERVE))

    @property
    def silence_samples(self) -> int:
        return sum(end - start for start, end in self.silence_regions())


def plan_timeline(
    manifest: Manifest,
    sample_rate: int,
    total_samples: int,
    clip_samples: Mapping[str, int],
    speech_end_samples: Mapping[str, int] | None = None,
) -> Timeline:
    """Place every segment on a ``total_samples`` timeline; raise ``TimelineError`` listing all problems.

    ``speech_end_samples`` gives, per narration clip, where its spoken content ends (default: the
    whole clip is speech). The spoken content must fit the window. Trailing silent padding may run
    past the window into free time, but never into the next segment or past the end of the video:
    at that point only silent padding is left off the timeline (the WAV itself is never modified),
    and if spoken content would be cut the plan fails instead.
    """
    errors: list[str] = []
    slack = ms_to_samples(RESAMPLE_SLACK_MS, sample_rate)
    speech_ends = speech_end_samples or {}
    starts = sorted(ms_to_samples(seg.start_ms, sample_rate) for seg in manifest.segments)

    def next_start(after: int) -> int:
        later = [s for s in starts if s > after]
        return min(later[0], total_samples) if later else total_samples

    placements: list[Placement] = []
    for seg in manifest.segments:
        start = ms_to_samples(seg.start_ms, sample_rate)
        limit = ms_to_samples(seg.end_ms, sample_rate)
        if limit > total_samples:
            errors.append(
                f"{seg.id} ends at {seg.end_ms / 1000:.3f}s, after the source video ends "
                f"({total_samples / sample_rate:.3f}s)"
            )
            continue
        if isinstance(seg, NarrationSegment):
            length = clip_samples.get(seg.id)
            if length is None:
                errors.append(f"{seg.id}: no narration audio")
                continue
            speech_end = start + min(length, speech_ends.get(seg.id, length))
            if speech_end > limit + slack:
                errors.append(
                    f"{seg.id}: spoken narration runs {(speech_end - start) / sample_rate:.3f}s, longer than its "
                    f"{(limit - start) / sample_rate:.3f}s window"
                )
                continue
            end = start + length
            hard = next_start(start)
            trimmed = 0
            if end > hard:
                if speech_end > hard + slack:
                    errors.append(
                        f"{seg.id}: spoken narration would overlap the next segment or the end of the video"
                    )
                    continue
                trimmed = end - hard  # silent padding (or resampler rounding) only
                end = hard
            placements.append(Placement(seg.id, NARRATION, start, end, limit, min(speech_end, end), trimmed))
        else:
            placements.append(Placement(seg.id, PRESERVE, start, limit, limit))
    placements.sort(key=lambda p: (p.start, p.end))
    for first, second in zip(placements, placements[1:]):
        if second.start < first.end:
            errors.append(f"{first.id} and {second.id} overlap on the timeline")
    if errors:
        raise TimelineError(errors)
    return Timeline(sample_rate, total_samples, tuple(placements))


@dataclass(frozen=True)
class EdgeCheck:
    id: str
    edge: str  # "start" or "end"
    at_seconds: float
    peak_dbfs: float | None
    faded: bool


def fade_curve(length: int) -> np.ndarray:
    """Raised-sine fade-in gains from ~0 to ~1 (reverse for a fade-out)."""
    return (np.sin(0.5 * np.pi * (np.arange(length) + 0.5) / length) ** 2).astype(np.float32)


def _edge(audio: np.ndarray, placement: Placement, edge: str, fade_len: int, timeline: Timeline, enabled: bool) -> EdgeCheck:
    span = audio[:fade_len] if edge == "start" else audio[-fade_len:]
    peak = float(np.max(np.abs(span))) if span.size else 0.0
    faded = enabled and peak > EDGE_SILENCE_PEAK
    if faded:
        curve = fade_curve(len(span))[:, None]
        if edge == "start":
            audio[: len(span)] *= curve
        else:
            audio[-len(span) :] *= curve[::-1]
    at = placement.start if edge == "start" else placement.end
    return EdgeCheck(placement.id, edge, timeline.seconds(at), dbfs(peak), faded)


def compose(
    timeline: Timeline,
    channels: int,
    narration: Mapping[str, np.ndarray],
    source: np.ndarray | None,
    *,
    fade_ms: float = DEFAULT_FADE_MS,
) -> tuple[np.ndarray, list[EdgeCheck]]:
    """Build the full ``(total, channels)`` float32 track and report every edge decision.

    ``narration`` maps segment IDs to clips shaped ``(n,)`` (mono, duplicated at unity gain to every
    channel) or ``(n, channels)``. ``source`` is the original audio, ``(m, channels)``.
    """
    master = np.zeros((timeline.total, channels), dtype=np.float32)
    fade_len = max(1, round(fade_ms * timeline.sample_rate / 1000))
    edges: list[EdgeCheck] = []
    for p in timeline.placements:
        if p.kind == NARRATION:
            clip = np.asarray(narration[p.id], dtype=np.float32)
            clip = np.repeat(clip[:, None], channels, axis=1) if clip.ndim == 1 else clip
            region = clip[: p.length].copy()
            span = min(fade_len, len(region) // 2) or 1
            edges.append(_edge(region, p, "start", span, timeline, True))
            edges.append(_edge(region, p, "end", span, timeline, True))
        else:
            if source is None:
                raise TimelineError([f"{p.id}: the source video has no audio to preserve"])
            region = np.zeros((p.length, channels), dtype=np.float32)
            available = source[p.start : p.end]
            region[: len(available)] = available
            span = min(fade_len, len(region) // 2) or 1
            # A preserve region that starts at 0 or runs to the end of the video is not a cut.
            edges.append(_edge(region, p, "start", span, timeline, p.start > 0))
            edges.append(_edge(region, p, "end", span, timeline, p.end < timeline.total))
        master[p.start : p.start + len(region)] = region
    return master, edges


# --- measurements -------------------------------------------------------------------------------


def dbfs(amplitude: float) -> float | None:
    return round(20 * math.log10(amplitude), 2) if amplitude > 0 else None


def levels(samples: np.ndarray, sample_rate: int) -> dict:
    """Peak, RMS and speech-active RMS (50 ms blocks above -50 dBFS) in dBFS."""
    x = np.asarray(samples, dtype=np.float64)
    if x.size == 0:
        return {"peak_dbfs": None, "rms_dbfs": None, "active_rms_dbfs": None}
    mono_power = np.mean(x * x, axis=1) if x.ndim == 2 else x * x
    block = max(1, round(sample_rate * _ACTIVE_BLOCK_MS / 1000))
    usable = len(mono_power) // block * block
    active = None
    if usable:
        blocks = mono_power[:usable].reshape(-1, block).mean(axis=1)
        gate = 10 ** (_ACTIVE_GATE_DBFS / 10)
        loud = blocks[blocks > gate]
        active = dbfs(math.sqrt(float(loud.mean()))) if loud.size else None
    return {
        "peak_dbfs": dbfs(float(np.max(np.abs(x)))),
        "rms_dbfs": dbfs(math.sqrt(float(mono_power.mean()))),
        "active_rms_dbfs": active,
    }


def snr_db(reference: np.ndarray, actual: np.ndarray) -> float | None:
    """How closely ``actual`` reproduces ``reference``: signal power over difference power, in dB."""
    ref = np.asarray(reference, dtype=np.float64)
    diff = np.asarray(actual, dtype=np.float64) - ref
    signal, noise = float(np.sum(ref * ref)), float(np.sum(diff * diff))
    if signal == 0:
        return None
    return math.inf if noise == 0 else round(10 * math.log10(signal / noise), 2)


def leakage_gain(residual: np.ndarray, source: np.ndarray) -> float | None:
    """Least-squares gain of ``source`` inside ``residual``: ~1 if the original audio was mixed in, ~0 if not."""
    src = np.asarray(source, dtype=np.float64).ravel()
    energy = float(np.dot(src, src))
    if energy == 0:
        return None
    return float(np.dot(np.asarray(residual, dtype=np.float64).ravel(), src) / energy)
