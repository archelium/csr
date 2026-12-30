"""The Mission Plan on Kestrel's MAIN page: a NEXT STOP card in the pinned contract's place and the stops still ahead beside
the ship. The stops come from sc_csr_placedata.for_kestrel(), with the plan or for one place of the Places page."""

ROUTE_CSS = r"""
#pin .ob.rs{height:23px;gap:0;font-size:14px}#pin .ob.rs::before{display:none}#pin .ob.rs i{font-style:normal;font-size:11.5px;font-weight:700;letter-spacing:.06em;color:var(--lb);width:64px;flex:none}#pin .ob.rs b{width:34px;flex:none;margin:0 9px 0 0;color:var(--tx);font-size:15px;text-align:right}#pin .ob.rs span{overflow:hidden;text-overflow:ellipsis}#pin .pn.rs{pointer-events:none}
.ls p.rr{display:grid;grid-template-columns:22px minmax(0,1fr) 44px 38px;gap:6px;align-items:center}.ls p.rr b{text-align:right}.ls p.rr i{font-style:normal;width:20px;height:20px;border-radius:50%;background:#2a323b;color:var(--tx);font-size:12px;font-weight:700;display:flex;align-items:center;justify-content:center}.ls p.rr.nx i{background:var(--am);color:#0b0d10}.ls p.rr.nx{color:var(--tx);background:#1b2128;box-shadow:-6px 0 0 #1b2128,6px 0 0 #1b2128}
.ls p.rr.hd{height:20px;font-size:11.5px;letter-spacing:.08em;color:var(--lb)}.ls p.rr.hd b{color:var(--lb);font-weight:600}.ls p.rz{height:22px;font-size:11.5px;letter-spacing:.08em;font-weight:600;color:var(--lb);margin-top:4px;box-shadow:var(--groove)}.ls p.rr.end{margin-top:4px;box-shadow:var(--groove)}
.rh{margin-top:12px;padding-top:10px;box-shadow:var(--groove);color:var(--tx)}.rh .h{display:flex;justify-content:space-between;align-items:baseline;gap:8px;font-size:11.5px;letter-spacing:.08em;font-weight:600;color:var(--lb);white-space:nowrap}.rh .h span:first-child{overflow:hidden;text-overflow:ellipsis}.rh .h b{font-size:19px;letter-spacing:0;color:var(--tx)}.rh .h em{font-style:normal;font-size:12.5px;letter-spacing:0}.rh .a,.rh .h b.a{color:var(--am)}
.rh .rhb{display:flex;gap:2px;height:22px;margin:6px 0 7px;border-radius:3px;overflow:hidden;background:#07090b;box-shadow:inset 0 1px 3px #000}.rh .rhb u{text-decoration:none;flex:none;display:flex;align-items:center;justify-content:center;min-width:0;overflow:hidden;font-size:13px;font-weight:700;color:#0b0d10;background:linear-gradient(#f4f7fa,#b9c3cd)}.rh .rhb u.x{background:var(--am)}.rh .rhb u.o{background:repeating-linear-gradient(135deg,#ffb84d 0 6px,#7d4f0c 6px 12px)}
.rh .o{display:grid;grid-template-columns:22px minmax(0,1fr) auto;gap:8px;align-items:center;height:27px;font-size:14px}.rh .o i{font-style:normal;width:20px;height:20px;border-radius:50%;background:#2a323b;font-size:12px;font-weight:700;display:flex;align-items:center;justify-content:center}.rh .o i.x{background:var(--am);color:#0b0d10}.rh .o span{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.rh .o span em{font-style:normal;color:var(--lb);margin-left:9px;font-size:13px}
"""

