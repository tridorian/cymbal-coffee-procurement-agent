/* SPDX-License-Identifier: Apache-2.0
 * Offline Vega-Lite (v5 subset) -> SVG renderer for the A2UI Studio.
 * Supports: bar (vertical/horizontal, grouped via xOffset, stacked), line, area, point/circle,
 * rule (datum/value/field, dashed), text (value labels), layer, conditional colour
 * (condition test / value), colour-field legends, nominal/ordinal/quantitative/temporal axes.
 * Everything is styled with CSS classes (.vg-*) so dark/light themes just work. */
(function () {
  const PALETTE = ["#7fcfff", "#26d07b", "#fdd663", "#f28b82", "#c58af9", "#78d9ec", "#ff8bcb", "#a8c7fa"];
  const trunc = (s, n) => { s = String(s); return n > 3 && s.length > n ? s.slice(0, n - 1) + "…" : s; };
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));

  function fmt(v, f) {
    if (v == null || v === "") return "";
    if (typeof v !== "number") return String(v);
    if (!f) return String(+v.toFixed(2));
    const m = /^(\$)?(,)?(?:\.(\d+))?([fs%d])?$/.exec(f);
    if (!m) return String(v);
    const dec = m[3] != null ? +m[3] : 0;
    let n = m[4] === "%" ? v * 100 : v;
    let s = m[4] === "d" ? Math.round(n).toString() : n.toFixed(dec);
    if (m[2]) s = Number(s).toLocaleString("en-US", { minimumFractionDigits: dec, maximumFractionDigits: dec });
    return (m[1] || "") + s + (m[4] === "%" ? "%" : "");
  }

  function niceScale(min, max, count) {
    if (min === max) { max = min + 1; }
    const span = max - min;
    const step0 = Math.pow(10, Math.floor(Math.log10(span / count)));
    const err = (count / span) * step0;
    const mult = err <= 0.15 ? 10 : err <= 0.35 ? 5 : err <= 0.75 ? 2 : 1;
    const step = step0 * mult;
    const lo = Math.floor(min / step) * step;
    const hi = Math.ceil(max / step) * step;
    const ticks = [];
    for (let t = lo; t <= hi + step / 2; t += step) ticks.push(+t.toFixed(10));
    return { lo, hi, ticks, step };
  }

  function mergeLayer(spec, layer) {
    return {
      data: layer.data || spec.data,
      mark: layer.mark,
      encoding: Object.assign({}, spec.encoding || {}, layer.encoding || {}),
      transform: (spec.transform || []).concat(layer.transform || []),
    };
  }

  function markOf(m) { return typeof m === "string" ? { type: m } : Object.assign({}, m); }

  function rowsOf(layer) {
    let rows = (layer.data && layer.data.values) || [];
    for (const t of layer.transform || []) {
      if (t.filter && typeof t.filter === "string") {
        try { const f = new Function("datum", "return (" + t.filter + ")"); rows = rows.filter((d) => f(d)); } catch (e) { /* ignore */ }
      }
      if (t.calculate && t.as) {
        try { const f = new Function("datum", "return (" + t.calculate + ")"); rows = rows.map((d) => Object.assign({}, d, { [t.as]: f(d) })); } catch (e) { /* ignore */ }
      }
    }
    return rows;
  }

  function evalTest(test, d) {
    try { return !!new Function("datum", "return (" + test + ")")(d); } catch (e) { return false; }
  }

  function renderVegaLite(spec, W, H, opts) {
    opts = opts || {};
    if (!spec || typeof spec !== "object") return `<svg class="vg" width="${W}" height="${H}"></svg>`;
    const rawLayers = spec.layer ? spec.layer.map((l) => mergeLayer(spec, l)) : [mergeLayer(spec, spec)];
    const layers = rawLayers.map((l) => {
      const mk = markOf(l.mark);
      return { mk, enc: l.encoding || {}, rows: rowsOf(l) };
    });
    // Axis driving layer = first layer with both x and y that is not a pure rule/text
    const drive = layers.find((l) => l.enc.x && l.enc.y && l.rows.length && !["rule", "text"].includes(l.mk.type)) ||
      layers.find((l) => l.enc.x && l.enc.y && l.rows.length) || layers[0];
    const ex = drive.enc.x || {}, ey = drive.enc.y || {};
    const isCat = (e) => e && (e.type === "nominal" || e.type === "ordinal");
    const horizontal = isCat(ey) && !isCat(ex);
    const catEnc = horizontal ? ey : ex;
    const valEnc = horizontal ? ex : ey;

    // ---- categories
    let cats = [];
    if (catEnc && catEnc.field) {
      for (const l of layers) for (const r of l.rows) { const v = r[catEnc.field]; if (v != null && !cats.includes(v)) cats.push(v); }
      const sort = catEnc.sort;
      if (sort === undefined) cats.sort((a, b) => (a > b ? 1 : a < b ? -1 : 0));
      else if (sort === "descending" || sort === "-x" || sort === "-y") {
        const mf = valEnc.field;
        const tot = (c) => drive.rows.filter((r) => r[catEnc.field] === c).reduce((a, r) => a + (+r[mf] || 0), 0);
        cats.sort((a, b) => tot(b) - tot(a));
      } else if (Array.isArray(sort)) cats = sort.filter((c) => cats.includes(c));
    }
    // ---- sub-categories (grouped bars)
    const off = drive.enc.xOffset || drive.enc.yOffset;
    const subs = [];
    if (off && off.field) for (const r of drive.rows) if (!subs.includes(r[off.field])) subs.push(r[off.field]);

    // ---- colour scale
    const scaleCache = new Map();
    const scaleOf = (enc, rows) => {
      const c = enc.color;
      if (!c || !c.field) return null;
      if (scaleCache.has(c)) return scaleCache.get(c);
      const dom = [];
      for (const r of rows) if (!dom.includes(r[c.field])) dom.push(r[c.field]);
      const sc = { dom: (c.scale && c.scale.domain) || dom, range: (c.scale && c.scale.range) || PALETTE };
      scaleCache.set(c, sc);
      return sc;
    };
    const legendLayer = layers.find((l) => l.enc.color && l.enc.color.field && l.enc.color.legend !== null && !l.enc.color.condition);
    const cEnc = legendLayer ? legendLayer.enc.color : null;
    const lsc = legendLayer ? scaleOf(legendLayer.enc, legendLayer.rows) : null;
    const cdom = lsc ? lsc.dom : [];
    const crange = lsc ? lsc.range : PALETTE;
    const colorFor = (enc, mk, r, idx, rows) => {
      const c = enc.color;
      if (c) {
        if (c.condition) {
          const conds = Array.isArray(c.condition) ? c.condition : [c.condition];
          for (const cd of conds) if (cd.test ? evalTest(cd.test, r) : true) return cd.value;
        }
        if (c.value) return c.value;
        if (c.field) { const sc = scaleOf(enc, rows || [r]); const i = Math.max(0, sc.dom.indexOf(r[c.field])); return sc.range[i % sc.range.length]; }
      }
      return mk.color || (typeof mk.fill === "string" ? mk.fill : null) || PALETTE[idx % PALETTE.length];
    };

    // ---- stacking (bar + colour field, same category, no offset)
    const stackable = drive.mk.type === "bar" && drive.enc.color && drive.enc.color.field && !off && catEnc && catEnc.field && valEnc.stack !== null && valEnc.stack !== false;
    const stackPos = new Map();
    let valMax = -Infinity, valMin = Infinity;
    const upd = (v) => { if (isFinite(v)) { valMax = Math.max(valMax, v); valMin = Math.min(valMin, v); } };
    for (const l of layers) {
      const ve = horizontal ? l.enc.x : l.enc.y;
      if (!ve) continue;
      if (ve.datum != null) upd(+ve.datum);
      if (ve.value != null && typeof ve.value === "number") { /* pixel value, skip */ }
      if (ve.field) {
        if (l === drive && stackable) {
          const acc = {};
          for (const r of l.rows) { const k = r[catEnc.field]; acc[k] = (acc[k] || 0) + (+r[ve.field] || 0); stackPos.set(r, [acc[k] - (+r[ve.field] || 0), acc[k]]); upd(acc[k]); }
        } else for (const r of l.rows) upd(+r[ve.field]);
      }
      const ve2 = horizontal ? l.enc.x2 : l.enc.y2;
      if (ve2 && ve2.field) for (const r of l.rows) upd(+r[ve2.field]);
    }
    // quantitative categorical axis (line/area with numeric x)
    const catQuant = catEnc && !isCat(catEnc) ? catEnc : null;
    if (!isFinite(valMax)) { valMin = 0; valMax = 1; }
    const needsZero = layers.some((l) => ["bar", "area"].includes(l.mk.type));
    if (needsZero || (valEnc.scale && valEnc.scale.zero)) valMin = Math.min(0, valMin);
    if (valEnc.scale && valEnc.scale.domain) { valMin = valEnc.scale.domain[0]; valMax = valEnc.scale.domain[1]; }
    const ns = niceScale(valMin, valMax, 5);

    // ---- geometry
    const hasLegend = !!(cEnc && cdom.length > 1);
    const catLabelLen = cats.reduce((a, c) => Math.max(a, String(c).length), 0);
    const M = { l: horizontal ? Math.min(130, 14 + catLabelLen * 6.2) : 46, r: horizontal ? 28 : 14, t: hasLegend ? 30 : 14, b: horizontal ? 34 : 34 };
    if (valEnc.title === undefined || valEnc.title) { if (!horizontal) M.l += 14; }
    const rotate = !horizontal && cats.length > 0 && (W - M.l - M.r) / cats.length < catLabelLen * 6.4;
    if (rotate) M.b += Math.min(46, catLabelLen * 3.2);
    if (horizontal && (valEnc.title === undefined || valEnc.title)) M.b += 14;
    if (!horizontal && catEnc && catEnc.title) M.b += 14;
    const specTitle = typeof spec.title === "string" ? spec.title : (spec.title && spec.title.text) || null;
    if (specTitle) M.t += 18;
    const pw = Math.max(40, W - M.l - M.r), ph = Math.max(40, H - M.t - M.b);

    // positions
    const lin = (v) => horizontal ? M.l + ((v - ns.lo) / (ns.hi - ns.lo)) * pw : M.t + ph - ((v - ns.lo) / (ns.hi - ns.lo)) * ph;
    // category axis
    let cx, band;
    if (catEnc && isCat(catEnc)) {
      const len = horizontal ? ph : pw;
      band = len / Math.max(1, cats.length);
      cx = (c) => (horizontal ? M.t : M.l) + (cats.indexOf(c) + 0.5) * band;
    } else if (catQuant) {
      let lo = Infinity, hi = -Infinity;
      const toNum = (v) => (catQuant.type === "temporal" ? +new Date(v) : +v);
      for (const l of layers) { const e = l.enc.x; if (e && e.field) for (const r of l.rows) { const n = toNum(r[e.field]); lo = Math.min(lo, n); hi = Math.max(hi, n); } }
      if (!isFinite(lo)) { lo = 0; hi = 1; }
      const qs = catQuant.type === "temporal" ? { lo, hi, ticks: Array.from({ length: 5 }, (_, i) => lo + ((hi - lo) * i) / 4) } : niceScale(lo, hi, 6);
      cx = (v) => M.l + ((toNum(v) - qs.lo) / (qs.hi - qs.lo || 1)) * pw;
      cx.ticks = qs.ticks; cx.temporal = catQuant.type === "temporal";
    } else cx = () => M.l + pw / 2;

    const out = [];
    const grid = [];
    // grid + value axis
    for (const t of ns.ticks) {
      const p = lin(t);
      if (horizontal) {
        grid.push(`<line class="vg-grid" x1="${p}" y1="${M.t}" x2="${p}" y2="${M.t + ph}"/>`);
        grid.push(`<text class="vg-tick" x="${p}" y="${M.t + ph + 14}" text-anchor="middle">${esc(fmt(t, valEnc.axis && valEnc.axis.format))}</text>`);
      } else {
        grid.push(`<line class="vg-grid" x1="${M.l}" y1="${p}" x2="${M.l + pw}" y2="${p}"/>`);
        grid.push(`<text class="vg-tick" x="${M.l - 6}" y="${p + 3.5}" text-anchor="end">${esc(fmt(t, valEnc.axis && valEnc.axis.format))}</text>`);
      }
    }
    // category axis ticks
    if (catEnc && isCat(catEnc)) {
      cats.forEach((c) => {
        const p = cx(c);
        if (horizontal) grid.push(`<text class="vg-tick" x="${M.l - 6}" y="${p + 3.5}" text-anchor="end">${esc(trunc(c, Math.floor((M.l - 10) / 6)))}<title>${esc(c)}</title></text>`);
        else if (rotate) grid.push(`<text class="vg-tick" transform="translate(${p},${M.t + ph + 10}) rotate(-35)" text-anchor="end">${esc(c)}</text>`);
        else grid.push(`<text class="vg-tick" x="${p}" y="${M.t + ph + 15}" text-anchor="middle">${esc(c)}</text>`);
      });
    } else if (catQuant && cx.ticks) {
      cx.ticks.forEach((t) => {
        const p = M.l + ((t - cx.ticks[0]) / ((cx.ticks[cx.ticks.length - 1] - cx.ticks[0]) || 1)) * pw;
        const label = cx.temporal ? new Date(t).toLocaleDateString("en-US", { month: "short", day: "numeric" }) : fmt(t);
        grid.push(`<text class="vg-tick" x="${p}" y="${M.t + ph + 15}" text-anchor="middle">${esc(label)}</text>`);
      });
    }
    out.push(...grid);
    out.push(`<line class="vg-axis" x1="${M.l}" y1="${M.t + ph}" x2="${M.l + pw}" y2="${M.t + ph}"/>`);
    out.push(`<line class="vg-axis" x1="${M.l}" y1="${M.t}" x2="${M.l}" y2="${M.t + ph}"/>`);
    // axis titles
    const vt = valEnc.title === null ? null : (valEnc.title || valEnc.field);
    const ct = catEnc && (catEnc.title === null ? null : catEnc.title);
    if (vt) {
      if (horizontal) out.push(`<text class="vg-title" x="${M.l + pw / 2}" y="${H - 6}" text-anchor="middle">${esc(vt)}</text>`);
      else out.push(`<text class="vg-title" transform="translate(12,${M.t + ph / 2}) rotate(-90)" text-anchor="middle">${esc(vt)}</text>`);
    }
    if (ct) {
      if (horizontal) out.push(`<text class="vg-title" transform="translate(12,${M.t + ph / 2}) rotate(-90)" text-anchor="middle">${esc(ct)}</text>`);
      else out.push(`<text class="vg-title" x="${M.l + pw / 2}" y="${H - 6}" text-anchor="middle">${esc(ct)}</text>`);
    }

    // ---- marks
    const bandPad = 0.22;
    layers.forEach((l, li) => {
      const mk = l.mk, enc = l.enc;
      const catE = horizontal ? enc.y : enc.x, valE = horizontal ? enc.x : enc.y;
      const opacity = mk.opacity != null ? mk.opacity : 1;
      const tip = (r) => `<title>${esc(Object.entries(r).map(([k, v]) => k + ": " + v).join("\n"))}</title>`;
      if (mk.type === "bar") {
        const o2 = enc.xOffset || enc.yOffset;
        const n = o2 && subs.length ? subs.length : 1;
        const fullBand = band * (1 - bandPad * 2);
        const sizePx = typeof mk.size === "number" ? Math.min(mk.size, fullBand) : null;
        const bw = sizePx && n === 1 ? sizePx : fullBand / n;
        const rad = Math.min(mk.cornerRadiusEnd || mk.cornerRadius || 0, bw / 2);
        l.rows.forEach((r, i) => {
          const c = cx(r[catE.field]);
          const si = o2 ? subs.indexOf(r[o2.field]) : 0;
          const start = sizePx && n === 1 ? c - bw / 2 : c - fullBand / 2 + si * bw;
          const st = stackPos.get(r);
          const v0 = st ? st[0] : 0, v1 = st ? st[1] : +r[valE.field];
          const fill = colorFor(enc, mk, r, i, l.rows);
          const a = lin(v0), b = lin(v1);
          let d;
          if (horizontal) {
            const x = Math.min(a, b), w = Math.abs(b - a);
            d = rad ? `M${x},${start} h${Math.max(0, w - rad)} a${rad},${rad} 0 0 1 ${rad},${rad} v${bw - 2 * rad} a${rad},${rad} 0 0 1 -${rad},${rad} h-${Math.max(0, w - rad)} z` : `M${x},${start} h${w} v${bw} h-${w} z`;
          } else {
            const y = Math.min(a, b), h = Math.abs(b - a);
            d = rad && h > rad ? `M${start},${y + h} v-${h - rad} a${rad},${rad} 0 0 1 ${rad},-${rad} h${bw - 2 * rad} a${rad},${rad} 0 0 1 ${rad},${rad} v${h - rad} z` : `M${start},${y} h${bw} v${h} h-${bw} z`;
          }
          out.push(`<path class="vg-bar" d="${d}" fill="${fill}" fill-opacity="${opacity}">${tip(r)}</path>`);
        });
      } else if (mk.type === "line" || mk.type === "area") {
        const groups = {};
        const cf = enc.color && enc.color.field;
        l.rows.forEach((r) => { const k = cf ? r[cf] : "_"; (groups[k] = groups[k] || []).push(r); });
        let gi = 0;
        for (const [k, rows] of Object.entries(groups)) {
          const pts = rows.map((r) => [cx(r[catE.field]), lin(+r[valE.field]), r]);
          if (!(catEnc && isCat(catEnc))) pts.sort((a, b) => a[0] - b[0]);
          const col = cf ? colorFor(enc, mk, rows[0], li, l.rows) : (mk.color || PALETTE[li % PALETTE.length]);
          const line = pts.map((p, i) => (i ? "L" : "M") + p[0].toFixed(1) + "," + p[1].toFixed(1)).join(" ");
          if (mk.type === "area") {
            const base = lin(Math.max(ns.lo, 0));
            out.push(`<path class="vg-area" d="${line} L${pts[pts.length - 1][0].toFixed(1)},${base} L${pts[0][0].toFixed(1)},${base} z" fill="${col}" fill-opacity="${mk.opacity != null ? mk.opacity : 0.3}"/>`);
          }
          if (mk.type === "line" || mk.line) out.push(`<path class="vg-line" d="${line}" stroke="${col}" stroke-width="${mk.strokeWidth || 2}" fill="none" stroke-linejoin="round" stroke-linecap="round"${mk.strokeDash ? ` stroke-dasharray="${mk.strokeDash.join(" ")}"` : ""}/>`);
          if (mk.point) pts.forEach((p) => out.push(`<circle class="vg-pt" cx="${p[0]}" cy="${p[1]}" r="3.5" fill="${col}">${tip(p[2])}</circle>`));
          gi++;
        }
      } else if (mk.type === "point" || mk.type === "circle" || mk.type === "square") {
        l.rows.forEach((r, i) => out.push(`<circle class="vg-pt" cx="${horizontal ? lin(+r[valE.field]) : cx(r[catE.field])}" cy="${horizontal ? cx(r[catE.field]) : lin(+r[valE.field])}" r="${Math.sqrt((mk.size || 60) / Math.PI)}" fill="${colorFor(enc, mk, r, i, l.rows)}" fill-opacity="${opacity}">${tip(r)}</circle>`));
      } else if (mk.type === "rule") {
        const dash = mk.strokeDash ? ` stroke-dasharray="${mk.strokeDash.join(" ")}"` : "";
        const sw = mk.strokeWidth || 1.5;
        const vE = horizontal ? enc.x : enc.y;
        const cE2 = horizontal ? enc.y : enc.x;
        const vals = [];
        if (vE && vE.datum != null) vals.push([+vE.datum, null]);
        else if (vE && vE.field && !(cE2 && cE2.field)) l.rows.forEach((r) => vals.push([+r[vE.field], r]));
        vals.forEach(([v, r]) => {
          const p = lin(v);
          const col = r ? colorFor(enc, mk, r, 0, l.rows) : (mk.color || "#f28b82");
          if (horizontal) out.push(`<line class="vg-rule" x1="${p}" y1="${M.t}" x2="${p}" y2="${M.t + ph}" stroke="${col}" stroke-width="${sw}"${dash}/>`);
          else out.push(`<line class="vg-rule" x1="${M.l}" y1="${p}" x2="${M.l + pw}" y2="${p}" stroke="${col}" stroke-width="${sw}"${dash}/>`);
          if (mk.label || (enc.text && enc.text.value)) out.push(`<text class="vg-rule-label" x="${M.l + pw - 4}" y="${p - 4}" text-anchor="end" fill="${col}">${esc(mk.label || enc.text.value)}</text>`);
        });
        // rule layered with datum labels from text encoding value is handled above
      } else if (mk.type === "text") {
        const t = enc.text || {};
        l.rows.forEach((r) => {
          const label = t.field ? fmt(isNaN(+r[t.field]) ? r[t.field] : +r[t.field], t.format) : (t.value != null ? t.value : "");
          const x = horizontal ? lin(+r[valE.field]) : cx(r[catE.field]);
          const y = horizontal ? cx(r[catE.field]) : lin(+r[valE.field]);
          const dx = mk.dx != null ? mk.dx : (horizontal ? 4 : 0), dy = mk.dy != null ? mk.dy : (horizontal ? 4 : -6);
          if (!isFinite(x) || !isFinite(y)) return;
          out.push(`<text class="vg-label" x="${x + dx}" y="${y + dy}" text-anchor="${mk.align === "left" ? "start" : horizontal ? "start" : "middle"}" font-size="${mk.fontSize || 11}"${mk.color ? ` fill="${mk.color}"` : ""}>${esc(label)}</text>`);
        });
      }
    });

    if (specTitle) out.push(`<text class="vg-title" x="10" y="14" style="font-size:12px;font-weight:600;fill:var(--c-on)">${esc(trunc(specTitle, Math.floor((W - 20) / 6.6)))}</text>`);
    // ---- legend
    if (hasLegend) {
      let x = M.l;
      cdom.forEach((c, i) => {
        const col = crange[i % crange.length];
        out.push(`<rect x="${x}" y="${specTitle ? 24 : 8}" width="10" height="10" rx="2" fill="${col}"/>`);
        out.push(`<text class="vg-tick" x="${x + 14}" y="${specTitle ? 33 : 17}">${esc(c)}</text>`);
        x += 24 + String(c).length * 6.4;
      });
    }
    return `<svg class="vg" xmlns="http://www.w3.org/2000/svg" viewBox="0 0 ${W} ${H}" width="${W}" height="${H}" role="img" aria-label="${esc(opts.label || "chart")}" data-engine="offline-svg">${out.join("")}</svg>`;
  }

  window.renderVegaLite = renderVegaLite;
})();
