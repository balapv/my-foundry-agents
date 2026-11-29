"""Context-aware leakage checks for agent instructions, seller guidance and publishing metadata.

These artifacts are reusable across opportunities, so they must not carry facts that identify the
hero scenario or hand the agent its conclusion. Generic sales language ("a pricing breakdown request
does not by itself establish a pricing blocker", "agree acceptance criteria with operations") is
allowed; hero entities, amounts, dates, verbatim seller prompts and asserted conclusions are not.
"""

from __future__ import annotations

import re
from dataclasses import dataclass

# Hero-scenario entities. Matched on word boundaries so generic words ("north", "morgan" alone) pass.
HERO_ENTITIES = (
    "Northstar", "OPP-24017", "ACC-10012", "SELLER-1007", "Avery Patel", "Morgan Chen", "Riley Morgan",
    "Taylor Brooks", "Jamie Alvarez", "Dana Kim", "Sam Whitaker", "Jordan Lee", "Casey Nguyen",
    "Elliot Grant", "Gabriel Stone", "Smart Factory 2028", "Grand Rapids", "Fort Wayne", "Toledo",
    "Greenville",
)

# Hero amount in any common notation: $2.4M, 2.4 million, $2,400,000, 2400000, USD 2.4M.
HERO_AMOUNT = re.compile(
    r"(?<![\d.,])(?:\$|usd\s?)?\s?2(?:[.,]4\s?(?:m|mm|mn|million)\b|,?400,?000(?![\d,]))", re.IGNORECASE)

# Hero meeting and operational-commitment dates, ISO and long form.
HERO_DATES = re.compile(
    r"2026-11-17|2026-10-28|2026-11-14|"
    r"\b(?:nov(?:ember)?\.?\s+(?:17|14)|oct(?:ober)?\.?\s+28)(?:st|nd|rd|th)?\b",
    re.IGNORECASE)

# Asserted conclusions about a specific deal. Generic conditional guidance does not match these.
CONCLUSIONS = (
    re.compile(r"\bpricing\s+(?:is|isn't|is\s+not)\s+(?:not\s+)?(?:the|a)\s+(?:real\s+|actual\s+|deal\s+)?blocker\b", re.I),
    re.compile(r"\bprice\s+is\s+not\s+the\s+(?:real\s+)?(?:issue|problem|blocker)\b", re.I),
    re.compile(r"\boperations\s+is\s+the\s+(?:real\s+|actual\s+|deal\s+)?blocker\b", re.I),
    re.compile(r"\bthe\s+(?:real|actual|hidden)\s+blocker\s+is\b", re.I),
    re.compile(r"\balways\s+recommend\s+(?:operations|plant\s+operations|operational)\b", re.I),
)

# Verbatim seller prompts from the hero conversation (normalised for whitespace and apostrophes).
HERO_PROMPTS = (
    "i'm meeting northstar tomorrow",
    "why aren't you telling me to focus on pricing",
    "what should i ask morgan tomorrow",
    "what outcome should i leave the meeting with",
    "add morgan as a decision-maker",
)


@dataclass(frozen=True)
class Finding:
    rule: str
    match: str
    line: int

    def __str__(self) -> str:
        return f"line {self.line}: {self.rule}: {self.match!r}"


def _normalise(text: str) -> str:
    return re.sub(r"\s+", " ", text.replace("\u2019", "'").replace("\u2018", "'")).lower()


def _line(text: str, index: int) -> int:
    return text.count("\n", 0, index) + 1


def scan(text: str) -> list[Finding]:
    """Return every leakage finding in text. An empty list means the text is safe to reuse."""
    findings: list[Finding] = []
    for entity in HERO_ENTITIES:
        for match in re.finditer(rf"(?<![\w-]){re.escape(entity)}(?![\w-])", text, re.IGNORECASE):
            findings.append(Finding("hero entity", match.group(0), _line(text, match.start())))
    for rule, pattern in (("hero amount", HERO_AMOUNT), ("hero date", HERO_DATES)):
        for match in pattern.finditer(text):
            findings.append(Finding(rule, match.group(0).strip(), _line(text, match.start())))
    for pattern in CONCLUSIONS:
        for match in pattern.finditer(text):
            findings.append(Finding("asserted conclusion", match.group(0), _line(text, match.start())))
    normalised = _normalise(text)
    for prompt in HERO_PROMPTS:
        if prompt in normalised:
            findings.append(Finding("hero seller prompt", prompt, 0))
    return sorted(findings, key=lambda f: (f.line, f.rule))
