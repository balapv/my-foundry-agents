"""The curated OpenAPI definition: consistency with the API and factual, recommendation-free wording."""

from __future__ import annotations

import re
import subprocess
import sys

from fastapi.testclient import TestClient

from conftest import ROOT, forbidden_keys_in
from main import app, load_openapi_spec

EXPECTED = {
    ("/accounts", "get_account"),
    ("/opportunities/{opportunityId}", "get_opportunity"),
    ("/opportunities/{opportunityId}/stakeholders", "get_stakeholders"),
    ("/activities", "get_sales_activities"),
    ("/opportunities/{opportunityId}/product-configuration", "get_product_configuration"),
    ("/opportunities/{opportunityId}/evidence", "get_opportunity_evidence"),
}
ERROR_CODES = {"ACCOUNT_NOT_FOUND", "OPPORTUNITY_NOT_FOUND", "CONTACT_NOT_FOUND", "SELLER_NOT_FOUND",
               "INVALID_REQUEST", "SERVICE_UNAVAILABLE"}
# Descriptions must describe facts; any of this language would steer the agent's conclusions.
RECOMMENDATION_LANGUAGE = re.compile(
    r"(?i)\b(recommend\w*|should (focus|prioriti[sz]e|call|contact|engage)|next best|best action|prioriti[sz]\w*|"
    r"risk\w*|blocker\w*|at-risk|health score|deal score|likely to (close|win|slip)|red flag|warning sign|"
    r"key (influencer|stakeholder)|most important|meeting focus|objection\w*)\b")


def descriptions(obj) -> list[str]:
    found = []
    if isinstance(obj, dict):
        for key, value in obj.items():
            if key in {"description", "summary", "title"} and isinstance(value, str):
                found.append(value)
            found.extend(descriptions(value))
    elif isinstance(obj, list):
        for item in obj:
            found.extend(descriptions(item))
    return found


def test_openapi_file_matches_a_fresh_build():
    result = subprocess.run([sys.executable, str(ROOT / "tools" / "build_openapi.py"), "--check"], cwd=ROOT,
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr


def test_operations_match_the_api_routes():
    spec = load_openapi_spec()
    assert spec["openapi"].startswith("3.0")
    documented = {(path, op["operationId"]) for path, item in spec["paths"].items() for op in item.values()}
    assert documented == EXPECTED
    assert all(list(item) == ["get"] for item in spec["paths"].values()), "operations are read-only"
    routes = {(route.path, route.name) for route in app.routes if getattr(route, "include_in_schema", False)}
    assert routes == EXPECTED


def test_operations_and_parameters_are_documented():
    spec = load_openapi_spec()
    for path, item in spec["paths"].items():
        op = item["get"]
        assert op["summary"] and len(op["description"]) > 60, path
        for param in op.get("parameters", []):
            assert param["description"] and param["schema"], (path, param["name"])
            if param["in"] == "path":
                assert param["required"] is True
        schema = op["responses"]["200"]["content"]["application/json"]["schema"]
        error = schema["properties"]["error"]
        assert set(error["properties"]["code"]["enum"]) <= ERROR_CODES, path
        assert {"INVALID_REQUEST", "SERVICE_UNAVAILABLE"} <= set(error["properties"]["code"]["enum"]), path
        assert "recordsAsOf" in schema["properties"], path


def test_no_recommendation_language_or_conclusion_fields():
    spec = load_openapi_spec()
    # The one sentence that states the facts-only boundary is the only permitted mention of these words.
    boundary = "It does not score, rank, prioritize or interpret records."
    assert boundary in spec["info"]["description"]
    texts = [text.replace(boundary, "") for text in descriptions(spec)]
    hits = [text for text in texts if RECOMMENDATION_LANGUAGE.search(text)]
    assert hits == []
    # Property names are the response field names.
    names = []

    def collect(schema):
        if isinstance(schema, dict):
            for key, value in schema.get("properties", {}).items():
                names.append(key)
                collect(value)
            collect(schema.get("items"))
            for value in schema.values():
                if isinstance(value, (dict, list)) and value is not schema.get("properties"):
                    collect(value)
        elif isinstance(schema, list):
            for item in schema:
                collect(item)

    collect(spec["paths"])
    assert forbidden_keys_in({name: None for name in names}) == []


def test_served_definition_advertises_the_public_url(monkeypatch):
    client = TestClient(app)
    local = client.get("/openapi.json").json()
    assert local["servers"][0]["url"] == "http://testserver"
    monkeypatch.setenv("TOOLS_API_PUBLIC_URL", "https://sales-tools.example.com/")
    public = client.get("/openapi.json").json()
    assert public["servers"] == [{"url": "https://sales-tools.example.com"}]
    assert public["paths"] == load_openapi_spec()["paths"]
    assert client.get("/docs").status_code == 200
