"""Where to Mine in CSR: the places for everything still open in To Gather. Opened from there and from a recipe.

For other pages: minePlaces(material) gives its places, best first, mineBtn(blueprint row) a button that opens this page on its recipe.
The data is sc_ores.json (tools/build_mining.py). MINE_MODEL_JS is plain and tested with node."""
import json

import sc_mining

MINE_CSS = r"""
.s-mine{box-sizing:border-box;height:max(100vh,44rem)}.s-mine:has(.n4,.n5,.n6,.n7,.n8,.n9){height:auto}.s-m3{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:.9rem;flex:none}.s-m3.n1{grid-template-columns:minmax(0,34rem)}.s-m3.n2{grid-template-columns:repeat(2,minmax(0,1fr))}.s-m3 .s-bd{display:flex;flex-direction:column}
.s-mtop{position:relative;height:11.4rem;flex:none;margin:.3rem 0 .75rem;border-radius:.4rem;background:var(--wellbg);box-shadow:var(--well);overflow:hidden}.s-mglobe{position:absolute;inset:.5rem;pointer-events:none}.s-mglobe canvas,.s-mtop>canvas{position:absolute;inset:0;width:100%;height:100%}
#mineErr:empty{display:none}.s-mno{position:absolute;z-index:2;left:.8rem;top:.7rem;width:1.75rem;height:1.75rem;border-radius:50%;display:flex;align-items:center;justify-content:center;background:var(--go);color:var(--on);font-weight:var(--w-strong)}
.s-mnm{font-size:1.6rem;line-height:1.2;font-weight:var(--w-strong)}.s-mh,.s-mr{display:grid;grid-template-columns:minmax(0,1fr) 5.4rem 5.7rem 4.2rem;gap:.5rem;align-items:center}.s-mh{margin-top:.5rem;height:1.7rem;color:var(--lb);font-size:.82rem}.s-mh>*+*,.s-mr>*+*{text-align:right;white-space:nowrap}
.s-mr{min-height:2.35rem;border-top:1px solid var(--cut);box-shadow:inset 0 1px 0 var(--hi2);font-variant-numeric:tabular-nums}.s-mr small{display:block;color:var(--lb);font-size:.8rem;line-height:1.1}.s-mf{display:flex;justify-content:space-between;align-items:center;gap:.6rem;margin-top:auto;padding-top:.75rem;min-height:2.4rem}
.s-mo{display:grid;grid-template-columns:11rem 15rem minmax(0,1fr) auto 7.4rem;gap:1rem;min-height:2.7rem;align-items:center}.s-mtag{display:inline-block;padding:.14rem .5rem;margin-right:.3rem;border-radius:.25rem;background:var(--btn);box-shadow:var(--btns);font-size:.88rem;white-space:nowrap}
.s-m2{display:grid;grid-template-columns:21rem minmax(0,1fr);gap:.9rem;flex:1;min-height:0}.s-m2>*{min-height:0}.s-m2>div{display:flex;flex-direction:column;gap:.9rem;min-width:0}.s-mm{grid-template-columns:minmax(0,1fr) auto;min-height:3.1rem;width:100%;box-sizing:border-box;padding:.15rem .7rem}
.s-mhero .s-bd{display:grid;grid-template-columns:18rem minmax(0,1fr);gap:1.5rem;align-items:center}.s-mhero .s-mtop{height:12rem;margin:.3rem 0}.s-mfac{display:flex;flex-wrap:wrap;gap:.6rem 1.8rem;margin-top:.9rem;white-space:nowrap}.s-mfac span{display:block;color:var(--lb);font-size:.86rem}.s-mfac b{font-size:1.12rem}
.s-mt{display:grid;grid-template-columns:minmax(0,1.1fr) .5fr 1.1fr 3.4rem 5.4rem minmax(0,1.25fr);gap:1rem;align-items:center;min-height:2.7rem;width:100%;box-sizing:border-box}.s-mt.h{min-height:1.9rem;color:var(--lb);font-size:.86rem}.s-mscroll{overflow:hidden auto;flex:1;min-height:0;margin:0 -.6rem;padding:0 .6rem}.s-mine .s-sec.fl{flex:1 1 9rem;min-height:9rem}.s-mine .s-sec.fl .s-bd{display:flex;flex-direction:column;min-height:0}
@media(max-width:1100px){.s-mine{height:auto}.s-m3,.s-m3.n2{grid-template-columns:minmax(0,1fr)}.s-m2,.s-mhero .s-bd{grid-template-columns:minmax(0,1fr)}.s-mo{grid-template-columns:minmax(0,1fr) auto}.s-mo>:nth-child(2){text-align:right}.s-mo>:nth-child(4){display:none}.s-mo>:nth-child(5){justify-self:end}.s-mt{grid-template-columns:minmax(0,1fr) 3.4rem 4.6rem}.s-mt>:nth-child(2),.s-mt>:nth-child(3),.s-mt>:nth-child(6){display:none}.s-mscroll{overflow:visible}}
"""

