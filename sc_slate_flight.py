"""MAIN in flight, on a tablet lying down: the speed as one large number with the boost arc under it, hull and shields set in, health and the
contract in one line, so the map gets the room. The boost arc stands at the same place in a fight."""

FLIGHT_MODEL_JS = r"""
/* boost: a share of the arc, both ends run to the middle. b: {reserves, critical}. null: the ship sends none */
function flBoost(b) {
  const v = b && b.reserves != null && !isNaN(b.reserves) ? Math.max(0, Math.min(100, Math.round(b.reserves))) : null;
  return v == null ? null : {v, full: v >= 100, low: !!b.critical, dash: v + ' 100', off: v / 2 - 50};
}
/* one line under the map: only for a plain contract and without a squad strip, both need their room */
const flLine = x => !!x.plain && !x.squad;
if (typeof module !== 'undefined') Object.assign(module.exports, {flBoost, flLine});
"""

FLIGHT_CSS = r"""
.rwx.rw1 #mn{grid-template-rows:minmax(0,1fr) 72px 104px}
#fl.rwl{display:flex;flex-direction:column;padding:9px 12px;gap:0}#fl.rwl>*+*{box-shadow:none}#fl.rwl>:is(.fu,.gg,.ann){padding:0}.rwl .nof{display:none!important}
#fl.rwl>.nsp{flex:none;background:#07090b;box-shadow:var(--well),0 0 0 1px #2a3138;border-radius:7px;padding:9px 13px 12px}.nsp>i,.ngs i{display:flex;align-items:center;gap:7px;font-size:14px;font-weight:600;letter-spacing:.08em;color:var(--lb)}.nsp>i .ic,.ngs i .ic{width:19px;height:19px}
.nsp>span{display:block;text-align:right;white-space:nowrap;line-height:76px;height:74px;margin-top:-6px;font-variant-numeric:tabular-nums}.nsp #sn{font-size:86px;letter-spacing:-.02em}.nsp #sn.lg{font-size:66px}.nsp #su{text-decoration:none;font-size:21px;font-weight:600;color:var(--lb);margin-left:7px}
#narc{display:block;width:100%;height:56px;overflow:visible}#narc path{fill:none}#narc .bk{stroke:#000;stroke-width:13}#narc .tr{stroke:#2b343d;stroke-width:9}#narc .fi{stroke:#eef4f9;stroke-width:9;filter:drop-shadow(0 0 5px #dfeaf5a0)}#narc .z1{stroke:var(--am);stroke-width:2.6}#narc .z2{stroke:var(--rd);stroke-width:2.6}#narc .tk{stroke:#aab6c1;stroke-width:1.5}
#narc text{font-size:15px;font-weight:600;fill:#b3bec8;letter-spacing:.06em;text-anchor:middle}#narc .v{font-size:23px;font-weight:700;fill:var(--tx);letter-spacing:0}#narc.low .fi{stroke:var(--am);filter:none}#narc.low .v{fill:var(--am)}#narc.full :is(.bk,.z1,.z2,.tk){opacity:0}#narc.full .tr{stroke-width:2.5}#narc.full .fi{stroke:#8d99a5;stroke-width:2.5;filter:none}#narc.full .v{fill:#a9b4bf}#narc.no{visibility:hidden}
#nsb{height:17px;margin-top:6px;position:relative}#nsb em{position:absolute;top:-4px;bottom:-4px;width:3px;margin-left:-1px;background:#fff;border-radius:1px;box-shadow:0 0 0 1px #000}#nsb.qt>i{--f1:#e6dfff;--f2:#a48bff;--f3:#6a50c8}#nsb.qt em{display:none}.nsp .lim{margin-top:13px}
#fl.rwl>.ngs{flex:none;display:grid;grid-template-columns:1fr 1fr;gap:7px;margin-top:8px;padding:0;box-shadow:none}.ngs>div{background:#07090b;box-shadow:var(--well),0 0 0 1px #2a3138;border-radius:7px;padding:7px 11px 15px;min-width:0}.ngs i{font-size:13px;letter-spacing:.05em}.ngs b{display:block;font-size:44px;line-height:46px;font-variant-numeric:tabular-nums;white-space:nowrap}.ngs b u{text-decoration:none;font-size:20px;color:var(--lb);margin-left:3px}
.ngs .gn:not(.a):not(.r)>i{--f1:#c9ffe0;--f2:#4fe08f;--f3:#1f8a50}.ngs .bl:not(.a):not(.r)>i{--f1:#cfe3ff;--f2:#5aa0ff;--f3:#2a5fb0}.rwf #fl.rwl>.ngs,.rwf #fl.rwl>#ann{display:none}
#fl.rwl>:is(#hz,#phS){margin:9px -12px 7px;flex:1 1 0;min-height:0}.rwl .gg{visibility:hidden}.rwl .gg.on{visibility:visible}.rwl .fu,.rwl .gg{flex:none}.rwl #ann{flex:none;margin-top:7px}.rwx.kb #num{display:none!important}
/* 1024 x 768 */
.rws #fl.rwl{padding:7px 9px}.rws .nsp>span{line-height:56px;height:54px;margin-top:-10px}.rws .nsp #sn{font-size:60px}.rws .nsp #sn.lg{font-size:50px}.rws #narc{height:48px}.rws #nsb{margin-top:2px;height:14px}.rws .nsp .lim{margin-top:10px}.rws .ngs b{font-size:34px;line-height:34px}.rws .ngs .bar{height:11px}.rws #fl.rwl>:is(#hz,#phS){margin:7px -9px 4px}
/* health and the contract in one line */
.rw1 #you{display:flex;align-items:center;gap:14px;padding:0 14px}.rw1 #you>h3>em{display:none}.rw1 #you>h3{order:2;flex:none;font-size:14px;letter-spacing:0}.rw1 #you #inj b:not(.a):not(.r){display:none}.rw1 #you .hp{flex:1;height:auto;grid-template-columns:auto minmax(60px,1fr) auto}.rw1 #you .hp b{font-size:31px}.rw1 #you #youf{display:none}
.rw1 #you .vit{order:3;display:flex;gap:8px;margin:0;flex:none}.rw1 #you .vit>span:not(.a1):not(.r1){display:none}.rw1 #you .vit:not(:has(.a1,.r1)){display:none}
.rw1 #pinc{display:flex;flex-wrap:wrap;align-content:center;height:100%;column-gap:12px}.rw1 #pinc h3{order:2;margin-left:auto;flex:none}.rw1 #pinc h3 em{font-size:0;gap:0}.rw1 #pinc h3 em>.ic{display:none}.rw1 #pinc h3 .pn{font-size:13px}.rw1 #pinc .ti{flex:1 1 0;min-width:0;margin:0;font-size:18px}.rw1 #pinc .ob{order:3;flex:0 0 100%}.rw1 #pinc .ob~.ob{display:none}
/* an alert takes the whole line */
.rwx #mn:has(#pin .al,#pin .sh) #you{display:none}.rwx #pin:has(.al,.sh){grid-column:1/3}
.rwx #pin .al{display:flex;flex-direction:row;align-items:center;gap:18px;padding:4px 50px 4px 16px}.rwx #pin .al .tm{min-width:0;display:flex;align-items:baseline;gap:8px}.rwx #pin .al .tm b{font-size:54px;line-height:56px}.rwx #pin .al>div:nth-child(2){flex:1;padding:0}.rwx #pin .al span{font-size:24px;line-height:28px}.rwx #pin .al em{font-size:17px;line-height:21px}.rwx #pin .al em.w{display:none}.rwx #pin .al .t2{display:block;border-left:1px solid #ffffff30;padding:0 0 0 14px;box-shadow:none}
.rwx #pin .al button.go{flex:none;width:auto;height:56px;grid-template-columns:34px auto;grid-template-rows:auto auto;padding:0 16px;font-size:16px}.rwx #pin .al button.go .wl{grid-row:1/3}.rwx #pin .al button.x{width:44px;height:44px;top:50%;margin-top:-22px}
"""

