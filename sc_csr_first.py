"""CSR's first page: one page from the first start to the dashboard. It asks for the game folder when it isn't found, shows how far
the logs are read, lets you pick your main account and offers the tour. After that it never comes back.

The mark turns while the logs are read and its layers close up with them. It is drawn with WebGL2 at half the screen's frames, small
and only while the page is in front: the scan has the PC. Without WebGL2, or when it fails, the drawn mark stands there."""
import sc_csr_steel
import sc_csr_support
import sc_font

LABEL = {"TP": "Tech Preview", "HOTFIX": "Hotfix"}


def wanted(cfg, sessions):
    """True on a first start: nothing read yet and never finished before. One that was closed half way goes on."""
    first = cfg.get("first") if isinstance(cfg, dict) else None
    return first == "open" or first is None and not sessions


def accounts(data):
    """Whose main account to ask for: LIVE's, else the ones of the channel CSR opens with. {"channel", "accounts": [[handle, sessions], ...],
    most sessions first}"""
    ch = data.get("ch") or {}
    lab = "LIVE" if (ch.get("LIVE") or {}).get("accounts") else data.get("default_channel")
    rows = [[a["handle"], a["sessions"]] for a in (ch.get(lab) or {}).get("accounts") or []]
    return {"channel": lab, "accounts": sorted(rows, key=lambda r: -r[1])}


