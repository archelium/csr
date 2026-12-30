"""Kestrel's card for where you died: over the picture on MAIN, the same shape as an order of the squad, one key sets the way there.

It says the place of the death, not that the body still lies there: the game doesn't send that. It comes when you are up again, stays
two hours, and goes when you stand there or by its X. Then "Last Death" is back in the lists. A site's map marks the spot all that time. diedCard is pure (tests/test_slate_died.py).

The card and the squad's order stand in one stack, #cds: the map's keys stand above it: class ord, and
--cdh is how high it is."""

DIED_CSS = r"""
#dcd .od::before{background:#ff8a94;box-shadow:0 0 5px #ff8a9470}#dcd .od.on::before{background:var(--am);box-shadow:0 0 5px #ffb34770}#dcd .od>.ic{width:30px;height:30px;flex:none;color:#ff8a94}#dcd .od.on>.ic{color:var(--am)}
#dcd .od .ds:nth-last-child(2){padding-right:6px}#dcd .od>div:not(.ds){flex:0 1 auto}#dcd .od b{overflow:hidden;text-overflow:ellipsis}#dcd .cap{padding-top:0}#dcd .cap.go{color:#0b0d10;background:linear-gradient(180deg,#f3f7fa,#cdd7e0 40%,#b5c0cb)}#dcd .cap.x{min-width:44px;width:44px;padding:0;display:grid;place-items:center}#dcd .cap.x .ic{width:17px;height:17px}
"""

DIED_MODEL_JS = r"""
/* ---- where you died ----
   o: {last: {id, t, name, sys, body, level} the latest death, spot: its row with a position or null, now, shut: the id you closed,
       km: over the ground when it is on this body, up: metres it lies over you or null, foot: you are on foot, gm: through space otherwise, sys: the system you are in, on: the way there is set}
   -> null or {id, place, ago, far: 'km', 'gm', 'sys' or '', key: '' without a way there, there: you have arrived} */
const DIED = {S: 7200, THERE: .01, UP: 4};
/* there: on foot, on its floor. Flying over it is not being there, and thirty metres off you are still looking */
const diedThere = (o, r) => !!o.foot && o.km != null && o.km < Math.max(DIED.THERE, r) && (r > 0 || o.up == null || Math.abs(o.up) < DIED.UP);
const diedAgo = s => { const m = Math.max(0, Math.round(s / 60)); return m < 1 ? 'just now' : m < 60 ? m + ' min ago' : Math.floor(m / 60) + ' h' + (m % 60 ? ' ' + m % 60 + ' min' : '') + ' ago'; };
const diedName = n => String(n || '').replace(/\s+(?=\w*\d)(?=\w*[A-Z])[A-Z0-9]{5,6}\b/, '');
function diedCard(o) {
  const d = o.last, q = o.spot;
  if (!d || !(o.now - d.t < DIED.S) || o.shut === d.id) return null;
  if (q && diedThere(o, q.r || 0)) return {id: d.id, there: true};
  const n = diedName(d.name), b = d.body && d.body !== n && o.km == null ? d.body : '';
  /* exact: the name is the place next to it. A region or the last place you were seen at is only near it */
  const place = !n ? 'Place Unknown' : q && !q.r || d.level === 'place' || n === d.body ? n : 'Near ' + n;
  return {id: d.id, there: false, place: [place, b].filter(Boolean).join(', '), ago: diedAgo(o.now - d.t), rough: !!(q && q.r),
    far: !q ? '' : o.km != null ? 'km' : q.sys !== o.sys ? 'sys' : o.gm != null ? 'gm' : '', key: !q ? '' : o.on ? 'CLEAR' : q.r ? 'TO SITE' : 'SET'};
}
if (typeof module !== 'undefined') Object.assign(module.exports, {DIED, diedAgo, diedThere, diedCard});
"""