ROUTE_MODEL_JS = r"""
/* the stops as rows of the list: [{h: heading}, {k: number, s: the stop, nx: the next one, no: more fuel than the tank has by then}, {more: stops left out}].
   A heading comes where the system changes. n: rows there is room for, fuel: % in the tank or null */
function routeRows(stops, n, fuel) {
  const out = [];
  let used = 0;
  for (let k = 0; k < stops.length; k++) {
    const s = stops[k], turn = k > 0 && stops[k - 1].system !== s.system, left = stops.length - k;
    used += s.fuel || 0;
    if (k && out.length + (turn ? 2 : 1) + (left > 1 ? 1 : 0) > n) { out.push({more: left}); break; }
    if (turn) out.push({h: String(s.system || '').toUpperCase()});
    out.push({k: k + 1, s, nx: !k, no: fuel != null && s.fuel != null && used > fuel});
  }
  return out;
}
/* two stops can share a name, their area tells them apart. short: the area alone, for the list */
function routeName(s, stops, short) {
  const same = s.area && stops.some(q => q !== s && q.name === s.name);
  return !same ? s.name : short ? s.area : s.name + ', ' + s.area;
}
/* what the card says to do: [word, SCU or null, goods], three lines at most */
function routeTasks(s) {
  const L = (s.un || []).map(x => ['UNLOAD', x[0], x[1]]).concat((s.lo || []).map(x => ['LOAD', x[0], x[1]]));
  return L.length > 2 ? [L[0], ['', null, '+' + (L.length - 1) + ' more']] : L;
}
/* the hold when you leave the next stop: sections from the back to the door [[stop, share of the bar in %]], what is too much, and
   `rows` pieces of cargo, first in first, the ones by the door last. More pieces than that end in a line of their own */
function holdView(h, rows) {
  if (!h || !h.load.length) return null;
  const over = h.cap == null ? 0 : Math.max(0, h.scu - h.cap), full = Math.max(h.cap || 0, h.scu, 1), by = [], next = Math.min(...h.load.map(x => x[2]));
  for (const x of h.load) { const l = by[by.length - 1]; if (l && l[0] === x[2]) l[1] += x[1]; else by.push([x[2], x[1]]); }
  let cut = over;
  for (let i = by.length - 1; i >= 0 && cut > 0; i--) { const c = Math.min(cut, by[i][1]); by[i][1] -= c; cut -= c; }
  const L = h.load.map((x, i) => ({g: x[0], q: x[1], k: x[2], where: i === h.load.length - 1 ? 'Door' : i ? '' : 'Back', on: !x[3]}));
  if (L.length < 2 && L[0]) L[0].where = '';
  const cutTo = L.length > rows ? L.slice(L.length - rows + 1) : L;
  return {over, next, bar: by.filter(b => b[1] > 0).map(b => [b[0], b[1] / full * 100]), overPc: over / full * 100, rows: cutTo, more: L.length - cutTo.length};
}
/* rows for the list and for the hold under it, [list, hold], in `room` px: the hold keeps its place, the list gives way, then the
   hold's own rows. The numbers are the heights of the parts in ROUTE_CSS. most: rows the list may have at all */
function routeFit(h, room, most) {
  for (let k = 3; ; k--) {
    const v = holdView(h, k), n = Math.floor((room - 50 - (v ? 80 + 27 * (v.rows.length + (v.more ? 1 : 0)) : 0)) / 29);
    if (n >= 2 || !v || k < 3) return [Math.max(2, Math.min(most, n)), k];
  }
}
if (typeof module !== 'undefined') Object.assign(module.exports, {routeRows, routeName, routeTasks, holdView, routeFit});
"""

