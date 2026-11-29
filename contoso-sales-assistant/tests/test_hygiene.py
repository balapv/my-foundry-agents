"""Repository hygiene: no secrets, no real customer data, no local paths, ignored local state, phase boundaries."""

from __future__ import annotations

import re
import subprocess
from pathlib import Path

import pytest
from pypdf import PdfReader

from conftest import DATA_DIR, ROOT, load_json

EXCLUDED_DIRS = {".venv", "venv", "__pycache__", ".pytest_cache"}
TEXT_SUFFIXES = {".py", ".json", ".md", ".txt", ".ini", ".example", ".gitignore", ".ps1", ".sh", "", ".yaml", ".yml",
                 ".svg"}
DEMO_ASSETS = "demo/assets/"
REPO_ROOT = ROOT.parent
OTHER_DEMOS = ("contoso" + "-air-customer-care", "contoso" + "-claims-processing")

SECRET_PATTERNS = {
    "storage account key": re.compile(r"AccountKey=[A-Za-z0-9+/]{20,}"),
    "SAS signature": re.compile(r"[?&]sig=[A-Za-z0-9%]{20,}"),
    "shared access signature": re.compile(r"SharedAccessSignature\s+sr="),
    "private key": re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE" + r" KEY-----"),
    "AWS access key": re.compile(r"\bAKIA[0-9A-Z]{16}\b"),
    "GitHub token": re.compile(r"\bgh[pousr]_[A-Za-z0-9]{30,}"),
    "Slack token": re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}"),
    "instrumentation key": re.compile(r"InstrumentationKey=[0-9a-fA-F-]{36}"),
    "JWT": re.compile(r"\beyJ[A-Za-z0-9_-]{10,}\.eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}"),
    "credential assignment": re.compile(
        r"(?i)\b(?:password|passwd|secret|api[_-]?key|client[_-]?secret|access[_-]?token)\s*[:=]\s*['\"][^'\"\s]{8,}['\"]"
    ),
    # Resource-specific identifiers belong only in the git-ignored .env and runtime state files.
    "Azure subscription path": re.compile(r"/subscriptions/[0-9a-fA-F]{8}-[0-9a-fA-F-]{27}"),
    "Foundry resource endpoint": re.compile(r"https://(?!<)[a-z0-9-]+\.services\.ai\.azure\.com"),
}
LOCAL_PATH_PATTERNS = [
    re.compile(r"[A-Za-z]:\\+Users\\+[A-Za-z]"),
    re.compile(r"/Users/[A-Za-z][\w.-]*/"),
    re.compile(r"/home/[a-z][\w.-]*/"),
]
EMAIL = re.compile(r"\b[A-Za-z0-9._%+-]+@([A-Za-z0-9.-]+\.[A-Za-z]{2,})\b")
PHONE = re.compile(r"(?:\(\d{3}\)\s?|\b\d{3}[-.])(\d{3})[-.](\d{4})\b")
SSN = re.compile(r"\b\d{3}-\d{2}-\d{4}\b")
URL = re.compile(r"https?://([A-Za-z0-9.-]+)")
ALLOWED_URL_HOSTS = ("example.com", "example.org", "example.net", "learn.microsoft.com", "localhost", "127.0.0.1",
                     "testserver", "ai.azure.com", "management.azure.com",
                     "w3.org")  # SVG XML namespace identifier in demo/assets/architecture.svg

LOCAL_STATE = (".env", ".foundry-state.json", "publishing/.publish-state.json", "publishing/.final-publish-state.json",
               "publishing/.runtime/", ".deploy/", "evaluation/results/")


def git(*args: str, cwd: Path = ROOT) -> subprocess.CompletedProcess:
    return subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, check=False)


def project_files() -> list[Path]:
    """Every file that would be committed: tracked plus untracked files not excluded by .gitignore."""
    listed = git("ls-files", "--cached", "--others", "--exclude-standard", "-z", ".")
    assert listed.returncode == 0, listed.stderr
    files = [ROOT / name for name in listed.stdout.split("\0") if name]
    return sorted(p for p in files if p.is_file() and not EXCLUDED_DIRS.intersection(p.relative_to(ROOT).parts))


def rel(path: Path) -> str:
    return path.relative_to(ROOT).as_posix()


def is_text(path: Path) -> bool:
    return path.suffix in TEXT_SUFFIXES or path.name in TEXT_SUFFIXES


def readable_text(path: Path) -> str | None:
    if is_text(path):
        return path.read_text(encoding="utf-8")
    if path.suffix == ".pdf":
        reader = PdfReader(path)
        meta = " ".join(str(v) for v in (reader.metadata or {}).values())
        return "\n".join(page.extract_text() for page in reader.pages) + "\n" + meta
    return None


FILES = project_files()
TEXT_FILES = [(rel(p), readable_text(p)) for p in FILES if readable_text(p) is not None]


def test_every_project_file_is_a_known_kind():
    # Binary files are limited to the seller-guidance PDFs and the recorded-demo screenshots.
    unknown = [rel(p) for p in FILES if not is_text(p) and p.suffix != ".pdf"
               and not (p.suffix == ".png" and rel(p).startswith(DEMO_ASSETS))]
    assert unknown == []
    assert any(name.endswith(".pdf") for name, _ in TEXT_FILES)


def test_text_files_are_utf8_without_bom():
    for path in FILES:
        if is_text(path):
            raw = path.read_bytes()
            assert not raw.startswith(b"\xef\xbb\xbf"), rel(path)
            raw.decode("utf-8")


