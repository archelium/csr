"""Updates on the page: one view in Settings, the version at the foot of the menu, an alert for a new one. sc_update.py does the work.

The view has one main button that fits the state, the steps of an update only while there is one, and every version with its notes at the
right: the new ones open, older ones to open. The menu's last line is the version, and what an update is doing while there is one."""

UPDATE_CSS = r"""
/* ---- the last line of the menu ---- */
.upl{all:unset;box-sizing:border-box;cursor:pointer;display:flex;align-items:center;gap:.5rem;position:relative;height:1.7rem;padding:0 1.35rem;font-size:.8rem;color:var(--lb);white-space:nowrap;overflow:hidden}.upl:hover{color:var(--tx)}.upl:focus-visible{outline:1px solid var(--accent-hi);outline-offset:-2px}
.upl .sm{display:none}.upl .pc{margin-left:auto;font-variant-numeric:tabular-nums}.upl i{flex:none;width:.42rem;height:.42rem;border-radius:50%;background:var(--accent-hi)}.upl u{position:absolute;left:0;bottom:0;height:2px;background:var(--accent-hi)}
.upl.on{margin:.2rem .7rem 0;padding:0 .55rem;height:2rem;color:var(--tx);border-radius:2px;background:linear-gradient(90deg,var(--accent-dim),transparent);box-shadow:inset 0 0 0 1px var(--accent-hi)}.upl.warn{box-shadow:inset 0 0 0 1px var(--warn)}.upl.warn i{background:var(--warn)}.upl.bad{box-shadow:inset 0 0 0 1px var(--bad)}.upl.bad i{background:var(--bad)}
@media(max-width:900px){.upl,.upl.on{margin:0;padding:0;height:1.9rem;justify-content:center;font-size:.72rem;gap:0;background:none;box-shadow:none}.upl i,.upl .lg,.upl .pc{display:none}.upl .sm{display:inline}.upl.on{color:var(--accent-text)}.upl.warn{color:var(--warn)}.upl.bad{color:var(--bad)}}
@media(pointer:coarse){.upl{min-height:2.4rem}}
/* ---- Settings > Updates ---- */
.set-r:has(>#set-updates:not([hidden])){padding:0;overflow:hidden;scrollbar-gutter:auto}#set-updates{height:100%}#set-updates>h3{position:absolute;width:1px;height:1px;overflow:hidden;clip-path:inset(50%)}
.up{display:grid;grid-template-columns:19rem minmax(0,1fr);height:100%;min-height:0;font-size:.95rem}.up-l{display:flex;flex-direction:column;min-height:0;overflow-y:auto;padding:1.6rem 1.4rem 1rem;border-right:1px solid var(--l1)}
.up-s{display:flex;align-items:center;gap:.55rem;color:var(--lb)}.up-s i{flex:none;width:.55rem;height:.55rem;border-radius:50%;background:var(--accent-hi)}.up-s.ok i{background:var(--ok)}.up-s.warn i{background:var(--warn)}.up-s.bad i{background:var(--bad)}
.up-v{font-size:2.7rem;line-height:1.1;font-weight:var(--w-strong);margin:.55rem 0 .35rem;overflow-wrap:anywhere}.up-v.long{font-size:1.8rem}.up-m{color:var(--lb);line-height:1.5;min-height:1.5em}.up-m:empty{display:none}
.up-c{display:flex;flex-wrap:wrap;gap:0 .8rem;margin-top:.15rem;color:var(--lb);line-height:1.5}.up-c button{all:unset;cursor:pointer;color:var(--tx);text-decoration:underline;text-underline-offset:.2em;text-decoration-color:var(--l3)}.up-c[hidden]{display:none}.up-c button:hover{text-decoration-color:currentColor}.up-c button:focus-visible{outline:2px solid var(--accent-hi);outline-offset:2px}.up-c button[aria-disabled=true]{opacity:.5;cursor:default}@media(pointer:coarse){.up-c button{padding:.6rem 0}}
.up-p{list-style:none;margin:1.2rem 0 0;padding:0}.up-p li{display:grid;grid-template-columns:1.65rem minmax(0,1fr);gap:.75rem;align-items:center;min-height:2.4rem;color:var(--lb)}.up-p b{width:1.65rem;height:1.65rem;border-radius:50%;display:grid;place-items:center;font-size:.8rem;font-weight:var(--w-strong);box-shadow:inset 0 0 0 1px var(--l3)}.up-p b svg{width:1rem;height:1rem}.up-p small{display:block;color:var(--lb);line-height:1.3}
.up-p .done b{background:var(--accent-hi);color:#0b0d10;box-shadow:none}.up-p .now{color:var(--tx)}.up-p .now b{box-shadow:inset 0 0 0 2px var(--accent-hi)}.up-p .wait{color:var(--tx)}.up-p .wait b{box-shadow:inset 0 0 0 2px var(--warn);color:var(--warn)}.up-p .fail{color:var(--bad)}.up-p .fail b{box-shadow:inset 0 0 0 2px var(--bad)}
.up-b{margin-top:1rem}.up-b>div{height:.5rem;position:relative;overflow:hidden;background:var(--wellbg);box-shadow:inset 0 0 0 1px var(--l1)}.up-b>div i{position:absolute;inset:0 auto 0 0;background:var(--accent-hi)}.up-b.spin>div i{width:34%!important;animation:upspin 1.25s ease-in-out infinite}@keyframes upspin{from{left:-34%}to{left:100%}}.up-b p{display:flex;justify-content:space-between;margin:.4rem 0 0;color:var(--lb);font-size:.86rem;font-variant-numeric:tabular-nums}
.up-w{margin-top:1.1rem;padding-top:.8rem;border-top:1px solid var(--l1);color:var(--lb);line-height:1.5}.up-w b{display:block;color:var(--tx);font-weight:var(--w-strong)}.up-go.s-btn{flex:none;width:100%;height:2.8rem;margin-top:1.3rem;font-size:1rem}.up-k{display:block;flex:none;margin-top:.7rem;text-align:center;color:var(--lb);font-size:.88rem}
.up-o{margin-top:auto;padding-top:1rem}.up-o>div{display:flex;align-items:center;justify-content:space-between;gap:.8rem;min-height:2.4rem;color:var(--lb)}.up-o>div:first-child{border-top:1px solid var(--l1);padding-top:.5rem}.up .up-o select{height:1.9rem;font-size:.9rem;padding-right:2rem;background:var(--chev) no-repeat right .8rem center,var(--wellbg)}.up-o small{display:block;color:var(--lb);line-height:1.35}.up-o small:empty{display:none}
.up-sw{all:unset;cursor:pointer;flex:none;width:2.3rem;height:1.25rem;border-radius:1rem;background:var(--l3);position:relative}.up-sw::after{content:"";position:absolute;left:.18rem;top:.18rem;width:.89rem;height:.89rem;border-radius:50%;background:#fff;transition:left .12s}.up-sw[aria-checked=true]{background:var(--accent-hi)}.up-sw[aria-checked=true]::after{left:1.23rem}.up-sw:focus-visible{outline:2px solid var(--accent-hi);outline-offset:2px}
.up-r{display:flex;flex-direction:column;min-width:0;min-height:0}.up-h{display:flex;flex-wrap:wrap;align-items:center;gap:.4rem 1rem;flex:none;min-height:3.8rem;padding:0 3.8rem 0 1.4rem;border-bottom:1px solid var(--l1)}.up-h h4{margin:0;font-size:1.1rem;font-weight:var(--w-strong)}.up-h .s-seg{margin-left:auto}
.up-n{flex:1;min-height:0;overflow-y:auto;padding:0 1.4rem 1rem}.up-n>button{all:unset;box-sizing:border-box;cursor:pointer;display:flex;align-items:center;gap:.7rem;width:100%;min-height:2.8rem;border-bottom:1px solid var(--l2);font-size:1rem}.up-n>button:hover{color:var(--accent-text)}.up-n>button:focus-visible{outline:1px solid var(--accent-hi);outline-offset:-1px}.up-n>button svg{flex:none;width:.75rem;color:var(--lb)}.up-n>button[aria-expanded=true]{font-weight:var(--w-strong)}.up-n>button[aria-expanded=true] svg{transform:rotate(180deg)}.up-n>button small{margin-left:auto;color:var(--lb);font-weight:var(--w-text);font-size:.88rem;white-space:nowrap}.up-n em{font-style:normal;font-weight:var(--w-text);font-size:.8rem;padding:.05rem .5rem;border-radius:2px;color:var(--lb);box-shadow:inset 0 0 0 1px var(--l3)}.up-n em.new{color:var(--accent-text);box-shadow:inset 0 0 0 1px var(--accent-hi)}
.up-n dl{display:grid;grid-template-columns:5rem minmax(0,1fr);gap:.5rem .9rem;margin:.75rem 0 1rem;line-height:1.45}.up-n dt{color:var(--lb);font-size:.86rem;padding-top:.05rem}.up-n dd{margin:0;color:var(--lb);grid-column:2;overflow-wrap:anywhere}.up-n dt+dd{grid-column:auto}.up-n dd b{color:var(--tx);font-weight:var(--w-strong)}.up-n dd code{color:var(--tx);font-size:.9em}
@media(max-width:1050px){.set-r:has(>#set-updates:not([hidden])){overflow-y:auto}#set-updates{height:auto}.up{display:block;height:auto}.up-l{border-right:0;overflow:visible;padding-bottom:1.1rem}.up-o{margin-top:1rem}.up-n{overflow:visible}.up-h{border-top:1px solid var(--l1);padding-right:1.4rem}.up-v{font-size:2.2rem;margin-right:2rem}}
@media(max-width:560px){.up-h{padding:.7rem 1.4rem}.up-h .s-seg{margin-left:0}.up-n dl{grid-template-columns:minmax(0,1fr)}.up-n dd,.up-n dt+dd{grid-column:1}.up-n dt{margin-top:.3rem}}
@media(prefers-reduced-motion:reduce){.up-b.spin>div i{animation-duration:4s}}
"""

