import itertools
from pathlib import Path
from types import SimpleNamespace

import azure.cognitiveservices.speech as speechsdk
import pytest

from test_voice_polish import CONFIG, PROFILE_ID, VALID_ENV, FakeSynthesizer, make_speech_wav, make_wav
from voice_polish import cli
from voice_polish.config import ConfigError, load_config
from voice_polish.matching import (
    RateLimits,
    Status,
    default_tolerance,
    match_duration,
    plan_next_rate,
)
from voice_polish.ssml import build_personal_voice_ssml
from voice_polish.synthesis import SynthesisError, synthesize_to_wav


class FakeVoice:
    """Rate-aware fake: duration = natural / rate, with optional per-call noise factors."""

    def __init__(self, natural, noise=(1.0,), honours_rate=True):
        self.natural = natural
        self.noise = itertools.cycle(noise)
        self.honours_rate = honours_rate
        self.rates = []

    def __call__(self, text, path, rate):
        self.rates.append(rate)
        effective = (rate or 1.0) if self.honours_rate else 1.0
        make_wav(Path(path), self.natural / effective * next(self.noise))
        return Path(path)


def run(voice, window, tmp_path, **kwargs):
    return match_duration("Hello there.", window, tmp_path / "final.wav", voice, **kwargs)


# --- tolerance & rate planning ---------------------------------------------------------------


def test_default_overrun_tolerance_is_max_of_quarter_second_and_five_percent():
    assert default_tolerance(4.0) == pytest.approx(0.25)
    assert default_tolerance(12.0) == pytest.approx(0.6)


def test_rate_calculation_speeds_up_long_narration():
    plan = plan_next_rate([(1.0, 10.8)], 10.0, RateLimits())
    assert plan.required_rate == pytest.approx(1.08)
    assert plan.rate == pytest.approx(1.08)
    assert plan.feasible


def test_rate_calculation_never_slows_below_natural_rate():
    plan = plan_next_rate([(1.0, 3.0)], 4.0, RateLimits())
    assert plan.required_rate == pytest.approx(0.75)
    assert plan.rate == 1.0


def test_rate_above_quality_limit_is_infeasible():
    plan = plan_next_rate([(1.0, 13.64)], 12.0, RateLimits())
    assert plan.required_rate == pytest.approx(1.14)
    assert not plan.feasible


def test_rate_is_rounded_up_so_rounding_never_plans_an_overrun():
    # 10.52 / 10 = 1.052: rounding to nearest (1.05) would still overrun the window.
    assert plan_next_rate([(1.0, 10.52)], 10.0, RateLimits()).rate == pytest.approx(1.06)
    # 1.104 rounds up to 1.11, beyond the 1.10x quality limit.
    assert not plan_next_rate([(1.0, 11.04)], 10.0, RateLimits()).feasible


def test_rate_estimate_averages_noisy_attempts_instead_of_chasing_the_last_one():
    # Natural estimates 10.6 and 1.06 * 10.5 = 11.13 average to 10.865 -> 1.09.
    plan = plan_next_rate([(1.0, 10.6), (1.06, 10.5)], 10.0, RateLimits())
    assert plan.estimated_natural_seconds == pytest.approx(10.865)
    assert plan.rate == pytest.approx(1.09)


def test_default_rate_limits():
    assert RateLimits().max_rate == pytest.approx(1.10)
    assert RateLimits().hard_max_rate == pytest.approx(1.15)


@pytest.mark.parametrize(("quality", "hard"), [(0.9, 1.15), (1.2, 1.15), (1.1, 2.5)])
def test_rate_limits_are_validated(quality, hard):
    with pytest.raises(ValueError):
        RateLimits(quality, hard)


# --- short narration: keep the natural rate, the rest is silence ------------------------------


