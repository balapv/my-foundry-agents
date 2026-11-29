"""Externalized configuration loaded from environment variables (optionally via .env)."""

from __future__ import annotations

import os
import re
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path

ENV_ENDPOINT = "AZURE_SPEECH_ENDPOINT"
ENV_REGION = "AZURE_SPEECH_REGION"
ENV_SPEAKER_PROFILE_ID = "PERSONAL_VOICE_SPEAKER_PROFILE_ID"
ENV_BASE_MODEL = "PERSONAL_VOICE_BASE_MODEL"

# Default for new narration. Chosen by listening tests for this Personal Voice and demo-narration use
# case (experiments/README.md); DragonLatestNeural was the Phase 1-4 default. A manifest can pin a
# model with voice.base_model, which keeps existing accepted artifacts tied to the model that made them.
DEFAULT_BASE_MODEL = "MAI-Voice-2"

# Personal Voice only works with base model voices (DragonLatestNeural, PhoenixLatestNeural,
# PhoenixV2Neural, DragonHDOmniLatestNeural, MAI-Voice-2, ...). A standard voice such as
# en-US-AvaNeural is accepted by the service but ignores the speaker profile, so it is rejected
# here to prevent silently synthesizing with a non-personal voice.
BASE_MODEL_PREFIXES = ("Dragon", "Phoenix", "MAI-Voice")

MODEL_SOURCE_MANIFEST = "manifest voice.base_model"
MODEL_SOURCE_ENV = ENV_BASE_MODEL
MODEL_SOURCE_DEFAULT = "default"

_GUID = re.compile(r"^[0-9a-fA-F]{8}-(?:[0-9a-fA-F]{4}-){3}[0-9a-fA-F]{12}$")


class ConfigError(Exception):
    """Raised when required configuration is missing or invalid."""


@dataclass(frozen=True)
class VoiceConfig:
    endpoint: str
    region: str
    speaker_profile_id: str
    base_model: str = DEFAULT_BASE_MODEL


def load_dotenv_file(path: Path) -> None:
    """Load a .env file into the process environment without overriding existing variables."""
    if path.is_file():
        from dotenv import load_dotenv

        load_dotenv(path, override=False)


def is_personal_voice_base_model(name: str) -> bool:
    return isinstance(name, str) and name.startswith(BASE_MODEL_PREFIXES)


def resolve_base_model(
    manifest_model: str | None = None, environ: Mapping[str, str] | None = None
) -> tuple[str, str]:
    """``(model, source)``: the manifest's pin, else ``PERSONAL_VOICE_BASE_MODEL``, else the default."""
    env = os.environ if environ is None else environ
    if manifest_model:
        return manifest_model, MODEL_SOURCE_MANIFEST
    from_env = (env.get(ENV_BASE_MODEL) or "").strip()
    if from_env:
        return from_env, MODEL_SOURCE_ENV
    return DEFAULT_BASE_MODEL, MODEL_SOURCE_DEFAULT


def load_config(environ: Mapping[str, str] | None = None, *, base_model: str | None = None) -> VoiceConfig:
    """Load configuration; ``base_model`` (e.g. a manifest pin) overrides the environment and default."""
    env = os.environ if environ is None else environ

    def get(name: str) -> str:
        return (env.get(name) or "").strip()

    missing = [n for n in (ENV_ENDPOINT, ENV_REGION, ENV_SPEAKER_PROFILE_ID) if not get(n)]
    if missing:
        raise ConfigError(
            "Missing required configuration: "
            + ", ".join(missing)
            + ". Copy .env.example to .env and fill it in, or set the environment variables."
        )

    endpoint = get(ENV_ENDPOINT)
    if not endpoint.lower().startswith("https://"):
        raise ConfigError(
            f"{ENV_ENDPOINT} must be the resource's https custom-domain endpoint "
            "(e.g. https://<name>.cognitiveservices.azure.com/); Entra auth requires it."
        )

    profile_id = get(ENV_SPEAKER_PROFILE_ID)
    if not _GUID.match(profile_id):
        raise ConfigError(f"{ENV_SPEAKER_PROFILE_ID} must be a GUID (the value is not shown).")

    base_model, source = resolve_base_model(base_model, env)
    if not is_personal_voice_base_model(base_model):
        raise ConfigError(
            f"{source}={base_model!r} is not a Personal Voice base model. "
            f"Use a base model such as {DEFAULT_BASE_MODEL} or DragonLatestNeural; "
            "standard neural voices would not use your Personal Voice."
        )

    return VoiceConfig(
        endpoint=endpoint,
        region=get(ENV_REGION),
        speaker_profile_id=profile_id,
        base_model=base_model,
    )
