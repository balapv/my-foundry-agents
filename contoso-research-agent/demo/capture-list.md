# Capture list

Ten reference captures support the recording and the fallback. This repository doesn't contain portal
screenshots: anything that shows the live Foundry portal must be captured by the presenter, because it
can't be generated honestly. The `assets/` images below are renders of the validated run record
(`promo-hero-1`, `contoso-research-harness` version 2), labelled **Validated previous run — not live**
and "rendered from the run record, not a portal capture".

| # | Capture | Status | Source |
|---|---|---|---|
| 1 | Foundry harness agent configuration: `contoso-research-harness`, version 2, model, Copilot harness, tools | **Manual portal capture** | Agents → `contoso-research-harness` → version 2 |
| 2 | Research Skill: `strategy-research` v2 attached to the agent | **Manual portal capture** | Same agent page, Skills section |
| 3 | Hero research plan (Skill activation, plan, first tool activity) | Render available: [`assets/02-research-plan.png`](assets/02-research-plan.png). Portal capture optional. | Playground, new conversation |
| 4 | Completed hero result (Pilot, Medium) | Render available: [`assets/03-hero-recommendation.png`](assets/03-hero-recommendation.png). Portal capture optional. | Playground, same conversation |
| 5 | Citation and source rendering: numbered citations, clickable source links, no literal `hsrc` | **Manual portal capture** (the renders can't show portal citation UI) | Playground, completed hero |
| 6 | Contradiction reconciliation | Render available: [`assets/04-contradiction.png`](assets/04-contradiction.png) | Playground |
| 7 | Falsifiability answer | Render available: [`assets/05-falsifiability.png`](assets/05-falsifiability.png) | Playground |
| 8 | Pilot design | Render available: [`assets/06-pilot-design.png`](assets/06-pilot-design.png) | Playground |
| 9 | Trace showing the Skill load, Web Search and File Search | **Manual portal capture** | Agent → Traces → the recorded conversation |
| 10 | Final architecture visual | Generated: [`assets/architecture.svg`](assets/architecture.svg), [`assets/architecture.png`](assets/architecture.png) | This repository |

## Sanitizing manual captures

- Crop or blur subscription, tenant, resource group, project, endpoint, vector-store, response and
  conversation identifiers, plus account names and email addresses.
- Trace captures show span and tool names, durations and token counts only. Don't expand raw payloads or
  hidden reasoning.
- Don't commit portal captures to this repository unless they're sanitized and reviewed. Keep working
  captures outside the repository.

The Architecture A renders in [`assets/architecture-a/`](assets/architecture-a/) belong to the baseline
fallback in [`fallback-transcript-architecture-a.md`](fallback-transcript-architecture-a.md). Don't use them
in the harness recording.
