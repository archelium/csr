"""Temperature on the Places card: now, the curve over the next hours with day and night, low and high. Nyx I only.
And what can fall from the sky at a place, from the game's files.

The formula is fitted to CSR's own recordings, December 2026, game 5.0: the climate map at the place, less with height,
up and down with the sun. At places it had not seen, half of the readings were within 1.2 C and 90 % within 5 C.
The course of a day is two straight lines, measured to a thousandth of a degree: up from sunrise to 60 degrees past noon, then down.
On Hurston and microTech it misses by 7 C and more, so no other body is in sc_climate.py.
Rain and clouds are in no file and no telemetry as something that can be worked out ahead."""
import json
import math

import sc_biomes
import sc_climate

FLOOR, LOW = -11.02, -10        # C the formula goes down to, C at the bottom of the climate map
THIN = .167                     # less of it per km up
MEAN, SWING = 1.106, .222       # of the climate value: the day's middle, up and down from there
PEAK = 60                       # degrees the sun is past noon when it is hottest. Coldest is at sunrise, -90
#: what can fall on a planet: its atmosphere record has the rain or snow effect and its cloud settings have the weather map on, both
#: agree on these seven. Not a forecast. Which of the two falls at a place on Nyx I is not proven. Nothing said about the others
KINDS = {"Nyx I": "Rain or Snow", "microTech": "Rain or Snow", "Bloom": "Rain or Snow",
         "Hurston": "Rain", "ArcCorp": "Rain", "Pyro I": "Rain", "Pyro IV": "Rain"}
SKY_KM = 10                     # a place higher up is in orbit
SPREAD = 5                      # C, 90 % of the readings are closer

#: where the day stands with the sun h degrees past noon, -1 coldest to 1 hottest. The one copy both pages use
COURSE_JS = "(h=>{const y=((h+90)%%360+360)%%360,r=%d;return y<r?2*y/r-1:1-2*(y-r)/(360-r)})" % (PEAK + 90)


def course(h):
    y, rise = (h + 90) % 360, PEAK + 90
    return 2 * y / rise - 1 if y < rise else 1 - 2 * (y - rise) / (360 - rise)


def days(body, rows, radius):
    """[(middle, swing) in C or None] for the rows of a body. All None where the formula isn't proven."""
    crc, temps = sc_climate.AT.get(body, (0, ()))
    if len(temps) != len(rows) or crc != sc_biomes.check(rows):
        return [None] * len(rows)
    out = []
    for r, t in zip(rows, temps):
        k = None if t is None else (t / 10 - LOW) * math.exp(-THIN * (math.hypot(*r[3:6]) / 1000 - radius))
        out.append(None if k is None else (round(FLOOR + k * MEAN, 1), round(k * SWING, 1)))
    return out


WEATHER_CSS = r"""
.s-wx{flex:none;margin-top:.7rem;border-top:1px solid var(--l3);position:relative;padding-top:.4rem}.s-wx::before{content:"";position:absolute;left:0;top:-1px;width:1.6rem;height:3px;background:var(--accent-hi)}
.s-wx .hd{display:flex;justify-content:space-between;align-items:baseline;gap:.6rem;font-size:.93rem;white-space:nowrap}.s-wx .hd span{color:var(--lb);font-size:.86rem}.s-wx .hd span b{color:var(--tx)}
.s-wx .now{font-size:1.75rem;line-height:1.2;color:var(--accent-hi);font-weight:var(--w-strong)}.s-wx .now small{display:inline;font-size:.86rem;color:var(--lb);font-weight:400;margin-left:.35rem}
.s-wx svg{display:block;width:100%;height:6.2rem;margin-top:.2rem;font-variant-numeric:tabular-nums}
/* a low screen: a flatter picture, every row stays in sight */
@media(max-height:800px) and (min-width:1000px){.s-page .s-pld:has(.s-wx)>.s-slot{aspect-ratio:3.15}}
"""

