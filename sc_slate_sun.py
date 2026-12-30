"""Day or night on Kestrel, in one line over the map: what it is now, and how long until it changes. Readable at arm's length.

On foot and landed it is the place you stand at, higher up and in orbit the ground below, in space the next stop of the route. The next
stop's panel says what it is when you get there. The numbers come from sunAhead (sc_slate_surf.py). No line where they are unknown.
sunSpot decides which place counts, it is pure (tests/test_slate_sun.py)."""

SUN_CSS = r"""
#msn{display:flex;align-items:center;gap:9px;height:38px;flex:none;margin:0 5px 5px;padding:0 13px;border-radius:6px;background:#07090b;box-shadow:var(--well);color:var(--tx);font-size:18px;font-weight:700;white-space:nowrap;font-variant-numeric:tabular-nums}#msn[hidden]{display:none}
#msn .ic{width:23px;height:23px;flex:none;color:#b9cbe6}#msn.dy .ic{color:#ffd27a}#msn span{margin-left:auto;font-weight:600}.kb:not(.k2) #mm #msn{margin-right:calc(var(--rc) + 19px)}.kb #msn{font-size:19px}#msn.np0 :is(.ic,b){color:var(--am)}#msn.np0 code{font:inherit;color:var(--tx)}#msn.npk{height:52px;padding-right:4px}#msn.npk button{flex:none;height:44px;min-width:44px;padding:0 12px;border-radius:5px;font-size:13.5px;font-weight:700;color:var(--t2);background:var(--cap);box-shadow:var(--caps)}#msn.npk button.on{color:#0b0d10;background:linear-gradient(180deg,#f3f7fa,#cdd7e0 40%,#b5c0cb)}#msn.npk button.x{padding:0;display:grid;place-items:center}#msn.npk button.x .ic{width:20px;height:20px;color:var(--t2)}#msn.npk button.on:not(:first-of-type),#msn.npk b+button{margin-left:auto}#msn.npk.th{gap:6px}#msn.npk.th.ask b{white-space:normal;line-height:18px}#msn.npk.th code{font-size:14px}#msn.npk.th button{padding:0 8px;font-size:12.5px}.kc #mm.sn:has(.npk){height:309px}#msn.th{font-size:15px;gap:7px;padding:0 9px}#msn.th .ic{width:20px;height:20px}
.kc #mm.sn{height:295px}.kc #mm.sn.dd{height:339px}
#pin .sna{display:flex;align-items:center;gap:8px;height:28px;margin-top:auto;border-top:1px solid #ffffff14;font-size:16px;font-weight:700;color:var(--tx);white-space:nowrap;font-variant-numeric:tabular-nums}#pin .sna .ic{width:19px;height:19px;flex:none;color:#b9cbe6}#pin .sna.dy .ic{color:#ffd27a}#pin .snb{float:right;display:flex;align-items:center;gap:5px;margin-left:10px;font-style:normal;font-size:14px;font-weight:700}#pin .snb .ic{width:17px;height:17px;color:#b9cbe6}#pin .snb.dy .ic{color:#ffd27a}#pin .sna span{margin-left:auto;color:var(--lb);font-weight:600}
"""

SUN_MODEL_JS = r"""
/* ---- day or night: which place counts ----
   o: {foot, ok: a position on a body {body, u}, h: metres over the ground or null, sky: a position in space near one {gm, t}, sys, jump: in quantum travel,
       stop: the next place of the route on a body {body, u, eta} or null, t} -> {q: what sunAhead takes, where: '', 'BELOW' or 'THERE'} or null */
const SUN_LOW = 500, SUN_SKY_S = 180;
function sunSpot(o) {
  if (o.ok && !o.jump) return {q: {body: o.ok.body, u: o.ok.u, t: o.t}, where: o.foot || o.h != null && o.h < SUN_LOW ? '' : 'BELOW'};
  if (o.stop) return {q: {body: o.stop.body, u: o.stop.u, t: o.t, eta: o.stop.eta || 0}, where: 'THERE'};
  if (o.sky && !o.jump && !o.foot && o.t - o.sky.t < SUN_SKY_S) return {q: {sys: o.sys, gm: o.sky.gm, t: o.sky.t}, where: 'BELOW'};
  return null;
}
/* the line: {day, word, next}. a.s counts from the moment that was asked for, late: how long ago that is, negative for an arrival */
const sunShort = s => { const m = Math.round(s / 60); return Math.floor(m / 60) + ':' + String(m % 60).padStart(2, '0') + ' h'; };
function sunLine(a, where, late, brief) {
  if (!a || a.pole || a.day == null) return null;
  const s = a.s - (late || 0);
  return {day: a.day, word: (a.day ? 'DAY' : 'NIGHT') + (where ? ' ' + where : ''), next: (a.day ? 'Night' : 'Day') + (s < 30 ? ' now' : ' in ' + (brief && s >= 3570 ? sunShort(s) : sunText(s)))};
}
/* no position on a planet: the line says so and what brings it. It waits, every start has a few seconds without one.
   o: {live, alive, nopos, near: you are at a planet, jump, shown: r_displayinfo is on (false: it is off, null: CSR doesn't read it), clip: CSR
       takes /showlocation, s: seconds without one}
   dsp: the display info can be turned on from here. cmd: what to type, null where typing brings nothing yet. more: /showlocation can be switched on */
const POS_WAIT_S = 8;
function posLine(o) {
  if (!o.live || !o.alive || !o.nopos || !o.near || o.jump || o.s < POS_WAIT_S) return null;
  return {word: 'NO POSITION', dsp: o.shown === false, cmd: o.shown !== false && o.clip ? '/showlocation' : null, more: !o.clip};
}
if (typeof module !== 'undefined') Object.assign(module.exports, {sunSpot, sunLine, posLine});
"""

