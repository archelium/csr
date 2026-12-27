"""What CSR shows while it reads logs, and the first start: the progress window (window.CSRTerm.start,
finish, fail), the page that waits for the first scan, and the setup page. Same look as the dashboard, the
styles come from sc_csr_steel.py."""
import sc_csr_steel

THEME_JS = "<script>try{if(localStorage.getItem('sc_theme')==='light')document.documentElement.setAttribute('data-theme','light');}catch(e){}</script>"

TERMINAL_HTML = r"""
<style>
#csrTerm{position:fixed;inset:0;z-index:9000;display:none;align-items:center;justify-content:center;padding:1rem;background:var(--hall),var(--bg)}#csrTerm.on{display:flex}
#csrTerm .ct{width:min(46rem,96vw);background:var(--plate);box-shadow:var(--edge),var(--menu-shadow);border-radius:.5rem;overflow:hidden}
#csrTerm .ct-h{display:flex;align-items:center;gap:1rem;padding:1.1rem 1.5rem;background:var(--hd);box-shadow:var(--hds)}#csrTerm .ct-h svg{width:2.4rem;height:2.9rem;flex:none}
#csrTerm .ct-h b{display:block;font-size:1.35rem;font-weight:var(--w-title);line-height:1.2}#csrTerm .ct-h span{color:var(--lb);font-size:.88rem}
#csrTerm .ct-p{margin-left:auto;font-size:2.6rem;font-weight:var(--w-strong);line-height:1;color:var(--accent-text);font-variant-numeric:tabular-nums;white-space:nowrap}
#csrTerm .ct-b{padding:1.3rem 1.5rem 1.2rem;display:grid;gap:1.1rem}#csrTerm .s-scale{height:1rem}#csrTerm .s-scale>i{width:0}
#csrTerm .ct-s{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));font-size:.9rem;color:var(--dm)}#csrTerm .ct-s span{display:flex;align-items:center;gap:.5rem;white-space:nowrap}
#csrTerm .ct-s i{width:.7rem;height:.7rem;border-radius:50%;background:var(--track);box-shadow:0 0 0 1.5px var(--g4)}#csrTerm .ct-s .on{color:var(--tx)}#csrTerm .ct-s .on i{box-shadow:0 0 0 1.5px var(--accent-text)}#csrTerm .ct-s .ok{color:var(--lb)}#csrTerm .ct-s .ok i{background:var(--accent);box-shadow:0 0 0 1.5px var(--accent-text)}
#csrTerm .ct-n{display:grid;grid-template-columns:repeat(3,minmax(0,1fr))}#csrTerm .ct-n div{padding-left:1rem;border-left:1px solid var(--rule);box-shadow:inset 1px 0 0 var(--hi2)}#csrTerm .ct-n div:first-child{padding:0;border:0;box-shadow:none}
#csrTerm .ct-n b{display:block;font-size:1.35rem;font-weight:var(--w-strong);font-variant-numeric:tabular-nums;line-height:1.2}#csrTerm .ct-n span{color:var(--lb);font-size:.86rem}
#csrTerm .ct-f{height:7.2rem;overflow:hidden;display:flex;flex-direction:column;justify-content:flex-end;padding:.6rem .9rem;border-radius:.3rem;background:var(--wellbg);box-shadow:var(--well);font-size:.9rem;line-height:1.6;color:var(--lb)}
#csrTerm .ct-f div{white-space:nowrap;overflow:hidden;text-overflow:ellipsis;flex:none}#csrTerm .ct-f div:last-child{color:var(--tx)}#csrTerm .ct-f b{font-weight:var(--w-strong)}
#csrTerm .ct-e{display:flex;visibility:hidden;align-items:center;gap:1rem;color:var(--bad)}#csrTerm .ct-e .s-btn{margin-left:auto}#csrTerm.failed .ct-e{visibility:visible}#csrTerm.failed .ct-p{color:var(--bad)}
</style>
<div id="csrTerm" role="dialog" aria-label="Progress"><div class="ct">
  <div class="ct-h">""" + sc_csr_steel.LOGO + r"""<div><b id="ctPhase">Starting</b><span>Citizen Service Record __CSR_VERSION__</span></div><div class="ct-p" id="ctPct">0 %</div></div>
  <div class="ct-b">
    <span class="s-scale"><i id="ctBar"></i></span>
    <div class="ct-s" id="ctSteps"></div>
    <div class="ct-n"><div><b id="ctFiles">0</b><span>Logs</span></div><div><b id="ctSess">0</b><span>Sessions</span></div><div><b id="ctTime">0 s</b><span>Time</span></div></div>
    <div class="ct-f" id="ctFeed" aria-hidden="true"></div>
    <div class="ct-e"><span id="ctErr" role="alert"></span><button class="s-btn" id="ctExit" type="button">Close</button></div>
  </div>
</div></div>
<script>
window.CSRTerm=(function(){
  var done=true,cb=null,boot=false,prog=0,target=6,raf=0,pollT=0,feedT=0,clockT=0,t0=0;
  // [label, from, to] of the whole way
  var STEPS=[['Game Data',0,.08],['Logs',.08,.85],['Your Record',.85,.93],['Pages',.93,1]];
  var PHASE={'linking to fleet registry':'Loading Game Data','locating log files':'Finding Logs','parsing flight telemetry':'Reading Logs','merging into archive':'Saving Sessions',
    'compiling service record':'Building Your Record','embedding hull & armament imagery':'Building the Pages','complete':'Done'};
  function $(id){return document.getElementById(id);}
  function rnd(n){return Math.floor(Math.random()*n);}
  function pick(a){return a[rnd(a.length)];}
  var HULL=['Drake Cutlass','Anvil Carrack','RSI Polaris','MISC Freelancer','Crusader Intrepid','Aegis Gladius',
    'Origin 400i','Argo MOLE','Banu Merchantman','RSI Zeus','Aegis Reclaimer','Drake Corsair','Anvil Carrack',
    'RSI Constellation','Origin 890 Jump','Drake Cutlass Black','MISC Prospector','Aegis Retaliator','Crusader A2 Hercules',
    'RSI Perseus','Drake Vulture','Origin 300i','Anvil C8X Pisces','Aegis Sabre','Consolidated Nomad'];
  var SYS=['Stanton','Pyro','Nyx','Terra','Magnus','Odin','Castra','Sol','Ellis','Kellog'];
  var LOC=['Port Olisar','Everus Harbor','Lorville','Area18','New Babbage','GrimHEX','Orison','Seraphim Station',
    'microTech','Baijini Point','Klescher Rehabilitation','Ruin Station','Checkmate','the tram platform','a freight elevator'];
  var ITEM=['railgun','warbond ship','armor set','tractor beam','medgun','multi-tool','mining laser','pledged Idris',
    'FPS backpack','entire inventory','favorite helmet','ship weapon','quantum drive','box of laglory','crate of Cruz'];
  // proper thousands grouping — digits only, no hex letters ever
  function grp(n){return String(Math.floor(n)).replace(/\B(?=(\d{3})+(?!\d))/g,',');}
  function auec(){var mags=[999,9999,99999,999999,9999999,49999999];return grp(1+Math.floor(Math.random()*pick(mags)));}
  // The jokes exaggerate, but the NUMBERS have to stay believable or they stop being
  // funny and just read as broken. So each quantity is bounded to a plausible range:
  //   {usd}  real money — a big spender, not a fantasy: $2k–$60k, never millions
  //   {crit} hull left after hitting something at quantum speed: 1–4%
  //   {gm}   distance to the nearest station when stranded: 18–34 Gm
  function usd(){return '$'+grp(2000+rnd(58000));}
  function tok(s){return s.replace(/\{auec\}/g,function(){return auec();})
    .replace(/\{usd\}/g,function(){return usd();})
    .replace(/\{crit\}/g,function(){return rnd(4)+1;})
    .replace(/\{gm\}/g,function(){return rnd(17)+18;})
    .replace(/\{p3\}/g,function(){return rnd(23)+1;})
    .replace(/\{n2\}/g,function(){return rnd(99)+1;}).replace(/\{n\}/g,function(){return rnd(9999);})
    .replace(/\{sys\}/g,function(){return pick(SYS);}).replace(/\{loc\}/g,function(){return pick(LOC);})
    .replace(/\{item\}/g,function(){return pick(ITEM);})
    .replace(/\{hull\}/g,function(){return pick(HULL);});}
  var FUN=[
    'Spooling quantum drive for jump to <b>{sys}</b>. Calibration {n2}%. Aligned.',
    'Pinging <b>{loc}</b>. Deprecated in patch 3.{p3}, rerouting to <b>{loc}</b>.',
    'Estimating time to <b>1.0 release</b>. Recomputing. Soon™.',
    'Buffing planet tech to v{n2}. Polishing the rocks. Please stand by (again)',
    'Applying server meshing. Stitching {n2} shards. Status tentative. Do not hold breath.',
    'Reticulating splines. Herding NPCs at <b>{loc}</b>. {n2} wandered into the sea.',
    'Counting your aUEC. Balance <b>{auec}</b>. Still not enough for an <b>Idris</b>.',
    'Bed-logging Citizen. Dreams backed up. Consciousness cached to shard.',
    'Rendering <b>890 Jump</b> interior. Loading {n2}%. Frames located eventually.',
    'Verifying pledge. Melting nothing today. Wallet safe. Concept ship on sale.',
    'Checking Squadron 42 status. Still When It’s Done™. Roadmap to the roadmap updated.',
    'Calculating server FPS. Result: <b>{n2}</b>. Rounding down to 4. Good enough.',
    'Ordering ship at ASOP terminal. Retrieval timer <b>{n2} min</b>. Go make a coffee.',
    'Tuning quantum boil. Fuel at {n2}%. May explode, may not, thrilling.',
    'Syncing wishlist. {n2} concept jpegs. Total <b>{usd}</b> of real money. Please seek help.',
    'Boarding tram to <b>{loc}</b>. Tram arriving in {n2}s. Tram is imaginary.',
    'Plotting Daymar rally route. {n2} racers. Expected survivors <b>{crit}</b>. Good luck.',
    'Reviewing patch notes. <b>{n2}</b> fixes. {n2} new bugs. Net character building.',
    'Deploying to <b>Pyro</b>. Lawlessness {n2}%. Loot {n2}%. Regret <b>100%</b>.',
    'Wishing you a happy <b>IAE</b>. Warbond total <b>{usd}</b>. Your bank account disagrees.',
    'Buffing NPC aim. Now {n2}%. They can see through walls. As intended.',
    'Loading character customizer. Still no beards. On the roadmap since 2016.',
    'Queueing for <b>{loc}</b> elevator. {n2} in line. Estimated wait a patch or two.',
    'Consulting the roadmap. Item moved to next quarter. Again. Shocking absolutely no one.',
    'Counting hours in the <b>{hull}</b>. Mostly spent walking to the elevator. Worth it.',
    'Simulating cargo physics. {n2} boxes. {n2} achieved orbit unprompted. Feature.',
    'Polling shard population. <b>{n2}</b> citizens in <b>{sys}</b>. {n2}% currently stuck in a door.',
    'Calculating distance to <b>{loc}</b>. {gm} Gm. Brew something, this will take a while.',
    'Indexing your hangar. {n2} ships. {n2} you forgot you owned. One is still in the wrong system.',
    'Restoring insurance claim. Expedite fee <b>{auec}</b> aUEC. Or wait {n2} minutes.',
    'Checking gravity at <b>{loc}</b>. {n2}% nominal. Do not jump, you will not come back down.'
  ];
  var WARN=[
    'Freight elevator unresponsive. Attempting manual override. Override also stuck.',
    'Unable to assign power pips. Opening engineering menu. Menu has despawned.',
    'Fire detected in engine bay. Locating extinguisher. Someone left it on the floor. Needs recharge.',
    'Setting jump point. NAV refuses to route. Have you tried flying there manually?',
    'Hydration critical. Citizen dying of thirst. Dispensing <b>Cruz</b>. Vending machine ate your aUEC.',
    'Error <b>30000</b>. Connection to shard lost. Blaming the elevator.',
    'Ship impounded at <b>{loc}</b>. Reason: existing. Fine <b>{auec}</b> aUEC.',
    'Tractor beam flung cargo into orbit. Recovery odds {n2}%. Wishing it well.',
    'Quantum fuel at <b>{crit}%</b>. Nearest station <b>{gm} Gm</b> away. This is fine.',
    'Seat ejected Citizen on spawn. Medical bed occupied. Respawning at <b>{loc}</b>.',
    'Cannot find workaround for bug #{n}. Escalating to engineering. Need to wait until next patch.',
    'Welp, just lost my <b>{item}</b> to a bug. Filing claim #{n}. Recovery in next patch (maybe)',
    'CIG has been notified. Issue reproduced. Marked fixed in a future release™.',
    'Attempting to exit ship. Character stuck in geometry. Only fix is <b>/killself</b>.',
    'Inventory desync detected. Your <b>{item}</b> is on another shard. Please <b>re-log</b> and pray.',
    'Elevator arrived without a floor. Citizen introduced to the void. Claim ship at <b>{loc}</b>.',
    'Armistice zone disabled. Friendly fire enabled. Hangar is now a warzone.',
    'Long-term persistence wiped. <b>{item}</b> gone. Account reset. It builds character.',
    'Cargo clipped through the floor. {n2} SCU lost to the planet. Gravity remains undefeated.',
    'Ship exploded on hangar spawn. Cause: looked at it wrong. Claim timer {n2} min.',
    'Quantum travel interrupted by an asteroid that wasn’t there. Hull integrity <b>{crit}%</b>.',
    'Medical gown equipped. Cannot remove. All armor lost. This is now your look.',
    'Sent to <b>Klescher</b> for a crime you didn’t commit. Sentence: {n2} min of mining.',
    'Tried to refuel. Refueling arm bugged. Now stranded <b>{gm} Gm</b> from anywhere. Soft death imminent.',
    'Party member fell through the map. VOIP replaced with radio static. Reforming group.',
    'Pressed <b>Backspace</b> to respawn. Nothing happened. Pressed it {n2} more times. Still nothing.',
    'Delivery box refuses to be picked up. Mission failed. Reputation -{n2}. The box wins.',
    'Server meshing replication lag. You are now {n2}s in the past. Enjoy the flashback.'
  ];
  // no line twice within 30 s
  var used={};
  function fresh(L){var now=Date.now(),a=L.filter(function(x){return !(now-used[x]<30000);}),t=a.length?pick(a):null;if(t)used[t]=now;return t;}
  function push(h){var f=$('ctFeed'),d=document.createElement('div');d.innerHTML=h;f.appendChild(d);while(f.children.length>6)f.removeChild(f.firstChild);}
  function feed(){if(done)return;var t=Math.random()<.4?fresh(WARN)||fresh(FUN):fresh(FUN)||fresh(WARN);if(t)push(tok(t));feedT=setTimeout(feed,1500+rnd(900));}
  function draw(){var p=prog/100;$('ctBar').style.width=prog+'%';$('ctPct').textContent=Math.round(prog)+' %';
    $('ctSteps').innerHTML=STEPS.map(function(s){return '<span class="'+(p>=s[2]?'ok':p>=s[1]?'on':'')+'"><i></i>'+s[0]+'</span>';}).join('');}
  function tick(){var was=Math.round(prog);prog=Math.min(target,100,prog+Math.max(.3,(target-prog)*.06));if(Math.round(prog)!==was)draw();raf=requestAnimationFrame(tick);}
  function poll(){fetch('/api/status',{cache:'no-store'}).then(function(r){return r.json();}).then(function(s){
      if(!s||done&&target<100)return;var pr=s.progress||{},t=Math.min(done?100:99,(pr.frac||0)*100);if(t>target)target=t;
      if(pr.total)$('ctFiles').textContent=pr.done.toLocaleString()+' of '+pr.total.toLocaleString();
      if(s.sessions!=null)$('ctSess').textContent=s.sessions.toLocaleString();
      if(!done&&PHASE[pr.phase])$('ctPhase').textContent=PHASE[pr.phase];
      if(boot&&s.configured)finish(function(){location.reload();});
    }).catch(function(){});}
  function stop(){clearInterval(pollT);clearTimeout(feedT);clearInterval(clockT);}
  function start(o){stop();cancelAnimationFrame(raf);boot=!!(o&&o.boot);done=false;cb=null;prog=0;target=6;t0=Date.now();
    $('ctFeed').innerHTML='';$('ctPhase').textContent='Starting';$('ctFiles').textContent='0';$('ctTime').textContent='0 s';$('csrTerm').classList.remove('failed');$('csrTerm').classList.add('on');
    draw();raf=requestAnimationFrame(tick);feed();
    clockT=setInterval(function(){$('ctTime').textContent=Math.round((Date.now()-t0)/1000)+' s';},1000);
    setTimeout(poll,260);pollT=setInterval(poll,450);}
  // a quick refresh stays long enough to be read. The first start never waits
  function finish(f){if(done)return;var hold=boot?0:Math.max(0,3000-(Date.now()-t0));if(hold){setTimeout(function(){finish(f);},hold);return;}
    cb=f;done=true;target=100;stop();$('ctPhase').textContent='Done';setTimeout(function(){cancelAnimationFrame(raf);if(cb)cb();},900);}
  function close(){stop();cancelAnimationFrame(raf);$('csrTerm').classList.remove('on','failed');done=true;}
  function fail(m){done=true;stop();cancelAnimationFrame(raf);$('ctPhase').textContent='Not Finished';$('ctErr').textContent=m||'The scan failed.';$('ctExit').textContent=boot?'Reload':'Close';$('csrTerm').classList.add('on','failed');$('ctExit').focus();}
  function exit(){if(boot)location.reload();else close();}
  document.addEventListener('keydown',function(e){if(e.key==='Escape'&&$('csrTerm').classList.contains('failed'))exit();});
  $('ctExit').onclick=exit;
  return {start:start,finish:finish,fail:fail,close:close};
})();
</script>
"""