MINE_MODEL_JS = r"""
const MINE_AS={'Pressurized Ice':'Ice'}, MINE_OVER={stanton2:'Crusader',stanton3:'ArcCorp',pyro5:'Pyro V'}, MINE_SYS={stanton:'Stanton',pyro:'Pyro',nyx:'Nyx'};
// the places of a material, best first: [{c,n,s, k: ship, veh or hand, v: percent of the ship rocks or null, num: scanner, one rock, ref}]
function minePlacesIn(D,mat){
  const o=MINE_AS[mat]||mat, g=(D.gems||{})[o], L=[]; for(const [c,n,s,ship,veh,hand,ref] of D.places||[]){ if(o in ship) L.push({c,n,s,k:'ship',v:ship[o],num:(c==='nyx1'?D.nyx:D.ores)[o],ref}); else if(g&&(veh.includes(o)||hand.includes(o))) L.push({c,n,s,k:g[1],v:null,num:g[0],ref}); }
  return L.sort((a,b)=>(b.v==null?-1:b.v)-(a.v==null?-1:a.v)||(/-L\d$/.test(a.n)-/-L\d$/.test(b.n)));
}
function mineKind(D,c){
  const m=/^([a-z]+\d)([a-f])?(_l\d)?$/.exec(c); if(!m) return 'Asteroid Belt'; if(m[3]) return 'Asteroids'; if(!m[2]) return 'Planet';
  const p=(D.places||[]).find(q=>q[0]===m[1]); return 'Moon of '+(p?p[1]:MINE_OVER[m[1]]||'');
}
// the fewest places that have everything: [place code]. Then fewer systems, then the larger shares. Up to four by trying all, more by taking the best one each time
function mineStopsIn(D,mats){
  const of=mats.map(m=>minePlacesIn(D,m)), P={}; of.forEach((L,i)=>L.forEach(p=>{ const q=P[p.c]=P[p.c]||{c:p.c,s:p.s,m:0,v:{}}; q.m|=1<<i; q.v[i]=p.v==null?12:p.v; }));
  const A=Object.values(P), all=of.reduce((a,L,i)=>L.length?a|1<<i:a,0), n=mats.length; if(!all) return [];
  const score=S=>{ let v=0; for(let i=0;i<n;i++) if(all>>i&1) v+=Math.max(...S.map(p=>p.v[i]||0)); return v-1000*new Set(S.map(p=>p.s)).size; };
  // a place whose materials all come from another one with at least the same shares is never needed
  const C=A.filter(a=>!A.some(b=>b!==a&&b.s===a.s&&(a.m&b.m)===a.m&&Object.keys(a.v).every(i=>b.v[i]>=a.v[i])&&(b.m!==a.m||Object.keys(a.v).some(i=>b.v[i]>a.v[i])||b.c<a.c)));
  let best=null, top=-1e9; const go=(S,m,from,left)=>{ if(m===all){ const v=score(S); if(v>top){ top=v; best=S.slice(); } return; } if(!left) return; const need=31-Math.clz32((all&~m)&-(all&~m)); for(const p of C) if(p.m>>need&1){ S.push(p); go(S,m|p.m,0,left-1); S.pop(); } };
  for(let k=1;k<=4&&!best;k++) go([],0,0,k);
  if(!best){ best=[]; let m=0; while(m!==all){ const bits=x=>{ let c=0; for(;x;x&=x-1) c++; return c; }; const p=C.slice().sort((a,b)=>bits(b.m&~m)-bits(a.m&~m)||score([b])-score([a]))[0]; best.push(p); m|=p.m; } }
  const bits=x=>{ let c=0; for(;x;x&=x-1) c++; return c; }; return best.sort((a,b)=>bits(b.m)-bits(a.m)||(a.c<b.c?-1:1)).map(p=>p.c);
}
if(typeof module!=='undefined') module.exports={minePlacesIn,mineKind,mineStopsIn};
"""

