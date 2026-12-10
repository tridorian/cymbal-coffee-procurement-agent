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
"""Screenshot capture loop for the local A2UI Studio.

Starts ``local_tester/studio.py`` (or attaches with ``--url``), then captures a PNG
of ``#render-root`` for every card, every atomic component-lab fixture and every
official example, across viewports x states x themes, plus the Canvas panel.
Fails loudly (exit 1) on any ``pageerror``, ``console.error``, failed request,
``window.__studio.errors`` entry or render timeout.

Output: /tmp/studio_shots/<viewport>/<state>/<name>.<theme>.png  +  index.md

Usage:
    python3 local_tester/capture_studio.py [--viewports 390,560,760,1280]
        [--themes dark,light] [--out /tmp/studio_shots] [--only SUBSTR]
        [--url http://127.0.0.1:8010] [--quick]
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
STATE_DIRS = {"healthy": "healthy", "multi_crisis": "crisis"}


def _sanitize(name: str) -> str:
    return "".join(c if c.isalnum() or c in "-_" else "_" for c in name)


def start_studio(port: int) -> subprocess.Popen:
    proc = subprocess.Popen(
        [sys.executable, str(HERE / "studio.py"), "--port", str(port)],
        stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
    )
    return proc


# Loopback traffic to the studio we spawned must not go through any HTTP(S)_PROXY.
_OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def wait_http(url: str, proc: subprocess.Popen | None, timeout: float = 30.0) -> None:
    end = time.time() + timeout
    last = None
    while time.time() < end:
        if proc is not None and proc.poll() is not None:
            out = proc.stdout.read() if proc.stdout else ""
            raise RuntimeError(f"studio.py exited early (code {proc.returncode}):\n{out[-2000:]}")
        try:
            with _OPENER.open(url, timeout=2) as r:
                if r.status == 200:
                    return
        except Exception as exc:  # noqa: BLE001
            last = exc
            time.sleep(0.3)
    raise RuntimeError(f"studio not reachable at {url}: {last}")


def fetch_manifest(base: str) -> dict:
    with _OPENER.open(base + "/api/manifest", timeout=10) as r:
        return json.loads(r.read().decode())


def _names(items) -> list[str]:
    out = []
    for it in items or []:
        if isinstance(it, str):
            out.append(it)
        elif isinstance(it, dict):
            out.append(str(it.get("id") or it.get("name") or it.get("surface")))
    return out


def build_targets(manifest: dict) -> list[dict]:
    """Return [{id, name, kind, states}]; cards run in healthy+crisis, atoms/examples only healthy."""
    targets = []
    for s in _names(manifest.get("surfaces")):
        targets.append({"id": s, "name": s, "kind": "card", "states": ["healthy", "multi_crisis"]})
    for s in _names(manifest.get("lab")):
        sid = s if s.startswith("lab:") else f"lab:{s}"
        targets.append({"id": sid, "name": sid.replace(":", "_"), "kind": "lab", "states": ["healthy"]})
    for s in _names(manifest.get("examples")):
        sid = s if s.startswith("example:") else f"example:{s}"
        targets.append({"id": sid, "name": sid.replace(":", "_"), "kind": "example", "states": ["healthy"]})
    return targets


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--viewports", default="390,560,760,1280")
    ap.add_argument("--themes", default="dark,light")
    ap.add_argument("--out", default="/tmp/studio_shots")
    ap.add_argument("--only", default="", help="substring filter on target id")
    ap.add_argument("--url", default="", help="attach to a running studio instead of spawning one")
    ap.add_argument("--port", type=int, default=0, help="studio port (0 = pick a free one)")
    ap.add_argument("--quick", action="store_true", help="dark theme only")
    ap.add_argument("--timeout", type=float, default=15.0, help="seconds to wait for body[data-ready=1]")
    args = ap.parse_args()

    try:
        from playwright.sync_api import sync_playwright
    except ImportError:
        print("playwright missing: pip install playwright && playwright install chromium", file=sys.stderr)
        return 2

    viewports = [int(v) for v in args.viewports.split(",") if v]
    themes = ["dark"] if args.quick else [t for t in args.themes.split(",") if t]
    out_root = Path(args.out)
    proc = None
    base = args.url.rstrip("/")
    if not base:
        import socket

        port = args.port
        if port == 0:
            with socket.socket() as s:
                s.bind(("127.0.0.1", 0))
                port = s.getsockname()[1]
        base = f"http://127.0.0.1:{port}"
        proc = start_studio(port)
    problems: list[str] = []
    shots: list[dict] = []
    try:
        wait_http(base + "/api/manifest", proc)
        manifest = fetch_manifest(base)
        targets = [t for t in build_targets(manifest) if args.only in t["id"]]
        if not targets:
            raise RuntimeError(f"no targets from manifest keys={list(manifest)}")
        print(f"[capture] {len(targets)} targets x {len(viewports)} viewports x {themes}")

        with sync_playwright() as pw:
            browser = pw.chromium.launch(headless=True)
            for vw in viewports:
                ctx = browser.new_context(viewport={"width": vw, "height": 900}, device_scale_factor=1)
                page = ctx.new_page()
                current = {"label": "init"}

                def on_err(exc, cur=current):
                    problems.append(f"PAGEERROR [{cur['label']}]: {exc}")

                def on_console(msg, cur=current):
                    if msg.type == "error":
                        problems.append(f"CONSOLE.ERROR [{cur['label']}]: {msg.text}")

                def on_reqfail(req, cur=current):
                    if "ERR_ABORTED" in str(req.failure):  # in-flight fetch cancelled by our next goto()
                        return
                    problems.append(f"REQUESTFAILED [{cur['label']}]: {req.url} {req.failure}")

                page.on("pageerror", on_err)
                page.on("console", on_console)
                page.on("requestfailed", on_reqfail)

                jobs = []
                for t in targets:
                    for st in t["states"]:
                        for th in themes:
                            jobs.append((t, st, th, "closed"))
                    # Canvas panel: card with canvas open, plus the canvas lab atom itself
                    if t["kind"] == "card" and vw >= 760:
                        jobs.append((t, "multi_crisis", themes[0], "open"))
                for t, st, th, canvas in jobs:
                    label = f"{t['id']} vw={vw} state={st} theme={th} canvas={canvas}"
                    current["label"] = label
                    url = (f"{base}/?surface={t['id']}&state={st}&theme={th}&vw={vw}"
                           f"&chrome=0&vega=offline&canvas={canvas}")
                    sdir = STATE_DIRS.get(st, st)
                    name = _sanitize(t["name"]) + (f".canvas.{th}" if canvas == "open" else f".{th}")
                    dest = out_root / str(vw) / sdir / f"{name}.png"
                    dest.parent.mkdir(parents=True, exist_ok=True)
                    try:
                        page.goto(url, wait_until="load", timeout=30000)
                        page.wait_for_selector("body[data-ready='1']", timeout=int(args.timeout * 1000))
                        page.wait_for_timeout(120)
                        studio = page.evaluate("window.__studio || null")
                        if isinstance(studio, dict):
                            for e in studio.get("errors") or []:
                                problems.append(f"STUDIO.ERROR [{label}]: {e}")
                            val = studio.get("validation")
                            if val and not (isinstance(val, dict) and val.get("ok", True)) and val != "ok":
                                problems.append(f"VALIDATION [{label}]: {json.dumps(val)[:300]}")
                        target = page.locator("#render-root")
                        if canvas == "open" or target.count() == 0:
                            page.screenshot(path=str(dest), full_page=True)
                        else:
                            target.first.screenshot(path=str(dest))
                        shots.append({"vw": vw, "state": sdir, "name": name, "theme": th, "path": str(dest),
                                      "id": t["id"], "kind": t["kind"], "canvas": canvas})
                    except Exception as exc:  # noqa: BLE001
                        problems.append(f"CAPTURE_FAIL [{label}]: {type(exc).__name__}: {str(exc)[:200]}")
                ctx.close()
            browser.close()
    except Exception as exc:  # noqa: BLE001
        problems.append(f"FATAL: {exc}")
    finally:
        if proc is not None:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except subprocess.TimeoutExpired:
                proc.kill()

    # index.md
    out_root.mkdir(parents=True, exist_ok=True)
    lines = ["# Studio screenshot index", "", f"{len(shots)} shots, {len(problems)} problems.", ""]
    for vw in sorted({s["vw"] for s in shots}):
        lines.append(f"## {vw}px")
        for st in sorted({s["state"] for s in shots if s["vw"] == vw}):
            lines.append(f"### {st}")
            for s in sorted((x for x in shots if x["vw"] == vw and x["state"] == st), key=lambda x: x["name"]):
                lines.append(f"- [{s['name']}]({s['path']}) ({s['kind']}, {s['theme']}{', canvas' if s['canvas']=='open' else ''})")
        lines.append("")
    if problems:
        lines += ["## Problems", ""] + [f"- {p}" for p in problems]
    (out_root / "index.md").write_text("\n".join(lines), encoding="utf-8")

    uniq = list(dict.fromkeys(problems))
    if uniq:
        print(f"\n[capture] FAIL: {len(uniq)} distinct problems (showing 25):", file=sys.stderr)
        for p in uniq[:25]:
            print("  - " + p, file=sys.stderr)
        print(f"index: {out_root / 'index.md'}", file=sys.stderr)
        return 1
    print(f"[capture] OK: {len(shots)} shots, zero errors. index: {out_root / 'index.md'}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
