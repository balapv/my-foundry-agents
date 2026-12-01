---
documentId: customer-interviews
title: Customer Discovery Interviews - Facility Energy and Cooling Operations
shortTitle: Customer Interviews
documentType: Customer interview summaries
documentDate: 2026-09-30
author: Contoso Strategy & Ventures, Customer Discovery Team
version: 1.3
---

# Customer Discovery Interviews - Facility Energy and Cooling Operations

**Program:** Contoso Strategy & Ventures customer discovery, July-September 2026
**Scope:** 11 enterprise customers that operate, or lease space in, data-center facilities
**Method:** 60-minute semi-structured interviews with facilities, infrastructure, sustainability and finance stakeholders. Summaries were written by the interviewer and reviewed by a second team member. Quotes are paraphrased unless marked verbatim.
**Classification:** Contoso internal. Synthetic demo data; every organization and person is fictitious.

## How to read these summaries

Each summary records the customer's facility profile, what they said about energy and cooling costs, their data and system access, their appetite for automated control, and what proof they would need. Interest levels are the interviewer's assessment on a three-point scale (Low / Medium / High). The summaries are factual notes; they do not contain a Contoso product decision.

## Summary table

| ID | Customer | Industry | Facility profile | Interest | Facility-system access | Control appetite |
|---|---|---|---|---|---|---|
| CI-01 | Northwind Health Systems | Healthcare provider | 3 owned enterprise data centers (1.2-2.5 MW IT each) | High | BMS read via BACnet/IP at 1 of 3 sites; others vendor-locked | Recommendations with operator approval |
| CI-02 | Fabrikam Financial | Financial services | 2 owned Tier III enterprise data centers (4 MW and 6 MW IT) | High | Full BMS and DCIM read access; write access possible after review | Supervised closed loop after a successful advisory phase |
| CI-03 | Tailspin Logistics | Logistics | 1 regional data center plus 40 edge server rooms | Medium | BMS polls every 15 minutes; no chiller power metering | Recommendations only |
| CI-04 | Woodgrove Bank | Financial services | Colocation tenant in 3 third-party facilities | Low | No access; colocation provider controls cooling plant | Not applicable |
| CI-05 | Litware Colocation | Colocation provider | 6 multi-tenant facilities | Medium | Full access; incumbent optimization tool deployed 3 years ago | Would compare against incumbent only |
| CI-06 | Adatum Manufacturing | Manufacturing | 1 enterprise data center plus plant server rooms | Medium | Read-only export; no write access to OT network permitted | Recommendations only, by policy |
| CI-07 | Proseware University | Higher education / research computing | 1 research-computing facility with liquid-cooled cluster | Medium | DCIM read access; cooling loop controlled by integrator | Recommendations with operator approval |
| CI-08 | Relecloud | Software as a service | 1 owned modular data center plus colocation footprint | High | Good telemetry at owned site; none in colocation | Recommendations first; open to automation later |
| CI-09 | Coho Telecom | Telecommunications | 2 data centers plus 300 central-office sites | Medium | Heterogeneous protocols (BACnet, Modbus, SNMP, proprietary) | Recommendations at fleet level |
| CI-10 | Wide World Retail | Retail | 2 owned enterprise data centers | Medium | BMS read access; small facilities team | Prefers a managed service |
| CI-11 | VanArsdel Media | Media and rendering | 1 high-density GPU rendering facility | High | Good telemetry; new rear-door heat exchangers | Wants autonomous control eventually |

## CI-01 - Northwind Health Systems

**Interviewees:** Director of Facilities Engineering; Infrastructure Finance Manager
**Interview date:** 2026-07-14

- Northwind operates three owned enterprise data centers supporting clinical systems. Utility spend for the three sites was described as "one of the five largest non-clinical operating costs".
- Cooling is the part of the energy bill the facilities team believes it can influence most. The team adjusts chilled-water setpoints manually, usually twice a year.
- Only the newest site exposes building-management data over BACnet/IP. The other two sites use a vendor-managed controller where Northwind can view dashboards but cannot export data without a paid vendor service request.
- Strong interest in AI-generated setpoint and airflow recommendations, as long as a facilities engineer approves every change. "Clinical uptime outranks any savings target. Nothing changes without a human signing off."
- Would need to see savings measured against a weather-normalized baseline before finance would fund a rollout. Finance asked how savings would be attributed when IT load changes at the same time.
- Willing to host a pilot at the newest site. Would not commit the two vendor-managed sites until a pilot shows results.

## CI-02 - Fabrikam Financial

**Interviewees:** VP Data Center Operations; Sustainability Program Lead
**Interview date:** 2026-07-21

- Most enthusiastic customer in the program. Fabrikam has an internal target to reduce facility energy intensity and wants a vendor partner that can "move faster than our facilities consultants".
- Full read access to BMS and DCIM data at both sites, with one-minute telemetry for chillers, cooling towers, CRAH units and rack inlet temperatures.
- Write access to cooling setpoints is technically possible but requires change-advisory-board approval and a documented rollback procedure.
- Would accept supervised closed-loop control of a bounded set of setpoints after an advisory phase demonstrates safe behavior for at least one full season.
- Wants monthly savings reporting suitable for the sustainability report and for internal chargeback.
- Asked whether Contoso would share financial risk (for example a savings-share commercial model). Interviewer did not commit.

## CI-03 - Tailspin Logistics

**Interviewees:** Infrastructure Operations Manager
**Interview date:** 2026-07-28

