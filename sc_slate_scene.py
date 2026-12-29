"""Kestrel's MAIN scene: WebGL2 kit, shaders, moving ship parts, ship, map, planets, system, figure.
Served as /live/scene.js by sc_live_files, never part of the page itself."""

SPIN_JS = r"""
/* ---- the view turned by hand ----
   yaw and pit in degrees away from the view from above, zm the distance against the default one. After the last touch it runs on a little,
   SPIN_HOLD seconds later it goes back. No returning while a finger is down. t: seconds of a clock that always runs */
const SPIN_HOLD = 6, SPIN_BACK = 1;
const spinNew = () => ({yaw: 0, pit: 0, zm: 1, vy: 0, vp: 0, down: false, at: null, home: null, h: null, el: [-95, 60], lim: [.7, 1.3]});
const spinAway = o => Math.abs(o.yaw) > .5 || Math.abs(o.pit) > .5 || Math.abs(o.zm - 1) > .01;
/* 0 at rest, 1 once it is clearly turned. Labels and the point it turns about go over on it */
const spinAmt = o => Math.min(1, (Math.abs(o.yaw) + Math.abs(o.pit) + Math.abs(o.zm - 1) * 60) / 14);
/* where a finger takes the ship: a circle in the free part of the card, the same size in every state. pads: left, right, top, bottom */
function spinHit(w, h, p) {
  const fw = w - p[0] - p[1], fh = h - p[2] - p[3];
  return {x: p[0] + fw / 2, y: p[2] + fh / 2, r: Math.max(60, Math.min(fw, fh) * .42)};
}
const spinIn = (c, q) => Math.hypot(q[0] - c.x, q[1] - c.y) <= c.r;
const spinCl = (v, l) => Math.max(l[0], Math.min(l[1], v));
function spinGrab(o, t) { o.down = true; o.vy = o.vp = 0; o.home = null; o.at = t; }
function spinDrag(o, dx, dy, dt, t) {
  const y = dx * .45, p = dy * .38, k = Math.min(1, dt * 18);
  o.yaw += y; o.pit = spinCl(o.pit + p, o.el); o.at = t;
  o.vy += (Math.max(-420, Math.min(420, y / dt)) - o.vy) * k; o.vp += (Math.max(-240, Math.min(240, p / dt)) - o.vp) * k;
}
function spinZoom(o, f, t) { o.zm = spinCl(o.zm * f, o.lim); o.home = null; o.at = t; }
/* let go. A finger that stood still before leaves no push */
function spinDrop(o, idle, t) { if (!o.down) return; o.down = false; o.at = t; if (idle > .08) o.vy = o.vp = 0; }
/* back to the default view. Takes the ship out of the finger too. false when it is there already */
function spinHome(o, t) {
  o.down = false; o.vy = o.vp = 0; o.at = null;
  if (o.home != null) return true;
  if (!spinAway(o)) { o.yaw = o.pit = 0; o.zm = 1; return false; }
  o.yaw = ((o.yaw + 180) % 360 + 360) % 360 - 180;
  o.h = [o.yaw, o.pit, o.zm]; o.home = t;
  return true;
}
/* true while the picture changes by itself */
function spinTick(o, dt, t) {
  if (o.home != null) {
    const x = Math.min(1, (t - o.home) / SPIN_BACK), e = 1 - x * x * (3 - 2 * x);
    o.yaw = o.h[0] * e; o.pit = o.h[1] * e; o.zm = 1 + (o.h[2] - 1) * e;
    if (x >= 1) { o.yaw = o.pit = 0; o.zm = 1; o.home = o.h = null; }
    return true;
  }
  if (o.down || o.at == null) return false;
  const v = Math.abs(o.vy) + Math.abs(o.vp);
  if (v > 2) {
    o.yaw += o.vy * dt; o.pit = spinCl(o.pit + o.vp * dt, o.el);
    const k = Math.exp(-dt * 3.4); o.vy *= k; o.vp *= k;
    return true;
  }
  if (t - o.at >= SPIN_HOLD) return spinHome(o, t);
  return false;
}
if (typeof module !== 'undefined') module.exports = {spinNew, spinAway, spinAmt, spinHit, spinIn, spinGrab, spinDrag, spinZoom, spinDrop, spinHome, spinTick, SPIN_HOLD, SPIN_BACK};
"""

