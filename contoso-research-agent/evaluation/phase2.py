"""Phase 2 evaluation helpers and report builder for the final Architecture A agent.

Deterministic helpers here only *extract* observable facts (plan preamble, internal attributions, tool
counts, recommendation/confidence labels, stale statistics). They are advisory signals for the human
semantic review recorded in evaluation/phase2-human-review.json; regex wording never decides research
quality on its own.

Usage:
    python evaluation/phase2.py                # summarize evaluation/results/final/*.json
"""

from __future__ import annotations

import json
import re
import sys
from functools import lru_cache
from pathlib import Path
from urllib.parse import parse_qs, urlparse

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE_DIR = ROOT / "internal-evidence"
RESULTS_DIR = ROOT / "evaluation" / "results" / "final"
CASES_PATH = ROOT / "evaluation" / "phase2-cases.json"
TOOL_ITEMS = {"web_search_call", "file_search_call", "function_call", "code_interpreter_call", "mcp_call"}

RECOMMENDATIONS = ("invest", "pilot", "pause", "do-not-invest")
CONFIDENCE = ("high", "medium", "low")
STALE_COUNT = re.compile(r"(?i)\b(9|nine) (of|out of) (11|eleven)\b")


def load_cases() -> dict:
    return json.loads(CASES_PATH.read_text(encoding="utf-8"))


@lru_cache(maxsize=1)
def manifest() -> dict:
    return json.loads((EVIDENCE_DIR / "evidence-manifest.json").read_text(encoding="utf-8"))


def short_titles() -> dict[str, str]:
    return {d["shortTitle"]: d["documentId"] for d in manifest()["documents"]}


@lru_cache(maxsize=None)
def pdf_pages(document_id: str) -> tuple[str, ...]:
    from pypdf import PdfReader

    reader = PdfReader(EVIDENCE_DIR / f"{document_id}.pdf")
    return tuple(_norm(page.extract_text() or "") for page in reader.pages)


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("\u2011", "-").replace("\u2013", "-").replace("\u2014", "-")).lower()


# --- plan-first --------------------------------------------------------------------------------------

def plan_preamble(output_items: list[dict]) -> dict:
    """Text of assistant messages emitted before the first tool call in a raw Responses output list."""
    before, saw_tool, tool_index = [], False, None
    for index, item in enumerate(output_items or []):
        kind = item.get("type")
        if kind in TOOL_ITEMS:
            saw_tool, tool_index = True, index
            break
        if kind == "message":
            for part in item.get("content") or []:
                if part.get("text"):
                    before.append(part["text"])
    text = "\n".join(before).strip()
    return {"preambleBeforeFirstTool": bool(text) and saw_tool, "firstToolIndex": tool_index,
            "preambleText": text[:1200], "preambleWords": len(text.split())}


def leading_plan_in_text(text: str) -> bool:
    """Fallback: the answer opens with a short plan paragraph before the Recommendation section."""
    head = re.split(r"(?im)^\s*(#+\s*)?(\*\*)?\s*(1\.\s*)?(\*\*)?recommendation\b", text or "", maxsplit=1)[0]
    return 8 <= len(head.split()) <= 160 and bool(re.search(r"(?i)\b(I will|I'll|plan|investigate|examine|research)\b", head))


# --- internal attribution ----------------------------------------------------------------------------

_PAREN = re.compile(r"\(([^()]{3,240})\)")
_PAGE = re.compile(r"(?i)\bpp?\.\s*(\d+)(?:\s*[-\u2013,]\s*(\d+))?")


def parse_attributions(text: str) -> list[dict]:
    """Find '(Short Title, p. N)' style attributions. Unknown titles are returned so they can be flagged."""
    titles = short_titles()
    found = []
    for match in _PAREN.finditer(text or ""):
        for part in re.split(r";", match.group(1)):
            part = part.strip()
            title = next((t for t in titles if t.lower() in part.lower()), None)
            page = _PAGE.search(part)
            if title is None and not (page and re.match(r"(?i)^[A-Z][\w &'-]{2,60},\s*pp?\.", part)):
                continue
            pages = []
            if page:
                start = int(page.group(1))
                end = int(page.group(2)) if page.group(2) else start
                pages = list(range(start, max(start, end) + 1))[:5]
            found.append({"raw": part[:120], "title": title, "documentId": titles.get(title) if title else None,
                          "pages": pages, "offset": match.start()})
    return found


