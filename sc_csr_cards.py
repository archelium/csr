"""The Catalog as large cards, beside the list, and the menu Sort By for both. The two show the same rows in the same order, itTable() in
sc_csr_items.py picks one.

Which of the two a kind of item opens with is kept in the browser. A card has the picture, name and maker, and under it the value the list
is sorted by, with its name. Sorted by name there is no value. Pictures load when they come near the view."""

CARDS_CSS = r"""
/* ==== catalog, cards ==== */
.it-sv{display:flex;flex-wrap:wrap;gap:.5rem 1.2rem;align-items:center}.it-sv:empty{display:none}.cd-s{display:flex;gap:.4rem;align-items:center;font-size:.94rem}.cd-s label{color:var(--lb);margin-right:.15rem;white-space:nowrap}.it-sv,.cd-s{min-width:0;max-width:100%}.cd-s .selwrap{min-width:0}.cd-s select{width:100%;text-overflow:ellipsis}.cd-s .s-btn{flex:none}.cd-s select{height:1.9rem;font-size:.94rem}.cd-s .s-btn{height:1.9rem;padding:0 .8rem}
.cd-w{display:inline-flex;border:1px solid var(--l1);border-radius:.25rem;overflow:hidden}.cd-w button{all:unset;box-sizing:border-box;cursor:pointer;display:flex;gap:.45rem;align-items:center;height:1.8rem;padding:0 .8rem;color:var(--lb);font-size:.94rem}.cd-w button:hover{color:var(--tx)}.cd-w .on{color:var(--tx);background:var(--selt);box-shadow:inset 0 -2px 0 var(--accent-hi)}.cd-w button:focus-visible{outline:2px solid var(--tx);outline-offset:-2px}.cd-w svg{width:.95rem;height:.95rem;fill:none;stroke:currentColor;stroke-width:1.8}
.it-w.cd{container-type:inline-size}.cd-g{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:.7rem;padding:.7rem}@container (min-width:120rem){.cd-g{grid-template-columns:repeat(4,minmax(0,1fr))}}@container (max-width:56rem){.cd-g{grid-template-columns:repeat(2,minmax(0,1fr))}}@container (max-width:26rem){.cd-g{grid-template-columns:minmax(0,1fr)}}
.cd-c{all:unset;box-sizing:border-box;cursor:pointer;position:relative;overflow:hidden;aspect-ratio:16/9.4;content-visibility:auto;border:1px solid var(--l1);background:radial-gradient(60% 70% at 50% 42%,var(--l2),transparent),var(--card)}.cd-c:hover{border-color:var(--l3)}.cd-c:focus-visible{border-color:var(--accent-hi)}
.cd-c .s-slot{position:absolute;inset:.5rem .5rem 2.4rem;width:auto;height:auto;background:none;border:0;box-shadow:none}.cd-c.v .s-slot{bottom:4.2rem}.cd-c .s-slot::before,.cd-c .s-slot::after{display:none}.cd-c .s-pic,.cd-c .s-pic>img{width:100%;height:100%;max-width:100%;max-height:100%;object-fit:contain}
.cd-t{position:absolute;left:0;right:0;bottom:0;padding:1.6rem .9rem .65rem;background:linear-gradient(transparent,var(--card) 1.7rem)}.cd-t>b,.cd-t>small{display:block}.cd-t>b{font-size:1.12rem;font-weight:var(--w-strong)}.cd-t b small,.cd-t>small{font-size:.88rem;font-weight:var(--w-text);color:var(--lb)}
.cd-v{display:flex;justify-content:space-between;align-items:baseline;gap:.8rem;margin-top:.4rem;padding-top:.35rem;border-top:1px solid var(--l2);font-size:.94rem}.cd-v b{font-size:1.12rem;font-weight:var(--w-strong);white-space:nowrap;font-variant-numeric:tabular-nums}
/* narrow: the kinds are one row to swipe, the list comes right below */
@media(max-width:1150px){.it-list .it-g{gap:.8rem}.it-list .it-k{display:flex;gap:.35rem;overflow-x:auto;overflow-y:hidden;padding:.35rem;scrollbar-width:thin}.it-list .it-k h2{display:none}.it-list .it-k button{flex:none;width:auto;gap:.5rem;padding:.4rem .8rem;border:1px solid var(--l1);border-radius:.25rem;white-space:nowrap}.it-list .it-k button.s-sel{border-color:var(--accent-hi)}}
@media(max-width:900px){.it-list .s-head .rt{flex-wrap:wrap;text-align:left}}
"""

