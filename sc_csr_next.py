"""CSR's What's Next: the way to one tracked blueprint in five steps, from the standing to crafting it. Styling and script on top of
sc_csr_pages.py (accepted missions, materials), sc_csr_bp.py (contracts of a blueprint) and sc_csr_mine.py (Where to Mine).

What a step rests on: the standing is the counted or entered rep, the contract the accepted missions of the log, the blueprint what you own,
the materials the ticks of To Gather. The log never says that something was crafted, that is a button. It takes the blueprint off
the list and can be undone while the page stays on it."""

NEXT_CSS = r"""
.s-nx .s-rail{flex:none}.s-nxt{display:grid;grid-template-columns:23rem minmax(0,1fr);gap:var(--gp,.75rem);flex:none}
.s-nxp{display:flex;flex-direction:column;padding:.8rem var(--in,1rem) .9rem}.s-nxp .nm{font-size:1.9rem;line-height:1.1;font-weight:var(--w-text)}.s-nxp .nm.long{font-size:1.4rem}.s-nxp .s-slot{flex:1;min-height:12rem;margin:.7rem 0}.s-nxp .ft{display:flex;justify-content:space-between;align-items:center;gap:.6rem}.s-nxp .ft>b{font-size:1.1rem;white-space:nowrap}.s-nxp .ft>span{display:flex;gap:.5rem}
.s-nxs{padding:.15rem var(--in,1rem);min-height:25.2rem;box-sizing:border-box;display:flex;flex-direction:column}
.s-nstep{flex:1 1 auto;align-content:center;display:grid;grid-template-columns:2.1rem minmax(0,1fr) auto;gap:.25rem 1rem;align-items:center;padding:.32rem 0;border-top:1px solid var(--l2,var(--rule));min-height:3.2rem;box-sizing:border-box}.s-nstep:first-child{border:0}
.s-nstep h3{margin:0;font-size:.84rem;font-weight:var(--w-text);color:var(--lb);line-height:1.25}.s-nstep b.t{display:block;font-size:1.12rem;line-height:1.2}.s-nstep.s-now b.t{font-size:1.32rem}.s-nstep.s-done b.t{font-size:1rem;color:var(--lb)}.s-nstep p{margin:0;font-size:.9rem;line-height:1.3;color:var(--lb)}.s-nstep p b{color:var(--tx)}
.s-nstep .s-disc svg{width:.8rem;height:.8rem}.s-nstep .bt{display:flex;gap:.5rem}.s-nstep .bt .s-btn.s-btn{min-width:8.8rem;margin:0}
.s-nhave{grid-column:2/-1;color:var(--lb);font-size:.84rem;margin-top:.15rem}.s-nmat{grid-column:2/-1;display:grid;grid-template-columns:repeat(auto-fill,minmax(14.5rem,1fr));gap:0 1.8rem}.s-nmat button{all:unset;box-sizing:border-box;cursor:pointer;display:grid;grid-template-columns:1.2rem minmax(0,1fr) auto;gap:.6rem;align-items:center;min-height:2.2rem}.s-nmat button:hover b{color:var(--tx)}.s-nmat button:focus-visible{outline:2px solid var(--tx)}
.s-nxe{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:.8rem 2rem;align-items:center;padding:1rem var(--in,1rem);flex:none}.s-nxe>b{font-size:1.9rem;line-height:1.1;font-weight:var(--w-text)}.s-nxe .s-find{width:24rem}.s-nxe .s-kinds{grid-column:1/-1;margin:0}.s-nxe .s-kinds small{text-align:left}
.s-nxo{display:grid;grid-template-columns:repeat(7,minmax(0,1fr));gap:.7rem}
@media(max-width:900px){.s-nxt,.s-nxe{grid-template-columns:minmax(0,1fr)}.s-nxe .s-find{width:auto}.s-nxs{min-height:0}.s-nstep{grid-template-columns:2.1rem minmax(0,1fr)}.s-nstep .bt{grid-column:2;margin:.25rem 0}.s-nxe .s-kinds.s-kinds{grid-template-columns:repeat(2,minmax(0,1fr))!important}.s-nxo{grid-template-columns:repeat(3,minmax(0,1fr))}.s-nx .s-misg{grid-template-columns:minmax(0,1fr)!important}}
"""

