"""The Mission Plan and Places pages: styling and script, on top of sc_csr_steel.py and sc_csr_pages.py.
The data comes from sc_csr_placedata.py: /api/plan while the page is open, /api/places once per visit.

mapNew() draws a body, or the space of a system, on a canvas: drag, zoom, places joined into clusters at
the zoom where they would touch. Its colors are the --m- tokens below, nothing is colored in the script."""

import sc_bodies

PLACES_CSS = r"""
/* ==== the globe ==== */
.s-map{--m0:#7a8794;--m1:#4a545f;--m2:#252b32;--m3:#0a0c0f;--m-night:rgba(3,5,8,.82);--m-up:rgba(210,222,235,.035);--m-lo:rgba(0,0,0,.085);--m-grid:rgba(200,212,224,.17);--m-fine:rgba(200,212,224,.06);
  --m-r0:#dfe8f1;--m-r1:#5a646f;--m-r2:#1b2026;--m-shade:rgba(0,0,0,.9);--m-pt:#e6edf3;--m-halo:rgba(8,10,12,.92);--m-way:#f1f5f9;--m-way2:#6d7883;--m-pin:#e6ebf0;--m-ink:#0b0d10;--m-go:#5be69a;--m-next:#ffb84d;--m-sub:#bcc6d0;--m-tex:1.06;--m-night2:.2;--m-air:rgba(170,190,215,.5);--m-lens0:#39424b;--m-lens1:#101417;--m-ring:#46505b;--m-ring2:#2b323a;
  position:absolute;inset:0;display:block;touch-action:none;cursor:grab;outline-offset:-2px}
:root[data-theme="light"] .s-map{--m0:#fdfefe;--m1:#e6ebef;--m2:#c3ccd4;--m3:#93a0ad;--m-night:rgba(70,84,98,.34);--m-up:rgba(255,255,255,.16);--m-lo:rgba(40,54,68,.045);--m-grid:rgba(40,54,68,.2);--m-fine:rgba(40,54,68,.07);
  --m-r0:#fff;--m-r1:#8d99a5;--m-r2:#66727e;--m-shade:rgba(30,42,54,.4);--m-pt:#28313a;--m-halo:rgba(247,249,250,.94);--m-way:#1d252d;--m-way2:#8d99a5;--m-pin:#f7f9fa;--m-ink:#12171c;--m-sub:#414c57;--m-tex:1.18;--m-night2:.42;--m-air:rgba(235,242,250,.6);--m-lens0:#fbfcfd;--m-lens1:#c9d1d8;--m-ring:#98a5b1;--m-ring2:#b9c3cc}
.s-map:active{cursor:grabbing}.s-map.s-flat{cursor:default}.s-mapbox{position:relative;flex:1;min-height:9rem;min-width:0}
.s-mapbtn{position:absolute;right:0;top:0;display:flex;gap:.4rem}.s-mapbtn .s-btn{width:1.9rem;padding:0}
.s-sg{width:1.05rem;height:1.05rem;display:block;flex:none;color:var(--g1)}
/* ==== places ==== */
.s-places,.s-plan{height:100vh;min-height:44rem}
.s-plg{display:grid;grid-template-columns:21rem minmax(0,1fr) 20.5rem;grid-template-rows:minmax(0,1fr);gap:.9rem;flex:1;min-height:0}
.s-plq{padding:.8rem .9rem .9rem;flex:none}.s-plq .s-seg{margin-top:.5rem}.s-plq .s-seg>*{flex:1 1 0;justify-content:center;padding:0 .3rem;font-size:.9rem;min-width:0}.s-plq .s-seg>button{display:block;line-height:2rem;text-align:center;overflow:hidden;text-overflow:ellipsis}
.s-plq .s-seg>select{padding:0 1.4rem 0 .5rem;max-width:none;text-align:center;background-position:right .5rem center}
.s-typ{grid-template-columns:1.3rem minmax(0,1fr) 7rem 2.8rem;gap:.7rem;padding:.12rem .4rem;margin:0 -.4rem;width:calc(100% + .8rem);box-sizing:border-box;border-radius:.2rem;min-height:1.5rem}.s-typ .s-scale{height:.5rem}.s-typ.s-no{opacity:.45}
.s-typ[aria-pressed="true"]{background:var(--accent-dim)}
/* where the distances start: a second line when the head is full */
.s-hd.pl-far{height:auto;min-height:2.1rem;flex-wrap:wrap;gap:0 1rem;padding-block:.25rem;box-sizing:border-box}.s-hd.pl-far>*{max-width:100%}.s-hd.pl-far>span{white-space:normal}
.s-plist{overflow:hidden auto;flex:1;min-height:0;margin:-.2rem -.6rem -.3rem;padding:.2rem .6rem .3rem}
.s-pl{grid-template-columns:1.3rem minmax(0,1fr) auto;gap:.6rem;min-height:1.75rem;width:100%;box-sizing:border-box;padding:.1rem .4rem .1rem 0}.s-pl i{font-style:normal;color:var(--lb);font-size:.84rem;margin-left:.45rem}
.s-plon{display:grid;grid-template-columns:3.8rem minmax(0,1fr) auto;gap:.7rem;align-items:center;padding:.4rem .5rem;margin:0 0 .3rem;flex:none}.s-plon .s-slot{height:2.5rem}.s-plon small{display:block;font-size:.84rem;color:var(--lb)}
.s-leg{display:flex;justify-content:space-between;gap:.6rem;font-size:.86rem;padding-top:.5rem;color:var(--lb);white-space:nowrap}.s-leg.s-many{font-size:.76rem;gap:.35rem}.s-leg.s-many .s-sg{width:.85rem}.s-leg span{display:flex;gap:.35rem;align-items:center}
.s-pld{padding:.8rem;display:flex;flex-direction:column;min-height:0}.s-pld>.s-slot{height:11.5rem;flex:none}
.s-pld .none{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:flex-end;padding-bottom:1.1rem;font-size:.92rem}.s-pld .none small{color:var(--lb);font-size:.86rem}.s-pld .s-pic>svg{height:40%;margin-top:2.2rem}.s-pld .s-slot:has(.ok) .none{display:none}
.s-pld .cap{font-size:.84rem;color:var(--lb);margin:.4rem .2rem 0;height:1.1rem;visibility:hidden}.s-pld .s-slot:has(.ok)+.cap{visibility:visible}
.s-pld .in{padding:.4rem .3rem 0;display:flex;flex-direction:column;flex:1;min-height:0}.s-pld .nm{font-size:1.7rem;line-height:1.15;height:1.2em}.s-pld .s-facts{overflow:hidden auto;min-height:0;margin-top:.4rem}.s-pld .s-facts>div{padding:.33rem 0;min-height:1.22rem;font-size:.93rem}.s-pld .s-facts b{text-align:right;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.s-pld .s-facts>div>span{white-space:nowrap;flex:none}.s-pld .nm.s-long{font-size:1.28rem;line-height:1.6;height:1.6em;flex:none}
.s-pld .s-facts b:has(.mf){overflow:visible}.s-pld .s-facts .mf{margin:-.15rem 0;height:1.5rem;padding:0 .6rem;font-size:.82rem}
.s-pld .go{margin-top:auto;display:flex;flex-wrap:wrap;gap:.5rem;padding-top:.6rem;flex:none}.s-pld .go>*{flex:1 1 40%}.s-pld .go>.p,.s-pld .go>.er,.s-pld .go>.two{flex-basis:100%}.s-pld .go>.p{order:-1}.s-pld .go>.er{order:9}.s-pld .go .p{height:2.7rem}.s-pld .er{height:1.1rem;font-size:.84rem;color:var(--bad);text-align:center;overflow:hidden}
.s-lnk{all:unset;cursor:pointer;color:var(--lb);font-size:.82rem;text-decoration:underline;text-underline-offset:.15em;flex:none}.s-lnk:hover{color:var(--tx)}.s-lnk:focus-visible{outline:2px solid var(--tx);outline-offset:2px}
.s-pld .s-facts>.s-svc{display:block}.s-svc p{margin:.35rem 0 .1rem;display:flex;flex-wrap:wrap;gap:.3rem}.s-svc i{font-style:normal;padding:.12rem .5rem;border-radius:.25rem;background:var(--btn);box-shadow:var(--btns);font-size:.82rem;color:var(--tx)}
.s-pk{display:inline-block;width:1rem;height:1rem;flex:none;vertical-align:-.15em;fill:none;stroke:var(--accent-text);stroke-width:1.4;stroke-linejoin:round}.s-pl .s-n:has(.s-pk){display:inline-flex;align-items:center;gap:.5rem}.s-plon .s-cutoff .s-pk,.s-spot .s-cutoff .s-pk{display:inline-block}.s-plb{gap:.35rem}
.s-places #plHead{display:flex;gap:.9rem;align-items:center}.s-plk{margin-top:.55rem}.s-plk:empty{display:none}.s-plk>button{width:100%;height:1.9rem}.s-plk>button small{margin-left:auto}
.s-plg2{grid-template-columns:minmax(0,1fr) auto;gap:.6rem;width:100%;box-sizing:border-box;min-height:1.9rem;padding:.1rem .4rem}.s-plg2 i{font-style:normal;font-weight:var(--w-text);color:var(--lb);font-size:.86rem;margin-left:.5rem}.s-plg2.on{background:var(--l2)}
.s-plgo{position:absolute;right:.45rem;bottom:.45rem;z-index:1;padding:.2rem .55rem;border-radius:2px;background:var(--card);box-shadow:inset 0 0 0 1px var(--accent-hi);color:var(--tx);font-size:.84rem}.s-pld>button.s-slot{appearance:none;border:0;padding:0;font:inherit;color:inherit;width:100%;cursor:pointer}.s-pld>button.s-slot:hover{outline:1px solid var(--accent-hi)}.s-stop small .s-btn.s-plb{height:1.3rem;padding:0 .5rem;font-size:.8rem;gap:.35rem;flex:none}.s-plb .s-pk{width:.85rem;height:.85rem}
.s-pld .in .nm.s-long{white-space:normal;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;height:auto;line-height:1.25;margin:.1rem 0}
/* ==== mission plan ==== */
.s-plang{display:grid;grid-template-columns:minmax(0,2.2fr) minmax(0,1fr);grid-template-rows:minmax(0,1fr);gap:.9rem;flex:1;min-height:0}
.s-pltop{display:flex;align-items:center;gap:1.6rem;padding:.7rem 1rem .5rem;flex:none}.s-pltop .km{font-size:2.3rem;line-height:1;white-space:nowrap}.s-pltop .bt{margin-left:auto;display:flex;gap:.6rem}
.s-stop{grid-template-columns:1.9rem 4rem minmax(0,1.02fr) minmax(0,1fr) 3.9rem 4.7rem 2.6rem 3rem;gap:.6rem;padding:0;min-height:2.86rem}.s-stop .s-slot{height:2.4rem}.s-stop .nm{font-weight:var(--w-strong)}.s-stop small{display:flex;gap:.6rem;color:var(--lb);font-size:.86rem;line-height:1.25;white-space:nowrap;min-width:0}
.s-stop.h{color:var(--lb);font-size:.82rem;min-height:1.6rem;box-shadow:none!important;border:0!important;position:sticky;top:0;z-index:1;background:var(--panel)}.s-stop.h span{white-space:nowrap}.s-stop .mv{display:flex;gap:.3rem;align-items:center}.s-stop .mv .s-btn{width:1.8rem;padding:0}.s-ct{display:contents}
.s-stop .do{font-size:.88rem;line-height:1.3;min-width:0}.s-stop .do i{display:inline-block;width:3.2rem;font-style:normal;color:var(--lb)}.s-stop .do b{margin-right:.3rem;font-weight:var(--w-strong)}
.s-zone{display:flex;justify-content:space-between;align-items:center;height:1.62rem;margin:0 -1rem;padding:0 1rem;font-size:.9rem;background:var(--band);box-shadow:0 -1px 0 var(--cut),inset 0 1px 0 var(--hi)}.s-zone{gap:1rem;white-space:nowrap}.s-zone b{font-weight:var(--w-strong)}.s-zone span{color:var(--lb);overflow:hidden;text-overflow:ellipsis}
.s-stops2{overflow:hidden auto;padding:0 1rem .3rem;min-height:0;flex:1}.s-nop{flex:none;max-height:7.4rem;overflow:hidden auto;padding:.2rem 1rem;border-top:1px solid var(--rule)}
.s-wait{display:inline-flex;align-items:center;gap:.4rem;font-size:.82rem;white-space:nowrap;min-width:0}.s-wait svg{width:.75rem;height:.8rem;flex:none;fill:none;stroke:currentColor;stroke-width:1.5}
.s-look{display:flex;align-items:center;gap:1.2rem;padding:.5rem 1rem;flex:none}.s-lookat{background:var(--sel,var(--raise))}.s-look .bt{margin-left:auto;display:flex;gap:.5rem}
.s-op{grid-template-columns:8.6rem minmax(0,1fr) auto;gap:.8rem;padding:.3rem 0}
.s-way{--way-pin:#e6ebf0;--way-ink:#0b0d10;--way-go:#5be69a;width:100%;display:block}.s-way text{fill:var(--lb)}.s-way .t{fill:var(--tx)}
.s-none{display:flex;flex-direction:column;align-items:center;justify-content:center;gap:.7rem;flex:1;text-align:center}.s-none b{font-size:2rem;line-height:1.15}.s-ships0 .s-none{min-height:70vh}.s-none .bt{display:flex;gap:.6rem;margin-top:.5rem}
@media(max-width:900px){.s-places,.s-plan{height:auto}.s-plg,.s-plang{grid-template-columns:minmax(0,1fr);grid-template-rows:none}.s-plg .s-mapbox,.s-plang .s-mapbox{min-height:20rem}.s-plist{max-height:24rem}
  .s-stop{grid-template-columns:1.9rem minmax(0,1fr) 3.2rem;row-gap:0;padding:.35rem 0}.s-stop>.s-slot,.s-stop .s-hs{display:none}.s-stop .do{grid-column:2/4;grid-row:2}.s-stop.h .do{display:none}.s-op{grid-template-columns:minmax(0,1fr) auto}.s-op>:first-child{display:none}.s-pltop{flex-wrap:wrap;gap:.6rem 1rem}}
"""

