"""Architecture A - basic Foundry prompt agent + Web Search + File Search.

Creates (or re-versions) the saved prompt agent and its ablation variants:

    contoso-research-basic          Web Search + File Search      (hero runs)
    contoso-research-basic-nofile   Web Search only               (internal-evidence ablation)
    contoso-research-basic-noweb    File Search only              (web-evidence ablation)

All variants share exactly the same instructions (agents/basic/instructions.md) and model.
The vector store holds the byte-identical internal evidence PDFs. IDs are written to the
git-ignored .foundry-state.json.

Usage:
    python agents/basic/create_agent.py
    python agents/basic/create_agent.py --delete
"""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from agents.common import (create_vector_store, load_env, load_state, model_name,  # noqa: E402
                           project_client, render_instructions, save_state)

HERE = Path(__file__).resolve().parent
ARCH = "basic"


def agent_names() -> dict[str, str]:
    load_env()
    base = os.environ.get("RESEARCH_BASIC_AGENT_NAME", "contoso-research-basic")
    return {"main": base, "nofile": f"{base}-nofile", "noweb": f"{base}-noweb"}


def tools_for(variant: str, vector_store_id: str) -> list:
    from azure.ai.projects.models import FileSearchTool, WebSearchTool

    tools = []
    if variant != "noweb":
        tools.append(WebSearchTool())
    if variant != "nofile":
        tools.append(FileSearchTool(vector_store_ids=[vector_store_id]))
    return tools


def create() -> None:
    from azure.ai.projects.models import PromptAgentDefinition

    project = project_client()
    oai = project.get_openai_client()
    state = load_state()
    arch_state = state.setdefault(ARCH, {})
    if not arch_state.get("vector_store_id"):
        arch_state["vector_store_id"] = create_vector_store(oai, "contoso-research-basic-evidence")
        save_state(state)
    instructions = render_instructions(HERE / "instructions.md")
    agents = arch_state.setdefault("agents", {})
    for variant, name in agent_names().items():
        version = project.agents.create_version(
            agent_name=name,
            definition=PromptAgentDefinition(model=model_name(), instructions=instructions,
                                             tools=tools_for(variant, arch_state["vector_store_id"])),
        )
        agents[variant] = {"name": version.name, "version": version.version}
        print(f"{variant}: {version.name} v{version.version}")
    save_state(state)


def delete() -> None:
    project = project_client()
    state = load_state()
    arch_state = state.get(ARCH, {})
    for variant, info in arch_state.get("agents", {}).items():
        try:
            project.agents.delete(agent_name=info["name"], force=True)
            print(f"deleted agent {info['name']}")
        except Exception as exc:  # noqa: BLE001 - best-effort cleanup
            print(f"could not delete {info['name']}: {exc}")
    if arch_state.get("vector_store_id"):
        project.get_openai_client().vector_stores.delete(arch_state["vector_store_id"])
        print("deleted vector store")
    state.pop(ARCH, None)
    save_state(state)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--delete", action="store_true")
    delete() if parser.parse_args().delete else create()
