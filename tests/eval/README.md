# Persona eval + local testing loop

**Can we test the ADK agent locally? Yes.** Three ways, from cheapest to most realistic:

| Path | Needs creds? | What it proves |
|---|---|---|
| `python3 tests/eval/run_persona_eval.py` | **No** | Deterministic cards: schema-valid, expectations met, numbers match the DB, POs traceable |
| `local_tester/studio.py` + `local_tester/capture_studio.py` | **No** | Cards actually render (390/560/760/1280px, light/dark, healthy/crisis), zero console errors |
| `adk web` / `adk run` / `adk eval`, or `run_persona_eval.py --adk-live` | **Yes** (Vertex ADC) | The real Gemini-driven agent end to end |

## 1. Deterministic persona eval (offline, no credentials)

```bash
python3 tests/eval/run_persona_eval.py                    # all personas
python3 tests/eval/run_persona_eval.py --persona compliance_adversarial
python3 tests/eval/run_persona_eval.py --case adv_po_double_click_idempotent
python3 tests/eval/run_persona_eval.py --no-fail          # report only, exit 0
```

Reports: `/tmp/persona_eval_report/report.json` and `report.md`. Exit code 1 if any case fails.

For each case in `tests/eval/personas/*.json` it injects a DB state
(`healthy`, `single_stockout`, `multi_crisis`, `temp_anomaly`; sensor jitter pinned off), routes each turn
(`user` text or `action` click envelope) through the same `userAction` parsing as
`app/app_utils/a2a.py`, calls `app.a2ui_generator.get_scenario_card`, and checks:

- **schema**: `app.a2ui_config.validate_a2ui_messages`
- **expect**: `surface_id_any_of`, `must_contain_text`, `must_not_contain_text`, `components_present`, `max_components`
- **truth**: percentages next to an item name match the SQLite DB; a healthy DB must show no CRITICAL / WARNING / Low-Capacity
- **trace**: a "Purchase Order Confirmed" card must have a `purchase_orders` row; optional `po_rows_min` / `po_rows_max`
  expect keys test persistence and double-click idempotency

Case schema (wrapper object `{persona, cases:[...]}` or a bare list):

```json
{"id": "...", "persona": "...", "state": "healthy|single_stockout|multi_crisis|temp_anomaly",
 "turns": [{"user": "check beans"},
           {"action": {"name": "track_delivery", "context": {"message": "..."}}},
           {"action": {"version": "v0.9", "action": {"name": "...", "context": {}}}}],
 "expect": {"surface_id_any_of": [], "must_contain_text": [], "must_not_contain_text": [],
            "components_present": [], "max_components": 8, "notes": ""}}
```

Python note: the host may lack `a2a`, `a2ui`, `google-adk` (Python 3.14). Missing packages are stubbed only for the
offline run; on Python 3.12 / agy-box (real packages) nothing is stubbed.

## 2. Real ADK agent locally

Prereqs once: `gcloud auth application-default login`, then
`export GOOGLE_CLOUD_PROJECT=<project> GOOGLE_CLOUD_LOCATION=global GOOGLE_GENAI_USE_VERTEXAI=True`.

```bash
adk web app            # dev UI at http://localhost:8000 (pick the agent, chat, inspect tool calls/events)
adk run app            # terminal chat
adk eval app tests/eval/datasets/<set>.json --config_file_path tests/eval/eval_config.yaml
python3 tests/eval/run_persona_eval.py --adk-live        # persona cases through google.adk Runner on app.agent.root_agent
```

`--adk-live` skips with a clear `[SKIP]` message (exit 0) if `google-adk` is not importable or ADC is missing.
LLM output is non-deterministic: use it for smoke/regression on the same persona JSONs, not as a gate.

## 3. Visual capture loop

```bash
python3 local_tester/capture_studio.py            # starts local_tester/studio.py, writes /tmp/studio_shots/<vw>/<state>/<name>.png + index.md
```

Fails loudly on any `pageerror` or `console.error`.
