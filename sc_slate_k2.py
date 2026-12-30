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
  k2Eta, k2CardText, k2Sys, K2_GROUPS, k2SpeedF, k2QtSpeed, k2QtText, k2RideTop, hzFpa, hzTTG, hzMode};
"""

K2_SPRITE = (
    '<symbol id="x-pin2" viewBox="0 0 24 24"><path d="M12 21.500s-6.500-6.300-6.500-11.200a6.500 6.500 0 0 1 13 0c0 4.900-6.500 11.200-6.500 11.200z"/><circle cx="12" cy="10.300" r="2.300"/></symbol>'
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
/* gauges */
.gg{position:relative;display:flex;gap:2px;width:100%;height:14px;--gc:#5bd1e6}
.gg .nt{position:absolute;top:-4px;bottom:-4px;width:2px;margin-left:-1px;z-index:2}.gg .nc{background:#ffb347;opacity:.75}.gg .nr{background:#ff5468;opacity:.85}
.gg.plates b{flex:1;background:#0b2630;border:1px solid #1a4250;clip-path:polygon(5px 0,100% 0,calc(100% - 5px) 100%,0 100%)}
.gg.plates b.on{border-color:var(--gc);background:linear-gradient(180deg,color-mix(in srgb,var(--gc),#fff 35%) 0,var(--gc) 45%,color-mix(in srgb,var(--gc),#000 35%) 100%)}
.gg.cells{gap:3px}.gg.cells b{flex:1;background:#1b2a2e;border-radius:1px}.gg.cells b.on{background:linear-gradient(180deg,color-mix(in srgb,var(--gc),#fff 40%),var(--gc) 60%)}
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
.k2k{font-size:10px;letter-spacing:.1em;padding:3px 7px;border:1px solid #2b7a55;color:#5be69a;background:rgba(91,230,154,.07);white-space:nowrap}
.btn[data-id="qt"]>*:not(.qbar){transform:translateY(-5px)}.btn[data-id="qt"] small{transform:translateY(-8px)}
.k2k.air{letter-spacing:.06em;overflow:hidden}.k2k.off{border-color:#24414b;color:var(--mute);background:none}.k2k.a{border-color:#7a5a2b;color:#ffb347;background:rgba(255,179,71,.08)}
.k2k.r{border-color:#ff5468;color:#ff5468;background:rgba(255,84,104,.12)}.k2k.b{border-color:#5bd1e6;color:#5bd1e6;background:rgba(91,209,230,.08)}
@keyframes k2bl{50%{opacity:.35}}
/* flight column */
.k2vt.n{color:var(--dim)}.k2vt.g{color:#5be69a}html{-webkit-text-size-adjust:100%;text-size-adjust:100%}body{position:fixed;inset:0;width:100%;overscroll-behavior:none}
.k2s[data-f=slope] .n{font-size:18px;min-width:4ch;text-align:right;font-variant-numeric:tabular-nums}
/* speeding up, holding or braking in quantum: chevrons that run the way the speed goes */
@keyframes k2acr{0%,100%{opacity:.25}30%{opacity:1}65%{opacity:.4}}
@keyframes k2lwf{0%{opacity:1}100%{opacity:.25}}
/* the height card is the horizon: a canvas under the label and the notched height readout */
.k2s{display:grid;grid-template-columns:76px minmax(0,1fr);column-gap:8px;align-items:center;font-size:11px;letter-spacing:.08em}.k2s[data-f=ifcs] .k2k,.k2s[data-f=pwr] .k2k{letter-spacing:.02em;padding:3px 5px}.k2s[data-f=ifcs] .lb,.k2s[data-f=pwr] .lb{letter-spacing:.06em}.k2s .ch{display:flex;gap:5px;flex-wrap:wrap;min-width:0;align-items:baseline}
.k2v{font-size:12px;color:var(--hi);font-variant-numeric:tabular-nums;white-space:nowrap}.k2v.a{color:#ffb347}.k2v.r{color:#ff5468}.k2v.dim{color:var(--dim)}
.k2vt{font-size:11px;color:var(--dim)}.k2vt.a{color:#ffb347}.k2vt.r{color:#ff5468}
/* YOU compact */
@keyframes k2beat{0%,100%{transform:scale(1)}12%{transform:scale(1.18)}24%{transform:scale(1)}}
/* suit column */
#page-you .youside>.panel:first-child{flex:none}#page-you #suitPanel{overflow:hidden;min-height:0}#page-you #suitPanel .vbox{display:none}#page-you #suitPanel .kv{display:flex;justify-content:space-between;gap:10px}.k2yp{gap:6px}#app:not(.phone) #page-you .dollgrid{grid-template-columns:minmax(0,1fr) minmax(0,1.2fr) minmax(0,1fr)!important;align-items:stretch;flex:1;min-height:0}#app:not(.phone) #page-you .doll{display:flex;flex-direction:column}#app:not(.phone) #page-you .slots{align-self:center}
/* alerts */
.k2chip{font:inherit;font-size:10.5px;letter-spacing:.1em;font-weight:700;padding:2px 8px;border:1px solid;white-space:nowrap;font-variant-numeric:tabular-nums;cursor:pointer;background:none}
.k2chip.a{color:#ffb347;border-color:#ffb347;background:rgba(255,179,71,.14)}.k2chip.r{color:#fff;border-color:#ff5468;background:rgba(255,84,104,.55)}
.k2chip.q{opacity:.55;font-weight:400;background:none}.k2chip.hid{box-shadow:inset 0 -2px 0 currentColor}.k2chip.in{animation:k2chf .45s ease-out}@keyframes k2chf{0%{opacity:0}100%{opacity:1}}
@keyframes k2chip{0%{transform:translateY(-12px) scale(1.25);opacity:0}60%{transform:translateY(2px);opacity:1}100%{transform:none}}
@keyframes k2lock{0%{transform:scale(1.45);opacity:0}100%{transform:none;opacity:1}}
@keyframes k2cin{0%{transform:translateX(-28px) scale(.94);opacity:0}100%{transform:none;opacity:1}}
@keyframes k2cfl{50%{box-shadow:0 0 34px rgba(255,84,104,.9)}}
/* connection icon */
#k2netpop{position:fixed;z-index:60;width:290px;padding:10px 12px;background:rgba(5,20,28,.97);border:1px solid #2b6b80;box-shadow:0 8px 24px rgba(0,0,0,.5)}
#k2netpop .g{display:grid;grid-template-columns:1fr 1fr;gap:6px 10px}#k2netpop .g span{display:block;font-size:9px;letter-spacing:.14em;color:var(--dim)}#k2netpop .g b{font-size:20px;word-break:break-all;color:var(--hi);font-variant-numeric:tabular-nums}
#k2netpop .g b.warn{color:#ffb347}#k2netpop .g b.bad{color:#ff5468}#k2netpop small{font-size:10px;color:var(--mute)}#k2netpop .srv{margin-top:8px;font-size:10px;color:var(--mute);letter-spacing:.06em;line-height:1.5;word-break:break-all}
#app .k2 svg.ic{width:14px!important;height:14px!important;flex:none}
@media (prefers-reduced-motion:reduce){.k2chip.in{animation:none}}

.k2figs>canvas{position:absolute;inset:0;width:100%;height:100%}
.k2figs{position:relative}#dollFig.k2figs{align-self:stretch;min-height:360px;height:100%;width:100%}#dollFig.k2figs>*:not(canvas){display:none!important}.k2figs::before{content:"";position:absolute;left:15%;right:15%;top:6%;bottom:6%;background:linear-gradient(0deg,rgba(91,209,230,.16),rgba(91,209,230,0) 75%);clip-path:polygon(38% 0,62% 0,100% 100%,0 100%);pointer-events:none}.k2figs::after{content:"";position:absolute;left:18%;right:18%;bottom:3%;height:9%;border:2px solid rgba(91,209,230,.45);border-radius:50%;box-shadow:0 0 14px rgba(91,209,230,.35),inset 0 0 10px rgba(91,209,230,.25);pointer-events:none}
#page-you [data-rings="full"]{display:block!important}.k2yp{display:grid;gap:9px;padding:4px 2px}.k2yp .k2row{grid-template-columns:minmax(0,1fr) auto!important;row-gap:4px}.k2yp .k2row .gg{grid-column:1/3;grid-row:2;height:10px}.k2yp .k2s{grid-template-columns:minmax(0,1fr)!important;row-gap:2px}.k2yp .k2s .ch{justify-content:flex-end}.k2yp .k2s{grid-template-columns:90px minmax(0,1fr)}
/* downed, dead, respawn: a card over the BODY slot (DEFENSE in a seat, top of the phone), the rest hidden or dimmed */
.chip.v.g{border-color:#6f8790;color:#9fb3ba;background:none}
"""

