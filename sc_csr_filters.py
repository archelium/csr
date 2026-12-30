"""The filters above a list of ships, parts or gear: the same ones in the Catalog and in Loadouts.

FILTERS_MODEL_JS is plain and tested with node: what a kind can be filtered by (flGroups), what a row says to it (flRead), what is left
(flPass) and the choices with their numbers (flOptions). The words come from sc_facets.json, see itFacet. A row the files say nothing
about has no word there and goes when that filter is set.

A list calls flShow(box, place, kind, rows, draw): it draws the filters into box and gives back the rows that are left. What is chosen is
kept per place in FL.s. How it looks is in flHtml and FILTERS_CSS alone: every choice a button as long as that takes FL_ROWS rows at
most, else every group a menu. That is measured in the box itself (flFit), again when its width changes."""

FILTERS_CSS = r"""
.fl{display:flex;flex-wrap:wrap;gap:.45rem 1.1rem;align-items:center;padding:0 0 .7rem;flex:none}.fl-g{display:flex;gap:.3rem;align-items:center;flex-wrap:wrap;position:relative}.fl-g>span{color:var(--lb);font-size:.84rem;margin-right:.2rem}
.fl-b{all:unset;box-sizing:border-box;cursor:pointer;display:inline-flex;gap:.4rem;align-items:center;height:1.65rem;padding:0 .6rem;border:1px solid var(--l1);border-radius:.25rem;font-size:.86rem;white-space:nowrap;color:var(--tx)}.fl-b small{color:var(--dm);font-size:.78rem;font-variant-numeric:tabular-nums}.fl-b:hover:not([disabled]){background:var(--hover-tint)}.fl-b.on{border-color:var(--accent-hi);background:var(--selt);box-shadow:0 0 .7rem var(--accent-dim)}.fl-b.on small{color:var(--accent-text)}.fl-b[disabled],.fl-p button[disabled]{opacity:.4;cursor:default}
.fl-b:focus-visible,.fl-r:focus-visible,.fl-p button:focus-visible{outline:2px solid var(--tx);outline-offset:1px}.fl-m i{width:.4rem;height:.4rem;border:solid var(--lb);border-width:0 1.5px 1.5px 0;transform:rotate(45deg) translateY(-.12rem);margin-left:.1rem}.fl-m b{font-weight:var(--w-strong)}.fl-m b+i{margin-left:.2rem}.fl-m .t{color:var(--lb)}
.fl-e{margin-left:auto;display:flex;gap:.9rem;align-items:center;color:var(--lb);font-size:.86rem;font-variant-numeric:tabular-nums}.fl-r{all:unset;cursor:pointer;color:var(--accent-text)}.fl-r:hover{text-decoration:underline}
.fl-p{position:absolute;left:0;top:calc(100% + .3rem);z-index:30;box-sizing:border-box;min-width:13rem;max-width:92vw;max-height:min(26rem,60vh);overflow:auto;scrollbar-width:thin;padding:.35rem;background:var(--menu-bg);border-radius:.35rem;box-shadow:var(--menu-shadow)}.fl-p.w{display:grid;grid-template-columns:1fr 1fr;column-gap:1rem;min-width:31rem}
.fl-p button{all:unset;box-sizing:border-box;cursor:pointer;display:grid;grid-template-columns:.85rem minmax(0,1fr) auto;gap:.6rem;align-items:center;width:100%;height:1.8rem;padding:0 .6rem;border-radius:.25rem;font-size:.9rem;white-space:nowrap}.fl-p button:hover:not([disabled]){background:var(--hover-tint)}.fl-p u{width:.85rem;height:.85rem;border:1px solid var(--lb);border-radius:.15rem;box-sizing:border-box}.fl-p .on u{background:var(--accent);border-color:var(--accent-hi);box-shadow:0 0 .5rem var(--accent-dim)}.fl-p small{color:var(--dm);font-variant-numeric:tabular-nums}
.fl-c{display:flex;flex-direction:column;min-width:0;min-height:0}.fl-c>.it-w{flex:1}.pk-b .fl{padding:.45rem var(--in,1rem) .5rem;border-bottom:1px solid var(--l1)}
@media(pointer:coarse){.fl-b{height:2.3rem}.fl-p button{height:2.5rem}.fl-r{padding:.5rem 0}}@media(max-width:900px){.fl-p.w{grid-template-columns:1fr;min-width:14rem}}
"""

