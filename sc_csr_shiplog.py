"""From Your Game Log: the loadout your ship really has, as far as the logs know it, and the names of your ships.

The server sends known {account key: [{n, of, at, slots: {slot: [part or "", day, source]}, open: [[part, day, source]], paint}]}
(sc_ship_parts.py) and ships [{id, acct, of, name, loaner, nums}] (sc_loadouts.py). SHIPLOG_MODEL_JS is plain and tested with node.

Nothing is filled in on its own. A filled in loadout keeps log {of, at, s: {slot: [part, day]}, u: [[part, count, day]]}: the page says
from it which slots are known, the others are stock and "Not Known". u: parts seen without a slot. With two ships of a class
or more the player says once for each number which ship it is."""

SHIPLOG_CSS = r"""
.sl-b{flex:none;display:flex;gap:1.2rem;align-items:center;min-height:1.9rem;padding:0 .7rem;margin-bottom:var(--gp,.6rem);background:var(--card);box-shadow:inset 0 0 0 1px var(--l1);border-radius:2px;color:var(--lb)}.sl-b b{color:var(--tx)}.sl-b .s-cutoff{flex:1;min-width:0}
.hx.sl-n .s-slot,.hx.sl-n .nm,.hx.sl-n .hg-p>span:last-child>.s-cutoff:first-child{opacity:.45}.sl-d{color:var(--lb);font-style:normal}.gl:has(>.sl-d){grid-template-columns:2.5rem 4.7rem minmax(0,1fr) auto}.one .gl:has(>.sl-d){grid-template-columns:2.5rem minmax(0,1fr) auto}.gl .sl-d{font-size:.8rem;white-space:nowrap}.sl-s [aria-pressed="true"]{box-shadow:inset 0 0 0 1px var(--accent-hi);color:var(--accent-text)}
/* the head of a loadout is one row: the name and what stands beside it give way, then the two long buttons their words */
@media(min-width:901px){.hg .it-head{flex-wrap:nowrap}.hg .it-head>div:first-child{flex:1 1 0}.hg .it-head .rt{flex:none;flex-wrap:nowrap}.hg-n .lo-name{flex:0 1 auto;min-width:5rem;text-overflow:ellipsis}.hg-n .hg-of{flex:0 9999 auto;min-width:0}}
@media(min-width:901px) and (max-width:1180px){.hg-n:has(.selwrap) .hg-of{display:none}.hg-n>.selwrap{flex:0 1 7rem;min-width:5rem;margin-left:.4rem}.hg-n>.selwrap select{width:100%}}
@media(min-width:901px) and (max-width:1700px){.hg .it-head .rt{gap:.6rem}.lo-gl{width:2.35rem;padding:0!important;justify-content:center}.lo-gl .csr-ic{margin:0}.lo-gl span{display:none}}
@media(max-width:1450px){.hg .it-head .rt{gap:.35rem}.hg .it-head .rt .s-btn{padding-left:.5rem;padding-right:.5rem;font-size:.86rem}}
.sl-m{display:grid;gap:.9rem}.sl-s{display:grid;grid-template-columns:minmax(0,1fr) auto auto auto;gap:.5rem .7rem;align-items:center;padding:.55rem 0;border-top:1px solid var(--l2)}.sl-s:first-child{border:0;padding-top:0}.sl-s small{grid-column:1/-1;color:var(--lb)}.sl-s .s-inp{width:100%;box-sizing:border-box}.sl-q{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:.2rem .8rem;align-items:center;padding:.45rem 0;border-top:1px solid var(--l2)}.sl-q small{display:block;color:var(--lb)}
"""

