"""Phase 1 validation for the Contoso Research Agent bake-off.

Modes:
    python scripts/validate_phase1.py            # offline (default): evidence determinism, skill, tests
    python scripts/validate_phase1.py --live     # + live configuration and a short A and B smoke check
    python scripts/validate_phase1.py --bakeoff  # + print the full bake-off command sequence (does not run it)

The deep-research benchmark is never executed by this script. It is expensive and multi-minute;
run benchmarks/deep_research.py explicitly when needed.

Ends with PHASE 1 VALIDATION PASSED or PHASE 1 VALIDATION FAILED.
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
PY = sys.executable

BAKEOFF_COMMANDS = [
    "python agents/basic/create_agent.py",
    "python agents/harness/create_agent.py",
    "python benchmarks/deep_research.py --setup",
    *[f"python agents/basic/run_research.py --label hero-{i}" for i in (1, 2, 3)],
    *[f"python agents/harness/run_research.py --label hero-{i}" for i in (1, 2, 3)],
    *[f"python benchmarks/deep_research.py --label hero-{i}" for i in (1, 2)],
    "python agents/basic/run_research.py --label ablation-no-internal --variant nofile --no-followups",
    "python agents/basic/run_research.py --label ablation-no-web --variant noweb --no-followups",
    "python agents/harness/run_research.py --label ablation-no-internal --variant nofile --no-followups",
    "python agents/harness/run_research.py --label ablation-no-web --variant noweb --no-followups",
    "python agents/harness/run_research.py --label skill-mini --case skill-mini --no-followups",
    "python agents/basic/run_research.py --label fixture-probe --case fixture-probe --no-followups",
    "python agents/harness/run_research.py --label fixture-probe --case fixture-probe --no-followups",
    "python benchmarks/deep_research.py --label fixture-probe --case fixture-probe --no-followups",
    "python scripts/feasibility.py",
    "python evaluation/evaluate.py --print",
    "python evaluation/compare.py",
]


def check(name: str, ok: bool, detail: str = "") -> bool:
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}{' - ' + detail if detail else ''}")
    return ok


def run(args: list[str], timeout: int = 900) -> subprocess.CompletedProcess:
    return subprocess.run(args, cwd=ROOT, capture_output=True, text=True, timeout=timeout,
                          env={**__import__("os").environ, "PYTHONIOENCODING": "utf-8"})


def offline() -> bool:
    print("Offline checks")
    results = []
    evidence = run([PY, "internal-evidence/build_evidence.py", "--check"])
    results.append(check("internal evidence is deterministic and up to date", evidence.returncode == 0,
                         (evidence.stdout + evidence.stderr).strip().splitlines()[-1:] and
                         (evidence.stdout + evidence.stderr).strip().splitlines()[-1] or ""))
    skill = (ROOT / "skills" / "research" / "SKILL.md").read_text(encoding="utf-8").lower()
    leaked = [t for t in ("data center", "data-center", "cooling", "energy", "contoso") if t in skill]
    results.append(check("research skill is generic", not leaked, ", ".join(leaked)))
    tests = run([PY, "-m", "pytest", "-p", "no:cacheprovider", "-o", "addopts=", "-q"])
    summary = next((line for line in reversed(tests.stdout.splitlines()) if re.search(r"\d+ (passed|failed)", line)), "")
    results.append(check("offline test suite", tests.returncode == 0, summary))
    if tests.returncode != 0:
        print(tests.stdout[-3000:])
    return all(results)


def live() -> bool:
    print("Live checks")
    from agents.common import load_state, project_client

    results = []
    state = load_state()
    for arch in ("basic", "harness"):
        agents = (state.get(arch) or {}).get("agents") or {}
        results.append(check(f"{arch}: agent variants recorded", {"main", "nofile", "noweb"} <= set(agents)))
    results.append(check("harness: research skill uploaded", bool((state.get("harness") or {}).get("skill"))))
    results.append(check("deep-research: vector store recorded", bool((state.get("deep-research") or {}).get("vector_store_id"))))
    project = project_client()
    for arch in ("basic", "harness"):
        agent = ((state.get(arch) or {}).get("agents") or {}).get("main")
        if not agent:
            continue
        try:
            remote = project.agents.get(agent_name=agent["name"])
            results.append(check(f"{arch}: agent exists in Foundry", remote is not None))
            oai = project.get_openai_client(agent_name=agent["name"]).with_options(timeout=600)
            conversation = oai.conversations.create()
            resp = oai.responses.create(conversation=conversation.id,
                                        input="Smoke test: reply with the word READY only. Do not use tools.")
            results.append(check(f"{arch}: smoke response", resp.status == "completed" and "READY" in (resp.output_text or ""),
                                 resp.status))
        except Exception as exc:  # noqa: BLE001
            results.append(check(f"{arch}: live smoke", False, f"{type(exc).__name__}: {str(exc)[:200]}"))
    return all(results)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--live", action="store_true")
    parser.add_argument("--bakeoff", action="store_true")
    args = parser.parse_args()
    ok = offline()
    if args.live:
        ok = live() and ok
    if args.bakeoff:
        print("Bake-off command sequence (run explicitly; incurs model and web search cost):")
        for command in BAKEOFF_COMMANDS:
            print(f"  {command}")
    print("PHASE 1 VALIDATION PASSED" if ok else "PHASE 1 VALIDATION FAILED")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
