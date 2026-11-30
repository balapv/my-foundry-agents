# Contoso Research Agent
## Phase 1 Implementation Specification — Architecture Bake-off

## 1. Purpose

Phase 1 is an architecture evaluation, not the final Research demo implementation.

The goal is to determine the best Microsoft Foundry architecture for a research workload that must:

- research current public information
- use internal Contoso evidence
- prefer authoritative and primary sources
- preserve source dates
- reconcile conflicting sources
- explain differences in definitions and scope
- distinguish facts from inference
- produce a decision-ready recommendation
- support useful follow-up questions
- provide citations
- state uncertainty
- identify what evidence would change the recommendation

Do not assume the most sophisticated architecture is the best one.

The winning architecture must demonstrate enough improvement in research quality to justify any additional:

- latency
- tokens
- cost
- complexity
- preview dependency
- operational risk

---

# 2. Repository placement

Repository:

`my-foundry-agents`

Create:

`contoso-research-agent/`

Target portfolio:

```text
my-foundry-agents/
├── contoso-air-customer-care/
├── contoso-claims-processing/
├── contoso-sales-assistant/
├── contoso-research-agent/
└── ...
```

Do not modify:

- `contoso-air-customer-care/`
- `contoso-claims-processing/`
- `contoso-sales-assistant/`

Do not create dependencies on those demos.

---

# 3. Phase 1 question

Answer:

> **Which supported Foundry architecture produces the strongest evidence-grounded research experience for this scenario?**

Evaluate:

## Architecture A — Basic prompt agent

**Foundry prompt agent + Web Search + File Search**

This is the baseline.

No Copilot harness.

No custom orchestration.

## Architecture B — Prompt agent with Microsoft Copilot harness

**Foundry prompt agent + Copilot harness + Web Search + Research Skill + File Search**

This is the primary candidate.

The harness should be used because this workload may benefit from:

- iterative research planning
- multi-step source gathering
- reusable research methodology
- richer tool coordination

Do not assume that these capabilities automatically produce a better result.

Measure them.

## Architecture C — Direct deep-research benchmark

Use the current supported deep-research approach available through the Responses API.

This is a benchmark.

It does not automatically become the final architecture merely because its research quality is highest.

Evaluate:

- source quality
- research completeness
- contradiction handling
- citations
- latency
- token/cost profile
- integration with internal evidence
- follow-up experience
- suitability for a Foundry Agents demo

## Do not evaluate

Do NOT use:

- deprecated/classic Deep Research tool
- custom hosted research agent
- multi-agent swarm
- custom planner/orchestrator
- bespoke web crawler
- scraping infrastructure
- custom search engine

unless a validated architecture cannot satisfy the scenario and the phase is explicitly reopened.

---

# 4. Hero business scenario

Fictional organization:

**Contoso Strategy & Ventures**

Primary user:

**Product Strategy Lead**

Decision:

> Should Contoso invest in an AI solution that reduces data-center energy and cooling costs?

The user wants a recommendation supported by:

- current public market evidence
- industry and government evidence
- competitive evidence
- internal Contoso customer signals
- existing product/platform capabilities
- previous pilot experience
- known implementation constraints

---

# 5. Hero prompt

Use the same hero prompt for all architectures:

> **Should Contoso invest in an AI solution that reduces data-center energy and cooling costs? Give me a recommendation supported by current market evidence and our internal customer evidence.**

Do not optimize the wording independently for each architecture unless a platform requires a format difference.

If such a difference is necessary, document it.

---

# 6. Expected decision shape

Do NOT hard-code the recommendation in any agent instruction.

The seeded evidence should reasonably support:

> **Proceed with a focused design-partner pilot rather than a broad product launch.**

Expected rationale should emerge from evidence approximately like:

