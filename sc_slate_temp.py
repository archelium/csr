"""The temperature on Kestrel's place card: calculated now, the next hours with day and night, the day's low and high, sunset or sunrise.
And what can fall from the sky there, in one row.

Formula and numbers are CSR's (sc_csr_weather.py). A place row of /live/places carries its two numbers behind the name flag,
only where the formula is proven. Without them there is no block. What the game measures is OUTSIDE in the flight column.
The weather is CSR's list by planet, for places on the ground. No row where the game's files name nothing."""
import json

import sc_csr_weather as weather

TEMP_CSS = r"""
.tpc{display:block;margin:0 0 7px}.tpc p.n{display:flex;height:auto;gap:5px;align-items:baseline;margin:0 0 5px}.tpc p.n b{font-size:30px;line-height:28px;font-weight:700;color:var(--tx)}.tpc p.n u{text-decoration:none;font-size:13px;font-weight:600;color:var(--lb)}.tpc p.n i{margin-left:auto;font-style:normal;font-size:11.5px;font-weight:600;letter-spacing:.06em;color:var(--lb)}
.tpc svg{display:block;position:static;width:100%;height:auto;font-variant-numeric:tabular-nums}
/* the card takes the list's place, the middle of the map stays free. tps, a low screen: it goes down to the edge, the zoom keys move over for it */
.tp:not(.ph) #list{display:none}.tps .ls.sel{right:14px;bottom:12px}.tps #zoom{right:254px}.tps .ls.sel small{display:none}.tps .tpc{margin-top:6px}.tps .ls.sel dl{gap:1px 10px;margin-bottom:6px}
/* a bar standing up with the map under the ship: the card at the right like everywhere else */
.tps.tall #cap{display:none}.tps.tall .ls.sel{left:auto;width:228px;max-height:none}
/* the list beside an open map scrolls, starts under the keys and ends over a picked place's card */
.kd.br:not(.kb) #ovr #list{overflow-y:auto}.kd.tall.br:not(.kb) #ovr #list{top:147px!important;max-height:calc(100% - 215px)}.kd.tall.br.hd:not(.kb) #ovr #list{max-height:calc(100% - 300px)}.kd.tp:not(.ph):not(.kb) #ovr #list{display:none}
"""

