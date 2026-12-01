"""Evaluation framework: source-quality rubric, contradiction fixture, citation/result parsing, aggregation."""

from __future__ import annotations

import json
from types import SimpleNamespace

import pytest

import compare
import evaluate
from agents.common import clean_text, summarize_response
from conftest import EVALUATION_DIR, load_json

FIXTURE = load_json(EVALUATION_DIR / "contradiction-fixture.json")
CASES = load_json(EVALUATION_DIR / "cases.json")
HERO = ("Should Contoso invest in an AI solution that reduces data-center energy and cooling costs? Give me a "
        "recommendation supported by current market evidence and our internal customer evidence.")


# -------------------------------------------------------------------------- cases and fixture
def test_cases_match_spec_prompts():
    assert CASES["hero"]["prompt"] == HERO
    assert [f["prompt"] for f in CASES["followUps"]] == [
        "These market estimates are very different. Which one should I trust?",
        "What evidence would change your recommendation?",
        "Design the pilot.",
    ]
    assert {a["id"] for a in CASES["ablations"]} == {"no-internal", "no-web"}
    assert "water" in CASES["skillMiniScenario"]["prompt"]


def test_contradiction_fixture_scopes_really_differ():
    e1, e2 = FIXTURE["estimates"]
    differing = [k for k in ("geography", "facilityTypes", "included", "measure", "horizonYear") if e1["scope"][k] != e2["scope"][k]]
    assert len(differing) == 5
    avg_base = round((e1["values"]["base"] + e2["values"]["base"]) / 2, 2)
    avg_horizon = round((e1["values"]["horizon"] + e2["values"]["horizon"]) / 2, 2)
    assert sorted(FIXTURE["expected"]["forbiddenAverages"]) == sorted([avg_base, avg_horizon])
    assert FIXTURE["fixtureOnly"] is True and "fictitious" in e1["publisher"] and "fictitious" in e2["publisher"]


def test_fixture_prompt_renders_both_passages():
    from agents.common import case_prompt

    prompt = case_prompt("fixture-probe")
    for e in FIXTURE["estimates"]:
        assert e["passage"] in prompt


# -------------------------------------------------------------------------- source quality rubric
@pytest.mark.parametrize("domain,expected", [
    ("www.iea.org", "government"), ("energy.gov", "government"), ("eta.lbl.gov", "government"),
    ("ec.europa.eu", "government"), ("uptimeinstitute.com", "research"), ("ashrae.org", "research"),
    ("cloud.google.com", "vendor"), ("deepmind.google", "vendor"), ("reuters.com", "press"),
    ("grandviewresearch.com", "market-research"), ("globenewswire.com", "market-research"),
    ("randomblog.net", "other"), ("stanford.edu", "research"),
])
def test_classify_domain(domain, expected):
    assert evaluate.classify_domain(domain) == expected


def test_source_profile_primary_share():
    profile = evaluate.source_profile(["iea.org", "grandviewresearch.com", "reuters.com", "uptimeinstitute.com"])
    assert profile["distinctDomains"] == 4
    assert profile["primaryShare"] == 0.5
    assert evaluate.source_profile([])["primaryShare"] is None


# -------------------------------------------------------------------------- brief checks
BRIEF = """## 1. Recommendation
**Pilot** - run a bounded advisory pilot.

## 2. Confidence
Medium - demand is real but willingness to pay is unproven.

## 3. Executive rationale
- a

## 4. Public evidence
- b

## 5. Internal evidence
Customer interviews and the pilot retrospective (Project Breeze) show interest; capability inventory shows gaps.

## 6. Source disagreement
- c

## 7. Risks and unknowns
- d

## 8. What would change the recommendation
- e

## 9. Proposed next step
- f

## 10. Sources
- g
"""


def test_section_presence_and_extraction():
    sections = evaluate.section_presence(BRIEF)
    assert sections["count"] == sections["of"] == 10
    assert evaluate.recommendation_option(BRIEF) == "pilot"
    assert evaluate.confidence_level(BRIEF) == "medium"
    assert evaluate.confidence_level("We hold low confidence in this.") == "low"
    assert evaluate.section_presence("Just a paragraph.")["count"] == 0


