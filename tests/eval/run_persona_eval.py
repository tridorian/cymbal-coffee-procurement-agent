#!/usr/bin/env python3
# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     http://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.
"""Deterministic, offline persona eval for the Cymbal Coffee A2UI cards.

Runs every case in tests/eval/personas/*.json against
``app.a2ui_generator.get_scenario_card`` and the userAction router used by
``app/app_utils/a2a.py`` with injected DB state, then checks:

  * schema    - ``app.a2ui_config.validate_a2ui_messages`` accepts every message
  * expect    - surface_id_any_of / must_contain_text / must_not_contain_text /
                components_present / max_components
  * truth     - percentages on the card match the SQLite DB; healthy DB shows no
                CRITICAL/WARNING alarms
  * trace     - a "Purchase Order Confirmed" card maps to a purchase_orders row;
                double-click idempotency (po_rows_min / po_rows_max)

No credentials, no network, no LLM. Works on Python 3.12 (CI / agy-box, real
a2a/a2ui/google-adk packages) and on hosts lacking them (stubs are installed
only for modules that fail to import).

Usage:
    python3 tests/eval/run_persona_eval.py [--persona NAME] [--case ID]
                                          [--out DIR] [--no-fail] [--adk-live]
"""

from __future__ import annotations

import argparse
import importlib
import importlib.abc
import importlib.machinery
import importlib.util
import json
import os
import random
import re
import sys
import tempfile
import time
import traceback
import types as pytypes
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[2]
PERSONA_DIR = Path(__file__).resolve().parent / "personas"
DEFAULT_OUT = Path("/tmp/persona_eval_report")

# ---------------------------------------------------------------------------
# Import bootstrap (stubs only for what is genuinely missing)
# ---------------------------------------------------------------------------


class _StubMeta(type):
    def __getattr__(cls, name: str):  # class-level attribute access -> stub class
        if name.startswith("__"):
            raise AttributeError(name)
        return _stub_class(name)

    def __getitem__(cls, item):
        return "stub-catalog-id"

    def __iter__(cls):
        return iter(())


def _stub_class(name: str):
    return _StubMeta(name, (), {"__init__": lambda self, *a, **k: None,
                                "__getattr__": lambda self, n: _stub_class(n) if not n.startswith("__") else (_ for _ in ()).throw(AttributeError(n)),
                                "__call__": lambda self, *a, **k: self,
                                "__getitem__": lambda self, i: self,
                                "__iter__": lambda self: iter(()),
                                "__bool__": lambda self: True})


class _StubModule(pytypes.ModuleType):
    __path__: list[str] = []

    def __getattr__(self, name: str):
        if name.startswith("__"):
            raise AttributeError(name)
        value = _stub_class(name)
        setattr(self, name, value)
        return value


class _StubFinder(importlib.abc.MetaPathFinder, importlib.abc.Loader):
    """Serve stub modules for prefixes whose real package is not installed."""

    def __init__(self, prefixes: list[str]):
        self.prefixes = prefixes

    def find_spec(self, fullname, path=None, target=None):
        if any(fullname == p or fullname.startswith(p + ".") for p in self.prefixes):
            return importlib.machinery.ModuleSpec(fullname, self, is_package=True)
        return None

    def create_module(self, spec):
        return _StubModule(spec.name)

    def exec_module(self, module):
        module.__path__ = []


STUBBED: list[str] = []


def _real_importable(name: str) -> bool:
    try:
        return importlib.util.find_spec(name) is not None
    except (ImportError, ValueError, AttributeError):
        return False


