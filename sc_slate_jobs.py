"""Kestrel's job keys: MINING and SALVAGE as keys of their own, what they put on the deck, remote turrets, docking and the
loading area. A job key takes the slot of a key that is there, so nothing on the deck moves. Two keys share a slot at most.

Every action here must be in sc_stats.SLATE_ACTIONS, or the server refuses it.
"""

JOBS_SYMBOLS = {
    'k-dock': '<path d="M3 12h5M21 12h-5M8 7v10M16 7v10M8 9.5h3M8 14.5h3M16 9.5h-3M16 14.5h-3"/>',
    'k-load': '<path d="M4 8l8-4 8 4v8l-8 4-8-4zM4 8l8 4 8-4M12 12v8"/>',
    'k-tur': '<path d="M5 18h14M7 18v-3a5 5 0 0 1 10 0v3M10 10V3M14 10V3"/>',
    'k-laser': '<path d="M3 12h7M10 8v8l3-2v-4zM14 12h2M18 12h3M16 7l2-2M16 17l2 2"/>',
    'k-beam': '<path d="M4 12h3M7 8v8M7 9l13-4M7 12h13M7 15l13 4"/>',
    'k-jett': '<path d="M4 4h9v9H4zM4 8.5h9M12 16l7 4M15.5 20H19v-3.5"/>',
    'k-mod': '<path d="M7 7h10v10H7zM10 3v4M14 3v4M10 17v4M14 17v4M3 10h4M3 14h4M17 10h4M17 14h4"/>',
    'k-h2': '<path d="M4 5h5v7H4zM15 5h5v7h-5zM6.5 12v7M17.5 12v7"/>',
    'k-hl': '<path d="M4 5h5v7H4zM6.5 12v7"/><path d="M15 5h5v7h-5z" opacity=".35"/>',
    'k-hr': '<path d="M15 5h5v7h-5zM17.5 12v7"/><path d="M4 5h5v7H4z" opacity=".35"/>',
    'k-nar': '<path d="M10 4v16M14 4v16M2 12h5M5 10l2 2-2 2M22 12h-5M19 10l-2 2 2 2"/>',
    'k-wid': '<path d="M4 4v16M20 4v16M7 12h10M9 10l-2 2 2 2M15 10l2 2-2 2"/>',
    'k-x': '<path d="M6 6l12 12M18 6L6 18"/>',
    'k-fract': '<path d="M12 3l-2 6 4 3-4 4 2 5M5 6l-2 6 3 6M19 6l2 6-3 6"/>',
}


def symbols():
    return ''.join(f'<symbol id="{k}" viewBox="0 0 24 24">{v}</symbol>' for k, v in JOBS_SYMBOLS.items())


JOBS_CSS = r"""
#deck .sg button[data-a="press:s-dis"]{grid-template-rows:12px 12px 13px!important}#deck .sg button[data-a="press:s-dis"] .ic{display:none}
#deck .sg button[data-a="press:s-dis"] span{grid-row:1/3;line-height:12px;font-size:11.5px;letter-spacing:0;text-align:center}
.edge #deck .sg button[data-a^="press:s-"]{font-size:10.5px!important}.edge #deck .sg button[data-a="press:s-frac"],.edge #deck .sg button[data-a="press:s-dis"] span{font-size:9.5px!important}#deck .sg button[data-a^="press:s-"]{letter-spacing:0;font-size:11.5px}#deck .sg button[data-a="press:s-frac"]{font-size:10.5px}.ph #deck .sg button[data-a="press:s-frac"]{font-size:9.5px}
.port #deck .sg button[data-a="press:s-dis"]{grid-template-columns:auto;grid-template-rows:11px 11px 12px!important;justify-items:center}.port #deck .sg button[data-a="press:s-dis"] span{line-height:11px;font-size:11px}
.tall #deck .sg button{grid-template-columns:17px auto;column-gap:4px}.tall #deck .sg .ic{width:17px;height:17px}.tall #deck .sg button[data-a="press:s-dis"]{grid-template-columns:auto;grid-template-rows:13px 13px 13px!important}
/* the choices of a key take the whole deck, as high as it was */
#deck.pk{grid-auto-rows:minmax(0,1fr)!important}#deck.pk .k>span{font-size:15px!important;line-height:18px!important}#deck.pk .k small{font-size:13px!important;line-height:16px!important}#deck.pk .k .lp{display:none}#deck.pk .k[data-a="pick:close"]>span{grid-row:1/3;align-self:center}
:is(.edge,.ph) #deck.pk .k:last-child:nth-child(odd){grid-column:1/-1}
"""

