# Recording checklist

Tick every item immediately before you record. Run the readiness command first:

```powershell
cd contoso-sales-assistant
.venv\Scripts\python.exe scripts\validate_demo.py --published --quick
```

It must end with `SALES DEMO READY`.

## Agent and publication

- [ ] `contoso-sales-assistant` **v3 is pinned at 100%**. The readiness command checks this.
- [ ] The published **Contoso Sales Assistant** is visible in Microsoft Copilot.
- [ ] The direct agent title link (kept privately in `publishing/.runtime/open-links.txt`) is saved
      as a bookmark and opens the agent.
- [ ] The stale **Contoso Sales Publish Test** entry is absent from Copilot and Teams.
- [ ] The Teams publication is present. Teams is a published destination; it isn't recorded.
- [ ] You know the Teams reset: send `/foundry_new_preview` before any Teams conversation.

## Microsoft Copilot (primary recording)

- [ ] A **fresh** Microsoft Copilot conversation is open with Contoso Sales Assistant, with no earlier
      turns.
- [ ] The Sales Assistant isn't attached to unrelated Copilot chats, and no other agent is selected.
- [ ] Prompts are ready to paste, in order:
      1. `I'm meeting Northstar tomorrow. What should I focus on to move this deal forward?`
      2. `Why aren't you telling me to focus on pricing?`
      3. `What should I ask Morgan tomorrow?`
      4. `What outcome should I get from the meeting?` (optional)

## Foundry

- [ ] The agent page is open and signed in, showing the instructions, File Search (seller guidance)
      and the Sales Operations API tool.
- [ ] The **Publish** view is ready, showing Microsoft Copilot and Teams.
- [ ] Capture `assets/05-foundry-publish.png` from the Publish view **with app IDs, tenant values and
      resource names cropped out**. It's a presenter capture; it isn't committed with IDs visible.
- [ ] **Traces / Monitor** is ready, and a recent clean conversation trace is located.

## Screen and environment

- [ ] Slides 1 and 2 are ready ([`slides.md`](slides.md)).
- [ ] Browser zoom suits a 1080p recording (100–125%).
- [ ] Notifications are suppressed: Focus Assist / Do Not Disturb, and Teams and Outlook pop-ups.
- [ ] No private resource IDs, endpoints, subscription names or tenant names are visible in tabs,
      the address bar or bookmarks.
- [ ] The fallback is ready: [`fallback-transcript.md`](fallback-transcript.md) and the
      screenshots in `assets/`.

## During the take

- A response takes about 40–55 s for the hero prompt and 13–16 s for follow-ups. Trim the waits in
  editing.
- If the answer is wrong or the channel misbehaves: **Stop take → reset/fresh chat → verify → record
  again.**
- A raw `filecite` token in an otherwise correct answer is a known channel rendering limitation.
  Decide whether it's visually acceptable; don't re-prompt repeatedly to chase cosmetics.