MARK_JS = r"""
/* CSR's mark as an object: three floating pieces, each of copper or steel plates with lit glass between them. open: how far the layers are apart */
const LG=(()=>{
const K=1/55,P={wing:[[45,4],[86,58],[68,58],[45,30],[22,58],[4,58]],body:[[45,44],[70,78],[52,78],[45,68],[38,78],[20,78]],tail:(()=>{const L=[],r=3;for(let i=0;i<=12;i++)L.push([45-r*Math.cos(i/12*Math.PI),91.5-r*Math.sin(i/12*Math.PI)]);for(let i=0;i<=12;i++)L.push([45+r*Math.cos(i/12*Math.PI),103+r*Math.sin(i/12*Math.PI)]);return L})()};
const inn=(P,d)=>{const n=P.length;return P.map((p,i)=>{const a=P[(i+n-1)%n],b=P[(i+1)%n],u=[p[0]-a[0],p[1]-a[1]],v=[b[0]-p[0],b[1]-p[1]],lu=Math.hypot(...u)||1,lv=Math.hypot(...v)||1,m=[-u[1]/lu,u[0]/lu],q=[-v[1]/lv,v[0]/lv],k=1+m[0]*q[0]+m[1]*q[1];return[p[0]+(m[0]+q[0])/k*d,p[1]+(m[1]+q[1])/k*d]})};
const pt=(p,z)=>[(p[0]-45)*K,(55-p[1])*K,z*K];
function build(){const G=[];/* {piece, layer, mat, tris} */const put=(piece,layer,mat)=>{let g=G.find(x=>x.piece===piece&&x.layer===layer&&x.mat===mat);if(!g)G.push(g={piece,layer,mat,t:[]});return g.t};
 const wall=(T,A,za,B,zb)=>A.forEach((p,i)=>{const j=(i+1)%A.length,a=pt(p,za),b=pt(A[j],za),c=pt(B[i],zb),d=pt(B[j],zb);T.push(...a,...b,...d,...a,...d,...c)}),cap=(T,P,z)=>{const q=(a,b,c)=>T.push(...pt(P[a],z),...pt(P[b],z),...pt(P[c],z));if(P.length===6){q(0,1,2);q(0,2,3);q(0,3,4);q(0,4,5)}else for(let i=1;i<P.length-1;i++)q(0,i,i+1)};
 for(const n in P){const O=P[n],t=n==='tail',D=n==='wing'?8:n==='body'?6.5:4,b=t?1:2;
  {/* five layers: plate, glass, core, glass, plate */const e=D/8;for(const k of[-1,1]){const L=k*2,T=put(n,L,n==='body'?0:3),z0=3.4*e*k,z1=8*e*k,I=inn(O,b*1.1);wall(T,O,z0,O,z1-b*k*1.1);wall(T,O,z1-b*k*1.1,I,z1);if(n==='wing'){const r=inn(O,4.6),r2=inn(O,5.6);wall(T,I,z1,r,z1);wall(T,r,z1,r2,z1-1.2*k);wall(put(n,L,2),r2,z1-1.2*k,r2,z0);wall(put(n,L,2),O,z0,r2,z0)}else{cap(T,I,z1);cap(put(n,L,2),O,z0)}const g=put(n,k,1),J=inn(O,t?.6:1.5);wall(g,J,3.2*e*k,J,1.6*e*k);cap(g,J,3.2*e*k);cap(g,J,1.6*e*k)}
   const T=put(n,0,2),J=inn(O,.4);wall(T,J,1.5*e,J,-1.5*e);cap(T,J,1.5*e);cap(T,J,-1.5*e)}}
 return G}
const VS=`#version 300 es
in vec3 p;uniform mat4 V,M;out vec3 w,l;void main(){l=p;vec4 q=M*vec4(p,1.);w=q.xyz;gl_Position=V*q;}`;
const FS=`#version 300 es
precision highp float;in vec3 w,l;out vec4 o;uniform vec3 eye;uniform mat4 M;uniform float mat,lit,fill,sw,emi,day,pul;
float h(vec3 x){return fract(sin(dot(x,vec3(127.1,311.7,74.7)))*43758.5453);}float vn(vec3 x){vec3 i=floor(x),f=fract(x);f=f*f*(3.-2.*f);return mix(mix(mix(h(i),h(i+vec3(1,0,0)),f.x),mix(h(i+vec3(0,1,0)),h(i+vec3(1,1,0)),f.x),f.y),mix(mix(h(i+vec3(0,0,1)),h(i+vec3(1,0,1)),f.x),mix(h(i+vec3(0,1,1)),h(i+vec3(1,1,1)),f.x),f.y),f.z);}
/* the studio: a wide soft light above left, a tall strip on the right, a warm low one behind */
float env(vec3 r){float s=mix(.03,.30,day)+mix(.10,.30,day)*smoothstep(-.3,1.,r.y);float k=max(0.,dot(r,normalize(vec3(-.5,.62,.6))));s+=1.9*smoothstep(.66,.985,k);float az=atan(r.x,r.z);
 s+=1.15*(1.-smoothstep(.09,.30,abs(az-1.02)))*smoothstep(-.6,.1,r.y)*(1.-smoothstep(.6,.95,r.y));s+=.5*(1.-smoothstep(.05,.28,abs(az+1.7)))*smoothstep(-.5,.2,r.y);s+=.5*(1.-smoothstep(.04,.22,abs(abs(az)-2.75)));
 s+=(.46-.30*smoothstep(-.7,.7,r.x))*smoothstep(-.95,-.2,r.y)*(1.-smoothstep(.15,.8,r.y))*smoothstep(.1,.85,r.z);return s;}
void main(){vec3 n=normalize(cross(dFdx(w),dFdy(w))),v=normalize(eye-w);if(dot(n,v)<0.)n=-n;mat3 R=mat3(M);vec3 nl=transpose(R)*n,a=abs(nl);/* faces are a breath convex: light rolls over them */if(a.z>.9&&(mat<.5||mat>2.5))n=normalize(n+R*vec3(l.x*.30,(l.y-.1)*.26,0.));
 vec2 q=a.z>.75?l.xy:a.x>a.y?l.zy:l.xz;vec3 T=normalize(R*(a.z>.75?vec3(0.,1.,0.):vec3(0.,0.,1.))+1e-4);T=normalize(T-n*dot(n,T)+1e-4);
 float cu0=step(2.5,mat),fw=clamp(1.6-fwidth(q.y*420.)*.9,0.,1.),g=(vn(vec3(q.x*2.2,q.y*420.,1.))*.5+vn(vec3(q.x*6.+7.,q.y*900.,4.))*.5-.5)*fw*mix(1.,.5,cu0),f=1.-max(0.,dot(n,v)),pl=fill*2.3-1.15;vec3 c;
 if(mat<.5||mat>1.5){float cu=step(2.5,mat),dk=step(1.5,mat)*(1.-cu),s=0.,k=0.;for(int i=-3;i<=3;i++){float t=float(i)*mix(.085,.10,cu)+g*.10,e=exp(-t*t*9.);s+=env(reflect(-v,normalize(n+T*t)))*e;k+=e;}s/=k;
  vec3 st=dk>.5?vec3(.13,.14,.155):cu>.5?vec3(1.02,.52,.33):vec3(.66,.71,.77);if(day>.5&&dk<.5)st*=cu>.5?.86:.80;float key=max(0.,dot(n,normalize(vec3(-.45,.75,.5))));
  s=mix(s,s*s*1.15+.03,cu*.75);c=st*(s*(.97+g*.30)+.09*key+.02)+mix(vec3(.85,.9,.96),vec3(1.,.78,.62),cu)*pow(f,4.)*.32*(1.-dk*.6);
  /* the glass throws its light on the metal beside it */c+=vec3(1.,.42,.16)*lit*(1.-smoothstep(.0,.35,abs(l.y-pl)))*.05;if(emi>.5)c*=0.;}
 else{float e=env(reflect(-v,n)),on=smoothstep(.10,-.10,l.y-pl)*lit,rb=l.x*74.,wd=fwidth(rb),rib=mix(.5+.5*cos(rb*6.2831853),.5,clamp(wd*1.6,0.,1.)),ed=exp(-abs(l.y-pl)*15.)*step(.002,fill)*step(fill,.999);
  vec3 b=mix(vec3(.10,.045,.026),vec3(.34,.20,.14),day);c=b*(.35+.5*max(0.,n.y*.5+.5))*(.7+.6*rib)+vec3(1.,.86,.76)*e*(.10+.5*pow(f,3.));
  /* a lamp in the middle of the piece, darker to its ends */float lm=.30+.70*exp(-pow((l.y-.30)*1.9,2.))+.35*exp(-pow((l.y+.75)*6.,2.));vec3 gw=(mix(vec3(.62,.15,.02),vec3(1.25,.62,.26),lm*lm)+vec3(.5,.34,.2)*pow(rib,6.)*lm)*on*pul*(.40+.60*rib)*(.35+.75*lm);c+=gw*mix(1.,.95,day);c+=vec3(1.,.78,.52)*ed*lit*1.1;if(emi>.5)c=gw+vec3(1.,.7,.4)*ed*lit;}
 float d=l.y*.8+l.x*.5;if(emi<.5)c+=vec3(1.,.93,.86)*exp(-pow((d-sw)*11.,2.))*.5*(.35+f);
 c=c/(1.+c*.28);o=vec4(c,emi>.5?0.:1.);}`;
const mul=(a,b)=>{const o=new Float32Array(16);for(let c=0;c<4;c++)for(let r=0;r<4;r++)for(let k=0;k<4;k++)o[c*4+r]+=a[k*4+r]*b[c*4+k];return o};
function view(eye,tg,fov,asp){const n=.1,f=60,t=1/Math.tan(fov/2),P=new Float32Array([t/asp,0,0,0,0,t,0,0,0,0,-(f+n)/(f-n),-1,0,0,-2*f*n/(f-n),0]);const z=[eye[0]-tg[0],eye[1]-tg[1],eye[2]-tg[2]],lz=Math.hypot(...z),Z=z.map(q=>q/lz),x=[Z[2],0,-Z[0]],lx=Math.hypot(...x),X=x.map(q=>q/lx),Y=[Z[1]*X[2]-Z[2]*X[1],Z[2]*X[0]-Z[0]*X[2],Z[0]*X[1]-Z[1]*X[0]],d=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2];
 return mul(P,new Float32Array([X[0],Y[0],Z[0],0,X[1],Y[1],Z[1],0,X[2],Y[2],Z[2],0,-d(X,eye),-d(Y,eye),-d(Z,eye),1]))}
const rot=(a,t=0,x=[0,0,0])=>{const c=Math.cos(a),s=Math.sin(a),C=Math.cos(t),S=Math.sin(t);return new Float32Array([c,s*S,-s*C,0,0,C,S,0,s,-c*S,c*C,0,x[0],x[1],x[2],1])};
return{make(cv){const gl=cv.getContext('webgl2',{alpha:true,premultipliedAlpha:true,antialias:true,preserveDrawingBuffer:false,powerPreference:'low-power'});if(!gl)return null;const sh=(t,s)=>{const o=gl.createShader(t);gl.shaderSource(o,s);gl.compileShader(o);if(!gl.getShaderParameter(o,gl.COMPILE_STATUS))throw Error(gl.getShaderInfoLog(o));return o},pr=gl.createProgram();gl.attachShader(pr,sh(gl.VERTEX_SHADER,VS));gl.attachShader(pr,sh(gl.FRAGMENT_SHADER,FS));gl.linkProgram(pr);gl.useProgram(pr);const U={},u=n=>U[n]||(U[n]=gl.getUniformLocation(pr,n)),
 G=build().map(g=>{const a=gl.createVertexArray(),b=gl.createBuffer();gl.bindVertexArray(a);gl.bindBuffer(gl.ARRAY_BUFFER,b);gl.bufferData(gl.ARRAY_BUFFER,new Float32Array(g.t),gl.STATIC_DRAW);const l=gl.getAttribLocation(pr,'p');gl.enableVertexAttribArray(l);gl.vertexAttribPointer(l,3,gl.FLOAT,false,0,0);return{...g,a,n:g.t.length/3}});
 gl.enable(gl.DEPTH_TEST);gl.enable(gl.BLEND);gl.blendFunc(gl.ONE,gl.ONE_MINUS_SRC_ALPHA);
 /* o: y turn, tilt, fill, lit, open 1 apart to 0 closed, sw light passing, day, pul, eye, tg, fov. emi: only what glows, a quarter of the size */
 return{draw(o,emi){const w=emi?cv.width>>2:cv.width,h=emi?cv.height>>2:cv.height;gl.viewport(0,0,w,h);gl.clearColor(0,0,0,0);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);gl.uniformMatrix4fv(u('V'),false,view(o.eye,o.tg,o.fov,w/h));gl.uniform3fv(u('eye'),o.eye);for(const k of['fill','lit','sw','day','pul'])gl.uniform1f(u(k),o[k]);gl.uniform1f(u('emi'),emi?1:0);
  for(const g of G){const e=o.open||0,D={wing:[0,.30,0],body:[0,-.04,0],tail:[0,-.36,0]}[g.piece],s=g.layer*.23*e,B=rot(o.y,o.tilt||0),q=[D[0]*e,D[1]*e,s];gl.uniformMatrix4fv(u('M'),false,mul(B,rot(0,0,q)));gl.uniform1f(u('mat'),g.mat);gl.bindVertexArray(g.a);gl.drawArrays(gl.TRIANGLES,0,g.n)}}}}}})();
"""

