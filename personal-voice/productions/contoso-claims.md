# Production record: contoso-claims

**Status: APPROVED (final).** Manual review approved 2026-11-29 after the assembly reached `READY (TECHNICALLY_READY_FOR_REVIEW)`.

The reviewer confirmed the following:
- The Personal Voice sounds like the speaker.
- MAI-Voice-2.1 neutral gives the best overall naturalness and energy of the configurations tested.
- The opening is acceptable, the reasoning payoff around 03:09 lands well, and the closing sounds natural.
- Narration timing is synchronized with the visuals.
- The accepted speed adjustments sound natural.
- There is no audible distortion.
- Transitions and silence are appropriate.

Generated WAVs, MP4s and reports stay in the git-ignored `output/contoso-claims-mai21/` folder. This record keeps the fingerprints needed to identify them.

## Production configuration

| Setting | Value |
|---|---|
| Voice | Personal Voice; the speaker profile comes from `PERSONAL_VOICE_SPEAKER_PROFILE_ID` and is never recorded here |
| Base model | `MAI-Voice-2.1`, pinned by the manifest |
| Style | Neutral synthesis: no `mstts:express-as`, no `styledegree`, no emotional annotations |
| Duration matching | Normal Voice Polish window rules: windows are maxima, rate 1.00x–1.10x, fit judged on speech duration, narration never slowed to fill a window |
| Post-processing | None (no normalization, pitch change or EQ) |
| Output folder | `output/contoso-claims-mai21/`; pass `--out-dir output\contoso-claims-mai21` to `batch` and `assemble` |

This is the preferred configuration for this Personal Voice and this demo-narration use case. It isn't a general statement that `MAI-Voice-2.1` is better than other base models.

### How it was chosen

- **Conversational phrasing.** The first Claims narration was accurate but sounded mechanical. An A/B listening test of six lines found that spoken-language phrasing (short sentences, rhetorical beats such as "Here's what's powerful.", natural transitions such as "So let's see…" and "And that's where Foundry comes in.", concrete lists) sounded substantially more natural than the earlier formal wording with the same voice and model. That wording was adopted, then tightened where it didn't fit its window, keeping the conversational delivery: shorten ideas, don't remove the spoken style.
- **Base model and style.** Short-form (three lines) and long-form (two paragraphs) listening tests compared `MAI-Voice-2` neutral, `MAI-Voice-2.1` neutral, and `MAI-Voice-2.1` with the `educational` style at `styledegree` 0.6 and 1.2. Every variant kept good likeness to the speaker. `MAI-Voice-2.1` neutral won both long-form comparisons and two of the three short-form ones. Expressive styling helped only the opening line, and its behavior with Personal Voice isn't documented well enough to rely on, so production uses neutral synthesis.

## Inputs

| Item | Value |
|---|---|
| Manifest | `manifests/contoso-claims.json` |
| Source video | `Contoso Claims Agent.mp4` (Clipchamp export; never modified) |
| Source video SHA-256 | `77c5ba5d2855f0868f436b455d7dd7809981ea001d6e51fa7541ea1629b31900` |
| Timing source | `Contoso Claims Agent.srt.txt` |
| Narration segments | 28; 0 PRESERVE regions (all presenter audio is replaced) |
| Editorial passes | 3: shortened after the first diagnostic batch; conversational wording adopted from the A/B test; CL-01A, CL-01C and CL-09B tightened to fit their windows |
| Synthesis batch | 2026-11-29, `--regenerate`: 28 ACCEPTED, 0 REWRITE_REQUIRED, 0 failed, 33 synthesis calls |

Earlier `MAI-Voice-2` review videos (v1 and v2, in `output/contoso-claims/`) were superseded and aren't part of this production. `MAI-Voice-2` WAVs are never reused for this manifest because the base model is part of each accepted artifact's identity.

## Output

| Item | Value |
|---|---|
| Approved video | `output/contoso-claims-mai21/ContosoClaimsAgent_PersonalVoice_MAI21_v3.mp4` |
| Output SHA-256 | `35fad501525b38e3a437ab9f0bc737642f99b6340bc510910c7cc9232636344f` |
| Duration | source 269.633 s; output 269.633 s |
| Video | h264 Main 1920x1080 yuv420p @ 30/1, 8089 frames; stream-copied (identical packet MD5 `e467673fd4233d1081fca9be280fcc36` and timestamps) |
| Audio | aac 48000 Hz, 2 channels, 192 kbps |
| Personal Voice narration | 28 clips, 208.177 s |
| Preserved original audio | none |
| Silence | 61.457 s (digital silence) |
| Assembly generated | 2026-11-29T11:28:59-08:00 |

All 13 pre-assembly and 11 post-assembly validation checks passed, with no warnings:
- Every narration interval matches its accepted WAV (waveform correlation ≥ 0.9999), with no overlaps.
- All 27 silence regions are digital silence.
- No original presenter audio remains (original-audio gain −0.0000).
- The output duration, codec, resolution, frame rate, frame count and packet timing match the source.

Only service-added trailing silence was trimmed: 0.103 s of CL-08A's 0.263 s, at its window end. No spoken content was truncated.

Segments reviewed specifically:
- CL-01B at 1.10x (the maximum rate).
- CL-02B, whose two takes differed in pacing by about 27% against the rate prediction. Speech recognition confirmed that the accepted take contains every scripted word.
- CL-07B with 0.141 s of unused window.
- CL-08A with its trimmed trailing silence.
- CL-09B at 1.06x.

