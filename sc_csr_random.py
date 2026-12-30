"""Randomize for Loadouts: the choosing, without a page. RANDOM_MODEL_JS is plain and tested with node.

rnThree() gives up to three different loadouts out of one. A part is only taken when it fits the slot (loChoices) and a player can get it: a
shop, a blueprint, a contract or loot has it, or a ship in the Catalog comes with it. Everything else is left out, also what is only in the
files. A locked slot stays, and nothing is taken that a locked part doesn't fit with. The loadout that goes in is never changed."""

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
if(typeof module!=='undefined') Object.assign(module.exports,{rnDice,rnMix,rnKnown,rnMakers,rnThree,rnSame});
"""


def script():
    return RANDOM_MODEL_JS
