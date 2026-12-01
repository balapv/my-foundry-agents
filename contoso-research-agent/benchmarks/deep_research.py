"""Architecture C - direct deep-research benchmark (benchmark only, not a demo architecture).

Status: evaluated in the Phase 1 bake-off, not selected; retained for engineering comparison only.

Why this is not the classic Deep Research tool
----------------------------------------------
The classic Foundry Deep Research tool and the o3-deep-research model are deprecated; the
o3-deep-research model was retired for inference and existing deployments report Disabled.
Microsoft's guidance is to use the current GA Responses API with the latest GPT reasoning models
plus Web Search. This benchmark therefore uses the *current supported direct approach*:

    project OpenAI client -> responses.create(model=<same GPT deployment as A/B>,
                                              background=True,
                                              reasoning={"effort": "high"},
                                              tools=[web_search, file_search])

Differences from A and B (deliberately visible):
- No saved Foundry agent: instructions are sent on every call from this script.
- Background mode: the call returns `queued` immediately and is polled until terminal.
- High reasoning effort (A and B use the model default).
- Follow-ups chain with `previous_response_id` rather than a Foundry conversation.

Same as A and B: model deployment, research methodology, recommendation format, hero prompt,
follow-ups, and byte-identical internal evidence PDFs (own vector store).

Usage:
    python benchmarks/deep_research.py --setup
    python benchmarks/deep_research.py --label hero-1
    python benchmarks/deep_research.py --label fixture-probe --case fixture-probe --no-followups
    python benchmarks/deep_research.py --delete
"""

from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from agents.common import (case_prompt, create_vector_store, dump_response, load_cases, load_env,  # noqa: E402
                           load_state, model_name, now, project_client, save_state, summarize_response,
                           today, write_result)

ARCH = "deep-research"
POLL_INTERVAL_S = 10
MAX_WAIT_S = 3600

# The same methodology and output format as Architecture A, framed as an exhaustive research task.
INSTRUCTIONS = """You are the Contoso Research Agent running an in-depth research task for Contoso Strategy & Ventures. \
You help product strategy leaders make investment decisions using current public evidence and Contoso's internal evidence. \
Research thoroughly before answering: plan the sub-questions, search the web many times with varied queries, read primary \
sources, and search Contoso's internal evidence for every relevant topic.

Today's date is {today}.

## Tools

- Web search: current public evidence (market data, industry and government reports, competitor and product information, regulation, technology trends).
- File search: Contoso's internal evidence (customer interviews, sales signals, prior pilot results, capability inventory, implementation lessons, strategy constraints). Always consult it for questions about Contoso's customers, capabilities or constraints.

Use both tools for any question that asks for a recommendation. Do not answer from memory when evidence can be retrieved.

## Research standards

- Source quality. Prefer, in roughly this order: government, regulators and intergovernmental bodies; primary company or vendor sources; original research organizations; standards bodies; reputable industry research; credible secondary reporting. Say when you rely on secondary sources.
- Freshness. Note publication dates. Prefer the most recent edition of recurring reports; say when a newer source supersedes an older figure.
- Corroboration. Support figures that drive the recommendation with more than one independent source where possible.
- Conflicting figures. When estimates differ, compare what each one measures (scope, geography, segment, products or services included, base year, horizon, method). Do not average figures that measure different things. Say which is most relevant to the decision and why.
- Internal evidence. Report what internal documents actually say, including skeptical customers, limitations, gaps and constraints. Interest is not proof of willingness to pay; one pilot is not proof of repeatability.
- Fact versus inference. Make clear which statements come from sources and which are your judgment.
- Citations. Cite public sources and internal documents for material claims. Never cite a source for something it does not say.

## Recommendation format

For investment or strategy questions, respond with these sections:

1. Recommendation - proceed / pilot / pause / stop.
2. Confidence - High / Medium / Low with a short explanation.
3. Executive rationale - 3-5 key findings.
4. Public evidence - the most important current findings, with dates.
5. Internal evidence - the most important customer and capability findings.
6. Source disagreement - conflicting sources and how they reconcile.
7. Risks and unknowns
8. What would change the recommendation - concrete, observable conditions.
9. Proposed next step - a concrete action.
10. Sources - public and internal.

For follow-up questions, answer the question directly, stay consistent with your earlier analysis unless new evidence changes it, and keep citing evidence."""