UPDATE_JS = r"""
// ---- updates: Settings > Updates, the menu's last line, an alert. State comes from /api/status "updates".
(function(){
const OK=_SVG('<path d="M5.5 12.6l4.2 4.2 8.8-9.600"/>'), NO=_SVG('<path d="M7 7l10 10M17 7L7 17"/>');
const STEPS=['Download','Check','Install','Restart'], KINDS=['New in CSR','New in Kestrel','New','Improved','Fixed'], KTAB={'New in CSR':'CSR','New in Kestrel':'Kestrel'};
const AWAY_MAX=240000, TOLD='csr_update_told';
let up=null, kind='All', log=null, logFor='', opened=new Set(), away=0, lost=false, fast=null, shown=false, chk='', none=false, going=false;
const post=(p,b)=>fetch('/api/update/'+p,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b||{})}).then(r=>r.json()).then(r=>{ if(r.updates) render(r.updates); return r; });
const base=v=>v.split('-')[0], beta=v=>v.includes('-'), short=v=>beta(v)?v.slice(base(v).length+1):v;
const mb=n=>(n/1e6).toFixed(1);
const day=d=>{ const a=(d||'').split('-'); return a.length===3?+a[2]+' '+MON[a[1]-1]+' '+a[0]:''; };
function checked(){ if(chk) return chk; const c=up.checked?new Date(up.checked*1000):null, two=n=>String(n).padStart(2,'0'); if(none&&c) return found()||'No Newer Version Found, '+two(c.getHours())+':'+two(c.getMinutes()); return c?'Last Check '+(c.toDateString()===new Date().toDateString()?'Today':c.getDate()+' '+MON[c.getMonth()])+', '+two(c.getHours())+':'+two(c.getMinutes()):'Not Checked Yet'; }

// checks are off, one by hand found something: it is said, not offered
function found(){ const n=up.off&&(up.betas&&up.beta||up.stable); return n?short(n.version)+' Is Out':''; }
// what the last update did, as long as no other version than that one is there to install
const result=()=>up.result&&!(up.target&&up.target.version!==up.result.to)?up.result:null;

// what can go wrong: the steps, what stands at the one that failed, what happened, what helps
const FAIL={
  nostart:['done done todo fail','Did Not Start','beta did not start','It gave no answer. CSR put the old version back.'],
  selftest:['done fail todo todo','Test Start Failed','beta does not start on this PC','Nothing was installed.'],
  blocked:['done fail todo todo','Blocked','Windows blocked beta','Look in Windows Security, Protection History.'],
  damaged:['done fail todo todo','Checksum Is Wrong','The download is damaged','CSR deleted it. Nothing was installed.'],
  offline:['fail todo todo todo','Connection Ended','The connection to GitHub ended','What is downloaded stays.'],
  space:['fail todo todo todo','Disk Is Full','Not enough free space','The update needs about 330 MB.'],
  declined:['done done fail todo','Declined','The Windows prompt was declined','CSR is in a folder that needs admin rights.'],
  files:['done done fail todo','CSR.exe Is Locked','CSR.exe could not be replaced','Another program may be using it.'] };

// one entry per state: status [text, color], version, lines, steps, text at the open step, bar, why, button [text, main, action, disabled], link [text, action],
// line of the menu [text, short, color, percent]
function view(){
  const r=result(), t=up.target, res=r&&up.phase==='idle'?r:null, cur=up.current, to=res?res.to:t?t.version:cur, from=res?res.from:cur, big=short(to), old=short(from);
  const v={name:'none',st:['Up to Date','ok'],v:short(cur),m:[beta(cur)?'CSR '+base(cur):'',checked()],s:'',sub:'',bar:null,b:['Check Now',0,'check'],k:null,l:['CSR '+cur,short(cur),'']};
  const news=()=>['From '+old+(t&&t.count>1?', '+plural(t.count,'Version'):''),t?[t.size?mb(t.size)+' MB':'',day(t.date)].filter(Boolean).join(', '):''];
  const fail=e=>{ const f=FAIL[e]||FAIL.files; Object.assign(v,{name:'failed',st:['Update Failed','bad'],v:old,m:[e==='nostart'?'The Old Version Is Back':'Still Running, Nothing Changed'],s:f[0],sub:e==='offline'&&up.got?'Stopped at '+mb(up.got)+' MB':f[1],why:[f[2].replace(/\bbeta\b/,big),f[3]],b:t?['Try Again',1,'start']:['Check Now',0,'check'],k:['Download From GitHub','github'],l:['Update Failed','Failed','bad']}); };
  if(lost) return Object.assign(v,{name:'lost',st:['No Answer','bad'],v:big,m:['CSR Did Not Come Back'],s:'done done done fail',sub:'No Answer',why:['Start CSR.exe','This page reconnects by itself. The old version is CSR-previous.exe in the same folder.'],b:['Try Again',1,'reconnect'],l:['CSR Does Not Answer','Failed','bad']});
  if(away||up.phase==='restart') return Object.assign(v,{name:'restart',st:['Restarting',''],v:big,m:['This Page Reconnects'],s:'done done done now',sub:away?Math.floor((Date.now()-away)/60000)+':'+String(Math.floor((Date.now()-away)/1000)%60).padStart(2,'0'):'',bar:'spin',b:null,l:['Restarting',big,'on']});
  if(res&&res.ok) return Object.assign(v,{name:'done',st:['Updated','ok'],m:['From '+old,checked()]});
  if(res){ fail(res.error||'nostart'); return v; }
  if(up.phase==='failed'){ fail(up.error); return v; }
  if(!t){ if(up.off) v.st=['Checks Are Off','warn']; else if(up.check_error) v.st=['GitHub Did Not Answer','warn']; else if(!up.checked){ v.st=['Not Checked Yet','warn']; v.m=[v.m[0],chk]; } return v; }
  Object.assign(v,{name:up.phase,v:big,m:news(),l:['Update to '+big,big,'on']});
  const run=(st,s,sub,bar,l)=>Object.assign(v,{st:[st,''],s,sub,bar,b:['Cancel',0,'cancel'],l:[l||'Updating',big,'on']});
  if(up.phase==='download'){ const pc=Math.min(1,up.got/(t.size||1)); run('Downloading','now todo todo todo','',pc,'Downloading'); v.bt=[mb(up.got)+' of '+mb(t.size||0)+' MB',up.speed?(up.speed/1e6).toFixed(1)+' MB/s':'']; v.l=['Downloading',Math.round(pc*100)+' %','on',pc]; }
  else if(up.phase==='verify') run('Checking the Download','done now todo todo',up.waiting==='scan'?'Waits for the Log Scan':'Checksum and Test Start','spin');
  else if(up.phase==='prompt'){ run('Waiting for Your Answer','done done wait todo','Answer the Windows Prompt','spin','Windows Prompt'); v.st[1]=v.l[2]='warn'; v.why=['Prompt Hidden?','Look in the taskbar.']; }
  else if(up.phase==='install'){ run('Installing','done done now todo','Replacing CSR.exe','spin'); v.b=null; }
  else if(up.phase==='queued') Object.assign(v,{st:['Waiting for the Game to Close','warn'],m:['Installs 10 Minutes After You Quit'],s:'wait todo todo todo',b:['Cancel',0,'cancel'],l:['After You Play',big,'warn']});
  else if(up.phase==='ready') Object.assign(v,{st:['Ready to Install','ok'],m:[t.admin?'Windows Asks for Admin Rights':'Or When All CSR Pages Are Closed'],s:'done done wait todo',b:[t.admin?'Install':'Restart Now',1,'start'],l:['Ready to Install',big,'on']});
  else{ v.st=['Update Available','']; if(!t.can){ v.name='manual'; v.b=['Download From GitHub',1,'github']; } else if(up.game){ v.name='game'; v.st=['Update Available, Game Running','warn']; v.b=['Update After Playing',1,'start']; } else{ v.name='available'; v.b=['Update',1,'start']; if(t.admin) v.m.push('Windows Asks for Admin Rights'); } }
  return v;
}

// ---- Settings > Updates
const sec=document.createElement('div'); sec.className='up';
sec.innerHTML=`<div class="up-l"><div class="up-s" role="status"><i></i><span></span></div><div class="up-v"></div><div class="up-m"></div><div class="up-c"><span role="status"></span><button type="button">Check Again</button></div><ol class="up-p">${STEPS.map(s=>`<li><b></b><span>${s}<small></small></span></li>`).join('')}</ol><div class="up-b"><div><i></i></div><p><span></span><span></span></p></div><div class="up-w" role="alert"></div><button class="s-btn up-go" type="button"></button><a class="up-k" href="#"></a>
<div class="up-o"><div><label for="uMode">New Versions</label><span class="selwrap"><select id="uMode"><option value="ask">Ask First</option><option value="auto">Automatic</option><option value="off">Off</option></select></span></div><div><span id="uBl">Betas<small id="uBt"></small></span><button class="up-sw" id="uBeta" type="button" role="switch" aria-labelledby="uBl"></button></div></div></div>
<div class="up-r"><div class="up-h"><h4>What\u2019s New</h4><div class="s-seg s" role="group" aria-label="Show"></div></div><div class="up-n"></div></div>`;
document.querySelector('#set-updates').append(sec);
const q=s=>sec.querySelector(s), put=(e,t)=>{ if(e.textContent!==t) e.textContent=t; };
const set=b=>{ chk=''; none=false; post('settings',b).then(r=>{ if(!r.ok){ chk='Could Not Save'; paint(); } }).catch(()=>{ chk='CSR Does Not Answer'; paint(); }); };
$('#uMode').onchange=e=>set({mode:e.target.value}); $('#uBeta').onclick=()=>set({betas:!up.betas});
q('.up-c button').onclick=()=>{ if(chk!=='Checking') act('check'); };
q('.up-k').onclick=e=>{ e.preventDefault(); act('github'); };
q('.up-h .s-seg').onclick=e=>{ const b=e.target.closest('button'); if(b){ kind=b.dataset.k; list(); q(`.up-h [data-k="${kind}"]`).focus({preventScroll:true}); } };
q('.up-n').onclick=e=>{ const b=e.target.closest('button'); if(!b) return; const k=b.dataset.v; opened.has(k)?opened.delete(k):opened.add(k); list(); const n=q(`.up-n [data-v="${CSS.escape(k)}"]`); if(n) n.focus({preventScroll:true}); };

const text=i=>i.map(([k,t])=>k?`<${k==='b'?'b':'code'}>${esc(t)}</${k==='b'?'b':'code'}>`:esc(t)).join('');
function list(){
  const L=log||[], ks=KINDS.filter(k=>L.some(n=>(n.notes[k]||[]).length)); if(!ks.includes(kind)) kind='All'; const seg=q('.up-h .s-seg'), box=q('.up-n'), y=box.scrollTop;
  seg.hidden=ks.length<2; seg.innerHTML=['All',...ks].map(k=>`<button type="button" data-k="${k}" class="${k===kind?'on':''}" aria-pressed="${k===kind}">${KTAB[k]||k}</button>`).join('');
  const has=n=>kind==='All'||(n.notes[kind]||[]).length, body=n=>{ const h=KINDS.filter(k=>(kind==='All'||k===kind)&&(n.notes[k]||[]).length).map(k=>`<dt>${KTAB[k]||k}</dt>`+n.notes[k].map(i=>`<dd>${text(i)}</dd>`).join('')).join(''); return h?`<dl>${h}</dl>`:'<div class="s-empty">No Notes</div>'; };
  box.innerHTML=L.filter(has).map(n=>{ const on=opened.has(n.version); return `<button type="button" data-v="${attrEsc(n.version)}" aria-expanded="${on}"><svg viewBox="0 0 12 12" aria-hidden="true"><path d="M2.5 4.500L6 8l3.500-3.500" fill="none" stroke="currentColor" stroke-width="1.500"/></svg><span>${esc(short(n.version))}</span>${n.state?`<em class="${n.state==='new'?'new':''}">${n.state==='new'?'New':'Installed'}</em>`:''}<small>${esc(day(n.date))}</small></button>${on?body(n):''}`; }).join('')
    ||`<div class="s-empty">${log?'<a class="s-m" href="https://github.com/archelium/csr/releases" target="_blank" rel="noopener">Release Notes on GitHub</a>':'Loading'}</div>`; box.scrollTop=y;
}
// the versions and their notes, from the list CSR has already. Asked again when another version runs or waits
function loadLog(){ if(!up||away||lost) return; const key=[up.current,up.target?up.target.version:'',up.checked].join('>'); if(key===logFor) return; logFor=key;
  fetch('/api/update/notes').then(r=>r.json()).then(r=>{ const first=!log, had=new Set((log||[]).filter(n=>n.state==='new').map(n=>n.version)); log=r.versions||[]; const came=log.some(n=>n.state==='new'&&!had.has(n.version)); for(const n of log) if(n.open&&(first||n.state==='new')) opened.add(n.version); if(came&&!first) kind='All'; list(); if(came) q('.up-n').scrollTop=0; }).catch(()=>{ logFor=''; }); }
const seen=()=>$('#dataModal').classList.contains('on')&&!$('#set-updates').hidden;

function paint(){
  if(!up) return; const v=view(); line(v);
  q('.up-s').className='up-s '+v.st[1]; put(q('.up-s span'),v.st[0]); put(q('.up-v'),v.v); q('.up-v').classList.toggle('long',v.v.length>9);
  const m=v.m.filter(Boolean).map(esc).join('<br>'); if(q('.up-m').innerHTML!==m) q('.up-m').innerHTML=m;
  // an update is known and nothing runs: the big button is Update, so looking again stands here
  const again=!!up.target&&!!v.b&&(v.b[2]==='start'||v.b[2]==='github')&&/^(idle|failed)$/.test(up.phase); q('.up-c').hidden=!again; if(again){ put(q('.up-c span'),checked()); q('.up-c button').setAttribute('aria-disabled',chk==='Checking'); }
  const S=v.s?v.s.split(' '):[]; q('.up-p').hidden=!S.length; sec.querySelectorAll('.up-p li').forEach((e,i)=>{ const s=S[i]||'todo'; if(e.dataset.s!==s){ e.dataset.s=s; e.className=s; e.firstChild.innerHTML=s==='done'?OK:s==='fail'?NO:i+1; e.setAttribute('aria-current',s==='now'||s==='wait'?'step':'false'); } put(e.querySelector('small'),/now|wait|fail/.test(s)?v.sub||'':''); });
  const b=q('.up-b'); b.hidden=v.bar==null; b.classList.toggle('spin',v.bar==='spin'); b.querySelector('i').style.width=(v.bar==='spin'?34:(v.bar||0)*100)+'%'; const p=b.querySelectorAll('p span'); put(p[0],(v.bt||[''])[0]); put(p[1],(v.bt||['',''])[1]);
  const w=v.why?`<b>${esc(v.why[0])}</b>${esc(v.why[1])}`:''; q('.up-w').hidden=!w; if(q('.up-w').innerHTML!==w) q('.up-w').innerHTML=w;
  const g=q('.up-go'); g.hidden=!v.b; if(v.b){ put(g,v.b[0]); g.classList.toggle('p',!!v.b[1]); g.disabled=v.b[2]==='check'&&chk==='Checking'||v.b[2]==='start'&&going; g.onclick=()=>act(v.b[2]); }
  q('.up-k').hidden=!v.k; put(q('.up-k'),v.k?v.k[0]:'');
  if($('#uMode').value!==up.mode) $('#uMode').value=up.mode; $('#uBeta').setAttribute('aria-checked',!!up.betas); put($('#uBt'),!up.betas&&beta(up.current)?'You stay on this one until '+base(up.current)+' is out':'');
  if(seen()) loadLog();
}
function act(a){
  if(a==='start'){ if(up.result) up.result=null; going=true; paint(); post('start').then(r=>{ going=false; paint(); if(!r.ok) post('check'); }).catch(()=>{ going=false; paint(); }); }
  else if(a==='cancel') post('cancel').catch(()=>{});
  else if(a==='check'){ const had=up.target&&up.target.version; none=false; chk='Checking'; paint(); post('check').then(r=>{ chk=r.ok?'':'GitHub Did Not Answer'; none=!!r.ok&&(up.target&&up.target.version)===had; paint(); }).catch(()=>{ chk='CSR Does Not Answer'; paint(); }); }
  else if(a==='github') window.open(up.target?up.target.url:'https://github.com/archelium/csr/releases','_blank','noopener');
  else if(a==='reconnect'){ lost=false; away=Date.now(); watch(); paint(); }
}
// the tab is opened, and the window is closed: what an update did is told once
window.updShow=()=>{ told(); loadLog(); paint(); };
window.updShut=()=>{ chk=''; none=false; if(up&&up.result&&!away&&!$('#set-updates').hidden){ up.result=null; post('seen').catch(()=>{}); paint(); } };

// while something runs, ask often. No answer after "restart" means CSR is away.
function watch(){
  if(fast) return;
  fast=setInterval(()=>{
    fetch('/api/status',{cache:'no-store'}).then(r=>r.ok?r.json():Promise.reject()).then(s=>{
      const u=s.updates||{};
      if((away||lost)&&u.current!==up.current){ location.reload(); return; }        // the new version answers
      if(away||lost){ away=0; lost=false; setStatus('online'); }
      render(u);
    }).catch(()=>{ if(!away&&!lost&&/install|restart/.test(up.phase)) away=Date.now();
      if(away&&Date.now()-away>AWAY_MAX){ away=0; lost=true; }
      setStatus(lost?'offline':'busy',lost?undefined:'Restarting\u2026'); paint(); });
  },700);
}
function render(u){
  if(up&&(up.target||{}).version!==(u.target||{}).version) none=false; up=u; window.CSR_UPDATES=u;
  const busy=/download|verify|prompt|install|restart/.test(u.phase)||away||lost;
  if(busy) watch(); else if(fast){ clearInterval(fast); fast=null; }
  paint(); alert_();
  if(u.result&&!shown){ shown=true; setOpen('updates'); }          // what came with it, or what went wrong, once
}
window.renderUpdates=u=>{ if(u&&u.phase&&!away&&!lost) render(u); };

// ---- an alert for a new version, until the alerts or this page were opened
const known=()=>{ try{ return localStorage.getItem(TOLD); }catch(e){ return null; } };
function told(){ if(up&&up.target) try{ localStorage.setItem(TOLD,up.target.version); }catch(e){}
  const i=NOTIF.findIndex(e=>e.kind==='update'); if(i>=0&&i<notifUnread){ const [e]=NOTIF.splice(i,1); NOTIF.splice(--notifUnread,0,e); renderBell(); } }       // read, the others stay new
window.updTold=told;
function alert_(){ const t=up.target; if(t&&seen()) told(); else if(t&&up.phase==='idle'&&!result()&&known()!==t.version) notifAdd({id:'update-'+t.version,kind:'update',title:'Update Available',detail:'CSR '+t.version,ts:Date.now()/1000}); }

// ---- the menu's last line
const ln=$('#verLine');
function line(v){ const [t,sm,c,pc]=v.l, on=!!c, h=`${on&&c!=='warn'&&pc==null?'<i></i>':''}<span class="lg">${esc(t)}</span><span class="sm">${esc(sm)}</span>${pc==null?'':`<span class="pc">${Math.round(pc*100)} %</span><u style="width:${(pc*100).toFixed(1)}%"></u>`}`;
  const cls='upl'+(on?' on':'')+(c==='warn'||c==='bad'?' '+c:''); if(ln.className!==cls) ln.className=cls; if(ln.innerHTML!==h) ln.innerHTML=h; ln.title=on?t:'Updates'; ln.setAttribute('aria-label',(on?t+(pc==null?'':', '+Math.round(pc*100)+' %'):t)+', Open Updates'); }
ln.onclick=()=>setOpen(SERVED?'updates':'about');
})();
"""
