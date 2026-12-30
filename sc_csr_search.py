"""The search over everything in CSR: Ctrl+K on every page, or the field at the top of the menu.

SEARCH_MODEL_JS is plain and tested with node: fsEntry makes a row of the index, fsScore says how well it fits, fsFind puts the hits into groups,
fsKeep holds the picture still while a list that loaded later joins. The words are compared without capitals, quotes and dashes.

Blueprints, contracts, factions, your ships and the pages are in the page already and are read anew at every opening. The Catalog, the places and the
loadouts are asked for at the first one and kept, as on their own pages. A thing opens by the same way its own page uses, so the ways back are right.
What was opened last is kept in this browser only (localStorage)."""

SEARCH_CSS = r"""
/* ==== search everything ==== */
.s-fs{all:unset;box-sizing:border-box;cursor:pointer;flex:none;display:flex;gap:.55rem;align-items:center;height:2.1rem;margin:0 .8rem .7rem;padding:0 .6rem;border-radius:2px;background:var(--wellbg);box-shadow:inset 0 0 0 1px var(--l3);color:var(--lb);font-size:.88rem}.s-fs:hover{color:var(--tx);box-shadow:inset 0 0 0 1px var(--accent-hi)}.s-fs:focus-visible{outline:2px solid var(--tx);outline-offset:2px}
.s-fs svg{width:.95rem;height:.95rem;flex:none;color:var(--accent-hi)}.s-fs small{margin-left:auto;font-size:.76rem;color:var(--dm);white-space:nowrap}
.fs-o{position:fixed;inset:0;z-index:150;display:none;background:color-mix(in srgb,var(--bg) 66%,transparent)}.fs-o.on{display:block}
.fs{position:absolute;left:50%;top:8.4vh;transform:translateX(-50%);box-sizing:border-box;width:min(46rem,94vw);max-height:83vh;display:flex;flex-direction:column;background:var(--plate);border-radius:3px;box-shadow:0 0 0 1px var(--accent-hi),var(--menu-shadow);color:var(--tx)}
.fs-q{display:flex;align-items:center;gap:.8rem;height:3.6rem;padding:0 1.2rem;border-bottom:1px solid var(--l2);flex:none}.fs-q svg{width:1.3rem;height:1.3rem;flex:none;color:var(--accent-hi)}.fs-q input{all:unset;flex:1;min-width:0;font-size:1.3rem;color:var(--tx)}.fs-q input::placeholder{color:var(--dm)}
.fs-x{all:unset;cursor:pointer;color:var(--lb);font-size:.84rem;padding:.4rem .5rem;margin-right:-.5rem;border-radius:2px}.fs-x:hover{color:var(--tx)}.fs-x span+span{display:none}
.fs-l{flex:1;min-height:0;overflow:auto;overscroll-behavior:contain;scrollbar-width:thin;padding:.2rem 0 .6rem}
.fs-h{display:flex;justify-content:space-between;gap:1rem;padding:.75rem 1.2rem .25rem;color:var(--lb);font-size:.84rem}.fs-h button,.fs-w button{all:unset;cursor:pointer;color:var(--accent-text)}.fs-h button:hover,.fs-w button:hover{text-decoration:underline;text-underline-offset:.2rem}
.fs-r{display:grid;grid-template-columns:1.3rem minmax(0,1fr) auto;gap:.8rem;align-items:center;min-height:2.3rem;padding:.2rem 1.2rem;cursor:pointer}.fs-r>svg{width:1.1rem;height:1.1rem;fill:none;stroke:var(--lb);stroke-width:1.4;stroke-linejoin:round;stroke-linecap:round}.fs-r b{font-weight:var(--w-strong);overflow:hidden;text-overflow:ellipsis;white-space:nowrap;min-width:0}.fs-r b em{font-style:normal;color:var(--accent-text)}.fs-r.on b em{color:var(--tx);text-decoration:underline;text-decoration-color:var(--accent-text);text-underline-offset:.2rem}.fs-r b small{font-weight:var(--w-text);color:var(--lb);font-size:.84rem;margin-left:.35rem}.fs-r b .s-pk{margin-left:.45rem}
.fs-r>span{color:var(--lb);font-size:.86rem;max-width:22rem;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.fs-r.on{background:linear-gradient(90deg,color-mix(in srgb,var(--accent) 46%,transparent),color-mix(in srgb,var(--accent) 7%,transparent) 88%)}.fs-r.on>span{color:var(--tx)}.fs-r.best{min-height:3.9rem}.fs-r.best b{font-size:1.2rem}
.fs-w{padding:.6rem 1.2rem;color:var(--dm);font-size:.86rem;display:flex;gap:1rem}.fs-e{padding:2.4rem 1.2rem 2.8rem;text-align:center;color:var(--lb)}.fs-e b{display:block;color:var(--tx);font-size:1.2rem;margin-bottom:.4rem;overflow-wrap:anywhere}
.fs-f{flex:none;display:flex;gap:1.3rem;padding:.6rem 1.2rem;border-top:1px solid var(--l2);color:var(--lb);font-size:.84rem}
@media(max-width:900px){.s-fs{margin:0 auto .7rem;width:2.4rem;padding:0;justify-content:center}.s-fs span,.s-fs small{display:none}}
@media(max-width:700px){.fs{left:0;top:0;transform:none;width:100%;height:100%;max-height:none;border-radius:0;box-shadow:none}.fs-f{display:none}.fs-r{min-height:48px}.fs-r>span{max-width:9.5rem}.fs-r.best{row-gap:0;padding-top:.6rem;padding-bottom:.6rem}.fs-r.best>span{grid-column:2/-1;max-width:none}.fs-x{padding:.8rem}.fs-x span{display:none}.fs-x span+span{display:inline}}
"""

