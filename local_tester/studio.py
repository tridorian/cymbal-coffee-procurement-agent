#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""A2UI v0.9 Component Studio server (zero deploy, stdlib only).

    python3 local_tester/studio.py --port 8010
    open http://localhost:8010/?surface=fleet_inventory&state=multi_crisis&theme=dark&vw=390

* Imports app/a2ui_generator.py (+ app/a2ui_cockpit.py when present) and
  app/database.py straight from disk on EVERY request (hot reload) - edit a
  card builder, hit refresh / the Reload button, see the result. No google-adk,
  no a2a / a2ui SDK needed: missing packages are replaced with stubs.
* DB state injector: healthy | single_stockout | multi_crisis | temp_anomaly
  (deterministic, jitter disabled) against a throw-away SQLite file.
* Validates every surface against app/schemas/gemini_enterprise_composite_catalog.json
  (via app.a2ui_config.validate_a2ui_messages when importable) plus a structural lint.

URL contract (drives the browser UI, handy for Playwright loops):
  ?surface=<id>|lab:<name>|example:<name>  &state=<state>  &theme=dark|light
  &vw=390|560|760|1280|<px>  &chrome=0|1  &vega=offline|cdn  &canvas=open|closed
"""

from __future__ import annotations

import argparse
import importlib
import importlib.abc
import importlib.machinery
import inspect
import json
import os
import pathlib
import sqlite3
import sys
import threading
import traceback
import types
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from unittest.mock import MagicMock
from urllib.parse import parse_qs, urlparse

HERE = pathlib.Path(__file__).resolve().parent
REPO = HERE.parent
APP_DIR = REPO / "app"
CATALOG_PATH = APP_DIR / "schemas" / "gemini_enterprise_composite_catalog.json"
EXAMPLES_DIR = HERE / "examples"
DB_FILE = os.environ.get("STUDIO_DB", "/tmp/cymbal_studio.db")

STATES = ["healthy", "single_stockout", "multi_crisis", "temp_anomaly"]

# Preferred order + labels for generator cards. Anything else named build_*
# (zero required args) is auto-discovered and appended.
CARD_ORDER = [
    ("exec_morning_brief", "Executive morning brief"),
    ("fleet_inventory", "Fleet inventory alert"),
    ("visual_chart", "Visual chart (VegaChart)"),
    ("consumption_analysis", "Consumption analysis"),
    ("budget_spend", "Budget vs MTD spend"),
    ("store_onboarding", "Store onboarding"),
    ("supplier_sla", "Supplier SLA & margin"),
    ("preventive_maintenance", "Preventive maintenance"),
    ("subscription_churn", "Subscription churn risk"),
    ("reorder_form", "Reorder form"),
    ("po_confirmation", "PO confirmation"),
    ("delivery_tracking", "Delivery tracking"),
    ("equipment_diagnostic", "Equipment diagnostic"),
    ("notification_confirmed", "Notification confirmed"),
    ("fleet_cockpit", "Fleet canvas cockpit"),
    ("hybrid_menu", "Hybrid menu"),
]
CARD_ALIASES = {
    "fleet_cockpit": ["cockpit", "fleet_canvas", "fleet_canvas_cockpit", "fleet_command_center", "command_center"],
    "hybrid_menu": ["hybrid", "hybrid_ui", "menu", "hybrid_launcher", "launcher"],
    "budget_spend": ["budget", "spend_vs_budget", "budget_vs_spend"],
    "reorder_form": ["reorder", "custom_order", "order_form"],
    "exec_morning_brief": ["morning_brief", "brief"],
    "store_onboarding": ["onboarding", "provisioning"],
    "supplier_sla": ["sla", "suppliers"],
    "preventive_maintenance": ["maintenance", "equipment_maintenance"],
    "subscription_churn": ["churn", "subscriptions"],
}

_lock = threading.RLock()


# --------------------------------------------------------------------------- #
# Stubs for missing SDKs (a2a / a2ui / google.adk) so app.a2ui_config imports.
# --------------------------------------------------------------------------- #
class _StubFinder(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    ROOTS = ("a2a", "a2ui")

    def find_spec(self, name, path=None, target=None):
        if name.split(".")[0] in self.ROOTS:
            return importlib.machinery.ModuleSpec(name, self, is_package=True)
        return None

    def create_module(self, spec):
        m = MagicMock(name=spec.name)
        m.__path__ = []
        m.__name__ = spec.name
        m.__spec__ = spec
        return m

    def exec_module(self, module):
        return None


def _install_stubs() -> list[str]:
    stubbed = []
    for root in _StubFinder.ROOTS:
        try:
            importlib.import_module(root)
        except Exception:
            stubbed.append(root)
    if stubbed and not any(isinstance(f, _StubFinder) for f in sys.meta_path):
        sys.meta_path.append(_StubFinder())
    for key in [k for k in sys.modules if k.split(".")[0] in stubbed]:
        del sys.modules[key]
    return stubbed


STUBBED = _install_stubs()


# --------------------------------------------------------------------------- #
# Hot-reloading import of the app package (without running app/__init__.py)
# --------------------------------------------------------------------------- #
def _ensure_app_pkg() -> None:
    pkg = sys.modules.get("app")
    if pkg is None or (getattr(pkg, "__studio_stub__", False) is False and not hasattr(pkg, "__path__")):
        pkg = types.ModuleType("app")
        pkg.__path__ = [str(APP_DIR)]
        pkg.__studio_stub__ = True
        sys.modules["app"] = pkg


_config_mtime = {"t": None}


def load_app() -> dict[str, types.ModuleType]:
    """(Re)import app.database + generator modules fresh from disk."""
    os.environ["DATABASE_PATH"] = DB_FILE
    _ensure_app_pkg()
    cfg_file = APP_DIR / "a2ui_config.py"
    cfg_t = cfg_file.stat().st_mtime if cfg_file.exists() else None
    keep_config = "app.a2ui_config" in sys.modules and _config_mtime["t"] == cfg_t
    for name in list(sys.modules):
        if name.startswith("app.") and not (keep_config and name == "app.a2ui_config"):
            if name.startswith("app.schemas"):
                continue
            del sys.modules[name]
    importlib.invalidate_caches()
    mods: dict[str, types.ModuleType] = {}
    mods["database"] = importlib.import_module("app.database")
    # Deterministic telemetry: no random jitter between renders.
    mods["database"].randomize_telemetry_jitter = lambda: None
    mods["database"].DB_PATH = DB_FILE
    try:
        mods["config"] = importlib.import_module("app.a2ui_config")
        _config_mtime["t"] = cfg_t
    except Exception as exc:
        mods["config_error"] = exc  # type: ignore[assignment]
    mods["generator"] = importlib.import_module("app.a2ui_generator")
    for extra in sorted(APP_DIR.glob("a2ui_*.py")):
        modname = extra.stem
        if modname in ("a2ui_generator", "a2ui_config"):
            continue
        try:
            mods[modname] = importlib.import_module(f"app.{modname}")
        except Exception as exc:
            mods[f"{modname}__error"] = exc  # type: ignore[assignment]
    return mods


# --------------------------------------------------------------------------- #
# Deterministic DB state injection
# --------------------------------------------------------------------------- #
def _status_for(level: float) -> str:
    return "CRITICAL" if level <= 15 else "WARNING" if level <= 30 else "OPTIMAL"


def apply_state(db, state: str) -> None:
    """Reset the studio DB to a deterministic baseline, then apply `state`."""
    if state not in STATES:
        state = "healthy"
    if os.path.exists(DB_FILE):
        try:
            os.remove(DB_FILE)
        except OSError:
            pass
    db.DB_PATH = DB_FILE
    db.init_db()
    conn = sqlite3.connect(DB_FILE)
    try:
        rows = conn.execute(
            "SELECT store_id,item_key,max_capacity_kg FROM inventory_items ORDER BY store_id,item_key"
        ).fetchall()
        # Healthy baseline: 55..92 %, stable pseudo-random per (store, item).
        for store_id, item_key, cap in rows:
            seed = sum(ord(c) for c in store_id + item_key)
            level = 55.0 + (seed * 7) % 37
            conn.execute(
                "UPDATE inventory_items SET level_percent=?, current_weight_kg=?, status='OPTIMAL' "
                "WHERE store_id=? AND item_key=?",
                (level, round(level / 100 * cap, 1), store_id, item_key),
            )

        def setlvl(store_id, item_key, level):
            cap = conn.execute(
                "SELECT max_capacity_kg FROM inventory_items WHERE store_id=? AND item_key=?",
                (store_id, item_key),
            ).fetchone()
            if cap:
                conn.execute(
                    "UPDATE inventory_items SET level_percent=?, current_weight_kg=?, status=? "
                    "WHERE store_id=? AND item_key=?",
                    (level, round(level / 100 * cap[0], 1), _status_for(level), store_id, item_key),
                )

        def settemp(store_id, item_key, temp):
            conn.execute(
                "UPDATE inventory_items SET temp_celsius=? WHERE store_id=? AND item_key=?",
                (temp, store_id, item_key),
            )

        if state == "single_stockout":
            setlvl("downtown-flagship", "oat-milk", 6.2)
        elif state == "multi_crisis":
            setlvl("downtown-flagship", "oat-milk", 6.2)
            setlvl("downtown-flagship", "espresso-blend", 14.7)
            setlvl("airport-express", "dark-roast-beans", 14.1)
            setlvl("union-square", "whole-milk", 12.4)
            setlvl("mission-roastery", "cold-brew-concentrate", 24.0)
        elif state == "temp_anomaly":
            settemp("downtown-flagship", "oat-milk", 8.4)
            settemp("airport-express", "cold-brew-concentrate", 7.1)
            settemp("financial-district", "whole-milk", 6.6)
        # Store-level status roll-up
        for (sid,) in conn.execute("SELECT store_id FROM stores").fetchall():
            sts = [r[0] for r in conn.execute("SELECT status FROM inventory_items WHERE store_id=?", (sid,))]
            overall = "CRITICAL" if "CRITICAL" in sts else "WARNING" if "WARNING" in sts else "OPTIMAL"
            conn.execute("UPDATE stores SET status=? WHERE store_id=?", (overall, sid))
        conn.commit()
    finally:
        conn.close()
    try:
        tel = sys.modules.get("app.tools.telemetry")
        if tel and hasattr(tel, "SIMULATION_STATE"):
            tel.SIMULATION_STATE["auto_wake"] = False
            tel.SIMULATION_STATE["is_active"] = False
    except Exception:
        pass


# --------------------------------------------------------------------------- #
# Surface registry
# --------------------------------------------------------------------------- #
def _candidate_fn_names(sid: str) -> list[str]:
    names = [sid, *CARD_ALIASES.get(sid, [])]
    out = []
    for n in names:
        out += [f"build_{n}_card", f"build_{n}", f"build_{n}_surface", f"{n}_card"]
    return out


def _zero_arg(fn) -> bool:
    try:
        sig = inspect.signature(fn)
    except (TypeError, ValueError):
        return False
    return all(
        p.default is not inspect.Parameter.empty or p.kind in (p.VAR_POSITIONAL, p.VAR_KEYWORD)
        for p in sig.parameters.values()
    )


def discover_cards(mods) -> list[dict]:
    """Return [{id,label,fn,module}] for every renderable card builder."""
    searched = [m for k, m in mods.items() if isinstance(m, types.ModuleType) and k not in ("database", "config")]
    found: dict[str, dict] = {}
    used_fns: set = set()
    for sid, label in CARD_ORDER:
        for mod in searched:
            hit = next((n for n in _candidate_fn_names(sid) if callable(getattr(mod, n, None))), None)
            if hit and _zero_arg(getattr(mod, hit)):
                found[sid] = {"id": sid, "label": label, "fn": hit, "module": mod.__name__, "kind": "card"}
                used_fns.add((mod.__name__, hit))
                break
    for mod in searched:
        for name, fn in inspect.getmembers(mod, inspect.isfunction):
            if not name.startswith("build_") or fn.__module__ != mod.__name__:
                continue
            if not name.endswith(("_card", "_surface", "_cockpit", "_menu")):
                continue
            if (mod.__name__, name) in used_fns or not _zero_arg(fn):
                continue
            sid = name[len("build_"):]
            for suf in ("_card", "_surface"):
                if sid.endswith(suf):
                    sid = sid[: -len(suf)]
            if sid in found or sid in ("v09_surface", "surface"):
                continue
            found[sid] = {
                "id": sid, "label": sid.replace("_", " ").capitalize(), "fn": name,
                "module": mod.__name__, "kind": "card",
            }
    return list(found.values())


def list_examples() -> list[dict]:
    out = []
    if EXAMPLES_DIR.is_dir():
        for p in sorted(EXAMPLES_DIR.glob("*.json")):
            out.append({"id": f"example:{p.stem}", "label": p.stem.replace("_", " "), "kind": "example"})
    return out


def lab_index() -> list[dict]:
    import lab_fixtures

    importlib.reload(lab_fixtures)
    return [{"id": f"lab:{k}", "label": v["label"], "kind": "lab", "group": v.get("group", "atoms")}
            for k, v in lab_fixtures.FIXTURES.items()]


def get_messages(surface: str, state: str, mods, *, theme: str = "dark") -> tuple[list[dict], dict]:
    """Return (messages, meta) for a surface id."""
    if surface.startswith("lab:"):
        import lab_fixtures

        importlib.reload(lab_fixtures)
        fx = lab_fixtures.FIXTURES.get(surface[4:])
        if not fx:
            raise KeyError(f"unknown lab fixture {surface}")
        return fx["build"](), {"source": "local_tester/lab_fixtures.py", "kind": "lab"}
    if surface.startswith("example:"):
        p = EXAMPLES_DIR / f"{surface[8:]}.json"
        if not p.exists():
            raise KeyError(f"unknown example {surface}")
        return json.loads(p.read_text()), {"source": str(p.relative_to(REPO)), "kind": "example"}
    for card in discover_cards(mods):
        if card["id"] == surface:
            apply_state(mods["database"], state)
            if hasattr(mods["database"], "set_ui_pref"):
                mods["database"].set_ui_pref("theme_mode", "light" if theme == "light" else "dark")
            fn = getattr(sys.modules[card["module"]], card["fn"])
            return fn(), {"source": f"{card['module']}.{card['fn']}", "kind": "card"}
    raise KeyError(f"unknown surface {surface}")


# --------------------------------------------------------------------------- #
# Validation
# --------------------------------------------------------------------------- #
_catalog_cache: dict = {}


def _catalog() -> dict:
    if not _catalog_cache:
        _catalog_cache.update(json.loads(CATALOG_PATH.read_text()))
    return _catalog_cache


CHILD_KEYS = ("children", "child", "content", "trigger")


def structural_lint(messages: list[dict]) -> list[str]:
    problems: list[str] = []
    cat = set(_catalog().get("components", {}).keys())
    surfaces: dict[str, dict] = {}
    for m in messages:
        uc = m.get("updateComponents")
        if uc:
            surfaces.setdefault(uc["surfaceId"], {"components": {}})
            for c in uc.get("components", []):
                if c["id"] in surfaces[uc["surfaceId"]]["components"]:
                    problems.append(f"duplicate component id '{c['id']}'")
                surfaces[uc["surfaceId"]]["components"][c["id"]] = c
    if not any("createSurface" in m for m in messages):
        problems.append("missing createSurface message")
    for sid, s in surfaces.items():
        comps = s["components"]
        if "root" not in comps:
            problems.append(f"[{sid}] no component with id 'root'")
        for cid, c in comps.items():
            if c.get("component") not in cat:
                problems.append(f"[{cid}] component '{c.get('component')}' not in composite catalog")
            refs: list[str] = []
            ch = c.get("children")
            if isinstance(ch, list):
                refs += [x for x in ch if isinstance(x, str)]
            elif isinstance(ch, dict) and "componentId" in ch:
                refs.append(ch["componentId"])
            if isinstance(c.get("child"), str):
                refs.append(c["child"])
            for t in c.get("tabs", []) if isinstance(c.get("tabs"), list) else []:
                if isinstance(t, dict) and isinstance(t.get("content"), str):
                    refs.append(t["content"])
            for st in c.get("steps", []) if isinstance(c.get("steps"), list) else []:
                if isinstance(st, dict) and isinstance(st.get("child"), str):
                    refs.append(st["child"])
            for r in refs:
                if r not in comps:
                    problems.append(f"[{cid}] references missing component '{r}'")
            if c.get("component") == "MaterialBadge" and not c.get("children"):
                problems.append(f"[{cid}] MaterialBadge requires children (icon id)")
            if c.get("component") == "MaterialTable" and isinstance(c.get("rows"), list):
                for r in c["rows"]:
                    if any(not isinstance(v, str) for v in r.values()):
                        problems.append(f"[{cid}] MaterialTable row values must be strings")
                        break
            if c.get("component") == "Canvas" and cid != "root":
                problems.append(f"[{cid}] Canvas must be the root")
    return problems


_validator_cache: dict = {}


def _component_validator():
    """jsonschema validator over the vendored composite catalog (offline)."""
    if "v" not in _validator_cache:
        from jsonschema import Draft202012Validator
        from referencing import Registry, Resource

        cat = _catalog()
        common = json.loads((APP_DIR / "schemas" / "common_types.json").read_text())
        cid = cat.get("catalogId") or "https://www.gstatic.com/vertexaisearch/a2ui/v0_9/gemini_enterprise_composite_catalog.json"
        reg = Registry()
        for uri in {cid, cat.get("$id", cid), "https://a2ui.org/specification/v0_9/catalog.json"}:
            reg = reg.with_resource(uri, Resource.from_contents(cat))
        reg = reg.with_resource("https://a2ui.org/specification/v0_9/common_types.json", Resource.from_contents(common))
        base = cat.get("$id", cid)
        _validator_cache["v"] = (Draft202012Validator, reg, base)
    return _validator_cache["v"]


def schema_errors(messages: list[dict]) -> list[str]:
    cls, reg, base = _component_validator()
    errs: list[str] = []
    comps = _catalog().get("components", {})
    for m in messages:
        if m.get("version") != "v0.9":
            errs.append(f"message missing version v0.9: {list(m)[:3]}")
        for c in (m.get("updateComponents") or {}).get("components", []):
            name = c.get("component")
            if name not in comps:
                continue  # reported by lint
            v = cls({"$ref": f"{base}#/components/{name}"}, registry=reg)
            for e in sorted(v.iter_errors(c), key=lambda e: list(e.path)):
                loc = "/".join(str(p) for p in e.path) or "(component)"
                errs.append(f"[{c.get('id')}:{name}] {loc}: {e.message[:200]}")
    return errs


def validate(messages: list[dict], mods) -> dict:
    result = {"schema": "skipped", "schema_errors": [], "lint": [], "ok": False,
              "engine": "studio jsonschema vs app/schemas/gemini_enterprise_composite_catalog.json"}
    result["lint"] = structural_lint(messages)
    try:
        errs = schema_errors(messages)
        result["schema"] = "fail" if errs else "pass"
        result["schema_errors"] = errs[:25]
    except Exception as exc:
        result["schema"] = "skipped"
        result["engine"] += f" (unavailable: {type(exc).__name__}: {exc})"
    # Real SDK present (CI / agy-box): also run the app's own validator.
    cfg = mods.get("config")
    if cfg and not STUBBED and hasattr(cfg, "validate_a2ui_messages"):
        try:
            cfg.validate_a2ui_messages(messages)
            result["app_validator"] = "pass"
        except Exception as exc:
            result["app_validator"] = "fail"
            result["schema_errors"] += [f"app.a2ui_config: {ln}" for ln in str(exc).splitlines()[:6] if ln.strip()]
            result["schema"] = "fail"
    result["ok"] = result["schema"] == "pass" and not result["lint"]
    return result


# --------------------------------------------------------------------------- #
# HTTP
# --------------------------------------------------------------------------- #
def api_surfaces(mods) -> dict:
    cards = [{k: v for k, v in c.items() if k not in ("fn", "module")} | {"source": f"{c['module']}.{c['fn']}"}
             for c in discover_cards(mods)]
    errs = {k: f"{type(v).__name__}: {v}" for k, v in mods.items() if isinstance(v, BaseException)}
    return {
        "cards": cards,
        "lab": lab_index(),
        "examples": list_examples(),
        "states": STATES,
        "viewports": [390, 560, 760, 1280],
        "stubbed_sdks": STUBBED,
        "import_errors": errs,
    }


def api_render(q) -> dict:
    surface = q.get("surface", ["fleet_inventory"])[0]
    state = q.get("state", ["healthy"])[0]
    theme = q.get("theme", ["dark"])[0]
    with _lock:
        mods = load_app()
        try:
            messages, meta = get_messages(surface, state, mods, theme=theme)
        except Exception as exc:
            return {"ok": False, "surface": surface, "state": state, "error": f"{type(exc).__name__}: {exc}",
                    "trace": traceback.format_exc()[-1800:], "messages": []}
        val = validate(messages, mods)
    sid = next((m["createSurface"]["surfaceId"] for m in messages if "createSurface" in m), surface)
    return {"ok": True, "surface": surface, "surface_id": sid, "state": state, "messages": messages,
            "validation": val, "meta": meta}


def api_validate_all(q) -> dict:
    state = q.get("state", ["healthy"])[0]
    out: dict = {}
    with _lock:
        mods = load_app()
        s = api_surfaces(mods)
        for item in s["cards"] + s["lab"] + s["examples"]:
            try:
                msgs, _ = get_messages(item["id"], state, mods)
                v = validate(msgs, mods)
                out[item["id"]] = {"ok": v["ok"], "schema": v["schema"], "schema_errors": v["schema_errors"][:2],
                                   "lint": v["lint"][:2]}
            except Exception as exc:
                out[item["id"]] = {"ok": False, "error": f"{type(exc).__name__}: {exc}"}
    return out


def api_action(body: dict) -> dict:
    env = body.get("envelope") or {}
    state = body.get("state", "healthy")
    out: dict = {"received": env, "valid_envelope": bool(
        env.get("version") == "v0.9" and isinstance(env.get("action"), dict) and env["action"].get("name")
    )}
    ctx = (env.get("action") or {}).get("context") or {}
    text = ctx.get("prompt") or ctx.get("message") or ""
    with _lock:
        try:
            mods = load_app()
            apply_state(mods["database"], state)
            gen = mods["generator"]
            if text and hasattr(gen, "get_scenario_card"):
                msgs = gen.get_scenario_card(text, text)
                sid = next((m["createSurface"]["surfaceId"] for m in msgs if "createSurface" in m), None)
                out["follow_surface_id"] = sid
                out["follow_messages"] = msgs
        except Exception as exc:
            out["follow_error"] = f"{type(exc).__name__}: {exc}"
    return out


class Handler(BaseHTTPRequestHandler):
    server_version = "A2UIStudio/1.0"

    def log_message(self, fmt, *args):  # quiet
        if os.environ.get("STUDIO_VERBOSE"):
            super().log_message(fmt, *args)

    def _send(self, code: int, body: bytes, ctype: str) -> None:
        try:
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            self.wfile.write(body)
        except (BrokenPipeError, ConnectionResetError):
            pass

    def _json(self, obj, code: int = 200) -> None:
        self._send(code, json.dumps(obj).encode(), "application/json")

    def do_GET(self):
        u = urlparse(self.path)
        q = parse_qs(u.query)
        try:
            if u.path in ("/", "/index.html"):
                self._send(200, (HERE / "index.html").read_bytes(), "text/html; charset=utf-8")
            elif u.path.startswith("/js/") and u.path.endswith(".js") and ".." not in u.path:
                f = HERE / u.path.lstrip("/")
                if f.is_file():
                    self._send(200, f.read_bytes(), "application/javascript; charset=utf-8")
                else:
                    self._send(404, b"not found", "text/plain")
            elif u.path == "/api/validate_all":
                self._json(api_validate_all(q))
            elif u.path == "/api/surfaces":
                with _lock:
                    self._json(api_surfaces(load_app()))
            elif u.path == "/api/render":
                self._json(api_render(q))
            elif u.path == "/api/manifest":
                with _lock:
                    s = api_surfaces(load_app())
                self._json({
                    "surfaces": [c["id"] for c in s["cards"]],
                    "lab": [c["id"] for c in s["lab"]],
                    "examples": [c["id"] for c in s["examples"]],
                    "states": STATES, "viewports": s["viewports"], "themes": ["dark", "light"],
                    "url": "/?surface=<id>&state=<state>&theme=<theme>&vw=<px>&chrome=0",
                })
            elif u.path == "/healthz":
                self._json({"ok": True})
            else:
                self._send(404, b"not found", "text/plain")
        except Exception as exc:
            self._json({"ok": False, "error": f"{type(exc).__name__}: {exc}",
                        "trace": traceback.format_exc()[-1800:]}, 500)

    def do_POST(self):
        u = urlparse(self.path)
        n = int(self.headers.get("Content-Length") or 0)
        try:
            body = json.loads(self.rfile.read(n) or b"{}")
        except json.JSONDecodeError:
            body = {}
        if u.path == "/api/action":
            self._json(api_action(body))
        else:
            self._send(404, b"not found", "text/plain")


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--port", type=int, default=8010)
    ap.add_argument("--host", default="127.0.0.1")
    args = ap.parse_args()
    sys.path.insert(0, str(HERE))
    with _lock:
        mods = load_app()
    cards = [c["id"] for c in discover_cards(mods)]
    print(f"A2UI Studio  http://{args.host}:{args.port}/   (python {sys.version.split()[0]}, "
          f"stubbed SDKs: {STUBBED or 'none'})")
    print(f"cards: {', '.join(cards) or '(none yet)'}")
    for k, v in mods.items():
        if isinstance(v, BaseException):
            print(f"  ! import issue {k}: {type(v).__name__}: {v}")
    ThreadingHTTPServer((args.host, args.port), Handler).serve_forever()


if __name__ == "__main__":
    sys.path.insert(0, str(HERE))
    main()
