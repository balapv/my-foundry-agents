# Slide specifications

There are exactly two slides. This repository has no deck-generation workflow, so these are
specifications only. If a deck is built later, use native, editable shapes and text for the
architecture (not a pasted image). [`assets/architecture.svg`](assets/architecture.svg) is the reference
layout.

## Slide 1 — Decision

Small label (top-left, caps, muted):

**CONTOSO STRATEGY & VENTURES**

Headline:

**Data-center energy demand is rising. AI promises lower cooling and power costs.**

Question (large, centered):

**Should Contoso enter this market?**

Supporting line (muted, bottom):

**Current market evidence · Internal customer signals · Contoso capabilities**

Must not include:

- market-size numbers or any public statistic
- the recommendation
- the expected pilot

Those come from the live research.

## Slide 2 — Research architecture

Headline:

**Research is more than collecting sources.**

Architecture (Architecture A only):

```text
Current public evidence       Internal Contoso evidence
      Web Search                    File Search
            \                         /
             \                       /
              Microsoft Foundry
                Prompt Agent
                    |
          Plan · Search · Compare
          Reconcile · Recommend
                    |
          Decision-ready research
                    |
           Product leader decides
```

Bottom line:

**Find the evidence. Explain the disagreement. Make the decision criteria explicit.**

Notes:

- Web Search = current public evidence. File Search = internal Contoso evidence (six synthetic
  documents).
- The basic Foundry prompt agent does the reasoning and synthesis. The product leader is the decision
  authority.
- Don't show the Copilot harness or Deep Research benchmark on this slide.
