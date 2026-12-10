"""Offline tests for scripts/check_a2ui_compat.py."""

import copy
import importlib.util
import json
from pathlib import Path

_PATH = Path(__file__).resolve().parents[2] / "scripts" / "check_a2ui_compat.py"
_spec = importlib.util.spec_from_file_location("check_a2ui_compat", _PATH)
compat = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(compat)

BASE = copy.deepcopy(compat.BASELINE)
BASE["v09_catalog_sha256"] = "abc"
BASE["v09_catalog_component_count"] = 52


def _snapshot():
    doc_note = BASE["ge_supported_note"]
    return {
        "upstream_versions": dict(BASE["upstream_versions"]),
        "ge_docs": {
            "register": {
                "last_updated": BASE["ge_register_last_updated"],
                "supported_note": doc_note,
            },
            "gallery": {
                "last_updated": BASE["ge_gallery_last_updated"],
                "supported_note": doc_note,
            },
        },
        "ge_sample_dirs": list(BASE["ge_sample_dirs"]),
        "v09_catalog": {"sha256": "abc", "component_count": 52},
        "v10_catalog_available": False,
    }


def test_no_drift():
    assert compat.evaluate_drift(_snapshot(), BASE) == []


def test_support_note_change_drifts():
    snap = _snapshot()
    snap["ge_docs"]["register"]["supported_note"] = (
        "Gemini Enterprise supports A2UI versions v1.0, v0.9 and v0.8."
    )
    assert compat.evaluate_drift(snap, BASE)


def test_last_updated_bump_drifts():
    snap = _snapshot()
    snap["ge_docs"]["gallery"]["last_updated"] = "2027-01-01 UTC"
    assert compat.evaluate_drift(snap, BASE)


def test_new_sample_dir_drifts():
    snap = _snapshot()
    snap["ge_sample_dirs"] = ["v0_8", "v0_9", "v1_0"]
    assert compat.evaluate_drift(snap, BASE)


def test_v10_catalog_drifts():
    snap = _snapshot()
    snap["v10_catalog_available"] = True
    assert compat.evaluate_drift(snap, BASE)


def test_catalog_change_drifts():
    snap = _snapshot()
    snap["v09_catalog"] = {"sha256": "zzz", "component_count": 60}
    assert len(compat.evaluate_drift(snap, BASE)) == 2


def test_parse_ge_doc_strips_html_and_truncates():
    html = (
        "<script>x</script><p>Gemini Enterprise supports A2UI versions "
        "v0.9 and v0.8.</p><footer>Last updated 2026-12-03 UTC.</footer>"
    )
    out = compat.parse_ge_doc(html)
    assert out["last_updated"] == "2026-12-03 UTC"
    assert out["supported_note"] == BASE["ge_supported_note"]
    assert out["mentions_v1_0"] is False
    assert len(compat._clean("`a`\n" * 200)) <= compat.MAX_SNIPPET


def test_parse_versions_and_samples_and_catalog():
    raw = json.dumps({"versions": [{"version": "v1.0", "status": "current"}]})
    assert compat.parse_versions_json(raw) == {"v1.0": "current"}
    entries = json.dumps(
        [{"name": "v0_9", "type": "dir"}, {"name": "x.md", "type": "file"}]
    )
    assert compat.parse_sample_dirs(entries) == ["v0_9"]
    summary = compat.parse_catalog_summary(json.dumps({"components": {"A": {}}}))
    assert summary["component_count"] == 1
    assert len(summary["sha256"]) == 64
