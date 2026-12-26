"""Kestrel redesign (K2): low-value alerts, systems knocked out, stat gauges.

K2_MODEL_JS is pure and runs in Node for tests (tests/test_slate_k2.py).
K2_CSS / K2_JS draw it in the page. Fast values update in place from fastTick().
"""
import re


def packed(src):
    """Comments, indentation and blank lines out. Lines stay apart, no reliance on semicolon insertion changes."""
    src = re.sub(r"/\*.*?\*/", "", src, flags=re.S)
    return "\n".join(ln.strip() for ln in src.splitlines() if ln.strip() and not ln.strip().startswith("//"))


K2_MODEL_JS = r"""
/* ---- low-value alerts ---- */
/* caution / critical per stat. Exit needs 5 over the line. high: alert when above. */
const K2_RULES = {
  hull: {c: 70, r: 35}, shields: {c: 50, r: 15}, hp: {c: 60, r: 30}, o2: {c: 50, r: 25},
  hr: {c: 140, r: 170, high: true, hold: 10}, water: {c: 30, r: 15}, food: {c: 30, r: 15},
  h2: {c: 25, r: 10}, qt: {c: 25, r: 10}
};
const K2_LABEL = {hull: 'HULL', shields: 'SHIELDS', hp: 'HEALTH', o2: 'SUIT O₂', hr: 'HEART', water: 'WATER', food: 'FOOD',
  h2: 'H₂', qt: 'QT FUEL', rad: 'RAD', sys: 'SYSTEMS', suit: 'SUIT', helm: 'HELMET', side: 'SHIELD SIDE'};
const K2_PRIO = {
  combat: ['helm', 'sys', 'hull', 'side', 'shields', 'hp', 'o2', 'rad', 'h2', 'suit', 'hr', 'qt', 'water', 'food'],
  calm: ['helm', 'hp', 'o2', 'rad', 'hull', 'sys', 'suit', 'h2', 'qt', 'water', 'food', 'shields'],
  foot: ['hp', 'o2', 'rad', 'suit', 'hr', 'water', 'food'],
  eva: ['o2', 'rad', 'hp', 'suit', 'hr', 'water', 'food']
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
/* in: {seat, combat, hull, shields, shieldsOff, hp, o2, breathable, hr, water, food, h2, qt, radLv, sysDown, suitLv, suitCard}
   suitLv: suit vs temperature, 1 or 2. suitCard: the suit card is due (seated: the first 15 s of an approach). */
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
  /* the hull going fast is critical at any height: a Galaxy under S8 turrets lost its power plant at 41 % (2026-12-25) */
  const F = S.fast = (S.fast || []).filter(p => t - p[0] <= 2);
  if (val.hull != null) {
    if (F.length && Math.max(...F.map(p => p[1])) - val.hull >= 6) S.burst = t;
    F.push([t, val.hull]);
    if (S.burst != null && t - S.burst < 5) lv.hull = 2;
  }
  /* one side of the shield gone while the others hold the total up */
  if (i.side && val.shields != null && i.combat) {
    const v = i.side.v, was = S.side && S.side.k === i.side.k ? S.side.l : 0;
    const l = v <= 20 || was === 2 && v <= 30 ? 2 : v <= 50 || was && v <= 55 ? 1 : 0;
    S.side = {k: i.side.k, l: l};
    if (l && lv.shields !== 2) lv.side = l;
  } else S.side = null;
  if (i.suitLv) lv.suit = i.suitLv;
  if (i.helmNeed) lv.helm = 2;  // an open vehicle in bad air without a helmet
  S.lv = lv;
  const order = K2_PRIO[ctx].filter(k => lv[k]);
  const quiet = k => ctx === 'combat' && K2_QUIET[k];
  for (const k in S.dis) {  // a hidden card comes back after 10 more points lost or a higher level
    const d = S.dis[k], v = val[k];
    if (!lv[k] || (v != null && d.v != null && Math.abs(d.v - v) >= 10) || lv[k] > d.lv) delete S.dis[k];
  }
  const cards = order.filter(k => (k === 'suit' ? i.suitCard : lv[k] === 2) && !quiet(k) && !S.dis[k]).slice(0, 2);
  return {state: S, ctx: ctx, lv: lv, order: order, cards: cards, chips: order.slice().sort((a, b) => lv[b] - lv[a]).slice(0, 3),
          more: Math.max(0, order.length - 3), quiet: order.filter(quiet), grow: order.filter(k => !quiet(k))};
}
function k2Dismiss(S, k, v) { if (S && S.lv[k]) S.dis[k] = {v: v == null ? null : v, lv: S.lv[k]} }
/* change per second over the kept minute, or its last few seconds. null without two samples */
function k2Rate(S, k, minSpan, last) {
  let h = S && S.hist[k];
  if (h && last) h = h.filter(p => h[h.length - 1][0] - p[0] <= last);
  if (!h || h.length < 2) return null;
  const a = h[0], b = h[h.length - 1];
  if (b[0] - a[0] < (minSpan || 0)) return null;
  return b[0] > a[0] ? (b[1] - a[1]) / (b[0] - a[0]) : null;
}
function k2Left(v, rate) {
  if (v == null || rate == null || rate >= -1e-6) return null;
  return v / -rate;
}
function k2Eta(s) {
  if (s == null) return null;
  const m = s / 60;
  return m >= 90 ? Math.round(m / 60) + ' H LEFT' : Math.max(1, Math.round(m)) + ' MIN LEFT';
}
/* card text: only what the live values back */
function k2CardText(k, v, rate, x) {
  x = x || {};
  if (k === 'qt') return '';
  if (k === 'sys') return x.sysText || '';
  if (k === 'side') return 'HULL EXPOSED';
  if (k === 'rad') return x.radText || '';
  if (k === 'suit') return x.suitText || '';
  if (k === 'helm') return x.helmText || 'HELMET REQUIRED';
  if (k === 'hr') return x.held != null ? 'HELD ' + Math.round(x.held) + ' s' : '';
  if (k === 'hull' || k === 'shields' || k === 'hp') {
    if (rate == null || Math.abs(rate) < 0.05) return 'STEADY';
    const left = k === 'hp' || rate > -1.5 ? null : k2Left(v, rate);
    return (rate < 0 ? '−' : '+') + Math.abs(rate).toFixed(1) + ' %/s' + (left != null && left < 60 ? (k === 'hull' ? ' · FAILURE IN ' : ' · DEPLETED IN ') + Math.max(1, Math.round(left)) + ' s' : '');
  }
  return k2Eta(k2Left(v, rate)) || '';
}

/* what the card says about knocked out groups: the cause first. The power plant takes the others with it.
   x: {sec, fall: no engines and going down, hit: the hull lost something just before} */
const K2_FIRST = ['powerplants', 'engines', 'shield_generators', 'weapons', 'coolers', 'sensors', 'shield_emitters', 'life_support'];
function k2Broke(groups, x) {
  const G = K2_FIRST.filter(g => (groups || []).includes(g)), names = [...new Set(G.map(g => K2_GROUPS[g][1]))];
  if (!names.length) return null;
  const rest = names.slice(1, 3).map(n => n.toUpperCase());
  return {head: names[0].toUpperCase(), text: [x.fall ? 'NO THRUST · DESCENDING' : rest.length ? rest.join(', ') + ' FAILURE' : '',
    x.hit ? 'DAMAGED' : 'POSSIBLE DISTORTION', x.fall ? '' : x.sec + ' s'].filter(Boolean).join(' · ')};
}
/* the weakest side of a shield with sides */
function k2Side(sides) {
  const e = Object.entries(sides || {}).filter(p => p[1] != null);
  if (e.length < 2) return null;
  const m = e.reduce((a, b) => b[1] < a[1] ? b : a);
  return {k: m[0], v: m[1]};
}

/* ---- systems knocked out ----
   No distortion value is sent. A guess: a power group goes off, or its warning goes OFF, within 3 s of a
   HIT, and no NAV/SCM switch, landing or Kestrel power key explains it. Never while landed: engines
   off on the pad during a HIT is in the recordings. A warning at MAJOR with the power
   still on is damage or empty shields (seen in the recordings during hits), not a system knocked out. */
const K2_GROUPS = {powerplants: ['pwr', 'power plant'], engines: ['thr', 'thrusters'], shield_generators: ['shld', 'shields'],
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
  if (f.hull != null) { if (S.hull != null && S.hull - f.hull >= 1) S.lostAt = now; if (S.hull == null || f.hull > S.hull || S.hull - f.hull >= 1) S.hull = f.hull; }
  if (since != null && S.dmg == null) S.dmg = S.lostAt != null && since - S.lostAt < 5000; else if (since == null) S.dmg = null;
  return {state: S, down: names, hit: !!S.dmg, groups: Object.keys(S.down), sec: since == null ? 0 : Math.max(1, Math.round((now - since) / 1000))};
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
/* climb text: signed, one decimal under 9.5, whole above 10.5, the step in between keeps the last form */
function k2Vsi(v, prevDec) {
  if (v == null || isNaN(v)) return '—';
  const a = Math.abs(v);
  if (a < .5) return '0';
  const dec = a < 9.5 || (a < 10.5 && prevDec);
  return (v > 0 ? '+' : '−') + (dec ? a.toFixed(1) : String(Math.round(a)));
}
/* ground ladder: marker 0..1 of the 0-500 m scale, null over 500 or without radar height */
/* hull wear tier for the model: 0 none, 1 under 75, 2 under 50, 3 under 25 */
function k2Wear(h) { return h == null ? 0 : h < 25 ? 3 : h < 50 ? 2 : h < 75 ? 1 : 0 }
function k2Gun(w) { return !w ? null : !w[2] ? 'down' : !w[3] ? 'wait' : 'ready' }
/* ---- downed, dead, respawn ----
   in: {now (s), live, vit (actor vitals block sent), hp (null when not sent), down, dead, resp (new events this step)}
   st: ok, down, dead, resp. A dropped stream or missing vitals changes nothing. Health 0 counts only after
   health above 0 was seen alive, so loading in at 0 is no downing. Health back for 2 s while downed is a revive: straight to ok.
   Health back or ACTOR_RESPAWN while dead is a respawn. An actor block gone 5 s while downed is a death. */
const K2_GONE_S = 5;
/* a death of your own making: straight from 90 % or more to 0, out of a fight, and the game's own ACTOR_DEAD never came
   (both recorded backspaces). i adds {ev: ACTOR_DEAD itself, fight}. A guess, S.self says so 2 s after the death. */
function k2Self(S, i, was) {
  /* the fight of the step before: the drop to 0 is damage too */
  if (S.st !== 'dead') { S.own = false; S.fight = !!i.fight; }
  else if (was !== 'dead') S.own = was !== 'down' && S.hp >= 90 && !i.ev && !S.fight && !i.down;
  else if (i.ev || i.down) S.own = false;
  S.self = !!S.own && i.now - S.deadAt >= 2;
  return S;
}
function k2Life(S, i) { const was = S ? S.st : 'ok'; return k2Self(k2LifeOf(S, i), i, was) }
function k2LifeOf(S, i) {
  S = S || {st: 'ok', t0: i.now, alive: false, downAt: null, deadAt: null, goneAt: null};
  const go = (st) => { S.st = st; S.t0 = i.now; if (st === 'down') S.downAt = i.now; if (st === 'dead') S.deadAt = i.now;
    S.guess = false; if (st === 'ok' || st === 'resp') { S.alive = false; S.downAt = st === 'ok' ? null : S.downAt } return S };
  if (!i.live) return S;
  const hp = i.vit ? i.hp : null, up = hp != null && hp > 0;
  S.goneAt = i.vit ? null : S.goneAt == null ? i.now : S.goneAt;
  if (S.st === 'ok' || S.st === 'resp') {
    if (i.dead) return go('dead');
    if (i.down) return go('down');
    /* no event with it: from (nearly) full health it's a backspace or a kill outright, after wounds a downing */
    if (hp === 0 && S.alive) { go(S.hp >= 90 ? 'dead' : 'down'); S.guess = S.st === 'dead'; return S }
    if (up) { S.alive = true; S.hp = hp; }
    return S;
  }
  if (S.st === 'down') {
    if (i.dead) return go('dead');
    S.upAt = up && !i.down ? (S.upAt == null ? i.now : S.upAt) : null;
    if (S.upAt != null && i.now - S.upAt >= 2) { go('ok'); S.alive = true; S.upAt = null; return S }
    if (S.goneAt != null && i.now - S.goneAt >= K2_GONE_S) return go('dead');
    return S;
  }
  /* dead */
  if (S.guess && i.down && !i.dead && i.now - S.deadAt < 3) { S.guess = false; return go('down') }
  if (i.dead) S.guess = false;
  if (i.resp || (up && i.now - S.deadAt >= 1)) return go('resp');
  return S;
}
/* what you wore and carried before, that is nowhere in the loadout after: the nine gear slots and the hand.
   An item from the hand may come back in a slot, so the whole new loadout is searched. */
const K2_GEAR = ['armor_undersuit', 'armor_helmet', 'armor_torso', 'armor_arms', 'armor_legs', 'backpack', 'wep_stocked_2', 'wep_stocked_3', 'wep_sidearm'];
const k2GearSlot = k => K2_GEAR.indexOf(String(k).toLowerCase()) >= 0 || /hand/i.test(k);
function k2Lost(before, after) {
  const b = before || {}, have = new Set(Object.values(after || {}).map(v => String(v).toLowerCase())), real = v => v && v !== 'Default';
  return Object.keys(b).filter(k => k2GearSlot(k) && real(b[k]) && !have.has(String(b[k]).toLowerCase())).sort().map(k => [k, b[k]]);
}
/* ---- flight horizon: the height card ----
   The game sends no pitch or roll. The ladder shows the flight path angle: asin(climb / speed). */
const hzOk = v => typeof v === 'number' && isFinite(v);
function hzFpa(speed, vsi, min) { return hzOk(speed) && hzOk(vsi) && speed >= (min || 5) ? Math.asin(Math.max(-1, Math.min(1, vsi / speed))) * 180 / Math.PI : null }
/* the flight path marker sits at cy, the horizon is the climb angle below it: pd px per degree, held inside +-60 */
function hzLadderY(fpa, cy, pd) { return cy + Math.max(-60, Math.min(60, hzOk(fpa) ? fpa : 0)) * pd }
/* quantum speed. The game sends none, only the distance left (about 20 a second). S: {b: [[t, m]], top, st, c, cs, t0}.
   m/s over the last 1.2 s. The stage compares the two halves of the last 4 s, the distance stutters too much for less, and
   a new one has to hold for a second. A jump always starts by speeding up. */
function k2QtSpeed(S, t, d) {
  const b = S.b, l = b[b.length - 1];
  /* two feeds bring the distance: one that arrives late is a little further out. Only 3 s of that is a new jump */
  if (hzOk(d) && (!l || (t > l[0] && (d < l[1] || t - l[0] > 3)))) {
    if (l && t - l[0] > 3) { b.length = 0; S.top = 0; S.st = S.c = null; }
    if (!b.length) S.t0 = t;
    b.push([t, d]);
  }
  while (b.length > 2 && b[b.length - 1][0] - b[1][0] >= 4) b.shift();
  const e = b[b.length - 1], T = e ? e[0] - b[0][0] : 0;
  if (!e || T < .4) return {v: null, stage: null};
  let i = b.length - 1; while (i > 0 && e[0] - b[i][0] < 1.2) i--;
  const v = (b[i][1] - e[1]) / (e[0] - b[i][0]);
  let m = 0; while (e[0] - b[m][0] > T / 2) m++;
  if (e[0] - S.t0 >= 1.2) S.top = Math.max(S.top || 0, v);
  const v1 = (b[0][1] - b[m][1]) / (b[m][0] - b[0][0] || 1), v2 = (b[m][1] - e[1]) / (e[0] - b[m][0] || 1), k = (v2 - v1) / (T / 2) / (S.top || v || 1);
  const n = e[0] - S.t0 < 5 || k > .008 ? 'ACCELERATING' : k < -.008 || v < S.top * .5 ? 'DECELERATING' : 'CRUISE';
  if (n !== S.c) { S.c = n; S.cs = e[0]; }
  if (!S.st || e[0] - S.cs >= 1) S.st = n;
  return {v: v, stage: S.st};
}
/* [number, unit]: Mm/s, km/s on short hops */
function k2QtText(v) { return v == null ? null : v >= 1e6 ? [v >= 1e7 ? String(Math.round(v / 1e6)) : (v / 1e6).toFixed(1), 'Mm/s'] : [String(Math.round(v / 1e3)), 'km/s']; }
/* TOP over land for a hover bike, m/s. The game files say 190 for the Dragonfly, it stops at 89 with SCM, NAV, boost and the
   limiter on or off (measured 2026-12-25). Bikes not measured yet show no TOP */
function k2RideTop(cls) { return /^DRAK_Dragonfly/.test(cls || '') ? 89 : null; }
/* seconds to the ground while sinking faster than 1 m/s, null otherwise or past 99 s */
function hzTTG(gnd, vsi) { if (!hzOk(gnd) || !hzOk(vsi) || vsi > -1) return null; const t = Math.max(0, gnd) / -vsi; return t > 99 ? null : t }
/* height tape: 5 m steps under 60 m GND, 10 m to 500 m GND, 100 m on SEA */
function hzTape(h, gnd) { return gnd ? (h < 60 ? {step: 5, major: 25, ppx: 14} : {step: 10, major: 50, ppx: 10}) : {step: 100, major: 500, ppx: 12} }
/* what the card shows: none (no flight data), veh, space (also during a jump, no speed is sent then), land (gear down under 50 m GND), ground (radar height), sea */
function hzMode(f, vk) {
  if (f && (f.quantum || {}).state === 'traveling') return 'space';
  if (!f || !hzOk(f.speed)) return 'none';
  if (vk === 'ground' || vk === 'gravlev') return 'veh';
  if (!hzOk(f.alt)) return 'space';
  const g = hzOk(f.radarAlt) && f.radarAlt < 500 ? f.radarAlt : null;
  if (g != null && g < 50 && f.gear === 'DEPLOYED') return 'land';
  return g != null ? 'ground' : 'sea';
}
/* hover bikes: ride near the ground, fly higher up in an atmosphere, space without any height.
   Into flight above 40 m, back to riding under 25 m, a change holds for 1 s. st: {m, c, at} */
function hzBike(st, f, now) {
  const g = f && hzOk(f.radarAlt) && f.radarAlt < 1e6 ? f.radarAlt : null, sea = f && hzOk(f.alt) ? f.alt : null;
  const want = g == null && sea == null ? 'space' : g == null ? 'fly' : st.m === 'fly' ? (g < 25 ? 'ride' : 'fly') : (g > 40 ? 'fly' : 'ride');
  if (!st.m) { st.m = want; st.c = null; return want; }
  if (want === st.m) { st.c = null; return st.m; }
  if (st.c !== want) { st.c = want; st.at = now; }
  if (now - st.at >= 1000) { st.m = want; st.c = null; }
  return st.m;
}
if (typeof module !== 'undefined') module.exports = {k2Broke, k2Side, hzBike, k2Life, k2Lost, k2GearSlot, K2_RULES, K2_PRIO, k2Level, k2Context, k2Step, k2Dismiss, k2Rate, k2Left,
  k2Eta, k2CardText, k2Sys, K2_GROUPS, k2SpeedF, k2Vsi, k2QtSpeed, k2QtText, k2RideTop, k2Wear, k2Gun, hzFpa, hzLadderY, hzTTG, hzTape, hzMode};
"""

K2_SPRITE = (
    '<symbol id="x-hull" viewBox="0 0 24 24"><path d="M12 2.5l3.5 5.5v6.5l4 3.5v2.5h-5.5L12 18.5 10 20.5H4.5V18l4-3.5V8z"/><path d="M12 8v6"/></symbol>'
    '<symbol id="x-h2" viewBox="0 0 24 24"><rect x="7" y="6" width="10" height="15" rx="2"/><path d="M10 3h4v3M7 11h10"/></symbol>'
    '<symbol id="x-boost" viewBox="0 0 24 24"><path d="M13 2.5L5.5 13.5h5.5l-1 8 7.5-11h-5.5z"/></symbol>'
    '<symbol id="x-g" viewBox="0 0 24 24"><path d="M3.5 17a8.5 8.5 0 0 1 17 0"/><path d="M12 17l4.5-5.5"/><circle cx="12" cy="17" r="1.3"/></symbol>'
    '<symbol id="x-vsi" viewBox="0 0 24 24"><path d="M8 20V4M4.5 7.5L8 4l3.5 3.5M16 4v16M12.5 16.5L16 20l3.5-3.5"/></symbol>'
    '<symbol id="x-alt" viewBox="0 0 24 24"><path d="M2.5 20l5.5-8 3.5 4.5 3-4.5 7 8z"/><path d="M15 3v6M12.5 5.5L15 3l2.5 2.5"/></symbol>'
    '<symbol id="x-speed" viewBox="0 0 24 24"><path d="M3.5 17a8.5 8.5 0 1 1 17 0"/><path d="M12 17l5.5-6"/></symbol>'
    '<symbol id="x-warn" viewBox="0 0 24 24"><path d="M12 3.5l9.5 17h-19z"/><path d="M12 10v4.5M12 17.4v.1"/></symbol>'
    '<symbol id="x-pistol" viewBox="0 0 24 24"><path d="M3 7h16v4h-7l-1.5 6h-4l1.5-6H3z"/><path d="M19 8h2"/></symbol>'
    '<symbol id="x-ship" viewBox="0 0 24 24"><path d="M12 2l4 6v8l5 4v2h-6l-3-2-3 2H3v-2l5-4V8z"/></symbol>'
    ''
)

