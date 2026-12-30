"""Kestrel's SITE map on NAV: the plan of the Nyx I site you are at, floor by floor, with you on it.

The base are slices through the game's own models, pictures of kind "slice" (sc_sites.py says where each one lies). Only the marks
on top are drawn. The PC says which site it is (log.server.site), /live/site has its data. It shows with a position and goes with it.

Without a plan a squad gets a metre grid round you on every planet and moon, north up: heights instead of floors.

K7PLAN for others (the squad): plan.floors and plan.north, planAt(x, y, z in km, body) -> {px, py, h, floor, inside}, null on another body,
planFloor() -> the floor on screen, null for the whole site, pick(client x, y), toScreen(px, py), and the empty layer <g id="planSquad">
in plan metres, y down. A child with class k keeps its size. #plV fires "plan" when the site or the floor changes, detail null: no plan,
detail.grid: the grid, or its new middle."""

PLAN_CSS = r"""
#navPlan{position:relative;flex:1;min-height:0;overflow:hidden;border-radius:4px;background:#0d1013;touch-action:none}#navPlan[hidden],.plon .navmapp .mapwrap,.plon .navside>.lstop,.navside>.plnear[hidden],.plon .navmapp .ph .r{display:none!important}
#navPlan #plV{position:absolute!important;inset:0!important;width:100%!important;height:100%!important;display:block}#plV .k{transform:scale(var(--k,1))}#plT{transition:opacity .25s}#plT.dim{opacity:.3}
#plV text{font:600 15px var(--ff,Bahnschrift),"DIN Alternate",Arial,sans-serif;fill:#cdd5dd;text-anchor:middle;paint-order:stroke;stroke:#07090a;stroke-width:5px;stroke-linejoin:round}#plN text{fill:#a9b4be}#plN .bn{fill:#f6f8fa;font-size:17px}
#plV .mt{fill:#ff4d5c}#plV .tt{fill:#190305;stroke:none;font-size:14px;font-weight:700}#plV .mk{fill:#ffb347}#plV .mm{fill:#6fa8ff}#plV .mg{fill:#b99cff}#plV .ma{fill:none;stroke:#7fc0ff;stroke-width:3}#plV .me{fill:#07090a;stroke:#f6f8fa;stroke-width:2.5}#plV .ms{fill:#ff4d5c22;stroke:#ff4d5c;stroke-width:3}#plV .mr{fill:#2a1405;stroke:#ff9a5c;stroke-width:2.5}#plV .mu{fill:none;stroke:#ffe27a;stroke-width:2.5}#plV .mv{fill:#2b2310;stroke:#ffd68c;stroke-width:2.5}#plV .vt{fill:#ffd68c}#plV.pfar :is(.ms,.ma,.mu,.mm,.mg){display:none}#plV.pfar #plM .k>path{transform:scale(.8)}.plnopos #plF0,.plnopos #plC{display:none!important}#app .plnear button.nr{width:100%;border:0;border-top:1px solid var(--line);background:none;color:inherit;font:inherit;text-align:left;grid-template-columns:minmax(0,1fr) auto!important}.pkey.tx{font-size:14px;padding:0 6px;letter-spacing:0}.plnear button.nr.on b{color:#fff}.plnear button.nr:not(.on) b{color:#a9b4be}
#plV .ya{fill:#ffffff38}#plV .yo{fill:#0b0e11;stroke:#fff;stroke-width:2}#plV .yi{fill:#fff}#plV .hal{fill:none;stroke:#ffb347;stroke-width:.12}#plY.old .yo{stroke:#ffb347;stroke-dasharray:7 5}#plY.old .yi{opacity:.7}#plY.old .ya{opacity:.35}#plY.off{opacity:.45}#plY.inship .k{display:none}
#plW{position:absolute;left:50%;top:14px;transform:translateX(-50%);padding:6px 12px;border-radius:5px;background:#07090be0;font:600 13px var(--ff,Bahnschrift),"DIN Alternate",Arial,sans-serif;letter-spacing:.05em;color:#ffb347;white-space:nowrap;pointer-events:none}#plW[hidden]{display:none}.navdock.small #plW{top:auto;bottom:10px;font-size:12px}
#plK{position:absolute;left:10px;top:10px;display:grid;gap:7px}#plZ{position:absolute;right:10px;bottom:10px;display:flex;gap:7px}.pkey{border:0;border-radius:5px;min-width:56px;min-height:52px;padding:0 12px;font:600 17px var(--ff,Bahnschrift),"DIN Alternate",Arial,sans-serif;letter-spacing:.04em;color:var(--txt);background:var(--cap);box-shadow:var(--caps)}.pkey.on{background:var(--lit);color:#0b0d10}.pkey:focus-visible{outline:2px solid #fff;outline-offset:2px}
#navPlan #plC{position:absolute!important;right:12px!important;top:12px!important;left:auto!important;bottom:auto!important;width:44px!important;height:44px!important;flex:none!important}
#plS{position:absolute;left:14px;bottom:14px;font:600 13px var(--ff,Bahnschrift),"DIN Alternate",Arial,sans-serif;color:var(--txt);pointer-events:none}#plS[hidden],.plgrid #plK,.plgrid .plnear{display:none!important}#plS i{display:block;height:7px;margin-top:3px;border:1.5px solid #aab5bf;border-top:0}#plT .gl{fill:none;stroke:#26303a;stroke-width:1px;vector-effect:non-scaling-stroke}#plT .gm{fill:none;stroke:#3b4854;stroke-width:1.3px;vector-effect:non-scaling-stroke}
#plH{display:flex;align-items:baseline;gap:14px;padding:9px 4px;white-space:nowrap}#plH[hidden]{display:none}#plH b{font-size:27px;line-height:1;color:var(--hi)}#plH span{color:var(--dim);font-size:15px;overflow:hidden;text-overflow:ellipsis}#plH i{margin-left:auto;font-style:normal;font-size:15px;font-weight:600;color:var(--g)}#plH i.old{color:#ffb347}
.plnear .nr{display:grid;grid-template-columns:30px minmax(0,1fr) auto;align-items:center;gap:10px;min-height:52px;border-top:1px solid var(--line)}.plnear .nr svg{width:26px;height:26px;overflow:visible}.plnear .nr b{display:block;font-size:17px;font-weight:600;color:var(--hi);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.plnear .nr small{font-size:14px;color:var(--dim)}.plnear .nr em{font-style:normal;font-size:26px;font-weight:700;color:var(--hi);white-space:nowrap}.plnear .nr em u{text-decoration:none;font-size:14px;font-weight:400;color:var(--dim);margin-left:3px}
#app.phone #navPlan{flex:none;height:min(62vh,520px)}#app.portrait .navside>.plnear,#app.tall .navside>.plnear{grid-column:1/-1}#app.portrait .plnear .rows,#app.tall .plnear .rows,#app.wide .plnear .rows{display:grid;grid-template-columns:1fr 1fr;gap:0 18px}
#app.phone .pkey{min-width:48px;min-height:46px;padding:0 8px;font-size:15px}#app.phone .plnear .rows{display:grid;grid-template-columns:1fr 1fr;gap:0 12px}#app.phone .plnear .nr{grid-template-columns:22px minmax(0,1fr) auto;gap:7px}#app.phone .plnear .nr svg{width:20px;height:20px}#app.phone .plnear .nr b{font-size:15px}#app.phone .plnear .nr em{font-size:20px}#app.phone .plnear .nr small{font-size:12px}
"""

