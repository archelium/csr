"""Reputation page: "Read Ranks From mobiGlas". The window while CSR reads (sc_delphi.py) and the list to check before anything is saved."""

RANKS_CSS = r"""
.s-rk:focus{outline:none}.s-rk{width:min(62rem,calc(100vw - 2rem));max-height:calc(100vh - 2rem);text-align:left;display:flex;flex-direction:column}.s-rk>.s-hd{height:2.7rem;flex:none}.s-rk>.s-hd h2{font-size:1.2rem;margin:0}.s-rk>.s-bd{padding:1rem 1.2rem 1.1rem;min-height:0;display:flex;flex-direction:column}
.s-rk .how{display:grid;gap:.3rem;margin-bottom:.9rem}.s-rk .top{display:flex;align-items:baseline;flex-wrap:wrap;gap:.2rem 1.6rem;margin-bottom:.6rem;flex:none}.s-rk .top b{font-size:1.7rem;line-height:1.1;margin-right:.4rem}.s-rk .rkw{color:var(--warn)}
.s-rk .cs{display:grid;grid-template-columns:repeat(auto-fill,minmax(6.4rem,1fr));gap:.8rem .5rem;min-height:9.4rem;align-content:start;overflow:auto;text-align:center;font-size:.86rem}.s-rk .cs>div{min-width:0}.s-rk .cs>.lft{opacity:.35}.s-rk .cs .s-coin,.s-rk .cs>div>:first-child{width:2.9rem;height:2.9rem;margin:0 auto .3rem}
.s-rk .ls{overflow:auto;min-height:6rem}.s-rk .r{display:grid;grid-template-columns:1.8rem minmax(0,1.5fr) minmax(0,1.1fr) 8.5rem 5rem 5rem 1.3rem;gap:.9rem;align-items:center;width:100%;min-height:2.08rem;border-top:1px solid var(--l2);text-align:left}.s-rk .r.h{min-height:1.6rem;border:0;color:var(--lb);font-size:.86rem;flex:none;padding-right:.1rem}.s-rk button.r{background:none;border-width:1px 0 0;color:inherit;font:inherit;cursor:pointer}.s-rk button.r:hover{background:var(--raise)}.s-rk .r>:first-child{width:1.7rem;height:1.7rem;margin:0}
.s-rk .n{text-align:right;font-variant-numeric:tabular-nums}.s-rk .pg{display:grid;grid-template-columns:minmax(0,1fr) 2.4rem;gap:.5rem;align-items:center}.s-rk .pg i{height:.42rem;border-radius:1px;background:var(--track);overflow:hidden;display:block}.s-rk .pg i::before{content:"";display:block;height:100%;width:var(--p);background:var(--accent-hi)}.s-rk .s-box{position:static}.s-rk .off>:not(.s-box,.rkw){opacity:.55}
.s-rk .no{border-top:1px solid var(--l3);margin-top:.6rem;padding-top:.45rem;flex:none;max-height:9rem;overflow:auto}.s-rk .no p{display:flex;justify-content:space-between;gap:1rem;margin:.2rem 0}.s-rk .ft{display:flex;align-items:center;gap:.6rem;margin-top:.9rem;flex:none}.s-rk .ft .s-err{margin-right:auto}
@media(max-width:760px){.s-rk .r{grid-template-columns:1.8rem minmax(0,1fr) 4.6rem 1.3rem}.s-rk .r>:is(:nth-child(3),:nth-child(4),:nth-child(6)){display:none}.s-rk .r.low>.n{color:var(--warn);opacity:1}}
"""

