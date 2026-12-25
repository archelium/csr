"""Held items on Kestrel's on-foot figure: the arms take the grip, the model sits in the right hand.

The pieces of the figure carry an arm bone and the weight on its parent in the top bits of y and z
(tools/build_figure_meshes.py). The arms are worked out when the item changes and while they move, the result is
drawn like any other piece. The game hangs an item on RightWeaponBone, the item's own L_IkGripTarget says where the
left wrist goes. Models, grips and the item list are in sc_hand_meshes.bin (tools/build_hand_meshes.py).

What is in the hand comes from Game.log. A gun or tool is logged when it is drawn and when it is put away.
A plain drop writes nothing: the figure then holds it until the next item. Magazines pass through the hand and are
ignored. Drinks, boxes and grenades are not in the list, they leave the hand without a line."""

HAND_JS = r"""
/* ---------- held item: arms bent to the grip ---------- */
const HAND={R:null,req:0,cur:null,last:null,t:0,at:0,out:null,of:null,key:'',yaw:[0,.7],skM:null},HAND_MS=450;
const HPAR=[0,0,1,2,3,4,5,6,4,8,9,4,11,12,4,14],HJ=[null,'Shoulder','Arm','ForeArm','Hand','HandIndex1','HandIndex2','HandIndex3','HandMiddle1','HandMiddle2','HandMiddle3','HandRing1','HandRing2','HandRing3','HandThumb1','HandThumb2'];
/* bone and parent weight out of the top bits of y and z, before anything reads the positions */
function handSplit(pos,nv){let any=false;const b=new Uint8Array(nv);for(let i=0;i<nv;i++){const y=pos[i*3+1],z=pos[i*3+2];if(y>4095||z>4095){any=true;b[i]=y>>12|z>>12<<4;pos[i*3+1]=y&4095;pos[i*3+2]=z&4095}}return any?b:null}
function hmm(A,B){const o=[];for(let c=0;c<3;c++)for(let r=0;r<3;r++){let s=0;for(let k=0;k<3;k++)s+=A[k*3+r]*B[c*3+k];o[c*3+r]=s}return o}
const hs=(a,b)=>[a[0]-b[0],a[1]-b[1],a[2]-b[2]],ha=(a,b,k=1)=>[a[0]+b[0]*k,a[1]+b[1]*k,a[2]+b[2]*k],hd=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2],hx=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]],hl=a=>Math.hypot(a[0],a[1],a[2]),hn=a=>{const l=hl(a)||1;return [a[0]/l,a[1]/l,a[2]/l]};
/* rotations are column major like lrx: m[col*3+row] */
const hv=(m,p)=>[m[0]*p[0]+m[3]*p[1]+m[6]*p[2],m[1]*p[0]+m[4]*p[1]+m[7]*p[2],m[2]*p[0]+m[5]*p[1]+m[8]*p[2]],hT=m=>[m[0],m[3],m[6],m[1],m[4],m[7],m[2],m[5],m[8]],hC=(x,y,z)=>[...x,...y,...z];
function hax(u,a){const c=Math.cos(a),s=Math.sin(a),t=1-c,[x,y,z]=u;return [t*x*x+c,t*x*y+s*z,t*x*z-s*y,t*x*y-s*z,t*y*y+c,t*y*z+s*x,t*x*z+s*y,t*y*z-s*x,t*z*z+c]}
const HI=[1,0,0,0,1,0,0,0,1];
/* a joint's move: rotation about its rest place, then to the new place */
const hap=(T,p)=>ha(hv(T.r,hs(p,T.o)),T.n);
function handArm(side,H,P){const J=HAND.R.rest,j=n=>J[side+n],T=[{r:HI,o:[0,0,0],n:[0,0,0]}],D=Math.PI/180;
 const cl=j('Shoulder'),up=j('Arm'),fo=j('ForeArm'),ha0=j('Hand'),cr=P.clav?hmm(hax([0,1,0],D*P.clav[0]*(side==='R'?1:-1)),hax([0,0,1],D*P.clav[1]*(side==='R'?1:-1))):HI;
 T[1]={r:cr,o:cl.p,n:cl.p};const S=hap(T[1],up.p),a=hl(hs(fo.p,up.p)),b=hl(hs(ha0.p,fo.p));let v=hs(H.p,S),d=hl(v);
 if(d>(a+b)*.9999){H.p=ha(S,v,(a+b)*.9999/d);v=hs(H.p,S);d=hl(v)}
 const u=hn(v),x=(a*a-b*b+d*d)/(2*d),h=Math.sqrt(Math.max(0,a*a-x*x)),po=hn(hs(P.pole,u.map(c=>c*hd(P.pole,u)))),E=ha(ha(S,u,x),po,h);
 const fr=(s,e,w)=>{const d1=hn(hs(e,s)),d2=hn(hs(w,e)),n=hn(hx(d1,d2));return [hC(d1,n,hx(d1,n)),hC(d2,n,hx(d2,n))]},A=fr(up.p,fo.p,ha0.p),B=fr(S,E,H.p);
 T[2]={r:hmm(B[0],hT(A[0])),o:up.p,n:S};T[3]={r:hmm(B[1],hT(A[1])),o:fo.p,n:E};T[4]={r:H.r,o:ha0.p,n:H.p};
 /* the wrist's roll runs along the forearm */
 const q=hmm(H.r,hT(T[3].r)),ax=hn(hs(H.p,E)),tr=q[0]+q[4]+q[8],vv=[q[5]-q[7],q[6]-q[2],q[1]-q[3]],tw=2*Math.atan2(hd(vv,ax),1+tr);T.tw={ax:hn(hs(ha0.p,fo.p)),len:b,a:tw};
 const F=P.f;for(let i=5;i<16;i++){const n=HJ[i],k=j(n),pt=T[HPAR[i]],c=i<8?F.i[i-5]:i<11?F.m[i-8]:i<14?F.r[i-11]:F.t[i-14];
  const axw=i<14?k.a[2]:hn(hv(hmm(hax(k.a[0],D*(F.tr||0)),HI),k.a[2]));T[i]={r:hmm(pt.r,hax(axw,D*c)),o:k.p,n:hap(pt,k.p)}}
 return T}
/* part of a rotation, e 0 to 1 */
function hturn(r,e){if(e>=1)return r;const c=Math.max(-1,Math.min(1,(r[0]+r[4]+r[8]-1)/2)),a=Math.acos(c);if(a<1e-4)return HI;let u=[r[5]-r[7],r[6]-r[2],r[1]-r[3]];if(hl(u)<1e-5){const k=[r[0],r[4],r[8]].indexOf(Math.max(r[0],r[4],r[8]));u=[r[k*3],r[k*3+1],r[k*3+2]];u[k]+=1}return hax(hn(u),a*e)}
const hmix=(a,b,e)=>a.map((v,i)=>v+(b[i]-v)*e);
/* one arm, e of the way from hanging down to its grip. The hand swings round the front, not through the body */
function handReach(side,Hr,p,Q,e){const J=HAND.R.rest,S=J[side+'Arm'].p,E=J[side+'ForeArm'].p,h=J[side+'Hand'].p;if(e>=1)return handArm(side,{r:Hr,p},Q);
 const u=hn(hs(h,S)),d=hs(E,S),po=hn(hs(d,u.map(c=>c*hd(d,u)))),q=hmix(h,p,e);q[2]-=.1*Math.sin(Math.PI*e);
 const f={};for(const k in Q.f)f[k]=Q.f[k].map(v=>v*e);return handArm(side,{r:hturn(Hr,e),p:q},{pole:hmix(po,hn(Q.pole),e),clav:Q.clav.map(v=>v*e),f})}
/* f: muzzle, u: top of the item, g: the grip's place. Figure axes: x its right, y up, -z ahead.
   Past .77 m from grip to muzzle a gun points down more, it has to stay inside the card */
function handPose(P,left,len,e=1){const J=HAND.R.rest;let f=hn(P.f);const hz=Math.hypot(f[0],f[2]),mx=P.fit?P.fit/Math.max(.1,len):1;if(hz>mx)f=[f[0]*mx/hz,-Math.sqrt(1-mx*mx),f[2]*mx/hz];
 const r=hn(hx(f,P.u)),u=hx(r,f),W=hC(r,u,f.map(c=>-c)),w=J.RWeaponBone,h=J.RHand,Rr=hmm(hC(r,f,u),hT(hC(...w.a))),hw=hs(h.p,w.p);
 const T={R:handReach('R',Rr,ha(P.g,hv(Rr,hw)),P.R,e)},k=T.R[4].r;
 T.W=e>=1?W:(()=>{const x=hv(k,w.a[0]),y=hv(k,w.a[1]),z=hv(k,w.a[2]);return hC(x,z,y.map(c=>-c))})();T.g=e>=1?P.g:hs(T.R[4].n,hv(k,hw));
 if(left&&P.L){const m=left,c=i=>[m[0][i],m[1][i],m[2][i]],X=hv(W,c(0)),Y=hv(W,c(2).map(v=>-v)),Z=hv(W,c(1));
  T.L=handReach('L',hmm(hC(X,Y,Z),hT(hC(...J.LHand.a))),ha(P.g,hv(W,[m[0][3],m[1][3],m[2][3]-(P.slide||0)])),P.L,e)}
 return T}
function handBend(m,T){if(!m.bn)return m;const n=m.nv,o=new Float32Array(n*3),lo=[1e9,1e9,1e9],hi=[-1e9,-1e9,-1e9];let c=m.hb;
 if(!c){const q=m.q,p=new Float32Array(n*3),pt=new Uint8Array(n);for(let i=0;i<n;i++){const x=m.pos[i*3];pt[i]=x>>12;p[i*3]=(x&4095)*q[0]+q[3];p[i*3+1]=m.pos[i*3+1]*q[1]+q[4];p[i*3+2]=m.pos[i*3+2]*q[2]+q[5]}c=m.hb={p,pt}}
 const mv=(A,k,p)=>{if(!k)return p;if(k===3){const t=Math.max(0,Math.min(1,hd(hs(p,A[3].o),A.tw.ax)/A.tw.len));p=ha(hv(hax(A.tw.ax,A.tw.a*t),hs(p,A[3].o)),A[3].o)}return hap(A[k],p)};
 for(let i=0;i<n;i++){let p=[c.p[i*3],c.p[i*3+1],c.p[i*3+2]];const b=m.bn[i]&15,w=(m.bn[i]>>4)/15,t=c.pt[i],A=t===3||t<2&&p[0]>0?T.R:T.L;
  if(b&&A){const a=mv(A,b,p);p=w>0?hmix(a,mv(A,HPAR[b],p),w):a}
  for(let a=0;a<3;a++){o[i*3+a]=p[a];if(p[a]<lo[a])lo[a]=p[a];if(p[a]>hi[a])hi[a]=p[a]}}
 return handPack(o,c.pt,m.idx,lo,hi)}
function handPack(o,pt,idx,lo,hi){const n=pt.length,s=[0,1,2].map(a=>Math.max(1e-6,(hi[a]-lo[a])/4095)),pos=new Uint16Array(n*3),c=[0,1,2,3,4,5].map(()=>[0,0,0,0,-9]);
 for(let i=0;i<n;i++){for(let a=0;a<3;a++)pos[i*3+a]=Math.round((o[i*3+a]-lo[a])/s[a]);pos[i*3]|=pt[i]<<12;const k=c[pt[i]];if(k){k[0]+=o[i*3];k[1]+=o[i*3+1];k[2]+=o[i*3+2];k[3]++;if(o[i*3+1]>k[4])k[4]=o[i*3+1]}}
 return {pos,idx,q:[...s,...lo],nv:n,nt:idx.length/3,cen:c.map(a=>a[3]?[a[0]/a[3],a[1]/a[3],a[2]/a[3],a[4]]:null)}}
/* a model in the hand, part 6: its own colour, no injury. mount: where a multi-tool head sits on the tool */
function handItem(m,T,mount){const n=m.nv,o=new Float32Array(n*3),pt=new Uint8Array(n).fill(6),lo=[1e9,1e9,1e9],hi=[-1e9,-1e9,-1e9],q=m.q,M=mount;
 for(let i=0;i<n;i++){let v=[(m.pos[i*3]&4095)*q[0]+q[3],m.pos[i*3+1]*q[1]+q[4],m.pos[i*3+2]*q[2]+q[5]];if(M)v=M.map(r=>r[0]*v[0]+r[1]*v[1]+r[2]*v[2]+r[3]);const p=ha(hv(T.W,v),T.g);for(let a=0;a<3;a++){o[i*3+a]=p[a];if(p[a]<lo[a])lo[a]=p[a];if(p[a]>hi[a])hi[a]=p[a]}}return handPack(o,pt,m.idx,lo,hi)}
const HFG={i:[18,42,22],m:[48,58,34],r:[52,60,34],t:[8,22]},HFS={i:[22,30,18],m:[26,34,20],r:[30,36,22],t:[6,14]},HFO={i:[40,52,30],m:[44,54,32],r:[46,54,32],t:[6,20]};
/* carried low in front of the chest, no part of an arm inside the armor. yaw: middle and swing of the turn, slide: the left hand further out on a long gun */
const HPOSE={
 long:{yaw:[-.2,.35],slide:.05,fit:.5,f:[-.487,-.76,-.43],u:[0,.8,-.2],g:[.126,1.34,-.289],R:{pole:[.45,-.85,.4],clav:[6,0],f:HFG},L:{pole:[-.94,0,-.23],clav:[18.7,0],f:HFS}},
 hip:{yaw:[.1,.12],f:[-.35,.05,-.935],u:[-.1,.98,-.1],g:[.306,1.194,-.084],R:{pole:[.45,-.55,.7],clav:[0,0],f:HFG},L:{pole:[-.9,-.81,.31],clav:[11.5,0],f:HFO}},
 pistol:{yaw:[-.2,.35],f:[-.656,-.665,-.358],u:[.1,.8,-.69],g:[.005,1.228,-.36],R:{pole:[.97,-.8,.5],clav:[5.5,0],f:HFG},L:{pole:[-.59,-.13,-.28],clav:[13,0],f:HFO}},
 tool:{yaw:[-.1,.45],f:[-.63,-.3,-.716],u:[.29,.8,.01],g:[.007,1.2,-.38],R:{pole:[.95,-.8,.28],clav:[5,0],f:HFG},L:{pole:[-.91,-.6,-.19],clav:[10,0],f:HFO}},
 med:{yaw:[-.1,.45],f:[-.772,-.45,-.449],u:[.27,.8,-.29],g:[-.02,1.21,-.387],R:{pole:[.95,-.8,.34],clav:[5,0],f:HFG},L:{pole:[-.72,-.39,-.3],clav:[10,0],f:HFO}},
 one:{yaw:[0,.6],f:[-.55,-.12,-.82],u:[-.1,.98,-.1],g:[.2,1.2,-.37],R:{pole:[.45,-.85,.35],clav:[4,0],f:HFG}},
 launcher:{yaw:[-.2,.35],f:[-.805,-.296,-.515],u:[-.21,.8,.18],g:[.004,1.25,-.365],R:{pole:[.83,-.8,.31],clav:[6.3,0],f:HFG},L:{pole:[-.62,-.63,-.06],clav:[12,0],f:HFS}}};
/* the shared pose with what this model needs changed: its own place, direction and left arm */
function handFitted(m,p){const B=HPOSE[p]||HPOSE.one,x=(HAND.R.fit||{})[m];if(!x)return B;const P=Object.assign({},B,x);P.R=Object.assign({},B.R,x.R);P.L=B.L&&Object.assign({},B.L,x.L);return P}
/* the item in the right hand by the loadout: {m: model, p: pose, h: multi-tool head, id}. An unknown colour is its base item */
function handPick(lo,R,last){const c=String((lo||{}).weapon_attach_hand_right||'').toLowerCase();if(!c||!R)return null;if(/_mag(_|$)|_vial_|_resource_|canister/.test(c))return last;
 let k=c;while(k&&!R.items[k])k=k.indexOf('_')>0?k.slice(0,k.lastIndexOf('_')):'';if(!k||k.split('_').length<3)return null;
 const [m,p]=R.items[k],h=p==='tool'&&R.heads[String(lo.module_attach||'').toLowerCase()]||null;return {m,p,h,id:m+'|'+(h||'')}}
function handMeta(){if(HAND.R||HAND.req)return;HAND.req=1;fetch(api('/api/telemetry/mesh?c=hand_meta'),{credentials:'same-origin'}).then(r=>r.ok?r.json():null).then(j=>{if(j)HAND.R=j;else setTimeout(()=>{HAND.req=0},MESH_RETRY)}).catch(()=>{setTimeout(()=>{HAND.req=0},MESH_RETRY)})}
/* the figure's pieces with the item in the hand, or as they are. Called for every picture */
function handMeshes(ms){handMeta();const now=performance.now(),dt=Math.min(100,now-HAND.at);HAND.at=now;if(!HAND.R||!ms.length)return ms;
 const on=foot&&!k2Down(),w=on?handPick((MODEL.log||{}).loadout,HAND.R,HAND.last):null;HAND.last=w;let ok=false;
 if(w){const n='hand_'+w.m,h=w.h&&'hand_'+w.h;figLoad(n);if(h)figLoad(h);ok=!!FIG.m[n]&&(!h||!!FIG.m[h]||!!FIG.bad[h])}
 if(ok&&(!HAND.cur||HAND.cur.id!==w.id)){HAND.t=HAND.cur?Math.min(HAND.t,.4):0;HAND.cur=w}
 const go=ok?1:0;HAND.t=!on?0:matchMedia('(prefers-reduced-motion: reduce)').matches?go:go>HAND.t?Math.min(1,HAND.t+dt/HAND_MS):Math.max(go,HAND.t-dt/HAND_MS);
 if(HAND.t<=0||!HAND.cur){HAND.cur=HAND.out=HAND.of=HAND.skM=null;return ms}
 const it=HAND.cur,e=HAND.t*HAND.t*(3-2*HAND.t),key=it.id+'|'+HAND.t;if(HAND.out&&HAND.key===key&&HAND.of.length===ms.length&&HAND.of.every((m,i)=>m===ms[i]))return HAND.out;
 const P=handFitted(it.m,it.p),T=handPose(P,HAND.R.guns[it.m],HAND.R.len[it.m]||.3,e),k=ms.indexOf(FIG.sk);HAND.key=key;HAND.of=ms.slice();HAND.yaw=[P.yaw[0]*e,.7+(P.yaw[1]-.7)*e];
 const out=ms.map(m=>handBend(m,T));HAND.skM=k>=0?out[k]:null;out.push(handItem(FIG.m['hand_'+it.m],T));if(it.h&&FIG.m['hand_'+it.h])out.push(handItem(FIG.m['hand_'+it.h],T,HAND.R.mount));return HAND.out=out}
"""