K2_CSS = r"""
/* ---- K2: Kestrel redesign ---- */
.k2{--k2c:#5bd1e6;color:var(--txt);font-variant-numeric:tabular-nums}
.k2 .n{font-weight:600;color:var(--hi);font-variant-numeric:tabular-nums;font-feature-settings:"tnum" 1;display:inline-block;text-align:right;line-height:1;text-shadow:0 0 14px rgba(91,209,230,.28)}
.k2 .u{font-size:12px;color:var(--dim);margin-left:4px;letter-spacing:.06em}
.k2 .lb{display:inline-flex;align-items:center;gap:6px;font-size:10px;letter-spacing:.18em;color:var(--dim);white-space:nowrap}
.k2 .lb svg.ic{width:14px;height:14px;color:var(--k2c)}
.k2t{position:relative;border:1px solid #173a47;background:linear-gradient(160deg,rgba(14,44,56,.75),rgba(7,24,31,.6));padding:6px 10px;min-height:0;overflow:hidden}
.k2t::after{content:"";position:absolute;inset:-1px;pointer-events:none;opacity:.8;--b:linear-gradient(#5bd1e6,#5bd1e6);background:var(--b) 0 0/10px 2px,var(--b) 0 0/2px 10px,var(--b) 100% 0/10px 2px,var(--b) 100% 0/2px 10px,var(--b) 0 100%/10px 2px,var(--b) 0 100%/2px 10px,var(--b) 100% 100%/10px 2px,var(--b) 100% 100%/2px 10px;background-repeat:no-repeat}
.k2t.warn{border-color:#7a5a2b}.k2t.crit{border-color:#a8323f}
/* gauges */
.gg{position:relative;display:flex;gap:2px;width:100%;height:14px;--gc:#5bd1e6}
.gg.l-g{--gc:#5be69a}.gg.l-a{--gc:#ffb347}.gg.l-r{--gc:#ff5468}.gg.l-c{--gc:#5bd1e6}.gg.l-q{--gc:#9d8cff}
.gg .nt{position:absolute;top:-4px;bottom:-4px;width:2px;margin-left:-1px;z-index:2}.gg .nc{background:#ffb347;opacity:.75}.gg .nr{background:#ff5468;opacity:.85}
.gg.plates b{flex:1;background:#0b2630;border:1px solid #1a4250;clip-path:polygon(5px 0,100% 0,calc(100% - 5px) 100%,0 100%)}
.gg.plates b.on{border-color:var(--gc);background:linear-gradient(180deg,color-mix(in srgb,var(--gc),#fff 35%) 0,var(--gc) 45%,color-mix(in srgb,var(--gc),#000 35%) 100%)}
.gg.cells{gap:3px}.gg.cells b{flex:1;background:#1b2a2e;border-radius:1px}.gg.cells b.on{background:linear-gradient(180deg,color-mix(in srgb,var(--gc),#fff 40%),var(--gc) 60%)}
.gg.bubbles{gap:3px}.gg.bubbles b{flex:1;border-radius:999px;background:#0f2c36;border:1px solid #1a4250}.gg.bubbles b.on{border-color:var(--gc);background:radial-gradient(circle at 35% 35%,#fff 0 12%,var(--gc) 40%,color-mix(in srgb,var(--gc),#000 30%))}
.gg.liquid,.gg.coil,.gg.vital,.gg.rad{background:#0b2630;border:1px solid #1a4250}
.gg>i.f{position:absolute;left:0;top:0;bottom:0;width:0}.gg>i.cap{position:absolute;top:-1px;bottom:-1px;right:-1px;background:repeating-linear-gradient(135deg,rgba(5,20,28,.85) 0 3px,rgba(255,179,71,.25) 3px 5px);border-left:2px solid #ffb347;z-index:3}
.gg.liquid{border-radius:8px;overflow:hidden}.gg.liquid>i.f{border-radius:7px 2px 2px 7px;background:radial-gradient(circle at 18px 70%,rgba(255,255,255,.55) 0 1.2px,transparent 1.8px) 0 0/22px 100%,linear-gradient(180deg,color-mix(in srgb,var(--gc),#fff 45%) 0,var(--gc) 40%,color-mix(in srgb,var(--gc),#000 35%) 100%)}
.gg.coil{background:#120f2b;border-color:#2b2560}.gg.coil>i.f{background:repeating-linear-gradient(115deg,var(--gc) 0 3px,color-mix(in srgb,var(--gc),#000 55%) 3px 6px)}
.gg.vital{border-radius:3px;overflow:hidden}.gg.vital>i.f{background:linear-gradient(180deg,color-mix(in srgb,var(--gc),#fff 35%),var(--gc) 55%,color-mix(in srgb,var(--gc),#000 25%))}
.gg.vital::after{content:"";position:absolute;inset:0;background:repeating-linear-gradient(90deg,transparent 0 calc(10% - 1px),rgba(5,20,28,.85) calc(10% - 1px) 10%)}
.gg.rad{background:#1a1408;border-color:#4a3a12}.gg.rad>i.f{background:repeating-linear-gradient(90deg,var(--gc) 0 5px,color-mix(in srgb,var(--gc),#000 40%) 5px 7px)}
.k2row{display:grid;grid-template-columns:76px 1fr 48px;column-gap:8px;align-items:center;font-size:13px}
.k2row .n{font-size:17px;min-width:3.3ch}
.k2row.em{padding:2px 4px 2px 6px;margin-left:-6px}
.em-a{background:linear-gradient(90deg,rgba(255,179,71,.14),rgba(255,179,71,.02));box-shadow:inset 2px 0 0 #ffb347}
.em-r{background:linear-gradient(90deg,rgba(255,84,104,.18),rgba(255,84,104,.03));box-shadow:inset 2px 0 0 #ff5468}

.k2k{font-size:10px;letter-spacing:.1em;padding:3px 7px;border:1px solid #2b7a55;color:#5be69a;background:rgba(91,230,154,.07);white-space:nowrap}
#app:not(.phone) #page-ship .panel>.ph{height:18px;min-height:18px;max-height:18px;line-height:18px;overflow:visible;align-items:center}#page-ship .panel>.ph .hrpill{line-height:1}
.btn[data-id="qt"]>*:not(.qbar){transform:translateY(-5px)}.btn[data-id="qt"] small{transform:translateY(-8px)}.btn .qbar{position:absolute;left:6px;right:6px;bottom:2px;height:5px;display:flex;flex-direction:column;gap:1px;opacity:0}.btn.qon .qbar,.btn.lit .qbar{opacity:1}.btn .qbar i{display:block;height:2px;width:0;border-radius:1px}.btn .qbar{background:linear-gradient(rgba(177,140,255,.16) 0 2px,transparent 2px 3px,rgba(91,209,230,.14) 3px 5px)}.btn .qbar .s{background:#b18cff}.btn .qbar .c{background:#5bd1e6}.btn.lit .qbar i{background:#5be69a}
.k2k.air{letter-spacing:.06em;overflow:hidden}.k2k.off{border-color:#24414b;color:var(--mute);background:none}.k2k.a{border-color:#7a5a2b;color:#ffb347;background:rgba(255,179,71,.08)}
.k2k.r{border-color:#ff5468;color:#ff5468;background:rgba(255,84,104,.12)}.k2k.b{border-color:#5bd1e6;color:#5bd1e6;background:rgba(91,209,230,.08)}
.k2k.blink{animation:k2bl 1s infinite}@keyframes k2bl{50%{opacity:.35}}
/* flight column */
#app:not(.phone):not(.onfoot) #page-ship .flight>#hudsvg{display:none!important}
#app:not(.phone):not(.onfoot) #page-ship .flight>#k2f{display:grid!important}
#k2f{display:none;container-type:size;flex:1 1 auto;width:100%;min-width:0;height:100%;min-height:0;grid-template-columns:minmax(0,1fr) minmax(0,1fr);grid-template-rows:max-content 26px 104px minmax(180px,1fr) 38px max-content max-content max-content 30px 30px 62px;gap:6px;padding:10px 12px 8px}#k2f>*{grid-column:1/-1;min-height:0}#k2f>.k2s[data-f=ifcs],#k2f>.k2s[data-f=pwr]{grid-column:auto}
#k2f .hd{display:flex;justify-content:space-between;align-items:center;font-size:11px;letter-spacing:.2em;color:var(--dim)}
#k2f .chip{font-size:11px;letter-spacing:.12em;padding:2px 9px;border:1px solid var(--c);color:var(--c);font-weight:700;display:inline-flex;gap:5px;align-items:center}
#k2f .chip svg.ic{width:13px;height:13px}#k2f .qrw{flex:1;min-width:0;text-align:right;margin:0 8px;overflow:hidden}#k2f .qr{display:inline-flex;align-items:center;gap:4px;font-size:13px;font-weight:700;letter-spacing:.03em;color:#9d8cff;white-space:nowrap;max-width:100%;overflow:hidden;text-overflow:ellipsis}#k2f .qr.ready{color:#5be69a;font-weight:700}#k2f .qr.cool{color:var(--mute)}.k2vt.n{color:var(--dim)}.k2vt.g{color:#5be69a}html{-webkit-text-size-adjust:100%;text-size-adjust:100%}body{position:fixed;inset:0;width:100%;overscroll-behavior:none}
.k2tape{position:relative;height:26px;border:1px solid #173a47;background:rgba(9,30,38,.55);overflow:hidden}
.k2tape .tk{position:absolute;top:0;bottom:0;left:50%;will-change:transform}
.k2tape .tk span{position:absolute;top:6px;font-size:11px;color:var(--dim);transform:translateX(-50%)}
.k2tape .tk span.c{color:#ffb347}
.k2tape b{position:absolute;top:2px;left:50%;transform:translateX(-50%);border:1px solid var(--c);padding:1px 6px;font-size:14px;color:var(--hi);background:#05141c;z-index:1;min-width:4ch;text-align:center}








.k2cg{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:6px;height:38px}.k2gt.k2t.T{display:grid;grid-template-columns:auto 34px minmax(0,1fr);grid-template-rows:1fr;align-items:center;column-gap:6px;padding:3px 10px;height:38px}.k2gt .tb{height:20px}.k2gt .tb .ga{position:static;height:20px;width:34px;transform:none}.k2gt .tv .n{font-size:22px!important;min-width:0!important;white-space:nowrap}.k2t.T.k2gt .tv .u{display:none}.k2gt .tl svg.ic,.k2side .k2s[data-f=slope] svg.ic{display:none}.k2side .k2s[data-f=slope] .ch{margin-left:auto}.k2gt .tv{min-width:0;overflow:hidden}.k2side{display:flex;align-items:center;padding:3px 10px;height:38px}.k2side .k2s{display:flex;gap:8px;align-items:center;min-width:0;flex-wrap:nowrap;overflow:hidden}.k2side .k2s .ch{flex-wrap:nowrap}.k2side .k2s[data-f=land]>.lb{font-size:0;letter-spacing:0}#k2f .k2s[data-f=slope],#k2f.veh .k2s[data-f=land]{display:none}#k2f.veh .k2s[data-f=slope]{display:flex}#k2f.bsp .k2gt{display:none}#k2f.bsp .k2cg{grid-template-columns:minmax(0,1fr)}#k2f.xq>[data-al=qt],#k2f.xb>[data-al=boost],#k2f.xc>.k2cg{display:none}#defName{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;min-width:0}#page-ship .defense .ph{flex-wrap:nowrap}#page-ship .defense .ph .r{flex:none;white-space:nowrap}.k2s[data-f=slope] .n{font-size:18px;min-width:4ch;text-align:right;font-variant-numeric:tabular-nums}#k2f>.k2s[data-f=ifcs],#k2f>.k2s[data-f=pwr],#k2f>.k2s[data-f=ann]{position:relative;display:flex;flex-wrap:nowrap;gap:4px 8px;align-items:center;border:1px solid #173a47;background:rgba(9,30,38,.5);padding:0 8px;height:30px;overflow:hidden}#k2f>.k2s .ch{flex-wrap:nowrap;overflow:hidden}#k2f>.k2s .lb{letter-spacing:.06em}#k2f>.k2s[data-f=ifcs],#k2f>.k2s[data-f=pwr]{padding:0 6px;gap:6px}#k2f>.k2s .k2k,#k2f .k2side .k2k{padding:3px 5px;letter-spacing:.06em}#k2f>.k2s .ch,#k2f .k2side .ch{gap:4px}#k2f .k2side::after,#k2f>.k2s[data-f=ifcs]::after,#k2f>.k2s[data-f=pwr]::after,#k2f>.k2s[data-f=ann]::after{content:'';position:absolute;inset:-1px;pointer-events:none;opacity:.8;--b:linear-gradient(#5bd1e6,#5bd1e6);background:var(--b) 0 0/8px 2px,var(--b) 0 0/2px 8px,var(--b) 100% 100%/8px 2px,var(--b) 100% 100%/2px 8px;background-repeat:no-repeat}#k2f .k2env{gap:3px;padding-top:4px;height:62px;overflow:hidden;align-content:start}




.k2t.T{display:grid;grid-template-rows:auto minmax(0,1fr) auto auto;row-gap:2px;padding:6px 10px}
.k2t.T .tl{display:flex;align-items:center;min-height:16px}.k2t.T .tb{position:relative;min-height:0}
.k2t.T .tv{display:flex;justify-content:flex-end;align-items:baseline;gap:2px;min-width:0}.k2t.T .tv .u{min-width:30px;font-size:13px;margin-left:3px}

.k2spd.k2t.T{grid-template-columns:auto minmax(0,1fr);grid-template-rows:40px minmax(0,1fr);column-gap:10px;row-gap:0;padding:4px 10px;height:104px}.k2spd .tl{align-self:start;padding-top:2px}.k2spd .tb{min-height:0;height:40px}.k2spd .tb .arc{display:block;height:40px;width:100%;margin:0}.k2spd .tv{grid-column:1/-1;align-self:end}.k2spd .tv .n{font-size:52px;min-width:0;line-height:1}.k2spd.veh .arc path[stroke-opacity],.k2spd.veh .arc .zl,.k2spd.veh .arc line[stroke-width='2']{display:none}.k2spd.veh .arc .zf{stroke:#5bd1e6}.k2spd .vtop{display:none}.k2spd.veh .vtop{display:block;position:absolute;right:0;top:2px;font-size:11px;letter-spacing:.1em;color:var(--dim)}.k2spd.veh .vtop b{color:var(--hi);font-size:13px}.k2spd .tb{position:relative}.k2spd.k2t{position:relative}
/* speeding up, holding or braking in quantum: chevrons that run the way the speed goes */
.k2ac{position:absolute;left:12px;bottom:8px;width:60px;display:grid;justify-items:center;gap:5px;color:#5be69a;pointer-events:none}.k2ac[hidden]{display:none}.k2ac svg{display:block;width:46px;height:46px;overflow:visible}.k2ac path{fill:none;stroke:currentColor;stroke-width:6;stroke-linejoin:miter;filter:drop-shadow(0 0 5px currentColor)}.k2ac b{font-size:10px;line-height:10px;letter-spacing:.14em;font-weight:700}
.k2ac.dn{color:#ffb347}.k2ac.dn svg{transform:scaleY(-1)}.k2ac.lv{color:#5bd1e6}.k2ac.up path,.k2ac.dn path{animation:k2acr 1.05s linear infinite}.k2ac path:nth-child(2){animation-delay:.18s!important}.k2ac path:nth-child(1){animation-delay:.36s!important}@keyframes k2acr{0%,100%{opacity:.25}30%{opacity:1}65%{opacity:.4}}@media (prefers-reduced-motion:reduce){.k2ac path{animation:none!important}}


.k2t.k2alt.lw-r{border-color:#ff5468}
.k2t.k2alt.lw-a{border-color:#f2b84b}

.phalt.lw b{animation:k2lwf .5s steps(2,jump-none) infinite}.phalt.lw-r{color:#ff5468}.phalt.lw-a{color:#f2b84b}.phalt .lwt{font-style:normal;font-weight:800;margin-left:6px;font-size:12px;letter-spacing:.04em;white-space:nowrap}.phalt{white-space:nowrap}
.phalt.lw-r b,.phalt.lw-r .lwt{color:#ff5468}.phalt.lw-a b,.phalt.lw-a .lwt{color:#f2b84b}
@keyframes k2lwf{0%{opacity:1}100%{opacity:.25}}
@media (prefers-reduced-motion:reduce){.phalt.lw b{animation:none}}
/* the height card is the horizon: a canvas under the label and the notched height readout */.k2t.k2alt{position:relative;padding:0;overflow:hidden;min-height:180px}.k2alt .hzc{position:absolute;inset:0;width:100%;height:100%;display:block}.k2alt .tl{position:absolute;left:10px;top:6px;z-index:2;display:flex;align-items:center;min-height:16px}.k2alt .tv{position:absolute;right:3px;top:4px;z-index:2;display:flex;align-items:baseline;background:#03141a;border:1.5px solid #eafcff;padding:2px 8px;box-shadow:0 0 12px rgba(91,209,230,.25)}.k2alt .tv .n{font-size:44px;min-width:0}.k2alt .tv .u{font-size:13px;margin-left:3px;color:var(--dim)}.k2alt.lw-r .tv{border-color:#ff5468}.k2alt.lw-a .tv{border-color:#f2b84b}.k2alt.hzsp .tv,.k2alt.hzsp .tl{display:none}.k2alt.hznoalt .tv{display:none}.k2alt.hzveh .tv{top:30px;right:12px;padding:2px 6px 2px 14px;clip-path:polygon(10px 0,100% 0,100% 100%,10px 100%,0 50%)}.k2spd.inq .tv .n{color:#b9a8ff}.k2spd.nov .tv .n{font-size:24px;line-height:52px;letter-spacing:.1em}.k2t.k2spd .tv{align-items:flex-end}.k2t.k2spd .tv .u{line-height:1;margin-bottom:6px}.k2spd.inq .arc{visibility:hidden}.k2spd.nov .u{visibility:hidden}.k2spd.veh.notop .arc{visibility:hidden}#app:not(.phone) #holoHdg{display:none!important}


.k2s{display:grid;grid-template-columns:76px minmax(0,1fr);column-gap:8px;align-items:center;font-size:11px;letter-spacing:.08em}.k2s[data-f=ifcs] .k2k,.k2s[data-f=pwr] .k2k{letter-spacing:.02em;padding:3px 5px}.k2s[data-f=ifcs] .lb,.k2s[data-f=pwr] .lb{letter-spacing:.06em}.k2s .ch{display:flex;gap:5px;flex-wrap:wrap;min-width:0;align-items:baseline}
.k2env{display:grid;gap:6px;border-top:1px solid #173a47;padding-top:6px}.k2v{font-size:12px;color:var(--hi);font-variant-numeric:tabular-nums;white-space:nowrap}.k2v.a{color:#ffb347}.k2v.r{color:#ff5468}.k2v.dim{color:var(--dim)}
.k2vt{font-size:11px;color:var(--dim)}.k2vt.a{color:#ffb347}.k2vt.r{color:#ff5468}

/* defense strip */
#app:not(.phone) #page-ship .defense>.defrow{position:relative;flex:1 1 auto;min-height:0}.k2def{flex:none;align-content:end;row-gap:2px;display:grid;grid-template-columns:1fr auto;gap:4px 12px;align-items:center;padding:2px 4px 4px}
.k2def .hrow{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:10px;align-items:center;grid-column:1/3}.k2def .hrow .n{font-size:clamp(22px,3.4vw,38px);min-width:3.2ch}
.k2shw{grid-column:1/3;height:30px;overflow:hidden;display:grid;grid-template-columns:auto 1fr auto;gap:10px;align-items:center;text-align:right;z-index:3;pointer-events:none}.k2shw .n{font-size:24px;min-width:3.2ch}.k2shw .fc{font-size:10px;color:var(--mute);letter-spacing:.06em;text-align:right;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
/* combat view draws the number at 44px: the row has to hold it, the same height with shields off */
#app.cview:not(.phone) #page-ship .k2shw{height:46px}.k2shw .n{line-height:1}
.k2shw .off{font-size:11px;letter-spacing:.16em;color:var(--mute)}
.k2shw .tag{display:inline-flex;align-items:center;gap:4px;font-size:10px;letter-spacing:.12em;font-weight:700;color:#fff;background:#a8323f;padding:2px 6px;margin-top:3px}
/* YOU compact */
.k2y{display:grid;gap:8px;padding:4px 2px 0}
.k2y .hrow{display:grid;grid-template-columns:84px minmax(0,1fr) auto;gap:10px;align-items:center}.k2y .hrow .n{font-size:26px;min-width:3.3ch}
.k2y .inj{font-size:13px;color:var(--dim);display:flex;gap:6px;align-items:center}.k2y .inj.hurt{color:#ffb347}
.k2y .chips{display:flex;gap:12px}.k2y .vc{display:inline-flex;align-items:center;gap:4px;font-size:12px;color:var(--dim)}.k2y .vc .rg{position:relative;width:24px;height:24px;display:inline-grid;place-items:center}
.k2y .vc .rg svg.r{position:absolute;inset:0}.k2y .vc svg.ic{width:12px;height:12px;color:#5be69a}
.k2beat{display:inline-flex;animation:k2beat var(--hb,1s) infinite}@keyframes k2beat{0%,100%{transform:scale(1)}12%{transform:scale(1.18)}24%{transform:scale(1)}}
/* suit column */
#app.onfoot:not(.phone) .suitpanel>#suitsvg{display:none!important}
#app.onfoot:not(.phone) .suitpanel>#k2s{display:grid!important}
#k2s{display:none;container-type:size;flex:1 1 auto;width:100%;min-width:0;height:100%;min-height:0;grid-template-columns:minmax(0,1fr);grid-auto-rows:max-content;align-content:space-between;gap:8px;padding:10px 12px}
#k2s .hb,#k2s .hp{display:grid;align-content:center}#k2s [data-f=inj]>span{white-space:nowrap;display:inline-flex;align-items:center;gap:4px;max-width:100%;overflow:hidden;text-overflow:ellipsis}#page-you .youside>.panel:first-child{flex:none}#page-you #suitPanel{overflow:hidden;min-height:0}#page-you #suitPanel .vbox{display:none}#page-you #suitPanel .kv{display:flex;justify-content:space-between;gap:10px}.k2yp{gap:6px}#app:not(.phone) #page-you .dollgrid{grid-template-columns:minmax(0,1fr) minmax(0,1.2fr) minmax(0,1fr)!important;align-items:stretch;flex:1;min-height:0}#app:not(.phone) #page-you .doll{display:flex;flex-direction:column}#app:not(.phone) #page-you .slots{align-self:center}#k2s .hb .big{display:flex;align-items:baseline;justify-content:flex-end;gap:4px;margin-top:4px}#k2s .hb .big .k2beat{margin-right:auto;align-self:center}#k2s .hb .big .u{min-width:30px}#k2s .hb .big .n{font-size:clamp(34px,9cqh,66px);min-width:3ch}
#k2s .hb .band{display:flex;gap:3px;margin-top:6px;align-items:flex-end}#k2s .hb .band i{flex:1;height:4px;opacity:.3}#k2s .hb .band i.on{height:8px;opacity:1}
#k2s .hp .row{display:grid;grid-template-columns:1fr 108px;gap:10px;align-items:center;margin-top:6px}#k2s .hp .row .n{font-size:clamp(26px,5.8cqh,42px);min-width:3.3ch}
#k2s .air{font-size:12px;padding:6px 10px;display:flex;justify-content:space-between}
#k2s .env{display:grid;grid-template-columns:repeat(3,1fr);gap:6px;font-size:11px;color:var(--dim);letter-spacing:.08em}#k2s .env b{font-size:15px;color:var(--hi);font-weight:600}
#k2s .big2 .row{display:grid;grid-template-columns:1fr 118px;gap:10px;align-items:center;margin-top:6px}#k2s .big2 .row .n{font-size:34px;min-width:3ch}
#k2s .fine{font-size:10.5px;color:var(--mute);margin-top:5px}
#k2s .wal{display:flex;justify-content:space-between;align-items:baseline;border-top:1px solid #173a47;padding-top:6px}#k2s .wal .n{font-size:20px}
/* gunner */
#app:not(.phone) .gunneronly>:not(.ph):not(#k2g){display:none!important}
#app:not(.phone) .oldyou.k2you>.youcard{display:none!important}
#k2g{display:grid;gap:8px;container-type:inline-size}
#k2g .gun{display:flex;align-items:center;gap:10px;margin-top:6px;padding:4px 8px;border:1px solid #173a47;background:rgba(5,20,28,.5);--gc:#5be69a}
#k2g .gun.wait{--gc:#ffb347}#k2g .gun.nav{--gc:#4f7f8e}#k2g .gun.down{--gc:#ff5468;background:rgba(60,8,16,.5)}
#k2g .gun .gi{color:var(--gc);display:inline-flex}#k2g .gun .gi svg{width:22px;height:22px}
#k2g .gun .gn{font-size:14px;color:var(--hi);flex:1;line-height:1.2;white-space:normal;overflow-wrap:anywhere;min-width:0}
#k2g .gun .gn small{font-size:10px;color:var(--mute);letter-spacing:.08em}
#k2g .gun .gs{flex:none;font-size:10px;letter-spacing:.1em;color:#03141a;background:var(--gc);padding:3px 6px;text-align:center;font-weight:700}
#k2g .shq{display:grid;grid-template-columns:64px 1fr;gap:10px;align-items:center}#k2g .shq path{fill:none;stroke-width:5}
#k2g .fl{display:grid;grid-template-columns:1fr 1fr;gap:10px}#k2g .fl .n{font-size:28px}
/* alerts */
.k2chip{font:inherit;font-size:10.5px;letter-spacing:.1em;font-weight:700;padding:2px 8px;border:1px solid;white-space:nowrap;font-variant-numeric:tabular-nums;cursor:pointer;background:none}
.k2chip.a{color:#ffb347;border-color:#ffb347;background:rgba(255,179,71,.14)}.k2chip.r{color:#fff;border-color:#ff5468;background:rgba(255,84,104,.55)}
.k2chip.q{opacity:.55;font-weight:400;background:none}.k2chip.hid{box-shadow:inset 0 -2px 0 currentColor}.k2chip.in{animation:k2chf .45s ease-out}@keyframes k2chf{0%{opacity:0}100%{opacity:1}}
@keyframes k2chip{0%{transform:translateY(-12px) scale(1.25);opacity:0}60%{transform:translateY(2px);opacity:1}100%{transform:none}}
#k2layer{position:fixed;inset:0;pointer-events:none;z-index:40}
.k2br{position:absolute;--bc:#ffb347}.k2br.r{--bc:#ff5468}
.k2br i{position:absolute;width:12px;height:12px;border:2px solid var(--bc)}
.k2br i:nth-child(1){left:0;top:0;border-right:0;border-bottom:0}.k2br i:nth-child(2){right:0;top:0;border-left:0;border-bottom:0}
.k2br i:nth-child(3){left:0;bottom:0;border-right:0;border-top:0}.k2br i:nth-child(4){right:0;bottom:0;border-left:0;border-top:0}
.k2br.lock{animation:k2lock .38s cubic-bezier(.2,.9,.3,1.2)}@keyframes k2lock{0%{transform:scale(1.45);opacity:0}100%{transform:none;opacity:1}}
#k2dock{position:fixed;display:flex;gap:8px;z-index:41;pointer-events:auto}.msncard.k2cov>*{visibility:hidden}
.k2card{position:relative;flex:1 1 0;min-width:0;overflow:hidden;container-type:size;display:grid;grid-template-columns:42px minmax(0,1fr);gap:10px;align-items:start;box-sizing:border-box;background:linear-gradient(135deg,rgba(60,8,16,.97),rgba(18,6,10,.97));border:1px solid #ff5468;padding:8px 12px;color:var(--hi);
 clip-path:polygon(0 0,calc(100% - 14px) 0,100% 14px,100% 100%,14px 100%,0 calc(100% - 14px));box-shadow:0 0 22px rgba(255,84,104,.35);cursor:default}
#k2dock.sm .k2card{grid-template-columns:24px minmax(0,1fr);padding:4px 10px;align-items:center}#k2dock.sm .k2card .ico svg.ic{width:22px!important;height:22px!important}#k2dock.sm .k2card>div:last-child{display:grid;grid-template-columns:minmax(0,1fr) auto;align-items:center;column-gap:10px}#k2dock.sm .k2card .h{grid-column:1/3}#k2dock.sm .k2card .v .n{font-size:22px}#k2dock.sm .k2card .bar{display:none}#k2dock.sm .k2card .t{grid-column:1/3;-webkit-line-clamp:1}
#k2dock:not(.two):not(.sm) .k2card{grid-template-columns:clamp(40px,26cqh,64px) minmax(0,1fr);gap:16px;padding:10px 16px;align-items:center}
#k2dock:not(.two):not(.sm) .k2card .ico svg.ic{width:clamp(36px,24cqh,58px)!important;height:clamp(36px,24cqh,58px)!important}
#k2dock:not(.two):not(.sm) .k2card>div:last-child{display:grid;grid-template-columns:auto minmax(0,1fr);column-gap:22px;align-items:center;align-self:stretch;align-content:center}
#k2dock:not(.two):not(.sm) .k2card .h{grid-column:1/3;font-size:clamp(11px,8cqh,15px)}
#k2dock:not(.two):not(.sm) .k2card .v .n{font-size:clamp(28px,30cqh,60px);line-height:1.05}
#k2dock:not(.two):not(.sm) .k2card .t{font-size:clamp(12px,10cqh,18px);line-height:1.25;-webkit-line-clamp:3}
#k2dock:not(.two):not(.sm) .k2card .bar{grid-column:1/3;grid-row:3;height:8px;margin:6px 0 0}
#k2dock:not(.two):not(.sm) .k2card .v{grid-column:1;grid-row:2}#k2dock:not(.two):not(.sm) .k2card .t{grid-column:2;grid-row:2}
#k2dock.xs .k2card{padding:2px 12px;grid-template-columns:minmax(0,1fr);gap:0}#k2dock.xs .k2card .ico{display:none}#k2dock.xs .k2card>div:last-child{grid-template-columns:auto auto minmax(0,1fr) auto;grid-template-rows:auto;column-gap:12px}
#k2dock.xs .k2card .h{display:contents}#k2dock.xs .k2card .h span{grid-column:1;grid-row:1;letter-spacing:.06em}#k2dock.xs .k2card .h b{display:none}#k2dock.xs .k2card .h button{grid-column:4;grid-row:1;height:24px}
#k2dock.xs .k2card .v{grid-column:2;grid-row:1}#k2dock.xs .k2card .v .n{font-size:clamp(16px,48cqh,26px)}#k2dock.xs .k2card .t{grid-column:3;grid-row:1;white-space:nowrap;font-size:12px;text-overflow:ellipsis;display:block}
#k2dock.two .k2card{grid-template-columns:28px minmax(0,1fr);gap:8px;padding:8px 10px}#k2dock.two .k2card .ico svg.ic{width:26px!important;height:26px!important}#k2dock.two .k2card .h b{display:none}
.k2card>div{min-width:0}.k2card .h span{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.k2card .h button{flex:none}.k2card .v .n{white-space:nowrap}
.k2card .ico{color:#fff;padding-top:4px}.k2card .ico svg{width:36px;height:36px;stroke-width:1.5}
.k2card .h{display:flex;align-items:center;gap:8px;font-size:11px;letter-spacing:.18em;color:#ffc2ca}
.k2card .h b{font-size:9px;letter-spacing:.14em;padding:1px 5px;background:#ff5468;color:#fff}
.k2card .h button{margin-left:auto;font:inherit;font-size:13px;color:#ffc2ca;background:none;border:1px solid rgba(255,84,104,.5);width:30px;height:26px;cursor:pointer}
.k2card .v .n{font-size:clamp(24px,3.2vw,36px);color:#fff;text-align:left;min-width:3ch;text-shadow:none}
.k2card .bar{height:7px;background:rgba(255,84,104,.18);margin:3px 0 5px}.k2card .bar i{display:block;height:100%;background:#ff5468;width:0}
.k2card .t{font-size:12px;color:#ffc2ca;line-height:1.25;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.k2card.a{background:linear-gradient(135deg,rgba(58,38,6,.97),rgba(20,14,4,.97));border-color:#f2b84b}.k2card.a .h,.k2card.a .t,.k2card.a .h button{color:#ffe1a8}.k2card.a .h b{background:#f2b84b;color:#1a1204}.k2card.a .h button{border-color:rgba(242,184,75,.5)}
#app.phone #k2pb.on.a{border-color:#f2b84b;background:linear-gradient(90deg,rgba(58,38,6,.97),rgba(20,14,4,.9))}#k2pb.a .t,#k2pb.a button{color:#ffe1a8}
.k2card[data-k=suit] .h b{display:none}.k2card[data-k=sys] .v .n{font-size:clamp(20px,2.6vw,30px)}
.k2card.enter{animation:k2cin .32s ease-out,k2cfl .42s .32s 3}
@keyframes k2cin{0%{transform:translateX(-28px) scale(.94);opacity:0}100%{transform:none;opacity:1}}
@keyframes k2cfl{50%{box-shadow:0 0 34px rgba(255,84,104,.9)}}
#k2lead{position:absolute;inset:0;width:100%;height:100%;overflow:visible}#k2lead path{fill:none;stroke:#ff5468;stroke-width:1.4;stroke-dasharray:4 3;opacity:.65}#k2lead circle{fill:#ff5468}
/* phone: one card line under the top card */
#k2pb{display:none;position:absolute;left:0;right:0;z-index:6}#phmain{position:relative}#app.phone.k2alert #toasts{margin-top:68px}#app.phone #k2pb.on{display:flex;align-items:center;gap:10px;margin:0;padding:6px 10px;border:1px solid #ff5468;background:linear-gradient(90deg,rgba(60,8,16,.97),rgba(18,6,10,.9));color:#fff;font-size:13px}
#k2pb svg.ic{width:22px;height:22px}#k2pb b{font-size:20px;font-variant-numeric:tabular-nums}#k2pb .t{color:#ffc2ca;font-size:11px;flex:1;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#k2pb button{font:inherit;color:#ffc2ca;background:none;border:1px solid rgba(255,84,104,.5);width:34px;height:30px}
/* connection icon */
#app .threat #k2net{margin-left:auto}#app .threat #k2net+#scrBtn{margin-left:6px!important}.k2net{display:inline-flex;align-items:center;gap:6px;height:22px;padding:0 8px;border:1px solid #1f4c5e;background:rgba(5,20,28,.9);font:inherit;font-size:11px;letter-spacing:.08em;color:#5bd1e6;cursor:pointer;position:relative;flex:none}
#app .threat #k2net{min-width:88px;box-sizing:border-box;justify-content:center;font-variant-numeric:tabular-nums}.k2net svg.ic{width:16px;height:16px}.k2net.warn{color:#ffb347;border-color:#7a5a2b}.k2net.bad{color:#ff5468;border-color:#a8323f}.k2net.off{color:#3f6b78}
.k2net.off::after{content:"";position:absolute;left:6px;top:10px;width:18px;height:2px;background:#3f6b78;transform:rotate(-40deg)}
#k2netpop{position:fixed;z-index:60;width:290px;padding:10px 12px;background:rgba(5,20,28,.97);border:1px solid #2b6b80;box-shadow:0 8px 24px rgba(0,0,0,.5)}
#k2netpop .g{display:grid;grid-template-columns:1fr 1fr;gap:6px 10px}#k2netpop .g span{display:block;font-size:9px;letter-spacing:.14em;color:var(--dim)}#k2netpop .g b{font-size:20px;word-break:break-all;color:var(--hi);font-variant-numeric:tabular-nums}
#k2netpop .g b.warn{color:#ffb347}#k2netpop .g b.bad{color:#ff5468}#k2netpop small{font-size:10px;color:var(--mute)}#k2netpop .srv{margin-top:8px;font-size:10px;color:var(--mute);letter-spacing:.06em;line-height:1.5;word-break:break-all}
#app .k2 svg.ic,#app .k2shw svg.ic{width:14px!important;height:14px!important;flex:none}#app .k2card .ico svg.ic{width:36px!important;height:36px!important}#app #k2s .hb .big svg.ic{width:48px!important;height:48px!important}#app #k2g .gun .gi svg.ic{width:22px!important;height:22px!important}#app .k2net svg.ic{width:16px!important;height:16px!important}#app #k2pb svg.ic{width:22px!important;height:22px!important}#app .k2y .vc svg.ic{width:12px!important;height:12px!important}#app #k2s svg.ic{display:inline-block;vertical-align:-2px}#app.cview:not(.phone) #page-ship .defense{grid-template-rows:auto auto minmax(0,1fr) auto auto!important;grid-template-areas:"ph ph ph" "ann ann ann" "wpn ship cm" "wpn hull cm" "log log log"!important}#app.cview.portrait:not(.phone) #page-ship .defense{grid-template-rows:auto auto minmax(0,1fr) auto auto auto!important;grid-template-areas:"ph ph" "ann ann" "ship ship" "hull hull" "wpn cm" "log log"!important}#app.cview #page-ship .defense>#k2def{grid-area:hull}#app.cview .k2def .hrow .n{font-size:44px}#app.cview .k2shw .n{font-size:40px}#app.onfoot #k2s svg:not(.ic){width:100%;height:auto}
@media (prefers-reduced-motion:reduce){.k2chip.in,.k2br.lock,.k2card.enter,.k2beat,.k2k.blink{animation:none}.k2br i{border-width:3px}.k2card{border-width:2px;box-shadow:none}}
"""

