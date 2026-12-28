"""What lies behind the points on the map of a system: stars far off, the star, asteroid belts. Drawn on the 2D canvas.

The rocks are made up, the belts' distances are the game's. A belt is cut into cells along and across, each may hold
one rock, always the same one. Zooming in makes the cells smaller, so a belt keeps its rocks at every zoom."""

SPACE_JS = r"""
// ==== space behind the map ====
// belts: system, radius in m, name, colour of the rocks
const BELTS=[['nyx',1.5e10,'Glaciem Ring',[176,196,212]],['nyx',4.8e10,'Keeger Belt',[176,160,140]]];
const STARS={stanton:[255,226,178],pyro:[255,142,84],nyx:[206,224,255]};
const spHash=(a,b,c)=>{ let h=Math.imul(a^0x9e3779b9,0x85ebca6b)^Math.imul(b+0x7f4a7c15,0xc2b2ae35)^Math.imul(c+17,0x27d4eb2f); h^=h>>>15; h=Math.imul(h,0x2c1b3c6d); h^=h>>>12; h=Math.imul(h,0x297a2d39); return ((h^h>>>15)>>>0)/4294967296; };
const spLight=()=>document.documentElement.dataset.theme==='light';
// ten rocks of one colour, lit from the upper left
const spRocks={};
function rocksOf(c){
  const k=c.join(); if(spRocks[k]) return spRocks[k]; const L=[];
  for(let n=0;n<10;n++){ const s=64, cv=document.createElement('canvas'); cv.width=cv.height=s; const g=cv.getContext('2d'), P=[], m=9+n%4; for(let i=0;i<m;i++){ const a=i/m*6.283, r=s*(.3+.17*spHash(n,i,1)); P.push([s/2+Math.cos(a)*r,s/2+Math.sin(a)*r*(.68+.3*spHash(n,3,2))]); }
    const f=(v,a=1)=>`rgba(${c.map(x=>Math.round(x*v)).join()},${a})`; g.beginPath(); P.forEach((p,i)=>i?g.lineTo(...p):g.moveTo(...p)); g.closePath(); g.save(); g.clip(); const q=g.createLinearGradient(s*.2,s*.15,s*.75,s*.85); q.addColorStop(0,f(.86)); q.addColorStop(.45,f(.44)); q.addColorStop(1,f(.13)); g.fillStyle=q; g.fillRect(0,0,s,s);
    const mid=[s*(.42+.1*spHash(n,5,3)),s*(.4+.1*spHash(n,6,3))]; P.forEach((p,i)=>{ const o=P[(i+1)%m]; g.fillStyle=spHash(n,i,4)>.5?'rgba(255,255,255,.07)':'rgba(0,0,0,.16)'; g.beginPath(); g.moveTo(...p); g.lineTo(...o); g.lineTo(...mid); g.fill(); });
    for(let i=0;i<5;i++){ g.fillStyle='rgba(0,0,0,.2)'; g.beginPath(); g.arc(s*(.28+.44*spHash(n,i,5)),s*(.28+.44*spHash(n,i,6)),s*(.02+.045*spHash(n,i,7)),0,7); g.fill(); } g.restore(); L.push(cv); }
  return spRocks[k]=L;
}
// the cells of a belt in view. C: middle of the view, reach: how far it sees, flat: how flat the belt lies in it
function beltCells(k,z,C,reach,flat){
  const lv=Math.max(0,Math.min(16,Math.floor(Math.log2(z)*.55))), n=720*2**lv, wide=k*.05, rows=6*2**lv, d=wide*2/rows, away=Math.hypot(C[0],C[1])-k, far=reach/flat;
  const r0=Math.max(0,Math.floor((away-far+wide)/d)), r1=Math.min(rows-1,Math.ceil((away+far+wide)/d)), a=Math.atan2(C[1],C[0]), h=Math.hypot(C[0],C[1])<far?Math.PI:Math.min(Math.PI,far/k*1.6);         // with the star in view the belt can be on any side of it
  return r1<r0||far<Math.abs(away)-wide&&z>=3?null:{lv,n,wide,d,r0,r1,i0:Math.floor((a-h)/6.283185307*n),i1:Math.min(Math.floor((a-h)/6.283185307*n)+n-1,Math.ceil((a+h)/6.283185307*n))};
}
function drawBelt(g,w,h,z,k,c,V,S,C,pr,tilt){
  const q=beltCells(k,V.z,C,Math.hypot(w,h)/2/S,Math.max(.25,tilt)); if(!q||(q.i1-q.i0+1)*(q.r1-q.r0+1)>60000) return; const R=rocksOf(c), light=spLight(), cell=6.283185307*k/q.n*S;
  for(let i=q.i0;i<=q.i1;i++){ const j=(i%q.n+q.n)%q.n; for(let r=q.r0;r<=q.r1;r++){ const e=spHash(j,r,q.lv), off=-q.wide+(r+spHash(j,r,31))*q.d, x=off/q.wide; if(e>.62*Math.exp(-5*x*x)) continue;
    const a=(i+spHash(j,r,32))/q.n*6.283185307, m=k+off, p=pr([m*Math.cos(a),m*Math.sin(a),(spHash(j,r,33)-.5)*q.wide*.3/V.z**.5]); if(p[0]<-20||p[1]<-20||p[0]>w+20||p[1]>h+20) continue;
    const u=spHash(j,r,34), s=(1.3+3.2*u*u*u+Math.min(1,Math.log2(V.z)/6)*(1+15*u**5))*z, t=spHash(j,r,35); g.globalAlpha=light?.16+.26*t:.4+.5*t; if(s<2.6*z){ g.fillStyle=`rgb(${c.map(v=>Math.round(v*(light?.55:.62)))})`; g.fillRect(p[0]-s/2,p[1]-s/2,s*.8,s*.8); continue; }
    g.drawImage(R[Math.floor(t*10)],p[0]-s,p[1]-s,s*2,s*2); } }
  g.globalAlpha=1;
}
function drawSky(g,w,h,z,V,sys){
  if(spLight()) return; const c=STARS[sys]||STARS.nyx, dx=V.lo*2.2, dy=V.la*2.2; let q=g.createRadialGradient(w*.5,h*.5,0,w*.5,h*.5,Math.max(w,h)*.62); q.addColorStop(0,`rgba(${c.map(v=>Math.round(v*.4))},.2)`); q.addColorStop(1,'rgba(0,0,0,0)'); g.fillStyle=q; g.fillRect(0,0,w,h);
  for(let i=0;i<260;i++){ const x=((spHash(i,1,1)*w*1.2-dx)%w+w)%w, y=((spHash(i,2,1)*h*1.2+dy)%h+h)%h, u=spHash(i,3,1); g.fillStyle=`rgba(214,226,240,${.07+.3*u**4})`; const s=(u>.93?1.5:.9)*z; g.fillRect(x,y,s,s); }
}
function drawStar(g,x,y,r,sys){
  const c=STARS[sys]||STARS.nyx, f=a=>`rgba(${c},${a})`, light=spLight(); let q=g.createRadialGradient(x,y,r*.6,x,y,r*6); q.addColorStop(0,f(light?.8:.55)); q.addColorStop(.25,f(.17)); q.addColorStop(1,f(0)); g.fillStyle=q; g.beginPath(); g.arc(x,y,r*6,0,7); g.fill();
  q=g.createRadialGradient(x,y,0,x,y,r); q.addColorStop(0,'#fff'); q.addColorStop(.55,f(1)); q.addColorStop(1,f(.85)); g.fillStyle=q; g.beginPath(); g.arc(x,y,r,0,7); g.fill();
}
if(typeof module!=='undefined') Object.assign(module.exports,{beltCells,spHash});
"""
