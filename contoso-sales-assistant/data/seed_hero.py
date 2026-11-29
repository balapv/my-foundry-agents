"""Hand-authored records for the Northstar Manufacturing account (hero scenario).

These records are imported by data/generate_data.py. They store sales-system facts
only: profile data, CRM fields, documented stakeholder roles and factual activity
summaries. They contain no interpretation, scoring or recommendation.

All people, companies and events are synthetic. Contacts and activities refer to
each other through symbolic keys that generate_data.py replaces with record IDs.
"""

from __future__ import annotations

ACCOUNT = {
    "name": "Northstar Manufacturing",
    "industry": "Advanced Manufacturing",
    "subIndustry": "Precision components and industrial assemblies",
    "segment": "Enterprise",
    "headquarters": {"city": "Grand Rapids", "region": "Michigan", "country": "United States"},
    "salesRegion": "North America - Central",
    "employeeCount": 9400,
    "annualRevenueUsd": 3100000000,
    "relationshipType": "Customer",
    "customerSince": "2024-03-29",
    "website": "https://northstar-manufacturing.example.com",
    "description": (
        "Manufacturer of precision machined components and industrial assemblies for the "
        "heavy-equipment, energy and agricultural-machinery markets. Operates four plants in "
        "the United States."
    ),
    "operatingFootprint": [
        "Grand Rapids, Michigan plant: three shifts, five days a week",
        "Fort Wayne, Indiana plant: three shifts, five days a week",
        "Toledo, Ohio plant: continuous 24x7 production on Lines 3 and 4",
        "Greenville, South Carolina plant: continuous 24x7 production on its high-volume lines",
    ],
    "strategicInitiatives": [
        "Smart Factory 2028: AI-assisted quality inspection and predictive maintenance across all plants",
        "Reduce scrap and rework cost by 20% by fiscal year 2028",
        "Standardize plant data on a common industrial data platform",
    ],
    "technologyEnvironment": [
        "Manufacturing execution system (MES) at all four plants, administered by the Northstar Manufacturing Systems team",
        "Process historian at each plant",
        "Cloud ERP for finance, supply chain and quality notifications",
        "Enterprise single sign-on for all business applications",
        "Contoso Analytics Lakehouse subscription since 2024",
    ],
}

# Order matters: contact IDs are assigned in this order.
CONTACTS = [
    {"key": "riley", "fullName": "Riley Morgan", "title": "Chief Information Officer",
     "department": "Information Technology", "location": "Grand Rapids, Michigan", "reportsTo": None},
    {"key": "taylor", "fullName": "Taylor Brooks", "title": "Chief Technology Officer",
     "department": "Technology and Engineering", "location": "Grand Rapids, Michigan", "reportsTo": None},
    {"key": "morgan", "fullName": "Morgan Chen", "title": "Vice President, Plant Operations",
     "department": "Plant Operations", "location": "Toledo, Ohio", "reportsTo": None},
    {"key": "jamie", "fullName": "Jamie Alvarez", "title": "Senior Procurement Manager",
     "department": "Procurement", "location": "Grand Rapids, Michigan", "reportsTo": None},
    {"key": "priya", "fullName": "Priya Natarajan", "title": "Director, Information Security",
     "department": "Information Technology", "location": "Grand Rapids, Michigan", "reportsTo": "riley"},
    {"key": "chris", "fullName": "Chris Okafor", "title": "Director, Manufacturing Systems",
     "department": "Information Technology", "location": "Fort Wayne, Indiana", "reportsTo": "riley"},
    {"key": "ravi", "fullName": "Ravi Shah", "title": "Lead Data Engineer",
     "department": "Technology and Engineering", "location": "Grand Rapids, Michigan", "reportsTo": "taylor"},
    {"key": "dana", "fullName": "Dana Kim", "title": "Plant Manager, Grand Rapids",
     "department": "Plant Operations", "location": "Grand Rapids, Michigan", "reportsTo": "morgan"},
    {"key": "sam", "fullName": "Sam Whitaker", "title": "Plant Manager, Toledo",
     "department": "Plant Operations", "location": "Toledo, Ohio", "reportsTo": "morgan"},
    {"key": "elena", "fullName": "Elena Vasquez", "title": "Chief Financial Officer",
     "department": "Finance", "location": "Grand Rapids, Michigan", "reportsTo": None},
]

