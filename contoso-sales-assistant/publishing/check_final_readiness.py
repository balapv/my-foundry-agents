"""Read-only Phase 3 publishing-readiness check for the final Contoso Sales Assistant.

Validates the publishing metadata and the leakage safety of everything that Microsoft 365 or the
agent definition exposes. With --live it also reads the Foundry agent record and confirms the
endpoint is ready for publication. With --smoke it sends one short request through the endpoint
(no explicit version) to prove the Responses protocol and the endpoint version selector work.

It never builds a Microsoft 365 package, never publishes and never changes the endpoint. The
Microsoft 365 package step (publishing/publish_final_agent.py) enables the Activity protocol and
BotServiceRbac itself, as proven by the Phase 1 publishing spike. After that Phase 3 publication,
--published verifies the published endpoint still serves the validated version unchanged.

Usage (from contoso-sales-assistant/):
  .venv\\Scripts\\python.exe publishing\\check_final_readiness.py            # offline checks
  .venv\\Scripts\\python.exe publishing\\check_final_readiness.py --live     # + endpoint checks
  .venv\\Scripts\\python.exe publishing\\check_final_readiness.py --live --smoke
  .venv\\Scripts\\python.exe publishing\\check_final_readiness.py --live --smoke --published   # after Phase 3
"""

from __future__ import annotations

import argparse
import json
import re
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "agent"))

import common  # noqa: E402
import leakage  # noqa: E402

METADATA_FILE = ROOT / "publishing" / "final-agent-metadata.json"
PUBLISH_STATE = ROOT / "publishing" / ".final-publish-state.json"  # ignored; written by publish_final_agent.py
SHORT_LIMIT = 80      # Microsoft 365 app manifest description.short
FULL_LIMIT = 4000     # Microsoft 365 app manifest description.full
NAME_LIMIT = 30       # Microsoft 365 app manifest name.short
REQUIRED = ("agentDisplayName", "performBotRegistration", "publishScope", "publishAsAutopilot", "appVersion",
            "shortDescription", "fullDescription", "developerName", "developerWebsiteUrl", "privacyUrl",
            "termsOfUseUrl")
PLACEHOLDER_HOSTS = ("www.example.com", "example.com")
SENSITIVE = (
    ("GUID", re.compile(r"\b[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}\b", re.I)),
    ("Azure endpoint", re.compile(r"\b[\w.-]+\.(?:azure\.com|azurecontainerapps\.io|windows\.net|azure-api\.net)\b", re.I)),
    ("resource path", re.compile(r"/subscriptions/|/resourceGroups/", re.I)),
    ("secret-like value", re.compile(r"(?:key|secret|token|password)\s*[=:]", re.I)),
)
SMOKE_PROMPT = "In one sentence: what is the current sales stage of opportunity OPP-24050?"
SMOKE_OPPORTUNITY = "OPP-24050"
GUIDANCE_FILE = re.compile(r"^ccs-sg-", re.I)


def committed_operations() -> list[str]:
    spec = json.loads(common.OPENAPI_FILE.read_text(encoding="utf-8"))
    return sorted(op["operationId"] for item in spec["paths"].values() for op in item.values())


def load_metadata(path: Path = METADATA_FILE) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))["finalAgent"]


def check_metadata(meta: dict, display_name: str) -> list[str]:
    """Return problems with the publishing metadata; empty means safe and manifest-compatible."""
    problems = [f"missing field {key}" for key in REQUIRED if key not in meta]
    if problems:
        return problems
    if meta["agentDisplayName"] != display_name:
        problems.append(f"display name {meta['agentDisplayName']!r} differs from agent config {display_name!r}")
    if len(meta["agentDisplayName"]) > NAME_LIMIT:
        problems.append(f"display name exceeds {NAME_LIMIT} characters")
    if not 0 < len(meta["shortDescription"]) <= SHORT_LIMIT:
        problems.append(f"shortDescription is {len(meta['shortDescription'])} characters (limit {SHORT_LIMIT})")
    if not 0 < len(meta["fullDescription"]) <= FULL_LIMIT:
        problems.append(f"fullDescription is {len(meta['fullDescription'])} characters (limit {FULL_LIMIT})")
    if meta["publishScope"] != "Shared":
        problems.append("publishScope must start as Shared (spec section 26)")
    if not re.fullmatch(r"\d+\.\d+\.\d+", str(meta["appVersion"])):
        problems.append("appVersion must be semantic (n.n.n)")
    for key in ("developerWebsiteUrl", "privacyUrl", "termsOfUseUrl"):
        match = re.fullmatch(r"https://([^/]+)(/.*)?", meta[key])
        if not match or match.group(1) not in PLACEHOLDER_HOSTS:
            problems.append(f"{key} must be an https placeholder on example.com")
    text = json.dumps(meta)
    for label, pattern in SENSITIVE:
        if pattern.search(text):
            problems.append(f"metadata contains a {label}")
    problems += [f"metadata leakage: {finding}" for finding in leakage.scan(text)]
    return problems


