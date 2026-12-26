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
/* PING always starts the second row, under NAV / SCM. lead: cells before the list (NAV / SCM 1, SET MODE 2). The columns as deckRender lays them out */
function pingFirst(list, lead, up) {
  const i = list.findIndex(b => b.id === 'ping'), n = lead + list.length, cols = n < 12 ? Math.ceil(n / 2) : up ? 4 : 6, at = cols - lead;
  if (i < 0 || at < 0 || at >= list.length) return list;
  const l = list.filter((_, k) => k !== i);
  l.splice(at, 0, list[i]);
  return l;
}
if (typeof module !== 'undefined') module.exports = {pingFirst, netRegion, pgCold, pgHold, pgSend, pgPath};
"""

K2P_CSS = r"""
/* pages over the map and DEFENSE panels. The alert layer (40) and the downed card (42) stay above */
#k2pg{position:fixed;z-index:30;display:none;grid-template-rows:28px minmax(0,1fr);gap:10px;padding:12px 14px;background:linear-gradient(#0a1f28,#061419);border:1px solid #2b6b80;box-shadow:0 10px 40px rgba(0,0,0,.6);overflow:hidden;font-variant-numeric:tabular-nums}
#k2pg.on{display:grid}
#k2pg .ph{display:flex;align-items:center;justify-content:space-between}
#k2pg .pt{font-size:14px;letter-spacing:.16em;color:var(--hi)}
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
#k2pg .k.p-sent{border-color:#ffb347;color:#ffb347}
#k2pg .k.p-err,#k2pg .k.p-none{border-color:#ff5468;color:#ff8a94}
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
#phmain .phlights.pga{cursor:pointer;position:relative;padding-right:14px}
#phmain .phlights.pga::after{content:'›';position:absolute;right:2px;top:50%;transform:translateY(-50%);color:var(--c)}
#k2pg .nd{font-size:12px;letter-spacing:.12em;color:var(--dim)}
#deck [data-op="GUNS"]{position:relative}
#deck .pgh{position:absolute;right:8px;top:5px;font-style:normal;color:var(--c)}
#deck .seg.hold::after{content:'';position:absolute;left:0;bottom:0;height:3px;background:var(--c);animation:k2ph .4s linear forwards}
@keyframes k2ph{from{width:0}to{width:100%}}
#app #deck .btn.fr{color:#5be69a!important;box-shadow:inset 0 0 0 1px #2fa77a,inset 0 -2px 0 rgba(0,0,0,.35)!important}
.btn[data-id="fr"]>*{transform:translateY(-5px)}
#k2f .k2s.pga{cursor:pointer}
#k2f .k2s.pga>.lb::after{content:'›';position:absolute;right:7px;top:6px;color:var(--c)}
#k2f .hzjump{position:absolute;z-index:3;border-radius:50%;border:2px solid #b9a8ff;background:radial-gradient(circle at 50% 42%,#2f8f62,#0d3a30 48%,#1c1440 100%);color:#fff;font:inherit;font-weight:700;align-items:center;justify-content:center;box-shadow:0 0 22px rgba(157,140,255,.55),inset 0 0 18px rgba(157,140,255,.45);cursor:pointer;padding:0}
/* the label is centred on its own. SENT and NO EFFECT sit below it and don't move it */
#k2f .hzjump .jt{display:block;text-align:center;font-size:25px;line-height:25px;letter-spacing:.14em;margin-right:-.14em;text-shadow:0 0 10px rgba(91,230,154,.8)}
#k2f .hzjump .jt small{display:block;font-size:12px;line-height:15px;letter-spacing:.14em;color:#d6ccff;text-shadow:none}
#k2f .hzjump .js{position:absolute;left:0;right:0;bottom:17%;text-align:center;font-size:10px;line-height:12px;letter-spacing:.1em}
#k2f .hzjump.p-sent .js{color:#ffd9a0}
#k2f .hzjump.p-none,#k2f .hzjump.p-err{border-color:#ff5468;color:#ffc2ca}
/* ready: light circles on both rings in opposite directions, the core glows, a ring runs outwards */
#k2f .hzjump i{position:absolute;border-radius:50%;pointer-events:none;z-index:-1}
#k2f .hzjump .o1,#k2f .hzjump .o2{-webkit-mask:radial-gradient(farthest-side,transparent calc(100% - var(--w)),#000 calc(100% - var(--w) + 1px));mask:radial-gradient(farthest-side,transparent calc(100% - var(--w)),#000 calc(100% - var(--w) + 1px))}
#k2f .hzjump .o1{--w:7px;inset:-17%;background:conic-gradient(transparent 0 8%,rgba(157,140,255,.15) 14%,#9d8cff 44%,#f3efff 50%,transparent 50.5% 58%,rgba(157,140,255,.15) 64%,#9d8cff 94%,#f3efff 100%);animation:k2jo 1.8s linear infinite}
#k2f .hzjump .o2{--w:9px;inset:-36%;background:conic-gradient(#f3efff 0,#c05cff 5%,rgba(192,92,255,.12) 30%,transparent 34%);animation:k2jo 2.6s linear infinite reverse}
#k2f .hzjump .gl{inset:0;background:radial-gradient(circle,rgba(125,255,190,.6),rgba(157,140,255,.25) 72%);animation:k2jl 1.2s ease-in-out infinite}
#k2f .hzjump .rg{inset:-2px;border:3px solid #b9a8ff;animation:k2jr 1.2s ease-out infinite}
#k2f .hzjump.p-sent .o1{animation-duration:.6s}#k2f .hzjump.p-sent .o2{animation-duration:.8s}
#k2f .hzjump.p-none i,#k2f .hzjump.p-err i{display:none}
@keyframes k2jo{to{transform:rotate(360deg)}}@keyframes k2jl{0%,100%{opacity:0}50%{opacity:1}}@keyframes k2jr{0%{transform:scale(1);opacity:.9}100%{transform:scale(1.5);opacity:0}}
@media (prefers-reduced-motion:reduce){#k2f .hzjump i{animation:none}#k2f .hzjump .gl{opacity:.35}#k2f .hzjump .rg{display:none}}
#k2f .hzjump.p-sent{border-color:#ffb347;color:#ffd9a0}
#k2f .hzjump.p-none,#k2f .hzjump.p-err{border-color:#ff5468;color:#ffc2ca}
#k2netpop.ch{width:380px}
#k2netpop .ph1{display:flex;justify-content:space-between;align-items:center}
#k2netpop .st{font-size:11px;letter-spacing:.1em;color:#5be69a}#k2netpop .st.warn{color:#ffb347}#k2netpop .st.bad{color:#ff5468}
#k2netpop .sv{margin-top:8px;padding:8px 10px;border:1px solid #1d4351;background:#07171e}
#k2netpop .sv b{display:block;font-size:19px;line-height:22px;letter-spacing:.04em;color:var(--hi);white-space:nowrap;overflow:hidden}
#k2netpop .sv i{display:block;font-style:normal;font-size:12px;line-height:16px;letter-spacing:.1em;color:var(--c)}
#k2netpop .sv .pp{color:var(--hi)}
#k2netpop .sv small{display:block;margin-top:3px;font-size:10px;line-height:14px;letter-spacing:.04em;color:var(--mute);overflow-wrap:anywhere}
#k2new{position:fixed;left:50%;top:calc(env(safe-area-inset-top,0px) + 8px);transform:translateX(-50%);z-index:58;height:44px;padding:0 20px;font:inherit;font-size:14px;font-weight:700;letter-spacing:.1em;background:#5bd1e6;color:#04121a;border:0;box-shadow:0 4px 18px rgba(0,0,0,.6);cursor:pointer;white-space:nowrap}
#app .threat #k2afk{margin-left:auto;display:inline-flex;align-items:center;height:22px;padding:0 8px;box-sizing:border-box;border:1px solid #5bd1e6;background:#5bd1e6;color:#04121a;font-size:11px;font-weight:700;letter-spacing:.08em;flex:none;cursor:pointer}#app .threat #k2afk.bad{background:#ffb347;border-color:#ffb347}#app .threat #k2afk+#k2net{margin-left:6px}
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
  el.addEventListener('click',e=>{const b=e.target.closest('button');if(!b)return;e.stopPropagation();if(b.dataset.x)return pgClose();if(b.dataset.fr)return PGC.s&&press('fr');if(b.dataset.k)pgTap(b.dataset.k,+b.dataset.i)})}
 el.classList.toggle('on',!!k);if(!k){K2.pgh='';return}
 /* tablet: over the map and DEFENSE. Phone: the whole page between the top bar and the tabs */
 const a=phone?$('#threat'):document.querySelector('#page-ship .hero>.panel'),d=phone?$('#bezel'):document.querySelector('#page-ship .defense');if(a&&d){const D=d.getBoundingClientRect(),A=!phone&&app.classList.contains('cview')?D:a.getBoundingClientRect(),/* combat view: the map is a drawer off screen */
  l=Math.min(A.left,D.left),t=Math.min(A.top,D.top);if(phone)overBox(el,8,A.bottom+6,innerWidth-16,D.top-A.bottom-12);else overBox(el,l,t,Math.max(A.right,D.right)-l,Math.max(A.bottom,D.bottom)-t)}
 el.classList.toggle('w',k==='w');el.classList.toggle('p',k==='p');el.classList.toggle('m',!!phone);
 const h=`<div class="ph"><span class="pt">${k==='w'?'WEAPONS':'POWER MANAGEMENT'} · ${esc((SH().short||'').toUpperCase())}</span><button class="px" data-x="1">✕ CLOSE</button></div><div class="pb">${k==='w'?pgWeapons():pgPower()}</div>`;
 if(K2.pgh!==h){K2.pgh=h;el.innerHTML=h}}
