"""Sound for Kestrel's critical warnings: which cue plays when, the sound button, playing on the tablet or the PC."""
import json

import sc_sounds

SND_CSS = r"""
#k2sndpop{position:fixed;z-index:60;box-sizing:border-box;width:338px;max-height:calc(100vh - 66px);overflow:auto;padding:10px;background:#14181cfa;border-radius:8px;box-shadow:0 0 0 1px #000,inset 0 1px 0 #ffffff24,0 14px 40px #000}
#k2sndpop button{box-sizing:border-box;width:100%;height:46px;margin:0;padding:0 12px;border:0;border-radius:5px;font:600 15px var(--ff,"Bahnschrift","Segoe UI",sans-serif);letter-spacing:.05em;color:#f6f8fa;background:var(--cap);box-shadow:var(--caps);cursor:pointer}
#k2sndpop .ma{height:54px;margin-bottom:12px;display:flex;align-items:center;justify-content:center;gap:10px;font-size:17px;font-weight:700}#k2sndpop .ma svg{width:20px;height:20px;fill:none;stroke:currentColor;stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round}#k2sndpop .ma.un{color:#ffb347!important}
#k2sndpop .gp{display:grid;gap:7px}#k2sndpop .gp button{display:grid;grid-template-columns:1fr auto 22px;gap:10px;align-items:center;text-align:left}#k2sndpop .gp small{font-size:13px}#k2sndpop .gp i{height:6px;border-radius:2px;background:#050607;box-shadow:inset 0 0 0 1px #3a424b}#k2sndpop .gp .lit i{background:#fff;box-shadow:0 0 8px #ffffff90}#k2sndpop .gp button:not(.lit){color:#98a3ae!important}
#k2sndpop .sr{display:grid;grid-template-columns:62px 1fr 62px;gap:7px;align-items:center;margin-top:9px}#k2sndpop .sr.o{grid-template-columns:repeat(3,1fr)}#k2sndpop .sr button{text-align:center;font-size:14px}#k2sndpop .sv button{font-size:22px}#k2sndpop .sv button:disabled{color:#5b656f}#k2sndpop .sv span{text-align:center;font-size:13px;letter-spacing:.06em;color:#98a3ae}#k2sndpop .sv b{margin-left:10px;font-size:24px;color:#fff;font-variant-numeric:tabular-nums}#k2sndpop .o button:not(.on){color:#98a3ae}#k2sndpop .o .on{background:linear-gradient(#f3f6f9,#c4ced8);color:#0b0d10}
#k2sndpop.mu :is(.gp,.sr){opacity:.5}#k2sndpop .sn{font-size:14px;line-height:1.3;margin:9px 2px 0;color:#ffb347}#k2sndpop .sn:empty{display:none}
#app .threat #sndBtn:is(.off,.lock){color:#ffb347!important}
@media(max-height:640px){#k2sndpop .ma{margin-bottom:8px}#k2sndpop .gp{gap:5px}#k2sndpop .gp button{height:44px}}
#app .threat #sndBtn.fl::after{content:"";position:absolute;right:4px;top:4px;width:9px;height:9px;border-radius:50%;background:#ffb347;box-shadow:0 0 0 2px #1b2025}
"""

