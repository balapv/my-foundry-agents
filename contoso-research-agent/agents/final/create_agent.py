"""Final research agent (Phase 2) - Architecture A, frozen: basic Foundry prompt agent + Web Search + File Search.

Creates (or re-versions) exactly one saved prompt agent and its own vector store:

    contoso-research-agent    model from FOUNDRY_MODEL_DEPLOYMENT_NAME, Web Search + File Search

No Copilot harness, hosted agent, deep-research runtime, subagents, code interpreter or custom
orchestration. The vector store holds only the six internal evidence PDFs listed in
internal-evidence/evidence-manifest.json. IDs go to the git-ignored .foundry-state.json under "final".

Usage:
    python agents/final/create_agent.py            # create or re-version (a new version is not served until pinned)
    python agents/final/create_agent.py --pin      # route the agent endpoint to the saved version (v4 for v1)
    python agents/final/create_agent.py --verify   # live: compare the served (pinned) version with the expected config
    python agents/final/create_agent.py --delete
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from agents.common import (create_vector_store, evidence_pdfs, load_env, load_state, model_name,  # noqa: E402
                           project_client, render_instructions, save_state)

HERE = Path(__file__).resolve().parent
INSTRUCTIONS = HERE / "instructions.md"
STATE_KEY = "final"
EXPECTED_TOOLS = ["web_search", "file_search"]


def agent_name() -> str:
    load_env()
    return os.environ.get("RESEARCH_AGENT_NAME", "contoso-research-agent")


def instructions_sha256() -> str:
    """Hash of the committed instructions template (stable; {{TODAY}} is rendered at creation time)."""
    return hashlib.sha256(INSTRUCTIONS.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def create() -> None:
    from azure.ai.projects.models import FileSearchTool, PromptAgentDefinition, WebSearchTool

    project = project_client()
    oai = project.get_openai_client()
    state = load_state()
    final = state.setdefault(STATE_KEY, {})
    if not final.get("vector_store_id"):
        final["vector_store_id"] = create_vector_store(oai, "contoso-research-agent-evidence")
        save_state(state)
    rendered = render_instructions(INSTRUCTIONS)
    version = project.agents.create_version(
        agent_name=agent_name(),
        definition=PromptAgentDefinition(
            model=model_name(), instructions=rendered,
            tools=[WebSearchTool(), FileSearchTool(vector_store_ids=[final["vector_store_id"]])]),
    )
    final["agent"] = {"name": version.name, "version": version.version}
    final["instructionsSha256"] = instructions_sha256()
    final["renderedInstructionsSha256"] = hashlib.sha256(rendered.encode("utf-8")).hexdigest()
    save_state(state)
    print(f"{version.name} v{version.version} (instructions sha256 {final['instructionsSha256'][:12]})")


def pinned_versions(details) -> list[str]:
    """Versions the agent endpoint routes traffic to (e.g. ["4"], or ["@latest"] when unpinned)."""
    d = details.as_dict() if hasattr(details, "as_dict") else dict(details)
    rules = ((d.get("agent_endpoint") or {}).get("version_selector") or {}).get("version_selection_rules") or []
    return [str(r.get("agent_version")) for r in rules if r.get("traffic_percentage", 100)]


def pin() -> None:
    """Route 100% of the agent endpoint's traffic to the saved version instead of @latest."""
    from azure.ai.projects.models import AgentEndpointConfig, FixedRatioVersionSelectionRule, VersionSelector

    final = load_state().get(STATE_KEY) or sys.exit("no final agent in local state; run create_agent.py first")
    version = str(final["agent"]["version"])
    details = project_client().agents.update_details(agent_name=agent_name(), agent_endpoint=AgentEndpointConfig(
        version_selector=VersionSelector(version_selection_rules=[
            FixedRatioVersionSelectionRule(agent_version=version, traffic_percentage=100)])))
    print(f"{agent_name()} endpoint pinned to {pinned_versions(details)}")


def verify() -> dict:
    """Live check that the version the endpoint serves matches the expected configuration. Returns findings."""
    project = project_client()
    final = load_state().get(STATE_KEY) or {}
    findings: dict = {"ok": False}
    if not final.get("agent"):
        findings["error"] = "no final agent in local state; run agents/final/create_agent.py"
        return findings
    details = project.agents.get(agent_name=agent_name())
    findings["pinnedVersions"] = pinned_versions(details)
    if findings["pinnedVersions"] == [str(final["agent"]["version"])]:
        latest = project.agents.get_version(agent_name=agent_name(), agent_version=findings["pinnedVersions"][0])
    else:
        latest = details.versions["latest"] if isinstance(details.versions, dict) else details.versions.latest
    definition = latest.definition
    d = definition.as_dict() if hasattr(definition, "as_dict") else dict(definition)
    tools = [t.get("type") for t in d.get("tools") or []]
    vs_ids = [v for t in d.get("tools") or [] if t.get("type") == "file_search" for v in t.get("vector_store_ids") or []]
    oai = project.get_openai_client()
    files = []
    for vs in vs_ids:
        for f in oai.vector_stores.files.list(vector_store_id=vs):
            files.append(oai.files.retrieve(f.id).filename)
    rendered_today = render_instructions(INSTRUCTIONS)
    findings.update({
        "name": details.name, "version": latest.version, "kind": d.get("kind"), "model": d.get("model"),
        "tools": tools, "vectorStoreFiles": sorted(files),
        "instructionsMatch": d.get("instructions") == rendered_today
                             or hashlib.sha256((d.get("instructions") or "").encode()).hexdigest()
                             == final.get("renderedInstructionsSha256"),
        "harness": any(k in d for k in ("harness", "skills", "copilot")) or d.get("kind") not in (None, "prompt"),
        "vectorStores": len(vs_ids),
        "instructionsSha256": final.get("instructionsSha256"),
    })
    expected_files = sorted(p.name for p in evidence_pdfs())
    findings["ok"] = (findings["model"] == model_name() and sorted(tools) == sorted(EXPECTED_TOOLS)
                      and len(tools) == len(EXPECTED_TOOLS) and findings["vectorStores"] == 1
                      and findings["vectorStoreFiles"] == expected_files and findings["instructionsMatch"]
                      and final.get("instructionsSha256") == instructions_sha256()
                      and not findings["harness"] and str(latest.version) == str(final["agent"]["version"])
                      and findings["pinnedVersions"] == [str(final["agent"]["version"])])
    return findings


def delete() -> None:
    project = project_client()
    state = load_state()
    final = state.get(STATE_KEY, {})
    if final.get("agent"):
        project.agents.delete(agent_name=final["agent"]["name"], force=True)
        print(f"deleted agent {final['agent']['name']}")
    if final.get("vector_store_id"):
        project.get_openai_client().vector_stores.delete(final["vector_store_id"])
        print("deleted vector store")
    state.pop(STATE_KEY, None)
    save_state(state)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--verify", action="store_true")
    group.add_argument("--pin", action="store_true", help="route the agent endpoint to the saved version only")
    group.add_argument("--delete", action="store_true")
    args = parser.parse_args()
    if args.verify:
        result = verify()
        print(json.dumps({k: v for k, v in result.items()}, indent=2))
        sys.exit(0 if result["ok"] else 1)
    if args.pin:
        pin()
    else:
        delete() if args.delete else create()