ROUTE_JS = r"""
/* ---------- the Mission Plan's stops ---------- */
const routeOf=()=>{const r=MODEL.live&&MODEL.route;return r&&r.stops&&r.stops.length?r:null};
/* time and length of the way to a stop. x: {esc, mmss, gmT, kmT, spot(stop) -> [km, bearing, its name on the map] on this body} */
function routeWay(s,x){const p=x.spot(s);return[s.s?x.mmss(s.s):'',p?x.kmT(p[0]):s.gm!=null?x.gmT(s.gm):s.km!=null?x.kmT(s.km):'']}
/* the card. Where you stand already, without cargo to move, the contract's objective says more: no card */
function route3(ic,x){const r=routeOf();if(!r)return'';const s=r.stops[0],p=x.spot(s),L=routeTasks(s);if(!L.length&&(s.near||p&&p[0]<2))return'';const w=routeWay(s,x).filter(Boolean).join(', '),sun=x.sun?x.sun(L.length>1):'';
 return`<h3><em>${ic('x-pin')}NEXT STOP${r.stops.length>1?`<button class="pn rs" tabindex="-1">${r.stops.length} LEFT</button>`:''}</em>${w?`<span>${s.s?ic('x-clock'):''}${w}</span>`:''}</h3><div class="ti">${sun&&L.length>1?sun:''}${x.esc(routeName(s,r.stops))}</div>`+
  (L.length?L.map(([w,n,g])=>`<div class="ob rs"><i>${w}</i><b>${w?n==null?'—':n:''}</b><span>${w?'SCU ':''}${x.esc(g)}</span></div>`).join(''):`<div class="ob rs"><span>${x.esc(s.title||s.area||s.type||'')}</span></div>`)+(sun&&L.length<2?sun:'')}
/* the list beside the ship, for a plan with more than one stop */
function routeList(n,x){const r=routeOf();if(!r||!x.all&&(!r.plan||r.stops.length<2))return'';const sum=k=>r.stops.reduce((a,s)=>a+(s[k]||0),0),pc=v=>v==null?'—':v<1?'<1 %':Math.round(v)+' %',[most,held]=routeFit(r.stops[0].hold,x.room==null?9999:x.room,n-2);
 return`<p class="rr hd"><span></span><span>ROUTE</span><b>TIME</b><b>FUEL</b></p>`+routeRows(r.stops,most,x.fuel).map(q=>q.h?`<p class="rz"><span>${q.h}</span></p>`:q.more?`<p class="rr"><span></span><span>+${q.more} more</span></p>`:
  `<p class="t rr ${q.nx?'nx':''}" data-a="${(p=>p&&p[2]?'to:'+encodeURIComponent(p[2]):'jsel:'+encodeURIComponent(q.s.marker))(x.spot(q.s))}"><i>${q.k}</i><span>${x.esc(x.shortN(routeName(q.s,r.stops,1)).replace(/^([A-Z]{3}-L\d .+) Station$/,'$1'))}</span><b>${q.s.s==null?'—':x.mmss(q.s.s)}</b><b class="${q.no?'r':''}">${q.s.gm==null?'':q.no?'NO':pc(q.s.fuel)}</b></p>`).join('')+
  `<p class="rr end"><span></span><span>To the End</span><b>${x.mmss(sum('s'))}</b><b>${r.stops.some(s=>s.fuel!=null)?pc(sum('fuel')):''}</b></p>`+routeHold(r.stops[0],x,held)}
function routeHold(s,x,k){const h=s.hold,v=holdView(h,k);if(!v)return'';const f=n=>n.toLocaleString('en-US');
 return`<div class="rh"><div class="h"><span>HOLD AFTER ${x.esc(x.shortN(s.name).toUpperCase())}</span><span><b class="${v.over?'a':''}">${h.guess?'~':''}${f(h.scu)}</b> <em class="${h.sure||h.cap==null?'':'a'}">${h.cap==null?'SCU':`/ ${!h.sure&&h.caps.length>1?h.caps.map(f).join(' or '):f(h.cap)} SCU`}</em></span></div>`+
  `<div class="rhb">${v.bar.map(([k,w])=>`<u class="${k===v.next?'x':''}" style="width:calc(${w.toFixed(1)}% - 2px)">${w>5?k:''}</u>`).join('')}${v.over?`<u class="o" style="width:${v.overPc.toFixed(1)}%"></u>`:''}</div>`+
  (v.more?`<div class="o"><span></span><span class="d">+${v.more} more</span></div>`:'')+v.rows.map(r=>`<div class="o"><i class="${r.k===v.next?'x':''}">${r.k}</i><span>${x.esc(r.g)}<em>${[r.where,r.on?'On Board':''].filter(Boolean).join(', ')}</em></span><b>${f(r.q)}</b></div>`).join('')+`</div>`}
"""