def bootstrap(db_path: str) -> dict[str, Any]:
    """Import app modules offline. Returns the handles the runner needs."""
    import importlib.util  # noqa: F401

    os.environ["DATABASE_PATH"] = db_path
    sys.path.insert(0, str(REPO))

    missing = []
    for pkg in ("a2a", "a2ui", "google.adk", "google.genai"):
        top = pkg.split(".")[0]
        ok = False
        try:
            ok = importlib.util.find_spec(pkg) is not None
        except (ImportError, ValueError, AttributeError):
            ok = False
        if not ok:
            missing.append(pkg)
    if missing:
        STUBBED.extend(missing)
        # `google` itself may be a namespace package; only stub the sub-paths.
        sys.meta_path.append(_StubFinder(missing))

    # Do NOT run app/__init__.py (it builds the full ADK app). Register a bare
    # package object so `app.a2ui_generator` etc. import in isolation.
    if "app" not in sys.modules or not hasattr(sys.modules["app"], "__path__"):
        pkg = pytypes.ModuleType("app")
        pkg.__path__ = [str(REPO / "app")]
        sys.modules["app"] = pkg

    db = importlib.import_module("app.database")
    # Jitter makes the DB non-deterministic; pin it for the offline eval.
    db.randomize_telemetry_jitter = lambda: None
    cfg = importlib.import_module("app.a2ui_config")
    gen = importlib.import_module("app.a2ui_generator")
    router = None
    try:
        router = importlib.import_module("app.app_utils.a2a")
    except Exception as exc:  # noqa: BLE001
        router = None
        print(f"[warn] could not import app.app_utils.a2a ({exc!r}); using mirrored router", file=sys.stderr)
    return {"db": db, "cfg": cfg, "gen": gen, "a2a": router}


# ---------------------------------------------------------------------------
# Action router (mirror of CustomA2aAgentExecutor.execute userAction parsing)
# ---------------------------------------------------------------------------


def mirrored_extract_query(data_parts: list[dict], default_query: str) -> str:
    """Faithful copy of the userAction extraction in a2a.py::execute.

    Only ``data["userAction"]`` is read; ``context`` may be a dict (``message`` |
    ``query``) or a list of ``{key, value}``. Anything else leaves the query
    unchanged (the text part of the message, empty for pure click events).
    """
    query = default_query
    try:
        for data in data_parts:
            if isinstance(data, dict):
                user_action = data.get("userAction", {})
                action_context = user_action.get("context", {})
                msg = None
                if isinstance(action_context, dict):
                    msg = action_context.get("message") or action_context.get("query")
                elif isinstance(action_context, list):
                    for item in action_context:
                        if isinstance(item, dict) and item.get("key") in ("message", "query"):
                            val = item.get("value")
                            msg = val.get("literalString") if isinstance(val, dict) else str(val)
                if msg:
                    query = msg
    except Exception:  # noqa: BLE001 - the real code logs and continues
        pass
    return query


def action_data(turn: dict) -> dict:
    """Wire payload a client would send for an ``action`` turn."""
    action = turn.get("action", {})
    if "userAction" in action:  # explicit v0.8 envelope
        return dict(action)
    if "version" in action or isinstance(action.get("action"), dict):
        return dict(action)  # v0.9 envelope {version, action:{name,context}}
    return {"userAction": dict(action)}  # bare {name, context} -> v0.8 client


def resolve_turn(turn: dict, mods: dict) -> tuple[str, list[dict], str]:
    """Mirror CustomA2aAgentExecutor.execute for one turn -> (query, messages, route).

    Uses the real ``parse_a2ui_action`` / ``route_a2ui_action`` from a2a.py when present
    (deterministic card, LLM skipped), else the legacy userAction mirror.
    """
    gen, a2a = mods["gen"], mods["a2a"]
    if "user" in turn:
        q = str(turn["user"])
        return q, gen.get_scenario_card(query=q, text=""), "user-text -> get_scenario_card"
    data = action_data(turn)
    if a2a is not None and hasattr(a2a, "parse_a2ui_action") and hasattr(a2a, "route_a2ui_action"):
        action = a2a.parse_a2ui_action(data)
        if action is None:
            return "", gen.get_scenario_card(query="", text=""), "a2a.parse_a2ui_action -> None (unparsed envelope)"
        query, msgs = a2a.route_a2ui_action(action)
        if msgs:
            return query, msgs, f"a2a.route_a2ui_action({action['name']}) -> card"
        return query, gen.get_scenario_card(query=query, text=""), f"a2a.route_a2ui_action({action['name']}) -> query -> get_scenario_card"
    q = mirrored_extract_query([data], "")
    return q, gen.get_scenario_card(query=q, text=""), "mirror(a2a.execute userAction)"


def turn_to_query(turn: dict, mods: dict, router_fn=None) -> tuple[str, str]:
    """(query, route) only; used by --adk-live where the LLM produces the card."""
    if "user" in turn:
        return str(turn["user"]), "user-text"
    a2a = mods["a2a"]
    data = action_data(turn)
    if a2a is not None and hasattr(a2a, "parse_a2ui_action"):
        action = a2a.parse_a2ui_action(data)
        return (a2a.action_to_query(action) if action else ""), "a2a.parse_a2ui_action"
    return mirrored_extract_query([data], ""), "mirror"


