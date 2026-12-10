# SPDX-License-Identifier: Apache-2.0
"""Atomic COMPONENT LAB fixtures for the A2UI v0.9 Studio.

Every fixture is a schema-valid v0.9 message list (createSurface +
updateComponents + updateDataModel) against the Gemini Enterprise composite
catalog, so atoms can be eyeballed (and screenshotted) in isolation.
"""

from __future__ import annotations

CATALOG_ID = "https://www.gstatic.com/vertexaisearch/a2ui/v0_9/gemini_enterprise_composite_catalog.json"


def _hoist(comps):
    """Allow inline component dicts inside `children` lists; hoist them to flat ids."""
    out = []

    def visit(c):
        ch = c.get("children")
        if isinstance(ch, list):
            ids = []
            for x in ch:
                if isinstance(x, dict):
                    ids.append(x["id"])
                    visit(x)
                else:
                    ids.append(x)
            c = {**c, "children": ids}
        out.append(c)

    for c in comps:
        visit(c)
    seen, uniq = set(), []
    for c in out:  # same id registered twice (inline + explicit) -> keep first
        if c["id"] not in seen:
            seen.add(c["id"])
            uniq.append(c)
    return uniq


def surface(sid, comps, data=None):
    comps = _hoist(comps)
    msgs = [
        {"version": "v0.9", "createSurface": {"surfaceId": sid, "catalogId": CATALOG_ID}},
        {"version": "v0.9", "updateComponents": {"surfaceId": sid, "components": comps}},
    ]
    if data is not None:
        msgs.append({"version": "v0.9", "updateDataModel": {"surfaceId": sid, "path": "/", "value": data}})
    return msgs


def card(children, cid="root"):
    return {"id": cid, "component": "MaterialCard", "appearance": "outlined", "align": "stretch", "children": children}


def col(cid, children, gap="12px"):
    return {"id": cid, "component": "MaterialColumn", "align": "stretch", "style": {"gap": gap}, "children": children}


def row(cid, children, justify="start", gap="12px"):
    return {"id": cid, "component": "MaterialRow", "justify": justify, "align": "center",
            "style": {"gap": gap}, "children": children}


def txt(cid, text, hint="body"):
    return {"id": cid, "component": "MaterialText", "text": text, "usageHint": hint}


def ev(name, prompt, **ctx):
    return {"event": {"name": name, "context": {"prompt": prompt, **ctx}}}


def btn(cid, label, name=None, icon=None, appearance="filled", color="primary", **ctx):
    c = {"id": cid, "component": "MaterialButton", "label": label, "appearance": appearance, "color": color,
         "action": ev(name or cid, f"{label} clicked", **ctx)}
    if icon:
        c["leadingIcon"] = icon
    return c


def title(cid, text, sub=None):
    return [txt(cid, text, "h3")] + ([txt(cid + "_sub", sub, "caption")] if sub else [])


# --------------------------------------------------------------------------- vega specs
VEGA = "https://vega.github.io/schema/vega-lite/v5.json"
INV = [
    {"item": "Oat Milk", "pct": 6.2}, {"item": "Espresso", "pct": 14.7}, {"item": "Dark Roast", "pct": 28.0},
    {"item": "Whole Milk", "pct": 62.0}, {"item": "Cold Brew", "pct": 81.5},
]
COLOR_COND = {"condition": [{"test": "datum.pct<=15", "value": "#f28b82"}, {"test": "datum.pct<=30", "value": "#fdd663"}],
              "value": "#26d07b"}


def vega_bar():
    return {"$schema": VEGA, "data": {"values": INV},
            "mark": {"type": "bar", "cornerRadiusEnd": 4, "tooltip": True},
            "encoding": {"x": {"field": "item", "type": "nominal", "title": None, "sort": None},
                         "y": {"field": "pct", "type": "quantitative", "title": "Level %"},
                         "color": COLOR_COND}}


