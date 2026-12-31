"""POWER MANAGEMENT: power pips and presets, on the POWER page and in combat view.

The game doesn't send its pips, and every ship has other columns. Shown are the steps from the game's reset that Kestrel sent last
(sc_keys.Pips): bars up or down from the reset's mark and +1, -2, MAX or MIN. Empty until a preset or RESET."""

PIPS_CSS = r"""
#k2netpop .af [data-dsp],#dspSys .af button{width:auto;min-width:112px;padding:0 14px;min-height:44px}#dspSys .af{margin-top:10px}#dspSys .af button{font:700 13px var(--ff);letter-spacing:.05em;border:0;border-radius:6px;color:var(--txt);background:var(--cap);box-shadow:var(--caps);cursor:pointer}#dspSys .af button.on{color:#0b0d10;background:var(--lit)}
/* the page in the cockpit's metal: frame and screws like the panels, keys like the deck */
#k2pg{--scr:radial-gradient(circle,#9aa4a9 0 1.2px,#3a4449 1.8px,transparent 2.3px);border:1px solid #000;border-radius:3px;padding:14px 18px;
 background:var(--scr) 5px 5px/8px 8px no-repeat,var(--scr) calc(100% - 5px) 5px/8px 8px no-repeat,var(--scr) 5px calc(100% - 5px)/8px 8px no-repeat,var(--scr) calc(100% - 5px) calc(100% - 5px)/8px 8px no-repeat,linear-gradient(#071821,#030b10);
 box-shadow:0 0 0 4px #1b2327,0 0 0 5px #3c474d,inset 0 0 30px rgba(0,0,0,.6),0 12px 34px rgba(0,0,0,.75)}
#k2pg .ph{border-bottom:1px solid var(--line)}#k2pg .sl{color:#8fa3ab}#k2pg .t,#k2pg .gn,#k2pg .cm div{background:rgba(0,0,0,.3);border-color:var(--line)}
#k2pg .k,#k2pg .px,.pvi,.ppk,.cpv .pvc{border:1px solid #0a0d0e;border-radius:4px;background:linear-gradient(#323a3e,#1d2326 60%,#171c1f);color:#a9b8be;text-shadow:0 1px 0 #000;box-shadow:0 2px 0 #050708,0 3px 5px rgba(0,0,0,.5),inset 0 1px 0 rgba(255,255,255,.1);touch-action:manipulation;-webkit-user-select:none;user-select:none;-webkit-touch-callout:none}
#k2pg .k.on{border-color:#0a0d0e;background:linear-gradient(#1f6b52,#0e3a2c);color:#d8ffea;box-shadow:0 2px 0 #050708,inset 0 0 10px rgba(91,230,154,.35)}
#k2pg .k.sv{color:#5be69a}
#k2pg .k:active,.pvi:active,.ppk:active,.cpv .pvc:active{transform:translateY(1px)}
#k2pg.p .pb{grid-template-columns:minmax(0,.95fr) minmax(0,1.3fr) minmax(0,.95fr)}
#k2pg.p .t.r{grid-template-columns:minmax(0,1fr) 128px}#k2pg.p .as .tg{grid-template-columns:minmax(0,1fr)}
#k2pg .sl.pph,.cv .sub.pph{display:flex;justify-content:space-between;gap:8px}.pph em{font-style:normal;color:#8fa3ab;letter-spacing:.1em;white-space:nowrap}
#k2pg .sl.edt,#k2pg .sl.edt em,.pph em.w{color:var(--a)}.pph em.ok{color:var(--g)}.pph em.bad{color:#ff8a94}
/* a column: bars up or down from the mark, the game's reset */
.pv{display:grid;grid-auto-flow:column;grid-auto-columns:minmax(0,1fr);gap:12px;min-width:0}
.pvc{display:grid;gap:8px;min-width:0;align-content:end}#k2pg .pvc{padding:8px;border:1px solid var(--line);background:rgba(0,0,0,.25)}
.pvb{display:flex;flex-direction:column-reverse;gap:3px;position:relative;padding:4px 4px 4px 15px;background:#02080b;border:1px solid #16262d}
.pvb::before{content:"";position:absolute;left:4px;top:4px;bottom:4px;width:4px;background:repeating-linear-gradient(#35505a 0 1px,transparent 1px 17px)}
.pvb u{height:14px;background:#12303b}.pvb u.f{background:linear-gradient(#6fd6e8,#4bb4c8)}.pvb.ed u.f{background:linear-gradient(#ffc06a,#dc9333)}
.pvb b{order:9;height:20px;line-height:18px;text-align:center;margin-left:-11px;font-size:16px;font-weight:700;letter-spacing:.04em;color:#dfe9ec}.pvb b.n{color:#5d7078}.pvb.ed b{color:var(--a)}
.pvb u.m::before{content:"";position:absolute;left:3px;margin-top:2px;border:5px solid transparent;border-left:7px solid #e6eef0;border-right:0}
.pvk{display:grid;grid-template-columns:1fr 1fr;gap:6px}#k2pg .pvk .k{height:38px}#k2pg .pvk .k:not(.mx){font-size:20px;letter-spacing:0;color:#dfe9ec}
.pvi{font:inherit;position:relative;height:50px;display:grid;place-items:center;align-content:center;gap:2px;padding:7px 0 0;font-size:10px;letter-spacing:.14em;color:#cfdade;min-width:0;overflow:hidden;white-space:nowrap;cursor:pointer}
.pvi svg,.cpv .pvc svg{width:22px;height:18px;display:block}
.pvi::before,.ppk::before{content:"";position:absolute;top:4px;left:50%;width:18px;height:3px;margin-left:-9px;border-radius:2px;background:#0d1417}
.pvi.lit::before{background:var(--g);box-shadow:0 0 6px rgba(91,230,154,.6)}.pvi:not(.lit){color:#6f8087}
.pvi.open{background:#ff2d43;color:#fff}.pvi.open::before{background:#fff;box-shadow:none}.pvi[disabled]{cursor:default}
.pps{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:6px}
.ppk{font:inherit;position:relative;height:62px;padding:11px 4px 6px;font-size:12px;letter-spacing:.1em;display:grid;grid-template-rows:auto 1fr;gap:4px;cursor:pointer;min-width:0;overflow:hidden}
.ppk>b{font-weight:400;white-space:nowrap;overflow:hidden;text-align:center;min-width:0}
.ppk .m{display:grid;grid-template-columns:repeat(3,1fr);gap:4px;align-items:end;padding:0 8px}.ppk .m i{display:flex;flex-direction:column-reverse;gap:2px}.ppk .m u{height:4px;background:#0f2028}.ppk .m u.f{background:#7f979f}
.ppk.on{color:#c9ffe2}.ppk.on::before{background:var(--g);box-shadow:0 0 8px var(--g)}.ppk.on .m u.f{background:#5bd1e6}
.ppk.ed{color:var(--a)}.ppk.ed::before{background:var(--a);box-shadow:0 0 8px var(--a)}.ppk.ed .m u.f{background:var(--a)}
.ppb{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:8px}#k2pg .ppb .k{height:40px}
#ppName{font:inherit;font-size:16px;letter-spacing:.08em;text-transform:uppercase;text-align:center;box-sizing:border-box;width:100%;height:40px;min-width:0;padding:0 4px;border:1px solid var(--a);border-radius:4px;background:#02080b;color:var(--a);outline:0}
/* combat view: a column is one key. Tap for one more, hold for max, like F5 to F7 in the game */
.cpv{display:grid;grid-template-columns:minmax(0,1.35fr) minmax(0,1fr);gap:10px;flex:none}
.cpv .pv{gap:6px}.cpv .pvc{font:inherit;padding:4px;gap:5px;color:#cfdade;cursor:pointer}
.cpv .pvb{padding:3px 3px 3px 8px;gap:2px}.cpv .pvb::before{display:none}.cpv .pvb u{height:9px}.cpv .pvb b{margin-left:-5px;height:14px;line-height:13px;font-size:12px}.cpv .pvb u.m::before{left:1px;margin-top:0;border-width:4px;border-left-width:5px}.cpv .pvc svg{height:16px;margin:0 auto}
.cpv .ppk{height:auto;padding:9px 2px 5px;gap:3px;font-size:11px;letter-spacing:.02em}.cpv .ppk::before{top:3px;height:2px}.cpv .ppk .m{padding:0 6px}.cpv .ppk .m u{height:3px}
@media (max-height:890px){.cpv .pvb{padding:1px 2px 1px 8px}.cpv .pvb u{height:3.4px}.cpv .pvb b{height:12px;line-height:11px;font-size:11px}.cpv .pvc svg{height:13px}.cpv .pps{gap:5px}.cpv .ppk{padding:6px 2px 3px;gap:2px}.cpv .ppk::before{top:2px}.cpv .ppk .m u{height:2px}}
/* tablet upright: assists below */
#k2pg.p.up .pb{grid-template-columns:minmax(0,.85fr) minmax(0,1.15fr);align-content:start}#k2pg.p.up .as{grid-column:1/3}#k2pg.p.up .as .tg{grid-template-columns:repeat(2,minmax(0,1fr))}#k2pg.p.up .pc:not(.as) .t.r{grid-template-columns:minmax(0,1fr) 116px}#k2pg.p.up .as .t.r{grid-template-columns:minmax(0,1fr) 104px}#k2pg.p.up .as .tn{letter-spacing:.08em}#k2pg.p.up .pv{gap:6px}#k2pg.p.up .pvc{padding:6px}#k2pg.p.up .pvk{gap:4px}#k2pg.p.up .pvk .k.mx{font-size:11px;letter-spacing:.02em}#k2pg.p.up .pvi{letter-spacing:.06em}#k2pg.p.up .ppb .k{letter-spacing:.04em}
/* a narrow page: two-line names, the lit button says ON or OFF */
#k2pg.p.nr .t.r{grid-template-columns:minmax(0,1fr) 88px!important}#k2pg.p.nr .t.r .tn{white-space:normal;letter-spacing:.05em;line-height:1.2}#k2pg.p.nr .t.r .tn i{display:none}#k2pg.p.nr .t.r .bt{gap:4px}#k2pg.p.nr .t.r .k{letter-spacing:.02em}#k2pg.p.nr .pb{gap:10px}#k2pg.p.nr .pv{gap:5px}#k2pg.p.nr .pvc{padding:5px}#k2pg.p.nr .pvk{gap:4px}#k2pg.p.nr .pvk .k.mx,#k2pg.p.nr .ppb .k{font-size:10px;letter-spacing:0}#k2pg.p.nr .pvi{letter-spacing:.02em}
#k2pg.m{padding:12px}#k2pg.m .as .tg{grid-template-columns:minmax(0,1fr)!important}#k2pg.m .px{letter-spacing:.06em;white-space:nowrap}
"""

