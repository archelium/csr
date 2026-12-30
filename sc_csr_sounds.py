"""Settings > Sounds: styles, the panel and its script. The choice is kept by sc_sounds.py and is the same for every Kestrel, so the
page asks for it again every two seconds while the panel is in view."""
import json

import sc_sounds

SOUNDS_CSS = r"""
.sn .bx{font-size:.94rem}.sn-t{display:grid;grid-template-columns:minmax(0,1fr) auto;gap:.6rem 1rem;align-items:center}.sn-t small{color:var(--lb);font-size:.86rem;margin-left:.6rem}.sn-v{display:flex;align-items:center;gap:.8rem}.sn-v input{width:11rem;margin:0;accent-color:var(--accent-hi);cursor:pointer}.sn-v b{min-width:3rem;text-align:right;font-weight:var(--w-text);font-variant-numeric:tabular-nums}
.sn-o{display:flex;justify-self:end;border-radius:3px;box-shadow:inset 0 0 0 1px var(--l3);overflow:hidden}.sn-o button{height:1.9rem;padding:0 1.1rem;border:0;background:none;color:var(--lb);font:inherit;cursor:pointer}.sn-o button+button{box-shadow:-1px 0 0 var(--l3)}.sn-o [aria-checked=true]{background:var(--sel);color:var(--tx)}
.sn-g{display:grid;grid-template-columns:15rem minmax(0,1fr);grid-template-rows:repeat(7,3.15rem) 1fr;column-gap:.9rem}.sn-g::before{content:"";grid-area:1/1/9/2;border-radius:3px;background:var(--card);box-shadow:inset 0 0 0 1px var(--l1)}
.sn-r{grid-column:1;display:flex;align-items:center;gap:.6rem;margin:0 .35rem;padding-right:.6rem;border-radius:3px;z-index:1}.sn-r>button{flex:1;min-width:0;height:100%;padding:0 .6rem;border:0;background:none;color:var(--tx);font:inherit;text-align:left;line-height:1.25;cursor:pointer}.sn-r b{display:block;font-weight:var(--w-strong)}.sn-r small{color:var(--lb);font-size:.86rem}.sn-r.on{background:var(--sel)}.sn-r.on small{color:var(--tx)}
.sn-d{grid-area:1/2/9/3;min-width:0;padding:.3rem 1rem;border-radius:3px;background:var(--card);box-shadow:inset 0 0 0 1px var(--l1)}.sn-h{display:flex;justify-content:space-between;align-items:center;height:2.7rem;font-size:1.05rem}.sn-h small{color:var(--lb);font-size:.86rem}
.sn-s{display:grid;grid-template-columns:minmax(0,1fr) auto auto;gap:.9rem;align-items:center;min-height:2.95rem;border-top:1px solid var(--l1);line-height:1.2}.sn-s small{display:block;color:var(--lb);font-size:.86rem}.sn .sn-s .s-btn{min-width:4.3rem}.sn .s-btn[data-on]{box-shadow:inset 0 0 0 1px var(--accent-hi)}.sn .sw::before{content:"";position:absolute;inset:-.5rem -.4rem}
.sn.mute :is(.sn-t>:nth-child(n+3),.sn-r b,.sn-r small,.sn-r .sw,.sn-h,.sn-s>span,.sn-s .sw),.sn-d.mute :is(.sn-s>span,.sn-s .sw){opacity:.45}.sn.mute .sn-d.mute :is(.sn-s>span,.sn-s .sw){opacity:.45}.sn-e{min-height:1.3rem;color:var(--warn)}
@media(max-width:760px){.sn-g{display:block;padding:.2rem 0;border-radius:3px;background:var(--card);box-shadow:inset 0 0 0 1px var(--l1)}.sn-g::before{display:none}.sn-r{height:3.15rem}.sn-d{box-shadow:none;background:none;padding:.1rem .95rem .6rem}.sn-h{display:none}.sn-t small{display:block;margin:0}.sn-v input{width:7.5rem}.sn-o button{padding:0 .75rem}}
"""

