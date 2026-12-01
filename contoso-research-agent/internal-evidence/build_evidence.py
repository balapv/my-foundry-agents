"""Build the shared internal evidence package (PDFs and manifest) from Markdown sources.

Usage:
    python internal-evidence/build_evidence.py           # write internal-evidence/*.pdf and evidence-manifest.json
    python internal-evidence/build_evidence.py --check   # verify the built files match a fresh build

Sources live in internal-evidence/source/*.md. Each starts with a front-matter block
(--- key: value ---). The supported Markdown subset is headings (#, ##, ###), paragraphs,
"- " bullets, pipe tables and **bold**.

PDF output is byte-identical across runs (ReportLab invariant mode, fixed metadata), so every
architecture can be given exactly the same internal evidence files.
"""

from __future__ import annotations

import argparse
import hashlib
import io
import json
import re
import sys
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab import rl_config

rl_config.invariant = 1

from reportlab.lib import colors  # noqa: E402
from reportlab.lib.enums import TA_LEFT  # noqa: E402
from reportlab.lib.pagesizes import LETTER  # noqa: E402
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet  # noqa: E402
from reportlab.lib.units import inch  # noqa: E402
from reportlab.platypus import (ListFlowable, ListItem, Paragraph, SimpleDocTemplate,  # noqa: E402
                                Spacer, Table, TableStyle)

EVIDENCE_DIR = Path(__file__).resolve().parent
SOURCE_DIR = EVIDENCE_DIR / "source"
MANIFEST_NAME = "evidence-manifest.json"
REQUIRED_META = ("documentId", "title", "shortTitle", "documentType", "documentDate", "author")
FOOTER = "Synthetic demo document. Contoso and all named customers are fictitious."

_styles = getSampleStyleSheet()
STYLES = {
    "h1": ParagraphStyle("h1", parent=_styles["Heading1"], fontName="Helvetica-Bold", fontSize=16,
                         leading=20, spaceAfter=8, textColor=colors.HexColor("#1F3A5F")),
    "h2": ParagraphStyle("h2", parent=_styles["Heading2"], fontName="Helvetica-Bold", fontSize=12.5,
                         leading=16, spaceBefore=10, spaceAfter=4, textColor=colors.HexColor("#1F3A5F")),
    "h3": ParagraphStyle("h3", parent=_styles["Heading3"], fontName="Helvetica-Bold", fontSize=11,
                         leading=14, spaceBefore=6, spaceAfter=3),
    "body": ParagraphStyle("body", parent=_styles["BodyText"], fontName="Helvetica", fontSize=9.5,
                           leading=13, alignment=TA_LEFT, spaceAfter=4),
    "cell": ParagraphStyle("cell", fontName="Helvetica", fontSize=8, leading=10.5),
    "cellh": ParagraphStyle("cellh", fontName="Helvetica-Bold", fontSize=8, leading=10.5),
}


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


def inline(text: str) -> str:
    out = escape(text)
    return re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", out)


def table_flowable(rows: list[list[str]]) -> Table:
    header, body = rows[0], rows[1:]
    data = [[Paragraph(inline(c), STYLES["cellh"]) for c in header]]
    data += [[Paragraph(inline(c), STYLES["cell"]) for c in r] for r in body]
    width = 7.0 * inch
    lengths = [max(len(r[i]) for r in rows) for i in range(len(header))]
    weights = [max(n, 8) ** 0.6 for n in lengths]
    total = sum(weights)
    col_widths = [width * w / total for w in weights]
    t = Table(data, colWidths=col_widths, repeatRows=1)
    t.setStyle(TableStyle([
        ("LEFTPADDING", (0, 0), (-1, -1), 3),
        ("RIGHTPADDING", (0, 0), (-1, -1), 3),
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#E8EEF5")),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#9AA8B8")),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
    ]))
    return t


def markdown_flowables(body: str) -> list:
    flow: list = []
    lines = body.splitlines()
    i = 0
    para: list[str] = []

    def flush_para():
        if para:
            # Consecutive non-blank lines (for example **Label:** value) render as separate lines.
            flow.append(Paragraph("<br/>".join(inline(p) for p in para), STYLES["body"]))
            para.clear()

    while i < len(lines):
        line = lines[i].rstrip()
        if not line:
            flush_para()
            i += 1
            continue
        if line.startswith("#"):
            flush_para()
            level = len(line) - len(line.lstrip("#"))
            flow.append(Paragraph(inline(line[level:].strip()), STYLES[f"h{min(level, 3)}"]))
            i += 1
            continue
        if line.startswith("|"):
            flush_para()
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                cells = [c.strip() for c in lines[i].strip().strip("|").split("|")]
                if not all(re.fullmatch(r":?-{3,}:?", c) for c in cells):
                    rows.append(cells)
                i += 1
            flow.append(table_flowable(rows))
            flow.append(Spacer(1, 6))
            continue
        if re.match(r"^(- |\d+\. )", line):
            flush_para()
            items = []
            while i < len(lines) and re.match(r"^(- |\d+\. )", lines[i]):
                text = re.sub(r"^(- |\d+\. )", "", lines[i]).strip()
                items.append(ListItem(Paragraph(inline(text), STYLES["body"]), leftIndent=12))
                i += 1
            flow.append(ListFlowable(items, bulletType="bullet", start="\u2022", leftIndent=12, bulletFontSize=8))
            continue
        para.append(line)
        i += 1
    flush_para()
    return flow