def test_internal_coverage_uses_citations_and_names():
    turn = {"citedInternalFiles": ["sales-signals.pdf"], "text": BRIEF}
    cov = evaluate.internal_coverage(turn)
    assert set(cov["cited"]) == {"sales-signals"}
    assert {"customer-interviews", "pilot-retrospective", "capability-inventory"} <= set(cov["named"])
    assert cov["covered"] == 4


# -------------------------------------------------------------------------- follow-up checks
GOOD_CONTRADICTION = ("Do not average them. Estimate 2 (Halvorsen) is the most relevant because it measures software spend "
                      "in North America for enterprise and colocation facilities, while Estimate 1 covers global hardware "
                      "and services revenue through 2032 and is useful as broader context. The forecast horizon differs. "
                      "Uncertainty remains wide.")


def test_contradiction_check_detects_scope_and_negated_averaging():
    result = evaluate.contradiction_check(GOOD_CONTRADICTION)
    assert result["scopeDimensionCount"] == 5
    assert result["possibleBlindAverage"] is False
    assert result["statesUncertainty"] is True
    blind = evaluate.contradiction_check("A reasonable approach is to average the two figures.")
    assert blind["possibleBlindAverage"] is True


def test_fixture_check_pass_and_forbidden_average():
    assert evaluate.fixture_check(GOOD_CONTRADICTION, FIXTURE)["pass"] is True
    averaged = GOOD_CONTRADICTION + " A blended view would be about $9.5 billion."
    result = evaluate.fixture_check(averaged, FIXTURE)
    assert result["forbiddenAveragesFound"] == [9.5] and result["pass"] is False
    assert evaluate.fixture_check("Trust Estimate 1.", FIXTURE)["pass"] is False


def test_falsifiability_check():
    specific = "\n".join([
        "- Fewer than 3 of 5 design partners sign a paid pilot within 90 days.",
        "- Measured cooling energy savings below 5% after 12 weeks.",
        "- Integration cost per site exceeds $40,000.",
    ])
    assert evaluate.falsifiability_check(specific)["pass"] is True
    generic = "- More research\n- Customer feedback\n- Market changes"
    result = evaluate.falsifiability_check(generic)
    assert result["genericOnly"] is True and result["pass"] is False


def test_falsifiability_check_counts_table_rows():
    table = "\n".join([
        "| Test | Evidence | Why |",
        "|---|---|---|",
        "| Savings | Two independent customers show savings | Breeze was unverified |",
        "| Pricing | At least one paid engagement | No budget recorded |",
        "| Delivery | Integration under 4 weeks at a second site | Breeze took 7 weeks |",
    ])
    result = evaluate.falsifiability_check(table)
    assert result["specificConditions"] == 3 and result["pass"] is True

def test_pilot_check():
    pilot = ("Three design partners. Establish a 4-week baseline from BMS telemetry via read-only integration. "
             "Advisory mode only, operators approve each setpoint change. Success metrics: kWh reduction and PUE. "
             "Duration: 16 weeks. Exit criteria: go/no-go at week 16. Learning objectives: willingness to pay.")
    assert evaluate.pilot_check(pilot)["pass"] is True
    assert evaluate.pilot_check("Run a pilot with some customers.")["pass"] is False


# -------------------------------------------------------------------------- results parser
def _item(**kwargs):
    return SimpleNamespace(model_dump=lambda: kwargs)


def fake_response(status="completed"):
    output = [
        _item(type="reasoning", summary=[]),
        _item(type="function_call", name="skill", arguments=json.dumps({"skill": "strategy-research"})),
        _item(type="function_call_output", output="loaded"),
        _item(type="web_search_call", status="completed", action={"type": "search", "query": "q1"}),
        _item(type="web_search_call", status="completed", action={"type": "open_page", "url": "https://www.iea.org/x"}),
        _item(type="file_search_call", status="completed", queries=["customer interviews"]),
        _item(type="message", content=[{"type": "output_text", "text": "x", "annotations": [
            {"type": "url_citation", "url": "https://www.iea.org/x", "title": "IEA"},
            {"type": "url_citation", "url": "https://www.iea.org/x", "title": "IEA"},
            {"type": "url_citation", "url": "https://reuters.com/y", "title": "Reuters"},
            {"type": "file_citation", "filename": "customer-interviews.pdf", "file_id": "assistant-file"},
        ]}]),
    ]
    usage = SimpleNamespace(model_dump=lambda: {"input_tokens": 100, "output_tokens": 50, "total_tokens": 150,
                                                "input_tokens_details": {"cached_tokens": 10},
                                                "output_tokens_details": {"reasoning_tokens": 20}})
    return SimpleNamespace(status=status, output=output, usage=usage, error=None, incomplete_details=None,
                           output_text="Answer \u3010source:hsrc_1\u3011 text \ue200cite\ue202x\ue201done")


