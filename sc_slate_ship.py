"""Your ship on Kestrel's maps: the one you left and the one you sit in, seen from above.

K7SHIP.mark() is the one drawing of a ship for every map (site plan, grid, surface map, the minimap on MAIN): an icon of fixed size,
hollow for the one you left, solid for the one you sit in. Round without a direction: one that isn't known is never shown.

The ship you left is the spot of kind "h" (sc_myspots.py): xyz is your seat when you left it, `head` the way it stands. REMOVE takes it
away at once, UNDO shows on every tablet for five seconds."""

SHIP_CSS = r"""
[data-ship]{cursor:pointer}#plShip text,#plE text{font-size:14.5px;font-weight:700;fill:#f6f8fa}#plShip tspan,#plE tspan{fill:#aeb9c3;font-weight:600}#plShip.dim{opacity:.3}#plE{pointer-events:none}#plE [data-ship]{pointer-events:auto}
#plShip .rl{fill:none;stroke:#eaf3fb;stroke-width:4px;stroke-dasharray:3 11;stroke-linecap:round;vector-effect:non-scaling-stroke}#plShip .rb{fill:none;stroke:#000;stroke-opacity:.65;stroke-width:8px;vector-effect:non-scaling-stroke}
.navmapp{position:relative}#shCard{position:absolute;left:96px;bottom:84px;z-index:4;width:min(330px,calc(100% - 116px));padding:10px;border-radius:7px;background:linear-gradient(180deg,#1b2025,#14181c);box-shadow:inset 0 1px 0 #ffffff1c,0 0 0 1px #000,0 4px 14px #000b;color:var(--txt)}#shCard[hidden]{display:none}.shplan #shCard.up{bottom:auto;top:128px}#app .navmapp:not(.shplan) #shCard{left:14px;bottom:14px}
#shCard .hd{display:grid;grid-template-columns:52px minmax(0,1fr) 40px;gap:10px;align-items:center;margin-bottom:10px}#shCard .hd svg{width:52px;height:52px;overflow:visible}#shCard b{display:block;font-size:18px;line-height:1.15;color:var(--hi);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}#shCard small{font-size:15px;color:var(--dim)}#shCard small u{text-decoration:none;color:var(--hi);font-weight:700;font-size:17px;margin-right:7px}
#shCard .ks{display:grid;grid-template-columns:1fr 1fr;gap:7px}#shCard .pkey{min-width:0;font-size:15px}#shCard .x{min-width:40px;min-height:40px;padding:0;font-size:20px}
#app.phone .shplan #shCard.up{bottom:auto;top:112px;left:76px;right:66px}#app.phone #shCard{left:10px;right:10px;width:auto;bottom:74px}#app.phone .navmapp:not(.shplan) #shCard{left:10px;bottom:10px}
#shUndo{position:absolute;right:66px;top:10px;z-index:5;max-width:430px;height:56px;padding:5px 6px 5px 16px;display:flex;align-items:center;gap:12px;border-radius:7px;overflow:hidden;background:linear-gradient(180deg,#2a3138,#1b2025);box-shadow:inset 0 1px 0 #ffffff1c,0 0 0 1px #000,0 4px 14px #000b;color:var(--hi)}#shUndo[hidden]{display:none}
#shUndo div{flex:1;min-width:0}#shUndo b{display:block;font-size:18px;line-height:21px;white-space:nowrap}#shUndo small{display:block;font-size:14px;line-height:17px;color:var(--dim);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}#shUndo .pkey{min-height:44px;min-width:84px;font-size:16px}#shUndo s{position:absolute;left:0;bottom:0;height:3px;width:100%;background:#dbe7f2;transform-origin:0 0;animation:shundo 5s linear forwards}@keyframes shundo{to{transform:scaleX(0)}}
"""