def vega_threshold():
    return {"$schema": VEGA, "data": {"values": INV},
            "layer": [
                {"mark": {"type": "bar", "cornerRadiusEnd": 4},
                 "encoding": {"x": {"field": "item", "type": "nominal", "sort": None, "title": None},
                              "y": {"field": "pct", "type": "quantitative", "title": "Level %"},
                              "color": COLOR_COND}},
                {"mark": {"type": "text", "dy": -6, "fontSize": 11},
                 "encoding": {"x": {"field": "item", "type": "nominal", "sort": None},
                              "y": {"field": "pct", "type": "quantitative"},
                              "text": {"field": "pct", "type": "quantitative", "format": ".1f"}}},
                {"mark": {"type": "rule", "strokeDash": [4, 4], "color": "#f28b82"},
                 "encoding": {"y": {"datum": 15}}},
                {"mark": {"type": "rule", "strokeDash": [4, 4], "color": "#fdd663"},
                 "encoding": {"y": {"datum": 30}}},
            ]}


def vega_grouped():
    stores = ["#101", "#102", "#103", "#104", "#105"]
    budget = [18500, 22000, 15000, 25000, 17500]
    mtd = [8420, 12650, 6890, 14120, 7940]
    vals = []
    for s, b, m in zip(stores, budget, mtd):
        vals += [{"store": s, "kind": "Budget", "usd": b}, {"store": s, "kind": "MTD spend", "usd": m}]
    return {"$schema": VEGA, "data": {"values": vals},
            "mark": {"type": "bar", "cornerRadiusEnd": 3},
            "encoding": {"x": {"field": "store", "type": "nominal", "title": None},
                         "xOffset": {"field": "kind"},
                         "y": {"field": "usd", "type": "quantitative", "title": "USD"},
                         "color": {"field": "kind", "type": "nominal",
                                   "scale": {"domain": ["Budget", "MTD spend"], "range": ["#7fcfff", "#26d07b"]}}}}


def vega_line():
    vals = [{"hour": h, "kg": round(20 - 1.2 * h, 1)} for h in range(0, 13)]
    return {"$schema": VEGA, "data": {"values": vals},
            "layer": [{"mark": {"type": "line", "point": True, "color": "#7fcfff"},
                       "encoding": {"x": {"field": "hour", "type": "quantitative", "title": "Hours"},
                                    "y": {"field": "kg", "type": "quantitative", "title": "Stock (kg)"}}},
                      {"mark": {"type": "rule", "strokeDash": [4, 4], "color": "#f28b82"},
                       "encoding": {"y": {"datum": 3}}}]}


def vega_area():
    vals = [{"day": f"D{d}", "usd": round(600 + 150 * d + (d % 3) * 80)} for d in range(1, 11)]
    return {"$schema": VEGA, "data": {"values": vals},
            "mark": {"type": "area", "line": True, "color": "#7fcfff", "opacity": 0.35},
            "encoding": {"x": {"field": "day", "type": "ordinal", "title": None, "sort": None},
                         "y": {"field": "usd", "type": "quantitative", "title": "Daily spend"}}}


def vega_hbar():
    vals = [{"store": "Downtown", "hrs": 2.9}, {"store": "SFO T2", "hrs": 7.8}, {"store": "Fin. Dist.", "hrs": 21.0},
            {"store": "Mission", "hrs": 30.5}, {"store": "Union Sq.", "hrs": 18.2}]
    return {"$schema": VEGA, "data": {"values": vals},
            "mark": {"type": "bar", "cornerRadiusEnd": 4, "color": "#7fcfff"},
            "encoding": {"y": {"field": "store", "type": "nominal", "sort": None, "title": None},
                         "x": {"field": "hrs", "type": "quantitative", "title": "Hours to stockout"}}}


def _vega_fixture(sid, label, spec, height=240):
    def build():
        comps = [card(["c"]), col("c", [*title("t", label, "VegaChart.spec bound via {path}"),
                                         {"id": "chart", "component": "VegaChart", "height": height,
                                          "spec": {"path": "/charts/main"}}])]
        return surface(sid, comps, {"charts": {"main": spec}})
    return build