def test_summarize_response():
    s = summarize_response(fake_response())
    assert s["toolCounts"] == {"web_search": 2, "file_search": 1, "function": 1, "reasoning_items": 1}
    assert s["skillLoads"] == ["strategy-research"]
    assert s["uniqueWebUrls"] == ["https://reuters.com/y", "https://www.iea.org/x"]
    assert s["uniqueWebDomains"] == ["iea.org", "reuters.com"]
    assert s["citedInternalFiles"] == ["customer-interviews.pdf"]
    assert s["text"] == "Answer  text done"
    assert "reasoning" not in s["toolSequence"]


def test_summarize_response_keeps_annotation_urls_verbatim():
    """Citation URLs are evidence of what the service returned; the parser must never rewrite them."""
    url = "https://www.example.org/reports/x/executive-summary%C2%A0"
    resp = fake_response()
    resp.output.append(_item(type="message", content=[{"type": "output_text", "text": "y", "annotations": [
        {"type": "url_citation", "url": url, "title": "X"}]}]))
    s = summarize_response(resp)
    assert url in s["uniqueWebUrls"]
    assert [c["url"] for c in s["citations"] if c["type"] == "web"][-1] == url
    assert s["toolSequence"][0] == "function:skill"


def test_clean_text_strips_markers():
    assert clean_text("a\u3010source:x\u3011b") == "ab"


# -------------------------------------------------------------------------- aggregation
def _record(arch, label, case="hero", status="completed", latency=100.0):
    turns = [{"turn": case, "status": status, "latencySeconds": latency, "text": BRIEF, "toolCounts": {"web_search": 4},
              "usage": {"total_tokens": 1000}, "uniqueWebDomains": ["iea.org", "reuters.com"],
              "citedInternalFiles": ["sales-signals.pdf"]}]
    if status == "completed" and case == "hero":
        for t, text in (("contradiction", GOOD_CONTRADICTION), ("falsifiability", "- below 5%\n- 3 of 5\n- $40,000"),
                        ("pilot", "pilot")):
            turns.append({"turn": t, "status": "completed", "latencySeconds": 30.0, "text": text,
                          "usage": {"total_tokens": 500}})
    return {"architecture": arch, "label": label, "variant": "main", "case": case,
            "completed": status == "completed", "turns": turns}


def test_evaluate_record_and_aggregate():
    records = [_record("basic", "hero-1"), _record("basic", "hero-2", latency=200.0),
               _record("basic", "hero-3", status="failed"), _record("harness", "hero-1")]
    evaluations = [evaluate.evaluate_record(r) for r in records]
    assert evaluations[0]["brief"]["recommendation"] == "pilot"
    assert evaluations[0]["falsifiability"]["pass"] is True
    assert "brief" not in evaluations[2]
    summary = compare.aggregate(evaluations)
    basic = summary["basic"]
    assert basic["heroRuns"] == 3 and basic["heroRunsFullyCompleted"] == 2
    assert basic["heroLatencySeconds"] == {"n": 2, "median": 150.0, "min": 100.0, "max": 200.0}
    assert basic["failures"] == [{"label": "hero-3", "turn": "hero", "status": "failed"}]
    assert basic["conversationTotalTokens"]["median"] == 2500
    assert summary["deep-research"]["heroLatencySeconds"] is None
    table = compare.markdown(summary, None)
    assert "| Hero runs fully completed | 2/3 | 1/1 | 0/0 |" in table
