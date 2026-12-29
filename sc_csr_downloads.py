"""Settings > Downloads: styles and script. The numbers come from /api/models (sc_downloads.py), once when the page opens and once a
second while something is downloaded and the page is in view."""

DOWNLOADS_CSS = r"""
#set-downloads{--k-ships:#c8703f;--k-armor:#8fa3b5;--k-fps:#5f7689;--k-guns:#b9a27e;--k-pictures:#6f8f7d;--k-kestrel:#4c5a68}
.dl{display:grid;gap:.9rem}.dl[aria-busy=true]{opacity:.6}.dl .bx{min-width:0;padding:.8rem 1rem;border-radius:3px;background:var(--card);box-shadow:inset 0 0 0 1px var(--l1)}.dl .m{color:var(--lb)}.dl [hidden]{display:none!important}
.dl-top{display:flex;justify-content:space-between;align-items:baseline;gap:.2rem 1rem;flex-wrap:wrap;margin-bottom:.6rem}.dl-top b{font-size:1.25rem;font-weight:var(--w-strong)}
.dl-bar{display:flex;gap:1px;height:.7rem;border-radius:2px;overflow:hidden;background:var(--l1)}.dl-bar i{flex:none;min-width:2px}
.dl-lg{display:flex;flex-wrap:wrap;gap:.3rem 1.1rem;margin-top:.55rem;color:var(--lb);font-size:.86rem}.dl-lg i{display:inline-block;width:.6rem;height:.6rem;border-radius:1px;margin-right:.4rem}
.dl table{width:100%;border-collapse:collapse;font-size:.94rem}.dl td,.dl th{padding:.5rem .4rem;border-top:1px solid var(--l1);text-align:left;font-weight:var(--w-text)}.dl th{padding-top:0;border:0;color:var(--lb);font-size:.84rem}
.dl .r{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}.dl .s-btn{margin:0;min-width:6.4rem;padding:0 .6rem;white-space:nowrap}.dl td.b{width:7rem}.dl .s-btn.y{color:var(--accent-text);box-shadow:inset 0 0 0 1px var(--accent-hi)}
.dl-msg{padding-top:.6rem;border-top:1px solid var(--l1)}.dl-msg:empty{display:none}
.dl-set{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:.65rem 1rem;align-items:center}.dl-set select{height:1.9rem;width:9.5rem;font-size:.94rem;background:var(--chev) no-repeat right .8rem center,var(--wellbg)}.dl-ask{grid-column:1/-1;display:flex;justify-content:flex-end;align-items:center;gap:.6rem}
.dl .sw{appearance:none;justify-self:end;position:relative;flex:none;margin:0;width:2.1rem;height:1.1rem;border-radius:1rem;background:var(--l3);cursor:pointer}.dl .sw::after{content:"";position:absolute;left:.15rem;top:.15rem;width:.8rem;height:.8rem;border-radius:50%;background:#fff;transition:left .12s}
.dl .sw:checked{background:var(--accent-hi)}.dl .sw:checked::after{left:1.15rem}.dl-ft{display:flex;justify-content:flex-end;flex-wrap:wrap;gap:.6rem}
@media(max-width:560px){
  .dl .bx{padding:.7rem .8rem}.dl tr{display:grid;grid-template-columns:minmax(0,1fr) 5.2rem 5.2rem;gap:.35rem .4rem;padding:.5rem 0;border-top:1px solid var(--l1)}.dl tr:first-child{border:0;padding-top:0}.dl td,.dl th{padding:0;border:0}
  .dl td.b{width:auto}.dl td.b:nth-of-type(4){grid-column:1;text-align:left}.dl td.b:nth-of-type(5){grid-column:2/4}.dl th.b{display:none}
}
@media(max-width:480px){.set-tabs{grid-template-columns:repeat(3,minmax(0,1fr))}.set-tabs button{height:46px}}
"""