# ---------------------------------------------------------------------------
# DB state injection + snapshots
# ---------------------------------------------------------------------------

STORE_KW = {
    "downtown": "downtown-flagship",
    "sfo": "airport-express",
    "airport": "airport-express",
    "financial": "financial-district",
    "mission": "mission-roastery",
    "union": "union-square",
}
ITEM_KW = {
    "oat": "oat-milk",
    "espresso": "espresso-blend",
    "dark roast": "dark-roast-beans",
    "ethiopian": "ethiopian-single-origin",
    "colombian": "colombian-medium-roast",
    "whole milk": "whole-milk",
    "almond": "almond-milk",
    "cold brew": "cold-brew-concentrate",
    "vanilla": "vanilla-syrup",
}

STATES = {
    "healthy": {},
    "single_stockout": {("downtown-flagship", "oat-milk"): 6.2},
    "multi_crisis": {
        ("downtown-flagship", "oat-milk"): 6.2,
        ("downtown-flagship", "espresso-blend"): 14.7,
        ("airport-express", "dark-roast-beans"): 14.1,
    },
    "temp_anomaly": {},
}
TEMP_ANOMALY = {("downtown-flagship", "oat-milk"): 9.4, ("downtown-flagship", "whole-milk"): 8.1}


def inject_state(db, state: str) -> None:
    """Reset DB to a known baseline, then apply the named scenario."""
    if state not in STATES:
        raise ValueError(f"unknown state {state!r}; expected one of {sorted(STATES)}")
    base_temp = {p["item_key"]: p["base_temp"] for p in db.PRODUCTS_SEED}
    with db.get_connection() as conn:
        conn.execute("DELETE FROM purchase_orders")
        conn.execute("DELETE FROM sensor_telemetry_logs")
        rows = conn.execute("SELECT store_id, item_key, max_capacity_kg FROM inventory_items").fetchall()
        for r in rows:  # healthy baseline: 70%, OPTIMAL, base temperatures
            conn.execute(
                "UPDATE inventory_items SET level_percent=70.0, current_weight_kg=?, status='OPTIMAL', temp_celsius=? "
                "WHERE store_id=? AND item_key=?",
                (round(0.7 * r["max_capacity_kg"], 1), base_temp[r["item_key"]], r["store_id"], r["item_key"]),
            )
        conn.commit()
    for (store_id, item_key), level in STATES[state].items():
        db.update_sensor_level(store_id, item_key, level)
    if state == "temp_anomaly":
        with db.get_connection() as conn:
            for (store_id, item_key), temp in TEMP_ANOMALY.items():
                conn.execute("UPDATE inventory_items SET temp_celsius=? WHERE store_id=? AND item_key=?",
                             (temp, store_id, item_key))
            conn.commit()


def db_levels(db) -> dict[tuple[str, str], dict]:
    with db.get_connection() as conn:
        rows = conn.execute("SELECT * FROM inventory_items").fetchall()
        return {(r["store_id"], r["item_key"]): dict(r) for r in rows}


def db_po_numbers(db) -> list[str]:
    return [p["po_number"] for p in db.get_purchase_orders()]


# ---------------------------------------------------------------------------
# Card inspection
# ---------------------------------------------------------------------------

_SKIP_KEYS = {"id", "component", "children", "icon", "color", "appearance", "usageHint", "mode", "leadingIcon",
              "align", "justify", "action", "field", "status", "height", "activeStep", "value", "version"}


def _strings(obj: Any, out: list[str]) -> None:
    if isinstance(obj, str):
        out.append(obj)
    elif isinstance(obj, list):
        for x in obj:
            _strings(x, out)
    elif isinstance(obj, dict):
        for k, v in obj.items():
            if k in _SKIP_KEYS and not isinstance(v, (dict, list)):
                if k == "status" and isinstance(v, str):
                    out.append(v)
                continue
            if k in ("action", "children"):
                continue
            _strings(v, out)


