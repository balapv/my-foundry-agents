# Fallback transcript (recording architecture: Copilot harness)

> **Validated previous run — not live.**
> Use this transcript and the rendered screenshots in `assets/` only if a live recording take can't be
> completed, or as the disclosed pre-run pilot-design answer. All internal Contoso evidence is synthetic.
> The Architecture A baseline fallback is kept separately in
> [`fallback-transcript-architecture-a.md`](fallback-transcript-architecture-a.md); do not show it while
> narrating the harness architecture.

| Item | Value |
|---|---|
| Surface | One sequential Foundry conversation against the saved agent (Responses API, agent endpoint) |
| Agent | `contoso-research-harness`, version 2 (pinned at 100%), model `gpt-6.1-sol` |
| Harness | Microsoft Copilot harness (`microsoft_copilot_preview`); Copilot built-in tools disabled |
| Research Skill | `strategy-research` v2, SHA-256 prefix `6023f3bad79e` |
| Instructions hash | `bb1afdd065c5` (SHA-256 prefix) |
| Tools | Web Search + File Search (six synthetic internal PDFs) + Copilot toolset (loads the Skill). No functions, code interpreter or subagents. |
| Run | Validated harness run `promo-hero-1`, 2026-12-01 UTC; all four turns completed, none replaced |
| Latency (send to completed answer) | hero 151.2 s · contradiction 25.5 s · falsifiability 27.5 s · pilot 90.1 s |
| Source-quality preflight | Passed (see [`source-preflight.md`](source-preflight.md)) |

Answers are reproduced verbatim except that the harness's inline source markers are removed: in the Foundry
playground they render as numbered, clickable citations (confirmed in the manual playground check), so the
transcript keeps the answers' own source lists and links instead. Headings inside answers are demoted two
levels; the research plan streamed before the first search is shown separately from the answer body.

Rendered screenshots of this run (sanitized; **not portal captures**; each is labelled as a validated
previous run):

1. [`assets/02-research-plan.png`](assets/02-research-plan.png): the research plan, Skill load and early tool activity
2. [`assets/03-hero-recommendation.png`](assets/03-hero-recommendation.png): the completed recommendation
3. [`assets/04-contradiction.png`](assets/04-contradiction.png): the contradiction reconciliation
4. [`assets/05-falsifiability.png`](assets/05-falsifiability.png): what would change the recommendation
5. [`assets/06-pilot-design.png`](assets/06-pilot-design.png): the pilot design
6. [`assets/architecture.png`](assets/architecture.png): the architecture visual

Portal captures (agent configuration, Skill, citations, Traces) are presenter captures; see
[`capture-list.md`](capture-list.md).

---

## Turn 1: Hero research question

**Prompt:** Should Contoso invest in an AI solution that reduces data-center energy and cooling costs? Give me a recommendation supported by current market evidence and our internal customer evidence.

*Latency 151.2 s · activity: Skill · strategy-research → Web Search → File Search → Web Search → Web Search → Web Search → Web Search → Web Search → Web Search*

**Research plan (streamed after the Skill loaded, before any search):**

> I’ll assess whether Contoso should fund a bounded pilot or a broader investment over the next 6–12 months. I’ll research energy demand and cooling economics using government and original research, competing solutions using vendor documentation, and customer demand, pilot results, delivery capabilities, and investment constraints using Contoso’s internal evidence.

**Answer:**

#### 1. Recommendation

**Pilot — invest in a capped, advisory-first incubation, not a full product launch or autonomous cooling platform.** Over the next two quarters, test operator-approved cooling recommendations plus verified energy reporting at two independent customers. Target customer-operated enterprise data centers with usable telemetry and control over their cooling plants.

The opportunity is credible; Contoso’s ability to deliver repeatable, profitable savings is not yet demonstrated.

#### 2. Confidence

**Medium.** Independent public research supports growing energy demand, and internal evidence identifies willing pilot candidates. However, savings attribution, willingness to pay, integration costs, and operating safety remain unresolved. The supplied internal documents are explicitly marked **synthetic demo evidence**; this recommendation treats them as the provided Contoso decision record, not independently verified customer research.

#### 3. Executive rationale

