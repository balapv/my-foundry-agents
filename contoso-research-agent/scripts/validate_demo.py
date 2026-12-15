"""Readiness check for the Contoso Research demo.

The recorded demo uses the Copilot-harness agent (Architecture B, `contoso-research-harness`); the
Architecture A agent (`contoso-research-agent`) remains the validated baseline and fallback, and the default
agent checks below still cover it.

Modes:
    python scripts/validate_demo.py            # offline (default): evidence, manifest, instructions, corpus,
                                               # agent config, evaluation definitions, recorded-demo package,
                                               # hygiene, offline tests
    python scripts/validate_demo.py --live     # + the saved Foundry agent matches the expected config and the
                                               # pinned (selected) version is the state version
    python scripts/validate_demo.py --smoke    # + one live hero question (no follow-ups; ~1.5 minutes)
    python scripts/validate_demo.py --harness  # + offline checks of the Copilot-harness recording candidate
    python scripts/validate_demo.py --harness --live
                                               # + live: served harness candidate version, harness, skill,
                                               # tools, approved corpus, model and hashes

The normal command never starts research. The full Phase 2 evaluation suite is run explicitly with
agents/final/run_research.py and evaluation/phase2.py.

Ends with RESEARCH DEMO READY or RESEARCH DEMO NOT READY (with --harness, the candidate checks count too and
HARNESS CANDIDATE READY / NOT READY is printed first).
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "evaluation"))
PY = sys.executable
INSTRUCTIONS = ROOT / "agents" / "final" / "instructions.md"
LEAKAGE = ["data center", "data-center", "datacenter", "cooling", "energy", "breeze", "design partner",
           "design-partner", "market estimates are very different"]
OUTCOMES = {"invest", "pilot", "pause", "do-not-invest"}
DEMO_FILES = ["demo/demo-script.md", "demo/slides.md", "demo/recording-checklist.md", "demo/source-preflight.md",
              "demo/fallback-transcript.md", "demo/fallback-transcript-architecture-a.md", "demo/capture-list.md",
              "demo/assets/architecture.svg", "demo/assets/architecture.png"]
HARNESS_AGENT = "contoso-research-harness"
RAW_SOURCE_MARKER = re.compile(r"hsrc_|【source:")
DEMO_PROMPTS = [
    "Should Contoso invest in an AI solution that reduces data-center energy and cooling costs? Give me a "
    "recommendation supported by current market evidence and our internal customer evidence.",
    "These market estimates are very different. Which one should I trust?",
    "What evidence would change your recommendation?",
    "Design the pilot.",
]
FALLBACK_LABEL = "Validated previous run — not live"
PRIVATE_ID = re.compile(r"\b(resp|conv|vs|asst|thread)_[A-Za-z0-9]{8,}|"
                        r"[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}|\b[0-9a-f]{64}\b", re.I)
SLIDE1_FORBIDDEN = re.compile(r"\d|%|\$|\bpilot\b|\binvest(ment)?\b|recommend|\bmedium\b", re.I)


def png_size(path: Path) -> tuple[int, int] | None:
    data = path.read_bytes()[:24]
    if len(data) < 24 or data[:8] != b"\x89PNG\r\n\x1a\n" or data[12:16] != b"IHDR":
        return None
    return int.from_bytes(data[16:20], "big"), int.from_bytes(data[20:24], "big")


def demo_package_problems(root: Path = ROOT) -> list[str]:
    """Offline structural checks for the recorded-demo package. Returns a list of problems (empty = ok)."""
    import xml.etree.ElementTree as ET

    problems = [f"missing {name}" for name in DEMO_FILES if not (root / name).is_file()]
    if problems:
        return problems
    read = lambda name: (root / name).read_text(encoding="utf-8")  # noqa: E731

    script = read("demo/demo-script.md")
    problems += [f"demo script missing prompt: {p[:40]}" for p in DEMO_PROMPTS if p not in script]
    for marker in ["~2½ minutes later", "same research session", "ahead of the recording", "What not to say",
                   HARNESS_AGENT, "strategy-research"]:
        if marker not in script:
            problems.append(f"demo script missing '{marker}'")

    slides = read("demo/slides.md")
    if len(re.findall(r"^## Slide \d", slides, re.M)) != 2:
        problems.append("slides.md must specify exactly two slides")
    slide1 = slides.split("## Slide 1", 1)[-1].split("## Slide 2", 1)[0]
    visible = [line.strip("* ") for line in slide1.splitlines() if line.startswith("**")]
    leaked = [line for line in visible if SLIDE1_FORBIDDEN.search(line)]
    if not visible or leaked:
        problems.append(f"slide 1 visible text must not contain numbers or the recommendation: {leaked}")

    fallback = read("demo/fallback-transcript.md")
    if FALLBACK_LABEL not in fallback:
        problems.append("fallback transcript is not labelled as a validated previous run")
    problems += [f"fallback transcript missing prompt: {p[:40]}" for p in DEMO_PROMPTS if p not in fallback]
    for name in ["demo/fallback-transcript.md", "demo/source-preflight.md", "demo/demo-script.md"]:
        if PRIVATE_ID.search(read(name)):
            problems.append(f"{name} contains a response/conversation/vector-store ID, GUID or full hash")
    if re.search(r"\b9 of 11\b", fallback):
        problems.append("fallback transcript contains the stale '9 of 11' count")
    if HARNESS_AGENT not in fallback:
        problems.append(f"primary fallback transcript must be the {HARNESS_AGENT} run")
    if RAW_SOURCE_MARKER.search(fallback):
        problems.append("fallback transcript contains raw harness source markers")
    fallback_a = read("demo/fallback-transcript-architecture-a.md")
    if FALLBACK_LABEL not in fallback_a or "Architecture A" not in fallback_a:
        problems.append("Architecture A fallback must stay labelled as the Architecture A validated previous run")
    if HARNESS_AGENT not in read("demo/recording-checklist.md"):
        problems.append(f"recording checklist must select {HARNESS_AGENT}")
    slide2 = slides.split("## Slide 2", 1)[-1]
    for label in ["strategy-research", "Copilot harness", "Web Search", "File Search", "Product leader decides"]:
        if label not in slide2:
            problems.append(f"slide 2 missing '{label}'")

    try:
        svg = ET.parse(root / "demo/assets/architecture.svg").getroot()
        if not svg.tag.endswith("svg"):
            problems.append("architecture.svg root is not <svg>")
    except ET.ParseError as exc:
        problems.append(f"architecture.svg does not parse: {exc}")
    svg_text = read("demo/assets/architecture.svg")
    for label in ["Copilot harness", "strategy-research", "Research Skill", "Web Search", "File Search",
                  "Product leader decides"]:
        if label not in svg_text:
            problems.append(f"architecture.svg missing '{label}'")
    if re.search(r"deep research|Architecture [AB]\b", svg_text, re.I):
        problems.append("architecture.svg must show the final harness architecture only")
    if png_size(root / "demo/assets/architecture.png") != (1600, 900):
        problems.append("architecture.png must be a 1600x900 PNG")
    for shot in sorted((root / "demo/assets").rglob("*.png")):
        if png_size(shot) is None:
            problems.append(f"{shot.name} is not a valid PNG")
    return problems


def check(name: str, ok: bool, detail: str = "") -> bool:
    print(f"  [{'PASS' if ok else 'FAIL'}] {name}{' - ' + detail if detail else ''}")
    return ok


def run(args: list[str], timeout: int = 900) -> subprocess.CompletedProcess:
    return subprocess.run(args, cwd=ROOT, capture_output=True, text=True, timeout=timeout,
                          env={**os.environ, "PYTHONIOENCODING": "utf-8"})


def offline() -> bool:
    print("Offline checks")
    results = []
    evidence = run([PY, "internal-evidence/build_evidence.py", "--check"])
    last = (evidence.stdout + evidence.stderr).strip().splitlines()
    results.append(check("internal evidence PDFs + manifest are deterministic and current", evidence.returncode == 0,
                         last[-1] if last else ""))

    from phase2 import STALE_COUNT, manifest, pdf_pages

    docs = manifest()["documents"]
    results.append(check("manifest lists exactly six internal documents", len(docs) == 6, str(len(docs))))
    interviews = " ".join(pdf_pages("customer-interviews"))
    results.append(check("corrected customer-interest count (10 of 11) in built PDF",
                         "10 of 11" in interviews and not STALE_COUNT.search(interviews)))

    text = INSTRUCTIONS.read_text(encoding="utf-8")
    leaked = [t for t in LEAKAGE if t in text.lower()]
    results.append(check("final instructions have no hero/domain leakage", not leaked, ", ".join(leaked)))
    results.append(check("final instructions require plan-first and internal attribution",
                         "## Research plan first" in text and "## Internal attribution" in text
                         and "Never invent a document, title or page number" in text))

    from agents.common import evidence_pdfs
    from agents.final import create_agent

    corpus = sorted(p.name for p in evidence_pdfs())
    results.append(check("File Search corpus is the six internal PDFs only",
                         corpus == sorted(f"{d['documentId']}.pdf" for d in docs)
                         and sorted(p.name for p in (ROOT / "internal-evidence").glob("*.pdf")) == corpus))
    source = (ROOT / "agents" / "final" / "create_agent.py").read_text(encoding="utf-8")
    results.append(check("agent config: prompt agent, Web Search + File Search, no harness",
                         create_agent.EXPECTED_TOOLS == ["web_search", "file_search"]
                         and "PromptAgentDefinition(" in source
                         and not re.search(r"MicrosoftCopilotHarness|toolset|CodeInterpreterTool|HostedAgent", source)))

    cases = json.loads((ROOT / "evaluation" / "phase2-cases.json").read_text(encoding="utf-8"))
    outcomes = {c["expected"]["recommendation"] for c in cases["generalization"]} | {cases["hero"]["expected"]["recommendation"]}
    results.append(check("evaluation definitions cover invest / pilot / pause / do-not-invest", outcomes == OUTCOMES,
                         ", ".join(sorted(outcomes))))
    results.append(check("contradiction types defined", len(cases["contradictionTypes"]) >= 7,
                         str(len(cases["contradictionTypes"]))))

    problems = demo_package_problems()
    results.append(check("recorded-demo package (script, slides, checklist, preflight, fallback, assets)",
                         not problems, "; ".join(problems)))
    tests = run([PY, "-m", "pytest", "-p", "no:cacheprovider", "-o", "addopts=", "-q"])
    summary = next((line for line in reversed(tests.stdout.splitlines()) if re.search(r"\d+ (passed|failed)", line)), "")
    results.append(check("offline tests (incl. hygiene)", tests.returncode == 0, summary))
    if tests.returncode != 0:
        print(tests.stdout[-3000:])
    return all(results)


def live() -> bool:
    print("Live checks")
    from agents.final import create_agent

    try:
        findings = create_agent.verify()
    except Exception as exc:  # noqa: BLE001
        return check("final agent exists and matches config", False, f"{type(exc).__name__}: {str(exc)[:200]}")
    detail = (f"{findings.get('name')} v{findings.get('version')} pinned={findings.get('pinnedVersions')} "
              f"model={findings.get('model')} "
              f"tools={findings.get('tools')} files={len(findings.get('vectorStoreFiles') or [])} "
              f"instructionsMatch={findings.get('instructionsMatch')} harness={findings.get('harness')}")
    return check("final agent exists and matches config", bool(findings.get("ok")), findings.get("error") or detail)


def smoke() -> bool:
    print("Smoke (one hero question, no follow-ups)")
    result = run([PY, "agents/final/run_research.py", "--label", "smoke", "--case", "hero", "--no-followups"],
                 timeout=1500)
    lines = [line for line in result.stdout.splitlines() if line.strip()]
    for line in lines[-3:]:
        print(f"    {line}")
    path = ROOT / "evaluation" / "results" / "final" / "smoke.json"
    ok = result.returncode == 0 and path.exists()
    if ok:
        from phase2 import classify_confidence, classify_recommendation

        record = json.loads(path.read_text(encoding="utf-8"))
        turn = record["turns"][0]
        text = turn.get("text") or ""
        counts = turn.get("toolCounts") or {}
        ok = (turn.get("status") == "completed" and counts.get("web_search", 0) > 0 and counts.get("file_search", 0) > 0
              and classify_recommendation(text) is not None and classify_confidence(text) is not None)
        return check("hero smoke completed with web + file search, recommendation and confidence", ok,
                     f"{turn.get('latencySeconds')}s web={counts.get('web_search')} file={counts.get('file_search')} "
                     f"rec={classify_recommendation(text)} conf={classify_confidence(text)}")
    return check("hero smoke", False, (result.stderr or "")[-300:])


SKILL_LEAKAGE = LEAKAGE + ["contoso", "iea", "lbnl", "uptime", "deepmind", "426"]


def harness_offline_problems(root: Path = ROOT) -> list[str]:
    """Offline checks that the committed harness candidate is consistent and Architecture A is untouched."""
    import hashlib

    from agents.harness import create_agent as harness

    sha = lambda p: hashlib.sha256(p.read_bytes().replace(b"\r\n", b"\n")).hexdigest()  # noqa: E731
    m = harness.candidate_manifest()
    problems = []
    if m["agent"] == m["control"]["agent"]:
        problems.append("candidate agent name must differ from frozen Architecture A")
    if m["harness"] != harness.HARNESS_TYPE or m["tools"] != harness.EXPECTED_TOOLS or not m["copilotBuiltinsDisabled"]:
        problems.append("manifest harness/tools do not match agents/harness/create_agent.py")
    if m["instructionsSha256"] != harness.instructions_sha256():
        problems.append("harness instructions changed since the candidate was created")
    if m["skillSha256"] != harness.skill_sha256():
        problems.append("Research Skill changed since the candidate was created")
    if sha(INSTRUCTIONS) != m["control"]["instructionsSha256"]:
        problems.append("frozen Architecture A instructions changed")
    skill_text = harness.SKILL_PATH.read_text(encoding="utf-8").replace("\r\n", "\n")
    if not skill_text.startswith(f"---\nname: {m['skill']['name']}\n"):
        problems.append("SKILL.md frontmatter name does not match the candidate skill")
    leaked = [t for t in SKILL_LEAKAGE if re.search(rf"\b{re.escape(t)}\b", skill_text.lower())]
    if leaked:
        problems.append(f"Research Skill is not generic: {leaked}")
    source = (root / "agents" / "harness" / "create_agent.py").read_text(encoding="utf-8")
    if "MicrosoftCopilotHarness()" not in source or "SkillReference(" not in source:
        problems.append("harness create_agent.py no longer attaches the harness and skill")
    return problems


def harness_live() -> bool:
    from agents.harness import create_agent as harness

    try:
        f = harness.verify()
    except Exception as exc:  # noqa: BLE001
        return check("harness candidate served and matches config", False, f"{type(exc).__name__}: {str(exc)[:200]}")
    detail = (f"{f.get('name')} v{f.get('version')} pinned={f.get('pinnedVersions')} model={f.get('model')} "
              f"harness={f.get('harnessType')} skill={f.get('skillName')} v{f.get('skillVersion')} "
              f"tools={f.get('tools')} files={len(f.get('vectorStoreFiles') or [])} "
              f"corpusMatches={f.get('vectorStoreMatchesApprovedPdfs')} manifest={f.get('matchesCommittedManifest')}")
    return check("harness candidate served and matches config", bool(f.get("ok")), f.get("error") or detail)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--live", action="store_true", help="verify the saved Foundry agent configuration")
    parser.add_argument("--smoke", action="store_true", help="run one live hero question")
    parser.add_argument("--harness", action="store_true", help="also check the Copilot-harness recording candidate")
    args = parser.parse_args()
    ok = offline()
    if args.live or args.smoke:
        ok = live() and ok
    if args.smoke:
        ok = smoke() and ok
    if args.harness:
        print("Harness candidate checks")
        problems = harness_offline_problems()
        harness_ok = check("harness candidate manifest, hashes, generic skill, frozen A", not problems,
                           "; ".join(problems))
        if args.live:
            harness_ok = harness_live() and harness_ok
        print("HARNESS CANDIDATE READY" if harness_ok else "HARNESS CANDIDATE NOT READY")
        ok = ok and harness_ok
    print("RESEARCH DEMO READY" if ok else "RESEARCH DEMO NOT READY")
    sys.exit(0 if ok else 1)


if __name__ == "__main__":
    main()
