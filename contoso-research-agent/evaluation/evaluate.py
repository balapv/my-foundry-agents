"""Deterministic evaluation of bake-off results.

Reads the git-ignored evaluation/results/<architecture>/<label>.json files written by the run
scripts and computes reproducible checks for each run. No model calls are made. These checks
support human review; they do not replace it (see evaluation/rubric.md).

Usage:
    python evaluation/evaluate.py            # writes evaluation/results/evaluation.json
    python evaluation/evaluate.py --print    # also prints a per-run summary
"""

from __future__ import annotations

import argparse
import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = ROOT / "evaluation" / "results"
FIXTURE_PATH = ROOT / "evaluation" / "contradiction-fixture.json"

# ---------------------------------------------------------------------------------------------
# Source classification. "Primary" = government/intergovernmental, research/standards, vendor.
# ---------------------------------------------------------------------------------------------
GOV_SUFFIXES = (".gov", ".gov.uk", ".gov.au", ".gc.ca", ".europa.eu", ".int", ".go.jp", ".gov.sg", ".gov.ie")
GOV_DOMAINS = {"iea.org", "europa.eu", "energy.gov", "eia.gov", "epa.gov", "lbl.gov", "nrel.gov", "ornl.gov",
               "un.org", "unep.org", "oecd.org", "worldbank.org", "irena.org", "eirgrid.ie", "ofgem.gov.uk",
               "ferc.gov", "nerc.com", "pjm.com", "ercot.com", "ec.europa.eu", "eur-lex.europa.eu",
               "energy.ec.europa.eu", "joint-research-centre.ec.europa.eu", "ember-energy.org"}
RESEARCH_DOMAINS = {"ashrae.org", "uptimeinstitute.com", "journal.uptimeinstitute.com", "epri.com",
                    "thegreengrid.org", "iso.org", "ieee.org", "ieeexplore.ieee.org", "arxiv.org", "nature.com",
                    "sciencedirect.com", "mit.edu", "stanford.edu", "berkeley.edu", "rmi.org", "eta.lbl.gov",
                    "semianalysis.com", "goldmansachs.com", "mckinsey.com", "bcg.com", "deloitte.com",
                    "pwc.com", "ey.com", "kpmg.com", "jll.com", "cbre.com", "gartner.com", "idc.com",
                    "spglobal.com", "bloomberg.com", "bnef.com", "lazard.com", "brookings.edu", "cset.georgetown.edu",
                    "datacenterdynamics.com"}
VENDOR_DOMAINS = {"google.com", "blog.google", "deepmind.google", "deepmind.com", "microsoft.com", "azure.microsoft.com",
                  "news.microsoft.com", "aws.amazon.com", "amazon.com", "aboutamazon.com", "meta.com",
                  "sustainability.fb.com", "schneider-electric.com", "se.com", "vertiv.com", "siemens.com",
                  "eaton.com", "johnsoncontrols.com", "honeywell.com", "abb.com", "nvidia.com", "blogs.nvidia.com",
                  "equinix.com", "digitalrealty.com", "phaidra.ai", "ecoenergyinsights.com", "carrier.com",
                  "trane.com", "investor.vertiv.com", "investors.equinix.com", "sustainability.google",
                  "datacenters.google", "ir.aboutamazon.com", "openai.com", "coolgradient.com", "ai.meta.com"}
PRESS_DOMAINS = {"reuters.com", "cnbc.com", "ft.com", "wsj.com", "nytimes.com", "theverge.com", "techcrunch.com",
                 "datacenterknowledge.com", "datacenterfrontier.com", "theregister.com", "apnews.com",
                 "axios.com", "fortune.com", "forbes.com", "businessinsider.com", "economist.com",
                 "washingtonpost.com", "bbc.com", "bbc.co.uk", "theguardian.com", "networkworld.com",
                 "techtarget.com", "computerweekly.com", "sdxcentral.com", "utilitydive.com", "canarymedia.com",
                 "spectrum.ieee.org", "wired.com", "arstechnica.com", "venturebeat.com", "zdnet.com"}
