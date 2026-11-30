# Production record: contoso-sales

**Status: APPROVED (final): trimmed v2, MAI-Voice-2.1 with `happiness` at `styledegree` 0.8.** Approved in manual review on 2026-11-29.

- The untrimmed narrated review (v1) reached `READY (TECHNICALLY_READY_FOR_REVIEW)` and passed human voice review.
- Five conservative post-assembly cuts then produced trimmed v2, which also reached `READY (TECHNICALLY_READY_FOR_REVIEW)`.
- Trimmed v2 was approved as the final Contoso Sales demo.

Generated WAVs, MP4s and reports stay in the git-ignored `output/contoso-sales/` folder. This record keeps the fingerprints needed to identify them.

## Production configuration

| Setting | Value |
|---|---|
| Voice | Personal Voice. The speaker profile comes from `PERSONAL_VOICE_SPEAKER_PROFILE_ID` and is never recorded here. |
| Base model | `MAI-Voice-2.1`, pinned by the manifest (`voice.base_model`) |
| Style | `mstts:express-as style="happiness" styledegree="0.8"` inside the Personal Voice embedding, pinned by the manifest (`voice.style`, `voice.style_degree`). No other emotional annotations. |
| Narration wording | Conversational spoken-language phrasing |
| Narration segments | 37, with 0 preserve-original-audio regions (all presenter audio is replaced) |
| Duration matching | Timing windows are maxima. Rate is 1.00x up to a maximum automatic rate of 1.10x. Fit is judged on spoken speech duration; service-added WAV padding is handled separately. Silence is preferred over slowing narration, which is never slowed to fill a window. |
| Audio post-processing | None: no normalization, pitch change or EQ |
| Video post-processing | Five non-destructive post-assembly cuts from `manifests/contoso-sales.trim.json` (see [Trim](#trim)) |
| Output folder | `output/contoso-sales/` |

This configuration was empirically preferred for this Personal Voice and this demo-narration scenario. It was carried over from the approved Contoso Claims v4 ([productions/contoso-claims.md](contoso-claims.md)). This record makes no claim about other voices, users or workloads.

**Expressive style with Personal Voice is experimental.** The service accepts the markup, but Microsoft's documentation doesn't establish that MAI-Voice-2.1 expressive styles are supported with a Personal Voice speaker profile. For this voice and use case, the effect was validated by human listening only.

## Human review and approval

Manual review on 2026-11-29 confirmed:

**Voice and narration**
- The Personal Voice sounds natural and appropriate.
- MAI-Voice-2.1 with `happiness` at `styledegree` 0.8 works well for this demo.
- The narration is clear and synchronized with the visuals.
- No narration section sounds rushed.
- The shortened script is crisp and keeps the important Sales and Foundry story.

**Trimming and pacing**
- The conservative video trims improve pacing.
- The remaining small pauses are acceptable and shouldn't be removed.
- Real agent-processing waits remain visible.
- The five programmatic cuts are not materially distracting.
- The roughly two-second ending hold is appropriate.

No more narration, trimming or audio processing is required.

## Inputs

| Item | Value |
|---|---|
| Manifest | `manifests/contoso-sales.json` |
| Cut list | `manifests/contoso-sales.trim.json` |
| Source video | `Contoso Sales Agent.mp4` (Clipchamp export, never modified) |
| Source video SHA-256 | `320eb615cea337fc6d3dee1f69c58b81cd7264c1489c48ae30e8980acf46a375` |
| Source media | 387.433 s, h264 Main 1920x1080 yuv420p @ 30/1, 11623 frames, AAC LC 48 kHz stereo |
| Timing source | `Contoso Sales Agent.srt.txt` |
| Editorial passes | 1, before synthesis. SA-02A, SA-03A and SA-09D were reworded to name the prompt agent and Foundry-managed runtime, publishing to Microsoft Copilot and Teams, and the business systems and enterprise guidance seen in observability. Predicted-risk segments were deliberately left unchanged. |
| Synthesis | 2026-11-29, first batch: 37 ACCEPTED, 0 REWRITE_REQUIRED, 0 failed, 43 synthesis calls. No narration was rewritten after synthesis. |

## Output

| Item | Untrimmed narrated review (v1) | Approved final (trimmed v2) |
|---|---|---|
| File | `output/contoso-sales/ContosoSalesAgent_PersonalVoice_MAI21_Happiness08_v1.mp4` | `output/contoso-sales/ContosoSalesAgent_PersonalVoice_MAI21_Happiness08_trimmed_v2.mp4` |
| SHA-256 | `9ab3d01ced5693e40b6316207007756413ef391d7c1d3990014140915c01ce83` | `c7d8d404dc7fd51e794982f4339a27daea8db659be1a8ec87708e47c7686c196` |
| Duration | 387.433 s (11623 frames) | 343.833 s (10315 frames), 43.600 s (1308 frames) shorter |
| Video | h264 Main 1920x1080 yuv420p @ 30/1. Stream-copied from the source: packet MD5 `39d88204106bdc0b713e116e6c75c789`, and packet timing is identical to the source. | h264 Main 1920x1080 yuv420p @ constant 30/1, BT.709. One full re-encode: libx264, CRF 16, preset slow. About 260 kbps. |
| Audio | AAC LC 48000 Hz stereo, about 141 kbps | AAC LC 48000 Hz stereo, 192 kbps target (about 158 kbps measured). Second-generation AAC. |
| Personal Voice narration | 37 clips, 280.761 s placed (275.39 s of measured speech) | The same 37 clips, unchanged, 280.761 s |
| Preserved original audio | None | None |
| Silence | 106.672 s (digital silence) | 63.072 s |
| Generated | Assembly 2026-11-29T22:10:15-08:00 | Trim 2026-11-29T22:34:19-08:00 |

### Assembly validation (v1)

All 13 pre-assembly and 11 post-assembly checks passed:
- Every narration interval contains its accepted WAV, and no intervals overlap.
- All 34 silence regions are digital silence.
- No original presenter audio remains (leakage gain 1.8e-6).
- Output duration, codec, resolution, frame rate, frame count and packet timing match the source.

Levels:
- Narration: active RMS −21.03 dBFS. Per-clip active RMS ranges from −22.55 to −19.65 dBFS. No normalization was applied.
- Source: active RMS −23.42 dBFS.

Only service-added trailing silence was trimmed at a window end: 0.001 s on SA-01B and 0.035 s on SA-09D. No spoken content was truncated.

The assembly raised one warning:
- **SA-09A peaks at or near 0 dBFS** (possible clipping). The output is not normalized or limited. Manual review found no audible problem.

Segments flagged for listening, all approved in manual review:

| Segment | Flag |
|---|---|
| SA-01B | Tight window at 1.05x |
| SA-02C | Unusually short second take |
| SA-05C | Unusually short second take |
| SA-05E | Tight natural fit (0.074 s unused) |
| SA-06B | Unusually short second take |
| SA-07C | At the 1.10x rate cap |
| SA-09D | 1.08x with no remaining window |

## Trim

Trimmed v2 was made from v1 by `python -m voice_polish trim --cut-list manifests/contoso-sales.trim.json`.

How the trim works:
- Video and audio were cut together at the same frame boundaries, 1600 audio samples per frame.
- Narration was not moved, stretched, slowed or regenerated. Every clip shifts with the video under it.
- No spoken content was truncated: no cut touches a placed narration clip.
- Every removed interval was digitally silent in v1.
- The real agent-processing waits (77–81, 108.6–117.7, 163–170, 215–221 and 262–269 s), the four small static pauses, and the transition to Traces (304.5–304.7 s) are protected ranges in the cut list.

Why a re-encode was needed:
- Source keyframes are about 5 s apart, so frame-accurate cuts can't be stream-copied.
- Instead, the retained frames were re-encoded once, with timestamps regenerated as N/30.
- Frame PSNR against the intended retained v1 frames had a minimum of 51.84 dB and a mean of 59.03 dB, which is very high fidelity.

The source MP4 and v1 were preserved unchanged.

The cut list is tracked in git. When it was finalized, its descriptive fields and expected durations were added; its five cut intervals and protected ranges are the ones used for this trim. Re-planning the finalized cut list offline against the v1 assembly report reproduces the identical frames and passes both expected-duration checks.

### Cuts

Times are in seconds of v1. "Kept" is the pause retained after the previous segment's speech end and before the next segment's speech start.

| Cut | Removed (v1) | Frames removed | Removed (s) | Kept before / after (s) | Cumulative shift (s) | Join in v2 | Reason |
|---|---|---|---|---|---|---|---|
| cut-1 | 40.100–42.433 | 1203–1272 | 2.333 | 0.159 / 1.028 | 2.333 | 00:00:40.100 | Early static pause on the Foundry agent configuration (SA-02B → SA-02C) |
| cut-2 | 131.600–133.633 | 3948–4008 | 2.033 | 0.514 / 0.513 | 4.367 | 00:02:09.267 | Static pause in the key-insight response (SA-05B → SA-05C) |
| cut-3 | 296.067–303.633 | 8882–9108 | 7.567 | 0.155 / 1.215 | 11.933 | 00:04:51.700 | Publish menu held open with only small hover/cursor changes (SA-09B → SA-09C); the transition to Traces is kept |
| cut-4 | 346.567–369.100 | 10397–11072 | 22.533 | 0.754 / 0.765 | 34.467 | 00:05:34.633 | Long hold on the static architecture slide (SA-10A → SA-10B) |
| cut-5 | 378.300–387.433 | 11349–11622 | 9.133 | 2.015 / end | 43.600 | end (00:05:43.833) | Static final hold after the last narration |

The trim raised two warnings, both reviewed and accepted:
- cut-1: 2.01% of pixels change at the join (a cursor hover).
- cut-4: 2.23% of pixels change at the join (cursor and re-render on a static slide).

### Trim validation

All 18 checks passed. They confirmed:
- **Input and plan.** The input is constant frame rate. No cut touches narration or a protected range. Every cut retains at least 0.5 s of pause. Every clip shifts with its visual. The removed audio is digitally silent.
- **Output video.** One video and one audio stream. The frame count is 10315, the input minus the removed frames. Resolution, pixel format and frame rate match. Video and audio durations are both 343.833 s. Timestamps are contiguous, with no gaps, duplicates or drift. Every frame has PSNR of at least 35 dB against its intended input frame.
- **Narration.** All 37 clips are within 1 ms of their mapped times (maximum lag 0.000 ms), and all are present and intact (minimum correlation 1.0000).
- **Silence.** The retained gaps stay silent: 34 gaps, 20 of them digitally zero.
- **Source.** v1 was byte-identical before and after the trim.

### Human-review checkpoints (v2 timestamps)

| Checkpoint | Segment | v2 start |
|---|---|---|
| Seller question: "What should I focus on to move this deal forward?" | SA-03B | 00:01:09.028 |
| Key insight: operations acceptance is the immediate risk | SA-05A, SA-05B | 00:01:55.363, 00:01:57.443 |
| "Why aren't you telling me to focus on pricing?" | SA-05F | 00:02:34.144 |
| Meeting-preparation questions | SA-07A, SA-07C | 00:03:27.499, 00:03:47.419 |
| Successful-meeting outcome | SA-08A, SA-08B | 00:04:13.510, 00:04:24.729 |
| Publishing / observability | SA-09A, SA-09C, SA-09D | 00:04:35.875, 00:04:52.915, 00:04:59.235 |
| Final CRM-versus-agent takeaway | SA-10B | 00:05:35.388 |

## Accepted narration and timestamp mapping

- Start (v1) is the manifest start. Start (v2) is the same clip in the trimmed video. Window is the maximum.
- Speech is the measured spoken duration. WAV includes the service's leading and trailing silence. Unused is window minus speech end.
- The SHA-256 column holds the first 16 characters of each accepted WAV's SHA-256. The full hashes are in `output/contoso-sales/accepted-artifacts.json` and match the assembly report.
- Every artifact was synthesized with `MAI-Voice-2.1`, `happiness` 0.8, `Riff24Khz16BitMonoPcm`.
| ID | Start (v1) | Start (v2) | Shift (s) | Window (s) | Speech (s) | WAV (s) | Rate | Unused (s) | Attempts | Status | WAV SHA-256 |
|---|---|---|---|---|---|---|---|---|---|---|---|
| SA-01A | 00:00:00.010 | 00:00:00.010 | 0.000 | 3.080 | 2.48 | 2.596 | 1.00x | 0.484 | 1 | ACCEPTED | `5fa06f66736fb2f0` |
| SA-01B | 00:00:03.090 | 00:00:03.090 | 0.000 | 11.541 | 11.44 | 11.542 | 1.05x | 0.000 | 2 | ACCEPTED | `5f8150d490bb6ad9` |
| SA-01C | 00:00:14.631 | 00:00:14.631 | 0.000 | 5.120 | 4.28 | 4.444 | 1.00x | 0.676 | 1 | ACCEPTED | `b5ca5848ba28dd30` |
| SA-01D | 00:00:19.751 | 00:00:19.751 | 0.000 | 3.960 | 3.36 | 3.644 | 1.00x | 0.316 | 1 | ACCEPTED | `edbb81fa40989e10` |
| SA-02A | 00:00:23.711 | 00:00:23.711 | 0.000 | 7.680 | 6.83 | 7.100 | 1.00x | 0.580 | 1 | ACCEPTED | `125ad4a62448fefc` |
| SA-02B | 00:00:31.391 | 00:00:31.391 | 0.000 | 12.050 | 8.53 | 8.636 | 1.00x | 3.414 | 1 | ACCEPTED | `61b9df995633c128` |
| SA-02C | 00:00:43.441 | 00:00:41.108 | 2.333 | 7.201 | 6.41 | 6.655 | 1.01x | 0.546 | 2 | ACCEPTED | `d5c98059047076ab` |
| SA-02D | 00:00:50.642 | 00:00:48.309 | 2.333 | 7.300 | 6.87 | 7.052 | 1.00x | 0.248 | 1 | ACCEPTED | `c2089f637306b2f3` |
| SA-02E | 00:00:57.942 | 00:00:55.609 | 2.333 | 6.303 | 4.56 | 4.684 | 1.00x | 1.619 | 1 | ACCEPTED | `e352136515fcfd09` |
| SA-03A | 00:01:04.245 | 00:01:01.912 | 2.333 | 7.116 | 6.48 | 6.748 | 1.00x | 0.368 | 1 | ACCEPTED | `aa344f6d8c32c92c` |
| SA-03B | 00:01:11.361 | 00:01:09.028 | 2.333 | 9.201 | 6.08 | 6.172 | 1.00x | 3.029 | 1 | ACCEPTED | `ad825765217b762c` |
| SA-04A | 00:01:20.562 | 00:01:18.229 | 2.333 | 8.250 | 7.20 | 7.212 | 1.00x | 1.038 | 1 | ACCEPTED | `f089b99294048a0b` |
| SA-04B | 00:01:28.812 | 00:01:26.479 | 2.333 | 12.080 | 11.49 | 11.628 | 1.00x | 0.452 | 1 | ACCEPTED | `a75611434a1a516c` |
| SA-04C | 00:01:40.892 | 00:01:38.559 | 2.333 | 16.804 | 7.68 | 7.932 | 1.00x | 8.872 | 1 | ACCEPTED | `b49f586cad2cc789` |
| SA-05A | 00:01:57.696 | 00:01:55.363 | 2.333 | 2.080 | 1.38 | 1.820 | 1.00x | 0.260 | 1 | ACCEPTED | `c3d4a738da701f14` |
| SA-05B | 00:01:59.776 | 00:01:57.443 | 2.333 | 14.360 | 11.28 | 11.532 | 1.00x | 2.828 | 1 | ACCEPTED | `9bf9a3561a1fac2f` |
| SA-05C | 00:02:14.136 | 00:02:09.769 | 4.367 | 7.837 | 7.13 | 7.303 | 1.02x | 0.534 | 2 | ACCEPTED | `e09268781c50dfa9` |
| SA-05D | 00:02:21.973 | 00:02:17.606 | 4.367 | 10.484 | 9.16 | 9.180 | 1.00x | 1.304 | 1 | ACCEPTED | `fb150fb33243bc06` |
| SA-05E | 00:02:32.457 | 00:02:28.090 | 4.367 | 6.054 | 5.95 | 5.980 | 1.00x | 0.074 | 1 | ACCEPTED | `ca7573f8e60cc27d` |
| SA-05F | 00:02:38.511 | 00:02:34.144 | 4.367 | 11.174 | 4.25 | 4.252 | 1.00x | 6.922 | 1 | ACCEPTED | `0533b9fc6d749583` |
| SA-06A | 00:02:49.685 | 00:02:45.318 | 4.367 | 12.401 | 10.36 | 10.364 | 1.00x | 2.037 | 1 | ACCEPTED | `10fc9be6eb3b56ea` |
| SA-06B | 00:03:02.086 | 00:02:57.719 | 4.367 | 13.870 | 11.81 | 11.834 | 1.01x | 2.036 | 2 | ACCEPTED | `ef1dc1e472a5a8ec` |
| SA-06C | 00:03:15.956 | 00:03:11.589 | 4.367 | 8.160 | 7.24 | 7.308 | 1.00x | 0.852 | 1 | ACCEPTED | `4f89f921803a3daa` |
| SA-06D | 00:03:24.116 | 00:03:19.749 | 4.367 | 7.750 | 6.41 | 6.716 | 1.00x | 1.034 | 1 | ACCEPTED | `026bfa73a673b6fb` |
| SA-07A | 00:03:31.866 | 00:03:27.499 | 4.367 | 9.240 | 2.88 | 3.068 | 1.00x | 6.172 | 1 | ACCEPTED | `847dafb8a5c727ad` |
| SA-07B | 00:03:41.106 | 00:03:36.739 | 4.367 | 10.680 | 9.32 | 9.420 | 1.00x | 1.260 | 1 | ACCEPTED | `0eb5a91343e9bad6` |
| SA-07C | 00:03:51.786 | 00:03:47.419 | 4.367 | 16.170 | 15.10 | 15.352 | 1.10x | 0.818 | 2 | ACCEPTED | `aa45951364899683` |
| SA-07D | 00:04:07.956 | 00:04:03.589 | 4.367 | 9.921 | 7.26 | 7.324 | 1.00x | 2.597 | 1 | ACCEPTED | `45588e7b2a31b6e4` |
| SA-08A | 00:04:17.877 | 00:04:13.510 | 4.367 | 11.219 | 4.36 | 4.412 | 1.00x | 6.807 | 1 | ACCEPTED | `03d57477f5fb1b8a` |
| SA-08B | 00:04:29.096 | 00:04:24.729 | 4.367 | 11.146 | 8.81 | 9.116 | 1.00x | 2.030 | 1 | ACCEPTED | `d581794e00ba01ac` |
| SA-09A | 00:04:40.242 | 00:04:35.875 | 4.367 | 6.640 | 5.29 | 5.548 | 1.00x | 1.092 | 1 | ACCEPTED | `3867b9ee01e56f3e` |
| SA-09B | 00:04:46.882 | 00:04:42.515 | 4.367 | 17.966 | 9.03 | 9.132 | 1.00x | 8.834 | 1 | ACCEPTED | `3bd49f1230a0e229` |
| SA-09C | 00:05:04.848 | 00:04:52.915 | 11.933 | 6.320 | 5.60 | 5.868 | 1.00x | 0.452 | 1 | ACCEPTED | `3ec4ad9079956d69` |
| SA-09D | 00:05:11.168 | 00:04:59.235 | 11.933 | 7.200 | 7.18 | 7.235 | 1.08x | 0.000 | 2 | ACCEPTED | `7161e05e204cec71` |
| SA-09E | 00:05:18.368 | 00:05:06.435 | 11.933 | 9.017 | 7.04 | 7.052 | 1.00x | 1.965 | 1 | ACCEPTED | `4f2802db706c25c0` |
| SA-10A | 00:05:27.385 | 00:05:15.452 | 11.933 | 42.470 | 18.43 | 18.428 | 1.00x | 24.042 | 1 | ACCEPTED | `27a9aeaa99c9a2f0` |
| SA-10B | 00:06:09.855 | 00:05:35.388 | 34.467 | 17.578 | 6.42 | 6.508 | 1.00x | 11.070 | 1 | ACCEPTED | `550cf87236a1a909` |

SA-05A is a short line. The service returns a 1.820 s WAV for very short text, so its WAV duration is longer than its speech.

Total measured speech is 275.39 s. Total WAV duration is 280.797 s, of which 280.761 s was placed after trimming 0.036 s of service padding.

## Artifact verification

At the close-out on 2026-11-29, SHA-256 checks before and after the close-out confirmed that these artifacts were unchanged:
- the source MP4, v1, v2 and all 37 accepted WAVs;
- the approved Contoso Air and Contoso Claims v4 final videos and their manifests and production records.

The close-out didn't regenerate, reassemble or re-trim any media. The synthesis, assembly and trim reports record only a SHA-256 of the speaker profile ID, never the raw ID.

## History

| Version | Description | Output SHA-256 | Status |
|---|---|---|---|
| v1 | Untrimmed narrated review, 387.433 s | `9ab3d01ced5693e40b6316207007756413ef391d7c1d3990014140915c01ce83` | Passed human voice review on 2026-11-29. Kept on disk unchanged as the trim input; not the delivery video. |
| v2 | Trimmed v1 with five conservative cuts, 343.833 s | `c7d8d404dc7fd51e794982f4339a27daea8db659be1a8ec87708e47c7686c196` | **Approved final** |

There are no other Sales review videos. v2 can be reproduced from v1, the v1 assembly report and the cut list. Because of the re-encode, a rebuild matches the plan and passes the same validation, but it isn't guaranteed to be byte-identical.