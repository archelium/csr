"""SAVE is here too, for all that was read: with everything read the panel stays, else a card at the lower edge says what isn't saved.

Kestrel while CSR reads ranks off mobiGlas: how many are read, "Scroll Down", what wasn't opened yet. White and steel, over the page,
under the warnings. READ NOW looks again at a page that isn't read after five seconds. It is up while mobiGlas is in front (sc_stats.ranks_live) and goes when the reading ends or with a tap."""

RANKS_CSS = r"""
#k2rk{position:fixed;inset:0;z-index:47;box-sizing:border-box;padding:calc(20px + env(safe-area-inset-top)) 28px 24px;background:#0b0d10;color:#f6f8fa;display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);grid-template-rows:auto minmax(0,1fr);gap:18px 34px;font-family:var(--ff,"Bahnschrift","Segoe UI",sans-serif)}#k2rk[hidden]{display:none}
#k2rk header{grid-column:1/-1;display:flex;align-items:center;gap:16px;padding-bottom:12px;border-bottom:1px solid #2b323a;font-size:17px;font-weight:600;letter-spacing:.1em;color:#98a3ae}#k2rk header span{margin-left:auto}#k2rk header span.w{color:#ffb84d}#k2rk header button{font:inherit;font-size:15px;letter-spacing:.06em;height:46px;min-width:92px;color:#dfe5ea;border:0;border-radius:5px;background:linear-gradient(180deg,#3a424a,#262c32);box-shadow:inset 0 1px 0 #ffffff2e,0 0 0 1px #000,0 2px 4px #000a;cursor:pointer}
#k2rk .n b{font-size:min(23vh,170px);line-height:1;font-weight:700;font-variant-numeric:tabular-nums}#k2rk .n span{font-size:30px;font-weight:600;color:#98a3ae;margin-left:14px}
#k2rk .s{margin-top:22px;padding:14px 18px;border:2px solid #ffb84d;border-radius:5px;font-size:19px;font-weight:600}#k2rk .s b{display:block;font-size:34px;line-height:1.2;color:#ffb84d}#k2rk .s small{display:block;font-size:17px;color:#cdd5dd;margin-top:2px}
#k2rk .s.h{border-color:#7a858f}#k2rk .s.h b{color:#f6f8fa}#k2rk .s.g{border-color:#4fe08f}#k2rk .s.g b{color:#4fe08f}
#k2rk .s u{display:block;text-decoration:none;font-size:15px;color:#98a3ae;margin-top:4px}#k2rk .k{flex:none;margin-top:auto;padding-top:14px}#k2rk .k button{width:100%;height:60px;font:inherit;font-size:21px;font-weight:700;letter-spacing:.04em;color:#101418;border:0;border-radius:6px;background:linear-gradient(180deg,#f2f5f8,#c9d1d9);box-shadow:inset 0 1px 0 #fff,0 0 0 1px #000,0 3px 6px #000a;cursor:pointer}#k2rk .k button:disabled{color:#7a858f;background:#2b323a;box-shadow:0 0 0 1px #000}
#k2rk .k{display:grid;gap:12px;grid-auto-flow:column;grid-auto-columns:minmax(0,1fr)}#k2rk .k:empty{display:none}#k2rk .k .q{color:#dfe5ea;background:linear-gradient(180deg,#3a424a,#262c32);box-shadow:inset 0 1px 0 #ffffff2e,0 0 0 1px #000,0 2px 4px #000a}
#k2rk .a1{display:flex;flex-direction:column;min-height:0}#k2rk .u1{min-height:0;overflow:auto}
#k2ru{position:fixed;left:14px;right:14px;bottom:calc(14px + env(safe-area-inset-bottom));z-index:47;box-sizing:border-box;padding:12px 12px 12px 20px;display:flex;align-items:center;gap:12px;background:#14181d;border:2px solid #ffb84d;border-radius:6px;box-shadow:0 8px 26px #000c;color:#f6f8fa;font-family:var(--ff,"Bahnschrift","Segoe UI",sans-serif);font-size:20px;font-weight:600}#k2ru[hidden]{display:none}#k2ru span{flex:1;min-width:0}#k2ru small{display:block;font-size:16px;color:#cdd5dd}
#k2ru button{font:inherit;height:52px;min-width:52px;border:0;border-radius:5px;cursor:pointer;color:#dfe5ea;background:linear-gradient(180deg,#3a424a,#262c32);box-shadow:inset 0 1px 0 #ffffff2e,0 0 0 1px #000,0 2px 4px #000a}#k2ru button[data-do]{min-width:130px;font-weight:700;color:#101418;background:linear-gradient(180deg,#f2f5f8,#c9d1d9)}#k2ru button:disabled{color:#7a858f;background:#2b323a}
#k2rk .l{min-height:0;overflow:auto;font-size:21px;font-weight:600;line-height:1.55}#k2rk .l i{display:block;font-style:normal;font-size:15px;letter-spacing:.1em;color:#98a3ae;margin-bottom:4px}#k2rk .l p{margin:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}#k2rk .l p+i{margin-top:16px}#k2rk .l .a{color:#ffb84d}
@media(max-height:480px){#k2rk{padding:10px 20px 12px;gap:8px 28px}#k2rk header{padding-bottom:6px}#k2rk .n b{font-size:76px}#k2rk .n span{font-size:22px}#k2rk .s{margin-top:6px;padding:7px 14px;font-size:16px}#k2rk .s b{font-size:25px}#k2rk .s small{font-size:15px;margin:0}#k2rk .k{padding-top:10px}}
@media(max-width:700px){#k2rk{grid-template-columns:minmax(0,1fr);grid-template-rows:auto auto minmax(0,1fr);padding-left:16px;padding-right:16px}#k2rk .n b{font-size:96px}#k2rk .s b{font-size:27px}#k2rk .l{font-size:18px}}
"""

