"""Kestrel's SURFACE map: you, the places around you and the sun, on every planet and moon.

Your spot comes ready from the PC (sc_screen.py, sc_where.py), read off r_displayinfo or from /showlocation. The sun needs
the planet's turn: the hours per turn are in its file, the angle is measured (sc_where.Turns), until then there is no sun.
The turn is about z and follows real time."""

import json

import sc_where
from sc_slate_marks import MARKS

_KINDS = sorted({m[4] for ms in MARKS.values() for m in ms})
# in tens of metres and with the kind as a number: the page has a size limit
_PACKED = {"k": _KINDS, "m": {pn: [[m[0]] + [v // 10 for v in m[1:4]] + [_KINDS.index(m[4])] for m in ms] for pn, ms in MARKS.items()}}

SURF_CSS = r"""
.sfa{flex:none;width:11px;height:13px;clip-path:polygon(50% 0,100% 100%,50% 76%,0 100%)}
.dist .dr.sfr>span{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.dist .dr.sfr b{white-space:nowrap;padding-left:4px}
.dist .dr.sfm{display:grid;grid-template-columns:auto minmax(0,1fr);gap:0 7px;align-items:start;line-height:1.2;padding:3px 0;break-inside:avoid}.dist .dr.sfm .sfa{margin-top:1px}.dist .dr.sfm>span{font-size:11.5px;display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:2;overflow:hidden;overflow-wrap:anywhere}.dist .dr.sfm b{grid-column:2;margin:0;padding:0;text-align:left;font-size:12px}
.sfsun{margin-top:auto;border-top:1px solid var(--line);padding-top:6px;display:grid;grid-template-columns:22px minmax(0,1fr);gap:0 8px;align-items:center}.sfsun svg{position:static!important;width:20px!important;height:20px!important;grid-row:1/3}
.sfsun .t{font-size:10px;letter-spacing:.14em;color:var(--dim);white-space:nowrap}.sfsun b{font-size:16px;color:#ffd27a;white-space:nowrap;font-variant-numeric:tabular-nums}.sfsun b small{font-size:11px;color:var(--dim);font-weight:400;margin-left:6px}
.sfage{font-size:10px;letter-spacing:.06em;color:var(--dim);margin-top:4px;white-space:nowrap}.sfage.old{color:#ffb347}
#mapSurf,#navSurf,.phsvg svg:has([data-sfv]){touch-action:none}#mapSurf{cursor:grab}
.navmapp .sfsun{margin-top:6px;break-inside:avoid}
"""

_BODIES = {n: {"sys": b["sys"], "c": b["c"], "r": b["r"], "h": b["h"], "a0": a[0], "t0": a[1],
               **({"s0": sc_where.SUN[n]} if n in sc_where.SUN else {})}
           for n, b in sc_where.BODIES.items() for a in (sc_where.TURN.get(n, (None, 0)),)}

SURF_MODEL_JS = r"""
/* c: the body from the star, Gm. r: km. h: hours per turn. a0: its angle in degrees at t0, unix seconds, null while unknown. s0: its angle on
   2020-01-01, close enough for the sun, not for a position */
const SURF_SUN = __BODIES__, SURF_S0 = __SUN_T__;
const SRAD = Math.PI / 180;
const surfAngle = (B, t) => (((B.a0 + (B.h ? (t - B.t0) / (B.h * 3600) * 360 : 0)) % 360) + 360) % 360;
/* the turns the PC knows: {name: [angle, moment]} */
function surfTurns(T) { for (const n in T || {}) if (SURF_SUN[n]) { SURF_SUN[n].a0 = T[n][0]; SURF_SUN[n].t0 = T[n][1]; } }
/* the body whose map it is: the innermost the game names, else the reading's, else the one whose markers come with the page */
function surfWhich(sys, path, read) {
  const is = n => !!SURF_SUN[n] && SURF_SUN[n].sys === sys, L = (path || []).filter(is);
  return L.length ? L[L.length - 1] : is(read) ? read : is('Nyx I') ? 'Nyx I' : null;
}
const surfErr = k => k < 1 ? Math.max(10, Math.round(k * 100) * 10) + ' m' : k.toFixed(1) + ' km';
const surfUnit = v => { const r = Math.hypot(v[0], v[1], v[2]) || 1; return [v[0] / r, v[1] / r, v[2] / r]; };
const surfDot = (a, b) => a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
/* a star-system position in Gm at t -> {u: direction from the planet's centre in its own frame, up: km}. null when not near it */
function surfFix(B, p, t) {
  if (!B || !p || p.x == null) return null;
  const x = (p.x - B.c[0]) * 1e6, y = (p.y - B.c[1]) * 1e6, z = (p.z - B.c[2]) * 1e6, r = Math.hypot(x, y, z);
  if (r > B.r * 1.25 || r < B.r * .9) return null;
  const a = Math.atan2(y, x) - surfAngle(B, t) * SRAD, h = Math.hypot(x, y);
  return {u: surfUnit([h * Math.cos(a), h * Math.sin(a), z]), up: r - B.r};
}
/* east and north at a spot */
function surfAxes(u) {
  const e = Math.hypot(u[0], u[1]) < 1e-9 ? [0, 1, 0] : surfUnit([-u[1], u[0], 0]);
  return {e: e, n: [u[1] * e[2] - u[2] * e[1], u[2] * e[0] - u[0] * e[2], u[0] * e[1] - u[1] * e[0]]};
}
/* the places your missions and your route lead to, put into a planet's markers [[name, x, y, z in m, kind]]. Many share a name: such a
   one goes in at its exact spot as "name, area", what the map knew there goes out. goals: [{name, area, xyz}].
   Returns {rows, names: the row's name for each goal} */
function surfGoals(base, goals) {
  const far = (q, p) => Math.hypot(q[1] - p.xyz[0], q[2] - p.xyz[1], q[3] - p.xyz[2]), add = [], names = [];
  let rows = base;
  for (const p of goals) {
    const old = add.find(q => far(q, p) < 1000 && q[5] === p.name), same = rows.filter(q => q[0] === p.name), here = same.find(q => far(q, p) < 1000);
    if (old) { names.push(old[0]); continue; }
    if (here && same.length === 1) { names.push(p.name); continue; }
    let n = same.length || add.some(q => q[5] === p.name) || goals.some(q => q.name === p.name && far([0, ...q.xyz], p) >= 1000) ? p.name + (p.area ? ', ' + p.area : '') : p.name;
    for (let k = 2, n0 = n; rows.some(q => q[0] === n) || add.some(q => q[0] === n); k++) n = n0 + ' ' + k;
    if (here) rows = rows.filter(q => q !== here);
    add.push([n, ...p.xyz, here ? here[4] : 'other', p.name]); names.push(n);
  }
  return {rows: add.length ? rows.concat(add.map(q => q.slice(0, 5))) : rows, names};
}
/* ground distance in km and bearing in degrees from u to v, both unit */
function surfTo(B, u, v) {
  const A = surfAxes(u);
  return {km: B.r * Math.acos(Math.max(-1, Math.min(1, surfDot(u, v)))), b: ((Math.atan2(surfDot(v, A.e), surfDot(v, A.n)) / SRAD) % 360 + 360) % 360};
}
/* the body with the angle to use for the sun: the measured one, else s0. null while both are unknown */
const surfLit = B => B.a0 != null ? B : B.s0 != null ? {c: B.c, r: B.r, h: B.h, a0: B.s0, t0: SURF_S0} : null;
/* where the sun stands in the planet's frame at t */
function surfSunDir(B, t) {
  B = surfLit(B) || B;
  const a = Math.atan2(-B.c[1], -B.c[0]) - surfAngle(B, t) * SRAD;
  return [Math.cos(a), Math.sin(a), 0];
}
/* null while the turn is unknown, and on a body that stands still. The sun at a spot: elev in degrees, az its bearing, next: 'sunrise' | 'sunset', s: seconds until then. The axis is upright, day is half a turn */
function surfSun(B, u, t) {
  if (!B.h || !surfLit(B)) return null;
  const S = surfSunDir(B, t), d = surfDot(u, S), f = ((Math.atan2(u[1], u[0]) - Math.atan2(S[1], S[0])) / SRAD % 360 + 540) % 360 - 180;
  const day = d > 0, left = day ? 90 - f : ((270 - f) % 360 + 360) % 360;
  return {elev: Math.asin(Math.max(-1, Math.min(1, d))) / SRAD, az: surfTo(B, u, S).b, day: day, next: day ? 'sunset' : 'sunrise', s: left / 360 * B.h * 3600};
}
/* Day or night at a place, and the next change. q, times in seconds:
   u    a place on `body`, its direction or its position from the middle in the planet's own frame. Needs the body's turn
   gm   or a star-system position {x, y, z} in Gm, on the ground, in the air or in orbit. The ground straight below counts: it is where
        you would land, and unlike the ship it has a sunrise. Star and spot are both known there, so no turn is needed
   body its name. With gm it can be left out: the nearest in `sys` with you less than SUN_NEAR radii from its middle
   t    unix time, for gm the moment of the position. eta: from t until you are there, 0 without
   Returns null when nothing is known: no body, a body that stands still, a place on one whose turn is unknown. Else
   {body, day, next: 'sunset' | 'sunrise', s: from the arrival until then, at: unix time of it, elev: the sun over the horizon in degrees, pole}.
   pole: less than SUN_POLE degrees from a pole. The sun runs along the horizon there and a hill decides, day, next, s and at are null */
const SUN_POLE = 5, SUN_NEAR = 2;
function sunAhead(q) {
  const from = n => { const c = SURF_SUN[n].c; return [(q.gm.x - c[0]) * 1e6, (q.gm.y - c[1]) * 1e6, (q.gm.z - c[2]) * 1e6]; };
  const off = n => Math.hypot(...from(n)) / SURF_SUN[n].r, sky = !q.u && q.gm && q.gm.x != null;
  const n = q.body || (sky ? Object.keys(SURF_SUN).filter(k => SURF_SUN[k].sys === q.sys).sort((a, b) => off(a) - off(b))[0] : null), B = SURF_SUN[n];
  if (!B || !B.h || !(q.t > 0) || !(q.u || sky) || (sky ? !(off(n) > .9 && off(n) < SUN_NEAR) : !surfLit(B))) return null;
  const v = surfUnit(sky ? from(n) : q.u), eta = Math.max(0, q.eta || 0), S = sky ? [-B.c[0], -B.c[1]] : surfSunDir(B, q.t);
  const f = (((Math.atan2(v[1], v[0]) - Math.atan2(S[1], S[0])) / SRAD + eta / (B.h * 3600) * 360) % 360 + 540) % 360 - 180;       /* degrees past noon */
  const flat = Math.hypot(v[0], v[1]), elev = Math.asin(Math.max(-1, Math.min(1, flat * Math.cos(f * SRAD)))) / SRAD;
  if (flat < Math.sin(SUN_POLE * SRAD)) return {body: n, day: null, next: null, s: null, at: null, elev, pole: true};
  const day = Math.abs(f) < 90, s = (day ? 90 - f : ((270 - f) % 360 + 360) % 360) / 360 * B.h * 3600;
  return {body: n, day, next: day ? 'sunset' : 'sunrise', s, at: q.t + eta + s, elev, pole: false};
}
const surfIn2 = s => { const m = Math.round(s / 60); return m < 1 ? 'NOW' : m < 60 ? 'IN ' + m + ' MIN' : 'IN ' + Math.floor(m / 60) + ' H ' + (m % 60) + ' MIN'; };
/* at the planet, in orbit too: the stream's path names it and a ship gets an altitude (it stays named for minutes after a
   jump to PSS Delta, without one). at: a reading there is under two minutes old. off: one that young says somewhere else */
function surfNear(name, path, ship, alt, at, off) {
  return !!at || (!off && (path || []).includes(name) && (!ship || alt != null));
}
/* a place read off the planet's own line, km from its centre */
function surfGround(B, p) {
  if (!B || !p || p.x == null) return null;
  const r = Math.hypot(p.x, p.y, p.z);
  return r > B.r * 1.35 || r < B.r * .9 ? null : {u: surfUnit([p.x, p.y, p.z]), up: r - B.r};
}
/* you between two readings. S: {fix, prev: {u, t}, path: [[t, east, north] in km], u, ok, err}. fix: the newest reading {u, t, err in km}, v:
   {gs: ground speed m/s, h: heading} or null, t: now, seconds. An exact reading (err under 100 m) moves on with speed and heading at once and
   for as long as it takes, S.err grows by a hundredth of the way. One to a kilometre has to be backed by the way between two readings at
   least 3 km apart, for 45 seconds. Flying sideways or a wrong heading shows itself there, then the reading stays as it is. Returns S,
   S.u is where to draw you, S.err null when it is the reading itself */
function surfTrack(S, B, fix, v, t) {
  S = S || {fix: null, prev: null, path: [], u: null, ok: false, bad: false, t: null, err: null};
  const P = S.path, last = P[P.length - 1] || [t, 0, 0], dt = S.t == null ? 0 : t - S.t, fine = f => !!f && f.err != null && f.err < .1;
  S.t = t;
  if (!v || dt < 0 || dt > 5) { S.path = [[t, 0, 0]]; S.ok = false; S.prev = null; S.err = null; if (fix) { S.fix = fix; S.u = fix.u; } return S; }
  P.push([t, last[1] + v.gs * dt / 1000 * Math.sin(v.h * SRAD), last[2] + v.gs * dt / 1000 * Math.cos(v.h * SRAD)]);
  while (P.length > 2 && P[1][0] < t - 120) P.shift();
  const at = x => { for (let i = P.length - 1; i > 0; i--) if (P[i - 1][0] <= x) { const a = P[i - 1], b = P[i], f = Math.min(1, (x - a[0]) / Math.max(1e-6, b[0] - a[0])); return [a[1] + (b[1] - a[1]) * f, a[2] + (b[2] - a[2]) * f]; } return null; };
  const go = (u, e, n) => { const A = surfAxes(u); return surfUnit([0, 1, 2].map(i => u[i] + (A.e[i] * e + A.n[i] * n) / B.r)); };
  const now = P[P.length - 1], d = P[P.length - 2] || now, own = S.u && go(S.u, now[1] - d[1], now[2] - d[2]);
  let news = false;
  if (fix && (!S.fix || fix.t > S.fix.t)) {
    const was = S.prev || S.fix, a = was && at(was.t), b = at(fix.t), both = fine(was) && fine(fix);
    if (a && b) {
      const w = surfTo(B, was.u, fix.u), e = b[0] - a[0], n = b[1] - a[1], km = Math.hypot(e, n);
      if (Math.max(w.km, km) >= (both ? .3 : 3)) {
        const off = Math.hypot(w.km * Math.sin(w.b * SRAD) - e, w.km * Math.cos(w.b * SRAD) - n);
        S.ok = off <= Math.max(both ? .1 : 2.5, km * .35); S.bad = !S.ok; S.prev = fix;
      } else S.prev = was;
    } else S.prev = fix;
    S.fix = fix; news = true;
    if (fine(fix) && !S.bad) S.ok = true;
  }
  if (!S.fix) return S;
  /* older than the way we know: a few seconds are counted back, more is a guess */
  const ago = t - S.fix.t, b = at(S.fix.t) || (fine(S.fix) && ago >= 0 && ago < 5 ? [now[1] - v.gs * ago / 1000 * Math.sin(v.h * SRAD), now[2] - v.gs * ago / 1000 * Math.cos(v.h * SRAD)] : null);
  if (news && fine(S.fix) && !b) S.ok = false;
  if (fine(S.fix)) {
    if (!S.ok) { S.u = S.fix.u; S.err = null; return S; }
    if (news) { const e = now[1] - b[0], n = now[2] - b[1]; S.u = go(S.fix.u, e, n); S.err = S.fix.err + Math.hypot(e, n) * .01; return S; }
    S.u = own; S.err += v.gs * dt / 1e5;
    return S;
  }
  S.err = null;
  if (!S.ok || !b || t - S.fix.t > 45) { S.u = S.fix.u; return S; }
  const want = go(S.fix.u, now[1] - b[0], now[2] - b[1]);
  /* a reading is right to a kilometre: ease towards it, take it at once when it is far off */
  S.u = own && surfTo(B, own, want).km < 6 ? surfGlide(own, want, Math.min(1, dt * .25)) : want;
  return S;
}
/* pins closer than d to one already drawn join it: P [[key, x, y, first]], returns [[key, x, y, how many joined]]. The order
   given decides who stays, so it does not change while you fly */
function surfJoin(P, d) {
  const o = [];
  for (const p of P) {
    const q = p[3] ? null : o.find(q => Math.abs(q[1] - p[1]) < d && Math.abs(q[2] - p[2]) < d);
    if (q) q[3]++; else o.push([p[0], p[1], p[2], 0]);
  }
  return o;
}
/* rings for a view of so many km: about five round steps */
function surfRings(range) {
  const st = [2, 5, 10, 20, 50, 100, 200, 500].find(v => range / v <= 5.5) || 500, o = [];
  for (let k = st; k < range * .97; k += st) o.push(k);
  return o;
}
/* from one middle to another on the shorter way, f 0..1 */
function surfGlide(a, b, f) {
  const w = Math.acos(Math.max(-1, Math.min(1, surfDot(a, b)))), s = Math.sin(w);
  if (s < 1e-6) return b.slice();
  const p = Math.sin((1 - f) * w) / s, q = Math.sin(f * w) / s;
  return surfUnit([a[0] * p + b[0] * q, a[1] * p + b[1] * q, a[2] * p + b[2] * q]);
}
/* the globe's middle after a drag of dx, dy, in globe radii: the ground follows the finger. Never over a pole */
function surfSpin(u, dx, dy) {
  const lo = Math.atan2(u[1], u[0]) - dx, la = Math.max(-1.5, Math.min(1.5, Math.asin(Math.max(-1, Math.min(1, u[2]))) + dy));
  return [Math.cos(la) * Math.cos(lo), Math.cos(la) * Math.sin(lo), Math.sin(la)];
}
/* the night half of a globe seen from above u, as an SVG path: disc centre x, y, radius R */
function surfNight(u, S, x, y, R) {
  const A = surfAxes(u), sx = surfDot(S, A.e), sy = surfDot(S, A.n), sz = surfDot(S, u), g = Math.atan2(sy, sx), P = [];
  const at = (a, b) => { const X = a * Math.cos(g) - b * Math.sin(g), Y = a * Math.sin(g) + b * Math.cos(g); P.push((x + X * R).toFixed(1) + ' ' + (y - Y * R).toFixed(1)); };
  for (let i = 0; i <= 24; i++) { const q = (90 + i * 7.5) * SRAD; at(Math.cos(q), Math.sin(q)); }
  for (let i = 0; i <= 24; i++) { const q = (-90 + i * 7.5) * SRAD; at(-sz * Math.cos(q), Math.sin(q)); }
  return 'M' + P.join('L') + 'Z';
}
if (typeof module !== 'undefined') Object.assign(module.exports, {SURF_SUN, surfAngle, surfFix, surfTo, surfSun, surfUnit, surfIn2, surfNight, surfSpin, surfNear, surfGround, surfRings, surfGlide, surfTrack, surfJoin, surfTurns, surfWhich, surfErr, sunAhead});
""".replace("__SUN_T__", str(sc_where.SUN_T)).replace("__BODIES__", json.dumps(_BODIES, ensure_ascii=False, separators=(",", ":")))

SURF_JS = "\nvar SURF_MARKS=" + json.dumps(_PACKED, ensure_ascii=False, separators=(",", ":")) + ";" + r"""
/* ---------- SURFACE map ---------- */
/* the planet's named markers in metres, on the channel whose names they are. Nyx I's come with the page, the others are loaded when you're there */
var SFM={};
function surfBase(pn){if(!SURF||!SURF.marks||typeof SURF_MARKS==='undefined'||!SURF_MARKS)return [];if(!SFM[pn]&&SURF_MARKS.m[pn])SFM[pn]=SURF_MARKS.m[pn].map(m=>[m[0],m[1]*10,m[2]*10,m[3]*10,SURF_MARKS.k[m[4]]]);return Array.isArray(SFM[pn])?SFM[pn]:[]}
/* with the exact spots of your missions and your route in it. The same list again until one of them changes */
var SFGOAL={};
function surfWant(pn){const L=((MODEL.log||{}).contracts||[]).filter(c=>c.status==='active'&&c.at&&c.at.body===pn).map(c=>c.at);return L.concat(((MODEL.route||{}).stops||[]).filter(s=>s.body===pn&&s.xyz).map(s=>({name:s.marker||s.name,area:s.area,xyz:s.xyz})))}
function surfMarks(pn){const b=surfBase(pn);if(!b.length)return b;const L=surfWant(pn),k=JSON.stringify(L),g=SFGOAL[pn];if(g&&g.b===b&&g.k===k)return g.rows;const r=surfGoals(b,L);SFGOAL[pn]={b,k,rows:r.rows,by:new Map(L.map((p,i)=>[p.xyz.join(),r.names[i]]))};return r.rows}
/* the name a mission's or a stop's place has on the map, null when the map has no markers there */
function surfName(pn,xyz){surfMarks(pn);const g=SFGOAL[pn];return g&&g.by.get(xyz.join())||null}
function surfLoad(pn){if(!pn||SFM[pn]||SURF_MARKS.m[pn])return;SFM[pn]=1;fetch(api('/live/places?b='+encodeURIComponent(pn)+'&v='+((window.K7ATLAS||{}).v||'t'+Date.now())),{credentials:'same-origin'}).then(r=>r.ok?r.json():Promise.reject()).then(L=>{SFM[pn]=L.filter(m=>m[6]).map(m=>[m[0],m[3]*1e3,m[4]*1e3,m[5]*1e3,m[1]])}).catch(()=>{SFM[pn]=1;setTimeout(()=>{delete SFM[pn]},20000)})}
/* var and function: the page draws once before this block has run */
/* SFU: the middle of a globe you turned, null = you. SFD: the drag */
/* the latest death, for two hours: your gear lies there. It stands before everything else in the lists */
const DIED_S=7200,diedNow=(L,now)=>(L||[]).find(q=>q.last&&now-q.t<DIED_S)||null;
const spotName=q=>q.last?'Last Death':String(q.name||'').replace(/\s+(?=\w*\d)(?=\w*[A-Z])[A-Z0-9]{5,6}\b/,''),SPOT_D={d:'M5 11a7 7 0 0 1 14 0v4l-2 1v3H7v-3l-2-1z',s:'M12 4l2.4 5 5.6.7-4.1 3.8 1.1 5.5-5-2.8-5 2.8 1.1-5.5L4 9.7 9.6 9z',h:'M12 2l4 6v8l5 4v2h-6l-3-2-3 2H3v-2l5-4V8z'},SPOT_C={d:'#ff8a94',s:'#e6ebf0',h:'#e6ebf0'};
/* where your route leads on this map: {n, v, km, b}, p the marker it is. null without one, or when it is on another body */
/* what lies over the map that is shown, keys and the bar of your death, in the map's own units: [[x0, y0, x1, y1]]. Measured twice a second at most */
var SFK={t:-1e9,L:[]};
function surfKeys(){const now=performance.now();if(now-SFK.t<500)return SFK.L;SFK.t=now;SFK.L=[];const D=[document,window.KMAIN&&KMAIN.root].filter(Boolean),V=D.flatMap(r=>[...r.querySelectorAll('svg[viewBox="80 0 440 420"]')]).filter(e=>e.getClientRects().length&&e.querySelector('#sfd,[id$="sfd"]')).map(e=>[e,e.getBoundingClientRect()]).filter(q=>q[1].width>60).sort((a,b)=>b[1].width*b[1].height-a[1].width*a[1].height)[0];if(!V)return SFK.L;
 const M=V[0].getScreenCTM(),R=V[1];if(!M||!M.a||!M.d)return SFK.L;for(const b of D.flatMap(r=>[...r.querySelectorAll('button,.od')])){const c=b.getBoundingClientRect();if(c.width&&c.left<R.right&&c.right>R.left&&c.top<R.bottom&&c.bottom>R.top)SFK.L.push([(c.left-M.e)/M.a-3,(c.top-M.f)/M.d-3,(c.right-M.e)/M.a+3,(c.bottom-M.f)/M.d+3])}return SFK.L}
const surfOn=(K,b)=>K.some(q=>b[0]<q[2]&&b[2]>q[0]&&b[1]<q[3]&&b[3]>q[1]);
/* how far from the middle an arrow at the edge stands, a: its direction. Further in where a key would cover it */
function surfEdge(a,r,cx,cy,K){for(let d=r;d>=34;d-=3){const x=cx+Math.sin(a)*d,y=cy-Math.cos(a)*d;if(!surfOn(K,[x-11,y-11,x+11,y+11]))return d}return r}
function surfDest(d,pn,L,spots,B,u){if(!d||d.body!==pn)return null;if(!d.id){const p=L.find(q=>q.n===d.n&&q.k!=='sector');return p?{n:p.n,v:p.v,km:p.km,b:p.b,p}:null}
 const q=(spots||[]).find(x=>x.id===d.id&&x.body===pn);if(!q)return null;const v=surfUnit(q.xyz);return Object.assign({n:spotName(q),id:q.id,v,p:null},surfTo(B,u,v))}
/* the ones on a body around u, nearest first: {q, v, km, b} */
function spotsOn(pn,u){const B=SURF_SUN[pn];return!B||!u?[]:(SPOTS.list||[]).filter(q=>q.body===pn).map(q=>{const v=surfUnit(q.xyz);return Object.assign({q,v},surfTo(B,u,v))}).sort((a,b)=>a.km-b.km)}
var SFV='near',SFU=null,SFD=null,SFOFF=null,SFZ={near:1,globe:1},SFZR={near:[.25,25],globe:[1,8]};
function surfBody(s){const g=((MODEL.log||{}).server||{}).ground,on=!!HERE&&HERE.sys===s;return surfWhich(s,on?MODEL.placePath:null,on&&g&&(g.keep||g.age<600)?g.body:null)}
/* the PC's clock, the reading's time is the PC's too */
function surfNow(){return Date.now()/1000+(SFOFF||0)}
/* your last reading, and where you moved since. A jump or a death takes you elsewhere */
function surfYou(s){const pn=surfBody(s),L=MODEL.log||{},n=(L.server||{}).ground;if(!pn||!n||n.body!==pn||HERE.sys!==s||n.t<(surfYou.J||0)||n.t<(L.dead_at||0)&&LIFE.st!=='dead')return null;
 if(n!==surfYou.q){surfYou.q=n;SFOFF=n.t+n.age-Date.now()/1000}const f=surfGround(SURF_SUN[pn],n);if(!f)return f;const T=surfYou.T,on=T&&T.ok&&T.u&&T.fix&&T.fix.t===n.t&&T.pn===pn;if(on)f.u=T.u;return Object.assign(f,{age:Math.max(0,surfNow()-n.t),err:on&&T.err!=null?T.err:n.err,est:!!on&&T.err!=null,keep:!!n.keep})}
/* between two readings the ship's speed and heading move you. The ground under a high ship goes slower */
function surfDrive(){const s=HERE&&HERE.sys,pn=s&&surfBody(s),F=MODEL.flight||{},jump=(F.quantum||{}).state==='traveling';if(MODEL.live&&pn)surfLoad(pn);if(jump&&MODEL.live)surfYou.J=surfNow();
 if(!pn||!MODEL.live||seat!=='pilot'||F.speed==null||F.heading==null||jump){surfYou.T=null;return}
 const T=surfYou.T&&surfYou.T.pn===pn?surfYou.T:null;surfYou.T=null;const y=surfYou(s),n=surfYou.q;surfYou.T=T;if(!y||y.age>(n.err<.1?3600:120)){surfYou.T=null;return}const B=SURF_SUN[pn];
 surfYou.T=surfTrack(T,B,T&&T.fix&&T.fix.t===n.t?T.fix:{u:y.u,t:n.t,err:n.err},{gs:Math.sqrt(Math.max(0,F.speed*F.speed-(F.vsi||0)*(F.vsi||0)))*B.r/(B.r+Math.max(0,y.up)),h:F.heading},surfNow());surfYou.T.pn=pn}
setInterval(surfDrive,500);
function surfOK(s){const pn=surfBody(s);return !!pn&&(surfMarks(pn).length>0||surfPts(pn).some(p=>p[5]))}
/* follow to SURFACE when you arrive, orbit or land */
function surfFollow(s,path){if(!surfOK(s))return false;const y=surfYou(s),q=((MODEL.log||{}).server||{}).pos,young=!!(y||q)&&(y?y.keep?0:y.age:q.keep?0:surfNow()-q.t)<120;return surfNear(surfBody(s),path,!!MODEL.ship,(MODEL.flight||{}).alt,!!y&&young,!y&&young)}
function surfList(s,u){const pn=surfBody(s),B=SURF_SUN[pn];const M=surfMarks(pn),A=M.length>0;
 /* with markers the logged places are only the areas around them */
 return surfPts(pn).filter(p=>!A||p[5]).map(p=>[p[0],p[1],p[2],p[3],p[4],p[5],A&&p[4]!=='sector']).concat(M.map(m=>[...m,1,false])).map((p,i)=>{const v=surfUnit([p[1],p[2],p[3]]);return Object.assign({n:p[0],k:p[4],ok:p[5],area:p[6],i,v},surfTo(B,u,v))}).sort((a,b)=>a.km-b.km)}
function surfMsn(pn,n){return MISSIONS.find(m=>m.surf&&m.surf.pn===pn&&m.surf.name===n)}
function sfCol(k){return (SKIND[k]||['#7a8a96'])[0]}
/* what a finger can meet: [name for spotOf, x, y, the box of its name or null] in the map's units */
var SFHIT=[];
function surfHit(L,x,y,r){let b=null,m=r;for(const q of L){const d=q[3]&&x>=q[3][0]&&x<=q[3][2]&&y>=q[3][1]&&y<=q[3][3]?0:Math.hypot(q[1]-x,q[2]-y);if(d<m){m=d;b=q}}return b&&b[0]}
function drawSurface(s){SFPIC=null;SFHIT=[];const pn=surfBody(s);if(!pn||!surfOK(s))return '';
 const B=SURF_SUN[pn],Y=surfYou(s),near=!!Y&&SFV==='near',cx=300,cy=212,R=178,t=surfNow(),z=SFZ[near?'near':'globe'],SFR=250/z,RZ=near?R:R*z,inR=(x,y)=>Math.hypot(x-cx,y-cy)<R-5;
 let u=Y?Y.u:surfUnit((surfMarks(pn)[0]||surfPts(pn).find(p=>p[5]&&p[4]!=='sector')).slice(1,4));const u0=u;if(!near&&SFU)u=SFU;
 const A=surfAxes(u),L=surfList(s,u),S=surfLit(B)?surfSunDir(B,t):null,mid=!!Y&&(near||!SFU),you=!!Y&&(mid||surfDot(Y.u,u)>.06&&inR(cx+surfDot(Y.u,A.e)*RZ,cy-surfDot(Y.u,A.n)*RZ)),fast=!!SFD;
 const P=(v,km,b)=>near?[cx+Math.sin(b*SRAD)*km/SFR*R,cy-Math.cos(b*SRAD)*km/SFR*R]:[cx+surfDot(v,A.e)*RZ,cy-surfDot(v,A.n)*RZ];
 let o=`<defs><radialGradient id="sfg" cx=".42" cy=".36"><stop offset="0" stop-color="#1d4050"/><stop offset=".7" stop-color="#0d232d"/><stop offset="1" stop-color="#06121a"/></radialGradient><radialGradient id="sfc" gradientUnits="userSpaceOnUse" cx="${cx}" cy="${cy}" r="120"><stop offset="0" stop-color="#5bd1e6" stop-opacity=".34"/><stop offset="1" stop-color="#5bd1e6" stop-opacity="0"/></radialGradient><clipPath id="sfd"><circle cx="${cx}" cy="${cy}" r="${R}"/></clipPath></defs>`;
 const tab=(m,x,l,on)=>`<text data-sfv="${m}" x="${x}" y="15" font-size="11" letter-spacing=".1em" text-anchor="middle" fill="${on?'#eafcff':'#5f8a96'}" style="cursor:pointer${on?';text-decoration:underline':''}">${l}</text>`;
 o+=(Y?tab('near',190,'AROUND YOU',near):'')+tab('globe',Y?410:190,'WHOLE PLANET',!near)+(near?'':tab(SFU?'mid':'far',458,SFU?(Y?'TO YOU':'RESET'):'FAR SIDE',false).replace('y="15"','y="408"'));
 const zb=(m,x,l,on)=>`<g data-sfv="${m}" style="cursor:pointer"><rect x="${x-15}" y="388" width="30" height="28" rx="2" fill="#0b2630" stroke="#2b6b80" stroke-opacity="${on?1:.4}"/><path d="M${x-6} 402h12${m==='in'?`M${x} 396v12`:''}" stroke="${on?'#5bd1e6':'#3a5a66'}" stroke-width="1.8"/></g>`;
 const zr=SFZR[near?'near':'globe'];o+=zb('out',100,'',z>zr[0]*1.01)+zb('in',134,'',z<zr[1]*.99);
 o+=`<circle cx="${cx}" cy="${cy}" r="${R}" fill="url(#sfg)" stroke="#2f7f95" stroke-width="1.2"/>`;
 const ll=(lo,la)=>[Math.cos(la*SRAD)*Math.cos(lo*SRAD),Math.cos(la*SRAD)*Math.sin(lo*SRAD),Math.sin(la*SRAD)];
 const line=pp=>{let d='',on=false;for(const v of pp){const q=near?surfTo(B,u,v):null;if(near?q.km>SFR*1.15:surfDot(v,u)<=0){on=false;continue}const[x,y]=P(v,q&&q.km,q&&q.b);d+=(on?'L':'M')+x.toFixed(1)+' '+y.toFixed(1);on=true}return d};
 const st=near?(SFR<60?1:SFR<400?5:10):fast?(z>2.5?15:30):z>4?5:z>2?10:15,rg=(a,b,k)=>Array.from({length:Math.floor((b-a)/k)+1},(_,i)=>a+i*k);let g='';
 /* close up only the lines that cross the view */
 const lo0=Math.atan2(u[1],u[0])/SRAD,la0=Math.asin(u[2])/SRAD,sLa=near?SFR*1.2/17.45:z>1?95/z:180,sLo=Math.min(180,sLa/Math.max(.05,Math.cos(Math.min(89,Math.abs(la0)+sLa)*SRAD))),fine=near?Math.max(.2,sLa/12):Math.max(1,3/z),on1=v=>Math.round(v/st)*st;
 const las=rg(Math.max(-88,la0-sLa),Math.min(88,la0+sLa),fine),los=rg(lo0-sLo,lo0+sLo+.01,Math.max(fine,sLo/45));
 for(let lo=on1(lo0-sLo);lo<(sLo>=180?lo0+180-st*.5:lo0+sLo+st);lo+=st)g+=line(las.map(la=>ll(lo,la)));for(let la=on1(Math.max(-90+st,la0-sLa));la<Math.min(90,la0+sLa+st);la+=st)g+=line(los.map(lo=>ll(lo,la)));
 o+=`<g clip-path="url(#sfd)"><path d="${g}" fill="none" stroke="#1d4a5a" stroke-width=".7" stroke-opacity=".75"/>`;
 const sun=surfSun(B,u,t);o+=!S?'':near?(!sun||sun.day?'':`<circle cx="${cx}" cy="${cy}" r="${R}" fill="#01060b" fill-opacity=".4"/>`):`<path d="${surfNight(u,S,cx,cy,RZ)}" fill="#01060b" fill-opacity=".55"/>`;
 const at=p=>P(p.v,p.km,p.b),vis=L.filter(p=>(near?p.km<SFR:surfDot(p.v,u)>.06)&&inR(...at(p))),sb=[];
 if(near)o+=surfRings(SFR).map((k,i)=>`<circle cx="${cx}" cy="${cy}" r="${k/SFR*R}" fill="none" stroke="#2f7f95" stroke-opacity=".55"${i%2?'':' stroke-dasharray="2 5"'}/>`).join('');
 o+=vis.filter(p=>!p.ok).map(p=>{const[x,y]=at(p);return `<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="1.5" fill="#4f8796"/>`}).join('')+'</g>';
 const yx=mid?cx:you?P(Y.u)[0]:0,yy=mid?cy:you?P(Y.u)[1]:0;
 const rim=(d,r)=>[cx+Math.sin(d*SRAD)*r,cy-Math.cos(d*SRAD)*r];
 if(mid&&HDG!=null){const l=near?120:70,a=rim(HDG-24,l),b=rim(HDG+24,l),m=rim(HDG,R+6);o+=`<path d="M${cx} ${cy}L${a[0].toFixed(1)} ${a[1].toFixed(1)}A${l} ${l} 0 0 1 ${b[0].toFixed(1)} ${b[1].toFixed(1)}Z" fill="url(#sfc)"/><path d="M0 -8L6 3L-6 3Z" transform="translate(${m[0].toFixed(1)} ${m[1].toFixed(1)}) rotate(${HDG.toFixed(0)})" fill="#5bd1e6"/>`}
 for(let i=0;i<360;i+=10){const a=rim(i,R+3),b=rim(i,R+(i%30?7:11));o+=`<line x1="${a[0].toFixed(1)}" y1="${a[1].toFixed(1)}" x2="${b[0].toFixed(1)}" y2="${b[1].toFixed(1)}" stroke="#3f8296" stroke-width="${i%30?.7:1.3}"/>`}
 o+=[['N',0],['E',90],['S',180],['W',270]].map(([l,d])=>{const[x,y]=rim(d,R+19);return `<text x="${x.toFixed(1)}" y="${(y+4).toFixed(1)}" font-size="12" font-weight="700" fill="${d?'#8cc9d6':'#ffb347'}" text-anchor="middle">${l}</text>`}).join('');
 if((mid||!near)&&sun&&sun.day){const[x,y]=rim(sun.az,R+8);o+=`<g transform="translate(${x.toFixed(1)} ${y.toFixed(1)})"><circle r="4.5" fill="#ffd27a"/><circle r="7.5" fill="none" stroke="#ffd27a" stroke-dasharray="2 2.7" stroke-width="2"/></g>`}
 const mk=(Y?spotsOn(pn,u):(SPOTS.list||[]).filter(q=>q.body===pn).map(q=>{const v=surfUnit(q.xyz);return Object.assign({q,v},surfTo(B,u,v))})).filter(m=>(near?m.km<SFR:surfDot(m.v,u)>.06)&&inR(...at(m))).slice(0,12),mb=[];
 if(near)o+=mk.filter(m=>m.q.r).map(m=>{const[x,y]=at(m);return `<circle clip-path="url(#sfd)" cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${(m.q.r/SFR*R).toFixed(1)}" fill="none" stroke="${SPOT_C.d}" stroke-dasharray="5 5"/>`}).join('');
 const KB=surfKeys(),rt=surfDest(window.K7ROUTE&&K7ROUTE.dest?K7ROUTE.dest():null,pn,L,SPOTS.list,B,u),rin=!!rt&&(near?rt.km<SFR:surfDot(rt.v,u)>.06)&&inR(...at(rt))&&!surfOn(KB,(q=>[q[0]-10,q[1]-10,q[0]+10,q[1]+10])(at(rt)));
 const pm=new Map(vis.filter(p=>p.ok&&p.k!=='sector').map(p=>[p,surfMsn(pn,p.n)])),pj=surfJoin([...pm.keys()].filter(p=>!(rin&&p===rt.p&&!pm.get(p))&&(!p.area||pm.get(p))).sort((a,b)=>!!pm.get(b)-!!pm.get(a)||a.i-b.i).map(p=>[p,...at(p),!!pm.get(p)]),near?9:7);
 const pl=pj.sort((a,b)=>!!pm.get(b[0])-!!pm.get(a[0])||a[0].km-b[0].km).map(([p,x,y,c])=>[p,x,y,pm.get(p),c]),bx=you?[[yx-26,yy-14,yx+26,yy+30]]:[],r0=near?5.5:3.6;
 mk.forEach(m=>{const[x,y]=at(m);if(mb.some(q=>Math.hypot(q[0]-x,q[1]-y)<14))return;mb.push([x,y,m]);bx.push([x-9,y-9,x+9,y+9])});
 pl.forEach(([,x,y])=>bx.push([x-6,y-6,x+6,y+6]));
 let rx=0,ry=0;if(rin){[rx,ry]=at(rt);bx.push([rx-11,ry-11,rx+11,ry+11])}
 o+=pl.map(([p,x,y,m])=>m?numMark(+x.toFixed(1),+y.toFixed(1),m.n):`<path d="M${x.toFixed(1)} ${(y-r0).toFixed(1)}l${r0} ${r0}l${-r0} ${r0}l${-r0} ${-r0}Z" fill="${sfCol(p.k)}" fill-opacity=".25" stroke="${sfCol(p.k)}" stroke-width="1.4"><title>${esc(p.n)}</title></path>`).join('');
 pl.unshift(...mb.filter(q=>!(rt&&rt.id&&q[2].q.id===rt.id)).map(([x,y,m])=>[{n:spotName(m.q),km:m.km,q:m.q},x,y,null,0]));
 o+=mb.map(([x,y,m])=>m.q.k==='h'&&m.q.cls&&window.K7SHIP?`<g data-ship="1" transform="translate(${x.toFixed(1)} ${y.toFixed(1)})"><circle r="18" fill="transparent"/>${K7SHIP.mark({head:m.q.head,size:28})}</g>`:`<g transform="translate(${x.toFixed(1)} ${y.toFixed(1)})"><circle r="9" fill="${SPOT_C[m.q.k]}" stroke="#0b0d10" stroke-width="2"/><g transform="translate(-6.6 -6.6) scale(.55)"><path d="${SPOT_D[m.q.k]}" fill="#0b0d10"/>${m.q.k==='d'?`<circle cx="9" cy="12" r="1.8" fill="${SPOT_C.d}"/><circle cx="15" cy="12" r="1.8" fill="${SPOT_C.d}"/>`:''}</g></g>`).join('');
 /* the squad, sc_slate_squad_nav.py */if(window.K7SQAIR)o+=K7SQAIR(pn,xyz=>{const v=surfUnit(xyz),q=Object.assign({v},surfTo(B,u,v)),p=at(q);return(near?q.km<SFR:surfDot(v,u)>.06)&&inR(...p)?p:null},you?[yx,yy]:null,bx,xyz=>{const q=surfTo(B,u,surfUnit(xyz)),a=q.b*SRAD;return[cx+Math.sin(a)*(R-20),cy-Math.cos(a)*(R-20),Y?surfTo(B,Y.u,surfUnit(xyz)).km:q.km]});
 /* the destination: amber as in the ship view, its name where there is room. Out of the picture an arrow at the edge */
 if(rt){const Yk=Y?surfTo(B,Y.u,rt.v).km:rt.km,k=Yk<10?Yk.toFixed(1):String(Math.round(Yk)),w=Math.max(rt.n.length*7.5,48)+4,box=(x,y,an)=>{const l=an==='start'?x:an==='end'?x-w:x-w/2;return[l,y-12,l+w,y+16]};let c;
  if(rin){if(you)o+=`<path class="sf-rt" clip-path="url(#sfd)" d="M${yx.toFixed(1)} ${yy.toFixed(1)}L${rx.toFixed(1)} ${ry.toFixed(1)}" stroke="#ffb347" stroke-width="1.6" stroke-dasharray="6 5" fill="none"/>`;
   o+=`<g class="sf-rt" transform="translate(${rx.toFixed(1)} ${ry.toFixed(1)})"><circle r="9.5" fill="none" stroke="#ffb347" stroke-width="2.2"/>${pm.get(rt.p)||!rt.p?'':'<circle r="4" fill="#ffb347"/>'}</g>`;
   c=[[14,1,'start'],[-14,1,'end'],[0,-26,'middle'],[0,24,'middle'],[-8,24,'start'],[8,24,'end'],[-8,-26,'start'],[8,-26,'end'],[0,-44,'middle'],[0,44,'middle']].map(([x,y,an])=>[rx+x,ry+y,an])}
  else{const a=rt.b*SRAD,r=surfEdge(a,R-13,cx,cy,KB),x=cx+Math.sin(a)*r,y=cy-Math.cos(a)*r,q=Math.sin(a)>.35?-1:Math.sin(a)<-.35?1:0,v=Math.cos(a)>0?1:-1;
   o+=`<path class="sf-rt" d="M0 -10L7.5 5L-7.5 5Z" transform="translate(${x.toFixed(1)} ${y.toFixed(1)}) rotate(${rt.b.toFixed(0)})" fill="#ffb347" stroke="#0b0d10" stroke-width="1.5"/>`;bx.push([x-9,y-9,x+9,y+9]);
   /* beside it towards the middle, over or under it, then the other side */const S1=[0,18,-18,34,-34,-50,-66],si=(k,l)=>l.map(d=>[x+k*14,y+d,k>0?'start':'end']);
   c=q?[...si(q,S1),...si(-q,S1)]:[...[24,38,52].map(d=>[x,y+v*d-(v<0?10:0),'middle']),...si(1,S1),...si(-1,S1)]}
  /* the fewest things under it, never you */const bad=([x,y,an])=>{const b=box(x,y,an),hit=q=>b[0]<q[2]&&b[2]>q[0]&&b[1]<q[3]&&b[3]>q[1];return(b[0]<82||b[2]>518||b[1]<22||b[3]>398||surfOn(KB,b)?20:0)+(you&&hit(bx[0])?9:0)+bx.filter(hit).length},[tx,ty,an]=c.reduce((a,q)=>bad(q)<bad(a)?q:a);bx.push(box(tx,ty,an));SFHIT.push([rt.id?'@'+rt.id:rt.n,rin?rx:tx,rin?ry:ty,box(tx,ty,an)]);
  o+=`<text class="sf-rt" x="${tx.toFixed(1)}" y="${ty.toFixed(1)}" font-size="13.5" font-weight="700" fill="#ffb347" text-anchor="${an}" paint-order="stroke" stroke="#0b0d10" stroke-width="3.5">${esc(rt.n)}<tspan x="${tx.toFixed(1)}" dy="12.5" font-size="11.5">${k} km</tspan></text>`}
 o+=pl.map(([p,x,y,m,c])=>{if(rin&&p===rt.p)return '';const hit=[p.q?'@'+p.q.id:p.n,x,y,null];SFHIT.push(hit);const k=near?(p.q&&p.q.r?'\u2248 ':'')+(p.km<10?p.km.toFixed(1):Math.round(p.km))+' km':'',pl1=c?' +'+c:'',w=Math.max((p.n+pl1).length*5.8,k.length*5)+4,h=k?20:10;
  for(const[dx,dy,an] of [[10,3,'start'],[-10,3,'end'],[0,-10-(k?10:0),'middle'],[0,18,'middle']]){const x0=an==='start'?x+dx:an==='end'?x+dx-w:x-w/2,b=[x0,y+dy-9,x0+w,y+dy+h-8];
   if(b[0]<82||b[2]>518||b[1]<22||b[3]>398||bx.some(q=>b[0]<q[2]&&b[2]>q[0]&&b[1]<q[3]&&b[3]>q[1]))continue;bx.push(b);hit[3]=b;
   return `<text x="${(x+dx).toFixed(1)}" y="${(y+dy).toFixed(1)}" font-size="10.5" fill="${m?'#ffb347':'#d6eef4'}" text-anchor="${an}" paint-order="stroke" stroke="#0a1b23" stroke-width="3">${esc(p.n)}${c?`<tspan fill="#7aa3ae">${pl1}</tspan>`:''}${k?`<tspan x="${(x+dx).toFixed(1)}" dy="10" font-size="9" fill="#7aa3ae">${k}</tspan>`:''}</text>`}return ''}).join('');
 /* close up: the area's name, where there is room */
 if(near&&SFR<=80)o+=vis.filter(p=>p.area&&!pm.get(p)).map(p=>{const[x,y]=at(p),w=p.n.length*7+4,b=[x-w/2,y-9,x+w/2,y+3];if(b[0]<130||b[2]>470||bx.some(q=>b[0]<q[2]&&b[2]>q[0]&&b[1]<q[3]&&b[3]>q[1]))return '';bx.push(b);return `<text x="${x.toFixed(1)}" y="${y.toFixed(1)}" font-size="10" letter-spacing=".12em" fill="#5f97a6" text-anchor="middle">${esc(p.n.toUpperCase())}</text>`}).join('');
 /* the Mission Plan's stops on this body */if(window.K7STOPS)o+=K7STOPS.surface(pn,xyz=>{const v=surfUnit(xyz),q=Object.assign({v},surfTo(B,u,v)),p=at(q);return(near?q.km<SFR:surfDot(v,u)>.06)&&inR(...p)?p:null},you?[yx,yy]:null);
 if(you){const old=surfOld(Y),me=window.K7SHIP&&K7SHIP.own();o+=`<g transform="translate(${yx.toFixed(1)} ${yy.toFixed(1)})">${old||fast?'':'<circle r="16" fill="none" stroke="#5bd1e6" stroke-opacity=".4"><animate attributeName="r" values="8;22;8" dur="2.4s" repeatCount="indefinite"/></circle>'}${me?K7SHIP.mark({head:me.head,own:true,old,size:28}):`<path d="M0 -11L7.5 8L0 4L-7.5 8Z" transform="rotate(${(HDG||0).toFixed(0)})" fill="${old?'#ffb347':'#eafcff'}" stroke="${old?'#7a5320':'#5bd1e6'}" stroke-width="1.5"/>`}</g><text x="${yx.toFixed(1)}" y="${(yy+26).toFixed(1)}" font-size="12" fill="${old?'#ffb347':'#eafcff'}" text-anchor="middle" paint-order="stroke" stroke="#0c2029" stroke-width="3">YOU</text>`}
 o+=vis.filter(p=>p.k==='sector').map(p=>{let[x,y]=at(p);const w=p.n.length*5.6;if(Math.hypot(x-cx,y-cy)<60)y=cy-118;x=Math.max(cx-R+w+8,Math.min(cx+R-w-8,x));if(sb.some(q=>Math.abs(q[0]-x)<w+q[2]&&Math.abs(q[1]-y)<16))return '';const qb=[x-w-2,y-11,x+w+2,y+3];if(bx.some(q=>qb[0]<q[2]&&qb[2]>q[0]&&qb[1]<q[3]&&qb[3]>q[1]))return '';bx.push(qb);sb.push([x,y,w]);return `<text x="${x.toFixed(1)}" y="${y.toFixed(1)}" font-size="13" letter-spacing=".2em" fill="${near?'#2f6a7c':'#1f4f5f'}" text-anchor="middle">${esc(p.n.toUpperCase())}</text>`}).join('');
 if(near)o+=surfRings(SFR).map(k=>{for(const a of[180,143,217]){const[x,y]=[cx+Math.sin(a*SRAD)*k/SFR*R,cy-Math.cos(a*SRAD)*k/SFR*R],b=[x-15,y-7,x+15,y+5];if(bx.some(q=>b[0]<q[2]&&b[2]>q[0]&&b[1]<q[3]&&b[3]>q[1]))continue;bx.push(b);return `<text x="${x.toFixed(1)}" y="${(y+2.5).toFixed(1)}" font-size="8.5" fill="#5f97a6" text-anchor="middle" paint-order="stroke" stroke="#0a1b23" stroke-width="3">${k} km</text>`}return ''}).join('');
 SFPIC={n:pn,r:B.r,u,e:A.e,n0:A.n,near,km:SFR,z,cx,cy,R};SFV0=near?null:{u,u0};return o}
var SFV0=null;
/* an old reading that moved on with you is not old until it gets vague */
const surfOld=Y=>Y.est?Y.err>1:Y.age>120,surfSays=Y=>Y.est&&Y.err>=.03?'\u00b1 '+surfErr(Y.err):surfAge(Y.est?0:Y.age);
function surfAge(a){return a<20?'JUST NOW':a<90?Math.round(a)+' S AGO':a<5400?Math.round(a/60)+' MIN AGO':Math.round(a/3600)+' H AGO'}
function surfSide(s){const pn=surfBody(s),B=SURF_SUN[pn],Y=surfYou(s);if(!Y){/* only looking: what is there by kind. On the planet without a reading: what it takes */
  const on=HERE.sys===s&&HERE.name===pn,M=surfMarks(pn),P=M.length?M:surfPts(pn).filter(p=>p[5]&&p[4]!=='sector'),n={};P.forEach(p=>n[p[4]]=(n[p[4]]||0)+1);
  return `<div class="dh">${esc(pn.toUpperCase())} · ${P.length} ${M.length?'MARKERS':'PLACES'}</div>`+Object.keys(n).sort((a,b)=>n[b]-n[a]).map(k=>`<div class="dr"><span class="sw" style="background:${sfCol(k)}"></span>${esc((SKIND[k]||[0,k.toUpperCase()])[1])}<b>${n[k]}</b></div>`).join('')
   +(on?'<div class="sfage old" style="margin-top:auto">NO POSITION</div><div class="sfage">NEEDS r_displayinfo 4 OR /showlocation</div>':`<div class="sfage" style="margin-top:auto">YOU ARE NOT ON ${esc(pn.toUpperCase())}</div>`)}
 const L=surfList(s,Y.u).filter(p=>p.ok),pc=L.filter(p=>p.k!=='sector'),pn1=pc.filter(p=>!p.area),reg=L.find(p=>p.k==='sector'),ms=MISSIONS.filter(m=>m.surf&&m.surf.pn===pn).slice(0,3);
 const arr=p=>`<i class="sfa" style="background:${sfCol(p.k)};transform:rotate(${(p.b-(HDG||0)).toFixed(0)}deg)"></i>`,km=p=>(p.km<10?p.km.toFixed(1):Math.round(p.km))+' km';
 const row=p=>`<div class="dr sfr">${arr(p)}<span>${esc(p.n)}</span><b>${km(p)}</b></div>`;
 const sun=surfSun(B,Y.u,surfNow()),at=new Date(Date.now()+(sun?sun.s:0)*1000),hh=String(at.getHours()).padStart(2,'0')+':'+String(at.getMinutes()).padStart(2,'0');
 return (ms.length?'<div class="dh">MISSIONS</div>'+ms.map(m=>{const p=pc.find(q=>q.n===m.surf.name);return p?`<div class="dr dm sfr ${m.n===pinned?'on':''}" data-pin="${m.n}"><span class="mnum s">${m.n}</span><span>${esc(p.n)}</span><b>${km(p)}</b></div>`:''}).join(''):'')
  +'<div class="dh"'+(ms.length?' style="margin-top:8px"':'')+'>NEAREST '+(surfMarks(pn).length?'MARKERS':'PLACES')+'</div>'+(surfMarks(pn).length?pn1.slice(0,Math.max(2,5-ms.length)).map(p=>row(p).replace('dr sfr','dr sfm')):pn1.slice(0,8-ms.length*2).map(row)).join('')
  +(reg?`<div class="dh" style="margin-top:8px">REGION</div><div class="dr">${esc(reg.n)}</div>`:'')
  +(!sun?'':`<div class="sfsun"><svg viewBox="-10 -10 20 20">${sun.day?'<circle r="4.5" fill="#ffd27a"/><circle r="8" fill="none" stroke="#ffd27a" stroke-width="2" stroke-dasharray="2 4.28"/>':'<path d="M3 -8A8 8 0 1 0 8 3A6.5 6.5 0 0 1 3 -8Z" fill="#9fb8d6"/>'}</svg><span class="t">${sun.next.toUpperCase()}</span><b>${surfIn2(sun.s)}<small>${hh}</small></b></div>`)+`<div class="sfage${surfOld(Y)?' old':''}"${sun?'':' style="margin-top:auto"'}>POSITION ${surfSays(Y)}</div>`}
/* near, globe, far, mid, in and out: how the planet is shown */
function surfView(v){if(v==='in'||v==='out'){surfZoom(v==='in'?1.6:1/1.6);return}SFT=performance.now();if(v==='far')SFU=SFV0?SFV0.u.map(x=>-x):null;else{if(v!=='mid')SFV=v;SFU=null}SFG=null;MAPF.manual=true;if(HOLD.on)K7HOLD.save();drawMap();mainView()}
document.addEventListener('click',e=>{const b=e.target.closest('[data-sfv]');if(b)surfView(b.dataset.sfv)});
/* turning the globe: drag, it runs on a little when let go. Only the map is redrawn, once a frame */
var SFG=null,SFQ=false,SFEND=0,SFT=0,SFP=new Map();
document.addEventListener('click',e=>{if(performance.now()-SFEND<60){e.stopPropagation();e.preventDefault()}},true);
/* the real surface behind the map on the NAV page, drawn by scene.js */
var SFPIC=null;
function surfPic(){const n=$('#navSurf'),on=mapMode==='surf'&&SFPIC&&n&&n.getClientRects().length;if(window.K7NAV)K7NAV.draw(on?n:null,on?SFPIC:null)}
function surfDraw(){SFQ=false;const u=$('#mapSurf');if(!u)return;u.innerHTML=drawSurface(mapView);const n=$('#navSurf');if(n&&n.getClientRects().length){const h=mapCopy(u.innerHTML,'n');if(n._h!==h){n._h=h;n.innerHTML=h}}surfPic();mainView()}
function surfAsk(){if(!SFQ){SFQ=true;requestAnimationFrame(surfDraw)}}
function surfTurn(dx,dy){if(!SFV0)return;SFT=performance.now();SFU=surfSpin(SFU||SFV0.u,dx,dy);surfAsk()}
function surfZoom(f){const k=SFV0?'globe':'near',r=SFZR[k];SFZ[k]=Math.max(r[0],Math.min(r[1],SFZ[k]*f));SFT=performance.now();MAPF.manual=true;surfAsk()}
/* back to you 8 seconds after the last touch. Without a reading of you it stays where you left it */
setInterval(()=>{if(!SFU||SFD||SFG||SFP.size||mapMode!=='surf'||performance.now()-SFT<8000)return;const y=surfYou(mapView);if(!y)return;const a=SFU,t0=performance.now(),g=SFG={};
 const run=now=>{if(SFG!==g)return;const f=Math.min(1,(now-t0)/700),e=f*f*(3-2*f);if(f>=1){SFU=null;SFG=null;surfDraw();return}SFU=surfGlide(a,y.u,e);surfDraw();requestAnimationFrame(run)};requestAnimationFrame(run)},500);
const surfAt=e=>{const s=e.target.closest&&e.target.closest('#mapSurf,#navSurf,.phsvg svg');return s&&mapMode==='surf'&&surfOK(mapView)?s:null};
document.addEventListener('wheel',e=>{if(!surfAt(e))return;e.preventDefault();surfZoom(Math.exp(-e.deltaY*.0015))},{passive:false});
document.addEventListener('click',e=>{const s=surfAt(e);if(!s||!window.K7MAP||!K7MAP.big()||e.target.closest('[data-sfv],[data-pin]'))return;const m=s.getScreenCTM();if(!m||!m.a)return;const n=surfHit(SFHIT,(e.clientX-m.e)/m.a,(e.clientY-m.f)/m.d,26/m.a);if(n)KMAIN.act('card:'+encodeURIComponent(n))});
/* two fingers: the zoom follows their distance */
document.addEventListener('pointerdown',e=>{const s=surfAt(e);if(!s||e.target.closest('[data-sfv]'))return;SFP.set(e.pointerId,[e.clientX,e.clientY]);if(SFP.size===2){SFD=null;SFG=null;const[a,b]=[...SFP.values()];SFP.d=Math.hypot(a[0]-b[0],a[1]-b[1]);for(const id of SFP.keys())try{s.setPointerCapture(id)}catch(_){}}},true);
document.addEventListener('pointermove',e=>{if(!SFP.has(e.pointerId))return;SFP.set(e.pointerId,[e.clientX,e.clientY]);if(SFP.size!==2)return;const[a,b]=[...SFP.values()],d=Math.hypot(a[0]-b[0],a[1]-b[1]);if(SFP.d>10&&d>10)surfZoom(d/SFP.d);SFP.d=d},true);
['pointerup','pointercancel'].forEach(n=>document.addEventListener(n,e=>{if(SFP.delete(e.pointerId)&&SFP.size)SFEND=performance.now()},true));
document.addEventListener('pointerdown',e=>{const s=e.target.closest&&e.target.closest('#mapSurf,#navSurf,.phsvg svg');if(!s||mapMode!=='surf'||!SFV0||SFP.size>1||e.target.closest('[data-sfv]'))return;
 const r=s.getBoundingClientRect(),k=Math.min(r.width/440,r.height/420)*178*SFZ.globe;SFG=null;SFD={s,id:e.pointerId,x:e.clientX,y:e.clientY,k,on:false,vx:0,vy:0,t:e.timeStamp}});
document.addEventListener('pointermove',e=>{const d=SFD;if(!d||e.pointerId!==d.id)return;const x=e.clientX-d.x,y=e.clientY-d.y;if(!d.on){if(Math.hypot(x,y)<6)return;d.on=true;MAPF.manual=true;try{d.s.setPointerCapture(d.id)}catch(_){}}
 const dt=Math.max(1,e.timeStamp-d.t);d.vx=.6*d.vx+.4*x/d.k/dt;d.vy=.6*d.vy+.4*y/d.k/dt;d.x=e.clientX;d.y=e.clientY;d.t=e.timeStamp;surfTurn(x/d.k,y/d.k)});
function surfUp(e){const d=SFD;if(!d||e.pointerId!==d.id)return;SFD=null;if(!d.on)return;
 /* a tap right after a drag is not a tap on a pin */
 SFEND=performance.now();
 const g=SFG={x:d.vx,y:d.vy,t:performance.now()};if(e.timeStamp-d.t>80||matchMedia('(prefers-reduced-motion:reduce)').matches)g.x=g.y=0;
 const v=Math.hypot(g.x,g.y);if(v>.0025){g.x*=.0025/v;g.y*=.0025/v}/* a flick runs on by 45 degrees at most */
 const run=now=>{if(SFG!==g)return;const dt=Math.min(40,now-g.t);g.t=now;const f=Math.exp(-dt/320);g.x*=f;g.y*=f;if(Math.hypot(g.x,g.y)<.00004){SFG=null;surfDraw();return}surfTurn(g.x*dt,g.y*dt);requestAnimationFrame(run)};requestAnimationFrame(run)}
document.addEventListener('pointerup',surfUp);document.addEventListener('pointercancel',surfUp);
/* the phone's page is rebuilt every second: not under the finger */
"""