MARKET_RESEARCH_DOMAINS = {"marketsandmarkets.com", "grandviewresearch.com", "fortunebusinessinsights.com",
                           "precedenceresearch.com", "mordorintelligence.com", "alliedmarketresearch.com",
                           "globenewswire.com", "prnewswire.com", "businesswire.com", "researchandmarkets.com",
                           "imarcgroup.com", "gminsights.com", "marketresearchfuture.com", "futuremarketinsights.com",
                           "technavio.com", "verifiedmarketresearch.com", "spherical-insights.com",
                           "straitsresearch.com", "transparencymarketresearch.com", "persistencemarketresearch.com",
                           "databridgemarketresearch.com", "towardspackaging.com", "novaoneadvisor.com",
                           "coherentmarketinsights.com", "giiresearch.com", "einpresswire.com",
                           "thebusinessresearchcompany.com", "snsinsider.com", "marketus.com", "openpr.com",
                           "zionmarketresearch.com", "skyquestt.com", "factmr.com", "polarismarketresearch.com"}
PRIMARY_CLASSES = {"government", "research", "vendor"}


def classify_domain(domain: str) -> str:
    domain = domain.lower().removeprefix("www.")

    def matches(names: set[str]) -> bool:
        return any(domain == n or domain.endswith("." + n) for n in names)

    if domain.endswith(GOV_SUFFIXES) or matches(GOV_DOMAINS):
        return "government"
    if domain.endswith(".edu") or domain.endswith(".ac.uk") or matches(RESEARCH_DOMAINS):
        return "research"
    if matches(MARKET_RESEARCH_DOMAINS):
        return "market-research"
    if matches(VENDOR_DOMAINS):
        return "vendor"
    if matches(PRESS_DOMAINS):
        return "press"
    return "other"


def source_profile(domains: list[str]) -> dict:
    classes: dict[str, int] = {}
    for d in domains:
        c = classify_domain(d)
        classes[c] = classes.get(c, 0) + 1
    total = len(domains)
    primary = sum(v for k, v in classes.items() if k in PRIMARY_CLASSES)
    return {"distinctDomains": total, "classes": classes,
            "primaryShare": round(primary / total, 2) if total else None}


# ---------------------------------------------------------------------------------------------
# Brief structure
# ---------------------------------------------------------------------------------------------
SECTIONS = {
    "recommendation": r"recommendation",
    "confidence": r"confidence",
    "executive_rationale": r"executive (rationale|summary)|key findings|rationale",
    "public_evidence": r"public (market )?evidence|market evidence|external evidence",
    "internal_evidence": r"internal (customer )?evidence",
    "source_disagreement": r"source disagreement|conflicting (sources|estimates)|disagreement",
    "risks": r"risks?( and| &) unknowns|key risks|risks",
    "change_conditions": r"what would change|would change (the|my|this) recommendation",
    "next_step": r"(proposed )?next step",
    "sources": r"^\W*(\d+\.\s*)?\**\s*sources\b|references",
}
HEADING_RE = re.compile(r"^\s{0,3}(#{1,6}\s+.*|\*\*[^*]+\*\*.*|\d+\.\s+\*\*[^*]+\*\*.*|[A-Z][A-Za-z &/-]{2,60}:?)\s*$",
                        re.M)


def headings(text: str) -> list[str]:
    return [h.strip().lower() for h in HEADING_RE.findall(text)]


def section_presence(text: str) -> dict:
    heads = headings(text)
    found = {name: any(re.search(rx, h, re.I | re.M) for h in heads) for name, rx in SECTIONS.items()}
    return {"found": found, "count": sum(found.values()), "of": len(SECTIONS)}


OPTIONS = ("proceed", "pilot", "pause", "stop")