PLACES_JS = sc_bodies.BODY_JS + r"""
// ==== mission plan and places ====
// the place list, loaded once. p rows: 0 name, 1 body or -1 and down for space, 2 type, 3-5 xyz in m, 6 area, 7 region, 8 has a name,
// 9 quantum travel, 10 arrival km, 11 picture 1 own 2 similar 3 made from the game files, 12 picture key or -1
let PLC=null, plcWait=null, PLN=null, plnAt=0;
const PR={N:0,B:1,T:2,X:3,A:6,G:7,NAMED:8,QT:9,ARR:10,PIC:11,KEY:12};
const PG=[['city','Cities','City'],['station','Stations','Station'],['outpost','Outposts','Outpost'],['facility','Facilities','Facility'],['security','Security','Security'],['outlaw','Outlaw','Outlaw'],['derelict','Derelicts','Derelict'],['cave','Caves','Cave'],['wreck','Wrecks','Wreck'],['space','Space Points','Space Point'],['other','Other','Other']];
const PSIGN={outpost:0,facility:1,city:5,station:8,security:2,outlaw:3,derelict:3,cave:4,wreck:4,space:6,other:7}, PRANK={city:0,station:.5,facility:1,outpost:2,security:3,outlaw:4,derelict:5,wreck:6,cave:7,space:8,other:9};
const SIGN_SVG=['<circle cx="8" cy="8" r="3.2" fill="currentColor"/>','<path d="M3.5 3.5h9v9h-9z" fill="currentColor"/>','<path d="M8 2l6 11H2z" fill="none" stroke="currentColor" stroke-width="1.8"/>','<path d="M3 3l10 10M13 3L3 13" stroke="currentColor" stroke-width="2"/>','<circle cx="8" cy="8" r="5" fill="none" stroke="currentColor" stroke-width="1.8"/>','<path d="M8 2l6 6-6 6-6-6z" fill="currentColor"/>','<path d="M3.5 3.5h9v9h-9z" fill="none" stroke="currentColor" stroke-width="1.8"/>','<circle cx="8" cy="8" r="2.5" fill="currentColor" opacity=".45"/>','<path d="M8 2l6 6-6 6-6-6z" fill="none" stroke="currentColor" stroke-width="1.8"/>'];
// a place in space worth its name from afar: a city, a gateway, a station with a name of its own
let landN=null; const landmark=i=>{ const p=plcP(i), g=pType(i); if(g[1]!=='city'&&g[1]!=='station'||g[0]==='Breaker Station') return false; if(!landN||landN.of!==PLC){ landN=new Map(); landN.of=PLC; PLC.p.forEach(q=>landN.set(q[0]+q[1],(landN.get(q[0]+q[1])||0)+1)); } return p[0]!=='Station'&&landN.get(p[0]+p[1])===1; };
// has CSR a site plan of a place? One sign for it in every list
const hasPlan=i=>!PIC_OFF&&(PLC.ds=PLC.ds||new Set(PLC.d||[])).has(i);
const planSvg=()=>'<svg class="s-pk" viewBox="0 0 16 16" role="img" aria-label="Site Plan"><title>Site Plan</title><path d="M8 2l6 3-6 3-6-3zM2 8l6 3 6-3M2 11l6 3 6-3"/></svg>', planTag=i=>hasPlan(i)?planSvg():'';
// the way to a plan from another page
const planBtn=i=>`<button type="button" class="s-btn s s-plb" data-siteat="${i}">${planSvg()}Site Plan</button>`;
// many places of a body are called alike: what tells them apart is where they are. from: the place a list goes out from
const plTwin=i=>{ if(!PLC.tw){ const n=PLC.tw=new Map(); PLC.p.forEach(p=>{ const k=p[0]+'|'+p[1]; n.set(k,(n.get(k)||0)+1); }); } return PLC.tw.get(plcP(i)[0]+'|'+plcP(i)[1])>1; };
// the kind of a place, nothing when its name says it already: a Bunker is a bunker
const plType=i=>{ const t=pType(i)[0]; return t.toLowerCase()===plcP(i)[0].toLowerCase()?'':t; };
const WINDS=['North','Northeast','East','Southeast','South','Southwest','West','Northwest'];
function plWind(a,b){ const s=Math.PI/180, A=llOf(pXyz(a)), L=llOf(pXyz(b)), d=(L[1]-A[1])*s, f=Math.atan2(Math.sin(d)*Math.cos(L[0]*s),Math.cos(A[0]*s)*Math.sin(L[0]*s)-Math.sin(A[0]*s)*Math.cos(L[0]*s)*Math.cos(d)); return WINDS[(Math.round(f/(Math.PI/4))+8)%8]; }
const PL_NEAR=new Map();
function plNear(i){ if(!PL_NEAR.has(i)){ const x=pXyz(i), b=plcP(i)[1]; let n='', m=1/0; PLC.p.forEach((p,j)=>{ if(j===i||p[1]!==b||!p[8]||plTwin(j)) return; const d=Math.hypot(p[3]-x[0],p[4]-x[1],p[5]-x[2]); if(d<m){ m=d; n=p[0]; } }); PL_NEAR.set(i,n); } return PL_NEAR.get(i); }
function plHint(i,from){ if(!plTwin(i)) return ''; if(!pBody(i)) return plNear(i)?'Near '+plNear(i):''; if(from!=null&&from!==i&&plcP(from)[1]===plcP(i)[1]) return plWind(from,i); const q=llOf(pXyz(i)); return [[q[0],'N','S'],[q[1],'E','W']].map(([v,a,b])=>`${Math.abs(v).toFixed(1)}\u00b0 ${v<0?b:a}`).join(', '); }
const signSvg=g=>`<svg class="s-sg" viewBox="0 0 16 16" aria-hidden="true">${SIGN_SVG[PSIGN[g]??7]}</svg>`;
const vDot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2], vUnit=v=>{ const l=Math.hypot(...v)||1; return v.map(x=>x/l); }, vX=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
const plcP=i=>PLC.p[i], pXyz=i=>PLC.p[i].slice(3,6), pType=i=>PLC.t[PLC.p[i][PR.T]], pBody=i=>PLC.p[i][PR.B]>=0?PLC.b[PLC.p[i][PR.B]]:null, pSys=i=>{ const b=PLC.p[i][PR.B]; return b>=0?PLC.b[b][1]:-1-b; };
const pFull=i=>PLC.f[i]||PLC.p[i][0], pWhere=i=>pBody(i)?pBody(i)[0]:'In Space', pArea=i=>PLC.a[PLC.p[i][PR.A]];
const deg=(v,a,b)=>`${Math.abs(v).toFixed(2)}\u00b0 ${v<0?b:a}`, llOf=x=>{ const r=Math.hypot(...x)||1; return [Math.asin(x[2]/r)*180/Math.PI,Math.atan2(x[1],x[0])*180/Math.PI]; };
const PIC_CAP={2:'Similar Place',3:'Made From the Game Files'};
const pPic=(i,o)=>{ const p=plcP(i), g=pType(i)[1]; return picHtml(p[PR.PIC]===3?'made':'place',p[PR.PIC]?(p[PR.KEY]>=0?PLC.k[p[PR.KEY]]:pFull(i)):'',Object.assign({sil:g==='outpost'?'outpost':g==='space'?'body':g==='other'?'unknown':'place'},o)); };
const pSlot=(i,o)=>`<span class="s-slot">${pPic(i,o)}</span>`;
// km between two places: over the ground on one body, straight through space else. A station in orbit adds its height. null: other system
// your own position, last known: {n name, b body or space, x, km(j) to a place}, null when nothing says where you are. A place in another system has no distance
function plMe(){ const s=PLN&&PLN.start; if(!s||!PLC) return null; const at=s.body?PLC.b.findIndex(b=>b[0]===s.body):-1-PLC.s.findIndex(q=>q[0]===s.sys); if(s.i==null&&!s.xyz) return null;
  return {n:s.i!=null?plcP(s.i)[0]:s.name,i:s.i,sys:pSysOf(at),km:j=>s.i!=null?pKm(s.i,j):pSys(j)!==pSysOf(at)?null:posKm(s.xyz,at>=0?PLC.b[at]:null,pXyz(j),pBody(j))}; }
function pKm(i,j){
  return i===j?0:pSys(i)!==pSys(j)?null:posKm(pXyz(i),pBody(i),pXyz(j),pBody(j));
}
function posKm(a,A,b,B){
  if(A&&A===B){ const ra=Math.hypot(...a),rb=Math.hypot(...b),c=vX(a,b),w=Math.atan2(Math.hypot(...c),vDot(a,b)),ha=Math.max(0,ra/1000-A[3]),hb=Math.max(0,rb/1000-A[3]); return w*A[3]+(Math.max(ha,hb)>20?Math.abs(ha-hb):0); }
  const at=(x,Q)=>Q?Q[5].map(v=>v*1e6):x.map(v=>v/1000), p=at(a,A), q=at(b,B); return Math.hypot(p[0]-q[0],p[1]-q[1],p[2]-q[2]);
}
const kmText=(d,unit)=>d==null?'\u2013':d>=1e5?`${(d/1e6).toFixed(d<1e7?2:1)} Gm`:(d<1000?d.toFixed(1):fmt(Math.round(d)))+(unit?' km':'');
function plcLoad(then){
  if(PLC){ then(); return; }
  (plcWait=plcWait||fetch('/api/places').then(r=>r.ok?r.json():Promise.reject()).then(d=>{ d.t.forEach(t=>{ if(t[1]==='city'&&/Station|Gateway/.test(t[0])) t[1]='station'; }); const H=new Set(d.d||[]); d.hay=d.p.map((p,i)=>[d.f[i]||p[0],p[0],d.t[p[2]][0],d.t[p[2]][0]==='Stronghold'?'fort':'',d.m[i]?d.e[d.m[i][0]]:'',d.a[p[6]],d.g[p[7]],p[1]>=0?d.b[p[1]][0]:'space',d.s[p[1]>=0?d.b[p[1]][1]:-1-p[1]][1],H.has(i)?'site plan':''].join(' ').toLowerCase().replace(/[\u2018\u2019]/g,"'")); PLC=d; }))
    .then(then).catch(()=>{ plcWait=null; const e=$('#plWait'); if(e) e.textContent='The Place List Did Not Load'; });
}
const waitBox=t=>`<div class="s-empty" id="plWait">${t}</div>`;
function plnLoad(force){
  if(document.hidden||(!force&&Date.now()-plnAt<4000)) return Promise.resolve(); plnAt=Date.now();
  return fetch('/api/plan',{cache:'no-store'}).then(r=>r.ok?r.json():null).then(d=>{ if(d) plnTake(d); }).catch(()=>{});
}
function plnTake(d){ if(JSON.stringify(d)===JSON.stringify(PLN)) return; PLN=d; if(section==='plan') planDraw(); else if(section==='places') placesPlan(); }
// one change, see sc_csr_placedata.act(). Returns the error text or ''
function plnDo(b){
  if(PLC) b.rev=PLC.rev;
  return fetch('/api/plan',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b)}).then(r=>r.json()).then(d=>{ if(d.ok){ plnTake(d.plan); return ''; } return d.error||'Not Saved'; }).catch(()=>'CSR Does Not Answer');
}
setInterval(()=>{ if(section==='plan'||section==='places') plnLoad(); },5000);

// ---- the globe. o: body (row of PLC.b) or sys (its space), ids() the places to show, sel() the chosen one, pick(i), you() {xyz}, route() {pts, first}, view kept by the caller
const maps=new Set();
new MutationObserver(()=>maps.forEach(m=>m.draw())).observe(document.documentElement,{attributes:true,attributeFilter:['data-theme']});
const remPx=()=>parseFloat(getComputedStyle(document.documentElement).fontSize)/16, calm=()=>matchMedia('(prefers-reduced-motion: reduce)').matches;
function canvasFit(cv){ const b=cv.parentNode, w=b.clientWidth, h=b.clientHeight, D=Math.min(2,Math.max(1.25,devicePixelRatio||1)); if(cv.width!==Math.round(w*D)||cv.height!==Math.round(h*D)){ cv.width=Math.round(w*D); cv.height=Math.round(h*D); } cv.style.width=w+'px'; cv.style.height=h+'px'; const g=cv.getContext('2d'); g.setTransform(D,0,0,D,0,0); g.clearRect(0,0,w,h); return [g,w,h]; }
function tokensOf(el){ const s=getComputedStyle(el), m={}; return k=>m[k]||(m[k]=s.getPropertyValue(k).trim()); }
const fontOf=(g,px,strong)=>{ const s=getComputedStyle(document.documentElement); g.font=`${s.getPropertyValue(strong?'--w-strong':'--w-text')} ${px}px ${getComputedStyle(document.body).fontFamily}`; };
function mapText(g,T,x,y,al,s,sub,px){ g.textAlign=al; g.textBaseline='alphabetic'; g.lineJoin='round'; g.lineWidth=px*.32; g.strokeStyle=T('--m-halo'); for(const [q,Y,c,b,z] of [[s,y,'--tx',1,px],[sub,y+px*1.12,'--m-sub',0,px*.92]]) if(q){ fontOf(g,z,b); g.strokeText(q,x,Y); g.fillStyle=T(c); g.fillText(q,x,Y); } }
function mapPin(g,T,x,y,s,r,c){ g.fillStyle=T('--cut'); g.beginPath(); g.arc(x,y,r+2,0,7); g.fill(); g.fillStyle=T(c); g.beginPath(); g.arc(x,y,r,0,7); g.fill(); g.fillStyle=T('--m-ink'); fontOf(g,r*1.25,1); g.textAlign='center'; g.textBaseline='middle'; g.fillText(s,x,y+r*.08); }
function mapSign(g,k,x,y,s){
  g.beginPath(); if(k===0||k===7){ g.arc(x,y,(k?1.5:2)*s,0,7); g.fill(); } else if(k===1) g.fillRect(x-2.5*s,y-2.5*s,5*s,5*s); else if(k===6) g.strokeRect(x-2.2*s,y-2.2*s,4.4*s,4.4*s);
  else if(k===2){ g.moveTo(x,y-3.8*s); g.lineTo(x+3.5*s,y+2.7*s); g.lineTo(x-3.5*s,y+2.7*s); g.closePath(); g.stroke(); } else if(k===3){ g.moveTo(x-2.7*s,y-2.7*s); g.lineTo(x+2.7*s,y+2.7*s); g.moveTo(x+2.7*s,y-2.7*s); g.lineTo(x-2.7*s,y+2.7*s); g.stroke(); }
  else if(k===5||k===8){ g.moveTo(x,y-4.2*s); g.lineTo(x+4.2*s,y); g.lineTo(x,y+4.2*s); g.lineTo(x-4.2*s,y); g.closePath(); k===5?g.fill():g.stroke(); } else { g.arc(x,y,2.7*s,0,7); g.stroke(); }
}
// places nearer than th join the first of them, the ranks decide who stays. The same at every turn of the globe
function mapJoin(ids,pos,th){
  const cell=new Map(), out=[], k=p=>p.map(v=>Math.floor(v/th));
  for(const i of ids){ const p=pos(i), c=k(p); let hit=null;
    for(let x=-1;x<2&&!hit;x++) for(let y=-1;y<2&&!hit;y++) for(let z=-1;z<2&&!hit;z++) for(const e of cell.get(`${c[0]+x},${c[1]+y},${c[2]+z}`)||[]) if(Math.hypot(e.p[0]-p[0],e.p[1]-p[1],e.p[2]-p[2])<th){ hit=e; break; }
    if(hit) hit.ids.push(i); else { const e={i,p,ids:[i]}, q=c.join(','); out.push(e); (cell.get(q)||cell.set(q,[]).get(q)).push(e); } }
  return out;
}
const ZMAX=128;
// the surface on the globe: one WebGL canvas for all maps, put under the lines and marks of the 2D one. null without WebGL
let bodyGl; // {cv,gl,p,u,pics}, null: can't be had
function bodyKit(){
  if(bodyGl!==undefined) return bodyGl; bodyGl=null; if(PIC_OFF) return null;
  const cv=document.createElement('canvas'), gl=cv.getContext('webgl2',{alpha:true,antialias:false,premultipliedAlpha:true}); if(!gl) return null;
  const p=gl.createProgram(), sh=(t,s)=>{ const x=gl.createShader(t); gl.shaderSource(x,s); gl.compileShader(x); gl.attachShader(p,x); };
  sh(gl.VERTEX_SHADER,`#version 300 es\nvoid main(){vec2 p=vec2(gl_VertexID==1?3.:-1.,gl_VertexID==2?3.:-1.);gl_Position=vec4(p,0.,1.);}`);
  sh(gl.FRAGMENT_SHADER,`#version 300 es\nprecision highp float;out vec4 o;uniform sampler2D uT;uniform vec3 uC,uR,uU,uK;uniform vec4 uAir;${BODY_GLSL}
void main(){vec2 q=(gl_FragCoord.xy-uC.xy)/uC.z;float r=dot(q,q),z=sqrt(max(0.,1.-r));vec3 n=vec3(q,z),s=bodyCalm(bodyAt(uT,normalize(uR*q.x+uU*q.y+cross(uR,uU)*z)));
float l=dot(n,normalize(vec3(-.52,.60,.61))),d=mix(uK.y,1.,smoothstep(-.18,.5,l)*(.62+.38*max(l,0.)))*uK.x,a=clamp((1.-sqrt(r))*uC.z+.5,0.,1.);
s=mix(s*d,uAir.rgb*(.25+.75*max(l,0.)),pow(1.-z,3.)*uAir.a);o=vec4(min(s,vec3(1.))*a,a);}`);
  gl.linkProgram(p); if(!gl.getProgramParameter(p,gl.LINK_STATUS)) return null; const u={}; for(const n of ['uT','uC','uR','uU','uK','uAir']) u[n]=gl.getUniformLocation(p,n);
  const pics=new BodyPics(gl,(n,s)=>picSrc('body',n,s),()=>maps.forEach(m=>m.cv.isConnected&&m.draw())); pics.still=e=>[...maps].some(m=>m.pic===e&&m.cv.isConnected);
  cv.addEventListener('webglcontextlost',()=>{ pics.end(); bodyGl=undefined; maps.forEach(m=>{ m.pic=null; if(m.cv.isConnected) m.draw(); }); },{once:true});
  return bodyGl={cv,gl,p,u,pics};
}
// the picture as a canvas of the map's size, or null. A: the view's axes, x y S: middle and radius in px, k: canvas pixels per px
function bodyPaint(e,W,H,k,A,x,y,S,T){
  const {cv,gl,p,u}=bodyGl; if(cv.width!==W||cv.height!==H){ cv.width=W; cv.height=H; } const c=T('--m-air').match(/[\d.]+/g).map(Number);
  gl.viewport(0,0,W,H); gl.clear(gl.COLOR_BUFFER_BIT); gl.useProgram(p); gl.bindTexture(gl.TEXTURE_2D,e.tex); gl.uniform3f(u.uC,x*k,H-y*k,S*k); gl.uniform3fv(u.uR,A.r); gl.uniform3fv(u.uU,A.u);
  gl.uniform3f(u.uK,+T('--m-tex'),+T('--m-night2'),0); gl.uniform4f(u.uAir,c[0]/255,c[1]/255,c[2]/255,c[3]); gl.drawArrays(gl.TRIANGLES,0,3); return cv;
}
function mapNew(box,o){
  const cv=document.createElement('canvas'); cv.className='s-map'; cv.tabIndex=0; cv.setAttribute('role','img'); box.prepend(cv);
  const V=o.view, D2=Math.PI/180; let hits=[], joined=new Map(), tw=0, R0=1, U=1, A, at0=0, had=0, fq=0;
  const m={cv,o,draw,go,zoom,reset(){ joined.clear(); draw(); },end(){ maps.delete(m); ro.disconnect(); cancelAnimationFrame(tw); }};
  const at3=x=>{ const u=unit(), r=Math.hypot(...x)/u, k=inBody()?Math.min(r,1.3)/r/u:1/u; return x.map(v=>v*k); };
  const inBody=()=>o.body!=null, unit=()=>inBody()?PLC.b[o.body][3]*1000:U;
  const pos=i=>at3(pXyz(i));
  function axes(){ const la=V.la*D2, lo=V.lo*D2, c=[Math.cos(la)*Math.cos(lo),Math.cos(la)*Math.sin(lo),Math.sin(la)], r=[-Math.sin(lo),Math.cos(lo),0]; return {c,r,u:vX(c,r)}; }
  function draw(){
    if(!cv.isConnected||!PLC) return; const [g,w,h]=canvasFit(cv), T=tokensOf(cv), z=remPx(), cx=w/2, cy=o.top?Math.min(h/2,w/2):h/2, B=inBody(); if(w<20||h<20) return;
    if(!B) U=PLC.p.reduce((a,p,i)=>p[1]===-1-o.sys?Math.max(a,Math.hypot(p[3],p[4])):a,1);
    R0=Math.max(20,Math.min(w,h)/2-17*z); const S=R0*V.z, C=B?[0,0,0]:V.t||[0,0,0]; A=axes(); m.S=S;
    const pr=(p,k=1)=>{ const q=[p[0]*k-C[0],p[1]*k-C[1],p[2]*k-C[2]]; return [cx+vDot(q,A.r)*S,cy-vDot(q,A.u)*S,vDot(p,A.c)*k]; }, shown=q=>!B||q[2]>.015||Math.hypot(q[0]-cx,q[1]-cy)>S*1.01, inside=q=>q[0]>-20&&q[1]>-20&&q[0]<w+20&&q[1]<h+20;
    // the surface: there at once when it was already loaded, else it fades in over the plain globe
    let tex=null, fade=0; if(B){ const b=PLC.b[o.body], K=b[6]&&b[6].length?bodyKit():null, now=performance.now(); m.pic=tex=K&&K.pics.get(b[0],b[6],S*cv.width/w); if(!tex){ at0=0; had=1; } else { if(!at0) at0=had&&!calm()?now:now-600; fade=Math.min(1,(now-at0)/500); if(fade<1&&!fq){ fq=1; requestAnimationFrame(()=>{ fq=0; draw(); }); } } }
    hits=[]; const names=[], belts=[], discs=[], far=!B&&!o.dots&&V.z<4; const path=(P,st,lw,lift)=>{ g.strokeStyle=st; g.lineWidth=lw; g.beginPath(); let on=0; P.forEach((p,j)=>{ const q=pr(p,lift?1+Math.sin(j/(P.length-1)*Math.PI)*lift:1); if(B&&q[2]<0){ on=0; return; } on?g.lineTo(q[0],q[1]):g.moveTo(q[0],q[1]); on=1; }); g.stroke(); };
    if(B){
      g.save(); g.shadowColor=T('--m-shade'); g.shadowBlur=S*.1; g.shadowOffsetY=S*.03; g.fillStyle=T('--m3'); g.beginPath(); g.arc(cx,cy,S,0,7); if(V.z<3) g.fill(); g.restore();
      g.save(); g.beginPath(); g.arc(cx,cy,S,0,7); g.clip(); const L=Math.min(S,Math.max(w,h)), gr=g.createRadialGradient(cx-L*.42,cy-L*.5,L*.04,cx-L*.12,cy-L*.12,L*1.12); [[0,'--m0'],[.32,'--m1'],[.66,'--m2'],[1,'--m3']].forEach(([a,c])=>gr.addColorStop(a,T(c))); g.fillStyle=gr; g.fillRect(0,0,w,h);
      if(fade<1){ let sd=7+o.body; const R=()=>(sd=(sd*16807)%2147483647)/2147483647; for(let i=0;i<420;i++){ const a=R()*2-1,b=R()*6.283,q=Math.sqrt(1-a*a),e=R()*R(),l=R()>.5,p=pr([q*Math.cos(b),q*Math.sin(b),a]),s=(.015+e*.1)*S; if(p[2]<.08||p[0]<-s||p[1]<-s||p[0]>w+s||p[1]>h+s) continue; g.save(); g.translate(p[0],p[1]); g.rotate(Math.atan2(p[1]-cy,p[0]-cx)); g.scale(p[2],1); g.fillStyle=T(l?'--m-up':'--m-lo'); g.beginPath(); g.arc(0,0,s,0,7); g.fill(); g.restore(); }
      const n2=g.createRadialGradient(cx-L*.35,cy-L*.42,L*.5,cx-L*.2,cy-L*.25,L*1.3); n2.addColorStop(0,'transparent'); n2.addColorStop(1,T('--m-night')); g.fillStyle=n2; g.fillRect(0,0,w,h); } g.restore();
      if(tex){ g.globalAlpha=fade; g.drawImage(bodyPaint(tex,cv.width,cv.height,cv.width/w,A,cx,cy,S,T),0,0,w,h); g.globalAlpha=1-.45*fade; }
      // degree lines, finer the closer you are, only the part in view
      const st=[30,15,10,5,2,1,.5].filter(v=>v*D2*S>=(v===30?0:46*z)).pop(), half=Math.min(90,Math.hypot(w,h)/2/S/D2*1.25), la0=Math.max(-90,V.la-half), la1=Math.min(90,V.la+half), cl=Math.cos(Math.min(89,Math.abs(V.la)+half)*D2), dl=Math.min(180,half/Math.max(.02,cl)), full=dl>=178, M=st>=15?30:st*5;
      for(let a=Math.ceil(la0/st)*st;a<=la1;a+=st){ if(Math.abs(a)>89) continue; const s=Math.sin(a*D2),q=Math.cos(a*D2),N=full?120:60; path([...Array(N+1)].map((_,i)=>{ const b=(full?i*360/N:V.lo-dl+i*2*dl/N)*D2; return [q*Math.cos(b),q*Math.sin(b),s]; }),T(Math.abs(a/M-Math.round(a/M))<1e-6?'--m-grid':'--m-fine'),1); }
      for(let k=full?0:Math.ceil((V.lo-dl)/st);k*st<(full?360:V.lo+dl);k++){ const b=k*st*D2,x=Math.cos(b),y=Math.sin(b); path([...Array(61)].map((_,i)=>{ const a=(la0+i*(la1-la0)/60)*D2; return [x*Math.cos(a),y*Math.cos(a),Math.sin(a)]; }),T(Math.abs(k*st/M-Math.round(k*st/M))<1e-6?'--m-grid':'--m-fine'),1); }
      g.globalAlpha=1; const rg=g.createLinearGradient(cx-S,cy-S,cx+S,cy+S); [[0,'--m-r0'],[.45,'--m-r1'],[1,'--m-r2']].forEach(([a,c])=>rg.addColorStop(a,T(c))); g.strokeStyle=rg; g.lineWidth=1.6; g.beginPath(); g.arc(cx,cy,S-.5,0,7); g.stroke();
      if(V.z<1.15) for(let i=0;i<72;i++){ const a=i*5*D2,big=i%6===0,r0=S+4*z,r1=S+(big?12:i%2?6:8)*z; g.strokeStyle=T(big?'--lb':'--ln'); g.lineWidth=big?1.4:1; g.beginPath(); g.moveTo(cx+r0*Math.sin(a),cy-r0*Math.cos(a)); g.lineTo(cx+r1*Math.sin(a),cy-r1*Math.cos(a)); g.stroke(); }
      if(o.ruler){ fontOf(g,11.5*z); g.fillStyle=T('--lb'); g.textAlign='center'; g.textBaseline='alphabetic'; const at=(la,lo)=>pr([Math.cos(la*D2)*Math.cos(lo*D2),Math.cos(la*D2)*Math.sin(lo*D2),Math.sin(la*D2)]), lo=Math.round(V.lo/30)*30-30;
        if(V.z<2.5){ for(const a of [-60,-30,0,30,60]){ const p=at(a,lo+12); if(p[2]>.25) g.fillText(a?`${Math.abs(a)}\u00b0 ${a<0?'S':'N'}`:'0\u00b0',p[0],p[1]-3*z); } for(let k=-3;k<4;k++){ const b=((lo+30+k*30+540)%360)-180, p=at(V.la>0?18:-18,b); if(p[2]>.25) g.fillText(`${Math.abs(b)}\u00b0${b&&b!==-180?b<0?' W':' E':''}`,p[0]+4*z,p[1]); } } }
    } else {
      // the ways of the planets, the star and the bodies
      drawSky(g,w,h,z,V,PLC.s[o.sys][0]); const O=PLC.b.filter(b=>b[1]===o.sys); for(const b of O) if(!b[2]){ const r=Math.hypot(b[5][0],b[5][1])*1e9/U; path([...Array(181)].map((_,i)=>[r*Math.cos(i*2*D2),r*Math.sin(i*2*D2),0]),T('--m-grid'),1); }
      for(const [s,r,n,c] of BELTS) if(s===PLC.s[o.sys][0]){ const k=r/U; drawBelt(g,w,h,z,k,c,V,S,C,pr,Math.abs(Math.sin(V.la*D2))); const f=(V.lo+35)*D2, q=pr([k*Math.cos(f),k*Math.sin(f),0]); if(inside(q)) belts.push([q[0],q[1],n]); }
      const s0=pr([0,0,0]); if(s0[0]>-w&&s0[0]<2*w&&s0[1]>-h&&s0[1]<2*h){ const r=(o.dots?5:7)*z*(1+Math.log2(V.z)*.5); drawStar(g,s0[0],s0[1],r,PLC.s[o.sys][0]); names.push([s0[0],s0[1],PLC.s[o.sys][1],r/z+7]); }
      for(const b of O){ const p=pr(b[5].map(v=>v*1e9/U)); if(!inside(p)||(b[2]&&V.z<24)) continue; const r=Math.max((b[2]?6:o.dots?6:12)*z*(1+Math.min(1,Math.log2(V.z)*.16)),b[3]*1000/U*S), K=b[6]&&b[6].length&&r<4*w?bodyKit():null, e=K&&K.pics.get(b[0],b[6].slice(0,1),r*2); if(e){ const D=Math.min(1600,Math.ceil(r*2*cv.width/w)+4), f=D/2/(r+2); m.pic=e; g.drawImage(bodyPaint(e,D,D,f,A,r+2,r+2,r,T),p[0]-r-2,p[1]-r-2,2*r+4,2*r+4); } else { const q=g.createRadialGradient(p[0]-r*.4,p[1]-r*.5,0,p[0],p[1],r*1.1); [[0,'--m0'],[.5,'--m2'],[1,'--m3']].forEach(([x,c])=>q.addColorStop(x,T(c))); g.fillStyle=q; g.beginPath(); g.arc(p[0],p[1],r,0,7); g.fill(); } discs.push([p[0],p[1],r+3*z]); hits.push([p[0],p[1],{ids:[],body:PLC.b.indexOf(b),p:b[5].map(v=>v*1e9/U),r}]); names.push([p[0],p[1],b[0],r/z+9]); }
    }
    // places: joined where they would touch, labels only where there is room
    const sel=o.sel?o.sel():null, lv=Math.round(Math.log2(V.z)*2)/2, key=lv+'|'+Math.round(R0/8)+(far?'f':''); let J=joined.get(key); if(!J){ const ids=o.ids().slice().sort((a,b)=>PRANK[pType(a)[1]]-PRANK[pType(b)[1]]||plcP(b)[8]-plcP(a)[8]||a-b); const th=(o.dots||far?5:19)*z/(R0*2**lv), own=B||o.dots?[]:ids.filter(landmark); J=mapJoin(own.length?ids.filter(i=>!landmark(i)):ids,pos,th).concat(own.map(i=>({i,p:pos(i),ids:[i]}))); joined.set(key,J); }
    const taken=[], free=(x,y,a,b)=>!taken.some(t=>x<t[2]&&a>t[0]&&y<t[3]&&b>t[1]), pins=o.route?o.route().pts:[], P=pins.map(q=>pr(q.p)), label=(x,y,s,sub,px,must,gap=9)=>{ fontOf(g,px,1); const tw=g.measureText(s).width; fontOf(g,px*.92); const W=Math.max(tw,sub?g.measureText(sub).width:0), H=sub?px*2.1:px; const at=(left,v)=>left?x-(v?-4*z:gap*z)-W:x+(v?-4*z:gap*z), S=(x>w*.62?[[1,0],[0,0]]:[[0,0],[1,0]]).concat(gap>=16?[[0,-1],[1,-1],[0,1],[1,1]]:[]), sides=must?[S.find(q=>at(...q)>=2&&at(...q)+W<=w-2)||S[0]]:S;      // the chosen place always has its name, on the side where it fits
      for(const [left,v] of sides){ const dy=v*px*1.25, a=must?Math.max(2,Math.min(at(left,v),w-2-W)):at(left,v), t=y-px*.8+dy; if(!must&&(a<2||a+W>w-2||t<0||t+H>h)) continue; if(!must&&!free(a,t,a+W,t+H)) continue; taken.push([a-3,t-2,a+W+3,t+H+3]); mapText(g,T,left?a+W:a,y+px*.32+dy,left?'right':'left',s,sub,px); return true; } return false; };
    const onMap=sel!=null&&(B?plcP(sel)[1]===o.body:plcP(sel)[1]===-1-o.sys), S0=onMap&&pr(pos(sel)); if(S0) taken.push([S0[0]-14*z,S0[1]-14*z,S0[0]+14*z,S0[1]+14*z]);
    const dots=[]; for(const e of J){ const q=pr(e.p); if(!shown(q)||!inside(q)||!B&&V.z<24&&discs.some(d=>Math.hypot(d[0]-q[0],d[1]-q[1])<d[2])) continue; const has=sel!=null&&e.ids.includes(sel); if(has&&!o.dots&&e.ids.length===1) continue; if(S0&&!o.dots&&Math.hypot(q[0]-S0[0],q[1]-S0[1])<13*z){ hits.push([q[0],q[1],e]); continue; } g.globalAlpha=B?Math.max(.3,Math.min(1,.35+.65*Math.abs(q[2]))):.9; g.fillStyle=g.strokeStyle=T('--m-pt'); g.lineWidth=1.3*z;
      if(o.dots||far&&!landmark(e.i)){ if(tex){ g.fillStyle=T('--m-halo'); g.beginPath(); g.arc(q[0],q[1],2.4*z,0,7); g.fill(); g.fillStyle=T('--m-pt'); } g.beginPath(); g.arc(q[0],q[1],(far?Math.min(3,1.4+e.ids.length*.12):1.5)*z,0,7); g.fill(); hits.push([q[0],q[1],e]); }
      else if(e.ids.length>1){ const n=e.ids.length, r=(n>99?10.5:n>9?8.5:7)*z; if(B&&q[2]<.4&&hits.some(k=>k[2].ids.length>1&&Math.hypot(k[0]-q[0],k[1]-q[1])<14*z)){ g.beginPath(); g.arc(q[0],q[1],1.6*z,0,7); g.fill(); g.globalAlpha=1; continue; } g.fillStyle=T('--m-ring2'); g.beginPath(); g.arc(q[0],q[1],r,0,7); g.fill(); g.strokeStyle=T('--m-pt'); g.lineWidth=1; g.stroke(); g.fillStyle=T('--m-pt'); fontOf(g,10*z,1); g.textAlign='center'; g.textBaseline='middle'; g.fillText(n,q[0],q[1]+.5*z); hits.push([q[0],q[1],e]); taken.push([q[0]-r,q[1]-r,q[0]+r,q[1]+r]); }
      else { if(tex){ g.fillStyle=g.strokeStyle=T('--m-halo'); g.lineWidth=3.6*z; mapSign(g,PSIGN[pType(e.i)[1]]??7,q[0],q[1],z*1.55); g.fillStyle=g.strokeStyle=T('--m-pt'); g.lineWidth=1.3*z; } mapSign(g,PSIGN[pType(e.i)[1]]??7,q[0],q[1],z*1.1); hits.push([q[0],q[1],e]); taken.push([q[0]-4*z,q[1]-4*z,q[0]+4*z,q[1]+4*z]); if(plcP(e.i)[8]&&!has) dots.push([q,e]); }
      g.globalAlpha=1; }
    const mark=(xyz,c,r)=>{ const q=pr(xyz); if(!shown(q)) return null; g.strokeStyle=T('--cut'); g.lineWidth=5*z; g.beginPath(); g.arc(q[0],q[1],r*z,0,7); g.stroke(); g.strokeStyle=T(c); g.lineWidth=2.5*z; g.stroke(); g.fillStyle=T(c); g.beginPath(); g.arc(q[0],q[1],r*.4*z,0,7); g.fill(); return q; }, you=o.you&&o.you(), yq=you&&mark(you.xyz.map(v=>v/unit()),'--ok',7);
    const sq=onMap&&mark(pos(sel),'--warn',12); if(sq) label(sq[0],sq[1],plcP(sel)[0],B?llOf(pXyz(sel)).map((v,i)=>deg(v,...(i?['E','W']:['N','S']))).join(', '):'',15*z,1,18);
    if(o.spots) spotMarks(o.spots());
    if(yq) label(yq[0],yq[1],you.label,'',13*z,0,16);
    for(const [x,y,s] of belts) label(x,y,s,'',12*z,0,16);
    for(const [x,y,s,gap] of names) label(x,y,s,'',12*z,0,Math.max(16,gap));
    // the way between the stops
    for(let i=0;i+1<pins.length;i++){ const a=vUnit(pins[i].p),b=vUnit(pins[i+1].p); if(!B){ path([pins[i].p,pins[i+1].p],T('--m-way'),2.2*z); continue; } const t=Math.acos(Math.max(-1,Math.min(1,vDot(a,b)))); if(t<1e-5) continue; const Q=[...Array(61)].map((_,j)=>vUnit(a.map((v,k)=>v*Math.sin((1-j/60)*t)+b[k]*Math.sin(j/60*t)))); g.lineCap='round'; path(Q,T('--m-shade'),5*z); const up=Math.min(.06,t*.1); path(Q,T('--m-way2'),4*z,up); path(Q,T('--m-way'),2.6*z,up); }
    P.map((q,i)=>i).reverse().forEach(i=>{ const q=P[i], s=pins[i]; if(!shown(q)) return; mapPin(g,T,q[0],q[1],s.s,(s.c==='--m-next'?11.5:10.5)*z,s.c); taken.push([q[0]-12*z,q[1]-12*z,q[0]+12*z,q[1]+12*z]); if(s.i!=null) hits.push([q[0],q[1],{i:s.i,ids:[s.i],p:s.p}]); });
    P.forEach((q,i)=>{ if(shown(q)&&inside(q)&&!P.some((p,j)=>j<i&&pins[j].s!=='S'&&shown(p)&&Math.hypot(p[0]-q[0],p[1]-q[1])<20*z)) label(q[0],q[1],pins[i].n,'',13.5*z,0,16); });
    if(!o.dots){ const most=V.z<1.9?0:26; let k=0; dots.sort((a,b)=>PRANK[pType(a[1].i)[1]]-PRANK[pType(b[1].i)[1]]); for(const [q,e] of dots){ const city=B?PRANK[pType(e.i)[1]]<1:landmark(e.i); if(k>=most&&!city) break; if(B&&q[2]<.25) continue; if(label(q[0],q[1],plcP(e.i)[0],'',12*z,0)) k++; } }
    function spotMarks(L){
      const M=[]; for(const s of L){ const q=pr(at3(s.q.x)); if(!shown(q)||!inside(q)) continue; const h=M.find(m=>Math.hypot(m.q[0]-q[0],m.q[1]-q[1])<19*z); if(h){ h.L.push(s); continue; } M.push({s,q,L:[s]}); }
      const ring=s=>{ if(!s.q.r||!B||s.q.r/PLC.b[o.body][3]*S<13*z) return; const c=vUnit(s.q.x), a=vUnit(Math.abs(c[2])<.9?vX(c,[0,0,1]):vX(c,[1,0,0])), b=vX(c,a), t=s.q.r/PLC.b[o.body][3]; g.setLineDash([5*z,5*z]); path([...Array(49)].map((_,i)=>{ const f=i*7.5*D2; return c.map((v,k)=>v*Math.cos(t)+(a[k]*Math.cos(f)+b[k]*Math.sin(f))*Math.sin(t)); }),T(s.on?'--warn':'--m-pin'),1.6*z); g.setLineDash([]); };
      M.forEach(m=>ring(m.s)); M.slice().reverse().forEach(({s,q,L})=>{ const r=(s.on?12:10)*z; g.fillStyle=T('--cut'); g.beginPath(); g.arc(q[0],q[1],r+2*z,0,7); g.fill(); g.fillStyle=T(s.on?'--warn':'--m-pin'); g.beginPath(); g.arc(q[0],q[1],r,0,7); g.fill(); g.save(); const k=r*2/33; g.translate(q[0]-12*k,q[1]-(s.q.k==='s'?12:12)*k); g.scale(k,k); g.fillStyle=T('--m-ink'); g.fill(new Path2D(SPOT_P[s.q.k])); if(s.q.k==='d'){ g.fillStyle=T(s.on?'--warn':'--m-pin'); for(const x of [9,15]){ g.beginPath(); g.arc(x,12,1.9,0,7); g.fill(); } } g.restore(); taken.push([q[0]-r,q[1]-r,q[0]+r,q[1]+r]); hits.push([q[0],q[1],{spots:L,p:at3(s.q.x)}]); });
      for(const {s,q,L} of M) label(q[0],q[1],plainName(s.q.n),L.length>1?`+${L.length-1} More`:'',(s.on?14:12.5)*z,s.on,17); }
    if(o.lens) lens(g,T,w,h,z,P,pins,pr);
    cv.setAttribute('aria-label',`${B?PLC.b[o.body][0]:PLC.s[o.sys][1]}, ${fmt(o.ids().length)} Places`);
  }
  // two stops that touch on the globe, larger in the corner
  function lens(g,T,w,h,z,P,pins,pr){
    let hit=null; for(let i=1;i<P.length&&!hit;i++) for(let j=0;j<i&&!hit;j++) if(P[i][2]>.1&&P[j][2]>.1){ const d=Math.hypot(P[i][0]-P[j][0],P[i][1]-P[j][1]); if(d<20*z&&d>.4) hit=[i,j,d]; }
    if(!hit) return; const r=Math.min(w*.2,84*z), x=w-r-4*z, y=h-r-4*z, [i,j,d]=hit, c=[(P[i][0]+P[j][0])/2,(P[i][1]+P[j][1])/2], k=Math.min(46*z/d,400), a=Math.atan2(y-c[1],x-c[0]), M=q=>[x+(q[0]-c[0])*k,y+(q[1]-c[1])*k]; if(Math.hypot(x-c[0],y-c[1])<r+18*z) return;
    g.strokeStyle=T('--ac'); g.lineWidth=1.3; g.beginPath(); g.arc(c[0],c[1],17*z,0,7); g.moveTo(c[0]+17*z*Math.cos(a),c[1]+17*z*Math.sin(a)); g.lineTo(x-r*Math.cos(a),y-r*Math.sin(a)); g.stroke();
    g.save(); g.shadowColor=T('--m-shade'); g.shadowBlur=14*z; g.shadowOffsetY=6*z; const q=g.createRadialGradient(x-r*.4,y-r*.5,0,x,y,r*1.1); q.addColorStop(0,T('--m-lens0')); q.addColorStop(1,T('--m-lens1')); g.fillStyle=q; g.beginPath(); g.arc(x,y,r,0,7); g.fill(); g.restore();
    g.save(); g.beginPath(); g.arc(x,y,r,0,7); g.clip(); g.fillStyle=T('--g3'); for(const e of o.ids()){ const s=M(pr(pos(e))); if(Math.hypot(s[0]-x,s[1]-y)<r) g.fillRect(s[0]-2*z,s[1]-2*z,4*z,4*z); }
    g.strokeStyle=T('--m-way'); g.lineWidth=3*z; g.beginPath(); P.forEach((p,n)=>{ const s=M(p); n?g.lineTo(s[0],s[1]):g.moveTo(s[0],s[1]); }); g.stroke(); P.map((p,n)=>n).reverse().forEach(n=>{ const s=M(P[n]); if(P[n][2]>.1&&Math.hypot(s[0]-x,s[1]-y)<r) mapPin(g,T,s[0],s[1],pins[n].s,10.5*z,pins[n].c); });
    const km=PLC.b[o.body][3]/m.S/k, step=[.1,.2,.5,1,2,5,10,20,50,100].filter(v=>v/km<r*.8).pop()||.1, L=step/km; g.strokeStyle=T('--tx'); g.lineWidth=1.4; g.beginPath(); g.moveTo(x-L/2,y+r*.72-4*z); g.lineTo(x-L/2,y+r*.72); g.lineTo(x+L/2,y+r*.72); g.lineTo(x+L/2,y+r*.72-4*z); g.stroke(); mapText(g,T,x,y+r*.72-6*z,'center',`${step} km`,'',12*z); g.restore();
    g.strokeStyle=T('--ac'); g.lineWidth=1.6; g.beginPath(); g.arc(x,y,r,0,7); g.stroke();
  }
  function go(to,ms=260){ cancelAnimationFrame(tw); const a={...V,t:V.t||[0,0,0]}, dl=((to.lo??a.lo)-a.lo+540)%360-180, t0=performance.now(), end=Object.assign({},to); if(calm()||!ms){ Object.assign(V,end); draw(); return; }
    const step=n=>{ const f=Math.min(1,(n-t0)/ms), e=f*(2-f); V.la=a.la+((to.la??a.la)-a.la)*e; V.lo=a.lo+dl*e; V.z=a.z*((to.z??a.z)/a.z)**e; if(to.t) V.t=a.t.map((v,i)=>v+(to.t[i]-v)*e); draw(); if(f<1) tw=requestAnimationFrame(step); else V.lo=((V.lo+540)%360)-180; }; tw=requestAnimationFrame(step); }
  function zoom(f,at){ const zz=Math.max(1,Math.min(o.body!=null?ZMAX:4096,V.z*f)), to={z:zz}; if(at&&zz!==V.z){ if(o.body!=null) [to.la,to.lo]=llOf(at); else to.t=at; } go(to); }
  m.seeXyz=x=>{ if(o.body!=null){ const [la,lo]=llOf(x); return {la:Math.max(-88,Math.min(88,la)),lo}; } return {t:at3(x)}; }; m.see=i=>m.seeXyz(pXyz(i));
  const near=(e,d)=>{ const r=cv.getBoundingClientRect(), x=e.clientX-r.left, y=e.clientY-r.top; let b=null; for(const h of hits){ const q=Math.hypot(h[0]-x,h[1]-y); if(q<(b?b[0]:d*remPx())) b=[q,h[2]]; } return b&&b[1]; };
  let dr=null; cv.onpointerdown=e=>{ if(e.button) return; dr=[e.clientX,e.clientY,0]; cv.setPointerCapture(e.pointerId); cancelAnimationFrame(tw); };
  cv.onpointermove=e=>{ if(!dr){ const h=near(e,13); cv.style.cursor=h?'pointer':''; cv.title=h?h.body!=null?PLC.b[h.body][0]:h.spots?plainName(h.spots[0].q.n):(h.ids.length>1?plural(h.ids.length,'Place'):plcP(h.i)[0]):''; return; }
    const dx=e.clientX-dr[0], dy=e.clientY-dr[1]; dr[2]+=Math.abs(dx)+Math.abs(dy); dr[0]=e.clientX; dr[1]=e.clientY; if(dr[2]<4) return; const k=o.body!=null?1/m.S/D2:.35; V.lo=((V.lo-dx*k/(o.body!=null?Math.max(.15,Math.cos(V.la*D2)):1)+540)%360)-180; V.la=Math.max(-88,Math.min(88,V.la+dy*k)); draw(); };
  cv.onpointerup=e=>{ const c=dr&&dr[2]<4; dr=null; if(!c) return; const h=near(e,13); if(!h) return; if(h.spots){ const c=h.spots, max=o.body!=null?ZMAX:4096; if(c.length===1||V.z>=max*.99) yoursPick(c[(c.findIndex(s=>s.on)+1)%c.length].q.id); else zoom(2.6,h.p); return; } if(h.body!=null){ o.open?o.open(h.body):zoom(2.6,h.p); return; } if(h.ids.length===1){ o.pick&&o.pick(h.i); return; }
    const mid=vUnitMean(h.ids.map(pos)), max=o.body!=null?ZMAX:4096; if(V.z>=max*.99) o.pick&&o.pick(h.ids[(h.ids.indexOf(o.sel?o.sel():-1)+1)%h.ids.length]); else zoom(2.6,mid); };
  cv.onpointercancel=()=>{ dr=null; };
  cv.addEventListener('wheel',e=>{ e.preventDefault(); const f=Math.exp(-Math.max(-120,Math.min(120,e.deltaY))*.003); V.z=Math.max(1,Math.min(o.body!=null?ZMAX:4096,V.z*f)); draw(); },{passive:false});
  cv.onkeydown=e=>{ const s=12/V.z, k={ArrowLeft:[0,-s],ArrowRight:[0,s],ArrowUp:[s,0],ArrowDown:[-s,0]}[e.key]; if(k){ V.la=Math.max(-88,Math.min(88,V.la+k[0])); V.lo+=k[1]; draw(); } else if(e.key==='+'||e.key==='=') zoom(1.6); else if(e.key==='-') zoom(1/1.6); else return; e.preventDefault(); e.stopPropagation(); };
  const ro=new ResizeObserver(()=>draw()); ro.observe(box); maps.forEach(x=>{ if(!x.cv.isConnected) x.end(); }); maps.add(m); return m;
}
const vUnitMean=L=>L.reduce((a,p)=>a.map((v,i)=>v+p[i]/L.length),[0,0,0]);

// ==== places ====
const PL={i:null,q:'',sys:null,body:null,at:null,grp:new Set(),from:null,pick:null,view:{la:0,lo:0,z:1},map:null,err:'',by:'type',sv:null,pl:'',back:''};
const seenOf=i=>(csrOf().seen||{})[i];
function placesFirst(){          // where you were last, else where you were most
  if(PLN&&PLN.start&&PLN.start.i!=null) return PLN.start.i;
  const s=Object.entries(csrOf().seen||{}).sort((a,b)=>b[1][0]-a[1][0])[0]; if(s) return +s[0];
  return Math.max(0,PLC.p.findIndex(p=>p[0]==='New Babbage'));
}
// back: the page a place was opened from, the way back leads there
const plFrom=()=>{ if(section!=='places') PL.back=section; };
function openPlace(i){ plFrom(); SITE.i=null; Object.assign(PL,{mine:false,i,q:'',pl:'',grp:new Set(),err:''}); PL.at=null; gotoSec('places'); }
function secPlaces(){
  if(SITE.i!=null&&PLC){ siteDraw(); return; }
  if(!PLC||!PLN){ $('#content').innerHTML=`<div class="s-page s-places">${headBox('Places')}${waitBox('Loading')}</div>`; Promise.resolve(PLN||plnLoad(true)).then(()=>plcLoad(()=>{ if(!PLN) PLN={stops:[],other:[],open:[],start:null}; if(section==='places') secPlaces(); })); return; }
  if(PL.pick) PL.mine=false; if(PL.i==null||!plcP(PL.i)) PL.i=placesFirst(); if(PL.map){ PL.map.end(); PL.map=null; }
  $('#content').innerHTML=`<div class="s-page s-places">${pageHead({back:PL.pick?backLink('Mission Plan','data-plx'):fsBack()?fsBack():PL.back&&SECTIONS[PL.back]?backLink(backName(PL.back),'data-plback'):'',h:PL.pick?'Set Place':'Places',find:findBox('plQ','Search in Places',PL.q),st:'<span id="plHead"></span>'})}<div class="s-plg"><div class="s-col">
    <div class="s-plate s-plq"><div class="s-seg" id="plSys" role="group" aria-label="System"></div><div class="s-seg" id="plBody" role="group" aria-label="Body"></div><div class="s-plk" id="plPlan"></div></div>
    <section class="s-sec"><div class="s-hd s-plshow"><h2>Show</h2><div class="s-seg s" role="group" aria-label="Show">${[['Type','type'],['Service','svc'],['Your Spots','mine']].slice(0,PL.pick?2:3).map(([t,v])=>{ const on=(PL.mine?'mine':PL.by)===v; return `<button type="button" data-plm="${v}" class="${on?'on':''}" aria-pressed="${on}">${t}</button>`; }).join('')}</div></div><div class="s-bd" id="plTyp"></div></section>
    <section class="s-sec s-fill"><div class="s-hd"><h2 id="plLt" class="s-cutoff"></h2><span id="plLu">km</span></div><div class="s-bd"><div id="plSel"></div><div class="s-plist" id="plList"></div></div></section></div>
    <div class="s-col"><section class="s-sec" style="flex:1.9"><div class="s-hd"><h2 id="plGt"></h2><span id="plGr"></span></div><div class="s-bd"><div class="s-mapbox" id="plMap"><div class="s-mapbtn"><button type="button" class="s-btn s" data-plz="0.625" aria-label="Zoom Out">\u2212</button><button type="button" class="s-btn s" data-plz="1.6" aria-label="Zoom In">+</button></div></div><div class="s-leg" id="plLeg"></div></div></section>
    <section class="s-sec" style="flex:1"><div class="s-hd"><h2>Around It</h2><span id="plAu">km</span></div><div class="s-bd"><div class="s-mapbox"><canvas class="s-map s-flat" id="plAround" role="img" aria-label="Places Around It"></canvas></div></div></section></div>
    <div class="s-plate s-pld" id="plDet"></div></div></div>`;
  $('#plQ').oninput=e=>{ if(PL.mine){ PL.q=e.target.value; PY.max=200; yoursList(); return; } const was=!!PL.q.trim(); PL.q=e.target.value; if(!was&&PL.q.trim()) PL.sys=PL.body=null; if(!PL.q.trim()) placesAt(PL.i); placesShown(); placesList(); if(PL.map) PL.map.reset(); };
  $('#plQ').onkeydown=e=>{ if(e.key==='Enter'){ const i=PL.q.trim()&&!PL.mine?placesEnter():null; if(i!=null) placesPick(i); const s=PL.mine&&$('#plList [data-spot]'); if(s) yoursPick(s.dataset.spot); } };
  new ResizeObserver((q,ro)=>{ if(!$('#plAround')) ro.disconnect(); else placesAround(); }).observe($('#plAround').parentNode); $('#plAround').onclick=e=>{ const r=e.target.getBoundingClientRect(), h=(PL.dots||[]).map(d=>[Math.hypot(d[0]-e.clientX+r.left,d[1]-e.clientY+r.top),d[2]]).sort((a,b)=>a[0]-b[0])[0]; if(h&&h[0]<12*remPx()&&!PL.mine) placesPick(h[1]); };
  if(PL.mine){ PL.at=null; yoursDraw(); spotLoad(); return; }
  placesAt(PL.i,true); placesList(); placesDetail();
}
// the body or the space on the globe, and the place in its middle
function placesAt(i,first){ placesShow(plcP(i)[1],i,first); }
function placesShow(b,i,first){
  const was=PL.at; PL.at=b; if(!PL.map||was!==b||first){ if(PL.map) PL.map.end(); PL.map=null; const box=$('#plMap'); $$1('#plMap canvas').forEach(c=>c.remove()); Object.assign(PL.view,{z:1,la:b>=0?12:62,lo:b>=0?0:-90,t:null});
    PL.map=mapNew(box,{body:b>=0?b:null,sys:b>=0?null:-1-b,view:PL.view,ids:()=>PL.mine?[]:PL.shown||[],sel:()=>PL.mine?null:PL.i,open:placesBody,spots:()=>PL.mine?spotPins():[],pick:placesPick,you:()=>{ const s=PLN&&PLN.start; return s&&PLN.body===(b>=0?PLC.b[b][0]:'')&&s.i!==PL.i?{xyz:s.xyz,label:s.you?'You':'You, Last Known'}:null; }}); }
  placesShown(); if(i!=null){ const to=PL.map.see(i); if(b>=0) to.la=Math.max(-60,Math.min(60,to.la*.75)); if(was===b&&!first) PL.map.go(to); else { Object.assign(PL.view,b>=0?{la:to.la,lo:to.lo-18}:{}); PL.map.draw(); } } else PL.map.draw();
  $('#plGt').textContent=b>=0?PLC.b[b][0]:`${PLC.s[-1-b][1]}, Space`; $('#plGr').textContent=b>=0?`Radius ${fmt(PLC.b[b][3])} km`:'';
}
const $$1=s=>[...document.querySelectorAll(s)];
const inPlan=i=>!PL.pl||hasPlan(i), inGrp=i=>inPlan(i)&&(PL.by==='svc'?!PL.sv||svcHas(i,PL.sv):!PL.grp.size||PL.grp.has(pType(i)[1]));
// what a place offers, the codes of sc_services.py. The words are the ones of the mobiGlas map, shorter
const SVC=[['f','Repair, Fuel','M12 3s6 7 6 11a6 6 0 0 1-12 0c0-4 6-11 6-11z'],['m','Medical','M9 4h6v5h5v6h-5v5H9v-5H4V9h5z'],['r','Refinery','M4 20V10l5 3v-3l5 3V4h5v16z'],['t','Trading','M4 7l8-4 8 4v10l-8 4-8-4zM4 7l8 4 8-4M12 11v10'],['g','Garage','M3 20V9l9-5 9 5v11M7 20v-7h10v7'],['p','Ship Parts','M8 8h8v8H8zM10 4v4M14 4v4M10 16v4M14 16v4M4 10h4M4 14h4M16 10h4M16 14h4'],['w','Weapons','M3 8h15v4h-8l-2 5H4l1-5H3zM18 9h3'],['a','Armor','M12 3l7 3v6c0 5-3 7-7 9-4-2-7-4-7-9V6z'],['v','Ship Rental','M12 3l3 5v7l5 4v2H4v-2l5-4V8z'],['e','Food','M7 3v7a2 2 0 0 0 4 0V3M9 12v9M16 3c-2 2-2 6 0 8v10']];
const svcSvg=k=>`<svg class="s-spic" viewBox="0 0 24 24" aria-hidden="true"><path d="${(SVC.find(s=>s[0]===k)||SVC[0])[2]}"/></svg>`, svcOf=i=>PLC.v[i]||'', svcHas=(i,k)=>{ const v=svcOf(i); return v.includes(k)||k==='m'&&v.includes('H'); };
// the services of a system by kind, and the list of one of them from the place chosen
function svcRows(S){ const n=k=>Object.keys(PLC.v).reduce((a,i)=>a+(pSys(i)===S&&svcHas(i,k)&&inPlan(+i)?1:0),0), L=SVC.map(s=>[s,n(s[0])]), mx=Math.max(1,...L.map(x=>x[1])); return L.map(([[k,t],c])=>`<button type="button" class="s-row s-typ ${c?'':'s-no'}" data-plv="${k}" aria-pressed="${PL.sv===k}">${svcSvg(k)}<span class="s-cutoff">${t}</span>${scaleBar(c,mx)}<span class="s-r s-n">${fmt(c)}</span></button>`).join(''); }
function svcList(S){
  const from=PL.from!=null&&pSys(PL.from)===S?PL.from:PL.i, k=PL.sv, L=Object.keys(PLC.v).map(Number).filter(i=>pSys(i)===S&&svcHas(i,k)&&inPlan(i)).map(i=>[i,pKm(from,i)]).sort((a,b)=>a[1]-b[1]), t=`${SVC.find(s=>s[0]===k)[1]}, Nearest to ${plcP(from)[0]}`;
  PL.list=L; $('#plLt').textContent=t; $('#plLt').title=t; $('#plLu').textContent=fmt(L.length); $('#plSel').innerHTML='';
  $('#plList').innerHTML=L.map(([i,d])=>`<button type="button" class="s-row s-spot ${i===PL.i?'s-sel':''}" data-pl="${i}">${svcSvg(k)}<span style="min-width:0"><b class="s-cutoff">${esc(plcP(i)[0])} ${planTag(i)}</b><small class="s-cutoff">${esc([k==='m'?svcOf(i).includes('H')?'Hospital':'Clinic':'',pWhere(i),pArea(i)&&pBody(i)?pArea(i):''].filter(Boolean).join(', '))}</small></span><span class="s-n">${i===from?'Here':kmText(d,1)}</span></button>`).join('')||`<div class="s-empty">None in ${esc(PLC.s[S][1])}</div>`;
}
function placesShown(){ const b=PL.at, hit=PL.q.trim()?new Set(placesFound()):null; PL.shown=PLC.p.reduce((a,p,i)=>{ if(p[1]===b&&inGrp(i)&&(!hit||hit.has(i)||i===PL.i)) a.push(i); return a; },[]); }
const placesWords=()=>PL.q.trim().toLowerCase().replace(/[\u2018\u2019]/g,"'").split(/\s+/).filter(Boolean);
function placesFound(all){ const W=placesWords(), L=[]; PLC.hay.forEach((h,i)=>{ if(W.every(w=>h.includes(w))&&(all||((PL.sys==null||pSys(i)===PL.sys)&&(PL.body==null||plcP(i)[1]===PL.body)&&inGrp(i)))) L.push(i); }); return L; }
function placesList(){
  const Q=PL.q.trim(), base=(Q?placesFound(true):PLC.p.map((_,i)=>i)).filter(inPlan), curB=Q?PL.body:PL.at, curS=Q?PL.sys:pSysOf(PL.at), nS=PLC.s.map(()=>0), nB={}; base.forEach(i=>{ nS[pSys(i)]++; nB[plcP(i)[1]]=(nB[plcP(i)[1]]||0)+1; });
  $('#plSys').innerHTML=PLC.s.map((s,k)=>`<button type="button" data-pls="${k}" class="${curS===k?'on':''}" aria-pressed="${curS===k}">${s[1]} ${fmt(nS[k])}</button>`).join('');
  const S=curS??pSysOf(PL.at), B=PLC.b.map((b,k)=>[b[1]===S?k:null,b[0]]).filter(x=>x[0]!=null&&(PLC.p.some(p=>p[1]===x[0]))).concat([[-1-S,'In Space']]), cur=B.find(x=>x[0]===curB)||null, bt=x=>`<button type="button" data-plb="${x[0]}" class="${x===cur?'on':''}" aria-pressed="${x===cur}">${esc(x[1])} ${fmt(nB[x[0]]||0)}</button>`, rest=B.filter(x=>x!==cur);
  $('#plBody').innerHTML=B.length<3?B.map(bt).join(''):(cur?bt(cur):'')+`<select data-plbs aria-label="Body"><option value="">${cur?`${rest.length} More`:`${rest.length} Bodies`}</option>${rest.map(x=>`<option value="${x[0]}">${esc(x[1])} ${fmt(nB[x[0]]||0)}</option>`).join('')}</select>`;
  const nG={}; base.forEach(i=>{ if((curS==null||pSys(i)===curS)&&(curB==null||plcP(i)[1]===curB)){ const g=pType(i)[1]; nG[g]=(nG[g]||0)+1; } }); const mx=Math.max(1,...Object.values(nG));
  if(PL.by==='svc') $('#plTyp').innerHTML=svcRows(curS??pSysOf(PL.at)); else $('#plTyp').innerHTML=PG.map(([k,n])=>`<button type="button" class="s-row s-typ ${nG[k]?'':'s-no'}" data-plg="${k}" aria-pressed="${PL.grp.has(k)}">${signSvg(k)}<span class="s-cutoff">${esc(n)}</span>${scaleBar(nG[k]||0,mx)}<span class="s-r s-n">${fmt(nG[k]||0)}</span></button>`).join('');
  const used=PG.filter(g=>nG[g[0]]&&g[0]!=='other').slice(0,9), by={}; used.forEach(g=>(by[PSIGN[g[0]]]=by[PSIGN[g[0]]]||[g[0],[]])[1].push(g[2])); $('#plLeg').classList.toggle('s-many',Object.keys(by).length>5); $('#plLeg').innerHTML=Object.values(by).map(([k,L])=>`<span>${signSvg(k)}${esc(L.join(', '))}</span>`).join('');
  planSeg();
  if(PL.by==='svc'&&PL.sv&&!Q){ svcList(pSysOf(PL.at)); $('#plList').scrollTop=0; placesHead(); return; }
  if(PL.pl&&!Q){ planList(); placesHead(); return; }
  // the list: what the search finds, else the nearest to the chosen place or to the one you measure from
  let L,t,near=false,far=''; const ref=PL.from!=null&&(Q||plcP(PL.from)[1]===PL.at)?PL.from:PL.i, one=Q?placesFound():null;
  if(Q&&one.length!==1){ const W=placesWords(), rank=i=>{ const n=pFull(i).toLowerCase(); return n.startsWith(W[0])?0:W.every(w=>n.includes(w))?1:2; }; me=PL.from==null?plMe():null, km=i=>me?me.km(i):pKm(ref,i); L=one.map(i=>[rank(i),plcP(i)[0],i,km(i)]).sort((a,b)=>a[0]-b[0]||a[1].localeCompare(b[1],'en',{numeric:true})||(a[3]??1e12)-(b[3]??1e12)||pWhere(a[2]).localeCompare(pWhere(b[2]))||a[2]-b[2]);
    // many places with one name: what counts is how far they are
    near=L.length>1&&L.every(x=>x[1]===L[0][1]); far=me?me.n:plcP(ref)[0]; t=`${fmt(L.length)} Found${L.length<2?'':near?L[0][3]==null?', By Planet':', Nearest First':', By Name'}`; L=L.map(x=>[x[2],x[3]]); }
  else { const c=Q?one[0]:ref; L=[]; PLC.p.forEach((p,i)=>{ if(i!==c&&p[1]===plcP(c)[1]&&inGrp(i)) L.push([i,pKm(c,i)]); }); L.sort((a,b)=>a[1]-b[1]); t=Q?'1 Found, Nearest to It':`Nearest to ${plcP(c)[0]}`; }
  const max=Q?250:80, extra=L.length-max; PL.list=L.slice(0,max); $('#plLt').textContent=t; $('#plLt').title=t; const from=!!far&&L.length>0; $('#plLt').parentNode.classList.toggle('pl-far',from); $('#plLu').textContent=from?`From ${far}`:'km';
  const top=Q&&one.length===1?one[0]:!Q?ref:null; $('#plSel').innerHTML=top==null?'':`<button type="button" class="s-row s-plon ${top===PL.i?'s-sel':''}" style="width:100%;box-sizing:border-box" data-pl="${top}">${pSlot(top)}<span style="min-width:0"><b class="s-cutoff" style="display:block">${esc(plcP(top)[0])} ${planTag(top)}</b><small class="s-cutoff">${esc([plType(top),pArea(top)||pWhere(top)].filter(Boolean).join(', '))}</small></span><span style="font-size:.86rem;align-self:start">${seenOf(top)?`Seen in ${fmt(seenOf(top)[0])}`:''}</span></button>`;
  $('#plList').innerHTML=PL.list.map(([i,d])=>`<button type="button" class="s-row s-pl ${i===PL.i?'s-sel':''}" data-pl="${i}">${signSvg(pType(i)[1])}<span class="s-cutoff">${esc(plcP(i)[0])}<i>${esc(Q&&one.length!==1?[plHint(i),pBody(i)?pArea(i):'',pWhere(i)].filter(Boolean).join(', '):[plHint(i,Q?one[0]:ref),pArea(i)].filter(Boolean).join(', '))}</i></span><span class="s-n">${planTag(i)}${kmText(d,from)}</span></button>`).join('')+(Q&&extra>0?`<div class="s-m" style="padding:.4rem 0">First ${max} of ${fmt(L.length)}</div>`:'')||`<div class="s-empty" style="flex-direction:column;gap:.7rem">No Place Found${plSet()?'<button type="button" class="s-btn s" data-plr>Clear Filters</button>':''}${Q?fsBtn(Q):''}</div>`;
  $('#plList').scrollTop=0; placesHead();
}
// the filter for places with a site plan, with their number everywhere. On, the list has all of them, planet by planet
function planSeg(){ const e=$('#plPlan'), on=!!PL.pl&&!PL.mine; if(e) e.innerHTML=PIC_OFF?'':`<button type="button" class="fl-b ${on?'on':''}" data-plpl aria-pressed="${on}">${planSvg()}<span>With Site Plan</span><small>${fmt((PLC.d||[]).length)}</small></button>`; }
function planList(){
  const G=new Map(); PLC.p.forEach((p,i)=>{ if(inGrp(i)) (G.get(p[1])||G.set(p[1],[]).get(p[1])).push(i); }); const L=[...G].sort((a,b)=>pSysOf(a[0])-pSysOf(b[0])||(a[0]<0)-(b[0]<0)||a[0]-b[0]), n=L.reduce((a,g)=>a+g[1].length,0), t='Site Plans by Planet';
  $('#plLt').textContent=t; $('#plLt').title=t; $('#plLu').textContent=fmt(n); $('#plSel').innerHTML=''; PL.list=(G.get(PL.at)||[]).map(i=>[i,null]);
  const rows=I=>I.map(i=>[plTwin(i),plcP(i)[0],i]).sort((a,b)=>a[0]-b[0]||a[1].localeCompare(b[1],'en',{numeric:true})||a[2]-b[2]).map(([,m,i])=>`<button type="button" class="s-row s-pl ${i===PL.i?'s-sel':''}" data-pl="${i}">${signSvg(pType(i)[1])}<span class="s-cutoff">${esc(m)}<i>${esc(plHint(i)||plType(i))}</i></span></button>`).join('');
  $('#plList').innerHTML=L.map(([b,I])=>`<button type="button" class="s-row s-plg2 ${b===PL.at?'on':''}" data-plb="${b}" aria-expanded="${b===PL.at}"><b class="s-cutoff">${esc(b>=0?PLC.b[b][0]:'In Space')}<i>${esc(PLC.s[pSysOf(b)][1])}</i></b><span class="s-n">${fmt(I.length)}</span></button>${b===PL.at?rows(I):''}`).join('')||'<div class="s-empty" style="flex-direction:column;gap:.7rem">No Place Found<button type="button" class="s-btn s" data-plr>Clear Filters</button></div>';
  const y=$('#plList'), on=y.querySelector('.s-plg2.on'), sel=y.querySelector('.s-pl.s-sel'); y.scrollTop=0; if(on) y.scrollTop=on.offsetTop-y.firstElementChild.offsetTop; if(sel&&sel.offsetTop+sel.offsetHeight>y.offsetTop+y.clientHeight+y.scrollTop) y.scrollTop=sel.offsetTop-y.offsetTop-y.clientHeight/2;
}
// Enter in the search: the one place found, else the first of the list. With one hit the list has the places around it
function placesEnter(){ const F=placesFound(), b=F.length>1?$('#plList [data-pl]'):null; return F.length===1?F[0]:b?+b.dataset.pl:null; }
const pSysOf=b=>b>=0?PLC.b[b][1]:-1-b;
const placesHead=()=>{ $('#plHead').innerHTML=PL.pick?`<span class="s-cutoff">For <b>${esc(PL.pick.title)}</b></span>`:`${fmt(PLC.p.length)} From the Game Files`; plResetBtn(); };
const plResetBtn=()=>$('#plHead').insertAdjacentHTML('afterbegin',plSet()?'<button type="button" class="s-btn" data-plr>Clear Filters</button>':'');
// anything narrowed down or measured from: the way back to the plain page, the chosen place stays
const plSet=()=>!!PL.q||PL.grp.size>0||!!PL.sv||!!PL.pl||PL.from!=null||PL.mine&&(!!PY.lv||PY.k!=='d');
function placesReset(){ Object.assign(PL,{q:'',sys:null,body:null,sv:null,pl:'',from:null}); PL.grp.clear(); Object.assign(PY,{lv:null,k:'d',all:true,id:null,max:200,form:null}); PL.at=null; secPlaces(); }
function placesPick(i){
  if(i==null) return; const nearest=!PL.q.trim()&&PL.from==null&&!PL.pl, moved=plcP(i)[1]!==PL.at; PL.i=i; PL.err=''; placesAt(i);
  if(nearest||(moved&&!PL.q.trim())) placesList(); else { $$1('#plList [data-pl],#plSel [data-pl]').forEach(b=>b.classList.toggle('s-sel',+b.dataset.pl===i)); } placesDetail();
}
// how far the sun is past noon at a place (degrees, 90 sunset) and the hours per turn, null while the planet's turn is unknown. sunAt: [word, seconds]
function sunHour(i,at){ const b=pBody(i), k=b&&PLC.turn[b[0]], m=b&&((PLN||{}).turns||{})[b[0]], t=k&&(m?{...k,a0:m[0],t0:m[1]}:k); if(!t||t.a0==null||!t.h) return null; const x=pXyz(i), a=t.a0+((at??Date.now()/1000)-t.t0)/(t.h*3600)*360, sun=Math.atan2(-t.c[1],-t.c[0])*180/Math.PI-a, f=(((Math.atan2(x[1],x[0])*180/Math.PI-sun)%360)+540)%360-180; return [f,t.h]; }
function sunAt(i){ const H=sunHour(i); if(!H) return null; const [f,h]=H, day=Math.abs(f)<90; return [day?'Sunset':'Sunrise',(day?90-f:((270-f)%360+360)%360)/360*h*3600]; }
const inTime=s=>{ const m=Math.max(1,Math.round(s/60)); return m<60?`${m} min`:`${Math.floor(m/60)} h ${m%60} min`; };
// is this place alone the route on Kestrel? A route from the Mission Plan has no ids
const plSent=(plan,i)=>{ const L=plan.sent&&plan.sent.ids; return !!L&&L.length===1&&L[0]===pKey(i); };
// what a suit and a loadout are picked by: [label, text], nothing for a place in orbit
const plAir=i=>{ const b=pBody(i), a=b&&(PLC.air||{})[b[0]]; return a&&Math.hypot(...pXyz(i))/1000-b[3]<10?[['Gravity and Air',`${a[0]} g, ${a[1]} atm${a[2]==null?'':a[2]?`, ${a[2]}% Oxygen`:', No Oxygen'}`]]:[]; };
function placesDetail(){
  // plan1: it has a site plan, which is the main thing then
  const plan1=hasPlan(PL.i)&&!PL.pick, i=PL.i, p=plcP(i), b=pBody(i), x=pXyz(i), ll=b&&llOf(x), n=v=>v||'<span class="s-m">\u2013</span>', un='<span class="s-m">Unknown</span>', s=seenOf(i), sun=sunAt(i), same=PL.from===i, plan=PLN||{}, stops=(plan.stops||[]).filter(q=>q.i===i), mis=stops.reduce((a,q)=>a+q.mis,0), own=stops.find(q=>q.own), sent=plSent(plan,i), up=b&&Math.round(Math.hypot(...x)-b[3]*1000);
  const F=[['Body',b?`${esc(b[0])}, ${PLC.s[b[1]][1]}`:`In Space, ${PLC.s[pSys(i)][1]}`],['Region',n(esc(PLC.g[p[7]]))],[b?'Area':'Near',n(esc(pArea(i)))],...(b?[['Biome',PLC.m[i]?`${esc(PLC.e[PLC.m[i][0]])}${PLC.m[i][1]?'<span class="s-m">, Near Border</span>':''}`:un]]:[]),...(wxKind(i)?[['Possible Weather',wxKind(i)]]:[]),...plAir(i),['Position',b?`${deg(ll[0],'N','S')}, ${deg(ll[1],'E','W')}`:n()],
    b?['Height',Math.abs(up)>=1e5?`${fmt(Math.round(up/1000))} km`:`${fmt(up).replace('-','\u2212')} m`]:['From the Star',kmText(Math.hypot(...x)/1000,1)],...(p[8]&&pFull(i)===p[0]?[]:[['Marker Name',p[8]?`<span title="${attrEsc(pFull(i))}" style="color:inherit">${esc(pFull(i))}</span>`:'<span class="s-m">None</span>']]),['Quantum Travel',{1:'Yes',0:'No'}[p[9]]||un],
    ...(wxHas(i)?[]:[[sun?sun[0]:'Daylight',sun?`In ${inTime(sun[1])}`:b?un:n()]]),['Seen',s?`In ${plural(s[0],'Session')}${s[1]?`, First ${dayLong(s[1])}`:''}`:'<span class="s-m">Not Yet</span>'],['Accepted Missions',mis?fmt(mis):'<span class="s-m">None</span>'],
    ['Distance',`<span style="display:flex;gap:.7rem;align-items:center;min-width:0"><span class="s-cutoff" style="color:var(--tx)">${PL.from==null||same?'':pKm(PL.from,i)==null?'Other System':`${kmText(pKm(PL.from,i),1)} From ${esc(plcP(PL.from)[0])}`}</span><button type="button" class="s-btn mf" data-plf>${PL.from==null?'Measure From Here':'Stop Measuring'}</button></span>`]];
  $('#plDet').innerHTML=`<${plan1?'button type="button" data-site title="Site Plan" aria-label="Site Plan"':'div'} class="s-slot">${pPic(i,{now:1,s:p[PR.PIC]===3?960:480})}<span class="none"><b>${esc(pType(i)[0])}</b><small>No Picture Yet</small></span>${plan1?'<span class="s-plgo">Site Plan \u203a</span>':''}</${plan1?'button':'div'}><div class="cap">${PIC_CAP[p[PR.PIC]]||'Photo of This Place'}</div><div class="in"><b class="nm s-cutoff ${p[0].length>22?'s-long':''}" title="${attrEsc(p[0])}">${esc(p[0])}</b><span class="s-m">${esc(plType(i))||'&nbsp;'}</span><div class="s-facts">${svcOf(i)?`<div class="s-svc"><span>Services</span><p>${SVC.filter(s=>svcHas(i,s[0])).map(s=>`<i>${s[0]==='m'&&svcOf(i).includes('H')?'Hospital':s[1]}</i>`).join('')}</p></div>`:''}${F.filter(f=>!svcOf(i)||f[1]!==n()).map(([a,c])=>`<div><span>${a}</span><b style="min-width:0">${c}</b></div>`).join('')}</div>`+
    `<div class="go">${plan1?'<button type="button" class="s-btn p" data-site>Site Plan</button>':''}${PL.pick?'<button type="button" class="s-btn p" data-plset>Set Place</button>':(kes=>kes+`<button type="button" class="s-btn ${plan1||plan.kestrel&&plan.used?'':'p'}" data-pla="${own?0:1}">${own?'Remove From Plan':'Add to Plan'}</button>`)(plan.kestrel?`<button type="button" class="s-btn ${plan.used&&!plan1?'p':''}" data-plk="${sent?0:1}">${sent?'Take Off Kestrel':'Send to Kestrel'}</button>`:'')}<div class="er" id="plEr">${esc(PL.err)}</div></div></div>`;
  wxCard(i);
  placesAround();
}
const pKey=i=>[PLC.s[pSys(i)][0],pBody(i)?pBody(i)[0]:'',pFull(i),...pXyz(i)].join('|');
function placesPlan(){ if(!$('#plDet')||PL.mine) return; placesDetail(); if(PL.map) PL.map.draw(); }
// what lies around the place, north up. In space seen from above
function placesAround(){
  const cv=$('#plAround'), S=PL.mine?spotNow():null, off=PL.mine&&!(S&&S.x); if(!cv||PL.i==null) return; let no=cv.parentNode.querySelector('.s-noat'); if(!off!==!no){ if(off) cv.insertAdjacentHTML('afterend','<div class="s-noat">No Position</div>'); else no.remove(); } cv.style.visibility=off?'hidden':''; PL.dots=[]; if(off) return;
  const [g,w,h]=canvasFit(cv), T=tokensOf(cv), z=remPx(), i=S?-1:PL.i, bi=S?S.at:plcP(i)[1], b=bi>=0?PLC.b[bi]:null, x0=S?S.x:pXyz(i), cx=w*.5, cy=h*.52, A=b&&llOf(x0); if(w<20) return;
  const N=[]; PLC.p.forEach((p,j)=>{ if(j!==i&&p[1]===bi&&(S||inGrp(j))) N.push([posKm(x0,b,pXyz(j),b),j]); }); N.sort((a,b)=>a[0]-b[0]); const far=(N[Math.min(9,N.length-1)]||[10])[0], want=Math.max(b?1:1e3,far)/3.2, e=10**Math.floor(Math.log10(want)), st=[1,2,5,10].map(q=>q*e).find(q=>q>=want), k=h*.46/(st*2.6), gm=st>=1e5;
  $('#plAu').textContent=gm?'Gm':'km'; const bg=g.createRadialGradient(cx,cy,0,cx,cy,Math.max(w,h)*.7); bg.addColorStop(0,T('--m-lens0')); bg.addColorStop(.12,T('--m-lens0')); bg.addColorStop(1,T('--m-lens1')); g.globalAlpha=.7; g.fillStyle=bg; g.beginPath(); g.roundRect(0,0,w,h,4); g.fill(); g.globalAlpha=1; g.save(); g.clip();
  for(let r=1;r*st*k<Math.hypot(w,h)/2+10;r++){ g.strokeStyle=T(r%2?'--m-ring2':'--m-ring'); g.lineWidth=1; g.beginPath(); g.arc(cx,cy,r*st*k,0,7); g.stroke(); if(cx-r*st*k>16*z){ fontOf(g,11.5*z); g.fillStyle=T('--lb'); g.textAlign='center'; g.fillText(gm?+(r*st/1e6).toFixed(3):fmt(+(r*st).toFixed(1)),cx-r*st*k,cy+14*z); } }
  g.strokeStyle=T('--m-ring'); g.beginPath(); g.moveTo(0,cy); g.lineTo(w,cy); g.moveTo(cx,0); g.lineTo(cx,h); g.stroke(); if(b){ fontOf(g,11.5*z); g.fillStyle=T('--ac'); g.textAlign='center'; g.fillText('N',cx+9*z,13*z); }
  PL.dots=[]; const box=[[cx-14*z,cy-14*z,cx+14*z,cy+14*z]], clear=(a,t,c,d)=>a>2&&c<w-2&&t>2&&d<h-2&&!box.some(q=>a<q[2]&&c>q[0]&&t<q[3]&&d>q[1]); const near=[];
  for(const [d,j] of N){ if(d*k>Math.hypot(w,h)) break; const y=pXyz(j); let X,Y; if(b){ const L=llOf(y), s=Math.PI/180, f=Math.atan2(Math.sin((L[1]-A[1])*s)*Math.cos(L[0]*s),Math.cos(A[0]*s)*Math.sin(L[0]*s)-Math.sin(A[0]*s)*Math.cos(L[0]*s)*Math.cos((L[1]-A[1])*s)); X=cx+Math.sin(f)*d*k; Y=cy-Math.cos(f)*d*k; } else { X=cx+(y[0]-x0[0])/1000*k; Y=cy-(y[1]-x0[1])/1000*k; } if(X<0||Y<0||X>w||Y>h) continue; g.fillStyle=g.strokeStyle=T('--m-pt'); g.lineWidth=1.3*z; mapSign(g,PSIGN[pType(j)[1]]??7,X,Y,z*1.1); PL.dots.push([X,Y,j]); box.push([X-4*z,Y-4*z,X+4*z,Y+4*z]); near.push([X,Y,j]); }
  if(S&&S.r){ g.strokeStyle=T('--warn'); g.lineWidth=1.6*z; g.setLineDash([5*z,5*z]); g.beginPath(); g.arc(cx,cy,S.r*k,0,7); g.stroke(); g.setLineDash([]); }
  g.fillStyle=T('--cut'); g.beginPath(); g.arc(cx,cy,8*z,0,7); g.fill(); g.fillStyle=T('--warn'); g.beginPath(); g.arc(cx,cy,5.5*z,0,7); g.fill(); let n=0; for(const [X,Y,j] of near){ if(n>5) break; if(!plcP(j)[8]) continue; fontOf(g,12*z,1); const W=g.measureText(plcP(j)[0]).width; for(const l of [0,1]){ const a=l?X-8*z-W:X+8*z; if(clear(a,Y-7*z,a+W,Y+6*z)){ mapText(g,T,l?X-8*z:X+8*z,Y+4*z,l?'right':'left',plcP(j)[0],'',12*z); box.push([a-3,Y-9*z,a+W+3,Y+8*z]); n++; break; } } }
  g.restore();
}
document.addEventListener('click',e=>{
  if(section!=='places'||!PLC||SITE.i!=null) return; const z=PL.mine&&e.target.closest('[data-pls]'); if(z){ const s=+z.dataset.pls, L=spotOf().filter(q=>q.at!=null&&pSysOf(q.at)===s); yoursBody(L.length?(L.find(q=>q.x)||L[0]).at:PLC.b.findIndex(b=>b[1]===s)); return; } const t=k=>e.target.closest(`[data-${k}]`), fail=r=>{ PL.err=r; const q=$('#plEr'); if(q) q.textContent=r; }; let b;
  if(b=t('plpl')){ const was=PL.mine; PL.pl=PL.pl&&!was?'':1; Object.assign(PL,{mine:false,sv:null}); if(was){ PL.by='type'; secPlaces(); } else { if(PL.pl&&!PL.q.trim()&&!inGrp(PL.i)){ const j=placesBest(i=>inGrp(i)&&plcP(i)[1]===PL.at), q=j>=0?j:placesBest(inGrp); if(q>=0) placesPick(q); } placesShown(); placesList(); PL.map.reset(); placesAround(); } const n=$('[data-plpl]'); if(n) n.focus({preventScroll:true}); }
  else if(t('plr')) placesReset();
  else if(b=t('pl')) placesPick(+b.dataset.pl);
  else if(b=t('plz')) PL.map.zoom(+b.dataset.plz,+b.dataset.plz>1&&PL.view.z<1.05&&plcP(PL.i)[1]===PL.at?(PL.at>=0?pXyz(PL.i):PL.map.see(PL.i).t):null);
  else if(b=t('plg')){ const g=b.dataset.plg; PL.grp.has(g)?PL.grp.delete(g):PL.grp.add(g); placesShown(); placesList(); PL.map.reset(); placesAround(); }
  else if(b=t('plv')){ PL.sv=PL.sv===b.dataset.plv?null:b.dataset.plv; placesShown(); placesList(); PL.map.reset(); placesAround(); }
  else if(b=t('pls')){ const s=+b.dataset.pls, Q=PL.q.trim(); if(Q){ PL.sys=PL.sys===s?null:s; PL.body=null; const f=PL.sys!=null&&placesFound()[0]; if(f!=null&&f!==false) placesShow(plcP(f)[1],f); placesShown(); placesList(); PL.map.reset(); } else if(pSysOf(PL.at)!==s) placesPick(placesBest(i=>pSys(i)===s)); }
  else if(b=t('plb')) placesBody(+b.dataset.plb);
  else if(t('plf')){ PL.from=PL.from==null?PL.i:null; placesList(); placesDetail(); }
  else if(t('plback')){ const to=PL.back; PL.back=''; gotoSec(to); }
  else if(t('plx')){ PL.pick=null; gotoSec('plan'); }
  else if(t('plset')) plnDo({do:'set',mission:PL.pick.mission,i:PL.i}).then(r=>{ if(r) fail(r); else { PL.pick=null; gotoSec('plan'); } });
  else if(b=t('pla')){ const i=PL.i; if(b.dataset.pla==='1') plnDo({do:'add',i}).then(fail); else sureAsk({t:'Remove From Plan?',n:plcP(i)[0],go:'Remove'},()=>plnDo({do:'remove',id:pKey(i)}).then(fail)); }
  else if(b=t('plk')) plnDo(b.dataset.plk==='1'?{do:'kestrel',i:PL.i}:{do:'kestrel_off'}).then(fail);
});
document.addEventListener('change',e=>{ if(e.target.matches('[data-plbs]')&&e.target.value!=='') placesBody(+e.target.value); });
// the place of a body you were at most, else its biggest
const placesBest=ok=>{ let b=null,s=-1; PLC.p.forEach((p,i)=>{ if(!ok(i)||!p[8]) return; const v=(seenOf(i)||[0])[0]*100+20-PRANK[pType(i)[1]]; if(v>s){ s=v; b=i; } }); return b??PLC.p.findIndex((p,i)=>ok(i)); };
function placesBody(b){ if(PL.mine){ yoursBody(b); return; } if(PL.q.trim()){ PL.body=PL.body===b?null:b; PL.sys=pSysOf(b); placesShow(b,placesFound()[0]); placesShown(); placesList(); PL.map.reset(); } else { const j=PL.pl?placesBest(i=>plcP(i)[1]===b&&inGrp(i)):-1; placesPick(j>=0?j:placesBest(i=>plcP(i)[1]===b)); } }

// ==== mission plan ====
const PLV={order:false,look:null,view:{la:0,lo:0,z:1},on:null,map:null,rows:'',err:''};
// What's Next sends you here for one contract: its stops stand out, and a line says so when there is nothing yet
document.addEventListener('click',e=>{ if(e.target.closest('[data-sec="plan"],[data-goto="plan"]')) PLV.look=null; },true);
function planFor(i){ PLV.look=i; PLV.back=section==='plan'?'next':section; gotoSec('plan'); }
function planLook(d){
  if(PLV.look==null||!DATA.missions) return null; const m=mrow(PLV.look), t=m[MR.TITLE], M=Object.keys(d.names||{}).filter(k=>String((d.cls||{})[k]||'').toLowerCase()===String(m[0]).toLowerCase()), L=M.length?M:Object.keys(d.names||{}).filter(k=>d.names[k]===t), at=d.stops.map((s,k)=>s.mids&&s.mids.some(x=>L.includes(x))?k:-1).filter(k=>k>=0);
  return {t,at,ids:L,s:!L.length?'Not Accepted Yet':at.length?(at.length>1?'Stops ':'Stop ')+at.map(k=>k+1).join(', '):'No Known Place'};
}
const planBack=()=>PLV.look==null?'':backLink(backName(SECTIONS[PLV.back]?PLV.back:'next'),'data-planback');
const planLine=d=>{ const q=planLook(d); return q?`<div class="s-plate s-look"><b>${esc(q.t)}</b><span class="${q.at.length?'s-ok':'s-m'}">${q.s}</span><span class="bt"><button type="button" class="s-btn" data-pnlook>Close</button></span></div>`:''; };
const lockSvg='<svg viewBox="0 0 12 13" aria-hidden="true"><path d="M2 6V4.5a4 4 0 0 1 8 0V6M1 6h10v6H1z"/></svg>';
const waitHtml=w=>w.length?`<span class="s-wait" title="Waits for ${attrEsc(w.join(', '))}">${lockSvg}<span class="s-cutoff">Waits for ${esc(w[0])}${w.length>1?` +${w.length-1}`:''}</span></span>`:'';
function secPlan(){
  if(!PLC||!PLN){ $('#content').innerHTML=`<div class="s-page s-plan">${headBox('Mission Plan')}${waitBox('Loading')}</div>`; Promise.resolve(PLN||plnLoad(true)).then(()=>{ if(!PLN){ const e=$('#plWait'); if(e) e.textContent='CSR Does Not Answer'; return; } plcLoad(()=>{ if(section==='plan') secPlan(); }); }); return; }
  PLV.rows=''; PLV.shape=''; planDraw(); plnLoad();
}
const planWhen=t=>{ const d=new Date(t*1000), p=n=>String(n).padStart(2,'0'); return `${MON[d.getMonth()]} ${d.getDate()}, ${p(d.getHours())}:${p(d.getMinutes())}`; };
const planMin=v=>`${Math.floor(v/60)}:${String(Math.round(v)%60).padStart(2,'0')}`, planLong=v=>v<5400?`${Math.max(1,Math.round(v/60))} min`:`${Math.floor(v/3600)} h ${Math.round(v%3600/60)} min`;
function planDraw(){
  const d=PLN; if(!d||!PLC) return; const last=!d.live&&d.n>0, head=[d.n?`${fmt(d.n)} Accepted, ${fmt(d.placed)} With a Place`:'',last?`Last Known Plan, ${planWhen(d.at)}`:d.live?'Game Running':'Game Not Running'].filter(Boolean).join(', ');
  if(!d.n&&!d.stops.length){ PLV.shape=''; $('#content').innerHTML=`<div class="s-page s-plan">${pageHead({back:planBack(),h:'Mission Plan',st:head})}${planLine(d)}${noneBox('No Accepted Missions',d.live?'Accept one in the game and its stops show here.':'Start the game and accept a mission.',goLink('places','Add a Place','s-btn p')+goLink('next','What\u2019s Next','s-btn'))}</div>`; return; }
  const shape=[d.body,d.sys,!!d.stops.length,PLV.look!=null].join('|'), fresh=PLV.shape!==shape||!$('#pnRows'); PLV.shape=shape;
  if(fresh){ if(PLV.map){ PLV.map.end(); PLV.map=null; }
    $('#content').innerHTML=`<div class="s-page s-plan">${pageHead({back:planBack(),h:'Mission Plan',st:'<span id="pnHead"></span>'})}<div id="pnLook"></div><div class="s-plang"><section class="s-sec"><div class="s-pltop" id="pnTop"></div><div class="s-stops2"><div class="s-stop s-row h" id="pnCols"><span></span><span class="s-hs"></span><span>Stop</span><span class="do">Task, SCU</span><span class="s-r s-hs" id="pnOnb">On Board</span><span class="s-r s-hs">Leg</span><span class="s-r s-hs">Time</span><span class="s-r">Sum</span></div><div id="pnRows"></div></div><div class="s-nop" id="pnOpen"></div></section>
      <section class="s-sec"><div class="s-hd" id="pnMapHd"><h2 id="pnBt"></h2><span id="pnBr"></span><div class="s-seg s hd-seg" id="hdside"></div></div><div class="s-bd hd-two"><div class="hd-load hd-off" id="hdLoad"></div><div class="s-mapbox" id="pnMap"><div class="s-mapbtn"><button type="button" class="s-btn s" data-pnz="0.625" aria-label="Zoom Out">\u2212</button><button type="button" class="s-btn s" data-pnz="1.6" aria-label="Zoom In">+</button></div></div></div></section></div>
      <section class="s-sec" style="flex:none"><div class="s-hd" id="pnWayHd"><h2 id="hdT"></h2><span id="pnTick"></span><div class="s-seg s hd-seg" id="hdtab"></div></div><div class="s-bd hd-two" style="flex:none"><div id="pnWay"></div><div class="hd-off" id="hdHold" style="display:grid"></div></div></section></div>`; PLV.rows=''; }
  $('#pnHead').innerHTML=head; const look=planLook(d); $('#pnLook').innerHTML=planLine(d); $('#pnLook').style.display=look?'':'none'; const more=d.manual?d.s-d.short:0, sent=!!(d.sent&&d.sent.plan), systems=new Set(d.stops.map(s=>s.sys)).size;
  $('#pnTop').innerHTML=d.stops.length?`<b class="km s-key">${planLong(d.s)}${d.stops.some(s=>s.later)?' +':''}</b><div style="min-width:0"><div class="s-cutoff">${[plural(d.stops.length,'Stop'),d.route?plural(d.route,'Mission'):'',systems>1?`${systems} Systems`:''].filter(Boolean).join(', ')}</div><div class="s-m s-cutoff" style="font-size:.9rem">${PLV.err?`<span class="s-bad">${esc(PLV.err)}</span>`:[d.manual?`Your Order${more>=60?`, ${planLong(more)} Longer`:''}`:'',d.fuel?`Quantum Fuel ${d.fuel<1?'<1':fmt(Math.round(d.fuel))} %`:'',d.ship?esc(d.ship):''].filter(Boolean).join(', ')||'&nbsp;'}</div></div>`+
    `<div class="bt">${d.manual?'<button type="button" class="s-btn" data-pnshort>Shortest Order</button>':''}${d.stops.length>1?`<button type="button" class="s-btn ${PLV.order&&!d.kestrel?'p':''}" data-pnorder aria-pressed="${PLV.order}">${PLV.order?'Done':'Reorder'}</button>`:''}${d.kestrel?`<button type="button" class="s-btn ${d.used?'p':''}" data-pnk="${sent?0:1}">${sent?'Take Off Kestrel':'Send to Kestrel'}</button>`:''}</div>`:'<b style="font-size:1.4rem">No Stop With a Known Place Yet</b>';
  $('#pnCols').style.visibility=d.stops.length?'':'hidden'; planRows(d); const rows=[...document.querySelectorAll('#pnRows .s-stop')]; rows.forEach((e,k)=>e.classList.toggle('s-lookat',!!look&&look.at.includes(k))); if(look&&PLV.seen!==PLV.look&&(look.at.length||look.ids.length)){ PLV.seen=PLV.look; const e=rows[look.at[0]]; if(e) e.scrollIntoView({block:'nearest'}); }
  $('#pnOpen').style.display=d.open.length?'':'none'; $('#pnOpen').innerHTML=d.open.map(m=>`<div class="s-row s-op ${look&&look.ids.includes(m.mission)?'s-sel':''}"><span class="s-m">No Known Place</span><div class="s-cutoff" title="${attrEsc([m.title,m.text].filter(Boolean).join('\n'))}">${esc(m.title)}</div><button type="button" class="s-btn s" data-pnset="${attrEsc(m.mission)}">Set Place</button></div>`).join('');
  planWay(d); planMap(d); hdDraw(d);
}
// "HUR-L4 Melodic Fields Station" fits without its last word
const planName=n=>n.replace(/^([A-Z]{3}-L\d .+) Station$/,'$1');
// a row is only written again when it changed, its picture stays
function planRows(d){
  const box=$('#pnRows'), sc=box.parentNode, L=d.stops, load=L.some(s=>s.un.length||s.lo.length), ids=[PLV.order,...L.map(s=>s.id+s.zone)].join('\n'); $('#pnOnb').textContent=load?'On Board':'';
  const goods=(w,g)=>g.map(([n,c])=>`<div class="s-cutoff"><i>${w}</i><b>${n==null?'\u2013':fmt(n)}</b>${esc(c)}</div>`).join('');
  const way=s=>s.gm!=null?(s.gm<.1?`${fmt(+(s.gm*1e6).toPrecision(3))} km`:`${s.gm.toFixed(1)} Gm`):s.km!=null?`${fmt(s.km<10&&s.km?s.km:Math.round(s.km))} km`:'';
  const rest=L.map(s=>{ const what=(s.mis?s.titles:[]).concat(s.own?['Added by You']:[]).join(', '), next=s.later?`<small class="s-cutoff" style="color:var(--warn)">+${plural(s.later,'Stop')}, Place Unknown</small>`:'';
    return `<div style="min-width:0"><a href="#" class="nm s-cutoff" style="display:block" data-pnp="${s.i}" title="${attrEsc(s.name)}">${esc(planName(s.name))}</a><small>${PLV.order&&s.waits.length?waitHtml(s.waits):`<span class="s-cutoff">${esc(s.area||(s.body&&s.zone!==s.body?`${s.body} Orbit`:s.type))}</span>`}${s.i!=null&&hasPlan(s.i)?planBtn(s.i):''}${s.own?`<button type="button" class="s-lnk" data-pnrm="${attrEsc(s.id.split('|').slice(0,6).join('|'))}">Remove</button>`:''}${s.set.length?`<button type="button" class="s-lnk" data-pnun="${attrEsc(s.set[0])}">Remove Place</button>`:''}</small></div>`+
      `<div class="do" title="${attrEsc(s.tasks.concat(s.titles).join('\n'))}">${goods('Unload',s.un)+goods('Load',s.lo)||`<div class="s-cutoff">${esc(what)}</div>`}${next}</div><b class="s-r s-n nm s-hs">${load?s.on==null?'\u2013':fmt(s.on):''}</b><span class="s-r s-n s-hs">${way(s)}</span><span class="s-r s-n s-hs">${s.s==null?'':planMin(s.s)}</span><b class="s-r s-n nm">${planMin(s.at)}</b>`; });
  if(ids!==PLV.rows){ PLV.rows=ids; const y=sc.scrollTop, mv=k=>`<span class="mv"><button type="button" class="s-btn s" data-pnmv="${k}" data-d="-1" aria-label="Move Up" ${!k||L[k].before.includes(L[k-1].id)?'disabled':''}>\u25b2</button><button type="button" class="s-btn s" data-pnmv="${k}" data-d="1" aria-label="Move Down" ${k>L.length-2||L[k+1].before.includes(L[k].id)?'disabled':''}>\u25bc</button></span>`;
    const zone=(s,k)=>{ let n=1; while(L[k+n]&&L[k+n].zone===s.zone) n++; return `<div class="s-zone"><b>${esc(s.zone)}</b><span>${plural(n,'Stop')}${s.via?`, Through ${esc(s.via)}`:''}</span></div>`; };
    box.innerHTML=L.map((s,k)=>(!k||L[k-1].zone!==s.zone?zone(s,k):'')+`<div class="s-row s-stop">${discHtml(k+1,k?'':'a')}${PLV.order?mv(k):s.i!=null?pSlot(s.i):'<span></span>'}<span class="s-ct"></span></div>`).join(''); sc.scrollTop=y; PLV.html=[]; }
  box.querySelectorAll('.s-ct').forEach((el,k)=>{ if(PLV.html[k]!==rest[k]){ PLV.html[k]=rest[k]; el.innerHTML=rest[k]; } });
}
// both orders on one scale. Stops that touch share one mark
addEventListener('resize',()=>{ if(section==='plan'&&PLN&&$('#pnWay')) planWay(PLN); });
function planWay(d){
  const M=v=>v/60,all=M(d.s),q=d.asked&&{km:M(d.asked.s),seq:d.asked.seq.map(([n,v])=>[n,M(v)])},w=Math.max(700,Math.round(($('#pnWay').clientWidth||1140)/remPx())),ax=112,E=Math.max(all,q?q.km:0,1),raw=E*1.03/8,e=10**Math.floor(Math.log10(raw)),st=[1,2,5,10].map(v=>v*e).find(v=>v>=raw),max=Math.ceil(E*1.03/st)*st,X=v=>ax+v*(w-ax-24)/max, t=(x,y,z,s,c='',a='start')=>`<text x="${x.toFixed(1)}" y="${y}" font-size="${z}" class="${c}" text-anchor="${a}">${s}</text>`, num=v=>fmt(+v.toFixed(st<1?1:0));
  if(!d.stops.length){ $('#pnWay').innerHTML='<div class="s-empty" style="min-height:7.6rem">None</div>'; $('#pnTick').textContent=''; return; }
  let s=`<rect x="${ax-8}" y="4" width="${w-ax}" height="98" rx="3" style="fill:var(--track)"/><path d="M${ax-8} 102.5H${w-8}" style="stroke:var(--track-line)"/>`; for(let k=0;k<=max/st*10+.01;k++){ const x=X(k*st/10).toFixed(1); s+=`<path d="M${x} 104V${k%10?k%5?109:112:116}" style="stroke:var(${k%5?'--ln':'--lb'})"/>`; if(k%10===0) s+=`<path d="M${x} 5V102" style="stroke:var(--grid)"/>`+t(+x,131,12.5,num(k*st/10),'','middle'); }
  let tip=0; const bar=(y,name,pts,hot)=>{ s+=t(0,y+5,14.5,name,'t'); if(!pts) return; const end=X(pts[pts.length-1][1]); s+=`<path d="M${ax} ${y+1.5}H${end}" style="stroke:var(--cut)" stroke-width="7"/><path d="M${ax} ${y}H${end}" style="stroke:var(${hot?'--accent':'--g3'})" stroke-width="4.5"/>`; const G=[]; pts.forEach(([n,v])=>{ const g=G[G.length-1], x=X(v); if(g&&g.c===(n==='S'?'S':'')&&x-g.x1<20){ g.n.push(n); g.x1=x; } else if(g&&x-g.x1<20&&g.c!=='S'){ g.n.push(n); g.x1=x; } else G.push({n:[n],x0:g&&x-g.x1<20?g.x1+20:x,x1:g&&x-g.x1<20?g.x1+20:x,v,c:n==='S'?'S':''}); });
    pts.forEach(([,v],i)=>{ if(i){ const a=X(pts[i-1][1]),b=X(v); if(b-a>62) s+=t((a+b)/2,y-9,13,num(v-pts[i-1][1]),'','middle'); } });
    let right=-99; G.forEach(g=>{ const L=g.n.length>3?`${g.n[0]}\u2013${g.n[g.n.length-1]}`:g.n.join(', '), W=Math.max(19,g.n.length<2?19:L.length*6.2+12), m=Math.max((g.x0+g.x1)/2,right+W/2+1); right=m+W/2; if(hot) tip=right; s+=`<rect x="${(m-W/2).toFixed(1)}" y="${y-9.5}" width="${W}" height="19" rx="9.5" style="fill:var(${g.c?'--way-go':'--way-pin'});stroke:var(--cut)" stroke-width="2"/><text x="${m.toFixed(1)}" y="${y+4.5}" text-anchor="middle" font-size="12.5" style="font-weight:var(--w-strong);fill:var(--way-ink)">${L}</text>`; }); };
  const start=d.start?[['S',0]]:[]; bar(32,'Planned',start.concat(d.stops.map((x,i)=>[i+1,M(x.at)])),1); bar(78,'As Accepted',q?start.concat(q.seq):null); if(!q) s+=t(ax+8,83,13.5,d.stops.length<2?'':'Delivers Before a Pick Up');
  if(q){ const a=Math.max(X(Math.min(all,q.km))+14,all<=q.km?tip+5:0),b=X(Math.max(all,q.km)),y=all<=q.km?32:78,n=Math.round(q.km-all),L=n>0?`${fmt(n)} min Shorter`:`${fmt(-n)} min Longer`,c=n>0?'--ok':'--lb',m=(a+b)/2,k=L.length*4+8; if(Math.abs(n)>=1&&b-a>2*k+24) s+=`<path d="M${a} ${y-6}v12M${b} ${y-6}v12M${a} ${y}H${m-k}M${m+k} ${y}H${b}" style="stroke:var(${c})" fill="none"/><path d="M${a} ${y}l7-3v6zM${b} ${y}l-7-3v6z" style="fill:var(${c})"/><text x="${m}" y="${y+5}" text-anchor="middle" font-size="14" style="fill:var(${c});font-weight:var(--w-strong)">${L}</text>`; }
  $('#pnWay').innerHTML=`<svg class="s-way" viewBox="0 0 ${w} 136">${s}</svg>`; $('#pnTick').textContent='Minutes';
}
function planMap(d){
  const b=d.body?PLC.b.findIndex(x=>x[0]===d.body):-1, sys=b>=0?null:PLC.s.findIndex(s=>s[0]===d.sys), here=(P=PLN)=>P.stops.map((s,k)=>({s,k})).filter(({s})=>b>=0?s.body===d.body:s.sys===d.sys&&!s.body&&s.i!=null), at0=d.start&&b>=0&&d.start.body===d.body?d.start:null, key=here().map(x=>x.k+x.s.id).join()+(at0?at0.name:''); const sec=$('#pnMap');
  if(b<0&&sys<0){ $('#pnBt').textContent='Map'; $('#pnBr').textContent=''; if(!sec.querySelector('.s-empty')) sec.innerHTML='<div class="s-empty" style="position:absolute;inset:0">No Place Yet</div>'; return; }
  const u=b>=0?PLC.b[b][3]*1000:0, count=PLC.p.reduce((a,p)=>a+(p[1]===(b>=0?b:-1-sys)),0); $('#pnBt').textContent=b>=0?d.body:`${PLC.s[sys][1]}, Space`; $('#pnBr').textContent=b>=0?`Radius ${fmt(PLC.b[b][3])} km${PLC.b[b][4]?`, Turn ${PLC.b[b][4]} h`:''}, ${fmt(count)} Places`:`${fmt(count)} Places`;
  if(!PLV.map){ const ids=PLC.p.reduce((a,p,i)=>{ if(p[1]===(b>=0?b:-1-sys)&&(b<0||Math.hypot(p[3],p[4],p[5])<u*1.02)) a.push(i); return a; },[]);
    PLV.map=mapNew(sec,{body:b>=0?b:null,sys:b>=0?null:sys,view:PLV.view,ids:()=>ids,dots:true,top:b>=0,ruler:b>=0,lens:b>=0,pick:openPlace,route:()=>{ const P=PLN, U=b>=0?u:PLC.p.reduce((a,p)=>p[1]===-1-sys?Math.max(a,Math.hypot(p[3],p[4])):a,1), S=b>=0&&P.start&&P.start.body===P.body?[{p:P.start.xyz.map(v=>v/u),s:'S',c:'--m-go',n:P.start.name,i:P.start.i}]:[];
      return {pts:S.concat(here(P).map(({s,k})=>({p:s.xyz.map(v=>v/U),s:String(k+1),c:k?'--m-pin':'--m-next',n:s.name,i:s.i})))}; }}); PLV.on=null; }
  if(PLV.on!==key){ PLV.on=key; if(b>=0){ const m=vUnitMean((at0?[at0]:[]).concat(here().map(x=>x.s)).map(s=>vUnit(s.xyz))), [la,lo]=llOf(Math.hypot(...m)<.05?d.stops[0].xyz:m); Object.assign(PLV.view,{la:Math.max(-75,Math.min(75,la)),lo,z:1,t:null}); } else Object.assign(PLV.view,{la:38,lo:-90,z:1,t:null}); }
  PLV.map.draw();
}
document.addEventListener('click',e=>{
  if(section!=='plan'||!PLN) return; const t=k=>e.target.closest(`[data-${k}]`), done=r=>{ PLV.err=r; if(r) planDraw(); }; let b;
  if(b=t('pnp')){ e.preventDefault(); if(b.dataset.pnp!=='null') openPlace(+b.dataset.pnp); }
  else if(b=t('pnset')){ const m=PLN.open.find(x=>x.mission===b.dataset.pnset); PL.pick={mission:m.mission,title:m.title}; gotoSec('places'); const q=$('#plQ'); if(q) q.focus(); }
  else if(b=t('pnrm')){ const id=b.dataset.pnrm; sureAsk({t:'Remove From Plan?',n:b.closest('.s-ct').querySelector('[data-pnp]').title,go:'Remove'},()=>plnDo({do:'remove',id}).then(done)); }
  else if(b=t('pnun')){ const mission=b.dataset.pnun; sureAsk({t:'Remove Place?',n:b.closest('.s-ct').querySelector('[data-pnp]').title,go:'Remove'},()=>plnDo({do:'unset',mission}).then(done)); }
  else if(t('planback')){ PLV.look=null; gotoSec(SECTIONS[PLV.back]?PLV.back:'next'); }
  else if(t('pnlook')){ PLV.look=null; PLV.shape=''; planDraw(); }
  else if(t('pnorder')){ PLV.order=!PLV.order; planDraw(); const q=$('[data-pnorder]'); if(q) q.focus(); }
  else if(t('pnshort')) sureAsk({t:'Use the Shortest Order?',b:'Your own order is replaced.',lost:1,go:'Shortest Order'},()=>plnDo({do:'shortest'}).then(done));
  else if(b=t('pnmv')){ const k=+b.dataset.pnmv, n=k+ +b.dataset.d, ids=PLN.stops.map(s=>s.id); [ids[k],ids[n]]=[ids[n],ids[k]]; plnDo({do:'order',ids}).then(r=>{ done(r); const q=$(`[data-pnmv="${n}"][data-d="${b.dataset.d}"]`); if(q) (q.disabled?q.parentNode.querySelector('button:not([disabled])')||q:q).focus(); }); }
  else if(b=t('pnk')) plnDo({do:b.dataset.pnk==='1'?'kestrel':'kestrel_off'}).then(done);
  else if(b=t('pnz')){ if(PLV.map) PLV.map.zoom(+b.dataset.pnz); }
});
"""
