# Demo 03: Contoso Sales Assistant

This folder holds a synthetic sales-intelligence demo for Microsoft Foundry. The full design is in
[`docs/IMPLEMENTATION-SPEC.md`](docs/IMPLEMENTATION-SPEC.md).

> **Status: finalized.** The prompt agent `contoso-sales-assistant` is frozen at validated version 3
> (pinned at 100%, model `gpt-6.1-sol`) and published in Shared scope to Microsoft Copilot and Teams.
> The recorded-demo package is in [`demo/`](demo/). Publishing details are in
> [`docs/publishing.md`](docs/publishing.md).

All accounts, people, opportunities, activities and documents here are fictional. Contact details
use `example.com` and the 555-01xx range. No real customer or sales data is used.

## What the demo shows

A Foundry sales agent that **finds the strongest deal signal instead of just summarizing CRM**. A
seller asks one question before a customer meeting. The agent compares structured CRM facts,
opportunity evidence and Contoso seller guidance, and tells the seller where to focus.

## Hero insight

Northstar Manufacturing's $2.4M AI Factory Modernization opportunity (OPP-24017) looks healthy. It is
at **Proposal** stage, forecast Best Case, with a successful technical evaluation, and the CRM next
step emphasizes **pricing** and the path to contract.

The evidence says otherwise: **operational acceptance** deserves the seller's immediate focus. Morgan
Chen, VP Plant Operations, has repeatedly raised specific production-continuity concerns. They cover
MES ownership, changeover windows, rollback and plant sign-off, and Contoso's commitments on them are
overdue. Pricing was a request for information that has since been answered; nobody has objected to
the price. None of this is stored as a field; the agent reaches the conclusion from the evidence.

## Architecture

![Architecture](demo/assets/architecture.png)

- **Seller guidance:** File Search over one agent-level vector store that holds only the generic
  guidance.
- **Structured CRM facts:** the read-only Sales Operations API, as one OpenAPI tool.
- **Opportunity-specific evidence:** `get_opportunity_evidence(opportunityId)` on the same API, scoped
  to the opportunity under review. Evidence never leaks across opportunities.
- **Reasoning:** the Foundry prompt agent itself. No custom orchestration runtime or web app is
  involved, and the same agent can be defined in the Foundry UI or in code.

## Publishing

The validated agent (v3) is published to **Microsoft Copilot** and **Microsoft Teams**. Microsoft
Copilot is the primary, recorded demo experience; Teams is a secondary published destination.

## Human and action boundary

The agent **recommends; it doesn't act**. In v1 it has read-only access and never creates or updates
CRM records. When asked to update CRM, it says nothing was changed and offers proposed text for the
seller to enter.

## Recording the demo

```powershell
.venv\Scripts\python.exe scripts\validate_demo.py --published --quick          # readiness, no model calls
.venv\Scripts\python.exe scripts\validate_demo.py --published --quick --live   # plus one smoke call
```

Both commands end with `SALES DEMO READY` or `SALES DEMO NOT READY`. They never publish or change the agent.

Then follow:

- the 5-minute script: [`demo/demo-script.md`](demo/demo-script.md)
- the slides: [`demo/slides.md`](demo/slides.md)
- the checklists: [`demo/setup-checklist.md`](demo/setup-checklist.md) and [`demo/recording-checklist.md`](demo/recording-checklist.md)
- troubleshooting: [`demo/troubleshooting.md`](demo/troubleshooting.md)
- the fallback: [`demo/fallback-transcript.md`](demo/fallback-transcript.md)

Known recording limitations:

- **Latency:** the hero prompt takes about 40–55 s in Copilot and 50–70 s in Teams, and the channels
  don't stream. Follow-up prompts take 13–16 s.
- **Citation tokens:** Copilot occasionally renders a raw `filecite` citation token. This is a
  channel-rendering limitation; the instructions aren't retuned for it.
- **Teams context:** Teams keeps one running chat per agent. Reset it with `/foundry_new_preview`.

## Layout

| Path | Contents |
|---|---|
| `data/` | Deterministic synthetic sales universe and its generator. See [`data/README.md`](data/README.md). |
| `evidence/OPP-24017/` | Source notes, requirements and proposal for the hero opportunity, plus generated PDFs and a manifest |
| `tools/` | Contoso Sales Operations API (FastAPI, read-only, facts only), its OpenAPI spec and its Dockerfile |
| `scripts/deploy_tools.py` | Builds and deploys the API to Azure Container Apps in an isolated resource group |
| `scripts/validate_demo.py` | Recording-readiness check: `SALES DEMO READY` or `SALES DEMO NOT READY` |
| `demo/` | Recorded-demo package: script, slide specification, checklists, troubleshooting, fallback transcript, screenshots and architecture visual |
| `knowledge/` | Five generic seller-guidance guides: Markdown sources in `source/`, generated PDFs and a manifest |
| `agent/` | Final prompt agent: `instructions.md`, `config.example.json`, `create_agent.py`, `run_opportunity_review.py`, leakage checks |
| `evaluation/` | 19-case evaluation suite, scorers, advisory judge and evaluation-only evidence for three other opportunities |
| `docs/foundry-ui-agent-setup.md` | Portal (UI) path for the same agent, and UI/code equivalence |
| `publishing/` | Phase 1 publishing spike and report ([`publishing/README.md`](publishing/README.md)), the Phase 3 publisher `publish_final_agent.py`, final-agent metadata and the read-only readiness check |
| `docs/publishing.md` | Phase 3 publishing runbook, published-channel validation results and recording flow |
| `tests/` | Offline tests: data, hero integrity, evidence, API, OpenAPI, knowledge, agent, evaluation, publishing readiness, demo readiness and hygiene |

