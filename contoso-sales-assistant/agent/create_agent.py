"""Create (or update) the Contoso Sales Assistant prompt agent in Microsoft Foundry.

Usage (from contoso-sales-assistant/):
    python agent/create_agent.py --dry-run          # print the definition; no Azure calls
    python agent/create_agent.py                    # stores + new agent version, then pin the endpoint to it
    python agent/create_agent.py --no-pin           # new version, endpoint pin unchanged
    python agent/create_agent.py --pin 3            # route 100% of endpoint traffic to version 3 (then retire
                                                    # stores of earlier layouts that version 3 no longer uses)
    python agent/create_agent.py --status           # non-sensitive endpoint summary (protocols, auth, pin)
    python agent/create_agent.py --variant no-guidance  # evaluation-only variant agent (see common.VARIANTS)
    python agent/create_agent.py --delete-variants  # delete evaluation variant agents
    python agent/create_agent.py --delete           # delete the agent, its variants and recorded stores/files

Knowledge layout (Foundry allows at most one vector store per agent):
  guidance store  File Search over the five reusable Contoso seller-guidance PDFs in knowledge/ (nothing else)
  opportunity evidence  never uploaded to a vector store. The Sales Operations API serves the documents filed
                  against an opportunity (get_opportunity_evidence), so a conversation only ever sees the
                  evidence of the opportunity it asks about.
The guidance store is reused while its files' hashes are unchanged, otherwise it is replaced. Stores recorded
by earlier layouts (RETIRED_STORE_KINDS) are deleted once a final version without them is pinned.
"""

from __future__ import annotations

import argparse
import io
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


# Phase 2 attached a second, opportunity-evidence store. It is no longer created; see the module docstring.
RETIRED_STORE_KINDS = ("evidence",)


def store_files(kind: str) -> list[tuple[str, bytes]]:
    """[(upload name, bytes)] for the guidance store. Only the approved seller-guidance PDFs can be returned."""
    if kind == "guidance":
        return [(p.name, p.read_bytes()) for p in common.knowledge_paths()]
    raise ValueError(kind)


def delete_store(oai, record: dict) -> None:
    for file_id in record.get("fileIds", []):
        try:
            oai.files.delete(file_id)
        except Exception:
            pass
    try:
        oai.vector_stores.delete(record["id"])
    except Exception:
        pass


def ensure_store(oai, state: dict, kind: str, name: str) -> str:
    files = store_files(kind)
    signature = {upload: common.sha256(data) for upload, data in files}
    existing = state["vectorStores"].get(kind)
    if existing and existing.get("files") == signature:
        try:
            if oai.vector_stores.retrieve(existing["id"]).status == "completed":
                print(f"Reusing {kind} vector store ({len(files)} files, unchanged).")
                return existing["id"]
        except Exception as exc:
            print(f"Recorded {kind} store unavailable ({type(exc).__name__}); creating a new one.")
    if existing:
        delete_store(oai, existing)
        print(f"Replaced previous {kind} vector store.")
    store = oai.vector_stores.create(name=name, metadata={"demo": "contoso-sales-assistant", "content": kind})
    record = {"id": store.id, "name": name, "files": signature, "fileIds": [], "createdAt": now()}
    state["vectorStores"][kind] = record
    common.save_state(state)
    for upload, data in files:
        uploaded = oai.files.create(file=(upload, io.BytesIO(data)), purpose="assistants")
        record["fileIds"].append(uploaded.id)
        common.save_state(state)
        result = oai.vector_stores.files.create_and_poll(vector_store_id=store.id, file_id=uploaded.id)
        if result.status != "completed":
            raise RuntimeError(f"Indexing {upload} ended with status {result.status}: {result.last_error}")
        print(f"Indexed {upload} into the {kind} store")
    return store.id


def version_metadata(instructions: str, state: dict, variant: str | None) -> dict[str, str]:
    stores = state["vectorStores"]
    return {
        "demo": "contoso-sales-assistant",
        "instructions_sha256": common.sha256(instructions.encode("utf-8"))[:16],
        "guidance_sha256": common.sha256(json.dumps(stores.get("guidance", {}).get("files"), sort_keys=True).encode())[:16],
        "openapi_sha256": common.sha256(common.OPENAPI_FILE.read_bytes().replace(b"\r\n", b"\n"))[:16],
        "variant": variant or "final",
    }


def retire_stores(oai, state: dict, pinned_definition: dict | None = None) -> None:
    """Delete stores from earlier layouts after the endpoint is pinned to a version that no longer uses them.

    pinned_definition (the pinned version as returned by Foundry) is checked first: a store the pinned version
    still references is never deleted.
    """
    for kind in RETIRED_STORE_KINDS:
        record = state["vectorStores"].get(kind)
        if record and pinned_definition is not None and record["id"] in json.dumps(pinned_definition):
            print(f"The pinned version still uses the {kind} vector store; it was kept.")
            continue
        record = state["vectorStores"].pop(kind, None)
        if record:
            delete_store(oai, record)
            common.save_state(state)
            print(f"Deleted the retired {kind} vector store and its files.")