# --------------------------------------------------------------------------- fixtures
def f_spinner():
    comps = [card(["c"]), col("c", [
        *title("t", "MaterialProgressSpinner", "determinate / indeterminate / bound"),
        row("r1", ["s1", "s2", "s3", "s4"], gap="20px"),
        txt("cap", {"path": "/caption"}, "caption"),
        row("r2", ["s5", "lbl5"], gap="16px")])]
    comps += [
        {"id": "s1", "component": "MaterialProgressSpinner", "mode": "determinate", "value": 25, "diameter": 56, "color": "warn", "ariaLabel": "25%"},
        {"id": "s2", "component": "MaterialProgressSpinner", "mode": "determinate", "value": 65, "diameter": 56, "color": "accent", "ariaLabel": "65%"},
        {"id": "s3", "component": "MaterialProgressSpinner", "mode": "determinate", "value": 92, "diameter": 56, "color": "primary", "ariaLabel": "92%"},
        {"id": "s4", "component": "MaterialProgressSpinner", "mode": "indeterminate", "diameter": 40, "color": "primary", "ariaLabel": "loading"},
        {"id": "s5", "component": "MaterialProgressSpinner", "mode": "determinate", "value": {"path": "/budget/pct"}, "diameter": 72, "strokeWidth": 8, "color": "accent", "ariaLabel": "budget"},
        txt("lbl5", "Budget used (bound to /budget/pct)", "body"),
    ]
    return surface("lab-spinner", comps, {"caption": "Spinners: 25 / 65 / 92 / indeterminate", "budget": {"pct": 46}})


def f_progress():
    comps = [card(["c"]), col("c", [
        *title("t", "MaterialProgressBar", "stock levels"),
        "b1", "b2", "b3", "b4", "b5", "b6"])]
    comps += [
        {"id": "b1", "component": "MaterialProgressBar", "mode": "determinate", "value": 6.2, "color": "warn", "ariaLabel": "Oat 6.2%"},
        {"id": "b2", "component": "MaterialProgressBar", "mode": "determinate", "value": 28, "color": "accent", "ariaLabel": "Dark 28%"},
        {"id": "b3", "component": "MaterialProgressBar", "mode": "determinate", "value": 82, "color": "primary", "ariaLabel": "82%"},
        {"id": "b4", "component": "MaterialProgressBar", "mode": "buffer", "value": 40, "bufferValue": 70, "color": "primary", "ariaLabel": "buffer"},
        {"id": "b5", "component": "MaterialProgressBar", "mode": "indeterminate", "color": "primary", "ariaLabel": "loading"},
        {"id": "b6", "component": "MaterialProgressBar", "mode": "determinate", "value": {"path": "/lvl"}, "color": "accent", "ariaLabel": "bound"},
    ]
    return surface("lab-progress", comps, {"lvl": 55})


def f_grid():
    kids = []
    comps = []
    for i, (lbl, val, ic) in enumerate([("Stores", "5", "store"), ("Critical", "3", "warning"), ("MTD spend", "$50.0k", "payments"),
                                        ("Open POs", "2", "receipt_long")]):
        comps += [{"id": f"k{i}", "component": "MaterialCard", "appearance": "outlined", "align": "start",
                   "children": [f"k{i}c"]},
                  col(f"k{i}c", [f"k{i}i", f"k{i}v", f"k{i}l"], gap="2px"),
                  {"id": f"k{i}i", "component": "MaterialIcon", "icon": ic, "color": "primary"},
                  txt(f"k{i}v", val, "h3"), txt(f"k{i}l", lbl, "caption")]
        kids.append(f"k{i}")
    comps = [card(["c"]), col("c", [*title("t", "MaterialGridList", "KPI tiles, 2 cols then 4 cols"),
                                    {"id": "g2", "component": "MaterialGridList", "cols": 2, "rowHeight": "112px", "gutterSize": "8px", "children": kids},
                                    {"id": "g4", "component": "MaterialGridList", "cols": 4, "rowHeight": "112px", "gutterSize": "8px", "children": kids}])] + comps
    # g4 reuses the same tile ids - give it its own copies to keep ids unique per parent semantics
    return surface("lab-grid", comps)


