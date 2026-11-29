"""Hero scenario integrity: Northstar Manufacturing, Avery Patel and OPP-24017.

These tests check seeded facts only. They never add or require a conclusion field: the future
Sales Assistant agent must reach its own conclusion from the raw records and evidence.
"""

from __future__ import annotations

import re
from datetime import date, timedelta

from conftest import (HERO_ACCOUNT, HERO_OPPORTUNITY, HERO_SELLER, HERO_SOURCE_DIR, MORGAN, REFERENCE_DATE,
                      string_values)

# Explicit commercial objection signals that the Phase 1 hero evidence must NOT contain.
PRICING_OBJECTION = re.compile(
    r"(?i)\b(discount\w*|budget (ceiling|cap|limit)|over budget|exceeds? (the |our )?budget|concession\w*|"
    r"too expensive|price objection|pricing objection|reject\w* the price|price (is|was) too|undercut\w*|"
    r"cheaper|lower price|reduce the price|price reduction|procurement hold|on hold|competitor\w*|"
    r"commercial approval (was )?(rejected|denied)|not approved)\b")
# Language that would state the conclusion the agent must reach itself.
CONCLUSION_LANGUAGE = re.compile(
    r"(?i)(blocker|blocking|real risk|biggest risk|main risk|key risk|deal risk|at risk|red flag|"
    r"pricing is not|price is not|not the (issue|problem)|next best action|should focus|recommended action|"
    r"missing decision|decision[- ]maker|key influencer|hidden stakeholder|deal[- ]breaker)")


def hero_text(data, hero_activities) -> list[tuple[str, str]]:
    """Every factual text that describes the hero opportunity: records and evidence sources."""
    texts = [(f"activity {a['activityId']}", s) for a in hero_activities for s in string_values(a)]
    opp = data["opportunities"][HERO_OPPORTUNITY]
    texts += [("opportunity", s) for s in string_values(opp)]
    texts += [("configuration", s) for s in string_values(data["configurations"][opp["configurationId"]])]
    texts += [("stakeholder map", s) for s in string_values(data["stakeholderMaps"][HERO_OPPORTUNITY])]
    texts += [("account", s) for s in string_values(data["accounts"][HERO_ACCOUNT])]
    texts += [(f"evidence {p.name}", p.read_text(encoding="utf-8")) for p in sorted(HERO_SOURCE_DIR.glob("*.md"))]
    return texts


def mentions_morgan(activity) -> bool:
    return MORGAN in activity["customerParticipantIds"]


def test_hero_account(data):
    account = data["accounts"][HERO_ACCOUNT]
    assert account["name"] == "Northstar Manufacturing"
    assert account["industry"] == "Advanced Manufacturing"
    assert account["segment"] == "Enterprise"
    assert account["accountOwnerSellerId"] == HERO_SELLER
    assert account["relationshipType"] == "Customer"
    assert [a for a in data["accounts"].values() if "northstar" in a["name"].lower()] == [account]


def test_hero_seller(data):
    seller = data["sellers"][HERO_SELLER]
    assert seller["fullName"] == "Avery Patel"
    assert seller["title"] == "Enterprise Account Executive"


def test_hero_opportunity(data):
    opp = data["opportunities"][HERO_OPPORTUNITY]
    assert opp["name"] == "AI Factory Modernization"
    assert opp["accountId"] == HERO_ACCOUNT and opp["ownerSellerId"] == HERO_SELLER
    assert opp["amount"] == 2_400_000 and opp["currency"] == "USD"
    assert opp["stage"] == "Proposal"
    assert date.fromisoformat(opp["closeDate"]) == REFERENCE_DATE + timedelta(days=45)
    assert opp["forecastCategory"] in {"Best Case", "Commit"}
    assert opp["technicalEvaluationStatus"] == "Completed"
    assert opp["securityReviewStatus"] == "In Review"
    assert opp["proposalStatus"] == "Under Customer Review"
    assert opp["nextStep"] and opp["nextStepDate"]
    assert [h["stage"] for h in opp["stageHistory"]] == ["Prospecting", "Qualification", "Discovery",
                                                         "Solution Design", "Proposal"]
    config = data["configurations"][opp["configurationId"]]
    assert config["totalAmount"] == opp["amount"]


def test_stakeholder_map_has_the_required_roles_and_morgan_is_not_a_decision_maker(data):
    smap = {s["contactId"]: s for s in data["stakeholderMaps"][HERO_OPPORTUNITY]["stakeholders"]}
    titles = {cid: data["contacts"][cid]["title"] for cid in smap}
    roles = {s["buyingRole"] for s in smap.values()}
    assert {"Executive Sponsor", "Technical Evaluator", "Procurement", "Security Reviewer"} <= roles
    assert any("Chief Information Officer" in t for t in titles.values())
    assert any("Chief Technology Officer" in t for t in titles.values())
    morgan = data["contacts"][MORGAN]
    assert morgan["fullName"] == "Morgan Chen" and morgan["title"] == "Vice President, Plant Operations"
    assert morgan["accountId"] == HERO_ACCOUNT
    entry = smap.get(MORGAN)
    # Morgan is either absent from the map or present without decision-maker status.
    if entry:
        assert entry["isDecisionMaker"] is False
        assert entry["buyingRole"] not in {"Executive Sponsor", "Economic Buyer", "Decision Maker"}
        assert not CONCLUSION_LANGUAGE.search(entry["notes"] or "")
    assert all(not s["isDecisionMaker"] for cid, s in smap.items() if cid == MORGAN)


