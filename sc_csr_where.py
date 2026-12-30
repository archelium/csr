"""Where you were: every page keeps its place, and the browser's Back works between pages, items, ships and loadouts.

A screen is a page with what is open on it: the Catalog's list, one item, one loadout. Another screen is a step in the browser's
history. The look of a screen is what is set on it: search, filter, sorting. A new look starts at the top, coming back to the same
look puts every list where it was and marks the row you left by.

It lives in the tab (sessionStorage): a reload keeps it, a new start of CSR does not. A page says in WH_PAGES what it keeps:
at() plain data, put(s) sets it before the page is drawn, on(s) names the screen, detail(s) a screen that starts at its top when it is
opened anew. A page that isn't listed keeps its scrolling only.

WHERE_MODEL_JS is plain and tested with node."""

WHERE_CSS = r"""
#content tr.wh-was>td{background:var(--accent-dim)}#content tr.wh-was>td:first-child{box-shadow:inset 2px 0 0 var(--accent-hi)}#content .wh-was:not(tr){box-shadow:inset 0 0 0 1px var(--accent-hi),0 0 1.1rem rgba(221,148,104,.22)}
"""

WHERE_MODEL_JS = r"""
// the way through the screens. L: their names, i: where you are. A step to the screen before is a step back, any other one cuts off what lay ahead
function whStep(L,i,name){ if(L[i]===name) return {L,i,go:''}; if(i>0&&L[i-1]===name) return {L,i:i-1,go:'back'}; const M=L.slice(0,i+1).concat(name); return {L:M,i:M.length-1,go:'push'}; }
// what is put back on a screen: everything on the same look, nothing on another one. again: opened anew, and it is one that starts at its top
const whKeep=(had,look,again)=>had&&had.look===look&&!again?had:{look,at:{},row:had&&!again?had.row:null};
if(typeof module!=='undefined') Object.assign(module.exports,{whStep,whKeep});
"""