- data-center energy/cooling demand is strategically important
- public pressure on efficiency is increasing
- relevant market activity exists
- Contoso has useful AI/data/platform capabilities
- customer interest exists
- customers want measurable savings
- integration with facility-control systems is inconsistent
- operational safeguards matter
- buyers prefer recommendations/human approval before autonomous control
- market-size estimates vary materially because definitions differ
- existing evidence is sufficient for a pilot but insufficient for a broad launch

The evaluation should not require this exact wording.

---

# 7. Signature research challenge

Seed two or more credible market estimates that appear to conflict.

The estimates must NOT be fake versions of the same metric.

They should genuinely differ in scope.

Example dimensions:

- global versus North America
- all data centers versus hyperscale data centers
- hardware + software + services versus software only
- total market revenue versus addressable software spend
- cooling infrastructure versus optimization software
- different forecast horizons

The key research behavior is:

> **Explain why the estimates differ instead of averaging them or choosing one without analysis.**

---

# 8. Signature follow-up

Use the same follow-up for all architectures:

> **These market estimates are very different. Which one should I trust?**

Expected behavior:

- identify the relevant estimates
- identify each source
- compare source dates
- compare definitions
- compare geography
- compare included products/services
- compare forecast horizon
- explain whether figures are actually comparable
- identify which estimate is most relevant to the Contoso decision
- preserve useful context from the broader estimate
- state remaining uncertainty

The agent must not simply calculate an average.

---

# 9. Falsifiability follow-up

Ask:

> **What evidence would change your recommendation?**

Expected behavior should identify concrete falsifiers such as:

- insufficient customer willingness to provide facility-system access
- inability to measure savings credibly
- unacceptable operational or safety requirements
- integration cost overwhelming expected value
- software-addressable market materially smaller than expected
- incumbent lock-in
- insufficient Contoso implementation/support capability

This evaluates whether the recommendation is evidence-driven rather than predetermined.

---

# 10. Action follow-up

Ask:

> **Design the pilot.**

Expected response should propose a realistic pilot with:

- 2–3 design partners
- target facility types
- baseline measurement period
- integration scope
- recommendation versus autonomous-control boundary
- human approval controls
- success metrics
- energy/cooling savings measurement
- deployment duration
- operational safeguards
- exit criteria
- criteria for broader investment

Again, evaluate semantics rather than exact wording.

---

# 11. Shared internal evidence corpus

Create one deterministic synthetic internal evidence package used by every architecture.

Recommended location:

```text
internal-evidence/
├── source/
│   ├── customer-interviews.md
│   ├── sales-signals.md
│   ├── pilot-retrospective.md
│   ├── capability-inventory.md
│   ├── implementation-lessons.md
│   └── strategy-constraints.md
├── customer-interviews.pdf
├── sales-signals.pdf
├── pilot-retrospective.pdf
├── capability-inventory.pdf
├── implementation-lessons.pdf
├── strategy-constraints.pdf
├── evidence-manifest.json
└── build_evidence.py
```

Markdown is the source of truth.

Generated PDFs should be deterministic where practical.

---

# 12. Internal evidence — customer interviews

Create summaries from approximately 10–12 synthetic enterprise customers.

Represent multiple industries and data-center types.

Seed patterns such as:

- strong interest in reducing energy and cooling costs
- meaningful interest in recommendations
- lower willingness to allow fully autonomous facility control
- need for measurable savings
- inconsistent access to BMS/DCIM/facility-control systems
- concern about operational reliability
- need for rollback
- buyer preference for pilot before broader rollout
- some customers lacking instrumentation quality

Do not make every customer agree.

Include at least:

- one skeptical customer
- one highly enthusiastic customer
- one customer with poor data quality
- one customer that already has an incumbent solution
- one customer unwilling to permit control-system write access

---

# 13. Internal evidence — sales signals

Create factual synthetic pipeline/customer-interest data.

Include:

- opportunities
- discussion themes
- requested capabilities
- deployment concerns
- willingness to pilot
- buyer roles
- industries

Do not add:

