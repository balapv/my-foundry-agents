"""Phase 3: publish the validated Contoso Sales Assistant to Microsoft Copilot and Microsoft Teams.

Uses the Foundry direct Microsoft 365 publishing mechanism proven by the Phase 1 spike. It publishes
the EXISTING agent endpoint; it never creates, edits, re-pins or deletes an agent version, vector
store or file.

Usage (from contoso-sales-assistant/):
  .venv\\Scripts\\python.exe publishing\\publish_final_agent.py --baseline   # record the validated candidate
  .venv\\Scripts\\python.exe publishing\\publish_final_agent.py --package    # generate + inspect the app package
  .venv\\Scripts\\python.exe publishing\\publish_final_agent.py --publish    # Microsoft 365 publish, Shared scope
  .venv\\Scripts\\python.exe publishing\\publish_final_agent.py --status     # non-sensitive endpoint summary

--baseline records non-secret facts about the validated candidate (pinned version, version list,
model, instructions hash, tool shape). --package and --publish refuse to run unless the live agent
still matches that baseline. Generating the package enables the Activity protocol and the
BotServiceRbac authorization scheme on the endpoint; the version pin is unchanged. Publishing uses the
narrow "Just you" (Shared) scope from publishing/final-agent-metadata.json.

Local state (git-ignored): publishing/.final-publish-state.json and publishing/.runtime/. The
generated package and publish response contain tenant-specific IDs, so this script prints only
non-sensitive manifest fields and whether the bot, SSO and custom-engine-agent IDs agree.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
import zipfile
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "publishing"))
sys.path.insert(0, str(ROOT / "agent"))  # agent/common.py must win over the Phase 1 spike's publishing/common.py

import common  # noqa: E402  (agent/common.py)
from check_final_readiness import check_endpoint, check_metadata, load_metadata  # noqa: E402

FINAL_AGENT_NAME = "contoso-sales-assistant"
STATE_FILE = ROOT / "publishing" / ".final-publish-state.json"
PACKAGE_FILE = ROOT / "publishing" / ".runtime" / "finalAppPackage.zip"


def now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def load_state() -> dict:
    return json.loads(STATE_FILE.read_text(encoding="utf-8")) if STATE_FILE.exists() else {}


def save_state(state: dict) -> None:
    STATE_FILE.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")


def fingerprint(value: str | None) -> str | None:
    """A short one-way fingerprint so bindings can be compared later without storing raw IDs in output."""
    return hashlib.sha256(value.encode("utf-8")).hexdigest()[:12] if value else None


def agent_name() -> str:
    name = common.load_config()["agentName"]
    if name != FINAL_AGENT_NAME:
        raise common.ConfigurationError(f"Refusing to publish {name!r}; only {FINAL_AGENT_NAME!r} is published.")
    return name


def snapshot(settings: dict, name: str) -> dict:
    """Non-secret facts that identify the validated candidate."""
    agent = common.rest(settings, "GET", f"agents/{name}")
    summary = common.endpoint_summary(agent)
    rules = (summary["versionSelector"] or {}).get("version_selection_rules") or []
    pinned = rules[0].get("agent_version") if len(rules) == 1 else None
    record = common.rest(settings, "GET", f"agents/{name}/versions/{pinned}") if pinned else {}
    definition = record.get("definition") or {}
    stores = [s for t in definition.get("tools") or [] if t.get("type") == "file_search"
              for s in t.get("vector_store_ids") or []]
    operations = sorted(op.get("operationId") for t in definition.get("tools") or [] if t.get("type") == "openapi"
                        for item in (t["openapi"].get("spec") or {}).get("paths", {}).values() for op in item.values())
    versions = common.rest(settings, "GET", f"agents/{name}/versions")
    return {
        "agent": agent, "record": record,
        "facts": {
            "agentName": name,
            "pinnedVersion": pinned,
            "trafficPercentage": rules[0].get("traffic_percentage") if pinned else None,
            "latestVersion": summary["latestVersion"],
            "versions": sorted((v["version"] for v in versions.get("data", [])), key=int),
            "model": definition.get("model"),
            "instructionsSha256": (record.get("metadata") or {}).get("instructions_sha256"),
            "variant": (record.get("metadata") or {}).get("variant"),
            "toolTypes": sorted(t.get("type") for t in definition.get("tools") or []),
            "vectorStoreCount": len(stores),
            "vectorStoreFingerprints": [fingerprint(s) for s in stores],
            "operations": operations,
            "protocols": summary["protocols"],
            "authorizationSchemes": summary["authorizationSchemes"],
            "publishStatus": (agent.get("agent_endpoint") or {}).get("publish_approval_status"),
        },
    }


IDENTITY = ("agentName", "pinnedVersion", "trafficPercentage", "latestVersion", "versions", "model",
            "instructionsSha256", "variant", "toolTypes", "vectorStoreCount", "vectorStoreFingerprints", "operations")


def drift(baseline: dict, facts: dict) -> list[str]:
    return [f"{key}: baseline {baseline.get(key)!r} now {facts.get(key)!r}"
            for key in IDENTITY if baseline.get(key) != facts.get(key)]


def baseline(settings: dict, name: str) -> int:
    snap = snapshot(settings, name)
    results = check_endpoint(snap["agent"], snap["record"], settings["MODEL"])
    failed = [label for label, ok, _ in results if not ok]
    if failed:
        print("Live agent is not the validated candidate:", "; ".join(failed))
        return 1
    state = load_state()
    state["baseline"] = {"at": now(), **snap["facts"]}
    save_state(state)
    print(json.dumps({k: v for k, v in snap["facts"].items() if k != "vectorStoreFingerprints"}, indent=2))
    print("Baseline recorded.")
    return 0


def guard(settings: dict, name: str) -> dict:
    """Refuse to package or publish unless the live agent still matches the recorded baseline."""
    state = load_state()
    if "baseline" not in state:
        raise common.ConfigurationError("Run --baseline first.")
    snap = snapshot(settings, name)
    problems = drift(state["baseline"], snap["facts"])
    meta_problems = check_metadata(load_metadata(), common.load_config()["displayName"])
    if problems or meta_problems:
        raise common.ConfigurationError("Refusing: " + "; ".join(problems + meta_problems))
    return snap


def manifest_summary(manifest: dict) -> dict:
    bots = manifest.get("bots") or [{}]
    engines = ((manifest.get("copilotAgents") or {}).get("customEngineAgents") or [{}])
    bot_id = bots[0].get("botId")
    sso_id = (manifest.get("webApplicationInfo") or {}).get("id")
    ids = {bot_id, engines[0].get("id")} | ({sso_id} if sso_id else set())
    return {
        "manifestVersion": manifest.get("manifestVersion"),
        "packageVersion": manifest.get("version"),
        "name": manifest.get("name"),
        "description": manifest.get("description"),
        "developerName": (manifest.get("developer") or {}).get("name"),
        "botScopes": bots[0].get("scopes"),
        "customEngineAgentType": engines[0].get("type"),
        # The Copilot custom engine agent must be the same bot that Teams uses (plus SSO when present).
        "botAndAgentIdsAgree": len(ids) == 1 and None not in ids,
        "ssoAppDeclared": bool(sso_id),
        "botFingerprint": fingerprint(bot_id),
    }


def package(settings: dict, name: str) -> int:
    guard(settings, name)
    payload = common.rest(settings, "POST", f"agents/{name}/microsoft365/zip", load_metadata(), raw=True)
    PACKAGE_FILE.parent.mkdir(exist_ok=True)
    PACKAGE_FILE.write_bytes(payload)
    with zipfile.ZipFile(PACKAGE_FILE) as archive:
        files = archive.namelist()
        manifest = json.loads(archive.read("manifest.json"))
    summary = manifest_summary(manifest)
    after = snapshot(settings, name)
    problems = drift(load_state()["baseline"], after["facts"])
    state = load_state()
    state["package"] = {"at": now(), "files": files, **summary,
                        "protocols": after["facts"]["protocols"],
                        "authorizationSchemes": after["facts"]["authorizationSchemes"]}
    save_state(state)
    print("Package files:", ", ".join(files))
    print(json.dumps({k: v for k, v in summary.items() if k != "botFingerprint"}, indent=2))
    print("Endpoint after packaging:", json.dumps({k: after["facts"][k] for k in
                                                  ("pinnedVersion", "trafficPercentage", "latestVersion",
                                                   "protocols", "authorizationSchemes", "publishStatus")}))
    if problems:
        print("WARNING: the agent drifted from the baseline:", "; ".join(problems))
        return 1
    if not summary["botAndAgentIdsAgree"]:
        print("ERROR: the Teams bot and the Copilot custom engine agent are not the same identity.")
        return 1
    return 0


def publish(settings: dict, name: str) -> int:
    guard(settings, name)
    body = load_metadata()
    if body["publishScope"] != "Shared":
        raise common.ConfigurationError("Phase 3 publishes with the narrow Shared scope only.")
    result = common.rest(settings, "POST", f"agents/{name}/microsoft365/publish", body)
    after = snapshot(settings, name)
    state = load_state()
    state["publish"] = {"at": now(), "scope": body["publishScope"], "appVersion": body["appVersion"],
                        "displayName": body["agentDisplayName"], "result": result,
                        "resultKeys": sorted(result) if isinstance(result, dict) else None,
                        "publishStatus": after["facts"]["publishStatus"]}
    save_state(state)
    problems = drift(state["baseline"], after["facts"])
    print("Published:", body["agentDisplayName"], "| scope", body["publishScope"], "| package", body["appVersion"])
    print("Publish response fields (values kept in local state only):",
          ", ".join(sorted(result)) if isinstance(result, dict) else type(result).__name__)
    print("Endpoint after publish:", json.dumps({k: after["facts"][k] for k in
                                                ("pinnedVersion", "trafficPercentage", "latestVersion",
                                                 "protocols", "authorizationSchemes", "publishStatus")}))
    if problems:
        print("WARNING: the agent drifted from the baseline:", "; ".join(problems))
        return 1
    return 0


def status(settings: dict, name: str) -> int:
    snap = snapshot(settings, name)
    facts = {k: v for k, v in snap["facts"].items() if k != "vectorStoreFingerprints"}
    print(json.dumps(facts, indent=2))
    state = load_state()
    if "baseline" in state:
        problems = drift(state["baseline"], snap["facts"])
        print("Matches recorded baseline:", not problems, *(["|", "; ".join(problems)] if problems else []))
    return 0


def main(argv: list[str] | None = None) -> int:
    common.configure_console()
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    group = parser.add_mutually_exclusive_group(required=True)
    for flag in ("--baseline", "--package", "--publish", "--status"):
        group.add_argument(flag, action="store_true")
    args = parser.parse_args(argv)
    try:
        settings = common.load_settings(require_tools_url=False)
        name = agent_name()
        if args.baseline:
            return baseline(settings, name)
        if args.package:
            return package(settings, name)
        if args.publish:
            return publish(settings, name)
        return status(settings, name)
    except (common.ConfigurationError, common.RestError) as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
