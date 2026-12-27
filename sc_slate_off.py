"""Kestrel's MAIN while you are off a server: status, the system map with your last position, the last session,
and the new server's stats while joining. Part of /live/main.js. What is shown comes from sc_off.py (MODEL.off)."""

OFF_CSS = r"""
/* ===== off a server: the same frame, other contents ===== */
#ost,#onm,#ofl,#oyou,#opin,#odk{display:none}.off :is(#num,#tabs,#cvb,#list,#det,#zoom,#cap,#ban,#you,#pin,#deck,#fl,#more){display:none!important}.off #view::after{display:none}.off #ov{pointer-events:none}
.off #ofl{display:flex}.off :is(#oyou,#opin,#ost,#onm){display:block}.off #odk{display:grid}
#ofl{grid-area:fl;background:var(--panel);border-radius:7px;box-shadow:var(--edge);flex-direction:column;min-height:0;min-width:0;overflow:hidden}#ofl h3{margin:0;font-weight:600;font-size:12px;letter-spacing:.1em;color:var(--lb);display:flex;justify-content:space-between;align-items:center;line-height:16px;white-space:nowrap}#ofl>div{padding:9px 14px}#ofl>div+div{box-shadow:var(--groove)}
#oyou{grid-area:you}#opin{grid-area:pin}#odk{grid-area:deck}.wmk{font-weight:700;letter-spacing:0;color:var(--t2)}
#ost{position:absolute;z-index:3;left:16px;top:13px;pointer-events:none}#ost i{display:flex;align-items:center;gap:6px;font-weight:600;font-size:12px;line-height:16px;letter-spacing:.1em;color:var(--lb)}#ost i .ic{width:15px;height:15px}#ost>b{display:block;font-size:38px;line-height:42px;font-weight:700;letter-spacing:.01em;margin:2px 0 8px;white-space:nowrap}#ost>b.r{color:var(--rd)}#ost>b.a{color:var(--am)}
#ost>div{display:flex;gap:18px}#ost>div span{font-size:20px;line-height:24px;font-weight:700;font-variant-numeric:tabular-nums;white-space:nowrap}#ost>div i{font-size:10.5px;line-height:14px;letter-spacing:.08em}#ost>div>span:first-child{min-width:62px}
#onm{position:absolute;z-index:3;right:16px;top:14px;text-align:right;pointer-events:none;max-width:56%}#onm i{font-size:12px;line-height:16px;font-weight:600;letter-spacing:.1em;color:var(--lb);display:block}#onm b{display:block;font-size:24px;line-height:30px;color:var(--t2);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}#onm small{display:block;font-size:13px;line-height:17px;font-weight:600;color:var(--lb)}
/* last session */
.okv{display:grid;grid-template-columns:auto minmax(0,1fr);font-size:13.5px;line-height:21px;color:var(--lb);font-weight:600;margin-top:6px}.okv b{text-align:right;color:var(--tx);font-variant-numeric:tabular-nums;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.otl{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:6px}.otl.t3{grid-template-columns:repeat(3,minmax(0,1fr))}.otl span{height:46px;border-radius:4px;background:#07090b;box-shadow:var(--well);text-align:center;padding-top:5px;white-space:nowrap}.otl i{display:block;font-size:10px;font-weight:600;letter-spacing:.04em;color:var(--lb);line-height:12px}.otl b{font-size:20px;line-height:22px;font-variant-numeric:tabular-nums}.otl.t3 b{font-size:17px}.otl u{text-decoration:none;font-size:9.5px;font-weight:600;color:var(--lb);margin-left:2px}.otl .a1{color:var(--am)}.otl .r1{color:var(--rd)}
.otp{flex:1;min-height:0;position:relative;padding:0!important;background:#0b0d10;box-shadow:inset 0 3px 7px #000b,inset 0 0 0 1px #000!important}.otp canvas{position:absolute;inset:0;width:100%;height:100%}
/* the server while joining */
.og2{display:grid;grid-template-columns:1fr 1fr;gap:12px;margin-top:9px;text-align:center}.og2 svg{width:100%;max-width:136px;height:auto;display:block;margin:0 auto}.og2 .ndl{transform-origin:50px 50px;transition:transform .5s ease-out,opacity .5s}.og2 b{display:block;font-size:28px;line-height:30px;height:30px;white-space:nowrap;font-variant-numeric:tabular-nums;margin-top:5px}.og2 b.a1{color:var(--am)}.og2 b.r1{color:var(--rd)}.og2 i{font-size:11px;letter-spacing:.09em;font-weight:600;color:var(--lb)}.og2 u{text-decoration:none;font-size:11px;font-weight:600;color:var(--lb);margin-left:3px}
/* from the game to the player: five lamps, what is between two of them is lit once both are through */
#odk{border-radius:7px;background:linear-gradient(180deg,#07090a,#0d1013);box-shadow:inset 0 3px 7px #000,inset 0 0 0 1px #000,0 1px 0 #ffffff1c;padding:8px;grid-template-rows:minmax(0,1fr) 24px;gap:7px;min-width:0}
.osq{display:grid;grid-template-columns:repeat(5,minmax(0,1fr))}.osg{position:relative;display:grid;grid-template-columns:40px minmax(0,1fr);grid-template-rows:1fr 1fr;column-gap:10px;padding:8px 6px 8px 12px;align-items:center;min-width:0}.osg+.osg::before{content:"";position:absolute;left:-11px;width:16px;top:50%;height:5px;margin-top:-3px;border-radius:2px;background:#050607;box-shadow:inset 0 1px 1px #000,0 1px 0 #ffffff22}.osg.g+:is(.osg.g,.osg.w)::before{background:#62f0a2;box-shadow:0 0 7px 1px #4fe08f80}.osg.g+.osg.r::before{background:repeating-linear-gradient(90deg,#ff4d5c 0 5px,#200 5px 9px)}
.osg .wl{grid-row:1/3;width:40px;height:40px;display:grid;place-items:center;border-radius:50%;background:#090b0d;box-shadow:var(--well),0 0 0 2px #1c2126;color:#59636d}.osg .wl .ic{width:23px;height:23px}.osg b{align-self:end;font-size:12px;letter-spacing:.07em;color:#7a858f;line-height:15px}.osg small{align-self:start;font-size:13px;line-height:17px;font-weight:600;color:#7a858f;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.osg:is(.g,.w,.r,.a) b{color:var(--t2)}.osg:is(.g,.w) small{color:var(--tx)}.osg.r small{color:var(--rd)}.osg.a small{color:var(--am)}.osg.g .wl{color:#7df0b0;background:radial-gradient(circle at 50% 40%,#1d4a33,#0a120e 72%);box-shadow:var(--well),0 0 0 2px #2f9d63,0 0 12px #4fe08f40}.osg.w .wl{color:#fff;background:radial-gradient(circle at 50% 40%,#59636d,#12161a 72%);box-shadow:var(--well),0 0 0 2px #dfe8f0,0 0 14px #cfdce880}.osg.r .wl{color:#fff;background:radial-gradient(circle at 50% 40%,#f8414f,#5a0912 85%);box-shadow:var(--well),0 0 0 2px #ff4d5c,0 0 14px #ff3b4a80}.osg.a .wl{color:#1c1000;background:radial-gradient(circle at 50% 40%,#ffd488,#b86a08 85%);box-shadow:var(--well),0 0 0 2px #ffb347,0 0 14px #ffae3a70}
.oldb{display:grid;grid-template-columns:auto minmax(0,1fr) auto;gap:12px;align-items:center;padding:0 8px;font-size:12px;font-weight:600;color:var(--lb);letter-spacing:.05em;white-space:nowrap}.oldb b{display:inline-block;color:var(--tx);font-variant-numeric:tabular-nums;letter-spacing:0;font-size:14px}.oldb #olt{min-width:38px}.oldb #oty{min-width:56px;text-align:right}.oldb .bar{margin-bottom:3px}.oldb .bar u{right:auto;background:#4fe08f2e;border:0;box-shadow:-2px 0 0 #4fe08f,2px 0 0 #4fe08f;opacity:.45}.oldb.on .bar u{opacity:1}
/* last ship, last contract */
.osh{display:grid;grid-template-columns:96px minmax(0,1fr);gap:14px;height:100%}.osh>span{position:relative;min-height:0;min-width:0;display:grid;place-items:center;color:#59636d}.osh>span .ic{width:44px;height:44px}.osh canvas{position:absolute;inset:0;width:100%;height:100%}.osh h3{margin-bottom:3px}.osh h3 b{color:var(--tx);font-size:14px;letter-spacing:0;margin:0 auto 0 10px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.osh .of{display:grid;grid-template-columns:44px minmax(0,1fr) 46px;gap:8px;align-items:center;height:22px;font-size:12px;font-weight:600;color:var(--lb)}.osh .of b{text-align:right;font-size:14px;color:var(--t2);font-variant-numeric:tabular-nums;white-space:nowrap}.osh .bar i{opacity:.75}
#opin .ti{font-size:17px;font-weight:600;line-height:24px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;margin-top:3px}#opin .ti.d{color:var(--lb)}#opin .ob{display:flex;gap:9px;align-items:center;font-size:13.5px;color:var(--t2);height:24px;white-space:nowrap;overflow:hidden}#opin .ob::before{content:"";width:15px;height:15px;border-radius:3px;background:#07090b;box-shadow:var(--well);flex:none;margin-left:1px}
/* Xeneon Edge */
.edge.off #mn{grid-template-columns:minmax(0,1fr) 420px 474px;grid-template-rows:minmax(0,1fr) 122px;grid-template-areas:"sc fl you" "deck fl pin"}.edge.off #oyou{padding:12px 16px}.edge .osh{display:flex;flex-direction:column;gap:10px}.edge .osh>span{order:2;flex:1}.edge .osh>div{flex:none}.edge .osh .of{height:27px}.edge .og2 svg{max-width:112px}
/* upright */
.port #ofl{display:none}.port.off #ofl{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1.12fr);grid-template-rows:auto minmax(0,1fr)}.port #ofl>.otp{grid-column:2;grid-row:1/3}.port #ofl>div+div{box-shadow:none}.port .osh{grid-template-columns:70px minmax(0,1fr);gap:10px}.port .osh .of{grid-template-columns:36px minmax(0,1fr) 42px;height:20px}.port .osg{column-gap:8px;padding:8px 2px 8px 10px}
.tall .otl:not(.t3){grid-template-columns:repeat(2,minmax(0,1fr))}.tall #ost>b{font-size:30px;line-height:36px}.tall #onm{top:124px;left:16px;right:auto;text-align:left;max-width:92%}.tall .osq{grid-template-columns:minmax(0,1fr)}.tall .osg{padding:2px 8px;grid-template-columns:32px minmax(0,1fr)}.tall .osg .wl{width:32px;height:32px}.tall .osg .wl .ic{width:18px;height:18px}.tall .osg+.osg::before{left:26px;top:-3px;width:5px;height:6px;margin:0}
/* phone: a status panel in place of the picture */
.ph.off #sc{height:112px;background:var(--panel);box-shadow:var(--edge)}.ph.off #sc::after,.ph.off #view{display:none}.ph #ost{left:13px;top:10px}.ph #ost>b{font-size:30px;line-height:36px;margin-bottom:5px}.ph #onm{right:12px;top:10px;max-width:59%}.ph #onm b{font-size:15px;line-height:21px;margin-top:7px}.ph.off #ofl{display:contents}.ph #ofl>*{order:4;background:var(--panel);border-radius:7px;box-shadow:var(--edge)!important}.ph #ofl>.otp{height:250px;background:#0b0d10}.ph.jn #ofl>*{order:2}.ph #odk{order:1;grid-template-rows:auto 24px}.ph #oyou{order:3;height:112px}.ph #opin{order:3;min-height:84px}
.ph .osg{grid-template-columns:minmax(0,1fr);grid-template-rows:42px 15px 14px;justify-items:center;padding:4px 0}.ph .osg .wl{grid-row:auto;width:36px;height:36px;position:relative;z-index:1}.ph .osg b{font-size:10.5px}.ph .osg small{font-size:10px;line-height:14px;max-width:100%}.ph .osg+.osg::before{left:-18px;width:36px;top:22px}
.phl.off #mn{grid-template-columns:minmax(0,1fr) minmax(0,1fr)}.phl.off #sc{grid-row:auto;min-height:0;height:112px}
@media (prefers-reduced-motion:reduce){.og2 .ndl{transition:none}}
"""

