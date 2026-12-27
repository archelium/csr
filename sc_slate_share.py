"""Contract share and party alert for Kestrel: a card over PINNED with the seconds left to accept, a chip in the top bar, a chime.

The game has no command to accept a share, only the player's own accept key. Its banner is up for 5 s,
a party's for 20 s. Of about 770 shares
that ran out in real logs, 5 at most were accepted later."""

SHARE_CSS = r"""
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
const SHR={log:null,at:0,dis:new Set(),v:null};
/* ages come from the PC, the tablet's clock can be off */
function shareNow(){const G=MODEL.live?MODEL.log:null;if(!G)return null;if(G!==SHR.log){SHR.log=G;SHR.at=performance.now()}const d=(performance.now()-SHR.at)/1000;
 return shareView((G.asks||[]).map(a=>a.age?Object.assign({},a,{age:{up:a.age.up==null?null:a.age.up+d,gone:a.age.gone==null?null:a.age.gone+d,added:a.age.added+d}}):a),SHR.dis)}
const shareHide=()=>{if(SHR.v)SHR.v.keys.forEach(k=>SHR.dis.add(k));shareTick()};
/* the banner's sound: not in a fight */
const shareCue=()=>{const v=SHR.v;return v&&v.mode==='new'&&!combat&&!k2Down()?v.key:null};
/* MAIN draws the card over the pinned contract */
function shareTick(){SHR.v=k2Down()?null:shareNow();if(!phone)shareChip()}
/* the chip: solid while there is time, an outline in a fight or behind a warning card. A tap opens the main page */
function shareChip(){const v=SHR.v,at=document.querySelector('#threat .pct')||$('#clk'),on=v&&v.mode==='new'&&at&&!phone;let c=$('#k2shc');if(!on){if(c)c.remove();return}
 if(!c||c.previousElementSibling!==at){if(c)c.remove();c=document.createElement('button');c.id='k2shc';c.type='button';c.onclick=e=>{e.stopPropagation();const b=document.querySelector('.osb[data-p="ship"]');if(b)b.click()};at.after(c)}
 const quiet=combat||K2.r&&K2.r.cards&&K2.r.cards.length,W=SHARE_KIND[v.kind],t=quiet?W.chip:v.n>1?v.n+' '+W.many:W.one;c.className=quiet?'o':'';if(c.textContent!==t)c.textContent=t}
{const t0=threat;threat=function(){t0();shareChip()}}
setInterval(shareTick,100);
"""