def test_short_natural_narration_is_accepted_at_natural_rate_with_trailing_silence(tmp_path):
    voice = FakeVoice(3.49)
    result = run(voice, 4.0, tmp_path)
    assert result.status is Status.ACCEPTED
    assert voice.rates == [None]
    assert result.final_rate == 1.0
    assert result.natural_duration == pytest.approx(3.49)
    assert result.final_duration == pytest.approx(3.49)
    assert result.available_seconds == 4.0
    assert result.unused_window == pytest.approx(0.51)
    assert result.overrun == 0.0
    assert result.reason == "Natural narration fits within available window."
    assert result.output_path.exists()


def test_short_narration_is_never_slowed_to_fill_the_window(tmp_path):
    voice = FakeVoice(2.0)
    result = run(voice, 4.0, tmp_path)
    assert result.status is Status.ACCEPTED
    assert voice.rates == [None]
    assert result.unused_window == pytest.approx(2.0)


def test_small_overrun_within_tolerance_is_accepted_at_natural_rate(tmp_path):
    voice = FakeVoice(4.1)
    result = run(voice, 4.0, tmp_path)
    assert result.status is Status.ACCEPTED
    assert voice.rates == [None]
    assert result.unused_window == 0.0
    assert result.overrun == pytest.approx(0.1, abs=1e-3)
    assert "overrun tolerance" in result.reason


# --- long narration: conservative speed-up or rewrite ----------------------------------------


def test_slightly_long_narration_is_sped_up_conservatively(tmp_path):
    voice = FakeVoice(10.8)
    result = run(voice, 10.0, tmp_path)
    assert result.status is Status.ACCEPTED
    assert voice.rates == [None, pytest.approx(1.08)]
    assert result.natural_duration == pytest.approx(10.8)
    assert result.final_rate == pytest.approx(1.08)
    assert result.final_duration <= 10.0 + result.tolerance_seconds
    assert "1.08x" in result.reason


def test_narration_needing_exactly_the_quality_limit_is_accepted(tmp_path):
    voice = FakeVoice(11.0)
    result = run(voice, 10.0, tmp_path, tolerance_seconds=0)
    assert result.status is Status.ACCEPTED
    assert result.final_rate == pytest.approx(1.10)


def test_nondeterministic_durations_converge_within_quality_limit(tmp_path):
    voice = FakeVoice(10.6, noise=(1.0, 1.05, 0.97))
    result = run(voice, 10.0, tmp_path, tolerance_seconds=0)
    assert result.status is Status.ACCEPTED
    assert len(result.attempts) == 3
    assert result.final_duration <= 10.0
    assert all(1.0 <= a.rate <= 1.10 for a in result.attempts)


def test_narration_needing_more_than_quality_limit_returns_rewrite_required(tmp_path):
    voice = FakeVoice(13.64)
    result = run(voice, 12.0, tmp_path)
    assert result.status is Status.REWRITE_REQUIRED
    assert result.required_rate == pytest.approx(1.14)
    assert result.natural_duration == pytest.approx(13.64)
    assert "exceeds the preferred 1.10x quality threshold" in result.reason
    # Hurried audio is never synthesized: only the natural attempt is made.
    assert voice.rates == [None]
    assert result.output_path is None
    assert not (tmp_path / "final.wav").exists()


def test_raising_the_quality_limit_up_to_the_hard_limit_allows_faster_rates(tmp_path):
    voice = FakeVoice(13.64)
    result = run(voice, 12.0, tmp_path, limits=RateLimits(1.15, 1.15))
    assert result.status is Status.ACCEPTED
    assert result.final_rate == pytest.approx(1.14)


def test_failure_to_converge_reports_not_converged_without_output(tmp_path):
    voice = FakeVoice(10.8, honours_rate=False)
    result = run(voice, 10.0, tmp_path, limits=RateLimits(1.5, 1.5), max_attempts=4)
    assert result.status is Status.NOT_CONVERGED
    assert len(result.attempts) == 4
    assert result.output_path is None
    assert not (tmp_path / "final.wav").exists()


def test_max_attempts_is_respected(tmp_path):
    voice = FakeVoice(10.8)
    result = run(voice, 10.0, tmp_path, max_attempts=1)
    assert voice.rates == [None]
    assert result.status is Status.NOT_CONVERGED


