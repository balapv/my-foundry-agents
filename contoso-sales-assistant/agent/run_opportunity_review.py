"""Run an opportunity review against the Contoso Sales Assistant in one Foundry conversation.

Usage (from contoso-sales-assistant/):
    python agent/run_opportunity_review.py                       # hero prompt
    python agent/run_opportunity_review.py --hero-sequence       # hero prompt + the seller follow-ups
    python agent/run_opportunity_review.py --follow-up "Why aren't you telling me to focus on pricing?"
    python agent/run_opportunity_review.py --opportunity OPP-24050 \\
        --prompt "I'm meeting VanArsdel next week. What should I focus on?"

Every turn is plain seller text, exactly as Microsoft Copilot and Teams deliver it: nothing is attached.
The agent reads structured records and the opportunity's evidence documents through the Sales Operations
API and seller guidance through File Search. --opportunity only labels the conversation. The report lists
API calls, File Search queries and retrieved files, repeated calls, errors, latency and token usage.
No secrets are printed.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

import common  # noqa: E402

HERO_PROMPT = "I'm meeting Northstar tomorrow. What should I focus on to move this deal forward?"
HERO_FOLLOW_UPS = [
    "Why aren't you telling me to focus on pricing?",
    "What should I ask Morgan tomorrow?",
    "What outcome should I leave the meeting with?",
]
RETRYABLE = ("RateLimit", "Timeout", "APIConnection", "InternalServer", "ServiceUnavailable")
RETRY_WAITS = (10, 20, 40)


def send(oai, conversation_id: str, message: str, agent_name: str, version: str | None, retries: int = len(RETRY_WAITS)):
    attempt = 0
    while True:
        try:
            return oai.responses.create(conversation=conversation_id, input=message,
                                        include=["file_search_call.results"],
                                        extra_body=common.agent_reference(agent_name, version)), attempt
        except Exception as exc:
            if attempt >= retries or not any(k in type(exc).__name__ for k in RETRYABLE):
                raise
            time.sleep(RETRY_WAITS[min(attempt, len(RETRY_WAITS) - 1)])
            attempt += 1


def run_conversation(oai, agent_name: str, version: str | None, opportunity_id: str, prompts: list[str],
                     echo: bool = True) -> dict:
    """Run prompts[0], then each follow-up, as plain text in one fresh conversation."""
    conversation = oai.conversations.create(metadata={"opportunity": opportunity_id, "demo": "contoso-sales-assistant"})
    turns = []
    for index, prompt in enumerate(prompts):
        started = time.perf_counter()
        turn = {"prompt": prompt}
        try:
            response, retries = send(oai, conversation.id, prompt, agent_name, version)
            turn.update({"answer": common.final_text(response), "trace": common.trace(response), "retries": retries})
        except Exception as exc:  # a failed turn is reported, not hidden
            turn.update({"answer": None, "error": f"{type(exc).__name__}: {str(exc)[:300]}"})
        turn["seconds"] = round(time.perf_counter() - started, 1)
        turns.append(turn)
        if echo:
            print_turn(index, turn)
        if turn.get("error"):
            break
    return {"opportunityId": opportunity_id, "agent": {"name": agent_name, "version": version},
            "conversationId": conversation.id, "turns": turns}


def print_turn(index: int, turn: dict) -> None:
    print("=" * 100)
    print(f"Turn {index + 1}: {turn['prompt']}  ({turn['seconds']} s)")
    print("-" * 100)
    if turn.get("error"):
        print(f"ERROR: {turn['error']}")
        return
    print(turn["answer"])
    print("-" * 100)
    t = turn["trace"]
    for call in t["apiCalls"]:
        print(f"API    {call['operation']} {json.dumps(call['arguments'])}"
              + (f"  -> error {call['errorCode']}" if call["errorCode"] else ""))
    for search in t["fileSearches"]:
        retrieved = sorted({r["file"] for r in search["results"] if r["file"]})
        print(f"SEARCH {search['queries']} -> {len(search['results'])} results from {retrieved}")
    print(f"Repeated identical API calls: {t['repeatedApiCalls']} | retries: {turn.get('retries', 0)} | usage: {t['usage']}")


def resolve_version(name: str, explicit: str | None) -> str | None:
    """Explicit version, else the pinned/recorded version; None lets the endpoint's version selector decide."""
    if explicit:
        return explicit
    record = common.load_state()["agents"].get(name, {})
    return record.get("pinnedVersion") or record.get("version")


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--opportunity", default=common.HERO_OPPORTUNITY)
    parser.add_argument("--prompt", default=HERO_PROMPT)
    parser.add_argument("--follow-up", action="append", default=[], help="Follow-up question (repeatable).")
    parser.add_argument("--hero-sequence", action="store_true", help="Append the three hero follow-up questions.")
    parser.add_argument("--agent", help="Agent name (default: agentName from config).")
    parser.add_argument("--version", help="Agent version (default: pinned version in .foundry-state.json).")
    parser.add_argument("--json", metavar="PATH", help="Also write the transcript and trace to PATH.")
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    common.configure_console()
    args = parse_args(argv)
    config = common.load_config()
    name = args.agent or config["agentName"]
    prompts = [args.prompt] + (HERO_FOLLOW_UPS if args.hero_sequence else []) + args.follow_up
    try:
        settings = common.load_settings(require_tools_url=False)
    except common.ConfigurationError as exc:
        print(exc, file=sys.stderr)
        return 2
    oai = common.project_client(settings).get_openai_client()
    version = resolve_version(name, args.version)
    print(f"Agent {name} version {version or '(endpoint selector)'} | opportunity {args.opportunity} | plain-text turns")
    result = run_conversation(oai, name, version, args.opportunity, prompts)
    if args.json:
        Path(args.json).parent.mkdir(parents=True, exist_ok=True)
        Path(args.json).write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
        print(f"Wrote {args.json}")
    return 0 if all(not t.get("error") for t in result["turns"]) else 1


if __name__ == "__main__":
    raise SystemExit(main())