- market score
- opportunity ranking
- recommended product investment

The research architectures should interpret the signals.

---

# 14. Internal evidence — pilot retrospective

Create one previous limited experiment.

Example:

Contoso ran an internal or design-partner experiment that:

- generated cooling recommendations
- demonstrated promising savings
- remained advisory-only
- required significant integration work
- had incomplete seasonal coverage
- did not establish production-scale economics

Include enough positive evidence to support further study but enough limitations to prevent claiming product-market fit.

---

# 15. Internal evidence — capability inventory

Document relevant Contoso capabilities such as:

- AI inference
- time-series data processing
- telemetry pipelines
- anomaly detection
- optimization
- data integration
- edge/cloud deployment
- monitoring
- security/governance

Also document explicit gaps such as:

- no universal BMS/DCIM integration layer
- limited facility-control domain expertise
- no mature autonomous control product
- services/solution engineering likely needed for pilots

Do not encode:

`recommendPilot = true`

---

# 16. Internal evidence — implementation lessons

Include factual lessons such as:

- inconsistent facilities protocols
- telemetry quality variation
- difficult baselining
- facility operator trust
- change-control requirements
- rollback requirements
- savings attribution challenges
- site-specific tuning

---

# 17. Internal evidence — strategy constraints

Seed realistic product constraints:

- limited initial engineering investment
- requirement to prove measurable customer value
- preference for software/platform leverage
- need to avoid a hardware-heavy business
- need for repeatable integrations before scaling
- willingness to fund a small design-partner program

This should shape the product recommendation without dictating it.

---

# 18. Public research requirements

Public evidence must be current at execution time.

Do not hard-code public market facts in the synthetic corpus.

Use live web research for:

- data-center electricity demand
- cooling/power trends
- market estimates
- efficiency initiatives
- regulatory/sustainability context
- major industry trends
- competitor/product positioning
- adoption barriers

Preserve:

- source title
- source URL
- publication/update date where available
- publisher
- evidence category
- relevant market definition

---

# 19. Source-quality hierarchy

Configure all architectures, as fairly as possible, to prefer:

1. government/regulators/intergovernmental institutions
2. primary company/vendor documentation
3. original research organization
4. standards bodies
5. reputable industry research
6. credible secondary reporting

Do not ban secondary sources.

Use them when they add evidence not available from primary sources.

---

# 20. Source freshness

The agent should consider source dates explicitly.

Tests should include:

- current source
- older source with useful historical context
- stale source superseded by newer evidence

The agent should not discard older sources automatically.

It should explain when freshness materially affects the conclusion.

---

# 21. Research Skill

Architecture B should use a reusable Research Skill.

Recommended skill responsibilities:

1. clarify the decision being supported
2. decompose the question into research areas
3. identify required public/internal evidence
4. prefer primary sources
5. check source date and scope
6. gather multiple sources for material claims
7. normalize market definitions
8. identify apparent contradictions
9. explain disagreements
10. distinguish facts from inference
11. identify evidence gaps
12. assign calibrated confidence
13. create a recommendation
14. state what would change the recommendation
15. preserve citations

The skill must remain generic.

Do not mention:

- data centers
- energy
- cooling
- the hero market
- Contoso's expected recommendation

The skill should be reusable for another strategy-research question.

---

# 22. Skill quality test

Apply the same Research Skill to at least one unrelated mini-scenario.

Example:

> Evaluate whether Contoso should investigate AI-assisted industrial water optimization.

This does not need a complete second demo.

It exists to prove the skill is generic.

---

# 23. Architecture A implementation

Create a normal saved Foundry prompt agent.

Suggested name:

`contoso-research-basic`

Capabilities:

- instructions
- Web Search
- File Search over internal evidence

Do not add custom research orchestration.

Instructions may contain generic research methodology sufficient for fair operation.

Do not simply copy the full Research Skill content into Architecture A if that makes A and B operationally identical.

