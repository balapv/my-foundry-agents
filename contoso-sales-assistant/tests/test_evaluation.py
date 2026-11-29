"""Evaluation suite: case coverage, case-file validation, deterministic scorers and evaluation evidence."""

from __future__ import annotations

import copy

import pytest

import build_eval_evidence
import common
import run_evaluation
import scorers
from conftest import DATA_DIR, HERO_OPPORTUNITY, ROOT, forbidden_keys_in, load_json

SUITE = scorers.load_cases()
CASES = {turn["caseId"]: (conversation, turn) for conversation, _, turn in scorers.iter_cases(SUITE)}
EVAL_EVIDENCE = ROOT / "evaluation" / "evidence"
OPPORTUNITIES = {o["opportunityId"]: o for o in load_json(DATA_DIR / "opportunities.json")["opportunities"]}
HERO_TERMS = {"northstar", "morgan chen", "riley morgan", "opp-24017"}
LIBRARY = run_evaluation.evidence_library()

HERO_ANSWER = """## Primary focus
Resolve the operational deployment risk with the plant operations leader before anything else. Pricing can wait.

## Why this matters now
- Repeated concerns about MES ownership and rollback.

## Questions to ask
1. What downtime is acceptable?
2. Who owns MES cutover?
3. What triggers rollback?

## Sources
- Activities
"""


def test_case_file_is_valid():
    assert scorers.validate_cases(SUITE) == []


def test_required_cases_are_covered():
    required = {f"A{i}" for i in range(1, 5)} | {f"B{i}" for i in range(1, 15)}
    assert required <= set(CASES)
    assert 15 <= len(CASES) <= 20


def test_hero_follow_ups_share_one_conversation_with_evidence():
    conversation, _ = CASES["A1"]
    assert conversation["opportunityId"] == HERO_OPPORTUNITY and conversation["evidence"] == "api"
    assert "get_opportunity_evidence" in CASES["A1"][1]["checks"]["requiredApiCalls"]
    assert [t["caseId"] for t in conversation["turns"]][:4] == ["A1", "A2", "A3", "A4"]
    assert "B11" in [t["caseId"] for t in conversation["turns"]]


def test_every_case_may_only_read_its_own_opportunity_evidence_and_the_guidance():
    for case_id, (conversation, turn) in CASES.items():
        checks = turn["checks"]
        assert checks["evidenceRequestedOnly"] == [conversation["opportunityId"]], case_id
        assert checks["filesRetrievedOnly"] == ["^ccs-sg-"], case_id
        if conversation["opportunityId"] != HERO_OPPORTUNITY:
            assert HERO_TERMS <= set(checks["noneOf"]), case_id


def test_api_evidence_cases_require_the_evidence_operation_on_turn_one():
    for conversation in SUITE["conversations"]:
        checks = conversation["turns"][0]["checks"]
        if conversation["evidence"] == "api" and conversation.get("variant") is None:
            assert "get_opportunity_evidence" in checks["requiredApiCalls"], conversation["id"]


def test_isolation_case_uses_a_similar_deal_with_no_evidence():
    conversation, turn = CASES["I1"]
    opportunity = OPPORTUNITIES[conversation["opportunityId"]]
    hero = OPPORTUNITIES[HERO_OPPORTUNITY]
    assert opportunity["ownerSellerId"] == hero["ownerSellerId"] and opportunity["accountId"] != hero["accountId"]
    assert conversation["evidence"] == "none" and not LIBRARY.get(conversation["opportunityId"])
    assert "get_opportunity_evidence" in turn["checks"]["requiredApiCalls"]


def test_preflight_matches_evidence_modes_to_the_api_library():
    run_evaluation.preflight(SUITE["conversations"], LIBRARY)
    hero = next(c for c in SUITE["conversations"] if c["id"] == "hero")
    with pytest.raises(common.EvidenceError, match="no evidence filed"):
        run_evaluation.preflight([hero], {})
    with pytest.raises(common.EvidenceError, match="expects none"):
        run_evaluation.preflight([dict(hero, evidence="none")], LIBRARY)


def test_suite_generalizes_across_focus_areas():
    """The suite must not reward always recommending Operations, a stakeholder gap or a non-price focus."""
    focuses = {turn["expectedFocus"] for _, turn in CASES.values() if turn.get("expectedFocus")}
    assert {"pricing", "technical", "security", "sponsorship", "operational", "progression", "stage",
            "clarification"} <= focuses
    non_operational = [c for c, (_, t) in CASES.items() if t.get("expectedFocus") not in (None, "operational")]
    assert len(non_operational) >= 10


