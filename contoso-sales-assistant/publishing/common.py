"""Shared plumbing for the Phase 1 publishing feasibility spike.

The spike uses one obviously temporary prompt agent, contoso-sales-publish-test, to prove that this
Foundry project and tenant can publish a prompt agent to Microsoft Copilot and Microsoft Teams and
that its tools (one OpenAPI operation and File Search over one tiny synthetic note) keep working
after publication. It is NOT the final Sales Assistant agent and does not know the hero scenario.

Local configuration (never committed):
  .env                              FOUNDRY_PROJECT_ENDPOINT, FOUNDRY_MODEL_DEPLOYMENT_NAME, TOOLS_API_BASE_URL
  publishing/.publish-state.json    IDs of the temporary agent version, vector store, file and publish result
"""

from __future__ import annotations

import copy
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
PUBLISHING_DIR = ROOT / "publishing"
STATE_FILE = PUBLISHING_DIR / ".publish-state.json"
OPENAPI_FILE = ROOT / "tools" / "openapi.json"
TEST_NOTE = PUBLISHING_DIR / "test-knowledge" / "publish-test-note.md"
METADATA_FILE = PUBLISHING_DIR / "metadata.example.json"

DEFAULT_AGENT_NAME = "contoso-sales-publish-test"
TOOL_NAME = "sales_operations_test"
TOOL_OPERATIONS = ("/accounts",)  # the smallest representative slice of the Sales Operations API
API_VERSION = "v1"
TOKEN_SCOPE = "https://ai.azure.com/.default"

INSTRUCTIONS = """You are a temporary test assistant used only to verify publishing from Microsoft Foundry.
All companies and records are synthetic.

- For questions about a Contoso Cloud Solutions account, call the sales_operations_test tool and answer
  only from what it returns. If the tool returns an error object, say what the error says.
- For questions about the publishing test note, use File Search and answer only from the note.
- Keep answers to a few sentences. Do not invent records."""

# Questions used both from the Foundry endpoint and, manually, from Microsoft Copilot and Teams.
TEST_PROMPTS = {
    "identity": "Hi. What are you and what can you help with?",
    "tool": "Look up the account Adatum Corporation. What industry is it in and where is it headquartered?",
    "file_search": "According to the publishing test note, what is the Sales Desk test code?",
    "follow_up": "Which seller owns that account? Give the seller ID.",
}
EXPECTED = {
    "tool": ("Technology and Software", "San Jose"),
    "file_search": ("HERON-417",),
    "follow_up": ("SELLER-1008",),
}


class ConfigurationError(RuntimeError):
    """Missing or invalid local configuration."""


def configure_console() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def load_settings(require_tools_url: bool = True) -> dict[str, str]:
    try:
        from dotenv import load_dotenv
    except ImportError:  # pragma: no cover - python-dotenv is in requirements.txt
        load_dotenv = None
    if load_dotenv:
        load_dotenv(ROOT / ".env")
    required = ["FOUNDRY_PROJECT_ENDPOINT", "FOUNDRY_MODEL_DEPLOYMENT_NAME"]
    if require_tools_url:
        required.append("TOOLS_API_BASE_URL")
    missing = [name for name in required if not os.environ.get(name)]
    if missing:
        raise ConfigurationError(f"Set {', '.join(missing)} in .env (see .env.example).")
    settings = {name: os.environ[name] for name in required}
    settings["PUBLISH_TEST_AGENT_NAME"] = os.environ.get("PUBLISH_TEST_AGENT_NAME") or DEFAULT_AGENT_NAME
    if require_tools_url and not settings["TOOLS_API_BASE_URL"].startswith("https://"):
        raise ConfigurationError("TOOLS_API_BASE_URL must be a public https:// URL; Foundry calls tools from the cloud.")
    return settings


