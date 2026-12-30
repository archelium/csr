"""Gear step by step: Armor, Undersuit, Weapons, Attachments, and the numbers of all of it.

Every step can be opened at any time, the slots around the figure open the step they belong to. Armor starts with whole sets: pieces
that carry the same name in the game's own text. Checked 2026-12-30 against the class names of 5.0: 219 of the 249 sets with a helmet,
core, arms and legs have the same number in all four classes, the other 30 are one name on one maker's pieces, counted differently
per piece (all Strata helmets have another class than the rest of the Strata).

LOADGEAR_MODEL_JS is plain and tested with node."""

LOADGEAR_CSS = r"""
.gs{display:flex;flex-direction:column;min-height:0;min-width:0}.gs>.s-sec{flex:none}.gs-t{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));flex:none;background:var(--card);box-shadow:inset 0 0 0 1px var(--l1)}
.gs-t button{all:unset;box-sizing:border-box;cursor:pointer;display:flex;gap:.65rem;align-items:center;min-width:0;height:2.5rem;padding:0 1rem;color:var(--lb)}.gs-t button:hover{color:var(--tx);background:var(--hover-tint)}.gs-t button.on{color:var(--tx);background:var(--selt);box-shadow:inset 0 -2px 0 var(--accent-hi)}.gs-t button:focus-visible{outline:1px solid var(--accent-hi);outline-offset:-1px}
.gs-t i{flex:none;font-style:normal;width:1.5rem;height:1.5rem;border-radius:50%;display:grid;place-items:center;font-size:.86rem;box-shadow:inset 0 0 0 1px var(--l3)}.gs-t .on i{background:var(--accent-hi);color:#0b0d10;box-shadow:none}.gs-t .ok i{color:var(--accent-text);box-shadow:inset 0 0 0 1px var(--accent-hi)}.gs-t .on.ok i{color:#0b0d10}
.gs-r{display:flex;flex-wrap:wrap;gap:.45rem;align-items:center;padding:.5rem var(--in,1rem);flex:none;background:var(--card);box-shadow:inset 1px 0 0 var(--l1),inset -1px 0 0 var(--l1)}.gs-r .sp{flex:1}.gs-r .lo-f{max-width:15rem}.gs-r .lo-f .s-find .s-inp{height:1.8rem}.gs-r .lo-f .s-clr{top:.08rem}.gs-r [aria-pressed=true]{border-color:var(--accent-hi);background:var(--selt);box-shadow:inset 0 0 0 1px var(--accent-hi)}.gs-r .has::before{content:"";width:.4rem;height:.4rem;border-radius:50%;background:var(--accent-hi);margin-right:.45rem}
.gs-b{flex:1;min-height:0;display:grid;background:var(--card);box-shadow:inset 0 0 0 1px var(--l1)}.gs-b>.hg-v{padding:.6rem}.gs-s{overflow:auto;scrollbar-width:thin;min-height:0;display:grid;grid-template-columns:repeat(auto-fill,minmax(11.5rem,1fr));gap:.6rem;align-content:start;grid-auto-rows:max-content;padding:.15rem .7rem .7rem}
.gs-s .s-ship{width:100%}.gs-s .im{height:5.6rem;display:grid;grid-template-columns:repeat(3,1fr);gap:.2rem;padding:.35rem .4rem 0;box-sizing:border-box}.gs-s .im>span{position:relative;min-width:0}.gs-s .im .s-pic,.gs-s .im .s-pic img{position:absolute;inset:0;width:100%;height:100%;object-fit:contain}
.hg-b.gst:not(.pk,.sz){grid-template-rows:minmax(0,1.7fr) var(--gp) minmax(0,1fr)}.hg-b.gst.sum:not(.sz){grid-template-rows:minmax(0,1fr) var(--gp) auto}.gs .hg-2{flex:1;margin-top:0}.gs .hg-2 .hg-c{padding-top:.3rem}
@media(max-height:820px){.gs-t button{height:2.1rem}.gs-r{padding-top:.35rem;padding-bottom:.35rem}.gs-s .im{height:4.4rem}}
@media(max-width:900px){.gs-t{display:flex;overflow-x:auto;scrollbar-width:none}.gs-t button{flex:none;padding:0 .8rem}.gs-s{max-height:26rem;grid-template-columns:repeat(2,minmax(0,1fr))}.gs-r .lo-f{max-width:none;flex:1 1 100%}}
@media(pointer:coarse){.gs-t button{height:2.8rem}.gs-r .s-btn{height:2.4rem}}
"""