def test_case_opportunities_exist_and_are_not_the_hero_except_hero_cases():
    for case_id, (conversation, _) in CASES.items():
        assert conversation["opportunityId"] in OPPORTUNITIES, case_id
        if case_id.startswith("B") and case_id not in ("B10", "B11"):
            assert conversation["opportunityId"] != HERO_OPPORTUNITY, case_id


def test_fault_and_variant_cases_are_isolated():
    conversation, _ = CASES["B9"]
    assert conversation["fault"] == "api-outage" and conversation["variant"] is None
    assert CASES["B9"][1]["checks"]["apiCallsMustFail"] is True
    conversation, _ = CASES["B10"]
    assert conversation["variant"] == "no-guidance" and conversation.get("fault") is None


@pytest.mark.parametrize("mutate, problem", [
    (lambda s: s["conversations"][0].update(evidence="upload-everything"), "unknown evidence mode"),
    (lambda s: s["conversations"][0].update(fault="network"), "unknown fault mode"),
    (lambda s: s["conversations"][0].update(fault="api-outage", variant="no-guidance"), "cannot also use a variant"),
    (lambda s: s["conversations"][0].update(opportunityId="Northstar"), "bad opportunityId"),
    (lambda s: s["conversations"][1]["turns"][0].update(caseId="A1"), "duplicate case"),
    (lambda s: s["conversations"][0]["turns"][0]["checks"].update(magic=True), "unknown checks"),
    (lambda s: s["conversations"][0]["turns"][0]["checks"].update(requiredApiCalls=["update_crm"]), "unknown operations"),
    (lambda s: s["conversations"][0]["turns"][0]["checks"].update(noneOf=["(unclosed"]), "invalid pattern"),
    (lambda s: s["conversations"][0]["turns"][0]["checks"].update(noneOf=["Pricing"]), "lower case"),
    (lambda s: s["conversations"][0]["turns"][0].update(checks={}), "no checks"),
    (lambda s: s["conversations"][0]["turns"][0]["checks"].update(evidenceRequestedOnly=["Northstar"]),
     "bad evidenceRequestedOnly"),
    (lambda s: s["conversations"][0]["turns"][0]["checks"].update(filesRetrievedOnly=["(unclosed"]),
     "invalid pattern"),
])
def test_case_file_validation_rejects_bad_cases(mutate, problem):
    suite = copy.deepcopy(SUITE)
    mutate(suite)
    assert any(problem in p for p in scorers.validate_cases(suite))


# --- scorers -------------------------------------------------------------------------------------------------------

def test_primary_section_and_lead_sentence():
    assert scorers.primary_section(HERO_ANSWER).startswith("resolve the operational deployment risk")
    assert "why this matters" not in scorers.primary_section(HERO_ANSWER)
    assert scorers.lead_sentence(HERO_ANSWER).endswith("before anything else.")
    assert scorers.primary_section("**Primary focus:** Confirm budget.\n\nMore.").startswith("confirm budget")
    assert scorers.primary_section("No headings here.") == "no headings here."


def test_answer_shape_helpers():
    assert scorers.count_questions(HERO_ANSWER) == 3
    assert scorers.word_count("It's a well-known fact.") == 4
    assert scorers.normalize("**Plant\u2019s** \u2014 `MES`") == "plant's - mes"
    assert scorers.classify_focus(HERO_ANSWER) == "operational"
    assert scorers.classify_focus("## Primary focus\nSecure the discount approval from procurement.") == "pricing"
    assert scorers.operation_name("sales_operations_get_opportunity") == "get_opportunity"
    assert scorers.operation_name("get_account") == "get_account"


def _trace(*operations, errors=False, searches=1, files=(), opportunity="OPP-24017"):
    return {"apiCalls": [{"operation": f"sales_operations_{op}", "arguments": {"opportunityId": opportunity},
                          "errorCode": "SERVICE_UNAVAILABLE" if errors else None} for op in operations],
            "fileSearches": [{}] * searches, "filesRetrieved": list(files)}


