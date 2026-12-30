"""CSR's look: flat cards with a thin outline, a tinted title bar with a copper mark, slim controls, tick scales.
What is selected glows softly in copper, nothing gets a hard frame. Loaded after the styles of all pages, so a page
made of the shared s- and p2- parts gets it by itself: a section is .s-sec or .s-plate, --in is the inner edge of
every card, --gp the gap between them, --sel and --selt the glow of a row and of a tab, --num the hours behind the first ship, --numb behind the others.

The tokens at the top are for everything, the menu and the windows too. The rules inside .s-page are for the pages."""

import re


def readable(css):
    """The style sheet with no text under 11.5 pixels. A small size in rem falls below that in small windows.
    One written as calc() stays as it is: the line in the logo."""
    return re.sub(r"font-size:(0?\.\d+)rem", lambda m: m[0] if float(m[1]) > .83 else f"font-size:max(11.5px,{m[1]}rem)", css)


LEAN_CSS = r"""
/* ==== flat cards: tokens. --l1 outlines, --l2 lines between rows, --l3 the strong line ==== */
:root{
  --shine:rgba(185,98,47,.52);--shine2:rgba(185,98,47,.2);
  --sel:radial-gradient(ellipse 46% 105% at 38% 50%,var(--shine),var(--shine2) 56%,transparent);--selt:radial-gradient(ellipse 62% 95% at 50% 112%,var(--shine),var(--shine2) 52%,transparent 78%);
}
:root{
  --num:#46505a;--numb:#3b444d;--pod1:#39424b;--pod2:#1a1f24;--podsh:1;--l1:rgba(208,222,236,.17);--l2:rgba(208,222,236,.085);--l3:rgba(208,222,236,.32);--card:#13171b;--menu:#0c0e11;
  /* a shadow in a list of shadows can't be "none" */
  --hi:transparent;--hi2:transparent;--tsh:transparent;--rule:var(--l2);--drop:0 0 transparent;--edge:0 0 transparent;--hds:0 0 transparent;--hd:none;
  --well:inset 0 0 0 1px var(--l1);--wellbg:rgba(5,7,9,.45);--btn:transparent;--btnh:rgba(208,222,236,.07);--btns:inset 0 0 0 1px var(--l1);
  --go:var(--accent);--goh:var(--accent-hi);--gos:0 0 transparent;--on:#fff4ec;--raise:rgba(208,222,236,.06);--fill:var(--accent-hi);
  --slot:radial-gradient(70% 80% at 50% 50%,#262c33 0,#14181c 90%);--slots:inset 0 0 0 1px var(--l2);--top:none;--one:radial-gradient(46% 62% at 50% 50%,#39424b 0,#1a1f24 60%,transparent 100%);
}
:root[data-theme="light"]{
  --num:#b9c3cc;--numb:#c6ced5;--pod1:#fff;--pod2:#eef1f4;--podsh:.42;--l1:rgba(30,42,54,.24);--l2:rgba(30,42,54,.12);--l3:rgba(30,42,54,.45);--card:#f1f4f6;--menu:#dde3e8;--bg:#e4e8ec;--panel:#e4e8ec;--panel2:#e4e8ec;
  --hi:transparent;--hi2:transparent;--tsh:transparent;--rule:var(--l2);--drop:0 0 transparent;--edge:0 0 transparent;--hds:0 0 transparent;--hd:none;
  --well:inset 0 0 0 1px var(--l1);--wellbg:rgba(255,255,255,.5);--btn:transparent;--btnh:rgba(30,42,54,.07);--btns:inset 0 0 0 1px var(--l1);
  --gos:0 0 transparent;--on:#fff;--raise:rgba(30,42,54,.05);--fill:var(--accent);--accent-hi:var(--accent);--accent-dim:rgba(185,98,47,.16);
  --slot:radial-gradient(75% 80% at 50% 40%,#f4f6f8 0,#dce2e7 70%,#d2d9df 100%);--slots:inset 0 0 0 1px var(--l1);--top:none;--one:radial-gradient(46% 62% at 50% 50%,#fff 0,#eef1f4 60%,transparent 100%);
}
/* ==== the menu, the same on every page ==== */
.s-nav{width:11.5rem;padding-top:1rem;background:var(--menu);border-right:1px solid var(--l1);box-shadow:none}main{margin-left:11.5rem}
.s-brand{padding:0 .8rem 1rem 1.2rem;gap:.65rem}.s-brand svg{height:2.6rem;width:2.1rem;filter:none}.s-brand b{font-size:1.3rem}.s-brand span{font-size:max(11.5px,.8rem)}
/* the line stands under logo and name, beside them it has no room at this size */
@media(min-width:901px){.s-brand{display:grid;grid-template-columns:auto minmax(0,1fr);row-gap:.15rem;padding-bottom:.8rem}.s-brand div{display:contents}.s-brand span{grid-column:1/-1}.s-brand svg{height:2.1rem;width:1.7rem}}
.s-i{height:1.8rem;margin:0;padding-left:1.35rem;border-radius:0;font-size:.93rem}.s-i.sub{height:1.65rem;margin:0;padding-left:2.2rem}.s-i>svg:first-child{width:.95rem;height:.95rem;stroke-width:1.25}
.s-i.on{background:var(--sel);box-shadow:none}.s-i.on::before{display:none}
.s-nav hr{margin:.5rem 1.35rem;background:var(--l2);box-shadow:none}.s-foot .dot{width:.5rem;height:.5rem;box-shadow:none}
.scopemenu,.bellmenu,.kpop{left:12rem}.kpop{left:12rem!important}
/* the windows */
.set-tabs button[aria-selected="true"]{background:var(--sel);color:var(--tx);box-shadow:none}
/* ==== the pages ==== */
.s-page{
  --in:.9rem;--gp:.7rem;padding:.9rem 1.4rem 1.1rem;gap:var(--gp);
  .s-head{min-height:2rem}.s-head h1{font-size:1.55rem}
  /* a card: outline, plate, copper mark, tinted title bar */
  .s-plate,.s-sec,.s-bstage{position:relative;border-radius:3px;background:var(--card);box-shadow:inset 0 0 0 1px var(--l1)}
  :is(.s-plate,.s-sec)::before,.s-bstage::after{content:"";position:absolute;z-index:1;left:0;top:0;width:1.6rem;height:2px;background:var(--accent-hi)}
  .s-hd{height:1.85rem;padding:0 var(--in);border-radius:0;background:linear-gradient(90deg,var(--l2),transparent 85%);box-shadow:none}.s-hd h2{font-size:.94rem}.s-bd{padding:.3rem var(--in) .45rem}
  .s-grid,.s-plg,.s-plang,.s-rep,.s-one1,.s-low2,.s-m3,.s-m2,.s-cards,.s-misg,.s-two2,.s-gtabs,.s-col,.s-dn .s-col{gap:var(--gp)!important}
  >.s-plate{padding-left:var(--in)!important;padding-right:var(--in)!important}
  /* names of columns, over their columns */
  .s-ch{min-height:1.3rem;padding-top:.1rem!important;padding-bottom:.1rem!important;color:var(--lb);font-size:.8rem}.s-ch+.s-row{border-top:1px solid var(--l2)}
  .s-hd :is(span,.s-btn){margin-right:0!important}
  /* controls */
  .s-btn{height:1.8rem;padding:0 .9rem;border-radius:2px;font-size:.88rem}.s-btn.s{height:1.5rem;padding:0 .6rem;font-size:.82rem}
  .s-btn.p,a.s-btn.p{background:none;box-shadow:inset 0 0 0 1px var(--accent-hi);color:var(--accent-text)}.s-btn.p:hover{background:var(--accent-dim)}
  .s-inp{height:1.9rem;padding:0 2rem 0 .1rem;border-radius:0;background:none;box-shadow:inset 0 -1px 0 var(--l3)}
  [data-repform] .s-inp{padding:0 .7rem;border-radius:2px;background:var(--wellbg);box-shadow:inset 0 0 0 1px var(--l3)}
  .s-find .s-inp{height:2rem;padding:0 2.1rem 0 2.2rem;border-radius:2px;background:var(--wellbg);box-shadow:inset 0 0 0 1px var(--l3)}.s-find .s-inp:focus{box-shadow:inset 0 0 0 1px var(--accent-hi);outline:0}.s-clr{top:.18rem;right:.2rem;width:1.65rem;height:1.65rem;border-radius:2px}
  .s-seg{padding:0;gap:0;border-radius:0;border-bottom:1px solid var(--l1);background:none;box-shadow:none}.s-seg>*{height:1.7rem;padding:0 .8rem;border-radius:0;font-size:.88rem}
  .s-seg>.on{background:var(--selt);color:var(--tx);box-shadow:inset 0 -1px 0 var(--accent-hi)}.s-seg>select{padding-right:1.7rem}.s-seg>select.on{background:var(--chev) no-repeat right .6rem center,var(--selt)}
  .s-seg.s>*{height:1.45rem;padding:0 .7rem;font-size:.82rem}.s-hd .s-seg{border:0;margin-right:0}
  .s-sel{--lb:var(--lbs);--dm:var(--lbs);border-radius:3px;background:var(--sel)!important;box-shadow:none!important}
  /* rows, scales, pictures */
  .s-row,.s-facts>div,.s-tb td,.p2-kp>div,.p2-bars>*,.p2-bars button,.p2-facts>div,.p2-inj .sd>div,.p2-chk,.s-f4>div,.s-k3>div{box-shadow:none}.p2-kp>div,.s-f4>div,.s-k3>div{border-color:var(--l1)}
  .s-scale{height:.42rem;border-radius:0;background:repeating-linear-gradient(90deg,var(--l1) 0 1px,transparent 1px 10%);box-shadow:none}.s-scale>i{top:auto;height:3px;background:var(--accent-hi);box-shadow:none}.s-scale>i.ok{background:var(--ok)}.s-scale>i.b{background:var(--g4)}
  .s-slot{border-radius:2px}.s-pic>img{filter:brightness(1.12)}.s-pic.photo>img,.s-pic.paint>img{filter:none}.s-off .s-pic>img{filter:grayscale(1) brightness(.62) contrast(.9)}
  .s-empty{flex:none!important;align-self:start;margin:0;width:auto;min-height:0!important;justify-content:flex-start;padding:.45rem 0;border-radius:0;background:none;box-shadow:none;text-align:left;font-size:.92rem}
  .s-gbox,.s-box{border-radius:2px}.s-gbox{width:1rem;height:1rem}
  .s-disc{width:1.35rem;height:1.35rem;font-size:.8rem;background:none;color:var(--tx);box-shadow:inset 0 0 0 1.5px var(--g2)}.s-disc.a{color:var(--warn);box-shadow:inset 0 0 0 1.5px var(--warn)}.s-disc.g{color:var(--ok);box-shadow:inset 0 0 0 1.5px var(--ok)}
  .s-coin path[stroke="url(#arc)"]{stroke:var(--accent-hi);stroke-width:3.6}.s-coin path[stroke="#000"]{display:none}
  .s-rul rect[y="62"]{y:76px;height:8px;fill:var(--l2)!important}.s-rul rect[y="63"]{y:76px;height:7px;fill:var(--accent-hi)!important}
  .s-cols .pl{border-radius:0;border-bottom:1px solid var(--l3);background:none;box-shadow:none}.s-cols .pl>hr{background:var(--l2)}
  .s-cols .bs i,.s-cols .bs .on i{width:.4rem;background:var(--g4);box-shadow:none}.s-cols .bs .on i{background:var(--accent-hi)}
  /* reputation */
  .s-rh{grid-template-columns:5.2rem minmax(0,1fr);padding:.7rem var(--in) .5rem}.s-rh .big{font-size:1.8rem}
  .s-facs{gap:.3rem}.s-facs.few{flex:none;grid-auto-rows:max-content;align-content:start;row-gap:1.1rem;padding-top:.5rem}.s-facs .s-ring{display:flex;flex-direction:column;justify-content:flex-start;font-size:.92rem}.s-facs .s-ring .s-coin{width:min(6.4rem,8.6vh)}.s-facs .s-sel{background:radial-gradient(circle closest-side at 50% 44%,var(--shine) 45%,var(--shine2) 76%,transparent)!important}.s-facs .s-sel .s-coin{filter:drop-shadow(0 0 .45rem var(--accent))}
  /* the scale takes the free width, so a value stays by its name */
  .s-st{grid-template-columns:1.2rem minmax(0,11rem) 4rem 4.6rem minmax(5rem,1fr) 2.2rem;gap:.8rem;margin:0 -.5rem;padding-left:.5rem;padding-right:.5rem}
  .s-opn{display:grid;grid-template-columns:repeat(auto-fit,minmax(8.5rem,1fr));grid-template-rows:minmax(7rem,15rem);grid-auto-rows:0;gap:0 .6rem;overflow:hidden}.s-opn .s-tile>span:last-child{font-size:.88rem}
  /* places */
  .s-plq{padding:.6rem var(--in) .7rem}.s-plq .s-seg{margin-top:.35rem}.s-plq .s-seg>*{flex:1 1 auto;padding:0 .2rem;font-size:.86rem}.s-plq .s-seg>button{line-height:1.7rem}
  .s-typ{grid-template-columns:1.1rem minmax(0,1fr) 5.5rem 2.6rem;gap:.6rem;min-height:1.4rem;width:100%;margin:0;padding:.05rem .4rem;border-radius:3px}.s-typ[aria-pressed="true"]{background:var(--sel)}.s-typ .s-scale{height:.42rem}.s-sg{width:.85rem;height:.85rem}.s-spic{width:.95rem;height:.95rem}
  .s-plist{margin:0;padding:0}.s-pl{min-height:1.5rem;padding:0 .4rem 0 .2rem}.s-plon{margin:0;padding:.3rem .4rem}.s-spot{min-height:2.3rem}.s-leg{font-size:.8rem;flex-wrap:wrap;row-gap:.2rem}
  .s-pld{padding:var(--in)}.s-pld>.s-slot{height:auto;aspect-ratio:16/9}.s-pld .cap{margin-top:.2rem}.s-pld .in{padding:.3rem 0 0}.s-pld .nm{font-size:1.35rem}.s-pld .nm.s-long{font-size:1.15rem}
  .s-pld .s-facts>div{padding:.2rem 0;min-height:1.2rem;font-size:.9rem}.s-pld .go .p{height:1.9rem}
  .s-svc p{gap:.15rem .7rem;margin:.1rem 0}.s-svc i{padding:0;background:none;box-shadow:none;font-size:.86rem}
  /* mission plan, what's next, ship */
  .s-pltop{padding:.6rem var(--in) .3rem}.s-pltop .km{font-size:1.8rem;font-weight:var(--w-text)}.s-stops2{display:flex;flex-direction:column;padding:0 var(--in) .3rem}.s-nop{padding:.2rem var(--in)}.s-stop{min-height:2.45rem}.s-stop.h{background:var(--card)}.s-stop .s-slot,.s-stop .mv{height:2.1rem}.s-two2{flex:none}.s-stop.s-sel{margin:0 -.5rem;padding:0 .5rem}
  #pnRows{display:flex;flex-direction:column;flex:1}.s-zone{flex:none}
  .s-hero{padding:var(--gp)!important}.s-hero .s-slot{height:13rem}.s-hero .nm{margin-top:-.2rem;font-size:2.2rem;font-weight:var(--w-text)}
  .s-trk{padding:.5rem var(--in) .5rem .5rem}.s-misg{flex:none;min-height:0}.s-mis{flex:none;min-height:0}.s-stops .ln{top:1.22rem;height:1px;background:var(--l3);box-shadow:none}.s-stops .ln.a{background:var(--warn)}
  .s-gatl{margin:0;padding:0}.s-route.t{align-items:start;padding-top:.4rem}
  .s-need{grid-template-columns:2rem 11rem minmax(7rem,1fr) 8.5rem 3.6rem minmax(0,1.1fr) 11rem}.s-need.paid{grid-template-columns:2rem 11rem minmax(7rem,1fr) 8.5rem 3.6rem minmax(0,1.1fr) 5rem 8rem}
  .s-rcp{gap:.2rem 1.6rem}.s-rcp>*{padding:.35rem 0;border-top:1px solid var(--l2);border-radius:0;background:none;box-shadow:none}
  .s-one{padding:.8rem 1.1rem!important;background:var(--one),var(--card)}.s-one .nm{font-size:2.2rem;font-weight:var(--w-text)}.s-one .nm.long{font-size:1.7rem}.s-one .hh{font-size:3.7rem;font-weight:300}
  /* ships */
  .s-ship{border-radius:3px;background:var(--card);box-shadow:inset 0 0 0 1px var(--l1)}.s-ship:hover,.s-ship:focus-visible{outline-width:1px;outline-color:var(--accent-hi)}
  .s-ship .im{margin:.5rem .8rem 0}.s-ship .cp{min-width:0;padding:.3rem .8rem .55rem;background:none;box-shadow:none}.s-ship .l1{font-size:.97rem}.s-ship .l1 b{font-size:1.08rem}.s-ship .s-lg{font-size:.84rem}
  .s-ship .s-scale{height:3px;background:var(--l2)}.s-ship.big .cp{padding:.5rem 1.1rem .8rem}.s-ship.big .l1{font-size:1.45rem}.s-ship.big .l1 b{font-size:1.85rem}.s-ship.big .s-lg{font-size:1.3rem}
  /* blueprints */
  &.s-bpp{gap:var(--gp)}.s-rail{padding:.6rem var(--in) .5rem .6rem;gap:1.4rem}.s-railt button{padding:0 .5rem;border-radius:3px}.s-railt [aria-pressed="true"]{background:var(--sel);box-shadow:none}
  .s-gtabs button{border-radius:3px;background:var(--card);box-shadow:inset 0 0 0 1px var(--l1)}.s-gtabs [aria-pressed="true"]{background:var(--sel),var(--card);box-shadow:inset 0 0 0 1px var(--l1)}.s-gtabs .s-scale{height:.42rem}
  .s-board>.s-hd{height:2.1rem}.s-board h3{padding-top:.35rem;border-top:1px solid var(--l2)}.s-board .s-wall>h3:first-child{padding-top:0;border:0}.s-board .s-wall{margin:0;padding:3px .2rem 3px 0}.s-board .s-wall :is(.s-cell,.s-tile){box-sizing:border-box}
  .s-set{padding:.35rem 0 .3rem;border-top:1px solid var(--l1);border-radius:0;background:none;box-shadow:none}.s-walls{gap:.5rem 1.6rem}.s-tick{background:var(--card)}
  .s-picked .s-slot,.s-picked.s-cell .s-slot,.s-me .s-slot{outline:0;box-shadow:inset 0 0 1.3rem var(--shine),0 0 .5rem var(--shine2)}.s-rest .s-scale{height:3px;background:var(--l2)}
  .s-bstage{background:var(--one),var(--card)}.s-bstage .hd{left:var(--in);right:var(--in);top:.7rem}.s-bstage .ft{left:var(--in);right:var(--in);bottom:.6rem}.s-bstage .nm{font-size:2.1rem;font-weight:var(--w-text)}.s-bstage .nm.long{font-size:1.55rem}.s-bstage .bt .s-btn{height:1.8rem;font-size:.88rem}
  .s-ladd button{height:1.6rem;border-radius:2px;font-size:.82rem}.s-ladd [aria-current]{outline:0;background:radial-gradient(closest-side,var(--shine),var(--shine2))}.s-gstep .t{font-size:1.1rem}.s-gstep.s-lone .t{font-size:1.5rem}.s-gfact>div{border-color:var(--l1);box-shadow:none}.s-gate .s-scale{height:.5rem}
  /* where to mine */
  .s-mtop{border-radius:2px;background:none;box-shadow:inset 0 0 0 1px var(--l2)}.s-mno{width:1.4rem;height:1.4rem;background:var(--bg);color:var(--tx);box-shadow:inset 0 0 0 1.5px var(--accent-hi);font-size:.82rem}.s-mnm{font-size:1.4rem}
  .s-mh,.s-mr{grid-template-columns:minmax(0,1fr) 4.6rem 4.9rem 3.3rem;gap:.4rem}.s-mr{min-height:2.1rem;border-color:var(--l2);box-shadow:none}.s-mtag{padding:.05rem .4rem;border-radius:2px;font-size:.84rem}.s-mscroll{margin:0;padding:0}.s-mm{padding:.15rem .5rem}
  /* the hold */
  .hd-bar{height:1.3rem;border-radius:0;gap:1px;background:none;box-shadow:inset 0 -1px 0 var(--l3)}.hd-bar i{background:var(--g4);color:var(--tx);text-shadow:none;font-size:.8rem}.hd-bar i.nx{background:var(--accent);color:#fff}.hd-bar i.ov{background:repeating-linear-gradient(135deg,var(--warn) 0 .3rem,color-mix(in srgb,var(--warn) 55%,#000) .3rem .6rem)}.hd-bar em{border-radius:2px}
  .hd-st button{padding:.2rem .5rem;border-radius:2px}.hd-st button.on{background:var(--sel);box-shadow:var(--btns)}.hd-st .s-scale{height:.4rem}.hd-d{width:1.35rem;height:1.35rem;font-size:.8rem;background:none;box-shadow:inset 0 0 0 1.5px var(--g2)}.hd-d.nx{background:none;color:var(--accent-text);box-shadow:inset 0 0 0 1.5px var(--accent-hi)}
  .hd-top b{font-size:1.15rem}.hd-f{border-color:var(--l1);box-shadow:none}.hd-l{min-height:2.9rem;box-shadow:none}.hd-l .s-slot{height:2.4rem}.hd-e::after{box-shadow:none}.hd-tag{border-radius:2px}.hd-type .s-inp{height:1.6rem;padding-right:.2rem}
  /* trades, paid contracts */
  .s-sec:has(>.s-bd>.tr-list){align-self:start;width:100%;max-height:100%}.tr-r{flex:0 1 8.6rem;min-height:6.6rem}.tr-r,.tr-s,.pay-l,.pay-best{box-shadow:none}.tr-r b.n{font-size:1.1rem}.tr-r .r{font-size:1.35rem}.tr-b{height:.5rem;border-radius:0;background:none;box-shadow:inset 0 -1px 0 var(--l1)}.tr-b i,.tr-k i{background:var(--g4)}.tr-b .p,.tr-k .p{background:var(--accent-hi)}.tr-b .l,.tr-k .l{background:var(--bad)}
  .pay-r{grid-template-columns:2rem minmax(0,1fr) 9rem 2.6rem 6.4rem 3.9rem 5rem 2.4rem;min-height:2.45rem}.pay-r .s-coin{width:1.6rem}.pay-r.h{background:var(--card)}.pay-l{min-height:2.5rem}.pay-j::before{width:2px;border-radius:0}.pay-best{border-color:var(--l1)}.pay-best b{font-size:1.25rem}
  /* catalog: its lists scroll by themselves, so the mark is part of the plate. Weather on the place card */
  .it-k,.it-w{border-radius:3px;background:linear-gradient(var(--accent-hi),var(--accent-hi)) 0 0/1.6rem 2px no-repeat,var(--card);box-shadow:inset 0 0 0 1px var(--l1)}.it-k{padding:.6rem .4rem}.it-k h2{padding:0 .5rem}.it-w{padding:2px var(--in) .4rem}
  .it-g,.it-3,.it-3>div{gap:var(--gp)}.it-t th{background:var(--card)}.it-t th.on{background:var(--selt),var(--card);box-shadow:inset 0 -1px 0 var(--accent-hi)}.it-pic{border-radius:3px;background:var(--one),var(--card);box-shadow:inset 0 0 0 1px var(--l1)}
  .s-wx{border-color:var(--l2)}.s-wx::before{display:none}
  /* the pages of p2- parts */
  &.p2-pg{min-height:46rem}.p2-kp.plate,.p2-lead,.p2-ship,.p2-reg{padding:.65rem var(--in)}.p2-live{padding:.4rem var(--in)}.p2-org{padding:.8rem var(--in)}
  .p2-kp b{font-size:1.45rem}.p2-kp.big b{font-size:2.3rem;font-weight:var(--w-text)}.p2-kp.sm b{font-size:1.15rem}.p2-ship .nm{font-size:2.2rem;font-weight:var(--w-text)}
  .p2-bars u{height:.42rem;border-radius:0;background:none;box-shadow:none}.p2-bars u::after{background:repeating-linear-gradient(90deg,var(--l1) 0 1px,transparent 1px 10%)}.p2-bars u i{position:absolute;left:0;bottom:0;height:3px}.p2-bars>.ax{background:var(--card)}
  .p2-split{height:.5rem;padding:0;border-radius:0;background:none;box-shadow:none}.p2-pct{margin:0}
  .p2-photo,.p2-ship .im,.p2-inj .fg,.p2-chart svg,.p2-ln{border-radius:2px;box-shadow:inset 0 0 0 1px var(--l2)}.p2-lv{padding:0;background:none;box-shadow:none}.p2-lv i{height:.3rem}
  .p2-tb td{height:min(var(--h,1.75rem),1.75rem)}.p2-tb td .s-slot{height:1.5rem}.p2-tb td .s-coin{width:1.5rem}
  .s-bd:has(>.p2-tb){overflow:hidden auto}.p2-tb th{position:sticky;top:0;z-index:1;background:var(--card)}.p2-tb:has(.p2-two) col:nth-child(3){width:27%!important}
}
@media(min-width:901px){.s-page{
  .s-ships{grid-template-columns:repeat(auto-fill,minmax(16.6rem,1fr));grid-auto-rows:12rem;gap:.6rem}
  .s-facs{grid-template-columns:repeat(6,minmax(0,1fr))}&:has(.s-rep){height:100vh;min-height:44rem}.s-rep,.s-facs{min-height:0}
  .s-plg{grid-template-columns:22.4rem minmax(0,1fr) 21.6rem}.s-route.t .s-stops{grid-template-columns:repeat(3,minmax(0,1fr));row-gap:.5rem;margin-top:.5rem}
  #pnRows .s-stop{flex:1 1 2.45rem;max-height:4.7rem}#pnRows .s-stop .s-slot{height:min(100% - .4rem,3.1rem)}
  .s-hero{grid-template-columns:24rem minmax(0,1fr)}.s-misg{grid-template-columns:minmax(0,1fr) minmax(0,1.15fr)}.s-gatl{display:grid;grid-template-columns:repeat(2,minmax(0,1fr));gap:0 2rem;align-content:start}
}}
@media(min-width:901px) and (max-width:1899px){.s-page{.s-rep{grid-template-columns:minmax(0,1.14fr) minmax(0,1fr)}.s-facs{gap:.1rem}.s-facs .s-ring{font-size:.8rem}.s-facs .s-ring small{font-size:.74rem}}}
@media(max-width:1500px){.s-page{.s-bstage .nm{font-size:1.65rem}.s-bstage .nm.long{font-size:1.3rem}}}
@media(min-width:1900px) and (max-width:2300px){.s-page{.s-facs{gap:.1rem}.s-facs .s-ring{font-size:.85rem}}}
@media(min-width:1700px){.s-page .s-m3.n4{grid-template-columns:repeat(4,minmax(0,1fr))}}
/* a low window: the pictures of the next standing need the room */
@media(min-width:901px) and (max-height:860px){.s-page{.s-rep{--gp:.5rem}.rp-l{min-height:2.2rem;padding-top:.15rem;padding-bottom:.15rem}.rp-b{min-height:2.3rem;line-height:1.2}.rp-n{height:1.9rem}.s-rh.rp-h{padding-top:.4rem;padding-bottom:.4rem}.s-st{padding-top:.08rem;padding-bottom:.08rem}.s-opn{grid-template-rows:minmax(4.6rem,15rem)}.s-opn .s-tile .s-slot{min-height:2.6rem!important}}}
/* both groups of the menu open in a low window */
@media(min-width:901px) and (max-height:820px){#nav{.s-i{height:1.6rem}.s-i.sub{height:1.45rem}.s-mgn{height:1.55rem}}.s-brand{padding-bottom:.35rem}.s-fs{margin-bottom:.4rem}}
@media(min-height:1250px){.s-page .s-st{padding-top:.42rem;padding-bottom:.42rem}}
@media(max-width:900px){
  html{font-size:15px}.s-nav{width:3.6rem;padding:.8rem 0}main{margin-left:3.6rem}.s-brand{padding:0 0 .8rem}.s-i,.s-i.sub{margin:0;padding:0;height:2.2rem}
  .s-kes{margin:0 0 .4rem}
  .scopemenu,.bellmenu{left:4rem}.kpop:not(.sheet){left:4rem!important}
  .s-page{--in:.75rem;padding:.8rem;.s-board>.s-hd{height:auto}.s-need,.s-need.paid{grid-template-columns:2.4rem minmax(0,1fr) 4rem}.s-st{grid-template-columns:1.2rem minmax(0,1fr) 3.9rem 3.7rem 3.7rem;gap:.4rem}.s-st:not(.s-ch)>:nth-child(5),.s-st.s-ch>:nth-child(6){display:none}.s-st.s-ch>:nth-child(5){text-align:right}.s-rh.rp-h{grid-template-columns:4.2rem minmax(0,1fr)}.rp-h>.s-r{grid-column:2;text-align:left;display:flex;gap:.6rem;align-items:baseline}.rp-k{grid-template-columns:minmax(0,1fr) 5.4rem}.rp-b{grid-template-columns:6.6rem minmax(0,1fr)}.rp-b>:last-child{display:none}.rp-k.ed{grid-template-columns:minmax(0,1fr)}.pay-r{grid-template-columns:minmax(0,1fr) 5.9rem 4.4rem}.s-rh,.s-hero{grid-template-columns:minmax(0,1fr)}.s-rh>.s-coin{width:5rem}.s-facs{grid-template-columns:repeat(auto-fill,minmax(7.6rem,1fr))}.s-facs .s-ring .s-coin{width:4rem}}
}
/* ==== the Overview: the ships over the full width, four cards below ==== */
.s-page.s-over{
  height:100vh;min-height:46rem;
  .s-head .rt{gap:1.6rem}.s-head .s-seg.s>*{height:1.7rem;padding:0 .8rem;font-size:.88rem}.s-head .s-seg.s>select{padding-right:1.7rem}
  .s-who{display:flex;gap:.7rem;align-items:center;min-width:0}.s-who b{color:var(--tx)}.s-who a{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.s-av{width:2rem;height:2rem;box-shadow:0 0 0 1px var(--l3)}.s-av svg{width:1.1rem;height:1.1rem}
  .s-overg{flex:1;min-height:0;display:grid;gap:var(--gp);grid-template-columns:minmax(0,1fr) 25rem;grid-template-rows:minmax(0,1fr) 8.4rem 10.4rem}.s-overg>.s-sec{min-height:0}
  .s-ovh{grid-column:1/-1;background:radial-gradient(var(--podr,30%) 64% at var(--podx,50%) 50%,var(--pod1) 0,var(--pod2) 60%,transparent 100%),var(--card)}
  .scene{position:relative;flex:1;min-height:0;margin:0 calc(-1*var(--in)) -.45rem}.scene>svg{position:absolute;inset:0;width:100%;height:100%;display:block}.scene [data-ship]{cursor:pointer}
  .scene image{pointer-events:none}.scene text{fill:var(--lb)}.scene .t{fill:var(--tx);font-weight:var(--w-strong)}.scene [data-ship]:hover .t{fill:var(--g1)}.scene .n{fill:var(--num);font-weight:700}.scene .n.b{fill:var(--numb)}.scene .u{fill:var(--lb);font-weight:var(--w-text)}.scene .sh{opacity:var(--podsh)}.scene .ln{fill:none;stroke:var(--dm)}.scene .miss{fill:var(--sil)}
  .s-cols .bs i,.s-cols .bs .on i{width:.85rem}.s-empty{margin:auto 0}
  .nx{flex:1;min-height:0;display:grid;grid-template-columns:8rem minmax(0,1fr);gap:.9rem;align-items:center}.nx .s-slot{width:auto;height:100%}.nx>div{min-width:0}.nx b{display:block;font-size:1.2rem}.nx .s-btn{margin-top:.45rem}
  .s-rings{width:100%}.s-ring .s-coin{width:4.6rem}.s-ring{font-size:.92rem}
  .s-tiles{gap:.5rem;margin:auto 0}.s-tile .s-slot{height:4rem}
  .s-tile>span:last-child{box-sizing:content-box;height:2.4em;padding:.25rem 0 .1rem;line-height:1.2;white-space:normal;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical}
}
@media(min-width:901px) and (max-height:960px){.s-page.s-over{.s-overg{grid-template-rows:minmax(0,1fr) 7.6rem 9.8rem}.s-tile .s-slot{height:3.5rem}}}
@media(max-width:900px){.s-page.s-over{height:auto;min-height:0;.s-head,.s-head .rt{flex-wrap:wrap;gap:.6rem 1.2rem}
  .s-overg{grid-template-columns:minmax(0,1fr);grid-template-rows:none}.scene{flex:none;aspect-ratio:1240/700}.s-cols{min-height:7rem}.nx .s-slot{height:6rem}}}
@media(max-width:600px){.s-page.s-over{.scene{aspect-ratio:1}.s-ring .s-coin{width:3.3rem}.s-cols .xa{font-size:.76rem}}}
"""
