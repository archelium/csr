"""Sound for Kestrel's critical warnings: which cue plays when, the sound button, playing on the tablet or the PC."""

SND_CSS = r"""
#k2sndpop{position:fixed;z-index:60;width:290px;padding:10px 12px;background:rgba(5,20,28,.97);border:1px solid #2b6b80;box-shadow:0 8px 24px rgba(0,0,0,.5)}
#k2sndpop .sh{font-size:10px;letter-spacing:.14em;color:var(--dim);margin:10px 0 5px}
#k2sndpop .sr{display:flex;gap:6px}
#k2sndpop button{flex:1;min-height:40px;font:inherit;font-size:12px;letter-spacing:.08em;background:#0a222c;border:1px solid #2b6b80;color:var(--c);cursor:pointer}
#k2sndpop button.on{background:#5bd1e6;border-color:#5bd1e6;color:#04121a;font-weight:700}
#k2sndpop .sv{align-items:center}#k2sndpop .sv button{flex:0 0 44px;font-size:20px}#k2sndpop .sv button:disabled{opacity:.35}#k2sndpop .sv b{width:3ch;text-align:right;font-size:15px;font-variant-numeric:tabular-nums;color:var(--hi)}#k2sndpop .vb{flex:1;display:flex;gap:3px;height:20px}#k2sndpop .vb i{flex:1;background:#0a222c;border:1px solid #1f4c5e}#k2sndpop .vb i.on{background:#5bd1e6;border-color:#5bd1e6}
#k2sndpop .sn{font-size:11px;line-height:15px;min-height:15px;margin-top:8px;color:#ffb347}
"""

