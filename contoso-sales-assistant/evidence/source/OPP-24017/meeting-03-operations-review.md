---
documentId: meeting-03-operations-review
title: Operations Review Notes - Toledo Plant
documentType: Meeting notes
opportunityId: OPP-24017
accountId: ACC-10012
documentDate: 2026-10-14
author: Jordan Lee, Solution Architect, Contoso Cloud Solutions
---

# Operations Review Notes - Toledo Plant

**Customer:** Northstar Manufacturing
**Date:** October 14, 2026
**Location:** Northstar Toledo plant, Toledo, Ohio
**Recorded by:** Jordan Lee, Contoso Cloud Solutions

## Attendees

| Organization | Name | Title |
|---|---|---|
| Northstar Manufacturing | Morgan Chen | Vice President, Plant Operations |
| Northstar Manufacturing | Sam Whitaker | Plant Manager, Toledo |
| Northstar Manufacturing | Dana Kim | Plant Manager, Grand Rapids |
| Northstar Manufacturing | Chris Okafor | Director, Manufacturing Systems |
| Contoso Cloud Solutions | Avery Patel | Enterprise Account Executive |
| Contoso Cloud Solutions | Jordan Lee | Solution Architect |
| Contoso Cloud Solutions | Elliot Grant | Delivery Manager |

## Purpose

At Riley Morgan's request, walk the Plant Operations team through proposal version 1.0 and the implementation timeline.

## Discussion

- Avery Patel summarized the proposal scope. Elliot Grant presented the 16-week implementation timeline with two deployment waves of two plants each.
- Morgan Chen asked who owns integration with the existing MES: building the interface, testing it, and the cutover on each line.
- Morgan asked what happens if deployment work interrupts production, and how inspection stations would switch from the current systems to the new system.
- Morgan said Toledo Lines 3 and 4 and the Greenville high-volume lines run 24x7, and that production downtime during changeover is not acceptable.
- Morgan asked for a way to return to the current inspection process if the new system does not perform after switchover.
- Morgan asked for a plant-by-plant rollout sequence and for acceptance criteria agreed before each plant goes live.
- Sam Whitaker said the Toledo maintenance calendar for the first quarter is set in late November.
- Chris Okafor said Manufacturing Systems has limited capacity for MES changes in the first quarter because of a scheduled MES upgrade at Fort Wayne.
- Elliot Grant said Contoso normally builds the detailed deployment plan, including cutover steps, during the mobilization phase after contract signature.
- Avery Patel committed to share a deployment approach covering phased rollout, MES integration responsibilities and rollback before the proposal review.

## Action items

| Owner | Action | Due | Status at close of meeting |
|---|---|---|---|
| Contoso - Avery Patel | Share a deployment approach covering phased rollout, MES integration responsibilities and rollback | October 28, 2026 | Open |
| Northstar - Sam Whitaker | Share Toledo Line 3 and Line 4 maintenance window calendar | October 21, 2026 | Open |
| Northstar - Chris Okafor | Share the first-quarter MES change calendar | October 21, 2026 | Open |

## Open questions

- Who owns MES integration build, testing and cutover?
- How will production continue during inspection-station changeover on 24x7 lines?
- What is the rollback path to the current inspection process?
- What acceptance criteria apply before each plant goes live?
