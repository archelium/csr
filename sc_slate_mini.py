"""Kestrel's map on MAIN: small under the speed, large in place of the ship or the body. Part of /live/main.js.

There is one map. NAV's own panel and its lists move into MAIN (slots "nmap" and "nside" of #m3) and back to #page-nav where MAIN has
no room for them. One set of plan pictures, one camera, one squad layer.

miniStep decides the size: the map is large, the ship or the body takes its place in danger and by hand at any time. The map returns
after ten calm seconds. Nothing changes while a finger is on the screen."""

# pure, tests/test_slate_mini.py runs it in Node
MINI_MODEL_JS = r"""
/* CALM: quiet time before the map returns. IN, OUT, SEAT: how long a new situation has to hold, the edge of a site flickers.
   LIT, AGAIN: being hit is a light that stays on or comes again. TURN: a finger was on its way to the old picture */
const MINI = {CALM: 10000, IN: 1200, OUT: 5000, SEAT: 600, LIFT: 500, LIT: 1500, AGAIN: 10000, TURN: 600, PIN: 270, CARD: 300, ROOMY: 384};
/* hand: the size you chose, null: the map. keep: the same for the seat and on foot, it outlasts a fight */
function miniNew(keep) { return {big: true, place: null, hand: null, keep: Object.assign({seat: null, foot: null}, keep), next: null, since: 0, danger: false, own: false, calm: 0}; }
const miniKeep = m => m.place === null ? null : m.keep[m.place === 'seat' ? 'seat' : 'foot'];
const miniBase = m => m.hand !== false;
/* s: {now, foot, site, danger, held, hold, down, peek}. held: a finger is down or was a moment ago. hold: the size HOLD keeps, null in AUTO.
   down: down or dead, your body shows. peek: a 3D map or COMBAT VIEW is open, both need the large picture.
   Returns true when the size changed */
function miniStep(m, s) {
  const was = m.big, place = s.foot ? (s.site ? 'site' : 'open') : 'seat';
  if (m.place === null) { m.place = place; if (m.hand === null) m.hand = miniKeep(m); else m.keep[place === 'seat' ? 'seat' : 'foot'] = m.hand; }
  if (place === m.place) m.next = null;
  else if (place !== m.next) { m.next = place; m.since = s.now; }
  if (s.held) { if (m.calm && !s.danger) m.calm = Math.max(m.calm, s.now - MINI.CALM + 1); return false; }
  if (s.danger) { m.danger = true; m.calm = 0; }
  else if (m.danger) { m.danger = false; m.calm = s.now; }
  if (m.next !== null) {
    const need = m.next === 'site' ? MINI.IN : m.next === 'seat' || m.place === 'seat' ? MINI.SEAT : MINI.OUT;
    if (s.now - m.since >= need) { const seat = m.place === 'seat'; m.place = m.next; m.next = null; if (seat !== (m.place === 'seat')) m.hand = miniKeep(m); }
  }
  if (!m.danger && (!m.calm || s.now - m.calm >= MINI.CALM)) { m.calm = 0; if (m.own) { m.own = false; m.hand = miniKeep(m); } }
  const base = s.hold == null ? miniBase(m) : !!s.hold;
  m.big = base && !s.peek && !(s.hold != null && s.down) && !((m.danger || m.calm) && !m.own);
  return m.big !== was;
}
/* did Kestrel change the pictures by itself. o: {changed, force: something you tapped, known: it was running before, peek, was: a 3D map or COMBAT VIEW is open, was open} */
const miniSelf = o => !!o.changed && !o.force && !!o.known && !!o.peek === !!o.was;
/* the column beside the picture down to the keys: {e: how much further, w: how wide the contract is then}. null where the layout is another one or the contract would
   get too narrow. S: the picture, P: the contract */
function mbExtra(kind, S, P, other) {
  if (kind !== 'col' || other) return null;
  const e = Math.round(P[1] + P[3] - S[1] - S[3]), w = Math.round(S[0] + S[2] - P[0] - 247);
  return e > 40 && w >= MINI.PIN ? {e, w} : null;
}
/* the alert in the narrow contract: two lines at most. The head says FAILURE already, the seconds since then go */
const alShort = t => String(t || '').replace(/ FAILURE(?= \u00b7)/, '').replace(/ \u00b7 \d+ s$/, '');
/* a size chosen by hand is kept. In a fight only until it is over */
function miniHand(m, big) { m.big = m.hand = !!big; m.own = m.danger || m.calm > 0; if (!m.own && m.place !== null) m.keep[m.place === 'seat' ? 'seat' : 'foot'] = m.hand; }
/* being hit: a shield side fell under the game's HIT light, or the light stays on or comes again. One short light alone is a scrape (0.9 s in the
   recordings, 2 s and more under fire). r: null or what it gave before */
function hitReal(r, lit, now, fell) {
  r = r || {lit: false, at: 0, last: -1e12, n: 0, real: false};
  const gone = now - r.last > MINI.AGAIN, n = Object.assign({}, r, gone ? {n: 0, real: false} : {});
  if (lit) { if (!r.lit) { n.n++; n.at = now; } n.last = now; if (n.n > 1 || now - n.at >= MINI.LIT) n.real = true; }
  if (fell) { n.last = now; n.real = true; }
  n.lit = !!lit;
  return n;
}
/* what takes the large picture from the map. o: {hold, stay: you went back to the map in a fight on this server, hits, lock, warn, down, was: it is taken already}.
   HOLD only gives way to hits. {fight, danger} */
function mapYields(o) {
  const fight = !o.stay && !!(o.hits || o.lock && (!o.hold || o.was));
  return {fight, danger: fight || !o.hold && !!(o.warn || o.down)};
}
/* going back to the map in a fight counts until you leave the server. st: the page for no server, sh: the server now */
const stayOver = (stay, st, sh) => !!stay && (['closed', 'menu', 'join', 'lost'].includes(st) || !!sh && stay !== '?' && sh !== stay);
/* the two panels between small (0) and large (1). up: true growing, false shrinking. The one that grows is there first */
function miniRects(S, M, p, up) {
  const e = t => t * t * (3 - 2 * t), mix = (a, b, t) => a.map((v, i) => v + (b[i] - v) * t);
  let a = p, b = p;
  if (up === true) b = e(Math.min(1, p * 2.1)); else if (up === false) a = 1 - e(Math.min(1, (1 - p) * 2.1));
  return [mix(S, M, a), mix(M, S, b)];
}
/* the Mission Plan's stops still ahead, numbered. The ones at one place share a mark: [{t: '1' or '1,3', i: the first's index, s}] */
function stopMarks(stops, keep) {
  const out = [];
  (stops || []).forEach((s, i) => { if (!keep(s)) return; const k = [s.body, s.marker || s.name].join('|'), m = out.find(q => q.k === k); if (m) m.n.push(i + 1); else out.push({k, n: [i + 1], i, s}); });
  return out.map(m => ({t: m.n.length > 3 ? m.n[0] + '+' + (m.n.length - 1) : m.n.join(','), i: m.i, s: m.s}));
}
/* a planet from far above shows whole, low it shows what is around you. Between the two heights nothing changes */
function wholeBody(was, alt) { return alt == null ? was : alt > 120000 ? true : alt < 80000 ? false : was; }
/* a fight with the map as the large picture: the small ship gives way to shield sides and hits. Under a Master Warning it stays, it shows what failed.
   s: {foot, travel, big, warn, combat: COMBAT VIEW is on or something just hit or locked you} */
const fightOn = s => !!s.combat && !!s.big && !s.foot && !s.travel && !s.warn;
/* the panel as SVG. o: {v: {F, R, B, L} or {S} in %, state: '' or 'OFF' or 'NONE', L: [{k, d, t}] newest first, now, W, H, ship: size -> SVG}.
   The hits stand beside the ring, on a narrow map under it. As many as there is room for */
const FIGHT_N = {F: 'Front', R: 'Right', B: 'Rear', L: 'Left', S: 'Shield', H: 'Hull'};
function fightSvg(o) {
  const {v, W, H} = o, T = (x, y, t, z, c, a, w) => `<text x="${x.toFixed(1)}" y="${y.toFixed(1)}" font-size="${z}" font-weight="${w || 700}" fill="var(--${c})" text-anchor="${a || 'middle'}">${t}</text>`;
  const col = 78, under = W - col < 206 && H > 250, side = under ? W : W - col, room = 26, RW = under ? 118 : 0;
  const r = Math.max(18, Math.min(62, (side - 118) / 2, (H - RW - 66) / 2)), cx = side / 2, cy = under ? r + 36 : H / 2;
  const c = p => p == null ? 'lb' : p <= 15 ? 'rd' : p <= 50 ? 'am' : 'bl', at = d => [cx + Math.sin(d * Math.PI / 180) * r, cy - Math.cos(d * Math.PI / 180) * r].map(q => q.toFixed(1)).join(' ');
  const pc = p => p == null ? '\u2014' : Math.round(p) + '%', tc = p => c(p) === 'bl' ? 'tx' : c(p);
  const four = !('S' in v), val = o.state ? null : four ? null : v.S;
  let h = '';
  if (four && !o.state) {
    for (const [k, a] of [['F', 0], ['R', 90], ['B', 180], ['L', 270]]) h += `<path d="M${at(a - 38)}A${r} ${r} 0 0 1 ${at(a + 38)}" fill="none" stroke="var(--${c(v[k])})" stroke-width="9" stroke-linecap="round"${v[k] != null && v[k] < 1 ? ' stroke-dasharray="1 13"' : ''}/>`;
    h += T(cx, cy - r - 14, pc(v.F), 20, tc(v.F)) + T(cx, cy + r + 27, pc(v.B), 20, tc(v.B)) + T(cx + r + 9, cy + 7, pc(v.R), 20, tc(v.R), 'start') + T(cx - r - 9, cy + 7, pc(v.L), 20, tc(v.L), 'end');
  } else {
    const n = 2 * Math.PI * r;
    h += `<circle cx="${cx}" cy="${cy}" r="${r}" fill="none" stroke="#262c33" stroke-width="9"/>` + (val > 0 ? `<circle cx="${cx}" cy="${cy}" r="${r}" fill="none" stroke="var(--${c(val)})" stroke-width="9" stroke-linecap="round" stroke-dasharray="${(n * Math.min(100, val) / 100).toFixed(1)} ${n.toFixed(1)}" transform="rotate(-90 ${cx} ${cy})"/>` : '') + T(cx, cy + r + 27, o.state || pc(val), 20, o.state ? 'lb' : tc(val));
  }
  h += `<g transform="translate(${cx.toFixed(1)} ${cy.toFixed(1)})">${o.ship(Math.round(r * 1.1))}</g>`;
  const x = under ? 14 : W - col + 2, y0 = under ? cy + r + 58 : Math.max(24, H / 2 - 92), rows = Math.max(0, Math.floor((H - y0 - 8) / (under ? room : 44))), L = o.L.slice(0, Math.min(4, rows));
  const ago = t => { const s = Math.max(0, Math.floor((o.now - t) / 1000)); return s < 60 ? s + ' s' : Math.floor(s / 60) + ' min'; };
  h += T(x, y0, 'HITS', 12, 'lb', 'start', 600) + (L.length ? '' : T(x, y0 + 24, 'None', 14, 'lb', 'start', 600));
  L.forEach((q, i) => {
    const k = q.k === 'H' ? 'rd' : 'tx', d = '\u2212' + Math.round(q.d) + '%', y = y0 + (under ? 24 + i * room : 24 + i * 44);
    h += under ? T(x, y, FIGHT_N[q.k], 14, k, 'start', 600) + T(W * .62, y, d, 14, k, 'end') + T(W - 12, y, ago(q.t), 12, 'lb', 'end', 600)
      : T(x, y, FIGHT_N[q.k], 14, k, 'start', 600) + T(x, y + 18, d, 14, k, 'start') + T(W - 8, y + 18, ago(q.t), 12, 'lb', 'end', 600);
  });
  return h;
}
/* ---- the list beside the map: only what helps right now ----
   A: the map decides, SITE shows the site, SURFACE places and services, SYSTEM jump goals. B: two tabs over it, NOW and PLACES */
const SIDE = 'A', SIDE_ROW = 29, SIDE_HEAD = 26;
/* s: {map: site, grid, surf, loc or sys, foot, combat, small, sq: the squad's rows stand over the list already, tab, svc: a service is chosen,
   n: {block: rows there are}}. Gives the blocks in the order they stand: [id, first rows, most rows, height without rows, who goes last].
   A block without rows is left out */
function sidePlan(v, s) {
  const N = s.n, H = SIDE_HEAD, now = [], places = [], sys = [];
  /* the squad isn't in it: on foot its rows stand over the list, in a seat its tiles under the map */
  if (s.combat) now.push(['guns', 1, 5, H, 1], ['cm', 1, 1, H + 1, 2]);
  else if (s.foot) {
    now.push(['died', 1, 1, 0, 0]);
    if (v === 'A' && !s.sq && !s.small) now.push(['suit', 2, 2, 0, 4]);
    now.push(['ship', 1, 1, 0, 0]);
    if (!s.small) now.push(['marks', 1, 3, H, 1]);
    if (s.map === 'site') now.push(['doors', 2, 6, H, 2]);
    else now.push(['near', 1, 5, H, 2]);
    if (s.map !== 'site' && !s.small && v === 'A') now.push(['save', 1, 1, 18, 3]);
  } else now.push(['died', 1, 1, 0, 0], ...(N.route ? [['route', 1, 5, H, 1]] : [['near', 1, 5, H, 1]]));
  places.push(['died', 1, 1, 0, 0], ['svc', 1, 1, 21, 1], ...(s.svc ? [['svl', 2, 9, 21, 2]] : [['spots', 1, 4, H, 3], ['near', 2, 9, H, 2]]), ['save', 1, 1, 18, 4]);
  sys.push(['died', 1, 1, 0, 0], ['svc', 1, 1, 21, 1], ...(s.svc ? [['svl', 2, 9, 21, 2]] : [['jump', 2, 9, H, 2], ['planets', 2, 8, H, 2], ['spots', 1, 3, H, 3]]), ['where', 2, 2, H, 9], ['stops', 3, 3, H, 9]);
  const far = s.map === 'surf' ? places : s.map === 'sys' || s.map === 'loc' ? sys : null;
  let L = v === 'B' ? [['tabs', 1, 1, 9, 0], ...(s.tab === 'places' && !s.combat ? (s.map === 'sys' || s.map === 'loc' ? sys : places) : now)] : s.combat || s.small || !far ? now : far;
  if (s.small) L = L.filter(b => b[0] !== 'tabs');
  if (!s.combat) L = [['clear', 1, 1, 9, 1], ...L];
  return L.filter(b => N[b[0]] > 0);
}
/* how many rows each gets in `room` pixels: first the least of each, the most important first, then more from the top. The last ones of the
   system list (9) always come, they are what the arrow leads to. {id: rows} */
function sideFit(L, N, room) {
  const out = {}, tail = L.filter(b => b[4] === 9), top = L.filter(b => b[4] !== 9);
  let left = room - (tail.length ? 31 : 0);
  for (const b of [...top].sort((p, q) => p[4] - q[4])) { const n = Math.min(b[1], N[b[0]]); let k = n; while (k > 0 && b[3] + k * SIDE_ROW > left) k--; if (k > 0 && (k === n || b[0] !== 'suit')) { out[b[0]] = k; left -= b[3] + k * SIDE_ROW; } }
  for (const b of top) if (out[b[0]]) { const more = Math.min(Math.min(b[2], N[b[0]]) - out[b[0]], Math.floor(left / SIDE_ROW)); if (more > 0) { out[b[0]] += more; left -= more * SIDE_ROW; } }
  for (const b of tail) out[b[0]] = Math.min(b[2], N[b[0]]);
  return out;
}
/* time to the next sunrise or sunset */
function sunText(sec) { const m = Math.max(0, Math.round(sec / 60)); return m < 1 ? 'now' : m < 60 ? m + ' min' : Math.floor(m / 60) + ' h' + (m % 60 ? ' ' + m % 60 + ' min' : ''); }
if (typeof module !== 'undefined') module.exports = {MINI, miniNew, miniBase, miniStep, miniHand, miniSelf, mbExtra, alShort, hitReal, mapYields, stayOver, miniRects, stopMarks, wholeBody, fightOn, fightSvg, sidePlan, sideFit, sunText};
"""