PIPS_MODEL_JS = r"""
const PIP_G = ['weapons', 'engine', 'shields'];
const PIP_V = ['min', -3, -2, -1, 0, 1, 2, 3, 'max'];
/* a preset's small picture: low, middle or high, 0 to 4 */
const pipLv = v => v === 'max' ? 4 : v === 'min' ? 0 : v > 0 ? 3 : v < 0 ? 1 : 2;
/* the seven bars from the lowest up: lit from the reset, the middle one, to where the steps lead */
const pipBars = v => [-3, -2, -1, 0, 1, 2, 3].map(j => v == null ? false : !j || (j > 0 ? v === 'max' || v >= j : v === 'min' || v <= j));
const pipSays = v => v == null ? '\u2014' : v === 'max' ? 'MAX' : v === 'min' ? 'MIN' : v > 0 ? '+' + v : v < 0 ? '\u2212' + -v : '0';
/* a preset's value after a key in the editor */
function pipStep(v, op) {
  if (op === 'max' || op === 'min') return op;
  const i = PIP_V.indexOf(v), j = i + (op === 'up' ? 1 : -1);
  return PIP_V[Math.max(0, Math.min(PIP_V.length - 1, i < 0 ? 4 : j))];
}
const PIP_MSG = {OFF: 'TURNED OFF IN CSR', NOT_IN_FRONT: 'GAME NOT IN FRONT', NO_KEY: 'NO KEY SET', NO_GAME: 'NO GAME', BUSY: 'BUSY', NOT_SAVED: 'NOT SAVED', OFFLINE: 'NO CONNECTION', NONE_LEFT: 'NONE LEFT', KEYS_HELD: 'LET GO OF THE KEYS', NO_EFFECT: 'NO ANSWER, TRY AGAIN'};
const pipMsg = s => PIP_MSG[s] || 'NOT SENT';
const pipName = s => String(s || '').toUpperCase().replace(/[^A-Z0-9 +-]/g, '').slice(0, 8);
if (typeof module !== 'undefined') Object.assign(module.exports, {pipLv, pipBars, pipSays, pipStep, pipMsg, pipName});
"""

