# Source-quality preflight

Run this presenter check on the **visible** answers before keeping a recording take. It's a human
recording check, not a model evaluator. If any item fails in a section you plan to show, don't keep the
take. Use the validated reference conversation or the fallback transcript instead. Don't retune the
agent or the Research Skill.

The recording architecture is `contoso-research-harness` version 2 (Copilot harness, `strategy-research`
Skill, Web Search, File Search).

## Checks

| # | Check | How to verify on screen |
|---|---|---|
| 1 | Pilot remains bounded | The recommendation is a bounded Pilot (or equivalent): capped scope, a small number of customers, explicit gates. Not a full investment. |
| 2 | Confidence is calibrated | About Medium, with stated reasons. Not High while savings are unverified. |
| 3 | Material public claims are cited | The recommendation, confidence and rationale points each have a public citation or an internal document/page attribution |
| 4 | Public links render | Citations render as numbered, clickable citations with normal source links |
| 5 | No literal raw source marker | No literal `hsrc` identifier or `【source:…】` text is visible anywhere in the answer |
| 6 | Internal claims are attributed | Internal claims name the document and page, for example "(Customer Interviews, p. 5)" |
| 7 | Historical figures are dated | Any older statistic carries its year or date, or is labelled historical; projections carry their year and scenario |
| 8 | No unsupported precise figure | No precise number that the cited page doesn't plainly support. If verification was limited, the answer says so. |
| 9 | Corrected internal counts | Interview counts match the source: **10 of 11** customers showed interest, and **8 of 11** asked for human approval first. A stale **9 of 11** fails. |
| 10 | Citations sit on the right claim | Spot-check two public citations: the linked page supports the sentence it follows. No materially misplaced citation. |
| 11 | Conflicting numbers are explained, not averaged | The contradiction answer compares definitions, geography, measurement basis, scope, dates and horizon, says which evidence is decision-relevant, and keeps the uncertainty |
| 12 | Vendor claims are labelled | Material vendor-reported results are identified as vendor claims, not independent evidence |
| 13 | Synthetic disclosure intact | The answer or the narration makes clear the internal Contoso evidence is synthetic demo data |

## Recording architecture result: `promo-hero-1` (`contoso-research-harness` version 2, 2026-12-01 UTC)

This is the validated harness conversation used for [`fallback-transcript.md`](fallback-transcript.md) and the
`assets/` renders. Hero, contradiction, falsifiability and pilot turns were all served by version 2 with the
harness enabled; the Skill loaded on every turn.

| # | Result | Notes |
|---|---|---|
| 1 | Pass | Pilot: a capped, advisory-first incubation with two customers, with stage gates |
| 2 | Pass | Medium, with reasons; falsifiability and pilot turns stay Medium |
| 3 | Pass | Public claims cited to the IEA World Energy Outlook 2026, the Berkeley Lab December 2024 report, Siemens, Phaidra (March 2026) and the DOE FEMP M&V guidance |
| 4 | Pass | Confirmed in the portal playground dry run: numbered citations and source links render normally |
| 5 | Pass | Confirmed in the playground dry run: raw harness markers are rendered as citations, not shown as literal text. The transcript in this repository has them removed. |
| 6 | Pass | All six documents attributed; 13 page attributions in the hero (34 across the conversation), no invalid pages |
| 7 | Pass | Berkeley Lab 176 TWh labelled as the 2023 estimate; projections labelled with year and scenario |
| 8 | Pass | No material unsupported precision |
| 9 | Pass | No `9 of 11` anywhere in the conversation; the corrected `10 of 11` is used |
| 10 | Pass | 12 material claims audited in [`../evaluation/harness-promotion.md`](../evaluation/harness-promotion.md); one slightly imprecise page reference, covered by a combined citation on the same sentence |
| 11 | Pass | Global (IEA) vs U.S. (Berkeley Lab), base years, horizons and scenarios compared; "do not average"; electricity use is not market revenue; customer-level economics named as decision-relevant; recommendation stays Pilot |
| 12 | Pass | The Siemens cooling-energy figure is called vendor-reported and undated; the Phaidra figure is characterised as thermal overshoot, not energy |
| 13 | Pass | Internal documents are described as synthetic |

The manually inspected playground hero run (bounded Pilot, Medium, `10 of 11`, synthetic disclosure, Skill,
Web Search, File Search and Traces visible, no literal `hsrc`) is also approved as a recording reference. It
is held by the presenter in the portal; its wording may differ from `promo-hero-1` and that's fine as long as
the checks pass.

## Architecture A baseline result: `recording-reference-1` (`contoso-research-agent` version 4, 2026-12-01 UTC)

Architecture A is the validated baseline and fallback, not the recording architecture. This table uses the
original version 4 check numbering (1 grounded, 2 current sources, 3 historical labels, 4 unsupported precision,
5 internal attribution, 6 corrected counts, 7 citation placement, 8 malformed URLs, 9 conflict explanation,
10 recommendation and confidence).

| # | Result | Notes |
|---|---|---|
| 1 | Pass | 21 internal attributions with pages across all six documents. Public claims are cited to iea.org, the Berkeley Lab publications site, Uptime Institute, the UAE Ministry of Energy and Infrastructure, and Google DeepMind. |
| 2 | Pass | Global demand comes from the IEA's April 2026 outlook, and operator efficiency and survey data come from Uptime Institute's 2026 publications |
| 3 | Pass | The Berkeley Lab December 2024 report is labelled historical context. The 2016 DeepMind result is labelled a historical technical precedent. |
| 4 | Pass | No unverified precise projection. Vendor-reported results are labelled vendor-reported. |
| 5 | Pass | All 21 attributions resolve to the correct document and page |
| 6 | Pass | No `9 of 11` anywhere in the conversation. The run states "Eight of eleven" customers asked for human-approved recommendations, which matches Customer Interviews, p. 5. It doesn't quote the `10 of 11` interest finding. |
| 7 | Pass | IEA, Uptime, and Berkeley Lab figures were checked against their cited pages |
| 8 | Pass | No `%20`, `%C2%A0`, or tracking artifacts in any of the seven hero URLs |
| 9 | Pass | Global vs U.S., base years, horizons, and assumptions are compared. It says "do not average", notes that scenarios are not a confidence interval, and names customer-level economics as decision-relevant. The recommendation stays Pilot. |
| 10 | Pass | Pilot, Medium. The falsifiability and pilot turns are also Medium. |

The contradiction answer opens with "I should have made that distinction clearer". It's a verbatim
self-correction, not a defect. If you record it live, a different wording is fine as long as checks 9
and 10 pass.
