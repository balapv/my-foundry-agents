"""Personal Voice text-to-speech synthesis to WAV via the Azure Speech SDK (Entra auth)."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import azure.cognitiveservices.speech as speechsdk

from .config import VoiceConfig
from .ssml import build_personal_voice_ssml

OUTPUT_FORMAT = speechsdk.SpeechSynthesisOutputFormat.Riff24Khz16BitMonoPcm


class SynthesisError(Exception):
    """Raised when Personal Voice synthesis fails. No fallback voice is ever used."""


def create_synthesizer(config: VoiceConfig, credential: Any = None) -> speechsdk.SpeechSynthesizer:
    """Create a synthesizer authenticated with Microsoft Entra ID against the custom-domain endpoint."""
    if credential is None:
        from azure.identity import DefaultAzureCredential

        credential = DefaultAzureCredential()
    speech_config = speechsdk.SpeechConfig(token_credential=credential, endpoint=config.endpoint)
    speech_config.set_speech_synthesis_output_format(OUTPUT_FORMAT)
    # audio_config=None keeps audio in memory; we write the WAV ourselves after checking success.
    return speechsdk.SpeechSynthesizer(speech_config=speech_config, audio_config=None)


def synthesize_to_wav(
    text: str,
    output_path: str | Path,
    config: VoiceConfig,
    synthesizer: Any = None,
    rate: float | None = None,
) -> Path:
    """Synthesize ``text`` with the configured Personal Voice and write a WAV file.

    ``rate`` is an optional SSML prosody rate multiplier (None = natural rate).
    Raises SynthesisError on any failure; the output file is only written on success.
    """
    output_path = Path(output_path)
    try:
        ssml = build_personal_voice_ssml(
            text,
            config.speaker_profile_id,
            config.base_model,
            rate=rate,
            style=config.style,
            style_degree=config.style_degree,
        )
    except ValueError as exc:
        raise SynthesisError(str(exc)) from exc

    try:
        if synthesizer is None:
            synthesizer = create_synthesizer(config)
        result = synthesizer.speak_ssml_async(ssml).get()
    except Exception as exc:
        raise SynthesisError(
            f"Personal Voice synthesis could not run: {exc}. "
            "Check `az login` and that you have the Cognitive Services Speech User role."
        ) from exc

    if result.reason == speechsdk.ResultReason.Canceled:
        details = result.cancellation_details
        raise SynthesisError(
            "Personal Voice synthesis was canceled "
            f"(reason={details.reason}, code={details.error_code}): "
            f"{(details.error_details or '').rstrip('. ')}. "
            "No fallback voice was used."
        )
    if result.reason != speechsdk.ResultReason.SynthesizingAudioCompleted:
        raise SynthesisError(f"Unexpected synthesis result: {result.reason}. No fallback voice was used.")
    audio = result.audio_data
    if not audio:
        raise SynthesisError("Synthesis completed but returned no audio. No fallback voice was used.")

    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_bytes(audio)
    return output_path
