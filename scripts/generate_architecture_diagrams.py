#!/usr/bin/env python3
# Copyright 2026 Google LLC
# SPDX-License-Identifier: Apache-2.0
"""Generate GCP-style Retina architecture diagrams for Cymbal Coffee Roasters."""

from __future__ import annotations

import base64
import shutil
from pathlib import Path

from playwright.sync_api import sync_playwright

REPO_ROOT = Path(__file__).resolve().parent.parent
DOCS_IMAGES_DIR = REPO_ROOT / "docs" / "images"
STATIC_IMAGES_DIR = REPO_ROOT / "app" / "static" / "images"

SKILL_ASSETS_DIR = Path(
    "/var/home/wtg/.gemini/config/plugins/trd-presales/skills/architecture-diagram/assets"
)
GCP_ICONS_DIR = SKILL_ASSETS_DIR / "icons" / "gcp"
GENERIC_ICONS_DIR = SKILL_ASSETS_DIR / "icons" / "generic"
FONTS_DIR = SKILL_ASSETS_DIR / "fonts"


def _b64_data_uri(path: Path, mime: str) -> str:
    data = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:{mime};base64,{data}"


def _load_assets() -> dict[str, str]:
    assets: dict[str, str] = {}
    gcp_icons = {
        "cloud_run": GCP_ICONS_DIR / "cloud-run.svg",
        "vertex_ai": GCP_ICONS_DIR / "vertex-ai.svg",
        "bigquery": GCP_ICONS_DIR / "bigquery.svg",
        "cloud_sql": GCP_ICONS_DIR / "cloud-sql.svg",
        "cloud_logging": GCP_ICONS_DIR / "cloud-logging.svg",
        "firestore": GCP_ICONS_DIR / "firestore.svg",
        "secret_manager": GCP_ICONS_DIR / "secret-manager.svg",
        "iam": GCP_ICONS_DIR / "iam.svg",
        "iap": GCP_ICONS_DIR / "identity-aware-proxy.svg",
        "iot_core": GCP_ICONS_DIR / "iot-core.svg",
        "wif": GCP_ICONS_DIR / "workload-identity-pool.svg",
    }
    generic_icons = {
        "users": GENERIC_ICONS_DIR / "users.svg",
        "dashboard": GENERIC_ICONS_DIR / "dashboard.svg",
        "file": GENERIC_ICONS_DIR / "file.svg",
        "api": GENERIC_ICONS_DIR / "api.svg",
        "database": GENERIC_ICONS_DIR / "database.svg",
    }
    for key, path in {**gcp_icons, **generic_icons}.items():
        assets[key] = _b64_data_uri(path, "image/svg+xml")

    assets["font_heading"] = _b64_data_uri(
        FONTS_DIR / "SpaceGrotesk-Variable.ttf", "font/ttf"
    )
    assets["font_body"] = _b64_data_uri(
        FONTS_DIR / "ReadexPro-Variable.ttf", "font/ttf"
    )
    return assets


GEMINI_SPARKLE_SVG = """
<svg viewBox="0 0 28 28" width="26" height="26" xmlns="http://www.w3.org/2000/svg">
  <defs>
    <linearGradient id="gemGrad" x1="0%" y1="0%" x2="100%" y2="100%">
      <stop offset="0%" stop-color="#4285F4"/>
      <stop offset="55%" stop-color="#6B79EA"/>
      <stop offset="100%" stop-color="#9B72CB"/>
    </linearGradient>
  </defs>
  <path fill="url(#gemGrad)" d="M14 2C14.7 8.4 19.6 13.3 26 14C19.6 14.7 14.7 19.6 14 26C13.3 19.6 8.4 14.7 2 14C8.4 13.3 13.3 8.4 14 2Z"/>
</svg>
""".strip()


