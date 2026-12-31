"""MAIN on a phone held upright, in a ship: the tablet's fight and flight pages in another order, everything needed on one screen.

The same numbers, drawings and rules as on the tablet (sc_slate_fight, sc_slate_flight, sc_slate_row). Health, the lists and the map's keys follow
below the keys in flight. On foot, at a gun, in a vehicle and with the phone lying down the page is the one from before."""

PHONE_MODEL_JS = r"""
/* the four keys over the fixed ones, per moment. The one place to change them. A ship without one takes the next from ROW_NEXT */
const PH_FOUR = {fight: ['cm:decoy', 'cm:noise', 'pg:p', 'guard:eject', 'op:SCAN'], flight: ['press:qt', 'press:gear', 'press:ping', 'press:atc'], landed: ['press:doors', 'press:gear', 'press:locks', 'press:atc']};
/* L: the keys as in rowSplit. Two rows of four: the moment's, then NAV, SCM, the mode and MORE at the same place all the time */
function rowPhone(L, moment) {
  const at = a => L.find(q => q[0] === a), rest = L.filter(q => q[0].startsWith('op:') && q[0] !== 'op:SCAN'), fix = [at('press:mm-nav'), at('press:mm-scm'), rest.find(q => q[6]) || rest[0]], four = [];
  for (const a of [...PH_FOUR[moment], ...ROW_NEXT]) { const q = at(a); if (q && four.length < 4 && !four.includes(q)) four.push(q); }
  const row = [...four, ...Array(4 - four.length).fill(null), ...fix].map(q => q || null);
  return {row, more: L.filter(q => !row.includes(q)), four: four.map(q => q[0])};
}
if (typeof module !== 'undefined') Object.assign(module.exports, {rowPhone, PH_FOUR});
"""

