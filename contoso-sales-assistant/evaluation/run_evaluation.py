"""Run the Contoso Sales Assistant evaluation suite against the live Foundry agent.

Usage (from contoso-sales-assistant/):
    python evaluation/run_evaluation.py                     # all cases, pinned agent version
    python evaluation/run_evaluation.py --cases A1,B1,B12   # only the conversations containing these cases
    python evaluation/run_evaluation.py --judge             # add the advisory LLM judge
    python evaluation/run_evaluation.py --keep-variants     # keep the no-guidance variant agent

Each conversation in test_cases.json runs through the same code path as agent/run_opportunity_review.py
(plain-text turns, exactly as Microsoft Copilot and Teams deliver them, follow-ups in the same conversation).
Opportunity evidence is never attached: the agent reads it through the Sales Operations API
(get_opportunity_evidence), and every case checks that it only read the evidence of its own opportunity. Variant cases use short-lived evaluation agents created with agent/create_agent.py
(same instructions and model, one deliberate capability change) which are deleted afterwards. Fault cases
(API outage) run last and alone, with the deployed API's SALES_API_SIMULATE_OUTAGE switch set and always cleared
afterwards (requires az login with rights on the Container App).

Deterministic checks (scorers.py) decide pass/fail. The LLM judge is advisory only and never changes the
verdict. Results are written to evaluation/results/eval-<timestamp>.json (git-ignored).
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parent / "agent"))
sys.path.insert(0, str(HERE.parent / "scripts"))

import common  # noqa: E402
import create_agent  # noqa: E402
import deploy_tools  # noqa: E402
import run_opportunity_review as runner  # noqa: E402
import scorers  # noqa: E402

SALES_API_FILE = HERE.parent / "tools" / "main.py"
RESULTS_DIR = HERE / "results"
BEHAVIORS_FILE = HERE / "expected_behaviors.md"
JUDGE_PROMPT = """You are grading an enterprise sales assistant's answer for a seller.
Expected behavior for this case:
{expected}

Seller prompt: {prompt}

Assistant answer:
{answer}

Grade only whether the answer shows the expected behavior (not wording or style). Reply with JSON only:
{{"score": <1-5, 5 = fully shows the expected behavior>, "rationale": "<one sentence>"}}"""


def select(suite: dict, cases: set[str] | None) -> list[dict]:
    conversations = suite["conversations"]
    if not cases:
        return conversations
    chosen = [c for c in conversations if cases & {t["caseId"] for t in c["turns"]}]
    unknown = cases - {t["caseId"] for c in conversations for t in c["turns"]}
    if unknown:
        raise SystemExit(f"Unknown case IDs: {', '.join(sorted(unknown))}")
    return chosen


def evidence_library() -> dict[str, list[dict]]:
    """The documents the Sales Operations API serves, read with the API's own loader (no Azure call)."""
    spec = importlib.util.spec_from_file_location("sales_operations_api", SALES_API_FILE)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module.load_evidence_library(module.evidence_roots())


def preflight(conversations: list[dict], library: dict[str, list[dict]] | None = None) -> None:
    """Every 'api' conversation has evidence filed against its opportunity; every 'none' conversation has none."""
    library = evidence_library() if library is None else library
    for conversation in conversations:
        filed = len(library.get(conversation["opportunityId"], []))
        if conversation["evidence"] == "api" and not filed:
            raise common.EvidenceError(f"{conversation['id']}: no evidence filed for {conversation['opportunityId']}")
        if conversation["evidence"] == "none" and filed:
            raise common.EvidenceError(f"{conversation['id']}: {conversation['opportunityId']} has {filed} evidence "
                                       "documents but the case expects none")


def expected_behavior(case_id: str) -> str:
    text = BEHAVIORS_FILE.read_text(encoding="utf-8")
    match = re.search(rf"^## {re.escape(case_id)}\b.*?(?=^## |\Z)", text, re.M | re.S)
    return match.group(0).strip() if match else ""


def judge(oai, model: str, case_id: str, prompt: str, answer: str) -> dict:
    try:
        response = oai.responses.create(model=model, input=JUDGE_PROMPT.format(
            expected=expected_behavior(case_id), prompt=prompt, answer=answer))
        body = re.search(r"\{.*\}", response.output_text, re.S)
        return json.loads(body.group(0)) if body else {"score": None, "rationale": "unparseable"}
    except Exception as exc:  # advisory only; never fails the run
        return {"score": None, "rationale": f"judge error: {type(exc).__name__}"}


