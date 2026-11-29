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
