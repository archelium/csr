"""Where to get an item: the card on its page in the Catalog, the lowest price for the lists.

sc_sources.json is from the game files (loot, contract rewards), sc_shops.json from UEX. Both are made by tools/build_shops.py and come with
CSR, no server is asked. Without sc_shops.json the prices are gone and the rest stays. An item nothing is found for is "Not Known"."""
import gzip
import hashlib
import json
import os
import threading

HERE = os.path.dirname(os.path.abspath(__file__))
_LOCK, _GZ = threading.Lock(), {}


def _read(name, *keys):
    try:
        with open(os.path.join(HERE, name), encoding="utf-8") as fh:
            d = json.load(fh)
        return d if all(isinstance(d.get(k), (dict, list)) for k in keys) else {}
    except (OSError, ValueError, AttributeError):
        return {}


def payload():
    """{"loot": [class], "gives": {class: [who]}, "shops", "items", "from", "date"}, the last four empty without the prices."""
    game, uex = _read("sc_sources.json", "loot", "gives"), _read("sc_shops.json", "shops", "items")
    return {"loot": game.get("loot", []), "gives": game.get("gives", {}), "shops": uex.get("shops", []), "items": uex.get("items", {}),
            "from": uex.get("from", ""), "date": uex.get("date", "")}


def answer(etag=None):
    """(code, body, content type, headers) for /api/shops."""
    with _LOCK:
        if not _GZ:
            b = json.dumps(payload(), ensure_ascii=False, separators=(",", ":")).encode()
            _GZ.update(rev=hashlib.sha256(b).hexdigest()[:16], gz=gzip.compress(b, 6))
    head = {"ETag": f'"{_GZ["rev"]}"', "Cache-Control": "no-cache"}
    if etag and _GZ["rev"] in etag:
        return 304, b"", "application/json", head
    return 200, _GZ["gz"], "application/json; charset=utf-8", dict(head, **{"Content-Encoding": "gzip"})


SHOPS_CSS = r"""
.wg .s-bd{max-height:19rem;overflow:auto;scrollbar-width:thin}.it-r.wg-r{grid-template-columns:minmax(0,1fr) auto;cursor:default;min-height:2.1rem}.it-r.wg-r:hover{background:none}button.it-r.wg-r{cursor:pointer}button.it-r.wg-r:hover{background:var(--hover-tint)}
.wg-r .v b{color:var(--tx);font-weight:var(--w-text)}.wg-f{display:block;padding-top:.4rem;border-top:1px solid var(--l2);color:var(--dm);font-size:.84rem}
"""

SHOPS_JS = r"""
// ==== where to get it ====
const WG={d:null,p:null,loot:null};
const wgLoad=()=>WG.p=WG.p||fetch('/api/shops').then(r=>r.ok?r.json():Promise.reject()).then(d=>{ WG.d=d; WG.loot=new Set(d.loot); return d; }).catch(()=>{ WG.p=null; return null; });
const wgOf=c=>((WG.d||{}).items||{})[c]||[];
// the lowest price of a row with all its looks, null when none is for sale
const shopLow=r=>{ if(!WG.d) return null; let low=null; for(const c of [r.c,...(r.sk||[]).map(s=>s[0])]){ const p=wgOf(c)[0]; if(p&&(low==null||p[1]<low)) low=p[1]; } return low; }, shopHas=r=>shopLow(r)!=null;
// the last column of a list, only where something is for sale
const IT_PRICE=['Price, aUEC',(x,r)=>shopLow(r)];
// a list that is open when the data arrives is drawn again where it stands
const wgNeed=()=>{ if(WG.d||WG.p) return; wgLoad().then(d=>{ if(!d||!IT.d) return; const box=document.querySelector('#itT'); if(section==='items'&&box&&!IT.sel){ const y=box.scrollTop; itTable(); box.scrollTop=y; } else if(section==='loadouts'&&LO.list) loDraw(); }); };
const wgDay=(date,old)=>{ const t=new Date(date+'T12:00:00'); t.setDate(t.getDate()-old); return dayShort(`${t.getFullYear()}-${String(t.getMonth()+1).padStart(2,'0')}-${String(t.getDate()).padStart(2,'0')}`); };
// [kind, name, small text, value] of one look: shops, blueprint, contracts, the edition's source, loot
function wgRows(c,bps=[],from=''){
  const d=WG.d; if(!d) return null; const G=(d.gives[c]||[]).concat(from&&!(d.gives[c]||[]).includes(from)?[from]:[]);
  return wgOf(c).map(([n,p,old])=>['shop',d.shops[n][0],`${d.shops[n][1]}, ${d.shops[n][2]}`,p,old]).concat(bps.filter(b=>(b[2]||'').toLowerCase()===c).map(b=>['bp','Blueprint',b[1],bpHas(b)?'Owned':'Missing',b[0]]),
    G.map(w=>['give',w==='Contract'?'Contract':w,w==='Contract'||w==='Wikelo'?'Reward':'','']),WG.loot.has(c)?[['loot','Loot','','Possible']]:[]);
}
function wgHtml(c,bps,from,own){
  const R=wgRows(c,bps,from), d=WG.d; if(!R) return ''; if(!R.length&&own) return '';
  const S=R.filter(r=>r[0]==='shop'), row=([k,n,t,v,x])=>{ const in_=`<span style="min-width:0"><span class="s-cutoff" style="display:block">${esc(n)}</span>${t?`<small class="s-cutoff">${esc(t)}</small>`:''}</span><span class="v ${v==='Owned'?'s-ok':''}">${k==='shop'?`<b>${fmt(v)}</b> aUEC<small class="s-r">${wgDay(d.date,x)}</small>`:v}</span>`; return k==='bp'?`<button type="button" class="it-r wg-r" data-bp="${attrEsc(x)}">${in_}</button>`:`<div class="it-r wg-r">${in_}</div>`; };
  return secBox('Where to Get It',S.length?plural(S.length,'Shop'):'',R.map(row).join('')+(S.length?`<small class="wg-f">Prices From ${esc(d.from)}, ${dayLong(d.date)}</small>`:'')||'<div class="s-empty">Not Known</div>','','wg');
}
// the card's place on the page. It fills when the data is there
const wgCard=(c,bps,from,own)=>{ if(!WG.d) wgLoad().then(d=>{ const e=d&&document.querySelector(`[data-wg="${CSS.escape(c)}"]`); if(e) e.outerHTML=wgHtml(c,bps,from,own); }); return WG.d?wgHtml(c,bps,from,own):`<div data-wg="${attrEsc(c)}" hidden></div>`; };
"""
