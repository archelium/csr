"""Where to get an item: the card on its page in the Catalog, the lowest price for the lists.

sc_sources.json is from the game files (loot, contract rewards), sc_shops.json from Cornerstone. Both are made by tools/build_shops.py and come
with CSR. Newer prices come from CSR's GitHub (sc_prices.py). Without any the prices are gone and the rest stays. An item nothing is found for is "Not Known"."""
import gzip
import hashlib
import json
import os
import re
import threading

import sc_csr_data
import sc_plan
import sc_prices

HERE = os.path.dirname(os.path.abspath(__file__))
_LOCK, _GZ = threading.Lock(), {}
PRICES = sc_prices.Prices(os.path.join(HERE, "sc_shops.json"))


def _read(name, *keys):
    try:
        with open(os.path.join(HERE, name), encoding="utf-8") as fh:
            d = json.load(fh)
        return d if all(isinstance(d.get(k), (dict, list)) for k in keys) else {}
    except (OSError, ValueError, AttributeError):
        return {}


def _plain(s):
    return re.sub(r"[^a-z0-9]", "", s.lower())


def spots(shops):
    """[row of the place list or -1] of every shop [name, place, system]. The prices' names differ a little: GrimHEX, Checkmate Station.
    ARC-L1 is the station there, "ARC-L1 Wide Forest Station", not the point in space."""
    import sc_csr_placedata
    if not shops or not sc_csr_placedata.places_gz()[0]:
        return []
    rows, by = sc_csr_placedata._FILE["rows"], {}
    for i, r in enumerate(rows):
        m = re.match(r"([A-Z]{3}-L\d) .*Station$", r["name"])
        if m:
            by[(_plain(m[1]), r["sys"])] = i
        by.setdefault((_plain(r["name"]), r["sys"]), i)
        by.setdefault((_plain(sc_csr_data.plain(r["name"])), r["sys"]), i)
    codes = {v: k for k, v in sc_plan.SYSTEMS.items()}
    return [next((by[k] for w in (p, re.sub(r" Station$", "", p), re.sub(r" \d+$", "", p)) if (k := (_plain(w), codes.get(s))) in by), -1) for _, p, s in shops]


def payload():
    """{"loot": [class], "gives": {class: [who]}, "shops", "items", "from", "date", "patch", "rev"}, all but the first two empty without the prices."""
    game, (uex, rev) = _read("sc_sources.json", "loot", "gives"), PRICES.current()
    return {"loot": game.get("loot", []), "gives": game.get("gives", {}), "shops": uex.get("shops", []), "at": spots(uex.get("shops", [])), "items": uex.get("items", {}),
            "from": uex.get("from", ""), "date": uex.get("date", ""), "patch": uex.get("patch", ""), "rev": rev[:12]}


def answer(etag=None):
    """(code, body, content type, headers) for /api/shops."""
    with _LOCK:
        if _GZ.get("of") != (PRICES.state() or {}).get("rev", ""):
            b = json.dumps(payload(), ensure_ascii=False, separators=(",", ":")).encode()
            _GZ.update(of=(PRICES.state() or {}).get("rev", ""), rev=hashlib.sha256(b).hexdigest()[:16], gz=gzip.compress(b, 6))
    head = {"ETag": f'"{_GZ["rev"]}"', "Cache-Control": "no-cache"}
    if etag and _GZ["rev"] in etag:
        return 304, b"", "application/json", head
    return 200, _GZ["gz"], "application/json; charset=utf-8", dict(head, **{"Content-Encoding": "gzip"})


