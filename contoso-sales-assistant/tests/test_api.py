"""Contoso Sales Operations API: every operation, errors, outage behavior and the facts-only boundary."""

from __future__ import annotations

import pytest
from fastapi.testclient import TestClient

from conftest import (HERO_ACCOUNT, HERO_OPPORTUNITY, HERO_SELLER, MORGAN, RECORDS_AS_OF, forbidden_keys_in)
from main import app, get_store, load_openapi_spec
from openapi_validation import response_schema, validate

OPERATIONS = {
    "get_account": "/accounts?accountId=ACC-10012",
    "get_opportunity": "/opportunities/OPP-24017",
    "get_stakeholders": "/opportunities/OPP-24017/stakeholders",
    "get_sales_activities": "/activities?opportunityId=OPP-24017",
    "get_product_configuration": "/opportunities/OPP-24017/product-configuration",
    "get_opportunity_evidence": "/opportunities/OPP-24017/evidence",
}
SPEC_PATHS = {
    "get_account": "/accounts",
    "get_opportunity": "/opportunities/{opportunityId}",
    "get_stakeholders": "/opportunities/{opportunityId}/stakeholders",
    "get_sales_activities": "/activities",
    "get_product_configuration": "/opportunities/{opportunityId}/product-configuration",
    "get_opportunity_evidence": "/opportunities/{opportunityId}/evidence",
}
EVAL_EVIDENCE_OPPORTUNITIES = {"OPP-24016", "OPP-24020", "OPP-24050"}
HERO_ONLY_TERMS = ("northstar", "morgan chen", "opp-24017", "acc-10012", "toledo", "greenville")


@pytest.fixture(scope="module")
def client() -> TestClient:
    return TestClient(app)


@pytest.fixture(scope="module")
def spec() -> dict:
    return load_openapi_spec()


def get_ok(client, url: str) -> dict:
    response = client.get(url)
    assert response.status_code == 200, url
    body = response.json()
    assert "error" not in body, (url, body)
    assert body["recordsAsOf"] == RECORDS_AS_OF
    return body


def get_error(client, url: str, code: str) -> dict:
    response = client.get(url)
    body = response.json()
    assert "error" in body, (url, body)
    error = body["error"]
    assert error["code"] == code, (url, error)
    # Errors use HTTP 200 so the agent tool runtime passes the error object to the model; httpStatus is informational.
    assert response.status_code == 200
    expected_status = 503 if code == "SERVICE_UNAVAILABLE" else 404 if code.endswith("_NOT_FOUND") else 400
    assert error["httpStatus"] == expected_status
    assert error["retryable"] is (code == "SERVICE_UNAVAILABLE")
    assert set(body) == {"error"}
    return error


def assert_valid(spec, operation_id: str, body: dict) -> None:
    assert validate(body, response_schema(spec, SPEC_PATHS[operation_id])) == []
    assert forbidden_keys_in(body) == []


# --- hero requests --------------------------------------------------------------------------------

def test_get_account_by_id_and_by_name(client, spec):
    by_id = get_ok(client, "/accounts?accountId=ACC-10012")
    by_name = get_ok(client, "/accounts?accountName=northstar")
    exact = get_ok(client, "/accounts?accountName=%20Northstar%20Manufacturing%20")
    assert by_id == by_name == exact
    assert by_id["account"]["name"] == "Northstar Manufacturing"
    assert by_id["account"]["accountOwner"]["sellerId"] == HERO_SELLER
    opps = {o["opportunityId"]: o for o in by_id["opportunities"]}
    assert opps[HERO_OPPORTUNITY]["stage"] == "Proposal" and opps[HERO_OPPORTUNITY]["isClosed"] is False
    assert any(o["isClosed"] for o in opps.values()), "account history includes a closed opportunity"
    assert_valid(spec, "get_account", by_id)


def test_get_opportunity(client, spec, data):
    body = get_ok(client, "/opportunities/%20opp-24017%20")
    opp = body["opportunity"]
    raw = data["opportunities"][HERO_OPPORTUNITY]
    assert {k: opp[k] for k in raw} == raw
    assert opp["account"] == {"accountId": HERO_ACCOUNT, "name": "Northstar Manufacturing",
                              "industry": "Advanced Manufacturing"}
    assert opp["owner"]["fullName"] == "Avery Patel"
    config = data["configurations"][raw["configurationId"]]
    assert {p["productId"] for p in opp["products"]} == {line["productId"] for line in config["lineItems"]}
    assert_valid(spec, "get_opportunity", body)