NEXT_JS = r"""
// ==== what's next ====
// key: the blueprint in front. was: what was tracked before Crafted, for Undo
const NX={key:null,acc:'',was:null};
const nxStore=v=>{ try{ if(v===undefined) return sessionStorage.getItem('csr_next_'+ownKey()); sessionStorage.setItem('csr_next_'+ownKey(),v); }catch(e){} return null; };
function nxFront(k){ NX.key=k; NX.acc=ownKey(); NX.was=null; nxStore(k); }
const nxTracked=()=>bpTodo().map(x=>x[0]).concat(bpPins().map(bpRow).filter(r=>r&&bpHas(r)));
// the one you chose, else the tracked one with the fewest runs, else one you own and want to craft
function nxLead(){
  const T=nxTracked(), at=k=>T.find(r=>r[0]===k); if(NX.acc!==ownKey()){ NX.key=nxStore(); NX.acc=ownKey(); NX.was=null; }
  return at(NX.key)||T.find(r=>['open','rep'].includes(bpAt(r)))||T.find(r=>bpAt(r)==='own')||T[0]||null;
}
// where the game lists a contract, as far as the game's files say
const nxWhere=(i,sys,who)=>{ const c=(mrow(i)[MR.MORE]||{}).cat; return [c&&`mobiGlas, Contracts, ${esc(c)}`,bpSys(sys||[]),who&&esc(who)].filter(Boolean).join(', '); };
// the contract of this blueprint that is accepted now: by the log's class, a contract without one by its title
function nxAccepted(r,C){
  const L=(MISN&&MISN.acc)||[], ids=bpIds(r), i=L.map(([row,t])=>row!=null?(ids.includes(row)?row:null):ids.find(x=>mrow(x)[MR.TITLE]===t)).find(x=>x!=null); if(i==null) return null;
  return C.find(c=>c.i===i)||C.find(c=>c.t===mrow(i)[MR.TITLE])||null;
}
function nxPlan(r){
  const at=bpAt(r), own=at==='own', C=bpWays(r), acc=nxAccepted(r,C), c=acc||C[0], S=[], gone=!own&&(at==='off'||at==='none')&&!acc, R=mineRecipe(r), G=Object.fromEntries(gatherOf().map(t=>[t.n,t.on])), crafted=!!NX.was&&NX.key===r[0], left=R.filter(t=>!G[t.n]&&!crafted), key=attrEsc(r[0]);
  const btn=(a,t)=>`<button type="button" class="s-btn" ${a}>${t}</button>`, way=c?`data-way="${c.i}" data-waykey="${key}"`:'';
  if(gone) S.push({ok:false,h:'Contract',t:at==='off'?OFF_NOW:'No Known Contract',m:c?`${esc(c.t)}, ${esc(c.f)}`:'',b:c?btn(way,'Contract&ensp;\u203a'):''});
  else if(c||!own){
    const ups=own||acc?[]:c.G.filter(x=>x[3]), g=c.G[0], line=x=>{ const u=repOf(x[0]).runs[0]; return `<b>${fmt(x[3])}</b> Rep to Go${u?`, <b>${plural(Math.ceil(x[3]/u[1]),'Run')}</b> of <b>${esc(mrow(u[0])[MR.TITLE])}</b>, ${nxWhere(u[0],mrow(u[0])[MR.SYS])}`:''}`; };
    const word=x=>`${esc(x[1])}, ${esc(facShort(x[0]))}`;
    if(g) S.push({ok:!ups.length,h:'Standing',t:(ups.length?ups:c.G).map(word).join(' and '),m:ups.map(line).join('<br>'),b:ups.length?btn(`data-fac="${attrEsc(ups[0][0])}"`,'Reputation'):''});
    S.push({ok:own||!!acc,game:1,h:'Accept the Contract',t:esc(c.t),m:nxWhere(c.i,c.sys,c.f),b:btn(way,`${C.length>1?`All ${C.length} Contracts`:'Contract'}&ensp;\u203a`)});
    const n=c.miss.length, ch=((r[7]||[]).find(x=>x[0]===c.i)||[0,1])[1]||1;
    S.push({ok:own,h:'Get the Blueprint',t:own?bpStatus(r,1)[1]:`${plural(Math.max(1,Math.ceil((n+1)/2/ch)),'Run')} on Average`,m:'',b:own||!SECTIONS.plan?'':btn(`data-planfor="${c.i}"`,'Mission Plan')});
  } else S.push({ok:true,h:'Get the Blueprint',t:bpStatus(r,1)[1]});
  if(R.length) S.push({ok:!left.length,h:'Gather Materials',t:left.length?`${R.length-left.length} of ${R.length}`:'All Gathered',has:1,b:crafted?'':mineBtn(r),
    x:crafted?'':`<small class="s-nhave">Have It</small><div class="s-nmat">${R.map(t=>`<button type="button" class="${G[t.n]?'s-got':''}" data-gat="${attrEsc(t.n)}" aria-pressed="${!!G[t.n]}">${gatBox(G[t.n])}<span class="s-gn"><b class="s-cutoff">${esc(t.n)}</b><small class="s-cutoff">${esc(mineShort(t.n))||'&nbsp;'}</small></span><b class="s-n">${mineAmt(t)}</b></button>`).join('')}</div>`});
  const sec=recipeOf(r), next=crafted&&nxTracked()[0];
  S.push({ok:crafted,h:'Craft It',t:crafted?'Crafted':'Item Fabricator',m:!crafted&&sec?`Craft Time ${craftText(sec[0])}`:'',
    b:crafted?`<button type="button" class="s-btn" data-uncraft>Undo</button>${next?`<button type="button" class="s-btn p" data-next="${attrEsc(next[0])}">Next Blueprint</button>`:`<button type="button" class="s-btn p" data-nxadd>Add Blueprint</button>`}`:own?btn(`data-craft="${key}"`,'Crafted'):''});
  // the contract is accepted in the game: no main button at that step (R2)
  const now=S.findIndex(s=>!s.ok);
  return S.map((s,i)=>({...s,now:i===now,b:i===now&&s.b&&!s.game?s.b.replace('class="s-btn','class="s-btn p').replace('s-btn p p','s-btn p'):s.ok&&!s.has&&!(crafted&&i===S.length-1)?'':s.b}));
}
const nxStepHtml=(s,i)=>`<div class="s-nstep ${s.ok?'s-done':s.now?'s-now':''} ">${discHtml(s.ok?'<svg viewBox="0 0 12 12" role="img" aria-label="Done"><path d="M1.5 6.5l3 3 6-7" fill="none" stroke="currentColor" stroke-width="2"/></svg>':i+1,s.ok?'g':s.now?'a':'')}<div style="min-width:0"><h3>${s.h}</h3><b class="t">${s.t}</b>${s.m&&!s.ok?`<p>${s.m}</p>`:''}</div><div class="bt">${s.b||''}</div>${s.x||''}</div>`;
// the steps again when a tick, the log or the rep changed, the button you are on stays
function nxSteps(){
  const e=$('#nxSteps'), r=e&&nxShown(); if(!r) return; const h=nxPlan(r).map(nxStepHtml).join(''); if(h===NX.html) return; NX.html=h; const a=document.activeElement, was=a&&e.contains(a)&&a.dataset.gat; e.innerHTML=h; if(was){ const b=e.querySelector(`[data-gat="${CSS.escape(was)}"]`); if(b) b.focus({preventScroll:true}); }
}
const nxShown=()=>NX.was?bpRow(NX.key):nxLead();
function nxTop(T,r){
  return `<div class="s-plate s-rail"><div class="s-railt"><button type="button" aria-pressed="true" tabindex="-1"><span>Tracked</span><b class="s-n">${fmt(T.length)}</b></button><button type="button" data-nxadd><span>Add Blueprint</span><b>+</b></button></div><div class="s-railr">${T.map(x=>bpTile(x,0,1).replace('data-pick=','data-next=').replace(/ s-picked/,'').replace('class="s-tile','class="s-tile'+(x===r?' s-picked':''))).join('')||'<div class="s-empty">Nothing Tracked</div>'}</div></div>`;
}
function secNext(){
  if(!DATA.missions||!DATA.bp_catalog){ $('#content').innerHTML=`<div class="s-page">${headBox('What\u2019s Next')}${NO_DATA}</div>`; return; }
  NX.html=''; const r=nxShown(), T=nxTracked(), gat=T.length>1&&gatherOf().length>0; let top;
  if(r){ const st=NX.was?['s-ok','Crafted']:bpStatus(r,1), maker=((DATA.bp_catalog.meta||{})[r[0]]||[])[2];
    top=nxTop(T,r)+`<div class="s-nxt"><div class="s-plate s-nxp"><div class="nm ${r[1].length>24?'long':''}">${esc(r[1])}</div><span class="s-m">${[esc(bpKind(r)),maker&&esc(maker)].filter(Boolean).join(', ')}</span>${bpPicOf(r,{now:1})}<div class="ft"><b class="${st[0]}">${st[1]}</b><span><button type="button" class="s-btn s" data-bp="${attrEsc(r[0])}">Blueprint&ensp;\u203a</button>${NX.was?'':trackBtn(r[0])}</span></div></div><div class="s-plate s-nxs" id="nxSteps"></div></div>`; }
  else top=`<div class="s-plate s-nxe"><b>${bpGot()?'Track Your Next Blueprint':'Track Your First Blueprint'}</b>${findBox('nxQ','Name or Contract','')}<div class="s-kinds">${BP_GROUPS.map(g=>{ const L=bpAll().filter(x=>bpGroup(x[3])===g), x=L.find(x=>g[0]==='armour'?/Core/.test(x[4]):g[0]!=='gear'||x[3]==='Magazines & batteries')||L[0]; return x?`<button type="button" class="s-tile" data-bpgrp="${g[0]}">${bpPicOf(x)}<b>${esc(g[1])}</b><small>${fmt(L.length)} Blueprints</small></button>`:''; }).join('')}</div></div>`+
    (L=>L.length?secBox('Contract Available','',`<div class="s-nxo">${L.map(x=>bpMarkTile(x[0]).replace('data-pick=','data-bp=')).join('')}</div>`,'flex:none'):'')(bpOpenNow(7));
  const near=r?'':nxNear();
  $('#content').innerHTML=`<div class="s-page s-bpt s-nx">${headBox('What\u2019s Next',listNote())}${top}${gat?'<div class="s-misg">':''}<section class="s-sec s-mis"><div class="s-hd"><h2>Accepted Missions</h2><span id="misN"></span></div><div class="s-bd" id="misBox"></div></section>${gat?gatherBox().replace('>To Gather<','>To Gather, All Tracked<')+'</div>':near}</div>`;
  const q=$('#nxQ'); if(q) q.oninput=()=>nxFind(q.value);
  nxSteps(); misDraw(); misLoad();
}
// the search goes on in Blueprints, with what you typed
function nxFind(t){ bpReset(); Object.assign(BP,{key:null,q:t}); gotoSec('blueprints'); const q=$('#bpQ'); if(q){ q.focus({preventScroll:true}); try{ q.setSelectionRange(t.length,t.length); }catch(e){} } }
// the factions closest to their next standing
function nxNear(){
  const near=Object.keys(planOf().rep).filter(f=>repOn(repOf(f))&&repOf(f).need&&repOf(f).runs.length).sort((a,b)=>repPart(b)-repPart(a)).slice(0,3).map(f=>[f,repOf(f).need,repOf(f).next]), pays=near.some(([f])=>repOf(f).runs[0]&&payOf(repOf(f).runs[0][0]));
  const need=near.map(([f,q,st])=>{ const r=repOf(f), gap=Math.max(0,q-r.have), c=r.runs[0]; return `<button type="button" class="s-row s-need ${pays?'paid':''}" data-fac="${attrEsc(f)}">${coinHtml(f,undefined)}<b class="s-cutoff">${esc(f)}</b>${scaleBar(r.have,q,r.source==='entry'?'':'est','height:.85rem')}<span class="s-m s-cutoff">${esc(st)}</span><b class="s-r" style="font-size:1.15rem">${fmt(gap)}</b><span class="s-cutoff">${esc(mrow(c[0])[MR.TITLE])}</span>${pays?`<span class="s-r s-n">${payOf(c[0])?fmt(payOf(c[0])[0]):'\u2013'}</span>`:''}<span class="s-r">+${upTo(c[1],c[2])}, ${plural(Math.ceil(gap/c[1]),'Run')}</span></button>`; }).join('');
  return secBox('Closest to the Next Standing',need?(pays?'Rep to Go, aUEC per Run, Runs':'Rep to Go, Runs'):'',need||'<div class="s-empty">Each faction appears with its first contract</div>');
}
document.addEventListener('click',e=>{ const t=k=>{ const x=e.target.closest(`[data-${k}]`); return x&&x.dataset; }; let d;
  if(d=t('way')){ bpFrom(); Object.assign(BP,{key:d.waykey,way:+d.way,had:null,tab:'list'}); if(section==='blueprints'){ redraw(); const b=$(`.s-ctr[data-way="${d.way}"]`); if(b) b.focus({preventScroll:true}); } else gotoSec('blueprints'); const b=$('.s-ctr.s-sel'); if(b) b.scrollIntoView({block:'nearest'}); }
  else if(t('nxadd')){ nxFind(''); }
  else if(d=t('planfor')) planFor(+d.planfor);
  else if(section!=='next') return;
  else if(d=t('craft')){ const was=bpPins().slice(), k=d.craft; bpPinsSet(was.filter(x=>x!==k)); NX.key=k; NX.acc=ownKey(); NX.was=was; redraw(); const b=$('[data-uncraft]'); if(b) b.focus({preventScroll:true}); }
  else if(t('uncraft')&&NX.was){ const k=NX.key, now=bpPins(); bpPinsSet(NX.was.concat(now.filter(x=>!NX.was.includes(x)))); nxFront(k); redraw(); const b=$('[data-craft]'); if(b) b.focus({preventScroll:true}); }
});
"""