PHONE_CSS = r"""
.rwp #mn{position:relative;grid-template-columns:repeat(6,minmax(0,1fr));gap:5px;--pin:96px;--rest:calc(364px + var(--pin))}.rwp.rw1 #mn{--pin:52px}.rwp #mn>*,.rwp :is(#ft,#fl)>*,.rwp #ftd>*{grid-column:1/-1;margin:0}
.rwp :is(#sc,#mm,#scP,#ovr),.rwp #fl>:is(.gg,.nof){display:none!important}.rwp #fl.rwl{display:contents}.rwp #you{order:10!important}.rwp #more{order:12!important}
/* flight */
.rwp #fl.rwl>.nsp{order:1;height:92px;padding:7px 12px 9px;display:grid;grid-template-columns:minmax(0,1fr) 172px;grid-template-rows:18px 1fr 14px;column-gap:10px;background:#07090b;box-shadow:var(--well),0 0 0 1px #2a3138}.rwp .nsp>i{font-size:12px;grid-area:1/1}.rwp .nsp>span{grid-area:2/1;text-align:left;margin:0;height:auto;line-height:46px}.rwp .nsp #sn{font-size:52px}.rwp .nsp #sn.lg{font-size:36px}.rwp .nsp #su{font-size:17px}
.rwp #narc{grid-area:1/2/3/3;height:56px;margin:2px 0 0;align-self:center}.rwp #nsb{grid-area:3/1/4/3;height:13px;margin:0}.rwp .nsp .lim{display:none}
.rwp #fl.rwl>.ngs{order:2;height:58px;margin:0;gap:5px;background:none;box-shadow:none;border-radius:0}.rwp .ngs>div{padding:6px 12px 11px;display:grid;grid-template-columns:auto 1fr;align-items:center;row-gap:3px}.rwp .ngs i{font-size:12px}.rwp .ngs b{font-size:27px;line-height:27px;text-align:right}.rwp .ngs .bar{grid-column:1/3;height:10px}
.rwp #fl.rwl>#hz{order:3;height:max(72px,calc(var(--vh) - var(--rest)));margin:0;flex:none}.rwp #fl.rwl>.fu{order:4;height:28px;grid-column:1/4;padding:0 10px;grid-template-columns:44px minmax(0,1fr) 42px;gap:6px}.rwp #fl.rwl>.fu:nth-of-type(odd){grid-column:1/4}.rwp #fl.rwl>#rh2~#rqt{grid-column:4/7}
.rwp #fl.rwl>#ann{order:5;height:42px;margin:0;padding:2px;gap:2px}.rwp #ann i{height:18px;line-height:19px;font-size:12px}
.rwp #pin{order:6;height:var(--pin);min-height:0;padding:4px 12px;overflow:hidden}.rwp.rw1 #pinc .ti{font-size:16px;line-height:20px}.rwp.rw1 #pinc .ob{height:20px;font-size:13px}
/* fight */
.rwp #ft{display:none}.rwp.rwf #ft,.rwp.rwf #ftd{display:contents}.rwp.rwf #mn{overflow:hidden}.rwp.rwf #fl.rwl>:is(#hz,.fu,.ngs),.rwp.rwf :is(#you,#more),.rwp #ftd>:is(h3,button,#fvc){display:none}
.rwp #fts{order:1;height:calc(var(--vh) - 286px)}.rwp #ftd>#fdl{order:2;height:46px;display:grid;grid-auto-flow:column;grid-auto-columns:minmax(31%,1fr);gap:7px;padding:3px;overflow-x:auto;overflow-y:hidden;scrollbar-width:none;border-radius:7px;background:var(--panel)}.rwp #fdl .fdm{padding:0 12px;display:flex;gap:9px;align-items:center}.rwp #fdl .fdm svg.ic{width:22px;height:22px;flex:none}.rwp #fdl .fdm span{font-size:12px;line-height:15px}.rwp #fdl .fdm b{font-size:19px;line-height:19px}.rwp .fdm em{right:14px;top:7px;width:16px;height:5px}.rwp #fdl .ok{align-self:center;text-align:center;font-size:15px;padding:0}.rwp #fdl .fcd>u{display:none}
.rwp.rwf #fl.rwl>.nsp{order:3;grid-column:1/5;height:62px;padding:5px 10px;grid-template-columns:minmax(0,1fr) 138px;grid-template-rows:14px 1fr;column-gap:6px}.rwp.rwf .nsp #sn{font-size:42px}.rwp.rwf .nsp #sn.lg{font-size:32px}.rwp.rwf .nsp>span{line-height:36px}.rwp.rwf .nsp #su{font-size:13px;margin-left:3px}.rwp.rwf #nsb{display:none}.rwp.rwf #narc{height:48px}
.rwp #ftd>#fcm{order:4;grid-column:5/7;height:62px;padding:4px 12px;display:grid;align-content:center}.rwp #fcm p{height:25px}.rwp #fcm p i{font-size:12px;gap:6px;letter-spacing:.02em}.rwp #fcm p .ic{width:17px;height:17px}.rwp #fcm p b{font-size:21px}.rwp #fcm p:nth-of-type(3),.rwp #fcm>u{display:none}
.rwp.rwf #pin{height:0;padding:0;margin:-5px 0 0;background:none;box-shadow:none}
.rwp .fsd{width:120px}.rwp .fsd b{font-size:46px;line-height:42px}.rwp .fsd i{font-size:12px}.rwp .fsd:is(.c2,.c3) b{font-size:66px;line-height:58px}.rwp .fsd:is(.F,.S):is(.c2,.c3) b{font-size:54px;line-height:44px}.rwp .fsd:is(.F,.S){top:8px;margin-left:-60px}.rwp .fsd.B{bottom:6px;margin-left:-60px}.rwp .fsd.L{left:-14px}.rwp .fsd.R{right:-14px}.rwp .fsd.of b{font-size:32px}
/* an alert covers 66 px of the picture: ship and numbers move up */
.rwp.rwfa .fsd.B{bottom:70px}.rwp.rwfa .fsd:is(.L,.R){top:max(100px,calc(50% - 76px))}
@media (max-width:375px){.rwp.rwf #fl.rwl>.nsp{grid-template-columns:minmax(0,1fr) 112px}.rwp.rwf .nsp #sn{font-size:34px}.rwp .fsd b{font-size:38px;line-height:36px}.rwp .fsd:is(.L,.R):is(.c2,.c3) b{font-size:50px;line-height:44px}}
.rwp #fhu{left:6px;top:6px;width:112px;padding:7px 12px 14px}.rwp #fhu>i{font-size:12px}.rwp #fhu>b{font-size:34px;line-height:34px}.rwp #fhu>b u{font-size:16px}.rwp #fhu .bar{height:11px}.rwp #fhu>u{display:none}
#fts>button{position:absolute;right:6px;top:6px;width:48px;height:44px;border-radius:6px;font-size:0;display:none;place-items:center;color:#0b0d10;background:linear-gradient(180deg,#f3f7fa,#cdd7e0 40%,#b5c0cb);box-shadow:inset 0 1px 0 #fff,0 0 0 1px #000}#fts>button .ic{width:24px;height:24px}.rwp #fts>button{display:grid}
/* an alert lies over the lower edge of the ship or the horizon, never over a key */
.rwp #alc:not(:empty){height:62px;border-radius:7px;box-shadow:0 0 0 1px #000,0 -4px 16px #000}.rwp #pin .al{display:flex;align-items:center;gap:12px;padding:3px 46px 3px 12px}.rwp #pin .al .tm{min-width:0;display:flex;align-items:baseline;gap:5px}.rwp #pin .al .tm b{font-size:38px;line-height:40px}.rwp #pin .al>div:nth-child(2){flex:1;padding:0}.rwp #pin .al span{font-size:17px;line-height:20px}.rwp #pin .al em{font-size:13px;line-height:16px}.rwp #pin .al :is(em.w,.t2){display:none}.rwp #pin .al button.go{flex:none;width:auto;max-width:150px;height:48px;padding:0 10px;font-size:13px}.rwp #pin .al button.x{width:44px;height:44px;right:2px;top:50%;margin-top:-22px}
/* two rows of four */
.rwp #deck{order:7;height:116px;grid-auto-rows:50px;grid-template-rows:none;gap:6px;padding:5px;align-content:start}.rwp #deck .k,.rwp #rmt .k{grid-template-columns:minmax(0,1fr);grid-template-rows:19px 14px 12px;justify-items:center;align-content:center;padding:2px 3px;text-align:center}.rwp #deck .k .wl,.rwp #rmt .k .wl{grid-row:1;width:19px;height:19px}.rwp #deck .k .wl .ic,.rwp #rmt .k .wl .ic{width:14px;height:14px}
.rwp #deck .k>span,.rwp #rmt .k>span{font-size:13px;line-height:14px;letter-spacing:0;align-self:center}.rwp #deck .k small,.rwp #rmt .k small{font-size:11.5px;line-height:12px;align-self:center;white-space:nowrap;max-width:100%;overflow:hidden;text-overflow:ellipsis}.rwp #deck .k .lp,.rwp #rmt .k .lp{right:6px;top:5px;width:11px;height:4px}.rwp #deck .gd,.rwp #rmt .gd{padding-top:7px;grid-template-rows:14px 14px 12px}.rwp :is(#deck,#rmt) .gd::before{height:5px}.rwp #deck .gd .wl,.rwp #rmt .gd .wl{width:14px;height:14px}.rwp #deck .gd .wl .ic,.rwp #rmt .gd .wl .ic{width:12px;height:12px}
.rwp #rmt{left:0;right:0;bottom:calc(100% - var(--vh) + 121px);height:auto;max-width:none;grid-auto-flow:row;grid-template-columns:repeat(4,minmax(0,1fr));grid-auto-columns:auto;grid-auto-rows:50px;gap:6px;padding:7px}.rwp #rmt[hidden]{display:none}.rwp #rmt .gd>span{font-size:11.5px;letter-spacing:-.02em;white-space:nowrap}
"""

PHONE_JS = r"""
/* ---------- MAIN on a phone held upright ---------- */
const phOn=()=>phone&&!RTC.contains('phl')&&seat==='pilot'&&!foot&&S.life==='ok'&&!S.br&&MODEL.live&&!!MODEL.ship&&VK()==='space';let PHB='';
{const s=FQ('#fts'),b=document.createElement('button');b.dataset.a='cv';b.setAttribute('aria-label','Back');b.innerHTML='<svg class="ic" viewBox="0 0 24 24"><path d="M6 6l12 12M18 6L6 18"/></svg>';s.append(b)}
/* where the alert lies. Asked again when the page or the moment changes */
function phStep(){if(!phOn()){if(PHB){PHB='';st(Q('#alc'),'bottom','')}return}const e=FTO?FQ('#fts'):Q('#fl>#hz'),k=[innerHeight,FTO,e&&e.offsetTop,e&&e.offsetHeight].join();if(!e||k===PHB)return;PHB=k;st(Q('#alc'),'bottom',Math.round(innerHeight-Q('#mn').getBoundingClientRect().top-e.offsetTop-e.offsetHeight+4)+'px')}
"""
