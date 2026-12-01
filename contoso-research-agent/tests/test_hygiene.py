"""Repository hygiene for Phase 1: no secrets, no environment details, ignored runtime state, phase boundaries."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest

from conftest import ROOT

EXCLUDED_DIRS = {".venv", "venv", "__pycache__", ".pytest_cache"}
TEXT_SUFFIXES = {".py", ".json", ".md", ".txt", ".ini", ".example", ".gitignore", ".svg", ""}
BINARY_LOCATIONS = {".pdf": "internal-evidence/", ".png": "demo/assets/"}
REPO_ROOT = ROOT.parent
OTHER_DEMOS = ("contoso-air-customer-care", "contoso-claims-processing", "contoso-sales-assistant")

SECRET_PATTERNS = {
    "storage account key": re.compile(r"AccountKey=[A-Za-z0-9+/]{20,}"),
    "SAS signature": re.compile(r"[?&]sig=[A-Za-z0-9%]{20,}"),
    "private key": re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE" + r" KEY-----"),
    "GitHub token": re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}"),
    "JWT": re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),
    "credential assignment": re.compile(
        r"(?i)\b(?:password|secret|api[_-]?key|client[_-]?secret|access[_-]?token)\s*[:=]\s*['\"][^'\"\s]{8,}['\"]"),
    "Azure subscription path": re.compile(r"/subscriptions/[0-9a-fA-F]{8}-[0-9a-fA-F-]{27}"),
    "GUID": re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\b"),
    "Foundry resource endpoint": re.compile(r"https://(?!<)[a-z0-9-]+\.(services\.ai|openai|cognitiveservices)\.azure\.com"),
    "runtime IDs": re.compile(r"\b(vs|asst|resp|conv|caresp|file)_[A-Za-z0-9]{16,}\b"),
}
LOCAL_PATH_PATTERNS = [re.compile(r"[A-Za-z]:\\+Users\\+[A-Za-z]"), re.compile(r"/Users/[A-Za-z][\w.-]*/"),
                       re.compile(r"/home/[a-z][\w.-]*/")]
LOCAL_STATE = (".env", ".foundry-state.json", "evaluation/results/", "evaluation/raw/")


def git(*args: str, cwd: Path = ROOT) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=False)


def project_files() -> list[Path]:
    listed = git("ls-files", "--cached", "--others", "--exclude-standard", "-z", ".")
    assert listed.returncode == 0, listed.stderr
    files = [ROOT / name for name in listed.stdout.split("\0") if name]
    return sorted(p for p in files if p.is_file() and not EXCLUDED_DIRS.intersection(p.relative_to(ROOT).parts))


def rel(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


FILES = project_files()
TEXT_FILES = [(rel(p), p.read_text(encoding="utf-8")) for p in FILES if p.suffix in TEXT_SUFFIXES or p.name in TEXT_SUFFIXES]


def test_only_known_file_kinds_are_committable():
    unknown = [rel(p) for p in FILES
               if p.suffix not in TEXT_SUFFIXES and p.name not in TEXT_SUFFIXES and p.suffix not in BINARY_LOCATIONS]
    assert unknown == []
    misplaced = [rel(p) for p in FILES if p.suffix in BINARY_LOCATIONS
                 and not rel(p).startswith(BINARY_LOCATIONS[p.suffix])]
    assert misplaced == []


@pytest.mark.parametrize("name", list(SECRET_PATTERNS))
def test_no_secrets_or_environment_identifiers(name):
    hits = [file for file, text in TEXT_FILES if SECRET_PATTERNS[name].search(text)]
    assert hits == [], f"{name} found in {hits}"


def test_no_local_paths():
    for path in FILES:
        text = path.read_bytes().decode("utf-8", errors="ignore")
        for pattern in LOCAL_PATH_PATTERNS:
            assert not pattern.search(text), f"{rel(path)}: {pattern.pattern}"


def test_env_example_has_no_environment_values():
    values = {}
    for line in (ROOT / ".env.example").read_text(encoding="utf-8").splitlines():
        if line.strip() and not line.lstrip().startswith("#"):
            key, _, value = line.partition("=")
            values[key.strip()] = value.strip()
    assert values["FOUNDRY_PROJECT_ENDPOINT"] == ""
    assert values["FOUNDRY_MODEL_DEPLOYMENT_NAME"] == ""


def test_runtime_state_and_results_are_ignored():
    committable = {rel(p) for p in FILES}
    for entry in LOCAL_STATE:
        probe = entry + "probe.json" if entry.endswith("/") else entry
        assert git("check-ignore", "-q", "--no-index", probe).returncode == 0, f"{entry} is not git-ignored"
        assert not any(name == entry or (entry.endswith("/") and name.startswith(entry)) for name in committable), entry


def test_no_downloaded_web_pages():
    assert not [rel(p) for p in FILES if p.suffix in {".html", ".htm", ".mhtml"}]


def test_phase_boundaries():
    names = {rel(p) for p in FILES}
    for folder in ("app/", "webapp/", "publishing/"):
        assert not any(n.startswith(folder) for n in names), f"custom app / publishing folder present: {folder}"
    for file, text in TEXT_FILES:
        if file.endswith(".py") and file != "tests/test_hygiene.py":
            for demo in OTHER_DEMOS:
                assert demo not in text, f"{file} depends on {demo}"


def test_other_demo_folders_are_unchanged():
    status = git("status", "--porcelain", "--", *OTHER_DEMOS, cwd=REPO_ROOT)
    assert status.returncode == 0, status.stderr
    assert status.stdout.strip() == ""