def f_tabs():
    comps = [card(["c"]), col("c", [*title("t", "MaterialTabs / MaterialTab", "activeTab bound to /activeTab"),
                                     {"id": "tabs", "component": "MaterialTabs", "activeTab": {"path": "/activeTab"},
                                      "tabs": [{"label": "Overview", "content": "p1"}, {"label": "Bins", "content": "p2"},
                                               {"label": "Budget", "content": "p3"}]},
                                     txt("echo", "activeTab = ${/activeTab}", "caption"),
                                     {"id": "tabs2", "component": "MaterialTabs", "children": ["tab_a", "tab_b"]}]),
             col("p1", [txt("p1t", "5 stores online, 3 critical bins.", "body")]),
             col("p2", [{"id": "p2b", "component": "MaterialProgressBar", "value": 14.7, "color": "warn", "ariaLabel": "espresso"}, txt("p2t", "Espresso 14.7%", "caption")]),
             col("p3", [txt("p3t", "MTD $50,020 of $98,000 (51%)", "body")]),
             {"id": "tab_a", "component": "MaterialTab", "label": "Alpha", "children": ["ta_t"]}, txt("ta_t", "Alpha content (MaterialTab child form)", "body"),
             {"id": "tab_b", "component": "MaterialTab", "label": "Beta", "children": ["tb_t"]}, txt("tb_t", "Beta content", "body")]
    return surface("lab-tabs", comps, {"activeTab": 0})


def f_table():
    cols = [{"header": "Store", "field": "store"}, {"header": "MTD", "field": "mtd"}, {"header": "Budget", "field": "budget"}, {"header": "Used", "field": "pct"}]
    rows = [{"store": "#101 Downtown", "mtd": "$8,420", "budget": "$18,500", "pct": "45.5%"},
            {"store": "#102 SFO T2", "mtd": "$12,650", "budget": "$22,000", "pct": "57.5%"},
            {"store": "#103 Fin. District", "mtd": "$6,890", "budget": "$15,000", "pct": "45.9%"}]
    comps = [card(["c"]), col("c", [*title("t", "MaterialTable", "literal rows + path-bound rows"),
                                     {"id": "tb1", "component": "MaterialTable", "columns": cols, "rows": rows, "caption": "Literal rows"},
                                     {"id": "tb2", "component": "MaterialTable", "columns": cols, "rows": {"path": "/rows"}, "caption": "Bound to /rows"}])]
    return surface("lab-table", comps, {"rows": rows + [{"store": "#104 Mission", "mtd": "$14,120", "budget": "$25,000", "pct": "56.5%"}]})


def f_inputs():
    comps = [card(["c"]), col("c", [
        *title("t", "Select / Slider / SlideToggle / Chips", "reactive two-way bound to the data model"),
        "sel", "sl", "sl_echo", "tg", "chips", "echo",
        btn("go", "Submit order", "submit_order", "send", store="${/store}", qty={"path": "/qty"}, rush={"path": "/rush"}, size={"path": "/size"})]),
        {"id": "sel", "component": "MaterialSelect", "label": "Store", "value": {"path": "/store"},
         "options": [{"label": "#101 Downtown", "value": "downtown-flagship"}, {"label": "#102 SFO T2", "value": "airport-express"}, {"label": "#103 Fin. District", "value": "financial-district"}]},
        {"id": "sl", "component": "MaterialSlider", "value": {"path": "/qty"}, "min": 5, "max": 60, "step": 5, "color": "primary", "ariaLabel": "Quantity"},
        txt("sl_echo", "Quantity: ${/qty} L", "body"),
        {"id": "tg", "component": "MaterialSlideToggle", "label": "Rush delivery (2h)", "checked": {"path": "/rush"}, "color": "primary"},
        {"id": "chips", "component": "MaterialChips", "value": {"path": "/size"},
         "options": [{"label": "Small", "value": "S"}, {"label": "Medium", "value": "M"}, {"label": "Large", "value": "L"}]},
        txt("echo", "store=${/store} qty=${/qty} rush=${/rush} size=${/size}", "caption")]
    return surface("lab-inputs", comps, {"store": "downtown-flagship", "qty": 15, "rush": True, "size": "M"})


def f_stepper():
    comps = [card(["c"]), col("c", [*title("t", "Stepper", "delivery lifecycle"),
                                     {"id": "st", "component": "Stepper", "steps": [
                                         {"title": "PO submitted", "helpText": "08:02", "status": "completed"},
                                         {"title": "Supplier confirmed", "helpText": "08:10", "status": "completed"},
                                         {"title": "In transit", "helpText": "Driver 15 min away", "status": "in_progress"},
                                         {"title": "Delivered", "helpText": "ETA 09:10", "status": "pending"},
                                         {"title": "QA check", "status": "error", "helpText": "Temp out of range"}]}])]
    return surface("lab-stepper", comps)