PIPS_JS = r"""
/* ---------- power pips ---------- */
/* q: keys waiting to go out, k: the key a message belongs to, ed: {i, rows, was} while editing, ren: the name field is open, dn: the finger */
const PP={q:[],busy:false,k:null,ph:null,msg:null,t:0,ed:null,ren:false,dn:null};
/* the game's own signs: rounds, chevrons, shield */
const PPI={weapons:'<svg viewBox="0 0 24 20" fill="currentColor"><path d="M4 18V7l2-4 2 4v11zM10 18V7l2-4 2 4v11zM16 18V7l2-4 2 4v11z"/></svg>',engine:'<svg viewBox="0 0 24 20" fill="currentColor"><path d="M2 3h4l5 7-5 7H2l5-7zM9 3h4l5 7-5 7H9l5-7zM16 3h3l5 7-5 7h-3l5-7z"/></svg>',
 shields:'<svg viewBox="0 0 24 20" fill="none" stroke="currentColor" stroke-width="2"><path d="M12 2l7 2.5V9c0 4.5-3 7.5-7 9-4-1.5-7-4.5-7-9V4.5z"/><path d="M12 6v8" stroke-width="3"/></svg>'};
const PPT={weapons:['WEAPONS','wp'],engine:['THRUSTERS','en'],shields:['SHIELDS','sh']};
const ppOn=()=>!!(MODEL.pips&&MODEL.pips.on);
/* no column for what the ship doesn't have. The stream names every gun that is fitted: none named, all taken off */
const ppGroups=()=>PIP_G.filter(g=>g==='weapons'?(MODEL.weapons||[]).length>0:g==='shields'?(((CAPS().sys)||{}).shield||[]).length>0:true);
const ppCls=k=>PP.k===k&&PP.ph&&PP.ph!=='ok'?' p-'+PP.ph:'';
const ppBars=(n,ed)=>`<div class="pvb${ed?' ed':''}">${pipBars(n).map((f,j)=>`<u class="${f?'f':''}${j===3?' m':''}"></u>`).join('')}<b class="${n==null?'n':''}">${pipSays(n)}</b></div>`;
const ppMini=p=>`<span class="m">${PIP_G.map(g=>`<i>${[0,1,2,3].map(j=>`<u class="${j<pipLv(p[g])?'f':''}"></u>`).join('')}</i>`).join('')}</span>`;
function ppKeys(){const M=MODEL.pips||{},E=PP.ed,rows=E?E.rows:M.presets||[];
 return `<div class="pps">${rows.map((p,i)=>`<button type="button" class="ppk${E?E.i===i?' ed':'':(M.preset===i?' on':'')+ppCls('p:'+i)}" data-pp="p:${i}"><b>${esc(p.name)}</b>${ppMini(p)}</button>`).join('')}</div>`}
/* what the last key did, in the heading: nothing moves */
function ppNote(idle){if(COVER.id==='pg-en-1'&&Date.now()<COVER.until&&pgFly())return '<em class="bad">SHIP WILL FALL</em>';return PP.msg?`<em class="${PP.ph==='err'?'bad':PP.ph==='ok'?'ok':'w'}">${esc(PP.msg)}</em>`:`<em>${idle}</em>`}
function ppCombat(){const on=ppOn()&&seat==='pilot',L=on&&MODEL.pips.last||{};app.classList.toggle('pip',on);if(!on)return '';
 return `<div class="sub pph ppsub">PIPS BETA ${ppNote('LAST SENT')}</div><div class="cpv"><div class="pv">${ppGroups().map(g=>`<button type="button" class="pvc${ppCls('g:'+g+':up')||ppCls('g:'+g+':max')}" data-pp="g:${g}:up" data-hold="g:${g}:max" aria-label="${PPT[g][0]}">${ppBars(L[g])}${PPI[g]}</button>`).join('')}</div>${ppKeys()}</div>`}
/* the key under a column switches the group, like in the game. Engines keep their cover while flying */
function ppIcon(g){const [l,id]=PPT[g],v=PGK[id].r(),i=v?1:0,kid='pg-'+id+'-'+i,ps=pendSub(kid)||pendSub('pg-'+id+'-'+(1-i)),P=PEND[kid]||PEND['pg-'+id+'-'+(1-i)],open=COVER.id===kid&&Date.now()<COVER.until;
 return `<button type="button" class="pvi${v?' lit':''}${open?' open':''}${P?' p-'+P.ph:''}"${v==null||PP.ed?' disabled':` data-k="${id}" data-i="${i}"`}>${PPI[g]}<span>${ps?esc(ps.toUpperCase()):open?'CONFIRM OFF':l}</span></button>`}
function ppCol(g){const E=PP.ed,L=(MODEL.pips||{}).last||{},k=(op,t,c)=>`<button type="button" class="k${c||''}${ppCls('g:'+g+':'+op)}" data-pp="g:${g}:${op}">${t}</button>`;
 return `<div class="pvc"><div class="pvk">${k('up','+')}${k('max','MAX',' mx')}</div>${ppBars(E?E.rows[E.i][g]:L[g],!!E)}<div class="pvk">${k('down','−')}${k('min','MIN',' mx')}</div>${ppIcon(g)}</div>`}
function pgPower(){const c=PGC.s,P=PEND.fr,ps=pendSub('fr'),E=PP.ed,has=!!MODEL.pips;
 return `<div class="pc"><button class="k fr${c?' g':''}${P?' p-'+P.ph:''}" data-fr="1"${c?'':' disabled'}>FLIGHT READY<small>${esc(ps?ps.toUpperCase():c?'SHIP COLD · TAP TO POWER UP':MODEL.pwrBlk?'POWERED':'NO DATA')}</small></button>${pgSet('mp',1)}`
 +(has?`<div class="sl${E?' edt':''}">${E?'EDIT PRESET':'PRESETS'}</div>${ppKeys()}<div class="ppb">${E?(PP.ren?`<input id="ppName" maxlength="8" autocomplete="off" autocorrect="off" spellcheck="false" enterkeyhint="done" aria-label="Preset name" value="${esc(E.rows[E.i].name)}">`:'<button type="button" class="k" data-pp="ren">RENAME</button>')+'<button type="button" class="k sv" data-pp="save">SAVE</button>'
   :`<button type="button" class="k${ppCls('r')}" data-pp="r">RESET</button><button type="button" class="k" data-pp="edit">EDIT PRESETS</button>`}</div>`:'')
 +`</div><div class="pc"><div class="sl pph${E?' edt':''}">${E?'EDITING '+esc(E.rows[E.i].name):'PIPS BETA'} ${ppNote(E?'':ppOn()?'LAST SENT':'TURNED OFF IN CSR')}</div><div class="pv">${ppGroups().map(ppCol).join('')}</div></div>
  <div class="pc as"><div class="sl">ASSISTS</div><div class="tg">${['dc','gs','px','gc','lim'].map(k=>pgSet(k,1)).join('')}</div></div>`};
/* the open name field is left alone */
pgDraw=(o=>()=>{if(K2.pg!=='p'){PP.ed=null;PP.ren=false}else if(PP.ren&&$('#ppName'))return;o();const e=$('#k2pg');if(e&&K2.pg==='p'){const up=!phone&&app.classList.contains('portrait');e.classList.toggle('up',up);e.classList.toggle('nr',!phone&&e.offsetWidth<(up?560:860))}})(pgDraw);
function ppDraw(){if(K2.pg==='p')pgDraw();mainView()}
function ppSay(k,ph,msg,ms){PP.k=k;PP.ph=ph;PP.msg=msg;const t=PP.t=Date.now()+Math.random();if(ms)setTimeout(()=>{if(PP.t===t){PP.k=PP.ph=PP.msg=null;ppDraw()}},ms);ppDraw()}
/* one after the other: quick taps all count. A failed key drops the rest */
function ppSend(k,body,done){if(PP.q.length>=12)return;PP.q.push([k,body,done]);ppRun()}
function ppRun(){if(PP.busy||!PP.q.length)return;PP.busy=true;const [k,body,done]=PP.q.shift();ppSay(k,'sent',body.to?'SAVING':'SENDING');
 fetch(api('/api/telemetry/pips'),{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json'},body:JSON.stringify(body)}).then(r=>r.json()).catch(()=>({ok:false,status:'OFFLINE'})).then(r=>{PP.busy=false;if(r.pips)MODEL.pips=r.pips;
  if(!r.ok){PP.q=[];ppSay(k,'err',body.to&&r.status!=='OFFLINE'?'NOT SAVED':pipMsg(r.status),4000);return}
  if(done)done();ppSay(k,'ok',body.to?'SAVED':'SENT',1200);ppRun()})}
/* the game's display info: one tap, CSR types it into the console and says what Game.log answered */
const DSP={busy:false,msg:'',t:0,on1:0,keep:0,seen:null};
/* the level a tap asks for: 1, and 4 when CSR read nothing 12 s after the game took the 1. The reader looks every 2 s, three empty looks count as off */
const dspLevel=()=>DSP.on1&&Date.now()-DSP.on1>12000?4:1;
/* after ON the line on MAIN stays five seconds and says what to tap for OFF. A phone and an upright screen have no word PING in the top bar:
   there it is the key that opens SYSTEMS, on foot YOU comes first */
const dspUp=()=>phone||app.classList.contains('portrait'),dspOff=()=>!dspUp()?'OFF IS UNDER PING':foot?'OFF: HEALTH ›, SYSTEMS':phone?'OFF: HULL ›':'OFF: POWER ›';
setInterval(()=>{const d=((MODEL.log||{}).server||{}).display;if(d){if(DSP.on1)DSP.keep=Math.max(DSP.keep,Date.now()+5000);DSP.on1=0}const e=$('#dspSys'),h=dspRow(),up=dspUp();/* the first thing on SYSTEMS there, it would be far down */if(e&&(e.parentNode.id==='page-sys')!==up)up?$('#page-sys').prepend(e):$('#netPanel').after(e);if(e&&e._h!==h){e._h=h;e.innerHTML=h}},500);
function dspSay(m,ms){DSP.msg=m;const t=DSP.t=Date.now()+Math.random();if(ms)setTimeout(()=>{if(DSP.t===t){DSP.msg='';dspDraw()}},ms);dspDraw()}
function dspDraw(){if(window.KMAIN)KMAIN.view();if($('#k2netpop'))k2NetPop()}
function dspSend(level){if(DSP.busy)return;DSP.busy=true;dspSay('SENDING');fetch(api('/api/telemetry/display'),{method:'POST',credentials:'same-origin',headers:{'Content-Type':'application/json'},body:JSON.stringify({level})}).then(r=>r.json()).catch(()=>({ok:false,status:'OFFLINE'})).then(r=>{DSP.busy=false;if(r.ok){DSP.on1=level===1?Date.now():0;DSP.keep=level?Date.now()+5000:0}dspSay(!r.ok?pipMsg(r.status):r.status==='SENT'?'SENT':level?'ON':'OFF',r.ok?level===1?12100:6000:4000);if(r.open)dspStop()})}
/* stays until it is tapped away: the console may be open over the game */
function dspStop(){let e=$('#dspn');if(e)return;e=document.createElement('div');e.id='dspn';e.className='tb4';e.setAttribute('role','alert');e.innerHTML='<b>STOPPED</b><div>Close the console in the game.</div><button type="button">OK</button>';e.addEventListener('click',x=>{if(x.target.closest('button'))e.remove()});app.append(e)}
/* in the popup of the top bar, under ANTI-AFK */
function dspRow(){const d=((MODEL.log||{}).server||{}).display;return !MODEL.live||d==null?'':`<div class="af"><button type="button" data-dsp="${d?0:dspLevel()}" class="${(DSP.msg==='OFF'?false:DSP.msg==='ON'||d)?'on':''}">DISPLAY INFO ${DSP.msg||(d?'ON':dspLevel()===4?'NOT READ · TRY LEVEL 4':'OFF')}</button></div>`}
afkRow=(o=>()=>o()+dspRow())(afkRow);
document.addEventListener('pointerdown',e=>{const b=e.target.closest&&e.target.closest(':is(#k2netpop,#dspSys) [data-dsp]');if(!b)return;e.preventDefault();dspSend(+b.dataset.dsp)},true);
function ppName(){const e=$('#ppName');if(!PP.ren)return;PP.ren=false;if(e&&PP.ed){const n=pipName(e.value).trim();if(n)PP.ed.rows[PP.ed.i].name=n;e.blur()}}
function ppTap(id){const [a,b,op]=id.split(':'),E=PP.ed;ppName();
 if(a==='g'){if(E){const r=E.rows[E.i];r[b]=pipStep(r[b],op)}else ppSend(id,{group:b,op})}
 else if(a==='p'){if(E)E.i=+b;else ppSend(id,{preset:+b})}
 else if(a==='r')ppSend(id,{reset:1});
 else if(a==='edit'){const rows=(MODEL.pips||{}).presets;if(rows){const c=()=>rows.map(p=>Object.assign({},p)),i=MODEL.pips.preset;PP.ed={i:i==null?0:i,rows:c(),was:c()}}}
 else if(a==='ren'&&E){PP.ren=false;pgDraw();PP.ren=true;K2.pgh=null;const o=$('#k2pg [data-pp="ren"]');if(o){const h=document.createElement('div');h.innerHTML=pgPower();const n=h.querySelector('#ppName');o.replaceWith(n);n.focus();n.select()}return}
 else if(a==='save'&&E){const ch=E.rows.map((r,i)=>i).filter(i=>JSON.stringify(E.rows[i])!==JSON.stringify(E.was[i]));if(!ch.length)PP.ed=null;
  ch.forEach((i,n)=>ppSend(id,{save:i,to:E.rows[i]},()=>{E.was[i]=Object.assign({},E.rows[i]);if(n===ch.length-1)PP.ed=null}))}
 ppDraw()}
/* pointer events, not click: a redraw between press and release would eat the click */
const ppUp=()=>{const d=PP.dn;if(d&&d.h)clearTimeout(d.h);PP.dn=null;return d};
document.addEventListener('pointerdown',e=>{ppUp();const b=e.target.closest&&e.target.closest('[data-pp]');if(!b||e.button>0||!e.isPrimary)return;
 const d=PP.dn={id:b.dataset.pp,x:e.clientX,y:e.clientY,h:0},hold=b.dataset.hold;if(hold)d.h=setTimeout(()=>{if(PP.dn===d){PP.dn=null;ppTap(hold)}},400)},true);
document.addEventListener('pointermove',e=>{const d=PP.dn;if(d&&Math.hypot(e.clientX-d.x,e.clientY-d.y)>14)ppUp()},true);
document.addEventListener('pointerup',()=>{const d=ppUp();if(d)ppTap(d.id)},true);
document.addEventListener('pointercancel',ppUp,true);
document.addEventListener('contextmenu',e=>{if(e.target.closest&&e.target.closest('[data-pp]'))e.preventDefault()});
document.addEventListener('keydown',e=>{if(e.target.id==='ppName'&&e.key==='Enter'){ppName();ppDraw()}});
document.addEventListener('focusout',e=>{if(e.target.id==='ppName'&&PP.ren){ppName();ppDraw()}});
/* keys: POWER opens the page, ALL POWER is MAIN POWER on it. While the ship is cold FLIGHT READY takes QUANTUM's place */
BTN.pgp={icon:'i-power',l:'POWER MANAGEMENT',kind:'mom',s:'open'};BTN.fr={icon:'i-power',l:'FLIGHT READY',kind:'fr'};
buildDeck=(o=>c=>{const D=o(c+1);if(seat!=='pilot')return D;let L=D.list;const cold=PGC.s,g=()=>{const k=L.findIndex(b=>b.kind==='guard');return k<0?L.length:k};
 if(cold){const k=L.findIndex(b=>b.id==='qt');if(k>=0)L[k]={id:'fr',...BTN.fr};else L.unshift({id:'fr',...BTN.fr})}
 if(pgOk('p')){L=L.filter(b=>b.id!=='power');L.splice(g(),0,{id:'pgp',...BTN.pgp})}
 /* what doesn't fit goes: HAIL first, then COUPLED */
 const lead=(D.master?1:0)+(D.ops.length?1:0);for(const id of ['hail','coupled','atc','lights'])if(lead+L.length>c)L=L.filter(b=>b.id!==id);D.list=L;return D})(buildDeck);
"""
