"""Kestrel's card for a contract that just paid. It takes the pinned contract's place on MAIN for 30 s, the numbers come
from sc_pay.Live with every answer of the live view."""

PAID_CSS = r"""
#pin .pay{display:flex;align-items:baseline;gap:7px;margin-top:3px;white-space:nowrap}#pin .pay b{font-size:30px;line-height:36px;font-variant-numeric:tabular-nums;color:var(--tx)}#pin .pay span{font-size:13px;font-weight:600;color:var(--lb);margin-right:14px}
"""

PAID_JS = r"""
/* ---------- a contract that just paid ---------- */
function paid3(ic,fmt,esc){const p=MODEL.live&&MODEL.paid;if(!p)return'';const n=p.names.length,m=p.min==null?'':p.min<60?p.min+' min':Math.floor(p.min/60)+' h '+p.min%60+' min';
 return`<h3><em>${ic('i-contract')}${n>1?n+' CONTRACTS PAID':'CONTRACT PAID'}</em>${m?`<span>${ic('x-clock')}${m}</span>`:''}</h3><div class="ti">${esc(p.names.join(', '))}</div><div class="pay"><b>${fmt(p.pay)}</b><span>aUEC</span>${p.rep?`<b>+${fmt(p.rep)}</b><span>REP</span>`:''}</div>`}
"""
