"""Final research agent (Phase 2) - run research conversations against contoso-research-agent.

One Foundry conversation per run. Every turn is recorded, including failures, to the git-ignored
evaluation/results/final/<label>.json (metrics, text) and evaluation/raw/final/<label>.json (payloads).

Cases:
    hero                 hero prompt + the three hero follow-ups in the same conversation (4 turns)
    water                generic-methodology mini-scenario (1 turn)
    B1-strong ... B4-*   controlled-evidence generalization cases from evaluation/phase2-cases.json (1 turn)
    CT-*                 controlled contradiction-type probes from evaluation/phase2-cases.json (1 turn)

Usage:
    python agents/final/run_research.py --label final-hero-1 --case hero
    python agents/final/run_research.py --label gen-B2 --case B2-weak
    python agents/final/run_research.py --label smoke --case hero --no-followups
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "evaluation"))

from agents.common import (case_prompt, dump_response, load_cases, load_state, model_name, now,  # noqa: E402
                           project_client, summarize_response, write_result)
from phase2 import load_cases as load_phase2_cases, plan_preamble  # noqa: E402

RESULTS_KEY = "final"
TURN_TIMEOUT_S = 1200


def case_ids() -> list[str]:
    cases = load_phase2_cases()
    return (["hero", "water"] + [c["id"] for c in cases["generalization"]]
            + [c["id"] for c in cases["contradictionTypes"]])


def prompts_for(case: str, follow_ups: bool) -> list[tuple[str, str]]:
    cases = load_phase2_cases()
    if case == "hero":
        prompts = [("hero", case_prompt("hero"))]
        if follow_ups:
            prompts += [(f["id"], f["prompt"]) for f in load_cases()["followUps"]]
        return prompts
    if case == "water":
        return [("water", cases["methodologyCase"]["prompt"])]
    for c in cases["generalization"]:
        if c["id"] == case:
            body = "\n".join(c["evidence"])
            return [(case, f"{c['question']}\n\n{cases['controlledPreamble']}\n\n{body}")]
    for c in cases["contradictionTypes"]:
        if c["id"] == case:
            return [(case, cases["contradictionPromptTemplate"].format(passages="\n".join(c["passages"]),
                                                                        decision=c["decision"]))]
    raise SystemExit(f"unknown case {case}")


def run(label: str, case: str, follow_ups: bool = True) -> dict:
    state = load_state().get(RESULTS_KEY) or sys.exit("Run agents/final/create_agent.py first.")
    agent = state["agent"]
    project = project_client()
    oai = project.get_openai_client(agent_name=agent["name"]).with_options(timeout=TURN_TIMEOUT_S)
    prompts = prompts_for(case, follow_ups)
    record = {"architecture": "final-A", "label": label, "case": case, "agent": agent, "model": model_name(),
              "instructionsSha256": state.get("instructionsSha256"), "startedAt": now(), "turns": []}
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
            turn["plan"] = plan_preamble(dumped.get("output") or [])
            turn["responseId"] = resp.id
            raw.append({"turn": turn_id, "response": dumped})
        except Exception as exc:  # noqa: BLE001 - every failure is recorded, never discarded
            turn.update({"status": "exception", "error": {"type": type(exc).__name__, "message": str(exc)[:2000]}})
        turn["latencySeconds"] = round(time.perf_counter() - started, 1)
        turn["finishedAt"] = now()
        record["turns"].append(turn)
        counts = turn.get("toolCounts") or {}
        print(f"[final/{label}] {turn_id}: {turn['status']} in {turn['latencySeconds']}s web={counts.get('web_search')} "
              f"file={counts.get('file_search')} plan={(turn.get('plan') or {}).get('preambleBeforeFirstTool')}", flush=True)
        if turn["status"] != "completed":
            break
    record["finishedAt"] = now()
    record["completed"] = all(t["status"] == "completed" for t in record["turns"]) and len(record["turns"]) == len(prompts)
    path = write_result(RESULTS_KEY, label, record, raw)
    print(f"wrote {path.relative_to(ROOT)}")
    return record


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--label", required=True)
    parser.add_argument("--case", default="hero", choices=case_ids())
    parser.add_argument("--no-followups", action="store_true")
    args = parser.parse_args()
    run(args.label, args.case, not args.no_followups)