SND_MODEL_JS = r"""
/* which warning sound to start now. S: {cue, at, crit}, i: {mode, pull, sink, gear, misl, warn, share, kind, arr, shields, ready, crit: [names]},
   t in seconds. Returns a cue, 'stop' or null. PULL UP repeats and cuts in, SINK RATE every 3.5 s. A missile lock has the words once,
   then quieter beats. A new critical alert says what it is, once, one after the other. crit keeps what was said until it is gone.
   The jump pulse repeats while the drive is ready and the button isn't pressed. */
const SND_LEN = {pull: 1.6, misl: 3.3, misl2: 3.3, sink: 3.5, gear: 1.2, crit: 2.1, shields: 2.5, ready: 3.2, arrive: 2.4, share: 4.5, party: 2.2, launch: 2.1, warn: 3.5, hgt: 1.1, order: 1.2, find: .9, joined: 1.7, rk_read: .9, rk_scroll: 1.6, rk_all: 1.7};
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
  /* somebody new in the party, and what the rank reader wants to say */
  if (all && i.joined && S.joined !== i.joined) { S.joined = i.joined; return go('joined'); }
  if (all && i.tone && S.tone !== i.tone.key) { S.tone = i.tone.key; return go(i.tone.cue); }
  if (/^(order|find|joined|rk_)/.test(S.cue || '') && since < SND_LEN[S.cue]) return null;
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
const SND_CUES=['pull','sink','gear','misl','misl2','c_hull','c_o2','c_helm','shields','ready','arrive','share','party','launch','w_power','w_thrust','w_hull','h100','h50','h30','h20','h10','order','find','joined','rk_read','rk_scroll','rk_all'];
const SND_NAMES=__GROUPS__;
/* on, vol, out, groups and off come from the PC (sc_sounds.py) and are the same for every Kestrel */
const SND={S:{},A:{},D:{},H:{},on:true,out:'tab',vol:100,groups:{},off:new Set(),id:Math.random().toString(36).slice(2),busy:0,ctx:null,buf:{},src:null,open:false,err:''};
/* what this browser had before the choice moved to the PC. Until that is told it stays as silent as it was */
let SND_OLD=null;try{const v=JSON.parse(localStorage.getItem('k7snd')||'null');if(v&&!v.moved&&['all','ground','off'].includes(v.mode)){SND_OLD=v;SND.on=false}}catch(e){}
function sndTake(s){if(!s||typeof s!=='object')return;SND.on=s.on!==false;SND.out=s.out||'tab';SND.vol=s.vol||100;SND.groups=s.groups||{};SND.off=new Set(s.off||[]);if(SND.g)SND.g.gain.value=(SND.vol/100)**2;if(!SND.on||SND.out==='pc')sndCut();if(SND.open)sndPop();else sndBtn()}
function sndSet(b,now){SND.busy++;SND.err='';if(now){now();sndPop()}return fetch(api('/api/telemetry/sounds'),{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json'},body:JSON.stringify(b)}).then(r=>r.json()).catch(()=>({ok:false})).then(r=>{SND.busy--;SND.k='';SND.at=performance.now();if(!r.ok)SND.err='NOT SAVED. TRY AGAIN';if(r.ok&&!SND.busy)sndTake(r.sounds);else if(SND.open)sndPop();return r})}
/* with every poll. A tap that is still on its way wins over an older answer */
function sndSync(s){if(!s||phone)return;if(SND_OLD){if(SND.busy)return;const o=SND_OLD;sndSet({old:o}).then(r=>{if(!r.ok)return;SND_OLD=null;SND.err='';try{localStorage.setItem('k7snd',JSON.stringify({...o,moved:1}))}catch(e){}});return}
 SND.tone=s.tone||null;if(!SND.busy&&performance.now()-(SND.at||-1e4)>500){const k=JSON.stringify([s.on,s.vol,s.out,s.off,s.groups]);if(k!==SND.k){SND.k=k;sndTake(s);sndWake()}}}
const sndWants=c=>SND.on&&!SND.off.has(c),sndHears=()=>!phone&&!!SND.ctx&&SND.ctx.state==='running'&&!document.hidden;
/* Safari only allows sound after a tap: every tap tries until the context runs */
const sndMute=()=>!SND.on;
function sndWake(){if(sndMute()||SND.out==='pc')return;const C=window.AudioContext||window.webkitAudioContext;if(!C)return;
 if(!SND.ctx){SND.ctx=new C();SND_CUES.forEach(sndLoad)}if(SND.ctx.state!=='running')SND.ctx.resume().then(sndBtn).catch(()=>{})}
function sndLoad(c){return fetch(api('/api/telemetry/sound?c='+c),{credentials:'same-origin'}).then(r=>r.ok?r.arrayBuffer():Promise.reject()).then(b=>new Promise((y,n)=>SND.ctx.decodeAudioData(b,y,n))).then(b=>{SND.buf[c]=b}).catch(()=>{setTimeout(()=>{if(!SND.buf[c])sndLoad(c)},5000)})}
const sndLocked=()=>SND.out!=='pc'&&!sndMute()&&(!SND.ctx||SND.ctx.state!=='running');
function sndCut(){if(SND.src){try{SND.src.stop()}catch(e){}SND.src=null}}
function sndPlay(c){if(SND.out!=='tab'){fetch(api('/api/telemetry/sound'),{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json'},body:JSON.stringify({cue:c,vol:SND.vol,by:SND.id})}).then(r=>r.json()).catch(()=>({ok:false})).then(r=>{const e=r.ok||r.status==='RATE_LIMITED'?'':'NO SOUND FROM THE PC';if(e!==SND.err){SND.err=e;sndPop()}});if(SND.out==='pc')return}
 sndCut();if(c==='stop'||!SND.ctx||SND.ctx.state!=='running'||!SND.buf[c])return;const s=SND.ctx.createBufferSource();s.buffer=SND.buf[c];const g=SND.g=SND.ctx.createGain();g.gain.value=(SND.vol/100)**2;s.connect(g);g.connect(SND.ctx.destination);s.start();SND.src=s}
function sndTick(){if(phone||document.hidden)return;if(!SND.on){SND.S.cue=null;return}const W=sndWants,live=MODEL.live&&!offQuiet(),L=live&&K2.lv||{},air=seat==='pilot'||seat==='gunner',dn=typeof k2Down==='function'&&k2Down(),now=performance.now()/1000,sq=live?window.K7SQCUE:null,pn=live&&((MODEL.log||{}).party||{}).new,sk=SHR.v&&SHR.v.kind!=='contract'?SHR.v.kind:'share',ww=waLoud()?'w_'+WA.S.on:null,arr=live?sndArr(SND.A,MODEL.flight.quantum,now):null,shd=live?sndShields(SND.D,air&&!NOSH()&&!holoNavOff()&&!k2GenOff()?k2Shield():null,!!combat,now):null,
  hgt=sndHeight(SND.H,{on:live&&seat==='pilot'&&VK()==='space',h:groundH(MODEL.flight.radarAlt),vsi:MODEL.flight.vsi,gear:STATE.gear===true,landed:MODEL.flight.landed===true,fight:!!combat},now),
  c=sndStep(SND.S,{mode:'all',hgt:hgt&&W(hgt.cue)?hgt:null,pull:live&&K2.lw==='pull'&&W('pull'),sink:live&&K2.lw==='sink'&&W('sink'),gear:live&&K2.lw==='gear'&&W('gear'),arr:seat==='pilot'&&W('arrive')?arr:null,squad:sq&&W(sq.cue)?sq:null,joined:pn&&pn.age<6&&!combat&&W('joined')?pn.t:null,tone:SND.tone&&W(SND.tone.cue)?SND.tone:null,shields:air&&W('shields')?shd:null,misl:W('misl')&&live&&air&&!!MODEL.ann&&MODEL.ann.misl==='maj',ready:W('ready')&&live&&seat==='pilot'&&!PEND.jump&&(MODEL.flight.quantum||{}).state!=='traveling'&&(qtReady(MODEL.flight.quantum,MODEL.flight.master)||{}).k==='ready',share:live&&W(sk)?shareCue():null,kind:sk,warn:ww&&W(ww)?ww:null,crit:live&&!dn?['hull','helm','o2'].filter(k=>L[k]===2&&W('c_'+k)):[]},now);if(c)sndPlay(c)}
setInterval(sndTick,100);
['pointerup','touchend','keydown'].forEach(n=>document.addEventListener(n,sndWake,true));
function sndBtn(){const th=$('#threat');if(!th||phone)return;let b=$('#sndBtn');if(!b||b.parentNode!==th){if(b)b.remove();b=document.createElement('button');b.type='button';b.id='sndBtn';b.title='Sound';th.insertBefore(b,$('#bellBtn'));
  b.onclick=e=>{e.stopPropagation();SND.open=!SND.open;if(SND.open&&K2.net){K2.net=false;k2NetPop()}sndPop()}}
 const lk=sndLocked(),fl=SND.groups.flight,c='bell '+(sndMute()?'off':(lk?'lock ':'')+(fl&&(!fl[0]||!fl[1])?'fl':'')),h=sndIc(!sndMute(),lk);
 if(b.className!==c)b.className=c;if(b.dataset.h!==h){b.dataset.h=h;b.innerHTML=h}}
/* waves: it plays. None: the page waits for its first tap. Crossed: muted */
const sndIc=(on,wait)=>`<svg viewBox="0 0 24 24"><path d="M4 9v6h4l5 4V5L8 9z"/>${on?wait?'':'<path d="M16 9a4 4 0 0 1 0 6"/><path d="M18.5 6.5a8 8 0 0 1 0 11"/>':'<path d="M16.5 9.5l5 5M21.5 9.5l-5 5"/>'}</svg>`;
function sndPop(){let p=$('#k2sndpop');sndBtn();if(!SND.open){if(p)p.remove();return}
 if(!p){document.body.insertAdjacentHTML('beforeend','<div id="k2sndpop" class="k2" role="group" aria-label="Sound"></div>');p=$('#k2sndpop');p.addEventListener('click',e=>{e.stopPropagation();const b=e.target.closest('button'),d=b&&b.dataset;if(!b)return;
   if(d.all){const on=!SND.on;if(!on)sndPlay('stop');sndSet({on},()=>{SND.on=on})}
   else if(d.sg){const q=SND.groups[d.sg]||[true,1,1],on=!(q[0]&&q[1]);sndSet({group:d.sg,on},()=>{SND.groups[d.sg]=[on,q[1]||q[2],q[2]]})}
   else if(d.v){const vol=Math.max(10,Math.min(100,Math.round(SND.vol/10)*10+Number(d.v)));sndSet({vol},()=>{SND.vol=vol;if(SND.g)SND.g.gain.value=(vol/100)**2})}
   else if(d.o){sndPlay('stop');sndSet({out:d.o},()=>{SND.out=d.o})}sndWake()})}
 const b=$('#sndBtn');if(b){const r=b.getBoundingClientRect();p.style.top=(r.bottom+6)+'px';p.style.left=Math.max(8,Math.min(innerWidth-346,r.right-330))+'px'}
 const g=([id,n])=>{const q=SND.groups[id]||[true,1,1],on=q[0]&&q[1];return`<button type="button" data-sg="${id}" class="${on?'lit':''}" aria-pressed="${!!on}"><span>${n.toUpperCase()}</span><small>${!on?'OFF':q[1]<q[2]?q[1]+' OF '+q[2]+' ON':'ON'}</small><i></i></button>`},o=(v,l)=>`<button type="button" data-o="${v}" class="${SND.out===v?'on':''}" aria-pressed="${SND.out===v}">${l}</button>`;
 p.className='k2'+(SND.on?'':' mu');const h=`<button type="button" class="ma ${SND.on?'':'un'}" data-all="1">${sndIc(!SND.on)}${SND.on?'MUTE ALL':'UNMUTE'}</button><div class="gp">${SND_NAMES.map(g).join('')}</div>
  <div class="sr sv"><button type="button" data-v="-10" aria-label="Volume down"${SND.vol<=10?' disabled':''}>−</button><span>VOLUME<b>${SND.vol}</b></span><button type="button" data-v="10" aria-label="Volume up"${SND.vol>=100?' disabled':''}>+</button></div><div class="sr o">${o('tab','TABLET')}${o('pc','PC')}${o('both','BOTH')}</div><div class="sn" role="alert">${esc(SND.err)}</div>`;if(p.dataset.h!==h){p.dataset.h=h;p.innerHTML=h}}
document.addEventListener('click',e=>{if(SND.open&&!(e.target.closest&&e.target.closest('#sndBtn,#k2sndpop'))){SND.open=false;sndPop()}});
{const t0=threat;threat=function(){t0();sndBtn()}}
""".replace("__GROUPS__", json.dumps([[g[0], g[1]] for g in sc_sounds.GROUPS]))
