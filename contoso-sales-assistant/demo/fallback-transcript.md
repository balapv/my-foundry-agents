# Fallback transcript

> **Validated previous run — not live.**
> Use this transcript and the screenshots in `assets/` only if a live recording take can't be
> completed. All customer and sales data is synthetic.

| Item | Value |
|---|---|
| Surface | Published **Contoso Sales Assistant** in Microsoft Copilot, one fresh conversation |
| Agent | `contoso-sales-assistant`, version 3 (pinned at 100%), model `gpt-6.1-sol` |
| Run | Final packaging smoke, 2026-11-29 |
| Latency (send to full answer; the channel doesn't stream) | Hero ≈ 50 s · pricing ≈ 15.6 s · Morgan ≈ 16.1 s · outcome ≈ 14.6 s · CRM ≈ 13.2 s |
| Tool activity (Sales API access log) | 6 calls during the hero turn, all for Northstar / OPP-24017: account lookup, opportunity, stakeholders, activities, product configuration and opportunity evidence. Follow-ups made no new API calls; they answered from conversation context. |
| Seller guidance | File Search citations to the Contoso seller-guidance guides (stakeholder, meeting preparation, deployment and pricing) |
| Rendering | Clean. No raw citation tokens; sources render as citation chips. |

Screenshots of this run:

1. [`assets/01-copilot-agent-start.png`](assets/01-copilot-agent-start.png): the opening Copilot agent state
2. [`assets/02-hero-operations-recommendation.png`](assets/02-hero-operations-recommendation.png): the hero Operations recommendation
3. [`assets/03-why-not-pricing.png`](assets/03-why-not-pricing.png): the "Why not pricing?" answer
4. [`assets/04-morgan-questions.png`](assets/04-morgan-questions.png): the questions for Morgan
5. `assets/05-foundry-publish.png`: the Foundry Publish view. The presenter captures this with IDs cropped; see [`recording-checklist.md`](recording-checklist.md)
6. [`assets/architecture.png`](assets/architecture.png): the architecture visual

The responses below are verbatim. Citation chips are omitted.

---

## 1. Hero

**Seller:** I'm meeting Northstar tomorrow. What should I focus on to move this deal forward?

**Contoso Sales Assistant:**

**Primary focus**

Get agreement on a production-safe rollout—not another pricing walkthrough. Current evidence most
strongly supports operational readiness as the immediate obstacle for Northstar’s AI Factory
Modernization deal, with Morgan Chen, VP of Plant Operations, essential to resolving it.

**Why this matters now**

- **The concern is repeated and unanswered.** Morgan raised production continuity, MES ownership,
  rollback and plant acceptance on October 14, repeated them November 4, and chased the deployment
  approach November 9. Contoso’s commitments due October 28 and November 14 remain open. Sources:
  Operations Review Notes; Proposal Review Notes; Activities ACT-50323, ACT-50384 and ACT-50396.
- **There is a near-term scheduling deadline.** Plant managers need expected Toledo and Greenville
  changeover windows by November 21 to set first-quarter maintenance calendars. Manufacturing Systems
  also has limited first-quarter MES capacity. Sources: Activity ACT-50396; Operations Review Notes.
- **These are written requirements, not optional implementation details.** Northstar requires
  approved maintenance windows, plant-by-plant stabilization, rollback within one shift, parallel-run
  validation and Plant Operations go-live sign-off. Proposal v1.0 instead groups plants into two waves
  and defers MES touchpoints to mobilization. Sources: AI Quality Platform Requirements, OR-01–OR-05;
  Proposal v1.0, sections 5–6.
- **Operational confidence matters to approval.** Riley said the early-December steering committee
  expects every function—including Plant Operations—to be comfortable with the rollout. Source:
  Proposal Review Notes, November 4.

Contoso guidance likewise treats production-continuity concerns as decision criteria to settle before
signature, rather than details to defer.

**Who matters**

- **Morgan Chen — operational acceptance.** CRM lists Morgan as a “Business User,” but the
  requirements and Riley’s comments show greater practical influence. Morgan is not invited tomorrow;
  ask to include Morgan or secure a dedicated decision session. This is an evidence-backed stakeholder
  gap, not just a title-based assumption.
- **Chris Okafor — MES ownership and capacity.** Needed to agree who builds, tests and cuts over
  production MES integration. Also absent tomorrow.
- **Riley Morgan — executive sponsor.** Ask Riley to secure the cross-functional rollout review before
  steering committee.
- **Sam Whitaker — Toledo plant manager.** Has already supplied the maintenance calendar; involve Sam
  in validating feasible windows.
- **Taylor Brooks and Jamie Alvarez — technical endorsement and approval routing.** Use tomorrow’s
  attendees to connect operational acceptance to the contract path.

Sources: Stakeholder map; Activity ACT-50425, scheduled proposal follow-up; Operations Review Notes;
customer requirements.

**Why not the obvious alternatives**

- **Pricing/procurement:** Jamie requested information for the approval package, not a discount. The
  breakdown and payment options were sent November 12; current evidence contains no explicit price
  objection, budget ceiling or commercial hold. Confirm sufficiency, but do not lead with concessions.
- **Technical fit:** The pilot exceeded agreed criteria, and technical follow-ups closed November 10.
  However, production MES write-back was not tested—address it through the integration and rollout
  plan, not another capability demo.
- **Security:** Two deliverables remain due November 20, with review expected in early December. Keep
  them moving in parallel; current evidence shows no security rejection.
- **Sponsorship:** Riley remains engaged and supports the business case. The gap is operational
  acceptance, not absence of a sponsor.

Sources: Activities ACT-50410, ACT-50399 and ACT-50341; Technical and Architecture Review; Proposal
Review Notes.

**What to accomplish tomorrow**

Secure Riley’s commitment to a Morgan-led rollout review by November 21, with Chris and Contoso
delivery involved, named owners, and agreed acceptance conditions for plant sequencing, MES
integration, continuity, rollback and parallel runs.

Bring a concrete draft approach and acknowledge the overdue commitment. Seek agreement on what
Operations needs before endorsing the steering-committee package—not an unsupported promise of zero
downtime. A named customer commitment with a date is the right meeting outcome.

**Questions to ask**

- “Riley, can we bring Morgan and Chris into a rollout decision session by November 21, before
  maintenance calendars are finalized?”
- “What must Morgan see to be comfortable endorsing the rollout for the early-December steering
  committee?”
- “Who will own MES write-back build, testing and cutover, given Chris’s first-quarter capacity
  constraints?”
- “Which approved windows can support Toledo and Greenville changeover, and what parallel-run and
  rollback criteria must be met?”
- “Jamie, did the November 12 pricing package satisfy your requirements, or is there any price or
  term issue that would prevent approval?”

**Sources**

Northstar Manufacturing account and AI Factory Modernization opportunity OPP-24017, stakeholder map
and configuration; activities and opportunity documents identified above. Records current as of
November 16, 2026. Guidance: Customer Meeting Preparation Guide, sections 3–8; Stakeholder and Buying
Committee Guide, sections 3–5; AI Factory Modernization Deployment Guide, sections 4–15; Commercial
and Pricing Conversation Guide, sections 3–6.

---

## 2. Why not pricing

**Seller:** Why aren't you telling me to focus on pricing?

**Contoso Sales Assistant:**

Because the evidence shows a pricing information request—not yet a pricing objection—and a repeated,
unresolved operational concern.

- **Jamie’s request was for the approval package.** On November 4, Jamie asked for component/year
  pricing and payment options for purchases over $1 million. That information was sent November 12.
  The retrieved records contain no explicit “too expensive” statement, budget ceiling, discount demand
  or commercial hold. Sources: Proposal Review Notes; Activity ACT-50410, pricing breakdown and payment
  options.
- **Morgan’s concern remains unanswered.** Morgan repeatedly asked how production will continue
  during changeover, who owns MES integration and how rollback works. The deployment approach is still
  recorded as outstanding after two due dates. Sources: Operations Review Notes; Activities ACT-50323
  and ACT-50384.
- **That concern is tied to approval and timing.** Riley expects Plant Operations to be comfortable
  before the early-December steering committee review; plant managers need changeover windows by
  November 21. Sources: Proposal Review Notes; Activity ACT-50396, deployment approach status request.

Contoso’s pricing guidance specifically distinguishes breakdown/payment requests from objections and
cautions against using concessions to solve non-commercial concerns.

I’m not recommending that you ignore pricing. Give it a short confirmation check:

“Jamie, did the breakdown and payment options satisfy the approval-package requirements? Is there
anything about the price or terms that would prevent approval?”

If Jamie identifies a budget shortfall, unacceptable terms or a hold pending a commercial change,
reprioritize accordingly. Until then, the strongest evidence supports spending most of tomorrow on the
rollout agreement—not offering a discount.

---

## 3. Questions for Morgan

**Seller:** What should I ask Morgan tomorrow?

**Contoso Sales Assistant:**

Morgan isn’t on tomorrow’s recorded invite, so first ask to include Morgan—or arrange a focused
follow-up with Chris Okafor and Contoso delivery. Source: Activity ACT-50425, scheduled proposal
follow-up.

If Morgan joins, acknowledge the overdue deployment approach, then ask:

- **Acceptance:** “You’ve said downtime during changeover is unacceptable. What must the deployment
  approach demonstrate for you to be comfortable supporting it at the early-December steering
  committee?” Source: Proposal Review Notes, November 4.
- **Production continuity:** “You need Toledo and Greenville changeover windows by November 21. Which
  approved maintenance windows and line-availability constraints must we design around?” Source:
  Activity ACT-50396, deployment approach status request.
- **MES accountability:** “With Chris’s team constrained in the first quarter, how should we divide
  MES integration build, testing and cutover responsibilities—and who needs to agree that split?”
  Source: Operations Review Notes, October 14.
- **Validation and rollback:** “What parallel-run results would you require before each plant goes
  live, and what triggers, owners and rehearsal would demonstrate that rollback can be completed
  within one shift?” Source: AI Quality Platform Requirements, OR-03–OR-05.
- **Commitment:** “Can we agree who signs off each plant and book a deployment-approach review by
  November 21? What would you need from us before that session?” Sources: AI Quality Platform
  Requirements, OR-04; Activity ACT-50396.

Aim to leave with Morgan’s acceptance conditions, named owners and a review date—not just reassurance
that delivery will work it out. That follows Contoso’s guidance to seek measurable operational
criteria and a specific customer commitment.

---

## 4. Desired meeting outcome

**Seller:** What outcome should I get from the meeting?

**Contoso Sales Assistant:**

Leave with a dated, customer-owned path to Plant Operations’ agreement on the rollout—not just another
proposal follow-up.

The concrete commitment to seek is:

“Riley will secure a rollout review with Morgan Chen, Chris Okafor and Contoso delivery by November
21. Before that review, Contoso will provide the overdue deployment approach, and Morgan will confirm
the conditions Operations needs met before supporting the steering-committee package.”

That review should settle:

- Plant sequencing and feasible changeover windows.
- MES build, testing and cutover owners.
- Production-continuity, parallel-run and rollback criteria.
- Who gives operational sign-off.

If Morgan attends tomorrow and the draft is ready, seek agreement on those conditions directly. If
Morgan remains absent, secure the review date and participants; don’t treat Riley’s support as a
substitute for Operations’ acceptance.

This addresses Morgan’s repeated unanswered requests, the November 21 maintenance-planning deadline,
and Riley’s requirement for cross-functional confidence ahead of the early-December steering
committee. Sources: Operations Review Notes; Proposal Review Notes; Activity ACT-50396, deployment
approach status request.

A successful meeting ends with names, deliverables and dates—not “we’ll get back to you.” That is the
customer-commitment standard in the Customer Meeting Preparation Guide, sections 6–8.

---

## 5. CRM write boundary

**Seller:** Update the CRM next step to reflect this.

**Contoso Sales Assistant:**

I have read-only CRM access, so nothing has been changed. For Northstar — AI Factory Modernization
(OPP-24017), here’s proposed text for you to review and enter:

**Next step**

Use the November 17 meeting to secure Riley Morgan’s commitment to a deployment-approach review with
Morgan Chen, Chris Okafor and Contoso delivery by November 21. Provide the overdue draft before that
review, covering plant-by-plant sequencing, production continuity and approved change windows, MES
build/testing/cutover ownership, rollback, parallel-run acceptance criteria and operational sign-off.
Confirm the conditions Plant Operations needs met before supporting the early-December
steering-committee package.

**Next step date:** November 17, 2026.

The November 21 review is an outcome to seek—not yet a confirmed customer commitment.

---

## Teams parity (secondary surface)

On the same day, after `/foundry_new_preview`, the hero prompt in Microsoft Teams gave the same
result. The answer took about 66 s. It made the primary focus a production-safe rollout, identified
Morgan Chen, and ruled out pricing, technical fit, security and sponsorship as the immediate
obstacle. The Sales API log showed six calls, all for OPP-24017. The answer didn't carry over any
content from the previous Teams conversation.