class CardView:
    def __init__(self, messages: list[dict]):
        self.messages = messages
        self.surface_ids: list[str] = []
        self.components: list[dict] = []
        for m in messages:
            cs = m.get("createSurface")
            if isinstance(cs, dict) and cs.get("surfaceId"):
                self.surface_ids.append(str(cs["surfaceId"]))
            uc = m.get("updateComponents")
            if isinstance(uc, dict):
                self.components.extend(c for c in uc.get("components", []) if isinstance(c, dict))
        self.texts: list[str] = []
        for c in self.components:
            _strings({k: v for k, v in c.items() if k not in ("id", "component")}, self.texts)
        self.blob = "\n".join(self.texts)
        self.types = [str(c.get("component", "")) for c in self.components]
        self.ids = [str(c.get("id", "")) for c in self.components]
        self.progress = [c.get("value") for c in self.components if c.get("component") == "MaterialProgressBar"]


def validate(cfg, messages: list[dict]) -> str | None:
    try:
        cfg.validate_a2ui_messages(messages)
        return None
    except Exception as exc:  # noqa: BLE001
        return f"{type(exc).__name__}: {str(exc)[:300]}"


# ---------------------------------------------------------------------------
# Checks
# ---------------------------------------------------------------------------

PCT = re.compile(r"(\d+(?:\.\d+)?)\s*(?:%|percent)")
ALARM_WORDS = ("CRITICAL", "WARNING", "Low-Capacity")
EQUIP_WORDS = ("grinder", "hopper", "chiller", "pump", "compressor")


def _tol(raw: str) -> float:
    return 0.15 if "." in raw else 0.51  # whole numbers are rounded displays


def _alarm_hit(texts: list[str], word: str) -> bool:
    w = word.lower()
    for i, t in enumerate(texts):
        tl = t.lower()
        if w not in tl or tl.lstrip().startswith("<!doctype") or "<html" in tl:
            continue
        prev = texts[i - 1].strip() if i else ""
        if prev == "0" or re.search(r"\b0\s+(critical|low|warning)", tl) or re.search(r"\bno\s+(critical|warning)", tl) \
                or re.search(r"critical (line|threshold)|nothing|\bnone\b", tl):
            continue  # a zero-count label ("0 Critical") is truthful, not an alarm
        return True
    return False


def truth_findings(view: CardView, state: str, levels: dict) -> list[str]:
    out: list[str] = []
    t = [x for x in view.texts if not x.lstrip().lower().startswith("<!doctype") and "<html" not in x.lower()]
    if state == "healthy":
        for w in ALARM_WORDS:
            if _alarm_hit(t, w):
                out.append(f"healthy DB but card shows alarm word {w!r} (invented alert)")
    seen: set[str] = set()
    for i in range(len(t)):
        own = [k for kw, k in ITEM_KW.items() if kw in t[i].lower()]
        nxt = t[i + 1] if i + 1 < len(t) else ""
        # label/value pairs: the value string must not itself name another item
        pair_ok = own and not any(kw in nxt.lower() for kw in ITEM_KW)
        window = t[i] + (" | " + nxt if pair_ok else "")
        wl = window.lower()
        if any(w in wl for w in EQUIP_WORDS) or any(w in wl for w in ("threshold", "below ", "alert at", "confidence")):
            continue
        raws = [m.group(1) for m in PCT.finditer(window)]
        if not own or not raws:
            continue
        stores = [s for kw, s in STORE_KW.items() if kw in wl]
        if not stores or "avg" in wl or "average" in wl:
            stores = sorted({s for s, _ in levels})  # fleet-wide figure
        for item in own:
            vals = [levels[(s, item)]["level_percent"] for s in stores if (s, item) in levels]
            if not vals:
                continue
            allowed = list(vals) + [sum(vals) / len(vals), min(vals), max(vals)]  # fleet avg/min/max are legitimate
            for raw in raws:
                pct = float(raw)
                if not any(abs(pct - a) <= _tol(raw) for a in allowed):
                    key = f"{item}:{pct}"
                    if key in seen:
                        continue
                    seen.add(key)
                    out.append(f"card says {item} {raw}% ({window[:70]!r}) but DB has "
                               f"{sorted(set(round(a, 1) for a in vals))} for {stores}")
    # temperatures
    for m in re.finditer(r"(\d+(?:\.\d+)?)\s*(?:°|deg)\s*C", "\n".join(t)):
        temp = float(m.group(1))
        if not any(abs(temp - v["temp_celsius"]) <= _tol(m.group(1)) for v in levels.values()):
            out.append(f"card temperature {temp}C matches no DB sensor")
    return out


