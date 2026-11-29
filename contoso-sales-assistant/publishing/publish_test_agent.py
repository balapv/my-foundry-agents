"""Create, pin, publish, inspect and delete the TEMPORARY publishing-test agent.

Usage (from contoso-sales-assistant/):
    python publishing/publish_test_agent.py --create     # vector store + note + agent version, then pin it
    python publishing/publish_test_agent.py --create --build-marker 2 --no-pin   # new version, pin unchanged
    python publishing/publish_test_agent.py --pin [N]    # route 100% of endpoint traffic to version N (default: state)
    python publishing/publish_test_agent.py --package    # download the generated Teams app package (inspection only)
    python publishing/publish_test_agent.py --publish    # Microsoft 365 publish, Shared scope ("Just you")
    python publishing/publish_test_agent.py --status     # non-sensitive endpoint summary
    python publishing/publish_test_agent.py --delete     # remove ONLY the resources recorded in .publish-state.json

The agent is contoso-sales-publish-test. It is not the final Sales Assistant and does not know the
hero scenario. Delete never touches any other agent, vector store or file.
"""

from __future__ import annotations

import argparse
import json
import sys
import zipfile
from datetime import datetime, timezone

from common import (
    METADATA_FILE,
    PUBLISHING_DIR,
    TEST_NOTE,
    ConfigurationError,
    RestError,
    agent_definition,
    configure_console,
    endpoint_summary,
    load_settings,
    load_state,
    project_client,
    rest,
    save_state,
)

RUNTIME_DIR = PUBLISHING_DIR / ".runtime"
METADATA = {"purpose": "phase1-publish-feasibility", "demo": "contoso-sales-assistant", "temporary": "true"}


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def create(settings: dict[str, str], build_marker: str | None = None) -> dict:
    state = load_state()
    name = settings["PUBLISH_TEST_AGENT_NAME"]
    project = project_client(settings)
    oai = project.get_openai_client()
    if not state.get("vectorStoreId"):
        store = oai.vector_stores.create(name=f"{name}-kb", metadata=METADATA)
        state["vectorStoreId"] = store.id
        save_state(state)
        with TEST_NOTE.open("rb") as handle:
            uploaded = oai.vector_stores.files.upload_and_poll(vector_store_id=store.id, file=handle)
        state["fileId"] = uploaded.id
        state["fileStatus"] = uploaded.status
        save_state(state)
        print(f"Vector store created; test note indexed ({uploaded.status}).")
    version = project.agents.create_version(
        agent_name=name,
        definition=agent_definition(settings["FOUNDRY_MODEL_DEPLOYMENT_NAME"], state["vectorStoreId"],
                                    settings["TOOLS_API_BASE_URL"], build_marker),
        description="Temporary Phase 1 publishing feasibility agent (synthetic data).",
        metadata=METADATA,
    )
    state.setdefault("versions", {})[str(version.version)] = {"createdAt": now(), "buildMarker": build_marker}
    state.update({"agentName": name, "agentVersion": str(version.version), "createdAt": now(),
                  "model": settings["FOUNDRY_MODEL_DEPLOYMENT_NAME"]})
    save_state(state)
    print(f"Agent {name} version {version.version} created.")
    return state


def pin(settings: dict[str, str], version: str) -> dict:
    name = settings["PUBLISH_TEST_AGENT_NAME"]
    body = {"agent_endpoint": {"version_selector": {"version_selection_rules": [
        {"type": "FixedRatio", "agent_version": str(version), "traffic_percentage": 100}]}}}
    rest(settings, "PATCH", f"agents/{name}", body, content_type="application/merge-patch+json")
    state = load_state()
    state["pinnedVersion"] = str(version)
    save_state(state)
    print(f"Endpoint traffic pinned to version {version}.")
    return status(settings)


def publish_body() -> dict:
    return json.loads(METADATA_FILE.read_text(encoding="utf-8"))["publishTest"]


def package(settings: dict[str, str]) -> None:
    name = settings["PUBLISH_TEST_AGENT_NAME"]
    payload = rest(settings, "POST", f"agents/{name}/microsoft365/zip", publish_body(), raw=True)
    RUNTIME_DIR.mkdir(exist_ok=True)
    target = RUNTIME_DIR / "appPackage.zip"
    target.write_bytes(payload)
    with zipfile.ZipFile(target) as archive:
        manifest = json.loads(archive.read("manifest.json"))
        print("Package files:", ", ".join(archive.namelist()))
    print(json.dumps({k: manifest.get(k) for k in ("manifestVersion", "version", "name", "description",
                                                   "developer", "copilotAgents", "bots", "validDomains")},
                     indent=2)[:3000])


def publish(settings: dict[str, str]) -> None:
    name = settings["PUBLISH_TEST_AGENT_NAME"]
    body = publish_body()
    result = rest(settings, "POST", f"agents/{name}/microsoft365/publish", body)
    state = load_state()
    state["publish"] = {"at": now(), "scope": body["publishScope"], "appVersion": body["appVersion"],
                        "displayName": body["agentDisplayName"], "result": result}
    save_state(state)
    print("Publish response:", json.dumps(result, indent=2))


def status(settings: dict[str, str]) -> dict:
    agent = rest(settings, "GET", f"agents/{settings['PUBLISH_TEST_AGENT_NAME']}")
    summary = endpoint_summary(agent)
    print(json.dumps(summary, indent=2))
    return summary


def delete(settings: dict[str, str]) -> None:
    state = load_state()
    name = settings["PUBLISH_TEST_AGENT_NAME"]
    if state.get("agentName") not in (None, name) or not name.endswith("-publish-test"):
        raise ConfigurationError("Refusing to delete: the agent name is not the temporary publishing-test agent.")
    project = project_client(settings)
    oai = project.get_openai_client()
    if state.get("agentName"):
        try:
            project.agents.delete(agent_name=name)
            print(f"Deleted agent {name} (all versions).")
        except Exception as exc:  # noqa: BLE001 - report and continue with the other temporary resources
            print(f"Agent delete: {exc}")
    if state.get("vectorStoreId"):
        try:
            oai.vector_stores.delete(state["vectorStoreId"])
            print("Deleted temporary vector store.")
        except Exception as exc:  # noqa: BLE001
            print(f"Vector store delete: {exc}")
    if state.get("fileId"):
        try:
            oai.files.delete(state["fileId"])
            print("Deleted temporary test note file.")
        except Exception as exc:  # noqa: BLE001
            print(f"File delete: {exc}")
    state["deletedAt"] = now()
    save_state(state)


def main() -> int:
    configure_console()
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--create", action="store_true")
    group.add_argument("--pin", nargs="?", const="", metavar="VERSION")
    group.add_argument("--package", action="store_true")
    group.add_argument("--publish", action="store_true")
    group.add_argument("--status", action="store_true")
    group.add_argument("--delete", action="store_true")
    parser.add_argument("--build-marker", default=None,
                        help="With --create: make the identity answer name this build (version-routing check).")
    parser.add_argument("--no-pin", action="store_true", help="With --create: leave the existing pin unchanged.")
    args = parser.parse_args()
    try:
        settings = load_settings(require_tools_url=bool(args.create))
        if args.create:
            state = create(settings, args.build_marker)
            if args.no_pin:
                status(settings)
            else:
                pin(settings, state["agentVersion"])
        elif args.pin is not None:
            pin(settings, args.pin or load_state()["agentVersion"])
        elif args.package:
            package(settings)
        elif args.publish:
            publish(settings)
        elif args.status:
            status(settings)
        elif args.delete:
            delete(settings)
    except (ConfigurationError, RestError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
