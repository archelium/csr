/* Fits every held item to the figure: no arm or item inside the armor, all of it inside the card at every turn.
   For the page of tools/slate_dev.py, in the browser console, on foot:
     const s = document.createElement('script'); s.src = '/hand_fit.js'; document.head.append(s)
     copy(JSON.stringify(await handFit()))   -> tools/hand_fit.json, then tools/build_hand_meshes.py --write
   await handCheck() lists what is still wrong. Only the four armor sets below are checked, bulky and slim ones. */
const FIT_SETS = [['rrs_specialist_heavy_core_01_06_01', 'rrs_specialist_heavy_arms_01_01_01'], ['cds_armor_heavy_core_01_01_01', 'cds_armor_heavy_arms_01_01_01'],
  ['rrs_specialist_heavy_core_01_06_01', 'cds_armor_light_arms_01_03_01'], ['ksar_armor_light_core_01_01_01', 'cds_armor_light_arms_01_03_01']]
  .map(s => ['hdtc_undersuit_01_01_02', 'thp_combat_light_legs_01_03_01', 'cds_armor_medium_helmet_02_01_11'].concat(s));
const FIT_WIDE = .41, FIT_CELL = .015, FIT = {};
const fitPts = m => { const q = m.q; return i => [(m.pos[i * 3] & 4095) * q[0] + q[3], m.pos[i * 3 + 1] * q[1] + q[4], m.pos[i * 3 + 2] * q[2] + q[5]]; };
const fitKey = (x, y) => Math.round(x / FIT_CELL) * 1000 + Math.round(y / FIT_CELL);
/* the front and back of the body without its arms, as a depth map, and the arm points that must stay in front of it */
function fitSet(ms) {
  const F = new Map(), B = new Map(), arm = [];
  for (const m of ms) {
    const v = fitPts(m), part = i => m.pos[i * 3] >> 12, bone = i => m.bn ? m.bn[i] & 15 : 0, ok = i => part(i) !== 2 && part(i) !== 3 && bone(i) < 2;
    if (m.bn) for (let i = 0; i < m.nv; i++) if (bone(i) > 2 && (i % 2 === 0 || bone(i) === 3)) arm.push([v(i), bone(i), (m.bn[i] >> 4) / 15, part(i) === 3 || part(i) < 2 && v(i)[0] > 0 ? 'R' : 'L']);
    for (let t = 0; t < m.idx.length; t += 3) {
      const a = m.idx[t], b = m.idx[t + 1], c = m.idx[t + 2]; if (!ok(a) || !ok(b) || !ok(c)) continue;
      const A = v(a), D = v(b), E = v(c), n = Math.min(12, Math.ceil(Math.max(hl(hs(A, D)), hl(hs(A, E)), hl(hs(D, E))) / FIT_CELL) + 1);
      for (let i = 0; i <= n; i++) for (let j = 0; j <= n - i; j++) {
        const u = i / n, w = j / n, p = [0, 1, 2].map(k => A[k] * (1 - u - w) + D[k] * u + E[k] * w), k = fitKey(p[0], p[1]);
        if (!(F.get(k) <= p[2])) F.set(k, p[2]); if (!(B.get(k) >= p[2])) B.set(k, p[2]);
      }
    }
  }
  return {F, B, arm};
}
const fitMove = (A, k, p) => { if (!k) return p; if (k === 3) { const t = Math.max(0, Math.min(1, hd(hs(p, A[3].o), A.tw.ax) / A.tw.len)); p = ha(hv(hax(A.tw.ax, A.tw.a * t), hs(p, A[3].o)), A[3].o); } return hap(A[k], p); };
function fitItem(m) { const g = FIG.m['hand_' + m], v = fitPts(g), n = Math.max(1, Math.floor(g.nv / 500)), o = []; for (let i = 0; i < g.nv; i += n) o.push(v(i)); return o; }
/* points inside the body and how deep, and how far the item reaches to the side */
function fitTest(P, m, pts) {
  const T = handPose(P, HAND.R.guns[m], HAND.R.len[m]), r = {arm: 0, armd: 0, item: 0, itemd: 0, wide: 0, far: 0}, W = pts.map(p => ha(hv(T.W, p), T.g));
  for (const p of W) for (const s of [-1, 0, 1]) { const y = P.yaw[0] + s * P.yaw[1]; r.wide = Math.max(r.wide, Math.abs(p[0] * Math.cos(y) + p[2] * Math.sin(y))); }
  for (const s of ['R', 'L']) if (T[s]) for (const k of [-1, 0, 1]) { const y = P.yaw[0] + k * P.yaw[1], e = T[s][3].n; r.wide = Math.max(r.wide, Math.abs(e[0] * Math.cos(y) + e[2] * Math.sin(y)) + .055); }     // the elbows
  if (T.L) r.far = hl(hs(T.L[4].n, T.L[2].n));
  for (const S of FIT.sets) {
    const hit = (p, k) => { const h = fitKey(p[0], p[1]), f = S.F.get(h); if (f != null && p[2] - f > .006 && p[2] < S.B.get(h)) { r[k]++; r[k + 'd'] = Math.max(r[k + 'd'], p[2] - f); } };
    for (const [p, b, w, s] of S.arm) { const A = T[s]; if (!A) continue; const a = fitMove(A, b, p); hit(w > 0 ? hmix(a, fitMove(A, HPAR[b], p), w) : a, 'arm'); }
    for (const p of W) hit(p, 'item');
  }
  return r;
}
const fitBad = r => r.arm > 6 || r.armd > .02 || r.item > 4 || r.itemd > .02 || r.wide > .425;
async function fitReady() {
  handMeta(); while (!HAND.R) await new Promise(r => setTimeout(r, 200));
  const all = new Map(Object.values(HAND.R.items).map(x => [x[0], x[1]]));
  FIT_SETS.flat().forEach(figLoad); for (const m of all.keys()) figLoad('hand_' + m);
  while (FIT_SETS.flat().concat([...all.keys()].map(m => 'hand_' + m)).some(c => !FIG.m[c])) await new Promise(r => setTimeout(r, 200));
  FIT.sets = FIT.sets || FIT_SETS.map(s => fitSet(s.map(c => FIG.m[c]))); return all;
}
async function handCheck() { const all = await fitReady(), o = []; for (const [m, p] of all) { const r = fitTest(handFitted(m, p), m, fitItem(m)); if (fitBad(r)) o.push([m, p, r.arm, r.armd.toFixed(3), r.item, r.itemd.toFixed(3), r.wide.toFixed(2)].join(' ')); await 0; } return o; }
/* a short random search round the shared pose, the smallest change that is clean wins */
async function handFit(ms = 1500, only = null) {
  const all = await fitReady(), out = {}, rnd = (a, b) => a + Math.random() * (b - a), r3 = a => a.map(v => +v.toFixed(3));
  for (const [m, p] of all) {
    if (only && !only.includes(m)) continue;
    const B = HPOSE[p], pts = fitItem(m); if (!fitBad(fitTest(B, m, pts))) continue;
    const f0 = hn(B.f), az = Math.atan2(-f0[2], -f0[0]), D = {gx: .1, gy: .1, gz: .16, fy: .45, az: .6, ux: .5, uz: .5, s: .12, lx: .5, ly: .7, lz: .5, lc: 12, y: .3, rx: .5, rz: .4}, K = Object.keys(D);
    const mk = o => { const fy = Math.max(-.93, Math.min(-.02, f0[1] + o.fy)), h = Math.sqrt(1 - fy * fy), P = {yaw: [B.yaw[0], B.yaw[1] - Math.max(0, o.y)], slide: Math.max(0, (B.slide || 0) + (p === 'long' ? o.s : 0)), f: r3([-h * Math.cos(az + o.az), fy, -h * Math.sin(az + o.az)]), u: r3([B.u[0] + o.ux, B.u[1], B.u[2] + o.uz]), g: r3([B.g[0] + o.gx, B.g[1] + o.gy, B.g[2] + o.gz]), R: {pole: r3([B.R.pole[0] + o.rx, B.R.pole[1], B.R.pole[2] + o.rz]), clav: B.R.clav, f: B.R.f}};
      if (B.L) P.L = {pole: r3([B.L.pole[0] + o.lx, B.L.pole[1] + o.ly, B.L.pole[2] + o.lz]), clav: r3([Math.max(0, B.L.clav[0] + o.lc), 0]), f: B.L.f}; P.yaw = r3(P.yaw); P.slide = +P.slide.toFixed(3); if (B.fit) P.fit = B.fit; return P; };
    let best = Object.fromEntries(K.map(k => [k, 0])), bs = 1e9, n = 0; const t0 = performance.now();
    while (performance.now() - t0 < ms) {
      const o = {}; for (const k of K) o[k] = n ? Math.max(-D[k], Math.min(D[k], best[k] + rnd(-1, 1) * D[k] * (n % 3 ? .12 : .5))) : 0; n++;
      const P = mk(o), r = fitTest(P, m, pts), f = hn(P.f), side = hn(hx(f, P.u))[2];
      let s = (r.arm + r.item) * .08 + (r.armd + r.itemd) * 60 + Math.max(0, r.wide - FIT_WIDE) * 200 + Math.max(0, r.far - .565) * 300 + (p === 'long' ? Math.max(0, side + .6) * 40 : 0);
      for (const k of K) s += .35 * (o[k] / D[k]) ** 2; if (s < bs) { bs = s; best = o; }
    }
    const P = mk(best); out[m] = {yaw: P.yaw, f: P.f, u: P.u, g: P.g, R: {pole: P.R.pole}}; if (P.slide) out[m].slide = P.slide; if (P.L) out[m].L = {pole: P.L.pole, clav: P.L.clav};
    await new Promise(r => setTimeout(r));
  }
  return out;
}