K2_JS = r"""
/* ==== K2: Kestrel redesign. Built once per seat/ship, fast values updated in place. ==== */
(()=>{const sp=document.querySelector('svg symbol#i-thr');if(sp)sp.parentNode.insertAdjacentHTML('beforeend',K2S)})();
const K2={S:null,sys:null,r:null,key:{},vsiDec:false,keyAt:null,net:false,dock:null,last:{},kept:{}};window.K2=K2;
const k2cl=(v,a,b)=>Math.max(a,Math.min(b,v));
const k2lv=(p,c,r,base='g')=>p==null||isNaN(p)?'m':p<=r?'r':p<=c?'a':base;
const k2lab=(icon,t,col)=>`<span class="lb">${ic(icon,'ic')}<span${col?` style="color:${col}"`:''}>${t}</span></span>`;
const k2fmt=v=>v==null||isNaN(v)?'—':Math.round(v).toLocaleString('en-US');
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
/* heading tape: ticks built once for 0..720, moved with a transform */
/* ---------- FLIGHT (pilot) ---------- */
/* the QUANTUM key shows what the drive is doing, between full redraws too */
/* environment: seated = cabin values + outside density. On foot the suit column shows the room or outside. */
/* open vehicles (bikes, open cars): the rider breathes the outside. need: bad air and no helmet in the loadout */
function k2Helm(){const E=envData(),V=envVerdict(E)||['',''],open=MODEL.env.cabin===false&&(seat==='pilot'||seat==='gunner'||seat==='crew'),bad=V[0]==='bad'&&/HELMET REQUIRED/.test(V[1]||''),/* no loadout at all (no log yet): unknown, never a false alarm */on=helmState();
 return {open,bad,on,need:open&&bad&&on===false,t:(V[1]||'').replace(/\s*·\s*HELMET REQUIRED/,'')}}
/* ---------- DEFENSE strip: hull plates, guns, shields total ---------- */
function k2M(){return String(MODEL.flight.master||'').toUpperCase()}
function holoNavOff(){return k2M()==='NAV'&&!(MODEL.shields&&(MODEL.shields.bubble>0||(MODEL.shields.faces||[]).some(v=>v>0)))}
function k2GenOff(){const P=MODEL.power||{};return Object.values(P).some(v=>v===true)&&P.shield_generators!==true&&!((K2.sysRes&&K2.sysRes.groups)||[]).some(g=>/shield/.test(g))}
function k2Shield(){const S=MODEL.shields||{};if(S.bubble!=null)return S.bubble;const f=(S.faces||[]).filter(v=>v!=null);return f.length?f.reduce((a,b)=>a+b,0)/f.length:null}

/* ---------- YOU (seated) ---------- */
/* ---------- SUIT (on foot, EVA, crew seat) ---------- */
/* ---------- GUNNER: your guns, ship hull, shields, flight small ---------- */
/* ---------- alerts: rules from K2_MODEL_JS, drawn here ---------- */
const K2FAST={hull:1,shields:1,hp:1};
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
function k2Alerts(){const now=Date.now();if(K2.at&&now-K2.at<230)return;K2.at=now;if(typeof k2LifeStep==='function')k2LifeStep();
 if(!MODEL.live||offQuiet()){K2.r=null;K2.lv={};return}
 K2.sysRes=k2Sys(K2.sys,{power:MODEL.power,ann:MODEL.ann,hit:!!(MODEL.ann&&MODEL.ann.hit==='maj'),master:MODEL.flight.master,landed:MODEL.flight.landed,keyAt:K2.keyAt,hull:MODEL.hull},now);K2.sys=K2.sysRes.state;
 window.K2SYS=K2.sysRes.down.length>0&&(seat==='pilot'||seat==='gunner');
 {const f=MODEL.flight,q=K2.sysRes;K2.broke=k2Broke(q.groups,{sec:q.sec,hit:q.hit,fall:q.groups.includes('engines')&&f.vsi!=null&&f.vsi<-5});const v=shieldVals();K2.side='S' in v?null:k2Side(v)}
 const val=k2Vals(),X=radNow(),dn=typeof k2Down==='function'&&k2Down();
 /* downed or dead: no cards for heart, health, oxygen and the rest of you. Hull and systems stay in a seat */
 if(dn){val.hp=val.hr=val.o2=val.water=val.food=null}
 const r=k2Step(K2.S,{seat,combat:!!combat,hull:val.hull,shields:val.shields,side:K2.side,shieldsOff:holoNavOff()||NOSH()||k2GenOff(),hp:val.hp,o2:val.o2,breathable:MODEL.env.breathable,hr:val.hr,water:val.water,food:val.food,
  h2:val.h2,qt:val.qt,radLv:dn?null:X.lv,sysDown:(seat==='pilot'||seat==='gunner')?val.sys:0,suitLv:(K2.suit=dn?null:k2SuitAl(now))?K2.suit.lv:0,suitCard:!!(K2.suit&&K2.suit.card),helmNeed:k2Helm().need},now);
 K2.S=r.state;K2.r=r;K2.lv=r.lv;K2.val=val}
/* brackets on the stat itself, one leader line from the first card */
/* phone: the first card as one line under the top card */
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
 let b=$('#k2net');const h=`${ic('i-ping','ic')}<i>SERVER</i><b class="sf ${V&&V.srv!=='ok'?V.srv:''}">${!N||N.sfps==null?'—':Math.round(N.sfps)+' fps'}</b><i>PING</i><b class="pg ${V&&(V.link!=='ok'||N.loss>=1)?V.link==='bad'||N.loss>=5?'bad':'warn':''}">${!N||N.ping==null?'—':Math.round(N.ping)+' ms'}</b>`;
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
 K2.low=lowAlt(K2.low,{gnd:groundH(f.radarAlt),vsi:f.vsi,speed:f.speed,gear:bk?'RETRACTED':f.gear,landed:f.landed,alt:f.alt,len:(SDIM[shipK]||[])[0],kg:(SKG[shipK]||[])[0],scu:(SKG[shipK]||[])[1],air:f.density,bike:bk,weak:MODEL.ann&&MODEL.ann.thr==='maj'||!!MODEL.pwrBlk&&(MODEL.power||{}).engines!==true},performance.now()/1000);
 /* hover bikes have no gear: PULL UP on a fast descent in flight only */
 const w0=seat==='pilot'&&!q&&!ride?K2.low.w:null,w=bk&&w0!=='pull'?null:w0;K2.lw=w;/* SINK RATE aloud, see lowAlt */K2.lwSay=w==='sink'&&!!K2.low.say;K2.lwc=w?' lw lw-'+K2LW[w][1]:'';K2.lwt=w?K2LW[w][0]:'';}
hud=function(){k2Low();k2Alerts()};
if(window.visualViewport)visualViewport.addEventListener('resize',()=>{layout();render()});setTimeout(()=>{layout();render()},700);
{const t0=threat;threat=function(){t0();k2NetBtn()}}
{const p0=press;press=function(id){K2.keyAt=Date.now();return p0(id)}}"""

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
/* a model that isn't there is asked for again after this long, ms */
const MESH_RETRY=30000;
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
function k2FigDraw(force){const now=performance.now();if(!force&&now-FIG.last<33)return;FIG.last=now;['#dollFig'].forEach(q=>{const el=document.querySelector(q);if(el&&el.getClientRects().length)k2FigSlot(el)})}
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
 const T=suitTempState(),X=radNow(),col=X.lv==='bad'?[1,.45,.35]:!T.ok?[1,.6,.3]:[.78,.83,.90];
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
 if(st!==prev){LIFE.f0=performance.now();LIFE.fr=null}LIFE.st=st;}