1. **The underlying cost pressure is growing.** IEA’s November 2026 outlook projects global data-center electricity consumption reaching approximately **1,000 TWh in 2030** under its Stated Policies Scenario. Separately, Berkeley Lab’s December 2024 bottom-up U.S. study projects **325–580 TWh in 2028**, versus an estimated **176 TWh in 2023**. These independently support the direction of demand, not Contoso’s software revenue opportunity.
2. **Customers want a cautious starting point.** Interview notes report medium/high interest from **10 of 11 customers**, **8 of 11** asking to start with human-approved recommendations, and **7** conditionally considering a single-site pilot. None committed to a multi-site rollout. (Customer Interviews, pp. 4–5.)
3. **Contoso has a promising but inconclusive result.** Project Breeze estimated **8–14% cooling-energy reduction**, but used weak baselines and lacked independent measurement and verification. Its team considers the lower, weather-normalized estimate more defensible—not a validated commercial claim. (Project Breeze Pilot Retrospective, pp. 1–2.)
4. **An advisory/reporting product fits better than autonomous control.** Contoso has production data, forecasting, inference, and sustainability-reporting foundations, but lacks standardized measurement, broad facility integrations, write-back, and a control safety case. (Capability Inventory, pp. 1–2.)

#### 4. Public evidence

| Evidence and date | What it establishes—and does not |
|---|---|
| **IEA, World Energy Outlook 2026, November 2026:** approximately 1,000 TWh of global data-center electricity consumption in 2030, STEPS. | A current scenario for physical electricity demand; not a forecast of spending on optimization software.  |
| **Berkeley Lab, 2024 United States Data Center Energy Usage Report, December 2024:** 176 TWh estimated in 2023; 325–580 TWh projected in 2028. | Independent, equipment-based U.S. demand modeling. Older than the IEA outlook and geographically narrower; useful corroboration, not a current consumption measurement.  |
| **Siemens, AI-Optimized Data Center Cooling, undated page retrieved for this assessment:** vendor reports average 40% cooling-energy savings across more than 500 installations. | Evidence of an established competing offering. The retrieved material does not establish independently audited, comparable savings for Contoso’s target sites.  |
| **Phaidra, joint technical announcement, March 16, 2026:** liquid-cooling collaboration with CoreWeave, Applied Digital, and NVIDIA. | Evidence that competitors are advancing into AI infrastructure. The announcement does not disclose a cooling-energy savings percentage; improved thermal response must not be equated with verified energy savings.  |

**Inference:** Contoso should compete initially on trustworthy measurement, operator workflow, integration, and reporting—not assume that adding AI creates a defensible advantage over established control vendors.

#### 5. Internal evidence

**Demand is real, but purchase intent is unproven.** FY2026 recorded **32 signals across 21 accounts**, increasing from 4 in Q1 to 13 in Q4. Reporting accounted for 11 signals, optimization recommendations for 9, and autonomous control for only 2. No signal had an approved budget recorded. These are requests, not qualified revenue opportunities. (Sales and Customer Signals, pp. 1–2.)

**There are specific design-partner candidates.** Northwind is willing to host an operator-approved pilot at its newest, BACnet-accessible site and requires weather-normalized savings attribution. Fabrikam has one-minute BMS/DCIM telemetry and wants savings reporting; supervised control would require a successful advisory phase lasting at least a full season. Relecloud is a possible reserve partner, but needs measurable savings within 90 days. (Customer Interviews, pp. 2, 4.)

**Delivery and safety are the critical weaknesses.** Breeze integration took **7 weeks versus 2 planned**. An accepted recommendation produced a near-miss because an offline CRAH unit’s status was not mapped; an operator intervened before a thermal limit was exceeded. Across five analytics engagements, mapping delayed integration by 2–4×, and second-site work often remained substantial. (Project Breeze Pilot Retrospective, pp. 1–2; Implementation Lessons, p. 1.)

**The accessible segment is narrower than general interest suggests.** Woodgrove cannot control its colocation providers’ cooling plants; Tailspin lacks adequate metering; Adatum prohibits external OT writes for at least two years; Litware already uses an incumbent and requires comparative evidence. (Customer Interviews, pp. 2–3.)

#### 6. Source disagreement

