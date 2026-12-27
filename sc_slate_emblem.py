"""The Kestrel emblem of the off-server page: the logo as bevelled steel with lit teal glass, on the pad of MAIN's scene.
It turns once in 13 seconds and is the same from both sides.
Part of /live/scene.js. EMBLEM_PIC is the same piece as a picture, for phones and tablets without WebGL."""

EMBLEM_SH_JS = r"""
/* ---- the emblem: the logo's outline as bevelled pieces on a mast. Logo units, front is -z ---- */
SH.emb=[HEAD+`in vec3 aP;uniform mat4 uVP,uM;out vec3 vW,vL;void main(){vL=aP;vec4 w=uM*vec4(aP,1.);vW=w.xyz;gl_Position=uVP*w;}`,
HEAD+NOISE+`in vec3 vW,vL;out vec4 o;uniform vec3 uEye,uRc;uniform mat4 uM;uniform float uMat,uLit,uGlow,uSw,uCut,uPul,uRunA;uniform vec3 uRun[4];
/* a dark studio: a wide soft light above left, a tall strip on the right, a low horizon */
float env(vec3 r){float s=.035+.10*smoothstep(-.1,1.,r.y);float k=max(0.,dot(r,normalize(vec3(-.52,.62,-.58))));s+=1.75*smoothstep(.70,.985,k);
 float az=atan(r.x,-r.z);s+=1.05*(1.-smoothstep(.10,.30,abs(az-1.05)))*smoothstep(-.35,.1,r.y)*(1.-smoothstep(.55,.95,r.y));s+=.42*(1.-smoothstep(.06,.30,abs(az+1.9)))*smoothstep(-.4,.2,r.y);s+=.10*exp(-pow((r.y-.04)*9.,2.));/* a wide card in front, brighter to the left */s+=(.54-.32*smoothstep(-.7,.7,r.x))*smoothstep(-.95,-.25,r.y)*(1.-smoothstep(.15,.75,r.y))*smoothstep(.1,.8,-r.z);return s;}
void main(){if(vW.y>uCut)discard;vec3 n=normalize(cross(dFdx(vW),dFdy(vW))),v=normalize(uEye-vW);if(dot(n,v)<0.)n=-n;mat3 R=mat3(uM);vec3 nl=transpose(R)*n,al=abs(nl);
 vec2 q=al.y>.8?vL.xz:al.x>.85?vL.zy:vL.xy;vec3 T=R*(al.y>.8?vec3(0.,0.,1.):vec3(0.,1.,0.));T=normalize(T-n*dot(n,T)+1e-4);
 float g=vn(vec3(q.x*5.,q.y*210.,1.))*.55+vn(vec3(q.x*16.+7.,q.y*520.,4.))*.45-.5;float f=1.-max(0.,dot(n,v));vec3 c;
 float up=max(0.,-n.y)*.6+.25*(1.-al.y);
 if(uMat<.5||uMat>1.5){float s=0.,w=0.;for(int i=-3;i<=3;i++){float t=float(i)*.085+g*.16,k=exp(-t*t*9.);vec3 m=normalize(n+T*t);s+=env(reflect(-v,m))*k;w+=k;}s/=w;
  float key=max(0.,dot(n,normalize(vec3(-.45,.75,-.5))));vec3 st=uMat>1.5?vec3(.12,.135,.155):vec3(.60,.655,.72);c=st*(s*(.92+g*.5)+.10*key+.02)+vec3(.8,.86,.93)*pow(f,4.)*.30*(uMat>1.5?.4:1.);c*=mix(.20,1.,uLit);}
 else{float e=env(reflect(-v,n)),k=max(0.,dot(n,normalize(vec3(-.45,.75,-.5))));/* ribbed glass with a lamp behind it */float rb=vL.x*92.,w=fwidth(rb),rib=mix(.5+.5*cos(rb*6.2831853),.5,clamp(w*1.6,0.,1.)),hb=exp(-pow((vL.y-1.28)*2.6,2.))+.75*exp(-pow((vL.y-.30)*7.,2.));vec3 b=vec3(.03,.24,.32);c=b*(.10+.35*k)*(.7+.6*rib)+vec3(.75,.9,1.)*e*(.09+.5*pow(f,3.));c*=mix(.40,1.,uLit);c+=mix(vec3(.02,.27,.38),vec3(.20,.78,.92),hb*.8)*uLit*uPul*(.22+.78*hb)*(.72+.42*rib);}
 c+=uRc*uGlow*(up*exp(-vW.y*2.6)*.55+.05*exp(-vW.y*3.));
 if(uRunA>0.){float q=0.;for(int i=0;i<4;i++){vec2 w=vL.xy-uRun[i].xy;q+=exp(-dot(w,w)*(i==0?420.:300.))*(1.-float(i)*.24);}c+=vec3(.80,.93,1.)*q*uRunA*(uMat>.5&&uMat<1.5?.35:1.5);}
 float d=vW.y*.86+vW.x*.5;c+=vec3(.9,.96,1.)*exp(-pow((d-uSw)*7.,2.))*.7*(.3+f);c+=vec3(.62,.86,1.)*exp(-(uCut-vW.y)*26.)*2.2*step(uCut,4.);
 o=vec4(c,1.);}`];
"""

