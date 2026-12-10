// SPDX-License-Identifier: Apache-2.0
import { useCallback, useEffect, useMemo, useState, type ReactElement } from "react";
import { A2uiProcessor, resolveValue, type A2uiComponent, type A2uiMessage } from "../../a2ui/processor";
import type { ToolName, ToolPayload } from "../../data/types";
import "../a2uiTheme.css";

const SURFACES = ["fleet_alerts", "compliance_brief", "quick_reorder"] as const;
const LABELS: Record<(typeof SURFACES)[number], string> = {
  fleet_alerts: "Fleet Alerts",
  compliance_brief: "Compliance Brief",
  quick_reorder: "Quick Reorder",
};

export interface A2uiSurfaceViewProps {
  invokeTool: (name: ToolName, args: Record<string, unknown>) => Promise<ToolPayload | null>;
  dark: boolean;
}

export function A2uiSurfaceView({ invokeTool, dark }: A2uiSurfaceViewProps) {
  const [surface, setSurface] = useState<(typeof SURFACES)[number]>("fleet_alerts");
  const [messages, setMessages] = useState<A2uiMessage[]>([]);
  const [status, setStatus] = useState<string>("");
  const [showJson, setShowJson] = useState(false);
  const prefersDark =
    typeof window !== "undefined" &&
    Boolean(window.matchMedia?.("(prefers-color-scheme: dark)").matches);

  const load = useCallback(async () => {
    const p = await invokeTool("render_a2ui_surface" as ToolName, { surface });
    const a = (p as unknown as { a2ui?: { messages: A2uiMessage[] } } | null)?.a2ui;
    setMessages(a?.messages ?? []);
  }, [invokeTool, surface]);
  useEffect(() => { void load().catch((e) => setStatus(String(e))); }, [load]);

  const proc = useMemo(() => new A2uiProcessor().process(messages), [messages]);
  const surf = proc.surfaces.get(surface);

  const act = async (ctx: Record<string, unknown>) => {
    setStatus("Submitting…");
    try {
      const r = await invokeTool("submit_store_purchase_order" as ToolName, ctx);
      setStatus(`Confirmed: ${(r as unknown as { order?: { po_id: string } })?.order?.po_id ?? "done"}`);
    } catch (e) { setStatus(`Failed: ${e instanceof Error ? e.message : e}`); }
  };

  const node = (id: string): ReactElement | null => {
    const c = surf?.components.get(id) as A2uiComponent | undefined;
    if (!c || !surf) return null;
    const v = (x: unknown) => resolveValue(x, surf.data) as string | number | undefined;
    const kids = (c.children ?? []).map((k) => <span key={k} style={{ display: "contents" }}>{node(k)}</span>);
    switch (c.component) {
      case "Card": return <div className="a2ui-card">{kids}</div>;
      case "Column": return <div className="a2ui-col">{kids}</div>;
      case "Row": return <div className="a2ui-row">{kids}</div>;
      case "Text": return <h3 className="a2ui-text">{String(v(c.text) ?? "")}</h3>;
      case "MetricTile": return <div className={`a2ui-tile tone-${c.tone ?? "info"}`}><b>{String(v(c.value))}</b><span>{String(v(c.label))}</span></div>;
      case "StatusPill": return <span className={`a2ui-pill tone-${c.tone ?? "info"}`}>{String(v(c.text))}</span>;
      case "BinGauge": { const pct = Number(v(c.percent) ?? 0); return <div className="a2ui-gauge"><div className="a2ui-gauge-top"><span>{String(v(c.label))}</span><span>{pct}%</span></div><div className="a2ui-track"><div className={`a2ui-fill ${pct <= 15 ? "tone-critical" : pct <= 30 ? "tone-warn" : "tone-ok"}`} style={{ width: `${pct}%` }} /></div><small>{String(v(c.detail) ?? "")}</small></div>; }
      case "ClauseSummaryRow": return <div className="a2ui-clause"><code>{String(v(c.code))}</code><span>{String(v(c.title))}</span><span className="a2ui-pill tone-warn">{String(v(c.flag) ?? "")}</span></div>;
      case "Button": { const ctx = (c.action as { event?: { context?: Record<string, unknown> } } | undefined)?.event?.context ?? {}; return <button type="button" className="a2ui-btn" onClick={() => void act(ctx)}>{String(c.label)}</button>; }
      default: return <div className="a2ui-unsupported">Unsupported: {c.component}</div>;
    }
  };

  return (
    <section className={`a2ui-root ${dark || prefersDark ? "a2ui-dark" : "a2ui-light"}`} data-testid="a2ui-view">
      <div className="a2ui-switch">
        {SURFACES.map((s) => <button key={s} type="button" data-surface={s} className={s === surface ? "on" : ""} onClick={() => setSurface(s)}>{LABELS[s]}</button>)}
        <span className="a2ui-badge">A2UI v1.0</span>
      </div>
      {surf ? node("root") : <p>Loading…</p>}
      {status && <p className="a2ui-status" role="status">{status}</p>}
      <details open={showJson} onToggle={(e) => setShowJson((e.target as HTMLDetailsElement).open)}>
        <summary>Inspect v1.0 JSON</summary>
        <pre>{JSON.stringify(messages, null, 2)}</pre>
      </details>
      {proc.errors.length > 0 && <pre className="a2ui-err">{proc.errors.join("\n")}</pre>}
    </section>
  );
}