BOOT_HTML = (r"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>CSR</title>""" + THEME_JS + r"""
<style>/*__SCROLL_CSS__*/*{box-sizing:border-box}""" + sc_csr_steel.STEEL_CSS + r"""html,body{margin:0;height:100%}</style></head><body>""" + sc_csr_steel.DEFS + TERMINAL_HTML + r"""
<script>window.addEventListener('load',function(){
  // a start that reuses every log is often done before this page is
  fetch('/api/status',{cache:'no-store'}).then(function(r){return r.json();}).then(function(s){
    if(s&&s.configured&&!s.busy){ location.reload(); return; }
    CSRTerm.start({boot:true});
  }).catch(function(){ CSRTerm.start({boot:true}); });
});</script>
</body></html>""")

ONBOARD_HTML = (r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>CSR Setup</title>
<link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 90 110'><polygon points='45,4 86,58 68,58 45,30 22,58 4,58' fill='%235bd1e6'/><polygon points='45,44 70,78 52,78 45,68 38,78 20,78' fill='%23e7edf2' opacity='0.85'/><line x1='45' y1='90' x2='45' y2='104' stroke='%235bd1e6' stroke-width='3' stroke-linecap='round'/></svg>">""" + THEME_JS + r"""
<style>/*__SCROLL_CSS__*/*{box-sizing:border-box}""" + sc_csr_steel.STEEL_CSS + r"""
body{margin:0;min-height:100vh;display:grid;place-items:center;padding:1.5rem;background:var(--hall),var(--bg)}
.box{width:min(38rem,100%);background:var(--plate);box-shadow:var(--edge),var(--menu-shadow);border-radius:.5rem;overflow:hidden}
.top{display:flex;align-items:center;gap:1.1rem;padding:1.4rem 1.8rem;background:var(--hd);box-shadow:var(--hds)}.top svg{width:3rem;height:3.7rem;flex:none}.top h1{margin:0;font-size:1.9rem;font-weight:var(--w-title);line-height:1.15}.top span{color:var(--lb)}
.in{padding:1.5rem 1.8rem 1.4rem;display:grid;gap:1.1rem}.in p{margin:0;line-height:1.5}.path{display:flex;gap:.6rem}.path .s-inp{flex:1;min-width:0}.s-btn.p{height:2.7rem;font-size:1.05rem}.s-btn:disabled{opacity:.45;cursor:default}
.msg{min-height:1.3rem;font-size:.92rem;color:var(--lb)}.msg.err{color:var(--bad)}.foot{border-top:1px solid var(--rule);box-shadow:inset 0 1px 0 var(--hi2);padding-top:.9rem;font-size:.86rem;color:var(--lb);line-height:1.5}.foot a{color:inherit}
</style></head><body>""" + sc_csr_steel.DEFS + r"""
<div class="box">
  <div class="top">""" + sc_csr_steel.LOGO + r"""<div><h1>Welcome to CSR</h1><span>Citizen Service Record __CSR_VERSION__</span></div></div>
  <div class="in">
    <p>Pick your <b>StarCitizen</b> folder, the one with <b>LIVE</b> in it. CSR finds PTU and Tech Preview there too.</p>
    <button class="s-btn p" id="pick" type="button">Pick the StarCitizen Folder</button>
    <div><label class="s-m" for="pathIn" style="font-size:.88rem">Or Paste the Path</label>
      <div class="path" style="margin-top:.3rem"><input class="s-inp" id="pathIn" type="text" spellcheck="false" placeholder="C:\Program Files\Roberts Space Industries\StarCitizen"><button class="s-btn" id="usePath" type="button">Use</button></div></div>
    <div class="msg" id="msg" role="status"></div>
    <div class="foot">Your logs stay on this PC.<br>Fan-made, not affiliated with CIG or RSI. <a href="mailto:__CSR_CONTACT__">__CSR_CONTACT__</a></div>
  </div>
</div>
<script>
(function(){
const $=s=>document.querySelector(s), say=(t,bad)=>{ $('#msg').className='msg'+(bad?' err':''); $('#msg').textContent=t; };
const busy=on=>{ $('#pick').disabled=on; $('#usePath').disabled=on; };
const post=(u,b)=>fetch(u,Object.assign({method:'POST'},b?{headers:{'Content-Type':'application/json'},body:JSON.stringify(b)}:{})).then(r=>r.json());
// the folder is set on the server, now read it
function scan(){ CSRTerm.start(); post('/api/refresh').then(j=>j.ok?CSRTerm.finish(()=>location.reload()):CSRTerm.fail('The scan failed. Try again.')).catch(()=>CSRTerm.fail('CSR is not running. Start it again.')); }
$('#pick').onclick=()=>{ busy(true); say('The folder window is open. It can be behind this one.'); post('/api/pick-folder').then(j=>{ if(j.cancelled) say(''); else if(!j.ok) say((j.error||'Could not read that folder.')+' Paste the path instead.',true); else scan(); }).catch(()=>say('The folder window did not open. Paste the path instead.',true)).finally(()=>busy(false)); };
$('#usePath').onclick=()=>{ const path=$('#pathIn').value.trim(); if(!path){ $('#pathIn').focus(); return; } busy(true); say('Checking the folder'); post('/api/set-folder',{path}).then(j=>{ if(!j.ok) say(j.error||'No Star Citizen logs in that folder.',true); else { say(''); scan(); } }).catch(()=>say('CSR is not running. Start it again.',true)).finally(()=>busy(false)); };
$('#pathIn').addEventListener('keydown',e=>{ if(e.key==='Enter') $('#usePath').click(); });
})();
</script>""" + TERMINAL_HTML + "\n</body></html>")
