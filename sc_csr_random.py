"""Randomize for Loadouts: the choosing (RANDOM_MODEL_JS, plain and tested with node) and its panel below the ship or the figure.

What is shown goes through loStep(), so Undo, Save and Discard work as for every other change and a saved loadout stays as it is.

rnThree() gives up to three different loadouts out of one. A part is only taken when it fits the slot (loChoices) and a player can get it: a
shop, a blueprint, a contract or loot has it, or a ship in the Catalog comes with it. Everything else is left out, also what is only in the
files. A locked slot stays, and nothing is taken that a locked part doesn't fit with. The loadout that goes in is never changed."""

RANDOM_CSS = r"""
.rn{display:grid;gap:var(--gp);min-width:0}.rn-b{display:flex;flex-wrap:wrap;gap:.5rem 1.4rem;align-items:center;padding:.6rem var(--in,1rem);background:var(--card);box-shadow:inset 0 0 0 1px var(--accent-hi)}.rn-b>span{display:flex;gap:.4rem;align-items:center}.rn-b>span>small{color:var(--lb);font-size:.94rem;margin-right:.2rem}.rn-b .e{margin-left:auto}.rn-b [aria-pressed=true]{background:var(--selt);box-shadow:inset 0 0 0 1px var(--accent-hi)}
.rn-3{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:var(--gp)}.rn-c.on{box-shadow:inset 0 0 0 1px var(--accent-hi),0 0 1.1rem var(--accent-dim)}.rn-c .im{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:.3rem;height:clamp(4.5rem,14vh,9rem)}.rn-c .im>.s-slot{width:auto;height:auto;background:none;border:0;box-shadow:none}.rn-c .im>.w{grid-column:span 2}.rn-c .im .s-pic,.rn-c .im .s-pic>img{width:100%;height:100%;max-width:100%;max-height:100%;object-fit:contain}
.rn-f{display:flex;gap:.8rem;align-items:center;justify-content:space-between;padding-top:.45rem}.rn-f small{color:var(--lb)}.rn-f .s-btn{flex:none;min-width:5rem;justify-content:center}.rn .s-empty{min-height:6rem}
.hg-b.rn-on:not(.sz,.pk){grid-template-rows:minmax(0,1fr) var(--gp) auto}.hg-b.rn-on:not(.pk)>#hgLow{overflow:auto;scrollbar-width:thin;align-content:start}.hx-a button.rn-l.on{color:var(--accent-hi)}.lo-rn .csr-ic{margin-right:.4rem}.lo-rn[aria-pressed=true]{background:var(--selt);box-shadow:inset 0 0 0 1px var(--accent-hi)}
@media(max-width:1500px){.lo-rn{width:2.35rem;padding:0;justify-content:center}.lo-rn .csr-ic{margin:0}.lo-rn span{display:none}}@media(max-width:900px){.rn-3{grid-template-columns:minmax(0,1fr)}.rn-b .e{margin-left:0;flex-wrap:wrap}}
"""