CARDS_MODEL_JS = r"""
// "Boost, m/s" is the title and the unit
const cdHead=t=>{ const i=t.lastIndexOf(', '); return i<0?[t,'']:[t.slice(0,i),t.slice(i+2)]; };
const cdNone=v=>v==null||v===0||Number.isNaN(v);
// the full name of a value. The heads of the list are short, a card and the menu have room
const CD_NAME={SCM:'SCM Speed',Boost:'Boost Speed',Pitch:'Pitch Rate',Roll:'Roll Rate','Per Shot':'Damage per Shot',Shots:'Rate of Fire',Recharge:'Recharge Rate','Back After Break':'Back After a Break',Coldest:'Lowest Temperature',Hottest:'Highest Temperature',Radiation:'Radiation Protection',EM:'EM Signature',IR:'IR Signature',Sound:'Sound Factor',Recoil:'Recoil Factor',Zoom:'Magnification',Price:'Lowest Price'};
const cdName=(k,t)=>{ const n=cdHead(t)[0]; return n==='Power'?(k==='power'?'Power Made':'Power Use'):n==='Damage'&&k==='attachment'?'Damage Factor':n==='Speed'&&k==='quantum'?'Quantum Speed':n==='Cooldown'&&k==='quantum'?'Quantum Cooldown':CD_NAME[n]||n; };
// how a kind starts: weapons by their damage, everything else by name. Parts of one size by their main value, sizes aren't ranked against each other
const cdFirst=(k,oneSize)=>k==='weapon'||oneSize?0:-1;
if(typeof module!=='undefined') Object.assign(module.exports,{cdHead,cdNone,cdName,cdFirst});
"""

