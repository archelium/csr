"""Kestrel on very wide, short screens (Corsair Xeneon Edge, 2560 x 720) and the same screen upright.

layout() in sc_slate.py sets `wide` or `tall` on #app from 2.8:1 on, lays the page out at 520 px on the short side and draws it
larger or smaller to fill the screen. Corsair supports only 100 % Windows scaling there: 44 px would be 6 mm without it.
Phones stop at about 2.4:1 and keep their own layout."""

WIDE_MODEL_JS = r"""
/* a bar: far longer than a phone or an ultrawide monitor. Desks with a 1440 px high super ultrawide keep the tablet layout */
function isBar(w, h) {
  const a = Math.max(w, h), b = Math.min(w, h);
  return b >= 300 && b <= 1100 && a / b >= 2.8;
}
if (typeof module !== 'undefined') Object.assign(module.exports, {isBar});
"""

WIDE_CSS = r"""
/* ===== wide and tall: a bar like the Xeneon Edge ===== */
#app:is(.wide,.tall) .brand{display:none!important}
#app.wide{--hzw:48%}#app.tall{--hzw:46%}
/* flight: numbers left, horizon right at full height */
#app:is(.wide,.tall) #k2f{position:relative;grid-template-columns:minmax(0,.88fr) minmax(0,1.12fr);grid-template-rows:none!important;grid-auto-rows:max-content;align-content:space-between;gap:4px 6px;padding:4px calc(var(--hzw) + 6px) 4px 10px}
#app:is(.wide,.tall) #k2f>.k2t.k2alt{position:absolute;grid-area:auto;top:4px;bottom:4px;right:10px;width:calc(var(--hzw) - 10px);min-height:0}
#app:is(.wide,.tall) #k2f .k2row{grid-template-columns:62px 1fr 44px}
#app:is(.wide,.tall) #k2f .k2env .k2s{grid-template-columns:76px minmax(0,1fr);column-gap:6px}#app:is(.wide,.tall) #k2f .k2env .ch{flex-wrap:nowrap}
#app:is(.wide,.tall) #k2f>.k2s:is([data-f=ifcs],[data-f=pwr]){padding:0 5px;gap:4px}#app:is(.wide,.tall) #k2f>.k2s:is([data-f=ifcs],[data-f=pwr]) .lb{letter-spacing:.02em}#app:is(.wide,.tall) #k2f>.k2s .k2k{letter-spacing:0;padding:3px 4px}
#app.wide #k2f .k2alt:not(.hzveh) .tv .n{font-size:38px}#app.tall #k2f .k2alt:not(.hzveh) .tv .n{font-size:34px}
#app:is(.wide,.tall) #k2f .k2side{padding:3px 8px}#app:is(.wide,.tall) #k2f .k2side .lb{letter-spacing:.06em}#app:is(.wide,.tall) #k2f .k2side .k2s{gap:5px}
/* gunner: guns and hull side by side */
#app:is(.wide,.tall) #k2g{grid-template-columns:minmax(0,1fr) minmax(0,1fr);align-content:start;align-items:stretch}#app:is(.wide,.tall) #k2g .gun .gn{white-space:normal}#app:is(.wide,.tall) #k2g>.lb:last-child{display:none}
/* the top bar's keys take the bar's whole height */
#app:is(.wide,.tall) .threat :is(#k2net,#k2afk){position:relative}#app:is(.wide,.tall) .threat :is(#k2net,#k2afk)::before{content:"";position:absolute;inset:-9px -3px}
/* PINNED and YOU in a narrow column */
#app:is(.wide,.tall) .msncard .mgrid{grid-template-columns:minmax(0,1fr)!important;gap:8px}
#app:is(.wide,.tall) .msncard .title{white-space:normal;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
#app:is(.wide,.tall) .msncard .obj{white-space:normal!important}
#app:is(.wide,.tall) .msncard .mside{border-left:0!important;padding-left:0!important;display:flex;gap:16px}
#app:is(.wide,.tall) .k2y .hrow{grid-template-columns:auto minmax(0,1fr) auto;gap:8px}#app:is(.wide,.tall) .k2y .hrow .lb{letter-spacing:.08em}#app:is(.wide,.tall) .k2y .hrow .n{font-size:22px}
#app:is(.wide,.tall) .k2y .chips{justify-content:space-between;gap:4px}
/* keys fill their rows, whatever the ship has */
#app:is(.wide,.tall):not(.onfoot) #page-ship .deck.seat{display:flex!important;flex-wrap:wrap;gap:7px;margin:0}
#app:is(.wide,.tall) #page-ship .deck.seat>*{flex:1 1 22%;min-height:0!important;height:auto;min-width:0}
#app:is(.wide,.tall) #page-ship .deck.seat>:is(.split,.opm,.guard){flex:2 1 46%}
#app.wide.gunner #page-ship .deck.seat>*{flex:1 1 100%}#app.tall.gunner #page-ship .deck.seat>*{flex:1 1 30%}#app:is(.wide,.tall) #page-ship .deckinfo{display:none}
#app:is(.wide,.tall) #page-ship .deck.foot{gap:7px;margin:0;grid-auto-rows:minmax(0,1fr)}#app:is(.wide,.tall) #page-ship .deck.foot>*{min-height:0!important;height:auto}
/* the MAP tab takes its room from DEFENSE only: nothing else moves when the view changes */
#app.cview:is(.wide,.tall):not(.phone) #page-ship.on{padding-left:5px}#app.cview:is(.wide,.tall):not(.phone) #page-ship .defense{margin-left:21px}
/* the line from an alert card to its value would cross the numbers between them. The brackets on the value stay */
#app:is(.wide,.tall)~#k2layer #k2lead{display:none}
/* suit in two columns. MISSION is in PINNED already, PARTY stays */
#app:is(.wide,.tall) #k2s{grid-template-columns:minmax(0,1fr) minmax(0,1fr);grid-template-rows:20px repeat(6,minmax(0,1fr)) auto;grid-auto-rows:auto;align-content:stretch;align-items:center;gap:6px 16px;padding:4px 10px}
#app:is(.wide,.tall) #k2s>.hd{grid-column:1/3}
#app:is(.wide,.tall) #k2s>.hb{grid-column:1;grid-row:2/5;align-self:stretch}#app:is(.wide,.tall) #k2s>.hp{grid-column:1;grid-row:5/8;align-self:stretch}
#app:is(.wide,.tall) #k2s>:not(.hd,.hb,.hp,.wal){grid-column:2}
#app:is(.wide,.tall) #k2s>[data-f=air]{grid-row:2}#app:is(.wide,.tall) #k2s>.env{grid-row:3;white-space:nowrap}#app:is(.wide,.tall) #k2s>[data-f=o2]{grid-row:4}#app:is(.wide,.tall) #k2s>[data-al=food]{grid-row:5}#app:is(.wide,.tall) #k2s>[data-al=water]{grid-row:6}
#app:is(.wide,.tall) #k2s>.k2msn{grid-row:7;border:0;background:none;padding:0}#app:is(.wide,.tall) #k2s>.k2msn::after{display:none}#app:is(.wide,.tall) #k2s>.k2msn>:not(:last-child){display:none}
#app:is(.wide,.tall) #k2s>.wal{grid-column:1;grid-row:8;border:0;padding:0}#app:is(.wide,.tall) #k2s>:is([data-f=rad],[data-f=bdl]){grid-row:8}
#app:is(.wide,.tall) #k2s .hb .big .n{font-size:58px}#app:is(.wide,.tall) #k2s .hp .row .n{font-size:40px}
#app.onfoot:is(.wide,.tall.portrait) .lastship .ls{grid-template-columns:78px minmax(0,1fr)!important;gap:6px 10px}#app.onfoot:is(.wide,.tall.portrait) .lastship .lsstats{grid-column:1/3!important}

#app:is(.wide,.tall) #k2s .air{letter-spacing:.02em;padding:6px 8px;gap:6px}#app:is(.wide,.tall) #k2s .air .lb{letter-spacing:.06em}

/* ---- wide: five columns, the same on foot ---- */
#app.wide #page-ship.on,#app.wide.cview #page-ship.on{gap:10px!important}
#app.wide:not(.onfoot) #page-ship.on,#app.wide.onfoot #page-ship.on{grid-template-columns:minmax(0,1.2fr) minmax(0,1fr) 500px 240px 280px!important;grid-template-rows:minmax(0,1fr) 152px!important}
#app.wide:not(.onfoot) #page-ship.on{grid-template-areas:"dmg def fly msn deck" "dmg def fly you deck"!important}
#app.wide.cview:not(.onfoot) #page-ship.on{grid-template-areas:"def def fly msn deck" "def def fly you deck"!important}
#app.wide.cview:not(.phone) #page-ship .defense{grid-template-columns:minmax(0,1fr) minmax(0,1.25fr) minmax(0,.95fr)}
#app.wide .hitr{grid-template-columns:12px auto minmax(0,1fr) auto;gap:6px;padding:0 6px}
#app.wide.onfoot #page-ship .mapp{grid-column:1!important;grid-row:1/3!important}
#app.wide.onfoot #page-ship .bodycard{grid-column:2!important;grid-row:1/3!important}
#app.wide.onfoot #page-ship .suitpanel{grid-column:3!important;grid-row:1/3!important}
#app.wide.onfoot #page-ship .msncard{grid-column:4!important;grid-row:1!important}
#app.wide.onfoot #page-ship .sidecol.foot{grid-column:4!important;grid-row:2!important}
#app.wide.onfoot #page-ship .deck.foot{grid-column:5!important;grid-row:1/3!important;grid-template-columns:1fr 1fr!important}
#app.wide .k2body .bmid2{grid-template-columns:minmax(0,.8fr) minmax(0,1.2fr);gap:8px}
#app.wide .k2body .k2s{grid-template-columns:92px minmax(0,1fr);column-gap:6px}
/* cards over PINNED, upright: icon, words, number, bar */
#app.wide~#k2dock:not(.sm){flex-direction:column}
#app.wide~#k2dock:not(.two):not(.sm) .k2card{grid-template-columns:minmax(0,1fr);grid-template-rows:auto auto;align-content:center;gap:14px;padding:16px}
#app.wide~#k2dock:not(.two):not(.sm) .k2card .ico{text-align:center}
#app.wide~#k2dock:not(.two):not(.sm) .k2card>div:last-child{grid-template-columns:minmax(0,1fr);row-gap:8px;align-self:auto}
#app.wide~#k2dock:not(.two):not(.sm) .k2card :is(.h,.v,.t,.bar){grid-column:1;grid-row:auto}
#app.wide~#k2dock:not(.two):not(.sm) .k2card .v .n{font-size:60px}#app.wide~#k2dock:not(.two):not(.sm) .k2card .h{font-size:14px;letter-spacing:.1em}#app.wide~#k2dock:not(.two):not(.sm) .k2card .t{font-size:14px;min-height:35px}
#app:is(.wide,.tall)~#k2dock .k2card .h button{width:44px;height:44px}
#app.wide~#k2share{grid-template-columns:minmax(0,1fr) auto;row-gap:10px;padding:16px}
#app.wide~#k2share .n{white-space:normal;display:-webkit-box;-webkit-line-clamp:3;-webkit-box-orient:vertical;font-size:22px}#app.wide~#k2share .d{white-space:normal;margin-top:6px}
#app.wide~#k2share>div:nth-of-type(1){grid-column:1/3;grid-row:2}#app.wide~#k2share .s{grid-column:2;grid-row:1}
/* pages, wide */
#app.wide.wide:not(.portrait):not(.phone) #page-sys.on{grid-template-columns:minmax(0,.8fr) minmax(0,.8fr) minmax(0,1.7fr);grid-template-rows:auto minmax(0,1fr)}
#app.wide.wide:not(.portrait):not(.phone) #page-sys>.two{grid-column:1;grid-row:1/3;grid-template-rows:auto minmax(0,1fr)}
#app.wide.wide:not(.portrait):not(.phone) #page-sys>.sysweap{grid-column:2;grid-row:1;max-height:270px;overflow:auto}#app.wide.wide:not(.portrait):not(.phone) #page-sys>.setpanel{grid-column:2;grid-row:2;min-height:0;overflow:auto}#app.wide .setgrid{grid-template-columns:1fr!important}
#app.wide.wide:not(.portrait):not(.phone) #page-sys>.syspanel{grid-column:3;grid-row:1/3;overflow:auto}
#app.wide.wide:not(.portrait):not(.phone) #page-sys .sysgrid{grid-template-columns:repeat(4,minmax(0,1fr))!important}
#app.wide.wide:not(.portrait):not(.phone) #page-msn.on{grid-template-columns:minmax(0,1.2fr) minmax(0,1fr) minmax(0,.8fr);grid-template-rows:minmax(0,1fr)}
#app.wide.wide:not(.portrait):not(.phone) #page-msn>#msnList{grid-column:1;grid-row:1;overflow:auto}#app.wide.wide:not(.portrait):not(.phone) #page-msn>#msnPinned{grid-column:2;grid-row:1;overflow:auto}#app.wide.wide:not(.portrait):not(.phone) #page-msn>#msnHist{grid-column:3;grid-row:1}
#app.wide.wide:not(.portrait):not(.phone) #page-feed.on{grid-template-columns:320px minmax(0,1fr)}
#app.wide #feedFull{columns:2;column-gap:28px}#app.wide #feedFull>*{break-inside:avoid}#app.wide #filters{gap:5px}#app.wide #filters button{padding-left:8px;padding-right:8px}
#app.wide .navgrid{grid-template-columns:minmax(0,1.7fr) minmax(0,1fr)}
#app.wide .navmapp .mapwrap{flex-direction:row}#app.wide .navmapp .mapwrap .dist{flex:0 0 300px;column-count:1!important;border-top:0!important;border-left:1px solid var(--line)!important;padding:2px 2px 2px 16px!important}
#app.wide .navmapp .mapwrap svg{height:100%}
#app.wide #page-you .youtop{grid-template-columns:minmax(0,1fr) 500px!important}
#app.wide #page-you .youside{display:grid!important;grid-template-columns:minmax(0,1fr) minmax(0,1fr)}
#app.wide #page-you .doll{display:grid!important;grid-template-columns:minmax(0,1fr) 190px;grid-template-rows:auto minmax(0,1fr);column-gap:14px}#app.wide #page-you .doll>.ph{grid-column:1/3}
#app.wide #page-you .dollgrid{grid-template-columns:minmax(0,1fr) 190px minmax(0,1fr)!important}
#app.wide #page-you .slots{display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:7px;align-self:stretch;align-content:stretch;grid-auto-rows:minmax(0,1fr)}#app.wide #page-you .slot{min-height:0;overflow:hidden}
#app.wide #page-you .carry{grid-template-columns:minmax(0,1fr)!important;margin:0;align-content:stretch;grid-auto-rows:minmax(0,1fr)}
#app.wide #dollFig.k2figs{min-height:0}

/* ---- tall: map, ship, flight, PINNED beside YOU, keys ---- */
#app.tall #page-ship.on{gap:10px!important}
#app.tall:not(.onfoot) #page-ship.on,#app.tall.portrait.onfoot #page-ship.on{grid-template-columns:minmax(0,1fr) 240px!important}
#app.tall:not(.onfoot) #page-ship.on{grid-template-rows:minmax(0,1.15fr) minmax(0,1fr) 440px 160px 290px!important;grid-template-areas:"dmg dmg" "def def" "fly fly" "msn you" "deck deck"!important}
#app.tall.cview:not(.onfoot) #page-ship.on{grid-template-areas:"def def" "def def" "fly fly" "msn you" "deck deck"!important}
#app.tall.portrait.onfoot #page-ship.on{grid-template-rows:minmax(0,.95fr) minmax(0,1.15fr) 370px 160px 200px!important}
#app.tall.portrait.onfoot #page-ship .mapp{grid-column:1/3!important;grid-row:1!important}
#app.tall.portrait.onfoot #page-ship .bodycard{grid-column:1/3!important;grid-row:2!important}
#app.tall.portrait.onfoot #page-ship .suitpanel{grid-column:1/3!important;grid-row:3!important}
#app.tall.portrait.onfoot #page-ship .msncard{grid-column:1!important;grid-row:4!important}
#app.tall.portrait.onfoot #page-ship .sidecol.foot{grid-column:2!important;grid-row:4!important}
#app.tall.portrait.onfoot #page-ship .deck.foot{grid-column:1/3!important;grid-row:5!important;grid-template-columns:repeat(3,1fr)!important}
#app.tall #page-ship .defense .defrow{min-height:0!important}
#app.tall .threat :is(.sct,.pct,.sep,.zn){display:none!important}
#app.tall~#k2dock .k2card .h b{display:none}
#app.tall #page-you .stiles.sessgrid{grid-template-columns:repeat(2,minmax(0,1fr))!important}
#app.tall .threat .loc{max-width:92px;overflow:hidden;text-overflow:ellipsis}#app.tall .threat:has(.chip,.k2chip,#k2shc) .loc{display:none}
#app.tall~#k2dock .k2card .t{grid-column:1/3!important;grid-row:4!important;white-space:nowrap}
#app.tall~#k2pg .pb{grid-template-columns:minmax(0,1fr)!important;align-content:start}
#app.tall :is(#page-sys,#page-msn,#page-you).on{display:flex;flex-direction:column}#app.tall #page-sys>.setpanel,#app.tall #page-msn>#msnHist{flex:1 0 auto}
#app.tall #page-you .youtop{flex:1 1 auto;grid-template-rows:minmax(0,1fr) auto}#app.tall.portrait:not(.phone) #page-you .dollgrid{grid-template-columns:minmax(0,1fr) minmax(0,1fr)!important;grid-template-areas:"fig fig" "l r";grid-template-rows:minmax(0,1fr) auto;gap:8px}
#app.tall #page-you .dollfig{grid-area:fig}#app.tall #page-you #slotsL{grid-area:l}#app.tall #page-you #slotsR{grid-area:r;align-self:start}
#app.tall .stiles.pplsess .stl{letter-spacing:.02em}
#app.tall .navside>.panel:last-child{grid-column:1/-1}

/* ---- phone held sideways: two columns ---- */
#app.phone.phland .phmain{flex-direction:row;min-height:100%}
.phl,.phr{flex:1 1 0;min-width:0;display:flex;flex-direction:column;gap:6px}
#app.phland :is(.phl,.phr)>*{flex:none}#app.phland .phl .phdeck{margin-top:auto}
#app.phland .phdeck .btn{min-height:46px;height:46px;padding-top:7px!important}#app.phland .phdeck .btn small,#app.phland .phdeck .opsegs svg{display:none}
#app.phland .phr :is(.phmap,.phdmg){flex:1 0 auto}#app.phland .phr .phmap{min-height:170px}
#app.phland .phglance{gap:6px;padding:6px 8px}#app.phland .phdv .unit{font-size:9px;letter-spacing:.04em}
#app.phone.phland .phdef .hstack.hmini{width:108px}#app.phland #phAirMk{width:calc(100% - 12px)}
/* the alert lies over the rows under the map, the keys stay free */
#app.phone.phland #k2pb.on{left:calc(50% + 3px);top:178px!important}
#app.phone.phland #k2life .lf{width:45%;height:100%;right:auto}#app.phone.phland #k2life .li{left:52%;top:0;padding-top:12px}
#app.phone.phland #k2life.on{position:absolute;inset:0;height:auto;margin:0}
"""
