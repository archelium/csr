"""The 3D view on the page of a ship, an FPS weapon or a piece of armor in the Catalog and in the Loadouts: it takes the place of the picture once the model is there.
Drag to turn, wheel to come closer, double click to go back. Paints, gear and doors are chosen on it, guns come from the page.

One view at a time (SH). A page that draws itself anew calls shPlace() again and gets the same canvas back, so nothing loads twice.
It starts by itself unless you chose Picture or the game runs, then it waits for the 3D button. When its page is gone the
graphics memory is freed within two seconds.
Your own ship's page asks for it with wait: the picture stays until you press 3D there, and that choice is not kept.
A PC that draws the first frames too slowly loses the reflection on the ground first and goes back to the picture once, by itself. Settings > Online Data turns it all off."""

SHOW_CSS = r"""
.sh-on .s-pic,.sh-on .s-dim,.s-one .pic.sh-on::before{opacity:0}.sh-cv{position:absolute;inset:0;width:100%;height:100%;cursor:grab;touch-action:none;opacity:0;transition:opacity .25s}.sh-cv.in{opacity:1}.sh-cv:active{cursor:grabbing}
.sh-t,.sh-b{position:absolute;left:.7rem;right:.7rem;display:flex;gap:.6rem;align-items:center;pointer-events:none}.sh-t{top:.55rem;justify-content:flex-end}.sh-b{bottom:.55rem;flex-wrap:wrap}.sh-t>*,.sh-b>*{pointer-events:auto}
.sh-t small{color:var(--lb)}.sh-b .sh-m{flex:1 1 12rem;display:flex;flex-wrap:wrap;justify-content:flex-end;gap:.5rem;pointer-events:none}.sh-b .sh-m>*{pointer-events:auto}#shFire{touch-action:none;user-select:none;-webkit-user-select:none}.sh-l{position:absolute;right:.7rem;top:2.9rem;display:flex;flex-direction:column;align-items:flex-end;gap:.4rem;pointer-events:none}.sh-l>*{pointer-events:auto}.sh-b [aria-pressed="true"],.sh-l [aria-pressed="true"]{color:var(--accent-text);box-shadow:inset 0 0 0 1px var(--accent-hi)}.sh-sc .sh-t .s-seg,.sh-sc .sh-b .s-btn,.sh-sc .sh-l .s-btn{background:rgba(11,14,18,.78)}.sh-b select{height:1.8rem;max-width:17rem}@media(prefers-reduced-motion:reduce){.sh-cv{transition:none}}
"""