OFF_MODEL_JS = r"""
/* ---------- off a server, plain rules ---------- */
/* pub_euw1b_13459838_140 -> EUW1B 140 */
function offShard(s) { const m = /^pub_([a-z0-9]+)_\d+_(\w+)$/i.exec(s || ''); return m ? (m[1] + ' ' + m[2]).toUpperCase() : s ? String(s).toUpperCase() : null; }
/* "calm_seas" -> Calm Seas */
function offName(s) { return s ? String(s).split(/[_\s]+/).filter(Boolean).map(w => w[0].toUpperCase() + w.slice(1).toLowerCase()).join(' ') : null; }
/* 3:12, 1:03:12, from a day on 2 d 4 h */
function offSpan(s) {
  if (s == null || !isFinite(s)) return '—';
  s = Math.max(0, Math.floor(s)); const p = n => String(n).padStart(2, '0');
  if (s >= 86400) return Math.floor(s / 86400) + ' d ' + Math.floor(s % 86400 / 3600) + ' h';
  return (s >= 3600 ? Math.floor(s / 3600) + ':' : '') + p(Math.floor(s % 3600 / 60)) + ':' + p(s % 60);
}
const offHours = s => s == null ? '—' : s >= 3600 ? Math.floor(s / 3600) + ' h ' + String(Math.floor(s % 3600 / 60)).padStart(2, '0') + ' min' : Math.floor(s / 60) + ' min';
/* what it says at the top: [title, class, [label, value]] */
function offTitle(o) {
  const why = {port: 'Telemetry Off', pass: 'Telemetry Off', schema: 'Unknown Build', other: 'Second CSR'}[o.reason];
  return {closed: ['GAME CLOSED', ''], csr: ['NO CSR LINK', 'r'], nodata: ['NO TELEMETRY', 'a', why && ['CAUSE', why.toUpperCase()]], menu: ['MAIN MENU', ''], join: ['JOINING', ''], in: ['ON SERVER', ''],
          lost: [o.failed ? 'JOIN FAILED' : 'CONNECTION LOST', 'r', o.cause && ['CAUSE', o.cause.toUpperCase()]]}[o.st];
}
/* the five lamps: [text, light]. g through, w working on it, a warning, r failed. actor: the player is there already */
function offSeq(o, actor) {
  const s = o.st, sv = offShard(o.shard), run = ['RUNNING', 'g'], rec = ['RECEIVING', 'g'], no = ['—', ''];
  if (s === 'closed') return [['NOT RUNNING', ''], ['NO DATA', ''], no, no, no];
  if (s === 'csr') return [no, ['NO CSR', 'r'], no, no, no];
  if (s === 'nodata') return [run, ['NO DATA', 'a'], no, no, no];
  if (s === 'lost') return [run, rec, [(o.cause || 'LOST').toUpperCase(), 'r'], no, no];
  if (s === 'in') return [run, rec, [sv || 'JOINED', 'g'], ['LOADED', 'g'], ['SPAWNED', 'g']];
  if (s === 'join') return sv ? [run, rec, [sv, 'g'], actor ? ['LOADED', 'g'] : ['LOADING', 'w'], actor ? ['SPAWNING', 'w'] : ['STANDBY', '']] : [run, rec, ['JOINING', 'w'], no, no];
  return [run, rec, ['NOT JOINED', ''], no, no];
}
/* the load bar in %: [fill, from, to of the usual range, over it] */
function offLoad(load, s) {
  const top = Math.max(60, load ? load[1] * 1.05 : 0), p = v => Math.max(0, Math.min(100, v / top * 100));
  return [s == null ? 0 : p(s), load ? p(load[0]) : 0, load ? p(load[1]) : 0, !!load && s != null && s > load[1]];
}
/* time marks of the tape: a step that leaves nine of them at most. [seconds, a full one] */
function offTicks(a, b, zone) {
  const S = [300, 900, 1800, 3600, 7200, 14400, 43200, 86400], st = S.find(x => (b - a) / x <= 9) || 86400, z = zone || 0, L = [];
  for (let t = Math.ceil((a + z) / (st / 4)) * (st / 4); t <= b + z; t += st / 4) L.push([t - z, t % st === 0]);
  return L;
}
/* no more events than lines fit: the least important kinds go first, the oldest of them */
function offPick(ev, n) {
  const L = ev.slice();
  for (const k of ['bp', 'kill', 'open', 'done', 'failed', 'death']) while (L.length > n) { const i = L.findIndex(e => e.k === k); if (i < 0) break; L.splice(i, 1); }
  return L;
}
/* one value of the join for the curves. A new join starts over. Only once the stream is on the new server */
function offSample(J, o, net, now) {
  if (!J || Math.abs(J.t0 - (now - o.age)) > 5) J = {t0: now - o.age, L: []};
  const t = now - J.t0, l = J.L[J.L.length - 1];
  if (net && /^pub_/.test(net.shard || '') && net.shard === o.shard && (!l || t - l.t >= .9)) J.L.push({t: t, p: net.ping, f: net.sfps});
  return J;
}
if (typeof module !== 'undefined') module.exports = {offShard, offName, offSpan, offHours, offTitle, offSeq, offLoad, offTicks, offPick, offSample};
"""