JOBS_MODEL_JS = r"""
/* the deck with its job keys. D: what buildDeck gave ({master, ops, list}), i: {mode, turrets, room}: the operator mode, how many
   remote turrets the pilot can enter, how many slots the deck has. A pair is {id, pair: [id, id]} */
function jbDeck(D, i) {
  let L = D.list.slice();
  const at = id => L.findIndex(b => b.id === id), swap = (ids, b) => { const k = L.findIndex(x => ids.includes(x.id)); if (k >= 0) L[k] = b; }, pair = (a, b) => ({id: a + '+' + b, pair: [a, b]});
  const jobs = D.ops.filter(o => o === 'MINING' || o === 'SALVAGE'), ops = D.ops.filter(o => !jobs.includes(o));
  if (at('doors') >= 0 && at('locks') >= 0) { L[at('doors')] = pair('doors', 'locks'); L.splice(at('locks'), 1); }
  if (i.turrets) L.splice(at('gear') + 1, 0, {id: i.turrets > 1 ? 'turrets' : 'tur1'});
  L = jobs.map(o => ({id: 'job-' + o})).concat(L);
  const lead = (D.master ? 1 : 0) + (ops.length ? 1 : 0);
  for (const id of ['hail', 'coupled', 'lights', 'vtol']) if (lead + L.length > i.room) L = L.filter(b => b.id !== id);
  const flex = at('vtol') >= 0 ? ['vtol'] : ['coupled', 'hail'];
  if (i.mode === 'mining' && jobs.includes('MINING')) {
    swap(flex, pair('m-laser', 'm-beam')); swap(['doors+locks'], pair('m-1', 'm-2')); swap(['lights'], pair('m-3', 'lights')); swap(['atc'], {id: 'm-jett'});
  } else if (i.mode === 'salvage' && jobs.includes('SALVAGE')) {
    swap(flex, pair('s-left', 's-right')); swap(['doors+locks'], pair('s-all', 's-mod')); swap(['lights'], pair('s-nar', 's-wid')); swap(['atc'], pair('s-frac', 's-dis'));
  } else swap(['atc'], pair('atc', 'more'));
  return {...D, ops, list: L};
}
/* NAV has no guns mode: the game goes between quantum and scan mode there */
const jbOp = (o, master) => o === 'GUNS' && master === 'nav' ? 'QT' : o;
/* the deck changed under the finger: no taps for 300 ms */
const jbFresh = (at, now) => now - at < 300;
/* does an open choice stay? a: when it opened, b: now, both {t (ms), seat, ship, sd, ma, crit: [names]}. A new critical alert, MASTER WARNING,
   a self-destruct countdown or another seat closes it, the deck's keys have to be there. An alert from before it opened doesn't */
function jbStay(a, b) {
  return b.t - a.t < 8000 && b.seat === 'pilot' && b.ship === a.ship && !b.sd && !b.ma && b.crit.every(k => a.crit.includes(k));
}
if (typeof module !== 'undefined') Object.assign(module.exports, {jbDeck, jbStay, jbFresh, jbOp});
"""

