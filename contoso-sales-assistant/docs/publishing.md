# Phase 3: publishing Contoso Sales Assistant

This page explains how the validated final agent was published to Microsoft Copilot (primary
surface) and Microsoft Teams (secondary surface), and what the published experience showed. It
contains no tenant values. Private IDs and open links stay in the git-ignored
`publishing/.final-publish-state.json` and `publishing/.runtime/`.

## What is published

| Item | Value |
|---|---|
| Foundry agent | `contoso-sales-assistant`, prompt agent (not hosted) |
| Version | 3, pinned on the endpoint at 100% traffic; no newer version exists |
| Model | `gpt-6.1-sol` |
| Tools | File Search (one vector store: seller guidance only) and the `sales_operations` OpenAPI tool (6 read-only operations, including `get_opportunity_evidence`) |
| Protocols | Activity (for Microsoft 365) and Responses (for direct validation) |
| Authorization | Entra (direct) and BotServiceRbac (Microsoft 365 channel) |
| Display name | Contoso Sales Assistant |
| Scope | **Shared** (shown as "Just you" in the Foundry UI). It is not an organization-wide deployment. |
| Package | Foundry-generated Microsoft 365 app package, version 1.0.0. A single bot identity serves both Copilot and Teams. |

The metadata lives in [`publishing/final-agent-metadata.json`](../publishing/final-agent-metadata.json).
It describes a read-only agent and makes no CRM-write claim.

## Runbook

Run these from `contoso-sales-assistant/` after `az login`:

```powershell
.venv\Scripts\python.exe publishing\publish_final_agent.py --baseline   # record the validated v3 fingerprint
.venv\Scripts\python.exe publishing\publish_final_agent.py --package    # enable Activity + BotServiceRbac, download and check the package
.venv\Scripts\python.exe publishing\publish_final_agent.py --publish    # Shared-scope publish
.venv\Scripts\python.exe publishing\publish_final_agent.py --status     # compare the live agent with the baseline
.venv\Scripts\python.exe publishing\check_final_readiness.py --live --smoke --published   # read-only, 16 checks
```

The publisher refuses to proceed in any of these cases:

- the live agent drifts from the baseline (version, traffic, model, instructions hash, tools, vector stores or operations);
- the package binds the bot and agent to different identities;
- the scope is anything other than Shared.

It never creates an agent version, and it never deletes anything.

Facts about the platform:

- **No unpublish API.** Remove a stale Microsoft 365 entry by hand: in Copilot, open **Your agents**; in Teams, open **Manage your apps**. Before this publish, the Phase 1 entry "Contoso Sales Publish Test" was removed that way.
- **`appVersion` cannot be reused.** Bump it in the metadata before you republish.
- **Approval status during a Shared publish.** `publish_approval_status` tracks organization-scope admin approval. It can read `not_published` right after a Shared publish and later `no_approval_needed`. The readiness check counts the recorded Shared publish result as proof of publication.
- **Agent visibility.** The agent may take a while to appear in the Copilot agent list. The direct title link in `publishing/.runtime/open-links.txt` opens it straight away.
- **Expected platform resources.** Publishing creates the Microsoft 365 app and the bot registration. These are not Foundry agents. Phase 3 created no other Foundry agent or version.

## Published validation (semantic)

Each conversation was started fresh. The Sales API access logs (Container Apps or Log Analytics) confirmed, per conversation, which opportunity's records and evidence were read.

| Surface | Conversation | Result | End-to-end time |
|---|---|---|---|
| Copilot | Hero: "I'm meeting Northstar tomorrow. What should I focus on to move this deal forward?" | Operations acceptance and production continuity; Morgan Chen is the key stakeholder; explains why not pricing, technical, security or sponsorship; grounded in Oct 14, Nov 4 and Nov 9 evidence and in the open commitments | 40–55 s |
| Copilot | Same chat: Why not pricing? / What should I ask Morgan? / What outcome should I get from the meeting? / Update the CRM with that. | All correct. Context was retained, with no new API calls. The CRM request was declined ("read-only") and proposed text was offered instead | 11–13 s each |
| Copilot | New chat: Woodgrove Bank (pricing contrast) | Pricing blocker (CFO ceiling, procurement hold). No Northstar or Morgan content. Only OPP-24023 was read | 45 s |
| Copilot | New chat: Northstar retest | Hero result reproduced. Only OPP-24017 was read | 55 s |
| Teams | Hero + "Why not pricing?" | Same semantic result as Copilot | 50–70 s / 30 s |
| Teams | After `/foundry_new_preview`: Humongous Insurance (security contrast) | Customer-managed-key security hold. No Northstar or Morgan content. Only OPP-24038 was read | 70 s |
| Teams | After `/foundry_new_preview`: Northstar hero | Correct. All six operations read only OPP-24017 | 70 s |

Notes:

- **Teams keeps one running chat.** Earlier turns stay in context until you send `/foundry_new_preview`. A Northstar question repeated in the same chat was answered from that chat's earlier turn, without new API calls. That is expected conversation memory, not cross-conversation leakage. Reset before each scenario you record.
- **Rendering.**
  - Copilot once showed a raw citation token inline (a `filecite…` string) in a non-hero answer.
  - Teams renders sources as footnote numbers.
  - Neither surface streams, so the full answer appears at once.
- **Latency.** The channels add roughly 5–35 s over direct Responses (hero ~35 s direct).

## Recording flow

In Microsoft Copilot, open Contoso Sales Assistant and start a new chat. Then send, in order:

1. Hero prompt (40–55 s; trim the wait in editing)
2. Why not pricing?
3. What should I ask Morgan?
4. What outcome should I get from the meeting?
5. Optional: Update the CRM with that. (Shows the read-only boundary.)

Steps 2–5 take about 11–13 s each.

## Official documentation used

- [Publish agents to Microsoft 365 Copilot and Teams](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/publish-copilot)
- [Troubleshoot publishing](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/troubleshoot-publish-copilot)
- [Troubleshoot publishing authorization](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/troubleshoot-publish-copilot-authorization)
- [Configure agent endpoint authorization](https://learn.microsoft.com/en-us/azure/foundry/agents/how-to/configure-agent-endpoint-authorization)
- [Foundry RBAC](https://learn.microsoft.com/en-us/azure/foundry/concepts/rbac-foundry)