@pytest.mark.parametrize("name", list(SECRET_PATTERNS))
def test_no_secrets(name):
    pattern = SECRET_PATTERNS[name]
    hits = [file for file, text in TEXT_FILES if pattern.search(text)]
    assert hits == [], f"{name} found in {hits}"


def test_no_local_paths():
    for path in FILES:
        text = path.read_bytes().decode("utf-8", errors="ignore")
        for pattern in LOCAL_PATH_PATTERNS:
            assert not pattern.search(text), f"{rel(path)}: {pattern.pattern}"
    for file, text in TEXT_FILES:
        for pattern in LOCAL_PATH_PATTERNS:
            assert not pattern.search(text), f"{file}: {pattern.pattern}"


def test_env_example_holds_no_values_and_local_state_is_never_committable():
    for line in (ROOT / ".env.example").read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if line and not line.startswith("#"):
            key, _, value = line.partition("=")
            assert value == "", f".env.example sets a value for {key}"
    committable = {rel(p) for p in FILES}
    for entry in LOCAL_STATE:
        probe = entry + "probe.json" if entry.endswith("/") else entry
        assert git("check-ignore", "-q", "--no-index", probe).returncode == 0, f"{entry} is not git-ignored"
        assert not any(name == entry or (entry.endswith("/") and name.startswith(entry)) for name in committable), entry
    assert git("ls-files", "--cached", "--", *LOCAL_STATE).stdout.split() == []


def test_contact_details_and_links_use_reserved_fictional_ranges():
    for file, text in TEXT_FILES:
        for match in EMAIL.finditer(text):
            domain = match.group(1).lower()
            assert domain == "example.com" or domain.endswith(".example.com"), f"{file}: {match.group(0)}"
        for match in PHONE.finditer(text):
            exchange, line = match.groups()
            assert exchange == "555" and line.startswith("01"), f"{file}: {match.group(0)}"
        assert not SSN.search(text), f"{file}: SSN-like value"
        for match in URL.finditer(text):
            host = match.group(1).lower().rstrip(".")
            if host.startswith("your-"):  # documented placeholder, e.g. https://YOUR-TOOLS-API-HOST
                continue
            assert any(host == allowed or host.endswith("." + allowed) for allowed in ALLOWED_URL_HOSTS), \
                f"{file}: {match.group(0)}"


def test_sales_records_are_synthetic():
    accounts = load_json(DATA_DIR / "accounts.json")["accounts"]
    for account in accounts:
        assert account["website"].rstrip("/").endswith(".example.com"), account["accountId"]
    for seller in load_json(DATA_DIR / "sellers.json")["sellers"]:
        assert seller["email"].endswith("@contoso.example.com")
    for contact in load_json(DATA_DIR / "contacts.json")["contacts"]:
        assert contact["email"].endswith(".example.com"), contact["contactId"]


def test_phase_boundaries():
    names = {rel(p) for p in FILES}
    # Phase 2 adds the agent, knowledge base and evaluation suite. The final packaging phase adds the
    # recorded-demo package (demo/: Markdown plus screenshots and the architecture visual). No custom
    # application is ever built.
    for folder in ("agent/", "knowledge/", "evaluation/"):
        assert any(name.startswith(folder) for name in names), f"Phase 2 folder missing: {folder}"
    for folder in ("webapp/", "app/"):
        assert not any(name.startswith(folder) for name in names), f"custom application folder present: {folder}"
    assert all(name.endswith(".md") or name.startswith(DEMO_ASSETS) for name in names if name.startswith("demo/"))
    # Phase 2 code must never publish or package the final agent. Only the Phase 1 spike and the
    # Phase 3 publisher (publishing/publish_final_agent.py) call the Microsoft 365 publish/zip APIs.
    for file, text in TEXT_FILES:
        if file.endswith(".py") and file.startswith(("agent/", "knowledge/", "evaluation/", "publishing/check_")):
            assert not re.search(r"microsoft365/(?:publish|zip)", text), f"{file} publishes or packages"
    publishers = {file for file, text in TEXT_FILES
                  if file.endswith(".py") and re.search(r"microsoft365/(?:publish|zip)", text)}
    assert publishers == {"publishing/publish_test_agent.py", "publishing/publish_final_agent.py"}, publishers
    assert not any(re.search(r"(?i)\.(jpg|gif|mp4|mov|pptx)$", name) for name in names)
    assert all(name.startswith(DEMO_ASSETS) for name in names if name.lower().endswith(".png"))
    tools_requirements = (ROOT / "tools" / "requirements.txt").read_text(encoding="utf-8").lower()
    for package in ("azure-ai", "openai", "azure-identity"):
        assert package not in tools_requirements, package
    for file, text in TEXT_FILES:
        if file.endswith(".py"):
            assert not any(demo in text for demo in OTHER_DEMOS), f"{file} depends on another demo"
            assert not re.search(r"(?m)^\s*(from|import)\s+(claims|contoso_air)", text), file


def test_other_demo_folders_are_unchanged():
    status = git("status", "--porcelain", "--", *OTHER_DEMOS, cwd=REPO_ROOT)
    assert status.returncode == 0, status.stderr
    assert status.stdout.strip() == ""
    diff = git("diff", "--name-only", "HEAD", "--", *OTHER_DEMOS, cwd=REPO_ROOT)
    assert diff.stdout.strip() == ""
