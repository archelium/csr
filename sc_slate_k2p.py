"""Kestrel K-7: the WEAPONS and POWER pages, the GIMBALS and FLIGHT READY deck keys and the
performance charts in the connection popup. Packed into the page by sc_slate.slate_html().

Every action a key here sends must be in sc_stats.SLATE_ACTIONS, or the server refuses it.
Explicit on and off actions only. ESP is the one setting the game offers only as a toggle.
"""

# pure helpers, run in Node by tests/test_slate_k2p.py
K2P_MODEL_JS = r"""
/* the ship is cold: main power or engines off. Shields off alone is NAV, not cold */
function pgCold(blk, P) { return !!blk && !!P && (P.powerplants !== true || P.engines !== true); }
/* what a key shows lags the stream: the change waits 1.5 s and never lands while a finger is on the deck
   or for 2 s after a press there. st: {s, at}. Returns the state to show. */
function pgHold(st, raw, now, busy) {
  if (raw === st.s) { st.at = null; return st.s; }
  if (st.at == null) st.at = now;
  if (now - st.at >= 1500 && !busy) { st.s = raw; st.at = null; }
  return st.s;
}
/* a key sends only when the game's state is known and differs */
function pgSend(cur, want) { return cur != null && cur !== want; }
/* chart path for the last n samples, right aligned, broken where a sample is missing */
function pgPath(a, n, w, h, lo, hi) {
  let d = '', pen = false;
  const k = n - a.length;
  for (let i = 0; i < a.length; i++) {
    const v = a[i];
    if (v == null || !isFinite(v)) { pen = false; continue; }
    const x = (k + i) / (n - 1) * w, y = h - (Math.min(hi, Math.max(lo, v)) - lo) / ((hi - lo) || 1) * h;
    d += (pen ? 'L' : 'M') + x.toFixed(1) + ' ' + y.toFixed(1);
    pen = true;
  }
  return d;
}
/* pub_apse2a_13459838_010 -> AUSTRALIA. The same names as CSR's region stats, a new code stays as the game writes it */
const NET_REGION = {use1: 'US EAST', usw2: 'US WEST', euw1: 'EUROPE', ape1: 'ASIA', apse2: 'AUSTRALIA'};
function netRegion(shard) {
  const m = /^[a-z]+_([a-z]+\d+)[a-z]?_/.exec(shard || '');
  return m ? NET_REGION[m[1]] || m[1].toUpperCase() : null;
}
if (typeof module !== 'undefined') module.exports = {netRegion, pgCold, pgHold, pgSend, pgPath};
"""

