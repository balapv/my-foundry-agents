"""Architecture A - run a research conversation against the basic prompt agent.

One Foundry conversation per run: the hero prompt (or another case), then the three hero
follow-ups in the same conversation. Every turn is recorded - including failures - to the
git-ignored evaluation/results/basic/<label>.json (metrics) and evaluation/raw/basic/<label>.json
(full response payloads).

Usage:
    python agents/basic/run_research.py --label hero-1
    python agents/basic/run_research.py --label ablation-noweb --variant noweb --no-followups
    python agents/basic/run_research.py --label fixture-probe --case fixture-probe --no-followups
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from agents.common import (case_prompt, dump_response, load_cases, load_state, model_name, now,  # noqa: E402
                           project_client, summarize_response, write_result)

ARCH = "basic"
TURN_TIMEOUT_S = 1200


def run(label: str, variant: str, case: str, follow_ups: bool) -> dict:
    state = load_state().get(ARCH) or sys.exit("Run agents/basic/create_agent.py first.")
    agent = state["agents"][variant]
    project = project_client()
    oai = project.get_openai_client(agent_name=agent["name"]).with_options(timeout=TURN_TIMEOUT_S)

    prompts = [("hero" if case == "hero" else case, case_prompt(case))]
    if follow_ups:
        prompts += [(f["id"], f["prompt"]) for f in load_cases()["followUps"]]

    record = {"architecture": ARCH, "label": label, "variant": variant, "case": case,
              "agent": agent, "model": model_name(), "startedAt": now(), "turns": []}
    raw = []
    conversation = oai.conversations.create()
    record["conversationId"] = conversation.id
    for turn_id, prompt in prompts:
        started = time.perf_counter()
        turn = {"turn": turn_id, "prompt": prompt, "startedAt": now()}
        try:
            resp = oai.responses.create(conversation=conversation.id, input=prompt)
            turn.update(summarize_response(resp))
            turn["responseId"] = resp.id
            raw.append({"turn": turn_id, "response": dump_response(resp)})
        except Exception as exc:  # noqa: BLE001 - every failure is recorded, never discarded
            turn.update({"status": "exception", "error": {"type": type(exc).__name__, "message": str(exc)[:2000]}})
        turn["latencySeconds"] = round(time.perf_counter() - started, 1)
        turn["finishedAt"] = now()
        record["turns"].append(turn)
        print(f"[{ARCH}/{label}] {turn_id}: {turn['status']} in {turn['latencySeconds']}s "
              f"web={turn.get('toolCounts', {}).get('web_search')} file={turn.get('toolCounts', {}).get('file_search')}",
              flush=True)
        if turn["status"] != "completed":
            break
    record["finishedAt"] = now()
    record["completed"] = all(t["status"] == "completed" for t in record["turns"]) and len(record["turns"]) == len(prompts)
    path = write_result(ARCH, label, record, raw)
    print(f"wrote {path.relative_to(Path(__file__).resolve().parents[2])}")
    return record


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--label", required=True)
    parser.add_argument("--variant", default="main", choices=["main", "nofile", "noweb"])
    parser.add_argument("--case", default="hero", choices=["hero", "skill-mini", "fixture-probe"])
    parser.add_argument("--no-followups", action="store_true")
    args = parser.parse_args()
    run(args.label, args.variant, args.case, not args.no_followups)