# in MAIN's shadow root. kd: MAIN has the map, kb: it is large
MINI_CSS = r"""
#mm,#ovr{display:none}#mm{--rc:228px}
#scP{display:none}.kd #scP{display:block;grid-area:sc;min-width:0;min-height:0}.kd #mn{position:relative}.kd :is(#sc,#mm,#ovr){position:absolute;grid-area:auto}.kd #sc{z-index:2}.kd :is(#you,#pin,#deck){position:relative}.kd #you,.kd #pin,.kd #deck{z-index:7}.sqh #you>:not(#sqs){visibility:hidden}#pin:has(.al,.sh) #pinc{visibility:hidden}.kd #tabs{display:none}.kd.br #tabs{display:grid}.kd #tabs.two{top:13px;width:228px}.kd.br #ovr #cvb{top:65px!important}
:is(.kd,.kc) #mm{display:flex;flex-direction:column;min-width:0;background:#14181c;border-radius:7px;box-shadow:var(--edge);overflow:hidden;contain:layout paint}
#mm header{display:flex;align-items:center;gap:9px;height:28px;flex:none;padding:0 6px 2px 13px;white-space:nowrap;cursor:pointer}#mm header b{font-size:14.5px;letter-spacing:.03em;flex:0 1 auto;min-width:0;overflow:hidden;text-overflow:ellipsis}#mm header span{font-size:13px;color:var(--lb);overflow:hidden;text-overflow:ellipsis;flex:1 9 0;min-width:0}#mm header span.a{color:var(--am);flex:none}#mm .np{position:absolute;left:7px;top:7px;z-index:3;padding:3px 8px;border-radius:4px;background:#0b0e11e0;color:var(--am);font-size:12px;font-weight:700;letter-spacing:.04em;pointer-events:none}.kb #mm .np{display:none}
.nhd:not(.kb) #mm header{display:none}.nhd:not(.kb) #msn{margin-top:1px}.kb #mm header{height:28px;cursor:default;padding-right:calc(var(--rc) + 24px)}.kb #mm header b{font-size:16px}
#mm .bd{flex:1;min-height:0;position:relative;margin:0 5px 5px}.kb #mm .bd{margin-right:calc(var(--rc) + 19px)}
#fgt{display:none;position:absolute;left:0;top:78px;width:100%;height:calc(100% - 78px);pointer-events:none;border-radius:4px;background:#0d1013;font-family:var(--ff);font-variant-numeric:tabular-nums}.fgt #fgt{display:block}.fgt #view{visibility:hidden}.fgt #num #nf{display:none}
/* what stands at the right edge of the large picture, ship or map */
.kd #ovr{display:block;z-index:6;pointer-events:none}#ovr>*{pointer-events:auto}.kd #ovr{--rc:228px}.kd.insp:not(.kb) #ovr{--rc:288px}
#ovr #cvb{top:13px;width:var(--rc)}.kb #ovr #cvb{top:5px}.br #ovr #cvb{top:97px}
#ovr>#hz,#ovr>#sq{position:absolute!important;z-index:7;right:14px;top:58px;width:var(--rc);border-radius:6px;overflow:hidden;box-shadow:var(--edge)}#ovr>#hz{height:var(--hz);background:#0b0d10}.kd.br:not(.kb) #ovr>#hz,.kd.br:not(.kb) #ovr>#sq{display:none!important}
#ovr>#sq{display:grid!important;gap:5px;padding:0!important;background:none;box-shadow:none;overflow-x:hidden;overflow-y:auto;scrollbar-width:none;height:auto!important;max-height:var(--sqm);top:52px;grid-template-rows:26px!important;grid-auto-rows:var(--sqr)!important}#ovr>#sq>:not(h3):not(button):not(.dn){display:none!important}#ovr>#sq h3{display:flex!important;margin:0;font-weight:600;font-size:12px;letter-spacing:.1em;color:var(--lb);height:26px;align-items:center;justify-content:space-between}
#ovr .sq{padding:4px 8px 4px 13px;column-gap:8px;grid-template-columns:30px minmax(0,1fr) auto;min-width:0}#ovr .sq>*{min-width:0}#ovr .sq.mo{grid-template-columns:auto minmax(0,1fr);padding-left:12px}#ovr .sq.mo div{gap:5px}#ovr .sq>.nr{width:28px;height:28px;font-size:16px}#ovr .sq .nm,#ovr .sq .ds{font-size:16px}#ovr .sq .lo span{font-size:12px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}#ovr .sq .lo:not(.t){grid-template-columns:42px minmax(0,1fr);gap:6px}#ovr .sq .lv,#sqn.dock .sq .lv{display:none}/* narrow: the name has the first line for itself, the key is its symbol */:is(#ovr,#sqn.dock) .sq.dn .nm em,:is(#ovr,#sqn.dock) .sq.dn .lo .wd,:is(#ovr,#sqn.dock) .sq .go b{display:none}:is(#ovr,#sqn.dock) .sq.dn .lo{grid-template-columns:auto auto minmax(0,1fr);gap:5px}:is(#ovr,#sqn.dock) .sq.dn .lo .ds{gap:4px;font-size:15px}:is(#ovr,#sqn.dock) .sq.dn .lo span:not(.wd){text-overflow:clip;overflow:visible;letter-spacing:-.02em}:is(#ovr,#sqn.dock) .sq.dn .lo em{display:block;font:inherit;font-size:14px;font-weight:700;color:var(--rt)}:is(#ovr,#sqn.dock) .sq.dead .lo em{color:var(--lb)}:is(#ovr,#sqn.dock) .sq .go{width:44px;padding:8px 0 0;display:grid;place-items:center}:is(#ovr,#sqn.dock) .sq .go svg{display:block;width:21px;height:21px}
#sqn.dock .rs{grid-auto-rows:46px;padding:0 5px 5px}#sqn.dock.nors>section:first-child{display:none}#sqn.dock .sq{padding:3px 6px 3px 12px;column-gap:7px;grid-template-columns:26px minmax(0,1fr) auto}#sqn.dock .sq>.nr{width:25px;height:25px;font-size:15px}#sqn.dock .sq .nm,#sqn.dock .sq .ds{font-size:15px}#sqn.dock .sq .lo:not(.t){grid-template-columns:30px minmax(0,1fr);gap:5px}#sqn.dock .sq .lo span{font-size:12px}#sqn.dock .ml{display:flex;flex-wrap:wrap;height:auto;min-height:0;gap:5px 7px;padding:6px;overflow:visible}#sqn.dock .ml>*{min-width:0}#sqn.dock .ml>.mt{flex:none}#sqn.dock .ml>div:nth-child(2){flex:1 1 70px}#sqn.dock .ml small{display:flex;flex-wrap:wrap;height:auto;overflow:visible}#sqn.dock .ml .ds{flex:none;font-size:15px}#sqn.dock .ml .bs{flex:1 0 100%;display:flex;gap:5px}#sqn.dock .ml .bs:empty{display:none}#sqn.dock .ml .bs .cap{flex:1;height:36px;min-width:0}
.kd #ovr #list{top:calc(var(--hz) + 67px);width:var(--rc);max-height:var(--lh);overflow:hidden}.kd.br:not(.kb) #ovr #list{top:115px;max-height:none}.kd:not(.br).sqf #ovr #list{top:calc(var(--sqh) + 61px)}
.kd:not(.br) #ovr #list .svr{display:none}.kb #ovr>#list,.kb #ovr>#zoom,.kb #ovr>#det{display:none!important}
#nls{position:absolute;display:none;right:9px;width:calc(var(--rc) + 10px);bottom:7px;overflow-y:auto;overflow-x:hidden;scrollbar-width:none;touch-action:pan-y;padding:0 5px}.kb #nls{display:flex;flex-direction:column;gap:8px}#mc{flex:none}#mc:empty{display:none}#nls.pl #ml{order:2}
#nmo{display:none;position:absolute;right:14px;bottom:7px;width:var(--rc);height:26px;z-index:8;border-radius:5px;background:var(--cap);box-shadow:var(--caps);color:var(--t2);place-items:center}.kb.nmo #nmo{display:grid}.kb.nmo #nls{bottom:38px;-webkit-mask:linear-gradient(#000 calc(100% - 26px),transparent);mask:linear-gradient(#000 calc(100% - 26px),transparent)}.k2.kb #nmo{left:14px;right:14px;width:auto}
#nls #ml{flex:none}
/* the list: rows of 29, headings of 26 */
.sd h4{margin:5px 0 3px!important}.sd p,.sd p.t{height:29px}.sd p .ic{width:16px;height:16px;color:var(--lb);flex:none}.sd p b{display:flex;align-items:center;justify-content:flex-end;gap:7px;flex:none}.sd .mt{width:20px;height:20px;flex:none}.sd .mt .ic{width:13px!important;height:13px!important;color:inherit!important}.sd p b.x{color:var(--lb);font-weight:600}.sd p.foc{background:#1b2128;box-shadow:-6px 0 0 #1b2128,6px 0 0 #1b2128}
.sd .mb{display:flex;gap:5px;height:29px}.sd .mb button{flex:1;height:26px;border-radius:4px;font-size:11.5px;font-weight:700;letter-spacing:.04em;color:var(--t2);background:var(--cap);box-shadow:var(--caps)}.sd .svr{height:44px;margin:0 0 6px}.sd .svr button{height:44px}.sd .cm2{height:30px}.sd>.key{display:flex;width:100%;height:32px;margin-bottom:6px}.sd #msv{height:36px!important;margin-top:9px}.sd .r3 b{width:44px;text-align:right}.sd .r3.hd{height:21px;font-size:11.5px;color:var(--lb)}.sd .r3.hd b{color:var(--lb);font-weight:600}.sd .r3.hd span{letter-spacing:.1em;font-weight:600}
.sd .tb{display:grid;grid-template-columns:1fr 1fr;gap:5px;height:38px}.sd .tb button{height:32px;border-radius:5px;font-size:12px;font-weight:700;letter-spacing:.05em;color:var(--t2);background:var(--cap);box-shadow:var(--caps)}.sd .tb .on{background:linear-gradient(180deg,#f3f7fa,#cdd7e0 40%,#b5c0cb);color:#0b0d10}
.kb.nohz #ovr>#hz{display:none}#nls .ls{position:static;width:auto;max-height:none!important;overflow:visible!important}#nls .sel{padding:9px 12px 11px;margin-bottom:8px}#nls .svr button{font-size:9px;letter-spacing:0}#nls #msv{height:38px;width:100%;display:flex;align-items:center;justify-content:center;gap:7px;border-radius:5px;font-size:12px;font-weight:700;letter-spacing:.05em;color:var(--t2);background:var(--cap);box-shadow:var(--caps);margin-top:9px}#msv .ic{width:17px;height:17px}#msv.w{background:linear-gradient(180deg,#ffd08a,#ffb347 45%,#d98a1e)!important;color:#0b0d10!important;letter-spacing:0!important;line-height:13px}#msv.g{background:linear-gradient(180deg,#a6f5c8,#4fe08f 45%,#2fae69)!important;color:#0b0d10!important}
/* xc, a tablet lying down with room for both: the column beside the picture goes down to the keys (--xe further), the pinned contract ends where the map ends.
   xcn: the contract is under 310 wide */
.xc #pin{margin-right:247px}.xc #ovr::before{content:"";position:absolute;right:0;bottom:0;width:242px;height:calc(var(--xe) + 9px);background:#0b0d10;border-radius:0 0 7px 7px;box-shadow:inset -1px -1px 0 #ffffff0a,0 1px 0 #000}.xc.kb #ovr::before{background:#14181c}
.xc #ovr #cds{bottom:calc(11px + var(--xe))}.xc.insp:not(.kb) #ovr #list{bottom:calc(62px + var(--xe))}.xc.tps #ovr #zoom{bottom:calc(13px + var(--xe))}
/* the card of a place has the whole column, its key at the lower end */
.xc.kb #mc:not(:empty){flex:1 0 auto;display:flex}#nls .sel{position:relative;inset:auto}#nls .sel :is(b.h,small){padding-right:42px}#nls .xs{flex:1;min-width:0;display:flex;flex-direction:column;margin:0}.xs .key{margin-top:auto;flex:none}.xs b.h{font-size:15.5px;white-space:normal;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical}
.cx{position:absolute;right:5px;top:5px;width:44px;height:44px;border-radius:5px;display:grid;place-items:center;background:var(--cap);box-shadow:var(--caps);color:var(--t2)}.cx .ic{width:20px;height:20px}
.rmy .xs dl{gap:8px 8px;font-size:13.5px}.rmy .xs .key{height:42px;font-size:13px}
/* what stands in the contract's place, at its width */
.xc #pin h3>span{min-width:0;display:block;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.xc #pin h3>span>svg,.xc #pin h3>span>span>svg{vertical-align:-3px;margin-right:6px}.xc #pin h3 em{flex:none;white-space:nowrap}.xcn #pin .pcw{display:none}.xc #pin .pay b{font-size:25px}.xc #pin .pay span{margin-right:8px}.xcn #pin .pay b{font-size:21px}
.xc #pin .al{display:grid;grid-template-columns:auto minmax(0,1fr);grid-template-rows:minmax(0,1fr) auto;gap:4px 12px;padding:6px 10px}.xc .al .tm{min-width:64px}.xc .al .tm b{font-size:34px;line-height:34px}.xc .al>div:nth-child(2){padding-right:34px}.xcn .al>div:nth-child(2) span{font-size:14px}.xc .al span{font-size:15.5px;line-height:17px}.xc .al em{font-size:12px;line-height:14px;white-space:normal;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.xc .al .t2{grid-column:1/-1;display:flex;justify-content:space-between;align-items:baseline;border:0;padding:2px 2px 0;box-shadow:0 -1px 0 #ffffff30}.xc .al .t2 b{font-size:18px;line-height:20px}.xc .al button.go{grid-column:1/-1;width:100%;max-width:none;height:36px;grid-template-columns:28px auto minmax(0,1fr);grid-template-rows:1fr}.xc .al button.go .wl{grid-row:1;width:28px;height:28px}.xc .al button.go span{align-self:center}.xc .al button.go small{align-self:center;text-align:right}
/* Kestrel changed the pictures by itself */
.hdlt #mtb .sw.on{animation:hdl 2s ease-out}@keyframes hdl{0%,70%{box-shadow:0 0 0 2px #fff,0 0 16px 5px #dcebf8}100%{box-shadow:0 0 0 0 #fff0,0 0 0 0 #dcebf800}}
/* the order line lies on the map or the ship, never under the lists */
#ovr #cds{width:min(560px,calc(100% - var(--rc) - 38px))}
/* the small ship or body */
.kb #sc #num{display:grid;grid-template-columns:auto auto auto;column-gap:16px;width:auto;left:12px;right:8px;top:8px;justify-content:start}.kb.foot #ng,.kb #flt,.kb #cap,.kb #ban{display:none!important}.kb #nf{grid-row:1/3;grid-column:3;align-self:end;display:none;grid-template-columns:repeat(2,31px);gap:2px;height:auto}.kb.sbx #nf{display:grid}.kb #nf span{padding:1px 0;display:flex;justify-content:space-between;align-items:center;padding:0 3px;height:17px}.kb #nf span b{font-size:11.5px}.kb.sbx #num{column-gap:9px}.kb #num>*{margin:0!important}.kb #num>i{grid-row:1;letter-spacing:.06em}.kb #num>#ng{grid-row:3;grid-column:1/-1;justify-self:start;height:18px}.kb #num>b{grid-row:2;font-size:30px!important;line-height:34px!important;height:34px!important}
.kb #view::before,.kb #view::after{display:none}.kb slot[name=pips]{display:none}
.kd #fl>:not(#phS){position:relative;z-index:7;background:#14181c}#fl>#phS{padding:0;background:none;min-height:0}
/* upright: the 3D view is wide and low, the map stands beside the numbers */
:is(.kd.port,.kd.edge) #fl>#phS{grid-column:2;grid-row:1/6}
.kd.k2 #ovr #list{top:58px!important;left:auto;right:14px;bottom:auto;width:var(--rc);max-height:var(--lh);background:none}.kd.k2 #ovr #cvb{width:var(--rc)}.kd.tall.hd #list{display:block}.k2 .sq .lv{display:none}
/* standing up: the lists go under the large map, the order line over the whole width */
.k2.kb :is(#mm,#ovr){--rc:172px}.k2.kb #mm .bd{margin-right:5px;margin-bottom:calc(var(--lbh) + 12px)}.k2.kb #nls{left:9px;right:9px;width:auto;top:auto!important;height:var(--lbh)}.k2.kb.nmo #nls{height:calc(var(--lbh) - 31px)}.k2 #ovr #cds{width:calc(100% - 24px)}.kb.flk #ovr #cds{left:80px;width:min(500px,calc(100% - var(--rc) - 106px))}/* the cards lie over the picture under the map, nothing covers the map */.k2.kb #ovr #cds,.k2.kb.flk #ovr #cds{left:12px;width:calc(100% - 24px);bottom:calc(13px - var(--mh,0px))}.k2.ord:not(.kb) #ovr #zoom{bottom:calc(var(--cdh,56px) + 20px)}
/* phone: a card under the ship, a tap opens NAV */
.kc #mm{order:1;height:252px;border-radius:7px}.kc.br #mm{display:none}/* the map first, the ship in danger */.kc.mpf:not(.br) #mm{order:-1;height:340px}/* the speed stays in the first view, the squad comes after it */.ph.mpf.sqh #you{order:2}.kc #mm.dd{height:296px}#mm:not(.dd) #mdd{display:none}#mdd{display:flex;align-items:center;gap:10px;flex:none;height:40px;margin:0 5px 4px;padding:0 12px;border-radius:5px;font-size:15px;font-weight:600;color:var(--tx);background:var(--cap);box-shadow:var(--caps)}#mdd .ic{width:20px;height:20px;flex:none}#mdd span{flex:1;text-align:left}#mdd.on{background:linear-gradient(180deg,#b5c0cb,#dfe7ee 30%,#eef3f7);color:#0b0d10}#mdd.on .ic{color:#b3202c}#mdd s{width:0;height:0;border:4.5px solid transparent;border-bottom:10px solid var(--lb);border-top:0;flex:none;display:inline-block;margin-right:9px;vertical-align:1px}#mdd.on s{border-bottom-color:#0b0d10}.kc #mm .bd{margin:0 5px 5px}
/* the warning says it, the row over it said the same */
:is(.port,.edge) #env:has(>em.a,>em.r)>:is(i,span):nth-of-type(2){display:none}
@media (prefers-reduced-motion:reduce){#mm *{transition:none!important}}
"""

