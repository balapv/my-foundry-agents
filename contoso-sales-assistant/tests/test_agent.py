"""Final prompt agent: definition, instructions, evidence path, traces, endpoint helpers and leakage rules."""

from __future__ import annotations

import json
import shutil

import pytest

import common
import create_agent
import leakage
from conftest import HERO_OPPORTUNITY, ROOT, load_json

CONFIG = load_json(common.CONFIG_EXAMPLE_FILE)
INSTRUCTIONS = common.read_instructions()
OPERATIONS = {"get_account", "get_opportunity", "get_stakeholders", "get_sales_activities",
              "get_product_configuration", "get_opportunity_evidence"}
RESPONSE_HEADINGS = ("Primary focus", "Why this matters now", "Who matters", "Why not the obvious alternatives",
                     "What to accomplish", "Questions to ask", "Sources")
BASE = "https://sales-api.example.com"


# --- configuration and instructions -------------------------------------------------------------------------------

def test_config_names_the_agent_and_keeps_the_model_out_of_the_repository():
    assert CONFIG["agentName"] == "contoso-sales-assistant"
    assert CONFIG["displayName"] == "Contoso Sales Assistant"
    assert CONFIG["modelSetting"] == "FOUNDRY_MODEL_DEPLOYMENT_NAME"
    assert CONFIG["openApiToolName"] == "sales_operations"
    assert not any("gpt-" in str(value).lower() for value in CONFIG.values())


def test_instructions_are_free_of_hero_leakage():
    assert leakage.scan(INSTRUCTIONS) == []


def test_instructions_define_the_seller_response_structure_and_rules():
    for heading in RESPONSE_HEADINGS:
        assert heading in INSTRUCTIONS, heading
    text = " ".join(INSTRUCTIONS.lower().split())
    for rule in ("file search", "current evidence most strongly supports", "pricing", "seller", "crm"):
        assert rule in text, rule


def test_instructions_read_opportunity_evidence_from_the_api_not_from_attachments_or_file_search():
    text = " ".join(INSTRUCTIONS.lower().split())
    assert "retrieved from the sales operations api for the opportunity under review" in text
    assert "retrieve the opportunity's evidence documents" in text
    for stale in ("attached", "attachment", "file name", "evidence store"):
        assert stale not in text, stale


def test_instructions_do_not_name_a_preferred_focus():
    text = INSTRUCTIONS.lower()
    for phrase in ("always focus on operations", "focus on plant operations", "pricing is never",
                   "the answer is", "expected recommendation"):
        assert phrase not in text


# --- tool definition -----------------------------------------------------------------------------------------------

def test_final_agent_has_file_search_over_one_store_and_one_openapi_tool():
    tools = common.tool_dicts(BASE + "/", ["vs-guidance"], CONFIG)
    assert [t["type"] for t in tools] == ["file_search", "openapi"]
    assert tools[0]["vector_store_ids"] == ["vs-guidance"]
    assert tools[0]["max_num_results"] == CONFIG["fileSearchMaxResults"]
    openapi = tools[1]["openapi"]
    assert openapi["name"] == "sales_operations" and openapi["auth"] == {"type": "anonymous"}
    assert openapi["spec"]["servers"] == [{"url": BASE}]
    operations = {op["operationId"] for item in openapi["spec"]["paths"].values() for op in item.values()}
    assert operations == OPERATIONS


def test_agent_definition_rejects_more_than_one_vector_store():
    with pytest.raises(ValueError, match="at most one"):
        common.tool_dicts(BASE, ["vs-guidance", "vs-evidence"], CONFIG)
    with pytest.raises(ValueError):
        create_agent.store_files("evidence")


def test_openapi_tool_description_covers_opportunity_evidence():
    description = common.tool_dicts(BASE, ["vs"], CONFIG)[1]["openapi"]["description"].lower()
    assert "meeting notes" in description and "factual records only" in description