LOADGEAR_MODEL_JS = r"""
const GS=[['armor','Armor',['helmet','core','arms','legs','backpack']],['suit','Undersuit',['undersuit']],['guns','Weapons',['p','s','a']],['att','Attachments',null],['sum','Numbers',[]]];
const gsOf=s=>s?s.kind==='attachment'?'att':(GS.find(g=>g[2]&&g[2].includes(s.id))||GS[0])[0]:'';
const gsIn=(S,k)=>{ const g=GS.find(g=>g[0]===k); return S.filter(s=>g[2]?g[2].includes(s.id):s.kind==='attachment'); };
// the slot a step starts with: the first one that is free, else the first. Armor starts with the sets, a slot that needs something else has no turn
const gsFirst=(S,k)=>{ if(k==='armor'||k==='sum') return null; const R=gsIn(S,k).filter(s=>s.cur||!s.shut), s=R.find(s=>!s.cur)||R[0]; return s?s.id:null; };
// what a slot that is still closed waits for
const GS_FIRST={backpack:'core',p:'core',s:'core',a:'legs'};
// the sets with all four pieces: [{n, w: weight, p: {slot: class}}], by name
function gsSets(D){ const S=itSets(D.list), R=[]; for(const n in S){ const p=S[n], x=p.core&&D.spec(p.core); if(n&&x&&['helmet','core','arms','legs'].every(k=>p[k])) R.push({n,w:x.w||'',p}); } return R.sort((a,b)=>a.n.localeCompare(b.n)); }
// a whole set put on. What doesn't fit stays as it was
function gsPut(D,L,set){ let N={...L,items:{...L.items}}; for(const k of ['undersuit','core','helmet','arms','legs','backpack']){ const c=set.p[k], x=c&&D.spec(c), s=c&&loSlots(D,N).find(q=>q.id===k); if(s&&!s.shut&&x&&loFits(s,x)) N=loPut(D,N,[s],c); } return N; }
// why a slot is closed. Not every core has a place for a second weapon
const gsNeed=(S,q)=>{ const on=k=>S.some(s=>s.id===k&&s.cur&&!s.bad); return q.id==='a'?on('legs')?'Not on These Legs':q.need:on('core')?'Not on This Core':q.need; };
const gsWorn=(L,set)=>['helmet','core','arms','legs'].every(k=>((L.items||{})[k]||{}).c===set.p[k]);
if(typeof module!=='undefined') Object.assign(module.exports,{GS,gsOf,gsIn,gsFirst,gsSets,gsPut,gsWorn});
"""

