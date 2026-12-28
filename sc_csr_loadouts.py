"""The Loadouts page: put parts on a ship or gear on yourself, see what it adds up to, save it, compare two.
Desktop only. Uses the Catalog's specs, tables and rows (sc_csr_items.py), saved by sc_loadouts.py.

LOADOUTS_MODEL_JS is plain and tested with node together with ITEMS_MODEL_JS. A slot takes what its size and type allow, closed
slots and slots of unknown size keep their stock part. The sums are the ones a ship's page in the Catalog shows. What only the
game can answer has no number: damage over time with heat and ammo, the signature in flight, how several pieces of armor add up."""

LOADOUTS_CSS = r"""
.s-page.lo-one,.s-page.lo-pick{height:100vh;min-height:44rem;box-sizing:border-box}.lo-name{font-size:1.55rem!important;height:2.2rem!important;width:26rem;max-width:40vw}
.lo-m{gap:var(--gp,.9rem)!important}.lo-m .it-pic{flex:0 0 clamp(9rem,26vh,20rem);min-height:0}.lo-s{columns:2;column-gap:var(--gp,1.1rem)}.lo-s .s-sec{break-inside:avoid;margin-bottom:var(--gp,1.1rem)}.lo-t .s-m{margin-left:.4rem}
.it-3 .s-bd:has(>.lo-q){display:flex;flex-direction:column;overflow:hidden}.lo-q{flex:none;display:grid;grid-template-columns:minmax(0,1fr) auto;gap:1rem;align-items:center;padding-bottom:.2rem}.it-3 .s-sec.lo-l{flex:0 1 auto;min-height:7rem;max-height:32%}.lo-k{flex:1;overflow:auto;min-height:0;scrollbar-width:thin}.it-r .v.s-bad,.it-r small.s-bad{color:var(--bad)}.it-f .s-ok{color:var(--ok)}.it-f .s-bad{color:var(--bad)}
.lo-p{overflow:auto;min-height:0;flex:1;scrollbar-width:thin}.lo-p .s-sec{margin-bottom:1.1rem}.lo-p .s-bd{display:grid;grid-template-columns:repeat(auto-fill,minmax(17rem,1fr));gap:0 2.2rem}.lo-p .it-r:first-child{border-top:1px solid var(--l2)}
.lo-g{margin-bottom:1.4rem}.lo-x{table-layout:fixed}.lo-x th:first-child{width:36%}.lo-x td{overflow:hidden;text-overflow:ellipsis}.lo-w{display:grid;grid-template-columns:repeat(3,1fr);gap:.3rem;height:100%;align-content:center}.lo-w .s-slot{height:2.9rem}.s-ship.s-sel{outline:1px solid var(--accent-hi)}
@media(max-width:1150px){.s-page.lo-one,.s-page.lo-pick{height:auto}.lo-s{columns:1}}
"""