def render_pdf(meta: dict, body: str) -> bytes:
    buf = io.BytesIO()

    def on_page(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 7.5)
        canvas.setFillColor(colors.HexColor("#5A6573"))
        # The page header is drawn before the page body, so in extracted text (and File Search chunks)
        # the "<short title> - Page N" marker precedes the content of page N. This lets an agent attribute
        # internal claims as "Short Title, p. N" without guessing.
        canvas.drawString(0.75 * inch, LETTER[1] - 0.5 * inch, f"{meta['shortTitle']} - Page {doc.page}")
        canvas.drawString(0.75 * inch, 0.5 * inch, FOOTER)
        canvas.restoreState()

    doc = SimpleDocTemplate(
        buf, pagesize=LETTER, leftMargin=0.75 * inch, rightMargin=0.75 * inch,
        topMargin=0.75 * inch, bottomMargin=0.8 * inch,
        title=meta["title"], author=meta["author"], subject=meta["documentType"],
        creator="Contoso Research Agent demo evidence builder", producer="ReportLab",
    )
    doc.build(markdown_flowables(body), onFirstPage=on_page, onLaterPages=on_page)
    return buf.getvalue()


def page_count(pdf: bytes) -> int:
    return len(re.findall(rb"/Type\s*/Page[^s]", pdf))


def build_all() -> dict[Path, bytes]:
    """Return {output path: bytes} for every PDF and the manifest."""
    outputs: dict[Path, bytes] = {}
    documents = []
    for src in sorted(SOURCE_DIR.glob("*.md")):
        raw = src.read_bytes()
        meta, body = parse_source(raw.decode("utf-8").replace("\r\n", "\n"))
        if meta["documentId"] != src.stem:
            raise ValueError(f"{src.name}: documentId must match file name")
        pdf = render_pdf(meta, body)
        outputs[EVIDENCE_DIR / f"{src.stem}.pdf"] = pdf
        documents.append({
            "documentId": meta["documentId"], "title": meta["title"], "shortTitle": meta["shortTitle"], "documentType": meta["documentType"],
            "documentDate": meta["documentDate"], "author": meta["author"], "version": meta.get("version"),
            "sourceFile": f"source/{src.name}", "pdfFile": f"{src.stem}.pdf",
            "sourceSha256": hashlib.sha256(raw.replace(b"\r\n", b"\n")).hexdigest(),
            "pdfSha256": hashlib.sha256(pdf).hexdigest(), "pdfBytes": len(pdf), "pages": page_count(pdf),
        })
    documents.sort(key=lambda d: (d["documentDate"], d["documentId"]))
    manifest = {"corpus": "contoso-research-internal-evidence", "synthetic": True,
                "note": "Synthetic demo evidence. Contoso and all named customers, people and events are fictitious. "
                        "Contains no public market facts; public evidence must come from live research.",
                "documents": documents}
    outputs[EVIDENCE_DIR / MANIFEST_NAME] = (json.dumps(manifest, indent=2, ensure_ascii=False) + "\n").encode("utf-8")
    return outputs


def pdf_paths() -> list[Path]:
    """PDF files listed in the manifest, in manifest order (used to populate every vector store)."""
    manifest = json.loads((EVIDENCE_DIR / MANIFEST_NAME).read_text(encoding="utf-8"))
    return [EVIDENCE_DIR / d["pdfFile"] for d in manifest["documents"]]


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Build internal evidence PDFs and manifest.")
    parser.add_argument("--check", action="store_true", help="verify built files match a fresh build")
    args = parser.parse_args(argv)
    outputs = build_all()
    if args.check:
        stale = [p.name for p, data in outputs.items() if not p.exists() or p.read_bytes() != data]
        if stale:
            print("EVIDENCE OUT OF DATE: " + ", ".join(stale))
            return 1
        print(f"EVIDENCE OK: {len(outputs)} files match a fresh build")
        return 0
    for path, data in outputs.items():
        path.write_bytes(data)
    print(f"Wrote {len(outputs)} files: " + ", ".join(p.name for p in outputs))
    return 0


if __name__ == "__main__":
    sys.exit(main())
