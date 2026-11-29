"""Build evaluation-only opportunity evidence (PDFs and manifests) from Markdown sources.

Usage:
    python evaluation/build_eval_evidence.py           # build evaluation/evidence/<opportunity>/*
    python evaluation/build_eval_evidence.py --check   # verify built files match a fresh build

Sources live in evaluation/evidence/source/<opportunity>/*.md and use the same front matter and
Markdown subset as the hero evidence (evidence/build_evidence.py). These documents are attached
to a conversation by the evaluation runner only; they are never uploaded to a vector store.

Manifests use the hero evidence schema, so agent/common.load_evidence validates them the same way.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "evidence"))

from build_evidence import (MANIFEST_NAME, markdown_flowables, page_count,  # noqa: E402
                            parse_source)
from reportlab.lib import colors  # noqa: E402
from reportlab.lib.pagesizes import LETTER  # noqa: E402
from reportlab.lib.units import inch  # noqa: E402
from reportlab.platypus import SimpleDocTemplate  # noqa: E402

EVAL_EVIDENCE_DIR = Path(__file__).resolve().parent / "evidence"
SOURCE_DIR = EVAL_EVIDENCE_DIR / "source"
FOOTER = "Synthetic demo document. All companies, people and events are fictitious."


def render_pdf(meta: dict, body: str) -> bytes:
    buf = io.BytesIO()

    def on_page(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(colors.HexColor("#5A6573"))
        canvas.drawString(0.75 * inch, 0.5 * inch, FOOTER)
        canvas.drawRightString(LETTER[0] - 0.75 * inch, 0.5 * inch, f"Page {doc.page}")
        canvas.restoreState()

    doc = SimpleDocTemplate(
        buf, pagesize=LETTER, leftMargin=0.75 * inch, rightMargin=0.75 * inch,
        topMargin=0.75 * inch, bottomMargin=0.8 * inch,
        title=meta["title"], author=meta["author"], subject=f"{meta['documentType']} - {meta['opportunityId']}",
        creator="Contoso Sales Assistant demo evidence builder", producer="ReportLab",
    )
    doc.build(markdown_flowables(body), onFirstPage=on_page, onLaterPages=on_page)
    return buf.getvalue()


def build_all() -> dict[Path, bytes]:
    """Return {output path: bytes} for every evaluation PDF and manifest."""
    outputs: dict[Path, bytes] = {}
    for opp_dir in sorted(p for p in SOURCE_DIR.iterdir() if p.is_dir()):
        opp_id = opp_dir.name
        out_dir = EVAL_EVIDENCE_DIR / opp_id
        documents = []
        for src in sorted(opp_dir.glob("*.md")):
            raw = src.read_bytes()
            meta, body = parse_source(raw.decode("utf-8").replace("\r\n", "\n"))
            if meta["documentId"] != src.stem:
                raise ValueError(f"{src.name}: documentId must match file name")
            if meta["opportunityId"] != opp_id:
                raise ValueError(f"{src.name}: opportunityId must match folder")
            pdf = render_pdf(meta, body)
            outputs[out_dir / f"{src.stem}.pdf"] = pdf
            documents.append({
                "documentId": meta["documentId"], "title": meta["title"], "documentType": meta["documentType"],
                "documentDate": meta["documentDate"], "author": meta["author"], "version": meta.get("version"),
                "opportunityId": opp_id, "accountId": meta["accountId"],
                "sourceFile": f"source/{opp_id}/{src.name}", "pdfFile": f"{opp_id}/{src.stem}.pdf",
                "sourceSha256": hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest(),
                "pdfSha256": hashlib.sha256(pdf).hexdigest(), "pdfBytes": len(pdf), "pages": page_count(pdf),
            })
        documents.sort(key=lambda d: (d["documentDate"], d["documentId"]))
        manifest = {"opportunityId": opp_id, "synthetic": True, "purpose": "evaluation",
                    "note": "Synthetic evaluation evidence. All companies, people and events are fictitious.",
                    "documents": documents}
        outputs[out_dir / MANIFEST_NAME] = (json.dumps(manifest, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    return outputs


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Build evaluation evidence PDFs and manifests.")
    parser.add_argument("--check", action="store_true", help="verify built files match a fresh build")
    args = parser.parse_args(argv)
    outputs = build_all()
    if args.check:
        stale = [str(p.relative_to(EVAL_EVIDENCE_DIR)) for p, data in outputs.items()
                 if not p.exists() or p.read_bytes() != data]
        if stale:
            print("EVAL EVIDENCE OUT OF DATE: " + ", ".join(stale))
            return 1
        print(f"EVAL EVIDENCE OK: {len(outputs)} files match a fresh build")
        return 0
    for path, data in outputs.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    print(f"Wrote {len(outputs)} files")
    return 0


if __name__ == "__main__":
    sys.exit(main())
