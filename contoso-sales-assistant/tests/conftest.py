"""Shared fixtures and helpers for the Contoso Sales Assistant tests."""

from __future__ import annotations

import json
import re
import sys
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
# Phase 2 modules (agent/ first: publishing/ holds the Phase 1 spike's own common.py).
for _folder in ("knowledge", "evaluation", "agent"):
    if str(ROOT / _folder) not in sys.path:
        sys.path.insert(0, str(ROOT / _folder))
DATA_DIR = ROOT / "data"
EVIDENCE_DIR = ROOT / "evidence"
HERO_OPPORTUNITY = "OPP-24017"
HERO_ACCOUNT = "ACC-10012"
HERO_SELLER = "SELLER-1007"
MORGAN = "CON-30046"
HERO_EVIDENCE_DIR = EVIDENCE_DIR / HERO_OPPORTUNITY
HERO_SOURCE_DIR = EVIDENCE_DIR / "source" / HERO_OPPORTUNITY
REFERENCE_DATE = date(2026, 11, 16)
RECORDS_AS_OF = "2026-11-16T17:00:00Z"

# Keys that would encode a conclusion the future Sales Assistant agent must reach itself.
FORBIDDEN_KEYS = {
    "blocker", "currentRisk", "realRisk", "dealRisk", "nextBestAction", "operationsRisk", "pricingNotBlocker",
    "recommendedMeetingFocus", "missingDecisionMaker", "riskSignal", "important", "heroEvidence",
    "buyingSignalScore", "recommendedAction", "riskCategory", "priorityStakeholder", "meetingFocus",
    "pricingBlocker", "operationsBlocker",
}
# Any key containing one of these fragments (case- and separator-insensitive) is also rejected.
FORBIDDEN_KEY_FRAGMENTS = (
    "risk", "blocker", "recommend", "nextbest", "bestaction", "priorit", "score", "meetingfocus", "influence", "signal",
    "important", "hero", "missing", "verdict", "insight", "health", "sentiment", "concern", "warning", "flag",
    "qualif", "rank", "propensity", "likelihood", "objection", "gap",
)


def normalize_key(key: str) -> str:
    return re.sub(r"[^a-z0-9]", "", key.lower())


def forbidden_keys_in(obj, path: str = "$") -> list[str]:
    """Return the paths of every dictionary key that names an assessment or conclusion."""
    found = []
    if isinstance(obj, dict):
        for key, value in obj.items():
            normalized = normalize_key(key)
            if key in FORBIDDEN_KEYS or any(fragment in normalized for fragment in FORBIDDEN_KEY_FRAGMENTS):
                found.append(f"{path}.{key}")
            found.extend(forbidden_keys_in(value, f"{path}.{key}"))
    elif isinstance(obj, list):
        for index, item in enumerate(obj):
            found.extend(forbidden_keys_in(item, f"{path}[{index}]"))
    return found


def string_values(obj) -> list[str]:
    """Every string value (not key) in a JSON structure."""
    if isinstance(obj, dict):
        return [s for value in obj.values() for s in string_values(value)]
    if isinstance(obj, list):
        return [s for item in obj for s in string_values(item)]
    return [obj] if isinstance(obj, str) else []


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


DATA_FILES = {
    "sellers": ("sellers.json", "sellers", "sellerId"),
    "products": ("products.json", "products", "productId"),
    "accounts": ("accounts.json", "accounts", "accountId"),
    "contacts": ("contacts.json", "contacts", "contactId"),
    "opportunities": ("opportunities.json", "opportunities", "opportunityId"),
    "configurations": ("configurations.json", "configurations", "configurationId"),
    "stakeholderMaps": ("stakeholders.json", "stakeholderMaps", "opportunityId"),
    "activities": ("activities.json", "activities", "activityId"),
}


@pytest.fixture(scope="session")
def raw_files() -> dict[str, dict]:
    return {path.name: load_json(path) for path in sorted(DATA_DIR.glob("*.json"))}


@pytest.fixture(scope="session")
def records(raw_files) -> dict[str, list[dict]]:
    """All records as lists, in file order."""
    return {name: raw_files[file][key] for name, (file, key, _) in DATA_FILES.items()}


@pytest.fixture(scope="session")
def data(records) -> dict[str, dict]:
    """All records indexed by ID."""
    return {name: {r[DATA_FILES[name][2]]: r for r in records[name]} for name in DATA_FILES}


@pytest.fixture(scope="session")
def hero_activities(records) -> list[dict]:
    return sorted((a for a in records["activities"] if a["opportunityId"] == HERO_OPPORTUNITY),
                  key=lambda a: (a["activityDate"], a["activityId"]))


@pytest.fixture(scope="session")
def manifest() -> dict:
    return load_json(HERO_EVIDENCE_DIR / "evidence-manifest.json")
