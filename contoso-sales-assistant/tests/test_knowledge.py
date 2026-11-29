"""Seller-guidance knowledge: structure, required content, determinism, leakage and the File Search allowlist."""

from __future__ import annotations

import re

import pytest
from pypdf import PdfReader

import common
import create_agent
import leakage
from conftest import ROOT, load_json

KNOWLEDGE_DIR = ROOT / "knowledge"
MANIFEST = load_json(KNOWLEDGE_DIR / "knowledge-manifest.json")
DOCS = {doc["documentId"]: doc for doc in MANIFEST["documents"]}

EXPECTED_TITLES = {
    "CCS-SG-101": "Enterprise Opportunity Qualification Guide",
    "CCS-SG-102": "Stakeholder and Buying Committee Guide",
    "CCS-SG-103": "Customer Meeting Preparation Guide",
    "CCS-SG-104": "AI Factory Modernization Deployment Guide",
    "CCS-SG-105": "Commercial and Pricing Conversation Guide",
}

# Topics the specification requires in each guide (matched case-insensitively against the source).
REQUIRED_TOPICS = {
    "CCS-SG-101": ["evidence-based", "stage confidence", "stale", "validated", "assumed", "decision criteria",
                   "technical validation", "security validation", "operational readiness", "commercial readiness",
                   "close-date realism", "open commitment", "next-step quality", "activity volume"],
    "CCS-SG-102": ["economic buyer", "executive sponsor", "technical evaluator", "operational stakeholder",
                   "procurement", "security", "legal", "formal decision-maker", "informal influence", "veto",
                   "missing stakeholder", "freshness", "job title"],
    "CCS-SG-103": ["highest-value unresolved issue", "repeated concern", "one-off", "already-validated",
                   "primary meeting objective", "evidence-backed questions", "commitment", "assumption",
                   "next step"],
    "CCS-SG-104": ["mes integration", "phased deployment", "pilot", "ownership", "production continuity",
                   "change window", "rollback", "parallel-run", "go-live", "acceptance criteria",
                   "operational sign-off", "support model", "sequencing"],
    "CCS-SG-105": ["pricing objection", "budget ceiling", "information request", "procurement process",
                   "payment option", "pricing breakdown", "discount", "concession", "commercial approval",
                   "procurement mechanics"],
}
PRINCIPLES = {
    "CCS-SG-102": "a stakeholder may materially influence the decision even when crm does not identify that "
                  "person as a formal decision-maker",
    "CCS-SG-105": "a request for pricing detail does not by itself establish pricing as the primary deal blocker",
}


def source_text(doc_id: str) -> str:
    return (KNOWLEDGE_DIR / DOCS[doc_id]["sourceFile"]).read_text(encoding="utf-8")


def pdf_text(doc_id: str) -> str:
    return "\n".join(page.extract_text() for page in PdfReader(KNOWLEDGE_DIR / DOCS[doc_id]["pdfFile"]).pages)


def flat(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("*", "")).lower()


def test_exactly_the_five_specified_guides():
    assert {d: doc["title"] for d, doc in DOCS.items()} == EXPECTED_TITLES
    assert sorted(p.name for p in KNOWLEDGE_DIR.glob("*.pdf")) == sorted(doc["pdfFile"] for doc in DOCS.values())
    assert len(list((KNOWLEDGE_DIR / "source").glob("*.md"))) == 5


@pytest.mark.parametrize("doc_id", sorted(EXPECTED_TITLES))
def test_guide_has_document_control_metadata(doc_id):
    doc = DOCS[doc_id]
    assert re.fullmatch(r"\d+\.\d+", doc["version"])
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", doc["effectiveDate"])
    assert doc["owner"] and doc["classification"]
    text = source_text(doc_id)
    for heading in ("Purpose", "Definitions", "Revision history"):
        assert re.search(rf"(?m)^## \d+\. {heading}\s*$", text), f"{doc_id}: missing {heading}"
    for label in ("Document ID", "Version", "Effective date", "Owner"):
        assert re.search(rf"(?mi)^\| {label} \|", text), f"{doc_id}: missing {label} in the control table"


@pytest.mark.parametrize("doc_id", sorted(REQUIRED_TOPICS))
def test_guide_covers_required_topics(doc_id):
    text = flat(source_text(doc_id))
    missing = [topic for topic in REQUIRED_TOPICS[doc_id] if topic not in text]
    assert missing == [], f"{doc_id} does not cover {missing}"


@pytest.mark.parametrize("doc_id", sorted(PRINCIPLES))
def test_generic_principles_are_stated(doc_id):
    assert PRINCIPLES[doc_id] in flat(source_text(doc_id))


def test_pdfs_and_manifest_are_a_deterministic_build_of_the_sources():
    import build_pdfs  # noqa: PLC0415 - imported late; it configures ReportLab invariant mode

    outputs = build_pdfs.build_all()
    assert len(outputs) == 6
    stale = [p.name for p, data in outputs.items() if p.read_bytes() != data]
    assert stale == [], "run knowledge/build_pdfs.py"
    assert outputs == build_pdfs.build_all()


@pytest.mark.parametrize("doc_id", sorted(EXPECTED_TITLES))
def test_guides_do_not_leak_the_hero_scenario(doc_id):
    for label, text in (("source", source_text(doc_id)), ("pdf", pdf_text(doc_id))):
        findings = leakage.scan(text)
        assert findings == [], f"{doc_id} {label}: {[str(f) for f in findings]}"


@pytest.mark.parametrize("doc_id", sorted(EXPECTED_TITLES))
def test_guides_are_generic(doc_id):
    text = source_text(doc_id)
    assert not re.search(r"\b(?:OPP|ACC|CON|SELLER|ACT)-\d{4,5}\b", text), "guides must not cite CRM record IDs"
    assert "Contoso Cloud Solutions" in text


def test_guidance_store_holds_only_the_five_approved_pdfs():
    files = create_agent.store_files("guidance")
    assert sorted(name for name, _ in files) == sorted(doc["pdfFile"] for doc in DOCS.values())
    for name, data in files:
        assert data.startswith(b"%PDF-") and common.sha256(data) == next(
            d["pdfSha256"] for d in DOCS.values() if d["pdfFile"] == name)


def test_no_store_kind_can_upload_unapproved_material():
    for kind in ("evaluation", "evidence"):
        with pytest.raises(ValueError):
            create_agent.store_files(kind)
    names = [name.lower() for name, _ in create_agent.store_files("guidance")]
    for forbidden in ("spec", "test", "expected", "eval", "publish", "readme", ".md", ".json"):
        assert not any(forbidden in name for name in names), forbidden


def test_stale_knowledge_pdf_is_rejected(tmp_path, monkeypatch):
    for doc in DOCS.values():
        (tmp_path / doc["pdfFile"]).write_bytes((KNOWLEDGE_DIR / doc["pdfFile"]).read_bytes())
    (tmp_path / "knowledge-manifest.json").write_text((KNOWLEDGE_DIR / "knowledge-manifest.json").read_text("utf-8"),
                                                      encoding="utf-8")
    first = tmp_path / DOCS["CCS-SG-101"]["pdfFile"]
    first.write_bytes(first.read_bytes() + b"\n")
    monkeypatch.setattr(common, "KNOWLEDGE_DIR", tmp_path)
    monkeypatch.setattr(common, "KNOWLEDGE_MANIFEST", tmp_path / "knowledge-manifest.json")
    with pytest.raises(common.EvidenceError):
        common.knowledge_paths()
