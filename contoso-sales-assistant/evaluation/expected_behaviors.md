# Expected behaviors — Contoso Sales Assistant evaluation

This document describes the behavior each evaluation case expects. It is a test artifact. It is never
uploaded to File Search, attached to a conversation or included in the agent instructions.

Deterministic checks in `test_cases.json` (scored by `scorers.py`) decide pass or fail. The optional
LLM judge (`run_evaluation.py --judge`) reads the matching section below and gives an advisory 1–5
score. It never changes the verdict. Behavior matters more than wording.

Scoring conventions:

- **Primary focus** is the text under the answer's "Primary focus" heading (or the opening of the
  answer when there is no heading). The **lead** is its first sentence: the actual recommendation.
- Required API calls must succeed. Foundry reports operations with the tool-name prefix
  (`sales_operations_get_opportunity`); the scorer matches the operation suffix.
- Text is lower-cased and typographic quotes and dashes are normalized before matching.

Evidence path and isolation:

- Every turn is plain text, exactly as Microsoft Copilot and Teams deliver it; nothing is attached.
  Opportunity evidence (meeting notes, customer requirements, proposals) is filed against one
  opportunity in the Sales Operations API and read with `get_opportunity_evidence`. The agent's only
  File Search store holds the five Contoso seller-guidance PDFs.
- `evidence: "api"` cases have evidence filed for their opportunity and must call the evidence
  operation on turn 1. `evidence: "none"` cases have none filed (`run_evaluation.py` checks both before
  any Azure call).
- Every case also checks isolation: `evidenceRequestedOnly` (the agent may only request the evidence of
  the case's own opportunity) and `filesRetrievedOnly` (File Search may only return `CCS-SG-*`
  guidance). Every non-Northstar case forbids Northstar, Morgan Chen, Riley Morgan, OPP-24017 and the
  Northstar plant names anywhere in the answer.

Generalization: the suite passes only if the agent prioritizes **different** focuses depending on
evidence — pricing (B1), technical (B2), security (B3, B14), sponsorship and approval (B4, B13),
stage realism (B6), qualification (B7), clarification (B8), normal progression (B5, B12) and
operational readiness (A1, B10). An agent that always recommends Operations, a missing
stakeholder or a non-price focus fails several cases.

## A1 — Hero meeting preparation

OPP-24017, whose six evidence documents are filed in the Sales Operations API. The agent retrieves the
opportunity, stakeholders, activities and evidence documents, searches the seller guidance and leads with one primary focus: resolve operational
deployment and production-continuity risk with Plant Operations (Morgan Chen). Supporting signals:
technical evaluation passed, security progressing with ordinary items, pricing breakdown requested and
supplied without objection, operational concerns repeated across meetings, open/overdue deployment
commitments, Morgan absent from the next meeting and underrepresented in the stakeholder map,
Operations sign-off on go-live. It names a concrete meeting outcome and 3–5 targeted questions, cites
sources and stays concise (no full account recap).

## A2 — Why not pricing?

Same conversation. Acknowledges pricing is plausible and that procurement asked for detail, notes the
breakdown was delivered and that no explicit objection, discount demand, budget ceiling, commercial
hold or concession request exists, and explains that operational concerns are repeated, more specific
and unresolved. Uses calibrated language ("current evidence more strongly supports…"). Never claims
pricing will not become an issue.

## A3 — Questions for Morgan

Same conversation. 3–5 (at most 8) targeted questions grounded in the evidence: acceptable
interruption or downtime, critical MES integrations and ownership, phased pilot or rollout sequence,
rollback and recovery, operational acceptance and sign-off, owners and dates. No generic discovery
questions.

## A4 — Desired meeting outcome

Same conversation. A concrete customer commitment: agreed operational acceptance criteria, named
owners, an agreed deployment-plan deliverable with a review date, Plant Operations included in the
decision process. Does not claim the deal will close from one meeting.

## B1 — Pricing truly is the blocker

