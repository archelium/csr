"""Kestrel's FEED: seven filters over the log's notices, and the lists on top of three of them. COMBAT has the session's numbers
and the ships destroyed nearby, PEOPLE who the log named, REWARDS the blueprints you received. sc_feed.py makes the lists.

What a list shows isn't repeated under EVENTS. ALL has everything as one stream."""
import json
import re

import sc_csr_pages
import sc_csr_steel

_SIL = re.search(r"^const SIL=\{.*?\};?$", sc_csr_steel.STEEL_JS, re.M | re.S).group(0)
_KINDS = ("helmet", "core", "arms", "legs", "backpack", "suit", "rifle", "pistol", "mag", "shipgun", "cooler", "shield", "power", "drive",
          "mining", "shirt", "optic", "item")
#: CSR's silhouettes and which item gets which, the same ones as on its Blueprints page
SILS = {k: re.search(rf"\b{k}:'([^']+)'", _SIL).group(1) for k in _KINDS}
_PICK = re.search(r"^function bpSil\(cat,kind\)\{.*?^\}", sc_csr_pages.PAGES_JS, re.M | re.S).group(0)

FEED_MODEL_JS = r"""
/* filter: [name, the notice groups it takes]. ALL takes every group, a group nobody takes is in SYSTEM */
const FEED_TABS = {all: ['ALL', []], combat: ['COMBAT', ['alert', 'SHIP LOST', 'CRIME STAT']], people: ['PEOPLE', ['people']], missions: ['MISSIONS', ['msn', 'CONTRACT']],
  rewards: ['REWARDS', ['money', 'bp']], zones: ['ZONES', ['zone']], system: ['SYSTEM', ['ship', 'CONNECTION', 'RADIATION', 'tip']]};
const feedTab = g => Object.keys(FEED_TABS).find(k => FEED_TABS[k][1].includes(g)) || 'system';
/* a prompt that names somebody stands with that person already */
const FEED_ASK = /Party Invite Received|Party Launching|Friend Request/i;
function feedNamed(text, people) { return FEED_ASK.test(text) && people.some(p => text.toLowerCase().includes(p.n.toLowerCase())) }
/* you, others, crashed: how the page always counted them */
function feedTally(kills) {
  const n = {you: 0, other: 0, crash: 0};
  for (const r of kills) if (r.reason === 'Collision') n.crash++; else if (r.by_me && !r.mine) n.you++; else if (!r.by_me) n.other++;
  return n;
}
/* the numbers on the keys: list entries and the events under them */
function feedCounts(feed, kills, people, bps) {
  const c = {}; for (const k in FEED_TABS) c[k] = 0;
  const F = feed.filter(e => e[6] !== 'chan');
  for (const e of F) { const t = feedTab(e[2]); if (!(t === 'people' && feedNamed(e[3], people)) && !(t === 'rewards' && e[6] === 'bp')) c[t]++ }
  c.combat += kills.length; c.people += people.length; c.rewards += bps.length; c.all = F.length + kills.length;
  return c;
}
if (typeof module !== 'undefined') Object.assign(module.exports, {FEED_TABS, feedTab, feedNamed, feedTally, feedCounts});
"""

