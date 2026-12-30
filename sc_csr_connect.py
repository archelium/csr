"""The window of Kestrel K-7 in the menu: a tablet or phone in three steps, Game Data, Tablet Access, Scan the Code.

kcSteps() is the whole logic: what /api/telemetry/status says in, three steps out. One step at a time has the main button. A step that
failed says why and has its own way out, it doesn't hold up the others. Tests: tests/test_connect.py."""

CONNECT_CSS = r"""
.kc{list-style:none;margin:0;padding:0;border-top:1px solid var(--l1)}.kc>li{display:grid;grid-template-columns:1.8rem minmax(0,1fr) auto;gap:.1rem .9rem;align-items:center;min-height:3.6rem;padding:.55rem 0;border-bottom:1px solid var(--l1)}.kc>li:last-child{border-bottom:0}
.kc .n{width:1.75rem;height:1.75rem;box-sizing:border-box;border-radius:50%;display:grid;place-items:center;font-size:.86rem;color:var(--lb);box-shadow:inset 0 0 0 1px var(--l3)}.kc .n svg{width:1.15rem;height:1.15rem}
.kc b{display:block;font-weight:var(--w-strong);font-size:1rem;color:var(--lb)}.kc small{display:block;color:var(--lb);font-size:.88rem;line-height:1.4}
.kc .now b,.kc .done b,.kc .wait b,.kc .bad b{color:var(--tx)}.kc .now .n{color:var(--tx);box-shadow:inset 0 0 0 2px var(--accent-hi)}.kc .done .n{color:var(--ok);box-shadow:inset 0 0 0 2px var(--ok)}.kc .wait .n{color:var(--warn);box-shadow:inset 0 0 0 2px var(--warn)}.kc .bad .n{color:var(--bad);box-shadow:inset 0 0 0 2px var(--bad)}
.kc .mbtn{margin:0;min-width:6.4rem;white-space:nowrap}.kc .in{grid-column:2/-1;min-width:0;padding-top:.5rem}.kc .in code{display:block;padding:.5rem .6rem;border-radius:.3rem;background:var(--wellbg);color:var(--tx);font-size:.8rem;line-height:1.45;overflow-wrap:anywhere;user-select:all}
.kc .qr{width:11rem;height:11rem;box-sizing:border-box;padding:.5rem;background:#fff;border-radius:.3rem}.kc .qr svg{display:block;width:100%;height:100%}.kc .bt{display:flex;flex-wrap:wrap;gap:.5rem;margin:.6rem 0 .4rem}
"""

CONNECT_MODEL_JS = r"""
// st: /api/telemetry/status, chan: the channel on the page, more: another device is wanted.
// {lab, steps:[{st:'done'|'now'|'wait'|'bad'|'todo', t, s, b:[label, action, main], cmd}], code, devices}
function kcSteps(st,chan,more){
  const S=(st&&st.settings)||{}, P=(st&&st.phone)||{}, R=(st&&st.recorder)||{}, C=(st&&st.channels)||{}, labs=Object.keys(C), lab=C[R.channel]?R.channel:C[chan]?chan:C.LIVE?'LIVE':labs[0]||'', c=C[lab]||{};
  const runs=!!R.state&&R.state!=='idle', on=c.line50||c.game===true, no=!lab, one={t:'Game Data'}, two={t:'Tablet Access'}, three={t:'Scan the Code',st:'todo',s:''};
  const put=(o,st,s,b)=>Object.assign(o,{st,s,b});
  if(R.state==='live') put(one,'done','On, Connected');
  else if(R.reason==='other') put(one,'done','Connected in Another CSR Window');
  else if(no) put(one,'bad','Star Citizen was not found on this PC.');
  else if(!on) put(one,'now','Needs a restart of the game.',['Turn On','data',1]);
  else if(R.why==='reserved'){ put(one,'bad','Windows has reserved port 2942. Run this in PowerShell as administrator, then restart the game.',['Copy Command','copy']); one.cmd=true; }
  else if(R.why==='used') put(one,'bad','Another program uses port 2942. Close it, then restart the game.');
  else if(runs&&R.reason==='pass') put(one,'bad','Turn on Game Telemetry in the game: Options, Comms, FOIP, VR & Head Tracking.');
  else if(runs&&c.service===false&&c.applied) put(one,'bad','This version of the game sends none.');
  else if(runs&&!c.applied&&c.game!==true) put(one,'wait','Restart Star Citizen once.');
  else if(runs) put(one,'wait','On. The game is still loading, or needs a restart.');
  else put(one,'done','On. Comes with the next start of the game.');
  if(!S.phone) put(two,one.st==='now'?'todo':'now','Works in your own Wi-Fi only.',['Turn On','tablet',1]);
  else if(!P.url) put(two,'bad',P.why==='ports'?'Ports 7890 to 7899 are in use. Close the program that uses them.':P.why==='config'?'The link could not be saved.':'It did not start.',['Try Again','tablet']);
  else if(/^http:\/\/127\./.test(P.url)) put(two,'wait','No network. Connect this PC to your Wi-Fi or router.',['Try Again','again']);
  else put(two,'done','On');
  const n=P.devices||0, ok=two.st==='done';
  if(ok) put(three,n&&!more?'done':'now',n&&!more?`${n} ${n===1?'Device':'Devices'} Connected`:'Camera of the tablet, same Wi-Fi as this PC.',n&&!more?['Connect Another','more']:null);
  // the code stays in sight for another tablet, but the number is only lit when it is this step's turn
  if(three.st==='now'&&!more&&(one.st==='now'||one.st==='bad')) three.st='todo';
  let main=false; const steps=[one,two,three]; for(const x of steps) if(x.b&&x.b[2]){ if(main) x.b=null; main=true; }
  return {lab,lines:c.line?1:2,steps,code:ok&&(!n||!!more),devices:n};
}
"""

