"""Architecture B - Foundry prompt agent + Microsoft Copilot harness + Web Search + Research Skill + File Search.

Status: evaluated in the Phase 1 bake-off, not selected for the primary v1 demo; kept as a potential future variant.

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

Usage:
    python agents/harness/create_agent.py
    python agents/harness/create_agent.py --delete
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from agents.common import (ROOT, create_vector_store, load_env, load_state, model_name,  # noqa: E402
                           project_client, render_instructions, save_state)

HERE = Path(__file__).resolve().parent
ARCH = "harness"
SKILL_PATH = ROOT / "skills" / "research" / "SKILL.md"


def agent_names() -> dict[str, str]:
    load_env()
    base = os.environ.get("RESEARCH_HARNESS_AGENT_NAME", "contoso-research-harness")
    return {"main": base, "nofile": f"{base}-nofile", "noweb": f"{base}-noweb"}


def skill_name() -> str:
    load_env()
    return os.environ.get("RESEARCH_SKILL_NAME", "strategy-research")


def upload_skill(project) -> dict:
    skill = project.beta.skills.create_from_files(skill_name(), {"files": [("SKILL.md", SKILL_PATH.read_bytes())]})
    return {"name": skill.name, "version": skill.version}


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
    from azure.ai.projects.models import MicrosoftCopilotHarness, PromptAgentDefinition, SkillReference

    project = project_client()
    oai = project.get_openai_client()
    state = load_state()
    arch_state = state.setdefault(ARCH, {})
    if not arch_state.get("vector_store_id"):
        arch_state["vector_store_id"] = create_vector_store(oai, "contoso-research-harness-evidence")
        save_state(state)
    arch_state["skill"] = upload_skill(project)
    print(f"skill: {arch_state['skill']['name']} v{arch_state['skill']['version']}")
    instructions = render_instructions(HERE / "instructions.md")
    agents = arch_state.setdefault("agents", {})
    for variant, name in agent_names().items():
        version = project.agents.create_version(
            agent_name=name,
            definition=PromptAgentDefinition(
                model=model_name(),
                instructions=instructions,
                harness=MicrosoftCopilotHarness(),
                tools=tools_for(variant, arch_state["vector_store_id"]),
                skills=[SkillReference(name=arch_state["skill"]["name"], version=arch_state["skill"]["version"])],
            ),
        )
        agents[variant] = {"name": version.name, "version": version.version}
        print(f"{variant}: {version.name} v{version.version}")
    save_state(state)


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
    state.pop(ARCH, None)
    save_state(state)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--delete", action="store_true")
    delete() if parser.parse_args().delete else create()
