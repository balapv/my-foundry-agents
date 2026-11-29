"""Shared plumbing for the final Contoso Sales Assistant prompt agent (Phase 2).

Local configuration (never committed):
  .env                  FOUNDRY_PROJECT_ENDPOINT, FOUNDRY_MODEL_DEPLOYMENT_NAME, TOOLS_API_BASE_URL
  agent/config.json     optional override of agent/config.example.json (non-secret)
  .foundry-state.json   IDs of the agent versions, vector stores and uploaded files created by create_agent.py

The agent is a normal Foundry prompt agent: instructions + one model + File Search over one agent-level
vector store (reusable seller guidance only) + one OpenAPI tool (the Sales Operations API, which also serves
the evidence filed against each opportunity). Nothing in this module computes or hints at an opportunity's
priority; it only moves factual records, documents and tool traces between Foundry and the console.
"""

from __future__ import annotations

import copy
import hashlib
import json
import os
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parent.parent
AGENT_DIR = ROOT / "agent"
INSTRUCTIONS_FILE = AGENT_DIR / "instructions.md"
CONFIG_FILE = AGENT_DIR / "config.json"
CONFIG_EXAMPLE_FILE = AGENT_DIR / "config.example.json"
STATE_FILE = ROOT / ".foundry-state.json"
OPENAPI_FILE = ROOT / "tools" / "openapi.json"
KNOWLEDGE_DIR = ROOT / "knowledge"
KNOWLEDGE_MANIFEST = KNOWLEDGE_DIR / "knowledge-manifest.json"
EVIDENCE_DIR = ROOT / "evidence"
HERO_OPPORTUNITY = "OPP-24017"
# Documented Foundry limit: at most one vector store attached to an agent.
MAX_AGENT_VECTOR_STORES = 1
API_VERSION = "v1"
TOKEN_SCOPE = "https://ai.azure.com/.default"

# Evaluation variants: same instructions and model, one deliberate capability change each. (The API-outage
# case does not need a variant: it uses the deployed API's SALES_API_SIMULATE_OUTAGE switch, which returns a
# SERVICE_UNAVAILABLE error the model can read; see evaluation/run_evaluation.py.)
VARIANTS = {
    "no-guidance": "No File Search tool (seller guidance unavailable).",
}


class ConfigurationError(RuntimeError):
    """Missing or invalid local configuration."""


class EvidenceError(RuntimeError):
    """The evidence manifest or a file it lists is missing or does not match its recorded hash."""


def configure_console() -> None:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="replace")


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


# ---------------------------------------------------------------------------
# Configuration
# ---------------------------------------------------------------------------


def load_config() -> dict[str, Any]:
    path = CONFIG_FILE if CONFIG_FILE.exists() else CONFIG_EXAMPLE_FILE
    config = json.loads(path.read_text(encoding="utf-8"))
    config.pop("_comment", None)
    return config


def load_settings(require_tools_url: bool = True) -> dict[str, str]:
    try:
        from dotenv import load_dotenv
    except ImportError:  # pragma: no cover - python-dotenv is in requirements.txt
        load_dotenv = None
    if load_dotenv:
        load_dotenv(ROOT / ".env")
    config = load_config()
    model_setting = config.get("modelSetting", "FOUNDRY_MODEL_DEPLOYMENT_NAME")
    required = ["FOUNDRY_PROJECT_ENDPOINT", model_setting]
    if require_tools_url:
        required.append("TOOLS_API_BASE_URL")
    missing = [name for name in required if not os.environ.get(name)]
    if missing:
        raise ConfigurationError(f"Set {', '.join(missing)} in .env (see .env.example).")
    settings = {name: os.environ[name] for name in required}
    settings["MODEL"] = os.environ[model_setting]
    if require_tools_url and not settings["TOOLS_API_BASE_URL"].startswith("https://"):
        raise ConfigurationError("TOOLS_API_BASE_URL must be a public https:// URL; Foundry calls tools from the cloud.")
    return settings


def read_instructions() -> str:
    return INSTRUCTIONS_FILE.read_text(encoding="utf-8")


def load_state() -> dict[str, Any]:
    state = json.loads(STATE_FILE.read_text(encoding="utf-8")) if STATE_FILE.exists() else {}
    state.setdefault("vectorStores", {})
    state.setdefault("agents", {})
    return state


def save_state(state: dict[str, Any]) -> None:
    STATE_FILE.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")


# ---------------------------------------------------------------------------
# Knowledge and evidence
# ---------------------------------------------------------------------------


