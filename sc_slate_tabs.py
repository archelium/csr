"""Kestrel's four tabs: MAIN, CONTRACTS, FEED, SQUAD, on a phone MAP too. SYS and YOU are pages over MAIN, POWER and HEALTH open them.

The old tabs are still in the page without being shown: every link to nav, sys and you goes through them (go() in sc_slate_main.py).
NAV is MAIN with the large map (sc_slate_mini.py), its own page only comes up while the game is closed and on a phone."""

TABS_CSS = r"""
#app#app .osb[data-p="sys"],#app#app .osb[data-p="you"],#app#app:not(.phone) .osb[data-p="nav"]{display:none!important}
#ovb{display:none}#app.sub main{display:flex;flex-direction:column}#app.sub main>.page.on{flex:1 1 auto;height:auto;min-height:0}
#app.sub #ovb{display:flex;flex:none;gap:6px;padding:5px 5px 0;position:sticky;top:0;z-index:6;background:#050607}
#ovb button{height:48px;min-width:112px;padding:0 18px;border:0;border-radius:6px;font:700 15px var(--ff);letter-spacing:.05em;color:var(--txt);background:var(--cap);box-shadow:var(--caps);cursor:pointer}
#ovb button.on{color:#0b0d10;background:var(--lit)}#ovb button[data-b]{margin-right:auto;min-width:132px}#ovb button:active{filter:brightness(.82)}
#app.phone #ovb button{min-width:0;padding:0 14px;flex:1}#app.phone #ovb button[data-b]{margin-right:8px}
/* the longest name in one line, in every size */
#app#app .osb[data-p="msn"]{letter-spacing:0!important;font-size:12.5px!important;white-space:nowrap}#app#app.phone .osb[data-p="msn"]{font-size:12px!important}
/* over the map: no key of the ship is covered */
#app:not(.phone) .tb4{left:128px;right:auto;top:176px;bottom:auto;width:420px}#app.portrait:not(.phone) .tb4{left:60px}
.tb4{position:absolute;left:10px;right:10px;bottom:64px;z-index:30;box-sizing:border-box;padding:16px 18px;border-radius:8px;background:#1b2128;box-shadow:0 0 0 1px #000,0 0 0 2px #56616c,0 14px 34px #000c;color:#f6f8fa;font:600 15px/1.3 var(--ff)}.tb4 b{display:block;font-size:17px;letter-spacing:.05em;margin-bottom:10px}
.tb4 p{display:grid;grid-template-columns:58px 1fr;margin:0;line-height:27px}.tb4 p i{font-style:normal;color:#98a3ae}.tb4 button{margin-top:14px;width:100%;height:46px;border:0;border-radius:6px;font:700 15px var(--ff);letter-spacing:.05em;color:#0b0d10;background:var(--lit);cursor:pointer}
/* CONTRACTS: the route in the second column under the pinned contract */
#msnRoute[hidden]{display:none!important}#msnRoute{min-height:0;overflow:auto}
#app:not(.portrait):not(.phone) #page-msn.rt>#msnPinned{grid-row:1}#app:not(.portrait):not(.phone) #page-msn>#msnRoute{grid-column:2;grid-row:2}
#app:not(.portrait):not(.phone):not(.wide) #page-msn.rt.gat.on{grid-template-rows:auto minmax(0,1fr) auto}#app:not(.portrait):not(.phone):not(.wide) #page-msn.rt.gat>#msnRoute{grid-row:3}#app:not(.portrait):not(.phone):not(.wide) #page-msn.rt.gat>#msnHist{grid-row:2/4}
#app.wide.wide:not(.portrait):not(.phone) #page-msn.rt.on{grid-template-rows:auto minmax(0,1fr)}#app.wide.wide:not(.portrait):not(.phone) #page-msn.rt>:is(#msnList,#msnHist,#msnGather){grid-row:1/3}
"""