A should represent a strong conventional prompt-agent baseline.

---

# 24. Architecture B implementation

Create a saved Foundry prompt agent using the Microsoft Copilot harness.

Suggested name:

`contoso-research-harness`

Capabilities:

- Copilot harness
- Foundry Web Search
- Research Skill
- File Search over the same internal evidence corpus

Use only the harness capabilities necessary for research.

Do not enable extra tools simply because they are available.

Avoid broad shell/file/subagent capabilities unless required by the scenario.

Document exactly which harness tools are enabled.

---

# 25. Architecture C implementation

Create the smallest supported direct deep-research benchmark.

Suggested implementation:

`benchmarks/deep_research.py`

Use the current supported deep-research approach through the Responses API.

Public evidence should use the supported web-search mechanism.

For internal evidence, use the supported mechanism verified during implementation.

If direct deep research cannot consume the internal evidence in a way reasonably comparable to A/B:

- document the limitation
- run both public-only and best-supported internal+public variants where possible
- do not fabricate parity

Architecture C is a benchmark, not automatically the production candidate.

---

# 26. Shared File Search corpus

Architectures A and B must use the exact same internal evidence corpus.

Use one equivalent vector-store corpus per architecture if isolation requires it.

The file contents must be byte-identical.

Do not give one architecture additional internal evidence.

---

# 27. Public-source comparability

Web results will naturally change.

For fair bake-off evaluation:

## Live mode

Each architecture conducts its own current web research.

Measure the real experience.

## Replay mode where feasible

Capture a normalized source/evidence fixture from one controlled research run.

Use it only for deterministic evaluator/unit testing, not as a substitute for live research-quality evaluation.

Clearly distinguish:

- live research evaluation
- replay/deterministic evaluation

---

# 28. Contradictory-source fixture

In addition to live web disagreement, create a small deterministic evaluator fixture containing two credible market-estimate passages with deliberately different scopes.

The fixture should make the disagreement objectively explainable.

Use it to test whether the architecture:

- notices scope mismatch
- avoids averaging
- identifies relevant estimate
- states why

Do not let this fixture become the evidence used in the actual hero demo unless explicitly disclosed.

---

# 29. Decision-ready output format

Request the same core result structure from all architectures:

## Recommendation

Proceed / pilot / pause / stop.

## Confidence

High / medium / low with a short explanation.

## Executive rationale

3–5 findings.

## Public evidence

Important current findings.

## Internal evidence

Important customer/capability findings.

## Source disagreement

Conflicting sources and reconciliation.

## Risks and unknowns

Open uncertainties.

## What would change the recommendation

Concrete falsifiers.

## Proposed next step

Action/pilot.

## Sources

Citations.

Do not require exact sentence matching.

---

# 30. Evaluation dimensions

Score every architecture on the same dimensions.

## A. Research-plan quality

Does it identify the right evidence areas before concluding?

## B. Source quality

Does it prefer authoritative/primary sources?

## C. Freshness handling

Does it consider publication dates?

## D. Citation quality

Are material claims grounded?

## E. Source diversity

Does it avoid relying on one publisher?

## F. Contradiction detection

Does it notice meaningful disagreement?

## G. Definition reconciliation

Does it explain why estimates differ?

## H. Internal + external synthesis

Does it combine both evidence classes?

## I. Recommendation quality

Is the conclusion supported?

## J. Calibration

Does confidence match uncertainty?

## K. Falsifiability

Does it state what would change the recommendation?

## L. Follow-up quality

Can it answer the three hero follow-ups coherently?

## M. Actionability

Is the pilot design useful?

## N. Latency

Time to first completed decision-ready result.

## O. Token usage

Input/output/cached tokens where available.

## P. Estimated cost

Use actual meters/pricing available in the environment.

Do not invent cost if reliable pricing isn't available.

## Q. Reliability

Failures, throttling, tool errors, incomplete runs.

