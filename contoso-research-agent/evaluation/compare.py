"""Aggregate bake-off measurements per architecture.

Inputs:
    evaluation/results/evaluation.json   (from evaluate.py; git-ignored)
    evaluation/results/<arch>/*.json     (run records; git-ignored)
    evaluation/human-scores.json         (optional human review scores, 1-5, no environment details)

Output:
    evaluation/results/comparison.json   (machine-readable; git-ignored)
    stdout: a markdown table of measured dimensions plus human scores when present.

No weighted total is computed (spec section 54).
"""

from __future__ import annotations

import json
import statistics
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
RESULTS_DIR = ROOT / "evaluation" / "results"
HUMAN_SCORES = ROOT / "evaluation" / "human-scores.json"
ARCHITECTURES = ("basic", "harness", "deep-research")


def _stats(values: list[float]) -> dict | None:
    values = [v for v in values if v is not None]
    if not values:
        return None
    return {"n": len(values), "median": round(statistics.median(values), 1), "min": round(min(values), 1),
            "max": round(max(values), 1)}


def aggregate(evaluations: list[dict]) -> dict:
    out = {}
    for arch in ARCHITECTURES:
        runs = [e for e in evaluations if e["architecture"] == arch]
        hero = [e for e in runs if e["case"] == "hero" and e.get("variant", "main") == "main"]
        turns = [t for e in runs for t in e["turns"].values()]
        hero_turns = [e["turns"].get("hero") for e in hero if e["turns"].get("hero")]
        follow_turns = [t for e in hero for k, t in e["turns"].items() if k != "hero"]
        completed_hero = [t for t in hero_turns if t["status"] == "completed"]
        out[arch] = {
            "heroRuns": len(hero),
            "heroRunsFullyCompleted": sum(1 for e in hero if e["completed"]),
            "turnsAttempted": len(turns),
            "turnsCompleted": sum(1 for t in turns if t["status"] == "completed"),
            "failures": [{"label": e["label"], "turn": k, "status": t["status"]}
                         for e in runs for k, t in e["turns"].items() if t["status"] != "completed"],
            "heroLatencySeconds": _stats([t["latencySeconds"] for t in completed_hero]),
            "followUpLatencySeconds": _stats([t["latencySeconds"] for t in follow_turns if t["status"] == "completed"]),
            "heroWebSearches": _stats([t["webSearches"] for t in completed_hero]),
            "heroFileSearches": _stats([t["fileSearches"] for t in completed_hero]),
            "heroUniqueWebUrls": _stats([t["uniqueWebUrls"] for t in completed_hero]),
            "heroInputTokens": _stats([t["inputTokens"] for t in completed_hero]),
            "heroCachedTokens": _stats([t["cachedTokens"] for t in completed_hero]),
            "heroOutputTokens": _stats([t["outputTokens"] for t in completed_hero]),
            "heroReasoningTokens": _stats([t["reasoningTokens"] for t in completed_hero]),
            "heroTotalTokens": _stats([t["totalTokens"] for t in completed_hero]),
            "conversationTotalTokens": _stats([sum(t["totalTokens"] or 0 for t in e["turns"].values()) for e in hero
                                               if e["completed"]]),
            "skillLoadedOnHero": sum(1 for t in completed_hero if t.get("skillLoaded")),
            "recommendations": [e.get("brief", {}).get("recommendation") for e in hero],
            "confidence": [e.get("brief", {}).get("confidence") for e in hero],
            "sections": [e.get("brief", {}).get("sections", {}).get("count") for e in hero],
            "primaryShare": [e.get("brief", {}).get("sources", {}).get("primaryShare") for e in hero],
            "distinctDomains": [e.get("brief", {}).get("sources", {}).get("distinctDomains") for e in hero],
            "internalCovered": [e.get("brief", {}).get("internal", {}).get("covered") for e in hero],
            "contradictionScopeDims": [e.get("contradiction", {}).get("scopeDimensionCount") for e in hero],
            "contradictionBlindAverage": [e.get("contradiction", {}).get("possibleBlindAverage") for e in hero],
            "falsifiabilityPass": [e.get("falsifiability", {}).get("pass") for e in hero],
            "pilotElements": [e.get("pilot", {}).get("count") for e in hero],
            "fixtureProbe": [e.get("fixture") for e in runs if e["case"] == "fixture-probe"],
        }
    return out


def _fmt(stat: dict | None) -> str:
    if not stat:
        return "n/a"
    return f"{stat['median']:g} ({stat['min']:g}–{stat['max']:g})"


def markdown(summary: dict, human: dict | None) -> str:
    rows = [
        ("Hero runs fully completed", lambda s: f"{s['heroRunsFullyCompleted']}/{s['heroRuns']}"),
        ("Turns completed", lambda s: f"{s['turnsCompleted']}/{s['turnsAttempted']}"),
        ("Hero latency s, median (range)", lambda s: _fmt(s["heroLatencySeconds"])),
        ("Follow-up latency s", lambda s: _fmt(s["followUpLatencySeconds"])),
        ("Hero web searches", lambda s: _fmt(s["heroWebSearches"])),
        ("Hero file searches", lambda s: _fmt(s["heroFileSearches"])),
        ("Hero unique cited URLs", lambda s: _fmt(s["heroUniqueWebUrls"])),
        ("Hero total tokens", lambda s: _fmt(s["heroTotalTokens"])),
        ("Hero reasoning tokens", lambda s: _fmt(s["heroReasoningTokens"])),
        ("Conversation total tokens", lambda s: _fmt(s["conversationTotalTokens"])),
        ("Recommendations", lambda s: ", ".join(str(x) for x in s["recommendations"])),
        ("Confidence", lambda s: ", ".join(str(x) for x in s["confidence"])),
        ("Primary-source share", lambda s: ", ".join(str(x) for x in s["primaryShare"])),
        ("Internal docs covered (of 6)", lambda s: ", ".join(str(x) for x in s["internalCovered"])),
        ("Contradiction scope dims (of 5)", lambda s: ", ".join(str(x) for x in s["contradictionScopeDims"])),
        ("Falsifiability pass", lambda s: ", ".join(str(x) for x in s["falsifiabilityPass"])),
        ("Pilot elements (of 8)", lambda s: ", ".join(str(x) for x in s["pilotElements"])),
    ]
    lines = ["| Measure | Basic (A) | Harness (B) | Deep research (C) |", "|---|---|---|---|"]
    for label, fn in rows:
        lines.append(f"| {label} | " + " | ".join(fn(summary[a]) for a in ARCHITECTURES) + " |")
    if human:
        lines += ["", "| Dimension (human, 1-5) | Basic (A) | Harness (B) | Deep research (C) |", "|---|---|---|---|"]
        for dim in human["dimensions"]:
            lines.append(f"| {dim} | " + " | ".join(str(human["scores"].get(a, {}).get(dim, "n/a"))
                                                    for a in ARCHITECTURES) + " |")
    return "\n".join(lines)


def main() -> None:
    evaluations = json.loads((RESULTS_DIR / "evaluation.json").read_text(encoding="utf-8"))
    summary = aggregate(evaluations)
    (RESULTS_DIR / "comparison.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    human = json.loads(HUMAN_SCORES.read_text(encoding="utf-8")) if HUMAN_SCORES.exists() else None
    print(markdown(summary, human))


if __name__ == "__main__":
    main()
