---
documentId: proposal
title: AI Factory Modernization - Proposal for Northstar Manufacturing
documentType: Sales proposal
opportunityId: OPP-24017
accountId: ACC-10012
documentDate: 2026-10-09
author: Avery Patel, Enterprise Account Executive, Contoso Cloud Solutions
version: "1.0"
---

# AI Factory Modernization - Proposal for Northstar Manufacturing

**Prepared for:** Riley Morgan, Chief Information Officer, Northstar Manufacturing
**Prepared by:** Avery Patel, Enterprise Account Executive, Contoso Cloud Solutions
**Proposal version:** 1.0
**Date:** October 9, 2026
**Pricing valid through:** December 31, 2026

## 1. Executive summary

Northstar Manufacturing's Smart Factory 2028 program aims to reduce scrap and rework cost by 20% by fiscal year 2028. Contoso proposes the Contoso AI Factory Platform with Vision Quality Inspection at all four Northstar plants, connected to Northstar's historians, manufacturing execution system (MES) and cloud ERP.

The Grand Rapids Line 2 pilot exceeded every agreed success criterion: 96.1% defect detection recall, a 1.8% false reject rate and 140 ms edge inference latency at the 95th percentile.

The three-year investment is $2,400,000.

## 2. Business outcomes

| Outcome | Basis |
|---|---|
| Lower scrap and rework cost | Pilot recall of 96.1% compared with the current rules-based systems; earlier detection reduces downstream rework. |
| Fewer quality escapes | Consistent inspection across shifts and plants. |
| Less manual inspection and retuning | Model retraining for new part families replaces manual rules retuning. |
| Enterprise quality visibility | Plant and enterprise dashboards for defect and false reject rates. |

Based on Northstar's reported scrap rate of 4.8% and a 3.8% goal, Contoso estimates the platform can contribute a scrap-rate reduction of 0.6 to 0.9 percentage points across the four plants within 18 months of full deployment.

## 3. AI capabilities

- Vision models for surface and dimensional defect detection, trained on Northstar images.
- Active learning that routes uncertain images to Northstar inspectors for labeling.
- Model registry, versioning, drift monitoring and fleet-wide deployment from the AI Factory Platform.
- Inspector review screens to accept or override results.
- Extensible to predictive maintenance using the same platform and historian connectors.

## 4. Solution architecture

- **Edge layer:** 25 Edge Inference Nodes at inspection stations across the four plants. Nodes continue inspection during loss of cloud connectivity and synchronize results when it is restored.
- **Plant data gateway:** one per plant, brokering historian, MES and ERP traffic with outbound-only connections.
- **Cloud platform:** Contoso AI Factory Platform in a United States region for training, registry, monitoring and fleet management.
- **Integration:** Industrial Data Connectors for the process historian, MES and cloud ERP.
- **Identity and security:** enterprise single sign-on, role-based access, encryption in transit and at rest, audit logging and configurable data retention. Contoso's SOC 2 Type II report has been provided under NDA.

## 5. Implementation approach

Contoso Implementation Services will deliver the platform over 16 weeks.

| Phase | Weeks | Activities |
|---|---|---|
| Mobilization | 1-2 | Project governance, detailed plan, environment access, test plan |
| Platform foundation | 2-5 | Cloud platform, identity, plant data gateways, connector configuration |
| Wave 1 | 6-10 | Grand Rapids and Fort Wayne: edge nodes, models, solution testing, go-live |
| Wave 2 | 11-16 | Toledo and Greenville: edge nodes, models, solution testing, go-live |

- A plant goes live after successful completion of solution testing against the test plan agreed during mobilization.
- MES touchpoints will be confirmed during mobilization.
- Contoso provides hypercare for two weeks after each wave.

## 6. Roles and responsibilities

| Area | Contoso | Northstar |
|---|---|---|
| Cloud platform and edge nodes | Deploy and configure | Provide plant network access and installation space |
| Historian and ERP connectors | Configure and test | Provide system access and subject-matter experts |
| MES connector | Configure the Contoso connector | Provide MES environment access |
| Models | Train initial models and transfer knowledge | Provide labeled images and inspector time |
| Line access | Schedule work with plant contacts | Provide line availability |
| Project management | Contoso project manager | Northstar program lead |

## 7. Pricing

Three-year term. All amounts in US dollars.

| Component | Quantity | Unit price | Term | Total |
|---|---|---|---|---|
| AI Factory Platform, enterprise subscription | 1 | $380,000 per year | 3 years | $1,140,000 |
| Vision Quality Inspection, per plant | 4 | $45,000 per year | 3 years | $540,000 |
| Industrial Data Connectors (historian, MES, ERP) | 3 | $20,000 per year | 3 years | $180,000 |
| Edge Inference Node | 25 | $4,000 | One-time | $100,000 |
| Implementation Services, fixed fee | 1 | $320,000 | One-time | $320,000 |
| Premier Success Plan | 1 | $40,000 per year | 3 years | $120,000 |
| **Total** | | | | **$2,400,000** |

Subscriptions are invoiced annually in advance. Hardware and Implementation Services are invoiced at contract signature.

## 8. Assumptions

- Northstar provides timely access to plant networks, historian, MES and ERP environments and subject-matter experts.
- Northstar provides line availability for installation and testing.
- Northstar provides labeled images for initial model training.
- Pricing assumes contract signature by December 31, 2026.

## 9. Why Contoso

- A successful pilot at Grand Rapids that exceeded every agreed criterion.
- An existing Contoso relationship through the Analytics Lakehouse since 2024.
- A single platform for quality inspection now and predictive maintenance later.
- A Premier Success Plan with a designated customer success manager.