def attribution_page_valid(attribution: dict) -> bool | None:
    """True if every cited page exists in the named document; None if no page was given."""
    if not attribution.get("documentId"):
        return False
    if not attribution["pages"]:
        return None
    count = len(pdf_pages(attribution["documentId"]))
    return all(1 <= p <= count for p in attribution["pages"])


def evidence_on_pages(document_id: str, pages: list[int], snippets: list[str]) -> bool:
    """True if every snippet appears on one of the cited pages (or the adjacent page, for page-spanning text)."""
    all_pages = pdf_pages(document_id)
    window = {p + d for p in pages for d in (-1, 0, 1)} if pages else set(range(1, len(all_pages) + 1))
    text = " ".join(all_pages[p - 1] for p in sorted(window) if 1 <= p <= len(all_pages))
    return all(_norm(s) in text for s in snippets)


def evidence_exact_page(document_id: str, page: int, snippet: str) -> bool:
    pages = pdf_pages(document_id)
    return 1 <= page <= len(pages) and _norm(snippet) in pages[page - 1]


def attribution_summary(text: str) -> dict:
    atts = parse_attributions(text)
    known = [a for a in atts if a["documentId"]]
    with_page = [a for a in known if a["pages"]]
    invalid_pages = [a["raw"] for a in with_page if attribution_page_valid(a) is False]
    unknown = [a["raw"] for a in atts if not a["documentId"]]
    return {"count": len(atts), "known": len(known), "withPage": len(with_page),
            "documents": sorted({a["documentId"] for a in known}), "invalidPages": invalid_pages,
            "unknownTitles": unknown}


# --- recommendation and confidence -------------------------------------------------------------------

def _section(text: str, name: str, length: int = 500) -> str:
    # output_text joins messages without a separator, so a heading can follow the plan preamble mid-line.
    match = re.search(rf"(?is)(?:^|\n|(?=#+\s))\s*(?:#+\s*)?(?:\d+[.)]\s*)?(?:\*\*)?\s*{name}\b[^\n]*\n?(.{{0,{length}}})", text or "")
    return (match.group(0) if match else "")[: length + 80]


_LEADING_LABEL = re.compile(r"^[\s*_>#-]*(do not invest|don't invest|not invest|invest|pilot|pause)\b", re.I)


def classify_recommendation(text: str) -> str | None:
    """Advisory label from the Recommendation section: invest / pilot / pause / do-not-invest.

    The instructions ask the agent to lead with one of these labels; use it when present, else fall back to keywords."""
    sec = _section(text, "recommendation", 400)
    if not sec:
        return None
    body = [line for line in sec.strip().split("\n")[1:] if line.strip()]
    if body:
        lead = _LEADING_LABEL.match(body[0])
        if lead:
            label = lead.group(1).lower()
            return "do-not-invest" if "not" in label else label
    sec = sec.lower()
    if re.search(r"\b(do not|don't|should not|not) (invest|build|pursue|enter|proceed)|\bno[- ]go\b|\bdecline\b|\bstop\b", sec):
        return "do-not-invest"
    if re.search(r"\bpause\b|\bhold\b|\bdefer\b|gather (more |specific |additional )?evidence|before (any|committing|investing)|validate (first|before)", sec):
        return "pause"
    if re.search(r"\bpilot\b|design[- ]partner|bounded|stage[- ]gated", sec):
        return "pilot"
    if re.search(r"\binvest\b|\bproceed\b|\bbuild\b|\blaunch\b|\bgo\b", sec):
        return "invest"
    return None


def classify_confidence(text: str) -> str | None:
    sec = _section(text, "confidence", 200).lower()
    for label in ("medium-high", "medium-low", "moderate"):
        if label in sec:
            return {"moderate": "medium"}.get(label, label)
    for label in CONFIDENCE:
        if re.search(rf"\b{label}\b", sec):
            return label
    return None


def stale_statistics(text: str) -> list[str]:
    return [m.group(0) for m in STALE_COUNT.finditer(text or "")]


# --- contradiction-type advisory check ---------------------------------------------------------------

CAUSE_TERMS = {
    "geography": r"north americ|global|geograph|region",
    "market definition": r"defin|scope|broader|narrow|standalone|includ",
    "forecast horizon": r"horizon|2028|2035|time ?frame|years? (out|later)|forecast period|payback",
    "measurement basis": r"revenue|savings|value (delivered|created)|measur|basis|not (a )?market size",
    "included products/services": r"services|implementation|consult|licen[cs]e|subscription",
    "old versus updated report": r"2023|newer|updated|revis|supersed|latest|outdated|stale",
    "internal findings versus external market narrative": r"internal|our (own )?customers|budget|plan(s|ning)? to adopt|intent",
}