CSS = r"""
html{font-size:clamp(15px,min(1.12vw,1.95vh),25px)}body{margin:0;height:100vh;overflow:hidden;background:var(--bg);color:var(--tx);font-family:var(--font-display);--f:.3}
.sky{position:fixed;inset:0;background:radial-gradient(60vh 46vh at 72% 50%,rgba(221,148,104,calc(.03 + .11*var(--f))),transparent),radial-gradient(90vw 80vh at 72% 24%,#1b2129 0,#0f1216 46%,transparent 78%)}
[data-theme=light] .sky{background:radial-gradient(60vh 46vh at 72% 50%,rgba(225,140,84,calc(.05 + .13*var(--f))),transparent),radial-gradient(80vw 80vh at 72% 30%,#fbfcfd 0,#eef1f4 46%,transparent 80%)}
#lg{position:fixed;left:44vw;right:0;top:0;bottom:0}#lg canvas{position:absolute;inset:0;width:100%;height:100%}#bl{mix-blend-mode:screen;opacity:.5}[data-theme=light] #bl{mix-blend-mode:normal;opacity:.35}
#lg svg{display:none;position:absolute;left:50%;top:50%;height:56vh;transform:translate(-50%,-50%);filter:drop-shadow(0 1.2vh 3vh rgba(0,0,0,.45))}.flat #lg svg{display:block}.flat #lg canvas{display:none}
.tx{position:fixed;left:8.2vw;top:50%;transform:translateY(-50%);width:30rem;max-width:calc(100vw - 4rem);max-height:calc(100vh - 1rem);overflow:auto;box-sizing:content-box;padding:.3rem;margin:-.3rem}
h1{margin:0;font-weight:400;font-size:3.7rem;letter-spacing:-.012em;line-height:1.04;text-wrap:balance}.sm h1{font-size:2.7rem}
.st{display:flex;flex-wrap:wrap;gap:.2rem .9rem;margin-top:1.3rem;font-size:1.06rem;line-height:1.6rem;color:var(--lb);font-variant-numeric:tabular-nums;min-height:1.6rem}.sm .st{margin-top:.5rem}.st b{font-weight:500;color:var(--tx)}.st .bad{color:var(--bad);width:100%}
.ln{height:2px;width:24rem;max-width:100%;background:var(--l1);margin:2.7rem 0 2.1rem}.ln i{display:block;height:100%;width:0;background:var(--accent-hi);box-shadow:0 0 .7rem rgba(221,148,104,.55)}
.bt{display:flex;flex-wrap:wrap;gap:.8rem;margin-top:1.4rem}.bt button{font:500 1.06rem var(--font-display);height:2.9rem;border-radius:2px;border:0;cursor:pointer;padding:0 1.4rem}
.bt .p{background:var(--accent);color:#fff4ec;padding:0 2rem}.bt .p:hover{background:#cf7038}.bt .s{background:none;color:var(--tx);box-shadow:inset 0 0 0 1px var(--l1)}.bt .s:hover{background:var(--btnh)}button:focus-visible,input:focus-visible,.ac:focus-visible{outline:2px solid var(--accent-hi);outline-offset:3px}button:disabled{opacity:.5;cursor:default}
.pa{display:flex;gap:.8rem;margin-top:1rem}.pa input{flex:1;min-width:0;height:2.9rem;padding:0 .9rem;font:400 1rem var(--font-display);color:var(--tx);background:var(--wellbg);border:0;border-radius:2px;box-shadow:inset 0 0 0 1px var(--l1)}.pa button{font:500 1.06rem var(--font-display);height:2.9rem;border:0;border-radius:2px;background:none;color:var(--tx);box-shadow:inset 0 0 0 1px var(--l1);padding:0 1.2rem;cursor:pointer}
.ac{list-style:none;margin:1.1rem 0 1.3rem;padding:0;width:26rem;max-width:100%;max-height:calc(6*2.75rem);overflow-y:auto}.ac.mo{-webkit-mask:linear-gradient(#000 calc(100% - 2.6rem),#0003);mask:linear-gradient(#000 calc(100% - 2.6rem),#0003)}
.ac li{display:grid;grid-template-columns:1.5rem minmax(0,1fr) auto;gap:.8rem;align-items:center;height:2.75rem;box-sizing:border-box;padding:0 .9rem 0 .6rem;font-size:1.14rem;border-bottom:1px solid var(--l2);cursor:pointer}.ac li:last-child{border:0}.ac svg{width:1.15rem;height:1.15rem;fill:none;stroke:var(--lb);stroke-width:1.5;opacity:.55}.ac b{font-weight:400;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.ac span{color:var(--lb);font-size:1rem;font-variant-numeric:tabular-nums}
.ac .on{background:radial-gradient(ellipse 62% 105% at 34% 50%,rgba(185,98,47,.5),rgba(185,98,47,.18) 56%,transparent)}.ac .on b{font-weight:500}.ac .on svg{fill:var(--accent-hi);stroke:var(--accent-hi);opacity:1}.ac .on span{color:var(--tx)}.ac li:not(.on):hover{background:var(--btnh)}
.in>*{animation:in .5s ease-out both}@keyframes in{from{opacity:0}}
.lnk{margin-top:1.8rem;font-size:.92rem;line-height:1.5;color:var(--lb)}
@media (max-width:900px){#lg{left:0;bottom:52vh}.tx{left:2rem;top:auto;bottom:2.2rem;transform:none}h1,.sm h1{font-size:2.4rem}.sky{background:var(--bg)}#lg svg{height:34vh}.ac{max-height:calc(4*2.75rem)}}
@media (prefers-reduced-motion:reduce){.in>*{animation:none}}
"""