# on the page itself, for NAV's panels while they are inside MAIN
MINI_PAGE_CSS = r"""
.navdock{display:contents}.navdock[slot=nmap]{display:block;position:absolute;inset:0}
.navdock .navmapp{position:absolute;inset:0;padding:0!important;margin:0!important;border:0!important;background:none!important;box-shadow:none!important;gap:0!important}.navdock .navmapp::before,.navdock .navmapp::after{display:none!important}
.navdock .navmapp>.ph{margin:0 0 5px!important;padding:0!important;border:0!important;min-height:44px;height:44px;flex:none;display:flex;gap:10px;align-items:center;background:none!important;box-shadow:none!important}.navdock .navmapp>.ph>.r,.navdock .navmapp #plH,.navdock.plon .navmapp>.ph,.navdock:not(.spc) .navmapp>.ph{display:none!important}.navdock .navmapp>.ph .mapmodes{margin-left:auto;display:flex}.navdock .navmapp>.ph :is([data-z="surf"],#plTab,.hdk){display:none!important}/* SPACE is lit over it. The key is only there to come back from LOCAL */.navdock .mapmodes:has([data-z="loc"][hidden]) [data-z="sys"]{display:none!important}#app .navdock .navmapp>.ph button{height:44px;min-width:58px;padding:0 10px!important;font-size:13px;letter-spacing:.04em}
.navdock .mapwrap .dist{display:none!important}.navdock .mapwrap{background:#0d1013;border-radius:4px;overflow:hidden}
.navdock [data-sfv],.navdock.small #plM .k .vt{display:none!important}.navdock.small .navmapp>.ph,.navdock.small #plK,.navdock.small #plZ,.navdock.small #sqring{display:none!important}.navdock.small #plC{width:30px!important;height:30px!important;right:6px!important;top:6px!important}.navdock.small #plS{left:8px;bottom:7px}.navdock.small #shCard{display:none!important}
/* small: only what can be read */.navdock.small .mapwrap svg [font-size="9"],.navdock.small .mapwrap svg [font-size="8.5"]{display:none}.navdock.small .mapwrap svg [font-size="10"]{font-size:13px}.navdock.small .mapwrap svg [font-size="10.5"],.navdock.small .mapwrap svg [font-size="11"]{font-size:14.5px}.navdock.small .mapwrap svg [font-size="12"]{font-size:16px}#app.wide .navdock.small .mapwrap svg [font-size="12"]{font-size:13px}#plSE text{font-size:13.5px;font-weight:700;fill:#f6f8fa}
.navdock.small #navPlan,.navdock.small .mapwrap{pointer-events:none}.navdock.ord:not(.small) :is(#plZ,#plS){bottom:calc(var(--cdh,56px) + 18px)}
.navdock:not(.small) #plK{width:58px;max-height:calc(100% - 20px);grid-auto-rows:minmax(0,52px);gap:5px}.navdock:not(.small) #plK:has(>:nth-child(4)){height:calc(100% - 20px)}.navdock #plK .pkey{min-width:0;min-height:0;width:58px;padding:0}.navdock #plK .pkey[data-plf="a"]{font-size:14px}
.navdock .navside{display:none!important}.plnear:not(:has(.nr)){display:none!important}.navdock.old .navside{flex:none!important;display:flex!important;flex-direction:column;gap:8px;overflow:visible!important;min-width:0}.navdock .navside>*{min-width:0;flex:none!important}.navdock .navside .kv{display:flex;flex-wrap:wrap;justify-content:space-between;gap:0 8px}.navdock .navside .kv b{white-space:normal;text-align:right;margin-left:auto}.navdock .navside .row{flex-wrap:wrap}
#app.phone .navdock #navPlan{flex:1;height:auto}#app.phone .navdock .navmapp .mapwrap{flex:1}#app.phone .navdock .navmapp .mapwrap svg{flex:1!important;height:100%!important;aspect-ratio:auto}
.navdock .plnear .rows{display:block!important}.navdock .plnear .nr{min-height:40px;grid-template-columns:22px minmax(0,1fr) auto;gap:8px}.navdock .plnear .nr svg{width:20px;height:20px}.navdock .plnear .nr b{font-size:15px}.navdock .plnear .nr small{font-size:12.5px}.navdock .plnear .nr em{font-size:20px}
"""