def reasoning_effort() -> str:
    load_env()
    return os.environ.get("DEEP_RESEARCH_REASONING_EFFORT", "high")


def setup() -> None:
    project = project_client()
    state = load_state()
    arch_state = state.setdefault(ARCH, {})
    if not arch_state.get("vector_store_id"):
        arch_state["vector_store_id"] = create_vector_store(project.get_openai_client(), "contoso-research-deep-evidence")
    save_state(state)
    print("deep-research vector store ready")


def delete() -> None:
    state = load_state()
    vs = state.get(ARCH, {}).get("vector_store_id")
    if vs:
        project_client().get_openai_client().vector_stores.delete(vs)
        print("deleted vector store")
    state.pop(ARCH, None)
    save_state(state)


def poll(oai, response, timings: dict):
    """Poll a background response until it is terminal, recording observed state transitions."""
    started = time.perf_counter()
    last = None
    while True:
        if response.status != last:
            timings.setdefault("transitions", []).append(
                {"status": response.status, "atSeconds": round(time.perf_counter() - started, 1)})
            last = response.status
        if response.status not in ("queued", "in_progress"):
            return response
        if time.perf_counter() - started > MAX_WAIT_S:
            timings["timedOut"] = True
            return response
        time.sleep(POLL_INTERVAL_S)
        response = oai.responses.retrieve(response.id)
        timings["polls"] = timings.get("polls", 0) + 1


def run(label: str, case: str, follow_ups: bool, use_file: bool = True) -> dict:
    state = load_state().get(ARCH) or sys.exit("Run benchmarks/deep_research.py --setup first.")
    oai = project_client().get_openai_client().with_options(timeout=300)
    tools = [{"type": "web_search"}]
    if use_file:
        tools.append({"type": "file_search", "vector_store_ids": [state["vector_store_id"]]})
    instructions = INSTRUCTIONS.format(today=today())

    prompts = [(case, case_prompt(case))]
    if follow_ups:
        prompts += [(f["id"], f["prompt"]) for f in load_cases()["followUps"]]

    record = {"architecture": ARCH, "label": label, "variant": "main" if use_file else "nofile", "case": case,
              "model": model_name(), "reasoningEffort": reasoning_effort(), "background": True,
              "startedAt": now(), "turns": []}
    raw = []
    previous_id = None
    for turn_id, prompt in prompts:
        started = time.perf_counter()
        turn = {"turn": turn_id, "prompt": prompt, "startedAt": now(), "background": {}}
        try:
            kwargs = {"model": model_name(), "instructions": instructions, "input": prompt, "tools": tools,
                      "background": True, "store": True, "reasoning": {"effort": reasoning_effort()}}
            if previous_id:
                kwargs["previous_response_id"] = previous_id
            submitted = oai.responses.create(**kwargs)
            turn["background"]["submitSeconds"] = round(time.perf_counter() - started, 1)
            turn["background"]["initialStatus"] = submitted.status
            resp = poll(oai, submitted, turn["background"])
            turn.update(summarize_response(resp))
            turn["responseId"] = resp.id
            previous_id = resp.id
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
    print(f"wrote {path.relative_to(Path(__file__).resolve().parents[1])}")
    return record


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--setup", action="store_true")
    parser.add_argument("--delete", action="store_true")
    parser.add_argument("--label")
    parser.add_argument("--case", default="hero", choices=["hero", "skill-mini", "fixture-probe"])
    parser.add_argument("--no-followups", action="store_true")
    parser.add_argument("--no-internal", action="store_true", help="omit File Search (public-only variant)")
    args = parser.parse_args()
    if args.setup:
        setup()
    elif args.delete:
        delete()
    elif args.label:
        run(args.label, args.case, not args.no_followups, use_file=not args.no_internal)
    else:
        parser.error("use --setup, --delete or --label")
