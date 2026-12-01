# Demo 04 - Contoso Research Agent

## What this demo shows

A Microsoft Foundry prompt agent doing **decision-oriented research**. It combines current public evidence with
synthetic internal enterprise evidence, then answers a real investment question for Contoso Strategy & Ventures:

> Should Contoso invest in an AI solution that reduces data-center energy and cooling costs? Give me a
> recommendation supported by current market evidence and our internal customer evidence.

The agent states a short research plan, then searches and compares sources. It returns a decision-ready brief:
a recommendation (a bounded design-partner **Pilot**), a calibrated confidence (**Medium**), cited public evidence,
internal evidence attributed by document and page, execution constraints, and explicit uncertainty. Follow-ups
reconcile conflicting estimates, state what would change the recommendation, and design the pilot.

## Signature behavior

When credible market estimates disagree, the agent **explains why they differ instead of averaging incompatible
numbers**. It compares market definition, geography, included scope, measurement basis, and forecast horizon.
Then it identifies which framing is relevant to the Contoso decision and keeps the uncertainty visible.

## Final architecture

**Basic Foundry Prompt Agent + Web Search + File Search.**

| | |
|---|---|
| Agent | `contoso-research-agent`, **version 4** (pinned as the selected version) |
| Model | `gpt-6.1-sol` |
| Tools | Web Search (current public evidence) + File Search (six synthetic internal Contoso PDFs) |
| Not used | Copilot harness, hosted agent, subagents, functions, code interpreter, custom orchestration |
| Instructions | [`agents/final/instructions.md`](agents/final/instructions.md): generic research methodology, nothing hero-specific |

![Architecture](demo/assets/architecture.png)

## Why not Copilot harness?

The initial architecture bake-off found that the basic prompt agent matched the harness on decision quality for
this workload while using materially less time and tokens. Median hero latency was 98 s vs 191 s, and hero tokens were about 70k vs 122k. The harness experiment,
with a reusable generic Research Skill, is preserved in this repository as a future variant. See the
specification in [`docs/PHASE1-ARCHITECTURE-BAKEOFF.md`](docs/PHASE1-ARCHITECTURE-BAKEOFF.md) and the results in
[`evaluation/bakeoff-summary.md`](evaluation/bakeoff-summary.md).

## Deep Research benchmark

Direct deep research (the Responses API in background mode with high reasoning, Web Search and File Search) was
evaluated as a **benchmark**, not selected as the primary agent architecture. It's kept in `benchmarks/` for
comparison. The classic Deep Research tool is not used.

## Synthetic data

All internal Contoso evidence is synthetic: customer interviews, sales signals, a prior pilot retrospective, the
capability inventory, implementation lessons, and strategy constraints. It's generated deterministically from
`internal-evidence/source/*.md`. Public evidence comes from live Web Search at run time.

## Recorded demo package

```text
demo/demo-script.md          five-minute recorded flow: live sections, disclosed time jump, pre-run section
demo/slides.md               the two slide specifications
demo/recording-checklist.md  pre-recording checklist
demo/source-preflight.md     presenter source-quality check before keeping a take
demo/fallback-transcript.md  validated previous run, not live (all four turns)
demo/assets/                 architecture.svg/.png and sanitized screenshots of the validated run
```

The hero research takes about 75–100 seconds. The recording starts it live, shows the plan, uses a disclosed
**"~90 seconds later"** cut to the completed result in the same conversation, and runs two follow-ups live. The
pilot design is shown as a disclosed pre-run from the same conversation.

## Final agent

```text
agents/final/instructions.md   generic research methodology + plan-first + internal attribution + source quality
agents/final/create_agent.py   create / --verify / --pin / --delete the saved prompt agent
agents/final/run_research.py   hero conversation (4 turns), generalization cases, contradiction probes
evaluation/phase2-cases.json   hero expectations, B1-B4 generalization, water methodology case, contradiction types
evaluation/phase2.py           advisory evaluation helpers (plan, attribution, classifiers); humans decide quality
scripts/validate_demo.py       readiness check: RESEARCH DEMO READY / RESEARCH DEMO NOT READY
```

```powershell
$env:PYTHONIOENCODING = "utf-8"
.venv\Scripts\python.exe agents\final\create_agent.py            # create the saved agent + vector store
.venv\Scripts\python.exe agents\final\create_agent.py --pin      # select the state version at 100% traffic
.venv\Scripts\python.exe agents\final\create_agent.py --verify   # live configuration check (incl. pinned version)
.venv\Scripts\python.exe agents\final\run_research.py --label final-hero-1 --case hero
.venv\Scripts\python.exe evaluation\phase2.py
.venv\Scripts\python.exe scripts\validate_demo.py [--live] [--smoke]
```

`validate_demo.py` is offline, inexpensive, and deterministic by default. It checks the evidence, corpus,
instructions, demo package, and tests. `--live` checks the saved agent's configuration and pinned version, and
`--smoke` intentionally runs one hero question (no follow-ups). The default command never starts a research task.

## Phase 1 experimental assets (evaluated, not selected)

Architectures B and C, and the Research Skill, are kept for engineering comparison. They were **evaluated in
Phase 1 and not selected** for the primary v1 demo. The harness + skill version is a **potential future variant**;
it is not developed further in Phase 2. C remains a benchmark only and is not part of the user-facing agent.

