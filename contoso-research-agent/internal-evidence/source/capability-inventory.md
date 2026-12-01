---
documentId: capability-inventory
title: Contoso Capability Inventory - Facility Operations Analytics
shortTitle: Capability Inventory
documentType: Capability inventory
documentDate: 2026-10-01
author: Contoso Office of the CTO, Portfolio Architecture
version: 1.1
---

# Contoso Capability Inventory - Facility Operations Analytics

**Purpose:** Record the capabilities Contoso has, partially has, or lacks for software that analyzes and optimizes facility operations in customer computing facilities.
**Classification:** Contoso internal. Synthetic demo data.

## Capability status key

- **Available:** In production use with customers today.
- **Partial:** Exists as a prototype, a single-customer build or a capability in another business that has not been adapted.
- **Gap:** Not available today.

## Capabilities

| Area | Capability | Status | Notes |
|---|---|---|---|
| Data platform | Time-series ingestion and storage at scale | Available | Used by Contoso industrial analytics customers |
| Data platform | Secure customer-tenant analytics workspaces | Available | Standard Contoso offering |
| Data platform | Streaming telemetry pipelines | Available | Sub-minute ingestion used in industrial analytics |
| Machine learning | Managed AI inference service | Available | Hosts customer and Contoso models in production |
| Machine learning | Forecasting models for load and demand | Available | Reused in Project Breeze |
| Machine learning | Anomaly detection on equipment telemetry | Available | Production use in manufacturing-line monitoring |
| Machine learning | Optimization and recommendation engine | Partial | Project Breeze prototype; one site, one season |
| Machine learning | Explanations for each recommendation | Partial | Basic templates from Project Breeze |
| Facility integration | BACnet/IP read connector | Partial | Read-only prototype; tested with one BMS |
| Facility integration | Modbus and SNMP connectors | Gap | Not built |
| Facility integration | Common facility point-naming and mapping layer | Gap | Point mapping was manual in Project Breeze |
| Facility integration | DCIM product integrations | Gap | No packaged integrations |
| Control | Write-back to BMS setpoints | Gap | Never built; requires security and safety design |
| Control | Supervised or autonomous closed-loop control | Gap | No product, no safety case |
| Control | Equipment-status and maintenance-window awareness | Gap | Identified as a cause of the Project Breeze near-miss |
| Measurement | Measurement and verification (M&V) methodology | Gap | Weather-normalized baseline was ad hoc |
| Measurement | Energy and carbon reporting dashboards | Available | Existing sustainability reporting product |
| Deployment | Cloud and edge deployment of analytics components | Available | Edge gateway runtime used at customer plants |
| Operations | Monitoring and alerting for deployed models | Available | Standard platform capability |
| Governance | Security review, identity and access governance | Available | Standard platform controls; OT-specific review is case by case |
| Domain expertise | HVAC and mechanical engineering staff | Partial | Two engineers with HVAC background; no licensed mechanical engineer |
| Delivery | Solution engineering capacity | Partial | Shared team of about 6 engineers across all incubation projects |
| Delivery | Partner network for on-site mechanical work | Partial | Informal relationships; no contracted partners |
| Commercial | Pricing and packaging for facility optimization | Gap | Not defined |
| Commercial | Reference customers | Gap | Project Breeze host has not agreed to be a public reference |

## Strengths

- Contoso already runs time-series ingestion, analytics workspaces and sustainability reporting for enterprise customers, so data and reporting foundations exist.
- Forecasting capability is proven in other Contoso products.
- Existing customer relationships with infrastructure and sustainability buyers.

## Gaps that would need investment

- Facility integration breadth: only one read-only protocol prototype; no mapping layer.
- Control safety: no write-back, no safety case, no equipment-status awareness.
- Measurement credibility: no standard M&V method.
- Domain depth: limited mechanical engineering expertise.
- Delivery capacity: a small shared team.
- Commercial readiness: no pricing, packaging or references.
