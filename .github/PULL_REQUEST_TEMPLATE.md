## Summary

<!-- Explain what changed, why, and the business/demo impact. Always author PR bodies via `--body-file` (never inline shell-quoted strings that can truncate or mangle backticks). -->

## Scope & Components Touched

- [ ] Demo 1: Procurement & Operations Agent (`app/`, A2A / A2UI v0.9)
- [ ] Demo 2: Compliance & Operations Workbench (`mcp_compliance_app/`, SEP-1865 MCP App)
- [ ] Gemini Enterprise Skills (`skills/*/SKILL.md`)
- [ ] Local Studio / Preflight / Evals (`local_tester/`, `scripts/`, `tests/`)
- [ ] Docs & Demo Scripts (`README.md`, `DEMO_SCRIPT.md`, `docs/`, `TODO.md`)

## Type of change

- [ ] New feature (`feat`)
- [ ] Bug fix (`fix`)
- [ ] New or updated Gemini Enterprise skill (`skill`)
- [ ] Documentation or demo script update (`docs`)
- [ ] CI / repo upkeep (`chore`)

## How it was checked

- [ ] `python3 scripts/preflight_local.py` passes (unit tests + 50/50 GE composite schema validation + `dashboard.html` smoke markers + `skills/*/SKILL.md` validation)
- [ ] `ruff check .` passes with 0 errors
- [ ] `npm --prefix mcp_compliance_app test && npm --prefix mcp_compliance_app run build` passes (if `mcp_compliance_app/` changed)
- [ ] `python3 local_tester/capture_studio.py --themes dark,light` passed with 0 console/page errors on changed A2UI cards, and Dark + Light PNGs were visually inspected
- [ ] `python3 tests/eval/run_persona_eval.py --no-fail` ran cleanly without crashes

```text
Exact commands run, counts observed, and live/local verification notes:
```

## Mandatory PR Checklist

- [ ] Opened as a **Draft PR** (`gh pr create --draft --body-file ...`) with a complete, untruncated description matching this template
- [ ] All `VegaChart` specs avoid `xOffset` inside `layer` (verified for Gemini Enterprise rendering)
- [ ] Any new or modified skill under `skills/` follows `CONTRIBUTING.md` (`name` matches folder, `description <= 300` chars)
- [ ] Docs (`README.md`, `DEMO_SCRIPT.md`, `docs/COMPLIANCE_DEMO_SCRIPT.md`, `docs/SKILLS_DEMO_GUIDE.md`, `TODO.md`) match implemented behavior
- [ ] Zero secrets, zero customer/prospect names, zero rate cards, zero internal host/IP references, and zero legacy project IDs
- [ ] All GitHub Actions CI checks (`test`, `container-smoke`, `compliance-mcp`) are 100% green before marking Ready for Review
