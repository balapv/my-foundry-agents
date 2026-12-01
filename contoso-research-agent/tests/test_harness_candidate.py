"""Architecture B promotion candidate: identity, harness/skill packaging, readiness, and frozen Architecture A.

These are implementation-specific B tests. Shared behavioural requirements stay in test_phase2.py and the
Architecture-A implementation tests stay in test_phase2.py / test_demo_package.py.
"""

from __future__ import annotations

import hashlib
import json
import re

import pytest

from conftest import ROOT, SKILL_PATH

MANIFEST = json.loads((ROOT / "agents" / "harness" / "candidate.json").read_text(encoding="utf-8"))
A_INSTRUCTIONS = ROOT / "agents" / "final" / "instructions.md"
B_INSTRUCTIONS = ROOT / "agents" / "harness" / "instructions.md"


def sha(path) -> str:
    return hashlib.sha256(path.read_bytes().replace(b"\r\n", b"\n")).hexdigest()


def served(**overrides) -> dict:
    d = {"kind": "prompt", "model": MANIFEST["model"], "harness": {"type": "microsoft_copilot_preview"},
         "skills": [MANIFEST["skill"]],
         "tools": [{"type": "web_search"}, {"type": "file_search", "vector_store_ids": ["x"]},
                   {"type": "microsoft_copilot_toolset_preview", "default_config": {"enabled": False}}]}
    d.update(overrides)
    return d


# --- candidate identity and frozen A ----------------------------------------------------------------------

def test_candidate_identity_is_distinct_from_frozen_a():
    assert MANIFEST["agent"] != MANIFEST["control"]["agent"]
    assert MANIFEST["control"] == {"architecture": "A", "agent": "contoso-research-agent", "version": "4",
                                   "instructionsSha256": MANIFEST["control"]["instructionsSha256"],
                                   "tag": "research-agent-v1"}
    assert MANIFEST["harness"] == "microsoft_copilot_preview" and MANIFEST["copilotBuiltinsDisabled"] is True
    assert MANIFEST["tools"] == ["web_search", "file_search", "microsoft_copilot_toolset_preview"]


def test_frozen_a_instructions_and_config_are_unchanged():
    assert sha(A_INSTRUCTIONS) == MANIFEST["control"]["instructionsSha256"]
    assert MANIFEST["control"]["instructionsSha256"].startswith("3c0a932c3155")
    source = (ROOT / "agents" / "final" / "create_agent.py").read_text(encoding="utf-8")
    assert "MicrosoftCopilotHarness" not in source and "SkillReference" not in source


def test_manifest_hashes_match_committed_files():
    from agents.harness import create_agent

    assert MANIFEST["instructionsSha256"] == create_agent.instructions_sha256() == sha(B_INSTRUCTIONS)
    assert MANIFEST["skillSha256"] == create_agent.skill_sha256() == sha(SKILL_PATH)
    assert MANIFEST["tools"] == create_agent.EXPECTED_TOOLS and MANIFEST["harness"] == create_agent.HARNESS_TYPE


def test_manifest_contains_no_runtime_ids():
    text = json.dumps(MANIFEST)
    assert not re.search(r"\b(vs|resp|conv|asst|file)_[A-Za-z0-9]{8,}|https?://", text)


def test_previous_b_versions_are_preserved_as_history():
    assert (ROOT / "agents" / "harness" / "history" / "instructions-v1.md").is_file()
    assert (ROOT / "skills" / "research" / "history" / "SKILL-v1.md").is_file()


# --- skill packaging and generic v4 source standards ------------------------------------------------------

def test_skill_frontmatter_matches_candidate_skill():
    text = SKILL_PATH.read_text(encoding="utf-8").replace("\r\n", "\n")
    assert text.startswith(f"---\nname: {MANIFEST['skill']['name']}\n")
    assert "strategy-research" in B_INSTRUCTIONS.read_text(encoding="utf-8")


def test_skill_carries_generic_source_quality_standards():
    lower = SKILL_PATH.read_text(encoding="utf-8").lower()
    for concept in ("historical", "supersede", "specific", "listing page", "precis", "retrieved", "page"):
        assert concept in lower, concept
    for named in ("iea", "lbnl", "uptime", "deepmind", "426"):
        assert not re.search(rf"\b{named}\b", lower), named


