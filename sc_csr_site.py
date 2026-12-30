"""The site page: one place of Nyx I with its plan from above, turrets, spawns and what is inside. Opened from Places.
Data: /api/site (sc_sites.py). The plan is put together from slices through the game's own models, pictures of kind
"slice" from the packs: every tile from above and every floor once. Marks are drawn over it in metres."""

SITE_CSS = r"""
/* ==== site page ==== */
.s-site{height:100vh;min-height:46rem}.s-siteg{display:grid;grid-template-columns:minmax(0,1fr) 24rem;gap:.9rem;flex:1;min-height:0}.s-siteg>.s-col{min-height:0}
.s-site .s-side{overflow:hidden auto;padding-right:.2rem}.s-site .s-side>.s-sec{flex:none}
.s-sitev{position:relative;flex:1;min-height:20rem;overflow:hidden;border-radius:.3rem;background:#0d1013;touch-action:none;cursor:grab;outline-offset:-2px}.s-sitev:active{cursor:grabbing}
.s-sitev>#siI{position:absolute;left:50%;top:50%;transform-origin:0 0}.s-sitev svg{position:absolute;inset:0;width:100%;height:100%;display:block;overflow:visible}
.s-sitep .dim{opacity:.3}
.s-sitev .bu{fill:transparent;stroke:transparent;stroke-width:2;vector-effect:non-scaling-stroke;cursor:pointer}.s-sitev .bu:hover{fill:rgba(255,255,255,.1);stroke:#fff}.s-sitev text{pointer-events:none}
.s-siteo{position:absolute;left:.6rem;top:.6rem;display:flex;flex-direction:column;align-items:flex-start;gap:.5rem;cursor:default}.s-siteo .s-seg{background:rgba(13,16,19,.88)!important}.s-siteo .s-seg>*{color:#a9b4be!important}.s-siteo .s-seg>.on,.s-siteo .s-seg>:hover{color:#f6f8fa!important}.s-siteo select option{background:#15191d;color:#e6ebf0}.s-sitev .s-mapbtn .s-btn{background:rgba(13,16,19,.88);color:#e6ebf0;border-color:#46525d}.s-siteo .v{flex-direction:column}.s-siteo .v>*{min-width:2.4rem;justify-content:center}
.s-sitev .k{transform:scale(var(--k,1))}.s-sitev [data-sp]{cursor:pointer}.s-sitev text{font:600 13px var(--font,"Segoe UI",sans-serif);fill:#e6ebf0;text-anchor:middle;paint-order:stroke;stroke:#0d1013;stroke-width:4px;stroke-linejoin:round}
.s-sitev .tu{fill:#ff8a94}.s-sitev .tt{fill:#200808;stroke:none;font-weight:700;font-size:12px}.s-sitev .sp{fill:rgba(255,138,148,.14);stroke:#ff8a94;stroke-width:2.5}.s-sitev .calm .sp{fill:rgba(201,211,222,.14);stroke:#c9d3de}.s-sitev .on .sp{fill:#ffb84d;stroke:#ffb84d}
.s-sitev .la{fill:#78c8ff}.s-sitev .kd{fill:#ffb84d}.s-sitev .pd{fill:#5be69a}.s-sitev .rn{fill:#a9b4be;font-weight:500}.s-sitev .do{fill:#5be69a}.s-sitev .fd{fill:#ff8f4d}.s-sitev .fu{fill:none;stroke:#ffe27a;stroke-width:2}.s-sitev .kc{fill:#ffd68c}.s-sitev .kt{fill:#ffd68c}.s-sitev .te{fill:#6fb7ff}.s-sitev .sa{fill:#b99cff}.s-sitev .el{fill:#0d1013;stroke:#f6f8fa;stroke-width:2}
.s-sitev>.s-mapbtn{left:auto;top:.6rem;right:.6rem;transform:none}.s-sitef{display:flex;align-items:center;gap:.8rem;padding-top:.6rem;min-height:2.6rem;flex-wrap:wrap}.s-sitef .s-seg{flex:0 1 auto;flex-wrap:wrap;row-gap:.2rem;min-width:0;max-width:100%}.s-sitef .s-seg>button{gap:.45rem;padding:0 .8rem}.s-sitef .s-seg i{width:.7rem;height:.7rem;border-radius:.15rem;background:var(--c)}.s-sitef .s-seg i.o{border-radius:50%;background:none;box-shadow:inset 0 0 0 .16rem var(--c)}
.s-sitef p{margin:0;color:var(--lb);font-size:.94rem}.s-sitef p b{color:var(--tx)}
.s-sitek{display:grid;grid-template-columns:repeat(auto-fit,minmax(6.4rem,1fr));gap:.6rem;flex:none}.s-sitek div{padding:.5rem .8rem;border-radius:.35rem;background:var(--wellbg);box-shadow:var(--well)}.s-sitek b{display:block;font-size:1.5rem;line-height:1.2}.s-sitek span{color:var(--lb);font-size:.86rem}
.s-siter{width:100%;display:block;border-radius:.3rem;background:#0d1013}.s-siter circle.r{fill:none;stroke:#333a42}.s-siter text{fill:#98a2ad;font-size:12px;text-anchor:middle}.s-siter .tu{fill:#ff8a94}.s-siter .tt{fill:#200808;font-weight:700}.s-siter .wt{fill:#c9d3de}
.s-who{display:grid;grid-template-columns:6.4rem minmax(0,1fr) 3rem 4rem;gap:.6rem;align-items:center;min-height:1.65rem}.s-who small{color:var(--lb)}.s-siten{color:var(--lb);font-size:.86rem;margin:.5rem 0 0}
.s-site .s-tb td,.s-site .s-tb th{padding-left:.2rem;padding-right:.2rem}
@media(max-width:900px){.s-site{height:auto}.s-siteg{grid-template-columns:minmax(0,1fr)}.s-sitev{min-height:24rem}}
"""

