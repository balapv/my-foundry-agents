"""Exercise the temporary publishing-test agent through the Foundry Responses endpoint.

This is the automated half of the feasibility check: it proves the agent version that will receive
Microsoft Copilot/Teams traffic can call its OpenAPI tool, use File Search and keep multi-turn context.
The Copilot/Teams half is manual (same prompts, see publishing/README.md).

Usage (from contoso-sales-assistant/):
    python publishing/validate_publish_test_agent.py            # agent endpoint (version selected by the pin)
    python publishing/validate_publish_test_agent.py --version N  # explicit agent version reference
"""

from __future__ import annotations

import argparse
import json
import sys
import time

from common import (
    EXPECTED,
    TEST_PROMPTS,
    ConfigurationError,
    agent_reference,
    configure_console,
    load_settings,
    load_state,
    project_client,
    save_state,
)


def tool_calls(response) -> list[str]:
    kinds = []
    for item in response.output or []:
        kind = getattr(item, "type", None)
        if kind and kind not in ("message", "reasoning"):
            kinds.append(kind)
    return kinds


def ask(oai, reference: dict, prompt: str, conversation_id: str) -> dict:
    started = time.perf_counter()
    response = oai.responses.create(input=prompt, conversation=conversation_id, extra_body=reference)
    return {"prompt": prompt, "answer": response.output_text, "toolCalls": tool_calls(response),
            "seconds": round(time.perf_counter() - started, 1), "status": response.status}


def main() -> int:
    configure_console()
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--version", default=None, help="Agent version to reference explicitly.")
    args = parser.parse_args()
    try:
        settings = load_settings(require_tools_url=False)
    except ConfigurationError as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1
    oai = project_client(settings).get_openai_client()
    reference = agent_reference(settings["PUBLISH_TEST_AGENT_NAME"], args.version)
    conversation = oai.conversations.create()
    results = {}
    for key in ("identity", "tool", "file_search", "follow_up"):
        results[key] = ask(oai, reference, TEST_PROMPTS[key], conversation.id)
        print(f"\n[{key}] {results[key]['seconds']}s tools={results[key]['toolCalls']}\n{results[key]['answer']}")

    checks = {
        "tool": "openapi_call" in results["tool"]["toolCalls"]
                and all(v.lower() in results["tool"]["answer"].lower() for v in EXPECTED["tool"]),
        "file_search": "file_search_call" in results["file_search"]["toolCalls"]
                       and all(v in results["file_search"]["answer"] for v in EXPECTED["file_search"]),
        "follow_up": all(v in results["follow_up"]["answer"] for v in EXPECTED["follow_up"]),
    }
    state = load_state()
    state["endpointValidation"] = {"version": args.version or "endpoint-selected", "checks": checks,
                                   "seconds": {k: v["seconds"] for k, v in results.items()}}
    save_state(state)
    print("\n" + json.dumps(checks, indent=2))
    ok = all(checks.values())
    print("PUBLISH TEST AGENT ENDPOINT OK" if ok else "PUBLISH TEST AGENT ENDPOINT FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
