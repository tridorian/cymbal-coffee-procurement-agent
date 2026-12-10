# A2UI version and Gemini Enterprise compatibility

Verified 2026-12-10. Re-check any time with `python3 scripts/check_a2ui_compat.py`
(add `--fail-on-drift` for CI). The weekly workflow
`.github/workflows/a2ui-compat-watch.yml` opens or updates an issue on drift.

## Status matrix

| Item | Status |
| --- | --- |
| Upstream spec index (`a2ui.org/specification/versions.json`) | `v1.0` current (announced 2026-11-11), `v0.9.1` and `v0.9` previous, `v0.8` deprecated |
| Gemini Enterprise docs (register, component gallery, tutorial) | Last updated 2026-12-03 UTC. "Gemini Enterprise supports A2UI versions v0.9 and v0.8." |
| Official Gemini Enterprise samples (`google/A2UI`) | `v0_8` and `v0_9` only |
| Composite catalog | `https://www.gstatic.com/vertexaisearch/a2ui/v0_9/gemini_enterprise_composite_catalog.json` (76 components, sha256 in `BASELINE`) |
| `v1_0` composite catalog on gstatic | Not published |
| This agent | Serves A2UI `v0.9` only. Extension `https://a2ui.org/a2a-extension/a2ui/v0.9`. `a2ui-agent-sdk` 0.4.0 (see `uv.lock`) |

Why `v0.9` only: advertising `v0.8` first made Gemini Enterprise negotiate `v0.8`,
which downgraded `VegaChart`, progress bars and tables to plain text.

## Demo 1 (A2A agent) vs Demo 2 (MCP App)

- Demo 1 renders through Gemini Enterprise's own A2UI host, so it is capped at `v0.9`.
- Demo 2 is an MCP App (`ui://`). The iframe is our own bundle, so it can embed a
  `v1.0` renderer without waiting for the host. See `docs/A2UI_OVER_MCP.md` when present.

## Upgrade gates (v0.9 to v1.0)

1. Gemini Enterprise docs list `v1.0` as supported.
2. Google publishes a `v1_0` composite catalog.
3. Cloud Run logs show the host requesting `a2ui/v1.0`. Filter on
   `Incoming A2A requested_extensions=`.
4. `a2ui-agent-sdk` supports `v1.0`.

## Breaking changes to plan for

- Dynamic bindings gain an `@` prefix (`path` to `@path`, `call` to `@call`) and
  envelope keys become `@catalogId`, `@accessibility`, `@metadata`, `@checks`.
  Do not blind-replace `path` inside templates or `updateDataModel.path`.
- Wire envelopes are `agent_to_renderer` and `renderer_to_agent`.
- `v0.9` catalogs need schema updates (`ComponentCommon` composition, relative `$ref`s).

New in `v1.0`: single-message `createSurface` with initial components and data,
bidirectional function RPC (`callRendererFunction`, `callAgentFunction`),
per-component `@catalogId`, and the MCP extension (`a2ui://` resources).
