# Architecture A fallback transcript (control baseline, not the recording architecture)

> **Do not show this file while narrating the harness architecture.** The recorded demo uses
> `contoso-research-harness` (Copilot harness + `strategy-research` Skill); its fallback is
> [`fallback-transcript.md`](fallback-transcript.md). This file preserves the accepted Architecture A
> run (`contoso-research-agent` v4, tag `research-agent-v1`) as the validated efficiency baseline and
> alternative fallback.
>
> **Validated previous run — not live.** All internal Contoso evidence is synthetic.

| Item | Value |
|---|---|
| Surface | One sequential Foundry conversation against the saved agent (Responses API, agent endpoint) |
| Agent | `contoso-research-agent`, version 4 (pinned at 100%), model `gpt-6.1-sol` |
| Instructions hash | `3c0a932c3155` (SHA-256 prefix) |
| Tools | Web Search + File Search (six synthetic internal PDFs). No Copilot harness, functions or code interpreter. |
| Run | Recording-reference run `recording-reference-1`, 2026-12-01 UTC; all four turns completed, none replaced |
| Latency (send to completed answer) | hero 73.0 s · contradiction 25.4 s · falsifiability 22.5 s · pilot 73.3 s |
| Source-quality preflight | Passed (see [`source-preflight.md`](source-preflight.md)) |

Answers are reproduced verbatim. Headings inside answers are demoted two levels; the streamed research
plan is shown separately from the answer body. Public citations are the links returned by Web Search.

Rendered screenshots of this Architecture A run (sanitized; not portal captures; in `assets/architecture-a/`):

1. Foundry agent page for `contoso-research-agent`: presenter capture only if ever needed, with resource IDs cropped
2. [`assets/architecture-a/02-research-plan.png`](assets/architecture-a/02-research-plan.png): the research plan and early tool activity
3. [`assets/architecture-a/03-hero-recommendation.png`](assets/architecture-a/03-hero-recommendation.png): the completed recommendation
4. [`assets/architecture-a/04-contradiction.png`](assets/architecture-a/04-contradiction.png): the contradiction reconciliation
5. [`assets/architecture-a/05-falsifiability.png`](assets/architecture-a/05-falsifiability.png): what would change the recommendation
6. [`assets/architecture-a/06-pilot-design.png`](assets/architecture-a/06-pilot-design.png): the pilot design
7. Foundry Traces for the A agent: presenter capture only if ever needed, with IDs cropped

---

## Turn 1: Hero research question

**Prompt:** Should Contoso invest in an AI solution that reduces data-center energy and cooling costs? Give me a recommendation supported by current market evidence and our internal customer evidence.

*Latency 73.0 s · tool activity: File Search → Web Search → Web Search → Web Search · open page → Web Search · open page*

**Research plan (streamed before any tool call):**

> I’ll assess demand and energy-cost pressures, evidence of AI cooling savings, and the competitive landscape using recent government, research, and vendor sources. I’ll also examine Contoso’s customer interviews, pilot results, delivery capabilities, and constraints to distinguish an attractive market from an opportunity we can win.

**Answer:**

#### 1. Recommendation

**Pilot—not a full product investment yet.** Fund a bounded, advisory-first solution for well-instrumented, customer-operated data centers, combining operator-approved cooling recommendations with verified savings reporting; do not fund autonomous control or broad commercialization until value, delivery economics, and willingness to pay are demonstrated.

#### 2. Confidence

**Medium.** Current public evidence supports a meaningful efficiency opportunity, and Contoso has specific customers willing to consider pilots. However, its only cooling pilot has an uncertain savings estimate, and repeatability and commercial economics remain unproven (Project Breeze Pilot Retrospective, pp. 1–2).

*Assessment date: November 30, 2026. The supplied internal documents explicitly identify themselves as synthetic demo evidence; this recommendation treats them as the provided Contoso decision record, not independently verified customer activity (Customer Interviews, p. 1).*

#### 3. Executive rationale

