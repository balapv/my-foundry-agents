# Contoso Sales Assistant: recorded demo script (about 5 minutes)

This is a **recorded** demo. Trim the model's wait time in editing; don't narrate over a frozen screen
for longer than needed. If a take goes wrong, stop, reset (fresh chat), verify and record again. Don't
record troubleshooting. See [`troubleshooting.md`](troubleshooting.md).

Before recording, complete [`setup-checklist.md`](setup-checklist.md) and
[`recording-checklist.md`](recording-checklist.md). Slide content is in [`slides.md`](slides.md).

| Time | Scene | On screen |
|---|---|---|
| 0:00–0:20 | Opening visual | Slide 1 |
| 0:20–0:50 | Microsoft Foundry | Foundry agent page |
| 0:50–2:20 | Microsoft Copilot hero | Published agent in Microsoft Copilot |
| 2:20–3:00 | Signature reasoning moment | Same Copilot chat |
| 3:00–3:40 | Make it actionable | Same Copilot chat |
| 3:40–4:10 | Publishing reveal | Foundry Publish view |
| 4:10–4:30 | Observability | Foundry Traces / Monitor |
| 4:30–5:00 | Architecture and close | Slide 2 or `assets/architecture.png` |

---

## 0:00–0:20 — Opening visual

**On screen:** Slide 1.

> **Northstar Manufacturing**
> **$2.4M opportunity · Proposal stage**
> **Technical evaluation successful**
>
> **So what actually deserves the seller's attention?**

**Narration:**

> "This is Northstar Manufacturing: a $2.4 million AI Factory Modernization opportunity in Proposal
> stage. The technical evaluation went well, and the CRM next step is about pricing and the path to
> contract. On paper it looks like a healthy late-stage deal. The seller, Avery, is meeting Northstar
> tomorrow. So what actually deserves the seller's attention?"

Do not mention Operations, Morgan or any risk yet.

## 0:20–0:50 — Microsoft Foundry

**On screen:** Foundry, agent `contoso-sales-assistant`. Briefly show:

1. The prompt agent (version 3) and its instructions.
2. **File Search** with the seller-guidance knowledge.
3. The **Sales Operations API** OpenAPI tool.

**Narration:**

> "Here's the agent in Microsoft Foundry. It's a prompt agent. There's no custom orchestration runtime
> to build or host, because Foundry manages the agent for me. Reusable seller guidance comes in
> through File Search. CRM facts and the documents filed against an opportunity come in through tools on the
> Sales Operations API. I built this one in code, but I could define the same agent here in the UI.
> Now let's use it the way a seller would."

## 0:50–2:20 — Microsoft Copilot hero

**On screen:** the published **Contoso Sales Assistant** in Microsoft Copilot, in a **fresh**
conversation. Type:

> I'm meeting Northstar tomorrow. What should I focus on to move this deal forward?

**Narration during the wait (about 40–55 s; trim in editing):**

> "Notice that the seller isn't asking for an opportunity summary. They're asking what to focus on.
> The agent retrieves the opportunity, the stakeholders and the activity history from the sales
> system, along with the documents filed for this opportunity. It can compare those structured CRM
> facts with the opportunity evidence and with Contoso's seller guidance. The goal is to prioritize the
> strongest signal right now."

Don't narrate the model's hidden reasoning; describe what it retrieves.

**When the answer arrives:** scroll to the primary focus and the stakeholders. Point to:

- **Operational deployment and production continuity:** a production-safe rollout.
- **Morgan Chen, VP Plant Operations.**

> "Here's the contrast. The CRM next step is about pricing. But the agent found stronger evidence that
> Operations acceptance is the immediate issue: Morgan Chen, the VP of Plant Operations, has raised
> production continuity, MES ownership and rollback repeatedly, and Contoso's answer is overdue.
> And Morgan isn't even on tomorrow's invite."

## 2:20–3:00 — Signature reasoning moment

Type in the **same** conversation:

> Why aren't you telling me to focus on pricing?

**Highlight (about 15 s response):**

- Pricing was discussed: procurement asked for a breakdown, and the breakdown was delivered.
- There is no explicit price objection, ceiling, discount demand or commercial hold.
- The Operations concerns are repeated, specific and unresolved; commitments are overdue.
- The technical evaluation succeeded.

**Narration:**

> "This is the key moment. The agent isn't just summarizing CRM fields or repeating the recorded next
> step. It's comparing competing explanations for deal risk and prioritizing the one best supported by
> the evidence."

## 3:00–3:40 — Make it actionable

Type:

> What should I ask Morgan tomorrow?

Highlight the targeted questions:

- production continuity
- downtime and change windows
- MES ownership
- phased rollout and parallel run
- rollback
- operational sign-off

Optionally type:

> What outcome should I get from the meeting?

Focus on:

- acceptance criteria
- named owners
- a dated next step
- a customer-owned path to Operations acceptance

> "That's a meeting plan the seller can use tomorrow: the right person, the right questions, and a
> concrete customer commitment to leave with."

## 3:40–4:10 — Publishing reveal

**On screen:** back in Foundry, the agent's **Publish** view, showing Microsoft Copilot and Microsoft
Teams. Don't show app IDs or tenant values.

**Narration:**

> "The seller didn't need to come to Foundry to use this agent."

> "Foundry is where I build, ground, version, evaluate and publish the agent. The seller uses that same
> agent in Microsoft Copilot, where they're already working."

> "The same agent is also published to Microsoft Teams."

Don't run the conversation again in Teams.

## 4:10–4:30 — Observability

**On screen:** the Foundry trace or monitor view for the published conversation, if it's clean. Point
briefly at:

- opportunity lookup
- stakeholder data
- activities
- opportunity evidence
- File Search seller guidance

> "And the published interaction stays observable from the same Foundry agent lifecycle: what was
> looked up, which evidence was read, and which guidance was used."

Don't open raw JSON. If the trace view isn't clean on recording day, skip this scene and extend the
close.

## 4:30–5:00 — Architecture and close

**On screen:** Slide 2, or [`assets/architecture.png`](assets/architecture.png).

```text
Build / manage in Microsoft Foundry
            |
   Prompt agent v3
            |
      +-----+------+
      |            |
Seller guidance   Sales Operations API
 File Search       + opportunity evidence
      |            |
      +-----+------+
            |
      Publish once
            |
     +------+------+
     |             |
Microsoft Copilot  Teams
     |
  Seller workflow
```

**Narration:**

> "The CRM told me where the deal was. The agent helped me understand what actually matters next."

> "Build and manage the agent in Foundry. Ground it in enterprise knowledge. Connect it to business
> systems. Publish that same agent into the experiences where sellers already work."

Stop.
