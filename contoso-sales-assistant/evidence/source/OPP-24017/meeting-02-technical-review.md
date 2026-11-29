---
documentId: meeting-02-technical-review
title: Technical and Architecture Review - Pilot Results
documentType: Meeting notes
opportunityId: OPP-24017
accountId: ACC-10012
documentDate: 2026-09-10
author: Jordan Lee, Solution Architect, Contoso Cloud Solutions
---

# Technical and Architecture Review - Pilot Results

**Customer:** Northstar Manufacturing
**Date:** September 10, 2026
**Location:** Microsoft Teams meeting
**Recorded by:** Jordan Lee, Contoso Cloud Solutions

## Attendees

| Organization | Name | Title |
|---|---|---|
| Northstar Manufacturing | Taylor Brooks | Chief Technology Officer |
| Northstar Manufacturing | Chris Okafor | Director, Manufacturing Systems |
| Northstar Manufacturing | Ravi Shah | Lead Data Engineer |
| Contoso Cloud Solutions | Avery Patel | Enterprise Account Executive |
| Contoso Cloud Solutions | Jordan Lee | Solution Architect |
| Contoso Cloud Solutions | Casey Nguyen | Sales Engineer |

## Purpose

Review the final results of the four-week pilot on Grand Rapids Line 2 and the target architecture for a four-plant deployment.

## Pilot results

| Success criterion (agreed August 5) | Target | Result |
|---|---|---|
| Defect detection recall | 95% or higher | 96.1% |
| False reject rate | 2.5% or lower | 1.8% |
| Edge inference latency, p95 | Under 250 ms | 140 ms |
| Historian ingestion | Stable for the pilot period | No gaps recorded |
| MES connector, read-only (staging) | Work orders and lot genealogy returned correctly | Passed |

- The pilot ran August 5 to September 2 on Grand Rapids Line 2.
- A labeling backlog for a new part family in week 2 was cleared by the Northstar quality team.
- The MES connector was tested read-only against the MES staging environment. Writing inspection results back to the production MES was not part of the pilot.

## Architecture review

- **Edge:** inspection-station edge inference nodes on each line, managed from the AI Factory Platform.
- **Plant data gateway:** one per plant, brokering historian, MES and ERP connector traffic.
- **Cloud platform:** model training, model registry, monitoring and fleet management in the Contoso AI Factory Platform, United States region.
- **Connectors:** historian, MES and ERP connectors from the Industrial Data Connectors product.
- **Identity:** enterprise single sign-on for platform users.

Taylor Brooks said the platform meets the program's technical requirements and that the technology team is satisfied with the pilot.

## Follow-ups

| Owner | Action | Due |
|---|---|---|
| Contoso - Jordan Lee | Document single sign-on group-to-role mapping | September 24, 2026 |
| Contoso - Jordan Lee | Provide historian connector throughput guidance for Toledo tag volumes | September 24, 2026 |
| Contoso - Casey Nguyen | Confirm GPU capacity region for model training | October 15, 2026 |

## Open questions

- Approach for writing inspection results back to the production MES.
- Ownership of model retraining after go-live (raised by Ravi Shah on July 22).
