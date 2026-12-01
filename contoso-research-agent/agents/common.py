"""Small helpers shared by the three bake-off architectures.

Only genuinely common plumbing lives here: environment loading, the project client, uploading the
identical internal-evidence PDFs to a vector store, parsing a Responses API result into observable
metrics (tool calls, citations, usage), and writing git-ignored result files.

Agent creation and invocation deliberately stay in each architecture's own scripts so the
differences between a basic prompt agent, a Copilot-harness agent, and a direct Responses API
deep-research call remain visible.
"""

from __future__ import annotations

import datetime as dt
import io
import json
import os
import re
import sys
from pathlib import Path
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[1]
STATE_PATH = ROOT / ".foundry-state.json"
RESULTS_DIR = ROOT / "evaluation" / "results"
RAW_DIR = ROOT / "evaluation" / "raw"
EVIDENCE_DIR = ROOT / "internal-evidence"

# Inline citation markers emitted by some runtimes, for example 【source:hsrc_x】 or \ue200cite\ue202...\ue201.
_MARKER_RES = [re.compile(r"\u3010[^\u3011]*\u3011"), re.compile(r"\ue200.*?\ue201", re.S)]


def load_env() -> None:
    from dotenv import load_dotenv

    load_dotenv(ROOT / ".env")


def require_env(name: str) -> str:
    value = os.environ.get(name, "").strip()
    if not value:
        sys.exit(f"Missing {name}. Copy .env.example to .env and fill it in.")
    return value


def project_client():
    from azure.ai.projects import AIProjectClient
    from azure.identity import DefaultAzureCredential

    load_env()
    return AIProjectClient(endpoint=require_env("FOUNDRY_PROJECT_ENDPOINT"),
                           credential=DefaultAzureCredential(), allow_preview=True)


def model_name() -> str:
    load_env()
    return require_env("FOUNDRY_MODEL_DEPLOYMENT_NAME")


def today() -> str:
    return dt.date.today().isoformat()


def render_instructions(path: Path) -> str:
    return path.read_text(encoding="utf-8").replace("{{TODAY}}", today())


def load_cases() -> dict:
    return json.loads((ROOT / "evaluation" / "cases.json").read_text(encoding="utf-8"))


def case_prompt(case: str) -> str:
    """Return the prompt text for a named evaluation case from evaluation/cases.json."""
    cases = load_cases()
    if case == "hero":
        return cases["hero"]["prompt"]
    if case == "skill-mini":
        return cases["skillMiniScenario"]["prompt"]
    if case == "fixture-probe":
        probe = cases["contradictionProbe"]
        fixture = json.loads((ROOT / "evaluation" / probe["fixture"]).read_text(encoding="utf-8"))
        return probe["promptTemplate"].format(**{e["id"]: e["passage"] for e in fixture["estimates"]})
    raise SystemExit(f"unknown case {case}")


def load_state() -> dict:
    return json.loads(STATE_PATH.read_text(encoding="utf-8")) if STATE_PATH.exists() else {}


def save_state(state: dict) -> None:
    STATE_PATH.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")


def evidence_pdfs() -> list[Path]:
    manifest = json.loads((EVIDENCE_DIR / "evidence-manifest.json").read_text(encoding="utf-8"))
    return [EVIDENCE_DIR / d["pdfFile"] for d in manifest["documents"]]


def create_vector_store(oai, name: str) -> str:
    """Create a vector store holding the byte-identical internal evidence PDFs."""
    vs = oai.vector_stores.create(name=name)
    for pdf in evidence_pdfs():
        buf = io.BytesIO(pdf.read_bytes())
        buf.name = pdf.name
        result = oai.vector_stores.files.upload_and_poll(vector_store_id=vs.id, file=buf)
        if getattr(result, "status", "completed") != "completed":
            raise RuntimeError(f"{pdf.name} failed to index: {result.status}")
    return vs.id


def clean_text(text: str) -> str:
    for rx in _MARKER_RES:
        text = rx.sub("", text)
    return text


