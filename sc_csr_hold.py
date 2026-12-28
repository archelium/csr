"""The Hold on Mission Plan: styling and script, on top of sc_csr_places.py. The numbers come with the plan (sc_hold.for_plan()).
The bottom panel switches between Time and Hold, the map between Map and Load. Classes and functions start with "hd"."""

HOLD_CSS = r"""
.hd-two{display:grid;grid-template-columns:minmax(0,1fr);flex:1;min-height:0}.hd-two>*{grid-area:1/1;min-width:0;min-height:0}.hd-two>.hd-off{visibility:hidden}.s-hd .s-seg.hd-seg{margin-right:-.6rem}
.hd{display:grid;grid-template-columns:15.5rem minmax(0,1fr) 15rem;gap:1.6rem;align-items:center}.hd small,.hd-l small{display:block;color:var(--lb);font-size:.84rem}.hd-w{color:var(--warn)!important}
.hd-ship{display:grid;grid-template-columns:5.6rem minmax(0,1fr);gap:.5rem .8rem;align-items:center}.hd-ship>.s-slot{width:5.6rem;height:3.7rem}.hd-ship>div>b{font-size:1.08rem;display:block}.hd-ask{grid-column:1/-1}.hd-ask .s-seg button{flex:1;justify-content:center;padding:0 .3rem;white-space:nowrap}.hd-ask>span{display:block;font-size:.86rem;margin:-.2rem 0 .25rem}
.hd-type{display:flex;gap:.5rem;align-items:center}.hd-type .s-inp{width:5rem;height:1.9rem;text-align:right}
.hd-top{display:grid;grid-template-columns:1fr auto 1fr;align-items:baseline;margin-bottom:.4rem;font-size:.86rem;color:var(--lb)}.hd-top b{font-size:1.25rem;color:var(--tx)}.hd-top em{font-style:normal;font-size:1rem}
.hd-bar{height:1.9rem;border-radius:3px;background:var(--wellbg);box-shadow:var(--well);display:flex;gap:2px;overflow:hidden}.hd-bar i{display:flex;align-items:center;justify-content:center;font-style:normal;font-size:.86rem;font-weight:var(--w-strong);color:#f3f6f9;background:linear-gradient(#68737f,#343c44);text-shadow:0 1px 2px #0009;min-width:0;overflow:hidden;white-space:nowrap}
.hd-bar i.nx{background:var(--bar1)}.hd-bar i.ov{background:repeating-linear-gradient(135deg,#ffb84d 0 .4rem,#a86a10 .4rem .8rem);text-shadow:none}.hd-bar em{font-style:normal;background:#0b0d10;color:#ffb84d;border-radius:.25rem;padding:.12rem .6rem}
.hd-st{display:grid;grid-template-columns:repeat(auto-fit,minmax(5.4rem,1fr));gap:.5rem;margin-top:.7rem;max-height:2.5rem;overflow:hidden auto;padding:2px}.hd-st button{all:unset;box-sizing:border-box;cursor:pointer;display:grid;grid-template-columns:auto minmax(0,1fr) auto;gap:.5rem;align-items:center;padding:.3rem .55rem;border-radius:.35rem;background:var(--btn);box-shadow:var(--btns)}
.hd-st button.on{background:var(--raise);box-shadow:0 0 0 2px var(--accent)}.hd-st button:focus-visible{outline:2px solid var(--tx)}.hd-st .s-scale{height:.6rem}
.hd-d{display:inline-grid;place-items:center;width:1.55rem;height:1.55rem;border-radius:50%;background:var(--btn);box-shadow:var(--btns);font-size:.84rem;font-weight:var(--w-strong)}.hd-d.nx{background:var(--accent);color:#fff}
.hd-f{display:grid;grid-template-columns:auto auto;gap:.3rem 1rem;font-size:.92rem;border-left:1px solid var(--rule);box-shadow:inset 1px 0 0 var(--hi2);padding-left:1.3rem}.hd-f span{color:var(--lb)}.hd-f b{text-align:right;white-space:nowrap}
.hd-load{display:flex;flex-direction:column;overflow:hidden auto;scrollbar-width:thin;scrollbar-color:var(--ln) transparent}.hd-load>.s-slot{height:12.4rem;width:100%;flex:none}.hd-load h2{display:flex;justify-content:space-between;align-items:baseline;margin:.9rem 0 .1rem}.hd-load h2 span{font-size:.86rem;color:var(--lb);font-weight:var(--w-text)}
.hd-l{display:grid;grid-template-columns:1.7rem 4rem minmax(0,1fr) auto;gap:.75rem;align-items:center;min-height:3.4rem;flex:none;border-top:1px solid var(--rule);box-shadow:inset 0 1px 0 var(--hi2)}.hd-l .s-slot{width:4rem;height:2.8rem}.hd-l .s-r{white-space:nowrap}
.hd-e{display:flex;align-items:center;gap:.7rem;font-size:.82rem;color:var(--lb);padding:.15rem 0;flex:none}.hd-e::after{content:"";flex:1;height:1px;background:var(--rule);box-shadow:0 1px 0 var(--hi2)}
.hd-tag{font-size:.78rem;color:#0b0d10;background:#ffb84d;border-radius:.22rem;padding:.05rem .4rem;font-weight:var(--w-strong);margin-left:.5rem}.hd-way{font-size:.88rem;padding:.35rem 0;flex:none}
.hd-can .s-stop:not(.h){cursor:pointer}.s-stop.s-sel{margin:0 -.5rem;padding:0 .5rem}
@media(max-width:900px){.hd{grid-template-columns:minmax(0,1fr);gap:1rem}.hd-f{border:0;box-shadow:none;padding:0}.hd-load{overflow:visible}.hd-st{max-height:none}.s-stop.s-sel{padding:.35rem .5rem}}
"""

