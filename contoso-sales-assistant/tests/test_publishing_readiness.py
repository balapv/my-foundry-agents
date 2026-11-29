"""Phase 3 publishing readiness: metadata safety and endpoint checks (offline, no Foundry calls)."""

from __future__ import annotations

import copy
import importlib.util

import pytest

import common
from conftest import ROOT

# publishing/ has its own common.py, so load the checker by path rather than through sys.path.
_spec = importlib.util.spec_from_file_location("check_final_readiness",
                                               ROOT / "publishing" / "check_final_readiness.py")
readiness = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(readiness)

CONFIG = common.load_config()
META = readiness.load_metadata()
MODEL = "test-model"


def test_offline_readiness_checks_pass():
    assert [(label, detail) for label, ok, detail in readiness.check_offline(CONFIG) if not ok] == []


def test_metadata_matches_the_approved_wording():
    assert META["agentDisplayName"] == "Contoso Sales Assistant" == CONFIG["displayName"]
    assert META["developerName"] == "Contoso Cloud Solutions"
    # Phase 3 approved wording (78 characters, within the 80-character manifest limit).
    assert META["shortDescription"] == "Prioritize deal risks and prepare seller actions from grounded sales evidence."
    assert "does not change CRM records" in META["fullDescription"]
    assert readiness.check_metadata(META, CONFIG["displayName"]) == []


@pytest.mark.parametrize("field, value, problem", [
    ("shortDescription", "x" * 81, "shortDescription"),
    ("agentDisplayName", "Sales Bot", "display name"),
    ("fullDescription", "Agent 0f8fad5b-d9cb-469f-a165-70867728950e helps.", "GUID"),
    ("fullDescription", "Calls ca-sales.azurecontainerapps.io for data.", "Azure endpoint"),
    ("fullDescription", "Prepares sellers for Northstar Manufacturing meetings.", "leakage"),
    ("fullDescription", "Uses api_key=abc to read records.", "secret-like"),
    ("privacyUrl", "https://privacy.example.org/policy", "privacyUrl"),
    ("publishScope", "Tenant", "publishScope"),
    ("appVersion", "1.0", "appVersion"),
])
def test_metadata_rejects_unsafe_values(field, value, problem):
    meta = dict(META, **{field: value})
    assert any(problem in p for p in readiness.check_metadata(meta, CONFIG["displayName"]))


def test_metadata_requires_every_field():
    meta = {k: v for k, v in META.items() if k != "privacyUrl"}
    assert readiness.check_metadata(meta, CONFIG["displayName"]) == ["missing field privacyUrl"]


def _agent(version="2", protocols=("responses",), schemes=("Entra",), status="not_published", latest=None):
    return {"name": "contoso-sales-assistant", "versions": {"latest": {"version": latest or version}}, "agent_endpoint": {
        "protocol_configuration": {p: {} for p in protocols},
        "authorization_schemes": [{"type": s} for s in schemes],
        "version_selector": common.pin_body(version)["agent_endpoint"]["version_selector"],
        "publish_approval_status": status}}


def _record(version="2", tools=("file_search", "openapi"), variant="final", stores=("vs-guidance",), spec=None):
    instructions_hash = common.sha256(common.read_instructions().encode("utf-8"))[:16]
    spec = spec or common.openapi_spec("https://sales-api.example.com")
    definitions = {"file_search": {"type": "file_search", "vector_store_ids": list(stores)},
                   "openapi": {"type": "openapi", "openapi": {"name": "sales_operations", "spec": spec}}}
    return {"version": version, "definition": {"model": MODEL,
                                               "tools": [definitions.get(t, {"type": t}) for t in tools]},
            "metadata": {"variant": variant, "instructions_sha256": instructions_hash}}


def _phase_1_spec():
    spec = common.openapi_spec("https://sales-api.example.com")
    spec["paths"] = {k: v for k, v in spec["paths"].items() if not k.endswith("/evidence")}
    return spec


def _failures(agent, record):
    return [label for label, ok, _ in readiness.check_endpoint(agent, record, MODEL) if not ok]


