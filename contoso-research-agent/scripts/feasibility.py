"""Recording-feasibility probe (spec sections 45-47). Uses only supported platform features; no job system.

For each architecture it checks, against a completed hero run recorded earlier:
  1. retrieve   - the completed response can be retrieved later, in a new process, by its ID;
  2. associate  - the response is associated with its conversation (A, B) or its response chain (C);
  3. follow-up  - a new follow-up can be asked after retrieval and answers from the earlier research;
  4. background - a supported background request (background=True) is accepted and can be polled;
  5. observe    - whether the project has an Application Insights resource connected for tracing.

Results go to the git-ignored evaluation/results/feasibility.json. Only booleans, statuses, timings and
short text excerpts are recorded; the App Insights connection string is never stored.

Usage:
    python scripts/feasibility.py              # all architectures
    python scripts/feasibility.py --arch basic
    python scripts/feasibility.py --arch final                     # Phase 2 final agent (contoso-research-agent)
    python scripts/feasibility.py --arch final --background-hero   # + full hero research in background mode
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agents.common import RESULTS_DIR, clean_text, load_state, now, project_client  # noqa: E402

FOLLOW_UP = "In two sentences: what did you recommend earlier in this conversation, and at what confidence?"
BACKGROUND_PROMPT = "Reply with the single word READY. Do not use any tools."
POLL_S, MAX_WAIT_S = 5, 600


def first_completed(arch: str) -> dict | None:
    # Final agent: prefer the stability runs of the frozen instructions (v3), then earlier versions.
    labels = ("v3-hero-1", "v3-hero-2", "v3-hero-3", "final-hero-1") if arch == "final" else \
        ("hero-1", "hero-2", "hero-3", "hero-1-replacement", "hero-2-replacement")
    for label in labels:
        path = RESULTS_DIR / arch / f"{label}.json"
        if path.exists():
            record = json.loads(path.read_text(encoding="utf-8"))
            if record["turns"] and record["turns"][0].get("status") == "completed":
                return record
    return None


def poll(oai, response_id: str) -> tuple[object, list[str], float]:
    started, transitions, resp = time.perf_counter(), [], None
    while time.perf_counter() - started < MAX_WAIT_S:
        resp = oai.responses.retrieve(response_id)
        if not transitions or transitions[-1] != resp.status:
            transitions.append(resp.status)
        if resp.status not in ("queued", "in_progress"):
            break
        time.sleep(POLL_S)
    return resp, transitions, round(time.perf_counter() - started, 1)


def attempt(fn) -> dict:
    started = time.perf_counter()
    try:
        out = fn()
        out.setdefault("ok", True)
    except Exception as exc:  # noqa: BLE001 - unsupported features are a finding, not a crash
        out = {"ok": False, "error": f"{type(exc).__name__}: {str(exc)[:400]}"}
    out["seconds"] = round(time.perf_counter() - started, 1)
    return out


def probe_agent(project, arch: str, background_hero: bool = False) -> dict:
    state = load_state().get(arch) or {}
    agent = state.get("agent") if arch == "final" else state.get("agents", {}).get("main")
    record = first_completed(arch)
    if not agent or not record:
        return {"skipped": "no agent state or no completed hero run"}
    oai = project.get_openai_client(agent_name=agent["name"]).with_options(timeout=1200)
    hero = record["turns"][0]
    result = {"sourceRun": record["label"]}

    def retrieve():
        resp = oai.responses.retrieve(hero["responseId"])
        return {"status": resp.status, "sameText": clean_text(resp.output_text or "") == hero["text"],
                "conversationLinked": getattr(resp, "conversation", None) is not None}

    def associate():
        items = list(oai.conversations.items.list(record["conversationId"], limit=100))
        kinds = [getattr(i, "type", "?") for i in items]
        return {"itemCount": len(items), "messageCount": kinds.count("message"),
                "turnsRecorded": len(record["turns"])}

    def follow_up():
        resp = oai.responses.create(conversation=record["conversationId"], input=FOLLOW_UP)
        text = clean_text(resp.output_text or "")
        return {"ok": resp.status == "completed", "status": resp.status, "excerpt": text[:400],
                "tools": [getattr(i, "type", "?") for i in resp.output or [] if getattr(i, "type", "") != "message"]}

    def background():
        conversation = oai.conversations.create()
        resp = oai.responses.create(conversation=conversation.id, input=BACKGROUND_PROMPT, background=True)
        initial = resp.status
        final, transitions, waited = poll(oai, resp.id)
        return {"ok": final.status == "completed", "initialStatus": initial, "transitions": transitions,
                "pollSeconds": waited, "excerpt": clean_text(final.output_text or "")[:80]}

    def hero_in_background():
        """The real hero research submitted with background=True, then polled - the recording-relevant case."""
        from agents.common import summarize_response
        from agents.final.run_research import prompts_for

        conversation = oai.conversations.create()
        submitted = time.perf_counter()
        resp = oai.responses.create(conversation=conversation.id, input=prompts_for("hero", False)[0][1],
                                    background=True)
        initial = resp.status
        final, transitions, waited = poll(oai, resp.id)
        summary = summarize_response(final)
        later = oai.responses.retrieve(resp.id)
        follow = oai.responses.create(conversation=conversation.id, input=FOLLOW_UP)
        return {"ok": final.status == "completed", "initialStatus": initial, "transitions": transitions,
                "wallSeconds": round(time.perf_counter() - submitted, 1), "pollSeconds": waited,
                "toolCounts": summary["toolCounts"], "totalTokens": (summary["usage"] or {}).get("total_tokens"),
                "retrievedAgainSameText": clean_text(later.output_text or "") == summary["text"],
                "followUpStatus": follow.status, "followUpExcerpt": clean_text(follow.output_text or "")[:300],
                "excerpt": summary["text"][:600]}

    result["retrieve"] = attempt(retrieve)
    result["associate"] = attempt(associate)
    result["followUpAfterRetrieve"] = attempt(follow_up)
    result["background"] = attempt(background)
    if background_hero:
        result["backgroundHero"] = attempt(hero_in_background)
    return result


def probe_deep_research(project) -> dict:
    record = first_completed("deep-research")
    if not record:
        return {"skipped": "no completed hero run"}
    oai = project.get_openai_client().with_options(timeout=1200)
    hero = record["turns"][0]
    result = {"sourceRun": record["label"], "backgroundObservedInRun": record["turns"][0].get("background")}

    def retrieve():
        resp = oai.responses.retrieve(hero["responseId"])
        return {"status": resp.status, "sameText": clean_text(resp.output_text or "") == hero["text"]}

    def associate():
        last = record["turns"][-1]
        resp = oai.responses.retrieve(last["responseId"])
        return {"lastTurnPreviousResponseLinked": bool(getattr(resp, "previous_response_id", None)),
                "conversationObject": getattr(resp, "conversation", None) is not None}

    def follow_up():
        from agents.common import model_name

        resp = oai.responses.create(model=model_name(), previous_response_id=record["turns"][-1]["responseId"],
                                    input=FOLLOW_UP, store=True)
        return {"ok": resp.status == "completed", "status": resp.status,
                "excerpt": clean_text(resp.output_text or "")[:400]}

    result["retrieve"] = attempt(retrieve)
    result["associate"] = attempt(associate)
    result["followUpAfterRetrieve"] = attempt(follow_up)
    return result


def probe_observability(project) -> dict:
    def appinsights():
        conn = project.telemetry.get_application_insights_connection_string()
        return {"ok": bool(conn), "connected": bool(conn)}

    return {"applicationInsights": attempt(appinsights)}


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--arch", choices=["basic", "harness", "deep-research", "final"], action="append")
    parser.add_argument("--background-hero", action="store_true", help="final only: full hero in background mode")
    args = parser.parse_args()
    arches = args.arch or ["basic", "harness", "deep-research"]
    project = project_client()
    out_path = RESULTS_DIR / "feasibility.json"
    report = json.loads(out_path.read_text(encoding="utf-8")) if out_path.exists() else {}
    report["checkedAt"] = now()
    report["observability"] = probe_observability(project)
    for arch in arches:
        print(f"probing {arch} ...", flush=True)
        previous = report.get(arch) or {}
        report[arch] = probe_deep_research(project) if arch == "deep-research" else probe_agent(project, arch, args.background_hero and arch == "final")
        if "backgroundHero" in previous and "backgroundHero" not in report[arch]:
            report[arch]["backgroundHero"] = previous["backgroundHero"]  # keep the expensive probe's last result
        print(json.dumps(report[arch], indent=2)[:2500], flush=True)
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"wrote {out_path.relative_to(Path(__file__).resolve().parents[1])}")


if __name__ == "__main__":
    main()
