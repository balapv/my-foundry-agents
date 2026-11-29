---
documentId: customer-requirements
title: Smart Factory 2028 - AI Quality Platform Requirements
documentType: Customer requirements
opportunityId: OPP-24017
accountId: ACC-10012
documentDate: 2026-08-01
author: Taylor Brooks, Chief Technology Officer, Northstar Manufacturing
version: "1.2"
---

# Smart Factory 2028 - AI Quality Platform Requirements

**Issued by:** Northstar Manufacturing, Technology and Engineering
**Document owner:** Taylor Brooks, Chief Technology Officer
**Version:** 1.2
**Date:** August 1, 2026
**Contributors:** Chris Okafor (Manufacturing Systems), Priya Natarajan (Information Security), Ravi Shah (Data Engineering), Dana Kim (Plant Operations, Grand Rapids)

## 1. Purpose

This document describes Northstar Manufacturing's requirements for an AI-assisted quality inspection platform for the Smart Factory 2028 program. Vendors use it to prepare a solution proposal. Requirement identifiers are referenced in evaluation and contract documents.

## 2. Scope

- AI-assisted visual quality inspection at four plants: Grand Rapids (Michigan), Fort Wayne (Indiana), Toledo (Ohio) and Greenville (South Carolina).
- Integration with the plant process historians, the manufacturing execution system (MES) and the cloud ERP.
- A platform that can later support predictive maintenance use cases.

## 3. Functional requirements

| ID | Requirement |
|---|---|
| FR-01 | Detect surface and dimensional defects on machined components at inspection stations on each in-scope line. |
| FR-02 | Support model training and retraining for new part families without vendor involvement for routine changes. |
| FR-03 | Provide inspector review screens for flagged parts, with the ability to accept or override a result. |
| FR-04 | Record inspection results against the work order and lot in the MES. |
| FR-05 | Raise quality notifications in the cloud ERP for confirmed defects. |
| FR-06 | Provide plant and enterprise dashboards for defect rates, false reject rates and model performance. |

## 4. Technical requirements

| ID | Requirement |
|---|---|
| TR-01 | Defect detection recall of 95% or higher on agreed test sets. |
| TR-02 | False reject rate of 2.5% or lower. |
| TR-03 | Edge inference latency under 250 ms at the 95th percentile. |
| TR-04 | Continue inspection at the line if the connection between the plant and the cloud platform is lost, and synchronize results when it is restored. |
| TR-05 | Ingest historian data at Toledo tag volumes without data loss. |
| TR-06 | Use enterprise single sign-on and role-based access for all users. |
| TR-07 | Central model registry, versioning and monitoring across plants. |

## 5. Security requirements

| ID | Requirement |
|---|---|
| SR-01 | Network isolation between plant operational-technology networks and the cloud platform; no inbound connections to plant networks. |
| SR-02 | Encryption of data in transit and at rest. |
| SR-03 | Data residency in the United States. |
| SR-04 | Audit logging of administrative and model-management actions, retained for at least one year. |
| SR-05 | Completion of the Northstar vendor security questionnaire and provision of current independent audit reports and penetration-test summaries. |
| SR-06 | Configurable data-retention periods for inspection images and results. |

## 6. Operational requirements

| ID | Requirement |
|---|---|
| OR-01 | Deployment and changeover activities must not cause unplanned production downtime. Work on continuously operating lines (Toledo Lines 3 and 4 and the Greenville high-volume lines) must fit within maintenance windows approved by Plant Operations. |
| OR-02 | Deployment must be phased plant by plant, with each plant stabilized before the next begins. |
| OR-03 | A documented rollback path to the existing inspection process must be available for each line, executable within one shift. |
| OR-04 | Each plant must complete operational validation, including a parallel run alongside the existing inspection process, before go-live. Plant Operations signs off each plant's go-live. |
| OR-05 | Responsibilities for MES integration build, testing and cutover must be defined between the vendor and Northstar Manufacturing Systems before deployment begins. |
| OR-06 | Support coverage aligned with plant operating hours, including 24x7 coverage for continuously operating lines. |

## 7. Implementation requirements

| ID | Requirement |
|---|---|
| IR-01 | Implementation plan with phases, milestones and named roles for vendor and Northstar teams. |
| IR-02 | Implementation sequencing that accounts for the Northstar MES release calendar and plant change windows. |
| IR-03 | Knowledge transfer to Northstar data engineering and quality teams. |
| IR-04 | First plant in production within six months of contract signature. |

## 8. Commercial requirements

| ID | Requirement |
|---|---|
| CR-01 | Three-year subscription term with pricing for each component. |
| CR-02 | Payment schedule options. |
| CR-03 | Pricing valid through at least the end of calendar year 2026. |
| CR-04 | Purchases over $1 million follow the Northstar procurement approval process: procurement package, CFO approval and steering committee review. |

## 9. Evaluation approach

Northstar will evaluate proposals on solution capability, pilot results, architecture, security, implementation approach and commercial terms. The Technology and Engineering team leads the technical evaluation. Information Security leads the security review. Procurement manages commercial terms and the approval package.
