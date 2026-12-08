# Copyright 2026 Google LLC
# SPDX-License-Identifier: Apache-2.0
"""Repository metadata, link portability, public-oss hygiene, and model-default tests."""

import hashlib
import json
import re
import tomllib
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")
TOKEN_RE = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*")
WORD_RE = re.compile(r"[a-z0-9]+")

ROOT_MARKDOWN_DOCS = (
    "README.md",
    "AGENTS.md",
    "CONTRIBUTING.md",
    "GEMINI.md",
    "TODO.md",
    "DEMO_SCRIPT.md",
    "SECURITY.md",
    "CHANGELOG.md",
)

# SHA-256 digests of disallowed personal handles, legacy project IDs, and non-public brand terms.
# Stored as digests so public-oss tests never embed forbidden terms in plaintext.
FORBIDDEN_TOKEN_SHA256 = frozenset(
    {
    "0a4a70def39abd19560c8ac3cbb184a52662e89c5c352686d89b99b555bdca16",
    "15065d771f7c8746bd30c125f9bb68a5ec7a84fccd7f0a82b38e760f39521c05",
    "346b3efb4b899e8205c4b35e91f5a4605a54f89730ae65ca2c43ab464e76ca99",
    "74a2a3d228c40bb43ced9e4854b97d78ccb0dbac1ea94ecded7e548f0723eab7",
    "924ab876f07c50340f21ffd08a773500b0a05d8eff5917e744524cf1eb027c41",
    "d2112b1b456d32d703b8be5f56fe2b4591bc2c99b79c7f710e3c9ed1d756e838",
    "dcfa08fcfbede7dc7b3957356f379991c8ce9304efd1855137da58c80d7427c0",
    "e8d1cbfebf0b96ae50845bfc221a9fd358f72b5adf496403822c98a26c932229",
    }
)


def _strip_code(md_text: str) -> str:
    without_fences = re.sub(r"```.*?```", "", md_text, flags=re.DOTALL)
    return re.sub(r"`[^`\n]+`", "", without_fences)


def _iter_checked_markdown_files() -> list[Path]:
    files: list[Path] = [REPO_ROOT / name for name in ROOT_MARKDOWN_DOCS]
    files.extend(sorted((REPO_ROOT / "docs").rglob("*.md")))
    skills_dir = REPO_ROOT / ".agents" / "skills"
    if skills_dir.exists():
        files.extend(sorted(skills_dir.rglob("*.md")))
    return files


def _iter_public_oss_text_files() -> list[Path]:
    files: list[Path] = [
        *_iter_checked_markdown_files(),
        REPO_ROOT / "deployment_metadata.json",
        REPO_ROOT / "pyproject.toml",
    ]
    files.extend(sorted((REPO_ROOT / "app").rglob("*.py")))
    mcp_src = REPO_ROOT / "mcp_compliance_app" / "src"
    if mcp_src.exists():
        for ext in ("*.ts", "*.tsx", "*.css", "*.html"):
            files.extend(sorted(mcp_src.rglob(ext)))
    mcp_html = REPO_ROOT / "mcp_compliance_app" / "workbench.html"
    if mcp_html.exists():
        files.append(mcp_html)
    return [path for path in files if path.exists()]


def test_pyproject_metadata_is_populated_and_apache_licensed() -> None:
    pyproject = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    project = pyproject["project"]
    assert project["name"] == "cymbal-coffee-procurement-agent"
    assert project["readme"] == "README.md"
    assert project["description"].strip() != ""
    license_val = project["license"]
    if isinstance(license_val, dict):
        assert license_val.get("text") == "Apache-2.0"
    else:
        assert license_val == "Apache-2.0"
    for author in project.get("authors", []):
        assert author.get("name") != "Your Name"
        assert author.get("email") != "your@email.com"


def test_docs_and_readme_contain_zero_file_uris_and_valid_relative_links() -> None:
    md_files = _iter_checked_markdown_files()
    missing_root = [
        name for name in ROOT_MARKDOWN_DOCS if not (REPO_ROOT / name).exists()
    ]
    assert missing_root == [], f"Missing expected root docs: {missing_root}"

    broken: list[str] = []
    for md_path in md_files:
        raw = md_path.read_text(encoding="utf-8")
        rel_doc = md_path.relative_to(REPO_ROOT).as_posix()
        assert "file://" not in raw, f"{rel_doc} contains non-portable file:// URI"
        prose = _strip_code(raw)
        for match in LINK_RE.finditer(prose):
            raw_target = match.group(1).strip()
            if not raw_target:
                continue
            target = raw_target.split()[0].strip("<>")
            if target.startswith(("http://", "https://", "mailto:", "#", "data:")):
                continue
            clean = target.split("#", 1)[0].split("?", 1)[0]
            if not clean:
                continue
            resolved = (md_path.parent / clean).resolve()
            if not resolved.is_relative_to(REPO_ROOT) or not resolved.exists():
                broken.append(f"{rel_doc}: broken relative link '{raw_target}'")
    assert broken == []


def test_default_gemini_model_is_upgraded_from_deprecated_35_flash() -> None:
    agent_src = (REPO_ROOT / "app" / "agent.py").read_text(encoding="utf-8")
    assert '"gemini-3.8-flash"' in agent_src
    assert "gemini-3.5-flash" not in agent_src


def test_public_oss_hygiene_zero_personal_handles_or_client_leaks() -> None:
    violations: list[str] = []
    for path in _iter_public_oss_text_files():
        rel_path = path.relative_to(REPO_ROOT).as_posix()
        text_lower = path.read_text(encoding="utf-8").lower()
        tokens = set(TOKEN_RE.findall(text_lower)) | set(WORD_RE.findall(text_lower))
        for token in tokens:
            digest = hashlib.sha256(token.encode("utf-8")).hexdigest()
            if digest in FORBIDDEN_TOKEN_SHA256:
                violations.append(f"{rel_path}: disallowed public-oss token detected")
                break
    assert violations == [], f"Public-OSS hygiene violations: {violations}"


def test_deployment_metadata_dual_service_contract() -> None:
    meta = json.loads(
        (REPO_ROOT / "deployment_metadata.json").read_text(encoding="utf-8")
    )
    assert meta["gcp_project_id"] == "gemini-ent-playground"
    assert meta["gcp_project_number"] == "536372737225"
    assert meta["cloud_run_service"] == "cymbal-coffee-procurement-dashboard"
    assert meta["gemini_enterprise_engine_id"] == "cymbal-coffee-ge_1795523894616"
    assert meta["gemini_enterprise_agent_id"] == "12250896375263118891"

    mcp_block = meta.get("compliance_mcp_app")
    assert isinstance(mcp_block, dict), "Missing compliance_mcp_app block"
    assert mcp_block["service"] == "cymbal-compliance-mcp"
    assert mcp_block["transport"] == "streamable-http"
    assert mcp_block["mcp_path"] == "/mcp"
    assert mcp_block["ge_connector_type"] == "custom_mcp_server"