def pin(settings: dict, name: str, version: str) -> None:
    common.rest(settings, "PATCH", f"agents/{name}", common.pin_body(version), content_type="application/merge-patch+json")
    print(f"Endpoint of {name} pinned to version {version} (100%).")


def delete_agent(project, oai, state: dict, name: str) -> None:
    try:
        project.agents.delete(agent_name=name)
        print(f"Deleted agent {name}.")
    except Exception as exc:
        print(f"Agent {name} not deleted: {type(exc).__name__}")
    state["agents"].pop(name, None)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--dry-run", action="store_true", help="Print the definition without calling Azure.")
    parser.add_argument("--no-pin", action="store_true", help="Create a version without moving the endpoint pin.")
    parser.add_argument("--pin", metavar="VERSION", help="Pin the endpoint to an existing version and exit.")
    parser.add_argument("--status", action="store_true", help="Print the non-sensitive endpoint summary.")
    parser.add_argument("--variant", choices=sorted(common.VARIANTS), help="Create an evaluation-only variant agent.")
    parser.add_argument("--delete-variants", action="store_true", help="Delete evaluation variant agents.")
    parser.add_argument("--delete", action="store_true", help="Delete the agent, its variants and recorded stores/files.")
    return parser.parse_args(argv)


def variant_name(config: dict, variant: str) -> str:
    return f"{config['evaluationVariantPrefix']}-{variant}"


def create(project, oai, settings: dict, config: dict, state: dict, variant: str | None) -> tuple[str, str]:
    instructions = common.read_instructions()
    guidance_id = ensure_store(oai, state, "guidance", config["guidanceVectorStoreName"])
    common.save_state(state)
    name = variant_name(config, variant) if variant else config["agentName"]
    definition = common.agent_definition(settings["MODEL"], instructions, settings["TOOLS_API_BASE_URL"],
                                         [guidance_id], config, variant)
    description = config["description"] + (f" Evaluation variant: {common.VARIANTS[variant]}" if variant else "")
    version = project.agents.create_version(agent_name=name, definition=definition, description=description,
                                            metadata=version_metadata(instructions, state, variant))
    state["agents"][name] = {"version": str(version.version), "model": settings["MODEL"], "variant": variant,
                             "createdAt": now(), **version_metadata(instructions, state, variant)}
    common.save_state(state)
    tools = "OpenAPI only" if variant == "no-guidance" else "File Search (guidance store) and OpenAPI"
    print(f"Created {name} version {version.version} on {settings['MODEL']} with {tools}.")
    return name, str(version.version)


def main(argv: list[str] | None = None) -> int:
    common.configure_console()
    args = parse_args(argv)
    config = common.load_config()

    if args.dry_run:
        instructions = common.read_instructions()
        tools = common.tool_dicts("https://<sales-operations-api>", ["<guidance-store-id>"],
                                  config, args.variant)
        for tool in tools:
            if tool["type"] == "openapi":
                tool["openapi"]["spec"] = {"operations": sorted(
                    op["operationId"] for item in tool["openapi"]["spec"]["paths"].values() for op in item.values()),
                    "servers": tool["openapi"]["spec"]["servers"]}
        print(json.dumps({
            "name": variant_name(config, args.variant) if args.variant else config["agentName"],
            "displayName": config["displayName"],
            "model": f"<{config['modelSetting']}>",
            "instructionsSha256": common.sha256(instructions.encode("utf-8"))[:16],
            "guidanceFiles": [p.name for p in common.knowledge_paths()],
            "opportunityEvidence": "Sales Operations API: get_opportunity_evidence (no vector store)",
            "tools": tools,
        }, indent=2))
        return 0

    try:
        settings = common.load_settings(require_tools_url=not (args.delete or args.delete_variants or args.status or args.pin))
    except common.ConfigurationError as exc:
        print(exc, file=sys.stderr)
        return 2
    name = config["agentName"]

    if args.status:
        print(json.dumps(common.endpoint_summary(common.rest(settings, "GET", f"agents/{name}")), indent=2))
        return 0
    if args.pin:
        pin(settings, name, args.pin)
        pinned = common.rest(settings, "GET", f"agents/{name}/versions/{args.pin}")
        state = common.load_state()
        if any(kind in state["vectorStores"] for kind in RETIRED_STORE_KINDS):
            retire_stores(common.project_client(settings).get_openai_client(), state, pinned)
        return 0

    project = common.project_client(settings)
    oai = project.get_openai_client()
    state = common.load_state()

    if args.delete or args.delete_variants:
        for variant in common.VARIANTS:
            if variant_name(config, variant) in state["agents"] or args.delete:
                delete_agent(project, oai, state, variant_name(config, variant))
        if args.delete:
            delete_agent(project, oai, state, name)
            for kind in list(state["vectorStores"]):
                delete_store(oai, state["vectorStores"].pop(kind))
                print(f"Deleted {kind} vector store and its files.")
        common.save_state(state)
        return 0

    created_name, version = create(project, oai, settings, config, state, args.variant)
    if not args.variant and not args.no_pin:
        pin(settings, created_name, version)
        state["agents"][created_name]["pinnedVersion"] = version
        common.save_state(state)
        retire_stores(oai, state)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
