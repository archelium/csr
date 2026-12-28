"""The site page: one place of Nyx I with its plan from above, turrets, spawns and what is inside. Opened from Places.
Data: /api/site (sc_sites.py), the plan is a picture of kind "plan" from the packs. Marks are drawn over it in metres."""

SITE_CSS = r"""
/* ==== site page ==== */
.s-site{height:100vh;min-height:46rem}.s-siteg{display:grid;grid-template-columns:minmax(0,1fr) 24rem;gap:.9rem;flex:1;min-height:0}.s-siteg>.s-col{min-height:0}
.s-site .s-side{overflow:hidden auto;padding-right:.2rem}.s-site .s-side>.s-sec{flex:none}
.s-sitev{position:relative;flex:1;min-height:20rem;overflow:hidden;border-radius:.3rem;background:#0d1013;touch-action:none;cursor:grab;outline-offset:-2px}.s-sitev:active{cursor:grabbing}
.s-sitev>div{position:absolute;left:50%;top:50%;transform-origin:0 0}.s-sitev img,.s-sitev svg{position:absolute;inset:0;width:100%;height:100%;display:block}.s-sitev svg{overflow:visible}
.s-sitev .k{transform:scale(var(--k,1))}.s-sitev [data-sp]{cursor:pointer}.s-sitev text{font:600 13px var(--font,"Segoe UI",sans-serif);fill:#e6ebf0;text-anchor:middle;paint-order:stroke;stroke:#0d1013;stroke-width:4px;stroke-linejoin:round}
.s-sitev .tu{fill:#ff8a94}.s-sitev .tt{fill:#200808;stroke:none;font-weight:700;font-size:12px}.s-sitev .sp{fill:rgba(255,138,148,.14);stroke:#ff8a94;stroke-width:2.5}.s-sitev .calm .sp{fill:rgba(201,211,222,.14);stroke:#c9d3de}.s-sitev .on .sp{fill:#ffb84d;stroke:#ffb84d}
.s-sitev .la{fill:#78c8ff}.s-sitev .kd{fill:#ffb84d}.s-sitev .pd{fill:#5be69a}.s-sitev .no{fill:var(--accent-hi)}
.s-sitev>.s-mapbtn{left:auto;top:.6rem;right:.6rem;transform:none}.s-sitef{display:flex;align-items:center;gap:.8rem;padding-top:.6rem;min-height:2.6rem;flex-wrap:wrap}.s-sitef .s-seg>button{gap:.45rem;padding:0 .8rem}.s-sitef .s-seg i{width:.7rem;height:.7rem;border-radius:.15rem;background:var(--c)}.s-sitef .s-seg i.o{border-radius:50%;background:none;box-shadow:inset 0 0 0 .16rem var(--c)}
.s-sitef p{margin:0;color:var(--lb);font-size:.94rem}.s-sitef p b{color:var(--tx)}
.s-sitek{display:grid;grid-template-columns:repeat(auto-fit,minmax(6.4rem,1fr));gap:.6rem;flex:none}.s-sitek div{padding:.5rem .8rem;border-radius:.35rem;background:var(--wellbg);box-shadow:var(--well)}.s-sitek b{display:block;font-size:1.5rem;line-height:1.2}.s-sitek span{color:var(--lb);font-size:.86rem}
.s-siter{width:100%;display:block;border-radius:.3rem;background:#0d1013}.s-siter circle.r{fill:none;stroke:#333a42}.s-siter text{fill:#98a2ad;font-size:11px;text-anchor:middle}.s-siter .tu{fill:#ff8a94}.s-siter .tt{fill:#200808;font-weight:700}.s-siter .wt{fill:#c9d3de}
.s-who{display:grid;grid-template-columns:6.4rem minmax(0,1fr) 2rem 4rem;gap:.6rem;align-items:center;min-height:1.65rem}.s-who small{color:var(--lb)}.s-siten{color:var(--lb);font-size:.86rem;margin:.5rem 0 0}
.s-site .s-tb td,.s-site .s-tb th{padding-left:.2rem;padding-right:.2rem}
@media(max-width:900px){.s-site{height:auto}.s-siteg{grid-template-columns:minmax(0,1fr)}.s-sitev{min-height:24rem}}
"""

