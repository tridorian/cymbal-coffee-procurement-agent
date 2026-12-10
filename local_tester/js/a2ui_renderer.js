/* SPDX-License-Identifier: Apache-2.0
 * A2UI v0.9 -> DOM renderer mimicking Gemini Enterprise Material 3 look & feel.
 * Implements createSurface / updateComponents / updateDataModel (JSON-pointer bindings,
 * relative template scopes, ${/path} interpolation) and reactive Tabs / Slider / SlideToggle /
 * Select / Chips / ExpansionPanel / Menu, Canvas drawer and sandboxed IFrameSrcdoc. */
(function () {
  const I = () => window.StudioIcons;
  const esc = (s) => String(s == null ? "" : s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

  const JUSTIFY = { start: "flex-start", center: "center", end: "flex-end", spaceBetween: "space-between", spaceAround: "space-around", spaceEvenly: "space-evenly", stretch: "stretch" };
  const ALIGN = { start: "flex-start", center: "center", end: "flex-end", stretch: "stretch" };
  const SAFE_STYLE = new Set(["gap", "height", "width", "minHeight", "maxHeight", "minWidth", "maxWidth", "padding", "margin", "flex", "flexGrow", "flexWrap", "overflow", "textAlign"]);

  function h(tag, cls, attrs) {
    const e = document.createElement(tag);
    if (cls) e.className = cls;
    if (attrs) for (const [k, v] of Object.entries(attrs)) if (v != null) e.setAttribute(k, v);
    return e;
  }
  function iconEl(name, size, cls) {
    const s = h("span", "a2-icon" + (cls ? " " + cls : ""));
    s.innerHTML = I().svg(name, size || 24);
    s.style.width = s.style.height = (size || 24) + "px";
    return s;
  }
  const colorVar = (c) => ({ primary: "var(--c-primary)", accent: "var(--c-accent)", warn: "var(--c-warn)", success: "var(--c-ok)", ok: "var(--c-ok)", error: "var(--c-warn)" }[c] || "var(--c-primary)");

  function unescapePtr(s) { return s.replace(/~1/g, "/").replace(/~0/g, "~"); }

  class Surface {
    constructor(messages, opts) {
      opts = opts || {};
      this.components = new Map();
      this.data = {};
      this.surfaceId = null;
      this.catalogId = null;
      this.theme = null;
      this.ui = Object.assign({}, opts.ui || {});
      this.onAction = opts.onAction || (() => {});
      this.vegaMode = opts.vegaMode || "offline";
      this.warnings = new Set();
      this.drawerEl = null;
      this.canvas = null;
      this.canvasDefault = opts.canvasDefault; // 'open' | 'closed' | undefined
      this.root = null;
      this.rerenderHook = null;
      this.charts = [];
      for (const m of messages) this.process(m);
    }

    warn(msg) { this.warnings.add(msg); }

    process(m) {
      if (m.createSurface) {
        this.surfaceId = m.createSurface.surfaceId;
        this.catalogId = m.createSurface.catalogId;
        this.theme = m.createSurface.theme || null;
      }
      if (m.updateComponents) {
        if (!this.surfaceId) this.surfaceId = m.updateComponents.surfaceId;
        for (const c of m.updateComponents.components || []) this.components.set(c.id, c);
      }
      if (m.updateDataModel) {
        const u = m.updateDataModel;
        this.setPath(u.path == null ? "/" : u.path, u.value);
      }
    }

    // ---------------------------------------------------------------- data model
    setPath(path, value) {
      if (path === "/" || path === "" || path == null) {
        if (value && typeof value === "object" && !Array.isArray(value) && this.data && typeof this.data === "object") this.data = Object.assign({}, this.data, value);
        else this.data = value === undefined ? {} : value;
        return;
      }
      const parts = path.split("/").slice(1).map(unescapePtr);
      let cur = this.data;
      for (let i = 0; i < parts.length - 1; i++) {
        const k = parts[i];
        if (cur[k] == null || typeof cur[k] !== "object") cur[k] = /^\d+$/.test(parts[i + 1]) ? [] : {};
        cur = cur[k];
      }
      const last = parts[parts.length - 1];
      if (value === undefined) { if (Array.isArray(cur)) cur.splice(+last, 1); else delete cur[last]; } else cur[last] = value;
    }

    resolvePath(path, scope) {
      let p = String(path);
      if (!p.startsWith("/")) p = (scope && scope.base ? scope.base : "") + "/" + p;
      if (p === "/" || p === "") return this.data;
      let cur = this.data;
      for (const part of p.split("/").slice(1).map(unescapePtr)) {
        if (cur == null) return undefined;
        cur = cur[part];
      }
      return cur;
    }

    absPath(path, scope) {
      let p = String(path);
      if (!p.startsWith("/")) p = (scope && scope.base ? scope.base : "") + "/" + p;
      return p;
    }

    val(v, scope) {
      if (v && typeof v === "object" && !Array.isArray(v)) {
        if ("path" in v) return this.resolvePath(v.path, scope);
        if ("call" in v) { this.warn("function call '" + v.call + "' not evaluated in studio"); return ""; }
        return v;
      }
      return v;
    }

    str(v, scope) {
      let r = this.val(v, scope);
      if (r == null) return "";
      if (typeof r === "object") return JSON.stringify(r);
      r = String(r);
      return r.replace(/\$\{([^}]+)\}/g, (_, p) => {
        const x = this.resolvePath(p.trim(), scope);
        return x == null ? "" : typeof x === "object" ? JSON.stringify(x) : String(x);
      });
    }

    num(v, scope, d) { const r = this.val(v, scope); const n = typeof r === "number" ? r : parseFloat(r); return isNaN(n) ? d : n; }

    write(binding, value, scope) {
      if (binding && typeof binding === "object" && "path" in binding) this.setPath(this.absPath(binding.path, scope), value);
    }

    // ---------------------------------------------------------------- rendering
    renderAll() {
      this.charts = [];
      this.drawerEl = null;
      this.canvas = null;
      const root = this.components.get("root");
      if (!root) {
        const e = h("div", "a2-error");
        e.textContent = "No component with id 'root'";
        return e;
      }
      const el = this.render("root", { base: "" });
      return el;
    }

    childIds(c, scope) {
      const ch = c.children;
      if (Array.isArray(ch)) return ch.map((id) => ({ id, scope }));
      if (ch && typeof ch === "object" && ch.componentId) {
        const arr = this.resolvePath(ch.path, scope);
        const base = this.absPath(ch.path, scope);
        if (Array.isArray(arr)) return arr.map((_, i) => ({ id: ch.componentId, scope: { base: base + "/" + i } }));
        if (arr && typeof arr === "object") return Object.keys(arr).map((k) => ({ id: ch.componentId, scope: { base: base + "/" + k } }));
        return [];
      }
      return [];
    }

    renderChildren(c, scope, parent) {
      for (const { id, scope: s } of this.childIds(c, scope)) {
        const el = this.render(id, s);
        if (el) parent.appendChild(el);
      }
    }

    render(id, scope) {
      const c = this.components.get(id);
      if (!c) {
        const e = h("div", "a2-missing");
        e.textContent = "⚠ missing component '" + id + "'";
        this.warn("missing component '" + id + "'");
        return e;
      }
      const fn = this["r_" + c.component];
      let el;
      if (!fn) {
        this.warn("unsupported component '" + c.component + "'");
        el = h("div", "a2-unsupported");
        el.textContent = "Unsupported component: " + c.component;
        this.renderChildren(c, scope, el);
      } else el = fn.call(this, c, scope);
      if (el) {
        el.dataset.cid = id;
        el.dataset.component = c.component;
        el.dataset.key = id + "@" + (scope && scope.base ? scope.base : "");
        if (c.style && typeof c.style === "object") for (const [k, v] of Object.entries(c.style)) if (SAFE_STYLE.has(k)) el.style[k] = v;
        if (c.weight != null) el.style.flexGrow = c.weight;
        const al = c.ariaLabel != null ? this.str(c.ariaLabel, scope) : (c.accessibility && c.accessibility.label ? this.str(c.accessibility.label, scope) : "");
        if (al && !el.getAttribute("aria-label")) el.setAttribute("aria-label", al);
      }
      return el;
    }

    fire(c, action, scope, extra) {
      if (!action) return;
      const ev = action.event || action;
      if (!ev || !ev.name) { this.warn("action without event.name on '" + c.id + "'"); return; }
      const context = {};
      for (const [k, v] of Object.entries(ev.context || {})) context[k] = typeof v === "string" ? this.str(v, scope) : this.val(v, scope);
      if (extra) for (const [k, v] of Object.entries(extra)) if (!(k in context)) context[k] = v;
      this.onAction({ version: "v0.9", action: { name: ev.name, context } }, { surfaceId: this.surfaceId, componentId: c.id, component: c.component });
    }

    rerender(keepKey) { if (this.rerenderHook) this.rerenderHook(keepKey); }

    // ---- layout
    r_MaterialCard(c, scope) {
      const e = h(c.href ? "a" : "div", "a2-card " + (c.appearance === "raised" ? "raised" : "outlined"));
      if (c.href) { e.href = this.str(c.href, scope); e.target = "_blank"; e.rel = "noopener"; }
      e.style.alignItems = ALIGN[this.val(c.align, scope)] || "flex-start";
      this.renderChildren(c, scope, e);
      return e;
    }
    flex(c, scope, dir) {
      const e = h("div", "a2-" + dir);
      const j = this.val(c.justify, scope), a = this.val(c.align, scope);
      if (j) e.style.justifyContent = JUSTIFY[j] || j;
      if (a) e.style.alignItems = ALIGN[a] || a;
      this.renderChildren(c, scope, e);
      return e;
    }
    r_MaterialColumn(c, scope) { return this.flex(c, scope, "col"); }
    r_MaterialRow(c, scope) { return this.flex(c, scope, "row"); }
    r_MaterialDivider(c) { const e = h("div", "a2-divider" + (c.vertical ? " vertical" : "") + (c.inset ? " inset" : "")); e.setAttribute("role", "separator"); return e; }
    r_MaterialGridList(c, scope) {
      const e = h("div", "a2-grid");
      const cols = this.num(c.cols, scope, 2);
      e.style.gridTemplateColumns = `repeat(${cols}, minmax(0, 1fr))`;
      const gs = this.val(c.gutterSize, scope);
      e.style.gap = gs ? (isNaN(+gs) ? gs : gs + "px") : "8px";
      const rh = String(this.val(c.rowHeight, scope) || "1:1");
      if (/^\d+(\.\d+)?px$/.test(rh)) { e.style.gridAutoRows = "minmax(" + rh + ", auto)"; e.dataset.rowHeight = rh; }
      else if (/^\d+:\d+$/.test(rh)) e.dataset.ratio = rh;
      for (const { id, scope: s } of this.childIds(c, scope)) {
        const tile = h("div", "a2-tile"); if (e.dataset.rowHeight) tile.dataset.rh = parseFloat(e.dataset.rowHeight);
        if (/^\d+:\d+$/.test(rh)) { const [a, b] = rh.split(":"); tile.style.aspectRatio = a + " / " + b; }
        const el = this.render(id, s);
        if (el) tile.appendChild(el);
        e.appendChild(tile);
      }
      return e;
    }

    // ---- content
    r_MaterialText(c, scope) {
      const hint = this.val(c.usageHint, scope) || "body";
      const tag = /^h[1-5]$/.test(hint) ? hint : "p";
      const e = h(tag, "a2-text t-" + hint);
      e.textContent = this.str(c.text, scope);
      return e;
    }
    r_MaterialIcon(c, scope) {
      const e = iconEl(this.str(c.icon, scope), 24);
      e.style.color = colorVar(this.val(c.color, scope));
      if (!c.color) e.style.color = "var(--c-muted)";
      if (c.tooltip) e.title = this.str(c.tooltip, scope);
      return e;
    }
    r_MaterialBadge(c, scope) {
      const e = h("span", "a2-badge size-" + (this.val(c.size, scope) || "medium"));
      const inner = h("span", "a2-badge-host");
      this.renderChildren(c, scope, inner);
      e.appendChild(inner);
      const hidden = this.val(c.hidden, scope);
      const t = this.str(c.text, scope);
      if (!hidden && t !== "") {
        const b = h("span", "a2-badge-bubble pos-" + (this.val(c.position, scope) || "above after"));
        b.textContent = t;
        b.style.background = colorVar(this.val(c.color, scope) || "warn");
        e.appendChild(b);
      }
      return e;
    }
    r_MaterialProgressBar(c, scope) {
      const mode = this.val(c.mode, scope) || "determinate";
      const e = h("div", "a2-pbar mode-" + mode);
      e.setAttribute("role", "progressbar");
      e.style.setProperty("--pc", colorVar(this.val(c.color, scope) || "primary"));
      const v = Math.max(0, Math.min(100, this.num(c.value, scope, 0)));
      e.setAttribute("aria-valuenow", mode === "indeterminate" ? "" : String(v));
      if (mode === "buffer") { const b = h("div", "a2-pbar-buf"); b.style.width = this.num(c.bufferValue, scope, 0) + "%"; e.appendChild(b); }
      const f = h("div", "a2-pbar-fill");
      if (mode !== "indeterminate" && mode !== "query") f.style.width = v + "%";
      e.appendChild(f);
      return e;
    }
    r_MaterialProgressSpinner(c, scope) {
      const mode = this.val(c.mode, scope) || "determinate";
      const d = this.num(c.diameter, scope, 48);
      const sw = this.num(c.strokeWidth, scope, Math.max(4, d / 10));
      const v = Math.max(0, Math.min(100, this.num(c.value, scope, 0)));
      const r = (d - sw) / 2, circ = 2 * Math.PI * r;
      const e = h("div", "a2-spinner mode-" + mode);
      e.style.width = e.style.height = d + "px";
      e.setAttribute("role", "progressbar");
      e.style.color = colorVar(this.val(c.color, scope) || "primary");
      const dash = mode === "indeterminate" ? circ * 0.28 : (circ * v) / 100;
      e.innerHTML = `<svg viewBox="0 0 ${d} ${d}" width="${d}" height="${d}"><circle class="trk" cx="${d / 2}" cy="${d / 2}" r="${r}" fill="none" stroke-width="${sw}"/><circle class="val" cx="${d / 2}" cy="${d / 2}" r="${r}" fill="none" stroke-width="${sw}" stroke-linecap="round" stroke-dasharray="${dash} ${circ}" transform="rotate(-90 ${d / 2} ${d / 2})"/></svg>` +
        (mode === "determinate" ? `<span class="pct">${Math.round(v)}%</span>` : "");
      return e;
    }
    r_MaterialTable(c, scope) {
      const wrap = h("div", "a2-table-wrap");
      const t = h("table", "a2-table");
      const cols = this.val(c.columns, scope) || [];
      let rows = this.val(c.rows, scope);
      if (!Array.isArray(rows)) rows = [];
      if (c.caption) { const cap = h("caption"); cap.textContent = this.str(c.caption, scope); t.appendChild(cap); }
      const thead = h("thead"), trh = h("tr");
      for (const col of cols) { const th = h("th"); th.textContent = col.header; trh.appendChild(th); }
      thead.appendChild(trh); t.appendChild(thead);
      const tb = h("tbody");
      for (const r of rows) {
        const tr = h("tr");
        for (const col of cols) { const td = h("td"); td.textContent = r[col.field] == null ? "" : String(r[col.field]); tr.appendChild(td); }
        tb.appendChild(tr);
      }
      if (!rows.length) { const tr = h("tr"); const td = h("td", "empty"); td.colSpan = Math.max(1, cols.length); td.textContent = "No rows"; tr.appendChild(td); tb.appendChild(tr); }
      t.appendChild(tb);
      wrap.appendChild(t);
      return wrap;
    }
    r_MaterialButton(c, scope) {
      const ap = this.val(c.appearance, scope) || (c.variant === "flat" ? "text" : "filled");
      const e = h("button", "a2-btn ap-" + ap);
      e.type = "button";
      e.style.setProperty("--bc", colorVar(this.val(c.color, scope) || "primary"));
      if (this.val(c.disabled, scope)) e.disabled = true;
      if (c.leadingIcon) e.appendChild(iconEl(this.str(c.leadingIcon, scope), 18, "lead"));
      const lbl = h("span", "lbl");
      lbl.textContent = this.str(c.label, scope);
      e.appendChild(lbl);
      if (c.trailingIcon) e.appendChild(iconEl(this.str(c.trailingIcon, scope), 18, "trail"));
      if (c.tooltip) e.title = this.str(c.tooltip, scope);
      e.addEventListener("click", () => this.fire(c, c.action, scope));
      return e;
    }
    r_MaterialIconButton(c, scope) {
      const e = h("button", "a2-iconbtn");
      e.type = "button";
      e.appendChild(iconEl(this.str(c.icon, scope), 20));
      e.addEventListener("click", () => this.fire(c, c.action, scope));
      return e;
    }
    r_MaterialMenu(c, scope) {
      const key = "menu:" + c.id + "@" + (scope.base || "");
      const wrap = h("div", "a2-menu");
      const label = this.str(c.label, scope);
      const b = h("button", "a2-btn ap-outlined menu-trigger" + (label ? "" : " icon-only"));
      b.type = "button";
      b.style.setProperty("--bc", "var(--c-primary)");
      if (c.icon) b.appendChild(iconEl(this.str(c.icon, scope), 18, "lead"));
      if (label) { const l = h("span", "lbl"); l.textContent = label; b.appendChild(l); }
      b.appendChild(iconEl("expand_more", 18, "trail"));
      b.addEventListener("click", (ev) => { ev.stopPropagation(); this.ui[key] = !this.ui[key]; this.rerender(); });
      wrap.appendChild(b);
      if (this.ui[key]) {
        const pop = h("div", "a2-menu-pop");
        pop.setAttribute("role", "menu");
        const opts = this.val(c.options, scope) || [];
        for (const o of opts) {
          const it = h("button", "a2-menu-item");
          it.type = "button";
          it.setAttribute("role", "menuitem");
          it.textContent = o.label;
          it.addEventListener("click", (ev) => { ev.stopPropagation(); this.ui[key] = false; this.write(c.value, o.value, scope); this.fire(c, c.action, scope, { value: o.value, label: o.label }); this.rerender(); });
          pop.appendChild(it);
        }
        wrap.appendChild(pop);
      }
      return wrap;
    }

    // ---- reactive inputs
    r_MaterialSelect(c, scope) {
      const wrap = h("label", "a2-field");
      if (c.label) { const l = h("span", "a2-field-label"); l.textContent = this.str(c.label, scope); wrap.appendChild(l); }
      const sel = h("select", "a2-select");
      const opts = this.val(c.options, scope) || [];
      const cur = this.val(c.value, scope);
      if (c.placeholder) { const o = h("option"); o.value = ""; o.textContent = this.str(c.placeholder, scope); sel.appendChild(o); }
      for (const o of opts) { const op = h("option"); op.value = o.value; op.textContent = o.label; if (String(o.value) === String(cur)) op.selected = true; sel.appendChild(op); }
      if (this.val(c.disabled, scope)) sel.disabled = true;
      sel.addEventListener("change", () => { this.write(c.value, sel.value, scope); this.fire(c, c.action, scope, { value: sel.value }); this.rerender(); });
      wrap.appendChild(sel);
      wrap.appendChild(iconEl("expand_more", 20, "caret"));
      return wrap;
    }
    r_MaterialSlider(c, scope) {
      const wrap = h("div", "a2-slider");
      const min = this.num(c.min, scope, 0), max = this.num(c.max, scope, 100), step = this.num(c.step, scope, 1);
      const v = this.num(c.value, scope, min);
      const inp = h("input");
      inp.type = "range"; inp.min = min; inp.max = max; inp.step = step; inp.value = v;
      inp.style.setProperty("--sc", colorVar(this.val(c.color, scope) || "primary"));
      inp.style.setProperty("--fill", ((v - min) / (max - min || 1)) * 100 + "%");
      if (this.val(c.disabled, scope)) inp.disabled = true;
      const out = h("span", "a2-slider-val");
      out.textContent = String(v);
      inp.addEventListener("input", () => {
        const nv = +inp.value;
        inp.style.setProperty("--fill", ((nv - min) / (max - min || 1)) * 100 + "%");
        out.textContent = String(nv);
        this.write(c.value, nv, scope);
        this.rerender(c.id + "@" + (scope.base || ""));
      });
      wrap.appendChild(inp); wrap.appendChild(out);
      wrap.dataset.key = c.id + "@" + (scope.base || "");
      return wrap;
    }
    r_MaterialSlideToggle(c, scope) {
      const e = h("label", "a2-toggle" + (this.val(c.labelPosition, scope) === "before" ? " before" : ""));
      const inp = h("input"); inp.type = "checkbox"; inp.checked = !!this.val(c.checked, scope);
      if (this.val(c.disabled, scope)) inp.disabled = true;
      inp.setAttribute("role", "switch");
      const track = h("span", "track"); track.style.setProperty("--tc", colorVar(this.val(c.color, scope) || "primary"));
      track.innerHTML = '<span class="thumb"></span>';
      const l = h("span", "lbl"); l.textContent = this.str(c.label, scope);
      e.appendChild(inp); e.appendChild(track); e.appendChild(l);
      inp.addEventListener("change", () => { this.write(c.checked, inp.checked, scope); this.fire(c, c.action, scope, { checked: inp.checked }); this.rerender(); });
      return e;
    }
    r_MaterialChips(c, scope) {
      const e = h("div", "a2-chips"); e.setAttribute("role", "listbox");
      const opts = this.val(c.options, scope) || [];
      const cur = this.val(c.value, scope);
      for (const o of opts) {
        const sel = String(o.value) === String(cur);
        const b = h("button", "a2-chip" + (sel ? " selected" : "")); b.type = "button"; b.setAttribute("role", "option"); b.setAttribute("aria-selected", String(sel));
        if (sel) b.appendChild(iconEl("check", 16, "lead"));
        const t = h("span"); t.textContent = o.label; b.appendChild(t);
        if (this.val(c.disabled, scope)) b.disabled = true;
        b.addEventListener("click", () => { this.write(c.value, o.value, scope); this.fire(c, c.action, scope, { value: o.value }); this.rerender(); });
        e.appendChild(b);
      }
      return e;
    }
    r_MaterialInput(c, scope) {
      const wrap = h("label", "a2-field");
      if (c.label) { const l = h("span", "a2-field-label"); l.textContent = this.str(c.label, scope); wrap.appendChild(l); }
      const inp = h("input", "a2-input"); inp.type = this.val(c.type, scope) || "text"; inp.value = this.str(c.value, scope);
      inp.addEventListener("input", () => this.write(c.value, inp.value, scope));
      wrap.appendChild(inp);
      return wrap;
    }

    // ---- tabs / expansion / stepper
    tabState(key, bound, scope) {
      if (bound && typeof bound === "object" && "path" in bound) return this.num(bound, scope, 0);
      if (typeof bound === "number") return this.ui[key] != null ? this.ui[key] : bound;
      return this.ui[key] != null ? this.ui[key] : 0;
    }
    r_MaterialTabs(c, scope) {
      const wrap = h("div", "a2-tabs");
      const key = "tab:" + c.id + "@" + (scope.base || "");
      let tabs = [];
      if (Array.isArray(c.tabs) && c.tabs.length) tabs = c.tabs.map((t) => ({ label: this.str(t.label, scope), content: t.content }));
      else tabs = this.childIds(c, scope).map(({ id }) => { const tc = this.components.get(id) || {}; return { label: this.str(tc.label, scope), content: id, isTab: true }; });
      const active = Math.max(0, Math.min(tabs.length - 1, this.tabState(key, c.activeTab, scope)));
      const bar = h("div", "a2-tabbar"); bar.setAttribute("role", "tablist");
      tabs.forEach((t, i) => {
        const b = h("button", "a2-tab" + (i === active ? " active" : "")); b.type = "button"; b.setAttribute("role", "tab"); b.setAttribute("aria-selected", String(i === active));
        b.textContent = t.label || "Tab " + (i + 1);
        b.addEventListener("click", () => { this.ui[key] = i; this.write(c.activeTab, i, scope); this.rerender(); });
        bar.appendChild(b);
      });
      wrap.appendChild(bar);
      const body = h("div", "a2-tabbody"); body.setAttribute("role", "tabpanel");
      if (tabs[active]) {
        const target = this.components.get(tabs[active].content);
        const el = target && target.component === "MaterialTab" ? (() => { const d = h("div", "a2-col"); this.renderChildren(target, scope, d); return d; })() : this.render(tabs[active].content, scope);
        if (el) body.appendChild(el);
      }
      wrap.appendChild(body);
      return wrap;
    }
    r_MaterialTab(c, scope) { const d = h("div", "a2-col"); this.renderChildren(c, scope, d); return d; }
    r_MaterialExpansionPanel(c, scope) {
      const key = "exp:" + c.id + "@" + (scope.base || "");
      const lit = this.val(c.expanded, scope);
      const open = this.ui[key] != null ? this.ui[key] : !!lit;
      const e = h("div", "a2-panel" + (open ? " open" : ""));
      const head = h("button", "a2-panel-head"); head.type = "button"; head.setAttribute("aria-expanded", String(open));
      const tx = h("span", "a2-panel-text");
      const ti = h("span", "a2-panel-title"); ti.textContent = this.str(c.title != null ? c.title : c.header, scope);
      tx.appendChild(ti);
      if (c.description) { const d = h("span", "a2-panel-desc"); d.textContent = this.str(c.description, scope); tx.appendChild(d); }
      head.appendChild(tx); head.appendChild(iconEl(open ? "expand_less" : "expand_more", 22, "chev"));
      if (this.val(c.disabled, scope)) head.disabled = true;
      head.addEventListener("click", () => { this.ui[key] = !open; this.write(c.expanded, !open, scope); this.rerender(); });
      e.appendChild(head);
      if (open) { const body = h("div", "a2-panel-body"); this.renderChildren(c, scope, body); e.appendChild(body); }
      return e;
    }
    r_Stepper(c, scope) {
      const e = h("ol", "a2-stepper");
      const steps = this.val(c.steps, scope) || [];
      const IC = { completed: "check", in_progress: "circle", pending: "radio_button_unchecked", error: "priority_high", cancelled: "close" };
      steps.forEach((s, i) => {
        const st = s.status || "pending";
        const li = h("li", "a2-step st-" + st);
        const dot = h("span", "dot"); dot.appendChild(iconEl(IC[st] || "circle", 14));
        const body = h("div", "body");
        const t = h("div", "st-title"); t.textContent = s.title || "";
        body.appendChild(t);
        if (s.helpText) { const hp = h("div", "st-help"); hp.textContent = s.helpText; body.appendChild(hp); }
        if (typeof s.child === "string") { const ch = this.render(s.child, scope); if (ch) body.appendChild(ch); }
        li.appendChild(dot); li.appendChild(body);
        e.appendChild(li);
      });
      return e;
    }

    // ---- charts / embeds / canvas
    r_VegaChart(c, scope) {
      const e = h("div", "a2-chart");
      const hh = this.num(c.height, scope, 240);
      e.style.height = hh + "px";
      const spec = this.val(c.spec, scope);
      this.charts.push({ el: e, spec, height: hh, id: c.id });
      e.dataset.chart = "pending";
      if (!spec || typeof spec !== "object") { e.dataset.chart = "empty"; e.textContent = "No chart spec (bind VegaChart.spec to a data-model path)"; e.classList.add("a2-error"); this.warn("VegaChart '" + c.id + "' has no spec"); }
      return e;
    }
    async paintCharts() {
      for (const ch of this.charts) {
        if (!ch.spec || typeof ch.spec !== "object") continue;
        const w = Math.max(220, Math.floor(ch.el.clientWidth || ch.el.parentElement.clientWidth || 320));
        let done = false;
        if (this.vegaMode === "cdn" && window.vegaEmbed) {
          try {
            ch.el.innerHTML = "";
            const spec = Object.assign({}, ch.spec, { width: "container", height: ch.height - 40, background: "transparent", config: { axis: { labelColor: getComputedStyle(document.documentElement).getPropertyValue("--c-muted"), titleColor: getComputedStyle(document.documentElement).getPropertyValue("--c-muted"), gridColor: getComputedStyle(document.documentElement).getPropertyValue("--c-outline"), domainColor: getComputedStyle(document.documentElement).getPropertyValue("--c-outline") }, legend: { labelColor: getComputedStyle(document.documentElement).getPropertyValue("--c-muted") } } });
            await window.vegaEmbed(ch.el, spec, { actions: false, renderer: "svg" });
            ch.el.dataset.chart = "vega-embed"; done = true;
          } catch (err) { this.warn("vega-embed failed, used offline renderer: " + err); }
        }
        if (!done) {
          try { ch.el.innerHTML = window.renderVegaLite(ch.spec, w, ch.height, { label: ch.id }); ch.el.dataset.chart = "offline-svg"; }
          catch (err) { ch.el.dataset.chart = "error"; ch.el.textContent = "Chart render error: " + err.message; this.warn("chart '" + ch.id + "' render error: " + err.message); }
        }
      }
    }
    r_IFrameSrcdoc(c, scope) {
      const f = h("iframe", "a2-iframe");
      f.setAttribute("sandbox", "allow-scripts");
      f.setAttribute("title", this.str(c.title, scope) || "embedded content");
      f.style.height = this.num(c.height, scope, 240) + "px";
      f.srcdoc = this.str(c.htmlContent, scope);
      f.dataset.surface = this.surfaceId;
      this._iframes = this._iframes || [];
      this._iframes.push({ f, c, scope });
      return f;
    }
    r_IFrameUrl(c, scope) {
      const d = h("div", "a2-iframe-url");
      d.style.height = this.num(c.height, scope, 240) + "px";
      d.innerHTML = I().svg("open_in_new", 20) + "<span>IFrameUrl (not loaded in Studio): " + esc(this.str(c.url, scope)) + "</span>";
      return d;
    }
    handleIframeMessage(ev) {
      const hit = (this._iframes || []).find((x) => x.f.contentWindow === ev.source);
      if (!hit || !ev.data || ev.data.type !== "a2ui_action") return false;
      const data = ev.data.data || {};
      this.onAction({ version: "v0.9", action: { name: ev.data.action, context: Object.assign({ prompt: "Iframe action: " + ev.data.action }, data) } }, { surfaceId: this.surfaceId, componentId: hit.c.id, component: "IFrameSrcdoc" });
      return true;
    }
    r_Canvas(c, scope) {
      // In-stream opener card + side drawer (drawerEl is mounted by the host frame)
      const open = this.ui.canvasOpen != null ? this.ui.canvasOpen : (this.canvasDefault ? this.canvasDefault === "open" : !!this.val(c.autoOpen, scope));
      this.canvas = { open, c };
      const card = h("div", "a2-card outlined canvas-opener");
      if (this.val(c.showCard, scope) !== false) {
        const row = h("div", "a2-row"); row.style.alignItems = "center"; row.style.gap = "12px";
        const ic = iconEl(this.str(c.cardIcon, scope) || "dashboard", 28); ic.style.color = "var(--c-primary)";
        const tx = h("div", "a2-col"); tx.style.gap = "2px"; tx.style.flex = "1";
        const t = h("p", "a2-text t-h4"); t.textContent = this.str(c.cardTitle, scope) || "Canvas";
        const d = h("p", "a2-text t-caption"); d.textContent = this.str(c.cardDescription, scope);
        tx.appendChild(t); if (d.textContent) tx.appendChild(d);
        row.appendChild(ic); row.appendChild(tx); card.appendChild(row);
        const b = h("button", "a2-btn ap-tonal"); b.type = "button"; b.style.setProperty("--bc", "var(--c-primary)");
        b.appendChild(iconEl(open ? "close" : "open_in_new", 18, "lead"));
        const l = h("span", "lbl"); l.textContent = open ? "Close panel" : "Open panel"; b.appendChild(l);
        b.addEventListener("click", () => { this.ui.canvasOpen = !open; this.rerender(); });
        card.appendChild(b);
      } else card.style.display = "none";
      const drawer = h("aside", "a2-drawer" + (open ? " open" : ""));
      drawer.setAttribute("aria-label", this.str(c.cardTitle, scope) || "Canvas panel");
      drawer.dataset.canvas = open ? "open" : "closed";
      const head = h("header", "a2-drawer-head");
      const ht = h("span", "a2-drawer-title"); ht.textContent = this.str(c.cardTitle, scope) || "Canvas";
      const x = h("button", "a2-iconbtn"); x.type = "button"; x.setAttribute("aria-label", "Close panel"); x.appendChild(iconEl("close", 20));
      x.addEventListener("click", () => { this.ui.canvasOpen = false; this.rerender(); });
      head.appendChild(ht); head.appendChild(x);
      const body = h("div", "a2-drawer-body"); this.renderChildren(c, scope, body);
      drawer.appendChild(head); drawer.appendChild(body);
      this.drawerEl = drawer;
      return card;
    }
    r_MaterialImage(c, scope) {
      // Never fetch remote images in the studio (offline-safe): show a labelled placeholder.
      const d = h("div", "a2-image");
      const hh = this.num(c.height, scope, 140);
      d.style.height = hh + "px";
      d.innerHTML = I().svg("visibility", 22) + "<span>" + esc(this.str(c.alt || c.ariaLabel || c.src || c.url, scope) || "image") + "</span>";
      return d;
    }
    r_MaterialDatepicker(c, scope) { return this.pickerField(c, scope, "date"); }
    r_MaterialTimepicker(c, scope) { return this.pickerField(c, scope, "time"); }
    pickerField(c, scope, type) {
      const wrap = h("label", "a2-field");
      if (c.label) { const l = h("span", "a2-field-label"); l.textContent = this.str(c.label, scope); wrap.appendChild(l); }
      const inp = h("input", "a2-input"); inp.type = type; inp.value = this.str(c.value, scope);
      inp.addEventListener("change", () => { this.write(c.value, inp.value, scope); this.fire(c, c.action, scope, { value: inp.value }); });
      wrap.appendChild(inp);
      return wrap;
    }
    r_MaterialCheckbox(c, scope) {
      const e = h("label", "a2-check");
      const inp = h("input"); inp.type = "checkbox"; inp.checked = !!this.val(c.checked != null ? c.checked : c.value, scope);
      const l = h("span", "lbl"); l.textContent = this.str(c.label, scope);
      e.appendChild(inp); e.appendChild(l);
      inp.addEventListener("change", () => { this.write(c.checked != null ? c.checked : c.value, inp.checked, scope); this.fire(c, c.action, scope, { checked: inp.checked }); this.rerender(); });
      return e;
    }
    r_MaterialRadioButton(c, scope) { return this.r_MaterialChips(c, scope); }
    r_MaterialButtonToggle(c, scope) { return this.r_MaterialChips(c, scope); }
    r_MaterialDialog(c, scope) {
      const d = h("div", "a2-card outlined"); const t = h("p", "a2-text t-h4"); t.textContent = this.str(c.title, scope) || "Dialog"; d.appendChild(t);
      this.renderChildren(c, scope, d); this.warn("MaterialDialog rendered inline (static)"); return d;
    }
  }

  window.A2UISurface = Surface;
})();