CARDS_JS = r"""
// ==== catalog, cards ====
const CD={on:null};
const cdAll=()=>{ if(!CD.on){ let o=null; try{ o=JSON.parse(localStorage.getItem('csr_cards')); }catch(e){} CD.on=o&&typeof o==='object'&&!Array.isArray(o)?o:{}; } return CD.on; };
const cdOn=k=>cdAll()[k||'all']===1, cdKey=()=>{ const b=$('#itT'), k=b&&b.dataset.kind; return k&&k!=='all'?k:null; };
// Sort By and the view, in the head of the page. C: the columns, w: the one it is sorted by, -1 the name
function cdTools(kind,C,w,up,n){ const box=$('#itS'); if(!box) return; const a=document.activeElement, had=a&&box.contains(a)?a.id||(a.dataset.cdv?'v'+a.dataset.cdv:''):''; const s=w<0?(up?'A to Z':'Z to A'):up?'Lowest First':'Highest First';
  box.innerHTML=!n?'':(C.length?`<span class="cd-s"><label for="cdBy">Sort By</label><span class="selwrap"><select id="cdBy">${[['Name'],...C].map(([t],i)=>`<option value="${i-1}" ${i-1===w?'selected':''}>${i?cdName(kind,t):t}</option>`).join('')}</select></span><button type="button" class="s-btn s" id="cdUp" aria-label="Order: ${s}">${s}</button></span>`:'')+cdSwitch(kind);
  const by=$('#cdBy'); if(by) by.onchange=()=>{ IT.sort=+by.value; IT.up=IT.sort<0||itLow(kind,(IT.cols[IT.sort]||[''])[0]); itTable(); }; const o=$('#cdUp'); if(o) o.onclick=()=>{ IT.sort=w; IT.up=!up; itTable(); };
  if(had){ const f=had[0]==='v'?box.querySelector(`[data-cdv="${had.slice(1)}"]`):$('#'+had); if(f) f.focus({preventScroll:true}); } }
const cdSwitch=k=>`<span class="cd-w" role="group" aria-label="View">${[['List','M4 6h16M4 12h16M4 18h16'],['Cards','M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z']].map(([t,d],i)=>`<button type="button" data-cdv="${i}" class="${cdOn(k)===!!i?'on':''}" aria-pressed="${cdOn(k)===!!i}" aria-label="${t}" title="${t}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="${d}"/></svg><span>${t}</span></button>`).join('')}</span>`;
// ships come in 480 and 1600, everything else in 480 and 960
const cdSize=(r,w)=>{ const ship=r.k==='ship'||r.k==='soon'; return !ship?960:w*(window.devicePixelRatio||1)>600?1600:480; };
const cdSub=(r,word)=>{ const f=itFacet(IT.d,r.c), own=['ship','weapon','tool','attachment','magazine','module'].includes(r.k)||r.x.k==='armor'; return (r.k==='soon'?[r.m,r.x.role,r.x.state]:own?[r.m,word,f.t||f.role]:[itSub(r),word]).filter((x,i,L)=>x&&L.indexOf(x)===i).join(', '); };
// o: {c: the column it is sorted by or null, kind, name(r): [class to open, row of the picture, name], word(r): its kind where several are mixed}
function cdHtml(R,o){ const c=o.c, [,u]=c?cdHead(c[0]):[], t=c?cdName(o.kind,c[0]):'', w=($('#itT').clientWidth||1400)/3;
  return `<div class="cd-g">${R.map(r=>{ const [cls,pic,name]=o.name(r), v=c?c[1](r.x,r):null, sub=cdSub(r,o.word(r));
    return `<button type="button" class="cd-c ${c?'v':''}" data-item="${attrEsc(cls)}"><span class="s-slot">${itPic(pic,{s:cdSize(pic,w)}).replace(' src="',' data-src="')}</span><span class="cd-t"><b class="s-cutoff" title="${attrEsc(r.n)}">${name}</b><small class="s-cutoff" title="${attrEsc(sub)}">${esc(sub)||'&nbsp;'}</small>${c?`<span class="cd-v"><span>${t}</span><b>${cdNone(v)?'<small>Not Known</small>':`${itNum(v)}${u?` <small>${u}</small>`:''}`}</b></span>`:''}</span></button>`; }).join('')}</div>`; }
// a picture is asked for when its card is less than half a page away. The browser's own lazy loading takes five pages at once
function cdNear(box){ if(CD.io) CD.io.disconnect(); const go=c=>{ const i=c.querySelector('img[data-src]'); if(i){ i.src=i.dataset.src; delete i.dataset.src; } }, L=box.querySelectorAll('.cd-c'); if(typeof IntersectionObserver==='undefined'){ L.forEach(go); return; }
  const own=box.scrollHeight>box.clientHeight+4&&getComputedStyle(box).overflowY!=='visible'; CD.io=new IntersectionObserver(E=>E.forEach(e=>{ if(e.isIntersecting){ CD.io.unobserve(e.target); go(e.target); } }),{root:own?box:null,rootMargin:'50% 0px'}); L.forEach(x=>CD.io.observe(x)); }
// the other view: what stood at the top stays there, the row you came back from stays marked
document.addEventListener('click',e=>{ const b=e.target.closest('[data-cdv]'); if(!b) return; const k=cdKey()||'all', on=b.dataset.cdv==='1'; if(cdOn(k)===on) return;
  const box=$('#itT'), top=Math.max(0,box.getBoundingClientRect().top), mark=typeof WH!=='undefined'&&WH.on&&WH.on.row?box.querySelector(WH.on.row):null, seen=x=>{ const r=x.getBoundingClientRect(); return r.bottom>top+30&&r.top<innerHeight; }, first=mark&&seen(mark)?mark:[...box.querySelectorAll('[data-item]')].find(seen), at=first&&{c:first.dataset.item,y:first.getBoundingClientRect().top}, was=mark&&mark.dataset.item, moved=box.scrollTop>4||scrollY>4||first===mark;
  cdAll()[k]=on?1:0; try{ localStorage.setItem('csr_cards',JSON.stringify(CD.on)); }catch(x){} itTable();
  const find=c=>c&&box.querySelector(`[data-item="${CSS.escape(c)}"]`), n=moved&&at&&find(at.c); if(n){ const d=n.getBoundingClientRect().top-at.y; if(box.scrollHeight>box.clientHeight+4) box.scrollTop+=d; else scrollBy(0,d); }
  const m=find(was); if(m) m.classList.add('wh-was'); const f=document.querySelector(`[data-cdv="${on?1:0}"]`); if(f) f.focus({preventScroll:true}); });
"""


def script():
    return CARDS_MODEL_JS + CARDS_JS
