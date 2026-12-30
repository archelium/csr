"""The edition of a ship a loadout is for: Standard, Wikelo, Executive Hangar. A loadout's `of` is the class of the edition, nothing
else is saved for it, so old loadouts and share codes stay as they are.

D.eds {standard class: [[class, label, where from]]} and D.edOf {class: standard class} come with /api/specs, {} without editions.
EDITIONS_MODEL_JS is plain, tested with node, and needs LOADOUTS_MODEL_JS (sc_csr_loadouts.py) beside it."""

EDITIONS_MODEL_JS = r"""
// the editions of a loadout's ship: [{c: class, n: label, from: where from, on: the loadout's own}], empty when there is only one
const loEditions=(D,L)=>L.kind!=='ship'?[]:((D.eds||{})[(D.edOf||{})[L.of]]||[]).map(([c,n,from])=>({c,n,from,on:c===L.of}));
// the loadout for edition c, always a new one. A pick stays where the new ship has that slot and it takes the part. One that is stock there
// or doesn't fit is dropped with everything below it. tags: the paints of edition c, null while unknown, then the look stays as it is
function loEdition(D,L,c,tags){
  const items={}, all=Object.keys(L.items||{}), gone=[], deep=id=>id.split('/').length, N={...L,of:c,items};
  if(!D.ships[c]) return {...L,items:{...L.items}};
  for(const n of [...new Set(all.map(deep))].sort((a,b)=>a-b)){         // from the outside in: a rack or module decides what is below it
    const at=new Map(loSlots(D,N).flatMap(s=>s.ids.map(id=>[id,s])));
    for(const id of all.filter(k=>deep(k)===n)){
      const v=L.items[id], s=at.get(id), x=v.c&&D.spec(v.c), fits=s&&!s.shut&&(s.opts?v.c?s.opts.includes(v.c):s.empty:!v.c||!!x&&(s.only?s.only.includes(v.c):loFits(s,x)));
      if(!fits||v.c===s.stock||gone.some(g=>id.startsWith(g))) gone.push(id+'/'); else items[id]={...v}; } }
  if(tags&&(L.look||{}).paint&&!tags.includes(L.look.paint)){ const {paint,...look}=L.look; N.look=look; }
  return N; }
// a loadout of an old variant as one of the ship it is now, with the module that made the variant. The file keeps the old one until you save
const loNowOf=(D,x)=>{ const w=(D.was||{})[String(x.of||'').toLowerCase()]; return w?{...x,of:w[0]}:x; };
function loNow(D,L){ const w=L.kind==='ship'&&(D.was||{})[String(L.of||'').toLowerCase()]; if(!w) return L;
  const N=loEdition(D,{...L,items:{...Object.fromEntries(Object.entries(w[1]).map(([s,c])=>[s,{c}])),...L.items}},w[0],null); return L.log?{...N,log:loNowOf(D,L.log)}:N; }
if(typeof module!=='undefined') Object.assign(module.exports,{loEditions,loEdition,loNow});
"""


def script():
    return EDITIONS_MODEL_JS