FLIGHT_JS = r"""
/* ---------- MAIN in flight ---------- */
let PLAIN=false,NLK='';const FLARC=(()=>{const R=300,A=22,cx=134,cy=-258,P=(a,r)=>{const t=(180+a)*Math.PI/180;return`${(cx+r*Math.sin(t)).toFixed(1)} ${(cy-r*Math.cos(t)).toFixed(1)}`},a=(e,r,c,x='')=>`<path class="${c}" ${x} d="M${P(e,r)}A${r} ${r} 0 0 0 ${P(-e,r)}"/>`;
 return a(A+.7,R,'bk')+a(A,R,'tr')+a(A,R,'fi','pathLength="100"')+a(A*.25,R-7.5,'z1')+a(A*.1,R-7.5,'z2')+Array.from({length:11},(_,i)=>{const t=-A+i*A/5;return`<path class="tk" d="M${P(t,R+7)}L${P(t,R+12)}"/>`}).join('')+`<text x="${cx}" y="25">BOOST <tspan class="v"></tspan><tspan dx="1">%</tspan></text>`})();
/* the column: the same names inside as before, so the same numbers go in */
const flCol=q=>`<div class="nsp"><i>${ic('x-speed')}<span id="sl"></span></i><span><b id="sn"></b><u id="su"></u></span><svg id="narc" viewBox="0 0 268 56" preserveAspectRatio="xMidYMid meet">${FLARC}</svg><div class="bar cells" id="nsb"><i></i><em style="left:35%"></em><em style="left:60%"></em></div><div class="lim" id="lim"></div></div>
 <div class="ngs"><div><i>${ic('x-hull')}HULL</i><b id="nch"></b><div class="bar cells gn" id="nbh"><i></i><s class="e" style="width:35%"></s><s class="c" style="left:35%;width:35%"></s></div></div><div><i>${ic('i-shield')}SHIELDS</i><b id="ncs"></b><div class="bar cells bl" id="nbs2"><i></i><s class="e" style="width:15%"></s><s class="c" style="left:15%;width:35%"></s></div></div></div>
 <section id="hz"><canvas></canvas><button id="jump" type="button" data-a="jump" hidden><b>JUMP</b><small></small></button></section>
 <div class="gg"><i>${ic('x-g')}G</i><div class="bar" id="bg"><i></i></div><b class="n" id="ng2"></b></div>${row('h2','x-h2','H₂',1)}${q?row('qt','i-qt','QT',1):''}${annH()}<div class="nof"><div id="sg"></div><span id="gear"></span><span id="md"></span><div id="sys"></div><div id="env"></div></div>`;
function flView(){const e=Q('#nsb');if(!e)return;const M=MODEL,f=M.flight,trav=(f.quantum||{}).state==='traveling',[a,b,c]=SPDS(),v=trav?(S.qs||0)*100:k2SpeedF(f.speed||0,a,b,c)*100;st(e.firstChild,'width',cl2(v,0,100).toFixed(1)+'%');cls(e,'qt',trav);const sn=Q('#sn');cls(sn,'lg',sn.textContent.length>4);
 const B=flBoost(f.boost),n=Q('#narc'),k=B?[B.v,B.low].join():'-';if(n._k!==k){n._k=k;n.setAttribute('class',!B?'no':B.full?'full':B.low?'low':'');if(B){const p=n.querySelector('.fi');p.style.strokeDasharray=B.dash;p.style.strokeDashoffset=B.off;n.querySelector('.v').textContent=B.v}}
 const h=M.hull,hl=lv(h,70,35),t=k2Shield(),ns=NOSH(),off=S.off,sl=t==null||off||ns?0:lv(t,50,15),set=(q,v,l)=>{const x=Q(q);st(x.firstChild,'width',cl2(v||0,0,100).toFixed(1)+'%');cls(x,'a',l===1);cls(x,'r',l===2)};
 put(Q('#nch'),`<span class="${LC[hl]||(h==null?'d':'g')}">${h==null?'—':Math.round(h)+'<u>%</u>'}</span>`);set('#nbh',h,hl);put(Q('#ncs'),`<span class="${ns||off||t==null?'d':LC[sl]}"${ns||off||t==null||sl?'':' style="color:var(--bl)"'}>${ns?'NONE':t==null?'—':off?'OFF':Math.round(t)+'<u>%</u>'}</span>`);set('#nbs2',ns||off?0:t,sl);
 cls(Q('#fl .gg'),'on',f.g!=null&&f.g>(f.gMax||5)*.6)}
/* the frame around it. The line under the map gets lower, the map takes what is left */
function flStep(){const on=rowOn()&&flLine({plain:PLAIN,squad:RTC.contains('sqh')}),k=on+'';if(k!==NLK){NLK=k;RTC.toggle('rw1',on);MB.sig='';FTK=''}cls(Q('#fl'),'rwl',!!Q('#nsb'))}
"""
