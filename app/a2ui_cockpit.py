# Copyright 2026 Google LLC

"""Live Fleet Command Center (Canvas + IFrameSrcdoc) A2UI card.

``build_fleet_canvas_cockpit_card`` renders a Canvas side panel that wraps one
self-contained, zero-dependency HTML/SVG dashboard (no network, no external
scripts or fonts). The dashboard is populated from the live database snapshot
at build time: store selector, SVG gauge arcs, cold-chain temperatures, budget
bars, anomaly radar, PO log and bean/milk filters, with dark and light themes.
"""

from __future__ import annotations

import json
from typing import Any

from app.a2ui_config import _ascii_text, assemble_surface
from app.a2ui_data import build_snapshot, money0

COCKPIT_SURFACE_ID = "fleet_command_center"
COCKPIT_IFRAME_HEIGHT = 820


def _payload(snap: dict[str, Any]) -> dict[str, Any]:
    stores = []
    for st in snap["stores"]:
        stores.append(
            {
                "id": st["store_id"],
                "name": st["name"],
                "num": st["number"],
                "manager": st["manager"],
                "status": st["status"],
                "budget": st["budget"],
                "mtd": st["mtd"],
                "bins": [
                    {
                        "k": b["item_key"],
                        "n": b["item_name"],
                        "c": b["category"],
                        "l": b["level"],
                        "kg": b["kg"],
                        "h": min(b["hours_left"], 99.0),
                        "t": b["temp_c"],
                        "p": b["pressure_bar"],
                    }
                    for b in st["bins"]
                ],
            }
        )
    pos = [
        {
            "po": p["po_number"],
            "store": p["store_id"],
            "item": p["item_name"],
            "qty": p["quantity_kg"],
            "status": str(p["status"]).replace("_", " ").title(),
            "eta": str(p["eta_delivery"]),
        }
        for p in snap["pos"][:25]
    ]
    anomalies = [
        {"store": a["store_id"], "sev": "crit" if a["severity"] == "CRITICAL" else "warn", "text": a["detail"], "bin": a["bin_id"]}
        for a in snap["anomalies"]
    ]
    return {"stores": stores, "pos": pos, "anomalies": anomalies}


def _safe_json(data: Any) -> str:
    text = json.dumps(data, ensure_ascii=True, separators=(",", ":"))
    return text.replace("</", "<\\/").replace("<!--", "<\\!--")