MINE_JS = r"""
// ==== where to mine ====
const MW={view:'stop',mat:null,from:null,back:'next',maps:[]};      // from: a blueprint, its recipe instead of To Gather
const minePlaces=mat=>minePlacesIn(ORES,mat), mineHas=mat=>minePlaces(mat).length>0, mineOpen=()=>gatherOf().filter(t=>!t.on);
function mineRecipe(r){ const c=recipeOf(r), T={}; if(c) c[1].forEach(([m,v])=>{ const [n,piece]=RCP().m[m], t=T[n]=T[n]||{n,piece,v:0,f:[r]}; t.v=+(t.v+v).toFixed(4); }); return Object.values(T); }
const mineWant=()=>{ const r=MW.from&&bpRow(MW.from); return r?mineRecipe(r):mineOpen(); };
// for a recipe's head
const mineBtn=r=>mineRecipe(r).some(t=>mineHas(t.n))?`<button type="button" class="s-btn s-minego" data-mine="${attrEsc(r[0])}">Where to Mine</button>`:'';
let mineMemo=['',[]]; const mineStops=mats=>{ const k=mats.join('|'); if(mineMemo[0]!==k) mineMemo=[k,mineStopsIn(ORES,mats.slice(0,30))]; return mineMemo[1]; };
const minePl=c=>ORES.places.find(p=>p[0]===c), minePct=v=>v==null?'\u2014':v+'%', mineWhere=c=>`${mineKind(ORES,c)}, ${MINE_SYS[minePl(c)[2]]}`, mineNum=v=>fmt(v), mineAmt=t=>amtText(t.v,t.piece)+(t.piece&&(ORES.gems||{})[t.n]?' Gems':'');
const MINE_WITH={ship:'Mining Ship',veh:'Ground Vehicle',hand:'Mining Tool, by Hand'};
// the line under a material in To Gather: two places, those of the stops first
function mineShort(mat){ const L=minePlaces(mat); if(!L.length) return ''; const S=mineStops(mineOpen().map(t=>t.n)), F=[...L.filter(p=>S.includes(p.c)),...L.filter(p=>!S.includes(p.c))]; return F.slice(0,2).map(p=>p.n).join(', ')+(F.length>2?`, ${F.length-2} More`:''); }
// the button in To Gather's head
function mineHead(){ const L=mineOpen().map(t=>t.n), K=L.filter(mineHas); if(!K.length) return ''; const n=mineStops(L).length; return `<button type="button" class="s-btn p s-minego" data-mine="">${K.length===L.length&&K.length>1?`${plural(n,'Stop')} for All ${L.length}`:'Where to Mine'}</button>`; }
// a body turns up on the real globe, a belt or a Lagrange point as rocks
function mineBelt(cv,seed){
  const b=cv.parentNode, D=Math.min(2,devicePixelRatio||1), W=cv.width=Math.round(b.clientWidth*D), H=cv.height=Math.round(b.clientHeight*D), g=cv.getContext('2d'); let s=seed; const rn=()=>(s=(s*16807)%2147483647)/2147483647, L=[]; for(let i=0;i<190;i++) L.push([rn(),rn()*W*1.1-W*.05,rn()]); L.sort((a,b)=>a[0]-b[0]);
  for(const [d,x,q] of L){ const y=H*(.86-.62*x/W)+(q-.5)*H*(.35+.6*d), z=H*(.006+Math.pow(d,5)*.17), a=.25+.75*d, gr=g.createLinearGradient(x-z,y-z,x+z,y+z); gr.addColorStop(0,`rgba(196,206,216,${a})`); gr.addColorStop(.55,`rgba(96,106,117,${a})`); gr.addColorStop(1,`rgba(28,33,39,${a})`); g.fillStyle=gr; g.beginPath(); for(let i=0;i<9;i++){ const t=i/9*6.283+q*6, r=z*(.68+.38*rn()); g[i?'lineTo':'moveTo'](x+Math.cos(t)*r*1.15,y+Math.sin(t)*r*.85); } g.closePath(); g.fill(); }
}
const minePic=(c,n)=>`<div class="s-mtop" data-mpic="${c}">${n?`<i class="s-mno" style="font-style:normal">${n}</i>`:''}</div>`;
function minePics(){
  MW.maps.forEach(m=>m.end()); MW.maps=[]; $$1('[data-mpic]').forEach((e,k)=>{ const c=e.dataset.mpic, n=minePl(c)[1]; if(/^(Planet|Moon)/.test(mineKind(ORES,c))){ if(PIC_OFF||location.protocol==='file:') return; const box=document.createElement('div'); box.className='s-mglobe'; e.append(box);
      plcLoad(()=>{ if(!box.isConnected) return; const b=PLC.b.findIndex(q=>q[0]===n); if(b>=0) MW.maps.push(mapNew(box,{body:b,view:{z:1,la:14,lo:40*k,t:null},ids:()=>[],sel:()=>null,spots:()=>[],pick:()=>{},you:()=>null})); const cv=box.querySelector('canvas'); if(cv) cv.tabIndex=-1; box.setAttribute('aria-hidden','true'); }); }
    else { const cv=document.createElement('canvas'); e.append(cv); mineBelt(cv,11+[...c].reduce((a,x)=>a*7+x.charCodeAt(0)&65535,1)); } });
}
// the row of the plan's place list for a stop: a station or a point, a whole planet has none
const MINE_ROW={nyx_glaciemring:'Transit Point Glaciem Alpha'}, mineRow=c=>{ const n=MINE_ROW[c]||(/_l\d$/.test(c)?minePl(c)[1].replace('-L',' L'):null); return n&&PLC?PLC.p.findIndex(p=>p[0]===n&&p[1]<0):-1; };
function mineGo(c,btn){
  const err=t=>{ const e=$('#mineErr'); if(e) e.textContent=t||''; }; plcLoad(()=>{ const i=mineRow(c); if(i>=0){ plnDo({do:'add',i}).then(t=>{ err(t); if(!t){ btn.textContent='In the Plan'; btn.disabled=true; } }); return; }
    const b=PLC.b.findIndex(q=>q[0]===minePl(c)[1]), j=b>=0?placesBest(i=>plcP(i)[1]===b):-1; if(j>=0) openPlace(j); });
}
const mineCan=c=>location.protocol==='file:'?'':/_l\d$/.test(c)||MINE_ROW[c]?'Add to Plan':/^(Planet|Moon)/.test(mineKind(ORES,c))?'Show on Map':'';
function secMine(){
  const T=mineWant(), from=MW.from&&bpRow(MW.from), seg=`<div class="s-seg">${[['stop','By Stop'],['mat','By Material']].map(([k,t])=>`<button type="button" class="${MW.view===k?'on':''}" data-mview="${k}" aria-pressed="${MW.view===k}">${t}</button>`).join('')}</div>`;
  const none=T.filter(t=>!mineHas(t.n));
  $('#content').innerHTML=`<div class="s-page s-mine">${pageHead({back:backLink(SECTIONS[MW.back].title,'data-mback'),h:'Where to Mine',rt:`<span class="s-m" style="margin-right:1rem">${!T.length?'':from?`${esc(from[1])}, ${plural(T.length,'Material')}`:plural(T.length,'Material')+' Missing'}</span>${seg}`})}${!T.length?`<div class="s-plate" style="flex:1;display:flex"><div class="s-empty" style="gap:1rem">${gatherOf().length?'Everything Is Ticked Off':`Track a Blueprint to See Its Materials${goLink('blueprints','Blueprints','s-btn p')}`}</div></div>`:MW.view==='mat'||!T.some(t=>mineHas(t.n))?mineByMat(T):mineByStop(T,none)}</div>`; minePics();
}
function mineByStop(T,none){
  const S=mineStops(T.map(t=>t.n)), at=c=>T.map(t=>[t,minePlaces(t.n).find(p=>p.c===c)]).filter(x=>x[1]), kn=T.length-none.length;
  const cards=S.map((c,i)=>`<section class="s-sec" style="min-width:0"><div class="s-bd">${minePic(c,i+1)}<div class="s-mnm s-cutoff">${esc(minePl(c)[1])}</div><div class="s-m">${esc(mineWhere(c))}</div><div class="s-mh"><span>Mine Here</span><span>You Need</span><span>Of the Rocks</span><span>Scanner</span></div>${at(c).map(([t,p])=>`<div class="s-mr"><span class="s-cutoff"><b>${esc(t.n)}</b>${p.k!=='ship'?`<small>${MINE_WITH[p.k]}</small>`:''}</span><span>${mineAmt(t)}</span><span>${minePct(p.v)}</span><b>${mineNum(p.num)}</b></div>`).join('')}<div class="s-mf"><span class="s-cutoff">${at(c).some(x=>x[1].k==='ship')&&minePl(c)[6]?`<span class="s-m">Refinery</span>&nbsp; ${esc(minePl(c)[6])}`:''}</span>${mineCan(c)?`<button type="button" class="s-btn" data-mgo="${c}">${mineCan(c)}</button>`:''}</div></div></section>`).join('');
  const other=ORES.places.map(p=>[p[0],at(p[0])]).filter(([c,L])=>L.length&&!S.includes(c)).sort((a,b)=>b[1].length-a[1].length||b[1].reduce((s,x)=>s+(x[1].v||0),0)-a[1].reduce((s,x)=>s+(x[1].v||0),0));
  return `<div class="s-m3 n${S.length}">${cards}</div><div class="s-err" id="mineErr" role="alert" style="flex:none"></div>`+(none.length?`<div class="s-m" style="flex:none">No Place Known: ${none.map(t=>esc(t.n)).join(', ')}</div>`:'')+
    secBox('Same Materials, Other Places',`${fmt(other.length)} Places`,`<div class="s-mscroll">${other.map(([c,L])=>`<div class="s-row s-mo"><b class="s-cutoff">${esc(minePl(c)[1])}</b><span class="s-m s-cutoff">${esc(mineWhere(c))}</span><span class="s-cutoff">${L.map(([t,p])=>`<span class="s-mtag">${esc(t.n)}${p.v==null?'':' '+p.v+'%'}</span>`).join('')}</span><span class="s-m">${L.length} of ${kn}</span>${mineCan(c)?`<button type="button" class="s-btn s" data-mgo="${c}">${mineCan(c)}</button>`:'<span></span>'}</div>`).join('')||'<div class="s-empty">None</div>'}</div>`,'','fl');
}
function mineByMat(A){
  const K=A.filter(t=>mineHas(t.n)), t=K.find(x=>x.n===MW.mat)||K[0], none=A.filter(x=>!mineHas(x.n)); if(!t) return `<div class="s-plate" style="flex:1;display:flex"><div class="s-empty">No Place Known: ${none.map(x=>esc(x.n)).join(', ')}</div></div>`; MW.mat=t.n;
  const L=minePlaces(t.n), also=p=>A.filter(x=>x!==t&&minePlaces(x.n).some(q=>q.c===p.c)).map(x=>x.n), R=L.map(p=>[p,also(p)]).sort((a,b)=>(b[0].v||0)-(a[0].v||0)||b[1].length-a[1].length), p=R[0][0];
  const facts=[['Mine With',MINE_WITH[p.k]],...(p.v==null?[]:[['Of the Rocks',p.v+'%']]),['Scanner, 1 Rock',mineNum(p.num)],...[2,3].map(n=>[n+' Rocks',mineNum(p.num*n)]),...(p.k==='ship'&&p.ref?[['Refinery',esc(p.ref)]]:[])];
  return `<div class="s-m2">${secBox(MW.from?'Materials':'Missing','You Need',`<div class="s-mscroll">${A.map(x=>{ const ok=mineHas(x.n); return `<button type="button" class="s-row s-mm ${x===t?'s-sel':''}" ${ok?`data-mmat="${attrEsc(x.n)}" aria-pressed="${x===t}"`:'disabled'}><span class="s-gn"><b class="s-cutoff">${esc(x.n)}</b><small class="s-cutoff">${!ok?'No Place Known':x.f.length>1?`${x.f.length} Blueprints`:esc(x.f[0][1])}</small></span><b class="s-n">${mineAmt(x)}</b></button>`; }).join('')}</div>`,'','fl')}
    <div><section class="s-sec s-mhero" style="flex:none"><div class="s-bd">${minePic(p.c)}<div style="min-width:0"><div class="s-m">Best Place for ${esc(t.n)}</div><div class="s-cutoff" style="font-size:2.2rem;line-height:1.2;font-weight:var(--w-strong)">${esc(p.n)}</div><div class="s-m">${esc(mineWhere(p.c))}</div><div class="s-mfac">${facts.map(([a,b])=>`<div><span>${a}</span><b>${b}</b></div>`).join('')}</div></div></div></section>
    ${secBox(`Places With ${esc(t.n)}`,fmt(L.length),`<div class="s-mt h"><span>Place</span><span>System</span><span>Of the Rocks</span><span></span><span class="s-r">Scanner</span><span>You Also Need</span></div><div class="s-mscroll">${R.map(([q,a])=>`<div class="s-row s-mt"><b class="s-cutoff">${esc(q.n)}</b><span class="s-m">${MINE_SYS[q.s]}</span>${q.v==null?'<span class="s-m">Not Known</span>':scaleBar(q.v,50)}<span class="s-r">${q.v==null?'':q.v+'%'}</span><b class="s-r">${mineNum(q.num)}</b><span class="s-cutoff" title="${attrEsc(a.join(', '))}">${a.length?esc(a.join(', ')):'<span class="s-m">None</span>'}</span></div>`).join('')}</div>`,'','fl')}</div></div>`;
}
document.addEventListener('click',e=>{ const t=k=>e.target.closest(`[data-${k}]`); let b;
  if(t('mback')) gotoSec(MW.back);
  else if(b=t('mine')){ e.preventDefault(); e.stopPropagation(); if(section!=='mine') MW.back=section==='blueprints'?'blueprints':'next'; MW.from=b.dataset.mine||null; MW.mat=null; MW.view='stop'; gotoSec('mine'); }
  else if(b=t('mview')){ MW.view=b.dataset.mview; secMine(); const n=$(`[data-mview="${MW.view}"]`); if(n) n.focus({preventScroll:true}); }
  else if(b=t('mmat')){ const y=$('.s-mscroll'), top=y?y.scrollTop:0; MW.mat=b.dataset.mmat; secMine(); $('.s-mscroll').scrollTop=top; const n=$(`[data-mmat="${CSS.escape(MW.mat)}"]`); if(n) n.focus({preventScroll:true}); }
  else if(b=t('mgo')) mineGo(b.dataset.mgo,b); });
"""


def script():
    return "const ORES=" + json.dumps(sc_mining.file(), ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/") + ";\n" + MINE_MODEL_JS + MINE_JS