LOADGEAR_JS = r"""
// ==== gear step by step ====
const GSV={at:'',q:'',w:'',sets:null,of:null};
const gsAll=()=>{ if(GSV.of!==IT.d){ GSV.of=IT.d; GSV.sets=gsSets(IT.d); } return GSV.sets; };
const gsAt=(L,s)=>gsOf(s)||GSV.at||(Object.keys(L.items).length?'sum':'armor');
const gsGo=k=>{ const S=loSlots(IT.d,loKnown(LO.cur)); GSV.at=k; LO.slot=gsFirst(S,k); pkLoad(); loDraw(); };
// the steps, what the open one offers, and its body. panel: the list of the picked slot, cards: the numbers
function gsLow(L,S,s,panel,cards){ const at=GSV.at=gsAt(L,s), i=GS.findIndex(g=>g[0]===at), mine=gsIn(S,at), next=GS[i+1], full=k=>gsIn(S,k).some(q=>q.cur&&!q.bad);
  const tabs=`<div class="gs-t" role="group" aria-label="Steps">${GS.map(([k,t],j)=>`<button type="button" data-logs="${k}" class="${k===at?'on':''} ${full(k)?'ok':''}" ${k===at?'aria-current="step"':''}>${k==='sum'?'':`<i>${j+1}</i>`}<span class="s-cutoff">${t}</span></button>`).join('')}</div>`;
  const chip=q=>`<button type="button" class="s-btn s ${q.cur?'has':''}" data-los="${attrEsc(q.id)}" data-gsc aria-pressed="${q===s}" ${q.shut&&!q.cur?`disabled title="${attrEsc(gsNeed(S,q))}"`:''}>${esc(q.n)}</button>`;
  const row=at==='sum'?'':`<div class="gs-r">${at==='armor'?`<button type="button" class="s-btn s" data-logs="armor" aria-pressed="${!s}">Whole Set</button>`:''}${at==='suit'?'':mine.map(chip).join('')}<span class="sp"></span>${at==='armor'&&!s?`<div class="s-seg s" role="group" aria-label="Weight">${[['','All'],['L','Light'],['M','Medium'],['H','Heavy']].map(([w,t])=>`<button type="button" data-gsw="${w}" class="${GSV.w===w?'on':''}" aria-pressed="${GSV.w===w}">${t}</button>`).join('')}</div>${loSeek('gsQ','Find a Set',GSV.q)}`:''}<button type="button" class="s-btn s ${mine.some(q=>q.cur)?'p':''}" data-logs="${next[0]}">${mine.some(q=>q.cur)?'Next: ':'Skip to '}${next[1]}</button></div>`;
  const no={guns:gsNeed(S,S.find(q=>q.id==='p')),att:full('guns')?'These Weapons Take None':'No Weapon Yet'}[at];
  const body=s?panel:`<div class="gs-b">${at==='armor'?'<div class="gs-s" id="gsS" data-keep="gs"></div>':at==='sum'?`<div class="hg-v">${cards||'<div class="s-empty">No Gear Yet</div>'}</div>`:`<div class="s-empty">${no||''}</div>`}</div>`;
  return `<div class="gs">${tabs}${row}${body}</div>`; }
function gsDraw(){ const e=$('#gsS'); if(!e) return; const L=loKnown(LO.cur), w=GSV.q.trim().toLowerCase().split(/\s+/).filter(Boolean), R=gsAll().filter(s=>(!GSV.w||s.w===GSV.w)&&w.every(q=>s.n.toLowerCase().includes(q)));
  e.innerHTML=R.map(s=>{ const on=gsWorn(L,s), n=Object.keys(s.p).length; return `<button type="button" class="s-ship ${on?'s-sel':''}" data-gsset="${attrEsc(s.n)}" aria-pressed="${on}"><span class="im">${['helmet','core','legs'].map(k=>`<span>${itPic({...IT.d.by[s.p[k]],c:s.p[k]})}</span>`).join('')}</span><span class="cp"><span class="l1"><span class="s-cutoff" title="${attrEsc(s.n)}">${esc(s.n)}</span></span><small class="l2"><span>${LO_WORD[s.w]||''}</span><span>${plural(n,'Piece')}</span></small></span></button>`; }).join('')||'<div class="s-empty">Nothing Found</div>'; }
const gsWire=()=>{ const q=$('#gsQ'); if(q) q.oninput=e=>{ GSV.q=e.target.value; gsDraw(); }; gsDraw(); };
document.addEventListener('click',e=>{ const t=k=>e.target.closest(`[data-${k}]`); let b;
  if(b=t('logs')){ const k=b.dataset.logs; gsGo(k); const n=document.querySelector(`.gs-t [data-logs="${k}"]`); if(n) n.focus({preventScroll:true}); }
  else if(b=t('gsw')){ GSV.w=b.dataset.gsw; loDraw(); const n=document.querySelector(`[data-gsw="${GSV.w}"]`); if(n) n.focus({preventScroll:true}); }
  else if(b=t('gsset')){ const n=b.dataset.gsset, set=gsAll().find(s=>s.n===n), L=loKnown(LO.cur); if(!set||gsWorn(L,set)) return; const had=['helmet','core','arms','legs'].some(k=>(L.items[k]||{}).c); loStep(gsPut(IT.d,L,set),had?`${n} Put On`:''); const f=document.querySelector(`[data-gsset="${CSS.escape(n)}"]`); if(f) f.focus({preventScroll:true}); } });
"""
