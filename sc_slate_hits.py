"""Combat view, under COUNTERMEASURES: a bar per shield side and the last hits.

The game sends the shield and hull values, not the hits. A shield hit is a value that fell while the game's own HIT light
was on: in the recordings it is lit for every shot, and dark while shields run down (NAV, generator off)."""

HITS_CSS = r"""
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
  HITT=hitStep(HITT,{key:shipK+'|'+Object.keys(v).join(''),v,hull:MODEL.hull,drain:k2M()==='NAV'||k2GenOff(),lit:!!MODEL.ann&&MODEL.ann.hit==='maj',now:Date.now()})}}
"""