HOLD_JS = r"""
// ==== mission plan, the hold ====
const HD={id:null,tab:'time',side:'map',err:''};
const hdScu=(n,g)=>`${g?'About ':''}${fmt(n)}`, hdTag=t=>`<span class="hd-tag">${t}</span>`;
// the stop on show: the one picked, else the first that moves cargo
function hdAt(d){ const S=d.hold.stops, k=d.stops.findIndex(s=>s.id===HD.id); return k>=0?k:Math.max(0,S.findIndex(s=>s.load.length||s.off.length)); }
// one section per stop where something comes off, the next one at the door. What doesn't fit is cut off there
function hdBar(s,cap){
  const by={}; s.load.forEach(x=>by[x.to]=(by[x.to]||0)+x.q); const over=cap==null?0:Math.max(0,s.scu-cap), full=Math.max(cap||0,s.scu,1); let cut=over;
  const seg=Object.keys(by).map(Number).sort((a,b)=>a-b).map(k=>{ const c=Math.min(cut,by[k]); cut-=c; return [k,by[k]-c]; }).reverse().filter(x=>x[1]>0);
  return `<div class="hd-bar">${seg.map(([k,q])=>`<i class="${k===s.next?'nx':''}" style="flex:0 1 ${(q/full*100).toFixed(2)}%">${q/full>.09?`Stop ${k+1}`:q/full>.025?k+1:''}</i>`).join('')}${over?`<i class="ov" style="flex:0 1 ${(over/full*100).toFixed(2)}%"><em>${over/full>.16?`${fmt(over)} Too Much`:`+${fmt(over)}`}</em></i>`:''}</div>`;
}
function hdShip(h){
  if(!h) return '<div class="s-m">Ship Not Known</div>';
  const seg=h.opts.length?`<div class="s-seg s">${h.opts.map(([n,l])=>`<button type="button" data-hdscu="${n}" class="${h.sure&&h.scu===n?'on':''}">${l||`${fmt(n)} SCU`}</button>`).join('')}</div>`:'', type=!h.opts.length&&!h.sure||h.typed?`<div class="hd-type"><input class="s-inp" id="hdIn" type="number" min="0" max="100000" step="1" aria-label="Hold in SCU" value="${h.sure?h.scu:''}"><span class="s-m">SCU</span><button type="button" class="s-btn s" data-hdtype>Save</button></div>`:'';
  const size=h.sure?`${fmt(h.scu)} SCU Hold`:h.opts.length?`${h.opts.map(o=>fmt(o[0])).join(' or ')} SCU`:'Hold Not Known', ask=h.opts.length&&h.opts[0][1]?'Module Not Confirmed':h.opts.length?'Hold Not Confirmed':'';
  return p2Ship(h.name)+`<div style="min-width:0"><b class="s-cutoff" title="${attrEsc(h.name)}">${esc(h.name)}</b><small>${size}</small></div>${seg||type?`<div class="hd-ask">${HD.err?`<span class="s-bad">${esc(HD.err)}</span>`:ask?`<span class="hd-w">${h.sure?'&nbsp;':ask}</span>`:''}${seg}${type}</div>`:''}`;
}
function hdPanel(d,k){
  const S=d.hold.stops, s=S[k], h=d.hold.ship, cap=h?h.scu:null, over=cap==null?0:s.scu-cap, big=s.box, tight=h&&h.box&&big>(h.low||h.box);
  return `<div class="hd" style="align-self:center"><div class="hd-ship">${hdShip(h)}</div><div style="min-width:0"><div class="hd-top"><span>Back</span><span><em>After ${esc(planName(d.stops[k].name))}</em>&ensp;<b class="${over>0?'hd-w':''}">${hdScu(s.scu,s.guess)}</b> <em>${cap==null?'SCU':`of ${fmt(cap)} SCU`}</em></span><span class="s-r">Door</span></div>${hdBar(s,cap)}`+
    `<div class="hd-st">${S.map((x,i)=>x.load.length||x.off.length||i&&S[i-1].load.length?`<button type="button" class="${i===k?'on':''}" data-hdk="${i}" title="${attrEsc(d.stops[i].name)}"><span class="hd-d">${i+1}</span>${scaleBar(cap==null?0:Math.min(x.scu,cap),cap||1)}<b class="${cap!=null&&x.scu>cap?'hd-w':''}">${fmt(x.scu)}</b></button>`:'').join('')}</div></div>`+
    `<div class="hd-f"><span>${over>0?'Too Much':'Free'}</span><b class="${over>0?'hd-w':''}">${cap==null?'\u2013':`${fmt(Math.abs(over))} SCU`}</b><span>Largest Box</span><b class="${tight?'hd-w':''}">${big?`${big} SCU`:s.load.length?'Any':'\u2013'}</b><span>Hold Takes</span><b>${h&&h.box?`${h.low&&h.low<h.box?`${h.low} to `:''}${h.box} SCU`:'Not Known'}</b></div></div>`;
}
function hdLoad(d,k){
  const s=d.hold.stops[k], p=d.stops[k], row=(n,x,sub,right,nx)=>`<div class="hd-l"><span class="hd-d ${nx?'nx':''}">${n}</span>${p2Item(x.g,x.c)}<div style="min-width:0"><b class="s-cutoff" style="display:block" title="${attrEsc(x.g)}">${esc(x.g)}${x.twin?hdTag('Keep Apart'):''}</b><small class="s-cutoff" title="${sub}">${sub}</small></div><div class="s-r"><b>${fmt(x.q)} SCU</b><small>${right}</small></div></div>`;
  return (p.i!=null?pSlot(p.i):'')+(s.off.length?`<h2>Unload</h2>${s.off.map(x=>row(k+1,x,`Off at ${esc(planName(p.name))}`,'')).join('')}`:'')+
    (s.load.length?`<h2>Order in the Hold<span>${hdScu(s.scu,s.guess)} SCU</span></h2><div class="hd-e">First In, Back</div>${s.load.map(x=>row(x.to+1,x,esc(planName(d.stops[x.to].name)),x.new?x.box?`Boxes up to ${x.box}`:x.box===0?'Any Box Size':'':'On Board',x.to===s.next)).join('')}<div class="hd-e">Last In, Door</div>${s.way.length?`<div class="hd-way hd-w">Leave a Way Out for Stop ${s.way.map(n=>n+1).join(' and ')}</div>`:''}`:s.off.length?'<h2>Hold Is Empty</h2>':'<div class="s-empty" style="min-height:6rem">No Cargo Here</div>');
}
function hdDraw(d){
  const can=!!(d.hold&&d.stops.length), box=$('#pnRows'), seg=(id,L,on)=>{ const e=$('#'+id), h=can?L.map(([k,t])=>`<button type="button" data-${id}="${k}" class="${k===on?'on':''}" aria-pressed="${k===on}">${t}</button>`).join(''):''; if(e.dataset.h!==h){ e.dataset.h=h; e.innerHTML=h; } e.style.display=can?'':'none'; };
  const tab=can?HD.tab:'time', side=can?HD.side:'map', k=can?hdAt(d):-1; seg('hdtab',[['time','Time'],['hold','Hold']],tab); seg('hdside',[['map','Map'],['load','Load']],side);
  box.classList.toggle('hd-can',can); box.querySelectorAll('.s-stop').forEach((e,i)=>e.classList.toggle('s-sel',can&&i===k&&(side==='load'||tab==='hold')));
  $('#pnWay').classList.toggle('hd-off',tab!=='time'); $('#hdHold').classList.toggle('hd-off',tab!=='hold'); $('#pnMap').classList.toggle('hd-off',side!=='map'); $('#hdLoad').classList.toggle('hd-off',side!=='load');
  $('#hdT').textContent=tab==='hold'?'The Hold':'Time Along the Route'; $('#pnTick').style.display=can?'none':''; $('#pnBr').style.display=can?'none':''; if(side==='load') $('#pnBt').textContent=`${k+1}\u2002${planName(d.stops[k].name)}`;
  const put=(q,h)=>{ const e=$(q); if(e.dataset.h!==h){ e.dataset.h=h; e.innerHTML=h; } }; if(document.activeElement&&document.activeElement.id==='hdIn') return;
  put('#hdHold',can?hdPanel(d,k):''); put('#hdLoad',can?hdLoad(d,k):'');
  if(can&&d.hold.ship&&d.hold.stops.length&&box.querySelectorAll){ const cap=d.hold.ship.scu; box.querySelectorAll('.s-ct').forEach((e,i)=>{ const b=e.querySelector('b.s-hs'); if(b) b.classList.toggle('hd-w',cap!=null&&d.hold.stops[i]&&d.hold.stops[i].scu>cap); }); }
}
document.addEventListener('click',e=>{
  if(section!=='plan'||!PLN||!PLN.hold) return; const t=k=>e.target.closest(`[data-${k}]`), ask=v=>plnDo({do:'hold',cls:PLN.hold.ship.cls,scu:v}).then(r=>{ HD.err=r; planDraw(); }); let b;
  if(b=t('hdtab')) HD.tab=b.dataset.hdtab; else if(b=t('hdside')) HD.side=b.dataset.hdside; else if(b=t('hdk')) HD.id=PLN.stops[+b.dataset.hdk].id;
  else if(b=t('hdscu')) return void ask(+b.dataset.hdscu); else if(t('hdtype')){ const q=$('#hdIn'), v=q.value; q.blur(); return void ask(v===''?null:+v); }
  else if(!PLV.order&&!e.target.closest('a,button')&&(b=e.target.closest('#pnRows .s-stop'))){ HD.id=PLN.stops[[...document.querySelectorAll('#pnRows .s-stop')].indexOf(b)].id; HD.side='load'; HD.tab='hold'; }
  else return; planDraw();
});
"""
