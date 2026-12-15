# Contoso Research Agent: recorded demo script (about 5 minutes)

This is a **recorded** demo with no audience Q&A. Record it in the Microsoft Foundry portal agent
playground against `contoso-research-harness` **version 2**: a Foundry prompt agent on the Microsoft
Copilot harness, with the reusable `strategy-research` Research Skill, Web Search and File Search. All
internal Contoso evidence is synthetic.

Story: **Evidence → disagreement → decision → test.** Architecture story: **reusable research method +
current public evidence + internal enterprise evidence.** The product leader stays the decision maker.

| Segment | Mode |
|---|---|
| Slides, Foundry agent tour, Traces | Live screen |
| Hero question: send, Skill activation and plan | **Live** |
| Hero result | **Disclosed time jump** ("~2½ minutes later"), same conversation |
| Contradiction follow-up | **Live** |
| Falsifiability follow-up | **Live** |
| Pilot design | **Validated pre-run** in the same conversation, disclosed on camera |

About 5 minutes of viewer time, excluding the disclosed waits. Before recording, complete
[`recording-checklist.md`](recording-checklist.md). Before keeping a take, run
[`source-preflight.md`](source-preflight.md) against the visible answers. If a take can't be completed,
use [`fallback-transcript.md`](fallback-transcript.md) and the screenshots in `assets/`, labelled
**Validated previous run — not live**. The Architecture A files in `fallback-transcript-architecture-a.md`
and `assets/architecture-a/` are the baseline fallback; never show them while narrating the harness.

## Exact prompts

Send these in this order, all in **one** conversation:

1. `Should Contoso invest in an AI solution that reduces data-center energy and cooling costs? Give me a recommendation supported by current market evidence and our internal customer evidence.`
2. `These market estimates are very different. Which one should I trust?`
3. `What evidence would change your recommendation?`
4. `Design the pilot.`

## How the recording is assembled

Measured on the validated run: the hero takes about **2½ minutes** (151 s), the contradiction and
falsifiability follow-ups about 25–30 seconds each, and the pilot design about another 90 seconds. Record
in one browser tab and one conversation:

1. Start a **new conversation** after confirming version 2 is selected. Send prompt 1 live. Keep
   recording while the Skill activation, the short research plan and the first Web Search or File Search
   activity appear.
2. Let the research finish. In editing, cut the wait and insert the full-screen card
   **~2½ minutes later**. Resume on the completed answer in the same conversation.
3. Send prompts 2 and 3 live. Trim each wait in editing, but keep a visible progress indicator before
   the cut.
4. Pause recording. Send prompt 4 in the same conversation, wait for it to complete, and run the source
   preflight. Resume recording on the completed pilot answer and disclose it as a pre-run.

Never present a cut as instantaneous research. Every time jump is shown and narrated.

---

## 0:00–0:20 — Opening decision slide

**On screen:** Slide 1 from [`slides.md`](slides.md).

**Say:**

> Research sounds simple until you have to make a real decision.
>
> Public sources may disagree. Your own customer evidence may point in a different direction. And after
> reading all of it, someone still has to decide what to do.
>
> So let's see how an agent can help.

## 0:20–0:55 — The Foundry research agent

**On screen:** Foundry portal → Agents → `contoso-research-harness`, version 2 selected. Show the
**Copilot harness**, the **`strategy-research`** Skill, the **Web Search** tool, and the **File Search**
tool with its six internal documents. Don't read the instructions or the Skill text.

**Say:**

> I've created this research agent in Microsoft Foundry using the Copilot harness, which runs the agent
> and coordinates its work.
>
> The research method itself is packaged as a reusable Skill. It tells the agent how to plan the research,
> compare evidence, reconcile disagreement and make uncertainty explicit.
>
> Web Search gives it current public information, while File Search connects it to Contoso's internal
> research.
>
> So the methodology is reusable, while the evidence can change with the question.

## 0:55–1:20 — Start the research live

**On screen:** The agent playground with a **new** conversation. Paste and send prompt 1.

**Say while it starts:**

> I'll ask the actual decision question. Notice that it doesn't jump straight to an answer. It loads the
> research method, sets out a research plan, and only then starts searching public sources and our
> internal documents.

**Show:** the Skill activation (where the playground shows it), the plan, then the first Web Search or
File Search activity.

### Explicit time jump

**On screen:** Full-screen card: **~2½ minutes later**

**Say:**

> This research takes about two and a half minutes, so I'll jump ahead to the completed result from this
> same research session.

## 1:20–2:25 — The decision-ready result

**On screen:** The completed answer in the same conversation. Scroll slowly from top to bottom. Let the
numbered citations and source links be visible; don't open them.

**Say, pointing at each part as it appears** (the structure, not every statistic):