def test_synthesis_failure_returns_status_and_keeps_previous_output(tmp_path):
    final = tmp_path / "final.wav"
    previous = make_wav(final, 1.0)

    def failing(text, path, rate):
        raise SynthesisError("speakerProfileId is invalid. No fallback voice was used.")

    result = run(failing, 4.0, tmp_path)
    assert result.status is Status.SYNTHESIS_FAILED
    assert "No fallback voice was used" in result.reason
    assert final.read_bytes() == previous


def test_failed_run_never_overwrites_previous_accepted_output(tmp_path):
    final = tmp_path / "final.wav"
    previous = make_wav(final, 4.0)
    result = run(FakeVoice(13.64), 12.0, tmp_path)
    assert result.status is Status.REWRITE_REQUIRED
    assert final.read_bytes() == previous


def test_intermediate_files_are_cleaned_up_unless_debug(tmp_path):
    run(FakeVoice(10.8), 10.0, tmp_path)
    assert sorted(p.name for p in tmp_path.iterdir()) == ["final.wav"]

    debug_dir = tmp_path / "attempts"
    run(FakeVoice(10.8), 10.0, tmp_path, debug_dir=debug_dir)
    assert len(list(debug_dir.glob("attempt_*.wav"))) == 2


# --- Personal Voice invariants ---------------------------------------------------------------


@pytest.mark.parametrize("model", ["en-US-AvaNeural", "en-US-Ava:DragonHDLatestNeural", "en-US-JennyNeural"])
def test_standard_voice_models_are_rejected(model):
    with pytest.raises(ConfigError):
        load_config({**VALID_ENV, "PERSONAL_VOICE_BASE_MODEL": model})


@pytest.mark.parametrize("model", ["DragonLatestNeural", "PhoenixV2Neural", "MAI-Voice-2"])
def test_personal_voice_models_are_allowed(model):
    assert load_config({**VALID_ENV, "PERSONAL_VOICE_BASE_MODEL": model}).base_model == model


def test_rate_ssml_keeps_prosody_inside_the_personal_voice_embedding():
    ssml = build_personal_voice_ssml("Hi", PROFILE_ID, "DragonLatestNeural", rate=1.08)
    embed = ssml.index(f'speakerProfileId="{PROFILE_ID}"')
    prosody = ssml.index('<prosody rate="1.08">Hi</prosody>')
    assert embed < prosody < ssml.index("</mstts:ttsembedding>")
    with pytest.raises(ValueError):
        build_personal_voice_ssml("Hi", PROFILE_ID, "DragonLatestNeural", rate=2.5)


def test_style_ssml_wraps_prosody_in_express_as_inside_the_embedding():
    ssml = build_personal_voice_ssml("Hi", PROFILE_ID, "MAI-Voice-2.1", rate=1.05, style="happiness", style_degree=0.8)
    expected = '<mstts:express-as style="happiness" styledegree="0.8"><prosody rate="1.05">Hi</prosody></mstts:express-as>'
    assert expected in ssml
    assert ssml.index("speakerProfileId") < ssml.index(expected) < ssml.index("</mstts:ttsembedding>")
    assert "express-as" not in build_personal_voice_ssml("Hi", PROFILE_ID, "MAI-Voice-2.1")


@pytest.mark.parametrize(("style", "degree"), [(None, 0.8), ("happiness", 2.5), ("happy joy", None)])
def test_invalid_style_settings_are_rejected(style, degree):
    with pytest.raises(ConfigError):
        load_config(VALID_ENV, style=style, style_degree=degree)