EMBLEM_TURN_JS = r"""
/* the emblem's turn. o: y the angle, v its speed, to where it stops, m how. go: turning. inn: you are in, on to the next front, it has to
   be there within three seconds. Else it coasts to a stop, but never edge-on. Both sides are a front. True while it moves */
const EMR = -.30, EMT = Math.PI * 2 / 13;
const emNew = () => ({y: EMR, v: 0, to: null, m: ''});
function emTurn(o, go, inn, dt) {
  if (go) { o.m = ''; o.v += Math.max(-dt * .35, Math.min(dt * .35, EMT - o.v)); o.y += o.v * dt; return true; }
  const m = inn ? 'in' : 'stop';
  if (o.m !== m) {
    o.m = m;
    if (inn) o.to = EMR + Math.PI * Math.ceil((o.y - EMR - .002) / Math.PI);
    else if (o.v <= .01) o.to = o.y;
    else { o.to = o.y + .45; const q = (o.to % Math.PI + Math.PI) % Math.PI; if (q > 1.05 && q < 2.09) o.to += 2.09 - q; }
  }
  const d = o.to - o.y;
  if (d < .003) { const was = o.v > 0 || d > 0; o.y = o.to; o.v = 0; return was; }
  o.v = Math.min(o.v + dt * (inn ? 3 : .3), inn ? 2.4 : EMT, Math.max(.012, d * (inn ? 3.2 : 1.3)));
  o.y += Math.min(d, o.v * dt);
  return true;
}
if (typeof module !== 'undefined') module.exports = {EMR, EMT, emNew, emTurn};
"""

