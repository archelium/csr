"""Deaths, saved spots and the ship you left, on CSR's Places: "Show: Yours". Styling and script on top of sc_csr_places.py.
The data comes from /api/spots (sc_myspots.Book.page). Only an exact spot, a place or a region is on the map and can be a route."""

SPOTS_CSS = r"""
.s-plshow{overflow:visible}.s-plshow .s-seg{margin-right:-.55rem;flex:none}.s-spic{width:1.15rem;height:1.15rem;display:block;flex:none;fill:none;stroke:currentColor;stroke-width:1.7;stroke-linejoin:round}
.s-typh{font-size:.84rem;color:var(--lb);margin:.5rem 0 .1rem}
.s-spot{grid-template-columns:1.3rem minmax(0,1fr) auto;gap:.6rem;min-height:2.62rem;width:100%;box-sizing:border-box;padding:.12rem .5rem .12rem .2rem}.s-spot small{display:block;color:var(--lb);font-size:.84rem}.s-spot b{display:block}
.s-spot>span:last-child{color:var(--lb);font-size:.9rem}.s-moreb{width:100%;margin:.5rem 0}
.s-pld .go .two{display:grid;grid-template-columns:1fr 1fr;gap:.5rem}.s-noat{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;color:var(--lb)}
"""

SPOTS_JS = r"""
// ==== your deaths and spots on Places ====
const PY={d:null,at:'',k:'d',lv:null,all:true,id:null,max:200,form:null,sure:false,err:''};
const SPOT_SVG={d:'<path d="M5 11a7 7 0 0 1 14 0v4l-2 1v3H7v-3l-2-1z"/><circle cx="9" cy="12" r="1.4"/><circle cx="15" cy="12" r="1.4"/><path d="M11 19v-2M13 19v-2"/>',s:'<path d="M12 4l2.4 5 5.6.7-4.1 3.8 1.1 5.5-5-2.8-5 2.8 1.1-5.5L4 9.7 9.6 9z"/>',h:'<path d="M12 2l4 6v8l5 4v2h-6l-3-2-3 2H3v-2l5-4V8z"/>'};
const spotSvg=k=>`<svg class="s-spic" viewBox="0 0 24 24" aria-hidden="true">${SPOT_SVG[k]}</svg>`, SPOT_P={d:'M5 11a7 7 0 0 1 14 0v4l-2 1v3H7v-3l-2-1z',s:'M12 4l2.4 5 5.6.7-4.1 3.8 1.1 5.5-5-2.8-5 2.8 1.1-5.5L4 9.7 9.6 9z',h:'M12 2l4 6v8l5 4v2h-6l-3-2-3 2H3v-2l5-4V8z'};
const SPOT_LV=[['exact','Exact'],['place','Place'],['region','Region'],['body','Body'],['space','Space'],['last','Last Known'],['none','Unknown']], lvWord=v=>(SPOT_LV.find(x=>x[0]===v)||['',''])[1], SPOT_K={d:['Death','Deaths'],s:['Saved Spot','Saved Spots'],h:['Your Ship','Your Ship']};
const spotKey=()=>`${currentChannel}|${currentAccount}`;
function spotTake(d){
  const bi=n=>PLC.b.findIndex(b=>b[0]===n), si=n=>PLC.s.findIndex(s=>s[0]===n), at=(b,s)=>b?bi(b)<0?null:bi(b):si(s)<0?null:-1-si(s);
  const L=(d.deaths||[]).map(r=>({k:'d',id:r[0],t:r[1],lv:r[2],n:r[3]||(r[2]==='none'?'Unknown Place':r[5]||'Space'),at:at(r[5],r[4]),x:r[6],r:r[7],err:r[8],ship:r[9],gear:r[10],by:r[11],patch:r[12],ago:r[13],pi:r[14]}));
  for(const [k,a] of [['s',d.saved||[]],['h',d.ship?[d.ship]:[]]]) a.forEach(s=>L.push({k,id:s.id,t:s.t,lv:'exact',n:s.name,at:at(s.body,s.sys),x:s.xyz,r:0,err:s.err}));
  L.forEach(q=>{ if(q.at==null) q.x=null; }); PY.d={L,sent:d.sent,raw:JSON.stringify(d)}; PY.at=spotKey();
}
function spotLoad(b){
  const key=spotKey(), url='/api/spots';
  return (b?fetch(url,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({...b,channel:currentChannel,account:currentAccount})}):fetch(`${url}?channel=${encodeURIComponent(currentChannel)}&account=${encodeURIComponent(currentAccount)}`,{cache:'no-store'}))
    .then(r=>r.json()).then(d=>{ if(key!==spotKey()) return ''; if(!d.ok) return d.error||'Not Saved'; if(PY.d&&PY.at===key&&PY.d.raw===JSON.stringify(d)) return ''; spotTake(d); yoursDraw(); return ''; }).catch(()=>'CSR Does Not Answer');
}
setInterval(()=>{ if(section==='places'&&PL.mine&&PLC&&!document.hidden&&!PY.form) spotLoad(); },10000);
const spotAll=()=>PY.d&&PY.at===spotKey()?PY.d.L:[], spotNow=()=>spotAll().find(q=>q.id===PY.id)||null, spotSame=(a,b)=>a.k===b.k&&a.at===b.at&&(a.x&&b.x?a.x.every((v,i)=>v===b.x[i]):a.n===b.n&&!a.x&&!b.x);
const spotHit=()=>{ const W=placesWords(); return q=>!W.length||W.every(w=>`${q.n} ${q.ship||''} ${q.at==null?'':q.at>=0?PLC.b[q.at][0]:'space'}`.toLowerCase().includes(w)); };
const spotOf=()=>{ const h=spotHit(); return spotAll().filter(q=>q.k===PY.k&&(!PY.lv||q.lv===PY.lv)&&h(q)); };
const spotShown=()=>{ const L=spotOf(); return PY.all||PL.q.trim()?L:L.filter(q=>q.at===PL.at); };
const spotDate=t=>{ const d=new Date(t*1000), p=n=>String(n).padStart(2,'0'); return [`${MON[d.getMonth()]} ${d.getDate()}`,d.getFullYear(),`${p(d.getHours())}:${p(d.getMinutes())}`]; };
const spotWhere=q=>q.at==null?'':q.at>=0?PLC.b[q.at][0]:'In Space';
// the marks of the map: deaths at one spot are one
function spotPins(){
  const out=[], sel=spotNow(); spotAll().filter(q=>q.x&&q.at===PL.at&&(q.k!=='d'||PY.k==='d')&&(q.k!=='d'||!PY.lv||q.lv===PY.lv)).sort((a,b)=>(b===sel)-(a===sel)||(a.k==='d')-(b.k==='d')||b.t-a.t).forEach(q=>{ const h=out.find(o=>spotSame(o.q,q)); if(h) h.c++; else out.push({q,c:1,on:q===sel}); }); return out;
}
function yoursSet(on){ PL.mine=on; if(!on&&PL.at!=null&&plcP(PL.i)[1]!==PL.at&&PLC.p.some(p=>p[1]===PL.at)) PL.i=placesBest(i=>plcP(i)[1]===PL.at); PY.form=null; PY.err=''; if(on&&!spotNow()) PY.id=null; secPlaces(); }
function yoursDraw(){
  if(section!=='places'||!PL.mine||!$('#plDet')) return;
  if(!spotNow()){ const L=spotShown(), q=L.find(x=>x.x)||L[0]; PY.id=q?q.id:null; if(q&&q.at!=null&&q.at!==PL.at) PL.at=null; }
  const q=spotNow(); yoursMap(q,PL.at==null); yoursList(); yoursDetail(); placesAround();
}
function yoursMap(q,first){
  const at=q&&q.at!=null?q.at:PL.at??plcP(PL.i)[1], was=PL.at; placesShow(at,null,first||!PL.map);
  if(q&&q.x&&q.at===PL.at){ const to=PL.map.seeXyz(q.x); if(at>=0) to.la=Math.max(-60,Math.min(60,to.la*.75)); if(was===at&&!first) PL.map.go(to); else { Object.assign(PL.view,at>=0?{la:to.la,lo:to.lo-18}:{}); PL.map.draw(); } }
  const P=spotAll().filter(s=>s.k==='d'&&s.at===PL.at), on=P.filter(s=>s.x).length; $('#plGr').textContent=P.length?`${on} on the Map, ${P.length-on} Without a Position`:'';
}
function yoursList(){
  const L0=spotOf(), all=PY.all||!!PL.q.trim(), S=pSysOf(PL.at), n=f=>L0.reduce((a,q)=>a+(q.at!=null&&f(q.at)?1:0),0);
  $('#plSys').innerHTML=PLC.s.map((s,k)=>`<button type="button" data-pls="${k}" class="${S===k?'on':''}" aria-pressed="${S===k}">${s[1]} ${fmt(n(a=>pSysOf(a)===k))}</button>`).join('');
  const B=PLC.b.map((b,k)=>[b[1]===S?k:null,b[0]]).filter(x=>x[0]!=null&&PLC.p.some(p=>p[1]===x[0])).concat([[-1-S,'In Space']]), cur=B.find(x=>x[0]===PL.at), bt=x=>`<button type="button" data-plb="${x[0]}" class="${x===cur?'on':''}" aria-pressed="${x===cur}">${esc(x[1])} ${fmt(n(a=>a===x[0]))}</button>`, rest=B.filter(x=>x!==cur);
  $('#plBody').innerHTML=B.length<3?B.map(bt).join(''):(cur?bt(cur):'')+`<select data-plbs aria-label="Body"><option value="">${rest.length} More</option>${rest.map(x=>`<option value="${x[0]}">${esc(x[1])} ${fmt(n(a=>a===x[0]))}</option>`).join('')}</select>`;
  const D=spotAll(), nk=k=>D.filter(q=>q.k===k).length, mx=Math.max(1,nk('d')), lv=v=>D.filter(q=>q.k==='d'&&q.lv===v).length, lm=Math.max(1,...SPOT_LV.map(v=>lv(v[0]))), row=(a,ic,t,v,m,on)=>`<button type="button" class="s-row s-typ ${v?'':'s-no'}" ${a} aria-pressed="${on}">${ic}<span class="s-cutoff">${t}</span>${scaleBar(v,m)}<span class="s-r s-n">${fmt(v)}</span></button>`;
  $('#plTyp').innerHTML=['d','s','h'].map(k=>row(`data-spk="${k}"`,spotSvg(k),SPOT_K[k][1],nk(k),mx,PY.k===k&&!PY.lv)).join('')+`<div class="s-typh">Deaths by How Exact</div>`+SPOT_LV.map(([v,w])=>row(`data-spv="${v}"`,'<span></span>',w,lv(v),lm,PY.lv===v)).join('');
  $('#plLeg').classList.remove('s-many'); $('#plLeg').innerHTML=['d','s','h'].map(k=>`<span>${spotSvg(k)}${SPOT_K[k][0]}</span>`).join('');
  const L=spotShown(), what=SPOT_K[PY.k][1], lv1=PY.lv?`, ${lvWord(PY.lv)}`:'', t=PL.q.trim()?'Found':(all?PY.k==='h'?what:PY.lv?what:`All ${what}`:`${what} ${PL.at>=0?`on ${PLC.b[PL.at][0]}`:'in Space'}`)+lv1;
  $('#plLt').textContent=t; $('#plLt').title=t; $('#plLu').textContent=fmt(L.length); $('#plSel').innerHTML='';
  const now=new Date().getFullYear(), more=L.length-PY.max, none=!PY.d?'Loading':PL.q.trim()?'Nothing Found':PY.k==='h'?'No Ship Left Behind':`No ${what}${all?'':' Here'}`;
  $('#plList').innerHTML=L.slice(0,PY.max).map(q=>{ const d=spotDate(q.t); return `<button type="button" class="s-row s-spot ${q.id===PY.id?'s-sel':''}" data-spot="${attrEsc(q.id)}">${spotSvg(q.k)}<span style="min-width:0"><b class="s-cutoff">${esc(plainName(q.n))}</b><small class="s-cutoff">${d[0]}${d[1]===now?'':`, ${d[1]}`}, ${d[2]}${q.ship?`, ${esc(q.ship)}`:''}</small></span><span>${q.k==='d'?lvWord(q.lv):esc(spotWhere(q))}</span></button>`; }).join('')+(more>0?`<button type="button" class="s-btn s-moreb" data-spmore>${fmt(more)} More</button>`:'')||`<div class="s-empty">${none}</div>`;
  const first=D.filter(q=>q.k==='d').pop(); $('#plHead').textContent=first?`${plural(nk('d'),'Death')} Since ${['January','February','March','April','May','June','July','August','September','October','November','December'][new Date(first.t*1000).getMonth()]} ${new Date(first.t*1000).getFullYear()}`:''; plResetBtn();
}
const plainName=n=>String(n||'').replace(/\s+(?=\w*\d)(?=\w*[A-Z])[A-Z0-9]{5,6}\b/,'').trim();
function spotNear(q){ if(!q.x) return null; let b=null; PLC.p.forEach((p,j)=>{ if(p[1]!==q.at||!p[8]) return; const d=posKm(q.x,q.at>=0?PLC.b[q.at]:null,pXyz(j),pBody(j)); if(!b||d<b[1]) b=[j,d]; }); return b; }
function yoursDetail(){
  const q=spotNow(), box=$('#plDet'); if(!q){ box.innerHTML=''; return; }
  const near=spotNear(q), pi=q.pi??(near&&near[0]), d=spotDate(q.t), own=q.lv==='place', b=q.at>=0?PLC.b[q.at]:null, ll=q.x&&b?llOf(q.x):null, same=q.k==='d'?spotAll().filter(s=>spotSame(s,q)).length:0, on=PY.d.sent&&(PY.d.sent===q.id||q.x&&spotAll().some(s=>s.id===PY.d.sent&&spotSame(s,q)));
  const how=q.lv==='region'?`Region, ${fmt(q.r*2)} km Wide`:q.lv==='exact'&&q.err!=null?`Exact, \u00b1${q.err<1?`${Math.max(1,Math.round(q.err*1000))} m`:`${q.err.toFixed(1)} km`}`:lvWord(q.lv);
  const F=[['When',`${d[0]}, ${d[1]}, ${d[2]}`],['Where',q.at==null?'<span class="s-m">Unknown</span>':esc(b?`${b[0]}, ${PLC.s[b[1]][1]}`:`In Space, ${PLC.s[-1-q.at][1]}`)],['How Exact',how],q.ago!=null&&['Inventory Opened',`${inTime(q.ago)} Before`],q.ship&&['Ship',esc(q.ship)],q.by&&['Killed By',esc(q.by)],q.gear&&['Gear Lost',plural(q.gear,'Item')],ll&&['Latitude',deg(ll[0],'N','S')],ll&&['Longitude',deg(ll[1],'E','W')],
    near&&!own&&['Nearest Place',`<span title="${attrEsc(pFull(near[0]))}" style="color:inherit">${esc(plcP(near[0])[0])}</span>`],near&&!own&&['Distance to It',kmText(near[1],1)],same>1&&['Deaths Here',fmt(same)],q.patch&&['Patch',esc(q.patch)]].filter(Boolean);
  const n=plainName(q.n), form=PY.form===q.id;
  box.innerHTML=`<div class="s-slot">${pi!=null?pPic(pi,{now:1,s:plcP(pi)[PR.PIC]===3?960:480}):picHtml('place','',{sil:q.at>=0?'body':'unknown'})}<div class="none"><b>${q.x?esc(pi!=null?pType(pi)[0]:''):'No Position'}</b><small>${q.x?'No Picture Yet':''}</small></div></div><div class="cap">${pi==null?'':own?PIC_CAP[plcP(pi)[PR.PIC]]||'Photo of This Place':`${esc(plcP(pi)[0])}, Nearest Place`}</div>
    <div class="in"><b class="nm s-cutoff ${n.length>22?'s-long':''}" title="${attrEsc(n)}">${esc(n)}</b><span class="s-m">${SPOT_K[q.k][0]}</span><div class="s-facts">${F.map(([a,c])=>`<div><span>${a}</span><b style="min-width:0">${c}</b></div>`).join('')}</div><div class="go">${form?`<form data-spform style="display:grid;gap:.5rem"><input class="s-inp" id="spName" maxlength="40" aria-label="Name" autocomplete="off" value="${attrEsc(q.n)}"><div class="two"><button class="s-btn p" style="height:auto">Save</button><button type="button" class="s-btn" data-spno>Cancel</button></div></form>`
    :(q.x?`<button type="button" class="s-btn p" data-spr="${on?0:1}">${on?'Take Off Kestrel':'Set as Route on Kestrel'}</button>`:'')+(q.k==='s'?`<div class="two"><button type="button" class="s-btn" data-spn>Rename</button><button type="button" class="s-btn" data-spx>${PY.sure?'Confirm Remove':'Remove'}</button></div>`:'')}<div class="er" id="plEr" role="alert">${esc(PY.err)}</div></div></div>`;
  if(form) $('#spName').focus();
}
function yoursPick(id){ const was=PL.at; Object.assign(PY,{id,form:null,sure:false,err:''}); const q=spotNow(); if(!q) return; yoursMap(q,false); if(was!==PL.at) yoursList(); $$1('#plList [data-spot]').forEach(b=>b.classList.toggle('s-sel',b.dataset.spot===id)); yoursDetail(); placesAround(); }
function yoursBody(b){ PY.all=false; PL.at=b; const q=spotShown(); PY.id=(q.find(x=>x.x)||q[0]||{}).id??null; PL.at=null; placesShow(b,null,true); yoursMap(spotNow(),true); yoursList(); yoursDetail(); placesAround(); }
document.addEventListener('click',e=>{
  if(section!=='places'||!PLC) return; const t=k=>e.target.closest(`[data-${k}]`), act=b=>spotLoad(b).then(r=>{ PY.err=r; yoursDetail(); }); let b;
  if(b=t('plm')){ const v=b.dataset.plm; if(v===(PL.mine?'mine':PL.by)) return; if(v!=='mine') PL.by=v; PL.grp.clear(); yoursSet(v==='mine'); return; }
  if(!PL.mine) return;
  if(b=t('spot')) yoursPick(b.dataset.spot);
  else if(b=t('spk')){ Object.assign(PY,{k:b.dataset.spk,lv:null,all:true,id:null,max:200,form:null}); yoursDraw(); }
  else if(b=t('spv')){ const v=b.dataset.spv; Object.assign(PY,{k:'d',lv:PY.lv===v?null:v,all:true,id:null,max:200,form:null}); yoursDraw(); }
  else if(t('spmore')){ PY.max+=400; const y=$('#plList').scrollTop; yoursList(); $('#plList').scrollTop=y; }
  else if(b=t('spr')) act(b.dataset.spr==='1'?{do:'route',id:PY.id}:{do:'route_off'});
  else if(t('spn')){ PY.form=PY.id; PY.err=''; yoursDetail(); } else if(t('spno')){ PY.form=null; PY.err=''; yoursDetail(); }
  else if(t('spx')){ if(!PY.sure){ PY.sure=true; yoursDetail(); } else { PY.sure=false; act({do:'remove',id:PY.id}); } }
});
document.addEventListener('submit',e=>{ if(!e.target.matches('[data-spform]')) return; e.preventDefault(); const name=$('#spName').value; spotLoad({do:'rename',id:PY.id,name}).then(r=>{ PY.err=r; if(!r) PY.form=null; yoursDetail(); if(r) $('#spName').value=name; }); });
"""