# into MAIN's own tree: what opens something looks like a key and has an arrow
TABS_M3_CSS = r"""
.opc{font-style:normal;display:inline-grid;place-items:center;width:20px;height:18px;margin-left:8px;border-radius:4px;background:var(--cap);box-shadow:var(--caps);color:var(--tx);font-size:16px;line-height:14px;font-weight:700;letter-spacing:0;vertical-align:middle}
button.lmp.opk{position:relative;border:0;font-family:inherit;text-align:left;cursor:pointer}button.lmp.opk:not(.rd){background:var(--cap);box-shadow:var(--caps);color:var(--tx)}#rt #sys.pr{grid-template-columns:minmax(0,.8fr) minmax(0,1.2fr);gap:6px;height:46px;padding:0;background:none;box-shadow:none}#rt #sys>.lmp{height:46px;min-width:0;border-radius:6px;overflow:hidden}button.lmp.opk .opc{margin-left:2px;background:none;box-shadow:none;width:10px}
#you[data-a]{cursor:pointer}#num [data-a]{pointer-events:auto;cursor:pointer}
#sqs .cs{grid-template-columns:repeat(5,minmax(0,1fr)) 54px}#sqs .cs.f{grid-template-columns:repeat(4,minmax(0,1fr)) 54px}#sqs .cs:not(.f){gap:4px}#sqs .cs:not(.f) .sc:not(.hk){padding-left:4px;padding-right:4px}.sc.hk{grid-template-columns:auto auto;grid-template-rows:1fr;place-content:center;padding:0;gap:3px;color:var(--tx)}.sc.hk::before{display:none}.sc.hk .ic{width:21px;height:21px}.sc.hk .opc{margin:0;background:none;box-shadow:none;width:9px}
#omp{display:none}.off:not(.ph) #omp{display:block;position:absolute;left:16px;bottom:14px;z-index:4;height:48px;min-width:112px;border-radius:6px;font-weight:700;font-size:15px;letter-spacing:.05em;color:var(--tx);background:var(--cap);box-shadow:var(--caps)}
"""

TABS_MODEL_JS = r"""
/* a page over MAIN closes when a warning comes up. One that was there when you opened it doesn't close it. s: {page, was} */
function subStep(s, danger) { const shut = !!s.page && danger && !s.was; s.was = danger; return shut; }
/* the note about the tabs: once, for somebody who had Kestrel before. keys: what this browser has stored */
const tabsNote = keys => !keys.includes('k7.tabs4') && keys.some(k => /^(k7|csr\.)/.test(k));
if (typeof module !== 'undefined') Object.assign(module.exports, {subStep, tabsNote});
"""

TABS_JS = r"""
/* ---------- four tabs, SYS and YOU over MAIN ---------- */
const SUB={page:null,was:false},subDanger=()=>waLoud()||!foot&&!!MODEL.ann&&MODEL.ann.misl==='maj',tabTo=p=>document.querySelector(`#bezel .osb[data-p="${p}"]`).click();
/* the page a tab opened. true: it lies over MAIN */
function subPage(p){const on=p==='sys'||p==='you'||p==='nav'&&!phone;SUB.page=on?p:null;SUB.was=subDanger();app.classList.toggle('sub',on);const e=$('#ovb');if(on){e.innerHTML='<button type="button" data-b="1">\u2039 BACK</button>'+(p==='nav'?'':[['sys','SYSTEMS'],['you','YOU']].map(([k,l])=>`<button type="button" data-s="${k}" class="${k===p?'on':''}">${l}</button>`).join(''));$('main').scrollTop=0}return on}
$('#ovb').addEventListener('click',e=>{const b=e.target.closest('button');if(b)tabTo(b.dataset.s||'ship')});
/* the route on CONTRACTS is the list from MAIN with every stop, in a tree of its own with MAIN's styles */
const JRT={r:null,h:''};
function jobsRoute(){const e=$('#msnRoute');if(!window.KMAIN||!$('#page-msn.on'))return;const h=KMAIN.route();if(h===JRT.h)return;JRT.h=h;e.hidden=!h;$('#page-msn').classList.toggle('rt',!!h);
 if(!JRT.r){JRT.r=e.attachShadow({mode:'open'});JRT.r.innerHTML='<style>'+KMAIN.root.querySelector('style').textContent+'.ls.jr{position:static!important;width:auto!important;max-height:none!important;display:block!important;padding:4px 6px}.ls.jr p.rr{height:34px;font-size:15px;grid-template-columns:24px minmax(0,1fr) 60px 54px;cursor:default}.ls.jr p.rr.hd{height:24px;font-size:12px}</style><div class="ls jr"></div>'}
 JRT.r.lastChild.innerHTML=h}
let T4=null;
{let L=[];try{L=Object.keys(localStorage)}catch(e){}
 if(tabsNote(L)){T4=document.createElement('div');T4.className='tb4';T4.setAttribute('role','status');T4.hidden=true;app.append(T4);T4.addEventListener('click',e=>{if(!e.target.closest('button'))return;try{localStorage.setItem('k7.tabs4','1')}catch(x){}T4.remove();T4=null})}
 else try{localStorage.setItem('k7.tabs4','1')}catch(e){}}
setInterval(()=>{if(document.hidden)return;const d=subDanger();if(subStep(SUB,d))tabTo('ship');jobsRoute();
 if(T4){const v=MODEL.live&&!combat&&!d&&!!$('#page-ship.on');if(v&&!T4.firstChild)T4.innerHTML=`<b>FEWER TABS</b><p><i>NAV</i><span>${phone?'Now MAP':'The map on MAIN'}</span></p><p><i>MSN</i><span>Now CONTRACTS, with your route</span></p><p><i>SYS</i><span>Tap POWER</span></p><p><i>YOU</i><span>Tap HEALTH</span></p><button type="button">OK</button>`;T4.hidden=!v}},200);
"""