1. **The underlying problem is growing.** The IEA’s April 2026 outlook estimates global data-center electricity consumption at **485 TWh in 2025**, rising to approximately **950 TWh in 2030**. This supports sustained efficiency pressure—not, by itself, a software revenue forecast. ([iea.org](https://www.iea.org/reports/key-questions-on-energy-and-ai/executive-summary))
2. **The strongest initial fit is advisory, not autonomous.** Eight of eleven interviewed customers requested human-approved recommendations as the starting mode (Customer Interviews, p. 5). Public operator research also shows substantially greater acceptance of analytics than automated equipment changes.  ([datacenter.uptimeinstitute.com](https://datacenter.uptimeinstitute.com/rs/711-RIA-145/images/UptimeInstitute.GlobalDataCenterSurvey.2026.pdf))
3. **Customer interest is real but not budget-qualified.** Seven customers would consider a conditional one-site pilot, but none committed to a multi-site rollout (Customer Interviews, p. 5). None of the 32 sales signals had an approved budget recorded (Sales and Customer Signals, p. 2).
4. **Contoso has useful foundations, but its biggest gaps are operational.** Analytics, forecasting, and reporting exist; facility integration, standardized measurement, equipment-status awareness, and control safety are incomplete or absent (Capability Inventory, pp. 1–2).
5. **A repeatability test fits the investment guardrails.** Incubation permits up to eight people for two quarters and requires measured value at two independent customers plus a tested pricing hypothesis before continued funding (Strategy Constraints, p. 1).

#### 4. Public market evidence

| Evidence and date | Decision implication |
|---|---|
| **IEA, April 16, 2026:** Data-center electricity demand grew **17% in 2025**; its updated central forecast approximately doubles consumption by 2030. ([iea.org](https://www.iea.org/reports/key-questions-on-energy-and-ai)) | A growing cost and capacity problem, but total electricity consumption is not the addressable market for Contoso software. |
| **Berkeley Lab, December 2024—historical context:** Estimated U.S. consumption was **176 TWh in 2023**, with a **325–580 TWh scenario range for 2028**. ([eta-publications.lbl.gov](https://eta-publications.lbl.gov/sites/default/files/2024-12/lbnl-2024-united-states-data-center-energy-usage-report_1.pdf)) | Independent support for U.S. demand pressure. These are historical estimates and scenarios, not observed 2026 consumption. |
| **Uptime Institute, July 2026:** **71%** would permit adequately trained AI for sensor analytics/alarm prioritization; **31%** for cooling setpoints within predefined ranges; **16%** for automated mechanical/electrical configuration changes. ([datacenter.uptimeinstitute.com](https://datacenter.uptimeinstitute.com/rs/711-RIA-145/images/UptimeInstitute.GlobalDataCenterSurvey.2026.pdf)) | Supports a human-approved entry product and a cautious automation roadmap. |
| **Uptime Institute, August 6, 2026:** Average annual PUE was **1.52**, versus **1.36** when capacity-weighted. ([intelligence.uptimeinstitute.com](https://intelligence.uptimeinstitute.com/resource/growing-pue-advantage-larger-data-centers)) | Efficiency varies materially by facility. Qualify sites individually rather than promise a universal saving. |
| **Current competition, February–March 2026:** The UAE energy ministry announced a Phaidra/Khazna efficiency pilot; Phaidra separately reported production validation and fleet expansion with CoreWeave for liquid-cooled AI infrastructure. ([moei.gov.ae](https://www.moei.gov.ae/en/media-center/news/4/2/2026/ministry-of-energy-and-infrastructure-khazna-agility-announce-pilot-to-implement-phaidra-ai)) | The category is active and competitive. The ministry announcement proves pilot activity, not savings; Phaidra’s deployment claims are vendor-reported. |
| **Google DeepMind, July 2016—historical technical precedent:** Reported up to **40% lower cooling energy** at its own facilities. ([deepmind.google](https://deepmind.google/blog/deepmind-ai-reduces-google-data-centre-cooling-bill-by-40/)) | Demonstrates technical possibility, not a transferable Contoso savings target or 40% reduction in the whole energy bill. |

**My judgment:** The opportunity is attractive enough to test. Contoso’s more credible initial position is explained recommendations plus finance-grade measurement for owned enterprise facilities—not competing immediately in autonomous hyperscale liquid cooling.

#### 5. Internal Contoso evidence

##### Demand and customer selection

- **Northwind is an explicit pilot candidate:** willing to host at its newest site, requires engineer approval, and needs weather-normalized, load-adjusted savings evidence before rollout funding (Customer Interviews, p. 2).
- **Relecloud is a strong second candidate:** good one-minute telemetry at its owned site, interest in recommendations and reporting, and a requirement for measurable savings within 90 days (Customer Interviews, p. 4).
- **Fabrikam is useful for remediation and measurement development:** rich telemetry and interest in supervised control, but only after a safe advisory phase covering a full season (Customer Interviews, p. 2).
- **Do not generalize across all customers:** Woodgrove lacks facility control; Tailspin lacks adequate metering; Litware already has an incumbent and requires comparative results (Customer Interviews, pp. 2–3).

##### Results and delivery readiness

Project Breeze’s ten-week 2025 pilot produced **61% operator acceptance** and an estimated **8–14% cooling-energy reduction**, but had a short baseline, changing weather, approximately 9% higher IT load, incomplete cooling metering, and no independent measurement and verification. The team considered the lower estimate more defensible—not commercially validated (Project Breeze Pilot Retrospective, p. 1).

Integration took **seven weeks versus two planned**, and an unmapped offline cooling unit caused an operator-caught near-miss (Project Breeze Pilot Retrospective, pp. 1–2).  Across five analytics engagements, point mapping took longer than model development, and different control vendors required substantial new integration work (Implementation Lessons, p. 1).

#### 6. Source disagreement

- **Energy forecasts are not directly conflicting:** Berkeley Lab measures the United States through 2028; the newer IEA outlook measures global consumption through 2030. Their geographies, base years, horizons, and methods differ; do not average them. Use IEA for the current global outlook and Berkeley Lab for historical U.S. context. ([eta-publications.lbl.gov](https://eta-publications.lbl.gov/sites/default/files/2024-12/lbnl-2024-united-states-data-center-energy-usage-report_1.pdf))
- **PUE averages differ because of weighting:** Uptime’s 1.52 facility average and 1.36 capacity-weighted average answer different questions. Neither establishes how much a particular customer can save. ([intelligence.uptimeinstitute.com](https://intelligence.uptimeinstitute.com/resource/growing-pue-advantage-larger-data-centers))
- **Savings estimates differ in credibility and scope:** Google’s historical cooling result is not comparable to Contoso’s advisory pilot. Breeze’s 8–14% range reflects different baselines, with the weather-normalized low end more defensible (Project Breeze Pilot Retrospective, p. 1). Underwrite neither as a guaranteed customer outcome. ([deepmind.google](https://deepmind.google/blog/deepmind-ai-reduces-google-data-centre-cooling-bill-by-40/))

#### 7. Risks and unknowns

- **Safety:** Human approval did not eliminate the prior near-miss; equipment state and maintenance awareness must be prerequisites (Project Breeze Pilot Retrospective, p. 2).
- **Attribution and persistence:** Multi-season savings and second-site transfer remain unproven (Project Breeze Pilot Retrospective, p. 2).
- **Economics:** Pricing, delivery cost, and customer willingness to pay were not established (Project Breeze Pilot Retrospective, pp. 1–2).
- **Access and execution:** OT reviews took four to ten weeks in prior engagements; the mechanical partner network is informal rather than contracted (Implementation Lessons, p. 1; Capability Inventory, p. 2).

#### 8. What would change my recommendation

**Upgrade to Invest** when two independent customers demonstrate attributable savings, both have positive net value after implementation and fees, at least one accepts priced commercial terms, and subsequent integrations show a credible reduction in engineering effort. Require no recommendation-caused thermal breaches and closure of safety-related near-misses.

**Pause** if design partners cannot secure data access, sponsors, or an agreed baseline. **Do not invest** if safe recommendations produce insufficient net savings, customers will not pay, or delivery remains predominantly bespoke engineering.

These are proposed decision gates, not established results.

#### 9. Proposed next step

Authorize a **two-quarter advisory incubation**, within the eight-person cap, with **Northwind and Relecloud as proposed independent design partners** and Fabrikam as an optional third measurement/remediation partner. This fits the permitted design-partner structure, subject to customers agreeing to share measured results internally (Strategy Constraints, p. 1).

Before live recommendations:

1. Secure signed participation, operations and finance sponsors, telemetry access, and priced pilot terms.
2. Contract an HVAC/M&V partner; keep physical installation outside Contoso.
3. Agree weather- and IT-load-normalized measurement, cooling-energy boundaries, tariffs, approval procedures, and stop rules.
4. Validate equipment status, alarms, and maintenance inputs.
5. Use historical seasonal data where available; otherwise explicitly limit conclusions to the observed period.

Track verified cooling kWh and dollar savings, total-facility energy, safety events, operator effort, integration hours, ongoing support cost, and conversion to paid use. **Do not add autonomous write-back during this incubation.**

#### 10. Sources

**Public:** IEA *Key Questions on Energy and AI* (2026); Berkeley Lab *U.S. Data Center Energy Usage Report* (2024); Uptime’s global survey and PUE analysis (2026); UAE ministry pilot announcement (2026); Phaidra production announcement (2026); Google DeepMind’s historical cooling case (2016), cited above.

**Internal:** *Customer Interviews*, *Sales and Customer Signals*, *Project Breeze Pilot Retrospective*, *Capability Inventory*, *Implementation Lessons*, and *Strategy Constraints*, attributed by page above.

---

## Turn 2: Signature follow-up: contradiction

**Prompt:** These market estimates are very different. Which one should I trust?

*Latency 25.4 s · tool activity: Web Search → File Search*

**Answer:**

**Trust the IEA for the global demand outlook and Berkeley Lab for U.S. scenarios—but neither estimates Contoso’s software market.** I should have made that distinction clearer: electricity consumption, facility efficiency, and achievable cooling savings are different measures.

##### Why the estimates look different

| Estimate | What it measures | How I would use it |
|---|---|---|
| **IEA, April 2026: 485 TWh in 2025 → approximately 950 TWh in 2030** | **Global** data-center electricity consumption; a historical estimate followed by a central projection. | My preferred baseline for the **global energy-demand trend**, because it incorporates newer evidence. Not a software revenue estimate. ([iea.org](https://www.iea.org/reports/key-questions-on-energy-and-ai/executive-summary)) |
| **Berkeley Lab, December 2024: 176 TWh in 2023; 325–580 TWh in 2028** | **U.S.** data-center electricity consumption; a historical estimate followed by scenarios varying GPU shipments, utilization, and cooling efficiency. | A credible **U.S. planning range**, but older than the IEA update. The endpoints are scenarios—not a statistical confidence interval or equally likely outcomes. ([eta-publications.lbl.gov](https://eta-publications.lbl.gov/sites/default/files/2024-12/us_data_center_energy_usage_report_lbnl-2001637.pdf)) |

**These are not directly contradictory:** they cover different geographies, base years, forecast horizons, and assumptions. Do not average them, and do not interpret Berkeley Lab’s upper scenario as the expected outcome. ([iea.org](https://www.iea.org/reports/key-questions-on-energy-and-ai/executive-summary))

##### Which evidence should drive Contoso’s investment?

**My judgment: customer-level economics should outweigh either headline forecast.** Build a bottom-up estimate using:

> Eligible facilities × realistic adoption × tested annual price

“Eligible” should mean the customer controls cooling, can provide usable telemetry, has measurable optimization headroom, and has a buyer with budget. Those restrictions matter: only four interviewed customers had good frequent telemetry, two had little or no usable access, and none committed to a multi-site rollout (Customer Interviews, p. 5).

For achievable savings, **do not underwrite the business using the 14% Breeze estimate**. The pilot team considered the lower, weather-normalized estimate more defensible, but even that lacked independent verification; pricing and delivery economics were not established (Project Breeze Pilot Retrospective, pp. 1–2).

##### Bottom line

- **For global context:** use the IEA’s 2026 central projection.
- **For U.S. sensitivity analysis:** retain Berkeley Lab’s scenario range, clearly labeled as a 2024 forecast.
- **For Contoso’s revenue and return:** neither is sufficient. Use qualified sites, verified net savings, delivery costs, and actual pricing acceptance.

**My recommendation remains Pilot.** The macro evidence establishes a growing problem; it does not yet establish a profitable, repeatable Contoso business.

---

## Turn 3: Follow-up: falsifiability

**Prompt:** What evidence would change your recommendation?

*Latency 22.5 s · tool activity: File Search*

**Answer:**

**I would change from Pilot to Invest when Contoso demonstrates safe, attributable savings that customers will pay for—and can deliver them repeatedly at an acceptable cost.** A larger market forecast alone would not change my recommendation.

The following are **proposed decision gates**, not results already achieved.

##### Evidence that would justify **Invest**

| Gate | Observable evidence required | Why it matters |
|---|---|---|
| **Verified customer value** | Results from **two independent customers**, using a pre-agreed, independently reviewed measurement method that adjusts for weather, IT load, and equipment changes. Savings must exceed measurement uncertainty. | Breeze’s savings estimate lacked independent verification and had a short baseline and changing IT load (Project Breeze Pilot Retrospective, p. 1).  |
| **Positive customer economics** | Both customers demonstrate positive net value after fees, implementation, metering, and operator effort, with payback acceptable to their finance sponsors. | Breeze did not establish willingness to pay or delivery cost (Project Breeze Pilot Retrospective, p. 2).  |
| **Demonstrated willingness to pay** | At least one customer signs a paid continuation or rollout at economically viable terms—not simply a free pilot or expression of interest. | No approved budget was recorded for the existing sales signals (Sales and Customer Signals, p. 2).  |
| **Repeatable delivery** | A second independent deployment shows reusable connectors, point mapping, and commissioning procedures, with materially lower engineering effort. Measured support costs support a credible margin model. | Different control vendors previously required substantial new integration work; second-site effort was close to first-site effort (Implementation Lessons, p. 1).  |
| **Safe, sustained operation** | No recommendation-caused thermal breaches; all safety-related near-misses investigated and closed. Equipment-state, maintenance, approval, and rollback safeguards are validated under representative operating conditions. | Breeze had an operator-caught near-miss because an offline cooling unit’s status was not mapped (Project Breeze Pilot Retrospective, p. 2).  |

The requirement for two independent customers, repeatable delivery, and a tested pricing hypothesis is already Contoso’s minimum continued-funding gate (Strategy Constraints, p. 1). My proposed criteria above make that gate more decision-ready.

**I would not set a universal “10% savings” hurdle.** A smaller verified saving could be commercially attractive at a large, inexpensive-to-integrate site; a larger percentage could still be unattractive after delivery costs. The hurdle should be net value and viable economics, agreed before testing.

##### Evidence that would justify **Pause**

- Design partners cannot secure usable telemetry, metering, operations and finance sponsors, or signed participation.
- Baseline quality makes savings inconclusive rather than negative.
- Security approvals or facility changes prevent a meaningful test within the incubation period.

In those cases, resolve the specific prerequisite before further live testing. Do not treat missing evidence as either success or failure.

##### Evidence that would justify **Do not invest**

- Properly measured savings are negligible or insufficient to cover total customer costs.
- Customers decline economically viable pricing after seeing verified value.
- Integration remains substantially bespoke, with no credible path to software-led margins.
- Safety failures recur despite remediation.
- Success requires Contoso to enter hardware manufacturing or installation—outside its stated investment scope (Strategy Constraints, p. 1).

##### What would *not* be enough

Another enthusiastic interview, a larger electricity-demand forecast, a vendor savings claim, or a higher before/after percentage from one site would not justify Invest. Nor would success in an advisory pilot justify autonomous control: automated physical action requires a separate safety case, Legal and Risk review, and executive approval (Strategy Constraints, p. 1).

**Next step:** Put these gates into signed pilot scorecards before deployment and review them at the two-quarter stage gate. If seasonal persistence remains unresolved, fund only a tightly bounded extension—not broad commercialization.

---

## Turn 4: Follow-up: pilot design (pre-run for recording)

**Prompt:** Design the pilot.

*Latency 73.3 s · tool activity: File Search*

**Research plan (streamed before any tool call):**

> I’ll design a two-quarter, advisory-only pilot around customer readiness, credible savings measurement, safety, and repeatable delivery economics. I’ll use Contoso’s interviews and implementation lessons to choose sites and scope, and primary measurement-and-verification guidance to define how results should be evaluated.

**Answer:**

### Pilot design: Contoso Cooling Advisory

**Run a two-customer, two-quarter pilot of operator-approved cooling recommendations with independently reviewed savings measurement.** Its purpose is to establish customer value, safety, willingness to pay, and repeatable delivery—not to demonstrate autonomous control.

**Confidence: Medium.** The design addresses the gaps in Breeze, but customer participation, telemetry quality, and measurement feasibility must be confirmed before live testing. Everything below is a **proposed design**, unless attributed to an internal source.

#### 1. Charter and scope

| Item | Proposed design |
|---|---|
| **Primary question** | Can Contoso reduce cooling costs safely, beyond normal operating practice, at two independent customers with viable delivery economics? |
| **Duration** | Up to two quarters, including onboarding, testing, commercial validation, and final review. |
| **Sites** | One facility each at two independent customers. |
| **Operating mode** | Read-only integration; operators manually approve and implement every change. |
| **Product** | Explained recommendations, approval/audit workflow, and verified energy-and-cost reporting. |
| **Excluded** | BMS write-back, autonomous control, GPU workload scheduling, liquid-cooling redesign, hardware installation, and fleet rollout. |
| **Funding decision** | Invest, bounded extension, pause, or stop at the final gate. |

This fits Contoso’s incubation limits: up to eight people for two quarters, up to three design partners, and software-led delivery with partners handling physical work (Strategy Constraints, p. 1).

#### 2. Customers and entry requirements

##### Proposed design partners

| Customer | Role and qualification |
|---|---|
| **Northwind—newest owned site** | Tests delivery in a safety-sensitive enterprise environment. Northwind explicitly offered this site for a pilot, requires engineer approval, and wants weather-normalized savings before rollout funding. Its telemetry and metering still need qualification (Customer Interviews, p. 2).  |
| **Relecloud—owned modular site** | Tests a second independent deployment with good one-minute telemetry and recommendations-plus-reporting demand. Relecloud requires measurable savings within 90 days of pilot start (Customer Interviews, p. 4).  |
| **Fabrikam—reserve or optional third partner** | Provides rich telemetry and prior operating experience. Use it for remediation or replace a candidate that fails readiness; another Fabrikam site does not create a second independent customer (Customer Interviews, p. 2).  |

**No customer is enrolled merely because an interview expressed interest.** Before committing substantial engineering, each must provide:

- Signed participation, a named operations sponsor, and a finance sponsor.
- Written permission for telemetry export and internal sharing of measured results.
- A facilities engineer authorized to approve changes and restore settings.
- Usable cooling-energy and IT-load metering; verified equipment-state and alarm points.
- One-minute telemetry for critical operating signals, or an approved metering remedy.
- Historical data and a stable-enough facility configuration to support measurement.
- Agreed measurement, commercial terms, stop rules, and operational responsibilities.

These requirements address prior lessons: slow telemetry impaired optimization, security reviews took four to ten weeks, and engagements progressed more reliably with both operations and finance sponsors (Implementation Lessons, p. 1).

**Relecloud-specific gate:** agree an honest day-90 evidence milestone at signing. Do not redefine “pilot start” after onboarding delays. If credible measurement cannot meet its deadline, defer that site rather than promise results.

#### 3. Technical scope and operator workflow

##### Build only what the pilot needs

Reuse Contoso’s analytics, forecasting, edge deployment, and reporting foundations. Prioritize a reusable point-mapping layer, equipment-state awareness, measurement pipeline, and recommendation audit trail; those are gaps in the inventory (Capability Inventory, pp. 1–2).

Start with **one engineer-selected cooling subsystem per site**, expanding only after safety review. Candidate actions include chilled-water or air-handler setpoint recommendations where the customer’s engineer confirms suitability. Do not assume every Breeze setpoint is appropriate at both facilities.

##### Workflow

1. Ingest and validate telemetry, equipment state, alarms, and maintenance schedules.
2. Generate a small prioritized recommendation queue.
3. Show the current/proposed setting, rationale, expected benefit, confidence, constraints, expiry, and rollback setting.
4. Require the authorized operator to recheck current conditions and approve or reject.
5. Record the actual setting change—not merely the approval.
6. Monitor the response; invalidate further advice if conditions change.
7. Log rejection reasons, operator effort, reversals, and outcomes.

**Stale recommendations expire automatically.** Approval does not override an alarm, maintenance exclusion, missing equipment status, or an engineer-defined constraint.

This directly addresses Breeze’s near-miss: a recommendation was accepted while an unmapped cooling unit was offline (Project Breeze Pilot Retrospective, p. 2).

#### 4. Measurement and experimental design

##### Primary outcomes

Measure each site separately:

- **Attributable cooling-energy savings:** kWh and percentage, with uncertainty.
- **Realized electricity-cost savings:** apply actual tariffs to measured avoided consumption; count demand-charge savings only when demonstrated.
- **Customer net value:** savings less fees, metering, implementation, and operator effort.
- **Contoso economics:** onboarding hours, partner costs, cloud costs, tuning, and ongoing support.

Track total-facility and IT energy as guardrails. Do not claim success by shifting consumption outside the cooling measurement boundary.

##### Measurement plan—signed before recommendations

**Boundary:** include the affected chillers, fans, pumps, and other relevant cooling equipment. If a component cannot be metered, narrow and disclose the claim rather than assume its saving.

**Baseline:** seek a full season of usable history, preferably twelve months. Validate sensor calibration, timestamps, equipment configuration, and control sequences. Use held-out baseline periods to test model accuracy.

**Counterfactual:** predict normal-practice cooling consumption under the reporting period’s weather, IT load, and equipment availability:

> Estimated savings = adjusted normal-practice consumption − measured consumption

**Comparator:** keep existing safe operating practice as the comparison—not an artificially inefficient setting. Where engineers approve, alternate comparable periods of normal practice and AI advisory operation, with appropriate stabilization periods. Randomize the schedule only where operationally acceptable. Otherwise use a pre-specified normalized baseline and disclose weaker causal attribution.

**Analysis controls:**

- Pre-register outcomes, exclusions, model changes, and treatment of missing data.
- Record maintenance, migrations, equipment upgrades, and unrelated efficiency work.
- Include zero-impact periods and rejected recommendations in the deployed-product result.
- Report results by site; do not pool two sites to hide a failure.
- Have an independent M&V specialist review the design and final calculations.
- Establish the minimum detectable saving and required observation period before testing.

Breeze lacked independent verification, used a three-week baseline, omitted separate fan metering, and experienced changing weather and IT load (Project Breeze Pilot Retrospective, p. 1).

**Seasonal limitation:** six months cannot automatically prove annual persistence. Any annualized figure must be labeled as modeled, with coverage and uncertainty disclosed. Unsupported seasons remain an open gate.

#### 5. Safety, security, and stop rules

The customer’s facilities engineer sets equipment-specific bounds, maximum step sizes, stabilization periods, and acceptable thermal margins. **No generic temperature limit is imposed by Contoso.**

| Trigger | Required action |
|---|---|
| Missing/stale critical telemetry, unknown equipment state, active excluded alarm, or maintenance | Suppress recommendations immediately. |
| A guardrail is approached or crossed | Operator restores the last approved safe setting; suspend the affected recommendation class. |
| Recommendation-related near-miss | Suspend affected live testing, investigate, remediate, and require documented reapproval. |
| Recommendation-related thermal breach or service impact | Halt affected-site testing and escalate to customer operations, Contoso Risk, and the pilot steering group. |
| Unresolved attribution or persistent measurement failure | Stop savings claims; continue only approved diagnostic work. |
| Material security incident | Disable the connection and follow the customer’s incident process. |

Use customer-approved read-only access, least privilege, tenant isolation, audit logs, and an edge/export architecture approved through OT security review. Loss of Contoso connectivity must leave existing cooling operation unchanged.

Advisory success will **not** authorize automation. Automated physical action requires a separate safety case, Legal and Risk review, and executive approval (Strategy Constraints, p. 1).

#### 6. Schedule, staffing, and commercial test

##### Two-quarter schedule

| Phase | Timing | Exit requirement |
|---|---|---|
| **Qualification and contracting** | Weeks 1–2 | Two signed candidates; sponsors, data feasibility, commercial terms, and partner scope agreed. |
| **Security, integration, baseline validation** | Weeks 2–8 | Approved access, validated mapping/metering, signed M&V plan. Capture and compare engineering hours. |
| **Shadow operation** | Weeks 8–10 | Recommendations withheld from implementation; engineer reviews and failure-mode tests passed. |
| **Bounded live advisory** | Weeks 10–22 | Controlled expansion; weekly safety/value reviews; Relecloud evidence report by day 90. |
| **Verification and commercial decision** | Weeks 23–26 | Independent results, full cost accounting, paid continuation decision, investment memo. |

These are planning windows, not guarantees. Failed gates do not compress safety work to preserve the calendar.

##### Team and budget

Reserve an eight-person core: pilot/product lead, two integration engineers, two ML/data scientists, one platform engineer, one QA/safety engineer, and one commercial/finance lead. Contract HVAC and independent M&V expertise; use shared security and Legal support.

This requires explicit capacity allocation: Contoso’s current solution-engineering pool is shared, and mechanical partner relationships are not yet contracted (Capability Inventory, p. 2).

Approve a costed ceiling covering loaded staff, partners, infrastructure, travel, and contingency. **Do not invent a dollar budget before staffing rates and partner quotes are available.** Release funding at readiness and live-operation gates.

##### Commercial experiment

- Offer a priced pilot with transparent discounts and separately identified customer-funded physical work.
- Before live testing, present a priced annual continuation proposal with defined service scope.
- Record procurement decisions and objections.
- Require at least one paid continuation at viable terms for Invest.
- Do not use savings-share as the default until measurement and liability terms are established.

#### 7. Final decision scorecard

All thresholds must be signed before live testing.

| Dimension | Proposed pass condition |
|---|---|
| **Value** | Both independent customers show positive attributable savings exceeding measurement uncertainty and acceptable net economics. |
| **Safety** | No recommendation-caused thermal breach or service impact; every near-miss closed and safeguards revalidated. |
| **Demand** | At least one signed paid continuation at economically viable terms. |
| **Repeatability** | Second-site onboarding demonstrates reusable assets and lower like-for-like engineering effort. Suggested target: **30% reduction**, explicitly a proposed management target—not an established benchmark. |
| **Contoso economics** | Measured delivery/support costs support the agreed margin model without relying on unpaid bespoke engineering. |
| **Persistence** | Evidence covers the operating conditions claimed; missing seasons are not represented as validated. |

**Invest** only if the commercial, delivery, safety, and value gates pass. **Bounded extension** if results are credible but seasonal coverage remains unresolved. **Pause** for remediable readiness or measurement gaps. **Stop** for weak net value, rejected viable pricing, persistent bespoke delivery, or unresolved safety failures.

#### 8. Immediate authorization request

Approve **qualification and contracting first**, not unconditional live deployment. Within two weeks, the pilot lead should return with:

1. Two signed design-partner agreements.
2. A costed staffing and partner plan.
3. Site-specific measurement feasibility and day-90 commitments.
4. Draft safety and experimental protocols.
5. Priced pilot and continuation offers.

**The governing principle: earn the right to expand through verified results—not recommendation volume or optimistic savings percentages.**