/* ---------- deck: FLIGHT READY on QUANTUM while cold ---------- */
btnHtml=(o=>b=>{/* JUMP sits in the quantum display, the slot opens the starmap to pick a target. The phone has no JUMP and keeps QUANTUM */if(b.id==='qt'&&!phone&&seat==='pilot'&&!PGC.s)return o({id:'star',...BTN.star});
 if(b.id==='qt'&&seat==='pilot'&&PGC.s){const P=PEND.fr,ps=pendSub('fr');
  return `<button class="btn cut fr${P?' p-'+P.ph:''}" data-id="fr">${ic('i-power')}<span class="bl">FLIGHT READY</span><small>${esc(ps||'SHIP COLD')}</small></button>`}
 return o(b)})(btnHtml);
deckHtml=(o=>c=>seat!=='pilot'?o(c):o(c).replace('GUNS</button>','GUNS<i class="pgh">›</i></button>'))(deckHtml);
/* hold GUNS 0.4 s for the WEAPONS page. The hold sends nothing, the click after it is eaten */
K2.dkAt=0;K2.dk=false;
document.addEventListener('pointerdown',e=>{const t=e.target.closest?e.target:null,g=t&&t.closest('[data-op="GUNS"]');K2.gx=0;K2.dk=!!(t&&t.closest('#deck'));if(K2.dk)K2.dkAt=Date.now();
 if(!g||seat!=='pilot')return;g.classList.add('hold');K2.gh=setTimeout(()=>{K2.gh=0;K2.gx=1;g.classList.remove('hold');pgOpen('w')},400)},true);
