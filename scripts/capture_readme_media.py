#!/usr/bin/env python3
# Copyright 2026 Google LLC
# SPDX-License-Identifier: Apache-2.0
"""Capture reproducible screenshots and GIFs for README.md using Playwright + Pillow."""

from __future__ import annotations

import functools
import http.server
import io
import socket
import socketserver
import subprocess
import sys
import threading
import time
from pathlib import Path

from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parent.parent
DOCS_IMAGES_DIR = REPO_ROOT / "docs" / "images"
STATIC_DIR = REPO_ROOT / "app" / "static"
MCP_HTML = REPO_ROOT / "mcp_compliance_app" / "dist" / "workbench.html"
STUDIO_SCRIPT = REPO_ROOT / "local_tester" / "studio.py"


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return int(s.getsockname()[1])


def _wait_port(port: int, timeout_s: float = 10.0) -> None:
    deadline = time.monotonic() + timeout_s
    while time.monotonic() < deadline:
        try:
            with socket.create_connection(("127.0.0.1", port), timeout=0.5):
                return
        except OSError:
            time.sleep(0.15)
    raise TimeoutError(f"Port {port} did not open within {timeout_s}s")


class _PortalMockHandler(http.server.SimpleHTTPRequestHandler):
    def do_POST(self) -> None:
        if self.path.startswith("/api/preview-tool"):
            length = int(self.headers.get("Content-Length", "0"))
            raw = self.rfile.read(length).decode("utf-8", errors="ignore") if length else "{}"
            if "list_cymbal_stores" in raw:
                body = (
                    b'{"tool_name":"list_cymbal_stores","stores":['
                    b'{"store_id":"downtown-flagship","store_number":"101","name":"Downtown Flagship","region":"US West","manager":"Peppermint Patty","status":"Attention Required","mtd_spend_usd":8420,"monthly_budget_usd":18500},'
                    b'{"store_id":"airport-express","store_number":"102","name":"SFO Terminal 2","region":"US West","manager":"Alex Rivera","status":"Attention Required","mtd_spend_usd":12650,"monthly_budget_usd":22000},'
                    b'{"store_id":"toronto-king-west","store_number":"201","name":"Toronto King West","region":"Canada & Northeast","manager":"Priya Nair","status":"Attention Required","mtd_spend_usd":14280,"monthly_budget_usd":21000},'
                    b'{"store_id":"chicago-loop","store_number":"301","name":"Chicago Loop","region":"US Central","manager":"Devon Brooks","status":"Operational","mtd_spend_usd":13650,"monthly_budget_usd":19500},'
                    b'{"store_id":"mexico-city-roma","store_number":"401","name":"Mexico City Roma","region":"LATAM","manager":"Mateo Cruz","status":"Operational","mtd_spend_usd":12705,"monthly_budget_usd":16500}'
                    b"]}"
                )
            else:
                body = (
                    b'{"tool_name":"get_store_inventory_status","bins":['
                    b'{"bin_id":"b1","store_id":"downtown-flagship","item_name":"Organic Dark Roast Beans","category":"Beans","level_percent":12.0,"status":"CRITICAL","unit_summary":"2.4 / 20 kg","hourly_burn":1.2,"burn_unit":"kg","hours_to_empty":2.0,"temp_celsius":21.4,"suggested_sku":"SUP-DARK-20KG"},'
                    b'{"bin_id":"b2","store_id":"downtown-flagship","item_name":"Barista Edition Oat Milk","category":"Milk","level_percent":68.0,"status":"HEALTHY","unit_summary":"34 / 50 L","hourly_burn":3.5,"burn_unit":"L","hours_to_empty":9.7,"temp_celsius":3.2}'
                    b"]}"
                )
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body)
            return
        self.send_response(404)
        self.end_headers()

    def do_GET(self) -> None:
        if self.path == "/workbench.html":
            body = MCP_HTML.read_bytes()
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path.startswith("/api/preview-state"):
            self.send_response(404)
            self.end_headers()
            return
        if self.path.startswith("/api/dashboard/data"):
            body = b'{"simulation":{"is_active":true,"total_orders_processed":4},"stores":[{"bins":[{"level_percent":85},{"level_percent":12},{"level_percent":76}]}]}'
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path.startswith("/api/operations/brief"):
            body = b'{"region_count":4,"hub_count":12,"mtd_spend_usd":50020}'
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body)
            return
        if self.path.startswith("/api/flow"):
            body = b'{"agent":"procurement","source":"empty","live":false,"turn":null,"turns":[]}'
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(body)
            return
        super().do_GET()

    def translate_path(self, path: str) -> str:
        clean = path.split("?", 1)[0]
        if clean.startswith("/static/"):
            clean = clean[len("/static") :]
        return super().translate_path(clean)

    def log_message(self, format: str, *args) -> None:
        return


