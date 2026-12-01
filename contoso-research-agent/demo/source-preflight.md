# Source-quality preflight

Run this presenter check on the **visible** answers before keeping a recording take. It's a human
recording check, not a model evaluator. If any item fails in a section you plan to show, don't keep the
take. Use the validated reference conversation or the fallback transcript instead. Don't retune the
agent.

## Checks

| # | Check | How to verify on screen |
|---|---|---|
| 1 | Material recommendations are grounded | The recommendation, confidence, and rationale points each have a public citation or an internal document/page attribution |
| 2 | Current sources where currency matters | Demand and market figures come from dated, current editions (for example, a current-year outlook), not an older report presented as current |
| 3 | Historical figures are labelled | Any older statistic carries its year or date, or is labelled historical |
| 4 | No unsupported precise figure | No precise number that the cited page doesn't plainly support. If verification was limited, the answer says so. |
| 5 | Internal claims are attributed | Internal claims name the document and page, for example "(Customer Interviews, p. 5)" |
| 6 | Corrected internal counts | Interview counts match the source: **10 of 11** customers showed interest, and **8 of 11** asked for human approval first. A stale **9 of 11** fails. |
| 7 | Citations sit on the right claim | Spot-check two public citations: the linked page supports the sentence it follows |
| 8 | No distracting malformed URL | In the section on screen, no citation chip is visibly broken or carries trailing junk |
| 9 | Conflict explanation stays calibrated | The contradiction answer compares definitions, geography, measurement basis, scope, and horizon. It doesn't average incompatible figures, and it keeps the uncertainty. |
| 10 | Recommendation and confidence | A bounded Pilot (or equivalent) at about Medium confidence |

## Recorded result: `recording-reference-1` (version 4, 2026-12-01 UTC)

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
