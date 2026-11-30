# Demo Voice Polish

Synthesizes narration with **your Azure Speech Personal Voice** and saves it as a WAV file.

- **Phase 1 — measure:** synthesize once, measure the WAV's actual duration, and compare it with a target.
- **Phase 2 — duration matching:** fit narration into an available speaking window. Narration that fits keeps its natural rate, with the rest of the window left as silence. Longer narration is sped up by at most 1.10×; anything needing more speed is reported as needing a rewrite.
- **Phase 3 — batch:** read a JSON narration manifest, synthesize every narration segment with the Phase 2 policy, and write one WAV per segment plus a JSON and Markdown QC report.
- **Phase 4 — assemble:** build the final video from the original MP4 and the accepted Phase 3 WAVs. The video stream is copied unchanged. The new audio track has the Personal Voice narration at each segment start, the original audio inside preserve segments, and silence everywhere else.
- **Trim (optional, after human review):** remove clearly dead or static time from a reviewed narrated video, cutting video and audio together, from a cut-list manifest. Narration is never moved, stretched or regenerated.

The tool doesn't rewrite scripts, read SRT files, or normalize loudness. Apart from removing whole frames in a reviewed trim, it doesn't edit visuals.

Typical workflow: synthesize (`batch`) → assemble an untrimmed narrated review (`assemble`) → human review → optionally `trim` → human review of the trimmed video → record the approved production in `productions/`.

## How it works

