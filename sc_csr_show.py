"""The 3D view on the page of a ship, an FPS weapon or a piece of armor in the Catalog and in the Loadouts: it takes the place of the picture once the model is there.
Drag to turn, wheel to come closer, double click to go back. Paints, gear and doors are chosen on it, guns come from the page.

One view at a time (SH). A page that draws itself anew calls shPlace() again and gets the same canvas back, so nothing loads twice.
It starts by itself unless you chose Picture or the game runs, then it waits for the 3D button. When its page is gone the
graphics memory is freed within two seconds.
Your own ship's page asks for it with wait: the picture stays until you press 3D there, and that choice is not kept.
A PC that draws the first frames too slowly loses the reflection on the ground first and goes back to the picture once, by itself. Settings > Downloads > 3D Models turns it all off."""

SHOW_CSS = r"""
.sh-on .s-pic,.sh-on .s-dim,.s-one .pic.sh-on::before{opacity:0}.sh-cv{position:absolute;inset:0;width:100%;height:100%;cursor:grab;touch-action:none;opacity:0;transition:opacity .25s}.sh-cv.in{opacity:1}.sh-cv:active{cursor:grabbing}
.sh-t,.sh-b{position:absolute;left:.7rem;right:.7rem;display:flex;gap:.6rem;align-items:center;pointer-events:none}.sh-t{top:.55rem;justify-content:flex-end}.sh-b{bottom:.55rem;flex-wrap:wrap}.sh-t>*,.sh-b>*{pointer-events:auto}
.sh-c{display:flex;gap:.3rem;margin-right:auto}.sh-c .s-btn.s-btn{width:1.8rem;height:1.6rem;padding:0;min-width:0;display:grid;place-items:center;background:var(--card)}.sh-c svg{width:.95rem;height:.95rem;fill:none;stroke:currentColor;stroke-width:1.4;stroke-linecap:round;stroke-linejoin:round}.sh-c [aria-pressed="true"]{color:var(--accent-text);box-shadow:inset 0 0 0 1px var(--accent-hi)}.sh-c select{height:1.6rem;width:5.6rem}.sh-pan .sh-cv{cursor:move}.sh-sc .sh-c .s-btn.s-btn{background:rgba(11,14,18,.78)}
.sh-big{position:fixed!important;inset:0!important;z-index:50;margin:0!important;max-width:none!important;border-radius:0!important;background:var(--one),var(--bg)!important}
.sh-t small{color:var(--lb)}.sh-b .sh-m,.sh-b .sh-f{display:flex;flex-wrap:wrap;gap:.4rem;pointer-events:none}.sh-b .sh-m>*,.sh-b .sh-f>*{pointer-events:auto}.sh-b .s-btn.s-btn{margin:0}.sh-b .sh-m{order:-1;flex:1 1 0;min-width:0}.sh-b:has(select) .sh-m{flex:0 0 100%}.sh-b .sh-f{margin-left:auto;flex:none;align-self:flex-end}.sh-b .sh-f .s-btn{min-width:4.6rem;background:var(--accent-dim),var(--card);box-shadow:inset 0 0 0 1px var(--accent-hi)}.sh-b .sh-f [aria-pressed="true"]{background:var(--accent-hi);color:var(--on)}#shFire,#shLaunch{touch-action:none;user-select:none;-webkit-user-select:none}.sh-l{position:absolute;right:.7rem;top:2.9rem;display:flex;flex-direction:column;align-items:flex-end;gap:.4rem;pointer-events:none}.sh-l>*{pointer-events:auto}.sh-b [aria-pressed="true"],.sh-l [aria-pressed="true"]{color:var(--accent-text);box-shadow:inset 0 0 0 1px var(--accent-hi)}.sh-sc .sh-t .s-seg,.sh-sc .sh-b .s-btn,.sh-sc .sh-l .s-btn{background:rgba(11,14,18,.78)}.sh-b select{height:1.8rem;max-width:17rem}@media(prefers-reduced-motion:reduce){.sh-cv{transition:none}}
"""