_HTML = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta http-equiv="Content-Security-Policy" content="default-src 'none'; style-src 'unsafe-inline'; script-src 'unsafe-inline'; img-src data:">
<meta name="color-scheme" content="light dark">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Live Fleet Command Center</title>
<style>
:root{--bg:#f6f8f9;--panel:#fff;--ink:#1f2933;--mute:#5f6b76;--line:#dfe5e9;--ok:#00897b;--warn:#f9ab00;--crit:#d93025;--track:#e3e8eb;--accent:#00897b}
@media (prefers-color-scheme:dark){:root:not([data-theme=light]){--bg:#101619;--panel:#182126;--ink:#e8eef1;--mute:#9aa8b1;--line:#27343b;--track:#2a373e;--ok:#26a69a;--warn:#ffca28;--crit:#ff6b5e}}
:root[data-theme=dark]{--bg:#101619;--panel:#182126;--ink:#e8eef1;--mute:#9aa8b1;--line:#27343b;--track:#2a373e;--ok:#26a69a;--warn:#ffca28;--crit:#ff6b5e}
*{box-sizing:border-box}html,body{margin:0;height:100%}
body{font-family:'Google Sans',Roboto,Arial,sans-serif;background:var(--bg);color:var(--ink);font-size:13px;overflow-y:auto}
header{display:flex;flex-wrap:wrap;gap:8px;align-items:center;justify-content:space-between;padding:12px 14px;border-bottom:1px solid var(--line);background:var(--panel);position:sticky;top:0;z-index:2}
h1{font-size:16px;margin:0;font-weight:600}h2{font-size:12px;margin:0 0 8px;text-transform:uppercase;letter-spacing:.06em;color:var(--mute);font-weight:600}
.pill{display:inline-block;padding:2px 10px;border-radius:12px;font-size:11px;font-weight:600;color:#fff}
.ok{background:var(--ok)}.warn{background:var(--warn);color:#1f2933}.crit{background:var(--crit)}
.bar{display:flex;flex-wrap:wrap;gap:6px;align-items:center}
select,button{font:inherit;color:var(--ink);background:var(--panel);border:1px solid var(--line);border-radius:16px;padding:5px 12px;cursor:pointer}
button.on{background:var(--accent);color:#fff;border-color:var(--accent)}button.go{background:var(--accent);color:#fff;border-color:var(--accent)}
main{padding:12px;display:grid;gap:12px;grid-template-columns:repeat(auto-fit,minmax(300px,1fr))}
section{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:12px;min-width:0}
.wide{grid-column:1/-1}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(120px,1fr));gap:10px}
.kpi{background:var(--panel);border:1px solid var(--line);border-radius:12px;padding:10px}
.kpi b{display:block;font-size:22px;line-height:1.1}.kpi span{color:var(--mute);font-size:11px}
.gauges{display:grid;grid-template-columns:repeat(auto-fill,minmax(104px,1fr));gap:8px}
.g{text-align:center;padding:4px}.g svg{width:96px;height:62px}.g .n{font-size:11px;line-height:1.2;min-height:26px}.g .v{font-weight:700;font-size:14px}
.row{display:flex;align-items:center;gap:8px;margin:7px 0}.row .lbl{width:150px;flex:none;font-size:12px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.trk{flex:1;height:10px;border-radius:5px;background:var(--track);position:relative;overflow:hidden}.fill{height:100%;border-radius:5px}
.row .val{width:96px;flex:none;text-align:right;font-size:12px;color:var(--mute)}
table{width:100%;border-collapse:collapse;font-size:12px}th,td{text-align:left;padding:5px 6px;border-bottom:1px solid var(--line)}th{color:var(--mute);font-weight:600}
.empty{color:var(--mute);padding:8px 0}.ax{font-size:10px;fill:var(--mute)}
.alist div{padding:6px 8px;border-left:3px solid var(--crit);background:var(--bg);margin:6px 0;border-radius:4px}.alist .w{border-color:var(--warn)}
</style></head><body>
<header>
<div><h1>Live Fleet Command Center</h1><div style="color:var(--mute);font-size:11px" id="sub"></div></div>
<div class="bar"><span id="status" class="pill ok">NOMINAL</span>
<select id="store" aria-label="Store"></select>
<span id="cats"></span>
<button id="theme" aria-label="Toggle theme">Theme</button></div>
</header>
<main>
<div class="wide kpis" id="kpis"></div>
<section><h2>Bin levels</h2><div class="gauges" id="gauges"></div></section>
<section><h2>Cold-chain temperatures (warmest first)</h2><div id="temps"></div></section>
<section><h2>Month-to-date spend vs budget</h2><div id="budget"></div></section>
<section><h2>Anomaly radar</h2><div id="radar" style="text-align:center"></div><div class="alist" id="alerts"></div></section>
<section class="wide"><h2>Purchase order log</h2><div id="pos"></div></section>
<section class="wide"><h2>Quick actions</h2><div class="bar" id="actions"></div></section>
</main>
<script>
var D=__DATA__;
var scope='all',cat='all';
function $(i){return document.getElementById(i)}
function css(n){return getComputedStyle(document.documentElement).getPropertyValue(n).trim()}
function col(s){return s==='crit'?css('--crit'):s==='warn'?css('--warn'):css('--ok')}
function st(l){return l<=15?'crit':l<=30?'warn':'ok'}
function esc(s){return String(s).replace(/[&<>"]/g,function(c){return {'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]})}
function money(n){return '$'+Math.round(n).toString().replace(/\B(?=(\d{3})+(?!\d))/g,',')}
function act(name,prompt){try{parent.postMessage({type:'a2ui_action',action:name,data:{prompt:prompt}},'*')}catch(e){}}
function scoped(){return D.stores.filter(function(s){return scope==='all'||s.id===scope})}
function inCat(b){return cat==='all'||(cat==='other'?(b.c!=='beans'&&b.c!=='milk'):b.c===cat)}
function bins(){var o=[];scoped().forEach(function(s){s.bins.forEach(function(b){if(inCat(b)){o.push({s:s,b:b})}})});return o}
function arc(l,c){var a=Math.PI*(1-Math.min(100,Math.max(0,l))/100),r=38,cx=48,cy=50;
 var x=cx+r*Math.cos(a),y=cy-r*Math.sin(a);
 return '<svg viewBox="0 0 96 62"><path d="M10 50 A38 38 0 0 1 86 50" fill="none" stroke="'+css('--track')+'" stroke-width="9" stroke-linecap="round"/>'+
 (l>0?'<path d="M10 50 A38 38 0 0 1 '+x.toFixed(1)+' '+y.toFixed(1)+'" fill="none" stroke="'+c+'" stroke-width="9" stroke-linecap="round"/>':'')+'</svg>'}
function render(){
 var S=scoped(),all=bins(),crit=0,low=0;all.forEach(function(x){var q=st(x.b.l);if(q==='crit')crit++;else if(q==='warn')low++});
 var an=D.anomalies.filter(function(a){return scope==='all'||a.store===scope});
 var bud=0,mtd=0;S.forEach(function(s){bud+=s.budget;mtd+=s.mtd});
 var worst=crit?'crit':(low||an.length)?'warn':'ok';
 var p=$('status');p.textContent=worst==='ok'?'NOMINAL':worst==='warn'?'ATTENTION':'ACTION NEEDED';p.className='pill '+worst;
 $('sub').textContent=S.length+' store'+(S.length>1?'s':'')+' | '+all.length+' bins | '+an.length+' equipment anomal'+(an.length===1?'y':'ies');
 $('kpis').innerHTML=[['Reorder-now bins (15% or less)',crit,crit?'crit':'ok'],['Low bins (30% or less)',low,low?'warn':'ok'],['Healthy bins',all.length-crit-low+'/'+all.length,'ok'],
  ['Spend vs budget',money(mtd)+' / '+money(bud)+' ('+(bud?Math.round(100*mtd/bud):0)+'%)','ok'],['Equipment anomalies',an.length,an.length?'warn':'ok']].map(function(k){
  return '<div class="kpi"><b style="color:'+css(k[2]==='crit'?'--crit':k[2]==='warn'?'--warn':'--ok')+(String(k[1]).length>8?';font-size:15px':'')+'">'+k[1]+'</b><span>'+k[0]+'</span></div>'}).join('');
 var g='';if(scope==='all'&&cat==='all'){S.forEach(function(s){var m=s.bins.reduce(function(a,b){return b.l<a.l?b:a},s.bins[0]),c=col(st(m.l));
  g+='<div class="g">'+arc(m.l,c)+'<div class="v" style="color:'+c+'">'+Math.round(m.l)+'%</div><div class="n">'+esc(s.name)+'<br>'+esc(m.n)+'</div></div>'})}
 else{all.sort(function(a,b){return a.b.l-b.b.l}).forEach(function(x){var c=col(st(x.b.l));
  g+='<div class="g">'+arc(x.b.l,c)+'<div class="v" style="color:'+c+'">'+Math.round(x.b.l)+'%</div><div class="n">'+esc(x.b.n)+(scope==='all'?'<br>'+esc(x.s.name):'')+'</div></div>'})}
 $('gauges').innerHTML=g||'<div class="empty">No bins match this filter.</div>';
 var t='',cold=[];S.forEach(function(s){s.bins.forEach(function(b){if(b.c==='milk'||b.c==='concentrate')cold.push({s:s,b:b})})});
 cold.sort(function(a,b){return b.b.t-a.b.t});if(scope==='all')cold=cold.slice(0,6);
 cold.forEach(function(x){var s=x.s,b=x.b;
  var c=b.t>8?css('--crit'):b.t>5?css('--warn'):css('--ok');t+='<div class="row"><div class="lbl" title="'+esc(b.n)+'">'+esc(scope==='all'?s.name.split(' ')[0]+': ':'')+esc(b.n)+'</div><div class="trk"><div class="fill" style="width:'+Math.min(100,Math.max(4,b.t/10*100))+'%;background:'+c+'"></div></div><div class="val">'+b.t.toFixed(1)+' C (max 5.0)</div></div>'});
 $('temps').innerHTML=t||'<div class="empty">No cold-chain bins in scope.</div>';
 var bh='';S.forEach(function(s){var pc=s.budget?100*s.mtd/s.budget:0,c=pc>=90?css('--warn'):css('--ok');
  bh+='<div class="row"><div class="lbl">'+esc(s.name)+'</div><div class="trk"><div class="fill" style="width:'+Math.min(100,pc)+'%;background:'+c+'"></div></div><div class="val">'+money(s.mtd)+' / '+money(s.budget)+'</div></div>'});
 $('budget').innerHTML=bh;
 var ax=[['Stock risk',0],['Cold chain',0],['Pressure',0],['Budget used',0],['Anomalies',Math.min(100,an.length*40)]];
 S.forEach(function(s){var mn=Math.min.apply(null,s.bins.map(function(b){return b.l}));ax[0][1]=Math.max(ax[0][1],100-mn);
  ax[3][1]=Math.max(ax[3][1],s.budget?100*s.mtd/s.budget:0);
  s.bins.forEach(function(b){if(b.c==='milk'||b.c==='concentrate')ax[1][1]=Math.max(ax[1][1],Math.max(0,Math.min(100,(b.t-3)/(8-3)*100)));
   ax[2][1]=Math.max(ax[2][1],Math.min(100,Math.abs(b.p-1.02)/0.15*100))})});
 var cx=130,cy=120,R=90,n=ax.length,pts=[],lab='',grid='';
 [0.33,0.66,1].forEach(function(f){var q=[];ax.forEach(function(a,i){var an2=-Math.PI/2+2*Math.PI*i/n;q.push((cx+R*f*Math.cos(an2)).toFixed(1)+','+(cy+R*f*Math.sin(an2)).toFixed(1))});grid+='<polygon points="'+q.join(' ')+'" fill="none" stroke="'+css('--line')+'"/>'});
 ax.forEach(function(a,i){var an2=-Math.PI/2+2*Math.PI*i/n,f=Math.max(0.04,a[1]/100);pts.push((cx+R*f*Math.cos(an2)).toFixed(1)+','+(cy+R*f*Math.sin(an2)).toFixed(1));
  lab+='<text class="ax" text-anchor="middle" x="'+(cx+(R+16)*Math.cos(an2)).toFixed(1)+'" y="'+(cy+(R+16)*Math.sin(an2)+3).toFixed(1)+'">'+a[0]+' '+Math.round(a[1])+'</text>'});
 var rc=worst==='CRITICAL'?css('--crit'):worst==='WARNING'?css('--warn'):css('--ok');
 $('radar').innerHTML='<svg viewBox="0 0 260 240" width="260" height="240" role="img" aria-label="Anomaly radar">'+grid+'<polygon points="'+pts.join(' ')+'" fill="'+rc+'" fill-opacity=".25" stroke="'+rc+'" stroke-width="2"/>'+lab+'</svg>';
 $('alerts').innerHTML=an.length?an.map(function(a){return '<div class="'+(a.sev==='crit'?'':'w')+'"><b>'+(a.sev==='crit'?'Alert':'Warning')+'</b> '+esc(a.text)+' ('+esc(a.bin)+')</div>'}).join(''):'<div class="empty">No equipment anomalies - all sensors nominal.</div>';
 var po=D.pos.filter(function(x){return scope==='all'||x.store===scope});
 $('pos').innerHTML=po.length?'<table><tr><th>PO</th><th>Store</th><th>Item</th><th>Qty</th><th>Status</th><th>ETA</th></tr>'+po.map(function(x){return '<tr><td>'+esc(x.po)+'</td><td>'+esc(x.store)+'</td><td>'+esc(x.item)+'</td><td>'+x.qty+' kg</td><td>'+esc(x.status)+'</td><td>'+esc(x.eta)+'</td></tr>'}).join('')+'</table>':'<div class="empty">No purchase orders yet.</div>';
 var low0=all.filter(function(x){return st(x.b.l)!=='ok'}).sort(function(a,b){return a.b.l-b.b.l})[0],ah='';
 if(low0){ah+='<button class="go" data-a="reorder_form_'+low0.s.id+'_'+low0.b.k+'">Reorder '+esc(low0.b.n)+'</button>'}
 ah+='<button data-a="view_budget">Spend vs budget card</button><button data-a="view_fleet">Fleet inventory card</button><button data-a="diag_'+(scope==='all'?'all':scope)+'">Equipment scan</button>';
 $('actions').innerHTML=ah;
 Array.prototype.forEach.call($('actions').querySelectorAll('button'),function(b){b.onclick=function(){act(b.getAttribute('data-a'),b.textContent)}});
}
function init(){var sel=$('store');sel.innerHTML='<option value="all">All stores</option>'+D.stores.map(function(s){return '<option value="'+s.id+'">'+esc(s.name)+' (#'+s.num+')</option>'}).join('');
 sel.onchange=function(){scope=sel.value;render()};
 var cs=[['all','All'],['beans','Beans'],['milk','Milk'],['other','Other']];
 $('cats').innerHTML=cs.map(function(c){return '<button data-c="'+c[0]+'" class="'+(c[0]==='all'?'on':'')+'">'+c[1]+'</button>'}).join('');
 Array.prototype.forEach.call($('cats').querySelectorAll('button'),function(b){b.onclick=function(){cat=b.getAttribute('data-c');Array.prototype.forEach.call($('cats').querySelectorAll('button'),function(x){x.className=x===b?'on':''});render()}});
 $('theme').onclick=function(){var r=document.documentElement,d=r.getAttribute('data-theme')||(window.matchMedia&&matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light');r.setAttribute('data-theme',d==='dark'?'light':'dark');render()};
 render()}
init();
</script></body></html>
"""


def build_fleet_canvas_cockpit_card(store_id: str | None = None) -> list[dict[str, Any]]:
    """Canvas (autoOpen) wrapping the self-contained Live Fleet Command Center."""
    snap = build_snapshot()
    payload = _payload(snap)
    html = _HTML.replace("__DATA__", _safe_json(payload))
    crit = len(snap["critical"])
    low = len(snap["warning"])
    anomalies = len(snap["anomalies"])
    if crit or low or anomalies:
        desc = (
            f"{crit} critical, {low} low bins, {anomalies} equipment anomalies. "
            f"MTD spend {money0(snap['mtd_total'])} of {money0(snap['budget_total'])}."
        )
    else:
        desc = (
            f"All {len(snap['bins'])} bins healthy across {len(snap['stores'])} stores. "
            f"MTD spend {money0(snap['mtd_total'])} of {money0(snap['budget_total'])}."
        )
    components = [
        {
            "id": "root",
            "component": "Canvas",
            "cardTitle": "Live Fleet Command Center",
            "cardDescription": _ascii_text(desc),
            "cardIcon": "space_dashboard",
            "autoOpen": True,
            "children": ["panel"],
        },
        {"id": "panel", "component": "MaterialColumn", "align": "stretch", "children": ["cockpit_frame"]},
        {
            "id": "cockpit_frame",
            "component": "IFrameSrcdoc",
            "title": "Live Fleet Command Center",
            "height": COCKPIT_IFRAME_HEIGHT,
            "htmlContent": html,
        },
    ]
    return assemble_surface(COCKPIT_SURFACE_ID, components, {"snapshot": {"stores": len(snap["stores"])}})
