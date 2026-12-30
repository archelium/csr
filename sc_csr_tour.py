"""The tour: seven short steps along the menu, a ring round the real element and a small window beside it.

It opens by itself after the first page's Start Tour, and from the menu behind the account name.
csr_config.json keeps "tour": "open" until it is finished or skipped, then "done".
"""

TOUR_CSS = r"""
.tour-b{position:fixed;inset:0;z-index:7000}
.tour-r{position:fixed;z-index:7001;pointer-events:none;border-radius:4px;box-shadow:0 0 0 2px var(--accent-hi),0 0 1.1rem .2rem rgba(221,148,104,.45),0 0 0 200vmax rgba(6,8,10,.5);transition:left .25s ease,top .25s ease,width .25s ease,height .25s ease}
[data-theme=light] .tour-r{box-shadow:0 0 0 2px var(--accent),0 0 1.1rem .2rem rgba(185,98,47,.35),0 0 0 200vmax rgba(28,36,44,.45)}
.tour{position:fixed;z-index:7002;box-sizing:border-box;padding:1.1rem 1.25rem 1.15rem;background:var(--plate);color:var(--tx);border-radius:3px;box-shadow:0 0 0 1px var(--accent-hi),var(--menu-shadow);transition:top .25s ease}
.tour::before{content:"";position:absolute;left:-.42rem;top:var(--ty,2rem);width:.75rem;height:.75rem;background:inherit;box-shadow:-1px 1px 0 var(--accent-hi);transform:translateY(-50%) rotate(45deg)}
.tour h2{margin:0;font-size:1.2rem;font-weight:var(--w-strong);letter-spacing:0;text-transform:none;color:var(--tx)}
.tour p{margin:.4rem 0 1.1rem;color:var(--lb);font-size:1rem;line-height:1.5}
.tour div{display:flex;align-items:center;gap:.6rem}.tour small{margin-right:auto;color:var(--lb);font-size:.92rem;font-variant-numeric:tabular-nums;white-space:nowrap}
.tour button:focus-visible{outline:2px solid var(--accent-hi);outline-offset:2px}
@media(prefers-reduced-motion:reduce){.tour-r,.tour{transition:none}}
"""

