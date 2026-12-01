"""The Research Skill must be generic and reusable (spec section 22)."""

from __future__ import annotations

import re

from conftest import ROOT, SKILL_PATH

TEXT = SKILL_PATH.read_text(encoding="utf-8")
DOMAIN_TERMS = ["data center", "data-center", "datacenter", "cooling", "energy", "pue", "hyperscale", "colocation",
                "chiller", "hvac", "facility", "facilities", "contoso", "water", "market estimates are very different",
                "meridian", "halvorsen"]


def frontmatter() -> dict:
    m = re.match(r"---\n(.*?)\n---\n", TEXT.replace("\r\n", "\n"), re.S)
    assert m, "SKILL.md needs YAML frontmatter"
    return dict(line.split(":", 1) for line in m.group(1).splitlines() if ":" in line)


def test_skill_has_no_scenario_specific_terms():
    lower = TEXT.lower()
    assert [t for t in DOMAIN_TERMS if t in lower] == []


def test_skill_name_matches_configuration():
    name = frontmatter()["name"].strip()
    env_example = (ROOT / ".env.example").read_text(encoding="utf-8")
    assert f"RESEARCH_SKILL_NAME={name}" in env_example
    assert re.fullmatch(r"[a-z0-9-]+", name)


def test_skill_covers_required_method():
    lower = TEXT.lower()
    for concept in ("plan", "primary", "date", "conflict", "scope", "average", "internal", "confidence",
                    "change the recommendation", "pilot"):
        assert concept in lower, concept


def test_skill_does_not_prescribe_an_outcome():
    assert not re.search(r"(?i)\b(always|should) (recommend|choose) (proceed|pilot|pause|stop)\b", TEXT)