- Interested in principle, but acknowledged the data is weak. The regional data center's BMS records values every 15 minutes, and chillers have no dedicated power metering; only the whole-building utility meter is available.
- The 40 edge server rooms have temperature sensors but no airflow or power-per-unit data.
- "If you need clean data to start, we're not your customer this year."
- Would consider a pilot only if Contoso helped specify and install additional metering, which Tailspin would need to budget separately.

## CI-04 - Woodgrove Bank

**Interviewees:** Head of Infrastructure Strategy
**Interview date:** 2026-08-04

- Skeptical. Woodgrove is a colocation tenant and the providers run the cooling plants. Woodgrove pays for power through its contracts and has little influence over facility setpoints.
- "I don't see what I would buy. My provider would have to buy it, and they already tell me they are efficient."
- Would be interested only in reporting that helps compare providers during contract renewals, which is a different product.
- Not a pilot candidate.

## CI-05 - Litware Colocation

**Interviewees:** Chief Operating Officer; Director of Engineering
**Interview date:** 2026-08-11

- Litware has used an incumbent third-party cooling-optimization product at four of its six facilities for three years. The incumbent was described as "good enough, but expensive to extend to older sites".
- Litware would evaluate Contoso only against measured incumbent results at a site where both could be compared. Switching cost includes retraining operators and re-validating control sequences.
- Interested in better integration with tenant-facing sustainability reporting, where the incumbent is weak.
- Would consider a side-by-side evaluation at one of the two facilities that do not yet run the incumbent.

## CI-06 - Adatum Manufacturing

**Interviewees:** OT Security Lead; Data Center Manager
**Interview date:** 2026-08-18

- Corporate policy forbids any external system from writing to operational-technology networks, including building-management systems. The OT Security Lead stated this would not change for at least two years.
- Read-only data export from the BMS historian is possible through a one-way data diode, with a delay of about 30 minutes.
- Interest is in recommendations that operators apply manually. The Data Center Manager estimated operators could act on "a handful of recommendations per week, not hundreds".
- Requires a security review of any cloud-connected component before a pilot.

## CI-07 - Proseware University

**Interviewees:** Director of Research Computing; Facilities Energy Manager
**Interview date:** 2026-08-20

- Operates a research-computing facility with a liquid-cooled cluster and an air-cooled storage hall.
- The liquid cooling loop is managed by the integrator that installed it; Proseware has DCIM read access but no direct control interface.
- Interested in recommendations for the air-cooled hall and in understanding the interaction between the liquid loop and the chilled-water plant.
- Budget decisions follow an annual cycle; a paid pilot would need grant or sustainability-office funding.

## CI-08 - Relecloud

**Interviewees:** VP Infrastructure; Head of Sustainability
**Interview date:** 2026-08-26

- Owns one modular data center with good one-minute telemetry and also uses colocation, where it has no facility access.
- Strong interest at the owned site. Wants to see measurable savings within 90 days of starting a pilot; otherwise the internal sponsor loses budget.
- Wants carbon and energy reporting packaged with recommendations.
- Comfortable starting with recommendations and moving to automation for low-risk setpoints after trust is established.

## CI-09 - Coho Telecom

**Interviewees:** Director of Network Facilities
**Interview date:** 2026-09-02

- Two data centers plus about 300 central-office sites with small cooling systems.
- Facility systems are highly heterogeneous: BACnet at the data centers, Modbus and SNMP at many central offices, and proprietary controllers at older sites.
- Interested in fleet-level recommendations that prioritize which sites to visit, rather than real-time control.
- Integration effort across 300 sites was raised as the main barrier: "Every site is its own snowflake."

## CI-10 - Wide World Retail

**Interviewees:** IT Infrastructure Director
**Interview date:** 2026-09-09

- Two owned enterprise data centers. Energy cost reduction is a priority for the CFO.
- The facilities team is three people and is fully occupied with maintenance. They prefer a vendor-managed service over a tool they must operate.
- BMS read access is available. Write access was not discussed in depth.
- Interested in a pilot if Contoso provides the engineering effort.

## CI-11 - VanArsdel Media

**Interviewees:** Head of Rendering Infrastructure
**Interview date:** 2026-09-16

- Operates a high-density GPU rendering facility. Recently installed rear-door heat exchangers and is planning direct-to-chip liquid cooling for the next hall.
- Good telemetry, one-minute resolution, and an engineering culture comfortable with automation.
- Wants autonomous control eventually and was disappointed that Contoso has no autonomous product today.
- Highly interested in a pilot, but noted the facility configuration will change significantly in the next 12 months, which may invalidate any baseline taken now.

## Cross-interview observations (interviewer notes)

- 10 of 11 customers expressed Medium or High interest in reducing facility energy and cooling costs with software.
- 8 of 11 customers asked for recommendations with human approval as the starting mode; 1 customer (VanArsdel) wants autonomous control; 1 customer (Adatum) prohibits any write access by policy; 1 customer (Woodgrove) has no control over its facilities.
- 7 of 11 customers asked how savings would be measured and attributed, especially when IT load and weather change.
- Facility-system access varies widely: 4 customers (Fabrikam, Litware, Relecloud, VanArsdel) have good, frequent telemetry at one or more sites; 5 (Northwind, Adatum, Proseware, Coho, Wide World) have partial, delayed or heterogeneous access; 2 (Tailspin, Woodgrove) have little or no usable access.
- 6 of 11 customers raised rollback, change control or operator approval as a requirement.
- 1 customer (Litware) already runs an incumbent optimization product.
- 7 customers (Northwind, Fabrikam, Tailspin, Litware, Relecloud, Wide World, VanArsdel) said they would consider hosting a pilot at one site, several with conditions; none committed to a multi-site rollout before seeing pilot results.