All were approved in manual review.

## Accepted narration

The SHA-256 column holds the first 16 characters of each accepted WAV's SHA-256. The full hashes are in `output/contoso-claims-mai21/accepted-artifacts.json`.

| ID | Start | Window (s) | Speech (s) | WAV (s) | Rate | Unused (s) | Attempts | WAV SHA-256 |
|---|---|---|---|---|---|---|---|---|
| CL-01A | 00:00:01.296 | 8.800 | 8.30 | 8.303 | 1.04x | 0.497 | 2 | `f53f14a987b2a8e3` |
| CL-01B | 00:00:10.096 | 4.880 | 4.78 | 4.842 | 1.10x | 0.038 | 2 | `bcc7d0d52d222420` |
| CL-01C | 00:00:14.976 | 7.195 | 5.44 | 5.548 | 1.00x | 1.647 | 1 | `1ef94c8a94140959` |
| CL-02A | 00:00:22.171 | 6.881 | 5.57 | 5.852 | 1.00x | 1.029 | 1 | `6266fe9a51661098` |
| CL-02B | 00:00:29.052 | 9.160 | 6.67 | 6.736 | 1.04x | 2.424 | 2 | `e007460fb861fa1c` |
| CL-02C | 00:00:38.212 | 12.080 | 9.95 | 10.220 | 1.00x | 1.860 | 1 | `90856d19fc44a9b3` |
| CL-02D | 00:00:50.292 | 8.181 | 4.81 | 4.892 | 1.00x | 3.289 | 1 | `d7a051bb7ce40b71` |
| CL-03A | 00:00:58.473 | 3.160 | 1.87 | 2.116 | 1.00x | 1.044 | 1 | `e24d5f23f1f18a33` |
| CL-03B | 00:01:01.633 | 18.031 | 14.90 | 14.940 | 1.00x | 3.091 | 1 | `a615a94b23834192` |
| CL-03C | 00:01:19.664 | 8.160 | 7.70 | 7.774 | 1.00x | 0.386 | 1 | `ebd213ed488ed9d7` |
| CL-04A | 00:01:27.824 | 14.206 | 13.13 | 13.132 | 1.00x | 1.074 | 1 | `c146f00fa8a70727` |
| CL-04B | 00:01:42.030 | 7.581 | 4.66 | 4.780 | 1.00x | 2.801 | 1 | `e1a0980ec96cf2f2` |
| CL-05A | 00:01:49.611 | 12.241 | 11.80 | 11.804 | 1.00x | 0.437 | 1 | `0377c38301520df6` |
| CL-05B | 00:02:01.852 | 7.820 | 5.20 | 5.388 | 1.00x | 2.432 | 1 | `31507f8cd6f178a5` |
| CL-05C | 00:02:09.672 | 11.458 | 1.39 | 1.820 | 1.00x | 9.638 | 1 | `72199835ed3638ce` |
| CL-06A | 00:02:21.130 | 9.321 | 7.15 | 7.180 | 1.00x | 2.141 | 1 | `9803b7ecc21aab73` |
| CL-06B | 00:02:30.451 | 13.680 | 11.78 | 11.788 | 1.00x | 1.892 | 1 | `49fda5d7f6e29aa9` |
| CL-06C | 00:02:44.131 | 15.429 | 8.37 | 8.380 | 1.00x | 7.049 | 1 | `0addf00fda8bff0f` |
| CL-06D | 00:02:59.560 | 9.702 | 8.14 | 8.428 | 1.00x | 1.274 | 1 | `eea30356392e5209` |
| CL-07A | 00:03:09.262 | 13.620 | 11.84 | 11.916 | 1.00x | 1.704 | 1 | `1288fe1ed336080c` |
| CL-07B | 00:03:22.882 | 10.681 | 10.28 | 10.540 | 1.00x | 0.141 | 1 | `df3d932b472053f4` |
| CL-08A | 00:03:33.563 | 4.480 | 4.31 | 4.583 | 1.01x | 0.000 | 2 | `fdc3cdd4ea66f2bd` |
| CL-08B | 00:03:38.043 | 13.421 | 8.48 | 8.684 | 1.00x | 4.737 | 1 | `fe977bfc4b1b0f57` |
| CL-08C | 00:03:51.464 | 8.568 | 6.41 | 6.428 | 1.00x | 2.140 | 1 | `6f467a45600cdcd1` |
| CL-09A | 00:04:00.032 | 11.521 | 9.58 | 9.612 | 1.00x | 1.909 | 1 | `149bf625e83a22a5` |
| CL-09B | 00:04:11.553 | 6.320 | 5.88 | 5.882 | 1.06x | 0.438 | 2 | `83cc2d3f34715e04` |
| CL-09C | 00:04:17.873 | 5.290 | 4.59 | 4.892 | 1.00x | 0.398 | 1 | `b1454bb6f1ded6e4` |
| CL-09D | 00:04:23.163 | 6.470 | 0.93 | 1.820 | 1.00x | 4.650 | 1 | `1355140ee9ce0efb` |

CL-05C and CL-09D are short lines. The service returns a 1.820 s WAV for very short text, so their WAV duration is longer than their speech.
