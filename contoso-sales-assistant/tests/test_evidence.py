"""Hero evidence package: sources, deterministic PDFs and the manifest."""

from __future__ import annotations

import hashlib
import re
import subprocess
import sys

from pypdf import PdfReader

from conftest import EVIDENCE_DIR, HERO_ACCOUNT, HERO_EVIDENCE_DIR, HERO_OPPORTUNITY, HERO_SOURCE_DIR, ROOT

FOOTER = "Synthetic demo document."


def test_evidence_build_is_deterministic():
    result = subprocess.run([sys.executable, str(EVIDENCE_DIR / "build_evidence.py"), "--check"], cwd=ROOT,
                            capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr
    assert "EVIDENCE OK" in result.stdout


def test_manifest_lists_every_source_and_pdf(manifest):
    assert manifest["synthetic"] is True
    sources = sorted(p.stem for p in HERO_SOURCE_DIR.glob("*.md"))
    pdfs = sorted(p.stem for p in HERO_EVIDENCE_DIR.glob("*.pdf"))
    documents = manifest["documents"]
    assert sorted(doc["documentId"] for doc in documents) == sources == pdfs
    assert [doc["documentDate"] for doc in documents] == sorted(doc["documentDate"] for doc in documents)
    for doc in documents:
        assert doc["opportunityId"] == HERO_OPPORTUNITY and doc["accountId"] == HERO_ACCOUNT


def test_manifest_hashes_and_page_counts_match_the_files(manifest):
    for doc in manifest["documents"]:
        source = EVIDENCE_DIR / doc["sourceFile"]
        pdf = EVIDENCE_DIR / doc["pdfFile"]
        normalized = source.read_bytes().replace(b"\r\n", b"\n")
        assert hashlib.sha256(normalized).hexdigest() == doc["sourceSha256"], doc["documentId"]
        assert hashlib.sha256(pdf.read_bytes()).hexdigest() == doc["pdfSha256"], doc["documentId"]
        assert pdf.stat().st_size == doc["pdfBytes"], doc["documentId"]
        assert len(PdfReader(pdf).pages) == doc["pages"], doc["documentId"]


def test_pdfs_carry_the_source_text_and_synthetic_footer(manifest):
    for doc in manifest["documents"]:
        reader = PdfReader(EVIDENCE_DIR / doc["pdfFile"])
        text = re.sub(r"\s+", " ", "\n".join(page.extract_text() for page in reader.pages))
        assert doc["title"] in text, doc["documentId"]
        for page in reader.pages:
            assert FOOTER in page.extract_text(), doc["documentId"]


def test_source_front_matter_is_consistent(manifest):
    by_id = {doc["documentId"]: doc for doc in manifest["documents"]}
    for path in HERO_SOURCE_DIR.glob("*.md"):
        text = path.read_text(encoding="utf-8")
        match = re.match(r"---\n(.*?)\n---\n", text.replace("\r\n", "\n"), re.S)
        assert match, path.name
        front = dict(line.split(": ", 1) for line in match.group(1).splitlines())
        assert front["documentId"] == path.stem
        assert front["opportunityId"] == HERO_OPPORTUNITY
        doc = by_id[path.stem]
        for key in ("title", "documentType", "documentDate", "author"):
            assert front[key] == doc[key], (path.name, key)


def test_meeting_evidence_matches_the_logged_activities(data, manifest):
    """Each meeting document is linked from the activity logged on the same date."""
    for doc in manifest["documents"]:
        linked = [a for a in data["activities"].values() if doc["documentId"] in a["relatedDocumentIds"]]
        assert linked, doc["documentId"]
        if doc["documentType"] == "Meeting notes":
            assert any(a["activityDate"] == doc["documentDate"] for a in linked), doc["documentId"]