K2P_CSS = r"""
/* pages over the map and DEFENSE panels. The alert layer (40) and the downed card (42) stay above */
#k2pg{position:fixed;z-index:30;display:none;grid-template-rows:28px minmax(0,1fr);gap:10px;padding:12px 14px;background:linear-gradient(#0a1f28,#061419);border:1px solid #2b6b80;box-shadow:0 10px 40px rgba(0,0,0,.6);overflow:hidden;font-variant-numeric:tabular-nums}
#k2pg.on{display:grid}
#k2pg .ph{display:flex;align-items:center;justify-content:space-between}
#k2pg .pt{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;min-width:0;font-size:14px;letter-spacing:.16em;color:var(--hi)}
#k2pg .px{font:inherit;font-size:12px;letter-spacing:.12em;height:28px;padding:0 12px;border:1px solid #2b6b80;background:none;color:var(--c)}
#k2pg .pb{display:grid;gap:14px;min-height:0}
#k2pg.w .pb{grid-template-columns:minmax(0,.85fr) minmax(0,2fr)}
#k2pg.p .pb{grid-template-columns:minmax(0,1fr) minmax(0,1fr)}
#k2pg .pc{display:grid;gap:8px;align-content:start;min-width:0;overflow:hidden}
#k2pg .sl{font-size:10px;letter-spacing:.16em;color:var(--dim);height:14px;white-space:nowrap;overflow:hidden}
#k2pg .tg{display:grid;gap:8px}
#k2pg.w .tg{grid-template-columns:repeat(3,minmax(0,1fr))}
#k2pg.p .tg{grid-template-columns:repeat(2,minmax(0,1fr))}
#k2pg .t{display:grid;grid-template-rows:14px 32px;gap:6px;height:66px;padding:6px 8px;border:1px solid #1d3d48;background:rgba(8,26,34,.8);min-width:0}
#k2pg .t.r{grid-template-rows:none;grid-template-columns:minmax(0,1fr) 172px;align-items:center;height:50px}
#k2pg .tn{display:flex;justify-content:space-between;gap:6px;font-size:10px;letter-spacing:.14em;color:var(--txt);white-space:nowrap;overflow:hidden}
#k2pg .t.r .tn{flex-direction:column;gap:3px}
#k2pg .tn i{font-style:normal;color:var(--dim)}
#k2pg .tn i.y{color:#5be69a}
#k2pg .bt{display:grid;grid-auto-flow:column;grid-auto-columns:minmax(0,1fr);gap:6px}
#k2pg .k{font:inherit;height:32px;padding:0 4px;border:1px solid #2b6b80;background:#0b2630;color:var(--c);font-size:12px;letter-spacing:.1em;display:flex;flex-direction:column;align-items:center;justify-content:center;line-height:1.15;white-space:nowrap;overflow:hidden}
#k2pg .k small{font-size:9px;letter-spacing:.08em}
#k2pg .k.on{background:#5bd1e6;border-color:#5bd1e6;color:#04161c}
#k2pg .k[disabled]{opacity:.35}
#k2pg .k.cov{background:repeating-linear-gradient(-45deg,#3a2e0a 0 7px,#1c1606 7px 14px);border-color:#b8902a;color:#ffd27a}
#k2pg .k.open{background:#ff2d43;border-color:#ff2d43;color:#fff}
#k2pg .k.fr{height:60px;font-size:15px;letter-spacing:.16em}
#k2pg .k.fr small{font-size:10px}
#k2pg .k.fr.g{border-color:#5be69a;color:#5be69a;background:rgba(91,230,154,.08)}
#k2pg .gn{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:2px 8px;align-items:center;height:44px;padding:4px 8px;border:1px solid #1d3d48;background:rgba(8,26,34,.8)}
#k2pg .gn b{font-weight:400;font-size:13px;color:var(--hi);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#k2pg .gn i{font-style:normal;font-size:10px;letter-spacing:.1em;color:var(--dim)}
#k2pg .gn .k2k{grid-row:1/3;grid-column:2}
#k2pg .cm{display:grid;grid-template-columns:1fr 1fr;gap:8px}
#k2pg .cm div{height:56px;padding:5px 8px;border:1px solid #1d3d48;background:rgba(8,26,34,.8);font-size:10px;letter-spacing:.14em;color:var(--txt)}
#k2pg .cm b{display:block;font-size:26px;letter-spacing:0;color:var(--hi)}
#k2pg.m{padding:10px}
#k2pg.m .pb{grid-template-columns:minmax(0,1fr)!important;overflow-y:auto;align-content:start}
#k2pg.m .tg{grid-template-columns:repeat(2,minmax(0,1fr))!important}
#k2pg.m .t.r{grid-template-columns:minmax(0,1fr) 150px}
#k2pg.m .pc{overflow:visible}
#k2pg .nd{font-size:12px;letter-spacing:.12em;color:var(--dim)}
@keyframes k2ph{from{width:0}to{width:100%}}
.btn[data-id="fr"]>*{transform:translateY(-5px)}
/* ready: light circles on both rings in opposite directions, the core glows, a ring runs outwards */
@keyframes k2jo{to{transform:rotate(360deg)}}@keyframes k2jl{0%,100%{opacity:0}50%{opacity:1}}@keyframes k2jr{0%{transform:scale(1);opacity:.9}100%{transform:scale(1.5);opacity:0}}
#k2netpop.ch{width:380px}
#k2netpop.ch{overflow:auto;scrollbar-width:none}
#k2netpop .sy{margin-top:8px;padding-top:7px;border-top:1px solid rgba(255,255,255,.08)}#k2netpop .sh1{display:flex;justify-content:space-between;gap:8px;font-size:11px;line-height:14px;height:14px;letter-spacing:.08em;font-weight:600;color:var(--dim);white-space:nowrap}#k2netpop .sh1 b{color:#ffb347}
#k2netpop .g4{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:6px;margin-top:6px}#k2netpop .g4 div{min-width:0;padding:5px 7px;border-radius:4px;background:#07090b}#k2netpop .g4 i{display:block;font-style:normal;font-size:9.5px;line-height:12px;letter-spacing:.05em;color:var(--dim)}#k2netpop .g4 b{display:block;font-size:17px;line-height:20px;color:var(--hi);white-space:nowrap;font-variant-numeric:tabular-nums}#k2netpop .g4 b.warn{color:#ffb347}#k2netpop .g4 b.bad{color:#ff5468}
@media(max-height:760px){#k2netpop .sy{margin-top:4px;padding-top:5px}#k2netpop .g4{margin-top:4px;gap:4px}#k2netpop .g4 div{display:flex;justify-content:space-between;align-items:baseline;gap:3px;padding:1px 5px}#k2netpop .g4 i{font-size:8.5px;letter-spacing:0}#k2netpop .g4 b{font-size:12px;line-height:16px}}
#k2netpop .ph1{display:flex;justify-content:space-between;align-items:center}
#k2netpop .st{font-size:11px;letter-spacing:.1em;color:#5be69a}#k2netpop .st.warn{color:#ffb347}#k2netpop .st.bad{color:#ff5468}
#k2netpop .sv{margin-top:8px;padding:8px 10px;border:1px solid #1d4351;background:#07171e}
#k2netpop .sv b{display:block;font-size:19px;line-height:22px;letter-spacing:.04em;color:var(--hi);white-space:nowrap;overflow:hidden}
#k2netpop .sv i{display:block;font-style:normal;font-size:12px;line-height:16px;letter-spacing:.1em;color:var(--c)}
#k2netpop .sv .pp{color:var(--hi)}
#k2netpop .sv small{display:block;margin-top:3px;font-size:10px;line-height:14px;letter-spacing:.04em;color:var(--mute);overflow-wrap:anywhere}
#k2new{position:fixed;left:50%;top:calc(env(safe-area-inset-top,0px) + 8px);transform:translateX(-50%);z-index:58;height:44px;padding:0 20px;font:inherit;font-size:14px;font-weight:700;letter-spacing:.1em;background:#5bd1e6;color:#04121a;border:0;box-shadow:0 4px 18px rgba(0,0,0,.6);cursor:pointer;white-space:nowrap}
#k2netpop .af{display:flex;align-items:center;gap:10px;margin-top:8px}
#k2netpop .af button{flex:none;width:112px;min-height:40px;font:inherit;font-size:12px;letter-spacing:.08em;background:#0a222c;border:1px solid #2b6b80;color:var(--c);cursor:pointer}
#k2netpop .af button.on{background:#5bd1e6;border-color:#5bd1e6;color:#04121a;font-weight:700}
#k2netpop .af span{font-size:10.5px;line-height:14px;letter-spacing:.06em;color:var(--dim)}#k2netpop .af span.bad{color:#ffb347}
#k2netpop .ct b.warn{color:#ffb347}#k2netpop .ct b.bad{color:#ff5468}
#k2netpop .ch2{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:10px 14px;margin:12px 0 2px}
#k2netpop .cc{display:grid;gap:3px;min-width:0}
#k2netpop .cc.w{grid-column:1/-1}
#k2netpop .ct{display:flex;justify-content:space-between;align-items:baseline;font-size:10px;letter-spacing:.12em;color:var(--dim);white-space:nowrap}
#k2netpop .ct b{font-size:20px;line-height:22px;letter-spacing:0;color:var(--hi);min-width:5ch;text-align:right;font-variant-numeric:tabular-nums}
#k2netpop .cc svg{display:block;width:100%;height:34px;background:#07171e}
#k2netpop .mb{height:8px;background:#07171e}#k2netpop .mb i{display:block;height:100%;background:#9d8cff}
#k2netpop .cs{font-size:9.5px;letter-spacing:.08em;color:var(--dim);height:12px;white-space:nowrap}
"""