SND_MODEL_JS = r"""
/* which warning sound to start now. S: {cue, at, crit}, i: {mode, pull, sink, gear, misl, warn, share, kind, arr, shields, ready, crit: [names]},
   t in seconds. Returns a cue, 'stop' or null. PULL UP repeats and cuts in, SINK RATE every 3.5 s. A missile lock has the words once,
   then quieter beats. A new critical alert says what it is, once, one after the other. crit keeps what was said until it is gone.
   The jump pulse repeats while the drive is ready and the button isn't pressed. */
const SND_LEN = {pull: 1.6, misl: 3.3, misl2: 3.3, sink: 3.5, gear: 1.2, crit: 2.1, shields: 2.5, ready: 3.2, arrive: 2.4, share: 4.5, party: 2.2, launch: 2.1, warn: 3.5, hgt: 1.1, order: 1.2, find: .9};
const SND_AGAIN_S = 10;     // a lock or the gear warning back within this is still the same one
function sndStep(S, i, t) {
  const seen = S.crit = S.crit || {}, all = i.mode === 'all', since = t - (S.at == null ? -99 : S.at), go = c => { S.cue = c; S.at = t; return c; };
  for (const k in seen) if (!i.crit.includes(k)) delete seen[k];
  if (i.misl) { if (t - (S.lock == null ? -99 : S.lock) > SND_AGAIN_S) S.said = false; S.lock = t; }
  const hgt = () => { S.hgt = i.hgt.at; return go(i.hgt.cue); }, high = i.hgt && S.hgt !== i.hgt.at;
  if (i.mode === 'off') { if (high) return hgt(); if (S.cue && !(/^h\d/.test(S.cue) && since < SND_LEN.hgt)) S.cue = null; return null; }
  if (i.pull) return S.cue !== 'pull' || since >= SND_LEN.pull ? go('pull') : null;
  if (S.cue === 'pull') { S.cue = null; S.at = null; return since < SND_LEN.pull ? 'stop' : null; }
  /* Master Warning: horn and words repeat until the page is tapped. warn: w_power, w_thrust or w_hull */
  if (all && i.warn) { if (i.warn === 'w_hull' && i.crit.includes('hull')) seen.hull = 1; return S.cue !== i.warn || since >= SND_LEN.warn ? go(i.warn) : null; }
  if (/^w_/.test(S.cue || '')) { S.cue = null; return 'stop'; }
  const next = all ? i.crit.find(k => !seen[k]) || (i.shields && S.shields !== i.shields ? 'shields' : null) : null;
  const say = () => { if (next === 'shields') { S.shields = i.shields; return go(next); } seen[next] = 1; return go('c_' + next); };
  const saying = /^c_/.test(S.cue || '') && since < SND_LEN.crit || S.cue === 'shields' && since < SND_LEN.shields;
  if (all && i.misl) {
    if (!S.said) { S.said = true; return go('misl'); }
    if (saying || /^misl/.test(S.cue || '') && since < SND_LEN.misl) return null;
    return next ? say() : go('misl2');
  }
  if (saying) return null;
  if (next) return say();
  if (i.sink) return S.cue !== 'sink' || since >= SND_LEN.sink ? go('sink') : null;
  if (S.cue === 'sink' && since < 1.5) return null;
  if (i.gear) { const again = t - (S.gear == null ? -99 : S.gear) > SND_AGAIN_S; S.gear = t; if (again) return go('gear'); }
  if (S.cue === 'gear' && since < SND_LEN.gear) return null;
  if (high) return hgt();
  if (/^h\d/.test(S.cue || '') && since < SND_LEN.hgt) return null;
  /* the squad: an order for you, or what somebody found. Once each */
  if (all && i.squad && S.squad !== i.squad.key) { S.squad = i.squad.key; return go(i.squad.cue); }
  if (/^(order|find)$/.test(S.cue || '') && since < SND_LEN[S.cue]) return null;
  /* a contract share or party prompt: once each with its own sound, not in a fight. Ends when it's answered */
  if (all && i.share && S.share !== i.share) { S.share = i.share; return go(i.kind || 'share'); }
  if (/^(share|party|launch)$/.test(S.cue || '') && since < SND_LEN[S.cue]) { if (i.share) return null; S.cue = null; return 'stop'; }
  if (all && i.arr && S.arr !== i.arr) { S.arr = i.arr; return go('arrive'); }
  if (S.cue === 'arrive' && since < SND_LEN.arrive) return null;
  if (all && i.ready) return S.cue !== 'ready' || since >= SND_LEN.ready ? go('ready') : null;
  if (S.cue === 'ready') { S.cue = null; return since < 1.9 ? 'stop' : null; }
  if (S.cue) S.cue = null;
  return null;
}
/* the height on landing, spoken once each while you sink with the gear out: {cue, at} for 0.8 s, else null. H: kept state,
   i: {on, h, vsi, gear, landed, fight}, h in m above the ground. Several marks passed at once (over an edge): only the last
   one, and only when it is still about right. A mark comes back once you are well above it again */
const SND_MARKS = [100, 50, 30, 20, 10];
function sndHeight(H, i, t) {
  const was = H.h; H.h = i.h;
  if (!i.on || i.h == null || !i.gear || i.landed || i.fight) { H.at = null; if (i.landed || i.h == null) H.said = null; return null; }
  if (H.said != null && i.h > H.said * 1.3 + 5) H.said = SND_MARKS.filter(m => m > i.h).pop() || null;
  if (was != null && i.vsi != null && i.vsi < -.3) {
    const m = SND_MARKS.filter(m => was > m && i.h <= m && (H.said == null || m < H.said)).pop();
    if (m) { H.said = m; if (i.h > m * .75) { H.cue = 'h' + m; H.at = t; } }
  }
  return H.at != null && t - H.at < .8 ? {cue: H.cue, at: H.at} : null;
}
/* when the shields collapsed in a fight, for 5 s. Said again once they were back at 20 %. v: shields in %, null without any or switched off */
function sndShields(A, v, fight, t) {
  if (v == null) A.up = false; else if (v >= 20) A.up = true;
  else if (v < 1 && A.up) { A.up = false; A.at = fight ? t : null; }
  return A.at != null && t - A.at < 5 ? A.at : null;
}
/* when a quantum jump ended at its target, for 5 s. Ending more than 1 % short is a drop out and stays silent. A: kept state, q: MODEL.flight.quantum */
function sndArr(A, q, t) {
  q = q || {};
  if (q.state === 'traveling') { if (!A.on) { A.on = true; A.d0 = A.left = null; } if (q.dist != null) { A.d0 = Math.max(A.d0 || 0, q.dist); A.left = q.dist; } A.at = null; }
  else if (A.on) { A.on = false; A.at = A.d0 && A.left <= A.d0 * .01 ? t : null; }
  return A.at != null && t - A.at < 5 ? A.at : null;
}
if (typeof module !== 'undefined') Object.assign(module.exports, {sndStep, sndArr, sndShields, sndHeight, SND_LEN});
"""