def paid(sessions, name=str, also=()):
    """{class: [day, aUEC apiece, shop or ""]} of the last purchase, out of what CSR keeps of every session. The shop only where the session
    bought in a single one, a session doesn't say which item came from where. also: {the game's class: CSR's}."""
    out, also = {}, dict(also)
    for s in sorted((s for s in sessions if s.get("start") and s.get("item_qty")), key=lambda s: s["start"]):
        shop = name(next(iter(s["shops"]))) if len(s.get("shops") or ()) == 1 else ""
        for item, n in s["item_qty"].items():
            spent, c = (s.get("item_spend") or {}).get(item) or 0, item.lower()
            if n > 0 and spent > 0:
                out[also.get(c, c)] = [s["start"].date().isoformat(), round(spent / n), shop]
    return out


SHOPS_CSS = r"""
/* the card gives way when the column is short: its list scrolls, title and source stay */
.it-3 .s-sec.wg{flex:0 1 auto;min-height:11rem;display:flex;flex-direction:column}.wg>.s-hd,.wg>.wg-f{flex:none}.wg .s-bd>*{flex:none}.wg .s-bd{flex:0 1 auto;min-height:0;max-height:19rem;overflow:auto;scrollbar-width:thin}.it-r.wg-r{grid-template-columns:minmax(0,1fr) auto;cursor:default;min-height:2.1rem}.it-r.wg-r:hover{background:none}button.it-r.wg-r{cursor:pointer}button.it-r.wg-r:hover{background:var(--hover-tint)}
.wg-o{display:flex;flex-wrap:wrap;gap:.2rem .8rem;align-items:center;padding:.15rem 0 .35rem}.wg-o small{color:var(--lb);font-size:.84rem;min-width:0}.it-r .v.s-ok{color:var(--ok)}.it-r .v.s-key{color:var(--accent-text)}.wg-r .v b{color:var(--tx);font-weight:var(--w-text)}.it-r.wg-m{display:block;color:var(--lb);min-height:0;padding:.4rem 0}.wg-f{display:block;padding:.4rem var(--in,1rem);border-top:1px solid var(--l2);color:var(--dm);font-size:.84rem}
"""