def check_offline(config: dict) -> list[tuple[str, bool, str]]:
    results = []
    problems = check_metadata(load_metadata(), config["displayName"])
    results.append(("Publishing metadata safe and manifest-compatible", not problems, "; ".join(problems) or "ok"))
    findings = leakage.scan(common.read_instructions())
    results.append(("Instructions free of hero leakage", not findings, "; ".join(map(str, findings)) or "ok"))
    description = config["description"]
    findings = leakage.scan(description)
    results.append(("Agent description free of hero leakage", not findings, "; ".join(map(str, findings)) or "ok"))
    return results


def check_endpoint(agent: dict, version_record: dict, model: str, published: bool = False,
                   publish_record: dict | None = None) -> list[tuple[str, bool, str]]:
    """Checks over the live agent record and its pinned version (pure, so it is unit-tested).

    Before Phase 3 publication the endpoint must not be published yet. With published=True (after the
    Phase 3 publish) it must be published with the Activity protocol and BotServiceRbac enabled, while
    every other check (pin, version, instructions, model, tools, single store, operations) is unchanged.
    publish_approval_status tracks admin approval of Organization-scope publishing and stays
    "not_published" for Shared scope, so a Shared publication is proven by the recorded publish result
    (publish_record from publish_final_agent.py) carrying the Microsoft 365 app identifiers.
    """
    endpoint = agent.get("agent_endpoint") or {}
    summary = common.endpoint_summary(agent)
    rules = (endpoint.get("version_selector") or {}).get("version_selection_rules") or []
    pinned = rules[0].get("agent_version") if len(rules) == 1 and rules[0].get("type") == "FixedRatio" \
        and rules[0].get("traffic_percentage") == 100 else None
    schemes = summary["authorizationSchemes"]
    definition = version_record.get("definition") or {}
    tools = sorted(t.get("type") for t in definition.get("tools") or [])
    stores = [s for t in definition.get("tools") or [] if t.get("type") == "file_search"
              for s in t.get("vector_store_ids") or []]
    specs = [(t.get("openapi") or {}).get("spec") or {} for t in definition.get("tools") or [] if t.get("type") == "openapi"]
    operations = sorted(op.get("operationId") for spec in specs for item in (spec.get("paths") or {}).values()
                        for op in item.values())
    expected_operations = committed_operations()
    metadata = version_record.get("metadata") or {}
    local_hash = common.sha256(common.read_instructions().encode("utf-8"))[:16]
    activity = "activity" in summary["protocols"]
    bot_rbac = "BotServiceRbac" in schemes
    status = endpoint.get("publish_approval_status")
    if published:
        record = publish_record or {}
        result = record.get("result") if isinstance(record.get("result"), dict) else {}
        shared = record.get("scope") == "Shared" and all(result.get(k) for k in ("teamsAppId", "titleId"))
        publication = [
            ("Published to Microsoft 365", shared or status not in (None, "not_published"),
             f"scope {record.get('scope')}, package {record.get('appVersion')}, approval status {status}"),
            ("Activity protocol + BotServiceRbac enabled", activity and bot_rbac,
             ", ".join(summary["protocols"]) + " / " + ", ".join(s for s in schemes if s)),
        ]
    else:
        publication = [
            ("Not yet published (Phase 3 publishes)", status in (None, "not_published"), str(status)),
            ("Activity protocol + BotServiceRbac", True,
             "already enabled" if activity and bot_rbac else
             "not yet enabled; the Phase 3 package step enables both (proven in Phase 1)"),
        ]
    latest = str(((agent.get("versions") or {}).get("latest") or {}).get("version"))
    return [
        ("Endpoint pinned to one version at 100%", pinned is not None, f"version {pinned}"),
        ("No newer unpinned version exists", latest == pinned, f"latest {latest}"),
        ("Pinned version is the recorded final version", pinned == str(version_record.get("version"))
         and metadata.get("variant") == "final", f"variant {metadata.get('variant')}"),
        ("Pinned instructions match agent/instructions.md", metadata.get("instructions_sha256") == local_hash,
         f"{metadata.get('instructions_sha256')} vs {local_hash}"),
        ("Pinned model matches configuration", definition.get("model") == model, str(definition.get("model"))),
        ("Pinned tools are File Search + OpenAPI", tools == ["file_search", "openapi"], ", ".join(tools)),
        ("Exactly one agent-level vector store (seller guidance)", len(stores) == common.MAX_AGENT_VECTOR_STORES,
         f"{len(stores)} vector store(s)"),
        ("Pinned OpenAPI operations match tools/openapi.json (incl. evidence)",
         operations == expected_operations and "get_opportunity_evidence" in operations,
         f"{len(operations)} operations"),
        ("Responses protocol enabled for direct testing", "responses" in summary["protocols"],
         ", ".join(summary["protocols"])),
        ("Entra/AzureRbac authorization retained", any(s in ("Entra", "AzureRbac") for s in schemes),
         ", ".join(s for s in schemes if s)),
        *publication,
    ]