RANDOM_MODEL_JS = r"""
// numbers out of a seed, the same ones every time: (n) => 0 to n-1
const rnDice=seed=>{ let a=seed>>>0; return n=>{ a=a+0x6D2B79F5|0; let t=Math.imul(a^a>>>15,1|a); t=t+Math.imul(t^t>>>7,61|t)^t; return Math.floor(((t^t>>>14)>>>0)/4294967296*n); }; };
const rnMix=(L,dice)=>{ const M=[...L]; for(let i=M.length-1;i>0;i--){ const j=dice(i+1); [M[i],M[j]]=[M[j],M[i]]; } return M; };
// what a player can get. W: /api/shops, prints: the classes of the blueprints
function rnKnown(D,W,prints){ const K=new Set([...((W||{}).loot||[]),...Object.keys((W||{}).gives||{}),...Object.keys((W||{}).items||{})]); for(const c of prints||[]) if(c) K.add(String(c).toLowerCase()); for(const c in D.ships) for(const p of D.ships[c][2].load) if(p[1]) K.add(p[1]); return K; }
const RN_PARTS=['shield','power','cooler','quantum','radar'], RN_BODY=['undersuit','core','legs','arms','helmet','backpack'], RN_ARMS=['p','s','a'], RN_SUIT=['core','legs','arms','helmet'];
// a slot and what hangs on it. A lock on a weapon keeps its attachments
const rnHeld=(o,id)=>(o.lock||[]).some(k=>k===id||id.startsWith(k+'/'));
// the looks of a row a player can get
const rnLooks=(r,known)=>[[r.c,r.n],...(r.sk||[])].map(q=>q[0]).filter(c=>known.has(c));
// the rows for a slot, each with its looks: [[row, [class]]]. The part that is in comes back only when there is nothing else
function rnRows(D,s,o,test){ const L=loChoices(D,s).filter(r=>(!test||test(r))).map(r=>[r,rnLooks(r,o.known)]).filter(q=>q[1].length), M=L.map(([r,c])=>[r,c.filter(x=>x!==s.cur)]).filter(q=>q[1].length); return M.length?M:L; }
// is every locked part still where it was, and does it fit?
const rnFine=(D,L,o)=>!(o.lock||[]).length||loSlots(D,L).every(s=>!s.cur||!s.ids.some(id=>rnHeld(o,id))||!s.bad&&!(s.group!=='module'&&L.kind==='person'&&s.shut));
// puts one of the rows into the slots, the first one that leaves the locked parts alone
function rnPut(D,L,S,rows,o,dice){ for(const [r,looks] of rnMix(rows,dice)){ const c=looks[dice(looks.length)], N=loPut(D,L,S,c); if(loSlots(D,N).some(s=>S.some(q=>q.id===s.id)&&s.bad)||!rnFine(D,N,o)) continue; return [N,r]; } return null; }
const rnSlot=(D,L,id)=>loSlots(D,L).find(s=>s.id===id);
// makers with a core, legs, arms and a helmet to get, a locked piece can be from anyone
function rnMakers(D,L,o){ const N={...L,items:{}}, n={}, T=RN_SUIT.filter(id=>!rnHeld(o,id)); for(const id of T){ const M=new Set(rnRows(D,{...rnSlot(D,N,id),cur:''},o).flatMap(([r])=>flMaker(r.m))); for(const m of M) n[m]=(n[m]||0)+1; } return Object.keys(n).filter(m=>n[m]===T.length).sort(); }
// one outfit: {L, maker}
function rnGear(D,L,o,dice,maker){
  if(o.change.includes('armor')) for(const id of RN_BODY){ const s=rnSlot(D,L,id); if(!s||s.shut||rnHeld(o,id)) continue;
    const own=maker?rnRows(D,s,o,r=>flMaker(r.m).includes(maker)):[], got=own.length&&rnPut(D,L,[s],own,o,dice)||(!maker||!RN_SUIT.includes(id))&&rnPut(D,L,[s],rnRows(D,s,o),o,dice); if(got) L=got[0]; else if(maker&&RN_SUIT.includes(id)) return null; }
  if(o.change.includes('weapons')){ const had=new Set(); for(const id of RN_ARMS){ const s=rnSlot(D,L,id); if(!s||s.shut) continue; if(rnHeld(o,id)){ had.add(s.cur); continue; } const R=rnRows(D,s,o,r=>r.k==='weapon'), M=R.filter(([r])=>![r.c,...r.sk.map(q=>q[0])].some(c=>had.has(c))), got=rnPut(D,L,[s],M.length?M:R,o,dice); if(got){ L=got[0]; had.add(rnSlot(D,L,id).cur); } } }
  return {L,maker:maker||''}; }
// one ship: the same gun in slots that are alike, so are components. Racks, missiles, tools and modules stay
function rnShip(D,L,o,dice){
  const kinds=[...(o.change.includes('guns')?['gun']:[]),...(o.change.includes('components')?RN_PARTS:[])], done=new Set();
  for(;;){ const S=loSlots(D,L), s=S.find(q=>kinds.includes(q.kind)&&!q.shut&&!q.only&&!q.opts&&!done.has(q.id)&&!rnHeld(o,q.id)); if(!s) break;
    const A=loAlike(S,s).filter(q=>!q.only&&!rnHeld(o,q.id)); A.forEach(q=>done.add(q.id)); done.add(s.id); const got=rnPut(D,L,A.length?A:[s],rnRows(D,s,o),o,dice); if(got) L=got[0]; }
  if(o.change.includes('paint')&&!rnHeld(o,'paint')){ const now=(L.look||{}).paint||o.base||'', P=(o.paints||[]).map(p=>p[0]).filter(k=>k!==now); if(P.length){ const k=P[dice(P.length)], look={...(L.look||{})}; if(k===(o.base||'')) delete look.paint; else look.paint=k; L={...L,look}; } }
  return {L,maker:''}; }
const rnSame=(a,b)=>JSON.stringify([Object.entries(a.items||{}).map(([k,v])=>[k,v.c]).sort(),(a.look||{}).paint||''])===JSON.stringify([Object.entries(b.items||{}).map(([k,v])=>[k,v.c]).sort(),(b.look||{}).paint||'']);
// up to three suggestions, none like another or like the loadout itself. o: {style 'maker' or 'any', change ['armor','weapons'] or ['guns','components','paint'],
// lock [slot, 'paint'], known: rnKnown(), paints [[key, name]], base: the factory paint}. Three makers where there are three
function rnThree(D,L,o,dice){
  const out=[], one=L.kind==='person'&&o.style==='maker'&&o.change.includes('armor'); let M=one?rnMix(rnMakers(D,L,o),dice):[], i=0; if(one&&!M.length) return out;
  for(let t=0;t<30&&out.length<3;t++){ const g=L.kind==='person'?rnGear(D,L,o,dice,one?M[i++%M.length]:''):rnShip(D,L,o,dice); if(g&&!rnSame(g.L,L)&&!out.some(q=>rnSame(q.L,g.L))) out.push(g); }
  return out; }
// a suggestion with what is locked by now out of the loadout. null when the two don't go together
function rnWith(D,L,g,o){ if(!(o.lock||[]).length) return g; const I={}; for(const k in g.items||{}) if(!rnHeld(o,k)) I[k]=g.items[k]; for(const k in L.items||{}) if(rnHeld(o,k)) I[k]=L.items[k]; const N={...g,items:I};
  if(rnHeld(o,'paint')){ const look={...(g.look||{})}; if((L.look||{}).paint) look.paint=L.look.paint; else delete look.paint; N.look=look; } return loSlots(D,N).some(s=>s.cur&&(s.bad||L.kind==='person'&&s.shut))?null:N; }
// what there is to change on this ship: [[key, name]]
const rnParts=(D,L,paints)=>{ if(L.kind==='person') return [['armor','Armor'],['weapons','Weapons']]; const S=loSlots(D,L).filter(s=>!s.shut&&!s.only&&!s.opts); return [S.some(s=>s.kind==='gun')&&['guns','Guns'],S.some(s=>RN_PARTS.includes(s.kind))&&['components','Components'],paints>1&&['paint','Paint']].filter(Boolean); };
// can Randomize change this slot?
const rnTurns=(s,change)=>!s.shut&&!s.only&&!s.opts&&(s.kind==='armor'?change.includes('armor'):s.kind==='weapon'?change.includes('weapons'):s.kind==='gun'?change.includes('guns'):RN_PARTS.includes(s.kind)&&change.includes('components'));
if(typeof module!=='undefined') Object.assign(module.exports,{rnDice,rnMix,rnKnown,rnMakers,rnThree,rnSame,rnWith,rnParts,rnTurns});
"""

