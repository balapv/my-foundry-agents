"""Architecture configuration: fairness between A and B, visible differences, and no deprecated tooling."""

from __future__ import annotations

import ast
import re

import pytest

from conftest import ROOT

BASIC_INSTRUCTIONS = (ROOT / "agents" / "basic" / "instructions.md").read_text(encoding="utf-8")
HARNESS_INSTRUCTIONS = (ROOT / "agents" / "harness" / "instructions.md").read_text(encoding="utf-8")
SECTION_NAMES = ["Recommendation", "Confidence", "Executive rationale", "Public evidence", "Internal evidence",
                 "Source disagreement", "Risks and unknowns", "What would change the recommendation",
                 "Proposed next step", "Sources"]


def tool_types(tools) -> list[str]:
    return [t["type"] if isinstance(t, dict) else t.type for t in tools]


@pytest.mark.parametrize("variant,expected", [("main", ["web_search", "file_search"]), ("nofile", ["web_search"]),
                                              ("noweb", ["file_search"])])
def test_basic_variants(variant, expected):
    from agents.basic import create_agent

    assert tool_types(create_agent.tools_for(variant, "vs-test")) == expected


@pytest.mark.parametrize("variant,expected", [("main", ["web_search", "file_search"]), ("nofile", ["web_search"]),
                                              ("noweb", ["file_search"])])
def test_harness_variants_disable_copilot_builtins(variant, expected):
    from agents.harness import create_agent

    tools = create_agent.tools_for(variant, "vs-test")
    types = tool_types(tools)
    assert types[:-1] == expected
    toolset = tools[-1]
    assert types[-1] != "web_search" and toolset.default_config.enabled is False


def test_basic_instructions_are_strong_and_self_contained():
    for name in SECTION_NAMES:
        assert name in BASIC_INSTRUCTIONS, name
    for concept in ("Source quality", "Freshness", "Conflicting figures", "Do not average", "Internal evidence"):
        assert concept in BASIC_INSTRUCTIONS
    assert "skill" not in BASIC_INSTRUCTIONS.lower()
    assert "{{TODAY}}" in BASIC_INSTRUCTIONS


def test_harness_instructions_delegate_method_to_skill():
    assert "strategy-research" in HARNESS_INSTRUCTIONS
    assert "{{TODAY}}" in HARNESS_INSTRUCTIONS
    assert len(HARNESS_INSTRUCTIONS) < len(BASIC_INSTRUCTIONS)


def test_instructions_do_not_leak_the_scenario_or_answer():
    for text in (BASIC_INSTRUCTIONS, HARNESS_INSTRUCTIONS):
        lower = text.lower()
        for term in ("data center", "data-center", "cooling", "meridian", "halvorsen", "recommend a pilot"):
            assert term not in lower, term


def test_deep_research_benchmark_mirrors_basic_method_without_deprecated_tool():
    from benchmarks import deep_research

    for name in SECTION_NAMES:
        assert name in deep_research.INSTRUCTIONS, name
    source = (ROOT / "benchmarks" / "deep_research.py").read_text(encoding="utf-8")
    code = "\n".join(line for line in source.splitlines() if not line.lstrip().startswith("#"))
    tree = ast.parse(code)
    strings = [n.value for n in ast.walk(tree) if isinstance(n, ast.Constant) and isinstance(n.value, str)]
    # The classic tool type and the retired model may appear only in the docstring explanation.
    for value in strings[1:]:
        assert "deep_research_preview" not in value and '"deep_research"' not in value
        assert not re.search(r"^o3-deep-research", value)
    assert '"background": True' in source and 'previous_response_id' in source


def test_all_architectures_use_the_same_model_setting():
    for path in ("agents/basic/create_agent.py", "agents/harness/create_agent.py", "benchmarks/deep_research.py"):
        assert "model_name()" in (ROOT / path).read_text(encoding="utf-8"), path


def test_harness_runner_sends_no_rejected_request_options():
    source = (ROOT / "agents" / "harness" / "run_research.py").read_text(encoding="utf-8")
    call = re.search(r"responses\.create\((.*?)\)", source, re.S).group(1)
    for option in ("max_output_tokens", "max_tool_calls", "parallel_tool_calls", "truncation",
                   "previous_response_id", "temperature", "store="):
        assert option not in call, option
