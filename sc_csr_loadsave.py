"""Loadouts: what is saved and what isn't, and the values as bars.

Changes wait for Save. LO.cur is what you see, LO.base the state that is saved (its loKey), "" when nothing of it is. What isn't saved
is kept in the browser with every step (localStorage, LO_KEEP), so a crash or a closed window loses nothing: the loadout says
"Not Saved" in the overview and opens as you left it. Leaving one with changes asks Save, Discard or Cancel (loHold). A ship that
was opened and left untouched is neither saved nor kept. A browser has only its own question when its window is closed.

LOADSAVE_MODEL_JS is plain and tested with node."""

LOADSAVE_CSS = r"""
.s-btn.ic{padding:0;width:2.35rem;justify-content:center}.s-btn.ic>.csr-ic{margin:0}.lo-st{color:var(--warn);white-space:nowrap}.lo-st:empty{display:none}.lo-pen{all:unset;cursor:pointer;flex:none;width:1.9rem;height:1.9rem;display:grid;place-items:center;color:var(--lb);border-radius:2px}.lo-pen:hover{color:var(--tx);background:var(--l2)}.lo-pen:focus-visible{outline:1px solid var(--accent-hi)}.lo-pen svg{width:1.05rem;height:1.05rem}
.hg-m .s-inp.nm{box-sizing:border-box;width:100%;height:2.4rem;font-size:1.05rem;margin:.1rem 0 .9rem}
.lo-v{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:var(--gp)}.lo-v .s-bd{padding-top:.35rem;padding-bottom:.6rem}.lo-v .s-empty{padding:.6rem 0}
.lo-w1{padding:.28rem 0}.lo-w1>div:first-child{display:flex;justify-content:space-between;gap:1rem}.lo-w1 b{font-weight:var(--w-strong);font-variant-numeric:tabular-nums}.lo-w1 b small,.lo-w1>small{color:var(--lb);font-weight:var(--w-text)}.lo-w1>small i{font-style:normal;margin-left:.6rem}.lo-w1 .w{color:var(--warn)}
.lo-bar{height:1rem;margin:.3rem 0 .2rem;position:relative;background:var(--wellbg);box-shadow:inset 0 0 0 1px var(--l1)}.lo-bar i{position:absolute;inset:0 auto 0 0;background:linear-gradient(180deg,var(--accent-hi),var(--accent))}.lo-bar u{position:absolute;top:-.22rem;bottom:-.22rem;width:2px;margin-left:-1px;background:var(--tx)}
.lo-mo{all:unset;box-sizing:border-box;cursor:pointer;display:flex;align-items:center;justify-content:center;gap:.5rem;height:1.9rem;color:var(--lb)}.lo-mo:hover{color:var(--tx)}.lo-mo:focus-visible{outline:1px solid var(--accent-hi);outline-offset:-1px}.lo-mo svg{width:.8rem}.lo-mo[aria-expanded=true] svg{transform:rotate(180deg)}
#hgLow.all{overflow:auto;scrollbar-width:thin;align-content:start}.hg-b:not(.pk,.sz)>#hgLow.all{height:46vh}
/* the loadouts of a ship, over its picture */
.lo-c.up{z-index:5}.lo-c .hx-a svg{filter:drop-shadow(0 0 3px var(--bg))}.lo-pop{position:absolute;left:.6rem;right:.6rem;top:.6rem;z-index:6;max-height:17rem;overflow:auto;scrollbar-width:thin;background:var(--menu-bg);box-shadow:var(--menu-shadow),inset 0 0 0 1px var(--l1);border-radius:.3rem}.lo-pop button{all:unset;box-sizing:border-box;cursor:pointer;width:100%;display:grid;grid-template-columns:minmax(0,1fr) auto;gap:.7rem;align-items:center;min-height:2.45rem;padding:0 .9rem}.lo-pop button+button{border-top:1px solid var(--l2)}.lo-pop button:is(:hover,:focus-visible){background:var(--selt)}.lo-pop small{color:var(--lb)}.lo-pop .new{color:var(--accent-text);position:sticky;bottom:0;background:var(--menu-bg)}
.lo-c .lo-st{font-weight:var(--w-text)}
/* changing a part: the choice of what is changed is large, the row of parts makes room for the list */
.hg-b.pp .hg-i{display:none}.hg-b.pp:not(.sz){grid-template-rows:minmax(0,.62fr) var(--gp) minmax(0,1fr)}
.lo-who{display:flex;flex-wrap:wrap;gap:.45rem;align-items:center;padding:.6rem var(--in,1rem) .1rem;flex:none}.lo-who>span:first-child{color:var(--lb);margin-right:.35rem}.lo-who button{all:unset;box-sizing:border-box;cursor:pointer;height:2.1rem;padding:0 1.05rem;display:flex;align-items:center;border-radius:.2rem;box-shadow:inset 0 0 0 1px var(--l1)}.lo-who button:hover{box-shadow:inset 0 0 0 1px var(--l3)}.lo-who button.on{background:var(--selt);box-shadow:inset 0 0 0 1px var(--accent-hi),0 0 .7rem var(--accent-dim)}.lo-who button:focus-visible{outline:1px solid var(--accent-hi);outline-offset:2px}
.hg .it-t tr[data-hgc] td:last-child{position:relative}.hg-put{display:none;position:absolute;right:.4rem;top:50%;transform:translateY(-50%);height:1.6rem;line-height:1.6rem;padding:0 .75rem;border-radius:2px;color:var(--accent-text);background:var(--card);box-shadow:inset 0 0 0 1px var(--accent-hi)}.hg .it-t tr:is(:hover,:focus-visible):not(.on) .hg-put{display:block}
@media(max-height:820px){.lo-who{padding-top:.4rem}.lo-who button{height:1.8rem;padding:0 .8rem}.lo-v .s-bd{padding-top:.1rem;padding-bottom:.3rem}.lo-w1{padding:.12rem 0}.lo-bar{height:.75rem;margin:.22rem 0 .15rem}}
@media(max-width:900px){.lo-v{grid-template-columns:minmax(0,1fr)}#hgLow.all,.hg-b:not(.pk,.sz)>#hgLow.all{height:auto;overflow:visible}.hg-put{display:none!important}.lo-who{padding-top:.6rem}}
@media(pointer:coarse){.lo-who button{height:2.5rem}.lo-pen{width:2.4rem;height:2.4rem}.s-btn.ic{width:2.6rem}}
"""