FILTERS_MODEL_JS = r"""
// what a kind is filtered by: [id, title, how to read a row (r row, f its words, own a ship you flew), {ord: the order, num: the most frequent first, menu: always a menu, keep: has a button even for one hit, of: only the choices that are left, bare: no title}]
const FL_PIECE={helmet:'Helmet',core:'Core',arms:'Arms',legs:'Legs',undersuit:'Undersuit',backpack:'Backpack'}, FL_ZOOM=[1,2,3,4,8,16];
const FL_WORN={'Flight Helmet':'Flight Suit','Armored Flight Suit':'Flight Suit','Racing Helmet':'Racing Suit','Racing Flight Suit':'Racing Suit',Undersuit:'',Worksuit:'','Worksuit Helmet':'','Ammo Carrier':''};
// makers the game's texts spell in more than one way, and a part by two makers counts for both
const FL_MADE={RSI:'Roberts Space Industries','Robert Space Industries':'Roberts Space Industries',Aegis:'Aegis Dynamics','FireStorm Kinetics':'Firestorm Kinetics','Lighting Power Ltd.':'Lightning Power Ltd.','Lightning Bolt Company':'Lightning Bolt Co.','Nav-E7':'Nav-E7 Gadgets',GNP:'Groupe Nouveau Paradigme','Wen/Cassel':'Wen/Cassel Propulsion',YORM:'Yorm',VOLT:'Verified Offworld Laser Technologies'};
const flMaker=m=>(m||'').split(' / ').filter(Boolean).map(w=>FL_MADE[w]||w);
const FL_GROUPS=(()=>{
  const size=['size','Size',r=>r.x.s==null?'':'S'+r.x.s,{}], maker=['maker','Maker',r=>flMaker(r.m),{menu:1}], type=['type','Type',(r,f)=>f.t,{num:1}], dmg=['dmg','Damage',(r,f)=>f.d,{num:1}];
  const part=[size,['class','Class',r=>r.cl,{num:1}],['grade','Grade',r=>r.g,{}],maker], weight=['weight','Weight',(r,f)=>f.t in FL_WORN?FL_WORN[f.t]:f.t,{ord:['Light','Medium','Heavy','Super Heavy','Flight Suit','Racing Suit','Heavy Utility'],keep:['Super Heavy']}];
  const G={
    // RSI's words for the game's numbers. On a ground vehicle the number means little
    ship:[['size','Size',(r,f)=>f.ground||!f.size?'':f.size<3?'Small':f.size<4?'Medium':f.size<6?'Large':'Capital',{ord:['Small','Medium','Large','Capital']}],['kind','Kind',(r,f)=>f.ground?'Ground Vehicle':/Snub Fighter/.test(f.role||'')?'Snub':'Ship',{ord:['Ship','Snub','Ground Vehicle']}],
      ['career','Role',(r,f)=>({Transport:'Transporter',Ground:''})[f.career]??f.career,{num:1}],['role','Type',(r,f)=>f.role,{menu:1,of:1}],['own','Flown',(r,f,own)=>own?'Flown':'Not Flown',{ord:['Flown','Not Flown'],bare:1}],maker],
    soon:[['size','Size',r=>r.x.size,{num:1}],['state','Status',r=>r.x.state,{num:1}],maker],
    gun:[['size','Size',size[2],{keep:['S8','S9','S10']}],type,dmg,maker], util:[size,maker], rack:[size,maker], missile:[size,['type','Type',r=>({bomb:'Bomb',Torpedo:'Torpedo',Rocket:'Rocket'})[r.x.t]||'Missile',{num:1}],['seek','Seeker',r=>r.x.seek==='CrossSection'?'Cross Section':r.x.seek,{num:1}],maker],
    weapon:[type,dmg,maker], tool:[type], armor:[['piece','Piece',r=>FL_PIECE[r.k],{ord:Object.values(FL_PIECE)}],weight,maker],
    attachment:[['slot','Slot',r=>({o:'Optic',b:'Barrel',u:'Underbarrel'})[r.x.at],{ord:['Optic','Barrel','Underbarrel']}],size,['type','Type',(r,f)=>(f.t||'').replace('Ballistic Compensator','Compensator').replace(' Attachment',''),{num:1,of:1}],
      // a variable optic is found under every step it has
      ['zoom','Zoom',(r,f)=>f.m?FL_ZOOM.filter(z=>z>=f.m[0]&&z<=f.m[1]).map(z=>z+'x'):'',{of:1}]] };
  for(const k of ['shield','power','cooler','quantum','radar']) G[k]=part; for(const k in FL_PIECE) G[k]=[weight,maker];
  // nothing until the shops are there. A shop nobody reported is not known, that doesn't mean the item isn't sold
  const sale=['sale','For Sale',r=>typeof shopHas!=='function'||!WG.d?'':shopHas(r)?'For Sale':'No Shop Known',{ord:['For Sale','No Shop Known'],bare:1}]; for(const k in G) if(k!=='soon') G[k]=[...G[k],sale]; return G; })();
const flGroups=k=>FL_GROUPS[k]||[];
// what a row says: {id of the group: [words]}
const flRead=(D,k,r,own)=>{ const f=itFacet(D,r.c), o={}; for(const [id,,v] of flGroups(k)){ const w=v(r,f,own); o[id]=Array.isArray(w)?w:w?[w]:[]; } return o; };
// chosen: {id: [words]}. Words of one group add up, groups narrow each other down. but: a group that is left out
const flPass=(o,chosen,but)=>Object.entries(chosen||{}).every(([id,L])=>id===but||!L.length||!o[id]||o[id].some(w=>L.includes(w)));
const flSet=chosen=>Object.values(chosen||{}).some(L=>L.length);
// the choices of every group with more than one: [[group, [[word, hits with the other groups set, chosen]]]]
function flOptions(k,O,chosen={}){ return flGroups(k).map(g=>{ const [id,,,o]=g, on=chosen[id]||[], all={}, now={}; for(const r of O) for(const w of r[id]){ all[w]=(all[w]||0)+1; if(flPass(r,chosen,id)) now[w]=(now[w]||0)+1; } on.forEach(w=>{ all[w]=all[w]||0; });
    const at=w=>{ const i=o.ord.indexOf(w); return i<0?99:i; }, L=Object.keys(all).filter(w=>on.includes(w)||(all[w]>1||(o.keep||[]).includes(w))&&(!o.of||now[w])).sort((a,b)=>(o.ord?at(a)-at(b):o.num?all[b]-all[a]:0)||a.localeCompare(b,'en',{numeric:true}));
    return [g,L.map(w=>[w,now[w]||0,on.includes(w)])]; }).filter(([[id],L])=>L.length>1||(chosen[id]||[]).length); }
// menus or buttons. was: what stands there {key, w, menus}, rows(): how many rows the buttons take at their longest. Menus stay at the same width, also
// when a search leaves fewer buttons, and a scroll bar more or less is no other width
const FL_ROWS=2, flMenus=(was,key,w,rows)=>!!w&&(was&&was.key===key&&was.menus&&Math.abs(was.w-w)<24||rows()>FL_ROWS);
if(typeof module!=='undefined') Object.assign(module.exports,{flMenus,flGroups,flRead,flPass,flSet,flOptions});
"""

