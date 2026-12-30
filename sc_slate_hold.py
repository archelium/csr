"""AUTO and HOLD: who decides what Kestrel shows. One switch for all of it, in the top bar, on a phone and a bar standing up beside the maps' keys.

AUTO: Kestrel picks the map (SITE, SURFACE, SPACE), how the planet is shown, the size of the map and the shields in a fight. A map you choose
stays until the situation changes: another system, down to a planet or up from it, out of the seat or into it (mapWant's key). AUTO brings
everything back at once.
HOLD: all of that stays as it is, on every server, until you change it. Only its own key switches it on.
What comes through a HOLD: every alert and warning, your body on MAIN while you are down or dead, and the ship while its shields are hit.
Go back to the map then and it stays until you leave the server (stay). The map still follows you, and
inside a site the floor does too, that has its own keys.

A held map that can't be shown here gives way to the next wider one and comes back. holdMap and holdSite are the only places that decide it,
miniStep and mapYields decide the size (sc_slate_mini.py). All are pure. Kept on the tablet, also over a restart (localStorage k7.hold)."""

HOLD_CSS = r"""
#app .threat>.hds{display:inline-flex;gap:3px;flex:none;margin:0 2px 0 10px;padding:3px;border-radius:8px;background:#07090b;box-shadow:inset 0 1px 3px #000c,inset 0 0 0 1px #000,0 1px 0 #ffffff0f}#app .threat .hds button{position:relative;border:0;width:62px;height:31px;border-radius:5px;font:700 13px var(--ff,inherit);letter-spacing:.05em;color:#dfe7ee!important;background:linear-gradient(180deg,#2a3037 0,#21272d 45%,#1b2025 100%);box-shadow:inset 0 1px 0 #ffffff20,inset 0 -1px 0 #0006,0 0 0 1px #000}
#app .threat .hds button::after{content:"";position:absolute;inset:-7px -1px}#app .threat .hds button.on{color:#0b0d10!important;background:linear-gradient(180deg,#f3f7fa,#cdd7e0 40%,#b5c0cb)}#app .threat .hds button.am{color:#0b0d10!important;background:linear-gradient(180deg,#ffd08a,#ffb347 45%,#dc9328)}
#app .threat .hds button+button{width:78px}#app .threat>.hdl{flex:none;margin:0 0 0 12px;font:600 12.5px var(--ff,inherit);letter-spacing:.06em;color:#98a3ae}#app .threat>.hdl+.hds{margin-left:4px}#app.hdlt .threat .hds button:first-child{animation:hdl 2s ease-out}@keyframes hdl{0%,70%{box-shadow:0 0 0 2px #fff,0 0 16px 5px #dcebf8}100%{box-shadow:0 0 0 0 #fff0,0 0 0 0 #dcebf800}}
#app.phone .threat>:is(.hds,.hdl),#app.portrait .threat>:is(.hds,.hdl),#app.tall .threat>:is(.hds,.hdl),#app.offs .threat>:is(.hds,.hdl){display:none}#app:not(.wide) .threat .sct{display:none!important}
/* a phone's NAV page has the same keys */
.hdk{display:none}#app.phone #page-nav .hdk{display:inline-flex;align-items:center;justify-content:center}#app.phone #page-nav .navmapp>.ph{gap:6px}#app.phone #page-nav .navmapp>.ph .mapmodes{margin:0;gap:5px;flex:1 0 100%}#app.phone #page-nav .navmapp>.ph .mapmodes button{flex:1;min-width:0;height:44px;padding:0 4px!important;font-size:13px;letter-spacing:.03em}#app.phone #page-nav .navmapp>.ph .sysbtn{height:40px;padding:0 10px!important;font-size:12px}
#app.phone #page-nav .mapmodes button.am{background:linear-gradient(180deg,#ffd08a,#ffb347 45%,#dc9328)!important;color:#0b0d10!important}
"""

