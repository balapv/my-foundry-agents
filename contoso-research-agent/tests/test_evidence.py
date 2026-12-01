"""Internal evidence: determinism, manifest integrity, corpus requirements and no answer leakage."""

from __future__ import annotations

import hashlib
import re

import build_evidence
from conftest import EVIDENCE_DIR, EVALUATION_DIR, SOURCE_DIR, load_json

MANIFEST = load_json(EVIDENCE_DIR / "evidence-manifest.json")
EXPECTED_DOCS = {"customer-interviews", "sales-signals", "pilot-retrospective", "capability-inventory",
                 "implementation-lessons", "strategy-constraints"}


def source_text() -> str:
    return "\n".join(p.read_text(encoding="utf-8") for p in sorted(SOURCE_DIR.glob("*.md")))


def test_build_is_deterministic_and_matches_committed_files():
    first, second = build_evidence.build_all(), build_evidence.build_all()
    assert first == second
    for path, data in first.items():
        assert path.read_bytes() == data, f"{path.name} is stale; run build_evidence.py"


def test_manifest_integrity():
    assert MANIFEST["synthetic"] is True
    docs = MANIFEST["documents"]
    assert {d["documentId"] for d in docs} == EXPECTED_DOCS
    for d in docs:
        for key in build_evidence.REQUIRED_META:
            assert d[key], f"{d['documentId']} missing {key}"
        pdf = (EVIDENCE_DIR / d["pdfFile"]).read_bytes()
        src = (EVIDENCE_DIR / d["sourceFile"]).read_bytes().replace(b"\r\n", b"\n")
        assert hashlib.sha256(pdf).hexdigest() == d["pdfSha256"]
        assert hashlib.sha256(src).hexdigest() == d["sourceSha256"]
        assert d["pdfBytes"] == len(pdf) and d["pages"] >= 1
    assert [p.name for p in build_evidence.pdf_paths()] == [d["pdfFile"] for d in docs]


def test_customer_interview_corpus_shape():
    text = (SOURCE_DIR / "customer-interviews.md").read_text(encoding="utf-8")
    ids = sorted(set(re.findall(r"\bCI-(\d{2})\b", text)))
    assert len(ids) >= 10, "spec requires at least 10 customer interviews"
    # Mixed evidence: skeptical and no-budget customers must be present, not only enthusiasts.
    assert re.search(r"skeptic|not interested|no budget|declin", text, re.I)


def test_corpus_contains_positive_and_negative_signals():
    text = source_text().lower()
    for term in ("renewal", "did not", "budget", "integration", "liability"):
        assert term in text, term


def test_no_answer_leakage():
    """The corpus must not encode the expected recommendation or market estimates."""
    text = source_text()
    forbidden = [
        r"(?i)\bwe recommend (that )?contoso\b",
        r"(?i)recommended decision",
        r"(?i)the (right|correct) answer",
        r"(?i)contoso should (invest|pilot|proceed|pause|stop)",
        r"(?i)\bmarket (size|is worth|valued at)\b[^.\n]{0,40}\d",
        r"(?i)\$\s?\d+(\.\d+)?\s?(billion|bn)\b",
        r"(?i)\bTAM\b",
        r"(?i)\bCAGR\b",
    ]
    for pattern in forbidden:
        assert not re.search(pattern, text), pattern
    fixture = load_json(EVALUATION_DIR / "contradiction-fixture.json")
    for estimate in fixture["estimates"]:
        publisher = estimate["publisher"].split(" (")[0]
        assert publisher not in text, f"fixture publisher {publisher} leaked into the corpus"


def _interview_table_interest() -> dict[str, str]:
    text = (SOURCE_DIR / "customer-interviews.md").read_text(encoding="utf-8")
    rows = [line for line in text.splitlines() if re.match(r"^\| CI-\d{2} \|", line)]
    header = next(line for line in text.splitlines() if line.startswith("| ID |"))
    col = [c.strip() for c in header.strip("|").split("|")].index("Interest")
    return {row.split("|")[1].strip(): [c.strip() for c in row.strip("|").split("|")][col] for row in rows}


def test_interest_summary_matches_table():
    """Regression: the cross-interview summary count must match the authoritative summary table."""
    interest = _interview_table_interest()
    expected = sum(1 for v in interest.values() if v in ("Medium", "High"))
    text = (SOURCE_DIR / "customer-interviews.md").read_text(encoding="utf-8")
    m = re.search(r"(\d+) of (\d+) customers expressed Medium or High interest", text)
    assert m, "interest summary line missing"
    assert (int(m.group(1)), int(m.group(2))) == (expected, len(interest)) == (10, 11)


def test_interest_summary_in_built_pdf():
    from pypdf import PdfReader

    reader = PdfReader(EVIDENCE_DIR / "customer-interviews.pdf")
    text = " ".join(page.extract_text() for page in reader.pages)
    assert "10 of 11 customers expressed Medium or High interest" in text
    assert not re.search(r"\b9 of 11 customers expressed", text)


def test_no_stale_interest_count_in_committable_text():
    from conftest import ROOT

    stale = re.compile(r"(?i)\b(9|nine) of (11|eleven) customers (expressed|were interested|showed)")
    for path in ROOT.rglob("*"):
        if path.suffix not in {".md", ".json", ".py", ".txt"} or not path.is_file():
            continue
        rel = path.relative_to(ROOT).as_posix()
        if rel.startswith((".venv/", "evaluation/results/", "evaluation/raw/")) or "__pycache__" in rel:
            continue
        if rel in {"evaluation/bakeoff-summary.md", "tests/test_evidence.py"}:
            continue  # historical Phase 1 record of the defect, and this test itself
        assert not stale.search(path.read_text(encoding="utf-8", errors="ignore")), rel


def test_pdfs_carry_synthetic_footer():
    from pypdf import PdfReader

    for d in MANIFEST["documents"]:
        reader = PdfReader(EVIDENCE_DIR / d["pdfFile"])
        text = " ".join(page.extract_text() for page in reader.pages)
        assert "Synthetic demo document" in text, d["pdfFile"]
