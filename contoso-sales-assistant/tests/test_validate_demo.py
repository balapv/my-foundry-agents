"""Recording-readiness command (scripts/validate_demo.py): pure checks, offline only."""

from __future__ import annotations

import importlib.util

from conftest import ROOT

_spec = importlib.util.spec_from_file_location("validate_demo", ROOT / "scripts" / "validate_demo.py")
validate_demo = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(validate_demo)

GUID = "12345678-1234-1234-1234-123456789abc"


def agent_pinned(*pins):
    rules = [{"type": "FixedRatio", "agent_version": v, "traffic_percentage": p} for v, p in pins]
    return {"agent_endpoint": {"version_selector": {"version_selection_rules": rules}}}


def test_demo_package_is_complete():
    label, ok, detail = validate_demo.check_demo_files()
    assert ok, detail


def test_demo_files_detect_missing_and_invalid_images(tmp_path):
    (tmp_path / "demo" / "assets").mkdir(parents=True)
    (tmp_path / "demo" / "assets" / "architecture.png").write_bytes(b"not a png")
    _, ok, detail = validate_demo.check_demo_files(tmp_path)
    assert not ok
    assert "missing demo/demo-script.md" in detail and "architecture.png is not a PNG" in detail


def test_frozen_version_requires_v3_at_100_percent():
    assert validate_demo.check_frozen_version(agent_pinned(("3", 100)))[1]
    assert not validate_demo.check_frozen_version(agent_pinned(("4", 100)))[1]
    assert not validate_demo.check_frozen_version(agent_pinned(("3", 50), ("4", 50)))[1]
    assert not validate_demo.check_frozen_version({})[1]


def test_scan_text_flags_private_links_and_ids_but_not_placeholders():
    # Built by concatenation so this file itself stays clean for the repository scanners.
    assert validate_demo.scan_text("open teams.microsoft" + ".com/l/app/x") == ["Teams install link"]
    assert validate_demo.scan_text("see m365.cloud" + ".microsoft/chat/?id=x") == ["Microsoft 365 Copilot link"]
    assert validate_demo.scan_text(f'"titleId": "{GUID}"') == ["Microsoft 365 title or app ID"]
    assert validate_demo.scan_text("https:/" + "/my-res.services.ai" + ".azure.com/api") == ["Foundry resource endpoint"]
    assert validate_demo.scan_text("https://YOUR-TOOLS-API-HOST and https://ai.azure.com") == []


def test_health_and_verdict():
    healthy = {"status": "ok", "accounts": 30, "opportunities": 60, "evidenceDocuments": 40}
    assert validate_demo.evaluate_health(healthy)[1]
    assert not validate_demo.evaluate_health({**healthy, "opportunities": 0})[1]
    assert validate_demo.verdict([("a", True, ""), ("b", True, "")]) == "SALES DEMO READY"
    assert validate_demo.verdict([("a", True, ""), ("b", False, "")]) == "SALES DEMO NOT READY"
    assert validate_demo.verdict([]) == "SALES DEMO NOT READY"


def test_expected_operations_match_committed_openapi():
    assert validate_demo.check_operations()[1]
