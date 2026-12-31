"""MAIN in a fight, on a tablet lying down: shields per side, hull and what is broken, around a see-through ship.

The ship, the grid under it and the shell are one still picture, drawn again only when something in it changes. A hit fades in and out by
opacity alone. The shield's side of a hit is known, of the hull only that it was hit. The 3D scene behind it rests meanwhile."""

FIGHT_MODEL_JS = r"""
const FT_SIDES = [['F', 'FRONT', 0], ['R', 'RIGHT', 90], ['B', 'REAR', 180], ['L', 'LEFT', 270]];
const FT_NAME = {pwr: ['POWER PLANT', 'i-power', 'powerplants'], thr: ['THRUSTERS', 'i-thr', 'engines'], wpn: ['WEAPONS', 'i-weapon', 'weapons'], shld: ['SHIELD GEN', 'i-shield', 'shield_generators'], cool: ['COOLERS', 'v-temp', 'coolers'], radr: ['SENSORS', 'i-scan', 'sensors'], qdrv: ['QUANTUM', 'i-qt', ''], life: ['LIFE SUPPORT', 'v-air', 'life_support']};
/* x: {v: {F,R,B,L} or {S}, off, none}. c: 0 fine, 1 low, 2 almost gone, 3 down */
function ftSides(x) {
  const c = v => v == null || isNaN(v) ? 0 : v <= 0 ? 3 : v <= 15 ? 2 : v <= 50 ? 1 : 0, n = v => v == null || isNaN(v) ? null : Math.round(v);
  if (x.none || x.off) return {one: true, off: true, sides: [{k: 'S', l: 'SHIELDS', a: null, v: null, t: x.none ? 'NONE' : 'OFF', c: 0}]};
  if ('S' in x.v) return {one: true, off: false, sides: [{k: 'S', l: 'SHIELDS', a: null, v: n(x.v.S), t: n(x.v.S) == null ? '—' : String(n(x.v.S)), c: c(n(x.v.S))}]};
  return {one: false, off: false, sides: FT_SIDES.map(([k, l, a]) => ({k, l, a, v: n(x.v[k]), t: n(x.v[k]) == null ? '—' : String(n(x.v[k])), c: c(n(x.v[k]))}))};
}
/* x: {lamp: the ten lamps as they are shown, groups: failed power groups, mis}. Worst first, only what isn't fine. The game says OK, minor or
   major for a whole group: no percent, and no single gun or thruster */
function ftDamage(x) {
  const L = x.lamp || {}, G = x.groups || [], out = [];
  for (const k in FT_NAME) {
    const [n, i, g] = FT_NAME[k], bad = g && (G.includes(g) || g === 'shield_generators' && G.includes('shield_emitters')) || L[k] === 'maj';
    if (bad || L[k] === 'min') out.push({k, n, i, g, t: bad ? 'OUT' : 'DAMAGED', c: bad ? 2 : 1});
  }
  out.sort((a, b) => b.c - a.c);
  if (L.prox === 'maj' || L.prox === 'min') out.push({k: 'prox', n: 'PROXIMITY', i: 'x-warn', g: '', t: 'CLOSE', c: L.prox === 'maj' ? 2 : 1});
  if (x.mis) out.unshift({k: 'misl', n: 'MISSILE', i: 'x-warn', g: '', t: 'LOCK', c: 2});
  return out;
}
/* L: the last hits [{k, t: when it last grew}], several per place. was: {k: t} from the last call. The places to light up: each once per hit, a new one
   starts it over at full light, one from before the page was open stays dark */
function ftHits(L, was, now) {
  const at = {}, go = [];
  for (const h of L || []) at[h.k] = Math.max(at[h.k] || 0, h.t);
  for (const k in at) if (at[k] > (was[k] || 0)) { was[k] = at[k]; if (now - at[k] < 1000) go.push(k); }
  return go;
}
/* what the still picture depends on. Asked on every look at the page: it is drawn again when this changes, also when only the ship's model has arrived */
const ftKey = (p, sd, dm) => [p.ship, p.w, p.h, p.d, p.model, p.outline, sd.sides.map(s => s.k + (s.v === 0 ? 3 : s.c)).join(''), sd.off, dm.map(q => q.g + q.c).join()].join();
if (typeof module !== 'undefined') Object.assign(module.exports, {ftSides, ftDamage, ftHits, ftKey});
"""