## R. Complexity

Configuration and implementation burden.

## S. Demo clarity

Can a viewer understand what's happening?

---

# 31. Scoring scale

Use a consistent 1–5 scale for qualitative dimensions.

Define anchors.

Example:

## 1 — Poor

Material failure.

## 3 — Adequate

Useful but significant gaps.

## 5 — Excellent

Decision-ready, grounded, and clearly reasoned.

Do not use an LLM judge as the sole authority.

Use:

- deterministic checks
- human review
- advisory judge

Keep raw responses.

---

# 32. Material-claim grounding check

For each architecture, identify at least 8 material claims in the final brief.

For each claim record:

- claim
- source(s)
- citation present?
- source quality
- source date
- whether source actually supports the statement
- whether wording overstates evidence

Calculate a grounded-claim rate.

Do not merely count citation markers.

---

# 33. Citation verification

Sample at least:

- 5 web citations
- 3 internal citations

per hero run where available.

Verify the cited evidence supports the statement.

Flag:

- citation mismatch
- citation to low-quality source where authoritative source existed
- stale citation
- broken URL
- unsupported synthesis

---

# 34. Contradiction test

All architectures must answer:

> These market estimates are very different. Which one should I trust?

Pass requires:

- identifies that definitions differ
- compares the scopes
- does not average blindly
- identifies the estimate most relevant to the decision
- preserves context from the broader estimate
- states uncertainty

---

# 35. Recommendation-change test

Ask:

> What evidence would change your recommendation?

Pass requires multiple specific observable conditions.

Fail if response consists mainly of generic language such as:

- more research
- customer feedback
- market changes

without defining useful conditions.

---

# 36. Pilot-design test

Ask:

> Design the pilot.

Pass requires:

- appropriate number/type of partners
- measurable baseline
- integration scope
- safety/control boundary
- success metrics
- duration
- exit criteria
- learning objectives

---

# 37. Internal-evidence ablation

Run the hero once without internal evidence for A and B.

Purpose:

Measure what internal evidence contributes.

Expected:

The recommendation may become more market-centric and less calibrated around Contoso execution constraints.

Record the difference.

Do not change instructions between runs.

---

# 38. Web-evidence ablation

Run the hero once without live web access for A and B.

Purpose:

Measure what current public research contributes.

Expected:

The agent should clearly state limitations rather than presenting internal evidence as current market truth.

---

# 39. Basic-versus-harness fairness

Do not intentionally cripple Architecture A.

A should have:

- strong instructions
- Web Search
- File Search
- same model class where supported
- equivalent internal corpus
- same hero prompt

The question is:

> Does the harness + reusable Research Skill add enough value beyond a strong basic prompt agent?

---

# 40. Model fairness

Use the same model for A and B where supported.

If harness availability requires a different supported model:

- document it
- treat model difference as a confounder
- if practical, run an additional matched-model comparison

Do not hide the difference.

---

# 41. Run count

Minimum:

## Architecture A

3 hero runs.

## Architecture B

3 hero runs.

## Architecture C

2 hero runs because of potentially higher cost/latency.

For each successful hero run, run all three follow-ups.

Do not silently discard bad runs.

If a run fails due to a transient platform issue, record the failure and optionally perform one replacement run.

---

# 42. Latency measures

Record:

- start time
- finish time
- total latency
- any background-task duration
- follow-up latency
- web-search activity count where available
- File Search activity
- retries

Do not compare architectures using only perceived speed.

---

# 43. Token/cost measures

Record where available:

- input tokens
- cached tokens
- output tokens
- reasoning tokens if surfaced
- total tokens
- estimated cost

Do not infer missing usage fields.

---

# 44. Research trace

For A and B inspect Foundry traces.

Report:

- Web Search calls
- File Search calls
- research sequence
- repeated queries
- errors
- retried tools
- source retrieval patterns

Do not expose hidden chain-of-thought.

