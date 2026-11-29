"""Synthetic sales data: shape, uniqueness, referential integrity, dates and determinism."""

from __future__ import annotations

import subprocess
import sys
from collections import Counter
from datetime import date, timedelta

import pytest

from conftest import DATA_DIR, DATA_FILES, RECORDS_AS_OF, REFERENCE_DATE, ROOT, forbidden_keys_in

STAGES = ["Prospecting", "Qualification", "Discovery", "Solution Design", "Proposal", "Negotiation", "Closed Won",
          "Closed Lost"]
OPEN_STAGES = STAGES[:6]


def d(value: str) -> date:
    return date.fromisoformat(value)


def test_generation_is_deterministic():
    """A fresh generation is byte-identical to the files on disk."""
    result = subprocess.run([sys.executable, str(DATA_DIR / "generate_data.py"), "--check"], cwd=ROOT,
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "DATA OK" in result.stdout


def test_files_share_one_records_as_of_and_one_list(raw_files):
    assert set(raw_files) == {file for file, _, _ in DATA_FILES.values()}
    for name, body in raw_files.items():
        assert body["recordsAsOf"] == RECORDS_AS_OF, name
        assert len(body) == 2, f"{name} should hold recordsAsOf plus one record list"


def test_universe_size_matches_the_specification(records):
    assert 25 <= len(records["accounts"]) <= 35
    assert 55 <= len(records["opportunities"]) <= 65
    assert 100 <= len(records["contacts"]) <= 150
    assert len(records["activities"]) >= 200
    assert len(records["sellers"]) >= 5
    assert len({a["industry"] for a in records["accounts"]}) >= 8
    assert set(o["stage"] for o in records["opportunities"]) == set(STAGES)
    amounts = sorted(o["amount"] for o in records["opportunities"])
    assert amounts[0] < 300_000 and amounts[-1] >= 2_000_000
    assert len({o["closeDate"][:7] for o in records["opportunities"]}) >= 6
    assert len({o["ownerSellerId"] for o in records["opportunities"]}) == len(records["sellers"])


@pytest.mark.parametrize("name", list(DATA_FILES))
def test_ids_are_unique(records, name):
    _, _, id_key = DATA_FILES[name]
    ids = [r[id_key] for r in records[name]]
    assert [i for i, n in Counter(ids).items() if n > 1] == []


def test_no_conclusion_keys_anywhere(raw_files):
    for name, body in raw_files.items():
        assert forbidden_keys_in(body) == [], name


def test_accounts_reference_sellers(data):
    for account in data["accounts"].values():
        assert account["accountOwnerSellerId"] in data["sellers"], account["accountId"]
        if account["customerSince"]:
            assert d(account["customerSince"]) <= REFERENCE_DATE


def test_contacts_reference_accounts_and_managers(data):
    for contact in data["contacts"].values():
        assert contact["accountId"] in data["accounts"], contact["contactId"]
        manager = contact["reportsToContactId"]
        if manager:
            assert manager in data["contacts"] and manager != contact["contactId"]
            assert data["contacts"][manager]["accountId"] == contact["accountId"]
    for account_id in data["accounts"]:
        assert any(c["accountId"] == account_id for c in data["contacts"].values()), account_id


def test_opportunities_reference_accounts_sellers_and_configurations(data):
    for opp in data["opportunities"].values():
        assert opp["accountId"] in data["accounts"], opp["opportunityId"]
        assert opp["ownerSellerId"] in data["sellers"], opp["opportunityId"]
        assert opp["stage"] in STAGES
        if opp["configurationId"]:
            config = data["configurations"][opp["configurationId"]]
            assert config["opportunityId"] == opp["opportunityId"]
    for config in data["configurations"].values():
        assert data["opportunities"][config["opportunityId"]]["configurationId"] == config["configurationId"]


def test_configuration_arithmetic_and_products(data):
    for config in data["configurations"].values():
        total = 0
        for number, line in enumerate(config["lineItems"], start=1):
            assert line["lineNumber"] == number
            assert line["productId"] in data["products"], config["configurationId"]
            years = line["termYears"] or 1
            assert line["lineTotal"] == line["quantity"] * line["unitPrice"] * years, (config["configurationId"], number)
            total += line["lineTotal"]
        assert config["totalAmount"] == total, config["configurationId"]
        assert data["opportunities"][config["opportunityId"]]["amount"] == total, config["configurationId"]


def test_opportunity_dates_and_stage_history(data):
    for opp in data["opportunities"].values():
        oid = opp["opportunityId"]
        created, close = d(opp["createdDate"]), d(opp["closeDate"])
        assert created <= REFERENCE_DATE and created < close, oid
        history = opp["stageHistory"]
        # A referred opportunity may be created directly in Qualification.
        assert history[0]["stage"] in {"Prospecting", "Qualification"}, oid
        assert history[0]["enteredDate"] == opp["createdDate"], oid
        assert history[-1]["stage"] == opp["stage"] and history[-1]["exitedDate"] is None, oid
        orders = [STAGES.index(h["stage"]) for h in history]
        assert orders == sorted(orders) and len(set(orders)) == len(orders), oid
        for prev, nxt in zip(history, history[1:]):
            assert prev["exitedDate"] == nxt["enteredDate"], oid
            assert d(prev["enteredDate"]) <= d(prev["exitedDate"]), oid
        assert d(history[-1]["enteredDate"]) <= REFERENCE_DATE, oid
        if opp["stage"] in OPEN_STAGES:
            assert opp["closedDate"] is None and opp["closeReason"] is None, oid
            assert close > REFERENCE_DATE, oid
        else:
            assert opp["closedDate"] == history[-1]["enteredDate"] and opp["closeReason"], oid
            assert opp["probability"] == (100 if opp["stage"] == "Closed Won" else 0), oid
        if opp["proposalDeliveredDate"]:
            assert created <= d(opp["proposalDeliveredDate"]) <= REFERENCE_DATE, oid


def test_stakeholder_maps_reference_contacts_of_the_same_account(data):
    assert set(data["stakeholderMaps"]) == set(data["opportunities"])
    for opp_id, smap in data["stakeholderMaps"].items():
        opp = data["opportunities"][opp_id]
        assert smap["lastUpdatedBySellerId"] in data["sellers"]
        assert d(smap["lastUpdatedDate"]) <= REFERENCE_DATE
        contact_ids = [s["contactId"] for s in smap["stakeholders"]]
        assert len(contact_ids) == len(set(contact_ids)), opp_id
        for entry in smap["stakeholders"]:
            contact = data["contacts"][entry["contactId"]]
            assert contact["accountId"] == opp["accountId"], (opp_id, entry["contactId"])
            assert d(entry["addedDate"]) <= d(smap["lastUpdatedDate"]), (opp_id, entry["contactId"])


def test_activities_reference_known_records(data):
    for act in data["activities"].values():
        aid = act["activityId"]
        opp = data["opportunities"][act["opportunityId"]]
        assert act["accountId"] == opp["accountId"], aid
        assert act["loggedBySellerId"] in data["sellers"], aid
        for contact_id in act["customerParticipantIds"]:
            assert data["contacts"][contact_id]["accountId"] == act["accountId"], (aid, contact_id)
        for commitment in act["commitments"]:
            assert commitment["owner"] in {"Contoso", "Customer"}, aid
            assert commitment["status"] in {"Open", "Completed"}, aid
            if commitment["status"] == "Completed":
                assert d(act["activityDate"]) <= d(commitment["completedDate"]) <= REFERENCE_DATE, aid
            else:
                assert commitment["completedDate"] is None, aid


def test_activity_dates_are_consistent(data):
    for act in data["activities"].values():
        aid, when = act["activityId"], d(act["activityDate"])
        opp = data["opportunities"][act["opportunityId"]]
        assert act["status"] in {"Completed", "Scheduled"}, aid
        if act["status"] == "Completed":
            assert when <= REFERENCE_DATE, aid
            assert d(opp["createdDate"]) - timedelta(days=0) <= when, aid
        else:
            assert when > REFERENCE_DATE, aid
        if opp["closedDate"]:
            assert when <= d(opp["closedDate"]), aid
    for opp in data["opportunities"].values():
        completed = [a["activityDate"] for a in data["activities"].values()
                     if a["opportunityId"] == opp["opportunityId"] and a["status"] == "Completed"]
        assert completed, opp["opportunityId"]
        assert opp["lastActivityDate"] == max(completed), opp["opportunityId"]


def test_activity_document_references_exist_in_the_evidence_manifest(data, manifest):
    documents = {doc["documentId"]: doc for doc in manifest["documents"]}
    referenced = set()
    for act in data["activities"].values():
        for doc_id in act["relatedDocumentIds"]:
            assert doc_id in documents, (act["activityId"], doc_id)
            assert documents[doc_id]["opportunityId"] == act["opportunityId"]
            referenced.add(doc_id)
    assert referenced == set(documents)


def test_synthetic_contact_details(data):
    for record in list(data["contacts"].values()) + list(data["sellers"].values()):
        assert record["email"].endswith(".example.com"), record["email"]
    for contact in data["contacts"].values():
        assert "555-01" in contact["phone"], contact["phone"]
