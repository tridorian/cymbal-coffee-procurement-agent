# TODO

Active engineering, governance, and demo roadmap for `tridorian/cymbal-coffee-procurement-agent`.
For completed milestones (including `actionlint`, `vars.*` WIF config, `--no-allow-unauthenticated` + IAP, and Demo 2 Compliance MCP App delivery), see [CHANGELOG.md](CHANGELOG.md).

## Repository Organization & Naming

- [ ] **Consider renaming repository from `tridorian/cymbal-coffee-procurement-agent` to `tridorian/cymbal-coffee` once both demos stabilize** (updating `pyproject.toml`, `README.md`, `SECURITY.md`, and `tests/unit/test_repo_hygiene.py` together).

## Demo 2: Compliance & Packaging Workbench (`mcp_compliance_app/`)

- [ ] **Persistent Backing Database (Cloud SQL / Firestore):** Replace the demo in-memory + `/tmp` JSON state file with Cloud SQL for PostgreSQL (`sop_documents`, `sop_clauses`, `compliance_change_log`) for multi-instance persistence beyond single-instance demo runs.
- [ ] **Mandatory Layer 2 OAuth Enforcement:** Flip `DEMO_ALLOW_NO_OAUTH` to `false` once the Gemini Enterprise Custom MCP Data Store is permanently bound to the `MCP App Test` Google OAuth 2.0 Web Client in `gemini-ent-playground`.
- [ ] **Vertex AI Search Citation Integration:** Connect live Vertex AI Search page-level citations alongside the structured Clause DB.

## Supply-Chain, SBOM & OSS Compliance

- [ ] **Generate and scan SBOMs (`syft` + `grype`)** for Python (`uv.lock`), Node (`mcp_compliance_app/package-lock.json`), and both production Docker images during CI/release builds.
- [ ] **Automate SPDX header verification** (`addlicense -check -l apache` or `reuse lint`) in `.github/workflows/pr-checks.yml`.
- [ ] **Enable Dependabot** for `uv`, `npm`, Docker base images, and GitHub Actions SHA updates.

## Demo 1: Procurement Agent (`app/`)

- [ ] **Multi-Tenant Store Telemetry Scaling:** Extend `STORE_TELEMETRY` to support additional regional Cymbal Coffee Roasters branches.
