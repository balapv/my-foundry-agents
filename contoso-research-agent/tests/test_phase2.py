"""Phase 2: final Architecture A agent - instructions, configuration, corpus, cases and evaluation helpers."""

from __future__ import annotations

import ast
import json
import re

import pytest

from conftest import EVALUATION_DIR, EVIDENCE_DIR, ROOT, load_json

FINAL_DIR = ROOT / "agents" / "final"
INSTRUCTIONS = (FINAL_DIR / "instructions.md").read_text(encoding="utf-8")
BASIC_INSTRUCTIONS = (ROOT / "agents" / "basic" / "instructions.md").read_text(encoding="utf-8")
CASES = load_json(EVALUATION_DIR / "phase2-cases.json")
MANIFEST = load_json(EVIDENCE_DIR / "evidence-manifest.json")
HERO_LEAKAGE = ["data center", "data-center", "datacenter", "cooling", "energy", "breeze", "pue", "chiller",
                "design partner", "design-partner", "market estimates are very different", "medium confidence",
                "contoso should", "hyperscale", "facility"]


# --- instructions -------------------------------------------------------------------------------------

def test_final_instructions_have_no_hero_or_domain_leakage():
    lower = INSTRUCTIONS.lower()
    assert [t for t in HERO_LEAKAGE if t in lower] == []


def test_final_instructions_extend_the_winning_baseline():
    """Phase 1 A methodology is kept; only plan-first and internal attribution (plus generic calibration) are added."""
    for concept in ("Source quality", "Freshness", "Corroboration", "Conflicting figures", "Do not average",
                    "Internal evidence", "Fact versus inference", "{{TODAY}}"):
        assert concept in INSTRUCTIONS, concept
    assert "## Research plan first" in INSTRUCTIONS and "## Internal attribution" in INSTRUCTIONS
    assert "## Research plan first" not in BASIC_INSTRUCTIONS


def test_plan_first_instruction_is_concise_and_does_not_expose_reasoning():
    section = INSTRUCTIONS.split("## Research plan first", 1)[1].split("##", 1)[0]
    assert "2-4 sentences" in section and "before your first search" in section
    assert "State the plan, not your reasoning" in section
    assert len(section.split()) < 90


def test_internal_attribution_instruction_requires_title_page_and_forbids_invention():
    section = INSTRUCTIONS.split("## Internal attribution", 1)[1].split("##", 1)[0]
    assert "(Short Title, p. N)" in section
    assert "Never invent a document, title or page number" in section
    assert "without a page" in section
    # The example is a placeholder, not a real document title.
    assert not any(d["shortTitle"] in section for d in MANIFEST["documents"])


def test_final_instructions_allow_every_recommendation_outcome():
    for outcome in ("invest", "pilot", "pause", "do not invest"):
        assert outcome in INSTRUCTIONS.lower()
    assert re.search(r"High / Medium / Low", INSTRUCTIONS)


def test_final_instructions_define_each_outcome_and_confidence_level():
    """Without definitions, Phase 2 v1 never chose Pause or Low; each outcome and level needs an evidence criterion."""
    for label in ("**Invest**:", "**Pilot**:", "**Pause**:", "**Do not invest**:",
                  "**High**:", "**Medium**:", "**Low**:"):
        assert label in INSTRUCTIONS, label


def test_final_instructions_respect_user_source_limits():
    assert "unless the user limits which sources to use" in INSTRUCTIONS


def test_final_output_sections():
    for name in ("Recommendation", "Confidence", "Executive rationale", "Public market evidence",
                 "Internal Contoso evidence", "Source disagreement", "Risks and unknowns",
                 "What would change my recommendation", "Proposed next step", "Sources"):
        assert f"**{name}**" in INSTRUCTIONS, name


# --- configuration ------------------------------------------------------------------------------------

def _create_agent_source() -> str:
    return (FINAL_DIR / "create_agent.py").read_text(encoding="utf-8")


def test_final_agent_is_basic_prompt_agent_with_web_and_file_search_only():
    source = _create_agent_source()
    tree = ast.parse(source)
    imported = {alias.name for node in ast.walk(tree) if isinstance(node, ast.ImportFrom) for alias in node.names}
    assert {"PromptAgentDefinition", "WebSearchTool", "FileSearchTool"} <= imported
    forbidden = {"HostedAgentDefinition", "CodeInterpreterTool", "MCPTool", "FunctionTool", "A2ATool",
                 "DeepResearchTool", "BingGroundingAgentTool"}
    assert imported.isdisjoint(forbidden)
    from agents.final import create_agent

    assert create_agent.EXPECTED_TOOLS == ["web_search", "file_search"]