LOADSAVE_MODEL_JS = r"""
// what makes two states of a loadout the same: its name, its ship, its parts, its paint, what the log filled in. Not when, not which version
const loKey=L=>{ const o=v=>Array.isArray(v)?v.map(o):v&&typeof v==='object'?Object.fromEntries(Object.keys(v).filter(k=>v[k]!=null).sort().map(k=>[k,o(v[k])])):v; return JSON.stringify(o({name:L.name,kind:L.kind,of:L.of||'',items:L.items||{},look:Object.values(L.look||{}).some(v=>v!=null)?L.look:null,log:L.log,ship:L.ship})); };
// how many things are different: slots, the paint, the name, the edition
function loDiff(D,A,B){ const a=A.items||{}, b=B.items||{}, x=id=>(a[id]||{}).c!==(b[id]||{}).c, I=new Set([...Object.keys(a),...Object.keys(b)].filter(x)); let n=0;
  if(I.size) for(const L of [A,B]) for(const s of loSlots(D,L)) if(s.ids.some(id=>I.has(id))){ n++; s.ids.forEach(id=>I.delete(id)); }
  return n+I.size+((A.look||{}).paint!==(B.look||{}).paint)+(A.name!==B.name)+((A.of||'')!==(B.of||'')); }
// the kept ones as they may be used: a list with an id, a kind and parts each, the newest first
const loSane=d=>Object.fromEntries(Object.entries(d&&typeof d==='object'&&!Array.isArray(d)?d:{}).filter(([k,L])=>L&&L.id===k&&/^[a-z0-9]{6,24}$/.test(k)&&['ship','person'].includes(L.kind)&&typeof L.name==='string'&&typeof (L.of||'')==='string'&&!!L.of===(L.kind==='ship')&&L.items&&typeof L.items==='object'&&Object.values(L.items).every(v=>v&&typeof v.c==='string')).sort((a,b)=>(b[1].changed||0)-(a[1].changed||0)).slice(0,30));
// power at full use against stock. Many ships are short from the factory: only shorter than that is a warning
function loPower(left,was){ const n=Math.round(left), w=was==null?n:Math.round(was); return n>=0?{t:`${n} Left`,w:false}:n<w?{t:`${-n} Short`,w:true}:{t:n===w?'As Stock':'Better Than Stock',w:false}; }
if(typeof module!=='undefined') Object.assign(module.exports,{loKey,loDiff,loSane,loPower});
"""