def test_openapi_tool_uses_the_committed_phase_1_spec_unchanged():
    committed = load_json(common.OPENAPI_FILE)
    spec = common.openapi_spec(BASE)
    assert {k: v for k, v in spec.items() if k != "servers"} == {k: v for k, v in committed.items() if k != "servers"}
    assert load_json(common.OPENAPI_FILE) == committed, "openapi_spec must not mutate the committed document"


def test_no_guidance_variant_changes_only_the_file_search_capability():
    final = common.tool_dicts(BASE, ["vs"], CONFIG)
    variant = common.tool_dicts(BASE, ["vs"], CONFIG, "no-guidance")
    assert [t["type"] for t in variant] == ["openapi"]
    assert variant[0] == final[1]
    with pytest.raises(ValueError):
        common.tool_dicts(BASE, ["vs"], CONFIG, "no-tools")


def test_variant_agents_are_named_apart_from_the_final_agent():
    assert create_agent.variant_name(CONFIG, "no-guidance") == "contoso-sales-assistant-eval-no-guidance"


def test_version_metadata_records_hashes_without_content():
    state = {"vectorStores": {"guidance": {"files": {"a.pdf": "1"}}}}
    meta = create_agent.version_metadata(INSTRUCTIONS, state, None)
    assert meta["variant"] == "final"
    assert meta["instructions_sha256"] == common.sha256(INSTRUCTIONS.encode("utf-8"))[:16]
    assert meta["openapi_sha256"] == common.sha256(common.OPENAPI_FILE.read_bytes().replace(b"\r\n", b"\n"))[:16]
    assert "evidence_sha256" not in meta
    assert all(len(v) <= 64 for v in meta.values())
    assert create_agent.version_metadata(INSTRUCTIONS, state, "no-guidance")["variant"] == "no-guidance"


def test_dry_run_prints_the_definition_without_azure(capsys, monkeypatch):
    for name in ("FOUNDRY_PROJECT_ENDPOINT", "TOOLS_API_BASE_URL"):
        monkeypatch.delenv(name, raising=False)
    assert create_agent.main(["--dry-run"]) == 0
    printed = json.loads(capsys.readouterr().out)
    assert printed["name"] == "contoso-sales-assistant"
    assert printed["model"] == "<FOUNDRY_MODEL_DEPLOYMENT_NAME>"
    assert len(printed["guidanceFiles"]) == 5 and "evidenceFiles" not in printed
    assert "get_opportunity_evidence" in printed["opportunityEvidence"]
    assert printed["tools"][0]["vector_store_ids"] == ["<guidance-store-id>"]
    assert set(printed["tools"][1]["openapi"]["spec"]["operations"]) == OPERATIONS


def test_settings_require_an_https_tools_url(monkeypatch):
    monkeypatch.setattr(common, "load_dotenv", lambda *a, **k: None, raising=False)
    monkeypatch.setenv("FOUNDRY_PROJECT_ENDPOINT", "https://<resource>.services.ai.azure.com/api/projects/p")
    monkeypatch.setenv("FOUNDRY_MODEL_DEPLOYMENT_NAME", "model")
    monkeypatch.setenv("TOOLS_API_BASE_URL", "http://insecure.example.com")
    with pytest.raises(common.ConfigurationError):
        common.load_settings(require_tools_url=True)


# --- opportunity evidence ------------------------------------------------------------------------------------------

class _FakeStores:
    def __init__(self):
        self.deleted = []

    def delete(self, store_id):
        self.deleted.append(store_id)


class _FakeOpenAI:
    def __init__(self):
        self.vector_stores = _FakeStores()
        self.files = _FakeStores()


@pytest.fixture
def retired_state(monkeypatch):
    monkeypatch.setattr(common, "save_state", lambda state: None)
    return {"vectorStores": {"guidance": {"id": "vs-guidance", "fileIds": ["g1"]},
                             "evidence": {"id": "vs-evidence", "fileIds": ["e1", "e2"]}}}


def test_retired_evidence_store_is_deleted_once_the_pinned_version_no_longer_uses_it(retired_state):
    oai = _FakeOpenAI()
    pinned = {"definition": {"tools": [{"type": "file_search", "vector_store_ids": ["vs-guidance"]}]}}
    create_agent.retire_stores(oai, retired_state, pinned)
    assert oai.vector_stores.deleted == ["vs-evidence"] and oai.files.deleted == ["e1", "e2"]
    assert list(retired_state["vectorStores"]) == ["guidance"]