def f_expansion():
    comps = [card(["c"]), col("c", [*title("t", "MaterialExpansionPanel"), "e1", "e2", "e3"]),
             {"id": "e1", "component": "MaterialExpansionPanel", "title": "Downtown Flagship", "description": "2 critical bins", "expanded": True, "children": ["e1t"]},
             txt("e1t", "Oat milk 6.2% · Espresso 14.7% — expedite PO recommended.", "body"),
             {"id": "e2", "component": "MaterialExpansionPanel", "title": "SFO Terminal 2", "description": "1 critical bin", "expanded": False, "children": ["e2t"]},
             txt("e2t", "Dark roast 14.1% — 2.3h to stockout.", "body"),
             {"id": "e3", "component": "MaterialExpansionPanel", "title": "Mission Roastery", "description": "Healthy", "expanded": {"path": "/open3"}, "children": ["e3t"]},
             txt("e3t", "All bins above 55%.", "body")]
    return surface("lab-expansion", comps, {"open3": False})


def f_canvas():
    comps = [
        {"id": "root", "component": "Canvas", "cardTitle": "Fleet Command Center", "cardDescription": "Open for 5-store telemetry, budget and PO log",
         "cardIcon": "dashboard", "autoOpen": True, "children": ["panel"]},
        col("panel", [txt("pt", "Fleet Command Center", "h2"),
                      {"id": "ptabs", "component": "MaterialTabs", "activeTab": {"path": "/tab"},
                       "tabs": [{"label": "Inventory", "content": "pt_inv"}, {"label": "Budget", "content": "pt_bud"}]},
                      ]),
        col("pt_inv", [{"id": "pv", "component": "VegaChart", "height": 220, "spec": {"path": "/chart"}}]),
        col("pt_bud", [{"id": "ptable", "component": "MaterialTable", "columns": [{"header": "Store", "field": "s"}, {"header": "Used", "field": "u"}],
                        "rows": [{"s": "#101", "u": "45.5%"}, {"s": "#102", "u": "57.5%"}, {"s": "#103", "u": "45.9%"}]}]),
    ]
    return surface("lab-canvas", comps, {"tab": 0, "chart": vega_threshold()})


IFRAME_HTML = ("<!DOCTYPE html><html><head><meta charset='utf-8'><style>body{font-family:system-ui;margin:0;padding:14px;"
               "background:#1e1f20;color:#e3e3e3}button{background:#7fcfff;border:0;border-radius:18px;padding:8px 16px;"
               "font-weight:600;cursor:pointer}.k{font-size:28px;font-weight:600;color:#26d07b}</style></head><body>"
               "<div>Live iframe (sandboxed srcdoc)</div><div class='k'>5 stores · 3 critical</div>"
               "<button onclick=\"parent.postMessage({type:'a2ui_action',action:'iframe_clicked',data:{store:'101'}},'*')\">"
               "Reorder Downtown</button></body></html>")


def f_iframe():
    comps = [card(["c"]), col("c", [*title("t", "IFrameSrcdoc", "sandboxed; postMessage -> a2ui action"),
                                     {"id": "fr", "component": "IFrameSrcdoc", "title": "Mini dashboard", "height": 170, "htmlContent": IFRAME_HTML}])]
    return surface("lab-iframe", comps)