K2_JS = r"""
/* ==== K2: Kestrel redesign. Built once per seat/ship, fast values updated in place. ==== */
(()=>{const sp=document.querySelector('svg symbol#i-thr');if(sp)sp.parentNode.insertAdjacentHTML('beforeend',K2S)})();
const K2={S:null,sys:null,r:null,key:{},vsiDec:false,keyAt:null,net:false,dock:null,last:{},kept:{}};window.K2=K2;
const K2C={g:'#5be69a',a:'#ffb347',r:'#ff5468',c:'#5bd1e6',q:'#9d8cff',m:'#3f6b78'};
const k2cl=(v,a,b)=>Math.max(a,Math.min(b,v));
const k2lv=(p,c,r,base='g')=>p==null||isNaN(p)?'m':p<=r?'r':p<=c?'a':base;
const k2lab=(icon,t,col)=>`<span class="lb">${ic(icon,'ic')}<span${col?` style="color:${col}"`:''}>${t}</span></span>`;
const k2num=(v,d=0)=>v==null||isNaN(v)?'—':Number(v).toFixed(d);
const k2fmt=v=>v==null||isNaN(v)?'—':Math.round(v).toLocaleString('en-US');
const k2set=(el,t)=>{if(el&&el.textContent!==t)el.textContent=t};
/* gauges: build once, set() updates in place */
function k2g(kind,n,c,r){let s=`<div class="gg ${kind}" data-k="${kind}">`;if(n)for(let i=0;i<n;i++)s+='<b></b>';else s+='<i class="f"></i>';
 if(c!=null)s+=`<i class="nt nc" style="left:${c}%"></i><i class="nt nr" style="left:${r}%"></i>`;return s+'</div>'}
function k2cap(el,cap){if(!el)return;let c=el.querySelector('.cap');if(cap==null){if(c)c.remove();return}if(!c){c=document.createElement('i');c.className='cap';el.appendChild(c)}c.style.left=cap+'%'}
function k2gs(el,p,lv){if(!el)return;const cls=`gg ${el.dataset.k} l-${lv}`;if(el.className!==cls)el.className=cls;const v=p==null||isNaN(p)?0:k2cl(p,0,100);
 const bs=el.children;if(el.dataset.k==='liquid'||el.dataset.k==='coil'||el.dataset.k==='vital'||el.dataset.k==='rad'){const w=v.toFixed(1)+'%';if(bs[0].style.width!==w)bs[0].style.width=w;return}
 let n=0;for(const b of bs)if(b.tagName==='B')n++;const f=v/100*n;let i=0;
 for(const b of bs){if(b.tagName!=='B')continue;const o=k2cl(f-i,0,1),on=el.dataset.k==='plates'?o>0:f>i+.5;if(b.classList.contains('on')!==on)b.classList.toggle('on',on);
  if(el.dataset.k==='plates'){const op=on?(.25+.75*o).toFixed(2):'';if(b.style.opacity!==op)b.style.opacity=op}i++}}
/* speed arc geometry: chord across the tile, 0..1 along it */
const K2A={W:244,s:30,top:8};
function k2pt(f,s=K2A.s,top=K2A.top){const W=K2A.W,c=W-16,R=(c*c/4+s*s)/(2*s),t0=Math.asin((c/2)/R),th=-t0+2*t0*f;return [W/2+R*Math.sin(th),top+R-R*Math.cos(th),R]}
function k2arc(f0,f1){if(f1<=f0+.001)return '';const [x0,y0,R]=k2pt(f0),[x1,y1]=k2pt(f1);return `M${x0.toFixed(1)} ${y0.toFixed(1)}A${R.toFixed(1)} ${R.toFixed(1)} 0 0 1 ${x1.toFixed(1)} ${y1.toFixed(1)}`}
function k2arcSvg(){const z=[[0,.35,K2C.c],[.35,.6,K2C.a],[.6,1,K2C.q]];let s=`<svg class="arc" viewBox="0 0 ${K2A.W} 58">`;
 s+=z.map(([a,b,c])=>`<path d="${k2arc(a,b)}" stroke="${c}" stroke-opacity=".28" stroke-width="9" fill="none"/>`).join('');
 s+=z.map(([a,b,c],i)=>`<path class="zf zf${i}" d="" stroke="${c}" stroke-width="9" fill="none"/>`).join('');
 for(let i=0;i<=20;i++){const [x,y]=k2pt(i/20),[x2,y2]=k2pt(i/20,24,14);s+=`<line x1="${x.toFixed(1)}" y1="${(y+6).toFixed(1)}" x2="${x2.toFixed(1)}" y2="${(y2+4).toFixed(1)}" stroke="#2c6070"/>`}
 s+=[[.35,0,K2C.c],[.6,1,K2C.a],[1,2,K2C.q]].map(([q,i,c])=>{const [x,y]=k2pt(q);return `<line x1="${x.toFixed(1)}" y1="${(y-7).toFixed(1)}" x2="${x.toFixed(1)}" y2="${(y+7).toFixed(1)}" stroke="${c}" stroke-width="2"/><text class="zl zl${i}" x="${Math.min(K2A.W-2,x).toFixed(1)}" y="${(y+18).toFixed(1)}" font-size="9" fill="${c}" text-anchor="${q===1?'end':'middle'}" letter-spacing=".08em"></text>`}).join('');
 return s+'<circle class="mk" r="5" fill="#eafcff"/></svg>'}
function k2garc(g,max){const f=k2cl((g||0)/(max||5),0,1),R=28,a=Math.PI*(1-f),x=36+R*Math.cos(a),y=36-R*Math.sin(a);return f>.005?`M8 36A28 28 0 0 1 ${x.toFixed(1)} ${y.toFixed(1)}`:''}
/* heading tape: ticks built once for 0..720, moved with a transform */
function k2tape(){let s='<div class="k2tape"><div class="tk">';for(let d=-180;d<=540;d+=15){const v=((d%360)+360)%360,l={0:'N',90:'E',180:'S',270:'W'}[v];s+=`<span class="${l?'c':''}" style="left:${(d*2.6).toFixed(1)}px">${l||String(v).padStart(3,'0')}</span>`}return s+'</div><b>—</b></div>'}

/* ---------- FLIGHT (pilot) ---------- */
function k2FlightBuild(el){K2.last={};el._ac=null;/* a rebuilt card is empty: every row must be written again */el.innerHTML=`<div class="hd"><span class="lb">${ic('x-speed','ic')}FLIGHT</span><span class="qrw" data-f="qr"></span><span class="chip" data-f="mode">—</span></div>${k2tape()}
 <div class="k2t T k2spd" data-al="spd"><div class="tl"><span class="lb sl">${ic('x-speed','ic')}SPEED</span></div><div class="k2ac" hidden></div>
  <div class="tb">${k2arcSvg()}<span class="vtop" data-f="vtop"></span></div>
  <div class="tv"><span class="n sv" data-f="spd">—</span><span class="u sv">m/s</span></div></div>
 <div class="k2t k2alt"><canvas class="hzc"></canvas><div class="tl" data-f="altl">${k2lab('x-alt','SEA')}</div><div class="tv"><span class="n" data-f="alt">—</span><span class="u">m</span></div></div>
 <div class="k2cg"><div class="k2t T k2gt"><div class="tl">${k2lab('x-g','G')}</div><div class="tb"><svg class="ga" viewBox="0 0 72 40"><path d="M8 36A28 28 0 0 1 64 36" fill="none" stroke="#1d4351" stroke-width="5"/><path data-f="garc" d="" fill="none" stroke="#5bd1e6" stroke-width="5"/></svg></div><div class="tv"><span class="n" data-f="g">—</span><span class="u">g</span></div></div><div class="k2t k2side"><div class="k2s" data-f="land"></div><div class="k2s" data-f="slope"></div></div></div>
 <div class="k2row" data-al="h2">${k2lab('x-h2','H₂')}${k2g('liquid',0,25,10)}<span class="n" data-f="h2">—</span></div>
 <div class="k2row" data-al="qt">${k2lab('i-qt','QT')}${k2g('coil',0,25,10)}<span class="n" data-f="qtf">—</span></div>
 <div class="k2row" data-al="boost">${k2lab('x-boost','BOOST')}${k2g('cells',10)}<span class="n" data-f="bst">—</span></div>
 <div class="k2s" data-f="ifcs"></div><div class="k2s" data-al="sys" data-f="pwr"></div><div class="k2s" data-f="ann"></div>
 <div class="k2env" data-f="env"></div>`;
 el._f={};el.querySelectorAll('[data-f]').forEach(e=>el._f[e.dataset.f]=e);el._z=[...el.querySelectorAll('.zf')];el._mk=el.querySelector('.arc .mk');el._zl=[...el.querySelectorAll('.zl')];
 el._tk=el.querySelector('.k2tape .tk');el._hd=el.querySelector('.k2tape b');
 el._gg={};el.querySelectorAll('.k2row').forEach(r=>el._gg[r.dataset.al]=r.querySelector('.gg'));el._sp=el.querySelector('.k2spd');el._spl=el.querySelector('.k2spd .sl').lastChild;el._spu=el.querySelector('.k2spd .u.sv');el._alt=el.querySelector('.k2alt')}
function k2Flight(){let el=$('#k2f');const fp=document.querySelector('#page-ship .flight');if(!fp)return;if(!el){fp.insertAdjacentHTML('beforeend','<div class="k2" id="k2f"></div>');el=$('#k2f')}
 if(!el.getClientRects().length)return;if(!el._f)k2FlightBuild(el);const F=el._f,f=MODEL.flight,q=f.quantum||{},inQt=q.state==='traveling';
 /* a jump is drawn in the horizon card. The speed card shows the quantum speed, worked out from the distance left */
 if(!inQt)K2.qt0=0;else if(q.dist!=null)K2.qt0=Math.max(K2.qt0||0,q.dist);el._sp.classList.toggle('inq',inQt);
 const QV=K2.qtv=inQt?K2.qtv||{b:[],v:[],top:0}:null,qs=QV?k2QtSpeed(QV,performance.now()/1000,q.dist):null,qx=qs?k2QtText(qs.v):null;el._sp.classList.toggle('nov',inQt&&!qx);k2set(el._spl,inQt?'QT SPEED':'SPEED');k2Accel(el,inQt&&qs?qs.stage:null);
 {const [scm,bst,nav]=SPDS(),vk0=VKE(),kmh=vk0==='ground'||vk0==='gravlev'||vk0==='bspace';k2set(F.spd,inQt?(qx?qx[0]:'IN QUANTUM'):f.speed==null?'—':k2fmt(f.speed));k2set(el._spu,qx?qx[1]:'m/s');if(kmh){const sv=typeof SPEEDS!=='undefined'?SPEEDS[shipK]:null,tp=vk0==='gravlev'?k2RideTop(shipK):sv?sv[STATE.master==='nav'?2:0]:null,/* TOP: the limit of the mode the vehicle is in */th=tp?`TOP <b>${Math.round(tp)}</b> m/s`:'';if(K2.last.vtop!==th){K2.last.vtop=th;F.vtop.innerHTML=th}el._sp.classList.toggle('notop',!tp)}const rt=vk0==='gravlev'?k2RideTop(shipK):null,fr=rt&&f.speed!=null?Math.max(0,Math.min(1,f.speed/rt)):k2SpeedF(f.speed,scm,bst,nav);
  [[0,.35],[.35,.6],[.6,1]].forEach(([a,b],i)=>{const d=fr>a?k2arc(a,Math.min(fr,b)):'';if(el._z[i].getAttribute('d')!==d)el._z[i].setAttribute('d',d)});
  const [mx,my]=k2pt(fr);el._mk.setAttribute('cx',mx.toFixed(1));el._mk.setAttribute('cy',my.toFixed(1));el._mk.style.display=f.speed==null?'none':'';
  [['SCM ',scm],['BST ',bst],['NAV ',nav]].forEach(([l,v],i)=>k2set(el._zl[i],l+k2fmt(v)))}
 /* without an altitude the heading means nothing: the same jump read 146, 360 and 33 degrees */
 const hdOk=f.heading!=null&&!(f.alt==null&&f.speed!=null)&&!inQt;el._tk.style.visibility=hdOk||f.heading==null?'':'hidden';
 if(hdOk){const h=((f.heading%360)+360)%360;el._tk.style.transform=`translateX(${(-h*2.6).toFixed(1)}px)`;k2set(el._hd,String(Math.round(h)%360).padStart(3,'0')+'°')}else k2set(el._hd,f.heading==null?'HDG —':'—');
 const g=groundH(f.radarAlt),low=g!=null,land=low&&(f.gear==='DEPLOYED'||(f.speed!=null&&f.speed<40));
 const vk1=VKE(),bsp=vk1==='bspace',vh=vk1==='ground'||vk1==='gravlev',ab=vk1==='gravlev'&&f.alt==null&&f.radarAlt!=null&&f.radarAlt<1e6,/* elevation first. A hangar has none, there the height above ground moves up */key=bsp?'SPACE':ab?'ABOVE GND':vh?'ELEVATION':low?'GND':'SEA';el._alt.classList.toggle('hznoalt',vh&&!ab&&f.alt==null);if(F.altl.dataset.k!==key){F.altl.dataset.k=key;F.altl.innerHTML=k2lab('x-alt',key);F.alt.style.minWidth=key==='GND'||key==='SPACE'?'3.2ch':key==='ELEVATION'||key==='ABOVE GND'?'3.2ch':'5.6ch';k2set(el._alt.querySelector('.tv .u'),bsp?'g':'m');const hl=el.querySelector('.hd .lb');if(hl)hl.innerHTML=ic('x-speed','ic')+(vk1==='ground'?'DRIVE':'FLIGHT')}
 /* a hover bike in space: G in the box */k2set(F.alt,bsp?(f.g==null?'—':f.g.toFixed(1)):ab?(f.radarAlt<10?f.radarAlt.toFixed(1):k2fmt(f.radarAlt)):vh?k2fmt(f.alt):low?(g<10?g.toFixed(1):k2fmt(g)):k2fmt(f.alt));F.alt.style.color=vh||bsp?'':low?(g<5&&land?K2C.g:(f.vsi!=null&&f.vsi<-.5?K2C.a:'')):(f.alt==null?'var(--mute)':'');
 const lw=K2.lw,A=el._alt.classList,lc=lw&&K2LW[lw][1];A.toggle('lw',!!lw);A.toggle('lw-r',lc==='r');A.toggle('lw-a',lc==='a');
 const vk=VKE(),veh=vk==='ground'||vk==='gravlev'||vk==='bspace';el._sp.classList.toggle('veh',veh);el.classList.toggle('veh',veh);el.classList.toggle('bsp',vk==='bspace');/* rows with nothing to say leave the grid: QT without a quantum drive, QT and BOOST on ground vehicles, G and slope without data */
 {const xq=vk==='ground'||!((CAPS().sys||{}).qd||[]).length&&f.qt==null,xb=vk==='ground',xc=k2NoData(),gr='max-content 26px 104px minmax(180px,1fr)'+(xc?'':' 38px')+' max-content'+(xq?'':' max-content')+(xb?'':' max-content')+' 30px 30px 62px';
 el.classList.toggle('xq',xq);el.classList.toggle('xb',xb);el.classList.toggle('xc',xc);if(K2.last.gr!==gr){K2.last.gr=gr;el.style.gridTemplateRows=gr}}if(veh){const s0=hzFpa(f.speed,f.vsi,3),sl=s0!=null&&Math.abs(s0)>50?null:s0,pc=sl==null?null:Math.min(999,Math.round(Math.abs(Math.tan(sl*Math.PI/180)*100))),
  /* in space the slot shows the highest G instead, G itself is in the card */h=vk==='bspace'?k2lab('x-g','MAX G')+`<span class="ch"><b class="n">${f.gMax==null?'—':f.gMax.toFixed(1)}</b><span class="k2v">g</span></span>`:k2lab('x-vsi','SLOPE')+`<span class="ch"><b class="n">${pc==null?'—':(pc?(sl>=0?'+':'−'):'')+pc}</b><span class="k2v">%</span></span>`;if(K2.last.slope!==h){K2.last.slope=h;F.slope.innerHTML=h}}
 k2set(F.g,f.g==null?'—':f.g.toFixed(1));const gm=f.gMax||5,ga=k2garc(f.g,gm);if(F.garc.getAttribute('d')!==ga)F.garc.setAttribute('d',ga);F.garc.setAttribute('stroke',f.g>gm*.8?K2C.r:f.g>gm*.6?K2C.a:K2C.c);
 const em=K2.lv||{},b=f.boost||{};
 [['h2',f.h2,'c'],['qt',f.qt,'q']].forEach(([k,v,base])=>{const e=em[k]?(em[k]===2?'r':'a'):null;k2gs(el._gg[k],v,e||base);const row=el._gg[k].parentNode;row.classList.toggle('em',!!e);row.classList.toggle('em-a',e==='a');row.classList.toggle('em-r',e==='r');k2set(F[k==='h2'?'h2':'qtf'],v==null?'—':Math.round(v)+'%')});
 k2gs(el._gg.boost,b.reserves,b.critical?'a':'a');k2set(F.bst,b.reserves==null?'—':Math.round(b.reserves)+'%');
 k2FlightSlow(el)}
/* the QUANTUM key shows what the drive is doing, between full redraws too */
function k2QtKey(Q){const q=MODEL.flight.quantum||{},on=!!Q&&Q.k!=='travel'&&Q.k!=='align';document.querySelectorAll('[data-id="qt"]').forEach(b=>{if(PEND.qt)return;const s=b.querySelector('small'),is=b.querySelector('.qbar .s'),ic2=b.querySelector('.qbar .c');if(!s||!is||!ic2)return;
 /* the key text is the deck render's (one writer), only the bars move here */const ws=(on?Math.round((q.spool||0)*100):0)+'%',wc=(on?Math.round((q.calib||0)*100):0)+'%';if(is.style.width!==ws)is.style.width=ws;if(ic2.style.width!==wc)ic2.style.width=wc;b.classList.toggle('lit',!!Q&&Q.k==='ready');b.classList.toggle('qon',on)})}
const K2AC={ACCELERATING:['up','ACCEL'],DECELERATING:['dn','DECEL'],CRUISE:['lv','CRUISE']};
function k2Accel(el,st){const e=el._ac||(el._ac=el.querySelector('.k2ac'));if(!e||e.dataset.s===(st||''))return;e.dataset.s=st||'';const a=K2AC[st];e.hidden=!a;if(!a)return;e.className='k2ac '+a[0];
 e.innerHTML='<svg viewBox="0 0 46 46">'+(a[0]==='lv'?'<path d="M5 17H41"/><path d="M5 30H41"/>':'<path d="M4 17L23 4L42 17"/><path d="M4 30L23 17L42 30"/><path d="M4 43L23 30L42 43"/>')+'</svg><b>'+a[1]+'</b>'}
function k2FlightSlow(el){const F=el._f,f=MODEL.flight,now=Date.now();if(el._slowAt&&now-el._slowAt<240)return;el._slowAt=now;
 const m=k2M()||'—';const Q=qtReady(f.quantum,f.master),mh=`${ic(m==='SCM'?'i-scm':'i-nav','ic')}${m}`;if(F.mode.innerHTML!==mh)F.mode.innerHTML=mh;
 const qh=Q&&Q.k==='target'?`<span class="qr ${Q.k}">${ic('i-qt','ic')}${esc(Q.txt.replace('SPOOLED · ','').replace(' TO TARGET',''))}</span>`:'';if(K2.last.qr!==qh){K2.last.qr=qh;F.qr.innerHTML=qh}
 k2QtKey(Q);
 const H=(k,l,c)=>{const h=c==null?l:l+'<span class="ch">'+c+'</span>';if(K2.last[k]!==h){K2.last[k]=h;F[k].innerHTML=h}};
 const gd=f.gear,land=groundH(f.radarAlt)!=null;
 /* the gear shares the G row: one chip. PROX is in the ALERT row */
 H('land',k2lab('i-gear','LAND'),f.landed?'<span class="k2k">LANDED</span>':VK()==='gravlev'?'<span class="k2k off">NO GEAR</span>':gd==null?'<span class="k2k off">—</span>':gd==='DEPLOYED'?`<span class="k2k${land?'':' b'}">GEAR DOWN</span>`:`<span class="k2k off">GEAR ${gd==='RETRACTED'?'UP':'MOVING'}</span>`);
 const I=IFCS(),off=Object.entries(I).filter(([n,v])=>v&&v.enabled===false||v&&v.on===false).map(([n])=>n);
 H('ifcs',k2lab('i-coupled','IFCS'),(Object.values(I).some(v=>v!=null)?(off.length?`<span class="k2k off">${off.length} OFF</span>`:'<span class="k2k">ALL ON</span>'):'<span class="k2k off">—</span>'));
 const P=MODEL.power||{},blk=Object.values(P).some(v=>v===true),down=(K2.sysRes&&K2.sysRes.groups)||[],SH={powerplants:'PLANT',engines:'ENG',shield_generators:'GEN',shield_emitters:'EMIT',weapons:'WPN',coolers:'COOL',sensors:'SENS',life_support:'LIFE'};
 const offp=blk?Object.keys(SH).filter(k=>P[k]!==true):[];
 H('pwr',k2lab('i-power','POWER'),(!blk?'<span class="k2k off">—</span>':offp.length?`<span class="k2k ${offp.some(k=>down.indexOf(k)>=0)?'r':'off'}">${offp.length} OFF</span>`:'<span class="k2k">ALL ON</span>'));
 const A=MODEL.ann||{},AN={hit:'HIT',misl:'MISL',shld:'SHLD',thr:'THR',pwr:'PWR',wpn:'WPN',cool:'COOL',radr:'RADR',qdrv:'QDRV',prox:'PROX'};
 const al=Object.keys(AN).filter(k=>A[k]==='maj'||A[k]==='min').map(k=>`<span class="k2k ${A[k]==='maj'?'r':'a'}${A[k]==='maj'&&k==='hit'?' blink':''}">${AN[k]}</span>`);
 H('ann',k2lab('x-warn','ALERT'),((MODEL.ship||{}).noData?'<span class="k2k off">NO DATA</span>':al.length?al.slice(0,3).join('')+(al.length>3?`<span class="k2k a">+${al.length-3}</span>`:''):'<span class="k2k off">NONE</span>'));
 H('env',k2Env(true))}

/* environment: seated = cabin values + outside density. On foot the suit column shows the room or outside. */
/* open vehicles (bikes, open cars): the rider breathes the outside. need: bad air and no helmet in the loadout */
function k2Helm(){const E=envData(),V=envVerdict(E)||['',''],open=MODEL.env.cabin===false&&(seat==='pilot'||seat==='gunner'||seat==='crew'),bad=V[0]==='bad'&&/HELMET REQUIRED/.test(V[1]||''),/* no loadout at all (no log yet): unknown, never a false alarm */on=helmState();
 return {open,bad,on,need:open&&bad&&on===false,t:(V[1]||'').replace(/\s*·\s*HELMET REQUIRED/,'')}}
function k2Env(seated){const E=envData(),V0=envVerdict(E)||['',''],Hm=seated?k2Helm():{},V=Hm.open&&Hm.bad&&Hm.on?['ok',Hm.t+' · HELMET ON']:V0,cls=V[0],t=V[1];
 const air=E.breath,cab=`<span class="k2k ${air===false?'r':air?'':'off'}">${air==null?'AIR —':air?'AIR OK':'NO AIR'}</span><span class="k2v">${E.temp==null?'—':E.temp+' °C'}</span><span class="k2v">${E.press==null?'—':E.press.toFixed(2)+' atm'}</span>`;
 /* the stream drops zeros: no density and no altitude next to other flight values is space */
 const b=seated&&MODEL.env.body,F=MODEL.flight,dn=E.dens==null&&F.alt==null&&F.speed!=null?0:E.dens,vac=dn!=null&&dn<.05,out=dn==null?'—':vac?'vacuum':dn.toFixed(2)+' kg/m³';
 const c=V!==V0?'calm':cls==='bad'?(vac&&air!==false?'a':'r'):cls==='warn'?'a':'';
 /* open vehicle: the suit instead of OUTSIDE, O₂ and the helmet as on foot */
 const o2=(MODEL.vitals||{}).o2,row2=Hm.open?`<div class="k2s">${k2lab('s-helmet','SUIT')}<span class="ch"><span class="k2k ${Hm.on?'':Hm.bad&&Hm.on===false?'r':'off'}">${Hm.on?'HELMET ON':Hm.on===false?'NO HELMET':'HELMET —'}</span><span class="k2v">O₂ ${o2==null?'—':o2+' %'}</span></span></div>`:`<div class="k2s">${k2lab('x-alt','OUTSIDE')}<span class="ch"><span class="k2v${vac?' a':''}">${out}</span></span></div>`;
 /* an open vehicle has no third line: the SUIT row and the alert cards say it, nothing is cut off at 838 */
 return `<div class="k2s">${k2lab('v-air',MODEL.env.cabin?'CABIN':'AIR')}<span class="ch">${cab}</span></div>${row2}${c&&t&&!Hm.open?`<div class="k2vt ${c}">${esc(t)}</div>`:b&&!Hm.open?`<div class="k2vt">${esc(b.body)} range ${k2tn(b.min)} to ${k2tn(b.max)} °C</div>`:''}`}
/* ---------- DEFENSE strip: hull plates, guns, shields total ---------- */
function k2Def(){const dp=document.querySelector('#page-ship .defense');if(!dp||phone)return;let el=$('#k2def');
 if(!el){const row=dp.querySelector('.defrow');if(!row)return;row.insertAdjacentHTML('afterend',`<div class="k2 k2def" id="k2def"><span data-f="hl">${k2lab('x-hull','HULL')}</span><span class="lb" data-f="guns"></span><div class="hrow" data-al="hull">${k2g('plates',12,70,35)}<span class="n" data-f="hull">—</span></div></div>`);
  el=$('#k2def');el.insertAdjacentHTML('beforeend','<div class="k2shw" id="k2sh"></div>');el._f={};el.querySelectorAll('[data-f]').forEach(e=>el._f[e.dataset.f]=e);el._g=el.querySelector('.gg')}
 const h=MODEL.hull,lv=k2lv(h,70,35);k2gs(el._g,h,lv==='m'?'c':lv);k2set(el._f.hull,h==null?'—':Math.round(h)+'%');el._f.hull.style.color=lv==='m'?'var(--mute)':K2C[lv];
 const hk=lv==='g'||lv==='m'?'':lv;if(el._f.hl.dataset.k!==hk){el._f.hl.dataset.k=hk;el._f.hl.innerHTML=k2lab('x-hull','HULL',hk?K2C[hk]:'')}
 const w=MODEL.weapons||[];const rd=w.filter(x=>x[2]&&x[3]).length;const gnav=!rd&&k2M()==='NAV'&&w.some(x=>x[2]);const gh=w.length?gnav?`${ic('i-weapon','ic')}GUNS <b class="n" style="font-size:14px;color:var(--mute)">NAV</b>`:`${ic('i-weapon','ic')}GUNS <b class="n" style="font-size:18px;color:${rd===w.length?K2C.g:rd?K2C.a:K2C.r}">${rd}/${w.length}</b>`:'';if(K2.last.guns!==gh){K2.last.guns=gh;el._f.guns.innerHTML=gh}
 const sh=$('#k2sh');if(sh){const S=MODEL.shields||{},off=holoNavOff(),tot=k2Shield();let s;
  if(NOSH())s='';else if(off||k2GenOff())s=`<span class="lb">${ic('i-shield','ic')}SHIELDS</span><span class="off">OFF · ${off?'NAV MODE':'GENERATOR OFF'}</span>`;
  else{const sl=k2lv(tot,50,15,'c'),fc=app.classList.contains('cview')?'':S.faces&&S.faces.length>1?'F '+S.faces.map(v=>v==null?'—':Math.round(v)).join(' · '):'ONE FACE',gen=(K2.sysRes&&K2.sysRes.groups||[]).some(g=>/shield/.test(g));
   s=`<span class="lb">${ic('i-shield','ic')}SHIELDS</span><span class="fc">${gen?`<span class="tag">${ic('i-power','ic')}GENERATOR OFF</span>`:fc}</span><span class="n" style="color:${sl==='m'?'var(--mute)':K2C[sl]}">${tot==null?'—':Math.round(tot)+'%'}</span>`}
  if(K2.last.sh!==s){K2.last.sh=s;sh.innerHTML=s}}}
function k2M(){return String(MODEL.flight.master||'').toUpperCase()}
function holoNavOff(){return k2M()==='NAV'&&!(MODEL.shields&&(MODEL.shields.bubble>0||(MODEL.shields.faces||[]).some(v=>v>0)))}
function k2GenOff(){const P=MODEL.power||{};return Object.values(P).some(v=>v===true)&&P.shield_generators!==true&&!((K2.sysRes&&K2.sysRes.groups)||[]).some(g=>/shield/.test(g))}
function k2Shield(){const S=MODEL.shields||{};if(S.bubble!=null)return S.bubble;const f=(S.faces||[]).filter(v=>v!=null);return f.length?f.reduce((a,b)=>a+b,0)/f.length:null}

/* ---------- YOU (seated) ---------- */
function k2You(){if(phone||foot)return;const pnl=document.querySelector('#page-ship .oldyou');if(!pnl)return;let el=$('#k2y');
 if(!el){pnl.insertAdjacentHTML('beforeend',`<div class="k2 k2y" id="k2y"><div class="hrow" data-al="hp">${k2lab('v-hp','HEALTH')}${k2g('vital',0,60,30)}<span class="n" data-f="hp">—</span></div><div data-f="mid"></div><div class="chips" data-f="chips"></div></div>`);
  el=$('#k2y');el._f={};el.querySelectorAll('[data-f]').forEach(e=>el._f[e.dataset.f]=e);el._g=el.querySelector('.gg');pnl.classList.add('k2you')}
 const v=VIT(),lv=k2lv(v.hp,60,30),cap=healthCap(MODEL.vitals.hpMax);k2gs(el._g,v.hp,lv==='m'?'c':lv);k2cap(el._g,cap);k2set(el._f.hp,isNaN(v.hp)?'—':v.hp+'%');el._f.hp.style.color=lv==='m'?'var(--mute)':K2C[lv];
 /* the heart rate in the YOU header is hrPill's (sc_slate) */
 const em=K2.lv||{},items=[['v-o2','O₂','o2',v.o2],['v-food','FOOD','food',v.food],['v-water','WATER','water',v.water]],quiet=K2.r&&K2.r.quiet||[];
 const grown=items.filter(i=>em[i[2]]&&quiet.indexOf(i[2])<0);
 const inj=Object.values(INJ()).filter(l=>l==='sev'||l==='mod').length;
 const mid=grown.length?grown.map(([icn,l,k,p])=>{const e=em[k]===2?'r':'a';return `<div class="k2row em em-${e}" data-al="${k}" style="grid-template-columns:84px 1fr 66px">${k2lab(icn,l,K2C[e])}${k2g(k==='water'?'liquid':'vital',0,30,15).replace('class="gg ','class="gg l-'+e+' ')}<span class="n" style="font-size:24px;color:${K2C[e]}">${isNaN(p)?'—':p+'%'}</span></div>`}).join('')
  :`<div class="inj${inj?' hurt':''}">${ic('s-suit','ic sm')}${inj?inj+' injur'+(inj>1?'ies':'y'):'No injuries'}${cap!=null?` · max ${cap}%, treat the injury`:''}</div>`;
 if(K2.last.ymid!==mid){K2.last.ymid=mid;el._f.mid.innerHTML=mid}el._f.mid.querySelectorAll('.gg').forEach((g,i)=>{const it=grown[i];if(it)k2gs(g,it[3],em[it[2]]===2?'r':'a')});
 const ring=p=>{const r=9,L=2*Math.PI*r;return `<svg class="r" viewBox="0 0 24 24"><circle cx="12" cy="12" r="${r}" fill="none" stroke="#1d4351" stroke-width="2.4"/><circle cx="12" cy="12" r="${r}" fill="none" stroke="#5be69a" stroke-width="2.4" stroke-dasharray="${isNaN(p)?0:(L*k2cl(p,0,100)/100).toFixed(1)} ${L.toFixed(1)}" transform="rotate(-90 12 12)"/></svg>`};
 const ch=items.filter(i=>grown.indexOf(i)<0).map(([icn,l,k,p])=>`<span class="vc" data-al="${k}"><span class="rg">${ring(p)}${ic(icn,'ic')}</span><b class="n" style="font-size:12px;text-shadow:none">${isNaN(p)?'—':p}</b></span>`).join('');
 if(K2.last.ych!==ch){K2.last.ych=ch;el._f.chips.innerHTML=ch}}

/* ---------- SUIT (on foot, EVA, crew seat) ---------- */
function k2SuitBuild(el){K2.last={};/* a rebuilt card is empty: every row must be written again */el.innerHTML=`<div class="hd" style="display:flex;justify-content:space-between;font-size:11px;letter-spacing:.2em;color:var(--dim)"><span class="lb" data-f="ttl">${ic('s-suit','ic')}SUIT</span><span data-f="sub" style="letter-spacing:.08em"></span></div>
 <div class="k2t hb" data-al="hr"><span class="lb" data-f="hbl">${ic('v-pulse','ic')}HEART</span><div class="big"><span class="k2beat" data-f="heart">${ic('v-hp','ic')}</span><span class="n" data-f="hr">—</span><span class="u" style="font-size:15px">bpm</span></div><div class="band" data-f="band">${HR_BANDS.map(b=>`<i style="background:${b[3]}"></i>`).join('')}</div></div>
 <div class="k2t hp" data-al="hp">${k2lab('v-hp','HEALTH')}<div class="row">${k2g('vital',0,60,30)}<span class="n" data-f="hp">—</span></div><div class="inj" data-f="inj" style="font-size:12px;margin-top:6px"></div></div>
 <div class="k2t k2msn" data-f="msn"></div><div data-f="o2"></div><div data-f="air"></div><div class="env" data-f="env"></div>
 <div class="k2row" data-al="food" style="grid-template-columns:84px 1fr 46px">${k2lab('v-food','FOOD')}${k2g('vital',0,30,15)}<span class="n" data-f="food" style="font-size:14px">—</span></div>
 <div class="k2row" data-al="water" style="grid-template-columns:84px 1fr 46px">${k2lab('v-water','WATER')}${k2g('liquid',0,30,15)}<span class="n" data-f="water" style="font-size:14px">—</span></div>
 <div data-f="rad"></div><div data-f="bdl"></div><div class="wal"><span class="lb">${ic('i-pay','ic')}WALLET</span><span><span class="n" data-f="uec">—</span><span class="u">aUEC</span></span></div>`;
 el._f={};el.querySelectorAll('[data-f]').forEach(e=>el._f[e.dataset.f]=e);el._hp=el.querySelector('.hp .gg');el._fd=el.querySelector('[data-al="food"] .gg');el._wt=el.querySelector('[data-al="water"] .gg')}
function k2Suit(){const sp=document.querySelector('.suitpanel');if(!sp)return;let el=$('#k2s');if(!el){sp.insertAdjacentHTML('beforeend','<div class="k2" id="k2s"></div>');el=$('#k2s')}
 if(!el.getClientRects().length)return;if(!el._f)k2SuitBuild(el);const F=el._f,v=VIT(),crew=seat==='crew',eva=seat==='eva',em=K2.lv||{};
 const ttl=crew?`${ic('i-seat','ic')}CREW SEAT`:`${ic('s-suit','ic')}SUIT`;if(K2.last.sttl!==ttl){K2.last.sttl=ttl;F.ttl.innerHTML=ttl}
 k2set(F.sub,crew?((SH().short||'')+' · SEATED'):eva?'EVA':'ON FOOT');
 const B=hrBand(v.hr)||[0,0,'—','#5bd1e6'];k2set(F.hr,isNaN(v.hr)?'—':String(v.hr));F.hr.style.color=B[3];F.heart.style.color=B[3];F.heart.style.setProperty('--hb',isNaN(v.hr)?'1s':(60/v.hr).toFixed(2)+'s');
 const hb=`${ic('v-pulse','ic')}HEART <b style="color:${B[3]}">${B[2]}</b>`;if(K2.last.shb!==hb){K2.last.shb=hb;F.hbl.innerHTML=hb}
 [...F.band.children].forEach((i,n)=>i.classList.toggle('on',HR_BANDS[n]===B));
 const hl=k2lv(v.hp,60,30),cap=healthCap(MODEL.vitals.hpMax);k2gs(el._hp,v.hp,hl==='m'?'c':hl);k2cap(el._hp,cap);k2set(F.hp,isNaN(v.hp)?'—':v.hp+'%');F.hp.style.color=hl==='m'?'var(--mute)':K2C[hl];
 const inj=Object.entries(INJ()).filter(([k,l])=>l==='sev'||l==='mod'),ih=inj.length?`<span style="color:#ffb347">${ic('s-suit','ic sm')} ${inj.map(([k,l])=>PART[k]+(l==='sev'?' · severe':'')).join(' · ')}</span>`:`<span style="color:var(--dim);display:flex;gap:6px;align-items:center">${ic('s-suit','ic sm')}No injuries</span>`;const ih2=ih+(cap!=null?`<div style="color:#ffb347;margin-top:3px">max ${cap}%, treat the injury</div>`:'');
 if(K2.last.sinj!==ih2){K2.last.sinj=ih2;F.inj.innerHTML=ih2}
 // oxygen: small row, big tile on the rule. Not in a seat.
 let o='';if(!crew&&!isNaN(v.o2)){const lv=em.o2,c=lv===2?'r':lv?'a':'c';
  if(lv){const rate=k2Rate(K2.S,'o2',20),left=k2Eta(k2Left(v.o2,rate));o=`<div class="k2t big2 ${lv===2?'crit':'warn'}" data-al="o2"><span class="lb" style="color:${K2C[c]}">${ic('v-o2','ic')}SUIT O₂${rate!=null&&rate<0?' · dropping '+(Math.abs(rate)*60).toFixed(1)+' %/min':''}</span><div class="row">${k2g('bubbles',12)}<span class="n" style="color:${K2C[c]}">${v.o2}%</span></div><div class="fine" style="color:${K2C[c]}">${left||''}</div></div>`}
  else o=`<div class="k2row" data-al="o2" style="grid-template-columns:84px 1fr 46px">${k2lab('v-o2','SUIT O₂')}${k2g('bubbles',12)}<span class="n" style="font-size:15px">${v.o2}%</span></div>`}
 if(K2.last.so2!==o){K2.last.so2=o;F.o2.innerHTML=o}const ob=F.o2.querySelector('.gg');if(ob)k2gs(ob,v.o2,em.o2===2?'r':em.o2?'a':'c');
 const E=envData(),air=E.breath,ah=`<div class="k2k ${air===false?'r':air?'':'off'} air"><span class="lb" style="color:inherit">${ic('v-air','ic')}${air==null?'AIR · —':air?'AIR · BREATHABLE':LIVESET().helmet?'NO AIR · HELMET REQUIRED':'NOT BREATHABLE'}</span><span class="lb" style="color:inherit">${ic('v-temp','ic')}${E.temp==null?'—':E.temp+' °C'}</span></div>`;
 const T=crew?{ok:true}:suitTempState(),V=envVerdict(E)||['',''],vc=/unknown/i.test(V[1]||'')?'n':V[0]==='bad'?'r':V[0]==='warn'?'a':V[0]==='ok'?'g':'';
 const ah2=crew?`<div class="k2env" style="border:0;padding:0">${k2Env(true)}</div>`:ah.replace(`${E.temp==null?'—':E.temp+' °C'}`,`<span style="color:${T.ok?'inherit':'#ff5468'}">${E.temp==null?'—':E.temp+' °C'}${T.ok?'':T.cold?' · BELOW SUIT LIMIT':' · ABOVE SUIT LIMIT'}</span>`)+(vc&&V[1]?`<div class="k2vt ${vc}" style="margin-top:4px">${esc(V[1])}</div>`:'');
 if(K2.last.sair!==ah2){K2.last.sair=ah2;F.air.innerHTML=ah2}
 const eh=`<span>PRESS <b${E.press!=null&&E.press<.5?' style="color:#ffb347"':''}>${E.press==null?'—':E.press.toFixed(2)}</b></span><span>GRAV <b>${E.grav==null?'—':E.grav.toFixed(1)}</b></span><span class="lb" style="letter-spacing:.08em">${ic('v-temp','ic')}<b>${isNaN(v.temp)?'—':v.temp+'°'}</b></span>`;
 if(K2.last.senv!==eh){K2.last.senv=eh;F.env.innerHTML=eh}
 [['food',el._fd,v.food],['water',el._wt,v.water]].forEach(([k,g,p])=>{const e=em[k]?(em[k]===2?'r':'a'):null;k2gs(g,p,e||(k==='water'?'c':k2lv(p,30,15)==='m'?'c':k2lv(p,30,15)));k2set(F[k],isNaN(p)?'—':p+'%');const row=g.parentNode;row.classList.toggle('em',!!e);row.classList.toggle('em-a',e==='a');row.classList.toggle('em-r',e==='r')});
 // radiation: radNow() from the beta logic. A row at any rate, a tile at warn or bad.
 const X=radNow();let rh='';if(X.rate>0){const lv=X.lv||'low',c=lv==='bad'?'r':lv==='warn'?'a':'c',rt=X.rate<10?X.rate.toFixed(1):String(Math.round(X.rate)),gw=X.max?k2cl(X.rate/X.max*100,0,100):0;
  const gauge=`<div class="gg rad l-${c}"><i class="f" style="width:${gw.toFixed(1)}%"></i><i class="nt nc" style="left:33.3%"></i><i class="nt nr" style="left:66.7%"></i></div>`;
  if(lv==='low')rh=`<div class="k2row" data-al="rad" style="grid-template-columns:84px 1fr 86px">${k2lab('v-rad','RAD')}${gauge}<span class="n" style="font-size:15px;min-width:6ch">${rt} <span class="u" style="margin:0">REM/s</span></span></div>`;
  else{const fill=X.S&&X.S.frac!=null?X.S.frac*100:null;rh=`<div class="k2t big2 ${lv==='bad'?'crit':'warn'}" data-al="rad"><span class="lb" style="color:${K2C[c]}">${ic('v-rad','ic')}RADIATION</span><div class="row">${gauge}<span class="n" style="color:${K2C[c]}">${rt}<span class="u">REM/s</span></span></div><div class="fine">${esc(radText(X))}</div>${lv==='bad'&&fill!=null?`<div class="k2row" style="grid-template-columns:84px 1fr 46px;margin-top:6px"><span class="lb" style="color:#ff5468">SUIT FILL est.</span>${k2g('bubbles',12).replace('class="gg ','class="gg l-r ')}<span class="n" style="font-size:15px;color:#ff5468">${Math.round(fill)}%</span></div>`:''}</div>`}}
 if(K2.last.srad!==rh){K2.last.srad=rh;F.rad.innerHTML=rh}const rb=F.rad.querySelector('.gg.bubbles');if(rb&&X.S)k2gs(rb,(X.S.frac||0)*100,'r');
 const bh=v.intox>=1?`<div class="k2row" data-al="bdl" style="grid-template-columns:84px 1fr">${k2lab('v-pulse','BDL')}<span style="font-size:12px;color:var(--dim)">BLOOD DRUG LEVEL <b class="n" style="font-size:15px">${Math.round(v.intox)}</b></span></div>`:'';
 if(K2.last.sbdl!==bh){K2.last.sbdl=bh;F.bdl.innerHTML=bh}
 const m=typeof PM==='function'?PM():null,mob=m&&m.obj&&m.obj.length?curObj(m):null,d=m?mDist(m):null,Pp=(MODEL.log||{}).party||{},mem=Pp.members||[];
 const mh=`<div class="k2s">${k2lab('i-contract','MISSION')}<span class="ch"><span class="k2v${m?'':' wr'}">${m?esc(m.title):'NO ACTIVE CONTRACTS'}</span>${d!=null?`<span class="k2v" style="color:var(--dim)">${d} Gm</span>`:''}</span></div>${mob?`<div class="k2vt" style="padding-left:20px">${esc(String(mob[0]||''))}</div>`:''}
  <div class="k2s">${k2lab('i-party','PARTY')}<span class="ch">${mem.length||Pp.in?(mem.length?'':'<span class="k2v">IN A PARTY</span>')+mem.slice(0,3).map(n=>`<span class="k2v">${esc(n)}</span>`).join('')+(mem.length>3?`<span class="k2v">+${mem.length-3}</span>`:'')+(Pp.near?`<span class="k2v" style="color:#5be69a">${Pp.near} near you</span>`:''):'<span class="k2v" style="color:var(--dim)">NO PARTY</span>'}</span></div>`;
 if(K2.last.smsn!==mh){K2.last.smsn=mh;F.msn.innerHTML=mh}
 k2set(F.uec,MODEL.wallet==null?'—':k2fmt(MODEL.wallet))}

/* ---------- GUNNER: your guns, ship hull, shields, flight small ---------- */
function k2GunCol(){const gp=document.querySelector('#page-ship .gunneronly');if(!gp||phone)return;let el=$('#k2g');
 if(!el){gp.insertAdjacentHTML('beforeend',`<div class="k2" id="k2g"><div class="k2t"><span class="lb" data-f="gl">${ic('i-weapon','ic')}YOUR GUNS</span><div data-f="guns"></div></div>
  <div class="k2t"><span data-f="hl">${k2lab('x-hull','SHIP HULL')}</span><div class="k2row" data-al="hull" style="grid-template-columns:1fr 96px;margin:4px 0 8px">${k2g('plates',12,70,35)}<span class="n" data-f="hull" style="font-size:36px">—</span></div>
   <div class="shq" data-al="shields"><svg width="60" height="60" viewBox="0 0 60 60"><path data-q="0" d=""/><path data-q="3" d=""/><path data-q="1" d=""/><path data-q="2" d=""/><use href="#x-ship" x="19" y="19" width="22" height="22" style="fill:none;stroke:#9fe6f3;stroke-width:1.4"/></svg>
    <div>${k2lab('i-shield','SHIELDS')}<div><span class="n" data-f="sh" style="font-size:32px">—</span></div><div class="fc" data-f="fc" style="font-size:10px;color:var(--mute)"></div></div></div></div>
  <div class="k2t fl"><div>${k2lab('x-speed','SPEED')}<div><span class="n" data-f="spd" style="min-width:4.2ch">—</span><span class="u">m/s</span></div></div><div>${k2lab('x-alt','SEA')}<div><span class="n" data-f="sea">—</span><span class="u">m</span></div></div>
   <div data-f="fl2" style="grid-column:1/3;font-size:11px;letter-spacing:.08em;color:var(--dim)"></div></div><div class="k2s" data-f="ann"></div><div class="k2env" data-f="env"></div><div class="lb" style="letter-spacing:.06em">HULL · WHOLE SHIP. TURRET AIM IN GAME.</div></div>`);
  el=$('#k2g');el._f={};el.querySelectorAll('[data-f]').forEach(e=>el._f[e.dataset.f]=e);el._g=el.querySelector('.gg');el._q=[...el.querySelectorAll('.shq path')];
  const r=25,P=a=>[30+r*Math.cos(a),30+r*Math.sin(a)],D=Math.PI/180,seg=(a0,a1)=>{const[x0,y0]=P(a0*D),[x1,y1]=P(a1*D);return `M${x0.toFixed(1)} ${y0.toFixed(1)}A${r} ${r} 0 0 1 ${x1.toFixed(1)} ${y1.toFixed(1)}`};
  // faces arrive F, B, L, R
  [[-130,-50],[50,130],[140,220],[-40,40]].forEach(([a,b],i)=>el.querySelector(`.shq path[data-q="${i}"]`).setAttribute('d',seg(a,b)))}
 if(!el.getClientRects().length)return;const F=el._f,w=MODEL.weapons||[];
 const gh=w.length?w.map(x=>{const s0=k2Gun(x),s=s0==='wait'&&k2M()==='NAV'?'nav':s0,/* NAV switches guns off, that is no fault */t={ready:'READY',wait:'NOT READY',nav:'NAV MODE',down:'OFFLINE'}[s],sub={ready:'POWERED · READY',wait:'POWERED',nav:'POWERED',down:'NO POWER'}[s];return `<div class="gun ${s}"><span class="gi">${ic('i-weapon','ic')}</span><span class="gn" title="${esc(x[0])}">${esc(x[0])}${x[1]?` <small>${x[1]}</small>`:''}</span><b class="gs">${t}</b></div>`}).join(''):'<div class="unit" style="margin-top:6px">NO GUN DATA</div>';
 if(K2.last.gg!==gh){K2.last.gg=gh;F.guns.innerHTML=gh}k2set(F.gl.lastChild,'YOUR GUNS'+(w.length?' · '+w.length:''));
 const h=MODEL.hull,hl=k2lv(h,70,35);k2gs(el._g,h,hl==='m'?'c':hl);k2set(F.hull,h==null?'—':Math.round(h)+'%');F.hull.style.color=hl==='m'?'var(--mute)':K2C[hl];
 const S=MODEL.shields||{},fc=S.faces||(S.bubble!=null?[S.bubble]:[]),nav=holoNavOff(),/* NAV turns shields off, 0 % is no damage */tot=nav?null:k2Shield(),sl=k2lv(tot,50,15,'c');
 el._q.forEach(p=>{const i=+p.dataset.q,v=nav?null:fc.length===1?fc[0]:fc[i];const c=v==null?'#24414b':v<=15?K2C.r:v<=50?K2C.a:K2C.c;p.setAttribute('stroke',c);p.setAttribute('stroke-opacity',v==null?1:(.25+.75*k2cl(v,0,100)/100).toFixed(2))});
 k2set(F.sh,nav?'OFF':tot==null?'—':Math.round(tot)+'%');F.sh.style.color=sl==='m'?'var(--mute)':K2C[sl];k2set(F.fc,fc.length>1?'F '+fc.map(v=>v==null?'—':Math.round(v)).join(' · B ').replace(' · B ',' · B ').slice(0,60):fc.length?'ONE FACE':'');if(nav)k2set(F.fc,'NAV MODE');
 else if(fc.length===4)k2set(F.fc,`F ${k2num(fc[0])} · B ${k2num(fc[1])} · L ${k2num(fc[2])} · R ${k2num(fc[3])}`);
 const f=MODEL.flight,inQ=(f.quantum||{}).state==='traveling',QV=K2.qtg=inQ?K2.qtg||{b:[],top:0}:null,qs=QV?k2QtSpeed(QV,performance.now()/1000,f.quantum.dist):null,qx=qs&&k2QtText(qs.v);
 k2set(F.spd,qx?qx[0]:f.speed==null?'—':k2fmt(f.speed));{const u=F.spd.nextElementSibling;if(u)k2set(u,qx?qx[1]:'m/s')}k2set(F.sea,k2fmt(f.alt));
 const g=groundH(f.radarAlt),ac=qs&&K2AC[qs.stage],fl=`<span class="ch" style="display:flex;flex-wrap:wrap;gap:6px 18px;align-items:center">${ac?`<b style="font-size:13px;color:${ac[0]==='up'?'#5be69a':ac[0]==='dn'?'#ffb347':'#5bd1e6'}">${ac[0]==='up'?'▲ ':ac[0]==='dn'?'▼ ':'= '}${ac[1]}</b>`:''}<span>GND <b class="n" style="font-size:15px">${g==null?'—':k2fmt(g)}</b></span><span class="lb">${ic(k2M()==='SCM'?'i-scm':'i-nav','ic')}${k2M()||'—'}</span><span class="lb">${ic('x-boost','ic')}${f.boost&&f.boost.reserves!=null?Math.round(f.boost.reserves)+'%':'—'}</span></span>`;
 if(K2.last.gfl!==fl){K2.last.gfl=fl;F.fl2.innerHTML=fl}
 const A=MODEL.ann||{},al=['hit','shld','thr','wpn','pwr'].filter(k=>A[k]==='maj'||A[k]==='min').map(k=>`<span class="k2k ${A[k]==='maj'?'r':'a'}">${k.toUpperCase()}</span>`).join('');
 const ah=k2lab('x-warn','ALERT')+'<span class="ch">'+(al||'<span class="k2k off">NONE</span>')+'</span>';if(K2.last.gan!==ah){K2.last.gan=ah;F.ann.innerHTML=ah}
 const eh=k2Env(true);if(K2.last.genv!==eh){K2.last.genv=eh;F.env.innerHTML=eh}}

/* ---------- alerts: rules from K2_MODEL_JS, drawn here ---------- */
const K2FAST={hull:1,shields:1,hp:1};
const K2AL={hull:'hull',shields:'shields',hp:'hp',o2:'o2',hr:'hr',water:'water',food:'food',h2:'h2',qt:'qt',rad:'rad',sys:'sys',suit:'suit',side:'shields'};
const K2ICON={hull:'x-hull',shields:'i-shield',hp:'v-hp',o2:'v-o2',hr:'v-pulse',water:'v-water',food:'v-food',h2:'x-h2',qt:'i-qt',rad:'v-rad',sys:'i-power',suit:'v-temp',helm:'s-helmet',side:'i-shield'};
function k2Vals(){const v=VIT(),f=MODEL.flight,n=x=>x==null||isNaN(x)?null:x,X=radNow();
 return {hull:MODEL.hull,shields:k2Shield(),hp:n(v.hp),o2:n(v.o2),hr:n(v.hr),water:n(v.water),food:n(v.food),h2:f.h2,qt:f.qt,rad:X.rate,sys:(K2.sysRes&&K2.sysRes.down.length)||0,side:K2.side?K2.side.v:null}}
function k2ValTxt(k,v){if(k==='helm')return 'REQUIRED';if(k==='suit')return K2.suit?K2.suit.val:'—';if(v==null||isNaN(v))return '—';if(k==='hr')return Math.round(v)+' bpm';if(k==='rad')return (v<10?v.toFixed(1):Math.round(v))+' REM/s';if(k==='sys')return 'FAILURE';if(k==='side')return Math.round(Math.max(0,v))+'%';if(k==='suit')return K2.suit?K2.suit.val:'—';return Math.round(v)+'%'}
const k2L=k=>k==='suit'&&K2.suit?K2.suit.head:k==='sys'&&K2.broke?K2.broke.head:k==='side'&&K2.side?{F:'FRONT',R:'RIGHT',L:'LEFT',B:'REAR'}[K2.side.k]+' SHIELD':K2_LABEL[k];
/* suit against the temperature. Seated: the planet's known range near the ground, card for the first 15 s of an
   approach, chip until takeoff. On foot: the measured temperature, card until hidden. */
function k2tn(v){return String(Math.round(v)).replace('-','−')}
function k2SuitAl(now){const f=MODEL.flight,su=K2.su=K2.su||{t0:null,off:0};
 /* on foot and on an open vehicle the suit meets the real outside temperature (vacuum reads -273.15, skipped as on EVA). The planet range is for closed cabins */
 if(seat==='foot'||seat==='eva'||MODEL.env.cabin===false&&MODEL.env.temp!=null&&MODEL.env.temp>-270){su.t0=null;su.off=0;const T=suitTempState(),R=suitRating();if(T.ok||outT==null)return null;
  return {lv:2,card:true,head:T.cold?'SUIT LIMIT · COLD':'SUIT LIMIT · HEAT',val:k2tn(outT)+' °C',chip:T.cold?'LIMIT · COLD':'LIMIT · HEAT',text:'RATED '+k2tn(R.tmin)+' TO '+k2tn(R.tmax)+' °C'}}
 const b=MODEL.env.body,A=suitAhead(b,suitRating());
 if(!A||!nearGround(groundH(f.radarAlt),f.landed)){if(su.t0!=null){if(!su.off)su.off=now;else if(now-su.off>10000){su.t0=null;su.off=0}}return null}
 su.off=0;if(su.t0==null)su.t0=now;
 return {lv:A.always?2:1,card:now-su.t0<15000,head:A.head,val:(A.k==='cold'?'TO ':'UP TO ')+k2tn(A.k==='cold'?b.min:b.max)+' °C',chip:A.k==='cold'?'LIMIT · COLD':'LIMIT · HEAT',text:A.text}}
function k2Alerts(){const now=Date.now();if(K2.at&&now-K2.at<230)return k2Place();K2.at=now;if(typeof k2LifeStep==='function')k2LifeStep();
 if(!MODEL.live){K2.r=null;K2.lv={};k2Dock(null);k2Place();return}
 K2.sysRes=k2Sys(K2.sys,{power:MODEL.power,ann:MODEL.ann,hit:!!(MODEL.ann&&MODEL.ann.hit==='maj'),master:MODEL.flight.master,landed:MODEL.flight.landed,keyAt:K2.keyAt,hull:MODEL.hull},now);K2.sys=K2.sysRes.state;
 window.K2SYS=K2.sysRes.down.length>0&&(seat==='pilot'||seat==='gunner');
 {const f=MODEL.flight,q=K2.sysRes;K2.broke=k2Broke(q.groups,{sec:q.sec,hit:q.hit,fall:q.groups.includes('engines')&&f.vsi!=null&&f.vsi<-5});const v=shieldVals();K2.side='S' in v?null:k2Side(v)}
 const val=k2Vals(),X=radNow(),dn=typeof k2Down==='function'&&k2Down();
 /* downed or dead: no cards for heart, health, oxygen and the rest of you. Hull and systems stay in a seat */
 if(dn){val.hp=val.hr=val.o2=val.water=val.food=null}
 const r=k2Step(K2.S,{seat,combat:!!combat,hull:val.hull,shields:val.shields,side:K2.side,shieldsOff:holoNavOff()||NOSH()||k2GenOff(),hp:val.hp,o2:val.o2,breathable:MODEL.env.breathable,hr:val.hr,water:val.water,food:val.food,
  h2:val.h2,qt:val.qt,radLv:dn?null:X.lv,sysDown:(seat==='pilot'||seat==='gunner')?val.sys:0,suitLv:(K2.suit=dn?null:k2SuitAl(now))?K2.suit.lv:0,suitCard:!!(K2.suit&&K2.suit.card),helmNeed:k2Helm().need},now);
 K2.S=r.state;K2.r=r;K2.lv=r.lv;K2.val=val;k2Dock(r);k2Place()}
function k2Dock(r){const host=phone?null:document.querySelector('#page-ship .msncard');const want=r?r.cards:[];
 if(phone){if(K2.dock)K2.dock.style.display='none';const h0=document.querySelector('#page-ship .msncard');if(h0)h0.classList.remove('k2cov');k2Phone(r);return}
 if(K2.pb){K2.pb.classList.remove('on');app.classList.remove('k2alert')}let d=K2.dock;if(!d){d=K2.dock=document.createElement('div');d.id='k2dock';document.body.appendChild(d);d.addEventListener('click',e=>e.stopPropagation())}
 const vis=host&&host.getClientRects().length&&want.length;d.style.display=vis?'':'none';if(host)host.classList.toggle('k2cov',!!vis);
 if(vis){const b=host.getBoundingClientRect();overBox(d,b.left+8*pageZ,b.top+8*pageZ,b.width-16*pageZ,b.height-16*pageZ)}
 for(const c of [...d.children])if(want.indexOf(c.dataset.k)<0)c.remove();
 want.forEach((k,at)=>{let c=d.querySelector(`[data-k="${k}"]`);if(!c){c=document.createElement('div');c.className='k2card enter';c.dataset.k=k;c.setAttribute('role','alert');
   c.innerHTML=`<div class="ico">${ic(K2ICON[k],'ic')}</div><div><div class="h"><span>${k2L(k)}</span><b>CRITICAL</b><button type="button" title="hide">✕</button></div><div class="v"><span class="n"></span></div><div class="bar"><i></i></div><div class="t"></div></div>`;
   c.querySelector('button').onclick=e=>{e.stopPropagation();k2Dismiss(K2.S,k,K2.val[k]);K2.at=0;k2Alerts()};d.appendChild(c);setTimeout(()=>c.classList.remove('enter'),1600)}
  c.style.order=at;const v=K2.val[k],X=radNow(),am=K2.lv[k]===1;k2set(c.querySelector('.n'),k2ValTxt(k,v));k2set(c.querySelector('.h span'),k2L(k));c.classList.toggle('a',am);k2set(c.querySelector('.h b'),am?'CAUTION':'CRITICAL');c.querySelector('.bar').style.display=k==='suit'||k==='helm'||k==='sys'?'none':'';
  c.querySelector('.bar i').style.width=(k==='sys'?100:k==='side'?k2cl(v||0,0,100):k==='hr'?k2cl(v/2,0,100):k==='rad'?k2cl(X.max?v/X.max*100:0,0,100):k2cl(v||0,0,100))+'%';
  const S=K2.sysRes||{};k2set(c.querySelector('.t'),k2CardText(k,v,k2Rate(K2.S,k,K2FAST[k]?1:20,k==='hull'||k==='shields'?5:0),{sysText:K2.broke&&K2.broke.text,radText:radText(X).replace(/^Radiation [^·]*· /,''),suitText:K2.suit&&K2.suit.text,helmText:k2Helm().t,held:K2.S.hold&&K2.S.hold.hr!=null?Date.now()/1000-K2.S.hold.hr:null}))});
 d.classList.toggle('two',want.length===2);const dh=parseFloat(d.style.height);d.classList.toggle('sm',dh<110);d.classList.toggle('xs',dh<72)}
/* brackets on the stat itself, one leader line from the first card */
function k2Place(){const host=document.querySelector('#page-ship .msncard'),d0=K2.dock;if(d0&&host&&d0.style.display!=='none'){const b=host.getBoundingClientRect();overBox(d0,b.left+8*pageZ,b.top+8*pageZ,b.width-16*pageZ,b.height-16*pageZ)}
 let L=$('#k2layer');if(!L){document.body.insertAdjacentHTML('beforeend','<div id="k2layer"><svg id="k2lead"></svg></div>');L=$('#k2layer')}
 const r=K2.r,keep=new Set();if(r&&!phone)for(const k of r.grow){const t=[...document.querySelectorAll(`#page-ship [data-al="${K2AL[k]}"]`)].find(e=>e.getClientRects().length&&!e.closest('[hidden]'));if(!t)continue;
  const b=t.getBoundingClientRect();if(!b.width)continue;keep.add(k);let e=L.querySelector(`.k2br[data-k="${k}"]`);const lv=r.lv[k]===2?'r':'a';
  if(!e){e=document.createElement('div');e.className='k2br lock';e.dataset.k=k;e.innerHTML='<i></i><i></i><i></i><i></i>';L.appendChild(e);setTimeout(()=>e.classList.remove('lock'),400)}
  if(!e.classList.contains(lv)){e.classList.remove('a','r');e.classList.add(lv)}const p=4;
  Object.assign(e.style,{left:(b.left-p)+'px',top:(b.top-p)+'px',width:(b.width+2*p)+'px',height:(b.height+2*p)+'px'})}
 L.querySelectorAll('.k2br').forEach(e=>{if(!keep.has(e.dataset.k))e.remove()});
 const svg=$('#k2lead'),d=K2.dock,k=r&&r.cards[0],c=d&&k?d.querySelector(`[data-k="${k}"]`):null,b=k?L.querySelector(`.k2br[data-k="${k}"]`):null;let h='';
 if(c&&b&&!phone&&host&&!foot){const cr=c.getBoundingClientRect(),pr=host.getBoundingClientRect(),br=b.getBoundingClientRect(),gy=pr.top-4,x0=cr.left+cr.width/2,y0=cr.top;
  let path=`M${x0.toFixed(0)} ${y0.toFixed(0)}V${gy.toFixed(0)}`,ex,ey;
  if(br.bottom<gy){ex=k2cl(x0,br.left+8,br.right-8);ey=br.bottom;path+=`H${ex.toFixed(0)}V${ey.toFixed(0)}`}
  else{const tp=b.dataset.k&&document.querySelector(`#page-ship [data-al="${K2AL[k]}"]`),pn=tp&&tp.closest('.panel'),gx=pn?pn.getBoundingClientRect().left-4:br.left-6;ex=br.left;ey=br.top+br.height/2;path+=`H${gx.toFixed(0)}V${ey.toFixed(0)}H${ex.toFixed(0)}`}
  h=`<path d="${path}"/><circle cx="${ex.toFixed(0)}" cy="${ey.toFixed(0)}" r="3.5"/><circle cx="${x0.toFixed(0)}" cy="${y0.toFixed(0)}" r="2.5"/>`}
 if(svg.innerHTML!==h)svg.innerHTML=h}
/* phone: the first card as one line under the top card */
function k2Phone(r){const pm=$('#phmain');if(!pm)return;let b=K2.pb;if(!b){b=K2.pb=document.createElement('div');b.id='k2pb';b.setAttribute('role','alert')}
 if(b.parentNode!==pm||b!==pm.children[1]){const first=pm.firstElementChild;if(first)first.insertAdjacentElement('afterend',b);else pm.appendChild(b)}
 /* over the systems strip and map header under the glance, not between rows: nothing below moves when a card comes or goes */
 {const f0=pm.querySelector('.phglance')||pm.firstElementChild;if(f0&&f0!==b){const tp=(f0.offsetTop+f0.offsetHeight+6)+'px';if(b.style.top!==tp)b.style.top=tp}}
 const k=r&&r.cards[0];b.classList.toggle('on',!!k);b.classList.toggle('a',!!k&&K2.lv[k]===1);app.classList.toggle('k2alert',!!k);if(!k)return;const v=K2.val[k];
 const h=`${ic(K2ICON[k],'ic')}<span>${k2L(k)}</span><b>${k2ValTxt(k,v)}</b><span class="t">${esc(k2CardText(k,v,k2Rate(K2.S,k,K2FAST[k]?1:20,k==='hull'||k==='shields'?5:0),{sysText:K2.broke&&K2.broke.text,suitText:K2.suit&&K2.suit.text,helmText:k2Helm().t}))}</span><button type="button">✕</button>`;
 if(b.dataset.h!==h){b.dataset.h=h;b.innerHTML=h;b.querySelector('button').onclick=()=>{k2Dismiss(K2.S,k,v);K2.at=0;k2Alerts()}}}
/* top-bar chips replace the old vital chips; downed, injured and suit temperature stay */
vitalChips=function(){const v=VIT(),out=[],r=K2.r;K2.seen=K2.seen||new Set();
 if(typeof LIFE!=='undefined'&&k2Down())return `<span class="chip v ${LIFE.st==='dead'?'g':'r'}">${LIFE.st==='dead'?'DEAD':'DOWNED'}</span>`;
 const lim=phone?(combat?1:2):r&&r.lv.sys?2:3;
 if(r){r.chips.slice(0,lim).forEach(k=>{const isNew=!K2.seen.has(k);K2.seen.add(k);const lv=r.lv[k]===2?'r':'a',q=r.quiet.indexOf(k)>=0;
   out.push(`<button type="button" class="k2chip ${lv}${q?' q':''}${K2.S.dis[k]?' hid':''}${isNew?' in':''}" data-k2c="${k}" data-short="${k2L(k)}">${k==='suit'&&K2.suit?'SUIT '+K2.suit.chip:k==='helm'?'NO HELMET':k2L(k)+' '+k2ValTxt(k,K2.val[k])}</button>`)});
  for(const k of [...K2.seen])if(!r.lv[k])K2.seen.delete(k);const more=r.order.length-Math.min(lim,r.chips.length);if(more>0)out.push(`<span class="chip v a">+${more}</span>`)}
 const inj=INJ(),rank={sev:2,mod:1},worst=Object.entries(inj).filter(([k,l])=>rank[l]).sort((a,b)=>rank[b[1]]-rank[a[1]])[0];
 if(worst)out.push(`<span class="chip v ${worst[1]==='sev'?'r':'a'}" data-vgo="you" data-short="INJ">INJURED · ${phone?PART[worst[0]].replace('LEFT ','L ').replace('RIGHT ','R '):PART[worst[0]]}</span>`);
 if(MODEL.crime>0)out.unshift(`<span class="chip v ${MODEL.crime>=3?'r':'a'}" data-short="CS ${MODEL.crime}">CRIMESTAT ${MODEL.crime}</span>`);
 return out.join('')};
document.addEventListener('click',e=>{const c=e.target.closest&&e.target.closest('[data-k2c]');if(!c||!K2.S)return;delete K2.S.dis[c.dataset.k2c];K2.at=0;k2Alerts()});
/* ---------- connection icon: colour only, panel on a tap ---------- */
function k2NetBtn(){const th=$('#threat');if(!th)return;const N=MODEL.net,V=N?netVerdict(N,netUsual()):null,cls=!N?'off':V?V.cls:'ok';
 const short=!N?'':!V||V.cls==='ok'?(N.ping==null?'':Math.round(N.ping)+' ms'):V.srv!=='ok'?'SERVER '+Math.round(N.sfps)+' FPS':N.loss>=1?'LOSS '+N.loss.toFixed(1)+'%':'PING '+Math.round(N.ping);
 let b=$('#k2net');const h=`${ic('i-ping','ic')}<b>${short}</b>`;
 if(!b||b.parentNode!==th){if(b)b.remove();const sc=$('#scrBtn');th.insertAdjacentHTML(sc?'beforeend':'beforeend',`<button type="button" class="k2net" id="k2net" title="Performance"></button>`);b=$('#k2net');if(sc)th.insertBefore(b,sc);b.onclick=e=>{e.stopPropagation();K2.net=!K2.net;if(K2.net&&SND.open){SND.open=false;sndPop()}k2NetPop()}}
 if(b.className!=='k2net '+cls)b.className='k2net '+cls;if(b.dataset.h!==h){b.dataset.h=h;b.innerHTML=h}if(K2.net)k2NetPop()}
function k2NetPop(){let p=$('#k2netpop');if(!K2.net){if(p)p.remove();return}if(!p){document.body.insertAdjacentHTML('beforeend','<div id="k2netpop" class="k2"></div>');p=$('#k2netpop');document.addEventListener('click',k2NetOut)}
 const b=$('#k2net');if(b){const r=b.getBoundingClientRect();p.style.top=(r.bottom+6)+'px';p.style.left=Math.max(8,Math.min(innerWidth-290*pageZ,r.right-270*pageZ))+'px';p.style.transformOrigin='0 0';p.style.transform=pageZ===1?'':`scale(${pageZ})`}
 const N=MODEL.net;if(!N){p.innerHTML=`<div class="lb">${ic('i-ping','ic')}PERFORMANCE</div><div style="font-size:12px;color:var(--dim);margin-top:6px">ENABLE GAME TELEMETRY DEBUG INFO IN GAME OPTIONS</div>`;return}
 const V=netVerdict(N,netUsual())||{cls:'',txt:'NO LINK DATA',link:'ok',srv:'ok'},f=(v,d=0)=>v==null?'—':v.toFixed(d),c=(l,v,u,k)=>`<div><span>${l}</span><b class="${k||''}">${v}<small> ${u}</small></b></div>`;
 p.innerHTML=`<div style="display:flex;justify-content:space-between"><span class="lb">${ic('i-ping','ic')}PERFORMANCE</span>${shardName()?`<b style="font-size:13px;letter-spacing:.06em;color:var(--hi)">${esc(shardName())}</b>`:''}</div><div style="font-size:12px;margin:6px 0 8px;color:${V.cls==='bad'?'#ff5468':V.cls==='warn'?'#ffb347':'var(--dim)'}">${V.txt}</div>
  <div class="g">${c('PING',f(N.ping),'ms',V.link)}${c('LOSS',f(N.loss,1),'%',N.loss>=5?'bad':N.loss>=1?'warn':'')}${c('SERVER',f(N.sfps),'FPS',V.srv==='ok'?'':V.srv)}${c('CLIENT',f(N.fps),'FPS')}</div><div class="srv">SHARD ${esc(N.shard||((MODEL.log||{}).server||{}).shard||'—')}<br>SERVER IP ${(()=>{const S=(MODEL.log||{}).server||{};return S.addr?esc(S.addr)+(S.port?':'+esc(S.port):''):'—'})()}</div>`}
function k2NetOut(e){const p=$('#k2netpop');if(p&&!p.contains(e.target)&&!(e.target.closest&&e.target.closest('#k2net'))){K2.net=false;k2NetPop();document.removeEventListener('click',k2NetOut)}}
/* ---------- hooks into the page ---------- */
const K2LW={pull:['PULL UP','r'],sink:['SINK RATE','a'],gear:['GEAR','a']};
function k2Low(){const f=MODEL.flight,q=(f.quantum||{}).state==='traveling';
 const bk=VK()==='gravlev',ride=bk&&VKE()==='gravlev';
 K2.low=lowAlt(K2.low,{gnd:groundH(f.radarAlt),vsi:f.vsi,speed:f.speed,gear:bk?'RETRACTED':f.gear,landed:f.landed,alt:f.alt,len:(SDIM[shipK]||[])[0]},performance.now()/1000);
 /* hover bikes have no gear: PULL UP on a fast descent in flight only */
 const w0=seat==='pilot'&&!q&&!ride?K2.low.w:null,w=bk&&w0!=='pull'?null:w0;K2.lw=w;K2.lwc=w?' lw lw-'+K2LW[w][1]:'';K2.lwt=w?K2LW[w][0]:'';
 const pa=phone&&document.querySelector('.phspd .phalt');if(!pa)return;const c='phalt'+K2.lwc;if(pa.className!==c)pa.className=c;
 let i=pa.querySelector('.lwt');if(w&&!i){i=document.createElement('i');i.className='lwt';pa.appendChild(i)}if(i)k2set(i,K2.lwt)}
hud=function(){k2Low();k2Flight();k2GunCol();k2Def();k2Alerts()};
suitHud=function(){k2Suit()};
{const r0=rings;rings=function(){r0();k2You()}}
{const t0=threat;threat=function(){t0();k2NetBtn()}}
{const p0=press;press=function(id){K2.keyAt=Date.now();return p0(id)}}
{const pr0=phoneRender;phoneRender=function(){pr0();if(K2.r)k2Phone(K2.r)}}
if(window.visualViewport)visualViewport.addEventListener('resize',()=>{layout();render()});setTimeout(()=>{layout();render()},700);
addEventListener('resize',()=>{const f=$('#k2f');if(f)f._f=null;const s=$('#k2s');if(s)s._f=null;K2.last={}});
"""

