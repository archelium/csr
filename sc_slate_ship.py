"""Your ship on Kestrel's maps: the one you left and the one you sit in, seen from above.

K7SHIP.mark() is the one drawing of a ship for every map (site plan, grid, surface map, the minimap on MAIN). It uses SHAPE, the outline
cut from the game's 3D models, in metres with the nose up. True to scale while that is longer than `min` pixels, then the same outline at
that size. Without an outline or a direction it is a round token: a direction that isn't known is never shown.

The ship you left is the spot of kind "h" (sc_myspots.py): xyz is your seat when you left it, `in` where that is in the hull, `head` the
way it stands. The one you sit in comes from the telemetry, `in` from log.server.seat."""

SHIP_CSS = r"""
[data-ship]{cursor:pointer}#plShip text,#plE text{font-size:14.5px;font-weight:700;fill:#f6f8fa}#plShip tspan,#plE tspan{fill:#aeb9c3;font-weight:600}#plShip.dim{opacity:.3}#plE{pointer-events:none}#plE [data-ship]{pointer-events:auto}
#plShip .rl{fill:none;stroke:#eaf3fb;stroke-width:4px;stroke-dasharray:3 11;stroke-linecap:round;vector-effect:non-scaling-stroke}#plShip .rb{fill:none;stroke:#000;stroke-opacity:.65;stroke-width:8px;vector-effect:non-scaling-stroke}
.navmapp{position:relative}#shCard{position:absolute;left:96px;bottom:84px;z-index:4;width:min(330px,calc(100% - 116px));padding:10px;border-radius:7px;background:linear-gradient(180deg,#1b2025,#14181c);box-shadow:inset 0 1px 0 #ffffff1c,0 0 0 1px #000,0 4px 14px #000b;color:var(--txt)}#shCard[hidden]{display:none}.shplan #shCard.up{bottom:auto;top:128px}#app .navmapp:not(.shplan) #shCard{left:14px;bottom:14px}
#shCard .hd{display:grid;grid-template-columns:52px minmax(0,1fr) 40px;gap:10px;align-items:center;margin-bottom:10px}#shCard .hd svg{width:52px;height:52px;overflow:visible}#shCard b{display:block;font-size:18px;line-height:1.15;color:var(--hi);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}#shCard small{font-size:15px;color:var(--dim)}#shCard small u{text-decoration:none;color:var(--hi);font-weight:700;font-size:17px;margin-right:7px}
#shCard .ks{display:grid;grid-template-columns:1fr 1fr;gap:7px}#shCard .pkey{min-width:0;font-size:15px}#shCard .x{min-width:40px;min-height:40px;padding:0;font-size:20px}#shCard .ask{color:#1d0a06;background:linear-gradient(180deg,#ff8068,#d94f3a)}
#app.phone .shplan #shCard.up{bottom:auto;top:112px;left:76px;right:66px}#app.phone #shCard{left:10px;right:10px;width:auto;bottom:74px}#app.phone .navmapp:not(.shplan) #shCard{left:10px;bottom:10px}
"""

