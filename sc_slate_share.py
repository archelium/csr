"""Contract share and party alert for Kestrel: a card over PINNED with the seconds left to accept, a chip in the top bar, a chime.

The game has no command to accept a share, only the player's own accept key. Its banner is up for 5 s,
a party's for 20 s. Of about 770 shares
that ran out in real logs, 5 at most were accepted later."""

SHARE_CSS = r"""
#k2share{position:fixed;z-index:42;box-sizing:border-box;display:grid;grid-template-columns:auto minmax(0,1fr) auto;column-gap:14px;align-content:center;align-items:center;padding:8px 16px;background:linear-gradient(135deg,#062a38,#041018);border:1px solid #5bd1e6;box-shadow:0 0 18px rgba(91,209,230,.25);color:#e8fbff;cursor:pointer;overflow:hidden}
#k2share svg.ic{width:46px!important;height:46px!important;color:#5bd1e6;stroke-width:1.4}
#k2share .h{font-size:12px;letter-spacing:.18em;color:#5bd1e6;font-weight:700;white-space:nowrap}
#k2share .n{font-size:23px;line-height:28px;color:#fff;font-weight:700;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#k2share .d{font-size:12px;letter-spacing:.1em;color:#a9dbe6;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}#k2share .d b{color:#5be69a}
#k2share .s{text-align:right;font-size:44px;line-height:46px;color:#fff;font-weight:700;font-variant-numeric:tabular-nums;min-width:58px}
#k2share .s small{font-size:16px;color:#5bd1e6;margin-left:4px}#k2share .s span{display:block;font-size:11px;line-height:14px;letter-spacing:.12em;color:#ffb347}
#k2share .bar{grid-column:1/-1;height:7px;background:rgba(91,209,230,.16);margin-top:6px}#k2share .bar i{display:block;width:100%;height:100%;background:#5bd1e6;transform-origin:left}
#k2share.m{background:linear-gradient(135deg,#121e24,#060e12);border-color:#3f6b78;box-shadow:none}#k2share.m .h{color:#ffb347}#k2share.m .bar{display:none}
#k2share.m svg.ic{color:#5b8794}#k2share.m .n,#k2share.m .s{color:#b9d3da}#k2share.m .s{font-size:30px;line-height:34px}
#k2share.sm{padding:2px 12px}#k2share.sm svg.ic{width:28px!important;height:28px!important}#k2share.sm .d{display:none}#k2share.sm .n{font-size:18px;line-height:21px}#k2share.sm .s{font-size:28px;line-height:30px}#k2share.sm .bar{height:4px;margin-top:3px}
#k2shc{font:inherit;font-size:10.5px;letter-spacing:.1em;font-weight:700;padding:2px 8px;border:1px solid #5bd1e6;background:#5bd1e6;color:#04121a;white-space:nowrap;cursor:pointer}
#k2shc.o{background:rgba(91,209,230,.12);color:#5bd1e6}
"""

SHARE_MODEL_JS = r"""
/* the title without the game's blanks: "Preemptive Strike On ~mission(TargetName)" is "Preemptive Strike" */
function shareName(s) {
  const n = String(s || '').replace(/(\s+(on|from|at|in|for|to|of|against|near|the))*\s*~mission\([^)]*\)\s*$/i, '')
    .replace(/~mission\([^)]*\)/g, '…').replace(/^[…\s]+$/, '').trim();
  return n || 'Unnamed Contract';
}
/* seconds the game's banner is up, and the card's words */
const SHARE_KIND = {contract: {s: 5, one: 'CONTRACT SHARED', many: 'CONTRACTS SHARED', chip: 'CONTRACT', miss: 'CONTRACT SHARE MISSED', misses: 'CONTRACT SHARES MISSED', icon: 'i-contract'},
  party: {s: 20, one: 'PARTY INVITE', many: 'PARTY INVITES', chip: 'PARTY', miss: 'PARTY INVITE MISSED', misses: 'PARTY INVITES MISSED', icon: 'i-party'},
  launch: {s: 20, one: 'PARTY LAUNCH', many: 'PARTY LAUNCHES', chip: 'PARTY', miss: 'PARTY LAUNCH MISSED', misses: 'PARTY LAUNCHES MISSED', icon: 'i-party'}};
const SHARE_MISS_S = 120;
const shareKey = a => a.t + '|' + (a.nid || '') + '|' + (a.what || a.who);
/* what to show. asks: the log's shares with ages in seconds {up: since the banner came up, gone: since it left, added}, dis: keys
   tapped away. One still queued behind other banners counts as new with all its time ahead. Newest first, counted by kind. */
function shareView(asks, dis) {
  const L = (asks || []).filter(a => SHARE_KIND[a.kind] && a.age && !a.took && !(dis && dis.has(shareKey(a)))).reverse();
  const fresh = L.filter(a => a.open && a.age.gone == null && (a.age.up != null ? a.age.up < SHARE_KIND[a.kind].s + 2 : a.age.added < 30));
  const mk = (a, x) => Object.assign({kind: a.kind, name: a.kind === 'contract' ? shareName(a.what) : a.who || 'Unknown Player', rep: a.rep || null, bp: !!a.bp, key: shareKey(a)}, x);
  if (fresh.length) {
    const a = fresh[0], S = SHARE_KIND[a.kind].s, same = fresh.filter(b => b.kind === a.kind);
    return mk(a, {mode: 'new', n: same.length, keys: same.map(shareKey), total: S, left: Math.max(0, S - (a.age.up == null ? 0 : a.age.up))});
  }
  /* missed: ran out by itself, and the same contract wasn't shared again and taken since */
  const all = asks || [], i = L.findIndex(a => a.open && a.age.gone != null && a.age.gone < SHARE_MISS_S && !all.some(b => b.kind === a.kind && (b.took || b.kind !== 'contract' && !b.open) && b.what === a.what && b.who === a.who && b.age && b.age.added < a.age.added));
  if (i < 0) return null;
  const miss = L.filter(a => a.kind === L[i].kind && a.open && a.age.gone != null && a.age.gone < SHARE_MISS_S);
  return mk(L[i], {mode: 'missed', n: miss.length, keys: miss.map(shareKey), ago: L[i].age.gone});
}
if (typeof module !== 'undefined') Object.assign(module.exports, {shareName, shareView, shareKey, SHARE_KIND});
"""