RANDOM_JS = r"""
// ==== randomize ====
// rolls: [{three, before: the loadout it was rolled from}], the last one is on show
const RN={id:null,style:'maker',off:new Set(),lock:new Set(),rolls:[],known:null,of:null,wait:false};
const rnOn=()=>!!RN.id&&!!LO.cur&&RN.id===LO.cur.id&&!HG.v;
const rnChange=(D,L)=>{ const P=rnParts(D,L,loPaints(L).length).map(p=>p[0]), C=P.filter(p=>!RN.off.has(p)); return C.length?C:P.slice(0,1); };
const rnO=(D,L)=>({style:RN.style,change:rnChange(D,L),lock:[...RN.lock],known:RN.known,paints:L.kind==='ship'?loPaints(L):[],base:(HG.paints[L.of]||{}).look||'Default'});
const rnD=()=>LO.cur.kind==='ship'?loD():IT.d;
// what a player can get: shops, loot and contracts, blueprints, and what ships come with
async function rnLoad(L){ await Promise.all([wgLoad(),L.kind==='ship'?loPaintOf(L.of):0]); if(!RN.known||RN.of!==WG.d){ RN.of=WG.d; RN.known=rnKnown(IT.d,WG.d,bpAll().map(b=>b[2])); } }
const rnPutOn=N=>{ const {log,...bare}=LO.cur; HG.pick=''; LO.slot=null; loStep({...bare,items:N.items,look:N.look||{}},''); };
const rnFocus=q=>{ const b=document.querySelector(q); if(b) b.focus({preventScroll:true}); };
async function rnOpen(){ if(rnOn()){ RN.id=null; loDraw(); rnFocus('[data-rn="open"]'); return; } const id=LO.cur.id, L=loKnown(LO.cur); if(!L||RN.wait) return; RN.wait=true; await rnLoad(L); RN.wait=false; if(section!=='loadouts'||LO.view!=='one'||!LO.cur||LO.cur.id!==id) return;
  Object.assign(RN,{id,lock:new Set(),rolls:[]}); rnRoll(); }
// three new ones. The first is put on right away
function rnRoll(){ const D=rnD(), L=loKnown(LO.cur), three=rnThree(D,L,rnO(D,L),rnDice(Math.random()*4294967296)); RN.rolls.push({three,before:LO.cur}); if(RN.rolls.length>30) RN.rolls.shift(); HG.pick=''; LO.slot=null; if(three.length) rnPutOn(three[0].L); else loDraw(); rnFocus('[data-rn="roll"]'); }
// the roll before, with the loadout as it was then
function rnBack(){ const r=RN.rolls.pop(); if(!r) return; rnPutOn(r.before); rnFocus(RN.rolls.length?'[data-rn="back"]':'[data-rn="roll"]'); }
// one suggestion in words and pictures: {t title, r right of it, pics, sub}. The title is something that is not the same on all three
function rnSay(D,N,maker,o){ const S=loSlots(D,N), at=id=>(S.find(s=>s.id===id)||{}).cur||'', of=k=>(S.find(s=>s.kind===k&&s.cur)||{}).cur||'', free=id=>!!id&&!rnHeld(o,id), names=(L,t)=>[...new Set(L.filter(Boolean).map(loTitle))].filter(n=>n!==t).join(', ');
  if(N.kind==='person'){ const n=S.filter(s=>s.cur&&s.kind!=='attachment').length; const t=maker||loTitle(at((o.change.includes('armor')?['core','helmet','legs','arms']:['p','s','a']).find(k=>at(k)&&free(k))||'core')||at('p')); return {t,r:plural(n,'Part'),pics:['helmet','core','legs','p'].map(at),sub:names([at('core'),at('p')],t)}; }
  const v=(loStats(D,N).find(r=>r.k==='burst')||{}).v, G=S.filter(s=>s.kind==='gun'&&s.cur), g=(G.find(s=>free(s.id))||G[0]||{}).cur||'', known=G.every(s=>{ const x=D.spec(s.cur); return x&&itDps(x)!=null; }), part=[o.change.includes('guns')&&G.some(s=>free(s.id))&&g,of('shield'),of('power')].find(Boolean), t=o.change.includes('paint')&&free('paint')||!part?loPaintName(N):loTitle(part); return {t,r:!G.length?'':v&&known?`${itNum(v)} /s`:'Damage Not Known',ship:1,pics:[g,of('shield')||of('power')],sub:names([g,of('shield'),of('power')],t)}; }
function rnLow(D,L){ const o=rnO(D,L), P=rnParts(D,L,loPaints(L).length), R=RN.rolls[RN.rolls.length-1], pick=(k,t,on,attr,off)=>`<button type="button" class="s-btn s" ${attr}="${k}" aria-pressed="${on}" ${off?'disabled':''}>${t}</button>`;
  const bar=`<div class="rn-b">${L.kind==='person'&&o.change.includes('armor')?`<span role="group" aria-label="Style"><small>Style</small>${[['maker','One Maker'],['any','Any']].map(([k,t])=>pick(k,t,RN.style===k,'data-rns')).join('')}</span>`:''}${P.length>1?`<span role="group" aria-label="Change"><small>Change</small>${P.map(([k,t])=>pick(k,t,o.change.includes(k),'data-rnc',o.change.length===1&&o.change[0]===k)).join('')}</span>`:''}<span class="e"><small role="status">${RN.lock.size?`${fmt(RN.lock.size)} Locked`:''}</small>${loBtn('undo','Back One',`data-rn="back" ${RN.rolls.length?'':'disabled'}`,'s')}${loBtn('dice','Roll Again','data-rn="roll"','s p')}<button type="button" class="s-btn s" data-rn="close">Close</button></span></div>`;
  const card=(g,i)=>{ const N=rnWith(D,L,g.L,o), on=!!N&&rnSame(N,L), q=rnSay(D,N||g.L,g.maker,o); return `<section class="s-sec rn-c ${on?'on':''}"><div class="s-hd"><h2 class="s-cutoff" title="${attrEsc(q.t)}">${esc(q.t)}</h2><span>${q.r}</span></div><div class="s-bd"><div class="im">${q.ship?`<span class="s-slot w">${loPaintPic(N||g.L)}</span>`:''}${q.pics.map(c=>c?loPicOf(c):'<span></span>').join('')}</div><div class="rn-f"><small class="s-cutoff" title="${attrEsc(q.sub)}">${esc(q.sub)}</small><button type="button" class="s-btn s ${on?'p':''}" data-rnw="${i}" aria-pressed="${on}" ${N?'':'disabled'}>${on?'Shown':N?'Show':'Locked'}</button></div></div></section>`; };
  const none=RN.lock.size?'Nothing Fits With These Locks':L.kind==='person'&&!o.change.includes('armor')?'Weapons Need Armor First':'Nothing Fits';
  return `<div class="rn">${bar}${R?R.three.length?`<div class="rn-3">${R.three.map(card).join('')}</div>`:`<div class="s-empty">${none}</div>`:''}</div>`; }
const RN_OPEN='<svg class="csr-ic" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><rect x="5.500" y="10.500" width="13" height="9.500" rx="1.800"/><path d="M8.500 10.500V8a3.500 3.500 0 016.800-1.200"/></svg>';
// while it is open the boxes of the parts it can change have a lock in place of remove and back to stock
function rnLocks(D,L){ if(!rnOn()) return; const C=rnChange(D,L), S=loSlots(D,L), put=(box,ids,name)=>{ let a=box.querySelector('.hx-a'); if(!a){ a=document.createElement('span'); a.className='hx-a'; box.append(a); } box.classList.remove('a0','a2'); box.classList.add('a1'); const on=ids.every(i=>RN.lock.has(i)), t=`${on?'Unlock':'Lock'} ${name}`; a.innerHTML=`<button type="button" class="rn-l ${on?'on':''}" data-rnl="${attrEsc(ids.join('|'))}" aria-pressed="${on}" title="${on?'Unlock':'Lock'}" aria-label="${attrEsc(t)}">${on?icon('lock'):RN_OPEN}</button>`; };
  document.querySelectorAll('.hx[data-ids]').forEach(box=>{ const ids=box.dataset.ids.split('|'), T=S.filter(s=>s.ids.some(i=>ids.includes(i))&&rnTurns(s,C)); const a=box.querySelector('.hx-a'); if(T.length) put(box,T.flatMap(s=>s.ids),T[0].cur?loTitle(T[0].cur):T[0].n); else if(a&&!box.classList.contains('fx')) a.remove(); });
  const p=document.querySelector('.hx>[data-hg="paint"]'), box=p&&p.closest('.hx'); if(box&&C.includes('paint')) put(box,['paint'],'Paint'); }
document.addEventListener('click',e=>{ const t=k=>e.target.closest(`[data-${k}]`); let b;
  if(b=t('rn')){ const a=b.dataset.rn; if(a==='open'||a==='close') rnOpen(); else if(a==='roll') rnRoll(); else if(a==='back') rnBack(); }
  else if(b=t('rns')){ RN.style=b.dataset.rns; loDraw(); rnFocus(`[data-rns="${RN.style}"]`); }
  else if(b=t('rnc')){ const k=b.dataset.rnc; RN.off.has(k)?RN.off.delete(k):RN.off.add(k); loDraw(); rnFocus(`[data-rnc="${k}"]`); }
  else if(b=t('rnl')){ const ids=b.dataset.rnl.split('|'), on=ids.every(i=>RN.lock.has(i)); ids.forEach(i=>on?RN.lock.delete(i):RN.lock.add(i)); loDraw(); rnFocus(`[data-rnl="${CSS.escape(b.dataset.rnl)}"]`); }
  else if(b=t('rnw')){ const i=+b.dataset.rnw, R=RN.rolls[RN.rolls.length-1], D=rnD(), L=loKnown(LO.cur), N=R&&R.three[i]&&rnWith(D,L,R.three[i].L,rnO(D,L)); if(N&&!rnSame(N,L)) rnPutOn(N); rnFocus(`[data-rnw="${i}"]`); } });
"""


def script():
    return RANDOM_MODEL_JS + RANDOM_JS
