"""Asking before something is deleted, cleared or replaced. A small popup at the button that was clicked, for all pages of CSR, and a light form
for a part in a slot.

sureAsk({t: title, n: what goes, by name, b: a line, lost: it can't be undone, go: the button. Copper means go ahead: Delete, Remove, Discard and what is lost have a yes in a red outline}, run, no, mid): run() after a yes, no() after Cancel.
With {mid: 'Discard'} a third button stands between Cancel and the yes, mid() after it: Save, Discard, Cancel.
It stands at the button of the click it comes from. at: another element, for a menu that closes or an answer that comes later. at: null, or no
click at all: a window in the middle.
sureTwice(button, 'Remove?', run): the button asks in its own place for a few seconds, a second click runs it, anything else cancels.
What takes nothing away doesn't ask: closing, a search, a filter, a switch that goes back with the same click.
"""

SURE_CSS = r"""
/* ==== are you sure ==== */
#sureModal{z-index:200}
/* .mb is also a mount in Loadouts, a window's text has no box */
.modal .mb{background:none;box-shadow:none;border-radius:0}#sureModal.at.on{display:block}#sureModal.at{padding:0;background:none;backdrop-filter:none;pointer-events:none}#sureModal.at .modal{position:absolute;box-sizing:border-box;pointer-events:auto;width:max-content;min-width:12rem;max-width:min(21rem,calc(100vw - 16px));padding:.8rem .9rem .85rem;text-align:left;box-shadow:inset 0 0 0 1px var(--l3),var(--menu-shadow)}
#sureModal.at .mh{font-size:1rem;margin:0 0 .15rem}#sureModal.at .mb{font-size:.9rem;line-height:1.4;margin:0 0 .75rem}#sureModal.at .mb:empty{display:none}#sureModal.at .mb p+p{margin-top:.1rem}#sureModal.at .mactions{justify-content:flex-end;gap:.45rem}#sureModal.at .mbtn{padding:.4rem .85rem;font-size:.9rem}@media(pointer:coarse){#sureModal.at .mbtn{padding:.65rem 1.1rem}}
#sureMid[hidden]{display:none}#sureModal #sureGo.bad{background:none;border-color:transparent;color:var(--bad);box-shadow:inset 0 0 0 1px var(--bad)}#sureModal #sureGo.bad:hover{background:color-mix(in srgb,var(--bad) 14%,transparent)}#sureModal .nm{color:var(--tx);font-weight:var(--w-strong);overflow-wrap:anywhere}#sureModal .mb p{margin:0}#sureModal .mb p+p{margin-top:.35rem}
.hx-a button.sure,.gr .hx-a button.sure{width:auto;padding:0 .6rem;white-space:nowrap;font-size:.82rem;font-weight:var(--w-strong);color:var(--bad);background:var(--menu-bg);box-shadow:inset 0 0 0 1px var(--bad)}.s-btn.sure{color:var(--bad)}
"""