def knowledge_paths() -> list[Path]:
    """The five approved seller-guidance PDFs, verified against the knowledge manifest."""
    manifest = json.loads(KNOWLEDGE_MANIFEST.read_text(encoding="utf-8"))
    paths = []
    for doc in manifest["documents"]:
        path = KNOWLEDGE_DIR / doc["pdfFile"]
        if not path.exists() or sha256(path.read_bytes()) != doc["pdfSha256"]:
            raise EvidenceError(f"Knowledge PDF {doc['pdfFile']} is missing or stale; run knowledge/build_pdfs.py.")
        paths.append(path)
    return paths


def evidence_manifest_path(opportunity_id: str, evidence_root: Path | None = None) -> Path:
    return (evidence_root or EVIDENCE_DIR) / opportunity_id / "evidence-manifest.json"


def load_evidence(opportunity_id: str, evidence_root: Path | None = None) -> tuple[dict[str, Any], list[tuple[dict[str, Any], bytes]]]:
    """Load the PDF evidence manifest for one opportunity and return (manifest, [(entry, pdf bytes)]) after hash checks.

    The PDFs are the human-readable evidence pack. The agent never receives them: it reads the same documents
    through the Sales Operations API (get_opportunity_evidence), scoped to the opportunity under review.
    """
    root = evidence_root or EVIDENCE_DIR
    manifest_path = evidence_manifest_path(opportunity_id, root)
    if not manifest_path.exists():
        raise EvidenceError(f"No evidence manifest for {opportunity_id} under {root.name}/.")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("opportunityId") != opportunity_id or not manifest.get("documents"):
        raise EvidenceError(f"Evidence manifest for {opportunity_id} is invalid.")
    entries = []
    seen = set()
    for entry in manifest["documents"]:
        if entry.get("opportunityId") != opportunity_id:
            raise EvidenceError(f"{entry.get('documentId')}: belongs to {entry.get('opportunityId')}, not {opportunity_id}.")
        if entry["documentId"] in seen:
            raise EvidenceError(f"Duplicate evidence document {entry['documentId']}.")
        seen.add(entry["documentId"])
        path = (root / entry["pdfFile"]).resolve()
        if root.resolve() not in path.parents or path.suffix.lower() != ".pdf":
            raise EvidenceError(f"{entry['documentId']}: PDF path escapes the evidence folder.")
        if not path.exists():
            raise EvidenceError(f"{entry['documentId']}: {entry['pdfFile']} is missing.")
        data = path.read_bytes()
        if sha256(data) != entry["pdfSha256"] or len(data) != entry["pdfBytes"]:
            raise EvidenceError(f"{entry['documentId']}: PDF hash does not match the manifest; rebuild the evidence.")
        entries.append((entry, data))
    return manifest, entries


# ---------------------------------------------------------------------------
# Agent definition
# ---------------------------------------------------------------------------


def openapi_spec(base_url: str) -> dict[str, Any]:
    """The committed Sales Operations OpenAPI document (all six operations), pointed at the deployed API."""
    spec = copy.deepcopy(json.loads(OPENAPI_FILE.read_text(encoding="utf-8")))
    spec["servers"] = [{"url": base_url.rstrip("/")}]
    return spec


def tool_dicts(tools_base_url: str, vector_store_ids: list[str], config: dict[str, Any],
               variant: str | None = None) -> list[dict[str, Any]]:
    """Plain-dict tool list (also used by --dry-run and tests)."""
    if variant and variant not in VARIANTS:
        raise ValueError(f"Unknown variant {variant}; choose from {sorted(VARIANTS)}.")
    if len(vector_store_ids) > MAX_AGENT_VECTOR_STORES:
        raise ValueError("File Search supports at most one vector store per agent; attach only the guidance store.")
    base = tools_base_url.rstrip("/")
    tools: list[dict[str, Any]] = []
    if variant != "no-guidance":
        tools.append({"type": "file_search", "vector_store_ids": list(vector_store_ids),
                      "max_num_results": config["fileSearchMaxResults"]})
    tools.append({"type": "openapi", "openapi": {
        "name": config["openApiToolName"], "description": config["openApiToolDescription"],
        "spec": openapi_spec(base), "auth": {"type": "anonymous"}}})
    return tools