def smoke(settings: dict, name: str) -> tuple[str, bool, str]:
    from run_opportunity_review import send

    oai = common.project_client(settings).get_openai_client()
    conversation = oai.conversations.create(metadata={"demo": "contoso-sales-assistant", "purpose": "readiness"})
    started = time.perf_counter()
    response, _ = send(oai, conversation.id, SMOKE_PROMPT, name, None)
    trace = common.trace(response)
    called = any(c["operation"].endswith("get_opportunity") and not c["errorCode"] for c in trace["apiCalls"])
    answer = common.final_text(response)
    return ("Responses smoke through endpoint selector", called and bool(answer) and smoke_isolated(trace),
            f"{round(time.perf_counter() - started, 1)} s, API calls {len(trace['apiCalls'])}, "
            f"isolated {smoke_isolated(trace)}, answer {answer[:120]!r}")


def smoke_isolated(trace: dict) -> bool:
    """The smoke conversation read no other opportunity's evidence and File Search returned guidance only."""
    evidence = [str((c.get("arguments") or {}).get("opportunityId", "")).upper() for c in trace.get("apiCalls", [])
                if c["operation"].endswith("get_opportunity_evidence")]
    return all(o == SMOKE_OPPORTUNITY for o in evidence) and all(
        GUIDANCE_FILE.search(f) for f in trace.get("filesRetrieved", []))


def main(argv: list[str] | None = None) -> int:
    common.configure_console()
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--live", action="store_true", help="Also read the Foundry agent record (read-only).")
    parser.add_argument("--smoke", action="store_true", help="With --live, send one short Responses request.")
    parser.add_argument("--published", action="store_true",
                        help="With --live, expect the Phase 3 publication (published, Activity + BotServiceRbac).")
    args = parser.parse_args(argv)
    config = common.load_config()
    results = check_offline(config)
    if args.live:
        settings = common.load_settings(require_tools_url=False)
        name = config["agentName"]
        agent = common.rest(settings, "GET", f"agents/{name}")
        rules = ((agent.get("agent_endpoint") or {}).get("version_selector") or {}).get("version_selection_rules") or []
        version = rules[0].get("agent_version") if rules else (agent.get("versions") or {}).get("latest", {}).get("version")
        record = common.rest(settings, "GET", f"agents/{name}/versions/{version}")
        publish_record = None
        if args.published and PUBLISH_STATE.exists():
            publish_record = json.loads(PUBLISH_STATE.read_text(encoding="utf-8")).get("publish")
        results += check_endpoint(agent, record, settings["MODEL"], published=args.published,
                                  publish_record=publish_record)
        if args.smoke:
            results.append(smoke(settings, name))
    width = max(len(r[0]) for r in results)
    for label, ok, detail in results:
        print(f"{'PASS' if ok else 'FAIL'}  {label.ljust(width)}  {detail}")
    failed = [r for r in results if not r[1]]
    goal = "Published endpoint VERIFIED" if args.published else "READY for Phase 3 publishing"
    if failed:
        goal = "Published endpoint NOT VERIFIED" if args.published else "NOT READY for Phase 3 publishing"
    print(f"\n{goal} ({len(results) - len(failed)}/{len(results)} checks passed). "
          "This check never packages, publishes or changes the endpoint.")
    return 1 if failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
