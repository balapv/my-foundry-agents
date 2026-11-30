# Experiments

Experiments here use the production configuration and synthesis code, but they aren't part of the Phase 1–4 pipeline. They write only to `output\<experiment>\`, which is gitignored. Generated audio is never committed.

## Personal Voice expressiveness (`expressiveness_eval.py`)

**Question:** does another Personal Voice base model give more natural, expressive narration while keeping the speaker's voice identity?

**Method:** five demo lines (E01–E05: customer empathy, demo transition, recommendation explanation, key takeaway, closing) synthesized with each base model and the same speaker profile:

- `DragonLatestNeural` (the previous production baseline)
- `DragonHDOmniLatestNeural`
- `MAI-Voice-2`

To keep the comparison fair, every take is the model's natural interpretation of exactly the same text. There's no duration matching, rate change, prosody, style cue, pause, normalization or text change. The script checks that, and that no production artifact under `output\` changed.

```powershell
.venv\Scripts\python.exe experiments\expressiveness_eval.py
```

This needs Azure access as described in the main README. It overwrites the previous takes in `output\expressiveness-eval\` (`E01_MAI-Voice-2.wav` and so on, plus `comparison.json` and `comparison.md`). Synthesis varies between runs, so a re-run produces different takes from the ones that were evaluated.

### Result (human listening)

All three models worked with this speaker profile (15/15 syntheses). Ranking after listening:

1. **`MAI-Voice-2`** — preferred. Most expressive, and the strongest likeness to the speaker.
2. **`DragonLatestNeural`** — second. Reasonably expressive and similar.
3. **`DragonHDOmniLatestNeural`** — third. Least natural, in both expressiveness and voice likeness.

This ranking applies only to this Personal Voice and this demo-narration use case. It isn't a general statement about the quality of these models.

**Decision:** `MAI-Voice-2` became the default base model for new narration. Existing accepted artifacts keep the model that produced them; for example, `manifests\contoso-air.json` pins `DragonLatestNeural`.

### Finding: service padding on short clips

The two shortest lines came back as exactly 1.820 s WAVs from every model, although the speech was much shorter:

| Line | WAV | Speech (approx.) |
|---|---|---|
| E02 "Let's see it in action." | 1.820 s | 1.2–1.35 s |
| E05 "Thanks for watching." | 1.820 s | 0.83–0.87 s |

Leading silence was about 0.11–0.15 s for the Dragon models and about 0–0.02 s for `MAI-Voice-2`. This is why the tool now reports `speech_duration` and leading and trailing silence separately from `audio_duration`, and uses the speech end for fit decisions (see "Speech duration vs. WAV duration" in the main README).

## Contoso Claims narration experiments

These listening tests were run with one-off scripts that used the production synthesis code (`create_synthesizer` with Entra auth). Their audio and reports are in `output\experiments\`, which is gitignored. Every take was the model's natural interpretation at 1.00x, with no duration matching, normalization, pitch change or other post-processing, and no production artifact was modified.

### Conversational phrasing (`output\experiments\claims-expressiveness\`)

**Question:** the first Claims narration (`MAI-Voice-2`) sounded mechanical. Does spoken-language phrasing help with the same voice and model?

**Method:** six lines (opening problem, decision burden, demo setup, reasoning payoff, Foundry takeaway, closing) synthesized in their production wording and in a conversational rewrite, for A/B listening.

**Result:** the conversational versions were substantially more natural and expressive. Their features: short sentences, rhetorical beats ("Here's what's powerful."), natural transitions ("So let's see…", "And that's where Foundry comes in."), and concrete language. The wording was adopted for `manifests\contoso-claims.json` and later tightened to fit the timing windows. The rule was to shorten ideas rather than drop the conversational delivery.

### `MAI-Voice-2.1` and expressive style (`output\experiments\claims-mai21-expressiveness\`, `output\experiments\claims-mai21-longform\`)

**Question:** do `MAI-Voice-2.1` and its expressive controls improve presentation energy and naturalness while keeping the likeness to the speaker?

**Capabilities checked first:**
- The resource's custom voice base-model list (`GET {endpoint}/customvoice/basemodels?api-version=2024-02-01-preview`) includes `MAI-Voice-2.1` with the `PersonalVoice` capability.
- [MAI voices](https://learn.microsoft.com/azure/ai-services/speech-service/mai-voices) documents `mstts:express-as` styles only per managed voice. For example, `en-US-Harper` supports agent, audiobook, customer_call_center, educational, narrator, neutral and a set of emotion styles. No style list is documented for Personal Voice.
- [SSML voice and sound](https://learn.microsoft.com/azure/ai-services/speech-service/speech-synthesis-markup-voice) gives `styledegree` a range of 0.01–2, default 1, and says unsupported attributes are ignored.
- `educational` was chosen as the documented style closest to an engaged, confident technical presenter.

**Method:** each text was synthesized with the same speaker profile in four variants:
- **A:** `MAI-Voice-2` neutral;
- **B:** `MAI-Voice-2.1` neutral;
- **C:** `MAI-Voice-2.1` `educational`, `styledegree` 0.6;
- **D:** `MAI-Voice-2.1` `educational`, `styledegree` 1.2.

The texts were three short lines (T01–T03) and two paragraphs (P01 opening, P02 reasoning). The service accepted every variant.

**Result (human listening):**

| Test | Ranking |
|---|---|
| T01 opening line | D > C > A > B |
| T02 reasoning payoff | B > D > C > A |
| T03 Foundry takeaway | B > C > A > D |
| P01 opening paragraph | B > D > C > A |
| P02 reasoning paragraph | B > D > C > A |

All variants kept good likeness to the speaker.

**Decision:** Claims production uses `MAI-Voice-2.1` with neutral synthesis, and no `express-as` or `styledegree`. Neutral won both long-form tests and two of the three short-form ones. Expressive styling helped only the opening line, and its behavior with Personal Voice isn't documented well enough to rely on. This preference applies to this Personal Voice and this demo narration only. The default base model for new narration is still `MAI-Voice-2`. This produced the approved neutral v3, which the upbeat test below later superseded.

### Claims upbeat (`happiness`) test

**Question:** does a restrained amount of upbeat energy make the approved neutral `MAI-Voice-2.1` narration sound more like a presenter who is genuinely excited to show the product, without sounding like an advert?

**Method:** three Claims passages in their production wording were synthesized with the same speaker profile. U01 was the opening, U02 the reasoning payoff, and U03 the closing. Each had three variants:
- **A:** `MAI-Voice-2.1` neutral;
- **B:** `MAI-Voice-2.1` `happiness`, `styledegree` 0.4;
- **C:** `MAI-Voice-2.1` `happiness`, `styledegree` 0.8.

Every variant was synthesized at 1.00x, with no duration matching and no post-processing.

**Result (human listening):** U01 C > B > A, U02 C > B > A, U03 C > A > B.

**Decision:** a full `happiness` 0.8 narration (v4) was generated. Two lines were shortened to fit their windows. In a full-length comparison, v4 was clearly preferred over v3, and it became the approved Claims production. The style's behavior with Personal Voice remains undocumented. It is validated by listening for this voice and use case only. See [`../productions/contoso-claims.md`](../productions/contoso-claims.md).
