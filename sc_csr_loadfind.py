"""The start of Loadouts: every ship once, with its picture. Ships with loadouts come first and say how many, a click opens them in a small
popup, the newest first. A ship without one starts a new loadout. Your gear has one card that works the same way. A loadout's own name in
the search finds it and opens it directly. Compare Two takes the same cards and the same popup."""

LOADFIND_CSS = r"""
.lo-c.up{z-index:5}.lo-st b,b.lo-st{font-weight:var(--w-text)}.lo-c.gear .im:not(:has(.lo-w)){display:grid;place-items:center}.lo-c.gear .im>.csr-ic{width:4rem;height:4rem;color:var(--lb);opacity:.6}
.lo-pop{position:absolute;left:.6rem;right:.6rem;top:.6rem;z-index:6;max-height:16.5rem;overflow:auto;scrollbar-width:thin;overscroll-behavior:contain;background:var(--menu-bg);box-shadow:var(--menu-shadow),inset 0 0 0 1px var(--l1);border-radius:.3rem}
.lo-pr{display:grid;grid-template-columns:minmax(0,1fr) auto}.lo-pr+.lo-pr,.lo-pop .new{border-top:1px solid var(--l2)}.lo-pop button{all:unset;box-sizing:border-box;cursor:pointer;min-height:2.45rem;display:flex;align-items:center;gap:.7rem;padding:0 .9rem;min-width:0}.lo-pr>button:first-child{display:grid;grid-template-columns:minmax(0,1fr) auto;padding-right:.3rem}.lo-pop button:is(:hover,:focus-visible){background:var(--selt)}.lo-pop button:focus-visible{outline:1px solid var(--accent-hi);outline-offset:-1px}.lo-pop small{color:var(--lb)}
.lo-pr .mo{width:2.3rem;padding:0;justify-content:center;color:var(--lb)}.lo-pr .mo svg{width:1rem;height:1rem;fill:currentColor}.lo-pr .ac{grid-column:1/-1;display:grid;grid-template-columns:1fr 1fr;border-top:1px solid var(--l2);background:var(--hover-tint)}.lo-pr .ac svg{width:1rem;height:1rem;color:var(--lb)}.lo-pop button.on{color:var(--accent-text)}.lo-pop button:disabled{opacity:.45;cursor:default}
.lo-pop .new{width:100%;color:var(--accent-text)}.lo-pop .ft{position:sticky;bottom:0;background:var(--menu-bg)}
.lo-pk{display:flex;flex-wrap:wrap;gap:.6rem;align-items:center;margin:.9rem 0 1.2rem;color:var(--lb)}
@media(pointer:coarse){.lo-pop button{min-height:2.9rem}.lo-pr .mo{width:3rem}}
@media(max-width:700px){.lo-pop{position:fixed;left:calc(var(--lo-x,0px) + .5rem);right:.5rem;top:auto;bottom:.5rem;max-height:62vh;z-index:58}}
"""

