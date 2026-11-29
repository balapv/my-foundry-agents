import wave
from pathlib import Path
from types import SimpleNamespace

import azure.cognitiveservices.speech as speechsdk
import numpy as np
import pytest

from voice_polish import cli
from voice_polish.audio import AudioError, analyze_samples, analyze_speech, wav_duration_seconds
from voice_polish.config import (
    DEFAULT_BASE_MODEL,
    MODEL_SOURCE_DEFAULT,
    MODEL_SOURCE_ENV,
    MODEL_SOURCE_MANIFEST,
    ConfigError,
    VoiceConfig,
    load_config,
    resolve_base_model,
)
from voice_polish.ssml import build_personal_voice_ssml
from voice_polish.synthesis import SynthesisError, synthesize_to_wav
from voice_polish.timing import compare_duration

# Fictional values only; no real Speech resource or Personal Voice profile.
PROFILE_ID = "00000000-0000-0000-0000-000000000000"
VALID_ENV = {
    "AZURE_SPEECH_ENDPOINT": "https://example-speech-resource.cognitiveservices.azure.com/",
    "AZURE_SPEECH_REGION": "eastus",
    "PERSONAL_VOICE_SPEAKER_PROFILE_ID": PROFILE_ID,
}
CONFIG = VoiceConfig(VALID_ENV["AZURE_SPEECH_ENDPOINT"], VALID_ENV["AZURE_SPEECH_REGION"], PROFILE_ID)


def make_wav(path: Path, seconds: float, rate: int = 24000) -> bytes:
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(b"\x00\x00" * int(seconds * rate))
    return path.read_bytes()


def make_speech_wav(
    path: Path,
    lead: float,
    speech: float,
    trail: float,
    *,
    amplitude: float = 0.3,
    rate: int = 24000,
    freq: float = 220.0,
) -> Path:
    """16-bit WAV: ``lead`` s of digital silence, ``speech`` s of tone (stand-in for speech), ``trail`` s of silence."""
    n_lead, n_speech, n_trail = (round(s * rate) for s in (lead, speech, trail))
    tone = amplitude * np.sin(2 * np.pi * freq * np.arange(n_speech) / rate)
    write_pcm16(path, np.concatenate([np.zeros(n_lead), tone, np.zeros(n_trail)]), rate)
    return path


def write_pcm16(path: Path, samples, rate: int = 24000) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(np.clip(np.round(np.asarray(samples) * 32767), -32768, 32767).astype("<i2").tobytes())


class FakeSynthesizer:
    def __init__(self, result):
        self.result = result
        self.ssml = None

    def speak_ssml_async(self, ssml):
        self.ssml = ssml
        return SimpleNamespace(get=lambda: self.result)


# --- configuration ---------------------------------------------------------------------------


def test_config_loads_with_default_base_model():
    cfg = load_config(VALID_ENV)
    assert cfg.speaker_profile_id == PROFILE_ID
    assert cfg.base_model == "MAI-Voice-2"


def test_config_reports_all_missing_variables():
    with pytest.raises(ConfigError) as exc:
        load_config({})
    for name in ("AZURE_SPEECH_ENDPOINT", "AZURE_SPEECH_REGION", "PERSONAL_VOICE_SPEAKER_PROFILE_ID"):
        assert name in str(exc.value)


@pytest.mark.parametrize(
    "override",
    [
        {"PERSONAL_VOICE_BASE_MODEL": "en-US-AvaNeural"},  # standard voice would ignore the profile
        {"PERSONAL_VOICE_SPEAKER_PROFILE_ID": "not-a-guid"},
        {"AZURE_SPEECH_ENDPOINT": "eastus.api.cognitive.microsoft.com"},
    ],
)
def test_config_rejects_invalid_values(override):
    with pytest.raises(ConfigError):
        load_config({**VALID_ENV, **override})


# --- SSML ------------------------------------------------------------------------------------


def test_ssml_uses_personal_voice_profile_and_escapes_text():
    ssml = build_personal_voice_ssml("Q&A <now>", PROFILE_ID, "DragonLatestNeural")
    assert "<voice name=\"DragonLatestNeural\">" in ssml
    assert f"<mstts:ttsembedding speakerProfileId=\"{PROFILE_ID}\">" in ssml
    assert "Q&amp;A &lt;now&gt;" in ssml


def test_ssml_rejects_empty_text():
    with pytest.raises(ValueError):
        build_personal_voice_ssml("   ", PROFILE_ID, "DragonLatestNeural")