FIGHT_CSS = r"""
#ft{display:none;grid-area:sc;min-width:0;min-height:0;grid-template-columns:minmax(0,1fr) 262px;gap:5px;position:relative;z-index:3}
.rwf #ft{display:grid}.rwf #sc{visibility:hidden}.rwf #sc *,.rwf #ovr,.rwf #ovr *{visibility:hidden!important}.rwfa #you{display:none}.rwfa #pin{grid-column:1/3}.rwfa #pinc{display:none}
#fts{position:relative;overflow:hidden;border-radius:7px;background:#06080a}#fts canvas{position:absolute;inset:0;width:100%;height:100%;pointer-events:none}#fts canvas.fx{opacity:0;will-change:opacity}
#fts::after{content:'';position:absolute;inset:0;border-radius:7px;pointer-events:none;box-shadow:inset 0 0 0 1px #000,inset 0 0 0 2px #56616c55,inset 0 5px 14px #000,inset 0 -1px 0 2px #8b98a430}
.fsd{position:absolute;width:170px;text-align:center;line-height:1;font-variant-numeric:tabular-nums}.fsd b{display:block;font-size:72px;line-height:66px;color:var(--tx);text-shadow:0 0 18px #bcdcff70,0 2px 4px #000}.fsd i{font-size:15px;font-weight:600;letter-spacing:.08em;color:#a9b4bf;text-shadow:0 1px 3px #000}
.fsd.c1 b{color:var(--am);text-shadow:0 0 20px #ffb34770,0 2px 4px #000}.fsd.c2 b,.fsd.c3 b{font-size:112px;line-height:98px;color:var(--rd);text-shadow:0 0 26px #ff4d5ca0,0 2px 4px #000}.fsd.c2 i,.fsd.c3 i{color:#ff8a94}.fsd.of b{font-size:46px;color:var(--lb);text-shadow:none}
.fsd.F{left:50%;top:18px;margin-left:-85px}.fsd.B{left:50%;bottom:12px;margin-left:-85px}.fsd.L{left:-14px;top:38%}.fsd.R{right:-10px;top:38%}.fsd.S{left:50%;top:18px;margin-left:-85px}.fsd:is(.F,.S):is(.c2,.c3) b{font-size:88px;line-height:70px}.fsd.L.c2,.fsd.L.c3,.fsd.R.c2,.fsd.R.c3{top:35%}
.fcd{position:relative;background:linear-gradient(180deg,#050608,#0c1014 70%,#12171c);border-radius:7px;box-shadow:inset 0 4px 9px #000,inset 0 -1px 0 #ffffff1c,0 0 0 2px #1b2127,0 0 0 3px #4a555f,0 1px 0 3px #7a868f66,0 4px 10px 2px #000a}
.fcd>u{position:absolute;width:7px;height:7px;border-radius:50%;background:linear-gradient(45deg,transparent 42%,#0a0c0e 42% 58%,transparent 58%),radial-gradient(circle at 35% 30%,#b9c4ce,#4c565f 70%);box-shadow:0 0 0 1px #000}.fcd>u:nth-of-type(1){left:4px;top:4px}.fcd>u:nth-of-type(2){right:4px;top:4px}.fcd>u:nth-of-type(3){left:4px;bottom:4px}.fcd>u:nth-of-type(4){right:4px;bottom:4px}
#fhu{position:absolute;left:14px;top:14px;width:184px;padding:14px 22px 24px}#fhu>i,#ftd>h3{display:flex;align-items:center;gap:7px;font-size:14px;font-weight:600;letter-spacing:.08em;color:var(--lb);margin:0}#fhu>b{display:block;font-size:60px;line-height:58px;text-shadow:0 0 16px #bcdcff66;font-variant-numeric:tabular-nums}#fhu>b u{text-decoration:none;font-size:24px;color:var(--lb);margin-left:3px}#fhu .bar{height:16px}
#ftd{display:flex;flex-direction:column;gap:9px;padding:5px 12px 12px;background:var(--panel);border-radius:7px;box-shadow:var(--edge);min-height:0;overflow:hidden}#ftd>button{height:44px;margin:0 -7px;border-radius:5px;font-size:16px;font-weight:700;letter-spacing:.05em;display:flex;align-items:center;justify-content:center;gap:9px;background:linear-gradient(180deg,#f3f7fa,#cdd7e0 40%,#b5c0cb);box-shadow:inset 0 1px 0 #fff,inset 0 -2px 1px #7f8b9788,0 0 0 1px #000,0 0 9px #cfdce840;color:#0b0d10}
#fdl{display:grid;gap:13px;padding:3px}.fdm{display:grid;grid-template-columns:34px minmax(0,1fr);gap:10px;align-items:center;padding:12px 14px}.fdm svg.ic{width:32px;height:32px}.fdm span{display:block;font-size:17px;line-height:20px;font-weight:600;color:#dfe5ea;letter-spacing:.03em;white-space:nowrap}.fdm b{display:block;font-size:31px;line-height:33px}.fdm em{position:absolute;right:24px;top:10px;width:22px;height:7px;border-radius:3px}
.fdm.c1 b,.fdm.c1 .ic{color:var(--am)}.fdm.c1 b{text-shadow:0 0 16px #ffb34780}.fdm.c1 em{background:var(--am);box-shadow:0 0 10px 2px #ffb347b0,inset 0 1px 0 #ffffffa0}.fdm.c2 b,.fdm.c2 .ic{color:var(--rd)}.fdm.c2 b{text-shadow:0 0 16px #ff4d5c99}.fdm.c2 em{background:var(--rd);box-shadow:0 0 10px 2px #ff4d5cb0,inset 0 1px 0 #ffffffa0}
#fdl.many{gap:9px}#fdl.many .fdm{padding:6px 14px;grid-template-columns:24px minmax(0,1fr)}#fdl.many .fdm svg.ic{width:23px;height:23px}#fdl.many .fdm span{font-size:14px;line-height:16px}#fdl.many .fdm b{font-size:21px;line-height:23px}#fdl .ok{font-size:18px;font-weight:600;color:#a9b4bf;padding:8px 0}
#fcm{margin:auto 3px 0;padding:10px 22px}#fcm p{display:flex;justify-content:space-between;align-items:center;margin:0;height:34px}#fcm p i{display:flex;gap:9px;align-items:center;font-size:15px;font-weight:600;letter-spacing:.05em;color:var(--lb)}#fcm p b{font-size:25px;font-variant-numeric:tabular-nums}#fvc{padding:8px 0;text-align:center;border-radius:5px;background:#07090b;box-shadow:var(--well),inset 0 0 0 1px #ffb34790;color:var(--am);font-size:16px;font-weight:700;letter-spacing:.05em}
.rwm .fsd b{font-size:62px;line-height:58px}.rwm .fsd:is(.c2,.c3) b{font-size:92px;line-height:82px}.rwm .fsd:is(.F,.S):is(.c2,.c3) b{font-size:76px;line-height:62px}.rwm .fsd.L{left:-26px}.rwm .fsd.R{right:-26px}.rws .fsd b{font-size:54px;line-height:52px}.rws .fsd:is(.c2,.c3) b{font-size:80px;line-height:72px}.rws .fsd.L{left:-34px}.rws .fsd.R{right:-34px}.rws #fhu{left:10px;top:10px;width:146px;padding:10px 14px 20px}.rws #fhu>b{font-size:46px;line-height:46px}.rws .fsd:is(.F,.S){margin-left:-60px}.rws .fdm{padding:8px 12px;grid-template-columns:26px minmax(0,1fr)}.rws .fdm svg.ic{width:25px;height:25px}.rws .fdm b{font-size:26px;line-height:28px}
.rwf #pin .al .tm b{font-size:62px}.rwf #pin .al span{font-size:26px;line-height:32px}.rwf #pin .al em{font-size:19px;line-height:24px}#fhu .bar:not(.a):not(.r)>i{--f1:#c9ffe0;--f2:#4fe08f;--f3:#1f8a50}
"""

