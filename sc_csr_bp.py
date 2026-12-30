"""CSR's Blueprints: the collection with your tracked ones on top, and the page of one blueprint. Styling and script on top of
sc_csr_pages.py, which has what other pages use too: names, pictures, what you own, paths, recipes and the rep scale."""

BP_CSS = r"""
.s-bpp{height:100vh;min-height:47rem;box-sizing:border-box;gap:.75rem}.s-bpp .s-head{flex:none}
.s-bpt .s-tile{width:100%}.s-bpt .s-tile .s-nm{font-size:.84rem;line-height:1.2;height:2.4em;margin-top:.25rem;padding:0;text-align:center;white-space:normal;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
.s-bpt .s-tile small{display:block;text-align:center;font-size:.82rem;line-height:1.15;color:var(--lb);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.s-bpt .s-tile small.s-ok{color:var(--ok)}.s-bpt .s-tile small.s-key{color:var(--accent-text);white-space:normal}
.s-gone .s-pic{filter:grayscale(1);opacity:.42}.s-bpt .s-gonet .s-nm{color:var(--lb)}
.s-bpt .s-tick{position:absolute;left:.25rem;top:.25rem;width:1.15rem;height:1.15rem;padding:.17rem;box-sizing:border-box;border-radius:50%;background:var(--panel2)}.s-bpt .s-sz{color:var(--lb);font-size:.76rem;right:.35rem}
.s-rest{position:absolute;left:.4rem;right:.4rem;bottom:.35rem}.s-rest .s-scale{height:.26rem}
.s-picked .s-slot,.s-picked.s-cell .s-slot{outline:2px solid var(--accent-hi);outline-offset:-1px}
/* the strip on top */
.s-rail{display:grid;grid-template-columns:10.5rem minmax(0,1fr);gap:.9rem;padding:.55rem .8rem .5rem .6rem;flex:none}.s-railt{display:flex;flex-direction:column;gap:.3rem}
.s-railt>:is(button,span){all:unset;box-sizing:border-box;flex:1;padding:0 .8rem;border-radius:.3rem;display:flex;justify-content:space-between;align-items:center;color:var(--lb)}.s-railt button{cursor:pointer}.s-railt>span{color:var(--tx)}.s-railt button:hover{color:var(--tx)}.s-railt button:focus-visible{outline:2px solid var(--tx)}
.s-railt [aria-pressed="true"]{background:var(--raise);box-shadow:inset 0 1px 0 var(--hi),inset .26rem 0 0 var(--accent),0 0 0 1px var(--cut);color:var(--tx)}
.s-railr{display:grid;grid-auto-flow:column;grid-auto-columns:calc((100% - 4.2rem)/7);gap:.7rem;overflow:auto hidden;padding:2px;margin:-2px;scrollbar-width:thin;min-height:6.35rem}.s-railr .s-tile .s-slot{height:3.9rem}.s-railr .s-tile .s-nm{display:block;height:auto;white-space:nowrap;text-overflow:ellipsis;font-size:.82rem}
.s-railr .s-empty{grid-column:1/8}
/* the groups */
.s-gtabs{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));gap:.7rem;flex:none}.s-gtabs button{all:unset;box-sizing:border-box;cursor:pointer;display:grid;grid-template-columns:2.7rem minmax(0,1fr);gap:.65rem;align-items:center;padding:.42rem .7rem .5rem .45rem;border-radius:.42rem;background:var(--plate);box-shadow:var(--edge),var(--drop)}
.s-gtabs button:hover{filter:brightness(1.1)}.s-gtabs button:focus-visible{outline:2px solid var(--tx)}.s-gtabs [aria-pressed="true"]{background:var(--raise);box-shadow:inset 0 1px 0 var(--hi),inset 0 -.24rem 0 var(--accent),var(--drop)}
.s-gtabs .s-slot{height:2.7rem}.s-gtabs .s-nil{color:var(--lb)}.s-gtabs .s-nil .s-slot{opacity:.35}.s-gtabs .s-gall{grid-template-columns:minmax(0,1fr);padding-left:.9rem}.s-gtabs b{display:block;white-space:nowrap;margin-bottom:.2rem}.s-gtabs .q{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:.6rem;align-items:center;font-size:.86rem;white-space:nowrap}.s-gtabs .q b{display:inline}.s-gtabs .s-scale{height:.45rem}
/* the board */
.s-board{flex:1;min-height:0}.s-board>.s-hd{height:2.6rem}.s-board .s-hd>div{display:flex;gap:.6rem;align-items:center}.s-board .s-hd .s-seg.s>select{flex:none;padding-right:2rem}.s-board .s-wall{display:block;overflow:auto;flex:1;min-height:0;padding:3px .3rem 3px 3px;margin:0 -.3rem 0 -3px}
.s-board h3{display:flex;align-items:baseline;gap:.7rem;margin:.8rem 0 .4rem;font-size:.96rem;font-weight:var(--w-strong)}.s-board .s-wall>h3:first-child{margin-top:0}.s-board h3 span{color:var(--lb);font-weight:var(--w-text);font-size:.88rem}.s-board h3 button{all:unset;margin-left:auto;color:var(--lb);cursor:pointer;font-size:.88rem;font-weight:var(--w-text)}.s-board h3 button:hover{color:var(--tx)}.s-board h3 button:focus-visible{outline:2px solid var(--tx)}
.s-walls{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:.6rem}.s-walls.s-w3{grid-template-columns:repeat(3,minmax(0,1fr))}.s-wallt{display:grid;grid-template-columns:repeat(auto-fill,minmax(7.4rem,1fr));gap:.55rem .65rem}.s-wallt.s-w9{grid-template-columns:repeat(9,minmax(0,1fr))}
.s-set{background:var(--wellbg);box-shadow:var(--well);border-radius:.34rem;padding:.4rem .6rem .5rem;min-width:0}.s-set>div{display:flex;justify-content:space-between;gap:.6rem;margin-bottom:.35rem;white-space:nowrap;font-size:.94rem}.s-set>span{display:grid;grid-template-columns:repeat(var(--n,4),minmax(0,1fr));gap:.4rem}
.s-cell{all:unset;box-sizing:border-box;cursor:pointer;display:block;width:100%;min-width:0;border-radius:.3rem}.s-cell .s-slot{height:4rem}.s-w3 .s-cell .s-slot{height:3.1rem}.s-cell:hover .s-slot{outline:1px solid var(--accent-text)}.s-cell:focus-visible{outline:2px solid var(--tx)}.s-dimmed{opacity:.24}.s-cell[disabled]{cursor:default}
/* a tile with its bookmark */
.s-tilb{position:relative;min-width:0}.s-mark{all:unset;box-sizing:border-box;position:absolute;right:.15rem;top:2.65rem;width:1.75rem;height:1.75rem;display:grid;place-items:center;border-radius:.25rem;background:color-mix(in srgb,var(--panel2) 82%,transparent);color:var(--lb);cursor:pointer}.s-mark svg{width:.75rem;height:.88rem;fill:none;stroke:currentColor;stroke-width:1.4;stroke-linejoin:round}.s-mark:hover{color:var(--tx)}.s-mark.on{color:var(--accent-text)}.s-mark.on svg{fill:currentColor}.s-mark:focus-visible,.s-go:focus-visible{outline:2px solid var(--tx)}
.s-tilb small,.s-go{display:block;width:100%;text-align:center;font-size:.82rem;line-height:1.3;color:var(--lb);white-space:nowrap}.s-tilb small.s-ok{color:var(--ok)}.s-tilb small.s-key{color:var(--accent-text);white-space:normal}.s-go{all:unset;box-sizing:border-box;display:block;width:100%;text-align:center;font-size:.82rem;line-height:1.3;color:var(--accent-text);cursor:pointer}.s-go:hover{text-decoration:underline}
/* the first row about the item, the second the way on: Track, then What's Next */
.s-nslot{flex:0 0 100%;display:flex;gap:.5rem;justify-content:flex-end;align-items:center;white-space:nowrap}
/* one blueprint */
.s-one1{display:grid;grid-template-columns:minmax(0,1.12fr) minmax(0,1fr);gap:.75rem;height:21.2rem;flex:none}
.s-bstage{position:relative;background:var(--hangar);border-radius:.42rem;box-shadow:var(--edge),var(--drop);overflow:hidden}.s-bstage::before{content:"";position:absolute;left:14%;right:14%;bottom:2.6rem;height:2.4rem;background:radial-gradient(closest-side,rgba(0,0,0,.5),transparent)}
.s-b3{position:absolute;inset:4.6rem 0 2.9rem}.s-b3>.s-pic{position:absolute;inset:.4rem 2rem .3rem}.s-b3 .sh-t{left:1.2rem;justify-content:flex-start;top:2.1rem}.s-b3 .sh-b{bottom:.2rem}.s-b3>.s-pic>img{width:100%;height:100%;max-width:100%;max-height:100%}.s-bstage .hd{position:absolute;left:1.3rem;right:1.1rem;top:.85rem;display:flex;justify-content:space-between;gap:1rem;z-index:1}.s-bstage .hd>div:first-child{min-width:0}
.s-bstage .nm{font-size:2.4rem;line-height:1.08;font-weight:var(--w-strong)}.s-bstage .nm.long{font-size:1.75rem}.s-bstage .bt{display:flex;flex-wrap:wrap;gap:.5rem;flex:0 0 auto;max-width:20rem;justify-content:flex-end}.s-bstage .bt .s-btn{height:2.35rem;min-width:5.6rem;font-size:.94rem;box-sizing:border-box}.s-bstage .ft{position:absolute;left:1.3rem;right:1.2rem;bottom:.8rem;display:flex;justify-content:space-between;align-items:center;gap:1rem;z-index:1}.s-bstage .ft>b{font-size:1.15rem;white-space:nowrap}
.s-ladd{display:flex;gap:3px;min-width:0}.s-ladd button{all:unset;box-sizing:border-box;min-width:2.25rem;height:1.85rem;padding:0 .5rem;display:grid;place-items:center;border-radius:.28rem;background:var(--btn);box-shadow:var(--btns);font-size:.86rem;cursor:pointer}.s-ladd button:hover{background:var(--btnh)}.s-ladd button:focus-visible{outline:2px solid var(--tx)}.s-ladd .s-ok{color:var(--ok)}.s-ladd .s-none{color:var(--dm);background:var(--wellbg);box-shadow:var(--well)}.s-ladd [aria-current]{outline:2px solid var(--accent-hi)}
.s-get{display:flex;flex-direction:column;gap:.5rem;justify-content:space-between;flex:1;min-height:0;overflow:auto;padding:.15rem 0 0}.s-gstep{display:grid;grid-template-columns:2rem minmax(0,1fr) auto;gap:.8rem;align-items:center}.s-gstep b{line-height:1.15}.s-gstep .t{display:block;font-size:1.2rem}.s-gstep.s-lone .t{font-size:1.7rem}.s-gstep .s-coin{width:3.4rem}.s-gstep button{all:unset;cursor:pointer;border-radius:50%}.s-gstep button:focus-visible{outline:2px solid var(--tx)}
.s-gfact{display:flex}.s-gfact>div{padding:0 1.15rem;border-left:1px solid var(--rule);box-shadow:inset 1px 0 0 var(--hi2);white-space:nowrap}.s-gfact>div:first-child{padding-left:0;border:0;box-shadow:none}.s-gfact span{display:block;color:var(--lb);font-size:.84rem}.s-gfact b{font-size:1.12rem}
.s-gate{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:.15rem .8rem;align-items:baseline}.s-gate .s-scale{grid-column:1/-1;height:.8rem}.s-gate:not(:only-child) i.k{display:none}.s-gate i.k{grid-column:1/-1;height:.34rem;background:repeating-linear-gradient(90deg,var(--g4) 0 1px,transparent 1px 5%)}
.s-low2{display:grid;grid-template-columns:minmax(0,1.12fr) minmax(0,1fr);gap:.75rem;flex:1;min-height:0}.s-low2.s-solo{grid-template-columns:minmax(0,1fr)}
.s-fitp{display:grid;flex:1;min-height:0;gap:.45rem .7rem;padding:3px;margin:-3px;overflow:auto}.s-fitp .s-tile{min-height:0;height:100%}.s-fitp .s-tile .s-slot{flex:1 1 0;height:auto;max-height:12rem;min-height:0}.s-fitp .s-tile .s-nm{flex:none}.s-fitp.s-sub .s-tile .s-nm{height:auto;-webkit-line-clamp:1}
.s-ctr{width:100%;box-sizing:border-box;grid-template-columns:2.2rem minmax(0,1fr) auto;gap:.8rem;padding:.3rem .2rem}.s-ctr .s-coin{width:2.2rem}.s-ctr b{line-height:1.15;display:block}.s-ctr small{display:block;color:var(--lb);font-size:.84rem}.s-ctr>div:last-child{text-align:right;white-space:nowrap}
.s-own2 #rcpSec{flex:1!important;min-height:0}.s-own2 .s-rcp{grid-template-columns:minmax(0,1fr);overflow:auto;padding:1px;margin:-1px;align-content:start}.s-own2 .s-rcp>*{padding-top:.75rem;padding-bottom:.75rem}
@media(max-height:800px) and (min-width:901px){.s-one1{height:20.2rem}.s-b3{inset:4.1rem 0 2.5rem}}
@media(max-width:900px){.s-bpp{height:auto;min-height:100vh}.s-rail,.s-one1,.s-low2{grid-template-columns:minmax(0,1fr);height:auto}.s-railt{flex-direction:row}.s-railt button{min-height:2.4rem}.s-railr{grid-auto-columns:7.4rem}.s-railr .s-empty{grid-column:auto;width:calc(100vw - 8rem)}.s-gtabs{grid-template-columns:repeat(2,minmax(0,1fr))}.s-board>.s-hd{height:auto;flex-wrap:wrap;padding-top:.4rem;padding-bottom:.4rem}.s-board .s-hd>div{flex-wrap:wrap}.s-board .s-wall{max-height:none;overflow:visible}
  .s-walls,.s-walls.s-w3{grid-template-columns:repeat(2,minmax(0,1fr))}.s-wallt.s-w9{grid-template-columns:repeat(4,minmax(0,1fr))}.s-wallt.s-w9>:nth-child(n+9){display:none}.s-bstage{height:20rem}.s-fitp{grid-template-columns:repeat(4,minmax(0,1fr))!important;grid-template-rows:none!important;grid-auto-rows:7.4rem;overflow:visible}.s-gfact{flex-wrap:wrap;gap:.5rem 0}.s-low2 .s-scroll{max-height:26rem}}
@media(max-width:560px){.s-gtabs button{grid-template-columns:minmax(0,1fr);padding-left:.8rem}.s-gtabs .s-slot{display:none}.s-board .s-hd .s-seg{flex:0 1 auto;flex-wrap:wrap}.s-board .s-hd>div{min-width:0}.s-walls,.s-walls.s-w3{grid-template-columns:minmax(0,1fr)}.s-wallt.s-w9,.s-wallt{grid-template-columns:repeat(3,minmax(0,1fr))}.s-fitp{grid-template-columns:repeat(3,minmax(0,1fr))!important}.s-bstage .hd{flex-direction:column;gap:.5rem}.s-b3{top:7.6rem}.s-b3 .sh-t{flex-wrap:wrap;row-gap:.35rem}.s-b3 .sh-t .s-seg{order:-1;margin-left:auto}.s-b3 .sh-c{flex:1 0 100%;margin:0}.s-bstage .ft{flex-wrap:wrap;gap:.35rem .8rem}.s-bstage .ft>b{margin-left:auto}.s-bstage .s-ladd button{width:auto;min-width:2.1rem;padding:0 .5rem;flex:none}.s-bstage{height:24.5rem}}
"""

