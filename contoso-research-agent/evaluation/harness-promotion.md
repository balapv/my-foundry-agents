# Architecture B promotion pass: Copilot harness recording candidate

This pass asks whether Architecture B (Foundry prompt agent + Microsoft Copilot harness + reusable Research
Skill + Web Search + File Search) meets the research-quality bar of the frozen Architecture A v4 baseline
(tag `research-agent-v1`) and can become the **recorded** demo architecture. It does not change the Phase 1
bake-off result: A won on efficiency and stays the validated baseline and fallback.

Raw outputs stay git-ignored (`evaluation/results/harness/`, `evaluation/raw/harness/`). This summary has no
runtime IDs.

## Identities

| | Architecture A control (frozen) | Architecture B candidate |
|---|---|---|
| Agent | `contoso-research-agent` | `contoso-research-harness` |
| Version | 4 | 2 (pinned after validation) |
| Model | `gpt-6.1-sol` | `gpt-6.1-sol` |
| Harness | none | `microsoft_copilot_preview` (Copilot built-ins disabled) |
| Tools | Web Search, File Search | Web Search, File Search, Copilot toolset (skill loader) |
| Skill | none | `strategy-research` v2 |
| Instructions SHA-256 | `3c0a932c3155e33c87ebcc782d70edcfc68414a75f8c99832fe8ef496ab8c79d` | `bb1afdd065c575ea7ce1cd415f121b195b58f395c8d12d873c5032fda9a479b0` |
| Skill SHA-256 | n/a | `6023f3bad79edc386f019b10ee3a930dab04923026ff1ea755f2b3f7c9b25f80` |
| Internal evidence | six approved PDFs | the same six approved PDFs, own vector store |

The committed identity is `agents/harness/candidate.json`.

## What changed from the preserved Phase 1 Architecture B

- **Stale asset found:** the Phase 1 B vector store held the pre-correction PDFs. The candidate uses a new
  store built from the six approved PDFs. `--verify` checks the served store against the approved files.
- **Research Skill v2 (generic):** adds the v4 source-quality standards as method: freshness and historical
  dating, newer-source supersession, specific-source citation (not home/search/topic/listing pages), verified
  precision, and internal page attribution. No domain, publisher or figure is named. v1 is kept in
  `skills/research/history/`.
- **Harness instructions v2:** a short role, scope and output contract. Method lives in the Skill to avoid
  duplication; the v4 rules are not copied into the instructions. v1 is kept in `agents/harness/history/`.
- **Harness/tool configuration:** unchanged pattern (prompt agent + `MicrosoftCopilotHarness` + skill
  reference + Web Search + File Search). `create_agent.py` adds `--candidate`, `--pin` and `--verify`.
- **Runner:** `run_research.py --candidate` and a per-turn `harnessTrace` (skill call, plan-before-search,
  served agent/version). It remains a plain client: one conversation and one response per turn.

## Run

One sequential conversation (`promo-hero-1`): the hero question, then the three follow-ups. No replacement run
was needed. All four turns were served by `contoso-research-harness` version 2 with the harness enabled.

| Turn | Latency | Total tokens | Web Search | File Search | Skill load |
|---|---|---|---|---|---|
| Hero | 151.2 s | 76,250 (3,387 output) | 7 | 1 | yes, first item |
| Contradiction | 25.5 s | 80,222 | 0 | 0 | yes |
| Falsifiability | 27.5 s | 88,581 | 0 | 0 | yes |
| Pilot | 90.1 s | 150,978 | 1 | 0 | yes |
| **Conversation** | **294.3 s** | **396,031** | | | |

## Quality gates

| Gate | Result |
|---|---|
| Plan before substantive research | Pass: skill load, then a three-sentence plan message, then searches |
| Public/current evidence | Pass: IEA WEO 2026, LBNL 2024 report, Siemens, Phaidra (Mar 2026), DOE FEMP M&V |
| Internal evidence | Pass: all six documents, 13 hero page attributions (34 across the conversation), no invalid pages |
| Recommendation | Pilot: capped, advisory-first incubation with two customers |
| Confidence | Medium, with stated reasons |
| Historical statistics | Pass: LBNL 176 TWh labelled 2023 estimate; projections labelled with year and scenario |
| Unsupported precision | None material |
| Stale "9 of 11" | Absent; the corrected count is used |
| Misplaced citations | None found in the audit |
| Generic landing pages | None used as material support |
| Contradiction | Pass |
| Falsifiability | Pass |
| Pilot design | Pass |

