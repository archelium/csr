"""Asking before something is deleted, cleared or replaced. One window for all pages of CSR, and a light form for a part in a slot.

sureAsk({t: title, n: what goes, by name, b: a line, lost: it can't be undone, go: the button}, run, no, mid): run() after a yes, no() after Cancel.
With {mid: 'Discard'} a third button stands between Cancel and the yes, mid() after it: Save, Discard, Cancel.
sureTwice(button, 'Remove?', run): the button asks in its own place for a few seconds, a second click runs it, anything else cancels.
What takes nothing away doesn't ask: closing, a search, a filter, a switch that goes back with the same click.
"""

SURE_CSS = r"""
/* ==== are you sure ==== */
#sureModal{z-index:200}
/* .mb is also a mount in Loadouts, a window's text has no box */
.modal .mb{background:none;box-shadow:none;border-radius:0}#sureMid[hidden]{display:none}#sureModal .nm{color:var(--tx);font-weight:var(--w-strong);overflow-wrap:anywhere}#sureModal .mb p{margin:0}#sureModal .mb p+p{margin-top:.35rem}
.hx-a button.sure,.gr .hx-a button.sure{width:auto;padding:0 .6rem;white-space:nowrap;font-size:.82rem;font-weight:var(--w-strong);color:var(--bad);background:var(--menu-bg);box-shadow:inset 0 0 0 1px var(--bad)}.s-btn.sure{color:var(--bad)}
"""

SURE_JS = r"""
// ==== are you sure ====
const SURE={run:null,no:null,mid:null,from:null,b:null,was:null,t:0};
const sureOn=()=>{ const m=$('#sureModal'); return m&&m.classList.contains('on')?m:null; };
function sureAsk(o,run,no,mid){
  sureOff(); let m=$('#sureModal'); if(!m){ m=document.createElement('div'); m.id='sureModal'; m.className='modal-back';
    m.innerHTML='<div class="modal" role="alertdialog" aria-modal="true" aria-labelledby="sureT" aria-describedby="sureB"><div class="mh" id="sureT"></div><div class="mb" id="sureB"></div><div class="mactions"><button class="mbtn ghost" id="sureNo" type="button">Cancel</button><button class="mbtn ghost" id="sureMid" type="button"></button><button class="mbtn go" id="sureGo" type="button"></button></div></div>';
    // what is open below stays open: its own listeners don't hear these clicks
    m.addEventListener('mousedown',e=>e.stopPropagation()); m.addEventListener('click',e=>{ e.stopPropagation(); if(e.target===m||e.target.closest('#sureNo')) sureShut(false); else if(e.target.closest('#sureMid')) sureShut('mid'); else if(e.target.closest('#sureGo')) sureShut(true); }); document.body.append(m); }
  Object.assign(SURE,{run,no:no||null,mid:mid||null,from:document.activeElement}); $('#sureT').textContent=o.t; $('#sureGo').textContent=o.go; $('#sureMid').textContent=o.mid||''; $('#sureMid').hidden=!o.mid;
  $('#sureB').innerHTML=(o.n?`<p class="nm">${esc(o.n)}</p>`:'')+(o.b?`<p>${esc(o.b)}</p>`:'')+(o.lost?"<p>This can't be undone.</p>":''); m.classList.add('on'); $('#sureNo').focus();
}
function sureShut(yes){
  const {run,no,mid,from}=SURE; Object.assign(SURE,{run:null,no:null,mid:null,from:null}); $('#sureModal').classList.remove('on');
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
addEventListener('pointerdown',e=>{ if(SURE.b&&!SURE.b.contains(e.target)) sureOff(); },true);
addEventListener('focusin',e=>{ if(SURE.b&&e.target!==SURE.b) sureOff(); },true);
"""
