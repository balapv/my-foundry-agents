# Recording checklist

From `contoso-research-agent/`, run `python scripts/validate_demo.py --live --harness` first. It must
print `HARNESS CANDIDATE READY` and end with `RESEARCH DEMO READY`. To check only the recording agent,
run `python agents/harness/create_agent.py --verify`.

> **Always start a new conversation after verifying the selected harness version before the recording take.**

## Agent: `contoso-research-harness`

- [ ] `contoso-research-harness` is the agent selected in the portal
- [ ] **Version 2** is selected and pinned at 100% of traffic
- [ ] Model `gpt-6.1-sol`
- [ ] Copilot harness visible and verified (`microsoft_copilot_preview`), with Copilot built-in tools off
- [ ] `strategy-research` **v2** Research Skill visible and verified
- [ ] Web Search enabled
- [ ] File Search enabled, with exactly the six approved synthetic internal PDFs
- [ ] No code interpreter, functions, extra subagents or other tools

## Conversations

- [ ] A **new** conversation is open in the agent playground for the live hero start
- [ ] The hero recording/reference conversation is available: the completed result for the
      **~2½ minutes later** cut, from the same research session
- [ ] Enough time is allowed for the ~2½-minute hero to finish before cutting to the result
- [ ] Contradiction behavior available (live, or in the reference conversation)
- [ ] Falsifiability result available (live, or in the reference conversation)
- [ ] Pilot-design pre-run available in the same conversation
- [ ] Citations render as numbered, clickable citations and source links, with no literal `hsrc` or
      `【source:…】` text
- [ ] The source preflight passes for every answer you plan to show ([`source-preflight.md`](source-preflight.md))
- [ ] Fallback ready: [`fallback-transcript.md`](fallback-transcript.md) and the `assets/` screenshots
      (harness run). Don't open the Architecture A fallback during the take.

## Foundry observability

- [ ] Traces open in a separate tab for the recorded conversation, showing the Skill load, Web Search,
      File Search, and agent/model spans
- [ ] No raw payload or hidden reasoning is expanded

## Slides and visuals

- [ ] Slide 1 and Slide 2 ready ([`slides.md`](slides.md)); Slide 2 shows the harness architecture
- [ ] The "~2½ minutes later" transition card is ready
- [ ] [`assets/architecture.png`](assets/architecture.png) is available as a backup for Slide 2
- [ ] Presenter captures prepared as listed in [`capture-list.md`](capture-list.md)

## Screen and environment

- [ ] No private identifiers visible: subscription, tenant, resource group, endpoint, project ID,
      vector-store ID, response or conversation IDs
- [ ] Notifications suppressed (Windows Focus, Teams, Outlook, browser)
- [ ] Browser zoom set so the answer text is readable at recording resolution (110–125% typical)
- [ ] No distracting alternate Research agent visible: collapse or filter `contoso-research-agent` and
      any other experimental agents
- [ ] Bookmarks bar, extensions and personal profile hidden

## During the take

- [ ] Show the Skill activation and research plan before cutting
- [ ] Use the **~2½ minutes later** card and narrate the jump
- [ ] Narrate the pilot-design pre-run disclosure
- [ ] Don't quote numbers that aren't on screen
