# Slide specifications

There are exactly two slides. This repository doesn't own or generate the deck: the polished
`Contoso_Research_Agent_Demo.pptx` is maintained separately, so these are specifications only. Use
native, editable shapes and text for the architecture (not a pasted image).
[`assets/architecture.svg`](assets/architecture.svg) is the reference layout.

## Slide 1 — Decision

No material change from the approved Slide 1.

Small label (top-left, caps, muted):

**CONTOSO STRATEGY & VENTURES**

Headline (two lines):

**Data-center energy demand is rising.**
**AI promises lower cooling and power costs.**

Question (large, centered):

**Should Contoso enter this market?**

Status (small pill or tag):

**DECISION PENDING**

Supporting evidence categories (muted, bottom):

**Current market evidence · Internal customer signals · Contoso capabilities**

Must not include:

- market-size numbers or any public statistic
- the recommendation
- the expected pilot

Those come from the live research.

## Slide 2 — Research architecture (Copilot harness)

Headline:

**Research is more than collecting sources.**

Architecture (the recording architecture only):

```text
Reusable research method     Current public evidence     Internal Contoso evidence
   strategy-research               Web Search                   File Search
    Research Skill
           \                          |                          /
            \                         |                         /
                          Microsoft Foundry
                     Copilot harness · Research Agent
                                  |
              Plan · Search · Compare · [Reconcile] · Recommend
                                  |
                       Decision-ready research
                                  |
                        Product leader decides
```

Closing statement:

**Find the evidence. Explain the disagreement. Make the decision criteria explicit.**

Final small line:

**Research built for action.**

Notes:

- The Research Skill contains the **method**: planning, source quality, evidence comparison,
  disagreement reconciliation, calibrated uncertainty, falsifiability and decision criteria. Web Search
  and File Search provide the **evidence**. Make that distinction visible (for example, label the Skill
  box "The method" and the two search boxes "The evidence").
- Web Search = current public evidence. File Search = internal Contoso evidence (six synthetic
  documents).
- The Copilot harness runs and coordinates the agent; the agent reasons and synthesizes. The product
  leader is the decision authority.
- Give **Reconcile** subtle emphasis (a slightly stronger outline or tint), because reconciling
  conflicting credible evidence is the signature behavior in the demo.
- Don't show Architecture A, the bake-off, performance numbers or market statistics on this slide.

## PowerPoint changes required (`Contoso_Research_Agent_Demo.pptx`)

Slide 1: **no change required.**

Slide 2: update the architecture from the basic prompt agent to the harness architecture.

| Element | Current (Architecture A) | Change to |
|---|---|---|
| Headline | Research is more than collecting sources. | Unchanged |
| Input boxes | Two: Current public evidence / Web Search; Internal Contoso evidence / File Search | **Three**: add, on the left, **Reusable research method** / **strategy-research** / **Research Skill** (labelled "The method"). Keep the two evidence boxes (labelled "The evidence"). |
| Center box | Microsoft Foundry / Prompt Agent | **Microsoft Foundry** / **Copilot harness** / **Research Agent** |
| Process row | Plan · Search · Compare · Reconcile · Recommend | Same five steps; give **Reconcile** subtle emphasis |
| Output | Decision-ready research → Product leader decides | Unchanged |
| Closing statement | Find the evidence. Explain the disagreement. Make the decision criteria explicit. | Unchanged |
| Final small line | (none) | Add **Research built for action.** |
| Any "basic prompt agent" or "no custom orchestration" caption | Present if used | Remove |