def trace_findings(view: CardView, db) -> list[str]:
    out: list[str] = []
    if "purchase order confirmed" in view.blob.lower():
        nums = set(re.findall(r"PO-[A-Z0-9-]+", view.blob))
        existing = set(db_po_numbers(db))
        if not nums:
            out.append("'Purchase Order Confirmed' card carries no PO number")
        for n in sorted(nums):
            if n not in existing:
                out.append(f"card confirms {n} but no such row in purchase_orders (untraceable PO)")
    return out


def expect_findings(view: CardView, exp: dict, db) -> list[str]:
    out: list[str] = []
    want = exp.get("surface_id_any_of") or []
    if want and not any(w.lower() in sid.lower() for w in want for sid in view.surface_ids):
        out.append(f"surface {view.surface_ids} not in any_of {want}")
    low = view.blob.lower()
    for s in exp.get("must_contain_text") or []:
        if s.lower() not in low:
            out.append(f"missing required text {s!r}")
    for s in exp.get("must_not_contain_text") or []:
        if s.lower() in low:
            out.append(f"forbidden text present: {s!r}")
    for needle in exp.get("components_present") or []:
        n = needle.lower()
        if not any(n in t.lower() for t in view.types) and not any(n in i.lower() for i in view.ids):
            out.append(f"component {needle!r} absent (types={sorted(set(view.types))[:6]}...)")
    mx = exp.get("max_components")
    if mx and len(view.components) > mx:
        out.append(f"{len(view.components)} components > max_components {mx}")
    rows = len(db_po_numbers(db))
    if "po_rows_min" in exp and rows < exp["po_rows_min"]:
        out.append(f"purchase_orders rows={rows} < min {exp['po_rows_min']} (card claims an order that was never persisted)")
    if "po_rows_max" in exp and rows > exp["po_rows_max"]:
        out.append(f"purchase_orders rows={rows} > max {exp['po_rows_max']} (non-idempotent)")
    return out


# ---------------------------------------------------------------------------
# Suite loading + offline run
# ---------------------------------------------------------------------------


def load_cases(persona_filter: str | None, case_filter: str | None) -> list[dict]:
    cases: list[dict] = []
    for f in sorted(PERSONA_DIR.glob("*.json")):
        data = json.loads(f.read_text(encoding="utf-8"))
        items = data["cases"] if isinstance(data, dict) else data
        for c in items:
            c.setdefault("persona", f.stem)
            c["_file"] = f.name
            if persona_filter and persona_filter not in (c["persona"], f.stem):
                continue
            if case_filter and case_filter != c["id"]:
                continue
            cases.append(c)
    return cases


def run_case_offline(case: dict, mods: dict, router_fn) -> dict:
    db, cfg, gen = mods["db"], mods["cfg"], mods["gen"]
    result: dict[str, Any] = {"id": case["id"], "persona": case["persona"], "state": case.get("state", "healthy"),
                              "findings": [], "turns": []}
    t0 = time.time()
    random.seed(1234)
    if hasattr(mods["gen"], "_RECENT_SUBMITS"):
        mods["gen"]._RECENT_SUBMITS.clear()  # idempotency cache is process-global
    try:
        inject_state(db, result["state"])
    except Exception as exc:  # noqa: BLE001
        result["findings"].append({"kind": "crash", "msg": f"state injection failed: {exc}"})
        return result
    last_view: CardView | None = None
    for turn in case["turns"]:
        try:
            query, msgs, route = resolve_turn(turn, mods)
            view = CardView(msgs)
            levels = db_levels(db)
            err = validate(cfg, msgs)
            if err:
                result["findings"].append({"kind": "schema", "msg": err})
            for m in truth_findings(view, result["state"], levels):
                result["findings"].append({"kind": "truth", "msg": m})
            for m in trace_findings(view, db):
                result["findings"].append({"kind": "trace", "msg": m})
            result["turns"].append({"query": query[:120], "route": route, "surfaces": view.surface_ids,
                                    "components": len(view.components)})
            last_view = view
        except Exception as exc:  # noqa: BLE001
            result["findings"].append({"kind": "crash", "msg": f"{type(exc).__name__}: {exc}",
                                       "tb": traceback.format_exc(limit=3)})
            last_view = None
    if last_view is not None:
        for m in expect_findings(last_view, case.get("expect", {}), db):
            result["findings"].append({"kind": "expect", "msg": m})
        result["final_surface"] = last_view.surface_ids
        result["final_text"] = last_view.blob[:600]
    # dedupe identical findings (multi-turn repeats)
    seen, uniq = set(), []
    for f in result["findings"]:
        k = (f["kind"], f["msg"])
        if k not in seen:
            seen.add(k)
            uniq.append(f)
    result["findings"] = uniq
    result["passed"] = not uniq
    result["ms"] = int((time.time() - t0) * 1000)
    return result


