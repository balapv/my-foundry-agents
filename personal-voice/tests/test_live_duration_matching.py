"""Live Personal Voice duration-matching cases from the Contoso Air demo. Opt in with VOICE_POLISH_LIVE=1."""

import os

import pytest

from voice_polish.cli import PROJECT_DIR, _make_synthesize
from voice_polish.config import load_config, load_dotenv_file
from voice_polish.matching import RateLimits, Status, match_duration

pytestmark = [
    pytest.mark.live,
    pytest.mark.skipif(os.environ.get("VOICE_POLISH_LIVE") != "1", reason="set VOICE_POLISH_LIVE=1"),
]

LIVE_DIR = PROJECT_DIR / "output" / "live"

CASES = {
    "A": ("This is a native voice agent in Microsoft Foundry.", 4.0, {Status.ACCEPTED}),
    "B": (
        "I've grounded it in Contoso Air's policies using file search, and connected it through APIs to "
        "operational systems for reservations, flight status, and seat availability.",
        10.0,
        {Status.ACCEPTED, Status.REWRITE_REQUIRED},
    ),
    "C": (
        "What makes this interesting isn't simply that AI can speak. It's that the agent can bring together "
        "customer context, company policy, and live business systems inside a natural, real-time conversation.",
        12.0,
        {Status.ACCEPTED, Status.REWRITE_REQUIRED},
    ),
}


@pytest.fixture(scope="module")
def synthesize():
    load_dotenv_file(PROJECT_DIR / ".env")
    return _make_synthesize(load_config())


@pytest.mark.parametrize("case", sorted(CASES))
def test_live_duration_matching(case, synthesize):
    text, window, allowed = CASES[case]
    limits = RateLimits()
    result = match_duration(
        text, window, LIVE_DIR / f"case_{case}.wav", synthesize, limits=limits, debug_dir=LIVE_DIR / f"case_{case}_attempts"
    )

    def s(v):
        return "n/a" if v is None else f"{v:.3f}s"

    print(
        f"\ncase {case}: status={result.status.value} window={window:.2f}s natural={s(result.natural_duration)} "
        f"final={s(result.final_duration)} silence={s(result.trailing_silence)} final_rate={result.final_rate}x "
        f"required_rate={result.required_rate} attempts={len(result.attempts)} "
        f"rates={[a.rate for a in result.attempts]} durations={[round(a.duration_seconds, 3) for a in result.attempts]}"
        f"\n  reason: {result.reason}"
    )

    assert result.status in allowed, result.reason
    assert all(1.0 <= a.rate <= limits.max_rate for a in result.attempts)
    if result.status is Status.ACCEPTED:
        assert result.final_duration <= window + result.tolerance_seconds
        assert result.output_path.exists()
    if result.status is Status.REWRITE_REQUIRED:
        assert result.required_rate > limits.max_rate
        assert len(result.attempts) == 1
    if case == "A":
        assert result.final_rate == 1.0