RANKS_MODEL_JS = r"""
/* the box for the page that is open: {name, big, small, or, c: color, key: '' no key, 'on', 'busy'}. here: scroll down */
const RANKS_WHY = {faction: 'OPEN ONE IN REP', ranks: 'RANKS NOT SEEN', bars: 'BARS NOT SEEN', scroll: 'SCROLL TO THE BARS'};
function ranksBox(r, all) {
  const n = r.now ? String(r.now.name).toUpperCase() : '', h = r.help;
  if (h && h.busy) return {name: n, big: 'READING, KEEP OPEN', small: '', or: '', c: 'h', key: 'busy'};
  if (h) {
    if (h.failed === 'unsure') return {name: n, big: 'NOT SURE', small: 'TYPE THE REP IN CSR', or: '', c: '', key: 'on'};
    const b = {name: n, big: h.why === 'faction' ? 'NO FACTION SEEN' : h.failed ? 'NOT READ' : 'KEEP OPEN', small: RANKS_WHY[h.why] || '', or: h.failed ? 'OR TYPE THE REP IN CSR' : '', c: h.failed ? '' : 'h', key: 'on'};
    return b;
  }
  if (r.here) return {name: String(r.here.name).toUpperCase(), big: 'SCROLL DOWN', small: r.here.miss ? String(r.here.miss).toUpperCase() + ' IS MISSING' : '', or: '', c: '', key: ''};
  if (all) return {name: '', big: 'ALL READ', small: r.new ? 'NOT SAVED YET' : '', or: '', c: r.new ? '' : 'h', key: ''};
  return r.now ? {name: n, big: r.now.ok ? 'READ, NEXT ONE' : 'KEEP OPEN', small: '', or: '', c: r.now.ok ? 'g' : 'h', key: ''} : null;
}
/* what to show, null for nothing. r: {n, of, here, half, seen, left, now, help, state}. now and seen in ms: mobiGlas was last in front */
function ranksView(r, now, seen) {
  if (!r || r.on === false) return null;
  const up = s => String(s || '').toUpperCase(), rest = (r.half || []).filter(h => !r.here || h.name !== r.here.name), all = r.of > 0 && r.n >= r.of && !(r.half || []).length;
  if (!(r.state === 'page' || r.state === 'glas' || now - seen < 8000 || all && r.new && r.save)) return null;
  return {n: r.n, of: r.of, st: all && r.new && r.state !== 'page' ? '' : r.state === 'page' ? 'READING' : r.state === 'glas' ? 'OPEN REP' : 'GAME NOT IN FRONT', w: r.state !== 'page',
    box: ranksBox(r, all && !(r.now && !r.now.ok)), half: rest.map(h => up(h.name)), seen: (r.seen || []).map(up), left: (r.left || []).map(up), all,
    save: r.new && r.save ? {t: all ? 'SAVE' : 'SAVE ' + ranksNum(r.new), main: all} : null};
}
const ranksNum = n => n + (n === 1 ? ' FACTION' : ' FACTIONS');
/* the card at the lower edge when the panel isn't up, null when nothing waits. put: how many waited when it was put away */
function ranksCard(r, put) {
  return r && r.new && r.new !== put ? {t: 'REP OF ' + ranksNum(r.new) + ' NOT SAVED', small: r.save ? '' : 'SAVE IT IN CSR', save: !!r.save} : null;
}
/* after a key: what CSR answered. keys: [label, what it does, main] */
function ranksDone(a, did) {
  if (!a.ok) return {n: null, t: 'NOT SAVED', small: /^Not saved/.test(a.error || '') ? 'THE SETTINGS FILE COULD NOT BE WRITTEN' : String(a.error || 'CSR DOES NOT ANSWER').replace(/\.$/, '').toUpperCase(), held: [], c: '', keys: [['CLOSE', '', 0], ['TRY AGAIN', did, 1]]};
  if (a.did === 'undone') return {n: null, t: 'NOT SAVED', small: 'REP IS AS BEFORE', held: [], c: 'h', keys: [['SAVE AGAIN', 'save', 0], ['CLOSE', '', 1]]};
  const held = (a.held || []).map(h => [String(h.name).toUpperCase() + ' NOT SAVED', 'A CONTRACT NEEDS ' + String(h.needs).toUpperCase()]), out = (a.out || []).map(q => [String(q.name).toUpperCase() + ' NOT SAVED', String(q.why).replace(/\.$/, '').toUpperCase()]);
  return {n: a.n, t: (a.n === 1 ? 'FACTION' : 'FACTIONS') + ' SAVED', small: held.length + out.length ? (held.length + out.length) + ' NOT SAVED' : '', held: [...held, ...out], c: 'g', keys: [...(a.n ? [['UNDO', 'undo', 0]] : []), ...(held.length ? [['SAVE ANYWAY', 'anyway', 0]] : []), ['CLOSE', '', 1]]};
}
if (typeof module !== 'undefined') Object.assign(module.exports, {ranksView, ranksBox, ranksCard, ranksDone});
"""

