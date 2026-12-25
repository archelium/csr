CSS = r"""
#k2pg.p.pp .pb{grid-template-columns:minmax(0,.95fr) minmax(0,1.3fr) minmax(0,.95fr)}
#k2pg.p.pp .t.r{grid-template-columns:minmax(0,1fr) 128px}#k2pg.p.pp .as .tg{grid-template-columns:minmax(0,1fr)}
/* the game's columns: flat bars from the bottom up, the reset mark on the left, the group's key below */
.pv{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;min-width:0}
.pvc{display:grid;gap:7px;min-width:0;align-content:end}
.pvb{display:flex;flex-direction:column-reverse;gap:3px;padding-left:12px;position:relative}
.pvb u{height:14px;border:1px solid #5a6c9c;background:rgba(74,88,140,.22);box-sizing:border-box}
.pvb u.f{background:#eef6fb;border-color:#fff;box-shadow:0 0 6px rgba(220,238,255,.35)}
.pvb.ed u.f{background:#ffb347;border-color:#ffd08a;box-shadow:none}
.pvb u.m::before{content:"";position:absolute;left:0;margin-top:1px;border:5px solid transparent;border-left:7px solid #cfe3ee;border-right:0}
.pvk{display:grid;grid-template-columns:1fr 1fr;gap:6px}.pvk .k{height:42px!important;font-size:20px!important;letter-spacing:0!important}.pvk .k.mx{font-size:12px!important;letter-spacing:.1em!important}
.pvi{font:inherit;height:46px;border:1px solid #9fb4d8;border-radius:3px;background:rgba(74,88,140,.18);color:#eef6fb;display:grid;grid-template-rows:auto auto;place-items:center;align-content:center;gap:2px;font-size:10px;letter-spacing:.12em;padding:0;min-width:0;overflow:hidden;cursor:pointer}
.pvi svg{width:22px;height:18px;display:block}.pvi.off{opacity:.45;border-style:dashed}
.pps{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:6px}
.pp{font:inherit;height:56px;padding:6px 4px;border:1px solid #2b6b80;background:linear-gradient(#0f3340,#0a222c);color:var(--hi);font-size:12px;letter-spacing:.1em;display:grid;grid-template-rows:auto 1fr;gap:4px;cursor:pointer;min-width:0;overflow:hidden}
.pp .m{display:grid;grid-template-columns:repeat(3,1fr);gap:4px;align-items:end;padding:0 8px}.pp .m i{display:flex;flex-direction:column-reverse;gap:2px}.pp .m u{height:4px;background:#1b3140}.pp .m u.f{background:#eef6fb}
.pp.on{border-color:#5be69a;box-shadow:inset 0 0 0 1px #5be69a;color:#5be69a}
.pp.ed{border-color:#ffb347;box-shadow:inset 0 0 0 1px #ffb347;color:#ffb347}
.ppb{display:grid;grid-template-columns:1fr 1fr;gap:8px}.ppb .k{height:40px!important}.ppb .k.sv{border-color:#5be69a!important;color:#5be69a!important}
/* combat view: a column is one key, tap and hold like F5 F6 F7 */
.cpv{display:grid;grid-template-columns:minmax(0,1.35fr) minmax(0,1fr);gap:10px}.cwpn .ppsub{margin-top:auto}.cwpn .chips{margin-top:4px!important}
.cpv .pv{gap:6px}.cpv .pvc{font:inherit;padding:5px 5px 4px;border:1px solid #2b6b80;background:rgba(8,26,34,.8);gap:5px;color:#eef6fb;cursor:pointer}
.cpv .pvb{padding-left:7px;gap:2px}.cpv .pvb u{height:9px}.cpv .pvb u.m::before{border-width:4px;border-left-width:5px;margin-top:0}.cpv .pvc svg{width:20px;height:16px;display:block;margin:0 auto}
.cpv .pps{gap:6px}.cpv .pp{height:auto;font-size:11px;padding:5px 2px;gap:3px;letter-spacing:.06em}.cpv .pp .m{padding:0 6px}.cpv .pp .m u{height:3px}
#app.cview:not(.phone) #page-ship .mapdrawer{top:20%}.cwpn:has(.gun:nth-of-type(6)) .gun small{display:none}.cwpn:has(.gun:nth-of-type(6)) .gun{padding:3px 8px}
@media (max-height:890px){.cpv .pvc svg{height:13px!important}.cpv .pvb u{height:6px;border-width:1px}.cpv .pp{padding:3px 2px}.cpv .pp .m u{height:2px}.cpv .pvc{padding:4px 5px 3px;gap:3px}}
"""
JS = r"""
var PPS=[{n:'FIGHT',w:'max',e:0,s:1},{n:'TANK',w:0,e:0,s:'max'},{n:'RUN',w:-2,e:'max',s:0},{n:'EVEN',w:0,e:0,s:0}],PPL='FIGHT',PPE=null;
const PVN=8,PVR=4,pvLv=v=>v==='max'?PVN:v==='min'?0:Math.max(0,Math.min(PVN,PVR+v));
/* the game's three signs: rounds, chevrons, shield */
const PVI={w:'<svg viewBox="0 0 24 20" fill="currentColor"><path d="M4 18V7l2-4 2 4v11zM10 18V7l2-4 2 4v11zM16 18V7l2-4 2 4v11z"/></svg>',e:'<svg viewBox="0 0 24 20" fill="currentColor"><path d="M2 3h4l5 7-5 7H2l5-7zM9 3h4l5 7-5 7H9l5-7zM16 3h3l5 7-5 7h-3l5-7z"/></svg>',
 s:'<svg viewBox="0 0 24 20" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 2l7 2.5V9c0 4.5-3 7.5-7 9-4-1.5-7-4.5-7-9V4.5z"/><path d="M12 6v8" stroke-width="3"/></svg>'};
const pvBars=(v,ed)=>`<div class="pvb${ed?' ed':''}">${Array.from({length:PVN},(_,j)=>`<u class="${j<pvLv(v)?'f':''}${j===PVR-1?' m':''}"></u>`).join('')}</div>`;
const ppMini=p=>`<span class="m">${['w','e','s'].map(k=>`<i>${[0,1,2,3].map(j=>`<u class="${j<Math.round(pvLv(p[k])/2)?'f':''}"></u>`).join('')}</i>`).join('')}</span>`;
function ppGrid(ed){return `<div class="pps">${PPS.map((p,i)=>`<button class="pp${ed?PPE===i?' ed':'':PPL===p.n?' on':''}">${p.n}${ppMini(p)}</button>`).join('')}</div>`}
const ppNow=()=>PPS.find(p=>p.n===PPL);
function ppCombat(){const p=ppNow();return `<div class="cpv"><div class="pv">${['w','e','s'].map(k=>`<button class="pvc">${pvBars(p[k])}${PVI[k]}</button>`).join('')}</div>${ppGrid()}</div>`}
const PVG=[['w','WEAPONS','wp'],['e','ENGINES','en'],['s','SHIELDS','sh']];
pgPower=()=>{const ed=PPE!=null,p=ed?PPS[PPE]:ppNow(),c=PGC.s;
 return `<div class="pc"><button class="k fr${c?' g':''}" data-fr="1"${c?'':' disabled'}>FLIGHT READY<small>${c?'SHIP COLD · TAP TO POWER UP':'POWERED'}</small></button>${pgSet('mp',1)}
  <div class="sl">${ed?'EDIT PRESET':'PRESETS'}</div>${ppGrid(ed)}<div class="ppb">${ed?'<button class="k">RENAME</button><button class="k sv">SAVE</button>':'<button class="k">RESET</button><button class="k">EDIT PRESETS</button>'}</div></div>
  <div class="pc"><div class="sl">${ed?p.n:'PIPS · LAST SENT'}</div><div class="pv">${PVG.map(([k,l,g])=>{const on=PGK[g].r()!==false;return `<div class="pvc"><div class="pvk"><button class="k">+</button><button class="k mx">MAX</button></div>${pvBars(p[k],ed)}<div class="pvk"><button class="k">−</button><button class="k mx">MIN</button></div><button class="pvi${on?'':' off'}">${PVI[k]}<span>${l}</span></button></div>`}).join('')}</div></div>
  <div class="pc as"><div class="sl">ASSISTS</div><div class="tg">${['dc','gs','px','gc','lim'].map(k=>pgSet(k,1)).join('')}</div></div>`};
pgDraw=(o=>()=>{o();const e=$('#k2pg');if(e)e.classList.toggle('pp',K2.pg==='p')})(pgDraw);
"""
import sys
SH=sys.argv[1]
def rd(p): return open(p,encoding="utf-8",newline="").read()
def wr(p,s): open(p,"w",encoding="utf-8",newline="").write(s)
p=SH+"/sc_slate_k2p.py";s=rd(p)
i=s.index('K2P_JS = r"""');j=s.rindex('"""',0,i);s=s[:j]+CSS+s[j:]
j=s.rindex('"""');s=s[:j]+JS+s[j:]
a="return o({id:'star',...BTN.star});";assert s.count(a)==1   # the deck slot: POWER in place of STARMAP
s=s.replace(a,"return o({id:'pgp',icon:'i-power',l:'POWER',kind:'mom',s:K2.pg==='p'?'close':'open'});");wr(p,s)
p=SH+"/sc_slate.py";s=rd(p);a='${wl}<div class="chips">';assert s.count(a)==1
wr(p,s.replace(a,'${wl}<div class="sub ppsub">PIPS <em>LAST SENT</em></div>${ppCombat()}<div class="chips">'));print("ok")