# on MAIN: the keys over the map
TABS_CSS = r"""
#mtb{display:flex;gap:4px;flex:none;height:52px;padding:4px;margin:0 1px;border-radius:7px 7px 6px 6px;background:#07090b}#mtb button{flex:1 1 0;min-width:0;height:44px;padding:0 2px;border-radius:5px;font-size:13.5px;font-weight:700;letter-spacing:.04em;color:var(--t2);background:var(--cap);box-shadow:var(--caps);white-space:nowrap;overflow:hidden}#mtb button.on{color:#0b0d10;background:linear-gradient(180deg,#f3f7fa,#cdd7e0 40%,#b5c0cb)}#mtb button.am{color:#0b0d10;background:linear-gradient(180deg,#ffd08a,#ffb347 45%,#dc9328)}#mtb button.see{box-shadow:inset 0 0 0 2px #f4f8fc,0 0 0 1px #000}#mtb button.no{color:#6c7782;background:none;box-shadow:none}
#mtb .sw{display:none}:is(.kc,.k2,.port) #mtb .sw{display:block}#mtb .xp{flex:0 0 40px;background:none;box-shadow:none;display:grid;place-items:center}#mtb .xp .ic{width:18px;height:18px;color:var(--lb)}.kb #mtb .xp,.kc #mtb .xp{display:none}.kb #mtb{margin-right:calc(var(--rc) + 15px)}.kb #mtb button{font-size:15px}.k2.kb #mtb button{font-size:13.5px}
/* how the planet is shown, over the large map. The cards push it up */
#sfk{position:absolute;left:8px;right:8px;bottom:8px;z-index:3;display:flex;gap:5px;pointer-events:none}#sfk[hidden]{display:none}#sfk button{pointer-events:auto;height:44px;padding:0 11px;border-radius:5px;font-size:12.5px;font-weight:700;letter-spacing:.03em;white-space:nowrap;color:var(--t2);background:var(--cap);box-shadow:var(--caps)}#sfk button.on{color:#0b0d10;background:linear-gradient(180deg,#f3f7fa,#cdd7e0 40%,#b5c0cb)}#sfk .z{width:48px;padding:0;font-size:22px}#sfk .z:nth-last-child(2){margin-left:auto}.ord #sfk{bottom:calc(var(--cdh,56px) + 16px)}.k2 #sfk{bottom:8px}
"""

HOLD_MODEL_JS = r"""
/* ---- AUTO and HOLD ----
   H: {on, map: 'site', 'surf' or 'sys', sys: a system picked by hand or null, far: SURFACE was picked away from any planet, big: the map is the large picture}.
   o: {sys: the one you are in, near: you are at a planet, surf: there is a planet map to show}. The flat map under a site: {mode, sys}, null in AUTO */
function holdMap(H, o) {
  if (!H.on) return null;
  if (H.map === 'sys') return {mode: 'sys', sys: H.sys || o.sys};
  return {mode: o.surf && (o.near || H.far) ? 'surf' : 'sys', sys: o.sys};
}
/* does the site's map (or the grid round you) lie over it. can: there is one. auto: what AUTO would do */
const holdSite = (H, can, auto) => can && (H.on ? H.map === 'site' : auto);
/* a key over the map: 'on' and 'see' (it is shown), 'am' (held), 'no' (not here). k: its map, now: the one shown, can: it can be opened */
const holdKey = (H, k, now, can) => H.on && H.map === k ? 'am' : k === now ? H.on ? 'see' : 'on' : can ? '' : 'no';
/* back to the map in a fight: the server it counts for, also in AUTO */
const holdStay = q => q && typeof q.stay === 'string' ? q.stay : null;
function holdLoad(t) { let q = null; try { q = JSON.parse(t); } catch (e) {} return q && q.on && ['site', 'surf', 'sys'].includes(q.map) ? {on: true, map: q.map, sys: ['stanton', 'pyro', 'nyx'].includes(q.sys) ? q.sys : null, far: !!q.far, big: !!q.big, glob: !!q.glob, stay: holdStay(q)} : {on: false, map: 'sys', sys: null, far: false, big: false, glob: false, stay: holdStay(q)}; }
if (typeof module !== 'undefined') Object.assign(module.exports, {holdMap, holdSite, holdKey, holdLoad});
"""

