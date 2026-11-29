"""WAV duration measurement and speech/silence analysis.

Azure pads synthesized clips with silence (short clips are often padded to a fixed length, e.g. a
0.85 s phrase in a 1.82 s WAV), so the WAV duration overstates how long the narration actually
speaks. ``analyze_speech`` measures the spoken content deterministically from the samples alone
(no speech-to-text):

* the signal is split into consecutive ``SPEECH_FRAME_MS`` (10 ms) frames;
* a frame is *active* when its RMS level is above ``SPEECH_THRESHOLD_DBFS`` (-65 dBFS);
* speech runs from the start of the first active frame to the end of the last active frame.

Only leading and trailing silence are measured; pauses inside the speech always count as speech.
The threshold is deliberately conservative: Azure's padding is digital silence or a noise floor
around -84 dBFS, while the quietest speech onsets and word tails measured on real Personal Voice
clips are around -45 to -63 dBFS. Anything above -65 dBFS is treated as speech, so quiet speech
is never classified as silence. If no frame is active (e.g. an all-zero WAV) the whole file is
treated as content, so analysis can never make a clip look shorter than it is.
"""

from __future__ import annotations

import math
import wave
from dataclasses import dataclass
from pathlib import Path

import numpy as np

SPEECH_THRESHOLD_DBFS = -65.0
SPEECH_FRAME_MS = 10


class AudioError(Exception):
    """Raised when a WAV file cannot be read or measured."""


def wav_duration_seconds(path: str | Path) -> float:
    """Return the playback duration of a PCM WAV file in seconds."""
    path = Path(path)
    if not path.is_file():
        raise AudioError(f"WAV file not found: {path}")
    try:
        with wave.open(str(path), "rb") as wav:
            rate = wav.getframerate()
            frames = wav.getnframes()
    except (wave.Error, EOFError) as exc:
        raise AudioError(f"Not a readable PCM WAV file: {path} ({exc})") from exc
    if rate <= 0:
        raise AudioError(f"WAV file has an invalid sample rate: {path}")
    return frames / rate


@dataclass(frozen=True)
class SpeechAnalysis:
    """Where the spoken content sits inside a clip. Sample indices are exact; seconds are derived."""

    sample_rate: int
    total_samples: int
    speech_start_sample: int
    speech_end_sample: int  # one past the last sample of the last active frame
    speech_detected: bool
    threshold_dbfs: float = SPEECH_THRESHOLD_DBFS
    frame_ms: int = SPEECH_FRAME_MS

    @property
    def audio_duration(self) -> float:
        return self.total_samples / self.sample_rate

    @property
    def speech_start(self) -> float:
        return self.speech_start_sample / self.sample_rate

    @property
    def speech_end(self) -> float:
        """Time from the start of the WAV to the end of speech: what has to fit in a window."""
        return self.speech_end_sample / self.sample_rate

    @property
    def speech_duration(self) -> float:
        return (self.speech_end_sample - self.speech_start_sample) / self.sample_rate

    @property
    def leading_silence(self) -> float:
        return self.speech_start

    @property
    def trailing_silence(self) -> float:
        return (self.total_samples - self.speech_end_sample) / self.sample_rate

    def as_dict(self, digits: int = 3) -> dict:
        return {
            "audio_duration": round(self.audio_duration, digits),
            "speech_duration": round(self.speech_duration, digits),
            "leading_silence": round(self.leading_silence, digits),
            "trailing_silence": round(self.trailing_silence, digits),
            "speech_end": round(self.speech_end, digits),
            "speech_detected": self.speech_detected,
        }


def analyze_samples(
    samples: np.ndarray,
    sample_rate: int,
    *,
    threshold_dbfs: float = SPEECH_THRESHOLD_DBFS,
    frame_ms: int = SPEECH_FRAME_MS,
) -> SpeechAnalysis:
    """Analyze float samples in [-1, 1], shaped ``(n,)`` or ``(n, channels)``."""
    if sample_rate <= 0:
        raise AudioError("Sample rate must be positive.")
    x = np.asarray(samples, dtype=np.float64)
    power = np.mean(x * x, axis=1) if x.ndim == 2 else x * x
    n = len(power)
    frame = max(1, round(sample_rate * frame_ms / 1000))
    frames = math.ceil(n / frame)
    if frames == 0:
        return SpeechAnalysis(sample_rate, 0, 0, 0, False, threshold_dbfs, frame_ms)
    padded = np.zeros(frames * frame)
    padded[:n] = power
    frame_power = padded.reshape(frames, frame).mean(axis=1)
    # Partial last frame: average over its real samples only.
    tail = n - (frames - 1) * frame
    frame_power[-1] = padded[(frames - 1) * frame : (frames - 1) * frame + tail].mean()
    active = np.flatnonzero(frame_power > 10 ** (threshold_dbfs / 10))
    if active.size == 0:
        return SpeechAnalysis(sample_rate, n, 0, n, False, threshold_dbfs, frame_ms)
    start = int(active[0]) * frame
    end = min(n, (int(active[-1]) + 1) * frame)
    return SpeechAnalysis(sample_rate, n, start, end, True, threshold_dbfs, frame_ms)


def read_wav_samples(path: str | Path) -> tuple[np.ndarray, int]:
    """Read a 16-bit PCM WAV as float samples ``(n, channels)`` in [-1, 1] and its sample rate."""
    path = Path(path)
    if not path.is_file():
        raise AudioError(f"WAV file not found: {path}")
    try:
        with wave.open(str(path), "rb") as wav:
            rate, width, channels = wav.getframerate(), wav.getsampwidth(), wav.getnchannels()
            raw = wav.readframes(wav.getnframes())
    except (wave.Error, EOFError) as exc:
        raise AudioError(f"Not a readable PCM WAV file: {path} ({exc})") from exc
    if width != 2:
        raise AudioError(f"Only 16-bit PCM WAV files can be analyzed: {path} is {8 * width}-bit")
    if rate <= 0:
        raise AudioError(f"WAV file has an invalid sample rate: {path}")
    data = np.frombuffer(raw, dtype="<i2").astype(np.float64) / 32768.0
    return data[: len(data) // channels * channels].reshape(-1, channels), rate


def analyze_speech(path: str | Path) -> SpeechAnalysis:
    """Measure audio duration, spoken-content duration, and leading/trailing silence of a WAV."""
    samples, rate = read_wav_samples(path)
    return analyze_samples(samples, rate)