def _base_css(assets: dict[str, str]) -> str:
    return f"""
    @font-face {{
      font-family: 'Space Grotesk';
      src: url('{assets["font_heading"]}') format('truetype');
      font-weight: 400 700;
      font-style: normal;
    }}
    @font-face {{
      font-family: 'Readex Pro';
      src: url('{assets["font_body"]}') format('truetype');
      font-weight: 300 700;
      font-style: normal;
    }}
    * {{ box-sizing: border-box; margin: 0; padding: 0; }}
    html, body {{
      width: 1100px;
      height: 620px;
      overflow: hidden;
      background: #FFFFFF;
      color: #1F2937;
      font-family: 'Readex Pro', -apple-system, BlinkMacSystemFont, sans-serif;
    }}
    .canvas {{
      position: relative;
      width: 1100px;
      height: 620px;
      padding: 20px 26px 18px;
      background: linear-gradient(180deg, #FFFFFF 0%, #FAFBFD 100%);
      display: flex;
      flex-direction: column;
      gap: 12px;
    }}
    .top-bar {{
      display: flex;
      align-items: flex-start;
      justify-content: space-between;
      gap: 16px;
      z-index: 2;
    }}
    .title {{
      font-family: 'Space Grotesk', sans-serif;
      font-size: 21px;
      font-weight: 700;
      color: #111827;
      letter-spacing: -0.02em;
      line-height: 1.15;
    }}
    .subtitle {{
      margin-top: 3px;
      font-size: 11.5px;
      color: #4B5563;
      font-weight: 400;
    }}
    .legend {{
      display: flex;
      align-items: center;
      gap: 8px;
      flex-shrink: 0;
      padding-top: 2px;
    }}
    .pill {{
      display: inline-flex;
      align-items: center;
      gap: 5px;
      padding: 3px 9px;
      border-radius: 999px;
      font-size: 10px;
      font-weight: 600;
      letter-spacing: 0.02em;
      border: 1px solid #D1D5DB;
      background: #FFFFFF;
      color: #374151;
    }}
    .pill-live {{
      border-color: #A7F3D0;
      background: #ECFDF5;
      color: #065F46;
    }}
    .pill-phase2 {{
      border-style: dashed;
      border-color: #9CA3AF;
      background: #F9FAFB;
      color: #4B5563;
    }}
    .pill-sec {{
      border-color: #BFDBFE;
      background: #EFF6FF;
      color: #1E40AF;
    }}
    .dot {{
      width: 6px;
      height: 6px;
      border-radius: 999px;
      display: inline-block;
    }}
    .dot-live {{ background: #059669; }}
    .dot-phase2 {{ background: #6B7280; }}
    .dot-sec {{ background: #1A73E8; }}
    .badge {{
      display: inline-flex;
      align-items: center;
      padding: 2px 7px;
      border-radius: 999px;
      font-size: 9px;
      font-weight: 700;
      letter-spacing: 0.04em;
      text-transform: uppercase;
      white-space: nowrap;
    }}
    .badge-live {{ background: #D1FAE5; color: #065F46; border: 1px solid #6EE7B7; }}
    .badge-phase2 {{ background: #F3F4F6; color: #4B5563; border: 1px dashed #9CA3AF; }}
    .badge-blue {{ background: #DBEAFE; color: #1E40AF; border: 1px solid #93C5FD; }}
    .badge-purple {{ background: #EDE9FE; color: #5B21B6; border: 1px solid #C4B5FD; }}
    svg.connectors {{
      position: absolute;
      inset: 0;
      width: 1100px;
      height: 620px;
      pointer-events: none;
      z-index: 3;
    }}
    """


