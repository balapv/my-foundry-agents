"""Architecture B - Foundry prompt agent + Microsoft Copilot harness + Web Search + Research Skill + File Search.

Status: evaluated in the Phase 1 bake-off, not selected for the primary v1 demo; kept as a potential future variant.
Promotion pass: `--candidate` creates the harness recording candidate (a new version of the main harness agent
only) with the v2 instructions, the v2 Research Skill and its own vector store built from the current six
approved internal PDFs. Frozen Architecture A (contoso-research-agent) is never touched by this script.

What this architecture requires beyond Architecture A (kept visible on purpose):

1. Upload the generic Research Skill (skills/research/SKILL.md) as a Foundry skill version.
2. Attach `harness=MicrosoftCopilotHarness()` to the prompt agent definition.
3. Reference the skill with `SkillReference(name, version)`.
4. Configure the Copilot toolset. All Copilot built-in tools (filesystem read/write, shell,
   web fetch, subagents) are disabled so B is compared on the same evidence surfaces as A:
   Foundry Web Search + Foundry File Search. The harness itself (planning loop, skill loading,
   conversation workspace) is what is being evaluated.
5. Accept harness constraints: a conversation is required, no temperature/top_p/tool_choice,
   no previous_response_id, no store=false.

Variants (identical instructions, model, skill):
    contoso-research-harness          Web Search + File Search
    contoso-research-harness-nofile   Web Search only     (internal-evidence ablation)
    contoso-research-harness-noweb    File Search only    (web-evidence ablation)

The Phase 1 variants (v1) use the Phase 1 vector store, which predates the Phase 2 evidence correction;
they are kept only as bake-off history. The candidate never reuses that store.

Usage:
    python agents/harness/create_agent.py               # Phase 1 bake-off variants (history)
    python agents/harness/create_agent.py --candidate   # promotion candidate: new version of the main agent only
    python agents/harness/create_agent.py --pin         # route the main harness endpoint to the candidate version
    python agents/harness/create_agent.py --verify      # live: served version matches the candidate configuration
    python agents/harness/create_agent.py --delete
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from agents.common import (ROOT, create_vector_store, evidence_pdfs, load_env, load_state,  # noqa: E402
                           model_name, project_client, render_instructions, save_state)

HERE = Path(__file__).resolve().parent
ARCH = "harness"
CANDIDATE = "candidate"
INSTRUCTIONS = HERE / "instructions.md"
SKILL_PATH = ROOT / "skills" / "research" / "SKILL.md"
MANIFEST = HERE / "candidate.json"
HARNESS_TYPE = "microsoft_copilot_preview"
EXPECTED_TOOLS = ["web_search", "file_search", "microsoft_copilot_toolset_preview"]


def candidate_manifest() -> dict:
    """Committed identity of the recording candidate (no runtime IDs)."""
    return json.loads(MANIFEST.read_text(encoding="utf-8"))


def _sha256(path: Path) -> str:
    """Hash of a committed text file with LF line endings (stable across checkouts)."""
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def instructions_sha256() -> str:
    return _sha256(INSTRUCTIONS)


def skill_sha256() -> str:
    return _sha256(SKILL_PATH)


def agent_names() -> dict[str, str]:
    load_env()
    base = os.environ.get("RESEARCH_HARNESS_AGENT_NAME", "contoso-research-harness")
    return {"main": base, "nofile": f"{base}-nofile", "noweb": f"{base}-noweb"}


def skill_name() -> str:
    load_env()
    return os.environ.get("RESEARCH_SKILL_NAME", "strategy-research")


def upload_skill(project) -> dict:
    content = SKILL_PATH.read_bytes().replace(b"\r\n", b"\n")
    skill = project.beta.skills.create_from_files(skill_name(), {"files": [("SKILL.md", content)]})
    return {"name": skill.name, "version": skill.version}


def definition(vector_store_id: str, skill: dict, variant: str = "main"):
    from azure.ai.projects.models import MicrosoftCopilotHarness, PromptAgentDefinition, SkillReference

    return PromptAgentDefinition(
        model=model_name(),
        instructions=render_instructions(INSTRUCTIONS),
        harness=MicrosoftCopilotHarness(),
        tools=tools_for(variant, vector_store_id),
        skills=[SkillReference(name=skill["name"], version=skill["version"])],
    )


def tools_for(variant: str, vector_store_id: str) -> list:
    from azure.ai.projects.models import (FileSearchTool, MicrosoftCopilotToolsetDefaultConfig,
                                          MicrosoftCopilotToolsetPreview, WebSearchTool)

    tools = []
    if variant != "noweb":
        tools.append(WebSearchTool())
    if variant != "nofile":
        tools.append(FileSearchTool(vector_store_ids=[vector_store_id]))
    tools.append(MicrosoftCopilotToolsetPreview(default_config=MicrosoftCopilotToolsetDefaultConfig(enabled=False)))
    return tools


def create() -> None:
    project = project_client()
    oai = project.get_openai_client()
    state = load_state()
    arch_state = state.setdefault(ARCH, {})
    if not arch_state.get("vector_store_id"):
        arch_state["vector_store_id"] = create_vector_store(oai, "contoso-research-harness-evidence")
        save_state(state)
    arch_state["skill"] = upload_skill(project)
    print(f"skill: {arch_state['skill']['name']} v{arch_state['skill']['version']}")
    agents = arch_state.setdefault("agents", {})
    for variant, name in agent_names().items():
        version = project.agents.create_version(
            agent_name=name, definition=definition(arch_state["vector_store_id"], arch_state["skill"], variant))
        agents[variant] = {"name": version.name, "version": version.version}
        print(f"{variant}: {version.name} v{version.version}")
    save_state(state)


def create_candidate() -> None:
    """New version of the main harness agent only, with its own vector store of the current approved PDFs."""
    project = project_client()
    oai = project.get_openai_client()
    state = load_state()
    cand = state.setdefault(ARCH, {}).setdefault(CANDIDATE, {})
    if not cand.get("vector_store_id"):
        cand["vector_store_id"] = create_vector_store(oai, "contoso-research-harness-candidate-evidence")
        save_state(state)
    cand["skill"] = upload_skill(project)
    cand["skillSha256"] = skill_sha256()
    version = project.agents.create_version(
        agent_name=agent_names()["main"], definition=definition(cand["vector_store_id"], cand["skill"]))
    cand["agent"] = {"name": version.name, "version": version.version}
    cand["instructionsSha256"] = instructions_sha256()
    cand["renderedInstructionsSha256"] = hashlib.sha256(render_instructions(INSTRUCTIONS).encode()).hexdigest()
    save_state(state)
    print(f"{version.name} v{version.version}; skill {cand['skill']['name']} v{cand['skill']['version']} "
          f"(skill sha256 {cand['skillSha256'][:12]}, instructions sha256 {cand['instructionsSha256'][:12]})")


def pinned_versions(details) -> list[str]:
    d = details.as_dict() if hasattr(details, "as_dict") else dict(details)
    rules = ((d.get("agent_endpoint") or {}).get("version_selector") or {}).get("version_selection_rules") or []
    return [str(r.get("agent_version")) for r in rules if r.get("traffic_percentage", 100)]


def pin() -> None:
    """Route 100% of the main harness endpoint to the candidate version instead of @latest."""
    from azure.ai.projects.models import AgentEndpointConfig, FixedRatioVersionSelectionRule, VersionSelector

    cand = (load_state().get(ARCH) or {}).get(CANDIDATE) or sys.exit("no candidate in local state; run --candidate")
    name, version = cand["agent"]["name"], str(cand["agent"]["version"])
    details = project_client().agents.update_details(agent_name=name, agent_endpoint=AgentEndpointConfig(
        version_selector=VersionSelector(version_selection_rules=[
            FixedRatioVersionSelectionRule(agent_version=version, traffic_percentage=100)])))
    print(f"{name} endpoint pinned to {pinned_versions(details)}")


def check_definition(d: dict, expected_skill: dict) -> dict:
    """Offline-testable comparison of a served agent definition with the candidate configuration."""
    tools = d.get("tools") or []
    types = [t.get("type") for t in tools]
    toolset = next((t for t in tools if t.get("type") == "microsoft_copilot_toolset_preview"), {})
    builtins_disabled = (toolset.get("default_config") or {}).get("enabled") is False
    return {
        "kind": d.get("kind"), "model": d.get("model"),
        "harnessType": (d.get("harness") or {}).get("type"),
        "skills": d.get("skills") or [], "tools": types, "copilotBuiltinsDisabled": builtins_disabled,
        "ok_definition": (d.get("kind") == "prompt" and d.get("model") == model_name()
                          and (d.get("harness") or {}).get("type") == HARNESS_TYPE
                          and d.get("skills") == [expected_skill] and types == EXPECTED_TOOLS and builtins_disabled),
    }


def verify() -> dict:
    """Live check that the served main-harness version is the candidate: harness, skill, tools, corpus, hashes."""
    project = project_client()
    cand = (load_state().get(ARCH) or {}).get(CANDIDATE) or {}
    findings: dict = {"ok": False}
    if not cand.get("agent"):
        findings["error"] = "no harness candidate in local state; run agents/harness/create_agent.py --candidate"
        return findings
    name, version = cand["agent"]["name"], str(cand["agent"]["version"])
    details = project.agents.get(agent_name=name)
    findings["pinnedVersions"] = pinned_versions(details)
    served = project.agents.get_version(agent_name=name, agent_version=version)
    d = served.definition.as_dict() if hasattr(served.definition, "as_dict") else dict(served.definition)
    findings.update({"name": name, "version": str(served.version)})
    findings.update(check_definition(d, {"name": cand["skill"]["name"], "version": str(cand["skill"]["version"])}))

    skill = project.beta.skills.get_version(cand["skill"]["name"], str(cand["skill"]["version"]))
    findings["skillName"], findings["skillVersion"] = skill.name, str(skill.version)
    oai = project.get_openai_client()
    vs_ids = [v for t in d.get("tools") or [] if t.get("type") == "file_search" for v in t.get("vector_store_ids") or []]
    files = {}
    for vs in vs_ids:
        for f in oai.vector_stores.files.list(vector_store_id=vs):
            meta = oai.files.retrieve(f.id)
            files[meta.filename] = meta.bytes
    local = {p.name: p.stat().st_size for p in evidence_pdfs()}
    findings["vectorStores"] = len(vs_ids)
    findings["vectorStoreFiles"] = sorted(files)
    findings["vectorStoreMatchesApprovedPdfs"] = files == local
    findings["usesCandidateVectorStore"] = vs_ids == [cand.get("vector_store_id")]
    findings["instructionsMatch"] = (
        d.get("instructions") == render_instructions(INSTRUCTIONS)
        or hashlib.sha256((d.get("instructions") or "").encode()).hexdigest() == cand.get("renderedInstructionsSha256"))
    findings["instructionsSha256"] = instructions_sha256()
    findings["skillSha256"] = skill_sha256()
    findings["hashesCurrent"] = (cand.get("instructionsSha256") == instructions_sha256()
                                 and cand.get("skillSha256") == skill_sha256())
    manifest = candidate_manifest()
    findings["matchesCommittedManifest"] = (
        name == manifest["agent"] and version == manifest["version"] and d.get("model") == manifest["model"]
        and findings["skills"] == [manifest["skill"]] and manifest["instructionsSha256"] == instructions_sha256()
        and manifest["skillSha256"] == skill_sha256())
    findings["ok"] = (findings.pop("ok_definition") and findings["skillName"] == skill_name()
                      and findings["vectorStores"] == 1 and findings["usesCandidateVectorStore"]
                      and findings["vectorStoreMatchesApprovedPdfs"] and findings["instructionsMatch"]
                      and findings["hashesCurrent"] and findings["matchesCommittedManifest"]
                      and findings["pinnedVersions"] == [version])
    return findings


def delete() -> None:
    project = project_client()
    state = load_state()
    arch_state = state.get(ARCH, {})
    for info in arch_state.get("agents", {}).values():
        try:
            project.agents.delete(agent_name=info["name"], force=True)
            print(f"deleted agent {info['name']}")
        except Exception as exc:  # noqa: BLE001 - best-effort cleanup
            print(f"could not delete {info['name']}: {exc}")
    if arch_state.get("skill"):
        try:
            project.beta.skills.delete(arch_state["skill"]["name"])
            print("deleted skill")
        except Exception as exc:  # noqa: BLE001
            print(f"could not delete skill: {exc}")
    if arch_state.get("vector_store_id"):
        project.get_openai_client().vector_stores.delete(arch_state["vector_store_id"])
        print("deleted vector store")
    if (arch_state.get(CANDIDATE) or {}).get("vector_store_id"):
        project.get_openai_client().vector_stores.delete(arch_state[CANDIDATE]["vector_store_id"])
        print("deleted candidate vector store")
    state.pop(ARCH, None)
    save_state(state)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--candidate", action="store_true", help="create the promotion candidate (main agent only)")
    group.add_argument("--pin", action="store_true", help="route the main harness endpoint to the candidate")
    group.add_argument("--verify", action="store_true", help="live check of the served candidate")
    group.add_argument("--delete", action="store_true")
    args = parser.parse_args()
    if args.verify:
        result = verify()
        print(json.dumps(result, indent=2))
        sys.exit(0 if result["ok"] else 1)
    elif args.candidate:
        create_candidate()
    elif args.pin:
        pin()
    elif args.delete:
        delete()
    else:
        create()
