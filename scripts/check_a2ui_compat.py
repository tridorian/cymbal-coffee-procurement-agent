#!/usr/bin/env python3
"""Track upstream A2UI versions vs. what Gemini Enterprise documents.

Compares live upstream state against a recorded BASELINE and reports drift so
we know when Gemini Enterprise (or the A2UI spec) moves beyond v0.9.

Exit codes: 0 ok, 1 fetch/parse error, 2 drift (only with --fail-on-drift).
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sys
import urllib.error
import urllib.request

VERSIONS_URL = "https://a2ui.org/specification/versions.json"
GE_DOCS = {
    "register": (
        "https://docs.cloud.google.com/gemini/enterprise/docs/a2ui-agents/"
        "register-and-manage-an-a2ui-agent"
    ),
    "gallery": (
        "https://docs.cloud.google.com/gemini/enterprise/docs/a2ui-agents/"
        "a2ui-component-gallery-reference"
    ),
}
SAMPLES_URL = (
    "https://api.github.com/repos/google/A2UI/contents/"
    "samples/community/agent/adk/gemini_enterprise"
)
V09_CATALOG_URL = (
    "https://www.gstatic.com/vertexaisearch/a2ui/v0_9/"
    "gemini_enterprise_composite_catalog.json"
)
V10_CATALOG_URL = (
    "https://www.gstatic.com/vertexaisearch/a2ui/v1_0/"
    "gemini_enterprise_composite_catalog.json"
)

BASELINE: dict = {
    "upstream_current": "v1.0",
    "upstream_versions": {
        "v1.0": "current",
        "v0.9.1": "previous",
        "v0.9": "previous",
        "v0.8": "deprecated",
    },
    "ge_register_last_updated": "2026-12-03 UTC",
    "ge_gallery_last_updated": "2026-12-03 UTC",
    "ge_supported_note": "Gemini Enterprise supports A2UI versions v0.9 and v0.8.",
    "ge_sample_dirs": ["v0_8", "v0_9"],
    "v09_catalog_sha256": (
        "036b040dd5b4ef1de8b062f1daac988654393cfc8fad35768c1b070db2a30325"
    ),
    "v09_catalog_component_count": 76,
    "v10_catalog_available": False,
}

MAX_SNIPPET = 160


def _clean(text: str) -> str:
    """Strip backticks/newlines and truncate untrusted text for reports."""
    text = re.sub(r"[`\r\n]+", " ", str(text))
    text = re.sub(r"\s+", " ", text).strip()
    return text[:MAX_SNIPPET]


def parse_versions_json(raw: str) -> dict[str, str]:
    data = json.loads(raw)
    return {v["version"]: v["status"] for v in data.get("versions", [])}


def parse_ge_doc(html: str) -> dict[str, object]:
    text = re.sub(r"<(script|style)[^>]*>.*?</\1>", " ", html, flags=re.S | re.I)
    text = re.sub(r"<[^>]+>", " ", text)
    text = re.sub(r"\s+", " ", text)
    updated = re.search(r"Last updated\s+(\d{4}-\d{2}-\d{2}\s+UTC)", text)
    note = re.search(
        r"Gemini Enterprise supports A2UI versions v\d+\.\d+"
        r"(?:,? (?:and )?v\d+\.\d+)*\.",
        text,
    )
    return {
        "last_updated": updated.group(1) if updated else "",
        "supported_note": _clean(note.group(0)) if note else "",
        "mentions_v0_9_1": bool(re.search(r"v0\.9\.1", text)),
        "mentions_v1_0": bool(re.search(r"v1\.0", text)),
    }


def parse_sample_dirs(raw_json: str) -> list[str]:
    entries = json.loads(raw_json)
    return sorted(e["name"] for e in entries if e.get("type") == "dir")


def parse_catalog_summary(raw: str) -> dict[str, object]:
    data = json.loads(raw)
    comps = data.get("components", {})
    return {
        "sha256": hashlib.sha256(raw.encode("utf-8")).hexdigest(),
        "component_count": len(comps),
    }


def evaluate_drift(snapshot: dict, baseline: dict | None = None) -> list[str]:
    base = BASELINE if baseline is None else baseline
    drifts: list[str] = []
    if snapshot.get("upstream_versions") != base["upstream_versions"]:
        drifts.append(
            "Upstream versions.json changed: "
            f"{_clean(snapshot.get('upstream_versions'))}"
        )
    for key in ("register", "gallery"):
        doc = snapshot.get("ge_docs", {}).get(key, {})
        want = base[f"ge_{key}_last_updated"]
        if doc.get("last_updated") != want:
            drifts.append(
                f"GE {key} doc last-updated is {_clean(doc.get('last_updated'))!r}"
                f" (baseline {want!r})"
            )
        if doc.get("supported_note") != base["ge_supported_note"]:
            drifts.append(
                f"GE {key} doc support note changed: "
                f"{_clean(doc.get('supported_note'))}"
            )
    if snapshot.get("ge_sample_dirs") != base["ge_sample_dirs"]:
        drifts.append(
            f"GE sample dirs changed: {_clean(snapshot.get('ge_sample_dirs'))}"
        )
    if snapshot.get("v10_catalog_available") != base["v10_catalog_available"]:
        drifts.append("GE v1_0 composite catalog availability changed")
    cat = snapshot.get("v09_catalog", {})
    if base["v09_catalog_sha256"] and cat.get("sha256") != base["v09_catalog_sha256"]:
        drifts.append("GE v0.9 composite catalog content (sha256) changed")
    want_count = base["v09_catalog_component_count"]
    if want_count and cat.get("component_count") != want_count:
        drifts.append(
            f"GE v0.9 catalog component count is {cat.get('component_count')}"
            f" (baseline {want_count})"
        )
    return drifts


def format_markdown(snapshot: dict, drifts: list[str]) -> str:
    lines = ["# A2UI compatibility check", ""]
    if drifts:
        lines.append("**Drift detected:**")
        lines += [f"- {_clean(d)}" for d in drifts]
    else:
        lines.append("No drift from baseline.")
    lines += ["", "| Item | Value |", "| --- | --- |"]
    lines.append(f"| Upstream versions | {_clean(snapshot.get('upstream_versions'))} |")
    for key, doc in snapshot.get("ge_docs", {}).items():
        lines.append(
            f"| GE {key} doc | {_clean(doc.get('last_updated'))} / "
            f"{_clean(doc.get('supported_note'))} |"
        )
    lines.append(f"| GE sample dirs | {_clean(snapshot.get('ge_sample_dirs'))} |")
    cat = snapshot.get("v09_catalog", {})
    lines.append(
        f"| GE v0.9 catalog | {cat.get('component_count')} components, "
        f"sha256 {_clean(cat.get('sha256'))} |"
    )
    lines.append(f"| GE v1_0 catalog published | {snapshot.get('v10_catalog_available')} |")
    return "\n".join(lines) + "\n"


def _fetch(url: str, timeout: int, github: bool = False) -> str:
    headers = {"User-Agent": "cymbal-coffee-a2ui-compat-check"}
    token = os.environ.get("GITHUB_TOKEN")
    if github and token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)  # noqa: S310
    with urllib.request.urlopen(req, timeout=timeout) as resp:  # noqa: S310
        return resp.read().decode("utf-8", errors="replace")


def _exists(url: str, timeout: int) -> bool:
    try:
        _fetch(url, timeout)
    except urllib.error.HTTPError as exc:
        if exc.code in (403, 404):
            return False
        raise
    return True


def collect_snapshot(timeout: int) -> dict:
    return {
        "upstream_versions": parse_versions_json(_fetch(VERSIONS_URL, timeout)),
        "ge_docs": {
            name: parse_ge_doc(_fetch(url, timeout)) for name, url in GE_DOCS.items()
        },
        "ge_sample_dirs": parse_sample_dirs(_fetch(SAMPLES_URL, timeout, True)),
        "v09_catalog": parse_catalog_summary(_fetch(V09_CATALOG_URL, timeout)),
        "v10_catalog_available": _exists(V10_CATALOG_URL, timeout),
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--json", action="store_true")
    parser.add_argument("--markdown", action="store_true")
    parser.add_argument("--markdown-out")
    parser.add_argument("--fail-on-drift", action="store_true")
    parser.add_argument("--timeout", type=int, default=20)
    args = parser.parse_args(argv)
    try:
        snapshot = collect_snapshot(args.timeout)
    except (OSError, ValueError, KeyError) as exc:
        print(f"fetch/parse error: {exc}", file=sys.stderr)
        return 1
    drifts = evaluate_drift(snapshot)
    md = format_markdown(snapshot, drifts)
    if args.markdown_out:
        with open(args.markdown_out, "w", encoding="utf-8") as fh:
            fh.write(md)
    if args.json:
        print(json.dumps({"snapshot": snapshot, "drift": drifts}, indent=2))
    elif args.markdown or not args.markdown_out:
        print(md)
    return 2 if (drifts and args.fail_on_drift) else 0


if __name__ == "__main__":
    sys.exit(main())