# Contoso colleagues who join customer activities (not sellers of record).
AVERY = {"name": "Avery Patel", "role": "Enterprise Account Executive"}
JORDAN = {"name": "Jordan Lee", "role": "Solution Architect"}
CASEY = {"name": "Casey Nguyen", "role": "Sales Engineer"}
ELLIOT = {"name": "Elliot Grant", "role": "Delivery Manager"}
GABRIEL = {"name": "Gabriel Stone", "role": "Regional Sales Director"}

HERO_OPPORTUNITY = {
    "opportunityId": "OPP-24017",
    "name": "AI Factory Modernization",
    "type": "Expansion",
    "stage": "Proposal",
    "amount": 2400000,
    "probability": 60,
    "forecastCategory": "Best Case",
    "createdDate": "2026-06-15",
    "closeDate": "2026-12-31",
    "leadSource": "Existing customer",
    "summary": (
        "Smart Factory 2028 program: AI-assisted vision quality inspection on the Contoso AI Factory "
        "Platform across Northstar's four plants, with industrial data connectors (historian, MES and "
        "ERP), edge inference nodes, implementation services and a Premier Success Plan. Three-year term. "
        "Pilot on Grand Rapids Line 2 completed in September 2026."
    ),
    "nextStep": (
        "Proposal follow-up meeting with Riley Morgan, Taylor Brooks and Jamie Alvarez: walk through the "
        "pricing breakdown and payment options and confirm the path to contract."
    ),
    "nextStepDate": "2026-11-17",
    "solutionAreas": ["AI Platform", "Vision Quality Inspection", "Industrial Data Integration",
                      "Edge Computing", "Services"],
    "technicalEvaluationStatus": "Completed",
    "securityReviewStatus": "In Review",
    "proposalStatus": "Under Customer Review",
    "proposalDeliveredDate": "2026-10-09",
    "competitors": ["Status quo: existing rules-based inspection systems"],
    "stageHistory": [
        {"stage": "Prospecting", "enteredDate": "2026-06-15", "exitedDate": "2026-06-22"},
        {"stage": "Qualification", "enteredDate": "2026-06-22", "exitedDate": "2026-07-08"},
        {"stage": "Discovery", "enteredDate": "2026-07-08", "exitedDate": "2026-08-05"},
        {"stage": "Solution Design", "enteredDate": "2026-08-05", "exitedDate": "2026-10-06"},
        {"stage": "Proposal", "enteredDate": "2026-10-06", "exitedDate": None},
    ],
    "closedDate": None,
    "closeReason": None,
}

# Earlier closed-won opportunity that established the customer relationship.
HISTORICAL_OPPORTUNITY = {
    "opportunityId": "OPP-24003",
    "name": "Plant Analytics Starter",
    "type": "New Business",
    "stage": "Closed Won",
    "amount": 185000,
    "probability": 100,
    "forecastCategory": "Closed",
    "createdDate": "2023-11-02",
    "closeDate": "2024-03-29",
    "leadSource": "Partner referral",
    "summary": (
        "Analytics Lakehouse subscription for production reporting at the Grand Rapids plant, "
        "with a fixed-fee onboarding package."
    ),
    "nextStep": None,
    "nextStepDate": None,
    "solutionAreas": ["Data Platform", "Services"],
    "technicalEvaluationStatus": "Completed",
    "securityReviewStatus": "Approved",
    "proposalStatus": "Accepted",
    "proposalDeliveredDate": "2024-02-09",
    "competitors": [],
    "stageHistory": [
        {"stage": "Qualification", "enteredDate": "2023-11-02", "exitedDate": "2023-12-04"},
        {"stage": "Discovery", "enteredDate": "2023-12-04", "exitedDate": "2024-01-10"},
        {"stage": "Solution Design", "enteredDate": "2024-01-10", "exitedDate": "2024-02-09"},
        {"stage": "Proposal", "enteredDate": "2024-02-09", "exitedDate": "2024-03-08"},
        {"stage": "Negotiation", "enteredDate": "2024-03-08", "exitedDate": "2024-03-29"},
        {"stage": "Closed Won", "enteredDate": "2024-03-29", "exitedDate": None},
    ],
    "closedDate": "2024-03-29",
    "closeReason": "Selected Contoso",
}

