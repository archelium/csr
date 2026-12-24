"""Kestrel redesign (K2): low-value alerts, systems knocked out, stat gauges.

K2_MODEL_JS is pure and runs in Node for tests (tests/test_slate_k2.py).
K2_CSS / K2_JS draw it in the page. Fast values update in place from fastTick().
"""

K2_MODEL_JS = r"""
/* ---- low-value alerts ---- */
/* caution / critical per stat. Exit needs 5 over the line. high: alert when above. */
const K2_RULES = {
  hull: {c: 70, r: 35}, shields: {c: 50, r: 15}, hp: {c: 60, r: 30}, o2: {c: 50, r: 25},
  hr: {c: 140, r: 170, high: true, hold: 10}, water: {c: 30, r: 15}, food: {c: 30, r: 15},
  h2: {c: 25, r: 10}, qt: {c: 25, r: 10}
};
const K2_LABEL = {hull: 'HULL', shields: 'SHIELDS', hp: 'HEALTH', o2: 'SUIT O₂', hr: 'HEART', water: 'WATER', food: 'FOOD',
  h2: 'H₂', qt: 'QT FUEL', rad: 'RAD', sys: 'SYSTEMS'};
const K2_PRIO = {
  combat: ['hull', 'sys', 'shields', 'hp', 'o2', 'rad', 'h2', 'hr', 'qt', 'water', 'food'],
  calm: ['hp', 'o2', 'rad', 'hull', 'sys', 'h2', 'qt', 'water', 'food', 'shields'],
  foot: ['hp', 'o2', 'rad', 'hr', 'water', 'food'],
  eva: ['o2', 'rad', 'hp', 'hr', 'water', 'food']
};
const K2_QUIET = {water: 1, food: 1, qt: 1};
/* 0 ok, 1 caution, 2 critical, with 5 points of hysteresis on the way back */
function k2Level(rule, v, prev) {
  if (v == null || isNaN(v) || !rule) return 0;
  const bad = x => rule.high ? v >= x : v <= x, ok = x => rule.high ? v < x - 5 : v > x + 5;
  if (bad(rule.r)) return 2;
  if (prev === 2 && !ok(rule.r)) return 2;
  if (bad(rule.c)) return 1;
  if (prev >= 1 && !ok(rule.c)) return 1;
  return 0;
}
/* in: {seat, combat, hull, shields, shieldsOff, hp, o2, breathable, hr, water, food, h2, qt, radLv, sysDown} */
function k2Context(i) {
  if (i.seat === 'eva') return 'eva';
  if (i.seat === 'foot' || i.seat === 'crew') return i.combat && i.seat === 'foot' ? 'combat' : 'foot';
  return i.combat ? 'combat' : 'calm';
}
function k2Step(S, i, now) {
  S = S || {lv: {}, hist: {}, hold: {}, dis: {}};
  const lv = {}, ctx = k2Context(i), t = now / 1000;
  const val = {hull: i.hull, shields: i.shieldsOff ? null : i.shields, hp: i.hp, o2: i.o2, hr: i.hr, water: i.water,
    food: i.food, h2: i.h2, qt: i.qt};
  if (i.seat === 'foot' || i.seat === 'eva' || i.seat === 'crew') { val.hull = null; val.shields = null; val.h2 = null; val.qt = null }
  if (i.seat === 'gunner') { val.h2 = null; val.qt = null }
  if (i.seat === 'pilot' || i.seat === 'gunner' || i.seat === 'crew') val.o2 = i.breathable === false ? i.o2 : null;
  for (const k in val) {
    const v = val[k];
    if (v == null) continue;
    const h = S.hist[k] = S.hist[k] || [];
    if (!h.length || t - h[h.length - 1][0] >= 1) h.push([t, v]);
    while (h.length > 2 && t - h[0][0] > 60) h.shift();
    let l = k2Level(K2_RULES[k], v, S.lv[k]);
    if (K2_RULES[k].hold) {  // heart rate: only after it is held
      if (l > 0) { S.hold[k] = S.hold[k] == null ? t : S.hold[k]; if (t - S.hold[k] < K2_RULES[k].hold) l = 0 }
      else S.hold[k] = null;
    }
    if (k === 'o2' && i.breathable === false && h.length > 1 && h[0][1] - v >= 2) l = Math.max(l, 1);
    if (l) lv[k] = l;
  }
  if (i.radLv === 'warn') lv.rad = 1; else if (i.radLv === 'bad') lv.rad = 2;
  if (i.sysDown > 0) lv.sys = 2;
  S.lv = lv;
  const order = K2_PRIO[ctx].filter(k => lv[k]);
  const quiet = k => ctx === 'combat' && K2_QUIET[k];
  for (const k in S.dis) {  // a hidden card comes back after 10 more points lost or a higher level
    const d = S.dis[k], v = val[k];
    if (!lv[k] || (v != null && d.v != null && Math.abs(d.v - v) >= 10) || lv[k] > d.lv) delete S.dis[k];
  }
  const cards = order.filter(k => lv[k] === 2 && !quiet(k) && !S.dis[k]).slice(0, 2);
  return {state: S, ctx: ctx, lv: lv, order: order, cards: cards, chips: order.slice(0, 3),
          more: Math.max(0, order.length - 3), quiet: order.filter(quiet), grow: order.filter(k => !quiet(k))};
}
function k2Dismiss(S, k, v) { if (S && S.lv[k]) S.dis[k] = {v: v == null ? null : v, lv: S.lv[k]} }
/* change per second over the kept minute, null without two samples */
function k2Rate(S, k) {
  const h = S && S.hist[k];
  if (!h || h.length < 2) return null;
  const a = h[0], b = h[h.length - 1];
  return b[0] > a[0] ? (b[1] - a[1]) / (b[0] - a[0]) : null;
}
function k2Left(v, rate) {
  if (v == null || rate == null || rate >= -1e-6) return null;
  return v / -rate;
}
function k2Eta(s) {
  if (s == null) return null;
  const m = s / 60;
  return m >= 90 ? 'about ' + Math.round(m / 60) + ' h left' : 'about ' + Math.max(1, Math.round(m)) + ' min left';
}
/* card text: only what the live values back */
function k2CardText(k, v, rate, x) {
  x = x || {};
  if (k === 'qt') return '';
  if (k === 'sys') return (x.sysList || '') + ' · ' + (x.sysSec || 0) + ' s · possible distortion';
  if (k === 'rad') return x.radText || '';
  if (k === 'hr') return x.held != null ? 'held ' + Math.round(x.held) + ' s' : '';
  if (k === 'hull' || k === 'shields' || k === 'hp') {
    if (rate == null || Math.abs(rate) < 0.05) return 'steady';
    return (rate < 0 ? '−' : '+') + Math.abs(rate).toFixed(1) + ' %/s';
  }
  return k2Eta(k2Left(v, rate)) || '';
}

/* ---- systems knocked out ----
   No distortion value is sent. A guess: a power group goes off, or its warning goes OFF, within 3 s of a
   HIT, and no NAV/SCM switch, landing or Kestrel power key explains it. Never while landed: engines
   off on the pad during a HIT is in the recordings. A warning at MAJOR with the power
   still on is damage or empty shields (seen in the recordings during hits), not a system knocked out. */
const K2_GROUPS = {powerplants: ['pwr', 'power plant'], engines: ['thr', 'engines'], shield_generators: ['shld', 'shields'],
  shield_emitters: ['shld', 'shields'], weapons: ['wpn', 'weapons'], coolers: ['cool', 'coolers'], sensors: ['radr', 'sensors'],
  life_support: [null, 'life support']};
const K2_HIT_MS = 3000, K2_EXPLAIN_MS = 3000;
/* f: {power: {group: true|false|undefined}, ann: {pwr, thr, ...: ok|min|maj|off}, hit, master, landed, keyAt}
   A group counts as off when the power block is there and the group is not true. */
function k2Sys(S, f, now) {
  S = S || {hitAt: -1e12, was: null, master: null, landed: null, explainAt: -1e12, down: {}};
  const P = f.power || {}, A = f.ann || {}, block = Object.keys(P).some(g => P[g] === true);
  if (f.hit) S.hitAt = now;
  if (f.master != null && S.master != null && f.master !== S.master) S.explainAt = now;
  if (f.landed != null && S.landed != null && f.landed !== S.landed) S.explainAt = now;
  if (f.keyAt != null && now - f.keyAt < 5000) S.explainAt = Math.max(S.explainAt, now);
  S.master = f.master == null ? S.master : f.master; S.landed = f.landed == null ? S.landed : f.landed;
  const cur = {};
  for (const g in K2_GROUPS) {
    const a = K2_GROUPS[g][0], an = a ? A[a] : null;
    cur[g] = block && P[g] !== true ? 1 : an === 'off' ? 2 : 0;
  }
  if (S.was && block) {
    for (const g in cur) {
      const went = cur[g] && !S.was[g];
      if (went && !S.down[g] && !S.landed && now - S.hitAt <= K2_HIT_MS && now - S.explainAt > K2_EXPLAIN_MS) S.down[g] = now;
      if (!cur[g] && S.down[g]) delete S.down[g];
    }
  } else if (!block) S.down = {};
  S.was = block ? cur : null;
  const names = [];
  let since = null;
  for (const g in S.down) { const n = K2_GROUPS[g][1]; if (names.indexOf(n) < 0) names.push(n); since = since == null ? S.down[g] : Math.min(since, S.down[g]) }
  return {state: S, down: names, groups: Object.keys(S.down), sec: since == null ? 0 : Math.max(1, Math.round((now - since) / 1000))};
}

/* ---- gauges ---- */
/* speed arc: 0-SCM takes 35 %, SCM-BST 25 %, BST-NAV 40 % */
function k2SpeedF(v, scm, bst, nav) {
  if (v == null || !scm) return 0;
  v = Math.max(0, v);
  if (v <= scm) return .35 * v / scm;
  if (v <= bst) return .35 + .25 * (v - scm) / Math.max(1, bst - scm);
  return Math.min(1, .6 + .4 * (v - bst) / Math.max(1, nav - bst));
}
function k2Chevrons(vsi) { if (vsi == null) return 0; const a = Math.abs(vsi); return a < .5 ? 0 : a < 5 ? 1 : a < 20 ? 2 : 3 }
/* climb text: signed, one decimal under 9.5, whole above 10.5, the step in between keeps the last form */
function k2Vsi(v, prevDec) {
  if (v == null || isNaN(v)) return '—';
  const a = Math.abs(v);
  if (a < .5) return '0';
  const dec = a < 9.5 || (a < 10.5 && prevDec);
  return (v > 0 ? '+' : '−') + (dec ? a.toFixed(1) : String(Math.round(a)));
}
/* ground ladder: marker 0..1 of the 0-500 m scale, null over 500 or without radar height */
function k2Ladder(gnd) { return gnd == null || gnd >= 500 ? null : Math.max(0, gnd) / 500 }
/* hull wear tier for the model: 0 none, 1 under 75, 2 under 50, 3 under 25 */
function k2Wear(h) { return h == null ? 0 : h < 25 ? 3 : h < 50 ? 2 : h < 75 ? 1 : 0 }
function k2Gun(w) { return !w ? null : !w[2] ? 'down' : !w[3] ? 'wait' : 'ready' }
if (typeof module !== 'undefined') module.exports = {K2_RULES, K2_PRIO, k2Level, k2Context, k2Step, k2Dismiss, k2Rate, k2Left,
  k2Eta, k2CardText, k2Sys, K2_GROUPS, k2SpeedF, k2Chevrons, k2Vsi, k2Ladder, k2Wear, k2Gun};
"""