SEARCH_MODEL_JS = r"""
const FS_G=['Your Ships','Loadouts','Catalog','Blueprints','Places','Factions','Contracts','Pages and Settings'];
const fsNorm=s=>String(s||'').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f"\u201c\u201d'\u2019\u2018]/g,'').replace(/[-_/,.()]+/g,' ').replace(/\s+/g,' ').trim();
// is b the word a with at most m letters wrong. Two neighbors that changed places are one
function fsNear(a,b,m){ if(Math.abs(a.length-b.length)>m) return false; let o=null, p=[...Array(b.length+1).keys()]; for(let i=1;i<=a.length;i++){ const r=[i]; let lo=i; for(let j=1;j<=b.length;j++){ r[j]=Math.min(p[j]+1,r[j-1]+1,p[j-1]+(a[i-1]===b[j-1]?0:1)); if(o&&j>1&&a[i-1]===b[j-2]&&a[i-2]===b[j-1]) r[j]=Math.min(r[j],o[j-2]+1); lo=Math.min(lo,r[j]); } if(lo>m) return false; o=p; p=r; } return p[b.length]<=m; }
// a rifle in another look: "Karna "Valor" Rifle" is a Karna Rifle
const fsBase=n=>n.replace(/\s*["\u201c][^"\u201d]*["\u201d]/g,'').replace(/\s+/g,' ').trim();
// a row of the index. o {g group, n name, id, s the text at the right, a string or a function, k words nobody sees, mine, plan it has a site plan, old names it had before,
// look the thing it is only another look of, f what it is folded by}. A page's words count more than those of a thing
function fsEntry(o){ const N=fsNorm(o.n), fold=o.g==='Catalog'||o.g==='Blueprints', f=o.f||(fold?fsBase(o.n):''); return {...o,N,T:N.split(' '),J:N.replace(/ /g,''),X:[...new Set(fsNorm(`${o.n} ${typeof o.s==='string'?o.s:''} ${o.k||''}`).split(' '))],A:o.g==='Pages and Settings'?fsNorm(o.k).split(' '):null,O:(o.old||[]).map(fsNorm),f,rep:!f||(o.f?!o.look:o.n===f)}; }
/* exact name 100, it starts so 80, a page with the word in its name 75, a page's hidden word or a name of before 70, its words start so 60, somewhere in the name 40, in kind, planet or words 20. Your own things +8, a page +4, a longer name a little less */
function fsScore(o,q,W,j){ const v=o.N===q?100:o.N.startsWith(q)||j.length>2&&o.J.startsWith(j)?80:o.A&&W.every(w=>o.T.some(t=>t.startsWith(w)))?75:o.A&&W.every(w=>o.A.includes(w))||o.O.length&&o.O.some(n=>n.startsWith(q))?70:W.every(w=>o.T.some(t=>t.startsWith(w)))?60:W.every(w=>o.N.includes(w))?40:W.every(w=>o.X.some(t=>t.startsWith(w)))?20:0; return v?v+(o.mine?8:0)+(o.A?4:0)-Math.min(6,(o.N.length-q.length)*.15):0; }
const fsSort=new Intl.Collator('en',{numeric:true});
// {best the one on top or null, G groups [{g, n hits, R rows}], n hits, typo only names that look like it, q}. some: not every list is there yet, then nothing is guessed
function fsFind(L,text,some){
  const q=fsNorm(text), W=q.split(' ').filter(Boolean), j=q.replace(/ /g,''), none={best:null,G:[],n:0,typo:false,q}; if(!W.length) return none; let H=[], typo=false; for(const o of L){ const v=fsScore(o,q,W,j); if(v>0) H.push({o,v}); }
  if(!H.length&&q.length>3&&!some){ typo=true; for(const o of L) if(W.every(w=>o.T.some(t=>fsNear(w,t,w.length>7?2:w.length>3?1:0)))) H.push({o,v:10+(o.T.length===W.length?8:0)+(o.mine?4:0)-o.N.length*.02}); }      // the whole name before one word of it
  if(!H.length) return none; const at=g=>FS_G.indexOf(g); H.sort((a,b)=>b.v-a.v||at(a.o.g)-at(b.o.g)||fsSort.compare(a.o.n,b.o.n));
  const M=new Map(), rep=new Map(); for(const {o} of H) if(o.f&&o.rep&&!rep.has(o.g+o.f)) rep.set(o.g+o.f,o);
  for(const {o,v} of H){ let g=M.get(o.g); if(!g) M.set(o.g,g={g:o.g,v,n:0,R:[],seen:new Map()}); const had=o.f&&g.seen.get(o.f); if(!had||!o.look) g.n++; if(had){ had.more++; continue; } const r={e:o.f&&rep.get(o.g+o.f)||o,more:0}; if(o.f) g.seen.set(o.f,r); g.R.push(r); }
  const G=[...M.values()].sort((a,b)=>b.v-a.v||at(a.g)-at(b.g)).map(({g,n,R})=>({g,n,R})), n=G.reduce((a,g)=>a+g.n,0);
  return {best:q.length>1&&(H[0].v>=56||typo||n===1)?G[0].R[0]:null,G,n,typo,q}; }
// a list that came later: what was on top stays there, the groups that were there keep their place, new ones go below
function fsKeep(F,was){ if(!was||!was.G.length) return F; const at=g=>{ const i=was.G.findIndex(x=>x.g===g.g); return i<0?99:i; }, G=F.G.map((g,i)=>[g,i]).sort((a,b)=>at(a[0])-at(b[0])||a[1]-b[1]).map(x=>x[0]), id=was.best&&was.best.e, b=id&&G.flatMap(g=>g.R).find(r=>r.e.g===id.g&&r.e.id===id.id); return {...F,G,best:b||null}; }
// the name with the words that were typed marked, safe to put into the page
function fsMark(n,q,esc){ const l=n.toLowerCase(), R=[]; for(const w of String(q||'').split(' ').filter(Boolean)){ if(l.length!==n.length) break; let i=-1, k=l.indexOf(w); while(k>=0){ if(i<0) i=k; if(!k||!/[\p{L}\p{N}]/u.test(l[k-1])){ i=k; break; } k=l.indexOf(w,k+1); } if(i>=0) R.push([i,i+w.length]); }
  R.sort((a,b)=>a[0]-b[0]); let h='', at=0; for(const [a,b] of R){ if(b<=at) continue; const s=Math.max(a,at); h+=esc(n.slice(at,s))+'<em>'+esc(n.slice(s,b))+'</em>'; at=b; } return h+esc(n.slice(at)); }
// may a list be loaded ahead now: nobody has touched the page for a while, it is on the screen, and the game is known to be closed
const fsMay=s=>s.served&&!s.hidden&&!s.on&&s.game===false&&s.now-s.touched>=4000;
if(typeof module!=='undefined') Object.assign(module.exports,{fsMay,fsNorm,fsNear,fsBase,fsEntry,fsScore,fsFind,fsKeep,fsMark});
"""

