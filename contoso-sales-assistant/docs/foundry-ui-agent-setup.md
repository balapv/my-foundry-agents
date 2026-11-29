# Create the Contoso Sales Assistant in the Microsoft Foundry portal

This guide creates the same prompt agent that `agent/create_agent.py` creates, through the
[Microsoft Foundry portal](https://ai.azure.com). Use it when you want to show or rebuild the agent
by hand. The code path is the reference implementation; the evaluations ran against it.

> **Synthetic data.** Contoso Cloud Solutions and every account, person and record in this demo
> are fictitious.

## What you need first

| Item | Where it comes from |
|---|---|
| Foundry project with a model deployment | The model named by `FOUNDRY_MODEL_DEPLOYMENT_NAME` in `.env` (validated with `gpt-6.1-sol`). It must support prompt agents, OpenAPI tools, File Search and multi-turn conversations. |
| Deployed Sales Operations API | `TOOLS_API_BASE_URL` in `.env`, deployed in Phase 1 by `scripts/deploy_tools.py`. |
| OpenAPI document | `tools/openapi.json` (6 read-only operations, including `get_opportunity_evidence`). |
| Seller guidance PDFs | `knowledge/CCS-SG-101-*.pdf` … `CCS-SG-105-*.pdf` (built by `knowledge/build_pdfs.py`). |
| Opportunity evidence | Served by the deployed API from `evidence/source/OPP-24017/`. Nothing to upload. |
| Role | **Foundry User** (or higher) on the project. |

Run the offline checks before you start, so the files you upload match the manifests:

```powershell
.venv\Scripts\python.exe knowledge\build_pdfs.py --check
.venv\Scripts\python.exe evidence\build_evidence.py --check
.venv\Scripts\python.exe agent\create_agent.py --dry-run
```

The last command prints the exact definition (instructions hash, tools, file lists) without calling
Azure. Keep it open as the checklist for the steps below.

## 1. Create the prompt agent

1. In the Foundry portal, open the project and select **Agents** > **New agent** > **Prompt agent**.
2. **Name:** `contoso-sales-assistant`. This is the endpoint name; keep it exactly.
3. **Description:** `Enterprise sales decision-support assistant for Contoso Cloud Solutions sellers (synthetic data).`
4. **Model:** select the deployment named by `FOUNDRY_MODEL_DEPLOYMENT_NAME`. Leave temperature and
   other sampling settings at their defaults (the code path does not set them).

## 2. Instructions

Paste the full contents of `agent/instructions.md` into **Instructions**, unchanged. Do not add
opportunity-specific hints. The code path records a SHA-256 prefix of this file in the version
metadata (`instructions_sha256`); `publishing/check_final_readiness.py --live` compares it with the
local file.

## 3. Knowledge (File Search)

The code path attaches one File Search tool with **one** vector store (Foundry allows at most one
per agent) and `max_num_results = 10`:

| Store | Contents | Purpose |
|---|---|---|
| `contoso-sales-guidance` | The 5 seller-guidance PDFs (`CCS-SG-101` … `105`) **only** | Reusable company guidance |

In the portal:

1. Select **Knowledge** > **Add** > **Files** and create the guidance store from the five
   `knowledge/*.pdf` files. Name it `contoso-sales-guidance`.
2. Set the maximum number of results to 10 if the portal shows the setting.

Never upload any other file: not opportunity evidence (PDF or Markdown), the implementation
specification, evidence manifests, evaluation cases, expected behaviors, results, publishing notes or
the Phase 1 publish-test knowledge. Opportunity evidence comes from the Sales Operations API
(step 4), scoped to the opportunity under review. Uploading it to File Search would make Northstar
evidence searchable in every conversation.

## 4. Sales Operations API (OpenAPI tool)

1. Select **Tools** > **Add** > **OpenAPI**.
2. **Name:** `sales_operations`.
3. **Description:** `Read-only Contoso Cloud Solutions Sales Operations API: accounts, opportunities, stakeholder maps, sales activities, product configurations and the documents filed against each opportunity (meeting notes, customer requirements, proposals). Returns factual records only.`
4. **Schema:** paste `tools/openapi.json` and replace `servers[0].url` with your `TOOLS_API_BASE_URL`
   (no trailing slash). Do not edit the operations.
5. **Authentication:** Anonymous. The API holds synthetic data only and is read-only.
6. Confirm the six operations: `get_account`, `get_opportunity`, `get_stakeholders`,
   `get_sales_activities`, `get_product_configuration`, `get_opportunity_evidence`. Foundry shows them as
   `sales_operations_<operation>` in traces.

## 5. Save and version

Select **Save**. Each save creates a new immutable agent version. Note the version number.

Pin the endpoint to the version you tested, so new saves do not change what users get:

```powershell
.venv\Scripts\python.exe agent\create_agent.py --pin <version>
.venv\Scripts\python.exe agent\create_agent.py --status
```

`--status` must show one `FixedRatio` rule at 100% for that version. Pinning takes effect
immediately and does not need republishing.

## 6. Test in the playground: limitations

Every path reaches the opportunity evidence the same way: the agent calls `get_opportunity_evidence`
for the opportunity in the question. Send plain text only; do not attach files.

| Test path | Notes |
|---|---|
| Code: `agent\run_opportunity_review.py` | Reference path. Reports API calls (with arguments), File Search queries and results, latency and tokens. |
| Portal playground | Same tools and evidence as the code path. |
| Published Copilot / Teams (Phase 3) | Same Responses request (the Activity protocol is translated to Responses). No citations or streaming in published channels (Phase 1 finding). |

If the deployed API predates `get_opportunity_evidence`, the agent only has CRM records and guidance
and **cannot** reproduce the hero recommendation. Redeploy with `scripts\deploy_tools.py`.

## 7. Endpoint readiness for Phase 3

Phase 2 does **not** publish. Check readiness, read-only:

```powershell
.venv\Scripts\python.exe publishing\check_final_readiness.py --live --smoke
```

| Setting | Phase 2 state | Phase 3 action |
|---|---|---|
| Responses protocol | Enabled. Used by the code path, the evaluations and the smoke check. | Keep. |
| Authorization | `Entra` (alias of `AzureRbac`). | Keep. An update replaces the whole scheme array, so never drop it. |
| Activity protocol | Not enabled yet. | Enabled by the Microsoft 365 package step (proven in Phase 1). |
| `BotServiceRbac` | Not enabled yet. | Enabled by the package step. Every chat user then needs a Foundry role that allows agent invocation, for example **Foundry Agent Consumer**. |
| Version selector | Pinned (`FixedRatio`, 100%). | Keep pinned to the evaluated version. |
| Metadata | `publishing/final-agent-metadata.json`, validated by the readiness check. | Use for the package and publish calls. |

### Manual cleanup before Phase 3

The Phase 1 test entry **Contoso Sales Publish Test** is still listed for users even though its
Foundry resources were deleted. There is no supported API to remove it. Before you publish the
final agent, remove it by hand from either:

- **Microsoft Copilot** > **Your agents** (select the entry > remove), or
- **Teams** > **Apps** > **Manage your apps** (select the entry > remove).

## UI and code equivalence

| Aspect | Code path (`agent/create_agent.py`) | Portal path | Same? |
|---|---|---|---|
| Name and description | `agent/config.example.json` | Steps 1.2–1.3 | Yes |
| Model | `FOUNDRY_MODEL_DEPLOYMENT_NAME` | Step 1.4 | Yes |
| Instructions | `agent/instructions.md`, hash in version metadata | Pasted unchanged | Yes |
| Guidance knowledge | 5 PDFs, own store | Same 5 PDFs | Yes |
| Opportunity evidence | `get_opportunity_evidence` in the Sales Operations API | Same | Yes |
| Sales Operations API | `tools/openapi.json`, anonymous, server from `.env` | Same document and auth | Yes |
| Version metadata | `instructions_sha256`, `guidance_sha256`, `openapi_sha256`, `variant` | Not set by the portal | No (traceability only; behavior is unaffected) |
| Versioning and pinning | New version per create; pinned unless `--no-pin` | New version per save; pin with `--pin` | Yes |
| Evidence source checks | `evidence\build_evidence.py --check`; the API loads the Markdown sources at start-up | Same deployed API | Yes |