WEATHER_JS = r"""
// ==== temperature on the place card ====
// PLC.w: row -> [the day's middle, up and down from it] in C, only where the formula is proven
const WX={spread:__SPREAD__,hours:3.2,course:__COURSE__}, wxT=(w,h)=>w[0]+w[1]*WX.course(h), wxN=v=>String(Math.round(v)).replace('-','\u2212'), wxAt=t=>{ const d=new Date(t*1000); return `${String(d.getHours()).padStart(2,'0')}:${String(d.getMinutes()).padStart(2,'0')}`; };
// what can fall at a place, '' where the files say nothing
const WXK=__KINDS__, wxKind=i=>{ const b=pBody(i); return b&&WXK[b[0]]&&Math.hypot(...pXyz(i))/1000-b[3]<__SKY__?WXK[b[0]]:''; };
const wxHas=i=>!!(PLC.w&&PLC.w[i]&&sunHour(i));
function wxCurve(i,W,H){
  const w=PLC.w[i], z=remPx(), now=Date.now()/1000, S=WX.hours*3600, N=160, P=[...Array(N+1)].map((_,q)=>{ const t=now+q/N*S, h=sunHour(i,t)[0]; return [q/N,wxT(w,h),Math.abs(h)<90,t]; }), f=12*z, t0=20*z, b=H-19*z, X=u=>5*z+u*(W-10*z), Y=v=>t0+18*z+(1-(v-w[0]+w[1])/(2*w[1]||1))*(b-t0-38*z), tx=(x,y,s,c)=>`<text x="${x.toFixed(1)}" y="${y.toFixed(1)}" text-anchor="middle" fill="var(--${c})" font-size="${f}">${s}</text>`; let s='', a=0;
  for(let q=1;q<=N;q++) if(q===N||P[q][2]!==P[a][2]){ const x=X(P[a][0]), l=X(P[q][0])-x; s+=`<rect x="${x.toFixed(1)}" y="${t0.toFixed(1)}" width="${l.toFixed(1)}" height="${(b-t0).toFixed(1)}" fill="${P[a][2]?'var(--tx)':'#000'}" opacity="${P[a][2]?.09:.22}"/>`; if(l>40*z) s+=tx(x+l/2,t0-6*z,P[a][2]?'Day':'Night','lb'); a=q; }
  const L=P.map((p,q)=>`${q?'L':'M'}${X(p[0]).toFixed(1)} ${Y(p[1]).toFixed(1)}`).join(''); s+=`<path d="${L}" fill="none" stroke="var(--accent-hi)" stroke-width="${2*z}"/>`;
  for(let q=1;q<N;q++){ const d=P[q][1]-P[q-1][1], e=P[q+1][1]-P[q][1]; if(d*e<=0&&d){ const x=X(P[q][0]), y=Y(P[q][1]); s+=`<circle cx="${x.toFixed(1)}" cy="${y.toFixed(1)}" r="${2.6*z}" fill="var(--accent-hi)"/>`+tx(Math.min(Math.max(x,16*z),W-16*z),y+(d>0?-7:15)*z,wxN(P[q][1])+'\u00b0','tx'); } }
  s+=`<circle cx="${X(0)}" cy="${Y(P[0][1]).toFixed(1)}" r="${4*z}" fill="var(--warn)"/>`;
  for(let t=Math.ceil(now/3600)*3600;t<now+S;t+=3600){ const x=X((t-now)/S); if(x>18*z&&x<W-18*z) s+=`<path d="M${x.toFixed(1)} ${b}v${4*z}" stroke="var(--lb)"/>`+tx(x,H-3*z,wxAt(t),'lb'); }
  return s;
}
function wxCard(i){
  const at=$('#plDet .s-facts'); if(!at) return; let e=$('#plWx'); if(!wxHas(i)||PL.mine){ if(e) e.remove(); return; }
  if(!e){ at.insertAdjacentHTML('afterend','<div class="s-wx" id="plWx"></div>'); e=$('#plWx'); }
  const w=PLC.w[i], sun=sunAt(i), low=wxN(w[0]-w[1]), high=wxN(w[0]+w[1]);
  e.innerHTML=`<div class="hd"><b>Temperature</b><span>Calculated</span></div><div class="hd"><b class="now">${wxN(wxT(w,sunHour(i)[0]))} \u00b0C<small>\u00b1${WX.spread}</small></b><span><b>${low} to ${high} \u00b0C</b></span><span>${sun[0]} <b>In ${inTime(sun[1])}</b></span></div><svg role="img" aria-label="Temperature, Next Hours, ${low} to ${high} \u00b0C"></svg>`;
  const g=e.lastElementChild, W=g.clientWidth, H=g.clientHeight; if(W>40&&H>40){ g.setAttribute('viewBox',`0 0 ${W} ${H}`); g.innerHTML=wxCurve(i,W,H); }
}
const wxAgain=()=>{ if(section==='places'&&PLC&&PL.i!=null&&$('#plWx')) wxCard(PL.i); };
setInterval(wxAgain,30000); addEventListener('resize',wxAgain);
""".replace("__SPREAD__", str(SPREAD)).replace("__COURSE__", COURSE_JS).replace("__KINDS__", json.dumps(KINDS)).replace("__SKY__", str(SKY_KM))