FEED_CSS = r"""
/* ---- FEED ---- */
#app .page#page-feed{--pl:linear-gradient(180deg,#20262c,#181c21);--pls:inset 0 1px 0 #ffffff20,inset 0 -1px 0 #0006,0 0 0 1px #000,0 1px 2px #0007}
#app #page-feed>.panel:nth-child(2){padding-top:0!important}
#app #filters{display:grid;grid-template-columns:repeat(7,minmax(0,1fr));gap:5px!important;position:sticky;top:0;z-index:2;padding:9px 0 8px;margin:0 -2px 2px;padding-left:2px;padding-right:2px;background:linear-gradient(#1c2126,#1a1f23 88%,transparent)}
#app #filters button{min-height:44px;padding:0 4px;font-size:12.5px;letter-spacing:.03em;border-bottom:0!important;white-space:nowrap}#app #filters button i{font-size:11.5px;font-weight:600;color:#8f9ba7!important}#app #filters button.on i{color:#39424b!important}
#page-feed h4{margin:13px 5px 6px;font-size:12px;font-weight:600;letter-spacing:.1em;color:var(--dim);display:flex;flex-wrap:wrap;gap:2px 14px;justify-content:space-between;align-items:baseline;white-space:nowrap}#page-feed h4 span{display:flex;gap:15px;letter-spacing:.05em}#page-feed h4 span b{color:var(--hi);margin-left:5px;font-size:13.5px}#page-feed h4:first-child{margin-top:4px}#page-feed .fses+.fd2>div>h4,#page-feed .fd2>div+div>h4{margin-top:13px}
#page-feed .fses{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:6px}.fses div{display:grid;grid-template-columns:28px minmax(0,1fr);column-gap:10px;align-items:center;height:56px;padding:0 13px;border-radius:6px;background:#0a0d0f;box-shadow:var(--well)}.fses .ic{grid-row:1/3;width:24px;height:24px;color:#9aa6b1}.fses i{font-style:normal;font-size:11.5px;font-weight:600;letter-spacing:.06em;color:var(--dim);align-self:end;line-height:14px;white-space:nowrap}.fses b{font-size:21px;line-height:24px;align-self:start;color:var(--hi);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.fk,.fp,.fb{display:grid;gap:0 14px;align-items:center;min-height:54px;padding:0 14px 0 8px;margin-bottom:5px;border-radius:6px;background:var(--pl);box-shadow:var(--pls);break-inside:avoid;color:var(--txt)}.fk b,.fp b,.fb b{font-size:16.5px;line-height:20px;color:var(--hi);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.fk small,.fp small,.fb small{display:block;font-size:12.5px;line-height:15px;color:var(--dim);font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.fk .ag,.fp .ag,.fb .ag{font-size:13.5px;color:var(--dim);text-align:right;white-space:nowrap}.fk>div,.fp>div,.fb>div{min-width:0}.fk>div b,.fb>div b{display:block}
.fk{grid-template-columns:66px minmax(0,1.5fr) 92px minmax(0,1fr) 62px}.fk .sil{height:44px;display:grid;place-items:center;color:#93a1ad}.fk .silo{width:62px;height:42px}.fk .silo polygon{fill:#2b343b!important;stroke:#93a1ad!important;stroke-width:1.2}.fk .sil>svg.ic{width:26px;height:26px}.fk .stt{font-size:12px;font-weight:700;letter-spacing:.06em;color:#b7c2cc}.fk .stt.o{color:#7f8c97}.fk .by{display:flex;gap:8px;align-items:center;min-width:0;font-size:15px;font-weight:600;white-space:nowrap}.fk .by span{overflow:hidden;text-overflow:ellipsis}.fk .by .ic{width:16px;height:16px;flex:none;color:#8f9ba7}.fk .by.me .ic{color:#7df0b0}.fk .by.me{color:#fff}.fk.my b{color:#ffca86}.fk.my .silo polygon{stroke:#ffb347!important}
.fp{grid-template-columns:22px minmax(0,.9fr) minmax(0,1.6fr) 62px;padding-left:13px}.fp>.ic{width:20px;height:20px;color:#8f9ba7}.fp b em{font-style:normal;font-size:11.5px;letter-spacing:.07em;color:#7df0b0;margin-left:9px}.fp>div{font-size:15px;line-height:18px;font-weight:600;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.fb{grid-template-columns:58px minmax(0,1fr) minmax(0,1fr) 62px;min-height:62px}.fb .pc{position:relative;width:56px;height:52px;border-radius:5px;background:#0a0d0f;box-shadow:var(--well);display:grid;place-items:center;overflow:hidden}.fb .pc svg{width:32px;height:32px;fill:#5b6772}.fb .pc img{position:absolute;inset:3px;width:calc(100% - 6px);height:calc(100% - 6px);object-fit:contain;opacity:0}.fb .pc.ok img{opacity:1}.fb .pc.ok svg{visibility:hidden}.fb .fr{font-size:14px;line-height:17px;font-weight:600;color:var(--txt);display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:2;overflow:hidden}
#app #feedFull .ev{min-height:34px;padding:5px 10px;gap:10px;font-size:14px;color:#c3ccd4;border-left:0;border-bottom:1px solid #ffffff0d}#feedFull .ev .t{width:42px;font-size:13px}#feedFull .ev.bp{background:linear-gradient(90deg,#a48bff2e,transparent 62%);border-radius:5px;color:#e9e3ff}#feedFull .ev.bp svg.ic{color:#b9a5ff}
#app.wide #feedFull{columns:auto!important}#app.wide #feedFull.all{columns:2!important;column-gap:28px!important}#app.wide #feedFull .fd2{display:grid;grid-template-columns:minmax(0,1.5fr) minmax(0,1fr);gap:0 16px;align-items:start}#app.wide #page-feed .fd2>div>h4{margin-top:12px}#app.wide #filters button{min-height:40px}
#app.phone #filters{grid-template-columns:repeat(4,minmax(0,1fr));position:static}#app.phone #filters button{font-size:11.5px;letter-spacing:0}#app.phone .fses{grid-template-columns:1fr 1fr}#app.phone .fses div{padding:0 9px;column-gap:8px}#app.phone .fses div:nth-child(2){grid-column:1/-1;grid-row:2}#app.phone .fses i{font-size:10.5px;letter-spacing:.02em}
#app.phone .fk{grid-template-columns:54px minmax(0,1fr) auto;gap:1px 10px;min-height:78px;align-content:center;padding-right:11px}#app.phone .fk .sil{grid-row:1/3}#app.phone .fk .silo{width:54px}#app.phone .fk .ag{grid-column:3;grid-row:1;align-self:start}#app.phone .fk .stt{grid-column:3;grid-row:2;font-size:11px;text-align:right}#app.phone .fk .by{grid-column:2;grid-row:2;font-size:13.5px}
#app.phone .fp{grid-template-columns:22px minmax(0,1fr) auto;gap:1px 10px;min-height:64px;align-content:center}#app.phone .fp>.ic{grid-row:1/3}#app.phone .fp .ag{grid-column:3;grid-row:1}#app.phone .fp>div{grid-column:2/4;grid-row:2;font-size:13.5px}#app.phone .fp small{display:inline;margin-left:7px}
#app.phone .fb{grid-template-columns:58px minmax(0,1fr) auto;gap:1px 11px;padding:6px 11px 6px 8px}#app.phone .fb .pc{grid-row:1/3}#app.phone .fb .fr{grid-column:2/4;grid-row:2;font-size:13px}#app.phone .fb .fr:empty{display:none}#app.phone .fb .ag{align-self:start}
@media (max-width:360px){#app.phone .fp small{display:none}}
"""