def test_invalid_speaker_profile_fails_matching_without_fallback(tmp_path):
    canceled = SimpleNamespace(
        reason=speechsdk.ResultReason.Canceled,
        audio_data=b"",
        cancellation_details=SimpleNamespace(
            reason="Error", error_code="BadRequest", error_details="speakerProfileId is invalid."
        ),
    )
    fake = FakeSynthesizer(canceled)

    def synth(text, path, rate):
        return synthesize_to_wav(text, path, CONFIG, synthesizer=fake, rate=rate)

    result = run(synth, 4.0, tmp_path)
    assert result.status is Status.SYNTHESIS_FAILED
    assert "speakerProfileId is invalid" in result.reason
    assert "No fallback voice was used" in result.reason
    assert len(result.attempts) == 0
    assert not (tmp_path / "final.wav").exists()


def test_every_attempt_uses_the_personal_voice_profile(tmp_path):
    seen = []
    natural = make_wav(tmp_path / "n.wav", 10.8)
    faster = make_wav(tmp_path / "f.wav", 10.0)

    class Recorder:
        def speak_ssml_async(self, ssml):
            seen.append(ssml)
            audio = natural if len(seen) == 1 else faster
            done = SimpleNamespace(reason=speechsdk.ResultReason.SynthesizingAudioCompleted, audio_data=audio)
            return SimpleNamespace(get=lambda: done)

    rec = Recorder()

    def synth(text, path, rate):
        return synthesize_to_wav(text, path, CONFIG, synthesizer=rec, rate=rate)

    result = match_duration("Hello there.", 10.0, tmp_path / "out" / "final.wav", synth)
    assert result.status is Status.ACCEPTED
    assert len(seen) == 2
    for ssml in seen:
        assert f'<voice name="{CONFIG.base_model}">' in ssml
        assert f'speakerProfileId="{PROFILE_ID}"' in ssml
    assert "<prosody" not in seen[0]
    assert '<prosody rate="1.08">' in seen[1]


# --- CLI -------------------------------------------------------------------------------------


@pytest.fixture
def env(monkeypatch):
    for k, v in VALID_ENV.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setattr(cli, "load_dotenv_file", lambda path: None)