const pgUp=()=>{if(K2.gh){clearTimeout(K2.gh);K2.gh=0}document.querySelectorAll('#deck .seg.hold').forEach(e=>e.classList.remove('hold'));if(K2.dk)K2.dkAt=Date.now();K2.dk=false};
document.addEventListener('pointerup',pgUp,true);document.addEventListener('pointercancel',pgUp,true);
document.addEventListener('click',e=>{const t=e.target.closest&&e.target;if(K2.gx&&t&&t.closest('[data-op="GUNS"]')){K2.gx=0;e.stopPropagation();e.preventDefault()}
 if(t&&t.closest('[data-id="wpn"]')){e.stopPropagation();pgOpen('w')}
 if(t&&t.closest('#k2f .k2s.pga,#phmain .phlights.pga'))pgOpen('p')},true);
setInterval(()=>{if(document.hidden)return;
 const was=PGC.s,s=pgHold(PGC,seat==='pilot'&&MODEL.live&&pgColdNow(),Date.now(),K2.dk||Date.now()-K2.dkAt<2000);if(s!==was)deckRedraw();
 pgJump();
 const pr=$('#k2f .k2s[data-f=pwr]');if(pr)pr.classList.toggle('pga',pgOk('p'));
 if(K2.pg&&(!MODEL.live||!pgOk(K2.pg)||!$('#page-ship.on')))pgClose();else if(K2.pg)pgDraw()},250);
/* JUMP button in the middle of the rings once spool and calibration are full. Not while traveling: a stray tap can't drop the jump */
function pgJump(){const a=$('#k2f .k2alt');if(!a)return;let b=a.querySelector('.hzjump');
 const q=MODEL.flight.quantum||{},st=MODEL.live&&seat==='pilot'&&HZ.grp==='space'?qtReady(q,MODEL.flight.master):null,show=!!st&&st.k==='ready'&&q.state!=='traveling';
 if(!b){if(!show)return;b=document.createElement('button');b.type='button';b.innerHTML='<i class="o2"></i><i class="o1"></i><i class="gl"></i><i class="rg"></i><span class="jt"><small>QUANTUM</small>JUMP</span><span class="js"></span>';b.addEventListener('click',e=>{e.stopPropagation();press('jump')});a.appendChild(b)}
 const W=a.clientWidth,H=a.clientHeight,R=Math.min(W*.4,H*.34),d=Math.max(88,Math.round(R*1.2)),s=`display:${show?'flex':'none'};left:${Math.round(W/2-d/2)}px;top:${Math.round(H*.47-d/2)}px;width:${d}px;height:${d}px`;
 if(b.dataset.s!==s){b.dataset.s=s;b.style.cssText=s}if(!show)return;
 const P=PEND.jump,ps=pendSub('jump'),c='hzjump'+(P?' p-'+P.ph:' rdy'),h=ps?ps.toUpperCase():'';if(b.className!==c)b.className=c;if(b.dataset.h!==h){b.dataset.h=h;b.querySelector('.js').textContent=h}}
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
k2NetPop=(o=>()=>{o();const b=$('#k2netpop .sv b');if(b&&b.scrollWidth>b.clientWidth)b.style.fontSize=Math.floor(190*b.clientWidth/b.scrollWidth)/10+'px'})(k2NetPop);
"""