SHIP_JS = r"""
/* ---------- your ship on the maps ---------- */
const K7SHIP=(()=>{
/* seen from above, nose up, 34 high */
const ICON='M0-17L3.2-9.5L3.6-2L14.5 6.5V11L3.6 8L3 12L7 15.2V17.5L0 15.5L-7 17.5V15.2L-3 12L-3.6 8L-14.5 11V6.5L-3.6-2L-3.2-9.5Z';
/* SVG in pixels round zero. head: degrees clockwise from the top of the map, null when it isn't known. own: you sit in it. old: the position is */
function mark(o={}){const z=(o.size||34)/34,c=o.old?'#ffb347':'#f6f8fa',S=(f,s,w)=>`fill="${f}" stroke="${s}" stroke-width="${w}" stroke-linejoin="round"`,D='#0b0e11';
 return `<g class="shp" transform="scale(${z.toFixed(3)})${o.head==null?'':` rotate(${(+o.head).toFixed(1)})`}">`+(o.head==null?`<circle r="17" ${S(o.own?c:D,o.own?D:c,2)}/><path d="${ICON}" transform="translate(0 -.5) scale(.62)" fill="${o.own?D:c}"/>`:`<path d="${ICON}" ${S(D,D,o.own?4:6)}/><path d="${ICON}" ${o.own?S(c,c,.5):S(D,c,2.2)}/>`)+'</g>'}
/* the ship's own outline, for its card only */
const outline=c=>{const s=SHAPE[c];return s&&s[2]&&s[2].length>2?`<path d="M${s[2].map(([x,y])=>x+' '+-y).join('L')}Z" transform="scale(${(48/Math.max(s[0],s[1])).toFixed(3)})" fill="#3a454f" stroke="#dfe7ee" stroke-width="1.5" stroke-linejoin="round" vector-effect="non-scaling-stroke"/>`:mark({size:44})};
/* where the way to something off the map meets its edge. dx, dy: from the middle, right and down. p: room kept free [left, top, right,
   bottom]. null: it is on the map */
function edge(dx,dy,w,h,p){const X0=p[0]-w/2,X1=w/2-p[2],Y0=p[1]-h/2,Y1=h/2-p[3];if(dx>=X0&&dx<=X1&&dy>=Y0&&dy<=Y1)return null;let f=1;if(dx>X1)f=Math.min(f,X1/dx);if(dx<X0)f=Math.min(f,X0/dx);if(dy>Y1)f=Math.min(f,Y1/dy);if(dy<Y0)f=Math.min(f,Y0/dy);return{x:w/2+dx*f,y:h/2+dy*f,a:Math.atan2(dy,dx)*180/Math.PI+90}}
/* the one you left: the spot of kind h. The one you sit in: {cls, head, up: metres over the ground, landed} */
const left=()=>(SPOTS.list||[]).find(q=>q.k==='h')||null;
function own(){const M=MODEL,f=M.flight||{};if(!M.live||!M.ship||!shipK||!['pilot','gunner','crew'].includes(seat))return null;return{cls:shipK,head:f.heading==null?null:f.heading,up:f.radarAlt,landed:!!f.landed}}
/* the same clear of boxes [left, top, right, bottom], the keys: along the edge to the nearer end of the box */
function free(e,w,h,B){if(e)for(const b of B)if(e.x>b[0]-26&&e.x<b[2]+26&&e.y>b[1]-26&&e.y<b[3]+40){const L=[[b[0]-28,e.y],[b[2]+28,e.y],[e.x,b[1]-46],[e.x,b[3]+30]].filter(([x,y])=>x>30&&x<w-30&&y>30&&y<h-40).sort((p,q)=>Math.hypot(p[0]-e.x,p[1]-e.y)-Math.hypot(q[0]-e.x,q[1]-e.y))[0];if(L){e.x=L[0];e.y=L[1]}}return e}
/* on foot with your ship within 5 km on this planet: the grid is worth having without a squad too. m: how far */
function near(g){const q=left();if(!q||!g||q.body!==g.body||own())return null;const m=Math.hypot(q.xyz[0]-g.x*1e3,q.xyz[1]-g.y*1e3,q.xyz[2]-g.z*1e3);return m<5000?m:null}
const API={near,mark,edge,free,left,own};
/* ---------- on the plan and the grid ---------- */
const turn=(P,h)=>h==null||P.S.d.north==null?null:((h-P.S.d.north+90)%360+360)%360,put1=(e,h)=>{if(e&&e._h!==h){e._h=h;e.innerHTML=h}};
/* every frame, after you were moved. y: you or null */
API.plan=(P,y)=>{const g=document.getElementById('plShip'),E=document.getElementById('plE'),v=document.getElementById('plV');if(!g||!v)return;const q=left(),p=q&&q.body&&(!P.S.d.body||q.body===P.S.d.body)?P.far(q.xyz[0]/1e3,q.xyz[1]/1e3,q.xyz[2]/1e3):null,k=P.S.k||1;API.at=p&&y?{m:Math.hypot(p.px-y.x,p.py-y.y),a:Math.atan2(p.py-y.y,p.px-y.x)*180/Math.PI}:null;
 if(!p){put1(g,'');put1(E,'');return}
 const h=turn(P,q.head),d=API.at?fmtDist(API.at.m):'',on=window.K7ROUTE&&K7ROUTE.id()===q.id;
 const w=v.clientWidth,H=v.clientHeight,X=(p.px-P.S.cam.x)*k,Y=(p.py-P.S.cam.y)*k,B=P.keys(),ty=35,tw=(q.name.length+d.length+1)*4.1+6;
 /* its name slides out from under the keys */
 let tx=0;for(const b of B)if(Y+ty+H/2+4>b[1]&&Y+ty+H/2-14<b[3]){if(b[0]<w/2&&X+w/2-tw<b[2])tx=Math.max(tx,b[2]+tw-X-w/2);if(b[0]>w/2&&X+w/2+tw>b[0])tx=Math.min(tx,b[0]-tw-X-w/2)}if(Math.abs(tx)>tw+17)tx=0;
 /* the icon or the arrow at the edge, never both */
 const e=free(edge(X,Y,w,H,[34,34,34,46]),w,H,P.busy?B.concat(P.busy()):B);API.low=!e&&Y>-20;
 g.classList.toggle('dim',!!P.S.floor);
 put1(g,(on&&y?`<path class="rb" d="M${y.x.toFixed(1)} ${y.y.toFixed(1)}L${p.px.toFixed(1)} ${p.py.toFixed(1)}"/><path class="rl" d="M${y.x.toFixed(1)} ${y.y.toFixed(1)}L${p.px.toFixed(1)} ${p.py.toFixed(1)}"/>`:'')+(e?'':`<g data-ship="1" transform="translate(${p.px.toFixed(2)} ${p.py.toFixed(2)}) scale(${(1/k).toFixed(5)})"><circle r="26" fill="transparent"/>${mark({head:h})}<text x="${tx.toFixed(1)}" y="${ty}">${esc(q.name)}<tspan dx="6">${d}</tspan></text></g>`));
 put1(E,e?`<g data-ship="1" transform="translate(${e.x.toFixed(0)} ${e.y.toFixed(0)})"><circle r="26" fill="transparent"/><circle r="17" fill="#0b0e11" fill-opacity=".9" stroke="#dfe7ee" stroke-width="1.5"/><g transform="rotate(${Math.round(e.a/3)*3})"><path d="M0-29L7-20H-7z" fill="#dfe7ee"/></g><path d="${ICON}" transform="translate(0 -.5) scale(.62)" fill="#f6f8fa"/><text y="34">${d}</text></g>`:'')};
/* you in your ship: it takes the place of the dot */
API.you=(P,g)=>{const o=own(),e=g.querySelector('.ow');g.classList.toggle('inship',!!o);if(e)put1(e,o?`<g transform="scale(${(1/(P.S.k||1)).toFixed(5)})">${mark({head:turn(P,o.head),own:true,old:g.classList.contains('old')})}</g>`:'')};
/* the words over the plan while you sit in it */
API.title=()=>{const o=own();return!o?null:o.landed?'LANDED':o.up==null?null:`${o.up<1000?Math.round(o.up)+' m':(o.up/1000).toFixed(1)+' km'} ABOVE GROUND`};
/* ---------- its card ---------- */
let CARD=null,BUSY=false;
API.open=()=>{const q=left();CARD=CARD||!q?null:q.id;if(q)loadShip(q.cls);card()};
API.close=()=>{CARD=null;card()};
function card(){const M=document.querySelector('.navmapp');if(!M)return;let e=document.getElementById('shCard');const q=left();if(CARD&&(!q||q.id!==CARD))CARD=null;if(!CARD){if(e)e.hidden=true;return}
 if(!e){e=document.createElement('div');e.id='shCard';M.append(e)}e.hidden=false;M.classList.toggle('shplan',!!window.PLON);e.classList.toggle('up',!!window.PLON&&!!API.low);
 let m=null,a=null;if(window.PLON&&API.at){m=API.at.m;a=API.at.a+(K7PLAN.S.d.north??90)}else{const Y=surfYou(q.sys),B=SURF_SUN[q.body];if(Y&&B&&q.body===surfBody(q.sys)){const t=surfTo(B,Y.u,surfUnit(q.xyz));m=t.km*1e3;a=t.b}}
 const on=window.K7ROUTE&&K7ROUTE.id()===q.id;
 put1(e,`<div class="hd"><svg viewBox="-26 -26 52 52">${outline(q.cls)}</svg><div><b>${esc(q.name)}</b><small>${m==null?esc(q.body||''):`<u>${fmtDist(m)}</u>${PL_DIR[Math.round(((a%360+360)%360)/45)%8]}`}</small></div><button class="pkey x" data-shc="close" aria-label="Close">&times;</button></div><div class="ks"><button class="pkey ${on?'on':''}" data-shc="route">${on?'CLEAR ROUTE':'SET ROUTE'}</button><button class="pkey" data-shc="off">REMOVE</button></div>`)}
const send=b=>fetch(api('/api/telemetry/spots'),{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json'},body:JSON.stringify(b)}).then(r=>r.json()).catch(()=>({ok:false}));
/* the list changed here before the poll says so. Without a rev the next one brings all of it */
function press(k){const q=left();if(k==='close'||!q)CARD=null;else if(k==='route'&&window.K7ROUTE)K7ROUTE.id()===q.id?K7ROUTE.off():K7ROUTE.go(q.id);else if(k==='off'&&!BUSY){BUSY=true;send({do:'ship_off',id:q.id}).then(r=>{BUSY=false;if(r.ok||r.status==='GONE'){SPOTS.list=(SPOTS.list||[]).filter(x=>x.id!==q.id);SPOTS.rev='';CARD=null;API.undo(r.undo);drawMap()}else toast('i-bell','ship','SHIP NOT REMOVED',true);card()})}card()}
/* ---------- UNDO, on every tablet ---------- */
let UN=null,DONE='';
/* u: {n: which removal, name, s: seconds left} or nothing */
API.undo=u=>{if(!u||u.n===DONE)UN=null;else if(!UN||UN.n!==u.n)UN={n:u.n,name:u.name,s:u.s,end:Date.now()+u.s*1000};undo()};
function undo(){const M=document.querySelector('.navmapp');if(!M)return;let e=document.getElementById('shUndo');if(UN&&Date.now()>=UN.end)UN=null;if(!UN){if(e)e.hidden=true;return}
 if(!e){e=document.createElement('div');e.id='shUndo';M.append(e)}e.hidden=false;const p=!!window.PLON,m=p?document.getElementById('navPlan'):M.querySelector('.mapwrap');e.style.top=(m?m.offsetTop:0)+10+'px';e.style.left=(m?m.offsetLeft:0)+(p?78:12)+'px';put1(e,`<div><b>SHIP REMOVED</b><small>${esc(UN.name)}</small></div><button class="pkey" data-shu="${UN.n}">UNDO</button><s style="animation-delay:${(UN.s-5).toFixed(2)}s"></s>`)}
function back(n){DONE=n;UN=null;undo();send({do:'ship_back',n}).then(r=>{if(r.ok)SPOTS.rev='';else toast('i-bell','ship',r.status==='NEWER'?'NEWER SHIP KEPT':'SHIP NOT RESTORED',true)})}
document.addEventListener('click',e=>{const b=e.target.closest('[data-shc]');if(b){e.stopPropagation();press(b.dataset.shc);return}const u=e.target.closest('[data-shu]');if(u){e.stopPropagation();back(u.dataset.shu);return}if(e.target.closest('#navSurf [data-ship]')){e.stopPropagation();API.open()}},true);
setInterval(()=>{if(CARD)card();if(UN)undo()},250);
return API})();
window.K7SHIP=K7SHIP;
"""