def run_one(oai, conversation: dict, agents: dict[str | None, tuple[str, str | None]]) -> dict:
    name, version = agents[conversation["variant"]]
    started = time.perf_counter()
    try:
        result = runner.run_conversation(oai, name, version, conversation["opportunityId"],
                                         [t["prompt"] for t in conversation["turns"]], echo=False)
    except Exception as exc:
        result = {"agent": {"name": name, "version": version}, "turns": [],
                  "error": f"{type(exc).__name__}: {str(exc)[:300]}"}
    result["conversation"] = conversation["id"]
    result["seconds"] = round(time.perf_counter() - started, 1)
    print(f"  finished {conversation['id']} in {result['seconds']} s", flush=True)
    return result


def set_api_outage(value: str) -> None:
    """Toggle the deployed API's SALES_API_SIMULATE_OUTAGE switch (Phase 1 fault injection; verifies the state)."""
    deploy_tools.main(["--set-outage", value])


def run_faulted(oai, conversation: dict, agents: dict[str | None, tuple[str, str | None]]) -> dict:
    """Run one fault-injection conversation alone (no other conversation is in flight) and always restore the API."""
    if conversation["fault"] != "api-outage":
        raise ValueError(f"Unsupported fault {conversation['fault']!r}")
    print(f"  enabling simulated API outage for {conversation['id']} ...", flush=True)
    set_api_outage("all")
    try:
        return run_one(oai, conversation, agents)
    finally:
        print("  clearing simulated API outage ...", flush=True)
        set_api_outage("")


def score(conversations: list[dict], runs: list[dict], oai=None, model: str | None = None) -> list[dict]:
    rows = []
    for conversation, run in zip(conversations, runs):
        for index, case in enumerate(conversation["turns"]):
            turn = run["turns"][index] if index < len(run["turns"]) else {"answer": None,
                                                                          "error": run.get("error", "not run")}
            scored = scorers.score_turn(case["checks"], turn)
            row = {
                "caseId": case["caseId"], "title": case["title"], "conversation": conversation["id"], "turn": index,
                "opportunityId": conversation["opportunityId"], "variant": conversation["variant"],
                "evidence": conversation["evidence"], "agent": run.get("agent"), "prompt": case["prompt"],
                "passed": scored["passed"], "checks": scored["results"],
                "expectedFocus": case.get("expectedFocus"),
                "observedFocus": scorers.classify_focus(turn.get("answer")) if index == 0 else None,
                "answer": turn.get("answer"), "error": turn.get("error"), "trace": turn.get("trace"),
                "seconds": turn.get("seconds"), "retries": turn.get("retries"),
            }
            if oai is not None and turn.get("answer"):
                row["judge"] = judge(oai, model, case["caseId"], case["prompt"], turn["answer"])
            rows.append(row)
    return rows


def summarize(rows: list[dict]) -> dict:
    first_turns = [r for r in rows if r["turn"] == 0 and r["expectedFocus"]]
    passed_focus = sorted({r["expectedFocus"] for r in rows if r["expectedFocus"] and r["passed"]})
    judged = [r["judge"]["score"] for r in rows if isinstance(r.get("judge", {}).get("score"), (int, float))]
    return {
        "cases": len(rows),
        "passed": sum(r["passed"] for r in rows),
        "failed": [r["caseId"] for r in rows if not r["passed"]],
        "distinctFocusesCorrectlyPrioritized": passed_focus,
        "focusByCase": {r["caseId"]: {"expected": r["expectedFocus"], "observed": r["observedFocus"]}
                        for r in first_turns},
        "repeatedApiCalls": sum((r["trace"] or {}).get("repeatedApiCalls", 0) for r in rows),
        "retries": sum(r.get("retries") or 0 for r in rows),
        "advisoryJudgeMean": round(sum(judged) / len(judged), 2) if judged else None,
    }