LOADFIND_JS = r"""
// ==== the start page ====
const loTime=(a,b)=>(b.changed||0)-(a.changed||0);
// your loadouts of a ship, whatever its edition, or of your gear. The newest first, with those that aren't saved yet. saved: only those that are
const loHave=(c,saved)=>{ const f=c==='gear'?'':loFamily(c), k=saved?{}:loKept(), own=L=>c==='gear'?L.kind==='person':L.kind==='ship'&&loFamily(L.of)===f; return [...Object.values(k).filter(L=>own(L)&&!loSaved(L.id)),...(LO.list||[]).filter(own).map(L=>k[L.id]||L)].sort(loTime); };
// the only loadout of a ship opens at once, a list of one is a step for nothing. What you wear makes a second way for the gear
const loOnly=c=>{ if(LO.cmp||c==='gear'&&loWorn()) return null; const H=loHave(c); return H.length===1&&loKnown(H[0])?H[0]:null; };
const loSub=(L,kept)=>{ if(kept[L.id]) return '<b class="lo-st">Not Saved</b>'; const K=loKnown(L), n=!K?0:K.kind==='ship'?loChanged(IT.d,K)+((K.look||{}).paint?1:0):loSlots(IT.d,K).filter(s=>s.cur).length; return !K?'Not in the Catalog':K.kind==='person'?plural(n,'Item'):n?plural(n,'Change'):'Stock'; };
const LO_DOTS='<svg viewBox="0 0 16 16" aria-hidden="true"><circle cx="3" cy="8" r="1.4"/><circle cx="8" cy="8" r="1.4"/><circle cx="13" cy="8" r="1.4"/></svg>';
const loWorn=()=>Object.keys(LO.worn||{}).some(k=>IT.d.by[LO.worn[k].c]);
function loMenu(c,H){ const C=LO.cmp, kept=C?{}:loKept(), row=L=>{ const id=attrEsc(L.id), on=LO.popm===L.id, ed=L.kind==='ship'&&itCls(L.of)!==loFamily(L.of)?loEdName(L.of):''; return `<div class="lo-pr"><button type="button" data-loc="${id}" ${C?`class="${C.includes(L.id)?'on':''}" aria-pressed="${C.includes(L.id)}" ${loKnown(L)?'':'disabled'}`:''}><span class="s-cutoff" title="${attrEsc(L.name)}">${esc(L.name)}</span><small>${ed?esc(ed)+', ':''}${loSub(L,kept)}</small></button>${C?'<span></span>':`<button type="button" class="mo" data-lomenu="${id}" aria-expanded="${on}" title="Rename, Delete" aria-label="Rename or Delete ${attrEsc(L.name)}">${LO_DOTS}</button>`}${on&&!C?`<div class="ac"><button type="button" data-loname="${id}">${icon('edit')}Rename</button><button type="button" data-lodel="${id}">${icon('trash')}Delete</button></div>`:''}</div>`; };
  return `<div class="lo-pop" role="group" aria-label="Loadouts">${H.map(row).join('')}${C?'':`<div class="ft"><button type="button" class="new" data-lofresh="${attrEsc(c)}">New Loadout</button>${c==='gear'&&loWorn()?'<button type="button" class="new" data-lo="worn">From What You Wear</button>':''}</div>`}</div>`; }
// opens the popup of a card, '' closes it. The keyboard goes along
function loPop(c){ const was=LO.pop; LO.pop=c; LO.popm=''; loBody(); const e=c?$('.lo-pop button'):was&&document.querySelector(`[data-loship="${CSS.escape(was)}"]`); if(e) e.focus({preventScroll:true}); const m=$('.lo-pop'), box=$('#content'); if(m&&box) box.style.setProperty('--lo-x',Math.max(0,box.getBoundingClientRect().left)+'px'); if(m&&m.scrollIntoView) m.scrollIntoView({block:'nearest'}); }
function loCard(c,title,left,right,pic,H){ const n=H.length, up=LO.pop===c; return `<div class="lo-c ${up?'up':''} ${c==='gear'?'gear':''}"><button type="button" class="s-ship ${up?'s-sel':''}" data-loship="${attrEsc(c)}" ${n||c==='gear'&&loWorn()?loOnly(c)?'':`aria-haspopup="true" aria-expanded="${up}"`:''}><span class="im">${pic}</span><span class="cp"><span class="l1"><span class="s-cutoff">${esc(title)}</span></span><small class="l2"><span class="s-cutoff">${left}</span><span>${right}</span></small></span></button>${up?loMenu(c,H):''}</div>`; }
function loBody(){
  const D=IT.d, C=LO.cmp, q=C?'':LO.find.trim().toLowerCase(), W=q.split(/\s+/), has=t=>W.every(w=>t.toLowerCase().includes(w)), kept=C?{}:loKept(), first=C&&C[0]&&loSaved(C[0]);
  const count=H=>{ const n=H.filter(L=>kept[L.id]).length; return `${plural(H.length,'Loadout')}${n?`, <b class="lo-st">${n===H.length&&n===1?'':n+' '}Not Saved</b>`:''}`; };
  const flown=r=>{ const F=(r.ed||[[r.c]]).map(e=>itFlown(e[0])).filter(Boolean); return F.length?{h:F.reduce((a,f)=>a+f.h,0)}:null; };      // the hours on all editions of a ship together
  const pic=(c,L)=>L&&(L.look||{}).paint?picHtml('paint',(loKnown(L)||L).of+'~'+L.look.paint,{sil:'ship'}):picHtml('ship',L?L.of:c,{s:480,sil:'ship'});
  const ship=([r,f,e])=>{ const c=e||r.c, H=loHave(c,!!C); return loCard(c,r.n,H.length?count(H):esc(e?loEdName(e):r.m||''),f?hrs(f.h)+' h':'',pic(c,!e&&H[0]),H); };
  const gear=()=>{ const H=loHave('gear',!!C), i=(H[0]||{}).items||{}; return loCard('gear','Your Gear',H.length?count(H):'No Loadout','',H.length?`<span class="lo-w">${['helmet','core','legs','p','s','a'].map(k=>loPicOf((i[k]||{}).c)).join('')}</span>`:icon('helmet'),H); };
  const grid=(t,n,L)=>secBox(t,n,`<div class="s-ships">${L.join('')}</div>`,'','lo-g');
  // ships you have loadouts for, the one with the newest first. One that isn't in the Catalog any more keeps its card
  const fam=new Map(); for(const L of [...Object.values(kept).filter(L=>!loSaved(L.id)),...LO.list].filter(L=>L.kind==='ship').sort(loTime)){ const f=loFamily(L.of); if(!fam.has(f)) fam.set(f,L); }
  const ships=D.list.filter(r=>r.k==='ship'&&r.x.load.length), of=new Map(ships.map(r=>[loFamily(r.c),r])), own=[...fam].map(([f,L])=>{ const r=of.get(f)||D.by[f]||{c:L.of,n:L.name,m:''}; return [r,flown(r)]; });
  if(C){ const fit=k=>!first||first.kind===k; $('#loBody').innerHTML=grid('Pick Two Loadouts',C.length+' of 2',[...(fit('ship')?own.filter(x=>loHave(x[0].c,true).length).map(ship):[]),...(fit('person')&&loHave('gear',true).length?[gear()]:[])]); return; }
  const A=ships.filter(r=>!q||has(r.n+' '+r.m+' '+(r.old||''))||itEdHit(r,W)), S=(LO.every&&A.length?flShow($('#loF'),'lo ship','ship',A,loBody):(($('#loF')||{}).innerHTML='',A)).map(r=>[r,flown(r),q?itEdHit(r,W):null]).sort((a,b)=>(b[1]?b[1].h+1:0)-(a[1]?a[1].h+1:0)||a[0].n.localeCompare(b[0].n)), mine=x=>fam.has(loFamily(x[0].c)), F=S.filter(x=>x[1]&&!mine(x));
  let h='';
  if(q){ // a loadout by its own name. One that only has the name of its ship is behind the ship's card
    const plain=L=>L.kind==='ship'&&[D.by[loFamily(L.of)],D.by[itCls(L.of)]].some(r=>r&&has(r.n+' '+r.m)&&L.name.replace(/( \d+)+$/,'')===r.n), N=[...Object.values(kept).filter(L=>!loSaved(L.id)),...LO.list.map(L=>kept[L.id]||L)].filter(L=>has(L.name)&&!plain(L)).sort(loTime);
    const hit=L=>{ const K=loKnown(L), i=L.items||{}, r=K&&K.kind==='ship'?D.by[loFamily(K.of)]:null; return `<div class="lo-c"><button type="button" class="s-ship" data-loc="${attrEsc(L.id)}"><span class="im">${L.kind==='person'?`<span class="lo-w">${['helmet','core','legs','p','s','a'].map(k=>loPicOf((i[k]||{}).c)).join('')}</span>`:pic(L.of,L)}</span><span class="cp"><span class="l1"><span class="s-cutoff">${esc(L.name)}</span></span><small class="l2"><span class="s-cutoff">${[L.kind==='person'?'Your Gear':r?esc(r.n):'',loSub(L,kept)].filter(Boolean).join(', ')}</span></small></span></button></div>`; };
    h=(N.length?grid('Your Loadouts',fmt(N.length),N.map(hit)):'')+(S.length||has('your gear')?grid('Ships',fmt(S.length),[...S.filter(mine),...S.filter(x=>!mine(x))].map(ship).concat(has('your gear')?[gear()]:[])):''); }
  else if(LO.every) h=S.length?grid('All Ships',`${fmt(S.length)}, By Name`,[...S].sort((a,b)=>a[0].n.localeCompare(b[0].n)).map(ship)):'';
  else{ const L=[...own.map(ship),gear(),...F.slice(0,Math.max(5,14-own.length)).map(ship)]; h=grid('Your Ships and Gear',F.length||own.some(x=>x[1])?'Hours Flown':'',L)+(F.length?'':(R=>grid('All Ships',`${fmt(R.length)}, By Name`,R.map(ship)))(S.filter(x=>!mine(x)))); }
  $('#loBody').innerHTML=h||`<div class="s-ships0">${noneBox('Nothing Found',LO.find.trim()?`“${esc(LO.find.trim())}”`:'','<button type="button" class="s-btn p" data-lo="clear">Clear Filters</button>'+(LO.find.trim()?fsBtn(LO.find.trim()):''))}</div>`;
}
// a click outside closes the popup, one in the question or the name that belongs to it doesn't
addEventListener('pointerdown',e=>{ if(LO.pop&&section==='loadouts'&&LO.view!=='one'&&!HG.box&&!(typeof sureOn==='function'&&sureOn())&&!e.target.closest('.lo-pop,[data-loship]')){ LO.pop=LO.popm=''; if($('.lo-pop')) loBody(); } });
document.addEventListener('keydown',e=>{ const m=e.target.closest&&e.target.closest('.lo-pop'); if(!m||e.defaultPrevented) return; const B=[...m.querySelectorAll('button:not(:disabled)')], i=B.indexOf(e.target), n={ArrowDown:i+1,ArrowUp:i-1,Home:0,End:B.length-1}[e.key]; if(e.key==='Escape'){ e.preventDefault(); loPop(''); } else if(n!=null){ e.preventDefault(); B[(n+B.length)%B.length].focus(); } });
document.addEventListener('click',e=>{ const t=k=>e.target.closest(`[data-${k}]`); let b;
  if(b=t('loship')){ const c=b.dataset.loship; const one=loOnly(c); if(one) loOpen(one.id); else if(!loHave(c,!!LO.cmp).length&&!(c==='gear'&&loWorn())) c==='gear'?loNew('person'):loNew('ship',c); else loPop(LO.pop===c?'':c); }
  else if(b=t('lofresh')){ const c=b.dataset.lofresh; c==='gear'?loNew('person'):loNew('ship',c); }
  else if(b=t('lomenu')){ const id=b.dataset.lomenu; LO.popm=LO.popm===id?'':id; const y=$('.lo-pop').scrollTop; loBody(); $('.lo-pop').scrollTop=y; const n=document.querySelector(LO.popm?'.lo-pop .ac button':`[data-lomenu="${CSS.escape(id)}"]`); if(n) n.focus(); }
  else if(b=t('loname')) loRename(b.dataset.loname); });
"""
