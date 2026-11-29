# Phase 1 publishing feasibility spike

> The final agent's Phase 3 publication is covered in [`../docs/publishing.md`](../docs/publishing.md)
> (`publish_final_agent.py`, `check_final_readiness.py --published`). This page records the Phase 1 spike only.

This folder holds the **temporary** spike that checked whether a Microsoft Foundry
prompt agent can be published to, and used from, Microsoft 365 Copilot and Microsoft Teams
in the demo tenant. Phase 2 depends on this check passing.

The spike uses a throwaway agent, `contoso-sales-publish-test`. It is **not** the
final `contoso-sales-assistant` agent and has nothing to do with the Northstar scenario.
Its instructions only cover a harmless synthetic question about a non-hero account,
a tiny test note, and one follow-up turn.

## Files

| File | Purpose |
|---|---|
| `common.py` | Settings, test agent definition, reduced OpenAPI tool spec, REST helper, state helpers, validation prompts |
| `publish_test_agent.py` | Create, pin, package, publish, report status for, and delete the temporary agent |
| `validate_publish_test_agent.py` | Run the four validation prompts in one conversation through the agent's Responses endpoint |
| `metadata.example.json` | Publish metadata: Shared scope, placeholder example.com URLs |
| `test-knowledge/publish-test-note.md` | Tiny synthetic note behind the File Search check (code `HERON-417`) |

These git-ignored local state files are produced by the scripts:

- `.publish-state.json`: resource IDs, publish result, versions and endpoint validation timings.
- `.runtime/appPackage.zip`: the downloaded Microsoft 365 app package.

## Runbook

Run these from `contoso-sales-assistant/`. You need `.env` with `FOUNDRY_PROJECT_ENDPOINT`,
`FOUNDRY_MODEL_DEPLOYMENT_NAME`, `TOOLS_API_BASE_URL` (the deployed Sales Operations API)
and `PUBLISH_TEST_AGENT_NAME`.

```powershell
.venv\Scripts\python.exe publishing\publish_test_agent.py --create        # vector store + note + agent version, pinned
.venv\Scripts\python.exe publishing\validate_publish_test_agent.py        # endpoint check: identity, tool, File Search, follow-up
.venv\Scripts\python.exe publishing\publish_test_agent.py --package       # enables Activity + BotServiceRbac, downloads appPackage.zip
.venv\Scripts\python.exe publishing\publish_test_agent.py --publish       # publishes to Microsoft 365 (Shared / "Just you")
.venv\Scripts\python.exe publishing\publish_test_agent.py --status        # endpoint protocols, auth schemes, version selector
.venv\Scripts\python.exe publishing\publish_test_agent.py --create --build-marker 2 --no-pin   # new version, pin unchanged
.venv\Scripts\python.exe publishing\publish_test_agent.py --pin 2         # move the version pin
.venv\Scripts\python.exe publishing\publish_test_agent.py --delete        # remove only the state-recorded temporary resources
```

`--delete` refuses to delete anything whose name does not end in `-publish-test`. It removes the
agent (all versions), the temporary vector store and the uploaded note. It never touches
shared project resources.

## Temporary agent configuration

| Item | Value |
|---|---|
| Name | `contoso-sales-publish-test` |
| Type | Prompt agent (Foundry Agent Service) |
| Model | `gpt-6.1-sol` deployment in the shared demo project |
| Versions | 1 (baseline), 2 (`--build-marker 2`, identity text changed to show the version switch) |
| Tools | File Search (one-note vector store, max 3 results); OpenAPI tool `sales_operations_test`, which is the committed Sales Operations spec reduced to `get_account`, with anonymous auth |
| Endpoint protocols | `responses` and `activity`. Activity was enabled by the package step. |
| Authorization schemes | `Entra` and `BotServiceRbac`. BotServiceRbac was enabled by the package step. |
| Version selector | FixedRatio, 100% to one pinned version |
| Publish scope | Shared ("Just you"). The organization scope was not used. |

## Results

### Responses endpoint (direct, before publishing)

The validator returned `PUBLISH TEST AGENT ENDPOINT OK` with these results:

| Check | Result |
|---|---|
| Identity | Pass, 3.0 s |
| Tool (`openapi_call`) | Pass, 3.7 s |
| File Search (`file_search_call`) | Pass, 4.0 s |
| Follow-up with context | Pass, 4.8 s |

