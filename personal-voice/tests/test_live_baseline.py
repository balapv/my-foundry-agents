"""Live baseline acceptance test against Azure Speech. Opt in with VOICE_POLISH_LIVE=1."""

import os

import pytest

from voice_polish.audio import wav_duration_seconds
from voice_polish.cli import BASELINE_TARGET_SECONDS, BASELINE_TEXT, PROJECT_DIR
from voice_polish.config import load_config, load_dotenv_file
from voice_polish.synthesis import synthesize_to_wav
from voice_polish.timing import compare_duration

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(os.environ.get("VOICE_POLISH_LIVE") != "1", reason="set VOICE_POLISH_LIVE=1"),
]


def test_baseline_personal_voice_synthesis(tmp_path):
    load_dotenv_file(PROJECT_DIR / ".env")
    config = load_config()
    wav = synthesize_to_wav(BASELINE_TEXT, tmp_path / "baseline.wav", config)

    actual = wav_duration_seconds(wav)
    result = compare_duration(actual, BASELINE_TARGET_SECONDS)
    print(f"\nbaseline: actual={actual:.3f}s target={BASELINE_TARGET_SECONDS}s -> {result.verdict}")

    # Phase 1 proves synthesis + measurement; hitting the target is Phase 2's job.
    assert 1.0 < actual < 10.0