SCENE_JS = r"""
/* ---- WebGL2 kit ---- */
(()=>{
/* small WebGL2 kit and the shaders of the scene. World: x right, y up, z ahead. 1 = half the ship's length, ground at y 0 */
'use strict';
const V={sub:(a,b)=>[a[0]-b[0],a[1]-b[1],a[2]-b[2]],add:(a,b)=>[a[0]+b[0],a[1]+b[1],a[2]+b[2]],mul:(a,s)=>[a[0]*s,a[1]*s,a[2]*s],dot:(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2],cross:(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],norm:a=>{const l=Math.hypot(a[0],a[1],a[2])||1;return[a[0]/l,a[1]/l,a[2]/l]},mix:(a,b,t)=>a.map((x,i)=>x+(b[i]-x)*t)};
const M4={/* a turn and a place */quat:([x,y,z,w],p)=>new Float32Array([1-2*(y*y+z*z),2*(x*y+z*w),2*(x*z-y*w),0,2*(x*y-z*w),1-2*(x*x+z*z),2*(y*z+x*w),0,2*(x*z+y*w),2*(y*z-x*w),1-2*(x*x+y*y),0,p[0],p[1],p[2],1]),mul:(a,b)=>{const o=new Float32Array(16);for(let c=0;c<4;c++)for(let r=0;r<4;r++)o[c*4+r]=a[r]*b[c*4]+a[4+r]*b[c*4+1]+a[8+r]*b[c*4+2]+a[12+r]*b[c*4+3];return o},
 cam:(e,t,fov,asp,n,f,ox,oy)=>{const F=V.norm(V.sub(t,e)),R=V.norm(V.cross([0,1,0],F)),U=V.cross(F,R),k=1/Math.tan(fov/2),v=new Float32Array([R[0],U[0],F[0],0,R[1],U[1],F[1],0,R[2],U[2],F[2],0,-V.dot(R,e),-V.dot(U,e),-V.dot(F,e),1]),p=new Float32Array([k/asp,0,0,0,0,k,0,0,ox,oy,(f+n)/(f-n),1,0,0,-2*f*n/(f-n),0]);return{vp:M4.mul(p,v),R,U,F,e}},
 rigid:(yaw,s,p)=>{const c=Math.cos(yaw)*s,d=Math.sin(yaw)*s;return new Float32Array([c,0,-d,0,0,s,0,0,d,0,c,0,p[0],p[1],p[2],1])},
 pt:(m,p)=>{const w=m[3]*p[0]+m[7]*p[1]+m[11]*p[2]+m[15];return[(m[0]*p[0]+m[4]*p[1]+m[8]*p[2]+m[12])/w,(m[1]*p[0]+m[5]*p[1]+m[9]*p[2]+m[13])/w,w]}};
const HEAD='#version 300 es\nprecision highp float;\n';
const NOISE=`float h1(float n){return fract(sin(n*127.1)*43758.5453);}float h2(vec2 p){return fract(sin(dot(p,vec2(127.1,311.7)))*43758.5453);}
float vn(vec3 p){vec3 i=floor(p),f=fract(p);f=f*f*(3.-2.*f);float n=dot(i,vec3(1.,57.,113.));return mix(mix(mix(h1(n),h1(n+1.),f.x),mix(h1(n+57.),h1(n+58.),f.x),f.y),mix(mix(h1(n+113.),h1(n+114.),f.x),mix(h1(n+170.),h1(n+171.),f.x),f.y),f.z);}
float ln(float x,float w){float d=abs(x),e=fwidth(x);return 1.-smoothstep(w*e,(w+1.)*e,d);}`;
const SH={};
/* ---- ground: map, rings, compass, hull ring, exposed side ---- */
SH.ground=[HEAD+`in vec3 aP;uniform mat4 uVP;uniform float uS;out vec2 vP;void main(){vP=aP.xz*uS;gl_Position=uVP*vec4(vP.x,0.,vP.y,1.);}`,
HEAD+NOISE+`in vec2 vP;out vec4 o;uniform vec3 uBg,uLn,uHot,uHullC,uEye;uniform vec2 uRot,uOff;uniform float uKm,uStep,uMR,uHull,uT,uMap,uRing,uYaw,uLock,uBeat;uniform vec4 uEx;uniform vec3 uQ,uQc;uniform float uPad,uFd,uMis,uPs,uLt,uTd;uniform sampler2D uTx;uniform float uTa,uRk;uniform vec3 uCen,uE,uN;uniform vec4 uSun;uniform float uBrk,uRun,uRunF;uniform vec3 uTyp;`+BODY_GLSL+`
const float P=3.14159265;float ang2(float a){return mod(a,2.*P);}float ang(float a){return abs(mod(a+P,2.*P)-P);}
void main(){float r=length(vP),a=atan(vP.x,vP.y),rp=r/uPs;/* rp: the pad, smaller on foot */if(r>uMR*1.06)discard;vec2 q=vec2(vP.x*uRot.x+vP.y*uRot.y,-vP.x*uRot.y+vP.y*uRot.x);
 float px=fwidth(r),edge=1.-smoothstep(uMR-px,uMR+px,r),dist=length(uEye.xz-vP),haze=exp(-max(0.,dist-8.)*.055);
 vec3 c=uBg*(1.15-.75*smoothstep(0.,uMR,r));float al=.96*edge;
 /* the surface under the map: from kilometres around the fixed middle to a direction */
 vec2 km=q*uKm+uOff;float kd=max(length(km),1e-4),an=kd/uRk;vec3 sp=uCen*cos(an)+(uE*km.x+uN*km.y)/kd*sin(an),sf=bodyCalm(bodyAt(uTx,sp))*.72*(uSun.w>.5?mix(.62,1.,smoothstep(-.14,.4,dot(sp,uSun.xyz))):1.);/* dark ground lifted, snow in the sun held back: lines and names stay readable */sf*=mix(1.7,.42,smoothstep(.06,.5,dot(sf,vec3(.3,.59,.11))));sf=-log(1.-min(sf,.92))*.8;c=mix(c,sf*(1.-.55*smoothstep(uMR*.35,uMR,r)),uTa)*edge;
 /* grid in kilometres, it runs under the ship */
 vec2 g=(q*uKm+uOff)/uStep*2.;vec2 gf=abs(fract(g-.5)-.5)/fwidth(g);float gl=(1.-min(min(gf.x,gf.y),1.))*.16;c+=uLn*gl*edge*uMap*smoothstep(1.6,2.9,rp)*haze;
 float k=r*uKm/uStep,kr=abs(fract(k-.5)-.5)/fwidth(k),rr=1.-smoothstep(.6,1.7,kr);c+=uLn*rr*.42*step(2.72,rp)*edge*uMap*(.55+.45*haze);
 /* rim */
 c+=uLn*(ln(r-uMR,.9)*1.1+ln(r-uMR*1.03,.4)*.4)*uMap;al=max(al,ln(r-uMR*1.03,.4)*.5*uMap);
 /* the pad: compass ticks turn with the map */
 float b=atan(q.x,q.y)/P*180.,t5=abs(fract(b/5.-.5)-.5)*5.*P/180.*rp,t30=abs(fract(b/30.-.5)-.5)*30.*P/180.*rp;float pp=px/uPs,w=max(pp,.004);
 float tick=(1.-smoothstep(w*.6,w*1.6,t5))*step(2.30,rp)*step(rp,2.37)*.6+(1.-smoothstep(w,w*2.2,t30))*step(2.24,rp)*step(rp,2.42)*1.2;c+=uLn*tick*uPad;c+=uLn*ln(rp-2.30,.5)*(.2+.3*uPad);
 float pad=smoothstep(2.30,1.0,rp);c+=uLn*pad*.035;
 /* hull: a ring of light, 72 segments, closed at 100 % */
 float ha=fract((a+P)/(2.*P)),seg=fract(ha*72.),gap=smoothstep(.0,.07,seg)*smoothstep(1.,.93,seg),on=1.-smoothstep(uHull-.0015,uHull+.0015,ha),brk=0.;
 /* a lost connection: two gaps in the ring, the pieces beside them out of line */
 if(uBrk>0.){float id=floor(ha*72.),c1=abs(id-62.5),c2=abs(id-25.),h=h1(id*3.7+1.),nr=(exp(-max(0.,c1-4.)*.55)+exp(-max(0.,c2-1.5)*.8))*uBrk;brk=max(step(c1,4.1),step(c2,1.6))*uBrk;rp+=nr*(h-.42)*.17;gap*=(1.-brk)*(1.-nr*.35*h);}
 float d=abs(rp-1.66);
 float body=(1.-smoothstep(.034,.034+pp*1.5,d));c+=uHullC*body*gap*(on*2.3+.13)*uRing;c+=uHullC*on*exp(-d*9.)*.34*uRing*(1.-brk);c+=uHullC*(ln(rp-1.60,.4)+ln(rp-1.72,.4))*.35*uRing*(1.-brk);
 /* a light from the end of the fill to the end of the ring */
 if(uRun>=0.){float h=uRunF+(1.02-uRunF)*uRun,t=h-ha,q=step(uRunF-.004,ha)*step(0.,t)*exp(-t*16.)*(1.-smoothstep(.85,1.,uRun));c+=uHullC*q*(body*gap*1.9+exp(-d*10.)*.30)*uRing;}
 /* the usual range of a join, a band outside the ring */
 if(uTyp.z>0.){float ty=step(uTyp.x,ha)*step(ha,uTyp.y);c+=vec3(.18,.92,.47)*uTyp.z*(ty*(1.-smoothstep(.010,.010+pp*1.5,abs(rp-1.795)))*.75+(1.-smoothstep(.0016,.0030,min(abs(ha-uTyp.x),abs(ha-uTyp.y))))*step(1.745,rp)*step(rp,1.86)*1.1);}
 float qk=abs(fract(ha*4.-.5)-.5)/4.*2.*P*rp;c+=uHullC*(1.-smoothstep(pp*.7,pp*1.8,qk))*step(1.74,rp)*step(rp,1.80)*1.2*uRing;
 /* quantum drive: outer band spool, inner band calibration, both from the nose clockwise */
 if(uQ.z>0.){float qa=fract(ang2(a-uYaw)/(2.*P));for(int i=0;i<2;i++){float v=i==0?uQ.x:uQ.y,rc=i==0?2.12:1.95,wd=i==0?.055:.035,d2=abs(rp-rc),b2=1.-smoothstep(wd,wd+pp*1.5,d2),n=i==0?48.:96.,sg=fract(qa*n),gp=smoothstep(0.,.08,sg)*smoothstep(1.,.92,sg),o2=1.-smoothstep(v-.0015,v+.0015,qa);c+=(i==0?uQc:mix(uQc,vec3(1.),.65))*uQ.z*(b2*gp*(o2*1.7+.10)+o2*exp(-d2*10.)*.22);}}
 /* missile lock: rings close in from all sides, the direction is not sent */
 if(uMis>0.){for(int i=0;i<3;i++){float q=fract(uT*.9+float(i)/3.),rr=mix(5.6,1.9,q*q),d=abs(r-rr);c+=vec3(1.,.13,.17)*uMis*(exp(-d*d*260.)*1.5+exp(-d*7.)*.25)*smoothstep(0.,.2,q)*smoothstep(1.,.85,q);}}
 /* light and shadow of the ship */
 c*=1.-.62*exp(-rp*rp*1.7);c+=uHullC*exp(-rp*rp*.55)*.05*uRing;
 /* landing lights on the ground, dust when the gear touches */
 if(uLt>.01){float dl=ang(a-uYaw);c+=vec3(.92,.96,1.)*uLt*(1.-smoothstep(.08,.40,dl))*smoothstep(.7,1.3,r)*exp(-max(0.,r-1.3)*.85)*.34*edge;}
 if(uTd>0.&&uTd<1.){float r0=mix(.5,2.25,1.-pow(1.-uTd,2.2)),q=(rp-r0)/.13;c+=uLn*(exp(-q*q)*1.1+smoothstep(r0,r0-.9,rp)*step(rp,r0)*.0)*(1.-uTd)*(1.-uTd)*1.5;}
 /* the side without a shield: short, at the ship */
 for(int i=0;i<4;i++){float e=i==0?uEx.x:i==1?uEx.y:i==2?uEx.z:uEx.w;if(e<=0.)continue;float da=ang(a-uYaw-float(i)*P*.5),in1=1.-smoothstep(.66,.70,da);float f=(rp-1.80)/.40,bar=smoothstep(0.,.03,f)*(1.-smoothstep(.25,1.,f)),ch=fract(f*3.4+da*1.1-uT*.9),s=smoothstep(.0,.08,ch)*smoothstep(.55,.45,ch);
  c+=vec3(1.,.16,.2)*in1*bar*(.22+1.5*s*(1.-f))*e;c+=vec3(1.,.2,.24)*(ln(da-.68,.7)*step(1.78,rp)*step(rp,2.2)*(1.-f)*1.4+in1*ln(rp-1.80,1.)*1.8)*e;}
 c+=vec3(.2,1.,.55)*uLock*(ln(rp-2.30,1.4)*1.7+exp(-abs(rp-2.30)*14.)*.3);
 o=vec4(c,al)*uFd;}`];
/* ---- ship: solid hologram, opens round a failed part ---- */
SH.ship=[HEAD+`in vec3 aP;uniform mat4 uVP,uM;uniform vec3 uS,uO;out vec3 vW,vL;void main(){vL=aP*uS+uO;vec4 w=uM*vec4(vL,1.);vW=w.xyz;gl_Position=uVP*w;}`,
HEAD+NOISE+`in vec3 vW,vL;out vec4 o;uniform vec3 uEye,uC,uRim,uHullC;uniform float uT,uBoot,uHull,uA,uFlash,uGl;uniform vec3 uX[8];uniform float uXs[8];uniform vec4 uGn;uniform vec3 uHitP;uniform float uPw,uSw,uUn;
void main(){vec3 n=normalize(cross(dFdx(vW),dFdy(vW))),v=normalize(uEye-vW);if(dot(n,v)<0.)n=-n;float f=1.-max(0.,dot(n,v));
 float key=max(0.,dot(n,normalize(vec3(-.45,.8,-.28)))),fill=max(0.,dot(n,normalize(vec3(.8,.15,-.2)))),up=max(0.,-n.y)*exp(-vW.y*1.1);
 vec3 c=uC*(.04+1.45*pow(key,2.4)+.20*fill)*(.55+.45*smoothstep(.05,.75,vW.y))+uRim*(pow(f,2.6)*1.1+pow(key,9.)*.5)+uHullC*(up*.55+.10*exp(-vW.y*2.2)*(1.-abs(n.y)))*(1.-uUn);
 /* seen from below: a light at the eye, the ring's glow is gone */
 if(uUn>0.){float h=max(0.,dot(n,normalize(v+vec3(.25,.0,.15))));c+=uC*uUn*(.05+.62*h*h);}
 /* a second light from below and behind lifts the edges, power off leaves the outline */
 float bk=max(0.,dot(n,normalize(vec3(.35,.25,-.9))));c+=uC*bk*bk*.16;c*=mix(.46+.4*pow(f,3.),1.,uPw);
 float scan=.95+.05*sin(vW.y*170.);c*=scan;
 if(uGn.w>.01){float gd=distance(vW,uGn.xyz);c+=vec3(1.,.97,.9)*uGn.w*(exp(-gd*gd*70.)*1.5+(1.-smoothstep(.0,.012,abs(gd-.17)))*1.1);}
 /* a worn hull: hot seams, more of them the lower it is */
 float wear=clamp((.8-uHull)/.8,0.,1.);if(wear>0.){float q=vn(vL*uGl*7.)*.6+vn(vL*uGl*17.)*.4,m=abs(q-.5);c=mix(c,c*.42,smoothstep(.10,.0,m-.10*wear)*wear);c+=uHullC*(1.-smoothstep(.0,.014+.012*wear,m))*wear*1.7*(.75+.25*sin(uT*3.+q*40.));}
 float hole=0.,rim=0.;for(int i=0;i<8;i++){if(uXs[i]<=.001)continue;float d=length(gl_FragCoord.xy-uX[i].xy)/uX[i].z;float h=(1.-smoothstep(.72,1.05,d))*uXs[i];hole=max(hole,h);rim=max(rim,(1.-smoothstep(.0,.10,abs(d-1.0)))*uXs[i]);}
 float bt=vL.z*uGl;float bz=mix(-1.25,1.25,uBoot);if(bt>bz)discard;float bl=exp(-(bz-bt)*22.)*step(uBoot,.999);
 c+=uRim*bl*3.;c+=uRim*exp(-abs(bt-uSw)*20.)*1.6*step(-1.4,uSw)*step(uSw,1.4);c+=vec3(1.,.95,.9)*uFlash*(.25+f)*exp(-distance(vW,uHitP.xyz)*2.4)*2.2;
 vec3 xr=uRim*(.02+.55*pow(f,2.2));float a=mix(uA,.05+.22*f,hole);c=mix(c*a,xr*a*1.5,hole);c+=vec3(1.,.22,.2)*rim*.22*pow(f,.6);
 o=vec4(c,a);}`];
/* ---- a part inside ---- */
SH.part=[SH.ship[0],HEAD+`in vec3 vW,vL;out vec4 o;uniform vec3 uEye,uC;uniform float uP;void main(){vec3 n=normalize(cross(dFdx(vW),dFdy(vW))),v=normalize(uEye-vW);if(dot(n,v)<0.)n=-n;float l=max(0.,dot(n,normalize(vec3(-.4,.8,-.4)))),f=1.-dot(n,v);o=vec4(uC*(.35+1.1*l+.9*f*f)*uP,1.);}`];
/* ---- shield: a dome of cells. Cells go out as a side weakens, at 0 the side is open ---- */
SH.dome=[HEAD+`in vec3 aP;uniform mat4 uVP;uniform float uR,uH,uYaw;uniform vec4 uI[6];out vec3 vW,vN;out vec2 vA;void main(){float a=aP.x*6.2831853,l=aP.y*1.5;vec3 d=vec3(sin(a)*cos(l),sin(l),cos(a)*cos(l));float k=1.;for(int i=0;i<6;i++){if(uI[i].w<0.)continue;float g=acos(clamp(dot(d,uI[i].xyz),-1.,1.)),w=(g-uI[i].w*1.7)/.16;k-=.035*exp(-w*w)*max(0.,1.-uI[i].w/1.1);}
 float A=a+uYaw;vec3 e=vec3(sin(A)*cos(l),sin(l),cos(A)*cos(l));vW=vec3(e.x*uR,e.y*uH+.015,e.z*uR)*vec3(k,k,k);vN=normalize(vec3(e.x/uR,e.y/uH,e.z/uR));vA=vec2(a,l);gl_Position=uVP*vec4(vW,1.);}`,
HEAD+NOISE+`in vec3 vW,vN;in vec2 vA;out vec4 o;uniform vec3 uEye,uC;uniform vec4 uF,uI[6],uSh;uniform float uT,uSide,uBub,uK,uOff,uUp;const float P=3.14159265;
void main(){vec3 v=normalize(uEye-vW);float nv=dot(vN,v);if(nv*uSide<0.)discard;float f=pow(1.-abs(nv),2.4),a=vA.x,l=vA.y,ct=uUp*1.56;if(uUp<.999&&l>ct)discard;
 float fa=mod(a/P*2.+.5,4.),id=floor(fa),se=abs(fract(fa)-.5),val=uBub>.5?uF.x:id<.5?uF.x:id<1.5?uF.y:id<2.5?uF.z:uF.w,sk=uBub>.5?uSh.x:id<.5?uSh.x:id<1.5?uSh.y:id<2.5?uSh.z:uSh.w;
 /* cells: rows of hexagons, fewer per row towards the top */
 float row=0.,nr=36.;vec2 g=vec2(a/(2.*P)*nr+.5*mod(floor(row),2.),row),cf=fract(g)-.5,ci=floor(g);ci.x=mod(ci.x,nr);
 vec2 hq=vec2(a/(2.*P)*nr,l*nr/(2.*P)*max(.25,cos(floor(row)/11.)));vec2 hr=vec2(1.,1.7320508),ha=mod(hq,hr)-hr*.5,hb=mod(hq-hr*.5,hr)-hr*.5,hg=dot(ha,ha)<dot(hb,hb)?ha:hb;vec2 hs=abs(hg);float hd=.5-max(dot(hs,normalize(hr)),hs.x),line=1.-smoothstep(.6,1.7,hd/max(fwidth(hq.x)*.75+fwidth(hq.y)*.35,1e-4));ci=floor((hq-hg)*4.+.5);ci.x=mod(ci.x,nr*4.);
 float h=h2(ci+id*17.),lim=smoothstep(.0,.72,val)*1.06,fl=step(h,lim);float near=1.-smoothstep(.0,.13,abs(h-lim));fl*=1.-near*step(val,.9)*step(.45,fract(h*7.+uT*(1.+h*5.)));
 float top=1.-smoothstep(.95,1.38,l);vec3 col=val<.2?vec3(1.,.2,.25):val<.5?vec3(1.,.62,.2):uC;
 float seam=uBub>.5?0.:1.-smoothstep(.0,.5,(.5-se)/max(fwidth(fa),1e-4)-.8);
 float lev=.30+.70*val,al=(.018+.46*f+line*(.085+.42*f)+smoothstep(.1,.45,hd)*.012)*fl*lev*top;al+=seam*.35*lev*top*step(.02,val);
 float base=1.-smoothstep(.6,1.7,l/max(fwidth(l),1e-5)/2.);al+=base*(val>.02?.95:0.)*lev;
 vec3 c=col*al*uK;
 if(val<=.02){float rem=step(h,.16)*step(.5,fract(h*13.+uT*(.7+h*2.)));c=vec3(1.,.16,.2)*(rem*(.10+line*.55)*top+base*(.55+.45*sin(uT*7.))*step(.4,fract(a*9.))*1.3);c+=vec3(1.,.2,.22)*smoothstep(.44,.5,se)*exp(-l*1.6)*(.8+.4*sin(uT*7.));}
 if(uUp<.999){float ed=exp(-(ct-l)*16.);c+=col*ed*(1.4+line)*uK;al=max(al,ed*.5);}
 if(uOff>.5)c=col*.5*(line*.06+base*.22*step(.5,fract(a*12.)));
 vec3 d=vec3(sin(a)*cos(l),sin(l),cos(a)*cos(l));for(int i=0;i<6;i++){float t=uI[i].w;if(t<0.)continue;float gg=acos(clamp(dot(d,uI[i].xyz),-1.,1.)),w=(gg-t*1.7)/.075,w2=(gg-t*1.15)/.05,dec=max(0.,1.-t/1.1);
  float rg=(exp(-w*w)*1.5+exp(-w2*w2)*.6)*dec+exp(-gg*gg*26.)*exp(-t*5.)*3.2;c+=mix(col,vec3(1.),.55)*rg*(.35+line*1.1+f*.5)*step(.0,top)*(val>.02?1.:.25);}
 c+=col*sk*(.06+line*.35)*top*fl;
 o=vec4(c,clamp(al*.35,0.,.6));}`];
/* ---- guidance and small things: uM shape, uK look ---- */
SH.fx=[HEAD+`in vec3 aP;uniform mat4 uVP;uniform vec4 uA,uB;uniform vec3 uRt;uniform float uM;out vec2 vU;void main(){vec3 p;vU=aP.xy;
 if(uM<.5){float a=mix(uA.x,uA.y,aP.x),r=mix(uA.z,uA.w,aP.y);p=vec3(uB.x+sin(a)*r,mix(uB.y,uB.w,aP.y),uB.z+cos(a)*r);}
 else if(uM<1.5)p=uB.xyz+uRt*(aP.x-.5)*uA.x+vec3(0.,aP.y*uA.y,0.);
 else{vec2 d=uA.zw-uA.xy;vec2 n=normalize(vec2(-d.y,d.x))*uB.w;vec2 q=mix(uA.xy,uA.zw,aP.y)+n*(aP.x-.5);p=vec3(q.x,uB.y,q.y);}
 gl_Position=uVP*vec4(p,1.);}`,
HEAD+NOISE+`in vec2 vU;out vec4 o;uniform vec3 uC;uniform float uK,uAl,uT,uL;float sq(float x){return x*x;}void main(){float u=vU.x,v=vU.y,a=0.,hot=0.;
 if(uK<.5){float f=u*uL+abs(v-.5)*1.1-uT,q=fract(f),w=fwidth(f)*1.2,s=smoothstep(0.,w,q)*smoothstep(.52+w,.52,q),ld=.4+.6*u,rail=smoothstep(.10,.0,v)+smoothstep(.90,1.,v);a=(s*.95+.09)*ld+rail*.7*ld;hot=s*sq(u)*.5+rail*.15;a*=smoothstep(0.,.02,u);}
 else if(uK<1.5){a=sq(1.-v)*(.15+.75*u);}
 else if(uK<2.5){float x=abs(u-.5)*2.,core=exp(-x*x*90.),gl=exp(-x*x*8.),up=1.-smoothstep(.35,1.,v);float pu=exp(-sq((v-fract(uT*.5)*1.25)*5.))*uL;a=(core*1.3+gl*.35)*up+pu*gl*.5*up;hot=core*.8*up;a*=smoothstep(1.,.8,x);}
 else if(uK<3.5){float r=v,p=fract(uT*.5),q=fract(uT*.5+.5),e=.035;a=exp(-r*r*14.)*1.1+(exp(-sq((r-p)/e))*(1.-p)+exp(-sq((r-q)/e))*(1.-q))*.8*uL+ln(r-.42,.8)*.9;hot=exp(-r*r*60.);a*=smoothstep(1.,.9,r);}
 else if(uK<4.5){float x=abs(u-.5)*2.,q=fract(v*uL-uT),s=smoothstep(0.,.1,q)*smoothstep(.62,.5,q);a=(1.-smoothstep(.35,1.,x))*s*(.35+.65*v);hot=s*.3;}
 else if(uK<5.5){a=1.-smoothstep(.6,1.,abs(u-.5)*2.);}
 else if(uK<6.5){a=smoothstep(0.,.2,u)*smoothstep(1.,.8,u)*(ln(v-.04,1.2)+ln(v-.96,1.2)+.18);hot=a*.3;}
 else if(uK>9.5){float x=abs(u-.5)*2.,w=1.-v;a=w*w*exp(-x*x*5.)*smoothstep(1.,.75,x)*1.25;hot=w*w*w*exp(-x*x*16.);}
 else if(uK>8.5){float x=abs(u-.5)*2.;a=sq(1.-v)*smoothstep(1.,.15,x)*smoothstep(0.,.06,v)*.5;}
 else if(uK>7.5){a=ln(v-.5,.7);}
 else{float x=length(vec2(u-.5,(v-.5)))*2.;a=exp(-x*x*5.)*1.2;hot=exp(-x*x*22.);a*=smoothstep(1.,.7,x);}
 vec3 c=mix(uC,vec3(1.),clamp(hot,0.,.8))*a*uAl;o=vec4(c,clamp(a*uAl*.18,0.,.5));}`];
SH.solid=[HEAD+`in vec3 aP;uniform mat4 uVP,uM;out vec3 vW;void main(){vec4 w=uM*vec4(aP,1.);vW=w.xyz;gl_Position=uVP*w;}`,HEAD+`in vec3 vW;out vec4 o;uniform vec3 uC;void main(){vec3 n=normalize(cross(dFdx(vW),dFdy(vW)));float l=abs(dot(n,normalize(vec3(.4,.75,-.5))));o=vec4(uC*(.25+1.1*l*l),1.);}`];
SH.pts=[HEAD+`in vec3 aP;in float aA;uniform mat4 uVP;uniform float uS,uDot2;out float vA;void main(){gl_Position=uVP*vec4(aP,1.);gl_PointSize=uDot2>.5?uS:uS*aA/gl_Position.w;vA=aA;}`,HEAD+`in float vA;out vec4 o;uniform vec3 uC;uniform float uDot,uEdge;void main(){float r=length(gl_PointCoord-.5)*2.;if(uDot>.5){float d=1.-smoothstep(.75,1.,r);o=vec4(uC*d*vA*(1.-uEdge*smoothstep(.52,.7,r)),d*vA);return;}float a=exp(-r*r*5.)*vA;o=vec4(mix(uC,vec3(1.),.4)*a*3.,0.);}`];
/* ---- a whole planet: ball with a grid of 15 degrees ---- */
SH.globe=[HEAD+`in vec3 aP;uniform mat4 uVP;uniform vec3 uO;uniform float uR;out vec3 vW,vN;void main(){vN=aP;vW=aP*uR+uO;gl_Position=uVP*vec4(vW,1.);}`,HEAD+NOISE+`in vec3 vW,vN;out vec4 o;uniform vec3 uEye,uLn,uBg;uniform vec2 uRo;uniform float uAl,uTa;uniform sampler2D uTx;uniform vec4 uSun;`+BODY_GLSL+`void main(){vec3 n=normalize(vN),v=normalize(uEye-vW);float f=1.-max(0.,dot(n,v)),c=cos(uRo.y),s=sin(uRo.y);vec3 q=vec3(n.x,n.y*c-n.z*s,n.y*s+n.z*c);/* gPt() back: from the picture to the body */float la=asin(clamp(q.y,-1.,1.))*57.29578,lo=atan(q.x,-q.z)*57.29578+uRo.x;float g=0.;vec2 z=vec2(lo,la)/15.,w=fwidth(vec2(atan(n.x,-n.z)*57.29578,la))/15.;w=min(w,vec2(.2));vec2 d=abs(fract(z-.5)-.5);g=(1.-smoothstep(w.y*.6,w.y*1.6,d.y))*.8;float cl=max(.02,cos(la/57.29578));g=max(g,(1.-smoothstep(w.y*.6/cl,w.y*1.6/cl,d.x))*.8*step(.12,cl));float eq=1.-smoothstep(w.y*.9,w.y*2.2,abs(la)/15.);vec3 k=uBg*(.9+1.4*max(0.,dot(n,normalize(vec3(-.4,.7,-.6)))));
 /* the surface: the sun where its place is known, else light from the upper left */
 float ro=uRo.x/57.29578,cg=cos(ro),sg=sin(ro);vec3 p=vec3(-q.z*cg-q.x*sg,-q.z*sg+q.x*cg,q.y),t=bodyCalm(bodyAt(uTx,p));float sl=uSun.w>.5?dot(p,uSun.xyz):dot(n,normalize(vec3(-.45,.62,-.64)));t*=mix(uSun.w>.5?.34:.13,1.,smoothstep(-.2,.55,sl))*(.72+.28*max(0.,dot(n,v)));t=-log(1.-min(t,.92))*.8;/* the last step of the picture darkens, this takes it back */
 k=mix(k,t,uTa)+uLn*((g*.20+eq*.30)*(1.-.55*uTa)+pow(f,3.)*(1.15-.75*uTa));o=vec4(k*uAl,uAl);}`];
/* ---- you: the figure in its armor. Joints bend in the vertex shader, part number in the top bits of x ---- */
SH.fig=[HEAD+`in vec3 aP;uniform mat4 uVP;uniform vec3 uS,uO,uCen,uAt;uniform mat3 uKL,uKR,uHL,uHR,uEL,uER,uSL,uSR,uW,uN,uG;uniform float uFl,uYaw,uK,uFrag;out vec3 vW,vO;flat out int vPt;
const vec3 kL=vec3(-.18,.52,-.01),kR=vec3(.18,.52,-.01),hL=vec3(-.10,.93,-.02),hR=vec3(.10,.93,-.02),eL=vec3(-.28,1.17,-.04),eR=vec3(.28,1.17,-.04),sL=vec3(-.21,1.46,0.),sR=vec3(.21,1.46,0.),wst=vec3(0.,1.05,-.01),nck=vec3(0.,1.56,-.01),pv=vec3(0.,.5,0.),aL=vec3(-.2361,-.9583,-.125),aR=vec3(.2361,-.9583,-.125);
vec3 rp(vec3 p,mat3 R,vec3 c,float w){return mix(p,c+R*(p-c),w);}float h(vec3 p){return fract(sin(dot(floor(p*14.),vec3(12.9898,78.233,37.719)))*43758.5453);}
void main(){float pt=floor(aP.x/4096.);vec3 q=vec3(aP.x-pt*4096.,aP.y,aP.z)*uS+uO,p=q;vO=q;vPt=int(pt+.5);float y=q.y;
 if(pt>3.5&&pt<5.5){bool l=pt<4.5;vec3 k=l?kL:kR,hp=l?hL:hR;p=rp(p,l?uKL:uKR,k,1.-smoothstep(k.y-.05,k.y+.05,y));p=rp(p,l?uHL:uHR,hp,1.-smoothstep(hp.y-.12,hp.y+.03,y));}
 else if(pt>1.5&&pt<3.5){bool l=pt<2.5;vec3 c=l?sL:sR;float d=dot(q-c,l?aL:aR);p=rp(p,l?uEL:uER,l?eL:eR,smoothstep(.25,.35,d));p=rp(p,l?uSL:uSR,c,smoothstep(-.02,.10,d));p=rp(p,uW,wst,1.);}
 else if(pt>.5&&pt<1.5){p=rp(p,uN,nck,smoothstep(1.50,1.60,y));p=rp(p,uW,wst,1.);}else p=rp(p,uW,wst,pt>5.5?1.:smoothstep(.98,1.20,y));
 p=uG*(p-pv)+pv;p.y+=uFl;p+=uFrag*vec3(h(q)-.5,(h(q+1.7)-.2)*.6,h(q+3.1)-.5)*.16;vec3 c=p-uCen;float cy=cos(uYaw),sy=sin(uYaw);
 vW=uAt+uK*vec3(-(c.x*cy+c.z*sy),p.y,-c.x*sy+c.z*cy);gl_Position=uVP*vec4(vW,1.);}`,
HEAD+NOISE+`in vec3 vW,vO;flat in int vPt;out vec4 o;uniform vec3 uEye,uC,uRim,uHullC;uniform float uT,uDis,uGrey,uBuild,uBeat,uAl,uRed,uUn;uniform float uIn[6];float h(vec3 p){return fract(sin(dot(floor(p*18.),vec3(12.9898,78.233,37.719)))*43758.5453);}
void main(){if(vO.y>uBuild||h(vO)<uDis)discard;vec3 n=normalize(cross(dFdx(vW),dFdy(vW))),v=normalize(uEye-vW);if(dot(n,v)<0.)n=-n;float f=1.-max(0.,dot(n,v)),key=max(0.,dot(n,normalize(vec3(-.5,.75,-.5)))),fill=max(0.,dot(n,normalize(vec3(.85,.1,-.3)))),up=max(0.,-n.y)*exp(-vW.y*1.4);
 float in0=vPt<6?uIn[vPt]:0.;vec3 b=uC,rm=uRim;if(in0>.02){vec3 k=mix(vec3(1.,.60,.17),vec3(1.,.17,.2),clamp(in0-1.6,0.,1.));float w=min(1.,in0)*(.80+.20*sin(uT*4.+vO.y*6.));b=mix(b,k,w*.9);rm=mix(rm,k,w*.7);}if(vPt>5){b=uRim*.75;}
 b=mix(b,vec3(1.,.17,.2),uRed*.85);rm=mix(rm,vec3(1.,.3,.32),uRed*.8);b=mix(b,vec3(.36,.38,.40),uGrey);rm=mix(rm,vec3(.5,.52,.55),uGrey);
 vec3 c=b*(.05+1.5*pow(key,2.)+.30*fill)*(.6+.4*smoothstep(0.,1.1,vW.y))+rm*(pow(f,2.8)*.85+pow(key,10.)*.45)+uHullC*(up*.6+.10*exp(-vW.y*2.6)*(1.-abs(n.y)))*(1.-uUn)+b*uUn*.4*pow(max(0.,dot(n,v)),2.);c*=.94+.06*sin(vW.y*150.);
 if(vPt==0)c+=vec3(1.,.25,.28)*uBeat*exp(-pow(length(vO.xy-vec2(-.05,1.38))*7.,2.))*.8;float e=uBuild<2.05?smoothstep(.07,0.,uBuild-vO.y):0.;c+=uRim*e*2.6;o=vec4(c*uAl,uAl);}`];
__EMBLEM_SH__
/* ---- space: streaks run past the ship, faster with speed ---- */
SH.dust=[HEAD+`uniform mat4 uVP;uniform float uZ,uLen,uWd;out float vA;out float vH;float h(float n){return fract(sin(n*91.345)*47453.5453);}void main(){float i=float(gl_VertexID/6);int k=gl_VertexID%6;float u=(k==0||k==2||k==3)?-1.:1.,v=(k==0||k==1||k==4)?0.:1.;float a=h(i+.3)*6.2832,r=mix(2.4,8.5,sqrt(h(i+7.7))),L=22.,z=mod(h(i+3.1)*L-uZ*(.7+.6*h(i+5.5)),L)-8.;vec2 d=vec2(cos(a),sin(a));vec3 p=vec3(d*r+vec2(-d.y,d.x)*u*uWd,z+v*uLen);p.y=p.y*.75+.5;vH=v;vA=(1.-smoothstep(6.,13.5,z))*smoothstep(-8.,-4.,z)*(.35+.65*h(i+9.));gl_Position=uVP*vec4(p,1.);}`,HEAD+`in float vA,vH;out vec4 o;uniform vec3 uC;uniform float uAl;void main(){o=vec4(uC*vA*uAl*(1.-vH*.85),0.);}`];
/* ---- light: halve, blur, add ---- */
const FSQ=HEAD+`out vec2 vU;void main(){vec2 p=vec2(gl_VertexID==1?3.:-1.,gl_VertexID==2?3.:-1.);vU=p*.5+.5;gl_Position=vec4(p,0.,1.);}`;
SH.down=[FSQ,HEAD+`in vec2 vU;out vec4 o;uniform sampler2D uX;uniform vec2 uPx;uniform float uTh;vec3 s(vec2 d){return min(texture(uX,vU+d*uPx).rgb,vec3(12.));}void main(){vec3 c=s(vec2(0.))*4.+s(vec2(-1.,-1.))+s(vec2(1.,-1.))+s(vec2(-1.,1.))+s(vec2(1.,1.));c/=8.;float l=max(c.r,max(c.g,c.b));c*=uTh>0.?smoothstep(uTh*.4,uTh*1.8,l):1.;o=vec4(c,1.);}`];
SH.up=[FSQ,HEAD+`in vec2 vU;out vec4 o;uniform sampler2D uX;uniform vec2 uPx;uniform float uK;vec3 s(float x,float y){return texture(uX,vU+vec2(x,y)*uPx).rgb;}void main(){vec3 c=s(-2.,0.)+s(2.,0.)+s(0.,2.)+s(0.,-2.)+2.*(s(-1.,1.)+s(1.,1.)+s(1.,-1.)+s(-1.,-1.));o=vec4(c/12.*uK,1.);}`];
SH.out=[FSQ,HEAD+`in vec2 vU;out vec4 o;uniform sampler2D uX,uB;uniform vec3 uBg;uniform float uBl,uRed;float h(vec2 p){return fract(sin(dot(p,vec2(12.9898,78.233)))*43758.5453);}void main(){vec4 s=texture(uX,vU);vec3 b=texture(uB,vU).rgb;vec2 q=vU-.5;float vg=1.-dot(q,q)*.55;vec3 c=uBg*(.55+.6*(1.-length(q)*1.2))+s.rgb+b*uBl;c*=vg;c+=vec3(.5,.02,.04)*uRed*smoothstep(.35,.75,length(q));c=1.-exp(-c*1.25);c=pow(c,vec3(.94));o=vec4(c+(h(gl_FragCoord.xy)-.5)/255.,1.);}`];
class GLKit{constructor(cv){const gl=this.gl=cv.getContext('webgl2',{alpha:false,antialias:false,powerPreference:'high-performance',preserveDrawingBuffer:false});if(!gl)throw Error('no WebGL2');this.hf=!!gl.getExtension('EXT_color_buffer_float')||!!gl.getExtension('EXT_color_buffer_half_float');gl.getExtension('OES_texture_float_linear');this.P={};this.W=this.H=0;
  for(const n in SH){const p=gl.createProgram();SH[n].forEach((s,i)=>{const o=gl.createShader(i?gl.FRAGMENT_SHADER:gl.VERTEX_SHADER);gl.shaderSource(o,s);gl.compileShader(o);if(!gl.getShaderParameter(o,gl.COMPILE_STATUS))throw Error(n+' '+(i?'fs ':'vs ')+gl.getShaderInfoLog(o));gl.attachShader(p,o)});gl.bindAttribLocation(p,0,'aP');gl.bindAttribLocation(p,1,'aA');gl.linkProgram(p);if(!gl.getProgramParameter(p,gl.LINK_STATUS))throw Error(n+' link '+gl.getProgramInfoLog(p));const u={};for(let i=0;i<gl.getProgramParameter(p,gl.ACTIVE_UNIFORMS);i++){const a=gl.getActiveUniform(p,i),b=a.name.replace('[0]','');u[b]=[gl.getUniformLocation(p,a.name),a.type,a.size]}this.P[n]={p,u}}
  {const t=gl.createTexture();gl.activeTexture(gl.TEXTURE2);gl.bindTexture(gl.TEXTURE_2D,t);gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,1,1,0,gl.RGBA,gl.UNSIGNED_BYTE,new Uint8Array([0,0,0,255]));gl.activeTexture(gl.TEXTURE0);this.black=t}
  /* surface pictures of planets and moons. bt: the one on screen, it stays while the scene rests */
  this.bt=null;this.pics=new BodyPics(gl,(n,z)=>api('/api/pic?kind=body&c='+encodeURIComponent(n)+'&s='+z),()=>window.K7SC&&window.K7SC.wake(4));this.pics.still=e=>e===this.bt;
  this.none=gl.createVertexArray();const st=[];for(let i=0;i<=96;i++)st.push(i/96,0,0,i/96,1,0);this.strip=this.mesh(new Float32Array(st),null,gl.TRIANGLE_STRIP);this.quad=this.mesh(new Float32Array([-1,0,-1,1,0,-1,-1,0,1,1,0,1]),null,gl.TRIANGLE_STRIP);
  const q=[[1,0,0],[0,0,1],[-1,0,0],[0,0,-1]],oc=[];for(let i=0;i<4;i++){const a=q[i].map(x=>x*.7),b=q[(i+1)%4].map(x=>x*.7);oc.push(...a,...b,0,1,0,...b,...a,0,-1,0)}this.octa=this.mesh(new Float32Array(oc),null,gl.TRIANGLES);
  const sp=[],sv=(a,b)=>[Math.cos(a)*Math.cos(b),Math.sin(b),Math.sin(a)*Math.cos(b)];for(let j=-20;j<20;j++)for(let i=0;i<80;i++){const a=i/40*Math.PI,b=(i+1)/40*Math.PI,c=j/40*Math.PI,d=(j+1)/40*Math.PI;sp.push(...sv(a,c),...sv(b,c),...sv(b,d),...sv(a,c),...sv(b,d),...sv(a,d))}this.ball=this.mesh(new Float32Array(sp),null,gl.TRIANGLES);
  const dv=[],di=[],A=128,L=24;for(let j=0;j<=L;j++)for(let i=0;i<=A;i++)dv.push(i/A,j/L,0);for(let j=0;j<L;j++)for(let i=0;i<A;i++){const k=j*(A+1)+i;di.push(k,k+1,k+A+1,k+1,k+A+2,k+A+1)}this.dome=this.mesh(new Float32Array(dv),new Uint16Array(di),gl.TRIANGLES)}
 mesh(pos,idx,mode){const gl=this.gl,v=gl.createVertexArray();gl.bindVertexArray(v);const b=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,b);gl.bufferData(gl.ARRAY_BUFFER,pos,gl.STATIC_DRAW);gl.enableVertexAttribArray(0);gl.vertexAttribPointer(0,3,pos instanceof Uint16Array?gl.UNSIGNED_SHORT:gl.FLOAT,false,0,0);let t=0;if(idx){gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,gl.createBuffer());gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,idx,gl.STATIC_DRAW);t=idx instanceof Uint32Array?gl.UNSIGNED_INT:gl.UNSIGNED_SHORT}gl.bindVertexArray(null);return{v,t,n:idx?idx.length:pos.length/3,mode:mode==null?gl.TRIANGLES:mode}}
 use(n,U){const gl=this.gl,q=this.P[n];if(this.cur!==q){gl.useProgram(q.p);this.cur=q}if(U)this.set(U)}
 set(U){const gl=this.gl,u=this.cur.u;for(const k in U){const s=u[k];if(!s)continue;const x=U[k],l=s[0];switch(s[1]){case gl.FLOAT:s[2]>1?gl.uniform1fv(l,x):gl.uniform1f(l,x);break;case gl.FLOAT_VEC2:gl.uniform2fv(l,x);break;case gl.FLOAT_VEC3:gl.uniform3fv(l,x);break;case gl.FLOAT_VEC4:gl.uniform4fv(l,x);break;case gl.FLOAT_MAT3:gl.uniformMatrix3fv(l,false,x);break;case gl.FLOAT_MAT4:gl.uniformMatrix4fv(l,false,x);break;case gl.SAMPLER_2D:gl.uniform1i(l,x)}}}
 drop(m){this.gl.deleteVertexArray(m.v)}
 draw(m){const gl=this.gl;gl.bindVertexArray(m.v);m.t?gl.drawElements(m.mode,m.n,m.t,0):gl.drawArrays(m.mode,0,m.n)}
 /* only the triangles that did not become a moving part */
 drawR(m,r){const gl=this.gl,b=m.t===gl.UNSIGNED_INT?4:2;gl.bindVertexArray(m.v);for(const[a,n]of r)gl.drawElements(m.mode,n,m.t,a*b)}
 size(W,H){if(W===this.W&&H===this.H)return;const gl=this.gl;this.W=W;this.H=H;(this.junk||[]).forEach(f=>f());const J=this.junk=[],F=this.hf?gl.RGBA16F:gl.RGBA8,ty=this.hf?gl.HALF_FLOAT:gl.UNSIGNED_BYTE;
  const tex=(w,h)=>{const t=gl.createTexture();gl.bindTexture(gl.TEXTURE_2D,t);gl.texImage2D(gl.TEXTURE_2D,0,F,w,h,0,gl.RGBA,ty,null);for(const[k,v]of[[gl.TEXTURE_MIN_FILTER,gl.LINEAR],[gl.TEXTURE_MAG_FILTER,gl.LINEAR],[gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE],[gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE]])gl.texParameteri(gl.TEXTURE_2D,k,v);const f=gl.createFramebuffer();gl.bindFramebuffer(gl.FRAMEBUFFER,f);gl.framebufferTexture2D(gl.FRAMEBUFFER,gl.COLOR_ATTACHMENT0,gl.TEXTURE_2D,t,0);J.push(()=>{gl.deleteTexture(t);gl.deleteFramebuffer(f)});return{t,f,w,h}};
  this.res=tex(W,H);const n=Math.min(4,gl.getParameter(gl.MAX_SAMPLES)),f=gl.createFramebuffer(),c=gl.createRenderbuffer(),d=gl.createRenderbuffer();gl.bindFramebuffer(gl.FRAMEBUFFER,f);gl.bindRenderbuffer(gl.RENDERBUFFER,c);gl.renderbufferStorageMultisample(gl.RENDERBUFFER,n,F,W,H);gl.framebufferRenderbuffer(gl.FRAMEBUFFER,gl.COLOR_ATTACHMENT0,gl.RENDERBUFFER,c);gl.bindRenderbuffer(gl.RENDERBUFFER,d);gl.renderbufferStorageMultisample(gl.RENDERBUFFER,n,gl.DEPTH_COMPONENT24,W,H);gl.framebufferRenderbuffer(gl.FRAMEBUFFER,gl.DEPTH_ATTACHMENT,gl.RENDERBUFFER,d);J.push(()=>{gl.deleteFramebuffer(f);gl.deleteRenderbuffer(c);gl.deleteRenderbuffer(d)});this.ms=f;
  this.bl=[];let w=W,h=H;for(let i=0;i<6;i++){w=Math.max(2,w>>1);h=Math.max(2,h>>1);this.bl.push(tex(w,h))}}
 begin(){const gl=this.gl;gl.bindFramebuffer(gl.FRAMEBUFFER,this.ms);gl.viewport(0,0,this.W,this.H);gl.depthMask(true);gl.clearColor(0,0,0,0);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);gl.enable(gl.BLEND);gl.blendFunc(gl.ONE,gl.ONE_MINUS_SRC_ALPHA);gl.enable(gl.DEPTH_TEST);gl.depthFunc(gl.LEQUAL);gl.disable(gl.CULL_FACE)}
 end(U){const gl=this.gl,W=this.W,H=this.H,B=this.bl;gl.bindFramebuffer(gl.READ_FRAMEBUFFER,this.ms);gl.bindFramebuffer(gl.DRAW_FRAMEBUFFER,this.res.f);gl.blitFramebuffer(0,0,W,H,0,0,W,H,gl.COLOR_BUFFER_BIT,gl.NEAREST);gl.bindFramebuffer(gl.READ_FRAMEBUFFER,this.ms);gl.invalidateFramebuffer(gl.READ_FRAMEBUFFER,[gl.COLOR_ATTACHMENT0,gl.DEPTH_ATTACHMENT]);
  gl.disable(gl.DEPTH_TEST);gl.disable(gl.BLEND);gl.bindVertexArray(this.none);gl.activeTexture(gl.TEXTURE0);let s=this.res;const pass=(d,t)=>{gl.bindFramebuffer(gl.FRAMEBUFFER,d?d.f:null);gl.viewport(0,0,d?d.w:W,d?d.h:H);gl.bindTexture(gl.TEXTURE_2D,t.t);gl.drawArrays(gl.TRIANGLES,0,3)};
  this.use('down',{uX:0});for(let i=0;i<B.length;i++){this.set({uPx:[1/s.w,1/s.h],uTh:i?0:.75});pass(B[i],s);s=B[i]}
  this.use('up',{uX:0});gl.enable(gl.BLEND);gl.blendFunc(gl.ONE,gl.ONE);for(let i=B.length-1;i>0;i--){this.set({uPx:[.5/B[i].w,.5/B[i].h],uK:.85});pass(B[i-1],B[i])}
  gl.disable(gl.BLEND);this.use('out',Object.assign({uX:0,uB:1},U));gl.activeTexture(gl.TEXTURE1);gl.bindTexture(gl.TEXTURE_2D,B[0].t);gl.activeTexture(gl.TEXTURE0);pass(null,this.res)}}

/* Moves the parts of a ship. No WebGL in here.
   MOTION data: clips [{kind,label,sec}], joints [{name,parent,pivot,clip,u[],q[],s[]}], parts [{joint,i:[first index,count],v:[first vertex,count]}]
   A joint: p' = parent( q*(p-pivot) + pivot + slide ). Parents always come before their children. */
(function(g){
const rot=(q,m,o)=>{const[x,y,z,w]=q;m[o]=1-2*(y*y+z*z);m[o+1]=2*(x*y+z*w);m[o+2]=2*(x*z-y*w);m[o+3]=0;m[o+4]=2*(x*y-z*w);m[o+5]=1-2*(x*x+z*z);m[o+6]=2*(y*z+x*w);m[o+7]=0;m[o+8]=2*(x*z+y*w);m[o+9]=2*(y*z-x*w);m[o+10]=1-2*(x*x+y*y);m[o+11]=0;m[o+15]=1};
/* pose: clip index -> 0 stowed / closed .. 1 deployed / open. Returns one column-major mat4 per joint */
g.shipPose=(M,pose,out)=>{const n=M.joints.length,A=out||new Float32Array(n*16),L=new Float32Array(16);
 for(let k=0;k<n;k++){const j=M.joints[k],U=j.u,t=j.clip==null?0:Math.min(1,Math.max(0,pose[j.clip]||0));let i=0;while(i<U.length-2&&U[i+1]<=t)i++;const b=Math.min(i+1,U.length-1),f=b>i?Math.min(1,Math.max(0,(t-U[i])/(U[b]-U[i]))):0;
  let q=j.q[i].map((x,r)=>x+(j.q[b][r]-x)*f);const l=Math.hypot(...q);q=q.map(x=>x/l);const s=j.s?j.s[i].map((x,r)=>x+(j.s[b][r]-x)*f):[0,0,0],p=j.pivot;
  rot(q,L,0);for(let r=0;r<3;r++)L[12+r]=p[r]+s[r]-(L[r]*p[0]+L[4+r]*p[1]+L[8+r]*p[2]);
  const o=k*16;if(j.parent<0)A.set(L,o);else{const a=j.parent*16;for(let c=0;c<4;c++)for(let r=0;r<4;r++)A[o+c*4+r]=A[a+r]*L[c*4]+A[a+4+r]*L[c*4+1]+A[a+8+r]*L[c*4+2]+A[a+12+r]*L[c*4+3]}}
 return A};
})(typeof window==='undefined'?globalThis:window);

__SPIN__
/* The scene. Reads S (what is asked for), eases A (what is on screen). The page around it sets S and calls SC.wake(). */
(()=>{
const $=s=>document.querySelector(s),RAD=Math.PI/180,TAU=Math.PI*2,cl=(x,a,b)=>x<a?a:x>b?b:x,wrap=d=>((d+540)%360+360)%360-180,ss=(a,b,x)=>{x=cl((x-a)/(b-a),0,1);return x*x*(3-2*x)};
/* ---- colors: red, amber and green are the same in all ---- */
const VIO=[.50,.36,1],RED=[1,.17,.2],AMB=[1,.60,.17],GRN=[.18,.92,.47],PAL={
 STEEL:{bg:[.017,.019,.023],ln:[.46,.52,.60],body:[.70,.75,.82],rim:[1,1,1],sh:[.12,.38,1],css:{bg:'#0b0d10',tx:'#f6f8fa',lb:'#96a0ab',ln:'#333a42',ac:'#c9d3de',pn:'rgba(18,21,25,.76)'}}};
const KC={habitation:[.3,.8,.9],science:[.70,.50,1],extraction:[1,.66,.25],agriculture:[.35,.9,.55],logistics:[.5,.78,.85],compound:[1,.5,.55],surveyance:[.9,.82,.3],xs:[.6,.68,.72],security:[.4,.58,1],construction:[.85,.6,.35],cache:[.78,.42,.47]};
const FN={powerplants:'POWER PLANT FAILURE',shield_generators:'SHIELD GENERATOR FAILURE',coolers:'COOLER FAILURE',engines:'THRUSTER FAILURE'},SD=['FRONT','RIGHT','REAR','LEFT'];
const SP0=spinNew();let T0c=0;/* its own clock: a finger on the ship counts while the scene rests */
/* ---- what is asked for (S) and what is on screen (A) ---- */
const S={ship:'',hull:100,sh:[100,100,100,100],fail:{},hd:16,km:24,near:false,cv:0,pal:'STEEL',view:'ground',route:null,places:[],off:false,vtol:0,guns:0,msl:0,unk:false,pin:{},shape:null,landed:false,spool:0,calib:0,q:false,qs:0,sys:'nyx',at:null,to:null,zoom:1,gun:null,speed:0,port:false,br:null,byaw:0,bz:12,pan:[0,0],sc:[0,0],sz:1,body:'Nyx I',gy:0,gp:20,gz:1,sel:null,all:[],foot:false,eva:false,fig:'heavy_none',inj:[0,0,0,0,0,0],hp:100,bpm:72,life:'ok',lifeAt:0,ship0:null,shipHd:0,mis:false,nopos:false,rad:0,gear:0,wings:1,doors:0,lights:true,pow:true,thr:0,bst:false,qon:0,dusk:0},
 A={hull:1,sh:[1,1,1,1],hd:16,vel:0,cv:0,nu:0,km:6.4,fx:{},fix:{},lock:0,ex:[0,0,0,0],flash:0,flashAt:[0,0,0],red:0,boot:0,hits:[],shk:0,sk:[0,0,0,0],U:[0,0],pw:1,gd:1,jp:0,sy:0,rt:0,so:0,ld:0,qv:0,sp:0,ca:0,qs:0,T:[0,0],bw:0,gl:0,bz:12,pan:[0,0],sc:[0,0],sz:1,gy:0,gp:20,gz:1,ft:0,hp:1,inj:[0,0,0,0,0,0],fall:0,red:0,redF:0,grey:0,dis:0,bld:2.1,mis:0,np:0,ev:0,ph:0,fm:0,up:1,pwL:1,pb:1,sw:9,lt:0,th:0,bo:0,td:0,mv:{},clk:0,liveAt:0,swy:0,Ud:[0,0],kq:0},T0=50*RAD;
A.U=[-24*Math.sin(T0),-24*Math.cos(T0)];
let P=PAL.STEEL,K,cv,ov,g2,W=0,H=0,D=1,Q=0,wake=2,T=0,parts=[],MESHES={},WAIT={},BAD={},INFO={},NOI={n:'',faces:'None',c:{}},inf=k=>INFO[k]||NOI,STARS=window.STARMAP_K||{},api=p=>p;
/* figures: the page merges the pieces you wear into one mesh {pos, idx, q, nv} with the middle of each body part. x carries the part in its top 4 bits */
const FIGS={};
function figAdd(k,cen,o){const m=Object.assign(K.mesh(o.pos,o.idx),{q:o.q,cen,fr:[]});for(let i=0;i<=12;i++)m.fr.push(figFrame(o.pos,o.nv,o.q,i/12));for(const f in FIGS)if(f!==S.fig&&f!==k){K.drop(FIGS[f]);delete FIGS[f]}FIGS[k]=m;wake=3}
/* joints of the standing pose, from Kestrel (lifePose). f 0 stands, 1 lies on the side */
const LP={knL:[-.18,.52,-.01],knR:[.18,.52,-.01],hpL:[-.10,.93,-.02],hpR:[.10,.93,-.02],elL:[-.28,1.17,-.04],elR:[.28,1.17,-.04],shL:[-.21,1.46,0],shR:[.21,1.46,0],ws:[0,1.05,-.01],nk:[0,1.56,-.01],pv:[0,.5,0]},LPA={L:[-.2361,-.9583,-.1250],R:[.2361,-.9583,-.1250]},LPOSE={knL:[105,80],knR:[100,55],hpL:[25,75,40],hpR:[20,40,4],elL:[20,45],elR:[15,30],shL:[15,55,62],shR:[10,140,-5],ws:[32,30,0],nk:[38,25,-38]},lrx=a=>{const c=Math.cos(a),s=Math.sin(a);return[1,0,0,0,c,s,0,-s,c]},lrz=a=>{const c=Math.cos(a),s=Math.sin(a);return[c,s,0,-s,c,0,0,0,1]},lmm=(A,B)=>{const o=[];for(let c=0;c<3;c++)for(let r=0;r<3;r++){let s=0;for(let k=0;k<3;k++)s+=A[k*3+r]*B[c*3+k];o[c*3+r]=s}return o},lmix=(a,b,t)=>a+(b-a)*t;
function pose(f,ev){const k=ss(0,.42,f),d=ss(.3,1,f),X=LPOSE,fl=(a,e)=>lmix(lmix(0,a[0],k),a[1],d)+(e||0)*ev,P={},r=RAD;P.knL=lrx(-r*fl(X.knL,34));P.knR=lrx(-r*fl(X.knR,20));P.hpL=lmm(lrx(r*fl(X.hpL,22)),lrz(r*(X.hpL[2]*d-6*ev)));P.hpR=lmm(lrx(r*fl(X.hpR,8)),lrz(r*(X.hpR[2]*d+6*ev)));P.elL=lrx(r*fl(X.elL,34));P.elR=lrx(r*fl(X.elR,28));P.shL=lmm(lrx(r*fl(X.shL,14)),lrz(r*(X.shL[2]*d-24*ev)));P.shR=lmm(lrx(r*fl(X.shR,20)),lrz(r*(X.shR[2]*d+26*ev)));P.ws=lmm(lrx(-r*fl(X.ws,7)),lrz(r*X.ws[2]*d));P.nk=lmm(lrx(-r*fl(X.nk,-6)),lrz(r*X.nk[2]*d));P.g=lmm(lrz(-r*(90*d+5*ev)),lrx(-r*9*ev));return P}
function lrot(p,R,c,w){if(w<=0)return p;const x=p[0]-c[0],y=p[1]-c[1],z=p[2]-c[2],q=[R[0]*x+R[3]*y+R[6]*z,R[1]*x+R[4]*y+R[7]*z,R[2]*x+R[5]*y+R[8]*z];return[0,1,2].map(i=>lmix(p[i],q[i]+c[i],w))}
function bend(pt,q,P){let p=q;const y=q[1];if(pt>3&&pt<6){const s=pt===4?'L':'R',k=LP['kn'+s],h=LP['hp'+s];p=lrot(p,P['kn'+s],k,1-ss(k[1]-.05,k[1]+.05,y));p=lrot(p,P['hp'+s],h,1-ss(h[1]-.12,h[1]+.03,y))}else if(pt>1&&pt<4){const s=pt===2?'L':'R',a=LPA[s],c=LP['sh'+s],d=(q[0]-c[0])*a[0]+(q[1]-c[1])*a[1]+(q[2]-c[2])*a[2];p=lrot(p,P['el'+s],LP['el'+s],ss(.25,.35,d));p=lrot(p,P['sh'+s],c,ss(-.02,.10,d));p=lrot(p,P.ws,LP.ws,1)}else if(pt===1){p=lrot(p,P.nk,LP.nk,ss(1.5,1.6,y));p=lrot(p,P.ws,LP.ws,1)}else p=lrot(p,P.ws,LP.ws,pt>5?1:ss(.98,1.2,y));return lrot(p,P.g,LP.pv,1)}
/* floor and middle of a pose from a sample of the points */
function figFrame(ps,nv,q,f){const P=pose(f,0),lo=[9,9,9],hi=[-9,-9,-9];for(let i=0;i<nv;i+=Math.max(7,Math.ceil(nv/700))){const x=ps[i*3],p=bend(x>>12,[(x&4095)*q[0]+q[3],ps[i*3+1]*q[1]+q[4],ps[i*3+2]*q[2]+q[5]],P);for(let a=0;a<3;a++){lo[a]=Math.min(lo[a],p[a]);hi[a]=Math.max(hi[a],p[a])}}return[-lo[1],(lo[0]+hi[0])/2*ss(.1,.8,f),(lo[2]+hi[2])/2*ss(.1,.8,f)]}
/* KHM1: u32 points, u32 triangles, scale and offset of each axis, points, triangles. Metres in the ship's own frame, 12 or 15 bit steps */
function parse(r){const v=new DataView(r);if(r.byteLength<36||v.getUint32(0,true)!==0x314d484b)return null;const nv=v.getUint32(4,true),nt=v.getUint32(8,true),q=[];for(let i=0;i<6;i++)q.push(v.getFloat32(12+i*4,true));let o=36;const p=new Uint16Array(r,o,nv*3);o+=nv*6;o+=(4-o%4)%4;const x=nv<=65535?new Uint16Array(r,o,nt*3):new Uint32Array(r,o,nt*3),lo=[65535,65535,65535],hi=[0,0,0];for(let i=0;i<nv*3;i++){const a=i%3,c=p[i];if(c<lo[a])lo[a]=c;if(c>hi[a])hi[a]=c}
 const e=[0,1,2].map(a=>[lo[a]*q[a]+q[a+3],hi[a]*q[a]+q[a+3]]);return{pp:p,ix:x,W:e[0][1]-e[0][0],H:2*Math.max(-e[1][0],e[1][1]),L:e[2][1]-e[2][0],S:q.slice(0,3),O:q.slice(3)}}
/* ---- the game's own moving parts, from ship-motion. From /api/telemetry/motion, it belongs to the same ship's mesh.
   Those models have 15 bit steps and keep the ship's own frame. Without MOTION a ship is one still piece */
const MO={},KD={gear:'gear',wings:'wings',door:'doors',vtol:'vtol'};
/* what drives a clip on ship k. Weapons that fold: guns, and missile racks and doors. The Stingray's missiles float free of
   theirs, the MPUV's arms hold no guns, bomb bays send no mode: they stay shut */
function driveOf(c,k){if(c.kind!=='weapon')return c.label==='docking_collar'?null:KD[c.kind]||null;if(/^argo_mpuv/i.test(k)||/bomb/.test(c.label))return null;if(/^(gun|weapon|cannon)/.test(c.label))return'guns';return/^krig_s65/i.test(k)?null:'msl'}
function fine(k){const m=MESHES[k],M=MO[k];if(!m||!M||m.mo)return;m.mo=M;const p=m.pp,q=m.S,lo=[9e9,9e9,9e9],hi=[-9e9,-9e9,-9e9];const box=(P,J)=>{for(let i=P.v[0];i<P.v[0]+P.v[1];i++){const v=[0,1,2].map(a=>p[i*3+a]*q[a]+m.O[a]),w=J?M4.pt(J,v):v;for(let a=0;a<3;a++){lo[a]=Math.min(lo[a],w[a]);hi[a]=Math.max(hi[a],w[a])}}};
 M.parts.filter(P=>P.joint<0).forEach(P=>box(P));m.W=hi[0]-lo[0];m.H=2*Math.max(-lo[1],hi[1]);m.L=hi[2]-lo[2];/* how far the feet reach down: the ship stands on them */m.dur={};m.drv=M.clips.map(c=>driveOf(c,k));M.clips.forEach((c,i)=>{const d=m.drv[i];if(d)m.dur[d]=Math.max(m.dur[d]||0,c.sec)});const J=shipPose(M,M.clips.map(c=>c.kind==='gear'?1:0));M.parts.forEach(P=>{const c=P.joint>=0&&clipOf(M,P.joint);if(c&&c.kind==='gear')box(P,J.subarray(P.joint*16,P.joint*16+16))});m.foot=-lo[1];
 /* wings out: the Corsair's are uneven. The ship moves half of that to the side, then everything has to fit into the dome */const Jw=shipPose(M,M.clips.map(c=>c.kind==='wings'?1:0)),pt=[];let a=lo[0],b=hi[0];M.parts.forEach(P=>{const c=P.joint>=0&&clipOf(M,P.joint);if(!c||c.kind!=='wings')return;const Q=Jw.subarray(P.joint*16,P.joint*16+16);for(let i=P.v[0];i<P.v[0]+P.v[1];i+=3){const w=M4.pt(Q,[0,1,2].map(k=>p[i*3+k]*q[k]+m.O[k]));a=Math.min(a,w[0]);b=Math.max(b,w[0]);pt.push(w)}});m.W=Math.max(m.W,b-a);m.ox=-(a+b)/4;m.rad=0;for(const w of pt)m.rad=Math.max(m.rad,Math.hypot(w[0]+m.ox,w[2]));wake=3}
const clipOf=(M,j)=>{while(j>=0){if(M.joints[j].clip!=null)return M.clips[M.joints[j].clip];j=M.joints[j].parent}return null};
/* every joint of the ship for the state on screen. Canopy, ladder and docking collar are not sent, they stay shut */
function joints(m){return m.jm=shipPose(m.mo,m.mo.clips.map((c,i)=>m.drv[i]?A.mv[m.drv[i]]||0:0),m.jm)}
/* ---- the guns on their mounts. The hull has none, MOTION.mounts says where one hangs: {port,size,stock,turret,p,q,joint}.
   The game sends the mounted guns by class and number, never the mount. So the size decides, it is in the name. Of mounts with
   one size, a pair left and right gets two of a kind and a gun the ship is sold with goes back to its own mount, the rest in
   the order of the numbers. Mounts nobody sent keep the stock gun. guns: [[class, number, from a turret seat]] */
function gunPlan(mounts,guns){const n=mounts.length,out=mounts.map(m=>m.stock),free=mounts.map(()=>true),low=c=>String(c).toLowerCase(),seen={},G=[];
 for(const g of guns||[]){const id=String(g[1]||g[0]+G.length),z=/_S(\d+)/i.exec(g[0]);if(seen[id]||!z)continue;seen[id]=1;G.push({c:g[0],id,z:+z[1],t:g[2]?1:0})}
 G.sort((a,b)=>b.z-a.z||a.t-b.t||a.id.length-b.id.length||(a.id<b.id?-1:a.id>b.id?1:0));
 const pair=i=>{const a=mounts[i];return mounts.findIndex((b,j)=>j!==i&&b.size===a.size&&(b.turret||0)===(a.turret||0)&&Math.abs(a.p[0])>.2&&Math.abs(a.p[0]+b.p[0])<.4&&Math.hypot(a.p[1]-b.p[1],a.p[2]-b.p[2])<.6)};
 const place=(L,at)=>{const left=L.slice(),put=(g,i)=>{out[i]=g.c;free[i]=false;left.splice(left.indexOf(g),1)};
  /* only as many mounts as guns: first those of the own seat */const use=at.filter(i=>free[i]).sort((a,b)=>Math.abs((mounts[a].turret||0)-L[0].t)-Math.abs((mounts[b].turret||0)-L[0].t)||a-b).slice(0,L.length).sort((a,b)=>a-b);
  const units=[];for(const i of use){if(units.some(u=>u.includes(i)))continue;const j=pair(i);units.push(j>=0&&use.includes(j)?[i,j]:[i])}
  const take=(u,test)=>{const k={};for(const g of left)if(test(g))(k[low(g.c)]=k[low(g.c)]||[]).push(g);const c=Object.keys(k).find(x=>k[x].length>=u.length);if(!c)return false;const two=k[c].slice(0,u.length);u.forEach((i,q)=>put(two[q],i));return true};
  for(const u of units)take(u,g=>u.every(i=>low(mounts[i].stock)===low(g.c)));
  for(const u of units)if(free[u[0]])take(u,()=>true);
  for(const i of use)if(free[i]&&left.length)put(left[0],i);
  return left};
 const over=[];for(const z of[...new Set(G.map(g=>g.z))])for(const t of[0,1]){const L=G.filter(g=>g.z===z&&g.t===t);if(L.length)over.push(...place(L,mounts.map((m,i)=>i).filter(i=>mounts[i].size===z)))}
 /* a smaller gun on a bigger mount */for(const g of over){let b=-1;for(let i=0;i<n;i++)if(free[i]&&mounts[i].size>g.z&&(b<0||mounts[i].size<mounts[b].size))b=i;if(b>=0){out[b]=g.c;free[b]=false}}
 return out}
const ARM={},gkey=c=>'gun_'+String(c).toLowerCase();let GQ={};
/* what is mounted, per ship: pilot and gunner seat send their own guns. An empty list says nothing, the last one stays */
function arm(k,list,turret){if(!k||!list.length)return;const a=ARM[k]=ARM[k]||{},s=turret?'t':'p',v=JSON.stringify(list);if(a[s+'k']===v)return;a[s+'k']=v;a[s]=list.map(g=>[g[0],g[1],turret]);const m=MESHES[k];if(m)m.gp=null;wake=3}
/* [mount, mesh] for each gun. A gun without a model: the stock one */
function gunsOn(k,m){const M=m.mo&&m.mo.mounts;if(!M)return[];const a=ARM[k]||{};if(!m.gp){m.gp=gunPlan(M,[...(a.p||[]),...(a.t||[])]);m.gm=M.map(x=>M4.quat(x.q,x.p))}
 return M.map((x,i)=>{for(const c of[m.gp[i],x.stock]){const g=gkey(c);if(BAD[g])continue;if(!MESHES[g]&&!GQ[g]){GQ[g]=1;load(g)}return MESHES[g]?[x,MESHES[g],m.gm[i]]:null}return null}).filter(Boolean)}
/* a model may take seconds the first time or answer 503 while the PC is offline: asked again after 3, 6, 12, 24, then every 60 s. The outline stands until then */
const wait1=(k,ms,f)=>{clearTimeout(WAIT[k]);WAIT[k]=setTimeout(f,ms)};
async function ask(p){try{const r=await fetch(api(p),{credentials:'same-origin'});if(r.ok)return{r};if(r.status===404||r.status===400)return{none:true};return{again:+r.headers.get('Retry-After')||0}}catch(e){return{again:0}}}
const LD={};
async function load(k,n){if(!k||MESHES[k]||BAD[k]||LD[k])return;LD[k]=1;n=n||0;const ship=INFO[k],[a,b]=await Promise.all([ask('/api/telemetry/mesh?c='+encodeURIComponent(k)),ship?ask('/api/telemetry/motion?c='+encodeURIComponent(k)):{none:true}]);delete LD[k];
 if(a.none){BAD[k]=1;return}if(!a.r||!b.r&&!b.none){wait1(k,Math.min(60,Math.max(a.again||b.again||0,3*2**n))*1000,()=>load(k,n+1));return}
 try{const m=parse(await a.r.arrayBuffer()),M=b.r?await b.r.json():null;if(!m||!K){BAD[k]=1;return}if(M&&M.parts&&M.joints)MO[k]=M;MESHES[k]=Object.assign(K.mesh(m.pp,m.ix),m);fine(k);if(k===S.ship)A.boot=A.k===k?0:A.boot;wake=3;SC.onMesh&&SC.onMesh(k)}catch(e){console.error(e);wait1(k,30000,()=>load(k,n+1))}}
/* the ship on screen changes when its model is there. Until then the old one goes away and the page draws the outline */
function setShip(k,info){if(info)INFO[k]=info;if(S.ship===k&&A.k===k)return;S.ship=k;S.fail={};A.boot=0;A.k=k;A.fx={};A.fix={};A.mv={};load(k);wake=3}
/* the models of the parts, only once one of them failed */
function loadParts(k){const c=inf(k).c;for(const g in c)if(c[g].m)load(c[g].m)}
const DRV={gear:1.2,wings:1.5,doors:1.0,vtol:1.2,guns:2,msl:1.5},eio=x=>x<.5?4*x*x*x:1-Math.pow(-2*x+2,3)/2;
/* height of the hull over a point, for the turret mark */
function topAt(m,x,z){const k=x+','+z;m.tc=m.tc||{};if(m.tc[k]!=null)return m.tc[k];let y=-1e9;for(let i=0;i<m.pp.length;i+=3){const a=m.pp[i]*m.S[0]+m.O[0]-x,b=m.pp[i+2]*m.S[2]+m.O[2]-z;if(a*a+b*b<2.2)y=Math.max(y,m.pp[i+1]*m.S[1]+m.O[1])}return m.tc[k]=y<-1e8?m.H*.2:y}
/* ---- acting on it ---- */
const f0=()=>inf(S.ship).faces,quad=()=>f0()==='Quadrant',none=()=>f0()==='None';
/* light where the shield or the hull was hit. side 0 to 3 is front, right, rear, left, null when the game doesn't say. The spot on the side is not sent, a hull hit has no spot at all */
function hit(i,hull){const side=i!=null&&quad(),a=(side?i*90:180)+(Math.random()*56-28),e=8+Math.random()*34,d=[Math.sin(a*RAD)*Math.cos(e*RAD),Math.sin(e*RAD),Math.cos(a*RAD)*Math.cos(e*RAD)];
 if(hull){A.flash=1;A.flashAt=side?[d[0]*.5,.45,d[2]*.6]:[0,.5,0];A.shk=1;A.red=1;for(let q=0;q<46;q++){const b=side?a*RAD+(Math.random()-.5):Math.random()*TAU,x=Math.sin(b),z=Math.cos(b);parts.push({p:[x*.62,.35+Math.random()*.3,z*.75],v:[x*1.6+(Math.random()-.5)*2.2,Math.random()*1.9,z*1.6+(Math.random()-.5)*2.2],t:0,l:.5+Math.random()*.8})}}
 else{if(side){A.hits.push({d,t:0});if(A.hits.length>6)A.hits.shift();A.sk[i]=1}else A.sk=[1,1,1,1];A.shk=Math.max(A.shk,.35)}wake=3}
/* L: failed power groups */
function setFail(L){const c=inf(S.ship).c;for(const k in FN){const on=L.includes(k)&&!!c[k];if(!!S.fail[k]===on)continue;S.fail[k]=on;if(on){loadParts(S.ship);A.shk=Math.max(A.shk,.3)}else A.fix[k]=1;wake=3}}
const tgt=()=>{const e=A.T[0]-A.U[0],n=A.T[1]-A.U[1];return{km:Math.hypot(e,n),b:Math.atan2(e,n)/RAD}};
/* ---- time ---- */
const ap=(a,b,r,dt)=>a+(b-a)*(1-Math.exp(-dt*r));
function step(dt){let mv=emStep(dt);A.clk+=dt;const go=(o,k,v,r,e)=>{const d=v-o[k];if(Math.abs(d)<(e||.0005)){if(o[k]!==v){o[k]=v;mv=true}return}o[k]=ap(o[k],v,r,dt);mv=true};
 go(A,'hull',S.hull/100,7);for(let i=0;i<4;i++){go(A.sh,i,S.sh[i]/100,8);go(A.ex,i,!none()&&!S.off&&quad()&&S.sh[i]<=2?1:0,6);if(A.sk[i]>0){A.sk[i]=Math.max(0,A.sk[i]-dt*2.2);mv=true}}
 const dh=wrap(S.hd-A.hd),mx=150;const want=cl(dh*5,-mx,mx);A.vel=ap(A.vel,Math.abs(dh)<.02?0:want,12,dt);if(Math.abs(dh)>.02||Math.abs(A.vel)>.05){A.hd=((A.hd+A.vel*dt)%360+360)%360;mv=true}else A.vel=0;
 A.cvr=A.cvr==null?S.cv:A.cvr;if(Math.abs(S.cv-A.cvr)>.0005){A.cvr+=cl(S.cv-A.cvr,-dt/1.25,dt/1.25);mv=true}A.cv=A.cvr*A.cvr*A.cvr*(A.cvr*(A.cvr*6-15)+10);
 const vw=S.br==='system'?'system':S.br==='globe'?'globe':S.br==='surf'?'ground':S.view,gv=vw==='ground';{const f=S.foot,L=S.life;go(A,'ft',f?1:0,1.9,.001);go(A,'hp',S.hp/100,7);for(let i=0;i<6;i++)go(A.inj,i,S.inj[i],6);go(A,'mis',S.mis?1:0,6);go(A,'np',S.nopos?1:0,4);go(A,'ev',S.eva&&L==='ok'?1:0,2.4);
  const t=T-S.lifeAt,lie=L==='down'||L==='dead';A.fall=lie?Math.min(1,A.fall+dt/1.25):L==='resp'?0:Math.max(0,A.fall-dt/.9);A.redF=ap(A.redF,L==='down'||L==='dead'?1:0,5,dt);A.grey=ap(A.grey,L==='dead'?1:0,L==='dead'?1.1:6,dt);A.dis=L==='dead'?ss(.6,4.5,t)*.72:0;A.frag=L==='dead'?ss(.6,4,t):0;
  A.bld=L==='resp'?ss(.2,3,t)*2.1:f?Math.min(2.1,(A.ft>.12?A.bld:0)+(A.ft>.12?dt*1.7:0)):Math.max(0,A.bld-dt*3.2);A.ph+=dt*S.bpm/60;/* on foot: the figure moves for a while after a change, then the picture rests */
  const lk=[S.fig,Math.round(S.hp/5),S.inj.join(''),L,f,S.eva,S.cv].join();if(lk!==A.lk){A.lk=lk;A.liveAt=A.clk}const live=!S.em&&(f||L!=='ok')&&(A.clk-A.liveAt<14||S.rad>0);A.swy=ap(A.swy,live?1:0,1.2,dt);if(A.swy<.004&&!live)A.swy=0;if(A.ft>.001&&A.ft<.999||A.swy>0||f&&A.bld<2.1)mv=true;
  if(f){const w=S.ship0?wrap(Math.atan2(S.ship0.e-A.U[0],S.ship0.n-A.U[1])/RAD-(L==='ok'||L==='resp'?S.port?34:25:17)):S.route&&!S.route.ship?wrap(tgt().b+12):0;const place=S.route&&!S.route.ship?wrap(tgt().b+14):w,g=S.eva?w:place;if(A.ft<.06)A.fm=g;else{const d=wrap(g-A.fm);if(Math.abs(d)>1.5)A.fmv=1;if(Math.abs(d)<.12)A.fmv=0;if(A.fmv){A.fm=wrap(A.fm+d*(1-Math.exp(-dt*3)));mv=true}}}}
 /* states that take their time: shield, power, gear, wings, doors, lights, exhaust */
 {const lin=(k,to,sec)=>{const d=to-A[k];if(!d)return;A[k]=Math.abs(d)<=dt/sec?to:A[k]+Math.sign(d)*dt/sec;mv=true};lin('up',S.off?0:1,.95);const p0=A.pwL;lin('pwL',S.pow?1:0,1.3);if(S.pow&&p0===0&&A.pwL>0)A.sw=-1.3;const x=A.pwL;A.pb=x>=1?1:x<=0?0:x*x*(3-2*x)*(Math.sin(A.clk*83)*Math.sin(A.clk*31)>.1?1:.3);if(A.sw<1.5){A.sw+=dt*2.4;mv=true}else A.sw=9;
  const du=(MESHES[A.k]||{}).dur||{};for(const k in DRV){const DS=du[k]||DRV[k];const to=+S[k];if(A.mv[k]==null)A.mv[k]=to;const d=to-A.mv[k];if(d){A.mv[k]=Math.abs(d)<=dt/DS?to:A.mv[k]+Math.sign(d)*dt/DS;mv=true}}
  go(A,'lt',S.lights&&S.pow?1:0,7,.004);go(A,'th',S.pow&&!S.fail.engines?S.thr:0,2.6,.012);go(A,'bo',S.bst?1:0,5,.01);if(A.td>0){A.td+=dt/1.1;if(A.td>=1)A.td=0;mv=true}if(S.landed&&A.wasL===false&&!S.foot)A.tdW=1;A.wasL=S.landed;if(A.tdW&&A.ld>.93){A.tdW=0;A.td=.01}
  /* the map moves on by itself: one picture for every half pixel */const u=Math.hypot(A.U[0]-A.Ud[0],A.U[1]-A.Ud[1])/(A.ku||6)*110;if(u>.5){A.Ud=A.U.slice();mv=true}
  const tp=SC.pads?SC.pads(W,H):null;if(tp&&A.pad)for(let i=0;i<4;i++)go(A.pad,i,tp[i],4.5,.4)}
 go(A,'gd',gv?1:0,3.2);go(A,'bw',S.br==='surf'?1:0,3.4);go(A,'gl',vw==='globe'?1:0,3.4);if(S.br==='surf'){go(A.pan,0,S.pan[0],14);go(A.pan,1,S.pan[1],14)}else A.pan=[A.pan[0]*(1-Math.min(1,dt*6)),A.pan[1]*(1-Math.min(1,dt*6))];go(A.sc,0,S.sc[0],14);go(A.sc,1,S.sc[1],14);go(A,'sz',S.sz,9);go(A,'gy',A.gy+wrap(S.gy-A.gy),12);go(A,'gp',S.gp,12);go(A,'gz',S.gz,9);go(A,'jp',vw==='jump'?1:0,2.2);go(A,'sy',vw==='system'?1:0,3);go(A,'rt',S.route&&gv&&!S.q?1:0,6);go(A,'so',S.off?1:0,4);go(A,'ld',S.landed||S.foot&&!S.eva?1:0,3);go(A,'qv',S.q?1:0,5);go(A,'sp',S.spool,8);go(A,'ca',S.calib,8);go(A,'qs',S.qs,1.6,.002);if(S.route)A.T=[S.route.e,S.route.n];if(A.goal){A.U=[ap(A.U[0],A.goal[0],2.6,dt),ap(A.U[1],A.goal[1],2.6,dt)];if(Math.hypot(A.U[0]-A.goal[0],A.U[1]-A.goal[1])<.0005)A.goal=null}
 if(spinTick(SP0,dt,T0c+=dt))mv=true;
 const t=tgt();let ku=S.foot&&(!S.route||S.route.ship)?(S.ship0?cl(Math.max(Math.hypot(S.ship0.e-A.U[0],S.ship0.n-A.U[1])/3.3,(MESHES[A.k]?Math.max(MESHES[A.k].L,MESHES[A.k].W):30)/2500),.004,40):S.rng||.02):S.route?cl(t.km/(S.port?3.2:4.35),.01,40):S.rng||6.4;ku=S.br==='surf'?S.bz:cl(ku*S.zoom,.004,60);if(A.ku==null)A.ku=ku;A.kuT=ku;if(S.foot||A.ft>.01){A.ku=Math.exp(ap(Math.log(A.ku),Math.log(ku),6,dt));ku=A.ku}go(A,'ku',ku,3.5,.0004);const rel=wrap(t.b-A.hd);go(A,'lock',S.route&&Math.abs(rel)<4?1:0,7);
 for(const k in FN){A.fx[k]=A.fx[k]||0;go(A.fx,k,S.fail[k]?1:0,6);if(A.fix[k]>0){A.fix[k]=Math.max(0,A.fix[k]-dt*.55);mv=true}}
 A.hits.forEach(h=>h.t+=dt);if(A.hits.length){A.hits=A.hits.filter(h=>h.t<1.15);mv=true}for(const k of ['flash','red','shk'])if(A[k]>0){A[k]=Math.max(0,A[k]-dt*(k==='flash'?2.6:k==='red'?1.1:3.2));mv=true}
 if(parts.length){parts=parts.filter(p=>(p.t+=dt)<p.l);for(const p of parts){p.v[1]-=2.4*dt;for(let i=0;i<3;i++)p.p[i]+=p.v[i]*dt;if(p.p[1]<.01){p.p[1]=.01;p.v[1]*=-.35}}mv=true}
 if(A.boot<1&&MESHES[A.k]){A.boot=Math.min(1,A.boot+dt/.9);mv=true}
 /* things that live on their own: chevrons, a flickering side, a failure */
 const amb=S.route&&gv&&(A.lock<.999||A.lk0>0)||(vw==='jump'||vw==='space'&&S.speed>1&&!S.foot)||vw==='system'||A.qv>.01||Object.values(S.fail).some(Boolean)||(!none()&&!S.off&&S.sh.some(v=>v<62))||S.hull<78;A.lk0=A.lock>.999?Math.max(0,(A.lk0==null?0:A.lk0)-dt):2.5;
 return mv?2:amb&&!S.em?1:0}
/* ---- draw ---- */
const hullC=h=>h<=.35?RED:h<=.70?AMB:GRN;
function camera(){const q=Math.max(A.sy,A.bw,A.gl),e=A.cv*(1-q),MX=(x,y,t)=>x.map((v,i)=>Array.isArray(v)?V.mix(v,y[i],t):v+(y[i]-v)*t),F0=S.cam||{full:[2.60,1.98,30,[0,.42,.10]],com:[2.46,1.60,21,[0,.50,.02]]},ff=ss(0,1,A.ft),dn=ss(0,1,A.fall),F={full:MX(MX(F0.full,S.port?[1.9,1.30,15,[.12,.98,.2]]:[1.9,1.34,14,[.12,.97,.2]],ff),[1.75,1.34,30,[.04,.42,0]],dn*ff),com:MX(MX(F0.com,[1.35,1.16,7,[0,1.05,0]],ff),[1.5,.98,32,[0,.22,0]],dn*ff)},M3=(a,b,c)=>{const x=a+(b-a)*e;return x+(c-x)*q},mix3=(x,y,t)=>x+(y-x)*t,gq=A.gl/Math.max(.001,A.sy+A.bw+A.gl),sys=[mix3(5.6,3.4,gq),mix3(4.5,3.0,gq),mix3(56,8,gq),[0,mix3(0,2.35,gq),mix3(.1,0,gq)]],a=F.full,m=F.com,hw=M3(a[0],m[0],sys[0])-A.jp*.7*(1-e),hh=M3(a[1],m[1],sys[1])-A.jp*.5*(1-e),el0=M3(a[2],m[2],sys[2])-A.jp*9*(1-e),so=spinAmt(SP0)*(1-q),el=(el0+SP0.pit*(1-q))*RAD,tg=V.mix(V.mix(V.mix(a[3],m[3],e),sys[3],q),[0,A.mid||.45,0],so),fov=(33+7*e)*RAD,t=Math.tan(fov/2),L=A.pad,fw=Math.max(80,W-L[0]-L[1]),fh=Math.max(80,H-L[2]-L[3]),d1=Math.max(hw/(t*fw/H),hh/(t*fh/H)),d=d1*(1+(SP0.zm-1)*(1-q)),k=A.shk*A.shk*.05+A.jp*.006*A.qs,sx=Math.sin(T*61)*k,sy=Math.sin(T*47+1)*k;
 A.el=el/RAD;A.fl=1-(1-ss(-5,9,A.el))*(1-q);/* the ship's circle has to fit, that is as close as it goes */SP0.lim=[Math.min(1,1.62/Math.sin(Math.atan(t*Math.min(fw,fh)/H))/d1),1.3];SP0.el=[(ff>.5?-35:-72)-el0,84-el0];const oa=SP0.yaw*RAD*(1-q),eye=[tg[0]+sx-Math.sin(oa)*Math.cos(el)*d,tg[1]+Math.sin(el)*d+sy,tg[2]-Math.cos(oa)*Math.cos(el)*d];return M4.cam(eye,[tg[0]+sx*.4,tg[1],tg[2]],fov,W/H,Math.max(.12,d-7.5),d+22,(L[0]-L[1])/W,(L[3]-L[2])/H)}
__EMBLEM__
function render(){const m=MESHES[A.k];K.size(Math.max(2,Math.round(W*D)),Math.max(2,Math.round(H*D)));const gl=K.gl,C=camera(),vp=C.vp,sh=inf(A.k),hc=hullC(A.hull),t=tgt(),rel=wrap(t.b-A.hd),mr=(wrap(A.hd)+wrap(A.fm-A.hd)*ss(0,1,A.ft))*(1-A.bw)+S.byaw*A.bw,PS=1-.40*ss(0,1,A.ft)*(1-A.bw),yaw=cl(A.vel*.0046,-.26,.26)*(1-A.bw),MR=6.2,far=A.bw>.02||A.ft>.5?t.km/A.ku:Math.min(5.7,t.km/A.ku),shp=Math.max(0,1-A.sy-A.bw-A.gl),ft=ss(0,1,A.ft),ds1=shp*(1-ft),hpc=A.hp<=.30?RED:A.hp<=.60?AMB:GRN,rc=S.life==='dead'||S.unk&&!S.foot?[.4,.43,.46]:V.mix(hc,hpc,ft),CU=[A.U[0]+A.pan[0],A.U[1]+A.pan[1]],sa=(t.b-mr)*RAD,YO=[-A.pan[0]/A.ku*Math.cos(mr*RAD)+A.pan[1]/A.ku*Math.sin(mr*RAD),-A.pan[0]/A.ku*Math.sin(mr*RAD)-A.pan[1]/A.ku*Math.cos(mr*RAD)],TP=[Math.sin(sa)*far+YO[0],0,Math.cos(sa)*far+YO[1]],big=(1-A.cv*(1-A.bw))*A.fl,rt=A.rt*A.fl*(Math.hypot(TP[0],TP[2])<6.1?1:0);A.rtv=rt;
 A.C=C;A.geo={TP,mr,yaw,rel,km:t.km,far};
 const S0=S.ship0||{e:A.U[0],n:A.U[1]},sx0=(S0.e-CU[0])/A.ku,sn0=(S0.n-CU[1])/A.ku,cm=Math.cos(mr*RAD),sm=Math.sin(mr*RAD),SP=[(sx0*cm-sn0*sm)*ft,0,(sx0*sm+sn0*cm)*ft],syaw=yaw*(1-ft)+wrap(S.shipHd-mr)*RAD*ft,big0=m?Math.max(m.L,m.W):1;let dz0=ft>0?Math.cos(Math.atan2(sx0,sn0)-mr*RAD):1,bh0=S.eva?0:ss(.25,-.45,dz0),scM=m?S.ship0||!S.foot?Math.min(2.15/big0,Math.max((bh0>0?Math.exp(Math.log(2.1)*(1-bh0)+Math.log(.42)*bh0):2.1)/big0,.001/(A.kuT||A.ku)))*(1-bh0*.75)*(1+(S.port?.13:-.10)*A.fall):.0002:1;if(S.foot)A.scF=scM;else if(A.scF)scM=A.scF;if((S.ship0||!S.foot)&&ft>0){const r=Math.hypot(SP[0],SP[2]),mn=(big0*scM*.5+(bh0>.5?.9:1.32))*ft,d0=r>1e-4?[SP[0]/r,SP[2]/r]:[.7,.7];if(r<mn){SP[0]=d0[0]*mn;SP[2]=d0[1]*mn}}
 const sc0=m?(m.rad?Math.min(2.54/m.L,1.49/m.rad):1.27/(Math.max(m.L,m.W*1.15)/2))*Math.max(.001,shp):1,sc=m?Math.exp(Math.log(sc0)*(1-ft)+Math.log(scM*Math.max(.001,shp))*ft):1,sy=m?Math.max(.30*(1-ft),m.H*sc/2+.13)*(1-A.ld)+((m.foot||m.H/2)*sc)*A.ld:.4,dh=m?Math.max(.82,(sy+m.H*sc/2)*1.2):1,ox=m&&m.ox?m.ox*sc*(1-ft):0;SP[0]+=Math.cos(syaw)*ox;SP[2]-=Math.sin(syaw)*ox;const MS=M4.rigid(syaw,sc,[SP[0],sy,SP[2]]);A.geo.top=dh;A.mid=(sy+(1.05-sy)*ft)||.45;
 const steps=[.01,.02,.05,.1,.2,.5,1,2,5,10,20],stp=steps.find(s=>MR*A.ku/s<=5.6)||20;A.geo.stp=stp;
 K.begin();gl.depthMask(false);
 const em=A.em||0,SK=A.SK=skin(C,MR);K.use('ground',{...SK,uTa:A.gl>.02?0:SK.uTa,uVP:vp,uS:MR*1.07,uBg:V.mul(P.bg,1.5*(1-A.gl)),uLn:P.ln,uHullC:V.mix(rc,A.emCol||rc,em),uFd:A.fl,uEye:C.e,uRot:[Math.cos(mr*RAD),Math.sin(mr*RAD)],uOff:CU,uKm:A.ku,uStep:stp,uMR:MR,uPs:PS,uLt:A.lt*A.pb*ds1*A.gd,uTd:A.td,uHull:V.mix([A.hull*(1-ft)+(S.life==='dead'?0:A.hp)*ft],[A.emFill||0],em)[0],uBrk:A.emBrk||0,uRun:em>.5?A.emRun:-1,uRunF:A.emFill||0,uTyp:S.em&&S.em.typ?[...S.em.typ,em]:[0,0,0],uMis:A.mis*ds1,uT:T,uMap:(.30+.70*big)*A.gd*(1-A.np),uPad:A.gd*(1-.75*A.bw),uRing:shp*(1-em)+(A.emRing||0)*em,uQ:[A.sp,A.ca,A.qv*shp],uQc:VIO,uYaw:yaw,uLock:A.lock*(1-.5*A.cv)*A.rt*ds1,uEx:[A.ex[0]*ds1,A.ex[1]*ds1,A.ex[2]*ds1,A.ex[3]*ds1]});K.draw(K.quad);
 /* stars that pass */
 const fx=(k,mode,a,b,c,al,l,tt,rt)=>{K.use('fx',{uVP:vp,uM:mode,uK:k,uA:a,uB:b,uC:c,uAl:al,uL:l||0,uT:tt==null?T:tt,uRt:rt||C.R});K.draw(K.strip)};
 const ds=Math.max(0,1-A.gd-A.sy-A.gl);if(ds>.01){A.dz=(A.dz||0)+(A.dt||0)*(A.jp*(4+24*A.qs)+(1-A.jp)*Math.min(3,S.speed/170));K.use('dust',{uVP:vp,uZ:A.dz,uLen:.03+Math.min(.5,S.speed/900)*(1-A.jp)+A.jp*(.3+3.4*A.qs),uWd:.006+.006*A.jp,uC:V.mix(P.rim,V.mix(VIO,[1,1,1],.35),A.jp),uAl:ds*(.55+.9*A.jp)});gl.bindVertexArray(K.none);gl.drawArrays(gl.TRIANGLES,0,6*(A.jp>.05?190:110))}
 if(A.sy>.02)system(K,vp);if(A.gl>.02)globe(vp,C);A.YO=YO;if(A.bw>.3){fx(3,0,[0,TAU,0,.45],[YO[0],.02,YO[1],.02],[1,1,1],A.bw,1);fx(2,1,[.3,1.0,0,0],[YO[0],0,YO[1],0],[1,1,1],.7*A.bw,0)}
 /* the turn: from the nose to the place */
 const gc=V.mul(V.mix(AMB,GRN,A.lock),A.fl),y=.012,na=yaw,ps=PS,ta=na+wrap(sa/RAD-na/RAD)*RAD,ar=Math.abs(rel),g=(1-A.lock)*A.rt*ds1,ri=2.46,ro=2.66,on=S.size!=='slim'||1;
 if(g>.01&&ar>2){fx(0,0,[na,ta,ri,ro],[0,y,0,y],gc,1.05*g,Math.max(1,ar/9),T*1.1);fx(1,0,[na,ta,ro,ro],[0,y,0,.24],gc,.8*g)}
 for(const s of[-1,1]){const o=(4+30*(1-A.lock))*RAD,q=(26+30*(1-A.lock))*RAD;if(A.lock*A.rt*ds1>.01)fx(6,0,[ta+s*o,ta+s*q,ri,ro],[0,y,0,y],GRN,1.5*A.lock*A.rt)}
 const r1=Math.max(2.78,far-.35);if(A.bw>.5&&A.rt>.01){let a=[YO[0],YO[1]],b=[TP[0],TP[2]];const L=Math.hypot(b[0]-a[0],b[1]-a[1]);if(L>.1)fx(4,2,[a[0],a[1],b[0],b[1]],[0,y,0,.08],gc,1.1*A.rt*(A.bw*2-1),L*3,T*1.3)}
 if(far>2.9&&A.rt*shp>.01){const d=[Math.sin(sa),Math.cos(sa)];fx(4,2,[d[0]*(2.72-.72*A.lock)*ps,d[1]*(2.72-.72*A.lock)*ps,d[0]*r1,d[1]*r1],[0,y,0,.085+.05*A.lock],gc,(.75+.8*A.lock)*(1-.35*A.cv)*A.rt,(r1-2.72)*3.2,A.lock>.99&&!A.lk0?0:T*1.3)}
 if(rt>.01)fx(3,0,[0,TAU,0,.62],[TP[0],y,TP[2],y],gc,rt,A.lock>.99&&!A.lk0?0:1);
 /* places */
 gl.depthMask(true);const c0=Math.cos(mr*RAD),s0=Math.sin(mr*RAD),pl=[];if(big*A.gd*(1-A.np)>.02)for(const q of(A.bw>.5?S.all:S.places)){if(S.route&&!S.route.id&&q[0]===S.route.n0)continue;const e=(q[2]-CU[0])/A.ku,n=(q[3]-CU[1])/A.ku,r=Math.hypot(e,n);if(r>MR*.985||r<1.9*PS&&A.bw<.5)continue;const x=e*c0-n*s0,z=e*s0+n*c0;pl.push([q,x,z,r])}A.geo.pl=pl;A.geo.mk=[];if(A.bw>.5)for(const q of S.mk||[]){if(S.ship0&&q[5].k==='h')continue;const e=(q[2]-CU[0])/A.ku,n=(q[3]-CU[1])/A.ku,r=Math.hypot(e,n);if(r<=MR*.985)A.geo.mk.push([q,e*c0-n*s0,e*s0+n*c0,r])}
 pl.sort((a,b)=>a[3]-b[3]);const pn=pl.slice(0,A.bw>.5?70:24);if(pl.length>pn.length)dots(pl.slice(pn.length).map(q=>[[q[1],.05,q[2]],q[0][1]]),vp,.8);
 K.use('solid',{uVP:vp});for(const[q,x,z]of pn){K.set({uM:M4.rigid(.5,.085,[x,.30,z]),uC:V.mul(KC[q[1]]||[.6,.7,.7],.9*big*A.gd)});K.draw(K.octa)}
 gl.depthMask(false);for(const[q,x,z]of pn)fx(5,1,[.018,.24,0,0],[x,0,z,0],KC[q[1]]||[.6,.7,.7],.55*big*A.gd);
 const S4=[A.sh[0],A.sh[1],A.sh[2],A.sh[3]],hI=new Float32Array(24).fill(-1);A.hits.forEach((h,i)=>{hI.set([h.d[0],h.d[1],h.d[2],h.t],i*4)});
 const up=eio(A.up),dome=side=>{if(none()||A.up<=0||ds1<.02||S.em||em>.1)return;K.use('dome',{uVP:vp,uR:1.50,uH:dh,uYaw:yaw,uI:hI,uEye:C.e,uC:P.sh,uF:S4,uSh:A.sk,uT:T,uSide:side,uBub:quad()?0:1,uK:(side<0?.95:.8)*ds1,uUp:up,uOff:0});K.draw(K.dome)};
 dome(-1);
 const X=new Float32Array(24),Xs=new Float32Array(8);let nx=0;A.geo.lab=[];
 if(m&&shp>.02&&!S.em&&em<=.1){gl.depthMask(true);
  for(const k in sh.c){const f=A.fx[k]||0,fi=A.fix[k]||0,u=sh.c[k],lv=Math.max(f,fi*.9);if(lv<.01)continue;const pm=u.m&&MESHES[u.m],pts=[];u.at.forEach(a=>{const w=M4.pt(MS,[a[0],a[1],a[2]]),W3=[MS[0]*a[0]+MS[8]*a[2]+SP[0],sy+sc*a[1],MS[2]*a[0]+MS[10]*a[2]+SP[2]],s=M4.pt(vp,W3),px=[(s[0]*.5+.5)*K.W,(s[1]*.5+.5)*K.H];pts.push(W3);const one=k!=='engines',R=one?.27:.17;if(nx<8){const s2=M4.pt(vp,V.add(W3,V.mul(C.R,R)));X.set([px[0],px[1],Math.max(6,(s2[0]-s[0])*.5*K.W)],nx*3);Xs[nx++]=lv*(one?1:.75)}
    const cc=f>.02?RED:GRN,pu=f>.02?.9+1.9*Math.pow(.5+.5*Math.sin(T*6.5),2):1.6*fi;
    if(pm){const z=Math.max(pm.L,pm.W,pm.H),ks=Math.max(sc,.20/z),r=a.length>3?a.slice(3):[1,0,0,0,1,0,0,0,1],B=new Float32Array([r[0]*ks,r[3]*ks,r[6]*ks,0,r[1]*ks,r[4]*ks,r[7]*ks,0,r[2]*ks,r[5]*ks,r[8]*ks,0,0,0,0,1]),O=M4.mul(M4.rigid(yaw,1,W3),B);K.use('part',{uVP:vp,uM:O,uS:pm.S,uO:pm.O,uEye:C.e,uC:cc,uP:pu*lv});K.draw(pm)}});A.geo.lab.push([k,pts,f])}
  K.use('ship',{uVP:vp,uM:MS,uS:m.S,uO:m.O,uEye:C.e,uC:A.hull>.70?P.body:V.mix(P.body,hc,.82),uRim:V.mix(A.hull>.70?P.rim:V.mix(P.rim,hc,.55),VIO,A.jp*.45),uHullC:hc,uT:T,uBoot:A.boot,uHull:A.hull,uA:.96,uFlash:A.flash,uGl:sc,uX:X,uXs:Xs,uHitP:A.flashAt,uPw:A.pb,uSw:A.sw,uUn:1-A.fl,uGn:S.gun&&ds1>.5?[MS[0]*S.gun[0]+MS[8]*S.gun[1]+SP[0],sy+topAt(m,S.gun[0],S.gun[1])*sc,MS[2]*S.gun[0]+MS[10]*S.gun[1]+SP[2],1]:[0,0,0,0]});
  if(m.mo){const J=joints(m);for(const P of m.mo.parts){if(P.joint>=0)K.set({uM:M4.mul(MS,J.subarray(P.joint*16,P.joint*16+16))});K.drawR(m,[P.i]);if(P.joint>=0)K.set({uM:MS})}
   for(const[x,g,Q]of gunsOn(A.k,m)){K.set({uM:M4.mul(MS,x.joint<0?Q:M4.mul(J.subarray(x.joint*16,x.joint*16+16),Q)),uS:g.S,uO:g.O});K.draw(g)}}else K.draw(m);
  gl.depthMask(false);if(sh.c.engines&&A.boot>.5&&A.ld<.6)sh.c.engines.at.forEach((a,i)=>{const W3=[MS[0]*a[0]+MS[8]*a[2]+SP[0],sy+sc*a[1],MS[2]*a[0]+MS[10]*a[2]+SP[2]],bk=[-Math.sin(yaw),-Math.cos(yaw)],f=A.fx.engines||0,fl=f>.5?(Math.sin(T*31+i*9)>.72?.8:.06):1,c=V.mix(V.mix(P.rim,RED,f),VIO,A.jp*.6),q=V.add(W3,[bk[0]*.10,0,bk[1]*.10]);const n5=sh.c.engines.at.length>4?.7:1,z=.20*n5*(1-A.ld)*(.62+.45*A.th+.45*A.bo+A.jp*.6)*A.pb,wm=V.mix(c,[1,.90,.78],.5*(1-A.jp)),ln=(.10+.40*A.th+.55*A.bo+.9*A.jp)*(1-A.ld)*A.pb*(1-ft);fx(7,1,[z,z,0,0],[q[0],q[1]-z/2,q[2],0],c,(.75+.45*A.th+.5*A.bo)*fl);if(ln>.03)fx(10,2,[W3[0],W3[2],W3[0]+bk[0]*ln,W3[2]+bk[1]*ln],[0,W3[1],0,.13*n5*(1+.35*A.bo)],wm,(.55+.5*A.th+.6*A.bo)*fl)});
  /* landing lights */
  if(A.lt*A.pb>.02&&ds1>.02&&A.boot>.9){const y=sy-m.H*sc*.12;for(const s of[-1,1]){const lx=s*m.L*.055,lz=m.L*.40;fx(9,0,[yaw-.17+s*.05,yaw+.17+s*.05,0,1.7],[MS[0]*lx+MS[8]*lz+SP[0],y,MS[2]*lx+MS[10]*lz+SP[2],Math.max(.03,y-.34)],[.92,.96,1],.75*A.lt*A.pb*ds1*(1-.4*A.cv))}}}
 dome(1);emDraw(vp,C);
 /* you */
 const fm=FIGS[S.fig]||FIGS[A.lf];A.geo.fig=null;if(fm)A.lf=FIGS[S.fig]?S.fig:A.lf;if(fm&&!S.em&&em<=.1&&ft*shp>.03&&A.bld>.02){const f=A.fall,i=Math.min(11,Math.floor(f*12)),u=f*12-i,fr=fm.fr[i].map((v,k)=>v+(fm.fr[i+1][k]-v)*u),PO=pose(f,A.ev),k=1.14,yw=f>0?-.62*ss(0,.5,f):.30*Math.sin(T*.35)*A.swy-.10,at=[0,A.ev*((S.port?.08:.30)+.05*Math.sin(T*.8)*A.swy),0],M3=m=>new Float32Array(m);gl.depthMask(true);
  K.use('fig',{uVP:vp,uS:fm.q.slice(0,3),uO:fm.q.slice(3),uCen:[fr[1],0,fr[2]],uAt:at,uFl:fr[0]*(1-A.ev),uYaw:yw,uK:k*(.35+.65*Math.min(1,shp*1.2)),uFrag:A.frag||0,uKL:M3(PO.knL),uKR:M3(PO.knR),uHL:M3(PO.hpL),uHR:M3(PO.hpR),uEL:M3(PO.elL),uER:M3(PO.elR),uSL:M3(PO.shL),uSR:M3(PO.shR),uW:M3(PO.ws),uN:M3(PO.nk),uG:M3(PO.g),uEye:C.e,uC:P.body,uRim:P.rim,uHullC:rc,uT:T,uDis:A.dis,uGrey:A.grey,uBuild:A.bld>=2.1?9:A.bld,uBeat:S.life==='dead'?0:(S.life==='down'?.8:.45)*Math.exp(-(A.ph%1)*5)*A.swy,uAl:Math.min(1,shp*1.5),uRed:A.redF*(1-A.grey),uUn:1-A.fl,uIn:new Float32Array(A.inj)});K.draw(fm);gl.depthMask(false);
  if(f<.02){const w=c=>{const p=bend(1,c,Object.assign({},PO,{nk:lrx(0)})),x=c[0]-fr[1],z=c[2]-fr[2],cy=Math.cos(yw),sy2=Math.sin(yw);return[at[0]-k*(x*cy+z*sy2),at[1]+k*c[1],at[2]+k*(-x*sy2+z*cy)]};A.geo.fig=fm.cen.map(c=>c?w(c):null)}
  if(S.rad>0&&f<.5){const n=36,a=new Float32Array(n*4);for(let i=0;i<n;i++){const u=(i*.137+T*(.10+(i%5)*.02))%1,b=i*2.4+T*.3;a.set([Math.cos(b)*(.5+(i%7)*.10),u*2.3,Math.sin(b)*(.5+(i%7)*.10),Math.sin(u*Math.PI)*(.25+.5*S.rad)],i*4)}if(!K.pv){K.pv=gl.createVertexArray();K.pb=gl.createBuffer()}gl.bindVertexArray(K.pv);gl.bindBuffer(gl.ARRAY_BUFFER,K.pb);gl.bufferData(gl.ARRAY_BUFFER,a,gl.DYNAMIC_DRAW);gl.enableVertexAttribArray(0);gl.vertexAttribPointer(0,3,gl.FLOAT,false,16,0);gl.enableVertexAttribArray(1);gl.vertexAttribPointer(1,1,gl.FLOAT,false,16,12);K.use('pts',{uVP:vp,uS:K.H*.05,uC:AMB,uDot:0,uDot2:0});gl.drawArrays(gl.POINTS,0,n)}}
 A.geo.ship=ft>.5&&S.ship0&&m?[SP[0],sy+m.H*sc*.55,SP[2]]:null;A.geo.shipB=[SP[0],0,SP[2]];
 /* the place itself */
 if(rt>.01){const bh=(1.62+.68*A.bw)*(1-.55*A.bw)*(1-.05*A.cv)*(A.bw>.5?1:.3+.7*ss(-2.6,-.2,TP[2]));A.geo.bh=bh;fx(2,1,[.62,bh,0,0],[TP[0],0,TP[2],0],gc,1.05*rt,A.lock>.99&&!A.lk0?0:1);gl.depthMask(true);K.use('solid',{uVP:vp,uM:M4.rigid(A.lock>.99&&!A.lk0?.6:T*.9,.13,[TP[0],bh*.80,TP[2]]),uC:V.mul(gc,1.9*rt)});K.draw(K.octa);gl.depthMask(false)}
 if(parts.length){const n=parts.length,a=new Float32Array(n*4);parts.forEach((p,i)=>{a.set(p.p,i*4);a[i*4+3]=(1-p.t/p.l)});if(!K.pv){K.pv=gl.createVertexArray();K.pb=gl.createBuffer()}gl.bindVertexArray(K.pv);gl.bindBuffer(gl.ARRAY_BUFFER,K.pb);gl.bufferData(gl.ARRAY_BUFFER,a,gl.DYNAMIC_DRAW);gl.enableVertexAttribArray(0);gl.vertexAttribPointer(0,3,gl.FLOAT,false,16,0);gl.enableVertexAttribArray(1);gl.vertexAttribPointer(1,1,gl.FLOAT,false,16,12);K.use('pts',{uVP:vp,uS:K.H*.075,uC:AMB});gl.drawArrays(gl.POINTS,0,n)}
 K.end({uBg:P.bg,uBl:.085,uRed:A.red*.8});A.gunP=S.gun&&m&&A.ft<.5?[MS[0]*S.gun[0]+MS[8]*S.gun[1]+SP[0],sy+topAt(m,S.gun[0],S.gun[1])*sc,MS[2]*S.gun[0]+MS[10]*S.gun[1]+SP[2]]:null;A.dh=dh;overlay()}
/* many small places: one call per color */
function dots(L,vp,al,sz,edge){const gl=K.gl,M={};for(const[p,k]of L)(M[k]=M[k]||[]).push(p[0],p[1],p[2],al);if(!K.dv){K.dv=gl.createVertexArray();K.db=gl.createBuffer()}gl.bindVertexArray(K.dv);gl.bindBuffer(gl.ARRAY_BUFFER,K.db);gl.enableVertexAttribArray(0);gl.enableVertexAttribArray(1);for(const k in M){const a=new Float32Array(M[k]);gl.bufferData(gl.ARRAY_BUFFER,a,gl.DYNAMIC_DRAW);gl.vertexAttribPointer(0,3,gl.FLOAT,false,16,0);gl.vertexAttribPointer(1,1,gl.FLOAT,false,16,12);K.use('pts',{uVP:vp,uS:(sz||5)*D,uDot:1,uDot2:1,uEdge:edge?1:0,uC:edge?V.mix(KC[k]||[.6,.68,.72],[1,1,1],.35):KC[k]||[.6,.68,.72]});gl.drawArrays(gl.POINTS,0,a.length/4)}K.set({uDot:0,uDot2:0})}
/* the surface: on the whole planet, and under the map around you where a view is wide enough for it (3 km and up, all of it from 14).
   Returns what the shaders need. It fades in, a body that was here before is there at once */
const sunAt=n=>{const B=typeof SURF_SUN!=='undefined'&&SURF_SUN[n];return B&&typeof surfSunDir==='function'?[...surfSunDir(B,typeof surfNow==='function'?surfNow():Date.now()/1000),1]:[0,0,1,0]};
const groundAmt=km=>ss(3,14,km);
function skin(C,MR){const gl=K.gl,gb=A.gl>.02,gk=MR*A.ku,ga=gb?0:groundAmt(gk)*(A.bw>.5?1:.8)*A.gd*(1-A.np),n=gb?S.body:ga>.01&&S.org?S.orgN:null,B=n&&BOD[n];let e=null;
 if(B&&B[5].length){let px=9999;if(gb){const O=[0,2.35,0],a=pj(O),b=pj(V.add(O,V.mul(C.R,GR*A.gz)));px=Math.hypot(a[0]-b[0],a[1]-b[1])*D}else px=B[2]/gk*Math.min(W,H)*D*.5;e=K.pics.get(n,B[5],px)}
 K.bt=e;const now=performance.now();if(!e)A.tx0=null;else if(A.txN!==n||A.tx0==null)A.tx0=A.txN===n&&A.txW?now:now-600;A.txN=n;A.txW=!!n&&!e;const f=e?ss(0,600,now-A.tx0):0;if(e&&f<1)wake=Math.max(wake,3);
 gl.activeTexture(gl.TEXTURE2);gl.bindTexture(gl.TEXTURE_2D,e?e.tex:K.black);gl.activeTexture(gl.TEXTURE0);const o=S.org||[1,0,0],h=Math.hypot(o[0],o[1])||1,E=[-o[1]/h,o[0]/h,0];
 return{uTx:2,uTa:gb?f:f*ga,uSun:e?sunAt(n):[0,0,1,0],uRk:B?B[2]:1000,uCen:o,uE:E,uN:V.cross(o,E)}}
/* a planet or moon with its named places */
const GR=2.35;function gPt(u){const lo=Math.atan2(u[1],u[0])/RAD-A.gy,la=Math.asin(cl(u[2],-1,1)),x=Math.cos(la)*Math.sin(lo*RAD),y=u[2],z=-Math.cos(la)*Math.cos(lo*RAD),c=Math.cos(A.gp*RAD),s=Math.sin(A.gp*RAD);return[x,y*c+z*s,-y*s+z*c]}
function globe(vp,C){const gl=K.gl,R=GR*A.gz,O=[0,2.35,0],a=A.gl;gl.depthMask(a>.7);K.use('globe',{...A.SK,uVP:vp,uO:O,uR:R*(.45+.55*a),uEye:C.e,uLn:P.ln,uBg:V.mul(P.bg,1.7),uRo:[A.gy,A.gp*RAD],uAl:a*a*a});K.draw(K.ball);gl.depthMask(false);const L=[],G=A.geo.gp=[];if(a>.6){for(const q of PLC[S.body]||[]){const r=Math.hypot(q[3],q[4],q[5])||1,u=[q[3]/r,q[4]/r,q[5]/r],n=gPt(u),w=V.add(O,V.mul(n,R*1.012));if(V.dot(n,V.norm(V.sub(C.e,w)))<.08)continue;L.push([w,q[1]]);G.push([q,w,n[2]])}dots(L,vp,(a*2.5-1.5),A.SK.uTa>.5?9:6,A.SK.uTa>.5);const M=A.geo.gm=[];for(const q of SPOTS.list||[])if(q.body===S.body){const n=gPt(surfUnit(q.xyz)),w=V.add(O,V.mul(n,R*1.012));if(V.dot(n,V.norm(V.sub(C.e,w)))>=.08)M.push([(S.mk||[]).find(m=>m[5]===q)||[spotName(q),'mk',0,0,{d:'Death',s:'Saved Spot',h:'Your Ship'}[q.k],q],w])}if(S.me&&S.me.body===S.body){const n=gPt(S.me.u),w=V.add(O,V.mul(n,R*1.02));A.geo.me=V.dot(n,V.norm(V.sub(C.e,w)))>.05?w:null}else A.geo.me=null}}
/* the system from above: orbits, planets, gates, stations, you and the jump */
const SCOL={star:[1,.86,.55],planet:[.62,.70,.80],gate:[.60,.46,1],moon:[.50,.56,.64],station:[.42,.48,.55],lstation:[.36,.42,.5]};
const sysL=()=>{const q=STARS[S.sys]||[];return q._l||(q._l=q.filter(r=>['star','planet','gate','station','lstation'].includes(r[1])))};
function sysXY(r){const L=sysL(),mx=Math.max(...L.filter(q=>q[1]!=='lstation').map(q=>Math.hypot(q[3],q[4]))),d=Math.hypot(r[3],r[4]),k=d?Math.pow(d/mx,.62)*5.2/d:0;return[(r[3]*k-A.sc[0])*A.sz,(r[4]*k-A.sc[1])*A.sz]}
const sysO=r=>{const a=A.sc,z=A.sz;A.sc=[0,0];A.sz=1;const p=sysXY(r);A.sc=a;A.sz=z;return p};
function system(K,vp){const gl=K.gl,a=A.sy,L=sysL(),fx=(k,mode,q,b,c,al,l,tt)=>{K.use('fx',{uVP:vp,uM:mode,uK:k,uA:q,uB:b,uC:c,uAl:al,uL:l||0,uT:tt||0,uRt:A.C.R});K.draw(K.strip)},O0=sysXY([0,0,0,0,0]),P2=L.map(r=>[r,...sysXY(r)]);const mo=Math.min(1,Math.max(0,(A.sz-1.6)/1));if(mo>.02)for(const n in BOD){const b=BOD[n];if(b[0]!==S.sys||!b[1])continue;const p=P2.find(q=>q[0][0]===b[1]),sb=Object.keys(BOD).filter(k=>BOD[k][1]===b[1]),i=sb.indexOf(n);if(!p)continue;const an=Math.atan2(b[3][1]-BOD[b[1]][3][1],b[3][0]-BOD[b[1]][3][0]),d=(.30+.13*i)*mo;P2.push([[n,'moon',b[1],...b[3]],p[1]+Math.cos(an)*d,p[2]+Math.sin(an)*d])}A.geo.sys=P2;
 for(const[r,x,z]of P2)if(r[1]==='planet'){const d=Math.hypot(x-O0[0],z-O0[1]);fx(8,0,[0,TAU,d-.05,d+.05],[O0[0],0,O0[1],0],P.ln,.55*a)}
 const find=n=>P2.find(q=>q[0][0]===n),h=find(S.at),t=find(S.to);if(h&&t)fx(4,2,[h[1],h[2],t[1],t[2]],[0,.02,0,.09],VIO,1.5*a,Math.hypot(h[1]-t[1],h[2]-t[2])*3.2,T*1.3);if(h){fx(3,0,[0,TAU,0,.42],[h[1],.02,h[2],.02],[1,1,1],a,1);fx(2,1,[.3,1.3,0,0],[h[1],0,h[2],0],[1,1,1],.8*a,0)}
 gl.depthMask(true);K.use('solid',{uVP:vp});for(const[r,x,z]of P2){const pl=r[1]==='planet'||r[1]==='star'||r[1]==='moon',z0=r[1]==='star'?.34:r[1]==='planet'?.15+.05*Math.min(1,((BOD[r[0]]||[])[2]||500)/2000):r[1]==='moon'?.075:r[1]==='gate'?.13:.05;K.set({uM:M4.rigid(.6,z0*a,[x,pl?z0*.6:.08,z]),uC:V.mul(r[0]===S.to?VIO:SCOL[r[1]],(r[1]==='star'?1.7:1)*a)});K.draw(pl?K.ball:K.octa)}gl.depthMask(false)}
/* ---- crisp letters over it ---- */
const css=(c,a)=>`rgba(${c.map(v=>Math.round(255*cl(1-Math.exp(-v*1.9),0,1)))},${a==null?1:a})`,FF='"Bahnschrift","DIN Alternate","Helvetica Neue",Arial,sans-serif';
function tx(s,x,y,z,c,al,w,ls){g2.font=`${w||600} ${z}px ${FF}`;g2.textAlign=al||'left';try{g2.letterSpacing=(ls||0)+'px'}catch(e){}g2.lineWidth=3.5;g2.lineJoin='round';g2.strokeStyle=P.css.bg+'d8';g2.strokeText(s,x,y);g2.fillStyle=c;g2.fillText(s,x,y);const m=g2.measureText(s).width;try{g2.letterSpacing='0px'}catch(e){}return m}
const pj=p=>{const q=M4.pt(A.C.vp,p);return[(q[0]*.5+.5)*W,(.5-q[1]*.5)*H,q[2]]},kmT=k=>k<1?Math.round(k*1000)+' m':k<10?k.toFixed(1)+' km':Math.round(k)+' km',turnT=r=>Math.abs(r)<4?'ON COURSE':Math.round(Math.abs(r))+'° '+(r>0?'RIGHT':'LEFT');
function overlay(){const G=A.geo,c=P.css,big=(1-A.cv)*A.fl,bx=[],hitB=b=>bx.some(q=>b[0]<q[2]&&b[2]>q[0]&&b[1]<q[3]&&b[3]>q[1]);g2.setTransform(D2,0,0,D2,0,0);g2.clearRect(0,0,W,H);const PK=A.pick=[];const slim=S.size==='slim',L0=A.pad[0],R0=W-A.pad[1];
 if(A.sy>.5){sysText();return}if(A.gl>.5){globeText();return}if(A.bw>.5){surfText();return}if(A.sy+A.gl+A.bw>.1)return;/* the emblem has no labels */if(S.em||A.em>.1)return;
 /* the outline stands on the pad until the model is there */if(!MESHES[A.k]&&S.shape&&A.ft<.5){const Z=S.shape,k=1.27/(Math.max(Z[0],Z[1]*1.15)/2),yw=G.yaw;g2.beginPath();Z[2].forEach((p,i)=>{const a=p[0]*k,b=p[1]*k,q=pj([a*Math.cos(yw)+b*Math.sin(yw),.30,-a*Math.sin(yw)+b*Math.cos(yw)]);i?g2.lineTo(q[0],q[1]):g2.moveTo(q[0],q[1])});g2.closePath();g2.fillStyle='rgba(120,132,145,.30)';g2.fill();g2.strokeStyle='#dfe5ea';g2.lineWidth=1.5;g2.lineJoin='round';g2.stroke()}
 /* what must stay readable: the numbers, the ship or the figure */
 /* a small picture: the numbers stand in one row over it, only what fits is written */const tight=W<470||!!SC.small,NX=tight?W:178,NY=tight?60:S.port?236:258,nb=[0,0,NX-6,NY],ft=A.ft>.5;bx.push(nb);const cb=tight?[0,H,0,H]:[0,H-34,170,H];
 const cx=pj([0,.5,0])[0],hw=ft?.5:1.3,tw=spinAmt(SP0),s0=pj([-hw,0,0]),s1=pj([hw,ft?2.1:1.1,0]);bx.push([s0[0],s1[1],s1[0],s0[1]+20]);bx.push(cb);
 /* shield sides: named when weak, all of them in COMBAT VIEW. FRONT stands over the dome, it covered the ship before */
 const pz=tight?17:21;g2.font=`700 ${pz}px ${FF}`;const w100=g2.measureText('100%').width+2,wide_=(s)=>{g2.font=`600 11px ${FF}`;return g2.measureText(s).width+s.length};
 /* no room beside the ship for 100% on both sides: the four boxes under the numbers take over until the picture has another size */if(tight&&!SC.boxes&&quad()&&A.cv>.3&&!ft&&tw<.5){const a=pj([-Math.cos(G.yaw)*1.86,.03,Math.sin(G.yaw)*1.86])[0],b=pj([Math.cos(G.yaw)*1.86,.03,-Math.sin(G.yaw)*1.86])[0],f=pj([-Math.sin(G.yaw)*1.8,.03,-Math.cos(G.yaw)*1.8])[1],t=pj([0,G.top,0])[1];if(Math.min(a,b)-6-w100<6||Math.max(a,b)+6+w100>W-6||f+pz+4>H-4||t-pz-6<NY)SC.boxes=true}
 if(!none()&&A.up>.5&&A.boot>.9&&!ft&&!SC.boxes)for(let i=0;i<(quad()?4:1);i++){const v=Math.round(S.sh[i]),al=Math.max(A.cv,v<60?1:0);if(al<.03)continue;const cc=v<=15?css(RED):v<=50?css(AMB):c.tx,nm=quad()?SD[i]:'SHIELD';g2.globalAlpha=al*Math.abs(1-2*tw);let b;
  /* turned: every side is named at its own spot around the ship */if(tw>.5){const an=i*90*RAD+G.yaw,q=pj([Math.sin(an)*1.9,.03,Math.cos(an)*1.9]);if(q[2]>.3){const s=q[0]>cx+24?'left':q[0]<cx-24?'right':'center',m=Math.max(w100,tight?0:wide_(nm)),x=cl(q[0],8+(s==='left'?0:s==='right'?m:m/2),R0-4-(s==='left'?m:s==='right'?0:m/2)),y=cl(q[1],24,H-14);if(!(x-60<NX&&y-20<NY)){if(!tight)tx(nm,x,y-9,11,c.lb,s,600,1);tx(v+'%',x,y+12,pz,cc,s,700);bx.push([x-54,y-22,x+54,y+16])}}g2.globalAlpha=1;continue}
  if(i===1||i===3){const s=i===1?1:-1,q=pj([Math.cos(G.yaw)*s*1.86,.03,-Math.sin(G.yaw)*s*1.86]),gp=tight?6:14,m=Math.max(w100,tight?0:wide_(nm)),x=s>0?Math.min(q[0]+gp,(tight?W-6:R0)-m):Math.max(q[0]-gp,6+m),y=s<0&&q[0]-66<NX&&q[1]-20<NY?NY+22:q[1]+2;if(!tight)tx(nm,x,y-9,11,c.lb,s>0?'left':'right',600,1);tx(v+'%',x,y+12,pz,cc,s>0?'left':'right',700);b=s>0?[x,y-22,x+50,y+16]:[x-50,y-22,x,y+16]}
  else{const fr=i===0,q=fr?pj([0,G.top,0]):pj([-Math.sin(G.yaw)*1.80,.03,-Math.cos(G.yaw)*1.80]),bm=fr&&A.rt>.05&&Math.abs(pj([G.TP[0],.5,G.TP[2]])[0]-q[0])<74,x=q[0]-(bm?84:0),y=fr?q[1]-9:q[1]+25;g2.font=`700 ${pz}px ${FF}`;const w2=g2.measureText(v+'%').width,w1=tight?0:nm.length*8.6+8,x0=cl(x-(w1+w2)/2,6,W-6-w1-w2);if(w1)tx(nm,x0,y,11,c.lb,'left',600,1);tx(v+'%',x0+w1,y+1,pz,cc,'left',700);b=[x0-4,y-18,x0+w1+w2+4,y+6]}bx.push(b);g2.globalAlpha=1}
 if(A.gunP){const p=pj(A.gunP);bx.push([p[0]-(p[0]<cx?100:14),p[1]-34,p[0]+(p[0]<cx?14:100),p[1]+4])}
 /* compass */const la=A.gd*A.fl*(1-10*(A.em||0));g2.globalAlpha=la;if(la>.02)for(const[l,b]of[['N',0],['E',90],['S',180],['W',270]]){const r=ft?2.62*.6:2.04,a=(b-G.mr)*RAD,p=pj([Math.sin(a)*r,0,Math.cos(a)*r]),bb=[p[0]-8,p[1]-9,p[0]+8,p[1]+7];if(p[2]<.3||p[0]<12||p[0]>R0-4||p[1]>H-8||[...bx,cb].some((q,i)=>i!==1&&bb[0]<q[2]&&bb[2]>q[0]&&bb[1]<q[3]&&bb[3]>q[1])||ft&&Math.abs(p[0]-cx)<46&&p[1]<s0[1]-14)continue;tx(l,p[0],p[1]+4,13,l==='N'?css(AMB):c.lb,'center',700);bx.push(bb)}g2.globalAlpha=1;
 const T3=pj([G.TP[0],0,G.TP[2]]);bx.push([T3[0]-14,T3[1]-120,T3[0]+14,T3[1]+8]);const bk=[T3[0]-26,T3[1]-150,T3[0]+26,T3[1]+14];
 if(G.ship){const p=pj(G.ship);bx.push([p[0]-100,p[1]-46,p[0]+100,p[1]+70])}
 if(A.rt>.03&&G.bh){const p=pj([G.TP[0],G.bh+.12,G.TP[2]]);bx.push([p[0]-130,p[1]-40,p[0]+66,Math.max(p[1]+32,S.port?104:56)])}
 if(big*A.gd>.25&&!tight){g2.globalAlpha=big*A.gd;const n=Math.floor(6.1*A.ku/G.stp);for(let i=1;i<=n;i++){const r=i*G.stp/A.ku;if(r<2.9)continue;const q=pj([Math.sin(-2.5)*r,0,Math.cos(-2.5)*r]),b=[q[0]-22,q[1]-10,q[0]+22,q[1]+6];if(q[2]>.3&&q[1]<H-6&&q[0]>30&&!hitB(b)){tx(kmT(i*G.stp),q[0],q[1]+3,11,c.lb,'center',500);bx.push(b)}}
  for(const[q,x,z]of G.pl.slice().sort((a,b)=>a[3]-b[3])){const p=pj([x,.30,z]),km=Math.hypot(q[2]-A.U[0],q[3]-A.U[1]);if(p[2]<.3)continue;g2.font=`600 11.5px ${FF}`;const w=g2.measureText(q[0]).width;for(const[dx,dy,al]of[[11,-1,'left'],[-11,-1,'right'],[0,-13-10,'center']]){const x0=al==='left'?p[0]+dx:al==='right'?p[0]+dx-w:p[0]-w/2,b=[x0-2,p[1]+dy-10,x0+w+2,p[1]+dy+15];if(x0<10||x0+w>R0-10||b[1]<4||b[3]>H||hitB(b))continue;bx.push(b);tx(q[0],p[0]+dx,p[1]+dy,11.5,c.tx,al,600);tx(kmT(km),p[0]+dx,p[1]+dy+12,10.5,c.lb,al,500);break}}g2.globalAlpha=1}
 /* the place. The turn is a number in the flight column only */
 if(!tight&&A.rt*A.fl>.03&&!(S.route&&S.route.ship)){const p=pj([G.TP[0],G.bh+.12,G.TP[2]]);if(p[2]>.4){g2.globalAlpha=A.rt*A.fl;const gc=css(V.mix(AMB,GRN,A.lock)),nm=S.route?S.route.n0:'';g2.font=`700 15px ${FF}`;const w=g2.measureText(nm).width,bh=G.TP[2]<-1.4,e=p[0]<NX+w/2?1:p[0]>R0-w/2-8?-1:bh?1:p[1]<44?-1:0,al=e>0?'left':e<0?'right':'center',x=e>0?Math.max(p[0]+(bh?44:20),p[1]<NY+20?NX+6:14):e<0?Math.min(p[0]-20,R0-8):p[0],y=e?Math.min(H-12,Math.max(p[1]+14,38)):Math.max(46,p[1]-10);tx(nm,x,y-17,15,'#fff',al,700);tx(kmT(G.km),x,y+2,15,gc,al,700);g2.globalAlpha=1}}
 /* failures: a line from each part to its name, two lines of text so the ship stays free */
 const LB=G.lab.filter(l=>l[2]>.05&&!ft).map(([k,p,f])=>{const q=p.map(pj);return{k,q,f,x:q.reduce((a,b)=>a+b[0],0)/q.length,y:q.reduce((a,b)=>a+b[1],0)/q.length}}).sort((a,b)=>a.y-b.y);if(LB.length){const n={l:0,r:0};LB.forEach(l=>{let d=l.x<cx-2?'l':'r';if(n[d]>n[d==='l'?'r':'l'])d=d==='l'?'r':'l';l.d=d;n[d]++});
  for(const d of['l','r']){let y0=-99;for(const l of LB.filter(l=>l.d===d)){const w=pj([d==='l'?-1.02:1.02,1.0,0])[0],m=FN[l.k].match(/^(.*) (\S+)$/),pu=.72+.28*Math.sin(T*6.5);g2.font=`700 13.5px ${FF}`;const tw=Math.max(g2.measureText(m[1]).width,g2.measureText(m[2]).width)+18;let y=Math.max(l.y-H*.20,y0+46,S.port?70:86),x0=d==='l'?w-tw:w;if(y-20<NY)x0=Math.max(x0,NX);x0=Math.min(x0,R0-tw-4);if(x0<bk[2]&&x0+tw>bk[0]&&y-20<bk[3]&&y+20>bk[1])x0=d==='l'?bk[0]-tw:bk[2];y0=y;const xe=d==='l'?x0+tw:x0;g2.globalAlpha=l.f;
    g2.strokeStyle=css(RED,.95);g2.lineWidth=1.4;const nq=l.q.reduce((a,b)=>Math.hypot(b[0]-xe,b[1]-y)<Math.hypot(a[0]-xe,a[1]-y)?b:a);for(const q of l.q){if(q===nq){g2.beginPath();g2.moveTo(xe,y);g2.lineTo(d==='l'?Math.min(q[0]-4,xe+18):Math.max(q[0]+4,xe-18),y);g2.lineTo(q[0],q[1]);g2.stroke()}g2.beginPath();g2.arc(q[0],q[1],6,0,7);g2.stroke();g2.beginPath();g2.arc(q[0],q[1],2.6,0,7);g2.fillStyle='#fff';g2.fill()}
    if(tight){g2.globalAlpha=1;continue}
    g2.fillStyle=`rgba(${Math.round(190+40*pu)},26,36,.95)`;g2.beginPath();g2.roundRect(x0,y-19,tw,38,3);g2.fill();g2.fillStyle='#ffffff40';g2.fillRect(x0+3,y-19,tw-6,1);g2.fillStyle='#fff';g2.textAlign='left';g2.fillText(m[1],x0+9,y-3);g2.fillText(m[2],x0+9,y+13);g2.globalAlpha=1}}}
 /* your ship on the map, injuries on the body */
 if(G.ship&&A.cv<.5&&!tight){const un=A.fall<.05&&S.inj.some(Boolean),p=pj(un?G.shipB:G.ship),n=inf(A.k).n,km=Math.hypot(S.ship0.e-A.U[0],S.ship0.n-A.U[1]),x=cl(S.eva?Math.max(p[0],pj([.85,1,0])[0]+32):p[0],NX+50,R0-(S.eva?50:72)),y=un?p[1]+52:Math.max(46,p[1]-12);g2.globalAlpha=A.ft;tx('YOUR SHIP',x,y-19,11,c.lb,'center',600,1);tx(S.eva?n:n+'  '+kmT(km),x,y,15,'#fff','center',700);g2.globalAlpha=1}
 if(G.fig){const nm=['TORSO','HEAD','LEFT ARM','RIGHT ARM','LEFT LEG','RIGHT LEG'],wd=['','MINOR','MODERATE','SEVERE'],yy={l:-99,r:-99};S.inj.map((v,i)=>[v,i]).filter(q=>q[0]&&G.fig[q[1]]).sort((a,b)=>G.fig[b[1]][1]-G.fig[a[1]][1]).forEach(([v,i])=>{const p=pj(G.fig[i]),d=i===0?'r':i===1?'l':p[0]<cx?'l':'r',s=nm[i],t=wd[v];let y=Math.min(H-24,Math.max(p[1]-10,yy[d]+46,tight?NY+22:0));yy[d]=y;g2.font=`700 13px ${FF}`;const tw=Math.max(g2.measureText(s).width,g2.measureText(t).width)+18,w=pj([d==='l'?-.62:.62,1,0])[0];let x0=d==='l'?w-tw:w;x0=Math.max(x0,tight?6:y-20<NY?NX:12);x0=Math.min(x0,(tight?W:R0)-tw-6);const xe=d==='l'?x0+tw:x0,co=v>2?RED:AMB;g2.strokeStyle=css(co,.95);g2.lineWidth=1.4;g2.beginPath();g2.moveTo(xe,y);g2.lineTo(d==='l'?xe+12:xe-12,y);g2.lineTo(p[0],p[1]);g2.stroke();g2.beginPath();g2.arc(p[0],p[1],2.6,0,7);g2.fillStyle='#fff';g2.fill();g2.fillStyle=v>2?'#cf1f2b':'#9a5c00';g2.beginPath();g2.roundRect(x0,y-19,tw,38,3);g2.fill();g2.fillStyle='#fff';g2.textAlign='left';g2.fillText(s,x0+9,y-3);g2.fillText(t,x0+9,y+13)})}
 /* gunner: the mark sits on the turret itself, inside the dome */
 if(A.gunP&&pj(A.gunP)[2]>.3){const p=pj(A.gunP),s='YOUR TURRET';g2.font=`700 12px ${FF}`;const w=g2.measureText(s).width+14,r=p[0]>=cx?1:-1,x0=cl(r>0?p[0]-10:p[0]-w+10,6,R0-w-6),y=p[1]-20;g2.strokeStyle='#fff';g2.lineWidth=1.5;g2.beginPath();g2.moveTo(p[0],p[1]-3);g2.lineTo(p[0],y+8);g2.stroke();g2.beginPath();g2.arc(p[0],p[1],3,0,7);g2.fillStyle='#fff';g2.fill();g2.fillStyle='#e6edf3';g2.beginPath();g2.roundRect(x0,y-10,w,18,3);g2.fill();g2.fillStyle='#0b0d10';g2.textAlign='left';g2.fillText(s,x0+7,y+3.5)}}
function sysText(){const bx=SC.keep?SC.keep(W,H):[],c=P.css,L0=A.pad[0],R0=W-A.pad[1],hb=b=>bx.some(q=>b[0]<q[2]&&b[2]>q[0]&&b[1]<q[3]&&b[3]>q[1]),rk={star:0,planet:1,moon:1.5,gate:2,station:3,lstation:4},w0=r=>r[0]===S.at?-2:r[0]===S.to?-1:rk[r[1]],al0=cl(A.sy*2-1,0,1);g2.globalAlpha=al0;
 /* the squad, sc_slate_squad_nav.py */if(window.K7SQPTS)sqText(K7SQPTS(S.sys),bx,al0,R0);
 for(const[r,x,z]of(A.geo.sys||[]).slice().sort((a,b)=>w0(a[0])-w0(b[0]))){const p=pj([x,.1,z]),me=r[0]===S.at,to=r[0]===S.to,n=r[0].replace("People's Service Station",'PSS').replace('Transit Point ',''),z0=me||to||S.sel&&S.sel.n===r[0]?15:r[1]==='planet'?14:r[1]==='gate'||r[1]==='star'?12:10.5;g2.font=`600 ${z0}px ${FF}`;const w=g2.measureText(n).width+4;const of=r[1]==='star'?24:r[1]==='planet'?17:12;for(const[dx,dy,al]of[[of,4,'left'],[-of,4,'right'],[0,-of-3,'center'],[0,of+11,'center']]){const x0=al==='left'?p[0]+dx:al==='right'?p[0]+dx-w:p[0]-w/2,b=[x0,p[1]+dy-12,x0+w,p[1]+dy+4];if(x0<8||x0+w>R0+4||b[1]<4||b[3]>H-4||hb(b))continue;bx.push(b);tx(n,p[0]+dx,p[1]+dy,z0,me?'#fff':to?'#c4b5ff':r[1]==='planet'?c.tx:c.lb,al,me||to?700:600);break}if(p[0]>0&&p[0]<R0&&p[1]>0&&p[1]<H)A.pick.push([p[0],p[1],{t:'sys',r}]);selMark(p,S.sel&&S.sel.n===r[0]);pinMark(p,S.pin[r[0]]);bx.push([p[0]-6,p[1]-6,p[0]+6,p[1]+6])}g2.globalAlpha=1}
function sqText(L,bx,al0,R0){const G=[],P3=A.geo.sys||[],at=n=>{for(let i=0;n&&i<3;i++){const q=P3.find(p=>p[0][0]===n);if(q)return[q[1],q[2]];n=((STARS[S.sys]||[]).find(r=>r[0]===n)||[])[2]}return null};
 for(const m of L){const w=m.row?at(m.row):sysXY(['','','',...m.p]);if(!w)continue;const p=pj([w[0],.1,w[1]]),g=G.find(g=>g.old===m.old&&Math.hypot(g.p[0]-p[0],g.p[1]-p[1])<14);if(g)g.ms.push(...m.ms);else G.push({p,ms:[...m.ms],old:m.old,name:m.name,age:m.age,row:m.row})}
 const on=[];for(const g of G){const[x0,y0]=g.p;if(x0<0||x0>R0||y0<0||y0>H)continue;g2.globalAlpha=al0*(g.old?.5:1);if(!g.row){g2.fillStyle='#fff';g2.beginPath();g2.arc(x0,y0,4,0,7);g2.fill()}g.ms.sort((a,b)=>a.n-b.n);let x=x0+17,y=y0-19;while(on.some(o=>Math.abs(o[1]-y)<20&&Math.abs(o[0]-x)<120))y-=20;on.push([x,y]);const b0=x-10;
  for(const m of g.ms){g2.fillStyle='#0b0e11';g2.beginPath();g2.arc(x,y,10.5,0,7);g2.fill();g2.fillStyle=m.down?css(RED):m.bad?css(AMB):'#eef3f7';g2.beginPath();g2.arc(x,y,8.5,0,7);g2.fill();g2.fillStyle=m.down?'#fff':'#0b0d10';g2.font=`700 12px ${FF}`;g2.textAlign='center';g2.fillText(m.n,x,y+4);x+=18}
  const w=tx(g.name+(g.ms.length>1?' +'+(g.ms.length-1):'')+(g.age?'  '+g.age:''),x-5,y+4,12,'#fff','left',700);bx.push([b0,y-11,x-5+w,y+11])}g2.globalAlpha=al0}
function pinMark(p,n){if(!n)return;g2.fillStyle=css(AMB);g2.beginPath();g2.arc(p[0],p[1]-17,8,0,7);g2.fill();g2.fillStyle='#0b0d10';g2.font=`700 11px ${FF}`;g2.textAlign='center';g2.fillText(n,p[0],p[1]-13)}
/* a death, a saved spot or your ship. A region also has its circle */
function mkMark(p,q){const R=q[5].r;if(R&&A.bw>.5){const G=A.geo,co=Math.cos(G.mr*RAD),si=Math.sin(G.mr*RAD);g2.beginPath();for(let i=0;i<=48;i++){const a=i/48*TAU,E=(q[2]+Math.sin(a)*R-A.U[0]-A.pan[0])/A.ku,N=(q[3]+Math.cos(a)*R-A.U[1]-A.pan[1])/A.ku,t=pj([E*co-N*si,.05,E*si+N*co]);i?g2.lineTo(t[0],t[1]):g2.moveTo(t[0],t[1])}g2.setLineDash([5,5]);g2.lineWidth=1.6;g2.strokeStyle=SPOT_C.d;g2.stroke();g2.fillStyle='rgba(255,138,148,.07)';g2.fill();g2.setLineDash([])}
 const k=q[5].k,c=SPOT_C[k];g2.save();g2.fillStyle='#0b0d10';g2.beginPath();g2.arc(p[0],p[1],12,0,7);g2.fill();g2.fillStyle=c;g2.beginPath();g2.arc(p[0],p[1],10,0,7);g2.fill();g2.translate(p[0]-7.2,p[1]-7.2);g2.scale(.6,.6);g2.fillStyle='#0b0d10';g2.fill(new Path2D(SPOT_D[k]));if(k==='d'){g2.fillStyle=c;for(const x of[9,15]){g2.beginPath();g2.arc(x,12,1.8,0,7);g2.fill()}}g2.restore()}
function selMark(p,on){if(!on)return;g2.strokeStyle='#fff';g2.lineWidth=2;g2.beginPath();g2.arc(p[0],p[1],15,0,7);g2.stroke()}
let bx0=[];function names(L,sub){const bx=bx0,c=P.css,L0=8,R0=W-A.pad[1],hb=b=>bx.some(q=>b[0]<q[2]&&b[2]>q[0]&&b[1]<q[3]&&b[3]>q[1]);bx.push(...(SC.keep?SC.keep(W,H):[]));let n=0;
 const near=q=>S.sel&&(S.sel.q?S.sel.q===q:S.sel.n===q[0]),mine=L.filter(l=>l[1][1]==='mk');
 /* your spots first: their marks keep free, one on top of another is drawn once */
 const at=[];for(const l of mine){const p=l[0];if(p[0]<0||p[0]>R0||p[1]<0||p[1]>H)continue;if(at.some(o=>Math.hypot(o[0][0]-p[0],o[0][1]-p[1])<16)&&!near(l[1])){l.skip=1;continue}at.push(l);bx.push([p[0]-13,p[1]-13,p[0]+13,p[1]+13])}
 for(const l of at.slice().reverse())mkMark(l[0],l[1]);
 for(const l of mine.concat(L.filter(l=>l[1][1]!=='mk'))){const[p,q]=l;if(l.skip||p[0]<0||p[0]>R0||p[1]<0||p[1]>H)continue;const mk=q[1]==='mk';if(mk)A.pick.unshift([p[0],p[1],{t:'poi',q}]);else A.pick.push([p[0],p[1],{t:'poi',q}]);const on=near(q);if(q[6]===0&&!on)continue;selMark(p,on);pinMark(p,S.pin[q[0]]);if(n>=26&&!on&&!S.pin[q[0]])continue;g2.font=`600 12px ${FF}`;const s2=sub&&sub(q),w=Math.max(g2.measureText(q[0]).width,s2?g2.measureText(s2).width*.9:0)+4,o=mk?16:11,h=sub?16:6;
  /* right, left, over it, under it. No room: no name */
  for(const[dx,dy,al]of mk||on?[[o,0,'left'],[-o,0,'right'],[0,-o-(sub?18:8),'center'],[0,o+12,'center']]:[[o,0,'left'],[-o,0,'right']]){const x0=al==='left'?p[0]+dx:al==='right'?p[0]+dx-w:p[0]-w/2,b=[x0,p[1]+dy-10,x0+w,p[1]+dy+h];if(x0<L0||x0+w>R0-16||b[1]<4||b[3]>H-4||hb(b))continue;bx.push(b);n++;tx(q[0],p[0]+dx,p[1]+dy+3,12,on||mk?'#fff':c.tx,al,on||mk?700:600);if(s2)tx(s2,p[0]+dx,p[1]+dy+15,10.5,c.lb,al,500);break}}}
function globeText(){g2.globalAlpha=cl(A.gl*2-1,0,1);const L=(A.geo.gp||[]).map(([q,w,z])=>[pj(w),q,z]).sort((a,b)=>a[2]-b[2]);if(A.geo.me){const p=pj(A.geo.me);g2.fillStyle='#fff';g2.beginPath();g2.arc(p[0],p[1],5,0,7);g2.fill();g2.lineWidth=1.5;g2.strokeStyle='#fff';g2.beginPath();g2.arc(p[0],p[1],10,0,7);g2.stroke();tx('YOU',p[0],p[1]-16,14,'#fff','center',700,1);bx0=[[p[0]-24,p[1]-32,p[0]+24,p[1]+12]]}names((A.geo.gm||[]).map(([q,w])=>[pj(w),q]).concat(L));bx0=[];g2.globalAlpha=1}
function surfText(){const G=A.geo,R0=W-A.pad[1],hb=b=>bx0.some(q=>b[0]<q[2]&&b[2]>q[0]&&b[1]<q[3]&&b[3]>q[1]);bx0=[];g2.globalAlpha=cl(A.bw*2-1,0,1);for(const[l,b]of[['N',0],['E',90],['S',180],['W',270]]){const a=(b-G.mr)*RAD,p=pj([Math.sin(a)*5.75,0,Math.cos(a)*5.75]);if(p[0]>12&&p[0]<R0-14&&p[1]>12&&p[1]<H-8&&!(SC.keep?SC.keep(W,H):[]).some(q=>p[0]+8>q[0]&&p[0]-8<q[2]&&p[1]+7>q[1]&&p[1]-9<q[3])){tx(l,p[0],p[1]+4,13,l==='N'?'#fff':P.css.lb,'center',700);bx0.push([p[0]-8,p[1]-9,p[0]+8,p[1]+7])}}
 const rk=S.route&&(S.route.id||S.route.n0),is=q=>rk&&(q[5]&&q[5].id||q[0])===rk&&!!S.route.id===(q[1]==='mk'),MKS=(G.mk||[]).filter(p=>!is(p[0])).map(([q,x,z])=>[pj([x,.2,z]),q]);
 if(S.route&&A.rtv>.1){const p=pj([G.TP[0],G.bh+.1,G.TP[2]]),k=(S.route.ap?'\u2248 ':'')+kmT(G.km);g2.font=`700 14px ${FF}`;const w=Math.max(g2.measureText(S.route.n0).width,g2.measureText(k).width)/2+4;tx(S.route.n0,p[0],p[1]-22,14,'#fff','center',700);tx(k,p[0],p[1]-6,13,css(V.mix(AMB,GRN,A.lock)),'center',700);const f=pj([G.TP[0],0,G.TP[2]]);bx0.push([p[0]-w,p[1]-36,p[0]+w,p[1]],[f[0]-10,p[1],f[0]+10,f[1]+8]);const q=(G.mk||[]).find(m=>is(m[0]));if(q&&q[0][5].r)mkMark([-99,-99],q[0])}
 /* YOU stands over you, or where none of your marks, no contract's number and not the route is */
 const y=pj([A.YO[0],1,A.YO[1]]),y0=pj([A.YO[0],0,A.YO[1]]);if(Math.hypot(A.YO[0],A.YO[1])<6.1){const PNS=G.pl.filter(p=>S.pin[p[0][0]]&&!is(p[0])).map(([q,x,z])=>pj([x,.2,z])),on=b=>hb(b)||PNS.some(p=>p[0]+13>b[0]&&p[0]-13<b[2]&&p[1]+4>b[1]&&p[1]-30<b[3])||MKS.some(([p])=>p[0]+13>b[0]&&p[0]-13<b[2]&&p[1]+13>b[1]&&p[1]-13<b[3]),t=[[y[0],y[1]-4],[y0[0],y0[1]+34],[y0[0]-44,y0[1]+5],[y0[0]+44,y0[1]+5]].find(q=>!on([q[0]-20,q[1]-13,q[0]+20,q[1]+3]))||[y[0],y[1]-4];tx('YOU',t[0],t[1],14,'#fff','center',700,1);bx0.push([t[0]-22,t[1]-14,t[0]+22,t[1]+4],[y0[0]-16,Math.min(y[1],y0[1]-16),y0[0]+16,y0[1]+16])}
 names(MKS.concat(G.pl.filter(p=>!is(p[0])).map(([q,x,z])=>[pj([x,.2,z]),q])),q=>(q[5]&&q[5].r?'\u2248 ':'')+kmT(Math.hypot(q[2]-A.U[0],q[3]-A.U[1])));
 /* the rings' numbers go where nothing else is */
 const n=Math.floor(6.1*A.ku/G.stp);for(let i=1;i<=n;i++){const r=i*G.stp/A.ku;if(r<=1)continue;for(const a of[Math.PI,2.5,-2.5]){const p=pj([Math.sin(a)*r,0,Math.cos(a)*r]),b=[p[0]-22,p[1]-8,p[0]+22,p[1]+6];if(p[1]>H-6||p[0]<24||p[0]>R0-16||hb(b))continue;bx0.push(b);tx(kmT(i*G.stp),p[0],p[1]+3,10.5,P.css.lb,'center',500);break}}bx0=[];g2.globalAlpha=1}
/* ---- frame ---- */
let D2=1,fN=0,fT=0,fps=0,slow=0,drawn=0,SCALE=1,dN=0,f0s=0,tried=0,hold=false,HC=null;
function fit(){const b=cv.parentNode;W=b.clientWidth;H=b.clientHeight;if(!W||!H)return;SC.boxes=false;D2=Math.min(3,(devicePixelRatio||1)*SCALE);const lim=Math.min(2,D2),lad=[2,1.75,1.5,1.25,1,.8].filter(x=>x<=lim+.01);if(!lad.length||lad[0]<lim-.01)lad.unshift(lim);fit.lad=lad;D=lad[Math.min(Q,lad.length-1)];const w=Math.round(W*D),h=Math.round(H*D);if(cv.width!==w)cv.width=w;if(cv.height!==h)cv.height=h;const ow=Math.round(W*D2),oh=Math.round(H*D2);if(ov.width!==ow)ov.width=ow;if(ov.height!==oh)ov.height=oh;A.pad=SC.pads?SC.pads(W,H):[130,220,14,6];wake=2}
/* one frame, called by the page's own loop. Returns true when it drew */
function frame(now,dt){if(!K)return false;A.dt=dt;const mv=step(dt);if(wake>0)wake--;fN++;if(now-fT>500){fps=fN*1000/(now-fT);fN=0;fT=now;/* a step down has to help: a tablet held at 30 pictures a second by its battery saver keeps the sharp picture */if(!S.em&&drawn-dN>fps*.4){slow=fps<50?slow+1:0;if(slow>=3&&Q<fit.lad.length-1&&!hold){f0s=fps;Q++;slow=0;tried=now;fit()}else if(tried&&now-tried>2500){if(fps<f0s*1.12){Q--;hold=true;fit()}tried=0}}dN=drawn;}if(!mv&&wake<=0)return false;T+=dt;render();drawn++;return true}
function startScene(o){api=o.api;STARS=o.stars;cv=o.gl;ov=o.ov;g2=ov.getContext('2d');K=new GLKit(cv);
 /* ship view: drag turns the ship, tap is COMBAT VIEW. On a map: drag pans or spins, two fingers zoom and turn, tap picks */
 const pt=new Map();let mv=0,pz=null;let gb=false,mt=0,tp=0,tt=0;const inS=q=>spinIn(spinHit(W,H,SC.pads?SC.pads(W,H):A.pad),q),up=()=>1/Math.max(1,pj([.5,0,0])[0]-pj([-.5,0,0])[0]),xy=e=>[e.offsetX,e.offsetY];
 const zoomBy=f=>{if(S.br==='surf')S.bz=cl(S.bz/f,.08,130);if(S.br==='system')S.sz=cl(S.sz*f,.8,9);if(S.br==='globe')S.gz=cl(S.gz*f,.7,3.2);SC.wake()};SC.zoomBy=zoomBy;
 ov.addEventListener('pointerdown',e=>{pt.set(e.pointerId,xy(e));if(pt.size===1){mv=0;gb=!S.br&&inS(xy(e))}pz=null;mt=performance.now();if(gb)spinGrab(SP0,T0c);SC.touch=true;try{ov.setPointerCapture(e.pointerId)}catch(_){}});
 ov.addEventListener('pointermove',e=>{const o0=pt.get(e.pointerId);if(!o0)return;const n=xy(e),d=[n[0]-o0[0],n[1]-o0[1]];pt.set(e.pointerId,n);mv+=Math.hypot(d[0],d[1]);
  if(pt.size>1){const[a,b]=[...pt.values()],q=[Math.hypot(a[0]-b[0],a[1]-b[1]),Math.atan2(a[1]-b[1],a[0]-b[0])/RAD];if(pz&&!S.br&&gb&&SP0.down){spinZoom(SP0,pz[0]/q[0],T0c);SC.wake()}if(pz&&S.br){zoomBy(q[0]/pz[0]);if(S.br==='surf')S.byaw=wrap(S.byaw-wrap(q[1]-pz[1]))}pz=q;return}
  if(mv<8)return;const k=up();if(!S.br){const m0=performance.now(),dt=Math.max(.001,(m0-mt)/1000);mt=m0;if(gb&&SP0.down){spinDrag(SP0,d[0],d[1],dt,T0c);SC.wake()}return}
  if(S.br==='globe'){S.gy=wrap(S.gy-d[0]*.28/S.gz);S.gp=cl(S.gp+d[1]*.28/S.gz,-85,85)}
  else{const x=-d[0]*k,z=d[1]*k/.8;if(S.br==='surf'){const c=Math.cos(S.byaw*RAD),q=Math.sin(S.byaw*RAD),u=A.ku;S.pan=[S.pan[0]+(x*c+z*q)*u,S.pan[1]+(z*c-x*q)*u]}else S.sc=[cl(S.sc[0]+x/A.sz,-6,6),cl(S.sc[1]+z/A.sz,-6,6)]}SC.wake()});
 const end=e=>{if(!pt.has(e.pointerId))return;const p=xy(e);pt.delete(e.pointerId);pz=null;if(gb&&!pt.size)spinDrop(SP0,(performance.now()-mt)/1000,T0c);SC.touch=pt.size>0;if(e.type==='pointerup'&&mv<8&&!pt.size){if(!S.br){/* a double tap brings the view back, a single one is COMBAT VIEW. The wait is only there while the view is turned */const n1=performance.now(),two=n1-tp<320;tp=two?0:n1;clearTimeout(tt);if(two&&(spinAway(SP0)||SP0.home!=null)){spinHome(SP0,T0c);wake=3}else if(spinAway(SP0))tt=setTimeout(o.tap,330);else o.tap()}else{let b=null,bd=28;for(const q of A.pick||[]){const d=Math.hypot(q[0]-p[0],q[1]-p[1]);if(d<bd){bd=d;b=q[2]}}o.pick(b)}SC.wake()}};
 ov.addEventListener('pointerup',end);ov.addEventListener('pointercancel',end);ov.addEventListener('wheel',e=>{if(S.br){e.preventDefault();zoomBy(Math.exp(-e.deltaY*.0015))}else if(inS(xy(e))){e.preventDefault();spinZoom(SP0,Math.exp(e.deltaY*.0012),T0c);SC.wake()}},{passive:false});
 cv.addEventListener('webglcontextlost',e=>{e.preventDefault();if(K)K.pics.end();K=null});cv.addEventListener('webglcontextrestored',()=>{try{K=new GLKit(cv)}catch(x){K=null;return}for(const M of[MESHES,FIGS,BAD])for(const k in M)delete M[k];GQ={};const k=A.k;A.k='';fit();if(k)setShip(k);SC.onLost&&SC.onLost()});new ResizeObserver(fit).observe(cv.parentNode);fit()}
const SC={now:()=>T,spin:SP0,/* back to the view from above, right away */home:()=>{if(spinHome(SP0,T0c))wake=3},/* seconds a drive takes on this ship */dur:k=>((MESHES[A.k]||{}).dur||{})[k]||DRV[k],/* the model stands on the pad */get ready(){return !!MESHES[A.k]},bad:k=>!!BAD[k],info:(k,i)=>{INFO[k]=i},mesh:k=>MESHES[k],hasFig:k=>!!FIGS[k],setFail,parse,ask,get mr(){return(A.geo&&A.geo.mr)||0},S,A,P,KC,sysO,hit,fit,frame,setShip,arm,tgt,start:startScene,figAdd,css,kmT,turnT,FN,wake:n=>{wake=Math.max(wake,n||3)},scale:v=>{if(SCALE!==v){SCALE=v;if(K)fit()}},get on(){return !!K},get drawn(){return drawn},get fps(){return fps},get res(){return D}};window.K7SC=SC;
})();

/* ---- the surface behind the NAV page's SURFACE map ---- */
/* where a point of the round map is on the body. x, y: -1..1 from the middle, y up. Close up kilometres from the middle, else a globe seen from
   above, zoomed by z. null: beside the globe */
const navAt=(x,y,m)=>{const A=[0,1,2].map(i=>m.e[i]*x+m.n[i]*y);if(m.near){const q=Math.hypot(x,y)||1e-9,a=q*m.km/m.r;return[0,1,2].map(i=>m.u[i]*Math.cos(a)+A[i]/q*Math.sin(a))}const h=1-(x*x+y*y)/(m.z*m.z);return h<0?null:[0,1,2].map(i=>m.u[i]*Math.sqrt(h)+A[i]/m.z)};
const NP={gl:null,cv:null,pics:null,e:null,last:null,bad:false};
function navKit(){if(NP.gl||NP.bad)return NP.gl;const cv=document.createElement('canvas');cv.id='navPic';cv.setAttribute('aria-hidden','true');cv.style.cssText='position:absolute;pointer-events:none;z-index:0';
 const gl=cv.getContext('webgl2',{alpha:true,antialias:false,depth:false,preserveDrawingBuffer:true,powerPreference:'low-power'});if(!gl){NP.bad=true;return null}
 const v='#version 300 es\nin vec2 aP;out vec2 q;void main(){q=aP;gl_Position=vec4(aP,0.,1.);}',f='#version 300 es\nprecision highp float;in vec2 q;out vec4 o;uniform sampler2D uTx;uniform vec3 uU,uE,uN;uniform float uNear,uA,uZ;'+BODY_GLSL+
  'void main(){float r=length(q),d=r/uZ,h=1.-d*d;vec3 A=uE*q.x+uN*q.y,p=uNear>.5?uU*cos(r*uA)+A/max(r,1e-5)*sin(r*uA):uU*sqrt(max(h,0.))+A/uZ;vec3 c=bodyCalm(bodyAt(uTx,normalize(p)));float l=dot(c,vec3(.3,.59,.11));c*=mix(1.15,.38,smoothstep(.1,.6,l));if(uNear<.5)c*=.45+.55*sqrt(max(h,0.));float a=1.-smoothstep(1.-2.*fwidth(r),1.,r);if(uNear<.5)a*=1.-smoothstep(1.-2.*fwidth(d),1.,d);o=vec4(c*a,a);}',
  p=gl.createProgram();for(const[t,s]of[[gl.VERTEX_SHADER,v],[gl.FRAGMENT_SHADER,f]]){const x=gl.createShader(t);gl.shaderSource(x,s);gl.compileShader(x);if(!gl.getShaderParameter(x,gl.COMPILE_STATUS)){console.warn('nav picture',gl.getShaderInfoLog(x));NP.bad=true;return null}gl.attachShader(p,x)}
 gl.bindAttribLocation(p,0,'aP');gl.linkProgram(p);gl.useProgram(p);const b=gl.createBuffer();gl.bindBuffer(gl.ARRAY_BUFFER,b);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array([-1,-1,3,-1,-1,3]),gl.STATIC_DRAW);gl.enableVertexAttribArray(0);gl.vertexAttribPointer(0,2,gl.FLOAT,false,0,0);
 NP.p=p;NP.gl=gl;NP.cv=cv;NP.pics=new BodyPics(gl,(n,z)=>api('/api/pic?kind=body&c='+encodeURIComponent(n)+'&s='+z),()=>NP.last&&navPic(...NP.last));NP.pics.still=e=>e===NP.e;
 cv.addEventListener('webglcontextlost',()=>{NP.pics.end();cv.remove();NP.gl=NP.cv=NP.e=null});return gl}
/* svg: the map on screen, null: none. m: {n: body, r: km, u, e, n0: the middle, east and north, near, km: to the rim, z, cx, cy, R: the circle in the drawing} */
function navPic(svg,m){NP.last=svg&&m?[svg,m]:null;const off=()=>{NP.e=null;if(NP.cv)NP.cv.hidden=true};const B=m&&BOD[m.n];if(!svg||!B||!B[5].length)return off();
 const r=svg.getBoundingClientRect(),w=svg.parentNode,k=w.getBoundingClientRect(),f=k.width/w.offsetWidth||1;if(!r.width||!k.width)return off();if(!navKit())return;
 const s=Math.min(r.width/440,r.height/420),R=m.R*s,x=r.left+(r.width-440*s)/2+(m.cx-80)*s,y=r.top+(r.height-420*s)/2+m.cy*s,D=Math.min(2,devicePixelRatio||1),px=Math.max(2,Math.round(2*R*D)),cv=NP.cv,gl=NP.gl;
 const e=NP.e=NP.pics.get(m.n,B[5],(m.near?m.r/m.km:m.z)*R*D);if(!e){cv.hidden=true;return}
 if(cv.parentNode!==w)w.insertBefore(cv,w.firstChild);if(getComputedStyle(w).position==='static')w.style.position='relative';if(getComputedStyle(svg).position==='static')svg.style.position='relative';svg.style.zIndex=1;
 if(cv.width!==px){cv.width=cv.height=px}Object.assign(cv.style,{left:(x-R-k.left)/f+'px',top:(y-R-k.top)/f+'px',width:2*R/f+'px',height:2*R/f+'px'});cv.hidden=false;
 const U=n=>gl.getUniformLocation(NP.p,n);gl.viewport(0,0,px,px);gl.activeTexture(gl.TEXTURE0);gl.bindTexture(gl.TEXTURE_2D,e.tex);gl.uniform1i(U('uTx'),0);gl.uniform3fv(U('uU'),m.u);gl.uniform3fv(U('uE'),m.e);gl.uniform3fv(U('uN'),m.n0);gl.uniform1f(U('uNear'),m.near?1:0);gl.uniform1f(U('uA'),m.near?m.km/m.r:0);gl.uniform1f(U('uZ'),m.near?1:m.z);gl.clearColor(0,0,0,0);gl.clear(gl.COLOR_BUFFER_BIT);gl.drawArrays(gl.TRIANGLES,0,3);
 const c=svg.querySelector('circle[fill*="sfg"]');if(c)c.setAttribute('fill-opacity','0')}
window.K7NAV={draw:navPic,at:navAt};window.K7ATLAS={BOD,PLC,v:PLV};})();
"""