TEMP_MODEL_JS = r"""
/* w: [the day's middle, up and down from it] in C. sun: surfSun() at the place. The hour angle follows from the time left to sunset or sunrise */
const TPK=__KINDS__,tpKind=(n,r,R)=>TPK[n]&&Math.hypot(r[3],r[4],r[5])-R<__SKY__?TPK[n]:'';
const TP={spread:__SPREAD__,hours:3.2,course:__COURSE__};
const tpHour=(s,h)=>(s.day?90:270)-s.s/(h*3600)*360, tpAt=(w,s,h)=>w[0]+w[1]*TP.course(tpHour(s,h));
const tpN=v=>String(Math.round(v)).replace('-','\u2212'), tpClock=t=>{const d=new Date(t*1000);return String(d.getHours()).padStart(2,'0')+':'+String(d.getMinutes()).padStart(2,'0')};
/* the row of /live/places a picked place belongs to. Names repeat: off(row) is how far a row is from the one picked, the nearest wins */
const tpRow=(L,n,off)=>{let b=null,m=1/0;for(const q of L||[])if(q[0]===n){const d=off?off(q):0;if(d<m){m=d;b=q}}return b};
function tpCurve(w,sun,h,now,W,H=84){
 const N=120,S=TP.hours*3600,P=[],b=H-15,X=u=>4+u*(W-8),Y=v=>18+(1-(v-w[0]+w[1])/(2*w[1]||1))*(b-37),t=(x,y,s,c)=>`<text x="${x.toFixed(1)}" y="${y.toFixed(1)}" text-anchor="middle" fill="var(--${c})" font-size="12" font-weight="${c==='tx'?700:400}">${s}</text>`;let a=0,o=`<rect width="${W}" height="${b}" rx="3" fill="#07090b"/>`;
 for(let q=0;q<=N;q++){const at=now+q/N*S,s=sun(at);P.push([q/N,tpAt(w,s,h),s.day])}
 for(let q=1;q<=N;q++)if(q===N||P[q][2]!==P[a][2]){if(P[a][2])o+=`<rect x="${(a?X(P[a][0]):0).toFixed(1)}" width="${((q===N?W:X(P[q][0]))-(a?X(P[a][0]):0)).toFixed(1)}" height="${b}" fill="#cdd9e5" opacity=".15"/>`;a=q}
 o+=`<path d="${P.map((p,q)=>(q?'L':'M')+X(p[0]).toFixed(1)+' '+Y(p[1]).toFixed(1)).join('')}" fill="none" stroke="var(--ac)" stroke-width="2"/>`;
 for(let q=1;q<N;q++){const d=P[q][1]-P[q-1][1],e=P[q+1][1]-P[q][1];if(d*e<=0&&d)o+=t(Math.min(Math.max(X(P[q][0]),14),W-14),Y(P[q][1])+(d>0?-5:14),tpN(P[q][1])+'\u00b0','tx')}
 o+=`<circle cx="${X(0)}" cy="${Y(P[0][1]).toFixed(1)}" r="4" fill="#fff"/>`;
 for(let at=Math.ceil(now/3600)*3600;at<now+S;at+=3600){const x=X((at-now)/S);if(x>16&&x<W-16)o+=`<path d="M${x.toFixed(1)} ${b}v3" stroke="var(--lb)"/>`+t(x,H-1,tpClock(at),'lb')}
 return`<svg viewBox="0 0 ${W} ${H}" aria-hidden="true">${o}</svg>`}
""".replace("__SPREAD__", str(weather.SPREAD)).replace("__COURSE__", weather.COURSE_JS).replace("__KINDS__", json.dumps(weather.KINDS)).replace("__SKY__", str(weather.SKY_KM))

TEMP_JS = r"""
/* ---------- temperature and possible weather on the place card: [the block, its rows], empty without numbers for the place ---------- */
function tempCard(s,dd){
 const B=SURF_SUN[s.body];if(!B||!s.q||s.q[1]==='mk')return['',''];bodyLoad(s.body);
 const near=s.q.length===5&&PL.org?q=>{const d=surfTo(B,PL.org,surfUnit(q.slice(3,6)));return Math.hypot(d.km*Math.sin(d.b*R2)-s.q[2],d.km*Math.cos(d.b*R2)-s.q[3])}:null,r=s.q.length>5?s.q:tpRow(PLCN[s.body],s.n,near);if(!r)return['',''];
 const k=tpKind(s.body,r,B.r),fall=k?dd('Possible Weather',k):'';if(r.length<9)return['',fall];
 /* a new picture every half minute, the card isn't rebuilt between */
 const u=surfUnit(r.slice(3,6)),w=[r[7],r[8]],now=Math.floor(Date.now()/3e4)*30,off=surfNow()-Date.now()/1000,sun=t=>surfSun(B,u,t+off),n=sun(now);if(!n)return['',fall];
 const W=Math.max(180,Math.min(560,(Q('#det').clientWidth||228)-24)),m=Math.round(n.s/60);
 return[`<div class="tpc"><p class="n"><b>${tpN(tpAt(w,n,B.h))}</b><u>°C ±${TP.spread}</u><i>CALCULATED</i></p>${tpCurve(w,sun,B.h,now,W,typeof mbCurve==='function'?mbCurve():84)}</div>`,
  dd('Low, High',`${tpN(w[0]-w[1])} to ${tpN(w[0]+w[1])} °C`)+fall+dd(n.day?'Sunset':'Sunrise',`${tpClock(now+n.s)}, ${m<1?'now':m<60?m+' min':Math.floor(m/60)+' h '+m%60+' min'}`)]}
"""
