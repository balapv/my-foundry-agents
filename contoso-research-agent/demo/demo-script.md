# Contoso Research Agent: recorded demo script (about 5 minutes)

This is a **recorded** demo with no audience Q&A. Record it in the Microsoft Foundry portal agent
playground against `contoso-research-agent` **version 4** (Web Search + File Search, no Copilot
harness). All internal Contoso evidence is synthetic.

| Segment | Mode |
|---|---|
| Slides, Foundry agent tour, Trace | Live screen |
| Hero question: send and plan | **Live** |
| Hero result | **Disclosed time jump** ("~90 seconds later"), same conversation |
| Contradiction follow-up | **Live** |
| Falsifiability follow-up | **Live** |
| Pilot design | **Validated pre-run** in the same conversation, disclosed on camera |

Before recording, complete [`recording-checklist.md`](recording-checklist.md). Before keeping a take, run
[`source-preflight.md`](source-preflight.md) against the visible answers. If a take can't be completed,
use [`fallback-transcript.md`](fallback-transcript.md) and the screenshots in `assets/`, labelled
**Validated previous run — not live**.

## Exact prompts

Send these in this order, all in **one** conversation:

1. `Should Contoso invest in an AI solution that reduces data-center energy and cooling costs? Give me a recommendation supported by current market evidence and our internal customer evidence.`
2. `These market estimates are very different. Which one should I trust?`
3. `What evidence would change your recommendation?`
4. `Design the pilot.`

## How the recording is assembled

The hero takes about 75–100 seconds, and the pilot design takes about another 75 seconds. Record it in
one browser tab and one conversation:

1. Send prompt 1 live. Keep recording while the short research plan streams and the first Web Search
   or File Search activity appears.
2. Let the research finish. In editing, cut the wait and insert the full-screen card
   **~90 seconds later**. Resume on the completed answer in the same conversation.
3. Send prompts 2 and 3 live. Each takes about 25 seconds; trim the wait in editing but keep a visible
   progress indicator before the cut.
4. Pause recording. Send prompt 4 in the same conversation, wait for it to complete, and run the
   source preflight. Resume recording on the completed pilot answer and disclose it as a pre-run.

Never present a cut as instantaneous research. Every time jump is shown and narrated.

---

## 0:00–0:20 — Opening decision slide

**On screen:** Slide 1 from [`slides.md`](slides.md).

**Say:**

> Contoso Strategy & Ventures has a real investment question. Data-center energy demand is rising, and AI
> promises lower cooling and power costs. Should Contoso enter this market? To answer it, we need current
> market evidence and our own customer evidence, not either one alone.

## 0:20–0:50 — The Foundry agent

**On screen:** Foundry portal → Agents → `contoso-research-agent`, version 4 selected. Show the model,
the **Web Search** tool, and the **File Search** tool with its six internal documents. Scroll briefly
past the instructions; don't read them.

**Say:**

> This is a basic Microsoft Foundry prompt agent. It has two tools. Web Search brings in current public
> evidence. File Search brings in Contoso's internal evidence: interviews, sales signals, a prior pilot
> retrospective, our capability inventory, implementation lessons, and strategy constraints. There's no
> custom orchestration. The instructions describe how to research; the tools supply the evidence.

## 0:50–1:15 — Start the research live

**On screen:** The agent playground with a fresh conversation. Paste and send prompt 1.

**Say while it starts:**

> I'll ask the actual decision question. The agent states a short research plan first, then searches
> current public sources and our internal documents.

**Show:** the plan, then the first tool activity (Web Search or File Search).

### Explicit time jump

**On screen:** Full-screen card: **~90 seconds later**

**Say:**

> Research like this takes about a minute and a half, so I'll jump ahead to the completed result from
> this same research session.

## 1:15–2:25 — The decision-ready brief

**On screen:** The completed answer in the same conversation. Scroll slowly from top to bottom.

**Say, pointing at each section as it appears:**

> The recommendation is a **Pilot**, not a full investment yet. That's a bounded, advisory-first design
> partnership.
>
> Confidence is **Medium**, and it tells me why: the public evidence supports a growing problem, but our
> own pilot couldn't verify its savings estimate.
>
> The public evidence is current and cited. These are dated sources from public authorities and
> industry research, and the older figures are labelled as historical.
>
> The internal evidence is attributed by document and page. Customers want human-approved
> recommendations, not autonomous control, and none of the interested customers has a budget approved
> yet.
>
> It also brings in our execution constraints: telemetry gaps, integration effort, and the incubation
> limits in our own strategy guidance. And it's explicit about what's still uncertain.