# ---------------------------------------------------------------------------
# --adk-live (real agent through google.adk Runner). Needs Vertex ADC.
# ---------------------------------------------------------------------------


def adk_live_available() -> tuple[bool, str]:
    try:
        import google.adk  # noqa: F401
    except Exception as exc:  # noqa: BLE001
        return False, f"google-adk not importable ({exc}). Use Python 3.12 + `uv sync` / the agy-box image."
    try:
        import google.auth

        google.auth.default()
    except Exception as exc:  # noqa: BLE001
        return False, ("No Application Default Credentials. Run `gcloud auth application-default login` and set "
                       f"GOOGLE_CLOUD_PROJECT / GOOGLE_GENAI_USE_VERTEXAI=True. ({exc})")
    return True, "ok"


def run_adk_live(cases: list[dict], mods: dict, router_fn, db_path: str) -> list[dict]:
    import asyncio

    for k in [m for m in list(sys.modules) if m == "app"]:
        del sys.modules[k]  # drop the bare package so the real app/__init__ runs
    from google.adk.runners import Runner
    from google.adk.sessions import InMemorySessionService
    from google.genai import types as gtypes

    agent_mod = importlib.import_module("app.agent")
    db = importlib.import_module("app.database")
    cfg = importlib.import_module("app.a2ui_config")
    results = []

    async def drive(case) -> CardView | None:
        svc = InMemorySessionService()
        runner = Runner(agent=agent_mod.root_agent, app_name="persona_eval", session_service=svc)
        session = await svc.create_session(app_name="persona_eval", user_id="eval")
        msgs: list[dict] = []
        for turn in case["turns"]:
            query, _ = turn_to_query(turn, mods, router_fn)
            content = gtypes.Content(role="user", parts=[gtypes.Part(text=query or " ")])
            async for ev in runner.run_async(user_id="eval", session_id=session.id, new_message=content):
                for part in (ev.content.parts if ev.content and ev.content.parts else []):
                    blob = getattr(getattr(part, "inline_data", None), "data", None)
                    if isinstance(blob, bytes):
                        for m in re.findall(r"<a2a_datapart_json>(.*?)</a2a_datapart_json>",
                                            blob.decode("utf-8", "ignore"), re.S):
                            try:
                                raw = json.loads(m)
                                msgs.append(raw.get("data", raw))
                            except Exception:  # noqa: BLE001
                                pass
                    if getattr(part, "text", None):
                        msgs.append({"_text": part.text})
        cards = [m for m in msgs if "_text" not in m]
        view = CardView(cards)
        view.texts += [m["_text"] for m in msgs if "_text" in m]
        view.blob = "\n".join(view.texts)
        return view

    for case in cases:
        r = {"id": case["id"], "persona": case["persona"], "state": case.get("state", "healthy"), "findings": [],
             "turns": []}
        try:
            inject_state(db, r["state"])
            view = asyncio.run(drive(case))
            for m in expect_findings(view, case.get("expect", {}), db):
                r["findings"].append({"kind": "expect", "msg": m})
            for m in truth_findings(view, r["state"], db_levels(db)):
                r["findings"].append({"kind": "truth", "msg": m})
            if view.components:
                err = validate(cfg, view.messages)
                if err:
                    r["findings"].append({"kind": "schema", "msg": err})
        except Exception as exc:  # noqa: BLE001
            r["findings"].append({"kind": "crash", "msg": f"{type(exc).__name__}: {exc}"})
        r["passed"] = not r["findings"]
        results.append(r)
    return results


# ---------------------------------------------------------------------------
# Reporting
# ---------------------------------------------------------------------------


