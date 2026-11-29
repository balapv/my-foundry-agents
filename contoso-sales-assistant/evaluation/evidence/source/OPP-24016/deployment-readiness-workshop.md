---
documentId: deployment-readiness-workshop
title: Deployment Readiness Workshop Notes - Predictive Maintenance Rollout
documentType: Meeting notes
opportunityId: OPP-24016
accountId: ACC-10008
documentDate: 2026-11-10
author: Jordan Lee, Solution Architect, Contoso Cloud Solutions
---

# Deployment Readiness Workshop Notes - Predictive Maintenance Rollout

**Customer:** Fabrikam Inc
**Date:** November 10, 2026
**Location:** Fabrikam Dayton plant, on site, 3 hours
**Recorded by:** Jordan Lee, Contoso Cloud Solutions

## Attendees

| Organization | Name | Title |
|---|---|---|
| Fabrikam Inc | Lucas Kaplan | Director, Operations |
| Fabrikam Inc | Lucas Ferreira | Director, IT Applications |
| Contoso Cloud Solutions | Avery Patel | Enterprise Account Executive |
| Contoso Cloud Solutions | Jordan Lee | Solution Architect |
| Contoso Cloud Solutions | Elliot Grant | Delivery Manager |

## Background

During a plant walk-through on October 27, Lucas Kaplan raised three concerns before he would support the rollout: (1) who owns the integration with Fabrikam's maintenance management system (CMMS) during build and cutover, (2) how the line will keep running if the new alerts misfire during the first weeks, and (3) how Fabrikam can roll back to its current maintenance schedule. Contoso agreed to bring a deployment approach to this workshop.

## Discussion

### CMMS integration ownership

- Elliot Grant presented a responsibility matrix: Contoso builds and tests the CMMS connector; Lucas Ferreira's team owns the CMMS configuration changes and approves the production cutover.
- Lucas Kaplan and Lucas Ferreira accepted the matrix with one change (Fabrikam approves the cutover date, not Contoso). Contoso updated the matrix in the meeting.

### Production continuity and rollback

- The rollout starts on one line for six weeks with alerts running in parallel to the current time-based maintenance schedule. Technicians keep the current schedule until Operations agrees the alerts are reliable.
- Rollback: alerts can be switched off per line within one hour, and the current schedule stays active throughout the parallel period.
- Lucas Kaplan said this answers his continuity and rollback concerns.

### Acceptance criteria

- Agreed acceptance criteria for moving beyond the first line: alert precision of at least 80 percent over the six-week parallel run, no unplanned stoppage caused by the solution, and technician sign-off from the line supervisor.

## Outcome

- Lucas Kaplan signed the deployment approach and acceptance criteria on behalf of Operations at the end of the workshop.
- Lucas Kaplan said: "Operations is comfortable. I will tell Bianca we support the proposal."
- No open operational actions remain.
