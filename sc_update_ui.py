"""The update dialog, its sidebar row and its settings. Styling and script of the dashboard page,
all in one place. sc_update.py does the work."""

UPDATE_CSS = r"""
/* ---- sidebar entry ---- */
.uentry{position:relative;display:flex;align-items:center;gap:11px;width:100%;height:50px;padding:0 12px;border-radius:12px;cursor:pointer;text-align:left;font-family:inherit;
  color:var(--txt);border:1px solid var(--glass-line);background:linear-gradient(90deg,rgba(91,209,230,.13),rgba(91,209,230,.02));transition:.15s}
.uentry:hover{border-color:rgba(91,209,230,.5)}
.uentry .ue-i{flex:none;width:22px;height:22px;color:var(--cyan)}.uentry .ue-i svg{width:22px;height:22px;display:block}
.uentry b{display:block;font-size:13.5px;font-weight:var(--w-strong);line-height:1.2;white-space:nowrap}.uentry small{display:block;font-family:var(--font-mono);font-size:11px;color:var(--muted);margin-top:3px;white-space:nowrap}
.uentry .ue-c{margin-left:auto;color:var(--dim);width:14px;height:14px}.uentry .ue-c svg{width:14px;height:14px;display:block}
.uentry .ue-p{position:absolute;left:12px;right:12px;bottom:0;height:2px;border-radius:2px;background:var(--track-line);overflow:hidden;opacity:0}.uentry .ue-p i{display:block;height:100%;width:0;background:var(--cyan)}
.uentry.run .ue-p{opacity:1}.uentry.warn .ue-i{color:var(--amber)}.uentry.ok .ue-i{color:var(--green)}.uentry.gone{display:none}
.uentry.warn{background:linear-gradient(90deg,var(--tint-amber),transparent)}.uentry.ok{background:linear-gradient(90deg,rgba(74,222,128,.12),transparent)}
#uRail{display:none}
@media(max-width:900px){#uRail{display:grid;place-items:center;width:44px;height:44px;margin-top:auto;border-radius:12px;border:1px solid rgba(91,209,230,.4);background:var(--tint-cyan);color:var(--cyan);cursor:pointer;flex:none}#uRail svg{width:21px;height:21px}#uRail.gone{display:none}}
/* ---- shared pieces ---- */
.uback{position:fixed;inset:0;z-index:80;background:rgba(4,8,13,.62);backdrop-filter:blur(6px);opacity:0;pointer-events:none;transition:opacity .22s}
:root[data-theme="light"] .uback{background:rgba(23,35,47,.28)}
.uback.on{opacity:1;pointer-events:auto}
.upanel{position:absolute;background:linear-gradient(160deg,var(--panel),var(--panel2) 60%);border:1px solid var(--glass-line);box-shadow:var(--menu-shadow);overflow:hidden;color:var(--txt)}
.upanel::before{content:"";position:absolute;left:0;right:0;top:0;height:3px;background:linear-gradient(90deg,var(--cyan),var(--amber));z-index:2}
.upanel.bad::before{background:var(--red)}.upanel.good::before{background:linear-gradient(90deg,var(--cyan),var(--green))}
.ux2{position:absolute;top:14px;right:14px;width:34px;height:34px;border:0;border-radius:50%;background:transparent;color:var(--muted);font-size:22px;line-height:1;cursor:pointer;z-index:3}.ux2:hover{background:var(--hover-tint);color:var(--txt)}
.ueb{font-family:var(--font-mono);font-size:11px;letter-spacing:.16em;text-transform:uppercase;color:var(--cyan)}
.bad .ueb{color:var(--red)}.good .ueb{color:var(--green)}
.uver{font-weight:var(--w-strong);letter-spacing:-.02em;line-height:1}.umeta{font-family:var(--font-mono);font-size:12px;color:var(--muted)}
.ubtn{display:flex;align-items:center;justify-content:center;gap:9px;width:100%;height:48px;border-radius:12px;font-family:inherit;font-weight:var(--w-strong);font-size:15px;letter-spacing:.3px;cursor:pointer;border:1px solid var(--line);background:transparent;color:var(--txt);transition:.15s}
.ubtn.go{border-color:transparent;color:#06121f;background:linear-gradient(90deg,#5bd1e6,#8fe6f2)}.ubtn.go:hover{filter:brightness(1.07)}.ubtn:not(.go):hover{border-color:var(--hover-line);background:var(--hover-tint)}
.ubtn[disabled]{color:var(--dim);cursor:default;background:transparent;border-color:var(--line)}.ubtn svg{width:18px;height:18px}
.ulink{display:block;height:18px;margin-top:10px;text-align:center;font-size:12.5px;color:var(--muted);text-decoration:none;cursor:pointer;background:none;border:0;width:100%;font-family:inherit}.ulink:hover{color:var(--cyan)}
.ustat{height:58px}.ustat .l{display:flex;justify-content:space-between;align-items:center;gap:12px;height:22px;font-size:13px;color:var(--txt)}
.ustat .l span:last-child{font-family:var(--font-mono);font-size:12px;color:var(--muted);white-space:nowrap}
.ustat .l span:first-child{display:flex;align-items:center;gap:8px;white-space:nowrap}.ustat .l svg{width:16px;height:16px;flex:none}
.ubar{height:6px;border-radius:3px;background:var(--track);border:0;margin-top:11px;overflow:hidden;position:relative}.ubar i{position:absolute;left:0;top:0;bottom:0;border-radius:3px;background:linear-gradient(90deg,#3fb6cf,#8fe6f2)}
.ubar.spin i{width:34%!important;animation:ubar 1.25s ease-in-out infinite}@keyframes ubar{from{left:-34%}to{left:100%}}
.ubar.off{visibility:hidden}.warnc{color:var(--amber)}.okc{color:var(--green)}.badc{color:var(--red)}
/* step marks */
.um{position:relative;flex:none;width:30px;height:30px;border-radius:50%;display:grid;place-items:center;border:1.5px solid var(--line);color:var(--dim);background:var(--panel2)}
.um svg{width:16px;height:16px}.ustep b{font-weight:var(--w-strong);color:var(--muted)}
.ustep.now .um{border-color:rgba(91,209,230,.25);color:var(--cyan)}.ustep.now .um::after{content:"";position:absolute;inset:-1.5px;border-radius:50%;border:1.5px solid transparent;border-top-color:var(--cyan);border-right-color:var(--cyan);animation:csrspin 1s linear infinite}
.ustep.now b,.ustep.done b{color:var(--txt)}.ustep.done .um{border-color:var(--cyan);background:var(--tint-cyan);color:var(--cyan)}
.good .ustep.done .um{border-color:var(--green);color:var(--green);background:rgba(74,222,128,.10)}
.ustep.fail .um{border-color:var(--red);color:var(--red);background:rgba(255,84,104,.10)}.ustep.fail b{color:var(--red)}
.ustep.wait .um{border-color:var(--amber);color:var(--amber);background:var(--tint-amber)}.ustep.wait b{color:var(--txt)}
/* notes */
.un-item{position:relative;padding:0 0 0 16px;margin:0 0 11px;font-size:13.5px;line-height:1.5;color:var(--muted)}.un-item::before{content:"";position:absolute;left:1px;top:8px;width:5px;height:5px;border-radius:50%;background:var(--kc,var(--cyan))}
.un-item b{color:var(--txt);font-weight:var(--w-strong)}.un-item code{font-family:var(--font-mono);font-size:12.5px;color:var(--txt)}
.un-item .uv{font-family:var(--font-mono);font-size:11px;color:var(--dim);white-space:nowrap;margin-left:7px}
.kNew{--kc:var(--green)}.kImproved{--kc:var(--cyan)}.kFixed{--kc:var(--amber)}
.un-h{display:flex;align-items:baseline;gap:9px;font-size:16px;font-weight:var(--w-strong);margin:0;color:var(--txt)}.un-h i{font-style:normal;font-family:var(--font-mono);font-size:12px;color:var(--kc)}
.uscroll{overflow-y:auto}
.upanel.news .usteps,.upanel.news .ustat{visibility:hidden}.ureport{display:none}.bad .ureport{display:block}.bad .unotes{display:none!important}
.urow{display:flex;gap:14px;padding:16px 0;border-bottom:1px solid var(--line)}.urow:last-child{border:0}.urow svg{width:22px;height:22px;flex:none;color:var(--c,var(--muted));margin-top:1px}
.urow small{display:block;font-family:var(--font-mono);font-size:11px;letter-spacing:.12em;text-transform:uppercase;color:var(--dim);margin-bottom:5px}.urow b{display:block;font-size:16px;font-weight:var(--w-strong)}.urow p{margin:4px 0 0;font-size:13.5px;color:var(--muted);line-height:1.5}
/* ==== A: dialog ==== */
.upanel{left:50%;top:50%;width:980px;height:640px;margin:-320px 0 0 -490px;border-radius:20px;display:grid;grid-template-columns:350px 1fr;transform:translateY(10px) scale(.985);transition:transform .22s}
.uback.on .upanel{transform:none}
.uleft{padding:34px 30px 24px;display:flex;flex-direction:column;border-right:1px solid var(--glass-line);background:linear-gradient(180deg,rgba(91,209,230,.055),transparent 55%)}
.upanel.bad .uleft{background:linear-gradient(180deg,rgba(255,84,104,.06),transparent 55%)}.upanel.good .uleft{background:linear-gradient(180deg,rgba(74,222,128,.06),transparent 55%)}
.uver{font-size:58px;margin:12px 0 0 -3px;white-space:nowrap}.ufrom{height:20px;margin-top:12px;font-size:14px;color:var(--muted)}.ufrom b{color:var(--txt);font-weight:var(--w-strong)}.umeta{margin-top:7px}
.usteps{margin:26px 0 auto}.ustep{position:relative;display:flex;gap:14px;height:56px}.ustep:not(:last-child)::before{content:"";position:absolute;left:14.5px;top:30px;height:26px;width:1.5px;background:var(--line)}.ustep.done:not(:last-child)::before{background:var(--cyan)}.upanel.good .ustep.done:not(:last-child)::before{background:var(--green)}
.ustep b{display:block;font-size:14.5px;line-height:17px;margin-top:-1px}.ustep small{display:block;font-size:12.5px;color:var(--dim);line-height:17px;margin-top:1px;white-space:nowrap}.ustep.now small,.ustep.wait small{color:var(--muted)}
.uright{display:flex;flex-direction:column;min-width:0;min-height:0}
.unotes{display:flex;flex-direction:column;min-height:0;flex:1}.un-top{padding:30px 60px 16px 30px;display:flex;align-items:center;gap:18px;border-bottom:1px solid var(--glass-line)}.un-top h3{margin:0;font-size:19px;font-weight:var(--w-strong);white-space:nowrap}
.useg{display:flex;gap:2px;margin-left:auto;padding:3px;border-radius:10px;background:var(--track);border:1px solid var(--line)}.useg button{border:0;background:transparent;color:var(--muted);font:var(--w-strong) 12.5px var(--font-display);padding:6px 11px;border-radius:7px;cursor:pointer;white-space:nowrap}.useg button.on{background:var(--panel);color:var(--txt);box-shadow:0 0 0 1px var(--line)}.useg i{font-style:normal;color:var(--dim);margin-left:5px;font-weight:var(--w-strong)}
.uscroll{flex:1;padding:0 30px 20px}.un-h{position:sticky;top:0;padding:16px 0 10px;background:var(--panel2);background:color-mix(in srgb,var(--panel) 45%,var(--panel2));z-index:1}
.ureport{padding:74px 44px 0}
/* ---- settings ---- */
.uset{border:1px solid var(--line);border-radius:12px;background:var(--panel2);overflow:hidden;text-align:left}
.uset-top{display:flex;align-items:center;gap:18px;padding:18px 18px 18px 20px;background:linear-gradient(90deg,rgba(91,209,230,.09),transparent 70%)}.uset-top .uver{font-size:34px}.uset-top small{display:block;font-family:var(--font-mono);font-size:12px;color:var(--muted);margin-top:8px}
.uset-top .r{margin-left:auto;display:flex;gap:10px;align-items:center}.uset-top .mbtn{font-size:13px;min-height:40px;white-space:nowrap}
.uopts{display:grid;grid-template-columns:repeat(3,1fr);gap:12px;padding:4px 16px 16px}
.uopt{position:relative;text-align:left;font-family:inherit;color:var(--txt);cursor:pointer;padding:14px 14px 13px;border:1px solid var(--line);border-radius:12px;background:transparent;transition:.13s}.uopt:hover{border-color:var(--hover-line)}
.uopt b{display:flex;align-items:center;gap:9px;font-size:14.5px;font-weight:var(--w-strong)}.uopt b svg{width:18px;height:18px;color:var(--muted)}.uopt p{margin:7px 0 0;font-size:12.5px;line-height:1.45;color:var(--muted)}
.uopt::after{content:"";position:absolute;top:15px;right:14px;width:16px;height:16px;border-radius:50%;border:1.5px solid var(--hover-line);box-sizing:border-box}
.uopt.on{border-color:var(--cyan);background:var(--tint-cyan)}.uopt.on b svg{color:var(--cyan)}.uopt.on::after{border:5px solid var(--cyan)}
.ubeta{display:flex;align-items:center;gap:16px;padding:14px 18px 15px;border-top:1px solid var(--line)}.ubeta b{display:block;font-size:14.5px;font-weight:var(--w-strong)}.ubeta p{margin:3px 0 0;font-size:12.5px;color:var(--muted)}
.usw{margin-left:auto;flex:none;width:44px;height:24px;border-radius:12px;border:0;background:var(--line);position:relative;cursor:pointer;transition:.15s}.usw::after{content:"";position:absolute;left:3px;top:3px;width:18px;height:18px;border-radius:50%;background:var(--txt);transition:.15s}.usw.on{background:var(--cyan)}.usw.on::after{left:23px;background:#06121f}
/* ---- phone ---- */
@media(max-width:760px){
  .upanel{left:0;top:0;width:100%;height:100%;margin:0;border:0;border-radius:0;display:flex;flex-direction:column}
  .uleft{display:contents}.uhead{padding:22px 20px 14px;order:1;background:linear-gradient(180deg,rgba(91,209,230,.07),transparent)}.uver{font-size:44px;margin-top:8px}.ufrom{margin-top:9px;font-size:13.5px}
  .usteps{order:2;margin:0;padding:6px 12px 14px;display:grid;grid-template-columns:repeat(4,1fr);border-bottom:1px solid var(--glass-line)}.ustep{display:block;height:auto;text-align:center}.ustep .um{margin:0 auto 6px;z-index:1}.ustep small{display:none}.ustep b{font-size:12.5px}
  .ustep:not(:last-child)::before{left:calc(50% + 15px);right:calc(-50% + 15px);top:15px;width:auto;height:1.5px}
  .uright{order:3;flex:1}.un-top{padding:12px 16px;border:0}.un-top h3{display:none}.useg{margin:0;width:100%}.useg button{flex:1;padding:8px 2px}.uscroll{padding:0 20px 12px}.un-h{padding:8px 0 10px}.un-item{font-size:14px}
  .udock{order:4;padding:14px 20px 18px;border-top:1px solid var(--glass-line);background:var(--panel2)}.ureport{padding:10px 20px}
  .ustat{height:46px}
  .uopts{grid-template-columns:1fr}.uset-top{flex-wrap:wrap}
}
@media(prefers-reduced-motion:reduce){.ubar.spin i,.ustep.now .um::after{animation-duration:4s}}
.uentry{font-family:var(--font-display);height:48px}.side-foot{gap:9px}
.uopt{display:flex;flex-direction:column;justify-content:flex-start}.uopts{padding-top:16px}
.un-item{display:grid;grid-template-columns:1fr auto;gap:16px;margin-bottom:12px}.un-item .ut{display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden;cursor:pointer}.un-item.open .ut{-webkit-line-clamp:unset}
.un-item .uv{margin:2px 0 0}
@media(max-width:760px){.un-item{gap:10px}.un-item .uv{display:none}}
.uright{background:var(--panel2)}.un-h{background:var(--panel2)}
@media(max-width:760px){.ustat{height:54px}.uright{background:transparent}}
#updBox:empty{display:none}
.uempty{padding:40px 30px;color:var(--muted);font-size:14px}.uempty a{color:var(--cyan)}
.uset .uver{margin:0 0 0 -2px}
.upanel .umeta,.upanel .ufrom{min-height:15px}.upanel .umeta{height:15px}
.ustat .l em{font-style:normal;color:var(--txt)}.upanel .uver.long{font-size:34px;line-height:58px}
"""

