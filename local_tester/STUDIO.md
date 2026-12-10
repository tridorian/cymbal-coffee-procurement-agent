# A2UI v0.9 Component Studio

Zero-deploy visual loop for the Cymbal Coffee A2UI cards (Gemini Enterprise composite catalog, v0.9).

```bash
python3 local_tester/studio.py --port 8010      # stdlib only, Python 3.12-3.14, no google-adk needed
open http://127.0.0.1:8010/
```

`app/a2ui_generator.py`, `app/a2ui_*.py` and `app/database.py` are re-imported from disk on **every request**:
edit a card builder, press **Reload** (or tick *live*), and the card re-renders. Missing `a2a` / `a2ui`
SDKs are stubbed automatically; validation uses `jsonschema` against
`app/schemas/gemini_enterprise_composite_catalog.json` (+ a structural lint: root, child refs, tab content ids,
badge children, string-only table rows, Canvas-must-be-root).

## URL contract (drives state; ideal for Playwright loops)

| param | values |
|---|---|
| `surface` | card id (`fleet_inventory`, `budget_spend`, ... auto-discovered `build_*_card` fns), `lab:<atom>`, `example:<name>` |
| `state` | `healthy` · `single_stockout` · `multi_crisis` · `temp_anomaly` (deterministic DB injection) |
| `theme` | `dark` (default, `#131314`) · `light` |
| `vw` | `390` · `560` · `760` · `1280` or any px 280-2000 |
| `chrome` | `0` hides the sidebar/inspector (screenshot mode) |
| `vega` | `offline` (default, built-in SVG Vega-Lite renderer) · `cdn` (vega-embed from jsDelivr, falls back offline) |
| `canvas` | `open` / `closed` overrides Canvas `autoOpen` |
| `tab` | inspector tab: `json` `data` `validation` `actions` `warnings` |

Stable DOM hooks: `#render-root` (the framed viewport — screenshot this), `[data-surface=<surfaceId>]`,
`#render-root[data-component-lab=<atom>]`, `body[data-ready=1]` once painted, and `window.__studio`
(`{errors, warnings, validation, actions, surface}`). `GET /api/manifest` lists every surface / lab atom / state / viewport;
`GET /api/render?surface=&state=` returns the raw messages + validation; `GET /api/validate_all?state=` validates everything.

## Component lab atoms

`lab:spinner` `lab:progress_bar` `lab:grid_list` `lab:tabs` `lab:table` `lab:inputs` (Select/Slider/SlideToggle/Chips)
`lab:stepper` `lab:expansion_panel` `lab:vega_bar|vega_threshold|vega_grouped|vega_hbar|vega_line|vega_area`
`lab:canvas` `lab:iframe` `lab:badge_menu_button` `lab:text`. Fixtures live in `local_tester/lab_fixtures.py`.

## Action inspector

Clicking any button / chip / menu item / toggle logs the `{"version":"v0.9","action":{"name","context"}}` client
envelope (context `{path}` bindings resolved from the live data model) in the **Actions** tab and routes
`context.prompt` through `get_scenario_card` so you can open the follow-up card.

Files: `studio.py` (server) · `index.html` (shell + Material 3 CSS) · `js/a2ui_renderer.js` · `js/vega_svg.js`
(offline Vega-Lite) · `js/icons.js` (offline Material icons) · `js/studio_app.js` · `lab_fixtures.py` · `examples/` (official GE v0.9 samples).
