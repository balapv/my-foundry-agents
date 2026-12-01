# Phase 1 architecture bake-off — summary

Status: **RESEARCH ARCHITECTURE SELECTED — Architecture A (basic Foundry prompt agent + Web Search + File Search)**

Machine-readable results are written to `evaluation/results/` (Git-ignored): one JSON file per run,
`evaluation.json` (deterministic checks), `comparison.json` (aggregates) and `feasibility.json`.
Human judgements are in `evaluation/human-scores.json` and use the anchors in `evaluation/rubric.md`.
No weighted total is computed anywhere; each dimension is reported on its own.

All three architectures used the same model deployment (gpt-6.1-sol), the same hero prompt and
follow-ups, the same six byte-identical internal evidence PDFs (separate vector stores) and the same
recommendation format. Runs were made on 29–30 November 2026.

## Comparison table (§54)

Human scores are 1–5 (rubric anchors). Measured values are medians over completed hero runs.

| Dimension | Basic (A) | Harness (B) | Deep Research (C, benchmark) |
|---|---:|---:|---:|
| Research plan | 3 — no visible plan (A's prompt did not ask for one); one-line instruction fixes it (diagnostic) | 4 — skill-driven plan preamble every turn | 4 — plan preamble every turn |
| Source quality | 4 — primary share 0.80 / 0.86 / 0.80 | 4 — primary share 0.60 / 0.67 / 0.83 | 5 — primary share 0.88 / 0.71 / 0.75 |
| Freshness | 4 — current IEA, LBL 2026, Uptime 2026; one undated vendor brochure | 3 — one run anchored on Dec-2024 LBL (self-corrected at follow-up) | 5 — current editions, notes report edition changes |
| Citation quality | 3 — web citations accurate; internal claims attributed by section, not per claim | 4 — inline PDF + page attributions, file_citation annotations | 3 — web accurate; internal claims attributed by section |
| Contradiction handling | 4 — scope dims 5 / 5 / 4; fixture pass; no averaging | 4 — scope dims 5 / 5 / 5; fixture pass; no averaging | 5 — scope dims 5 / 5; fixture pass; deepest dollar-market reconciliation |
| Internal/public synthesis | 4 — 6/6 internal docs every run | 4 — 6/6 every run | 5 — 6, 6 (5 in failed original) |
| Recommendation | 5 — Pilot / Medium, 3 of 3 | 5 — Pilot / Medium, 3 of 3 | 5 — Pilot / Medium, 2 of 2 |
| Falsifiability | 5 — 10–11 conditions, 3–6 specific | 4 — 6–7 conditions, 3–4 specific | 5 — 10–11 conditions, 6 specific |
| Pilot design | 4 — 6–7 of 8 elements | 4 — 7 of 8 elements | 4 — 6 and 8 of 8 elements |
| Latency (hero) | **98.3 s** (87.6–106.2) | 190.7 s (163.9–205.6) | 214.4 s (205.0–267.4) |
| Latency (follow-ups) | **49.2 s** (29.4–84.1) | 80.2 s (40.7–135.0) | 88.2 s (76.0–202.4) |
| Tokens (hero total) | **70.4k** | 122.4k (≈60% cached) | 104.0k |
| Tokens (4-turn conversation) | **~425k** | ~781k | ~584k |
| Cost | not reliably measurable; token ratio ≈1.0 | ≈1.8× A (conversation tokens) | ≈1.4× A |
| Reliability | 17/18 turns; 1 failure (429, self-inflicted concurrency); 100% serialized | 16/16 turns | 10/12 turns; 2 failures (429, concurrency); 100% serialized |
| Complexity | Lowest — saved agent, 2 GA tools | Highest — preview harness, skill upload, toolset, parameter restrictions | Medium — no saved agent, background polling, response chaining |
| Recording clarity | 3 — fastest; plan must be narrated or added by instruction | 4 — visible plan, but ~3 min heroes | 2 — 3.5–4.5 min heroes, 3+ min pilot turn, no conversation object |

## Hero runs

| Arch | Run | Hero | Contradiction | Falsifiability | Pilot | Outcome |
|---|---|---:|---:|---:|---:|---|
| A | hero-1 | 94.7 s | 46.8 s | 34.8 s | 84.1 s | Pilot / Medium |
| A | hero-2 | 101.9 s | **failed (429)** | — | — | Pilot / Medium; preserved, replaced |
| A | hero-2-replacement | 87.6 s | 49.2 s | 29.4 s | 73.2 s | Pilot / Medium |
| A | hero-3 | 106.2 s | 49.9 s | 33.5 s | 74.5 s | Pilot / Medium |
| B | hero-1 | 205.6 s | 135.0 s | 40.7 s | 116.9 s | Pilot / Medium |
| B | hero-2 | 190.7 s | 63.8 s | 80.2 s | 130.6 s | Pilot / Medium ("Low for scale") |
| B | hero-3 | 163.9 s | 53.2 s | 51.1 s | 104.2 s | Pilot / Medium |
| C | hero-1 | 214.4 s | **failed (429)** | — | — | Pilot / Medium; preserved, replaced |
| C | hero-1-replacement | 267.4 s | 88.5 s | 87.8 s | 202.4 s | Pilot / Medium |
| C | hero-2 | **failed (429)** | — | — | — | preserved, replaced |
| C | hero-2-replacement | 205.0 s | 87.1 s | 76.0 s | 197.9 s | Pilot / Medium |

All three failures were token-rate 429s caused by running the A, B and C harnesses concurrently against
one shared deployment. Every run made after serialization succeeded. This is a test-harness confounder,
not evidence against any architecture.

## Contradiction challenge

- **A** reconciled IEA global (~950 TWh by 2030), an IEA U.S. figure (426 TWh, not verifiable — IEA pages
  returned 403) and LBL U.S. (649 TWh, 521–843 range) by geography, measurement basis and method; stated
  that scenario ranges are not confidence intervals; refused to average. It did not address dollar-market
  reports because its hero cited none.
- **B** hero-1 compared three dollar-market reports, caught a forecast-horizon confound and corrected its own
  stale December-2024 LBL citation. Hero-2/3 matched A's energy-forecast reconciliation; hero-3 also
  reconciled the internal 8% vs 14% pilot savings estimates and refused an "11% midpoint".
- **C** compared Grand View Research and MarketsandMarkets cooling-market figures for the same year and
  geography, noted that horizon cannot explain the gap, and declined to claim scope fully reconciles them;
  the replacement run compared Grand View with Mordor Intelligence including an edition change. Deepest.
- **Fixture probe (controlled):** all three preferred Estimate 2, kept Estimate 1 as context, compared all
  five scope dimensions and averaged nothing. The deterministic "possible blind average" flag fired on two
  turns (B hero-3, C hero-2-replacement); both were manually confirmed false positives (explicit refusals).

## Grounded-claim audit

At least 8 material claims per architecture were checked against the cited web page or internal source.

| | A | B | C |
|---|---|---|---|
| Web claims verified | LBL 2026 649 TWh; IEA 485→950 TWh; Uptime PUE 1.52; DeepMind up to 40% (2016, labelled historical); Phaidra 2026 | IEA ~1,000 TWh; Grand View; BRC $12.39B→$18.82B; Aligned/Phaidra 2026; Equinix 2026 | Grand View $19.0B/$22.0B→$64.3B; IEA; Uptime; DeepMind; Equinix |
| Unverified | IEA U.S. 426 TWh (403) | second BRC listing at $22.81B (B itself flagged it) | MarketsandMarkets $13.24B→$32.38B by 2032 vs page showing $13.23B→$37.62B by 2033 (likely different edition) |
| Stale/weak | undated Schneider brochure (hero-3) | Dec-2024 LBL in hero-1 | none material |
| Internal claims | all sampled correct | all sampled correct | all sampled correct |
| Overstatement | repeated corpus "9 of 11" summary line | repeated "9 of 11" | caught the 9-vs-10 inconsistency |

Support rate on sampled material claims: A 7/8 verified + 1 unverifiable; B 7/8 + 1 flagged-by-agent;
C 7/8 + 1 edition mismatch. No fabricated sources were found.

**Corpus defect (Phase 2 fix, deliberately not changed during Phase 1):** `customer-interviews.md` says
"9 of 11" customers were interested while its own table supports 10.

## Ablations (A and B)

| Ablation | A | B |
|---|---|---|
| No internal evidence | 81.3 s, 6 searches; Pilot / **Low**, explicitly provisional | 185.1 s, 10 searches; Pilot / Medium-for-pilot, Low-for-scale, provisional |
| No live web | 48.5 s; Pilot / Medium; public figures from memory, flagged as dated/unverified; 13 file citations | 62.1 s; Pilot / Medium-for-pilot, Low-for-scale; refused to state market figures, named the gap |

Internal evidence drives specificity and confidence (A's confidence drops a level without it); web evidence
drives freshness and market context. A's calibration response to missing internal evidence was the
clearest of the two.

## Research Skill generality

`skills/research/SKILL.md` contains no domain terms (tested). The unrelated industrial-water mini-scenario
ran on B (205.6 s, skill loaded, "proceed with bounded investigation") and A (72.6 s); both found
domain-appropriate public sources (DOE/FEMP, UNESCO, EPA, WRI, vendors) and flagged the internal evidence
as only adjacent.

## Recording feasibility (no custom job system)

| Capability | A | B | C |
|---|---|---|---|
| Retrieve completed result later | yes | yes | yes |
| Associated with a conversation | yes (Foundry conversation) | yes | no conversation object; `previous_response_id` chain |
| Follow-up after retrieval | yes | yes (skill reloads) | yes |
| Background mode | yes (queued → completed) | yes (in_progress → completed) | yes (observed in real runs: queued → in_progress 10.6 s → completed 211.2 s) |
| Foundry observability | agent, tool (web/file search) and model spans in Application Insights | same, plus skill and harness spans | no agent spans (raw Responses) |

## Post-hoc diagnostics (not scored)

Two single-run (n=1) diagnostics used a temporary copy of A's agent with one or two extra instruction
lines; the temporary agents were deleted afterwards and no repository file was changed.

1. **Inline internal citations:** adding one line asking for the internal file name in parentheses made A
   name all six PDFs inline (75.0 s). Still zero `file_citation` annotations when web and file tools are both
   attached — an observed platform behavior for A and C.
2. **Visible plan + inline citations:** adding a second line asking for a 2–4 sentence research plan
   produced a visible plan preamble, 22 per-claim inline internal attributions (3 spot-checked, all correct),
   Pilot / Medium, in 92.4 s.

These show that B's two observed advantages over A (visible plan, per-claim internal citations) come from
prompt content, not from capabilities that only the harness provides.

## Decision

**Architecture A is selected.** Under §55, B had to materially improve planning, authoritative-source
selection, contradiction reconciliation, synthesis and recommendation quality. It improved planning and
internal-citation format (both reproducible in A with two instruction lines), was at parity on
contradiction handling, synthesis and recommendation, and was weaker on primary-source share and freshness
— at ~2× hero latency, ~1.8× conversation tokens and a preview runtime with parameter restrictions.
C produced the deepest market reconciliation and best freshness, but did not materially outperform on the
decision itself (identical recommendation and confidence), lacks per-claim internal citations, has no
conversation object, takes 3.5–4.5 minutes per hero and does not exercise Foundry Agents. C is retained as
a benchmark.

Caveats: n=3/3/2 hero runs; A's improvements are validated by n=1 diagnostics; cost is token-ratio only.
