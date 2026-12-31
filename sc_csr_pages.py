"""The redesigned pages of the dashboard: Overview, What's Next, Blueprints, Reputation, Ships and Ship.
Styling and script, on top of sc_csr_steel.py. The data comes from sc_csr_data.py (DATA.csr and the
"csr" block of each account) and from sc_stats' own numbers."""

PAGES_CSS = r"""
/* ==== overview ==== */
.s-av{width:3.7rem;height:3.7rem;border-radius:50%;flex:none;display:grid;place-items:center;overflow:hidden;color:var(--lb);background:var(--slot);box-shadow:0 0 0 2px var(--cut),0 0 0 3px var(--dm),0 .4rem .7rem rgba(0,0,0,.5)}
.s-av img{width:100%;height:100%;object-fit:cover}.s-av svg{width:1.6rem;height:1.6rem}
.s-rings{display:flex;justify-content:space-around;margin:auto 0}
.s-ring{text-align:center!important;flex:1;min-width:0;white-space:nowrap;font-size:.9rem;font-weight:var(--w-strong)!important;line-height:1.3;border:0;padding:0;border-radius:.3rem;color:var(--tx)}
.s-ring small{display:block;font-weight:var(--w-text);color:var(--lb);font-size:.8rem;overflow:hidden;text-overflow:ellipsis}.s-ring .s-coin{width:6.6rem;margin:0 auto .3rem}.s-ring:hover .s-coin{filter:brightness(1.18)}
.s-tiles{display:grid;grid-template-columns:repeat(4,1fr);gap:.6rem}
.s-tile{display:flex;flex-direction:column;min-width:0;border:0;padding:0;color:inherit}.s-tile .s-slot{height:4.5rem;flex:none;align-self:stretch}
.s-tile>span:last-child{font-size:.82rem;text-align:center;padding-top:.25rem;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;align-self:stretch}.s-tile:hover .s-slot{outline:1px solid var(--accent-text)}
/* ==== what's next ==== */
.s-hero{display:grid;grid-template-columns:21.5rem minmax(0,1fr);gap:1.6rem;padding:.8rem}.s-hero .s-slot{height:10.8rem;background:var(--stage)}
.s-hero .nm{font-size:3rem;font-weight:var(--w-strong);line-height:1.05;margin-top:-.6rem}
.s-cards{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:.9rem}
.s-trk{display:grid;grid-template-columns:6.9rem minmax(0,1fr) auto;gap:.7rem;align-items:center;padding:.6rem .8rem .6rem .6rem;white-space:nowrap;border:0;text-align:left;font:inherit;color:inherit}
.s-page .s-btn.s-tgl{width:6.4rem;gap:.45rem;padding:0}.s-tgl svg{width:.7rem;height:.82rem;fill:none;stroke:currentColor;stroke-width:1.4;stroke-linejoin:round;flex:none}.s-page .s-btn.s-tgl.on{color:var(--accent-hi);border-color:var(--accent-hi)}.s-tgl.on svg{fill:currentColor}
button.s-trk{cursor:pointer}button.s-trk:hover{filter:brightness(1.1)}.s-trk .s-slot{height:4.5rem}.s-trk b{font-size:1.1rem;display:block}.s-trk>div{min-width:0}.s-trk .s-coin{width:3rem}
.s-mis{flex:1 1 auto;min-height:14.6rem}
.s-route.t{grid-template-columns:minmax(0,1fr)}.s-route.t .s-stops{grid-template-columns:repeat(4,minmax(0,1fr))}.s-misg{display:grid;grid-template-columns:minmax(0,1.15fr) minmax(0,1fr);gap:.9rem;flex:1 1 14.6rem;min-height:14.6rem}.s-misg>*{min-height:0;min-width:0}.s-gat .s-bd{min-height:0;display:flex;flex-direction:column}.s-gatl{overflow:hidden auto;flex:1;min-height:0;margin:-.3rem -.6rem;padding:0 .6rem}
.s-gr{grid-template-columns:1.25rem minmax(0,1fr) auto;gap:.75rem;min-height:2.6rem;width:100%;box-sizing:border-box;padding:.15rem .2rem}.s-have{display:block;color:var(--lb);font-size:.84rem;padding:.1rem .2rem}.s-gn{min-width:0;text-align:left}.s-gn b{display:block}.s-gn small{display:block;color:var(--lb);font-size:.82rem}.s-got b{color:var(--lb)}.s-minego{height:1.8rem;padding:0 .9rem;margin:-.4rem -.4rem -.4rem .9rem;font-size:.9rem}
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
.s-scroll{overflow:auto;min-height:0}
.s-sz{position:absolute;right:.3rem;top:.2rem;font-size:.72rem}
.s-rul text{fill:var(--lb)}.s-rul .t{fill:var(--tx);font-weight:var(--w-strong)}
.s-box{position:absolute;left:.3rem;top:.3rem;width:1.15rem;height:1.15rem;border-radius:.22rem;background:var(--wellbg);box-shadow:var(--well);display:grid;place-items:center}.s-box svg{width:.8rem;height:.8rem}.s-mk[disabled]{cursor:default}.s-mk[disabled] .s-box{opacity:.55}.s-mk[disabled]:hover .s-slot{outline:0}
.s-imp{width:min(44rem,calc(100vw - 2rem));max-height:calc(100vh - 3rem);text-align:left}.s-imp .s-bd{padding:1rem 1.2rem 1.1rem;overflow:auto}.s-imp textarea{height:15rem;padding:.6rem .8rem;resize:none;line-height:1.5}.s-imp .n3{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:.8rem;margin-bottom:.9rem}.s-imp .n3>div{padding:.55rem .9rem}.s-imp .n3 b{font-size:1.9rem;line-height:1.1}
.s-imp .two{display:grid;grid-template-columns:minmax(0,1.2fr) minmax(0,1fr);gap:1.4rem}.s-imp h2{font-size:1.05rem;margin:0 0 .3rem}.s-imp .ls{height:14.2rem;overflow:auto}.s-imp .ls>*{min-height:2.35rem;width:100%;text-align:left}.s-imp .nw{grid-template-columns:3rem minmax(0,1fr) auto;gap:.7rem}.s-imp .nw .s-slot{height:1.85rem}.s-imp .nw .s-box{position:static}.s-imp .un{grid-template-columns:minmax(0,1fr) auto;gap:.6rem}.s-imp .ft{display:flex;align-items:center;gap:.6rem;margin-top:1rem}.s-imp .ft .s-err{margin-right:auto}
@media(max-width:700px){.s-imp .two{grid-template-columns:minmax(0,1fr)}.s-imp .ls{height:auto;max-height:12rem}}
/* ==== reputation ==== */
.s-rep{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.04fr);gap:.7rem;flex:1}
.s-facs{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));grid-auto-rows:1fr;gap:.2rem;flex:1}.s-facs .s-ring{padding:.2rem 0 .1rem}.s-facs .s-ring .s-coin{width:3.5rem;margin:0 auto}.s-facs .s-ring{line-height:1.2}.s-facs .off{font-weight:var(--w-text)!important;color:var(--lb)}
.s-facm{all:unset;box-sizing:border-box;cursor:pointer;display:block;width:100%;flex:none;height:2.1rem;line-height:2.1rem;text-align:center;color:var(--lb);border-top:1px solid var(--l2)}.s-facm:hover{color:var(--tx)}.s-facm:focus-visible{outline:2px solid var(--tx);outline-offset:-2px}.s-facm:disabled{cursor:default;opacity:.5}
.s-facs .s-sel{box-shadow:0 0 0 2px var(--accent-hi)!important}
.s-rh{display:grid;grid-template-columns:6.6rem minmax(0,1fr);gap:1.2rem;padding:.9rem 1.1rem;align-items:center}.s-rh .big{font-size:2.2rem;font-weight:var(--w-strong);line-height:1.1}
.rp-l{display:flex;align-items:center;gap:.8rem;min-height:2.6rem;padding:.3rem 1.1rem;color:var(--lb);flex:none}.rp-l b{color:var(--tx)}.rp-l i{width:.55rem;height:.55rem;border-radius:50%;background:var(--warn);flex:none}.rp-l i.ok{background:var(--ok)}.rp-l .s-btn{margin-left:auto;flex:none}@media(max-width:900px){.rp-w{display:none}}
.rp-by{display:flex;align-items:center;gap:.6rem;color:var(--lb)}.rp-by small{font-size:.82rem}.s-page .s-rh.rp-h{grid-template-columns:4.2rem minmax(0,1fr) auto}.s-page .rp-h>.s-coin{width:4.2rem}.rp-h b{display:block;font-size:1.35rem;line-height:1.25}.rp-h span{display:block;font-size:.88rem}
.rp-k{display:grid;grid-template-columns:minmax(0,1fr) 7.4rem;align-items:center;gap:.8rem;margin:0 -.5rem;padding:0 .5rem;border-top:1px solid var(--l2)}.rp-k:first-child{border:0}.rp-k.ed{grid-template-columns:minmax(0,1fr) 13rem}
.rp-b{all:unset;box-sizing:border-box;display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.5fr) minmax(0,1.3fr);gap:.8rem;align-items:center;min-height:2.6rem;min-width:0}button.rp-b{cursor:pointer}.rp-b small{display:block;color:var(--lb);font-size:.8rem}.rp-k.ed .rp-b>:last-child{display:none}
.rp-n{all:unset;box-sizing:border-box;cursor:pointer;display:flex;align-items:center;justify-content:flex-end;gap:.6rem;height:2.1rem}.rp-n b{font-size:1.1rem}.rp-n .csr-ic{width:.9rem;height:.9rem;color:var(--lb)}.rp-n:hover .csr-ic{color:var(--accent-text)}button.rp-b:focus-visible,.rp-n:focus-visible{outline:2px solid var(--tx);outline-offset:1px}
.rp-e form{margin:.2rem 0!important}.rp-e small:empty{display:none}.s-st{grid-template-columns:1.3rem minmax(0,1fr) 5rem 3.5rem 7rem 2.2rem;gap:.7rem;padding:.22rem .7rem;margin:0 -.7rem}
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
@media(max-width:900px){.s-hero,.s-rep,.s-one{grid-template-columns:minmax(0,1fr);height:auto;min-height:0}.s-cards,.s-kinds,.s-two{grid-template-columns:minmax(0,1fr)!important}.s-ships{grid-template-columns:repeat(2,minmax(0,1fr))}.s-one .pic{height:18rem}.s-f4{flex-wrap:wrap;gap:.6rem 0}
  .s-route{grid-template-columns:minmax(0,1fr)}.s-stops,.s-route.t .s-stops{grid-template-columns:repeat(3,minmax(0,1fr));row-gap:.8rem}.s-need{grid-template-columns:2.4rem minmax(0,1fr) 4rem}.s-need>:nth-child(n+3):not(:nth-child(5)){display:none}.s-facs{grid-template-columns:repeat(3,minmax(0,1fr))}.s-sec{overflow-x:auto}}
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
const BP_GROUPS=[['armour','Armor',['Armor','Flight suits']],['comp','Ship Components',['Ship components']],['fps','FPS Weapons',['FPS weapons']],['sw','Ship Weapons',['Ship weapons']],['gear','Magazines & Gear',null]];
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
  if(g==='armour') return r[3]==='Flight suits'?'Flight Suit':'Armor';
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
function bpPinsSet(l){ const m=prefGet('pins','csr_bp_pins'); m[currentAccount]=l; prefSet('pins','csr_bp_pins',m); }
function bpToggle(k){
  const m=prefGet('pins','csr_bp_pins'), had=m[currentAccount]||[], l=had.filter(x=>x!==k);
  if(l.length===had.length) l.unshift(k);
  m[currentAccount]=l; prefSet('pins','csr_bp_pins',m); if(l.length>had.length) nxFront(k); redraw();
}
// tracked and still missing, the fewest runs first, the ones without a way last
const runsOf=x=>x[1]?x[1][6]+(isOff(x[1][0])?1e6:0):1e9;
const bpTodo=()=>bpPins().map(bpRow).filter(r=>r&&!bpHas(r)).map((r,i)=>[r,planOf().path[r[0]],i]).sort((a,b)=>runsOf(a)-runsOf(b)||a[2]-b[2]);
const bpGives=n=>n===1?'1 New Blueprint':`1 to ${Math.min(3,n)} New Blueprints`;
const PIN_SVG='<svg viewBox="0 0 12 14" aria-hidden="true"><path d="M2 1h8v12L6 9.6 2 13z"/></svg>';       // a bookmark, filled while tracked
const trackBtn=k=>{ const on=bpPins().includes(k); return `<button type="button" class="s-btn s s-tgl ${on?'on':''}" data-track="${esc(k)}">${PIN_SVG}${on?'Untrack':'Track'}</button>`; };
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
const repLink=w=>w!=='Minimum Rep'||PIC_OFF?w:`<a href="#" class="s-m" data-rk="start" title="Read Rep From mobiGlas">${w}</a>`;
const repWord=fs=>{ const on=fs.map(repOf).filter(repOn); return !on.length?'':on.every(r=>r.source==='entry')?'Your Rep':'Minimum Rep'; };
const coinOf=f=>coinHtml(f,repPart(f),{own:repOf(f).source==='entry'});
async function repSave(f,v){
  const r=await fetch('/api/rep',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({channel:currentChannel,account:currentAccount,faction:f,rep:v})}).then(r=>r.json()).catch(()=>({ok:false,error:'CSR is not running.'}));
  if(!r.ok) return r.error||'Not saved.';
  A().csr.plan=r.plan; REP.edit=''; if(section==='reputation') repRedo(`[data-repedit="${CSS.escape(f)}"]`); else redraw(); return '';
}
const repForm=(f,btn)=>{ const e=repOf(f).entry; return `<form data-repform="${attrEsc(f)}" style="display:flex;gap:.5rem;margin:.25rem 0 .2rem"><input class="s-inp" name="rep" inputmode="numeric" autocomplete="off" placeholder="Rep" aria-label="Your Rep With ${attrEsc(f)}" value="${e?fmt(e.rep):''}">${btn?'<button class="s-btn" type="submit">Save</button>':''}</form>`; };
document.addEventListener('submit',e=>{ const f=e.target.closest('[data-repform]'); if(!f) return; e.preventDefault();
  const k=f.dataset.repform, v=f.rep.value.trim(), had=repOf(k).entry, go=()=>repSave(k,v).then(err=>{ const n=$('#repErr'); if(err&&n){ n.textContent=err; n.className='s-err'; } });
  if(!v&&!had) repEdit('');
  else if(!v) sureAsk({at:f.rep,t:'Remove Your Rep?',n:`${facName(k)}, ${fmt(had.rep)}`,lost:1,go:'Remove'},go,()=>{ f.rep.value=fmt(had.rep); }); else go(); });
// from: the page a ship was opened from, from one ship to the next it stays
const openShip=n=>{ if(section!=='ship') SHIP_FROM=section; SHIP=n; gotoSec('ship'); };
document.addEventListener('click',e=>{
  const at=k=>{ const x=e.target.closest(`[data-${k}]`); return x&&x.dataset[k]; }; let v;
  if(v=at('track')){ bpToggle(v); if(!document.activeElement||document.activeElement===document.body){ const b=document.querySelector(`.s-tgl[data-track="${CSS.escape(v)}"],[data-track="${CSS.escape(v)}"]`); if(b) b.focus({preventScroll:true}); } }      // the page was drawn anew, the keyboard stays there
  else if(v=at('next')){ nxFront(v); gotoSec('next'); }
  else if(v=at('bp')){ bpFrom(); Object.assign(BP,{key:v,had:null,tab:''}); gotoSec('blueprints'); }
  else if(v=at('bpgrp')){ bpReset(); Object.assign(BP,{key:null,grp:v}); gotoSec('blueprints'); }
  else if(v=at('fac')){ REP.f=v; gotoSec('reputation'); }
  else if(e.target.closest('[data-shipback]')) gotoSec(SECTIONS[SHIP_FROM]?SHIP_FROM:'ships');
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
  const top=shipsOf().list.map(s=>[s,shipHours(s)]).filter(x=>x[1]>0).sort((a,b)=>b[1]-a[1]).slice(0,3);
  const days=csrOf().days, ord=A().patch_playtime||[], w=era?ord.findIndex(x=>inEra(era,x[0])):-1;
  const byDay=!!(days&&days.length), cut=!none&&!byDay&&w>0;
  const cols=none?'<div class="s-empty">Playtime Shows After the First Session</div>'
    :byDay?colsHtml(days.slice(-14).map(([d,h])=>[dayShort(d),h,1,hrs(h)]),{k:2,h:1.35})
    :colsHtml(ord.map(([k,h])=>[esc(pShort(k)),h,inScope(k),hrs(h),`data-col="${attrEsc(k)}" title="${attrEsc(pLabel(k))}"`]),{k:2,h:1.3,mk:cut?`<span class="mk" style="left:${(100*w/ord.length).toFixed(2)}%"></span>`:''});
  const m=v.missions||{total:0,rate:0}, uee=p&&/(\d{4})$/.exec(p.enlisted||''), sub=p?[uee?`Enlisted ${uee[1]}`:'',p.org_name?esc(p.org_name):''].filter(Boolean).join(', '):'';
  const fs=Object.keys(planOf().rep).filter(f=>ladder(f).length).sort((a,b)=>repOf(b).done-repOf(a).done||repOf(b).have-repOf(a).have).slice(0,5);
  const got=((A().career||{}).blueprints||[]).slice(0,4), todo=(r=>r&&[r,planOf().path[r[0]]])(nxLead()), st=todo?bpStatus(todo[0]):[];
  const rings=fs.map(f=>`<button type="button" class="s-ring" data-fac="${attrEsc(f)}">${coinOf(f)}${esc(facShort(f))}<small>${repOn(repOf(f))?esc(repOf(f).now||'Neutral'):'Unknown'}</small></button>`).join('');
  const tiles=got.map(r=>`<button type="button" class="s-tile" ${r[6]?`data-bp="${attrEsc(r[6])}"`:'data-goto="blueprints"'} title="${attrEsc(r[0])}">${slotHtml('item',r[8],{sil:bpSil(r[1],r[2])})}<span>${esc(r[0])}</span></button>`).join('');
  $('#content').innerHTML=`<div class="s-page s-over"><div class="s-head"><h1>Overview</h1><div class="rt"><div class="s-who"><div class="s-av">${p&&p.avatar?`<img src="${p.avatar}" alt="">`:icon('profile')}</div><b>${esc(handle)}</b>${goLink('orgs',sub||'Add Your RSI Profile','s-m')}</div>${none||(A().order||[]).length<2?'':scopeSeg('s')}</div></div>`+
    `<div class="s-overg"><section class="s-sec s-ovh"><div class="s-hd"><h2>${none?'Hours Played':`${txt} ${txt==='1'?'Hour':'Hours'} Played`}</h2>${m.total?goLink('missions',`${m.rate} % of ${fmt(m.total)} Missions Done`,'s-m'):''}</div><div class="s-bd"><div class="scene">${none?podStart():''}</div></div></section>`+
    secBox(byDay?'Hours per Day':'Hours per Patch',cut?`Rep Wiped With ${esc(era.slice(6))}`:'',cols)+
    secBox('Next Blueprint','',`<div class="nx">${todo?bpPicOf(todo[0]):slotHtml('item','')}<div><b class="s-cutoff">${todo?esc(todo[0][1]):'Pick a Blueprint'}</b><div class="${st[0]||'s-m'}">${st[1]||'&nbsp;'}</div>${goLink('next','What\u2019s Next','s-btn p')}</div></div>`)+
    secBox('Standing',repLink(repWord(fs)),rings?`<div class="s-rings">${rings}</div>`:'<div class="s-empty">Shows With the Mission Data</div>')+
    secBox(got.length>3?'Latest Blueprints':'Your Blueprints',goLink('blueprints',bpTotal()?`${fmt(bpGot())} of ${fmt(bpTotal())}`:fmt((A().career||{}).bp_unique||0),'s-m'),tiles?`<div class="s-tiles">${tiles}</div>`:'<div class="s-empty">Contracts Give 1 to 3 per Run</div>')+'</div></div>';
  if(!none) podium(top,v.hours);
  $('#content').querySelectorAll('[data-col]').forEach(b=>b.onclick=()=>setScope(current===b.dataset.col?defaultScope():b.dataset.col));
}
// the hours as a slab with sides and an edge, the most flown ship in front of it and its shadow on the number
// ---- the podium: most flown ship in the center, second left, third right.
// Behind the first all hours of the period, behind the others their own
// The outline of a picture is measured in the page, a new picture needs no numbers here. null: there is no picture
const POD_INK=new Map(), POD_SIL={x:.13,y:.06,w:.74,h:.88,r:1};
let POD=null, podMiss=0, podRO=null;
const podHours=h=>fmt(Math.max(1,Math.round(h)));
// A request that failed is tried again on its own, the plain shape stands in until then
function podMeasure(src,n=0){
  return new Promise(ok=>{ const i=new Image(), end=k=>{ POD_INK.set(src,k); if(!k) podMiss=Date.now(); ok(k); };
    i.onerror=()=>{ end(null); if(n<3) setTimeout(()=>podMeasure(src,n+1).then(k=>{ if(k) podDraw(); }),[400,2500,9000][n]); };
    i.onload=()=>{ const W=240, H=Math.max(1,Math.round(W*i.naturalHeight/i.naturalWidth)), c=document.createElement('canvas'); c.width=W; c.height=H;
      const g=c.getContext('2d',{willReadFrequently:true}); g.drawImage(i,0,0,W,H); const d=g.getImageData(0,0,W,H).data; let a=W,b=0,e=H,f=0;
      for(let y=0;y<H;y++) for(let x=0;x<W;x++) if(d[(y*W+x)*4+3]>100){ a=Math.min(a,x); b=Math.max(b,x+1); e=Math.min(e,y); f=Math.max(f,y+1); }
      end(b>a?{x:a/W,y:e/H,w:(b-a)/W,h:(f-e)/H,r:i.naturalWidth/i.naturalHeight}:null); };
    i.src=src; });
}
// Where everything stands. S: [{ar: width over height, t: the number}], size(t,z): [width, height, left] of a number.
// The outermost ship or number keeps 5 % of the width from the edge, the ships 5.5 % from each other. The room comes
// from the two at the sides first (down to 72 %), then from the first (down to 90 %), then from the sides again
// a narrow one, a phone: the names at the sides take two lines and stand over the first one's, in rem
const podLow=w=>w<480?2.2:0;
function podPlan(w,h,rem,S,size){
  const gap=w*.055, edge=w*.05, top=Math.max(20,h*.04), low=podLow(w)*rem, floor=h-3.45*rem-low, ground=h-4.45*rem-low, m=S.length-1, A=S[0], u=size(A.t,100);
  const z=100*Math.min(w*(m?.53:.7)/u[0],h*.76/u[1]), num=size(A.t,z), full=Math.min(floor-top-Math.max(num[1]*.24,h*.12),w*(m?.595:.66)/A.ar);
  let area=full*full*A.ar/3.4, f=1, q=1, cx=w/2;
  const side=S.slice(1).map((s,j)=>{ const u=size(s.t,100), z=100*Math.min(w*[.165,.125][j]/u[0],h*[.36,.27][j]/u[1]), sh=Math.min(h*[.38,.29][j],w*[.202,.142][j]/s.ar,Math.sqrt(area/s.ar)); area=sh*sh*s.ar*.56; return {...s,z,sh,nw:size(s.t,z)[0]}; });
  const slot=g=>g?Math.max(g.sh*g.ar,g.nw)*f:0, half=()=>Math.max(full*q*A.ar/2,num[0]/2-gap*.5);
  // the group is centered: the first ship moves up to 2.5 % so both gaps are the same
  const fits=()=>{ const a=slot(side[0]), b=slot(side[1]), c=half(); cx=w/2+(side[1]?Math.max(-.025*w,Math.min(.025*w,(a-b)/2)):0); return (!a||a<=cx-c-gap-edge)&&(!b||b<=w-cx-c-gap-edge); };
  while(!fits()&&f>.72) f-=.01; while(!fits()&&q>.9) q-=.005; while(!fits()&&f>.2) f-=.01;
  const sh=full*q, sw=sh*A.ar, c=half(), L=cx-c-edge-slot(side[0]), R=side[1]?w-cx-c-edge-slot(side[1]):L, inset=edge+Math.max(0,Math.min(L,R)-w*.16);   // the same padding left and right
  return {gap,edge,floor,ground,cx,first:{x:cx,y:floor-sh,w:sw,h:sh,z,nx:A.t.length<2?cx-w*.13:cx,ny:Math.max(top,floor-sh-num[1]*.8)},
    side:side.map((g,j)=>{ const s=slot(g), sh=g.sh*f, z=g.z*f; return {x:j?w-inset-s/2:inset+s/2,y:ground-sh,w:sh*g.ar,h:sh,z,slot:s,ny:Math.max(top,ground-sh-size(g.t,z)[1]*(g.ar<1.5?.5:.62))}; })};
}
function podSvg(w,h,rem,top,all){
  const c=document.createElement('canvas').getContext('2d'), font=(b,z)=>{ c.font=`${b} ${z}px "Hanken Grotesk", Arial`; };
  const size=(t,z)=>{ font(700,z); if('letterSpacing' in c) c.letterSpacing=-z*.02+'px'; const q=c.measureText(t); if('letterSpacing' in c) c.letterSpacing='0px'; return [q.actualBoundingBoxLeft+q.actualBoundingBoxRight,q.actualBoundingBoxAscent,q.actualBoundingBoxLeft]; };
  const wide=(t,z,b)=>{ font(b,z); return c.measureText(t).width; };
  const num=(t,z,x,y,k)=>{ const b=size(t,z); return `<text class="n${k||''}" x="${(x-b[0]/2+b[2]).toFixed(1)}" y="${(y+b[1]).toFixed(1)}" font-size="${z.toFixed(1)}" letter-spacing="${(-z*.02).toFixed(2)}">${t}</text>`; };
  if(!top.length) { const t=podHours(all), u=size(t,100), z=100*Math.min(w*.7/u[0],h*.62/u[1]); return [num(t,z,w/2,(h-size(t,z)[1])/2),w/2,w*.4]; }
  const T=top.map(([s,hr],i)=>{ const k=POD.src[i]&&POD_INK.get(POD.src[i])||null, q=k||POD_SIL; return {s,hr,k,q,src:POD.src[i],ar:q.r*q.w/q.h,t:podHours(i?hr:all)}; });
  const P=podPlan(w,h,rem,T,size), by=P.ground+1.95*rem, base=h-.85*rem;
  // two: a name too long for its place, the hours get a line of their own. Still too long: the name breaks at a space
  const label=(g,i,room,x,y,two)=>{ let z=(i?[0,1.2,1.1][i]:1.4)*rem, n=g.s.n, up=''; const sub=`${hrs(g.hr)} h`+(i?'':', '+(shipsOf().list.length>1?'Most Flown':'Your First Ship')), sz=(i?.92:1)*rem, sw=wide(sub,sz,400), r=two?room:room-sw-.4*rem, lo=.88*rem;
    while(z>lo&&wide(n,z,500)>r) z-=.02*rem;
    if(two&&wide(n,z,500)>r){ const c=[...n.matchAll(/ /g)].map(m=>m.index).sort((a,b)=>Math.max(a,n.length-a)-Math.max(b,n.length-b))[0]; if(c&&wide(n.slice(0,c),z,500)<=r){ up=n.slice(0,c); n=n.slice(c+1); } }
    const last=n; while(n.length>4&&wide(n,z,500)>r) n=n.replace(/.\u2026?$/,'').trimEnd()+'\u2026';
    const tw=two?Math.max(wide(n,z,500),wide(up,z,500),sw):wide(n,z,500)+sw+.3*rem; x=Math.max(rem+tw/2,Math.min(x,w-rem-tw/2));
    const at=(y,z,k,s)=>`<text class="${k}" x="${x.toFixed(1)}" y="${y.toFixed(1)}" text-anchor="middle" font-size="${z.toFixed(1)}">${s}</text>`;
    return {cut:n!==last,l:x-tw/2,r:x+tw/2,svg:two?(up?at(y,z,'t',esc(up)):'')+at(y+(up?1.1*rem:0),z,'t',esc(n))+at(y+(up?2.25:1.15)*rem,sz,'',sub):at(y,z,'t',`${esc(n)} <tspan class="u" font-size="${sz.toFixed(1)}">${sub}</tspan>`)}; };
  const ship=(g,b)=>{ const q=g.q, W=b.w/q.w, H=b.h/q.h, x=b.x-b.w/2-q.x*W, y=b.y-q.y*H;
    return `<rect x="${(b.x-b.w/2).toFixed(1)}" y="${b.y.toFixed(1)}" width="${b.w.toFixed(1)}" height="${b.h.toFixed(1)}" fill="transparent"/>`+
      (g.k?`<image href="${g.src}" x="${x.toFixed(1)}" y="${y.toFixed(1)}" width="${W.toFixed(1)}" height="${H.toFixed(1)}" preserveAspectRatio="none"/>`:`<path class="miss" transform="translate(${x.toFixed(1)} ${y.toFixed(1)}) scale(${(W/100).toFixed(4)})" d="${SIL.ship}"/>`); };
  const group=(g,b,y,ry,l,n,more='')=>`<g data-ship="${attrEsc(g.s.n)}" tabindex="0" role="link" aria-label="${attrEsc(g.s.n)}">${n}<ellipse class="sh" cx="${b.x.toFixed(1)}" cy="${y.toFixed(1)}" rx="${Math.max(b.w*.46,2.5*rem).toFixed(1)}" ry="${(ry*rem).toFixed(1)}" fill="url(#pdsh)"/>${ship(g,b)}${more}${l.svg}</g>`;
  // how long the first one is, over its name
  const F=P.first, m=T[0].s.size, a=Math.max(F.w*.42,3.6*rem), y=h-2.65*rem, line=!m?'':`<path class="ln" d="M${(F.x-a).toFixed(1)} ${(y-.3*rem).toFixed(1)}v${(.6*rem).toFixed(1)}M${(F.x+a).toFixed(1)} ${(y-.3*rem).toFixed(1)}v${(.6*rem).toFixed(1)}M${(F.x-a).toFixed(1)} ${y.toFixed(1)}H${(F.x-2.4*rem).toFixed(1)}M${(F.x+2.4*rem).toFixed(1)} ${y.toFixed(1)}H${(F.x+a).toFixed(1)}"/><text x="${F.x.toFixed(1)}" y="${(y+.29*rem).toFixed(1)}" text-anchor="middle" font-size="${(.84*rem).toFixed(1)}">${m[0].toFixed(1)} m</text>`;
  const lim=[F.x-F.w/2-.8*rem,F.x+F.w/2+.8*rem], sides=two=>P.side.map((b,j)=>label(T[j+1],j+1,b.slot+P.gap*(two?.5:1.1),b.x,by,two));
  let L=sides(0); if(podLow(w)||L.some((l,j)=>l.cut||(j?l.l<lim[1]:l.r>lim[0])||l.r-l.l>P.side[j].slot+P.gap*.7)) L=sides(1);
  return [num(T[0].t,F.z,F.nx,F.ny)+P.side.map((b,j)=>group(T[j+1],b,P.ground+.1*rem,[.75,.62][j],L[j],num(T[j+1].t,b.z,b.x,b.ny,' b'))).join('')+group(T[0],F,P.floor-.1*rem,1.25,label(T[0],0,w*.7,F.x,base),'',line),F.x,F.w*.6];
}
function podDraw(){
  const el=document.querySelector('.s-ovh .scene'); if(!el||!POD) return;
  const w=el.clientWidth, h=el.clientHeight; if(!w||!h) return; POD.size=w+'x'+h;
  const [svg,x,r]=podSvg(w,h,parseFloat(getComputedStyle(document.documentElement).fontSize),POD.top,POD.hours), box=el.closest('.s-ovh').style;
  box.setProperty('--podx',(100*x/w).toFixed(1)+'%'); box.setProperty('--podr',(100*r/w).toFixed(1)+'%');
  el.innerHTML=`<svg viewBox="0 0 ${w} ${h}" font-family="Hanken Grotesk, Arial"><defs><radialGradient id="pdsh"><stop offset="0" stop-opacity=".75"/><stop offset=".6" stop-opacity=".28"/><stop offset="1" stop-opacity="0"/></radialGradient></defs>${svg}</svg>`;
}
function podium(top,hours){
  const mine=POD={top,hours,src:top.map(([s])=>s.c&&!PIC_OFF?picSrc('ship',s.c,1600):'')}, again=()=>{ if(POD===mine) podDraw(); };
  const open=mine.src.filter(u=>u&&!POD_INK.has(u)), gone=Date.now()-podMiss>2e4?mine.src.filter(u=>u&&POD_INK.get(u)===null):[];
  // measured once, then it is drawn right away. A slow picture gets the plain shape until it is there
  if(open.length){ const t=setTimeout(again,1500); Promise.all(open.map(u=>podMeasure(u))).then(()=>{ clearTimeout(t); again(); }); } else again();
  if(gone.length){ podMiss=Date.now(); Promise.all(gone.map(u=>podMeasure(u,3))).then(k=>{ if(k.some(Boolean)) again(); }); }
  if(typeof ResizeObserver==='undefined') return;
  podRO=podRO||new ResizeObserver(()=>{ const e=document.querySelector('.s-ovh .scene'); if(e&&POD&&POD.size&&POD.size!==e.clientWidth+'x'+e.clientHeight) podDraw(); });
  podRO.disconnect(); podRO.observe(document.querySelector('.s-ovh .scene'));
}
// nothing played yet
const podStart=()=>`<svg viewBox="0 0 1240 616" preserveAspectRatio="xMidYMid meet" font-family="Hanken Grotesk, Arial"><path class="miss" transform="translate(470 210) scale(3)" d="${SIL.ship}"/><text class="t" x="620" y="142" text-anchor="middle" font-size="44">Your Record Starts Here</text><text x="620" y="176" text-anchor="middle" font-size="18">Play once. CSR reads the session when you quit.</text></svg>`;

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
  const L=gatherOf(); return `<section class="s-sec s-gat" id="gatSec"><div class="s-hd"><h2>To Gather</h2><span>${gatErr?`<b class="s-err" role="alert">${esc(gatErr)}</b>`:`${L.filter(t=>t.on).length} of ${L.length}`}${mineHead()}</span></div><div class="s-bd"><small class="s-have">Have It</small><div class="s-gatl">${L.map(t=>`<button type="button" class="s-row s-gr ${t.on?'s-got':''}" data-gat="${attrEsc(t.n)}" aria-pressed="${t.on}">${gatBox(t.on)}<span class="s-gn"><b class="s-cutoff">${esc(t.n)}</b><small class="s-cutoff" title="${attrEsc(t.f.map(r=>r[1]).join(', '))}">${esc((!t.on&&mineShort(t.n)||(t.f.length>1?`${t.f.length} Blueprints`:t.f[0][1]))+(t.q?`, Quality ${t.q} or Higher`:''))}</small></span><b class="s-n">${amtText(t.v,t.piece)}</b></button>`).join('')}</div></div></section>`;
}
function recipeBox(r){
  const c=recipeOf(r); if(!c) return ''; const R=RCP(), pin=bpPins().includes(r[0]), on=pin?Object.fromEntries(gatherOf().map(t=>[t.n,t.on])):{};
  return `<section class="s-sec" id="rcpSec" style="flex:none"><div class="s-hd"><h2>Recipe</h2><span>Craft Time ${craftText(c[0])}${mineBtn(r)}</span></div><div class="s-bd"><small class="s-have" ${pin?'':'style="visibility:hidden"'}>Have It</small><div class="s-rcp">${c[1].map(([m,v,part,q])=>{ const [n,piece]=R.m[m], t=[part,q?`Quality ${q}+`:''].filter(Boolean).join(', '), body=`<span class="s-gn"><b class="s-cutoff" title="${attrEsc(n)}">${esc(n)}</b><small class="s-cutoff">${esc(t)||'&nbsp;'}</small></span><b class="s-n">${amtText(v,piece)}</b>`; return pin?`<button type="button" class="${on[n]?'s-got':''}" data-gat="${attrEsc(n)}" aria-pressed="${!!on[n]}">${gatBox(on[n])}${body}</button>`:`<div>${body}</div>`; }).join('')}</div></div></section>`;
}
function gatherDraw(){
  const y=$('.s-gatl'), top=y?y.scrollTop:0, a=document.activeElement, was=a&&a.dataset?a.dataset.gat:null; let e=$('#gatSec'); if(e){ e.outerHTML=gatherBox(); if($('.s-gatl')) $('.s-gatl').scrollTop=top; }
  nxSteps(); e=$('#rcpSec'); const r=e&&bpRow(BP.key); if(r) e.outerHTML=recipeBox(r); if(was){ const b=$(`[data-gat="${CSS.escape(was)}"]`); if(b) b.focus({preventScroll:true}); }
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

// ==== the accepted missions on What's Next, the page itself is in sc_csr_next.py ====
let MISN=null, misAt=0;                   // the accepted missions, asked for while the page is open
function misLoad(){
  if(PIC_OFF||document.hidden||Date.now()-misAt<4000) return; misAt=Date.now();
  fetch('/api/missions',{cache:'no-store'}).then(r=>r.ok?r.json():null).then(d=>{ if(!d||JSON.stringify(d)===JSON.stringify(MISN)) return; MISN=d; if(section==='next'){ misDraw(); nxSteps(); } else if(section==='missions') misOpenDraw(); }).catch(()=>{});
}
setInterval(()=>{ if(section==='next'){ misLoad(); gatherLoad(); } else if(section==='missions') misLoad(); },5000);
function misDraw(){
  const box=$('#misBox'), d=MISN; if(!box) return;
  $('#misN').textContent=d&&d.n?[`${fmt(d.n)} Accepted`,d.placed?`${fmt(d.placed)} With a Place`:'',d.live?'':'Last Known'].filter(Boolean).join(', '):'';
  if(!d||!d.n){ box.innerHTML='<div class="s-empty">Accept a mission in the game and its stops show here</div>'; return; }
  if(!d.stops.length){ box.innerHTML=`<div class="s-two" style="display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:0 2rem">${d.open.map(t=>`<div style="padding:.5rem 0;border-bottom:1px solid var(--rule)" class="s-cutoff">${esc(t)}</div>`).join('')}</div>`; return; }
  // the order, the times and the numbers are Mission Plan's. Beside To Gather: no globe, fewer stops
  const S=(d.start?[{name:d.start,task:'Start',go:1}]:[]).concat(d.stops), off=d.start?0:1, less=Math.round((d.less||0)/60), tight=!!box.closest('.s-misg'), most=6;
  const stop=(s,i)=>{ const n=i+off, nx=S[i+1]; return `<div>${nx&&i<most-1?`<div class="ln ${n===0?'a':''}"></div><span class="km">${nx.s==null?'':planMin(nx.s)}</span>`:''}${discHtml(s.go?'S':n,s.go?'g':n===1?'a':'')}<b title="${attrEsc(s.name)}">${esc(planName(s.name))}</b><small title="${attrEsc(s.task)}">${esc(s.task)}${s.more?` +${s.more}`:''}</small>${s.plan&&SECTIONS.places?planBtn(s.i):''}</div>`; };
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

// ==== the import list of Blueprints, the page itself is in sc_csr_bp.py ====
// a list of names: pasted or from a file, checked first, then added
const IMP={text:'',file:'',got:null,off:new Set(),err:'',pick:null,q:''};
function ownList(){ Object.assign(IMP,{text:'',file:'',got:null,off:new Set(),err:'',pick:null,q:''}); let m=$('#ownModal'); if(!m){ m=document.createElement('div'); m.id='ownModal'; m.className='modal-back'; m.onclick=e=>{ if(e.target===m) modal('ownModal',false); }; m.addEventListener('click',impClick); m.addEventListener('input',impInput); m.addEventListener('keydown',e=>{ if(e.key==='Escape'&&!(e.target.matches('.s-find input')&&e.target.value)) modal('ownModal',false); }); document.body.append(m); } impDraw(); modal('ownModal',true); $('#impText').focus(); }
function impDraw(){
  const m=$('#ownModal'), g=IMP.got, n=g?g.new.filter(k=>!IMP.off.has(k)).length:0, sc=m.querySelector('.ls'), y=sc?sc.scrollTop:0; let b;
  if(!g) b=`<textarea class="s-inp" id="impText" placeholder="One Name per Line" aria-label="Names" spellcheck="false">${esc(IMP.text)}</textarea><div class="ft"><span class="s-err" role="alert">${esc(IMP.err)}</span><label class="s-btn">Open File<input type="file" id="impFile" accept=".txt,.csv,.md,text/plain" hidden></label><button type="button" class="s-btn" data-imp="close">Cancel</button><button type="button" class="s-btn p" data-imp="check">Check</button></div>`;
  else b=`<div class="n3">${[[g.new.length,'New'],[g.have,'Already Unlocked'],[g.unknown.length,'Not Found']].map(([a,t])=>`<div class="s-plate"><b>${fmt(a)}</b><div class="s-m">${t}</div></div>`).join('')}</div><div class="two"><div><h2>New</h2><div class="ls">${g.new.map(k=>{ const r=bpRow(k), on=!IMP.off.has(k); return r?`<button type="button" class="s-row nw" role="checkbox" aria-checked="${on}" data-impk="${attrEsc(k)}">${bpPicOf(r)}<span class="s-cutoff" title="${attrEsc(r[1])}">${esc(r[1])}</span><span class="s-box">${on?OWN_CHK:''}</span></button>`:''; }).join('')||'<div class="s-empty">Nothing New</div>'}</div></div><div><h2>${IMP.pick==null?'Not Found':`Pick for ${esc(g.unknown[IMP.pick])}`}</h2><div class="ls">${IMP.pick==null?g.unknown.map((x,i)=>`<div class="s-row un"><span class="s-cutoff" title="${attrEsc(x)}">${esc(x)}</span><button type="button" class="s-btn s" data-impp="${i}">Pick</button></div>`).join('')||'<div class="s-empty">Every Name Found</div>':`${findBox('impQ','Name',IMP.q)}<div id="impHits">${impHits()}</div>`}</div></div></div><div class="ft"><span class="s-err" role="alert">${esc(IMP.err)}</span><button type="button" class="s-btn" data-imp="back">Back</button><button type="button" class="s-btn p" data-imp="add" ${n?'':'disabled'}>Add ${fmt(n)}</button></div>`;
  m.innerHTML=`<section class="s-sec s-imp" role="dialog" aria-modal="true" aria-label="Import List"><div class="s-hd" style="height:2.7rem"><h2 style="font-size:1.2rem;margin:0">Import List</h2><span class="s-cutoff">${esc(IMP.file)}</span></div><div class="s-bd">${b}</div></section>`; const s2=m.querySelector('.ls'); if(s2) s2.scrollTop=y;
}
const impHits=()=>{ const w=IMP.q.trim().toLowerCase().split(/\s+/).filter(Boolean); return !w.length?'':bpAll().filter(r=>w.every(x=>r[1].toLowerCase().includes(x))&&!r[5]).slice(0,30).map(r=>`<button type="button" class="s-row nw" style="grid-template-columns:3rem minmax(0,1fr);width:100%;text-align:left" data-imph="${attrEsc(r[0])}">${bpPicOf(r)}<span style="min-width:0"><span class="s-cutoff" style="display:block">${esc(r[1])}</span><small class="s-m">${esc(bpKind(r))}${bpHas(r)?', Unlocked':''}</small></span></button>`).join('')||'<div class="s-m" style="padding:.6rem 0">Nothing Matches</div>'; };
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
// lowest and highest rep a contract pays, to this faction or to the first one it names
function gainOf(i,f){ const m=mrow(i), g=(m[MR.GAINS]||[]).length?m[MR.GAINS]:m[MR.FAC]&&m[MR.REP]?[[m[MR.FAC],m[MR.REP]]]:[], who=g.some(x=>x[0]===f)?f:(g[0]||[])[0], v=g.filter(x=>x[0]===who).map(x=>x[1]); return v.length?[Math.min(...v),Math.max(...v),who]:[0,0,null]; }
// the faction's standings on one scale: what is counted, what is missing to the target
// W: its width in units, as wide as its box in 1/16 rem the texts are as large as on the page
function rulerSvg(f,target,W=880,y0=-14){
  const R=repOf(f), L=ladder(f), have=R.have, after=v=>(L.find(x=>x[1]>v)||[])[1], goal=target||R.need||null, end=Math.max(have,after(goal||have)||0,goal||0)||1000;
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
  return `<svg class="s-rul" viewBox="0 ${y0} ${W} ${116-y0}" style="width:100%;display:block" font-family="Hanken Grotesk, Arial" role="img" aria-label="${lab}">${s}</svg>`;
}

// ==== reputation ====
// a faction stands there once, with its one or two kinds of rep. f: the kind that is open, edit: the one you are typing the rep of
const REP={f:null,all:false,edit:'',by:(()=>{ try{ return localStorage.getItem('csr_rep_sort')||''; }catch(e){ return ''; } })()};
// the order of the factions. The name is the one under the coin
const REP_BY=[['name','Name'],['next','Next Rank'],['rep','Rep']], repBy=()=>REP_BY.some(x=>x[0]===REP.by)?REP.by:'name';
// the kinds of a faction, named as in mobiGlas: one of them is called Standing, the steps are ranks here. The one without a name in the data is Hauling where the other one is Standing
const repKinds=f=>Object.keys(planOf().rep).filter(k=>facBase(k)===facBase(f)).sort((a,b)=>a.length-b.length);
const repKind=k=>facTrack(k)||(repKinds(k).some(x=>facTrack(x)==='Standing')?'Hauling':'Standing');
// the one its coin shows: with rep and nearest to the next standing
const repBest=L=>L.filter(k=>repOn(repOf(k))).sort((a,b)=>(repOf(b).need?repPart(b):-1)-(repOf(a).need?repPart(a):-1))[0]||L[0];
// the kind of rep a contract asks for, else the one it pays
const repWay=(i,f)=>{ const same=x=>!!x&&facBase(x)===facBase(f), G=gatesOf(i).filter(x=>same(x[0])), g=G.find(x=>x[3])||G[0], w=gainOf(i,f)[2]; return g?g[0]:same(w)?w:f; };
const repFrom=r=>r.entry?`${r.entry.read?'Read':'Entered'} ${dayLong(r.entry.at)}`:repOn(r)?'Minimum':'';
function repRow(k,f,many){
  const r=repOf(k), on=repOn(r), p=on?repPart(k):0, from=repFrom(r), top=on&&ladder(k).length&&!r.need;
  const body=`<b class="s-cutoff">${esc(repKind(k))}</b><span style="min-width:0"><span class="s-cutoff" style="display:block">${on?esc(r.now||(ladder(k).length?'Neutral':'No Ranks')):'No Rep Yet'}</span>${from?`<small class="s-cutoff">${from}</small>`:''}</span><span>${ladder(k).length?scaleBar(top?1:p||0,1):''}</span>`;
  const n=REP.edit===k?`<span class="rp-e">${repForm(k,1)}<small id="repErr" role="alert"></small></span>`:`<button type="button" class="rp-n s-n" data-repedit="${attrEsc(k)}" title="Type the Rep" aria-label="${attrEsc(repKind(k))}, ${on?fmt(r.have)+' Rep':'No Rep'}, Type the Rep">${icon('edit')}<b>${on?fmt(r.have):'\u2013'}</b></button>`;
  return `<div class="rp-k ${many&&k===f?'s-sel':''} ${REP.edit===k?'ed':''}">${many?`<button type="button" class="rp-b" data-repkind="${attrEsc(k)}" aria-pressed="${k===f}">${body}</button>`:`<div class="rp-b">${body}</div>`}${n}</div>`;
}
const repRedo=q=>{ redraw(); const e=$('#content '+q); if(e) e.focus({preventScroll:true}); return e; };
function repEdit(k){ const was=REP.edit; REP.edit=k; const e=repRedo(k?'.rp-e input':`[data-repedit="${CSS.escape(was)}"]`); if(k&&e) e.select(); }
document.addEventListener('keydown',e=>{ if(e.key==='Escape'&&REP.edit&&e.target.closest&&e.target.closest('.rp-e')){ e.preventDefault(); e.stopPropagation(); repEdit(''); } },true);
function secReputation(){
  if(!DATA.missions||!DATA.csr){ $('#content').innerHTML=`<div class="s-page">${headBox('Reputation')}${NO_DATA}</div>`; return; }
  const P=planOf(), stand=DATA.csr.stand, nb=f=>(stand[f]||[]).reduce((a,x)=>a+x[3].length,0), on1=k=>repOn(repOf(k)), part=k=>repOf(k).need?repPart(k):-1, by={}, by1=repBy();
  Object.keys(P.rep).forEach(k=>(by[facBase(k)]=by[facBase(k)]||[]).push(k));
  const L=Object.values(by).map(l=>{ const k=repBest(l.sort((a,b)=>a.length-b.length)); return {k,l,on:on1(k),n:facName(k)}; }).sort((a,b)=>(by1==='name'?0:b.on-a.on||(a.on?by1==='next'?part(b.k)-part(a.k):repOf(b.k).have-repOf(a.k).have:0))||a.n.localeCompare(b.n,'en',{sensitivity:'base'}));
  if(!P.rep[REP.f]) REP.f=(L.find(x=>x.on)||L[0]).k; if(REP.edit&&facBase(REP.edit)!==facBase(REP.f)) REP.edit='';
  const f=REP.f, me=L.find(x=>x.l.includes(f)), r=repOf(f), S=stand[f]||[], on=repOn(r), at=S.reduce((a,x,i)=>r.have>=x[1]?i:a,0), nx=S[at+1], mb=Math.max(1,...S.map(x=>x[3].length));
  // the ones without rep are folded, unless there are no others or you look at one
  const some=L.filter(x=>x.on), rest=L.length-some.length, open=REP.all||!some.length||!me.on;
  const facs=(open?L:some).map(({k,l,on:o})=>{ const q=repOf(k), more=l.filter(x=>x!==k).map(repKind); return `<button type="button" class="s-ring s-hov ${l===me.l?'s-sel':''} ${o?'':'off'}" data-facsel="${attrEsc(k)}" aria-pressed="${l===me.l}" title="${attrEsc(facBase(k))}">${coinOf(k)}<span class="s-cutoff" style="display:block">${esc(facName(k))}</span><small class="s-cutoff" style="display:block">${!ladder(k).length?`${fmt(q.have)} Rep`:o?esc((q.now||'Neutral').replace(' Guild Member','').replace('Security Contractor','Security')):'No Rep Yet'}</small>${more.length?`<small class="s-cutoff" style="display:block">+ ${esc(more.join(', '))}</small>`:''}</button>`; }).join('');
  const read=Object.values(P.rep).map(q=>q.entry).filter(e=>e&&e.read&&e.at).map(e=>e.at).sort().pop(), kind=me.l.length>1?esc(repKind(f)):'', go=t=>PIC_OFF?'':`<button type="button" class="s-btn ${read?'':'p'}" data-rk="start">${t}</button>`;
  const line=`<div class="s-plate rp-l"><i class="${read?'ok':''}"></i><span>${read?`<b>Your Rep</b>, Read From mobiGlas on ${dayLong(read)}`:`<b>Minimum Rep</b>, ${P.counted[1]?'Counted From Your Logs':'No Contract Counted Yet'}`}</span>${go(read?'Read Again':'<span>Read Rep<span class="rp-w"> From mobiGlas</span></span>')}</div>`;
  const head=`<div class="s-plate s-rh rp-h">${coinOf(f)}<div style="min-width:0"><b class="s-cutoff">${esc(facBase(f))}</b><span class="s-m s-cutoff">${S.length?`${plural(S.reduce((a,x)=>a+x[2],0),'Contract')}, ${plural(nb(f),'Blueprint')}`:'No Ranks'}</span></div><div class="s-r">${r.next?`<span class="s-m">Rep to ${esc(r.next)}</span><b class="s-key">${fmt(r.gap)}</b>`:''}</div></div>`+
    secBox(me.l.length>1?`${me.l.length===2?'Two':me.l.length} Kinds of Rep`:'Rep','',`<div class="rp-ks">${me.l.map(k=>repRow(k,f,me.l.length>1)).join('')}</div>`,'flex:none');
  const steps=S.map(([n,th,c,b],i)=>{ const got=on&&i<=at, to=i===at+1, dim=got||to?'':'s-m'; return `<div class="s-row s-st ${to?'s-sel':''}"><svg viewBox="0 0 16 16" style="width:1rem"><circle cx="8" cy="8" r="7" style="fill:${got?'var(--accent)':'var(--track)'};stroke:${dim?'var(--g4)':'var(--accent-text)'}" stroke-width="1.5"/></svg><span class="s-cutoff ${dim}">${esc(n)}</span><span class="s-r s-m s-n">${fmt(th)}</span><span class="s-r s-n ${dim}">${fmt(c)}</span><span style="${dim?'opacity:.45':''}">${scaleBar(b.length,mb)}</span><b class="s-r s-n ${dim}">${fmt(b.length)}</b></div>`; }).join('');
  const paid=payAny()&&r.runs.some(c=>payOf(c[0]));
  const runs=r.runs.map(c=>{ const pool=poolOf(c[0]), miss=pool.filter(x=>!bpHas(x)).length; return `<div class="s-row" style="grid-template-columns:minmax(0,1fr) ${paid?'4.6rem 4.8rem 4.8rem 2.6rem':'7rem 3rem'};gap:.8rem;padding:.2rem 0"><div style="min-width:0"><div class="s-cutoff">${esc(mrow(c[0])[MR.TITLE])}</div><span class="s-m s-cutoff" style="font-size:.84rem;display:block">${[c[4].length>2?'All Three Systems':c[4].map(esc).join(' and '),!pool.length?'No Blueprints':miss?bpGives(miss):'Pool Complete'].filter(Boolean).join(', ')}</span></div><span class="s-r s-n">${upTo(c[1],c[2])}</span>${paid?[0,1].map(k=>`<span class="s-r s-n">${(payOf(c[0])||[])[k]?fmt(payOf(c[0])[k]):'\u2013'}</span>`).join(''):''}<b class="s-r s-n">${c[3]?fmt(c[3]):''}</b></div>`; }).join('');
  let opens='';
  if(nx){ const kinds={}, miss=nx[3].map(bpRow).filter(x=>x&&!bpHas(x)), first=miss.filter(x=>{ const k=bpGroup(x[3])[0]+bpType(x); return kinds[k]?false:(kinds[k]=true); }), three=first.concat(miss.filter(x=>!first.includes(x))).slice(0,8);
    opens=secBox('Opens at '+esc(nx[0]),`${plural(nx[2],'Contract')}, ${plural(nx[3].length,'Blueprint')}`,three.length?`<div class="s-opn">${three.map(x=>`<button type="button" class="s-tile" data-bp="${attrEsc(x[0])}" title="${attrEsc(x[1])}">${bpPicOf(x,{st:'height:auto;flex:1;min-height:3.8rem'})}<span>${esc(x[1])}</span></button>`).join('')}</div>`:`<div class="s-empty" style="min-height:5rem">${nx[3].length?'All of Them Unlocked':'No New Blueprints at This Rank'}</div>`,'flex:1'); }
  $('#content').innerHTML=`<div class="s-page">${headBox('Reputation','')}${line}<div class="s-rep s-dn">${secBox('Factions',`<div class="rp-by"><small>Sort By</small><div class="s-seg s" role="group" aria-label="Sort By">${REP_BY.map(([k,t])=>`<button type="button" data-repby="${k}" class="${k===by1?'on':''}" aria-pressed="${k===by1}">${t}</button>`).join('')}</div></div>`,`<div class="s-facs ${open?'':'few'}">${facs}</div>${some.length&&rest?`<button type="button" class="s-facm" data-facall aria-expanded="${open}" ${me.on?'':'disabled'}>${open?'Hide Those Without Rep':`${fmt(rest)} More Without Rep`}</button>`:''}`)}<div class="s-col" style="gap:.7rem">${head}`+
    (S.length?secBox('What Each Rank Opens',kind,`<div class="s-row s-st s-ch"><span></span><span>Rank</span><span class="s-r">Rep</span><span class="s-r">Contracts</span><span>New Blueprints</span><span></span></div>${steps}`):'')+secBox('Most Rep per Run, Available',kind,runs?`<div class="s-row s-ch" style="grid-template-columns:minmax(0,1fr) ${paid?'4.6rem 4.8rem 4.8rem 2.6rem':'7rem 3rem'};gap:.8rem"><span>Contract</span><span class="s-r">${paid?'Rep':'Rep per Run'}</span>${paid?'<span class="s-r">aUEC</span><span class="s-r">per Hour</span>':''}<span class="s-r">Runs</span></div>${runs}`:'<div class="s-empty" style="min-height:3.4rem">None Available</div>',opens?'':'flex:1')+opens+'</div></div></div>';
  const more=$('#content [data-facall]'); if(more) more.onclick=()=>{ REP.all=!open; redraw(); const n=$('#content [data-facall]'); if(n) n.focus({preventScroll:true}); };
  const C=$('#content'), each=(q,go)=>C.querySelectorAll(q).forEach(b=>b.onclick=()=>go(b));
  each('[data-facsel]',b=>{ const k=b.dataset.facsel; if(facBase(k)!==facBase(REP.f)) REP.f=k; REP.edit=''; repRedo(`[data-facsel="${CSS.escape(k)}"]`); if(innerWidth<=900) requestAnimationFrame(()=>{ const d=$('#content .s-rh'); if(d) d.scrollIntoView({block:'start'}); }); });      // the page is one column there, what you picked is below the coins
  C.querySelectorAll('[data-repby]').forEach(b=>b.onclick=()=>{ REP.by=b.dataset.repby; try{ localStorage.setItem('csr_rep_sort',REP.by); }catch(e){} repRedo(`[data-repby="${REP.by}"]`); });
  each('[data-repkind]',b=>{ REP.f=b.dataset.repkind; REP.edit=''; repRedo(`[data-repkind="${CSS.escape(REP.f)}"]`); });
  each('[data-repedit]',b=>{ REP.f=b.dataset.repedit; repEdit(REP.f); });
}

// ==== ships ====
let SHIP=null, SHIP_FROM='ships', SHIP_SORT='most', SHIP_Q='';
function secShips(){
  const L=shipsOf().list.slice(), top=L.length?L[0].h:1, year=L.reduce((a,s)=>s.last>a?s.last:a,'').slice(0,4);
  if(SHIP_SORT==='last') L.sort((a,b)=>b.last.localeCompare(a.last)||b.h-a.h); if(SHIP_SORT==='name') L.sort((a,b)=>a.n.localeCompare(b.n));
  const card=(s,i)=>`<button type="button" class="s-ship ${i?'':'big'}" data-ship="${attrEsc(s.n)}"><span class="im">${picHtml('ship',s.c,{s:i?480:1600,now:i<9})}</span><span class="cp"><span class="l1"><span class="s-cutoff ${s.n.length>21?'s-lg':''}">${esc(s.n)}</span><b>${hrs(s.h)} <small>h</small></b></span><small class="l2"><span>${i?(s.last.slice(0,4)===year?dayShort:dayLong)(s.last):'Last Flown '+dayLong(s.last)}</span><span>${s.size?s.size[0].toFixed(1)+' m':''}</span></small>${scaleBar(s.h,top)}</span></button>`;
  const wall=()=>{ const W=SHIP_Q.toLowerCase().split(/\s+/).filter(Boolean), R=W.length?L.filter(s=>W.every(w=>`${s.n} ${s.man||''}`.toLowerCase().includes(w))):L; return R.length?`<div class="s-ships">${R.map((s,i)=>card(s,W.length?i+1:i)).join('')}</div>`:`<div class="s-ships0">${L.length?noneBox('Nothing Found',`“${esc(SHIP_Q)}”`,'<button type="button" class="s-btn p" data-shall>Clear Filters</button>'+fsBtn(SHIP_Q)):noneBox('No Ships Yet','Each ship shows here after its first flight.')}</div>`; };
  $('#content').innerHTML=`<div class="s-page">${pageHead({h:'Your Ships',small:L.length?`${fmt(L.length)} Flown, All Time`:'',find:L.length>1?findBox('shQ','Search in Your Ships',SHIP_Q):'',rt:L.length<2?'':`<div class="s-seg" role="group" aria-label="Sort By">${[['most','Most Flown'],['last','Last Flown'],['name','Name']].map(([k,t])=>`<button type="button" data-ssort="${k}" class="${SHIP_SORT===k?'on':''}" aria-pressed="${SHIP_SORT===k}">${t}</button>`).join('')}</div>`})}<div id="shWall" style="display:contents">${wall()}</div></div>`;
  $('#content').querySelectorAll('[data-ssort]').forEach(b=>b.onclick=()=>{ SHIP_SORT=b.dataset.ssort; redraw(); const n=$(`[data-ssort="${SHIP_SORT}"]`); if(n) n.focus({preventScroll:true}); });
  const q=$('#shQ'); if(q){ q.oninput=()=>{ SHIP_Q=q.value.trim(); $('#shWall').innerHTML=wall(); }; q.onkeydown=e=>{ if(e.key==='Enter'&&SHIP_Q){ const b=$('#shWall [data-ship]'); if(b) b.click(); } }; $('#shWall').onclick=e=>{ if(e.target.closest('[data-shall]')){ q.value=''; q.oninput(); q.focus(); } }; }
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
  $('#content').innerHTML=`<div class="s-page">${pageHead({back:backLink(backName(SECTIONS[SHIP_FROM]?SHIP_FROM:'ships',s.n),'data-shipback'),h:esc(s.n),small:esc(s.man),rt:SECTIONS.items&&s.c?`<button type="button" class="s-btn" data-item="${attrEsc(s.c)}">Specs</button>${SECTIONS.loadouts?`<button type="button" class="s-btn p" data-lonew="${attrEsc(s.c)}">Loadouts</button>`:''}`:''})}<div class="s-plate s-one"><div style="display:flex;flex-direction:column"><div class="hh s-key">${hrs(s.h)} <span>h</span></div><span style="font-size:1.1rem">${rank?`No. ${fmt(rank+1)} of ${fmt(L.length)} Ships`:'Your Most Used Ship'}</span>`+
    `<div class="s-k3">${kp.map(([v,t,k])=>`<div><b>${v}</b>${t}<i>${k}</i></div>`).join('')}</div></div><div class="pic">${picHtml('ship',s.c,{s:1600,now:1})}${s.size?`<div class="s-dim">${s.size[0].toFixed(1)} m</div>`:''}</div>`+
    `<div style="display:flex;flex-direction:column;gap:.8rem"><div class="s-facts">${facts.map(([k,v])=>`<div><span>${k}</span><b>${v}</b></div>`).join('')}</div>`+
    (L.length>1?`<div style="margin-top:auto"><span class="s-m" style="font-size:.88rem">Other Ships</span><div style="display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:.6rem;margin-top:.4rem">${L.filter(x=>x!==s).slice(0,2).map(x=>`<button type="button" class="s-tile" data-ship="${attrEsc(x.n)}" title="${attrEsc(x.n)}">${slotHtml('ship',x.c,{st:'height:4.4rem'})}<span style="text-align:left">${esc(x.n)} <span class="s-m">${hrs(x.h)} h</span></span></button>`).join('')}</div></div>`:'')+'</div></div>'+
    secBox('Hours by Patch',lost.length?'Numbers Mark a Loss':'',colsHtml(ord.map(p=>[esc(pShort(p))+mark(p),s.per[p]||0,1,hrs(s.per[p]||0)]),{st:'min-height:8rem',below:gaps?`<div class="s-gap">${gaps}</div>`:''}),'flex:1')+
    `<div class="s-grid s-two" style="grid-template-columns:minmax(0,1fr) minmax(0,1fr)">${secBox('Last Flights',since,`<div class="s-four">${fl||`<div class="s-empty">${D.since?'No Flight Recorded':'Record Telemetry to See Flights'}</div>`}</div>`)}`+
    secBox('Where It Was Lost',[lost.length?`${fmt(lost.length)} Known`:'',s.self?`${plural(s.self,'Self-Destruct')} Not Counted`:''].filter(Boolean).join(', '),`<div class="s-four">${ls||'<div class="s-empty">No Loss Known</div>'}</div>`)+'</div></div>';
  shMine(s);
}
"""