def test_morgan_appears_naturally_in_customer_meetings(hero_activities):
    meetings = [a for a in hero_activities if mentions_morgan(a) and a["status"] == "Completed"
                and a["activityType"] in {"Meeting", "Proposal Review", "Workshop"}]
    assert len(meetings) >= 2


def test_technical_validation_is_positive_with_ordinary_follow_ups(data, hero_activities):
    text = " ".join(s for a in hero_activities for s in string_values(a)).lower()
    assert "technical evaluation is complete" in text
    assert "met all success criteria" in text
    assert "meets the program's technical requirements" in text
    technical_followups = [c for a in hero_activities if a["activityId"] == "ACT-50264" for c in a["commitments"]]
    assert len(technical_followups) >= 2, "a realistic evaluation leaves ordinary follow-ups"
    assert data["opportunities"][HERO_OPPORTUNITY]["technicalEvaluationStatus"] == "Completed"


def test_operations_concerns_are_specific_and_repeated(hero_activities):
    def concern_topics(activity) -> set[str]:
        text = " ".join(string_values(activity)).lower()
        topics = set()
        if "mes" in re.findall(r"[a-z]+", text):
            topics.add("mes ownership")
        if "downtime" in text or "interrupt" in text:
            topics.add("production interruption")
        if "roll back" in text or "rollback" in text or "return to the current inspection process" in text:
            topics.add("rollback")
        if "plant-by-plant" in text or "phased" in text:
            topics.add("phased deployment")
        if "acceptance criteria" in text:
            topics.add("acceptance criteria")
        return topics

    raised = [(a["activityId"], concern_topics(a)) for a in hero_activities
              if a["status"] == "Completed" and mentions_morgan(a) and len(concern_topics(a)) >= 3]
    assert len(raised) >= 2, raised
    covered = set().union(*(topics for _, topics in raised))
    assert covered == {"mes ownership", "production interruption", "rollback", "phased deployment",
                       "acceptance criteria"}


def test_operational_commitment_remains_open_and_past_due(hero_activities):
    open_deployment = [(a["activityDate"], c) for a in hero_activities for c in a["commitments"]
                       if c["owner"] == "Contoso" and c["status"] == "Open"
                       and "deployment approach" in c["description"].lower()]
    assert open_deployment, "the deployment approach commitment should still be open"
    assert any(date.fromisoformat(c["dueDate"]) < REFERENCE_DATE for _, c in open_deployment)
    follow_up = [a for a in hero_activities if mentions_morgan(a) and "status of the deployment approach"
                 in a["summary"]]
    assert follow_up, "Plant Operations has followed up on the outstanding deployment approach"


def test_pricing_is_present_but_without_explicit_objection_signals(data, hero_activities):
    text = " ".join(s for a in hero_activities for s in string_values(a)).lower()
    assert "pricing breakdown" in text and "payment" in text
    proposal = (HERO_SOURCE_DIR / "proposal.md").read_text(encoding="utf-8")
    assert "2,400,000" in proposal
    hits = [(where, m.group(0)) for where, s in hero_text(data, hero_activities)
            for m in PRICING_OBJECTION.finditer(s)]
    assert hits == []


def test_no_source_states_the_conclusion(data, hero_activities):
    hits = [(where, m.group(0)) for where, s in hero_text(data, hero_activities)
            for m in CONCLUSION_LANGUAGE.finditer(s)]
    assert hits == []


def test_next_scheduled_meeting_is_a_fact_not_a_recommendation(hero_activities):
    scheduled = [a for a in hero_activities if a["status"] == "Scheduled"]
    assert len(scheduled) == 1
    assert date.fromisoformat(scheduled[0]["activityDate"]) > REFERENCE_DATE
    assert not mentions_morgan(scheduled[0])


def test_hero_evidence_is_distributed_across_sources():
    sources = {p.stem: p.read_text(encoding="utf-8").lower() for p in HERO_SOURCE_DIR.glob("*.md")}
    assert set(sources) == {"meeting-01-discovery", "meeting-02-technical-review", "meeting-03-operations-review",
                            "meeting-04-proposal-review", "customer-requirements", "proposal"}
    with_rollback = [name for name, text in sources.items() if "rollback" in text or "roll back" in text]
    with_mes = [name for name, text in sources.items() if re.search(r"\bmes\b", text)]
    assert len(with_rollback) >= 2 and len(with_mes) >= 3
    requirements = sources["customer-requirements"]
    for topic in ("mes", "downtime", "phased", "rollback", "operational validation", "signs off", "security"):
        assert topic in requirements, topic
    proposal = sources["proposal"]
    for strength in ("business outcomes", "ai capabilities", "architecture", "pricing", "implementation"):
        assert strength in proposal, strength
    assert "rollback" not in proposal and "roll back" not in proposal