SHOW_MODEL_JS = r"""
// the buttons for a ship's moving parts: [[label, [clip numbers], on at the start]]. Parts of one kind go together: [label, kind, words in the
// clip's name]. A clip takes the first that fits, one without a fit or with off (nothing to see from outside) has no button
const SH_PARTS=[['Gear','gear'],['Wings','wings'],['Engines','vtol'],['Engines','thruster'],['Canopy','canopy'],['Ramps','door ladder',/ramp/],['Docking Port','door',/docking/],['Elevators','door ladder',/lift|elevator/],['Cargo Doors','door',/cargo|hangar|garage|bay|landing_pad|salvage|drone|crafter/],['Doors','door'],['Ladders','ladder'],
  ['Bomb Bay','weapon',/bomb/],['Missile Bays','weapon',/missile|torpedo/],['Weapons','weapon'],['Turrets','turret'],['Arms','arm'],['Outriggers','other',/outrigger/],['Antenna','other',/sat_array/],['Blades','other',/blade/],['Bonnet','other',/bonnet/],['Trunk','other',/boot/],['Grille','other',/grille/],['Steps','other',/step/],['Light Covers','other',/headlight/]];
const shPart=c=>c.off?null:(SH_PARTS.find(([,k,w])=>k.split(' ').includes(c.kind)&&(!w||w.test(String(c.label||'').toLowerCase())))||[])[0];
function shParts(clips,rest){ const R=[], N=(clips||[]).map(shPart); for(const n of new Set(SH_PARTS.map(p=>p[0]))){ const L=N.map((m,i)=>m===n?i:-1).filter(i=>i>=0); if(L.length) R.push([n,L,L.some(i=>+(rest||{})[i])]); } return R; }
// what stands open at the start. arms: guns that fold into the hull are out, to be seen
const shRest=(clips,rest,arms)=>{ const R={...rest}; if(arms) (clips||[]).forEach((c,i)=>{ if(c.kind==='weapon') R[i]=1; }); return R; };
// the paints to choose from: [[tag, name]], the ship's name in front is left out
function shPaints(paints,ship){ const w=String(ship||'').toLowerCase().split(/[\s-]+/); return (paints||[]).map(([t,n])=>{ if(!n) return [t,'Factory Paint']; let q=n.split(' '); while(q.length>2&&w.includes(q[0].toLowerCase())) q.shift(); if(q.length>1&&/^(livery|paint|skin)$/i.test(q[q.length-1])) q.pop(); return [t,q.join(' ')]; }).sort((a,b)=>(b[1]==='Factory Paint')-(a[1]==='Factory Paint')||a[1].localeCompare(b[1])); }
// the lights a ship has: [[kind, label]]. engine: its model has glowing engines
const SH_LIGHTS=[['h','Headlights'],['l','Landing Lights'],['n','Nav Lights'],['e','Emergency Lights'],['b','Hull Lights'],['c','Cockpit'],['g','Engine Glow']];
const shLights=(lamps,engine)=>SH_LIGHTS.filter(([k])=>k==='g'?engine:(lamps||[]).some(l=>l[0]===k));
// where a ship stands in the 3D view: [[key, name]]
const SH_SCENES=[['studio','Studio'],['hangar','Hangar'],['space','Space']], shScene=k=>SH_SCENES.some(s=>s[0]===k)?k:'studio';
// the pieces of a figure for the renderer: [[model, skin, place]]. cls is the page's own piece, it is always there: a body it doesn't
// come in gives way to the other one. figure: a whole one, without a helmet it gets a plain head
function shPieces(L,M,cls,body,figure){ const own=M[cls], g=own&&own.slot!=='backpack'&&!own.g.includes(body)?own.g[0]:body, core=L.map(c=>M[c]).find(m=>m&&m.slot==='core'), b=(core&&core.back||{})[g]||(M['']||{})[g]||null;
  const P=L.filter(c=>M[c]).map(c=>{ const m=M[c]; return m.slot==='backpack'?[m.id+'~'+(m.g.includes(g)?g:m.g[0]),c,b]:m.g.includes(g)?[m.id+'~'+g,c,null]:null; }).filter(Boolean);
  return figure&&P.length&&!P.some(p=>M[p[1]].slot==='helmet')?[...P,['head~'+g,'head',null]]:P; }
// the skins of a weapon to choose from: [[class, name]], the first one is the weapon itself. A name keeps only what sets it apart.
// Two of the same name: the one on the page, cur, else the first
function shSkins(L,cur){ const key=w=>w.toLowerCase().replace(/[^a-z0-9]/g,''), base=new Set(String((L[0]||[])[1]||'').split(/\s+/).map(key)), seen=new Set(), R=[];
  (L||[]).forEach(([c,n],i)=>{ const q=/["\u201c'\u2018](.+?)["\u201d'\u2019](?=\s|$)/.exec(n||''), t=!i?'Standard':q?q[1]:String(n||'').split(/\s+/).filter(w=>key(w)&&!base.has(key(w))).join(' '); const u=t||'Standard'; if(!seen.has(u)){ seen.add(u); R.push([c,u]); }else if(c===cur) R.find(r=>r[1]===u)[0]=c; });
  return R.slice(0,1).concat(R.slice(1).sort((a,b)=>a[1].localeCompare(b[1]))); }
// frame times in ms: too slow to be of use? The first frame prepares the materials and doesn't count
const shLag=(T,ms=150)=>{ const d=T.slice(1).map((t,i)=>t-T[i]).slice(1).sort((a,b)=>a-b); return d.length>=4&&d[d.length>>1]>ms; };
// what to give up for it: '', 'plain' (the reflection on the ground) or 'picture' (3D, only when it started by itself)
const shGive=(T,plain,auto)=>!plain&&shLag(T,50)?'plain':plain&&auto&&shLag(T)?'picture':'';
// the guns of a ship by mount: what the page's slots hold, else the stock ones
const shGuns=(load,items)=>{ const G={}; for(const [id,stock] of load||[]) G[id]=items&&items[id]?items[id].c:stock; return G; };
if(typeof module!=='undefined') module.exports=Object.assign(module.exports||{},{shParts,shRest,shGive,shPaints,shSkins,shPieces,shScene,SH_SCENES,shLights,shGuns,shLag});
"""

