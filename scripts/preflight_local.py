#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Local preflight test runner (runs unit tests + container-smoke HTML checks + Studio schema check without google-adk)."""

from __future__ import annotations

import importlib.abc
import importlib.machinery
import pathlib
import sys
import types
from unittest.mock import MagicMock

REPO = pathlib.Path(__file__).resolve().parent.parent
APP_DIR = REPO / "app"
LOCAL_TESTER = REPO / "local_tester"

sys.path.insert(0, str(REPO))
sys.path.insert(0, str(LOCAL_TESTER))
sys.path.insert(0, str(REPO / "scripts"))


class _StubFinder(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    ROOTS = ("a2a", "a2ui")

    def find_spec(self, name, path=None, target=None):
        if name.split(".")[0] in self.ROOTS:
            return importlib.machinery.ModuleSpec(name, self, is_package=True)
        return None

    def create_module(self, spec):
        m = MagicMock(name=spec.name)
        m.__path__ = []
        m.__name__ = spec.name
        m.__spec__ = spec
        return m

    def exec_module(self, module):
        return None


def _setup_stubs() -> None:
    if not any(isinstance(f, _StubFinder) for f in sys.meta_path):
        sys.meta_path.append(_StubFinder())
    pkg = types.ModuleType("app")
    pkg.__path__ = [str(APP_DIR)]
    sys.modules["app"] = pkg


def main() -> int:
    # 1. Demo Launcher HTML & idle-aware polling contracts (no brittle button-copy checks)
    dash = (APP_DIR / "static" / "dashboard.html").read_text(encoding="utf-8")
    assert "Cymbal Coffee" in dash, "Missing 'Cymbal Coffee' in dashboard.html"
    for sym in ("startDemoSession", "stopDemoSession", "visibilitychange"):
        assert sym in dash, f"Missing '{sym}' in dashboard.html"
    print("[preflight] dashboard.html contract markers: OK")

    # 2. Studio GE composite schema validation across all 50 surfaces
    import studio

    res = studio.api_validate_all({"state": ["multi_crisis"]})
    failed = {k: v for k, v in res.items() if not v.get("ok")}
    assert not failed, f"Studio schema failures: {failed}"
    print(f"[preflight] studio schema validation: {len(res)}/{len(res)} OK")

    # 2b. Validate skills/*/SKILL.md frontmatter
    import package_gemini_skills

    skill_dirs = package_gemini_skills.validate_skills()
    print(f"[preflight] skills/*/SKILL.md validation: {len(skill_dirs)} OK")

    # 2c. Validate architecture diagrams exist as PNGs and match between docs/images & app/static/images
    for img_name in (
        "cymbal-unified-architecture.png",
        "cymbal-agent-tool-topology.png",
    ):
        doc_img = REPO / "docs" / "images" / img_name
        static_img = APP_DIR / "static" / "images" / img_name
        assert doc_img.exists(), f"Missing diagram: {doc_img}"
        assert static_img.exists(), f"Missing static diagram copy: {static_img}"
        doc_bytes = doc_img.read_bytes()
        assert doc_bytes.startswith(b"\x89PNG"), f"Not a valid PNG: {doc_img}"
        assert doc_bytes == static_img.read_bytes(), (
            f"Diagram mismatch between {doc_img} and {static_img}; run scripts/generate_architecture_diagrams.py"
        )
    print("[preflight] architecture diagram PNGs & static parity: OK")

    # 2d. Validate Agent Flow static JS + fixtures JSON
    import json

    flow_js = APP_DIR / "static" / "flow.js"
    flow_fixtures = APP_DIR / "static" / "fixtures" / "cymbal_flow_fixtures.json"
    assert flow_js.exists(), f"Missing {flow_js}"
    assert flow_fixtures.exists(), f"Missing {flow_fixtures}"
    parsed_fixtures = json.loads(flow_fixtures.read_text(encoding="utf-8"))
    assert "procurement" in parsed_fixtures.get("agents", {}), "Missing procurement flow fixture"
    print("[preflight] Agent Flow JS & fixtures: OK")

    # 2e. Verify world/bible.json cross-file consistency
    import verify_world_data

    world_summary = verify_world_data.verify_all()
    print(f"[preflight] world/bible.json consistency: OK ({world_summary})")

    # 3. Run pytest on all non-ADK unit tests
    _setup_stubs()
    import pytest

    test_files = [
        str(REPO / "tests/unit/test_a2ui_generator.py"),
        str(REPO / "tests/unit/test_business_cards.py"),
        str(REPO / "tests/unit/test_repo_hygiene.py"),
        str(REPO / "tests/unit/test_deployment_contract.py"),
        str(REPO / "tests/unit/test_check_a2ui_compat.py"),
        str(REPO / "tests/unit/test_trace.py"),
        str(REPO / "tests/unit/test_world_consistency.py"),
    ]
    code = pytest.main(["-q", *test_files])
    if code != 0:
        return code
    print("[preflight] ALL LOCAL CHECKS PASSED")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