def test_get_stakeholders(client, spec, data):
    body = get_ok(client, "/opportunities/OPP-24017/stakeholders")
    assert body["opportunityId"] == HERO_OPPORTUNITY and body["accountId"] == HERO_ACCOUNT
    raw = data["stakeholderMaps"][HERO_OPPORTUNITY]
    entries = {s["contactId"]: s for s in body["stakeholderMap"]["stakeholders"]}
    assert list(entries) == [s["contactId"] for s in raw["stakeholders"]]
    for stored in raw["stakeholders"]:
        returned = entries[stored["contactId"]]
        assert {k: returned[k] for k in stored} == stored
        assert returned["fullName"] == data["contacts"][stored["contactId"]]["fullName"]
    assert entries[MORGAN]["isDecisionMaker"] is False
    assert entries[MORGAN]["firstEngagementDate"] <= entries[MORGAN]["lastEngagementDate"]
    others = body["otherActivityParticipants"]
    assert others and not set(o["contactId"] for o in others) & set(entries)
    assert_valid(spec, "get_stakeholders", body)


def test_get_sales_activities(client, spec, hero_activities):
    body = get_ok(client, "/activities?opportunityId=OPP-24017")
    assert body["totalMatching"] == body["returned"] == len(hero_activities)
    assert body["truncated"] is False
    assert [a["activityId"] for a in body["activities"]] == [a["activityId"] for a in hero_activities]
    first = body["activities"][0]
    assert first["loggedBy"]["sellerId"] == HERO_SELLER
    assert all("summary" in a and "commitments" in a for a in body["activities"])
    assert_valid(spec, "get_sales_activities", body)


def test_get_product_configuration(client, spec, data):
    body = get_ok(client, "/opportunities/OPP-24017/product-configuration")
    config = body["configuration"]
    assert config["totalAmount"] == 2_400_000
    assert sum(line["lineTotal"] for line in config["lineItems"]) == config["totalAmount"]
    for line in config["lineItems"]:
        assert line["productName"] == data["products"][line["productId"]]["name"]
    assert_valid(spec, "get_product_configuration", body)


def test_get_opportunity_evidence_returns_the_hero_documents_verbatim(client, spec, manifest, hero_activities):
    body = get_ok(client, "/opportunities/%20opp-24017%20/evidence")
    assert body["opportunityId"] == HERO_OPPORTUNITY and body["accountId"] == HERO_ACCOUNT
    documents = body["documents"]
    assert body["totalDocuments"] == len(documents) == len(manifest["documents"]) == 6
    by_id = {d["documentId"]: d for d in documents}
    for entry in manifest["documents"]:
        returned = by_id[entry["documentId"]]
        for key in ("title", "documentType", "documentDate", "author", "version", "sourceSha256"):
            assert returned[key] == entry[key], (entry["documentId"], key)
        assert returned["contentFormat"] == "markdown"
        assert not returned["content"].startswith("---"), "front matter is returned as metadata, not content"
    assert [d["documentDate"] for d in documents] == sorted(d["documentDate"] for d in documents)
    linked = {doc for a in hero_activities for doc in a["relatedDocumentIds"]}
    assert linked <= set(by_id), "activity relatedDocumentIds resolve to evidence documents"
    operations = by_id["meeting-03-operations-review"]["content"]
    assert "Morgan Chen" in operations and "rollback" in operations.lower()
    assert_valid(spec, "get_opportunity_evidence", body)


def test_opportunity_evidence_is_isolated_per_opportunity(client, spec):
    store = get_store()
    with_documents = set()
    for opp_id, opp in store.opportunities.items():
        body = get_ok(client, f"/opportunities/{opp_id}/evidence")
        assert_valid(spec, "get_opportunity_evidence", body)
        assert body["opportunityId"] == opp_id and body["accountId"] == opp["accountId"]
        if body["documents"]:
            with_documents.add(opp_id)
        if opp_id != HERO_OPPORTUNITY:
            text = " ".join(d["content"] + d["title"] + d["author"] for d in body["documents"]).lower()
            assert not [term for term in HERO_ONLY_TERMS if term in text], opp_id
    assert with_documents == {HERO_OPPORTUNITY} | EVAL_EVIDENCE_OPPORTUNITIES
    hero_ids = {d["documentId"] for d in get_ok(client, "/opportunities/OPP-24017/evidence")["documents"]}
    sibling = next(o for o in store.opportunities.values()
                   if o["accountId"] == HERO_ACCOUNT and o["opportunityId"] != HERO_OPPORTUNITY)
    assert get_ok(client, f"/opportunities/{sibling['opportunityId']}/evidence")["documents"] == [], \
        "evidence is scoped to the opportunity, not the account"
    assert hero_ids