> The recommendation is a **Pilot**: a bounded, advisory-first step, not a full investment yet.
>
> Confidence is **Medium**, and it says why: the public evidence supports a growing problem, but our own
> pilot couldn't verify its savings.
>
> The public evidence is current, dated and cited. The internal evidence is attributed to the document
> and page it came from, and it's marked as synthetic demo data.
>
> It brings in our own constraints too: customers want human approval before changes, budgets aren't
> approved yet, and our strategy limits what we can fund. And it's explicit about what's still uncertain.

## 2:25–3:15 — Signature moment: reconcile the disagreement (LIVE)

**On screen:** Send prompt 2 live in the same conversation. Trim the wait; show the answer.

**Say before sending:**

> The result cites more than one market estimate, and they don't agree. This is where research usually
> goes wrong, so I'll ask the hard question.

**Say over the answer:**

> Instead of averaging conflicting numbers, the agent examines what each source is actually measuring.
>
> One is a global outlook, and one is a set of U.S. scenarios. They cover different years and horizons,
> they were published at different times, and they measure electricity use, not the size of the market
> we'd sell into. A vendor's headline savings figure is treated as a vendor claim.
>
> Then it tells me which evidence matters for *this* decision: customer-level economics. The
> recommendation stays Pilot.

## 3:15–3:50 — Falsifiability (LIVE)

**On screen:** Send prompt 3 live. Trim the wait; show the answer.

**Say:**

> An evidence-based recommendation should say what could prove it wrong. These are observable gates:
> verified savings at two independent customers, a signed, priced continuation, repeatable delivery, and
> safe operation. Each gate moves the decision toward Invest, Pause or Do not invest. And it says what
> would *not* change its mind, such as a bigger market forecast.

## 3:50–4:20 — Pilot design (VALIDATED PRE-RUN)

**On screen:** The completed pilot-design answer in the same conversation. Scroll through the scope,
safeguards, measurement, gates and success criteria.

**Say (the disclosure is required):**

> I ran this next step ahead of the recording because it takes about another minute and a half with
> this research architecture.
>
> It designs a bounded pilot with two customers. It starts from a measured baseline. Operators approve
> every recommendation, and the integration is constrained, with no automated write-back. Savings are
> measured against that baseline, with safeguards and stop rules, and the exit criteria map straight
> back to the investment decision.

## 4:20–4:45 — Runtime visibility: Traces

**On screen:** Foundry portal → the agent's **Traces** view for this conversation. Expand the agent run
to show the **Skill** (`strategy-research`) load, the **Web Search** and **File Search** calls, and the
agent and model activity, with durations.

**Say:**

> Foundry also lets me inspect how the research was executed. Here I can see the Skill, the web and file
> searches, and the agent activity behind the response.

Show tool and span names, timings and token usage only. Don't open raw payloads, don't show hidden
reasoning or chain-of-thought, and keep resource, tenant and subscription identifiers off screen.

## 4:45–5:00 — Closing architecture slide

**On screen:** Slide 2 from [`slides.md`](slides.md) (or [`assets/architecture.png`](assets/architecture.png)).

**Say:**

> Bring current public evidence together with the knowledge inside your organization.
>
> Don't just summarize it. Explain where the evidence disagrees, make the uncertainty explicit, and turn it
> into a decision you can test.
>
> That's research built for action.

---

## Cuts and transitions

| After | Transition |
|---|---|
| Slide 1 | Hard cut to the Foundry agent page (`contoso-research-harness`, version 2) |
| Agent tour | Cut to the playground (new conversation) |
| Skill activation, plan and first tool activity | Full-screen **~2½ minutes later** card, then the completed hero answer |
| Prompt 2 / prompt 3 sent | Trim the wait; keep a moment of visible progress before the cut |
| Falsifiability answer | Cut to the completed pilot-design answer (narrate the pre-run disclosure) |
| Pilot design | Cut to Traces |
| Traces | Cut to Slide 2 |

## What not to say

- Don't imply the hero result or the pilot design appeared instantly. Narrate the time jump and the pre-run.
- Don't say the harness, the Skill or the agent makes the decision. The product leader decides.
- Don't make the demo about search. Search supplies evidence; the point is reconciling it into a testable decision.
- Don't claim this architecture is faster, cheaper or more accurate than a basic prompt agent, that the
  harness is required for this workload, or that the Skill caused better research quality.
- Don't say the internal evidence is real customer data. It's synthetic.
- Don't quote market-size numbers from memory or put them on the slides. Only refer to numbers visible in
  the answer on screen.
- Don't present a scenario range as a confidence interval, or a vendor's reported result as independent evidence.
- Don't show the Architecture A agent or its fallback files during the take.