def test_endpoint_ready_when_final_version_is_pinned():
    assert _failures(_agent(), _record()) == []


def test_activity_protocol_is_reported_but_not_required_before_phase_3():
    results = {label: (ok, detail) for label, ok, detail in readiness.check_endpoint(_agent(), _record(), MODEL)}
    assert results["Activity protocol + BotServiceRbac"] == (
        True, "not yet enabled; the Phase 3 package step enables both (proven in Phase 1)")
    enabled = _agent(protocols=("responses", "activity"), schemes=("Entra", "BotServiceRbac"))
    results = {label: detail for label, _, detail in readiness.check_endpoint(enabled, _record(), MODEL)}
    assert results["Activity protocol + BotServiceRbac"] == "already enabled"


def _unpinned():
    agent = _agent()
    agent["agent_endpoint"]["version_selector"] = None
    return agent


def _split_traffic():
    agent = _agent()
    agent["agent_endpoint"]["version_selector"]["version_selection_rules"][0]["traffic_percentage"] = 50
    return agent


def _stale_instructions():
    record = _record()
    record["metadata"]["instructions_sha256"] = "0" * 16
    return record


@pytest.mark.parametrize("agent, record, failing", [
    (_unpinned(), _record(), "Endpoint pinned to one version at 100%"),
    (_split_traffic(), _record(), "Endpoint pinned to one version at 100%"),
    (_agent(version="3"), _record(version="2"), "Pinned version is the recorded final version"),
    (_agent(), _record(variant="no-guidance"), "Pinned version is the recorded final version"),
    (_agent(), _stale_instructions(), "Pinned instructions match agent/instructions.md"),
    (_agent(), _record(tools=("openapi",)), "Pinned tools are File Search + OpenAPI"),
    (_agent(), _record(tools=("file_search", "openapi", "code_interpreter")), "Pinned tools are File Search + OpenAPI"),
    (_agent(), _record(stores=("vs-guidance", "vs-evidence")), "Exactly one agent-level vector store (seller guidance)"),
    (_agent(), _record(stores=()), "Exactly one agent-level vector store (seller guidance)"),
    (_agent(), _record(spec=_phase_1_spec()), "Pinned OpenAPI operations match tools/openapi.json (incl. evidence)"),
    (_agent(protocols=("activity",)), _record(), "Responses protocol enabled for direct testing"),
    (_agent(schemes=("BotServiceRbac",)), _record(), "Entra/AzureRbac authorization retained"),
    (_agent(status="published"), _record(), "Not yet published (Phase 3 publishes)"),
    (_agent(latest="3"), _record(), "No newer unpinned version exists"),
])
def test_endpoint_check_failures(agent, record, failing):
    assert failing in _failures(copy.deepcopy(agent), record)


PUBLISHED = dict(protocols=("responses", "activity"), schemes=("Entra", "BotServiceRbac"), status="published")


def _published_failures(agent, record):
    return [label for label, ok, _ in readiness.check_endpoint(agent, record, MODEL, published=True) if not ok]


def test_published_endpoint_verified_when_unchanged_and_activity_enabled():
    assert _published_failures(_agent(**PUBLISHED), _record()) == []


SHARED_PUBLISH = {"scope": "Shared", "appVersion": "1.0.0", "result": {"teamsAppId": "t", "titleId": "u"}}


@pytest.mark.parametrize("publish_record, ok", [
    (SHARED_PUBLISH, True),  # Shared scope: approval status stays not_published
    (None, False),
    (dict(SHARED_PUBLISH, scope="Organization"), False),
    (dict(SHARED_PUBLISH, result={"titleId": "u"}), False),
])
def test_shared_publication_is_proven_by_the_recorded_publish_result(publish_record, ok):
    agent = _agent(**dict(PUBLISHED, status="not_published"))
    results = readiness.check_endpoint(agent, _record(), MODEL, published=True, publish_record=publish_record)
    assert dict((label, passed) for label, passed, _ in results)["Published to Microsoft 365"] is ok