FEED_JS = "\nvar SILS=" + json.dumps(SILS, separators=(",", ":")) + ";\n" + _PICK + r"""
/* ---------- FEED ---------- */
var FEEDH={},FBAD={};
/* functions and var, not const: the first render comes before this part of the page ran */
function feedAgo(t){const m=Math.max(0,Math.round((Date.now()/1000-t)/60));return m<1?'now':m<60?m+' min':Math.floor(m/60)+' h '+(m%60)+' min'}
function hhmm(t){return new Date(t*1000).toTimeString().slice(0,5)}
function shipN(c){return shipNameOf(baseCls(c))}
function anS(s){return (/^[aeiou]/i.test(s)?'an ':'a ')+s}
function lossBy(r){return r.reason==='Collision'?null:r.by_me?'You':isShipId(r.killer)?shipN(r.killer):r.killer||'Unknown'}
function lossDid(r){return r.level>=2?'destroyed':'disabled'}
function lossRow(r){const b=baseCls(r.cls);loadShip(b);const npc=/(^|_)AI(_|$)/i.test(r.cls||''),by=lossBy(r);
 return `<div class="fk ${r.mine?'my':''}"><span class="sil">${silo(b,64,42)}</span><div><b>${r.mine?'Your ':''}${esc(shipN(r.cls))}</b><small>${[r.mine?'your ship':npc?'NPC':'player ship',by?'combat':'collision',r.place].filter(Boolean).map(esc).join(', ')}</small></div><span class="stt ${r.level>=2?'':'o'}">${lossDid(r).toUpperCase()}</span><span class="by ${r.by_me&&by?'me':''}">${by?ic('i-kill'):''}<span>${by?esc(by):'Crashed'}</span></span><span class="ag">${feedAgo(r.t)}</span></div>`}
function personRow(p){const M=((MODEL.log||{}).party||{}).members||[],did=p.k==='kill'?`${p.lv>=2?'Destroyed':'Disabled'} ${p.mine?'your '+shipN(p.cls):anS(shipN(p.cls))}`:p.what;
 return `<div class="fp">${ic('i-friend')}<b>${esc(p.n)}${M.some(x=>x.toLowerCase()===p.n.toLowerCase())?'<em>PARTY</em>':''}</b><div>${esc(did)}${p.place?`<small>${esc(p.place)}</small>`:''}</div><span class="ag">${feedAgo(p.t)}</span></div>`}
/* the picture comes once per item. Without one, or offline, the silhouette stays */
function bpRow(b){const pic=b.cls&&!FBAD[b.cls]?`<img src="${api('/api/pic?kind=item&s=480&c='+encodeURIComponent(b.cls))}" alt="" onload="this.parentNode.classList.add('ok')" onerror="FBAD['${esc(b.cls).replace(/'/g,'')}']=1;this.remove()">`:'';
 return `<div class="fb"><span class="pc"><svg viewBox="0 0 100 100"><path fill-rule="evenodd" d="${SILS[bpSil(b.cat,b.kind)]||SILS.item}"/></svg>${pic}</span><div><b>${esc(b.n)}</b><small>${esc((b.kind||b.cat||'').replace(/ · /g,', '))}</small></div><div class="fr">${b.from?esc(b.from.replace(/\s*\[[^\]]*\]\*?/g,'')):''}</div><span class="ag">${feedAgo(b.t)}</span></div>`}
/* one stream: notices and losses by time, both newest first */
function feedAll(K){const L=K.map(r=>{const by=lossBy(r),n=shipN(r.cls);return [hhmm(r.t),'i-kill','loss',by?`${by} ${lossDid(r)} ${r.mine?'your '+n:anS(n)}`:`${r.mine?'Your '+n:n} crashed`,false,'','',r.t]});
 return feed.concat(L).map((e,i)=>[e,i]).sort((a,b)=>(b[0][7]||0)-(a[0][7]||0)||a[1]-b[1]).map(x=>x[0])}
function feed_(){const f=FEED_TABS[filter]?filter:'all',K=((MODEL.log||{}).kills||[]).slice().reverse(),P=MODEL.people||[],B=MODEL.bps||[],C=feedCounts(feed,K,P,B),put=(id,h)=>{FEEDH=FEEDH||{};if(FEEDH[id]!==h){FEEDH[id]=h;$(id).innerHTML=h}};
 const F=f==='all'?feedAll(K):feed.filter(e=>feedTab(e[2])===f&&!(f==='people'&&feedNamed(e[3],P))&&!(f==='rewards'&&e[6]==='bp')),ev=foldFeed(F,f).map(feedRow).join(''),none=t=>`<div class="unit">${t}</div>`,two=(t,s,rows,no)=>`<div class="fd2"><div><h4>${t}${s}</h4>${rows||none(no)}</div><div><h4>EVENTS</h4>${ev||none('NO NOTICES')}</div></div>`,num=n=>`<span><b>${n}</b></span>`;let h;
 if(f==='combat'){const n=feedTally(K),D=(MODEL.log||{}).deaths||[],s=(i,l,v)=>`<div>${ic(i)}<i>${l}</i><b>${v}</b></div>`;h=`<div class="fses">${s('i-kill','SHIPS YOU DESTROYED',n.you)}${s('i-skull','LAST KILLED BY',D.length?esc(D[D.length-1].killer||'—'):'—')}${s('i-downed','INCAPACITATED',SESS.downed)}</div>`+two('SHIPS DESTROYED NEARBY',`<span>BY YOU<b>${n.you}</b> OTHERS<b>${n.other}</b> CRASHED<b>${n.crash}</b></span>`,K.map(lossRow).join(''),'NO SHIP LOSSES LOGGED')}
 else if(f==='people')h=two('PEOPLE SEEN',num(P.length),P.map(personRow).join(''),'NO PLAYERS LOGGED');
 else if(f==='rewards')h=two('BLUEPRINTS RECEIVED',num(B.length),B.map(bpRow).join(''),'NO BLUEPRINTS THIS SESSION');
 else h=ev||none('NO NOTICES');
 put('#feedFull',h);$('#feedFull').classList.toggle('all',f!=='combat'&&f!=='people'&&f!=='rewards');
 put('#filters',Object.entries(FEED_TABS).map(([k,v])=>`<button class="${f===k?'on':''}" data-f="${k}">${v[0]} <i>${C[k]}</i></button>`).join(''));
 feed.forEach(e=>e[4]=false)}
$('#filters').addEventListener('click',e=>{const b=e.target.closest('button');if(!b)return;filter=b.dataset.f;feed_();const s=$('#feedFull').parentNode;s.scrollTop=0});
"""