K2_FOOT_JS = r"""
/* ---------- on foot MAIN: body glance (gear at hand, ammo, suit limits) and the session card ---------- */
bodyCard=function(){const el=$('#bodyCard');if(!el||!foot)return;
 const s=INJ(),L=LIVESET(),S=gearSlots(),R=suitRating(),E=envData(),sh={h:'HEAD',t:'TORSO',la:'L ARM',ra:'R ARM',ll:'L LEG',rl:'R LEG'},word={min:'MINOR',mod:'MODERATE',sev:'SEVERE'},cc={min:'#ffb347',mod:'#ff8a3d',sev:'#ff5468'};
 const hurt=Object.keys(sh).filter(k=>s[k]&&s[k]!=='ok');
 const lamps=hurt.map(k=>`<span class="k2k ${s[k]==='sev'?'r':'a'}">${sh[k]} · ${word[s[k]]}</span>`).join('')||'<span class="k2k">NO INJURIES</span>';
 const fig=bodySvg(s,'bfig',{fill:v=>v==='ok'?'#0f2a33':cc[v]+'88',stroke:v=>v==='ok'?'#5be69a':cc[v],sw:2,glow:true});
 /* always the same four rows on one line each: drawing a gun moves nothing */
 const wr=[['HAND','s-tool',L.hand&&L.hand[0]]].concat(['Primary','Secondary','Sidearm'].map(k=>[k.toUpperCase(),k==='Sidearm'?'x-pistol':'i-weapon',L.w[k]&&L.w[k][0]]));
 const weap=wr.map(([l,icn,n])=>`<div class="k2w">${k2lab(icn,l)}<span class="k2v" title="${esc(n||'')}" style="--n:${(n||'').length}">${n?esc(n):'—'}</span></div>`).join('');
 const cell=(icn,l,n,cap)=>{if(n==null&&!cap)return '';const c=cap&&cap<=16?cap:0,f=cap?k2cl((n||0)/cap*100,0,100):0;
  return `<div class="k2row" style="grid-template-columns:minmax(0,104px) minmax(16px,1fr) auto">${k2lab(icn,l)}${c?k2g('cells',c).replace('class="gg cells"','class="gg cells l-c" data-f="'+f+'"'):cap?k2g('vital',0).replace('class="gg vital"','class="gg vital l-c" data-f="'+f+'"'):'<span></span>'}<span class="n" style="font-size:15px;white-space:nowrap">${n==null?(cap?0:'—'):n}${cap?'<small style="color:var(--mute);font-size:11px"> / '+cap+'</small>':''}</span></div>`};
 const ammo=cell('s-mag','MAGS',L.mag,S.mag)+cell('s-gren','THROWABLES',L.gren,S.gren)+cell('v-hp','MEDPENS',L.med,S.pens)+(L.oxy?cell('v-o2','OXYPENS',L.oxy,S.pens):'')+(L.pen?cell('v-hp','OTHER PENS',L.pen,S.pens):'')||'<div class="k2vt">NO LOADOUT DATA</div>';
 const lo=-120,hi=140,X=t=>k2cl((t-lo)/(hi-lo)*100,0,100),T=suitTempState(),tc=T.ok?K2C.c:K2C.r;
 const range=R.tmin==null?'<div class="k2vt">SUIT RATING UNKNOWN</div>':`<div class="k2trange"><i class="rg" style="left:${X(R.tmin)}%;width:${X(R.tmax)-X(R.tmin)}%"></i>${E.temp!=null?`<i class="mk" style="left:${X(E.temp)}%;background:${tc}"></i>`:''}</div>
   <div class="k2tl"><span>${R.tmin} °C</span><span style="color:${tc}">${E.temp==null?'OUTSIDE —':'OUTSIDE '+E.temp+' °C'}</span><span>${R.tmax} °C</span></div>`;
 const X2=radNow(),rad=R.rad!=null?`<div class="k2s" style="grid-template-columns:56px minmax(0,1fr)">${k2lab('v-rad','RAD')}<span class="ch" style="flex-wrap:wrap;column-gap:6px;row-gap:0"><span class="k2v">${fmtU(R.rad)} REM</span><span class="k2v" style="color:var(--dim)">clears ${X2.scrub?Math.round(X2.scrub):'—'}/s</span></span></div>`:'';
 const h=`<div class="ph">BODY<span class="r">${seat==='eva'?'EVA · '+esc(SH().short):seat==='crew'?'SEATED':'ON FOOT'}</span></div>
  <div class="k2 k2body"><div class="lamps2">${lamps}</div>
  <div class="bmid2"><div class="bfigw">${fig}</div><div class="bcol">
   <div class="k2t"><div class="tl">${k2lab('i-weapon','WEAPONS')}</div>${weap}</div>
   <div class="k2t"><div class="tl">${k2lab('s-mag','AMMO AND PENS')}</div>${ammo}</div>
   <div class="k2t"><div class="tl">${k2lab('s-suit','SUIT')}</div>${L.label?`<div class="k2v" style="color:var(--dim);white-space:normal;margin:-2px 0 4px">${esc(L.label)}</div>`:''}${range}${rad}</div>
  </div></div></div>`;
 if(el.dataset.h!==h){el.dataset.h=h;el.innerHTML=h;el.querySelectorAll('.gg[data-f]').forEach(g=>k2gs(g,+g.dataset.f,'c'))}};
function k2Session(){const ls=document.querySelector('#page-ship .lastship');if(!ls)return;const none=!LASTSHIP.t;ls.classList.toggle('k2none',none);let el=ls.querySelector('#k2sess');
 if(!none){if(el)el.remove();return}if(!el){ls.insertAdjacentHTML('beforeend','<div class="k2" id="k2sess"></div>');el=ls.querySelector('#k2sess')}
 const M=MODEL,dW=M.wallet!=null&&WAL0!=null?Math.round(M.wallet-WAL0):null,min=Math.round((Date.now()-T0)/60000);
 const c=(l,v,col)=>`<div><span class="lb">${l}</span><b class="n" style="font-size:20px${col?';color:'+col:''}">${v}</b></div>`;
 const h=`<div class="ph">THIS SESSION<span class="r">${min} MIN · NO SHIP</span></div><div class="k2sg">${c('aUEC',dW==null?'—':(dW>0?'+':'')+dW.toLocaleString('en-US'),dW>0?K2C.g:dW<0?K2C.a:'')}${c('DOWNED',SESS.downed)}${c('DIED',SESS.dead,SESS.dead?K2C.r:'')}${c('FLOWN',FLOWN>=1000?(FLOWN/1000).toFixed(1)+' km':Math.round(FLOWN)+' m')}</div>`;
 if(el.dataset.h!==h){el.dataset.h=h;el.innerHTML=h}}
{const s0=suitHud;suitHud=function(){s0();k2Session()}}
"""