EMBLEM_JS = r"""
const EMK=1.86/103,EMP={wing:[[45,4],[86,58],[68,58],[45,30],[22,58],[4,58]],body:[[45,44],[70,78],[52,78],[45,68],[38,78],[20,78]],tail:(()=>{const L=[];for(let i=0;i<=10;i++)L.push([45+3.5*Math.cos(Math.PI+i/10*Math.PI),89+3.5*Math.sin(Math.PI+i/10*Math.PI)]);for(let i=0;i<=10;i++)L.push([45+3.5*Math.cos(i/10*Math.PI),103+3.5*Math.sin(i/10*Math.PI)]);return L})()};
/* every edge moved inwards by d */
function emIn(P,d){const n=P.length;return P.map((p,i)=>{const a=P[(i+n-1)%n],b=P[(i+1)%n],u=[p[0]-a[0],p[1]-a[1]],v=[b[0]-p[0],b[1]-p[1]],lu=Math.hypot(...u)||1,lv=Math.hypot(...v)||1,n1=[-u[1]/lu,u[0]/lu],n2=[-v[1]/lv,v[0]/lv],k=1+n1[0]*n2[0]+n1[1]*n2[1];return[p[0]+(n1[0]+n2[0])/k*d,p[1]+(n1[1]+n2[1])/k*d]})}
function emBuild(){const M={0:[],1:[],2:[],f0:[],f2:[]},pt=(p,z)=>[(p[0]-45)*EMK,(106.5-p[1])*EMK+.13,z*EMK],tri=(m,...L)=>L.forEach(p=>M[m].push(...p));
 const wall=(m,A,za,B,zb)=>A.forEach((p,i)=>{const j=(i+1)%A.length,a=pt(p,za),b=pt(A[j],za),c=pt(B[i],zb),d=pt(B[j],zb);tri(m,a,b,d,a,d,c)}),cap=(m,P,z)=>{if(P.length===4)tri(m,pt(P[0],z),pt(P[1],z),pt(P[2],z),pt(P[0],z),pt(P[2],z),pt(P[3],z));else if(P.length===6)for(const q of[[0,1,2,3],[0,3,4,5]])tri(m,pt(P[q[0]],z),pt(P[q[1]],z),pt(P[q[2]],z),pt(P[q[0]],z),pt(P[q[2]],z),pt(P[q[3]],z));else for(let i=1;i<P.length-1;i++)tri(m,pt(P[0],z),pt(P[i],z),pt(P[i+1],z))};
 /* a glass seam runs round the rim, so it is lit edge-on too */
 for(const k in EMP){const P=EMP[k],t=k==='tail',b=t?.8:1.7,I=emIn(P,b),Q=emIn(P,.35);if(k==='body')wall(0,P,6-b,P,b-6);else{wall(0,P,6-b,P,1);wall(2,P,1,Q,.75);wall(1,Q,.75,Q,-.75);wall(2,Q,-.75,P,-1);wall(0,P,-1,P,b-6)}
  for(const s of[-1,1]){const z=6*s;wall(0,P,z-b*s,I,z);if(k==='body')cap(0,I,z);else{const r=emIn(P,t?1.5:3.9);wall(0,I,z,r,z);wall(2,r,z,r,z-1.5*s);cap(1,r,z-1.3*s)}}}
 /* the mast between the pieces, and the foot. The foot does not turn */
 for(const[a,b]of[[20,70],[56,92],[100,113]]){const B=[[43.4,a],[46.6,a],[46.6,b],[43.4,b]];wall(2,B,-2.2,B,2.2);cap(2,B,2.2);cap(2,B,-2.2)}
 const ring=(r0,y0,r1,y1,m)=>{for(let i=0;i<48;i++){const a=i/24*Math.PI,b=(i+1)/24*Math.PI,q=(r,y,t)=>[Math.cos(t)*r,y,Math.sin(t)*r];tri(m,q(r0,y0,a),q(r0,y0,b),q(r1,y1,b),q(r0,y0,a),q(r1,y1,b),q(r1,y1,a))}};ring(.40,.0,.40,.045,'f2');ring(.40,.045,.37,.07,'f0');ring(.37,.07,.14,.07,'f2');ring(.14,.07,.12,.10,'f0');ring(.12,.10,.0,.10,'f2');
 return Object.entries(M).filter(e=>e[1].length).map(([m,L])=>[m[0]==='f',+m.replace('f',''),K.mesh(new Float32Array(L),null,K.gl.TRIANGLES)])}
/* a point on the outline of the wing, u 0 to 1 once round */
const EMO=(()=>{const P=EMP.wing,L=[];let s=0;for(let i=0;i<P.length;i++){const a=P[i],b=P[(i+1)%P.length],l=Math.hypot(b[0]-a[0],b[1]-a[1]);L.push([s,l,a,b]);s+=l}return{L,s}})();
function emAt(u){const s=(u%1+1)%1*EMO.s,q=EMO.L.find(x=>s<=x[0]+x[1])||EMO.L[0],k=(s-q[0])/q[1];return[(q[2][0]+(q[3][0]-q[2][0])*k-45)*EMK,(106.5-q[2][1]-(q[3][1]-q[2][1])*k)*EMK+.13,0]}
/* standing on the pad. As A.em goes to 0 it is cut away from the top */
function emDraw(vp,C){const a=A.em||0;if(a<.004)return;K.em=K.em||emBuild();const gl=K.gl,u=A.emU,on=u>=0,run=[],z=S.port?.98:1,T=M4.rigid(A.emT.y,z,[0,0,0]),F=M4.rigid(0,z,[0,0,0]);for(let i=0;i<4;i++)run.push(...(on?emAt(u-i*.022):[9,9,9]));gl.depthMask(true);
 K.use('emb',{uVP:vp,uEye:C.e,uLit:A.emLit,uGlow:A.emRing,uRc:A.emCol,uSw:A.emSw,uCut:a>.997?9:-.15+a*2.35,uPul:1+A.emPu,uRun:new Float32Array(run),uRunA:on?Math.min(1,u*6)*Math.min(1,(1-u)*5):0});
 for(const[f,m,q]of K.em){K.set({uM:f?F:T,uMat:m});K.draw(q)}gl.depthMask(false)}
/* S.em is what the page asks for, null on a server: {key, lit, ring, brk, fill, col, typ, move}. True while something moves */
function emStep(dt){const e=S.em;let mv=false;const lin=(k,to,s)=>{const v=A[k];if(v==null){A[k]=to;mv=true}else if(v!==to){A[k]=Math.abs(to-v)<=dt/s?to:v+Math.sign(to-v)*dt/s;mv=true}};lin('em',e?1:0,1);if(e){lin('emLit',e.lit,1.6);lin('emRing',e.ring,1.2);lin('emBrk',e.brk,.5);lin('emFill',e.fill,.6);if(!A.emCol)A.emCol=e.col.slice();for(let i=0;i<3;i++){const d=e.col[i]-A.emCol[i];if(Math.abs(d)>.002){A.emCol[i]+=d*Math.min(1,dt*4);mv=true}}/* one pass of light when the state changes */if(A.emKey!==e.key){A.emKey=e.key;A.emSw=-1}}else lin('emBrk',0,.4);
 {if(!A.emT){A.emT=emNew();A.emC=A.emAm=A.emJ=0}const go=!!(e&&e.move),J=go&&e.key==='join',ea=(k,to,r)=>{const d=to-A[k];if(!d)return;mv=true;A[k]=Math.abs(d)<.002?to:A[k]+d*(1-Math.exp(-dt*r))};ea('emAm',go?1:0,1.2);ea('emJ',J?1:0,1.4);
  if(A.em>0){if(emTurn(A.emT,go,!e||e.key==='in',dt))mv=true}else{A.emT=emNew();A.emAm=A.emJ=0}
  if(A.emAm>0){A.emC+=dt;mv=true}
  /* the glass breathes, quicker while joining. Then a light also runs along the edge, and one round the ring ahead of the fill */
  A.emPu=A.emAm*((1-A.emJ)*.24*Math.sin(A.emC*Math.PI/2)+A.emJ*.36*Math.sin(A.emC*Math.PI));const q=A.emC%2.7/1.5;A.emU=A.emJ>.5&&q<1?q:-1;A.emRun=A.emJ>.02&&e&&e.fill<1?A.emC%1.8/1.8:-1}
 if(A.emSw==null)A.emSw=9;if(A.emSw<4){A.emSw+=dt*1.5;mv=true}
 /* the ship or the figure comes once the emblem is gone */if(e||A.em>.1)A.emHold=1;else if(A.emHold){A.emHold=0;A.bld=0;if(MESHES[A.k])A.boot=0;mv=true}return mv}
"""

# 262 x 326 at twice the size, webp, drawn by the scene without the floor. It is laid over the page with blend mode lighten
EMBLEM_PIC = "data:image/webp;base64," + (
    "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")