/* what the flight column's picture remembers: the last kind and whether the quantum display is due */
const HZ={};
const K2BK={m:null,c:null,at:0};
function VKE(){const v=VK();if(v!=='gravlev')return v;const m=hzBike(K2BK,MODEL.flight,Date.now());return m==='ride'?'gravlev':m==='space'?'bspace':'space'}
/* a seat without a vehicle block. Leaving a ship sends seconds of that: the ship that just sent data isn't a vehicle without data */
function k2NoData(){const S=MODEL.ship,now=Date.now();if(!S)return false;if(!S.noData){K2.nds={cls:S.cls,at:now};return false}const v=K2.nds;/* the seat names the base class (DRAK_Dragonfly), the vehicle block the paint (DRAK_Dragonfly_Pink) */const same=v&&v.cls&&S.cls&&(v.cls.indexOf(S.cls)===0||S.cls.indexOf(v.cls)===0);return !(same&&now-v.at<15000)}
/* a quantum target lined up shows the quantum display in an atmosphere too: NAV with calibration, or aligning.
   Never under 500 m over the ground or during a PULL UP or SINK RATE warning. 1 s hold each way */
function hzQt(m,f,gnd,now){const q=f.quantum||{},want=(q.state==='aligning'||STATE.master==='nav'&&(q.calib||0)>0)&&!(gnd!=null&&gnd<500)&&!(typeof K2!=='undefined'&&K2.lw);
 HZ.qh=HZ.qh||{s:false,at:null};return pgHold(HZ.qh,want,now,false)&&(m==='ground'||m==='sea'||m==='land')?'space':m}
/* one frame without data doesn't switch the card: the last mode holds for half a second */
function hzHold(m,now){if(m!=='none'){HZ.mk=m;HZ.mAt=now;return m}return HZ.mk&&now-HZ.mAt<500?HZ.mk:m}
(function figLoop(){requestAnimationFrame(figLoop);if(document.hidden)return;k2FigDraw(false)})();
"""
