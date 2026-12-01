"""Shared paths for offline tests. Live Foundry calls are never made by these tests."""

from __future__ import annotations

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVIDENCE_DIR = ROOT / "internal-evidence"
SOURCE_DIR = EVIDENCE_DIR / "source"
SKILL_PATH = ROOT / "skills" / "research" / "SKILL.md"
EVALUATION_DIR = ROOT / "evaluation"

for path in (ROOT, EVIDENCE_DIR, EVALUATION_DIR):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))