def _capture_act1_composite(browser, studio_port: int) -> None:
    page = browser.new_page(viewport={"width": 1440, "height": 900})
    page.goto(
        f"http://127.0.0.1:{studio_port}/?surface=exec_morning_brief&state=multi_crisis&theme=dark&vw=560",
        wait_until="networkidle",
    )
    page.wait_for_timeout(500)
    left_png = page.locator("#render-root").screenshot()

    page.goto(
        f"http://127.0.0.1:{studio_port}/?surface=fleet_cockpit&state=multi_crisis&theme=dark&vw=640",
        wait_until="networkidle",
    )
    page.wait_for_timeout(500)
    right_png = page.locator("#render-root").screenshot()
    page.close()

    left_img = Image.open(io.BytesIO(left_png)).convert("RGB")
    right_img = Image.open(io.BytesIO(right_png)).convert("RGB")

    pad = 18
    header_h = 34
    target_w = 1280
    target_h = 740
    canvas = Image.new("RGB", (target_w, target_h), (11, 17, 23))
    draw = ImageDraw.Draw(canvas)

    left_w = 560
    right_w = target_w - left_w - pad * 3
    left_crop = left_img.resize((left_w, int(left_img.height * (left_w / left_img.width))), Image.Resampling.LANCZOS)
    right_crop = right_img.resize((right_w, int(right_img.height * (right_w / right_img.width))), Image.Resampling.LANCZOS)

    left_crop = left_crop.crop((0, 0, left_w, min(left_crop.height, target_h - header_h - pad)))
    right_crop = right_crop.crop((0, 0, right_w, min(right_crop.height, target_h - header_h - pad)))

    draw.text((pad, 10), "Inline Card: Executive Morning Brief (A2UI v0.9)", fill=(16, 185, 129))
    draw.text((pad * 2 + left_w, 10), "Side Panel: Live Fleet Command Center (Canvas)", fill=(16, 185, 129))
    canvas.paste(left_crop, (pad, header_h))
    canvas.paste(right_crop, (pad * 2 + left_w, header_h))

    out = DOCS_IMAGES_DIR / "act1-a2ui-showcase.png"
    canvas.save(out, optimize=True)
    print(f"[media] wrote {out} ({out.stat().st_size} bytes)")


def _capture_portal_and_flow(browser, portal_port: int) -> None:
    page = browser.new_page(viewport={"width": 1200, "height": 780})
    errors: list[str] = []
    page.on("console", lambda m: errors.append(m.text) if m.type == "error" else None)
    page.on("pageerror", lambda e: errors.append(str(e)))

    # 1. Portal Tab 1 overview
    page.goto(f"http://127.0.0.1:{portal_port}/dashboard.html", wait_until="load")
    page.wait_for_timeout(300)
    portal_out = DOCS_IMAGES_DIR / "showcase-portal-overview.png"
    page.screenshot(path=str(portal_out))
    print(f"[media] wrote {portal_out} ({portal_out.stat().st_size} bytes)")

    # 2. Tab 5 Live Agent Flow GIF + Poster
    page.goto(f"http://127.0.0.1:{portal_port}/dashboard.html?tab=flow&sim=1&audit=1", wait_until="load")
    page.wait_for_timeout(1200)
    audit = page.evaluate("window.__cymbalFlowAudit()")
    assert audit["overlaps"] == 0 and not audit["overflow"], f"Flow audit failed: {audit}"

    frames: list[Image.Image] = []
    page.click("#flowReplayBtn")
    for _ in range(13):
        raw = page.screenshot()
        im = Image.open(io.BytesIO(raw)).convert("P", palette=Image.Palette.ADAPTIVE, colors=128)
        frames.append(im)
        page.wait_for_timeout(350)

    # Capture Act 3 Finance Drill-Down view as closing frames
    page.click('[data-flow-agent="finance"]')
    page.wait_for_timeout(450)
    fin_raw = page.screenshot()
    frames.append(Image.open(io.BytesIO(fin_raw)).convert("P", palette=Image.Palette.ADAPTIVE, colors=128))

    poster_out = DOCS_IMAGES_DIR / "live-agent-flow.png"
    page.click('[data-flow-agent="procurement"]')
    page.wait_for_timeout(300)
    page.screenshot(path=str(poster_out))
    print(f"[media] wrote {poster_out} ({poster_out.stat().st_size} bytes)")

    gif_out = DOCS_IMAGES_DIR / "live-agent-flow.gif"
    durations = [340] * (len(frames) - 1) + [1400]
    frames[0].save(
        gif_out,
        save_all=True,
        append_images=frames[1:],
        duration=durations,
        loop=0,
        optimize=True,
    )
    print(f"[media] wrote {gif_out} ({gif_out.stat().st_size} bytes)")
    assert not errors, f"Portal console errors: {errors}"
    page.close()


def _capture_mcp_canvas(browser, portal_port: int) -> None:
    page = browser.new_page(viewport={"width": 540, "height": 720})
    page.goto(f"http://127.0.0.1:{portal_port}/workbench.html", wait_until="load")
    page.wait_for_timeout(350)
    page.click('[data-testid="open-fleet-ops"]')
    page.wait_for_timeout(350)
    overflow = page.evaluate("document.documentElement.scrollWidth > window.innerWidth + 1")
    assert not overflow, "MCP Fleet Canvas overflowed 540px width"
    out = DOCS_IMAGES_DIR / "mcp-fleet-canvas.png"
    page.screenshot(path=str(out))
    print(f"[media] wrote {out} ({out.stat().st_size} bytes)")
    page.close()


def main() -> int:
    DOCS_IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    studio_port = _free_port()
    studio_proc = subprocess.Popen(
        [sys.executable, str(STUDIO_SCRIPT), "--port", str(studio_port)],
        cwd=str(REPO_ROOT),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )
    handler = functools.partial(_PortalMockHandler, directory=str(STATIC_DIR))
    httpd = socketserver.TCPServer(("127.0.0.1", 0), handler)
    portal_port = httpd.server_address[1]
    t = threading.Thread(target=httpd.serve_forever, daemon=True)
    t.start()

    try:
        _wait_port(studio_port)
        with sync_playwright() as p:
            browser = p.chromium.launch()
            _capture_act1_composite(browser, studio_port)
            _capture_portal_and_flow(browser, portal_port)
            _capture_mcp_canvas(browser, portal_port)
            browser.close()
    finally:
        httpd.shutdown()
        studio_proc.terminate()
        studio_proc.wait(timeout=5)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
