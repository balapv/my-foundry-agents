"""Contoso Sales Operations API.

Read-only access to Contoso Cloud Solutions CRM records:

* ``get_account``                GET /accounts
* ``get_opportunity``            GET /opportunities/{opportunityId}
* ``get_stakeholders``           GET /opportunities/{opportunityId}/stakeholders
* ``get_sales_activities``       GET /activities
* ``get_product_configuration``  GET /opportunities/{opportunityId}/product-configuration
* ``get_opportunity_evidence``   GET /opportunities/{opportunityId}/evidence

The API answers "what does the sales system record?". It returns stored facts only. It
does not score deals, detect blockers, rank stakeholders or activities, analyze pricing
or recommend actions; those conclusions belong to the agent and the seller.

``get_opportunity_evidence`` returns the documents filed against one opportunity (meeting
notes, customer requirements, proposals) verbatim, with document metadata. Evidence is
keyed by opportunity ID, so a conversation about one opportunity can only read that
opportunity's documents. The documents are read from SALES_EVIDENCE_DIRS (directories
separated by os.pathsep, each holding one sub-directory per opportunity ID).

The hand-authored OpenAPI 3.0 definition (tools/openapi.json, built by
tools/build_openapi.py) is the contract given to Foundry. It is served at /openapi.json
with this host's public URL filled in.

All data is synthetic. Contoso Cloud Solutions and its customers are fictitious.

Run locally from contoso-sales-assistant/:

    uvicorn main:app --app-dir tools --port 8010
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
import re
from datetime import date
from functools import lru_cache
from pathlib import Path

from fastapi import FastAPI, Query, Request
from fastapi.exceptions import RequestValidationError
from fastapi.openapi.docs import get_swagger_ui_html
from fastapi.responses import JSONResponse

TOOLS_DIR = Path(__file__).resolve().parent
DEFAULT_DATA_DIR = TOOLS_DIR.parent / "data"
OPENAPI_SPEC = TOOLS_DIR / "openapi.json"
DEFAULT_EVIDENCE_DIRS = (TOOLS_DIR.parent / "evidence" / "source",
                         TOOLS_DIR.parent / "evaluation" / "evidence" / "source")
EVIDENCE_FIELDS = ("documentId", "title", "documentType", "opportunityId", "accountId", "documentDate", "author")

OPERATIONS = ("get_account", "get_opportunity", "get_stakeholders", "get_sales_activities",
              "get_product_configuration", "get_opportunity_evidence")
RETRYABLE_STATUSES = {429, 500, 502, 503, 504}
DEFAULT_ACTIVITY_LIMIT = 100
MAX_ACTIVITY_LIMIT = 200
CLOSED_STAGES = {"Closed Won", "Closed Lost"}

ID_PATTERNS = {
    "account": re.compile(r"^ACC-\d{5}$"),
    "opportunity": re.compile(r"^OPP-\d{5}$"),
    "contact": re.compile(r"^CON-\d{5}$"),
    "seller": re.compile(r"^SELLER-\d{4}$"),
}
ID_EXAMPLES = {"account": "ACC-10012", "opportunity": "OPP-24017", "contact": "CON-30044", "seller": "SELLER-1007"}

# FastAPI's generated schema is disabled so that /openapi.json serves the curated contract.
app = FastAPI(title="Contoso Sales Operations API", version="1.0.0", openapi_url=None, docs_url=None,
              redoc_url=None)


# ---------------------------------------------------------------------------
# Errors
#
# Foundry's OpenAPI tool treats a non-2xx response as a failed tool call, so the model
# never sees the error body. Operation errors are therefore returned as HTTP 200 with
# {"error": {code, message, httpStatus, retryable}}. httpStatus records the conventional
# status for logs and clients.
# ---------------------------------------------------------------------------


def error_body(status_code: int, code: str, message: str) -> dict:
    return {"error": {"code": code, "message": message, "httpStatus": status_code,
                      "retryable": status_code in RETRYABLE_STATUSES}}


def tool_error(status_code: int, code: str, message: str) -> JSONResponse:
    return JSONResponse(status_code=200, content=error_body(status_code, code, message))


def invalid_request(message: str) -> JSONResponse:
    return tool_error(400, "INVALID_REQUEST", message)


def not_found(kind: str, value: str) -> JSONResponse:
    return tool_error(404, f"{kind.upper()}_NOT_FOUND", f"No {kind} with ID {value} exists in the sales system.")


@app.exception_handler(RequestValidationError)
async def _validation_error(_: Request, exc: RequestValidationError):
    return invalid_request("The request is not valid for this operation.")


def normalize_id(kind: str, raw: str) -> str | None:
    value = raw.strip().upper()
    return value if ID_PATTERNS[kind].match(value) else None


def invalid_id(kind: str, raw: str) -> JSONResponse:
    return invalid_request(f"'{raw}' is not a valid {kind} ID. Expected the format {ID_EXAMPLES[kind]}.")


def parse_date(raw: str | None) -> date | None | str:
    """Return a date, None when absent, or the string 'invalid'."""
    if raw is None or raw == "":
        return None
    try:
        return date.fromisoformat(raw.strip())
    except ValueError:
        return "invalid"


def simulated_outage(operation_id: str) -> JSONResponse | None:
    """Demo/test switch: SALES_API_SIMULATE_OUTAGE=all or a comma list of operationIds."""
    setting = os.environ.get("SALES_API_SIMULATE_OUTAGE", "")
    targets = {item.strip() for item in setting.split(",") if item.strip()}
    if "all" in targets or operation_id in targets:
        return tool_error(503, "SERVICE_UNAVAILABLE",
                          "The sales system is temporarily unavailable. The request can be retried later.")
    return None


# ---------------------------------------------------------------------------
# Data store
# ---------------------------------------------------------------------------


class SalesStore:
    """In-memory, read-only view of the synthetic CRM data files."""

    def __init__(self, data_dir: Path):
        as_of_values = set()
        for attr, (file_name, list_key, id_key) in {
            "sellers": ("sellers.json", "sellers", "sellerId"),
            "products": ("products.json", "products", "productId"),
            "accounts": ("accounts.json", "accounts", "accountId"),
            "contacts": ("contacts.json", "contacts", "contactId"),
            "opportunities": ("opportunities.json", "opportunities", "opportunityId"),
            "configurations": ("configurations.json", "configurations", "configurationId"),
            "stakeholder_maps": ("stakeholders.json", "stakeholderMaps", "opportunityId"),
            "activities": ("activities.json", "activities", "activityId"),
        }.items():
            payload = json.loads((data_dir / file_name).read_text(encoding="utf-8"))
            as_of_values.add(payload["recordsAsOf"])
            setattr(self, attr, {r[id_key]: r for r in payload[list_key]})
        if len(as_of_values) != 1:
            raise RuntimeError(f"data files disagree on recordsAsOf: {sorted(as_of_values)}")
        self.records_as_of = as_of_values.pop()
        self.activity_list = sorted(self.activities.values(), key=lambda a: (a["activityDate"], a["activityId"]))


@lru_cache(maxsize=1)
def get_store() -> SalesStore:
    return SalesStore(Path(os.environ.get("SALES_DATA_DIR") or DEFAULT_DATA_DIR))


def parse_evidence_document(path: Path) -> dict:
    """Parse one evidence Markdown file: front matter metadata plus the verbatim body."""
    raw = path.read_bytes().replace(b"\r\n", b"\n")
    text = raw.decode("utf-8")
    if not text.startswith("---\n"):
        raise RuntimeError(f"{path.name}: evidence documents start with front matter")
    header, separator, body = text[4:].partition("\n---\n")
    if not separator:
        raise RuntimeError(f"{path.name}: front matter is not closed")
    metadata: dict[str, str] = {}
    for line in header.splitlines():
        key, _, value = line.partition(":")
        metadata[key.strip()] = value.strip().strip('"')
    unknown = set(metadata) - set(EVIDENCE_FIELDS) - {"version"}
    missing = set(EVIDENCE_FIELDS) - set(metadata)
    if unknown or missing:
        raise RuntimeError(f"{path.name}: unexpected front matter fields {sorted(unknown)}, missing {sorted(missing)}")
    return {
        "documentId": metadata["documentId"],
        "title": metadata["title"],
        "documentType": metadata["documentType"],
        "documentDate": metadata["documentDate"],
        "author": metadata["author"],
        "version": metadata.get("version") or None,
        "contentFormat": "markdown",
        "content": body.strip("\n") + "\n",
        "sourceSha256": hashlib.sha256(raw).hexdigest(),
        "_opportunityId": metadata["opportunityId"],
        "_accountId": metadata["accountId"],
    }


@lru_cache(maxsize=4)
def load_evidence_library(roots: tuple[str, ...]) -> dict[str, list[dict]]:
    """Documents by opportunity ID from every <root>/<OPP-ID>/*.md, ordered by date then document ID."""
    library: dict[str, list[dict]] = {}
    for root in roots:
        root_path = Path(root)
        if not root_path.is_dir():
            continue
        for folder in sorted(p for p in root_path.iterdir() if p.is_dir()):
            opp_id = normalize_id("opportunity", folder.name)
            if not opp_id:
                continue
            for path in sorted(folder.glob("*.md")):
                document = parse_evidence_document(path)
                if document["_opportunityId"] != opp_id:
                    raise RuntimeError(f"{folder.name}/{path.name} is filed under the wrong opportunity")
                library.setdefault(opp_id, []).append(document)
    for opp_id, documents in library.items():
        ids = [d["documentId"] for d in documents]
        if len(ids) != len(set(ids)):
            raise RuntimeError(f"{opp_id}: duplicate evidence document IDs")
        documents.sort(key=lambda d: (d["documentDate"], d["documentId"]))
    return library


def evidence_roots() -> tuple[str, ...]:
    setting = os.environ.get("SALES_EVIDENCE_DIRS")
    if setting:
        return tuple(item for item in setting.split(os.pathsep) if item.strip())
    return tuple(str(path) for path in DEFAULT_EVIDENCE_DIRS)


def seller_summary(store: SalesStore, seller_id: str | None) -> dict | None:
    seller = store.sellers.get(seller_id) if seller_id else None
    if not seller:
        return None
    return {"sellerId": seller["sellerId"], "fullName": seller["fullName"], "title": seller["title"],
            "email": seller["email"]}


def contact_summary(store: SalesStore, contact_id: str) -> dict:
    contact = store.contacts[contact_id]
    return {"contactId": contact_id, "fullName": contact["fullName"], "title": contact["title"]}


def contact_detail(store: SalesStore, contact_id: str) -> dict:
    c = store.contacts[contact_id]
    return {"contactId": contact_id, "fullName": c["fullName"], "title": c["title"], "department": c["department"],
            "email": c["email"], "phone": c["phone"], "location": c["location"],
            "reportsToContactId": c["reportsToContactId"], "status": c["status"]}


# ---------------------------------------------------------------------------
# Operations
# ---------------------------------------------------------------------------


@app.get("/accounts")
def get_account(accountId: str | None = Query(default=None), accountName: str | None = Query(default=None)):
    if outage := simulated_outage("get_account"):
        return outage
    store = get_store()
    if accountId and accountName:
        return invalid_request("Provide either accountId or accountName, not both.")
    if accountId:
        account_id = normalize_id("account", accountId)
        if not account_id:
            return invalid_id("account", accountId)
        account = store.accounts.get(account_id)
        if not account:
            return not_found("account", account_id)
    elif accountName and accountName.strip():
        needle = accountName.strip().casefold()
        exact = [a for a in store.accounts.values() if a["name"].casefold() == needle]
        matches = exact or [a for a in store.accounts.values() if needle in a["name"].casefold()]
        if not matches:
            return tool_error(404, "ACCOUNT_NOT_FOUND", f"No account name matches '{accountName.strip()}'.")
        if len(matches) > 1:
            names = "; ".join(f"{a['accountId']} {a['name']}" for a in sorted(matches, key=lambda a: a["accountId"]))
            return invalid_request(f"'{accountName.strip()}' matches more than one account: {names}. "
                                   "Repeat the request with accountId.")
        account = matches[0]
    else:
        return invalid_request("Provide accountId or accountName.")

    opportunities = sorted((o for o in store.opportunities.values() if o["accountId"] == account["accountId"]),
                           key=lambda o: (o["createdDate"], o["opportunityId"]))
    return {
        "recordsAsOf": store.records_as_of,
        "account": {**account, "accountOwner": seller_summary(store, account["accountOwnerSellerId"])},
        "opportunities": [
            {"opportunityId": o["opportunityId"], "name": o["name"], "stage": o["stage"],
             "isClosed": o["stage"] in CLOSED_STAGES, "amount": o["amount"], "currency": o["currency"],
             "closeDate": o["closeDate"], "ownerSellerId": o["ownerSellerId"]}
            for o in opportunities],
    }


@app.get("/opportunities/{opportunityId}")
def get_opportunity(opportunityId: str):
    if outage := simulated_outage("get_opportunity"):
        return outage
    store = get_store()
    opp_id = normalize_id("opportunity", opportunityId)
    if not opp_id:
        return invalid_id("opportunity", opportunityId)
    opp = store.opportunities.get(opp_id)
    if not opp:
        return not_found("opportunity", opp_id)
    account = store.accounts[opp["accountId"]]
    config = store.configurations.get(opp["configurationId"]) if opp["configurationId"] else None
    products = []
    if config:
        for line in config["lineItems"]:
            if line["productId"] not in {p["productId"] for p in products}:
                products.append({"productId": line["productId"], "name": store.products[line["productId"]]["name"]})
    return {
        "recordsAsOf": store.records_as_of,
        "opportunity": {
            **opp,
            "account": {"accountId": account["accountId"], "name": account["name"], "industry": account["industry"]},
            "owner": seller_summary(store, opp["ownerSellerId"]),
            "products": products,
        },
    }


@app.get("/opportunities/{opportunityId}/stakeholders")
def get_stakeholders(opportunityId: str):
    if outage := simulated_outage("get_stakeholders"):
        return outage
    store = get_store()
    opp_id = normalize_id("opportunity", opportunityId)
    if not opp_id:
        return invalid_id("opportunity", opportunityId)
    opp = store.opportunities.get(opp_id)
    if not opp:
        return not_found("opportunity", opp_id)

    engagement: dict[str, list[str]] = {}
    for act in store.activity_list:
        if act["opportunityId"] == opp_id and act["status"] == "Completed":
            for cid in act["customerParticipantIds"]:
                engagement.setdefault(cid, []).append(act["activityDate"])

    def dates(cid: str) -> dict:
        seen = engagement.get(cid, [])
        return {"firstEngagementDate": seen[0] if seen else None, "lastEngagementDate": seen[-1] if seen else None}

    smap = store.stakeholder_maps.get(opp_id)
    mapped = []
    if smap:
        for entry in smap["stakeholders"]:
            mapped.append({**contact_detail(store, entry["contactId"]), "buyingRole": entry["buyingRole"],
                           "isDecisionMaker": entry["isDecisionMaker"],
                           "relationshipStatus": entry["relationshipStatus"], "addedDate": entry["addedDate"],
                           "notes": entry["notes"], **dates(entry["contactId"])})
    mapped_ids = {m["contactId"] for m in mapped}
    others = [{**contact_detail(store, cid), **dates(cid)}
              for cid in sorted(engagement) if cid not in mapped_ids]
    return {
        "recordsAsOf": store.records_as_of,
        "opportunityId": opp_id,
        "accountId": opp["accountId"],
        "stakeholderMap": {
            "lastUpdatedDate": smap["lastUpdatedDate"] if smap else None,
            "lastUpdatedBySellerId": smap["lastUpdatedBySellerId"] if smap else None,
            "stakeholders": mapped,
        },
        "otherActivityParticipants": others,
    }


@app.get("/activities")
def get_sales_activities(
    accountId: str | None = Query(default=None),
    opportunityId: str | None = Query(default=None),
    contactId: str | None = Query(default=None),
    sellerId: str | None = Query(default=None),
    fromDate: str | None = Query(default=None),
    toDate: str | None = Query(default=None),
    limit: int = Query(default=DEFAULT_ACTIVITY_LIMIT),
):
    if outage := simulated_outage("get_sales_activities"):
        return outage
    store = get_store()
    if not any([accountId, opportunityId, contactId, sellerId]):
        return invalid_request("Provide at least one of accountId, opportunityId, contactId or sellerId.")
    if limit < 1 or limit > MAX_ACTIVITY_LIMIT:
        return invalid_request(f"limit must be between 1 and {MAX_ACTIVITY_LIMIT}.")

    filters: dict[str, str | None] = {}
    for kind, raw, collection in (("account", accountId, store.accounts),
                                  ("opportunity", opportunityId, store.opportunities),
                                  ("contact", contactId, store.contacts),
                                  ("seller", sellerId, store.sellers)):
        if not raw:
            filters[f"{kind}Id"] = None
            continue
        value = normalize_id(kind, raw)
        if not value:
            return invalid_id(kind, raw)
        if value not in collection:
            return not_found(kind, value)
        filters[f"{kind}Id"] = value

    start, end = parse_date(fromDate), parse_date(toDate)
    if start == "invalid" or end == "invalid":
        return invalid_request("fromDate and toDate must be dates in YYYY-MM-DD format.")
    if start and end and start > end:
        return invalid_request("fromDate must be on or before toDate.")

    def keep(act: dict) -> bool:
        if filters["accountId"] and act["accountId"] != filters["accountId"]:
            return False
        if filters["opportunityId"] and act["opportunityId"] != filters["opportunityId"]:
            return False
        if filters["contactId"] and filters["contactId"] not in act["customerParticipantIds"]:
            return False
        if filters["sellerId"] and act["loggedBySellerId"] != filters["sellerId"]:
            return False
        day = date.fromisoformat(act["activityDate"])
        return not ((start and day < start) or (end and day > end))

    matching = [a for a in store.activity_list if keep(a)]
    selected = matching[-limit:]
    return {
        "recordsAsOf": store.records_as_of,
        "filters": {**filters, "fromDate": start.isoformat() if start else None,
                    "toDate": end.isoformat() if end else None, "limit": limit},
        "totalMatching": len(matching),
        "returned": len(selected),
        "truncated": len(selected) < len(matching),
        "activities": [
            {"activityId": a["activityId"], "opportunityId": a["opportunityId"], "accountId": a["accountId"],
             "activityDate": a["activityDate"], "activityType": a["activityType"], "subject": a["subject"],
             "status": a["status"], "loggedBy": seller_summary(store, a["loggedBySellerId"]),
             "customerParticipants": [contact_summary(store, cid) for cid in a["customerParticipantIds"]],
             "contosoParticipants": a["contosoParticipants"], "summary": a["summary"],
             "commitments": a["commitments"], "openQuestions": a["openQuestions"],
             "relatedDocumentIds": a["relatedDocumentIds"]}
            for a in selected],
    }


@app.get("/opportunities/{opportunityId}/product-configuration")
def get_product_configuration(opportunityId: str):
    if outage := simulated_outage("get_product_configuration"):
        return outage
    store = get_store()
    opp_id = normalize_id("opportunity", opportunityId)
    if not opp_id:
        return invalid_id("opportunity", opportunityId)
    opp = store.opportunities.get(opp_id)
    if not opp:
        return not_found("opportunity", opp_id)
    config = store.configurations.get(opp["configurationId"]) if opp["configurationId"] else None
    if not config:
        return {"recordsAsOf": store.records_as_of, "opportunityId": opp_id, "configuration": None}
    line_items = []
    for line in config["lineItems"]:
        product = store.products[line["productId"]]
        line_items.append({**line, "productName": product["name"], "category": product["category"],
                           "pricingModel": product["pricingModel"], "unitOfMeasure": product["unitOfMeasure"],
                           "listPriceUsd": product["listPriceUsd"]})
    return {"recordsAsOf": store.records_as_of, "opportunityId": opp_id,
            "configuration": {**config, "lineItems": line_items}}


@app.get("/opportunities/{opportunityId}/evidence")
def get_opportunity_evidence(opportunityId: str):
    if outage := simulated_outage("get_opportunity_evidence"):
        return outage
    store = get_store()
    opp_id = normalize_id("opportunity", opportunityId)
    if not opp_id:
        return invalid_id("opportunity", opportunityId)
    opp = store.opportunities.get(opp_id)
    if not opp:
        return not_found("opportunity", opp_id)
    documents = []
    for document in load_evidence_library(evidence_roots()).get(opp_id, []):
        if document["_accountId"] != opp["accountId"]:
            raise RuntimeError(f"{opp_id}/{document['documentId']} names a different account")
        documents.append({key: value for key, value in document.items() if not key.startswith("_")})
    return {"recordsAsOf": store.records_as_of, "opportunityId": opp_id, "accountId": opp["accountId"],
            "totalDocuments": len(documents), "documents": documents}


# ---------------------------------------------------------------------------
# Service endpoints
# ---------------------------------------------------------------------------


@app.get("/health", include_in_schema=False)
def health():
    store = get_store()
    evidence = load_evidence_library(evidence_roots())
    return {"status": "ok", "recordsAsOf": store.records_as_of, "accounts": len(store.accounts),
            "opportunities": len(store.opportunities), "activities": len(store.activities),
            "evidenceDocuments": sum(len(documents) for documents in evidence.values())}


def load_openapi_spec(server_url: str | None = None) -> dict:
    """Load the Sales Operations API definition, optionally pointing it at ``server_url``."""
    spec = json.loads(OPENAPI_SPEC.read_text(encoding="utf-8"))
    if server_url:
        spec = copy.deepcopy(spec)
        spec["servers"] = [{"url": server_url.rstrip("/")}]
    return spec


@app.get("/openapi.json", include_in_schema=False)
def openapi_spec(request: Request):
    public_url = os.environ.get("TOOLS_API_PUBLIC_URL") or str(request.base_url)
    return load_openapi_spec(public_url)


@app.get("/docs", include_in_schema=False)
def docs():
    return get_swagger_ui_html(openapi_url="/openapi.json", title="Contoso Sales Operations API")