SHOW_JS = r"""
// ==== 3D view ====
const SH={v:null,cv:null,c:'',box:null,info:{},guns:null,tag:'',on:{},run:0,pct:-1,err:'',ok:true,timer:0};
// this PC gave up on 3D by itself, and nobody asked for it since
const shSlow=()=>localStorage.getItem('csr3d')==='0'&&localStorage.getItem('csr3dSlow')==='1';
const shWants=()=>localStorage.getItem('csr3d')!=='0', shAsk=(u,n=3)=>fetch(u).catch(e=>{ if(n<2) throw e; return new Promise(r=>setTimeout(r,250)).then(()=>shAsk(u,n-1)); }), shGet=(k,c)=>shAsk(`/api/3d?k=${k}&c=${encodeURIComponent(c)}`).then(r=>{ if(!r.ok) throw Error(r.status===404?'none':'offline'); return k==='tex'?r.blob():r.arrayBuffer(); });
const shCode=()=>SH.code=SH.code||fetch('/api/3d?k=js').then(r=>r.ok?r.text():Promise.reject(Error('offline'))).then(t=>new Function(t+';return Show3D')()).catch(e=>{ SH.code=null; throw e; });
const shArms=()=>SH.arm=SH.arm||shAsk('/api/3d?k=fire').then(r=>r.ok?r.json():Promise.reject(Error('offline'))).then(d=>d.guns?d:null).catch(()=>{ SH.arm=null; return null; });
const shInfo=async c=>SH.info[c]=SH.info[c]||await fetch(`/api/3d?k=info&c=${encodeURIComponent(c)}`).then(r=>r.json());
function shEnd(){ SH.run++; clearInterval(SH.timer); if(SH.v) SH.v.close(); if(SH.cv) SH.cv.remove(); Object.assign(SH,{v:null,cv:null,c:'',box:null,on:{},pct:-1,err:'',tag:''}); }
// puts the view into a page's picture. guns: {slot: class}, tag: the paint to start with, change(tag): a paint was picked, own: the page chooses
// the paint itself, skins: the choices for a weapon, only: the view is the page's preview, no switch to the picture, also while the game runs, move(v): the view moved
async function shPlace(box,c,name,guns,o={}){
  if(!box||!SH.ok){ return; } SH.guns=guns; SH.change=o.change||null; SH.name=name; SH.wait=!!o.wait; SH.own=!!o.own; SH.only=!!o.only; SH.move=o.move||null; SH.skins=o.skins||null; SH.wear=o.wear||null; SH.whole=!!o.whole; const had=SH.info[c]; if(had&&had.hand&&SH.cv&&had===SH.info[SH.c]) SH.c=c;
  if(SH.c===c&&SH.cv){ if(SH.v&&!(SH.info[c]&&(SH.info[c].hand||SH.info[c].armor))) SH.v.scene(SH.only?'studio':shScene(localStorage.getItem('csr3dScene'))); SH.box=box; box.append(SH.cv); if(SH.v&&SH.v.obj.length){ box.classList.add('sh-on'); if(SH.only&&!SH.arms) for(const [n,L] of SH.parts) if(['Weapons','Missile Bays','Bomb Bay'].includes(n)&&!SH.on[n]){ SH.on[n]=true; L.forEach(i=>SH.v.move(i,1)); } SH.arms=SH.only; if(SH.wear){ SH.tag=o.tag; shDress(SH.v).catch(()=>{}); }else{ const v=SH.v; v.guns(guns||{}).then(()=>{ if(SH.v===v&&v.armed()!==!!(SH.box&&SH.box.querySelector('#shFire'))) shBar(); }).catch(()=>{}); if(o.tag&&o.tag!==SH.tag) shTag(o.tag); } SH.v.wake(); }else if(o.tag) SH.tag=o.tag; shBar(); return; }
  shEnd(); const run=SH.run; SH.box=box; SH.c=c; let i; try{ i=await shInfo(c); }catch(e){ return; } if(run!==SH.run||!i.ship) return;
  if(i.hand) i.paints.forEach(p=>{ SH.info[p[0]]=i; }); SH.tag=o.tag||i.look; shBar(); if(SH.only?!shSlow():shWants()&&!i.game&&!SH.wait) shStart(true);
}
// back to the picture, the page can start it again
function shPicture(err){ const {box,c,guns,name,change,tag,wait,own,only,move,skins,wear,whole}=SH; box.classList.remove('sh-on'); shEnd(); Object.assign(SH,{box,c,guns,name,change,tag,wait,own,only,skins,wear,whole,err:err||''}); shBar(); if(move){ SH.move=move; move(null); } }
// started by itself on a PC that can't keep up: the picture, once. Not while another window is in front, frames are rare then
function shWatch(run,auto,T=[]){ if(run!==SH.run||!SH.v||document.hidden||!document.hasFocus()) return; T.push(performance.now()); const g=shGive(T,!!SH.v.plain,auto); if(g==='plain'){ SH.v.plain=true; localStorage.setItem('csr3dPlain','1'); SH.v.wake(); requestAnimationFrame(()=>shWatch(run,auto)); }else if(g){ localStorage.setItem('csr3d','0'); localStorage.setItem('csr3dSlow','1'); shPicture('3D is slow on this PC.'); }else if(T.length<12) requestAnimationFrame(()=>shWatch(run,auto,T)); }
// the switch in the settings changed: the open page draws itself anew
function shSwitched(){ const b=SH.box; shEnd(); SH.info={}; if(b){ b.classList.remove('sh-on'); b.querySelectorAll('.sh-t,.sh-b,.sh-l').forEach(e=>e.remove()); } if(['ship','items','loadouts'].includes(section)) render(); }
// your own ship's page: the picture, and a 3D button when there is a model. With the stock guns
function shMine(s){ const box=$('.s-one .pic'); if(!s.c||!box||location.protocol==='file:') return; itLoad().then(()=>{ if(!IT.d||!box.isConnected) return; const r=IT.d.by[itCls(s.c)]; shPlace(box,s.c,s.n,shGuns(r&&r.x.load),{wait:true}); }); }
// dresses the figure, or shows the piece alone. Body and set are kept on this PC
const shBody=()=>localStorage.getItem('csr3dBody')==='f'?'f':'m', shSet=()=>localStorage.getItem('csr3dSet')!=='0', shWorn={};
async function shDress(v,progress){ const solo=!SH.whole&&!shSet(), cls=SH.tag, L=SH.wear(solo), ask=['',...L].filter(c=>!(c in shWorn)); if(ask.length) Object.assign(shWorn,await fetch('/api/3d?k=wear&c='+encodeURIComponent(L.join(','))).then(r=>r.json()));
  const P=shPieces(L,shWorn,cls,shBody(),!solo); if(!P.length) throw Error('none'); return v.wear(P,{solo,back:shWorn[cls].slot==='backpack'},progress); }
async function shStart(auto){
  const run=SH.run, c=SH.c, i=SH.info[c], tag=SH.tag, cv=document.createElement('canvas'); cv.className='sh-cv'; cv.setAttribute('aria-label','3D View'); SH.cv=cv; SH.box.append(cv); SH.pct=0; SH.err=''; shBar();
  try{ const V=await shCode(); if(run!==SH.run) return; const v=SH.v=new V(cv,shGet,i.game); v.plain=localStorage.getItem('csr3dPlain')==='1'; if(shHas(i)) v.scene(shScene(localStorage.getItem('csr3dScene'))); v.onmove=()=>{ if(SH.move) SH.move(v); }; v.onlost=()=>{ if(SH.v===v){ const b=SH.box; shEnd(); if(b) b.classList.remove("sh-on"); } };
    const pr=p=>{ if(run===SH.run){ SH.pct=p; shPct(); } }, O=i.armor?await shDress(v,pr):await v.load(i.ship,tag,pr,i.hand); if(run!==SH.run||!O) return; const rest=shRest(O.J.clips,i.rest,SH.only); for(const k in rest) O.pose[k]=1; v.pose(O); SH.parts=shParts(O.J.clips,rest); SH.on={}; SH.parts.forEach(p=>{ SH.on[p[0]]=p[2]; });
    if(i.armor){ if(SH.tag!==tag) await shDress(v); }else{ await v.guns(SH.guns||{}); if(SH.tag!==tag) await v.paint(SH.tag); } SH.lit={}; SH.lights=i.hand||i.armor?[]:shLights(i.lamps,v.glows()); if(SH.lights.length) v.setLamps(i.lamps); if(!i.armor&&i.hand!==1){ const A=await shArms(); if(A) v.arm(A); } if(run!==SH.run) return; v.fit(); SH.pct=-1; v.frame(0); v.wake(); SH.box.classList.add('sh-on'); cv.classList.add('in'); shHand(cv,v); SH.arms=SH.only; shBar(); shWatch(run,auto&&!localStorage.getItem('csr3dSlow')); SH.timer=setInterval(()=>{ if(!cv.isConnected){ if(SH.gone) shEnd(); SH.gone=true; }else SH.gone=false; },1000);
  }catch(e){ if(run!==SH.run) return; if(e.message==='no WebGL2') SH.ok=false; const box=SH.box; if(SH.v) SH.v.close(); cv.remove(); Object.assign(SH,{v:null,cv:null,pct:-1,err:e.message==='no WebGL2'?'':'3D model could not be loaded.'}); if(box) box.classList.remove('sh-on'); shBar(); }
}
function shHand(cv,v){ let p=null; cv.onpointerdown=e=>{ if(e.button) return; p=[e.clientX,e.clientY,0,0]; v.spin=null; cv.setPointerCapture(e.pointerId); }; cv.onpointermove=e=>{ if(!p) return; const x=(e.clientX-p[0])*.006, y=(e.clientY-p[1])*.005; p=[e.clientX,e.clientY,x,y]; v.turn(x,y); v.wake(); }; cv.onpointerup=cv.onpointercancel=()=>{ if(p&&Math.abs(p[2])+Math.abs(p[3])>.012){ v.spin={x:p[2],y:p[3]}; v.wake(); } p=null; };
  cv.onwheel=e=>{ e.preventDefault(); v.v.zoom=Math.max(.6,Math.min(9,v.v.zoom*Math.exp(-e.deltaY*.0012))); v.wake(); }; cv.ondblclick=()=>{ v.v={...v.home}; v.wake(); };
  cv.tabIndex=0; cv.onkeydown=e=>{ const k={ArrowLeft:[-.12,0],ArrowRight:[.12,0],ArrowUp:[0,-.1],ArrowDown:[0,.1]}[e.key]; if(k){ e.preventDefault(); v.turn(k[0],k[1]); v.wake(); }else if(e.key==='+'||e.key==='-'){ v.v.zoom=Math.max(.6,Math.min(9,v.v.zoom*(e.key==='+'?1.2:1/1.2))); v.wake(); } }; new ResizeObserver(()=>v.wake()).observe(cv); }
// scenes are for ships on their own page, a loadout keeps the studio
const shHas=i=>!i.hand&&!i.armor&&!SH.only;
const shPct=()=>{ const e=SH.box&&SH.box.querySelector('.sh-p'); if(e) e.textContent=SH.pct>0?`Loading ${Math.round(SH.pct*100)} %`:'Loading'; };
async function shTag(t){ SH.tag=t; if(SH.v&&SH.v.obj.length) try{ await SH.v.paint(t); }catch(e){ SH.err=SH.skins?'Skin could not be loaded.':'Paint could not be loaded.'; shBar(); } }
function shBar(){ const box=SH.box; if(!box) return; box.querySelectorAll('.sh-t,.sh-b,.sh-l').forEach(e=>e.remove()); const i=SH.info[SH.c]; if(!i||!i.ship||!SH.ok) return; const live=SH.v&&SH.pct<0; box.classList.toggle('sh-sc',!!live&&shHas(i)&&shScene(localStorage.getItem('csr3dScene'))!=='studio');
  box.insertAdjacentHTML('beforeend',`<div class="sh-t">${SH.err?`<small role="alert">${SH.err}</small>`:''}${SH.pct>=0?'<small class="sh-p" role="status">Loading</small>':''}${SH.only?"":`<div class="s-seg s" role="group" aria-label="View"><button type="button" data-shv="pic" class="${SH.cv?'':'on'}">Picture</button><button type="button" data-shv="3d" class="${SH.cv?'on':''}">3D</button></div>`}</div>`+
    (live&&SH.lights&&SH.lights.length&&!SH.only?`<div class="sh-l" role="group" aria-label="Lights">${SH.lights.map(([k,n])=>`<button type="button" class="s-btn s" data-shl="${k}" aria-pressed="${!!SH.lit[k]}">${n}</button>`).join('')}</div>`:'')+
    (live?`<div class="sh-b">${(SH.skins||i.paints).length>1&&!SH.own?`<span class="selwrap"><select aria-label="${SH.skins?'Skin':'Paint'}" id="shPaint">${(SH.skins?shSkins(SH.skins,SH.tag):shPaints(i.paints,SH.name)).map(([t,n])=>`<option value="${attrEsc(t)}" ${t===SH.tag?'selected':''}>${esc(n)}</option>`).join('')}</select></span>`:''}${shHas(i)?`<span class="selwrap"><select aria-label="Scene" id="shScene">${SH_SCENES.map(([k,n])=>`<option value="${k}" ${k===shScene(localStorage.getItem('csr3dScene'))?'selected':''}>${n}</option>`).join('')}</select></span>`:''}${i.armor?`<span class="selwrap"><select aria-label="Body" id="shBody">${[['m','Male'],['f','Female']].map(([k,n])=>`<option value="${k}" ${k===shBody()?'selected':''}>${n}</option>`).join('')}</select></span>`:''}<div class="sh-m">${i.armor&&!SH.whole?`<button type="button" class="s-btn s" id="shSet" aria-pressed="${shSet()}">Full Set</button>`:''}${SH.parts.map(([n])=>`<button type="button" class="s-btn s" data-shp="${n}" aria-pressed="${!!SH.on[n]}">${n}</button>`).join('')}${SH.v.armed()?'<button type="button" class="s-btn s" id="shFire" aria-pressed="false">Fire</button>':''}</div></div>`:''));
  shTrigger(box.querySelector('#shFire'));
  const z=box.querySelector('#shScene'); if(z) z.onchange=()=>{ localStorage.setItem('csr3dScene',z.value); if(SH.v) SH.v.scene(z.value); shBar(); };
  const again=()=>{ if(SH.v) shDress(SH.v).catch(()=>{ SH.err='3D model could not be loaded.'; shBar(); }); }, y=box.querySelector('#shBody'), w=box.querySelector('#shSet'); if(y) y.onchange=()=>{ localStorage.setItem('csr3dBody',y.value); again(); };
  if(w) w.onclick=()=>{ localStorage.setItem('csr3dSet',shSet()?'0':'1'); w.setAttribute('aria-pressed',shSet()); again(); };
  const s=box.querySelector('#shPaint'); if(s) s.onchange=()=>{ if(!SH.skins) shTag(s.value); if(SH.change) SH.change(s.value); }; shPct(); }
// Fire: held down with the mouse, a finger or a key. Drawn away from the button over the ship, the turrets follow
function shTrigger(b){ if(!b) return; const v=SH.v, on=x=>{ if(SH.v!==v) return; v.fire(x); b.setAttribute('aria-pressed',x); };
  b.onpointerdown=e=>{ if(e.button) return; b.setPointerCapture(e.pointerId); on(true); }; b.onpointermove=e=>{ if(!v.trig||!b.hasPointerCapture(e.pointerId)) return; const r=b.getBoundingClientRect(); if(v.tgt||e.clientX<r.left-8||e.clientX>r.right+8||e.clientY<r.top-8||e.clientY>r.bottom+8) v.aim(e.clientX,e.clientY); };
  b.onpointerup=b.onpointercancel=b.onlostpointercapture=()=>on(false); b.onblur=()=>on(false); b.oncontextmenu=e=>e.preventDefault();
  b.onkeydown=e=>{ if(e.key===' '||e.key==='Enter'){ e.preventDefault(); if(!e.repeat) on(true); } }; b.onkeyup=e=>{ if(e.key===' '||e.key==='Enter'){ e.preventDefault(); on(false); } }; b.onclick=e=>{ if(!e.detail){ on(true); on(false); } }; }
document.addEventListener('click',e=>{ let b; if(b=e.target.closest('[data-shv]')){ const on=b.dataset.shv==='3d'; if(!SH.wait) localStorage.setItem('csr3d',on?'1':'0'); if(on&&!SH.cv) shStart(); else if(!on&&SH.cv) shPicture();  }
  else if(b=e.target.closest('[data-shl]')){ const k=b.dataset.shl, on=SH.lit[k]=!SH.lit[k]; b.setAttribute('aria-pressed',on); SH.v.light(k,on); }
  else if(b=e.target.closest('[data-shp]')){ const n=b.dataset.shp, p=SH.parts.find(q=>q[0]===n), on=SH.on[n]=!SH.on[n]; b.setAttribute('aria-pressed',on); p[1].forEach(i=>SH.v.move(i,on?1:0)); } });
"""


def script():
    return SHOW_MODEL_JS + SHOW_JS