HERO_CONFIGURATION = {
    "configurationVersion": "1.0",
    "lastUpdatedDate": "2026-10-09",
    "termMonths": 36,
    "scopeSummary": (
        "Contoso AI Factory Platform with vision quality inspection at four plants (Grand Rapids, Fort Wayne, "
        "Toledo, Greenville), historian, MES and ERP connectors, 25 edge inference nodes, fixed-fee "
        "implementation services and a three-year Premier Success Plan."
    ),
    "lineItems": [
        {"productId": "PRD-1001", "quantity": 1, "unitPrice": 380000, "termYears": 3,
         "notes": "Enterprise subscription."},
        {"productId": "PRD-1002", "quantity": 4, "unitPrice": 45000, "termYears": 3,
         "notes": "One license per plant."},
        {"productId": "PRD-1004", "quantity": 3, "unitPrice": 20000, "termYears": 3,
         "notes": "Historian, MES and ERP connectors."},
        {"productId": "PRD-1005", "quantity": 25, "unitPrice": 4000, "termYears": None,
         "notes": "Inspection-station edge nodes."},
        {"productId": "SVC-2001", "quantity": 1, "unitPrice": 320000, "termYears": None,
         "notes": "Platform deployment, connector configuration, model onboarding and plant go-live "
                  "support for four plants."},
        {"productId": "SVC-2003", "quantity": 1, "unitPrice": 40000, "termYears": 3, "notes": None},
    ],
}

HISTORICAL_CONFIGURATION = {
    "configurationVersion": "1.0",
    "lastUpdatedDate": "2024-02-09",
    "termMonths": 36,
    "scopeSummary": "Analytics Lakehouse for production reporting at the Grand Rapids plant, with onboarding services.",
    "lineItems": [
        {"productId": "PRD-1009", "quantity": 1, "unitPrice": 50000, "termYears": 3, "notes": None},
        {"productId": "SVC-2001", "quantity": 1, "unitPrice": 35000, "termYears": None,
         "notes": "Onboarding package."},
    ],
}

# Documented opportunity stakeholder map for OPP-24017, as maintained by the seller.
HERO_STAKEHOLDER_MAP = {
    "lastUpdatedDate": "2026-10-14",
    "stakeholders": [
        {"contact": "riley", "buyingRole": "Executive Sponsor", "isDecisionMaker": True,
         "relationshipStatus": "Strong", "addedDate": "2026-06-15",
         "notes": "Sponsor of the Smart Factory 2028 program."},
        {"contact": "taylor", "buyingRole": "Technical Evaluator", "isDecisionMaker": True,
         "relationshipStatus": "Strong", "addedDate": "2026-06-24",
         "notes": "Owns the technical evaluation and the requirements document."},
        {"contact": "chris", "buyingRole": "Technical Evaluator", "isDecisionMaker": False,
         "relationshipStatus": "Established", "addedDate": "2026-07-08",
         "notes": "Manufacturing Systems team administers the MES."},
        {"contact": "priya", "buyingRole": "Security Reviewer", "isDecisionMaker": False,
         "relationshipStatus": "Established", "addedDate": "2026-09-17", "notes": None},
        {"contact": "jamie", "buyingRole": "Procurement", "isDecisionMaker": False,
         "relationshipStatus": "Developing", "addedDate": "2026-10-09", "notes": None},
        {"contact": "morgan", "buyingRole": "Business User", "isDecisionMaker": False,
         "relationshipStatus": "New", "addedDate": "2026-10-14",
         "notes": "Leads plant operations across the four plants."},
    ],
}