OFF_JS = r"""
/* ---------- off a server ---------- */
const OFF={o:null,on:false,at:0,hold:0,J:null,end:null,k:'',pg:''},OFF_HOLD=3000,OSI=['i-power','i-ping','x-net','x-sys','x-body'],OSN=['GAME','LINK','SERVER','WORLD','PLAYER'];
{const mk=(p,t,i,c)=>{const e=document.createElement(t);e.id=i;if(c)e.className=c;Q(p).append(e)};mk('#sc','div','ost');mk('#sc','div','onm');mk('#mn','section','ofl');mk('#mn','section','oyou','cd');mk('#mn','section','opin','cd');mk('#mn','section','odk');
 Q('#ost').innerHTML=`<i>${ic('x-net')}STATUS</i><b></b><div><span><i>ELAPSED</i><em id="oel"></em></span><span id="owh"></span></div>`;
 Q('#odk').innerHTML=`<div class="osq">${OSN.map((n,i)=>`<div class="osg"><span class="wl">${ic(OSI[i])}</span><b>${n}</b><small></small></div>`).join('')}</div><div class="oldb"><span>LOAD TIME <b id="olt"></b></span><div class="bar"><i></i><u></u></div><span>TYPICAL <b id="oty"></b></span></div>`;
 Q('#oyou').innerHTML=`<div class="osh"><span>${ic('x-ship')}<canvas></canvas></span><div><h3><em>LAST SHIP</em><b></b><span class="wmk"></span></h3>${['HULL','H₂','QT'].map(n=>`<div class="of"><span>${n}</span><div class="bar"><i></i></div><b></b></div>`).join('')}</div></div>`;
 RT.addEventListener('pointerdown',()=>{if(OFF.hold)OFF.hold=1})}
/* a day and time on this device's clock, the day only when it is not today */
const oTime=t=>{if(!t)return'—';const d=new Date(t*1000),h=String(d.getHours()).padStart(2,'0')+':'+String(d.getMinutes()).padStart(2,'0');return d.toDateString()===new Date().toDateString()?h:d.getDate()+' '+d.toLocaleString('en-US',{month:'short'})+' '+h};
/* true while this page is up. After a join the server stays for three seconds, a tap ends it */
function offStep(now){const o=MODEL.off,was=OFF.o;if(o){const at=(o.got||now)-o.age*1000;if(!was||was.st!==o.st||Math.abs(at-OFF.at)>2500)OFF.at=at;OFF.o=o;OFF.hold=0;OFF.end=null;if(o.st==='join')OFF.J=offSample(OFF.J,{shard:o.shard,age:(now-OFF.at)/1000},MODEL.net,now/1000)}
 else if(was){if(!OFF.hold){if(was.st==='join'&&MODEL.live){OFF.hold=now+OFF_HOLD;OFF.end=now;OFF.o=Object.assign({},was,{st:'in'})}else OFF.o=null}else if(now>=OFF.hold){OFF.o=null;OFF.hold=0}else OFF.J=offSample(OFF.J,{shard:was.shard,age:(now-OFF.at)/1000},MODEL.net,now/1000)}
 const on=!!OFF.o;if(on!==OFF.on){OFF.on=on;RTC.toggle('off',on);app.classList.toggle('offs',on);for(const c of['foot','life','out','br','cv','hd','insp'])RTC.remove(c);OFF.k=OFF.pg='';if(on){S.zoom=1;CV.on=false;app.classList.remove('pip');hide(PIPS,true);hide(MAP,true)}else{S.br=null;S.few=false;S.sel=null;S.ship0=null;S.route=null;LEFT=0;WAS=null;LAYK=''}lay();offTop();try{threat()}catch(e){}}
 RTC.toggle('jn',on&&(OFF.o.st==='join'||OFF.o.st==='in'));return on}
/* the top bar says it too, in place of where you are */
function offTop(){window.KOFF=OFF.o?{t:offTitle(OFF.o)[0],c:offTitle(OFF.o)[1]}:null}
/* what the scene is asked for: the system from above with your last position */
function offFeed(o){const pl=(o.last||{}).place,sys=pl&&STARMAP[pl.sys]?pl.sys:pl?Object.keys(STARMAP).find(k=>ent(k,pl.n))||HERE.sys:HERE.sys,e=pl&&ent(sys,pl.n);Object.assign(S,{br:'system',sys,sc:[0,0],sz:1,sel:null,at:e?e[0]:null,to:null,pin:{},few:true,foot:false,eva:false,life:'ok',cv:0,mis:false,q:false,view:'ground'})}
const oKeep=(w,h)=>{const v=Q('#view').getBoundingClientRect(),z=SCALE_;return['#ost','#onm'].map(q=>Q(q).getBoundingClientRect()).filter(r=>r.width).map(r=>[(r.left-v.left)/z-10,(r.top-v.top)/z-8,(r.right-v.left)/z+10,(r.bottom-v.top)/z+6])};
function offView(now){const o=OFF.o,T=offTitle(o),J=o.st==='join'||o.st==='in',s=((OFF.end||now)-OFF.at)/1000,L=o.last,b=Q('#ost>b');offFeed(o);offTop();
 put(b,T[0]);b.className=T[1];put(Q('#oel'),offSpan(o.st==='closed'&&!o.age&&!L?null:s));put(Q('#owh'),T[2]?`<i>${T[2][0]}</i>${esc(T[2][1])}`:'');
 const pl=L&&L.place;put(Q('#onm'),J?`<i>SERVER</i><b>${esc(offName(o.name)||offShard(o.shard)||'—')}</b><small>${o.shard?(o.name?offShard(o.shard)+' · ':'')+(offName(netRegion(o.shard))||'').replace(/^Us /,'US '):'&nbsp;'}</small>`:`<i>LAST POSITION</i><b>${pl?esc(pl.n):'—'}</b><small>${pl?(SYSN[pl.sys]?offName(SYSN[pl.sys])+' · ':'')+oTime(pl.t):'&nbsp;'}</small>`);
 const q=offSeq(o,!!((LASTP||{}).snapshot||{}).actor);[...Q('.osq').children].forEach((e,i)=>{const c='osg '+q[i][1];if(e.className!==c)e.className=c;put(e.lastChild,esc(q[i][0]))});
 const ld=offLoad(o.load,J?s:null),br=Q('.oldb .bar');Q('.oldb').classList.toggle('on',J);put(Q('#olt'),J?offSpan(s):'—');put(Q('#oty'),o.load?o.load[0]+'–'+o.load[1]+' s':'—');cls(br,'a',ld[3]);st(br.firstChild,'width',ld[0].toFixed(1)+'%');st(br.lastChild,'left',ld[1].toFixed(1)+'%');st(br.lastChild,'width',(ld[2]-ld[1]).toFixed(1)+'%');
 offShip();offContract(o);J?offServer(o):offSession(o);if(!D3()&&!phone)offMap(o)}
function offContract(o){const L=o.last,C=(L&&L.open)||[],kept=L&&L.code&&L.cause,c=C[0];put(Q('#opin'),`<h3><em>${ic('i-contract')}${kept?'OPEN':'LAST'} CONTRACT${C.length>1?'S':''}</em><span class="wmk">${C.length>1?C.length:c&&kept?offShard(L.shard):c?oTime(c.t):''}</span></h3><div class="ti${c?'':' d'}">${c?esc(c.n):'None'}</div>${c&&c.o?`<div class="ob">${esc(c.o)}</div>`:''}`)}
function offShip(){const P=LASTSHIP,k=P.seen?P.cls:null,e=Q('.osh'),h=e.querySelector('h3'),V=[P.hull,P.h2,P.qt];put(h.children[1],k?esc((SHIPS[k]||{}).short||shipNameOf(k)):'—');put(h.children[2],k&&P.t?oTime(P.t/1000):'');e.querySelectorAll('.of').forEach((r,i)=>{const v=k?V[i]:null;st(r.children[1].firstChild,'width',(v==null?0:cl2(v,0,100))+'%');put(r.lastChild,v==null?'—':Math.round(v)+' %')});
 const cv=e.querySelector('canvas'),w=cv.clientWidth,hh=cv.clientHeight,m=k&&posed(k,1),key=[k,!!m,w,hh].join();if(cv._k===key||!w)return;cv._k=key;const g=oCanvas(cv);cv.previousElementSibling.style.visibility=m?'hidden':'';if(m)oShip(g,w,hh,m)}
const oCanvas=c=>{const d=Math.min(3,(devicePixelRatio||1)*SCALE_);c.width=Math.round(c.clientWidth*d);c.height=Math.round(c.clientHeight*d);const g=c.getContext('2d');g.scale(d,d);return g};
/* the ship from above in gray, lower parts first */
function oShip(g,w,h,P){const s=Math.min(w,h)/2/P.r*.97,X=i=>w/2+P.X[i]*s,Y=i=>h/2-P.Z[i]*s,T=[];for(let i=0;i<P.ix.length;i+=3){const a=P.ix[i],b=P.ix[i+1],c=P.ix[i+2],u=[P.X[b]-P.X[a],P.Y[b]-P.Y[a],P.Z[b]-P.Z[a]],v=[P.X[c]-P.X[a],P.Y[c]-P.Y[a],P.Z[c]-P.Z[a]],n=[u[1]*v[2]-u[2]*v[1],u[2]*v[0]-u[0]*v[2],u[0]*v[1]-u[1]*v[0]],l=Math.hypot(...n)||1,q=n[1]<0?-1:1;T.push([P.Y[a]+P.Y[b]+P.Y[c],a,b,c,Math.round(34+Math.abs(n[1])/l*88+Math.max(0,-n[0]*q/l)*34)])}
 T.sort((x,y)=>x[0]-y[0]);g.lineWidth=.35;for(const[,a,b,c,v]of T){g.fillStyle=g.strokeStyle=`rgb(${v},${v+5},${v+11})`;g.beginPath();g.moveTo(X(a),Y(a));g.lineTo(X(b),Y(b));g.lineTo(X(c),Y(c));g.closePath();g.fill();g.stroke()}}
/* ---------- last session ---------- */
function offPage(k,html){const f=Q('#ofl');if(OFF.pg!==k){OFF.pg=k;f.innerHTML=html;OFF.k=''}return f}
const oTile=(l,v,u,c)=>`<span><i>${l}</i><b class="${c||''}">${v}${u?`<u>${u}</u>`:''}</b></span>`;
function offSession(o){const L=o.last,f=offPage('s',`<div></div><div class="otl"></div><div class="otp"><canvas></canvas></div>`),n=(L||{}).n||{},d=k=>L?n[k]||0:'—',end=L&&L.t1;
 put(f.children[0],`<h3><span>LAST SESSION</span><span class="wmk">${!L?'':(L.cause?'DISCONNECTED ':L.code?'LEFT ':'ENDED ')+oTime(end)}</span></h3><div class="okv"><span>Server</span><b>${L?esc(offName(L.name)||offShard(L.shard)||'—'):'—'}</b><span>Time on Server</span><b>${L&&end?offHours(end-L.t0):'—'}</b><span>Joined</span><b>${L?oTime(L.t0):'—'}</b></div>`);
 put(f.children[1],oTile('CONTRACTS',d('done'))+oTile('KILLS',d('kill'))+oTile('DEATHS',d('death'))+oTile('BLUEPRINTS',d('bp')));
 const cv=f.querySelector('canvas'),key=JSON.stringify([L&&L.t0,end,(L&&L.ev||[]).length,cv.clientWidth,cv.clientHeight,SCALE_]);if(key===OFF.k||!cv.clientWidth)return;OFF.k=key;const g=oCanvas(cv);if(L&&end>L.t0)oTape(g,cv.clientWidth,cv.clientHeight,L)}
/* time runs down, what happened stands beside it */
function oTape(g,w,h,L){const C=HC.C,y0=26,y1=h-22,X=66,a=L.t0,b=L.t1,Y=t=>y0+(cl2(t,a,b)-a)/(b-a)*(y1-y0),hm=t=>oTime(t).split(' ').pop(),F=(z,x)=>g.font=`${x||600} ${z}px ${HC.F}`;
 const wl=g.createLinearGradient(X-9,0,X+9,0);wl.addColorStop(0,'#020303');wl.addColorStop(.5,'#1b2026');wl.addColorStop(1,'#020303');g.fillStyle=wl;g.fillRect(X-7,y0-8,14,y1-y0+16);g.strokeStyle='#000';g.lineWidth=1;g.strokeRect(X-7.5,y0-8.5,15,y1-y0+17);g.fillStyle='#ffffff1c';g.fillRect(X-7,y1+8,14,1);g.textBaseline='middle';g.textAlign='right';
 for(const[t,f]of offTicks(a,b,-new Date().getTimezoneOffset()*60)){const y=Y(t);g.fillStyle=f?C.lb:C.l2;g.fillRect(X-(f?16:12),y,f?9:5,1);if(f&&y-y0>13&&y1-y>13){F(11.5);g.fillText(hm(t),X-20,y)}}
 F(12,700);g.fillStyle=C.tx;g.fillText(hm(a),X-20,y0);g.fillText(hm(b),X-20,y1);
 const N={done:e=>[e.n,C.gn],failed:e=>[e.n,C.rd],death:()=>['Death',C.rd],kill:e=>['Kill · '+shipNameOf(e.n),C.tx],bp:e=>['Blueprint · '+e.n,'#cdd5dd'],open:e=>[e.n,C.am]},ev=offPick([...(L.ev||[]),...(L.cause?(L.open||[]).map(c=>({t:Math.max(a,c.t||a),k:'open',n:c.n})):[])].filter(e=>N[e.k]).sort((p,q)=>p.t-q.t),Math.max(0,Math.floor((y1-y0)/17)-1)),
  E=[[a,'Joined '+(offShard(L.shard)||''),C.tx],...ev.map(e=>[e.t,...N[e.k](e)]),[b,L.cause||(L.code?'Exit to Menu':'Game Closed'),L.cause?C.rd:C.tx]],ys=E.map(e=>Y(e[0])),ly=ys.slice();for(let i=1;i<ly.length;i++)ly[i]=Math.max(ly[i],ly[i-1]+17);ly[ly.length-1]=y1;for(let i=ly.length-2;i>=0;i--)ly[i]=Math.min(ly[i],ly[i+1]-17);
 g.textAlign='left';F(12.5);E.forEach((e,i)=>{g.strokeStyle=C.l2;g.beginPath();g.moveTo(X+7,ys[i]);g.lineTo(X+16,ly[i]);g.lineTo(X+22,ly[i]);g.stroke();g.shadowColor=e[2];g.shadowBlur=6;g.fillStyle=e[2];g.fillRect(X-5,ys[i]-1.5,10,3);g.shadowBlur=0;g.fillStyle='#e3e8ed';let t=String(e[1]);if(g.measureText(t).width>w-X-34){while(t.length>4&&g.measureText(t+'…').width>w-X-34)t=t.slice(0,-1);t=t.trim()+'…'}g.fillText(t,X+27,ly[i]+.5)})}
/* ---------- the server while joining ---------- */
const oPt=(f,r)=>{const a=(-120+240*f)*R2;return[(50+Math.sin(a)*r).toFixed(2),(50-Math.cos(a)*r).toFixed(2)]},oArc=(a,b,r)=>`M${oPt(a,r)}A${r} ${r} 0 ${(b-a)*240>180?1:0} 1 ${oPt(b,r)}`;
function oDial(id,n,m,z){const p=(f,r)=>oPt(f,r).join(' ');return`<svg id="${id}" viewBox="0 0 100 100"><defs><linearGradient id="oz" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#59636d"/><stop offset=".5" stop-color="#22272d"/><stop offset="1" stop-color="#3a424a"/></linearGradient><radialGradient id="ow" cx=".5" cy=".3" r=".8"><stop offset="0" stop-color="#191e23"/><stop offset="1" stop-color="#07090b"/></radialGradient></defs><circle cx="50" cy="50" r="49.5" fill="#000"/><circle cx="50" cy="50" r="48.5" fill="url(#oz)"/><circle cx="50" cy="50" r="45" fill="#020303"/><circle cx="50" cy="50" r="44" fill="url(#ow)"/>${z.map(([a,b,c])=>`<path d="${oArc(a,b,41)}" stroke="${c}" stroke-width="2.6" fill="none"/>`).join('')}${Array.from({length:n*2+1},(_,i)=>{const f=i/(n*2),l=i%2===0,q=oPt(f,24);return`<path d="M${p(f,38)}L${p(f,l?31:35)}" stroke="${l?'#e3e8ed':'#66717c'}" stroke-width="${l?1.6:1}"/>`+(l?`<text x="${q[0]}" y="${+q[1]+2.6}" text-anchor="middle" font-size="7.5" font-weight="600" fill="#98a3ae">${Math.round(m*f)}</text>`:'')}).join('')}<path class="ndl" d="M50 14L52.4 52h-4.8z" fill="#f6f8fa"/><circle cx="50" cy="50" r="6" fill="url(#oz)"/><circle cx="50" cy="50" r="2" fill="#0a0c0e"/></svg>`}
const oNeedle=(id,f)=>{const e=Q('#'+id+' .ndl');st(e,'transform',`rotate(${(-120+240*cl2(f||0,0,1)).toFixed(1)}deg)`);st(e,'opacity',f==null?.28:1)};
function offServer(o){const N=MODEL.net,ok=N&&o.shard&&N.shard===o.shard,x=ok?N:{},V=ok&&netVerdict(N,netUsual())||{},K={bad:'r1',warn:'a1'},mb=v=>v==null?'—':(v/1e6).toFixed(2),C=HC.C;
 const f=offPage('j',`<div><h3><span>SERVER</span><span class="wmk" id="org"></span></h3><div class="og2"><div>${oDial('odf',3,30,[[0,1/3,C.rd],[1/3,2/3,C.am],[2/3,1,C.gn]])}<b></b><i>SERVER FPS</i></div><div>${oDial('odp',4,400,[])}<b></b><i>PING</i></div></div></div><div class="otl t3"></div><div class="otp"><canvas></canvas></div>`);
 put(Q('#org'),netRegion(o.shard)||'');oNeedle('odf',x.sfps==null?null:x.sfps/30);oNeedle('odp',x.ping==null?null:x.ping/400);const B=f.querySelectorAll('.og2 b');put(B[0],x.sfps==null?'—':Math.round(x.sfps));B[0].className=x.sfps==null?'':K[V.srv]||'';put(B[1],x.ping==null?'—':Math.round(x.ping)+'<u>ms</u>');B[1].className=x.ping==null?'':K[V.link]||'';
 put(f.children[1],oTile('LOSS',x.loss==null?'—':x.loss.toFixed(1),'%',x.loss>=5?'r1':x.loss>=1?'a1':'')+oTile('DOWN',mb(x.down),'Mbit/s')+oTile('UP',mb(x.up),'Mbit/s'));
 const cv=f.querySelector('canvas'),L=(OFF.J||{}).L||[],key=[L.length,cv.clientWidth,cv.clientHeight,SCALE_].join();if(key===OFF.k||!cv.clientWidth)return;OFF.k=key;oCurves(oCanvas(cv),cv.clientWidth,cv.clientHeight,L)}
function oCurves(g,w,h,L){const C=HC.C,F=z=>g.font=`600 ${z}px ${HC.F}`,mx=Math.max(70,Math.ceil((L.length?L[L.length-1].t:0)/20)*20),x0=40,x1=w-14,X=t=>x0+t/mx*(x1-x0),H=Math.max(10,(h-66)/2);
 const plot=(y,name,k,top,zones)=>{F(11.5);g.textAlign='left';g.fillStyle=C.lb;g.fillText(name,14,y-7);g.fillStyle='#050708';g.fillRect(x0,y,x1-x0,H);const Y=v=>y+H-cl2(v/top,0,1)*H;for(const[a,b,c]of zones){g.fillStyle=c;g.fillRect(x0,Y(b),x1-x0,Y(a)-Y(b))}g.fillStyle='#ffffff12';for(let t=10;t<mx;t+=10)g.fillRect(X(t),y,1,H);
  g.textAlign='right';F(10.5);for(const v of[0,top/2,top]){g.fillStyle='#7a858f';g.fillText(Math.round(v),x0-6,Y(v)+(v===top?9:v?4:0));g.fillStyle='#ffffff14';g.fillRect(x0,Y(v),x1-x0,1)}
  const D=L.filter(q=>q[k]!=null);if(D.length){g.strokeStyle='#e3e8ed';g.lineWidth=2;g.lineJoin='round';g.beginPath();D.forEach((q,i)=>g[i?'lineTo':'moveTo'](X(q.t),Y(q[k])));g.stroke();const q=D[D.length-1];g.fillStyle='#fff';g.beginPath();g.arc(X(q.t),Y(q[k]),3,0,7);g.fill()}
  g.lineWidth=1;g.strokeStyle='#000';g.strokeRect(x0-.5,y-.5,x1-x0+1,H+1);g.fillStyle='#ffffff1c';g.fillRect(x0,y+H+1,x1-x0,1)};
 plot(24,'SERVER FPS','f',30,[[0,10,'#ff4d5c1c'],[10,20,'#ffb34714'],[20,30,'#4fe08f12']]);plot(24+H+22,'PING ms','p',Math.max(400,Math.ceil(Math.max(0,...L.map(q=>q.p||0))/200)*200),[]);g.textAlign='center';g.fillStyle='#7a858f';F(10.5);for(let t=0;t<mx;t+=20)g.fillText(t+' s',X(t)+(t?0:5),h-6)}
/* without 3D: the same map, flat */
function offMap(o){const E=(STARMAP[S.sys]||[]).filter(r=>r[1]==='planet'||r[1]==='gate'||r[1]==='star'||r[0]===S.at),F=flatC(['o',S.sys,S.at].join());if(!F)return;const{g,w,h}=F,cx=w/2,cy=h*.56,m=Math.max(...E.map(r=>Math.hypot(r[3],r[4])),1),k=d=>d?Math.pow(d/m,.62):0,A0=w*.36,B0=h*.36,xy=r=>{const d=Math.hypot(r[3],r[4]),q=d?k(d)/d:0;return[cx+r[3]*q*A0,cy-r[4]*q*B0]},C=HC.C;g.strokeStyle='#59636e';g.lineWidth=1.5;for(const r of E)if(r[1]==='planet'){const q=k(Math.hypot(r[3],r[4]));g.beginPath();g.ellipse(cx,cy,q*A0,q*B0,0,0,7);g.stroke()}
 for(const r of E){const[x,y]=xy(r),me=r[0]===S.at,R=r[1]==='star'?12:r[1]==='planet'?7:4;g.fillStyle=r[1]==='star'?'#ffe2a8':r[1]==='gate'?C.vi:'#aab6c4';g.beginPath();g.arc(x,y,R,0,7);g.fill();if(me){g.strokeStyle='#fff';g.lineWidth=2.5;g.beginPath();g.arc(x,y,R+6,0,7);g.stroke()}hT(g,r[0],x+R+(me?12:7),y+5,me?15:13,me?C.tx:C.t2,'left',me?700:600)}}
"""