SEARCH_JS = r"""
// ==== search everything ====
// st: how far a list is that is loaded, '' not asked for, wait, ok or bad. own: the rows of what is in the page. big: the rows of the loaded lists. K: the chosen row, all: groups shown in full
const FS={on:false,st:{Catalog:'',Places:'',Loadouts:''},own:[],big:{},F:null,K:0,ROW:[],all:new Set(),q:'',from:null,ret:null,at:[-1,-1],run:0,of:{},touched:Date.now()};
const FS_KEY='csr_find_last', FS_MAC=/Mac|iP(hone|ad|od)/.test(navigator.platform||''), FS_LOADED=['Loadouts','Catalog','Places'];
const FS_KIND={ship:'Ship',soon:'Unreleased Ship',gun:'Ship Gun',util:'Mining & Utility',missile:'Missile or Bomb',rack:'Missile Rack',shield:'Shield',power:'Power Plant',cooler:'Cooler',quantum:'Quantum Drive',radar:'Radar',life:'Life Support',module:'Ship Module',weapon:'Weapon',tool:'Tool',attachment:'Attachment',magazine:'Magazine',helmet:'Helmet',core:'Core',arms:'Arms',legs:'Legs',undersuit:'Undersuit',backpack:'Backpack'};
const FS_ONE={'Your Ships':'Your Ship',Loadouts:'Loadout',Catalog:'Catalog',Blueprints:'Blueprint',Places:'Place',Factions:'Faction',Contracts:'Contract'}, FS_ICON={'Your Ships':'ships',Loadouts:'loadouts',Catalog:'items',Blueprints:'blueprints',Places:'places',Factions:'reputation',Contracts:'missions'};
// the words nobody sees that lead to a page or to a tab of Settings. A tab that isn't listed is found by its name
const FS_PAGE={overview:'home hours',next:'track next craft',blueprints:'craft recipe',reputation:'rep rank standing faction',plan:'route stops cargo hold',places:'map planet moon station',missions:'contracts pay',ships:'hours flown hangar',items:'specs prices shop buy ship item',loadouts:'guns components build gear',flight:'quantum records g',combat:'kills deaths injuries',economy:'money auec trades',activity:'playtime hours foot',stability:'crash error disconnect server',system:'pc fps graphics settings driver',orgs:'rsi org avatar',legacy:'old kills pu ac',mine:'mining ore materials gather'};
const FS_SET={updates:'version beta new update changelog',transfer:'export import backup transfer move',online:'prices catalogs refresh internet',downloads:'3d pictures disk space offline packs',telemetry:'game data recording port',kestrel:'tablet phone auto hold manual layout qr code squad',sounds:'sound volume mute warning voice alert loud quiet test',about:'license legal privacy support'};
const FS_NOTE='sound volume mute warning voice';
const fsPages=()=>{ const P=[], add=(n,s,k,id)=>P.push({g:'Pages and Settings',n,s,k,id}), has=k=>!!SECTIONS[k];
  [...NAV_PAGES,'legacy','mine'].forEach(k=>{ if(has(k)) add(SECTIONS[k].title,k==='legacy'?SECTIONS.combat.title:(NAV_FOLD[navHome(k)]||['Page'])[0],FS_PAGE[k]||'','page '+k); });
  if(has('places')) add('Places With Site Plan',()=>PLC?`Places, ${fmt((PLC.d||[]).length)}`:'Places','map floor building station inside','plans');
  if(DATA.csr&&!PIC_OFF) add('Read Rep From mobiGlas','Reputation','rep rank ranks reputation delphi screen','ranks'); if(has('loadouts')){ add('Randomize','Loadouts','random dice','page loadouts'); add('Load a Code','Loadouts','share import csr1','code'); }
  const T=setTabs.filter(b=>SERVED||b.dataset.set==='about'), loud=T.some(b=>b.dataset.set==='sounds'); T.forEach(b=>{ const k=b.dataset.set, t=b.textContent.trim(); add(k==='transfer'?'Backup and Import':t,k==='transfer'?'Settings, '+t:'Settings',(FS_SET[k]||'')+(k==='kestrel'&&!loud?' '+FS_NOTE:''),'set '+k); });
  const kes=$('#navKestrel'); if(SERVED&&kes&&kes.style.display!=='none') add('Connect a Tablet','Kestrel','tablet phone ipad qr code scan connect steps game data access wifi firewall','tablet');
  add('Known Issues','Website \u2197','bug fault workaround','issues'); add('Report a Bug','Settings, About','bug support mail help','set about');
  if(has('items')) IT_KINDS.forEach(([k,t])=>{ if(k!=='armor') add(t,()=>{ const n=IT.d?IT.d.list.filter(r=>r.k===k).length:0; return n?`Catalog, ${fmt(n)}`:'Catalog'; },k==='ship'?'':FS_KIND[k],'kind '+k); }); return P; };
// contracts of one faction with the same name are one row. One without a faction says its system
function fsContracts(){ const M=new Map(); ((DATA.missions||{}).rows||[]).forEach((m,i)=>{ const n=m[MR.TITLE], f=m[MR.FAC]||gainOf(i,'')[2]||''; if(!n) return; const k=n+'|'+f, e=M.get(k); if(e) e.rows.push(i); else M.set(k,{g:'Contracts',n,f_:f,k:'mission contract',id:k,rows:[i]}); });
  return [...M.values()].map(e=>({...e,s:e.f_||bpSys([...new Set(e.rows.flatMap(i=>DATA.missions.rows[i][MR.SYS]||[]))])})); }
function fsOwn(){
  const S=shipsOf().list.map(s=>({g:'Your Ships',n:s.n,s:`${hrs(s.h)} h`,k:s.man||'',id:s.n,mine:1})), P=planOf();
  const B=DATA.missions?bpAll().map(r=>({g:'Blueprints',n:r[1],s:()=>`${bpKind(r)}, ${bpStatus(r)[1]}`,k:`${bpKind(r)} ${r[3]} ${r[4]||''}`,id:r[0],mine:bpHas(r)?1:0})):[];
  const R=DATA.csr?Object.keys(P.rep).map(f=>({g:'Factions',n:f,s:()=>repOn(repOf(f))?repOf(f).now||'Neutral':'Unknown',k:'rep reputation standing',id:f})):[];
  return [...S,...B,...R,...fsContracts(),...fsPages()].map(fsEntry); }
const FS_ROWS={
  Catalog:()=>{ const D=IT.d, old={}; for(const c in D.was||{}){ const [b,,n]=D.was[c]; if(n) (old[b]=old[b]||[]).push(n); } const title=Object.fromEntries(IT_KINDS.map(k=>[k[0],k[1]]));
    return D.list.flatMap(r=>{ const s=[FS_KIND[r.k]||'',r.m].filter(Boolean).join(', '), k=`${title[r.k]||''} ${r.cl||''}`, had=old[r.c]&&old[r.c].filter(n=>n!==r.n); return [{g:'Catalog',n:r.n,s:had&&had.length?`${s}, Was ${had[0]}`:s,k:k+' '+(had||[]).join(' '),id:r.c,f:r.c,old:had},...r.sk.map(([c,n])=>({g:'Catalog',n,s,k,id:c,f:r.c,look:r.c}))]; }); },
  // planets, moons and systems too, their id is a text: 'body Hurston', 'system nyx'
  Places:()=>{ const n={}, m=PLC.s.map(()=>0); PLC.p.forEach((p,i)=>{ n[p[1]]=(n[p[1]]||0)+1; m[pSys(i)]++; });
   return [...PLC.b.map((b,i)=>({g:'Places',n:b[0],s:[b[2]?`Moon of ${b[2]}`:'Planet',PLC.s[b[1]][1],n[i]?plural(n[i],'Place'):''].filter(Boolean).join(', '),k:'body planet moon',id:'body '+b[0]})),...PLC.s.map((s,i)=>({g:'Places',n:s[1],s:`Star System, ${plural(m[i],'Place')}`,k:'star system',id:'system '+s[0]})),...PLC.p.map((p,i)=>({g:'Places',n:p[0],s:()=>[plType(i),pBody(i)?pBody(i)[0]:`In Space, ${PLC.s[pSys(i)][1]}`,plHint(i)].filter(Boolean).join(', '),k:PLC.hay[i],id:i,plan:hasPlan(i)}))]; },
  Loadouts:()=>{ const K=loKept(); return [...Object.values(K).filter(L=>!loSaved(L.id)),...LO.list.map(L=>K[L.id]||L)].map(L=>({g:'Loadouts',n:L.name,s:L.kind==='person'?'Gear':(loItem(L.of)||{}).n||'Ship',k:'loadout',id:L.id,mine:1})); }};
const fsGot={Catalog:()=>!!IT.d,Places:()=>!!PLC,Loadouts:()=>!!LO.list&&!!IT.d};
// the rows of the Catalog and the places stay as long as their data does
function fsTake(g){ FS.st[g]='ok'; const of={Catalog:IT.d,Places:PLC}[g]; if(of&&FS.of[g]===of) return; FS.of[g]=of; FS.big[g]=FS_ROWS[g]().map(fsEntry); }
const FS_ASK={
  Catalog:()=>itLoad().then(()=>{ if(!IT.d){ IT.err=''; throw 0; } }),
  Places:()=>new Promise((y,n)=>{ plcLoad(y); if(plcWait) plcWait.catch(n); }),
  Loadouts:()=>loGet().then(()=>{ if(LO.err||!IT.d){ LO.err=''; LO.list=null; IT.err=''; throw 0; } })};
// asks for a list once. What fails can be asked for again. Loadouts bring the Catalog along: what came with another list counts too
function fsAsk(g){ if(!SECTIONS[{Catalog:'items',Places:'places',Loadouts:'loadouts'}[g]]||FS.st[g]==='wait') return; if(fsGot[g]()){ fsTake(g); return; } FS.st[g]='wait'; FS_ASK[g]().then(()=>fsTake(g),()=>{ FS.st[g]='bad'; }).then(()=>{ FS_LOADED.forEach(k=>{ if(FS.st[k]==='bad'&&fsGot[k]()) fsTake(k); }); if(FS.on) fsJoin(); }); }
const fsAll=()=>[...FS.own,...FS_LOADED.flatMap(g=>FS.big[g]||[])], fsWait=()=>FS_LOADED.some(g=>FS.st[g]==='wait');
// ---- what was opened last, five of them, in this browser only. A place is kept by its position: its row changes with the game's data
const fsLast=()=>{ try{ const L=JSON.parse(localStorage.getItem(FS_KEY)); return Array.isArray(L)?L.filter(x=>x&&FS_G.includes(x.g)&&typeof x.n==='string'&&typeof x.id==='string').slice(0,5):[]; }catch(e){ return []; } };
const fsStore=L=>{ try{ localStorage.setItem(FS_KEY,JSON.stringify(L.slice(0,5))); }catch(e){} };
const fsText=e=>{ try{ return typeof e.s==='function'?e.s():e.s||''; }catch(x){ return ''; } };
const fsKey=e=>e.g==='Places'&&typeof e.id==='number'?pKey(e.id):String(e.id);
function fsKeepLast(e){ const id=fsKey(e); fsStore([{g:e.g,n:e.n,id,s:fsText(e)},...fsLast().filter(x=>x.g!==e.g||x.id!==id)]); }
// an entry of that list as it is now. null: it is gone. While its list still loads, as it was
function fsNow(x){ if(FS_LOADED.includes(x.g)&&FS.st[x.g]!=='ok') return {...x,old_:1}; const L=x.g==='Places'?FS.big.Places:FS_LOADED.includes(x.g)?FS.big[x.g]:FS.own; return L.find(e=>e.g===x.g&&(x.g!=='Places'||e.n===x.n)&&fsKey(e)===x.id)||null; }
const fsStart=()=>['page next','page blueprints','page items','plans','tablet'].map(id=>FS.own.find(e=>e.g==='Pages and Settings'&&e.id===id)).filter(Boolean);
// ---- opening a thing
function fsBp(key,way){ bpFrom(); Object.assign(BP,{key,way:way==null?null:way,had:null,tab:way==null?'':'list'}); gotoSec('blueprints'); if(way!=null){ const b=$('.s-ctr.s-sel'); if(b) b.scrollIntoView({block:'nearest'}); } }
function fsContract(e){ const R=e.rows, acc=((MISN&&MISN.acc)||[]).find(([r,t])=>r!=null?R.includes(r):t===e.n); if(acc&&SECTIONS.plan){ planFor(acc[0]!=null?acc[0]:R[0]); return; }
  const L=bpAll().filter(r=>bpIds(r).some(i=>R.includes(i))), r=L.find(r=>!bpHas(r))||L[0]; if(r) fsBp(r[0],bpIds(r).find(i=>R.includes(i))); else{ if(planOf().rep[e.f_]) REP.f=repWay(R[0],e.f_); gotoSec('reputation'); } }
function fsPage(id){ const [w,k]=id.split(' ');
  if(w==='page'){ if(k==='items') IT.sel=null; if(k==='blueprints'){ BP.key=null; BP.from=''; } if(k==='places'){ SITE.i=null; PL.back=''; } if(k==='loadouts') Object.assign(LO,{view:'',cmp:null}); if(k==='mine') MW.from=null; if(k==='plan') PLV.look=null; gotoSec(k); }
  else if(w==='plans') plcLoad(()=>{ plFrom(); SITE.i=null; Object.assign(PL,{mine:false,q:'',sys:null,body:null,sv:null,pl:1,by:'type'}); PL.grp.clear(); PL.at=null; if(PL.i==null||!hasPlan(PL.i)) PL.i=placesBest(hasPlan); gotoSec('places'); });
  else if(w==='kind'){ Object.assign(IT,{sel:null,kind:k,q:'',sort:null}); gotoSec('items'); } else if(w==='set') setOpen(k); else if(w==='tablet') kestrelOpen(); else if(w==='ranks') rkOpen(); else if(w==='issues') open($('#issuesLnk').href,'_blank','noopener');
  else if(w==='code') Promise.all([itLoad(),LO.list?0:loGet()]).then(()=>{ Object.assign(LO,{view:'',cmp:null}); gotoSec('loadouts'); hgLoad(); }); }
// Places on a planet, a moon or in the space of a system, at the place you know best there
function fsBody(id){ const k=id.slice(id.indexOf(' ')+1), at=id[0]==='b'?PLC.b.findIndex(b=>b[0]===k):-1-PLC.s.findIndex(s=>s[0]===k), i=placesBest(i=>plcP(i)[1]===at), s=pSysOf(at); openPlace(i>=0?i:placesBest(i=>pSys(i)===s)); }
const FS_GO={'Your Ships':e=>openShip(e.id),Loadouts:e=>loOpen(e.id),Catalog:e=>itOpen(e.id),Blueprints:e=>fsBp(e.id),Places:e=>typeof e.id==='number'?openPlace(e.id):fsBody(e.id),Factions:e=>{ REP.f=e.id; gotoSec('reputation'); },Contracts:fsContract,'Pages and Settings':e=>fsPage(e.id)};
// leaves the search and runs it. A loadout with changes asks first, unless its page stays (here)
function fsRun(run,here){ fsClose(true); if(typeof SH!=='undefined'&&SH.big) shBig(false); FS.ret=null; const go=()=>{ LO.pass=true; try{ run(); }finally{ LO.pass=false; } }; if(here||!loHold(go,null,null)) go(); }
function fsPick(e){ if(!e) return;
  if(e.old_){ const run=++FS.run, go=()=>{ if(!FS.on||run!==FS.run) return; const n=fsNow(e); if(n&&n.old_&&FS.st[e.g]==='wait') FS.then=go; else if(n&&!n.old_) fsPick(n); else fsDraw(); }; fsAsk(e.g); if(FS.st[e.g]==='ok') go(); else FS.then=go; return; }
  fsKeepLast(e); fsRun(()=>FS_GO[e.g](e),e.g==='Pages and Settings'&&/^(set|tablet|issues|ranks)/.test(e.id)); }
// ---- Show All: the page of a group with the word in its search. Factions, contracts and pages have no page with a search, they unfold here
const FS_PAGES={'Your Ships':['ships',q=>{ SHIP_Q=q; }],Loadouts:['loadouts',q=>Object.assign(LO,{view:'',cmp:null,find:q,every:false,pop:''})],Catalog:['items',q=>{ delete FL.s['items '+IT.kind]; Object.assign(IT,{sel:null,q,sort:null}); }],Blueprints:['blueprints',q=>{ bpReset(); Object.assign(BP,{key:null,from:'',q}); }],
  Places:['places',q=>{ SITE.i=null; Object.assign(PL,{mine:false,q,sys:null,body:null,sv:null,pl:'',by:'type',back:'',pick:null}); PL.grp.clear(); if(PL.i==null) PL.i=placesFirst(); PL.at=null; }]};
// the page you are on by its name, for the way back
const fsHere=()=>section==='places'&&SITE.i!=null&&PLC?plcP(SITE.i)[0]:pageName(section);
function fsShow(g){ const P=FS_PAGES[g]; if(!P||!SECTIONS[P[0]]){ FS.all.add(g); fsDraw(); return; } const q=FS.q.trim(), t=fsHere(), w=whState(whNow()).wh; fsRun(()=>{ P[1](q); FS.ret={at:P[0],t,w}; gotoSec(P[0]); }); }
// the way back on that page. pageHead asks for it
const fsBack=()=>FS.ret&&FS.ret.at===section?backLink(esc(FS.ret.t),'data-fsback'):'';
document.addEventListener('click',e=>{ const t=e.target.closest&&e.target.closest('[data-fsback],[data-sec],[data-fs],#fsBtn'); if(!t) return; if(t.dataset.sec){ FS.ret=null; return; } if('fsback' in t.dataset){ const r=FS.ret; FS.ret=null; if(r){ whTo(r.w); whLook(); } } else fsOpen(t.dataset.fs||''); },true);
// ---- the window
const FS_LENS='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.2"/><path d="M15.2 15.2l5.3 5.3"/></svg>', FS_WINDOW='M2.5 3h11v10h-11zM2.5 6h11M5.5 6v7';
// something is open or asks a question: the search stays away
const fsBusy=()=>!!document.querySelector('.modal-back.on,.modal-back.open,.hg-o,.tour,#csrTerm.on,#sup.on,#mainHint.on,#kModal.on');
function fsBox(){ let o=$('#fsO'); if(o) return o; o=document.createElement('div'); o.id='fsO'; o.className='fs-o';
  o.innerHTML=`<div class="fs" role="dialog" aria-modal="true" aria-label="Search Everything"><div class="fs-q">${FS_LENS}<input id="fsQ" type="text" role="combobox" aria-expanded="true" aria-controls="fsL" aria-autocomplete="list" placeholder="Search Everything" aria-label="Search Everything" autocomplete="off" autocapitalize="off" spellcheck="false" enterkeyhint="go"><button type="button" class="fs-x" aria-label="Close"><span>Esc</span><span>Close</span></button></div><div class="fs-l" id="fsL" role="listbox" aria-label="Results"></div><div class="fs-f" aria-hidden="true"><span>\u2191 \u2193 Choose</span><span>Enter Open</span><span>Esc Close</span></div></div>`;
  document.body.append(o); const q=o.querySelector('#fsQ'), l=o.querySelector('#fsL'); q.oninput=()=>{ FS.q=q.value; FS.K=0; FS.all.clear(); FS.F=null; FS.then=null; fsDraw(); l.scrollTop=0; };
  o.addEventListener('mousedown',e=>{ if(!e.target.closest('input')) e.preventDefault(); });      // the cursor stays in the field
  o.addEventListener('click',e=>{ e.stopPropagation(); if(e.target===o||e.target.closest('.fs-x')){ fsClose(); return; } const a=e.target.closest('[data-fsall]'), r=e.target.closest('[data-fsi]'), n=e.target.closest('[data-fsagain]'); if(a) fsShow(a.dataset.fsall); else if(n){ FS_LOADED.forEach(g=>{ if(FS.st[g]==='bad'){ FS.st[g]=''; fsAsk(g); } }); fsDraw(FS.F); q.focus(); } else if(r) fsPick(FS.ROW[+r.dataset.fsi]); });
  // only a hand that moves chooses: a list that grows under a resting pointer doesn't
  o.addEventListener('mousemove',e=>{ if(e.screenX===FS.at[0]&&e.screenY===FS.at[1]) return; const first=FS.at[0]<0; FS.at=[e.screenX,e.screenY]; if(first) return; const r=e.target.closest('[data-fsi]'); if(r&&+r.dataset.fsi!==FS.K){ FS.K=+r.dataset.fsi; fsMarkRow(); } });
  return o; }
const fsRow=(r,q,best)=>{ const e=r.e, i=FS.ROW.push(e)-1, s=fsText(e), icon=FS_ICON[e.g]?NAV_IC[FS_ICON[e.g]]:/^page /.test(e.id)&&NAV_IC[e.id.slice(5)]||FS_WINDOW; return `<div class="fs-r ${best?'best':''}" role="option" id="fsR${i}" data-fsi="${i}"><svg viewBox="0 0 16 16" aria-hidden="true"><path d="${icon}"/></svg><b title="${attrEsc(e.n)}">${fsMark(e.n,q,esc)}${e.plan?planSvg():''}${r.more?`<small>+${fmt(r.more)} ${r.more>1?'Looks':'Look'}</small>`:''}</b><span title="${attrEsc(s)}">${esc(best&&FS_ONE[e.g]&&!(e.g==='Places'&&typeof e.id==='string')?[FS_ONE[e.g],s].filter(Boolean).join(', '):s)}</span></div>`; };
const fsHead=(t,b)=>`<div class="fs-h" role="presentation"><span>${t}</span>${b||''}</div>`;
function fsDraw(was){
  const l=$('#fsL'), t=FS.q; if(!l) return; const some=fsWait(); let h=''; FS.ROW=[];
  if(!fsNorm(t)){ const L=fsLast().map(fsNow).filter(Boolean), S=L.length?L:fsStart(); FS.F=null; h=fsHead(L.length?'Last Opened':'Start Here')+S.map(e=>fsRow({e,more:0},'')).join(''); }
  else{ let F=fsFind(fsAll(),t,some); if(was) F=fsKeep(F,was); FS.F=F; if(!F.n) h=some?'':`<div class="fs-e"><b>Nothing Found for \u201c${esc(t.trim())}\u201d</b>Ships, items, blueprints, places, contracts, factions, pages and settings were searched.</div>`;
    else{ if(F.typo) h+=fsHead(`Nothing for \u201c${esc(t.trim())}\u201d, Similar Names`); if(F.best) h+=fsRow(F.best,F.q,1); const top=F.G.length>4?3:4;
      for(const g of F.G){ const R=g.R.filter(r=>r!==F.best), open=FS.all.has(g.g), n=open?300:top; if(!R.length) continue; h+=fsHead(g.g,R.length>n?open?`<span>First ${n} of ${fmt(g.n)}</span>`:`<button type="button" data-fsall="${g.g}">Show All ${fmt(g.n)} \u203a</button>`:'')+R.slice(0,n).map(r=>fsRow(r,F.q)).join(''); } } }
  if(fsNorm(t)) h+=FS_LOADED.map(g=>FS.st[g]==='wait'?`<div class="fs-w">Loading ${g}</div>`:FS.st[g]==='bad'?`<div class="fs-w" role="alert">${g==='Catalog'?'The Catalog':g} Not Loaded<button type="button" data-fsagain="${g}">Try Again</button></div>`:'').join('');
  l.innerHTML=h; FS.K=Math.max(0,Math.min(FS.K,FS.ROW.length-1)); fsMarkRow(); }
function fsMarkRow(see){ const l=$('#fsL'), q=$('#fsQ'); l.querySelectorAll('.fs-r').forEach((r,i)=>{ r.classList.toggle('on',i===FS.K); r.setAttribute('aria-selected',i===FS.K); }); const r=$('#fsR'+FS.K); if(r) q.setAttribute('aria-activedescendant',r.id); else q.removeAttribute('aria-activedescendant'); if(r&&see){ const h=FS.K?null:l.firstElementChild; (h||r).scrollIntoView({block:'nearest'}); r.scrollIntoView({block:'nearest'}); } }
// a list came: the chosen row stays the same thing
function fsJoin(){ const e=FS.ROW[FS.K], y=$('#fsL').scrollTop, then=FS.then; fsDraw(FS.F); if(e){ const i=FS.ROW.findIndex(x=>x.g===e.g&&fsKey(x)===(e.old_?e.id:fsKey(e))); if(i>=0){ FS.K=i; fsMarkRow(); } } $('#fsL').scrollTop=y; if(then){ FS.then=null; then(); } }
function fsOpen(word){
  if(FS.on||fsBusy()) return false; if(typeof sureOff==='function') sureOff(); if(typeof openScope==='function') openScope(false); if(typeof bellMenu==='function') bellMenu(false);
  const o=fsBox(), q=$('#fsQ'); Object.assign(FS,{on:true,q:word||'',K:0,F:null,then:null,from:document.activeElement,at:[-1,-1]}); FS.all.clear(); FS.own=fsOwn(); FS_LOADED.forEach(g=>{ if(FS.st[g]==='ok'||FS.st[g]==='bad') FS.st[g]=''; fsAsk(g); }); if(typeof misLoad==='function') misLoad();
  q.value=FS.q; o.classList.add('on'); fsDraw(); $('#fsL').scrollTop=0; q.focus({preventScroll:true}); q.select(); return true; }
function fsClose(away){ if(!FS.on) return; FS.on=false; FS.then=null; $('#fsO').classList.remove('on'); const f=FS.from; FS.from=null; if(f&&f!==document.body&&f.isConnected&&f.getClientRects().length) f.focus({preventScroll:true}); else $('#fsQ').blur(); }
// before every other listener and before the browser: Ctrl+K is its own search field in Edge, Chrome and Firefox
addEventListener('keydown',e=>{
  if((FS_MAC?e.metaKey&&!e.ctrlKey:e.ctrlKey&&!e.metaKey)&&!e.altKey&&!e.shiftKey&&(String(e.key).toLowerCase()==='k'||e.code==='KeyK'&&!/^[a-z]$/i.test(e.key))){ e.preventDefault(); e.stopImmediatePropagation(); if(e.repeat) return; if(FS.on) fsClose(); else fsOpen(); return; }
  if(!FS.on) return; e.stopImmediatePropagation(); if(e.isComposing) return; const n=FS.ROW.length, to={ArrowDown:FS.K+1,ArrowUp:FS.K-1,PageDown:Math.min(n-1,FS.K+8),PageUp:Math.max(0,FS.K-8)}[e.key], on=document.activeElement;
  if(e.key==='Escape'){ e.preventDefault(); fsClose(); }
  else if(to!=null){ e.preventDefault(); if(n){ FS.K=(to+n)%n; fsMarkRow(true); } if(on!==$('#fsQ')) $('#fsQ').focus(); }
  else if(e.key==='Enter'&&on===$('#fsQ')){ e.preventDefault(); if(!e.repeat) fsPick(FS.ROW[FS.K]); }
  else if(e.key==='Tab'){ e.preventDefault(); const B=[...$('#fsO').querySelectorAll('input,button')].filter(b=>b.getClientRects().length), i=B.indexOf(on); B[(i+(e.shiftKey?B.length-1:1))%B.length].focus(); }
},true);
addEventListener('popstate',()=>{ if(FS.on) fsClose(true); },true);
// ---- ahead of time: who types at once finds everything. One list after the other while the page rests and the game is closed, all of them when the
// pointer or the keyboard comes to the search
['pointermove','pointerdown','keydown','wheel','touchstart'].forEach(k=>addEventListener(k,()=>{ FS.touched=Date.now(); },{passive:true,capture:true}));
const fsNext=()=>['Places','Catalog','Loadouts'].find(g=>!FS.st[g]);
const fsAhead=setInterval(()=>{ const g=fsNext(); if(!g){ clearInterval(fsAhead); return; } if(fsWait()||!fsMay({served:SERVED,hidden:document.hidden,on:FS.on,game:(LAST_WATCH||{}).game,now:Date.now(),touched:FS.touched})) return; (window.requestIdleCallback||setTimeout)(()=>{ if(!FS.st[g]&&!FS.on) fsAsk(g); }); },1000);
['pointerenter','focus'].forEach(k=>{ const b=$('#fsBtn'); if(b) b.addEventListener(k,()=>{ if(SERVED) FS_LOADED.forEach(g=>{ if(!FS.st[g]) fsAsk(g); }); }); });
{ const k=$('#fsKey'); if(k&&FS_MAC) k.textContent='\u2318K'; }
"""


def script():
    return SEARCH_MODEL_JS + SEARCH_JS