SND_JS = r"""
/* ---------- warning sounds ---------- */
const SND_CUES=['pull','sink','gear','misl','misl2','c_hull','c_o2','c_helm','shields','ready','arrive','share','party','launch','w_power','w_thrust','w_hull','h100','h50','h30','h20','h10','order','find'];
const SND={S:{},A:{},D:{},H:{},hgt:false,mode:'all',out:'dev',vol:100,ctx:null,buf:{},src:null,open:false,err:''};
try{const v=JSON.parse(localStorage.getItem('k7snd')||'{}');if(['all','ground','off'].includes(v.mode))SND.mode=v.mode;if(['dev','pc'].includes(v.out))SND.out=v.out;SND.hgt=v.hgt===true;if(v.vol>=10&&v.vol<=100)SND.vol=Math.round(v.vol/10)*10}catch(e){}
const sndSave=()=>{try{localStorage.setItem('k7snd',JSON.stringify({mode:SND.mode,out:SND.out,vol:SND.vol,hgt:SND.hgt}))}catch(e){}};
/* Safari only allows sound after a tap: every tap tries until the context runs */
const sndMute=()=>SND.mode==='off'&&!SND.hgt;
function sndWake(){if(sndMute()||SND.out!=='dev')return;const C=window.AudioContext||window.webkitAudioContext;if(!C)return;
 if(!SND.ctx){SND.ctx=new C();SND_CUES.forEach(sndLoad)}if(SND.ctx.state!=='running')SND.ctx.resume().then(sndBtn).catch(()=>{})}
function sndLoad(c){return fetch(api('/api/telemetry/sound?c='+c),{credentials:'same-origin'}).then(r=>r.ok?r.arrayBuffer():Promise.reject()).then(b=>new Promise((y,n)=>SND.ctx.decodeAudioData(b,y,n))).then(b=>{SND.buf[c]=b}).catch(()=>{setTimeout(()=>{if(!SND.buf[c])sndLoad(c)},5000)})}
const sndLocked=()=>SND.out==='dev'&&!sndMute()&&(!SND.ctx||SND.ctx.state!=='running');
function sndCut(){if(SND.src){try{SND.src.stop()}catch(e){}SND.src=null}}
function sndPlay(c){if(SND.out==='pc'){fetch(api('/api/telemetry/sound'),{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json'},body:JSON.stringify({cue:c,vol:SND.vol})}).then(r=>r.json()).catch(()=>({ok:false})).then(r=>{const e=r.ok||r.status==='RATE_LIMITED'?'':'NO SOUND FROM THE PC';if(e!==SND.err){SND.err=e;sndPop()}});return}
 sndCut();if(c==='stop'||!SND.ctx||SND.ctx.state!=='running'||!SND.buf[c])return;const s=SND.ctx.createBufferSource();s.buffer=SND.buf[c];const g=SND.g=SND.ctx.createGain();g.gain.value=(SND.vol/100)**2;s.connect(g);g.connect(SND.ctx.destination);s.start();SND.src=s}
function sndTick(){if(phone||document.hidden)return;const live=MODEL.live&&!offQuiet(),L=live&&K2.lv||{},air=seat==='pilot'||seat==='gunner',dn=typeof k2Down==='function'&&k2Down(),now=performance.now()/1000,arr=live?sndArr(SND.A,MODEL.flight.quantum,now):null,shd=live?sndShields(SND.D,air&&!NOSH()&&!holoNavOff()&&!k2GenOff()?k2Shield():null,!!combat,now):null,
  hgt=sndHeight(SND.H,{on:SND.hgt&&live&&seat==='pilot'&&VK()==='space',h:groundH(MODEL.flight.radarAlt),vsi:MODEL.flight.vsi,gear:STATE.gear===true,landed:MODEL.flight.landed===true,fight:!!combat},now),
  c=sndStep(SND.S,{mode:SND.mode,hgt,pull:live&&K2.lw==='pull',sink:live&&K2.lw==='sink',gear:live&&K2.lw==='gear',arr:seat==='pilot'?arr:null,squad:live?window.K7SQCUE:null,shields:air?shd:null,misl:live&&air&&!!MODEL.ann&&MODEL.ann.misl==='maj',ready:live&&seat==='pilot'&&!PEND.jump&&(MODEL.flight.quantum||{}).state!=='traveling'&&(qtReady(MODEL.flight.quantum,MODEL.flight.master)||{}).k==='ready',share:live?shareCue():null,kind:SHR.v&&SHR.v.kind!=='contract'?SHR.v.kind:'share',warn:waLoud()?'w_'+WA.S.on:null,crit:live&&!dn?['hull','helm','o2'].filter(k=>L[k]===2):[]},now);if(c)sndPlay(c)}
setInterval(sndTick,100);
['pointerup','touchend','keydown'].forEach(n=>document.addEventListener(n,sndWake,true));
function sndBtn(){const th=$('#threat');if(!th||phone)return;let b=$('#sndBtn');if(!b||b.parentNode!==th){if(b)b.remove();b=document.createElement('button');b.type='button';b.id='sndBtn';b.title='Sound';th.insertBefore(b,$('#bellBtn'));
  b.onclick=e=>{e.stopPropagation();SND.open=!SND.open;if(SND.open&&K2.net){K2.net=false;k2NetPop()}sndPop()}}
 const lk=sndLocked(),c='bell '+(sndMute()?'off':lk?'lock':''),h=`<svg viewBox="0 0 24 24"><path d="M4 9v6h4l5 4V5L8 9z"/>${sndMute()?'<path d="M16.5 9.5l5 5M21.5 9.5l-5 5"/>':`<path d="M16 9a4 4 0 0 1 0 6"/>${SND.mode==='all'?'<path d="M18.5 6.5a8 8 0 0 1 0 11"/>':''}`}</svg>`;
 if(b.className!==c)b.className=c;if(b.dataset.h!==h){b.dataset.h=h;b.innerHTML=h}}
function sndPop(){let p=$('#k2sndpop');sndBtn();if(!SND.open){if(p)p.remove();return}
 if(!p){document.body.insertAdjacentHTML('beforeend','<div id="k2sndpop" class="k2"></div>');p=$('#k2sndpop');p.addEventListener('click',e=>{e.stopPropagation();const b=e.target.closest('button');if(!b)return;
   if(b.dataset.m)SND.mode=b.dataset.m;if(b.dataset.h){SND.hgt=b.dataset.h==='1';SND.H={}}if(b.dataset.v){SND.vol=Math.max(10,Math.min(100,SND.vol+Number(b.dataset.v)));if(SND.g)SND.g.gain.value=(SND.vol/100)**2}if(b.dataset.o){sndPlay('stop');SND.out=b.dataset.o;SND.err=''}sndSave();sndWake();if(b.dataset.t)sndTest();sndPop()})}
 const b=$('#sndBtn');if(b){const r=b.getBoundingClientRect();p.style.top=(r.bottom+6)+'px';p.style.left=Math.max(8,Math.min(innerWidth-300,r.right-280))+'px'}
 const k=(a,v,l,on)=>`<button type="button" data-${a}="${v}" class="${on?'on':''}">${l}</button>`;
 p.innerHTML=`<span class="lb">SOUND</span><div class="sh">WARNINGS</div><div class="sr">${k('m','all','ALL',SND.mode==='all')}${k('m','ground','GROUND',SND.mode==='ground')}${k('m','off','OFF',SND.mode==='off')}</div>
  <div class="sh">HEIGHT ON LANDING</div><div class="sr">${k('h','1','ON',SND.hgt)}${k('h','0','OFF',!SND.hgt)}</div><div class="sh">PLAY ON</div><div class="sr">${k('o','dev','THIS DEVICE',SND.out==='dev')}${k('o','pc','PC',SND.out==='pc')}</div><div class="sh">VOLUME</div><div class="sr sv"><button type="button" data-v="-10" aria-label="Volume down"${SND.vol<=10?' disabled':''}>−</button><div class="vb">${Array.from({length:10},(_,i)=>`<i class="${i<SND.vol/10?'on':''}"></i>`).join('')}</div><b>${SND.vol}</b><button type="button" data-v="10" aria-label="Volume up"${SND.vol>=100?' disabled':''}>+</button></div><div class="sr" style="margin-top:10px">${k('t','1','TEST PULL UP',false)}</div><div class="sn">${esc(SND.err)}</div>`}
/* the first test may have to wait for the sound to load */
function sndTest(n){n=n||0;if(SND.out==='dev'&&(!SND.buf.pull||SND.ctx.state!=='running')&&n<40){setTimeout(()=>sndTest(n+1),150);return}if(SND.out==='dev'&&!SND.buf.pull){SND.err='SOUND NOT LOADED';sndPop();return}sndPlay('pull')}
document.addEventListener('click',e=>{if(SND.open&&!(e.target.closest&&e.target.closest('#sndBtn,#k2sndpop'))){SND.open=false;sndPop()}});
{const t0=threat;threat=function(){t0();sndBtn()}}
"""
