"""The Catalog as large cards, beside the list. Both show the same rows in the same order, itTable() in sc_csr_items.py picks one.

Which of the two a kind of item opens with is kept in the browser. A card has the picture, name, maker and one value with a bar: the column
the list is sorted by, the kind's first one while it is sorted by name. Pictures load when they come near the view."""

CARDS_CSS = r"""
/* ==== catalog, cards ==== */
.cd-w{display:inline-flex;border:1px solid var(--l1);border-radius:.25rem;overflow:hidden}.cd-w button{all:unset;box-sizing:border-box;cursor:pointer;display:flex;gap:.4rem;align-items:center;height:1.55rem;padding:0 .6rem;color:var(--lb)}.cd-w button:hover{color:var(--tx)}.cd-w .on{color:var(--tx);background:var(--selt);box-shadow:inset 0 -2px 0 var(--accent-hi)}.cd-w button:focus-visible{outline:2px solid var(--tx);outline-offset:-2px}.cd-w svg{width:.9rem;height:.9rem;fill:none;stroke:currentColor;stroke-width:1.8}.fl-s .cd-w span{display:none}.fl-s .cd-w button{padding:0 .45rem}.fl-s .fl{column-gap:.75rem}.fl-s .fl-b{padding:0 .48rem}.fl-s .fl-e{gap:.6rem}
.it-w.cd{container-type:inline-size}.cd-h{position:sticky;top:0;z-index:2;display:flex;flex-wrap:wrap;background:var(--bg);border-bottom:1px solid var(--l3)}.cd-h button{all:unset;cursor:pointer;padding:.3rem .8rem;color:var(--lb);font-size:.86rem;white-space:nowrap}.cd-h button:hover,.cd-h .on button{color:var(--tx)}.cd-h .on{box-shadow:inset 0 -2px 0 var(--accent-hi)}.cd-h button:focus-visible{outline:1px solid var(--accent-hi);outline-offset:-1px}
.cd-g{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:.7rem;padding:.7rem}@container (min-width:120rem){.cd-g{grid-template-columns:repeat(4,minmax(0,1fr))}}@container (max-width:56rem){.cd-g{grid-template-columns:repeat(2,minmax(0,1fr))}}@container (max-width:26rem){.cd-g{grid-template-columns:minmax(0,1fr)}}
.cd-c{all:unset;box-sizing:border-box;cursor:pointer;position:relative;overflow:hidden;aspect-ratio:16/9.4;content-visibility:auto;border:1px solid var(--l1);background:radial-gradient(60% 70% at 50% 42%,var(--l2),transparent),var(--card)}.cd-c:hover{border-color:var(--l3)}.cd-c:focus-visible{border-color:var(--accent-hi)}
.cd-c .s-slot{position:absolute;inset:.5rem .5rem 2.6rem;width:auto;height:auto;background:none;border:0;box-shadow:none}.cd-c .s-slot::before,.cd-c .s-slot::after{display:none}.cd-c .s-pic,.cd-c .s-pic>img{width:100%;height:100%;max-width:100%;max-height:100%;object-fit:contain}
.cd-t{position:absolute;left:0;right:0;bottom:0;padding:2rem .9rem .7rem;background:linear-gradient(transparent,var(--card) 48%)}.cd-t>span{display:flex;justify-content:space-between;gap:.9rem;align-items:baseline}.cd-t>span>:last-child{flex:none}.cd-t b{font-size:1.12rem;font-weight:var(--w-strong);white-space:nowrap;font-variant-numeric:tabular-nums}.cd-t b small,.cd-t small{font-size:.86rem;font-weight:var(--w-text);color:var(--lb)}.cd-t u{display:block;height:.26rem;margin-top:.45rem;background:var(--track)}.cd-t u i{display:block;height:100%;background:var(--accent-hi)}
@media(max-width:1150px){.cd-h{position:static}}
"""

CARDS_MODEL_JS = r"""
// "Boost, m/s" is the title and the unit
const cdHead=t=>{ const i=t.lastIndexOf(', '); return i<0?[t,'']:[t.slice(0,i),t.slice(i+2)]; };
const cdNone=v=>v==null||v===0||Number.isNaN(v);
// how long the bar of a value is, 0 to 1. all: every value of the list. The longest one is the largest, among values below zero the lowest when low is better
function cdBar(v,all,low){ if(cdNone(v)) return 0; const L=all.filter(x=>!cdNone(x)), hi=Math.max(...L), lo=Math.min(...L); if(lo>=0) return hi?v/hi:0; if(low) return Math.max(0,v/lo); return hi===lo?1:(v-lo)/(hi-lo); }
// the column a card shows: the one the list is sorted by, by name the first one
const cdCol=(C,w)=>C[w<0?0:w]||null;
if(typeof module!=='undefined') Object.assign(module.exports,{cdHead,cdBar,cdCol,cdNone});
"""

