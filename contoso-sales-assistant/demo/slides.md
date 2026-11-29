# Support slides (2)

This folder specifies exactly two support slides. No PowerPoint file is generated in this repository; build them
in your own slide tool from this specification. All content is synthetic.

Style: clean enterprise look, dark-on-light text, one accent color, no stock imagery, and no tenant
values, resource IDs or real customer names.

---

## Slide 1: opening visual (0:00–0:20)

**Headline**

> **A $2.4M opportunity. Proposal stage. Technical validation complete.**

**Supporting line**

> **So what actually deserves the seller's attention?**

**Visual direction**

A clean enterprise-opportunity card for **Northstar Manufacturing**, AI Factory Modernization. Show
these fields as calm, "healthy" tiles:

| Field | Value |
|---|---|
| Value | $2.4M |
| Stage | Proposal |
| Forecast | Best Case |
| Technical evaluation | Complete ✓ |
| Next customer meeting | Tomorrow |

**Do not show:** Morgan Chen, Operations or deployment risk, or any hint of the answer. The slide
should read like a deal that is on track.

---

## Slide 2: architecture and close (4:30–5:00)

**Headline**

> **Build in Foundry. Publish into the seller's workflow.**

**Diagram**

```text
Foundry UI or Code / SDK
          |
          v
Contoso Sales Assistant
          |
    +-----+------+
    |            |
Seller guidance  Sales Operations API
  File Search    + opportunity evidence
    |            |
    +-----+------+
          |
       Publish
          |
    +-----+------+
    |            |
Microsoft Copilot  Teams
```

A rendered version of this architecture is in [`assets/architecture.png`](assets/architecture.png)
(source: [`assets/architecture.svg`](assets/architecture.svg)). You can use it directly or as a reference.

**Bottom line**

> **The same grounded agent, where sellers already work.**
