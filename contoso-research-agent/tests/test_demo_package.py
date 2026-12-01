"""Recorded-demo package checks and the v4 pin helper (offline)."""

from __future__ import annotations

import importlib.util
import shutil

import pytest

from conftest import ROOT


def _validate_demo():
    spec = importlib.util.spec_from_file_location("validate_demo", ROOT / "scripts" / "validate_demo.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


validate_demo = _validate_demo()


@pytest.mark.parametrize("rules, expected", [
    ([{"agent_version": "4", "traffic_percentage": 100}], ["4"]),
    ([{"agent_version": "@latest", "traffic_percentage": 100}], ["@latest"]),
    ([{"agent_version": "3", "traffic_percentage": 0}, {"agent_version": "4", "traffic_percentage": 100}], ["4"]),
    ([], []),
])
def test_pinned_versions_reads_traffic_rules(rules, expected):
    from agents.final.create_agent import pinned_versions

    details = {"agent_endpoint": {"version_selector": {"version_selection_rules": rules}}}
    assert pinned_versions(details) == expected


def test_repository_demo_package_is_complete():
    assert validate_demo.demo_package_problems() == []


@pytest.fixture
def demo_copy(tmp_path):
    shutil.copytree(ROOT / "demo", tmp_path / "demo")
    return tmp_path


def _edit(root, name, old, new, count=1):
    path = root / name
    text = path.read_text(encoding="utf-8")
    assert old in text
    path.write_text(text.replace(old, new, count), encoding="utf-8")


def test_slide_one_must_not_show_numbers_or_recommendation(demo_copy):
    _edit(demo_copy, "demo/slides.md", "**Should Contoso enter this market?**", "**Should Contoso enter a $50B market?**")
    assert any("slide 1" in p for p in validate_demo.demo_package_problems(demo_copy))


def test_fallback_must_be_labelled_and_free_of_private_ids(demo_copy):
    _edit(demo_copy, "demo/fallback-transcript.md", validate_demo.FALLBACK_LABEL, "Validated run")
    fake_id = "resp" + "_" + "0123456789abcdef"  # built at runtime so the hygiene scan doesn't flag this file
    _edit(demo_copy, "demo/fallback-transcript.md", "## Turn 1", f"{fake_id}\n\n## Turn 1")
    problems = validate_demo.demo_package_problems(demo_copy)
    assert any("not labelled" in p for p in problems)
    assert any("contains a response" in p for p in problems)


def test_script_requires_disclosed_time_jump(demo_copy):
    _edit(demo_copy, "demo/demo-script.md", "~90 seconds later", "later", count=-1)
    assert any("~90 seconds later" in p for p in validate_demo.demo_package_problems(demo_copy))


def test_architecture_png_must_be_full_size_png(demo_copy):
    (demo_copy / "demo/assets/architecture.png").write_bytes(b"not a png")
    assert any("architecture.png" in p for p in validate_demo.demo_package_problems(demo_copy))