SUN_JS = r"""
/* ---------- day or night ---------- */
function sunStop(){const r=routeOf(),s=r&&r.stops.find(x=>x.body&&x.xyz),g=S.goal&&(SPOTS.list||[]).find(x=>x.id===S.goal&&x.body),Q=MODEL.flight.quantum||{},eta=Q.state==='traveling'&&Q.eta!=null?Q.eta:s&&!g&&r.stops[0]===s?s.s||0:0;
 return g?{body:g.body,u:g.xyz,eta:Q.state==='traveling'&&Q.eta!=null?Q.eta:0}:s?{body:s.body,u:s.xyz,eta,first:r.stops[0]===s}:null}
function sunPart(){const e=Q('#msn'),L=(MODEL.log||{}).server||{},p=L.pos,t=surfNow(),f=MODEL.flight||{},h=S.foot?0:f.radarAlt!=null?f.radarAlt:f.alt,
 c=MODEL.live&&S.life==='ok'&&HERE?sunSpot({foot:S.foot&&!S.eva,ok:!S.nopos&&PL.u&&PL.body?{body:PL.body,u:PL.u}:null,h,sky:p&&p.x!=null&&p.t?{gm:p,t:p.t}:null,sys:HERE.sys,jump:(f.quantum||{}).state==='traveling',stop:sunStop(),t}):null,
 thin=mmE.clientWidth>0&&mmE.clientWidth<300,a=c&&sunAhead(c.q),l=sunLine(a,c&&c.where,c?c.q.gm?t-c.q.t:-(c.q.eta||0):0,thin);cls(e,'th',thin);
 if(!S.nopos||!MODEL.live)MB.npT=0;else if(!MB.npT)MB.npT=performance.now();
 const n=posLine({live:!!MODEL.live,alive:S.life==='ok',nopos:!!S.nopos,near:!!HOLD.near,jump:(f.quantum||{}).state==='traveling',shown:L.display==null?null:!!L.display,clip:!!L.clip,s:MB.npT?(performance.now()-MB.npT)/1000:0});MB.hint=!!n;if(!n||!n.more)MB.clip=false;
 hide(e,!l&&!n);cls(mmE,'sn',!!(l||n));cls(e,'np0',!!n&&!(DSP.keep>Date.now()));const W=e.clientWidth,slim=W>0&&W<440;cls(e,'ask',!!n&&n.more&&MB.clip);cls(e,'npk',!!n&&!(DSP.keep>Date.now())&&(n.dsp||n.more&&(!thin&&!(W<360)||!n.cmd||MB.clip)));if(n){if(n.more||n.dsp)cls(e,'th',thin||slim);cls(e,'dy',false);put(e,DSP.keep>Date.now()?ic('x-pin')+`<b>${thin||slim?'':'DISPLAY INFO '}ON</b><span>${dspOff()}</span>`:n.more&&MB.clip?`<b>CSR READS THE CLIPBOARD</b>${W<540?'':'<span>only while you play</span>'}<button type="button" class="on" data-a="clip:on">TURN ON</button><button type="button" class="x" data-a="clip:no" aria-label="Close"><svg class="ic" viewBox="0 0 24 24"><path d="M6 6l12 12M18 6L6 18"/></svg></button>`
  :ic('x-pin')+`<b>${n.word}</b><span>${n.cmd?(thin||W<440?'':n.cmd[0]==='/'?'Chat: ':'Console: ')+`<code>${n.cmd}</code>`:''}</span>`+(n.dsp?`<button type="button" class="on" data-a="dsp:${dspLevel()}">${DSP.msg||(dspLevel()===4?'TRY LEVEL 4':thin||slim?'DISPLAY INFO':'TURN ON DISPLAY INFO')}</button>`:'')+(n.more&&(!thin&&!(W<360)||!n.cmd&&!n.dsp)&&!(DSP.msg&&(thin||slim))?`<button type="button" data-a="clip:ask">/showlocation</button>`:''))}else if(l){cls(e,'dy',l.day);put(e,ic(l.day?'x-sun':'x-moon')+`<b>${l.word}</b><span>${l.next}</span>`)}}
/* the next stop's panel: what it is when you arrive. The flight down from orbit isn't in the time */
function sunArrive(brief){const s=sunStop();if(!s||!s.first||S.foot&&!s.eta)return'';const a=sunAhead({body:s.body,u:s.u,t:surfNow(),eta:s.eta}),l=sunLine(a,'');return!l?'':brief?`<em class="snb ${l.day?'dy':''}">${ic(l.day?'x-sun':'x-moon')}${l.word}</em>`:`<div class="sna ${l.day?'dy':''}">${ic(l.day?'x-sun':'x-moon')}<b>${l.word} AT ARRIVAL</b><span>${l.day?'Night':'Day'} ${tpClock(a.at-surfNow()+Date.now()/1000)}</span></div>`}
"""