DIED_JS = r"""
/* ---------- where you died ---------- */
const DC={shut:(()=>{try{return localStorage.getItem('k7.died')||''}catch(e){return''}})(),card:null},diedShut=id=>{DC.shut=id;try{localStorage.setItem('k7.died',id)}catch(e){}};
/* the stack of cards at the lower edge of the picture, what lies under it moves up */
function cards(){let e=Q('#cds');if(!e){e=document.createElement('div');e.id='cds';e.innerHTML='<div id="dcd"></div><div id="sqo"></div>';Q('#sc').append(e)}return e}
function cardsLay(){const e=Q('#cds'),n=e?[...e.children].filter(c=>c.firstChild).length:0;RTC.toggle('ord',n>0);RTC.toggle('ord2',n>1);const h=n?e.offsetHeight:0;if(h!==DC.h){DC.h=h;HOST.style.setProperty('--cdh',h+'px')}}
function diedNow3(){const L=SPOTS.list,q=diedNow(L,surfNow()),l=SPOTS.died||q&&{id:q.id,t:q.t,name:q.name,sys:q.sys,body:q.body,level:q.r?'region':'exact'};if(!l||!L)return null;
 const s=L.find(x=>x.last&&Math.abs(x.t-l.t)<2)||null,m=s&&!S.nopos&&(S.mkn||[]).find(x=>x[3][5].id===s.id),h=hereRow(),r=s&&s.sys===HERE.sys?s.body?ent(s.sys,s.body)||BODN[s.body]&&ent(s.sys,BODN[s.body][1]):['','','',...s.xyz.map(v=>v/1e9)]:null,on=!!s&&(m?routeKey()===m[0]:S.goal===s.id);
 return{l,s,m,on,gm:!m&&h&&r?gm(h,r):null}}
/* the squad's arrow. An <s> is the timer bar in this kind of card */
const diedArr=a=>`<svg class="arw" viewBox="-12 -12 24 24" aria-hidden="true"><path transform="rotate(${Math.round(a/4)*4})" d="M0-10L8 8L0 4L-8 8z" fill="#f4f8fc"/></svg>`;
function diedLine(){const d=MODEL.live&&S.life==='ok'&&!(S.br&&phone)?diedNow3():null,c=d&&diedCard({last:d.l,spot:d.s,now:surfNow(),shut:DC.shut,km:d.m?d.m[1]:null,up:diedUp(d.s),foot:S.foot&&!S.eva,gm:d.gm,sys:HERE.sys,on:d.on}),e=cards().firstChild;
 if(c&&c.there){diedShut(c.id);if(d.on)routeOff()}
 /* a hit or a missile: the ship is what counts, the card waits */
 const show=c&&!c.there&&!(!foot&&(CV.on||mbDanger()));DC.card=c&&!c.there?c:null;DC.on=!!(show&&d.on);if(!show){put(e,'');return}
 const far=c.far==='km'?`${diedArr(d.m[2]-(S.foot?mr3():A.hd||0))}${c.rough?'\u2248 ':''}${kmT(d.m[1])}`:c.far==='gm'?gmT(d.gm):c.far==='sys'?esc(SYSN[d.s.sys]||''):'',w=phone||RTC.contains('tall')||Q('#cds').clientWidth<500;
 put(e,`<div class="od ${d.on?'on':''}">${spotIc('d')}<div><b>${w?'YOU DIED':'WHERE YOU DIED'}</b><small>${w?`<i class="fn end"><i>${esc(c.ago)}</i><i>, ${esc(c.place)}</i></i>`:fitN(c.place+', '+c.ago)}</small></div><div class="ds">${far}</div>${c.key?`<button class="cap ${d.on?'':'go'}" data-a="died:go">${c.key==='CLEAR'?'CLEAR':c.key==='TO SITE'?w?'ROUTE':'ROUTE TO SITE':w?'ROUTE':'SET ROUTE'}</button>`:''}<button class="cap x" data-a="died:x" aria-label="Close"><svg class="ic" viewBox="0 0 24 24"><path d="M6 6l12 12M18 6L6 18"/></svg></button></div>`)}
/* metres the spot lies over you, by the last reading */
function diedUp(s){const g=((MODEL.log||{}).server||{}).ground;return s&&s.xyz&&g&&g.body===s.body?Math.hypot(...s.xyz)-Math.hypot(g.x,g.y,g.z)*1e3:null}
/* the spot on a site's map, with its floor when you look at another one, and the way there. P: K7PLAN, y: you or null, k: pixels a metre */
function diedPlan(P,y,k){const n=performance.now();if(!DC.at||n-DC.at>400){DC.at=n;DC.d=MODEL.live&&S.life==='ok'?diedNow3():null}const d=DC.d,s=d&&d.s;if(!s||s.r||s.body!==P.S.d.body)return'';
 const w=s.xyz.map(v=>v/1e3),p=P.planAt(...w,s.body)||P.far(...w);if(!p)return'';const f=p.floor!=null&&p.floor!==P.planFloor()?P.plan.floors[p.floor]:null;
 return(d.on&&y?`<path d="M${y.x.toFixed(1)} ${y.y.toFixed(1)}L${p.px.toFixed(1)} ${p.py.toFixed(1)}" fill="none" stroke="#ff8a94" stroke-width="3" stroke-dasharray="8 7" vector-effect="non-scaling-stroke"/>`:'')
  +`<g class="ddp" transform="translate(${p.px.toFixed(1)} ${p.py.toFixed(1)}) scale(${(1/k).toFixed(4)})"><circle r="16" fill="#0b0e11" stroke="#ff8a94" stroke-width="2.5"/><path d="${SPOT_D.d}" transform="translate(-10.2 -10.4) scale(.85)" fill="none" stroke="#ff8a94" stroke-width="2.2"/><circle cx="-2.6" cy="0" r="1.5" fill="#ff8a94"/><circle cx="2.6" cy="0" r="1.5" fill="#ff8a94"/><text y="33">YOU DIED${f?', '+esc(plFl(f.name)[0]):''}</text></g>`}
function diedAct(v){const d=diedNow3();if(!d)return;if(v==='x'){diedShut(d.l.id);if(d.on)routeOff();return}if(!d.s)return;if(d.on){routeOff();return}if(SPOTS.route)spotSend({do:'clear'});S.sel=null;spotGo(d.s.id,1)}
"""