K2_FOOT_CSS = r"""
.k2body{display:grid;grid-template-rows:auto minmax(0,1fr);gap:8px;height:calc(100% - 26px)}
.k2body .lamps2{display:flex;gap:5px;flex-wrap:wrap}
.k2body .bmid2{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:12px;min-height:0}
.k2body .bfigw{display:grid;place-items:center;min-height:0;position:relative}.k2body .bfigw canvas,.k2figs>canvas{position:absolute;inset:0;width:100%;height:100%}
.k2figs{position:relative}#dollFig.k2figs{align-self:stretch;min-height:360px;height:100%;width:100%}#dollFig.k2figs>*:not(canvas){display:none!important}.k2figs::before{content:"";position:absolute;left:15%;right:15%;top:6%;bottom:6%;background:linear-gradient(0deg,rgba(91,209,230,.16),rgba(91,209,230,0) 75%);clip-path:polygon(38% 0,62% 0,100% 100%,0 100%);pointer-events:none}.k2figs::after{content:"";position:absolute;left:18%;right:18%;bottom:3%;height:9%;border:2px solid rgba(91,209,230,.45);border-radius:50%;box-shadow:0 0 14px rgba(91,209,230,.35),inset 0 0 10px rgba(91,209,230,.25);pointer-events:none}.k2body .bfigw svg{max-height:100%;width:100%}
.k2body .bcol{display:grid;gap:8px;align-content:start;min-height:0;overflow:hidden}
.k2body .k2t{display:grid;gap:6px;padding:8px 10px}.k2body .k2t .tl{display:flex;gap:10px;align-items:center}.k2body .k2s{grid-template-columns:100px minmax(0,1fr);column-gap:10px}
.k2body .k2v{overflow:hidden;max-width:100%;white-space:normal;line-height:1.2;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical}
.k2w{display:grid;gap:2px}.k2body .bcol{container-type:inline-size}.k2body .k2w .k2v{display:block;font-size:clamp(9.5px,calc((100cqw - 46px)/var(--n,1)*1.86),12.5px);color:var(--hi);padding-left:20px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;height:15px;line-height:15px}
.k2trange{position:relative;height:12px;background:#0b2630;border:1px solid #1a4250;margin-top:4px}
.k2trange .rg{position:absolute;top:0;bottom:0;background:linear-gradient(90deg,#2c6070,#5bd1e6,#2c6070);opacity:.7}
.k2trange .mk{position:absolute;top:-5px;bottom:-5px;width:3px;margin-left:-1px;border-radius:1px}
.k2tl{display:flex;justify-content:space-between;font-size:11px;color:var(--dim);font-variant-numeric:tabular-nums}
#app.onfoot:not(.phone) .bodycard>:not(.ph):not(.k2body){display:none!important}
.lastship.k2none>:not(#k2sess){display:none!important}.lastship.k2none{opacity:1!important;border-style:solid!important}
#page-you [data-rings="full"]{display:block!important}.k2yp{display:grid;gap:9px;padding:4px 2px}.k2yp .k2row{grid-template-columns:minmax(0,1fr) auto!important;row-gap:4px}.k2yp .k2row .gg{grid-column:1/3;grid-row:2;height:10px}.k2yp .k2s{grid-template-columns:minmax(0,1fr)!important;row-gap:2px}.k2yp .k2s .ch{justify-content:flex-end}.k2yp .k2s{grid-template-columns:90px minmax(0,1fr)}
.k2msn{display:grid;gap:5px;padding:8px 10px}.k2msn .k2s{grid-template-columns:84px minmax(0,1fr)}.k2msn .k2v{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;max-width:100%}.k2msn .k2v.wr{white-space:normal}#app.onfoot:not(.phone) #page-ship .lastship{align-self:stretch}
#k2sess .k2sg{display:grid;grid-template-columns:repeat(4,1fr);gap:8px;margin-top:8px}#k2sess .lb{display:block;font-size:9px;letter-spacing:.16em;color:var(--dim)}
/* downed, dead, respawn: a card over the BODY slot (DEFENSE in a seat, top of the phone), the rest hidden or dimmed */
#k2life{position:fixed;z-index:42;display:none;container-type:inline-size;background:linear-gradient(160deg,rgba(14,30,38,.98),rgba(6,16,21,.98));border:1px solid #a8323f;overflow:hidden;box-sizing:border-box;color:var(--hi)}
#k2life.on{display:block}#k2life.dead{border-color:#3a4b52}#k2life.resp{border-color:#2b7a55;cursor:pointer}
#k2life::after{content:"";position:absolute;inset:-1px;pointer-events:none;--b:linear-gradient(var(--cc,#ff5468),var(--cc,#ff5468));background:var(--b) 0 0/14px 2px,var(--b) 0 0/2px 14px,var(--b) 100% 0/14px 2px,var(--b) 100% 0/2px 14px,var(--b) 0 100%/14px 2px,var(--b) 0 100%/2px 14px,var(--b) 100% 100%/14px 2px,var(--b) 100% 100%/2px 14px;background-repeat:no-repeat}
#k2life.dead{--cc:#6f8790}#k2life.resp{--cc:#5be69a}
#k2life .lf{position:absolute;left:0;right:0;top:0;height:56%}#k2life .lf canvas{position:absolute;inset:0;width:100%;height:100%}
#k2life .li{position:absolute;left:0;right:0;top:57%;bottom:0;padding:0 18px 12px;display:grid;gap:8px;align-content:start;overflow:hidden}
#k2life .hd{display:flex;align-items:baseline;justify-content:space-between;gap:10px}
#k2life .big{font-size:clamp(24px,min(4.6vh,10cqw),42px);font-weight:700;letter-spacing:.06em;line-height:1;color:#ff5468}#k2life.dead .big{color:#9fb3ba}#k2life.resp .big{color:#5be69a}
#k2life .clk{white-space:nowrap;font-size:clamp(18px,min(3.4vh,7cqw),30px);font-variant-numeric:tabular-nums;font-weight:600;line-height:1}#k2life .clk small{font-size:11px;color:var(--dim);letter-spacing:.14em;margin-left:6px;font-weight:400}
#k2life .row{display:grid;gap:1px;min-width:0}#k2life .lab{font-size:10px;letter-spacing:.18em;color:var(--dim)}
#k2life .val{font-size:clamp(18px,3.3vh,27px);font-weight:600;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}#k2life .val.s{font-size:15px}#k2life .sub{font-size:12px;color:var(--dim)}
#k2life .two{display:grid;grid-template-columns:1fr 1fr;gap:10px}#k2life .lost{color:#ffb347;white-space:normal}#k2life .hint{font-size:11px;color:var(--mute);letter-spacing:.08em}
#k2life.wide .lf{right:auto;width:60%;height:100%}#k2life.wide .li{left:60%;top:0;padding:28px 22px 16px 4px;align-content:center;gap:12px}#k2life.wide .hd{flex-direction:column;align-items:flex-start;gap:8px}#k2life.wide .big{font-size:clamp(30px,5.4vh,46px)}
#app.phone #k2life{position:relative;display:none;margin:6px 0;height:500px;flex:none;z-index:auto}#app.phone #k2life .lf{height:42%}#app.phone #k2life .li{top:43%;gap:6px}#app.phone #k2life .big{font-size:32px}#app.phone #k2life.on{display:block}
.k2lhide>*{visibility:hidden}.chip.v.g{border-color:#6f8790;color:#9fb3ba;background:none}
#app.k2lon #page-ship .panel.mapp{opacity:.25}#app.k2lon #page-ship .panel.suitpanel{visibility:hidden}#app.k2lon #page-ship .panel.suitpanel>*,#app.k2lon #page-ship .panel.lastship>*,#app.k2lon #page-ship .panel.oldyou>*{visibility:hidden}
#app.k2lon .airband small{visibility:hidden}#app.phone.k2lon #phmain>*:not(#k2life):not(#k2pb):not(.phdeck){opacity:.12}
"""