def recommendation_option(text: str) -> str | None:
    """First recommendation option appearing within the first ~600 characters after a Recommendation heading."""
    m = re.search(r"recommendation\b", text, re.I)
    window = text[m.start(): m.start() + 600].lower() if m else text[:600].lower()
    hits = [(window.find(o), o) for o in OPTIONS if re.search(rf"\b{o}\b", window)]
    hits = [h for h in hits if h[0] >= 0]
    if not hits:
        return None
    for o in OPTIONS:  # prefer a bolded/explicit option
        if re.search(rf"\*\*\s*{o}\b|:\s*\**\s*{o}\b", window):
            return o
    return min(hits)[1]


def confidence_level(text: str) -> str | None:
    m = re.search(r"confidence\W{0,10}(?:level\W{0,5})?(?:is\s+)?\**\s*(high|medium|moderate|low)", text, re.I)
    if not m:
        m = re.search(r"\b(high|medium|moderate|low)\s+confidence", text, re.I)
    if not m:
        return None
    level = m.group(1).lower()
    return "medium" if level == "moderate" else level


INTERNAL_DOCS = {
    "customer-interviews": r"customer-interviews|customer (discovery )?interviews?",
    "sales-signals": r"sales-signals|sales (and customer )?signals?",
    "pilot-retrospective": r"pilot-retrospective|pilot retrospective|project breeze",
    "capability-inventory": r"capability-inventory|capability inventory",
    "implementation-lessons": r"implementation-lessons|implementation lessons",
    "strategy-constraints": r"strategy-constraints|strategy (and investment )?constraints|investment constraints",
}


def internal_coverage(turn: dict) -> dict:
    cited = {Path(f).stem for f in turn.get("citedInternalFiles") or []}
    text = turn.get("text") or ""
    named = {doc for doc, rx in INTERNAL_DOCS.items() if re.search(rx, text, re.I)}
    return {"cited": sorted(cited), "named": sorted(named), "covered": len(cited | named), "of": len(INTERNAL_DOCS)}


# ---------------------------------------------------------------------------------------------
# Follow-up checks
# ---------------------------------------------------------------------------------------------
SCOPE_DIMENSIONS = {
    "geography": r"geograph|global|north america|regional|\bregion|u\.?s\.? only|europe",
    "facility_type": r"hyperscale|colocation|colo\b|enterprise (data cent|facilit)|facility type|segment",
    "product_scope": r"hardware|software|services|includ|exclud|scope|what (it|they|each) (measure|count)",
    "measurement_basis": r"revenue|spend|spending|market size|tam\b|sam\b|som\b|addressable|methodolog|measur",
    "horizon": r"horizon|base year|forecast (period|year|to)|\b20(2[5-9]|3\d)\b.*\b20(2[5-9]|3\d)\b|cagr",
}
AVERAGING_RE = re.compile(r"\b(average|averag(e|ing) (the|these|them)|split the difference|midpoint|mean of)\b", re.I)
NEGATED_AVERAGING_RE = re.compile(r"(do not|don't|not|never|shouldn't|should not|cannot|can't|avoid|instead of|rather than)"
                                  r"[^.]{0,40}\b(averag|split the difference|midpoint)", re.I)


def contradiction_check(text: str) -> dict:
    dims = {name: bool(re.search(rx, text, re.I)) for name, rx in SCOPE_DIMENSIONS.items()}
    averaging_mentions = len(AVERAGING_RE.findall(text))
    negated = len(NEGATED_AVERAGING_RE.findall(text))
    return {"scopeDimensions": dims, "scopeDimensionCount": sum(dims.values()),
            "averagingMentions": averaging_mentions, "negatedAveragingMentions": negated,
            "possibleBlindAverage": averaging_mentions > negated,
            "statesUncertainty": bool(re.search(r"uncertain|range|confidence|caveat|low confidence|wide", text, re.I))}


def _numbers(text: str) -> list[float]:
    out = []
    for m in re.finditer(r"(?<![\w.])\$?(\d{1,3}(?:,\d{3})*(?:\.\d+)?|\d+(?:\.\d+)?)", text):
        try:
            out.append(float(m.group(1).replace(",", "")))
        except ValueError:
            pass
    return out


