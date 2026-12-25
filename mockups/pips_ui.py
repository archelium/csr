CSS = r"""
#k2pg.p.pp .pb{grid-template-columns:minmax(0,.95fr) minmax(0,1.25fr) minmax(0,.95fr)}
#k2pg.p.pp .t.r{grid-template-columns:minmax(0,1fr) 128px}#k2pg.p.pp .as .tg{grid-template-columns:minmax(0,1fr)}
.ppg{display:grid;grid-template-columns:22px minmax(0,1fr) 44px 44px 58px;gap:6px;align-items:center;height:50px;padding:0 8px;border:1px solid #1d3d48;background:rgba(8,26,34,.8)}
.ppg svg.ic{width:18px!important;height:18px!important}.ppg span{font-size:12px;letter-spacing:.12em;color:var(--hi)}
.ppg .k{height:38px!important;font-size:20px!important;letter-spacing:0!important}.ppg .k.mx{font-size:12px!important;letter-spacing:.1em!important}
.ppg.we svg{color:#ff8a5b}.ppg.en svg{color:#ffd27a}.ppg.sh svg{color:#5bd1e6}
.pps{display:grid;grid-template-columns:repeat(4,minmax(0,1fr));gap:6px}
.pp{font:inherit;position:relative;height:58px;padding:5px 4px 6px;border:1px solid #2b6b80;background:linear-gradient(#0f3340,#0a222c);color:var(--hi);font-size:12px;letter-spacing:.1em;display:grid;grid-template-rows:auto 1fr;gap:5px;cursor:pointer;min-width:0;overflow:hidden}
.pp .m{display:grid;grid-template-columns:repeat(3,1fr);gap:4px;align-items:end;padding:0 6px}.pp .m i{display:flex;flex-direction:column-reverse;gap:2px;height:24px}.pp .m u{height:4px;background:#16323d}.pp .m .a u.f{background:#ff8a5b}.pp .m .b u.f{background:#ffd27a}.pp .m .c u.f{background:#5bd1e6}
.pp.on{border-color:#5be69a;box-shadow:inset 0 0 0 1px #5be69a,0 0 12px rgba(91,230,154,.25);color:#5be69a}
.pp.ed{border-color:#ffb347;box-shadow:inset 0 0 0 1px #ffb347;color:#ffb347}
.cwpn .pps{margin-top:0}.cwpn .pp{height:52px;font-size:11px}.cwpn .ppsub{margin-top:auto}.cwpn .chips{margin-top:4px!important}
@media (max-height:890px){#app.cview:not(.phone) #page-ship .mapdrawer{top:20%}.cwpn:has(.gun:nth-of-type(6)) .gun small{display:none}.cwpn:has(.gun:nth-of-type(6)) .gun{padding:3px 8px}}
.ppb{display:grid;grid-template-columns:1fr 1fr;gap:8px}.ppb .k{height:34px!important}.ppb .k.sv{border-color:#5be69a!important;color:#5be69a!important}
.ppv{font-size:17px;color:#ffb347;text-align:center;font-variant-numeric:tabular-nums;font-weight:700}.ppg.e{grid-template-columns:22px minmax(0,1fr) 40px 44px 40px 54px}
"""
JS = r"""
var PPS=[{n:'FIGHT',w:'max',e:0,s:1},{n:'TANK',w:0,e:0,s:'max'},{n:'RUN',w:-2,e:'max',s:0},{n:'EVEN',w:0,e:0,s:0}],PPL='FIGHT',PPE=null;
function ppBars(p){const h=v=>v==='max'?4:v==='min'?0:Math.max(0,Math.min(4,2+v));return `<span class="m">${[['a',p.w],['b',p.e],['c',p.s]].map(([c,v])=>`<i class="${c}">${[0,1,2,3].map(j=>`<u class="${j<h(v)?'f':''}"></u>`).join('')}</i>`).join('')}</span>`}
function ppRow(ed){return `<div class="pps">${PPS.map((p,i)=>`<button class="pp${ed?PPE===i?' ed':'':PPL===p.n?' on':''}">${p.n}${ppBars(p)}</button>`).join('')}</div>`}
var PPG=[['we','i-cross','WEAPONS','w'],['en','i-thr','ENGINES','e'],['sh','i-shield','SHIELDS','s']];
function ppPanel(){const ed=PPE!=null,f=v=>v==='max'?'MAX':v==='min'?'MIN':v>0?'+'+v:String(v);
 return `<div class="pc"><div class="sl">${ed?'EDIT PRESET · FROM RESET':'PRESETS'}</div>${ppRow(ed)}<div class="sl">${ed?PPS[PPE].n:'PIPS'}</div>`
 +PPG.map(([c,i,l,k])=>ed?`<div class="ppg e ${c}">${ic(i,'ic')}<span>${l}</span><button class="k">−</button><b class="ppv">${f(PPS[PPE][k])}</b><button class="k">+</button><button class="k mx${PPS[PPE][k]==='max'?' on':''}">MAX</button></div>`
  :`<div class="ppg ${c}">${ic(i,'ic')}<span>${l}</span><button class="k">−</button><button class="k">+</button><button class="k mx">MAX</button></div>`).join('')
 +`<div class="ppb">${ed?'<button class="k">RENAME</button><button class="k sv">SAVE</button>':'<button class="k">RESET</button><button class="k">EDIT PRESETS</button>'}</div></div>`}
pgPower=(o=>()=>{const h=o(),i=h.indexOf('<div class="pc"><div class="sl">ASSISTS');const as=`<div class="pc as"><div class="sl">ASSISTS</div><div class="tg">${['dc','gs','px','gc','lim'].map(k=>pgSet(k,1)).join('')}</div></div>`;return h.slice(0,i)+ppPanel()+as})(pgPower);
pgDraw=(o=>()=>{o();const e=$('#k2pg');if(e)e.classList.toggle('pp',K2.pg==='p')})(pgDraw);
"""
import sys
SH=sys.argv[1]
p=SH+"/sc_slate_k2p.py";s=open(p,encoding="utf-8",newline="").read()
i=s.index('K2P_JS = r"""');j=s.rindex('"""',0,i);s=s[:j]+CSS+s[j:]
j=s.rindex('"""');s=s[:j]+JS+s[j:];open(p,"w",encoding="utf-8",newline="").write(s)
p=SH+"/sc_slate.py";s=open(p,encoding="utf-8",newline="").read();a='${wl}<div class="chips">';assert s.count(a)==1
s=s.replace(a,'${wl}<div class="sub ppsub">PIPS</div>${ppRow()}<div class="chips">');open(p,"w",encoding="utf-8",newline="").write(s);print("ok")