def agent_definition(model: str, instructions: str, tools_base_url: str, vector_store_ids: list[str],
                     config: dict[str, Any], variant: str | None = None):
    from azure.ai.projects.models import (
        FileSearchTool,
        OpenApiAnonymousAuthDetails,
        OpenApiFunctionDefinition,
        OpenApiTool,
        PromptAgentDefinition,
    )

    tools = []
    for tool in tool_dicts(tools_base_url, vector_store_ids, config, variant):
        if tool["type"] == "file_search":
            tools.append(FileSearchTool(vector_store_ids=tool["vector_store_ids"], max_num_results=tool["max_num_results"]))
        else:
            spec = tool["openapi"]
            tools.append(OpenApiTool(openapi=OpenApiFunctionDefinition(
                name=spec["name"], description=spec["description"], spec=spec["spec"],
                auth=OpenApiAnonymousAuthDetails())))
    return PromptAgentDefinition(model=model, instructions=instructions, tools=tools)


# ---------------------------------------------------------------------------
# Clients
# ---------------------------------------------------------------------------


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
    """Call the Foundry project data-plane REST API (api-version=v1) with an Entra token.

    raw=True returns the response bytes (used for the Microsoft 365 app package download)."""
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
        "authorizationSchemes": [s.get("type") for s in endpoint.get("authorization_schemes") or []],
        "versionSelector": endpoint.get("version_selector"),
    }


def pin_body(version: str) -> dict[str, Any]:
    return {"agent_endpoint": {"version_selector": {"version_selection_rules": [
        {"type": "FixedRatio", "agent_version": str(version), "traffic_percentage": 100}]}}}


def agent_reference(name: str, version: str | None = None) -> dict[str, Any]:
    reference: dict[str, Any] = {"name": name, "type": "agent_reference"}
    if version:
        reference["version"] = str(version)
    return {"agent_reference": reference}


# ---------------------------------------------------------------------------
# Responses and traces
# ---------------------------------------------------------------------------


def _dump(item: Any) -> dict[str, Any]:
    return item.model_dump() if hasattr(item, "model_dump") else dict(item)


CITATION_MARKER = re.compile(r"\s?\ue200[^\ue201]*\ue201")


def clean_text(text: str) -> str:
    """Remove the model's inline file-citation markers (private-use characters)."""
    return CITATION_MARKER.sub("", text or "")


def final_text(response: Any) -> str:
    for item in map(_dump, response.output):
        if item.get("type") == "message" and item.get("phase") == "final_answer":
            return clean_text("".join(part.get("text", "") for part in item.get("content") or []
                                      if part.get("type") == "output_text"))
    return clean_text(response.output_text)


def tool_error_code(output: str | None) -> str | None:
    """error.code from an OpenAPI tool output ({"response": "<json>"}), or a marker for non-JSON failures."""
    if not output:
        return None
    try:
        body = json.loads(output)
        if isinstance(body, dict) and isinstance(body.get("response"), str):
            body = json.loads(body["response"])
    except (json.JSONDecodeError, TypeError):
        return None
    if not isinstance(body, dict):
        return None
    error = body.get("error")
    if isinstance(error, dict):
        return error.get("code")
    if "detail" in body and len(body) == 1:
        return "HTTP_ERROR"
    return None


def trace_items(items: list[dict[str, Any]]) -> dict[str, Any]:
    outputs = {i.get("call_id"): i for i in items if i.get("type") == "openapi_call_output"}
    api_calls, searches = [], []
    for item in items:
        if item.get("type") == "openapi_call":
            output = outputs.get(item.get("call_id"), {}).get("output")
            try:
                arguments = json.loads(item.get("arguments") or "{}")
            except json.JSONDecodeError:
                arguments = {"_raw": item.get("arguments")}
            api_calls.append({"operation": item.get("name"), "arguments": arguments,
                              "errorCode": tool_error_code(output), "status": item.get("status")})
        elif item.get("type") == "file_search_call":
            searches.append({
                "queries": item.get("queries") or [],
                "results": [{"file": r.get("filename"), "score": round(r.get("score") or 0, 4)}
                            for r in item.get("results") or []],
                "status": item.get("status"),
            })
    signatures = [(c["operation"], json.dumps(c["arguments"], sort_keys=True)) for c in api_calls]
    return {
        "apiCalls": api_calls,
        "repeatedApiCalls": len(signatures) - len(set(signatures)),
        "fileSearches": searches,
        "filesRetrieved": sorted({r["file"] for s in searches for r in s["results"] if r["file"]}),
        "itemTypes": [i.get("type") for i in items],
    }


def trace(response: Any) -> dict[str, Any]:
    result = trace_items(list(map(_dump, response.output)))
    usage = _dump(response.usage) if getattr(response, "usage", None) else None
    result["responseId"] = response.id
    result["usage"] = {k: usage.get(k) for k in ("input_tokens", "output_tokens", "total_tokens")} if usage else None
    return result
