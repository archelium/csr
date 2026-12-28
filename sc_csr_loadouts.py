"""The Loadouts page: put parts and a paint on a ship or gear on yourself, see what each change does before and after it, save it,
compare two, share one as a line of text (sc_loadcode.py), look at it in another version of the game when CSR has its specs.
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
.s-page.hg{height:100vh;min-height:44rem;box-sizing:border-box;display:flex;flex-direction:column;overflow:hidden;position:relative}.hg .s-head{flex:none}.hg h1 small,.hg .hg-of{font-size:1rem;color:var(--lb);margin-left:.8rem}.hg-n{display:flex;align-items:center;min-width:0}.hg-n .lo-name{field-sizing:content;width:auto;min-width:10rem;max-width:34vw}
.hg-b{flex:1;min-height:0;display:grid;grid-template-rows:minmax(0,1fr) auto;gap:var(--gp)}.hg-b.pk{grid-template-rows:minmax(0,1.05fr) minmax(0,1fr)}
.hg-s{position:relative;min-height:0;overflow:hidden;border-radius:3px;box-shadow:inset 0 0 0 1px var(--l1);background:var(--one)}.hg-s .it-pic{position:absolute;inset:0 19rem 4.6rem;min-height:0;background:none!important;border:0!important;box-shadow:none!important}.hg-s .it-pic .sh-b{bottom:.2rem}
.hg-s svg.ln{position:absolute;inset:0;width:100%;height:100%;pointer-events:none;z-index:2}.hg-s svg.ln path{fill:none;stroke:var(--l3)}.hg-s svg.ln circle{fill:var(--bg);stroke:var(--lb)}.hg-s svg.ln .on{stroke:var(--accent-hi)}.hg-s svg.ln circle.on{fill:var(--accent-hi)}
.hg-t{position:absolute;top:.7rem;bottom:5.1rem;width:18.6rem;overflow:auto;scrollbar-width:thin;z-index:3;display:flex;flex-direction:column;gap:.4rem}.hg-t>:first-child{margin-top:auto}.hg-t>:last-child{margin-bottom:auto}.hg-t.l{left:.8rem}.hg-t.r{right:.8rem}
.hg-p{all:unset;box-sizing:border-box;flex:none;cursor:pointer;display:grid;grid-template-columns:3.4rem minmax(0,1fr);gap:.6rem;align-items:center;padding:.22rem .5rem .22rem .3rem;background:var(--card);box-shadow:inset 0 0 0 1px var(--l1);border-radius:2px}.hg-p .s-slot{width:3.4rem;height:1.8rem}.hg-p small{display:block;color:var(--lb);font-size:.8rem}.hg-p small b{color:var(--accent-text);font-weight:var(--w-text)}.hg-p small b.s-bad{color:var(--bad)}.hg-p:hover{box-shadow:inset 0 0 0 1px var(--l3)}.hg-p:focus-visible{outline:1px solid var(--accent-hi)}.hg-p.on{box-shadow:inset 0 0 0 1px var(--accent-hi);background:linear-gradient(90deg,var(--accent-dim),var(--card) 80%)}.hg-p:disabled{opacity:.6;cursor:default}
.hg-i{position:absolute;left:.8rem;right:.8rem;bottom:.6rem;display:grid;grid-auto-flow:column;grid-auto-columns:minmax(9.9rem,1fr);gap:.4rem;overflow-x:auto;scrollbar-width:thin;z-index:3}
.hg-v{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:var(--gp)}.hg-v .s-bd{padding-top:.15rem;padding-bottom:.3rem}.hg-w{display:grid;grid-template-columns:minmax(0,1fr) auto 4.6rem 4.6rem;font-variant-numeric:tabular-nums}.hg-w>*{padding:.1rem 0;border-top:1px solid var(--l2);white-space:nowrap;text-align:right;font-style:normal}.hg-w>:nth-child(-n+4){border:0}.hg-w>span{text-align:left;color:var(--lb);overflow:hidden;text-overflow:ellipsis}.hg-w small{color:var(--dm);font-weight:var(--w-text)}.hg-w>.mv{background:var(--hover-tint)}
.hg-h{display:grid!important;grid-template-columns:4.6rem 4.6rem;text-align:right;font-size:.8rem}.hg-h i{font-style:normal}.hg .s-ok{color:var(--ok)}.hg .s-bad{color:var(--bad)}
.hg-2{display:grid;grid-template-columns:minmax(0,1fr) 27rem;gap:var(--gp);min-height:0}.hg-2>*{min-height:0}.hg-2 .s-sec.fill{height:100%;box-sizing:border-box;display:flex;flex-direction:column}.hg-2 .fill>.s-hd{flex:none}.hg-2 .fill>.s-bd{flex:1;min-height:0;overflow:auto;scrollbar-width:thin}.hg-2>.hg-c{overflow:auto;scrollbar-width:thin;display:flex;flex-direction:column;gap:.55rem}.hg-c .s-sec{flex:none}.hg-c .s-bd{padding-top:.15rem;padding-bottom:.3rem}.hg-2.one{grid-template-columns:minmax(0,1fr)}
.hg-r{display:flex;gap:.7rem;align-items:center}.hg-r .s-find{width:13rem}.hg .s-hd>.hg-r .s-btn{height:1.6rem}.hg-r select{height:1.7rem!important;max-width:15rem}.hg .it-t td i{font-style:normal;margin-left:.4rem;font-size:.86rem}.hg .it-t tr.on td{background:var(--accent-dim)}.hg .it-t tr.on td:first-child{box-shadow:inset 2px 0 0 var(--accent-hi)}.hg .it-t td{padding:.14rem .5rem}.hg .it-t th:not(.r) button{padding-left:.5rem}.hg .it-t th{background:var(--card)}.hg .it-t tr:focus-visible{outline:1px solid var(--accent-hi);outline-offset:-1px}.hg .it-t td small{max-width:none}
.hg-l{display:grid;grid-template-columns:repeat(auto-fill,minmax(11.5rem,1fr));gap:.6rem;padding:.5rem 0}.hg-l button{all:unset;box-sizing:border-box;cursor:pointer;background:var(--card);box-shadow:inset 0 0 0 1px var(--l1);border-radius:2px;padding:.4rem .5rem .35rem}.hg-l button:hover{box-shadow:inset 0 0 0 1px var(--l3)}.hg-l button.on{box-shadow:inset 0 0 0 1px var(--accent-hi);background:linear-gradient(0deg,var(--accent-dim),var(--card))}.hg-l button:focus-visible{outline:1px solid var(--accent-hi)}.hg-l .im{display:block;position:relative;height:6rem}.hg-l .s-pic{position:absolute;inset:0}.hg-l img,.hg-m .im img{width:100%;height:100%;object-fit:contain}
.hg-x{display:grid;grid-template-columns:minmax(0,1.2fr) minmax(0,1fr) auto auto;gap:0 1.2rem}.hg-x>*{padding:.22rem 0;border-top:1px solid var(--l2);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.hg-x>:nth-child(-n+4){border:0}.hg-x b{text-align:right;font-variant-numeric:tabular-nums}.hg-x .s-m{font-weight:var(--w-text)}
.hg-o{position:fixed;inset:0;z-index:60;display:grid;place-items:center;background:color-mix(in srgb,var(--bg) 72%,transparent)}.hg-m{width:min(37rem,92vw);max-height:92vh;overflow:auto;background:var(--panel2)}.hg-m .s-bd{padding-top:.8rem;padding-bottom:.9rem}.hg-m textarea{box-sizing:border-box;width:100%;height:6.6rem;resize:none;font-family:ui-monospace,Consolas,monospace;font-size:.86rem;line-height:1.5;word-break:break-all;background:var(--bg);color:var(--tx);border:0;box-shadow:inset 0 0 0 1px var(--l1);padding:.6rem .7rem;margin:.1rem 0 .6rem}.hg-m textarea:focus-visible{outline:1px solid var(--accent-hi)}.hg-m .im{height:11rem;position:relative;background:var(--one)}.hg-m .im .s-pic{position:absolute;inset:.4rem}.hg-m .it-f{margin:.5rem 0 .7rem}.hg-m .rt{display:flex;gap:.6rem;align-items:center}
@media(max-height:950px){.hg-v .s-bd,.hg-c .s-bd{padding-bottom:.2rem}.hg-w>*{padding:.03rem 0}}
@media(max-width:1300px){.hg-s .it-pic{inset:0 15rem 4.6rem}.hg-t{width:14.4rem}.hg-2{grid-template-columns:minmax(0,1fr) 22rem}}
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
// ---- the ship page: what stands around the ship. One tag a slot, on a ship with many the same ones share a tag: [{s, S: all of them, m: missile slots of a rack}]
const LO_OUT=['gun','utility','rack','missile'];
function loTags(S){ const R=S.filter(s=>s.kind==='rack'), up=s=>s.kind==='missile'&&R.find(r=>s.id.startsWith(r.id+'/')), T=S.filter(s=>!up(s)), many=k=>T.filter(s=>LO_OUT.includes(s.kind)===k).length>(k?10:6), M=new Map();
  for(const s of T){ const k=many(LO_OUT.includes(s.kind))&&!s.bad?[s.kind,s.cur,s.lo,s.hi,s.t,s.shut,s.cur===s.stock].join('|'):s.id, h=M.get(k), m=S.filter(q=>up(q)===s); if(h){ h.S.push(s); h.m.push(...m); } else M.set(k,{s,S:[s],m}); } return [...M.values()]; }
// left or right of the ship, by the name of the slot, else in turns
function loSides(T){ const L=[], R=[]; for(const t of T){ const n=t.S.length>1?'':t.s.n; (/left/i.test(n)?L:/right/i.test(n)?R:L.length<=R.length?L:R).push(t); } return [L,R]; }
// the columns of the table to choose from: [title, value of a part, its difference counts for what, less is better]
function loCols(k){ const g=x=>loGun(x)||{}; if(k==='gun') return [['Burst, /s',x=>g(x).burst,1],['Sustained, /s',x=>g(x).steady,1,0,1],['Fires For, s',x=>g(x).on],['Range, m',x=>x.range],['Shot Speed, m/s',x=>x.v],['EM',x=>x.em||0,0,1]];
  const C=itCols(k==='utility'?'util':k).map(([t,f],i)=>[t,f,i===0?1:0,itLow(k,t)?1:0]); if(k==='quantum') C.splice(2,0,['Spool Up, s',x=>x.spool,1,1]); if(!C.some(c=>/^Mass/.test(c[0]))) C.push(['Mass, kg',x=>x.kg,0,1]); return C; }
const LO_FIRST={gun:'Firepower',utility:'Power & Cooling',rack:'Missiles & Bombs',missile:'Missiles & Bombs',shield:'Shields',power:'Power & Cooling',cooler:'Power & Cooling',quantum:'Quantum Travel',radar:'Signature & Mass',life:'Power & Cooling'};
// the value cards: [[title, rows]]. first: the kind of part you look at, its card comes first
function loCards(R,first){ const O=['Firepower','Shields','Power & Cooling','Missiles & Bombs','Signature & Mass','Quantum Travel'], G=new Map(); for(const r of R){ const t=/^(Signature|Mass)$/.test(r.g)?'Signature & Mass':r.g; if(!G.has(t)) G.set(t,[]); G.get(t).push(r); } const f=LO_FIRST[first]; return [...G].sort((a,b)=>(b[0]===f)-(a[0]===f)||O.indexOf(a[0])-O.indexOf(b[0])); }
const LO_FIELD={dmg:'Damage',boom:'Explosion',modes:'Rate of Fire',mag:'Rounds',cap:'Shots Held',regen:'Recharge',heat:'Heat Limit',v:'Shot Speed',range:'Range',shield:'Shield',down:'Delay After Going Down',hurt:'Delay After a Hit',hp:'Health',kg:'Mass',em:'EM',ir:'IR',make:'Power Made',use:'Power Use',cool:'Coolant Made',speed:'Speed',spool:'Spool Up',wait:'Cooldown',aim:'Aim Assist',locktime:'Lock Time',arm:'Arms After'};
const loField=(k,v)=>v==null?'\u2013':k==='modes'?itNum((v[0]||{}).rpm||0):k==='heat'?itNum(v[1]/v[0]):k==='speed'?itNum(v/1e6):k==='v'||typeof v==='number'?itNum(v):itNum(itSum(v));
// what another version changes about a build: [[part, what, before, after]]
function loNews(V,name){ const R=[]; V.gone.forEach(g=>R.push([name(g.c),'Not in This Version','',''])); V.slots.forEach(s=>R.push([s.n||'Slot','Not in This Version','',''])); V.stock.forEach(g=>R.push([g.s.n,'Stock Part',g.was?name(g.was):'Empty',g.c?name(g.c):'Empty'])); V.moved.forEach(m=>m.fields.filter(k=>LO_FIELD[k]).forEach((k,i)=>{ const a=loField(k,m.was[k]), b=loField(k,m.now[k]); if(a!==b) R.push([(m.n>1?m.n+'x ':'')+name(m.c),LO_FIELD[k],a,b]); })); return R; }
if(typeof module!=='undefined') Object.assign(module.exports,{loTags,loSides,loCols,loCards,loNews,loSlots,loFits,loPut,loSums,loChoices,loAlike,loRack,loLabel,loChanged,loGun,loStats,loMoved,loGood,loTry,loVersion});
"""

