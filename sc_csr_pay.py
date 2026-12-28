"""The Paid view of the Missions page, and what a contract paid next to its rep. Styling and script, the numbers come
from sc_pay.view() (v.pay of a period) and the account's csr.pay {contract name: [aUEC per run, per hour or null, runs]}."""

PAY_CSS = r"""
/* ==== paid contracts ==== */
.pay-r{display:grid;grid-template-columns:2rem minmax(0,1fr) 4rem 2.6rem 7.4rem 3.9rem 5rem 2.4rem;gap:.6rem;align-items:center;min-height:2.62rem}.pay-r .s-coin{width:1.9rem}.pay-r small,.pay-l small{display:block;color:var(--lb);font-size:.82rem;line-height:1.2}
.pay-r.h{min-height:1.8rem;color:var(--lb);font-size:.86rem;box-shadow:none!important;border:0!important;position:sticky;top:0;z-index:1;background:var(--panel)}.pay-r.few{color:var(--lb)}.pay-r.few .s-scale,.pay-r.few .s-coin{opacity:.5}.pay-r b,.pay-l b{font-weight:var(--w-strong)}.pay-r.few b{font-weight:inherit}
.pay-l{grid-template-columns:minmax(0,1fr) auto;gap:.8rem;min-height:2.72rem}.pay-j{position:relative;padding-left:.8rem}.pay-j::before{content:"";position:absolute;left:0;top:.4rem;bottom:.4rem;width:3px;border-radius:2px;background:var(--g3)}
.pay-best{border-left:1px solid var(--rule);box-shadow:inset 1px 0 0 var(--hi2);padding-left:1.4rem;min-width:0}.pay-best b{display:block;font-size:1.4rem;line-height:1.35;font-weight:var(--w-strong)}
.s-need.paid{grid-template-columns:2.4rem 11rem minmax(7rem,.8fr) 9rem 4rem minmax(0,1.4fr) 5rem 8rem}
@media(max-width:900px){.pay-r{grid-template-columns:minmax(0,1fr) 5.9rem 4.4rem;gap:.4rem}.pay-r small{font-size:.76rem;white-space:nowrap}.pay-r>:nth-child(7){grid-column:3}.pay-r>:nth-child(1),.pay-r>:nth-child(3),.pay-r>:nth-child(4),.pay-r>:nth-child(6),.pay-r>:nth-child(8){display:none}.pay-lead{flex-wrap:wrap;gap:1rem!important}.s-need.paid{grid-template-columns:2.4rem minmax(0,1fr) 4rem}}
"""

