# Recording checklist

Run `python scripts/validate_demo.py --live` from `contoso-research-agent/` first. It must end with
`RESEARCH DEMO READY`.

## Agent

- [ ] `contoso-research-agent` **version 4** is the selected version (pinned at 100%; check with `python agents/final/create_agent.py --verify`)
- [ ] Model `gpt-6.1-sol`
- [ ] No Copilot harness
- [ ] Web Search enabled
- [ ] File Search enabled, with exactly one corpus containing the six internal PDFs
- [ ] No code interpreter, functions, or subagents

## Conversations

- [ ] A fresh conversation is open in the agent playground for the live hero start
- [ ] The completed recording-reference conversation is available (same session for the "~90 seconds later" cut)
- [ ] Contradiction follow-up available (live, or in the reference conversation)
- [ ] Falsifiability follow-up available (live, or in the reference conversation)
- [ ] Pilot-design pre-run available in the same conversation
- [ ] The source preflight passes for every answer you plan to show ([`source-preflight.md`](source-preflight.md))
- [ ] Fallback ready: [`fallback-transcript.md`](fallback-transcript.md) and the `assets/` screenshots

## Foundry observability

- [ ] Traces / Monitor is open in a separate tab, showing the recorded conversation's agent, model, Web Search, and File Search spans
- [ ] No raw payload that exposes internal reasoning is expanded

## Slides and visuals

- [ ] Slide 1 and Slide 2 ready ([`slides.md`](slides.md))
- [ ] The "~90 seconds later" transition card is ready
- [ ] [`assets/architecture.png`](assets/architecture.png) is available as a backup for Slide 2

## Screen and environment

- [ ] No private resource IDs visible: subscription, tenant, resource group, endpoint, project ID, vector-store ID, response or conversation IDs
- [ ] Notifications suppressed (Windows Focus, Teams, Outlook, browser)
- [ ] Browser zoom set so the answer text is readable at recording resolution (110–125% typical)
- [ ] Only the Research agent is visible where distracting. Collapse or filter other agents, including experimental harness agents.
- [ ] Bookmarks bar, extensions, and personal profile hidden

## During the take

- [ ] Show the research plan before cutting
- [ ] Use the **~90 seconds later** card and narrate the jump
- [ ] Narrate the pilot-design pre-run disclosure
- [ ] Don't quote numbers that aren't on screen