K2_YOU_JS = r"""
/* ---------- YOU page: vitals as gauges, suit detail ---------- */
function k2YouPage(){const host=document.querySelector('#page-you [data-rings="full"]');if(!host||!host.getClientRects().length)return;
 const v=VIT(),cap=healthCap(MODEL.vitals.hpMax),X=radNow(),row=(icn,l,p,lv,kind,txt,c,r)=>`<div class="k2row" style="grid-template-columns:90px 1fr 70px">${k2lab(icn,l)}${k2g(kind,0,c,r).replace('class="gg '+kind+'"','class="gg '+kind+' l-'+lv+'" data-p="'+(isNaN(p)?0:p)+'"')}<span class="n" style="font-size:16px">${txt}</span></div>`;
 const B=hrBand(v.hr)||[0,0,'—','#5bd1e6'],lv=(p,c,r)=>k2lv(p,c,r)==='m'?'c':k2lv(p,c,r);
 const h=`<div class="k2 k2yp">${row('v-hp','HEALTH',v.hp,lv(v.hp,60,30),'vital',isNaN(v.hp)?'—':v.hp+'%',60,30)}${cap!=null?`<div class="k2vt a">max ${cap}%, treat the injury</div>`:''}
  ${row('v-o2','O₂',v.o2,lv(v.o2,50,25),'vital',isNaN(v.o2)?'—':v.o2+'%',50,25)}${row('v-food','FOOD',v.food,lv(v.food,30,15),'vital',isNaN(v.food)?'—':v.food+'%',30,15)}${row('v-water','WATER',v.water,lv(v.water,30,15)==='g'?'c':lv(v.water,30,15),'liquid',isNaN(v.water)?'—':v.water+'%',30,15)}
  <div class="k2s">${k2lab('v-pulse','HEART')}<span class="ch"><b class="n" style="font-size:20px;color:${B[3]}">${isNaN(v.hr)?'—':v.hr}</b><span class="k2v">bpm · ${B[2]}</span></span></div>
  <div class="k2s">${k2lab('v-temp','BODY')}<span class="ch"><b class="n" style="font-size:16px">${isNaN(v.temp)?'—':v.temp+' °C'}</b></span></div>
  <div class="k2s">${k2lab('v-rad','RADIATION')}<span class="ch"><b class="n" style="font-size:16px">${X.rate==null?'—':(X.rate<10?X.rate.toFixed(1):Math.round(X.rate))+' REM/s'}</b>${X.rate>0?`<span class="k2v">${esc(radText(X).replace(/^Radiation [^·]*· /,''))}</span>`:''}</span></div>
  ${v.intox>=1?`<div class="k2s">${k2lab('v-pulse','BDL')}<span class="ch"><b class="n" style="font-size:16px">${Math.round(v.intox)}</b></span></div>`:''}</div>`;
 if(host.dataset.h!==h||!host.querySelector('.k2yp')){host.dataset.h=h;host.innerHTML=h;host.querySelectorAll('.gg[data-p]').forEach(g=>{const m=g.className.match(/l-(\w)/);k2gs(g,+g.dataset.p,m?m[1]:'c')});const hg=host.querySelector('.gg.vital');if(hg)k2cap(hg,cap)}}
{const r1=rings;rings=function(){r1();k2YouPage()}}
"""