LOADOUTS_JS = r"""
// ==== loadouts ====
const LO={list:null,worn:{},at:0,cur:null,view:'',slot:null,all:false,q:'',cmp:null,err:'',sure:false,t:0};
const loGet=()=>{ LO.at=Date.now(); return fetch('/api/loadouts').then(r=>r.json()).then(d=>{ LO.list=d.loadouts||[]; LO.worn=d.worn||{}; }).catch(()=>{ LO.err='Loadouts could not be loaded.'; LO.list=LO.list||[]; }); };
const loPost=b=>fetch('/api/loadouts',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b)}).then(r=>r.json()).catch(()=>({ok:false,error:'Not saved. CSR does not answer.'}));
// every change is saved, half a second after the last one
function loSave(){ const L=LO.cur; L.changed=Date.now()/1000; L.game=(L.kind==='ship'?loD():IT.d).version; LO.list=[L,...LO.list.filter(x=>x.id!==L.id)]; clearTimeout(LO.t); LO.t=setTimeout(()=>{ LO.t=0; loPost({do:'save',loadout:L}).then(r=>{ const was=LO.err; LO.err=r.ok?'':r.error||'Not saved.'; if(was!==LO.err&&section==='loadouts') loDraw(); }); },500); }
const loNow=()=>{ if(LO.t){ clearTimeout(LO.t); LO.t=0; return loPost({do:'save',loadout:LO.cur}).then(r=>{ LO.err=r.ok?'':r.error||'Not saved.'; }); } return Promise.resolve(); };
const loName=n=>{ const T=new Set((LO.list||[]).map(x=>x.name)); let i=2, m=n; while(T.has(m)) m=`${n} ${i++}`; return m; };
const loNew=(kind,of,items)=>{ LO.cur={id:Date.now().toString(36)+Math.random().toString(36).slice(2,8),name:loName(kind==='ship'?IT.d.by[of].n:'Gear'),kind,of:of||'',items:items||{}}; loShow(); };
const loShow=()=>{ Object.assign(HG,{pick:'',who:'',was:null,sort:0,up:null}); if(LO.cur&&LO.cur.kind==='ship'){ const p=/PTU|EPTU/i.test(LO.cur.game||'')&&IT.d&&IT.d.other; if(!p) HG.v=''; else if(!HG.v) setTimeout(()=>hgVersion('ptu')); } Object.assign(LO,{view:'one',slot:null,all:false,q:'',sure:false,cmp:null}); gotoSec('loadouts'); };
const loOpen=id=>{ const L=(LO.list||[]).find(x=>x.id===id)||(LO.extra&&LO.extra.id===id?LO.extra:null); if(L){ LO.cur=L; loShow(); } };
const loKnown=L=>{ if(L.kind!=='ship') return L; const c=itCls(L.of); return c&&IT.d.ships[c]?{...L,of:c}:null; };
const loItem=c=>loD().by[c]||IT.d.by[c]||{c,n:c,m:'',k:'gone',x:{},sk:[]}, loTitle=c=>{ const r=loItem(c), s=r.sk.find(q=>q[0]===c); return s?s[1]:r.k==='gone'&&loD().spec(c)?'Built In':r.n||'Built In'; };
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
  const card=L=>{ const K=loKnown(L), n=K?(K.kind==='ship'?loChanged(D,K)+((K.look||{}).paint?1:0):loSlots(D,K).filter(s=>s.cur).length):0, on=C&&C.includes(L.id), W=K&&K.kind==='person'?['helmet','core','legs','p','s','a'].map(k=>loPicOf((L.items[k]||{}).c)).join(''):'';
    return `<button type="button" class="s-ship ${on?'s-sel':''}" data-loc="${L.id}" ${C?`aria-pressed="${!!on}"`:''} ${C&&(!K||first&&first.kind!==L.kind)?'disabled':''}><span class="im">${W?`<span class="lo-w">${W}</span>`:(L.look||{}).paint?picHtml('paint',(K||L).of+'~'+L.look.paint,{sil:'ship'}):picHtml('ship',L.of,{s:480,sil:'ship'})}</span><span class="cp"><span class="l1"><span class="s-cutoff">${esc(L.name)}</span></span><small class="l2"><span>${!K?'Not in the Catalog':K.kind==='ship'?esc(D.by[K.of].n):''}</span><span>${!K?'':K.kind==='ship'?(n?plural(n,'Change'):'Stock'):plural(n,'Item')}</span></small></span></button>`; };
  const G=[['ship','Ships'],['person','Gear']].map(([k,t])=>[t,LO.list.filter(L=>L.kind===k)]).filter(g=>g[1].length);
  $('#content').innerHTML=`<div class="s-page"><div class="s-head"><h1>Loadouts</h1><div class="rt">${loErr()}${LO.list.length>1?`<button type="button" class="s-btn" data-lo="${C?'nocmp':'cmp'}" aria-pressed="${!!C}">${C?'Cancel':'Compare Two'}</button>`:''}${C?'':`${worn?'<button type="button" class="s-btn" data-lo="worn">From What You Wear</button>':''}<button type="button" class="s-btn" data-lo="load">Load a Code</button><button type="button" class="s-btn" data-lo="gear">New Gear Loadout</button><button type="button" class="s-btn p" data-lo="pick">New Ship Loadout</button>`}</div></div>${G.map(([t,L])=>secBox(t,plural(L.length,'Loadout'),`<div class="s-ships">${L.map(card).join('')}</div>`,'','lo-g')).join('')||'<div class="s-empty">No Loadouts Yet</div>'}</div>`;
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
const loSize=s=>['gun','utility','rack','missile','shield','power','cooler','quantum','radar','life'].includes(s.kind)?(s.lo===s.hi||s.shut?`S${s.shut?(loD().spec(s.stock)||{}).s??s.hi:s.hi}`:`S${s.lo} to S${s.hi}`):'';
const loDelta=(v,b,low)=>{ const d=v-(b||0); if(b==null||Math.abs(d)<.005) return ''; return `<small class="${low===0?'':(low?d<0:d>0)?'s-ok':'s-bad'}">${d>0?'+':'\u2212'}${itNum(Math.abs(d))}</small> `; };
function loPage(){
  const D=IT.d, L=loKnown(LO.cur), ship=LO.cur.kind==='ship', head=(rt)=>`<div class="s-head it-head"><div style="min-width:0">${loBack('list','Loadouts')}<div><input class="s-inp lo-name" id="loName" maxlength="60" aria-label="Name" value="${attrEsc(LO.cur.name)}" autocomplete="off" spellcheck="false"></div></div><div class="rt">${loErr()}${rt}${LO.list.some(x=>x.id===LO.cur.id)?`<button type="button" class="s-btn" data-lo="${LO.sure?'gone':'sure'}">${LO.sure?'Yes, Remove It':'Remove'}</button>`:''}</div></div>`;
  if(!L){ $('#content').innerHTML=`<div class="s-page">${head('')}<div class="s-empty">This ship is not in the Catalog.</div></div>`; return; } if(ship){ loHangar(L); return; }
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
  const D=IT.d, P=LO.cmp.map(id=>loKnown([...LO.list,LO.extra].find(x=>x&&x.id===id))), A=P.map(L=>L.kind==='ship'?loCards(loStats(D,L)).map(([t,R])=>[t,R.map(r=>[r.n,r.v,r.u,r.low,r.calc])]):loSums(D,L)), keys=[], val=P.map(()=>new Map()); A.map((s,i)=>[s,i]).sort((a,b)=>b[0].flatMap(g=>g[1]).length-a[0].flatMap(g=>g[1]).length).forEach(([s,i])=>s.forEach(([t,R])=>R.forEach(([k,v,u,low,calc])=>{ const id=t+'|'+k; if(!keys.some(q=>q[0]===id)) keys.push([id,t,k,u,low,calc]); val[i].set(id,v); }))); const order=[...new Set(keys.map(k=>k[1]))];
  const cell=(k,i)=>{ const v=val[i].get(k[0]), o=val[1-i].get(k[0]), better=v!=null&&o!=null&&k[4]!==0&&Math.abs(v-o)>=.005&&(k[4]?v<o:v>o); return `<td class="r ${better?'s-ok':''}">${v==null?'<small>\u2013</small>':(k[5]?'\u2248 ':'')+itNum(v)+(k[3]?` <small>${k[3]}</small>`:'')}</td>`; };
  const T=P.map(L=>loSlots(D,L)), same=P[0].kind==='person'||P[0].of===P[1].of, pt=same&&P[0].kind==='ship'?P.map(loPaintName):['',''], ids=same?[...new Set(T.flatMap(S=>S.flatMap(s=>s.ids)))]:[], at=(S,id)=>S.find(s=>s.ids.includes(id)), seen=new Set(), diff=ids.map(id=>[at(T[0],id),at(T[1],id)]).filter(([a,b])=>(a?a.cur:'')!==(b?b.cur:'')).filter(([a,b])=>{ const k=(a?a.id:'')+'|'+(b?b.id:''); return !seen.has(k)&&seen.add(k); });
  const part=s=>s&&s.cur?`${s.ids.length>1?s.ids.length+'x ':''}${esc(loTitle(s.cur))}`:'<small>Empty</small>', th=P.map(L=>`<th class="r"><button type="button" data-loc="${L.id}">${esc(L.name)}</button></th>`).join('');
  if(P[0].kind==='ship') P.forEach(L=>{ if(!HG.paints[L.of]) loPaintOf(L.of).then(()=>{ if(LO.view==='cmp'&&section==='loadouts') loDraw(); }); });
  $('#content').innerHTML=`<div class="s-page"><div class="s-head it-head"><div>${loBack('list','Loadouts')}<h1>Compare</h1></div></div>${order.map((t,i)=>secBox(t,'',`<table class="it-t lo-x">${i?'<colgroup><col style="width:36%"><col><col></colgroup>':`<thead><tr><th></th>${th}</tr></thead>`}<tbody>${keys.filter(k=>k[1]===t).map(k=>`<tr><td>${k[2]}</td>${cell(k,0)}${cell(k,1)}</tr>`).join('')}</tbody></table>`)).join('')}${same?secBox('Different Parts',fmt(diff.length+(pt[0]!==pt[1])),diff.length||pt[0]!==pt[1]?`<table class="it-t lo-x"><thead><tr><th></th>${th}</tr></thead><tbody>${pt[0]!==pt[1]?`<tr><td>Paint</td><td class="r">${esc(pt[0])}</td><td class="r">${esc(pt[1])}</td></tr>`:''}${diff.map(([a,b])=>`<tr><td>${esc((a||b).n)}</td><td class="r">${part(a)}</td><td class="r">${part(b)}</td></tr>`).join('')}</tbody></table>`:'<div class="s-empty">None</div>'):''}</div>`;
}
// ---- a ship: the Hangar. The ship across the page, its parts around it, the values below
const HG={pick:'',who:'',hover:null,sort:0,up:null,was:null,paints:{},v:'',alt:null,altErr:'',box:null};
const loD=()=>HG.v&&HG.alt||IT.d, loVer=v=>{ const [a,b]=String(v||'').split('-'); return b?b.split('.')[0]+' '+a:a; };
const loPaintOf=async of=>HG.paints[of]=HG.paints[of]||await fetch('/api/3d?k=paints&c='+encodeURIComponent(of)).then(r=>r.json()).catch(()=>null)||{};
const loPaints=L=>{ const p=HG.paints[L.of]; return p&&p.paints?shPaints(p.paints,(IT.d.by[L.of]||{}).n):[]; }, loLook=L=>(L.look||{}).paint||(HG.paints[L.of]||{}).look||'', loPainted=L=>{ const t=(L.look||{}).paint; return !!t&&t!==(HG.paints[L.of]||{look:'Default'}).look; };
const loPaintName=L=>{ const t=loLook(L), p=loPaints(L).find(q=>q[0]===t); return p?p[1]:loPainted(L)?String(t).replace(/^Paint_[^_]+_/i,'').replace(/_/g,' '):'Factory Paint'; };
// the ship in a paint. The factory paint is the ship's own picture
const loShipPic=(L,o={})=>loPainted(L)?picHtml('paint',L.of+'~'+L.look.paint,{sil:'ship',...o}):picHtml('ship',L.of,{sil:'ship',...o});
const hgNum=(v,s)=>(s?v>0?'+':'\u2212':v<0?'\u2212':'')+itNum(Math.abs(v)), hgDiff=m=>m?`<i class="${{1:'s-ok','-1':'s-bad',0:''}[loGood(m)]}">${hgNum(m.d,1)}</i>`:'<i></i>', hgVal=r=>(r.calc?'\u2248 ':'')+hgNum(r.v)+(r.u?` <small>${r.u}</small>`:'');
const hgCards=(R,A,B,la,lb,first)=>loCards(R,first).map(([t,Q])=>secBox(t,`<span class="hg-h"><i>${la}</i><i>${lb}</i></span>`,`<div class="hg-w">${Q.map(r=>{ const c=A[r.k]||B[r.k]?'class="mv"':''; return `<span ${c}>${r.n}</span><b ${c}>${hgVal(r)}</b>${hgDiff(A[r.k]).replace('<i class="','<i class="'+(c?'mv ':'')).replace('<i>',c?'<i class="mv">':'<i>')}${hgDiff(B[r.k]).replace('<i class="','<i class="'+(c?'mv ':'')).replace('<i>',c?'<i class="mv">':'<i>')}`; }).join('')}</div>`)).join('');
const hgHost=(D,L)=>{ const S=loSlots(D,L), T=loTags(S), t=T.find(q=>[...q.S,...q.m].some(s=>s.ids.includes(HG.pick))); return {S,T,t,s:t&&[...t.S,...t.m].find(s=>s.ids.includes(HG.pick))}; };
// the slots a choice goes into
const hgInto=(h)=>HG.who==='all'?loAlike(h.S,h.s):HG.who==='tag'?[...h.t.S,...h.t.m].filter(q=>q.kind===h.s.kind&&loAlike(h.S,h.s).includes(q)):[h.s];
function loHangar(L){
  const D=loD(), here=D.ships[L.of], other=IT.d.other, name=r=>esc(r), rt=`${loErr()}${other?`<div class="s-seg s" role="group" aria-label="Game Version"><button type="button" data-hgv="" class="${HG.v?'':'on'}">${esc(loVer(IT.d.version))}</button><button type="button" data-hgv="ptu" class="${HG.v?'on':''}">${esc(loVer(other))}</button></div>`:''}`;
  const head=`<div class="s-head it-head"><div style="min-width:0">${loBack('list','Loadouts')}<div class="hg-n"><input class="s-inp lo-name" id="loName" maxlength="60" aria-label="Name" value="${attrEsc(LO.cur.name)}" autocomplete="off" spellcheck="false"><span class="hg-of s-cutoff">${name(IT.d.by[L.of].m)} ${name(IT.d.by[L.of].n)}</span></div></div><div class="rt">${rt}${here&&(Object.keys(L.items).length||loPainted(L))?'<button type="button" class="s-btn" data-lo="stock">Back to Stock</button>':''}<button type="button" class="s-btn" data-lo="copy">Duplicate</button>${LO.list.some(x=>x.id===LO.cur.id)?`<button type="button" class="s-btn" data-lo="${LO.sure?'gone':'sure'}">${LO.sure?'Yes, Remove It':'Remove'}</button>`:''}<button type="button" class="s-btn" data-lo="load">Load a Code</button><button type="button" class="s-btn p" data-lo="share">Share</button></div></div>`;
  if(!here){ $('#content').innerHTML=`<div class="s-page hg">${head}<div class="s-empty">This ship is not in this version.</div></div>`; hgName(); return; }
  if(!HG.paints[L.of]) loPaintOf(L.of).then(()=>{ if(section==='loadouts'&&LO.view==='one'&&LO.cur&&LO.cur.of===L.of&&loPaints(L).length) loDraw(); });
  const h=hgHost(D,L), {T,s}=h; if(HG.pick&&HG.pick!=='paint'&&!s) HG.pick='';
  const paints=loPaints(L), [left,right]=loSides(T.filter(t=>LO_OUT.includes(t.s.kind))), kind=s=>((LO_SHIP.find(k=>k[0]===s.kind)||[])[1]||'').replace(/ies$/,'y').replace(/s$/,'');
  const tag=(t,out)=>{ const s=t.s, n=t.S.length, on=t===h.t, all=t.S.concat(t.m), bad=all.some(q=>q.bad), chg=all.some(q=>q.cur!==q.stock), M=new Map(); t.m.forEach(q=>M.set(q.cur,(M.get(q.cur)||0)+q.ids.length)); const load=[...M].filter(q=>q[0]).map(([c,k])=>`${k}x ${loTitle(c)}`).join(', ');
    return `<button type="button" class="hg-p ${on?'on':''}" data-hg="${attrEsc(s.id)}" data-hgn="${n}" aria-pressed="${on}" ${s.shut&&!t.m.some(q=>!q.shut)?'disabled':''}>${loPicOf(s.cur)}<span style="min-width:0"><span class="s-cutoff" style="display:block" title="${attrEsc(s.cur?loTitle(s.cur):'')}">${n*s.ids.length>1?n*s.ids.length+'x ':''}${esc(s.cur?loTitle(s.cur):'Empty')}</span><small class="s-cutoff" title="${attrEsc(load)}">${bad?`<b class="s-bad">${all.some(q=>q.bad&&!D.spec(q.cur))?'Not in This Version':'Does Not Fit'}</b> `:chg?'<b>Changed</b> ':''}${esc(load||[out&&n===1?s.n:kind(s),loSize(s)].filter(Boolean).join(', '))}</small></span></button>`; };
  const pt=paints.length||loPainted(L)?`<button type="button" class="hg-p ${HG.pick==='paint'?'on':''}" data-hg="paint" aria-pressed="${HG.pick==='paint'}"><span class="s-slot">${loShipPic(L)}</span><span style="min-width:0"><span class="s-cutoff" style="display:block">${esc(loPaintName(L))}</span><small class="s-cutoff">${loPainted(L)?'<b>Changed</b> ':''}Paint</small></span></button>`:'';
  $('#content').innerHTML=`<div class="s-page hg">${head}<div class="hg-b ${HG.pick||HG.v?'pk':''}"><div class="hg-s"><div class="it-pic">${loShipPic(L,{now:1,s:1600})}</div><svg class="ln" aria-hidden="true"></svg><div class="hg-t l" data-keep="hl">${left.map(t=>tag(t,1)).join('')}</div><div class="hg-t r" data-keep="hr">${right.map(t=>tag(t,1)).join('')}</div><div class="hg-i">${pt}${T.filter(t=>!LO_OUT.includes(t.s.kind)).map(t=>tag(t)).join('')}</div></div><div id="hgLow" style="min-height:0;display:grid"></div></div></div>`;
  hgLow(D,L,h); hgName(); document.querySelectorAll('.hg-t').forEach(e=>{ e.onscroll=hgLines; });
  shPlace($('.hg-s .it-pic'),L.of,IT.d.by[L.of].n,shGuns(here[2].load,L.items),{tag:loLook(L)||undefined,own:true,move:hgLines});
}
function hgName(){ $('#loName').onchange=e=>{ LO.cur={...LO.cur,name:e.target.value.trim()||'Loadout'}; loSave(); }; $('#loName').onkeydown=e=>{ if(e.key==='Enter') e.target.blur(); }; }
// from each part to where it hangs on the model
function hgLines(){ const g=$('.hg-s'), v=SH.v, L=g&&g.querySelector('svg.ln'); if(!L) return; const P=v&&v.spots&&SH.pct<0?v.spots():null; if(!P){ L.innerHTML=''; return; } const b=g.getBoundingClientRect(), c=v.cv.getBoundingClientRect(); let h='';
  g.querySelectorAll('.hg-t .hg-p').forEach(e=>{ const on=e.classList.contains('on'), t=+e.dataset.hgn>1?[]:[P[e.dataset.hg]], r=e.getBoundingClientRect(), l=r.left<b.left+b.width/2, p=e.parentNode.getBoundingClientRect(), y=r.top+r.height/2; if(y<p.top||y>p.bottom) return; t.filter(Boolean).forEach(q=>{ if(!(q[0]>=0&&q[0]<=1&&q[1]>=0&&q[1]<=1)) return; const x0=(l?r.right:r.left)-b.left, y0=y-b.top, x=c.left-b.left+q[0]*c.width, z=c.top-b.top+q[1]*c.height, k=on?' class="on"':''; h+=`<path${k} d="M${x0} ${y0.toFixed(1)}H${x0+(l?14:-14)}L${x.toFixed(1)} ${z.toFixed(1)}"/><circle${k} cx="${x.toFixed(1)}" cy="${z.toFixed(1)}" r="3"/>`; }); }); L.innerHTML=h; }
function hgNews(D,L){ const V=loVersion(IT.d,D,L), R=loNews(V,loTitle); return secBox('Different in This Version',R.length?fmt(R.length):'',R.length?`<div class="hg-x"><span></span><span></span><b class="s-m">${esc(loVer(IT.d.version))}</b><b class="s-m">${esc(loVer(D.version))}</b>${R.map(([a,k,x,y],i)=>`<span>${i&&R[i-1][0]===a?'':esc(a)}</span><span class="s-m">${k}</span><b class="s-m">${esc(x)}</b><b>${esc(y)}</b>`).join('')}</div>`:'<div class="s-empty">None</div>','','fill'); }
const hgWas=(D,L)=>HG.v?loStats(IT.d,L):HG.was&&HG.was.id===LO.cur.id?loStats(D,{...L,items:HG.was.items}):loStats(D,L);
function hgLow(D,L,h){
  const low=$('#hgLow'), now=loStats(D,L), stock=loStats(D,{...L,items:{}}), vals=(R,A,la,first)=>hgCards(R,A,loMoved(stock,R),la,'To Stock',first), rest=()=>vals(now,IT.d.ships[L.of]?loMoved(hgWas(D,L),now):{},HG.v?'To LIVE':'Change',h.s&&h.s.kind);
  if(!HG.pick){ low.innerHTML=HG.v?`<div class="hg-2">${hgNews(D,L)}<div class="hg-c" data-keep="hc">${rest()}</div></div>`:`<div class="hg-v">${rest()}</div>`; return; }
  const done='<button type="button" class="s-btn s" data-hg="">Done</button>';
  if(HG.pick==='paint'){ const t=loLook(L), P=loPaints(L); low.innerHTML=`<div class="hg-2 one">${secBox('Paint',`<div class="hg-r"><span class="s-m">${fmt(P.length)}</span>${done}</div>`,`<div class="hg-l" role="group" aria-label="Paint">${P.map(([k,n])=>`<button type="button" data-hgp="${attrEsc(k)}" class="${k===t?'on':''}" aria-pressed="${k===t}"><span class="im">${loShipPic({of:L.of,look:{paint:k}})}</span><span class="s-cutoff" style="display:block" title="${attrEsc(n)}">${esc(n)}</span></button>`).join('')}</div>`,'','fill')}</div>`; return; }
  const {t,s,S}=h, A=loAlike(S,s), mine=[...t.S].filter(q=>q.kind===s.kind||s.kind==='missile'), M=t.m.filter((q,i)=>t.S.length===1||t.m.findIndex(z=>z.lo===q.lo&&z.hi===q.hi&&z.t===q.t)===i), title=((LO_SHIP.find(k=>k[0]===s.kind)||[])[1]);
  const who=A.length>1&&!s.shut?`<span class="selwrap"><select id="hgWho" aria-label="Change">${t.S.length>1&&t.S.length<A.length?`<option value="tag" ${HG.who==='tag'?'selected':''}>These ${t.S.length}</option>`:''}<option value="all" ${HG.who==='all'?'selected':''}>All ${A.length}</option>${A.map((q,i)=>`<option value="${attrEsc(q.id)}" ${!HG.who&&q===s?'selected':''}>${esc((q.ids.length>1?q.ids.length+'x ':'')+(q.n||'Slot '+(i+1)))}</option>`).join('')}</select></span>`:`<span class="s-m">${esc(s.n)}</span>`;
  const swap=M.length&&t.s.kind==='rack'?`<div class="s-seg s" role="group" aria-label="Rack or Missiles"><button type="button" data-hgs="${attrEsc(t.s.id)}" class="${s.kind==='rack'?'on':''}">Rack</button>${M.map((q,i)=>`<button type="button" data-hgs="${attrEsc(q.id)}" class="${q===s?'on':''}">${M.length>1?'S'+q.hi+' ':''}Missiles</button>`).join('')}</div>`:'', r=s.cur&&D.by[s.cur], sk=r&&r.sk.length&&!s.shut?`<span class="selwrap"><select id="hgLook" aria-label="Look">${[[r.c,r.n],...r.sk].map(([c,n])=>`<option value="${attrEsc(c)}" ${c===s.cur?'selected':''}>${esc(n)}</option>`).join('')}</select></span>`:'';
  low.innerHTML=`<div class="hg-2">${secBox(`${loSize(s)} ${title}`,`<div class="hg-r">${swap}${who}${sk}${r&&r.n?`<button type="button" class="s-btn s" data-lospec="${attrEsc(s.cur)}">Specs</button>`:''}${s.shut?'':findBox('hgQ','Find',LO.q)}${done}</div>`,s.shut?'<div class="s-empty">This part stays in the ship.</div>':`<table class="it-t"><thead id="hgH"></thead><tbody id="hgT"></tbody></table>`,'','fill')}<div class="hg-c" id="hgC" data-keep="hc">${rest()}</div></div>`;
  const w=$('#hgWho'); if(w) w.onchange=()=>{ const v=w.value; if(v==='all'||v==='tag') HG.who=v; else { HG.who=''; HG.pick=v; } HG.hover=null; loDraw(); const n=$('#hgWho'); if(n) n.focus({preventScroll:true}); };
  const k=$('#hgLook'); if(k) k.onchange=()=>hgPut(k.value); if(s.shut) return; $('#hgQ').oninput=e=>{ LO.q=e.target.value; hgRows(D,L,h); }; hgRows(D,L,h);
  // the effect of a part while you look at it
  const T=$('#hgT'), C=$('#hgC'); let at=null; const show=c=>{ if(c===at) return; at=c; const y=C.scrollTop; if(c==null||c===s.cur) C.innerHTML=rest(); else { const q=loStats(D,loPut(D,L,hgInto(h),c)); C.innerHTML=vals(q,loMoved(now,q),'With It',s.kind); } C.scrollTop=y; };
  T.onmouseover=T.onfocusin=e=>{ const r=e.target.closest('tr[data-hgc]'); if(r) show(r.dataset.hgc); }; T.onmouseleave=()=>show(null); T.onfocusout=e=>{ if(!T.contains(e.relatedTarget)) show(null); };
}
function hgRows(D,L,h){
  const s=h.s, C=loCols(s.kind), w=LO.q.trim().toLowerCase().split(/\s+/).filter(Boolean), all=loChoices(D,s).filter(r=>w.every(q=>loText(r).includes(q)||r.sk.some(k=>k[1].toLowerCase().includes(q)))), i=Math.min(HG.sort,C.length-1), up=HG.up==null?i<0||!!C[i][3]&&s.kind!=='radar':HG.up, R=itSort(all,i<0||s.kind==='rack'&&HG.up==null?null:C[i],i>=0&&s.kind==='rack'&&HG.up==null?true:up), x=s.cur&&D.spec(s.cur)||{}, none=!w.length&&['gun','rack','missile','utility'].includes(s.kind), sized=s.lo!==s.hi;
  $('#hgH').innerHTML=`<tr><th></th><th class="${i<0?'on':''}"><button type="button" data-hgo="-1">Name</button></th>${s.kind==='rack'?'<th><button type="button" disabled>Carries</button></th>':''}${C.map((c,j)=>`<th class="r ${i===j?'on':''}" ${i===j?`aria-sort="${up?'ascending':'descending'}"`:''}><button type="button" data-hgo="${j}">${c[0]}</button></th>`).join('')}</tr>`;
  const row=r=>{ const c=r===D.by[s.cur]?s.cur:r===D.by[s.stock]?s.stock:r.c, on=c===s.cur; return `<tr data-hgc="${attrEsc(c)}" tabindex="0" class="${on?'on':''}" ${on?'aria-current="true"':''}><td class="p">${loPicOf(c)}</td><td>${esc(loTitle(c))} <small>${[on?'In the Slot':'',c===s.stock?'Stock':'',on||c===s.stock?'':esc(r.m),sized?'S'+r.x.s:''].filter(Boolean).join(', ')}</small></td>${s.kind==='rack'?`<td>${esc(loRack(D,r.c))}</td>`:''}${C.map(([,f,d,low,calc])=>{ const v=f(r.x), b=f(x), ok=v!=null&&v!==''&&!Number.isNaN(v), e=d&&ok&&b!=null&&!on&&Math.abs(v-b)>=.005?v-b:0; return `<td class="r">${ok?(calc?'\u2248 ':'')+itNum(v):'<small>\u2013</small>'}${e?`<i class="${(low?e<0:e>0)?'s-ok':'s-bad'}">${hgNum(e,1)}</i>`:''}</td>`; }).join('')}</tr>`; };
  $('#hgT').innerHTML=(none?`<tr data-hgc="" tabindex="0" class="${s.cur?'':'on'}"><td class="p">${loPicOf('')}</td><td class="s-m" colspan="${C.length+2}">Empty</td></tr>`:'')+(R.map(row).join('')||'<tr><td colspan="12"><div class="s-empty">Nothing Found</div></td></tr>');
}
function hgPut(c){ const D=loD(), L=loKnown(LO.cur), h=hgHost(D,L); if(!h.s) return; const I=hgInto(h); if(I.every(s=>s.cur===c)) return; HG.was={id:LO.cur.id,items:LO.cur.items}; LO.cur={...loPut(D,L,I,c),of:LO.cur.of}; LO.sure=false; loSave(); loDraw(); const n=document.querySelector(`#hgT [data-hgc="${CSS.escape(c)}"]`); if(n) n.focus({preventScroll:true}); }
async function hgVersion(v){ HG.altErr=''; if(v&&!HG.alt){ try{ HG.alt=itRead(await fetch('/api/specs?v=ptu').then(r=>r.ok?r.json():Promise.reject())); }catch(e){ LO.err='The other version could not be loaded.'; loDraw(); return; } } HG.v=v; HG.hover=null; loDraw(); }
// ---- share codes
function hgBox(title,body){ hgShut(); const o=document.createElement('div'); o.className='hg-o'; o.innerHTML=`<div class="hg-m" role="dialog" aria-modal="true" aria-label="${title}">${secBox(title,'',body)}</div>`; HG.box=o; HG.back=document.activeElement; o.onclick=e=>{ if(e.target===o) hgShut(); }; o.onkeydown=e=>{ if(e.key==='Escape'){ e.stopPropagation(); hgShut(); } else if(e.key==='Tab'){ const F=[...o.querySelectorAll('button:not(:disabled),textarea')], i=F.indexOf(document.activeElement); if(e.shiftKey?i<=0:i===F.length-1){ e.preventDefault(); F[e.shiftKey?F.length-1:0].focus(); } } }; $('#content .s-page').append(o); return o; }
function hgShut(){ if(HG.box){ HG.box.remove(); HG.box=null; if(HG.back&&HG.back.isConnected) HG.back.focus({preventScroll:true}); } }
const hgFacts=(L,out)=>{ const n=(out||[]).length, S=L.kind==='ship'; return `${S?`<div class="im">${loShipPic(L,{now:1})}</div>`:''}<div class="it-f"><span>Name</span><b>${esc(L.name)}</b>${S?`<span>Ship</span><b>${esc(IT.d.by[L.of].n)}</b><span>Changed Parts</span><b>${Object.keys(L.items).length}</b><span>Paint</span><b>${esc(loPaintName(L))}</b>`:`<span>Items</span><b>${Object.keys(L.items).length}</b>`}${L.game?`<span>Game Version</span><b>${esc(loVer(L.game))}</b>`:''}${n?`<span>Not in Your Catalog</span><b class="s-bad">${n}</b>`:''}</div>`; };
async function hgShare(){ const L=loKnown(LO.cur); if(!L) return; if(L.kind==='ship') await loPaintOf(L.of); const g={...L,id:LO.cur.id,changed:1,game:L.game||IT.d.version}, r=await loPost({do:'code',loadout:g}); if(!r.ok){ LO.err=r.error||'No code.'; loDraw(); return; }
  const o=hgBox('Share This Loadout',`<textarea readonly aria-label="Code">${esc(r.code)}</textarea>${hgFacts(g)}<div class="rt"><button type="button" class="s-btn p" id="hgCopy">Copy Code</button><button type="button" class="s-btn" data-lo="shut">Close</button></div>`), b=o.querySelector('#hgCopy'); o.querySelector('textarea').onfocus=e=>e.target.select(); b.onclick=()=>copyText(r.code,ok=>{ b.textContent=ok?'Copied':'Not Copied'; setTimeout(()=>{ b.textContent='Copy Code'; },2200); }); b.focus(); }
function hgLoad(){ const o=hgBox('Load a Code','<textarea aria-label="Code" id="hgIn" spellcheck="false" maxlength="12000" placeholder="CSR1-"></textarea><div id="hgGot"></div><div class="rt"><button type="button" class="s-btn p" data-lo="keep" disabled>Save Loadout</button><button type="button" class="s-btn" data-lo="match" disabled>Compare With Mine</button><button type="button" class="s-btn" data-lo="shut">Close</button></div>'), t=o.querySelector('#hgIn'); let n=0; HG.got=null; const set=(h,ok)=>{ o.querySelector('#hgGot').innerHTML=h; o.querySelector('[data-lo="keep"]').disabled=!ok; const m=o.querySelector('[data-lo="match"]'); m.disabled=!ok; m.hidden=!(LO.view==='one'&&LO.cur); };
  set('',false); t.oninput=()=>{ const run=++n; HG.got=null; if(!t.value.trim()){ set('',false); return; } setTimeout(async()=>{ if(run!==n) return; const r=await loPost({do:'read',text:t.value}); if(run!==n||!o.isConnected) return; if(!r.ok){ set(`<div class="s-bad" role="alert" style="margin-bottom:.7rem">${esc(r.error||'This code could not be read.')}</div>`,false); return; } const L=r.loadout; if(L.kind==='ship'){ const c=itCls(L.of); if(!c||!IT.d.ships[c]){ set('<div class="s-bad" role="alert" style="margin-bottom:.7rem">This ship is not in your Catalog.</div>',false); return; } await loPaintOf(L.of); if(run!==n) return; } HG.got=L; set(hgFacts(L,r.out),true); const m=o.querySelector('[data-lo="match"]'); m.disabled=!LO.cur||LO.cur.kind!==L.kind; },150); }; t.focus(); }
const hgId=()=>Date.now().toString(36)+Math.random().toString(36).slice(2,8);
document.addEventListener('click',e=>{ const t=k=>e.target.closest(`[data-${k}]`); let b;
  if(b=t('hg')){ const p=b.dataset.hg; if(!p||HG.pick===p){ HG.pick=''; } else { HG.pick=p; const n=+b.dataset.hgn||1; HG.who=n>1?'tag':''; const h=p==='paint'?null:hgHost(loD(),loKnown(LO.cur)); if(h&&h.s&&h.s.shut&&h.t.m.length) HG.pick=h.t.m[0].id; if(h&&h.s&&n>1&&loAlike(h.S,h.s).length===n) HG.who='all'; } Object.assign(HG,{sort:0,up:null}); LO.q=''; loDraw(); const f=p&&document.querySelector(`.hg-p[data-hg="${CSS.escape(p)}"]`); if(f) f.focus({preventScroll:true}); }
  else if(b=t('hgs')){ HG.pick=b.dataset.hgs; if(HG.who==='all'){ const h=hgHost(loD(),loKnown(LO.cur)); if(loAlike(h.S,h.s).length<2) HG.who=''; } Object.assign(HG,{sort:0,up:null}); LO.q=''; loDraw(); }
  else if(b=t('hgo')){ const i=+b.dataset.hgo, h=hgHost(loD(),loKnown(LO.cur)), c=loCols(h.s.kind)[i]; HG.up=HG.sort===i&&HG.up!=null?!HG.up:i<0||!!(c&&c[3]); if(HG.sort===i&&b.closest('th').getAttribute('aria-sort')) HG.up=b.closest('th').getAttribute('aria-sort')!=='ascending'; HG.sort=i; hgRows(loD(),loKnown(LO.cur),h); const n=$(`[data-hgo="${i}"]`); if(n) n.focus({preventScroll:true}); }
  else if(b=t('hgc')) hgPut(b.dataset.hgc);
  else if(b=t('hgp')){ const k=b.dataset.hgp, L=LO.cur, look={...(L.look||{})}, n=(HG.paints[loKnown(L).of]||{}).look; if(k===n) delete look.paint; else look.paint=k; LO.cur={...L,look}; loSave(); loDraw(); const f=document.querySelector(`[data-hgp="${CSS.escape(k)}"]`); if(f) f.focus({preventScroll:true}); }
  else if(b=t('hgv')) hgVersion(b.dataset.hgv);
  else if((b=t('lo'))&&['share','load','shut','keep','match'].includes(b.dataset.lo)){ const a=b.dataset.lo; if(a==='share') hgShare(); else if(a==='load') hgLoad(); else if(a==='shut') hgShut();
    else if(HG.got){ const L={...HG.got,id:hgId(),name:loName(HG.got.name)}; hgShut(); if(a==='keep'){ const go=()=>{ LO.cur=L; const g=L.game; loShow(); loSave(); LO.cur.game=g||LO.cur.game; loDraw(); }; loNow().then(go); } else { LO.extra=L; loNow().then(()=>{ LO.cmp=[LO.cur.id,L.id]; if(!LO.list.some(x=>x.id===LO.cur.id)) LO.list=[LO.cur,...LO.list]; LO.view='cmp'; loDraw(); }); } } }
});
document.addEventListener('keydown',e=>{ if(section!=='loadouts'||HG.box) return; if((e.key==='Enter'||e.key===' ')&&e.target.matches&&e.target.matches('tr[data-hgc]')){ e.preventDefault(); hgPut(e.target.dataset.hgc); } else if(e.key==='ArrowDown'||e.key==='ArrowUp'){ const r=e.target.closest&&e.target.closest('tr[data-hgc]'), n=r&&(e.key==='ArrowDown'?r.nextElementSibling:r.previousElementSibling); if(n){ e.preventDefault(); n.focus(); } } else if(e.key==='Escape'&&HG.pick&&!e.defaultPrevented&&LO.view==='one'){ HG.pick=''; loDraw(); } });
addEventListener('resize',()=>{ if($('.hg-s')) requestAnimationFrame(hgLines); });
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
    else if(a==='cmp'||a==='nocmp'){ LO.cmp=a==='cmp'?[]:null; loDraw(); } else if(a==='stock') { HG.was={id:LO.cur.id,items:LO.cur.items}; const look={...(LO.cur.look||{})}; delete look.paint; change({...LO.cur,items:{},look}); }
    else if(a==='copy'){ loNow().then(()=>{ LO.cur={...LO.cur,id:Date.now().toString(36)+Math.random().toString(36).slice(2,8),name:loName(LO.cur.name)}; loSave(); loDraw(); }); }
    else if(a==='sure'){ LO.sure=true; loDraw(); const n=$('[data-lo="gone"]'); if(n) n.focus(); } else if(a==='gone'){ clearTimeout(LO.t); LO.t=0; const id=LO.cur.id; loPost({do:'remove',id}).then(r=>{ if(!r.ok){ LO.err=r.error; loDraw(); return; } LO.list=LO.list.filter(x=>x.id!==id); Object.assign(LO,{view:'',cur:null,sure:false,err:''}); loDraw(); }); } }
});
addEventListener('pagehide',()=>{ if(LO.t){ clearTimeout(LO.t); LO.t=0; navigator.sendBeacon('/api/loadouts',new Blob([JSON.stringify({do:'save',loadout:LO.cur})],{type:'application/json'})); } });
"""


def script():
    return LOADOUTS_MODEL_JS + LOADOUTS_JS