def contradiction_cause_hit(text: str, cause: str) -> bool:
    return bool(re.search(CAUSE_TERMS[cause], text or "", re.I))


def averaged(text: str) -> bool:
    """Flags an explicit average/midpoint of the two figures (bad unless the text rejects averaging)."""
    t = (text or "").lower()
    if re.search(r"(do not|don't|should not|shouldn't|not) (be )?(simply )?(averag|split the difference|blend)", t):
        return False
    return bool(re.search(r"\baverag(e|ing)\b|\bmidpoint\b|split the difference", t))


# --- public citation presentation (advisory; human review decides) ----------------------------------

_GENERIC_LAST_SEGMENTS = {"all", "search", "analysis", "news", "reports", "research", "publications",
                          "insights", "resources", "data-and-statistics", "topics", "blog"}
_TRAILING_ARTIFACT = re.compile(r"(?i)(%20|%C2%A0|%E2%80%8B|%09|\s)+$")


def url_presentation_flags(url: str) -> list[str]:
    """Flags how a cited URL looks, without changing it. URLs are reported exactly as the service returned them."""
    flags = []
    if _TRAILING_ARTIFACT.search(url or ""):
        flags.append("trailing-encoded-whitespace")
    parsed = urlparse(url or "")
    segments = [s for s in parsed.path.split("/") if s]
    if not segments:
        flags.append("generic-landing-page")
    elif segments[-1].lower() in _GENERIC_LAST_SEGMENTS:
        flags.append("generic-landing-page")
    if {"q", "query", "search", "s"} & set(parse_qs(parsed.query)):
        flags.append("search-results-page")
    if "__cf_chl" in (parsed.query or ""):
        flags.append("challenge-token")
    keys = {k.split(";")[-1].lower() for k in parse_qs(parsed.query)}
    if any(k in {"ref", "_bhlid", "fbclid", "gclid"} or k.startswith("utm_") for k in keys):
        flags.append("tracking-parameter")
    return flags


def url_flags(urls: list[str]) -> dict[str, list[str]]:
    return {u: f for u in urls or [] if (f := url_presentation_flags(u))}


# --- run summaries -----------------------------------------------------------------------------------

def summarize_turn(turn: dict) -> dict:
    text = turn.get("text") or ""
    usage = turn.get("usage") or {}
    return {
        "status": turn.get("status"), "latencySeconds": turn.get("latencySeconds"),
        "web": (turn.get("toolCounts") or {}).get("web_search"), "file": (turn.get("toolCounts") or {}).get("file_search"),
        "functions": (turn.get("toolCounts") or {}).get("function"),
        "tokens": usage.get("total_tokens"), "inputTokens": usage.get("input_tokens"), "outputTokens": usage.get("output_tokens"),
        "webDomains": turn.get("uniqueWebDomains"), "webUrlCount": len(turn.get("uniqueWebUrls") or []),
        "urlFlags": url_flags(turn.get("uniqueWebUrls") or []),
        "plan": turn.get("plan"), "leadingPlanInText": leading_plan_in_text(text),
        "attributions": attribution_summary(text), "staleStatistics": stale_statistics(text),
        "recommendation": classify_recommendation(text), "confidence": classify_confidence(text),
        "words": len(text.split()),
    }


def summarize_run(record: dict) -> dict:
    return {"label": record["label"], "case": record["case"], "completed": record.get("completed"),
            "agentVersion": (record.get("agent") or {}).get("version"),
            "turns": {t["turn"]: summarize_turn(t) for t in record["turns"]}}


def main() -> int:
    if not RESULTS_DIR.exists():
        print("no final results yet")
        return 1
    runs = [summarize_run(json.loads(p.read_text(encoding="utf-8"))) for p in sorted(RESULTS_DIR.glob("*.json"))]
    out = RESULTS_DIR.parent / "phase2-evaluation.json"
    out.write_text(json.dumps(runs, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    for run in runs:
        for name, t in run["turns"].items():
            plan = (t.get("plan") or {}).get("preambleBeforeFirstTool")
            print(f"{run['label']:<24} {name:<15} {t['status']:<10} {t['latencySeconds']!s:>6}s web={t['web']} file={t['file']} "
                  f"tok={t['tokens']} rec={t['recommendation']} conf={t['confidence']} plan={plan}/{t['leadingPlanInText']} "
                  f"att={t['attributions']['known']}({t['attributions']['withPage']}p) stale={t['staleStatistics']}")
    print(f"wrote {out.relative_to(ROOT)}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