# --- WAV duration ----------------------------------------------------------------------------


def test_wav_duration_is_measured_from_frames(tmp_path):
    path = tmp_path / "a.wav"
    make_wav(path, 3.5)
    assert wav_duration_seconds(path) == pytest.approx(3.5)


def test_wav_duration_errors_on_missing_or_invalid_file(tmp_path):
    with pytest.raises(AudioError):
        wav_duration_seconds(tmp_path / "missing.wav")
    bad = tmp_path / "bad.wav"
    bad.write_bytes(b"not a wav")
    with pytest.raises(AudioError):
        wav_duration_seconds(bad)


# --- timing comparison -----------------------------------------------------------------------


@pytest.mark.parametrize(
    ("actual", "verdict"),
    [(4.2, "ON TARGET"), (3.7, "ON TARGET"), (4.5, "TOO LONG"), (3.166, "TOO SHORT")],
)
def test_timing_verdict(actual, verdict):
    assert compare_duration(actual, 4.0, 0.3).verdict == verdict


def test_timing_delta():
    result = compare_duration(3.0, 4.0)
    assert result.delta_seconds == pytest.approx(-1.0)
    assert result.delta_percent == pytest.approx(-25.0)


def test_timing_rejects_non_positive_target():
    with pytest.raises(ValueError):
        compare_duration(3.0, 0)


# --- synthesis -------------------------------------------------------------------------------


def test_synthesis_writes_wav_from_personal_voice_ssml(tmp_path):
    audio = make_wav(tmp_path / "src.wav", 1.0)
    fake = FakeSynthesizer(
        SimpleNamespace(reason=speechsdk.ResultReason.SynthesizingAudioCompleted, audio_data=audio)
    )
    out = synthesize_to_wav("Hello", tmp_path / "out" / "x.wav", CONFIG, synthesizer=fake)
    assert out.read_bytes() == audio
    assert PROFILE_ID in fake.ssml


def test_synthesis_failure_raises_without_fallback_or_output(tmp_path):
    canceled = SimpleNamespace(
        reason=speechsdk.ResultReason.Canceled,
        audio_data=b"",
        cancellation_details=SimpleNamespace(
            reason="Error", error_code="BadRequest", error_details="speakerProfileId is invalid."
        ),
    )
    fake = FakeSynthesizer(canceled)
    out = tmp_path / "x.wav"
    with pytest.raises(SynthesisError) as exc:
        synthesize_to_wav("Hello", out, CONFIG, synthesizer=fake)
    assert "speakerProfileId is invalid" in str(exc.value)
    assert "No fallback voice was used" in str(exc.value)
    assert not out.exists()


def test_synthesis_wraps_sdk_exceptions(tmp_path):
    class Boom:
        def speak_ssml_async(self, ssml):
            raise RuntimeError("token unavailable")

    with pytest.raises(SynthesisError, match="token unavailable"):
        synthesize_to_wav("Hello", tmp_path / "x.wav", CONFIG, synthesizer=Boom())


# --- CLI -------------------------------------------------------------------------------------


def test_cli_reports_timing(monkeypatch, tmp_path, capsys):
    for k, v in VALID_ENV.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setattr(cli, "load_dotenv_file", lambda path: None)

    def fake_synth(text, out, config):
        make_wav(Path(out), 3.0)
        return Path(out)

    monkeypatch.setattr(cli, "synthesize_to_wav", fake_synth)
    assert cli.main(["--out", str(tmp_path / "b.wav")]) == cli.EXIT_OK
    stdout = capsys.readouterr().out
    assert "Actual:          3.000 s" in stdout
    assert "TOO SHORT" in stdout


def test_cli_config_error_exit_code(monkeypatch, capsys):
    for k in VALID_ENV:
        monkeypatch.delenv(k, raising=False)
    monkeypatch.setattr(cli, "load_dotenv_file", lambda path: None)
    assert cli.main([]) == cli.EXIT_CONFIG
    assert "CONFIG ERROR" in capsys.readouterr().err


def test_cli_synthesis_failure_exit_code(monkeypatch, tmp_path, capsys):
    for k, v in VALID_ENV.items():
        monkeypatch.setenv(k, v)
    monkeypatch.setattr(cli, "load_dotenv_file", lambda path: None)

    def failing(text, out, config):
        raise SynthesisError("boom. No fallback voice was used.")

    monkeypatch.setattr(cli, "synthesize_to_wav", failing)
    assert cli.main(["--out", str(tmp_path / "b.wav")]) == cli.EXIT_FAILED
    assert "SYNTHESIS FAILED" in capsys.readouterr().err