UPDATE_JS = r"""
// ---- updates: sidebar row, dialog, settings. State comes from /api/status "updates".
(function(){
const sv=_SVG;
const I={dl:ICON.export, box:sv('<rect x="4" y="4" width="16" height="16" rx="2.5"/><path d="M12 7.5v7M9 12l3 3 3-3"/>'),
  shield:sv('<path d="M12 2.8l7.5 3v6c0 4.3-3.2 7.4-7.5 9.4-4.3-2-7.5-5.1-7.5-9.4v-6z"/><path d="M8.8 11.8l2.3 2.3 4.2-4.4"/>'),
  restart:sv('<path d="M19.5 12a7.5 7.5 0 11-2.3-5.4"/><path d="M19.8 3.6v4h-4"/>'), ok:sv('<path d="M5.5 12.6l4.2 4.2 8.8-9.6"/>'),
  x:sv('<path d="M7 7l10 10M17 7L7 17"/>'), pause:sv('<path d="M9 6.5v11M15 6.5v11"/>'), clock:sv('<circle cx="12" cy="12" r="8.2"/><path d="M12 7.5V12l3 2"/>'),
  win:'<svg viewBox="0 0 24 24" class="csr-ic"><path fill="#4f8ff7" d="M12 2.5V12H4.2C4 10.7 4 9 4 5.7 7 5.5 9.7 4.5 12 2.5z"/><path fill="#f5c84b" d="M12 2.5c2.3 2 5 3 8 3.2 0 3.3 0 5-.2 6.3H12z"/><path fill="#f5c84b" d="M4.2 12H12v9.5C7.8 19.5 5 16.4 4.2 12z"/><path fill="#4f8ff7" d="M19.8 12H12v9.5c4.2-2 7-5.1 7.8-9.5z"/></svg>'};
const STEPS=[['Download','dl'],['Verify','shield'],['Install','box'],['Restart','restart']], KINDS=['New in CSR','New in Kestrel','New','Improved','Fixed'], KTAB={'New in CSR':'CSR','New in Kestrel':'Kestrel'};
const T='todo',D='done',W='now',H='wait',F='fail', AWAY_MAX=240000;
let up=null, news=false, kind='All', notes=null, notesFor='', away=0, lost=false, fast=null, opened=false, el=null, was='';
const post=(p,b)=>fetch('/api/update/'+p,{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify(b||{})}).then(r=>r.json()).then(r=>{ if(r.updates) render(r.updates); return r; });
const base=v=>v.split('-')[0], beta=v=>v.includes('-');
const mb=n=>(n/1e6).toFixed(1);
const day=d=>{ const a=(d||'').split('-'); return a.length===3?+a[2]+' '+MON[a[1]-1]+' '+a[0]:''; };

// one entry per state: steps, texts under them, status line [icon, text, colour], bar, button [text, main, action, disabled], link [text, action]
function view(){
  const r=up.result, t=up.target, res=r&&up.phase==='idle'?r:null, cur=up.current;
  const to=res?res.to:(t?t.version:cur), from=res?res.from:cur, same=beta(to)&&beta(from)&&base(to)===base(from);
  const big=beta(to)?to.slice(base(to).length+1):to, old=same?from.slice(base(from).length+1):from;
  const v={to,from,big,old,s:[T,T,T,T],sub:[t&&t.size?mb(t.size)+' MB':'','SHA-256',old+' is kept','This page reconnects'],eb:t&&t.beta?'New Beta':'New Version',tone:'',bar:null,r:'',k:null};
  const safe=[I.shield,'Career data stays untouched','okc'], gh=['Download From GitHub','github'], data=['shield','Career Data','Safe','Nothing in it changed.','--green'];
  const fail=(s,sub,what,why,now)=>{ v.s=s; v.sub=Object.assign(v.sub,sub); v.tone='bad'; v.eb='Update Failed'; v.old_big=1; v.l=[I.ok,'Still on '+old,'okc']; v.b=['Try Again',1,'start']; v.k=gh;
    v.rep=[['x','What Happened',what,why,'--red'],['ok','Running Now',cur,now||'Nothing changed.','--green'],data]; };
  const X={
    nostart:()=>{ fail([D,D,T,F],{1:'SHA-256 matches',2:'Undone',3:big+' did not start'},big+' did not start.','It gave no answer. CSR put the old version back.','The old version is back.'); v.l[1]='Back on '+old; },
    selftest:()=>fail([D,F,T,T],{1:'Test start failed'},big+' does not start on this PC.','Nothing was installed.'),
    blocked:()=>fail([D,F,T,T],{1:'Blocked by Windows'},'Windows blocked '+big+'.','Look in Windows Security, Protection history.'),
    damaged:()=>fail([D,F,T,T],{1:'SHA-256 does not match'},'The download is damaged.','CSR deleted it. Nothing was installed.'),
    offline:()=>{ fail([F,T,T,T],{0:'Connection ended'},'The connection to GitHub ended.','What is downloaded stays.'); v.l=[ICON.warning,up.got?'Stopped at '+mb(up.got)+' MB':'GitHub did not answer','warnc']; },
    space:()=>fail([F,T,T,T],{0:'Disk is full'},'Not enough free space.','The update needs about 330 MB.'),
    declined:()=>{ fail([D,D,F,T],{1:'SHA-256 matches',2:'Prompt declined'},'The Windows prompt was declined.','CSR is in a folder that needs admin rights.'); v.l=[I.win,'Windows prompt declined','warnc']; },
    files:()=>fail([D,D,F,T],{1:'SHA-256 matches',2:'CSR.exe is locked'},'CSR.exe could not be replaced.','Another program may be using it.') };
  if(lost){ X.nostart(); v.old_big=0; v.eb='No Answer'; v.l=[ICON.warning,'CSR is not running','warnc']; v.b=['Try To Reconnect',1,'reconnect']; v.sub[2]=old+' kept'; v.sub[3]='No answer'; v.name='lost';
    v.rep=[['x','What Happened','CSR did not come back.','Start CSR.exe. This page reconnects by itself.','--red'],['box','Old Version','CSR-previous.exe','In the same folder.','--amber'],['shield','Career Data','Safe','A copy is in the data folder, before-update.','--green']]; return v; }
  if(news){ v.name='news'; v.eb='Installed'; v.big=beta(cur)?cur.slice(base(cur).length+1):cur; v.to=cur; v.from=''; v.l=['','','']; v.b=['Close',1,'close']; return v; }
  if(away||up.phase==='restart'){ v.name='restart'; v.eb='Updating'; v.s=[D,D,D,W]; v.sub[1]='SHA-256 matches'; v.sub[2]=old+' kept'; v.sub[3]='Waiting for '+big; v.l=['','CSR is restarting','']; v.bar='spin'; v.b=['This page reconnects',0,'',1];
    if(away) v.r=Math.floor((Date.now()-away)/60000)+':'+String(Math.floor((Date.now()-away)/1000)%60).padStart(2,'0'); return v; }
  if(res&&res.ok){ v.name='done'; v.tone='good'; v.eb='Updated'; v.s=[D,D,D,D]; v.sub=['Done','SHA-256 matches',old+' kept','Running']; v.l=[I.ok,'CSR is up to date','okc']; v.b=['Done',1,'done']; return v; }
  if(res){ v.name='failed'; (X[res.error]||X.nostart)(); if(!t) v.b=['Close',1,'done']; return v; }
  if(up.phase==='failed'){ v.name='failed'; (X[up.error]||X.files)(); return v; }
  if(!t){ v.name='none'; v.eb='Up To Date'; v.l=[I.ok,'CSR is up to date','okc']; v.b=['Close',1,'close']; return v; }
  const run=(s,sub,l,bar)=>{ v.eb='Updating'; v.s=s; v.sub=Object.assign(v.sub,sub); v.l=l; v.bar=bar; v.b=['Cancel',0,'cancel']; v.k=['Hide','close']; };
  v.name=up.phase;
  if(up.phase==='download'){ run([W,T,T,T],{0:'From GitHub'},['',mb(up.got)+' of '+mb(t.size||0)+' MB',''],Math.min(1,up.got/(t.size||1))); v.r=up.speed?(up.speed/1e6).toFixed(1)+' MB/s':''; }
  else if(up.phase==='verify') run([D,W,T,T],{1:'SHA-256 and a test start'},['',up.waiting==='scan'?'Waiting for the log scan':'Verifying',''],'spin');
  else if(up.phase==='prompt'){ run([D,D,H,T],{1:'SHA-256 matches',2:'Waiting for your answer'},[I.win,'Answer the Windows prompt','warnc'],'spin'); v.k=['Prompt hidden? Check the taskbar.','']; }
  else if(up.phase==='install'){ run([D,D,W,T],{1:'SHA-256 matches',2:'Replacing CSR.exe'},['','Installing',''],'spin'); v.b=['Installing…',0,'',1]; v.k=null; }
  else if(up.phase==='queued'){ v.eb='Waiting'; v.s=[H,T,T,T]; v.sub[0]='10 minutes after you quit'; v.l=[I.clock,'Starts after you play','warnc']; v.b=['Cancel',0,'cancel']; v.k=['Hide','close']; }
  else if(up.phase==='ready'){ v.eb='Ready'; v.s=[D,D,H,T]; v.sub[1]='SHA-256 matches'; v.sub[2]=t.admin?'Windows asks for admin rights':'When all CSR pages are closed'; v.l=[I.clock,'Ready to install','okc']; v.b=[t.admin?'Install':'Restart Now',1,'start',0,t.admin]; v.k=['Later','close']; }
  else if(!t.can){ v.name='manual'; v.l=safe; v.b=['Download From GitHub',1,'github']; v.k=['Not Now','close']; }
  else if(up.game){ v.name='game'; v.l=[ICON.ship,'Star Citizen is running','warnc']; v.b=['Update After Playing',1,'start']; v.k=['Not Now','close']; }
  else { v.name='available'; v.l=safe; v.b=['Update',1,'start',0,t.admin]; v.k=['Not Now','close']; if(t.admin) v.sub[2]='Windows asks for admin rights'; }
  return v;
}

function build(){
  el=document.createElement('div'); el.className='uback';
  el.innerHTML=`<div class="upanel" role="dialog" aria-modal="true" aria-label="CSR update"><button class="ux2" type="button" aria-label="Close">×</button>
   <div class="uleft"><div class="uhead"><div class="ueb"></div><div class="uver"></div><div class="ufrom"></div><div class="umeta"></div></div>
   <div class="usteps">${STEPS.map(s=>`<div class="ustep"><span class="um"></span><div><b>${s[0]}</b><small></small></div></div>`).join('')}</div>
   <div class="udock"><div class="ustat"><div class="l" role="status"><span></span><span></span></div><div class="ubar"><i></i></div></div><button class="ubtn" type="button"></button><button class="ulink" type="button"></button></div></div>
   <div class="uright"><div class="unotes"><div class="un-top"><h3>What's New</h3><div class="useg"></div></div><div class="uscroll"></div></div><div class="ureport"></div></div></div>`;
  document.body.append(el);
  el.querySelector('.ux2').onclick=close;
  el.onclick=e=>{ if(e.target===el) close(); };
  el.querySelector('.useg').onclick=e=>{ const b=e.target.closest('button'); if(b){ kind=b.dataset.k; list(); } };
  el.querySelector('.uscroll').onclick=e=>{ const i=e.target.closest('.un-item'); if(i) i.classList.toggle('open'); };
}
const total=k=>notes.reduce((a,n)=>a+((n.notes[k]||[]).length),0);
const text=i=>i.map(([k,t])=>k?`<${k==='b'?'b':'code'}>${esc(t)}</${k==='b'?'b':'code'}>`:esc(t)).join('');
function list(){
  const box=el.querySelector('.uscroll'), seg=el.querySelector('.useg'); notes=notes||[];
  const ks=KINDS.filter(total), all=ks.reduce((a,k)=>a+total(k),0); if(!ks.includes(kind)) kind='All';
  seg.style.visibility=ks.length>1?'':'hidden';
  seg.innerHTML=['All'].concat(ks).map(k=>`<button type="button" data-k="${k}" class="${k===kind?'on':''}">${KTAB[k]||k}<i>${k==='All'?all:total(k)}</i></button>`).join('');
  const many=notes.length>1, sh=v=>beta(v)?v.slice(base(v).length+1):v;
  box.innerHTML=all?ks.filter(k=>kind==='All'||k===kind).map(k=>`<section class="k${k.split(' ')[0]}"><h4 class="un-h">${k}<i>${total(k)}</i></h4>`+notes.map(n=>(n.notes[k]||[]).map(i=>`<div class="un-item"><span class="ut">${text(i)}</span>${many?`<span class="uv">${esc(sh(n.version))}</span>`:''}</div>`).join('')).join('')+'</section>').join('')
    :`<div class="uempty"><a href="https://github.com/archelium/csr/releases" target="_blank" rel="noopener">Release notes on GitHub</a></div>`;
  box.scrollTop=0;
}
function loadNotes(v){ const key=v.from+'>'+v.to; if(key===notesFor||away) return; notesFor=key;
  fetch('/api/update/notes'+(news?'?installed=1':'')).then(r=>r.json()).then(r=>{ notes=r.notes||[]; list(); }).catch(()=>{ notesFor=''; }); }

function paint(){
  if(!up) return; let v=view(); if(news){ news=false; const w=view(); news=true; row(w); settings(w); }else{ row(v); settings(v); } if(!el) return;
  const P=el.querySelector('.upanel'), q=s=>el.querySelector(s); P.classList.toggle('bad',v.tone==='bad'); P.classList.toggle('good',v.tone==='good'); P.classList.toggle('news',v.name==='news');
  q('.ueb').textContent=v.eb;
  q('.uver').textContent=v.old_big?v.old:v.big; q('.uver').classList.toggle('long',(v.old_big?v.old:v.big).length>9);
  q('.ufrom').innerHTML=v.old_big?`<b>${esc(v.big)}</b> not installed`:v.name==='none'?'':v.name==='news'?(beta(v.to)?'CSR '+esc(base(v.to)):''):(beta(v.to)?'CSR '+esc(base(v.to))+' · from ':'From ')+`<b>${esc(v.old)}</b>`;
  const t=up.target; q('.umeta').textContent=v.old_big?'Running now':v.name==='done'||v.name==='news'||!t?'':[day(t.date),t.size?mb(t.size)+' MB':'',t.beta&&t.count>1?t.count+' betas':''].filter(Boolean).join(' · ');
  el.querySelectorAll('.ustep').forEach((x,i)=>{ const s=v.s[i], c='ustep '+s; if(x.className!==c||!x.querySelector('.um').firstChild){ x.className=c; x.querySelector('.um').innerHTML=s===D?I.ok:s===F?I.x:s===H?I.pause:I[STEPS[i][1]]; }
    x.querySelector('small').textContent=v.sub[i]||''; });
  const L=el.querySelectorAll('.ustat .l span'), bar=q('.ubar'), sig=v.name+v.l[1];
  L[0].className=v.l[2]; L[0].innerHTML=v.l[0]+'<em>'+esc(v.l[1])+'</em>'; L[1].textContent=v.r;
  bar.className='ubar'+(v.bar==='spin'?' spin':v.bar==null?' off':''); if(v.bar!=='spin') bar.firstChild.style.width=((v.bar||0)*100)+'%';
  const b=q('.ubtn'), k=q('.ulink'), bs=v.b.join('|'); if(b.dataset.s!==bs){ b.dataset.s=bs; b.className='ubtn'+(v.b[1]?' go':''); b.innerHTML=(v.b[4]?I.win:'')+esc(v.b[0]); b.disabled=!!v.b[3]; }
  b.onclick=()=>act(v.b[2]); k.textContent=v.k?v.k[0]:''; k.style.visibility=v.k?'':'hidden'; k.onclick=()=>act(v.k&&v.k[1]);
  if(v.rep&&was!==sig) q('.ureport').innerHTML=v.rep.map(r=>`<div class="urow" style="--c:var(${r[4]})">${I[r[0]]}<div><small>${r[1]}</small><b>${esc(r[2])}</b><p>${esc(r[3])}</p></div></div>`).join('');
  was=sig; if(el.classList.contains('on')&&!v.rep) loadNotes(v);
}
function act(a){
  if(a==='start'){ if(up.result) up.result=null; post('start').then(r=>{ if(!r.ok) post('check'); }).catch(()=>{}); }
  else if(a==='cancel') post('cancel').catch(()=>{});
  else if(a==='done'){ close(); }
  else if(a==='close') close();
  else if(a==='github') window.open(up.target?up.target.url:'https://github.com/archelium/csr/releases','_blank','noopener');
  else if(a==='reconnect'){ lost=false; away=Date.now(); watch(); paint(); }
}
function open(){ if(!up) return; if(!el) build(); if(!el.classList.contains('on')) popFocus('uBack',true); el.classList.add('on'); paint(); el.querySelector('.ubtn').focus({preventScroll:true}); }
function close(){ if(el&&el.classList.contains('on')){ el.classList.remove('on'); popFocus('uBack',false); } if(news){ news=false; notesFor=''; paint(); return; } if(up&&up.result&&!away){ up.result=null; post('seen').catch(()=>{}); } }
document.addEventListener('keydown',e=>{ if(e.key==='Escape'&&el&&el.classList.contains('on')) close(); });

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
      setStatus(lost?'offline':'busy',lost?undefined:'Restarting…'); paint(); });
  },700);
}
function render(u){
  up=u; window.CSR_UPDATES=u;
  const busy=/download|verify|prompt|install|restart/.test(u.phase)||away||lost;
  if(busy) watch(); else if(fast){ clearInterval(fast); fast=null; }
  paint();
  if(u.result&&!opened){ opened=true; open(); }          // What's New, or what went wrong, once
}
window.renderUpdates=u=>{ if(u&&u.phase&&!away&&!lost) render(u); };

// ---- sidebar row, an icon where the sidebar is narrow
const box=$('#updBox'), en=document.createElement('button'), rail=document.createElement('button');
en.type=rail.type='button'; en.className='uentry gone'; en.innerHTML='<span class="ue-i"></span><span><b></b><small></small></span><span class="ue-c">'+ICON.next+'</span><span class="ue-p"><i></i></span>';
rail.id='uRail'; rail.className='gone'; en.onclick=rail.onclick=open; if(box) box.append(en); $('#side .s-foot').prepend(rail);
function row(v){
  const pc=Math.round((typeof v.bar==='number'?v.bar:0)*100), n=up.target&&up.target.beta?up.target.count:0;
  const m={none:['','','','gone'],done:['','','','gone'],download:['Downloading',pc+' % · '+v.big,I.dl,'run'],verify:['Updating',v.big,I.shield,''],install:['Updating',v.big,I.restart,''],restart:['Restarting',v.big,I.restart,''],
    prompt:['Windows Prompt',v.big,I.box,'warn'],queued:['After You Play',v.big,I.clock,''],ready:['Ready To Install',v.big,I.box,''],failed:['Update Failed','Running '+v.old,ICON.warning,'warn'],lost:['No Answer','CSR is not running',ICON.warning,'warn']}[v.name]
    ||['Update Available',n>1?n+' new betas':v.big,I.dl,''];
  en.className='uentry '+m[3]; en.querySelector('b').textContent=m[0]; en.querySelector('small').textContent=m[1];
  if(en.dataset.i!==v.name){ en.dataset.i=v.name; en.querySelector('.ue-i').innerHTML=m[2]; rail.innerHTML=m[2]; }
  en.querySelector('.ue-p i').style.width=pc+'%'; rail.className=m[3]==='gone'?'gone':''; rail.title=m[0]; rail.setAttribute('aria-label',m[0]);
}

// ---- Settings > Updates
const sec=document.createElement('div'); sec.id='uSet'; let chk='';
sec.innerHTML=`<div class="uset"><div class="uset-top"><div><div class="uver"></div><small id="uChk"></small></div><div class="r"><button class="mbtn ghost" id="uNews" type="button">What's New</button><button class="mbtn ghost" id="uNow" type="button">Check Now</button><button class="mbtn go" id="uSee" type="button">See Update</button></div></div>
<div class="uopts" role="radiogroup" aria-label="New versions">${[['ask','Ask First',ICON.bell,'CSR shows new versions. You click Update.'],['auto','Automatic',ICON.refresh,'Installs after you play, with no CSR page open.'],['off','Off',ICON.no,'No checks, no downloads.']].map(o=>`<button class="uopt" type="button" role="radio" data-m="${o[0]}"><b>${o[2]}${o[1]}</b><p>${o[3]}</p></button>`).join('')}</div>
<div class="ubeta"><div><b>Include Betas</b><p id="uBt"></p></div><button class="usw" type="button" role="switch" aria-label="Include Betas"></button></div></div>`;
document.querySelector('#set-updates').append(sec);
sec.querySelectorAll('.uopt').forEach(o=>o.onclick=()=>set({mode:o.dataset.m}));
sec.querySelector('.usw').onclick=()=>set({betas:!up.betas});
const set=b=>{ chk=''; post('settings',b).then(r=>{ if(!r.ok){ chk='Could not save'; paint(); } }).catch(()=>{}); };
$('#uNews').onclick=()=>{ modal('dataModal',false); news=true; notesFor=''; open(); };
$('#uSee').onclick=()=>{ modal('dataModal',false); open(); };
$('#uNow').onclick=()=>{ chk='Checking…'; paint(); post('check').then(r=>{ chk=!r.ok?'GitHub did not answer':!up.target?(up.mode==='off'?'Checked':'Up to date'):up.target.version+' available'; paint(); }).catch(()=>{ chk='CSR did not answer'; paint(); }); };
function settings(v){
  const q=s=>sec.querySelector(s); q('.uver').textContent=up.current;
  const c=up.checked?new Date(up.checked*1000):null, now=new Date();
  q('#uChk').textContent=chk||(c?'Last check '+(c.toDateString()===now.toDateString()?'today':c.getDate()+' '+MON[c.getMonth()])+', '+String(c.getHours()).padStart(2,'0')+':'+String(c.getMinutes()).padStart(2,'0'):'Not checked yet');
  $('#uSee').style.display=/none|done/.test(v.name)?'none':'';
  sec.querySelectorAll('.uopt').forEach(o=>{ const on=o.dataset.m===up.mode; o.classList.toggle('on',on); o.setAttribute('aria-checked',on); });
  q('.usw').classList.toggle('on',up.betas); q('.usw').setAttribute('aria-checked',up.betas);
  $('#uBt').textContent=up.betas?'New features first, almost daily.':beta(up.current)?'You stay on this beta until '+base(up.current)+' is out.':'Finished versions only.';
}
})();
"""