def _domain(url: str) -> str:
    host = urlparse(url).netloc.lower()
    return host[4:] if host.startswith("www.") else host


def summarize_response(resp) -> dict:
    """Extract observable behavior from a Responses API result. Never reads reasoning content."""
    sequence, web, files, functions, citations = [], [], [], [], []
    reasoning_items = 0
    for item in resp.output or []:
        d = item.model_dump() if hasattr(item, "model_dump") else dict(item)
        kind = d.get("type")
        if kind == "reasoning":
            reasoning_items += 1
            continue
        if kind == "web_search_call":
            action = d.get("action") or {}
            entry = {"action": action.get("type"), "status": d.get("status")}
            if action.get("query"):
                entry["query"] = action["query"]
            if action.get("queries"):
                entry["queries"] = action["queries"]
            if action.get("url"):
                entry["url"] = action["url"]
            web.append(entry)
            sequence.append(f"web:{entry.get('action') or 'search'}")
        elif kind == "file_search_call":
            files.append({"queries": d.get("queries") or [], "status": d.get("status")})
            sequence.append("file_search")
        elif kind == "function_call":
            functions.append({"name": d.get("name"), "arguments": d.get("arguments")})
            sequence.append(f"function:{d.get('name')}")
        elif kind == "function_call_output":
            sequence.append("function_output")
        elif kind == "message":
            sequence.append("message")
            for part in d.get("content") or []:
                for ann in part.get("annotations") or []:
                    if ann.get("type") == "url_citation":
                        citations.append({"type": "web", "url": ann.get("url"), "title": ann.get("title"),
                                          "domain": _domain(ann.get("url") or "")})
                    elif ann.get("type") in ("file_citation", "container_file_citation"):
                        citations.append({"type": "file", "filename": ann.get("filename"),
                                          "file_id": ann.get("file_id")})
        else:
            sequence.append(kind or "unknown")

    skill_loads = []
    for f in functions:
        if f["name"] == "skill":
            try:
                skill_loads.append(json.loads(f["arguments"] or "{}").get("skill"))
            except json.JSONDecodeError:
                skill_loads.append(f["arguments"])

    web_urls = sorted({c["url"] for c in citations if c["type"] == "web" and c.get("url")})
    file_names = sorted({c["filename"] for c in citations if c["type"] == "file" and c.get("filename")})
    usage = resp.usage.model_dump() if getattr(resp, "usage", None) else None
    error = resp.error.model_dump() if getattr(resp, "error", None) else None
    incomplete = resp.incomplete_details.model_dump() if getattr(resp, "incomplete_details", None) else None
    text = resp.output_text or ""
    return {
        "status": resp.status,
        "error": error,
        "incomplete": incomplete,
        "usage": usage,
        "toolCounts": {"web_search": len(web), "file_search": len(files),
                       "function": len(functions), "reasoning_items": reasoning_items},
        "toolSequence": sequence,
        "webSearches": web,
        "fileSearches": files,
        "functionCalls": [{"name": f["name"]} for f in functions],
        "skillLoads": skill_loads,
        "citations": citations,
        "uniqueWebUrls": web_urls,
        "uniqueWebDomains": sorted({_domain(u) for u in web_urls}),
        "citedInternalFiles": file_names,
        "text": clean_text(text),
        "rawTextLength": len(text),
    }


def now() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def write_result(architecture: str, label: str, record: dict, raw: list | None = None) -> Path:
    out_dir = RESULTS_DIR / architecture
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{label}.json"
    path.write_text(json.dumps(record, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    if raw is not None:
        raw_dir = RAW_DIR / architecture
        raw_dir.mkdir(parents=True, exist_ok=True)
        (raw_dir / f"{label}.json").write_text(json.dumps(raw, indent=2, ensure_ascii=False, default=str) + "\n",
                                               encoding="utf-8")
    return path


def dump_response(resp) -> dict:
    return resp.model_dump() if hasattr(resp, "model_dump") else json.loads(json.dumps(resp, default=str))