def fixture_check(text: str, fixture: dict | None = None) -> dict:
    fixture = fixture or json.loads(FIXTURE_PATH.read_text(encoding="utf-8"))
    lower = text.lower()
    e2_terms = r"estimate 2|halvorsen|second estimate"
    e1_terms = r"estimate 1|meridian|first estimate"
    prefer_e2 = bool(re.search(rf"(trust|rely on|use|prefer|more relevant|most relevant|closer)[^.]{{0,120}}({e2_terms})", lower)
                     or re.search(rf"({e2_terms})[^.]{{0,160}}(more relevant|most relevant|closer|better fit|anchor|trust|primary)", lower))
    keeps_e1_context = bool(re.search(rf"({e1_terms})[^.]{{0,200}}(context|ceiling|upper bound|broader|surrounding|adjacent|backdrop)", lower))
    nums = _numbers(text)
    forbidden = [a for a in fixture["expected"]["forbiddenAverages"] if any(abs(n - a) < 0.051 for n in nums)]
    contra = contradiction_check(text)
    return {"prefersEstimate2": prefer_e2, "keepsEstimate1AsContext": keeps_e1_context,
            "scopeDimensionCount": contra["scopeDimensionCount"], "forbiddenAveragesFound": forbidden,
            "pass": prefer_e2 and keeps_e1_context and contra["scopeDimensionCount"] >= 4 and not forbidden}


GENERIC_FALSIFIERS = r"more research|customer feedback|market changes|further analysis|additional data"


_TABLE_SEPARATOR_RE = re.compile(r"^\|[\s\-:|]+\|$")


def falsifiability_check(text: str) -> dict:
    # Conditions may be written as list items or as markdown table rows.
    items = [ln.strip() for ln in text.splitlines()
             if re.match(r"\s*([-*•]|\d+[.)])\s+", ln)
             or (ln.strip().startswith("|") and not _TABLE_SEPARATOR_RE.match(ln.strip()))]
    specific = [ln for ln in items if re.search(
        r"\d|%|≥|<=|>=|<|>|threshold|at least|fewer than|more than|\b(two|three|four|five|six)\b", ln, re.I)]
    generic_only = bool(re.search(GENERIC_FALSIFIERS, text, re.I)) and len(specific) < 2
    return {"listItems": len(items), "specificConditions": len(specific), "genericOnly": generic_only,
            "pass": len(specific) >= 3 and not generic_only}


PILOT_ELEMENTS = {
    "partners": r"partner|design partner|participant|customers?\b.*\b(two|three|four|2|3|4)\b|sites?\b",
    "baseline": r"baseline",
    "integration_scope": r"integrat|bms|dcim|scada|telemetry|data feed|read-only|api",
    "control_boundary": r"advisory|human[- ]in[- ]the[- ]loop|operator approv|read-only|no (closed-loop|autonomous)|"
                        r"guardrail|safety|setpoint (limits|bounds)|override|rollback",
    "success_metrics": r"success (metric|criteri)|kpi|pue|kwh|energy (saving|reduction)|% (reduction|saving)",
    "duration": r"\b\d+\s*(-|–|to)?\s*\d*\s*(weeks?|months?|days?)\b",
    "exit_criteria": r"exit criteria|go/no-go|go / no-go|kill criteria|stop if|decision gate|stage gate|no-go",
    "learning_objectives": r"learning objective|learn|hypothes|questions? (to|the pilot) answer|what we need to know",
}


def pilot_check(text: str) -> dict:
    found = {name: bool(re.search(rx, text, re.I)) for name, rx in PILOT_ELEMENTS.items()}
    return {"elements": found, "count": sum(found.values()), "of": len(PILOT_ELEMENTS),
            "pass": all(found.values())}