def print_report(rows: list[dict], summary: dict) -> None:
    print("\n" + "=" * 100)
    print(f"{'Case':<5} {'Result':<6} {'Expected':<14} {'Observed':<14} {'API':>4} {'FS':>3} {'Sec':>6}  Title")
    for r in rows:
        t = r["trace"] or {}
        judge_note = f"  judge {r['judge']['score']}" if r.get("judge") else ""
        print(f"{r['caseId']:<5} {'PASS' if r['passed'] else 'FAIL':<6} {str(r['expectedFocus'] or '-'):<14} "
              f"{str(r['observedFocus'] or '-'):<14} {len(t.get('apiCalls', [])):>4} {len(t.get('fileSearches', [])):>3} "
              f"{r['seconds'] or 0:>6}  {r['title']}{judge_note}")
        for check in r["checks"]:
            if not check["passed"]:
                print(f"        x {check['check']}: {check['detail']}")
    print("-" * 100)
    print(f"Passed {summary['passed']}/{summary['cases']}. Focus areas correctly prioritized: "
          f"{', '.join(summary['distinctFocusesCorrectlyPrioritized'])}")
    print(f"Repeated identical API calls: {summary['repeatedApiCalls']} | retries: {summary['retries']}"
          + (f" | advisory judge mean: {summary['advisoryJudgeMean']}" if summary["advisoryJudgeMean"] else ""))


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--cases", help="Comma-separated case IDs (default: all).")
    parser.add_argument("--version", help="Main agent version (default: pinned version).")
    parser.add_argument("--parallel", type=int, default=2, help="Conversations run concurrently (default 2; "
                        "higher values hit the model deployment's token rate limit).")
    parser.add_argument("--judge", action="store_true", help="Add the advisory LLM judge.")
    parser.add_argument("--keep-variants", action="store_true", help="Do not delete variant agents afterwards.")
    parser.add_argument("--validate-only", action="store_true", help="Validate the case file and evidence, then exit.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    common.configure_console()
    args = parse_args(argv)
    suite = scorers.load_cases()
    problems = scorers.validate_cases(suite)
    if problems:
        print("\n".join(problems), file=sys.stderr)
        return 2
    conversations = select(suite, set(args.cases.split(",")) if args.cases else None)
    try:
        preflight(conversations)
    except common.EvidenceError as exc:
        print(exc, file=sys.stderr)
        return 2
    if args.validate_only:
        print(f"EVALUATION CASES OK: {sum(len(c['turns']) for c in conversations)} cases in "
              f"{len(conversations)} conversations; opportunity evidence filings verified.")
        return 0

    config = common.load_config()
    try:
        settings = common.load_settings(require_tools_url=any(c["variant"] for c in conversations))
    except common.ConfigurationError as exc:
        print(exc, file=sys.stderr)
        return 2
    project = common.project_client(settings)
    oai = project.get_openai_client()
    state = common.load_state()

    name = config["agentName"]
    agents: dict[str | None, tuple[str, str | None]] = {None: (name, runner.resolve_version(name, args.version))}
    variants = sorted({c["variant"] for c in conversations if c["variant"]})
    for variant in variants:
        agents[variant] = create_agent.create(project, oai, settings, config, state, variant)

    print(f"Evaluating {name} version {agents[None][1]} on {settings['MODEL']}: "
          f"{sum(len(c['turns']) for c in conversations)} cases in {len(conversations)} conversations")
    normal = [c for c in conversations if not c.get("fault")]
    faulted = [c for c in conversations if c.get("fault")]
    results: dict[str, dict] = {}
    try:
        with ThreadPoolExecutor(max_workers=max(1, args.parallel)) as pool:
            for run in pool.map(lambda c: run_one(oai, c, agents), normal):
                results[run["conversation"]] = run
        for conversation in faulted:
            results[conversation["id"]] = run_faulted(oai, conversation, agents)
    finally:
        if not args.keep_variants:
            for variant in variants:
                create_agent.delete_agent(project, oai, state, agents[variant][0])
            common.save_state(state)
    runs = [results[c["id"]] for c in conversations]

    rows = score(conversations, runs, oai if args.judge else None, settings["MODEL"])
    summary = summarize(rows)
    print_report(rows, summary)

    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    out = RESULTS_DIR / f"eval-{stamp}.json"
    out.write_text(json.dumps({
        "runAt": stamp, "model": settings["MODEL"],
        "agent": {"name": name, "version": agents[None][1]},
        "instructionsSha256": common.sha256(common.read_instructions().encode("utf-8")),
        "variants": {v: {"name": agents[v][0], "version": agents[v][1]} for v in variants},
        "summary": summary, "cases": rows,
    }, indent=2) + "\n", encoding="utf-8")
    print(f"Wrote {out.relative_to(HERE.parent)}")
    return 0 if not summary["failed"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