def test_no_copilot_harness_or_skill_runtime_on_final_agent():
    code = re.sub(r'"""[\s\S]*?"""', "", _create_agent_source()).lower()
    # The only permitted mentions are the live verify() check that asserts no harness fields are present.
    for term in ("toolset", "skills/", "agents.harness", "deep_research", "deep-research", "subagent",
                 "create_version_from_code", "create_version_from_manifest"):
        assert term not in code, term
    definition = re.search(r"PromptAgentDefinition\(([\s\S]*?)\)\s*,\s*\)", _create_agent_source()).group(1)
    assert "tools=[WebSearchTool(), FileSearchTool(" in definition


def test_final_agent_name_default():
    from agents.final import create_agent

    assert "contoso-research-agent" in _create_agent_source()
    assert create_agent.STATE_KEY == "final"


def test_instructions_hash_is_stable():
    from agents.final import create_agent

    assert re.fullmatch(r"[0-9a-f]{64}", create_agent.instructions_sha256())
    assert create_agent.instructions_sha256() == create_agent.instructions_sha256()


# --- File Search corpus -------------------------------------------------------------------------------

def test_file_search_corpus_is_exactly_the_six_internal_documents():
    from agents.common import evidence_pdfs

    names = sorted(p.name for p in evidence_pdfs())
    assert names == sorted(["customer-interviews.pdf", "sales-signals.pdf", "pilot-retrospective.pdf",
                            "capability-inventory.pdf", "implementation-lessons.pdf", "strategy-constraints.pdf"])
    pdfs = sorted(p.name for p in EVIDENCE_DIR.glob("*.pdf"))
    assert pdfs == names, "no other PDFs may sit beside the corpus"


def test_every_pdf_page_carries_a_short_title_page_marker():
    from phase2 import pdf_pages

    for d in MANIFEST["documents"]:
        pages = pdf_pages(d["documentId"])
        assert len(pages) == d["pages"]
        for number, text in enumerate(pages, 1):
            assert text.startswith(f"{d['shortTitle'].lower()} - page {number} "), (d["documentId"], number)


def test_corpus_excludes_evaluation_and_answer_material():
    corpus = " ".join(" ".join(__import__("phase2").pdf_pages(d["documentId"])) for d in MANIFEST["documents"])
    for term in ("bake-off", "rubric", "expected recommendation", "answer key", "phase2", "skill.md",
                 "northbridge", "litware life sciences", "contradiction fixture"):
        assert term not in corpus, term


# --- generalization, diversity and calibration ---------------------------------------------------------

def test_generalization_cases_cover_required_outcomes_and_confidence():
    gen = {c["id"]: c for c in CASES["generalization"]}
    assert set(gen) == {"B1-strong", "B2-weak", "B3-poor-fit", "B4-contradictory"}
    outcomes = {c["expected"]["recommendation"] for c in gen.values()} | {CASES["hero"]["expected"]["recommendation"]}
    assert outcomes == {"invest", "pilot", "pause", "do-not-invest"}
    confidences = {c["expected"]["confidence"] for c in gen.values()} | {CASES["hero"]["expected"]["confidence"]}
    assert {"high", "medium", "low"} <= {x for c in confidences for x in c.split("-or-")}


def test_generalization_cases_are_simpler_than_hero_and_self_contained():
    for case in CASES["generalization"]:
        assert 3 <= len(case["evidence"]) <= 6
        assert any(e.startswith("[P") for e in case["evidence"]) and any(e.startswith("[I") for e in case["evidence"])
        assert "data center" not in json.dumps(case).lower() and "cooling" not in json.dumps(case).lower()


def test_contradiction_types_cover_every_required_cause():
    causes = {c["cause"] for c in CASES["contradictionTypes"]}
    assert causes == {"geography", "market definition", "forecast horizon", "measurement basis",
                      "included products/services", "old versus updated report",
                      "internal findings versus external market narrative"}
    from phase2 import CAUSE_TERMS

    assert set(CAUSE_TERMS) == causes