CONNECT_JS = r"""
// ==== Kestrel K-7: a tablet in three steps ====
const KC={st:null,html:'',t:0,more:false,busy:'',next:false};
const KC_SIGN={done:'<svg viewBox="0 0 16 16" aria-hidden="true"><path d="M3.5 8.4l3 3 6-6.6" fill="none" stroke="currentColor" stroke-width="2"/></svg>',bad:'!',wait:'!'};
function kestrelRender(st){
  KC.st=st; const v=kcSteps(st,currentChannel,KC.more), P=(st&&st.phone)||{}, btn=b=>`<button class="mbtn ${b[2]?'go':'ghost'}" type="button" data-kc="${b[1]}" ${KC.busy?'disabled':''}>${KC.busy===b[1]?'Turning On\u2026':b[0]}</button>`;
  const h=`<ol class="kc">${v.steps.map((x,i)=>`<li class="${x.st}" ${x.st==='now'?'aria-current="step"':''}><span class="n">${KC_SIGN[x.st]||i+1}</span><span><b>${x.t}</b>${x.s?`<small>${esc(x.s)}</small>`:''}</span>${x.b&&!x.cmd?btn(x.b):'<span></span>'}`+
    (x.cmd?`<div class="in"><code>${esc($('#tlmPortCmd').textContent)}</code><div class="bt">${btn(x.b)}</div></div>`:'')+
    (i===2&&v.code?`<div class="in"><div class="qr">${P.qr_svg||''}</div><div class="bt"><button class="mbtn ghost" type="button" data-kc="link">Copy Link</button><button class="mbtn ghost" type="button" data-kc="new">New Link</button></div><small>Page doesn\u2019t open? Allow CSR in the Windows Firewall, set the PC\u2019s network to Private, turn off a VPN or guest Wi-Fi on the tablet.</small></div>`:'')+
    (i===2&&v.devices&&!KC.more?'<div class="in"><small>Add it to the home screen for the full screen. On an iPad, tap Kestrel once to keep the screen on.</small></div>':'')+'</li>').join('')}</ol>`;
  if(h===KC.html&&$('#kBody .kc')) return; KC.html=h; const had=(document.activeElement.dataset||{}).kc||(KC.next&&!KC.busy?'next':''); if(!KC.busy) KC.next=false; $('#kBody').innerHTML=h;      // after a click the keyboard goes on with the next step
  if(had){ const b=$(`#kBody [data-kc="${had}"]`)||$('#kBody .mbtn.go')||$('#kBody [data-kc]'); if(b) b.focus({preventScroll:true}); }
}
function kestrelLoad(){
  return fetch('/api/telemetry/status',{cache:'no-store'}).then(r=>r.json()).then(st=>{ if(!KC.busy) kestrelRender(st); kestrelPlace(); })
    .catch(()=>{ KC.html=''; $('#kBody').innerHTML='<div class="dmnote">CSR isn\u2019t running. Start CSR.exe and try again.</div>'; });
}
// while the window is open it follows what happens: the game starts, a tablet connects
function kestrelWatch(){ clearInterval(KC.t); KC.more=false; KC.t=setInterval(()=>{ if(!$('#kModal').classList.contains('on')){ clearInterval(KC.t); return; } if(!document.hidden) kestrelLoad(); },2000); }
$('#kBody').addEventListener('click',e=>{
  const b=e.target.closest('[data-kc]'); if(!b) return; const a=b.dataset.kc, say=t=>{ $('#kErr').textContent=t; }, back=t=>{ const was=b.textContent; b.textContent=t; setTimeout(()=>{ if(b.isConnected) b.textContent=was; },1600); };
  const run=(url,body,bad)=>{ say(''); KC.busy=a; KC.next=true; kestrelRender(KC.st); tlmPost(url,body).then(r=>{ if(!r.ok) say(r.msg||r.error||bad); }).catch(()=>say('CSR is not running. Start it again.')).then(()=>{ KC.busy=''; kestrelLoad(); }); };
  if(a==='data'){ const v=kcSteps(KC.st,currentChannel); sureAsk({t:'Change user.cfg?',b:`CSR adds ${v.lines===1?'one line':'two lines'} for the game data. A copy of the file is kept.`,go:'Turn On'},()=>run('/api/telemetry/enable',{channel:v.lab},'Could not change user.cfg.')); }
  else if(a==='tablet') run('/api/telemetry/settings',{phone:true},'Could not turn it on.');
  else if(a==='again') kestrelLoad();
  else if(a==='more'){ KC.more=true; kestrelRender(KC.st); kestrelPlace(); }
  else if(a==='copy') copyText($('#tlmPortCmd').textContent,ok=>back(ok?'Copied':'Not Copied'));
  else if(a==='link') copyText(((KC.st||{}).phone||{}).url,ok=>back(ok?'Copied':'Not Copied'));
  else if(a==='new') sureAsk(NEW_LINK,()=>{ tlmPost('/api/telemetry/new-link').then(r=>{ if(!r.ok) say(r.error||'Could not save.'); kestrelLoad(); }).catch(()=>say('CSR is not running. Start it again.')); });
});
"""


def script():
    return CONNECT_MODEL_JS + CONNECT_JS