HISTORICAL_STAKEHOLDER_MAP = {
    "lastUpdatedDate": "2024-03-29",
    "stakeholders": [
        {"contact": "riley", "buyingRole": "Executive Sponsor", "isDecisionMaker": True,
         "relationshipStatus": "Established", "addedDate": "2023-11-02", "notes": None},
        {"contact": "dana", "buyingRole": "Business User", "isDecisionMaker": False,
         "relationshipStatus": "Established", "addedDate": "2023-12-04", "notes": None},
        {"contact": "jamie", "buyingRole": "Procurement", "isDecisionMaker": False,
         "relationshipStatus": "Developing", "addedDate": "2024-02-09", "notes": None},
    ],
}


def _c(owner, assignee, description, due, status, completed=None):
    return {"owner": owner, "assignee": assignee, "description": description,
            "dueDate": due, "status": status, "completedDate": completed}


def _a(date, atype, subject, customers, contoso, summary, *, status="Completed",
       commitments=(), questions=(), documents=(), opportunity="OPP-24017"):
    return {"opportunity": opportunity, "date": date, "type": atype, "status": status,
            "subject": subject, "customers": list(customers), "contoso": list(contoso),
            "summary": summary, "commitments": list(commitments),
            "openQuestions": list(questions), "documents": list(documents)}


HISTORICAL_ACTIVITIES = [
    _a("2023-12-04", "Meeting", "Production reporting requirements session", ["riley", "dana"], [AVERY],
       "Reviewed production reporting needs for the Grand Rapids plant. Dana Kim described daily scrap and "
       "output reports compiled manually from historian and MES exports.", opportunity="OPP-24003"),
    _a("2024-02-09", "Email", "Plant Analytics Starter proposal delivered", ["riley", "jamie"], [AVERY],
       "Avery Patel sent the Plant Analytics Starter proposal: three-year Analytics Lakehouse subscription "
       "and onboarding package, total $185,000.", opportunity="OPP-24003"),
    _a("2024-03-29", "Email", "Order form signed", ["jamie"], [AVERY],
       "Jamie Alvarez returned the countersigned order form for Plant Analytics Starter.",
       opportunity="OPP-24003"),
]

