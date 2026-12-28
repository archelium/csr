"""The redesigned pages of the dashboard: Overview, What's Next, Blueprints, Reputation, Ships and Ship.
Styling and script, on top of sc_csr_steel.py. The data comes from sc_csr_data.py (DATA.csr and the
"csr" block of each account) and from sc_stats' own numbers."""

PAGES_CSS = r"""
/* ==== overview ==== */
.s-ov{display:grid;grid-template-rows:minmax(0,1fr) 8.1rem auto;height:100vh;min-height:52rem;background:var(--hall);position:relative}
.s-ov .top{position:absolute;left:1.9rem;right:1.9rem;top:1.6rem;display:flex;justify-content:space-between;gap:1rem;z-index:2;pointer-events:none}.s-ov .top>*{pointer-events:auto}
.s-ov .s-who{display:flex;gap:1rem;align-items:center}.s-ov .s-who b,.s-ov .played b{font-size:1.5rem;display:block;line-height:1.3}.s-ov .played{text-align:right;white-space:nowrap}.s-ov .rtop{display:flex;gap:1.4rem;align-items:flex-start}
.s-av{width:3.7rem;height:3.7rem;border-radius:50%;flex:none;display:grid;place-items:center;overflow:hidden;color:var(--lb);background:var(--slot);box-shadow:0 0 0 2px var(--cut),0 0 0 3px var(--dm),0 .4rem .7rem rgba(0,0,0,.5)}
.s-av img{width:100%;height:100%;object-fit:cover}.s-av svg{width:1.6rem;height:1.6rem}
.s-ov .scene{position:relative;min-height:0}.s-ov .scene>svg{position:absolute;inset:0;width:100%;height:100%}.s-ov .scene [data-ship]{cursor:pointer}.s-ov .scene text{fill:var(--lb)}.s-ov .scene .t{fill:var(--tx);font-weight:var(--w-strong)}
.s-ov .scene [data-ship]:hover .t{fill:var(--g1)}.s-ov .scene .miss{fill:var(--sil);opacity:.75}.s-ov .scene .got .miss{display:none}
.s-ov .hours{padding:.2rem 1.9rem .7rem;display:flex}
.s-band{padding:.85rem 1.9rem 1rem;display:grid;grid-template-columns:minmax(0,1.17fr) minmax(0,1fr);gap:1.05rem;background:var(--band);box-shadow:0 -1px 0 var(--cut),inset 0 1px 0 var(--hi)}
.s-band .s-hd{height:2rem}.s-band .s-bd{padding:.65rem .8rem .7rem;justify-content:space-between;min-height:12.4rem}
.s-rings{display:flex;justify-content:space-around;margin:auto 0}
.s-ring{text-align:center!important;flex:1;min-width:0;white-space:nowrap;font-size:.9rem;font-weight:var(--w-strong)!important;line-height:1.3;border:0;padding:0;border-radius:.3rem;color:var(--tx)}
.s-ring small{display:block;font-weight:var(--w-text);color:var(--lb);font-size:.8rem;overflow:hidden;text-overflow:ellipsis}.s-ring .s-coin{width:6.6rem;margin:0 auto .3rem}.s-ring:hover .s-coin{filter:brightness(1.18)}
.s-tiles{display:grid;grid-template-columns:repeat(4,1fr);gap:.6rem}
.s-tile{display:flex;flex-direction:column;min-width:0;border:0;padding:0;color:inherit}.s-tile .s-slot{height:4.5rem;flex:none;align-self:stretch}
.s-tile>span:last-child{font-size:.82rem;text-align:center;padding-top:.25rem;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;align-self:stretch}.s-tile:hover .s-slot{outline:1px solid var(--accent-text)}
.s-next{margin-top:.6rem;display:flex;gap:.9rem;align-items:center;min-height:3.3rem;padding:.4rem .5rem;font-size:1.05rem;border-radius:.35rem;background:var(--raise);box-shadow:inset 0 1px 0 var(--hi),0 0 0 1px var(--cut),0 .3rem .5rem rgba(0,0,0,.35)}
.s-next .s-slot{width:6.4rem;height:2.5rem;flex:none}.s-next .s-btn{margin-left:auto}.s-next>div{min-width:0}
/* ==== what's next ==== */
.s-hero{display:grid;grid-template-columns:21.5rem minmax(0,1fr);gap:1.6rem;padding:.8rem}.s-hero .s-slot{height:10.8rem;background:var(--stage)}
.s-hero .nm{font-size:3rem;font-weight:var(--w-strong);line-height:1.05;margin-top:-.6rem}
.s-cards{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:.9rem}
.s-trk{display:grid;grid-template-columns:6.9rem minmax(0,1fr) auto;gap:.7rem;align-items:center;padding:.6rem .8rem .6rem .6rem;white-space:nowrap;border:0;text-align:left;font:inherit;color:inherit}
button.s-trk{cursor:pointer}button.s-trk:hover{filter:brightness(1.1)}.s-trk .s-slot{height:4.5rem}.s-trk b{font-size:1.1rem;display:block}.s-trk>div{min-width:0}.s-trk .s-coin{width:3rem}
.s-mis{flex:1 1 auto;min-height:14.6rem}
.s-route.t{grid-template-columns:minmax(0,1fr)}.s-route.t .s-stops{grid-template-columns:repeat(4,minmax(0,1fr))}.s-misg{display:grid;grid-template-columns:minmax(0,1.15fr) minmax(0,1fr);gap:.9rem;flex:1 1 14.6rem;min-height:14.6rem}.s-misg>*{min-height:0;min-width:0}.s-gat .s-bd{min-height:0;display:flex;flex-direction:column}.s-gatl{overflow:hidden auto;flex:1;min-height:0;margin:-.3rem -.6rem;padding:0 .6rem}
.s-gr{grid-template-columns:1.25rem minmax(0,1fr) auto;gap:.75rem;min-height:2.6rem;width:100%;box-sizing:border-box;padding:.15rem .2rem}.s-gn{min-width:0;text-align:left}.s-gn b{display:block}.s-gn small{display:block;color:var(--lb);font-size:.82rem}.s-got b{color:var(--lb)}.s-minego{height:1.8rem;padding:0 .9rem;margin:-.4rem -.4rem -.4rem .9rem;font-size:.9rem}
.s-gbox{width:1.2rem;height:1.2rem;border-radius:.22rem;background:var(--wellbg);box-shadow:var(--well);display:inline-flex;align-items:center;justify-content:center;flex:none}.s-gbox svg{width:.8rem;height:.8rem;fill:none;stroke:var(--ok);stroke-width:2}
.s-rcp{display:grid;grid-template-columns:repeat(auto-fit,minmax(13.5rem,1fr));gap:.6rem}.s-rcp>*{all:unset;box-sizing:border-box;display:grid;grid-template-columns:minmax(0,1fr) auto;gap:.65rem;align-items:center;padding:.4rem .75rem;border-radius:.35rem;background:var(--wellbg);box-shadow:var(--well);min-width:0}.s-rcp>button{grid-template-columns:1.2rem minmax(0,1fr) auto;cursor:pointer}.s-rcp>button:hover b{color:var(--tx)}.s-rcp>button:focus-visible{outline:2px solid var(--ac);outline-offset:1px}
.s-rcp .s-gbox{background:var(--panel)}
@media(max-width:900px){.s-misg{grid-template-columns:minmax(0,1fr);flex:none}.s-gatl{max-height:26rem}}
.s-route{display:grid;grid-template-columns:10.2rem minmax(0,1fr);gap:1.5rem;flex:1;align-items:center}
.s-stops{display:grid;grid-template-columns:repeat(6,minmax(0,1fr));margin-top:.8rem}.s-stops>div{position:relative;padding:2.4rem .5rem 0 0;min-width:0}.s-stops em{position:absolute;left:0;top:.55rem}
.s-stops .ln{position:absolute;left:1.9rem;right:.3rem;top:1.28rem;height:.26rem;background:linear-gradient(var(--g1),var(--g3));box-shadow:0 0 0 1px var(--cut)}.s-stops .ln.a{background:linear-gradient(#ffd595,#e09a2c)}
.s-stops .km{position:absolute;left:2rem;right:.3rem;top:-.05rem;text-align:center;font-size:.86rem;white-space:nowrap}.s-stops b,.s-stops small{display:block;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.s-stops small{color:var(--lb);font-size:.86rem}
.s-need{grid-template-columns:2.4rem 11rem minmax(7rem,.8fr) 9rem 4rem minmax(0,1.7fr) 11rem;gap:.9rem;padding:.2rem 0;width:100%}.s-need .s-coin{width:2.4rem}
.s-kinds{display:grid;grid-template-columns:repeat(5,1fr);gap:.8rem;margin-top:.9rem}.s-kinds .s-slot{height:5.6rem}.s-kinds .s-tile b{margin-top:.45rem}.s-kinds .s-tile small{font-size:.86rem;color:var(--lb)}
/* ==== blueprints ==== */
.s-bpl{display:grid;grid-template-columns:25rem minmax(0,1fr);height:calc(100vh - 5.8rem);min-height:49rem;gap:.7rem}.s-bpl>.s-col{gap:.7rem}
.s-tr{grid-template-columns:5.4rem minmax(0,1fr) auto;gap:.8rem;padding:.3rem .7rem .3rem .5rem;margin:0 -.5rem;width:calc(100% + 1rem)}.s-tr .s-slot{height:2.5rem}.s-tr .v{font-size:1.05rem;min-width:3.6rem;text-align:right}
.s-scroll{overflow:auto;min-height:0}
.s-cat{grid-template-columns:3.2rem minmax(0,8.5rem) minmax(0,1fr) 5.4rem;gap:.7rem;padding:.12rem .5rem;margin:0 -.5rem;width:calc(100% + 1rem)}.s-cat .s-slot{height:1.65rem}
.s-pool{display:grid;grid-template-columns:repeat(4,1fr);grid-auto-rows:minmax(4.3rem,5.5rem);gap:.5rem .55rem;flex:1;overflow:auto;min-height:0;margin:-3px;padding:3px}
.s-pool .s-slot{height:auto;flex:1;min-height:2.3rem}.s-pool .s-tile>span:last-child{font-size:.8rem}.s-sz{position:absolute;right:.3rem;top:.2rem;font-size:.72rem}.s-chk{position:absolute;left:.3rem;top:.3rem;width:.75rem;height:.75rem}
.s-me .s-slot{outline:2px solid var(--accent-hi);outline-offset:-1px}
.s-id{display:grid;grid-template-columns:minmax(0,1fr) 19rem;gap:1.2rem;padding:.75rem .75rem .75rem 1.2rem;flex:none}.s-id .nm{font-size:2.4rem;font-weight:var(--w-strong);line-height:1.1;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.s-id .s-slot{height:7.4rem}.s-rul text{fill:var(--lb)}.s-rul .t{fill:var(--tx);font-weight:var(--w-strong)}
.s-wall{display:grid;grid-template-columns:repeat(auto-fill,minmax(8.4rem,1fr));gap:.7rem .6rem;overflow:auto;flex:1;min-height:0;align-content:start;padding:3px;margin:0 -3px}.s-wall .s-slot{height:5.4rem}
.s-wall h3{grid-column:1/-1;margin:.5rem 0 0;font-size:.94rem;display:flex;gap:.7rem}.s-wall h3:first-child{margin:0}.s-wall h3 span{color:var(--lb);font-weight:var(--w-text)}
.s-own{position:relative;flex:none;height:1.9rem;width:5.6rem;display:flex}.s-own .s-btn{width:5.6rem;padding:0}.s-own [data-have]{position:absolute;right:0;top:2.2rem}.s-own [aria-pressed="true"]{color:var(--ok)}.s-own [data-track][aria-pressed="true"]{color:inherit}
@media(max-width:900px){.s-id:has([data-have]) .s-f4{margin-top:1.1rem}}
.s-box{position:absolute;left:.3rem;top:.3rem;width:1.15rem;height:1.15rem;border-radius:.22rem;background:var(--wellbg);box-shadow:var(--well);display:grid;place-items:center}.s-box svg{width:.8rem;height:.8rem}.s-mk[disabled]{cursor:default}.s-mk[disabled] .s-box{opacity:.55}.s-mk[disabled]:hover .s-slot{outline:0}
.s-imp{width:min(44rem,calc(100vw - 2rem));max-height:calc(100vh - 3rem);text-align:left}.s-imp .s-bd{padding:1rem 1.2rem 1.1rem;overflow:auto}.s-imp textarea{height:15rem;padding:.6rem .8rem;resize:none;line-height:1.5}.s-imp .n3{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:.8rem;margin-bottom:.9rem}.s-imp .n3>div{padding:.55rem .9rem}.s-imp .n3 b{font-size:1.9rem;line-height:1.1}
.s-imp .two{display:grid;grid-template-columns:minmax(0,1.2fr) minmax(0,1fr);gap:1.4rem}.s-imp h2{font-size:1.05rem;margin:0 0 .3rem}.s-imp .ls{height:14.2rem;overflow:auto}.s-imp .ls>*{min-height:2.35rem;width:100%;text-align:left}.s-imp .nw{grid-template-columns:3rem minmax(0,1fr) auto;gap:.7rem}.s-imp .nw .s-slot{height:1.85rem}.s-imp .nw .s-box{position:static}.s-imp .un{grid-template-columns:minmax(0,1fr) auto;gap:.6rem}.s-imp .ft{display:flex;align-items:center;gap:.6rem;margin-top:1rem}.s-imp .ft .s-err{margin-right:auto}
@media(max-width:700px){.s-imp .two{grid-template-columns:minmax(0,1fr)}.s-imp .ls{height:auto;max-height:12rem}}
/* ==== reputation ==== */
.s-rep{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.04fr);gap:.7rem;flex:1}
.s-facs{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));grid-auto-rows:1fr;gap:.2rem;flex:1}.s-facs .s-ring{padding:.2rem 0 .1rem}.s-facs .s-ring .s-coin{width:3.5rem;margin:0 auto}.s-facs .s-ring{line-height:1.2}.s-facs .off{font-weight:var(--w-text)!important;color:var(--lb)}
.s-facs .s-sel{box-shadow:0 0 0 2px var(--accent-hi)!important}
.s-rh{display:grid;grid-template-columns:6.6rem minmax(0,1fr);gap:1.2rem;padding:.9rem 1.1rem;align-items:center}.s-rh .big{font-size:2.2rem;font-weight:var(--w-strong);line-height:1.1}
.s-st{grid-template-columns:1.3rem minmax(0,1fr) 5rem 3.5rem 7rem 2.2rem;gap:.7rem;padding:.22rem .7rem;margin:0 -.7rem}
.s-err{color:var(--bad);font-size:.86rem;min-height:1.1rem}
/* ==== ships ==== */
.s-ships{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));grid-auto-rows:minmax(12.6rem,1fr);gap:.8rem;flex:1}
.s-ship{all:unset;box-sizing:border-box;cursor:pointer;border-radius:.42rem;position:relative;background:var(--tile0);box-shadow:inset 0 1px 0 var(--hi),var(--drop);display:grid;grid-template-rows:minmax(0,1fr) auto;overflow:hidden;min-height:0;min-width:0}
.s-ship:hover,.s-ship:focus-visible{outline:2px solid var(--accent)}.s-ship .im{position:relative;min-height:0;margin:.5rem .9rem 0}.s-ship .im::before{content:"";position:absolute;left:8%;right:8%;bottom:.1rem;height:.9rem;background:radial-gradient(closest-side,rgba(0,0,0,.6),transparent)}
.s-ship .s-pic>img{max-width:100%;max-height:100%;width:100%;height:calc(100% - .45rem);margin:0;object-position:50% 100%}
.s-ship .cp{padding:.45rem .9rem .55rem;background:var(--plate);box-shadow:0 -1px 0 var(--cut),inset 0 1px 0 var(--hi)}.s-ship .l1{display:flex;justify-content:space-between;align-items:baseline;gap:.6rem;font-size:1rem}.s-ship .l1 b{font-size:1.25rem;white-space:nowrap}
.s-ship .l1>span{font-weight:var(--w-strong)}.s-ship small{font-size:.82rem;color:var(--lb);font-weight:var(--w-text)}.s-ship .l2{display:flex;justify-content:space-between}.s-ship .s-scale{height:.3rem;margin-top:.35rem}
.s-ship.big{grid-column:span 2;grid-row:span 2}.s-ship.big .im{margin:1.1rem 1.6rem 0}.s-ship.big .im::before{height:1.8rem}.s-ship.big .cp{padding:.7rem 1.3rem .85rem}.s-ship.big .l1{font-size:1.8rem}.s-ship.big .l1 b{font-size:2.3rem}.s-ship.big small{font-size:.92rem}
/* ==== ship ==== */
.s-one{display:grid;grid-template-columns:16rem minmax(0,1fr) 15.5rem;gap:1rem;padding:1.2rem 1.4rem;background:var(--hangar);flex:1.5;min-height:24rem}
.s-one .nm{font-size:3rem;font-weight:var(--w-strong);line-height:1.1;overflow-wrap:anywhere}.s-one .nm.long{font-size:2.1rem}.s-one .hh{font-size:5rem;font-weight:var(--w-strong);line-height:1;margin-top:1rem}.s-one .hh span{font-size:2rem;color:var(--lb);font-weight:var(--w-text)}
.s-k3{display:flex;margin-top:1.2rem;white-space:nowrap;font-size:.92rem}.s-k3>div{padding:0 .8rem;border-left:1px solid var(--rule);box-shadow:inset 1px 0 0 var(--hi2)}.s-k3>div:first-child{padding-left:0;border:0;box-shadow:none}.s-k3 b{display:block;font-size:1.85rem;line-height:1.15}.s-k3 i{display:block;font-style:normal;font-size:.82rem;color:var(--lb)}
.s-one .pic{position:relative}.s-one .pic .s-pic{bottom:2.6rem}.s-one .pic .s-pic>img{max-width:100%;max-height:100%}.s-one .pic::before{content:"";position:absolute;left:12%;right:12%;bottom:2rem;height:2.2rem;background:radial-gradient(closest-side,rgba(0,0,0,.6),transparent)}
.s-dim{position:absolute;left:14%;right:14%;bottom:.3rem;display:flex;align-items:center;gap:.6rem;font-size:.9rem;color:var(--ac)}.s-dim::before,.s-dim::after{content:"";flex:1;height:.55rem;background:linear-gradient(var(--g2),var(--g2)) 0 50%/100% 1px no-repeat}.s-dim::before{border-left:1px solid var(--g2)}.s-dim::after{border-right:1px solid var(--g2)}
.s-red{display:inline-grid;place-items:center;height:1.25rem;min-width:1.25rem;padding:0 .3rem;box-sizing:border-box;border-radius:.7rem;border:1.5px solid var(--bad);color:var(--bad);font-size:.78rem;line-height:1;vertical-align:middle}
.s-gap{position:relative;height:1.2rem;margin-top:.4rem}.s-gap>div{position:absolute;top:0;bottom:0;border-radius:2px;background:repeating-linear-gradient(115deg,var(--g4) 0 1px,transparent 1px .5rem),var(--wellbg);box-shadow:var(--well);display:grid;place-items:center;overflow:hidden}.s-gap span{background:var(--panel2);padding:0 .8rem;font-size:.84rem;color:var(--lb);white-space:nowrap}
.s-fl{grid-template-columns:4rem 2.9rem minmax(0,1fr) 1rem 2.9rem minmax(0,1.3fr) auto;gap:.6rem;padding:.22rem 0}.s-fl .s-slot{height:1.8rem}.s-ls{grid-template-columns:1.9rem 7rem minmax(0,1fr) auto;gap:.6rem;padding:.22rem 0;min-height:2.3rem}
.s-four{height:9.4rem;overflow:auto;display:flex;flex-direction:column}
@media(max-width:900px){.s-ov{height:auto;min-height:0;grid-template-rows:auto 9rem auto}.s-ov .scene{aspect-ratio:1240/640;margin-top:7rem}.s-ov .rtop{flex-direction:column-reverse;align-items:flex-end;gap:.4rem}.s-ov .hours,.s-band{padding-left:.9rem;padding-right:.9rem}.s-ov .top{left:.9rem;right:.9rem;top:.8rem}
  .s-band,.s-hero,.s-bpl,.s-rep,.s-one,.s-id{grid-template-columns:minmax(0,1fr);height:auto;min-height:0}.s-cards,.s-kinds,.s-two{grid-template-columns:minmax(0,1fr)!important}.s-ships{grid-template-columns:repeat(2,minmax(0,1fr))}.s-one .pic{height:18rem}.s-f4{flex-wrap:wrap;gap:.6rem 0}
  .s-route{grid-template-columns:minmax(0,1fr)}.s-stops,.s-route.t .s-stops{grid-template-columns:repeat(3,minmax(0,1fr));row-gap:.8rem}.s-need{grid-template-columns:2.4rem minmax(0,1fr) 4rem}.s-need>:nth-child(n+3):not(:nth-child(5)){display:none}.s-wall,.s-pool{max-height:70vh}.s-facs{grid-template-columns:repeat(3,minmax(0,1fr))}.s-sec{overflow-x:auto}}
"""