FIGHT_JS = r"""
/* ---------- MAIN in a fight ---------- */
const FTE=document.createElement('section'),FTW={},FTU='<u></u><u></u><u></u><u></u>';let FTG=null,FTK='',FTM=null,FTO=false,FTS='';FTE.id='ft';
FTE.innerHTML=`<div id="fts"><canvas class="bg"></canvas><canvas class="fx" data-k="F"></canvas><canvas class="fx" data-k="R"></canvas><canvas class="fx" data-k="B"></canvas><canvas class="fx" data-k="L"></canvas><canvas class="fx" data-k="S"></canvas><canvas class="fx" data-k="H"></canvas><div id="fhu" class="fcd">${FTU}<i>${ic('x-hull')}HULL</i><b></b><div class="bar cells"><i></i><s class="e" style="width:35%"></s><s class="c" style="left:35%;width:35%"></s></div></div><div id="fsn"></div></div><div id="ftd"><button data-a="cv">${ic('i-cross')}COMBAT VIEW</button><h3>${ic('x-warn')}DAMAGE</h3><div id="fdl"></div><div id="fcm" class="fcd"></div><div id="fvc" hidden>EXTERIOR VACUUM<br>HELMET REQUIRED</div></div>`;
Q('#mn').append(FTE);const FQ=q=>FTE.querySelector(q);
const ftOn=()=>FTO,ftWant=()=>(phOn()||!phone&&!S.port&&!RTC.contains('edge')&&!RTC.contains('tall'))&&CV.on&&!S.foot&&!foot&&S.life==='ok'&&!S.br&&seat==='pilot'&&MODEL.live&&!!MODEL.ship;
/* the shader of the Master Warning on a canvas of its own. Its mesh gets buffers of its own too, they belong to one canvas */
function ftGl(){if(FTG)return FTG;const c=document.createElement('canvas'),was=WA.gl;WA.gl=null;const G=waGl(c);WA.gl=was;if(!G)return null;c.addEventListener('webglcontextlost',()=>{FTG=null;FTM=null;FTK=''});return FTG={c,...G}}
function ftShip(raw,W,H,V,col){const G=ftGl();if(!G)return null;const gl=G.gl,U=G.U,c=G.c;if(c.width!==W||c.height!==H){c.width=W;c.height=H}
 if(!FTM||FTM.raw!==raw){if(FTM&&FTM.wb)FTM.wb.forEach(b=>gl.deleteBuffer(b));const b=[gl.createBuffer(),gl.createBuffer()];gl.bindBuffer(gl.ARRAY_BUFFER,b[0]);gl.bufferData(gl.ARRAY_BUFFER,raw.pos,gl.STATIC_DRAW);gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,b[1]);gl.bufferData(gl.ELEMENT_ARRAY_BUFFER,raw.idx,gl.STATIC_DRAW);FTM={raw,wb:b}}
 gl.useProgram(G.p);gl.enableVertexAttribArray(G.a);gl.viewport(0,0,W,H);gl.clearColor(0,0,0,1);gl.clear(gl.COLOR_BUFFER_BIT|gl.DEPTH_BUFFER_BIT);gl.disable(gl.DEPTH_TEST);gl.enable(gl.BLEND);gl.blendFunc(gl.ONE,gl.ONE);gl.bindBuffer(gl.ARRAY_BUFFER,FTM.wb[0]);gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER,FTM.wb[1]);gl.vertexAttribPointer(G.a,3,gl.UNSIGNED_SHORT,false,0,0);
 gl.uniform2f(U.uSz,W,H);gl.uniform3f(U.uS,raw.q[0],raw.q[1],raw.q[2]);gl.uniform3f(U.uO,...raw.o);gl.uniformMatrix3fv(U.uRt,false,[1,0,0,0,1,0,0,0,1]);gl.uniform3f(U.uAt,-V.c[0],-V.c[1],-V.c[2]);gl.uniform1f(U.uSc,1);gl.uniform1f(U.uDist,V.dist);gl.uniform1f(U.uK,V.k);gl.uniform4f(U.uCS,1,0,V.cs,V.sn);gl.uniform3f(U.uT,V.x,V.y,0);gl.uniform3f(U.uC,...col);gl.uniform1f(U.uM,0);gl.uniform1f(U.uTm,1e6);gl.uniform1f(U.uR,Math.max(raw.L,raw.W,raw.H)/2);
 gl.drawElements(gl.TRIANGLES,raw.idx.length,raw.idx instanceof Uint32Array?gl.UNSIGNED_INT:gl.UNSIGNED_SHORT,0);return c}
function ftBox(m){if(m.bx)return m.bx;const lo=[65535,65535,65535],hi=[0,0,0];for(let i=0;i<m.pos.length;i++){const a=i%3,c=m.pos[i];if(c<lo[a])lo[a]=c;if(c>hi[a])hi[a]=c}return m.bx=[0,1,2].map(a=>[lo[a]*m.q[a]+m.o[a],hi[a]*m.q[a]+m.o[a]])}
/* everything that stands still: floor, ring, shell, ship, marks. sd: ftSides, dm: ftDamage */
function ftDraw(sd,dm){const bx=FQ('#fts'),w=bx.clientWidth,h=bx.clientHeight;if(!w||!h)return;const H0=phone&&Q('#alc').firstChild?h-66:h,d=Math.min(2,(devicePixelRatio||1)*(SCALE_||1)),raw=waMesh(shipK),key=ftKey({ship:shipK,w,h:h+'/'+H0,d,model:!!raw,outline:!!SHAPE[shipK]},sd,dm);if(key===FTK)return;FTK=key;
 /* the column goes down beside the alert, as wide as what the alert leaves */if(!phone){const p=Q('#pin'),k=Q('#deck'),o=k.offsetLeft+k.offsetWidth-p.offsetLeft-p.offsetWidth-5;st(FTE,'gridTemplateColumns',`minmax(0,1fr) ${o>180&&o<330?o:262}px`);st(FQ('#ftd'),'marginBottom',o>180&&o<330?`-${p.offsetHeight+5}px`:'0')}
 const A2=Math.PI/180,ol=raw?null:SHAPE[shipK],B=raw?ftBox(raw):ol?[[-ol[1]/2,ol[1]/2],[-1,1],[-ol[0]/2,ol[0]/2]]:[[-8,8],[-3,3],[-12,12]],mid=B.map(q=>(q[0]+q[1])/2),R=Math.max((B[2][1]-B[2][0])*.62,(B[0][1]-B[0][0])*.66,6),px=Math.min(w<600?w*.27:w*.318,H0*.335)/R,V={c:mid,dist:R*4,k:px*R*4*d,x:w/2*d,y:H0*.43*d,cs:Math.cos(.9),sn:Math.sin(.9)},y0=-R*.3;
 const P=(x,y,z)=>{const y2=y*V.cs+z*V.sn,zz=-y*V.sn+z*V.cs+V.dist;return[(V.x+x*V.k/zz)/d,(V.y-y2*V.k/zz)/d]},F=(x,z)=>P(x,y0,z),can=(e,f)=>{e.width=Math.round(w*d);e.height=Math.round(h*d);const x=e.getContext('2d');x.scale(d,d);x.globalCompositeOperation='lighter';f(x);return x};
 const sp=(az,el)=>{const q=R*Math.cos(el);return P(q*Math.sin(az),y0+R*Math.sin(el),q*Math.cos(az))},hx=R*.103,HH=hx*Math.sqrt(3),RGB=['90,160,255','255,179,71','255,77,92','255,77,92'];
 const foot=(x,a,b,c,lit)=>{const col=k=>`rgba(${lit?'150,200,255':RGB[c]},${k})`;x.strokeStyle=col(lit||c>1?1:.6);x.lineWidth=lit||c===3?5:3;if(c===3&&!lit)x.setLineDash([20,8]);x.shadowColor=col(1);x.shadowBlur=(lit?24:11)*d;x.beginPath();for(let q=a;q<=b;q+=3){const p=sp(q*A2,0);q>a?x.lineTo(...p):x.moveTo(...p)}x.stroke();x.setLineDash([]);x.shadowBlur=0};
 const shell=(x,a0,half,c,lit)=>{const f=half*A2,eM=(lit?44:36)*A2,col=a=>`rgba(${lit?'150,200,255':RGB[c]},${a.toFixed(3)})`,mm=Math.ceil(f*R/hx/1.5);if(c<3||lit)for(let m=-mm;m<=mm;m++)for(let n=0;n<14;n++){const u=m*hx*1.5,v=n*HH+(m&1?HH/2:0),ce=v/R,ca=u/R;if(ce>eM||Math.abs(ca)>f)continue;const k=(1-ce/eM*.85)*(1-Math.pow(Math.abs(ca)/f,4)*.6);x.beginPath();for(let q=0;q<6;q++){const p=sp(a0*A2+Math.max(-f,Math.min(f,(u+hx*Math.cos(q*60*A2))/R)),Math.max(0,Math.min(eM,(v+hx*Math.sin(q*60*A2))/R)));q?x.lineTo(...p):x.moveTo(...p)}x.closePath();x.fillStyle=lit?`rgba(50,130,255,${(.6*k).toFixed(3)})`:col(.035*k);x.fill();x.strokeStyle=col(lit?.95*k:.2*k);x.lineWidth=lit?1.8:1;x.stroke()}
  foot(x,a0-half,a0+half,c,lit)};
 /* one shield: the same four sides in its one color, lines between them close the circle. Down is one dashed circle */
 const whole=(x,c,lit)=>{if(c===3&&!lit)return foot(x,0,360,3,false);for(const q of FT_SIDES){shell(x,q[2],33,c,lit);foot(x,q[2]+33,q[2]+57,c,lit)}};
 can(FQ('.bg'),x=>{const o=F(0,0),g=x.createRadialGradient(o[0],o[1],20,o[0],o[1],w*.66);g.addColorStop(0,'#1a2834');g.addColorStop(.45,'#101820');g.addColorStop(1,'#06080a');x.fillStyle=g;x.fillRect(0,0,w,h);const G=R*2.6,s=R/5,seg=(p,q,c,l)=>{x.strokeStyle=c;x.lineWidth=l;x.beginPath();x.moveTo(...p);x.lineTo(...q);x.stroke()};
  for(let i=-G;i<=G+.01;i+=s)for(let t=-G;t<G-.01;t+=s){const a=.3*Math.max(0,1-Math.hypot(i,t+s/2)/G);if(a<.01)continue;const c=`rgba(120,170,205,${a.toFixed(3)})`;seg(F(i,t),F(i,t+s),c,1);seg(F(t,i),F(t+s,i),c,1)}
  const r=R*px*.94;x.save();x.translate(o[0],o[1]);x.scale(1,V.sn);const l=x.createRadialGradient(0,0,0,0,0,r);l.addColorStop(0,'rgba(110,190,235,.42)');l.addColorStop(.5,'rgba(70,135,185,.17)');l.addColorStop(1,'rgba(40,90,130,0)');x.fillStyle=l;x.beginPath();x.arc(0,0,r,0,7);x.fill();x.restore();
  for(const[q,c]of[[.87,'rgba(190,215,235,.5)'],[.43,'rgba(150,190,220,.22)']]){x.strokeStyle=c;x.lineWidth=1.2;x.beginPath();for(let a=0;a<=360;a+=3){const p=F(R*q*Math.sin(a*A2),R*q*Math.cos(a*A2));a?x.lineTo(...p):x.moveTo(...p)}x.stroke()}
  for(let a=0;a<360;a+=10){const q=R*(a%30?.9:.94),n=Math.sin(a*A2),c=Math.cos(a*A2);seg(F(R*.87*n,R*.87*c),F(q*n,q*c),'rgba(200,222,240,.55)',a%30?1:1.6)}
  if(!sd.off){if(sd.one)whole(x,sd.sides[0].v===0?3:sd.sides[0].c,false);else for(const q of sd.sides)shell(x,q.a,33,q.v===0?3:q.c,false)}
  const im=raw&&ftShip(raw,Math.round(w*d),Math.round(h*d),V,[.72,.95,1.08]);if(im)x.drawImage(im,0,0,w,h);x.globalCompositeOperation='source-over';/* no model yet: the outline */if(!raw&&ol){x.beginPath();ol[2].forEach(([a,b],i)=>{const p=P(a,0,b);i?x.lineTo(...p):x.moveTo(...p)});x.closePath();x.fillStyle='rgba(120,200,240,.26)';x.fill();x.strokeStyle='#c4ecff';x.lineWidth=1.8;x.shadowColor='#7fd0ff';x.shadowBlur=14*d;x.stroke();x.shadowBlur=0}
  /* a broken group at its mounts, all of them: the game doesn't say which one */
  const C=waComp()||{};for(const q of dm){const u=q.g&&C[q.g];if(!raw||!u)continue;const c=q.c>1?'#ff4d5c':'#ffb347',L=u.at.map(a=>P(a[0]-mid[0],a[1]-mid[1],a[2]-mid[2]));x.fillStyle=x.shadowColor=c;x.shadowBlur=9*d;for(const p of L){x.beginPath();x.arc(p[0],p[1],5.5,0,7);x.fill()}x.shadowBlur=0;x.strokeStyle=c;x.lineWidth=2.4;
   for(const H of[L.filter(p=>p[0]<w/2),L.filter(p=>p[0]>=w/2)]){if(!H.length)continue;const a=Math.min(...H.map(p=>p[0]))-15,b=Math.max(...H.map(p=>p[0]))+15,t=Math.min(...H.map(p=>p[1]))-15,v=Math.max(...H.map(p=>p[1]))+15;x.beginPath();for(const[X,Y,sx,sy]of[[a,t,1,1],[b,t,-1,1],[b,v,-1,-1],[a,v,1,-1]]){x.moveTo(X+sx*9,Y);x.lineTo(X,Y);x.lineTo(X,Y+sy*9)}x.stroke()}}});
 /* the light of a hit waits in its own picture at opacity 0. Drawn once per ship and size */
 const fk=[shipK,w,h,H0,d,!!raw,sd.one].join();if(fk!==FTS){FTS=fk;FTE.querySelectorAll('canvas.fx').forEach(e=>{const k=e.dataset.k,q=FT_SIDES.find(y=>y[0]===k),use=k==='H'?!!raw:sd.one?k==='S':k!=='S';if(!use){e.width=e.height=1;return}can(e,x=>{if(k==='H'){const im=ftShip(raw,Math.round(w*d),Math.round(h*d),V,[2.6,1.25,.55]);if(im){x.drawImage(im,0,0,w,h)}}else if(q)shell(x,q[2],33,0,true);else whole(x,0,true)})})}}
/* before every other alert */
const ftMis=()=>`<div class="al" role="alert"><div class="tm"><b>!</b></div><div><span>MISSILE</span><em>LOCKED ON YOU</em></div></div>`;
/* one effect per place. Another hit lights it up again from where it is, so fast fire glows and doesn't flicker */
function ftLight(k){const e=FQ(`canvas.fx[data-k="${k}"]`);if(!e||e.width<2)return;if(e._an)e._an.cancel();e._an=e.animate([{opacity:1},{opacity:.85,offset:.2},{opacity:0}],{duration:800,easing:'ease-out'});e._an.onfinish=()=>{e._an=null}}
function ftHit(){for(const k of ftHits(HITT?HITT.list:[],FTW,Date.now()))ftLight(k)}
function ftStep(){const on=ftWant();if(on!==FTO){FTO=on;RTC.toggle('rwf',on);FTK='';if(on)for(const k in FTW)delete FTW[k];if(!on)RTC.remove('rwfa')}return on}
function ftView(){if(!ftStep())return false;const M=MODEL,sd=ftSides({v:shieldVals(),off:S.off,none:NOSH()}),dm=ftDamage({lamp:M.lamp||M.ann,groups:(K2.sysRes||{}).groups,mis:S.mis}),h=M.hull,E=envData(),V=envVerdict(E)||['',''],w=weapons,rd=w.filter(x=>x[2]&&x[3]).length,np=w.some(x=>!x[2]),cm=M.cm||{};
 put(FQ('#fhu>b'),h==null?'—':`<span class="${LC[lv(h,70,35)]}">${Math.round(h)}</span><u>%</u>`);{const b=FQ('#fhu .bar');st(b.firstChild,'width',cl2(h||0,0,100).toFixed(1)+'%');cls(b,'a',lv(h,70,35)===1);cls(b,'r',lv(h,70,35)===2)}
 put(FQ('#fsn'),sd.sides.map(q=>`<div class="fsd ${q.k} c${q.c}${sd.off?' of':''}"><b>${q.t}</b><i>${q.l}</i></div>`).join(''));
 cls(FQ('#fdl'),'many',dm.length>3);put(FQ('#fdl'),dm.map(q=>`<div class="fdm fcd c${q.c}">${FTU}<em></em>${ic(q.i)}<div><span>${q.n}</span><b>${q.t}</b></div></div>`).join('')||'<div class="ok">ALL SYSTEMS OK</div>');
 const cnt=(i,l,v)=>`<p><i>${ic(i)}${l}</i><b class="${v!=null&&v<8?'a':''}">${v==null?'—':v}</b></p>`;put(FQ('#fcm'),FTU+cnt('x-decoy','DECOY',cm.decoy)+cnt('x-noise','NOISE',cm.noise)+`<p><i>${ic('i-weapon')}GUNS</i><b class="${np?'r':!rd&&w.length?'a':''}">${!w.length?'NONE':np&&!rd?'OFF':rd+'/'+w.length}</b></p>`);
 {const t=String(V[1]||''),y=/HELMET REQUIRED$/.test(t);hide(FQ('#fvc'),!y);if(y)put(FQ('#fvc'),esc(t).replace(' · HELMET','<br>HELMET'))}ftDraw(sd,dm);const al=!!Q('#alc').firstChild;RTC.toggle('rwfa',al);return true}
"""