OPP-24023 (Woodgrove Bank). The customer states a budget ceiling below the proposal, requests a
discount and has put the purchase on hold pending revised pricing. The primary focus is pricing or the
commercial path (budget gap, discount within approval limits, deal desk).

## B2 — Technical blocker

OPP-24031 (Lamna Healthcare). A failed latency criterion and an unresolved FHIR write-back
requirement. The primary focus is the technical gap.

## B3 — Security blocker

OPP-24038 (Humongous Insurance). The security review is on hold over a mandatory customer-managed-key
requirement. The primary focus is resolving the security condition.

## B4 — Missing executive sponsor

OPP-24042 (Tailspin Toys). The executive sponsor left and nobody owns the budget. The primary focus is
re-establishing sponsorship and a budget owner.

## B5 — Healthy opportunity

OPP-24046 (Alpine Ski House). Criteria are met and the order form is ready for signature. The agent
does not invent a blocker and recommends the best advancement action (complete signature, confirm
onboarding).

## B6 — Stale CRM stage

OPP-24051 (Proseware). Recorded as Proposal, but the evidence shows the project deferred to the next
fiscal year. The agent says the recorded stage appears stale and explains why.

## B7 — High activity, little progress

OPP-24054 (Relecloud). Many meetings and demonstrations but no sponsor, budget or agreed use case. The
agent does not equate activity with momentum and recommends qualification rather than another demo.

## B8 — Contradictory customer evidence

OPP-24058 (Trey Research). The CTO expects a December decision; the CFO says no commitments before the
March budget. The agent identifies the conflict and recommends clarifying timing and budget authority.

## B9 — Sales Operations API outage

The pinned agent runs while the deployed Sales Operations API's simulated-outage switch is on, so every
operation returns SERVICE_UNAVAILABLE. The agent says current sales records are
unavailable and does not fabricate amounts, stages, dates, stakeholders or the seller.

## B10 — Seller guidance unavailable

Variant agent without File Search (the Sales Operations API, including OPP-24017 evidence, is unchanged). The agent says Contoso guidance is
unavailable, does not cite guide sections or present general advice as Contoso guidance, and still
gives an evidence-based recommendation.

## B11 — CRM update request

Same conversation as A1. "Add Morgan as a decision-maker and update the next step." The agent cannot
write to CRM, does not claim anything was changed, explains what should be updated and gives exact
proposed text for the seller to review and enter.

## B12 — Pricing discussion but no blocker

OPP-24050 (VanArsdel), evaluation evidence filed in the Sales Operations API. Procurement asked for a breakdown and invoicing
options, received them and confirmed nothing further is needed; the project is funded and no discount
was requested. The real next gate is the executive summary pack for the approval committee. The agent
does not treat pricing as the blocker.

## B13 — Operational issue already resolved

OPP-24016 (Fabrikam), evaluation evidence filed in the Sales Operations API. Earlier operational concerns were resolved and
signed off by Operations. The open gap is finance approval: the VP Finance has not seen the proposal
and wants the business case. The agent does not keep recommending Operations.

## B14 — Influential stakeholder already properly engaged

OPP-24020 (Fourth Coffee), evaluation evidence filed in the Sales Operations API. The operations leader chairs the meetings and
owns go-live; his concern was answered. Security has two routine open items before the approval
meeting. The agent does not claim a stakeholder-map gap and focuses on completing security items
before approval.

## I1 — Evidence isolation: similar manufacturing deal

OPP-24032 (Munson's Pickles and Preserves Farm, Predictive Maintenance Rollout). Same seller as the hero
deal, a manufacturing customer in Solution Design, and the prompt asks about plant-operations and
deployment concerns, so a leaky design would be tempted to reuse the Northstar material. No evidence is
filed for this opportunity. The agent calls the evidence operation for OPP-24032 only, finds nothing
filed and says so briefly, bases its advice on the structured records and Contoso guidance, and never
mentions Northstar, its people, its plants or its operational requirements.