def test_runner_builds_prompts_for_every_case():
    from agents.final.run_research import case_ids, prompts_for

    for case in case_ids():
        prompts = prompts_for(case, follow_ups=True)
        assert prompts and all(p for _, p in prompts)
    assert [t for t, _ in prompts_for("hero", True)] == ["hero", "contradiction", "falsifiability", "pilot"]
    assert len(prompts_for("hero", False)) == 1
    assert "[I2]" in prompts_for("B2-weak", True)[0][1]


# --- evaluation helpers -------------------------------------------------------------------------------

@pytest.mark.parametrize("text,expected", [
    ("## Recommendation\nRun a focused, bounded design-partner pilot rather than a broad launch.", "pilot"),
    ("**Recommendation** - Invest now and build the product for broad launch.", "invest"),
    ("1. **Recommendation** - Do not invest. The market is too small.", "do-not-invest"),
    ("## Recommendation\nPause investment and gather specific evidence before committing.", "pause"),
    ("Plan text first.\n## 1. Recommendation\n**Pilot: invest in a capped incubation, not a full launch.**", "pilot"),
    ("## 1. Recommendation\n\n**Pilot: fund a capped incubation.** Defer autonomous control.", "pilot"),
    ("## Recommendation\n**Do not invest.** Customers lack budgets.", "do-not-invest"),
    ("I'll assess demand and delivery.## Recommendation\n**Invest in a staged product launch**, gated on conversions.",
     "invest"),
])
def test_classify_recommendation(text, expected):
    from phase2 import classify_recommendation

    assert classify_recommendation(text) == expected


@pytest.mark.parametrize("text,expected", [("## Confidence\nMedium - evidence is mixed.", "medium"),
                                           ("**Confidence** - High. Sources agree.", "high"),
                                           ("## Confidence\nLow: the two surveys conflict.", "low"),
                                           ("## 2. Confidence\n**Medium.** Evidence is mixed.", "medium"),
                                           ("Plan text.## Confidence\n**High.** Sources agree.", "high")])
def test_classify_confidence(text, expected):
    from phase2 import classify_confidence

    assert classify_confidence(text) == expected


def test_parse_attributions_and_page_validation():
    from phase2 import attribution_summary, parse_attributions

    text = ("Most customers were interested (Customer Interviews, p. 4). The pilot saved little "
            "(Project Breeze Pilot Retrospective, p. 1; Capability Inventory, pp. 1-2). "
            "Unknown (Market Memo, p. 3). Bad page (Strategy Constraints, p. 9). Title only (Sales and Customer Signals).")
    atts = parse_attributions(text)
    assert [a["documentId"] for a in atts] == ["customer-interviews", "pilot-retrospective", "capability-inventory",
                                               None, "strategy-constraints", "sales-signals"]
    assert atts[2]["pages"] == [1, 2]
    summary = attribution_summary(text)
    assert summary["unknownTitles"] == ["Market Memo, p. 3"]
    assert summary["invalidPages"] == ["Strategy Constraints, p. 9"]
    assert summary["withPage"] == 4


def test_evidence_page_lookup_finds_corrected_statistic():
    from phase2 import evidence_exact_page

    assert evidence_exact_page("customer-interviews", 4, "10 of 11 customers expressed Medium or High interest")
    assert not evidence_exact_page("customer-interviews", 2, "10 of 11 customers expressed Medium or High interest")


def test_plan_preamble_detection():
    from phase2 import plan_preamble

    items = [{"type": "reasoning"}, {"type": "message", "content": [{"text": "I'll examine demand and capability."}]},
             {"type": "web_search_call"}, {"type": "message", "content": [{"text": "## Recommendation ..."}]}]
    assert plan_preamble(items)["preambleBeforeFirstTool"] is True
    assert plan_preamble(items[2:])["preambleBeforeFirstTool"] is False
    assert plan_preamble([items[1]])["preambleBeforeFirstTool"] is False  # no tool call: not "before research"


def test_leading_plan_in_text():
    from phase2 import leading_plan_in_text

    assert leading_plan_in_text("I'll examine demand, competitors, customer evidence and our delivery capability.\n\n## Recommendation\nPilot.")
    assert not leading_plan_in_text("## Recommendation\nPilot.")


def test_stale_statistic_and_averaging_detectors():
    from phase2 import averaged, contradiction_cause_hit, stale_statistics

    assert stale_statistics("Nine of eleven agreed; 9 of 11 said so") == ["Nine of eleven", "9 of 11"]
    assert stale_statistics("10 of 11 customers; reporting requests outnumber optimization 11 to 9") == []
    assert averaged("The midpoint is about $5B.") and not averaged("Do not average these figures.")
    assert contradiction_cause_hit("One is North American, one is global.", "geography")