def test_opportunity_evidence_returns_documents_not_conclusions(client):
    body = get_ok(client, "/opportunities/OPP-24017/evidence")
    assert forbidden_keys_in(body) == []
    assert set(body) == {"recordsAsOf", "opportunityId", "accountId", "totalDocuments", "documents"}
    allowed = {"documentId", "title", "documentType", "documentDate", "author", "version", "contentFormat", "content",
               "sourceSha256"}
    assert all(set(d) == allowed for d in body["documents"])


def test_opportunity_evidence_reads_only_configured_directories(client, monkeypatch, tmp_path):
    monkeypatch.setenv("SALES_EVIDENCE_DIRS", str(tmp_path / "missing"))
    assert get_ok(client, "/opportunities/OPP-24017/evidence")["documents"] == []
    misfiled = tmp_path / "OPP-24023"
    misfiled.mkdir()
    (misfiled / "note.md").write_text("---\ndocumentId: note\ntitle: Note\ndocumentType: Meeting notes\n"
                                      "opportunityId: OPP-24017\naccountId: ACC-10012\ndocumentDate: 2026-11-01\n"
                                      "author: Someone\n---\n\nBody\n", encoding="utf-8")
    monkeypatch.setenv("SALES_EVIDENCE_DIRS", str(tmp_path))
    with pytest.raises(RuntimeError, match="wrong opportunity"):
        client.get("/opportunities/OPP-24023/evidence")


def test_deployment_image_serves_the_same_evidence(client, monkeypatch, tmp_path):
    import importlib.util

    from conftest import ROOT
    spec_ = importlib.util.spec_from_file_location("deploy_tools", ROOT / "scripts" / "deploy_tools.py")
    deploy_tools = importlib.util.module_from_spec(spec_)
    spec_.loader.exec_module(deploy_tools)
    staged = deploy_tools.stage(tmp_path / "image")
    assert (staged / "main.py").exists() and (staged / "data" / "opportunities.json").exists()
    expected = {opp: get_ok(client, f"/opportunities/{opp}/evidence")
                for opp in [HERO_OPPORTUNITY, *sorted(EVAL_EVIDENCE_OPPORTUNITIES)]}
    monkeypatch.setenv("SALES_EVIDENCE_DIRS", str(staged / "evidence"))
    for opp, body in expected.items():
        assert get_ok(client, f"/opportunities/{opp}/evidence") == body
    assert not list(staged.rglob("*.pdf")) and not list(staged.rglob("*manifest*"))


# --- non-hero requests and filters ----------------------------------------------------------------

def test_non_hero_records(client, spec, data):
    other_opp = next(o for o in data["opportunities"].values() if o["accountId"] != HERO_ACCOUNT)
    body = get_ok(client, f"/opportunities/{other_opp['opportunityId']}")
    assert body["opportunity"]["accountId"] == other_opp["accountId"]
    no_config = next(o for o in data["opportunities"].values() if o["configurationId"] is None)
    empty = get_ok(client, f"/opportunities/{no_config['opportunityId']}/product-configuration")
    assert empty["configuration"] is None
    assert_valid(spec, "get_product_configuration", empty)


def test_every_record_validates_against_the_openapi_schemas(client, spec):
    store = get_store()
    for account_id in store.accounts:
        assert_valid(spec, "get_account", get_ok(client, f"/accounts?accountId={account_id}"))
        assert_valid(spec, "get_sales_activities", get_ok(client, f"/activities?accountId={account_id}&limit=200"))
    for opp_id in store.opportunities:
        assert_valid(spec, "get_opportunity", get_ok(client, f"/opportunities/{opp_id}"))
        assert_valid(spec, "get_stakeholders", get_ok(client, f"/opportunities/{opp_id}/stakeholders"))
        assert_valid(spec, "get_product_configuration",
                     get_ok(client, f"/opportunities/{opp_id}/product-configuration"))
    for seller_id in store.sellers:
        assert_valid(spec, "get_sales_activities", get_ok(client, f"/activities?sellerId={seller_id}&limit=200"))


def test_activity_filters(client, hero_activities):
    window = get_ok(client, "/activities?opportunityId=OPP-24017&fromDate=2026-10-01&toDate=2026-11-10")
    expected = [a["activityId"] for a in hero_activities if "2026-10-01" <= a["activityDate"] <= "2026-11-10"]
    assert [a["activityId"] for a in window["activities"]] == expected
    morgan = get_ok(client, f"/activities?contactId={MORGAN.lower()}")
    assert morgan["activities"] and all(
        MORGAN in [p["contactId"] for p in a["customerParticipants"]] for a in morgan["activities"])
    combined = get_ok(client, f"/activities?accountId={HERO_ACCOUNT}&sellerId={HERO_SELLER}")
    assert all(a["accountId"] == HERO_ACCOUNT and a["loggedBy"]["sellerId"] == HERO_SELLER
               for a in combined["activities"])
    truncated = get_ok(client, "/activities?opportunityId=OPP-24017&limit=5")
    assert truncated["truncated"] is True and truncated["returned"] == 5
    assert truncated["totalMatching"] == len(hero_activities)
    assert [a["activityId"] for a in truncated["activities"]] == [a["activityId"] for a in hero_activities[-5:]]
    none = get_ok(client, "/activities?opportunityId=OPP-24017&fromDate=2030-01-01")
    assert none["activities"] == [] and none["totalMatching"] == 0 and none["truncated"] is False