SHARE_JS = r"""
/* ---------- contract shares and party prompts ---------- */
const SHR={log:null,at:0,dis:new Set(),v:null,h:''};
/* ages come from the PC, the tablet's clock can be off */
function shareNow(){const G=MODEL.live?MODEL.log:null;if(!G)return null;if(G!==SHR.log){SHR.log=G;SHR.at=performance.now()}const d=(performance.now()-SHR.at)/1000;
 return shareView((G.asks||[]).map(a=>a.age?Object.assign({},a,{age:{up:a.age.up==null?null:a.age.up+d,gone:a.age.gone==null?null:a.age.gone+d,added:a.age.added+d}}):a),SHR.dis)}
const shareHide=()=>{if(SHR.v)SHR.v.keys.forEach(k=>SHR.dis.add(k));shareTick()};
/* the banner's sound: not in a fight */
const shareCue=()=>{const v=SHR.v;return v&&v.mode==='new'&&!combat&&!k2Down()?v.key:null};
function shareTick(){if(phone)return;const v=SHR.v=k2Down()?null:shareNow(),crit=!!(K2.r&&K2.r.cards&&K2.r.cards.length),host=document.querySelector('#page-ship .msncard'),on=v&&!combat&&!crit&&host&&host.getClientRects().length;
 let e=$('#k2share');shareChip();if(!on){if(e)e.remove();SHR.h='';return}
 if(!e){e=document.createElement('div');e.id='k2share';e.setAttribute('role','alert');e.onclick=x=>{x.stopPropagation();shareHide()};document.body.appendChild(e);SHR.h=''}
 const b=host.getBoundingClientRect(),W=SHARE_KIND[v.kind],miss=v.mode==='missed',info=[v.rep?`<b>${v.rep} REP</b>`:'',v.bp?'BLUEPRINT':''].filter(Boolean).join(' · ');
 Object.assign(e.style,{left:b.left+8+'px',top:b.top+8+'px',width:b.width-16+'px',height:b.height-16+'px'});e.className=(miss?'m':'')+(b.height<118?' sm':'');
 const big=miss?(v.ago<60?Math.floor(v.ago)+'<small>s</small>':Math.floor(v.ago/60)+'<small>min</small>')+'<span>AGO</span>':Math.ceil(v.left)+'<small>s</small>';
 const h=`${ic(W.icon,'ic')}<div style="min-width:0"><div class="h">${miss?(v.n>1?v.n+' '+W.misses:W.miss):v.n>1?v.n+' '+W.many:W.one}</div><div class="n">${esc(v.name)}</div><div class="d">${[v.n>1?'NEWEST OF '+v.n:'',info,miss?(v.kind==='contract'?'ASK FOR A NEW SHARE':''):'ACCEPT IN GAME'].filter(Boolean).join(' · ')}</div></div><div class="s">${big}</div><div class="bar"><i></i></div>`;
 if(h!==SHR.h){SHR.h=h;e.innerHTML=h}const i=e.querySelector('.bar i');if(i&&!miss)i.style.transform='scaleX('+(v.left/v.total).toFixed(3)+')'}
/* the chip: solid while there is time, an outline in a fight or behind a warning card. A tap opens the main page */
function shareChip(){const v=SHR.v,at=document.querySelector('#threat .pct')||$('#clk'),on=v&&v.mode==='new'&&at&&!phone;let c=$('#k2shc');if(!on){if(c)c.remove();return}
 if(!c||c.previousElementSibling!==at){if(c)c.remove();c=document.createElement('button');c.id='k2shc';c.type='button';c.onclick=e=>{e.stopPropagation();const b=document.querySelector('.osb[data-p="ship"]');if(b)b.click()};at.after(c)}
 const quiet=combat||K2.r&&K2.r.cards&&K2.r.cards.length,W=SHARE_KIND[v.kind],t=quiet?W.chip:v.n>1?v.n+' '+W.many:W.one;c.className=quiet?'o':'';if(c.textContent!==t)c.textContent=t}
{const t0=threat;threat=function(){t0();shareChip()}}
setInterval(shareTick,100);
"""