CARDS_JS = r"""
// ==== catalog, cards ====
const CD={on:null};
const cdAll=()=>{ if(!CD.on){ let o=null; try{ o=JSON.parse(localStorage.getItem('csr_cards')); }catch(e){} CD.on=o&&typeof o==='object'&&!Array.isArray(o)?o:{}; } return CD.on; };
const cdOn=k=>cdAll()[k||'all']===1;
const cdSwitch=k=>`<span class="cd-w" role="group" aria-label="View">${[['List','M4 6h16M4 12h16M4 18h16'],['Cards','M4 4h7v7H4zM13 4h7v7h-7zM4 13h7v7H4zM13 13h7v7h-7z']].map(([t,d],i)=>`<button type="button" data-cdv="${i}" class="${cdOn(k)===!!i?'on':''}" aria-pressed="${cdOn(k)===!!i}" aria-label="${t}" title="${t}"><svg viewBox="0 0 24 24" aria-hidden="true"><path d="${d}"/></svg><span>${t}</span></button>`).join('')}</span>`;
// ships come in 480 and 1600, everything else in 480 and 960
const cdSize=(r,w)=>{ const ship=r.k==='ship'||r.k==='soon'; return !ship?960:w*(window.devicePixelRatio||1)>600?1600:480; };
const cdSub=(r,word)=>{ const f=itFacet(IT.d,r.c), own=['ship','weapon','tool','attachment','magazine','module'].includes(r.k)||r.x.k==='armor'; return (r.k==='soon'?[r.m,r.x.role,r.x.state]:own?[r.m,word,f.t||f.role]:[itSub(r),word]).filter((x,i,L)=>x&&L.indexOf(x)===i).join(', '); };
// o: {C columns, w the sorted one, up, name(r): [class to open, row of the picture, name], word(r): its kind where several are mixed, low}
function cdHtml(R,o){
  const c=cdCol(o.C,o.w), V=c?R.map(r=>c[1](r.x,r)):[], [t,u]=c?cdHead(c[0]):['',''], w=($('#itT').clientWidth||1400)/3, heads=[['Name'],...o.C];
  return `<div class="cd-h" role="group" aria-label="Sort">${heads.map(([n],i)=>`<span class="${i-1===o.w?'on':''}" data-cds="${i-1===o.w?(o.up?'ascending':'descending'):''}"><button type="button" data-itc="${i-1}" aria-pressed="${i-1===o.w}">${cdHead(n)[0]}</button></span>`).join('')}</div><div class="cd-g">${R.map((r,i)=>{ const [cls,pic,name]=o.name(r), v=V[i], sub=cdSub(r,o.word(r));
    return `<button type="button" class="cd-c" data-item="${attrEsc(cls)}"><span class="s-slot">${itPic(pic,{s:cdSize(pic,w)}).replace(' src="',' data-src="')}</span><span class="cd-t"><span><b class="s-cutoff" title="${attrEsc(r.n)}">${name}</b><b>${!c?'':cdNone(v)?'<small>\u2013</small>':`${itNum(v)}${u?` <small>${u}</small>`:''}`}</b></span><span><small class="s-cutoff" title="${attrEsc(sub)}">${esc(sub)||'&nbsp;'}</small><small>${t}</small></span>${c?`<u><i style="width:${(100*cdBar(v,V,o.low)).toFixed(1)}%"></i></u>`:''}</span></button>`; }).join('')}</div>`; }
// a picture is asked for when its card is less than half a page away. The browser's own lazy loading takes five pages at once
function cdNear(box){ if(CD.io) CD.io.disconnect(); const go=c=>{ const i=c.querySelector('img[data-src]'); if(i){ i.src=i.dataset.src; delete i.dataset.src; } }, L=box.querySelectorAll('.cd-c'); if(typeof IntersectionObserver==='undefined'){ L.forEach(go); return; }
  const own=box.scrollHeight>box.clientHeight+4&&getComputedStyle(box).overflowY!=='visible'; CD.io=new IntersectionObserver(E=>E.forEach(e=>{ if(e.isIntersecting){ CD.io.unobserve(e.target); go(e.target); } }),{root:own?box:null,rootMargin:'50% 0px'}); L.forEach(x=>CD.io.observe(x)); }
// the other view: what stood at the top stays there, the row you came back from stays marked
document.addEventListener('click',e=>{ const b=e.target.closest('[data-cdv]'); if(!b) return; const k=$('#itT').dataset.kind||'all', on=b.dataset.cdv==='1'; if(cdOn(k)===on) return;
  const box=$('#itT'), top=Math.max(0,box.getBoundingClientRect().top), mark=typeof WH!=='undefined'&&WH.on&&WH.on.row?box.querySelector(WH.on.row):null, seen=x=>{ const r=x.getBoundingClientRect(); return r.bottom>top+30&&r.top<innerHeight; }, first=mark&&seen(mark)?mark:[...box.querySelectorAll('[data-item]')].find(seen), at=first&&{c:first.dataset.item,y:first.getBoundingClientRect().top}, was=mark&&mark.dataset.item, moved=box.scrollTop>4||scrollY>4||first===mark;
  cdAll()[k]=on?1:0; try{ localStorage.setItem('csr_cards',JSON.stringify(CD.on)); }catch(x){} itTable();
  const find=c=>c&&box.querySelector(`[data-item="${CSS.escape(c)}"]`), n=moved&&at&&find(at.c); if(n){ const d=n.getBoundingClientRect().top-at.y; if(box.scrollHeight>box.clientHeight+4) box.scrollTop+=d; else scrollBy(0,d); }
  const m=find(was); if(m) m.classList.add('wh-was'); const f=document.querySelector(`[data-cdv="${on?1:0}"]`); if(f) f.focus({preventScroll:true}); });
"""


def script():
    return CARDS_MODEL_JS + CARDS_JS