| | Architecture | Where |
|---|---|---|
| A | Basic Foundry prompt agent + Web Search + File Search (**selected**; Phase 1 version) | `agents/basic/`, final: `agents/final/` |
| B | Prompt agent + Microsoft Copilot harness + Web Search + Research Skill + File Search | `agents/harness/`, `skills/research/` (not selected in the bake-off; potential future variant; see the promotion candidate below) |
| C | Direct deep-research benchmark: Responses API, background mode, high reasoning, Web Search + File Search | `benchmarks/deep_research.py` (benchmark only) |

The classic Deep Research tool is not used. Its `o3-deep-research` model is retired; Architecture C uses the
current guidance of running deep research on the GA Responses API with the latest reasoning model.

Each architecture keeps its own create/run code so that what it actually requires stays visible. Only plumbing
(environment, vector-store upload, response parsing, result files) is shared in `agents/common.py`.

## Copilot harness recording candidate (promotion pass)

Architecture A (v4, tag `research-agent-v1`) remains the frozen, validated baseline and fallback. A separate
promotion pass evaluates whether Architecture B can become the **recorded** demo architecture as a deliberate
product-demonstration choice; it does not change the bake-off result. The candidate is a new version of the
harness agent only. Its committed identity (agent, version, model, harness, tools, skill, hashes; no runtime
IDs) is `agents/harness/candidate.json`; previous B instructions and skill are kept in `history/` folders.
The candidate uses its own vector store built from the six approved PDFs. The Phase 1 B variants keep their
original store and are history only. Results and the A-vs-B comparison are in
`evaluation/harness-promotion.md`. The demo package in `demo/` still describes Architecture A.

```powershell
.venv\Scripts\python.exe agents\harness\create_agent.py --candidate   # new version of the main harness agent
.venv\Scripts\python.exe agents\harness\create_agent.py --pin         # after validation only
.venv\Scripts\python.exe agents\harness\create_agent.py --verify      # live: served candidate matches config
.venv\Scripts\python.exe agents\harness\run_research.py --label promo-hero-1 --candidate
.venv\Scripts\python.exe scripts\validate_demo.py --harness           # offline candidate checks
.venv\Scripts\python.exe scripts\validate_demo.py --harness --live    # + live A and candidate verification
```

## Layout

```text
internal-evidence/   synthetic Contoso evidence: source/*.md -> deterministic PDFs + evidence-manifest.json
skills/research/     generic reusable Research Skill (SKILL.md, name: strategy-research)
agents/final/        final Architecture A agent (v4)
demo/                recorded-demo package (script, slides spec, checklist, preflight, fallback, assets)
agents/basic/        Phase 1 Architecture A instructions, create_agent.py, run_research.py
agents/harness/      Architecture B instructions, create_agent.py, run_research.py
benchmarks/          Architecture C deep_research.py
evaluation/          cases.json, contradiction-fixture.json, rubric.md, evaluate.py, compare.py
scripts/             validate_demo.py, validate_phase1.py, feasibility.py
tests/               offline tests
```

All internal evidence is synthetic. Live outputs (`evaluation/results/`, `evaluation/raw/`), `.env`, and
`.foundry-state.json` are git-ignored because they contain environment IDs and raw web output.

## Setup

```powershell
cd contoso-research-agent
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
Copy-Item .env.example .env   # then set FOUNDRY_PROJECT_ENDPOINT and FOUNDRY_MODEL_DEPLOYMENT_NAME
az login
```

## Validate

```powershell
.venv\Scripts\python.exe scripts\validate_phase1.py            # offline: evidence determinism, skill, tests
.venv\Scripts\python.exe scripts\validate_phase1.py --live     # + live config and short A/B smoke checks
.venv\Scripts\python.exe scripts\validate_phase1.py --bakeoff  # + print the full bake-off command sequence
.venv\Scripts\python.exe -m pytest                             # offline tests only
.venv\Scripts\python.exe internal-evidence\build_evidence.py --check
```

The validator never runs the deep-research benchmark.

## Re-run the Phase 1 bake-off

```powershell
$env:PYTHONIOENCODING = "utf-8"
.venv\Scripts\python.exe agents\basic\create_agent.py          # main, nofile, noweb variants
.venv\Scripts\python.exe agents\harness\create_agent.py        # uploads the skill, then the variants
.venv\Scripts\python.exe benchmarks\deep_research.py --setup   # vector store for C

.venv\Scripts\python.exe agents\basic\run_research.py --label hero-1
.venv\Scripts\python.exe agents\harness\run_research.py --label hero-1
.venv\Scripts\python.exe benchmarks\deep_research.py --label hero-1

.venv\Scripts\python.exe scripts\feasibility.py
.venv\Scripts\python.exe evaluation\evaluate.py --print
.venv\Scripts\python.exe evaluation\compare.py
```

`validate_phase1.py --bakeoff` prints the full sequence, including ablations, the skill mini-scenario and the
contradiction-fixture probes. Run architectures **one at a time** on a shared deployment: concurrent runs
exhaust the token-per-minute quota and produce HTTP 429 failures.

Each hero run is one conversation: the hero question, then the three follow-ups from `evaluation/cases.json`.
A run stops at the first failed turn and the failure is recorded, never discarded.

## Clean up

```powershell
.venv\Scripts\python.exe agents\final\create_agent.py --delete
.venv\Scripts\python.exe agents\basic\create_agent.py --delete
.venv\Scripts\python.exe agents\harness\create_agent.py --delete
.venv\Scripts\python.exe benchmarks\deep_research.py --delete
```