HERO_ACTIVITIES = [
    _a("2026-06-15", "Call", "Introductory call: Smart Factory 2028", ["riley"], [AVERY],
       "Riley Morgan described the Smart Factory 2028 program: AI-assisted quality inspection first, "
       "predictive maintenance second, across all four plants. The leadership target is a 20% reduction in "
       "scrap and rework cost by fiscal year 2028. Riley asked Contoso to run a discovery workshop with the "
       "technology and manufacturing systems teams.",
       commitments=[_c("Contoso", "Avery Patel", "Propose a discovery workshop agenda.", "2026-06-24",
                       "Completed", "2026-06-24")]),
    _a("2026-06-24", "Email", "Discovery workshop agenda", ["riley", "taylor"], [AVERY],
       "Avery Patel sent the discovery workshop agenda. Riley Morgan confirmed attendance from Taylor Brooks, "
       "Chris Okafor and Dana Kim for July 8 in Grand Rapids."),
    _a("2026-07-08", "Workshop", "Discovery workshop, Grand Rapids", ["riley", "taylor", "chris", "dana"],
       [AVERY, JORDAN],
       "Reviewed Smart Factory 2028 goals, current inspection processes and plant data sources. Quality "
       "escapes and manual inspection are the main cost drivers; the scrap rate is 4.8% against a 3.8% goal. "
       "Each plant has a process historian, and the MES at all four plants is administered by Chris Okafor's "
       "Manufacturing Systems team. Riley Morgan said the program has board-approved multi-year funding with "
       "a fiscal year 2027 allocation for AI quality inspection. Dana Kim said changes to plant-floor systems "
       "go through monthly plant change windows and that Plant Operations sets production schedules. Taylor "
       "Brooks asked for a pilot on one production line.",
       commitments=[
           _c("Contoso", "Jordan Lee", "Provide a platform demonstration using sample inspection images.",
              "2026-07-22", "Completed", "2026-07-22"),
           _c("Customer", "Taylor Brooks", "Share the program requirements document.", "2026-08-01",
              "Completed", "2026-08-01")],
       questions=["Which production line will host the pilot?"],
       documents=["meeting-01-discovery"]),
    _a("2026-07-22", "Demo", "AI Factory Platform demonstration", ["taylor", "chris", "ravi"],
       [AVERY, JORDAN, CASEY],
       "Demonstrated vision inspection model training, the historian connector and edge deployment. Taylor "
       "Brooks selected Grand Rapids Line 2 for a four-week pilot. Ravi Shah asked about model retraining "
       "frequency and labeling effort.",
       commitments=[_c("Contoso", "Casey Nguyen", "Send pilot plan and success-criteria draft.", "2026-08-01",
                       "Completed", "2026-07-30")],
       questions=["Who owns model retraining after go-live: Northstar data engineering or Contoso?"]),
    _a("2026-08-01", "Email", "Northstar requirements document v1.2", ["taylor"], [AVERY, JORDAN],
       "Taylor Brooks shared the Smart Factory 2028 AI Quality Platform requirements document, version 1.2, "
       "covering functional, technical, security, operational, implementation and commercial requirements.",
       documents=["customer-requirements"]),
    _a("2026-08-05", "Technical Evaluation", "Pilot kickoff: Grand Rapids Line 2",
       ["taylor", "chris", "ravi", "dana"], [JORDAN, CASEY],
       "Agreed pilot success criteria: defect detection recall of at least 95%, a false reject rate of 2.5% or "
       "lower, and edge inference latency under 250 ms at p95. The MES connector runs read-only against the "
       "MES staging environment during the pilot. The pilot runs four weeks."),
    _a("2026-08-26", "Technical Evaluation", "Pilot checkpoint, week 3", ["ravi", "dana"], [CASEY],
       "Interim results: recall 95.4%, false reject rate 2.1%, p95 latency 150 ms. Historian ingestion is "
       "stable. A labeling backlog for a new part family was cleared by the Northstar quality team."),
    _a("2026-09-10", "Meeting", "Technical and architecture review of pilot results",
       ["taylor", "chris", "ravi"], [AVERY, JORDAN, CASEY],
       "Final pilot results met all success criteria: recall 96.1%, false reject rate 1.8%, p95 latency "
       "140 ms. The read-only MES connector test in staging returned work orders and lot genealogy correctly. "
       "The architecture review covered edge nodes, the plant data gateway, the cloud platform and connectors. "
       "Taylor Brooks said the platform meets the program's technical requirements. Follow-ups: single sign-on "
       "group-to-role mapping, historian connector throughput guidance for Toledo's higher tag volume, and GPU "
       "capacity region confirmation.",
       commitments=[
           _c("Contoso", "Jordan Lee", "Document single sign-on group-to-role mapping.", "2026-09-24",
              "Completed", "2026-11-10"),
           _c("Contoso", "Jordan Lee", "Provide historian connector throughput guidance for Toledo tag volumes.",
              "2026-09-24", "Completed", "2026-11-10"),
           _c("Contoso", "Casey Nguyen", "Confirm GPU capacity region.", "2026-10-15", "Completed",
              "2026-11-04")],
       questions=["Approach for writing inspection results back to the production MES."],
       documents=["meeting-02-technical-review"]),
    _a("2026-09-15", "Email", "Technical evaluation complete", ["taylor"], [AVERY, JORDAN],
       "Taylor Brooks confirmed that the technical evaluation is complete and that the technology team "
       "supports moving to a proposal. Taylor listed the three open technical follow-ups from the September 10 "
       "review."),
    _a("2026-09-17", "Security Review", "Security review kickoff", ["priya"], [AVERY, JORDAN],
       "Priya Natarajan issued Northstar's vendor security questionnaire and described the review process: "
       "questionnaire, architecture session, then review of penetration-test evidence.",
       commitments=[_c("Contoso", "Jordan Lee", "Return the completed security questionnaire.", "2026-10-01",
                       "Completed", "2026-09-30")]),
    _a("2026-09-30", "Email", "Security questionnaire returned", ["priya"], [JORDAN],
       "Jordan Lee returned the completed security questionnaire with the SOC 2 Type II report under NDA."),
    _a("2026-10-01", "Meeting", "Proposal scope confirmation", ["riley", "taylor"], [AVERY, JORDAN],
       "Confirmed proposal scope: vision quality inspection at all four plants, historian, MES and ERP "
       "connectors, edge nodes, implementation services and a three-year term. Riley Morgan asked Contoso to "
       "walk the Plant Operations team through the proposal and deployment after the proposal is delivered.",
       commitments=[
           _c("Contoso", "Avery Patel", "Deliver the proposal.", "2026-10-09", "Completed", "2026-10-09"),
           _c("Contoso", "Avery Patel", "Schedule a session with Plant Operations.", "2026-10-16", "Completed",
              "2026-10-14")]),
    _a("2026-10-09", "Email", "Proposal delivered: AI Factory Modernization", ["riley", "taylor", "jamie"],
       [AVERY],
       "Avery Patel delivered proposal version 1.0 for AI Factory Modernization: three-year term, total "
       "$2,400,000, pricing valid through December 31, 2026.",
       documents=["proposal"]),
    _a("2026-10-14", "Meeting", "Operations review, Toledo plant", ["morgan", "sam", "dana", "chris"],
       [AVERY, JORDAN, ELLIOT],
       "Walked Plant Operations through the proposal and implementation timeline. Morgan Chen asked who owns "
       "integration with the existing MES, what happens if deployment interrupts production, and how "
       "inspection stations would switch over. Morgan said Toledo Lines 3 and 4 and the Greenville high-volume "
       "lines run 24x7 and that production downtime during changeover is not acceptable. Morgan asked for a way "
       "to return to the current inspection process if the new system does not perform, a plant-by-plant "
       "rollout sequence, and acceptance criteria agreed before each plant goes live. Chris Okafor said "
       "Manufacturing Systems has limited capacity for MES changes in the first quarter. Elliot Grant said a "
       "detailed deployment plan is normally built during mobilization. Avery Patel committed to share a "
       "deployment approach before the proposal review.",
       commitments=[
           _c("Contoso", "Avery Patel",
              "Share a deployment approach covering phased rollout, MES integration responsibilities and rollback.",
              "2026-10-28", "Open"),
           _c("Customer", "Sam Whitaker", "Share Toledo Line 3 and Line 4 maintenance window calendar.",
              "2026-10-21", "Completed", "2026-10-20"),
           _c("Customer", "Chris Okafor", "Share the first-quarter MES change calendar.", "2026-10-21",
              "Completed", "2026-10-21")],
       questions=[
           "Who owns MES integration build, testing and cutover?",
           "How will production continue during inspection-station changeover on 24x7 lines?",
           "What is the rollback path to the current inspection process?",
           "What acceptance criteria apply before each plant goes live?"],
       documents=["meeting-03-operations-review"]),
    _a("2026-10-21", "Security Review", "Security architecture session", ["priya"], [JORDAN],
       "Reviewed network isolation between plant networks and the cloud platform, encryption at rest and in "
       "transit, United States data residency and audit logging. Priya Natarajan requested the latest "
       "penetration-test summary and written confirmation of data-retention configuration options. Priya "
       "expects to complete the review in early December.",
       commitments=[
           _c("Contoso", "Jordan Lee", "Provide the penetration-test summary under NDA.", "2026-11-20", "Open"),
           _c("Contoso", "Jordan Lee", "Confirm data-retention configuration options in writing.", "2026-11-20",
              "Open")]),
    _a("2026-10-27", "Email", "Follow-up to the operations review", ["morgan"], [AVERY],
       "Avery Patel thanked Morgan Chen for hosting the operations review and said the delivery team is "
       "preparing the deployment approach, with a target of sharing it before the proposal review."),
    _a("2026-11-04", "Proposal Review", "Proposal review with Northstar",
       ["riley", "taylor", "morgan", "jamie", "priya"], [AVERY, JORDAN, GABRIEL],
       "Walked through proposal version 1.0. Riley Morgan said the business case aligns with Smart Factory 2028 "
       "targets and that the steering committee reviews the program in early December. Jamie Alvarez requested "
       "a pricing breakdown by component and by contract year, and payment schedule options, for the internal "
       "approval package used for purchases over $1 million. Taylor Brooks said the remaining technical "
       "follow-ups are nearly closed. Priya Natarajan said the security review is in progress with two items "
       "outstanding. Morgan Chen said the deployment approach discussed on October 14 had not been received, "
       "that the proposal's implementation section does not describe how lines keep running during changeover, "
       "who owns MES integration work, or how to roll back, and repeated that production downtime during "
       "changeover is not acceptable. Riley Morgan said the steering committee expects each function, "
       "including Plant Operations, to be comfortable with the rollout plan.",
       commitments=[
           _c("Contoso", "Avery Patel",
              "Send a pricing breakdown by component and contract year with payment options.", "2026-11-11",
              "Completed", "2026-11-12"),
           _c("Contoso", "Avery Patel",
              "Send the deployment approach: plant-by-plant rollout, MES integration responsibilities, rollback "
              "and acceptance criteria.", "2026-11-14", "Open"),
           _c("Customer", "Jamie Alvarez", "Send vendor onboarding forms.", "2026-11-07", "Completed",
              "2026-11-05")],
       questions=[
           "Plant-by-plant acceptance criteria before go-live.",
           "MES integration ownership between Northstar Manufacturing Systems and Contoso."],
       documents=["meeting-04-proposal-review"]),
    _a("2026-11-06", "Call", "Procurement process call", ["jamie"], [AVERY],
       "Jamie Alvarez outlined the approval path for purchases over $1 million: procurement package, CFO "
       "approval and steering committee review. Discussed annual-in-advance and quarterly payment options and "
       "the timing of Northstar legal's MSA redlines, expected in late November. Jamie confirmed that vendor "
       "onboarding is under way.",
       commitments=[_c("Customer", "Jamie Alvarez", "Send MSA redlines from Northstar legal.", "2026-11-25",
                       "Open")]),
    _a("2026-11-09", "Email", "Deployment approach status request", ["morgan", "sam"], [AVERY],
       "Morgan Chen asked for the status of the deployment approach. Plant managers are setting first-quarter "
       "maintenance calendars and need the expected changeover windows for Toledo and Greenville by "
       "November 21.",
       questions=["Expected changeover windows for Toledo and Greenville."]),
    _a("2026-11-10", "Email", "Technical follow-ups closed", ["taylor", "chris"], [JORDAN],
       "Jordan Lee sent the single sign-on group-to-role mapping and the historian connector throughput "
       "guidance. Taylor Brooks confirmed both items are closed. Model retraining responsibility will be "
       "defined in the statement of work."),
    _a("2026-11-12", "Email", "Pricing breakdown and payment options", ["jamie", "riley"], [AVERY],
       "Avery Patel sent the pricing breakdown by component and contract year with annual-in-advance and "
       "quarterly payment options. The email said the deployment approach is being finalized with the delivery "
       "team and will be shared separately."),
    _a("2026-11-13", "Note", "Internal deal review", [], [AVERY, GABRIEL],
       "Internal forecast review with Gabriel Stone. Forecast category Best Case, close date December 31. Next "
       "customer meeting on November 17 with Riley Morgan, Taylor Brooks and Jamie Alvarez to review the "
       "pricing breakdown and the path to contract."),
    _a("2026-11-17", "Meeting", "Proposal follow-up meeting", ["riley", "taylor", "jamie"], [AVERY, JORDAN],
       "Scheduled agenda: pricing breakdown and payment options; path to contract and steering committee "
       "timing.", status="Scheduled"),
]
