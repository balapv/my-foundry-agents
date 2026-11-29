# Production record: contoso-air-tight

**Status: APPROVED (final).** Manual review approved 2026-11-27 after the assembly reached `READY (TECHNICALLY_READY_FOR_REVIEW)`.

The reviewer confirmed the following:
- The Personal Voice convincingly matches the speaker.
- MAI-Voice-2 sounds natural and expressive.
- Narration timing is correct.
- The preserved customer/agent conversation transitions naturally.
- Volume is consistent.
- There are no noticeable clicks, pops or unwanted audio.
- The video sounds polished and final.

Generated WAVs, MP4s and reports stay in the git-ignored `output/contoso-air-tight/` folder. This record keeps the fingerprints needed to identify them.

## Inputs

| Item | Value |
|---|---|
| Manifest | `manifests/contoso-air-tight.json` |
| Personal Voice base model | `MAI-Voice-2`, pinned by the manifest |
| Source video | `ContosoAirDemo.mp4` (Clipchamp export; never modified) |
| Source video SHA-256 | `8b8aecf8ca336daa18ed241ab309b7fac0362d7eb77b5af064d63d47298a18b4` |
| Timing source | `ContosoAirDemo-AIVoice-Tight.srt` |
| Editorial passes | 1 after the first live batch: 8 segments rewritten; VO-06C kept its text and was re-synthesized |

## Output

| Item | Value |
|---|---|
| Approved video | `output/contoso-air-tight/ContosoAirDemo_PersonalVoice_MAI.mp4` |
| Output SHA-256 | `ae5192054f977b57755f8552743a96bb49f4016f55b7b5d5541e723ce0f80605` |
| Duration | source 273.467 s; output 273.467 s |
| Video | h264 Main 1920x1080 @ 30/1, 8204 frames; stream-copied (identical packet MD5 and timestamps) |
| Audio | aac 48000 Hz, 2 channels, 192 kbps |
| Personal Voice narration | 21 clips, 165.947 s |
| Preserved original audio | PRESERVE-01 00:00:45.150-00:02:14.400 (89.250 s) |
| Silence | 18.270 s |
| Assembly generated | 2026-11-27T21:17:46-08:00 |

All pre-assembly and post-assembly validation checks passed. Only service-added trailing silence was trimmed, at the next segment boundary: VO-06C 0.021 s and VO-07B 0.036 s. No spoken content was truncated.

The report's only warning was a near-0 dBFS peak in VO-11: a single full-scale sample inside the accepted WAV. Manual review heard no click.

## Accepted narration

The SHA-256 column holds the first 16 characters of each accepted WAV's SHA-256. The full hashes are in `output/contoso-air-tight/accepted-artifacts.json`.

| ID | Start | Window (s) | Speech (s) | WAV (s) | Rate | Attempts | WAV SHA-256 |
|---|---|---|---|---|---|---|---|
| VO-01A | 00:00:00.110 | 9.360 | 8.00 | 8.188 | 1.00x | 1 | `18aa19fddf28820c` |
| VO-01B | 00:00:09.470 | 9.600 | 8.83 | 8.854 | 1.02x | 3 | `ee0bf420b1dc1b47` |
| VO-02A | 00:00:19.070 | 4.056 | 3.03 | 3.324 | 1.00x | 1 | `eaf1a36948ceb02b` |
| VO-02B | 00:00:23.126 | 10.608 | 9.04 | 9.116 | 1.00x | 1 | `e5c85f00520e9c26` |
| VO-03 | 00:00:33.734 | 11.416 | 10.91 | 10.948 | 1.08x | 2 | `96f2d34332f1ce5f` |
| VO-04A | 00:02:15.314 | 8.208 | 7.92 | 7.934 | 1.09x | 3 | `9deddb9040f03e71` |
| VO-04B | 00:02:23.522 | 9.120 | 8.44 | 8.460 | 1.00x | 1 | `dc38c4fb5a72e4d9` |
| VO-05A | 00:02:32.642 | 8.952 | 6.97 | 6.972 | 1.00x | 1 | `7a5bf3985bde448f` |
| VO-05B | 00:02:41.594 | 11.864 | 10.00 | 9.996 | 1.00x | 1 | `fa2be109658e472b` |
| VO-06A | 00:02:53.458 | 8.208 | 6.88 | 7.043 | 1.09x | 2 | `2f9f25ebd34d325d` |
| VO-06B | 00:03:01.666 | 5.560 | 4.66 | 4.700 | 1.00x | 1 | `ac6028f66856efdb` |
| VO-06C | 00:03:07.226 | 7.616 | 7.57 | 7.636 | 1.03x | 2 | `91e2ee4174cb263c` |
| VO-07A | 00:03:14.842 | 7.192 | 6.55 | 6.586 | 1.06x | 4 | `d68cad023511da6c` |
| VO-07B | 00:03:22.034 | 8.312 | 8.20 | 8.348 | 1.00x | 1 | `ad639a79bfd037d0` |
| VO-08A | 00:03:30.346 | 7.240 | 6.44 | 6.636 | 1.00x | 1 | `ea97b153984e8dac` |
| VO-08B | 00:03:37.586 | 5.528 | 4.80 | 5.068 | 1.00x | 1 | `c9054e2c763271f9` |
| VO-09 | 00:03:43.114 | 12.720 | 11.87 | 12.188 | 1.00x | 1 | `798916836e184aa2` |
| VO-10 | 00:03:55.834 | 12.600 | 12.09 | 12.109 | 1.03x | 2 | `34dcbaba82668951` |
| VO-11 | 00:04:08.434 | 10.840 | 8.02 | 8.124 | 1.00x | 1 | `89830ac894d04ee4` |
| VO-12 | 00:04:19.274 | 12.216 | 11.78 | 11.953 | 1.05x | 3 | `f69ed1f5b9360874` |
| VO-13 | 00:04:31.490 | 1.976 | 1.14 | 1.820 | 1.00x | 1 | `f8b382350ac6d53a` |
