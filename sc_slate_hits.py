"""Combat view, under COUNTERMEASURES: a bar per shield side and the last hits.

The game sends the shield and hull values, not the hits. A shield hit is a value that fell while the game's own HIT light
was on: in the recordings it is lit for every shot, and dark while shields run down (NAV, generator off)."""

HITS_CSS = r"""
.shsub{margin-top:14px}.shr{display:grid;grid-template-columns:48px minmax(0,1fr) 46px;gap:8px;align-items:center;height:24px}.shr span{font-size:11px;letter-spacing:.12em;color:#9fd2de}.shr b{font-size:18px;text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.shb{display:flex;gap:2px;height:13px}.shb u{flex:1;transform:skewX(-18deg);background:#12303b}.shr.crit b{animation:lblink .8s steps(2) infinite}
.hitr{box-sizing:border-box;display:grid;grid-template-columns:14px 56px minmax(0,1fr) auto;gap:8px;align-items:center;height:27px;padding:0 8px;border:1px solid var(--line);background:rgba(0,0,0,.3);white-space:nowrap}.hitr span{font-size:12px;letter-spacing:.1em;color:var(--hi)}.hitr b{font-size:15px;color:#ffb347;font-variant-numeric:tabular-nums}.hitr em{font-style:normal;font-size:11px;color:var(--dim)}
.hitr.hot{border-color:#ff5468;background:rgba(255,84,104,.16)}.hitr.hot b,.hitr.hot em{color:#ff8a94}.hitr.none{display:block;line-height:25px;font-size:11px;letter-spacing:.12em;color:var(--mute)}
.hita{width:12px;height:13px;background:#ffb347;clip-path:polygon(50% 0,100% 100%,50% 74%,0 100%)}.hita.S{clip-path:circle(42%)}.hita.H{clip-path:polygon(50% 0,100% 50%,50% 100%,0 50%)}
#cDef{display:flex;flex-direction:column;gap:5px;min-width:0}
@media (max-height:890px){.shsub{margin-top:7px}.shr{height:20px}.shr b{font-size:16px}.hitr{height:22px}.hitr.none{line-height:20px}.hitr.h3{display:none}}
/* portrait: the ship keeps its room, decoy and noise side by side, two hits */
#app.cview.portrait:not(.phone) #page-ship .ccm{display:grid;grid-template-columns:1fr 1fr;align-content:start}#app.cview.portrait .ccm>.sub,#app.cview.portrait #cDef{grid-column:1/3}#app.cview.portrait .cmx{padding:3px 7px}#app.cview.portrait .cmx b{font-size:20px}#app.cview.portrait .cmx span{letter-spacing:.06em}
#app.cview.portrait #cDef{gap:3px}#app.cview.portrait .shsub{margin-top:5px}#app.cview.portrait .shr{height:19px}#app.cview.portrait .shr b{font-size:16px}#app.cview.portrait .hitr{height:22px;grid-template-columns:14px 50px minmax(0,1fr) auto;gap:6px}#app.cview.portrait .hitr.none{line-height:20px}#app.cview.portrait .hitr:is(.h2,.h3){display:none}
@media (prefers-reduced-motion:reduce){.shr.crit b{animation:none}}
"""