DOWNLOADS_JS = r"""
// ---- Settings > Downloads ----
const DL_KINDS=[['ships','3D Ships and Paints'],['armor','3D Armor'],['fps','3D FPS Weapons'],['guns','3D Ship Guns and Components'],['pictures','Pictures'],['kestrel','Kestrel Models']];
const dlMB=n=>fmt(n>0?Math.max(1,Math.round(n/1e6)):0)+' MB', dlSize=n=>n<999.5e6?dlMB(n):(n/1e9).toFixed(1).replace(/\.0$/,'')+' GB';
let DL=null, dlT=0, dlAsk=null, dlNote='', dlBusy=false;
/* the line under the table */
function dlText(m,note){
  if(m.paused) return 'Paused, game is running';
  const e=m.error||{};
  return note||{limit:`Size limit is ${dlSize((m.limit||0)*1e6)}, ${dlSize(e.need||0)} needed.`,space:`Not enough space on ${m.drive||'the drive'}${e.need?`, ${dlSize(e.need)} needed`:''}.`,offline:'No connection to GitHub, try again later.'}[e.why]||'';
}
/* the two buttons of a row: [text, what it does or '' for plain text, disabled, warning] */
function dlButtons(k,r,m,ask){
  if(ask===k) return [[`Remove ${dlMB(r.frees)}?`,'remove',false,true],['Cancel','no']];
  return [m.queue.includes(k)?['Stop','stop']:r.full?['Complete','']:['Download','start',!r.of],['Remove','ask',!r.frees]];
}
function dlBuild(){
  const box=$('#dlRows'); if(box.children.length>1) return;
  const el=(tag,cls,txt)=>{ const e=document.createElement(tag); if(cls) e.className=cls; if(txt) e.textContent=txt; return e; };
  for(const [k,name] of [['mine','Flown Ships'],...DL_KINDS]){
    const tr=el('tr'); tr.dataset.k=k; tr.append(el('td','',name),el('td','r'),el('td','r'));
    for(const n of [0,1]){ const td=el('td','r b'), b=el('button','s-btn s'), s=el('span','m'); b.type='button'; b.dataset.n=n; td.append(b,s); tr.append(td); }
    box.append(tr);
    if(k==='mine') continue;
    const i=el('i'); i.dataset.k=k; i.title=name; i.style.background=`var(--k-${k})`; $('#dlBar').append(i);
    const l=el('span'), c=el('i'); c.style.background=`var(--k-${k})`; l.append(c,name); $('#dlLegend').append(l);
  }
}
function dlShow(m){
  if(m) DL=m; if(!DL||!DL.rows) return; m=DL; dlBuild();
  const lim=(m.limit||0)*1e6, all=Math.max(lim||m.of,m.used,1), put=(e,t)=>{ if(e.textContent!==t) e.textContent=t; };
  put($('#dlUsed'),dlSize(m.used)); put($('#dlOf'),`of ${dlSize(lim||m.of)}`); put($('#dlFree'),m.free==null?'':`${dlSize(m.free)} free${m.drive?' on '+m.drive:''}`);
  for(const i of $('#dlBar').children){ const b=m.bar[i.dataset.k]; i.hidden=!b; i.style.width=b/all*100+'%'; }
  $('#dlRows').querySelectorAll('tr[data-k]').forEach(tr=>{
    const k=tr.dataset.k, r=m.rows[k], c=tr.children; tr.hidden=k==='mine'&&!m.ships;
    if(k==='mine') put(c[0],`Flown Ships, ${fmt(m.ships)}`);
    put(c[1],dlMB(r.have)); put(c[2],dlMB(r.of));
    dlButtons(k,r,m,dlAsk).forEach(([t,act,off,warn],n)=>{ const [b,s]=c[3+n].children; b.hidden=!act; s.hidden=!!act; put(act?b:s,t); b.dataset.do=act; b.disabled=!!off||dlBusy; b.classList.toggle('y',!!warn); b.setAttribute('aria-label',`${t}, ${c[0].textContent}`); });
  });
  put($('#dlMsg'),dlText(m,dlNote));
  $('#mdlOn').checked=m.on; $('#mdl3d').checked=m.show; $('#dlPause').checked=m.pause; if($('#dlAsk').hidden){ $('#dlLimit').value=m.limit||''; $('#dlDays').value=m.days||''; }
  const [a,b]=$('#dlAll').children, q=m.queue.length, ask=dlAsk==='all';
  put(a,ask?`Remove ${dlSize(m.used)}?`:'Remove All'); a.dataset.do=ask?'remove':'ask'; a.disabled=!m.used||dlBusy; a.classList.toggle('y',ask);
  put(b,ask?'Cancel':q?'Stop':`Download All, ${dlSize(m.of)}`); b.dataset.do=ask?'no':q?'stop':'start'; b.disabled=dlBusy||!ask&&!q&&m.full;
  $('#set-downloads .dl').setAttribute('aria-busy',dlBusy);
  dlWait();
}
const dlOpen=()=>!document.hidden&&!!$('#set-downloads').offsetParent;
function dlWait(){ clearTimeout(dlT); dlT=0; if(DL&&DL.queue.length&&dlOpen()) dlT=setTimeout(dlLoad,1000); }
function dlLoad(){ clearTimeout(dlT); dlT=0; if(SERVED) fetch('/api/models').then(r=>r.json()).then(dlShow).catch(dlWait); }
function dlPost(what,body){
  dlBusy=true; dlNote=''; dlShow();
  return fetch('/api/models/'+what,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(body||{})}).then(r=>r.json()).catch(()=>({})).then(r=>{
    dlBusy=false; dlNote=r.in_use?`${fmt(r.in_use)} ${r.in_use===1?'file':'files'} in use, not removed.`:r.models?'':'CSR is not running. Start it again.'; dlShow(r.models); return r; });
}
function dlDo(k,what){
  if(what==='ask'||what==='no'){ dlAsk=what==='ask'?k:null; dlShow(); return; }
  dlAsk=null; dlPost(what,{kind:k});
}
$('#dlRows').onclick=e=>{ const b=e.target.closest('button'); if(b) dlDo(b.closest('tr').dataset.k,b.dataset.do); };
$('#dlAll').onclick=e=>{ const b=e.target.closest('button'); if(b) dlDo('all',b.dataset.do); };
/* a smaller limit or fewer days take something right away: asks once */
let dlNew=null;
function dlSet(c,sure){ dlNew=c; $('#dlAsk').hidden=true; dlPost('set',sure?{...c,sure:true}:c).then(r=>{ if(!r.ask) return; $('#dlAskT').textContent=`Remove ${dlSize(r.ask)}?`; $('#dlAsk').hidden=false; for(const [k,id] of [['limit','#dlLimit'],['days','#dlDays']]) if(k in c) $(id).value=c[k]||''; }); }
for(const [k,id] of [['limit','#dlLimit'],['days','#dlDays']]) $(id).onchange=e=>{ const v=+e.target.value||null; $('#dlAsk').hidden=true; dlShow(); e.target.value=v||''; dlSet({[k]:v}); };
$('#dlYes').onclick=()=>dlSet(dlNew,true); $('#dlNo').onclick=()=>{ $('#dlAsk').hidden=true; dlShow(); };
$('#dlPause').onchange=e=>dlPost('set',{pause:e.target.checked});
$('#mdlOn').onchange=e=>dlPost(e.target.checked?'on':'off');
$('#mdl3d').onchange=e=>dlPost(e.target.checked?'3d-on':'3d-off').then(()=>shSwitched());
document.addEventListener('visibilitychange',()=>{ if(dlOpen()) dlLoad(); });
"""
