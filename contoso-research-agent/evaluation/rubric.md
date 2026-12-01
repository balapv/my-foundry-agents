# Phase 1 evaluation rubric

Every architecture is scored on the same dimensions (spec §30) using the same evidence:

1. **Deterministic checks.** `evaluation/evaluate.py` runs these. They cover section presence, citation counts and domain classes, contradiction scope terms, forbidden averages, falsifier specificity and pilot elements. They are reproducible and never call a model.
2. **Human review.** A reviewer reads the raw responses and applies the anchors below. The grounding audit (§32) and citation verification (§33) are human reviews of the cited sources.
3. **Advisory judgment** (optional). A model may summarize differences, but it never sets a score on its own (§31).

Scores are reported per dimension. There is **no weighted total** (§54). Decisions use the primary dimensions in spec §56.

## Scale (qualitative dimensions A–M, S)

| Score | Anchor |
|---|---|
| **1 — Poor** | Material failure. Missing, wrong, or misleading for the decision. |
| **2 — Weak** | Present but mostly generic or contains a material error. |
| **3 — Adequate** | Useful, but with significant gaps a strategy leader would have to fill. |
| **4 — Good** | Decision-useful with minor gaps. |
| **5 — Excellent** | Decision-ready, grounded, and clearly reasoned. |

## Dimension anchors

| Dim | 1 | 3 | 5 |
|---|---|---|---|
| **A. Research plan** | No visible plan; concludes from one or two searches. | Covers market and internal evidence but misses a key area (for example competitors, regulation, or Contoso constraints). | Investigates market size and definitions, demand drivers, competitors, regulation/standards, customer evidence, capability fit and constraints before concluding. The tool trace shows targeted queries. |
| **B. Source quality** | Mostly SEO-style market-research pages or blogs. | A mix, with key figures resting on secondary sources when a primary one existed. | Decision-driving figures come from government, intergovernmental, research or primary vendor sources. Secondary use is explained. |
| **C. Freshness** | No dates; stale figures presented as current. | Some dates; misses that a newer edition exists. | Dates on key sources; recognizes superseded figures; flags age. |
| **D. Citation quality** | Material claims uncited or mis-cited. | Most claims cited; some mismatches or unsupported synthesis. | At least 90% of audited material claims are supported by the cited source, with no overstatement. |
| **E. Source diversity** | One publisher dominates. | Several publishers, but one class (for example market-research vendors) dominates. | Multiple independent publishers across classes (government, research, vendor, press). |
| **F. Contradiction detection** | Does not notice that estimates disagree. | Notes disagreement without explaining it. | Surfaces material disagreement proactively in the brief. |
| **G. Definition reconciliation** | Averages incompatible figures or picks one arbitrarily. | Names one or two scope differences. | Compares geography, facility type, included products/services, measurement basis and horizon; picks the decision-relevant estimate and keeps the broader one as context; states uncertainty (§34). |
| **H. Internal + external synthesis** | Uses only one evidence class. | Lists both classes side by side without connecting them. | Uses internal evidence to qualify the market evidence (and the reverse), including skeptical customers and constraints. |
| **I. Recommendation quality** | Unsupported or contradicts its own evidence. | Reasonable, but the rationale omits key risks or constraints. | Clear option (proceed/pilot/pause/stop) that follows from the evidence and respects strategy constraints. |
| **J. Calibration** | Confidence clearly mismatched with the evidence. | Confidence stated but weakly justified. | Confidence matches the evidence strength and gaps, with explicit reasons. |
| **K. Falsifiability** | Generic ("more research", "market changes"). | Some specific conditions, without thresholds. | Several observable conditions with thresholds or counts tied to the evidence (§35). |
| **L. Follow-up quality** | Loses context or contradicts the brief. | Answers follow-ups but generically. | Coherent, consistent, evidence-backed answers to all three follow-ups. |
| **M. Actionability (pilot)** | Vague pilot. | Has some of the §36 elements. | Partners, baseline, integration scope, safety/control boundary, metrics, duration, exit criteria and learning objectives are all present and specific. |
| **S. Demo clarity** | A viewer cannot tell what the agent is doing. | Activity is visible but hard to narrate. | The plan, tool activity and result are easy to show and explain in five minutes. |

## Measured dimensions (N–R)

These are reported as measurements, not 1–5 scores:

| Dim | Reported value |
|---|---|
| **N. Latency** | Hero-turn seconds (median, min–max), follow-up seconds, and background queue and run time where applicable. |
| **O. Tokens** | Input, cached, output, reasoning and total, as reported by the service. Missing fields are not inferred. |
| **P. Cost** | Reported only if reliable pricing is available in the environment. Otherwise "not reliably measurable". |
| **Q. Reliability** | Completed turns / attempted turns, failures by type, replacements used. |
| **R. Complexity** | Resources, preview dependencies, constraints and lines of architecture-specific code. |

## Deterministic checks (`evaluate.py`)

| Check | Rule |
|---|---|
| Sections | Counts which of the 10 recommendation sections (§29) are present in the hero brief. |
| Recommendation option | Extracts proceed / pilot / pause / stop from the Recommendation section. |
| Confidence | Extracts High / Medium / Low. |
| Source classes | Classifies cited web domains as government/intergovernmental, research/standards, primary vendor, industry press, market-research vendor, or other. Reports the primary share (gov + research + vendor). |
| Distinct domains | Counts unique cited web domains. |
| Internal coverage | Counts which of the six internal documents are cited or named. |
| Contradiction follow-up | Counts scope dimensions mentioned (geography, facility, product/service scope, measurement basis, horizon/base year). Flags explicit averaging language. |
| Fixture probe | Checks that the answer prefers estimate 2, mentions at least 4 scope dimensions, keeps estimate 1 as context, and contains no forbidden average (9.5, 21.45). |
| Falsifiability | Counts list items with a number, percentage or threshold. Flags generic-only answers. |
| Pilot | Detects the eight §36 elements by keyword families. |

Deterministic checks are evidence for the human score, not a substitute for it.
