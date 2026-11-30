# Production record: contoso-claims

**Status: APPROVED (final): v4, MAI-Voice-2.1 with `happiness` at `styledegree` 0.8.** Manual review approved it on 2026-11-29 after the assembly reached `READY (TECHNICALLY_READY_FOR_REVIEW)`. In a full-length comparison with the previously approved neutral v3, the reviewer clearly preferred v4. v4 supersedes v3 (see [History](#history)).

Generated WAVs, MP4s and reports stay in the git-ignored `output/contoso-claims-mai21-happiness08/` folder. This record keeps the fingerprints needed to identify them.

## Production configuration

| Setting | Value |
|---|---|
| Voice | Personal Voice. The speaker profile comes from `PERSONAL_VOICE_SPEAKER_PROFILE_ID` and is never recorded here. |
| Base model | `MAI-Voice-2.1`, pinned by the manifest (`voice.base_model`) |
| Style | `mstts:express-as style="happiness" styledegree="0.8"` inside the Personal Voice embedding, pinned by the manifest (`voice.style`, `voice.style_degree`). No other emotional annotations. |
| Narration wording | Conversational spoken-language phrasing |
| Duration matching | Normal Voice Polish window rules: windows are maxima, rate 1.00x–1.10x, fit judged on speech duration, narration never slowed to fill a window |
| Post-processing | None: no normalization, pitch change or EQ |
| Output folder | `output/contoso-claims-mai21-happiness08/`. Pass `--out-dir output\contoso-claims-mai21-happiness08` to `batch` and `assemble`. |

This is the preferred configuration for this Personal Voice and this product-demo narration use case. It doesn't claim that `MAI-Voice-2.1` or the `happiness` style is better for other voices or workloads.

**Expressive style with Personal Voice is experimental.** Microsoft's documentation lists the MAI-Voice-2.1 expressive styles for prebuilt voices, and doesn't establish that they're supported with a Personal Voice speaker profile. The service accepts the markup, but API success alone doesn't prove that the style is applied. For this voice and use case, the effect was validated by human listening only. This is not a general compatibility claim. Style and `styledegree` are part of each accepted artifact's identity, so neutral and styled WAVs are never reused interchangeably.

### How it was chosen

- **Conversational phrasing.**
  - The first Claims narration was accurate but sounded mechanical.
  - An A/B listening test of six lines compared it with spoken-language phrasing: short sentences, rhetorical beats such as "Here's what's powerful.", natural transitions such as "So let's see…" and "And that's where Foundry comes in.", and concrete lists.
  - With the same voice and model, the spoken-language phrasing sounded substantially more natural, so it was adopted deliberately.
  - Lines that didn't fit their windows were tightened while keeping the conversational delivery: ideas were shortened, but the spoken style stayed.
- **Base model.**
  - Short-form and long-form listening tests compared `MAI-Voice-2` neutral, `MAI-Voice-2.1` neutral, and `MAI-Voice-2.1` with the `educational` style.
  - `MAI-Voice-2.1` neutral won both long-form comparisons and two of the three short-form comparisons. That configuration became v3.
- **Expressive energy.**
  - A follow-up test compared three passages (opening, reasoning payoff, closing) in three variants:
    - A: neutral;
    - B: `happiness` at 0.4;
    - C: `happiness` at 0.8.
  - All variants used identical text, rate 1.00x and no post-processing.
  - Human ranking: U01 C > B > A, U02 C > B > A, U03 C > A > B.
  - A full happiness-0.8 narration (v4) was then generated and compared with v3 at full length. v4 was clearly preferred.

## Inputs

| Item | Value |
|---|---|
| Manifest | `manifests/contoso-claims.json` |
| Source video | `Contoso Claims Agent.mp4` (Clipchamp export, never modified) |
| Source video SHA-256 | `77c5ba5d2855f0868f436b455d7dd7809981ea001d6e51fa7541ea1629b31900` |
| Timing source | `Contoso Claims Agent.srt.txt` |
| Narration segments | 28, with 0 PRESERVE regions (all presenter audio is replaced) |
| Editorial passes | 4. The first three are the v3 passes. The fourth (happiness 0.8): the expressive delivery ran long on CL-01B and CL-04A, so both were shortened while their required concepts were preserved. |
| Synthesis | 2026-11-29. First happiness-0.8 batch with `--regenerate`: 26 ACCEPTED, 2 REWRITE_REQUIRED (CL-01B, CL-04A), 30 synthesis calls. After the fourth editorial pass: 28 ACCEPTED (26 reused), 0 REWRITE_REQUIRED, 0 failed, 4 synthesis calls. |

The CL-01B and CL-04A rewrites:

| ID | Window (s) | Natural speech (s) | Final speech (s) | Rate | Unused (s) | Attempts |
|---|---|---|---|---|---|---|
| CL-01B | 4.880 | 5.02 | 4.61 | 1.03x | 0.098 | 2 |
| CL-04A | 14.206 | 14.84 | 13.01 | 1.04x | 1.189 | 2 |

## Output

| Item | Value |
|---|---|
| Approved video | `output/contoso-claims-mai21-happiness08/ContosoClaimsAgent_PersonalVoice_MAI21_Happiness08_v4.mp4` |
| Output SHA-256 | `b85135f7c9fa30a471c98be7b6d8a679b5f71fd7bf77a255faa0d11259bdf024` |
| Duration | 269.633 s (source and output) |
| Video | h264 Main 1920x1080 yuv420p @ 30/1, 8089 frames. Stream-copied: packet MD5 `e467673fd4233d1081fca9be280fcc36` and packet timestamps are identical to the source. |
| Audio | aac 48000 Hz, 2 channels, 192 kbps |
| Personal Voice narration | 28 clips, 205.818 s |
| Preserved original audio | None |
| Silence | 63.815 s (digital silence) |
| Assembly generated | 2026-11-29T20:18:27-08:00 |

All 13 pre-assembly and 11 post-assembly validation checks passed:
- Every narration interval matches its accepted WAV (waveform correlation ≥ 0.9999), and no intervals overlap.
- All silence regions are digital silence.
- No original presenter audio remains.
- Output duration, codec, resolution, frame rate, frame count and packet timing match the source.
- Reports record only a SHA-256 of the speaker profile ID, never the raw ID.

The assembly raised one warning:
- **CL-08A peaks at +0.02 dBFS**, which may indicate clipping. (v3's neutral take peaked at about −4 dBFS.) The output is not normalized or limited. No audible distortion was found in manual review.

Only service-added trailing silence was trimmed: 0.076 s of CL-09B's 0.096 s, at its window end. No spoken content was truncated.

Segments reviewed specifically:
- CL-01B at 1.03x with 0.098 s of unused window.
- CL-04A at 1.04x. Its takes varied more than usual against the rate prediction.
- CL-08A at 1.02x with the peak warning.
- CL-09B with no unused window and trimmed trailing silence.

All were approved in manual review.

## Accepted narration

The SHA-256 column holds the first 16 characters of each accepted WAV's SHA-256. The full hashes are in `output/contoso-claims-mai21-happiness08/accepted-artifacts.json`. Every artifact was synthesized with `MAI-Voice-2.1`, `happiness` 0.8, `Riff24Khz16BitMonoPcm`.

| ID | Start | Window (s) | Speech (s) | WAV (s) | Rate | Unused (s) | Attempts | WAV SHA-256 |
|---|---|---|---|---|---|---|---|---|
| CL-01A | 00:00:01.296 | 8.800 | 8.40 | 8.428 | 1.00x | 0.372 | 1 | `bdf52631c99765e5` |
| CL-01B | 00:00:10.096 | 4.880 | 4.61 | 4.782 | 1.03x | 0.098 | 2 | `6e504b288fe9b83c` |
| CL-01C | 00:00:14.976 | 7.195 | 5.60 | 5.804 | 1.00x | 1.391 | 1 | `86d0415467b67107` |
| CL-02A | 00:00:22.171 | 6.881 | 6.55 | 6.604 | 1.00x | 0.277 | 1 | `5bfc7f6e42b65b7f` |
| CL-02B | 00:00:29.052 | 9.160 | 7.64 | 7.740 | 1.00x | 1.420 | 1 | `f7d0c25f7bfc6e26` |
| CL-02C | 00:00:38.212 | 12.080 | 9.83 | 9.900 | 1.00x | 2.180 | 1 | `634bc59cf6e15287` |
| CL-02D | 00:00:50.292 | 8.181 | 5.25 | 5.324 | 1.00x | 2.857 | 1 | `69e514a94f007968` |
| CL-03A | 00:00:58.473 | 3.160 | 2.28 | 2.404 | 1.00x | 0.756 | 1 | `a9ba005815dcac86` |
| CL-03B | 00:01:01.633 | 18.031 | 12.31 | 12.572 | 1.00x | 5.459 | 1 | `97849b4457f826e0` |
| CL-03C | 00:01:19.664 | 8.160 | 7.26 | 7.326 | 1.00x | 0.834 | 1 | `4bd0315dbbcff405` |
| CL-04A | 00:01:27.824 | 14.206 | 13.01 | 13.017 | 1.04x | 1.189 | 2 | `0b9904fa85f9c310` |
| CL-04B | 00:01:42.030 | 7.581 | 4.23 | 4.316 | 1.00x | 3.265 | 1 | `bfc4f449f6d0e0d7` |
| CL-05A | 00:01:49.611 | 12.241 | 11.63 | 11.724 | 1.00x | 0.517 | 1 | `0f260dfaca655994` |
| CL-05B | 00:02:01.852 | 7.820 | 4.73 | 4.988 | 1.00x | 2.832 | 1 | `371aace87a8c94ab` |
| CL-05C | 00:02:09.672 | 11.458 | 1.40 | 1.820 | 1.00x | 9.638 | 1 | `33d194a99cc106cd` |
| CL-06A | 00:02:21.130 | 9.321 | 7.93 | 7.932 | 1.00x | 1.389 | 1 | `b36d559939db6c2a` |
| CL-06B | 00:02:30.451 | 13.680 | 11.02 | 11.052 | 1.00x | 2.628 | 1 | `fcd87edda49dfb4d` |
| CL-06C | 00:02:44.131 | 15.429 | 8.04 | 8.156 | 1.00x | 7.273 | 1 | `3336f3ec0b656388` |
| CL-06D | 00:02:59.560 | 9.702 | 7.83 | 7.852 | 1.00x | 1.850 | 1 | `4636fb620246ae3d` |
| CL-07A | 00:03:09.262 | 13.620 | 11.61 | 11.692 | 1.00x | 1.928 | 1 | `2e19ca3e66b02bdd` |
| CL-07B | 00:03:22.882 | 10.681 | 9.96 | 10.252 | 1.00x | 0.429 | 1 | `628c4ea02ac3893d` |
| CL-08A | 00:03:33.563 | 4.480 | 3.99 | 4.329 | 1.02x | 0.151 | 2 | `a129d84179a6a6e8` |
| CL-08B | 00:03:38.043 | 13.421 | 8.35 | 8.444 | 1.00x | 4.977 | 1 | `490f54a841cad0a0` |
| CL-08C | 00:03:51.464 | 8.568 | 6.85 | 6.940 | 1.00x | 1.628 | 1 | `14a822dba662fe17` |
| CL-09A | 00:04:00.032 | 11.521 | 8.90 | 9.228 | 1.00x | 2.293 | 1 | `11c24ef5fbabc7aa` |
| CL-09B | 00:04:11.553 | 6.320 | 6.28 | 6.396 | 1.00x | 0.000 | 1 | `91d69b4d7d5b8f03` |
| CL-09C | 00:04:17.873 | 5.290 | 4.78 | 5.052 | 1.00x | 0.238 | 1 | `372add7fd015d526` |
| CL-09D | 00:04:23.163 | 6.470 | 0.95 | 1.820 | 1.00x | 4.650 | 1 | `fc439217a24cf8c0` |

CL-05C and CL-09D are short lines. The service returns a 1.820 s WAV for very short text, so their WAV duration is longer than their speech.

## History

| Version | Configuration | Output SHA-256 | Status |
|---|---|---|---|
| v1, v2 | `MAI-Voice-2` neutral (`output/contoso-claims/`) | n/a | Superseded review videos |
| v3 | `MAI-Voice-2.1` neutral (`output/contoso-claims-mai21/ContosoClaimsAgent_PersonalVoice_MAI21_v3.mp4`) | `35fad501525b38e3a437ab9f0bc737642f99b6340bc510910c7cc9232636344f` | Approved 2026-11-29 (git tag `voice-polish-contoso-claims-final`). Superseded by v4 after a human expressiveness comparison. |
| v4 | `MAI-Voice-2.1` `happiness` 0.8 | `b85135f7c9fa30a471c98be7b6d8a679b5f71fd7bf77a255faa0d11259bdf024` | **Approved final** |

The v3 artifacts remain on disk unchanged, in their own folder. The v3 manifest is in git history at the `voice-polish-contoso-claims-final` tag. v3 and v4 artifacts can't be reused for each other, because model and style are both part of artifact identity.