PAGES_JS = r"""
// ==== the redesigned pages ====
const csrOf=()=>A().csr||{}, planOf=()=>csrOf().plan||{rep:{},path:{},counted:[0,0]}, shipsOf=()=>csrOf().ships||{list:[]};
const MR={TITLE:1,FAC:2,STAND:4,THR:5,REP:6,GAINS:7,SYS:9,MORE:11};
const mrow=i=>DATA.missions.rows[i];
// switched off in the game's files, the blueprint is known for it all the same
const isOff=i=>!!(mrow(i)[MR.MORE]||{}).nr, OFF_NOW='Not in Game Now';
// every standing a contract asks for: [faction, standing, its rep, rep still missing]. In 5.0 often the guild's too
function gatesOf(i){
  const m=mrow(i), also=(m[MR.MORE]||{}).also||[], g=m[MR.THR]>0?[[m[MR.FAC]||gainOf(i,'')[2]||'',m[MR.STAND],m[MR.THR]]]:[];
  return g.concat(also.filter(x=>x[2]>0)).map(([f,s,q])=>[f,s,q,Math.max(0,q-repOf(f).have)]);
}
const gateOf=p=>gatesOf(p[0]).find(g=>g[0]===p[2]&&g[3])||[p[2],'',0,p[1]];       // the one a path waits for
const gateText=i=>gatesOf(i).map((g,k)=>k?`${g[1]}, ${facShort(g[0])}`:g[1]).join(' and ');
const upTo=(a,b)=>a===b?fmt(a):`${fmt(a)} to ${fmt(b)}`;
const dayShort=s=>{ const p=(s||'').slice(0,10).split('-'); return p.length===3?`${MON[p[1]-1]} ${+p[2]}`:''; };
const dayLong=s=>s?`${dayShort(s)}, ${s.slice(0,4)}`:'';
const inScope=p=>current==='all'||(isEra(current)?inEra(current,p):p===current);
const plural=(n,w)=>`${fmt(n)} ${w}${n===1?'':'s'}`;
const capWords=s=>String(s||'').replace(/(^|[ (])([a-z])/g,(m,a,b)=>a+b.toUpperCase());
const redraw=()=>{ const y=scrollY; SECTIONS[section].fn(view()); scrollTo(0,y); };
const NO_DATA='<div class="s-empty">Mission data is missing. Open Settings, Online Data and update.</div>';
// says so when the contract list is older than the patch you play, else nothing
function listNote(){
  const w=String((DATA.missions||DATA.bp_catalog||{}).version||'').split('.').slice(0,2).join('.'), num=s=>{ const m=/^(\d+)\.(\d+)/.exec(s||''); return m?m[1]*1000+ +m[2]:0; }, last=(A().order||[]).reduce((a,k)=>num(k)>num(a)?k:a,'');
  return num(w)&&num(last)>num(w)?`Contracts From ${esc(w)}, New Ones From ${esc(last)} Are Missing`:'';
}

// ---- blueprints: groups, names, silhouettes, what you own and track
const BP_GROUPS=[['armour','Armour',['Armor','Flight suits']],['comp','Ship Components',['Ship components']],['fps','FPS Weapons',['FPS weapons']],['sw','Ship Weapons',['Ship weapons']],['gear','Magazines & Gear',null]];
const bpGroup=cat=>BP_GROUPS.find(g=>g[2]&&g[2].includes(cat))||BP_GROUPS[4];
const bpAll=()=>(DATA.bp_catalog||{}).rows||[];
let bpIndex=null, bpPools=null;
const bpRow=k=>{ if(!bpIndex){ bpIndex={}; bpAll().forEach(r=>{ bpIndex[r[0]]=r; }); } return bpIndex[k]; };
// every blueprint a contract can give
const poolOf=i=>{ if(!bpPools){ bpPools={}; bpAll().forEach(r=>(r[7]||[]).forEach(x=>{ if(typeof x[0]==='number'&&x[1]>0) (bpPools[x[0]]=bpPools[x[0]]||[]).push(r); })); } return bpPools[i]||[]; };
const bpSize=r=>{ const m=/\bS(\d+)\b/.exec(r[4]||''); return m?+m[1]:null; };
const bpType=r=>(r[4]||'').split(' \u00b7 ')[0];
function bpKind(r){
  const g=bpGroup(r[3])[0], z=bpSize(r);
  if(g==='armour') return r[3]==='Flight suits'?'Flight Suit':'Armour';
  if(g==='fps') return 'FPS Weapon';
  return (g==='sw'?'Ship Weapon':capWords(bpType(r)||r[3]))+(z!=null?`, Size ${z}`:'');
}
function bpSil(cat,kind){
  const s=(kind||'').toLowerCase();
  if(cat==='Armor'||cat==='Flight suits') return /helmet/.test(s)?'helmet':/arms/.test(s)?'arms':/legs/.test(s)?'legs':/backpack/.test(s)?'backpack':/suit/.test(s)?'suit':'core';
  if(cat==='Ship components') return /cooler/.test(s)?'cooler':/shield/.test(s)?'shield':/power/.test(s)?'power':/quantum/.test(s)?'drive':'item';
  if(cat==='FPS weapons') return /pistol/.test(s)?'pistol':'rifle';
  return {'Ship weapons':'shipgun','Magazines & batteries':'mag','Mining & salvage':'mining','Clothing':'shirt','Weapon attachments':'optic'}[cat]||'item';
}
const bpPicOf=(r,o)=>slotHtml('item',r[2],Object.assign({sil:bpSil(r[3],r[4])},o));
let bpOwnFor=null,bpOwnMap=null;
// catalog key or name -> day it came, for every blueprint of this account
function bpOwned(){
  const l=(A().career||{}).blueprints||[]; if(bpOwnFor===l) return bpOwnMap;
  bpOwnFor=l; bpOwnMap=new Map(); l.forEach(r=>{ if(r[6]) bpOwnMap.set(r[6],r[3]); bpOwnMap.set('n:'+r[0].toLowerCase(),r[3]); }); return bpOwnMap;
}
const bpProven=r=>bpOwned().has(r[0])||bpOwned().has('n:'+r[1].toLowerCase());
// the ones you marked yourself, blueprint key -> day. PTU has its own
const ownKey=()=>currentChannel==='LIVE'?currentAccount:`${currentChannel}/${currentAccount}`;
const bpMarks=()=>(PREFS&&PREFS.owned||{})[ownKey()]||{};
const bpHas=r=>bpProven(r)||!!bpMarks()[r[0]];
let ownWait=null, ownTodo={}, ownWas=null, ownErr='';
function setMarks(k,m){ const o=PREFS.owned||(PREFS.owned={}); if(m&&Object.keys(m).length) o[k]=m; else delete o[k]; }
// several clicks in a row are saved together. CSR answers with the paths they change
function bpMark(keys,on){
  if(!PREFS) return; const k=ownKey(), m={...bpMarks()}, t=new Date(), day=`${t.getFullYear()}-${String(t.getMonth()+1).padStart(2,'0')}-${String(t.getDate()).padStart(2,'0')}`;
  if(!Object.keys(ownTodo).length) ownWas=bpMarks();
  keys.forEach(x=>{ if(on) m[x]=m[x]||day; else delete m[x]; ownTodo[x]=on; }); setMarks(k,m); ownErr=''; clearTimeout(ownWait); ownWait=setTimeout(ownSave,350); ownDraw();
}
async function ownSave(){
  const todo=ownTodo, was=ownWas, ch=currentChannel, acc=currentAccount, k=ownKey(), w=on=>Object.keys(todo).filter(x=>todo[x]===on); ownTodo={}; ownWait=null; if(!Object.keys(todo).length) return true;
  const d=await fetch('/api/owned',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({channel:ch,account:acc,on:w(true),off:w(false)})}).then(x=>x.json()).catch(()=>({ok:false,error:'CSR is not running.'}));
  if(d.ok){ const a=((DATA.ch[ch]||{}).acct||{})[acc]; if(a&&a.csr) a.csr.plan=d.plan; if(!Object.keys(ownTodo).length) setMarks(k,d.owned); }
  else { setMarks(k,was); ownErr=d.error||'Not saved.'; }
  ownDraw(); return !!d.ok;
}
// another account or a closed page doesn't lose the last clicks
const ownFlush=()=>{ if(ownWait){ clearTimeout(ownWait); ownSave(); } };
addEventListener('pagehide',()=>{ if(ownWait&&navigator.sendBeacon){ const w=on=>Object.keys(ownTodo).filter(x=>ownTodo[x]===on); navigator.sendBeacon('/api/owned',new Blob([JSON.stringify({channel:currentChannel,account:currentAccount,on:w(true),off:w(false)})],{type:'application/json'})); } });
// what you scrolled to and the button you are on stay
function ownDraw(){
  if(section!=='blueprints'){ if(['next','overview','reputation'].includes(section)) redraw(); return; }
  const at=['.s-wall','.s-pool','.s-scroll'].map(q=>{ const e=$(q); return e?e.scrollTop:0; }), f=document.activeElement, id=f&&f.dataset&&(f.dataset.mark?`[data-mark="${CSS.escape(f.dataset.mark)}"]`:f.dataset.have?'[data-have]':''); redraw();
  ['.s-wall','.s-pool','.s-scroll'].forEach((q,i)=>{ const e=$(q); if(e) e.scrollTop=at[i]; }); const b=id&&$(id); if(b) b.focus({preventScroll:true});
}
const bpDay=r=>bpOwned().get(r[0])||bpOwned().get('n:'+r[1].toLowerCase());
const bpTotal=()=>bpAll().length, bpGot=()=>bpAll().filter(bpHas).length;
const bpPins=()=>prefGet('pins','csr_bp_pins')[currentAccount]||[];
function bpToggle(k){
  const m=prefGet('pins','csr_bp_pins'), had=m[currentAccount]||[], l=had.filter(x=>x!==k);
  if(l.length===had.length) l.unshift(k);
  m[currentAccount]=l; prefSet('pins','csr_bp_pins',m); redraw();
}
// tracked and still missing, the fewest runs first, the ones without a way last
const runsOf=x=>x[1]?x[1][6]+(isOff(x[1][0])?1e6:0):1e9;
const bpTodo=()=>bpPins().map(bpRow).filter(r=>r&&!bpHas(r)).map((r,i)=>[r,planOf().path[r[0]],i]).sort((a,b)=>runsOf(a)-runsOf(b)||a[2]-b[2]);
const bpGives=n=>n===1?'1 New Blueprint':`1 to ${Math.min(3,n)} New Blueprints`;
function bpState(r,p){
  if(r[5]) return ['s-ok','Yours From the Start']; if(!p) return ['','No Known Source'];
  return isOff(p[0])?['',OFF_NOW]:p[1]?['',`Opens at ${esc(gateOf(p)[1])}`]:['s-ok','Open Now'];
}
const trackBtn=k=>{ const on=bpPins().includes(k); return `<button type="button" class="s-btn s" data-track="${esc(k)}" aria-pressed="${on}">${on?'Tracked':'Track'}</button>`; };
// blueprints that contracts open to you give, one of each group first
function bpOpenNow(n){
  const by={}, path=planOf().path, out=[]; bpAll().forEach(r=>{ const p=path[r[0]]; if(p&&!p[1]&&!isOff(p[0])&&!bpHas(r)&&!bpPins().includes(r[0])){ const g=bpGroup(r[3])[0]; (by[g]=by[g]||[]).push([r,p]); } });
  const L=['sw','armour','comp','fps','gear'].map(g=>(by[g]||[]).sort((a,b)=>a[1][6]-b[1][6]||a[0][1].localeCompare(b[0][1])));
  for(let i=0;out.length<n&&L.some(x=>x[i]);i++) L.forEach(x=>{ if(x[i]&&out.length<n) out.push(x[i]); });
  return out;
}

// ---- factions
const repOf=f=>planOf().rep[f]||{have:0,done:0,runs:[],from:[],now:'',next:null};
const repOn=r=>r.have>0||r.done>0||!!r.entry;
const ladder=f=>((((DATA.missions||{}).factions||{})[f]||{}).l||[]).filter(x=>x[1]>=0);
// the way from this standing to the next, null when nothing is counted, undefined without standings
function repPart(f){
  const r=repOf(f), l=ladder(f); if(!l.length) return undefined; if(!repOn(r)) return null; if(!r.need) return 1;
  const at=l.reduce((a,x)=>r.have>=x[1]?x[1]:a,0); return (r.have-at)/(r.need-at);
}
// the label of a list of standings: what they rest on
const repWord=fs=>{ const on=fs.map(repOf).filter(repOn); return !on.length?'':on.every(r=>r.source==='entry')?'Your Rep':'Minimum Rep'; };
const coinOf=f=>coinHtml(f,repPart(f),{own:repOf(f).source==='entry'});
async function repSave(f,v){
  const r=await fetch('/api/rep',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({channel:currentChannel,account:currentAccount,faction:f,rep:v})}).then(r=>r.json()).catch(()=>({ok:false,error:'CSR is not running.'}));
  if(!r.ok) return r.error||'Not saved.';
  A().csr.plan=r.plan; redraw(); return '';
}
const repForm=(f,btn)=>{ const e=repOf(f).entry; return `<form data-repform="${attrEsc(f)}" style="display:flex;gap:.5rem;margin:.25rem 0 .2rem"><input class="s-inp" name="rep" inputmode="numeric" autocomplete="off" placeholder="Rep" aria-label="Your Rep With ${attrEsc(f)}" value="${e?fmt(e.rep):''}">${btn?'<button class="s-btn" type="submit">Save</button>':''}</form>`; };
document.addEventListener('submit',e=>{ const f=e.target.closest('[data-repform]'); if(!f) return; e.preventDefault();
  repSave(f.dataset.repform,f.rep.value.trim()).then(err=>{ const n=$('#repErr'); if(err&&n){ n.textContent=err; n.className='s-err'; } }); });
const openShip=n=>{ SHIP=n; gotoSec('ship'); };
document.addEventListener('click',e=>{
  const at=k=>{ const x=e.target.closest(`[data-${k}]`); return x&&x.dataset[k]; }; let v;
  if(v=at('track')) bpToggle(v);
  else if(v=at('bp')){ Object.assign(BP,{key:v,grp:null,q:'',had:null}); gotoSec('blueprints'); }
  else if(v=at('bpgrp')){ Object.assign(BP,{grp:v,q:'',mode:'all'}); gotoSec('blueprints'); }
  else if(v=at('fac')){ REP.f=v; gotoSec('reputation'); }
  else if(v=at('ship')) openShip(v);
  else if(v=at('goto')){ e.preventDefault(); gotoSec(v); }
});
document.addEventListener('keydown',e=>{ if((e.key==='Enter'||e.key===' ')&&e.target.matches&&e.target.matches('g[data-ship]')){ e.preventDefault(); openShip(e.target.dataset.ship); } });
const goLink=(sec,t,c)=>`<a href="#" data-goto="${sec}" class="${c||''}">${t}</a>`;

// ==== overview ====
const shipHours=s=>Object.entries(s.per).reduce((a,[p,h])=>a+(inScope(p)?h:0),0);
function secOverview(v){
  const p=A().profile, handle=(p&&p.handle)||currentAccount||'Citizen', era=Object.keys(A().eras||{}).find(k=>k.startsWith('since-'));
  const none=!v.hours, txt=none?'':fmt(Math.max(1,Math.round(v.hours)));
  const top=shipsOf().list.map(s=>[s,shipHours(s)]).filter(x=>x[1]>0).sort((a,b)=>b[1]-a[1]).slice(0,3), lead=top[0]&&top[0][0];
  const days=csrOf().days, ord=A().patch_playtime||[], w=era?ord.findIndex(x=>inEra(era,x[0])):-1;
  const cols=none?'<div class="s-empty" style="margin:.8rem 0">Playtime Shows After the First Session</div>'
    :days&&days.length?colsHtml(days.slice(-14).map(([d,h])=>[dayShort(d),h,1,hrs(h)]),{k:2,h:1.35})
    :colsHtml(ord.map(([k,h])=>[esc(pShort(k)),h,inScope(k),hrs(h),`data-col="${attrEsc(k)}" title="${attrEsc(pLabel(k))}"`]),{k:2,h:1.3,mk:w>0?`<span class="mk" style="left:${(100*w/ord.length).toFixed(2)}%"><em>Rep Wiped With ${esc(era.slice(6))}</em></span>`:''});
  const m=v.missions||{total:0,rate:0}, uee=p&&/(\d{4})$/.exec(p.enlisted||''), sub=p?[uee?`Enlisted ${+uee[1]+930}`:'',p.org_name?esc(p.org_name):''].filter(Boolean).join(', '):'';
  const fs=Object.keys(planOf().rep).filter(f=>ladder(f).length).sort((a,b)=>repOf(b).done-repOf(a).done||repOf(b).have-repOf(a).have).slice(0,5);
  const got=((A().career||{}).blueprints||[]).slice(0,4), todo=bpTodo().filter(x=>x[1]&&!isOff(x[1][0]))[0];
  const rings=fs.map(f=>`<button type="button" class="s-ring" data-fac="${attrEsc(f)}">${coinOf(f)}${esc(facShort(f))}<small>${repOn(repOf(f))?esc(repOf(f).now||'Neutral'):'Not Counted'}</small></button>`).join('');
  const tiles=got.map(r=>`<button type="button" class="s-tile" ${r[6]?`data-bp="${attrEsc(r[6])}"`:'data-goto="blueprints"'} title="${attrEsc(r[0])}">${slotHtml('item',r[8],{sil:bpSil(r[1],r[2])})}<span>${esc(r[0])}</span></button>`).join('');
  $('#content').innerHTML=`<div class="s-ov"><div class="scene"><div class="top"><div class="s-who"><div class="s-av">${p&&p.avatar?`<img src="${p.avatar}" alt="">`:icon('profile')}</div><div><b>${esc(handle)}</b>${goLink('orgs',sub||'Add Your RSI Profile','s-m')}</div></div>`+
    `<div class="rtop">${none||(A().order||[]).length<2?'':scopeSeg('s')}<div class="played">${none?'':`<b>${txt} ${txt==='1'?'Hour':'Hours'} Played</b>${m.total?goLink('missions',`${m.rate} % of ${fmt(m.total)} Missions Done`,'s-m'):''}`}</div></div></div>${sceneSvg(txt,top,lead)}</div><div class="hours">${cols}</div>`+
    `<div class="s-band">${secBox('Standing',repWord(fs),rings?`<div class="s-rings">${rings}</div>`:'<div class="s-empty">Shows With the Mission Data</div>')}`+
    secBox(got.length>3?'Latest Blueprints':'Your Blueprints',goLink('blueprints',bpTotal()?`${fmt(bpGot())} of ${fmt(bpTotal())}`:fmt((A().career||{}).bp_unique||0)),(tiles?`<div class="s-tiles">${tiles}</div>`:'<div class="s-empty">Contracts Give 1 to 3 per Run</div>')+
      `<div class="s-next">${todo?bpPicOf(todo[0]):''}<div class="s-cutoff"><span class="s-m">Next:</span> <b>${todo?esc(todo[0][1]):'Pick a Blueprint'}</b>${todo?`<br><span style="font-size:.88rem" class="${todo[1][1]?'s-m':'s-ok'}">${todo[1][1]?`${fmt(todo[1][1])} Rep to Go`:'Contract Open Now'}</span>`:''}</div>${goLink('next','What\u2019s Next','s-btn p')}</div>`)+'</div></div>';
  $('#content').querySelectorAll('[data-col]').forEach(b=>b.onclick=()=>setScope(current===b.dataset.col?defaultScope():b.dataset.col));
}
// the hours as a slab with sides and an edge, the most flown ship in front of it and its shadow on the number
function sceneSvg(txt,top,lead){
  const c=document.createElement('canvas').getContext('2d'), me=z=>{ c.font=`700 ${z}px Bahnschrift, Arial`; if('letterSpacing' in c) c.letterSpacing=-z*.02+'px'; const q=c.measureText(txt); return [q.actualBoundingBoxLeft+q.actualBoundingBoxRight,q.actualBoundingBoxAscent,q.actualBoundingBoxLeft]; };
  const has=lead&&lead.c&&!PIC_OFF, im=x=>`<image href="${picSrc('ship',lead.c,1600)}" x="270" y="86" width="700" height="470" preserveAspectRatio="xMidYMax meet" ${x}/>`, ell=(x,y,rx,ry)=>`<ellipse cx="${x}" cy="${y}" rx="${rx}" ry="${ry}" fill="url(#nfl)"/>`;
  let num='';
  if(txt){ const a=me(100), z=100*Math.min(900/a[0],326/a[1]), b=me(z), n=txt.length, cx=n===1?460:n===2?440:620,
      T=(dx,dy,o)=>`<text x="${(cx-b[0]/2+b[2]+dx).toFixed(1)}" y="${(106+b[1]+dy).toFixed(1)}" font-size="${z.toFixed(1)}" style="font-weight:700;${o}" letter-spacing="${(-z*.02).toFixed(2)}">${txt}</text>`;
    num=`<clipPath id="nc">${T(0,0,'')}</clipPath><g filter="url(#nb)" opacity=".4">${T(9,14,'fill:#000')}</g>${[...Array(5)].map((_,i)=>T((5-i)*.75,(5-i)*.9,`fill:var(--side${i<1?3:i<4?1:2})`)).join('')}${T(-.6,-1.1,'fill:url(#ned)')}${T(0,0,'fill:url(#nbg)')}`+
      (has?`<g clip-path="url(#nc)"><g style="filter:brightness(0) blur(11px)" opacity=".5" transform="translate(34 30)">${im('onerror="this.remove()"')}</g></g>`:''); }
  const sil=(x,y,k)=>`<path class="miss" transform="translate(${x} ${y}) scale(${k})" d="${SIL.ship}"/>`, load='onload="this.parentNode.classList.add(\'got\')" onerror="this.remove()"';
  const small=([s,h],x)=>`<g data-ship="${attrEsc(s.n)}" tabindex="0" role="link" aria-label="${attrEsc(s.n)}"><rect x="${x-6}" y="440" width="196" height="150" fill="transparent"/>${ell(x+92,546,92,9)}<g>${sil(x+52,462,.8)}${s.c&&!PIC_OFF?`<image href="${picSrc('ship',s.c)}" x="${x}" y="456" width="184" height="88" preserveAspectRatio="xMidYMax meet" ${load}/>`:''}</g>`+
    `<text class="t" x="${x}" y="578" font-size="15">${esc(s.n.length>17?s.n.slice(0,16)+'\u2026':s.n)}</text><text x="${x+184}" y="578" text-anchor="end" font-size="15">${hrs(h)} h</text></g>`;
  const mid=!txt?`${sil(470,210,3)}<text class="t" x="620" y="142" text-anchor="middle" font-size="44">Your Record Starts Here</text><text x="620" y="176" text-anchor="middle" font-size="18">Play once. CSR reads the session when you quit.</text>`
    :!lead?'':`<g data-ship="${attrEsc(lead.n)}" tabindex="0" role="link" aria-label="${attrEsc(lead.n)}"><g>${sil(470,210,3)}${has?im(load):''}</g>`+
      (lead.size?`<path d="M330 566v12M910 566v12M330 572H572M668 572H910" style="stroke:var(--dm)" fill="none"/><text x="620" y="577" text-anchor="middle" font-size="14">${lead.size[0].toFixed(1)} m</text>`:'')+
      `<text class="t" x="620" y="607" text-anchor="middle" font-size="24">${esc(lead.n)} <tspan font-size="17" style="fill:var(--lb);font-weight:var(--w-text)">${hrs(top[0][1])} h, ${shipsOf().list.length>1?'Most Flown':'Your First Ship'}</tspan></text></g>`;
  const stops=a=>a.map(([o,q])=>`<stop offset="${o}" ${q}/>`).join('');
  return `<svg viewBox="0 0 1240 616" preserveAspectRatio="xMidYMax meet" font-family="Bahnschrift, Arial"><defs><linearGradient id="nbg" gradientUnits="userSpaceOnUse" x1="0" y1="106" x2="60" y2="440">${stops([[0,'style="stop-color:var(--num1)"'],[.45,'style="stop-color:var(--num2)"'],[1,'style="stop-color:var(--num3)"']])}</linearGradient>`+
    `<linearGradient id="ned" gradientUnits="userSpaceOnUse" x1="0" y1="106" x2="0" y2="432">${stops([[0,'stop-color="#fff"'],[.6,'stop-color="#c3ced9"'],[1,'stop-color="#7d8893"']])}</linearGradient><filter id="nb" x="-10%" y="-10%" width="120%" height="125%"><feGaussianBlur stdDeviation="14"/></filter>`+
    `<radialGradient id="nfl">${stops([[0,'stop-opacity=".8"'],[.6,'stop-opacity=".3"'],[1,'stop-opacity="0"']])}</radialGradient><radialGradient id="ndk">${stops([[0,'stop-color="#6b7681" stop-opacity=".42"'],[1,'stop-color="#6b7681" stop-opacity="0"']])}</radialGradient></defs>`+
    `${num}<ellipse cx="620" cy="548" rx="560" ry="44" fill="url(#ndk)"/>${ell(620,552,300,22)}${mid}${top[1]?small(top[1],30):''}${top[2]?small(top[2],1024):''}</svg>`;
}

// ==== materials: what a blueprint needs, what is left to gather for the tracked ones. The same rules as sc_recipes.py ====
const RCP=()=>(DATA.bp_catalog||{}).recipes||null, recipeOf=r=>RCP()&&r[8]>=0?RCP().r[r[8]]:null, ticksOf=()=>((PREFS&&PREFS.gathered)||{})[currentAccount]||{};
const amtText=(v,piece)=>piece?fmt(v):`${v>=.1||Math.abs(v*100-Math.round(v*100))<1e-6?v.toFixed(2):String(+v.toFixed(4))} SCU`;
const craftText=s=>s<60?`${s} s`:s<3600?`${Math.round(s/60)} min`:`${Math.floor(s/3600)} h ${Math.round(s%3600/60)} min`;
function gatherOf(){
  const T={}, R=RCP(); if(!R) return []; [...new Set(bpPins())].map(bpRow).filter(Boolean).forEach(r=>{ const c=recipeOf(r); if(c) c[1].forEach(([m,v,,q])=>{ const [n,piece]=R.m[m], t=T[n]=T[n]||{n,piece,v:0,q:0,f:[]}; t.v=+(t.v+v).toFixed(4); t.q=Math.max(t.q,q); if(!t.f.includes(r)) t.f.push(r); }); });
  const on=ticksOf(); return Object.values(T).map(t=>({...t,on:(on[t.n]||0)>=t.v-1e-6})).sort((a,b)=>a.piece-b.piece||b.v-a.v||(a.n<b.n?-1:1));
}
let gatErr='';
const gatBox=on=>`<span class="s-gbox">${on?'<svg viewBox="0 0 12 12" aria-hidden="true"><path d="M1.5 6.5l3 3 6-7"/></svg>':''}</span>`;
// the small line under the name says what it is for
function gatherBox(){
  const L=gatherOf(); return `<section class="s-sec s-gat" id="gatSec"><div class="s-hd"><h2>To Gather</h2><span>${gatErr?`<b class="s-err" role="alert">${esc(gatErr)}</b>`:`${L.filter(t=>t.on).length} of ${L.length}`}${mineHead()}</span></div><div class="s-bd"><div class="s-gatl">${L.map(t=>`<button type="button" class="s-row s-gr ${t.on?'s-got':''}" data-gat="${attrEsc(t.n)}" aria-pressed="${t.on}">${gatBox(t.on)}<span class="s-gn"><b class="s-cutoff">${esc(t.n)}</b><small class="s-cutoff" title="${attrEsc(t.f.map(r=>r[1]).join(', '))}">${esc((!t.on&&mineShort(t.n)||(t.f.length>1?`${t.f.length} Blueprints`:t.f[0][1]))+(t.q?`, Quality ${t.q} or Higher`:''))}</small></span><b class="s-n">${amtText(t.v,t.piece)}</b></button>`).join('')}</div></div></section>`;
}
function recipeBox(r){
  const c=recipeOf(r); if(!c) return ''; const R=RCP(), pin=bpPins().includes(r[0]), on=pin?Object.fromEntries(gatherOf().map(t=>[t.n,t.on])):{};
  return `<section class="s-sec" id="rcpSec" style="flex:none"><div class="s-hd"><h2>Recipe</h2><span>Craft Time ${craftText(c[0])}${mineBtn(r)}</span></div><div class="s-bd"><div class="s-rcp">${c[1].map(([m,v,part,q])=>{ const [n,piece]=R.m[m], t=[part,q?`Quality ${q}+`:''].filter(Boolean).join(', '), body=`<span class="s-gn"><b class="s-cutoff" title="${attrEsc(n)}">${esc(n)}</b><small class="s-cutoff">${esc(t)||'&nbsp;'}</small></span><b class="s-n">${amtText(v,piece)}</b>`; return pin?`<button type="button" class="${on[n]?'s-got':''}" data-gat="${attrEsc(n)}" aria-pressed="${!!on[n]}">${gatBox(on[n])}${body}</button>`:`<div>${body}</div>`; }).join('')}</div></div></section>`;
}
function gatherDraw(){
  const y=$('.s-gatl'), top=y?y.scrollTop:0, a=document.activeElement, was=a&&a.dataset?a.dataset.gat:null; let e=$('#gatSec'); if(e){ e.outerHTML=gatherBox(); if($('.s-gatl')) $('.s-gatl').scrollTop=top; }
  e=$('#rcpSec'); const r=e&&bpRow(BP.key); if(r) e.outerHTML=recipeBox(r); if(was){ const b=$(`[data-gat="${CSS.escape(was)}"]`); if(b) b.focus({preventScroll:true}); }
}
const gatTake=d=>{ if(JSON.stringify(d)===JSON.stringify(ticksOf())) return; (PREFS.gathered=PREFS.gathered||{})[currentAccount]=d; gatherDraw(); };
let gatBusy=0;
function gatherTick(n){
  const t=gatherOf().find(x=>x.n===n), acc=currentAccount; if(!t||!PREFS) return; const was={...ticksOf()}, next={...was}; if(t.on) delete next[n]; else next[n]=t.v; gatErr=''; gatTake(next); gatBusy++;
  fetch('/api/gathered',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({account:acc,n,on:!t.on})}).then(r=>r.json()).catch(()=>({ok:false,error:'CSR is not running.'})).then(d=>{ gatBusy--; if(acc!==currentAccount) return; if(!d.ok){ gatErr=d.error||'Not saved.'; gatTake(was); gatherDraw(); } else if(!gatBusy) gatTake(d.gathered); });
}
// ticks from Kestrel
function gatherLoad(){ if(!PREFS||document.hidden||gatBusy||!$('#gatSec')) return; fetch('/api/gathered',{cache:'no-store'}).then(r=>r.ok?r.json():null).then(d=>{ if(d&&!gatBusy&&$('#gatSec')) gatTake(d[currentAccount]||{}); }).catch(()=>{}); }
document.addEventListener('click',e=>{ const b=e.target.closest('[data-gat]'); if(b) gatherTick(b.dataset.gat); });

// ==== what's next ====
let MISN=null, misAt=0;                   // the accepted missions, asked for while the page is open
function secNext(){
  if(!DATA.missions||!DATA.bp_catalog){ $('#content').innerHTML=`<div class="s-page">${headBox('What\u2019s Next')}${NO_DATA}</div>`; return; }
  const all=bpTodo(), todo=all.filter(x=>x[1]&&!isOff(x[1][0])), lead=todo[0], open=all.length>1?[]:bpOpenNow(3);
  const gat=gatherOf().length>0; let hero;
  if(lead){ const [r,p]=lead, m=mrow(p[0]), g=gainOf(p[0],m[MR.FAC]), who=m[MR.FAC]||g[2]||'', f4=[['Standing',esc(gateText(p[0]))||'None Needed'],['Rep',g[0]?`+${upTo(g[0],g[1])}${g[2]!==who?', '+esc(g[2]):''}`:'None'],['Gives',`${bpGives(p[4])} per Run`]];
    hero=`<div class="s-plate s-hero">${bpPicOf(r,{now:1})}<div style="display:flex;flex-direction:column;padding:.35rem .4rem .3rem 0;min-width:0"><div style="display:flex;justify-content:space-between"><span class="s-m">Next Blueprint</span><button type="button" class="s-btn p" data-bp="${attrEsc(r[0])}">Show Path</button></div><div class="nm s-cutoff" style="${r[1].length>30?'font-size:2.1rem':''}">${esc(r[1])}</div>`+
      `<div class="s-cutoff" style="font-size:1.1rem;margin-top:.45rem"><b class="${p[1]?'':'s-ok'}">${p[1]?`${fmt(p[1])} Rep to Go`:'Open Now'}</b> &nbsp;${esc(m[MR.TITLE])}</div><div class="s-f4">`+
      (who?`<div style="display:flex;gap:.7rem;align-items:center;flex:none">${coinHtml(who,undefined,{st:'width:2.7rem'})}<div><span>Giver</span>${esc(who)}${(m[MR.SYS]||[]).length?', '+m[MR.SYS].map(esc).join(' and '):''}</div></div>`:'')+f4.map(([a,b])=>`<div style="align-self:center;flex:${a==='Standing'?'0 1 auto':'none'}"><span>${a}</span><div class="s-cutoff" title="${attrEsc(b)}">${b}</div></div>`).join('')+'</div></div></div>'; }
  else hero=`<div class="s-plate" style="padding:1rem 1.2rem 1.1rem"><div style="display:flex;justify-content:space-between"><div><div style="font-size:2rem;line-height:1.15;font-weight:var(--w-strong)">${bpGot()?'Pick Your Next Blueprint':'Pick Your First Blueprint'}</div><span class="s-m">Track one and CSR shows the contracts for it.</span></div>${goLink('blueprints',`All ${fmt(bpTotal())} Blueprints`,'s-btn p')}</div>`+
      `<div class="s-kinds">${BP_GROUPS.map(g=>{ const L=bpAll().filter(r=>bpGroup(r[3])===g), r=L.find(r=>g[0]==='armour'?/Core/.test(r[4]):g[0]!=='gear'||r[3]==='Magazines & batteries')||L[0]; return r?`<button type="button" class="s-tile" data-bpgrp="${g[0]}">${bpPicOf(r)}<b>${esc(g[1])}</b><small>${fmt(L.length)} Blueprints</small></button>`:''; }).join('')}</div></div>`;
  const cards=open.length?open.map(([r,p])=>`<div class="s-plate s-trk">${bpPicOf(r)}<div><b class="s-cutoff">${esc(r[1])}</b><span class="s-m">${esc(bpKind(r))}</span><div class="s-cutoff" style="margin-top:.35rem">${esc(mrow(p[0])[MR.TITLE])}</div></div><span style="align-self:start">${trackBtn(r[0])}</span></div>`)
    :all.filter(x=>x!==lead).slice(0,3).map(([r,p])=>{ const f=p&&((p[1]&&p[2])||mrow(p[0])[MR.FAC]||p[2]), st=bpState(r,p); return `<button type="button" class="s-plate s-trk" data-bp="${attrEsc(r[0])}">${bpPicOf(r)}<div><b class="s-cutoff">${esc(r[1])}</b><span class="s-m">${esc(bpKind(r))}</span><div class="s-cutoff ${st[0]}" style="margin-top:.35rem">${st[1]}</div></div>${f?coinHtml(f,undefined):'<span></span>'}</button>`; });
  // the factions your tracked blueprints wait for, else the ones closest to a standing
  const seen={}, waits=todo.filter(([,p])=>p[1]&&p[2]&&!seen[p[2]]&&(seen[p[2]]=1)).slice(0,3).map(([,p])=>[p[2],gateOf(p)[2],gateOf(p)[1]]);
  const near=waits.length?waits:Object.keys(planOf().rep).filter(f=>repOn(repOf(f))&&repOf(f).need&&repOf(f).runs.length).sort((a,b)=>repPart(b)-repPart(a)).slice(0,3).map(f=>[f,repOf(f).need,repOf(f).next]);
  const pays=near.some(([f])=>repOf(f).runs[0]&&payOf(repOf(f).runs[0][0]));
  const need=near.map(([f,q,st])=>{ const r=repOf(f), gap=Math.max(0,q-r.have), c=r.runs[0]; return `<button type="button" class="s-row s-need ${pays?'paid':''}" data-fac="${attrEsc(f)}">${coinHtml(f,undefined)}<b class="s-cutoff">${esc(f)}</b>${scaleBar(r.have,q,r.source==='entry'?'':'est','height:.85rem')}<span class="s-m s-cutoff">${esc(st)}</span><b class="s-r" style="font-size:1.15rem">${fmt(gap)}</b><span class="s-cutoff">${c?esc(mrow(c[0])[MR.TITLE]):'<span class="s-m">No Open Contract</span>'}</span>${pays?`<span class="s-r s-n">${c&&payOf(c[0])?fmt(payOf(c[0])[0]):c?'\u2013':''}</span>`:''}<span class="s-r">${c?`+${upTo(c[1],c[2])}, ${plural(Math.ceil(gap/c[1]),'Run')}`:''}</span></button>`; }).join('');
  $('#content').innerHTML=`<div class="s-page">${headBox('What\u2019s Next',listNote())}${hero}`+
    (cards.length?`<div><div style="display:flex;justify-content:space-between;margin:-.1rem 0 .4rem"><h2>${open.length?'Open to You Now':'Tracked'}</h2><span class="s-m" style="font-size:.84rem">${open.length?'':`${fmt(bpPins().length)} of ${fmt(bpTotal())}`}</span></div><div class="s-cards">${cards.join('')}</div></div>`:'')+
    (gat?`<div class="s-misg">`:'')+`<section class="s-sec s-mis"><div class="s-hd"><h2>Accepted Missions</h2><span id="misN"></span></div><div class="s-bd" id="misBox"></div></section>`+(gat?gatherBox()+'</div>':'')+
    secBox(waits.length?'Rep Still Needed':'Closest to the Next Standing',need?(pays?'Rep to Go, aUEC per Run, Runs':'Rep to Go, Runs'):'',need||'<div class="s-empty" style="min-height:6rem">Each faction appears with its first contract</div>')+'</div>';
  misDraw(); misLoad();
}
function misLoad(){
  if(PIC_OFF||document.hidden||Date.now()-misAt<4000) return; misAt=Date.now();
  fetch('/api/missions',{cache:'no-store'}).then(r=>r.ok?r.json():null).then(d=>{ if(!d||JSON.stringify(d)===JSON.stringify(MISN)) return; MISN=d; if(section==='next') misDraw(); }).catch(()=>{});
}
setInterval(()=>{ if(section==='next'){ misLoad(); gatherLoad(); } },5000);
function misDraw(){
  const box=$('#misBox'), d=MISN; if(!box) return;
  $('#misN').textContent=d&&d.n?[`${fmt(d.n)} Accepted`,d.placed?`${fmt(d.placed)} With a Place`:'',d.live?'':'Last Known'].filter(Boolean).join(', '):'';
  if(!d||!d.n){ box.innerHTML='<div class="s-empty">Accept a mission in the game and its stops show here</div>'; return; }
  if(!d.stops.length){ box.innerHTML=`<div class="s-two" style="display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:0 2rem">${d.open.map(t=>`<div style="padding:.5rem 0;border-bottom:1px solid var(--rule)" class="s-cutoff">${esc(t)}</div>`).join('')}</div>`; return; }
  // the order, the times and the numbers are Mission Plan's. Beside To Gather: no globe, fewer stops
  const S=(d.start?[{name:d.start,task:'Start',go:1}]:[]).concat(d.stops), off=d.start?0:1, less=Math.round((d.less||0)/60), tight=!!box.closest('.s-misg'), most=tight?4:6;
  const stop=(s,i)=>{ const n=i+off, nx=S[i+1]; return `<div>${nx&&i<most-1?`<div class="ln ${n===0?'a':''}"></div><span class="km">${nx.s==null?'':planMin(nx.s)}</span>`:''}${discHtml(s.go?'S':n,s.go?'g':n===1?'a':'')}<b title="${attrEsc(s.name)}">${esc(planName(s.name))}</b><small title="${attrEsc(s.task)}">${esc(s.task)}${s.more?` +${s.more}`:''}</small></div>`; };
  box.innerHTML=`<div class="s-route ${tight?'t':''}">${tight?'':'<div id="misGlobe" style="height:10.2rem"></div>'}<div style="min-width:0"><div style="display:flex;align-items:center;gap:1.5rem"><b class="s-key" style="font-size:2.1rem;line-height:1;white-space:nowrap">${planLong(d.s)}</b><div class="s-cutoff">${plural(d.stops.length,'Stop')}${d.systems>1?`, ${d.systems} Systems`:d.body?`, ${esc(d.body)} First`:''}<br><span class="s-m" style="font-size:.9rem">${[less>=1?`${fmt(less)} min Shorter Than as Accepted`:'',S.length>most?`First ${most} Shown`:''].filter(Boolean).slice(0,tight?1:2).join(', ')||'&nbsp;'}</span></div>${SECTIONS.plan?`<span style="margin-left:auto">${goLink('plan','Open Plan','s-btn')}</span>`:''}</div>`+
    `<div class="s-stops">${S.slice(0,most).map(stop).join('')}</div>`+
    (d.open.length?`<div style="display:flex;gap:1.2rem;align-items:center;margin-top:.7rem;padding-top:.6rem;border-top:1px solid var(--rule);min-width:0"><span class="s-m" style="flex:none">No Known Place</span>${d.open.map(t=>`<span class="s-cutoff" style="flex:0 1 auto">${esc(t)}</span>`).join('')}${SECTIONS.plan?`<span style="margin-left:auto">${goLink('plan','Set Places','s-btn s')}</span>`:''}</div>`:'')+'</div></div>';
  if(!tight) globeDraw($('#misGlobe'),d,off);
}
// the body with its places and the way between the stops, light from the upper left
function globeDraw(el,d,off){
  if(!el||!d.route.length) return; const w=el.clientWidth,h=el.clientHeight,z=parseFloat(getComputedStyle(document.documentElement).fontSize)/16,D=(devicePixelRatio||1)*1.25;
  const cv=document.createElement('canvas'); cv.width=w*D; cv.height=h*D; cv.style.cssText=`width:${w}px;height:${h}px;display:block`; el.replaceChildren(cv);
  const g=cv.getContext('2d'); g.scale(D,D); const cx=w/2,cy=h/2,r=Math.min(w,h)/2-13*z;
  const n=v=>{ const l=Math.hypot(...v)||1; return v.map(x=>x/l); },dot=(a,b)=>a[0]*b[0]+a[1]*b[1]+a[2]*b[2],X=(a,b)=>[a[1]*b[2]-a[2]*b[1],a[2]*b[0]-a[0]*b[2],a[0]*b[1]-a[1]*b[0]];
  const N=d.route.map(n), c=n(N.reduce((a,p)=>a.map((v,i)=>v+p[i]),[1e-6,0,0])), right=n(X([0,0,1],c)), up=X(c,right), pr=p=>[cx+dot(p,right)*r,cy-dot(p,up)*r,dot(p,c)];
  const gr=g.createRadialGradient(cx-r*.42,cy-r*.5,r*.04,cx-r*.12,cy-r*.12,r*1.12); [[0,'#7a8794'],[.32,'#4a545f'],[.66,'#252b32'],[1,'#0a0c0f']].forEach(q=>gr.addColorStop(...q)); g.fillStyle=gr; g.beginPath(); g.arc(cx,cy,r,0,7); g.fill();
  const line=(P,st,lw)=>{ g.strokeStyle=st; g.lineWidth=lw; g.beginPath(); let on=0; for(const p of P){ const q=pr(p); if(q[2]<0){ on=0; continue; } on?g.lineTo(q[0],q[1]):g.moveTo(q[0],q[1]); on=1; } g.stroke(); };
  for(let a=-60;a<=60;a+=30){ const s=Math.sin(a*Math.PI/180),q=Math.cos(a*Math.PI/180); line([...Array(91)].map((_,i)=>[q*Math.cos(i*Math.PI/45),q*Math.sin(i*Math.PI/45),s]),'rgba(200,212,224,.14)',1); }
  for(let a=0;a<360;a+=30){ const x=Math.cos(a*Math.PI/180),y=Math.sin(a*Math.PI/180); line([...Array(46)].map((_,i)=>{ const b=(i*4-90)*Math.PI/180; return [x*Math.cos(b),y*Math.cos(b),Math.sin(b)]; }),'rgba(200,212,224,.14)',1); }
  for(let i=0;i<72;i++){ const a=i*5*Math.PI/180,m=i%6===0,r0=r+4,r1=r+(m?12:i%2?6:8); g.strokeStyle=m?'#98a2ad':'#5a646f'; g.lineWidth=m?1.4:1; g.beginPath(); g.moveTo(cx+r0*Math.sin(a),cy-r0*Math.cos(a)); g.lineTo(cx+r1*Math.sin(a),cy-r1*Math.cos(a)); g.stroke(); }
  for(const p of d.globe){ const q=pr(n(p)); if(q[2]>.03){ g.fillStyle=`rgba(225,232,240,${.18+.5*q[2]})`; g.fillRect(q[0]-.9,q[1]-.9,1.8,1.8); } }
  for(let i=0;i<N.length-1;i++){ const a=N[i],b=N[i+1],t=Math.acos(Math.min(1,dot(a,b))); if(t<1e-4) continue; const P=[...Array(41)].map((_,j)=>{ const f=j/40; return n(a.map((v,k)=>v*Math.sin((1-f)*t)+b[k]*Math.sin(f*t))); }); g.lineCap='round'; line(P,'rgba(0,0,0,.6)',4.5*z); line(P,'#f1f5f9',2.4*z); }
  N.map((p,i)=>[pr(p),i+off]).reverse().forEach(([q,i])=>{ if(q[2]<0) return; const first=i===1,R=(first?8:5)*z; g.fillStyle='#0b0d10'; g.beginPath(); g.arc(q[0],q[1],R+2,0,7); g.fill(); g.fillStyle=first?'#ffb84d':i?'#e6ebf0':'#5be69a'; g.beginPath(); g.arc(q[0],q[1],R,0,7); g.fill(); });
}

// ==== blueprints ====
const BP={key:null,grp:null,mode:'all',q:'',had:null};
function secBlueprints(){
  if(!DATA.bp_catalog||!DATA.missions){ $('#content').innerHTML=`<div class="s-page">${headBox('Blueprints')}${NO_DATA}</div>`; return; }
  const path=planOf().path, order=bpTodo().map(x=>x[0]).concat(bpPins().map(bpRow).filter(r=>r&&bpHas(r)));
  if(!bpRow(BP.key)) BP.key=(order[0]||(bpOpenNow(1)[0]||[])[0]||bpAll()[0]||[])[0]||null;
  const sel=bpRow(BP.key), p=path[BP.key], mi=p?p[0]:(((sel||[])[7]||[]).find(x=>typeof x[0]==='number')||[])[0], detail=!BP.grp&&!BP.q;
  const row=r=>{ const q=path[r[0]], off=q&&isOff(q[0]), done=bpHas(r)||(q&&!q[1]&&!off); return `<button type="button" class="s-row s-tr ${detail&&r[0]===BP.key?'s-sel':''}" data-pick="${attrEsc(r[0])}">${bpPicOf(r)}<span style="min-width:0"><b class="s-cutoff" style="display:block">${esc(r[1])}</b>${done?scaleBar(1,1,'ok','margin-top:.4rem'):q?scaleBar(repOf(q[2]).have,gateOf(q)[2],'est','margin-top:.4rem'):scaleBar(0,1,'','margin-top:.4rem')}</span><b class="v ${done?'s-ok':''}">${bpHas(r)?'Owned':q?(off?OFF_NOW:q[1]?fmt(q[1]):'Open Now'):'\u2013'}</b></button>`; };
  const cats=BP_GROUPS.map(g=>{ const L=bpAll().filter(r=>bpGroup(r[3])===g), n=L.filter(bpHas).length, typical=r=>g[0]==='armour'?/Core/.test(r[4]):g[0]!=='gear'||r[3]==='Magazines & batteries', r=L.find(r=>bpHas(r)&&typical(r))||L.find(typical)||L[0]; return r?`<button type="button" class="s-row s-cat ${BP.grp===g[0]?'s-sel':''}" data-grp="${g[0]}">${bpPicOf(r)}<span>${esc(g[1])}</span>${scaleBar(n,L.length)}<span class="s-r s-n"><b>${fmt(n)}</b> <span class="s-m">of ${fmt(L.length)}</span></span></button>`:''; }).join('');
  const pool=mi==null?[]:poolOf(mi).slice().sort((a,b)=>(b[0]===BP.key)-(a[0]===BP.key)||a[1].localeCompare(b[1])), n=pool.filter(bpHas).length;
  $('#content').innerHTML=`<div class="s-page"><div class="s-head"><h1>Blueprints</h1>${findBox('bpQ','Name or Contract',BP.q,'width:19rem;margin-right:auto;margin-left:1rem')}<div class="rt">${ownErr?`<span class="s-err" role="alert">${esc(ownErr)}</span>`:listNote()}${PREFS?'<button type="button" class="s-btn" data-ownlist style="margin-left:1rem">Import List</button>':''}</div></div><div class="s-bpl s-dn"><div class="s-col">`+
    secBox('Tracked',order.length?'Rep to Go':'',order.length?`<div class="s-scroll" style="max-height:13.6rem;margin:0 -.5rem;padding:0 .5rem">${order.map(row).join('')}</div>`:'<div class="s-empty" style="min-height:5rem">Nothing Tracked Yet</div>','flex:none')+
    secBox('Collection',`${fmt(bpGot())} of ${fmt(bpTotal())}`,cats,'flex:none')+
    secBox('Pool of This Contract',pool.length?(n===pool.length?'Pool Complete':`${fmt(n)} of ${fmt(pool.length)} Owned`):'',pool.length?`<div class="s-pool">${pool.map(x=>bpTile(x)).join('')}</div>`:'<div class="s-empty">No Contract Gives This</div>','flex:1')+
    `</div><div class="s-col" id="bpRight">${bpRight()}</div></div></div>`;
  $('#bpQ').oninput=e=>{ BP.q=e.target.value; BP.mode='all'; $('#bpRight').innerHTML=bpRight(); };
}
document.addEventListener('click',e=>{
  if(section!=='blueprints') return; const t=k=>{ const x=e.target.closest(k); return x&&x.dataset; }; let d;
  if(d=t('[data-pick]')){ Object.assign(BP,{key:d.pick,grp:null,q:'',had:null}); redraw(); }
  else if(d=t('[data-grp]')){ const g=BP.grp===d.grp?null:d.grp; Object.assign(BP,{grp:g,q:'',mode:'all',had:g&&BP.had}); redraw(); }
  else if(d=t('[data-mode]')){ BP.mode=d.mode; $('#bpRight').innerHTML=bpRight(); }
  else if(t('[data-bpback]')){ Object.assign(BP,{grp:null,q:'',had:null}); redraw(); }
  else if(t('[data-marking]')){ BP.had=BP.had?null:new Set(bpAll().filter(bpHas).map(r=>r[0])); ownDraw(); const b=$('[data-marking]'); if(b) b.focus({preventScroll:true}); }
  else if(d=t('[data-mark]')) bpMark([d.mark],!bpMarks()[d.mark]);
  else if(d=t('[data-have]')) bpMark([d.have],!bpMarks()[d.have]);
  else if(t('[data-ownlist]')) ownList();
});
const OWN_CHK='<svg viewBox="0 0 12 12"><path d="M1.5 6.5l3 3 6-7" fill="none" stroke="var(--ok)" stroke-width="2"/></svg>';
function bpTile(r,w){
  const o=bpHas(r), z=bpSize(r), me=r[0]===BP.key&&!w;
  if(w){ const p=bpProven(r)||r[5]; return `<button type="button" class="s-tile s-mk" role="checkbox" aria-checked="${!!(o||r[5])}" ${p?'disabled':`data-mark="${attrEsc(r[0])}"`} title="${attrEsc(r[1])}">${bpPicOf(r,{c:o||r[5]?'':'s-off',in:(z!=null?`<span class="s-sz ${o?'':'s-m'}">S${z}</span>`:'')+`<span class="s-box">${o||r[5]?OWN_CHK:''}</span>`})}<span class="${o||r[5]?'':'s-m'}">${esc(r[1])}</span></button>`; }
  return `<button type="button" class="s-tile ${me?'s-me':''}" data-pick="${attrEsc(r[0])}" title="${attrEsc(r[1])}">${bpPicOf(r,{c:o||me?'':'s-off',in:(z!=null?`<span class="s-sz ${o?'':'s-m'}">S${z}</span>`:'')+(o?OWN_CHK.replace('<svg','<svg class="s-chk" role="img" aria-label="Owned"'):'')})}<span class="${o||me?'':'s-m'}">${esc(r[1])}</span></button>`;
}
// a list of names: pasted or from a file, checked first, then added
const IMP={text:'',file:'',got:null,off:new Set(),err:'',pick:null,q:''};
function ownList(){ Object.assign(IMP,{text:'',file:'',got:null,off:new Set(),err:'',pick:null,q:''}); let m=$('#ownModal'); if(!m){ m=document.createElement('div'); m.id='ownModal'; m.className='modal-back'; m.onclick=e=>{ if(e.target===m) modal('ownModal',false); }; m.addEventListener('click',impClick); m.addEventListener('input',impInput); m.addEventListener('keydown',e=>{ if(e.key==='Escape') modal('ownModal',false); }); document.body.append(m); } impDraw(); modal('ownModal',true); $('#impText').focus(); }
function impDraw(){
  const m=$('#ownModal'), g=IMP.got, n=g?g.new.filter(k=>!IMP.off.has(k)).length:0, sc=m.querySelector('.ls'), y=sc?sc.scrollTop:0; let b;
  if(!g) b=`<textarea class="s-inp" id="impText" placeholder="One Name per Line" aria-label="Names" spellcheck="false">${esc(IMP.text)}</textarea><div class="ft"><span class="s-err" role="alert">${esc(IMP.err)}</span><label class="s-btn">Open File<input type="file" id="impFile" accept=".txt,.csv,.md,text/plain" hidden></label><button type="button" class="s-btn" data-imp="close">Cancel</button><button type="button" class="s-btn p" data-imp="check">Check</button></div>`;
  else b=`<div class="n3">${[[g.new.length,'New'],[g.have,'Already Owned'],[g.unknown.length,'Not Found']].map(([a,t])=>`<div class="s-plate"><b>${fmt(a)}</b><div class="s-m">${t}</div></div>`).join('')}</div><div class="two"><div><h2>New</h2><div class="ls">${g.new.map(k=>{ const r=bpRow(k), on=!IMP.off.has(k); return r?`<button type="button" class="s-row nw" role="checkbox" aria-checked="${on}" data-impk="${attrEsc(k)}">${bpPicOf(r)}<span class="s-cutoff" title="${attrEsc(r[1])}">${esc(r[1])}</span><span class="s-box">${on?OWN_CHK:''}</span></button>`:''; }).join('')||'<div class="s-empty">Nothing New</div>'}</div></div><div><h2>${IMP.pick==null?'Not Found':`Pick for ${esc(g.unknown[IMP.pick])}`}</h2><div class="ls">${IMP.pick==null?g.unknown.map((x,i)=>`<div class="s-row un"><span class="s-cutoff" title="${attrEsc(x)}">${esc(x)}</span><button type="button" class="s-btn s" data-impp="${i}">Pick</button></div>`).join('')||'<div class="s-empty">Every Name Found</div>':`<input class="s-inp" id="impQ" type="search" placeholder="Name" aria-label="Name" autocomplete="off" value="${attrEsc(IMP.q)}"><div id="impHits">${impHits()}</div>`}</div></div></div><div class="ft"><span class="s-err" role="alert">${esc(IMP.err)}</span><button type="button" class="s-btn" data-imp="back">Back</button><button type="button" class="s-btn p" data-imp="add" ${n?'':'disabled'}>Add ${fmt(n)}</button></div>`;
  m.innerHTML=`<section class="s-sec s-imp" role="dialog" aria-modal="true" aria-label="Import List"><div class="s-hd" style="height:2.7rem"><h2 style="font-size:1.2rem;margin:0">Import List</h2><span class="s-cutoff">${esc(IMP.file)}</span></div><div class="s-bd">${b}</div></section>`; const s2=m.querySelector('.ls'); if(s2) s2.scrollTop=y;
}
const impHits=()=>{ const w=IMP.q.trim().toLowerCase().split(/\s+/).filter(Boolean); return !w.length?'':bpAll().filter(r=>w.every(x=>r[1].toLowerCase().includes(x))&&!r[5]).slice(0,30).map(r=>`<button type="button" class="s-row nw" style="grid-template-columns:3rem minmax(0,1fr);width:100%;text-align:left" data-imph="${attrEsc(r[0])}">${bpPicOf(r)}<span style="min-width:0"><span class="s-cutoff" style="display:block">${esc(r[1])}</span><small class="s-m">${esc(bpKind(r))}${bpHas(r)?', Owned':''}</small></span></button>`).join('')||'<div class="s-m" style="padding:.6rem 0">Nothing Matches</div>'; };
function impInput(e){
  if(e.target.id==='impText'){ IMP.text=e.target.value; IMP.file=''; } else if(e.target.id==='impQ'){ IMP.q=e.target.value; $('#impHits').innerHTML=impHits(); }
  else if(e.target.id==='impFile'&&e.target.files[0]){ const f=e.target.files[0]; if(f.size>2e6){ IMP.err='The file is over 2 MB.'; impDraw(); return; } f.text().then(t=>{ IMP.text=t; IMP.file=f.name; impCheck(); }); }
}
async function impCheck(){
  IMP.err=''; await (ownWait?(clearTimeout(ownWait),ownSave()):0);
  const d=await fetch('/api/owned-list',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({channel:currentChannel,account:currentAccount,text:IMP.text})}).then(r=>r.json()).catch(()=>({ok:false,error:'CSR is not running.'}));
  if(d.ok) Object.assign(IMP,{got:d,off:new Set(),pick:null,q:''}); else IMP.err=d.error; impDraw();
}
async function impClick(e){
  const t=k=>{ const x=e.target.closest(k); return x&&x.dataset; }; let d;
  if(d=t('[data-impk]')){ IMP.off.has(d.impk)?IMP.off.delete(d.impk):IMP.off.add(d.impk); impDraw(); const b=$(`[data-impk="${CSS.escape(d.impk)}"]`); if(b) b.focus({preventScroll:true}); }
  else if(d=t('[data-impp]')){ IMP.pick=+d.impp; IMP.q=''; impDraw(); $('#impQ').focus(); }
  else if(d=t('[data-imph]')){ const g=IMP.got; g.unknown.splice(IMP.pick,1); if(bpHas(bpRow(d.imph))) g.have++; else if(!g.new.includes(d.imph)) g.new.push(d.imph); IMP.off.delete(d.imph); IMP.pick=null; impDraw(); }
  else if(d=t('[data-imp]')){
    if(d.imp==='close') modal('ownModal',false); else if(d.imp==='check') impCheck();
    else if(d.imp==='back'){ if(IMP.pick!=null) IMP.pick=null; else IMP.got=null; impDraw(); }
    else { bpMark(IMP.got.new.filter(k=>!IMP.off.has(k)),true); clearTimeout(ownWait); if(await ownSave()) modal('ownModal',false); else { IMP.err=ownErr; ownErr=''; impDraw(); ownDraw(); } } }
}
const bpRight=()=>BP.grp||BP.q.trim()?bpWall():bpDetail();
// every blueprint of a group or a search: armour by set, ship weapons by family, the rest by type
function bpWall(){
  const words=BP.q.trim().toLowerCase().split(/\s+/).filter(Boolean), g=BP_GROUPS.find(x=>x[0]===BP.grp), meta=DATA.bp_catalog.meta||{}, inName=r=>words.every(w=>r[1].toLowerCase().includes(w));
  let L=words.length?bpAll().filter(r=>{ const hay=[r[1],r[3],r[4],...(meta[r[0]]||[]),...(r[7]||[]).map(x=>typeof x[0]==='number'?mrow(x[0])[MR.TITLE]:x[0])].join(' ').toLowerCase(); return words.every(w=>hay.includes(w)); }).sort((a,b)=>inName(b)-inName(a)):bpAll().filter(r=>bpGroup(r[3])===g);
  const was=BP.had?r=>BP.had.has(r[0]):bpHas, w=!!BP.had, tile=r=>bpTile(r,w);      // while marking nothing moves
  const n={all:L.length,owned:L.filter(bpHas).length}; n.missing=n.all-n.owned;
  if(BP.mode!=='all') L=L.filter(r=>was(r)===(BP.mode==='owned'));
  let tiles;
  if(words.length) tiles=L.slice(0,200).map(tile).join('');
  else if(BP.mode==='owned') tiles=L.sort((a,b)=>String(bpDay(b)||'').localeCompare(String(bpDay(a)||''))).map(tile).join('');       // the newest first
  else { const at={}, by={}; (DATA.bp_catalog.sets||[]).forEach(s=>s[3].forEach(x=>{ at[x[1]]=s[0]; })); (DATA.bp_catalog.fams||[]).forEach(f=>{ if(f[2].length>1) f[2].forEach(x=>{ at[x[1]]=f[0]; }); });
    L.forEach(r=>{ const t=at[r[0]]||capWords(bpType(r)||r[3]); (by[t]=by[t]||[]).push(r); });
    const got=k=>by[k].filter(bpHas).length, part=k=>by[k].filter(was).length/by[k].length;
    tiles=Object.keys(by).sort((a,b)=>part(b)-part(a)||a.localeCompare(b)).map(k=>`<h3>${esc(k)}<span>${fmt(got(k))} of ${fmt(by[k].length)}</span></h3>${by[k].sort((a,b)=>(bpSize(a)??0)-(bpSize(b)??0)).map(tile).join('')}`).join(''); }
  const seg=[['all','All'],['owned','Owned'],['missing','Missing']].map(([k,t])=>`<button type="button" data-mode="${k}" class="${BP.mode===k?'on':''}">${t} ${fmt(n[k])}</button>`).join('');
  return `<section class="s-sec" style="flex:1"><div class="s-hd" style="height:2.6rem"><h2>${words.length?'Found':esc(g[1])}</h2><div style="display:flex;gap:.7rem;align-items:center"><div class="s-seg s">${seg}</div>${PREFS?`<button type="button" class="s-btn s ${w?'p':''}" data-marking aria-pressed="${w}" style="width:8.2rem">${w?'Marking Owned':'Mark Owned'}</button>`:''}<button type="button" class="s-btn s" data-bpback>Close</button></div></div><div class="s-bd">${tiles?`<div class="s-wall">${tiles}</div>`:'<div class="s-empty">Nothing Matches</div>'}</div></section>`;
}
// lowest and highest rep a contract pays, to this faction or to the first one it names
function gainOf(i,f){ const m=mrow(i), g=(m[MR.GAINS]||[]).length?m[MR.GAINS]:m[MR.FAC]&&m[MR.REP]?[[m[MR.FAC],m[MR.REP]]]:[], who=g.some(x=>x[0]===f)?f:(g[0]||[])[0], v=g.filter(x=>x[0]===who).map(x=>x[1]); return v.length?[Math.min(...v),Math.max(...v),who]:[0,0,null]; }
function bpDetail(){
  const r=bpRow(BP.key); if(!r) return '';
  const p=planOf().path[r[0]], maker=((DATA.bp_catalog.meta||{})[r[0]]||[])[2], own=bpHas(r), rows=(r[7]||[]).filter(x=>typeof x[0]==='number'&&x[1]>0).map(x=>x[0]), sys=[...new Set(rows.flatMap(i=>mrow(i)[MR.SYS]||[]))], z=bpSize(r), d=bpDay(r);
  const type=bpGroup(r[3])[0]==='armour'?(r[4]||r[3]).split(' \u00b7 ').reverse().join(', '):bpType(r)||r[3];
  const f4=[['Type',esc(capWords(type))],...(z!=null?[['Size',z]]:[]),...(sys.length?[['System',sys.length>2?'All Three':sys.map(esc).join(', ')]]:[]),['Contracts',fmt(rows.length)],['Status',own?`Owned${d?', '+dayShort(d):bpProven(r)?'':', Marked'}`:r[5]?'From the Start':'Missing']];
  let h=`<div class="s-plate s-id"><div style="display:flex;flex-direction:column;min-width:0"><div style="display:flex;align-items:center;justify-content:space-between;gap:1rem"><div class="nm" title="${attrEsc(r[1])}" style="${r[1].length>26?'font-size:1.7rem':''}">${esc(r[1])}</div><span class="s-own">${trackBtn(r[0])}${PREFS&&!r[5]&&!bpProven(r)?`<button type="button" class="s-btn s" data-have="${attrEsc(r[0])}" aria-pressed="${own}">${own?'Marked':'I Have It'}</button>`:''}</span></div><div class="s-m">${esc(maker||'\u00a0')}</div>`+
    `<div class="s-f4" style="margin-bottom:.3rem">${f4.map(([a,b])=>`<div><span>${a}</span><b>${b}</b></div>`).join('')}</div></div>${bpPicOf(r,{now:1})}</div>`;
  if(!p) return h+(rows.length?bpContracts(rows):`<div class="s-plate" style="flex:1;display:flex;padding:.8rem"><div class="s-empty">${r[5]?'Yours From the Start':'No Contract Gives This'}</div></div>`)+recipeBox(r);
  const m=mrow(p[0]), f=p[2]&&ladder(p[2]).length?p[2]:null;
  let rep='';                             // under the contracts: what gives the blueprint comes first
  if(f){ const R=repOf(f), pv=R.source==='proven'&&R.proven, L=R.from.slice(0,pv?2:3), line=(a,b,c,d2)=>`<tr><td class="s-cutoff" title="${attrEsc(a)}">${esc(a)}</td><td class="s-r s-n">${b}</td><td class="s-r s-n">${c}</td><td class="s-r s-n">${d2}</td></tr>`;
    rep=`<section class="s-sec" style="flex:none"><div class="s-hd"><h2 style="display:flex;align-items:center;gap:.7rem"><span style="width:1.9rem">${coinHtml(f,undefined)}</span>Standing, ${esc(f)}</h2><span>Rep</span></div><div class="s-bd">${rulerSvg(f,p[1]?gateOf(p)[2]:null)}`+
      `<div class="s-two" style="display:grid;grid-template-columns:minmax(0,2.2fr) minmax(0,1fr);gap:1.4rem;margin-top:.1rem;min-height:6.6rem"><div style="min-width:0">${L.length||pv?`<table class="s-tb" style="table-layout:fixed"><colgroup><col><col style="width:4rem"><col style="width:7rem"><col style="width:6rem"></colgroup><tr><th>Your Rep Came From</th><th class="s-r">Runs</th><th class="s-r">Rep</th><th class="s-r">Minimum</th></tr>${pv?line(pv.reason,'','',fmt(pv.rep)):''}${L.map(x=>line(x[0],fmt(x[1]),x[2]==null?'':upTo(x[2],x[3]),fmt(x[4]))).join('')}</table>`:'<div class="s-empty" style="height:100%;box-sizing:border-box">No Contract Counted Yet</div>'}</div>`+
      `<div><span class="s-m" style="font-size:.86rem">Enter Your Rep</span>${repForm(f,true)}<span class="s-m" style="font-size:.86rem" id="repErr">Last Entered: ${R.entry?dayLong(R.entry.at):'Never'}</span></div></div></div></section>`; }
  const step=(i,c,t,a,b,s)=>`<div class="s-row" style="grid-template-columns:2.2rem minmax(0,1fr) auto;gap:.6rem;padding:.25rem 0">${discHtml(i,c)}<div style="min-width:0"><b class="s-cutoff" style="display:block">${esc(t)}</b><div class="s-m s-cutoff" style="font-size:.88rem">${a}</div></div><div class="s-r"><b>${b}</b><div class="s-m" style="font-size:.88rem">${s}</div></div></div>`;
  const info=(i,S,lo,hi,fac)=>[isOff(i)?OFF_NOW:'',S.length>2?'All Three Systems':S.join(' and '),gatesOf(i).length?`From ${esc(gateText(i))}`:'No Standing Needed',lo?`+${upTo(lo,hi)} Rep${fac&&fac!==(f||mrow(i)[MR.FAC])?', '+esc(fac):''}`:'No Rep',(payOf(i)||[])[0]?`${fmt(payOf(i)[0])} aUEC`:''].filter(Boolean).join(', ');
  // one step for each standing still missing, then the contract itself
  const ups=p[1]?gatesOf(p[0]).filter(x=>x[3]&&repOf(x[0]).runs.length).map(x=>[repOf(x[0]).runs[0],x]):[], g=gainOf(p[0],f);
  h+=secBox('Path','',ups.map(([u,x],i)=>step(i+1,i?'':'a',mrow(u[0])[MR.TITLE],info(u[0],u[4],u[1],u[2]),plural(Math.ceil(x[3]/u[1]),'Run'),`Until ${esc(x[1])}${ups.length>1?', '+esc(facShort(x[0])):''}`)).join('')+step(ups.length+1,ups.length?'':'a',m[MR.TITLE],info(p[0],m[MR.SYS]||[],...g),own?'Yours Already':bpGives(p[4]),`${own?'':'per Run, '}Pool of ${fmt(p[5])}`),'flex:none');
  return h+bpContracts(rows)+recipeBox(r)+rep;
}
function bpContracts(rows){
  const seen={}, L=[], sys=[...new Set(rows.flatMap(i=>mrow(i)[MR.SYS]||[]))];
  rows.forEach(i=>{ const m=mrow(i), pool=poolOf(i), miss=pool.filter(x=>!bpHas(x)).length, g=gainOf(i,m[MR.FAC]), G=gatesOf(i), k=[m[1],gateText(i),g[0],miss,pool.length,isOff(i)].join('|'); if(seen[k]||!m[1]) return; seen[k]=1; L.push([m,g,miss,pool.length,Math.max(0,...G.map(x=>x[3])),G,isOff(i)]); });
  L.sort((a,b)=>a[6]-b[6]||a[4]-b[4]||a[0][1].localeCompare(b[0][1]));
  const at=m=>DATA.missions.rows.indexOf(m), pays=L.some(x=>payOf(at(x[0])));
  return secBox('All Contracts With It in the Pool',sys.length>2?'All Three Systems':sys.join(', '),`<div class="s-scroll" style="flex:1"><table class="s-tb" style="table-layout:fixed;min-width:44rem"><colgroup><col>${(pays?[9.4,3.9,5.4,5.2,4.6,5.4]:[11.5,4.5,7,6.5,9.8]).map(w=>`<col style="width:${w}rem">`).join('')}</colgroup><tr><th>Contract</th><th>Standing</th><th class="s-r">Needed</th><th class="s-r">Rep to Go</th><th class="s-r">Rep</th>${pays?'<th class="s-r">aUEC</th>':''}<th class="s-r">Missing</th></tr>`+
    L.map(([m,g,a,b,gap,G,off])=>`<tr><td class="s-cutoff" title="${attrEsc(m[1])}">${esc(m[1])}</td><td class="s-cutoff">${G.map((x,i)=>i?`<div class="s-cutoff s-m" title="${attrEsc(x[0])}">${esc(x[1])}, ${esc(facShort(x[0]))}</div>`:`<div class="s-cutoff">${esc(x[1])}</div>`).join('')||'<span class="s-m">None Needed</span>'}</td><td class="s-r s-n">${G.map(x=>`<div>${fmt(x[2])}</div>`).join('')}</td><td class="s-r s-n">${off?`<span class="s-m">${OFF_NOW}</span>`:gap?G.map(x=>`<div>${x[3]?`<b>${fmt(x[3])}</b>`:'<span class="s-ok">Reached</span>'}</div>`).join(''):'<b class="s-ok">Open Now</b>'}</td><td class="s-r s-n">${g[0]?upTo(g[0],g[1]):'0'}</td>${pays?`<td class="s-r s-n">${(payOf(at(m))||[])[0]?fmt(payOf(at(m))[0]):'\u2013'}</td>`:''}<td class="s-r s-n"><span style="display:inline-flex;align-items:center;gap:.6rem">${a?`${pays?'':scaleBar(a,b,'','width:4.5rem;height:.5rem')}${a} of ${b}`:pays?'None':'Pool Complete'}</span></td></tr>`).join('')+'</table></div>','flex:1');
}
// the faction's standings on one scale: what is counted, what is missing to the target
function rulerSvg(f,target){
  const R=repOf(f), L=ladder(f), W=880, have=R.have, after=v=>(L.find(x=>x[1]>v)||[])[1], goal=target||R.need||null, end=Math.max(have,after(goal||have)||0,goal||0)||1000;
  const mx=niceScale(end*1.03,6), x=v=>1+Math.min(1,v/mx.max)*(W-2), short=v=>v>=1e6?+(v/1e6).toFixed(2)+'M':v>=1e5?+(v/1e3).toFixed(1)+'k':fmt(v), hx=x(have), gx=goal?x(goal):-99, wide=t=>t.length*6.8, n1=v=>v.toFixed(1);
  let s=`<rect x="0" y="62" width="${W}" height="22" rx="2" style="fill:var(--track)"/><rect x="0" y="83" width="${W}" height="1" style="fill:var(--ln)"/><rect x="1" y="63" width="${n1(Math.max(0,hx-1))}" height="20" style="fill:var(--accent)"/>`;
  if(goal) for(let i=hx+4;i<gx-4;i+=6) s+=`<path d="M${n1(i)} 83l6-20" style="stroke:var(--g2)" stroke-width="1.3"/>`;
  for(let i=0;i<=mx.n*10;i++) s+=`<path d="M${n1(x(i*mx.s/10))} 86V${i%10?i%5?91:94:98}" style="stroke:var(${i%5?'--g4':'--g2'})"/>`;
  for(let i=0;i<=mx.n;i++) s+=`<text x="${n1(x(i*mx.s))}" y="112" font-size="12.5" text-anchor="${i===0?'start':i===mx.n?'end':'middle'}">${short(i*mx.s)}</text>`;
  // a standing's name stands right of its mark, else left of it, else only the mark is drawn
  const M=L.filter(q=>q[1]<=mx.max), at=M.map(q=>x(q[1])); let free=0;
  M.forEach(([n,v],i)=>{ if(v===goal) return; const t=esc(n)+(v?' '+short(v):''), px=at[i], room=i+1<M.length?at[i+1]:W, r=px+8+wide(t)<room&&px>=free, l=!r&&px-8-wide(t)>Math.max(free,i?at[i-1]:0);
    s+=`<path d="M${n1(px)} ${r||l?46:56}V83" style="stroke:var(--g3)"/>`; if(r||l){ s+=`<text x="${n1(px+(r?6:-6))}" y="57" font-size="13" text-anchor="${r?'start':'end'}">${t}</text>`; free=r?px+8+wide(t):px; } });
  const span=(a,b)=>`<path d="M${n1(a)} 28v12M${n1(b)} 28v12M${n1(a)} 34H${n1(b)}" fill="none" style="stroke:var(--g2)"/>`, lab=`${R.source==='entry'?'Your':'Minimum'} Rep ${fmt(have)}`, inside=hx-1>wide(lab)+20;
  if(have>0) s+=span(1,hx)+(inside?`<rect x="${n1((hx+1)/2-wide(lab)/2-6)}" y="26" width="${n1(wide(lab)+12)}" height="16" style="fill:var(--panel)"/><text class="t" x="${n1((hx+1)/2)}" y="39" font-size="14" text-anchor="middle">${lab}</text>`:`<text class="t" x="1" y="22" font-size="14">${lab}</text>`);
  if(goal){ const mid=(hx+gx)/2, t=`${esc((L.find(q=>q[1]===goal)||[''])[0])} ${short(goal)}`, right=gx+14+wide(t)*1.15<W, gap=fmt(goal-have), clash=!inside&&have>0&&mid-wide(gap)/2<wide(lab)+12;
    s+=span(hx,gx)+(clash?'':`<text class="t" x="${n1(mid)}" y="22" font-size="14.5" text-anchor="middle">${gap}</text>`)+`<path d="M${n1(gx)} 14V83" style="stroke:var(--accent-text)" stroke-width="2"/><text class="t" x="${n1(gx+(right?9:-9))}" y="${right?26:mid+wide(gap)/2>gx-14-wide(t)*1.15?0:22}" font-size="15" text-anchor="${right?'start':'end'}">${t}</text>`; }
  return `<svg class="s-rul" viewBox="0 -14 ${W} 130" style="width:100%;display:block" font-family="Bahnschrift, Arial" role="img" aria-label="${lab}">${s}</svg>`;
}

// ==== reputation ====
const REP={f:null};
function secReputation(){
  if(!DATA.missions||!DATA.csr){ $('#content').innerHTML=`<div class="s-page">${headBox('Reputation')}${NO_DATA}</div>`; return; }
  const P=planOf(), stand=DATA.csr.stand, nb=f=>(stand[f]||[]).reduce((a,x)=>a+x[3].length,0), on1=k=>repOn(repOf(k)), part=k=>repOf(k).need?repPart(k):-1;
  const L=Object.keys(P.rep).sort((a,b)=>on1(b)-on1(a)||(on1(a)?part(b)-part(a):nb(b)-nb(a))||a.localeCompare(b));
  if(!P.rep[REP.f]) REP.f=L[0];
  const f=REP.f, r=repOf(f), S=stand[f]||[], on=repOn(r), at=S.reduce((a,x,i)=>r.have>=x[1]?i:a,0), nx=S[at+1], mb=Math.max(1,...S.map(x=>x[3].length)), own=r.source==='entry';
  const facs=L.map(k=>{ const q=repOf(k), o=repOn(q); return `<button type="button" class="s-ring s-hov ${k===f?'s-sel':''} ${o?'':'off'}" data-facsel="${attrEsc(k)}" title="${attrEsc(k)}">${coinOf(k)}<span class="s-cutoff" style="display:block">${esc(facName(k))}</span><small class="s-cutoff" style="display:block">${facTrack(k)&&!o?esc(facTrack(k)):(facTrack(k)?esc(facTrack(k))+', ':'')+(!ladder(k).length?`${fmt(q.have)} Rep`:o?esc((q.now||'Neutral').replace(' Guild Member','').replace('Security Contractor','Security')):'Not Counted')}</small></button>`; }).join('');
  const head=`<div class="s-plate s-rh">${coinOf(f)}<div style="min-width:0"><div style="display:flex;justify-content:space-between;align-items:baseline;gap:1rem"><b class="s-cutoff" style="font-size:1.25rem">${esc(f)}</b><span class="s-m" style="font-size:.86rem;flex:none">${S.length?`${plural(S.reduce((a,x)=>a+x[2],0),'Contract')}, ${plural(nb(f),'Blueprint')}`:'No Standings'}</span></div>`+
    `<div style="display:grid;grid-template-columns:minmax(7rem,auto) minmax(0,1fr) auto;gap:1.5rem;margin-top:.4rem;white-space:nowrap"><div><span class="s-m" style="font-size:.88rem">${own?'Your':'Minimum'} Rep</span><div class="big s-key">${on?fmt(r.have):'\u2013'}</div>${on?esc(r.now||(S.length?'Neutral':'')):'<span class="s-m">Not Counted Yet</span>'}</div><div style="min-width:0"><span class="s-m" style="font-size:.88rem">Enter Your Rep</span>${repForm(f)}<span class="s-m s-cutoff" style="font-size:.84rem;display:block" id="repErr">${r.source==='proven'?esc(r.proven.reason):r.entry?`Entered ${dayLong(r.entry.at)}`:'None Yet'}</span></div>`+
    `<div class="s-r">${r.next?`<span class="s-m" style="font-size:.88rem">Rep to ${esc(r.next)}</span><div class="big">${fmt(r.gap)}</div>`:''}</div></div></div></div>`;
  const steps=S.map(([n,th,c,b],i)=>{ const got=on&&i<=at, to=i===at+1, dim=got||to?'':'s-m'; return `<div class="s-row s-st ${to?'s-sel':''}"><svg viewBox="0 0 16 16" style="width:1rem"><circle cx="8" cy="8" r="7" style="fill:${got?'var(--accent)':'var(--track)'};stroke:${dim?'var(--g4)':'var(--accent-text)'}" stroke-width="1.5"/></svg><span class="s-cutoff ${dim}">${esc(n)}</span><span class="s-r s-m s-n">${fmt(th)}</span><span class="s-r s-n ${dim}">${fmt(c)}</span><span style="${dim?'opacity:.45':''}">${scaleBar(b.length,mb)}</span><b class="s-r s-n ${dim}">${fmt(b.length)}</b></div>`; }).join('');
  const paid=payAny()&&r.runs.some(c=>payOf(c[0]));
  const runs=r.runs.map(c=>{ const pool=poolOf(c[0]), miss=pool.filter(x=>!bpHas(x)).length; return `<div class="s-row" style="grid-template-columns:minmax(0,1fr) ${paid?'4.6rem 4.8rem 4.8rem 2.6rem':'7rem 3rem'};gap:.8rem;padding:.2rem 0"><div style="min-width:0"><div class="s-cutoff">${esc(mrow(c[0])[MR.TITLE])}</div><span class="s-m s-cutoff" style="font-size:.84rem;display:block">${[c[4].length>2?'All Three Systems':c[4].map(esc).join(' and '),!pool.length?'No Blueprints':miss?bpGives(miss):'Pool Complete'].filter(Boolean).join(', ')}</span></div><span class="s-r s-n">${upTo(c[1],c[2])}</span>${paid?[0,1].map(k=>`<span class="s-r s-n">${(payOf(c[0])||[])[k]?fmt(payOf(c[0])[k]):'\u2013'}</span>`).join(''):''}<b class="s-r s-n">${c[3]?fmt(c[3]):''}</b></div>`; }).join('');
  let opens='';
  if(nx){ const kinds={}, miss=nx[3].map(bpRow).filter(x=>x&&!bpHas(x)), first=miss.filter(x=>{ const k=bpGroup(x[3])[0]+bpType(x); return kinds[k]?false:(kinds[k]=true); }), three=first.concat(miss.filter(x=>!first.includes(x))).slice(0,3);
    opens=secBox('Opens at '+esc(nx[0]),`${plural(nx[2],'Contract')}, ${plural(nx[3].length,'Blueprint')}`,three.length?`<div style="display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:.8rem;flex:1">${three.map(x=>`<button type="button" class="s-tile" data-bp="${attrEsc(x[0])}" title="${attrEsc(x[1])}">${bpPicOf(x,{st:'height:auto;flex:1;min-height:3.8rem'})}<span style="font-size:.92rem">${esc(x[1])}</span></button>`).join('')}</div>`:`<div class="s-empty" style="min-height:5rem">${nx[3].length?'You Own All of Them':'No New Blueprints at This Standing'}</div>`,'flex:1'); }
  $('#content').innerHTML=`<div class="s-page">${headBox('Reputation',P.counted[1]?`Counted From ${fmt(P.counted[0])} of ${fmt(P.counted[1])} Contracts${P.counted[0]<P.counted[1]?', the Rest Have No Known Rep':''}`:'No Contract Counted Yet')}<div class="s-rep s-dn">${secBox('Factions','Nearest to the Next Standing First',`<div class="s-facs">${facs}</div>`)}<div class="s-col" style="gap:.7rem">${head}`+
    (S.length?secBox('What Each Standing Opens','Contracts, New Blueprints',steps):'')+secBox('Most Rep per Run, Open Now',runs?(paid?'Rep, aUEC, aUEC per Hour, Runs':'Rep per Run, Runs'):'',runs||'<div class="s-empty" style="min-height:3.4rem">No Open Contract</div>',opens?'':'flex:1')+opens+'</div></div></div>';
  $('#content').querySelectorAll('[data-facsel]').forEach(b=>b.onclick=()=>{ REP.f=b.dataset.facsel; redraw(); });
}

// ==== ships ====
let SHIP=null, SHIP_SORT='most';
function secShips(){
  const L=shipsOf().list.slice(), top=L.length?L[0].h:1, year=L.reduce((a,s)=>s.last>a?s.last:a,'').slice(0,4);
  if(SHIP_SORT==='last') L.sort((a,b)=>b.last.localeCompare(a.last)||b.h-a.h); if(SHIP_SORT==='name') L.sort((a,b)=>a.n.localeCompare(b.n));
  const card=(s,i)=>`<button type="button" class="s-ship ${i?'':'big'}" data-ship="${attrEsc(s.n)}"><span class="im">${picHtml('ship',s.c,{s:i?480:1600,now:i<9})}</span><span class="cp"><span class="l1"><span class="s-cutoff">${esc(s.n)}</span><b>${hrs(s.h)} <small>h</small></b></span><small class="l2"><span>${i?(s.last.slice(0,4)===year?dayShort:dayLong)(s.last):'Last Flown '+dayLong(s.last)}</span><span>${s.size?s.size[0].toFixed(1)+' m':''}</span></small>${scaleBar(s.h,top)}</span></button>`;
  $('#content').innerHTML=`<div class="s-page"><div class="s-head"><h1>Ships <span class="s-m" style="font-size:1rem;margin-left:.8rem;font-weight:var(--w-text)">${L.length?`${fmt(L.length)} Flown`:''}</span></h1><div class="s-seg">${[['most','Most Flown'],['last','Last Flown'],['name','Name']].map(([k,t])=>`<button type="button" data-ssort="${k}" class="${SHIP_SORT===k?'on':''}">${t}</button>`).join('')}</div></div>`+
    (L.length?`<div class="s-ships">${L.map(card).join('')}</div>`:'<div class="s-empty">Each ship shows here after its first flight</div>')+'</div>';
  $('#content').querySelectorAll('[data-ssort]').forEach(b=>b.onclick=()=>{ SHIP_SORT=b.dataset.ssort; redraw(); });
}
function secShip(){
  const D=shipsOf(), L=D.list, s=L.find(x=>x.n===SHIP)||L[0]; if(!s){ section='ships'; render(); return; }
  const rank=L.indexOf(s), ord=A().order||[], n=ord.length||1, lost=s.lost.slice().reverse(), since=D.since?`Since ${MON[D.since.slice(5,7)-1]} ${D.since.slice(0,4)}`:'', num={};
  lost.forEach((x,i)=>{ (num[x[1]]=num[x[1]]||[]).push(i+1); });
  const red=t=>`<span class="s-red">${t}</span>`, mark=p=>{ const a=num[p]; return !a?'':' '+(a.length<3?a.map(red).join(' '):red(`${a[0]}\u2013${a[a.length-1]}`)); };
  const gaps=(D.gaps||[]).map(g=>{ const ix=g.map(p=>ord.indexOf(p)).filter(i=>i>=0); if(!ix.length) return ''; const a=Math.min(...ix), b=Math.max(...ix); return `<div style="left:${(100*a/n).toFixed(2)}%;width:${(100*(b-a+1)/n).toFixed(2)}%"><span>${a===b?'Not Logged':`Losses Not Logged, ${esc(pShort(ord[a]))} to ${esc(pShort(ord[b]))}`}</span></div>`; }).join('');
  const spot=p=>p?[esc(p[0]),slotHtml('place',p[2]==='place'?p[0]:'',{sil:p[2]==='system'?'unknown':p[2]})]:['<span class="s-m">Unknown</span>',slotHtml('place','',{sil:'unknown'})];
  const kp=[...(D.since?[[fmt(s.takeoffs),'Take-offs',since]]:[]),[fmt(lost.length),lost.length===1?'Loss':'Losses','Known']];
  const facts=[...(s.size?[['Length',s.size[0].toFixed(1)+' m'],['Width',s.size[1].toFixed(1)+' m'],['Height',s.size[2].toFixed(1)+' m']]:[]),['First Flown',s.p0?esc(pLabel(s.p0)):dayLong(s.first)],['Last Flown',dayLong(s.last)]];
  const fl=s.flights.map(([at,sec,a,b])=>{ const x=spot(a), y=spot(b); return `<div class="s-row s-fl"><span class="s-m">${dayShort(at)}</span>${x[1]}<span class="s-cutoff">${x[0]}</span><span class="s-m">\u2192</span>${y[1]}<span class="s-cutoff">${y[0]}</span><span>${sec==null?'':sec<60?'<1 min':fmt(Math.round(sec/60))+' min'}</span></div>`; }).join('');
  const ls=lost.map((x,i)=>`<div class="s-row s-ls">${red(i+1)}<span class="s-m">${dayLong(x[0])}</span><span class="${x[4]?'s-cutoff':'s-m'}">${x[4]?esc(x[4][0])+(x[4][1]&&x[4][1]!==x[4][0]?', '+esc(x[4][1]):''):'Unknown'}</span><span>${p2Cause(x[2])}</span></div>`).reverse().join('');
  $('#content').innerHTML=`<div class="s-page"><div class="s-plate s-one"><div style="display:flex;flex-direction:column">${goLink('ships','\u2039 Ships','s-m')}<div class="nm ${s.n.length>14?'long':''}">${esc(s.n)}</div><span class="s-m">${esc(s.man)}</span><div class="hh s-key">${hrs(s.h)} <span>h</span></div><span style="font-size:1.1rem">${rank?`No. ${fmt(rank+1)} of ${fmt(L.length)} Ships`:'Your Most Used Ship'}</span>`+
    `<div class="s-k3">${kp.map(([v,t,k])=>`<div><b>${v}</b>${t}<i>${k}</i></div>`).join('')}</div></div><div class="pic">${picHtml('ship',s.c,{s:1600,now:1})}${s.size?`<div class="s-dim">${s.size[0].toFixed(1)} m</div>`:''}</div>`+
    `<div style="display:flex;flex-direction:column;gap:.8rem"><div class="s-facts">${facts.map(([k,v])=>`<div><span>${k}</span><b>${v}</b></div>`).join('')}</div>`+
    (L.length>1?`<div style="margin-top:auto"><span class="s-m" style="font-size:.88rem">Other Ships</span><div style="display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:.6rem;margin-top:.4rem">${L.filter(x=>x!==s).slice(0,2).map(x=>`<button type="button" class="s-tile" data-ship="${attrEsc(x.n)}" title="${attrEsc(x.n)}">${slotHtml('ship',x.c,{st:'height:4.4rem'})}<span style="text-align:left">${esc(x.n)} <span class="s-m">${hrs(x.h)} h</span></span></button>`).join('')}</div></div>`:'')+'</div></div>'+
    secBox('Hours by Patch',lost.length?'Numbers Mark a Loss':'',colsHtml(ord.map(p=>[esc(pShort(p))+mark(p),s.per[p]||0,1,hrs(s.per[p]||0)]),{st:'min-height:8rem',below:gaps?`<div class="s-gap">${gaps}</div>`:''}),'flex:1')+
    `<div class="s-grid s-two" style="grid-template-columns:minmax(0,1fr) minmax(0,1fr)">${secBox('Last Flights',since,`<div class="s-four">${fl||`<div class="s-empty">${D.since?'No Flight Recorded':'Record Telemetry to See Flights'}</div>`}</div>`)}`+
    secBox('Where It Was Lost',[lost.length?`${fmt(lost.length)} Known`:'',s.self?`${plural(s.self,'Self-Destruct')} Not Counted`:''].filter(Boolean).join(', '),`<div class="s-four">${ls||'<div class="s-empty">No Loss Known</div>'}</div>`)+'</div></div>';
}
"""
