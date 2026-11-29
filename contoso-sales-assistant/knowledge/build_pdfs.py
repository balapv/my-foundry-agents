"""Build the generic seller-guidance PDFs and manifest for File Search.

Usage:
    python knowledge/build_pdfs.py           # build knowledge/*.pdf and knowledge-manifest.json
    python knowledge/build_pdfs.py --check   # verify the built files match a fresh build

Markdown in knowledge/source/ is the source of truth. Each file starts with a front-matter block
(documentId, title, version, effectiveDate, owner, classification). Rendering reuses the deterministic
Markdown-to-PDF renderer from evidence/build_evidence.py, so output is byte-identical across runs.

Only these five guides are uploaded to the guidance vector store. Opportunity evidence, the
implementation specification, evaluation material and publishing notes are never part of it.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from evidence.build_evidence import markdown_flowables, page_count  # noqa: E402  (sets ReportLab invariant mode)
from reportlab.lib import colors  # noqa: E402
from reportlab.lib.pagesizes import LETTER  # noqa: E402
from reportlab.lib.units import inch  # noqa: E402
from reportlab.platypus import SimpleDocTemplate  # noqa: E402

KNOWLEDGE_DIR = ROOT / "knowledge"
SOURCE_DIR = KNOWLEDGE_DIR / "source"
MANIFEST_NAME = "knowledge-manifest.json"
REQUIRED_META = ("documentId", "title", "version", "effectiveDate", "owner", "classification")
FOOTER = "Synthetic demo document. Contoso Cloud Solutions is fictitious. Internal seller guidance."


def parse_source(text: str) -> tuple[dict, str]:
    if not text.startswith("---\n"):
        raise ValueError("missing front matter")
    end = text.index("\n---\n", 4)
    meta = {}
    for line in text[4:end].splitlines():
        key, _, value = line.partition(":")
        meta[key.strip()] = value.strip().strip('"')
    missing = [k for k in REQUIRED_META if not meta.get(k)]
    if missing:
        raise ValueError(f"front matter missing {missing}")
    return meta, text[end + 5:]


def render_pdf(meta: dict, body: str) -> bytes:
    buf = io.BytesIO()
    label = f"{meta['documentId']} v{meta['version']} - {meta['classification']}"

    def on_page(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(colors.HexColor("#5A6573"))
        canvas.drawString(0.75 * inch, 0.5 * inch, FOOTER)
        canvas.drawRightString(LETTER[0] - 0.75 * inch, 0.5 * inch, f"{label} | Page {doc.page}")
        canvas.restoreState()

    doc = SimpleDocTemplate(
        buf, pagesize=LETTER, leftMargin=0.75 * inch, rightMargin=0.75 * inch,
        topMargin=0.75 * inch, bottomMargin=0.8 * inch,
        title=meta["title"], author=meta["owner"], subject=f"{meta['documentId']} version {meta['version']}",
        creator="Contoso Sales Assistant demo knowledge builder", producer="ReportLab",
    )
    doc.build(markdown_flowables(body), onFirstPage=on_page, onLaterPages=on_page)
    return buf.getvalue()


def sources() -> list[Path]:
    return sorted(SOURCE_DIR.glob("*.md"))


def build_all() -> dict[Path, bytes]:
    outputs: dict[Path, bytes] = {}
    documents = []
    for src in sources():
        raw = src.read_bytes().replace(b"\r\n", b"\n")
        meta, body = parse_source(raw.decode("utf-8"))
        if not src.stem.startswith(meta["documentId"] + "-"):
            raise ValueError(f"{src.name}: file name must start with the documentId")
        pdf = render_pdf(meta, body)
        outputs[KNOWLEDGE_DIR / f"{src.stem}.pdf"] = pdf
        documents.append({
            "documentId": meta["documentId"], "title": meta["title"], "version": meta["version"],
            "effectiveDate": meta["effectiveDate"], "owner": meta["owner"], "classification": meta["classification"],
            "sourceFile": f"source/{src.name}", "pdfFile": f"{src.stem}.pdf",
            "sourceSha256": hashlib.sha256(raw).hexdigest(),
            "pdfSha256": hashlib.sha256(pdf).hexdigest(), "pdfBytes": len(pdf), "pages": page_count(pdf),
        })
    manifest = {"knowledgeBase": "Contoso Cloud Solutions seller guidance", "synthetic": True,
                "note": "Generic, reusable seller guidance. Contains no opportunity-specific evidence.",
                "documents": documents}
    outputs[KNOWLEDGE_DIR / MANIFEST_NAME] = (json.dumps(manifest, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    return outputs


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Build seller-guidance PDFs and manifest.")
    parser.add_argument("--check", action="store_true", help="verify built files match a fresh build")
    args = parser.parse_args(argv)
    outputs = build_all()
    if args.check:
        stale = [p.name for p, data in outputs.items() if not p.exists() or p.read_bytes() != data]
        if stale:
            print("KNOWLEDGE OUT OF DATE: " + ", ".join(stale))
            return 1
        print(f"KNOWLEDGE OK: {len(outputs)} files match a fresh build")
        return 0
    for path, data in outputs.items():
        path.write_bytes(data)
    print(f"Wrote {len(outputs)} files: " + ", ".join(p.name for p in outputs))
    return 0


if __name__ == "__main__":
    sys.exit(main())
