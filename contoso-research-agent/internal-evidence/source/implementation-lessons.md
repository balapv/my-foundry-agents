---
documentId: implementation-lessons
title: Implementation Lessons - Industrial and Facility Analytics Engagements
shortTitle: Implementation Lessons
documentType: Lessons learned register
documentDate: 2026-08-31
author: Contoso Solution Engineering Practice
version: 3.0
---

# Implementation Lessons - Industrial and Facility Analytics Engagements

**Scope:** Lessons recorded from Project Breeze and from four earlier Contoso industrial analytics engagements (manufacturing lines, warehouse refrigeration, campus buildings and a water utility pump station), 2023-2026.
**Classification:** Contoso internal. Synthetic demo data.

## Lessons register

| ID | Lesson | Source engagement | Impact |
|---|---|---|---|
| IL-01 | Point mapping and naming normalization took longer than model development in every engagement. | All five | Integration schedules slipped by 2x to 4x |
| IL-02 | Customers with 15-minute or slower telemetry did not produce useful optimization models without added metering. | Warehouse refrigeration; campus buildings | Two engagements paused for metering upgrades |
| IL-03 | Operators accepted recommendations more often when each one included a plain-language reason and the expected effect. | Project Breeze; manufacturing lines | Acceptance rose after explanations were added |
| IL-04 | Equipment status, alarms and maintenance schedules must be inputs; recommendations that ignore them lose operator trust quickly. | Project Breeze; water utility | One near-miss; one engagement paused for two weeks |
| IL-05 | Savings claims were disputed whenever the baseline was short or not weather-normalized. | Project Breeze; campus buildings | Customer finance teams rejected early savings reports |
| IL-06 | OT security reviews took 4 to 10 weeks and were often on the critical path. | Manufacturing lines; water utility | Start dates moved by one to two months |
| IL-07 | Engagements with a named operations sponsor and a named finance sponsor progressed; engagements with only a sustainability sponsor stalled at budget approval. | All five | Three of five reached a second phase |
| IL-08 | Each new site with a different control vendor required substantial new integration work. | Campus buildings; water utility | Second-site effort was close to first-site effort |
| IL-09 | Customers asked for written rollback procedures before any automated action, even for low-risk setpoints. | Project Breeze; water utility | Added documentation effort |
| IL-10 | Agreeing measurement and verification methods in writing before the pilot avoided later disputes. | Water utility | Only engagement with an uncontested savings report |
| IL-11 | Models tuned at one site needed site-specific retuning (equipment mix, control sequences, climate) before recommendations were usable at another site. | Campus buildings; warehouse refrigeration | Second-site tuning took 3 to 5 weeks |

## Practice recommendations for future facility analytics pilots

- Budget integration effort as the largest single work item.
- Require one-minute or better telemetry, or include metering in scope.
- Map equipment status and maintenance calendars before issuing recommendations.
- Use a weather-normalized baseline of at least one full season where possible.
- Agree on M&V methods, rollback and approval workflow before go-live.
- Secure both an operations sponsor and a finance sponsor.
