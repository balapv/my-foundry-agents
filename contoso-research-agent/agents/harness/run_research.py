"""Architecture B - run a research conversation against the Copilot-harness agent.

Status: evaluated in the Phase 1 bake-off, not selected for the primary v1 demo; kept as a potential future variant.

Same conversation shape as Architecture A (hero, then three follow-ups in one Foundry conversation),
so the turn-by-turn results are directly comparable. Harness-specific observations are recorded
per turn: whether the agent loaded the Research Skill (and before its first search), the harness
tool sequence, the agent version that served the turn, the harness kind reported in the response
telemetry metadata, and the plan message written before the first search.

The runner is a plain client: one conversation, one responses.create call per turn, no custom
orchestration. The harness requires a conversation and rejects request-level controls such as
max_output_tokens, max_tool_calls, parallel_tool_calls, truncation, and previous_response_id,
so none are sent.

Usage:
    python agents/harness/run_research.py --label hero-1
    python agents/harness/run_research.py --label promo-hero-1 --candidate     # promotion candidate
    python agents/harness/run_research.py --label ablation-noweb --variant noweb --no-followups
    python agents/harness/run_research.py --label skill-mini --case skill-mini --no-followups
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "evaluation"))

from agents.common import (case_prompt, dump_response, load_cases, load_state, model_name,  # noqa: E402
                           now, project_client, summarize_response, write_result)
from phase2 import plan_preamble  # noqa: E402

ARCH = "harness"
TURN_TIMEOUT_S = 1200
SEARCH_ITEMS = {"web_search_call", "file_search_call"}


def harness_trace(response: dict) -> dict:
    """Evidence from one raw response that the harness, the Skill and both search tools were exercised."""
    output = response.get("output") or []
    meta = response.get("metadata") or {}
    ref = response.get("agent_reference") or {}
    is_skill = [i.get("type") == "function_call" and i.get("name") == "skill" for i in output]
    first_search = next((n for n, i in enumerate(output) if i.get("type") in SEARCH_ITEMS), None)
    first_skill = next((n for n, flag in enumerate(is_skill) if flag), None)
    return {
        "agentReference": {"name": ref.get("name"), "version": ref.get("version")},
        "harnessTelemetry": meta.get("x-ms-telemetry-agent-harness"),
        "skillLoadedBeforeFirstSearch": first_skill is not None and (first_search is None or first_skill < first_search),
        "planBeforeFirstSearch": plan_preamble([i for i, flag in zip(output, is_skill) if not flag]),
    }


def run(label: str, variant: str, case: str, follow_ups: bool, candidate: bool = False) -> dict:
    state = load_state().get(ARCH) or sys.exit("Run agents/harness/create_agent.py first.")
    if candidate:
        cand = state.get("candidate") or sys.exit("Run agents/harness/create_agent.py --candidate first.")
        agent, skill = cand["agent"], cand["skill"]
        hashes = {"instructionsSha256": cand.get("instructionsSha256"), "skillSha256": cand.get("skillSha256")}
    else:
        agent, skill, hashes = state["agents"][variant], state.get("skill"), {}
    project = project_client()
    oai = project.get_openai_client(agent_name=agent["name"]).with_options(timeout=TURN_TIMEOUT_S)

    prompts = [(case, case_prompt(case))]
    if follow_ups:
        prompts += [(f["id"], f["prompt"]) for f in load_cases()["followUps"]]

    record = {"architecture": ARCH, "label": label, "variant": variant, "case": case, "agent": agent,
              "candidate": candidate, "skill": skill, **hashes, "model": model_name(), "startedAt": now(),
              "turns": []}
    raw = []
    conversation = oai.conversations.create()
    record["conversationId"] = conversation.id
    for turn_id, prompt in prompts:
        started = time.perf_counter()
        turn = {"turn": turn_id, "prompt": prompt, "startedAt": now()}
        try:
            resp = oai.responses.create(conversation=conversation.id, input=prompt)
            dumped = dump_response(resp)
            turn.update(summarize_response(resp))
            turn["responseId"] = resp.id
            turn["skillLoaded"] = bool(turn["skillLoads"])
            turn.update(harness_trace(dumped))
            raw.append({"turn": turn_id, "response": dumped})
        except Exception as exc:  # noqa: BLE001 - every failure is recorded, never discarded
            turn.update({"status": "exception", "error": {"type": type(exc).__name__, "message": str(exc)[:2000]}})
        turn["latencySeconds"] = round(time.perf_counter() - started, 1)
        turn["finishedAt"] = now()
        record["turns"].append(turn)
        print(f"[{ARCH}/{label}] {turn_id}: {turn['status']} in {turn['latencySeconds']}s "
              f"web={turn.get('toolCounts', {}).get('web_search')} file={turn.get('toolCounts', {}).get('file_search')} "
              f"skill={turn.get('skillLoaded')} served=v{(turn.get('agentReference') or {}).get('version')} "
              f"harness={turn.get('harnessTelemetry')}", flush=True)
        if turn["status"] != "completed":
            break
    record["finishedAt"] = now()
    record["completed"] = all(t["status"] == "completed" for t in record["turns"]) and len(record["turns"]) == len(prompts)
    path = write_result(ARCH, label, record, raw)
    print(f"wrote {path.relative_to(ROOT)}")
    return record


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--label", required=True)
    parser.add_argument("--variant", default="main", choices=["main", "nofile", "noweb"])
    parser.add_argument("--case", default="hero", choices=["hero", "skill-mini", "fixture-probe"])
    parser.add_argument("--candidate", action="store_true", help="run against the promotion candidate (main only)")
    parser.add_argument("--no-followups", action="store_true")
    args = parser.parse_args()
    if args.candidate and args.variant != "main":
        parser.error("--candidate applies to the main variant only")
    run(args.label, args.variant, args.case, not args.no_followups, args.candidate)