SHOW_MODEL_JS = r"""
// the buttons for a ship's moving parts: [[label, [clip numbers], on at the start]]. Parts of one kind go together: [label, kind, words in the
// clip's name]. A clip takes the first that fits, one without a fit or with off (nothing to see from outside) has no button
const SH_PARTS=[['Gear','gear'],['Wings','wings'],['VTOL','vtol'],['Engines','thruster'],['Canopy','canopy'],['Ramps','door ladder',/ramp/],['Docking Port','door',/docking/],['Elevators','door ladder',/lift|elevator/],['Cargo Doors','door',/cargo|hangar|garage|bay|landing_pad|salvage|drone|crafter/],['Doors','door'],['Ladders','ladder'],
  ['Turret Bays','weapon',/gunbay/],['Bomb Bay','weapon',/bomb/],['Missile Bays','weapon',/missile|torpedo/],['Weapons','weapon'],['Turrets','turret'],['Arms','arm'],['Refueling Arm','other',/refuel/],['Outriggers','other',/outrigger/],['Antenna','other',/sat_array/],['Blades','other',/blade/],['Bonnet','other',/bonnet/],['Trunk','other',/boot/],['Grille','other',/grille/],['Steps','other',/step/],['Light Covers','other',/headlight/]];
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
// the weapons on a figure: the same kind of list. A: [{slot p, s or a, model, skin, own: attachment slots it comes with, att: [{slot o, b or u, model, skin}]}], hold: the slot
// that is in the hands. Primary and secondary hang on the backpack where it has places, else on the core, the sidearm on the leg. A weapon without a place is left out
function shCarry(P,M,G,A,g,hold,M4){ const T=f=>M4.trs(f.slice(0,3),f.slice(3)), R=[], piece=s=>P.find(p=>(M[p[1]]||{}).slot===s), back=m=>{ const o=M4.id(); for(let r=0;r<3;r++){ for(let c=0;c<3;c++) o[c*4+r]=m[r*4+c]; o[12+r]=-(m[r*4]*m[12]+m[r*4+1]*m[13]+m[r*4+2]*m[14]); } return o; };
  for(const w of A){ const W=G.weapons[w.model]; if(!W) continue; let m=null; const c=M4.trs(W.c);
    if(w.slot===hold){ const h=G.hand[w.slot==='a'?'p':'r'][g]; m=M4.mul(T(h),c); }
    else{ const off=W[w.slot==='s'?'l':'r']; if(!off) continue; for(const s of w.slot==='a'?['legs','undersuit']:['backpack','core','undersuit']){ const p=piece(s), f=p&&(G.armor[p[0]]||{})[w.slot]; if(!f) continue; m=T(f); if(p[2]) m=M4.mul(M4.trs(p[2][0],p[2][1]),m); m=M4.mul(M4.mul(m,back(T(off))),c); break; } }
    if(!m) continue; const at=shFit(W,w,G); R.push([w.model,w.skin,null,{kind:'hand',slot:w.slot,m,hide:at.hide}]); for(const [k,md,sk,f] of at.on) R.push([md,sk,null,{kind:'hand',slot:w.slot+'/'+k,on:[w.slot,f]}]); }
  return R; }
// the attachments of a weapon: {on: [[slot, model, skin, place from the weapon's middle]], hide: own ones that are off}
function shFit(W,w,G){ const on=[], hide=[]; for(const k of ['o','b','u']){ const a=(w.att||[]).find(x=>x.slot===k), own=(w.own||{})[k]; if((W.j||'').includes(k)){ if(own&&a&&a.skin===own) continue; hide.push(k); } const f=W[k], c=a&&(G.weapons[a.model]||{}).c; if(!f||!c) continue;
    const [x,y,z,q]=f.slice(3), t=[2*(y*c[2]-z*c[1]),2*(z*c[0]-x*c[2]),2*(x*c[1]-y*c[0])], r=[c[0]+q*t[0]+y*t[2]-z*t[1],c[1]+q*t[1]+z*t[0]-x*t[2],c[2]+q*t[2]+x*t[1]-y*t[0]]; on.push([k,a.model,a.skin,[f[0]-W.c[0]+r[0],f[1]-W.c[1]+r[1],f[2]-W.c[2]+r[2],x,y,z,q]]); }
  return {on,hide}; }
// the missiles and racks a ship carries: what the loadout holds, else the stock ones. A rack of another kind has places of its own, it stays off
function shHang(D,ship,guns){ const R=[]; for(const [path,v] of Object.entries((D.ships||{})[ship]||{})){ const stock=D.classes[v[0]], c=guns&&path in guns?guns[path]:stock; if(!c||v[9]&&c!==stock) continue; const up=path.slice(0,path.lastIndexOf('/')); if(guns&&up&&guns[up]&&D.ships[ship][up]&&D.classes[D.ships[ship][up][0]]!==guns[up]) continue; R.push([path,c,v.slice(1,8),v[8],v[9]]); } return R; }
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
// where the camera stands for each side, the nose points to -z
const SH_VIEWS=[['front','Front',Math.PI,0],['rear','Rear',0,0],['left','Left',-Math.PI/2,0],['right','Right',Math.PI/2,0],['top','Top',Math.PI,1.45],['bottom','Bottom',Math.PI,-1.45]];
// a drag: moves the model with the right or middle button, Shift, or while Move is on, else turns it
const shDrag=(e,pan)=>e.button===1||e.button===2||e.shiftKey||pan?'pan':'turn', shZoom=(z,k)=>Math.max(.6,Math.min(9,z*k));
if(typeof module!=='undefined') module.exports=Object.assign(module.exports||{},{SH_VIEWS,shDrag,shZoom,shParts,shRest,shGive,shPaints,shSkins,shPieces,shCarry,shFit,shHang,shScene,SH_SCENES,shLights,shGuns,shLag});
"""