LOADOUTS_MODEL_JS = r"""
const LO_SHIP=[['gun','Guns'],['utility','Utility'],['rack','Missile Racks'],['missile','Missiles & Bombs'],['shield','Shields'],['power','Power Plants'],['cooler','Coolers'],['quantum','Quantum Drives'],['radar','Radars'],['life','Life Support']];
// what the number at the right of a row is
const LO_UNIT={gun:'Peak Damage, /s',rack:'Carries',missile:'Damage Each',shield:'HP',power:'Segments',cooler:'Coolant, /s',quantum:'Speed, Mm/s',radar:'Aim Assist, m',body:'Damage Reduction',arms:'Peak Damage, /s'};
const LO_BODY=[['helmet','Helmet'],['core','Core'],['arms','Arms'],['legs','Legs'],['undersuit','Undersuit'],['backpack','Backpack']], LO_ARMS=[['p','Primary'],['s','Secondary'],['a','Sidearm']], LO_ATT=[['o','Optic'],['b','Barrel'],['u','Underbarrel']];
// where the slot is, the mount's name for the gun in it. What kind it is stands above it
const LO_WAY='front|rear|back|top|bottom|upper|lower|left|right|side|center', LO_SPLIT=new RegExp(`(${LO_WAY}|remote|manned|missile|shield|bomb|mounted|torpedo|tractor|quantum|generator)(?=${LO_WAY}|turret|cannon|mount|rack|launcher|generator|gun|bay|beam|drive|\\d)`,'gi');
const loLabel=id=>{ const S=id.split('/').map(p=>itPart(p.replace(LO_SPLIT,'$1 ')).replace(/\bAttach$/,'').trim()).filter(p=>!/^(Class|Item ?port)/i.test(p)).map(p=>p.replace(/\b(Weapons?|Guns?|Missile ?racks?|Missile Launcher|Shield( Generator)?|Power ?plant|Power Plant|Coolers?|Radar|Quantum Drive|Life ?support|Life Support|Pylon|Torpedo rack|Tractor Beam|Generator)\b/gi,'').replace(/\bL\b/,'Left').replace(/\bR\b/,'Right').replace(/ +/g,' ').trim()).filter(Boolean); return S.join(', '); };
// every slot of a loadout: {id, ids (missiles of a rack go together), kind, group, n, stock, cur, lo, hi, t, shut, bad}
function loSlots(D,L){
  const I=L.items||{}, cur=(id,stock)=>I[id]?I[id].c:stock, out=[], add=s=>{ const x=s.cur&&D.spec(s.cur); s.bad=!!s.cur&&s.cur!==s.stock&&(!x||!loFits(s,x)); out.push(s); return s; };
  if(L.kind==='ship'){
    const load=D.ships[L.of][2].load, kind=new Map(), swapped=new Set(), sets=new Map(), missile=(up,id,stock,lo,hi,t,shut)=>{ const k=[up,stock,lo,hi,t,shut].join('|'), h=sets.get(k); if(h&&h.cur===cur(id,stock)) h.ids.push(id); else sets.set(k,add({id,ids:[id],kind:'missile',group:'missile',n:loLabel(up||id),stock,cur:cur(id,stock),lo,hi,t,shut})); };
    for(const [id,stock,lo,hi,shut] of load){
      const x=D.spec(stock), up=id.includes('/')?id.slice(0,id.lastIndexOf('/')):''; kind.set(id,x&&x.k); if(!x||!LO_SHIP.some(k=>k[0]===x.k)) continue;
      if(x.k==='missile'){ if(kind.get(up)==='missile'||swapped.has(up)) continue; const p=(D.racks[(load.find(q=>q[0]===up)||[])[1]]||[]).find(q=>q[0].toLowerCase()===id.slice(up.length+1).toLowerCase()); missile(up,id,stock,lo,hi,p?p[3]:x.t||'',!!shut); continue; }
      const s=add({id,ids:[id],kind:x.k,group:x.k,n:loLabel(id),stock,cur:cur(id,stock),lo,hi,t:x.t||'',shut:!!shut||!!x.own});
      if(x.k==='rack'&&s.cur!==stock){ swapped.add(id); if(!s.bad) for(const [p,a,b,t] of D.racks[s.cur]||[]) missile(id,id+'/'+p,'',a,b,t,false); }
    }
    return out;
  }
  const on={}, piece=k=>on[k]&&!on[k].bad&&on[k].cur?D.spec(on[k].cur):null, holder=(l,from)=>from.map(k=>[k,piece(k)]).find(q=>q[1]&&(q[1].hold||{})[l]);
  for(const [k,n] of LO_BODY){ const h=k==='backpack'?holder('b',['core','undersuit']):null, r=h?h[1].hold.b:[0,9]; on[k]=add({id:k,ids:[k],kind:'armor',group:'body',n,stock:'',cur:cur(k,''),lo:r[0],hi:r[1],t:k,w:h&&h[1].w,shut:k==='backpack'&&!h,need:'Needs a Core'}); }
  for(const [k,n] of LO_ARMS){
    const h=holder(k,['backpack','core','legs','undersuit']), r=h?h[1].hold[k]:[1,0], s=add({id:k,ids:[k],kind:'weapon',group:'arms',n,stock:'',cur:cur(k,''),lo:r[0],hi:r[1],t:k==='a'?'Small|Gadget':k==='s'?'Medium|Gadget':h&&h[0]==='backpack'?'Medium|Large|Gadget':'Medium|Large',shut:!h,need:k==='a'?'Needs Legs or an Undersuit':'Needs a Core or an Undersuit'}), x=s.cur&&!s.bad?D.spec(s.cur):null;
    if(x) for(const [l,m] of LO_ATT) if((x.fit||{})[l]){ const f=x.fit[l], id=k+'/'+l, own=((D.with||{})[s.cur]||{})[l]||''; add({id,ids:[id],kind:'attachment',group:'arms',n:`${n}, ${m}`,stock:own,cur:cur(id,own),lo:f[0],hi:f[1],t:l,ammo:f[2]||'',shut:false}); }
  }
  return out;
}
function loFits(s,x){ if(s.shut||x.own) return false; const k=s.kind, size=s.lo<=x.s&&x.s<=s.hi;
  if(k==='armor') return x.k==='armor'&&x.slot===s.t&&(s.t!=='backpack'||size&&(!s.w||!x.cores||x.cores.includes(s.w)));
  if(k==='attachment') return x.k==='attachment'&&x.at===s.t&&size&&(!s.ammo||(x.ammo||'').includes(s.ammo));
  return x.k===k&&size&&s.t.split('|').includes(x.t||''); }
const loAlike=(S,s)=>S.filter(q=>!q.shut&&q.kind===s.kind&&q.lo===s.lo&&q.hi===s.hi&&q.t===s.t&&q.ammo===s.ammo&&(s.kind!=='weapon'&&s.kind!=='attachment'));
// a part goes into slots: the loadout after it. Back to stock is no entry, a new rack or weapon starts with its own
function loPut(D,L,slots,c){ const I={...L.items};
  for(const s of slots) for(const id of s.ids){ if(s.kind==='rack'||s.kind==='weapon') if(s.cur!==c) for(const k in I) if(k.startsWith(id+'/')) delete I[k]; if(c===s.stock) delete I[id]; else I[id]=c===s.cur&&I[id]?I[id]:{c}; }
  return {...L,items:I}; }
// what it adds up to: [[title, [[label, value, unit, 1 when less is better, 0 when neither]]]]
function loSums(D,L){
  const S=loSlots(D,L), X=[], A=[], add=(t,R)=>{ R=R.filter(r=>r[1]!=null); if(R.length) A.push([t,R]); }; S.forEach(s=>{ const x=s.cur&&!s.bad&&D.spec(s.cur); if(x) for(let i=0;i<s.ids.length;i++) X.push(x); });
  const of=k=>X.filter(x=>x.k===k), sum=(R,f)=>R.reduce((a,x)=>a+(f(x)||0),0);
  if(L.kind==='ship'){
    for(const p of D.ships[L.of][2].load){ const x=D.spec(p[1]); if(x&&!LO_SHIP.some(k=>k[0]===x.k)) X.push(x); }       // mounts use power too
    const G=of('gun').filter(itFires), M=of('missile'), q=of('quantum')[0], had=k=>S.some(s=>s.kind===k), open=G.filter(x=>itDps(x)==null).length;
    add('Firepower, All Guns',had('gun')?[['Peak Damage per Second',sum(G,itDps)],['Guns Not Counted',open||null,'',0]]:[]);
    add('Missiles & Bombs',had('missile')||had('rack')?[['Carried',M.length],['Damage, All Together',sum(M,x=>itSum(x.boom))]]:[]);
    add('Defense',had('shield')?[['Shield',sum(of('shield'),x=>x.shield),'HP']]:[]);
    add('Power',[['Power Made',sum(X,x=>x.make),'segments'],['Parts at Full Use',sum(X,x=>x.use),'segments',1],['Coolant Made',sum(X,x=>x.cool),'/s']]);
    add('Quantum Travel',q?[['Speed',q.speed/1e6,'Mm/s'],['Cooldown',q.wait,'s',1]]:[]);
    return A;
  }
  const get=id=>{ const s=S.find(q=>q.id===id); return s&&s.cur&&!s.bad?D.spec(s.cur):null; }, W=LO_ARMS.map(([k,n])=>[n,get(k)]).filter(w=>w[1]&&itFires(w[1]));
  add('Damage Reduction',LO_BODY.slice(0,5).map(([k,n])=>[n,get(k)?(get(k).cut||{}).p||null:null,'%']));
  add('Peak Damage per Second',W.map(([n,x])=>[n,itDps(x)]));
  add('Damage per Shot',W.map(([n,x])=>[n,itShot(x)||null]));
  add('Weight',X.length?[['Armor',sum(of('armor'),x=>x.kg),'kg',1],['Weapons',sum(X.filter(x=>x.k!=='armor'),x=>x.kg),'kg',1]]:[]);
  return A;
}
// one gun fired without a pause: {burst, steady, on: seconds until it stops, off: seconds until it fires again, ammo: seconds of it}.
// Ballistic guns stop at their heat limit and start cold again. Energy guns empty what they hold, wait and reload it. Both with all the power they take
function loGun(x){ const m=(x.modes||[])[0]||{}, burst=itDps(x); if(burst==null) return null; if(m.m==='beam') return {burst,steady:burst,on:null,off:0,ammo:null};
  const gap=60/m.rpm, hit=itSum(x.dmg); let n=0, off=0;
  if(x.heat){ n=Math.ceil(x.heat[1]/x.heat[0]); off=x.heat[2]||0; }
  else if(x.cap&&x.regen){ const back=gap>(x.wait||0)?(gap-(x.wait||0))*x.regen:0; if(back<1){ n=x.cap/(1-back); off=(x.wait||0)+x.cap/x.regen; } }
  const on=n*gap; return {burst,steady:n?n*hit/(on+off):burst,on:n?on:null,off,ammo:x.mag?x.mag*gap:null}; }
const LO_FUEL={1:.00498,2:.02038,3:.02832}, LO_JUMP=50;      // SCU per Gm by drive size, measured in the game (sc_slate_nav)
// what a ship adds up to: [{g: title, k: id, n: label, v, u, low: 1 less is better, 0 neither, calc: 1 not a value of the files but worked out of them}]
function loStats(D,L){
  const S=loSlots(D,L), ship=D.ships[L.of][2], X=[], R=[], sum=(A,f)=>A.reduce((a,x)=>a+(f(x)||0),0), has=(...K)=>S.some(s=>K.includes(s.kind)), add=(g,k,n,v,u,o={})=>{ if(v!=null&&!Number.isNaN(v)) R.push({g,k,n,v,u:u||'',...o}); };
  S.forEach(s=>{ const x=s.cur&&!s.bad&&D.spec(s.cur); if(x) for(let i=0;i<s.ids.length;i++) X.push(x); });
  for(const p of ship.load){ const x=D.spec(p[1]); if(x&&!LO_SHIP.some(k=>k[0]===x.k)) X.push(x); }
  const of=k=>X.filter(x=>x.k===k), F=of('gun').filter(itFires), G=F.map(loGun), M=of('missile'), sh=of('shield'), q=of('quantum')[0], sig=ship.sig||[];
  if(has('gun')){ add('Firepower','burst','Burst Damage',sum(G,g=>g&&g.burst),'/s'); add('Firepower','steady','Sustained Damage',sum(G,g=>g&&g.steady),'/s',{calc:1}); add('Firepower','open','Guns Not Counted',G.filter(g=>!g).length||null,'',{low:0}); }
  if(has('missile','rack')){ add('Missiles & Bombs','carried','Carried',M.length); add('Missiles & Bombs','boom','Damage, All Together',sum(M,x=>itSum(x.boom))); }
  if(has('shield')){ add('Shields','shield','Shield',sum(sh,x=>x.shield),'HP'); add('Shields','regen','Recharge',sum(sh,x=>x.regen),'HP/s'); add('Shields','down','Delay After Going Down',sh.length?Math.max(...sh.map(x=>x.down||0)):null,'s',{low:1}); }
  const make=sum(X,x=>x.make), use=sum(X,x=>x.use); add('Power & Cooling','make','Power Made',make,'segments'); add('Power & Cooling','use','Parts at Full Use',use,'segments',{low:1}); add('Power & Cooling','left','Left Over',make-use,'segments',{calc:1}); add('Power & Cooling','cool','Coolant Made',sum(X,x=>x.cool),'/s');
  if(sig[1]) add('Signature','em','EM, All Parts On',sum(X,x=>x.em)*sig[1],'',{low:1,calc:1}); if(sig[0]) add('Signature','ir','IR, All Parts On',sum(X,x=>x.ir)*sig[0],'',{low:1,calc:1});
  if(q){ const v=q.speed/1e6, a=q.acc&&q.acc[1]/1e6; add('Quantum Travel','speed','Speed',v,'Mm/s'); add('Quantum Travel','spool','Spool Up',q.spool,'s',{low:1}); add('Quantum Travel','wait','Cooldown',q.wait,'s',{low:1});
    if(a) add('Quantum Travel','jump',`Jump of ${LO_JUMP} Gm`,LO_JUMP*1000>v*v/a?LO_JUMP*1000/v+v/a:2*Math.sqrt(LO_JUMP*1000/a),'s',{low:1,calc:1}); if(LO_FUEL[q.s]&&(ship.fuel||[])[1]) add('Quantum Travel','range','Range',ship.fuel[1]/LO_FUEL[q.s],'Gm',{calc:1}); }
  add('Mass','kg','Ship and Parts',(ship.kg+sum(X,x=>x.kg))/1000,'t',{low:1,calc:1});
  return R; }
// two results side by side: {id: {v, was, d}} of what moved
function loMoved(A,B){ const W=new Map(A.map(r=>[r.k,r])), M={}; for(const r of B){ const w=W.get(r.k), was=w?w.v:0; if(Math.abs(r.v-was)>1e-6*Math.max(1,Math.abs(was))) M[r.k]={...r,was,d:r.v-was}; W.delete(r.k); } W.forEach(w=>{ if(w.v) M[w.k]={...w,v:0,was:w.v,d:-w.v}; }); return M; }
const loGood=m=>m.low===0?0:(m.low?m.d<0:m.d>0)?1:-1;
// what a part would do before it is in: against now and against stock
function loTry(D,L,slots,c){ const now=loStats(D,L), then=loStats(D,loPut(D,L,slots,c)); return {then,now:loMoved(now,then),stock:loMoved(loStats(D,{...L,items:{}}),then)}; }
// a loadout in another version of the game. was, D: the two lists. {gone: parts it no longer has, moved: parts with other numbers, stock: slots the ship now fills differently, slots: no longer there}
function loVersion(was,D,L){
  const out={gone:[],moved:[],stock:[],slots:[]}, A=was.ships[L.of], B=D.ships[L.of]; if(!B) return {...out,ship:true}; const seen=new Map(), T=new Map(B[2].load.map(p=>[p[0],p[1]]));
  for(const s of loSlots(was,L)){ const n=s.ids.length; if(!s.id.includes('/')&&!T.has(s.id)||L.items[s.id]&&!T.has(s.id)&&!L.items[s.id.slice(0,s.id.lastIndexOf('/'))]) out.slots.push(s);
    const fresh=L.items[s.id]?s.cur:T.get(s.id); if(!L.items[s.id]&&fresh!=null&&fresh!==s.cur) out.stock.push({s,was:s.cur,c:fresh}); const c=s.cur; if(!c||!L.items[s.id]&&fresh!==s.cur) continue;
    const a=was.spec(c), b=D.spec(c); if(!b){ out.gone.push({s,c}); continue; } const F=[...new Set([...Object.keys(a||{}),...Object.keys(b)])].filter(k=>JSON.stringify((a||{})[k])!==JSON.stringify(b[k])); if(F.length){ const h=seen.get(c); if(h) h.n+=n; else { const m={s,c,n,fields:F,was:a,now:b}; seen.set(c,m); out.moved.push(m); } } }
  return out; }
const loRack=(D,c)=>{ const M=new Map(); for(const p of D.racks[c]||[]) M.set(p[2],(M.get(p[2])||0)+1); return [...M].map(([s,n])=>`${n}x S${s}`).join(', '); };
// the kind its choices are compared as: tools have no damage
const loCol=s=>s.kind==='armor'?s.t:s.kind;
// what fits a slot, best first by the kind's first column: [catalog rows]
function loChoices(D,s){ const R=D.list.filter(r=>loFits(s,r.x)); for(const c of [s.stock,s.cur]){ const r=c&&D.by[c]; if(r&&r.n&&!R.includes(r)&&!s.bad) R.push(r); } if(['rack','utility','attachment'].includes(s.kind)) return itSort(R,null,true); const k=loCol(s), C=itCols(k)[0]; return itSort(R,C,itLow(k,C[0])); }
const loChanged=(D,L)=>loSlots(D,L).filter(s=>s.cur!==s.stock).length;
if(typeof module!=='undefined') Object.assign(module.exports,{loSlots,loFits,loPut,loSums,loChoices,loAlike,loRack,loLabel,loChanged,loGun,loStats,loMoved,loGood,loTry,loVersion});
"""