### Microsoft 365 Copilot (primary)

The demo user validated this manually:

| Check | Result |
|---|---|
| Publish | Succeeded. One REST call returned a Microsoft 365 title and a Teams app. No separate Azure Bot resource was needed. |
| Discovery | Listed under **Your agents**. No install, admin or consent prompt appeared. |
| Identity | Pass |
| Tool call (account lookup on a non-hero account) | Pass |
| File Search (code in the test note) | Pass |
| Follow-up | Pass. Context was retained. |
| Foundry project access | Not used in the chat experience. The user needs only a project role under BotServiceRbac (see below). |
| Limitations | Noticeably slower than the direct endpoint. No streaming or citations for agents translated through the Responses adapter. No file uploads or image generation. |

### Microsoft Teams (secondary)

The same app was found under **Your agents**, and all four checks passed. No behavior
difference from Copilot was observed apart from similar slowness. To reset a Teams
conversation, use `/foundry_new_preview`.

## Version behavior

What we observed:

1. A new agent version does **not** change what the published app serves while the
   endpoint's version selector stays pinned. A new Copilot conversation after
   creating version 2 still answered as version 1.
2. Moving the FixedRatio pin to version 2 took effect **immediately and without republishing**
   in:
   - a new Copilot conversation
   - a new Teams conversation
   - an existing Copilot conversation that had been started on version 1
3. The documentation says existing conversations *may* continue on the earlier version.
   Do not rely on either behavior.
4. With no explicit selector, the endpoint serves the latest version. The scripts always pin.
5. `appVersion` in the publish metadata is the Microsoft 365 package version. It is separate from
   the agent version and cannot be reused for a republish.

For a recording:

- Pin the validated agent version.
- Do not create or pin versions during the recording.
- Start every take in a fresh conversation.

## Admin, tenant and governance observations

| Topic | Observation |
|---|---|
| Admin approval | Not needed for Shared ("Just you") scope. Organization scope needs approval in the Microsoft 365 admin center. |
| Organization catalog | Not needed |
| Private path | Yes. The app appears only under the publisher's **Your agents**. |
| Self-install | Yes, for the publisher. Other users need sharing or organization scope. |
| Roles | The publisher had **Foundry User** on the project resource group. With BotServiceRbac, each invoking user needs a Foundry role that allows agent invocation (for example Foundry Agent Consumer). |
| Package step side effect | Creating the package changes the agent endpoint: it enables Activity and BotServiceRbac. That requires write permission on the agent. |
| Tenant | Same tenant only. Guest users are not supported. |
| Data flow | Prompts and responses pass through Microsoft 365 and Teams and are stored there. Microsoft 365 data-handling policies apply, not only Foundry policies. |
| License | Copilot Chat users do not need a Microsoft 365 Copilot license to use the published agent. |
| Store cache | Store listings can take about an hour to refresh. |

This spike records these items but does not resolve organizational governance.

## Cleanup status

| Resource | Status |
|---|---|
| Temporary agent `contoso-sales-publish-test` (versions 1 and 2) | Deleted; `--status` now returns 404 |
| Temporary vector store and test note file | Deleted |
| Microsoft 365 / Teams app entry "Contoso Sales Publish Test" | Removed by hand in Phase 3 (not removable by API; the docs describe no unpublish operation) |
| Sales Operations API Container App in the isolated demo resource group | **Kept** for Phase 2 |

## Official documentation used

- [Publish agents to Microsoft 365 Copilot and Teams](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/publish-copilot)
- [Publish with REST (network-restricted flow)](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/publish-copilot-virtual-network)
- [Troubleshoot publishing](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/troubleshoot-publish-copilot)
- [Troubleshoot publishing authorization](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/troubleshoot-publish-copilot-authorization)
- [Configure an agent](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/configure-agent)
- [Configure agent endpoint authorization](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/configure-agent-endpoint-authorization)
- [Add a protocol adapter](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/add-protocol-adapter)
- [Foundry RBAC](https://learn.microsoft.com/en-us/azure/foundry/concepts/rbac-foundry)
- [Native Activity adapter](https://learn.microsoft.com/en-us/azure/foundry/agents/concepts/native-activity-adapter)
