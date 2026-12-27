"""Kestrel's full-screen Master Warning: power plant or thrusters out after a hit, or the hull about to go.

Shows the ship's hull see-through with its stock components at their real mounts (sc_components.json, models from
sc_component_meshes.bin, both built by tools/build_component_meshes.py), the failed ones in red."""

WARN_MODEL_JS = r"""
/* ---- Master Warning ----
   i: {live, seat, ship, groups (failed power groups from k2Sys), power {group: true|other}, landed, hull, rate (%/s), dn (downed or dead),
       lost (time in s one of your ships was destroyed), hit (s since the last hit), key (s since a power key or mode change)}, t in s.
   S.on: power | thrust | hull. The failure stays until its group has power again: with everything out the game sends no power
   block at all. Leaving the seat keeps power and thrust up, the stream has no ship then. */
const WARN_HULL_S = 10, WARN_FOOT_S = 900;
function warnStep(S, i, t) {
  S = S || {on: null, f: {}, min: false, ack: false};
  const P = i.power || {}, any = Object.keys(P).some(g => P[g] === true), seated = i.seat === 'pilot' || i.seat === 'gunner' || i.seat === 'crew';
  const off = () => { S.on = null; S.f = {}; S.min = S.ack = false; S.hullAt = S.goneAt = S.okAt = S.leftAt = null; };
  if (!i.live) { if (S.liveAt != null && t - S.liveAt > 5) off(); return S; }
  S.liveAt = t;
  if (i.dn || (S.on && i.lost != null && i.lost >= S.at - 1) || (S.on && seated && i.ship && S.ship && i.ship !== S.ship)) { off(); S.any = false; return S; }
  if (!seated) {
    S.any = false;
    if (S.on === 'hull') off();
    if (S.on) { if (S.leftAt == null) S.leftAt = t; else if (t - S.leftAt > WARN_FOOT_S) off(); }
    return S;
  }
  S.leftAt = null;
  const start = k => { if (S.on !== k) { if (!S.on) S.at = t; S.on = k; S.min = S.ack = false; S.ship = i.ship || S.ship; } };
  /* every group off at once after a hit */
  if (S.any && !any && i.hull != null && i.hit <= 3 && i.key > 3 && !i.landed) S.goneAt = S.goneAt == null ? t : S.goneAt;
  if (any) { S.any = true; S.goneAt = null; }
  const all = S.goneAt != null && t - S.goneAt >= .6;
  for (const g of i.groups || []) S.f[g] = 1;
  if (all) { S.any = false; S.f.powerplants = S.f.engines = 1; }
  for (const g in S.f) if (P[g] === true) delete S.f[g];
  const left = i.hull != null && i.rate != null && i.rate <= -1.5 ? i.hull / -i.rate : null;
  if (left != null && left < WARN_HULL_S && i.hull < 90) S.hullAt = t;
  S.left = left;
  const want = S.f.powerplants ? 'power' : S.f.engines && !i.landed ? 'thrust' : S.hullAt != null && t - S.hullAt < 3 ? 'hull' : null;
  if (want) { S.okAt = null; start(want); }
  else if (S.on) { if (S.okAt == null) S.okAt = t; if (S.on === 'hull' || t - S.okAt >= 1) off(); }
  if (S.on && S.on !== 'hull' && i.landed && !S.was) { S.min = true; S.ack = true; }
  S.was = !!i.landed;
  return S;
}
/* where a component is from the pilot seat: up to two words, the longest way first, and the straight distance */
function warnDir(seat, at) {
  if (!seat || !at) return null;
  const d = [at[0] - seat[0], at[1] - seat[1], at[2] - seat[2]], w = [d[0] < 0 ? 'LEFT' : 'RIGHT', d[1] < 0 ? 'BELOW' : 'ABOVE', d[2] < 0 ? 'AFT' : 'FWD'];
  const far = Math.hypot(d[0], d[1], d[2]), n = [2, 0, 1].filter(k => Math.abs(d[k]) >= Math.max(1.5, far * .15)).sort((a, b) => Math.abs(d[b]) - Math.abs(d[a])).slice(0, 2);
  return (n.length ? n.map(k => w[k]).join(' · ') + ' · ' : '') + Math.max(1, Math.round(far)) + ' m';
}
/* the three numbers. x: {spd, vsi, agl, alt, hull, left, press, air, foot} */
function warnFacts(x) {
  const n = (v, d) => v == null ? '—' : v.toLocaleString('en-US', {maximumFractionDigits: d || 0}), out = [], dn = x.vsi != null && x.vsi < -3 && x.alt != null;
  const air = ['CABIN AIR', x.air === false && !(x.press > .05) ? 'NONE' : x.press == null ? '—' : x.press.toFixed(2), x.air === false && !(x.press > .05) || x.press == null ? '' : 'atm'];
  if (x.foot) return [air, ['HULL AT EXIT', n(x.hull), x.hull == null ? '' : '%']];
  if (x.on === 'hull') return [['TIME TO FAILURE', x.left == null ? '—' : n(Math.max(1, x.left)), x.left == null ? '' : 's'], ['HULL', n(x.hull), '%'], dn ? ['DESCENT RATE', n(-x.vsi), 'm/s'] : ['VELOCITY', n(x.spd), 'm/s']];
  if (dn && x.agl != null) out.push(['TIME TO IMPACT', n(Math.max(0, x.agl / -x.vsi)), 's'], ['ALTITUDE AGL', n(x.agl), 'm']);
  else if (dn) out.push(['DESCENT RATE', n(-x.vsi), 'm/s'], ['ALTITUDE MSL', n(x.alt), 'm']);
  else out.push(['VELOCITY', n(x.spd), 'm/s'], air);
  out.push(x.left != null && x.left < 60 ? ['TIME TO FAILURE', n(Math.max(1, x.left)), 's'] : ['HULL', n(x.hull), '%']);
  return out;
}
if (typeof module !== 'undefined') Object.assign(module.exports, {warnStep, warnDir, warnFacts});
"""