JOBS_JS = r"""
/* ---------- job keys ---------- */
/* id: [icon, name, small text, action]. The game sends no state for these, they read "sent" */
const JB={'m-laser':['k-laser','LASER','type','v_toggle_mining_laser_type'],'m-beam':['k-beam','BEAM','high, low','v_mining_use_permanent_modifier'],
 'm-1':['k-mod','MOD 1','use','v_mining_use_consumable1'],'m-2':['k-mod','MOD 2','use','v_mining_use_consumable2'],'m-3':['k-mod','MOD 3','use','v_mining_use_consumable3'],
 's-left':['k-hl','LEFT','head','v_salvage_focus_left'],'s-right':['k-hr','RIGHT','head','v_salvage_focus_right'],'s-all':['k-h2','ALL','heads','v_salvage_focus_all_heads'],
 's-mod':['k-mod','MODULE','next','v_salvage_cycle_modifiers_focused'],'s-nar':['k-nar','NARROW','beam','v_salvage_decrease_beam_spacing'],'s-wid':['k-wid','WIDE','beam','v_salvage_increase_beam_spacing'],
 's-frac':['k-fract','FRACTURE','beam','v_salvage_focus_fracture'],'s-dis':['','DISINTE-<br>GRATE','beam','v_salvage_focus_disintegrate'],
 'tur1':['k-tur','TURRET 1','enter','v_enter_remote_turret_1'],'tur2':['k-tur','TURRET 2','enter','v_enter_remote_turret_2'],'tur3':['k-tur','TURRET 3','enter','v_enter_remote_turret_3'],
 'dock':['k-dock','DOCKING','request','v_toggle_docking_request'],'load':['k-load','LOADING AREA','request','v_atc_loading_area_request']};
BTN['m-jett']={icon:'k-jett',l:'JETTISON',kind:'guard',act:'v_jettison_volatile_cargo'};
/* a pick closes the choice */
press=(o=>id=>{if(JBP.id&&JBC[JBP.id]().includes(id))JBP.id=null;return o(id)})(press);
keyAct=(o=>id=>JB[id]?[JB[id][3],null]:o(id))(keyAct);
/* a key that asks which one: the choices take the whole deck until one is tapped, for 8 s at most */
const JBP={id:null,h:0,at:null},JBC={turrets:()=>['tur1','tur2','tur3'].slice(0,jbTurrets()),more:()=>['dock','load']};
const jbTurrets=()=>VK()!=='space'?0:Math.min(3,SH().turrets.filter(t=>t.kind==='r'&&t.ctl==='both').length);
const jbSub=(id,s)=>{const p=pendSub(id);return p?p.charAt(0)+p.slice(1).toLowerCase():s};
const jbSent=(id,s)=>jbSub(JBC[id]().find(k=>PEND[k]),s);
const jbNow=()=>({t:Date.now(),seat,ship:shipK,sd:!!SD,ma:waOn(),crit:Object.keys(K2.lv||{}).filter(k=>K2.lv[k]===2).concat(MODEL.ann&&MODEL.ann.misl==='maj'?['misl']:[],K2.lw==='pull'?['pull']:[])});
function jbPick(id){JBP.id=id==='close'||JBP.id===id?null:id;JBP.at=jbNow();deckRedraw()}
/* half a slot: [action, icon, name, small text, lit] */
function jbHalf(id){const J=JB[id];if(J)return ['press:'+id,J[0],J[1],jbSub(id,J[2])];
 if(id==='more')return ['pick:more','k-dock','MORE',jbSent('more','other')];
 const b=BTN[id],on=STATE[b.st];return ['press:'+id,{doors:'doors',locks:'lock',lights:'lights',atc:'atc'}[id],b.l,jbSub(id,b.st?on==null?'—':on?b.on:b.off:'request'),!!on]}
/* what the deck draws for a job key, null for any other */
function jbKey(b){const id=b.id,p=(PEND[id]?' p-'+PEND[id].ph:'');if(b.pair)return {sg:b.pair.map(jbHalf)};
 if(id==='turrets')return [id,'pick:turrets','k-tur','TURRETS',jbSent(id,'choose'),''];
 if(JB[id])return [id,'press:'+id,JB[id][0],JB[id][1],jbSub(id,JB[id][2]),p];
 if(id.startsWith('job-')){const o=id.slice(4),on=MODEL.opMode===OPACT[o][1],k='op-'+o;return [id,'op:'+o,o==='MINING'?'i-mine':'i-salv',o,PEND[k]&&PEND[k].ph!=='ok'?jbSub(k,'mode'):on?'on':'mode',on?'on':'']}
 return null}
function jbChoice(){if(JBP.id&&!jbStay(JBP.at,jbNow()))JBP.id=null;if(!JBP.id)return null;const L=JBC[JBP.id]();return L.length?L.map(id=>jbKey({id})).concat([['close','pick:close','k-x','CLOSE','','']]):null}
buildDeck=(o=>c=>{const D=o(c+1);if(seat!=='pilot'||!D.master||!D.ops.length)return o(c);const J=jbDeck(D,{mode:MODEL.opMode,turrets:jbTurrets(),room:c});J.list=J.list.map(b=>b.pair||b.l||!BTN[b.id]?b:{id:b.id,...BTN[b.id]});return J})(buildDeck);
"""