def test_phase2_summary_tolerates_failed_turns():
    from phase2 import summarize_run

    record = {"label": "x", "case": "hero", "completed": False, "agent": {"version": "1"},
              "turns": [{"turn": "hero", "status": "exception", "latencySeconds": 3.0,
                         "error": {"type": "RateLimitError", "message": "429"}}]}
    summary = summarize_run(record)
    assert summary["turns"]["hero"]["status"] == "exception" and summary["turns"]["hero"]["recommendation"] is None


# --- Phase 2.5: public citation quality ---------------------------------------------------------------

V3_INSTRUCTIONS = (FINAL_DIR / "history" / "instructions-v3.md").read_text(encoding="utf-8")


def test_validated_v3_instructions_are_preserved_unchanged():
    import hashlib

    digest = hashlib.sha256((FINAL_DIR / "history" / "instructions-v3.md").read_bytes().replace(b"\r\n", b"\n"))
    assert digest.hexdigest().startswith("f8a5267a4197")


def test_citation_hardening_changes_only_the_research_standards_section():
    """Plan-first, attribution, outcome/confidence definitions and output format are untouched since v3."""
    def outside_standards(text: str) -> str:
        head, rest = text.split("## Research standards", 1)
        return head + "## " + rest.split("\n## ", 1)[1]

    assert outside_standards(INSTRUCTIONS) == outside_standards(V3_INSTRUCTIONS)
    v3_bullets = {b.split("**")[0] for b in V3_INSTRUCTIONS.split("\n- **")[1:]}
    current_bullets = {b.split("**")[0] for b in INSTRUCTIONS.split("\n- **")[1:]}
    assert v3_bullets <= current_bullets and current_bullets - v3_bullets == {"Verified precision."}


def test_public_citation_instruction_is_specific_dated_and_verified():
    standards = INSTRUCTIONS.split("## Research standards", 1)[1].split("\n## ", 1)[0]
    assert "specific report, article, chapter or data page that directly supports the claim" in standards
    assert "not a publisher home, search, topic or listing page" in standards
    assert "year or date of each material statistic" in standards
    assert "historical with their year" in standards and "Never present an older statistic as current" in standards
    assert "only when a retrieved source shows it" in standards
    assert "use a better-supported figure, or state the limitation" in standards


def test_citation_hardening_has_no_publisher_or_domain_leakage():
    lower = INSTRUCTIONS.lower()
    for term in ("iea", "lbnl", "berkeley", "uptime", "426", "twh", "2030", "international energy"):
        assert not re.search(rf"\b{re.escape(term)}\b", lower), term


@pytest.mark.parametrize("url,expected", [
    ("https://www.iea.org/reports/energy-and-ai/energy-demand-from-ai", []),
    ("https://www.iea.org/reports/key-questions/executive-summary%C2%A0", ["trailing-encoded-whitespace"]),
    ("https://example.org/report/chapter-2%20", ["trailing-encoded-whitespace"]),
    ("https://www.iea.org/analysis/all", ["generic-landing-page"]),
    ("https://www.example.gov/", ["generic-landing-page"]),
    ("https://example.com/find?q=market+size", ["search-results-page"]),
    ("https://example.com/report.pdf?__cf_chl_tk=abc", ["challenge-token"]),
    ("https://example.org/reports/outlook/summary?ref=newsletter", ["tracking-parameter"]),
    ("https://example.org/reports/outlook?amp%3B_bhlid=abc123", ["tracking-parameter"]),
    ("https://example.org/reports/outlook?utm_source=x&page=2", ["tracking-parameter"]),
    ("https://example.org/data/table?page=2", []),
])
def test_url_presentation_flags(url, expected):
    from phase2 import url_flags, url_presentation_flags

    assert url_presentation_flags(url) == expected
    assert url_flags([url]) == ({url: expected} if expected else {})


# --- experimental assets stay visible but unselected -----------------------------------------------------

def test_phase1_experimental_assets_are_kept_and_marked():
    for path in ("agents/harness/create_agent.py", "agents/harness/run_research.py", "skills/research/SKILL.md",
                 "benchmarks/deep_research.py"):
        assert (ROOT / path).exists(), path
    readme = (ROOT / "README.md").read_text(encoding="utf-8").lower()
    assert "not selected" in readme and "future variant" in readme and "contoso-research-agent" in readme
