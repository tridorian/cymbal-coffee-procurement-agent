#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Validate skills/*/SKILL.md frontmatter and optionally package ZIPs for Gemini Enterprise."""

from __future__ import annotations

import argparse
import pathlib
import re
import zipfile

REPO = pathlib.Path(__file__).resolve().parent.parent
SKILLS_DIR = REPO / "skills"
OUT_DIR = REPO / "dist" / "gemini-enterprise"
MAX_DESC_LEN = 300


def parse_frontmatter(text: str) -> dict[str, str]:
    match = re.match(r"^---\n(.*?)\n---\n", text, re.DOTALL)
    if not match:
        raise ValueError("Missing YAML frontmatter delimited by ---")
    data: dict[str, str] = {}
    for line in match.group(1).splitlines():
        if ":" in line:
            key, val = line.split(":", 1)
            data[key.strip()] = val.strip().strip('"').strip("'")
    return data


def validate_skills() -> list[pathlib.Path]:
    if not SKILLS_DIR.is_dir():
        return []
    skill_dirs = sorted(p for p in SKILLS_DIR.iterdir() if p.is_dir())
    for sdir in skill_dirs:
        skill_md = sdir / "SKILL.md"
        if not skill_md.is_file():
            raise FileNotFoundError(f"Missing SKILL.md in {sdir}")
        fm = parse_frontmatter(skill_md.read_text(encoding="utf-8"))
        name = fm.get("name", "")
        desc = fm.get("description", "")
        if name != sdir.name:
            raise ValueError(f"{skill_md}: frontmatter name '{name}' != folder '{sdir.name}'")
        if not desc:
            raise ValueError(f"{skill_md}: frontmatter description is required")
        if len(desc) > MAX_DESC_LEN:
            raise ValueError(f"{skill_md}: description length {len(desc)} > {MAX_DESC_LEN} chars")
    return skill_dirs


def package_skills(skill_dirs: list[pathlib.Path]) -> list[pathlib.Path]:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    written: list[pathlib.Path] = []
    for sdir in skill_dirs:
        zip_path = OUT_DIR / f"{sdir.name}.zip"
        with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for item in sorted(sdir.rglob("*")):
                if item.is_file():
                    zf.write(item, arcname=f"{sdir.name}/{item.relative_to(sdir)}")
        written.append(zip_path)
    return written


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--check", action="store_true", help="Validate frontmatter only without writing ZIPs")
    args = parser.parse_args()
    dirs = validate_skills()
    print(f"[skills] validated {len(dirs)} skill(s) under skills/")
    if not args.check:
        zips = package_skills(dirs)
        for zp in zips:
            print(f"[skills] packaged {zp.relative_to(REPO)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
