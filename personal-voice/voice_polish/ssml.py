"""SSML construction for Personal Voice synthesis."""

from __future__ import annotations

from xml.sax.saxutils import escape, quoteattr


MIN_SSML_RATE = 0.5
MAX_SSML_RATE = 2.0


def build_personal_voice_ssml(
    text: str,
    speaker_profile_id: str,
    base_model: str,
    lang: str = "en-US",
    rate: float | None = None,
    style: str | None = None,
    style_degree: float | None = None,
) -> str:
    """Return SSML that speaks ``text`` with the given Personal Voice speaker profile.

    ``rate`` is an SSML prosody rate multiplier (1.0 = default); None keeps the natural rate.
    ``style``/``style_degree`` (experimental) wrap the text in ``mstts:express-as`` inside the
    ``mstts:ttsembedding``; None keeps neutral synthesis.
    """
    if not text or not text.strip():
        raise ValueError("Text to synthesize must not be empty.")
    body = escape(text.strip())
    if rate is not None:
        if not MIN_SSML_RATE <= rate <= MAX_SSML_RATE:
            raise ValueError(f"Speaking rate must be between {MIN_SSML_RATE} and {MAX_SSML_RATE}, got {rate}.")
        body = f"<prosody rate={quoteattr(f'{rate:.2f}')}>{body}</prosody>"
    if style:
        degree = "" if style_degree is None else f" styledegree={quoteattr(f'{style_degree:g}')}"
        body = f"<mstts:express-as style={quoteattr(style)}{degree}>{body}</mstts:express-as>"
    elif style_degree is not None:
        raise ValueError("A style degree needs a style.")
    return (
        "<speak version='1.0' xmlns='http://www.w3.org/2001/10/synthesis' "
        f"xmlns:mstts='http://www.w3.org/2001/mstts' xml:lang={quoteattr(lang)}>"
        f"<voice name={quoteattr(base_model)}>"
        f"<mstts:ttsembedding speakerProfileId={quoteattr(speaker_profile_id)}>"
        f"{body}"
        "</mstts:ttsembedding></voice></speak>"
    )