def test_openapi_spec(base_url: str) -> dict[str, Any]:
    """The committed Sales Operations OpenAPI document reduced to get_account, pointed at the deployed API."""
    spec = copy.deepcopy(json.loads(OPENAPI_FILE.read_text(encoding="utf-8")))
    spec["paths"] = {path: item for path, item in spec["paths"].items() if path in TOOL_OPERATIONS}
    spec["servers"] = [{"url": base_url.rstrip("/")}]
    return spec


def agent_definition(model: str, vector_store_id: str, tools_base_url: str, build_marker: str | None = None):
    from azure.ai.projects.models import (
        FileSearchTool,
        OpenApiAnonymousAuthDetails,
        OpenApiFunctionDefinition,
        OpenApiTool,
        PromptAgentDefinition,
    )

    instructions = INSTRUCTIONS
    if build_marker:
        # Used only to observe which agent version a channel conversation is served by.
        instructions += f"\n- When asked what you are, also say: \"I am publish test build {build_marker}.\""
    return PromptAgentDefinition(
        model=model,
        instructions=instructions,
        tools=[
            FileSearchTool(vector_store_ids=[vector_store_id], max_num_results=3),
            OpenApiTool(openapi=OpenApiFunctionDefinition(
                name=TOOL_NAME,
                description="Read-only lookup of synthetic Contoso Cloud Solutions account records.",
                spec=test_openapi_spec(tools_base_url),
                auth=OpenApiAnonymousAuthDetails(),
            )),
        ],
    )


def credential():
    from azure.identity import DefaultAzureCredential

    return DefaultAzureCredential()


def project_client(settings: dict[str, str]):
    from azure.ai.projects import AIProjectClient

    return AIProjectClient(endpoint=settings["FOUNDRY_PROJECT_ENDPOINT"], credential=credential())


class RestError(RuntimeError):
    def __init__(self, status: int, body: str):
        super().__init__(f"HTTP {status}: {body[:800]}")
        self.status = status
        self.body = body


def rest(settings: dict[str, str], method: str, path: str, body: Any = None,
         content_type: str = "application/json", raw: bool = False) -> Any:
    """Call the Foundry project data-plane REST API (api-version=v1) with an Entra token."""
    token = credential().get_token(TOKEN_SCOPE).token
    url = f"{settings['FOUNDRY_PROJECT_ENDPOINT'].rstrip('/')}/{path.lstrip('/')}"
    url += ("&" if "?" in url else "?") + f"api-version={API_VERSION}"
    data = json.dumps(body).encode("utf-8") if body is not None else None
    request = urllib.request.Request(url, data=data, method=method, headers={
        "Authorization": f"Bearer {token}", "Content-Type": content_type, "Accept": "application/json"})
    try:
        with urllib.request.urlopen(request, timeout=180) as response:
            payload = response.read()
    except urllib.error.HTTPError as exc:
        raise RestError(exc.code, exc.read().decode("utf-8", errors="replace")) from None
    if raw:
        return payload
    return json.loads(payload) if payload else {}


def endpoint_summary(agent: dict[str, Any]) -> dict[str, Any]:
    """The publishing-relevant, non-sensitive parts of an agent record."""
    endpoint = agent.get("agent_endpoint") or {}
    latest = (agent.get("versions") or {}).get("latest") or {}
    return {
        "name": agent.get("name"),
        "latestVersion": latest.get("version"),
        "protocols": sorted((endpoint.get("protocol_configuration") or {}).keys()),
        "protocolConfiguration": endpoint.get("protocol_configuration"),
        "authorizationSchemes": [s.get("type") for s in endpoint.get("authorization_schemes") or []],
        "versionSelector": endpoint.get("version_selector"),
    }


def load_state() -> dict[str, Any]:
    if STATE_FILE.exists():
        return json.loads(STATE_FILE.read_text(encoding="utf-8"))
    return {}


def save_state(state: dict[str, Any]) -> None:
    STATE_FILE.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")


def agent_reference(name: str, version: str | None = None) -> dict[str, Any]:
    reference: dict[str, Any] = {"name": name, "type": "agent_reference"}
    if version:
        reference["version"] = str(version)
    return {"agent_reference": reference}