**Demand forecasts measure different scopes.** IEA’s figure is global consumption in 2030 under a policy scenario; Berkeley Lab’s range is U.S. consumption in 2028 from bottom-up equipment and cooling models. They are not conflicting market-size estimates and should not be averaged. Use the newer IEA outlook for global direction and Berkeley Lab for independent U.S. corroboration.

**Savings percentages are also not interchangeable.** Siemens’ vendor-reported white-space optimization results and Breeze’s advisory chilled-water/air-handler experiment differ in equipment scope, operating mode, baseline, and measurement quality. Breeze’s 8–14% range itself reflects two baseline methods, not a statistical confidence interval. (Project Breeze Pilot Retrospective, p. 1.)

Cooling-energy savings are not whole-facility savings. **Illustration, not forecast:** if cooling represents 20% of site electricity, a 10% cooling reduction yields approximately 2% total-site electricity savings before other effects. No retrieved evidence establishes Contoso’s addressable software market in dollars.

#### 7. Risks and unknowns

**The strongest evidence against investing is Breeze’s combination of uncertain savings, a safety near-miss, and unexpectedly long integration—not lack of interest.** It demonstrated neither seasonal persistence nor second-site repeatability, pricing, or delivery economics. (Project Breeze Pilot Retrospective, pp. 1–2.)

The remaining decision-critical gaps are attributable net savings, customer-approved pricing, integration effort across different BMS environments, and differentiation against incumbents. These gaps justify a bounded test, not scale funding.

#### 8. What would change the recommendation

The following are **proposed decision thresholds**, not established performance claims:

| Observable outcome | Decision change |
|---|---|
| Two independent customers each achieve at least **5% normalized cooling-energy savings**, with uncertainty excluding zero, positive customer economics after fees and implementation costs, and no intervention-related thermal-limit breach. | Move toward **Invest**, subject to delivery and commercial gates below. |
| At least one customer accepts a priced continuation; second-customer integration takes **≤4 weeks** and at least **30% fewer engineering hours** than the first comparable deployment. | Supports repeatable delivery and willingness to pay; unlock stage-gated expansion. |
| Signed data access, operations/finance sponsorship, and measurement agreements cannot be secured within **6 weeks**. | **Pause** deployment and resolve readiness before spending further. |
| Credible measurement finds no economically meaningful savings at both sites, or neither customer accepts commercially viable pricing. | **Do not invest** in the current product proposition. |
| A recommendation causes a thermal-limit breach, or required equipment-status safeguards cannot be implemented. | Immediately **Pause** live recommendations pending independent safety review. |

#### 9. Proposed next step

**Fund a two-quarter, two-customer advisory pilot at Fabrikam and Northwind, conditional on signed participation and internal results-sharing agreements.** Keep staffing within Contoso’s limit of up to eight people; incubation permits up to three design partners and requires measured value at two independent customers plus a pricing test before continued funding. (Strategy Constraints, p. 1.)

Begin with data-access and OT reviews, named operations and finance sponsors, equipment-status mapping, maintenance exclusions, written rollback procedures, and an agreed measurement plan. Use historical full-season telemetry where available, normalize for weather and IT load, meter the claimed cooling boundary, and use independently reviewed M&V. These priorities follow the documented implementation lessons. (Implementation Lessons, p. 1.)

Deliver explained recommendations with operator approval and monthly savings reports; **no automated write-back during incubation**. Reuse common connectors and mapping components, record delivery hours, and test a paid continuation. Calculate customer value from verified avoided energy costs less software, integration, metering, and operating costs. Do not annualize short-period results without seasonal validation. Use partners for physical work and remain outside hardware installation/manufacturing, consistent with Contoso’s guardrails. (Strategy Constraints, p. 1.)

#### 10. Sources

