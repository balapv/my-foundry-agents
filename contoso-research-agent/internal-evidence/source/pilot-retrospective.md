---
documentId: pilot-retrospective
title: Project Breeze Pilot Retrospective - Advisory Cooling Recommendations
shortTitle: Project Breeze Pilot Retrospective
documentType: Pilot retrospective
documentDate: 2025-11-20
author: Contoso Applied AI Incubation Team
version: 2.0
---

# Project Breeze Pilot Retrospective - Advisory Cooling Recommendations

**Pilot period:** 2025-06-30 to 2025-09-05 (10 weeks)
**Host customer:** Fabrikam Financial, 4 MW IT enterprise data center (one of two sites)
**Mode:** Advisory only. The system produced recommendations; Fabrikam operators decided whether to apply them manually.
**Classification:** Contoso internal. Synthetic demo data.

## Objective

Test whether a machine-learning model trained on building-management telemetry could produce chilled-water and air-handler setpoint recommendations that operators would accept and that would reduce cooling energy without violating thermal limits.

## What was built

- A read-only connector that exported BMS trend data over BACnet/IP to a Contoso analytics workspace every 5 minutes.
- A forecasting model for cooling load and a recommendation engine for four setpoints: chilled-water supply temperature, condenser-water temperature, CRAH supply-air temperature and CRAH fan speed.
- A daily recommendation report reviewed by Fabrikam's shift lead.

## Results

| Measure | Result | Notes |
|---|---|---|
| Recommendations issued | 212 | Over 10 weeks |
| Recommendations accepted by operators | 129 (61%) | Rejections were mostly during heat waves or maintenance windows |
| Estimated cooling-energy reduction | 8% to 14% | Range reflects two different baseline methods; see limitations |
| Rack inlet temperature excursions caused by accepted recommendations | 1 near-miss | Caught by an operator before any limit was exceeded |
| Planned integration time | 2 weeks | |
| Actual integration time | 7 weeks | Point mapping, naming inconsistencies and a firewall change request |
| Pricing or commercial model validated | None | Not in pilot scope |

## Measurement limitations

- The baseline period was only 3 weeks before the pilot. The pilot ran through the hottest part of summer, so the baseline and pilot weather were not comparable.
- Cooling energy was estimated from chiller power at the plant level. CRAH fan energy was not separately metered.
- IT load rose about 9% during the pilot because of a planned migration, which complicates attribution.
- The low end of the savings range uses a weather-normalized regression baseline; the high end uses a simple before/after comparison. The team considers the low end more defensible.
- No independent measurement and verification (M&V) was performed.

## Operational learnings

- Operators trusted recommendations more when each recommendation showed the reason and the expected effect.
- Recommendations issued during maintenance windows were almost always rejected; the system had no awareness of maintenance schedules.
- The near-miss occurred when a supply-air recommendation was accepted while one CRAH unit was offline. The model did not know the unit was offline because its status point was not mapped.
- Fabrikam asked for a documented rollback procedure before considering any automated control.

## What the pilot did not show

- It did not show that savings persist across seasons.
- It did not show that the approach works at a second site or with a different BMS.
- It did not establish what customers would pay, or the cost to deliver.
- It did not test any closed-loop or autonomous control.

## Retrospective conclusion (pilot team)

The pilot demonstrated that operators will act on a majority of explained recommendations and that a measurable cooling-energy reduction is plausible at a well-instrumented site. The savings estimate is not yet robust enough to support a commercial claim. Integration effort was the largest unplanned cost. The team recommended that any future work start with a longer, weather-normalized baseline, include equipment status and maintenance schedules as inputs, and agree on M&V methods with the customer before the pilot starts.