PLAN_JS = "\n" + r"""
/* ---------- SITE map ---------- */
const K7PLAN=(()=>{
const $=s=>document.querySelector(s), NS='http://www.w3.org/2000/svg', el=(n,a,h)=>{const e=document.createElementNS(NS,n);for(const k in a)e.setAttribute(k,a[k]);if(h!=null)e.innerHTML=h;return e};
const S={d:null,lib:null,B:[],floor:null,auto:true,follow:true,site:false,you:null,seen:null,cam:{x:0,y:0,w:300},want:null,hold:0};
const cv=document.createElement('canvas').getContext('2d'), P2=new Map(), inPath=(p,x,y)=>{if(!p)return false;let q=P2.get(p);if(!q)P2.set(p,q=new Path2D(p));return cv.isPointInPath(q,x,y,'evenodd')};
/* a reading comes every two seconds. Old: the ring grows. Lost: the marker is gone and the plan with it */
const GRID_UP=32,GRID_FAR=20000,GRID_MOVE=2000,GRID_STEPS=[1,5,10,50,100,500,1000,5000];
/* S.keep: the reading came from /showlocation, the PC says how long it holds. It has no LOST */
const STALE=8,LOST=60,gone=a=>a==null||a>LOST&&!S.keep,ageText=a=>a<100?Math.round(a)+' S OLD':a<5400?Math.round(a/60)+' MIN OLD':Math.round(a/3600)+' H OLD',FLOOR_UP=.5,FLOOR_KEEP=.7;
/* planet km -> plan */
function planAt(x,y,z,far){
  const d=S.d;if(!d||!d.at||d.at.length<7)return null;const[ox,oy,oz,w,a,b,c]=d.at,v=[x*1e3-ox,y*1e3-oy,z*1e3-oz];
  const t=[2*(-b*v[2]+c*v[1]),2*(-c*v[0]+a*v[2]),2*(-a*v[1]+b*v[0])],l=[v[0]+w*t[0]+(-b*t[2]+c*t[1]),v[1]+w*t[1]+(-c*t[0]+a*t[2]),v[2]+w*t[2]+(-a*t[1]+b*t[0])];
  const r=d.p[2]*Math.PI/180,C=Math.cos(r),Q=Math.sin(r),X=C*(l[0]-d.p[3])-Q*(l[1]-d.p[4]),Y=Q*(l[0]-d.p[3])+C*(l[1]-d.p[4]);
  if(far)return{px:X,py:-Y,h:l[2]};
  if(d.grid){if(Math.hypot(X,Y)>GRID_FAR)return null;return{px:X,py:-Y,h:(Math.hypot(x,y,z)-d.r)*1e3,inside:false,floor:null,b:null}}
  if(Math.hypot(X,Y,l[2])>1500)return null;const w_=where(X,-Y,l[2]);return{px:X,py:-Y,h:l[2],...w_};
}
/* a grid with its zero at a place on a planet: x east, y north, up from the planet's middle */
function gridAt(x,y,z,body){const R=Math.hypot(x,y,z),u=[x/R,y/R,z/R],q=Math.hypot(u[0],u[1]),e=q<1e-9?[0,1,0]:[-u[1]/q,u[0]/q,0],n=[-u[2]*e[1],u[2]*e[0],u[0]*e[1]-u[1]*e[0]],[a,b,c]=[[e[0],n[0],u[0]],[e[1],n[1],u[1]],[e[2],n[2],u[2]]],T=a[0]+b[1]+c[2];let Q;
  if(T>0){const s=2*Math.sqrt(T+1);Q=[s/4,(c[1]-b[2])/s,(a[2]-c[0])/s,(b[0]-a[1])/s]}else if(a[0]>b[1]&&a[0]>c[2]){const s=2*Math.sqrt(1+a[0]-b[1]-c[2]);Q=[(c[1]-b[2])/s,s/4,(a[1]+b[0])/s,(a[2]+c[0])/s]}else if(b[1]>c[2]){const s=2*Math.sqrt(1+b[1]-a[0]-c[2]);Q=[(a[2]-c[0])/s,(a[1]+b[0])/s,s/4,(b[2]+c[1])/s]}else{const s=2*Math.sqrt(1+c[2]-a[0]-b[1]);Q=[(b[0]-a[1])/s,(a[2]+c[0])/s,(b[2]+c[1])/s,s/4]}
  const o={grid:true,body,name:body,r:R,at:[x*1e3,y*1e3,z*1e3,...Q],p:[160,160,0,0,0],north:90,floors:{},tiles:{}};for(const k of 'bldnxhkmgaest')o[k]=[];return o}
/* which building and floor. A floor counts from half a metre under it, so a stair changes it near its top. The floor you were on */
/* stays until you are clearly past it. In a shaft between two floors: inside, no floor */
function where(x,y,h){
  let near=null;for(const b of S.B){const c=Math.cos(b.a),s=Math.sin(b.a),dx=(x-b.x)*10,dy=(y-b.y)*10,u=c*dx+s*dy,v=-s*dx+c*dy;if(u<b.box[0]-20||u>b.box[2]+20||v<b.box[1]-20||v>b.box[3]+20)continue;
    if(!b.F.some(f=>inPath(f.f,u,v)))continue;const H=h-b.h;if(H<b.F[0].z-1.2||H>b.F[b.F.length-1].hi)continue;let k=null;b.F.forEach((f,i)=>{if(H>=f.z-FLOOR_UP-(S.floor&&S.floor.b===b&&S.floor.i===i?FLOOR_KEEP:0)&&H<=f.hi+.3)k=i});near={b,i:k};break}
  return near?{inside:true,floor:near.i,b:near.b}:{inside:false,floor:null,b:null};
}
function load(d,lib){
  S.d=d;S.lib=lib;S.walk=S.busy=null;Object.assign(S,{floor:null,auto:true,follow:true,site:false,you:null,seen:null,look:null,la:null,nk:0,grid:null});S.B=d.h.filter(q=>lib.floors[q[0]]).map(q=>{const F=lib.floors[q[0]],n=[];F.forEach(f=>{let x=0,y=0;for(const m of f.f.matchAll(/([Ml])([^MlZz]*)z?/g)){const v=(m[2].match(/-?\d+/g)||[]).map(Number);if(m[1]==='M'){[x,y]=v;n.push([x,y])}else for(let i=0;i+1<v.length;i+=2){x+=v[i];y+=v[i+1];n.push([x,y])}}});
    return{t:q[0],x:q[1],y:-q[2],h:q[3],a:-q[4]*Math.PI/180,F,box:n.reduce((b,p)=>[Math.min(b[0],p[0]),Math.min(b[1],p[1]),Math.max(b[2],p[0]),Math.max(b[3],p[1])],[1e9,1e9,-1e9,-1e9])}});
  const v=$('#plV');v.innerHTML='<g id="plR"><g id="plT"></g><g id="plShip"></g><g id="plF"></g><g id="plN"></g><g id="plM"></g><g id="plStops"></g><g id="planSquad"></g><g id="plY"></g></g><g id="plE"></g><g id="plSE"></g>';
  paintSite();
  S.drawn=null;$('#plY')._t=null;$('#plY').innerHTML='<circle class="hal" r="0"/><g class="ow"></g><g class="k"><path class="ya" d="M0 0L-40-74A84 84 0 0 1 40-74z"/><circle class="yo" r="16"/><circle class="yi" r="9"/></g>';
  floors();marks();cam({x:0,y:0,w:Math.max(d.p[0],d.p[1]*asp())*1.02},true);
}
const asp=()=>{const v=$('#plV');return v.clientWidth/Math.max(1,v.clientHeight)};
/* the floor on screen: {b, i} of a building, null for the whole site from above */
function floors(){
  const f=S.floor,g=$('#plF');$('#plT').classList.toggle('dim',!!f);waits();if(!f){g.innerHTML='';$('#plN').innerHTML=S.d.b.map(q=>at(q[1],-q[2],label(q[0],'bn'))).join('')+S.d.l.map(q=>at(q[0],-q[1],`<text>Landing Pad</text>`)).join('');return}
  const h=f.b.h+f.b.F[f.i].z;let s='';for(const b of S.B){let k=b===f.b?f.i:b.F.findIndex(q=>Math.abs(b.h+q.z-h)<1.6);if(k<0)continue;s+=img(b.t+'-'+k,b.F[k].p,b.x,b.y,b.a*180/Math.PI)}
  g.innerHTML=s;waits();$('#plN').innerHTML=S.d.n.filter(n=>S.d.inn?onFloor(n[3],n[1],n[2]):Math.abs(n[3]-h-1.7)<1.9).map(n=>at(n[1],-n[2],/* under the elevator or door it names */S.d.inn&&/Elevator$|Exit$|Entrance$|Door \d$/.test(n[0])?`<g transform="translate(0 25)">${label(n[0])}</g>`:label(n[0]))).join('');
}
/* the slices of the game's own models, one picture a tile and a floor, each where it stands. Only the marks on top are drawn */
const img=(name,p,x,y,a)=>`<image href="${API.src(name)}" x="${p[0]}" y="${p[1]}" width="${p[2]}" height="${p[3]}" transform="translate(${x} ${y}) rotate(${a})" onload="K7PLAN.came(this)" onerror="K7PLAN.miss(this)"/>`;
/* a picture that isn't there stays out of the plan, the browser would stretch its broken-picture sign over it. Asked for again, once a minute after a while: the pack can still be on its way */
const missMs=n=>Math.min(60000,4000*2**(n-1));
const miss=e=>{e.style.visibility='hidden';const n=+(e.dataset.n||0)+1;e.dataset.n=n;waits();const u=e.getAttribute('href').replace(/&r=\d+$/,'');setTimeout(()=>{if(e.isConnected)e.setAttribute('href',u+'&r='+n)},missMs(n))},came=e=>{e.style.visibility='';e.dataset.ok=1;waits()};
/* walls that aren't there yet: it says so, or the floor looks empty */
let WT=0;const waits=()=>{if(!WT)WT=setTimeout(()=>{WT=0;const e=$('#plW'),L=e?[...$(S.floor?'#plF':'#plT').querySelectorAll('image')].filter(q=>!q.dataset.ok):[],t=!L.length?'':L.some(q=>+q.dataset.n>3)?'PLAN NOT LOADED, TRYING AGAIN':'LOADING PLAN';if(e&&e.textContent!==t){e.textContent=t;e.hidden=!t}},700)};
function paintSite(){const T=S.lib.tiles;$('#plT').innerHTML=S.d.x.filter(q=>T[q[0]]).sort((a,b)=>T[b[0]][2]*T[b[0]][3]-T[a[0]][2]*T[a[0]][3]).map(q=>img(q[0],T[q[0]],q[1],-q[2],-q[4])).join('')}
const at=(x,y,s,a='')=>`<g transform="translate(${x} ${y})" ${a}><g class="k">${s}</g></g>`;
/* in a station a level can climb: its own range counts, and only what stands in the area on screen */
const onFloor=(h,x,y)=>{const f=S.floor;if(!f)return null;const q=f.b.F[f.i],z=f.b.h+q.z;if(S.d.inn){const p=q.p,X=x-f.b.x,Y=-y-f.b.y;return h>z-1&&h<f.b.h+q.hi+1.5&&X>p[0]-2&&X<p[0]+p[2]+2&&Y>p[1]-2&&Y<p[1]+p[3]+2}return h>z-1.3&&h<z+3.2};
const KIND={t:['Turret','M-13-10h26v20h-26z'],k:['Keycard Door','M-8-8h16v16h-16z'],m:['Terminal','M0-9L9 7H-9z'],g:['Safe','M0-10L10 0 0 10-10 0z'],a:['Ladder','M-6-9v18M6-9v18M-6-4h12M-6 3h12'],e:['Elevator','M-10-10h20v20h-20zM-5 -1L0-6 5-1M-5 2L0 7 5 2'],r:['Fuse Door','M-9-9h18v18h-18zM1-6L-4 1H0L-1 6 4-1H0z'],u:['Fuse','M-4-7h8v14h-8z'],v:['Keycard','M-10-7h20v14h-20zM-6 3h6']};
function marks(){
  const d=S.d,fl=S.floor,o=[];for(const k of d.inn?['k','m','g','a','e','r','u']:['k','m','g','a','e'])for(const q of d[k])if(fl?onFloor(q[2],q[0],q[1]):k==='a'&&q[2]<4&&/* a whole outpost has forty */(d.a.length<15||!d.x[0][0].startsWith('o-')))o.push(at(q[0],-q[1],`<path class="m${k}" d="${KIND[k][1]}"/>`));
  for(const q of d.t)if(!fl||onFloor(q[3],q[1],q[2]))o.push(at(q[1],-q[2],`<path class="mt" d="${KIND.t[1]}"/><text class="tt" y="5">${q[0]?'S'+q[0]:'T'}</text>`));
  if(d.hostile)for(const q of d.s)if(!fl||onFloor(q[2],q[0],q[1]))o.push(at(q[0],-q[1],'<circle class="ms" r="9"/>'));
  if(d.inn&&fl)for(const q of d.v)if(onFloor(q[3],q[1],q[2]))o.push(at(q[1],-q[2],`<path class="mv" d="${KIND.v[1]}"/><text class="vt" y="24">${q[0]}</text>`));
  $('#plM').innerHTML=o.join('');
}
function cam(to,now){S.want=to;if(now){S.cam={...to};view()}}
/* only the lines on screen and a little more, squares of 40 to 200 pixels */
function gridDraw(k){const c=S.cam,v=$('#plV'),W=v.clientWidth/k,H=v.clientHeight/k,q=GRID_STEPS.find(s=>s*k>=38)||5000,G=S.grid||{};if(G.q===q&&Math.abs(c.x-G.x)<W/2&&Math.abs(c.y-G.y)<H/2&&G.w>=W*.8&&G.w<=W*2)return;S.grid={q,x:c.x,y:c.y,w:W};
  const x0=Math.floor((c.x-W)/q),x1=Math.ceil((c.x+W)/q),y0=Math.floor((c.y-H)/q),y1=Math.ceil((c.y+H)/q),p={gl:'',gm:''};for(let i=x0;i<=x1;i++)p[i%5?'gl':'gm']+=`M${i*q} ${y0*q}V${y1*q}`;for(let i=y0;i<=y1;i++)p[i%5?'gl':'gm']+=`M${x0*q} ${i*q}H${x1*q}`;$('#plT').innerHTML=`<path class="gl" d="${p.gl}"/><path class="gm" d="${p.gm}"/>`}
function view(){const v=$('#plV'),w=v.clientWidth,k=w/S.cam.w;/* a standing picture costs nothing: only what moved by a tenth of a pixel is written */const h=v.clientHeight,t=[w,h,k.toFixed(4),(S.cam.x*k).toFixed(1),(S.cam.y*k).toFixed(1),S.scale||1].join();S.k=k;if(S.drawn===t&&S.nk)return;S.drawn=t;$('#plR').setAttribute('transform',`translate(${w/2} ${h/2}) scale(${k}) translate(${-S.cam.x} ${-S.cam.y})`);const kk=(1/k*(S.scale||1)).toPrecision(4);if(S.kk!==kk){S.kk=kk;v.style.setProperty('--k',kk)}/* a big station from far: only what you find your way by */v.classList.toggle('pfar',!!(S.d&&S.d.inn&&k<1.9));if(S.d&&S.d.grid)gridDraw(k);const e=$('#plS');if(e&&S.grid&&S.d.grid){const t=`${S.grid.q} m<i style="width:${(S.grid.q*k).toFixed(1)}px"></i>`;if(e._h!==t){e._h=t;e.innerHTML=t}}if(!S.nk||Math.abs(k/S.nk-1)>.04)names();else clear()}
/* a long name goes on two lines, broken where the longer half is shortest */
function lines(t){const w=t.split(' ');if(t.length<20||w.length<2)return[t];return w.slice(1).map((_,i)=>[w.slice(0,i+1).join(' '),w.slice(i+1).join(' ')]).sort((a,b)=>Math.max(a[0].length,a[1].length)-Math.max(b[0].length,b[1].length))[0]}
const label=(t,c='')=>{const l=lines(t);return `<text class="${c}">`+(l.length<2?t:`<tspan x="0" dy="-.55em">${l[0]}</tspan><tspan x="0" dy="1.1em">${l[1]}</tspan>`)+'</text>'};
/* names keep their size on screen. One that would lie on another is left out until there is room, short names go first */
let NM=[],KEYS=[],EDG=[],KT=0;
/* hidden text has no width: measured once while it shows */
function wide(g,L){if(g._w)return g._w;g.style.display='';const w=Math.max(...L.map(q=>q.getComputedTextLength()));if(w>0)g._w=w;return w>0?w:Math.max(...L.map(q=>q.textContent.length))*8.4}
function names(){
  const k=S.nk=S.k,on=[],z=S.scale||1;if(S.d.inn)S.busy=S.floor?S.d.v.filter(q=>onFloor(q[3],q[1],q[2])).map(q=>[q[1]*k-q[0].length*4.5-4,-q[2]*k-10,q[1]*k+q[0].length*4.5+4,-q[2]*k+30]):[];NM=[...document.querySelectorAll('#plN>g')].map(g=>{const m=g.getAttribute('transform').match(/-?[\d.]+/g),t=g.querySelector('text'),p=[...t.querySelectorAll('tspan')];return{g,X:+m[0],Y:+m[1]+(g.querySelector('g[transform="translate(0 25)"]')?25*z/k:0),h:(p.length?20:11)*z,w:(wide(g,p.length?p:[t])/2+4)*z}});
  NM.slice().sort((a,b)=>a.w-b.w).forEach(n=>{n.off=on.some(o=>Math.abs(o.X-n.X)*k<o.w+n.w&&Math.abs(o.Y-n.Y)*k<o.h+n.h-2);if(!n.off)on.push(n)});clear(true);
}
/* and none slides under the keys, the compass or the scale. Where those are is looked up twice a second at most */
function clear(now){
  const v=$('#plV'),t=performance.now();if(now||t-KT>500){KT=t;const[b,m]=drawn();EDG=[...v.querySelectorAll('#plE>g,#plSE>g')].map(e=>{const q=e.getBoundingClientRect();return[(q.left-b.left)/m,(q.top-b.top)/m,(q.right-b.left)/m,(q.bottom-b.top)/m]});KEYS=['#plK','#plZ','#plC','#plS'].map(q=>$(q)).filter(e=>e&&e.getClientRects().length).map(e=>{const q=e.getBoundingClientRect(),more=e.querySelector('[data-sq]')?30:0;return[(q.left-b.left)/m-3,(q.top-b.top)/m-3,(q.right-b.left)/m+3+more,(q.bottom-b.top)/m+3]})}
  const cx=v.clientWidth/2,cy=v.clientHeight/2;for(const n of NM){const x=(n.X-S.cam.x)*S.k+cx,y=(n.Y-S.cam.y)*S.k+cy,bx=n.X*S.k,by=n.Y*S.k,d=n.off||x-n.w<3||x+n.w>v.clientWidth-3||y-n.h<3||y+n.h>v.clientHeight-3||S.busy&&S.busy.some(q=>bx+n.w>q[0]&&bx-n.w<q[2]&&by+n.h>q[1]&&by-n.h<q[3])||KEYS.concat(EDG).some(q=>x+n.w>q[0]&&x-n.w<q[2]&&y+n.h>q[1]&&y-n.h<q[3])?'none':'';if(n.d!==d){n.d=d;n.g.style.display=d}}
}
function setFloor(f){const a=S.floor;if(a&&f&&a.b===f.b&&a.i===f.i||!a&&!f)return;S.floor=f;floors();marks();if(S.k)names()}
/* a reading. Between two the marker glides, a jump of more than 60 m is a new spot */
/* r.head: where you look, degrees from north. Missing: the last arrow stays while the position is fresh */
function feed(r){
  if(!r){return}const p=planAt(r.x,r.y,r.z);if(p&&r.noH)Object.assign(p,{inside:false,floor:null,b:null});if(!p){S.you=null;S.seen=null;return}
  const now=r.now??r.t;if(!r.pred)S.seen=r.t;S.walk=K7WALK.feed(S.you?S.walk:null,{x:p.px,y:p.py,t:r.t,now,pred:r.pred,same:(x,y)=>{const w=where(x,y,p.h);return w.b===p.b&&w.floor===p.floor}});S.you=Object.assign(S.you||{},p,K7WALK.at(S.walk,now));if(r.head!=null)S.look={h:r.head,t:r.t};
  if(S.auto){if(p.inside&&p.floor!=null)setFloor({b:p.b,i:p.floor});else if(!p.inside||S.floor&&S.floor.b!==p.b)setFloor(null)}
}
function tick(now){
  const y=S.you,age=S.seen==null?null:now-S.seen,g=$('#plY');if(!g||!S.d)return null;
  if(y)Object.assign(y,K7WALK.at(S.walk,now));
  const lost=!y||gone(age);g.style.display=lost?'none':'';if(!lost){const yt=`translate(${y.x.toFixed(2)} ${y.y.toFixed(2)})`;if(g._t!==yt){g._t=yt;g.setAttribute('transform',yt)}g.classList.toggle('old',age>STALE);g.classList.toggle('off',!!S.floor&&!(y.inside&&y.b===S.floor.b&&(y.floor==null||y.floor===S.floor.i)));const L=S.look&&now-S.look.t<LOST&&S.d.north!=null?S.look.h-S.d.north+90:null,A=$('#plY .ya');A.style.display=L==null?'none':'';if(L!=null){S.la=S.la==null?L:S.la+(((L-S.la)%360+540)%360-180)*.15;const la=`rotate(${S.la.toFixed(1)})`;if(A._t!==la){A._t=la;A.setAttribute('transform',la)}}const hr=(+K7WALK.ring(S.walk,now)||0).toFixed(1),he=$('#plY .hal');if(he._r!==hr){he._r=hr;he.setAttribute('r',hr)}}
  if(y&&S.follow&&!lost){const near=S.B.some(b=>Math.hypot(y.x-b.x,y.y-b.y)<70),me=K7SHIP.own(),w=S.site?null:me?near?150:300:y.inside?46:near?130:300;/* on the grid S.fit says how wide, and you stand a little over the middle: the keys are below */if(S.d.grid){const f=S.fit||90;cam({x:y.x,y:y.y+GRID_UP*f/Math.max(1,$('#plV').clientWidth),w:f})}else if(w){const a=asp();/* large on MAIN: the height counts, the room beside you shows more */cam({x:y.x,y:y.y,w:S.big?w*a*1.2:Math.max(w,w*a*.75)})}}
  if(!lost)K7SHIP.you(API,g);
  const W=S.want,c=S.cam;if(W){const n=performance.now(),q=1-Math.exp(-Math.min(120,n-(S.ct||n-16))*.0057);S.ct=n;c.x+=(W.x-c.x)*q;c.y+=(W.y-c.y)*q;c.w*=Math.pow(W.w/c.w,q);view()}
  K7SHIP.plan(API,lost?null:y);
  return{age,lost,you:lost?null:y,near:lost?[]:nearest(y)};
}
/* one of each kind, the nearest on your floor, else on another one with how many floors up or down */
function nearest(y){
  const o=[],b=y.b;for(const k of ['k','m','g','a','e','t']){let r=null;for(const q of S.d[k]){const[X,Y,H]=k==='t'?[q[1],-q[2],q[3]]:[q[0],-q[1],q[2]],d=Math.hypot(X-y.x,Y-y.y);let up=0;if(b&&y.floor!=null&&k!=='t'){const F=b.F,i=F.reduce((n,f,j)=>H-b.h>=f.z-1.3?j:n,0);up=i-y.floor}const s=d+Math.abs(up)*40;if(!r||s<r.s)r={k,s,d,up,x:X,y:Y,n:KIND[k][0]+(k==='t'?` S${q[0]}`:''),a:Math.atan2(Y-y.y,X-y.x)*180/Math.PI}}if(r)o.push(r)}return o;
}
/* for others: every floor of every building, a building's own ones together and lowest first. Numbers count through this list */
const all=()=>S.B.flatMap((b,n)=>b.F.map((f,i)=>({name:f.n,lo:b.h+f.z,hi:b.h+f.hi,building:n+1+' '+b.t,b,i}))), num=(b,i)=>b&&i!=null?all().findIndex(q=>q.b===b&&q.i===i):null;
const plan={get floors(){return all().map(({b,i,...q})=>q)},get north(){return S.d&&S.d.north}};
const planAtOut=(x,y,z,body)=>{const p=body&&S.d&&S.d.body&&body!==S.d.body?null:planAt(x,y,z);return p&&{px:p.px,py:p.py,h:p.h,inside:p.inside,floor:num(p.b,p.floor)}};
/* a point on the screen -> plan, planet and floor, and back. Outside a building the height is the one of the nearest piece of ground */
/* a wide or small screen draws the page larger or smaller than its own pixels */
const drawn=()=>{const e=$('#plV'),v=e.getBoundingClientRect();return[v,v.width/(e.clientWidth||v.width)||1]};
function pick(cx,cy){const[v,m]=drawn(),px=(cx-v.left-v.width/2)/m/S.k+S.cam.x,py=(cy-v.top-v.height/2)/m/S.k+S.cam.y,f=S.floor,on=f&&where(px,py,f.b.h+f.b.F[f.i].z+.2);
  const b=on&&on.inside?on.b:null,i=b?on.floor:null,g=S.d.x.reduce((n,q)=>{const d=Math.hypot(q[1]-px,-q[2]-py);return d<n[0]?[d,q[3]]:n},[1e9,0])[1],h=b&&i!=null?b.h+b.F[i].z:S.d.grid?(S.you?S.you.h:0):g;return{px,py,h,floor:num(b,i),inside:!!b,...worldAt(px,py,h)}}
function worldAt(px,py,h){const d=S.d,[ox,oy,oz,w,a,b,c]=d.at,r=-d.p[2]*Math.PI/180,C=Math.cos(r),Q=Math.sin(r),v=[C*px+Q*py+d.p[3],Q*px-C*py+d.p[4],d.grid?h-(px*px+py*py)/2e3/d.r:h],t=[2*(b*v[2]-c*v[1]),2*(c*v[0]-a*v[2]),2*(a*v[1]-b*v[0])];
  return{x:(ox+v[0]+w*t[0]+b*t[2]-c*t[1])/1e3,y:(oy+v[1]+w*t[1]+c*t[0]-a*t[2])/1e3,z:(oz+v[2]+w*t[2]+a*t[1]-b*t[0])/1e3}}
const toScreen=(px,py)=>{const[v,m]=drawn();return{cx:(px-S.cam.x)*S.k*m+v.left+v.width/2,cy:(py-S.cam.y)*S.k*m+v.top+v.height/2}};
const zoom=f=>{S.follow=false;const c=S.want||S.cam;cam({...c,w:Math.max(14,Math.min(S.d&&S.d.grid?20000:2200,c.w/f))})};
const pan=(dx,dy)=>{const m=drawn()[1];S.follow=false;S.cam.x-=dx/m/S.k;S.cam.y-=dy/m/S.k;S.want={...S.cam};view()};
/* a place however far it is, and the boxes of the keys in the plan's own pixels */
const far=(x,y,z)=>planAt(x,y,z,true),keys=()=>KEYS,/* members and markers in the same pixels, once the squad has drawn them */busy=()=>{const v=$('#plV'),ox=v.clientWidth/2-S.cam.x*S.k,oy=v.clientHeight/2-S.cam.y*S.k;return(S.busy||[]).map(b=>[b[0]+ox,b[1]+oy,b[2]+ox,b[3]+oy])};
const API={miss,came,gone,ageText,far,keys,busy,gridAt,GRID_MOVE,GRID_UP,src:n=>api(`/api/pic?kind=${n.startsWith('in-')?'inside':n.startsWith('o-')?'outpost':'slice'}&c=${encodeURIComponent(n)}&s=1`),S,KIND,pick,worldAt,toScreen,load,feed,tick,plan,planAt:planAtOut,planFloor:()=>S.floor?num(S.floor.b,S.floor.i):null,setFloor,zoom,pan,cam,view,asp,floors:()=>S.floor?S.floor.b.F:null};API.near=nearest;API.LOST=LOST;return API;
})();
window.K7PLAN=K7PLAN;
/* LP.at: the site the PC named. view: null follows (the plan shows when it can), else what you chose until you leave the site */
const LP={slow:{on:null,at:null},no:false,at:null,pick:null,d:null,req:0,view:null,on:false,ground:0,off:0,sig:'',nh:'',head:''};
const PL_FL={Ground:['GROUND FLOOR','G'],Second:['SECOND FLOOR','2'],Third:['THIRD FLOOR','3'],Fourth:['FOURTH FLOOR','4'],Fifth:['FIFTH FLOOR','5'],Main:['MAIN FLOOR','1']},PL_B={command:'Command Building',logistics:'Logistics',generic:'Side Building',habitation:'Housing',storage:'Storage',maintenance:'Maintenance',guildhall:'Guild Hall',bridge:'Bridge'};
const PL_DIR=['North','Northeast','East','Southeast','South','Southwest','West','Northwest'],PL_C={k:'#ffb347',m:'#6fa8ff',g:'#b99cff',a:'#7fc0ff',e:'#f6f8fa',t:'#ff4d5c'},/* a level of a station goes by its number or its first word */plFl=n=>PL_FL[n]||[n.toUpperCase(),(n.match(/\d+$/)||[n.split(' ')[0].toUpperCase()])[0]],plB=b=>LP.d&&LP.d.inn?LP.d.areas[LP.d.h.findIndex(q=>q[0]===b.t)]:/* an outpost names its buildings itself, one by one like h */b.t.startsWith('o-')?((LP.d.b||[])[LP.d.h.findIndex(q=>q[0]===b.t&&Math.abs(q[1]-b.x)<.1&&Math.abs(q[2]+b.y)<.1)]||['Building'])[0]:PL_B[b.t.split('_')[0]]||'Building',plNow=()=>Date.now()/1000+LP.off;
function planSay(){const v=$('#plV');if(v)v.dispatchEvent(new CustomEvent('plan',{bubbles:true,detail:LP.on?{name:LP.d.name,floor:K7PLAN.planFloor(),grid:!!LP.d.grid}:null}))}
/* every poll: which site, its data once, a new reading. V.site stays through a fight without a reading (sc_sites.Hold), V.close are
   the sites round you to pick with SITE. A picked one goes when you are at a site, or with the map chosen instead */
function planPick(V){if(V.site){LP.pick=null;return V.site}if(LP.pick&&(V.shard!==LP.pick.sh||LP.view===false||planLeft(V,LP.pick)))LP.pick=null;return LP.pick||planNear(V)}
/* slow in a seat the site ahead has its map from a kilometre before its edge on. No insides of stations, they are picked by hand */
function planNear(V){const q=!foot&&LP.slow.on&&V.ground&&V.ground.age<20?(V.close||[]).find(q=>q.i<1e5&&q.m<=(LP.at&&LP.at.i===q.i?1500:1000)):null;return q||null}
/* a site picked by hand goes once you are far from it */
function planLeft(V,p){return !!(V.ground&&V.ground.age<20)&&!(V.close||[]).some(q=>q.i===p.i)}
/* flying over a site isn't being at it: its map opens by itself on foot, or in a seat once you are slow (80 m/s) for a moment, and goes when you
   are fast again (120 m/s). SITE is still there to tap. v: m/s, null when the vehicle sends none */
function planSlow(S,foot,v,now){const want=foot||v==null?true:v<80?true:v>120?false:S.on;if(S.on==null||foot)S.on=want;if(want===S.on)S.at=null;else if(S.at==null)S.at=now;else if(now-S.at>=1500){S.on=want;S.at=null}return S.on}
function planNext(){const V=((MODEL.log||{}).server)||{},L=V.close||[];if(V.site||!L.length)return false;const k=L.findIndex(q=>LP.pick&&q.i===LP.pick.i),q=L[LP.on&&k>=0?(k+1)%L.length:0];LP.pick={i:q.i,n:q.n,sh:V.shard};LP.view=true;planPoll();return true}
function planPoll(){planSlow(LP.slow,!!foot,MODEL.flight&&MODEL.flight.speed,Date.now());const V=((MODEL.log||{}).server)||{},g=V.ground;K7PLAN.S.keep=!!(g&&g.keep);const fresh=MODEL.live&&g&&(g.keep||g.age<K7PLAN.LOST),sq=!!(MODEL.squad&&MODEL.squad.on),sh=fresh&&!V.site&&!sq?K7SHIP.near(g):null,a=MODEL.live&&planPick(V)||(!fresh?null:sq||sh!=null?{i:'grid '+g.body,n:g.body,grid:1}:null);
 if(!a){LP.at=null;LP.view=null;return planShow()}
 if(!LP.at||LP.at.i!==a.i){LP.at=a;/* on NAV's page the grid for your ship alone is offered, on MAIN it is the map of open ground */LP.view=a.grid&&!sq&&!(window.K7MAP&&K7MAP.docked())?false:null;LP.d=null;LP.ground=0;const n=++LP.req;if(a.grid)LP.d=K7PLAN.gridAt(g.x,g.y,g.z,g.body);else fetch(api('/live/site?i='+a.i+'&v='+(document.querySelector('meta[name=csr]')||{}).content),{credentials:'same-origin'}).then(r=>r.ok?r.json():Promise.reject()).then(d=>{if(n!==LP.req)return;LP.d=Object.assign(d,{body:d.inn?null:d.body});planShow()}).catch(()=>{if(n===LP.req)setTimeout(()=>{if(n===LP.req)LP.at=null},5000)})}
 if(sq!==LP.sq){if(sq&&LP.view===false&&!LP.sq)LP.view=null;LP.sq=sq}
 if(sh!=null&&g){const w=Math.max(90,Math.min(4000,sh*2.7)),f=K7PLAN.S.fit;if(!f||w>f||w<f*.55)K7PLAN.S.fit=w*1.1}
 /* far from the middle: a new one round you, the view stays as it is */
 if(LP.d&&LP.d.grid&&LP.ground){const p=K7PLAN.planAt(g.x,g.y,g.z);if(!p||Math.hypot(p.px,p.py)>K7PLAN.GRID_MOVE){const w=K7PLAN.S.cam.w;LP.d=K7PLAN.gridAt(g.x,g.y,g.z,g.body);LP.ground=0;K7PLAN.load(LP.d,LP.d);K7PLAN.cam({x:0,y:0,w},true);planSay()}}
 /* its plan without you: nothing read yet, or the inside of a station, where your place isn't known */
 if(LP.d&&(!g||LP.d.inn)){if(!LP.ground&&LP.bare!==LP.d){LP.bare=LP.d;K7PLAN.load(LP.d,{tiles:LP.d.tiles,floors:LP.d.floors});if(LP.d.inn)planArea(0)}return planShow()}
 if(LP.d&&g.t!==LP.ground){if(!LP.ground||!$('#plR'))K7PLAN.load(LP.d,{tiles:LP.d.tiles,floors:LP.d.floors});LP.ground=g.t;LP.off=g.t+g.age-Date.now()/1000;const l=V.look;K7PLAN.feed({x:g.x,y:g.y,z:g.z,t:g.t,now:plNow(),head:l&&l.age<5?l.head:null})}
 /* in a ship that moves the way its nose points the place between two readings is known (surfTrack) */
 {const o=K7SHIP.own(),Y=o&&LP.ground&&LP.d&&surfYou(HERE.sys);if(Y&&Y.est&&Y.u&&g.body===LP.d.body){const R=Math.hypot(g.x,g.y,g.z);K7PLAN.feed({x:Y.u[0]*R,y:Y.u[1]*R,z:Y.u[2]*R,t:plNow(),pred:1})}}
 planShow()}
/* NAV's panels stand on their page or in MAIN (sc_slate_mini.py) */
const navCls=(c,on)=>window.K7MAP?K7MAP.cls(c,on):$('#page-nav').classList.toggle(c,on);
/* an area of a station on its first level, all of it on screen */
function planArea(n){const S=K7PLAN.S,b=S.B[n];if(!b)return;S.auto=S.follow=S.site=false;K7PLAN.setFloor({b,i:LP.d.first[n]});planFit(n)}
function planFit(n){const b=K7PLAN.S.B[n];if(!b)return;const f=K7PLAN.S.floor,p=b.F[f&&f.b===b?f.i:LP.d.first[n]].p;/* beside the floor keys */const W=$('#plV').clientWidth,k=W>200?78/W:0,A=K7PLAN.asp()||1,/* a name under the lowest door */u=W>200?Math.min(.2,44*A/W):0,w=Math.max(p[2]/(1-k),p[3]*A/(1-u))*1.06;LP.area=n;K7PLAN.cam({x:b.x+p[0]+p[2]/2-w*k/2,y:b.y+p[1]+p[3]/2+w/A*u/2,w},!LP.on||LP.fw!==W);LP.fw=W;LP.want=K7PLAN.S.want}
function planShow(){const can=!!(LP.at&&LP.d&&(LP.ground||LP.bare===LP.d)),own=can&&!LP.d.grid&&!LP.d.inn,slow=LP.slow.on&&!LP.no,on=!(window.K7MAP&&K7MAP.d3())&&holdSite(HOLD,can,LP.view==null?(slow||!own)&&!MAPF.manual:LP.view),b=$('#plTab'),was=LP.on,more=((((MODEL.log||{}).server)||{}).close||[]).length;if(!b)return;b.hidden=!can&&!more;if(!can&&more&&b.textContent!=='SITE')b.textContent='SITE';if(can){const t=LP.d.grid?'GRID':'SITE';if(b.textContent!==t)b.textContent=t;navCls('plgrid',!!LP.d.grid);navCls('plnopos',!!LP.d.inn);$('#plS').hidden=!LP.d.grid}else{navCls('plgrid',false);navCls('plnopos',false)}/* another map chosen in flight holds past the next sites, until you get out or tap SITE */if(foot||LP.view)LP.no=false;else if(own&&LP.view===false)LP.no=true;LP.on=window.PLON=on;b.classList.toggle('on',on);
 if(on)$$('.navmapp .mapmodes button:not(.hdk)').forEach(q=>{if(q!==b)q.classList.remove('on')});
 if(was===on)return;navCls('plon',on);$('#navPlan').hidden=!on;$('#plH').hidden=!on;$('.plnear').hidden=!on;
 if(on){K7PLAN.S.nk=0;if(LP.d.inn)planArea(LP.area||0);K7PLAN.view();requestAnimationFrame(planFrame)}else drawMap();planSay()}
function planKeys(){const S=K7PLAN.S,f=S.floor,b=f?f.b:LP.d.inn?S.B[LP.area||0]:S.you&&S.you.b,s=[LP.at.i,b&&b.t+b.x,f&&f.i,S.auto,S.site].join();if(s===LP.sig)return;LP.sig=s;LP.b=b;
 $('#plK').innerHTML=(b?b.F.map((q,i)=>`<button class="pkey ${f&&f.i===i?'on':''} ${plFl(q.n)[1].length>3?'tx':''}" data-plf="${i}" aria-label="${plFl(q.n)[0]}">${plFl(q.n)[1]}</button>`).reverse().join(''):'')+`<button class="pkey ${f?'':'on'}" data-plf="s" aria-label="Whole site">${LP.d.inn?'ALL':'OUT'}</button>`+(S.auto||LP.d.inn?'':'<button class="pkey" data-plf="a">AUTO</button>');
 $('#plC').innerHTML=`<circle r="20" fill="#0a0d0f" stroke="#39434c"/><g transform="rotate(${90-(LP.d.north||0)})"><path d="M0-15L6 5L0 1L-6 5z" fill="#f6f8fa"/></g>`;planSay()}
/* back to you, on your floor at once */
function planAuto(){const S=K7PLAN.S,y=S.you;S.auto=S.follow=true;S.site=false;if(y&&(!y.inside||y.floor!=null))K7PLAN.setFloor(y.inside?{b:y.b,i:y.floor}:null)}
function planFrame(){if(!LP.on)return;requestAnimationFrame(planFrame);/* small on MAIN: 25 pictures a second, else no more than 60 */{const n=performance.now();if(n-(planFrame.t||0)<(window.K7MAP&&K7MAP.small()?38:15))return;planFrame.t=n}const v=$('#plV');if(!v||!v.clientWidth)return;const S=K7PLAN.S,r=K7PLAN.tick(plNow());if(!r)return;if(window.K7STOPS)K7STOPS.plan(K7PLAN,r.you);planKeys();const y=r.you,f=S.floor,a=r.age,by=S.auto?'':', picked by hand';if(LP.d.inn)return planInn(f);
 const up=K7SHIP.title(),h=(up&&S.auto?`<b>${up}</b><span>${esc(LP.d.grid?LP.d.body:LP.d.name)}</span>`:LP.d.grid?`<b>GRID</b><span>${esc(LP.d.body)}</span>`:S.auto&&y&&y.inside&&y.floor==null?`<b>BETWEEN FLOORS</b><span>${plB(y.b)}</span>`:f?`<b>${plFl(f.b.F[f.i].n)[0]}</b><span>${plB(f.b)}${by}</span>`:`<b>${S.auto&&y?'OUTSIDE':'WHOLE SITE'}</b><span>${esc(LP.d.name)}${by}</span>`)+(K7PLAN.gone(a)?'<i class="old">NO POSITION</i>':a>8?`<i class="old">${K7PLAN.ageText(a)}</i>`:'<i>LIVE</i>');if(h!==LP.head){LP.head=h;$('#plH').innerHTML=h}
 $('#plF0').classList.toggle('on',S.follow);
 const n=r.near.map(q=>`<div class="nr"><svg viewBox="-15 -15 30 30"><g transform="rotate(${Math.round(q.a/5)*5+90})"><path d="M0-13L9 9L0 4L-9 9z" fill="${PL_C[q.k]}"/></g></svg><div><b>${q.n}</b><small>${q.up?`${Math.abs(q.up)} floor${Math.abs(q.up)>1?'s':''} ${q.up>0?'up':'down'}`:y.inside&&y.floor!=null&&q.k!=='t'?'This floor':PL_DIR[Math.round((((q.a+(LP.d.north||90))%360+360)%360)/45)%8]}</small></div><em>${Math.round(q.d)}<u>m</u></em></div>`).join('');if(n!==LP.nh){LP.nh=n;$('.plnear .rows').innerHTML=n;$('.plnear .ph').textContent='NEAREST TO YOU'}}
/* no position of yours: the areas stand where the nearest things are listed */
function planInn(f){/* the panel got another size: fits again, unless you moved the plan */if($('#plV').clientWidth!==LP.fw&&K7PLAN.S.want===LP.want)planFit(LP.area||0);const h=`<b>${f?plFl(f.b.F[f.i].n)[0]:'ALL AREAS'}</b><span>${f?plB(f.b)+', ':''}${esc(LP.d.name)}</span><i class="old">NO POSITION</i>`;if(h!==LP.head){LP.head=h;$('#plH').innerHTML=h}
 const n=LP.d.areas.map((q,i)=>`<button class="nr ${f&&K7PLAN.S.B[i]===f.b?'on':''}" data-pla="${i}"><b>${esc(q)}</b><em>${K7PLAN.S.B[i]?K7PLAN.S.B[i].F.length:0}<u>${K7PLAN.S.B[i]&&K7PLAN.S.B[i].F.length>1?'levels':'level'}</u></em></button>`).join('');if(n!==LP.nh){LP.nh=n;$('.plnear .rows').innerHTML=n;$('.plnear .ph').textContent='AREAS'}}
document.addEventListener('click',e=>{const a=e.target.closest('[data-pla]');if(a&&LP.d&&LP.d.inn){e.stopPropagation();planArea(+a.dataset.pla)}},true);
document.addEventListener('click',e=>{const t=e.target,b=t.closest('[data-plf]');if(!t.closest('.navmapp'))return;const S=K7PLAN.S;
 if(b){const v=b.dataset.plf;if(v==='a')planAuto();else if(v==='s'){S.auto=S.follow=false;S.site=true;K7PLAN.setFloor(null);const p=LP.d.p;K7PLAN.cam({x:0,y:0,w:Math.max(p[0],p[1]*K7PLAN.asp())*1.02})}else{const still=LP.d.inn&&(S.site||S.want===LP.want),n=LP.area||0;S.auto=S.site=false;K7PLAN.setFloor({b:LP.d.inn?S.B[n]:LP.b,i:+v});if(still)planFit(n)}return}
 if(t.closest('#plIn'))K7PLAN.zoom(1.6);else if(t.closest('#plOut'))K7PLAN.zoom(1/1.6);else if(t.closest('#plF0'))planAuto()});
/* SITE is a map of its own beside the three. Before their handler, which would take its name for one of them */
/* SITE: the site's map, tapped again the next one round you */
function planTab(){if(!LP.at||LP.at.grid||LP.pick){if(planNext())return}LP.view=true;planShow()}
/* one finger moves, two zoom. A finger that was taken away (a hold opened something) does nothing until it is put down again */
{const P=new Map();let d0=0,SH=null;const m=$('#navPlan');if(m){m.addEventListener('pointerdown',e=>{if(e.target.closest('.pkey'))return;SH=P.size?null:e.target.closest('[data-ship]')?[e.clientX,e.clientY]:null;P.set(e.pointerId,[e.clientX,e.clientY]);try{m.setPointerCapture(e.pointerId)}catch(_){}});
 m.addEventListener('pointermove',e=>{const p=P.get(e.pointerId);if(!p)return;const n=[e.clientX,e.clientY];if(P.size===1)K7PLAN.pan(n[0]-p[0],n[1]-p[1]);P.set(e.pointerId,n);if(P.size===2){const[a,b]=[...P.values()],d=Math.hypot(a[0]-b[0],a[1]-b[1]);if(d0)K7PLAN.zoom(d/d0);d0=d}});
 m.addEventListener('pointerup',e=>{if(SH&&P.has(e.pointerId)&&Math.hypot(e.clientX-SH[0],e.clientY-SH[1])<9)K7SHIP.open();SH=null});
 ['pointerup','pointercancel','lostpointercapture'].forEach(n=>m.addEventListener(n,e=>{P.delete(e.pointerId);d0=0}));m.addEventListener('wheel',e=>{e.preventDefault();K7PLAN.zoom(e.deltaY<0?1.2:1/1.2)},{passive:false})}}
setInterval(planPoll,250);
"""