**Public**
- IEA — [World Energy Outlook 2026: Overview and key findings](https://www.iea.org/reports/world-energy-outlook-2026/overview-and-key-findings), November 2026; global electricity-demand scenario.
- Lawrence Berkeley National Laboratory — [2024 United States Data Center Energy Usage Report](https://eta-publications.lbl.gov/sites/default/files/2024-12/lbnl-2024-united-states-data-center-energy-usage-report_1.pdf), December 2024; U.S. historical estimates and forecasts.
- Siemens — [AI-Optimized Data Center Cooling](https://www.siemens.com/en-us/industries/data-centers/cooling-infrastructure-ai-optimization/), undated; vendor-reported deployment and savings claims, retrieved December 1, 2026.
- Phaidra — [CoreWeave, Applied Digital and NVIDIA liquid-cooling announcement](https://www.phaidra.ai/blog/coreweave-applied-digital-nvidia-ai-factories-agentic-liquid-cooling), March 16, 2026; vendor collaboration and technical results.

**Internal — all marked synthetic demo documents**
- Customer Interviews, pp. 1–5; July–September 2026 discovery.
- Sales and Customer Signals, pp. 1–2; October 2025–September 2026 requests.
- Project Breeze Pilot Retrospective, pp. 1–2; June–September 2025 pilot.
- Capability Inventory, pp. 1–2; available capabilities and gaps, date not shown.
- Implementation Lessons, p. 1; 2023–2026 engagements.
- Strategy Constraints, p. 1; FY2027 investment guardrails.

---

## Turn 2: Signature follow-up: contradiction (live in the recording)

**Prompt:** These market estimates are very different. Which one should I trust?

*Latency 25.5 s · activity: Skill · strategy-research*

**Answer:**

**Trust the IEA for the global demand outlook and Berkeley Lab for U.S. demand scenarios—but neither is an estimate of Contoso’s addressable software market.** My earlier wording should have made that distinction clearer: the headline figures measure electricity consumption, not market revenue.

##### Why the demand estimates differ

| Source | Scope, dates, and method | How to use it |
|---|---|---|
| **IEA, World Energy Outlook 2026** | Global data-center electricity consumption; approximately **1,000 TWh in 2030**, under the Stated Policies Scenario. Published November 2026.  | Best of the retrieved sources for the **current global direction**. It is a conditional projection, not a guaranteed outcome. |
| **Berkeley Lab, 2024 U.S. Data Center Energy Usage Report** | U.S. electricity consumption; **176 TWh estimated for 2023**, with **325–580 TWh projected for 2028**. Published December 2024; bottom-up modeling uses equipment shipments, power profiles, and cooling simulations.  | Best for the **U.S.-specific range and engineering assumptions**. The historical estimate is not current consumption, and the forecast range represents uncertainty—not a statistical confidence interval established by the retrieved evidence. |

**These are mainly differences in scope, not contradictory estimates:** global versus U.S., 2030 versus 2028, different publication dates, and different modeling frameworks. Do not average them. IEA and Berkeley Lab are independent originating sources; articles repeating either report do not provide additional independent confirmation.

The newer IEA publication is preferable for global context, but it does **not** supersede Berkeley Lab’s geographically narrower study. A genuine disagreement would require comparing estimates for the same geography, facility scope, year, and assumptions.

##### If you mean the savings estimates

**Neither Siemens’ 40% nor Breeze’s 8–14% should be used as Contoso’s expected customer savings.**

- **Siemens’ 40%** is a vendor-reported average for its white-space cooling optimization offering across more than 500 installations. The retrieved page is undated and does not establish independently audited, comparable measurement for our target sites. Use it as a competitive claim, not an underwriting assumption.
- **Breeze’s 8–14%** comes from one advisory pilot. The range reflects different baseline methods; the team considers the lower, weather-normalized estimate more defensible. Short baseline duration, changing IT load, incomplete metering, and no independent verification prevent treating even 8% as proven. (Project Breeze Pilot Retrospective, pp. 1–2.)

They cover different equipment and operating modes, so their gap does not demonstrate that Contoso is less effective—or that Siemens’ result is transferable.

##### Which evidence should drive the investment?

**For Contoso’s decision, trust customer-level economics more than either macro forecast.** Build the opportunity bottom-up from reachable facility operators with usable telemetry, their measured cooling spend, independently verified achievable savings, accepted pricing, and delivery costs. Internal CRM signals had no approved budgets recorded, and Breeze established neither pricing nor repeatable delivery economics. (Sales and Customer Signals, p. 2; Project Breeze Pilot Retrospective, p. 2.)

**The recommendation remains Pilot, with Medium confidence.** The macro sources support a growing problem; they do not resolve whether Contoso can solve it profitably.

**Sources**

**Public:** [IEA, WEO 2026—Overview and key findings](https://www.iea.org/reports/world-energy-outlook-2026/overview-and-key-findings), November 2026; [Berkeley Lab, 2024 U.S. Data Center Energy Usage Report](https://eta-publications.lbl.gov/sites/default/files/2024-12/lbnl-2024-united-states-data-center-energy-usage-report_1.pdf), December 2024; [Siemens, AI-Optimized Data Center Cooling](https://www.siemens.com/en-us/industries/data-centers/cooling-infrastructure-ai-optimization/), undated, retrieved December 1, 2026.

**Internal:** Project Breeze Pilot Retrospective, pp. 1–2; Sales and Customer Signals, p. 2. Both supplied documents are marked synthetic demo evidence.

---

## Turn 3: Follow-up: falsifiability (live in the recording)

**Prompt:** What evidence would change your recommendation?

*Latency 27.5 s · activity: Skill · strategy-research*

**Answer:**

**I would change Pilot to Invest only when two independent customers demonstrate attributable savings, safe operation, viable pricing, and more repeatable delivery.** I would move to Pause or Do not invest if those tests fail—not simply because a market forecast changes.

The thresholds below are **proposed investment gates**, not results already achieved or existing Contoso policy.

##### Evidence that would move me to Invest

| Test | Observable evidence required |
|---|---|
| **Realized savings** | At least **5% normalized cooling-energy reduction at each of two independent customers**, with measurement uncertainty excluding zero. Agree the metered equipment boundary and baseline beforehand; account for weather, IT load, equipment changes, and operator actions; obtain independent measurement review. Do not count reporting improvements as energy savings. |
| **Willingness to pay and economics** | At least **one signed, priced continuation**, rather than an expression of interest. Verified avoided costs must exceed customer fees, implementation, metering, and operating costs; Contoso’s price must also cover delivery and support under a credible repeatable model. |
| **Repeatable delivery** | The second comparable deployment requires **≤4 weeks of integration and at least 30% fewer engineering hours** than the first, through reusable connectors and mapping—not omitted safeguards or unpaid partner labor. |
| **Operating safety** | No recommendation-related thermal-limit breach; equipment status and maintenance exclusions are demonstrably enforced, and operator approval and rollback procedures work. This would support investing in the **advisory product**, not authorize autonomous control. |

These tests address the actual weaknesses in Breeze: uncertain 8–14% savings, no pricing validation, seven-week integration, and a near-miss caused by missing equipment-status data. (Project Breeze Pilot Retrospective, pp. 1–2.)  Contoso’s existing stage gate separately requires measured value from two independent customers, repeatable delivery, and a pricing hypothesis tested with at least one customer. (Strategy Constraints, p. 1.)

**Seasonal persistence matters:** a short successful test would justify stage-gated expansion, not a proven annual savings claim. If the two-quarter incubation cannot establish seasonal performance, retain that uncertainty explicitly before broader scale funding.

##### Evidence that would move me away from Pilot

| Signal | Decision consequence |
|---|---|
| Within **six weeks**, we cannot secure two partners with usable data access, named operations and finance sponsors, and signed measurement/results-sharing agreements. | **Pause** deployment funding and resolve readiness through discovery. |
| A recommendation causes a thermal-limit breach, or offline equipment and maintenance exclusions cannot reliably be enforced. | Immediately **Pause** live recommendations pending independent safety review. If remediation cannot fit the incubation constraints, **Do not invest** in the current approach. |
| Both sites produce no economically meaningful savings under credible measurement, or neither customer accepts commercially viable pricing. | **Do not invest** in the current optimization proposition. Reporting could be assessed separately; it should not disguise a failed savings case. |
| Second-site effort remains close to first-site effort and economics depend on substantial custom engineering. | **Pause** scale funding. If reusable integration or a viable partner model cannot resolve this within incubation, **Do not invest** in the current delivery model. |
| A customer-controlled comparison shows an incumbent matches or beats our net value, and the buyer assigns no paid value to our reporting or workflow advantages. | **Do not invest** in a standalone competing product for that segment; assess partnership separately. |

These are plausible failure modes: internal lessons report substantial second-site integration work, while Litware already has an incumbent and requires comparative evidence. (Implementation Lessons, p. 1; Customer Interviews, p. 3.)

##### What would *not* change my recommendation

A larger global market forecast, more enthusiastic interviews, or another vendor savings claim would not justify Invest on its own. IEA’s November 2026 outlook supports growing electricity demand, but does not establish Contoso’s revenue opportunity.  Internal sales signals likewise recorded interest without approved budgets. (Sales and Customer Signals, p. 2.)

**Next step:** agree these gates with Fabrikam and Northwind before starting the pilot, including how uncertainty and customer economics will be calculated. Missing evidence at the stage gate is not a pass.

**Sources**

**Public:** [IEA, World Energy Outlook 2026—Overview and key findings](https://www.iea.org/reports/world-energy-outlook-2026/overview-and-key-findings), November 2026.

**Internal:** Project Breeze Pilot Retrospective, pp. 1–2; Strategy Constraints, p. 1; Implementation Lessons, p. 1; Customer Interviews, p. 3; Sales and Customer Signals, p. 2. All supplied internal documents are marked synthetic demo evidence.

---

## Turn 4: Follow-up: pilot design (pre-run for recording)

**Prompt:** Design the pilot.

*Latency 90.1 s · activity: Skill · strategy-research → Web Search*

**Answer:**

### Pilot design: advisory cooling optimization

**Run a 26-week, two-customer pilot at Fabrikam and Northwind, with no automated write-back.** Its purpose is to decide whether Contoso should fund a repeatable advisory product—not to demonstrate autonomous control or claim annual savings prematurely.

**Confidence: Medium.** The customers are plausible participants, but signed participation, Northwind’s telemetry quality, metering adequacy, and delivery capacity remain unconfirmed. All thresholds below are proposed pilot criteria; the supplied internal evidence is synthetic demo material.

#### 1. Objectives and participants

Answer four questions: **Does it save energy? Will customers pay? Can delivery become repeatable? Can recommendations operate safely?**

| Participant | Site and rationale | Conditions before admission |
|---|---|---|
| **Fabrikam Financial** | Its 4 MW enterprise site previously hosted Breeze. Current discovery records one-minute BMS/DCIM telemetry and interest in savings reporting. It provides continuity, but is not a new-customer replication. (Customer Interviews, p. 2; Project Breeze Pilot Retrospective, p. 1.)  | Confirm current access and configuration; instrument the claimed cooling boundary; identify operations and finance sponsors. |
| **Northwind Health Systems** | Its newest site has BACnet/IP access and an explicitly willing pilot host. It supplies the second independent customer and a healthcare operating context. Every change must receive facilities-engineer approval. (Customer Interviews, p. 2.)  | Verify one-minute telemetry, equipment-status visibility, export rights, and adequate energy metering; no clinical-system changes. |
| **Relecloud—reserve only** | Good telemetry at its owned site, but its sponsor requires measurable savings within 90 days of pilot start. (Customer Interviews, p. 4.)  | Admit only if readiness allows that deadline; do not redefine when its 90-day clock starts. |

Use **two active partners**. Do not substitute Fabrikam’s second site for a second independent customer. Before week 6, require signed access, results-sharing, measurement, and participation agreements plus named operations and finance sponsors. Contoso permits up to three design partners and requires two independent customers at the funding gate. (Strategy Constraints, p. 1.)

#### 2. Scope and operating safeguards

**In scope:** read-only telemetry ingestion; explained recommendations for a small, engineer-approved set of existing cooling setpoints; operator workflow; energy/cost reporting; reusable point mapping.

**Out of scope:** autonomous or supervised write-back, IT workload scheduling, liquid-cooling redesign, hardware manufacturing, and portfolio-wide deployment. Customer or contracted partners handle any metering installation. Contoso’s guardrails favor software leverage and partners for physical work. (Strategy Constraints, p. 1.)

Before any live recommendation:

- The customer’s qualified facilities engineer defines approved operating bounds, change rates, thermal limits, and rollback procedures. Existing BMS interlocks remain authoritative.
- Map and validate equipment status, alarms, redundancy, and maintenance schedules. Suppress recommendations when required data is stale, missing, inconsistent, or outside validated conditions; visibly notify operators and log the reason.
- Begin in shadow mode. Each live recommendation shows its rationale, expected effect, applicable equipment, expiry, and rollback action. An authorized operator approves, applies, and records every change.
- Any recommendation-related thermal-limit breach, credible near-miss, or unsafe advice stops live recommendations at that site. Resume only after root-cause correction and customer safety sign-off. Missing telemetry pauses advice, not the cooling plant.

These safeguards address Breeze’s near-miss: an offline CRAH unit’s status was not mapped. (Project Breeze Pilot Retrospective, p. 2.)  A breach is an automatic failure of the pilot safety gate; zero breaches alone is not proof of safety.

#### 3. Measurement and attribution

**Agree the measurement plan with customer finance and an independent M&V reviewer before interventions.** Use system-level isolation consistent with DOE FEMP Option B: measure relevant parameters of the targeted system before and after intervention. FEMP’s 2024 guidelines and September 2025 data-center addendum provide the methodological reference—not evidence that Contoso will save a particular percentage.

##### Boundary and instrumentation

Define the cooling equipment included at each site: chillers, cooling towers, pumps, and affected CRAH fans where applicable. Meter those loads, plus IT electrical load, local weather, rack inlet temperatures, equipment status, setpoints, and operating schedules. Use one-minute or better telemetry with synchronized timestamps and documented meter accuracy.

Do not label chiller-only savings as total cooling savings. If metering is incomplete, narrow the claim or defer admission. Whole-site energy and PUE are secondary checks, not substitutes for cooling attribution.

##### Baseline and comparison

Request **12 months of historical data**, with at least one full relevant season where usable; supplement it with **4–6 weeks of prospective business-as-usual data**. Historical data is not presumed usable simply because it exists. Validate configuration continuity, completeness, meter accuracy, and coverage of expected weather/load conditions. Internal lessons recommend a full-season weather-normalized baseline where possible. (Implementation Lessons, p. 1.)

Fit a site-specific baseline to measured cooling electricity using weather, IT load, and operating conditions. Validate it on held-out baseline periods, freeze the method before intervention, and preregister exclusions and non-routine adjustment rules. Do not adjust away variables changed by the intervention itself.

Where customer engineering approves, use prescheduled business-as-usual versus advisory periods, with adequate settling time and randomized ordering. Choose the block length with the M&V reviewer based on plant dynamics; never compromise safety to preserve the experiment. If crossover is infeasible, use the adjusted baseline and disclose its weaker causal attribution.

**Savings = predicted business-as-usual cooling kWh under reporting-period conditions − measured cooling kWh.** Report cumulative kWh, percentage savings, uncertainty, operating conditions, rejected advice, and non-routine changes. Include unfavorable periods; do not cherry-pick accepted recommendations or low-energy weeks. Analyze each customer separately.

Use baseline variability and autocorrelation to determine whether the available test duration can distinguish a 5% effect. Report **95% uncertainty intervals**, including measurement and model uncertainty. A noisy result is **inconclusive**, not zero savings or a pass. Do not extrapolate outside validated conditions or claim annual persistence from a partial-season test.

#### 4. Schedule and gates

| Weeks | Work and exit requirement |
|---|---|
| **1–6: readiness** | Signed partners, sponsors, OT/security review, metering audit, historical-data assessment, measurement agreement, safety envelope, and priced-continuation proposal. Begin integrations as approvals permit. No live advice. |
| **3–10: integration and baseline** | Stagger customer onboarding to reuse connectors and mapping. Collect prospective baseline; validate status/maintenance inputs; complete shadow-mode review. Live launch requires engineering and M&V sign-off. |
| **11–22: advisory test** | Up to 12 weeks of approved recommendations and comparison periods. Weekly operations review; monthly finance reports; track support and integration effort. |
| **23–26: decision** | Independent measurement review, delivery-cost analysis, customer pricing decision, safety review, and investment-committee stage gate. |

OT reviews previously took 4–10 weeks, so this is a conditional schedule, not a promise. (Implementation Lessons, p. 1.)  If access slips or the measurement plan requires more observations, reduce scope or report an incomplete test. Do not compress safety reviews or automatically extend funding beyond the two-quarter cap.

#### 5. Success criteria and economics

| Dimension | Proposed pass criterion |
|---|---|
| **Measured value** | Each customer achieves **≥5% normalized cooling-energy savings**, with its 95% uncertainty interval excluding zero. Both must pass; a pooled average cannot hide a failing site. |
| **Safety** | Zero recommendation-related thermal-limit breaches, no unresolved near-misses, and demonstrated enforcement of data-quality, equipment-status, approval, and rollback safeguards. |
| **Commercial validation** | At least one customer signs a priced continuation. Customer economics are positive after fees, implementation, metering, and operator effort; pricing covers Contoso’s credible delivery/support costs. |
| **Repeatability** | Second comparable integration takes **≤4 elapsed weeks** from agreed prerequisites being available and **≥30% fewer engineering hours** than the first. Also disclose end-to-end calendar time, access delays, site complexity, partner costs, and prior Breeze reuse. |

Do not make the delivery comparison artificially favorable. If sites differ too much, report component-level reuse and retain repeatability as unresolved rather than declaring a pass.

Calculate avoided electricity cost using actual applicable tariffs. Include demand-charge savings only when billing data supports them. Record customer implementation costs and all Contoso labor, cloud, partner, M&V, and support costs. Separate measured-period value from any qualified annual projection. Offer a fixed-fee continuation first; do not commit to savings-share terms before attribution and liability are agreed.

Track recommendation acceptance, rejection reasons, operator minutes, support incidents, and data completeness as diagnostics. High acceptance is not itself success: Breeze achieved 61% acceptance without proving commercial savings. (Project Breeze Pilot Retrospective, p. 1.)

#### 6. Resourcing and funding

Use a team of **up to eight people**: one pilot/product lead, two integration engineers, one data engineer, one ML engineer, one platform/security engineer, one qualified HVAC specialist, and one independent M&V specialist. Contractor and part-time allocations must fit the approved staffing envelope; use normal corporate Legal/Risk review rather than assuming additional dedicated capacity.

This is a requested allocation, not available headcount: Contoso currently has roughly six shared solution engineers and no licensed mechanical engineer. Secure capacity and a contracted domain specialist before committing dates. (Capability Inventory, pp. 1–2.)

Approve a **not-to-exceed budget before launch**, based on named staffing allocations and supplier quotes: labor + cloud + integration/metering partners + independent M&V + explicit contingency. No defensible dollar amount is available in the supplied evidence. Release funding in readiness and live-test tranches within the existing two-quarter cap. (Strategy Constraints, p. 1.)

#### 7. Final decision and durable outputs

**Invest in staged advisory-product expansion** only if both customers pass value and safety gates, at least one accepts viable pricing, and delivery shows credible reuse. This does not authorize automated control, which requires a separate safety case, Legal/Risk review, and executive approval. (Strategy Constraints, p. 1.)

**Pause** if participation, measurement precision, safety remediation, or repeatability remains unresolved. **Do not invest in the current proposition** if credible tests show uneconomic savings at both sites or customers reject viable pricing. One successful site is insufficient for scale funding.

Regardless of outcome, preserve the signed M&V plan, versioned data/model records, reusable connector and point map, intervention/incident logs, independently reviewed site results, delivery-cost ledger, and pricing responses. The pilot must explain whether failure came from weak value, inadequate evidence, integration cost, or buyer economics—not merely produce a demo.

#### Sources

**Public:** DOE FEMP, [M&V Guidelines, Version 5.0](https://www.energy.gov/sites/default/files/2024-10/mv_guide_5_0.pdf), 2024; [Data Center Addendum](https://www.energy.gov/sites/default/files/2025-09/femp_mv_5_0_data-center-addendum_092025.pdf), September 2025.

**Internal:** Customer Interviews, pp. 2, 4; Project Breeze Pilot Retrospective, pp. 1–2; Implementation Lessons, p. 1; Capability Inventory, pp. 1–2; Strategy Constraints, p. 1. All supplied internal documents are marked synthetic demo evidence.