RANKS_JS = r"""
/* ---------- ranks read off mobiGlas ---------- */
const RKS={at:-1e9,off:false,html:'',card:'',put:0,done:null,busy:false,r:null,on:false};
function ranksKey(did){if(RKS.busy)return;RKS.busy=true;ranksTick(RKS.r);
 fetch(api('/api/telemetry/rep'),{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json'},body:JSON.stringify(did?{do:did}:{})}).then(x=>x.json()).catch(()=>({ok:false})).then(a=>{RKS.busy=false;RKS.html='';if(did)RKS.done=ranksDone(a,did);ranksTick(RKS.r)})}
function ranksTap(x){const b=x.target.closest('button');if(!b||b.disabled)return;const did=b.dataset.do;
 if(b.dataset.now!=null){b.disabled=true;ranksKey('')}else if(did)ranksKey(did);else if(RKS.done){RKS.done=null;RKS.off=true;ranksTick(RKS.r)}else if(b.dataset.put!=null){RKS.put=RKS.r?RKS.r.new:0;ranksTick(RKS.r)}else{RKS.off=true;ranksTick(RKS.r)}}
function ranksTick(r){RKS.r=r||null;if(!r){RKS.off=false;RKS.put=0}else if(r.state==='page'||r.state==='glas')RKS.at=Date.now();
 const on=!!(r&&r.on);if(on&&!RKS.on){RKS.done=null;RKS.off=false;RKS.put=0}RKS.on=on;      /* a new reading replaces the last result */
 const D=RKS.done,v=D||RKS.off?null:ranksView(r,Date.now(),RKS.at),c=D||v?null:ranksCard(r,RKS.put),p=t=>`<p>${esc(t)}</p>`,dis=RKS.busy?'disabled':'',box=(id,h,was,role)=>{let e=document.getElementById(id);if(!h){if(e)e.hidden=true;RKS[was]='';return}
  if(!e){e=document.createElement('div');e.id=id;e.setAttribute('role',role);e.addEventListener('click',ranksTap);document.body.append(e)}e.hidden=false;if(h!==RKS[was]){RKS[was]=h;e.innerHTML=h}};
 box('k2ru',c&&`<span>${c.t}${c.small?`<small>${c.small}</small>`:''}</span>${c.save?`<button type="button" data-do="save" ${dis}>SAVE</button>`:''}<button type="button" data-put aria-label="CLOSE">×</button>`,'card','status');
 box('k2rk',D?`<header>REP</header><div class="a1"><div class="u1">${D.n==null?'':`<div class="n"><b>${D.n}</b></div>`}<div class="s ${D.c}"><b>${D.t}</b>${D.small?`<small>${esc(D.small)}</small>`:''}</div></div><div class="k">${D.keys.map(([t,d,m])=>`<button type="button" class="${m?'':'q'}" ${d?`data-do="${d}"`:''} ${dis}>${t}</button>`).join('')}</div></div><div class="l">${D.held.map(([a,b])=>`<p class="a">${esc(a)}</p>${p(b)}`).join('')}</div>`
 :v&&`<header>REP<span class="${v.w?'w':''}">${v.st}</span><button type="button">HIDE</button></header><div class="a1"><div class="u1"><div class="n"><b>${v.n}</b><span>OF ${v.of}</span></div>${v.box?`<div class="s ${v.box.c}">${esc(v.box.name)}<b>${v.box.big}</b>${v.box.small?`<small>${esc(v.box.small)}</small>`:''}${v.box.or?`<u>${v.box.or}</u>`:''}</div>`:''}</div><div class="k">${v.save?`<button type="button" class="${v.save.main?'':'q'}" data-do="save" ${dis}>${v.save.t}</button>`:''}${v.box&&v.box.key?`<button type="button" data-now ${v.box.key==='busy'?'disabled':''}>READ NOW</button>`:''}</div></div>
 <div class="l">${v.half.length?`<i>SCROLL DOWN</i>${v.half.map(t=>`<p class="a">${esc(t)}</p>`).join('')}`:''}${v.seen.length?`<i>OPEN AGAIN</i>${v.seen.map(t=>`<p class="a">${esc(t)}</p>`).join('')}`:''}${v.left.length?`<i>NOT OPENED</i>${v.left.map(p).join('')}`:''}</div>`,'html','status')}
"""