def test_health(client):
    body = client.get("/health").json()
    assert body["status"] == "ok" and body["recordsAsOf"] == RECORDS_AS_OF


# --- errors ---------------------------------------------------------------------------------------

@pytest.mark.parametrize("url, code", [
    ("/accounts?accountId=ACC-99999", "ACCOUNT_NOT_FOUND"),
    ("/accounts?accountName=Nonexistent%20Holdings", "ACCOUNT_NOT_FOUND"),
    ("/accounts", "INVALID_REQUEST"),
    ("/accounts?accountId=ACC-10012&accountName=Northstar", "INVALID_REQUEST"),
    ("/accounts?accountName=a", "INVALID_REQUEST"),
    ("/accounts?accountId=10012", "INVALID_REQUEST"),
    ("/opportunities/OPP-99999", "OPPORTUNITY_NOT_FOUND"),
    ("/opportunities/OPP-1", "INVALID_REQUEST"),
    ("/opportunities/OPP-99999/stakeholders", "OPPORTUNITY_NOT_FOUND"),
    ("/opportunities/ACC-10012/stakeholders", "INVALID_REQUEST"),
    ("/opportunities/OPP-99999/product-configuration", "OPPORTUNITY_NOT_FOUND"),
    ("/opportunities/OPP-99999/evidence", "OPPORTUNITY_NOT_FOUND"),
    ("/opportunities/northstar/evidence", "INVALID_REQUEST"),
    ("/activities", "INVALID_REQUEST"),
    ("/activities?accountId=ACC-99999", "ACCOUNT_NOT_FOUND"),
    ("/activities?opportunityId=OPP-99999", "OPPORTUNITY_NOT_FOUND"),
    ("/activities?contactId=CON-99999", "CONTACT_NOT_FOUND"),
    ("/activities?sellerId=SELLER-9999", "SELLER_NOT_FOUND"),
    ("/activities?contactId=CON-1", "INVALID_REQUEST"),
    ("/activities?accountId=ACC-10012&fromDate=2026-13-01", "INVALID_REQUEST"),
    ("/activities?accountId=ACC-10012&fromDate=2026-11-10&toDate=2026-11-01", "INVALID_REQUEST"),
    ("/activities?accountId=ACC-10012&limit=0", "INVALID_REQUEST"),
    ("/activities?accountId=ACC-10012&limit=201", "INVALID_REQUEST"),
    ("/activities?accountId=ACC-10012&limit=ten", "INVALID_REQUEST"),
])
def test_errors(client, spec, url, code):
    error = get_error(client, url, code)
    assert error["message"]
    path = url.split("?")[0]
    operation = {"/accounts": "get_account", "/activities": "get_sales_activities"}.get(path) or (
        "get_stakeholders" if path.endswith("/stakeholders") else
        "get_product_configuration" if path.endswith("/product-configuration") else
        "get_opportunity_evidence" if path.endswith("/evidence") else "get_opportunity")
    assert validate({"error": error}, response_schema(spec, SPEC_PATHS[operation])) == []


def test_not_found_never_invents_records(client):
    body = client.get("/opportunities/OPP-99999").json()
    assert set(body) == {"error"} and "OPP-99999" in body["error"]["message"]


@pytest.mark.parametrize("setting, failing", [
    ("all", set(OPERATIONS)),
    ("get_stakeholders", {"get_stakeholders"}),
    ("get_opportunity, get_sales_activities", {"get_opportunity", "get_sales_activities"}),
])
def test_simulated_outage(client, monkeypatch, setting, failing):
    monkeypatch.setenv("SALES_API_SIMULATE_OUTAGE", setting)
    for operation_id, url in OPERATIONS.items():
        if operation_id in failing:
            get_error(client, url, "SERVICE_UNAVAILABLE")
        else:
            get_ok(client, url)
    monkeypatch.delenv("SALES_API_SIMULATE_OUTAGE")
    for url in OPERATIONS.values():
        get_ok(client, url)


def test_operations_are_read_only(client):
    for url in OPERATIONS.values():
        path = url.split("?")[0]
        for method in ("post", "put", "patch", "delete"):
            assert getattr(client, method)(path).status_code == 405, (method, path)