LOADOUTS_JS = r"""
// ==== loadouts ====
const LO={list:null,worn:{},at:0,cur:null,view:'',slot:null,all:false,q:'',cmp:null,err:'',sure:false,t:0};
const loGet=()=>{ LO.at=Date.now(); return fetch('/api/loadouts').then(r=>r.json()).then(d=>{ LO.list=d.loadouts||[]; LO.worn=d.worn||{}; }).catch(()=>{ LO.err='Loadouts could not be loaded.'; LO.list=LO.list||[]; }); };
const loPost=b=>fetch('/api/loadouts',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b)}).then(r=>r.json()).catch(()=>({ok:false,error:'Not saved. CSR does not answer.'}));
// every change is saved, half a second after the last one
function loSave(){ const L=LO.cur; L.changed=Date.now()/1000; L.game=IT.d.version; LO.list=[L,...LO.list.filter(x=>x.id!==L.id)]; clearTimeout(LO.t); LO.t=setTimeout(()=>{ LO.t=0; loPost({do:'save',loadout:L}).then(r=>{ const was=LO.err; LO.err=r.ok?'':r.error||'Not saved.'; if(was!==LO.err&&section==='loadouts') loDraw(); }); },500); }
const loNow=()=>{ if(LO.t){ clearTimeout(LO.t); LO.t=0; return loPost({do:'save',loadout:LO.cur}).then(r=>{ LO.err=r.ok?'':r.error||'Not saved.'; }); } return Promise.resolve(); };
const loName=n=>{ const T=new Set((LO.list||[]).map(x=>x.name)); let i=2, m=n; while(T.has(m)) m=`${n} ${i++}`; return m; };
const loNew=(kind,of,items)=>{ LO.cur={id:Date.now().toString(36)+Math.random().toString(36).slice(2,8),name:loName(kind==='ship'?IT.d.by[of].n:'Gear'),kind,of:of||'',items:items||{}}; loShow(); };
const loShow=()=>{ Object.assign(LO,{view:'one',slot:null,all:false,q:'',sure:false,cmp:null}); gotoSec('loadouts'); };
const loOpen=id=>{ const L=(LO.list||[]).find(x=>x.id===id); if(L){ LO.cur=L; loShow(); } };
const loKnown=L=>{ if(L.kind!=='ship') return L; const c=itCls(L.of); return c&&IT.d.ships[c]?{...L,of:c}:null; };
const loItem=c=>IT.d.by[c]||{c,n:c,m:'',k:'gone',x:{},sk:[]}, loTitle=c=>{ const r=loItem(c), s=r.sk.find(q=>q[0]===c); return s?s[1]:r.n||'Built In'; };
const loPicOf=c=>`<span class="s-slot">${c?itPic({...loItem(c),c}):''}</span>`;
function secLoadouts(){
  if(!IT.d||!LO.list){ $('#content').innerHTML=`<div class="s-page">${headBox('Loadouts')}<div class="s-empty">${IT.err||'Loading'}</div></div>`; if(IT.err){ IT.err=''; return; } Promise.all([IT.d||itLoad(),LO.list||loGet()]).then(()=>{ if(section==='loadouts') redraw(); }); return; }
  loDraw();
}
function loDraw(){ const keep={}; document.querySelectorAll('#content [data-keep]').forEach(e=>{ keep[e.dataset.keep]=e.scrollTop; });
  LO.view==='one'&&LO.cur?loPage():LO.view==='pick'?loPick():LO.view==='cmp'&&LO.cmp&&LO.cmp.length===2?loCompare():loList(); document.querySelectorAll('#content [data-keep]').forEach(e=>{ if(keep[e.dataset.keep]) e.scrollTop=keep[e.dataset.keep]; }); }
const loBack=(to,t)=>`<a href="#" class="s-m" data-lo="${to}">\u2039 ${t}</a>`, loErr=()=>LO.err?`<span class="s-bad" role="alert">${esc(LO.err)}</span>`:'';
function loList(){
  if(Date.now()-LO.at>5000) loGet().then(()=>{ if(section==='loadouts'&&LO.view!=='one'&&LO.view!=='pick'&&LO.view!=='cmp') loList(); });
  const D=IT.d, C=LO.cmp, first=C&&C[0]&&LO.list.find(x=>x.id===C[0]), worn=Object.keys(LO.worn).filter(k=>D.by[LO.worn[k].c]).length;
  const card=L=>{ const K=loKnown(L), n=K?(K.kind==='ship'?loChanged(D,K):loSlots(D,K).filter(s=>s.cur).length):0, on=C&&C.includes(L.id), W=K&&K.kind==='person'?['helmet','core','legs','p','s','a'].map(k=>loPicOf((L.items[k]||{}).c)).join(''):'';
    return `<button type="button" class="s-ship ${on?'s-sel':''}" data-loc="${L.id}" ${C?`aria-pressed="${!!on}"`:''} ${C&&(!K||first&&first.kind!==L.kind)?'disabled':''}><span class="im">${W?`<span class="lo-w">${W}</span>`:picHtml('ship',L.of,{s:480,sil:'ship'})}</span><span class="cp"><span class="l1"><span class="s-cutoff">${esc(L.name)}</span></span><small class="l2"><span>${!K?'Not in the Catalog':K.kind==='ship'?esc(D.by[K.of].n):''}</span><span>${!K?'':K.kind==='ship'?(n?plural(n,'Change'):'Stock'):plural(n,'Item')}</span></small></span></button>`; };
  const G=[['ship','Ships'],['person','Gear']].map(([k,t])=>[t,LO.list.filter(L=>L.kind===k)]).filter(g=>g[1].length);
  $('#content').innerHTML=`<div class="s-page"><div class="s-head"><h1>Loadouts</h1><div class="rt">${loErr()}${LO.list.length>1?`<button type="button" class="s-btn" data-lo="${C?'nocmp':'cmp'}" aria-pressed="${!!C}">${C?'Cancel':'Compare Two'}</button>`:''}${C?'':`${worn?'<button type="button" class="s-btn" data-lo="worn">From What You Wear</button>':''}<button type="button" class="s-btn" data-lo="gear">New Gear Loadout</button><button type="button" class="s-btn p" data-lo="pick">New Ship Loadout</button>`}</div></div>${G.map(([t,L])=>secBox(t,plural(L.length,'Loadout'),`<div class="s-ships">${L.map(card).join('')}</div>`,'','lo-g')).join('')||'<div class="s-empty">No Loadouts Yet</div>'}</div>`;
}
function loPick(){
  const D=IT.d, q=LO.q.trim().toLowerCase(), R=D.list.filter(r=>r.k==='ship'&&r.x.load.length&&(!q||(r.n+' '+r.m).toLowerCase().includes(q))).sort((a,b)=>a.n.localeCompare(b.n)), F=R.map(r=>[r,itFlown(r.c)]).filter(f=>f[1]).sort((a,b)=>b[1].h-a[1].h), row=(r,v)=>loRow(`data-loship="${attrEsc(r.c)}"`,r.c,r.n,esc(r.m),v);
  const body=(F.length?secBox('Your Ships',fmt(F.length),F.map(([r,f])=>row(r,`${hrs(f.h)} h`)).join('')):'')+(R.length?secBox('All Ships',fmt(R.length),R.map(r=>row(r,'')).join('')):'<div class="s-empty">Nothing Found</div>');
  if($('#loPick')){ $('#loPick').innerHTML=body; return; }
  $('#content').innerHTML=`<div class="s-page lo-pick"><div class="s-head it-head"><div>${loBack('list','Loadouts')}<h1>New Ship Loadout</h1></div><div class="rt">${findBox('loFind','Find a Ship',LO.q,'width:20rem')}</div></div><div class="lo-p" id="loPick" data-keep="pick">${body}</div></div>`;
  $('#loFind').oninput=e=>{ LO.q=e.target.value; loPick(); }; $('#loFind').focus({preventScroll:true});
}
const loRow=(attr,c,n,sub,v,o={})=>`<button type="button" class="it-r ${o.on?'s-sel':''}" ${attr} ${o.on!=null?`aria-pressed="${!!o.on}"`:''} ${o.off?'disabled':''}>${loPicOf(c)}<span style="min-width:0"><span class="s-cutoff ${c?'':'s-m'}" style="display:block">${esc(n)}</span>${sub?`<small class="s-cutoff ${o.bad?'s-bad':''}">${sub}</small>`:''}${o.bar||''}</span><span class="v">${v||''}</span></button>`;
const LO_WORD={L:'Light',M:'Medium',H:'Heavy'}, loText=r=>(r.n+' '+r.m+' '+r.cl+' '+(LO_WORD[r.x.w]||'')).toLowerCase();
const loMain=(r,s)=>{ if(s.kind==='life') return ''; if(s.kind==='rack') return loRack(IT.d,r.c); if(['attachment','utility'].includes(s.kind)||r.k==='tool') return ''; const v=(itCols(r.k)[0]||[0,()=>null])[1](r.x); return v?itNum(v)+(s.kind==='armor'?' %':''):''; };
const loMods=x=>(itFacts(x).find(f=>f[0]==='Changes')||[0,[]])[1].slice(0,3).map(r=>`${r[0]} ${r[1]}`).join(', ');
const loSize=s=>['gun','utility','rack','missile','shield','power','cooler','quantum','radar','life'].includes(s.kind)?(s.lo===s.hi||s.shut?`S${s.shut?(IT.d.spec(s.stock)||{}).s??s.hi:s.hi}`:`S${s.lo} to S${s.hi}`):'';
const loDelta=(v,b,low)=>{ const d=v-(b||0); if(b==null||Math.abs(d)<.005) return ''; return `<small class="${low===0?'':(low?d<0:d>0)?'s-ok':'s-bad'}">${d>0?'+':'\u2212'}${itNum(Math.abs(d))}</small> `; };
function loPage(){
  const D=IT.d, L=loKnown(LO.cur), ship=LO.cur.kind==='ship', head=(rt)=>`<div class="s-head it-head"><div style="min-width:0">${loBack('list','Loadouts')}<div><input class="s-inp lo-name" id="loName" maxlength="60" aria-label="Name" value="${attrEsc(LO.cur.name)}" autocomplete="off" spellcheck="false"></div></div><div class="rt">${loErr()}${rt}${LO.list.some(x=>x.id===LO.cur.id)?`<button type="button" class="s-btn" data-lo="${LO.sure?'gone':'sure'}">${LO.sure?'Yes, Remove It':'Remove'}</button>`:''}</div></div>`;
  if(!L){ $('#content').innerHTML=`<div class="s-page">${head('')}<div class="s-empty">This ship is not in the Catalog.</div></div>`; return; }
  const S=loSlots(D,L), sums=loSums(D,L), base=ship?new Map(loSums(D,{...L,items:{}}).flatMap(([t,R])=>R.map(r=>[t+r[0],r[1]]))):new Map(), changed=S.filter(s=>s.cur!==s.stock).length; let s=S.find(q=>q.id===LO.slot); if(!s){ s=S.find(q=>!q.shut)||null; LO.slot=s&&s.id; }
  const left=sums.map(([t,R])=>secBox(t,'',`<div class="it-f">${R.map(([k,v,u,low])=>`<span>${k}</span><b>${ship?loDelta(v,base.has(t+k)?base.get(t+k):0,low):''}${itNum(v)}${u?` <small>${u}</small>`:''}</b>`).join('')}</div>`)).join('')||'<div class="s-empty">Pick Your Gear</div>';
  const row=q=>{ const r=q.cur?loItem(q.cur):null, z=loSize(q), n=q.ids.length>1?`${q.ids.length}x `:''; return loRow(`data-los="${attrEsc(q.id)}"`,q.cur,r?n+loTitle(q.cur):q.shut?q.need||'Fixed':'Empty',[q.bad?(D.spec(q.cur)?'Does Not Fit':'Not in the Catalog'):'',esc(q.n),z,q.shut&&q.cur?'Fixed':''].filter(Boolean).join(', '),(r?loMain(r,q):''),{on:s===q,off:q.shut&&!q.cur,bad:q.bad}); };
  const groups=(ship?LO_SHIP:[['body','Armor'],['arms','Weapons']]).map(([k,t])=>[t,S.filter(q=>q.group===k),LO_UNIT[k]]).filter(g=>g[1].length), show=ship?null:[s,...S].find(q=>q&&q.cur&&!q.bad), pic=ship?itPic(D.by[L.of],{now:1,s:1600}):show?itPic({...loItem(show.cur),c:show.cur},{now:1,s:480}):'';
  let right='';
  if(s){
    const alike=ship?loAlike(S,s):[], n=alike.reduce((a,q)=>a+1,0), cur=s.cur&&D.by[s.cur], title={armor:s.n,weapon:s.n,attachment:s.n.split(', ')[1]}[s.kind]||((LO_SHIP.find(k=>k[0]===s.kind)||[])[1]);
    right=secBox(`${loSize(s)?loSize(s)+' ':''}${title}`,n>1?`<div class="s-seg s" role="group" aria-label="Change"><button type="button" data-loall="" class="${LO.all?'':'on'}">This Slot</button><button type="button" data-loall="1" class="${LO.all?'on':''}">All ${n}</button></div>`:'',s.shut?`<div class="s-empty">${s.cur?'This part stays in the ship.':s.need}</div>`:`<div class="lo-q">${findBox('loQ','Find',LO.q)}<small class="s-m">${['rack','attachment','utility','life'].includes(s.kind)?'':itCols(loCol(s))[0][0]}</small></div><div class="lo-k" id="loK" data-keep="k${attrEsc(s.id)}"></div>`,'','fill');
    if(cur&&cur.n) right+=`<div style="flex:none"><button type="button" class="s-btn" data-lospec="${attrEsc(s.cur)}">Specs of ${esc(loTitle(s.cur))}</button></div>`;
    if(cur&&cur.sk.length&&!s.shut) right+=secBox('Other Look, Same Specs',fmt(cur.sk.length+1),[[cur.c,cur.n],...cur.sk].map(([c,m])=>loRow(`data-loput="${attrEsc(c)}"`,c,m,'','',{on:c===s.cur})).join(''),'','fill lo-l');
  }
  $('#content').innerHTML=`<div class="s-page lo-one">${head(`${ship&&changed?'<button type="button" class="s-btn" data-lo="stock">Back to Stock</button>':''}<button type="button" class="s-btn" data-lo="copy">Duplicate</button>`)}<div class="it-3"><div data-keep="l">${left}</div><div class="lo-m"><div class="it-pic">${pic}</div><div class="lo-p" data-keep="m"><div class="lo-s">${groups.map(([t,Q,u])=>secBox(t,u||'',Q.map(row).join(''))).join('')}</div></div></div><div>${right}</div></div></div>`;
  if(ship) shPlace($('.it-pic'),L.of,D.by[L.of].n,shGuns(D.ships[L.of][2].load,L.items),{tag:(L.look||{}).paint,change:t=>{ LO.cur={...LO.cur,look:{...(LO.cur.look||{}),paint:t}}; loSave(); }});
  $('#loName').onchange=e=>{ LO.cur={...LO.cur,name:e.target.value.trim()||'Loadout'}; loSave(); }; $('#loName').onkeydown=e=>{ if(e.key==='Enter') e.target.blur(); };
  if($('#loQ')){ $('#loQ').oninput=e=>{ LO.q=e.target.value; loRows(s); }; loRows(s); }
}
function loRows(s){ const D=IT.d, w=LO.q.trim().toLowerCase().split(/\s+/).filter(Boolean), all=loChoices(D,s), R=all.filter(r=>w.every(q=>loText(r).includes(q)||r.sk.some(k=>k[1].toLowerCase().includes(q)))), num=r=>['rack','attachment','utility','life'].includes(s.kind)||r.k==='tool'?0:(itCols(r.k)[0]||[0,()=>0])[1](r.x)||0, max=Math.max(0,...all.map(num)), cur=s.cur&&D.by[s.cur], stock=s.stock&&D.by[s.stock];
  const none=!w.length&&['gun','rack','missile','armor','weapon','attachment','utility'].includes(s.kind)?loRow('data-loput=""','','Empty','','',{on:!s.cur}):'', size=s.lo!==s.hi&&loSize(s);
  $('#loK').innerHTML=none+R.map(r=>loRow(`data-loput="${attrEsc(r===cur?s.cur:r===stock?s.stock:r.c)}"`,r.c,r.n,[esc(r.m),size?'S'+r.x.s:'',s.kind==='attachment'?loMods(r.x):esc([r.cl,r.g,LO_WORD[r.x.w]].filter(Boolean).join(' ')),r===stock?'Stock':''].filter(Boolean).join(', '),loMain(r,s),{on:r===cur,bar:num(r)?`<span class="s-scale"><i style="width:${(100*num(r)/max).toFixed(1)}%"></i></span>`:''})).join('')+(R.length?'':'<div class="s-empty">Nothing Found</div>'); }
function loCompare(){
  const D=IT.d, P=LO.cmp.map(id=>loKnown(LO.list.find(x=>x.id===id))), A=P.map(L=>loSums(D,L)), keys=[], val=P.map(()=>new Map()); A.map((s,i)=>[s,i]).sort((a,b)=>b[0].flatMap(g=>g[1]).length-a[0].flatMap(g=>g[1]).length).forEach(([s,i])=>s.forEach(([t,R])=>R.forEach(([k,v,u,low])=>{ const id=t+'|'+k; if(!keys.some(q=>q[0]===id)) keys.push([id,t,k,u,low]); val[i].set(id,v); }))); const order=[...new Set(keys.map(k=>k[1]))];
  const cell=(k,i)=>{ const v=val[i].get(k[0]), o=val[1-i].get(k[0]), better=v!=null&&o!=null&&k[4]!==0&&Math.abs(v-o)>=.005&&(k[4]?v<o:v>o); return `<td class="r ${better?'s-ok':''}">${v==null?'<small>\u2013</small>':itNum(v)+(k[3]?` <small>${k[3]}</small>`:'')}</td>`; };
  const T=P.map(L=>loSlots(D,L)), same=P[0].kind==='person'||P[0].of===P[1].of, ids=same?[...new Set(T.flatMap(S=>S.flatMap(s=>s.ids)))]:[], at=(S,id)=>S.find(s=>s.ids.includes(id)), seen=new Set(), diff=ids.map(id=>[at(T[0],id),at(T[1],id)]).filter(([a,b])=>(a?a.cur:'')!==(b?b.cur:'')).filter(([a,b])=>{ const k=(a?a.id:'')+'|'+(b?b.id:''); return !seen.has(k)&&seen.add(k); });
  const part=s=>s&&s.cur?`${s.ids.length>1?s.ids.length+'x ':''}${esc(loTitle(s.cur))}`:'<small>Empty</small>', th=P.map(L=>`<th class="r"><button type="button" data-loc="${L.id}">${esc(L.name)}</button></th>`).join('');
  $('#content').innerHTML=`<div class="s-page"><div class="s-head it-head"><div>${loBack('list','Loadouts')}<h1>Compare</h1></div></div>${order.map((t,i)=>secBox(t,'',`<table class="it-t lo-x">${i?'<colgroup><col style="width:36%"><col><col></colgroup>':`<thead><tr><th></th>${th}</tr></thead>`}<tbody>${keys.filter(k=>k[1]===t).map(k=>`<tr><td>${k[2]}</td>${cell(k,0)}${cell(k,1)}</tr>`).join('')}</tbody></table>`)).join('')}${same?secBox('Different Parts',fmt(diff.length),diff.length?`<table class="it-t lo-x"><thead><tr><th></th>${th}</tr></thead><tbody>${diff.map(([a,b])=>`<tr><td>${esc((a||b).n)}</td><td class="r">${part(a)}</td><td class="r">${part(b)}</td></tr>`).join('')}</tbody></table>`:'<div class="s-empty">None</div>'):''}</div>`;
}
document.addEventListener('click',e=>{ const t=k=>e.target.closest(`[data-${k}]`); let b; const change=L=>{ LO.cur={...L,of:LO.cur.of}; LO.sure=false; loSave(); loDraw(); };
  if(b=t('lonew')){ e.preventDefault(); const c=b.dataset.lonew; (LO.list?Promise.resolve():loGet()).then(()=>loNew('ship',c)); }
  else if(b=t('loship')) loNew('ship',b.dataset.loship);
  else if(b=t('loc')){ const id=b.dataset.loc; if(LO.cmp&&LO.view!=='cmp'){ LO.cmp=LO.cmp.includes(id)?LO.cmp.filter(x=>x!==id):[...LO.cmp,id]; if(LO.cmp.length===2) LO.view='cmp'; loDraw(); } else loOpen(id); }
  else if(b=t('los')){ LO.slot=b.dataset.los; LO.q=''; LO.all=false; loDraw(); const n=document.querySelector(`[data-los="${CSS.escape(LO.slot)}"]`); if(n) n.focus({preventScroll:true}); }
  else if(b=t('loall')){ LO.all=!!b.dataset.loall; loDraw(); }
  else if(b=t('loput')){ const L=loKnown(LO.cur), S=loSlots(IT.d,L), s=S.find(q=>q.id===LO.slot), c=b.dataset.loput; if(s&&(c!==s.cur||LO.all)) { change(loPut(IT.d,L,LO.all&&L.kind==='ship'?loAlike(S,s):[s],c)); const n=document.querySelector(`#loK [data-loput="${CSS.escape(c)}"]`); if(n) n.focus({preventScroll:true}); } }
  else if(b=t('lospec')) itOpen(b.dataset.lospec,'loadouts');
  else if(b=t('lo')){ e.preventDefault(); const a=b.dataset.lo;
    if(a==='list'){ Object.assign(LO,{view:'',cmp:null,sure:false}); loNow().then(()=>{ loDraw(); scrollToY(0); }); } else if(a==='pick'){ Object.assign(LO,{view:'pick',q:''}); loDraw(); } else if(a==='gear') loNew('person'); else if(a==='worn'){ const I={}; for(const k in LO.worn) if(IT.d.by[LO.worn[k].c]) I[k]={c:LO.worn[k].c}; loNew('person','',I); loSave(); loDraw(); }
    else if(a==='cmp'||a==='nocmp'){ LO.cmp=a==='cmp'?[]:null; loDraw(); } else if(a==='stock') change({...LO.cur,items:{}});
    else if(a==='copy'){ loNow().then(()=>{ LO.cur={...LO.cur,id:Date.now().toString(36)+Math.random().toString(36).slice(2,8),name:loName(LO.cur.name)}; loSave(); loDraw(); }); }
    else if(a==='sure'){ LO.sure=true; loDraw(); const n=$('[data-lo="gone"]'); if(n) n.focus(); } else if(a==='gone'){ clearTimeout(LO.t); LO.t=0; const id=LO.cur.id; loPost({do:'remove',id}).then(r=>{ if(!r.ok){ LO.err=r.error; loDraw(); return; } LO.list=LO.list.filter(x=>x.id!==id); Object.assign(LO,{view:'',cur:null,sure:false,err:''}); loDraw(); }); } }
});
addEventListener('pagehide',()=>{ if(LO.t){ clearTimeout(LO.t); LO.t=0; navigator.sendBeacon('/api/loadouts',new Blob([JSON.stringify({do:'save',loadout:LO.cur})],{type:'application/json'})); } });
"""


def script():
    return LOADOUTS_MODEL_JS + LOADOUTS_JS