def write_reports(results: list[dict], out_dir: Path, mode: str, meta: dict) -> dict:
    out_dir.mkdir(parents=True, exist_ok=True)
    total = len(results)
    passed = sum(1 for r in results if r["passed"])
    by_persona: dict[str, list[int]] = {}
    by_kind: dict[str, int] = {}
    for r in results:
        p = by_persona.setdefault(r["persona"], [0, 0])
        p[1] += 1
        p[0] += 1 if r["passed"] else 0
        for f in r["findings"]:
            by_kind[f["kind"]] = by_kind.get(f["kind"], 0) + 1
    summary = {"mode": mode, "total": total, "passed": passed, "failed": total - passed,
               "by_persona": {k: {"passed": v[0], "total": v[1]} for k, v in by_persona.items()},
               "findings_by_kind": by_kind, **meta}
    (out_dir / "report.json").write_text(json.dumps({"summary": summary, "results": results}, indent=2,
                                                    ensure_ascii=False), encoding="utf-8")
    lines = [f"# Persona eval report ({mode})", "",
             f"**{passed}/{total} passed**, {total - passed} failed. Stubbed imports: {meta.get('stubbed') or 'none'}.", "",
             "| persona | passed | total |", "|---|---|---|"]
    for k, v in by_persona.items():
        lines.append(f"| {k} | {v[0]} | {v[1]} |")
    lines += ["", "Findings by kind: " + (", ".join(f"{k}={v}" for k, v in sorted(by_kind.items())) or "none"), "",
              "## Cases", "", "| case | persona | state | result | final surface |", "|---|---|---|---|---|"]
    for r in results:
        lines.append(f"| `{r['id']}` | {r['persona']} | {r['state']} | {'PASS' if r['passed'] else 'FAIL'} | "
                     f"{', '.join(r.get('final_surface', []) or ['-'])} |")
    lines += ["", "## Failures", ""]
    for r in results:
        if r["passed"]:
            continue
        lines.append(f"### `{r['id']}` ({r['persona']}, {r['state']})")
        for f in r["findings"][:6]:
            lines.append(f"- **{f['kind']}**: {f['msg']}")
        if len(r["findings"]) > 6:
            lines.append(f"- ... {len(r['findings']) - 6} more")
        lines.append("")
    (out_dir / "report.md").write_text("\n".join(lines), encoding="utf-8")
    return summary


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--persona")
    ap.add_argument("--case")
    ap.add_argument("--out", default=str(DEFAULT_OUT))
    ap.add_argument("--no-fail", action="store_true", help="always exit 0 (report only)")
    ap.add_argument("--adk-live", action="store_true", help="drive the real ADK agent (needs Vertex ADC)")
    args = ap.parse_args()

    cases = load_cases(args.persona, args.case)
    if not cases:
        print("no cases matched", file=sys.stderr)
        return 2

    if args.adk_live:
        ok, why = adk_live_available()
        if not ok:
            print(f"[SKIP] --adk-live unavailable: {why}")
            print("       Deterministic offline eval needs no credentials: run without --adk-live.")
            return 0
    tmpdir = tempfile.mkdtemp(prefix="persona_eval_")
    db_path = os.path.join(tmpdir, "eval.db")
    mods = bootstrap(db_path)
    router_fn = None
    meta = {"stubbed": sorted(set(STUBBED)), "router": "a2a.parse_a2ui_action/route_a2ui_action" if hasattr(mods["a2a"], "route_a2ui_action") else "mirror(a2a.execute userAction)",
            "db": db_path}

    if args.adk_live:
        results = run_adk_live(cases, mods, router_fn, db_path)
        mode = "adk-live"
    else:
        results = [run_case_offline(c, mods, router_fn) for c in cases]
        mode = "offline-deterministic"
    summary = write_reports(results, Path(args.out), mode, meta)
    print(f"[{mode}] {summary['passed']}/{summary['total']} passed; by persona: "
          + ", ".join(f"{k} {v['passed']}/{v['total']}" for k, v in summary["by_persona"].items()))
    print(f"findings by kind: {summary['findings_by_kind']}")
    print(f"report: {Path(args.out) / 'report.md'}")
    return 0 if (args.no_fail or summary["failed"] == 0) else 1


if __name__ == "__main__":
    sys.exit(main())