SHOPS_JS = r"""
// ==== where to get it ====
const WG={d:null,p:null,loot:null,paid:{},who:''};
// your own last purchases, for the account on the page
async function wgPaid(){ const k=currentChannel+'|'+currentAccount; if(WG.who===k) return; const d=await fetch('/api/paid?channel='+encodeURIComponent(currentChannel)+'&account='+encodeURIComponent(currentAccount)).then(r=>r.ok?r.json():{}).catch(()=>({})); WG.who=k; WG.paid=d; }
// the patch of the prices where it isn't the one you play
const wgPatch=(p,mine)=>{ const n=s=>(/^\d+\.\d+/.exec(s||'')||[''])[0], a=n(p), b=n(mine===undefined?((A()||{}).career||{}).build:mine); return a&&b&&a!==b?`, Patch\u00a0${a}`:''; };
const wgLoad=()=>WG.p=WG.p||fetch('/api/shops').then(r=>r.ok?r.json():Promise.reject()).then(d=>{ WG.d=d; WG.loot=new Set(d.loot); return d; }).catch(()=>{ WG.p=null; return null; });
const wgOf=c=>((WG.d||{}).items||{})[c]||[];
// the lowest price of a row with all its looks, null when none is for sale
const shopLow=r=>{ if(!WG.d) return null; let low=null; for(const c of [r.c,...(r.sk||[]).map(s=>s[0])]){ const p=wgOf(c)[0]; if(p&&(low==null||p[1]<low)) low=p[1]; } return low; }, shopHas=r=>shopLow(r)!=null;
// the last column of a list, only where something is for sale
const IT_PRICE=['Price, aUEC',(x,r)=>shopLow(r)];
// a list that is open when the data arrives is drawn again where it stands
const wgLists=()=>{ if(!IT.d) return; const box=document.querySelector('#itT'); if(section==='items'&&box&&!IT.sel){ const y=box.scrollTop; itTable(); box.scrollTop=y; } else if(section==='loadouts'&&LO.list) loDraw(); };
const wgNeed=()=>{ if(WG.d||WG.p) return; wgLoad().then(d=>{ if(d) wgLists(); }); };
// CSR got newer prices: what is on the screen shows them, an open list of shops stays open
function wgNews(p){ if(!p||!WG.d||WG.d.rev===p.rev||WG.busy) return; WG.busy=true; WG.p=null; wgLoad().then(d=>{ WG.busy=false; if(!d) return;
  const s=document.querySelector('.wg[data-wgc]'), a=s&&WG_ARGS[s.dataset.wgc]; if(a){ const y=s.querySelector('.s-bd').scrollTop, had=s.contains(document.activeElement); s.outerHTML=wgHtml(s.dataset.wgc,...a,!!s.dataset.wgo); const n=document.querySelector('.wg .s-bd'); if(n){ n.scrollTop=y; if(had){ n.tabIndex=-1; n.focus({preventScroll:true}); } } }
  else wgLists(); }); }
const wgDay=(date,old)=>{ const t=new Date(date+'T12:00:00'); t.setDate(t.getDate()-old); return dayShort(`${t.getFullYear()}-${String(t.getMonth()+1).padStart(2,'0')}-${String(t.getDate()).padStart(2,'0')}`); };
// [kind, name, small text, value] of one look: shops, blueprint, contracts, the edition's source, loot
function wgRows(c,bps=[],from=''){
  const d=WG.d; if(!d) return null; const G=(d.gives[c]||[]).concat(from&&!(d.gives[c]||[]).includes(from)?[from]:[]);
  return wgOf(c).map(([n,p,old])=>['shop',d.shops[n][0],`${d.shops[n][1]}, ${d.shops[n][2]}`,p,old,(d.at||[])[n]??-1]).concat(WG.paid[c]?[['paid','You Paid',WG.paid[c][2],WG.paid[c][1],WG.paid[c][0]]]:[]).concat(bps.filter(b=>(b[2]||'').toLowerCase()===c).map(b=>['bp','Blueprint',b[1],bpStatus(b)[1],b[0],,bpStatus(b)[0]]),
    G.map(w=>['give',w==='Contract'?'Contract':w,w==='Contract'||w==='Wikelo'?'Reward':'','']),WG.loot.has(c)?[['loot','Loot','','Possible']]:[]);
}
const WG_SOME=5;
// the shops by price or by the way to them. Where you are is asked for once, without it the price stays
const WG_BY={near:false,at:''};
function wgFar(S){ const me=plMe(); if(!me) return null; const L=S.map((r,i)=>[r,r[5]>=0?me.km(r[5]):null,i]); L.sort((a,b)=>(a[1]??1e15)-(b[1]??1e15)||a[0][3]-b[0][3]||a[2]-b[2]); return {n:me.n,L:L.map(([r,d])=>[...r.slice(0,2),`${r[2]}, ${d==null?r[5]<0?'Distance Unknown':'Other System':d<.05?'Here':kmText(d,1)}`,...r.slice(3)])}; }
const wgAgain=(s,all)=>{ const c=s.dataset.wgc; s.outerHTML=wgHtml(c,...WG_ARGS[c],all); };
document.addEventListener('click',e=>{ const b=e.target.closest&&e.target.closest('[data-wgby]'); if(!b) return; const near=b.dataset.wgby==='near', s=b.closest('.wg'), c=s.dataset.wgc, go=()=>{ const q=document.querySelector(`.wg[data-wgc="${CSS.escape(c)}"]`); if(!q) return; wgAgain(q,!!q.dataset.wgo); const n=document.querySelector(`[data-wgby="${b.dataset.wgby}"]`); if(n) n.focus({preventScroll:true}); };
  WG_BY.near=near; if(near&&(!PLC||!PLN)) plcLoad(()=>Promise.resolve(PLN||plnLoad(true)).then(go)); else go(); });
function wgHtml(c,bps,from,own,all){
  const R=wgRows(c,bps,from), d=WG.d; if(!R) return ''; if(!R.length&&own) return '';
  let S=R.filter(r=>r[0]==='shop'); const many=S.length>WG_SOME+1&&!!SECTIONS.places, F=many&&WG_BY.near&&PLC?wgFar(S):null; if(F){ S=F.L; R.splice(0,S.length,...S); }
  const by=many?`<div class="wg-o"><div class="s-seg s" role="group" aria-label="Sort By">${[['price','Lowest Price'],['near','Nearest']].map(([k,t])=>`<button type="button" data-wgby="${k}" class="${(k==='near')===!!F?'on':''}" aria-pressed="${(k==='near')===!!F}">${t}</button>`).join('')}</div>${F?`<small class="s-cutoff">From ${esc(F.n)}</small>`:WG_BY.near&&PLC?'<small role="status">Your Position Is Not Known</small>':''}</div>`:'', row=([k,n,t,v,x,at,c1])=>{ const in_=`<span style="min-width:0"><span class="s-cutoff" style="display:block">${esc(n)}</span>${t?`<small class="s-cutoff">${esc(t)}</small>`:''}</span><span class="v ${c1||''}">${k==='shop'||k==='paid'?`<b>${fmt(v)}</b> aUEC<small class="s-r">${k==='paid'?dayLong(x):x==null?'':wgDay(d.date,x)}</small>`:v}</span>`; return k==='shop'&&at>=0&&SECTIONS.places?`<button type="button" class="it-r wg-r" data-shopat="${at}" title="Show on Map">${in_}</button>`:k==='bp'?`<button type="button" class="it-r wg-r" data-bp="${attrEsc(x)}">${in_}</button>`:`<div class="it-r wg-r">${in_}</div>`; };
  return secBox('Where to Get It',S.length?plural(S.length,'Shop'):'',by+(all||S.length<=WG_SOME+1?R.map(row).join(''):S.slice(0,WG_SOME).map(row).join('')+`<button type="button" class="it-r wg-m" data-wgall="${attrEsc(c)}">${plural(S.length-WG_SOME,'More Shop')}</button>`+R.slice(S.length).map(row).join(''))||'<div class="s-empty">Not Known</div>','','wg').replace(/<\/section>$/,()=>(S.length?`<small class="wg-f">Prices From ${esc(d.from)}, ${dayLong(d.date)}${wgPatch(d.patch)}</small>`:'')+'</section>').replace(/^<section/,()=>`<section data-wgc="${attrEsc(c)}"${all?' data-wgo="1"':''}`).replace('<div class="s-bd"','<div class="s-bd" data-keep="wg"');
}
// a shop leads to its place, the way back to what it sells
document.addEventListener('click',e=>{ const b=e.target.closest&&e.target.closest('[data-shopat]'); if(b) plcLoad(()=>openPlace(+b.dataset.shopat)); });
// the shops that were left out
const WG_ARGS={};
document.addEventListener('click',e=>{ const b=e.target.closest&&e.target.closest('[data-wgall]'); if(!b) return; const c=b.dataset.wgall, s=b.closest('.wg'), a=WG_ARGS[c]; if(!s||!a) return; const y=s.querySelector('.s-bd').scrollTop; s.outerHTML=wgHtml(c,...a,true); const n=document.querySelector('.wg .s-bd'); if(n){ n.tabIndex=-1; n.focus({preventScroll:true}); n.scrollTop=y; } });
// the card's place on the page. It fills when the data is there
const wgCard=(c,bps,from,own)=>{ WG_ARGS[c]=[bps,from,own]; const ok=WG.d&&WG.who===currentChannel+'|'+currentAccount; if(!ok) Promise.all([wgLoad(),wgPaid()]).then(([d])=>{ const e=d&&document.querySelector(`[data-wg="${CSS.escape(c)}"]`); if(e) e.outerHTML=wgHtml(c,bps,from,own); }); return ok?wgHtml(c,bps,from,own):`<div data-wg="${attrEsc(c)}" hidden></div>`; };
"""