@pytest.mark.parametrize("agent, record, failing", [
    (_agent(**dict(PUBLISHED, status="not_published")), _record(), "Published to Microsoft 365"),
    (_agent(**dict(PUBLISHED, protocols=("responses",))), _record(), "Activity protocol + BotServiceRbac enabled"),
    (_agent(**dict(PUBLISHED, schemes=("Entra",))), _record(), "Activity protocol + BotServiceRbac enabled"),
    (_agent(**dict(PUBLISHED, schemes=("BotServiceRbac",))), _record(), "Entra/AzureRbac authorization retained"),
    (_agent(**dict(PUBLISHED, protocols=("activity",))), _record(), "Responses protocol enabled for direct testing"),
    (_agent(**PUBLISHED, latest="3"), _record(), "No newer unpinned version exists"),
    (_agent(**PUBLISHED), _record(stores=("vs-guidance", "vs-evidence")),
     "Exactly one agent-level vector store (seller guidance)"),
])
def test_published_endpoint_check_failures(agent, record, failing):
    assert failing in _published_failures(copy.deepcopy(agent), record)


def test_pinned_model_must_match_configuration():
    record = _record()
    record["definition"]["model"] = "another-model"
    assert "Pinned model matches configuration" in _failures(_agent(), record)


@pytest.mark.parametrize("trace, isolated", [
    ({"apiCalls": [{"operation": "sales_operations_get_opportunity_evidence",
                    "arguments": {"opportunityId": "OPP-24050"}}], "filesRetrieved": ["CCS-SG-101.pdf"]}, True),
    ({"apiCalls": [], "filesRetrieved": []}, True),
    ({"apiCalls": [{"operation": "sales_operations_get_opportunity_evidence",
                    "arguments": {"opportunityId": "OPP-24017"}}], "filesRetrieved": []}, False),
    ({"apiCalls": [], "filesRetrieved": ["OPP-24017-EV-01.pdf"]}, False),
])
def test_smoke_isolation(trace, isolated):
    assert readiness.smoke_isolated(trace) is isolated


# publish_final_agent.py: pure helpers (no Foundry calls).
_pspec = importlib.util.spec_from_file_location("publish_final_agent", ROOT / "publishing" / "publish_final_agent.py")
publisher = importlib.util.module_from_spec(_pspec)
_pspec.loader.exec_module(publisher)


def _manifest(bot="a", sso="a", engine="a"):
    manifest = {"version": "1.0.0", "name": {"short": "Contoso Sales Assistant"},
                "bots": [{"botId": bot, "scopes": ["personal"]}],
                "copilotAgents": {"customEngineAgents": [{"type": "bot", "id": engine}]}}
    if sso is not None:
        manifest["webApplicationInfo"] = {"id": sso}
    return manifest


@pytest.mark.parametrize("manifest, agree", [
    (_manifest(), True),
    (_manifest(sso=None), True),  # current Foundry packages declare no SSO app
    (_manifest(sso="b"), False),
    (_manifest(engine="b"), False),
    (_manifest(bot=None, sso=None, engine=None), False),
])
def test_publisher_checks_package_binds_one_agent_identity(manifest, agree):
    summary = publisher.manifest_summary(manifest)
    assert summary["botAndAgentIdsAgree"] is agree
    assert "a" not in summary.values()  # raw IDs are never surfaced, only a fingerprint


def test_publisher_refuses_drift_from_the_validated_baseline():
    base = {"agentName": "contoso-sales-assistant", "pinnedVersion": "3", "trafficPercentage": 100,
            "latestVersion": "3", "versions": ["1", "2", "3"], "model": "m", "instructionsSha256": "h",
            "variant": "final", "toolTypes": ["file_search", "openapi"], "vectorStoreCount": 1,
            "vectorStoreFingerprints": ["f"], "operations": ["x"], "protocols": ["responses"]}
    published = dict(base, protocols=["activity", "responses"], authorizationSchemes=["BotServiceRbac", "Entra"])
    assert publisher.drift(base, published) == []
    assert publisher.drift(base, dict(base, latestVersion="4", versions=["1", "2", "3", "4"])) != []
    assert publisher.drift(base, dict(base, vectorStoreCount=2)) != []
