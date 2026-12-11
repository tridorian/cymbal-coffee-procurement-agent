# Local Developer Guide

Everything needed to validate, preview, and develop both **Act 1 (`app/`)** and **Act 2 (`mcp_compliance_app/`)** locally.

---

## Prerequisites & Credential Scope

| Tooling | Offline / Zero Cloud Credentials | Requires `.env` / GCP ADC |
| :--- | :--- | :--- |
| **Python 3.12 + `uv`** | `scripts/preflight_local.py`, `local_tester/studio.py`, `tests/eval/run_persona_eval.py`, `ruff check .` | `uv run adk web`, `uv run adk run app`, live Vertex AI Gemini calls |
| **Node.js 20+ + `npm`** | `mcp_compliance_app/` (`npm ci`, `npm run build`, `npm test`, `npm run dev`) | Live OAuth binding inside Gemini Enterprise |
| **Playwright Chromium** | `local_tester/capture_studio.py --quick`, `scripts/generate_architecture_diagrams.py`, `scripts/capture_readme_media.py` | — |

---

## Fast Offline Verification (Recommended Before Any Push)

```bash
python3 scripts/preflight_local.py                  # Unit suites + Studio 50/50 schemas + PNG & skill checks
python3 scripts/package_gemini_skills.py --check    # Validate skills/*/SKILL.md bundles
ruff check .
```

Regenerate architecture diagrams or README screenshots/GIFs anytime UI or topology changes:

```bash
python3 scripts/generate_architecture_diagrams.py   # Writes docs/images/* and app/static/images/* PNGs
python3 scripts/capture_readme_media.py             # Refreshes README screenshots & live-agent-flow.gif
```

---

## Act 1 (`app/` — Python ADK + A2A + Showcase Portal)

```bash
uv sync --all-groups
uv run pytest tests/unit/ --cov=app --cov-fail-under=80
uv run python local_tester/server.py   # Local A2UI canvas at http://localhost:8001
```

- **A2UI v0.9 Studio (no deployment needed):** See [local_tester/STUDIO.md](../local_tester/STUDIO.md):
  ```bash
  python3 local_tester/studio.py --port 8010
  # Example: http://127.0.0.1:8010/?surface=fleet_inventory&state=multi_crisis&theme=dark&vw=390
  python3 local_tester/capture_studio.py --quick
  ```
- **Offline Persona Prompt Evals & Local ADK:** See [tests/eval/README.md](../tests/eval/README.md):
  ```bash
  python3 tests/eval/run_persona_eval.py
  uv run adk web      # interactive local agent UI (requires Vertex AI auth / .env)
  uv run adk run app  # CLI chat
  ```

---

## Act 2 (`mcp_compliance_app/` — TypeScript/React SEP-1865 MCP App)

```bash
cd mcp_compliance_app
npm ci
npm run build
npm test
npm run dev          # StreamableHTTP MCP server on http://localhost:8080/mcp
```

---

## Repository Layout

```text
cymbal-coffee-procurement-agent/
├── AGENTS.md                        # Cross-harness AI agent navigation & guardrails
├── CONTRIBUTING.md                  # PR workflow, CI gates & adding new acts/demos
├── GEMINI.md                        # Dual-demo ADK + MCP Apps developer quickstart
├── DEMO_SCRIPT.md                   # Act 1 (Live): Procurement Agent walkthrough
├── SECURITY.md                      # Vulnerability reporting & 2-layer security standards
├── TODO.md                          # Active engineering & repo backlog
├── CHANGELOG.md                     # Version history
├── deployment_metadata.json         # Active GCP & Gemini Enterprise deployment identifiers
├── app/                             # Act 1: Python ADK/A2A Agent, trace buffer & 5-Tab Showcase Portal
├── local_tester/                    # Act 1: Local A2UI Studio & Playwright visual test harness
├── mcp_compliance_app/              # Act 2: TypeScript/React SEP-1865 Compliance & Skills MCP App
├── skills/                          # Uploadable Gemini Enterprise SKILL.md playbooks (4 skills)
├── scripts/                         # Preflight runner, skill packager, diagram & media generators
├── docs/                            # Guides, LINKS.md, ARCHITECTURE.md, DEVELOPER_GUIDE.md, ADRs & images
├── .agents/skills/                  # Curated repo-specific developer skills
├── .github/workflows/               # PR checks + WIF Cloud Run CI/CD for both services
└── tests/                           # Python unit, integration, hygiene & deploy contract tests
```

See [DEVELOPMENT_AND_DEPLOYMENT_FLOW.md](DEVELOPMENT_AND_DEPLOYMENT_FLOW.md) for WIF keyless GitHub Actions CI/CD details.
