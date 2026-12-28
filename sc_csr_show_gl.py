"""The 3D view: draws a ship with its paints, guns and moving parts in WebGL2, no libraries. Sent as /api/3d?k=js when the first
model is opened (sc_csr_show.py is the page's side of it).

A piece is gzip of b"SG1\0", u32 length of the JSON, JSON, then streams, each split into its first bytes, second bytes and so on:
position u16x3, joint u16, normal i8x2 (octahedron), uv u16x2, colour u8x4, second uv u16x2, index u32. The first four are zigzag
deltas to the vertex before, an index is its distance to the highest one so far, starting anew with each draw.
JSON: nv, ni, lo, sc, hi, draws [[material, first, count, first vertex, vertices, [uv scale x, y, offset x, y, the same for the second]]],
mats, two (materials seen from both sides), joints, clips, mounts, paints. Made by the bake scripts beside the game files, not in this repo.

Light and camera are those of the ship pictures, so the picture and the model look the same. It draws only when something moves.
Then it averages STILL more frames with a moving light and pixel grid, and stops."""

SHOW_GL = r"""
const Show3D=(()=>{
const STILL=24,VIEW=[-.80,.44,-.72],KEY=[.08,.80,.50],KEYC=[4.03,3.78,3.38];
const M4={id:()=>new Float32Array([1,0,0,0,0,1,0,0,0,0,1,0,0,0,0,1]),mul(a,b){const o=new Float32Array(16);for(let c=0;c<4;c++)for(let r=0;r<4;r++)o[c*4+r]=a[r]*b[c*4]+a[4+r]*b[c*4+1]+a[8+r]*b[c*4+2]+a[12+r]*b[c*4+3];return o},
persp(f,a,n,z){const t=1/Math.tan(f/2);return new Float32Array([t/a,0,0,0,0,t,0,0,0,0,(z+n)/(n-z),-1,0,0,2*z*n/(n-z),0])},ortho(w,h,n,f){return new Float32Array([1/w,0,0,0,0,1/h,0,0,0,0,-2/(f-n),0,0,0,-(f+n)/(f-n),1])},
look(e,t,u=[0,1,0]){const z=nrm(sub(e,t)),x=nrm(crs(u,z)),y=crs(z,x);return new Float32Array([x[0],y[0],z[0],0,x[1],y[1],z[1],0,x[2],y[2],z[2],0,-dot(x,e),-dot(y,e),-dot(z,e),1])},
trs(p,q=[0,0,0,1],s=1){const[x,y,z,w]=q;return new Float32Array([(1-2*(y*y+z*z))*s,2*(x*y+z*w)*s,2*(x*z-y*w)*s,0,2*(x*y-z*w)*s,(1-2*(x*x+z*z))*s,2*(y*z+x*w)*s,0,2*(x*z+y*w)*s,2*(y*z-x*w)*s,(1-2*(x*x+y*y))*s,0,...p,1])}};
const sub=(a,b)=>a.map((x,i)=>x-b[i]),crs=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2],nrm=a=>{const l=Math.hypot(...a)||1;return a.map(x=>x/l)};
const H='#version 300 es\nprecision highp float;precision highp int;precision highp sampler2D;precision highp samplerCube;precision highp sampler2DShadow;\n';
const VS=H+`layout(location=0)in vec3 p;layout(location=1)in uint j;layout(location=2)in vec2 n;layout(location=3)in vec2 u;layout(location=4)in vec4 c;layout(location=5)in vec2 u2;
uniform mat4 vp,mm;uniform vec3 lo,sc;uniform vec4 us,us2;uniform sampler2D jt;uniform float push;out vec3 P,N;out vec2 U,U2;out vec4 C;
void main(){int k=int(j&4095u)-1;mat4 J=mat4(1.);if(k>=0)J=mat4(texelFetch(jt,ivec2(0,k),0),texelFetch(jt,ivec2(1,k),0),texelFetch(jt,ivec2(2,k),0),texelFetch(jt,ivec2(3,k),0));J=mm*J;
vec3 q=vec3(n,1.-abs(n.x)-abs(n.y));float t=max(-q.z,0.);q.xy-=mix(vec2(-t),vec2(t),greaterThanEqual(q.xy,vec2(0.)));N=mat3(J)*q;P=(J*vec4(p*65535.*sc+lo,1.)).xyz;U=u*us.xy+us.zw;U2=u2*us2.xy+us2.zw;C=c;gl_Position=vp*vec4(P,1.);gl_Position.z-=push*gl_Position.w;}`;
// what the paint mirrors: dim room, cool side, big soft box front right, strips overhead
const ENV=`float box(vec3 d,vec3 c,vec3 r,vec2 s,float e){vec3 z=normalize(c),x=normalize(cross(r,z)),y=cross(z,x);float k=dot(d,z);if(k<=0.)return 0.;vec2 q=vec2(dot(d,x),dot(d,y))/k;vec2 a=smoothstep(s+e,s-e,abs(q));return a.x*a.y;}
vec3 env(vec3 d){vec3 c=mix(vec3(.02,.022,.026),vec3(.13,.16,.20),smoothstep(-.4,1.,d.y))*1.6;c+=vec3(.42,.50,.62)*smoothstep(.1,.5,dot(d,normalize(vec3(-1.,-.1,-.6))));c+=vec3(2.6,2.9,3.3)*smoothstep(.54,.72,dot(d,normalize(vec3(.85,.42,.75))));
 for(int i=-1;i<=1;i++)c+=vec3(2.2,2.25,2.3)*box(d,vec3(float(i)*.6,1.,0.),vec3(1,0,0),vec2(1.6,.10),.05);return c+vec3(.55,.6,.68)*box(d,vec3(-1.,.35,.1),vec3(0,1,0),vec2(.6,.3),.12);}`;
// one shader, four kinds of material: 0 layered paint and metal, 1 plain, 2 decal, 3 glass
const FS=H+`in vec3 P,N;in vec2 U,U2;in vec4 C;layout(location=0)out vec4 o;
uniform vec3 cam;uniform samplerCube sp,ir;uniform sampler2DShadow sm;uniform mat4 lvp;uniform vec3 L,Lc;uniform float amb,far;
uniform sampler2D Bd,Bn,Wd,Wn,Bb,Mk,St,Nm,Dt,Ha,Wm,Dc;uniform vec4 has4;uniform vec4 has,has2,has3; // Bd Bn Wd Wn | Bb Mk St Nm | Dt spec-in-Wd
uniform vec3 bt,bs,wt,ws,sA,sB,sC,em;uniform vec4 bp,wp,mp,mq; // gloss,tiling,mode,metal | same | wearbase,falloff,stiling,sopacity | alphatest,opacity,glow,wear
uniform vec3 Lt[4],Ls[4];uniform vec4 Lp[4];uniform int nl;uniform vec3 gt;uniform vec4 ird,det;uniform float hw,vA,mul;
mat3 tbn(vec3 n,vec3 p,vec2 u){vec3 a=dFdx(p),b=dFdy(p);vec2 c=dFdx(u),d=dFdy(u);vec3 e=cross(b,n),f=cross(n,a);vec3 T=e*c.x+f*d.x,B=e*c.y+f*d.y;float k=1./sqrt(max(max(dot(T,T),dot(B,B)),1e-20));return mat3(T*k,B*k,n);}
vec3 unp(vec3 t){vec2 q=t.xy*2.-1.;return vec3(q,sqrt(max(0.,1.-dot(q,q))));}
vec3 lin(vec3 c){return mix(c/12.92,pow((c+.055)/1.055,vec3(2.4)),step(.04045,c));}
float shad(vec3 p,vec3 n){vec4 q=lvp*vec4(p+n*.02*far,1.);vec3 s=q.xyz*.5+.5;if(any(greaterThan(abs(q.xyz),vec3(1.))))return 1.;float r=0.;float a=fract(sin(dot(gl_FragCoord.xy,vec2(12.9898,78.233)))*43758.5)*6.283;mat2 R=mat2(cos(a),sin(a),-sin(a),cos(a));vec2 K[8]=vec2[](vec2(-.33,.1),vec2(.6,.2),vec2(-.1,-.75),vec2(.2,.55),vec2(-.8,-.35),vec2(.75,-.5),vec2(-.55,.75),vec2(.1,-.2));for(int i=0;i<8;i++)r+=texture(sm,vec3(s.xy+R*K[i]*.0016,s.z-.0006));return r/8.;}
void main(){vec3 n=normalize(N),v=normalize(cam-P);if(!gl_FrontFacing&&TYPE!=3)n=-n;vec3 al,F;float gl,A=1.;vec3 E=vec3(0.);vec3 nt=vec3(0,0,1);
#if TYPE==0
 vec2 ub=U*bp.y;vec4 d=has.x>0.?texture(Bd,ub):vec4(1.);vec3 bn=has.y>0.?texture(Bn,ub).xyz:vec3(.5,.5,1.);al=lin(d.rgb);F=bs;gl=bn.z*bp.x;nt=unp(bn);
 if(bp.z>.5){F=bt*bs;al*=bt*.15;}else al*=bt;
 if(nl>1&&has2.y>0.){vec4 m=texture(Mk,U);vec3 w=m.rgb;float w0=clamp(1.-w.r-w.g-w.b,0.,1.);vec3 a=Lt[0]*w0+Lt[1]*w.r+(nl>2?Lt[2]*w.g:vec3(0))+(nl>3?Lt[3]*w.b:vec3(0));float s=w0+w.r+(nl>2?w.g:0.)+(nl>3?w.b:0.);al=(bp.z>.5?vec3(1.):al/max(bt,vec3(.001)))*a/max(s,.01);F=(Ls[0]*w0+Ls[1]*w.r+Ls[min(2,nl-1)]*w.g+Ls[min(3,nl-1)]*w.b)/max(w0+w.r+w.g+w.b,.01);gl=bn.z*(Lp[0].x*w0+Lp[1].x*w.r+Lp[min(2,nl-1)].x*w.g+Lp[min(3,nl-1)].x*w.b)/max(w0+w.r+w.g+w.b,.01);}
 if(has2.w>0.){vec3 q=texture(Nm,U).xyz;vec3 b=unp(q);nt=normalize(vec3(nt.xy+b.xy,nt.z*b.z));if(has3.z>0.)gl*=q.z;}
 if(has2.z>0.){vec4 s=texture(St,(has3.x>0.?U2:U)*mp.z);vec3 k=has3.w>0.?s.rrr*vec3(1,0,0):s.rgb;al=mix(al,sC,k.b*mp.w);al=mix(al,sB,k.g*mp.w);al=mix(al,sA,k.r*mp.w);}
 if(has4.z>0.){vec4 q=texture(Dc,has4.w>0.?U2:U);al=mix(al,lin(q.rgb),q.a);F=mix(F,vec3(.04),q.a);}
 if(det.x>0.){vec4 t=texture(Dt,ub*det.x);al*=mix(1.,t.r*2.,det.y);nt.xy+=(t.ga*2.-1.)*vec2(1,1)*det.z;gl*=mix(1.,(det.x<4.?mix(textureLod(Dt,ub,12.).b,t.b,.25):t.b)*2.,det.w);}
 if(mq.w>0.){float h=has2.x>0.?texture(Bb,ub).r:.5;float w=has4.y>0.?smoothstep(.62,.25,texture(Wm,U).r)*mq.w:hw>0.?clamp((C.a-.62)*2.2,0.,1.)*mq.w:0.;w=smoothstep(h*.75+.12,h*.75+.12+.12+mp.y,w+mp.x*.4);vec2 uw=U*wp.y;vec3 q=has.w>0.?texture(Wn,uw).xyz:vec3(.5,.5,.6);vec3 a=has.z>0.?lin(texture(Wd,uw).rgb):vec3(1.);vec3 s=ws;a*=wt;if(wp.z>.5){s=ws*wt;a*=.1;}else s=min(ws,vec3(.3));al=mix(al,a*(wp.w>.5?.25:1.),w);F=mix(F,s,w);gl=mix(gl,q.z*wp.x,w);nt=mix(nt,unp(q),w);}
 if(ird.x>0.){float q=abs(dot(normalize(N),v));F*=mix(vec3(1.),lin(texture(Dc,vec2(q)).rgb)*2.2,min(ird.x,1.)*.65);}
#elif TYPE==1
 vec4 d=has.x>0.?texture(Bd,U):vec4(1.);if(mq.x>0.&&d.a<mq.x)discard;al=lin(d.rgb)*bt;F=has3.y>0.?lin(texture(Wd,U).rgb)*bs:bs;vec3 q=has.y>0.?texture(Bn,U).xyz:vec3(.5,.5,.8);nt=unp(q);gl=q.z*bp.x;A=mq.y<.45?mq.y:1.;if(has4.x>0.){float k=texture(Mk,U*mp.x).g*(hw>0.?C.a:1.);k=pow(clamp(k*wp.z,0.,1.),wp.w);vec2 u=U*wp.y;vec3 a2=(has4.y>0.?lin(texture(Dt,u).rgb):vec3(1.))*wt;vec3 s2=(has4.w>0.?lin(texture(Ha,u).rgb):vec3(1.))*ws;vec3 q2=has4.z>0.?texture(Wn,u).xyz:q;al=mix(al,a2,k);F=mix(F,s2,k);gl=mix(gl,q2.z*wp.x,k);nt=mix(nt,unp(q2),k);}
#elif TYPE==2
 vec4 d=vec4(1.);vec2 uv=U;
 if(det.x>0.){mat3 Q=tbn(n,P,U);vec3 e=normalize(v*Q);vec2 st=-e.xy/max(e.z,.35)*det.x;float h=0.;vec2 s=st/10.;for(int i=0;i<10;i++){float t=(1.-textureLod(Bb,uv,0.).r)*1.;if(h>=t)break;h+=.1;uv+=s;}}
 if(has.x>0.){d=texture(Bd,uv);}else if(has2.z>0.){vec4 s=texture(St,uv);float k=max(s.r,max(s.g,s.b));d=vec4(0.);if(k<.02)discard;al=(sA*s.r+sB*s.g+sC*s.b)/k;d.a=min(k,1.)*mp.w;}
 if(has.x>0.)al=lin(d.rgb)*bt;A=d.a*mq.y;if(vA>0.)A*=C.a;if(A<.01)discard;F=bs;vec3 q=has.y>0.?texture(Bn,uv).xyz:vec3(.5,.5,1.);nt=unp(q);gl=q.z*bp.x;if(mq.z>0.)E=al*em*mq.z*.0;
#else
 al=vec3(0.);F=vec3(.05);gl=.96;if(has.y>0.){vec3 q=texture(Bn,U).xyz;nt=unp(q);nt.xy*=.5;}
#endif
 if(abs(nt.x)+abs(nt.y)>.004&&length(dFdx(U))+length(dFdy(U))>0.){n=normalize(tbn(n,P,U)*nt);}
 if(dot(n,v)<.02)n=normalize(n+v*(.02-dot(n,v)));
 float ro=clamp(1.-gl,.045,1.);vec3 dx=dFdx(n),dy=dFdy(n);ro=sqrt(min(1.,ro*ro+min(.5*(dot(dx,dx)+dot(dy,dy)),.12)));
 float nv=max(dot(n,v),1e-3),nl_=max(dot(n,L),0.);vec3 h=normalize(L+v);float nh=max(dot(n,h),0.),vh=max(dot(v,h),0.),a=ro*ro,a2=a*a,D=a2/(3.1416*pow(nh*nh*(a2-1.)+1.,2.)),k=a*.5,G=.25/((nl_*(1.-k)+k)*(nv*(1.-k)+k));vec3 Fr=F+(1.-F)*pow(1.-vh,5.);
 float s=nl_>0.?shad(P,normalize(N)):0.;float ao=1.;
#if TYPE<2
 ao=hw>0.?C.r:1.;
#if TYPE==0
 if(has4.x>0.)ao=texture(Ha,U).g;
#endif
#endif
 vec3 c=(al*(1.-Fr)/3.1416+min(D*G,40.)*Fr)*nl_*s*Lc;
 vec4 e1=vec4(-1.,-.0275,-.572,.022)*ro+vec4(1.,.0425,1.04,-.04);float a4=min(e1.x*e1.x,exp2(-9.28*nv))*e1.x+e1.y;vec2 AB=vec2(-1.04,1.04)*a4+e1.zw;vec3 Se=F*AB.x+AB.y*clamp(50.*F.g,0.,1.);
 vec3 R=reflect(-v,n);float occ=clamp(1.+dot(R,normalize(N)),0.,1.);c+=(al*texture(ir,n).rgb+textureLod(sp,R,ro*(1.7-.7*ro)*6.).rgb*Se*occ*occ*mix(ao,1.,.25))*amb*mix(ao,1.,.1)+E;c*=mix(1.,ao,.35);
#if TYPE==2
 if(mul>0.){vec3 n0=normalize(N);if(!gl_FrontFacing)n0=-n0;float s0=shad(P,n0);float a0=dot(texture(ir,n).rgb,vec3(.333))*amb+max(dot(n,L),0.)*s0*Lc.g/3.14+.03+dot(textureLod(sp,reflect(-v,n),2.5).rgb,vec3(.333))*.06,b0=dot(texture(ir,n0).rgb,vec3(.333))*amb+max(dot(n0,L),0.)*s0*Lc.g/3.14+.03+dot(textureLod(sp,reflect(-v,n0),2.5).rgb,vec3(.333))*.06;o=vec4(mix(vec3(1.),min(d.rgb*d.rgb,vec3(1.))*clamp(a0/b0,.15,3.),A),1.);if(!(dot(o.rgb,o.rgb)<1e4))o=vec4(1.);return;}
#endif
#if TYPE==3
 float f=.04+.96*pow(1.-nv,5.);vec3 R3=textureLod(sp,R,.4).rgb;c=R3*f*amb*1.0+min(D*G,40.)*f*nl_*s*Lc;A=clamp(f,0.,1.);o=vec4(c,1.);o.a=mix(mq.y,1.,f);float hi=max(gt.r,max(gt.g,gt.b)),sa=hi>0.?smoothstep(.2,.65,(hi-min(gt.r,min(gt.g,gt.b)))/hi):0.;c+=gt*.012*(texture(ir,n).rgb)+sa*gt/max(hi,.001)*(.022+.055*texture(ir,n).rgb)*(1.-f);if(!(dot(c,c)<1e8)||!(o.a>=0.))o=vec4(0.,0.,0.,1.);else o=vec4(max(c,vec3(0.)),min(o.a,1.));return;
#endif
 if(!(dot(c,c)<1e8))c=vec3(.02); // a flat triangle can break the maths
 if(!(A>=0.))A=0.;c=max(c,vec3(0.));
 o=vec4(c,A);}`;
const QV=H+`out vec2 q;void main(){q=vec2(gl_VertexID&1,gl_VertexID>>1)*2.;gl_Position=vec4(q*2.-1.,0.,1.);}`;
const CUBE=`vec3 cd(int f,vec2 u){u=u*2.-1.;return normalize(f==0?vec3(1,-u.y,-u.x):f==1?vec3(-1,-u.y,u.x):f==2?vec3(u.x,1,u.y):f==3?vec3(u.x,-1,-u.y):f==4?vec3(u.x,-u.y,1):vec3(-u.x,-u.y,-1));}`;
const KIND={layer:0,illum:1,decal:2,glass:3},hal=(i,b)=>{let f=1,r=0;while(i){f/=b;r+=f*(i%b);i=i/b|0}return r};
/* a piece unpacked: {J, vb (24 bytes a vertex), ix} */
function unpack(buf){
  const dv=new DataView(buf),n=dv.getUint32(4,true),J=JSON.parse(new TextDecoder().decode(new Uint8Array(buf,8,n))),B=new Uint8Array(buf),nv=J.nv;let at=8+n;
  if(dv.getUint32(0,true)!==0x00314753) throw Error('not a model');
  const vb=new ArrayBuffer(nv*24),s16=new Uint16Array(vb),s8=new Int8Array(vb),u8=new Uint8Array(vb),un=x=>(x>>>1)^-(x&1);
  // stream of k words a vertex: byte b of word c of vertex i sits at (c*2+b)*nv+i
  const words=(k,to)=>{for(let c=0;c<k;c++){const a=at+c*2*nv,b=a+nv;let v=0;for(let i=0;i<nv;i++){v=v+un(B[a+i]|B[b+i]<<8)&65535;s16[i*12+to+c]=v}}at+=nv*k*2};
  words(3,0);words(1,3);
  {const a=at;let x=0,y=0;for(let i=0;i<nv;i++){x=x+un(B[a+i])<<24>>24;y=y+un(B[a+nv+i])<<24>>24;s8[i*24+8]=x;s8[i*24+9]=y}at+=nv*2}
  words(2,6);
  for(let c=0;c<4;c++)for(let i=0;i<nv;i++)u8[i*24+16+c]=B[at+c*nv+i];at+=nv*4;
  for(let c=0;c<4;c++)for(let i=0;i<nv;i++)u8[i*24+20+c]=B[at+c*nv+i];at+=nv*4;
  const ni=J.ni,ix=new Uint32Array(ni);for(const d of J.draws){let hw=0;const base=d[3];for(let i=d[1],e=i+d[2];i<e;i++){const v=hw-(B[at+i]|B[at+ni+i]<<8|B[at+2*ni+i]<<16|B[at+3*ni+i]<<24);ix[i]=v+base;if(v>=hw)hw=v+1}}
  return{J,vb,ix};
}
return class{
static unpack(b){return unpack(b)}
/* get(kind, key): Promise of an ArrayBuffer (ship, gun) or Blob (tex). half: textures at half size */
constructor(canvas,get,half){this.cv=canvas;this.get=get;this.half=!!half;const g=this.g=canvas.getContext('webgl2',{antialias:false,alpha:true,premultipliedAlpha:true,powerPreference:'high-performance'});if(!g||!g.getExtension('EXT_color_buffer_float'))throw Error('no WebGL2');g.getExtension('EXT_float_blend');g.getExtension('OES_texture_float_linear');this.an=g.getExtension('EXT_texture_filter_anisotropic');
  this.pr={};this.tx=new Map();this.obj=[];this.vao0=g.createVertexArray();this.white=g.createTexture();g.bindTexture(g.TEXTURE_2D,this.white);g.texImage2D(g.TEXTURE_2D,0,g.RGBA,1,1,0,g.RGBA,g.UNSIGNED_BYTE,new Uint8Array([255,255,255,255]));
  const d=nrm(VIEW);this.home={yaw:Math.atan2(d[0],d[2]),pitch:Math.asin(d[1]),zoom:1};this.v={...this.home};this.still=0;this.raf=0;this.dead=false;canvas.addEventListener('webglcontextlost',e=>{e.preventDefault();this.dead=true;if(this.onlost&&!this.gone)this.onlost()})}
prog(k,v,f){if(this.pr[k])return this.pr[k];const g=this.g,p=g.createProgram();for(const[t,s]of[[g.VERTEX_SHADER,v],[g.FRAGMENT_SHADER,f]]){const h=g.createShader(t);g.shaderSource(h,s);g.compileShader(h);if(!g.getShaderParameter(h,g.COMPILE_STATUS))throw Error(k+': '+g.getShaderInfoLog(h));g.attachShader(p,h)}g.linkProgram(p);if(!g.getProgramParameter(p,g.LINK_STATUS))throw Error(k+g.getProgramInfoLog(p));const u={};for(let i=0;i<g.getProgramParameter(p,g.ACTIVE_UNIFORMS);i++){const n=g.getActiveUniform(p,i).name.replace('[0]','');u[n]=g.getUniformLocation(p,n)}return this.pr[k]={p,u}}
tex(h){if(!h)return null;if(this.tx.has(h))return this.tx.get(h);const pr=(async()=>{let b;try{const f=await this.get('tex',h);b=await createImageBitmap(f,{premultiplyAlpha:'none',colorSpaceConversion:'none'});if(this.half&&b.width>256){const s=await createImageBitmap(b,{resizeWidth:b.width>>1,resizeHeight:b.height>>1,resizeQuality:'medium',premultiplyAlpha:'none',colorSpaceConversion:'none'});b.close();b=s}}catch(e){if(this.gone)return null;throw e}
  if(this.gone){b.close();return null}const g=this.g,t=g.createTexture();g.bindTexture(g.TEXTURE_2D,t);g.texImage2D(g.TEXTURE_2D,0,g.RGBA8,g.RGBA,g.UNSIGNED_BYTE,b);b.close();g.generateMipmap(g.TEXTURE_2D);g.texParameteri(g.TEXTURE_2D,g.TEXTURE_MIN_FILTER,g.LINEAR_MIPMAP_LINEAR);if(this.an)g.texParameterf(g.TEXTURE_2D,this.an.TEXTURE_MAX_ANISOTROPY_EXT,8);this.tx.set(h,t);if(this.ontex)this.ontex();return t})();this.tx.set(h,pr);pr.catch(()=>this.tx.delete(h));return pr}
/* the textures a model needs in a paint */
need(O,p){const S=new Set(),T=u=>u&&S.add(u);for(const d of O.J.draws){const v=p&&p.var&&p.var[d[0]],m=v!=null?O.J.mats[v]:O.J.mats[d[0]];if(!m)continue;for(const k of['d','n','s','h','st','blend','wm','hal','dec'])T(m[k]);if(m.bl)for(const k of['m','d','n','s'])T(m.bl[k]);if(m.ir)T(m.ir.d);for(const l of[...(m.B||[]),...(m.W||[])])for(const k of['d','n','s','b','det'])T(l[k])}if(p&&p.pal)T(p.pal.dt);return[...S]}
async add(kind,key){const buf=await this.get(kind,key);if(this.gone)throw Error('gone');const{J,vb,ix}=unpack(buf),g=this.g,vao=g.createVertexArray();g.bindVertexArray(vao);const a=g.createBuffer();g.bindBuffer(g.ARRAY_BUFFER,a);g.bufferData(g.ARRAY_BUFFER,vb,g.STATIC_DRAW);for(let i=0;i<6;i++)g.enableVertexAttribArray(i);
  g.vertexAttribPointer(0,3,g.UNSIGNED_SHORT,true,24,0);g.vertexAttribIPointer(1,1,g.UNSIGNED_SHORT,24,6);g.vertexAttribPointer(2,2,g.BYTE,true,24,8);g.vertexAttribPointer(3,2,g.UNSIGNED_SHORT,true,24,12);g.vertexAttribPointer(4,4,g.UNSIGNED_BYTE,true,24,16);g.vertexAttribPointer(5,2,g.UNSIGNED_SHORT,true,24,20);
  const b=g.createBuffer();g.bindBuffer(g.ELEMENT_ARRAY_BUFFER,b);g.bufferData(g.ELEMENT_ARRAY_BUFFER,ix,g.STATIC_DRAW);g.bindVertexArray(null);const q=new Uint16Array(vb),pts=[],st=Math.max(1,J.nv/9000|0);for(let i=0;i<J.nv;i+=st){const o=i*12;pts.push(q[o]*J.sc[0]+J.lo[0],q[o+1]*J.sc[1]+J.lo[1],q[o+2]*J.sc[2]+J.lo[2],(q[o+3]&4095)-1)}
  const O={J,vao,buf:[a,b],jt:g.createTexture(),pts,m:M4.id(),pose:{},at:null,pal:null,var:null,two:new Set(J.two||[]),key};this.pose(O);return O}
drop(O){const g=this.g;O.buf.forEach(b=>g.deleteBuffer(b));g.deleteVertexArray(O.vao);g.deleteTexture(O.jt)}
/* the ship. progress(0..1) while its textures come */
async load(key,tag,progress){const O=await this.add('ship',key),P=O.J.paints||[],p=P.find(q=>q.tag===tag)||P[0],L=this.need(O,p);let n=0;progress&&progress(0);const old=this.ontex;this.ontex=()=>{n++;progress&&progress(Math.min(1,n/Math.max(1,L.length)))};try{await Promise.all(L.map(h=>this.tex(h)))}finally{this.ontex=old}if(this.gone)return null;this.obj=[O];this.paintOf(O,p);this.fit();this.wake();return O}
paintOf(O,p){O.pal=p&&p.pal||null;O.var=p&&p.var||null;O.paint=p}
async paint(tag){const O=this.obj[0];if(!O)return;const p=(O.J.paints||[]).find(q=>q.tag===tag);if(!p)return;await Promise.all(this.need(O,p).map(h=>this.tex(h)));if(this.gone||this.obj[0]!==O)return;this.paintOf(O,p);this.wake()}
/* guns: {mount path: gun class or ""} for every mount. One that has no model stays empty and is in lost: [[mount path, class]] */
async guns(want){const O=this.obj[0];if(!O)return;const run=this.gunRun=(this.gunRun||0)+1,M=O.J.mounts||[],keep=[],make=[],lost=[];for(const m of M){const c=String(want[m.path]||'').toLowerCase(),have=this.obj.find(o=>o.at&&o.at.path===m.path);if(have&&have.key===c){keep.push(have);continue}if(c)make.push([m,c])}
  const got=await Promise.all(make.map(async([m,c])=>{try{const G=await this.add('gun',c),p=(G.J.paints||[])[0];await Promise.all(this.need(G,p).map(h=>this.tex(h)));this.paintOf(G,p);G.at={o:O,path:m.path,joint:m.joint,p:m.p,q:m.q};return G}catch(e){lost.push([m.path,c]);return null}}));
  if(this.gone||run!==this.gunRun||this.obj[0]!==O){got.forEach(G=>G&&!this.gone&&this.drop(G));return}for(const o of this.obj.slice(1))if(!keep.includes(o))this.drop(o);this.obj=[O,...keep,...got.filter(Boolean)];this.lost=lost;this.wake()}
/* where a mount is in the picture, in parts of its width and height: {path: [x, y]} */
spots(){const O=this.obj[0],V=this.vp,R={};if(!O||!V)return R;const W=this.world(O);for(const m of O.J.mounts||[]){const w=m.joint>=0?M4.mul(W,O.W[m.joint]):W,[x,y,z]=m.p,q=[0,1,2].map(r=>w[r]*x+w[4+r]*y+w[8+r]*z+w[12+r]),c=[0,1,3].map(r=>V[r]*q[0]+V[4+r]*q[1]+V[8+r]*q[2]+V[12+r]);R[m.path]=[c[0]/c[2]/2+.5,.5-c[1]/c[2]/2]}return R}
/* moving parts: clip number to 0..1, in a second */
move(i,v){const O=this.obj[0];if(!O)return;this.goal=this.goal||{};this.goal[i]=v;this.wake()}
pose(O){const Js=O.J.joints||[],g=this.g,A=new Float32Array(Math.max(1,Js.length)*16);A.set(M4.id());const W=O.W=[];Js.forEach((j,k)=>{const t=j.clip==null?0:Math.min(1,Math.max(0,O.pose[j.clip]||0)),U=j.u;let i=0;while(i<U.length-2&&U[i+1]<=t)i++;const b=Math.min(i+1,U.length-1),f=b>i?Math.min(1,Math.max(0,(t-U[i])/(U[b]-U[i]))):0;let q=j.q[i].map((x,r)=>x+(j.q[b][r]-x)*f);const l=Math.hypot(...q);q=q.map(x=>x/l);const s=j.s[i].map((x,r)=>x+(j.s[b][r]-x)*f),p=j.pivot,m=M4.trs([0,0,0],q);for(let r=0;r<3;r++)m[12+r]=p[r]+s[r]-(m[r]*p[0]+m[4+r]*p[1]+m[8+r]*p[2]);W[k]=j.parent<0?m:M4.mul(W[j.parent],m);A.set(W[k],k*16)});g.bindTexture(g.TEXTURE_2D,O.jt);g.texImage2D(g.TEXTURE_2D,0,g.RGBA32F,4,Math.max(1,Js.length),0,g.RGBA,g.FLOAT,A);g.texParameteri(g.TEXTURE_2D,g.TEXTURE_MIN_FILTER,g.NEAREST);g.texParameteri(g.TEXTURE_2D,g.TEXTURE_MAG_FILTER,g.NEAREST)}
world(O){return O.at?M4.mul(M4.mul(this.world(O.at.o),O.at.joint>=0?O.at.o.W[O.at.joint]:M4.id()),M4.trs(O.at.p,O.at.q)):O.m}
/* middle and size of the ship, and the view that holds it from every side */
each(st,fn){for(const O of this.obj){const W=this.world(O),p=O.pts,mm=O.W.map(j=>M4.mul(W,j));for(let i=0;i<p.length;i+=4*st){const m=p[i+3]>=0?mm[p[i+3]]:W;fn(m[0]*p[i]+m[4]*p[i+1]+m[8]*p[i+2]+m[12],m[1]*p[i]+m[5]*p[i+1]+m[9]*p[i+2]+m[13],m[2]*p[i]+m[6]*p[i+1]+m[10]*p[i+2]+m[14])}}}
fit(){const lo=[1e9,1e9,1e9],hi=[-1e9,-1e9,-1e9];this.baseFor=null;this.each(1,(...v)=>{for(let r=0;r<3;r++){lo[r]=Math.min(lo[r],v[r]);hi[r]=Math.max(hi[r],v[r])}});this.c=lo.map((x,i)=>(x+hi[i])/2);this.dg=Math.hypot(...hi.map((x,i)=>x-lo[i]));this.v={...this.home}}
span(yaw,pitch){const d=[Math.sin(yaw)*Math.cos(pitch),Math.sin(pitch),Math.cos(yaw)*Math.cos(pitch)],R=2.56*this.dg,eye=this.c.map((x,i)=>x+d[i]*R),M=M4.look(eye,this.c),a=[1e9,1e9],b=[-1e9,-1e9];this.each(3,(p,q,r)=>{const z=-(M[2]*p+M[6]*q+M[10]*r+M[14]),x=(M[0]*p+M[4]*q+M[8]*r+M[12])/z,y=(M[1]*p+M[5]*q+M[9]*r+M[13])/z;if(x<a[0])a[0]=x;if(y<a[1])a[1]=y;if(x>b[0])b[0]=x;if(y>b[1])b[1]=y});return{a,b,M,R,eye}}
wake(){this.still=0;if(!this.raf&&!this.gone)this.raf=requestAnimationFrame(()=>this.tick())}
tick(){this.raf=0;if(this.gone||this.dead||!this.obj.length)return;const O=this.obj[0],now=performance.now(),dt=Math.min(.05,(now-(this.last||now))/1000);this.last=now;let go=false;
  if(this.goal)for(const i in this.goal){const a=O.pose[i]||0,b=this.goal[i];if(a===b)delete this.goal[i];else{O.pose[i]=Math.abs(b-a)<dt?b:a+Math.sign(b-a)*dt;go=true}}if(go){this.pose(O);this.still=0}
  if(this.spin){const s=this.spin;s.x*=.9;s.y*=.9;if(Math.abs(s.x)+Math.abs(s.y)<.0004)this.spin=null;else{this.turn(s.x,s.y);go=true}}
  this.frame(this.still);if(!this.still&&this.onmove)this.onmove();this.still++;if(go||this.still<STILL)this.raf=requestAnimationFrame(()=>this.tick());else this.last=0}
turn(x,y){this.v.yaw-=x;this.v.pitch=Math.max(-1.45,Math.min(1.45,this.v.pitch+y));this.still=0}
cube(n,mips){const g=this.g,t=g.createTexture();g.bindTexture(g.TEXTURE_CUBE_MAP,t);g.texStorage2D(g.TEXTURE_CUBE_MAP,mips,g.RGBA16F,n,n);g.texParameteri(g.TEXTURE_CUBE_MAP,g.TEXTURE_MIN_FILTER,mips>1?g.LINEAR_MIPMAP_LINEAR:g.LINEAR);return t}
envmap(){if(this.sp)return;const g=this.g,fb=this.fbE=g.createFramebuffer();g.disable(g.DEPTH_TEST);g.disable(g.BLEND);g.disable(g.CULL_FACE);this.raw=this.cube(256,9);this.sp=this.cube(256,7);this.ir=this.cube(16,1);g.bindVertexArray(this.vao0);g.bindFramebuffer(g.FRAMEBUFFER,fb);
 const p=this.prog('env',QV,H+CUBE+ENV+'in vec2 q;out vec4 o;uniform int f;void main(){vec3 c=vec3(0);for(int i=0;i<4;i++){vec2 k=q+(vec2(i&1,i>>1)-.5)/512.;c+=min(env(cd(f,k)),vec3(80.));}o=vec4(c/4.,1.);}');g.useProgram(p.p);for(let f=0;f<6;f++){g.framebufferTexture2D(g.FRAMEBUFFER,g.COLOR_ATTACHMENT0,g.TEXTURE_CUBE_MAP_POSITIVE_X+f,this.raw,0);g.viewport(0,0,256,256);g.uniform1i(p.u.f,f);g.drawArrays(g.TRIANGLES,0,3)}g.bindTexture(g.TEXTURE_CUBE_MAP,this.raw);g.generateMipmap(g.TEXTURE_CUBE_MAP);
 const HM='vec2 ham(int i,int n){uint b=uint(i);b=(b<<16)|(b>>16);b=((b&0x55555555u)<<1)|((b&0xAAAAAAAAu)>>1);b=((b&0x33333333u)<<2)|((b&0xCCCCCCCCu)>>2);b=((b&0x0F0F0F0Fu)<<4)|((b&0xF0F0F0F0u)>>4);b=((b&0x00FF00FFu)<<8)|((b&0xFF00FF00u)>>8);return vec2(float(i)/float(n),float(b)*2.3283064e-10);}\n';
 const s=this.prog('pre',QV,H+CUBE+HM+'in vec2 q;out vec4 o;uniform int f;uniform float ro;uniform samplerCube t;void main(){vec3 n=cd(f,q),u=abs(n.y)<.9?vec3(0,1,0):vec3(1,0,0),x=normalize(cross(u,n)),y=cross(n,x);vec3 c=vec3(0);float w=0.;float a=ro*ro;int N=ro>1.5?512:128;for(int i=0;i<N;i++){vec2 h=ham(i,N);float ph=6.2832*h.x;if(ro>1.5){float ct=sqrt(1.-h.y),st=sqrt(h.y);vec3 l=x*cos(ph)*st+y*sin(ph)*st+n*ct;c+=textureLod(t,l,4.).rgb;w+=1.;}else{float ct=sqrt((1.-h.y)/(1.+(a*a-1.)*h.y)),st=sqrt(1.-ct*ct);vec3 m=x*cos(ph)*st+y*sin(ph)*st+n*ct,l=reflect(-n,m);float nl=dot(n,l);if(nl>0.){float d=ct*ct*(a*a-1.)+1.,D=a*a/(3.1416*d*d);float lod=ro<.01?0.:.5*log2(6.*256.*256./(4.*3.1416)*4./(float(N)*D+.001))*1.;c+=textureLod(t,l,clamp(lod-1.,0.,7.)).rgb*nl;w+=nl;}}}o=vec4(c/max(w,.001),1.);}');g.useProgram(s.p);g.activeTexture(g.TEXTURE0);g.bindTexture(g.TEXTURE_CUBE_MAP,this.raw);g.uniform1i(s.u.t,0);
 for(let m=0;m<7;m++)for(let f=0;f<6;f++){g.framebufferTexture2D(g.FRAMEBUFFER,g.COLOR_ATTACHMENT0,g.TEXTURE_CUBE_MAP_POSITIVE_X+f,this.sp,m);g.viewport(0,0,256>>m,256>>m);g.uniform1i(s.u.f,f);g.uniform1f(s.u.ro,m/6);g.drawArrays(g.TRIANGLES,0,3)}
 for(let f=0;f<6;f++){g.framebufferTexture2D(g.FRAMEBUFFER,g.COLOR_ATTACHMENT0,g.TEXTURE_CUBE_MAP_POSITIVE_X+f,this.ir,0);g.viewport(0,0,16,16);g.uniform1i(s.u.f,f);g.uniform1f(s.u.ro,2);g.drawArrays(g.TRIANGLES,0,3)}}
targets(w,h){if(this.tw===w&&this.th===h)return;const g=this.g;this.tw=w;this.th=h;(this.old||[]).forEach(f=>f());const old=this.old=[],T=(f,F,ty,w1=w,h1=h,lin=1)=>{const t=g.createTexture();g.bindTexture(g.TEXTURE_2D,t);g.texImage2D(g.TEXTURE_2D,0,f,w1,h1,0,F,ty,null);for(const k of[g.TEXTURE_MIN_FILTER,g.TEXTURE_MAG_FILTER])g.texParameteri(g.TEXTURE_2D,k,lin?g.LINEAR:g.NEAREST);for(const k of[g.TEXTURE_WRAP_S,g.TEXTURE_WRAP_T])g.texParameteri(g.TEXTURE_2D,k,g.CLAMP_TO_EDGE);old.push(()=>g.deleteTexture(t));return t},FB=(c,d)=>{const f=g.createFramebuffer();g.bindFramebuffer(g.FRAMEBUFFER,f);if(c)g.framebufferTexture2D(g.FRAMEBUFFER,g.COLOR_ATTACHMENT0,g.TEXTURE_2D,c,0);if(d)g.framebufferTexture2D(g.FRAMEBUFFER,g.DEPTH_ATTACHMENT,g.TEXTURE_2D,d,0);old.push(()=>g.deleteFramebuffer(f));return f};
  this.ms=FB();for(const[a,f]of[[g.COLOR_ATTACHMENT0,g.RGBA16F],[g.DEPTH_ATTACHMENT,g.DEPTH_COMPONENT24]]){const r=g.createRenderbuffer();g.bindRenderbuffer(g.RENDERBUFFER,r);g.renderbufferStorageMultisample(g.RENDERBUFFER,Math.min(4,g.getParameter(g.MAX_SAMPLES)),f,w,h);g.framebufferRenderbuffer(g.FRAMEBUFFER,a,g.RENDERBUFFER,r);old.push(()=>g.deleteRenderbuffer(r))}
  this.cT=T(g.RGBA16F,g.RGBA,g.HALF_FLOAT);this.dT=T(g.DEPTH_COMPONENT24,g.DEPTH_COMPONENT,g.UNSIGNED_INT,w,h,0);this.rf=FB(this.cT,this.dT);this.aT=T(g.R8,g.RED,g.UNSIGNED_BYTE,Math.max(1,w>>1),Math.max(1,h>>1));this.af=FB(this.aT);this.sT=T(g.RGBA32F,g.RGBA,g.FLOAT,w,h,0);this.sf=FB(this.sT)}
draw(vp,eye,shadow){const g=this.g,bind=(p,n,i,t)=>{if(p.u[n]!=null){g.activeTexture(g.TEXTURE0+i);g.bindTexture(g.TEXTURE_2D,t||this.white);g.uniform1i(p.u[n],i)}},T=u=>{const t=u&&this.tx.get(u);return t&&!t.then?t:null},list=[],ship=this.obj[0];
  for(const O of this.obj){const W=this.world(O);for(const d of O.J.draws){const v=O.var&&O.var[d[0]];if(v!=null&&v<0)continue;const m=O.J.mats[v!=null?v:d[0]];if(m)list.push([KIND[m.t],O,W,m,d])}}list.sort((a,b)=>a[0]-b[0]);
  const part=(p,O,W,d)=>{g.bindVertexArray(O.vao);g.uniformMatrix4fv(p.u.mm,false,W);g.uniform3fv(p.u.lo,O.J.lo);g.uniform3fv(p.u.sc,O.J.sc);const s=d[5];g.uniform4f(p.u.us,s[0],s[1],s[2],s[3]);if(p.u.us2)g.uniform4f(p.u.us2,s[4]||0,s[5]||0,s[6]||0,s[7]||0);bind(p,'jt',0,O.jt)};
  if(shadow){const p=this.prog('sh',VS,H+'in vec2 U;uniform sampler2D Bd;uniform vec4 mq,has;void main(){if(mq.x>0.&&has.x>0.&&texture(Bd,U).a<mq.x)discard;}');g.useProgram(p.p);g.uniformMatrix4fv(p.u.vp,false,vp);g.uniform1f(p.u.push,0);for(const[t,O,W,m,d]of list){if(t>1)continue;part(p,O,W,d);bind(p,'Bd',1,T(m.d));g.uniform4f(p.u.mq,m.at||0,0,0,0);g.uniform4f(p.u.has,m.d?1:0,0,0,0);g.drawElements(g.TRIANGLES,d[2],g.UNSIGNED_INT,d[1]*4)}return}
  const S={amb:1,wear:.4,glass:.93,pom:1,dec2:1};let cur=-1,p;g.enable(g.CULL_FACE);g.frontFace(g.CCW);
  for(const[t,O,W,m,d]of list){if(t!==cur){cur=t;p=this.prog('f'+t,VS,FS.replaceAll('TYPE',t));g.useProgram(p.p);g.uniformMatrix4fv(p.u.vp,false,vp);g.uniform3fv(p.u.cam,eye);g.uniform1f(p.u.push,t===2?this.push:0);g.activeTexture(g.TEXTURE1);g.bindTexture(g.TEXTURE_CUBE_MAP,this.sp);g.uniform1i(p.u.sp,1);g.activeTexture(g.TEXTURE2);g.bindTexture(g.TEXTURE_CUBE_MAP,this.ir);g.uniform1i(p.u.ir,2);g.activeTexture(g.TEXTURE3);g.bindTexture(g.TEXTURE_2D,this.shT);g.uniform1i(p.u.sm,3);g.uniformMatrix4fv(p.u.lvp,false,this.lvp);g.uniform3fv(p.u.L,this.Ln);g.uniform3fv(p.u.Lc,KEYC);g.uniform1f(p.u.amb,S.amb);g.uniform1f(p.u.far,this.dg*.0067);
     if(t===2){g.enable(g.BLEND);g.blendFuncSeparate(g.SRC_ALPHA,g.ONE_MINUS_SRC_ALPHA,g.ZERO,g.ONE);g.depthMask(false)}else if(t===3){g.enable(g.BLEND);g.blendFuncSeparate(g.ONE,g.ONE_MINUS_SRC_ALPHA,g.ONE,g.ONE_MINUS_SRC_ALPHA);g.depthMask(false)}else{g.disable(g.BLEND);g.depthMask(true)}}
   part(p,O,W,d);const pal=m.pl||O.pal||ship.pal;if(O.two.has(d[0])||t===1&&m.at>0)g.disable(g.CULL_FACE);else g.enable(g.CULL_FACE);
   const pe=k=>pal&&k>0&&k<4?pal.e[k-1]:null,u=p.u,F=(n,...v)=>{if(u[n]!=null)g['uniform'+v.length+'f'](u[n],...v)};
  if(t===0){const b=m.B[0],w=(m.W||[])[0],q=pe(b.pal);const lt=(l)=>{const q=pe(l.pal),d=l.mode===2?[1,1,1]:l.diff||[1,1,1];return(q?q.c:l.tint).map((x,i)=>x*d[i]*(q?l.tint[i]:1))},ls=l=>{const q=pe(l.pal),a=l.sa||[1,1,1];return q?q.s:(l.spec||[.04,.04,.04]).map((x,i)=>x*a[i])},gm=l=>{const q=pe(l.pal);return(l.gl??.6)*l.gm*(q?q.g:1)*(l===b||!l.ga?1:l.ga/(b.ga||1))};
   bind(p,'Bd',4,T(b.d));bind(p,'Bn',5,T(b.n));bind(p,'Bb',8,T(b.b));bind(p,'Mk',9,T(m.blend));bind(p,'Ha',13,T(m.hal));bind(p,'Wm',14,T(m.wm));bind(p,'Dc',15,T(m.dec));F('has4',m.hal?1:0,m.wm?1:0,m.dec&&m.decA!==0?1:0,S.dec2??1);bind(p,'St',10,T(m.st));bind(p,'Nm',11,T(m.n));bind(p,'Dt',12,T(b.det));F('has',b.d?1:0,b.n?1:0,w&&w.d?1:0,w&&w.n?1:0);F('has2',b.b?1:0,m.blend?1:0,m.st?1:0,m.n?1:0);F('has3',m.u2?1:0,0,1,0);if(m.ir&&m.ir.d&&!m.dec){bind(p,'Dc',15,T(m.ir.d));F('ird',m.ir.k,0,0,0)}else F('ird',0,0,0,0);
   F('bt',...lt(b));F('bs',...ls(b));F('bp',gm(b),(b.uv||1)*(b.til||1),b.mode===2?1:0,0);g.uniform1i(u.nl,m.B.length);if(m.B.length>1)for(let i=0;i<4;i++){const l=m.B[Math.min(i,m.B.length-1)];g.uniform3fv(g.getUniformLocation(p.p,'Lt['+i+']'),lt(l).map((x,i)=>l.mode===2?0:x*((l.avg||[1,1,1])[i])/Math.max(.02,(b.avg||[1,1,1])[i])));g.uniform3fv(g.getUniformLocation(p.p,'Ls['+i+']'),l.mode===2?lt(l).map((x,i)=>x*(l.spec||[1,1,1])[i]):ls(l));g.uniform4f(g.getUniformLocation(p.p,'Lp['+i+']'),gm(l),0,0,0)}
   if(b.det)F('det',b.dt||1,b.dd||0,b.db||0,b.dg||0);else F('det',0,0,0,0);F('mq',0,1,0,w?S.wear:0);F('mp',m.wb||0,Math.max(.02,(m.wf||.5)*.3),m.stt||1,m.so??1);F('hw',m.vc?1:0);if(m.st){const pc=pal&&m.sto===1?pal.e.map(e=>e.c):pal&&m.sto===2?pal.dec:m.sc;F('sA',...pc[0]);F('sB',...pc[1]);F('sC',...pc[2])}
   if(w){bind(p,'Wd',6,T(w.d));bind(p,'Wn',7,T(w.n));F('wt',...lt(w));F('ws',...ls(w));F('wp',gm(w),(w.uv||1)*(w.til||1),w.mode===2?1:0,0)}}
  else if(t===1){F('hw',m.vc?1:0);const L=m.bl;if(L&&(L.d||L.m)){bind(p,'Mk',9,T(L.m));bind(p,'Dt',12,T(L.d));bind(p,'Ha',13,T(L.s));bind(p,'Wn',7,T(L.n));F('wt',...L.c);F('ws',...L.sp);F('wp',L.g,L.t,L.f,L.o);F('mp',L.mt,0,0,0);F('has4',1,L.d?1:0,L.n?1:0,L.s?1:0)}else F('has4',0,0,0,0);bind(p,'Bd',4,T(m.d));bind(p,'Bn',5,T(m.n));bind(p,'Wd',6,T(m.s));F('has',m.d?1:0,m.n?1:0,0,0);F('has3',0,m.s?1:0,0,0);F('bt',...m.diff);F('bs',...m.spec);F('bp',m.gl,1,0,0);F('mq',m.at,m.op,m.glow||0,0);F('em',...(m.glow?m.em.map(x=>x*30):[0,0,0]))}
  else if(t===2){bind(p,'Bd',4,T(m.d));bind(p,'Bn',5,T(m.n));bind(p,'Bb',8,T(m.h));let st=T(m.st),sc=m.sc;if(m.pald){st=pal&&pal.dt?T(pal.dt):null;sc=pal?pal.dec:sc}if(!m.d&&!st&&!m.n)continue;bind(p,'St',10,st);F('has',m.d?1:0,m.n?1:0,0,0);F('has2',0,0,st?1:0,0);if(!m.d&&!st){continue}F('bt',...m.diff);F('bs',...m.spec);F('bp',m.gl,1,0,0);F('sA',...sc[0]);F('sB',...sc[1]);F('sC',...sc[2]);F('mp',0,0,1,m.so);F('mq',0,m.do*m.op,m.glow||0,0);F('em',...m.em.map(x=>x*30));F('det',m.h?Math.min(.06,m.pom||0)*(S.pom??1):0,0,0,0);F('vA',0);const mu=!!m.h||!!m.mul||/pom/i.test(m.name);F('mul',mu?1:0);if(mu)g.blendFuncSeparate(g.ZERO,g.SRC_COLOR,g.ZERO,g.ONE);else g.blendFuncSeparate(g.SRC_ALPHA,g.ONE_MINUS_SRC_ALPHA,g.ZERO,g.ONE)}
  else{bind(p,'Bn',5,T(m.n));F('has',0,m.n?1:0,0,0);const q=pal&&m.pal?pal.glass:m.diff;F('gt',...q);F('mq',0,S.glass??.28,0,0)}
   g.drawElements(g.TRIANGLES,d[2],g.UNSIGNED_INT,d[1]*4)}
  g.disable(g.BLEND);g.depthMask(true);g.disable(g.CULL_FACE)}
/* frame i of a still view, 0 starts anew */
frame(i){const g=this.g,cv=this.cv,k=Math.min(devicePixelRatio||1,2),w=Math.max(2,Math.round(cv.clientWidth*k)),h=Math.max(2,Math.round(cv.clientHeight*k));if(cv.width!==w||cv.height!==h){cv.width=w;cv.height=h;i=this.still=0}this.envmap();this.targets(w,h);
  const v=this.v,s=this.span(v.yaw,v.pitch),hold=q=>Math.max((q.b[0]-q.a[0])/2/(w/h),(q.b[1]-q.a[1])/2*cv.clientHeight/Math.max(60,cv.clientHeight-70))*1.1;if(this.base==null||this.baseFor!==this.obj[0]||this.baseA!==w/h){this.base=hold(this.span(this.home.yaw,this.home.pitch));this.baseFor=this.obj[0];this.baseA=w/h}const base=Math.max(this.base,hold(s));
  const ty=base/v.zoom,tx=ty*w/h,R=s.R,n=Math.max(R*.05,R-this.dg*.6),f=R+this.dg*.6,cx=(s.a[0]+s.b[0])/2,cy=(s.a[1]+s.b[1])/2,jx=i?(hal(i,2)*2-1)*1.1/w:0,jy=i?(hal(i,3)*2-1)*1.1/h:0;
  const pj=new Float32Array([1/tx,0,0,0,0,1/ty,0,0,cx/tx+jx,cy/ty+jy,(f+n)/(n-f),-1,0,0,2*f*n/(n-f),0]),vp=M4.mul(pj,s.M);if(!i)this.vp=vp;this.push=Math.max(.0015,2.5*Math.max(...this.obj[0].J.sc))*2/(this.dg*1.2);
  const kd=nrm(KEY),tu=nrm(crs([1,0,0],kd)),tv=crs(kd,tu),r=Math.sqrt((i+.5)/STILL)*.05,a=i*2.4;this.Ln=i?nrm(kd.map((x,q)=>x+tu[q]*r*Math.cos(a)+tv[q]*r*Math.sin(a))):kd;
  const N=2048;if(!this.shT){this.shT=g.createTexture();g.bindTexture(g.TEXTURE_2D,this.shT);g.texImage2D(g.TEXTURE_2D,0,g.DEPTH_COMPONENT24,N,N,0,g.DEPTH_COMPONENT,g.UNSIGNED_INT,null);g.texParameteri(g.TEXTURE_2D,g.TEXTURE_COMPARE_MODE,g.COMPARE_REF_TO_TEXTURE);g.texParameteri(g.TEXTURE_2D,g.TEXTURE_MIN_FILTER,g.LINEAR);g.texParameteri(g.TEXTURE_2D,g.TEXTURE_MAG_FILTER,g.LINEAR);this.shF=g.createFramebuffer();g.bindFramebuffer(g.FRAMEBUFFER,this.shF);g.framebufferTexture2D(g.FRAMEBUFFER,g.DEPTH_ATTACHMENT,g.TEXTURE_2D,this.shT,0)}
  const Q=this.dg*.56;this.lvp=M4.mul(M4.ortho(Q,Q,.1,Q*6),M4.look(this.c.map((x,q)=>x+this.Ln[q]*Q*3),this.c));g.bindFramebuffer(g.FRAMEBUFFER,this.shF);g.viewport(0,0,N,N);g.enable(g.DEPTH_TEST);g.depthMask(true);g.disable(g.BLEND);g.clear(g.DEPTH_BUFFER_BIT);g.enable(g.POLYGON_OFFSET_FILL);g.polygonOffset(1.5,2);this.draw(this.lvp,s.eye,true);g.disable(g.POLYGON_OFFSET_FILL);
  g.bindFramebuffer(g.FRAMEBUFFER,this.ms);g.viewport(0,0,w,h);g.clearColor(0,0,0,0);g.clear(g.COLOR_BUFFER_BIT|g.DEPTH_BUFFER_BIT);this.draw(vp,s.eye);
  g.bindFramebuffer(g.READ_FRAMEBUFFER,this.ms);g.bindFramebuffer(g.DRAW_FRAMEBUFFER,this.rf);g.blitFramebuffer(0,0,w,h,0,0,w,h,g.COLOR_BUFFER_BIT|g.DEPTH_BUFFER_BIT,g.NEAREST);g.disable(g.DEPTH_TEST);g.bindVertexArray(this.vao0);const tex=(q,t)=>{g.activeTexture(g.TEXTURE0+q);g.bindTexture(g.TEXTURE_2D,t)};
  // corners get darker
  {const p=this.prog('ao',QV,H+`in vec2 q;out vec4 o;uniform sampler2D d;uniform vec2 rs,tn,cc;uniform float n,f,r;float z(vec2 u){float a=textureLod(d,u,0.).r*2.-1.;return 2.*n*f/(f+n-a*(f-n));}vec3 ps(vec2 u){float k=z(u);return vec3(((u*2.-1.)*tn+cc)*k,-k);}
 void main(){vec3 p=ps(q);if(textureLod(d,q,0.).r>=1.){o=vec4(1.);return;}vec2 e=1./rs;vec3 a=ps(q+vec2(e.x,0))-p,b=p-ps(q-vec2(e.x,0)),c=ps(q+vec2(0,e.y))-p,g=p-ps(q-vec2(0,e.y));vec3 N=normalize(cross(abs(a.z)<abs(b.z)?a:b,abs(c.z)<abs(g.z)?c:g));float s=0.;float ph=fract(52.98*fract(dot(gl_FragCoord.xy,vec2(.0671,.00584))))*6.283;for(int i=0;i<16;i++){float t=(float(i)+.5)/16.,w=ph+float(i)*2.4;vec2 k=q+vec2(cos(w),sin(w))*t*r/(-p.z)/tn*.5;vec3 v=ps(k)-p;float l=length(v);s+=max(0.,dot(v,N)/l-.08)*(1.-smoothstep(r*.5,r*1.3,l));}o=vec4(clamp(1.-s/16.*2.2,0.,1.));}`);g.bindFramebuffer(g.FRAMEBUFFER,this.af);g.viewport(0,0,Math.max(1,w>>1),Math.max(1,h>>1));g.useProgram(p.p);tex(0,this.dT);g.uniform1i(p.u.d,0);g.uniform2f(p.u.rs,w>>1,h>>1);g.uniform2f(p.u.tn,tx,ty);g.uniform2f(p.u.cc,cx,cy);g.uniform1f(p.u.n,n);g.uniform1f(p.u.f,f);g.uniform1f(p.u.r,this.dg*.028);g.drawArrays(g.TRIANGLES,0,3)}
  {const p=this.prog('acc',QV,H+'in vec2 q;out vec4 o;uniform sampler2D t,a;uniform vec2 e;void main(){vec4 c=texelFetch(t,ivec2(gl_FragCoord.xy),0);if(!(dot(c,c)<1e9))c=vec4(.02,.02,.02,1.);vec3 m=vec3(0.);for(int i=0;i<4;i++){vec4 z=texelFetch(t,ivec2(gl_FragCoord.xy)+ivec2(i==0?1:i==1?-1:0,i==2?1:i==3?-1:0),0);if(z.a>.5&&dot(z,z)<1e9)m=max(m,z.rgb);}if(c.a>.99)c.rgb=min(c.rgb,m*1.25+.03);float k=0.;for(int i=0;i<9;i++)k+=texture(a,q+vec2(i%3-1,i/3-1)*e*1.5).r;k/=9.;c=vec4(clamp(c.rgb,vec3(0.),vec3(12.))*mix(1.,k,.8),clamp(c.a,0.,1.));o=c;}');g.bindFramebuffer(g.FRAMEBUFFER,this.sf);g.viewport(0,0,w,h);if(!i){g.clearColor(0,0,0,0);g.clear(g.COLOR_BUFFER_BIT)}g.enable(g.BLEND);g.blendFunc(g.ONE,g.ONE);g.useProgram(p.p);tex(0,this.cT);tex(1,this.aT);g.uniform1i(p.u.t,0);g.uniform1i(p.u.a,1);g.uniform2f(p.u.e,2/w,2/h);g.drawArrays(g.TRIANGLES,0,3);g.disable(g.BLEND)}
  {const p=this.prog('fin',QV,H+`in vec2 q;out vec4 o;uniform sampler2D t;uniform float n;vec3 aces(vec3 x){return clamp((x*(2.51*x+.03))/(x*(2.43*x+.59)+.14),0.,1.);}void main(){vec4 a=texelFetch(t,ivec2(gl_FragCoord.xy),0)/n;vec3 c=a.a>.001?a.rgb/a.a:vec3(0);float y=dot(c,vec3(.2126,.7152,.0722));c*=1.+.45*exp(-y*9.);c=pow(aces(c),vec3(1./2.2));float k=min(1.,a.a);o=vec4(c*k,k);}`);g.bindFramebuffer(g.FRAMEBUFFER,null);g.viewport(0,0,w,h);g.useProgram(p.p);tex(0,this.sT);g.uniform1i(p.u.t,0);g.uniform1f(p.u.n,i+1);g.drawArrays(g.TRIANGLES,0,3)}}
/* everything off the graphics card */
close(){this.gone=true;cancelAnimationFrame(this.raf);const x=this.g.getExtension('WEBGL_lose_context');if(x)x.loseContext();this.obj=[];this.tx.clear()}
}})();
"""
