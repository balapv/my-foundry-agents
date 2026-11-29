---
documentId: meeting-01-discovery
title: Discovery Workshop Notes - Smart Factory 2028
documentType: Meeting notes
opportunityId: OPP-24017
accountId: ACC-10012
documentDate: 2026-07-08
author: Jordan Lee, Solution Architect, Contoso Cloud Solutions
---

# Discovery Workshop Notes - Smart Factory 2028

**Customer:** Northstar Manufacturing
**Date:** July 8, 2026
**Location:** Northstar headquarters, Grand Rapids, Michigan
**Recorded by:** Jordan Lee, Contoso Cloud Solutions

## Attendees

| Organization | Name | Title |
|---|---|---|
| Northstar Manufacturing | Riley Morgan | Chief Information Officer |
| Northstar Manufacturing | Taylor Brooks | Chief Technology Officer |
| Northstar Manufacturing | Chris Okafor | Director, Manufacturing Systems |
| Northstar Manufacturing | Dana Kim | Plant Manager, Grand Rapids |
| Contoso Cloud Solutions | Avery Patel | Enterprise Account Executive |
| Contoso Cloud Solutions | Jordan Lee | Solution Architect |

## Purpose

Understand the goals of the Smart Factory 2028 program, the current quality inspection process and the plant systems that an AI quality inspection platform would connect to.

## Program context

- Riley Morgan described Smart Factory 2028 as a multi-year program covering AI-assisted quality inspection first and predictive maintenance second, across the four Northstar plants.
- The leadership target is a 20% reduction in scrap and rework cost by fiscal year 2028.
- Riley said the program has board-approved multi-year funding, with a fiscal year 2027 allocation for AI quality inspection.
- Riley is the executive sponsor. Taylor Brooks leads the technical evaluation and will own the program requirements document.

## Current inspection process

- Inspection combines manual visual checks with rules-based vision systems installed between 2015 and 2019.
- The current scrap rate is 4.8% against a 3.8% goal. Quality escapes found at customer sites are the largest single cost item in the quality budget.
- Dana Kim said that rules-based systems need frequent retuning when a new part family is introduced, and that inspectors override many automated rejects.

## Plant systems and data

- Each plant runs a process historian. Tag volumes are highest at Toledo.
- A manufacturing execution system (MES) runs at all four plants. Chris Okafor's Manufacturing Systems team administers it, including interface changes and release scheduling.
- Inspection results are entered into the MES today, partly by hand. Quality notifications flow from the MES to the cloud ERP.
- Northstar already uses the Contoso Analytics Lakehouse for production reporting at Grand Rapids.

## Plant operations context

- Dana Kim said changes to plant-floor systems go through monthly plant change windows.
- Plant Operations sets production schedules and approves line availability for any work on the lines.
- Grand Rapids and Fort Wayne run three shifts, five days a week. Toledo Lines 3 and 4 and the Greenville high-volume lines run continuously.

## Next steps

| Owner | Action | Due |
|---|---|---|
| Contoso - Jordan Lee | Platform demonstration with sample inspection images | July 22, 2026 |
| Northstar - Taylor Brooks | Share the program requirements document | August 1, 2026 |

## Open questions

- Which production line will host the pilot?