WHERE_JS = r"""
// ==== where you were ====
const WH_PAGES={
  items:{at:()=>({kind:IT.kind,q:IT.q,sort:IT.sort,up:IT.up,sel:IT.sel,back:IT.back,fl:flKept('items')}), put:({fl,...s})=>{ Object.assign(IT,s); flPut('items',fl); }, on:s=>s.sel||'', look:s=>[s.kind,s.q,s.fl['items '+s.kind],s.sort,s.up], detail:s=>!!s.sel},
  loadouts:{at:()=>LO.want||({view:LO.view,id:LO.view==='one'&&LO.cur?LO.cur.id:null,find:LO.find,every:LO.every,pick:HG.pick,who:HG.who,open:HG.open,slot:LO.slot,step:GSV.at,mem:PK_MEM,fl:flKept('lo')}), on:s=>s.view==='one'?'='+s.id:s.view||'', look:s=>s.view==='one'?[]:[s.find,s.every,(s.fl||{})['lo ship']], detail:s=>s.view==='one',
    put:s=>{ Object.assign(PK_MEM,s.mem||{}); flPut('lo',s.fl); LO.find=s.find||''; LO.every=!!s.every; const L=s.view==='one'?LO.cur&&LO.cur.id===s.id?LO.cur:loFind(s.id):null; Object.assign(LO,{view:L?'one':'',cmp:null,say:null,slot:s.slot||null}); if(L){ if(L!==LO.cur) loUse(L); Object.assign(HG,{pick:s.pick||'',who:s.who||'',open:s.open||''}); GSV.at=s.step||''; pkLoad(); } LO.want=s.view==='one'&&!L?s:null; }},
  blueprints:{at:()=>({key:BP.key,grp:BP.grp,mode:BP.mode,type:BP.type,size:BP.size,q:BP.q,tab:BP.tab,way:BP.way,from:BP.from,by:BP.by}), put:s=>Object.assign(BP,s), on:s=>s.key==null?'':String(s.key), look:s=>s.key==null?[s.grp,s.mode,s.type,s.size,s.q]:[], detail:s=>s.key!=null},
  ships:{at:()=>({sort:SHIP_SORT,q:SHIP_Q}), put:s=>{ SHIP_SORT=s.sort; SHIP_Q=s.q||''; }, look:s=>[s.sort,s.q]},
  ship:{at:()=>({n:SHIP,from:SHIP_FROM}), put:s=>{ SHIP=s.n; SHIP_FROM=s.from||'ships'; }, on:s=>s.n||'', detail:()=>true},
  reputation:{at:()=>({f:REP.f,all:REP.all}), put:s=>{ REP.f=s.f; REP.all=!!s.all; }},
  places:{at:()=>({i:PL.i,q:PL.q,sys:PL.sys,body:PL.body,grp:[...PL.grp],by:PL.by,sv:PL.sv,pl:PL.pl,back:PL.back,mine:!!PL.mine,site:SITE.i,from:SITE.from}), put:({site,from,...s})=>{ Object.assign(PL,s,{grp:new Set(s.grp||[])}); siteSet(site??null,from); }, on:s=>s.site!=null?'site '+s.site:s.back?'from '+s.back:'', look:s=>s.site==null?[s.q,s.sys,s.body,s.grp,s.by,s.sv,s.pl,s.mine]:[], detail:s=>s.site!=null},
};
const WH_ROWS='[data-item],[data-ship],[data-loship],[data-loc],[data-pick],[data-bp],[data-pl],[data-facsel]';
const WH={L:[],i:-1,all:{},on:null,name:'',last:null,seen:new Map(),until:0,quiet:0,off:false,made:new WeakMap()};
const whRun=()=>String(typeof FIRST_RUN!=='undefined'&&FIRST_RUN&&FIRST_RUN.run||'');
const whSave=()=>{ clearTimeout(WH.t); WH.t=setTimeout(whWrite,250); };
function whWrite(){ try{ const K=Object.keys(WH.all); if(K.length>120) K.slice(0,K.length-120).forEach(k=>{ if(!WH.L.includes(k)) delete WH.all[k]; }); sessionStorage.setItem('csr_where',JSON.stringify({run:whRun(),L:WH.L.slice(-60),i:WH.i-Math.max(0,WH.L.length-60),all:WH.all})); }catch(e){} }
// where the page is now: {name of the screen, look, state}
function whNow(){ const P=WH_PAGES[section]||{}; let s={}; try{ s=P.at?P.at():{}; }catch(e){} const tab=typeof p2TabOf!=='undefined'&&p2TabOf[section]||''; return {P,s,name:section+'|'+(P.on?P.on(s):''),look:JSON.stringify([tab,...(P.look?P.look(s):[])])}; }
// lists without a name go by their number. Named ones don't count, a card that arrives late would move the numbers
const whSame=c=>[...document.querySelectorAll('#content .'+CSS.escape(c))].filter(e=>!e.dataset.keep&&!e.id);
const whKey=e=>e===document||e===document.documentElement||e===document.body?'page':e.dataset.keep||e.id||`${e.classList[0]||e.tagName} ${whSame(e.classList[0]||'-').indexOf(e)}`;
const whFind=k=>{ if(k==='page') return document.scrollingElement; const q=document.querySelector(`#content [data-keep="${CSS.escape(k)}"]`)||(/ /.test(k)?null:document.getElementById(k)); if(q) return q; const m=/^(\S+) (\d+)$/.exec(k); return m?whSame(m[1])[+m[2]]||null:null; };
// puts the lists back. A list that was drawn anew starts at 0 again, one you have moved since is left alone
function whBack(){ if(!WH.on) return; let more=false; for(const [k,[y,x]] of Object.entries(WH.on.at)){ const e=whFind(k); if(!e||WH.made.get(e)===WH.name+WH.on.look) continue; if(e.scrollHeight-e.clientHeight<y-2&&Date.now()<WH.until){ more=true; continue; } WH.quiet=Date.now(); e.scrollTop=y; if(x) e.scrollLeft=x; WH.made.set(e,WH.name+WH.on.look); }
  if(WH.mark&&WH.on.row){ const e=document.querySelector('#content '+WH.on.row); if(e){ e.classList.add('wh-was'); if(!more){ WH.mark=false; const r=e.getBoundingClientRect(); if(r.height&&(r.bottom<60||r.top>innerHeight-20)) e.scrollIntoView({block:'center'}); } } }
  if(more){ clearTimeout(WH.w); WH.w=setTimeout(whBack,120); } }
// after everything that changed the page: is it another screen, another look, or only drawn anew
function whLook(){ if(WH.off) return; const n=whNow(), pop=WH.pop; WH.pop=false; if(n.name!==WH.name){
    const was=WH.on; if(was&&WH.last&&Date.now()-WH.last.t<1500) was.row=WH.last.q; const again=!pop&&!WH.first&&n.P.detail&&n.P.detail(n.s); WH.on=WH.all[n.name]=whKeep(WH.all[n.name],n.look,again); WH.name=n.name; WH.until=Date.now()+6000; WH.mark=!again; WH.made.delete(document.scrollingElement);
    if(!pop){ const S=whStep(WH.L,WH.i,n.name); WH.L=S.L; WH.i=S.i; try{ if(S.go==='back'){ WH.skip=true; setTimeout(()=>{ WH.skip=false; },800); history.back(); } else history[WH.first?'replaceState':'pushState'](whState(n),''); }catch(e){} } WH.first=false; WH.last=null; }
  else if(WH.on.look!==n.look){ WH.on=WH.all[n.name]=whKeep(WH.on,n.look,false); WH.on.row=null; try{ if(!WH.skip) history.replaceState(whState(n),''); }catch(e){} }
  else{ const j=JSON.stringify(n.s); if(j!==WH.j&&!WH.skip) try{ history.replaceState(whState(n),''); }catch(e){} WH.j=j; }
  whBack(); whSave(); }
const whState=n=>({wh:{i:WH.i,sec:section,s:JSON.parse(JSON.stringify(n.s)),scope:current,run:whRun()}});
// a step of the browser: the page as it was
function whTo(w,load){ const P=WH_PAGES[w.sec]; WH.off=true; try{ if(P&&P.put) P.put(w.s||{}); if(load&&w.scope&&(w.scope==='all'||(A().eras||{})[w.scope]||(A().patches||{})[w.scope])) current=w.scope; if(SECTIONS[w.sec]){ section=w.sec; render(); } } finally{ WH.off=false; } }
addEventListener('popstate',e=>{ const w=e.state&&e.state.wh; if(WH.skip){ WH.skip=false; try{ history.replaceState(whState(whNow()),''); }catch(x){} return; } if(!w||WH.back) return;
  const go=()=>{ document.querySelectorAll('.modal-back.on').forEach(m=>m.classList.remove('on')); if(typeof SH!=='undefined'&&SH.big) shBig(false); WH.i=w.i; WH.pop=true; whTo(w); whLook(); };
  // a loadout with changes asks first. Cancel: forward again to where it is
  if(!loHold(go,()=>{ WH.back=true; setTimeout(()=>{ WH.back=false; const n=WH.i-(((history.state||{}).wh||{}).i??WH.i); if(!n) return; WH.skip=true; setTimeout(()=>{ WH.skip=false; },800); history.go(n); }); },null)) go(); });
addEventListener('scroll',e=>{ const t=e.target; if(!WH.on||WH.off||Date.now()-WH.quiet<60) return; if(t!==document&&!(t.closest&&t.closest('#content'))) return; const el=t===document?document.scrollingElement:t, k=whKey(t); if(Date.now()<WH.until&&WH.on.at[k]&&WH.made.get(el)!==WH.name+WH.on.look) return; WH.made.set(el,WH.name+WH.on.look); if(el.scrollTop||el.scrollLeft) WH.on.at[k]=[Math.round(el.scrollTop),Math.round(el.scrollLeft)]; else delete WH.on.at[k]; whSave(); },true);
// your own hand on a list ends the waiting for it
['wheel','touchmove','pointerdown','keydown'].forEach(k=>addEventListener(k,()=>{ WH.until=0; },{passive:true,capture:true}));
document.addEventListener('click',e=>{ const c=e.target.closest&&e.target.closest('#content'); document.querySelectorAll('#content .wh-was').forEach(x=>x.classList.remove('wh-was'));
  if(c){ const r=e.target.closest(WH_ROWS); if(r){ const a=[...r.attributes].find(a=>WH_ROWS.includes('['+a.name+']')); WH.last={t:Date.now(),q:`[${a.name}="${CSS.escape(a.value)}"]`}; } return; }
  // the menu entry of the page you are on: from an item back to its list, from the list to its top
  const m=e.target.closest&&e.target.closest('[data-sec]'); if(e.target.closest&&e.target.closest('[data-sec="places"],[data-goto="places"]')){ SITE.i=null; PL.back=''; } if(m&&m.dataset.sec===navSec()&&WH.on){ if(section==='items') IT.sel=null; if(section==='loadouts'&&LO.view){ Object.assign(LO,{view:'',cmp:null,say:null}); } const n=whNow(); if(n.name===WH.name){ WH.on.at={}; WH.on.row=null; } } },true);
document.addEventListener('keydown',e=>{ if(e.key!=='Enter'&&e.key!==' ') return; const r=e.target.closest&&e.target.closest('#content')&&e.target.closest(WH_ROWS); if(r){ const a=[...r.attributes].find(a=>WH_ROWS.includes('['+a.name+']')); WH.last={t:Date.now(),q:`[${a.name}="${CSS.escape(a.value)}"]`}; } },true);
addEventListener('pagehide',whWrite);
// the start: a reload finds its way back, a new start of CSR begins anew
function whStart(){ try{ history.scrollRestoration='manual'; const had=JSON.parse(sessionStorage.getItem('csr_where')||'null'), w=(history.state||{}).wh; if(had&&had.run===whRun()&&w&&w.run===had.run){ Object.assign(WH,{L:had.L||[],i:Math.min(had.i,(had.L||[]).length-1),all:had.all||{}}); WH.pop=true; whTo(w,true); } }catch(e){} if(!WH.pop) WH.first=true; new MutationObserver(()=>whLook()).observe($('#content'),{childList:true,subtree:true}); whLook(); }
setTimeout(whStart);
"""


def script():
    return WHERE_MODEL_JS + WHERE_JS