SITE_JS = r"""
// ==== site page ====
const SITE={i:null,d:null,v:{z:1,x:0,y:0},off:new Set(['a','k']),sp:null,err:''};
const siteHas=i=>!PIC_OFF&&((PLC.dset=PLC.dset||new Set(PLC.d||[])).has(i));
// who the spawn lists name: [word, armor]
const SITE_WHO={combatant_medium_rifle:['Rifle','Medium'],combatant_light_smg:['SMG','Light'],combatant_medium_shotgun:['Shotgun','Medium'],combatant_light_sniper:['Sniper Rifle','Light'],combatant_heavy_lmg:['LMG','Heavy'],combatant_clothing_pistol:['Pistol','None'],labworker:['Lab Worker',''],admin:['Office Staff',''],logistics:['Hauler',''],farming:['Farmer',''],mining:['Miner','']};
const siteWho=k=>SITE_WHO[k]||[k.replace(/^combatant_/,'').replace(/_/g,' ').replace(/\b\w/g,c=>c.toUpperCase()),''];
const SITE_IN=[['Getting In',[['chip','Keycard Doors'],['auto','Other Doors'],['vent','Vents to Cut Open'],['ladder','Ladders'],['elev','Elevators']]],['Inside',[['safe','Safes With a Keypad'],['lock','Lockers'],['loot','Loot Stacks'],['term','Data Terminals'],['serv','Server Racks'],['drop','Drop-Off Lockers'],['bed','Medical Beds'],['board','Contract Boards']]],['Explosive',[['deto','Detatrine Containers'],['muni','Munitions Caches'],['gen','Generators'],['fuel','Fuel Tanks']]]];
function siteOpen(i){ Object.assign(SITE,{i,d:null,v:{z:1,x:0,y:0},sp:null,err:''}); siteDraw(); fetch(`/api/site?i=${i}&rev=${PLC.rev}`).then(r=>r.ok?r.json():Promise.reject()).then(d=>{ if(SITE.i===i){ SITE.d=d; siteDraw(); } }).catch(()=>{ if(SITE.i===i){ SITE.err='The Site Did Not Load'; siteDraw(); } }); }
function siteClose(){ SITE.i=SITE.d=null; secPlaces(); }
const siteSpawn=d=>d.hostile?'Enemy Spawn':'Spawn';
function siteDraw(){
  if(section!=='places') return; const i=SITE.i, d=SITE.d, p=plcP(i), sub=[pType(i)[0],d&&d.faction,pBody(i)[0],PLC.g[p[7]],pArea(i)].filter(Boolean).join(', ');
  if(PL.map){ PL.map.end(); PL.map=null; }
  const head=`<div class="s-head"><h1 class="s-cutoff">${esc(p[0])}</h1><div class="rt"><button type="button" class="s-btn" data-siteback>Back to Places</button></div></div>`;
  if(!d){ $('#content').innerHTML=`<div class="s-page s-site">${head}<div class="s-empty">${SITE.err||'Loading'}</div></div>`; return; }
  const n=a=>d[a].length, K=[[n('t'),'Defence Turrets'],[n('w'),'Watchtowers'],[n('l'),'Landing Pads'],[n('b'),'Buildings'],[n('s'),d.hostile?'Enemy Spawns':'Spawns'],[n('k'),'Keycard Doors']].filter(x=>x[0]);
  const sum={}; let keys=0; d.s.forEach(s=>{ keys+=s[4]; for(const k in s[3]) sum[k]=(sum[k]||0)+s[3][k]; }); const W=Object.entries(sum).sort((a,b)=>b[1]-a[1]), all=W.reduce((a,x)=>a+x[1],0), sizes=[...new Set(d.t.map(t=>t[0]))].sort((a,b)=>b-a);
  const side=[secBox('Site','Made From the Game Files',`<span class="s-slot" style="height:12.4rem">${picHtml('made',d.key,{s:960,now:1,sil:'place'})}</span><p class="s-siten">${esc(sub)}</p>`),
    n('t')||n('w')?secBox('Approach',d.north==null?'':'North Up',siteRound(d)):'',
    sizes.length?secBox('Defence Turrets','Two Guns Each, Energy',p2Table([['Size','3rem'],['',"2.6rem",1],['Damage','',1],['Reach','',1],['Health','',1]],sizes.map(s=>{ const g=d.guns[s]; return [`<b>S${s}</b>`,`\u00d7${d.t.filter(t=>t[0]===s).length}`,g?fmt(g[0]):'',g?`${(g[2]/1000).toFixed(1)} km`:'',g?fmt(g[3]):'']; }))+'<p class="s-siten">Damage of one shot. Reach is how far it flies.</p>'):'',
    W.length?secBox('Who Can Be There',`${fmt(all)} on the Spawn Lists`,W.map(([k,c])=>{ const w=siteWho(k); return `<div class="s-who"><span class="s-cutoff">${w[0]}</span>${scaleBar(c,W[0][1])}<b class="s-r s-n">${fmt(c)}</b><small>${w[1]}</small></div>`; }).join('')+`<p class="s-siten">The most the lists allow, not a head count.${keys?` ${fmt(keys)} can carry a keycard.`:''}${W.some(x=>siteWho(x[0])[1])?' Armor at the right.':''}</p>`):'',
    ...SITE_IN.map(([t,L])=>{ const R=L.filter(x=>d.c[x[0]]); return R.length?secBox(t,'',`<div class="s-facts">${R.map(([k,w])=>`<div><span>${w}</span><b>${fmt(d.c[k])}</b></div>`).join('')}</div>`):''; })].join('');
  const lay=[['t','Turrets','#ff8a94',''],['s',d.hostile?'Enemy Spawns':'Spawns',d.hostile?'#ff8a94':'#c9d3de','o'],['l','Landing Pads','#5be69a',''],['a','Ladders','#78c8ff',''],['k','Keycard Doors','#ffb84d',''],['b','Names','#e6ebf0','']].filter(x=>n(x[0]));
  $('#content').innerHTML=`<div class="s-page s-site">${head}<div class="s-siteg"><div class="s-col"><div class="s-sitek">${K.map(([v,t])=>`<div><b>${fmt(v)}</b><span>${t}</span></div>`).join('')}</div>`+
    `<section class="s-sec" style="flex:1"><div class="s-hd"><h2>Site Plan</h2><span>${fmt(Math.round(d.p[0]))} \u00d7 ${fmt(Math.round(d.p[1]))} m</span></div><div class="s-bd"><div class="s-sitev" id="siV" tabindex="0" role="img" aria-label="Site Plan"><div id="siI"><img src="${picSrc('plan',d.key,1600)}" alt="" draggable="false" onerror="this.remove()">${siteMarks(d)}</div><div class="s-mapbtn"><button type="button" class="s-btn s" data-siz="0.625" aria-label="Zoom Out">\u2212</button><button type="button" class="s-btn s" data-siz="1.6" aria-label="Zoom In">+</button></div></div>`+
    `<div class="s-sitef"><div class="s-seg" role="group" aria-label="Show">${lay.map(([k,t,c,o])=>`<button type="button" data-sil="${k}" class="${SITE.off.has(k)?'':'on'}" aria-pressed="${!SITE.off.has(k)}"><i class="${o}" style="--c:${c}"></i>${t}</button>`).join('')}</div><p id="siT"></p></div></div></section></div><div class="s-col s-side">${side}</div></div></div>`;
  siteWire(); siteTell();
}
// the marks over the plan, in metres. A mark keeps its size while the plan grows
function siteMarks(d){
  const [w,h]=d.p, at=(x,y,s,a='')=>`<g transform="translate(${x} ${-y})" ${a}><g class="k">${s}</g></g>`, g=(k,s)=>SITE.off.has(k)?'':`<g>${s}</g>`;
  return `<svg viewBox="${-w/2} ${-h/2} ${w} ${h}" class="${d.hostile?'':'calm'}">`+g('l',d.l.map(([x,y,s])=>at(x,y,`<text class="pd">Landing Pad, ${s} m</text>`)).join(''))+g('a',d.a.map(([x,y])=>at(x,y,'<rect class="la" x="-4" y="-4" width="8" height="8"/>')).join(''))+g('k',d.k.map(([x,y])=>at(x,y,'<rect class="kd" x="-5" y="-5" width="10" height="10" rx="2"/>')).join(''))+
    g('s',d.s.map(([x,y],i)=>at(x,y,`<circle r="14" fill="transparent"/><circle class="sp" r="7"/>`,`data-sp="${i}" class="${SITE.sp===i?'on':''}"`)).join(''))+g('t',d.t.map(([s,x,y])=>at(x,y,`<rect class="tu" x="-14" y="-11" width="28" height="22" rx="3"/><text class="tt" y="4.5">S${s}</text>`)).join(''))+g('b',d.b.map(([t,x,y])=>at(x,y,`<text>${esc(t)}</text>`)).join(''))+'</svg>';
}
// turrets and watchtowers around the site, north up, with the plan small in the middle
function siteRound(d){
  const a=(90-(d.north??90))*Math.PI/180, r=(x,y)=>[x*Math.cos(a)-y*Math.sin(a),-(x*Math.sin(a)+y*Math.cos(a))], P=d.t.map(t=>[...r(t[1],t[2]),t[0]]), Q=d.w.map(t=>r(...t)), far=Math.max(100,...P.concat(Q).map(q=>Math.hypot(q[0],q[1]))), st=[50,100,250,500,1000].find(s=>s*2.4>=far)||2000, R=Math.max(far*1.1,st), k=150/R;
  let s=`<svg class="s-siter" viewBox="-160 -160 320 320" role="img" aria-label="Turrets and Watchtowers Around the Site"><g transform="scale(${k}) rotate(${-a*180/Math.PI})" opacity=".85"><image href="${picSrc('plan',d.key,1600)}" x="${-d.p[0]/2}" y="${-d.p[1]/2}" width="${d.p[0]}" height="${d.p[1]}" style="mix-blend-mode:lighten"/></g>`;
  for(let q=st;q<=R*1.02;q+=st) s+=`<circle class="r" r="${q*k}"/><text y="${-q*k-3}">${fmt(q)} m</text>`;
  return s+Q.map(q=>`<circle class="wt" cx="${q[0]*k}" cy="${q[1]*k}" r="4"/>`).join('')+P.map(q=>`<rect class="tu" x="${q[0]*k-10}" y="${q[1]*k-8}" width="20" height="16" rx="2"/><text class="tt" x="${q[0]*k}" y="${q[1]*k+4}">S${q[2]}</text>`).join('')+'</svg>'+(Q.length?'<p class="s-siten">Dots are watchtowers.</p>':'');
}
function siteTell(){ const e=$('#siT'), d=SITE.d; if(!e||!d) return; const s=d.s[SITE.sp]; if(!s){ e.textContent=d.s.some(x=>Object.keys(x[3]).length)&&!SITE.off.has('s')?`Click ${d.hostile?'an':'a'} ${siteSpawn(d)} to see who can come out.`:''; return; } const L=Object.entries(s[3]); e.innerHTML=`<b>${siteSpawn(d)}</b> `+(L.length?L.map(([k,c])=>{ const w=siteWho(k); return `${c} ${w[0]}${w[1]?`, ${w[1]==='None'?'No':w[1]} Armor`:''}`; }).join(' \u00b7 ')+(s[4]?` \u00b7 ${s[4]} With a Keycard`:''):'No list in the files.'); }
function siteFit(){
  const v=$('#siV'), b=$('#siI'), d=SITE.d; if(!v||!b||!d) return; const w=v.clientWidth, h=v.clientHeight, [sx,sy]=d.p, k=Math.min(w/sx,h/sy), V=SITE.v, X=Math.max(0,sx*k*V.z/2-w*.3), Y=Math.max(0,sy*k*V.z/2-h*.3); V.x=Math.max(-X,Math.min(X,V.x)); V.y=Math.max(-Y,Math.min(Y,V.y));
  b.style.width=sx*k+'px'; b.style.height=sy*k+'px'; b.style.transform=`translate(${V.x}px,${V.y}px) scale(${V.z}) translate(-50%,-50%)`; b.style.setProperty('--k',1/(k*V.z)*Math.min(1.15,.72+V.z*.14));
}
function siteZoom(f,x=0,y=0){ const V=SITE.v, z=Math.max(1,Math.min(12,V.z*f)), q=z/V.z; V.x=x-(x-V.x)*q; V.y=y-(y-V.y)*q; V.z=z; siteFit(); }
function siteWire(){
  const v=$('#siV'); let dr=null; new ResizeObserver((q,o)=>{ if(!v.isConnected) o.disconnect(); else siteFit(); }).observe(v); siteFit();
  v.onwheel=e=>{ e.preventDefault(); const r=v.getBoundingClientRect(); siteZoom(e.deltaY<0?1.25:.8,e.clientX-r.left-r.width/2,e.clientY-r.top-r.height/2); };
  v.onpointerdown=e=>{ if(e.button||e.target.closest('button')) return; dr=[e.clientX,e.clientY,0,e.target.closest('[data-sp]')]; v.setPointerCapture(e.pointerId); };
  v.onpointermove=e=>{ if(!dr) return; const x=e.clientX-dr[0], y=e.clientY-dr[1]; dr[2]+=Math.hypot(x,y); dr[0]=e.clientX; dr[1]=e.clientY; SITE.v.x+=x; SITE.v.y+=y; siteFit(); };
  v.onpointerup=v.onpointercancel=e=>{ if(dr&&e.type==='pointerup'&&dr[2]<5){ const n=dr[3]?+dr[3].dataset.sp:null; SITE.sp=n===SITE.sp?null:n; siteRe(); } dr=null; };
  v.onkeydown=e=>{ const k={ArrowLeft:[60,0],ArrowRight:[-60,0],ArrowUp:[0,60],ArrowDown:[0,-60]}[e.key]; if(k){ SITE.v.x+=k[0]; SITE.v.y+=k[1]; siteFit(); } else if(e.key==='+'||e.key==='=') siteZoom(1.6); else if(e.key==='-') siteZoom(1/1.6); else return; e.preventDefault(); };
}
function siteRe(){ const s=$('#siI svg'); if(s) s.outerHTML=siteMarks(SITE.d); siteTell(); }
document.addEventListener('click',e=>{
  if(section!=='places'||!PLC) return; const t=k=>e.target.closest(`[data-${k}]`); let b;
  if(SITE.i==null){ if(t('site')) siteOpen(PL.i); return; }
  if(t('siteback')) siteClose(); else if(b=t('siz')) siteZoom(+b.dataset.siz);
  else if(b=t('sil')){ const k=b.dataset.sil, on=SITE.off.has(k); on?SITE.off.delete(k):SITE.off.add(k); if(k==='s') SITE.sp=null; b.classList.toggle('on',on); b.setAttribute('aria-pressed',on); siteRe(); }
});
document.addEventListener('keydown',e=>{ if(e.key==='Escape'&&section==='places'&&SITE.i!=null) siteClose(); });
"""
