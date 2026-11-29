# Troubleshooting (recording)

When a take fails, use this sequence:

**Stop take → reset/fresh chat → verify → record again.**

Don't record troubleshooting. If a problem persists, use
[`fallback-transcript.md`](fallback-transcript.md) and the screenshots in `assets/`.

| Symptom | Likely cause | Action |
|---|---|---|
| The published agent isn't in the Copilot agent list | The Microsoft 365 agent list can lag after a publish, or the list is filtered | Open the agent from the saved **direct title link** (private, in `publishing/.runtime/open-links.txt`). Don't re-publish. |
| The direct title link opens Copilot without the agent | Wrong account or tenant is signed in | Sign out, sign in with the demo account, and reopen the link. |
| The Copilot response is slow | The hero prompt takes 40–55 s end to end; the channel doesn't stream | Wait. Trim the gap in editing. Retry only after about 2 minutes. |
| "Too many requests" or a rate-limit message | Model deployment throughput | Wait 1–2 minutes, start a fresh chat and send again. Don't send prompts in parallel. |
| The answer refers to an earlier customer or conversation | Stale conversation context | Copilot: start a **new chat**. Teams: send `/foundry_new_preview`, wait for "Conversation reset", then ask. |
| Teams answers from the previous scenario | Teams keeps one running chat per agent | Send `/foundry_new_preview` before each scenario. Earlier turns are kept in memory until you reset; that isn't cross-conversation leakage. |
| The wrong agent version is answering | The endpoint pin changed | Run `scripts\validate_demo.py --published --quick` and confirm "v3 pinned at 100%". Don't change the pin during a recording session; it's a frozen baseline. |
| An old "Contoso Sales Publish Test" app appears | Stale Phase 1 publishing app | Remove it by hand: in Copilot use **Your agents**, in Teams use **Manage your apps**. Never record with it visible. |
| A raw `filecite…` token appears in the answer | A known Copilot channel rendering limitation for File Search citations | If the answer is otherwise correct, decide whether the token is visually acceptable. Don't retune instructions or re-prompt repeatedly for cosmetics, and don't edit the answer's content. |
| The answer says the sales system is unavailable | The Sales Operations API is down or scaled to zero | Run `scripts\validate_demo.py --published --quick` (it includes API health). Wait for a cold start, then use a fresh chat. |
| No seller-guidance citations appear | File Search is temporarily unavailable | Start a fresh chat and retry once. The readiness check confirms exactly one vector store is attached. |
| The answer is unexpected (for example, it focuses on pricing first) | Natural model variation, or the wrong opportunity | Check that it named Northstar / OPP-24017. Start a fresh chat and ask again **once**. If it still differs, use the fallback transcript and report the issue. Don't change the agent. |

## Readiness command

```powershell
cd contoso-sales-assistant
.venv\Scripts\python.exe scripts\validate_demo.py --published --quick          # no model calls
.venv\Scripts\python.exe scripts\validate_demo.py --published --quick --live   # plus one smoke call
```

The command never publishes, packages or modifies the agent.