def build_unified_architecture_html(assets: dict[str, str]) -> str:
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<style>
{_base_css(assets)}
.grid-main {{
  position: relative;
  z-index: 2;
  flex: 1;
  display: grid;
  grid-template-columns: 196px minmax(0, 1fr) 196px;
  gap: 20px;
  min-height: 0;
  width: 100%;
}}
.zone {{
  min-width: 0;
  border-radius: 14px;
  padding: 11px;
  display: flex;
  flex-direction: column;
  gap: 9px;
}}
.zone-sources {{
  background: #F8FAFC;
  border: 1.5px solid #CBD5E1;
}}
.zone-gcp {{
  background: #F3F8FF;
  border: 1.5px solid #93C5FD;
  justify-content: space-between;
}}
.zone-ge {{
  background: #F6F4FF;
  border: 1.5px solid #C4B5FD;
  justify-content: space-between;
}}
.zone-header {{
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding-bottom: 4px;
  border-bottom: 1px solid rgba(148, 163, 184, 0.3);
}}
.zone-title {{
  font-family: 'Space Grotesk', sans-serif;
  font-size: 11.5px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.05em;
  color: #1E3A8A;
}}
.zone-sources .zone-title {{ color: #334155; }}
.zone-ge .zone-title {{ color: #5B21B6; }}
.zone-sub {{
  font-size: 9.5px;
  font-weight: 600;
  color: #64748B;
}}
.col-stack {{
  display: flex;
  flex-direction: column;
  gap: 10px;
  flex: 1;
  justify-content: center;
}}
.card {{
  background: #FFFFFF;
  border: 1.5px solid #E2E8F0;
  border-radius: 11px;
  padding: 10px 11px;
  box-shadow: 0 2px 6px rgba(15, 23, 42, 0.05);
  display: flex;
  flex-direction: column;
  gap: 6px;
}}
.card-live {{
  border-color: #93C5FD;
}}
.card-planned {{
  border-style: dashed;
  border-color: #94A3B8;
  background: #FAFBFD;
}}
.card-ge {{
  border-color: #DDD6FE;
}}
.card-head {{
  display: flex;
  align-items: flex-start;
  gap: 8px;
}}
.icon-box {{
  width: 28px;
  height: 28px;
  border-radius: 7px;
  background: #F8FAFC;
  border: 1px solid #E2E8F0;
  display: flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
  padding: 3px;
}}
.icon-box img {{
  width: 20px;
  height: 20px;
  object-fit: contain;
}}
.card-title-wrap {{
  flex: 1;
  min-width: 0;
}}
.card-title {{
  font-family: 'Space Grotesk', sans-serif;
  font-size: 12.5px;
  font-weight: 700;
  color: #0F172A;
  line-height: 1.2;
}}
.card-role {{
  font-size: 9.8px;
  font-weight: 600;
  color: #1A73E8;
  margin-top: 1px;
}}
.card-planned .card-role {{ color: #4B5563; }}
.card-ge .card-role {{ color: #6D28D9; }}
.card-desc {{
  font-size: 10px;
  line-height: 1.38;
  color: #475569;
}}
.card-foot {{
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  margin-top: 1px;
}}
.gcp-services-row {{
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 12px;
}}
.gcp-data-row {{
  display: grid;
  grid-template-columns: repeat(2, 1fr);
  gap: 12px;
}}
.platform-strip {{
  background: #FFFFFF;
  border: 1px solid #BFDBFE;
  border-radius: 9px;
  padding: 6px 9px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  min-width: 0;
}}
.platform-label {{
  font-size: 9px;
  font-weight: 700;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: #1E40AF;
  white-space: nowrap;
}}
.mini-chips {{
  display: flex;
  align-items: center;
  gap: 5px;
  flex-wrap: nowrap;
}}
.mini-chip {{
  display: inline-flex;
  align-items: center;
  gap: 3px;
  padding: 2px 5px;
  border-radius: 5px;
  background: #F8FAFC;
  border: 1px solid #E2E8F0;
  font-size: 8.8px;
  font-weight: 600;
  color: #334155;
  white-space: nowrap;
}}
.mini-chip img {{
  width: 11px;
  height: 11px;
}}
.meta-note {{
  font-size: 9.5px;
  color: #5B21B6;
  background: #EDE9FE;
  border: 1px solid #DDD6FE;
  border-radius: 8px;
  padding: 7px 9px;
  line-height: 1.35;
}}
</style>
</head>
<body>
<div class="canvas" id="canvas">
  <div class="top-bar">
    <div>
      <div class="title">Cymbal Coffee Roasters — Unified Enterprise Architecture</div>
      <div class="subtitle">1 Synthetic Coffee-as-a-Service Enterprise (650+ Shops · 4 Regions · 12 Regional Hubs) on Google Cloud + Gemini Enterprise</div>
    </div>
    <div class="legend">
      <span class="pill pill-live"><span class="dot dot-live"></span>Live in Production</span>
      <span class="pill pill-phase2"><span class="dot dot-phase2"></span>Phase 2 Finance Blueprint</span>
      <span class="pill pill-sec"><span class="dot dot-sec"></span>IAM / IAP / WIF</span>
    </div>
  </div>

  <div class="grid-main">
    <!-- LEFT: Enterprise Sources & Hubs -->
    <section class="zone zone-sources">
      <div class="zone-header">
        <span class="zone-title">Enterprise Sources</span>
        <span class="zone-sub">12 Hubs</span>
      </div>
      <div class="col-stack">
        <div class="card" id="src-iot">
          <div class="card-head">
            <div class="icon-box"><img src="{assets["iot_core"]}" alt="IoT"/></div>
            <div class="card-title-wrap">
              <div class="card-title">IoT Telemetry &amp; POS</div>
              <div class="card-role">4 Regions · 650+ Shops</div>
            </div>
          </div>
          <div class="card-desc">Auto-wake bean/milk bins, 6-mo spend &amp; consumption, 15m idle spin-down.</div>
        </div>

        <div class="card" id="src-sop">
          <div class="card-head">
            <div class="icon-box"><img src="{assets["file"]}" alt="SOPs"/></div>
            <div class="card-title-wrap">
              <div class="card-title">SOPs &amp; Skills Catalog</div>
              <div class="card-role">CSOP / CGMP + SKILL.md</div>
            </div>
          </div>
          <div class="card-desc">Regulated .docx SOPs, Clause DB &amp; 4 packaged Gemini Enterprise skills.</div>
        </div>

        <div class="card" id="src-portal">
          <div class="card-head">
            <div class="icon-box"><img src="{assets["dashboard"]}" alt="Portal"/></div>
            <div class="card-title-wrap">
              <div class="card-title">Showcase Portal</div>
              <div class="card-role">Cloud Run + IAP Auth</div>
            </div>
          </div>
          <div class="card-desc">4-tab enterprise portal with live brief KPIs, prompt launcher &amp; sim controls.</div>
        </div>
      </div>
    </section>

    <!-- CENTER: Google Cloud Project -->
    <section class="zone zone-gcp">
      <div class="zone-header">
        <span class="zone-title">Google Cloud Project · gemini-ent-playground</span>
        <span class="zone-sub">us-central1 · WIF CI/CD</span>
      </div>

      <div class="gcp-services-row">
        <div class="card card-live" id="gcp-act1">
          <div class="card-head">
            <div class="icon-box"><img src="{assets["cloud_run"]}" alt="Cloud Run"/></div>
            <div class="card-title-wrap">
              <div class="card-title">Act 1 · Procurement</div>
              <div class="card-role">Cloud Run · ADK + A2A</div>
            </div>
          </div>
          <div class="card-desc">14 ADK tools, A2UI v0.9 + Canvas Command Center, IAM-only (--no-iap).</div>
          <div class="card-foot">
            <span class="badge badge-live">Live</span>
            <span class="zone-sub">6 /api/operations/*</span>
          </div>
        </div>

        <div class="card card-live" id="gcp-act2">
          <div class="card-head">
            <div class="icon-box"><img src="{assets["cloud_run"]}" alt="Cloud Run"/></div>
            <div class="card-title-wrap">
              <div class="card-title">Act 2 · Compliance</div>
              <div class="card-role">Cloud Run · MCP App</div>
            </div>
          </div>
          <div class="card-desc">21 SEP-1865 tools, .docx redline export, A2UI v1.0 &amp; live skill:// MCP.</div>
          <div class="card-foot">
            <span class="badge badge-live">Live</span>
            <span class="zone-sub">/mcp StreamableHTTP</span>
          </div>
        </div>

        <div class="card card-planned" id="gcp-act3">
          <div class="card-head">
            <div class="icon-box"><img src="{assets["vertex_ai"]}" alt="Vertex AI"/></div>
            <div class="card-title-wrap">
              <div class="card-title">Act 3 · Finance &amp; AR</div>
              <div class="card-role">Vertex AI Agent Engine</div>
            </div>
          </div>
          <div class="card-desc">Executive Insights orchestrator + AR, Invoice Audit &amp; Reporting sub-agents.</div>
          <div class="card-foot">
            <span class="badge badge-phase2">Phase 2</span>
            <span class="zone-sub">12 Finance tools</span>
          </div>
        </div>
      </div>

      <div class="gcp-data-row">
        <div class="card card-live" id="data-ops">
          <div class="card-head">
            <div class="icon-box"><img src="{assets["cloud_sql"]}" alt="Ops DB"/></div>
            <div class="card-title-wrap">
              <div class="card-title">Operational &amp; Clause Store</div>
              <div class="card-role">SQLite / Cloud SQL · Shared Entity Keys</div>
            </div>
          </div>
          <div class="card-desc">12 hubs, 6-mo history, PO-CYMBAL-* ledger, 7 suppliers, SOP clauses &amp; onboarding.</div>
        </div>

        <div class="card card-planned" id="data-bq">
          <div class="card-head">
            <div class="icon-box"><img src="{assets["bigquery"]}" alt="BigQuery"/></div>
            <div class="card-title-wrap">
              <div class="card-title">Enterprise Finance Warehouse</div>
              <div class="card-role">BigQuery · cymbal_finance (Phase 2)</div>
            </div>
          </div>
          <div class="card-desc">10 read-only revenue, AR &amp; invoice tables + ar.approver guarded stg_credit_memos.</div>
        </div>
      </div>

      <div class="platform-strip" id="platform-strip">
        <span class="platform-label">Governance</span>
        <div class="mini-chips">
          <span class="mini-chip"><img src="{assets["wif"]}" alt="WIF"/>WIF CI/CD</span>
          <span class="mini-chip"><img src="{assets["iam"]}" alt="IAM"/>IAM</span>
          <span class="mini-chip"><img src="{assets["iap"]}" alt="IAP"/>IAP SSO</span>
          <span class="mini-chip"><img src="{assets["secret_manager"]}" alt="Secrets"/>Secrets</span>
          <span class="mini-chip"><img src="{assets["cloud_logging"]}" alt="Logging"/>Cloud Logging</span>
          <span class="mini-chip"><img src="{assets["firestore"]}" alt="Firestore"/>Firestore Audit</span>
        </div>
      </div>
    </section>

    <!-- RIGHT: Gemini Enterprise Consumption Surface -->
    <section class="zone zone-ge">
      <div class="zone-header">
        <span class="zone-title">Consumption Surface</span>
        <span class="zone-sub">SaaS UI</span>
      </div>
      <div class="col-stack">
        <div class="card card-ge" id="ge-engine">
          <div class="card-head">
            <div class="icon-box">{GEMINI_SPARKLE_SVG}</div>
            <div class="card-title-wrap">
              <div class="card-title">Gemini Enterprise</div>
              <div class="card-role">cymbal-coffee-ge</div>
            </div>
          </div>
          <div class="card-desc">A2A Chat &amp; Canvas, MCP Apps cards, Workflow Builder chains &amp; uploaded Skills.</div>
          <div class="card-foot">
            <span class="badge badge-purple">Discovery Engine SA</span>
          </div>
        </div>

        <div class="card card-ge" id="ge-users">
          <div class="card-head">
            <div class="icon-box"><img src="{assets["users"]}" alt="Users"/></div>
            <div class="card-title-wrap">
              <div class="card-title">Workforce Users</div>
              <div class="card-role">Ops · Quality · Finance</div>
            </div>
          </div>
          <div class="card-desc">Google SSO access to chat, inline approvals, Light/Dark UI &amp; .docx downloads.</div>
        </div>

        <div class="meta-note">
          <strong>Runtime boundary:</strong> Custom agents, MCP servers &amp; data stay inside GCP; Gemini Enterprise renders A2A/MCP surfaces.
        </div>
      </div>
    </section>
  </div>

  <svg class="connectors" id="connectors" viewBox="0 0 1100 620" xmlns="http://www.w3.org/2000/svg">
    <defs>
      <marker id="arrow-blue" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
        <path d="M 0 1 L 10 5 L 0 9 z" fill="#1A73E8"/>
      </marker>
      <marker id="arrow-slate" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
        <path d="M 0 1 L 10 5 L 0 9 z" fill="#64748B"/>
      </marker>
      <marker id="arrow-purple" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
        <path d="M 0 1 L 10 5 L 0 9 z" fill="#7C3AED"/>
      </marker>
    </defs>
  </svg>
</div>

<script>
window.addEventListener('DOMContentLoaded', () => {{
  const svg = document.getElementById('connectors');
  const canvas = document.getElementById('canvas').getBoundingClientRect();

  function box(id) {{
    const r = document.getElementById(id).getBoundingClientRect();
    return {{
      left: r.left - canvas.left,
      right: r.right - canvas.left,
      top: r.top - canvas.top,
      bottom: r.bottom - canvas.top,
      cx: (r.left + r.right) / 2 - canvas.left,
      cy: (r.top + r.bottom) / 2 - canvas.top,
    }};
  }}

  function addPath(d, color, marker, dashed = false) {{
    const p = document.createElementNS('http://www.w3.org/2000/svg', 'path');
    p.setAttribute('d', d);
    p.setAttribute('fill', 'none');
    p.setAttribute('stroke', color);
    p.setAttribute('stroke-width', '1.8');
    p.setAttribute('stroke-linecap', 'round');
    if (dashed) p.setAttribute('stroke-dasharray', '4 3');
    if (marker) p.setAttribute('marker-end', `url(#${{marker}})`);
    svg.appendChild(p);
  }}

  function hCurve(x1, y1, x2, y2, color, marker, dashed = false) {{
    const mx = (x1 + x2) / 2;
    addPath(`M ${{x1}} ${{y1}} C ${{mx}} ${{y1}}, ${{mx}} ${{y2}}, ${{x2}} ${{y2}}`, color, marker, dashed);
  }}

  const iot = box('src-iot');
  const sop = box('src-sop');
  const portal = box('src-portal');
  const act1 = box('gcp-act1');
  const act2 = box('gcp-act2');
  const act3 = box('gcp-act3');
  const ops = box('data-ops');
  const bq = box('data-bq');
  const ge = box('ge-engine');
  const users = box('ge-users');

  // Sources -> GCP (cleanly enter GCP cards without crossing over cards)
  hCurve(iot.right + 2, iot.cy, act1.left - 3, act1.cy, '#1A73E8', 'arrow-blue');
  // Route SOPs cleanly through the horizontal corridor between top service row and data row
  const midY = (act1.bottom + ops.top) / 2;
  addPath(
    `M ${{sop.right + 2}} ${{sop.cy}} L ${{act1.left - 8}} ${{sop.cy}} L ${{act1.left - 8}} ${{midY}} L ${{act2.cx - 26}} ${{midY}} L ${{act2.cx - 26}} ${{act2.bottom + 3}}`,
    '#1A73E8',
    'arrow-blue'
  );
  hCurve(portal.right + 2, portal.cy, ops.left - 3, ops.cy + 10, '#64748B', 'arrow-slate');

  // Services <-> Data Spine
  addPath(`M ${{act1.cx}} ${{act1.bottom + 2}} L ${{act1.cx}} ${{ops.top - 3}}`, '#1A73E8', 'arrow-blue');
  addPath(`M ${{act2.cx + 18}} ${{act2.bottom + 2}} L ${{ops.right - 28}} ${{ops.top - 3}}`, '#1A73E8', 'arrow-blue');
  addPath(`M ${{act3.cx}} ${{act3.bottom + 2}} L ${{act3.cx}} ${{bq.top - 3}}`, '#64748B', 'arrow-slate', true);

  // GCP -> Gemini Enterprise via clean right-side vertical bus (zero card crossings!)
  const busX = act3.right + 12;
  addPath(`M ${{act1.right + 2}} ${{act1.top + 14}} L ${{act1.right + 6}} ${{act1.top - 10}} L ${{busX}} ${{act1.top - 10}} L ${{busX}} ${{ge.cy - 14}}`, '#7C3AED', null);
  addPath(`M ${{act2.right + 2}} ${{act2.top + 14}} L ${{act2.right + 6}} ${{act2.top - 10}}`, '#7C3AED', null);
  addPath(`M ${{act3.right + 2}} ${{act3.cy}} L ${{busX}} ${{act3.cy}}`, '#64748B', null, true);
  hCurve(busX, ge.cy - 4, ge.left - 3, ge.cy - 4, '#7C3AED', 'arrow-purple');
  addPath(`M ${{ge.cx}} ${{ge.bottom + 2}} L ${{ge.cx}} ${{users.top - 3}}`, '#7C3AED', 'arrow-purple');
}});
</script>
</body>
</html>
"""


def build_agent_topology_html(assets: dict[str, str]) -> str:
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8" />
<style>
{_base_css(assets)}
.strip-top {{
  position: relative;
  z-index: 2;
  background: #F6F4FF;
  border: 1.5px solid #C4B5FD;
  border-radius: 12px;
  padding: 9px 14px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
}}
.strip-brand {{
  display: flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}}
.strip-brand-title {{
  font-family: 'Space Grotesk', sans-serif;
  font-size: 12.5px;
  font-weight: 700;
  color: #4C1D95;
}}
.entry-pills {{
  display: grid;
  grid-template-columns: repeat(4, 1fr);
  gap: 8px;
  flex: 1;
}}
.entry-pill {{
  background: #FFFFFF;
  border: 1px solid #DDD6FE;
  border-radius: 8px;
  padding: 5px 8px;
}}
.entry-pill-title {{
  font-family: 'Space Grotesk', sans-serif;
  font-size: 10.5px;
  font-weight: 700;
  color: #1F2937;
}}
.entry-pill-sub {{
  font-size: 9.2px;
  color: #6B7280;
  margin-top: 1px;
}}
.acts-grid {{
  position: relative;
  z-index: 2;
  flex: 1;
  display: grid;
  grid-template-columns: repeat(3, 1fr);
  gap: 16px;
  min-height: 0;
}}
.act-col {{
  border-radius: 13px;
  padding: 11px 12px;
  display: flex;
  flex-direction: column;
  gap: 8px;
  background: #F4F8FF;
  border: 1.5px solid #93C5FD;
}}
.act-col-planned {{
  background: #F8FAFC;
  border-style: dashed;
  border-color: #94A3B8;
}}
.act-head {{
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}}
.act-head-left {{
  display: flex;
  align-items: center;
  gap: 7px;
}}
.act-head-left img {{
  width: 20px;
  height: 20px;
}}
.act-title {{
  font-family: 'Space Grotesk', sans-serif;
  font-size: 13px;
  font-weight: 700;
  color: #0F172A;
}}
.agent-box {{
  background: #FFFFFF;
  border: 1.5px solid #BFDBFE;
  border-radius: 9px;
  padding: 8px 10px;
}}
.act-col-planned .agent-box {{
  border-color: #CBD5E1;
}}
.agent-name {{
  font-family: 'Space Grotesk', sans-serif;
  font-size: 11.5px;
  font-weight: 700;
  color: #1E3A8A;
}}
.act-col-planned .agent-name {{ color: #334155; }}
.agent-sub {{
  font-size: 9.5px;
  color: #475569;
  margin-top: 2px;
}}
.tool-list {{
  display: flex;
  flex-direction: column;
  gap: 6px;
  flex: 1;
}}
.tool-row {{
  background: #FFFFFF;
  border: 1px solid #E2E8F0;
  border-radius: 8px;
  padding: 6px 9px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}}
.tool-row-title {{
  font-size: 10.5px;
  font-weight: 700;
  color: #1E293B;
}}
.tool-row-desc {{
  font-size: 9.3px;
  color: #64748B;
  margin-top: 1px;
}}
.tool-count {{
  font-family: 'Space Grotesk', sans-serif;
  font-size: 10px;
  font-weight: 700;
  padding: 2px 7px;
  border-radius: 999px;
  background: #EFF6FF;
  color: #1D4ED8;
  border: 1px solid #BFDBFE;
  white-space: nowrap;
}}
.tool-count-warn {{
  background: #FEF3C7;
  color: #92400E;
  border-color: #FCD34D;
}}
.output-bar {{
  background: #ECFDF5;
  border: 1px solid #A7F3D0;
  border-radius: 8px;
  padding: 6px 9px;
  font-size: 9.8px;
  font-weight: 600;
  color: #065F46;
}}
.act-col-planned .output-bar {{
  background: #F1F5F9;
  border-color: #CBD5E1;
  color: #334155;
}}
.spine-bar {{
  position: relative;
  z-index: 2;
  background: #0F172A;
  color: #F8FAFC;
  border-radius: 11px;
  padding: 9px 12px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}}
.spine-left {{
  display: flex;
  align-items: center;
  gap: 7px;
  flex-shrink: 0;
}}
.spine-left img {{
  width: 17px;
  height: 17px;
  filter: brightness(0) invert(1);
}}
.spine-title {{
  font-family: 'Space Grotesk', sans-serif;
  font-size: 11px;
  font-weight: 700;
  color: #34D399;
}}
.spine-chips {{
  display: flex;
  align-items: center;
  gap: 5px;
  flex-wrap: nowrap;
}}
.spine-chip {{
  padding: 3px 6px;
  border-radius: 6px;
  background: #1E293B;
  border: 1px solid #334155;
  font-size: 9.3px;
  font-weight: 600;
  color: #E2E8F0;
  white-space: nowrap;
}}
</style>
</head>
<body>
<div class="canvas" id="canvas">
  <div class="top-bar">
    <div>
      <div class="title">Cymbal Coffee Roasters — Multi-Agent &amp; Composable Tool Topology</div>
      <div class="subtitle">Shared 1-Company Entity Spine Powering Reusable Tools Across Chat, MCP Apps &amp; Agent Workflow Builder</div>
    </div>
    <div class="legend">
      <span class="pill pill-live"><span class="dot dot-live"></span>35 Live Tools + 4 Skills</span>
      <span class="pill pill-phase2"><span class="dot dot-phase2"></span>12 Phase 2 Finance Tools</span>
    </div>
  </div>

  <!-- TOP: Gemini Enterprise Entry Points -->
  <div class="strip-top" id="ge-strip">
    <div class="strip-brand">
      {GEMINI_SPARKLE_SVG}
      <span class="strip-brand-title">Gemini Enterprise Surfaces</span>
    </div>
    <div class="entry-pills">
      <div class="entry-pill" id="entry-1">
        <div class="entry-pill-title">Conversational Chat + Canvas</div>
        <div class="entry-pill-sub">A2UI v0.9 + Live Command Center</div>
      </div>
      <div class="entry-pill" id="entry-2">
        <div class="entry-pill-title">MCP Apps Workbench</div>
        <div class="entry-pill-sub">Focused Cards + 4-Tab .docx Studio</div>
      </div>
      <div class="entry-pill" id="entry-3">
        <div class="entry-pill-title">Agent Workflow Builder</div>
        <div class="entry-pill-sub">Cross-Act Composable Tool Chains</div>
      </div>
      <div class="entry-pill" id="entry-4">
        <div class="entry-pill-title">Live Skills Catalog</div>
        <div class="entry-pill-sub">4 SKILL.md + skill://cymbal/* MCP</div>
      </div>
    </div>
  </div>

  <!-- MIDDLE: Three Parallel Act Columns -->
  <div class="acts-grid">
    <!-- Act 1 -->
    <section class="act-col" id="col-act1">
      <div class="act-head">
        <div class="act-head-left">
          <img src="{assets["cloud_run"]}" alt="Act 1"/>
          <span class="act-title">Act 1 · Procurement &amp; Ops</span>
        </div>
        <span class="badge badge-live">Live</span>
      </div>
      <div class="agent-box">
        <div class="agent-name">cymbal_coffee_procurement_agent</div>
        <div class="agent-sub">ADK + A2A Protocol · Auto-wake 15m idle sim</div>
      </div>
      <div class="tool-list">
        <div class="tool-row">
          <div>
            <div class="tool-row-title">Telemetry &amp; Anomaly Tools</div>
            <div class="tool-row-desc">Bin levels, Vega charts, sensor sim, equipment scan</div>
          </div>
          <span class="tool-count">4 ADK</span>
        </div>
        <div class="tool-row">
          <div>
            <div class="tool-row-title">Procurement &amp; Notifications</div>
            <div class="tool-row-desc">Burn velocity, create PO, manager &amp; SMS/Slack alerts</div>
          </div>
          <span class="tool-count">4 ADK</span>
        </div>
        <div class="tool-row">
          <div>
            <div class="tool-row-title">Business Ops &amp; Equipment SOPs</div>
            <div class="tool-row-desc">Morning brief, onboarding, SLAs, PM, churn, SOPs</div>
          </div>
          <span class="tool-count">6 ADK + 6 REST</span>
        </div>
      </div>
      <div class="output-bar">Outputs: 6 A2UI v0.9 Cards + Canvas Command Center</div>
    </section>

    <!-- Act 2 -->
    <section class="act-col" id="col-act2">
      <div class="act-head">
        <div class="act-head-left">
          <img src="{assets["api"]}" alt="Act 2"/>
          <span class="act-title">Act 2 · Compliance &amp; Skills</span>
        </div>
        <span class="badge badge-live">Live</span>
      </div>
      <div class="agent-box">
        <div class="agent-name">cymbal-compliance-mcp</div>
        <div class="agent-sub">SEP-1865 StreamableHTTP /mcp · Light/Dark UI</div>
      </div>
      <div class="tool-list">
        <div class="tool-row">
          <div>
            <div class="tool-row-title">Clause &amp; .docx Redline Engine</div>
            <div class="tool-row-desc">Queue, propose/commit edits, impact scan, .docx export</div>
          </div>
          <span class="tool-count">10 MCP</span>
        </div>
        <div class="tool-row">
          <div>
            <div class="tool-row-title">Fleet Ops, Stores &amp; Equip SOPs</div>
            <div class="tool-row-desc">12-hub lookup, POs, CSOP/CGMP &amp; onboarding gates</div>
          </div>
          <span class="tool-count">7 MCP</span>
        </div>
        <div class="tool-row">
          <div>
            <div class="tool-row-title">Live Skills Over MCP &amp; A2UI v1.0</div>
            <div class="tool-row-desc">list/get/update_cymbal_skill + render_a2ui_surface</div>
          </div>
          <span class="tool-count">4 MCP</span>
        </div>
      </div>
      <div class="output-bar">Outputs: Focused Inline Cards + 4-Tab .docx Workbench</div>
    </section>

    <!-- Act 3 -->
    <section class="act-col act-col-planned" id="col-act3">
      <div class="act-head">
        <div class="act-head-left">
          <img src="{assets["vertex_ai"]}" alt="Act 3"/>
          <span class="act-title">Act 3 · Finance &amp; AR Suite</span>
        </div>
        <span class="badge badge-phase2">Phase 2</span>
      </div>
      <div class="agent-box">
        <div class="agent-name">Executive Insights Agent (AgentTool)</div>
        <div class="agent-sub">Call-and-Return orchestrator across 3 finance specialists</div>
      </div>
      <div class="tool-list">
        <div class="tool-row">
          <div>
            <div class="tool-row-title">AR &amp; Collections Sub-Agent</div>
            <div class="tool-row-desc">Aging buckets, at-risk accounts, collection actions</div>
          </div>
          <span class="tool-count">Read-Only</span>
        </div>
        <div class="tool-row">
          <div>
            <div class="tool-row-title">Invoice &amp; Billing Audit Sub-Agent</div>
            <div class="tool-row-desc">Anomaly scan + issue_credit_memo -&gt; stg_credit_memos</div>
          </div>
          <span class="tool-count tool-count-warn">ar.approver</span>
        </div>
        <div class="tool-row">
          <div>
            <div class="tool-row-title">Finance Reporting Sub-Agent</div>
            <div class="tool-row-desc">Revenue by region, unit margin &amp; cash flow trends</div>
          </div>
          <span class="tool-count">Read-Only</span>
        </div>
      </div>
      <div class="output-bar">Outputs: 11 BigQuery Reads + 1 Guarded Staging Write</div>
    </section>
  </div>

  <!-- BOTTOM: Unified 1-Company Data Spine -->
  <div class="spine-bar" id="spine-bar">
    <div class="spine-left">
      <img src="{assets["database"]}" alt="Spine"/>
      <span class="spine-title">Shared 1-Company Entity Spine</span>
    </div>
    <div class="spine-chips">
      <span class="spine-chip">4 Regions (US West · Canada &amp; NE · US Central · LATAM)</span>
      <span class="spine-chip">12 Hubs (#101-#402)</span>
      <span class="spine-chip">7 Suppliers</span>
      <span class="spine-chip">6 Franchise Accounts</span>
      <span class="spine-chip">PO-CYMBAL-*</span>
      <span class="spine-chip">CSOP / CGMP IDs</span>
    </div>
  </div>

  <svg class="connectors" id="connectors" viewBox="0 0 1100 620" xmlns="http://www.w3.org/2000/svg">
    <defs>
      <marker id="arrow-purple" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
        <path d="M 0 1 L 10 5 L 0 9 z" fill="#7C3AED"/>
      </marker>
      <marker id="arrow-emerald" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
        <path d="M 0 1 L 10 5 L 0 9 z" fill="#059669"/>
      </marker>
      <marker id="arrow-slate" viewBox="0 0 10 10" refX="8" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse">
        <path d="M 0 1 L 10 5 L 0 9 z" fill="#64748B"/>
      </marker>
    </defs>
  </svg>
</div>

<script>
window.addEventListener('DOMContentLoaded', () => {{
  const svg = document.getElementById('connectors');
  const canvas = document.getElementById('canvas').getBoundingClientRect();

  function box(id) {{
    const r = document.getElementById(id).getBoundingClientRect();
    return {{
      top: r.top - canvas.top,
      bottom: r.bottom - canvas.top,
      cx: (r.left + r.right) / 2 - canvas.left,
    }};
  }}

  function vLine(x, y1, y2, color, marker, dashed = false) {{
    const p = document.createElementNS('http://www.w3.org/2000/svg', 'path');
    p.setAttribute('d', `M ${{x}} ${{y1}} L ${{x}} ${{y2}}`);
    p.setAttribute('fill', 'none');
    p.setAttribute('stroke', color);
    p.setAttribute('stroke-width', '1.8');
    if (dashed) p.setAttribute('stroke-dasharray', '4 3');
    p.setAttribute('marker-end', `url(#${{marker}})`);
    svg.appendChild(p);
  }}

  const strip = box('ge-strip');
  const c1 = box('col-act1');
  const c2 = box('col-act2');
  const c3 = box('col-act3');
  const spine = box('spine-bar');

  vLine(c1.cx, strip.bottom + 2, c1.top - 3, '#7C3AED', 'arrow-purple');
  vLine(c2.cx, strip.bottom + 2, c2.top - 3, '#7C3AED', 'arrow-purple');
  vLine(c3.cx, strip.bottom + 2, c3.top - 3, '#64748B', 'arrow-slate', true);

  vLine(c1.cx, c1.bottom + 2, spine.top - 3, '#059669', 'arrow-emerald');
  vLine(c2.cx, c2.bottom + 2, spine.top - 3, '#059669', 'arrow-emerald');
  vLine(c3.cx, c3.bottom + 2, spine.top - 3, '#64748B', 'arrow-slate', true);
}});
</script>
</body>
</html>
"""


def main() -> int:
    assets = _load_assets()
    DOCS_IMAGES_DIR.mkdir(parents=True, exist_ok=True)
    STATIC_IMAGES_DIR.mkdir(parents=True, exist_ok=True)

    specs = [
        (
            "cymbal-unified-architecture.png",
            build_unified_architecture_html(assets),
        ),
        (
            "cymbal-agent-tool-topology.png",
            build_agent_topology_html(assets),
        ),
    ]

    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(
            viewport={"width": 1100, "height": 620},
            device_scale_factor=2,
        )
        for filename, html in specs:
            page.set_content(html, wait_until="load")
            page.wait_for_timeout(150)
            docs_out = DOCS_IMAGES_DIR / filename
            static_out = STATIC_IMAGES_DIR / filename
            page.screenshot(path=str(docs_out))
            shutil.copy2(docs_out, static_out)
            print(f"[diagrams] wrote {docs_out} and {static_out} ({docs_out.stat().st_size} bytes)")
        browser.close()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
