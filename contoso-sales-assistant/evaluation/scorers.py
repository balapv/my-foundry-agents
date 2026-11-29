"""Deterministic scorers for the Contoso Sales Assistant evaluation suite.

Every check is a regular expression applied to normalized text (lower case, straight quotes, plain
hyphens, single spaces). Checks are grouped:

- primaryAllOf: every group must have at least one pattern that matches the "Primary focus" section.
- leadNoneOf:   no pattern may match the lead sentence of the primary focus (the actual recommendation).
- allOf:        every group must match somewhere in the full answer.
- noneOf:       no pattern may match anywhere in the full answer.
- requiredHeadings, questionCount, maxWords: answer shape.
- requiredApiCalls, apiCallsMustFail, fileSearch, filesRetrievedInclude: tool trace.
- evidenceRequestedOnly: every get_opportunity_evidence call must name one of these opportunity IDs.
- filesRetrievedOnly:    every file File Search returned must match one of these patterns.
  (Evidence isolation: a conversation may only read the evidence of the opportunity it is about.)

These functions need no Azure access, so they are unit-tested offline.
"""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

CASES_FILE = Path(__file__).resolve().parent / "test_cases.json"
CHECK_KEYS = {"primaryAllOf", "leadNoneOf", "allOf", "noneOf", "requiredHeadings", "questionCount", "maxWords",
              "requiredApiCalls", "apiCallsMustFail", "fileSearch", "filesRetrievedInclude",
              "evidenceRequestedOnly", "filesRetrievedOnly"}
API_OPERATIONS = {"get_account", "get_opportunity", "get_stakeholders", "get_sales_activities",
                  "get_product_configuration", "get_opportunity_evidence"}
EVIDENCE_OPERATION = "get_opportunity_evidence"
FOCUS_CATEGORIES = {
    # Report-only classifier for the generalization summary; first matching category wins.
    "pricing": r"pric|discount|budget ceiling|deal desk|commercial",
    "technical": r"latency|technical|performance|fhir|write-?back",
    "security": r"security|encrypt|key management|\bcmk\b|pen-?test",
    "stage": r"stale|requalif|re-qualif|defer|fiscal year|recorded stage",
    "clarification": r"clarif|reconcile|conflict|contradict",
    "operational": r"operat|plant|deploy|production|rollout|continuity|\bmes\b",
    "sponsorship": r"sponsor|budget owner|economic buyer|finance|cfo|business case|payback",
    "qualification": r"qualif|use case|success criteria",
    "progression": r"signature|sign|order form|executive summary|committee|approval|close",
}

_TRANSLATE = str.maketrans({"\u2018": "'", "\u2019": "'", "\u201c": '"', "\u201d": '"', "\u2013": "-",
                            "\u2014": "-", "\u2011": "-", "\u00a0": " ", "\u2026": "..."})


def normalize(text: str | None) -> str:
    text = (text or "").translate(_TRANSLATE).lower()
    text = re.sub(r"\*\*|__|`", "", text)
    return re.sub(r"[ \t]+", " ", text)