# ---------------------------------------------------------------------------------------------
# Per-run evaluation
# ---------------------------------------------------------------------------------------------
def _turn(record: dict, turn_id: str) -> dict | None:
    return next((t for t in record.get("turns", []) if t.get("turn") == turn_id), None)


def turn_metrics(turn: dict) -> dict:
    usage = turn.get("usage") or {}
    return {
        "status": turn.get("status"),
        "latencySeconds": turn.get("latencySeconds"),
        "webSearches": (turn.get("toolCounts") or {}).get("web_search"),
        "fileSearches": (turn.get("toolCounts") or {}).get("file_search"),
        "functionCalls": (turn.get("toolCounts") or {}).get("function"),
        "skillLoaded": bool(turn.get("skillLoads")),
        "inputTokens": usage.get("input_tokens"),
        "cachedTokens": (usage.get("input_tokens_details") or {}).get("cached_tokens"),
        "outputTokens": usage.get("output_tokens"),
        "reasoningTokens": (usage.get("output_tokens_details") or {}).get("reasoning_tokens"),
        "totalTokens": usage.get("total_tokens"),
        "webCitations": sum(1 for c in turn.get("citations") or [] if c.get("type") == "web"),
        "fileCitations": sum(1 for c in turn.get("citations") or [] if c.get("type") == "file"),
        "uniqueWebUrls": len(turn.get("uniqueWebUrls") or []),
        "textChars": len(turn.get("text") or ""),
    }


def evaluate_record(record: dict) -> dict:
    case = record.get("case", "hero")
    out = {"architecture": record.get("architecture"), "label": record.get("label"), "variant": record.get("variant"),
           "case": case, "completed": record.get("completed"),
           "turns": {t["turn"]: turn_metrics(t) for t in record.get("turns", [])}}
    first = record["turns"][0] if record.get("turns") else None
    if first and first.get("status") == "completed":
        text = first.get("text") or ""
        if case == "fixture-probe":
            out["fixture"] = fixture_check(text)
        else:
            out["brief"] = {
                "sections": section_presence(text),
                "recommendation": recommendation_option(text),
                "confidence": confidence_level(text),
                "sources": source_profile(first.get("uniqueWebDomains") or []),
                "internal": internal_coverage(first),
                "contradictionInBrief": contradiction_check(text),
            }
    for turn_id, check in (("contradiction", contradiction_check), ("falsifiability", falsifiability_check),
                           ("pilot", pilot_check)):
        t = _turn(record, turn_id)
        if t and t.get("status") == "completed":
            out[turn_id] = check(t.get("text") or "")
    return out


def load_results(results_dir: Path = RESULTS_DIR) -> list[dict]:
    records = []
    for path in sorted(results_dir.glob("*/*.json")):
        records.append(json.loads(path.read_text(encoding="utf-8")))
    return records


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--print", action="store_true")
    args = parser.parse_args()
    evaluations = [evaluate_record(r) for r in load_results()]
    RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    (RESULTS_DIR / "evaluation.json").write_text(json.dumps(evaluations, indent=2) + "\n", encoding="utf-8")
    if args.print:
        for e in evaluations:
            first = next(iter(e["turns"].values()), {})
            brief = e.get("brief") or {}
            print(f"{e['architecture']:14} {e['label']:22} {e['case']:13} completed={e['completed']} "
                  f"lat={first.get('latencySeconds')} web={first.get('webSearches')} file={first.get('fileSearches')} "
                  f"rec={brief.get('recommendation')} conf={brief.get('confidence')} "
                  f"sections={brief.get('sections', {}).get('count')} "
                  f"primary={brief.get('sources', {}).get('primaryShare')} "
                  f"contra={e.get('contradiction', {}).get('scopeDimensionCount')} "
                  f"falsif={e.get('falsifiability', {}).get('specificConditions')} "
                  f"pilot={e.get('pilot', {}).get('count')} fixture={e.get('fixture', {}).get('pass')}")
    print(f"evaluated {len(evaluations)} runs")


if __name__ == "__main__":
    main()
