// SPDX-License-Identifier: Apache-2.0
/** Tiny local A2UI v1.0 processor (RFC-6901 pointers, {"@path"} bindings).
 *  Used instead of @a2ui/web_core's MessageProcessor to keep the bundle/ESM risk-free; same JSON contract. */
export interface A2uiMessage { version: string; createSurface?: { surfaceId: string; catalogId: string }; updateComponents?: { surfaceId: string; components: A2uiComponent[] }; updateDataModel?: { surfaceId: string; path?: string; value?: unknown } }
export interface A2uiComponent { id: string; component: string; children?: string[]; [k: string]: unknown }
export interface SurfaceState { surfaceId: string; catalogId: string; components: Map<string, A2uiComponent>; data: Record<string, unknown> }

export class A2uiProcessor {
  surfaces = new Map<string, SurfaceState>();
  errors: string[] = [];
  process(messages: A2uiMessage[]): this {
    for (const m of messages) {
      if (m.version !== "v1.0") this.errors.push(`bad version ${m.version}`);
      if (m.createSurface) this.surfaces.set(m.createSurface.surfaceId, { surfaceId: m.createSurface.surfaceId, catalogId: m.createSurface.catalogId, components: new Map(), data: {} });
      const uc = m.updateComponents;
      if (uc) { const s = this.surfaces.get(uc.surfaceId); if (!s) this.errors.push(`no surface ${uc.surfaceId}`); else for (const c of uc.components) s.components.set(c.id, c); }
      const ud = m.updateDataModel;
      if (ud) { const s = this.surfaces.get(ud.surfaceId); if (!s) this.errors.push(`no surface ${ud.surfaceId}`); else setPointer(s, ud.path ?? "/", ud.value); }
    }
    return this;
  }
}

function setPointer(s: SurfaceState, path: string, value: unknown) {
  if (path === "/" || path === "") { s.data = (value ?? {}) as Record<string, unknown>; return; }
  const parts = path.split("/").slice(1).map((p) => p.replace(/~1/g, "/").replace(/~0/g, "~"));
  let cur: any = s.data;
  for (const p of parts.slice(0, -1)) { cur[p] ??= {}; cur = cur[p]; }
  cur[parts[parts.length - 1]] = value;
}

export function resolvePointer(data: unknown, path: string): unknown {
  let cur: any = data;
  for (const p of path.split("/").slice(1).map((x) => x.replace(/~1/g, "/").replace(/~0/g, "~"))) { if (cur == null) return undefined; cur = cur[p]; }
  return cur;
}

/** Resolve a literal or {"@path": "/x"} binding against the surface data model. */
export function resolveValue(v: unknown, data: unknown): unknown {
  if (v && typeof v === "object" && "@path" in (v as object)) return resolvePointer(data, (v as { "@path": string })["@path"]);
  return v;
}