RANKS_JS = r"""
// ==== ranks read off mobiGlas ====
const RK={d:null,step:'',off:new Set(),seen:new Set(),err:'',t:0,html:''}, rkBox=()=>$('#rkModal'), RK_OPEN='<button type="button" class="s-btn p" data-rk="start" style="margin-left:1.2rem">Read Ranks From mobiGlas</button>';
const rkDo=b=>fetch('/api/ranks',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b)}).then(r=>r.json()).catch(()=>({ok:false,error:'CSR is not running.'}));
const rkTrack=r=>r.track.replace(/^Barter .*Trade$/,'Barter & Trade'), rkKey=r=>r.faction||r.title+'|'+r.track;
// a read rank beside what CSR has. A bar is good to 1 or 2 % of a rank: a little less than CSR's count is the count. Clearly less is marked
function rkRow(r){ const q=repOf(r.faction), had=repOn(q)?q.have:null, less=had!=null&&r.rep<had, near=less&&had-r.rep<=r.span*.02+1; return {...r,had,rep:near?had:r.rep,below:less&&!near}; }
// factions CSR has rep of whose page wasn't open yet
const rkLeft=L=>{ const got=new Set(L.map(r=>facBase(r.faction))); return Object.keys(planOf().rep).filter(f=>repOn(repOf(f))&&ladder(f).length&&!got.has(facBase(f))&&got.add(facBase(f))).sort(); };
const rkGood=()=>((RK.d||{}).rows||[]).filter(r=>r.rep!=null).map(rkRow);
async function rkOpen(keep){
  RK.err=''; RK.html=''; if(!keep){ RK.off=new Set(); RK.seen=new Set(); } let m=rkBox(); if(!m){ m=document.createElement('div'); m.id='rkModal'; m.className='modal-back'; m.addEventListener('click',rkClick); m.addEventListener('keydown',e=>{ if(e.key==='Escape') rkClose(); }); document.body.append(m); }
  RK.step='read'; RK.d=keep?RK.d:null; rkDraw(); modal('rkModal',true); const d=await rkDo({do:'start',keep:!!keep}); if(d.ok) RK.d=d; else RK.err=d.error; rkDraw(); clearInterval(RK.t); RK.t=setInterval(rkPoll,1000);
}
async function rkPoll(){ if(RK.step!=='read') return; const d=await fetch('/api/ranks',{cache:'no-store'}).then(r=>r.json()).catch(()=>null); if(RK.step!=='read') return; if(d){ RK.d=d; RK.err=''; } else RK.err='CSR is not running.'; rkDraw(); }
function rkClose(){ clearInterval(RK.t); if(RK.step==='read') rkDo({do:'stop'}); RK.step=''; modal('rkModal',false); }
const RK_ST={page:'Reading',other:'Rep Page Not Open',away:'Game Not in Front',late:'Reading Ended',none:'Windows Text Recognition Missing',off:'Starting'};
function rkDraw(){
  const m=rkBox(), d=RK.d||{rows:[],state:'off'}, L=rkGood(), bad=d.rows.filter(r=>r.rep==null); let b, side; if(!m||!RK.step) return;
  if(RK.step==='read'){ const end=d.state==='late'||d.state==='none'; side=`<span class="${d.state==='page'?'':'rkw'}">${RK_ST[d.state]||''}</span>`;
    b=`<div class="how"><span>Open mobiGlas, Rep in the game.</span><span>Click every faction. Scroll down where a second section follows.</span><span>The game has to be in front while CSR reads.</span></div><div class="top"><span><b>${L.length}</b>Read</span>${bad.length?`<span><b>${bad.length}</b>Not Read</span>`:''}${d.last?`<span class="s-m">Last: ${esc(d.last)}</span>`:''}</div>`+
      `<div class="cs">${L.map(r=>`<div>${coinOf(r.faction)}<span class="s-cutoff" style="display:block">${esc(facName(r.faction))}</span><small class="s-m s-cutoff" style="display:block" title="${attrEsc(r.rank)}">${esc(r.rank)}</small></div>`).join('')}${rkLeft(L).map(f=>`<div class="lft">${coinOf(f)}<span class="s-cutoff" style="display:block">${esc(facName(f))}</span></div>`).join('')}</div><div class="ft"><span class="s-err" role="alert">${esc(RK.err)}</span><button type="button" class="s-btn" data-rk="close">Cancel</button>${end?'<button type="button" class="s-btn" data-rk="more">Start Again</button>':''}<button type="button" class="s-btn p" data-rk="check" ${d.rows.length?'':'disabled'}>Done</button></div>`; }
  else { const n=L.filter(r=>!RK.off.has(rkKey(r))).length, low=L.filter(r=>r.below).length; side='<span>Read From mobiGlas</span>';
    b=`<div class="top"><span><b>${L.length}</b>Read</span>${bad.length?`<span><b>${bad.length}</b>Not Read</span>`:''}${low?`<span class="rkw"><b>${low}</b>Below CSR's Count</span>`:''}</div><div class="r h"><span></span><span>Faction</span><span>Rank</span><span>Progress</span><span class="n">Rep</span><span class="n">CSR Had</span><span></span></div>`+
      `<div class="ls">${L.map(r=>{ const on=!RK.off.has(rkKey(r)), p=Math.round(r.part*100); return `<button type="button" class="r ${on?'':'off'} ${r.below?'low':''}" role="checkbox" aria-checked="${on}" data-rkrow="${attrEsc(rkKey(r))}">${coinOf(r.faction)}<span class="s-cutoff">${esc(facBase(r.faction))} <span class="s-m">${esc(rkTrack(r))}</span></span><span class="s-cutoff">${esc(r.rank)}</span><span class="pg"><i style="--p:${p}%"></i><small class="s-m n">${r.span?p+' %':'Top'}</small></span><b class="n">${fmt(r.rep)}</b><span class="n ${r.below?'rkw':'s-m'}">${r.had==null?'\u2013':fmt(r.had)}</span><span class="s-box">${on?OWN_CHK:''}</span></button>`; }).join('')||'<div class="s-empty">Nothing Read</div>'}</div>`+
      (bad.length?`<div class="no"><span class="s-m">Not Saved</span>${bad.map(r=>`<p><span>${esc(r.title)}, ${esc(rkTrack(r))}</span><span class="s-m">${r.why==='unknown'?"Not in CSR's List":'Not Read'}</span></p>`).join('')}</div>`:'')+
      `<div class="ft"><button type="button" class="s-btn" data-rk="more">Read More</button><span class="s-err" role="alert">${esc(RK.err)}</span><button type="button" class="s-btn" data-rk="close">Cancel</button><button type="button" class="s-btn p" data-rk="save" ${n?'':'disabled'}>Save ${plural(n,'Rank')}</button></div>`; }
  const h=`<section class="s-sec s-rk" role="dialog" aria-modal="true" aria-label="Read Ranks From mobiGlas" tabindex="-1"><div class="s-hd"><h2>${RK.step==='read'?'Read Ranks From mobiGlas':'Check Your Ranks'}</h2>${side}</div><div class="s-bd">${b}</div></section>`;
  if(h===RK.html) return; const y=(m.querySelector('.ls,.cs')||{}).scrollTop||0, a=document.activeElement, had=m.contains(a)&&a.dataset.rk; RK.html=h; m.innerHTML=h; const l=m.querySelector('.ls,.cs'); if(l) l.scrollTop=y;
  const s=m.querySelector('.s-rk'); (had&&m.querySelector(`[data-rk="${had}"]:not([disabled])`)||s).focus({preventScroll:true});
}
async function rkClick(e){
  const r=e.target.closest('[data-rkrow]'), b=e.target.closest('[data-rk]'), k=b&&b.dataset.rk;
  if(r){ const x=r.dataset.rkrow; RK.off.has(x)?RK.off.delete(x):RK.off.add(x); rkDraw(); const q=rkBox().querySelector(`[data-rkrow="${CSS.escape(x)}"]`); if(q) q.focus({preventScroll:true}); }
  else if(k==='close') rkClose(); else if(k==='more') rkOpen(true);
  else if(k==='check'){ RK.step='check'; clearInterval(RK.t); const d=await rkDo({do:'stop'}); if(d.ok) RK.d=d; else RK.err=d.error; rkGood().forEach(r=>{ const k=rkKey(r); if(r.below&&!RK.seen.has(k)) RK.off.add(k); RK.seen.add(k); }); rkDraw(); }
  else if(k==='save'){ b.disabled=true; const d=await rkDo({do:'save',channel:currentChannel,account:currentAccount,ranks:rkGood().filter(r=>!RK.off.has(rkKey(r))).map(r=>[r.faction,r.rep])}); if(!d.ok){ RK.err=d.error||'Not saved.'; RK.html=''; rkDraw(); return; } A().csr.plan=d.plan; rkClose(); redraw(); }
}
document.addEventListener('click',e=>{ if(e.target.closest('[data-rk="start"]')) rkOpen(false); });
addEventListener('pagehide',()=>{ if(RK.step==='read') fetch('/api/ranks',{method:'POST',headers:{'Content-Type':'application/json'},body:'{"do":"stop"}',keepalive:true}).catch(()=>{}); });
"""