def test_cli_accepts_short_narration_with_trailing_silence(env, monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(cli, "_make_synthesize", lambda config: FakeVoice(3.49))
    out = tmp_path / "m.wav"
    assert cli.main(["--target-duration", "4", "--out", str(out)]) == cli.EXIT_OK
    stdout = capsys.readouterr().out
    assert "Available window: 4.00s  Overrun tolerance: +0.25s  Max rate: 1.10x" in stdout
    assert "Attempt 1  Rate: 1.00x  WAV: 3.49s  Speech: 3.49s  Result: speech fits (0.51s spare)" in stdout
    assert "Status:             ACCEPTED" in stdout
    assert "Natural duration: 3.49s" in stdout
    assert "Final rate:       1.00x" in stdout
    assert "Unused window:    0.51s" in stdout
    assert "Reason:           Natural narration fits within available window." in stdout
    assert "Attempts:         1" in stdout
    assert out.exists()


def test_cli_rewrite_required_reports_required_rate(env, monkeypatch, tmp_path, capsys):
    monkeypatch.setattr(cli, "_make_synthesize", lambda config: FakeVoice(13.64))
    assert cli.main(["--target-duration", "12", "--out", str(tmp_path / "m.wav")]) == cli.EXIT_REWRITE_REQUIRED
    stdout = capsys.readouterr().out
    assert "Status:             REWRITE_REQUIRED" in stdout
    assert "Natural duration: 13.64s" in stdout
    assert "Required rate:    approximately 1.14x" in stdout
    assert "exceeds the preferred 1.10x quality threshold" in stdout


def test_cli_synthesis_failure_in_matching_mode(env, monkeypatch, tmp_path, capsys):
    def failing(text, path, rate):
        raise SynthesisError("boom. No fallback voice was used.")

    monkeypatch.setattr(cli, "_make_synthesize", lambda config: failing)
    assert cli.main(["--target-duration", "4", "--out", str(tmp_path / "m.wav")]) == cli.EXIT_FAILED
    assert "SYNTHESIS FAILED" in capsys.readouterr().err


def test_cli_rejects_standard_voice_in_matching_mode(env, monkeypatch, capsys):
    monkeypatch.setenv("PERSONAL_VOICE_BASE_MODEL", "en-US-AvaNeural")
    monkeypatch.setattr(cli, "_make_synthesize", lambda config: pytest.fail("must not synthesize"))
    assert cli.main(["--target-duration", "4"]) == cli.EXIT_CONFIG
    assert "CONFIG ERROR" in capsys.readouterr().err


@pytest.mark.parametrize(
    "argv",
    [
        ["--target", "4", "--target-duration", "4"],
        ["--target-duration", "0"],
        ["--target-duration", "4", "--max-attempts", "0"],
        ["--target-duration", "4", "--max-rate", "0.9"],
        ["--target-duration", "4", "--max-rate", "1.2"],
        ["--target-duration", "4", "--max-rate", "1.2", "--hard-max-rate", "3"],
    ],
)
def test_cli_rejects_invalid_arguments(env, argv):
    assert cli.main(argv) == cli.EXIT_CONFIG


# --- speech duration vs. WAV padding ------------------------------------------------------------


class PaddedVoice:
    """Writes ``lead`` s of silence, speech lasting ``speech / rate`` s, then fixed service padding."""

    def __init__(self, speech, lead=0.05, padding=0.9):
        self.speech, self.lead, self.padding = speech, lead, padding
        self.rates = []

    def __call__(self, text, path, rate):
        self.rates.append(rate)
        make_speech_wav(Path(path), self.lead, self.speech / (rate or 1.0), self.padding)
        return Path(path)


def test_speech_that_fits_is_accepted_at_natural_rate_even_if_wav_padding_exceeds_the_window(tmp_path):
    # "Let's see it in action." case: ~1.3 s of speech in a 1.820 s WAV, 1.5 s window.
    voice = PaddedVoice(speech=1.25, lead=0.05, padding=0.52)
    result = run(voice, 1.5, tmp_path)
    assert result.status is Status.ACCEPTED
    assert voice.rates == [None] and result.final_rate == 1.0
    assert result.final_duration == pytest.approx(1.82, abs=1e-3)  # WAV is not cropped
    assert result.speech_duration == pytest.approx(1.25, abs=0.01)
    assert result.leading_silence == pytest.approx(0.05, abs=0.01)
    assert result.trailing_silence == pytest.approx(0.52, abs=0.01)
    assert result.final_attempt.spare_seconds == pytest.approx(0.2, abs=0.01)  # window left after speech
    assert result.unused_window == 0.0  # the WAV (with padding) covers the whole window
    assert result.padding_beyond_window == pytest.approx(0.32, abs=0.01)
    assert result.overrun == 0.0
    assert "trailing silence beyond the window" in result.reason
    assert (tmp_path / "final.wav").exists()


def test_spoken_overrun_is_sped_up_using_speech_end_not_wav_duration(tmp_path):
    # Speech ends at 4.35 s in a 4.0 s window (past the 0.25 s tolerance); the WAV is 5.25 s.
    voice = PaddedVoice(speech=4.3, lead=0.05, padding=0.9)
    result = run(voice, 4.0, tmp_path)
    assert result.status is Status.ACCEPTED
    assert voice.rates[0] is None and len(voice.rates) == 2
    # Rate is planned on speech end (4.35 / 4.0), not WAV duration (5.25 / 4.0 = 1.31x -> rewrite).
    assert voice.rates[1] == pytest.approx(1.09, abs=0.01)
    assert result.attempts[0].speech_overrun == pytest.approx(0.35, abs=0.01)
    assert result.speech_duration <= 4.0


def test_real_spoken_overrun_beyond_quality_rate_requires_rewrite(tmp_path):
    voice = PaddedVoice(speech=4.8, lead=0.05, padding=0.0)
    result = run(voice, 4.0, tmp_path)
    assert result.status is Status.REWRITE_REQUIRED
    assert result.overrun == pytest.approx(0.85, abs=0.01)
    assert voice.rates == [None] and not (tmp_path / "final.wav").exists()