def test_retired_store_is_kept_while_the_pinned_version_still_uses_it(retired_state):
    oai = _FakeOpenAI()
    pinned = {"definition": {"tools": [{"type": "file_search", "vector_store_ids": ["vs-guidance", "vs-evidence"]}]}}
    create_agent.retire_stores(oai, retired_state, pinned)
    assert oai.vector_stores.deleted == [] and "evidence" in retired_state["vectorStores"]


@pytest.fixture
def evidence_copy(tmp_path):
    shutil.copytree(common.EVIDENCE_DIR / HERO_OPPORTUNITY, tmp_path / HERO_OPPORTUNITY,
                    ignore=shutil.ignore_patterns("source"))
    manifest_path = tmp_path / HERO_OPPORTUNITY / "evidence-manifest.json"
    return tmp_path, manifest_path, json.loads(manifest_path.read_text(encoding="utf-8"))


def _write(path, manifest):
    path.write_text(json.dumps(manifest), encoding="utf-8")


def test_evidence_copy_loads(evidence_copy):
    root, _, _ = evidence_copy
    manifest, entries = common.load_evidence(HERO_OPPORTUNITY, root)
    assert len(entries) == 6 and manifest["opportunityId"] == HERO_OPPORTUNITY


def test_tampered_evidence_pdf_is_rejected(evidence_copy):
    root, _, manifest = evidence_copy
    pdf = root / manifest["documents"][0]["pdfFile"]
    data = bytearray(pdf.read_bytes())
    data[len(data) // 2] ^= 0x01
    pdf.write_bytes(bytes(data))
    with pytest.raises(common.EvidenceError, match="hash"):
        common.load_evidence(HERO_OPPORTUNITY, root)


@pytest.mark.parametrize("tamper, message", [
    (lambda m: m["documents"][0].update(opportunityId="OPP-24023"), "belongs to"),
    (lambda m: m["documents"].append(dict(m["documents"][0])), "Duplicate"),
    (lambda m: m["documents"][0].update(pdfFile="../../knowledge/CCS-SG-101.pdf"), "escapes"),
    (lambda m: m["documents"][0].update(pdfFile=m["documents"][0]["pdfFile"].replace(".pdf", ".md")), "escapes"),
    (lambda m: m.update(opportunityId="OPP-24023"), "invalid"),
    (lambda m: m.update(documents=[]), "invalid"),
])
def test_invalid_evidence_manifest_is_rejected(evidence_copy, tamper, message):
    root, path, manifest = evidence_copy
    tamper(manifest)
    _write(path, manifest)
    with pytest.raises(common.EvidenceError, match=message):
        common.load_evidence(HERO_OPPORTUNITY, root)


def test_missing_evidence_is_rejected(evidence_copy, tmp_path):
    root, _, manifest = evidence_copy
    (root / manifest["documents"][-1]["pdfFile"]).unlink()
    with pytest.raises(common.EvidenceError, match="missing"):
        common.load_evidence(HERO_OPPORTUNITY, root)
    with pytest.raises(common.EvidenceError, match="No evidence manifest"):
        common.load_evidence("OPP-99999", tmp_path)


# --- traces and endpoint helpers -----------------------------------------------------------------------------------

def test_trace_items_summarises_api_calls_errors_repeats_and_file_search():
    items = [
        {"type": "openapi_call", "call_id": "c1", "name": "sales_operations_get_opportunity",
         "arguments": '{"opportunityId": "OPP-1"}', "status": "completed"},
        {"type": "openapi_call_output", "call_id": "c1", "output": json.dumps({"response": json.dumps({"id": 1})})},
        {"type": "openapi_call", "call_id": "c2", "name": "sales_operations_get_opportunity",
         "arguments": '{"opportunityId": "OPP-1"}', "status": "completed"},
        {"type": "openapi_call_output", "call_id": "c2",
         "output": json.dumps({"response": json.dumps({"error": {"code": "SERVICE_UNAVAILABLE"}})})},
        {"type": "file_search_call", "queries": ["stage confidence"], "status": "completed",
         "results": [{"filename": "CCS-SG-101.pdf", "score": 0.912345}, {"filename": None, "score": None}]},
        {"type": "message"},
    ]
    trace = common.trace_items(items)
    assert [c["errorCode"] for c in trace["apiCalls"]] == [None, "SERVICE_UNAVAILABLE"]
    assert trace["repeatedApiCalls"] == 1
    assert trace["fileSearches"][0]["results"][0] == {"file": "CCS-SG-101.pdf", "score": 0.9123}
    assert trace["filesRetrieved"] == ["CCS-SG-101.pdf"]
    assert trace["itemTypes"][-1] == "message"


@pytest.mark.parametrize("output, code", [
    (None, None),
    ("not json", None),
    (json.dumps({"response": json.dumps({"error": {"code": "NOT_FOUND"}})}), "NOT_FOUND"),
    (json.dumps({"detail": "Bad gateway"}), "HTTP_ERROR"),
    (json.dumps({"response": json.dumps({"opportunityId": "OPP-1"})}), None),
])
def test_tool_error_code(output, code):
    assert common.tool_error_code(output) == code


def test_citation_markers_are_removed():
    assert common.clean_text("Fact \ue200cite\ue202turn0file1\ue201 here.") == "Fact here."


def test_endpoint_helpers():
    assert common.pin_body("3")["agent_endpoint"]["version_selector"]["version_selection_rules"] == [
        {"type": "FixedRatio", "agent_version": "3", "traffic_percentage": 100}]
    assert common.agent_reference("a", 2) == {"agent_reference": {"name": "a", "type": "agent_reference",
                                                                  "version": "2"}}
    assert "version" not in common.agent_reference("a")["agent_reference"]
    summary = common.endpoint_summary({
        "name": "a", "versions": {"latest": {"version": "2"}},
        "agent_endpoint": {"protocol_configuration": {"responses": {}, "activity": {}},
                           "authorization_schemes": [{"type": "Entra"}], "version_selector": {"x": 1}}})
    assert summary == {"name": "a", "latestVersion": "2", "protocols": ["activity", "responses"],
                       "authorizationSchemes": ["Entra"], "versionSelector": {"x": 1}}


# --- leakage scanner controls --------------------------------------------------------------------------------------

@pytest.mark.parametrize("text, rule", [
    ("Prepare for Northstar Manufacturing.", "hero entity"),
    ("Review OPP-24017 first.", "hero entity"),
    ("Ask Morgan Chen about it.", "hero entity"),
    ("A $2.4M opportunity.", "hero amount"),
    ("Worth 2,400,000 dollars.", "hero amount"),
    ("Worth 2.4 million.", "hero amount"),
    ("The meeting is on 2026-11-17.", "hero date"),
    ("Due October 28.", "hero date"),
    ("Pricing is not the blocker here.", "asserted conclusion"),
    ("Operations is the blocker.", "asserted conclusion"),
    ("I\u2019m meeting Northstar tomorrow.", "hero seller prompt"),
])
def test_leakage_scanner_flags_hero_material(text, rule):
    assert rule in {f.rule for f in leakage.scan(text)}


@pytest.mark.parametrize("text", [
    "A request for pricing detail does not by itself establish pricing as the primary deal blocker.",
    "Agree operational acceptance criteria and rollback expectations with plant operations.",
    "A stakeholder may materially influence the decision even when CRM does not identify them.",
    "Morgan Stanley and north-star metrics are unrelated.",
    "A $12,400,000 programme and a 2.45 ratio.",
    "Review the opportunity by November 2027.",
])
def test_leakage_scanner_allows_generic_guidance(text):
    assert leakage.scan(text) == []


def test_publishing_metadata_and_readme_boundaries():
    metadata = (ROOT / "publishing" / "final-agent-metadata.json").read_text(encoding="utf-8")
    assert leakage.scan(metadata) == []