K2_FIG_JS = r"""
/* ---------- on-foot figure: WebGL person in armor (sc_figure_meshes.bin), outline until it loads ---------- */
const FIG={m:{},req:{},bad:{},gl:null,cv:null,t0:performance.now(),last:0};
function figWeight(){const L=LIVESET(),c=G(L.core)||G(L.undersuit);const w=c&&c[2];return w==='H'?'h':w==='M'?'m':'l'}
/* real armor: one mesh per worn piece plus the bare body, all in the figure's pose (server: /api/telemetry/mesh?c=CLASS).
   Until every worn piece is in (or known missing), the generic figure for the core's weight stands in. */
const FIG_BODY='figure_body',FIG_HEAD='figure_head';
function figPieces(){const L=LIVESET();return [L.undersuit,L.legs,L.core,L.arms,L.helmet,L.backpack].filter(Boolean).map(c=>String(c).toLowerCase())}
/* bare parts under the armor: an undersuit replaces the body (no head in it), a helmet hides the bare head.
   A piece that failed to load counts as not worn. While a new piece loads the last complete figure stays. */
function figBase(){const L=LIVESET(),ok=c=>c&&!FIG.bad[String(c).toLowerCase()],h=ok(L.helmet);return ok(L.undersuit)?(h?null:FIG_HEAD):FIG_BODY}
function figMeshes(){const w='figure_'+figWeight();figLoad(w);const ps=figPieces(),base=ps.length?figBase():null;if(ps.length){figLoad(FIG_BODY);figLoad(FIG_HEAD);ps.forEach(figLoad)}
 const want=ps.filter(c=>!FIG.bad[c]),L=LIVESET();
 if(want.length&&(!base||FIG.m[base])&&want.every(c=>FIG.m[c])){const ms=(base?[FIG.m[base]]:[]).concat(want.map(c=>FIG.m[c]));
  FIG.sk=base===FIG_BODY&&L.helmet&&!FIG.bad[String(L.helmet).toLowerCase()]?FIG.m[FIG_BODY]:null;FIG.lastSk=FIG.sk;return FIG.lastMS=ms}
 if(ps.length&&FIG.lastMS&&(want.some(c=>!FIG.m[c])||base&&!FIG.m[base]&&!FIG.bad[base])){FIG.sk=FIG.lastSk;return FIG.lastMS}
 FIG.sk=null;return FIG.m[w]?[FIG.m[w]]:[]}
function figLoad(w){if(FIG.m[w]||FIG.req[w])return;FIG.req[w]=1;fetch(api('/api/telemetry/mesh?c='+encodeURIComponent(w)),{credentials:'same-origin'}).then(r=>r.ok?r.arrayBuffer():null).then(b=>{if(!b){FIG.bad[w]=1;setTimeout(()=>{delete FIG.bad[w];delete FIG.req[w]},MESH_RETRY);return}
 const d=new DataView(b);if(d.getUint32(0,true)!==0x314d484b)return;const nv=d.getUint32(4,true),nt=d.getUint32(8,true),q=[];for(let i=0;i<6;i++)q.push(d.getFloat32(12+i*4,true));
 const vo=36,pos=new Uint16Array(b,vo,nv*3);let io=vo+nv*6;io+=(4-io%4)%4;const idx=nv>65535?new Uint32Array(b,io,nt*3):new Uint16Array(b,io,nt*3);
 const bn=handSplit(pos,nv),c=[0,1,2,3,4,5].map(()=>[0,0,0,0,-9]);for(let i=0;i<nv;i++){const x=pos[i*3],p=x>>12,a=c[p]||c[0],y=pos[i*3+1]*q[1]+q[4];a[0]+=(x&4095)*q[0]+q[3];a[1]+=y;a[2]+=pos[i*3+2]*q[2]+q[5];a[3]++;if(y>a[4])a[4]=y}
 FIG.m[w]={w,bn,pos,idx,q,nv,nt,cen:c.map(a=>a[3]?[a[0]/a[3],a[1]/a[3],a[2]/a[3],a[4]]:null)};k2FigDraw(true)}).catch(()=>{setTimeout(()=>{delete FIG.req[w]},MESH_RETRY)})}
const FVS=`attribute vec3 aP;uniform vec3 uS,uO;uniform vec2 uR;uniform float uAsp,uK;varying vec3 vV;varying float vPt;varying vec3 vO;
void main(){float pt=floor(aP.x/4096.0);vec3 p=vec3(aP.x-pt*4096.0,aP.y,aP.z)*uS+uO;vO=p;vPt=pt;float x=p.x*uR.x+p.z*uR.y,z=-p.x*uR.y+p.z*uR.x,y=p.y-0.94;vV=vec3(x,y,z);
gl_Position=vec4(-x*uK*uAsp,y*uK,z*0.2,1.0);}`;
const FFS=`#extension GL_OES_standard_derivatives : enable
precision mediump float;varying vec3 vV,vO;varying float vPt;uniform vec4 uH0,uH1;uniform float uT,uB,uSk;uniform vec3 uC;
void main(){if(abs(vPt-uSk)<.5)discard;vec3 n=normalize(cross(dFdx(vV),dFdy(vV)));float l=min(1.0,abs(n.x*.45+n.y*.7+n.z*.55)),rim=1.0-abs(n.z);
float h=vPt<.5?uH0.x:vPt<1.5?uH0.y:vPt<2.5?uH0.z:vPt<3.5?uH0.w:vPt<4.5?uH1.x:vPt<5.5?uH1.y:0.;
vec3 c=vPt>5.5?mix(uC,vec3(1.,1.,1.),.5):h<.5?uC:h<1.5?vec3(1.,.7,.28):h<2.5?vec3(1.,.54,.24):vec3(1.,.33,.41);float f=h>.5?.75+.25*sin(uT*9.0+vO.y*7.0):1.0;
float beat=vPt<.5?uB*exp(-pow(length(vO.xy-vec2(0.0,1.4))*6.0,2.0)):0.0;
float k=(.3+.75*l+.35*rim*rim)*f+beat;float a=.85;if(mod(floor(gl_FragCoord.y/2.0),3.0)<.5)a*=.75;gl_FragColor=vec4(min(vec3(1.),c*k)*a,a);}`;
function figGL(cv){if(cv._g!==undefined)return cv._g;let gl=null;try{gl=cv.getContext('webgl',{alpha:true,premultipliedAlpha:true,antialias:true})}catch(e){}
 if(!gl||!gl.getExtension('OES_standard_derivatives'))return cv._g=null;const sh=(t,s)=>{const o=gl.createShader(t);gl.shaderSource(o,s);gl.compileShader(o);return gl.getShaderParameter(o,gl.COMPILE_STATUS)?o:null};
 const v=sh(gl.VERTEX_SHADER,FVS),f=sh(gl.FRAGMENT_SHADER,FFS);if(!v||!f)return cv._g=null;const p=gl.createProgram();gl.attachShader(p,v);gl.attachShader(p,f);gl.linkProgram(p);
 const u={};['uS','uO','uR','uAsp','uK','uH0','uH1','uT','uB','uC','uSk'].forEach(n=>u[n]=gl.getUniformLocation(p,n));gl.getExtension('OES_element_index_uint');return cv._g={gl,p,u,a:gl.getAttribLocation(p,'aP'),buf:null}}
const FIGPT=['t','h','la','ra','ll','rl'],FIGLV={min:1,mod:2,sev:3};
function k2FigDraw(force){const now=performance.now();if(!force&&now-FIG.last<33)return;FIG.last=now;['#bodyCard .bfigw','#dollFig'].forEach(q=>{const el=document.querySelector(q);if(el&&el.getClientRects().length)k2FigSlot(el)})}
function k2FigSlot(slot){const MS=handMeshes(figMeshes()),M=MS[0];slot.classList.add('k2figs');
 let cv=slot.querySelector('canvas.k2fig');if(!M){return}
 if(!cv){slot.querySelectorAll(':scope>svg,:scope>.fig,:scope>svg.dollsvg').forEach(e=>e.style.display='none');slot.insertAdjacentHTML('afterbegin','<canvas class="k2fig"></canvas><canvas class="k2figc"></canvas>');cv=slot.querySelector('canvas.k2fig')}
 const G2=figGL(cv);if(!G2){cv.remove();slot.querySelectorAll('svg').forEach(e=>e.style.display='');return}
 const now=performance.now(),rm=matchMedia('(prefers-reduced-motion: reduce)').matches;
 const r=cv.getBoundingClientRect(),dp=Math.min(2,devicePixelRatio||1),W=Math.round(r.width*dp),H=Math.round(r.height*dp);if(!W||!H)return;if(cv.width!==W||cv.height!==H){cv.width=W;cv.height=H}
 const gl=G2.gl,u=G2.u;gl.viewport(0,0,W,H);gl.clearColor(0,0,0,0);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);
 G2.bufs=G2.bufs||new Map();for(const [k,b] of G2.bufs)if(MS.indexOf(k)<0){gl.deleteBuffer(b.vb);gl.deleteBuffer(b.ib);G2.bufs.delete(k)}
 MS.forEach(m=>{if(!G2.bufs.has(m)){const vb=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,vb);gl.bufferData(gl.ARRAY_BUFFER,m.pos,gl.STATIC_DRAW);const ib=gl.createBuffer();gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,ib);gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,m.idx,gl.STATIC_DRAW);G2.bufs.set(m,{vb,ib})}});
 gl.useProgram(G2.p);gl.enableVertexAttribArray(G2.a);
 const t=(now-FIG.t0)/1000,hy=HAND.out===MS?HAND.yaw:[0,.7],yaw=rm?hy[0]:hy[0]+hy[1]*Math.sin(t*0.35),q=M.q,K=1.8/2.0,s=INJ(),hv=FIGPT.map(k=>FIGLV[s[k]]||0),v=VIT(),bpm=isNaN(v.hr)?0:v.hr,ph=bpm?((t*bpm/60)%1):1;
 const T=suitTempState(),X=radNow(),col=X.lv==='bad'?[1,.45,.35]:!T.ok?[1,.6,.3]:[.36,.82,.9];
 gl.uniform2f(u.uR,Math.cos(yaw),Math.sin(yaw));gl.uniform1f(u.uAsp,H/W);gl.uniform1f(u.uK,K);
 gl.uniform4f(u.uH0,hv[0],hv[1],hv[2],hv[3]);gl.uniform4f(u.uH1,hv[4],hv[5],0,0);gl.uniform1f(u.uT,rm?0:t);gl.uniform1f(u.uB,rm||!bpm?0:.6*Math.exp(-ph*7));gl.uniform3f(u.uC,col[0],col[1],col[2]);
 gl.enable(gl.DEPTH_TEST);gl.enable(gl.BLEND);gl.blendFunc(gl.ONE,gl.ONE_MINUS_SRC_ALPHA);
 MS.forEach(m=>{const b=G2.bufs.get(m),mq=m.q;gl.bindBuffer(gl.ARRAY_BUFFER,b.vb);gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,b.ib);gl.vertexAttribPointer(G2.a,3,gl.UNSIGNED_SHORT,false,0,0);gl.uniform3f(u.uS,mq[0],mq[1],mq[2]);gl.uniform3f(u.uO,mq[3],mq[4],mq[5]);gl.uniform1f(u.uSk,m===FIG.sk||FIG.sk&&m===HAND.skM?1:-9);gl.drawElements(gl.TRIANGLES,m.idx.length,m.idx instanceof Uint32Array?gl.UNSIGNED_INT:gl.UNSIGNED_SHORT,0)});
 const c2=slot.querySelector('canvas.k2figc');if(c2){if(c2.width!==W||c2.height!==H){c2.width=W;c2.height=H}const g=c2.getContext('2d');g.clearRect(0,0,W,H);g.font=(10*dp)+'px Bahnschrift,"Segoe UI",sans-serif';
  const nm={t:'TORSO',h:'HEAD',la:'L ARM',ra:'R ARM',ll:'L LEG',rl:'R LEG'},wd={1:'MINOR',2:'MODERATE',3:'SEVERE'},cc={1:'#ffb347',2:'#ff8a3d',3:'#ff5468'},used=[];let row=0;
  FIGPT.forEach((k,i)=>{const lv=hv[i],cm=MS.find(m=>m.cen[i]),c=cm&&cm.cen[i];if(!lv||!c)return;const x=c[0]*Math.cos(yaw)+c[2]*Math.sin(yaw),y=c[1]-.94,sx=(-x*K*H/W*.5+.5)*W,sy=(.5-y*K*.5)*H,out=sx>=W/2?1:-1,lx=sx+out*46*dp;row++;
   const tx=nm[k]+' · '+wd[lv],tw=g.measureText(tx).width,ty=(.5-(c[3]+.06-.94)*K*.5)*H;let tx0=out>0?Math.min(sx+6*dp,W-4*dp-tw):Math.max(sx-6*dp,4*dp+tw),ex=sx;let ly=Math.max(14*dp,ty);while(used.some(e=>e[0]===out&&Math.abs(e[1]-ly)<15*dp))ly+=15*dp;used.push([out,ly]);
   g.strokeStyle=g.fillStyle=cc[lv];g.lineWidth=dp;g.beginPath();g.arc(sx,sy,3*dp,0,7);g.fill();g.beginPath();g.moveTo(sx,sy);g.lineTo(ex,ly+3*dp);g.stroke();g.fillStyle='rgba(5,20,28,.75)';g.fillRect(out>0?tx0-2*dp:tx0-tw-2*dp,ly-11*dp,tw+4*dp,14*dp);g.fillStyle=cc[lv];g.textAlign=out>0?'left':'right';g.fillText(tx,tx0,ly)})}}
/* ---------- downed, dead, respawn ---------- */
const LIFE={S:null,st:'ok',seen:null,hist:null,ev:{},before:null,lost:null,settle:null,tap:false,f0:0,el:null,G:null,fr:null};
function k2LifeEvents(evs){const fresh=LIFE.seen==null;LIFE.seen=LIFE.seen||new Set();(evs||[]).forEach(e=>{const k=e.t+'|'+e.type;if(LIFE.seen.has(k))return;LIFE.seen.add(k);const t=String(e.type||'');
 if(fresh){LIFE.hist=t.indexOf('DOWNED')>=0?'down':t.indexOf('RESPAWN')>=0?null:t.indexOf('DEAD')>=0?'dead':LIFE.hist;return}if(t.indexOf('DOWNED')>=0)LIFE.ev.down=1;else if(t.indexOf('RESPAWN')>=0)LIFE.ev.resp=1;else if(t.indexOf('DEAD')>=0)LIFE.ev.dead=LIFE.ev.own=1})}
{const c0=countEvents;countEvents=function(evs){k2LifeEvents(evs);return c0(evs)}}
const k2Down=()=>LIFE.st==='down'||LIFE.st==='dead';
function k2LifeStep(){const v=VIT(),now=Date.now()/1000,prev=LIFE.st,lo=(MODEL.log||{}).loadout||{},n=Object.keys(lo).length;
 /* the game leaves out zeros: a vitals block without health is health 0. gravity is 0, not null, whenever the block is sent */
 const vit=MODEL.vitals&&MODEL.vitals.gravity!=null;
 /* opened while downed or dead: the last such event in the history counts while health is still 0 */
 if(LIFE.hist&&MODEL.live){if(vit&&isNaN(v.hp)||!vit&&LIFE.hist==='dead')LIFE.ev[LIFE.hist]=1;LIFE.hist=null}
 /* the game logs the emergency services notice at every death, its ACTOR_DEAD event is often missing */
 const da=(MODEL.log||{}).dead_at||0;if(LIFE.da==null)LIFE.da=da;else if(da!==LIFE.da){LIFE.da=da;if(da&&(LIFE.st==='down'||vit&&isNaN(v.hp)))LIFE.ev.dead=1}
 LIFE.S=k2Life(LIFE.S,{now,live:!!MODEL.live,vit,hp:vit?(isNaN(v.hp)?0:v.hp):null,down:!!LIFE.ev.down,dead:!!LIFE.ev.dead,resp:!!LIFE.ev.resp,ev:!!LIFE.ev.own,fight:!!combat});LIFE.ev={};
 let st=LIFE.S.st;if(st==='ok'&&n)LIFE.before=Object.assign({},lo);
 if(st==='resp'){if(st!==prev){LIFE.settle={j:'',at:now};LIFE.lost=null;LIFE.tap=false}const j=JSON.stringify(Object.keys(lo).filter(k2GearSlot).sort().map(k=>[k,lo[k]]));
  if(j!==LIFE.settle.j)LIFE.settle={j,at:now};else if(n&&LIFE.lost==null&&now-LIFE.settle.at>=3&&now-LIFE.S.t0>=12){LIFE.lost=k2Lost(LIFE.before,lo);LIFE.lostAt=now}
  if(LIFE.tap||now-LIFE.S.t0>=Math.max(20,LIFE.lost!=null?LIFE.lostAt-LIFE.S.t0+8:0)){LIFE.S.st=st='ok';LIFE.tap=false}}
 if(st!==prev){LIFE.f0=performance.now();LIFE.fr=null}LIFE.st=st;app.classList.toggle('k2lon',k2Down());k2LifeInfo()}
function k2LifeHost(){if(phone)return $('#phmain');const pg=$('#page-ship');if(!pg||!pg.getClientRects().length)return null;return foot?$('#bodyCard'):pg.querySelector('.defense')}
function k2LifeInfo(){const st=LIFE.st;let el=LIFE.el;const host=k2LifeHost();
 document.querySelectorAll('.k2lhide').forEach(e=>{if(st==='ok'||e!==host||phone)e.classList.remove('k2lhide')});
 if(st==='ok'||!host){if(el)el.classList.remove('on');return}
 if(!el){el=LIFE.el=document.createElement('div');el.id='k2life';el.setAttribute('role','alert');el.innerHTML='<div class="lf"><canvas class="lr"></canvas><canvas class="lg"></canvas></div><div class="li"></div>';
  el.addEventListener('click',e=>{e.stopPropagation();if(LIFE.st==='resp'){LIFE.tap=true;k2LifeStep()}})}
 if(phone){if(el.parentNode!==host||host.children[1]!==el){const f=host.firstElementChild;if(f)f.insertAdjacentElement('afterend',el);else host.appendChild(el)}}
 else{if(el.parentNode!==document.body)document.body.appendChild(el);host.classList.add('k2lhide')}
 el.className='on '+st+(el.classList.contains('wide')?' wide':'');const S=LIFE.S,now=Date.now()/1000,lg=MODEL.log||{},place=MODEL.place||'—',zn=zoneLabel(),mem=((lg.party||{}).members||[]);
 const fmt=s=>Math.floor(s/60)+':'+String(Math.floor(s%60)).padStart(2,'0');let h;
 if(st==='down')h=`<div class="hd"><span class="big">DOWNED</span><span class="clk">${fmt(now-S.downAt)}<small>DOWN FOR</small></span></div>
  <div class="row"><span class="lab">WHERE YOU ARE</span><span class="val">${esc(place)}</span>${zn?`<span class="sub">${esc(zn)}</span>`:''}</div>
  ${mem.length?`<div class="row"><span class="lab">PARTY</span><span class="val">${mem.slice(0,4).map(esc).join(' · ')}</span></div>`:''}
  <div class="row"><span class="lab">HEALTH · HEART</span><span class="val s"><b style="color:#ff5468">0%</b> · —</span></div>`;
 else if(st==='dead'){const d=(lg.deaths||[]).slice(-1)[0],kill=d&&d.killer&&Math.abs(now-d.t)<600?d.killer:null;
  h=`<div class="big">DEAD</div><div class="two"><div class="row"><span class="lab">KILLED BY</span><span class="val s">${esc(kill||(S.self?'THE BACKSPACE KEY':'NOT LOGGED'))}</span></div>${S.downAt!=null&&S.deadAt-S.downAt>=2?`<div class="row"><span class="lab">DOWN FOR</span><span class="val s">${fmt(S.deadAt-S.downAt)}</span></div>`:''}</div>
  <div class="two" style="grid-template-columns:minmax(0,1fr) max-content"><div class="row"><span class="lab">WHERE</span><span class="val">${esc(place)}</span>${zn?`<span class="sub">${esc(zn)}</span>`:''}</div>
  <div class="row"><span class="lab">SESSION DEATHS</span><span class="val s">${Math.max(1,SESS.dead)}</span></div></div>`}
 else{const L=LIFE.lost;h=`<div class="hd"><span class="big">BACK</span><span class="hint">TAP TO CLOSE</span></div>
  <div class="row"><span class="lab">WHERE YOU ARE</span><span class="val">${esc(place)}</span>${zn?`<span class="sub">${esc(zn)}</span>`:''}</div>
  ${L==null?'<div class="row"><span class="lab">GEAR</span><span class="val s" style="color:var(--dim)">CHECKING GEAR</span></div>':L.length?`<div class="row"><span class="lab">NOT IN YOUR LOADOUT NOW</span><span class="val s lost">${L.map(x=>esc(itemName(x[1]))).join(' · ')}</span></div>`:'<div class="row"><span class="lab">GEAR</span><span class="val s">GEAR COMPLETE</span></div>'}`}
 const li=el.querySelector('.li');if(li.dataset.h!==h){li.dataset.h=h;li.innerHTML=h}}
/* pose: every piece bent at fixed joints of the standing pose (part id in the top 4 bits of x) */
const LP={knL:[-.18,.52,-.01],knR:[.18,.52,-.01],hpL:[-.10,.93,-.02],hpR:[.10,.93,-.02],elL:[-.28,1.17,-.04],elR:[.28,1.17,-.04],shL:[-.21,1.46,0],shR:[.21,1.46,0],ws:[0,1.05,-.01],nk:[0,1.56,-.01],pv:[0,.5,0]};
const LPA={L:[-.2361,-.9583,-.1250],R:[.2361,-.9583,-.1250]},LPD=Math.PI/180;
const LPOSE={knL:[105,80],knR:[100,55],hpL:[25,75,40],hpR:[20,40,4],elL:[20,45],elR:[15,30],shL:[15,55,62],shR:[10,140,-5],ws:[32,30,0],nk:[38,25,-38]};
const lrx=a=>{const c=Math.cos(a),s=Math.sin(a);return [1,0,0,0,c,s,0,-s,c]},lrz=a=>{const c=Math.cos(a),s=Math.sin(a);return [c,s,0,-s,c,0,0,0,1]};
function lmm(A,B){const o=[];for(let c=0;c<3;c++)for(let r=0;r<3;r++){let s=0;for(let k=0;k<3;k++)s+=A[k*3+r]*B[c*3+k];o[c*3+r]=s}return o}
const lss=(a,b,x)=>{const t=Math.max(0,Math.min(1,(x-a)/(b-a)));return t*t*(3-2*t)},lmix=(a,b,t)=>a+(b-a)*t;
/* knees give way first, then the body drops on its right side */
function lifePose(f){const k=lss(0,.42,f),d=lss(.3,1,f),A=LPOSE,fl=a=>lmix(lmix(0,a[0],k),a[1],d),P={};
 P.knL=lrx(-LPD*fl(A.knL));P.knR=lrx(-LPD*fl(A.knR));P.hpL=lmm(lrx(LPD*fl(A.hpL)),lrz(LPD*A.hpL[2]*d));P.hpR=lmm(lrx(LPD*fl(A.hpR)),lrz(LPD*A.hpR[2]*d));
 P.elL=lrx(LPD*fl(A.elL));P.elR=lrx(LPD*fl(A.elR));P.shL=lmm(lrx(LPD*fl(A.shL)),lrz(LPD*A.shL[2]*d));P.shR=lmm(lrx(LPD*fl(A.shR)),lrz(LPD*A.shR[2]*d));
 P.ws=lmm(lrx(-LPD*fl(A.ws)),lrz(LPD*A.ws[2]*d));P.nk=lmm(lrx(-LPD*fl(A.nk)),lrz(LPD*A.nk[2]*d));P.g=lrz(-LPD*90*d);return P}
function lrot(p,R,c,w){if(w<=0)return p;const x=p[0]-c[0],y=p[1]-c[1],z=p[2]-c[2],q=[R[0]*x+R[3]*y+R[6]*z,R[1]*x+R[4]*y+R[7]*z,R[2]*x+R[5]*y+R[8]*z];return [lmix(p[0],q[0]+c[0],w),lmix(p[1],q[1]+c[1],w),lmix(p[2],q[2]+c[2],w)]}
function lbend(pt,p0,P){let p=p0;const y=p0[1];
 if(pt>3){const s=pt===4?'L':'R',k=LP['kn'+s],h=LP['hp'+s];p=lrot(p,P['kn'+s],k,lss(k[1]+.05,k[1]-.05,y));p=lrot(p,P['hp'+s],h,lss(h[1]+.03,h[1]-.12,y))}
 else if(pt>1){const s=pt===2?'L':'R',a=LPA[s],sh=LP['sh'+s],dd=(p0[0]-sh[0])*a[0]+(p0[1]-sh[1])*a[1]+(p0[2]-sh[2])*a[2];p=lrot(p,P['el'+s],LP['el'+s],lss(.25,.35,dd));p=lrot(p,P['sh'+s],sh,lss(-.02,.10,dd));p=lrot(p,P.ws,LP.ws,1)}
 else if(pt===1){p=lrot(p,P.nk,LP.nk,lss(1.50,1.60,y));p=lrot(p,P.ws,LP.ws,1)}else p=lrot(p,P.ws,LP.ws,lss(.98,1.20,y));
 return lrot(p,P.g,LP.pv,1)}
/* bounds of the posed figure from a sample of vertices: floor offset and middle */
function lifeFrame(ms,f){const P=lifePose(f),b=[1e9,-1e9,1e9,-1e9,1e9,-1e9];let lo=[0,0];for(const m of ms){const q=m.q,ps=m.pos,st=Math.max(7,Math.ceil(m.nv/1500));for(let i=0;i<m.nv;i+=st){const x=ps[i*3],pt=x>>12;if(m===FIG.sk&&pt===1)continue;
  const p=lbend(pt,[(x&4095)*q[0]+q[3],ps[i*3+1]*q[1]+q[4],ps[i*3+2]*q[2]+q[5]],P);if(p[1]<b[2])lo=[p[0],p[2]];for(let a=0;a<3;a++){if(p[a]<b[a*2])b[a*2]=p[a];if(p[a]>b[a*2+1])b[a*2+1]=p[a]}}}
 return {b,lo,floor:-b[2],cen:[(b[0]+b[1])/2,(b[3]-b[2])/2,(b[4]+b[5])/2]}}
const LVS=`attribute vec3 aP;uniform vec3 uS,uO;uniform mat3 uKL,uKR,uHL,uHR,uEL,uER,uSL,uSR,uW,uN,uG;uniform vec3 uCen;uniform float uFl,uYaw,uPit,uK,uAsp,uFrag,uSk;varying vec3 vV,vO;varying float vPt,vSk;
const vec3 kL=vec3(-.18,.52,-.01),kR=vec3(.18,.52,-.01),hL=vec3(-.10,.93,-.02),hR=vec3(.10,.93,-.02),eL=vec3(-.28,1.17,-.04),eR=vec3(.28,1.17,-.04),sL=vec3(-.21,1.46,0.),sR=vec3(.21,1.46,0.),wst=vec3(0.,1.05,-.01),nck=vec3(0.,1.56,-.01),pv=vec3(0.,.5,0.),aL=vec3(-.2361,-.9583,-.125),aR=vec3(.2361,-.9583,-.125);
vec3 rp(vec3 p,mat3 R,vec3 c,float w){return mix(p,c+R*(p-c),w);}
float h(vec3 p){return fract(sin(dot(floor(p*14.0),vec3(12.9898,78.233,37.719)))*43758.5453);}
void main(){float pt=floor(aP.x/4096.0);vec3 p0=vec3(aP.x-pt*4096.0,aP.y,aP.z)*uS+uO;vO=p0;vPt=pt;vSk=abs(pt-uSk)<.5?1.:0.;vec3 p=p0;float y=p0.y;
 if(pt>3.5){bool l=pt<4.5;vec3 k=l?kL:kR,hp=l?hL:hR;p=rp(p,l?uKL:uKR,k,smoothstep(k.y+.05,k.y-.05,y));p=rp(p,l?uHL:uHR,hp,smoothstep(hp.y+.03,hp.y-.12,y));}
 else if(pt>1.5){bool l=pt<2.5;vec3 s=l?sL:sR;float d=dot(p0-s,l?aL:aR);p=rp(p,l?uEL:uER,l?eL:eR,smoothstep(.25,.35,d));p=rp(p,l?uSL:uSR,s,smoothstep(-.02,.10,d));p=rp(p,uW,wst,1.);}
 else if(pt>.5){p=rp(p,uN,nck,smoothstep(1.50,1.60,y));p=rp(p,uW,wst,1.);}else{p=rp(p,uW,wst,smoothstep(.98,1.20,y));}
 p=uG*(p-pv)+pv;p.y+=uFl;p+=uFrag*vec3(h(p0)-.5,(h(p0+1.7)-.2)*.6,h(p0+3.1)-.5)*0.14;
 vec3 c=p-uCen;float x=c.x*cos(uYaw)+c.z*sin(uYaw),z=-c.x*sin(uYaw)+c.z*cos(uYaw),yy=c.y*cos(uPit)+z*sin(uPit);z=-c.y*sin(uPit)+z*cos(uPit);
 vV=vec3(x,yy,z);gl_Position=vec4(-x*uK*uAsp,yy*uK,z*0.2,1.0);}`;
const LFS=`#extension GL_OES_standard_derivatives : enable
precision mediump float;varying vec3 vV,vO;varying float vPt,vSk;uniform vec3 uC;uniform float uDis,uGrey,uBuild,uBeat;
float h(vec3 p){return fract(sin(dot(floor(p*18.0),vec3(12.9898,78.233,37.719)))*43758.5453);}
void main(){if(vSk>.5||vO.y>uBuild||h(vO)<uDis)discard;vec3 n=normalize(cross(dFdx(vV),dFdy(vV)));float l=min(1.0,abs(n.x*.45+n.y*.7+n.z*.55)),rim=1.0-abs(n.z);
 vec3 c=mix(uC,vec3(.45,.5,.52),uGrey);float beat=vPt<.5?uBeat*exp(-pow(length(vO.xy-vec2(0.0,1.4))*5.0,2.0)):0.0;float edge=uBuild<2.5?smoothstep(.06,0.0,uBuild-vO.y):0.0;
 float k=(.3+.75*l+.35*rim*rim)+beat+edge*1.5;float a=.86;if(mod(floor(gl_FragCoord.y/2.0),3.0)<.5)a*=.72;gl_FragColor=vec4(min(vec3(1.),mix(c*k,vec3(.8,1.,.9),edge*.6))*a,a);}`;
function lifeGL(cv){if(cv._g!==undefined)return cv._g;let gl=null;try{gl=cv.getContext('webgl',{alpha:true,premultipliedAlpha:true,antialias:true})}catch(e){}
 if(!gl||!gl.getExtension('OES_standard_derivatives'))return cv._g=null;gl.getExtension('OES_element_index_uint');const sh=(t,s)=>{const o=gl.createShader(t);gl.shaderSource(o,s);gl.compileShader(o);return gl.getShaderParameter(o,gl.COMPILE_STATUS)?o:null};
 const v=sh(gl.VERTEX_SHADER,LVS),f=sh(gl.FRAGMENT_SHADER,LFS);if(!v||!f)return cv._g=null;const p=gl.createProgram();gl.attachShader(p,v);gl.attachShader(p,f);gl.linkProgram(p);if(!gl.getProgramParameter(p,gl.LINK_STATUS))return cv._g=null;
 const u={};'uS uO uKL uKR uHL uHR uEL uER uSL uSR uW uN uG uCen uFl uYaw uPit uK uAsp uFrag uSk uC uDis uGrey uBuild uBeat'.split(' ').forEach(n=>u[n]=gl.getUniformLocation(p,n));return cv._g={gl,p,u,a:gl.getAttribLocation(p,'aP'),bufs:new Map()}}
/* screen point of a world point, same camera as the shader */
function lproj(p,o,W,H){const c=[p[0]-o.cen[0],p[1]-o.cen[1],p[2]-o.cen[2]],x=c[0]*Math.cos(o.yaw)+c[2]*Math.sin(o.yaw),z=-c[0]*Math.sin(o.yaw)+c[2]*Math.cos(o.yaw),y=c[1]*Math.cos(o.pit)+z*Math.sin(o.pit);return [(-x*o.k*H/W*.5+.5)*W,(.5-y*o.k*.5)*H]}
function lfitK(F,o,W,H,m){const b=F.b,fl=F.floor,ps=[];for(const x of [b[0],b[1]])for(const y of [b[2],b[3]])for(const z of [b[4],b[5]])ps.push(lproj([x,y+fl,z],Object.assign({},o,{k:1}),W,H));
 const xs=ps.map(p=>p[0]),ys=ps.map(p=>p[1]);return Math.min(W*m/(Math.max(...xs)-Math.min(...xs)),H*m/(Math.max(...ys)-Math.min(...ys)))}
function k2LifeDraw(){const st=LIFE.st,el=LIFE.el;if(st==='ok'||!el||!el.classList.contains('on'))return;
 if(!phone){const host=k2LifeHost();if(!host||!host.getClientRects().length){el.classList.remove('on');return}const r=host.getBoundingClientRect(),sp=foot&&k2Down()&&document.querySelector('#page-ship .suitpanel'),q=sp&&sp.getClientRects().length?sp.getBoundingClientRect():null;
  /* on foot the card also takes the suit column: its contents are hidden while downed or dead */
  const wd=q&&q.left>r.left?q.right-r.left:r.width;overBox(el,r.left,r.top,wd,q&&q.top>=r.bottom?q.bottom-r.top:r.height);if(el.classList.contains('wide')!==(wd/pageZ>600)){el.classList.toggle('wide',wd/pageZ>600);LIFE.fr=null}}
 const ms=figMeshes();if(!ms.length)return;const cv=el.querySelector('.lg'),rg=el.querySelector('.lr'),G=lifeGL(cv);if(!G)return;
 const rm=matchMedia('(prefers-reduced-motion: reduce)').matches,t=(performance.now()-LIFE.f0)/1000,dp=Math.min(2,devicePixelRatio||1),W=Math.round(cv.clientWidth*dp),H=Math.round(cv.clientHeight*dp);if(!W||!H)return;
 if(cv.width!==W||cv.height!==H){cv.width=W;cv.height=H;rg.width=W;rg.height=H;LIFE.fr=null}
 const resp=st==='resp',f=resp?0:st==='dead'||rm?1:lss(0,1.2,t)*1;
 if(!LIFE.fr||LIFE.fr.ms!==ms.length){const lie=lifeFrame(ms,1),stand=lifeFrame(ms,0);LIFE.fr={ms:ms.length,lie,stand,kl:lfitK(lie,{yaw:-.62,pit:.5,cen:lie.cen},W,H,.9),ks:lfitK(stand,{yaw:0,pit:.15,cen:stand.cen},W,H,.88)}}
 const R=LIFE.fr,d=lss(.3,1,f),F=f>=1?R.lie:f<=0?R.stand:lifeFrame(ms,f);
 const o={yaw:resp?(rm?0:.5*Math.sin(t*.35)):lmix(0,-.62,lss(0,.5,f)),pit:resp?.15:lmix(.15,.5,d),k:resp?R.ks:lmix(R.ks,R.kl,d),cen:[F.cen[0],resp?R.stand.cen[1]:lmix(R.stand.cen[1],R.lie.cen[1],d),F.cen[2]]};
 const g=rg.getContext('2d');g.clearRect(0,0,W,H);g.lineWidth=1.5*dp;g.strokeStyle=st==='dead'?'rgba(140,160,166,.35)':st==='down'?'rgba(255,84,104,.35)':'rgba(91,209,230,.4)';
 const rc=resp||f<=0?[F.cen[0],F.cen[2]]:[lmix(F.lo[0],F.cen[0],d),lmix(F.lo[1],F.cen[2],d)];
 const ring=r=>{g.beginPath();for(let i=0;i<=48;i++){const a=i/48*6.2832,p=lproj([rc[0]+Math.cos(a)*r,0,rc[1]+Math.sin(a)*r],o,W,H);i?g.lineTo(p[0],p[1]):g.moveTo(p[0],p[1])}g.stroke()};const rr=resp?.45:.45+.55*d;ring(rr);g.globalAlpha=.5;ring(rr*.7);g.globalAlpha=1;
 const gl=G.gl,u=G.u,P=lifePose(f);gl.viewport(0,0,W,H);gl.clearColor(0,0,0,0);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);gl.useProgram(G.p);gl.enableVertexAttribArray(G.a);
 const M3=(n,m)=>gl.uniformMatrix3fv(u[n],false,new Float32Array(m));M3('uKL',P.knL);M3('uKR',P.knR);M3('uHL',P.hpL);M3('uHR',P.hpR);M3('uEL',P.elL);M3('uER',P.elR);M3('uSL',P.shL);M3('uSR',P.shR);M3('uW',P.ws);M3('uN',P.nk);M3('uG',P.g);
 gl.uniform3f(u.uCen,o.cen[0],o.cen[1],o.cen[2]);gl.uniform1f(u.uFl,F.floor);gl.uniform1f(u.uYaw,o.yaw);gl.uniform1f(u.uPit,o.pit);gl.uniform1f(u.uK,o.k);gl.uniform1f(u.uAsp,H/W);
 const ph=(t*38/60)%1,dt=st==='dead'?(performance.now()-LIFE.f0)/1000:0;
 gl.uniform1f(u.uFrag,st==='dead'&&!rm?lss(.6,4,dt):0);gl.uniform1f(u.uDis,st==='dead'?(rm?.5:lss(.6,4.5,dt)*.75):0);gl.uniform1f(u.uGrey,st==='dead'?(rm?1:lss(.2,2.5,dt)):0);
 gl.uniform1f(u.uBuild,resp&&!rm?lss(.2,3,t)*1.95:9);gl.uniform1f(u.uBeat,st==='down'&&!rm?.55*Math.exp(-ph*5):0);const c=resp?[.36,.82,.9]:[1,.33,.41];gl.uniform3f(u.uC,c[0],c[1],c[2]);
 gl.enable(gl.DEPTH_TEST);gl.enable(gl.BLEND);gl.blendFunc(gl.ONE,gl.ONE_MINUS_SRC_ALPHA);
 for(const [k,b] of G.bufs)if(ms.indexOf(k)<0){gl.deleteBuffer(b.vb);gl.deleteBuffer(b.ib);G.bufs.delete(k)}
 for(const m of ms){let b=G.bufs.get(m);if(!b){const vb=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,vb);gl.bufferData(gl.ARRAY_BUFFER,m.pos,gl.STATIC_DRAW);const ib=gl.createBuffer();gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,ib);gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,m.idx,gl.STATIC_DRAW);b={vb,ib};G.bufs.set(m,b)}
  gl.bindBuffer(gl.ARRAY_BUFFER,b.vb);gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,b.ib);gl.vertexAttribPointer(G.a,3,gl.UNSIGNED_SHORT,false,0,0);gl.uniform3f(u.uS,m.q[0],m.q[1],m.q[2]);gl.uniform3f(u.uO,m.q[3],m.q[4],m.q[5]);gl.uniform1f(u.uSk,m===FIG.sk?1:-9);
  gl.drawElements(gl.TRIANGLES,m.idx.length,m.idx instanceof Uint32Array?gl.UNSIGNED_INT:gl.UNSIGNED_SHORT,0)}}
/* ---------- the height card as a horizon ----------
   Drawn on a canvas from the fast feed: at most 30 frames a second, only when something changed or moves,
   nothing while the page is hidden, another page is open or on the phone. Reduced motion: no moving grid, no flashing. */
const HZ={qt:{tr:false},mesh:{},mreq:{},at:0,sig:'',dist:0,d:null,grp:null,old:null,fadeAt:-1e9,G:[],ms:[],fam:null,W:0,H:0,rm:false,rmAt:0};
const hzGrp=m=>m==='ground'||m==='sea'||m==='land'?'hz':m;
function hzLoop(now){requestAnimationFrame(hzLoop);if(document.hidden||phone)return;const el=$('#k2f');if(!el||!el._alt||!el.getClientRects().length)return;
 if(now-HZ.at<33)return;const dt=Math.min(.2,(now-(HZ.at||now))/1000);HZ.at=now;
 if(now-HZ.rmAt>1000){HZ.rm=matchMedia('(prefers-reduced-motion: reduce)').matches;HZ.rmAt=now}
 const f=MODEL.flight||{},vk=VKE(),ok=hzOk,gnd=groundH(f.radarAlt),q0=f.quantum||{},Q=HZ.qt;
 /* a jump: keep the start distance, the last distance left and the destination. Ending more than 1 % short is a drop out */
 if(q0.state==='traveling'){if(!Q.tr){Q.tr=true;Q.d0=null;Q.left=null;Q.drop=null;Q.arr=null}if(ok(q0.dist)){Q.d0=Math.max(Q.d0||0,q0.dist);Q.left=q0.dist}if(q0.dest)Q.dest=q0.dest}
 else if(Q.tr){Q.tr=false;if(Q.d0&&Q.left!=null&&Q.left>Q.d0*.01)Q.drop={at:now,pct:1-Q.left/Q.d0,left:Q.left};else Q.arr={at:now,dest:Q.dest||null}}
 /* after a drop out 8 s, after an arrival 20 s: the quantum card stays up, then back to what fits */
 const drop=Q.drop&&now-Q.drop.at<8000,arr=Q.arr&&now-Q.arr.at<20000,mode=MODEL.live?(drop||arr?'space':hzHold(hzQt(vk==='bspace'&&hzOk(f.speed)?'bsp':hzMode(f,vk),f,gnd,now),now)):'none',grp=hzGrp(mode);
 const t={spd:ok(f.speed)?f.speed:0,vsi:ok(f.vsi)?f.vsi:0,gnd:ok(gnd)?Math.max(0,gnd):null,sea:ok(f.alt)?f.alt:null,hdg:ok(f.heading)?f.heading:0};
 if(grp!==HZ.grp){HZ.old=HZ.grp;HZ.grp=grp;HZ.fadeAt=HZ.old?now:-1e9;HZ.d=null}
 if(!HZ.d)HZ.d=Object.assign({},t);else{const k=1-Math.exp(-dt/.12),D=HZ.d;for(const n of ['spd','vsi','sea'])D[n]=t[n]==null||D[n]==null?t[n]:D[n]+(t[n]-D[n])*k;
  D.gnd=t.gnd==null||D.gnd==null?t.gnd:D.gnd+(t.gnd-D.gnd)*k;let dh=((t.hdg-D.hdg+540)%360)-180;D.hdg=(D.hdg+dh*k+360)%360}
 {const tv=el._alt.querySelector('.tv');HZ.bw=tv.offsetWidth||0;HZ.bh=tv.offsetHeight||0}const d=HZ.d,w8=typeof K2!=='undefined'&&K2.lw&&grp==='hz'?K2.lw:null,moving=!HZ.rm&&((grp==='hz'||grp==='veh')&&d.spd>1||grp==='space'&&q0.state==='traveling'),fade=now-HZ.fadeAt<600,flash=!!w8&&!HZ.rm;
 if(grp==='space'||grp==='bsp')HZ.G.push([now,ok(f.g)?f.g:0]);while(HZ.G.length&&now-HZ.G[0][0]>10000)HZ.G.shift();
 const cv=el._alt.querySelector('.hzc'),W=cv.clientWidth,H=cv.clientHeight;if(!W||!H)return;const dp=Math.min(2,(devicePixelRatio||1)*Math.max(1,pageZ)),rs=W!==HZ.W||H!==HZ.H||cv!==HZ.cv;/* a fullscreen change rebuilds the card: a new canvas needs its size and the card its classes, also at the same W and H */
 const q=f.quantum||{},sig=[mode,w8,Math.round(d.spd*10),Math.round(d.vsi*10),d.gnd==null?'':Math.round(d.gnd*10),d.sea==null?'':Math.round(d.sea),Math.round(d.hdg),q.spool,q.calib,q.dist,q.state,drop,arr,HZ.vs?HZ.vs.k:''].join();
 if(!rs&&!moving&&!fade&&!flash&&grp!=='space'&&grp!=='bsp'&&sig===HZ.sig)return;HZ.sig=sig;
 const t0=performance.now();if(rs){cv.width=Math.round(W*dp);cv.height=Math.round(H*dp);HZ.W=W;HZ.H=H;HZ.cv=cv}
 if(!HZ.fam)HZ.fam=getComputedStyle(el._alt.querySelector('.tv .n')).fontFamily;
 const g=cv.getContext('2d');g.setTransform(dp,0,0,dp,0,0);g.clearRect(0,0,W,H);if(moving)HZ.dist+=d.spd*dt;
 {const gg=fade&&now-HZ.fadeAt<300?HZ.old:grp;el._alt.classList.toggle('hzsp',gg==='space'||gg==='none');el._alt.classList.toggle('hzveh',gg==='veh'||gg==='bsp')}
 const draw=(G0,a)=>{g.save();g.globalAlpha=a;if(G0==='space')hzSpace(g,W,H,f,now);else if(G0==='bsp')hzBikeSpace(g,W,H,d,f,now);else if(G0==='none')hzNone(g,W,H,vk);else if(G0==='veh')hzVeh(g,W,H,d,vk,now);else hzHud(g,W,H,d,mode,w8,now);g.restore()};
 if(fade&&HZ.old){const a=(now-HZ.fadeAt)/600;draw(HZ.old,1-a);draw(grp,a)}else draw(grp,1);
 HZ.ms.push(performance.now()-t0);if(HZ.ms.length>300)HZ.ms.shift()}
function hzFont(s){return '700 '+s+'px '+HZ.fam}
function hzHatch(g,x,y,w,h,c){if(h<=0)return;g.save();g.beginPath();g.rect(x,y,w,h);g.clip();g.strokeStyle=c;g.lineWidth=1;g.beginPath();for(let k=-h;k<w+h;k+=5){g.moveTo(x+k,y+h);g.lineTo(x+k+h,y)}g.stroke();g.restore()}
function hzHud(g,W,H,d,mode,w8,now){const C='#7ff0d8',CG='rgba(127,240,216,',WC=w8?(w8==='pull'?'#ff5468':'#f2b84b'):null;
 /* right edge: climb caret scale, radar height bar, height tape. The climb number has a fixed box above the tape. */
 const vsW=9,vsX=W-vsW-3,rbW=7,rbX=vsX-4-rbW,tW=54,tX=rbX-3-tW,hz=tX-4,/* the height box has a strip of its own at the top, nothing is drawn under it */TS=8+(HZ.bh||54),cx=hz/2,top=TS+28,bot=H-46,cy=(top+bot)/2,pd=(H*.42)/20;
 const fpa=hzFpa(d.spd,d.vsi,2),hy=hzLadderY(fpa,cy,pd);
 g.save();g.beginPath();g.rect(0,0,hz,H);g.clip();
 let sk=g.createLinearGradient(0,0,0,Math.max(10,hy));sk.addColorStop(0,'rgba(6,26,34,.2)');sk.addColorStop(1,'rgba(20,82,96,.55)');g.fillStyle=sk;g.fillRect(0,0,hz,Math.max(0,Math.min(H,hy)));
 let gr=g.createLinearGradient(0,hy,0,H);gr.addColorStop(0,'rgba(30,40,30,.55)');gr.addColorStop(1,'rgba(8,14,12,.75)');g.fillStyle=gr;g.fillRect(0,Math.max(0,hy),hz,H);
 /* the ground: a perspective grid moving with speed and heading, the camera at the real radar height */
 const hc=Math.max(4,Math.min(500,d.gnd!=null?d.gnd:500)),S=hc>150?80:hc>40?30:12,foc=H*.9;
 if(hy<H){g.lineWidth=1;g.strokeStyle='rgba(127,240,216,.13)';g.beginPath();for(let n=0;n<60;n++){const z=S*(n+1)-HZ.dist%S;if(z<=0)continue;const y=hy+hc/z*foc;if(y>H)continue;if(y<hy+.6)break;g.moveTo(0,y);g.lineTo(hz,y)}
  const pan=((d.hdg/360)*S*40)%S;for(let m=-30;m<=30;m++){g.moveTo(cx,hy);g.lineTo(cx+(m*S-pan)*(H-hy)/hc,H)}g.stroke()}
 g.shadowColor=C;g.shadowBlur=6;g.strokeStyle=C;g.lineWidth=1.6;g.beginPath();g.moveTo(0,hy);g.lineTo(hz,hy);g.stroke();g.shadowBlur=0;
 /* under 2 m/s there is no flight direction to show: the ladder fades and the card says so */const al0=g.globalAlpha;if(fpa==null)g.globalAlpha=al0*.25;
 /* ladder every 5 degrees, minor ticks at 2.5, angled ends, solid above the horizon, dashed below; kept out of the corners */
 g.font=hzFont(10);g.fillStyle=C;g.lineWidth=1.3;
 for(let k=-36;k<=36;k++){const a=k*2.5;if(!a)continue;const y=hy-a*pd;if(y<top||y>bot)continue;const maj=a%5===0,lab=a%10===0;g.strokeStyle=CG+(maj?.95:.55)+')';g.setLineDash(a<0?[5,4]:[]);g.beginPath();
  if(maj){const L=lab?26:18,e=a>0?6:-6;g.moveTo(cx-13-L,y+e);g.lineTo(cx-13-L,y);g.lineTo(cx-13,y);g.moveTo(cx+13,y);g.lineTo(cx+13+L,y);g.lineTo(cx+13+L,y+e)}else{g.moveTo(cx-16,y);g.lineTo(cx-23,y);g.moveTo(cx+16,y);g.lineTo(cx+23,y)}
  g.stroke();g.setLineDash([]);if(lab){g.textAlign='right';g.fillText(Math.abs(a),cx-43,y+3.5);g.textAlign='left';g.fillText(Math.abs(a),cx+43,y+3.5)}}
 g.globalAlpha=al0;if(fpa==null&&!w8){g.fillStyle='#eafcff';g.font=hzFont(13);g.textAlign='center';g.fillText('HOVER',cx,cy+30);g.font=hzFont(10)}
 const mc=WC||C;g.shadowColor=mc;g.shadowBlur=8;g.strokeStyle=mc;g.lineWidth=2.2;g.beginPath();g.arc(cx,cy,7,0,7);g.moveTo(cx-7,cy);g.lineTo(cx-22,cy);g.moveTo(cx+7,cy);g.lineTo(cx+22,cy);g.moveTo(cx,cy-7);g.lineTo(cx,cy-15);g.stroke();g.shadowBlur=0;
 /* PULL UP, SINK RATE, GEAR: a band centred in the space between the top corner and the marker */
 if(w8){const on=HZ.rm||Math.floor(now/250)%2===0,bh=30,by=Math.round((top+cy-30)/2-bh/2);g.fillStyle=w8==='pull'?(on?'rgba(210,34,54,.92)':'rgba(140,20,34,.75)'):(on?'rgba(200,132,24,.92)':'rgba(130,86,14,.75)');g.fillRect(0,by,hz,bh);
  g.fillStyle='#fff';g.font=hzFont(22);g.textAlign='center';g.fillText(K2LW[w8][0],hz/2,by+bh/2+8);
  if(w8==='pull'){g.shadowColor='#ff5468';g.shadowBlur=10;g.strokeStyle='#ff5468';g.lineWidth=3;for(const k of [0,1]){const y=cy-26-k*14;if(y<by+bh+4)continue;g.beginPath();g.moveTo(cx-24,y+10);g.lineTo(cx,y);g.lineTo(cx+24,y+10);g.stroke()}g.shadowBlur=0}}
 /* corner readouts */
 g.textAlign='left';g.font=hzFont(11);const rd=(l,v,y,c,m)=>{const w=Math.max(g.measureText(l+' '+v).width,g.measureText(l+' '+(m||'00,000 m')).width)+10;g.fillStyle='rgba(3,14,20,.75)';g.fillRect(6,y-12,w,16);g.fillStyle='#6fb8c8';g.fillText(l,11,y);g.fillStyle=c||'#eafcff';g.fillText(v,11+g.measureText(l+' ').width,y)};
 rd('CLIMB ∠',fpa==null?'—':(fpa>0?'+':fpa<0?'−':'')+Math.abs(fpa).toFixed(1)+'°',TS+15,mc,'−00.0°');
 if(d.gnd!=null){rd('SEA',d.sea==null?'—':k2fmt(d.sea)+' m',H-12);const tt=hzTTG(d.gnd,d.vsi);if(tt!=null)rd('GROUND IN',tt.toFixed(1)+' s',H-31,tt<3?'#ff5468':tt<10?'#ffb347':null,'00.0 s')}else rd('GND','NO RADAR',H-12);
 g.restore();
 /* height tape: GND under 500 m (5 m steps under 60 m), SEA above */
 const useG=d.gnd!=null,hv=useG?d.gnd:(d.sea||0),T=hzTape(hv,useG),tt0=TS+28;
 g.fillStyle='rgba(3,14,20,.62)';g.fillRect(tX,tt0,tW,H-tt0-6);g.strokeStyle='#1d4351';g.lineWidth=1;g.strokeRect(tX+.5,tt0+.5,tW-1,H-tt0-7);
 g.save();g.beginPath();g.rect(tX,tt0,tW,H-tt0-6);g.clip();g.strokeStyle='#8fc3cf';g.fillStyle='#8fc3cf';g.font=hzFont(10);g.textAlign='right';g.beginPath();
 const span=(H/2)/T.ppx*T.step;for(let v=Math.floor((hv-span)/T.step)*T.step;v<=hv+span;v+=T.step){if(v<0)continue;const y=cy-(v-hv)/T.step*T.ppx,M=v%T.major===0;g.moveTo(tX,y);g.lineTo(tX+(M?10:5),y);if(M)g.fillText(k2fmt(v),tX+tW-4,y+3.5)}g.stroke();
 if(useG){const gy=cy+hv/T.step*T.ppx;if(gy<H){g.fillStyle='rgba(255,179,71,.16)';g.fillRect(tX,gy,tW,H);hzHatch(g,tX,gy,tW,H-gy,'rgba(255,179,71,.55)');g.strokeStyle='#ffb347';g.beginPath();g.moveTo(tX,gy);g.lineTo(tX+tW,gy);g.stroke()}}g.restore();
 /* where you are on the tape */g.fillStyle='#eafcff';g.beginPath();g.moveTo(tX-4,cy-6);g.lineTo(tX+6,cy);g.lineTo(tX-4,cy+6);g.fill();g.strokeStyle='#eafcff';g.lineWidth=1.5;g.beginPath();g.moveTo(tX+6,cy);g.lineTo(tX+tW,cy);g.stroke();g.lineWidth=1;
 /* radar height bar: the ground hatched, rising as you get lower */
 const bt=tt0,bb=H-6,bh2=bb-bt;g.strokeStyle='#3f8798';g.strokeRect(rbX+.5,bt+.5,rbW-1,bh2-1);if(d.gnd!=null){const fh=(1-Math.min(500,d.gnd)/500)*bh2;hzHatch(g,rbX,bb-fh,rbW,fh,d.gnd<50?'rgba(255,84,104,.9)':'rgba(255,179,71,.85)')}

 /* climb rate: the caret moves on its scale, the number sits in a fixed box */
 const vf=v=>Math.sign(v)*Math.min(1,Math.sqrt(Math.abs(v)/150)),vR=Math.min(cy-bt,bb-cy)-6,vy=v=>cy-vf(v)*vR;g.fillStyle='rgba(3,14,20,.65)';g.fillRect(vsX,bt,vsW,bh2);g.strokeStyle='#3f8798';g.beginPath();
 for(const v of [-150,-40,-10,-2,0,2,10,40,150]){const y=vy(v);g.moveTo(vsX+(v?5:0),y);g.lineTo(vsX+vsW,y)}g.stroke();
 const vc=WC||(mode==='land'&&d.vsi<-4?'#ffb347':'#eafcff'),yy=vy(d.vsi);g.shadowColor=vc;g.shadowBlur=6;g.fillStyle=vc;g.beginPath();g.moveTo(vsX+vsW,yy);g.lineTo(vsX-1,yy-6);g.lineTo(vsX-1,yy+6);g.fill();g.shadowBlur=0;
 const vt=(d.vsi>0?'+':d.vsi<0?'−':'')+(Math.abs(d.vsi)<10?Math.abs(d.vsi).toFixed(1):Math.round(Math.abs(d.vsi)))+' m/s';g.font=hzFont(mode==='land'?18:16);g.textAlign='right';
 g.fillStyle='rgba(3,14,20,.9)';g.fillRect(tX,TS,W-3-tX,24);g.strokeStyle=vc;g.strokeRect(tX+.5,TS+.5,W-4-tX,23);g.fillStyle=vc;g.fillText(vt,W-8,TS+18)}
/* space: the quantum drive as a targeting display, G over the last 10 s without one */
/* ground vehicles and hover bikes: the vehicle's own model from the side, standing on the slope line at its angle */
function hzVehSprite(k,w,h){const M=HZ.mesh[k];if(!M){if(!HZ.mreq[k]){HZ.mreq[k]=1;fetch(api('/api/telemetry/mesh?c='+encodeURIComponent(k)),{credentials:'same-origin'}).then(r=>r.ok?r.arrayBuffer():null).then(b=>{const m=b&&holoMeshParse(b);if(m)HZ.mesh[k]=m;else throw 0;HZ.sig=''}).catch(()=>{HZ.mreq[k]=2;setTimeout(()=>{delete HZ.mreq[k]},MESH_RETRY)})}return null}
 const dk=k+w+'x'+h+'@'+(devicePixelRatio||1);if(HZ.vs&&HZ.vs.k===dk)return HZ.vs;const q=M.q,P=M.pos;let z0=1e9,z1=-1e9,y0=1e9,y1=-1e9;
 for(let i=0;i<M.nv;i++){const y=P[i*3+1]*q[1]+q[4],z=P[i*3+2]*q[2]+q[5];if(z<z0)z0=z;if(z>z1)z1=z;if(y<y0)y0=y;if(y>y1)y1=y}
 const sc=Math.min(w/(z1-z0),h/(y1-y0)),cw=Math.ceil((z1-z0)*sc)+4,ch=Math.ceil((y1-y0)*sc)+4,dp=Math.min(2,devicePixelRatio||1),c=document.createElement('canvas');c.width=cw*dp;c.height=ch*dp;
 const g=c.getContext('2d');g.scale(dp,dp);g.globalCompositeOperation='lighter';g.fillStyle='rgba(91,209,230,.07)';const I=M.idx,X=j=>(P[j*3+2]*q[2]+q[5]-z0)*sc+2,Y=j=>(y1-(P[j*3+1]*q[1]+q[4]))*sc+2;
 for(let t=0;t<M.nt;t++){const a=I[t*3],b=I[t*3+1],e=I[t*3+2];g.beginPath();g.moveTo(X(a),Y(a));g.lineTo(X(b),Y(b));g.lineTo(X(e),Y(e));g.fill()}
 return HZ.vs={k:dk,c,cw,ch,sc}}
function hzVeh(g,W,H2,d,vk,now){const H=H2,C='#7ff0d8',tW=54,tX=W-12-tW,hz=tX-6,cx=hz*.46,cy=H*.76,fp0=hzFpa(d.spd,d.vsi,3),fpa=fp0!=null&&Math.abs(fp0)>50?null:fp0,/* a bike rising on the spot is no slope */a=Math.max(-45,Math.min(45,(fpa||0)*1.5))*Math.PI/180;
 g.save();g.beginPath();g.rect(0,0,hz,H);g.clip();let sk=g.createLinearGradient(0,0,0,H);sk.addColorStop(0,'rgba(6,26,34,.2)');sk.addColorStop(1,'rgba(20,82,96,.45)');g.fillStyle=sk;g.fillRect(0,0,hz,H);
 const dx=Math.cos(a)*hz,dy=Math.sin(a)*hz;g.fillStyle='rgba(255,179,71,.10)';g.beginPath();g.moveTo(cx-dx,cy+dy);g.lineTo(cx+dx,cy-dy);g.lineTo(cx+dx,H);g.lineTo(cx-dx,H);g.fill();
 g.save();g.beginPath();g.moveTo(cx-dx,cy+dy);g.lineTo(cx+dx,cy-dy);g.lineTo(cx+dx,H+hz);g.lineTo(cx-dx,H+hz);g.clip();hzHatch(g,0,0,hz,H,'rgba(255,179,71,.16)');g.restore();
 /* distance marks along the slope, moving with the speed */
 g.strokeStyle='#ffb347';g.shadowColor='#ffb347';g.shadowBlur=6;g.lineWidth=1.6;g.beginPath();g.moveTo(cx-dx,cy+dy);g.lineTo(cx+dx,cy-dy);g.stroke();g.shadowBlur=0;
 g.lineWidth=1;g.beginPath();const st=24,o=HZ.dist*3%st;for(let s0=-hz;s0<hz;s0+=st){const s1=s0-o,x=cx+Math.cos(a)*s1,y=cy-Math.sin(a)*s1;g.moveTo(x,y);g.lineTo(x+Math.sin(a)*6,y+Math.cos(a)*6)}g.stroke();
 /* the vehicle: its model when the game files have it, else a drawn shape. The lowest point sits on the line, a hover bike at its height */
 const k=typeof shipK!=='undefined'?shipK:'',sp=k?hzVehSprite(k,hz*.7,H*.34):null,agl=vk==='gravlev'&&d.gnd!=null?d.gnd:0;
 g.save();g.translate(cx,cy);g.rotate(-a);
 if(sp){const lift=Math.min(H*.25,agl*sp.sc);g.shadowColor=C;g.shadowBlur=10;g.drawImage(sp.c,-sp.cw/2,-sp.ch-lift,sp.cw,sp.ch);g.shadowBlur=0;if(lift>2){g.strokeStyle='rgba(127,240,216,.5)';g.setLineDash([3,3]);g.beginPath();g.moveTo(0,0);g.lineTo(0,-lift);g.stroke();g.setLineDash([])}}
 /* the drawn shape only when the game files have no model. While it loads: the ground line alone */
 else if(HZ.mreq[k]===2||!k){g.strokeStyle='#5be69a';g.lineWidth=2;g.shadowColor='#5be69a';g.shadowBlur=6;if(vk==='gravlev'){g.beginPath();g.moveTo(-26,-14);g.lineTo(20,-14);g.lineTo(28,-6);g.lineTo(-28,-6);g.closePath();g.stroke()}else{g.strokeRect(-26,-20,52,12);g.beginPath();g.arc(-15,-5,5,0,7);g.moveTo(20,-5);g.arc(15,-5,5,0,7);g.stroke()}g.shadowBlur=0}
 g.restore();
 /* the slope itself is only in the row below the card */
 g.textAlign='left';g.font=hzFont(11);
 if(vk==='gravlev'&&d.gnd!=null&&d.sea!=null){const t='ABOVE GND',v=(d.gnd<10?d.gnd.toFixed(1):Math.round(d.gnd))+' m',w2=g.measureText(t+' 000 m').width+10;g.fillStyle='rgba(3,14,20,.75)';g.fillRect(6,H-24,w2,16);g.fillStyle='#6fb8c8';g.fillText(t,11,H-12);g.fillStyle='#eafcff';g.fillText(v,11+g.measureText(t+' ').width,H-12)}
 g.restore();
 /* elevation tape */
 const bk=vk==='gravlev'&&d.gnd!=null&&d.sea==null;if(!bk&&d.sea==null)return; /* no height at all: no tape */
 const hv=bk?d.gnd:d.sea||0,T=hzTape(hv,hv<500),t0=8,cy2=30+(HZ.bh||50)/2;g.fillStyle='rgba(3,14,20,.62)';g.fillRect(tX,t0,tW,H-t0-6);g.strokeStyle='#1d4351';g.strokeRect(tX+.5,t0+.5,tW-1,H-t0-7);
 g.save();g.beginPath();g.rect(tX,t0,tW,H-t0-6);g.clip();g.strokeStyle='#8fc3cf';g.fillStyle='#8fc3cf';g.font=hzFont(10);g.textAlign='right';g.beginPath();const span=(H/2)/T.ppx*T.step;
 for(let v=Math.floor((hv-span)/T.step)*T.step;v<=hv+span;v+=T.step){if(v<0)continue;const y=cy2-(v-hv)/T.step*T.ppx,Mj=v%T.major===0;g.moveTo(tX,y);g.lineTo(tX+(Mj?10:5),y);if(Mj)g.fillText(k2fmt(v),tX+tW-4,y+3.5)}g.stroke();g.restore()}
function hzSpace(g,W,H,f,now){const q=f.quantum||{},Q=HZ.qt,st=(typeof qtReady==='function'?qtReady(q,f.master):null)||{},cx=W/2,cy=H*.47,R=Math.min(W*.4,H*.34),ok=hzOk;
 const ring=(r,a,col,lw,glow)=>{if(a<=0)return;g.strokeStyle=col;g.lineWidth=lw;if(glow){g.shadowColor=col;g.shadowBlur=glow}g.beginPath();g.arc(cx,cy,r,-Math.PI/2,-Math.PI/2+Math.min(1,a)*6.2832);g.stroke();g.shadowBlur=0};
 const ticks=r=>{g.strokeStyle='#3f8798';g.lineWidth=1;g.beginPath();for(let a=0;a<72;a++){const r2=r+(a%6?5:10),th=a/72*6.2832;g.moveTo(cx+Math.cos(th)*r,cy+Math.sin(th)*r);g.lineTo(cx+Math.cos(th)*r2,cy+Math.sin(th)*r2)}g.stroke()};
 const txt=(t,x,y,s,c,al)=>{g.font=hzFont(s);g.fillStyle=c;g.textAlign=al||'center';g.fillText(t,x,y)},lab=(t,x,y,al)=>txt(t,x,y,10,'#6fb8c8',al);
 for(let i=0;i<40;i++){g.fillStyle='rgba(160,210,225,'+(.12+((i*7)%5)/14)+')';g.fillRect((i*97.3)%W,(i*53.1)%H,1.2,1.2)}
 const mmss=s=>Math.floor(s/60)+':'+String(Math.floor(s%60)).padStart(2,'0'),gm=m=>(m/1e9).toFixed(2)+' Gm';
 /* dropped out of a jump: how far it got */
 if(Q.drop&&now-Q.drop.at<8000){g.strokeStyle='rgba(255,179,71,.18)';g.lineWidth=7;g.beginPath();g.arc(cx,cy,R,0,7);g.stroke();ring(R,Q.drop.pct,'#ffb347',7,8);ticks(R+6);
  txt('QT INTERRUPTED',cx,24,15,'#ffb347');txt(Math.round(Q.drop.pct*100)+' %',cx,cy+8,32,'#eafcff');lab('COMPLETE',cx,cy+26);lab('REMAINING',12,H-28,'left');txt(gm(Q.drop.left),12,H-10,14,'#ffb347','left');return}
 /* the jump: streaks from the centre, progress around the edge, time left the biggest number */
 if(st.k==='travel'){const d0=Q.d0,pc=d0&&ok(q.dist)&&d0>q.dist*1.02?Math.max(0,Math.min(1,1-q.dist/d0)):null;
  if(!HZ.rm){const T=now/1000;g.lineCap='round';for(let i=0;i<44;i++){const a=i*2.399,u=(T*.9+i*.137)%1,r1=R*.18+u*R*.95,l=6+u*u*26;g.strokeStyle='rgba(190,170,255,'+(.15+.55*u)+')';g.lineWidth=1+u*1.2;g.beginPath();g.moveTo(cx+Math.cos(a)*r1,cy+Math.sin(a)*r1);g.lineTo(cx+Math.cos(a)*(r1+l),cy+Math.sin(a)*(r1+l));g.stroke()}g.lineCap='butt'}
  g.strokeStyle='rgba(157,140,255,.2)';g.lineWidth=7;g.beginPath();g.arc(cx,cy,R,0,7);g.stroke();if(pc!=null)ring(R,pc,'#9d8cff',7,10);ticks(R+6);
  g.fillStyle='rgba(3,12,17,.72)';g.beginPath();g.arc(cx,cy,R*.62,0,7);g.fill();
  txt(q.dest||Q.dest||'DESTINATION UNKNOWN',cx,24,15,'#eafcff');lab('TIME TO ARRIVAL',cx,cy-22);txt(ok(q.eta)?mmss(q.eta):'—',cx,cy+12,34,'#b9a8ff');if(pc!=null)txt(Math.round(pc*100)+' % COMPLETE',cx,cy+32,13,'#9d8cff');
 lab('REMAINING',12,H-28,'left');txt(ok(q.dist)?gm(q.dist):'—',12,H-10,15,'#eafcff','left');hzAltSmall(g,f,W-12,H-9,'right');return}
 /* spool and calibration: outer and inner ring, the reticle closes in as calibration rises */
 /* no target yet: where to go instead of full rings */
 if((st.k==='target'||st.k==='spool')&&!((q.calib||0)>0)){hzNav(g,W,H,f,now,st);return}
 if(st.k&&st.k!=='off'){const sp=Math.max(0,Math.min(1,q.spool||0)),ca=Math.max(0,Math.min(1,q.calib||0)),rd=st.k==='ready',cool=st.k==='cool',P=rd?'#5be69a':'#9d8cff',C=rd?'#5be69a':'#5bd1e6';
  g.strokeStyle='rgba(157,140,255,.18)';g.lineWidth=7;g.beginPath();g.arc(cx,cy,R,0,7);g.stroke();g.strokeStyle='rgba(91,209,230,.16)';g.lineWidth=4;g.beginPath();g.arc(cx,cy,R*.78,0,7);g.stroke();
  ring(R,cool?sp:sp,P,7,8);ring(R*.78,ca,C,4,8);ticks(R+6);
  const gp=8+R*.5*(1-ca),bl=10;g.strokeStyle=rd?'#5be69a':'#eafcff';g.lineWidth=2;g.beginPath();for(const [sx,sy] of [[-1,-1],[1,-1],[1,1],[-1,1]]){const x=cx+sx*gp,y=cy+sy*gp;g.moveTo(x,y-sy*bl);g.lineTo(x,y);g.lineTo(x-sx*bl,y)}g.stroke();
  g.fillStyle=rd?'#5be69a':'#eafcff';g.beginPath();g.arc(cx,cy,2,0,7);g.fill();
  const title=cool?(Q.arr&&Q.arr.dest&&now-Q.arr.at<600000?'ARRIVED · '+Q.arr.dest:'COOLDOWN'):st.k==='spool'?'SPOOLING':st.k==='target'?'NO TARGET':st.k==='align'?'ALIGNING':'TARGET SET';
  txt(title,cx,24,14,'#eafcff');if(rd&&seat!=='pilot'){/* the pilot gets the JUMP button there */g.shadowColor='#5be69a';g.shadowBlur=10;txt('READY',cx,cy+R*.42,15,'#5be69a');txt('TO JUMP',cx,cy+R*.42+16,11,'#5be69a');g.shadowBlur=0}else if(cool)lab('COOLDOWN',cx,cy+R+22);else{/* what is still missing, in the middle where JUMP will be */const miss=st.k==='spool'?'SPOOLING':st.k==='target'?'ALIGN TO TARGET':st.k==='calib'?'CALIBRATING':st.k==='align'?'ALIGNING':'';if(miss)txt(miss,cx,cy+R*.6,12,'#eafcff')}
  lab('SPOOL',12,H-30,'left');const pc=v=>v>=1?100:Math.min(99,Math.floor(v*100));txt(pc(sp)+' %',12,H-9,20,P,'left');lab('CALIB',W-12,H-30,'right');txt(pc(ca)+' %',W-12,H-9,20,C,'right');hzAltSmall(g,f,cx,H-9,'center');return}
 /* no quantum target: G over the last 10 s */
 const y=v=>H-18-Math.min(9,Math.max(0,v))/9*(H-50);g.strokeStyle='#173a47';g.lineWidth=1;g.beginPath();for(const v of [0,3,6,9]){g.moveTo(10,y(v));g.lineTo(W-10,y(v))}g.stroke();
 g.strokeStyle='#5bd1e6';g.lineWidth=2;g.beginPath();HZ.G.forEach((p,i)=>{const x=10+(p[0]-(now-10000))/10000*(W-20);i?g.lineTo(x,y(p[1])):g.moveTo(x,y(p[1]))});g.stroke();
 g.fillStyle='#6fb8c8';g.font=hzFont(10);g.textAlign='right';g.fillText('G · LAST 10 S',W-10,20);g.textAlign='left';g.fillText('IN SPACE',10,20)}
/* no flight data. A vehicle known only from its seat stands dimmed on a flat line */
/* the kind the flight column shows: a hover bike in flight or in space shows like a ship */
const K2BK={m:null,c:null,at:0};
function VKE(){const v=VK();if(v!=='gravlev')return v;const m=hzBike(K2BK,MODEL.flight,Date.now());return m==='ride'?'gravlev':m==='space'?'bspace':'space'}
/* a hover bike in space: its model floats over a few stars, streaks grow with speed, no tilt (no attitude is sent).
   The G of the last 10 s runs along the bottom, the box top right holds G */
function hzBikeSpace(g,W,H,d,f,now){const bw=(HZ.bw||90)+24,cx=(W-bw)/2+8,cy=H*.46;
 g.fillStyle='rgba(234,252,255,.55)';let r=7;for(let i=0;i<44;i++){r=(r*9301+49297)%233280;const x=r/233280*W;r=(r*9301+49297)%233280;const y=r/233280*(H-40);g.fillRect(x,y,i%7?1:1.6,i%7?1:1.6)}
 const sp=shipK?hzVehSprite(shipK,(W-bw)*.72,H*.34):null,v=d.spd||0;
 if(!HZ.rm&&v>1){const L=Math.min(W*.45,12+v*.9),st=Math.max(30,W*.08),o=now*v*.004%st;g.lineWidth=1.2;
  for(let i=0;i<9;i++){const y=cy-H*.13+i*H*.033,x0=cx-(sp?sp.cw*.35:30)-((i*37)%st)-o;const gr=g.createLinearGradient(x0,0,x0-L,0);gr.addColorStop(0,'rgba(127,240,216,.5)');gr.addColorStop(1,'rgba(127,240,216,0)');g.strokeStyle=gr;g.beginPath();g.moveTo(x0,y);g.lineTo(x0-L,y);g.stroke()}}
 if(sp){g.shadowColor='#7ff0d8';g.shadowBlur=10;g.drawImage(sp.c,cx-sp.cw/2,cy-sp.ch/2,sp.cw,sp.ch);g.shadowBlur=0}
 const G=HZ.G,t1=now,y0=H-8,gh=26,mx=Math.max(2,...G.map(p=>p[1]));g.fillStyle='rgba(3,14,20,.6)';g.fillRect(0,y0-gh-14,W,gh+22);
 g.font=hzFont(10);g.textAlign='left';g.fillStyle='#6fb8c8';g.fillText('G · LAST 10 S',10,y0-gh-3);
 if(G.length>1){g.strokeStyle='#ffb347';g.lineWidth=1.4;g.beginPath();G.forEach(([t,v2],i)=>{const x=W-10-(t1-t)/10000*(W-20),y=y0-Math.min(1,v2/mx)*gh;i?g.lineTo(x,y):g.moveTo(x,y)});g.stroke()}}
/* a seat without a vehicle block. Leaving a ship sends seconds of that: the ship that just sent data isn't a vehicle without data */
function k2NoData(){const S=MODEL.ship,now=Date.now();if(!S)return false;if(!S.noData){K2.nds={cls:S.cls,at:now};return false}const v=K2.nds;/* the seat names the base class (DRAK_Dragonfly), the vehicle block the paint (DRAK_Dragonfly_Pink) */const same=v&&v.cls&&S.cls&&(v.cls.indexOf(S.cls)===0||S.cls.indexOf(v.cls)===0);return !(same&&now-v.at<15000)}
/* a quantum target lined up shows the quantum display in an atmosphere too: NAV with calibration, or aligning.
   Never under 500 m over the ground or during a PULL UP or SINK RATE warning. 1 s hold each way */
function hzQt(m,f,gnd,now){const q=f.quantum||{},want=(q.state==='aligning'||STATE.master==='nav'&&(q.calib||0)>0)&&!(gnd!=null&&gnd<500)&&!(typeof K2!=='undefined'&&K2.lw);
 HZ.qh=HZ.qh||{s:false,at:null};return pgHold(HZ.qh,want,now,false)&&(m==='ground'||m==='sea'||m==='land')?'space':m}
/* height and climb kept small in the quantum display while there is an altitude */
function hzAltSmall(g,f,x,y,al){if(!hzOk(f.alt))return;const g0=groundH(f.radarAlt),v=f.vsi;g.textAlign=al;g.font=hzFont(10);g.fillStyle='#6fb8c8';g.fillText(g0!=null?'GND':'SEA',x,y-21);g.font=hzFont(14);g.fillStyle='#eafcff';g.fillText(k2fmt(g0!=null?g0:f.alt)+' m'+(hzOk(v)?'  '+(v>=0?'+':'−')+Math.abs(v).toFixed(0)+' m/s':''),x,y)}
/* one frame without data doesn't switch the card: the last mode holds for half a second */
function hzHold(m,now){if(m!=='none'){HZ.mk=m;HZ.mAt=now;return m}return HZ.mk&&now-HZ.mAt<500?HZ.mk:m}
function hzNone(g,W,H,vk){const nd=k2NoData(),y=H*(nd?.7:.55),sp=nd&&shipK?hzVehSprite(shipK,W*.55,H*.4):null;g.strokeStyle='rgba(127,240,216,.25)';g.lineWidth=1;g.beginPath();g.moveTo(0,y);g.lineTo(W,y);g.stroke();
 if(sp){const a=g.globalAlpha;g.globalAlpha=a*.45;g.drawImage(sp.c,(W-sp.cw)/2,y-sp.ch,sp.cw,sp.ch);g.globalAlpha=a}
 g.fillStyle='#3f6b78';g.font=hzFont(11);g.textAlign='center';g.fillText(nd?(vk==='ground'||vk==='gravlev'?'NO VEHICLE DATA':'NO SHIP DATA'):'NO FLIGHT DATA',W/2,nd?y+20:y-8)}
requestAnimationFrame(hzLoop);
(function figLoop(){requestAnimationFrame(figLoop);if(document.hidden)return;k2FigDraw(false);k2LifeDraw()})();
"""