MINI_JS = r"""
/* ---------- the map on MAIN ---------- */
const MB={on:false,kind:null,m:miniNew((()=>{try{return JSON.parse(localStorage.getItem('k7.big'))}catch(e){return null}})()),p:1,an:0,hr:null,hot:false,sw:null,d3k:'',down:new Set(),up:-1e9,flat:false,S:[0,0,1,1],M:[0,0,1,1],fz:null,sig:''};
const mbDiv=(id,h)=>{const e=document.createElement('div');e.id=id;if(h)e.innerHTML=h;return e},mbBox=(e,r)=>{st(e,'left',r[0]+'px');st(e,'top',r[1]+'px');st(e,'width',Math.max(0,r[2])+'px');st(e,'height',Math.max(0,r[3])+'px')};
const mbCalm=matchMedia('(prefers-reduced-motion:reduce)');
const mmE=document.createElement('section'),ovrE=mbDiv('ovr','<div id="nls"><div id="mc"></div><div id="ml"></div><slot name="nside"></slot></div><button id="nmo" type="button" data-a="nmore" aria-label="More"><svg class="ic" viewBox="0 0 24 24"><path d="M5 9l7 7 7-7"/></svg></button>'),phS=mbDiv('phS'),scP=mbDiv('scP'),DOCK=['nmap','nside'].map(n=>{const e=document.createElement('div');e.slot=n;e.className='navdock';return e});
mmE.id='mm';mmE.innerHTML=`<div id="mtb"></div><header><b></b><span></span></header><div id="msn" role="status" hidden></div><button id="mdd" type="button"></button><div class="bd"><slot name="nmap"></slot><i class="np" hidden></i><div id="sfk" hidden></div></div>`;
Q('#mn').append(scP,mmE,ovrE);Q('#sc').insertAdjacentHTML('beforeend','<svg id="fgt" role="img" aria-label="Shields and hits"></svg>');
const NAVM=document.querySelector('#page-nav .navmapp'),NAVL=document.querySelector('#page-nav .navside'),NAVG=NAVM&&NAVM.parentNode;
/* the map is on screen: on its own page or in MAIN */
window.K7MAP={on:()=>!!document.querySelector(MB.kind?'#page-ship.on':'#page-nav.on'),cls:(c,on)=>{for(const e of[document.getElementById('page-nav'),...DOCK])e.classList.toggle(c,!!on)},small:()=>!!MB.kind&&!mbBig(),/* a 3D map is the large picture */d3:()=>!!mb3D(),docked:()=>MB.on,big:()=>mbBig(),
 /* the size without a fight, a 3D map or COMBAT VIEW: what HOLD keeps. A phone's map is its first card */base:()=>phone||miniBase(MB.m),/* a map's key in a fight: you want the map */want:()=>{if(MB.on&&MB.fight0&&!mbBig())mbTap(true)},
 /* AUTO again: the size that fits where you are, at once */auto:()=>{const b=MB.m.big;MB.m=miniNew();MB.m.big=b;mbKeep();L4=VT=0;if(MB.on)mbStep(true)}};
const mbBig=()=>MB.on&&MB.m.big;
/* how MAIN shows it. col: the map in the flight column, its picture (horizon, suit) at the edge of the 3D view, the two trade places.
   two: a bar standing up has room for both, one over the other. card: a phone has a small card, a tap opens NAV */
const mbKind=()=>OFF.on||!NAVM?null:phone?document.querySelector('#page-ship.on')?'card':null:RTC.contains('tall')?'two':'col';
function mbDock(k){if(MB.kind===k)return;const was=MB.kind,home=()=>{NAVG.append(NAVM,NAVL);DOCK.forEach(d=>d.remove())},parts=()=>['#cvb','#list','#det','#zoom','#cds'].map(Q).filter(Boolean);
 if(was){home();if(was!=='card'&&!phone)Q('#sc').append(...parts());RTC.remove('kb','xc','xcn','rmy');mbThaw();for(const e of[Q('#sc'),mmE,ovrE])for(const p of['left','top','width','height','zIndex'])st(e,p,'')}
 MB.kind=k;MB.on=!!k&&k!=='card';RTC.toggle('kd',MB.on);RTC.toggle('kc',k==='card');RTC.toggle('k2',k==='two');
 if(k){const pn=document.getElementById('page-nav');for(const c of['plon','plgrid','plnopos','navsq'])for(const d of DOCK)d.classList.toggle(c,pn.classList.contains(c));DOCK[0].append(NAVM);HOST.append(DOCK[0]);if(k!=='card'){DOCK[1].append(NAVL);HOST.append(DOCK[1]);ovrE.append(...parts())}}
 K7PLAN.S.big=null;K7PLAN.S.scale=1;K7PLAN.S.drawn=null;Q('#fl')._h=null;LAYK='';mbColumn()}
/* the picture of the flight column stands at the right edge, the map takes its place */
function mbColumn(){ovrE.querySelectorAll(':scope>#hz,:scope>#sq').forEach(e=>e.remove());if(MB.kind!=='col')return;const e=Q('#fl>#sq')||Q('#fl>#hz');if(e){e.replaceWith(phS);ovrE.append(e)}}
function mbMeasure(){const mn=Q('#mn'),a=mn.getBoundingClientRect(),z=a.width/mn.clientWidth||1,at=e=>{const b=e.getBoundingClientRect();return[(b.left-a.left)/z,(b.top-a.top)/z,b.width/z,b.height/z]},g=5;let S=at(scP);if(S[2]<200||S[3]<120)return false;const col=MB.kind==='col';
 if(col){const m=at(phS);if(m[3]>20)MB.M=m}else if(S[2]>S[3]){const w=Math.round((S[2]-g)*.58);MB.M=[S[0]+w+g,S[1],S[2]-w-g,S[3]];S=[S[0],S[1],w,S[3]]}else{const h=Math.round((S[3]-g)*(MB.m.big?.66:.56)),lb=Math.round(h*.36)+'px';ovrE.style.setProperty('--lbh',lb);mmE.style.setProperty('--lbh',lb);MB.M=[S[0],S[1]+h+g,S[2],S[3]-h-g];S=[S[0],S[1],S[2],h]}
 const pb=at(Q('#pin')),X=mbExtra(MB.kind,S,pb,RTC.contains('port')||RTC.contains('edge')),xe=X?X.e:0;RTC.toggle('xc',!!X);RTC.toggle('xcn',!!X&&X.w<310);ovrE.style.setProperty('--xe',xe+'px');
 MB.S=S;mbBox(ovrE,[S[0],S[1],S[2],S[3]+xe]);ovrE.style.setProperty('--mh',Math.round(MB.M[3])+'px');const h=S[3],hx=h+xe,cv=RTC.contains('cv')&&!foot,nohz=SIDE==='A'&&col&&MB.m.big&&foot&&!RTC.contains('sqf')&&LIFE.st==='ok',hz=nohz?-9:col?Math.max(150,Math.min(cv?236:282,h-(cv?263:232))):-9,n=RT.querySelectorAll('#ovr>#sq>:is(button,.dn)').length,big=MB.m.big,row=n>4||h<440?46:62,sqa=big?Math.max(120,h-58-170):h-120,/* whole rows only */sqm=26+Math.max(1,Math.floor((sqa-26)/(row+5)))*(row+5),sqh=Math.min(sqm,26+n*(row+5)),sq=col&&RTC.contains('sqf'),v={'--hz':hz+'px','--sqr':row+'px','--sqm':sqm+'px','--sqh':sqh+'px'};
 MB.lh=Math.max(0,sq?hx-sqh-61-62:hx-hz-67-62);v['--lh']=MB.lh+'px';for(const k in v)if(ovrE['_'+k]!==v[k]){ovrE['_'+k]=v[k];ovrE.style.setProperty(k,v[k])}
 RTC.toggle('nohz',nohz);{const t=sq?52+sqh+9:58+hz+9;st(Q('#nls'),'top',t+'px');MB.room=(MB.kind==='two'&&big?Math.round(h*.36):hx-t-7);RTC.toggle('rmy',xe>0&&MB.room>=MINI.ROOMY)}return true}
/* the 3D view keeps its size while it moves and is only scaled. Its canvas is made new once, at the end */
function mbFreeze(r){if(MB.fz)return;MB.fz=[r[2],r[3]];Object.assign(Q('#view').style,{inset:'auto',left:0,top:0,width:r[2]+'px',height:r[3]+'px',transformOrigin:'0 0'})}
function mbThaw(){if(!MB.fz)return;MB.fz=null;Object.assign(Q('#view').style,{inset:'',left:'',top:'',width:'',height:'',transform:''});if(SC)SC.wake(20)}
function mbPlace(up){const[s,m]=miniRects(MB.S,MB.M,MB.p,up),sc=Q('#sc'),big=MB.m.big;mbBox(sc,s);mbBox(mmE,m);if(MB.fz){const k=Math.max(s[2]/MB.fz[0],s[3]/MB.fz[1]);Q('#view').style.transform=`translate(${(s[2]-MB.fz[0]*k)/2}px,${(s[3]-MB.fz[1]*k)/2}px) scale(${k})`}
 st(sc,'zIndex',up==null?(big?5:2):up?5:2);st(mmE,'zIndex',up==null?(big?2:4):up?2:5);if(window.PLON)K7PLAN.view();else if(mapMode==='surf'&&typeof surfPic==='function')/* the planet's picture lies where the map is, it goes along */surfPic()}
/* SC_PADS asks: the small picture has its numbers over it and nothing beside it */
const mbPads=()=>mbBig()?[8,8,foot?54:74,12]:MB.on&&S.port?[44,246,foot?12:14,foot?10:6]:null;
function mbShow(){const big=mbBig();RTC.toggle('kb',big);DOCK[0].classList.toggle('small',!big);if(SC)SC.small=big;if(big){S.br=null;if(SC)SC.home&&SC.home()}
 /* the pulse round you would paint the whole small map again with every picture */for(const e of NAVM?NAVM.querySelectorAll('.mapwrap svg'):[])if(MB.kind&&!big||mbCalm.matches){e.pauseAnimations();e.setCurrentTime(.6)}else e.unpauseAnimations();
 /* metres over the height of the large map, over the width of the small one */
 K7PLAN.S.big=big?1:null;K7PLAN.S.scale=!MB.kind||big?1:.9;K7PLAN.S.nk=0;if(typeof drawMap==='function'&&MODEL.live)drawMap();L4=VT=0}
function mbGo(){if(!MB.on)return;const to=MB.m.big?1:0,from=MB.p,n=++MB.an;if(to===from){mbShow();mbMeasure();mbPlace();return}
 const old=miniRects(MB.S,MB.M,from)[0];mbMeasure();if(mbCalm.matches){MB.p=to;mbShow();mbMeasure();mbPlace();return}
 mbFreeze(old);mbShow();mbMeasure();const t0=performance.now(),up=to>from,f=t=>{if(n!==MB.an)return;const q=Math.max(0,Math.min(1,(t-t0)/300));MB.p=from+(to-from)*q*q*(3-2*q);if(q<1){mbPlace(Math.abs(to-from)>.9?up:null);requestAnimationFrame(f)}else{MB.p=to;mbThaw();mbPlace()}};requestAnimationFrame(f)}
function mbHand(big){/* to the map: the combat view goes, also one that came by itself, until the next fight */if(big&&CV.on){CV.on=CV.manual=false;CV.sup=true}miniHand(MB.m,big);mbKeep();if(HOLD.on){HOLD.big=!!big;K7HOLD.save()}mbGo()}
const mbKeep=()=>{try{localStorage.setItem('k7.big',JSON.stringify(MB.m.keep))}catch(e){}};
/* you swapped the map with the ship */
function mbTap(big){/* back to the map in a fight: it stays for this server */if(big&&MB.fight0)HOLD.stay=mbShard()||'?';K7HOLD.big(big);mbHand(big)}
const mbShard=()=>((MODEL.log||{}).server||{}).shard||null;
/* ---- the Mission Plan's stops on every map. A dashed way leads to the next one ---- */
window.K7STOPS=(()=>{const L=()=>{const r=routeOf();return r?r.stops:[]},
 small=()=>K7MAP.small()?1.35:1,badge=(x,y,m,z=small())=>{const w=Math.max(20,8+m.t.length*8);return`<g class="stp" transform="translate(${x.toFixed(1)} ${y.toFixed(1)}) scale(${z})"><rect x="${-w/2}" y="-10" width="${w}" height="20" rx="10" fill="${m.i?'#2a323b':'#ffb347'}" stroke="${m.i?'#cfd9e2':'#0b0d10'}" stroke-width="1.6"/><text y="4.600" text-anchor="middle" style="font-size:13px;font-weight:700;stroke:none;fill:${m.i?'#f6f8fa':'#0b0d10'}">${m.t}</text></g>`},
 way=(a,b)=>`<path d="M${a[0].toFixed(1)} ${a[1].toFixed(1)}L${b[0].toFixed(1)} ${b[1].toFixed(1)}" fill="none" stroke="#000" stroke-opacity=".6" stroke-width="5"/><path d="M${a[0].toFixed(1)} ${a[1].toFixed(1)}L${b[0].toFixed(1)} ${b[1].toFixed(1)}" fill="none" stroke="#ffb347" stroke-width="2" stroke-dasharray="5 5"/>`,
 draw=(M,at,me)=>{const P=M.map(m=>[m,at(m)]).filter(q=>q[1]),n=P.find(q=>!q[0].i);return(n&&me?way(me,n[1]):'')+P.reverse().map(([m,p])=>badge(p[0],p[1],m)).join('')};
 const sysAt=(s,at)=>{const sys=x=>String(x||'').toLowerCase()===s,M=[];stopMarks(L(),q=>sys(q.system)).forEach(m=>{const n=at(m.s.marker)?m.s.marker:m.s.body&&(at(m.s.body)?m.s.body:(BODN[m.s.body]||[])[1]),o=M.find(q=>q.at===n);if(!n)return;if(o)o.t+=','+m.t;else M.push({...m,at:n})});return M},off=p=>p&&[p[0]+13*small(),p[1]-13*small()];
 return{/* at: name -> its point. A stop on the ground counts for its planet or moon */
 points:(s,at)=>sysAt(s,at).map(m=>off(at(m.at))).filter(Boolean),system:(s,at,me)=>draw(sysAt(s,at),m=>off(at(m.at)),me)+(()=>{const q=S.goal&&(SPOTS.list||[]).find(x=>x.id===S.goal&&x.sys===s&&x.body),p=q&&(at(q.body)||at((BODN[q.body]||[])[1]));return p?(me?way(me,p):'')+`<circle cx="${p[0].toFixed(1)}" cy="${p[1].toFixed(1)}" r="${(11*small()).toFixed(1)}" fill="none" stroke="#ff8a94" stroke-width="2.5"/>`:''})(),
 surface:(pn,at,me)=>draw(stopMarks(L(),q=>q.body===pn&&q.xyz),m=>at(m.s.xyz),me),
 plan:(P,y)=>{const g=document.getElementById('plStops'),E=document.getElementById('plSE'),v=document.getElementById('plV');if(!g||!v)return;const k=P.S.k||1,W=v.clientWidth,H=v.clientHeight,c=P.S.cam;let h='',e='';
  for(const m of stopMarks(L(),q=>q.xyz&&q.body===P.S.d.body)){const[a,b,z]=m.s.xyz,p=P.far(a/1e3,b/1e3,z/1e3);if(!p)continue;const x=(p.px-c.x)*k,Y=(p.py-c.y)*k,r=K7SHIP.edge(x,Y,W,H,[26,26,26,40]);
   if(!m.i&&y)h=`<path d="M${y.x.toFixed(1)} ${y.y.toFixed(1)}L${p.px.toFixed(1)} ${p.py.toFixed(1)}" fill="none" stroke="#000" stroke-opacity=".6" stroke-width="7" vector-effect="non-scaling-stroke"/><path d="M${y.x.toFixed(1)} ${y.y.toFixed(1)}L${p.px.toFixed(1)} ${p.py.toFixed(1)}" fill="none" stroke="#ffb347" stroke-width="3" stroke-dasharray="8 7" vector-effect="non-scaling-stroke"/>`+h;
   if(!r)h+=badge(p.px,p.py,m,+(1/k).toFixed(4));else if(!m.i){/* and clear of the arrow to your ship */const sh=/translate\(([\d.]+) ([\d.]+)\)/.exec((document.getElementById('plE')||{}).innerHTML||''),q=K7SHIP.free(r,W,H,P.keys().concat(P.busy(),sh?[[+sh[1]-20,+sh[2]-26,+sh[1]+20,+sh[2]+34]]:[]));e=`<g transform="translate(${q.x.toFixed(0)} ${q.y.toFixed(0)})"><g transform="rotate(${Math.round(q.a/3)*3})"><path d="M0-22L7-13H-7z" fill="#ffb347"/></g>${badge(0,0,m,1)}${y?`<text y="25">${kmT(Math.hypot(p.px-y.x,p.py-y.y)/1e3)}</text>`:''}</g>`}}
  h+=diedPlan(P,y,k);put(g,h);put(E,e)}}})();
/* ---- when ---- */
for(const[n,d]of[['pointerdown',1],['pointerup',0],['pointercancel',0]])addEventListener(n,e=>{d?MB.down.add(e.pointerId):MB.down.delete(e.pointerId);MB.up=performance.now()},true);
addEventListener('blur',()=>MB.down.clear());
const mbHeld=()=>MB.down.size>0||performance.now()-MB.up<MINI.LIFT,mbDanger=()=>S.life!=='ok'||MB.hot||waOn();
/* hits, a missile lock, a Master Warning, down or dead: does the ship or the body take the large picture */
function mbWhy(now){const a=MODEL.ann||{},lit=!foot&&!!MODEL.live&&a.hit==='maj',lock=!foot&&a.misl==='maj';/* hitTick counts a side only under the HIT light and not while shields run down by themselves */const fell=!foot&&!!HITT&&HITT.list.some(x=>x.k!=='H'&&Date.now()-x.t<1000);MB.hr=hitReal(MB.hr,lit,now,fell);const hits=(lit||fell)&&MB.hr.real;MB.hot=hits||lock;
 if(stayOver(HOLD.stay,OFF.o&&OFF.o.st,mbShard())){HOLD.stay=null;K7HOLD.save()}
 const y=mapYields({hold:HOLD.on,stay:HOLD.stay,hits,lock,warn:waOn(),down:S.life!=='ok',was:MB.m.danger});if(y.fight)MB.fight0=true;else if(!MB.m.danger&&!MB.m.calm)MB.fight0=false;return y.danger}
const mbSize=(danger,force)=>{const now=performance.now(),peek=!!S.br||!foot&&CV.on&&CV.manual,known=MB.m.place!==null,was=MB.peek,b=miniStep(MB.m,{now,foot:onFoot(),site:!!(LP.at&&!LP.at.grid),danger,held:!force&&mbHeld(),hold:HOLD.on?phone||HOLD.big:null,down:S.life!=='ok',peek});MB.peek=peek;if(b&&!force)MB.sw={t:now,big:MB.m.big};if(miniSelf({changed:b,force,known,peek,was}))mbLight();return b};
/* AUTO lights up for two seconds: it was Kestrel, not you. In the top bar and over the map */
function mbLight(){clearTimeout(MB.lit);for(const c of[RTC,app.classList])c.add('hdlt');MB.lit=setTimeout(()=>{for(const c of[RTC,app.classList])c.remove('hdlt')},2000)}
/* the small map shows what the large 3D map does, the lit key belongs to both. The ship is drawn in the same scene as that map, it can't stand beside it */
function mb3Step(){const k=mb3D(),q=k&&k+S.sys;if(MB.d3k===q)return;MB.d3k=q;if(q){MAPF.manual=true;mapView=k==='sys'?S.sys:HERE.sys;mapMode=k==='surf'&&surfOK(mapView)?'surf':'sys';localAnchor=null}planShow();if(q)drawMap()}
function mbStep(force){const danger=mbWhy(performance.now());{const o=Q('#cds');if(o&&MB.on&&o.parentNode!==ovrE)ovrE.append(o)}const k=mbKind();if(k!==MB.kind){/* NAV was open while the game was closed: its map is in MAIN now, large */const nav=!!k&&k!=='card'&&!!document.querySelector('#page-nav.on');mbDock(k);MB.sig='';if(nav)go('ship');if(MB.on){MB.p=MB.m.big?1:0;mbShow();if(mbMeasure())mbPlace()}else mbShow();lay();if(nav)mbHand(true)}if(k==='card'){if(MODEL.live&&seat)mbSize(danger,force);RTC.toggle('mpf',MB.m.big);mbHead();return}if(!MB.on||!MODEL.live||!seat)return;
 if(mbSize(danger,force))mbGo();mb3Step();
 const sg=[Q('#mn').clientWidth,Q('#mn').clientHeight,LAYK,scP.offsetHeight,RTC.contains('cv'),RTC.contains('sqf'),foot,S.life,RT.querySelectorAll('#ovr>#sq>:is(button,.dn)').length,phS.offsetHeight].join();if(sg!==MB.sig&&!MB.fz){MB.sig=sg;if(mbMeasure())mbPlace();if(SC)SC.fit()}
 /* high over a planet: all of it, unless you chose */if(mapMode==='surf'&&!HOLD.on&&!MAPF.manual&&!S.foot&&!window.PLON){const w=wholeBody(SFV==='globe',(MODEL.flight||{}).alt);if(w!==(SFV==='globe')){SFV=w?'globe':'near';SFU=null;drawMap()}}
 RTC.toggle('flk',!!window.PLON&&document.querySelectorAll('#plK>*').length>3);{const e=Q('#nls'),more=mbBig()&&e.scrollHeight-e.clientHeight-e.scrollTop>6;if(MB.more!==more){MB.more=more;RTC.toggle('nmo',more)}}
 for(const c of['ord','ord2'])DOCK[0].classList.toggle(c,RTC.contains(c)&&!(MB.kind==='two'&&mbBig()));DOCK[0].classList.toggle('spc',mapMode!=='surf');mbHead()}
/* the small ship in a fight */
function mbFight(){const q=MODEL.flight.quantum||{},on=fightOn({foot:onFoot()||S.life!=='ok',travel:q.state==='traveling',big:mbBig(),warn:waOn(),combat:MODEL.live&&!!MODEL.ship&&(CV.on||MB.hot)});if(MB.fight!==on){MB.fight=on;RTC.toggle('fgt',on);L4=0}if(!on)return;
 const e=Q('#fgt'),W=e.clientWidth,H=e.clientHeight;if(W<120||H<120)return;put(e,fightSvg({v:shieldVals(),state:NOSH()?'NONE':S.off?'OFF':'',L:HITT?HITT.list:[],now:Date.now(),W,H,ship:z=>K7SHIP.mark({head:0,own:true,size:z})}))}
/* where you died, for the lists and the key on a phone's map card: [spot, marker, action, text] */
function mbDead(){const q=diedNow(SPOTS.list,surfNow()),m=q&&!S.nopos&&(S.mkn||[]).find(x=>x[3][5].id===q.id);return q&&[q,m,m?'to:'+encodeURIComponent(m[0]):'spot:'+q.id,m?(q.r?'\u2248 ':'')+kmT(m[1]):esc(shortN(q.body||'Space'))]}
function mbDied(){const d=MB.kind==='card'&&S.life==='ok'&&!DC.card&&mbDead(),e=Q('#mdd');cls(mmE,'dd',!!d);if(d){e.dataset.a=d[2];cls(e,'on',d[1]?routeKey()===d[1][0]:S.goal===d[0].id);put(e,spotIc('d')+'<span>Last Death</span><b>'+(d[1]?mbArr(d[1][2]-(S.foot?mr3():A.hd||0)):'')+d[3]+'</b>')}}
function mbHead(){mbDied();mbFight();sunPart();const h=mmE.querySelector('header');let b,s,old='';if(window.PLON){const f=K7PLAN.S.floor,y=K7PLAN.S.you,up=K7SHIP.title();b=up||(LP.d.grid?'GRID':K7PLAN.S.auto&&y&&y.inside&&y.floor==null?'BETWEEN FLOORS':f?plFl(f.b.F[f.i].n)[0]:K7PLAN.S.auto&&y?'OUTSIDE':'WHOLE SITE');s=f&&!up?plB(f.b):LP.d.grid?LP.d.body:LP.d.name;const a=K7PLAN.S.seen==null?1e9:plNow()-K7PLAN.S.seen;if(a>8){s=K7PLAN.gone(a)?'NO POSITION':K7PLAN.ageText(a).toLowerCase();old='a'}}
 else if((MODEL.flight.quantum||{}).state==='traveling'&&!S.foot){b='QUANTUM JUMP';s=shortN(MODEL.flight.quantum.dest||QTD||'')}else if(mapMode==='surf'){b=String(surfBody(mapView)||'').toUpperCase();s=placeNow()||'';if(!S.nopos&&PL.Y&&PL.Y.keep&&surfOld(PL.Y)){s=K7PLAN.ageText(PL.Y.age).toLowerCase();old='a'}}else if(mapMode==='loc'){b='LOCAL';s=anchorFor(mapView)||''}else{b=SYSN[mapView]+' SYSTEM';s=placeNow()||''}
 /* "NYX I Nyx I" */if(String(s).toUpperCase()===String(b).toUpperCase())s='';
 const np=mmE.querySelector('.np'),small=!mbBig();hide(np,!old);if(old)put(np,esc(s));put(h.children[0],esc(b));put(h.children[1],old&&small?'':esc(s));h.children[1].className=old&&small?'':old;
 /* small: the lit key and the top bar say it already. A floor, a jump and a place inside a planet's local map have their line */RTC.toggle('nhd',small&&(!window.PLON||mmE.clientHeight<330&&!old)&&mapMode!=='loc'&&(MODEL.flight.quantum||{}).state!=='traveling');mbTabs()}
/* the keys over the map. AUTO or MANUAL is among them where the top bar has no room for the switch */
function mbSurf(){const e=Q('#sfk'),on=mbBig()&&mapMode==='surf'&&!window.PLON;hide(e,!on);if(!on)return;const g=!!SFV0,you=!!surfYou(mapView),k=(v,t,c)=>`<button type="button" data-a="sfv:${v}" class="${c||''}">${t}</button>`;put(e,(you?k('near','AROUND YOU',g?'':'on')+k('globe','WHOLE PLANET',g?'on':''):'')+(g?k(SFU?'mid':'far',SFU?you?'TO YOU':'RESET':'FAR SIDE'):'')+k('out','\u2212','z')+k('in','+','z'))}
/* a 3D map is the large picture: the keys say which one it is and change it */
const mb3D=()=>MB.on&&S.br&&D3()?S.br==='system'?'sys':'surf':'';
function mbTabs(){mbSurf();const d3=mb3D(),H=d3?{on:false}:HOLD,n=d3||K7HOLD.now(),t=(k,l)=>`<button type="button" data-a="map3:${k}" class="${holdKey(H,k,n,K7HOLD.can(k))}" aria-pressed="${k===n}">${l}</button>`;put(Q('#mtb'),`<button type="button" data-a="hold" class="sw ${HOLD.on?'am':'on'}">${HOLD.on?'MANUAL':'AUTO'}</button>`+t('site',window.PLON&&LP.d&&LP.d.grid?'GRID':'SITE')+t('surf','SURFACE')+t('sys','SPACE')+'<button type="button" class="xp" data-a="grow" aria-label="Large Map"><svg class="ic" viewBox="0 0 24 24"><path d="M14 4h6v6M20 4l-7 7M10 20H4v-6M4 20l7-7"/></svg></button>')}
/* ---- what NAV and the 3D maps have beside the map: services, places, your spots, the card with its way there ---- */
const mbRow=(i,t,b,o={})=>`<p class="${o.a?'t':''} ${o.c||''}"${o.a?` data-a="${o.a}"`:''}>${i}<span>${o.h||esc(t)}</span><b class="${o.b||''}">${b}</b></p>`,mbArr=d=>arrow(d);
/* where every block takes its rows from: [how many there are, rows -> HTML] */
function mbBlocks(small){const q=SQ(),W=SQW(),mr=small?S.foot?mr3():A.hd||0:0,P=K7PLAN,at=window.PLON&&!LP.d.grid&&P.S.you&&P.S.seen!=null&&!P.gone(plNow()-P.S.seen)?P.S.you:null,doors=at?P.near(at):[],pos=!S.nopos,
  sh=S.foot&&pos&&(S.mkn||[]).find(x=>x[3][5].k==='h'),s0=!sh&&S.foot&&pos&&S.ship0&&!S.ship0.sign?S.ship0:null,places=pos?(PL.near||[]).filter(x=>x[1]>.03):[],dd=mbDead(),dn=dd&&dd[1],spots=pos?(S.mkn||[]).filter(x=>x[3][5].k!=='h'&&x!==dn):[],marks=q&&W?[...q.marks].sort((a,b)=>b.forYou-a.forYou||a.age-b.age):[],here=mapView===HERE.sys,r=routeOf(),D=nvDrive(),fq=MODEL.flight.qt,rows=here?nvRows():[],
  pl=here?[]:(STARMAP[mapView]||[]).filter(x=>x[1]==='planet'),st=[...document.querySelectorAll('#navStops .row:not(.unit)')],zone=k=>(document.getElementById(k)||{}).textContent||'\u2014',G={};
 weapons.forEach(w=>{const k=w[0]+' '+w[1];(G[k]=G[k]||[0,0,true])[0]++;if(w[2]&&w[3])G[k][1]++;if(!w[2])G[k][2]=false});const guns=Object.entries(G),ss=spotState(),X=S.foot?suitState():null,
  fuel=d=>{const u=D?nvFuel(D,d):null,no=u!=null&&fq!=null&&u>fq;return`<b class="${no?'r':''}">${u==null?'\u2014':no?'NO':u<1?'<1 %':Math.round(u)+' %'}</b>`};
 return{tabs:[1,()=>`<div class="tb"><button data-a="side:now" class="${MB.tab==='places'?'':'on'}">NOW</button><button data-a="side:places" class="${MB.tab==='places'?'on':''}">PLACES</button></div>`],
 clear:[S.route&&!DC.on&&!(S.sel&&routeKey()===S.sel.n)?1:0,()=>'<button class="key" data-a="clear">CLEAR ROUTE</button>'],
 suit:[X?2:0,()=>{const t=outT==null||MODEL.env.temp==null?null:outT,R=X.X;return mbRow(ic('x-alt'),'Outside',t==null?'\u2014':k2tn(t)+' \u00b0C',{b:X.T.ok||MODEL.env.cabin?'':'r'})+mbRow(ic('x-warn'),'Radiation',R.rate>0?R.rate.toFixed(1)+' REM/s':'none',{b:R.lv==='bad'?'r':R.lv==='warn'?'a':''})}],
 ship:[sh||s0?1:0,()=>sh?mbRow(ic('x-ship'),sh[3][0]||SH().short||'Your Ship',mbArr(sh[2]-mr)+kmT(sh[1]),{a:'to:'+encodeURIComponent(sh[0]),c:(small?routeKey()===sh[0]:S.sel&&S.sel.n===sh[0])?'on':''}):(()=>{const e=s0.e-A.U[0],n=s0.n-A.U[1];return mbRow(ic('x-ship'),SH().short||'Your Ship',mbArr(Math.atan2(e,n)/R2-mr)+kmT(Math.hypot(e,n)),{a:'toship',c:S.route&&S.route.ship?'on':''})})()],
 /* not while its card is up */
 died:[dd&&!DC.card?1:0,()=>mbRow(spotIc('d'),'Last Death',(dn?mbArr(dn[2]-mr):'')+dd[3],{a:dd[2],c:(dn?small?routeKey()===dn[0]:S.sel&&S.sel.n===dn[0]:S.goal===dd[0].id)?'on':''})],
 /* a tap shows the marker on the map and what you can do with it */
 marks:[marks.length+(marks.some(k=>NQ.foc==='k'+k.ref)?1:0),n=>H4('x-pin','MARKERS',marks.length>1?marks.length:'')+(()=>{let o='',left=n;for(const k of marks){if(left<1)break;const f=NQ.foc==='k'+k.ref,a=sqAt(sqTo(W,k)),K=SQ_KIND[k.kind],B=k.forYou?[['yes','ON IT'],['no',"CAN'T"]]:k.by===0?[['del','CANCEL']]:!SQ_ORDERS.includes(k.kind)&&k.kind!=='enemy'?[['taken','TAKEN']]:[];o+=mbRow(`<i class="mt ${k.kind}">${ic(K[0])}</i>`,K[1].charAt(0)+K[1].slice(1).toLowerCase(),a.t,{a:'mk:k:'+k.ref,c:f?'foc':'',b:k.kind==='enemy'?'a':''});left--;if(f&&B.length&&left>0){o+='<div class="mb">'+B.map(([b,t])=>`<button data-a="mk:${b}:${k.ref}">${t}</button>`).join('')+'</div>';left--}}return o})()],
 doors:[doors.length,n=>H4('x-pin','NEAREST TO YOU')+doors.slice(0,n).map(d=>mbRow(mbArr(d.a+90),d.n+(d.up?`, ${Math.abs(d.up)} ${d.up>0?'Up':'Down'}`:''),Math.round(d.d)+' m')).join('')],
 near:[places.length,n=>{const k=routeKey(),ms=places.filter(x=>S.pin[x[0]]),L=ms.slice(0,2).concat(places.filter(x=>!ms.includes(x))).slice(0,n);return H4('x-pin','NEAREST')+L.map(x=>mbRow(mbArr(x[2]-mr)+(S.pin[x[0]]?`<i class="mn">${S.pin[x[0]]}</i>`:''),x[0],kmT(x[1]),{h:fitN(x[0]),a:'to:'+encodeURIComponent(x[0]),c:(small?k===x[0]:S.sel&&S.sel.n===x[0])?'on':''})).join('')}],
 spots:[here?spots.length:(SPOTS.list||[]).filter(x=>x.sys===mapView&&x.k!=='h').length,n=>here?H4('','YOUR SPOTS',spots.length)+spots.slice(0,n).map(x=>mbRow(spotIc(x[3][5].k),x[3][0],(x[3][5].r?'\u2248 ':'')+kmT(x[1]),{a:'to:'+encodeURIComponent(x[0])})).join(''):spotAway(mapView,n)],
 save:[MODEL.live&&SPOTS.list&&S.life==='ok'?1:0,()=>`<button id="msv" class="${ss==='wait'?'w':ss==='ok'?'g':''}" data-a="save">${ss==='wait'?'<span>TYPE<br>/showlocation</span>':spotIc('s')+(ss==='ok'?'SAVED':'SAVE SPOT')}</button>`],
 guns:[guns.length||1,n=>H4('i-weapon','WEAPONS')+(guns.slice(0,n).map(([k,v])=>mbRow('',k,!v[2]?'NO POWER':k2M()==='NAV'?'NAV MODE':v[1]+'/'+v[0],{b:v[2]?'':'r'})).join('')||'<p><span class="d">None at this seat</span></p>')],
 cm:[1,()=>{const c=MODEL.cm;return H4('x-decoy','COUNTERMEASURES')+`<div class="cm2"><span>Decoy<b>${c.decoy==null?'\u2014':c.decoy}</b></span><span>Noise<b class="${c.noise!=null&&c.noise<8?'a':''}">${c.noise==null?'\u2014':c.noise}</b></span></div>`}],
 route:[r&&r.plan?r.stops.length:0,n=>H4('x-pin','ROUTE',r.stops.length>n?r.stops.length+' stops':'')+r.stops.slice(0,n).map((x,i)=>{const p=roadX().spot(x);return mbRow(`<i class="mn"${i?' style="background:#2a323b;color:#f6f8fa"':''}>${i+1}</i>`,shortN(routeName(x,r.stops,1)),x.s==null?p?kmT(p[0]):'\u2014':mmss(x.s),{a:p&&p[2]?'to:'+encodeURIComponent(p[2]):'jsel:'+encodeURIComponent(x.marker)})}).join('')],
 svc:[1,()=>svKeys()],svl:[S.svc?9:0,n=>svList(n)],
 jump:[rows.length,n=>'<p class="r3 hd"><span>JUMP TO</span><b>TIME</b><b>FUEL</b></p>'.replace('<p class="r3 hd">','<p class="r3 hd" style="height:26px">')+rows.slice(0,n).map(x=>`<p class="t r3" data-a="jsel:${encodeURIComponent(x.n)}">${x.m?`<i class="mn">${x.m}</i>`:''}<span>${esc(shortN(x.n))}</span><b>${D?mmss(nvTime(D,x.d)):'\u2014'}</b>${fuel(x.d)}</p>`).join('')],
 planets:[pl.length,n=>H4('x-sys','PLANETS')+pl.slice(0,n).map(x=>mbRow('',x[0],'')).join('')],
 where:[2,()=>H4('x-pin','WHERE YOU ARE')+mbRow('','Zone',esc(zone('navZone')))+mbRow('','Jurisdiction',esc(zone('navJur')))],
 stops:[st.length,n=>H4('x-clock','LAST STOPS')+st.slice(0,n).map(e=>mbRow('',(e.firstChild||{}).textContent||'',esc((e.querySelector('.r')||{}).textContent||''),{b:'x'})).join('')]}}
function mbSide(small,room){const B=mbBlocks(small),n={};for(const k in B)n[k]=B[k][0];const map=window.PLON?LP.d.grid?'grid':'site':mapMode,s={map,foot:S.foot,combat:!S.foot&&CV.on,small,sq:RTC.contains('sqf'),tab:MB.tab,svc:!!S.svc,n},L=sidePlan(SIDE,s),F=sideFit(L,n,room);return L.filter(b=>F[b[0]]).map(b=>B[b[0]][1](F[b[0]])).join('')}
/* the small map on foot has the same list, shorter */
const mbSmall=()=>MB.on&&!mbBig()&&!S.br&&S.life==='ok'&&seat!=='eva';
function mbList(){const e=Q('#ml');if(!mbBig()){put(e,'');put(Q('#mc'),'');return}const b=S.br,c=Q('#mc');let h='',d='';MB.flat=true;S.br={sys:'system',loc:'local',surf:'surf'}[mapMode];try{d=S.sel?detail():'';const x=!!d&&RTC.contains('xc');put(c,d?`<div class="ls sel ${x?'xs':''}">${MB_X}${d}</div>`:'');/* it has the column for itself, × brings the lists back */if(MODEL.live&&!x){/* the display info's line goes first, the NO POSITION card has its own key */const o=MB.hint?'':dispHint(MODEL);h=`<div class="ls sd">${o}${mbSide(false,Math.max(60,(MB.room||150)-(d?c.offsetHeight+8:0)-(o?62:0)))}</div>`}}finally{MB.flat=false;S.br=b}put(e,h)}
const MB_X='<button class="cx" type="button" data-a="cx" aria-label="Close"><svg class="ic" viewBox="0 0 24 24"><path d="M6 6l12 12M18 6L6 18"/></svg></button>',/* the curve is taller where the column has room */mbCurve=()=>RTC.contains('rmy')&&mbBig()?Math.min(118,Math.round(MB.room)-MINI.CARD):84;
/* no half rows in the list under the horizon */
function mbTrim(){const e=Q('#list');if(!MB.on||S.br||!e.clientHeight||e.querySelector('.sd'))return;const h=e.clientHeight,L=[...e.children];let off=true;/* a heading goes with its rows */for(const c of L.reverse()){const x=c.offsetTop+c.offsetHeight>h+1||off&&c.tagName==='H4';if(!x)off=false;st(c,'visibility',x?'hidden':'')}}
/* /showlocation is off until you want it: the first tap says what it does, the second switches it on */
function clipOn(v){MB.clip=v==='ask';if(v!=='on')return;fetch(api('/api/telemetry/clip'),{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json'},body:JSON.stringify({on:true})}).then(r=>r.json()).catch(()=>({ok:false})).then(r=>{if(!r.ok)toast('i-bell','tip','/SHOWLOCATION NOT SWITCHED ON',true)})}
/* taps: a place opens its card, a jump goal shows on the system map */
function mbAct(k,v){if(k==='died'){diedAct(v);return true}if(k==='sfv'){surfView(v);return true}if(k==='map3'){if(mb3D()&&v!=='site')browse(v==='sys'?'system':'surf');else{if(mb3D())back();K7HOLD.pick(v)}return true}if(k==='hold'){HOLD.on?K7HOLD.off():K7HOLD.on();return true}if(k==='clip'){clipOn(v);return true}if(k==='dsp'){dspSend(+v);return true}if(k==='grow'){mbTap(true);return true}
 if(k==='side'){MB.tab=v;return true}if(k==='mk'){navDo(v);return true}
 if(k==='nmore'){const e=Q('#nls');e.scrollBy({top:e.clientHeight*.8,behavior:mbCalm.matches?'auto':'smooth'});return true}
 if(!mbBig())return false;const n=()=>decodeURIComponent(v);
 /* the card goes, the route stays */if(k==='cx'){S.sel=null;return true}
 /* a tap on a place on the map */if(k==='card'){const x=n(),q=spotOf(x);if(q)S.sel={n:x,t:'poi',q,body:PL.body};return true}
 if(k==='to'){const x=n(),q=spotOf(x);S.sel=S.sel&&S.sel.n===x||!q?null:{n:x,t:'poi',q,body:PL.body};return true}
 if(k==='jsel'){const r=ent(HERE.sys,n());if(r){MAPF.manual=true;mapView=HERE.sys;mapMode='sys';LP.view=false;planShow();drawMap();S.sys=HERE.sys;S.sel={n:r[0],t:r[1],r}}return true}
 if(k==='open'&&S.sel){openBody(S.sel.n);return true}
 /* on already by itself: now you want to see it */if(k==='cv'&&!foot&&CV.on&&!CV.manual&&!ftOn()){CV.manual=true;mbStep(true);return true}
 return false}
/* the pictures changed places under a finger on its way: it meant the old one. Aimed at the map it brings the map back, else nothing happens */
{let id=null,big=false,end=-1e9;const eat=e=>{e.stopImmediatePropagation();e.preventDefault()},/* where the large and the small picture are, a listener out here doesn't see what is inside */on=e=>{if(!e.composedPath().includes(HOST))return'';const a=Q('#mn').getBoundingClientRect(),z=a.width/Q('#mn').clientWidth||1,x=(e.clientX-a.left)/z,y=(e.clientY-a.top)/z,h=q=>x>=q[0]&&x<=q[0]+q[2]&&y>=q[1]&&y<=q[1]+q[3];return h(MB.S)?'S':h(MB.M)?'M':''};
 addEventListener('pointerdown',e=>{const w=MB.sw,p=w&&MB.on&&performance.now()-w.t<MINI.TURN&&on(e);if(!p)return;id=e.pointerId;big=!w.big&&p==='S';eat(e)},true);
 for(const n of['pointerup','pointercancel'])addEventListener(n,e=>{if(e.pointerId!==id)return;id=null;end=performance.now();eat(e);if(n==='pointerup'&&big)mbTap(true)},true);
 addEventListener('click',e=>{if(performance.now()-end<400){end=-1e9;eat(e)}},true)}
/* a tap on the small one makes it large, both ways */
mmE.addEventListener('click',e=>{if(MB.kind==='card'){if(!e.target.closest('button'))go('nav');return}if(!mbBig()&&!e.target.closest('button'))mbTap(true)});
{let d=null;const sc=Q('#sc');sc.addEventListener('pointerdown',e=>{d=[e.clientX,e.clientY]},true);sc.addEventListener('pointerup',e=>{const q=d;d=null;if(!q||!mbBig()||e.target.closest('#num [data-a]')||Math.hypot(e.clientX-q[0],e.clientY-q[1])>9)return;e.stopPropagation();mbTap(false)},true)}
document.addEventListener('click',e=>{if(!e.target.closest('#bezel .osb[data-p="nav"]'))return;/* a phone: the map goes back to its page before that opens */if(MB.kind==='card'){mbDock(null);mbShow();return}if(!MB.on)return;e.stopImmediatePropagation();e.preventDefault();if(!document.querySelector('#page-ship.on'))document.querySelector('#bezel .osb[data-p="ship"]').click();/* NAV is the map, a tap on the small ship brings the ship */if(!mbBig()||CV.on)mbTap(true)},true);
"""