# --- base model resolution ----------------------------------------------------------------------


def test_mai_voice_2_is_the_default_base_model():
    assert DEFAULT_BASE_MODEL == "MAI-Voice-2"
    assert resolve_base_model(None, {}) == ("MAI-Voice-2", MODEL_SOURCE_DEFAULT)
    assert load_config(VALID_ENV).base_model == "MAI-Voice-2"
    assert CONFIG.base_model == "MAI-Voice-2"
    assert '<voice name="MAI-Voice-2">' in build_personal_voice_ssml("Hi.", PROFILE_ID, CONFIG.base_model)


def test_explicit_base_model_overrides_take_precedence():
    env = {**VALID_ENV, "PERSONAL_VOICE_BASE_MODEL": "DragonLatestNeural"}
    assert resolve_base_model(None, env) == ("DragonLatestNeural", MODEL_SOURCE_ENV)
    assert load_config(env).base_model == "DragonLatestNeural"
    # A manifest pin beats both the environment and the default.
    assert resolve_base_model("PhoenixLatestNeural", env) == ("PhoenixLatestNeural", MODEL_SOURCE_MANIFEST)
    assert load_config(env, base_model="PhoenixLatestNeural").base_model == "PhoenixLatestNeural"
    assert load_config(VALID_ENV, base_model="DragonLatestNeural").base_model == "DragonLatestNeural"


def test_explicit_standard_voice_is_rejected_as_a_base_model():
    with pytest.raises(ConfigError, match="not a Personal Voice base model"):
        load_config(VALID_ENV, base_model="en-US-AvaNeural")


# --- speech duration vs. WAV duration -----------------------------------------------------------


def test_speech_duration_and_leading_and_trailing_silence(tmp_path):
    speech = analyze_speech(make_speech_wav(tmp_path / "a.wav", 0.2, 1.0, 0.5))
    assert speech.speech_detected
    assert speech.audio_duration == pytest.approx(1.7)
    assert speech.leading_silence == pytest.approx(0.2, abs=0.01)
    assert speech.speech_duration == pytest.approx(1.0, abs=0.01)
    assert speech.trailing_silence == pytest.approx(0.5, abs=0.01)
    assert speech.speech_end == pytest.approx(1.2, abs=0.01)
    assert speech.leading_silence + speech.speech_duration + speech.trailing_silence == pytest.approx(1.7)


def test_padded_short_clip_reports_speech_separately_from_the_wav(tmp_path):
    # Like "Thanks for watching.": ~0.85 s of speech returned as a 1.820 s WAV.
    speech = analyze_speech(make_speech_wav(tmp_path / "short.wav", 0.02, 0.85, 0.95))
    assert speech.audio_duration == pytest.approx(1.82)
    assert speech.speech_duration == pytest.approx(0.85, abs=0.01)
    assert speech.trailing_silence == pytest.approx(0.95, abs=0.01)
    assert speech.as_dict()["audio_duration"] == pytest.approx(1.82)


def test_quiet_speech_and_pauses_are_not_treated_as_silence(tmp_path):
    rate = 24000
    t = np.arange(round(0.4 * rate)) / rate
    quiet = 10 ** (-50 / 20) * np.sqrt(2) * np.sin(2 * np.pi * 220 * t)  # -50 dBFS RMS: soft speech
    loud = 0.3 * np.sin(2 * np.pi * 220 * t)
    noise = np.random.default_rng(1).normal(0, 2 / 32768, round(0.3 * rate))  # ~-84 dBFS service padding
    samples = np.concatenate([quiet, loud, np.zeros(round(0.3 * rate)), loud, quiet, noise])
    speech = analyze_speech(write_pcm16(tmp_path / "q.wav", samples) or tmp_path / "q.wav")
    assert speech.leading_silence == pytest.approx(0.0, abs=0.01)  # the soft onset is speech
    assert speech.speech_duration == pytest.approx(1.9, abs=0.01)  # the 0.3 s pause is inside the speech
    assert speech.trailing_silence == pytest.approx(0.3, abs=0.01)  # only the near-silent padding


def test_silent_wav_counts_entirely_as_speech_so_fit_checks_stay_strict():
    speech = analyze_samples(np.zeros(24000), 24000)
    assert not speech.speech_detected
    assert speech.speech_duration == pytest.approx(1.0)
    assert speech.leading_silence == speech.trailing_silence == 0.0