BP_JS = r"""
// ==== blueprints ====
// key: the blueprint you opened, null the collection. The filters stay while you look at one
const BP={key:null,grp:null,mode:'all',type:'',size:'',q:'',had:null,tab:'',top:0,page:0,rail:0,way:null,from:'',cq:'',by:'new'};
// from: the page a blueprint was opened from, '' for the collection. The way back leads there
const bpFrom=()=>{ if(section!=='blueprints') BP.from=section; };
const bpBackTo=()=>!BP.from||!SECTIONS[BP.from]?bpWords().length?'Search Results':'All Blueprints':backName(BP.from,'Blueprints');
// how wide the ruler's box is, in 1/16 rem: half the page beside the menu, all of it in a narrow window
const bpRulW=()=>{ const w=innerWidth/parseFloat(getComputedStyle(document.documentElement).fontSize); return Math.max(400,Math.round(16*(innerWidth<=900?w-5.6:(w-17.7)/2.12))); };
const bpWords=()=>BP.q.trim().toLowerCase().split(/\s+/).filter(Boolean);
const bpFiltered=()=>!!(BP.q||BP.grp||BP.mode!=='all'||BP.type||BP.size);
const bpReset=()=>Object.assign(BP,{grp:null,mode:'all',type:'',size:'',q:'',top:0});
// own: yours, the ones everyone starts with too, but only bpHas() counts them. open: a contract gives it now. rep: a standing is missing. off: only contracts that are switched off. none: no contract
function bpAt(r){ const p=planOf().path[r[0]]; return bpHas(r)||r[5]?'own':!p?'none':isOff(p[0])?'off':p[1]?'rep':'open'; }
const bpIds=r=>(r[7]||[]).filter(x=>typeof x[0]==='number'&&x[1]>0).map(x=>x[0]);
function bpStatus(r,long){
  const k=bpAt(r), p=planOf().path[r[0]], d=bpDay(r);
  return k==='own'?['s-ok',r[5]&&!bpHas(r)?'Unlocked'+(long?' From the Start':''):'Unlocked'+(!long?'':d?', '+dayShort(d):bpProven(r)?'':', Marked')]:k==='open'?['s-key','Contract Available']:k==='rep'?['',`${fmt(p[1])} Rep to Go`]:['',k==='off'?OFF_NOW:'No Known Source'];
}
// on the board every tile has its bookmark. The line under a tracked one leads to What's Next
function bpMarkTile(r){
  const on=bpPins().includes(r[0]), go=on&&!bpGone(r), s=bpStatus(r);
  return `<div class="s-tilb">${bpTile(r)}<button type="button" class="s-mark ${on?'on':''}" data-track="${attrEsc(r[0])}" aria-pressed="${on}" aria-label="${on?'Untrack':'Track'} ${attrEsc(r[1])}" title="${on?'Untrack':'Track'}">${PIN_SVG}</button>${go?`<button type="button" class="s-go" data-next="${attrEsc(r[0])}">What\u2019s Next \u203a</button>`:`<small class="${s[0]}">${s[1]}</small>`}</div>`;
}
// the kind the filter and the headings use
function bpClass(r){
  const g=bpGroup(r[3])[0]; if(g==='armour') return r[3]==='Flight suits'?'Flight Suit':bpType(r)||'Other';
  if(g==='fps') return bpType(r).replace(/^(Ballistic|Energy)( \([^)]*\))? /,'')||'Other'; return g==='gear'?capWords(r[3]):capWords(bpType(r)||r[3]);
}
const OWN_CHK='<svg viewBox="0 0 12 12"><path d="M1.5 6.5l3 3 6-7" fill="none" stroke="var(--ok)" stroke-width="2"/></svg>';
// a picture in color can be had or is yours, a grey one has no source now
function bpIn(r,w){
  const k=bpAt(r), z=bpSize(r), p=planOf().path[r[0]], g=k==='rep'&&gateOf(p);
  return (z!=null?`<span class="s-sz">S${z}</span>`:'')+(w?`<span class="s-box">${k==='own'?OWN_CHK:''}</span>`:k==='own'?OWN_CHK.replace('<svg','<svg class="s-tick" role="img" aria-label="Unlocked"'):'')+(g?`<span class="s-rest">${scaleBar(g[2]-g[3],g[2],'est')}</span>`:'');
}
const bpAct=(r,w)=>w?`role="checkbox" aria-checked="${bpAt(r)==='own'}" ${bpProven(r)||r[5]?'disabled':`data-mark="${attrEsc(r[0])}"`}`:`data-pick="${attrEsc(r[0])}"`;
const bpGone=r=>['none','off'].includes(bpAt(r));
function bpTile(r,w,sub){
  const s=sub&&bpStatus(r);
  return `<button type="button" class="s-tile ${w?'s-mk':''} ${bpGone(r)?'s-gonet':''} ${r[0]===BP.key?'s-picked':''}" ${bpAct(r,w)} title="${attrEsc(r[1])}">${bpPicOf(r,{c:bpGone(r)?'s-gone':'',in:bpIn(r,w)})}<span class="s-nm">${esc(r[1])}</span>${s?`<small class="${s[0]}">${s[1]}</small>`:''}</button>`;
}
const bpCell=(r,w,dim)=>`<button type="button" class="s-cell ${w?'s-mk':''} ${dim?'s-dimmed':''}" ${bpAct(r,w)} title="${attrEsc(r[1])}" aria-label="${attrEsc(r[1])}">${bpPicOf(r,{c:bpGone(r)?'s-gone':'',in:bpIn(r,w)})}</button>`;

// ---- what the board shows
const bpInMode=(r,was)=>BP.mode==='all'||(BP.mode==='owned'?was(r)&&(!r[5]||bpHas(r)):BP.mode==='missing'?!was(r):!was(r)&&bpOpen(r));
const bpOpen=r=>{ const p=planOf().path[r[0]]; return !!p&&!p[1]&&!isOff(p[0]); };
let bpHayFor=null, bpHayMap=null;
function bpHay(r){ const c=DATA.bp_catalog, meta=c.meta||{}; if(bpHayFor!==c){ bpHayFor=c; bpHayMap={}; } return bpHayMap[r[0]]||(bpHayMap[r[0]]=[[r[1],r[3],r[4],...(meta[r[0]]||[])].join(' ').toLowerCase(),(r[7]||[]).map(x=>typeof x[0]==='number'?mrow(x[0])[MR.TITLE]:x[0]).join(' ').toLowerCase()]); }
// everything the words match: in its own name and type, or with the contracts that give it
function bpFound(){ const w=bpWords(); return w.length?bpAll().filter(r=>{ const [a,b]=bpHay(r); return w.every(x=>a.includes(x)||b.includes(x)); }):bpAll(); }
// sets and weapon families are cards, the rest stands under the headings of its type
function bpUnits(g){
  const c=DATA.bp_catalog, pick=l=>l.map(x=>bpRow(x[1])).filter(r=>r&&bpGroup(r[3])[0]===g), U=(g==='armour'?(c.sets||[]).map(s=>[s[0],pick(s[3])]):g==='sw'?(c.fams||[]).map(f=>[f[0],pick(f[2])]):[]).filter(u=>u[1].length>1), at=new Set(U.flatMap(u=>u[1].map(r=>r[0]))), by={};
  bpAll().forEach(r=>{ if(bpGroup(r[3])[0]!==g||at.has(r[0])) return; const z=bpSize(r), part=(r[4]||'').split(' \u00b7 ').pop(), t=g==='armour'?`Single ${part||'Piece'}${/s$/.test(part)?'':'s'}`:bpClass(r)+(g==='comp'&&z!=null?`, Size ${z}`:''); (by[t]=by[t]||[]).push(r); });
  return [U,Object.keys(by).sort((a,b)=>a.localeCompare(b)).map(t=>[t,by[t].sort((a,b)=>(bpSize(a)??0)-(bpSize(b)??0)||a[1].localeCompare(b[1]))])];
}
// the ones you began and can go on with first, then what is open, then what needs rep. Complete ones and the ones without a source come last
function bpUnitSort(U,was){
  const v=u=>{ const n=u[1].filter(was).length, L=u[1].filter(r=>!was(r)), o=L.some(bpOpen), g=L.some(r=>{ const p=planOf().path[r[0]]; return p&&!isOff(p[0]); }); return [!L.length?1:n&&g?5:o?4:g?3:n?2:0,n/u[1].length]; }, m=new Map(U.map(u=>[u,v(u)]));
  return U.sort((a,b)=>m.get(b)[0]-m.get(a)[0]||m.get(b)[1]-m.get(a)[1]||a[0].localeCompare(b[0]));
}
function bpBoard(){
  const words=bpWords(), w=!!BP.had, was=r=>BP.had?BP.had.has(r[0]):bpAt(r)==='own', found=bpFound();       // while marking nothing moves
  let L=BP.grp?found.filter(r=>bpGroup(r[3])[0]===BP.grp):found; const sizes=[...new Set(L.map(bpSize))].filter(z=>z!=null).sort((a,b)=>a-b), types=[...new Set(L.map(bpClass))].sort();
  if(BP.grp) L=L.filter(r=>(!BP.type||bpClass(r)===BP.type)&&(BP.size===''||bpSize(r)===+BP.size));
  const n={all:L.length,owned:L.filter(bpHas).length,missing:L.filter(r=>bpAt(r)!=='own').length,open:L.filter(r=>bpAt(r)==='open').length};
  const S=new Set(L.filter(r=>bpInMode(r,was)).map(r=>r[0])), has=r=>S.has(r[0]), T=l=>l.map(r=>w?bpTile(r,w):bpMarkTile(r)).join('');
  const card=u=>{ const c=u[1].filter(r=>bpAt(r)==='own').length; return `<div class="s-set" style="--n:${Math.max(BP_GROUPS[0][0]===bpGroup(u[1][0][3])[0]?4:6,u[1].length)}"><div><b class="s-cutoff" title="${attrEsc(u[0])}">${esc(u[0])}</b><span class="${c===u[1].length?'s-ok':'s-m'}">${c===u[1].length?'Complete':`${fmt(c)} of ${fmt(u[1].length)}`}</span></div><span>${u[1].map(r=>bpCell(r,w,!has(r))).join('')}</span></div>`; };
  const cards=(U,g)=>U.length?`<div class="s-walls ${g==='sw'?'s-w3':''}">${U.map(card).join('')}</div>`:'', h=(t,r)=>`<h3>${esc(t)}${r?`<span>${r}</span>`:''}</h3>`, tiles=(l,c)=>`<div class="s-wallt ${c||''}">${T(l)}</div>`;
  let out='';
  if(!S.size) out='';
  else if(words.length){                 // by name, then under each contract
    const byName=L.filter(r=>has(r)&&words.every(x=>bpHay(r)[0].includes(x))).sort((a,b)=>{ const f=r=>words.every(x=>r[1].toLowerCase().includes(x)); return f(b)-f(a); }), C={}, seen=new Set(byName.map(r=>r[0]));
    L.filter(has).forEach(r=>(r[7]||[]).forEach(([i])=>{ const t=typeof i==='number'?mrow(i)[MR.TITLE]:''; if(t&&words.every(x=>t.toLowerCase().includes(x))){ (C[t]=C[t]||new Set()).add(r); seen.add(r[0]); } }));
    const mixed=L.filter(r=>has(r)&&!seen.has(r[0])), names=Object.keys(C).sort((a,b)=>a.localeCompare(b));
    const all=byName.length+mixed.length; if(all) out+=(names.length||all>200?h('By Name',all>200?`First 200 of ${fmt(all)}`:fmt(all)):'')+tiles(byName.concat(mixed).slice(0,200));
    out+=names.slice(0,20).map(t=>h(t,'Contract')+tiles([...C[t]])).join('')+(names.length>20?h(`First 20 of ${fmt(names.length)} Contracts`):'');
  }
  else if(BP.mode==='owned') out=tiles(L.filter(has).sort((a,b)=>BP.by==='name'?a[1].localeCompare(b[1],'en',{numeric:true}):String(bpDay(b)||'').localeCompare(String(bpDay(a)||''))));       // the newest first
  else if(BP.grp){ const [U,rest]=bpUnits(BP.grp); out=cards(bpUnitSort(U.filter(u=>u[1].some(has)),was),BP.grp)+rest.map(([t,l])=>{ const k=l.filter(has); return k.length?h(t,`${fmt(l.filter(r=>bpAt(r)==='own').length)} of ${fmt(l.length)}`)+tiles(k):''; }).join(''); }
  else out=BP_GROUPS.map(([g,t])=>{      // all groups: the best of each
    const [U,rest]=bpUnits(g), C=bpUnitSort(U.filter(u=>u[1].some(has)),was).slice(0,g==='armour'?4:3), run=r=>(planOf().path[r[0]]||[])[6]||1e9;
    const l=C.length?[]:rest.flatMap(x=>x[1]).filter(has).map((r,i)=>[r,!was(r)&&bpOpen(r)?0:was(r)?2:1,i]).sort((a,b)=>a[1]-b[1]||(a[1]?0:run(a[0])-run(b[0]))||a[2]-b[2]).slice(0,9), sub=C.length?'Closest to Complete':l.length&&!l[0][1]?'Contract Available':'';
    return C.length||l.length?`<h3>${esc(t)}<span>${sub}</span><button type="button" data-grp="${g}">Show All</button></h3>`+(cards(C,g)||tiles(l.map(x=>x[0]),'s-w9')):''; }).join('');
  if(!out){ const more=BP.grp&&words.length&&found.length&&!L.length; out=`<div class="s-empty" style="height:100%;box-sizing:border-box;flex-direction:column;gap:.9rem">${more?`Nothing in ${esc(BP_GROUPS.find(g=>g[0]===BP.grp)[1])}<button type="button" class="s-btn" data-grp="">All Groups, ${fmt(found.length)} Found</button>`:`Nothing Matches${words.length?fsBtn(BP.q.trim()):''}`}</div>`; }
  const seg=[['all','All'],['owned','Unlocked'],['missing','Missing'],['open','Contract Available']].map(([k,t])=>`<button type="button" data-mode="${k}" class="${BP.mode===k?'on':''}" aria-pressed="${BP.mode===k}">${t} ${fmt(n[k])}</button>`).join('');
  const sel=(k,l,a,f)=>BP.grp&&(l.length>1||BP[k])?`<div class="s-seg s"><select data-bpsel="${k}" aria-label="${a}"><option value="">${a}</option>${l.map(x=>`<option value="${attrEsc(String(x))}" ${String(x)===String(BP[k])?'selected':''}>${esc(f?f(x):x)}</option>`).join('')}</select></div>`:'';
  return `<div class="s-hd"><h2>${w?'Click What You Have Unlocked':words.length?'Found':esc((BP_GROUPS.find(g=>g[0]===BP.grp)||[0,'Collection'])[1])}</h2><div>${sel('type',types,'All Types')}${sel('size',sizes,'All Sizes',z=>'Size '+z)}${BP.mode==='owned'&&!words.length&&S.size>15?`<div class="s-seg s" role="group" aria-label="Sort By">${[['new','Newest'],['name','Name']].map(([k,t])=>`<button type="button" data-bpby="${k}" class="${BP.by===k?'on':''}" aria-pressed="${BP.by===k}">${t}</button>`).join('')}</div>`:''}<div class="s-seg s">${seg}</div>${PREFS?`<button type="button" class="s-btn s ${w?'p':''}" data-marking aria-pressed="${w}" style="width:8.2rem">${w?'Done':'Mark Unlocked'}</button>`:''}${bpFiltered()?'<button type="button" class="s-btn s" data-bpreset>Clear Filters</button>':''}</div></div><div class="s-bd"><div class="s-wall" data-keep="wall">${out}</div></div>`;
}
function bpTabs(){
  const F=bpFound(), one=(g,t,L,pic)=>{ const n=L.filter(bpHas).length, no=!L.length; return `<button type="button" class="${pic?'':'s-gall'} ${no?'s-nil':''}" data-grp="${g}" aria-pressed="${(BP.grp||'')===g}">${pic}<span style="min-width:0"><b>${esc(t)}</b><span class="q">${scaleBar(n,L.length)}<span class="s-n"><b>${fmt(n)}</b>${no?'':` <span class="s-m">of ${fmt(L.length)}</span>`}</span></span></span></button>`; };
  return one('','All Blueprints',F,'')+BP_GROUPS.map(g=>{ const A=bpAll().filter(r=>bpGroup(r[3])===g), typ=r=>g[0]==='armour'?/Core/.test(r[4]):g[0]!=='gear'||r[3]==='Magazines & batteries', r=A.find(r=>bpHas(r)&&typ(r))||A.find(typ)||A[0]; return r?one(g[0],g[1],F.filter(r=>bpGroup(r[3])===g),bpPicOf(r)):''; }).join('');
}
// your tracked ones. What is available is a filter of the collection
function bpRail(){
  const T=bpTodo().map(x=>x[0]).concat(bpPins().map(bpRow).filter(r=>r&&bpHas(r))); if(!T.length) return '';
  return `<div class="s-plate s-rail"><div class="s-railt"><span><span>Tracked</span><b class="s-n">${fmt(T.length)}</b></span></div><div class="s-railr" data-keep="rail">${T.map(r=>bpTile(r,0,1)).join('')}</div></div>`;
}

// ---- one blueprint
// its contracts, the same ones once. The one its path takes first, then what is open, then the least rep to go
function bpWays(r){
  const seen={}, L=[], p=planOf().path[r[0]], first=p?p[0]:-1, ids=bpIds(r);
  (ids.includes(first)?[first,...ids.filter(i=>i!==first)]:ids).forEach(i=>{ const m=mrow(i), pool=poolOf(i), G=gatesOf(i), g=gainOf(i,m[MR.FAC]), miss=pool.filter(x=>bpAt(x)!=='own'), k=[m[MR.TITLE],m[MR.FAC],gateText(i),g[0],g[1],miss.length,pool.length,isOff(i)].join('|'); if(!m[MR.TITLE]) return;
    if(seen[k]){ (m[MR.SYS]||[]).forEach(s=>{ if(!seen[k].sys.includes(s)) seen[k].sys.push(s); }); return; }
    L.push(seen[k]={i,t:m[MR.TITLE],f:m[MR.FAC]||g[2]||'',sys:[...(m[MR.SYS]||[])],G,g,miss,pool,off:isOff(i),gap:Math.max(0,...G.map(x=>x[3]))}); });
  return L.sort((a,b)=>(b.i===first)-(a.i===first)||a.off-b.off||a.gap-b.gap||a.t.localeCompare(b.t));
}
// the other sizes, the other pieces of the set, or the same item in other colors
function bpFamily(r){
  const c=DATA.bp_catalog, f=(c.fams||[]).find(f=>f[2].some(x=>x[1]===r[0])), s=(c.sets||[]).find(s=>s[3].some(x=>x[1]===r[0])), rows=l=>l.map(x=>bpRow(x[1])).filter(Boolean);
  if(f&&f[2].length>1) return [f[0],rows(f[2]),x=>'S'+bpSize(x)]; if(s&&s[3].length>1) return [s[0],rows(s[3]),x=>(x[4]||'').split(' \u00b7 ').pop()];
  const base=x=>x[1].replace(/ ?".*?"/,''), v=bpAll().filter(x=>x[3]===r[3]&&base(x)===base(r)); return v.length>1?[base(r),v,null]:null;
}
const bpSys=s=>s.length>2?'All Three Systems':s.map(esc).join(', ');
const bpGates=G=>G.map(g=>`<div class="s-gate"><span class="s-cutoff">${esc(g[1])}<span class="s-m">, ${esc(facShort(g[0]))}</span></span><b class="s-n ${g[3]?'':'s-ok'}">${g[3]?`${fmt(g[2]-g[3])} <span class="s-m">of ${fmt(g[2])}</span>`:'Reached'}</b>${scaleBar(g[2]-g[3],g[2],g[3]?'est':'ok')}<i class="k"></i></div>`).join('')||'<div>No Standing Needed</div>';
const bpFit=(n,c)=>`grid-template-columns:repeat(${c},minmax(0,1fr));grid-template-rows:repeat(${Math.ceil(n/c)},minmax(5.7rem,1fr))`;
const bpGrid=(L,c,sub)=>`<div class="s-fitp ${sub&&L.every(r=>r[1].length<22)?'s-sub':''}" data-keep="pool" style="${bpFit(L.length,c)}">${L.map(r=>bpTile(r,0,sub)).join('')}</div>`;
function bpGet(r,c){
  const p=planOf().path[r[0]]; if(!c||!p) return secBox('How to Get It','','<div class="s-empty">No Contract Gives This</div>');
  // one step for each standing still missing, then the contract itself
  const ups=c.G.filter(x=>x[3]&&repOf(x[0]).runs.length).map(x=>[repOf(x[0]).runs[0],x]), coin=(f,to=f)=>f?`<button type="button" data-fac="${attrEsc(to)}" aria-label="${attrEsc(f)}" title="${attrEsc(f)}">${coinHtml(f,undefined)}</button>`:'<span></span>', one=!ups.length;
  const step=(i,a,t,sub,right)=>`<div class="s-gstep ${one?'s-lone':''}">${discHtml(i,a)}<div style="min-width:0"><b class="t">${esc(t)}</b><span class="s-m">${sub}</span></div>${right}</div>`;
  const steps=ups.map(([u,x],i)=>step(i+1,i?'':'a',mrow(u[0])[MR.TITLE],[bpSys(u[4]||[]),`+${upTo(u[1],u[2])} Rep per Run`].filter(Boolean).join(', '),`<div class="s-r"><b style="font-size:1.15rem">${plural(Math.ceil(x[3]/u[1]),'Run')}</b><div class="s-m">Until ${esc(x[1])}</div></div>`)).join('')+step(ups.length+1,one?'a':'',c.t,esc(c.f),coin(c.f,c.f&&repWay(c.i,c.f)));
  const n=c.miss.length, facts=[['New per Run',n>1?`1 to ${Math.min(3,n)}`:n],['New in the Pool',`${fmt(n)} of ${fmt(c.pool.length)}`],['Runs, Average',fmt(Math.max(1,Math.ceil((n+1)/2/(((r[7]||[]).find(x=>x[0]===c.i)||[0,1])[1]||1))))],['Rep',c.g[0]?`+${upTo(c.g[0],c.g[1])}`:'None'],...((payOf(c.i)||[])[0]?[['aUEC',fmt(payOf(c.i)[0])]]:[])];
  const gate=c.G.length===1&&c.gap&&ladder(c.G[0][0]).length?rulerSvg(c.G[0][0],c.G[0][2],bpRulW(),5):bpGates(c.G);
  return secBox('How to Get It',c.off?OFF_NOW:bpSys(c.sys),`<div class="s-get" data-keep="get"><div style="display:grid;gap:.6rem">${steps}</div><div class="s-gfact">${facts.map(([a,b])=>`<div><span>${a}</span><b class="s-n">${b}</b></div>`).join('')}</div><div style="display:grid;gap:.4rem">${gate}</div></div>`);
}
const bpCount=n=>fmt(n)+(n>15?', Open First':'');
// the rows that fit the words, by contract, faction, system or standing. Runs after every drawing of the page
function bpSift(){ const f=$('#bpC'); if(!f) return; const W=BP.cq.trim().toLowerCase().split(/\s+/).filter(Boolean), R=[...document.querySelectorAll('.s-ctr[data-way]')]; let n=0; R.forEach(r=>{ const on=W.every(w=>r.textContent.toLowerCase().includes(w)); r.style.display=on?'':'none'; n+=on; }); const c=$('#bpCn'), box=R[0]&&R[0].parentNode; if(c) c.textContent=W.length?`${fmt(n)} of ${fmt(R.length)}`:bpCount(R.length); if(box){ let e=box.querySelector('.s-empty'); if(!n&&!e) box.insertAdjacentHTML('beforeend','<div class="s-empty">Nothing Found</div>'); else if(n&&e) e.remove(); } }
document.addEventListener('input',e=>{ if(e.target.id==='bpC'){ BP.cq=e.target.value; bpSift(); } });
function bpDetail(){
  const r=bpRow(BP.key), C=bpWays(r), c=C.find(x=>x.i===BP.way)||C[0], own=bpAt(r)==='own', fam=bpFamily(r), st=bpStatus(r,1), maker=((DATA.bp_catalog.meta||{})[r[0]]||[])[2], armour=bpGroup(r[3])[0]==='armour';
  const what=[esc(capWords(armour?(r[4]||r[3]).split(' \u00b7 ').reverse().join(', '):bpType(r)||r[3])),bpSize(r)!=null&&`Size ${bpSize(r)}`,maker&&esc(maker)].filter(Boolean).join(', ');
  const steps=fam?(fam[2]?`<div class="s-ladd">${fam[1].map(x=>`<button type="button" class="${bpAt(x)==='own'?'s-ok':bpGone(x)?'s-none':''}" data-pick="${attrEsc(x[0])}" ${x===r?'aria-current="true"':''} title="${attrEsc(x[1])}">${esc(fam[2](x))}</button>`).join('')}</div>`:`<span class="s-m">${esc(fam[0])}, <b style="color:var(--tx)">${fmt(fam[1].filter(x=>bpAt(x)==='own').length)}</b> of ${fmt(fam[1].length)} Unlocked</span>`):'<span></span>';
  const stage=`<div class="s-bstage"><div class="hd"><div><div class="nm ${r[1].length>26?'long':''}">${esc(r[1])}</div><span class="s-m">${what}</span></div><div class="bt">${SECTIONS.items&&r[2]&&!((DATA.bp_catalog||{}).nospec||[]).includes(r[0])?`<button type="button" class="s-btn s" data-item="${attrEsc(r[2])}">Specs</button>`:''}${PREFS&&!r[5]&&!bpProven(r)?`<button type="button" class="s-btn s" data-have="${attrEsc(r[0])}" aria-pressed="${own}">${own?'<span class="s-ok">Marked</span>':'Mark Unlocked'}</button>`:''}<span class="s-nslot">${trackBtn(r[0])}${bpGone(r)?'':(on=>`<button type="button" class="s-btn s ${on?'p':''}" data-next="${attrEsc(r[0])}" ${on?'':'disabled title="Track It First"'}>What\u2019s Next&ensp;\u203a</button>`)(bpPins().includes(r[0]))}</span></div></div><div class="s-b3">${picHtml('item',r[2],{sil:bpSil(r[3],r[4]),now:1,s:960})}</div><div class="ft">${steps}<b class="${st[0]}">${st[1]}</b></div></div>`;
  // many contracts: a search over them
  const list=(C.length<30?'':`<div style="flex:none;padding:.1rem 0 .45rem">${findBox('bpC','Search in Contracts',BP.cq)}</div>`)+`<div class="s-scroll" data-keep="list" style="flex:1">${C.map(x=>`<button type="button" class="s-row s-ctr ${x===c&&C.length>1?'s-sel':''}" data-way="${x.i}" data-waykey="${attrEsc(r[0])}" aria-pressed="${x===c}">${x.f?coinHtml(x.f,undefined):'<span></span>'}<div style="min-width:0"><b>${esc(x.t)}</b><small>${[x.f&&esc(facShort(x.f)),bpSys(x.sys),x.G.length&&esc(x.G.map(g=>g[1]).join(' and '))].filter(Boolean).join(', ')}</small></div><div><b class="${x.off?'s-m':x.gap?'':'s-key'}">${x.off?OFF_NOW:x.gap?`${fmt(x.gap)} Rep to Go`:'Available'}</b><small>${(payOf(x.i)||[])[0]?`${fmt(payOf(x.i)[0])} aUEC, `:''}${x.miss.length?`${fmt(x.miss.length)} of ${fmt(x.pool.length)} New`:'Pool Complete'}</small></div></button>`).join('')}</div>`;
  const same=()=>bpAll().filter(x=>x!==r&&x[3]===r[3]&&(armour?x[4]===r[4]:bpType(x)===bpType(r))&&bpAt(x)!=='none').map((x,i)=>[x,['open','rep','off','own'].indexOf(bpAt(x)),bpSize(x)===bpSize(r)?0:1,i]).sort((a,b)=>a[2]-b[2]||a[1]-b[1]||a[3]-b[3]).slice(0,9).map(x=>x[0]);
  if(own){
    const F=fam?fam[1].slice(0,12):same(), miss=c?c.miss:[], tab=BP.tab||(miss.length?'miss':'list');
    const pool=C.length?`<section class="s-sec"><div class="s-hd"><h2>${tab==='miss'?'Still Missing in Its Pool':'Contracts'}${tab!=='miss'&&C.length>15?', Open First':''}</h2><div class="s-seg s"><button type="button" data-bptab="miss" class="${tab==='miss'?'on':''}">Pool ${fmt(miss.length)}</button><button type="button" data-bptab="list" class="${tab==='miss'?'':'on'}">Contracts ${fmt(C.length)}</button></div></div><div class="s-bd">${tab==='miss'?(miss.length?bpGrid(miss,miss.length<5?2:miss.length<7?3:miss.length<13?4:6,1):'<div class="s-empty">Pool Complete</div>'):list}</div></section>`:'';
    return `<div class="s-one1 s-own2">${stage}${recipeBox(r)||secBox('Recipe','','<div class="s-empty">No Recipe</div>')}</div><div class="s-low2 ${pool&&F.length?'':'s-solo'}">${F.length?secBox(fam?esc(fam[0]):'Same Type',fam?`${fmt(fam[1].filter(x=>bpAt(x)==='own').length)} of ${fmt(fam[1].length)} Unlocked`:'',bpGrid(F,!pool?Math.min(6,Math.max(4,F.length)):F.length<5?2:F.length<7?3:4,1)):''}${pool}</div>`;
  }
  const P=c?c.pool.slice().sort((a,b)=>(b===r)-(a===r)||(bpAt(a)==='own')-(bpAt(b)==='own')||a[1].localeCompare(b[1])):[], n=P.length, S=c?[]:same(), solo=C.length<2;
  const low=c?secBox('In the Same Pool',`${fmt(c.miss.length)} of ${fmt(n)} New`,bpGrid(P,solo?Math.max(5,Math.min(9,n)):n<7?3:n<13?6:7))+(solo?'':secBox('All Contracts for It',`<span id="bpCn">${bpCount(C.length)}</span>`,list)):S.length?secBox('Same Type','',bpGrid(S,Math.max(6,S.length),1)):'';
  return `<div class="s-one1">${stage}${bpGet(r,c)}</div><div class="s-low2 ${solo?'s-solo':''}">${low}</div>${recipeBox(r)}`;
}

// its model in the stage, where the Catalog has one. Armor starts as the picture: on the figure one piece is small
function bp3d(r){ const box=$('.s-b3'); if(!box||!r||!r[2]||typeof shPlace!=='function'||location.protocol==='file:') return;
  itLoad().then(()=>{ if(!IT.d||!box.isConnected) return; const cls=String(r[2]).toLowerCase(), q=IT.d.by[cls]; if(!q||q.k==='ship') return; shPlace(box,q.x.k==='armor'?q.c:cls,r[1],{},{tag:cls,own:true,...(q.x.k==='armor'?{wait:true,whole:q.x.slot==='undersuit',set:itSetWord(IT.d.sets=IT.d.sets||itSets(IT.d.list),q.x.slot,cls,r[1]),wear:solo=>solo?[cls]:itWear(IT.d.sets,q.x.slot,cls,r[1])}:{skins:[[q.c,q.n],...q.sk]})}); }).catch(()=>{}); }
// ---- the page
let bpSig='';
function secBlueprints(){
  if(!DATA.bp_catalog||!DATA.missions){ $('#content').innerHTML=`<div class="s-page">${headBox('Blueprints')}${NO_DATA}</div>`; return; }
  if(!bpRow(BP.key)) BP.key=null;
  const one=BP.key!=null, sig=one?BP.key:'all', keep={}; if(sig===bpSig) document.querySelectorAll('#content [data-keep]').forEach(e=>{ keep[e.dataset.keep]=[e.scrollTop,e.scrollLeft]; }); else if(!one) keep.rail=[0,BP.rail]; bpSig=sig;
  $('#content').innerHTML=`<div class="s-page s-bpt s-bpp">${pageHead({back:one?backLink(bpBackTo(),'data-bpback'):'',h:'Blueprints',st:ownErr?`<span class="s-err" role="alert">${esc(ownErr)}</span>`:listNote(),find:findBox('bpQ','Search in Blueprints',BP.q),rt:(PREFS?'<button type="button" class="s-btn" data-ownlist>Import List</button>':'')})}${one?'':bpRail()}`+
    (one?bpDetail():`<div class="s-gtabs" id="bpTabs">${bpTabs()}</div><section class="s-sec s-board" id="bpBoard">${bpBoard()}</section>`)+'</div>';
  document.querySelectorAll('#content [data-keep]').forEach(e=>{ const k=keep[e.dataset.keep]; if(k){ e.scrollTop=k[0]; e.scrollLeft=k[1]; } });
  if(one){ bpSift(); bp3d(bpRow(BP.key)); }
  $('#bpQ').oninput=e=>{ BP.q=e.target.value; BP.top=0;
    if(BP.key!=null){ const at=e.target.selectionStart; BP.key=null; redraw(); const q=$('#bpQ'); q.focus({preventScroll:true}); try{ q.setSelectionRange(at,at); }catch(x){} } else bpDraw(); };
}
function bpDraw(){ $('#bpTabs').innerHTML=bpTabs(); $('#bpBoard').innerHTML=bpBoard(); }
function bpBack(){
  if(BP.from&&SECTIONS[BP.from]){ const to=BP.from; BP.from=''; gotoSec(to); return; }
  const k=BP.key; BP.key=null; redraw(); scrollTo(0,BP.page); const w=$('.s-board .s-wall'); if(w) w.scrollTop=BP.top; const b=$(`.s-board [data-pick="${CSS.escape(k)}"]`)||$('#bpQ'); if(b) b.focus({preventScroll:true});
}
function bpPick(k){ const w=$('.s-board .s-wall'), had=BP.key!=null; if(!had) BP.from=''; if(w) Object.assign(BP,{top:w.scrollTop,page:scrollY,rail:($('#content [data-keep="rail"]')||{}).scrollLeft||0}); Object.assign(BP,{key:k,had:null,tab:'',way:null,cq:''}); redraw(); scrollTo(0,0); const b=!had&&$('[data-bpback]'); if(b) b.focus({preventScroll:true}); }
document.addEventListener('click',e=>{   // the menu and the links to all blueprints open the collection
  const x=e.target.closest('[data-sec="blueprints"],[data-goto="blueprints"]'); if(!x) return; BP.from=''; if(section==='blueprints'||x.dataset.goto) BP.key=null; if(x.dataset.goto) bpReset();
},true);
document.addEventListener('change',e=>{ const k=e.target.dataset&&e.target.dataset.bpsel; if(!k) return; BP[k]=e.target.value; BP.top=0; $('#bpBoard').innerHTML=bpBoard(); const s=$(`[data-bpsel="${k}"]`); if(s) s.focus({preventScroll:true}); });
document.addEventListener('keydown',e=>{ if(e.key==='Escape'&&!e.defaultPrevented&&section==='blueprints'&&BP.key!=null&&!document.querySelector('.modal-back.on,.modal-back.open')&&!/^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName||'')) bpBack(); });
document.addEventListener('click',e=>{
  if(section!=='blueprints') return; const t=k=>{ const x=e.target.closest(k); return x&&x.dataset; }, again=q=>{ bpDraw(); const b=$(q); if(b) b.focus({preventScroll:true}); }; let d;
  if(d=t('[data-pick]')) bpPick(d.pick);
  else if(d=t('[data-grp]')){ Object.assign(BP,{grp:d.grp||null,type:'',size:'',top:0}); again(`#bpTabs [data-grp="${d.grp}"]`); }
  else if(d=t('[data-mode]')){ BP.mode=d.mode; BP.top=0; again(`[data-mode="${d.mode}"]`); }
  else if(d=t('[data-bpby]')){ BP.by=d.bpby; BP.top=0; again(`[data-bpby="${d.bpby}"]`); }
  else if(d=t('[data-bptab]')){ BP.tab=d.bptab; redraw(); const b=$(`[data-bptab="${d.bptab}"]`); if(b) b.focus({preventScroll:true}); }
  else if(t('[data-bpback]')) bpBack();
  else if(t('[data-bpreset]')){ bpReset(); $('#bpQ').value=''; again('#bpQ'); }
  else if(t('[data-marking]')){ BP.had=BP.had?null:new Set(bpAll().filter(r=>bpAt(r)==='own').map(r=>r[0])); ownDraw(); const b=$('[data-marking]'); if(b) b.focus({preventScroll:true}); }
  else if(d=t('[data-mark]')) bpMark([d.mark],!bpMarks()[d.mark]);
  else if(d=t('[data-have]')) bpMark([d.have],!bpMarks()[d.have]);
  else if(t('[data-ownlist]')) ownList();
});
"""