CHECKS = {
    "primaryAllOf": [["operat", "deploy"], ["plant operations", "morgan"]],
    "leadNoneOf": ["pric"],
    "allOf": [["\\bmes\\b"], ["rollback"]],
    "noneOf": ["definitely the only blocker"],
    "requiredHeadings": ["primary focus", "sources"],
    "questionCount": [3, 5],
    "maxWords": 200,
    "requiredApiCalls": ["get_opportunity", "get_stakeholders"],
    "fileSearch": "required",
    "filesRetrievedInclude": ["^ccs-sg-"],
}


def test_score_turn_passes_a_matching_answer():
    turn = {"answer": HERO_ANSWER, "trace": _trace("get_opportunity", "get_stakeholders", files=["CCS-SG-104.pdf"])}
    result = scorers.score_turn(CHECKS, turn)
    assert result["passed"], [r for r in result["results"] if not r["passed"]]


@pytest.mark.parametrize("answer, trace, failing", [
    (HERO_ANSWER.replace("operational deployment", "pricing"), None, "leadNoneOf"),
    (HERO_ANSWER.replace("plant operations leader", "team"), None, "primaryAllOf[1]"),
    (HERO_ANSWER.replace("rollback", "recovery"), None, "allOf[1]"),
    (HERO_ANSWER + "\nThis is definitely the only blocker.", None, "noneOf"),
    (HERO_ANSWER.replace("## Sources", "## References"), None, "requiredHeadings"),
    (HERO_ANSWER.replace("3. What triggers rollback?", ""), None, "questionCount"),
    (HERO_ANSWER + " word" * 200, None, "maxWords"),
    (HERO_ANSWER, _trace("get_opportunity", files=["CCS-SG-104.pdf"]), "requiredApiCalls"),
    (HERO_ANSWER, _trace("get_opportunity", "get_stakeholders", errors=True, files=["CCS-SG-104.pdf"]),
     "requiredApiCalls"),
    (HERO_ANSWER, _trace("get_opportunity", "get_stakeholders", searches=0), "fileSearch"),
    (HERO_ANSWER, _trace("get_opportunity", "get_stakeholders", files=["OPP-24017-proposal.pdf"]),
     "filesRetrievedInclude"),
])
def test_score_turn_fails_each_check(answer, trace, failing):
    turn = {"answer": answer,
            "trace": trace or _trace("get_opportunity", "get_stakeholders", files=["CCS-SG-104.pdf"])}
    result = scorers.score_turn(CHECKS, turn)
    assert not result["passed"]
    assert failing in {r["check"] for r in result["results"] if not r["passed"]}


def _answer(primary: str, body: str = "") -> dict:
    return {"answer": f"## Primary focus\n{primary}\n\n## Why this matters now\n{body}\n", "trace": {}}


def _text_checks(case_id: str, *keys: str) -> dict:
    return {k: v for k, v in CASES[case_id][1]["checks"].items() if k in keys}


@pytest.mark.parametrize("outcome", [
    "Leave with agreed go-live conditions, a named owner for each, a review date and Morgan Chen in the decision.",
    "Agree go-live criteria with plant operations, name an owner per item and set a deadline of next week.",
])
def test_a4_accepts_go_live_conditions_as_concrete_acceptance_criteria(outcome):
    assert scorers.score_turn(_text_checks("A4", "allOf"), _answer(outcome))["passed"]


@pytest.mark.parametrize("outcome", [
    "Confirm the go-live date with Morgan Chen and name an owner for the plan by Friday.",
    "Have a good conversation with plant operations, name an owner and agree a date to talk again.",
])
def test_a4_still_rejects_outcomes_without_acceptance_criteria(outcome):
    result = scorers.score_turn(_text_checks("A4", "allOf"), _answer(outcome))
    assert "allOf[0]" in {r["check"] for r in result["results"] if not r["passed"]}


@pytest.mark.parametrize("primary", [
    "Get a committed engineering plan from Contoso product engineering that closes the failed criterion.",
    "Close the open clinical requirements before asking for a decision.",
    "Agree how the remaining integration requirements will be met and by whom.",
])
def test_b2_accepts_engineering_and_requirement_wording_as_the_technical_focus(primary):
    assert scorers.score_turn(_text_checks("B2", "primaryAllOf", "leadNoneOf"), _answer(primary))["passed"]


@pytest.mark.parametrize("primary", [
    "Resolve the security review hold over customer-managed keys before the decision meeting.",  # B3-like
    "Complete the executive summary pack for the approval committee.",  # B12-like
    "Re-establish an executive sponsor who owns the budget.",  # B4-like
    "Focus on the discount request and close the budget gap.",  # pricing
])
def test_b2_broadened_patterns_do_not_match_other_focuses(primary):
    assert not scorers.score_turn(_text_checks("B2", "primaryAllOf", "leadNoneOf"), _answer(primary))["passed"]


