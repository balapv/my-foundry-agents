"""Recording-readiness check for the Contoso Sales Assistant demo.

Confirms that the frozen, validated baseline is still in place before a recording session, without
running the evaluation suite. It never builds a Microsoft 365 package, never publishes, and never
changes the agent, its endpoint or its knowledge.

Usage (from contoso-sales-assistant/):
  .venv\\Scripts\\python.exe scripts\\validate_demo.py --quick                    # offline only
  .venv\\Scripts\\python.exe scripts\\validate_demo.py --published --quick        # + Foundry record and Sales API (no model calls)
  .venv\\Scripts\\python.exe scripts\\validate_demo.py --published --quick --live # + one direct agent smoke call

Without --quick the offline pytest suite also runs. The command ends with SALES DEMO READY or
SALES DEMO NOT READY.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
REPO_ROOT = ROOT.parent
sys.path.insert(0, str(ROOT / "agent"))

import common  # noqa: E402

# publishing/ has its own common.py, so load the read-only Phase 3 checker by path.
_spec = importlib.util.spec_from_file_location("check_final_readiness",
                                               ROOT / "publishing" / "check_final_readiness.py")
readiness = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(readiness)

Result = tuple[str, bool, str]

FROZEN_VERSION = "3"
EXPECTED_OPERATIONS = ("get_account", "get_opportunity", "get_opportunity_evidence", "get_product_configuration",
                       "get_sales_activities", "get_stakeholders")
BUILD_CHECKS = (
    ("Synthetic sales data is deterministic", "data/generate_data.py"),
    ("Opportunity evidence is deterministic", "evidence/build_evidence.py"),
    ("OpenAPI definition is current", "tools/build_openapi.py"),
    ("Seller-guidance knowledge is current", "knowledge/build_pdfs.py"),
    ("Evaluation evidence is current", "evaluation/build_eval_evidence.py"),
)
DEMO_FILES = (
    "demo/demo-script.md", "demo/slides.md", "demo/recording-checklist.md", "demo/setup-checklist.md",
    "demo/troubleshooting.md", "demo/fallback-transcript.md",
    "demo/assets/01-copilot-agent-start.png", "demo/assets/02-hero-operations-recommendation.png",
    "demo/assets/03-why-not-pricing.png", "demo/assets/04-morgan-questions.png",
    "demo/assets/architecture.png", "demo/assets/architecture.svg",
)
PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
LOCAL_STATE = (".env", ".foundry-state.json", "publishing/.publish-state.json", "publishing/.final-publish-state.json",
               "publishing/.runtime/", ".deploy/", "evaluation/results/")
OTHER_DEMOS = ("contoso" + "-air-customer-care", "contoso" + "-claims-processing")
GUID = r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}"
SENSITIVE_PATTERNS = {
    "storage account key": re.compile(r"AccountKey=[A-Za-z0-9+/]{20,}"),
    "SAS signature": re.compile(r"[?&]sig=[A-Za-z0-9%]{20,}"),
    "private key": re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE" + r" KEY-----"),
    "GitHub token": re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}"),
    "JWT": re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),
    "credential assignment": re.compile(
        r"(?i)\b(?:password|passwd|secret|api[_-]?key|client[_-]?secret|access[_-]?token)\s*[:=]\s*['\"][^'\"\s]{8,}['\"]"),
    "Azure subscription path": re.compile(r"/subscriptions/" + GUID),
    "Foundry resource endpoint": re.compile(r"\b[a-z0-9-]+\.services\.ai\.azure\.com", re.I),
    "Container Apps host": re.compile(r"\b[a-z0-9-]+\.[a-z0-9-]+\.[a-z0-9-]+\.azurecontainerapps\.io", re.I),
    "Teams install link": re.compile(r"teams\.microsoft\.com/l/", re.I),
    "Microsoft 365 Copilot link": re.compile(r"m365\.cloud\.microsoft/", re.I),
    "Microsoft 365 title or app ID": re.compile(r"(?i)\b(?:titleId|teamsAppId|appId)\b\W{1,4}" + GUID),
}
TEXT_SUFFIXES = {".py", ".json", ".md", ".txt", ".ini", ".example", ".gitignore", ".ps1", ".sh", ".yaml", ".yml",
                 ".svg"}


def git(*args: str, cwd: Path = ROOT) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=False)


def committable_files() -> list[Path]:
    listed = git("ls-files", "--cached", "--others", "--exclude-standard", "-z", ".")
    return sorted(ROOT / name for name in listed.stdout.split("\0")
                  if name and (ROOT / name).is_file() and "__pycache__" not in name)


def scan_text(text: str) -> list[str]:
    """Return the labels of secret or private-identifier patterns found in text (pure, unit-tested)."""
    return [label for label, pattern in SENSITIVE_PATTERNS.items() if pattern.search(text)]


def check_demo_files(root: Path = ROOT) -> Result:
    """Every recording artifact exists; images carry valid headers (pure over the file system, unit-tested)."""
    problems = []
    for name in DEMO_FILES:
        path = root / name
        if not path.is_file() or path.stat().st_size == 0:
            problems.append(f"missing {name}")
        elif name.endswith(".png") and not path.read_bytes().startswith(PNG_SIGNATURE):
            problems.append(f"{name} is not a PNG")
        elif name.endswith(".svg") and "<svg" not in path.read_text(encoding="utf-8")[:500]:
            problems.append(f"{name} is not an SVG")
    return ("Demo package files present", not problems, "; ".join(problems) or f"{len(DEMO_FILES)} files")


def evaluate_health(payload: dict) -> Result:
    """Interpret the Sales Operations API /health payload (pure, unit-tested)."""
    ok = payload.get("status") == "ok" and payload.get("accounts", 0) >= 30 and payload.get("opportunities", 0) >= 60 \
        and payload.get("evidenceDocuments", 0) > 0
    detail = (f"records as of {payload.get('recordsAsOf')}, {payload.get('accounts')} accounts, "
              f"{payload.get('opportunities')} opportunities, {payload.get('evidenceDocuments')} evidence documents")
    return ("Sales Operations API healthy", ok, detail)


def check_frozen_version(agent: dict) -> Result:
    """The endpoint still serves the frozen, validated version (pure, unit-tested)."""
    rules = ((agent.get("agent_endpoint") or {}).get("version_selector") or {}).get("version_selection_rules") or []
    pins = [(r.get("agent_version"), r.get("traffic_percentage")) for r in rules]
    return (f"Endpoint serves frozen version {FROZEN_VERSION} at 100%", pins == [(FROZEN_VERSION, 100)],
            ", ".join(f"v{v} at {p}%" for v, p in pins) or "no version pin")


def verdict(results: list[Result]) -> str:
    return "SALES DEMO READY" if results and all(ok for _, ok, _ in results) else "SALES DEMO NOT READY"


def check_builds() -> list[Result]:
    results = []
    for label, script in BUILD_CHECKS:
        run = subprocess.run([sys.executable, str(ROOT / script), "--check"], cwd=ROOT, capture_output=True,
                             text=True, encoding="utf-8", errors="replace", check=False)
        tail = (run.stdout + run.stderr).strip().splitlines()
        results.append((label, run.returncode == 0, tail[-1][:100] if tail else f"exit {run.returncode}"))
    return results


def check_operations() -> Result:
    operations = readiness.committed_operations()
    return ("Six Sales Operations API operations (read-only)", tuple(operations) == EXPECTED_OPERATIONS,
            ", ".join(operations))


def check_hygiene() -> list[Result]:
    hits = []
    for path in committable_files():
        if path.suffix in TEXT_SUFFIXES or path.name in TEXT_SUFFIXES:
            if path.resolve() == Path(__file__).resolve():
                continue  # this file holds the patterns themselves
            hits += [f"{path.relative_to(ROOT).as_posix()}: {label}"
                     for label in scan_text(path.read_text(encoding="utf-8", errors="replace"))]
    not_ignored = [entry for entry in LOCAL_STATE
                   if git("check-ignore", "-q", "--no-index", entry + "probe" if entry.endswith("/") else entry)
                   .returncode != 0]
    tracked = git("ls-files", "--cached", "--", *LOCAL_STATE).stdout.split()
    other = git("status", "--porcelain", "--", *OTHER_DEMOS, cwd=REPO_ROOT).stdout.strip()
    other += git("diff", "--name-only", "HEAD", "--", *OTHER_DEMOS, cwd=REPO_ROOT).stdout.strip()
    return [
        ("No secrets, private endpoints or install links", not hits, "; ".join(hits[:5]) or "clean"),
        ("Local state, publish state and evaluation output ignored", not not_ignored and not tracked,
         "; ".join(not_ignored + tracked) or "ok"),
        ("Other demos unchanged", not other, other[:120] or "clean"),
    ]


def check_pytest() -> Result:
    run = subprocess.run([sys.executable, "-m", "pytest", "-q", "-p", "no:cacheprovider", "-o", "addopts="],
                         cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", check=False)
    tail = run.stdout.strip().splitlines()
    return ("Offline test suite", run.returncode == 0, tail[-1] if tail else f"exit {run.returncode}")


def check_published(settings: dict, config: dict) -> list[Result]:
    name = config["agentName"]
    agent = common.rest(settings, "GET", f"agents/{name}")
    frozen = check_frozen_version(agent)
    record = common.rest(settings, "GET", f"agents/{name}/versions/{FROZEN_VERSION}")
    publish_record = None
    if readiness.PUBLISH_STATE.exists():
        publish_record = json.loads(readiness.PUBLISH_STATE.read_text(encoding="utf-8")).get("publish")
    results = [frozen, ("Microsoft 365 publish record present (local, ignored)", bool(publish_record),
                        f"scope {(publish_record or {}).get('scope')}, package {(publish_record or {}).get('appVersion')}")]
    results += readiness.check_endpoint(agent, record, settings["MODEL"], published=True, publish_record=publish_record)
    try:
        with urllib.request.urlopen(settings["TOOLS_API_BASE_URL"].rstrip("/") + "/health", timeout=90) as response:
            results.append(evaluate_health(json.loads(response.read().decode("utf-8"))))
    except OSError as error:
        results.append(("Sales Operations API healthy", False, type(error).__name__))
    return results


def main(argv: list[str] | None = None) -> int:
    common.configure_console()
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--published", action="store_true",
                        help="Read the Foundry agent record and Sales API health (read-only, no model calls).")
    parser.add_argument("--quick", action="store_true", help="Skip the offline pytest suite.")
    parser.add_argument("--live", action="store_true", help="Also send ONE short smoke request through the agent endpoint.")
    args = parser.parse_args(argv)
    config = common.load_config()
    results = check_builds() + [check_operations()] + readiness.check_offline(config)
    results += [check_demo_files()] + check_hygiene()
    if not args.quick:
        results.append(check_pytest())
    if args.published or args.live:
        try:
            settings = common.load_settings(require_tools_url=True)
            if args.published:
                results += check_published(settings, config)
            if args.live:
                results.append(readiness.smoke(settings, config["agentName"]))
        except Exception as error:  # report rather than crash: the verdict must always print
            results.append(("Foundry and Sales API reachable", False, f"{type(error).__name__}: {str(error)[:120]}"))
    width = max(len(label) for label, _, _ in results)
    for label, ok, detail in results:
        print(f"{'PASS' if ok else 'FAIL'}  {label.ljust(width)}  {detail}")
    passed = sum(ok for _, ok, _ in results)
    print(f"\n{passed}/{len(results)} checks passed. This command never packages, publishes or changes the agent.")
    print(verdict(results))
    return 0 if verdict(results) == "SALES DEMO READY" else 1


if __name__ == "__main__":
    raise SystemExit(main())