SHIPLOG_MODEL_JS = r"""
const SL_MON=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'], slDay=d=>{ const m=/^(\d{4})-(\d\d)-(\d\d)/.exec(d||''); return m?`${+m[3]} ${SL_MON[m[2]-1]} ${m[1]}`:''; };
// your ships of a class: [{ship: the named one or null, L: what the logs know of its numbers}], ask: numbers nobody has said the ship of.
// One ship of a class has all of them, named or not
function slShips(known,ships,of){ const K=(known||[]).filter(k=>k.of===of), S=(ships||[]).filter(s=>s.of===of).sort((a,b)=>a.name.localeCompare(b.name)); if(S.length<2) return {ships:[{ship:S[0]||null,L:K}],ask:[]};
  return {ships:S.map(ship=>({ship,L:K.filter(k=>ship.nums.includes(k.n))})),ask:K.filter(k=>!S.some(s=>s.nums.includes(k.n)))}; }
// everything known of one ship over all its numbers, the later one counts: {at, slots: {slot: [part, day]}, open: [[part, count, day]], paint: [class, day]}. null: nothing
function slKnown(L){ const slots={}, T=[...L].sort((a,b)=>a.at<b.at?-1:1); let paint=null, open=[]; for(const k of T){ for(const id in k.slots) slots[id]=k.slots[id].slice(0,2); if(k.paint) paint=k.paint; const M=new Map(); (k.open||[]).forEach(([c,d])=>{ const m=M.get(c)||[c,0,d]; m[1]++; if(d>m[2]) m[2]=d; M.set(c,m); }); if(M.size) open=[...M.values()]; }
  const have={}; for(const id in slots) have[slots[id][0]]=(have[slots[id][0]]||0)+1; open=open.map(([c,n,d])=>[c,n-(have[c]||0),d]).filter(o=>o[1]>0);
  return Object.keys(slots).length||open.length||paint?{at:T[T.length-1].at.slice(0,10),slots,open,paint}:null; }
// the loadout with what is known filled in, always a new one. A part that doesn't fit its slot counts as unclear. tags: the paints of the ship, null while unknown
function slFill(D,L,K,tags){ const items={}, s={}, u=K.open.map(o=>[...o]), N={...L,items}, deep=id=>id.split('/').length, ids=Object.keys(K.slots);
  for(const n of [...new Set(ids.map(deep))].sort((a,b)=>a-b)){ const S=new Map(loSlots(D,N).flatMap(q=>q.ids.map(id=>[id,q])));
    for(const id of ids.filter(i=>deep(i)===n)){ const [c,day]=K.slots[id], q=S.get(id); if(!q||q.kind==='missile') continue; const x=c&&D.spec(c);
      if(c===q.stock){ s[id]=[c,day]; continue; } if(!q.shut&&(c?q.opts?q.opts.includes(c):q.only?q.only.includes(c):!!x&&loFits(q,x):q.opts?q.empty:true)){ items[id]={c}; s[id]=[c,day]; } else if(c){ const o=u.find(v=>v[0]===c); if(o) o[1]++; else u.push([c,1,day]); } } }
  // seen without a slot, and the ship has just as many places that take it: then it is in those
  for(const o of [...u]){ const x=D.spec(o[0]), R=x?loSlots(D,N).filter(q=>q.kind!=='missile'&&!q.shut&&!q.opts&&loFits(q,x)).flatMap(q=>q.ids.map(id=>[id,q])):[]; if(R.length&&R.length===o[1]&&!R.some(([id])=>s[id])){ R.forEach(([id,q])=>{ s[id]=[o[0],o[2]]; if(o[0]!==q.stock) items[id]={c:o[0]}; }); u.splice(u.indexOf(o),1); } }
  const look={...(L.look||{})}; delete look.paint; const p=K.paint&&K.paint[0]; if(p){ const t=tags?tags.find(t=>t.toLowerCase()===p.toLowerCase()):p; if(t) look.paint=t; }
  return {...N,look,log:{of:L.of,at:K.at,s,u,...(p?{p:[p,K.paint[1]]}:{})}}; }
// what the log says about a slot of a filled in loadout: a day, "" when it isn't known, null when there is nothing to say (you changed it, no log)
function slMark(L,s){ const g=L.log; if(!g||g.of!==L.of||s.kind==='missile') return null; const k=s.ids.map(id=>g.s[id]).find(Boolean); return k?k[0]===s.cur?k[1]:null:s.cur===s.stock?'':null; }
// and about several slots together: {day: the oldest, none: how many aren't known, n}
function slMarks(L,S){ const M=S.map(s=>slMark(L,s)).filter(m=>m!=null); return M.length?{day:M.filter(Boolean).sort()[0]||'',none:M.filter(m=>!m).length,n:M.length}:null; }
if(typeof module!=='undefined') Object.assign(module.exports,{slDay,slShips,slKnown,slFill,slMark,slMarks});
"""

