"""CSR's look away from the Overview: "Open Lines". No raised plates and no wells, a fine line over each section with
a copper mark at its start, slim controls, tick scales. Loaded after the styles of all pages, so a page made of the
shared s- and p2- parts gets it by itself. Only the Ships page has cards.

The tokens at the top are for everything, the menu and the windows too. The rules inside .s-page are for the pages.
The Overview is no .s-page: it keeps the raised look of sc_csr_steel.py and its own size (--z, set by lookSize())."""

LEAN_CSS = r"""
/* ==== Open Lines: tokens. --l1 outlines, --l2 lines between rows, --l3 the line over a section ==== */
:root{
  --l1:rgba(208,222,236,.17);--l2:rgba(208,222,236,.085);--l3:rgba(208,222,236,.32);--card:#13171b;--menu:#0c0e11;
  /* a shadow in a list of shadows can't be "none" */
  --hi:transparent;--hi2:transparent;--tsh:transparent;--rule:var(--l2);--drop:0 0 transparent;--edge:0 0 transparent;--hds:0 0 transparent;--hd:none;
  --well:inset 0 0 0 1px var(--l1);--wellbg:rgba(5,7,9,.45);--btn:transparent;--btnh:rgba(208,222,236,.07);--btns:inset 0 0 0 1px var(--l1);
  --go:var(--accent);--goh:var(--accent-hi);--gos:0 0 transparent;--on:#fff4ec;--raise:rgba(208,222,236,.06);--fill:var(--accent-hi);
  --slot:radial-gradient(70% 80% at 50% 50%,#262c33 0,#14181c 90%);--slots:inset 0 0 0 1px var(--l2);--top:none;--one:radial-gradient(46% 62% at 50% 50%,#39424b 0,#1a1f24 60%,transparent 100%);
}
:root[data-theme="light"]{
  --l1:rgba(30,42,54,.24);--l2:rgba(30,42,54,.12);--l3:rgba(30,42,54,.45);--card:#f1f4f6;--menu:#dde3e8;--bg:#e4e8ec;--panel:#e4e8ec;--panel2:#e4e8ec;
  --hi:transparent;--hi2:transparent;--tsh:transparent;--rule:var(--l2);--drop:0 0 transparent;--edge:0 0 transparent;--hds:0 0 transparent;--hd:none;
  --well:inset 0 0 0 1px var(--l1);--wellbg:rgba(255,255,255,.5);--btn:transparent;--btnh:rgba(30,42,54,.07);--btns:inset 0 0 0 1px var(--l1);
  --gos:0 0 transparent;--on:#fff;--raise:rgba(30,42,54,.05);--fill:var(--accent);--accent-hi:var(--accent);--accent-dim:rgba(185,98,47,.16);
  --slot:radial-gradient(75% 80% at 50% 40%,#f4f6f8 0,#dce2e7 70%,#d2d9df 100%);--slots:inset 0 0 0 1px var(--l1);--top:none;--one:radial-gradient(46% 62% at 50% 50%,#fff 0,#eef1f4 60%,transparent 100%);
}
/* ==== the menu, the same on every page ==== */
.s-nav{width:11.5rem;padding-top:1rem;background:var(--menu);border-right:1px solid var(--l1);box-shadow:none}main{margin-left:11.5rem}
.s-brand{padding:0 .8rem 1rem 1.2rem;gap:.65rem}.s-brand svg{height:2.6rem;width:2.1rem;filter:none}.s-brand b{font-size:1.3rem}.s-brand span{font-size:.68rem}
.s-i{height:1.8rem;margin:0;padding-left:1.35rem;border-radius:0;font-size:.93rem}.s-i.sub{height:1.65rem;margin:0;padding-left:2.2rem}.s-i>svg:first-child{width:.95rem;height:.95rem;stroke-width:1.25}
.s-i.on{background:linear-gradient(90deg,var(--accent-dim),transparent 80%);box-shadow:none}.s-i.on::before{left:0;top:0;bottom:0;width:2px;border-radius:0;background:var(--accent-hi)}
.s-nav hr{margin:.5rem 1.35rem;background:var(--l2);box-shadow:none}.s-foot{gap:.4rem;padding:.6rem 1rem 0}.scopepill{height:1.6rem;padding:0 .2rem}
.s-tools{padding:.3rem 0 0;border-radius:0;border-top:1px solid var(--l2);background:none;box-shadow:none}.s-tools .iconbtn,.s-tools .statusbtn{height:1.6rem}.s-tools .dot{width:.5rem;height:.5rem;box-shadow:none}
.s-foot .s-btn{height:1.8rem;border-radius:2px;font-size:.88rem}.scopemenu,.bellmenu,.statusmenu,.kpop{left:12rem}.kpop{left:12rem!important}
/* ==== the Overview at its own size ==== */
.s-ov{zoom:var(--z,1);height:calc(100vh/var(--z,1))}
/* ==== the pages ==== */
.s-page{
  padding:1rem 2rem 1.2rem;gap:.9rem;
  .s-head{min-height:2rem}.s-head h1{font-size:1.55rem}
  /* a section: a line, a mark, its name */
  .s-plate,.s-sec{background:none;box-shadow:none;border-radius:0}
  .s-sec,.s-pld,.s-rh,.s-hero,.s-trk,.s-one,.s-rail,.s-bstage,.p2-kp.plate,.p2-lead,.p2-ship,.p2-reg,.p2-live,.p2-org{position:relative;border-top:1px solid var(--l3)}
  :is(.s-sec,.s-pld,.s-rh,.s-hero,.s-trk,.s-one,.s-rail,.p2-kp.plate,.p2-lead,.p2-ship,.p2-reg)::before{content:"";position:absolute;left:0;top:-1px;width:1.6rem;height:3px;background:var(--accent-hi)}
  .s-hd{height:1.8rem;padding:.2rem 0 0;border-radius:0;background:none;box-shadow:none}.s-hd h2{font-size:.96rem}.s-bd{padding:.25rem 0 .2rem}
  .s-grid,.s-plg,.s-plang,.s-rep,.s-one1,.s-low2,.s-m3,.s-m2{gap:1.1rem 2.2rem}.s-col,.s-dn .s-col{gap:1.1rem}
  /* a plate that is a section of its own has the line too, whatever its inner space was */
  >.s-plate{position:relative;padding-left:0!important;padding-right:0!important;border-top:1px solid var(--l3)}>.s-plate::before{content:"";position:absolute;left:0;top:-1px;width:1.6rem;height:3px;background:var(--accent-hi)}
  .s-hd :is(span,.s-btn){margin-right:0!important}
  /* controls */
  .s-btn{height:1.8rem;padding:0 .9rem;border-radius:2px;font-size:.88rem}.s-btn.s{height:1.5rem;padding:0 .6rem;font-size:.82rem}
  .s-btn.p,a.s-btn.p{background:none;box-shadow:inset 0 0 0 1px var(--accent-hi);color:var(--accent-text)}.s-btn.p:hover{background:var(--accent-dim)}
  .s-inp{height:1.9rem;padding:0 2rem 0 .1rem;border-radius:0;background:none;box-shadow:inset 0 -1px 0 var(--l3)}
  .s-find .s-inp{padding-right:2rem}.s-clr{top:.12rem;right:0;width:1.65rem;height:1.65rem;border-radius:2px}
  .s-seg{padding:0;gap:0;border-radius:0;border-bottom:1px solid var(--l1);background:none;box-shadow:none}.s-seg>*{height:1.7rem;padding:0 .8rem;border-radius:0;font-size:.88rem}
  .s-seg>.on{background:none;color:var(--tx);box-shadow:inset 0 -2px 0 var(--accent-hi)}.s-seg>select{padding-right:1.7rem}.s-seg>select.on{background:var(--chev) no-repeat right .6rem center}
  .s-seg.s>*{height:1.45rem;padding:0 .7rem;font-size:.82rem}.s-hd .s-seg{border:0;margin-right:0}
  .s-sel{border-radius:0;background:linear-gradient(90deg,var(--accent-dim),transparent)!important;box-shadow:inset 2px 0 0 var(--accent-hi)!important}
  /* rows, scales, pictures */
  .s-row,.s-facts>div,.s-tb td,.p2-kp>div,.p2-bars>*,.p2-bars button,.p2-facts>div,.p2-inj .sd>div,.p2-chk,.s-f4>div,.s-k3>div{box-shadow:none}.p2-kp>div,.s-f4>div,.s-k3>div{border-color:var(--l1)}
  .s-scale{height:.42rem;border-radius:0;background:repeating-linear-gradient(90deg,var(--l1) 0 1px,transparent 1px 10%);box-shadow:none}.s-scale>i{top:auto;height:3px;background:var(--accent-hi);box-shadow:none}.s-scale>i.ok{background:var(--ok)}.s-scale>i.b{background:var(--g4)}
  .s-slot{border-radius:2px}.s-pic>img{filter:brightness(1.12)}.s-pic.photo>img{filter:none}.s-off .s-pic>img{filter:grayscale(1) brightness(.62) contrast(.9)}
  .s-empty{flex:none!important;align-self:start;margin:0;width:auto;min-height:0!important;justify-content:flex-start;padding:.45rem 0;border-radius:0;background:none;box-shadow:none;text-align:left;font-size:.92rem}
  .s-gbox,.s-box{border-radius:2px}.s-gbox{width:1rem;height:1rem}
  .s-disc{width:1.35rem;height:1.35rem;font-size:.8rem;background:none;color:var(--tx);box-shadow:inset 0 0 0 1.5px var(--g2)}.s-disc.a{color:var(--warn);box-shadow:inset 0 0 0 1.5px var(--warn)}.s-disc.g{color:var(--ok);box-shadow:inset 0 0 0 1.5px var(--ok)}
  .s-coin path[stroke="url(#arc)"]{stroke:var(--accent-hi);stroke-width:3.6}.s-coin path[stroke="#000"]{display:none}
  .s-rul rect[y="62"]{y:76px;height:8px;fill:var(--l2)!important}.s-rul rect[y="63"]{y:76px;height:7px;fill:var(--accent-hi)!important}
  .s-cols .pl{border-radius:0;border-bottom:1px solid var(--l3);background:none;box-shadow:none}.s-cols .pl>hr{background:var(--l2)}
  .s-cols .bs i,.s-cols .bs .on i{width:.4rem;background:var(--g4);box-shadow:none}.s-cols .bs .on i{background:var(--accent-hi)}
  /* reputation */
  .s-rh{grid-template-columns:5.2rem minmax(0,1fr);padding:.7rem 0 0}.s-rh .big{font-size:1.8rem}#repRul{grid-column:1/-1;min-width:0}
  .s-facs{gap:.3rem}.s-facs .s-ring{align-content:center;font-size:.92rem}.s-facs .s-ring .s-coin{width:min(6.4rem,8.6vh)}.s-facs .s-sel{box-shadow:inset 0 0 0 1px var(--accent-hi)!important}
  .s-st{margin:0;padding-left:.5rem;padding-right:0}
  .s-opn{display:grid;grid-template-columns:repeat(auto-fit,minmax(8.5rem,1fr));grid-template-rows:minmax(7rem,15rem);grid-auto-rows:0;gap:0 .6rem;overflow:hidden}.s-opn .s-tile>span:last-child{font-size:.88rem}
  /* places */
  .s-plq{padding:0}.s-plq .s-seg{margin-top:.35rem}.s-plq .s-seg>*{flex:1 1 auto;padding:0 .2rem;font-size:.86rem}.s-plq .s-seg>button{line-height:1.7rem}
  .s-typ{grid-template-columns:1.1rem minmax(0,1fr) 5.5rem 2.6rem;gap:.6rem;min-height:1.4rem;width:100%;margin:0;padding:.05rem .4rem;border-radius:0}.s-typ .s-scale{height:.42rem}.s-sg{width:.85rem;height:.85rem}.s-spic{width:.95rem;height:.95rem}
  .s-plist{margin:0;padding:0}.s-pl{min-height:1.5rem;padding:0 .4rem 0 .2rem}.s-plon{margin:0;padding:.3rem .4rem}.s-spot{min-height:2.3rem}.s-leg{font-size:.8rem}
  .s-pld{padding:.7rem 0 0}.s-pld>.s-slot{height:auto;aspect-ratio:16/9}.s-pld .cap{margin-top:.2rem}.s-pld .in{padding:.3rem 0 0}.s-pld .nm{font-size:1.35rem}.s-pld .nm.s-long{font-size:1.15rem}
  .s-pld .s-facts>div{padding:.2rem 0;min-height:1.2rem;font-size:.9rem}.s-pld .go .p{height:1.9rem}
  .s-svc p{gap:.15rem .7rem;margin:.1rem 0}.s-svc i{padding:0;background:none;box-shadow:none;font-size:.86rem}
  /* mission plan, what's next, ship */
  .s-pltop{padding:.5rem 0}.s-pltop .km{font-size:1.8rem;font-weight:var(--w-text)}.s-stops2{margin:0 -.5rem;padding:0 .5rem}.s-stop{min-height:2.45rem}.s-stop.h{background:var(--bg)}.s-stop .s-slot,.s-stop .mv{height:2.1rem}.s-two2{flex:none;gap:1.1rem 2.2rem}
  .s-hero{padding:.8rem 0 0}.s-hero .s-slot{height:13rem}.s-hero .nm{margin-top:-.2rem;font-size:2.2rem;font-weight:var(--w-text)}
  .s-trk{padding:.6rem 0 0}.s-cards,.s-misg{gap:1.1rem 2.2rem}.s-misg{flex:none;min-height:0}.s-mis{flex:none;min-height:0}.s-stops .ln{top:1.22rem;height:1px;background:var(--l3);box-shadow:none}.s-stops .ln.a{background:var(--warn)}
  .s-gatl{margin:0;padding:0}
  .s-rcp{gap:.2rem 1.6rem}.s-rcp>*{padding:.35rem 0;border-top:1px solid var(--l2);border-radius:0;background:none;box-shadow:none}
  .s-one{padding:.8rem 0 0;background:var(--one)}.s-one .nm{font-size:2.2rem;font-weight:var(--w-text)}.s-one .nm.long{font-size:1.7rem}.s-one .hh{font-size:3.7rem;font-weight:300}
  /* ships: the one page with cards */
  .s-ship{border-radius:3px;background:var(--card);box-shadow:inset 0 0 0 1px var(--l1)}.s-ship:hover,.s-ship:focus-visible{outline-width:1px;outline-color:var(--accent-hi)}
  .s-ship .im{margin:.5rem .8rem 0}.s-ship .cp{min-width:0;padding:.3rem .8rem .55rem;background:none;box-shadow:none}.s-ship .l1{font-size:.97rem}.s-ship .l1 b{font-size:1.08rem}.s-ship .s-lg{font-size:.84rem}
  .s-ship .s-scale{height:3px;background:var(--l2)}.s-ship.big .cp{padding:.5rem 1.1rem .8rem}.s-ship.big .l1{font-size:1.45rem}.s-ship.big .l1 b{font-size:1.85rem}.s-ship.big .s-lg{font-size:1.3rem}
  /* blueprints */
  &.s-bpp{gap:.8rem}.s-rail{padding:.6rem 0 0;gap:1.4rem}.s-railt button{padding:0 .5rem;border-radius:0}.s-railt [aria-pressed="true"]{background:linear-gradient(90deg,var(--accent-dim),transparent);box-shadow:inset 2px 0 0 var(--accent-hi)}
  .s-gtabs button{border-radius:0;background:none;box-shadow:inset 0 -1px 0 var(--l1)}.s-gtabs [aria-pressed="true"]{background:linear-gradient(0deg,var(--accent-dim),transparent 70%);box-shadow:inset 0 -2px 0 var(--accent-hi)}.s-gtabs .s-scale{height:.42rem}
  .s-board>.s-hd{height:2.1rem}.s-board h3{padding-top:.35rem;border-top:1px solid var(--l2)}.s-board .s-wall>h3:first-child{padding-top:0;border:0}.s-board .s-wall{margin:0;padding:3px 0}.s-board .s-wall :is(.s-cell,.s-tile){box-sizing:border-box}
  .s-set{padding:.35rem 0 .3rem;border-top:1px solid var(--l1);border-radius:0;background:none;box-shadow:none}.s-walls{gap:.5rem 1.6rem}.s-tick{background:var(--bg)}
  .s-picked .s-slot,.s-picked.s-cell .s-slot,.s-me .s-slot{outline-width:1.5px}.s-rest .s-scale{height:3px;background:var(--l2)}
  .s-bstage{border-radius:0;background:var(--one);box-shadow:none}.s-bstage::after{content:"";position:absolute;left:0;top:-1px;width:1.6rem;height:3px;background:var(--accent-hi)}
  .s-bstage .hd{left:0;right:0;top:.7rem}.s-bstage .ft{left:0;right:0;bottom:.3rem}.s-bstage .nm{font-size:2.1rem;font-weight:var(--w-text)}.s-bstage .nm.long{font-size:1.55rem}.s-bstage .bt .s-btn{height:1.8rem;font-size:.88rem}
  .s-ladd button{height:1.6rem;border-radius:2px;font-size:.82rem}.s-gstep .t{font-size:1.1rem}.s-gstep.s-lone .t{font-size:1.5rem}.s-gfact>div{border-color:var(--l1);box-shadow:none}.s-gate .s-scale{height:.5rem}
  /* where to mine */
  .s-mtop{border-radius:2px;background:none;box-shadow:inset 0 0 0 1px var(--l2)}.s-mno{width:1.4rem;height:1.4rem;background:var(--bg);color:var(--tx);box-shadow:inset 0 0 0 1.5px var(--accent-hi);font-size:.82rem}.s-mnm{font-size:1.4rem}
  .s-mr{min-height:2.1rem;border-color:var(--l2);box-shadow:none}.s-mtag{padding:.05rem .4rem;border-radius:2px;font-size:.84rem}.s-mscroll{margin:0;padding:0}.s-mm{padding:.15rem .5rem}
  /* the hold */
  .hd-bar{height:1.3rem;border-radius:0;gap:1px;background:none;box-shadow:inset 0 -1px 0 var(--l3)}.hd-bar i{background:var(--g4);color:var(--tx);text-shadow:none;font-size:.8rem}.hd-bar i.nx{background:var(--accent);color:#fff}.hd-bar i.ov{background:repeating-linear-gradient(135deg,var(--warn) 0 .3rem,color-mix(in srgb,var(--warn) 55%,#000) .3rem .6rem)}.hd-bar em{border-radius:2px}
  .hd-st button{padding:.2rem .5rem;border-radius:2px}.hd-st button.on{background:var(--accent-dim);box-shadow:inset 0 0 0 1px var(--accent-hi)}.hd-st .s-scale{height:.4rem}.hd-d{width:1.35rem;height:1.35rem;font-size:.8rem;background:none;box-shadow:inset 0 0 0 1.5px var(--g2)}.hd-d.nx{background:none;color:var(--accent-text);box-shadow:inset 0 0 0 1.5px var(--accent-hi)}
  .hd-top b{font-size:1.15rem}.hd-f{border-color:var(--l1);box-shadow:none}.hd-l{min-height:2.9rem;box-shadow:none}.hd-l .s-slot{height:2.4rem}.hd-e::after{box-shadow:none}.hd-tag{border-radius:2px}.hd-type .s-inp{height:1.6rem;padding-right:.2rem}
  /* trades, paid contracts */
  .tr-r,.tr-s,.pay-l,.pay-best{box-shadow:none}.tr-r b.n{font-size:1.1rem}.tr-r .r{font-size:1.35rem}.tr-b{height:.5rem;border-radius:0;background:none;box-shadow:inset 0 -1px 0 var(--l1)}.tr-b i,.tr-k i{background:var(--g4)}.tr-b .p,.tr-k .p{background:var(--accent-hi)}.tr-b .l,.tr-k .l{background:var(--bad)}
  .pay-r{min-height:2.45rem}.pay-r .s-coin{width:1.6rem}.pay-r.h{background:var(--bg)}.pay-l{min-height:2.5rem}.pay-j::before{width:2px;border-radius:0}.pay-best{border-color:var(--l1)}.pay-best b{font-size:1.25rem}
  /* the pages of p2- parts */
  &.p2-pg{min-height:46rem}.p2-kp.plate,.p2-lead,.p2-ship,.p2-reg,.p2-live,.p2-org{padding-left:0;padding-right:0;border-radius:0;background:none;box-shadow:none}.p2-lead,.p2-ship{padding-top:.8rem;padding-bottom:.3rem}
  .p2-kp b{font-size:1.45rem}.p2-kp.big b{font-size:2.3rem;font-weight:var(--w-text)}.p2-kp.sm b{font-size:1.15rem}.p2-ship .nm{font-size:2.2rem;font-weight:var(--w-text)}
  .p2-bars u{height:.42rem;border-radius:0;background:none;box-shadow:none}.p2-bars u::after{background:repeating-linear-gradient(90deg,var(--l1) 0 1px,transparent 1px 10%)}.p2-bars u i{position:absolute;left:0;bottom:0;height:3px}.p2-bars>.ax{background:var(--bg)}
  .p2-split{height:.5rem;padding:0;border-radius:0;background:none;box-shadow:none}.p2-pct{margin:0}
  .p2-photo,.p2-ship .im,.p2-inj .fg,.p2-chart svg,.p2-ln{border-radius:2px;box-shadow:inset 0 0 0 1px var(--l2)}.p2-lv{padding:0;background:none;box-shadow:none}.p2-lv i{height:.3rem}
  .p2-tb td{height:min(var(--h,1.75rem),1.75rem)}.p2-tb td .s-slot{height:1.5rem}.p2-tb td .s-coin{width:1.5rem}
  .s-bd:has(>.p2-tb){overflow:hidden auto}.p2-tb th{position:sticky;top:0;z-index:1;background:var(--bg)}
}
@media(min-width:901px){.s-page{
  .s-ships{grid-template-columns:repeat(auto-fill,minmax(16.6rem,1fr));grid-auto-rows:12rem;gap:.6rem}
  .s-facs{grid-template-columns:repeat(6,minmax(0,1fr))}&:has(.s-rep){height:100vh;min-height:44rem}.s-rep,.s-facs{min-height:0}
  .s-hero{grid-template-columns:24rem minmax(0,1fr)}.s-misg{grid-template-columns:minmax(0,1fr) minmax(0,1.15fr)}.s-gatl{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:0 2rem;align-content:start}
}}
@media(min-width:901px) and (max-width:1899px){.s-page{.s-rep{grid-template-columns:minmax(0,1.14fr) minmax(0,1fr)}.s-facs{gap:.1rem}.s-facs .s-ring{font-size:.8rem}.s-facs .s-ring small{font-size:.74rem}}}
@media(min-width:1700px){.s-page .s-m3.n4{grid-template-columns:repeat(4,minmax(0,1fr))}}
@media(min-height:1250px){.s-page .s-st{padding-top:.42rem;padding-bottom:.42rem}}
@media(max-width:900px){
  html{font-size:15px}.s-nav{width:3.6rem;padding:.8rem 0}main{margin-left:3.6rem}.s-brand{padding:0 0 .8rem}.s-i,.s-i.sub{margin:0;padding:0;height:2.2rem}.s-foot{padding:.6rem .5rem 0}.s-tools .iconbtn,.s-tools .statusbtn{height:2rem}
  .scopemenu,.bellmenu,.statusmenu{left:4rem}.kpop:not(.sheet){left:4rem!important}.s-ov{height:auto}
  .s-page{padding:.8rem 1rem;.s-rh,.s-hero{grid-template-columns:minmax(0,1fr)}.s-rh>.s-coin{width:5rem}.s-facs{grid-template-columns:repeat(auto-fill,minmax(7.6rem,1fr))}.s-facs .s-ring .s-coin{width:4rem}}
}
"""