def test_harness_instructions_do_not_duplicate_the_method():
    text = B_INSTRUCTIONS.read_text(encoding="utf-8")
    assert len(text) < len(A_INSTRUCTIONS.read_text(encoding="utf-8")) / 2
    for method_rule in ("supersede", "listing page", "Do not average"):
        assert method_rule not in text


# --- live-definition comparison (offline) ------------------------------------------------------------------

def test_check_definition_accepts_the_candidate(monkeypatch):
    from agents.harness import create_agent

    monkeypatch.setattr(create_agent, "model_name", lambda: MANIFEST["model"])
    assert create_agent.check_definition(served(), MANIFEST["skill"])["ok_definition"] is True


@pytest.mark.parametrize("override", [
    {"harness": None},
    {"kind": "hosted"},
    {"model": "other-model"},
    {"skills": []},
    {"skills": [{"name": "strategy-research", "version": "1"}]},
    {"tools": [{"type": "web_search"}, {"type": "microsoft_copilot_toolset_preview",
                                        "default_config": {"enabled": False}}]},
    {"tools": [{"type": "web_search"}, {"type": "file_search"},
               {"type": "microsoft_copilot_toolset_preview", "default_config": {"enabled": True}}]},
])
def test_check_definition_rejects_drift(monkeypatch, override):
    from agents.harness import create_agent

    monkeypatch.setattr(create_agent, "model_name", lambda: MANIFEST["model"])
    assert create_agent.check_definition(served(**override), MANIFEST["skill"])["ok_definition"] is False


def test_pinned_versions_reads_the_version_selector():
    from agents.harness import create_agent

    details = {"agent_endpoint": {"version_selector": {"version_selection_rules": [
        {"agent_version": "2", "traffic_percentage": 100}]}}}
    assert create_agent.pinned_versions(details) == ["2"]
    assert create_agent.pinned_versions({}) == []


# --- execution trace evidence -------------------------------------------------------------------------------

def _response(items):
    return {"agent_reference": {"name": MANIFEST["agent"], "version": MANIFEST["version"]},
            "metadata": {"x-ms-telemetry-agent-harness": "microsoft_copilot_preview"}, "output": items}


SKILL_CALL = {"type": "function_call", "name": "skill", "arguments": '{"skill": "strategy-research"}'}
SKILL_OUT = {"type": "function_call_output", "output": "loaded"}
PLAN = {"type": "message", "content": [{"text": "Plan: frame the decision, then search public and internal sources."}]}


def test_harness_trace_records_harness_skill_and_plan_before_search():
    from agents.harness.run_research import harness_trace

    trace = harness_trace(_response([SKILL_CALL, SKILL_OUT, PLAN, {"type": "web_search_call"},
                                     {"type": "file_search_call"}, {"type": "message", "content": []}]))
    assert trace["agentReference"] == {"name": MANIFEST["agent"], "version": MANIFEST["version"]}
    assert trace["harnessTelemetry"] == "microsoft_copilot_preview"
    assert trace["skillLoadedBeforeFirstSearch"] is True
    assert trace["planBeforeFirstSearch"]["preambleWords"] > 5


def test_harness_trace_flags_late_skill_and_missing_plan():
    from agents.harness.run_research import harness_trace

    trace = harness_trace(_response([{"type": "web_search_call"}, SKILL_CALL, SKILL_OUT]))
    assert trace["skillLoadedBeforeFirstSearch"] is False
    assert trace["planBeforeFirstSearch"]["preambleBeforeFirstTool"] is False


def test_candidate_runner_is_a_plain_client():
    source = (ROOT / "agents" / "harness" / "run_research.py").read_text(encoding="utf-8")
    assert "--candidate" in source
    assert source.count("responses.create(") == 1 and "conversations.create(" in source
    for orchestration in ("tool_outputs", "function_call_output", "agents.final", "ThreadPool", "asyncio"):
        assert orchestration not in source, orchestration


# --- readiness tooling ---------------------------------------------------------------------------------------

def test_offline_harness_readiness_passes():
    import importlib.util

    spec = importlib.util.spec_from_file_location("validate_demo_harness", ROOT / "scripts" / "validate_demo.py")
    validate_demo = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(validate_demo)
    assert validate_demo.harness_offline_problems() == []


def test_default_readiness_does_not_touch_the_harness():
    source = (ROOT / "scripts" / "validate_demo.py").read_text(encoding="utf-8")
    main = source.split("def main()", 1)[1]
    assert "if args.harness:" in main and "harness_live()" in main.split("if args.harness:", 1)[1]