FILTERS_JS = r"""
// ==== filters above a list ====
const FL={s:{},open:'',on:{},seen:new WeakSet()};
const flAny=place=>flSet(FL.s[place]);
// what a page remembers of it: the places that begin with this word
const flKept=p=>Object.fromEntries(Object.entries(FL.s).filter(([k,v])=>k.startsWith(p)&&flSet(v))), flPut=(p,s)=>{ for(const k in FL.s) if(k.startsWith(p)) delete FL.s[k]; Object.assign(FL.s,s||{}); FL.open=''; };
function flHtml(L,n,all,set,menus,end=''){
  const b=(id,[w,c,on],t)=>`<button type="button" class="fl-b ${on?'on':''}" data-fl="${id}" data-flw="${attrEsc(w)}" aria-pressed="${on}" ${c||on?'':'disabled'}>${esc(w)}<small>${fmt(c)}</small></button>`;
  const menu=([id,t],O)=>{ const P=O.filter(q=>q[2]).map(q=>q[0]), open=FL.open===id; return `<div class="fl-g"><button type="button" class="fl-b fl-m ${P.length?'on':''}" data-flo="${id}" aria-expanded="${open}"><span class="${P.length?'t':''}">${t}</span>${P.length?`<b>${esc(P.length>2?P.length+' Chosen':P.join(', '))}</b>`:''}<i></i></button>${open?`<div class="fl-p ${O.length>9?'w':''}" role="group" aria-label="${t}">${O.map(([w,c,on])=>`<button type="button" class="${on?'on':''}" data-fl="${id}" data-flw="${attrEsc(w)}" aria-pressed="${on}" ${c||on?'':'disabled'}><u></u><span class="s-cutoff">${esc(w)}</span><small>${fmt(c)}</small></button>`).join('')}</div>`:''}</div>`; };
  return `<div class="fl">${L.map(([g,O])=>menus||g[3].menu?menu(g,O):`<div class="fl-g" role="group" aria-label="${g[1]}">${g[3].bare?'':`<span>${g[1]}</span>`}${O.map(q=>b(g[0],q)).join('')}</div>`).join('')}<div class="fl-e"><span role="status">${set?`${fmt(n)} of ${fmt(all)}`:fmt(all)}</span>${set?'<button type="button" class="fl-r" data-flr="1">Reset</button>':''}${end}</div></div>`; }
// a list without filters: the number and what else stands at the end. Nothing without that
function flBare(box,n,end){ if(!box) return; delete FL.on[box.id]; box.classList.remove('fl-s'); box.innerHTML=end?`<div class="fl"><div class="fl-e"><span role="status">${fmt(n)}</span>${end}</div></div>`:''; }
// the rows the buttons take with nothing chosen, when their numbers are the largest, and with Reset beside them
const flRows=(box,on)=>{ box.innerHTML=flHtml(on.most,on.all,on.all,true,false,on.end); const n=()=>{ const T=[...box.querySelectorAll('.fl-b,.fl-e')].map(e=>{ const r=e.getBoundingClientRect(); return r.top+r.height/2; }).sort((a,b)=>a-b); return T.filter((t,i)=>!i||t-T[i-1]>8).length; }; box.classList.remove('fl-s'); const k=n(); if(k<=FL_ROWS||!on.end) return k; box.classList.add('fl-s'); return n(); };      // what stands at the end goes without its words first
function flFit(box,on){ const open=FL.open; FL.open=''; const w=Math.round(box.clientWidth||0), menus=flMenus(on.fit,on.place+' '+on.kind,w,()=>flRows(box,on)); FL.open=open; if(menus) box.classList.remove('fl-s'); on.fit={key:on.place+' '+on.kind,w,menus}; box.innerHTML=flHtml(on.L,on.n,on.all,on.set,menus,on.end); }
const flAt=box=>{ const p=box.querySelector('.fl-p'); if(p){ p.style.left=''; const x=p.getBoundingClientRect().right-innerWidth+12; if(x>0) p.style.left=-x+'px'; } return p; };
const flFocus=(box,d)=>{ const n=d.fl?box.querySelector(`[data-fl="${d.fl}"][data-flw="${CSS.escape(d.flw)}"]`)||box.querySelector(`[data-flo="${d.fl}"]`):d.flo?box.querySelector(`[data-flo="${d.flo}"]`):box.querySelector('.fl-b'); if(n) n.focus({preventScroll:true}); };
// another width: drawn anew from what is there, the list below stays as it is
const FL_SIZE=typeof ResizeObserver==='undefined'?null:new ResizeObserver(E=>requestAnimationFrame(()=>E.forEach(({target:box})=>{ const on=FL.on[box.id]; if(!on||!box.isConnected||!box.innerHTML||on.fit.w===Math.round(box.clientWidth)) return; const f=box.contains(document.activeElement)?{...document.activeElement.dataset}:null, was=on.fit.menus; flFit(box,on); if(was&&!on.fit.menus&&FL.open&&!(on.L.find(q=>q[0][0]===FL.open)||[[0,0,0,{}]])[0][3].menu){ FL.open=''; } flAt(box); if(f) flFocus(box,f); })));
// draws the filters into the box and gives back the rows that are left. draw: draws the list anew after a choice. end: more at the end of the row
function flShow(box,place,kind,rows,draw,end=''){
  if(!box) return rows; if(!flGroups(kind).length){ flBare(box,rows.length,end); return rows; }
  const F=kind==='ship'?new Set(shipsOf().list.map(s=>itCls(s.c)).filter(Boolean)):null, own=r=>!!F&&(r.ed||[[r.c]]).some(e=>F.has(e[0])), O=new Map(rows.map(r=>[r,flRead(IT.d,kind,r,own(r))])), c=FL.s[place]||{}, R=rows.filter(r=>flPass(O.get(r),c)), L=flOptions(kind,[...O.values()],c), set=flSet(c);
  const on=FL.on[box.id]={place,kind,draw,L,end,n:R.length,all:rows.length,set,most:set?flOptions(kind,[...O.values()]):L,fit:(FL.on[box.id]||{}).fit}; if(L.length) flFit(box,on); else flBare(box,rows.length,end); if(FL_SIZE&&!FL.seen.has(box)){ FL.seen.add(box); FL_SIZE.observe(box); }
  return R; }
document.addEventListener('click',e=>{ const b=e.target.closest('[data-fl],[data-flo],[data-flr]'), box=b&&b.closest('.fl').parentNode, on=box&&FL.on[box.id];
  if(!on){ if(FL.open&&!e.target.closest('.fl-p')) flClose(); return; }
  const d=b.dataset, was=box.querySelector('.fl-p'), y=was?was.scrollTop:0; if(d.flo) FL.open=FL.open===d.flo?'':d.flo; else{ if(d.flr) FL.s[on.place]={}; else{ const c=FL.s[on.place]=FL.s[on.place]||{}, L=c[d.fl]||[]; c[d.fl]=L.includes(d.flw)?L.filter(w=>w!==d.flw):[...L,d.flw]; } if(!b.closest('.fl-p')) FL.open=''; }
  on.draw(!d.flo,on); const p=flAt(box); if(p) p.scrollTop=y; flFocus(box,d); });
function flClose(){ const id=FL.open; FL.open=''; for(const k in FL.on){ const box=document.getElementById(k), b=box&&box.querySelector('.fl-p'); if(b){ FL.on[k].draw(false,FL.on[k]); const n=box.querySelector(`[data-flo="${id}"]`); if(n&&(!document.activeElement||document.activeElement===document.body)) n.focus({preventScroll:true}); } } }
document.addEventListener('keydown',e=>{ if(e.key==='Escape'&&FL.open){ e.stopPropagation(); flClose(); } },true);
"""


def script():
    return FILTERS_MODEL_JS + FILTERS_JS