SOUNDS_HTML = r"""<section class="set-p" id="set-sounds" role="tabpanel" aria-labelledby="setTab-sounds" hidden>
    <h3>Sounds</h3>
    <div class="dl sn" id="snBox">
      <div class="bx sn-t">
        <label for="snOn">All Sounds</label><input type="checkbox" class="sw" id="snOn">
        <label for="snVol">Volume</label><span class="sn-v"><input type="range" id="snVol" min="10" max="100" step="5"><b id="snVolN"></b></span>
        <span id="snOutL">Play On<small>While Kestrel is open</small></span><div class="sn-o" id="snOut" role="radiogroup" aria-labelledby="snOutL"><button type="button" role="radio" data-v="tab">Tablet</button><button type="button" role="radio" data-v="pc">PC</button><button type="button" role="radio" data-v="both">Both</button></div>
      </div>
      <div class="sn-g" id="snList"></div>
      <div class="sn-e" id="snErr" role="alert"></div>
    </div>
  </section>"""

SOUNDS_JS = r"""
// ---- Settings > Sounds. SN.d: what the PC has, SN.sel: the group whose sounds are shown, SN.play: the sound you listen to
const SN_G=__GROUPS__, SN={d:null,sel:null,play:null,pt:0,t:0,busy:0,html:''};
const snCount=([on,n,of])=>!on||!n?'Off':n<of?`${n} of ${of} On`:'All On';
function snDraw(){
  const d=SN.d, box=$('#snBox'); if(!d) return; const narrow=matchMedia('(max-width:760px)').matches, sel=SN.sel===null?(narrow?'':SN_G[0][0]):SN.sel||(narrow?'':SN_G[0][0]);
  box.classList.toggle('mute',!d.on); $('#snOn').checked=d.on; if(document.activeElement!==$('#snVol')||!SN.drag){ $('#snVol').value=d.vol; $('#snVolN').textContent=d.vol+' %'; }
  $('#snOut').querySelectorAll('button').forEach(b=>{ const on=b.dataset.v===d.out; b.setAttribute('aria-checked',on); b.tabIndex=on?0:-1; });
  const sw=(k,v,on,name)=>`<input type="checkbox" class="sw" data-${k}="${v}" aria-label="${attrEsc(name)}" ${on?'checked':''}>`;
  const h=SN_G.map(([g,name,L],i)=>{ const q=d.groups[g], on=q[0]&&q[1]>0, open=g===sel;
    return `<div class="sn-r ${open?'on':''}" ${narrow?'':`style="grid-row:${i+1}"`}><button type="button" data-sng="${g}" aria-expanded="${open}"><b>${esc(name)}</b><small>${snCount(q)}</small></button>${sw('sngs',g,on,name)}</div>`+
      (open?`<div class="sn-d ${on||!d.on?'':'mute'}"><div class="sn-h"><b>${esc(name)}</b><small>${snCount(q)}</small></div>${L.map(([k,n,w])=>{ const p=SN.play===k; return `<div class="sn-s"><span>${esc(n)}<small>${esc(w)}</small></span><button type="button" class="s-btn s" ${p?'data-on':''} data-snp="${k}" aria-label="${p?'Stop':'Play'}, ${attrEsc(n)}">${p?'Stop':'Play'}</button>${sw('sns',k,d.set[k],n)}</div>`; }).join('')}</div>`:''); }).join('');
  if(h===SN.html) return; const a=document.activeElement, l=$('#snList'), at=l.contains(a)?['sng','sngs','snp','sns'].filter(k=>k in a.dataset).map(k=>`[data-${k}="${a.dataset[k]}"]`)[0]:'';
  SN.html=h; l.innerHTML=h; const e=at&&l.querySelector(at); if(e) e.focus({preventScroll:true});
}
const snOpen=()=>!document.hidden&&!!$('#set-sounds').offsetParent, snErr=t=>{ $('#snErr').textContent=t||''; };
function snLoad(){ clearTimeout(SN.t); if(!SERVED) return; const n=SN.busy; fetch('/api/telemetry/sounds',{cache:'no-store'}).then(r=>r.json()).then(r=>{ if(r.ok&&!SN.busy&&n===SN.busy){ SN.d=r.sounds; snDraw(); } }).catch(()=>snErr('CSR is not running. Start it again.')).then(()=>{ clearTimeout(SN.t); if(snOpen()) SN.t=setTimeout(snLoad,2000); }); }
// the switch moves at once. What the PC says comes after, also when it could not be saved
function snSet(b,now){ if(!SN.busy) SN.was=JSON.stringify(SN.d); SN.busy++; snErr(''); if(now){ now(SN.d); snDraw(); }
  return tlmPost('/api/telemetry/sounds',b).catch(()=>({error:'CSR is not running. Start it again.'})).then(r=>{ SN.busy--; if(!r.ok){ snErr(r.error||'Not saved.'); SN.d=JSON.parse(SN.was); } if(r.ok&&!SN.busy) SN.d=r.sounds; if(!r.ok) snLoad(); SN.html=''; snDraw(); }); }
const snStop=()=>{ clearTimeout(SN.pt); if(SN.play){ SN.play=null; tlmPost('/api/telemetry/sound',{cue:'stop'}).catch(()=>{}); } };
function snPlay(k){ const was=SN.play; snStop(); if(was===k){ snDraw(); return; } SN.play=k; snErr(''); snDraw();
  const go=n=>tlmPost('/api/telemetry/sound',{cue:k,vol:SN.d.vol}).then(r=>{ if(SN.play!==k) return; if(r.status==='RATE_LIMITED'&&n<4){ setTimeout(()=>{ if(SN.play===k) go(n+1); },120); return; } if(!r.ok) throw 0; SN.pt=setTimeout(()=>{ SN.play=null; snDraw(); },(r.secs||1)*1000); }).catch(()=>{ if(SN.play===k) SN.play=null; snErr('No sound from this PC.'); snDraw(); }); go(0); }
$('#snList').addEventListener('click',e=>{ const g=e.target.closest('[data-sng]'), p=e.target.closest('[data-snp]'); if(p) snPlay(p.dataset.snp); else if(g){ SN.sel=matchMedia('(max-width:760px)').matches&&SN.sel===g.dataset.sng?'':g.dataset.sng; snDraw(); } });
$('#snList').addEventListener('change',e=>{ const {sngs:g,sns:k}=e.target.dataset, on=e.target.checked; if(g) snSet({group:g,on},d=>{ const q=d.groups[g]; q[0]=on; if(on&&!q[1]) q[1]=q[2]; }); else if(k) snSet({sound:k,on},d=>{ d.set[k]=on; for(const [i,,L] of SN_G) if(L.some(s=>s[0]===k)) d.groups[i][1]=L.filter(s=>d.set[s[0]]).length; }); });
$('#snOn').onchange=e=>snSet({on:e.target.checked},d=>{ d.on=e.target.checked; });
$('#snVol').oninput=e=>{ SN.drag=1; $('#snVolN').textContent=e.target.value+' %'; };
$('#snVol').onchange=e=>{ SN.drag=0; snSet({vol:+e.target.value},d=>{ d.vol=+e.target.value; }); };
$('#snOut').onclick=e=>{ const b=e.target.closest('button'); if(b) snSet({out:b.dataset.v},d=>{ d.out=b.dataset.v; }); };
$('#snOut').onkeydown=e=>{ const s={ArrowRight:1,ArrowDown:1,ArrowLeft:-1,ArrowUp:-1}[e.key]; if(!s) return; e.preventDefault(); const L=[...e.currentTarget.children], b=L[(L.findIndex(x=>x.tabIndex===0)+s+3)%3]; b.click(); b.focus(); };
document.addEventListener('visibilitychange',()=>{ if(snOpen()) snLoad(); });
matchMedia('(max-width:760px)').addEventListener('change',()=>{ if(snOpen()) snDraw(); });
"""


def script():
    return SOUNDS_JS.replace("__GROUPS__", json.dumps(sc_sounds.page()))
