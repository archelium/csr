"""The Trades tab on Economy: styling and script, on top of sc_csr_pages2.py. The numbers come from sc_trades.page(),
only the marks set by hand ("For Own Use", "Cargo Lost") are applied here. Every class and function starts with "tr"."""

TRADES_CSS = r"""
.tr-list{flex:1;min-height:0;overflow:auto;display:flex;flex-direction:column;padding:0 .2rem 0 1px;scrollbar-width:thin;scrollbar-color:var(--ln) transparent}
.tr-r{display:grid;grid-template-columns:7rem 10.3rem minmax(0,1fr) 7.5rem;gap:0 1.05rem;align-items:center;flex:1 0 7.2rem;max-height:11.5rem;border-top:1px solid var(--rule);box-shadow:inset 0 1px 0 var(--hi2)}.tr-r:first-child,.tr-s:first-child{border:0;box-shadow:none}
.tr-r .s-slot{width:7rem;height:6rem}.tr-r b.n{font-size:1.25rem;display:block;margin-bottom:.2rem}.tr-r small,.tr-s small{color:var(--lb);font-size:.84rem;display:block}.tr-r .s-r small{white-space:nowrap}.tr-r .r{font-size:1.55rem;line-height:1.15;display:block;white-space:nowrap}
.tr-b{height:1.25rem;border-radius:2px;background:var(--wellbg);box-shadow:var(--well);display:flex;gap:2px;overflow:hidden;margin:.45rem 0 .4rem}.tr-b i,.tr-k i{display:block;background:var(--bar0)}.tr-b .p,.tr-k .p{background:var(--bar1)}.tr-b .l,.tr-k .l{background:var(--bad)}
.tr-n{display:flex;justify-content:space-between;gap:.8rem;font-size:.84rem;color:var(--lb);white-space:nowrap}.tr-n b{color:var(--tx)}
.tr-s{display:grid;grid-template-columns:3.6rem minmax(0,1fr) auto;gap:.3rem .8rem;align-items:center;flex:none;min-height:3.05rem;border-top:1px solid var(--rule);box-shadow:inset 0 1px 0 var(--hi2)}.tr-s .s-slot{width:3.6rem;height:2.5rem}
.tr-s .bt{grid-column:1/-1;display:flex;gap:.5rem;justify-content:flex-end;padding:.1rem 0 .5rem}.tr-k{display:inline-flex;gap:.45rem;align-items:center;margin-left:1.1rem}.tr-k i{width:.7rem;height:.7rem;border-radius:2px}
.tr-f{padding-top:.45rem;flex:none}
@media(max-width:900px){.tr-r{grid-template-columns:4.5rem minmax(0,1fr) auto;gap:.5rem .8rem;padding:.8rem 0;max-height:none;flex:none}.tr-r .s-slot{width:4.5rem;height:3.8rem}.tr-r .w{grid-column:1/-1;order:3}.tr-r .r{font-size:1.25rem}.tr-list{overflow:visible}}
"""