## 2:25–3:20 — Signature moment: reconcile the disagreement (LIVE)

**On screen:** Send prompt 2 live in the same conversation. Trim the wait; show the answer.

**Say before sending:**

> The brief cites more than one market estimate, and they don't agree. This is where research usually
> goes wrong, so I'll ask the hard question.

**Say over the answer:**

> It doesn't average them. It explains *why* they differ. One is a global outlook, and one is a set of
> U.S. scenarios. They have different base years, different forecast horizons, and different
> assumptions, and a scenario range isn't a confidence interval.
>
> Then it tells me which framing matters for *this* decision. Neither headline forecast is Contoso's
> software market. Customer-level economics should drive the investment, and the recommendation
> stays Pilot.

## 3:20–3:55 — Falsifiability (LIVE)

**On screen:** Send prompt 3 live. Trim the wait; show the answer.

**Say:**

> A good recommendation should say what would change it. These are observable gates: verified savings at
> two independent customers, positive customer economics, a signed paid continuation, repeatable
> delivery, and safe operation. Each gate leads to Invest, Pause, or Do not invest. And it lists what
> would *not* be enough, such as one more enthusiastic interview or a bigger market forecast.

## 3:55–4:25 — Pilot design (VALIDATED PRE-RUN)

**On screen:** The completed pilot-design answer in the same conversation. Scroll through the scope,
measurement, safeguards, and scorecard.

**Say (the disclosure is required):**

> I ran this next step in the same validated conversation ahead of the recording because it takes about
> another minute.
>
> It designs a small pilot with two or three design partners. It starts with a baseline measurement.
> The integration is read-only, and operators approve every change, so the human keeps control. Savings
> are measured against that baseline. It sets safeguards and stop rules, and the exit criteria map
> straight back to the investment decision.

## 4:25–4:45 — Foundry Trace / Monitor

**On screen:** Foundry portal → the agent's **Traces** (or Monitor) view for this conversation. Expand the
agent run to show the model spans and the **Web Search** and **File Search** tool spans with their
durations.

**Say:**

> Everything you saw is observable in Foundry. Here are the agent and model spans, and here are the Web
> Search and File Search calls behind the brief. That's how a team audits where an answer came from.

Show tool and span names, timings, and token usage only. Don't open raw payloads that show internal
reasoning, and don't present any internal reasoning as chain-of-thought.

## 4:45–5:00 — Architecture and close

**On screen:** Slide 2 from [`slides.md`](slides.md) (or [`assets/architecture.png`](assets/architecture.png)).

**Say:**

> One Foundry prompt agent, Web Search for current public evidence, and File Search for internal Contoso
> evidence. The agent does the research, and the product leader makes the decision. Find the evidence,
> explain the disagreement, and make the decision criteria explicit.

---

## Cuts and transitions

| After | Transition |
|---|---|
| Slide 1 | Hard cut to the Foundry agent page |
| Agent tour | Cut to the playground (fresh conversation) |
| Plan and first tool activity | Full-screen **~90 seconds later** card, then the completed hero answer |
| Prompt 2 / prompt 3 sent | Trim the wait; keep a moment of visible progress before the cut |
| Falsifiability answer | Cut to the completed pilot-design answer (narrate the pre-run disclosure) |
| Pilot design | Cut to Traces |
| Traces | Cut to Slide 2 |

## What not to say

- Don't imply the hero result or the pilot design appeared instantly. Narrate the time jump and the pre-run.
- Don't say the internal evidence is real customer data. It's synthetic.
- Don't quote market-size numbers from memory or put them on the slides. Only show numbers the live
  research returned, with their sources.
- Don't say the agent "controls" a data center or automates cooling. The recommended pilot is advisory,
  read-only, and operator-approved.
- Don't call the recommendation guaranteed, final, or high-confidence. It's a Medium-confidence Pilot,
  and the product leader decides.
- Don't describe trace content as the model's chain-of-thought.
- Don't compare against the Copilot harness or Deep Research on camera. The architecture evaluation is
  documented in the README.
- Don't say "it searched the whole internet" or claim exhaustive coverage.