| Step | Implementation |
|---|---|
| Synthesis | Azure Speech SDK for Python (`azure-cognitiveservices-speech`), sending [Personal Voice SSML](https://learn.microsoft.com/azure/ai-services/speech-service/personal-voice-how-to-use): `<voice name="MAI-Voice-2"><mstts:ttsembedding speakerProfileId="…">` |
| Auth | Microsoft Entra ID: `SpeechConfig(token_credential=DefaultAzureCredential(), endpoint=<custom domain>)` ([docs](https://learn.microsoft.com/azure/ai-services/speech-service/how-to-configure-azure-ad-auth?pivots=programming-language-python)). No keys. |
| Output | `Riff24Khz16BitMonoPcm` WAV (24 kHz, 16-bit, mono) |
| Duration | WAV duration = frames ÷ sample rate (Python `wave` module). Spoken-content duration and leading/trailing silence come from a local level analysis (see [Speech duration vs. WAV duration](#speech-duration-vs-wav-duration)). |
| Comparison | Actual vs. target, delta in seconds and %, verdict `ON TARGET` / `TOO LONG` / `TOO SHORT` within a tolerance (default ±0.25 s) |

**No silent fallback.** Any synthesis failure (an invalid speaker profile, an auth error, or no audio) exits with an error, and no WAV file is written. The service accepts a standard voice such as `en-US-AvaNeural` with a speaker profile and returns audio that doesn't use your Personal Voice. To prevent that, the configuration accepts only Personal Voice base models (`Dragon*`, `Phoenix*`, `MAI-Voice*`).

### Base model

New narration uses **`MAI-Voice-2`** by default. It was preferred in a listening comparison for this Personal Voice and demo narration (see [`experiments/README.md`](experiments/README.md)). The model is resolved in this order:

1. the manifest's `voice.base_model` (batch and assemble);
2. the `PERSONAL_VOICE_BASE_MODEL` environment variable;
3. the default, `MAI-Voice-2`.

The base model is part of every accepted artifact's identity, so a WAV made with one model is never reused for a manifest that resolves to another. Changing the default doesn't regenerate anything by itself. `manifests/contoso-air.json` pins `DragonLatestNeural`, the model its accepted narration and final video were made with.

`manifests/contoso-air-tight.json` pins `MAI-Voice-2`. It is the tighter Contoso Air edit, and its final video was approved; [`productions/contoso-air-tight.md`](productions/contoso-air-tight.md) is its production record with the artifact fingerprints.

`manifests/contoso-claims.json` pins `MAI-Voice-2.1` with the `happiness` style at `styledegree` 0.8 (`voice.style`, `voice.style_degree`), and uses conversational spoken-language narration. Its final v4 video was approved; [`productions/contoso-claims.md`](productions/contoso-claims.md) is its production record. Its accepted artifacts are in `output\contoso-claims-mai21-happiness08\`, so pass `--out-dir output\contoso-claims-mai21-happiness08` to `batch` and `assemble` for this manifest. The earlier neutral v3 stays in `output\contoso-claims-mai21\`.

`manifests/contoso-sales.json` uses the same Claims configuration: `MAI-Voice-2.1`, `happiness` at 0.8, and conversational narration. It has 37 segments and no preserve regions, and its accepted artifacts are in the default `output\contoso-sales\`. The approved final video is a trimmed version of its narrated review, made from the cut list in `manifests/contoso-sales.trim.json` (see [Trim after review](#trim-after-review)). [`productions/contoso-sales.md`](productions/contoso-sales.md) is its production record.
This configuration is preferred only for this Personal Voice and this product-demo narration, based on the listening tests in [`experiments/README.md`](experiments/README.md). The default stays `MAI-Voice-2` with neutral synthesis. Expressive style with Personal Voice was validated by human listening for this workflow, not by documentation (see [Expressive style](#expressive-style-experimental)).

### Expressive style (experimental)

`voice.style` and `voice.style_degree` in a manifest, or `--style` and `--style-degree` on `batch` and `assemble`, wrap the narration in `mstts:express-as` inside the Personal Voice embedding. Microsoft documents MAI-Voice-2.1 styles such as `happiness` for prebuilt voices, and doesn't establish that they're supported with a Personal Voice speaker profile. The service accepts the markup, but a successful synthesis doesn't prove the style was applied, so judge the result by listening.

For the Contoso Claims demo, human listening clearly preferred `happiness` at 0.8 over neutral synthesis. That's experimental validation for this voice and use case, not a general compatibility claim.

- A style is part of every accepted artifact's identity. Neutral and styled WAVs, or WAVs with different style degrees, are never reused for each other.
- A manifest's style pin applies to both `batch` and `assemble`. CLI flags that conflict with the pin are rejected. Matching flags are allowed.
- Keep each style configuration in its own `--out-dir`.

### Speech duration vs. WAV duration

Azure can pad short clips with silence. For example, "Let's see it in action." came back as a 1.820 s WAV with about 1.2–1.35 s of speech. So each WAV is analyzed locally, without speech-to-text:

| Field | Meaning |
|---|---|
| `audio_duration` | The full WAV (frames ÷ sample rate). |
| `speech_duration` | From the first to the last frame of spoken content. |
| `leading_silence` | WAV start to speech start. |
| `trailing_silence` | Speech end to WAV end (service-added padding). |

Method: the 16-bit PCM WAV is split into consecutive 10 ms frames (channels averaged), and each frame's RMS level is computed in dBFS. Speech spans the first through the last frame above **-65 dBFS**. Silence is only trimmed from the two ends, so pauses between words always count as speech. The threshold is conservative. Azure's padding measured as digital zero or about -83 dBFS, while the quietest speech onsets measured about -63 dBFS and ordinary speech is far louder. Quiet speech is therefore not classified as silence. If no frame passes the threshold, the whole WAV is treated as speech, so fit checks never get more lenient.

How this is used:

- **Fit decisions** use where the speech ends (`leading_silence + speech_duration`), not the WAV length. Natural speech that fits stays at 1.0×, speech is never slowed, speed-up is capped at 1.10×, and beyond that the result is `REWRITE_REQUIRED`.
- **WAVs are never cropped.** Trailing padding past the window is reported separately, as `padding_beyond_window`, and is not a speech overrun.
- **Assembly** still places the whole WAV and guarantees no overlap. Padding may run past the window into free silence. Where it would reach the next segment (or the end of the video), only that silent padding is left off the timeline. If spoken content would be cut, assembly fails.

## Setup

Prerequisites: Python 3.10+ and the Azure CLI.

1. **Azure access.** The Speech resource must have a custom-domain endpoint (`https://<your-speech-resource>.cognitiveservices.azure.com/`). Your identity needs a data-plane role on the resource that includes Speech, such as *Cognitive Services Speech User* (or *Cognitive Services User*). Then sign in:

   ```powershell
   az login
   ```

2. **Install the dependencies:**

   ```powershell
   cd personal-voice
   python -m venv .venv
   .venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

   On macOS/Linux, use `.venv/bin/python` instead.

3. **Configure.** Copy the example file, then replace each placeholder with your own value. `.env` is gitignored; keep your real values there and never commit them:

   ```powershell
   Copy-Item .env.example .env
   ```

   | Variable | Required | Value |
   |---|---|---|
   | `AZURE_SPEECH_ENDPOINT` | yes | Your custom-domain endpoint, `https://<your-speech-resource>.cognitiveservices.azure.com/` |
   | `AZURE_SPEECH_REGION` | yes | Your resource's region, `<your-region>` |
   | `PERSONAL_VOICE_SPEAKER_PROFILE_ID` | yes | Your Personal Voice speaker profile ID (a GUID), `<your-speaker-profile-id>` |
   | `PERSONAL_VOICE_BASE_MODEL` | no | Overrides the default `MAI-Voice-2` with another base model, such as `DragonLatestNeural`. A manifest's `voice.base_model` takes precedence. |

   Environment variables that are already set override `.env`. No secrets are needed.

4. **FFmpeg (Phase 4 only).** Install FFmpeg, which includes `ffprobe`:

   ```powershell
   winget install --id Gyan.FFmpeg -e      # Windows
   brew install ffmpeg                     # macOS
   ```

   Open a new terminal so `ffmpeg` is on `PATH`, or set `VOICE_POLISH_FFMPEG` to the `ffmpeg` executable or its folder. If FFmpeg isn't found, `assemble` fails with these instructions; there is no fallback.

## Run

### Assemble the final video (Phase 4)

Requires a READY Phase 3 batch for the same manifest. Assembly never synthesizes; a missing or changed accepted WAV is an error.

```powershell
.venv\Scripts\python.exe -m voice_polish assemble --manifest manifests\contoso-air.json --video "<path>\CustomerServiceVoiceAgent.mp4"
```

| Option | Default |
|---|---|
| `--out-dir` | `output\<project>`: the Phase 3 folder with `audio\`, `synthesis-report.json` and `accepted-artifacts.json`. Reports are written here. |
| `--output` | `<out-dir>\<output_video>` from the manifest, else `<video name>_PersonalVoice.mp4` |
| `--ffmpeg` | `VOICE_POLISH_FFMPEG`, else `PATH` |
| `--audio-bitrate` | `192k` AAC |
| `--debug` | Keep the temporary `.assemble-*` folder with `master.wav` and the intermediate MP4 |

Before touching any output, the command checks that:

- the synthesis report is READY and matches the manifest text, starts, windows and preserve spans;
- every narration segment has its accepted WAV, with an unchanged SHA-256, the accepted Personal Voice configuration and format (including the base model the manifest resolves to), spoken content within its window, and an accepted rate;
- the source video is readable, has an audio stream covering each preserve segment, and is at least as long as the timeline;
- no narration overlaps a preserve segment, and the output isn't the source video.

How the audio is built (48 kHz to match the source, 32-bit float intermediate):

- Each accepted WAV is resampled and placed at its segment `start`, at unity gain, without stretching. The rest of its window is silence. Trailing WAV padding that would reach the next segment is left off the timeline; spoken content never is.
- Inside preserve segments, the original audio is copied sample for sample.
- Everywhere else is digital silence, so no original presenter audio remains.
- A 5 ms raised-sine fade is applied only at a cut edge where the audio isn't already near silence (peak above -60 dBFS), to prevent clicks. No other processing or normalization is applied.

FFmpeg then muxes the original video with `-c:v copy` and the new track as AAC into a temporary file. The result is validated before it replaces the output:

- duration, codec, resolution, pixel format, frame rate and frame count match the source;
- the video packets' MD5 and timestamps are identical, which proves stream copy;
- the decoded audio correlates with each placed clip and with the original inside preserve segments;
- silence regions are silent;
- the original audio's gain outside preserve regions is about zero.

If anything fails, the status is `FAILED` and an existing output is left untouched. The temporary folder is removed unless you pass `--debug`.

Outputs in `--out-dir`:

- the MP4 (for Contoso Air, `ContosoAirDemo_PersonalVoice.mp4`);
- `assembly-report.json` and `assembly-report.md`: source and output properties, timeline totals, per-segment placement, audio levels, every validation check, warnings and the status.

A `READY` assembly is reported as `TECHNICALLY_READY_FOR_REVIEW`. Technical checks can't judge how it sounds, so listen to it using the manual-review checklist in the report before treating it as final.

Exit codes: `0` READY, `1` FAILED, `2` invalid manifest.

### Trim after review

Trimming is a separate, non-destructive post-assembly step. Run it only after a human has reviewed the untrimmed narrated video, because only a viewer can judge which static stretches hurt pacing and which waits show real agent behavior.

```powershell
.venv\Scripts\python.exe -m voice_polish trim --cut-list manifests\contoso-sales.trim.json
```

| Option | Default |
|---|---|
| `--out-dir` | The output video's folder. `trim-report.json` and `trim-report.md` are written here. |
| `--ffmpeg` | `VOICE_POLISH_FFMPEG`, else `PATH` |
| `--crf`, `--preset` | `16`, `slow` (libx264) |
| `--audio-bitrate` | `192k` AAC |
| `--debug` | Keep the temporary folder |

**Cut list.** A JSON file, tracked in `manifests/`. All its paths are relative to `personal-voice/`; don't put machine-specific absolute paths in it.

| Field | Meaning |
|---|---|
| `project` | The project name |
| `input_video`, `assembly_report` | The reviewed narrated MP4 and its READY assembly report. The assembly report supplies every placed narration clip. |
| `output_video` | A new file. It must differ from the input; the input is never modified. |
| `fps` | The input's constant frame rate |
| `cuts[]` | `id`, `original_range` (the reviewed candidate range), `remove_start` and `remove_end` (the exact frame-aligned interval removed, in input seconds), `reason`. Optional: `retained_pause_intent`, `note`. |
| `protected[]` | `start`, `end`, `reason`: ranges that must never be removed, such as agent-processing waits, responses appearing, or a meaningful transition |
| `expected_input_duration`, `expected_output_duration` | Optional. Checked to within half a frame. |
| `checkpoints[]`, `description`, `status`, `retained_pause_policy`, `validation_policy` | Optional, descriptive |

**Planning.** Each cut is snapped to whole frames. The plan fails before anything is written if a cut:
- overlaps another cut;
- touches any placed narration clip, including its service padding;
- touches a protected range;
- leaves less than 0.5 s of pause between speech;
- removes audio that isn't digitally silent.

**Timestamp shifting.** Each cut removes `n` frames, so everything after it moves earlier by `n ÷ fps` seconds. The shift accumulates across cuts. Each narration clip keeps its offset relative to the video under it: new start = original start − the total length of all cuts before it. The report maps every segment's original start to its new start.

**Why re-encode.** Stream copy can only cut at keyframes, and screen recordings often have keyframes several seconds apart. A copied cut would land at the wrong frame or leave timestamp gaps. So the retained frames are re-encoded once instead:
- H.264 Main, CRF 16, yuv420p, constant frame rate, BT.709, with timestamps regenerated as N ÷ fps;
- audio cut at the same frame boundaries (sample-exact) and re-encoded as AAC.

Validation compares every output frame with its intended input frame (PSNR), so a fidelity loss or a frame-mapping error fails the trim.

**Validation.** The output is written to a temporary file and replaces the target only if every check passes. The checks cover:
- stream layout, frame count, resolution, pixel format and frame rate;
- video and audio duration, and the expected durations;
- contiguous timestamps, with no gaps, duplicates or drift;
- per-frame PSNR of at least 35 dB;
- every narration clip found within 1 ms of its shifted time and intact (correlation of at least 0.9);
- retained gaps still silent;
- the input file byte-identical before and after.

Joins where more than 1% of pixels change are reported as warnings for human review. The report also lists each cut's new join timestamp and the review checkpoints, so you can inspect every transition.

Exit codes: `0` READY (`TECHNICALLY_READY_FOR_REVIEW`), `1` FAILED, `2` invalid cut list.

Example: `manifests/contoso-sales.trim.json` and [`productions/contoso-sales.md`](productions/contoso-sales.md). Five cuts removed 43.6 s of static time. The cut list protects the real agent-processing waits.

### Duration matching (Phase 2)

`--target-duration` is the **maximum speaking window** for the narration. The tool does not try to fill the window exactly:

- Narration whose speech fits at the natural rate is accepted at **1.0×**. The rest of the window is reported as unused window. Speech is never slowed down to fill the window.
- Narration whose speech overruns the window is sped up conservatively, by at most **1.10×** by default.
- If fitting the window would need more than 1.10×, the result is `REWRITE_REQUIRED`. The tool does not produce hurried narration.

This policy comes from listening tests. 0.87× sounded unnaturally slow, 1.09× sounded clear and natural, and 1.14× was usable but noticeably hurried.

```powershell
.venv\Scripts\python.exe -m voice_polish --text "This is a native voice agent in Microsoft Foundry." --target-duration 4
```

```
Personal Voice duration matching
  ...
  Available window: 4.00s  Overrun tolerance: +0.25s  Max rate: 1.10x (hard limit 1.15x)  Max attempts: 6
  Attempt 1  Rate: 1.00x  WAV: 3.49s  Speech: 3.33s  Result: speech fits (0.55s spare)
Status:             ACCEPTED
  Natural duration: 3.49s
  Available window: 4.00s
  Audio duration:   3.49s (full WAV)
  Speech duration:  3.33s
  Leading silence:  0.12s
  Trailing silence: 0.04s (inside the WAV, after the speech)
  Final rate:       1.00x
  Unused window:    0.51s
  Reason:           Natural narration fits within available window.
  Attempts:         1
  Output:           ...\personal-voice\output\matched.wav
```

"Spare" is the window time after the speech ends; "Unused window" is the window time after the WAV ends. If only trailing silence runs past the window, the result is still accepted, and it's reported as `Padding beyond window`.

Narration that would need too much speed:

```
  Attempt 1  Rate: 1.00x  WAV: 13.64s  Speech: 13.50s  Result: too long (speech overruns by 1.60s)
Status:             REWRITE_REQUIRED
  Natural duration: 13.64s
  Available window: 12.00s
  Final duration:   13.64s
  Final rate:       1.00x
  Required rate:    approximately 1.14x
  Reason:           Required speaking rate (~1.14x) exceeds the preferred 1.10x quality threshold.
  Attempts:         1
  Output:           none (no accepted audio; existing output left untouched)
```

| Option | Default | Meaning |
|---|---|---|
| `--target-duration` | — | Available window in seconds. Turns on duration matching. |
| `--tolerance` | `max(0.25, 5% of window)` | Allowed **overrun** beyond the window, which absorbs run-to-run synthesis noise. Use `0` to forbid any overrun. |
| `--max-rate` | `1.10` | Automatic quality limit. If fitting the window needs a faster rate, the result is `REWRITE_REQUIRED`. |
| `--hard-max-rate` | `1.15` | Safety ceiling. `--max-rate` can't be raised above it. |
| `--max-attempts` | `6` | Maximum synthesis calls. |
| `--out` | `output\matched.wav` | Final WAV. Written **only** when the result is `ACCEPTED`. |
| `--debug` | off | Keep every attempt WAV in `<out>_attempts\` (for example `attempt_02_rate_1.08.wav`). |

#### Algorithm

Synthesis duration is not deterministic: the same SSML varies by about ±7% between calls. So the tool measures and corrects:

1. Synthesize at the natural rate (no `<prosody>` element) and measure the WAV.
2. If the duration is no longer than window + tolerance, accept it at 1.0×.
3. Otherwise, estimate the natural duration. Each attempt gives one estimate, `measured × rate`, because duration ≈ natural ÷ rate. The tool uses the **mean** of all estimates so far, which damps run-to-run noise instead of chasing the last measurement.
4. Required rate = estimated natural ÷ window, rounded **up** to 0.01 (rounding down would plan a small overrun). If it's above `--max-rate`, stop with `REWRITE_REQUIRED` without synthesizing hurried audio.
5. Otherwise synthesize at `max(1.0, required rate)` (`<prosody rate="1.08">` inside `<mstts:ttsembedding>`), measure, and repeat until accepted or `--max-attempts` is reached.

The rate is never below 1.0× and never above `--max-rate`.

#### Rate limits

Azure Speech accepts prosody rate multipliers from 0.5 to 2.0 ([SSML docs](https://learn.microsoft.com/azure/ai-services/speech-service/speech-synthesis-markup-voice)). Personal Voice supports `rate` but ignores `pitch`, `volume`, and `<mstts:audioduration>`. The default quality limit is 1.10× and the hard ceiling is 1.15×. Speeding up is a little sub-linear: 1.15× shortens the audio by less than 15%.

Natural duration varies by about ±7% between runs. Narration that needs close to 1.10× can therefore be accepted on one run and need a rewrite on the next. For a reliable fit, keep narration comfortably inside its window.

#### Statuses and exit codes

| Status | Exit | Meaning |
|---|---|---|
| `ACCEPTED` | `0` | Fits the window (+ tolerance). The final WAV is written to `--out`. |
| `SYNTHESIS_FAILED` | `1` | Personal Voice synthesis failed (for example an invalid speaker profile or an auth error). No fallback voice is used. |
| — | `2` | The configuration or arguments are invalid. |
| `REWRITE_REQUIRED` | `3` | Fitting the window needs a rate above `--max-rate`. Shorten the text. |
| `NOT_CONVERGED` | `4` | No attempt fit the window before `--max-attempts` ran out. |

If the result isn't `ACCEPTED`, audio is never published, and an existing file at `--out` is left untouched. Attempt files are written to a temporary folder and removed afterwards, unless you pass `--debug`.

### Batch from a narration manifest (Phase 3)

```powershell
.venv\Scripts\python.exe -m voice_polish batch manifests\contoso-air.json
```

The command first validates the whole manifest, so an invalid manifest never triggers a synthesis call. It then processes the narration segments in timeline order, skips preserve segments, and writes:

```
output\<project>\audio\<ID>.wav           # one per ACCEPTED narration segment
output\<project>\accepted-artifacts.json  # provenance of accepted WAVs (see "Reusing accepted audio")
output\<project>\synthesis-report.json    # machine-readable
output\<project>\synthesis-report.md      # human-readable QC report
output\<project>\attempts\<ID>\...        # only with --debug
```

`output\` is gitignored. Do not commit generated audio.

| Option | Default | Meaning |
|---|---|---|
| `manifest` | — | Path to the manifest JSON. |
| `--out-dir` | `output\<project>` | Output folder. |
| `--tolerance` | `0` | Allowed overrun in seconds. The default is 0 because adjacent windows can touch; any allowed overrun is reported. |
| `--max-attempts` | `4` | Synthesis attempts per segment. Kept small so the batch doesn't re-synthesize in the hope of a lucky short take. |
| `--max-rate` | `1.10` | Preferred quality limit for speeding up. |
| `--hard-max-rate` | `1.15` | Absolute ceiling `--max-rate` may not exceed. |
| `--debug` | off | Keep every attempt WAV. |
| `--regenerate` | off | Re-synthesize every segment instead of reusing accepted audio. |
| `--style`, `--style-degree` | the manifest's `voice.style`, otherwise neutral | **EXPERIMENTAL.** Wraps the text in `mstts:express-as` (for example `--style happiness --style-degree 0.8`). The service accepts this with Personal Voice, but support isn't documented, and a successful synthesis doesn't prove the style was applied. The style is part of the artifact fingerprint, so neutral and styled WAVs are never reused for each other. Use a separate `--out-dir`. Without a manifest pin, pass the same options to `assemble`. Options that conflict with a manifest pin are rejected. See [Expressive style](#expressive-style-experimental). |

#### Manifest format

```json
{
  "project": "contoso-air",
  "voice": { "speaker_profile_id_env": "PERSONAL_VOICE_SPEAKER_PROFILE_ID", "base_model": "DragonLatestNeural" },
  "segments": [
    {
      "id": "VO-02B",
      "start": "00:00:25",
      "max_duration": 10,
      "text": "I've grounded it in Contoso Air policies with file search, ...",
      "required_concepts": ["Contoso Air policies", "file search", "APIs"]
    },
    { "id": "PRESERVE-01", "start": "00:00:47", "end": "00:02:16", "preserve_original_audio": true }
  ]
}
```

- **Narration segment:** `id`, `start`, `max_duration` (seconds; the maximum window, not a duration to fill), `text`, optional `required_concepts`, optional `notes`.
- **Preserve segment:** `id`, `start`, `end`, `preserve_original_audio: true`. No audio is synthesized; later phases keep the original audio for that interval.
- The type is inferred from `preserve_original_audio`; an explicit `"type": "narration"` or `"preserve"` is also accepted.
- Timestamps are `HH:MM:SS` or `HH:MM:SS.mmm`.
- `voice.speaker_profile_id_env` (optional) names the environment variable holding the speaker profile ID. The ID itself never goes in the manifest.
- `voice.base_model` (optional) pins the Personal Voice base model, such as `MAI-Voice-2` or `DragonLatestNeural`. Without it, `PERSONAL_VOICE_BASE_MODEL` or the default `MAI-Voice-2` is used (see [Base model](#base-model)).
- `voice.style` and `voice.style_degree` (optional, **experimental**) pin an `mstts:express-as` style, such as `"style": "happiness", "style_degree": 0.8`. `style_degree` needs a `style` and must be a number from 0.01 to 2. Without a pin, synthesis is neutral unless `--style` is passed (see [Expressive style](#expressive-style-experimental)).
Validation reports every problem at once and rejects: unknown or missing fields, unsupported segment types, IDs that aren't safe filenames, duplicate IDs (case-insensitive), malformed timestamps, zero, negative or non-numeric windows, a preserve `end` not after `start`, empty narration text, overlapping narration segments, and narration overlapping a preserve segment. Segments that only touch (one ends exactly where the next starts) are allowed.

#### Segment and overall statuses

| Segment status | Meaning |
|---|---|
| `ACCEPTED` | Fits its window; `audio\<ID>.wav` written. |
| `REWRITE_REQUIRED` | Needs more than `--max-rate`. Includes rewrite diagnostics. |
| `NOT_CONVERGED` | Attempts ran out without a fit. Treated as editorial and also gets rewrite diagnostics. |
| `SYNTHESIS_FAILED` | Azure synthesis or another processing error. |
| `NOT_PROCESSED` | Not attempted because an earlier segment failed. |
| `PRESERVE_ORIGINAL` | Preserve segment; nothing synthesized. |

| Overall status | Exit | Meaning |
|---|---|---|
| `READY` | `0` | Every narration segment is `ACCEPTED`. |
| `FAILED` | `1` | A synthesis or processing error. |
| — | `2` | The manifest, configuration or arguments are invalid. Nothing is synthesized. |
| `REWRITE_REQUIRED` | `3` | At least one segment needs editorial work and nothing failed. |

**Failure behavior.** Editorial results don't stop the batch, so one run lists every segment that needs rewriting. A genuine synthesis or system failure (for example an auth error or an invalid speaker profile) stops the batch, because later calls would fail the same way. The remaining segments are reported as `NOT_PROCESSED`, and both reports are still written. A segment's WAV is only written when it's `ACCEPTED`, so an existing accepted WAV is never replaced by a failed or rejected result; the report flags it as retained.

#### Reusing accepted audio

Synthesis duration varies by about ±7% between identical calls. Re-synthesizing a segment that was accepted close to its window could therefore turn it into `REWRITE_REQUIRED` for no editorial reason. Instead, each accepted WAV is recorded in `accepted-artifacts.json` with its text, voice settings (base model, speaker profile, language, output format), SHA-256, duration and rate. On later runs a segment is reused, with no synthesis call, only if all of these still hold:

- the narration text is identical;
- the voice settings are identical, including the base model (a `DragonLatestNeural` WAV is never reused for a manifest that resolves to `MAI-Voice-2`, and vice versa);
- the WAV exists and its SHA-256 matches;
- its spoken content still ends within the segment's current window plus `--tolerance` (trailing padding may extend past it);
- its rate is still between 1.00× and `--max-rate`.

Otherwise the segment is synthesized as usual and the log says why. If the new result isn't accepted, the earlier WAV and its record are kept. Reused segments are marked `ACCEPTED (reused)` in the reports, with 0 synthesis attempts for that run. If `accepted-artifacts.json` doesn't exist yet, accepted segments are adopted from the previous `synthesis-report.json`, provided the voice matches and each WAV still has the duration that report recorded. Pass `--regenerate` to re-synthesize everything.

**Speaker profile privacy.** The console and the synthesis and assembly reports never show the speaker profile ID; they show `configured (from <env var>)`. `synthesis-report.json` records only `speaker_profile_sha256`, a SHA-256 of the lowercased ID, which adoption and assembly compare. Older reports that contain the raw ID are still accepted. Only the local, gitignored `accepted-artifacts.json` keeps the raw ID, because it is part of the reuse fingerprint.

#### Rewrite diagnostics

For `REWRITE_REQUIRED` and `NOT_CONVERGED` segments the reports include the available window, measured natural duration, estimated required rate, preferred maximum rate, recommended maximum natural duration, the estimated reduction as a range, a word-count guide and the segment's `required_concepts`.

Natural duration varies by about ±7% between runs, so recommendations include headroom rather than the theoretical minimum:

- Upper bound of the target: `window × max_rate × 0.93`; the recommended maximum natural duration is that or the window, whichever is smaller.
- The reduction range runs from cutting to `max(window, upper bound)` (relying on the speed-up) to cutting to the recommended maximum (fitting at 1.0×), rounded up to whole percent. For example, a 13.64 s natural duration in a 12 s window reads "approximately 10-13%".

### Measure only (Phase 1)

Without `--target-duration`, the tool synthesizes once at the natural rate. The baseline acceptance test is the default:

```powershell
.venv\Scripts\python.exe -m voice_polish
```

```
Personal Voice synthesis
  ...
  Output WAV:      ...\personal-voice\output\baseline.wav
Timing
  Target:          4.000 s
  Actual:          3.465 s
  Delta:           -0.535 s (-13.4%)
  Result:          TOO SHORT (tolerance +/-0.250 s)
```

You can also pass custom text and a target:

```powershell
.venv\Scripts\python.exe -m voice_polish --text "Hello from Foundry." --target 2.0 --tolerance 0.2 --out output\hello.wav
```

Exit codes in measure-only mode:

- `0`: synthesized and measured. A timing verdict outside the tolerance doesn't cause a failure.
- `1`: synthesis or measurement failed.
- `2`: the configuration or arguments are invalid.

## Tests

```powershell
# Offline (no Azure calls)
.venv\Scripts\python.exe -m pytest

# Plus the live tests against Azure Speech
$env:VOICE_POLISH_LIVE = "1"; .venv\Scripts\python.exe -m pytest -s
```

The offline tests cover:

- Configuration validation, including rejecting non-base-model voices.
- SSML construction, escaping, and the prosody rate.
- WAV duration measurement.
- The timing comparison.
- Synthesis success and failure without a fallback.
- Base-model resolution: `MAI-Voice-2` as the default, manifest and environment overrides and their precedence, and model identity in accepted artifacts (no reuse across models).
- Speech analysis on synthetic audio: speech duration, leading and trailing silence, quiet speech kept as speech, and padded short clips.
- Duration matching with fake voices: accepting short narration at 1.0× with unused window, speech that fits while WAV padding exceeds the window, a real spoken overrun, never slowing down, conservative speed-up, the 1.10× quality limit and `REWRITE_REQUIRED`, rate planning, nondeterministic durations, failure to converge, max attempts, an invalid speaker profile, and keeping a previous output.
- Manifest parsing and validation, batch processing (all accepted, mixed, failed and stopped, existing-WAV preservation, cleanup), rewrite diagnostics, required concepts in reports, JSON and Markdown reports, overall statuses, and the `batch` command, including an offline run of the full Contoso Air manifest, plus accepted-audio reuse (unchanged reuse, regeneration on text, voice, file, window or rate-limit changes, `--regenerate`, adoption from a previous report, and keeping the old artifact when regeneration is rejected).
- CLI modes and exit codes.
- Video assembly (`tests\test_assembly.py`): timeline calculation, narration placement, padded WAVs (padding into free time, trimmed only at the next segment or the video end, rejection of a real spoken overrun, a READY end-to-end assembly with padded WAVs that leaves the preserve region untouched), base-model mismatch, preserve copying, silence, boundary fades, no presenter leakage, FFmpeg argument lists and error handling, and duration and video-property validation. End-to-end tests build a 6-second synthetic MP4 and fake Phase 3 artifacts. They cover READY and non-READY batches, a missing video, a missing or changed WAV, missing FFmpeg, temporary-file cleanup, existing-output safety, reports, and READY and FAILED statuses. These tests are skipped when FFmpeg isn't available. The tests also check that the manual-review checklist follows the manifest.
- Trimming (`tests\test_trim.py`):
  - cut-list parsing and rejection of invalid cut lists, including missing reasons and ranges, and unaligned, overlapping or out-of-range cuts;
  - planning failures: cuts into narration or protected ranges, and too little retained pause;
  - cumulative timestamp shifting and the narration mapping;
  - expected-duration enforcement and failure reports;
  - an end-to-end trim of a narrated MP4 assembled from fake Phase 3 artifacts. A silent gap is removed, and the test checks the frame count, the shifted narration times, the reports, and that the input is unchanged. A cut into narration or a protected range fails without writing an output.

  The end-to-end trim tests are skipped when FFmpeg isn't available.

The live tests synthesize the baseline sentence and three Contoso Air demo cases (4 s, 10 s, and 12 s windows) with your Personal Voice. The duration-matching outputs and attempt files are kept in `output\live\` so you can listen to them.

## Notes

- The `*Latest*` base models are updated over time, and the Dragon model's output varies between runs. The baseline sentence measured 3.2–4.0 s at the natural rate. Pinning a versioned base model such as `PhoenixV2Neural` stops model updates from changing the timing, but this hasn't been tested for run-to-run consistency.
- Personal Voice ignores `<prosody pitch/volume>` and `<mstts:audioduration>`. Duration matching relies only on `<prosody rate>`.