SHOW_JS = r"""
// ==== 3D view ====
const SH={v:null,cv:null,c:'',box:null,info:{},guns:null,tag:'',on:{},run:0,pct:-1,err:'',ok:true,timer:0};
// this PC gave up on 3D by itself, and nobody asked for it since
const shSlow=()=>localStorage.getItem('csr3d')==='0'&&localStorage.getItem('csr3dSlow')==='1';
const shWants=()=>localStorage.getItem('csr3d')!=='0', shAsk=(u,n=3)=>fetch(u).catch(e=>{ if(n<2) throw e; return new Promise(r=>setTimeout(r,250)).then(()=>shAsk(u,n-1)); }), shGet=(k,c)=>shAsk(`/api/3d?k=${k}&c=${encodeURIComponent(c)}`).then(r=>{ if(!r.ok) throw Error(r.status===404?'none':'offline'); return k==='tex'?r.blob():r.arrayBuffer(); });
const shCode=()=>SH.code=SH.code||fetch('/api/3d?k=js').then(r=>r.ok?r.text():Promise.reject(Error('offline'))).then(t=>new Function(t+';return Show3D')()).catch(e=>{ SH.code=null; throw e; });
const shArms=()=>SH.arm=SH.arm||shAsk('/api/3d?k=fire').then(r=>r.ok?r.json():Promise.reject(Error('offline'))).then(d=>d.guns?d:null).catch(()=>{ SH.arm=null; return null; });
const shGear=()=>SH.gear=SH.gear||shAsk('/api/3d?k=gear').then(r=>r.ok?r.json():Promise.reject(Error('offline'))).then(d=>d.poses?d:null).catch(()=>{ SH.gear=null; return null; });
const shInfo=async c=>SH.info[c]=SH.info[c]||await fetch(`/api/3d?k=info&c=${encodeURIComponent(c)}`).then(r=>r.json());
function shEnd(){ SH.run++; if(SH.big) shBig(false); clearInterval(SH.timer); if(SH.v) SH.v.close(); if(SH.cv) SH.cv.remove(); Object.assign(SH,{v:null,cv:null,c:'',box:null,on:{},pct:-1,err:'',tag:''}); }
// puts the view into a page's picture. guns: {slot: class}, tag: the paint to start with, change(tag): a paint was picked, own: the page chooses
// the paint itself, skins: the choices for a weapon, only: the view is the page's preview, no switch to the picture, also while the game runs, move(v): the view moved
async function shPlace(box,c,name,guns,o={}){
  if(!box||!SH.ok){ return; } SH.guns=guns; SH.change=o.change||null; SH.name=name; SH.wait=!!o.wait; SH.own=!!o.own; SH.only=!!o.only; SH.move=o.move||null; SH.skins=o.skins||null; SH.wear=o.wear||null; SH.whole=!!o.whole; SH.carry=o.carry||null; SH.fit=o.fit||null; const had=SH.info[c]; if(had&&had.hand&&SH.cv&&had===SH.info[SH.c]) SH.c=c;
  if(SH.c===c&&SH.cv){ if(SH.v&&!(SH.info[c]&&(SH.info[c].hand||SH.info[c].armor))) SH.v.scene(SH.only?'studio':shScene(localStorage.getItem('csr3dScene'))); SH.box=box; box.append(SH.cv); if(SH.v&&SH.v.obj.length){ box.classList.add('sh-on'); if(SH.only&&!SH.arms) for(const [n,L] of SH.parts) if(['Weapons','Missile Bays','Bomb Bay'].includes(n)&&!SH.on[n]){ SH.on[n]=true; L.forEach(i=>SH.v.move(i,1)); } SH.arms=SH.only; if(SH.wear){ SH.tag=o.tag; const u=SH.v; shDress(u).then(()=>{ if(SH.move&&SH.v===u) SH.move(u); }).catch(()=>{}); }else if(SH.fit){ const v=SH.v; (o.tag&&o.tag!==SH.tag?shTag(o.tag):Promise.resolve()).then(()=>shAttach(v)).catch(()=>{}); }else{ const v=SH.v; v.guns(guns||{}).then(()=>shRacks(v,SH.info[c].ship,guns)).then(()=>{ if(SH.v===v&&SH.move) SH.move(v); if(SH.v===v&&v.armed()!==!!(SH.box&&SH.box.querySelector('#shFire'))) shBar(); }).catch(()=>{}); if(o.tag&&o.tag!==SH.tag) shTag(o.tag); } SH.v.wake(); }else if(o.tag) SH.tag=o.tag; shBar(); return; }
  shEnd(); const run=SH.run; SH.box=box; SH.c=c; let i; try{ i=await shInfo(c); }catch(e){ return; } if(run!==SH.run||!i.ship) return;
  if(i.hand) i.paints.forEach(p=>{ SH.info[p[0]]=i; }); SH.tag=o.tag||i.look; shBar(); if(SH.only?!shSlow():shWants()&&!i.game&&!SH.wait) shStart(true);
}
// back to the picture, the page can start it again
function shPicture(err){ const {box,c,guns,name,change,tag,wait,own,only,move,skins,wear,whole,carry,fit}=SH; box.classList.remove('sh-on'); shEnd(); Object.assign(SH,{box,c,guns,name,change,tag,wait,own,only,skins,wear,whole,carry,fit,err:err||''}); shBar(); if(move){ SH.move=move; move(null); } }
// started by itself on a PC that can't keep up: the picture, once. Not while another window is in front, frames are rare then
function shWatch(run,auto,T=[]){ if(run!==SH.run||!SH.v||document.hidden||!document.hasFocus()) return; T.push(performance.now()); const g=shGive(T,!!SH.v.plain,auto); if(g==='plain'){ SH.v.plain=true; localStorage.setItem('csr3dPlain','1'); SH.v.wake(); requestAnimationFrame(()=>shWatch(run,auto)); }else if(g){ localStorage.setItem('csr3d','0'); localStorage.setItem('csr3dSlow','1'); shPicture('3D is slow on this PC.'); }else if(T.length<12) requestAnimationFrame(()=>shWatch(run,auto,T)); }
// the switch in the settings changed: the open page draws itself anew
function shSwitched(){ const b=SH.box; shEnd(); SH.info={}; if(b){ b.classList.remove('sh-on'); b.querySelectorAll('.sh-t,.sh-b,.sh-l').forEach(e=>e.remove()); } if(['ship','items','loadouts','blueprints'].includes(section)) render(); }
// your own ship's page: the picture, and a 3D button when there is a model. With the stock guns
function shMine(s){ const box=$('.s-one .pic'); if(!s.c||!box||location.protocol==='file:') return; itLoad().then(()=>{ if(!IT.d||!box.isConnected) return; const r=IT.d.by[itCls(s.c)]; shPlace(box,s.c,s.n,shGuns(r&&r.x.load),{wait:true}); }); }
// dresses the figure, or shows the piece alone. Body and set are kept on this PC
const shBody=()=>localStorage.getItem('csr3dBody')==='f'?'f':'m', shSet=()=>localStorage.getItem('csr3dSet')!=='0', shWorn={};
async function shDress(v,progress){ const solo=!SH.whole&&!shSet(), cls=SH.tag, L=SH.wear(solo), ask=['',...L].filter(c=>!(c in shWorn)); if(ask.length) Object.assign(shWorn,await fetch('/api/3d?k=wear&c='+encodeURIComponent(L.join(','))).then(r=>r.json()));
  const P=shPieces(L,shWorn,cls,shBody(),!solo), G=await shGear(); if(!P.length) throw Error('none'); const g=(P.find(p=>p[0].endsWith('~f')&&(shWorn[p[1]]||{}).slot!=='backpack')?'f':'m'), M4=v.constructor.M4, arms=SH.carry?await shLoad(SH.carry()):[], hold=shHold(); let bones=null; if(G){ bones={}; const K=G.poses[hold?hold==='a'?'p':'r':'a']; for(const s in K){ bones[s]={}; for(const i in K[s]) bones[s][i]=M4.trs(K[s][i].slice(0,3),K[s][i].slice(3)); } }
  const C=G?shCarry(P,shWorn,G,arms,g,hold,M4):[]; SH.lost=arms.filter(w=>!C.some(c=>c[3].slot===w.slot)).map(w=>w.skin).concat(L.filter(c=>!P.some(p=>p[1]===c))); return v.wear([...P.map(p=>[...p.slice(0,3),{slot:(shWorn[p[1]]||{}).slot}]),...C],{solo,bones,back:(shWorn[cls]||{}).slot==='backpack'},progress); }
// weapons and their attachments with the model each class has
const shMis=()=>SH.mis=SH.mis||shAsk('/api/3d?k=missiles').then(r=>r.ok?r.json():Promise.reject(Error('offline'))).then(d=>d.ships?d:null).catch(()=>{ SH.mis=null; return null; });
async function shRacks(v,ship,guns){ const D=await shMis(); if(!D||SH.v!==v) return; await v.dock((D.dock||{})[ship]||null); if(!D.ships[ship]||SH.v!==v) return; const L=[]; for(const [path,c,f,j,r] of shHang(D,ship,guns)){ const i=await shInfo(c); if(i&&i.ship&&D.c[i.ship]) L.push([path,i.ship,c,[...f,...D.c[i.ship]],j,r,D.fly[c]]); } if(SH.v===v) await v.hang(L); }
// Launch: the bays open first, then one missile a press, held one after the other
async function shLaunch(v){ const B=SH.parts.filter(p=>['Missile Bays','Bomb Bay'].includes(p[0])&&!SH.on[p[0]]); if(B.length){ for(const [n,L] of B){ SH.on[n]=true; L.forEach(i=>v.move(i,1)); const b=SH.box.querySelector(`[data-shp="${n}"]`); if(b) b.setAttribute('aria-pressed',true); } await new Promise(r=>setTimeout(r,1150)); } if(SH.v===v) v.launch(); }
// the attachments picked on a weapon's page. fit: {own: {o: class}, list: [[slot, name, [[class, name]]]]}. A pick stays while you look at other weapons it fits
const SH_PICK={}, shPicked=k=>{ const f=SH.fit, l=f&&f.list.find(q=>q[0]===k), c=SH_PICK[k]; return l&&c!=null&&(c===''||l[2].some(q=>q[0]===c))?c:(f&&f.own||{})[k]||''; };
async function shAttach(v){ const f=SH.fit, i=SH.info[SH.c]; if(!f||!i||i.hand!==1) return; const G=await shGear(), W=G&&G.weapons[i.ship]; if(!W) return; const [w]=await shLoad([{slot:'w',c:SH.tag,own:f.own,att:f.list.map(q=>[q[0],shPicked(q[0])])}]); if(!w||SH.v!==v) return; const a=shFit(W,w,G); await v.attach(a.on,a.hide); }
const shHold=()=>{ const k=localStorage.getItem('csr3dHold')??'p'; return SH.carry&&SH.carry().some(w=>w.slot===k)?k:''; };
async function shLoad(A){ const m=async c=>{ const i=await shInfo(c); return i&&i.ship?i.ship:null; }, R=[]; for(const w of A){ const model=await m(w.c); if(!model) continue; const att=[]; for(const [slot,c] of w.att||[]){ const k=c&&await m(c); if(k) att.push({slot,model:k,skin:c}); } R.push({slot:w.slot,model,skin:w.c,own:w.own,att}); } return R; }
async function shStart(auto){
  const run=SH.run, c=SH.c, i=SH.info[c], tag=SH.tag, cv=document.createElement('canvas'); cv.className='sh-cv'; cv.setAttribute('aria-label','3D View'); SH.cv=cv; SH.box.append(cv); SH.pct=0; SH.err=''; shBar();
  try{ const V=await shCode(); if(run!==SH.run) return; const v=SH.v=new V(cv,shGet,i.game); v.plain=localStorage.getItem('csr3dPlain')==='1'; if(shHas(i)) v.scene(shScene(localStorage.getItem('csr3dScene'))); v.onmove=()=>{ if(SH.move) SH.move(v); }; v.onlost=()=>{ if(SH.v===v){ const b=SH.box; shEnd(); if(b) b.classList.remove("sh-on"); } };
    const pr=p=>{ if(run===SH.run){ SH.pct=p; shPct(); } }, O=i.armor?await shDress(v,pr):await v.load(i.ship,tag,pr,i.hand); if(run!==SH.run||!O) return; const rest=shRest(O.J.clips,i.rest,SH.only); for(const k in rest) O.pose[k]=1; v.pose(O); SH.parts=shParts(O.J.clips,rest); SH.on={}; SH.parts.forEach(p=>{ SH.on[p[0]]=p[2]; });
    if(i.armor){ if(SH.tag!==tag) await shDress(v); }else{ if(SH.fit&&i.hand===1) await shAttach(v); else{ await v.guns(SH.guns||{}); if(!i.hand) await shRacks(v,i.ship,SH.guns).catch(()=>{}); } if(SH.tag!==tag) await v.paint(SH.tag); } SH.lit={}; SH.lights=i.hand||i.armor?[]:shLights(i.lamps,v.glows()); if(SH.lights.length) v.setLamps(i.lamps); if(!i.armor&&i.hand!==1){ const A=await shArms(); if(A) v.arm(A); } if(run!==SH.run) return; v.fit(); SH.pct=-1; v.frame(0); v.wake(); SH.box.classList.add('sh-on'); cv.classList.add('in'); shHand(cv,v); SH.arms=SH.only; shBar(); shWatch(run,auto&&!localStorage.getItem('csr3dSlow')); SH.timer=setInterval(()=>{ if(!cv.isConnected){ if(SH.gone) shEnd(); SH.gone=true; }else SH.gone=false; },1000);
  }catch(e){ if(run!==SH.run) return; if(e.message==='no WebGL2') SH.ok=false; const box=SH.box; if(SH.v) SH.v.close(); cv.remove(); Object.assign(SH,{v:null,cv:null,pct:-1,err:e.message==='no WebGL2'?'':'3D model could not be loaded.'}); if(box) box.classList.remove('sh-on'); shBar(); }
}
function shHand(cv,v){ let p=null; let how='turn'; cv.oncontextmenu=e=>e.preventDefault(); cv.onpointerdown=e=>{ if(p||e.button>2) return; if(e.button===1) e.preventDefault(); how=shDrag(e,SH.pan); p=[e.clientX,e.clientY,0,0]; v.spin=null; cv.setPointerCapture(e.pointerId); }; cv.onpointermove=e=>{ if(!p) return; if(how==='pan'){ v.pan(e.clientX-p[0],e.clientY-p[1]); p=[e.clientX,e.clientY,0,0]; return; } const x=(e.clientX-p[0])*.006, y=(e.clientY-p[1])*.005; p=[e.clientX,e.clientY,x,y]; v.turn(x,y); v.wake(); }; cv.onpointerup=cv.onpointercancel=()=>{ if(p&&Math.abs(p[2])+Math.abs(p[3])>.012){ v.spin={x:p[2],y:p[3]}; v.wake(); } p=null; };
  cv.onwheel=e=>{ e.preventDefault(); v.v.zoom=shZoom(v.v.zoom,Math.exp(-e.deltaY*.0012)); v.still=0; v.wake(); }; cv.ondblclick=()=>{ v.v={...v.home}; v.wake(); };
  cv.tabIndex=0; cv.onkeydown=e=>{ const k={ArrowLeft:[-.12,0],ArrowRight:[.12,0],ArrowUp:[0,-.1],ArrowDown:[0,.1]}[e.key]; if(k){ e.preventDefault(); if(e.shiftKey) v.pan(-k[0]*250,-k[1]*250); else v.turn(k[0],k[1]); v.wake(); }else if(e.key==='+'||e.key==='-') shCam(e.key==='+'?'in':'out'); }; new ResizeObserver(()=>v.wake()).observe(cv); }
// the camera buttons
function shCam(k){ const v=SH.v; if(!v||SH.pct>=0) return; if(k==='pan'){ SH.pan=!SH.pan; shPans(); return; } if(k==='big'){ shBig(!SH.big); return; } v.spin=null; if(k==='in'||k==='out') v.v.zoom=shZoom(v.v.zoom,k==='in'?1.25:.8); else if(k==='reset') v.v={...v.home}; else{ const q=SH_VIEWS.find(x=>x[0]===k); if(!q) return; v.v={...v.home,yaw:q[2],pitch:q[3]}; } v.still=0; v.wake(); }
const shPans=()=>{ if(!SH.box) return; SH.box.classList.toggle('sh-pan',!!SH.pan); const b=SH.box.querySelector('[data-shc="pan"]'); if(b) b.setAttribute('aria-pressed',!!SH.pan); };
// the view over the whole window. A loadout takes its parts along
function shBig(on){ SH.big=on; document.querySelectorAll('.sh-big').forEach(e=>e.classList.remove('sh-big')); if(on&&SH.box) (SH.box.closest('.hg-s')||SH.box).classList.add('sh-big'); const b=SH.box&&SH.box.querySelector('[data-shc="big"]'); if(b) b.setAttribute('aria-pressed',!!on); if(SH.v) SH.v.wake(); }
const SH_ICONS={in:'<path d="M8 3v10M3 8h10"/>',out:'<path d="M3 8h10"/>',pan:'<path d="M8 1.5v13M1.5 8h13M6 3.5l2-2 2 2M6 12.5l2 2 2-2M3.5 6l-2 2 2 2M12.5 6l2 2-2 2"/>',reset:'<path d="M3 8a5 5 0 1 0 1.6-3.7M3 2.5v3h3"/>',big:'<path d="M2 6V2h4M10 2h4v4M14 10v4h-4M6 14H2v-4"/>'};
const shCams=()=>`<div class="sh-c" role="group" aria-label="Camera">${[['in','Zoom In'],['out','Zoom Out'],['pan','Move'],['reset','Reset Camera'],['big','Full Window']].map(([k,n])=>`<button type="button" class="s-btn s" data-shc="${k}" title="${n}" aria-label="${n}" ${k==='pan'||k==='big'?`aria-pressed="${!!SH[k]}"`:''}><svg viewBox="0 0 16 16" aria-hidden="true">${SH_ICONS[k]}</svg></button>`).join('')}<span class="selwrap"><select aria-label="View From" id="shFrom"><option value="">View</option>${SH_VIEWS.map(([k,n])=>`<option value="${k}">${n}</option>`).join('')}</select></span></div>`;
// scenes are for ships on their own page, a loadout keeps the studio
const shHas=i=>!i.hand&&!i.armor&&!SH.only;
const shPct=()=>{ const e=SH.box&&SH.box.querySelector('.sh-p'); if(e) e.textContent=SH.pct>0?`Loading ${Math.round(SH.pct*100)} %`:'Loading'; };
async function shTag(t){ SH.tag=t; if(SH.v&&SH.v.obj.length) try{ await SH.v.paint(t); }catch(e){ SH.err=SH.skins?'Skin could not be loaded.':'Paint could not be loaded.'; shBar(); } }
// the moving parts in a row of their own, Fire and Launch apart from them
const shParts2=i=>{ const L=(i.armor&&!SH.whole?`<button type="button" class="s-btn s" id="shSet" aria-pressed="${shSet()}">Full Set</button>`:'')+SH.parts.map(([n])=>`<button type="button" class="s-btn s" data-shp="${n}" aria-pressed="${!!SH.on[n]}">${n}</button>`).join(''); return L?`<div class="sh-m" role="group" aria-label="Moving Parts">${L}</div>`:''; };
const shShoot=()=>{ const L=(SH.v.armed()?'<button type="button" class="s-btn s" id="shFire" aria-pressed="false">Fire</button>':'')+(SH.v.loaded()?'<button type="button" class="s-btn s" id="shLaunch" aria-pressed="false">Launch</button>':''); return L?`<div class="sh-f" role="group" aria-label="Weapons">${L}</div>`:''; };
function shBar(){ const box=SH.box; if(!box) return; box.querySelectorAll('.sh-t,.sh-b,.sh-l').forEach(e=>e.remove()); const i=SH.info[SH.c]; if(!i||!i.ship||!SH.ok) return; const live=SH.v&&SH.pct<0; box.classList.toggle('sh-sc',!!live&&shHas(i)&&shScene(localStorage.getItem('csr3dScene'))!=='studio');
  box.insertAdjacentHTML('beforeend',`<div class="sh-t">${live?shCams():''}${SH.err?`<small role="alert">${SH.err}</small>`:''}${SH.pct>=0?'<small class="sh-p" role="status">Loading</small>':''}${SH.only?"":`<div class="s-seg s" role="group" aria-label="View"><button type="button" data-shv="pic" class="${SH.cv?'':'on'}">Picture</button><button type="button" data-shv="3d" class="${SH.cv?'on':''}">3D</button></div>`}</div>`+
    (live&&SH.lights&&SH.lights.length&&!SH.only?`<div class="sh-l" role="group" aria-label="Lights">${SH.lights.map(([k,n])=>`<button type="button" class="s-btn s" data-shl="${k}" aria-pressed="${!!SH.lit[k]}">${n}</button>`).join('')}</div>`:'')+
    (live?`<div class="sh-b">${(SH.skins||i.paints).length>1&&!SH.own?`<span class="selwrap"><select aria-label="${SH.skins?'Skin':'Paint'}" id="shPaint">${(SH.skins?shSkins(SH.skins,SH.tag):shPaints(i.paints,SH.name)).map(([t,n])=>`<option value="${attrEsc(t)}" ${t===SH.tag?'selected':''}>${esc(n)}</option>`).join('')}</select></span>`:''}${shHas(i)?`<span class="selwrap"><select aria-label="Scene" id="shScene">${SH_SCENES.map(([k,n])=>`<option value="${k}" ${k===shScene(localStorage.getItem('csr3dScene'))?'selected':''}>${n}</option>`).join('')}</select></span>`:''}${i.armor?`<span class="selwrap"><select aria-label="Body" id="shBody">${[['m','Male'],['f','Female']].map(([k,n])=>`<option value="${k}" ${k===shBody()?'selected':''}>${n}</option>`).join('')}</select></span>`:''}${i.armor&&SH.carry&&SH.carry().length?`<span class="selwrap"><select aria-label="In the Hands" id="shHold">${[['','Empty Hands'],...SH.carry().map(w=>[w.slot,w.n])].map(([k,n])=>`<option value="${k}" ${k===shHold()?'selected':''}>${n}</option>`).join('')}</select></span>`:''}${SH.fit&&i.hand===1?SH.fit.list.map(([k,n,A])=>`<span class="selwrap"><select aria-label="${n}" data-shfit="${k}">${[['','No '+n],...A].map(([c,m])=>`<option value="${attrEsc(c)}" ${c===shPicked(k)?'selected':''}>${esc(m)}</option>`).join('')}</select></span>`).join(''):''}${shParts2(i)}${shShoot()}</div>`:''));
  if(live){ shPans(); if(SH.big) shBig(true); const f=box.querySelector('#shFrom'); f.onchange=()=>{ shCam(f.value); f.value=''; }; }
  shTrigger(box.querySelector('#shFire')); const m=box.querySelector('#shLaunch'), lv=SH.v; if(m){ let t=0; shTrigger(m,x=>{ clearInterval(t); if(x){ shLaunch(lv); t=setInterval(()=>{ if(SH.v===lv&&m.isConnected) lv.launch(); else clearInterval(t); },700); } else setTimeout(()=>{ if(!lv.trig) lv.tgt=null; },60); }); }
  const z=box.querySelector('#shScene'); if(z) z.onchange=()=>{ localStorage.setItem('csr3dScene',z.value); if(SH.v) SH.v.scene(z.value); shBar(); };
  const again=()=>{ if(SH.v) shDress(SH.v).catch(()=>{ SH.err='3D model could not be loaded.'; shBar(); }); }, y=box.querySelector('#shBody'), w=box.querySelector('#shSet'), q=box.querySelector('#shHold'); if(q) q.onchange=()=>{ localStorage.setItem('csr3dHold',q.value); again(); }; if(y) y.onchange=()=>{ localStorage.setItem('csr3dBody',y.value); again(); };
  if(w) w.onclick=()=>{ localStorage.setItem('csr3dSet',shSet()?'0':'1'); w.setAttribute('aria-pressed',shSet()); again(); };
  box.querySelectorAll('[data-shfit]').forEach(e=>{ e.onchange=()=>{ SH_PICK[e.dataset.shfit]=e.value; shAttach(SH.v).catch(()=>{ SH.err='Attachment could not be loaded.'; shBar(); }); }; });
  const s=box.querySelector('#shPaint'); if(s) s.onchange=()=>{ if(!SH.skins) shTag(s.value); if(SH.change) SH.change(s.value); }; shPct(); }
// Fire: held down with the mouse, a finger or a key. Drawn away from the button over the ship, the turrets follow
function shTrigger(b,act){ if(!b) return; let held=false; const v=SH.v, on=x=>{ if(SH.v!==v||x===held) return; held=x; if(act) act(x); else v.fire(x); b.setAttribute('aria-pressed',x); };
  b.onpointerdown=e=>{ if(e.button) return; b.setPointerCapture(e.pointerId); on(true); }; b.onpointermove=e=>{ if(!held||!b.hasPointerCapture(e.pointerId)) return; const r=b.getBoundingClientRect(); if(v.tgt||e.clientX<r.left-8||e.clientX>r.right+8||e.clientY<r.top-8||e.clientY>r.bottom+8) v.aim(e.clientX,e.clientY); };
  b.onpointerup=b.onpointercancel=b.onlostpointercapture=()=>on(false); b.onblur=()=>on(false); b.oncontextmenu=e=>e.preventDefault();
  b.onkeydown=e=>{ if(e.key===' '||e.key==='Enter'){ e.preventDefault(); if(!e.repeat) on(true); } }; b.onkeyup=e=>{ if(e.key===' '||e.key==='Enter'){ e.preventDefault(); on(false); } }; b.onclick=e=>{ if(!e.detail){ on(true); on(false); } }; }
document.addEventListener('click',e=>{ let b; if(b=e.target.closest('[data-shv]')){ const on=b.dataset.shv==='3d'; if(!SH.wait) localStorage.setItem('csr3d',on?'1':'0'); if(on&&!SH.cv) shStart(); else if(!on&&SH.cv) shPicture();  }
  else if(b=e.target.closest('[data-shc]')) shCam(b.dataset.shc);
  else if(b=e.target.closest('[data-shl]')){ const k=b.dataset.shl, on=SH.lit[k]=!SH.lit[k]; b.setAttribute('aria-pressed',on); SH.v.light(k,on); }
  else if(b=e.target.closest('[data-shp]')){ const n=b.dataset.shp, p=SH.parts.find(q=>q[0]===n), on=SH.on[n]=!SH.on[n]; b.setAttribute('aria-pressed',on); p[1].forEach(i=>SH.v.move(i,on?1:0)); } });
document.addEventListener('keydown',e=>{ if(e.key==='Escape'&&SH.big){ e.preventDefault(); e.stopPropagation(); shBig(false); } },true);
"""


def script():
    return SHOW_MODEL_JS + SHOW_JS