## Setup

```powershell
cd contoso-sales-assistant
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
copy .env.example .env   # only needed for deployment and the publishing spike
```

## Commands

```powershell
.venv\Scripts\python.exe data\generate_data.py            # regenerate data/*.json
.venv\Scripts\python.exe data\generate_data.py --check    # verify byte-identical regeneration
.venv\Scripts\python.exe evidence\build_evidence.py       # rebuild evidence PDFs + manifest
.venv\Scripts\python.exe evidence\build_evidence.py --check
.venv\Scripts\python.exe tools\build_openapi.py           # regenerate tools/openapi.json
.venv\Scripts\python.exe tools\build_openapi.py --check
.venv\Scripts\python.exe -m pytest                        # offline test suite
.venv\Scripts\python.exe -m uvicorn main:app --app-dir tools --port 8010   # run the API locally
.venv\Scripts\python.exe scripts\deploy_tools.py --update-env    # deploy the API (requires az login)
```

To simulate an outage locally, set `SALES_API_SIMULATE_OUTAGE=all`, or a comma-separated list of
operationIds. Those operations then return the retryable `SERVICE_UNAVAILABLE` error.

## Final agent (Phase 2)

`.env` must set `FOUNDRY_PROJECT_ENDPOINT`, `FOUNDRY_MODEL_DEPLOYMENT_NAME` and `TOOLS_API_BASE_URL`.
Sign in with `az login`; the scripts use `DefaultAzureCredential`.

```powershell
.venv\Scripts\python.exe knowledge\build_pdfs.py --check          # guidance PDFs match their sources
.venv\Scripts\python.exe agent\create_agent.py --dry-run          # definition, no Azure calls
.venv\Scripts\python.exe agent\create_agent.py                    # new version on the configured model, pinned
.venv\Scripts\python.exe agent\create_agent.py --status           # protocols, auth schemes, version selector
.venv\Scripts\python.exe agent\run_opportunity_review.py --hero-sequence --json evaluation\results\hero.json
.venv\Scripts\python.exe evaluation\run_evaluation.py --validate-only
.venv\Scripts\python.exe evaluation\run_evaluation.py --judge     # full suite (about 10 minutes)
.venv\Scripts\python.exe publishing\check_final_readiness.py --live --smoke   # read-only; never publishes
```

How the agent gets its knowledge:

- **Seller guidance:** File Search over the agent's only vector store, which holds the five guidance
  PDFs and nothing else (Foundry allows at most one vector store per agent).
- **Structured facts:** the Sales Operations API as one OpenAPI tool (anonymous, read-only).
- **Opportunity evidence:** the same API's `get_opportunity_evidence` operation returns the documents
  filed against one opportunity (meeting notes, customer requirements, proposal), as factual text and
  metadata. The agent asks for the opportunity it is reviewing, so Northstar evidence never reaches an
  unrelated conversation. Every turn is plain text, exactly as published Copilot and Teams deliver it;
  nothing is attached. The API serves `evidence/source/OPP-24017/` (hero) and
  `evaluation/evidence/source/` (three evaluation opportunities); the PDFs and manifests remain the
  human-readable evidence pack.

The evaluation's tool-outage case (B9) turns on the deployed API's `SALES_API_SIMULATE_OUTAGE`
switch through `scripts/deploy_tools.py --set-outage`, runs alone, and always turns it off again. It
needs Container Apps write access on the demo resource group. Each toggle creates a new revision and
takes about a minute.

## Publishing (Phase 3)

The stale Phase 1 entry **Contoso Sales Publish Test** was removed by hand. No supported API removes
it. Publish and verify with `publishing\publish_final_agent.py` (`--baseline`, `--package`,
`--publish`, `--status`), then run `publishing\check_final_readiness.py --live --smoke --published`.
See [`docs/publishing.md`](docs/publishing.md).

## Sales Operations API

| Method and path | operationId |
|---|---|
| `GET /accounts?accountId=` or `?accountName=` | `get_account` |
| `GET /opportunities/{opportunityId}` | `get_opportunity` |
| `GET /opportunities/{opportunityId}/stakeholders` | `get_stakeholders` |
| `GET /activities?accountId=` / `opportunityId=` / `contactId=` / `sellerId=`, plus optional `fromDate`, `toDate`, `limit` | `get_sales_activities` |
| `GET /opportunities/{opportunityId}/product-configuration` | `get_product_configuration` |
| `GET /opportunities/{opportunityId}/evidence` | `get_opportunity_evidence` |

The API returns recorded facts only. It does not score risk, detect blockers, rank
stakeholders, analyze pricing, summarize evidence or recommend actions. Those conclusions belong to the agent.

Errors use the shape `{"error": {"code", "message", "httpStatus", "retryable"}}`. Only
`SERVICE_UNAVAILABLE` is retryable.

## Local state (git-ignored)

These local files are never committed:

- `.env`
- `.foundry-state.json` (agent, store and file IDs)
- `evaluation/results/`
- `publishing/.publish-state.json`
- `publishing/.final-publish-state.json` (Phase 3 baseline and publish result)
- `publishing/.runtime/`
- `.deploy/`