PAY_JS = r"""
// ==== paid contracts ====
const payDay=t=>`${dayShort(t.slice(0,10))}, ${t.slice(11,16)}`;
// [aUEC per run, per hour, runs] of a row of the mission list, null when you were never paid for it
const payOf=i=>((A().csr||{}).pay||{})[String(mrow(i)[MR.TITLE]||'').toLowerCase()]||null;
const payAny=()=>Object.keys((A().csr||{}).pay||{}).length>0;
const payRep=k=>{ if(k.i==null) return 0; const m=mrow(k.i); return Math.max(gainOf(k.i,k.g)[1],...(m[MR.GAINS]||[]).map(g=>g[1])); };
function payRow(k,top){
  const f=k.i==null?'':gainOf(k.i,k.g)[2]||k.g, who=f||p2Giver(k.n), r=payRep(k);
  return `<div class="s-row pay-r ${k.ok?'':'few'}">${who?coinHtml(who):P2_NOCOIN}<div style="min-width:0"><b class="s-cutoff" style="display:block" title="${attrEsc(k.n)}">${esc(k.n)}</b><small class="s-cutoff">${esc(k.g||who||'')}</small></div>${scaleBar(k.pay,top)}<span class="s-r s-n">${fmt(k.c)}</span><div class="s-r s-n"><b>${fmt(k.pay)}</b>${k.lo!==k.hi?`<small>${fmt(k.lo)} to ${fmt(k.hi)}</small>`:''}</div><span class="s-r s-n">${k.min?`${fmt(k.min)} min`:'\u2013'}</span><b class="s-r s-n">${k.ph?fmt(k.ph):'\u2013'}</b><span class="s-r s-n">${r?fmt(r):'\u2013'}</span></div>`;
}
const payLine=(n,sub,v,s,j)=>`<div class="s-row pay-l ${j?'pay-j':''}"><div style="min-width:0"><b class="s-cutoff" style="display:block" title="${attrEsc(n)}">${esc(n)}</b><small class="s-cutoff">${sub}</small></div><div class="s-r s-n">${v?`<b style="font-size:1.05rem">${v}</b>`:''}${s?`<small>${s}</small>`:''}</div></div>`;
const payBoth=r=>r.n.map((n,i)=>payLine(n,`${payDay(r.at)}${r.min?`, ${plural(r.min,'min').replace(/mins$/,'min')} Together`:''}`,i===r.n.length-1?fmt(r.pay):'',i===r.n.length-1?'One Sum':'',1)).join('');
function payPage(v){
  const p=v.pay; if(!p) return `<div class="s-plate" style="flex:1;display:flex">${tlmOn(v)?p2Empty('No Paid Contract in This Period','flex:1'):p2TlmOff('Record Telemetry to See What Contracts Paid').replace('style="','style="flex:1;')}</div>`;
  const K=p.kinds, ok=K.filter(k=>k.ok), top=Math.max(1,...K.map(k=>k.pay)), most=(f,L=ok)=>L.slice().sort((a,b)=>f(b)-f(a))[0], rh=k=>k.min?payRep(k)*60/k.min:0;
  const a=most(k=>k.ph), b=most(k=>k.pay), c=most(rh), best=(t,k,x)=>k&&x?`<div class="pay-best"><span class="s-m s-cutoff" style="font-size:.88rem;display:block">${t}</span><b>${fmt(x)}</b><span class="s-cutoff" style="display:block">${esc(k.n)}</span></div>`:'';
  const lead=`<div class="s-plate p2-lead pay-lead" style="display:flex;gap:2.6rem;align-items:center">${p2Kp([[p.ph,'aUEC per Hour in Contracts']],'big')}${best('Most aUEC per Hour',a,a&&a.ph)}${best('Most aUEC per Run',b,b&&b.pay)}${best('Most Rep per Hour',c,c&&Math.round(rh(c)))}</div>`;
  const list=secBox('Contracts',`${fmt(p.n)} Paid, ${p2Tlm}`,`<div class="s-scroll" style="min-height:0;flex:1"><div class="s-row pay-r h"><span></span><span>Name</span><span></span><span class="s-r">Runs</span><span class="s-r">aUEC per Run</span><span class="s-r">Time</span><span class="s-r">per Hour</span><span class="s-r">Rep</span></div>${K.map(k=>payRow(k,top)).join('')}</div>`,'flex:1;min-height:0');
  const last=secBox('Last Paid','aUEC, per Hour',p.last.map(r=>r.n.length>1?payBoth(r):payLine(r.n[0],`${payDay(r.at)}${r.min?`, ${r.min} min`:''}`,fmt(r.pay),r.ph?fmt(r.ph):'')).join(''),'flex:none');
  const both=p.both&&!p.last.some(r=>r.at===p.both.at)?secBox('Paid Together','',payBoth(p.both),'flex:none'):'';
  const t=p.trip, trip=t?secBox('Several at Once',`${payDay(t.rows[t.rows.length-1].at)}, ${t.min} min`,t.rows.map(r=>r.n.length>1?payBoth(r):payLine(r.n[0],r.at.slice(11,16),fmt(r.pay),'',1)).join('')+`<div class="s-row pay-l"><span>Together</span><div class="s-r s-n"><b style="font-size:1.05rem">${fmt(t.pay)}</b>${t.ph?`<small>${fmt(t.ph)} per Hour</small>`:''}</div></div>`,'flex:0 1 auto;overflow:hidden auto'):'';
  return `${lead}<div class="s-grid s-fill s-dn" style="grid-template-columns:minmax(0,1.68fr) minmax(0,1fr)"><div class="s-col">${list}</div><div class="s-col">${last}${both}${trip}</div></div>`;
}
"""