TRADES_JS = r"""
// ==== economy, trades ====
const TR={own:false,found:false};
const trKey=()=>csrOf().key||'', trMarks=()=>prefGet('trades','csr_trades')[trKey()]||{};
// shown at once, saved one change at a time so a page left open can't write over newer marks
function trMark(ids,m){
  const all={...prefGet('trades','csr_trades')}, mine={...(all[trKey()]||{})}; ids.forEach(id=>m?mine[id]=m:delete mine[id]); all[trKey()]=mine;
  if(!PREFS) return void prefSet('trades','csr_trades',all); PREFS.trades=all;
  fetch('/api/trades',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({key:trKey(),ids,mark:m})}).then(r=>r.json()).then(r=>{ if(r.ok){ PREFS.trades[trKey()]=r.marks; if(section==='economy') redraw(); } }).catch(()=>{});
}
const trPic=e=>p2Item(e.n,e.c), trQ=q=>`${fmt(q>=10?Math.round(q):q)} SCU`, trK=v=>Math.abs(v)>=1e6?`${(v/1e6).toFixed(1)}M`:Math.abs(v)>=1e4?`${fmt(Math.round(v/1000))}k`:fmt(Math.round(v)), trSign=v=>(v<0?'\u2212':'+')+fmt(Math.abs(v));
const trMin=s=>s<5400?`${Math.max(1,Math.round(s/60))} min`:`${(s/3600).toFixed(1)} h`, trPlace=n=>esc((n||'Unknown Place').replace(/ Station$/,'')), trHour=(v,s)=>v*3600/Math.max(60,s);
// the same goods in one line, most money first
function trGroup(L,k){ const by={}; L.forEach(e=>{ const g=by[e.n]=by[e.n]||{n:e.n,c:e.c,v:0,q:0,k:0,ids:[]}; g.v+=e[k]; g.q+=e.q; g.k++; if(e.mark) g.ids.push(e.id); }); return Object.values(by).sort((a,b)=>b.v-a.v); }
function trBody(){
  const D=csrOf().trades; if(!D) return p2Empty('Shows After the First Buy or Sale at a Commodity Terminal','max-height:none;flex:1');
  const M=trMarks(), on=e=>inScope(e.patch), left=D.left.filter(on).map(e=>({...e,mark:M[e.id]})), lost=left.filter(e=>e.mark==='lost'), wait=left.filter(e=>!e.mark&&e.traded), own=trGroup(left.filter(e=>e.mark==='use'||!e.mark&&!e.traded),'cost'), found=trGroup(D.found.filter(on),'got'), trades=D.trades.filter(on);
  const rows=trades.map(e=>({...e,win:e.got-e.cost})).concat(lost.map(e=>({...e,got:0,win:-e.cost,gone:1}))).sort((a,b)=>a.at<b.at?1:-1), sum=(L,k)=>L.reduce((a,e)=>a+e[k],0), win=sum(rows,'win'), cost=sum(rows,'cost'), secs=sum(trades,'secs'), best=trades.length?rows.filter(e=>!e.gone).reduce((a,b)=>b.win>a.win?b:a):null, mx=Math.max(1,...rows.map(e=>Math.max(e.got,e.cost))), n=rows.length;
  const row=e=>`<div class="tr-r">${trPic(e)}<div style="min-width:0"><b class="n s-cutoff" title="${attrEsc(e.n)}">${esc(e.n)}</b><small class="s-cutoff">${trQ(e.q)}${e.ship?`, ${esc(e.ship)}`:''}</small><small>${dayLong(e.at)}</small></div>`+
    `<div class="w" style="min-width:0"><div class="s-cutoff" style="font-size:.87rem">${trPlace(e.frm)} <span class="s-m">${e.gone?'':'to'}</span> ${e.gone?'':trPlace(e.to)}</div><div class="tr-b"><i style="width:${(Math.min(e.cost,e.got)/mx*100).toFixed(1)}%"></i><i class="${e.win<0?'l':'p'}" style="width:${(Math.abs(e.win)/mx*100).toFixed(1)}%"></i></div>`+
    `<div class="tr-n"><span>Bought <b>${fmt(e.cost)}</b></span>${e.gone?'<span>Cargo Lost</span>':`<span>${trMin(e.secs)}</span><span>Sold <b>${fmt(e.got)}</b></span>`}</div></div><div class="s-r"><b class="r ${e.win<0?'s-bad':''}">${trSign(e.win)}</b>${e.gone?`<button type="button" class="s-btn s" data-trmark="" data-trid="${attrEsc(e.id)}" style="margin-top:.35rem">Undo</button>`:`<small>${trK(trHour(e.win,e.secs))} per Hour</small>`}</div></div>`;
  const line=(e,s,v,more)=>`<div class="tr-s">${trPic(e)}<div style="min-width:0"><b class="s-cutoff" style="display:block" title="${attrEsc(e.n)}">${esc(e.n)}</b><small class="s-cutoff">${s}</small></div><b class="s-n">${fmt(v)}</b>${more||''}</div>`;
  const btn=(id,m,t)=>`<button type="button" class="s-btn s" data-trmark="${m}" data-trid="${attrEsc(id)}">${t}</button>`;
  const group=(L,key,w,top)=>L.length?`<div class="tr-list">${(TR[key]?L:L.slice(0,top)).map(g=>line(g,`${plural(g.k,w)}, ${trQ(g.q)}`,g.v,TR[key]&&g.ids.length?`<div class="bt">${btn(g.ids.join(' '),'','Undo')}</div>`:'')).join('')}</div>${L.length>top||TR[key]?`<div class="tr-f"><button type="button" class="s-btn s" data-trall="${key}">${TR[key]?'Show Less':`All ${fmt(L.length)} Goods`}</button></div>`:''}`:p2Empty('Nothing Here in This Period');
  const lead=`<div class="s-plate p2-lead" style="flex:none">${p2Kp([[fmt(win).replace('-','\u2212'),'Trade Profit, aUEC'],[trades.length,'Trades',n?trQ(sum(trades,'q')):''],[cost?`${Math.round(win/cost*100)} %`.replace('-','\u2212'):null,'Profit on Cost',cost?`${fmt(cost)} aUEC Bought`:''],[secs?trK(trHour(sum(trades,'got')-sum(trades,'cost'),secs)):null,'Profit per Hour','From Buy to Sale'],[best?esc(best.n):null,'Best Trade',best?trSign(best.win):'']],'big wide')}</div>`;
  const key=`<span><span class="tr-k"><i></i>Cost</span><span class="tr-k"><i class="p"></i>Profit</span>${rows.some(e=>e.win<0)?'<span class="tr-k"><i class="l"></i>Loss</span>':''}</span>`;
  return lead+`<div class="s-grid s-fill s-dn" style="grid-template-columns:minmax(0,2.12fr) minmax(0,1fr)">${secBox('Trades',key,n?`<div class="tr-list">${rows.map(row).join('')}</div>`:p2Empty('No Trades in This Period','max-height:none;flex:1'))}<div class="s-col">`+
    secBox('Not Sold Yet','aUEC Paid',wait.length?`<div class="tr-list" style="flex:0 1 auto">${wait.map(e=>line(e,`${trQ(e.q)}, ${trPlace(e.frm)}`,e.cost,`<div class="bt">${btn(e.id,'use','For Own Use')}${btn(e.id,'lost','Cargo Lost')}</div>`)).join('')}</div>`:'<div class="s-m" style="padding:.5rem 0">Nothing Open</div>','flex:0 0 auto;max-height:14rem')+
    secBox('Bought for Own Use',own.length?`${fmt(sum(own,'v'))} aUEC`:'',group(own,'own','Buy',5),'flex:1 1 0')+secBox('Sold Without Buying',found.length?`${fmt(sum(found,'v'))} aUEC`:'',group(found,'found','Sale',2),TR.found?'flex:1 1 0':'flex:none')+'</div></div>';
}
document.addEventListener('click',e=>{
  if(section!=='economy') return; const m=e.target.closest('[data-trmark]'), a=e.target.closest('[data-trall]');
  if(m){ trMark(m.dataset.trid.split(' '),m.dataset.trmark); redraw(); }
  else if(a){ TR[a.dataset.trall]=!TR[a.dataset.trall]; redraw(); }
});
"""