LOADSAVE_JS = r"""
// ==== saved or not ====
const LO_KEEP='csr_lo_open';
const loKept=()=>{ try{ return loSane(JSON.parse(localStorage.getItem(LO_KEEP)||'{}')); }catch(e){ return {}; } };
const loKeepAll=d=>{ try{ localStorage.setItem(LO_KEEP,JSON.stringify(d)); }catch(e){} };
const loForget=id=>{ const d=loKept(); if(d[id]){ delete d[id]; loKeepAll(d); } };
const loSaved=id=>(LO.list||[]).find(x=>x.id===id)||null;
// a loadout as you left it, saved or not
const loFind=id=>LO.list?loKept()[id]||loSaved(id):null;
const loDirty=()=>!!LO.cur&&loKey(LO.cur)!==LO.base;
// what is open from now on. base: the state that counts as saved, without one the saved loadout itself
const loUse=(L,base)=>{ const s=loSaved(L.id); LO.cur=L; LO.base=base!=null?base:s?loKey(s):''; LO.auto=''; LO.hist=[]; };
const loKeep=()=>{ const d=loKept(), L=LO.cur; if(loDirty()) d[L.id]=L; else if(d[L.id]) delete d[L.id]; else return; loKeepAll(d); };
// after every change
const loTouch=()=>{ const L=LO.cur; L.changed=Date.now()/1000; L.game=(L.kind==='ship'?loD():IT.d).version; loKeep(); };
const loStateText=()=>{ if(!loDirty()) return ''; const s=loSaved(LO.cur.id), b=s||LO.pure; if(!b||!LO.base) return 'Not Saved'; const D=LO.cur.kind==='ship'?loD():IT.d, A=loKnown(LO.cur), B=loKnown(b); return A&&B&&(A.kind!=='ship'||D.ships[A.of]&&D.ships[B.of])?plural(Math.max(1,loDiff(D,A,B)),'Change')+' Not Saved':'Not Saved'; };
function loState(){ const e=$('#loState'); if(!e) return; const on=loDirty(); e.textContent=loStateText(); $('[data-lo="discard"]').disabled=!on; $('[data-lo="save"]').disabled=!on&&!!loSaved(LO.cur.id); }
// saves what is open. True when it is on the disk. What you change meanwhile stays unsaved
async function loSave(){ const L=LO.cur; if(!L) return false; if(!L.game) L.game=(L.kind==='ship'?loD():IT.d).version; L.changed=Date.now()/1000; const k=loKey(L), r=await loPost({do:'save',loadout:L}); LO.err=r.ok?'':r.error||'Not saved.';
  if(r.ok){ LO.list=[L,...(LO.list||[]).filter(x=>x.id!==L.id)]; if(LO.cur&&LO.cur.id===L.id){ LO.base=k; LO.auto=''; loKeep(); } else loForget(L.id); } return !!r.ok; }
// asks for a name. go(name) after Save, no() when it is closed without one
function loAskName(title,name,go,no){ const o=hgBox(title,`<input class="s-inp nm" id="loNm" maxlength="60" aria-label="Name" autocomplete="off" spellcheck="false"><div class="rt"><button type="button" class="s-btn p" id="loNmGo">Save</button><button type="button" class="s-btn" data-lo="shut">Cancel</button></div>`), i=o.querySelector('#loNm'); let yes=false; const put=()=>{ if(yes) return; yes=true; const n=i.value.trim().replace(/\s+/g,' ')||name; HG.shut=null; hgShut(); go(n); };
  HG.shut=no||null; i.value=name; o.querySelector('#loNmGo').onclick=put; i.onkeydown=e=>{ if(e.key==='Enter'){ e.preventDefault(); put(); } }; i.focus(); i.select(); }
// Save: a new loadout that still has the name CSR gave it asks for one first
function loSaveGo(then,no){ const go=()=>loSave().then(ok=>{ if(ok&&then) then(); else{ loDraw(); if(!ok&&no) no(); } }); if(!loSaved(LO.cur.id)&&LO.auto&&LO.cur.name===LO.auto) loAskName('Name This Loadout',LO.cur.name,n=>{ LO.cur={...LO.cur,name:n}; LO.auto=''; loKeep(); go(); },no); else go(); }
// back to what is saved. A new one is gone then, the list is next
function loDiscard(){ const id=LO.cur.id, s=loSaved(id); loForget(id); LO.err=''; loSay(''); HG.was=null; if(s) loUse(s); else Object.assign(LO,{view:'',cur:null,base:'',hist:[],slot:null}); if(!s) HG.pick=''; }
// something wants to leave this loadout. True: it has changes and asks, go() comes after Save or Discard, no() after Cancel
function loHold(go,no){ if(section!=='loadouts'||LO.view!=='one'||!loDirty()) return false;
  sureAsk({t:'Save Changes?',n:LO.cur.name,go:'Save',alt:'Discard'},()=>loSaveGo(go,no),no,()=>{ loDiscard(); go(); }); return true; }
// the menu, the logo and the way back to the list, before anybody else hears the click
addEventListener('click',e=>{ const b=e.target.closest&&e.target.closest('[data-sec],#homeBtn,[data-lo="list"]'); if(!b||!loHold(()=>b.isConnected?b.click():gotoSec('loadouts'))) return; e.preventDefault(); e.stopImmediatePropagation(); },true);
// CSR's own reload keeps everything and asks nothing
if(typeof navigation!=='undefined'&&navigation.addEventListener) navigation.addEventListener('navigate',e=>{ LO.reload=e.navigationType==='reload'; });
addEventListener('beforeunload',e=>{ if(LO.reload||section!=='loadouts'||LO.view!=='one'||!loDirty()) return; e.preventDefault(); e.returnValue=''; });
document.addEventListener('keydown',e=>{ if(section==='loadouts'&&LO.view==='one'&&!HG.box&&(e.ctrlKey||e.metaKey)&&!e.shiftKey&&!e.altKey&&e.key.toLowerCase()==='s'){ e.preventDefault(); if(document.activeElement&&document.activeElement.id==='loName') document.activeElement.blur(); if(!$('[data-lo="save"]').disabled) loSaveGo(()=>loDraw()); } });
// a new name for a loadout in the list, saved at once
function loRename(id){ const s=loSaved(id), k=loKept()[id], L=k||s; if(!L) return; loAskName('Rename',L.name,async n=>{ if(k){ const d=loKept(); d[id]={...k,name:n}; loKeepAll(d); } if(s){ const N={...s,name:n}, r=await loPost({do:'save',loadout:N}); LO.err=r.ok?'':r.error||'Not saved.'; if(r.ok){ LO.list=LO.list.map(x=>x.id===id?N:x); if(k&&loKey(loKept()[id])===loKey(N)) loForget(id); } } loDraw(); }); }

// ==== a ship you have loadouts for: which one, or a new one ====
const loHave=c=>{ const f=loFamily(c), k=loKept(), own=L=>L.kind==='ship'&&loFamily(L.of)===f; return [...Object.values(k).filter(L=>own(L)&&!loSaved(L.id)),...(LO.list||[]).filter(own).map(L=>k[L.id]||L)]; };
const loSub=L=>{ if(loKept()[L.id]) return '<b class="lo-st">Not Saved</b>'; const K=loKnown(L), n=K?loChanged(IT.d,K)+((K.look||{}).paint?1:0):0; return !K?'':n?plural(n,'Change'):'Stock'; };
const loMenu=(c,H)=>`<div class="lo-pop" role="menu" aria-label="Your Loadouts">${H.map(L=>`<button type="button" role="menuitem" data-loc="${attrEsc(L.id)}"><span class="s-cutoff">${esc(L.name)}</span><small>${loSub(L)}</small></button>`).join('')}<button type="button" role="menuitem" class="new" data-lofresh="${attrEsc(c)}">New Loadout</button></div>`;
function loPop(c){ const was=LO.pop; LO.pop=c; loBody(); const e=c?$('.lo-pop button'):document.querySelector(`[data-loship="${CSS.escape(was)}"]`); if(e) e.focus({preventScroll:true}); const m=$('.lo-pop'); if(m) m.scrollIntoView({block:'nearest'}); }
addEventListener('pointerdown',e=>{ if(LO.pop&&section==='loadouts'&&!e.target.closest('.lo-pop,[data-loship]')){ LO.pop=''; if($('.lo-pop')) loBody(); } });
document.addEventListener('keydown',e=>{ const m=e.target.closest&&e.target.closest('.lo-pop'); if(!m) return; const B=[...m.querySelectorAll('button')], i=B.indexOf(e.target), n={ArrowDown:i+1,ArrowUp:i-1,Home:0,End:B.length-1}[e.key]; if(e.key==='Escape'){ e.preventDefault(); loPop(''); } else if(n!=null){ e.preventDefault(); B[(n+B.length)%B.length].focus(); } });
const loIco=(ic,t,attr,cls='')=>`<button type="button" class="s-btn ic ${cls}" title="${t}" aria-label="${t}" ${attr}>${icon(ic)}</button>`;

// ==== the values as bars, the stock ship as a line in them ====
function loBars(now,stock){ const at=(R,k)=>R.find(r=>r.k===k), bar=(v,s,m)=>`<div class="lo-bar" aria-hidden="true"><i style="width:${(100*Math.max(0,v)/m).toFixed(1)}%"></i>${s==null?'':`<u style="left:${(100*Math.max(0,s)/m).toFixed(1)}%"></u>`}</div>`;
  const row=(t,k)=>{ const r=at(now,k), s=at(stock,k), v=r?r.v:0, b=s?s.v:0; if(!v&&!b) return ''; const q=r||s, d=v-b, m=Math.max(v,b)*1.05; return `<div class="lo-w1"><div><span>${t}</span><b>${q.calc?'\u2248 ':''}${hgBig(v)} <small>${itUnit(v,q.u||'')}</small></b></div>${bar(v,b,m)}<small>Stock ${hgBig(b)}${Math.abs(d)>=.005?`<i class="${{1:'s-ok','-1':'s-bad',0:''}[loGood({d,low:q.low})]}">${hgNum(d,1)}</i>`:''}</small></div>`; };
  const power=()=>{ const g=(R,k)=>(at(R,k)||{}).v, mk=g(now,'make'), us=g(now,'use'), l=g(now,'left'); if(mk==null||us==null||l==null) return ''; const p=loPower(l,g(stock,'left')), m=Math.max(mk,us)*1.05||1; return `<div class="lo-w1"><div><span>Power at Full Use</span><b class="${p.w?'w':''}">${p.t}</b></div>${bar(us,mk,m)}<small>Used ${itNum(us)}, Made ${itNum(mk)}</small></div>`; };
  const box=(t,b,no)=>secBox(t,'',b||`<div class="s-empty">${no}</div>`);
  return `<div class="lo-v">${box('Firepower',row('Burst Damage','burst')+row('Sustained Damage','steady'),'No Guns')}${box('Defense',row('Shield','shield')+row('Recharge','regen'),'No Shields')}${box('Power',power(),'Not Known')}</div>`; }
const loMoreBtn=()=>`<button type="button" class="lo-mo" data-lomore aria-expanded="${LO.more}">${LO.more?'Fewer Numbers':'More Numbers'}<svg viewBox="0 0 12 12" aria-hidden="true"><path d="M2.5 4.5L6 8l3.5-3.5" fill="none" stroke="currentColor" stroke-width="1.5"/></svg></button>`;
document.addEventListener('click',e=>{ if(!e.target.closest('[data-lomore]')) return; LO.more=!LO.more; try{ localStorage.setItem('csr_lo_more',LO.more?'1':''); }catch(x){} loDraw(); const b=$('[data-lomore]'); if(b) b.focus({preventScroll:true}); });
try{ LO.more=localStorage.getItem('csr_lo_more')==='1'; }catch(e){}
"""