SHIPLOG_JS = r"""
// ==== from your game log ====
const slOf=c=>slShips((LO.known||{})[ownKey()],(LO.ships||[]).filter(s=>s.acct===ownKey()),c), slAny=c=>{ const g=slOf(c); return g.ask.length>0||g.ships.some(x=>slKnown(x.L)); };
const slBtn=L=>L.kind==='ship'&&!HG.v&&(slAny(L.of)||slOf(L.of).ships.some(x=>x.ship))?loBtn('import','<span>From Your Game Log</span>','data-sl="open" title="From Your Game Log" aria-label="From Your Game Log"','lo-gl'):'';
const slSay=m=>!m?'':m.none===m.n?'Not Known':m.none?`${m.n-m.none} of ${m.n} Known`:slDay(m.day);
const slShort=m=>slSay(m).replace(/ \d{4}$/,'');
const slParts=P=>P.map(([c,n])=>(n>1?n+'x ':'')+loTitle(c)).join(', ');
// the line below the head of a filled in loadout
function slBar(L){ const g=L.log; if(!g||g.of!==L.of||HG.v) return ''; const S=loSlots(loD(),L), m=slMarks(L,S), racks=S.some(s=>s.kind==='missile'); if(!m) return '';
  return `<div class="sl-b"><span><b>${m.n-m.none}</b> Known</span>${m.none?`<span><b>${m.none}</b> Not Known, Shown as Stock</span>`:''}<span class="s-cutoff" title="${attrEsc(slParts(g.u))}">${g.u.length?`Slot Unclear: ${esc(slParts(g.u))}`:''}</span>${racks?'<span>Missiles as Stock</span>':''}<span>Last Seen ${slDay(g.at)}</span><button type="button" class="s-btn s" data-sl="hide">Hide</button></div>`; }
function slShow(){
  const L=loKnown(LO.cur); if(!L) return; const g=slOf(L.of), name=IT.d.by[L.of].n, many=g.ships.length>1;
  const row=({ship,L:N},i)=>{ const k=slKnown(N), n=k?Object.keys(k.slots).length:0; return `<div class="sl-s" data-slid="${attrEsc(ship?ship.id:'')}"><input class="s-inp" data-slname maxlength="60" aria-label="Ship Name" placeholder="${attrEsc(name)}" value="${attrEsc(ship?ship.name:'')}" autocomplete="off" spellcheck="false"><button type="button" class="s-btn s" data-sl="loan" aria-pressed="${!!(ship&&ship.loaner)}">Loaner</button>${many?'<button type="button" class="s-btn s" data-sl="less">Remove</button>':'<span></span>'}<button type="button" class="s-btn p" data-sl="fill" data-sli="${i}" ${k?'':'disabled'}>Fill In</button><small>${k?[n?plural(n,'Part')+' Known':'',k.open.length?plural(k.open.reduce((a,o)=>a+o[1],0),'Part')+' Without a Slot':'','Last Seen '+slDay(k.at)].filter(Boolean).join(', '):'Nothing in the Log Yet'}</small></div>`; };
  const ask=k=>{ const q=slKnown([k]), P=new Map(); if(q){ Object.values(q.slots).forEach(([c])=>c&&P.set(c,(P.get(c)||0)+1)); q.open.forEach(([c,n])=>P.set(c,(P.get(c)||0)+n)); } return `<div class="sl-q"><span style="min-width:0"><span class="s-cutoff" style="display:block">Seen ${slDay(k.at)}, ${esc(k.at.slice(11,16))}</span><small class="s-cutoff" title="${attrEsc(slParts([...P]))}">${esc(slParts([...P]))}</small></span><span class="selwrap"><select data-slnum="${k.n}" aria-label="Which Ship"><option value="">Which One?</option>${g.ships.map(x=>`<option value="${attrEsc(x.ship.id)}">${esc(x.ship.name)}</option>`).join('')}</select></span></div>`; };
  const o=hgBox('From Your Game Log',`<div class="sl-m"><div>${g.ships.map(row).join('')}</div>${g.ask.length?`<div>${[...g.ask].reverse().map(ask).join('')}</div>`:''}<div class="rt"><button type="button" class="s-btn" data-sl="more">Add Another ${esc(name)}</button><button type="button" class="s-btn" data-lo="shut">Close</button></div></div>`);
  o.querySelectorAll('[data-slname]').forEach(e=>{ e.onchange=()=>{ const id=e.closest('.sl-s').dataset.slid, s=slOne(id); if(!s&&!e.value.trim()) return; slSave({...(s||slNew()),name:e.value.trim()||name}); }; });
  o.querySelectorAll('[data-slnum]').forEach(e=>{ e.onchange=()=>{ const s=slOne(e.value); if(s) slSave({...s,nums:[...s.nums,+e.dataset.slnum]}); }; });
  const f=o.querySelector('[data-sl="fill"]:not(:disabled)')||o.querySelector('input'); if(f) f.focus({preventScroll:true});
}
const slOne=id=>(LO.ships||[]).find(s=>s.id===id)||null, slNew=()=>({id:hgId(),acct:ownKey(),of:loKnown(LO.cur).of,name:IT.d.by[loKnown(LO.cur).of].n,loaner:false,nums:[]});
// every change is kept at once. The first ship gets its name with the second one, before that there is nothing to tell apart
async function slSave(...S){ for(const s of S){ const r=await loPost({do:'ship',ship:s}); if(!r.ok){ LO.err=r.error||'Not saved.'; break; } LO.ships=r.ships; } if(HG.box) slShow(); else loDraw(); }
async function slFillIn(i){ const L=loKnown(LO.cur), g=slOf(L.of).ships[i], k=g&&slKnown(g.L); if(!k) return; const p=await loPaintOf(L.of), N=slFill(loD(),L,k,p&&p.paints?p.paints.map(q=>q[0]):null); hgShut(); HG.pick='';
  const own=g.ship&&g.ship.name!==IT.d.by[L.of].n&&LO.cur.name.replace(/ \d+$/,'')===IT.d.by[L.of].n?loName(g.ship.name):LO.cur.name; if(g.ship) N.ship=g.ship.id; loStep({...N,name:own},'Filled In From Your Game Log'); }
const slTag=L=>{ const s=L.ship&&slOne(L.ship); return s&&s.loaner?'Loaner':''; };
document.addEventListener('click',e=>{ const b=e.target.closest('[data-sl]'); if(!b) return; const a=b.dataset.sl, row=b.closest('.sl-s'), s=row&&slOne(row.dataset.slid);
  if(a==='open') slShow(); else if(a==='fill'){ const i=+b.dataset.sli, go=()=>slFillIn(i); if(Object.keys(LO.cur.items).length||loPainted(loKnown(LO.cur))) sureAsk({t:'Replace Parts?',n:LO.cur.name,go:'Fill In'},go); else go(); } else if(a==='hide'){ const L={...LO.cur}; delete L.log; loStep(L); }
  else if(a==='loan') slSave({...(s||slNew()),loaner:!(s&&s.loaner)});
  else if(a==='less'&&s) sureAsk({t:'Remove Ship?',n:s.name,lost:1,go:'Remove'},()=>loPost({do:'unship',id:s.id}).then(r=>{ if(r.ok) LO.ships=r.ships; else LO.err=r.error||'Not saved.'; slShow(); }));
  else if(a==='more'){ const g=slOf(loKnown(LO.cur).of), n=slNew(), first=g.ships.length===1&&!g.ships[0].ship?slNew():null; if(first) n.id=hgId()+'b'; n.name=`${n.name} ${g.ships.length+1}`; slSave(...(first?[first,n]:[n])); }
});
"""


def script():
    return SHIPLOG_MODEL_JS + SHIPLOG_JS