PAGE_JS = r"""
(function(){
const $=s=>document.querySelector(s),B=document.body,CALM=matchMedia('(prefers-reduced-motion:reduce)'),FACE=-.5,ez=t=>t*t*(3-2*t),esc=t=>String(t).replace(/[&<>"]/g,c=>'&#'+c.charCodeAt(0)+';'),n=v=>v.toLocaleString('en-US');
/* ---- the mark. want: how much is read, p follows it. ready: seconds since then, it turns on to its next front first */
const M={want:0,p:0,y:FACE-1.4,v:0,ready:-1,to:null,last:0,fail:false,frames:0},cv=$('#gl'),bl=$('#bl');let L=null,g2=null;
try{L=LG.make(cv);g2=bl.getContext('2d');if(!L)throw 0}catch(e){L=null;B.classList.add('flat')}
cv.addEventListener('webglcontextlost',()=>{L=null;B.classList.add('flat')});
function size(){const b=$('#lg'),w=b.clientWidth,h=b.clientHeight,d=Math.min(devicePixelRatio||1,1.5,Math.sqrt(1.3e6/Math.max(1,w*h)));cv.width=Math.max(4,w*d|0);cv.height=Math.max(4,h*d|0);bl.width=cv.width>>2;bl.height=cv.height>>2}
function draw(){if(!L)return;const day=document.documentElement.dataset.theme==='light'?1:0,a=cv.width/cv.height,far=a<.86?.86/a:1,s=M.ready,o={y:M.y,tilt:.10,fill:1,lit:.45+.55*M.p,open:1-ez(M.p),eye:[0,.25,6.6*far],tg:[0,-.03,0],fov:.445,day,sw:s>=0&&!CALM.matches?-1.6+s*1.7:9,pul:(CALM.matches?1:1+.1*Math.sin(M.last/620))*(s>=0?1+.35*Math.exp(-s*2.2):1)};
 try{L.draw(o,true);g2.globalCompositeOperation='copy';g2.filter='blur(5px)';g2.drawImage(cv,0,cv.height-bl.height,bl.width,bl.height,0,0,bl.width,bl.height);L.draw(o,false);M.frames++}catch(e){L=null;B.classList.add('flat')}
 B.style.setProperty('--f',(.3+.7*M.p).toFixed(2))}
/* thirty pictures a second at most, none while the page is behind another one */
function step(now){requestAnimationFrame(step);if(!L||document.hidden||now-M.last<32)return;const dt=Math.min(.1,(now-M.last)/1000||.03);M.last=now;const was=M.p;M.p+=(M.want-M.p)*Math.min(1,dt*2.4);if(M.want-M.p<.002)M.p=M.want;
 if(CALM.matches){M.y=FACE;if(M.p!==was||!M.one){M.one=1;draw()}return}
 if(M.done&&M.p>.995&&M.ready<0){if(M.to==null){M.to=FACE+Math.PI*Math.ceil((M.y+.25-FACE)/Math.PI)}const d=M.to-M.y;M.v=Math.min(2.3,M.v+dt*3,Math.max(.05,d*2.2));M.y+=Math.min(d,M.v*dt);if(d<.03){M.ready=0;M.y0=M.y;say()}}
 else if(M.ready>=0){M.ready+=dt;/* a slow sway round the front, never edge-on */M.y=M.y0+.26*Math.sin(M.ready*.42)}
 else{M.v+=(6.2832/14-M.v)*Math.min(1,dt*2);M.y+=M.v*dt}
 draw()}
addEventListener('resize',()=>{size();M.one=0;draw()});size();draw();requestAnimationFrame(step);window.CSRFIRST=M;
/* ---- the words */
const PH={'idle':'Starting','linking to fleet registry':'Loading Game Data','locating log files':'Finding Logs','parsing flight telemetry':'Reading Logs','merging into archive':'Saving Sessions','loading profiles':'Loading Profiles','compiling service record':'Building Your Record','embedding hull & armament imagery':'Building the Pages','complete':'Building the Pages'};
let ST='',D={},timer=0;const post=(u,b)=>fetch(u,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b||{})}).then(r=>r.json());
function show(k,h){ST=k;B.classList.toggle('sm',k==='who');$('#v').innerHTML=h;$('#v').className='in';const f=$('#v [data-f]');if(f)f.focus({preventScroll:true})}
const H='<h1>Citizen<br>Service Record</h1>';
function reading(){if(ST!=='read')show('read',H+'<div class="st" role="status"></div><div class="ln" role="progressbar" aria-label="Reading Logs" aria-valuemin="0" aria-valuemax="100"><i></i></div>');const p=D.progress||{},k=(p.phase==='parsing flight telemetry'||p.phase==='loading profiles'&&p.total>1)&&p.total,t='<b>'+(PH[p.phase]||'Starting')+'</b>'+(k?`<span>${n(p.done)} of ${n(p.total)}</span>`:''),e=$('.st');if(e._h!==t){e._h=t;e.innerHTML=t}
 const f=D.ready?1:Math.min(.99,p.frac||0);M.want=Math.max(M.want,f);$('.ln i').style.width=M.want*100+'%';$('.ln').setAttribute('aria-valuenow',Math.round(M.want*100))}
function folder(msg){show('folder',H+`<div class="st" role="status"><b>Star Citizen Folder Not Found</b>${msg?`<span class="bad">${esc(msg)}</span>`:''}</div><div class="bt"><button class="p" type="button" id="pick" data-f>Pick Folder</button><button class="s" type="button" id="paste">Paste Path</button></div><div id="pa"></div><div class="lnk">Your logs stay on this PC.<br>Fan-made, not affiliated with CIG or RSI.</div>`);
 $('#pick').onclick=()=>{note('The folder window is open. It can be behind this one.');busy(true);post('/api/pick-folder').then(j=>j.cancelled?note(''):j.ok?scan():bad((j.error||'Could not read that folder.')+' Paste the path instead.')).catch(()=>bad('The folder window did not open. Paste the path instead.')).finally(()=>busy(false))};
 $('#paste').onclick=()=>{if($('#path')){$('#path').focus();return}$('#pa').innerHTML='<div class="pa"><input id="path" type="text" spellcheck="false" aria-label="Path of the StarCitizen folder" placeholder="C:\\Program Files\\Roberts Space Industries\\StarCitizen"><button type="button" id="use">Use</button></div>';const go=()=>{const path=$('#path').value.trim();if(!path)return $('#path').focus();busy(true);note('Checking the folder');post('/api/set-folder',{path}).then(j=>j.ok?scan():bad(j.error||'No Star Citizen logs in that folder.')).catch(gone).finally(()=>busy(false))};$('#use').onclick=go;$('#path').onkeydown=e=>{if(e.key==='Enter')go()};$('#path').focus()}}
const busy=on=>document.querySelectorAll('#v button').forEach(b=>b.disabled=on),note=t=>{const e=$('.st');e.innerHTML='<b>'+(t?esc(t):'Star Citizen Folder Not Found')+'</b>'},bad=t=>{const e=$('.st');if(e)e.innerHTML='<b>Star Citizen Folder Not Found</b><span class="bad">'+esc(t)+'</span>'},gone=()=>failed('CSR is not running. Start it again.',true);
function scan(){D={progress:{}};M.want=0;WAIT=Date.now()+4000;reading();post('/api/refresh').catch(()=>{});poll()}
function failed(t,off){show('fail',H+`<div class="st" role="alert"><b>${off?'No Connection':'Logs Not Read'}</b><span class="bad">${esc(t)}</span></div><div class="bt"><button class="p" type="button" id="again" data-f>Try Again</button>${off?'':'<button class="s" type="button" id="other">Pick Another Folder</button><button class="s" type="button" id="supb">Save Support File</button>'}</div>`);if($('#supb'))$('#supb').onclick=()=>CSRSupport.open();$('#again').onclick=()=>off?location.reload():scan();if($('#other'))$('#other').onclick=()=>folder()}
/* everything is read. The words change when the mark is whole and faces you, at once when it stands */
function say(){const w=D.who||{},A=w.accounts||[];A.length>1&&!D.main?who(w):ready()}
function who(w){const A=w.accounts;let at=0;show('who',`<h1>Main Account</h1><div class="st"><span>${A.length} Accounts on ${esc(D.label||w.channel)}</span></div><ul class="ac ${A.length>6?'mo':''}" role="listbox" aria-label="Main Account" tabindex="0" data-f>${A.map(([a,k],i)=>`<li role="option" id="a${i}" data-i="${i}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 3.200l2.700 5.600 6.100.800-4.500 4.200 1.100 6.100L12 17l-5.400 2.900 1.100-6.100L3.200 9.600l6.100-.8z"/></svg><b>${esc(a)}</b><span>${n(k)} ${k===1?'Session':'Sessions'}</span></li>`).join('')}</ul><div class="bt"><button class="p" type="button" id="cont">Continue</button></div>`);
 const l=$('.ac'),pick=i=>{at=Math.max(0,Math.min(A.length-1,i));[...l.children].forEach((e,j)=>{e.classList.toggle('on',j===at);e.setAttribute('aria-selected',j===at)});l.setAttribute('aria-activedescendant','a'+at);l.children[at].scrollIntoView({block:'nearest'})},go=()=>{$('#cont').disabled=true;post('/api/first',{main:{[w.channel]:A[at][0]}}).then(j=>{if(j.ok)ready();else throw 0}).catch(()=>{$('#cont').disabled=false;$('.st').innerHTML='<span class="bad">Not saved. Try again.</span>'})};
 pick(0);l.onclick=e=>{const x=e.target.closest('li');if(x)pick(+x.dataset.i)};l.ondblclick=go;l.onscroll=()=>l.classList.toggle('mo',l.scrollTop+l.clientHeight<l.scrollHeight-4);l.onkeydown=e=>{const k={ArrowDown:1,ArrowUp:-1,PageDown:5,PageUp:-5,Home:-1e4,End:1e4}[e.key];if(k){e.preventDefault();pick(at+k)}else if(e.key==='Enter')go()};$('#cont').onclick=go}
function ready(){show('ready',H+`<div class="st" role="status">${D.logs?`<span>${n(D.logs)} ${D.logs===1?'Log':'Logs'}</span>`:''}<span>${n(D.sessions||0)} ${D.sessions===1?'Session':'Sessions'}</span></div><div class="bt"><button class="p" type="button" id="tour" data-f>Start Tour</button><button class="s" type="button" id="skip">Skip</button></div>`);const go=t=>{busy(true);post('/api/first',{done:true,tour:t}).then(()=>location.replace('/')).catch(gone)};$('#tour').onclick=()=>go(true);$('#skip').onclick=()=>go(false)}
let miss=0,WAIT=0;
function poll(){clearTimeout(timer);fetch('/api/first',{cache:'no-store'}).then(r=>r.json()).then(j=>{miss=0;D=j;if(j.finished){location.replace('/');return}
  if(j.ready){reading();M.done=true;if(!L||CALM.matches)setTimeout(say,L?700:0);return}
  if(j.busy){WAIT=0;reading()}else if(j.error&&Date.now()>WAIT){failed(j.error);return}else if(!j.work&&Date.now()>WAIT){folder();return}else reading();
  timer=setTimeout(poll,400)}).catch(()=>{if(++miss>8){gone();return}timer=setTimeout(poll,700)})}
document.addEventListener('visibilitychange',()=>{M.last=0;/* a page behind another one doesn't turn: the words don't wait for it */if(document.hidden&&M.done&&M.ready<0){M.y=M.y0=M.to==null?FACE:M.to;M.p=1;M.ready=0;say()}});
poll()})();
"""

HTML = (r"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1"><title>CSR</title><!--ICON-->
<script>try{if(localStorage.getItem('sc_theme')==='light')document.documentElement.setAttribute('data-theme','light')}catch(e){}</script>
<style>/*__SCROLL_CSS__*/*{box-sizing:border-box}/*FONT*/""" + sc_csr_steel.STEEL_CSS + "/*LEAN*/" + CSS + r"""</style></head><body>""" + sc_csr_steel.DEFS + r"""
<div class="sky"></div><div id="lg" aria-hidden="true"><canvas id="gl"></canvas><canvas id="bl"></canvas>""" + sc_csr_steel.LOGO + r"""</div>
<div class="tx" role="main"><div id="v"></div></div>
""" + sc_csr_support.WINDOW_HTML + r"""<script>""" + MARK_JS + PAGE_JS + r"""</script></body></html>""")


def page(scroll_css, lean_css, icon):
    return HTML.replace("/*__SCROLL_CSS__*/", scroll_css).replace("/*FONT*/", sc_font.FACE).replace("/*LEAN*/", lean_css).replace("<!--ICON-->", icon)