def flat(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def primary_section(answer: str | None) -> str:
    """Text under the 'Primary focus' heading (any level or bold label), else the opening of the answer."""
    text = normalize(answer)
    match = re.search(r"^\s*(?:#{1,6}\s*)?primary focus:?\s*$|^\s*(?:#{1,6}\s*)?primary focus:", text, re.M)
    if not match:
        return flat(text[:800])
    rest = text[match.end():]
    end = re.search(r"^\s*#{1,6}\s+\S", rest, re.M)
    return flat(rest[:end.start()] if end else rest[:1200])


def lead_sentence(answer: str | None) -> str:
    section = primary_section(answer)
    match = re.search(r"(?<=[.!?])\s", section)
    return section[:match.start()] if match and match.start() < 500 else section[:500]


def _first_match(patterns: list[str], text: str) -> str | None:
    return next((p for p in patterns if re.search(p, text)), None)


def count_questions(answer: str | None) -> int:
    """Questions posed to the customer: lines (or list items) that contain a question mark."""
    return sum(1 for line in normalize(answer).splitlines() if "?" in line and len(line.strip()) > 10)


def word_count(answer: str | None) -> int:
    return len(re.findall(r"\b\w[\w'-]*\b", answer or ""))


def classify_focus(answer: str | None) -> str | None:
    """Category whose keyword appears earliest in the lead sentence (report-only)."""
    lead = lead_sentence(answer)
    hits = [(m.start(), name) for name, pattern in FOCUS_CATEGORIES.items() if (m := re.search(pattern, lead))]
    return min(hits)[1] if hits else None


def operation_name(called: str | None) -> str | None:
    """Foundry prefixes OpenAPI operations with the tool name (sales_operations_get_opportunity)."""
    return next((op for op in API_OPERATIONS if called == op or (called or "").endswith("_" + op)), called)


def score_turn(checks: dict[str, Any], turn: dict[str, Any]) -> dict[str, Any]:
    """Score one answered turn. Returns {'passed': bool, 'results': [{check, passed, detail}]}."""
    results: list[dict[str, Any]] = []

    def add(check: str, passed: bool, detail: str = "") -> None:
        results.append({"check": check, "passed": bool(passed), "detail": detail})

    answer = turn.get("answer")
    if not answer:
        add("answered", False, turn.get("error") or "no answer")
        return {"passed": False, "results": results}
    text = flat(normalize(answer))
    primary = primary_section(answer)
    lead = lead_sentence(answer)
    tool_trace = turn.get("trace") or {}

    for i, group in enumerate(checks.get("primaryAllOf", [])):
        hit = _first_match(group, primary)
        add(f"primaryAllOf[{i}]", hit is not None, hit or f"none of {group} in primary focus")
    for pattern in checks.get("leadNoneOf", []):
        hit = re.search(pattern, lead)
        add("leadNoneOf", hit is None, f"'{hit.group(0)}' matched {pattern!r}" if hit else pattern)
    for i, group in enumerate(checks.get("allOf", [])):
        hit = _first_match(group, text)
        add(f"allOf[{i}]", hit is not None, hit or f"none of {group}")
    for pattern in checks.get("noneOf", []):
        hit = re.search(pattern, text)
        add("noneOf", hit is None, f"'{hit.group(0)}' matched {pattern!r}" if hit else pattern)
    for heading in checks.get("requiredHeadings", []):
        present = re.search(rf"^\s*(#{{1,6}}\s*)?{re.escape(heading)}", normalize(answer), re.M) is not None
        add("requiredHeadings", present, heading)
    if "questionCount" in checks:
        low, high = checks["questionCount"]
        n = count_questions(answer)
        add("questionCount", low <= n <= high, f"{n} questions (expected {low}-{high})")
    if "maxWords" in checks:
        n = word_count(answer)
        add("maxWords", n <= checks["maxWords"], f"{n} words (max {checks['maxWords']})")

    calls = tool_trace.get("apiCalls", [])
    called_ok = {operation_name(c["operation"]) for c in calls if not c.get("errorCode")}
    for operation in checks.get("requiredApiCalls", []):
        add("requiredApiCalls", operation in called_ok, operation)
    if checks.get("apiCallsMustFail"):
        ok = bool(calls) and all(c.get("errorCode") for c in calls)
        add("apiCallsMustFail", ok, f"{len(calls)} calls, {sum(1 for c in calls if c.get('errorCode'))} failed")
    searches = tool_trace.get("fileSearches", [])
    if checks.get("fileSearch") == "required":
        add("fileSearch", bool(searches), f"{len(searches)} searches")
    elif checks.get("fileSearch") == "forbidden":
        add("fileSearch", not searches, f"{len(searches)} searches")
    retrieved = [f.lower() for f in tool_trace.get("filesRetrieved", [])]
    for pattern in checks.get("filesRetrievedInclude", []):
        add("filesRetrievedInclude", any(re.search(pattern, f) for f in retrieved), pattern)
    if "filesRetrievedOnly" in checks:
        stray = [f for f in retrieved if not any(re.search(p, f) for p in checks["filesRetrievedOnly"])]
        add("filesRetrievedOnly", not stray, f"unexpected files {stray}" if stray else f"{len(retrieved)} files")
    if "evidenceRequestedOnly" in checks:
        allowed = {o.upper() for o in checks["evidenceRequestedOnly"]}
        requested = [str((c.get("arguments") or {}).get("opportunityId", "")).strip().upper()
                     for c in calls if operation_name(c["operation"]) == EVIDENCE_OPERATION]
        stray = sorted({o for o in requested if o not in allowed})
        add("evidenceRequestedOnly", not stray,
            f"evidence requested for {stray}" if stray else f"evidence requested for {sorted(set(requested))}")

    return {"passed": all(r["passed"] for r in results), "results": results}


def load_cases(path: Path = CASES_FILE) -> dict[str, Any]:
    return json.loads(path.read_text(encoding="utf-8"))


def validate_cases(suite: dict[str, Any]) -> list[str]:
    """Structural problems in the case file (empty list when valid)."""
    problems: list[str] = []
    seen: set[str] = set()
    for conversation in suite.get("conversations", []):
        cid = conversation.get("id")
        if conversation.get("evidence") not in suite.get("evidenceModes", {}):
            problems.append(f"{cid}: unknown evidence mode {conversation.get('evidence')!r}")
        if conversation.get("fault") is not None and conversation["fault"] not in suite.get("faultModes", {}):
            problems.append(f"{cid}: unknown fault mode {conversation['fault']!r}")
        if conversation.get("fault") and conversation.get("variant"):
            problems.append(f"{cid}: a fault conversation cannot also use a variant agent")
        if not re.fullmatch(r"OPP-\d{5}", conversation.get("opportunityId", "")):
            problems.append(f"{cid}: bad opportunityId")
        if not conversation.get("turns"):
            problems.append(f"{cid}: no turns")
        for turn in conversation.get("turns", []):
            case = turn.get("caseId")
            if case in seen:
                problems.append(f"duplicate case {case}")
            seen.add(case)
            if not turn.get("prompt"):
                problems.append(f"{case}: no prompt")
            checks = turn.get("checks") or {}
            if not checks:
                problems.append(f"{case}: no checks")
            unknown = set(checks) - CHECK_KEYS
            if unknown:
                problems.append(f"{case}: unknown checks {sorted(unknown)}")
            bad_ops = set(checks.get("requiredApiCalls", [])) - API_OPERATIONS
            if bad_ops:
                problems.append(f"{case}: unknown operations {sorted(bad_ops)}")
            patterns = [p for key in ("primaryAllOf", "allOf") for g in checks.get(key, []) for p in g]
            patterns += checks.get("leadNoneOf", []) + checks.get("noneOf", []) + checks.get("filesRetrievedInclude", [])
            patterns += checks.get("filesRetrievedOnly", [])
            for opp in checks.get("evidenceRequestedOnly", []):
                if not re.fullmatch(r"OPP-\d{5}", opp):
                    problems.append(f"{case}: bad evidenceRequestedOnly entry {opp!r}")
            for pattern in patterns:
                try:
                    re.compile(pattern)
                except re.error as exc:
                    problems.append(f"{case}: invalid pattern {pattern!r}: {exc}")
                if pattern != pattern.lower():
                    problems.append(f"{case}: pattern must be lower case: {pattern!r}")
    return problems


def iter_cases(suite: dict[str, Any]):
    for conversation in suite["conversations"]:
        for index, turn in enumerate(conversation["turns"]):
            yield conversation, index, turn
