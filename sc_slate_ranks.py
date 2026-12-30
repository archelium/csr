"""Kestrel while CSR reads ranks off mobiGlas: how many are read, "Scroll Down", what wasn't opened yet. White and steel, over the page,
under the warnings. It is up while mobiGlas is in front (sc_stats.ranks_live) and goes when the reading ends or with a tap."""

RANKS_CSS = r"""
#k2rk{position:fixed;inset:0;z-index:47;box-sizing:border-box;padding:calc(20px + env(safe-area-inset-top)) 28px 24px;background:#0b0d10;color:#f6f8fa;display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);grid-template-rows:auto minmax(0,1fr);gap:18px 34px;font-family:var(--ff,"Bahnschrift","Segoe UI",sans-serif)}#k2rk[hidden]{display:none}
#k2rk header{grid-column:1/-1;display:flex;align-items:center;gap:16px;padding-bottom:12px;border-bottom:1px solid #2b323a;font-size:17px;font-weight:600;letter-spacing:.1em;color:#98a3ae}#k2rk header span{margin-left:auto}#k2rk header span.w{color:#ffb84d}#k2rk header button{font:inherit;font-size:15px;letter-spacing:.06em;height:46px;min-width:92px;color:#dfe5ea;border:0;border-radius:5px;background:linear-gradient(180deg,#3a424a,#262c32);box-shadow:inset 0 1px 0 #ffffff2e,0 0 0 1px #000,0 2px 4px #000a;cursor:pointer}
#k2rk .n b{font-size:min(23vh,170px);line-height:1;font-weight:700;font-variant-numeric:tabular-nums}#k2rk .n span{font-size:30px;font-weight:600;color:#98a3ae;margin-left:14px}
#k2rk .s{margin-top:22px;padding:14px 18px;border:2px solid #ffb84d;border-radius:5px;font-size:19px;font-weight:600}#k2rk .s b{display:block;font-size:34px;line-height:1.2;color:#ffb84d}#k2rk .s small{display:block;font-size:17px;color:#cdd5dd;margin-top:2px}
#k2rk .s.h{border-color:#7a858f}#k2rk .s.h b{color:#f6f8fa}#k2rk .s.g{border-color:#4fe08f}#k2rk .s.g b{color:#4fe08f}
#k2rk .l{min-height:0;overflow:auto;font-size:21px;font-weight:600;line-height:1.55}#k2rk .l i{display:block;font-style:normal;font-size:15px;letter-spacing:.1em;color:#98a3ae;margin-bottom:4px}#k2rk .l p{margin:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}#k2rk .l p+i{margin-top:16px}#k2rk .l .a{color:#ffb84d}
@media(max-width:700px){#k2rk{grid-template-columns:minmax(0,1fr);grid-template-rows:auto auto minmax(0,1fr);padding-left:16px;padding-right:16px}#k2rk .n b{font-size:96px}#k2rk .s b{font-size:27px}#k2rk .l{font-size:18px}}
"""

RANKS_MODEL_JS = r"""
/* what to show, null for nothing. r: {n, of, here, half, seen, left, now, state}. now and seen in ms: mobiGlas was last in front */
function ranksView(r, now, seen) {
  if (!r || !(r.state === 'page' || r.state === 'glas' || now - seen < 8000)) return null;
  const up = s => String(s || '').toUpperCase(), rest = (r.half || []).filter(h => !r.here || h.name !== r.here.name);
  return {n: r.n, of: r.of, st: r.state === 'page' ? 'READING' : r.state === 'glas' ? 'OPEN REP' : 'GAME NOT IN FRONT', w: r.state !== 'page',
    here: r.here ? {name: up(r.here.name), miss: up(r.here.miss)} : null, half: rest.map(h => up(h.name)), now: !r.here && r.now ? {name: up(r.now.name), ok: !!r.now.ok} : null, seen: (r.seen || []).map(up), left: (r.left || []).map(up), all: r.of > 0 && r.n >= r.of && !(r.half || []).length};
}
if (typeof module !== 'undefined') Object.assign(module.exports, {ranksView});
"""

RANKS_JS = r"""
/* ---------- ranks read off mobiGlas ---------- */
const RKS={at:-1e9,off:false,html:''};
function ranksTick(r){if(!r)RKS.off=false;else if(r.state==='page'||r.state==='glas')RKS.at=Date.now();const v=RKS.off?null:ranksView(r,Date.now(),RKS.at);let e=document.getElementById('k2rk');
 if(!v){if(e)e.hidden=true;RKS.html='';return}
 if(!e){e=document.createElement('div');e.id='k2rk';e.setAttribute('role','status');e.addEventListener('click',x=>{if(x.target.closest('button')){RKS.off=true;e.hidden=true}});document.body.append(e)}
 const p=t=>`<p>${esc(t)}</p>`,h=`<header>REP<span class="${v.w?'w':''}">${v.st}</span><button type="button">HIDE</button></header><div><div class="n"><b>${v.n}</b><span>OF ${v.of}</span></div>${v.here?`<div class="s">${esc(v.here.name)}<b>SCROLL DOWN</b>${v.here.miss?`<small>${esc(v.here.miss)} IS MISSING</small>`:''}</div>`:v.now&&!(v.all&&v.now.ok)?`<div class="s ${v.now.ok?'g':'h'}">${esc(v.now.name)}<b>${v.now.ok?'READ, NEXT ONE':'KEEP OPEN'}</b></div>`:v.all?'<div class="s" style="border-color:#7a858f"><b style="color:#f6f8fa">ALL READ</b></div>':''}</div>
 <div class="l">${v.half.length?`<i>SCROLL DOWN</i>${v.half.map(t=>`<p class="a">${esc(t)}</p>`).join('')}`:''}${v.seen.length?`<i>OPEN AGAIN</i>${v.seen.map(t=>`<p class="a">${esc(t)}</p>`).join('')}`:''}${v.left.length?`<i>NOT OPENED</i>${v.left.map(p).join('')}`:''}</div>`;
 e.hidden=false;if(h!==RKS.html){RKS.html=h;e.innerHTML=h}}
"""