SHIP_JS = r"""
/* ---------- your ship on the maps ---------- */
const K7SHIP=(()=>{
const P={},MIN=28,SIGN='M12 2l4 6v8l5 4v2h-6l-3-2-3 2H3v-2l5-4V8z';
const outline=c=>{const s=SHAPE[c];if(!s||!s[2]||s[2].length<3)return null;return P[c]||(P[c]='M'+s[2].map(([x,y])=>x+' '+-y).join('L')+'Z')};
/* the longer side in metres, 0 without an outline */
const size=c=>outline(c)?Math.max(SHAPE[c][0],SHAPE[c][1]):0;
/* pixels a metre the ship is drawn with */
const scale=(c,k,min)=>{const L=size(c);return L?Math.max(k||0,(min||MIN)/L):0};
/* SVG in pixels, zero is where the reading was taken. o: {head: degrees clockwise from the top of the map or null, k: the map's pixels a
   metre, min: pixels, in: [right, forward] of the reading in the hull, own: you sit in it, old: the position is, dashed in amber} */
function mark(c,o={}){const d=o.head==null?null:outline(c),own=o.own;if(!d)return `<g class="shp"><circle r="13" fill="${own?'#eef3f7':'#3a454f'}" stroke="${o.old?'#ffb347':own?'#0b0e11':'#dfe7ee'}" stroke-width="${o.old?2.5:1.5}"${o.old?' stroke-dasharray="7 5"':''}/><g transform="translate(-9.6 -9.6) scale(.8)"><path d="${SIGN}" fill="${own?'#0b0e11':'#eef3f7'}"/></g></g>`;
 const z=scale(c,o.k,o.min),i=o.in&&z===o.k?o.in:[0,0],big=size(c)*z>90;
 return `<g class="shp" transform="rotate(${(+o.head).toFixed(1)}) translate(${(-i[0]*z).toFixed(1)} ${(i[1]*z).toFixed(1)}) scale(${z.toFixed(4)})"><path d="${d}" fill="${own?'#eef3f7':'#3a454f'}" fill-opacity="${own?big?.3:1:big?.6:.85}" stroke="#0b0e11" stroke-width="4" vector-effect="non-scaling-stroke"/><path d="${d}" fill="none" stroke="${o.old?'#ffb347':own&&!big?'#0b0e11':own?'#fff':'#dfe7ee'}"${o.old?' stroke-dasharray="7 5"':''} stroke-width="${o.old?2.5:own?2:1.5}" stroke-linejoin="round" vector-effect="non-scaling-stroke"/></g>`}
/* where the way to something off the map meets its edge. dx, dy: from the middle, right and down. p: room kept free [left, top, right,
   bottom]. null: it is on the map */
function edge(dx,dy,w,h,p){const X0=p[0]-w/2,X1=w/2-p[2],Y0=p[1]-h/2,Y1=h/2-p[3];if(dx>=X0&&dx<=X1&&dy>=Y0&&dy<=Y1)return null;let f=1;if(dx>X1)f=Math.min(f,X1/dx);if(dx<X0)f=Math.min(f,X0/dx);if(dy>Y1)f=Math.min(f,Y1/dy);if(dy<Y0)f=Math.min(f,Y0/dy);return{x:w/2+dx*f,y:h/2+dy*f,a:Math.atan2(dy,dx)*180/Math.PI+90}}
/* the one you left: the spot of kind h. The one you sit in: {cls, head, in, up: metres over the ground, landed} */
const left=()=>(SPOTS.list||[]).find(q=>q.k==='h')||null;
function own(){const M=MODEL,f=M.flight||{};if(!M.live||!M.ship||!shipK||!['pilot','gunner','crew'].includes(seat))return null;return{cls:shipK,head:f.heading==null?null:f.heading,in:((M.log||{}).server||{}).seat||null,up:f.radarAlt,landed:!!f.landed}}
/* the same clear of boxes [left, top, right, bottom], the keys: along the edge to the nearer end of the box */
function free(e,w,h,B){if(e)for(const b of B)if(e.x>b[0]-26&&e.x<b[2]+26&&e.y>b[1]-26&&e.y<b[3]+40){const L=[[b[0]-28,e.y],[b[2]+28,e.y],[e.x,b[1]-46],[e.x,b[3]+30]].filter(([x,y])=>x>30&&x<w-30&&y>30&&y<h-40).sort((p,q)=>Math.hypot(p[0]-e.x,p[1]-e.y)-Math.hypot(q[0]-e.x,q[1]-e.y))[0];if(L){e.x=L[0];e.y=L[1]}}return e}
/* on foot with your ship within 5 km on this planet: the grid is worth having without a squad too. m: how far */
function near(g){const q=left();if(!q||!g||q.body!==g.body||own())return null;const m=Math.hypot(q.xyz[0]-g.x*1e3,q.xyz[1]-g.y*1e3,q.xyz[2]-g.z*1e3);return m<5000?m:null}
const API={near,mark,edge,free,size,scale,outline,left,own,MIN};
/* ---------- on the plan and the grid ---------- */
const turn=(P,h)=>h==null||P.S.d.north==null?null:((h-P.S.d.north+90)%360+360)%360,put1=(e,h)=>{if(e&&e._h!==h){e._h=h;e.innerHTML=h}};
/* every frame, after you were moved. y: you or null */
API.plan=(P,y)=>{const g=document.getElementById('plShip'),E=document.getElementById('plE'),v=document.getElementById('plV');if(!g||!v)return;const q=left(),p=q&&q.body&&(!P.S.d.body||q.body===P.S.d.body)?P.far(q.xyz[0]/1e3,q.xyz[1]/1e3,q.xyz[2]/1e3):null,k=P.S.k||1;API.at=p&&y?{m:Math.hypot(p.px-y.x,p.py-y.y),a:Math.atan2(p.py-y.y,p.px-y.x)*180/Math.PI}:null;
 if(!p){put1(g,'');put1(E,'');return}loadShip(q.cls);
 const h=turn(P,q.head),z=scale(q.cls,k),r=h==null||!z?13:size(q.cls)*z/2,off=q.in&&z===k&&h!=null?[-q.in[0]*k,q.in[1]*k]:[0,0],c=Math.cos((h||0)*Math.PI/180),s=Math.sin((h||0)*Math.PI/180),mx=off[0]*c-off[1]*s,my=off[0]*s+off[1]*c,d=API.at?fmtDist(API.at.m):'',on=window.K7ROUTE&&K7ROUTE.id()===q.id;
 const w=v.clientWidth,H=v.clientHeight,X=(p.px-P.S.cam.x)*k+mx,Y=(p.py-P.S.cam.y)*k+my,B=P.keys(),ty=r>70?5:r+19,tw=(q.name.length+d.length+1)*4.1+6;
 /* its name slides out from under the keys */
 let tx=0;for(const b of B)if(Y+ty+H/2+4>b[1]&&Y+ty+H/2-14<b[3]){if(b[0]<w/2&&X+w/2-tw<b[2])tx=Math.max(tx,b[2]+tw-X-w/2);if(b[0]>w/2&&X+w/2+tw>b[0])tx=Math.min(tx,b[0]-tw-X-w/2)}if(Math.abs(tx)>tw+r)tx=0;
 g.classList.toggle('dim',!!P.S.floor);
 put1(g,(on&&y?`<path class="rb" d="M${y.x.toFixed(1)} ${y.y.toFixed(1)}L${p.px.toFixed(1)} ${p.py.toFixed(1)}"/><path class="rl" d="M${y.x.toFixed(1)} ${y.y.toFixed(1)}L${p.px.toFixed(1)} ${p.py.toFixed(1)}"/>`:'')+`<g data-ship="1" transform="translate(${p.px.toFixed(2)} ${p.py.toFixed(2)}) scale(${(1/k).toFixed(5)})"><circle cx="${mx.toFixed(1)}" cy="${my.toFixed(1)}" r="${Math.max(24,Math.min(r,60)).toFixed(0)}" fill="transparent"/>${mark(q.cls,{head:h,k,in:q.in})}<text x="${(mx+tx).toFixed(1)}" y="${(my+ty).toFixed(1)}">${esc(q.name)}<tspan dx="6">${d}</tspan></text></g>`);
 const e=free(edge(X,Y,w,H,[34,34,34,46]),w,H,B);API.low=!e&&Y>-20;
 put1(E,e?`<g data-ship="1" transform="translate(${e.x.toFixed(0)} ${e.y.toFixed(0)})"><circle r="26" fill="transparent"/><circle r="17" fill="#0b0e11" fill-opacity=".9" stroke="#dfe7ee" stroke-width="1.5"/><g transform="rotate(${Math.round(e.a/3)*3})"><path d="M0-29L7-20H-7z" fill="#dfe7ee"/></g><g transform="translate(-8.4 -8.4) scale(.7)"><path d="${SIGN}" fill="#eef3f7"/></g><text y="34">${d}</text></g>`:'')};
/* you in your ship: its outline in place of the dot. true when it was drawn */
API.you=(P,g)=>{const o=own(),h=o&&turn(P,o.head),e=g.querySelector('.ow'),k=P.S.k||1,show=!!o&&h!=null&&!!outline(o.cls);if(o)loadShip(o.cls);g.classList.toggle('inship',show);if(!e)return false;put1(e,show?`<g transform="scale(${(1/k).toFixed(5)})">${mark(o.cls,{head:h,k,min:34,in:o.in,own:true,old:g.classList.contains('old')})}</g>`:'');return show};
/* the words over the plan while you sit in it */
API.title=()=>{const o=own();return!o?null:o.landed?'LANDED':o.up==null?null:`${o.up<1000?Math.round(o.up)+' m':(o.up/1000).toFixed(1)+' km'} ABOVE GROUND`};
/* ---------- its card ---------- */
let CARD=null,ASK=0,BUSY=false;
API.open=()=>{const q=left();CARD=CARD||!q?null:q.id;ASK=0;card()};
API.close=()=>{CARD=null;card()};
function card(){const M=document.querySelector('.navmapp');if(!M)return;let e=document.getElementById('shCard');const q=left();if(CARD&&(!q||q.id!==CARD))CARD=null;if(!CARD){if(e)e.hidden=true;return}
 if(!e){e=document.createElement('div');e.id='shCard';M.append(e)}e.hidden=false;M.classList.toggle('shplan',!!window.PLON);e.classList.toggle('up',!!window.PLON&&!!API.low);
 let m=null,a=null;if(window.PLON&&API.at){m=API.at.m;a=API.at.a+(K7PLAN.S.d.north??90)}else{const Y=surfYou(q.sys),B=SURF_SUN[q.body];if(Y&&B&&q.body===surfBody(q.sys)){const t=surfTo(B,Y.u,surfUnit(q.xyz));m=t.km*1e3;a=t.b}}
 const on=window.K7ROUTE&&K7ROUTE.id()===q.id,sure=Date.now()<ASK,z=48/Math.max(1,size(q.cls));
 put1(e,`<div class="hd"><svg viewBox="-26 -26 52 52">${mark(q.cls,{head:q.head==null?null:0,k:z,min:48})}</svg><div><b>${esc(q.name)}</b><small>${m==null?esc(q.body||''):`<u>${fmtDist(m)}</u>${PL_DIR[Math.round(((a%360+360)%360)/45)%8]}`}</small></div><button class="pkey x" data-shc="close" aria-label="Close">&times;</button></div><div class="ks"><button class="pkey ${on?'on':''}" data-shc="route">${on?'CLEAR ROUTE':'SET ROUTE'}</button><button class="pkey ${sure?'ask':''}" data-shc="off">${sure?'CONFIRM':'REMOVE'}</button></div>`)}
/* the same four seconds the covered keys on MAIN give you */
function press(k){const q=left();if(k==='close')CARD=null;else if(!q)CARD=null;else if(k==='route'&&window.K7ROUTE)K7ROUTE.id()===q.id?K7ROUTE.off():K7ROUTE.go(q.id);else if(k==='off'){if(Date.now()>=ASK){ASK=Date.now()+COVER_MS;setTimeout(card,COVER_MS+60)}else if(!BUSY){ASK=0;BUSY=true;fetch(api('/api/telemetry/spots'),{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json'},body:JSON.stringify({do:'ship_off',id:q.id})}).then(r=>r.json()).catch(()=>({ok:false})).then(r=>{BUSY=false;if(r.ok||r.status==='GONE'){SPOTS.list=(SPOTS.list||[]).filter(x=>x.id!==q.id);CARD=null;drawMap()}else toast('i-bell','ship','SHIP NOT REMOVED',true);card()})}}card()}
document.addEventListener('click',e=>{const b=e.target.closest('[data-shc]');if(b){e.stopPropagation();press(b.dataset.shc);return}if(e.target.closest('#navSurf [data-ship]')){e.stopPropagation();API.open()}},true);
setInterval(()=>{if(CARD)card()},500);
return API})();
window.K7SHIP=K7SHIP;
"""
