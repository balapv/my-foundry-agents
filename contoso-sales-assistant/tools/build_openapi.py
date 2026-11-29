"""Build tools/openapi.json, the Sales Operations API contract given to Foundry.

Schemas are composed from reusable Python fragments and written fully inlined (no $ref),
so the document is self-contained for the Foundry OpenAPI tool. Descriptions state what
each field records; they do not interpret records or suggest actions.

Run from the contoso-sales-assistant/ directory:

    python tools/build_openapi.py          # write tools/openapi.json
    python tools/build_openapi.py --check  # verify tools/openapi.json is current
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

OUTPUT = Path(__file__).resolve().parent / "openapi.json"
PLACEHOLDER_SERVER = "https://YOUR-TOOLS-API-HOST"

INDUSTRIES = ["Advanced Manufacturing", "Consumer Goods", "Education", "Energy and Utilities", "Financial Services",
              "Food Manufacturing", "Healthcare", "Hospitality and Travel", "Insurance", "Life Sciences",
              "Logistics and Distribution", "Media and Publishing", "Professional Services", "Retail",
              "Technology and Software", "Telecommunications"]
SEGMENTS = ["Enterprise", "Corporate"]
SALES_REGIONS = ["North America - East", "North America - Central", "North America - West"]
RELATIONSHIP_TYPES = ["Customer", "Prospect"]
STAGES = ["Prospecting", "Qualification", "Discovery", "Solution Design", "Proposal", "Negotiation", "Closed Won",
          "Closed Lost"]
OPPORTUNITY_TYPES = ["New Business", "Expansion"]
FORECAST_CATEGORIES = ["Pipeline", "Best Case", "Commit", "Closed", "Omitted"]
LEAD_SOURCES = ["Existing customer", "Inbound", "Marketing event", "Outbound", "Partner referral"]
TECHNICAL_EVALUATION_STATUSES = ["Not Started", "In Progress", "Completed"]
SECURITY_REVIEW_STATUSES = ["Not Started", "In Review", "On Hold", "Approved", "Not Required"]
PROPOSAL_STATUSES = ["Not Started", "In Preparation", "Under Customer Review", "Revision Requested", "Accepted",
                     "Declined"]
CLOSE_REASONS = ["Selected Contoso", "Selected another vendor", "Budget not approved", "No decision",
                 "Project cancelled"]
BUYING_ROLES = ["Executive Sponsor", "Economic Buyer", "Technical Evaluator", "Business User", "Influencer",
                "Procurement", "Security Reviewer"]
RELATIONSHIP_STATUSES = ["New", "Developing", "Established", "Strong"]
CONTACT_STATUSES = ["Active", "Inactive"]
ACTIVITY_TYPES = ["Call", "Demo", "Email", "Meeting", "Note", "Proposal Review", "Security Review",
                  "Technical Evaluation", "Workshop"]
ACTIVITY_STATUSES = ["Completed", "Scheduled"]
COMMITMENT_OWNERS = ["Contoso", "Customer"]
COMMITMENT_STATUSES = ["Open", "Completed"]
PRODUCT_CATEGORIES = ["Application", "Data Platform", "Hardware", "Infrastructure", "Integration", "Platform",
                      "Security", "Services", "Support"]
PRICING_MODELS = ["Annual subscription", "Fixed fee", "One-time"]
ERROR_CODES = ["ACCOUNT_NOT_FOUND", "OPPORTUNITY_NOT_FOUND", "CONTACT_NOT_FOUND", "SELLER_NOT_FOUND",
               "INVALID_REQUEST", "SERVICE_UNAVAILABLE"]

# ---------------------------------------------------------------------------
# Schema fragments
# ---------------------------------------------------------------------------


def string(description: str, **extra) -> dict:
    return {"type": "string", "description": description, **extra}


def nullable(schema: dict) -> dict:
    return {**schema, "nullable": True}


def date(description: str) -> dict:
    return string(description, format="date")


def timestamp(description: str) -> dict:
    return string(description, format="date-time")


def money(description: str) -> dict:
    return {"type": "number", "description": description + " US dollars."}


def integer(description: str) -> dict:
    return {"type": "integer", "description": description}


def boolean(description: str) -> dict:
    return {"type": "boolean", "description": description}


def enum(description: str, values: list[str]) -> dict:
    return string(description, enum=values)


def array(description: str, items: dict) -> dict:
    return {"type": "array", "description": description, "items": items}


def obj(description: str, properties: dict, *, required: bool = True) -> dict:
    schema = {"type": "object", "description": description, "properties": properties, "additionalProperties": False}
    if required:
        schema["required"] = list(properties)
    return schema


def identifier(description: str, pattern: str) -> dict:
    return string(description, pattern=pattern)


ACCOUNT_ID = identifier("Account ID, for example ACC-10012.", "^ACC-\\d{5}$")
OPPORTUNITY_ID = identifier("Opportunity ID, for example OPP-24017.", "^OPP-\\d{5}$")
CONTACT_ID = identifier("Customer contact ID, for example CON-30044.", "^CON-\\d{5}$")
SELLER_ID = identifier("Contoso seller ID, for example SELLER-1007.", "^SELLER-\\d{4}$")
CONFIGURATION_ID = identifier("Product configuration ID, for example CFG-24017.", "^CFG-\\d{5}$")
PRODUCT_ID = identifier("Product ID, for example PRD-1001 or SVC-2001.", "^(PRD|SVC)-\\d{4}$")
RECORDS_AS_OF = timestamp("UTC time of the CRM data snapshot this response was read from.")
CURRENCY = enum("ISO 4217 currency code.", ["USD"])

ERROR = obj(
    "Present only when the request failed.",
    {
        "code": enum("Error code.", ERROR_CODES),
        "message": string("Explanation of the failure."),
        "httpStatus": integer("Conventional HTTP status for the failure (400, 404 or 503)."),
        "retryable": boolean("True only for SERVICE_UNAVAILABLE, a temporary condition."),
    },
)

SELLER_SUMMARY = obj(
    "Contoso seller.",
    {
        "sellerId": SELLER_ID,
        "fullName": string("Seller name."),
        "title": string("Seller job title."),
        "email": string("Seller work email."),
    },
)

ACCOUNT = obj(
    "Account record.",
    {
        "accountId": ACCOUNT_ID,
        "name": string("Account name."),
        "industry": enum("Industry.", INDUSTRIES),
        "subIndustry": string("Sub-industry description."),
        "segment": enum("Sales segment.", SEGMENTS),
        "headquarters": obj(
            "Headquarters location.",
            {"city": string("City."), "region": string("State or province."), "country": string("Country.")},
        ),
        "salesRegion": enum("Contoso sales region that covers the account.", SALES_REGIONS),
        "employeeCount": integer("Approximate number of employees."),
        "annualRevenueUsd": money("Approximate annual revenue."),
        "accountOwnerSellerId": SELLER_ID,
        "relationshipType": enum("Customer: has purchased from Contoso. Prospect: has not.", RELATIONSHIP_TYPES),
        "customerSince": nullable(date("Date of the first Contoso purchase; null for prospects.")),
        "website": string("Company website (synthetic)."),
        "description": string("Company description."),
        "operatingFootprint": array("Recorded sites and operating patterns.", string("Site or operation.")),
        "strategicInitiatives": array("Customer initiatives recorded by the account team.", string("Initiative.")),
        "technologyEnvironment": array("Recorded systems and platforms in the customer environment.",
                                       string("System or platform.")),
        "accountOwner": nullable({**SELLER_SUMMARY, "description": "Account owner."}),
    },
)

OPPORTUNITY_LISTING = obj(
    "Opportunity on the account.",
    {
        "opportunityId": OPPORTUNITY_ID,
        "name": string("Opportunity name."),
        "stage": enum("Current sales stage.", STAGES),
        "isClosed": boolean("True when the stage is Closed Won or Closed Lost."),
        "amount": money("Opportunity amount."),
        "currency": CURRENCY,
        "closeDate": date("Target close date for open opportunities; actual close date for closed ones."),
        "ownerSellerId": SELLER_ID,
    },
)

OPPORTUNITY = obj(
    "Opportunity record.",
    {
        "opportunityId": OPPORTUNITY_ID,
        "accountId": ACCOUNT_ID,
        "name": string("Opportunity name."),
        "ownerSellerId": SELLER_ID,
        "type": enum("Opportunity type.", OPPORTUNITY_TYPES),
        "stage": enum("Current sales stage.", STAGES),
        "amount": money("Opportunity amount, the total of the product configuration where one exists."),
        "currency": CURRENCY,
        "probability": integer("Stage-based win probability percentage recorded in the CRM (0-100)."),
        "forecastCategory": enum("Forecast category entered by the seller.", FORECAST_CATEGORIES),
        "createdDate": date("Date the opportunity was created."),
        "closeDate": date("Target close date for open opportunities; actual close date for closed ones."),
        "lastActivityDate": date("Date of the most recent completed activity logged against the opportunity."),
        "leadSource": enum("How the opportunity originated.", LEAD_SOURCES),
        "summary": string("Opportunity description entered by the seller."),
        "nextStep": nullable(string("Next step entered by the seller; null for closed opportunities.")),
        "nextStepDate": nullable(date("Date of the next step; null for closed opportunities.")),
        "solutionAreas": array("Solution areas in scope.", string("Solution area.")),
        "configurationId": nullable({**CONFIGURATION_ID, "description": "Product configuration ID; null if none."}),
        "technicalEvaluationStatus": enum("Status of the customer's technical evaluation.",
                                          TECHNICAL_EVALUATION_STATUSES),
        "securityReviewStatus": enum("Status of the customer's security review.", SECURITY_REVIEW_STATUSES),
        "proposalStatus": enum("Status of the Contoso proposal.", PROPOSAL_STATUSES),
        "proposalDeliveredDate": nullable(date("Date the current proposal was delivered; null if not delivered.")),
        "competitors": array("Alternatives the customer is recorded as considering, including the status quo.",
                             string("Alternative.")),
        "stageHistory": array(
            "Stages the opportunity has been in, oldest first.",
            obj("Stage period.", {
                "stage": enum("Stage.", STAGES),
                "enteredDate": date("Date the opportunity entered the stage."),
                "exitedDate": nullable(date("Date the opportunity left the stage; null for the current stage.")),
            }),
        ),
        "closedDate": nullable(date("Date the opportunity was closed; null while open.")),
        "closeReason": nullable(enum("Recorded close reason; null while open.", CLOSE_REASONS)),
        "account": obj("Account summary.", {
            "accountId": ACCOUNT_ID, "name": string("Account name."), "industry": enum("Industry.", INDUSTRIES)}),
        "owner": nullable({**SELLER_SUMMARY, "description": "Opportunity owner."}),
        "products": array(
            "Products in the opportunity's product configuration, in line-item order. Empty if no configuration.",
            obj("Product.", {"productId": PRODUCT_ID, "name": string("Product name.")}),
        ),
    },
)

CONTACT_PROPERTIES = {
    "contactId": CONTACT_ID,
    "fullName": string("Contact name."),
    "title": string("Job title."),
    "department": string("Department."),
    "email": string("Work email (synthetic)."),
    "phone": string("Work phone (synthetic)."),
    "location": string("Work location."),
    "reportsToContactId": nullable({**CONTACT_ID, "description": "Contact ID of the manager; null if not recorded."}),
    "status": enum("Whether the contact is current at the account.", CONTACT_STATUSES),
}
ENGAGEMENT_PROPERTIES = {
    "firstEngagementDate": nullable(date(
        "Date of the first completed activity on this opportunity with the contact as a participant; null if none.")),
    "lastEngagementDate": nullable(date(
        "Date of the most recent completed activity on this opportunity with the contact as a participant; "
        "null if none.")),
}

MAPPED_STAKEHOLDER = obj(
    "Contact recorded in the opportunity's stakeholder map.",
    {
        **CONTACT_PROPERTIES,
        "buyingRole": enum("Buying role recorded by the seller.", BUYING_ROLES),
        "isDecisionMaker": boolean("Decision-maker flag recorded by the seller."),
        "relationshipStatus": enum("Relationship status recorded by the seller.", RELATIONSHIP_STATUSES),
        "addedDate": date("Date the contact was added to the stakeholder map."),
        "notes": nullable(string("Seller notes on the map entry; null if none.")),
        **ENGAGEMENT_PROPERTIES,
    },
)

OTHER_PARTICIPANT = obj(
    "Customer contact who participated in a completed activity on this opportunity and has no stakeholder map entry.",
    {**CONTACT_PROPERTIES, **ENGAGEMENT_PROPERTIES},
)

ACTIVITY = obj(
    "Logged sales activity.",
    {
        "activityId": identifier("Activity ID, for example ACT-50001.", "^ACT-\\d{5}$"),
        "opportunityId": OPPORTUNITY_ID,
        "accountId": ACCOUNT_ID,
        "activityDate": date("Date of the activity."),
        "activityType": enum("Activity type.", ACTIVITY_TYPES),
        "subject": string("Subject."),
        "status": enum("Completed: took place. Scheduled: planned for a future date.", ACTIVITY_STATUSES),
        "loggedBy": nullable({**SELLER_SUMMARY, "description": "Seller who logged the activity."}),
        "customerParticipants": array(
            "Customer contacts who took part (or are invited, for scheduled activities).",
            obj("Customer participant.", {"contactId": CONTACT_ID, "fullName": string("Contact name."),
                                          "title": string("Job title.")}),
        ),
        "contosoParticipants": array(
            "Contoso employees who took part.",
            obj("Contoso participant.", {"name": string("Name."), "role": string("Role.")}),
        ),
        "summary": string("Activity summary as logged."),
        "commitments": array(
            "Commitments recorded during the activity, with their current status.",
            obj("Commitment.", {
                "owner": enum("Party responsible.", COMMITMENT_OWNERS),
                "assignee": string("Person responsible."),
                "description": string("What was committed."),
                "dueDate": date("Due date."),
                "status": enum("Current status.", COMMITMENT_STATUSES),
                "completedDate": nullable(date("Completion date; null while open.")),
            }),
        ),
        "openQuestions": array("Questions raised during the activity, as logged.", string("Question.")),
        "relatedDocumentIds": array("IDs of documents attached to the activity.", string("Document ID.")),
    },
)

CONFIGURATION = obj(
    "Configured products and pricing for the opportunity.",
    {
        "configurationId": CONFIGURATION_ID,
        "opportunityId": OPPORTUNITY_ID,
        "configurationVersion": string("Configuration version label."),
        "lastUpdatedDate": date("Date the configuration was last updated."),
        "termMonths": integer("Contract term in months."),
        "currency": CURRENCY,
        "scopeSummary": string("Scope description."),
        "lineItems": array(
            "Line items in line-number order.",
            obj("Line item.", {
                "lineNumber": integer("Line number."),
                "productId": PRODUCT_ID,
                "quantity": integer("Quantity in the product's unit of measure."),
                "unitPrice": money("Configured price per unit; per year for annual subscriptions."),
                "termYears": nullable(integer("Years billed for annual subscriptions; null for one-time items.")),
                "lineTotal": money("Line total for the full term."),
                "notes": nullable(string("Line notes; null if none.")),
                "productName": string("Product name."),
                "category": enum("Product category.", PRODUCT_CATEGORIES),
                "pricingModel": enum("Pricing model.", PRICING_MODELS),
                "unitOfMeasure": string("Unit of measure."),
                "listPriceUsd": nullable(money("Catalog list price per unit; null when priced per engagement.")),
            }),
        ),
        "totalAmount": money("Total of all line items."),
    },
)

EVIDENCE_DOCUMENT = obj(
    "Document filed against the opportunity.",
    {
        "documentId": string("Document ID, unique within the opportunity, for example proposal."),
        "title": string("Document title."),
        "documentType": string("Document type, for example Meeting notes, Customer requirements or Proposal."),
        "documentDate": date("Date of the meeting or document."),
        "author": string("Author or recorder, with title and organization."),
        "version": nullable(string("Document version label; null if the document is not versioned.")),
        "contentFormat": enum("Format of content.", ["markdown"]),
        "content": string("Full document text as filed, in Markdown."),
        "sourceSha256": string("SHA-256 of the filed document, for audit."),
    },
)

# ---------------------------------------------------------------------------
# Operations
# ---------------------------------------------------------------------------

ERROR_NOTE = (
    "Failures are returned with HTTP 200 and an error object instead of data (no other fields). Possible error "
    "codes: {codes}. Only SERVICE_UNAVAILABLE is retryable."
)
ID_NOTE = "IDs are case-insensitive; surrounding spaces are ignored."


def parameter(name: str, location: str, description: str, schema: dict, required: bool = False) -> dict:
    return {"name": name, "in": location, "required": required, "description": description, "schema": schema}


def id_parameter(name: str, location: str, description: str, prefix: str, digits: int, required: bool) -> dict:
    letters = "".join(f"[{c.upper()}{c.lower()}]" for c in prefix)
    return parameter(name, location, description, {"type": "string", "pattern": f"^\\s*{letters}-\\d{{{digits}}}\\s*$"},
                     required)


def response(description: str, properties: dict) -> dict:
    schema = {
        "type": "object",
        "description": "On success, the data fields. On failure, only error.",
        "properties": {**properties, "error": ERROR},
        "additionalProperties": False,
    }
    return {"200": {"description": description, "content": {"application/json": {"schema": schema}}}}


def operation(operation_id: str, summary: str, description: str, parameters: list[dict], codes: list[str], ok: str,
              data: dict) -> dict:
    codes = codes + ["INVALID_REQUEST", "SERVICE_UNAVAILABLE"]
    return {
        "get": {
            "operationId": operation_id,
            "summary": summary,
            "description": f"{description} {ID_NOTE} {ERROR_NOTE.format(codes=', '.join(codes))}",
            "parameters": parameters,
            "responses": response(ok, data),
        }
    }


OPPORTUNITY_PATH_PARAMETER = id_parameter("opportunityId", "path", "Opportunity ID, for example OPP-24017.", "OPP", 5,
                                          True)


def build_spec() -> dict:
    return {
        "openapi": "3.0.3",
        "info": {
            "title": "Contoso Sales Operations API",
            "version": "1.0.0",
            "description": (
                "Read-only Contoso Cloud Solutions CRM records: accounts, opportunities, stakeholder maps, sales "
                "activities, product configurations and the documents filed against each opportunity. The API "
                "returns what the sales system records. It does not "
                "score, rank, prioritize or interpret records. Dates are ISO 8601 calendar dates (YYYY-MM-DD); "
                "timestamps ending in Z are UTC. Amounts are US dollars. Each response includes recordsAsOf, the "
                "time of the data snapshot. Errors are returned as HTTP 200 with an error object. All data is "
                "synthetic; Contoso Cloud Solutions and its customers are fictitious."
            ),
        },
        "servers": [{"url": PLACEHOLDER_SERVER}],
        "paths": {
            "/accounts": operation(
                "get_account",
                "Get an account",
                "Returns the account profile (industry, headquarters, size, sales region, account owner, recorded "
                "strategic initiatives, operating footprint and technology environment) and every opportunity on "
                "the account, open and closed, oldest first. Look up by accountId, or by accountName (an exact "
                "or partial name, case-insensitive). Provide exactly one. A name that matches more than one "
                "account returns INVALID_REQUEST listing the matching account IDs and names.",
                [
                    id_parameter("accountId", "query", "Account ID, for example ACC-10012.", "ACC", 5, False),
                    parameter("accountName", "query", "Account name or part of it, for example Northstar.",
                              {"type": "string", "minLength": 1}),
                ],
                ["ACCOUNT_NOT_FOUND"],
                "Account profile and opportunities, or an error.",
                {"recordsAsOf": RECORDS_AS_OF, "account": ACCOUNT,
                 "opportunities": array("Opportunities on the account, oldest first.", OPPORTUNITY_LISTING)},
            ),
            "/opportunities/{opportunityId}": operation(
                "get_opportunity",
                "Get an opportunity",
                "Returns the opportunity record: account, owner, stage and stage history, amount, probability, "
                "forecast category, created and close dates, next step, solution areas, products in the "
                "configuration, technical evaluation, security review and proposal statuses, and recorded "
                "alternatives. Use get_product_configuration for line-item pricing.",
                [OPPORTUNITY_PATH_PARAMETER],
                ["OPPORTUNITY_NOT_FOUND"],
                "Opportunity record, or an error.",
                {"recordsAsOf": RECORDS_AS_OF, "opportunity": OPPORTUNITY},
            ),
            "/opportunities/{opportunityId}/stakeholders": operation(
                "get_stakeholders",
                "Get opportunity stakeholders",
                "Returns the opportunity's stakeholder map as recorded by the seller (contact details, buying "
                "role, decision-maker flag, relationship status, date added and notes) with metadata on when the "
                "map was last updated. otherActivityParticipants lists customer contacts who took part in a "
                "completed activity on the opportunity but have no map entry. Engagement dates come from "
                "completed activities on this opportunity. An opportunity without a stakeholder map returns an "
                "empty stakeholders list with null map metadata; that is not an error.",
                [OPPORTUNITY_PATH_PARAMETER],
                ["OPPORTUNITY_NOT_FOUND"],
                "Stakeholder map and other activity participants, or an error.",
                {
                    "recordsAsOf": RECORDS_AS_OF,
                    "opportunityId": OPPORTUNITY_ID,
                    "accountId": ACCOUNT_ID,
                    "stakeholderMap": obj("Stakeholder map.", {
                        "lastUpdatedDate": nullable(date("Date the map was last updated; null if no map.")),
                        "lastUpdatedBySellerId": nullable({**SELLER_ID, "description": "Seller who last updated "
                                                                                       "the map; null if no map."}),
                        "stakeholders": array("Map entries in the order recorded.", MAPPED_STAKEHOLDER),
                    }),
                    "otherActivityParticipants": array("Participants without a map entry, by contact ID.",
                                                       OTHER_PARTICIPANT),
                },
            ),
            "/activities": operation(
                "get_sales_activities",
                "Get sales activities",
                "Returns logged sales activities (meetings, calls, emails, demos, workshops, reviews and notes) "
                "with participants, summary, commitments with their current status, open questions and related "
                "document IDs. Filter by at least one of accountId, opportunityId, contactId (customer "
                "participant) or sellerId (seller who logged it); filters combine with AND. fromDate and toDate "
                "are inclusive. Results are in date order, oldest first. When more activities match than limit, "
                "the most recent ones are returned and truncated is true. Scheduled activities are future "
                "meetings. No matching activities returns an empty list; that is not an error.",
                [
                    id_parameter("accountId", "query", "Account ID, for example ACC-10012.", "ACC", 5, False),
                    id_parameter("opportunityId", "query", "Opportunity ID, for example OPP-24017.", "OPP", 5, False),
                    id_parameter("contactId", "query", "Customer contact ID, for example CON-30044.", "CON", 5, False),
                    id_parameter("sellerId", "query", "Seller ID, for example SELLER-1007.", "SELLER", 4, False),
                    parameter("fromDate", "query", "Earliest activity date, inclusive (YYYY-MM-DD).",
                              {"type": "string", "format": "date"}),
                    parameter("toDate", "query", "Latest activity date, inclusive (YYYY-MM-DD).",
                              {"type": "string", "format": "date"}),
                    parameter("limit", "query", "Maximum number of activities to return (1-200, default 100).",
                              {"type": "integer", "minimum": 1, "maximum": 200, "default": 100}),
                ],
                ["ACCOUNT_NOT_FOUND", "OPPORTUNITY_NOT_FOUND", "CONTACT_NOT_FOUND", "SELLER_NOT_FOUND"],
                "Matching activities, or an error.",
                {
                    "recordsAsOf": RECORDS_AS_OF,
                    "filters": obj("Filters applied, normalized.", {
                        "accountId": nullable(ACCOUNT_ID), "opportunityId": nullable(OPPORTUNITY_ID),
                        "contactId": nullable(CONTACT_ID), "sellerId": nullable(SELLER_ID),
                        "fromDate": nullable(date("fromDate applied.")), "toDate": nullable(date("toDate applied.")),
                        "limit": integer("limit applied."),
                    }),
                    "totalMatching": integer("Number of activities matching the filters."),
                    "returned": integer("Number of activities in this response."),
                    "truncated": boolean("True when totalMatching exceeds returned."),
                    "activities": array("Activities, oldest first.", ACTIVITY),
                },
            ),
            "/opportunities/{opportunityId}/product-configuration": operation(
                "get_product_configuration",
                "Get an opportunity's product configuration",
                "Returns the configured products for the opportunity: line items with quantity, configured unit "
                "price, term, line total, product catalog details and list price, and the configuration total. "
                "An opportunity without a configuration returns configuration null; that is not an error.",
                [OPPORTUNITY_PATH_PARAMETER],
                ["OPPORTUNITY_NOT_FOUND"],
                "Product configuration, or an error.",
                {"recordsAsOf": RECORDS_AS_OF, "opportunityId": OPPORTUNITY_ID,
                 "configuration": nullable(CONFIGURATION)},
            ),
            "/opportunities/{opportunityId}/evidence": operation(
                "get_opportunity_evidence",
                "Get an opportunity's evidence documents",
                "Returns the documents filed against the opportunity (meeting notes, customer requirements and "
                "proposals) with their metadata and full text, oldest first. Documents are returned only for the "
                "opportunity requested. documentId matches relatedDocumentIds on sales activities. An opportunity "
                "with no filed documents returns an empty documents list; that is not an error.",
                [OPPORTUNITY_PATH_PARAMETER],
                ["OPPORTUNITY_NOT_FOUND"],
                "Evidence documents, or an error.",
                {
                    "recordsAsOf": RECORDS_AS_OF,
                    "opportunityId": OPPORTUNITY_ID,
                    "accountId": ACCOUNT_ID,
                    "totalDocuments": integer("Number of documents in this response."),
                    "documents": array("Documents filed against the opportunity, oldest first.", EVIDENCE_DOCUMENT),
                },
            ),
        },
    }


def render() -> bytes:
    return (json.dumps(build_spec(), indent=2, ensure_ascii=False) + "\n").encode("utf-8")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--check", action="store_true", help="verify tools/openapi.json is current; write nothing")
    args = parser.parse_args(argv)
    content = render()
    if args.check:
        if not OUTPUT.exists() or OUTPUT.read_bytes() != content:
            print("tools/openapi.json is out of date; run python tools/build_openapi.py", file=sys.stderr)
            return 1
        print("tools/openapi.json is current.")
        return 0
    OUTPUT.write_bytes(content)
    print(f"wrote tools/openapi.json ({len(content):,} bytes)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