## Citation audit (8+ material claims)

| Claim | Source | Verdict |
|---|---|---|
| Global data-center electricity ~1,000 TWh by 2030 (STEPS) | IEA WEO 2026 overview | Supported (site returned 403 to direct fetch; corroborated) |
| US 176 TWh in 2023 (historical) | LBNL Dec 2024 report | Supported, dated correctly |
| US 325-580 TWh projected for 2028 | LBNL Dec 2024 report | Supported |
| Siemens ~40% cooling-energy reduction across 500+ installations | Siemens product page | Supported; correctly called vendor-reported and undated |
| 75-80% thermal-overshoot reduction | Phaidra blog, 16 Mar 2026 | Supported; characterised as overshoot, not energy |
| Breeze pilot 8-14% savings, short baseline | Project Breeze Retrospective pp. 1-2 | Supported |
| Integration took seven weeks; equipment-status near-miss | Project Breeze Retrospective | Supported |
| Customer interest count (corrected figure) | Customer Interviews | Supported |
| No approved budgets in CRM signals | Sales and Customer Signals p. 2 | Supported |
| Stage gate: two independent customers, repeatable delivery, tested pricing | Strategy Constraints p. 1 | Supported |
| Second-site integration effort | Implementation Lessons p. 1 | Supported |
| FEMP Option B M&V method | DOE FEMP M&V Guide 5.0 and data-center addendum | Supported |

Minor defect: one page reference for a customer site size is slightly imprecise. A combined citation on the
same sentence still covers it.

## Platform observations (ownership: harness platform, not the candidate)

- **Inline source markers.** The harness emits `【source:…】` markers in raw response text. They appear in
  every Phase 1 and promotion harness run and in no Architecture A run, so they are harness output rather
  than a v2 regression. They are not URLs. Most follow internal attributions and are not covered by URL
  annotations. The evaluation text normalization strips them. **Whether the Foundry portal playground renders
  or hides them is unverified**; check it in the recording dry-run before recording.
- **Plan annotation.** In the hero turn, one URL annotation spans the whole plan preamble. This is cosmetic.

## A vs B

| Dimension | Architecture A control | Architecture B candidate |
|---|---|---|
| Recommendation | Pilot | Pilot |
| Confidence | Medium | Medium |
| Plan-first | Yes (45-word plan) | Yes (skill load, then 3-sentence plan) |
| Public evidence | IEA, LBNL, Uptime, DeepMind, UAE ministry | IEA WEO 2026, LBNL, Siemens, Phaidra, DOE FEMP |
| Internal evidence | 6 docs | 6 docs |
| Internal attribution (hero) | 21 | 13 (34 across conversation) |
| Contradiction handling | Pass | Pass |
| Falsifiability | Pass | Pass |
| Pilot design | Pass | Pass |
| Citation quality | v4 bar met | v4 bar met; raw harness markers (rendering unverified) |
| Hero latency | 73.0 s | 151.2 s (about 2.1x) |
| Conversation latency | 194.2 s | 294.3 s (about 1.5x) |
| Hero tokens | 51,812 | 76,250 (about 1.5x) |
| Conversation tokens | 298,742 | 396,031 (about 1.3x) |
| Tool activity (hero) | 4 web + 1 file | skill + 7 web + 1 file |

B is slower and uses more tokens. It is not shown to be more accurate, and no causal claim is made that the
Skill improved quality.

## Decision

Architecture A remains the more efficient validated baseline from the original bake-off. Architecture B is
eligible to become the recorded Research demo architecture as a deliberate product-demonstration choice because
it demonstrates the Microsoft Copilot harness and reusable Research Skill while preserving the research-quality
bar established by Architecture A.

Before recording (finalization pass): confirm in the portal playground how harness source markers render, and
budget for the longer hero latency.