def f_badge_menu_button():
    comps = [card(["c"]), col("c", [
        *title("t", "MaterialBadge / MaterialMenu / MaterialButton"),
        "bdg_row", "menu_row", "btn_row1", "btn_row2"]),
        row("bdg_row", ["bd1", "bd2", "bd3"], gap="24px"),
        {"id": "bd1", "component": "MaterialBadge", "text": "3", "color": "warn", "children": ["bd1i"]}, {"id": "bd1i", "component": "MaterialIcon", "icon": "notifications_active", "color": "warn"},
        {"id": "bd2", "component": "MaterialBadge", "text": "12", "color": "primary", "size": "large", "children": ["bd2i"]}, {"id": "bd2i", "component": "MaterialIcon", "icon": "shopping_cart"},
        {"id": "bd3", "component": "MaterialBadge", "text": "OK", "color": "accent", "size": "small", "children": ["bd3i"]}, {"id": "bd3i", "component": "MaterialIcon", "icon": "check_circle", "color": "accent"},
        row("menu_row", ["mn1", "mn2"]),
        {"id": "mn1", "component": "MaterialMenu", "label": "Choose store", "icon": "store",
         "options": [{"label": "#101 Downtown", "value": "101"}, {"label": "#102 SFO T2", "value": "102"}, {"label": "#103 Fin. District", "value": "103"}],
         "action": ev("pick_store", "Selected store from menu")},
        {"id": "mn2", "component": "MaterialMenu", "label": "", "icon": "more_vert", "options": [{"label": "Export", "value": "export"}, {"label": "Share", "value": "share"}],
         "action": ev("overflow", "Overflow action")},
        row("btn_row1", ["bt1", "bt2", "bt3", "bt4", "bt5"]),
        btn("bt1", "Filled", icon="shopping_cart"), btn("bt2", "Outlined", appearance="outlined", icon="analytics"),
        btn("bt3", "Tonal", appearance="tonal", icon="local_shipping"), btn("bt4", "Elevated", appearance="elevated"),
        btn("bt5", "Text", appearance="text"),
        row("btn_row2", ["bw1", "bw2", "bw3"]),
        btn("bw1", "Warn", appearance="filled", color="warn", icon="warning"),
        btn("bw2", "Accent", appearance="outlined", color="accent", icon="check_circle"),
        {"id": "bw3", "component": "MaterialButton", "label": "Disabled", "appearance": "filled", "disabled": True},
    ]
    return surface("lab-badge-menu-button", comps)


def f_text():
    hints = ["h1", "h2", "h3", "h4", "h5", "subtitle1", "subtitle2", "body", "body1", "body2", "caption"]
    comps = [card(["c"]), col("c", [*title("t", "MaterialText / Icon / Divider"), *[f"x_{h}" for h in hints], "dv", "icons"]),
             {"id": "dv", "component": "MaterialDivider"},
             row("icons", [f"ic{i}" for i in range(8)], gap="10px")]
    comps += [txt(f"x_{h}", f"usageHint={h} · Cymbal Coffee Roasters", h) for h in hints]
    names = ["warning", "notifications_active", "shopping_cart", "analytics", "local_shipping", "thermostat", "dashboard", "check_circle"]
    comps += [{"id": f"ic{i}", "component": "MaterialIcon", "icon": n, "color": ["warn", "primary", "accent"][i % 3]} for i, n in enumerate(names)]
    return surface("lab-text", comps)


FIXTURES = {
    "spinner": {"label": "MaterialProgressSpinner", "build": f_spinner},
    "progress_bar": {"label": "MaterialProgressBar", "build": f_progress},
    "grid_list": {"label": "MaterialGridList", "build": f_grid},
    "tabs": {"label": "MaterialTabs / Tab", "build": f_tabs},
    "table": {"label": "MaterialTable", "build": f_table},
    "inputs": {"label": "Select / Slider / SlideToggle / Chips", "build": f_inputs},
    "stepper": {"label": "Stepper", "build": f_stepper},
    "expansion_panel": {"label": "MaterialExpansionPanel", "build": f_expansion},
    "vega_bar": {"label": "VegaChart · bar", "build": _vega_fixture("lab-vega-bar", "Bar with conditional colour", vega_bar())},
    "vega_threshold": {"label": "VegaChart · bar + thresholds + labels", "build": _vega_fixture("lab-vega-thr", "Thresholds + value labels", vega_threshold())},
    "vega_grouped": {"label": "VegaChart · grouped bar", "build": _vega_fixture("lab-vega-grp", "Budget vs MTD spend", vega_grouped())},
    "vega_hbar": {"label": "VegaChart · horizontal bar", "build": _vega_fixture("lab-vega-hbar", "Hours to stockout", vega_hbar())},
    "vega_line": {"label": "VegaChart · line + rule", "build": _vega_fixture("lab-vega-line", "Depletion forecast", vega_line())},
    "vega_area": {"label": "VegaChart · area", "build": _vega_fixture("lab-vega-area", "Daily spend", vega_area())},
    "canvas": {"label": "Canvas side drawer", "build": f_canvas},
    "iframe": {"label": "IFrameSrcdoc", "build": f_iframe},
    "badge_menu_button": {"label": "MaterialBadge / Menu / Button", "build": f_badge_menu_button},
    "text": {"label": "MaterialText / Icon / Divider", "build": f_text},
}