WARN_CSS = r"""
#k2ma{--u:1;position:fixed;inset:0;z-index:59;box-sizing:border-box;padding:calc(24px*var(--u)) calc(34px*var(--u)) calc(28px*var(--u));background:radial-gradient(ellipse at 50% 44%,rgb(46,4,10),rgb(11,2,5));color:#ffdfe2;font-variant-numeric:tabular-nums;overflow:hidden;display:grid;gap:calc(16px*var(--u));grid-template:"t t t" auto "l s r" minmax(0,1fr) "y y y" auto "k k k" auto/minmax(0,.92fr) minmax(0,1.3fr) minmax(0,.82fr);user-select:none;-webkit-user-select:none}
#k2ma[hidden]{display:none}
#k2ma::before{content:'';position:absolute;inset:0;pointer-events:none;border:calc(10px*var(--u)) solid #ff2d43;box-shadow:inset 0 0 80px 8px rgba(255,30,50,.55);animation:maf .8s steps(2,jump-none) infinite}@keyframes maf{from{opacity:1}to{opacity:.25}}
#k2ma.wack::before{animation:none}
#k2ma canvas{position:absolute;left:0;top:0;width:100%;height:100%;pointer-events:none}
#k2ma>div{position:relative;z-index:1;min-width:0;min-height:0}
#k2ma .wt{grid-area:t;display:flex;align-items:center;gap:calc(18px*var(--u))}#k2ma .wt s{flex:1;height:calc(20px*var(--u));background:repeating-linear-gradient(-55deg,#ff2d43 0 16px,transparent 16px 32px);opacity:.85}
#k2ma .wt b{font-size:calc(24px*var(--u));letter-spacing:.3em;color:#fff;white-space:nowrap}#k2ma .wt i{font-style:normal;font-size:calc(28px*var(--u));font-weight:700;color:#fff;min-width:4ch;text-align:right}
#k2ma .wl{grid-area:l}#k2ma .ws{grid-area:s}#k2ma .wr{grid-area:r;display:flex;flex-direction:column;gap:calc(14px*var(--u))}
#k2ma h1{margin:0;font-size:calc(84px*var(--u));line-height:.94;color:#fff;text-shadow:0 0 30px rgba(255,45,67,.9);white-space:nowrap}#k2ma h1 em{font-style:normal;color:#ff5468;display:block}
#k2ma .fx{display:grid;gap:calc(9px*var(--u));margin-top:calc(20px*var(--u));width:calc(250px*var(--u))}#k2ma .fx div{padding:calc(7px*var(--u)) calc(14px*var(--u));border-left:4px solid #ff5468;background:rgba(0,0,0,.42)}#k2ma .fx span{display:block;font-size:calc(13px*var(--u));letter-spacing:.14em;color:#ff9aa5;white-space:nowrap}#k2ma .fx b{font-size:calc(34px*var(--u));line-height:1.12;color:#fff;white-space:nowrap}#k2ma .fx small{font-size:calc(16px*var(--u));color:#ffb3bb;margin-left:5px}
#k2ma .cu{flex:0 1 calc(320px*var(--u));min-height:calc(120px*var(--u));position:relative;border:1px solid rgba(255,84,104,.6);background:rgba(0,0,0,.34)}#k2ma .cu .cap,#k2ma .cu .ft{position:absolute;left:0;right:0;display:flex;justify-content:space-between;gap:8px;white-space:nowrap}
#k2ma .cu .cap{top:0;padding:calc(9px*var(--u)) calc(13px*var(--u));font-size:calc(15px*var(--u));letter-spacing:.06em;color:#fff;background:#ff2d43;font-weight:700}#k2ma .cu .ft{bottom:calc(8px*var(--u));padding:0 calc(13px*var(--u));font-size:calc(13px*var(--u));letter-spacing:.1em;color:#ff9aa5}
#k2ma .wd{display:grid;gap:4px;font-size:calc(17px*var(--u));letter-spacing:.05em;color:#fff}#k2ma .wd span{font-size:calc(13px*var(--u));letter-spacing:.12em;color:#ff9aa5}#k2ma .wd b{white-space:nowrap}
#k2ma ol{margin:0;padding:0;list-style:none;display:grid;gap:calc(7px*var(--u));counter-reset:n}#k2ma li{counter-increment:n;font-size:calc(17px*var(--u));letter-spacing:.04em;color:#fff;display:flex;gap:calc(11px*var(--u));align-items:center;white-space:nowrap}#k2ma li::before{content:counter(n);width:calc(26px*var(--u));height:calc(26px*var(--u));display:grid;place-items:center;border:1.5px solid #ffb347;color:#ffb347;font-size:calc(15px*var(--u));font-weight:700;flex:none}#k2ma li b{color:#ffb347;margin-left:auto;font-size:calc(14px*var(--u))}
#k2ma .wy{grid-area:y;display:grid;grid-template-columns:repeat(7,minmax(0,1fr));gap:calc(9px*var(--u))}#k2ma .wy div{height:calc(60px*var(--u));border:1px solid;display:grid;grid-template-columns:auto minmax(0,1fr);column-gap:calc(9px*var(--u));align-content:center;align-items:center;padding:0 calc(11px*var(--u));font-size:calc(12px*var(--u));letter-spacing:.03em;white-space:nowrap}#k2ma .wy svg{width:calc(24px*var(--u))!important;height:calc(24px*var(--u))!important;grid-row:1/3}#k2ma .wy b{font-size:calc(17px*var(--u));letter-spacing:.06em}
#k2ma .wy .x{border-color:#ff2d43;background:rgba(80,8,18,.85);color:#fff}#k2ma .wy .x.first{background:#ff2d43}#k2ma .wy .o{border-color:#1d5a3b;background:rgba(10,40,26,.7);color:#5be69a}#k2ma .wy .z{border-color:#4a3238;background:rgba(20,8,12,.7);color:#a88}
#k2ma .wk{grid-area:k;display:grid;grid-auto-flow:column;grid-auto-columns:minmax(0,1fr);gap:calc(14px*var(--u))}#k2ma .wk button{font:inherit;height:calc(88px*var(--u));min-height:52px;border:2px solid #ff8a94;background:linear-gradient(#3a0d14,#1c0609);color:#fff;font-size:calc(21px*var(--u));font-weight:700;letter-spacing:.07em;display:grid;place-content:center;gap:4px;padding:0 6px;cursor:pointer;-webkit-tap-highlight-color:transparent}#k2ma .wk small{font-size:calc(12px*var(--u));font-weight:400;letter-spacing:.12em;color:#ffb3bb}
#k2ma .wk .g{border-color:#5be69a;background:linear-gradient(#0f4a30,#082418);color:#eafff3}#k2ma .wk .g small{color:#8fe8b8}#k2ma .wk .cv{border-color:#ffb347;background:repeating-linear-gradient(-45deg,#4a3a0c 0 14px,#1c1606 14px 28px);color:#ffe3a8}#k2ma .wk .cv.open{background:linear-gradient(#b3122d,#5a0812);border-color:#fff;color:#fff}#k2ma .wk .cv.open small{color:#fff}#k2ma .wk .q{border-color:#5a3238;background:#14060a;color:#ffb3bb;font-size:calc(16px*var(--u))}#k2ma .wk .bad small{color:#ffb347}
#k2ma.wp{grid-template:"t" auto "l" auto "s" minmax(0,1fr) "r" auto "y" auto "k" auto/minmax(0,1fr)}#k2ma.wp .fx{grid-auto-flow:column;grid-auto-columns:minmax(0,1fr);width:auto}#k2ma.wp .wr{flex-direction:row;align-items:flex-end}#k2ma.wp .wr>*{flex:1;min-width:0}#k2ma.wp .cu{flex:0 0 38%;height:calc(230px*var(--u))}#k2ma.wp .wy{grid-template-columns:repeat(4,minmax(0,1fr))}#k2ma.wp .wk{grid-auto-flow:row;grid-template-columns:repeat(2,minmax(0,1fr))}
#k2ma.wph .cu{display:none}#k2ma.wph h1{font-size:calc(66px*var(--u))}#k2ma.wph .wt s{display:none}#k2ma.wph .wt{justify-content:space-between}#k2ma.wph.wp .wr{flex-direction:column;align-items:stretch}#k2ma.wph .wy svg{display:none}#k2ma.wph .wy div{grid-template-columns:minmax(0,1fr)}#k2ma.wph .fx b{font-size:calc(26px*var(--u))}#k2ma.wph .fx span{letter-spacing:.04em}
#k2ma.wsh .wr ol,#k2ma.wsh .cu .ft{display:none}
#k2mb{position:fixed;z-index:58;top:calc(6px + env(safe-area-inset-top));left:50%;transform:translateX(-50%);display:flex;gap:14px;align-items:center;height:44px;padding:0 18px;border:2px solid #ff2d43;background:#5a0812;color:#fff;font:inherit;font-size:16px;font-weight:700;letter-spacing:.08em;white-space:nowrap;font-variant-numeric:tabular-nums;cursor:pointer}#k2mb span{font-weight:400;font-size:12px;letter-spacing:.14em;color:#ffb3bb}
@media (prefers-reduced-motion:reduce){#k2ma::before{animation:none}}
"""