SITE_JS = r"""
// ==== site page ====
// fl: the floor on screen [building, floor] or null for the whole site. Each of the two has its own switched off marks
const SITE={i:null,d:null,v:{z:1,x:0,y:0},fl:null,offs:[new Set(['a','k']),new Set()],get off(){ return this.offs[this.fl?1:0]; },sp:null,err:'',from:'places',busy:false};
const SITE_FL={Ground:['Ground Floor','G'],Second:['Second Floor','2'],Third:['Third Floor','3'],Fourth:['Fourth Floor','4'],Fifth:['Fifth Floor','5'],Main:['Main Floor','1']};
// a level of a station has its own name: its number or first word is its key
const siteFl=n=>SITE_FL[n]||[n,(n.match(/\d+$/)||[n.split(' ')[0]])[0]];
// who the spawn lists name: [word, armor]
const SITE_WHO={combatant_medium_rifle:['Rifle','Medium'],combatant_light_smg:['SMG','Light'],combatant_medium_shotgun:['Shotgun','Medium'],combatant_light_sniper:['Sniper Rifle','Light'],combatant_heavy_lmg:['LMG','Heavy'],combatant_clothing_pistol:['Pistol','None'],labworker:['Lab Worker',''],admin:['Office Staff',''],logistics:['Hauler',''],farming:['Farmer',''],mining:['Miner','']};
const siteWho=k=>SITE_WHO[k]||[k.replace(/^combatant_/,'').replace(/_/g,' ').replace(/\b\w/g,c=>c.toUpperCase()),''];
const SITE_IN=[['Getting In',[['chip','Keycard Doors'],['auto','Other Doors'],['vent','Vents to Cut Open'],['ladder','Ladders'],['elev','Elevators'],['cover','Cover Groups Outside']]],['Inside',[['safe','Safes With a Keypad'],['lock','Lockers'],['loot','Loot Stacks'],['term','Data Terminals'],['serv','Server Racks'],['drop','Drop-Off Lockers'],['bed','Medical Beds'],['board','Contract Boards']]],['Explosive',[['deto','Detatrine Containers'],['muni','Munitions Caches'],['gen','Generators'],['fuel','Fuel Tanks']]]];
// i: the place or null, from: the page the way back leads to
function siteSet(i,from){ if(SITE.i===i&&i!=null) return; Object.assign(SITE,{i,from:from||'places',d:null,v:{z:1,x:0,y:0},fl:null,sp:null,err:'',busy:false}); }
function siteOpen(i,from){ siteSet(null); siteSet(i,from); PL.i=i; if(section==='places') siteDraw(); else gotoSec('places'); }
function siteLoad(){ const i=SITE.i; if(SITE.busy||SITE.d||SITE.err) return; SITE.busy=true; fetch(`/api/site?i=${i}&rev=${PLC.rev}`).then(r=>r.ok?r.json():Promise.reject()).then(d=>{ if(SITE.i===i){ SITE.busy=false; SITE.d=d; siteDraw(); if(d.inn&&section==='places') siteFloor([0,d.in[0].m]); } }).catch(()=>{ if(SITE.i===i){ SITE.busy=false; SITE.err='The Plan Did Not Load'; siteDraw(); } }); }
function siteClose(){ const to=SITE.from; SITE.i=SITE.d=null; if(to!=='places'&&SECTIONS[to]) gotoSec(to); else secPlaces(); }
document.addEventListener('click',e=>{ const b=e.target.closest('[data-siteat]'), from=section; if(b) plcLoad(()=>siteOpen(+b.dataset.siteat,from)); });
// what to dress for: the place card's own rows
const siteAir=i=>[['Biome',PLC.m[i]?esc(PLC.e[PLC.m[i][0]]):''],['Temperature',wxHas(i)?`${wxN(wxT(PLC.w[i],sunHour(i)[0]))} \u00b0C, ${wxN(PLC.w[i][0]-PLC.w[i][1])} to ${wxN(PLC.w[i][0]+PLC.w[i][1])}`:''],['Possible Weather',wxKind(i)],...plAir(i)].filter(x=>x[1]);
// a freight elevator has a floor plan too, but it is no building
const siteHouses=d=>d.in.filter(b=>!b.name.startsWith('Freight Elevator'));
const siteSpawn=d=>d.hostile?'Enemy Spawn':'Spawn';
function siteDraw(){
  if(section!=='places') return; siteLoad(); const i=SITE.i, d=SITE.d, p=plcP(i), sub=[pType(i)[0],d&&d.faction,(pBody(i)||['In Space'])[0],PLC.g[p[7]],pArea(i)].filter(Boolean).join(', ');
  if(PL.map){ PL.map.end(); PL.map=null; }
  const head=`${pageHead({back:backLink(SECTIONS[SITE.from].title,'data-siteback'),h:esc(p[0]),small:esc(sub)})}`;
  if(!d){ $('#content').innerHTML=`<div class="s-page s-site">${head}<div class="s-empty" style="gap:1rem">${SITE.err?`${SITE.err}<button type="button" class="s-btn p" data-siteagain>Try Again</button>`:'Loading'}</div></div>`; return; }
  const n=a=>d[a].length, K=[[n('t'),'Defense Turrets'],[n('w'),'Watchtowers'],[n('l'),'Landing Pads'],[d.inn?(n('b')<2?0:n('b')):d.b.filter(b=>b[0]!=='Freight Elevator').length,d.inn?'Areas':'Buildings'],[d.inn?0:siteHouses(d).reduce((a,b)=>a+d.floors[b.t].length,0),'Floors'],[n('s'),d.hostile?'Enemy Spawns':'Spawns'],[n('k'),'Keycard Doors'],...(d.inn?[[d.in.reduce((a,b)=>a+d.floors[b.t].length,0),'Levels'],[n('e'),'Elevators']]:[])].filter(x=>x[0]);
  let keys=0; d.s.forEach(s=>{ keys+=s[4]; }); const Q=['Easy','Medium','Hard','Social'].filter(k=>d.q&&d.q[k]).map(k=>[k,d.q[k]]), tot=Q.map(([,w])=>Object.values(w).reduce((a,v)=>a+v,0)), span=L=>{ const a=Math.min(...L), b=Math.max(...L); return a===b?fmt(a):`${fmt(a)}\u2013${fmt(b)}`; };
  const W=[...new Set(Q.flatMap(([,w])=>Object.keys(w)))].map(k=>[k,Q.map(([,w])=>w[k]||0)]).sort((a,b)=>Math.max(...b[1])-Math.max(...a[1])), min=s=>Math.round(s/60), sizes=[...new Set(d.t.map(t=>t[0]))].sort((a,b)=>b-a);
  const side=[secBox(d.inn?'Place':'Site',d.key?'Made From the Game Files':PIC_CAP[p[PR.PIC]]||'',`${d.key||p[PR.PIC]?`<span class="s-slot" style="height:12.4rem">${d.key?picHtml('made',d.key,{s:960,now:1,sil:'place'}):pPic(i,{now:1,s:480})}</span>`:''}<p class="s-siten" ${d.key||p[PR.PIC]?'':'style="margin-top:0"'}>${esc(sub)}</p><div class="s-facts">${siteAir(i).map(([a,c])=>`<div><span>${a}</span><b>${c}</b></div>`).join('')}</div>`),
    !d.inn&&(n('t')||n('w'))?secBox('Approach',d.north==null?'':'North Up',siteRound(d)):'',
    !d.inn&&sizes.length?secBox('Defense Turrets','Two Guns Each, Energy',p2Table([['Size','3rem'],['',"2.6rem",1],['Damage','',1],['Reach','',1],['Health','',1]],sizes.map(s=>{ const g=d.guns[s]; return [`<b>S${s}</b>`,`\u00d7${d.t.filter(t=>t[0]===s).length}`,g?fmt(g[0]):'',g?`${(g[2]/1000).toFixed(1)} km`:'',g?fmt(g[3]):'']; }))+'<p class="s-siten">Damage of one shot. Reach is how far it flies.</p>'):'',
    !d.inn&&d.pads.length?secBox('Landing Pads','By Model Size',p2Table([['Free Area'],['',"2.6rem",1],['Largest Ship','',1]],d.pads.map(q=>[`<b>${q[0]} \u00d7 ${q[1]} m</b>`,`\u00d7${q[2]}`,esc(q[3])]))):'',
    !d.inn&&siteHouses(d).length?secBox('Buildings','',`<div class="s-facts">${Object.entries(siteHouses(d).reduce((o,b)=>{ const k=`${b.name.replace(/ \d+$/,'')}|${d.floors[b.t].length}`; o[k]=(o[k]||0)+1; return o; },{})).map(([k,c])=>{ const [w,f]=k.split('|'); return `<div><span class="s-cutoff">${esc(w)}${c>1?` \u00d7${c}`:''}</span><b>${plural(+f,'Floor')}</b></div>`; }).join('')}</div>`):'',
    W.length?secBox('Who Can Be There',`${span(tot)} on the Spawn Lists`,W.map(([k,v])=>{ const c=Math.max(...v); const w=siteWho(k); return `<div class="s-who"><span class="s-cutoff">${w[0]}</span>${scaleBar(c,Math.max(...W[0][1]))}<b class="s-r s-n">${span(v)}</b><small>${w[1]}</small></div>`; }).join('')+`<div class="s-facts">${Q.length>1?Q.map(([k],j)=>`<div><span>Mission Difficulty ${k}</span><b>${fmt(tot[j])}</b></div>`).join(''):''}${d.d2?`<div><span>Next Spawn After</span><b>${d.d2[0]===d.d2[1]?min(d.d2[0]):`${min(d.d2[0])}\u2013${min(d.d2[1])}`} min</b></div>`:''}</div><p class="s-siten">The most the lists allow, not a head count.${keys?` ${fmt(keys)} can carry a keycard.`:''}${W.some(x=>siteWho(x[0])[1])?' Armor at the right.':''}</p>`):'',
    ...(d.inn?[['Getting In',[['d','Doors'],['k','Keycard Doors'],['r','Fuse Doors'],['e','Elevators'],['a','Ladders']]],['Inside',[['m','Terminals'],['g','Safes'],['u','Fuses'],['v','Keycards and Compboards']]]].map(([t,L])=>{ const R=L.filter(x=>n(x[0])); return R.length?secBox(t,'',`<div class="s-facts">${R.map(([k,w])=>`<div><span>${w}</span><b>${fmt(n(k))}</b></div>`).join('')}</div>`):''; }):[]),
    ...SITE_IN.map(([t,L])=>{ const R=L.filter(x=>d.c[x[0]]); return R.length?secBox(t,'',`<div class="s-facts">${R.map(([k,w])=>`<div><span>${w}</span><b>${fmt(d.c[k])}</b></div>`).join('')}</div>`):''; })].join('');
  $('#content').innerHTML=`<div class="s-page s-site">${head}<div class="s-siteg"><div class="s-col"><div class="s-sitek">${K.map(([v,t])=>`<div><b>${fmt(v)}</b><span>${t}</span></div>`).join('')}</div>`+
    `<section class="s-sec" style="flex:1"><div class="s-hd"><h2>Site Plan</h2><span id="siH"></span></div><div class="s-bd"><div class="s-sitev" id="siV" tabindex="0" role="img" aria-label="Site Plan"><div id="siI"><svg class="s-sitep" id="siP" viewBox="${siteBox(d)}"></svg><svg id="siM"></svg></div><div class="s-siteo" id="siO"></div><div class="s-mapbtn"><button type="button" class="s-btn s" data-siz="0.625" aria-label="Zoom Out">\u2212</button><button type="button" class="s-btn s" data-siz="1.6" aria-label="Zoom In">+</button></div></div>`+
    `<div class="s-sitef"><div class="s-seg" role="group" aria-label="Show" id="siL"></div><p id="siT"></p></div></div></section></div><div class="s-col s-side">${side}</div></div></div>`;
  siteBar(); siteWire(); siteRe();
}
const siteBox=d=>`${-d.p[0]/2} ${-d.p[1]/2} ${d.p[0]} ${d.p[1]}`;
// the pictures of the pieces, each where it stands: big ones first, the small ones lie on them
const siteImg=(name,box,x,y,a)=>`<image href="${picSrc(name.startsWith('in-')?'inside':name.startsWith('o-')?'outpost':'slice',name,1)}" x="${box[0]}" y="${box[1]}" width="${box[2]}" height="${box[3]}" transform="translate(${x} ${-y}) rotate(${-a})"/>`;
const siteTiles=d=>d.x.filter(q=>d.tiles[q[0]]).map(q=>[d.tiles[q[0]],q]).sort((a,b)=>b[0][2]*b[0][3]-a[0][2]*a[0][3]).map(([b,q])=>siteImg(q[0],b,q[1],q[2],q[4])).join('');
// the height of the floor on screen over the site's zero, null for the whole site
const siteH=()=>{ const f=SITE.fl, b=f&&SITE.d.in[f[0]]; return f?b.h+SITE.d.floors[b.t][f[1]].z:null; };
// everything that changes with the floor: the drawing, the floor keys, the switches under it
function siteBar(){
  const d=SITE.d, f=SITE.fl, b=f&&d.in[f[0]], F=b&&d.floors[b.t], h=siteH(), n=k=>siteOn(d,k).length;
  $('#siP').innerHTML=`<g class="${f?'dim':''}">${siteTiles(d)}</g>`+(f?d.in.map(q=>{ const i=q===b?f[1]:d.floors[q.t].findIndex(g=>Math.abs(q.h+g.z-h)<1.6), g=d.floors[q.t][i]; return g?siteImg(`${q.t}-${i}`,g.p,q.x,q.y,q.a):''; }).join(''):'');
  $('#siH').textContent=f?`${b.name}, ${siteFl(F[f[1]].n)[0]}`:`${fmt(Math.round(d.p[0]))} \u00d7 ${fmt(Math.round(d.p[1]))} m`;
  $('#siO').innerHTML=d.in.length?`<div class="s-seg"><button type="button" data-sif="" class="${f?'':'on'}">Whole Site</button><select data-sib aria-label="${d.inn?'Area':'Building'}" class="${f?'on':''}">${f?'':'<option value="">Go Inside</option>'}${d.in.map((q,i)=>`<option value="${i}" ${f&&f[0]===i?'selected':''}>${esc(q.name)}</option>`).join('')}</select></div>`+(f&&F.length>1?`<div class="s-seg v" role="group" aria-label="Floor">${F.map((g,i)=>`<button type="button" data-sif="${i}" class="${i===f[1]?'on':''}" aria-label="${siteFl(g.n)[0]}" title="${siteFl(g.n)[0]}">${siteFl(g.n)[1]}</button>`).reverse().join('')}</div>`:''):'';
  const es=d.hostile?'#ff8a94':'#c9d3de', L=[['t','Turrets','#ff8a94',''],['s',d.hostile?'Enemy Spawns':'Spawns',es,'o'],['l','Landing Pads','#5be69a',''],['a','Ladders','#78c8ff',''],['k','Keycard Doors','#ffb84d',''],...(f?[['d','Doors','#5be69a',''],['m','Terminals','#6fb7ff',''],['g','Safes','#b99cff',''],['e','Elevators','#f6f8fa',''],['r','Fuse Doors','#ff8f4d',''],['u','Fuses','#ffe27a','o'],['v','Keycards and Compboards','#ffd68c','']]:[]),[f?'n':'b','Names','#e6ebf0','']].filter(x=>n(x[0]));
  $('#siL').innerHTML=L.map(([k,t,c,o])=>`<button type="button" data-sil="${k}" class="${SITE.off.has(k)?'':'on'}" aria-pressed="${!SITE.off.has(k)}"><i class="${o}" style="--c:${c}"></i>${t}</button>`).join(''); $('#siL').style.display=L.length?'':'none';
}
// the marks of one kind on the floor on screen, with their number in the full list. The height stands last but for spawns
const SITE_HI={t:3,s:2,k:2,d:2,a:2,m:2,g:2,e:2,n:3,r:2,u:2,v:3};
function siteOn(d,k){ const h=siteH(), L=(d[k]||[]).map((q,i)=>[q,i]); if(h==null) return L; if(k==='l'||k==='b') return [];
  if(d.inn){ const b=d.in[SITE.fl[0]], g=d.floors[b.t][SITE.fl[1]], z=SITE_HI[k], x=z-2; return L.filter(([q])=>q[z]>g.z-1&&q[z]<g.hi+1.5&&Math.abs(q[x]-b.mid[0])<=b.w/2+1&&Math.abs(q[x+1]-b.mid[1])<=b.l/2+1); }
  const up=k==='n'?[-.2,3.6]:[-1.3,3.2]; return L.filter(([q])=>q[SITE_HI[k]]>h+up[0]&&q[SITE_HI[k]]<h+up[1]); }
// f: [building, floor], null for the whole site. Another building comes into view, another floor of it leaves the view alone
function siteFloor(f){
  const d=SITE.d, was=SITE.fl; SITE.fl=f; SITE.sp=null; siteBar(); siteRe();
  if(!f) SITE.v={z:1,x:0,y:0}; else if(!was||was[0]!==f[0]){ const v=$('#siV'), b=d.in[f[0]], w=v.clientWidth, h=v.clientHeight, k=Math.min(w/d.p[0],h/d.p[1]), z=Math.max(1,Math.min(12,.9*Math.min(w/(b.size[0]*k),h/(b.size[1]*k)))); SITE.v={z,x:-b.mid[0]*k*z,y:b.mid[1]*k*z}; }
  siteFit();
}
// the marks over the plan, in metres. A mark keeps its size while the plan grows
function siteMarks(d){
  const at=(x,y,s,a='')=>`<g transform="translate(${x} ${-y})" ${a}><g class="k">${s}</g></g>`, g=(k,s)=>SITE.off.has(k)?'':`<g>${s}</g>`;
  const L=(k,f)=>g(k,siteOn(d,k).map(([q,i])=>f(q,i)).join('')), sq='x="-5" y="-5" width="10" height="10"';
  return `<svg id="siM" viewBox="${siteBox(d)}" class="${d.hostile?'':'calm'}">`+(SITE.fl?'':d.in.map((b,i)=>`<rect class="bu" data-in="${i}" transform="translate(${b.mid[0]} ${-b.mid[1]}) rotate(${-b.a%90})" x="${-b.w/2}" y="${-b.l/2}" width="${b.w}" height="${b.l}" rx=".6"><title>${esc(b.name)}</title></rect>`).join(''))+
    L('l',([x,y,s])=>at(x,y,`<text class="pd">Landing Pad${s?`, ${s} m`:''}</text>`))+L('a',([x,y])=>at(x,y,'<rect class="la" x="-4" y="-4" width="8" height="8"/>'))+L('k',([x,y])=>at(x,y,`<rect class="kd" ${sq} rx="2"/>`))+
    (SITE.fl?L('d',([x,y])=>at(x,y,'<circle class="do" r="4.5"/>'))+L('m',([x,y])=>at(x,y,'<path class="te" d="M0-7L7 5H-7z"/>'))+L('g',([x,y])=>at(x,y,'<path class="sa" d="M0-7L7 0 0 7-7 0z"/>'))+L('e',([x,y])=>at(x,y,'<path class="el" d="M-8-8H8V8H-8zM-4-1L0-5 4-1M-4 1.5L0 5.5 4 1.5"/>')):'')+
    (SITE.fl?L('r',([x,y])=>at(x,y,`<rect class="fd" ${sq} rx="2"/>`))+L('u',([x,y])=>at(x,y,'<circle class="fu" r="3.5"/>')):'')+
    L('s',([x,y],i)=>at(x,y,`<circle r="14" fill="transparent"/><circle class="sp" r="7"/>`,`data-sp="${i}" class="${SITE.sp===i?'on':''}"`))+L('t',([s,x,y])=>at(x,y,`<rect class="tu" x="-14" y="-11" width="28" height="22" rx="3"/><text class="tt" y="4.5">${s?'S'+s:'T'}</text>`))+
    (SITE.fl?L('v',([t,x,y])=>at(x,y,`<path class="kc" d="M-6-4H6V4H-6z"/><text class="kt" y="17">${esc(t)}</text>`,`data-kx="${x}" data-ky="${-y}"`))+L('n',([t,x,y])=>at(x,y,`<text class="rn"${/Elevator$|Exit$|Entrance$|^Card Door|^Vault Door/.test(t)?' y="22"':''}>${esc(t)}</text>`,`class="nm" data-x="${x}" data-y="${-y}"`)):L('b',([t,x,y])=>at(x,y,`<text>${esc(t)}</text>`,`class="nm" data-x="${x}" data-y="${-y}"`)))+'</svg>';
}
// turrets and watchtowers around the site, north up, with the plan small in the middle
function siteRound(d){
  const a=(90-(d.north??90))*Math.PI/180, r=(x,y)=>[x*Math.cos(a)-y*Math.sin(a),-(x*Math.sin(a)+y*Math.cos(a))], P=d.t.map(t=>[...r(t[1],t[2]),t[0]]), Q=d.w.map(t=>r(...t)), far=Math.max(100,...P.concat(Q).map(q=>Math.hypot(q[0],q[1]))), st=[50,100,250,500,1000].find(s=>s*2.4>=far)||2000, R=Math.max(far*1.1,st), k=150/R;
  let s=`<svg class="s-siter" viewBox="-160 -160 320 320" role="img" aria-label="Turrets and Watchtowers Around the Site"><g transform="scale(${k}) rotate(${-a*180/Math.PI})" opacity=".85"><g class="s-sitep">${siteTiles(d)}</g></g>`;
  for(let q=st;q<=R*1.02;q+=st) s+=`<circle class="r" r="${q*k}"/><text y="${-q*k-3}">${fmt(q)} m</text>`;
  return s+Q.map(q=>`<circle class="wt" cx="${q[0]*k}" cy="${q[1]*k}" r="4"/>`).join('')+P.map(q=>`<rect class="tu" x="${q[0]*k-10}" y="${q[1]*k-8}" width="20" height="16" rx="2"/><text class="tt" x="${q[0]*k}" y="${q[1]*k+4}">S${q[2]}</text>`).join('')+'</svg>'+(Q.length?'<p class="s-siten">Dots are watchtowers.</p>':'');
}
function siteTell(){ const e=$('#siT'), d=SITE.d; if(!e||!d) return; const s=d.s[SITE.sp]; if(!s){ e.textContent=d.s.some(x=>Object.keys(x[3]).length)&&!SITE.off.has('s')&&siteOn(d,'s').length?`Click ${d.hostile?'an':'a'} ${siteSpawn(d)} to see who can come out.`:''; return; } const L=Object.entries(s[3]); e.innerHTML=`<b>${siteSpawn(d)}</b> `+(L.length?L.map(([k,c])=>{ const w=siteWho(k); return `${c} ${w[0]}${w[1]?`, ${w[1]==='None'?'No':w[1]} Armor`:''}`; }).join(' \u00b7 ')+(s[4]?` \u00b7 ${s[4]} With a Keycard`:''):'No list in the files.'); }
function siteFit(){
  const v=$('#siV'), b=$('#siI'), d=SITE.d; if(!v||!b||!d) return; const w=v.clientWidth, h=v.clientHeight, [sx,sy]=d.p, k=Math.min(w/sx,h/sy), V=SITE.v, X=Math.max(0,sx*k*V.z/2-w*.3), Y=Math.max(0,sy*k*V.z/2-h*.3); V.x=Math.max(-X,Math.min(X,V.x)); V.y=Math.max(-Y,Math.min(Y,V.y));
  b.style.width=sx*k+'px'; b.style.height=sy*k+'px'; b.style.transform=`translate(${V.x}px,${V.y}px) scale(${V.z}) translate(-50%,-50%)`; const m=Math.min(1.15,.72+V.z*.14); b.style.setProperty('--k',m/(k*V.z)); siteNames(k*V.z/m);
}
// a name that would lie on another one is left out until there is room, short names stay first. k: pixels a metre
function siteNames(k,again){
  const M=$('#siM'); if(!M||!again&&M._k&&Math.abs(k/M._k-1)<.02) return; M._k=k; const on=[...M.querySelectorAll('[data-kx]')].map(g=>({x:+g.dataset.kx*k,y:+g.dataset.ky*k+12,w:g.textContent.length*3.7+3}));
  [...M.querySelectorAll('.nm')].map(g=>({g,x:+g.dataset.x*k,y:+g.dataset.y*k,w:g.textContent.length*3.7+3})).sort((a,b)=>a.w-b.w).forEach(n=>{ const hit=on.some(o=>Math.abs(o.x-n.x)<o.w+n.w&&Math.abs(o.y-n.y)<17); n.g.style.display=hit?'none':''; if(!hit) on.push(n); });
}
function siteZoom(f,x=0,y=0){ const V=SITE.v, z=Math.max(1,Math.min(12,V.z*f)), q=z/V.z; V.x=x-(x-V.x)*q; V.y=y-(y-V.y)*q; V.z=z; siteFit(); }
function siteWire(){
  const v=$('#siV'); let dr=null; new ResizeObserver((q,o)=>{ if(!v.isConnected) o.disconnect(); else siteFit(); }).observe(v); siteFit();
  v.onwheel=e=>{ e.preventDefault(); const r=v.getBoundingClientRect(); siteZoom(e.deltaY<0?1.25:.8,e.clientX-r.left-r.width/2,e.clientY-r.top-r.height/2); };
  v.onpointerdown=e=>{ if(e.button||e.target.closest('.s-siteo,.s-mapbtn')) return; dr=[e.clientX,e.clientY,0,e.target.closest('[data-sp]'),e.target.closest('[data-in]')]; v.setPointerCapture(e.pointerId); };
  v.onpointermove=e=>{ if(!dr) return; const x=e.clientX-dr[0], y=e.clientY-dr[1]; dr[2]+=Math.hypot(x,y); dr[0]=e.clientX; dr[1]=e.clientY; SITE.v.x+=x; SITE.v.y+=y; siteFit(); };
  v.onpointerup=v.onpointercancel=e=>{ if(dr&&e.type==='pointerup'&&dr[2]<5){ if(dr[4]){ const i=+dr[4].dataset.in; dr=null; siteFloor([i,SITE.d.in[i].m||0]); return; } const n=dr[3]?+dr[3].dataset.sp:null; SITE.sp=n===SITE.sp?null:n; siteRe(); } dr=null; };
  v.onkeydown=e=>{ const k={ArrowLeft:[60,0],ArrowRight:[-60,0],ArrowUp:[0,60],ArrowDown:[0,-60]}[e.key]; if(k){ SITE.v.x+=k[0]; SITE.v.y+=k[1]; siteFit(); } else if(e.key==='+'||e.key==='=') siteZoom(1.6); else if(e.key==='-') siteZoom(1/1.6); else return; e.preventDefault(); };
}
function siteRe(){ const s=$('#siM'); if(s){ const k=s._k; s.outerHTML=siteMarks(SITE.d); if(k) siteNames(k,1); } siteTell(); }
document.addEventListener('click',e=>{
  if(section!=='places'||!PLC) return; const t=k=>e.target.closest(`[data-${k}]`); let b;
  if(SITE.i==null){ if(t('site')) siteOpen(PL.i); return; }
  if(t('siteagain')){ SITE.err=''; siteDraw(); } else if(t('siteback')) siteClose(); else if(b=t('siz')) siteZoom(+b.dataset.siz);
  else if(b=t('sif')) siteFloor(b.dataset.sif===''?null:[SITE.fl[0],+b.dataset.sif]);
  else if(b=t('sil')){ const k=b.dataset.sil, on=SITE.off.has(k); on?SITE.off.delete(k):SITE.off.add(k); if(k==='s') SITE.sp=null; b.classList.toggle('on',on); b.setAttribute('aria-pressed',on); siteRe(); }
});
document.addEventListener('change',e=>{ const b=e.target.closest('[data-sib]'); if(b&&SITE.d&&b.value!=='') siteFloor([+b.value,SITE.d.in[+b.value].m||0]); });
document.addEventListener('keydown',e=>{ if(e.key==='Escape'&&section==='places'&&SITE.i!=null) SITE.fl?siteFloor(null):siteClose(); });
"""
