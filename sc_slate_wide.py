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
#app.wide{--hzw:48%}#app.tall{--hzw:46%}
/* pages, wide */
#app.wide.wide:not(.portrait):not(.phone) #page-sys.on{grid-template-columns:minmax(0,.8fr) minmax(0,.8fr) minmax(0,1.7fr);grid-template-rows:auto minmax(0,1fr)}
#app.wide.wide:not(.portrait):not(.phone) #page-sys>.two{grid-column:1;grid-row:1/3;grid-template-rows:auto minmax(0,1fr)}
#app.wide.wide:not(.portrait):not(.phone) #page-sys>.sysweap{grid-column:2;grid-row:1;max-height:270px;overflow:auto}#app.wide.wide:not(.portrait):not(.phone) #page-sys>.setpanel{grid-column:2;grid-row:2;min-height:0;overflow:auto}#app.wide .setgrid{grid-template-columns:1fr!important}
#app.wide.wide:not(.portrait):not(.phone) #page-sys>.syspanel{grid-column:3;grid-row:1/3;overflow:auto}
#app.wide.wide:not(.portrait):not(.phone) #page-sys .sysgrid{grid-template-columns:repeat(4,minmax(0,1fr))!important}
#app.wide.wide:not(.portrait):not(.phone) #page-msn.on{grid-template-columns:minmax(0,1.2fr) minmax(0,1fr) minmax(0,.8fr);grid-template-rows:minmax(0,1fr)}
#app.wide.wide:not(.portrait):not(.phone) #page-msn>#msnList{grid-column:1;grid-row:1;overflow:auto}#app.wide.wide:not(.portrait):not(.phone) #page-msn>#msnPinned{grid-column:2;grid-row:1;overflow:auto}#app.wide.wide:not(.portrait):not(.phone) #page-msn>#msnHist{grid-column:3;grid-row:1}
#app.wide.wide:not(.portrait):not(.phone) #page-msn.gat.on{grid-template-columns:minmax(0,1.2fr) minmax(0,1fr) minmax(0,.8fr) minmax(0,.8fr)}#app.wide.wide:not(.portrait):not(.phone) #page-msn.gat>#msnGather{grid-column:3;grid-row:1}#app.wide.wide:not(.portrait):not(.phone) #page-msn.gat>#msnHist{grid-column:4}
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
#app.tall #page-you .stiles.sessgrid{grid-template-columns:repeat(2,minmax(0,1fr))!important}
#app.tall~#k2pg .pb{grid-template-columns:minmax(0,1fr)!important;align-content:start}
#app.tall :is(#page-sys,#page-msn,#page-you).on{display:flex;flex-direction:column}#app.tall #page-sys>.setpanel,#app.tall #page-msn>#msnHist{flex:1 0 auto}
#app.tall #page-you .youtop{flex:1 1 auto;grid-template-rows:minmax(0,1fr) auto}#app.tall.portrait:not(.phone) #page-you .dollgrid{grid-template-columns:minmax(0,1fr) minmax(0,1fr)!important;grid-template-areas:"fig fig" "l r";grid-template-rows:minmax(0,1fr) auto;gap:8px}
#app.tall #page-you .dollfig{grid-area:fig}#app.tall #page-you #slotsL{grid-area:l}#app.tall #page-you #slotsR{grid-area:r;align-self:start}
#app.tall .stiles.pplsess .stl{letter-spacing:.02em}
#app.tall .navside>.panel:last-child{grid-column:1/-1}
/* ---- phone held sideways: two columns ---- */
#app.phland .phglance{gap:6px;padding:6px 8px}
#app.phland #phAirMk{width:calc(100% - 12px)}
"""