WARN_JS = r"""
/* ---------- Master Warning: see-through ship, failed components at their mounts ---------- */
const WA={S:null,comp:{},mesh:{},req:{},k:'',gl:null,t0:0,snap:{}};
const WG=[['powerplants','i-power','POWER PLANT'],['engines','i-thr','THRUSTERS'],['shield_generators','i-shield','SHIELDS'],['life_support','v-air','LIFE SUPPORT'],['sensors','i-scan','SENSORS'],['coolers','v-temp','COOLERS'],['weapons','i-cross','WEAPONS']];
const WHEAD={power:['POWER PLANT','FAILURE','powerplants'],thrust:['THRUSTER','FAILURE','engines'],hull:['HULL','CRITICAL','shield_generators']};
const WCAP={powerplants:'POWER PLANT',shield_generators:'SHIELD GENERATOR'};
Object.assign(BTN,{wpow:{l:'RESTART POWER',act:'v_flightready'},wthr:{l:'RESTART THRUSTERS',act:'v_power_set_thrusters_on'},wdoor:{l:'OPEN DOORS',act:'v_open_all_doors'}});
function waMesh(k){if(!k||WA.mesh[k]||WA.req[k])return WA.mesh[k];WA.req[k]=1;
 fetch(api('/api/telemetry/mesh?c='+encodeURIComponent(k)),{credentials:'same-origin'}).then(r=>r.ok?r.arrayBuffer():null).then(b=>{const m=b&&holoMeshParse(b);if(!m)throw 0;WA.mesh[k]=m}).catch(()=>{setTimeout(()=>{delete WA.req[k]},5000)});return null}
const waOn=()=>!!(WA.S&&WA.S.on),waLoud=()=>waOn()&&!WA.S.ack&&!WA.S.min;
function waTick(){const f=MODEL.flight||{},now=Date.now(),t=now/1000,q=K2.sys||{},lost=((MODEL.log||{}).kills||[]).filter(k=>k.mine&&(!WA.S||!WA.S.ship||baseCls(k.cls).toLowerCase()===WA.S.ship.toLowerCase())).reduce((a,k)=>Math.max(a,k.t||0),0)||null,seated=seat==='pilot'||seat==='gunner'||seat==='crew';
 WA.S=warnStep(WA.S,{live:MODEL.live,seat,ship:MODEL.ship?shipK:null,groups:(K2.sysRes||{}).groups||[],power:MODEL.power,landed:f.landed,hull:MODEL.hull,rate:k2Rate(K2.S,'hull',1,5),dn:typeof k2Down==='function'&&k2Down(),lost,hit:(now-(q.hitAt||0))/1000,key:(now-(q.explainAt||0))/1000},t);
 if(MODEL.live&&seated&&MODEL.hull!=null&&MODEL.hull<95)waMesh(shipK);
 if(waOn()&&seated&&MODEL.ship)WA.snap={spd:f.speed,vsi:f.vsi,agl:groundH(f.radarAlt),alt:f.alt,hull:MODEL.hull,left:WA.S.left,power:Object.assign({},MODEL.power),fail:Object.assign({},WA.S.f)};
 waDraw()}
function waState(g){const S=WA.S,P=WA.snap.power||{};const F=WA.snap.fail||{};return P[g]===true&&!F[g]?'NORM':F[g]||g==='shield_generators'&&F.shield_emitters||S.on==='power'?'FAIL':'OFF'}
function waKeys(){if(foot)return[['helm','','HELMET',helmState()===true?'ON':helmState()===false?'OFF':''],['min','q','MINIMIZE','']];const S=WA.S,K=[];
 if(S.on==='power')K.push(['wpow','g','RESTART POWER','FLIGHT READY']);if(S.on==='thrust')K.push(['wthr','g','RESTART THRUSTERS','THRUSTER POWER']);
 if((seat==='pilot'||seat==='gunner')&&seatEject(seat))K.push(['eject','cv','EJECT','GUARDED']);K.push(['emexit','cv','EMERGENCY EXIT','GUARDED'],['wdoor','','OPEN DOORS','ALL'],['min','q','MINIMIZE','']);return K}
/* the deck's icons */
const WI={wpow:'pow',wthr:'i-thr',eject:'i-eject',emexit:'i-exit',wdoor:'doors',helm:'helm',min:'x-min'};
function waIcon(id){return id==='min'?'<svg viewBox="0 0 24 24"><path d="M5 14l7 6 7-6M5 5l7 6 7-6"/></svg>':window.KMAIN?KMAIN.icon(WI[id]):ic(BTN[id]&&BTN[id].icon||'i-power')}
function waSub(id,sub){const P=PEND[id];if(COVER.id===id&&Date.now()<COVER.until)return 'CONFIRM';return P?(P.ph==='sent'||P.ph==='ok'?'SENT':String(P.msg||'NO EFFECT').toUpperCase()):sub}
function waSteps(){const S=WA.S,x=WA.snap,h=helmState(),he=['HELMET',h===true?'ON':h===false?'OFF':'CHECK'];if(S.on==='hull')return[['ABANDON SHIP']];const r=S.on==='power'?['POWER PLANT']:['THRUSTERS'];
 if(foot)return[['REPAIR '+r[0],'MANUAL'],he,['ABANDON SHIP']];if(x.vsi!=null&&x.vsi<-3&&x.alt!=null)return[['RESTART '+(S.on==='power'?'POWER':'THRUSTERS')],['EMERGENCY EXIT']];return[['RESTART '+(S.on==='power'?'POWER':'THRUSTERS')],['REPAIR '+r[0],'MANUAL'],he,['ABANDON SHIP']]}
function waDraw(){const S=WA.S;let e=$('#k2ma'),b=$('#k2mb');const on=waOn(),show=on&&!S.min,bar=on&&S.min&&!(typeof SD!=='undefined'&&SD);
 const T=on?Math.max(0,Date.now()/1000-S.at):0,tm=Math.floor(T/60)+':'+String(Math.floor(T%60)).padStart(2,'0');
 if(!bar){if(b)b.remove()}else{const H=WHEAD[S.on];if(!b){b=document.createElement('button');b.type='button';b.id='k2mb';b.onclick=ev=>{ev.stopPropagation();WA.S.min=false;WA.S.ack=true;waDraw()};document.body.appendChild(b)}const h=`${H[0]} ${H[1]} <b>${tm}</b><span>VIEW</span>`;if(b.dataset.h!==h){b.dataset.h=h;b.innerHTML=h}}
 if(!show){if(e&&!e.hidden)e.hidden=true;return}
 if(!e){e=document.createElement('div');e.id='k2ma';e.setAttribute('role','alert');e.innerHTML='<canvas class="gl"></canvas><canvas class="ov"></canvas><div class="wt"></div><div class="wl"></div><div class="ws"></div><div class="wr"></div><div class="wy"></div><div class="wk"></div>';document.body.appendChild(e);
  e.addEventListener('click',ev=>{ev.stopPropagation();const s=WA.S;if(!s)return;s.ack=true;const k=ev.target.closest('[data-w]');if(k){const id=k.dataset.w;if(id==='min')s.min=true;else if((BTN[id]||{}).kind==='guard')guardTap(id);else press(id)}waDraw()})}
 if(e.hidden){e.hidden=false}if(!WA.raf)waLoop();
 const W=innerWidth,Hh=innerHeight,p=W/Hh<1.1,ph=Math.min(W,Hh)<500;e.style.setProperty('--u',(p?Math.min(1.1,Math.max(ph?.62:.8,Math.min(W/838,Hh/1210))):Math.min(1.35,Math.max(.5,Math.min(W/1408,Hh/838)))).toFixed(3));
 e.className=[p?'wp':'',ph?'wph':'',Hh<500?'wsh':'',S.ack?'wack':''].filter(Boolean).join(' ');
 const H=WHEAD[S.on],x=WA.snap,C=waComp(),g=H[2],u=C&&C[g],E=MODEL.env||{},pull=K2.lw==='pull'&&!foot,set=(q,h)=>{const n=e.querySelector(q);if(n.dataset.h!==h){n.dataset.h=h;n.innerHTML=h}};
 set('.wt',`<s></s><b>${pull?'PULL UP':'MASTER WARNING'}</b><s></s><i>${tm}</i>`);
 set('.wl',`<h1>${S.on==='power'?(ph?'POWER PLANT':'POWER<br>PLANT'):H[0]}<em>${H[1]}</em></h1><div class="fx">${warnFacts(Object.assign({},x,{press:(MODEL.vitals||{}).pressure,air:E.breathable,foot,on:S.on})).map(([l,v,n])=>`<div><span>${l}</span><b>${v}${n?`<small>${n}</small>`:''}</b></div>`).join('')}</div>`);
 const cu=u&&u.m&&waState(g)==='FAIL',D=C&&C.s&&S.on==='power'&&u?u.at.map(a=>warnDir(C.s,a)):[],dd=[...new Set(D)].slice(0,3);
 set('.wr',(cu?`<div class="cu"><div class="cap"><span>${WCAP[g]}</span><span>FAILURE</span></div><div class="ft"><span>UNITS ${u.at.length}</span><span>${g==='powerplants'?'NO OUTPUT':'NO POWER'}</span></div></div>`:'')+`<div>${dd.length?`<div class="wd"><span>FROM PILOT SEAT</span>${dd.map(d=>`<b>${d}</b>`).join('')}</div>`:''}<ol style="margin-top:${dd.length?12:0}px">${waSteps().map(([a,c])=>`<li>${a}${c?`<b>${c}</b>`:''}</li>`).join('')}</ol></div>`);
 set('.wy',WG.map(([k,i,l])=>{const s=waState(k);return `<div class="${s==='FAIL'?'x':s==='NORM'?'o':'z'}${s==='FAIL'&&k===g?' first':''}">${ic(i,'ic')}<span>${l}</span><b>${s}</b></div>`}).join(''));
 set('.wk',waKeys().map(([id,c,a,s])=>{const o=COVER.id===id&&Date.now()<COVER.until,P=PEND[id];return `<button type="button" data-w="${id}" class="${c}${o?' open':''}${P&&(P.ph==='err'||P.ph==='none')?' bad':''}"><i class="wi">${waIcon(id)}</i><span>${o?'CONFIRM':a}</span><small>${o?'TAP TO CONFIRM':waSub(id,s)}</small></button>`}).join(''))}
const waComp=()=>WA.comp[String((WA.S&&WA.S.ship)||shipK||'').toLowerCase()]||null;
const WVS=`attribute vec3 aP;uniform vec3 uS,uO,uAt,uT;uniform mat3 uRt;uniform float uSc,uDist,uK;uniform vec4 uCS;uniform vec2 uSz;varying vec3 vV,vO;void main(){vec3 l=aP*uS+uO;vO=l;vec3 p=uRt*l*uSc+uAt;
float x=p.x*uCS.x+p.z*uCS.y,z=-p.x*uCS.y+p.z*uCS.x,y2=p.y*uCS.z+z*uCS.w,zz=-p.y*uCS.w+z*uCS.z+uDist;vV=vec3(x,y2,zz);gl_Position=vec4((uT.x+x*uK/zz)/uSz.x*2.-1.,1.-(uT.y-y2*uK/zz)/uSz.y*2.,(zz/uDist-1.)*.8,1.);}`;
const WFS=`#extension GL_OES_standard_derivatives : enable
precision highp float;varying vec3 vV,vO;uniform vec3 uC;uniform float uM,uTm,uR;float ln(vec3 q,vec3 d,vec3 e,float f){return abs(fract(dot(q,d)*f+.18*sin(dot(q,e)*6.))-.5);}
void main(){vec3 n=normalize(cross(dFdx(vV),dFdy(vV)));float f=1.-abs(n.z);if(uM<.5){float s=exp(-abs(vO.z-uTm)*22./uR);gl_FragColor=vec4(uC*(.03+.42*f*f*f+s*.45),0.);}
else{float l=min(1.,abs(n.x*.45+n.y*.8+n.z*.4));vec3 c=uC*(.3+.8*l+.35*f*f);if(uM>1.5){if(mod(floor(gl_FragCoord.y/2.),4.)<.5)c*=.72;vec3 q=vO/uR;float w=.008;if(ln(q,vec3(.8,.3,.5),vec3(.2,1.1,.7),1.1)<w||ln(q,vec3(-.4,.6,.9),vec3(.9,.2,.3),1.3)<w)c=vec3(1.,.93,.75);}gl_FragColor=vec4(c,1.);}}`;
function waGl(cv){if(WA.gl!==null)return WA.gl||null;WA.gl=false;try{const gl=cv.getContext('webgl',{alpha:true,antialias:true,premultipliedAlpha:true});if(!gl||!gl.getExtension('OES_standard_derivatives'))return null;gl.getExtension('OES_element_index_uint');
 const sh=(t,s)=>{const o=gl.createShader(t);gl.shaderSource(o,s);gl.compileShader(o);return o},p=gl.createProgram();gl.attachShader(p,sh(gl.VERTEX_SHADER,WVS));gl.attachShader(p,sh(gl.FRAGMENT_SHADER,WFS));gl.linkProgram(p);if(!gl.getProgramParameter(p,gl.LINK_STATUS))return null;
 const U={};['uS','uO','uAt','uT','uRt','uSc','uDist','uK','uCS','uSz','uC','uM','uTm','uR'].forEach(n=>U[n]=gl.getUniformLocation(p,n));
 cv.addEventListener('webglcontextlost',e=>{e.preventDefault();WA.gl=false;for(const k in WA.mesh)delete WA.mesh[k].wb});cv.addEventListener('webglcontextrestored',()=>{WA.gl=null});
 return WA.gl={gl,p,U,a:gl.getAttribLocation(p,'aP')}}catch(x){return null}}
const WID=[1,0,0,0,1,0,0,0,1],WRM=matchMedia('(prefers-reduced-motion: reduce)');
function waLoop(ts){const e=$('#k2ma');if(!e||e.hidden){WA.raf=0;return}WA.raf=requestAnimationFrame(waLoop);if(ts&&WA.last&&ts-WA.last<30)return;WA.last=ts||0;try{waFrame(e)}catch(x){(window.SLATE_ERRORS=window.SLATE_ERRORS||[]).push('warn '+x)}}
function waFrame(e){const cv=e.querySelector('.gl'),ov=e.querySelector('.ov'),W=innerWidth,H=innerHeight,d=Math.min(2,devicePixelRatio||1),S=WA.S;for(const c of [cv,ov])if(c.width!==Math.round(W*d)||c.height!==Math.round(H*d)){c.width=Math.round(W*d);c.height=Math.round(H*d)}
 if(!WA.t0)WA.t0=performance.now();const g=ov.getContext('2d');g.setTransform(d,0,0,d,0,0);g.clearRect(0,0,W,H);const G=waGl(cv);if(!G)return;const gl=G.gl,U=G.U,ship=waMesh(S.ship||shipK),C=waComp()||{},head=WHEAD[S.on][2],rm=WRM.matches,t=rm?1.6:(performance.now()-WA.t0)/1000,bl=rm?.8:.55+.45*Math.sin(t*7),st=e.querySelector('.ws').getBoundingClientRect();
 gl.useProgram(G.p);gl.enableVertexAttribArray(G.a);gl.viewport(0,0,cv.width,cv.height);gl.clearColor(0,0,0,0);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);if(!ship)return;gl.enable(gl.BLEND);gl.uniform2f(U.uSz,W,H);
 const draw=(m,o)=>{if(!m.wb){m.wb=[gl.createBuffer(),gl.createBuffer()];gl.bindBuffer(gl.ARRAY_BUFFER,m.wb[0]);gl.bufferData(gl.ARRAY_BUFFER,m.pos,gl.STATIC_DRAW);gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,m.wb[1]);gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,m.idx,gl.STATIC_DRAW)}
  gl.bindBuffer(gl.ARRAY_BUFFER,m.wb[0]);gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,m.wb[1]);gl.vertexAttribPointer(G.a,3,gl.UNSIGNED_SHORT,false,0,0);const q=m.q,r=o.rot||WID;gl.uniform3f(U.uS,q[0],q[1],q[2]);gl.uniform3f(U.uO,-q[0]*2047.5,-q[1]*2047.5,-q[2]*2047.5);
  gl.uniformMatrix3fv(U.uRt,false,[r[0],r[3],r[6],r[1],r[4],r[7],r[2],r[5],r[8]]);gl.uniform3f(U.uAt,o.at[0],o.at[1],o.at[2]);gl.uniform1f(U.uSc,o.sc);gl.uniform1f(U.uDist,o.v.dist);gl.uniform1f(U.uK,o.v.k);gl.uniform4f(U.uCS,...o.v.cs);gl.uniform3f(U.uT,o.v.x,o.v.y,0);gl.uniform3f(U.uC,...o.c);gl.uniform1f(U.uM,o.m);gl.uniform1f(U.uTm,o.tm||0);gl.uniform1f(U.uR,Math.max(m.L,m.W,m.H)/2);gl.drawElements(gl.TRIANGLES,m.idx.length,m.idx instanceof Uint32Array?gl.UNSIGNED_INT:gl.UNSIGNED_SHORT,0)};
 const view=(yaw,pit,x,y,dist,k)=>({x,y,dist,k,cs:[Math.cos(yaw),Math.sin(yaw),Math.cos(pit),Math.sin(pit)]}),L=Math.max(ship.L,ship.W),R2=Math.hypot(ship.L,ship.W,ship.H),V=view(-.72+(rm?0:.22*Math.sin(t*.35)),-.62,st.left+st.width*.47,st.top+st.height*.52,R2*2.1,Math.min(st.width*1.38,st.height*1.52)*2.1),pr=p=>{const c=V.cs,x=p[0]*c[0]+p[2]*c[1],z=-p[0]*c[1]+p[2]*c[0],y=p[1]*c[2]+z*c[3],zz=-p[1]*c[3]+z*c[2]+V.dist;return[V.x+x*V.k/zz,V.y-y*V.k/zz]};
 gl.disable(gl.DEPTH_TEST);gl.blendFunc(gl.ONE,gl.ONE);draw(ship,{at:[0,0,0],sc:1,v:V,c:S.on==='hull'?[1,.2+.1*bl,.25]:[.2,.55,.68],m:0,tm:rm?1e6:((t*.28)%1.3-.65)*L});
 gl.enable(gl.DEPTH_TEST);gl.blendFunc(gl.ONE,gl.ONE_MINUS_SRC_ALPHA);const mk=(q,r,c)=>{const n=r*.3;g.strokeStyle=c;g.beginPath();for(const[sx,sy]of[[-1,-1],[1,-1],[1,1],[-1,1]]){g.moveTo(q[0]+sx*r,q[1]+sy*(r-n));g.lineTo(q[0]+sx*r,q[1]+sy*r);g.lineTo(q[0]+sx*(r-n),q[1]+sy*r)}g.stroke()};g.lineWidth=1.5;
 for(const [k] of WG){const u=C[k];if(!u)continue;const s=waState(k),m=u.m&&waMesh(u.m),f=k===head;if(!m){if(s==='FAIL')u.at.forEach(a=>mk(pr(a),f?20:13,f?'#fff':'#ff5468'));continue}
  /* drawn at 4.5 % of the ship at least: a 2 m power plant in a 120 m hull would be a dot */
  const sz=Math.max(m.L,m.W,m.H),sc=Math.min(3.2,Math.max(1,L*(f?.066:.045)/sz));u.at.forEach(a=>draw(m,{at:a,rot:a.length>3?a.slice(3):null,sc,v:V,c:s==='FAIL'?f?[1,.12+.6*bl,.16+.5*bl]:[.95,.2,.26]:s==='NORM'?[.3,.85,.55]:[.45,.4,.42],m:1}))}
 const u=C[head],bx=e.querySelector('.cu'),b=bx&&bx.offsetParent!==null&&bx.getBoundingClientRect(),K=u&&u.m&&waMesh(u.m);
 if(u&&waState(head)==='FAIL'){const Q=u.at.map(pr),r=Math.max(13,Math.min(28,st.width*.045));Q.forEach(q=>{const v=(t*1.1)%1;if(!rm){g.strokeStyle=`rgba(255,90,110,${1-v})`;g.beginPath();g.arc(q[0],q[1],r*.85+v*r*1.7,0,7);g.stroke()}if(K)mk(q,r,'#fff')});
  if(b&&b.width&&K){gl.clear(gl.DEPTH_BUFFER_BIT);const R=Math.hypot(K.L,K.W,K.H)/2,gx=!rm&&Math.floor(t*9)%23===0?5:0;draw(K,{at:[0,0,0],sc:1,v:view(t*.6+.5,-.5,b.left+b.width/2+gx,b.top+b.height/2+4,R*5,Math.min(b.width*2.25,b.height*2.1)),c:[1,.22+.14*bl,.27],m:2});
   const side=b.left>st.left+st.width*.8,q=Q.reduce((a,c)=>c[0]>a[0]?c:a);g.strokeStyle='#ff8a94';g.beginPath();if(side){const ey=b.top+b.height*.62;g.moveTo(q[0]+r,q[1]);g.lineTo(b.left-30,ey);g.lineTo(b.left,ey)}else{const ex=b.left+b.width*.7;g.moveTo(q[0],q[1]+r);g.lineTo(ex,b.top-24);g.lineTo(ex,b.top)}g.stroke()}}}
setInterval(waTick,200);
"""