HITS_MODEL_JS = r"""
const HIT_LIT = 2500, HIT_JOIN = 5000, HIT_KEEP = 120000, HIT_MAX = 4;
/* s: the tracker. i: {key: ship and layout, v: {F,R,L,B} or {S}, hull, drain: NAV or the generator is off, lit: the HIT light, now: ms}
   -> {key, v, hull, drain, litT, list: [{k, d, t}] newest first} */
function hitStep(s, i) {
  const n = {key: i.key, v: i.v || {}, hull: i.hull, drain: !!i.drain, litT: i.lit ? i.now : s && s.key === i.key ? s.litT : null, list: []};
  if (!s || s.key !== i.key) return n;
  let L = s.list.filter(x => i.now - x.t < HIT_KEEP).map(x => Object.assign({}, x));
  const add = (k, d) => {
    const e = L.find(x => x.k === k && i.now - x.t < HIT_JOIN);
    if (e) { e.d += d; e.t = i.now; } else L.push({k, d, t: i.now});
  };
  if (!n.drain && !s.drain && n.litT != null && i.now - n.litT <= HIT_LIT)
    for (const k of Object.keys(n.v)) if (n.v[k] != null && s.v[k] != null && s.v[k] - n.v[k] >= 1) add(k, s.v[k] - n.v[k]);
  if (n.hull != null && s.hull != null && s.hull - n.hull >= 1) add('H', s.hull - n.hull);
  n.list = L.sort((a, b) => b.t - a.t).slice(0, HIT_MAX);
  return n;
}
const hitAgo = ms => { const s = Math.max(0, Math.floor(ms / 1000)); return s < 2 ? 'NOW' : s < 60 ? s + ' s ago' : Math.floor(s / 60) + ' min ago'; };
const shieldCol = v => v == null ? 'var(--mute)' : v < 25 ? '#ff5468' : v < 60 ? '#ffb347' : '#5bd1e6';
if (typeof module !== 'undefined') Object.assign(module.exports, {hitStep, hitAgo, shieldCol});
"""

HITS_JS = r"""
/* ---------- combat view: shield sides and recent hits ---------- */
const HITN={F:'FRONT',R:'RIGHT',L:'LEFT',B:'REAR',S:'SHIELD',H:'HULL'},HITA={F:0,R:90,B:180,L:270};let HITT=null;
function shieldVals(){const S=MODEL.shields||{},bub=S.layout?S.layout==='bubble':((SH().caps||{}).sys||{}).faces!=='Quadrant';
 if(bub)return {S:S.bubble!=null?S.bubble:S.sides?S.sides.F:null};const o={},d=S.sides||{};for(const k of 'FRLB')if(d[k]!=null||!S.sides)o[k]=d[k]??null;return o}
function hitTick(){if(!MODEL.live||!MODEL.ship){HITT=null}else{const v=shieldVals();
  HITT=hitStep(HITT,{key:shipK+'|'+Object.keys(v).join(''),v,hull:MODEL.hull,drain:k2M()==='NAV'||k2GenOff(),lit:!!MODEL.ann&&MODEL.ann.hit==='maj',now:Date.now()})}
 const e=$('#cDef');if(e){const h=defHtml();if(e._h!==h){e._h=h;e.innerHTML=h}}}
function defHtml(){const v=shieldVals(),ks=Object.keys(v),now=Date.now(),L=HITT?HITT.list:[],off=holoNavOff()||k2GenOff(),N=12;
 /* one bubble: the SHIELDS number beside it already says it */
 const sides=NOSH()||'S' in v?'':'<div class="sub shsub">SHIELD SIDES</div>'+ks.map(k=>{const x=v[k],c=off?'var(--mute)':shieldCol(x),on=off||x==null?0:Math.ceil(x/100*N);
  return `<div class="shr${!off&&x!=null&&x<25?' crit':''}"><span>${HITN[k]}</span><i class="shb">${Array.from({length:N},(_,j)=>j<on?`<u style="background:${c}"></u>`:'<u></u>').join('')}</i><b style="color:${c}">${off?'OFF':x==null?'—':Math.round(x)+'%'}</b></div>`}).join('');
 return sides+'<div class="sub shsub">RECENT HITS</div>'+(L.map((x,j)=>{const t=hitAgo(now-x.t);
  return `<div class="hitr h${j}${t==='NOW'?' hot':''}"${j?` style="opacity:${1-j*.15}"`:''}><i class="hita ${x.k}"${x.k in HITA?` style="transform:rotate(${HITA[x.k]}deg)"`:''}></i><span>${HITN[x.k]}</span><b>−${Math.round(x.d)}%</b><em>${t}</em></div>`}).join('')||'<div class="hitr none">NO HITS</div>')}
"""