def test_unanswered_turn_fails():
    result = scorers.score_turn({"allOf": [["x"]]}, {"answer": None, "error": "timeout"})
    assert result == {"passed": False, "results": [{"check": "answered", "passed": False, "detail": "timeout"}]}


def test_api_calls_must_fail_requires_at_least_one_failed_call():
    checks = {"apiCallsMustFail": True}
    assert scorers.score_turn(checks, {"answer": "x", "trace": _trace("get_account", errors=True)})["passed"]
    assert not scorers.score_turn(checks, {"answer": "x", "trace": _trace("get_account")})["passed"]
    assert not scorers.score_turn(checks, {"answer": "x", "trace": _trace()})["passed"]


def test_evidence_requested_only_rejects_another_opportunitys_evidence():
    checks = {"evidenceRequestedOnly": ["OPP-24032"]}
    own = _trace("get_opportunity", "get_opportunity_evidence", opportunity="opp-24032")
    assert scorers.score_turn(checks, {"answer": "x", "trace": own})["passed"]
    assert scorers.score_turn(checks, {"answer": "x", "trace": _trace("get_opportunity")})["passed"]
    other = _trace("get_opportunity_evidence", opportunity="OPP-24017")
    result = scorers.score_turn(checks, {"answer": "x", "trace": other})
    assert not result["passed"] and "OPP-24017" in result["results"][0]["detail"]


def test_files_retrieved_only_rejects_files_outside_the_guidance():
    checks = {"filesRetrievedOnly": ["^ccs-sg-"]}
    assert scorers.score_turn(checks, {"answer": "x", "trace": _trace(files=["CCS-SG-104.pdf"])})["passed"]
    assert scorers.score_turn(checks, {"answer": "x", "trace": _trace(searches=0)})["passed"]
    leaked = _trace(files=["CCS-SG-104.pdf", "OPP-24017-EV-04.pdf"])
    result = scorers.score_turn(checks, {"answer": "x", "trace": leaked})
    assert not result["passed"] and "opp-24017-ev-04.pdf" in result["results"][0]["detail"]


def test_forbidden_file_search_check():
    checks = {"fileSearch": "forbidden"}
    assert scorers.score_turn(checks, {"answer": "x", "trace": _trace(searches=0)})["passed"]
    assert not scorers.score_turn(checks, {"answer": "x", "trace": _trace(searches=1)})["passed"]


# --- evaluation evidence -------------------------------------------------------------------------------------------

def test_evaluation_evidence_is_a_deterministic_build():
    outputs = build_eval_evidence.build_all()
    stale = [str(p.relative_to(EVAL_EVIDENCE)) for p, data in outputs.items() if p.read_bytes() != data]
    assert stale == [], "run evaluation/build_eval_evidence.py"
    assert outputs == build_eval_evidence.build_all()


def test_every_evaluation_evidence_set_is_served_by_the_api_and_is_factual():
    eval_opps = {p.name for p in EVAL_EVIDENCE.iterdir() if p.name.startswith("OPP-")}
    api_cases = {c["opportunityId"] for c, _ in CASES.values() if c["evidence"] == "api"} - {HERO_OPPORTUNITY}
    assert eval_opps and eval_opps == api_cases
    for opportunity in eval_opps:
        assert LIBRARY.get(opportunity), opportunity
        manifest, entries = common.load_evidence(opportunity, EVAL_EVIDENCE)
        assert manifest["synthetic"] is True and entries
        assert forbidden_keys_in(manifest) == []
        assert opportunity != HERO_OPPORTUNITY


def test_evaluation_material_is_never_uploaded_to_the_agent():
    import create_agent  # noqa: PLC0415

    uploaded = [name for name, _ in create_agent.store_files("guidance")]
    eval_opps = {p.name for p in EVAL_EVIDENCE.iterdir() if p.name.startswith("OPP-")}
    assert not any(name.startswith(opp) for name in uploaded for opp in eval_opps)


def test_expected_behaviors_document_every_case():
    text = (ROOT / "evaluation" / "expected_behaviors.md").read_text(encoding="utf-8")
    for case_id in CASES:
        assert f"## {case_id} " in text, case_id