SURE_JS = r"""
// ==== are you sure ====
// where the popup goes. a: the button {l,t,r,b}, w and h: its size, gx: the middle of its yes button, W and H: the window. Below the button, else above, else
// beside it, never over it. The yes button comes as near to the middle of the button as the window allows
function surePlace(a,w,h,gx,W,H,gap=8,m=8){
  const in_=(v,s,S)=>Math.max(m,Math.min(v,S-s-m)), x=in_((a.l+a.r)/2-gx,w,W), y=in_((a.t+a.b)/2-h/2,h,H);
  if(a.b+gap+h<=H-m) return {x,y:a.b+gap}; if(a.t-gap-h>=m) return {x,y:a.t-gap-h}; if(a.r+gap+w<=W-m) return {x:a.r+gap,y}; if(a.l-gap-w>=m) return {x:a.l-gap-w,y};
  return {x,y:H-a.b>a.t?H-h-m:m}; }
// what is left of a button in the window and in every list it is scrolled in, null when nothing is
function sureSeen(e){ if(!e||!e.isConnected||!e.getClientRects().length) return null; const q=e.getBoundingClientRect(), r={l:Math.max(0,q.left),t:Math.max(0,q.top),r:Math.min(innerWidth,q.right),b:Math.min(innerHeight,q.bottom)};
  for(let p=e.parentElement;p&&p!==document.body&&p!==document.documentElement;p=p.parentElement){ const c=getComputedStyle(p); if(c.position==='fixed') break; if(c.overflowX==='visible'&&c.overflowY==='visible') continue; const o=p.getBoundingClientRect(); r.l=Math.max(r.l,o.left); r.t=Math.max(r.t,o.top); r.r=Math.min(r.r,o.right); r.b=Math.min(r.b,o.bottom); }
  return r.r-r.l>2&&r.b-r.t>2?r:null; }
const SURE={hit:null,at:null,open:0,eat:0,sec:'',watch:0,run:null,no:null,mid:null,from:null,b:null,was:null,t:0};
const sureOn=()=>{ const m=$('#sureModal'); return m&&m.classList.contains('on')?m:null; };
function sureAsk(o,run,no,mid){
  sureOff(); let m=$('#sureModal'); if(!m){ m=document.createElement('div'); m.id='sureModal'; m.className='modal-back';
    m.innerHTML='<div class="modal" role="alertdialog" aria-modal="true" aria-labelledby="sureT" aria-describedby="sureB"><div class="mh" id="sureT"></div><div class="mb" id="sureB"></div><div class="mactions"><button class="mbtn ghost" id="sureNo" type="button">Cancel</button><button class="mbtn ghost" id="sureMid" type="button"></button><button class="mbtn go" id="sureGo" type="button"></button></div></div>';
    // what is open below stays open: its own listeners don't hear these clicks
    m.addEventListener('mousedown',e=>e.stopPropagation()); m.addEventListener('click',e=>{ e.stopPropagation(); if(e.target===m||e.target.closest('#sureNo')) sureShut(false); else if(e.target.closest('#sureMid')) sureShut('mid'); else if(e.target.closest('#sureGo')) sureShut(true); }); document.body.append(m); }
  // the button of the click. In a menu that is closed by now: the menu's own button
  let at=o.at===undefined?SURE.hit:o.at; if(at&&!sureSeen(at)){ const M=at.isConnected&&at.closest('[id]'), b=M&&document.querySelector(`[aria-controls="${M.id}"]`); at=sureSeen(b)?b:null; }
  Object.assign(SURE,{at,open:Date.now(),sec:sureSec(),run,no:no||null,mid:mid||null,from:document.activeElement}); $('#sureT').textContent=o.t; $('#sureGo').textContent=o.go; $('#sureGo').classList.toggle('bad',!!o.lost||/^(Delete|Remove|Discard)/.test(o.go)); $('#sureMid').textContent=o.mid||''; $('#sureMid').hidden=!o.mid;
  $('#sureB').innerHTML=(o.n?`<p class="nm">${esc(o.n)}</p>`:'')+(o.b?`<p>${esc(o.b)}</p>`:'')+(o.lost?"<p>This can't be undone.</p>":''); m.classList.toggle('at',!!at); m.classList.add('on'); sureMove(); $('#sureNo').focus({preventScroll:true}); clearInterval(SURE.watch); if(at) SURE.watch=setInterval(sureMove,250);
}
const sureSec=()=>typeof section==='undefined'?'':section;
// keeps the popup at its button. Out of sight or on another page it is a no. A button that was drawn anew leaves it where it is
function sureMove(){ const m=sureOn(), p=m&&SURE.at&&m.querySelector('.modal'); if(!p) return; if(SURE.sec!==sureSec()){ sureShut(false); return; } if(!SURE.at.isConnected) return;
  const a=sureSeen(SURE.at); if(!a){ sureShut(false); return; } const g=$('#sureGo'), q=surePlace(a,p.offsetWidth,p.offsetHeight,g.offsetLeft+g.offsetWidth/2,innerWidth,innerHeight); p.style.left=Math.round(q.x)+'px'; p.style.top=Math.round(q.y)+'px'; }
function sureShut(yes){
  const {run,no,mid,from}=SURE; clearInterval(SURE.watch); Object.assign(SURE,{at:null,run:null,no:null,mid:null,from:null}); $('#sureModal').classList.remove('on');
  if(from&&from!==document.body&&from.isConnected) from.focus({preventScroll:true}); const f=yes==='mid'?mid:yes?run:no; if(f) f();
}
function sureOff(){ clearTimeout(SURE.t); const b=SURE.b, w=SURE.was; SURE.b=SURE.was=null; if(!b) return; b.classList.remove('sure'); b.innerHTML=w.h; if(w.a==null) b.removeAttribute('aria-label'); else b.setAttribute('aria-label',w.a); }
function sureTwice(b,text,run){
  if(SURE.b===b){ if(Date.now()-SURE.at<250) return; sureOff(); run(); return; }        // a double click is one click
  sureOff(); Object.assign(SURE,{b,was:{h:b.innerHTML,a:b.getAttribute('aria-label')},at:Date.now()}); if(SURE.was.a!=null) b.setAttribute('aria-label',`${text} ${SURE.was.a}`); b.textContent=text; b.classList.add('sure'); b.focus({preventScroll:true}); SURE.t=setTimeout(sureOff,4000);
}
// before every other listener: Escape and Tab belong to the window that is on top, a held key says yes to nothing
addEventListener('keydown',e=>{
  const m=sureOn(); if(m){ if(e.key==='Escape'){ e.preventDefault(); e.stopImmediatePropagation(); sureShut(false); } else if(e.key==='Tab'){ e.preventDefault(); e.stopImmediatePropagation(); const B=['#sureNo','#sureMid','#sureGo'].map(q=>$(q)).filter(b=>!b.hidden), i=B.indexOf(document.activeElement); B[(i+(e.shiftKey?B.length-1:1)+(i<0&&e.shiftKey?1:0))%B.length].focus(); } else{ e.stopImmediatePropagation(); if(e.repeat) e.preventDefault(); } return; }
  if(!SURE.b) return; if(e.repeat){ e.preventDefault(); e.stopImmediatePropagation(); } else if(e.key==='Escape'){ e.preventDefault(); e.stopImmediatePropagation(); sureOff(); } else if(!['Enter',' ','Delete','Shift','Control','Alt'].includes(e.key)) sureOff();
},true);
// a click beside the popup is a no and nothing else, the page doesn't get it. The second half of a double click on the button is no answer
const sureEat=e=>{ e.preventDefault(); e.stopImmediatePropagation(); };
const sureOut=e=>{ const m=sureOn(); if(!m||!SURE.at||m.contains(e.target)) return false; sureEat(e); SURE.eat=Date.now(); if(!(SURE.at.contains(e.target)&&Date.now()-SURE.open<450)) sureShut(false); return true; };
addEventListener('pointerdown',e=>{ SURE.eat=0; sureOut(e); },true);
for(const k of ['mousedown','mouseup','click']) addEventListener(k,e=>{ if(SURE.eat&&Date.now()-SURE.eat<800){ sureEat(e); if(k==='click') SURE.eat=0; return; } if(k==='click'&&!sureOut(e)){ const b=e.target.closest&&e.target.closest('button,a,summary,[role="button"]'); SURE.hit=b; setTimeout(()=>{ if(SURE.hit===b) SURE.hit=null; }); } else if(k==='click') SURE.eat=0; },true);
addEventListener('scroll',()=>sureMove(),{capture:true,passive:true}); addEventListener('resize',()=>sureMove()); addEventListener('popstate',()=>{ if(sureOn()) sureShut(false); },true);
addEventListener('pointerdown',e=>{ if(SURE.b&&!SURE.b.contains(e.target)) sureOff(); },true);
addEventListener('focusin',e=>{ if(SURE.b&&e.target!==SURE.b) sureOff(); },true);
"""