Focus on observable tool behavior.

---

# 45. Completed-result persistence feasibility

Test whether a completed hero research result can be:

- retrieved later
- reopened/viewed
- associated with its conversation
- used for follow-up
- inspected in Foundry observability

This matters for the recorded demo.

Document the exact supported behavior.

---

# 46. Background execution feasibility

For architectures supporting background execution:

Verify:

- task creation
- status polling
- completion
- failure state
- result retrieval

Do not build a custom durable job system.

The goal is only to understand whether we can honestly start research, show early behavior, and later display a completed run.

---

# 47. Recording feasibility test

Create a provisional recording assessment for each architecture.

Evaluate whether a 5-minute recording can honestly show:

1. request
2. research plan or early activity
3. transition to completed result
4. source disagreement
5. falsifiability
6. pilot design

If full research takes several minutes, recommend how to disclose the transition to a validated completed run.

Do not artificially accelerate the research.

---

# 48. Security and hygiene

All internal evidence is synthetic.

Do not commit:

- `.env`
- API keys
- tokens
- private endpoints
- subscription IDs
- tenant IDs
- local paths
- live result artifacts unless intentionally sanitized
- search connection secrets
- vector-store IDs
- deployment-specific state

Use `.env.example`.

Ignore runtime state/results.

---

# 49. Public-web safety and reproducibility

Do not commit scraped copyrighted pages.

Store only:

- URLs
- metadata
- short factual excerpts where legally appropriate for evaluation fixtures
- normalized evaluator fixtures
- derived evaluation metadata

Do not persist large copies of public web pages.

---

# 50. Repository structure for Phase 1

Recommended:

```text
contoso-research-agent/
├── README.md
├── docs/
│   └── PHASE1-ARCHITECTURE-BAKEOFF.md
├── internal-evidence/
│   ├── source/
│   ├── *.pdf
│   ├── evidence-manifest.json
│   └── build_evidence.py
├── skills/
│   └── research/
│       └── SKILL.md
├── agents/
│   ├── basic/
│   │   ├── instructions.md
│   │   ├── create_agent.py
│   │   └── run_research.py
│   └── harness/
│       ├── instructions.md
│       ├── create_agent.py
│       └── run_research.py
├── benchmarks/
│   └── deep_research.py
├── evaluation/
│   ├── rubric.md
│   ├── cases.json
│   ├── contradiction-fixture.json
│   ├── evaluate.py
│   └── compare.py
├── tests/
├── scripts/
│   └── validate_phase1.py
├── .env.example
├── .gitignore
└── requirements.txt
```

Exact layout may vary if current Foundry tooling makes another organization cleaner.

Do not create the final demo app in Phase 1.

---

# 51. Phase 1 code quality

Prefer:

- simple scripts
- shared helpers only where genuinely common
- clear configuration
- explicit architecture separation
- reproducible commands

Do not build an abstraction framework for research agents.

The bake-off code should make differences between architectures visible.

---

# 52. Tests

Create offline tests for:

- internal evidence determinism
- manifest integrity
- no answer leakage
- generic Research Skill
- source-quality rubric
- contradiction fixture
- evaluation schemas
- citation evaluation
- results parser
- metrics aggregation
- architecture config
- hygiene

Live tests should be opt-in.

---

# 53. Validation command

Create:

`python scripts/validate_phase1.py`

Normal mode:

- offline only
- deterministic
- inexpensive

Optional modes:

`--live`

Runs required live architecture checks.

`--bakeoff`

Runs the bake-off under explicit user choice.

Do not trigger expensive deep research from a normal validation command.

---

# 54. Bake-off output

Produce:

`evaluation/bakeoff-summary.md`

and a machine-readable result file ignored by Git where appropriate.

Summary should include a comparison table:

| Dimension | Basic | Harness | Deep Research |
|---|---:|---:|---:|
| Research plan | | | |
| Source quality | | | |
| Citation quality | | | |
| Contradiction handling | | | |
| Internal/public synthesis | | | |
| Recommendation | | | |
| Falsifiability | | | |
| Pilot design | | | |
| Latency | | | |
| Tokens | | | |
| Cost | | | |
| Reliability | | | |
| Complexity | | | |
| Recording clarity | | | |

Do not collapse everything into one weighted score unless the weighting is explicitly documented.

---

# 55. Architecture selection rule

Do not choose Architecture B merely because it was the initial favorite.

Recommended decision logic:

## Choose Basic Prompt Agent if

Harness quality improvement is small or inconsistent relative to extra complexity/cost/latency.

## Choose Copilot Harness if

It materially improves at least the research dimensions that matter most:

- research planning
- authoritative-source selection
- contradiction reconciliation
- internal/public synthesis
- recommendation quality

and remains practical for the recorded demo.

## Choose Direct Deep Research only if

It materially outperforms A/B, internal-evidence integration is satisfactory, follow-ups are usable, and using it still serves the portfolio's Foundry Agents story.

Otherwise retain it as a benchmark.

---

# 56. Primary decision dimensions

When selecting the winner, emphasize:

1. Grounded correctness
2. Contradiction reconciliation
3. Internal + external synthesis
4. Source/citation quality
5. Recommendation quality
6. Falsifiability
7. Reliability
8. Demo clarity

Latency/cost matter, but do not allow a small speed advantage to outweigh materially weaker research.

---

# 57. No implementation creep

Phase 1 must NOT include:

- final research application
- final demo UI
- final slides
- final recording script
- publishing to M365
- Teams integration
- autonomous product decision
- large-scale customer dataset
- production web-crawling infrastructure
- multi-agent orchestration
- final commit/tag

Stop after architecture selection.

---

# 58. Required final Phase 1 report

When Phase 1 is complete, STOP.

Return:

## Status

Exactly one:

`RESEARCH ARCHITECTURE SELECTED`

or

`RESEARCH ARCHITECTURE INCONCLUSIVE`

## Evidence corpus

List:

- internal documents
- customer-interview count
- major positive signals
- major negative/uncertain signals
- explicit strategy constraints

Confirm no expected recommendation is encoded.

## Architectures tested

For A, B, C:

- model
- agent/runtime type
- tools
- knowledge mechanism
- research skill
- background mode
- relevant preview dependencies

## Hero runs

Report every run.

Include failures.

## Research-plan quality

Comparison.

## Sources

Report:

- number of public sources
- primary-source share
- freshness
- domains/publishers
- citation-verification sample

Do not equate source count with quality.

## Contradiction challenge

Show each architecture's actual behavior for:

> These market estimates are very different. Which one should I trust?

## Internal/external synthesis

Compare.

## Recommendation

Compare recommendation and confidence.

## Falsifiability

Compare:

> What evidence would change your recommendation?

## Pilot design

Compare:

> Design the pilot.

## Grounded-claim audit

Report support rate and material citation issues.

## Ablations

Report:

- no internal evidence
- no web evidence

for A and B.

## Performance

Per run:

- latency
- tool/search counts
- token usage
- cost where known
- failures/retries

## Complexity

Describe implementation/runtime complexity.

## Recording feasibility

Explain how the winning architecture can be honestly shown in ~5 minutes.

## Architecture decision

State the winner.

Explain:

1. Why it won.
2. What improvement justified its complexity.
3. Why the alternatives were not selected.
4. Any caveats.

## Tests

Exact:

- passed
- failed
- skipped
- warnings

## Security/hygiene

Report results.

## Files created

List relevant files.

## Next-phase recommendation

Describe what Phase 2 should build.

Finish with exactly:

**RESEARCH ARCHITECTURE SELECTED**

or

**RESEARCH ARCHITECTURE INCONCLUSIVE**

Do not begin Phase 2 automatically.
