/* What tools/slate_fit.py runs in the page. fitInstall() before the page's own scripts: it notes every text drawn into a canvas.
   fitCheck(moving) lists texts and keys that leave their panel, are cut, or lie under or on another one. */
function fitInstall() {
  /* every moment starts in AUTO, a tap of the one before would hold */
  try { localStorage.removeItem('k7.hold'); localStorage.removeItem('k7.died'); } catch (e) {}
  const P = CanvasRenderingContext2D.prototype, L = window.FITC = new Map(), S = new WeakMap(), st = g => { let s = S.get(g); if (!s) S.set(g, s = { clip: null, rect: null, stack: [] }); return s };
  const wrap = (n, f) => { const o = P[n]; P[n] = function (...a) { f(this, a); return o.apply(this, a) } };
  const box = (g, x0, y0, x1, y1) => { const m = g.getTransform(), k = g.canvas.width / (g.canvas.clientWidth || 1), q = [[x0, y0], [x1, y0], [x0, y1], [x1, y1]].map(([x, y]) => [(m.a * x + m.c * y + m.e) / k, (m.b * x + m.d * y + m.f) / k]); return [Math.min(...q.map(p => p[0])), Math.min(...q.map(p => p[1])), Math.max(...q.map(p => p[0])), Math.max(...q.map(p => p[1]))] };
  wrap('save', g => { const s = st(g); s.stack.push(s.clip) }); wrap('restore', g => { const s = st(g); if (s.stack.length) s.clip = s.stack.pop() });
  wrap('beginPath', g => { st(g).rect = null }); wrap('rect', (g, a) => { st(g).rect = box(g, a[0], a[1], a[0] + a[2], a[1] + a[3]) }); wrap('clip', g => { const s = st(g); if (s.rect) s.clip = s.rect });
  const wipe = (g, a) => { const c = g.canvas; if (c.id === 'ov' || c.closest && c.isConnected && a[2] * a[3] > c.clientWidth * c.clientHeight * .9) L.set(c, []) };
  wrap('clearRect', wipe); wrap('fillRect', wipe);
  wrap('fillText', (g, a) => { if (g.globalAlpha < .25 || !g.canvas.isConnected) return; const m = g.measureText(a[0]), x = a[1], y = a[2]; if (!L.has(g.canvas)) L.set(g.canvas, []); const A = L.get(g.canvas); if (A.length > 400) A.length = 0;
    A.push({ t: String(a[0]), b: box(g, x - m.actualBoundingBoxLeft, y - m.actualBoundingBoxAscent, x + m.actualBoundingBoxRight, y + m.actualBoundingBoxDescent), c: st(g).clip }) });
}
function fitCheck(moving) {
  const out = [], seen = new Set(), add = (kind, t, where, by) => { const k = kind + t + where; if (!seen.has(k)) { seen.add(k); out.push({ kind, text: t.slice(0, 48), where, by: by || '' }) } };
  const up = e => e.assignedSlot || e.parentElement || (e.getRootNode() instanceof ShadowRoot ? e.getRootNode().host : null);
  const name = e => { const r = []; for (let p = e; p && r.length < 3; p = up(p)) { const c = p.getAttribute && p.getAttribute('class'); if (p.id) { r.unshift('#' + p.id); break } if (c) r.unshift('.' + c.trim().split(/\s+/)[0]) } return r.join(' ') || e.tagName };
  const css = new Map(), cs = e => { let c = css.get(e); if (!c) css.set(e, c = getComputedStyle(e)); return c };
  const T = [], app = document.getElementById('app');
  const shown = e => { for (let p = e; p; p = up(p)) { const c = cs(p); if (c.display === 'none' || +c.opacity < .2) return false } return cs(e).visibility !== 'hidden' };
  const walk = root => { const w = document.createTreeWalker(root, NodeFilter.SHOW_ELEMENT | NodeFilter.SHOW_TEXT); let n; while ((n = w.nextNode())) { if (n.nodeType === 1) { if (n.shadowRoot) walk(n.shadowRoot); continue } if (!n.nodeValue.trim()) continue; const e = n.parentElement; if (!e || /^(STYLE|SCRIPT|SYMBOL|TITLE)$/i.test(e.tagName) || e.closest('#ticker,#toasts') || !shown(e)) continue; const r = document.createRange(); r.selectNodeContents(n); const b = r.getBoundingClientRect(); if (b.width > 1 && b.height > 1) T.push({ e, t: n.nodeValue.trim(), b }) } };
  walk(app);
  /* a Master Warning fills the screen: only what is on it counts */
  const ma = document.getElementById('k2ma'), full = ma && !ma.hidden && ma.getClientRects().length > 0; if (full) T.splice(0, T.length, ...T.filter(q => ma.contains(q.e)));
  /* while the two trade places only the flight column, the cards and the keys have to stay clear */
  if (moving) { const keep = q => { for (let p = q.e; p; p = up(p)) if (/^(you|pin|deck|fl|bezel)$/.test(p.id)) return true; return false }; T.splice(0, T.length, ...T.filter(keep)) }
  const z = app.getBoundingClientRect().width / app.offsetWidth || 1, V = [];
  for (const q of T) {
    const { e, t, b } = q; let gone = false, bad = '';
    /* text height without the line's own air */ const a = b.height * .2, B = [b.left, b.top + a, b.right, b.bottom - a];
    const sv = e.closest('svg'); for (let p = sv ? up(sv) : e; p && p !== app.parentElement; p = up(p)) {
      const c = cs(p); if (c.display === 'contents' || c.display === 'inline') continue; const r = p.getBoundingClientRect(), X = c.overflowX !== 'visible', Y = c.overflowY !== 'visible', roll = /auto|scroll/.test(c.overflowY);
      const plate = X || Y || c.boxShadow !== 'none' || c.backgroundImage !== 'none' || !/, 0\)$|transparent/.test(c.backgroundColor); if (!plate) continue;
      if (B[3] <= r.top || B[1] >= r.bottom || B[2] <= r.left || B[0] >= r.right) { if (Y || X) { gone = true; if (!sv && !roll && !(c.textOverflow === 'ellipsis')) q.lost = true; break } }
      if (roll && (B[1] < r.top - 1 || B[3] > r.bottom + 1)) { gone = true; break }
      if (c.textOverflow === 'ellipsis' && X && p.scrollWidth > p.clientWidth + 1) { bad = 'cut'; q.dots = true; q.right = r.right; continue }
      if (sv && !e.closest('#plN,#planSquad .lb,#navSys,#navLoc,#navSurf')) { if (X) break; continue }
      if (!q.dots && (B[0] < r.left - 1.5 * z || B[2] > r.right + 1.5 * z)) { bad = X ? 'cut' : 'out of its panel'; q.p = p; break }
      if (B[1] < r.top - 1.5 * z || B[3] > r.bottom + 1.5 * z) { bad = Y ? 'cut' : 'out of its panel'; q.p = p; break }
      /* what floats over the page isn't held by what is around it */if (c.position === 'fixed') break;
    }
    if (gone) { if (q.lost && !moving) add('hidden', t, name(e)); continue }
    q.B = q.dots ? [B[0], B[1], q.right, B[3]] : B; V.push(q);
    /* a long name may end in dots, a number never */
    if (bad && !moving) add(bad === 'cut' && q.dots ? (/^[−-]?[\d.,]+\s?(%|m|km|°C|s|bpm)?$/.test(t) ? 'cut number' : 'shortened') : bad, t, name(e), q.p && name(q.p));
    /* what lies on top of it */
    const x = (q.B[0] + q.B[2]) / 2, y = (q.B[1] + q.B[3]) / 2; if (x < 0 || y < 0 || x > innerWidth || y > innerHeight) { if (!moving && !app.classList.contains('phone')) add('off the screen', t, name(e)); continue }
    let h = document.elementFromPoint(x, y); while (h && h.shadowRoot) { const i = h.shadowRoot.elementFromPoint(x, y); if (!i || i === h) break; h = i }
    if (h && cs(e).pointerEvents !== 'none' && !(e.closest('svg'))) { let own = false; for (let p = h; p; p = up(p)) if (p === e) own = true; for (let p = e; p && !own; p = up(p)) if (p === h) own = true; if (!own && !h.contains(e) && !h.closest('#ticker,#toasts')) { const o = cs(h); if (!/, 0\)$|transparent/.test(o.backgroundColor) || o.backgroundImage !== 'none') add('covered', t, name(e), name(h)) } }
  }
  if (moving) return out;
  { const r = window.KMAIN && KMAIN.root.querySelector('#rt'), l = r && r.classList.contains('kb') && KMAIN.root.querySelector('#nls'); if (l && !full && !KMAIN.S.sel && l.scrollHeight > l.clientHeight + 8 && !(window.PLON === false && mapMode !== 'surf') && l.clientHeight) add('list has to scroll', l.scrollHeight + ' in ' + l.clientHeight, '#nls') }
  /* texts on texts */
  const C = []; for (const [c, L] of full ? [] : window.FITC || []) { if (!c.isConnected || !shown(c)) continue; const r = c.getBoundingClientRect(), k = r.width / (c.clientWidth || 1); if (!r.width) continue;
    for (const q of L) { const b = q.b, m = q.c || [0, 0, c.clientWidth, c.clientHeight]; if (b[2] < m[0] || b[0] > m[2] || b[3] < m[1] || b[1] > m[3]) continue; if (b[0] < m[0] - 1.5 || b[2] > m[2] + 1.5 || b[1] < m[1] - 1.5 || b[3] > m[3] + 1.5) add('drawing cut', q.t, name(c)); C.push({ t: q.t, B: [r.left + b[0] * k, r.top + b[1] * k, r.left + b[2] * k, r.top + b[3] * k], e: c }) } }
  const A = V.concat(C), hit = (a, b) => { const w = Math.min(a[2], b[2]) - Math.max(a[0], b[0]), h = Math.min(a[3], b[3]) - Math.max(a[1], b[1]); return w > 2 && h > 2 ? w * h / Math.min((a[2] - a[0]) * (a[3] - a[1]), (b[2] - b[0]) * (b[3] - b[1])) : 0 };
  const front = q => { for (let p = q.e; p; p = up(p)) if (p.id === 'mm' || p.id === 'sc' || p.id === 'ovr' || p.id === 'fl') return p.id; return '' };
  for (let i = 0; i < A.length; i++) for (let j = i + 1; j < A.length; j++) { const a = A[i], b = A[j]; if (a.e === b.e && a.e.tagName !== 'CANVAS' || hit(a.B, b.B) < .18) continue; /* the plan's keys let a member shine through on purpose */if ([a, b].some(q => q.e.closest && q.e.closest('#plZ.thru'))) continue; /* the order line lies on the drawing */if ([a, b].some(q => q.e.closest('#cds')) && [a, b].some(q => q.e.id === 'ov' || q.e.closest('#navPlan svg,.navmapp .mapwrap svg'))) continue; /* a phone's page runs on under the key bar and the alarm */if ([a, b].some(q => q.e.closest('#bezel,#alc')) && app.classList.contains('phone')) continue; /* a stop lies over its contract's pin */if (a.e.closest('.mpin') && b.e.closest('.stp')) continue; add('on another text', a.t, name(a.e), b.t.slice(0, 30) + ' ' + name(b.e)) }
  return out;
}