K2P_JS = r"""
/* ---------- WEAPONS and POWER pages ---------- */
/* settings: [id, title, read, [[label, value, action], ...]]. One action per value, ESP has its toggle */
const PGW=(f)=>()=>MODEL.gimbalsLocked==null?null:!!(MODEL.weaponSettings||{})[f];
const PGP=(f)=>()=>MODEL.pwrBlk?(MODEL.power||{})[f]===true:null;
/* enabled is the setting. active only says it is working right now (proximity assist: near something, engines on) */
const PGI=(f,inv)=>()=>{const I=MODEL.ifcs||{};if(!Object.keys(I).length)return null;const v=!!(I[f]&&I[f].enabled);return inv?!v:v};
const PGK={};
[['gim','GIMBALS',PGW('gimbals_locked'),[['LOCKED',true,'v_weapon_gimbals_state_set_locked'],['FREE',false,'v_weapon_gimbals_state_set_unlocked']]],
 ['stg','STAGGERED FIRE',PGW('staggered_fire'),[['ON',true,'v_weapon_staggered_fire_on'],['OFF',false,'v_weapon_staggered_fire_off']]],
 ['prl','PRECISION LINES',PGW('precision_lines'),[['ON',true,'v_weapon_pip_prec_line_on'],['OFF',false,'v_weapon_pip_prec_line_off']]],
 ['lag','PIPS',PGW('use_lag_pips'),[['LEAD',false,'v_weapon_pip_set_lead'],['LAG',true,'v_weapon_pip_set_lag']]],
 ['sgl','PIP TYPE',PGW('use_single_pips'),[['SINGLE',true,'v_weapon_pip_combination_type_set_single'],['GROUP',false,'v_weapon_pip_combination_type_set_combined_weapon_group']]],
 ['fad','FADING PIPS',PGW('use_fading_pips'),[['ON',true,'v_weapon_pip_fade_on'],['OFF',false,'v_weapon_pip_fade_off']]],
 ['mag','LARGE WEAPON UI',PGW('magnified_ui'),[['ON',true,'v_weapon_ui_scale_on'],['OFF',false,'v_weapon_ui_scale_off']]],
 ['mp','MAIN POWER',PGP('powerplants'),[['ON',true,'v_power_set_on'],['OFF',false,'v_power_set_off']]],
 ['en','THRUSTERS',PGP('engines'),[['ON',true,'v_power_set_thrusters_on'],['OFF',false,'v_power_set_thrusters_off']]],
 ['sh','SHIELDS',PGP('shield_generators'),[['ON',true,'v_power_set_shields_on'],['OFF',false,'v_power_set_shields_off']]],
 ['wp','WEAPONS',PGP('weapons'),[['ON',true,'v_power_set_weapons_on'],['OFF',false,'v_power_set_weapons_off']]],
 /* the game takes _on/_off for decoupling and proximity assist and does nothing (Zeus, 2026-12-25). The decoupling toggle works,
    pgTap only sends it when the state differs. v_ifcs_toggle_esp does nothing either, landed or in space: no ESP key */
 ['dc','DECOUPLED',PGI('ifcs_coupled',1),[['ON',true,'v_ifcs_vector_decoupling_toggle'],['OFF',false,'v_ifcs_vector_decoupling_toggle']]],
 ['gs','G-SAFE',PGI('ifcs_g_safe'),[['ON',true,'v_ifcs_gsafe_on'],['OFF',false,'v_ifcs_gsafe_off']]],
 ['px','PROXIMITY ASSIST',PGI('ifcs_proximity_assist'),[['ON',true,'v_ifcs_proximity_assist_toggle'],['OFF',false,'v_ifcs_proximity_assist_toggle']]],
 ['gc','GRAVITY COMP',PGI('ifcs_gravity_compensation'),[['ON',true,'v_ifcs_gravity_compensation_on'],['OFF',false,'v_ifcs_gravity_compensation_off']]],
 ['lim','SPEED LIMITER',PGI('ifcs_speed_limiter'),[['ON',true,'v_ifcs_speed_limiter_on'],['OFF',false,'v_ifcs_speed_limiter_off']]]
].forEach(([id,t,r,b])=>PGK[id]={t,r,b});
const PGC={s:false,at:null};
const pgColdNow=()=>pgCold(MODEL.pwrBlk,MODEL.power);
/* keys of the pages and the deck: pg-<setting>-<button index>, fr (FLIGHT READY) */
function pgKey(id){const m=/^pg-(\w+)-(\d)$/.exec(id);if(m){const K=PGK[m[1]],B=K&&K.b[+m[2]];return B?[B[2],K.r]:null}
 if(id==='fr')return ['v_flightready',pgColdNow];
 /* JUMP in the quantum display: one tap, confirmed when the quantum state moves */
 if(id==='jump')return ['v_toggle_qdrive_engagement',()=>(MODEL.flight.quantum||{}).state];return undefined}
keyAct=(o=>id=>{const k=pgKey(id);return k===undefined?o(id):k})(keyAct);
BTN.fr={kind:'fr'};BTN.wpn={icon:'i-cross',l:'WEAPONS',kind:'mom',s:'SETTINGS'};
/* a gunner opens WEAPONS from a key of its own */
buildDeck=(o=>c=>{const D=o(c);if(seat==='gunner'&&MODEL.gimbalsLocked!=null)D.list.unshift({id:'wpn',...BTN.wpn});return D})(buildDeck);
/* main power off always under the cover, engines off too while flying */
const pgFly=()=>MODEL.flight.landed!==true;
const pgCov=(id,i)=>i===1&&(id==='mp'||id==='en'&&pgFly());
function pgTap(id,i){const K=PGK[id],B=K&&K.b[i];if(!B)return;const cur=K.r(),kid='pg-'+id+'-'+i;
 if(cur==null||B[1]!=null&&!pgSend(cur,B[1]))return;
 if(pgCov(id,i)){const now=Date.now();if(!(COVER.id===kid&&now<COVER.until)){COVER.id=kid;COVER.until=now+COVER_MS;pgDraw();return}COVER.id=null}
 press(kid);pgDraw()}
function pgSet(id,row){const K=PGK[id],v=K.r(),none=v==null;
 const bs=K.b.map((B,i)=>{const kid='pg-'+id+'-'+i,P=PEND[kid],ps=pendSub(kid),cov=pgCov(id,i),open=cov&&COVER.id===kid&&Date.now()<COVER.until;
  const sub=ps?ps.toUpperCase():open?(pgFly()?'SHIP WILL FALL':'TAP TO CONFIRM'):cov?'COVER':'';
  return `<button class="k${B[1]!=null&&v===B[1]?' on':''}${cov?' cov':''}${open?' open':''}${P?' p-'+P.ph:''}" data-k="${id}" data-i="${i}"${none?' disabled':''}>${open?'CONFIRM':B[0]}${sub?`<small>${esc(sub)}</small>`:''}</button>`}).join('');
 /* the lit button is the state. A row and the ESP toggle say it in words */
 const st=none?'NO DATA':row||K.b[0][1]==null?(v?'ON':'OFF'):'';
 return `<div class="t${row?' r':''}"><div class="tn">${K.t}<i class="${v?'y':''}">${st}</i></div><div class="bt">${bs}</div></div>`}
function pgWeapons(){const W=MODEL.weapons||[],rd=W.filter(w=>w[2]&&w[3]).length,cm=MODEL.cm||{},S=MODEL.weaponSettings||{},blk=MODEL.gimbalsLocked!=null;
 const gun=w=>`<div class="gn"><b>${esc(w[0])}</b><span class="k2k${w[2]&&w[3]?'':w[2]?' a':' off'}">${!w[2]?'NO POWER':w[3]?'READY':'CHARGING'}</span><i>${esc(w[1]||'')}${w[4]?'':' · NOT IN GROUP'}</i></div>`;
 return `<div class="pc"><div class="sl">GUNS · ${W.length?rd+'/'+W.length:'NONE'}${MODEL.preset?' · '+esc(MODEL.preset).toUpperCase():''}</div>${W.slice(0,4).map(gun).join('')}${W.length>4?`<div class="sl">+${W.length-4} MORE</div>`:''}
  ${seat==='pilot'?`<div class="sl">COUNTERMEASURES</div><div class="cm"><div>DECOYS<b>${cm.decoy==null?'—':cm.decoy}</b></div><div>NOISE<b>${cm.noise==null?'—':cm.noise}</b></div></div>`:''}</div>
  <div class="pc"><div class="sl">SETTINGS${blk?'':' · NO DATA'}</div><div class="tg">${['gim','stg','prl','lag','sgl','fad','mag'].map(k=>pgSet(k)).join('')}
  <div class="t"><div class="tn">CONVERGENCE<i></i></div><div class="nd">${blk?(S.fallback_convergence_distance?'FALLBACK':'AUTO'):'NO DATA'}<br>SET IN GAME</div></div></div></div>`}
/* WEAPONS: pilot, or a gunner when the game sends that seat's settings. POWER: pilot with the power block */
const pgOk=k=>k==='w'?seat==='pilot'||seat==='gunner'&&MODEL.gimbalsLocked!=null:seat==='pilot'&&(!!MODEL.pwrBlk||VK()!=='space'&&!!(MODEL.pips&&MODEL.pips.on));/* most ground vehicles send no power block, the pip keys work without one */
function pgOpen(k){if(!MODEL.live||!pgOk(k))return;K2.pg=k;pgDraw()}
function pgClose(){K2.pg=null;pgDraw()}
/* one writer: the page's html only changes when its text does */
function pgDraw(){let el=$('#k2pg');const k=K2.pg;
 if(!el){document.body.insertAdjacentHTML('beforeend','<div id="k2pg" class="k2"></div>');el=$('#k2pg');
  el.addEventListener('click',e=>{const b=e.target.closest('button');if(!b)return;e.stopPropagation();if(b.dataset.x)return pgClose();if(b.dataset.sys){pgClose();return tabTo('sys')}if(b.dataset.fr)return PGC.s&&press('fr');if(b.dataset.k)pgTap(b.dataset.k,+b.dataset.i)})}
 el.classList.toggle('on',!!k);if(!k){K2.pgh='';return}
 /* tablet: over MAIN's scene. Phone: the whole page between the top bar and the tabs */
 if(phone){const A=$('#threat').getBoundingClientRect(),D=$('#bezel').getBoundingClientRect();overBox(el,8,A.bottom+6,innerWidth-16,D.top-A.bottom-12)}else if(window.KMAIN){const b=KMAIN.box();overBox(el,b.left,b.top,b.width,b.height)}
 el.classList.toggle('w',k==='w');el.classList.toggle('p',k==='p');el.classList.toggle('m',!!phone);
 const h=`<div class="ph"><span class="pt">${k==='w'?'WEAPONS':phone?'POWER':'POWER MANAGEMENT'} · ${esc((SH().short||'').toUpperCase())}</span>${k==='p'?'<button class="px" data-sys="1">SYSTEMS ›</button>':''}<button class="px" data-x="1">✕ CLOSE</button></div><div class="pb">${k==='w'?pgWeapons():pgPower()}</div>`;
 if(K2.pgh!==h){K2.pgh=h;el.innerHTML=h}}
/* K2.dk: a finger is on the keys, K2.dkAt: when it was last (MAIN sets both). FLIGHT READY takes the QUANTUM key while the ship is cold.
   A hold on GUNS for 0.4 s opens the WEAPONS page */
K2.dkAt=0;K2.dk=false;
setInterval(()=>{if(document.hidden)return;
 const was=PGC.s,s=pgHold(PGC,seat==='pilot'&&MODEL.live&&pgColdNow(),Date.now(),K2.dk||Date.now()-K2.dkAt<2000);if(s!==was)deckRedraw();
 if(K2.pg&&(!MODEL.live||!pgOk(K2.pg)||!$('#page-ship.on')))pgClose();else if(K2.pg)pgDraw()},250);
/* ---------- connection popup: 2 min of performance, 2 samples a second ---------- */
const PGN=[];
setInterval(()=>{const N=MODEL.live?MODEL.net:null;PGN.push(N?{p:N.ping,f:N.fps,t:N.fps?1000/N.fps:null,s:N.sfps,v:N.vram,m:N.vramMax,g:N.gpu}:null);if(PGN.length>240)PGN.shift()},500);
/* anti-AFK (sc_afk): the timer runs in CSR, this is its switch */
/* read off the screen, with its age */
function ageTxt(s){return s<60?'NOW':s<5400?Math.round(s/60)+' MIN AGO':Math.round(s/3600)+' H AGO'}
function afkRow(){const A=MODEL.afk;if(!A)return '';
 const t=!A.on||!A.err?'':A.err==='ACTIONS_OFF'?'TURN ON GAME TELEMETRY ACTIONS IN THE GAME':'REJECTED BY GAME · RETRYING';
 return `<div class="af"><button type="button" data-afk="1" class="${A.on?'on':''}">ANTI-AFK ${A.on?'ON':'OFF'}</button>${t?`<span class="bad">${t}</span>`:''}</div>`}
/* AFK in the top bar while the switch is on, amber when the game refuses. A tap opens the popup */
/* CSR was updated while this page stayed open, the Home Screen app keeps a page for days */
function newVer(){const m=document.querySelector('meta[name=csr]'),a=m&&m.content,v=(LASTP||{}).app,on=!!v&&!!a&&!a.includes('__APP__')&&v!==a;let b=$('#k2new');if(!on){if(b)b.remove();return}
 if(!b){b=document.createElement('button');b.id='k2new';b.type='button';b.textContent='NEW VERSION · TAP TO RELOAD';b.onclick=()=>location.reload();document.body.appendChild(b)}}
setInterval(newVer,2000);
function afkLight(){const n=$('#k2net'),A=MODEL.afk,on=!!(n&&A&&A.on);let b=$('#k2afk');
 if(!on||(b&&b.nextElementSibling!==n)){if(b)b.remove();b=null}if(!on)return;
 if(!b){b=document.createElement('span');b.id='k2afk';b.textContent='AFK';b.onclick=e=>{e.stopPropagation();n.click()};n.parentNode.insertBefore(b,n)}
 b.className=A.err?'bad':''}
/* the top bar is rebuilt over and over: put the light back in the same go, the air band lines up on it */
{const t0=threat;threat=function(){t0();afkLight()}}
/* the popup is redrawn while open, a click could miss its button: react to the touch itself */
document.addEventListener('pointerdown',e=>{const b=e.target.closest&&e.target.closest('#k2netpop [data-afk]');if(!b||!MODEL.afk)return;e.preventDefault();const on=!MODEL.afk.on;
 fetch(api('/api/telemetry/afk'),{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json'},body:JSON.stringify({on})}).then(r=>r.json()).then(r=>{if(r.ok){MODEL.afk=r.afk;k2NetPop()}else toast('i-bell','tip','ANTI-AFK NOT SAVED',true)}).catch(()=>toast('i-bell','tip','ANTI-AFK NOT SAVED',true))},true);
k2NetPop=(o=>()=>{o();const p=$('#k2netpop'),N=MODEL.net;if(!p)return;p.classList.toggle('ch',!!N);if(!N){p.insertAdjacentHTML('beforeend',afkRow());return}
 /* while the top bar is being rebuilt its buttons are missing and the ping sits elsewhere: keep the last place */
 const b=$('#k2net');if(b&&(phone||$('#sndBtn')||!K2.at0)){const r=b.getBoundingClientRect();K2.at0=[Math.max(8,Math.min(innerWidth-388*pageZ,r.right-380*pageZ))+'px',(r.bottom+6)+'px']}
 if(K2.at0)[p.style.left,p.style.top]=K2.at0;
 const col=k=>PGN.map(x=>x?x[k]:null),num=a=>a.filter(v=>v!=null&&isFinite(v)),f0=v=>v==null||!isFinite(v)?'—':Math.round(v);
 const ch=(l,v,u,a,lo,hi,c,sub,w,k)=>`<div class="cc${w?' w':''}"><div class="ct">${l}<b class="${k||''}">${v}<small> ${u}</small></b></div><svg viewBox="0 0 200 34" preserveAspectRatio="none"><path d="${pgPath(a,240,200,34,lo,hi)}" fill="none" stroke="${c}" stroke-width="1.5" vector-effect="non-scaling-stroke"/></svg><div class="cs">${sub}</div></div>`;
 const P=col('p'),F=col('f'),T=col('t'),S=col('s'),V=col('v'),G=col('g'),ng=num(G),np=num(P),nf=num(F),nt=num(T),ns=num(S),vm=N.vramMax;
 const lo=a=>a.length?Math.round(Math.min(...a)):'—',hi=a=>a.length?Math.round(Math.max(...a)):'—';
 const V1=netVerdict(N,netUsual())||{cls:'',txt:'NO LINK DATA',link:'ok',srv:'ok'},cl=k=>k==='ok'||!k?'':k,L=(MODEL.log||{}).server||{},sh=N.shard||L.shard,sm=/^pub_([a-z]{2})[a-z0-9]*_\d+_(\d+)$/.exec(sh||''),nm=shardName(),
  rg=sm?`${netRegion(sh)} · SHARD ${sm[2]}`:'',big=nm||rg||'SERVER UNKNOWN',lost=N.loss==null?'':`<span${N.loss>=1?` style="color:${N.loss>=5?'#ff5468':'#ffb347'}"`:''}>LOSS ${N.loss.toFixed(1)} %</span>`;
 p.innerHTML=`<div class="ph1"><span class="lb">${ic('i-ping','ic')}PERFORMANCE</span><span class="st ${cl(V1.cls)}">${V1.txt}</span></div>
  <div class="sv"><b>${esc(big)}</b>${nm&&rg?`<i>${rg}</i>`:''}${L.pop?`<i class="pp">${L.pop.shard} PLAYERS · ${L.pop.srv} ON THIS SERVER · ${ageTxt(L.pop.age)}</i>`:''}<small>${esc([sh,L.addr?L.addr+(L.port?':'+L.port:''):null].filter(Boolean).join(' · '))||'—'}</small></div>${afkRow()}
  <div class="ch2">${ch('PING',f0(N.ping),'ms',P,0,Math.max(100,...np)*1.15,'#5bd1e6',(np.length?`LOW ${lo(np)} · HIGH ${hi(np)} MS · 2 MIN`:'')+(lost?' · '+lost:''),1,cl(V1.link))}
  ${ch('SERVER FPS',f0(N.sfps),'',S,0,Math.max(30,...ns),'#ffb347',ns.length?`LOW ${lo(ns)}`:'',0,cl(V1.srv))}${ch('YOUR FPS',f0(N.fps),'',F,0,Math.max(60,...nf),'#5be69a',nf.length?`LOW ${lo(nf)}`:'')}
  ${ch('FRAME TIME',N.fps?f0(1000/N.fps):'—','ms',T,0,Math.max(40,...nt),'#5bd1e6',nt.length?`HIGH ${hi(nt)} MS`:'')}${/* GPU time says what slows a frame. Not every PC gets video memory from the game (5.0.205) */ch('GPU TIME',N.gpu==null?'—':N.gpu.toFixed(1),'ms',G,0,Math.max(20,...ng),'#9d8cff',ng.length?`HIGH ${hi(ng)} MS`:'')}${N.vram!=null?ch('VIDEO MEMORY',(N.vram/1024).toFixed(1),vm?'/ '+(vm/1024).toFixed(1)+' GB':'GB',V,0,vm||Math.max(1,...num(V)),'#9d8cff',vm?`${Math.round(N.vram/vm*100)} % USED`:'',1):''}${N.vram==null&&L.mem?`<div class="cc w"><div class="ct">VIDEO MEMORY<b class="${L.mem.used>=.95*L.mem.total?'warn':''}">${(L.mem.used/1024).toFixed(1)}<small> / ${(L.mem.total/1024).toFixed(1)} GB</small></b></div><div class="mb"><i style="width:${Math.min(100,L.mem.used/L.mem.total*100).toFixed(1)}%"></i></div><div class="cs">${Math.round(L.mem.used/L.mem.total*100)} % USED · ${ageTxt(L.mem.age)}</div></div>`:''}</div>`})(k2NetPop);
/* the server name stays on one line: a long one gets smaller */
/* the server you are on since you joined it, counted in CSR (sc_servers): every device shows the same */
function stayText(s){const m=Math.floor(s/60);return m<60?m+' MIN':Math.floor(m/60)+' H '+m%60+' MIN'}
function stayRow(Y,shard){if(!Y||!shard||Y.shard!==shard)return'';const c=(l,v,k)=>`<div><i>${l}</i><b class="${k||''}">${v}</b></div>`,q=v=>v<10?'bad':v<15?'warn':'';
 return `<div class="sy"><div class="sh1"><span>THIS SERVER, ${stayText(Y.secs)}</span><b>${Y.hold==='gpu'?'HELD BACK BY GRAPHICS CARD':Y.hold==='cpu'?'HELD BACK BY PROCESSOR':''}</b></div><div class="g4">${c('AVERAGE',Math.round(Y.avg)+' fps',q(Y.avg))}${c('LOWEST',Math.round(Y.low)+' fps')}${c('SLOW',Y.slow+' %')}${c('SERVERS',Y.servers)}</div></div>`}
k2NetPop=(o=>()=>{o();const p=$('#k2netpop'),N=MODEL.net;if(!p||!N)return;p.insertAdjacentHTML('beforeend',stayRow(MODEL.stay,N.shard));p.style.maxHeight=Math.max(120,(innerHeight-(parseFloat(p.style.top)||0)-8)/pageZ)+'px'})(k2NetPop);
k2NetPop=(o=>()=>{o();const b=$('#k2netpop .sv b');if(b&&b.scrollWidth>b.clientWidth)b.style.fontSize=Math.floor(190*b.clientWidth/b.scrollWidth)/10+'px'})(k2NetPop);
"""