# before everything else on the page: the first picture asks for it already
HOLD_FIRST_JS = r"""
var HOLD=holdLoad((()=>{try{return localStorage.getItem('k7.hold')}catch(e){return null}})());HOLD.near=false;
"""

HOLD_JS = r"""
/* ---- AUTO and HOLD: the switch and what it keeps ---- */
window.K7HOLD={
 H:HOLD,now:()=>window.PLON?'site':mapMode==='surf'?'surf':'sys',
 can:k=>k==='sys'||(k==='surf'?surfOK(mapView):!$('#plTab').hidden),
 save(){HOLD.glob=SFV==='globe';try{localStorage.setItem('k7.hold',JSON.stringify({on:HOLD.on,map:HOLD.map,sys:HOLD.sys,far:HOLD.far,big:HOLD.big,glob:HOLD.glob,stay:HOLD.stay}))}catch(e){}this.say()},
 /* what is on screen stays. In a fight the size from before it, the ship is up until it is over */
 on(){if(HOLD.on)return;const h=typeof HERE!=='undefined'&&HERE;Object.assign(HOLD,{on:true,map:this.now(),sys:h&&mapView!==h.sys?mapView:null,far:!HOLD.near,big:!window.K7MAP||K7MAP.base()});this.save()},
 /* AUTO, also pressed again: what you chose is over */off(){HOLD.on=false;HOLD.stay=null;MAPF.manual=false;MAPF.key='';LP.view=null;LP.no=false;SFU=null;this.save();planShow();if(window.K7MAP)K7MAP.auto()},
 /* one of the three keys, or a system */
 pick(k,sys){if(k==='surf'&&!this.can(k))return;if(HOLD.on)Object.assign(HOLD,{map:k,sys:k==='sys'?sys||null:null,far:k==='surf'?!HOLD.near:HOLD.far});MAPF.manual=k!=='site';if(k==='site')planTab();else{LP.view=false;planShow();mapMode=k;if(k==='sys')mapView=sys||HERE.sys;localAnchor=null;drawMap()}this.save();if(window.K7MAP)K7MAP.want()},
 big(b){if(HOLD.on)HOLD.big=!!b;this.save()},
 /* the switch in the top bar and on a phone's NAV page */
 say(){$$('.hds button').forEach(b=>{const h=b.dataset.hd==='1';b.className=h===HOLD.on?h?'am':'on':'';b.setAttribute('aria-pressed',h===HOLD.on)});const k=$('.hdk');if(k){k.textContent=HOLD.on?'MANUAL':'AUTO';k.classList.toggle('on',!HOLD.on);k.classList.toggle('am',HOLD.on)}
  const n=this.now(),z=$('.navmapp .mapmodes [data-z="sys"]'),w=window.K7MAP&&K7MAP.docked()?'WHOLE SYSTEM':'SPACE';if(z&&z.textContent!==w)z.textContent=w;$$('.navmapp .mapmodes button:not(.hdk)').forEach(b=>b.classList.toggle('am',HOLD.on&&HOLD.map===n&&b.classList.contains('on')))}};
document.addEventListener('click',e=>{const b=e.target.closest('[data-hd]');if(!b)return;e.stopPropagation();const v=b.dataset.hd;if(v==='x'?!HOLD.on:v==='1')K7HOLD.on();else K7HOLD.off()},true);
/* the old keys of the map's own page: the same three */
document.addEventListener('click',e=>{const b=e.target.closest('.navmapp .mapmodes button:not(.hdk),.navmapp .sysbtn');if(!b)return;e.stopPropagation();if(b.dataset.sysn)K7HOLD.pick('sys',b.dataset.sysn);else if(b.id==='plTab')K7HOLD.pick('site');else if(b.dataset.z==='loc'){K7HOLD.pick('sys');mapMode='loc';drawMap()}else K7HOLD.pick(b.dataset.z)},true);
if(HOLD.on&&HOLD.glob)SFV='globe';
K7HOLD.say();
"""