TOUR_JS = r"""
// ---- the tour. FIRST_RUN is {tour, first} from csr_config.json, null in a page opened as a file
const FIRST_RUN=null/*__TOUR__*/;
const TOUR=[
  ['next','What\u2019s Next','The blueprints you track, and the missions that bring you closer to them.',['[data-sec=next]']],
  ['blueprints','Blueprints','Every blueprint, what it needs and which mission gives it. Track one to see it in What\u2019s Next.',['[data-sec=blueprints]']],
  ['plan','Mission Plan','Your accepted missions in the best order, with stops and cargo. The route can be shown on Kestrel.',['[data-sec=plan]']],
  ['loadouts','Loadouts','Put components and guns on a ship and compare the stats. Share a loadout by code.',['[data-sec=loadouts]']],
  ['overview','Record','What you have done so far is in Career. Crashes and your PC are in Game and PC.',['[data-fold=career]','#nav-career','[data-fold=pc]','#nav-pc']],
  ['overview','Kestrel K-7','Ship status, map and missions, live on a tablet or phone. Open it here and scan the code to connect.',['#navKestrel']],
  ['overview','Alerts and Settings','Accounts and this tour are behind your name. The last line is the version, a click shows What\u2019s New.',['#bellWrap','#dataBtn','#scopeBtn','#verLine']]];
let TOU=null;
// only what is in view of a part of the menu that scrolls
const trBox=s=>s.map(q=>$(q)).filter(Boolean).map(e=>{ const r=e.getBoundingClientRect(), n=e.closest('#nav'), v=n&&n.getBoundingClientRect(), top=v?Math.max(r.top,v.top):r.top, bottom=v?Math.min(r.bottom,v.bottom):r.bottom; return {left:r.left,right:r.right,width:r.width,top,bottom,height:Math.max(0,bottom-top)}; }).filter(r=>r.width&&r.height);
const trBusy=()=>!!document.querySelector('#csrTerm.on,.modal-back.on,.modal-back.open,#mainHint.on,.kpop.on');
function tourOpen(){
  if(TOU||trBusy()) return false;
  const steps=TOUR.filter(s=>s[3].some(q=>{ const e=$(q); return e&&e.getClientRects().length; })); if(!steps.length) return false;
  openScope(false); if(typeof bellMenu==='function') bellMenu(false); menuMoved(false);
  const mk=c=>{ const d=document.createElement('div'); d.className=c; document.body.append(d); return d; };
  TOU={steps,i:0,from:section,focus:document.activeElement,back:mk('tour-b'),ring:mk('tour-r'),win:mk('tour')};
  const w=TOU.win; w.setAttribute('role','dialog'); w.setAttribute('aria-modal','true'); w.setAttribute('aria-labelledby','trT'); w.setAttribute('aria-describedby','trP');
  w.innerHTML='<h2 id="trT"></h2><p id="trP" aria-live="polite"></p><div><small id="trN"></small><button class="mbtn" id="trSkip" type="button">Skip</button><button class="mbtn go" id="trNext" type="button">Next</button></div>';
  $('#trSkip').onclick=tourEnd; $('#trNext').onclick=()=>tourStep(1);
  const app=$('.app'); if(app) app.inert=true;
  document.addEventListener('keydown',tourKey,true); addEventListener('resize',tourPlace);
  TOU.tick=setInterval(tourPlace,200); tourShow(); return true;
}
function tourShow(){
  const s=TOU.steps[TOU.i], last=TOU.i===TOU.steps.length-1;
  if(s[0]&&SECTIONS[s[0]]&&section!==s[0]) gotoSec(s[0]);
  $('#trT').textContent=s[1]; $('#trP').textContent=innerWidth>900?s[2]:s[2].replace('behind your name','in the bottom row'); $('#trN').textContent=(TOU.i+1)+' of '+TOU.steps.length;
  $('#trNext').textContent=last?'Done':'Next'; $('#trSkip').hidden=last; $('#trSkip').style.display=last?'none':'';
  s[3].map(q=>$(q)).filter(Boolean).reverse().forEach(e=>e.scrollIntoView({block:'nearest'}));
  tourPlace(); $('#trNext').focus({preventScroll:true});
}
// the menu is drawn again with every page and with new alerts, the ring follows it
function tourPlace(){
  if(!TOU) return;
  const R=trBox(TOU.steps[TOU.i][3]); if(!R.length) return;
  const l=Math.max(3,Math.min(...R.map(r=>r.left))-4), t=Math.min(...R.map(r=>r.top))-4, r=Math.max(...R.map(r=>r.right))+4, b=Math.max(...R.map(r=>r.bottom))+4;
  const px=(e,o)=>{ for(const k in o){ const v=Math.round(o[k])+'px'; if(e.style[k]!==v) e.style[k]=v; } };
  const em=parseFloat(getComputedStyle(document.documentElement).fontSize), left=r+em, w=TOU.win;
  px(TOU.ring,{left:l,top:t,width:r-l,height:b-t}); px(w,{left,width:Math.min(22*em,innerWidth-left-12)});
  const h=w.offsetHeight, mid=(t+b)/2, top=Math.max(12,Math.min(mid-h/2,innerHeight-h-12));
  px(w,{top}); w.style.setProperty('--ty',Math.round(Math.max(18,Math.min(h-18,mid-top)))+'px');
}
function tourStep(d){ if(!TOU) return; const i=TOU.i+d; if(i>=TOU.steps.length) return tourEnd(); if(i>=0){ TOU.i=i; tourShow(); } }
function tourEnd(){
  if(!TOU) return; const {from,focus}=TOU; clearInterval(TOU.tick);
  document.removeEventListener('keydown',tourKey,true); removeEventListener('resize',tourPlace);
  TOU.back.remove(); TOU.ring.remove(); TOU.win.remove(); TOU=null;
  const app=$('.app'); if(app) app.inert=false;
  if(section!==from) gotoSec(from);
  const f=focus&&focus!==document.body&&focus.isConnected&&focus.getClientRects().length?focus:$('#scopeBtn'); if(f) f.focus({preventScroll:true});
  if(SERVED) fetch('/api/tour',{method:'POST',keepalive:true,headers:{'Content-Type':'application/json'},body:'{"state":"done"}'}).catch(()=>{});
}
function tourKey(e){
  if(!TOU) return;
  const go={Escape:()=>tourEnd(),ArrowRight:()=>{ if(TOU.i<TOU.steps.length-1) tourStep(1); },ArrowLeft:()=>tourStep(-1)}[e.key];
  if(go){ e.preventDefault(); e.stopPropagation(); go(); return; }
  if(e.key==='Tab'){ const B=[...TOU.win.querySelectorAll('button')].filter(b=>!b.hidden), i=B.indexOf(document.activeElement); e.preventDefault(); e.stopPropagation(); B[(i+(e.shiftKey?-1:1)+B.length)%B.length].focus(); }
}
$('#tourBtn').onclick=()=>tourOpen();
// after the first page: once CSR answers and no other window is open
if(FIRST_RUN&&FIRST_RUN.tour==='open') setTimeout(function wait(){ if(!SERVED||document.hidden||!tourOpen()) setTimeout(wait,300); },300);
"""
