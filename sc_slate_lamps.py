"""The ten lamps on Kestrel's MAIN and the words on SYSTEMS, from what the game reports and what it can be checked against.

The game's MINOR level says little by itself: in the recordings WPN had it for a third of the time with every gun powered and ready, SHLD
with full shields. So amber needs something the pilot can act on, green a value that proves it, the rest is gray. With a damaged hull the
game's amber always counts. MODEL.ann keeps the game's own levels, the warnings and sounds go by those."""

LAMPS_MODEL_JS = r"""
const LAMP_LAG = 5000, LAMP_ON = 1000;
/* S: kept between calls. m: the model. Returns {pwr, wpn, ...: 'ok' | 'min' | 'maj' | 'on' | 'off'}, 'on': it runs, more isn't known */
function lampStep(S, m, now) {
  const a = m.ann || {}, P = m.power || {}, L = Object.assign({}, a), W = m.weapons || [], hurt = m.hull != null && m.hull < 100, H = m.shields || {}, sh = H.bubble == null ? null : Math.min(H.bubble, ...(H.faces || []).map(f => f == null ? 0 : f));
  const ready = W.filter(w => w[3]).length, some = ready > 0 && ready < W.length && (m.flight || {}).master !== 'nav';
  if (!some) S.lag = null; else if (S.lag == null) S.lag = now;
  if (a.wpn === 'min' && !hurt && W.length && W.every(w => w[2]) && !(some && now - S.lag > LAMP_LAG)) L.wpn = 'ok';
  if (a.shld === 'min' && !hurt && sh != null && sh >= 98) L.shld = 'ok';
  if (a.radr === 'min' && !hurt && P.sensors) L.radr = 'on';
  if (a.cool === 'off' && P.coolers) L.cool = 'ok';
  /* red for under a second belongs to switching the ship on */
  S.red = S.red || {}; S.was = S.was || {};
  for (const k in a) {
    if (a[k] !== 'maj') { delete S.red[k]; S.was[k] = a[k]; continue; }
    if (S.red[k] == null) S.red[k] = S.was[k] === 'off' && k !== 'misl' && k !== 'hit' && k !== 'prox' ? now + LAMP_ON : now;
    if (now < S.red[k]) L[k] = 'off';
  }
  return L;
}
/* how a lamp looks. MISL, HIT and PROX report what happens: dark until then */
const lampLook = (k, v) => v === 'maj' ? 'rd' : v === 'min' ? 'am' : v === 'ok' && !/^(misl|hit|prox)$/.test(k) ? 'ok' : '';
if (typeof module !== 'undefined') Object.assign(module.exports, {lampStep, lampLook});
"""

# into MAIN's own tree: letters only, darker than the green of HULL
LAMPS_CSS = r"""
.ann i.ok{color:#45a374}
"""
