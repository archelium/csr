"""CSR's look, "Steel": tokens, parts and the frame around every page. Styling and script of the
dashboard page. sc_csr_pages.py has the pages made for it, sc_stats.py the ones still to be redrawn.

Three levels, light from above: page, plate (raised), well (sunk). Every class starts with "s-". All sizes
are in rem. One rem is 15 px at 1440x900 and grows slower than the window, a large one shows more. Color has a meaning: green open or passed,
amber next, red lost. The logo's cyan is used nowhere else."""

import sc_assets
import sc_show

STEEL_CSS = r"""
/* ==== Steel: tokens. sc_csr_lean.py changes many of them, it is loaded last ==== */
:root{
  --font-display:"Hanken Grotesk",Bahnschrift,Arial,sans-serif;--font-mono:var(--font-display);
  --w-title:500;--w-strong:500;--w-text:400;
  --bg:#0b0d10;--side:#0e1013;--tx:#e6ebf0;--lb:#98a2ad;--lbs:#c9d0d8;--dm:#7d8792;--ac:#c9d3de;--on:#1d0a02;--ln:#333a42;--tick:#6b7681;
  /* the one accent: menu mark, selected rows and tabs, filled bars, patches in view, main button, key numbers.
     hi and lo are the ends of its gradients, dim its tint, text what small text and thin lines use (the
     plain accent is 4:1 on a plate). Copper, well away from the amber of a warning */
  --accent:#b9622f;--accent-hi:#dd9468;--accent-lo:#77371a;--accent-dim:rgba(185,98,47,.2);--accent-text:var(--accent-hi);
  --ok:#5be69a;--warn:#ffb84d;--bad:#ff8a94;
  --hi:rgba(214,228,242,.10);--hi2:rgba(214,228,242,.045);--cut:#050608;--rule:rgba(0,0,0,.55);--tsh:rgba(0,0,0,.45);
  --plate:linear-gradient(180deg,#1a1f24 0,#161a1f 5rem,#14181c 100%);
  --edge:inset 0 1px 0 var(--hi),inset 0 0 0 1px rgba(214,228,242,.02);
  --drop:0 0 0 1px var(--cut),0 .1rem .2rem rgba(0,0,0,.3),0 .7rem 1.4rem -.8rem rgba(0,0,0,.6);
  --hd:linear-gradient(180deg,#242a31,#1f242a);--hds:inset 0 1px 0 rgba(214,228,242,.11),0 1px 0 var(--cut);
  --wellbg:linear-gradient(180deg,#07090b,#0d1013);--well:inset 0 .08rem .2rem rgba(0,0,0,.65),inset 0 0 0 1px #050608,0 1px 0 rgba(214,228,242,.06);
  --slot:radial-gradient(75% 80% at 50% 34%,#444d57 0,#232930 58%,#12161a 100%);
  --slots:inset 0 .1rem .3rem rgba(0,0,0,.5),inset 0 0 0 1px #050608,0 1px 0 rgba(214,228,242,.07);
  --stage:radial-gradient(70% 75% at 50% 38%,#46505b 0,rgba(41,48,55,0) 78%),linear-gradient(180deg,#181d22,#0b0d10);
  --hall:radial-gradient(56% 46% at 50% 33%,#59646f 0,#333a42 40%,#161a1f 78%,#0b0d10 100%);
  --hangar:radial-gradient(46% 62% at 50% 44%,#66727e 0,#363e46 45%,#181c21 100%);
  --tile0:radial-gradient(60% 55% at 50% 38%,#525d68 0,#2b3239 62%,#191d22 100%);
  --btn:linear-gradient(180deg,#272d34,#1f242a);--btnh:linear-gradient(180deg,#353d46,#232930);
  --btns:inset 0 1px 0 rgba(214,228,242,.12),0 0 0 1px var(--cut),0 .1rem .2rem rgba(0,0,0,.35);
  --go:linear-gradient(180deg,var(--accent-hi),color-mix(in srgb,var(--accent) 75%,var(--accent-hi)));--goh:linear-gradient(180deg,color-mix(in srgb,var(--accent-hi) 70%,#fff),var(--accent-hi));
  --gos:inset 0 1px 0 rgba(255,255,255,.28),0 0 0 1px var(--cut),0 .1rem .2rem rgba(0,0,0,.4);
  --raise:linear-gradient(180deg,#303840,#20262c);--fill:linear-gradient(180deg,var(--accent-hi),var(--accent) 45%,var(--accent-lo));
  --bar0:linear-gradient(#68737f,#343c44);--bar1:linear-gradient(var(--accent-hi),var(--accent) 40%,var(--accent-lo));--bark:rgba(0,0,0,.7);
  --sidebg:linear-gradient(90deg,#13171b,#0f1216 82%,#0b0e11);--band:linear-gradient(180deg,#171b20,#0d1013);
  --top:radial-gradient(70rem 34rem at 55% -8rem,#20272e 0,#12161a 55%,transparent 100%);
  --sil:#5a656f;--g1:#f6f8fa;--g2:#a9b4c0;--g3:#76818d;--g4:#4d5762;--g5:#343b43;
  /* what the pages not redrawn yet call the same things */
  --panel:#171b20;--panel2:#13171b;--bg2:#13171b;--line:#2b323a;--txt:var(--tx);--muted:var(--lb);--dim:var(--dm);
  --cyan:var(--accent-text);--amber:var(--warn);--green:var(--ok);--red:var(--bad);--purple:#a9b4c0;--orange:#a9b4c0;
  --track:#090b0e;--track-line:#262b31;--tile:#1b2026;--grid:#22282e;--hover-line:#4a535d;--heat-rgb:201,211,222;
  --glass:#171b20;--glass-line:#2b323a;--glass-shadow:var(--drop);--tint-cyan:var(--accent-dim);--tint-amber:rgba(255,184,77,.12);
  --menu-bg:#1a1f24;--arc1:var(--accent-hi);--arc2:var(--accent-lo);--menu-shadow:0 0 0 1px var(--cut),0 1.4rem 3rem rgba(0,0,0,.75);--hover-tint:rgba(214,228,242,.07);--soft:rgba(214,228,242,.05);
  --topbar-bg:#171b20;--scan:transparent;--r-lg:.42rem;--r-md:.42rem;--r-sm:.32rem;--sel-chev:96a0ab;
}
:root[data-theme="light"]{
  --bg:#d3d9df;--side:#dfe4e9;--tx:#12171c;--lb:#4b5661;--lbs:#2f3840;--dm:#5b6671;--ac:#2f3842;--ln:#aab4be;--tick:#8b97a3;
  --accent-dim:rgba(185,98,47,.18);--accent-text:var(--accent-lo);
  --ok:#0f7a41;--warn:#925800;--bad:#b3202f;
  --hi:rgba(255,255,255,.95);--hi2:rgba(255,255,255,.7);--cut:#a3adb7;--rule:rgba(30,42,54,.16);--tsh:rgba(255,255,255,.75);
  --plate:linear-gradient(180deg,#f7f9fa 0,#edf0f3 5rem,#e6eaee 100%);
  --edge:inset 0 1px 0 #fff,inset 1px 0 0 rgba(255,255,255,.6),inset -1px 0 0 rgba(30,42,54,.06);
  --drop:0 0 0 1px #b4bdc6,0 .12rem .2rem rgba(30,42,54,.16),0 .9rem 1.5rem -.9rem rgba(30,42,54,.45);
  --hd:linear-gradient(180deg,#fff,#dde3e8);--hds:inset 0 1px 0 #fff,0 1px 0 #bcc5cd,0 2px 0 rgba(255,255,255,.8);
  --wellbg:linear-gradient(180deg,#b9c2cb,#c9d0d7);--well:inset 0 .12rem .25rem rgba(30,42,54,.4),inset 0 0 0 1px #a6b0ba,0 1px 0 #fff;
  --slot:radial-gradient(75% 80% at 50% 34%,#f7f9fa 0,#d5dbe1 58%,#b5bfc8 100%);
  --slots:inset 0 .14rem .35rem rgba(30,42,54,.35),inset 0 0 0 1px #a6b0ba,0 1px 0 #fff;
  --stage:radial-gradient(70% 75% at 50% 38%,#fbfcfd 0,rgba(220,226,231,0) 78%),linear-gradient(180deg,#d3dae0,#aab5bf);
  --hall:radial-gradient(56% 46% at 50% 33%,#fbfcfd 0,#e3e8ec 40%,#cbd2d9 78%,#c1c9d1 100%);
  --hangar:radial-gradient(46% 62% at 50% 44%,#fff 0,#e6eaee 45%,#cdd4db 100%);
  --tile0:radial-gradient(60% 55% at 50% 38%,#fff 0,#e1e6ea 62%,#c6ced6 100%);
  --btn:linear-gradient(180deg,#fff,#dbe1e7);--btnh:linear-gradient(180deg,#fff,#eaeef2);
  --btns:inset 0 1px 0 #fff,0 0 0 1px #a6b0ba,0 .15rem .25rem rgba(30,42,54,.2);
  --gos:inset 0 1px 0 rgba(255,255,255,.5),0 0 0 1px #5e2c14,0 .2rem .35rem rgba(30,42,54,.35);
  --raise:linear-gradient(180deg,#fff,#dfe5ea);
  --bar0:linear-gradient(#a3aeb9,#8391a0);--bark:rgba(30,42,54,.3);
  --sidebg:linear-gradient(90deg,#e9edf0,#dfe4e9 82%,#d3dae0);--band:linear-gradient(180deg,#dde2e7,#c9d0d7);
  --top:radial-gradient(70rem 34rem at 55% -8rem,#f3f5f7 0,#dfe4e8 55%,transparent 100%);
  --sil:#8794a0;--g1:#262e36;--g2:#5b6773;--g3:#8391a0;--g4:#a7b2bd;--g5:#c0c9d1;
  --panel:#f4f6f8;--panel2:#e9edf0;--bg2:#e4e8ec;--line:#c0c9d1;--purple:#5b6773;--orange:#5b6773;
  --track:#c0c9d1;--track-line:#b4bdc6;--tile:#e9edf0;--grid:#cdd4db;--hover-line:#8391a0;--heat-rgb:47,56,66;
  --glass:#eff2f4;--glass-line:#c0c9d1;--tint-amber:rgba(146,88,0,.12);
  --menu-bg:#f7f9fa;--menu-shadow:0 0 0 1px #a6b0ba,0 1.2rem 2.4rem rgba(30,42,54,.35);--hover-tint:rgba(30,42,54,.07);--soft:rgba(30,42,54,.05);
  --topbar-bg:#eff2f4;--sel-chev:4b5661;
}
html{font-size:clamp(13.8px,calc(4.5px + .68*min(100vw/90,100vh/57.4)),22.8px)}
body{font:var(--w-text) .9375rem/1.25 var(--font-display);letter-spacing:0;color:var(--tx);background:var(--bg)}
.app{display:block}.app::after,body::before{display:none}
:focus-visible{outline:2px solid var(--tx);outline-offset:2px}
.s-defs{position:absolute;width:0;height:0}
/* ==== the menu ==== */
.s-nav{position:fixed;left:0;top:0;bottom:0;width:12.5rem;z-index:20;display:flex;flex-direction:column;padding:1.3rem 0 1.2rem;overflow:hidden auto;scrollbar-width:none;
  background:var(--sidebg);border-right:1px solid var(--cut);box-shadow:inset -1px 0 0 var(--hi2),.6rem 0 1.4rem -.4rem rgba(0,0,0,.45)}
.s-nav::-webkit-scrollbar{display:none}
.s-brand{all:unset;box-sizing:border-box;display:flex;gap:.75rem;align-items:center;padding:0 1rem 1.25rem 1.35rem;cursor:pointer;flex:none}
.s-brand svg{height:3.4rem;width:2.8rem;flex:none;filter:drop-shadow(0 .16rem .16rem rgba(0,0,0,.6))}
.s-brand b{display:block;font-size:1.7rem;line-height:1;letter-spacing:.08em}.s-brand span{font-size:.7rem;color:var(--lb);white-space:nowrap}
.s-brand:focus-visible,.s-i:focus-visible{outline:2px solid var(--tx);outline-offset:-2px}
.s-i{all:unset;box-sizing:border-box;display:flex;align-items:center;gap:.7rem;height:2.15rem;margin:0 .7rem;padding-left:.7rem;width:auto;color:var(--lb);font-size:.97rem;
  position:relative;border-radius:.3rem;cursor:pointer;flex:none;white-space:nowrap}
.s-i>svg:first-child{width:1.05rem;height:1.05rem;flex:none;fill:none;stroke:var(--dm);stroke-width:1.5;stroke-linejoin:round;stroke-linecap:round}
.s-i:hover{color:var(--tx)}
.s-i.on{color:var(--tx);font-weight:var(--w-strong);background:var(--hd);box-shadow:var(--btns)}.s-i.on>svg:first-child{stroke:var(--accent-text)}
.s-i.on::before{content:"";position:absolute;left:-.7rem;top:.25rem;bottom:.25rem;width:.26rem;background:var(--fill);border-radius:0 2px 2px 0}
.s-i.sub{height:1.9rem;font-size:.9rem;margin-left:1.5rem}.s-i .chev{width:.6rem;margin-left:.2rem;transition:transform .15s}.s-i[aria-expanded="true"] .chev{transform:rotate(180deg)}
.s-nav hr{border:0;height:1px;margin:.55rem 1.4rem;flex:none;background:var(--cut);box-shadow:0 1px 0 var(--hi2)}
/* the pages scroll alone when the window is too low, the search and the foot stay */
#nav{display:flex;flex-direction:column;flex:0 1 auto;min-height:9rem;overflow:hidden auto;scrollbar-width:thin;scrollbar-color:var(--l3) transparent}#nav.more{-webkit-mask-image:linear-gradient(#000 calc(100% - 2.6rem),transparent);mask-image:linear-gradient(#000 calc(100% - 2.6rem),transparent)}.s-mgr,.s-subs{display:flex;flex-direction:column;flex:none}.s-subs[hidden]{display:none}
.s-mgn{height:1.9rem;padding:.2rem 1.35rem 0;display:flex;align-items:center;flex:none;font-size:.8rem;color:var(--lb)}.s-i[data-fold] .navlive{margin:0 -.1rem}.s-i[data-fold] .chev{margin-left:0;flex:none}.s-i.in{color:var(--tx)}.s-i.in>svg:first-child{stroke:var(--accent-text)}
.navn{margin-left:auto;margin-right:.9rem;font-style:normal;font-size:.84rem;color:var(--accent-text)}.navlive{display:none;flex:none;width:.45rem;height:.45rem;border-radius:50%;background:var(--ok);margin-left:.1rem}.navlive.on{display:block}
.s-foot{margin-top:auto;padding:.6rem 0 .1rem;display:flex;flex-direction:column;flex:none}.bellwrap{display:flex;flex-direction:column}.s-foot .s-i{width:100%;margin:0}.s-foot .s-i>i:first-child:not(.dot){display:contents}.s-foot .s-i .csr-ic{width:.95rem;height:.95rem;flex:none;stroke-width:1.6}
.s-kes{display:flex;align-items:center;gap:.7rem;margin:0 1rem .5rem;padding:.5rem .55rem;border-radius:2px;text-decoration:none;color:var(--tx);box-shadow:inset 0 0 0 1px var(--accent-hi);background:linear-gradient(90deg,var(--accent-dim),transparent 85%)}.s-kes:hover{background:var(--accent-dim)}.s-kes:focus-visible{outline:2px solid var(--tx);outline-offset:1px}.s-kes i{display:contents}.s-kes .csr-ic{width:1.5rem;height:1.5rem;flex:none;color:var(--accent-text);stroke-width:1.6}.s-kes b{display:block;font-weight:var(--w-strong);font-size:.93rem;line-height:1.25}.s-kes small{display:block;color:var(--lb);font-size:.8rem;line-height:1.25;white-space:nowrap}
.s-me.s-me{color:var(--tx);height:2.1rem;gap:.42rem}.s-me .dot{flex:none;margin:0 .5rem 0 .225rem}.s-me .sp-acct{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.s-me .sp-chan{color:var(--lb);font-size:.86rem;white-space:nowrap}.s-me .chev{width:.6rem;flex:none;margin:0 .85rem 0 auto;color:var(--lb)}.s-me[aria-expanded="true"]{background:var(--sel)}
.am-h,.am-g{color:var(--lb);font-size:.8rem;padding:.35rem 1rem .25rem;line-height:1.4}.am-s{padding:.3rem 1rem .4rem;font-size:.86rem;color:var(--lb);line-height:1.4}.am-s b{color:var(--tx);font-weight:var(--w-strong)}
.am{all:unset;box-sizing:border-box;display:grid;grid-template-columns:.95rem minmax(0,1fr) auto;gap:.7rem;align-items:center;width:100%;min-height:1.95rem;padding:0 1rem;cursor:pointer;color:var(--tx);font-size:.93rem}.am:hover{background:var(--hover-tint)}.am:focus-visible{outline:2px solid var(--tx);outline-offset:-2px}.am i{display:contents}.am .csr-ic{width:.95rem;height:.95rem;color:var(--lb);stroke-width:1.6}.am>span{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}.am small{display:flex;align-items:center;white-space:nowrap;color:var(--lb);font-size:.84rem;font-variant-numeric:tabular-nums}.am.on{background:var(--sel)}.am.on .csr-ic{color:var(--accent-text)}.am:disabled{cursor:default}.am small .chev{width:.6rem;flex:none;margin-left:.55rem;transition:transform .15s}.am[aria-expanded="true"] .chev{transform:rotate(180deg)}.am-x{padding:.35rem 0 .1rem}.am-x .s-seg{margin:0 1rem .3rem}.am-l{max-height:14.6rem;overflow:auto;scrollbar-width:thin}.am-l .am>i{display:block;width:.95rem;height:.95rem}.am-l .am .csr-ic{color:var(--accent-text)}.am-r{display:flex}.am-r .am{flex:1;min-width:0}.am-star{all:unset;cursor:pointer;display:grid;place-items:center;width:2.2rem;color:var(--lb)}.am-star.on{color:var(--accent-text)}.am-star .csr-ic{width:.95rem;height:.95rem}.am-star:focus-visible{outline:2px solid var(--tx);outline-offset:-2px}.s-nav .scopemenu hr{border:0;border-top:1px solid var(--l2);background:none;margin:.35rem 0;width:100%;height:0}.am-s[hidden]{display:none}
.s-moved{position:fixed;left:12.6rem;bottom:1.2rem;z-index:71;width:20rem;padding:1rem 1.1rem;background:var(--plate);border-radius:3px;box-shadow:0 0 0 1px var(--accent-hi),var(--menu-shadow)}.s-moved p{margin:.2rem 0 .8rem;color:var(--lb);font-size:.92rem;line-height:1.45}.s-moved b{font-weight:var(--w-strong)}
.dot{width:.6rem;height:.6rem;border-radius:50%;background:radial-gradient(circle at 35% 30%,#a9b4c0,#4d5762 60%,#2a3037);box-shadow:0 0 0 2px var(--cut);animation:none!important}
.online .dot{background:radial-gradient(circle at 35% 30%,#c9ffe0,#5be69a 45%,#1d7a48)}.busy .dot{background:radial-gradient(circle at 35% 30%,#ffe9c4,#ffb84d 45%,#96621a)}
.sp-att{display:none;width:.5rem;height:.5rem;border-radius:50%;background:var(--accent-hi);flex:none}.sp-att.on{display:block}
/* windows that open beside the menu */
.scopemenu,.bellmenu{display:none;position:fixed;left:13rem;right:auto;top:auto;bottom:1.2rem;z-index:70;width:22rem;max-height:calc(100vh - 2.4rem);overflow:auto;border:0;border-radius:.5rem;
  background:var(--plate);box-shadow:var(--edge),var(--menu-shadow);text-align:left}
.scopemenu.on{display:block;padding:.4rem 0;width:17rem}.scopemenu .coach.on{padding:.5rem 1rem .8rem}.bellmenu.on{display:block}
.selwrap{display:flex;flex-direction:column;gap:.3rem}.selwrap>span{font-size:.84rem;color:var(--lb)}
.selwrap select{font:inherit;color:var(--tx);appearance:none;height:2.35rem;padding:0 2rem 0 .8rem;border:0;border-radius:.3rem;box-shadow:var(--well);cursor:pointer;
  background:var(--chev) no-repeat right .8rem center,var(--wellbg)}
.selwrap select option,.s-seg select option{background:var(--panel);color:var(--tx)}
:root{--chev:url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='10' height='6'%3E%3Cpath d='M1 1l4 4 4-4' fill='none' stroke='%2396a0ab' stroke-width='1.6'/%3E%3C/svg%3E")}
.coach{display:none}.coach.on{display:block}.coach-t{font-weight:var(--w-strong);margin-bottom:.3rem}.coach-b{color:var(--lb);font-size:.9rem;line-height:1.45}.coach-b b{color:var(--tx)}.coach-a{display:flex;gap:.5rem;margin-top:.7rem}
.bm-head{display:flex;justify-content:space-between;align-items:center;height:2.3rem;padding:0 1rem;font-weight:var(--w-strong);background:var(--hd);box-shadow:var(--hds);position:sticky;top:0;z-index:1}
.bm-clear{all:unset;cursor:pointer;color:var(--lb);font-weight:var(--w-text);font-size:.86rem}.bm-clear:hover{color:var(--tx)}
.bm-ev{display:flex;gap:.7rem;padding:.7rem 1rem;border-top:1px solid var(--rule);box-shadow:inset 0 1px 0 var(--hi2);font-size:.9rem}
.bm-ev .bi,.bm-ev .bi svg{width:1.15rem;height:1.15rem;color:var(--warn);flex:none}.bm-ev.bad .bi,.bm-ev.bad .bi svg{color:var(--bad)}
.bm-ev .bt{font-weight:var(--w-strong)}.bm-ev .bd,.bm-ev .bw{color:var(--lb);margin-top:.15rem;line-height:1.4}.bm-ev .bw{font-size:.82rem}.bm-ev .bw a{color:var(--tx);cursor:pointer;margin-left:.6rem}
.bm-empty{padding:1.6rem 1rem;text-align:center;color:var(--lb)}
/* ==== pages ==== */
main{display:block;margin-left:12.5rem;min-height:100vh;min-width:0;position:relative;background:var(--top)}
.content{padding:0;max-width:none}
.s-page{padding:1.2rem 1.9rem 1.3rem;min-height:100vh;display:flex;flex-direction:column;gap:.9rem}
.s-page h1,.s-page h2,.s-page p,.s-head h1{margin:0;font-weight:var(--w-strong);letter-spacing:0}.s-page h1,.s-head h1{font-weight:var(--w-title)}
b,strong,h1,h2,h3,th{font-weight:var(--w-strong)}
.s-head{display:flex;justify-content:space-between;align-items:center;gap:1.5rem;min-height:2.4rem}.s-head h1{font-size:1.9rem;line-height:1.1;white-space:nowrap}
.s-hl{min-width:0}.s-ht{display:flex;align-items:center;gap:1.4rem;min-width:0}.s-ht>h1{min-width:0}.s-ht>h1 small{font-size:1rem;font-weight:var(--w-text);color:var(--lb);margin-left:.9rem}.s-ht>.s-seg{flex:none}.s-head .rt .s-find{flex:0 1 19rem;width:19rem;min-width:9rem;text-align:left}
.s-back{display:block;width:max-content;max-width:100%;color:var(--lb);font-size:.88rem;line-height:1.35}.s-back:hover{color:var(--tx);text-decoration:underline;text-underline-offset:.2rem}
.s-head .rt{margin-left:auto;display:flex;gap:1rem;align-items:center;color:var(--lb);font-size:.88rem;min-width:0;text-align:right}
.s-hd h2,.s-page h2{font-size:1.05rem;line-height:1.2;font-weight:var(--w-strong);margin:0}
.s-key{color:var(--accent-text)}.s-m{color:var(--lb)}.s-r{text-align:right}.s-n{font-variant-numeric:tabular-nums}.s-ok{color:var(--ok)}.s-bad{color:var(--bad)}.s-page b{font-weight:var(--w-strong)}.s-cutoff{overflow:hidden;text-overflow:ellipsis;white-space:nowrap;min-width:0}
.s-page a{color:inherit;text-decoration:none}.s-page a.s-m{color:var(--lb)}.s-page a.s-m:hover{color:var(--tx)}
.s-btn[hidden]{display:none!important}.s-btn{all:unset;box-sizing:border-box;display:inline-flex;align-items:center;justify-content:center;height:2.35rem;padding:0 1.1rem;border-radius:.32rem;background:var(--btn);box-shadow:var(--btns);
  font-weight:var(--w-strong);font-size:.94rem;white-space:nowrap;cursor:pointer;color:var(--tx);flex:none}
.s-btn:hover{background:var(--btnh)}.s-btn:focus-visible{outline:2px solid var(--tx);outline-offset:2px}.s-btn.p{background:var(--go);box-shadow:var(--gos);color:var(--on)}.s-btn.p:hover{background:var(--goh)}
.s-btn.s{height:1.9rem;padding:0 .75rem;font-size:.86rem}.s-btn[disabled]{opacity:.45;cursor:default}
.s-page a.s-btn.p{color:var(--on)}
.s-seg{display:flex;gap:2px;padding:3px;border-radius:.45rem;background:var(--wellbg);box-shadow:var(--well);flex:none}
.s-seg>*{all:unset;box-sizing:border-box;height:2rem;padding:0 1.05rem;display:flex;align-items:center;border-radius:.3rem;color:var(--lb);cursor:pointer;white-space:nowrap;font-size:.94rem}
.s-seg>select{padding-right:1.9rem;background:var(--chev) no-repeat right .7rem center;text-overflow:ellipsis;max-width:11rem}
.s-seg>.on{background:var(--go);color:var(--on);font-weight:var(--w-strong);box-shadow:var(--gos)}.s-seg>:not(.on):hover{color:var(--tx)}.s-seg>:focus-visible{outline:2px solid var(--tx);outline-offset:1px}
.s-seg.s>*{height:1.55rem;padding:0 .7rem;font-size:.82rem}.s-seg.s>select{padding-right:1.6rem;max-width:9rem}
.s-plate{background:var(--plate);box-shadow:var(--edge),var(--drop);border-radius:.42rem;min-width:0}
.s-sec{background:var(--plate);box-shadow:var(--edge),var(--drop);border-radius:.42rem;display:flex;flex-direction:column;min-width:0;min-height:0}
.s-hd{display:flex;justify-content:space-between;align-items:center;gap:1rem;height:2.1rem;padding:0 1rem;border-radius:.42rem .42rem 0 0;background:var(--hd);box-shadow:var(--hds);flex:none}
.s-hd>span,.s-hd>a{font-size:.84rem;color:var(--lb);white-space:nowrap}.s-hd>a:hover{color:var(--tx)}.s-bd{padding:.55rem 1rem .6rem;display:flex;flex-direction:column;flex:1;min-height:0}
.s-grid{display:grid;gap:.9rem;min-height:0}.s-fill{flex:1}.s-col{display:flex;flex-direction:column;gap:.9rem;min-width:0;min-height:0}
.s-dn{gap:.7rem}.s-dn .s-col{gap:.7rem}.s-dn .s-hd{height:1.9rem}.s-dn .s-bd{padding:.45rem 1rem .5rem}
.s-row{display:grid;align-items:center;border-top:1px solid var(--rule);box-shadow:inset 0 1px 0 var(--hi2)}.s-row:first-child{border:0;box-shadow:none}
button.s-row,button.s-tile,button.s-ring{appearance:none;font:inherit;color:inherit;text-align:left;background:none;border-left:0;border-right:0;border-bottom:0;cursor:pointer}
a.s-row:hover,button.s-row:hover,.s-hov:hover{background:var(--hover-tint)}
.s-sel{background:var(--raise)!important;box-shadow:inset 0 1px 0 var(--hi),inset .26rem 0 0 var(--accent),0 0 0 1px var(--cut)!important;border-radius:.3rem;border-color:transparent}
.s-inp{display:block;box-sizing:border-box;width:100%;height:2.35rem;padding:0 .8rem;border:0;border-radius:.3rem;background:var(--wellbg);box-shadow:var(--well);color:var(--tx);font:inherit}
.s-inp::placeholder{color:var(--lb);opacity:1}.s-inp:focus-visible{outline:2px solid var(--ac);outline-offset:1px}.s-inp::-webkit-search-cancel-button{display:none}
/* one look for every search: a frame, the magnifier, the x (R12) */
.s-find{position:relative;min-width:0}.s-find>svg{position:absolute;z-index:1;left:.7rem;top:50%;width:1rem;height:1rem;margin-top:-.5rem;color:var(--accent-hi);pointer-events:none}.s-find .s-inp{padding:0 2.2rem 0 2.2rem}.s-clr{all:unset;position:absolute;right:.25rem;top:.25rem;width:1.85rem;height:1.85rem;display:grid;place-items:center;border-radius:.25rem;color:var(--lb);cursor:pointer}
.s-clr svg{width:.8rem;height:.8rem}.s-clr:hover{color:var(--tx);background:var(--hover-tint)}.s-clr:focus-visible{outline:2px solid var(--tx)}.s-inp:placeholder-shown+.s-clr{visibility:hidden}
.s-empty{border-radius:.3rem;color:var(--lb);display:flex;align-items:center;justify-content:center;text-align:center;font-size:1rem;background:var(--wellbg);box-shadow:var(--well);padding:.6rem 1rem;flex:1}
/* a picture in its slot, a plain silhouette until it is there or when there is none */
.s-slot{background:var(--slot);box-shadow:var(--slots);border-radius:.3rem;position:relative;overflow:hidden;min-width:0;min-height:0;display:block}
.s-pic{position:absolute;inset:0;display:block}
.s-pic>svg{position:absolute;inset:0;margin:auto;width:52%;height:62%;fill:var(--sil);filter:drop-shadow(0 .1rem .08rem rgba(0,0,0,.45))}
.s-pic>img{position:absolute;inset:0;margin:auto;max-width:90%;max-height:88%;object-fit:contain;opacity:0;filter:brightness(1.12) drop-shadow(0 .22rem .18rem rgba(0,0,0,.6))}
.s-pic.ok>img{opacity:1}.s-pic.ok>svg{display:none}.s-pic.photo>img{width:100%;height:100%;max-width:none;max-height:none;object-fit:cover;filter:none}
.s-off .s-pic>img{filter:grayscale(1) brightness(.62) contrast(.9)}.s-off .s-pic>svg{opacity:.6}
.s-scale{height:.55rem;position:relative;background:var(--wellbg);box-shadow:var(--well);border-radius:2px;overflow:hidden;display:block}
.s-scale>i{position:absolute;left:0;top:0;bottom:0;background:var(--fill);box-shadow:1px 0 2px rgba(0,0,0,.6)}.s-scale>i.ok{background:linear-gradient(#a5f5c8,#5be69a 45%,#2f9c60)}
.s-scale>s{position:absolute;right:0;top:0;bottom:0;background:repeating-linear-gradient(90deg,var(--tick) 0 1px,transparent 1px .38rem)}
.s-tb{width:100%;border-collapse:collapse;font-size:.88rem}.s-tb td,.s-tb th{border-top:1px solid var(--rule);box-shadow:inset 0 1px 0 var(--hi2);padding:.17rem .8rem .17rem 0;text-align:left;font-weight:var(--w-text);white-space:nowrap}
.s-tb th{border:0;box-shadow:none;color:var(--lb);font-size:.84rem}.s-tb .s-r{text-align:right;padding-right:0;padding-left:.8rem}
.s-facts>div{display:flex;justify-content:space-between;align-items:center;gap:1rem;border-top:1px solid var(--rule);box-shadow:inset 0 1px 0 var(--hi2);padding:.46rem 0}.s-facts span{color:var(--lb)}
.s-f4{display:flex;margin-top:auto}.s-f4>div{padding:0 1.05rem;border-left:1px solid var(--rule);box-shadow:inset 1px 0 0 var(--hi2);white-space:nowrap;min-width:0}.s-f4>div:first-child{padding-left:0;border:0;box-shadow:none}
.s-f4 span{display:block;color:var(--lb);font-size:.86rem;margin-bottom:.15rem}
.s-disc{width:1.65rem;height:1.65rem;border-radius:50%;display:grid;place-items:center;font-style:normal;font-weight:var(--w-strong);font-size:.92rem;color:#0b0d10;background:radial-gradient(circle at 38% 25%,#fff,#ccd5de 60%,#97a3af);box-shadow:inset 0 1px 0 #fff,0 0 0 2px var(--cut),0 .2rem .35rem rgba(0,0,0,.6)}
.s-disc.g{background:radial-gradient(circle at 38% 25%,#c4ffdc,#5be69a 60%,#33ac6b)}.s-disc.a{background:radial-gradient(circle at 38% 25%,#ffe3b5,#ffb84d 60%,#d08a20)}
.s-coin{display:block;width:100%;height:auto;overflow:visible}.s-coin .lg{filter:drop-shadow(0 2px 1.6px rgba(0,0,0,.85))}.s-coin text{display:none}.s-coin.ini text{display:block}
/* columns on a scale */
.s-cols{display:grid;grid-template-columns:auto minmax(0,1fr);grid-template-rows:minmax(0,1fr) auto;column-gap:.55rem;flex:1;min-height:0}
.s-cols .ya{position:relative;min-width:1.7rem;font-size:.78rem;color:var(--dm);font-variant-numeric:tabular-nums}.s-cols .ya s{position:absolute;right:0;text-decoration:none;transform:translateY(50%);line-height:1}
.s-cols .pl{position:relative;background:var(--wellbg);box-shadow:var(--well);border-radius:3px}.s-cols .pl>hr{position:absolute;left:0;right:0;margin:0;border:0;height:1px;background:var(--hi2)}
.s-cols .bs,.s-cols .xa{display:flex;gap:min(1.1rem,1.2%);padding:0 .6rem}.s-cols .bs{position:absolute;inset:0;align-items:flex-end}
.s-cols .bs>*{all:unset;flex:1;position:relative;min-width:0;height:100%;display:flex;flex-direction:column;justify-content:flex-end;align-items:center}.s-cols .bs>button{cursor:pointer}.s-cols .bs>button:hover{background:var(--hover-tint)}.s-cols .bs>button:focus-visible{outline:2px solid var(--tx);outline-offset:-2px}
.s-cols .bs b{font-weight:var(--w-text);font-size:.86rem;color:var(--lb);line-height:1.35}
.s-cols .bs i{display:block;width:min(74%,5.4rem);background:linear-gradient(90deg,rgba(255,255,255,.06),transparent 14% 86%,rgba(0,0,0,.14)),var(--bar0);box-shadow:inset 0 1px 0 rgba(230,240,250,.3)}
.s-cols .bs .on b{color:var(--tx);font-weight:var(--w-strong);font-size:1rem}.s-cols .bs .on i{background:linear-gradient(90deg,rgba(255,255,255,.16),transparent 14% 86%,rgba(0,0,0,.14)),var(--bar1);box-shadow:inset 0 1px 0 rgba(255,255,255,.45),0 0 .6rem var(--bark)}
.s-cols .xa{grid-column:2;padding-top:.3rem}.s-cols .xa>span{flex:1;text-align:center;font-size:.86rem;color:var(--lb);white-space:nowrap;min-width:0}.s-cols .xa .on{color:var(--tx)}
.s-cols .mk{position:absolute;top:0;bottom:0;border-left:1px dashed var(--g2)}.s-cols .mk em{position:absolute;top:.35rem;right:.5rem;font-style:normal;font-size:.8rem;color:var(--ac);white-space:nowrap}
/* ==== windows and the pages still to be redrawn ==== */
.modal-back{background:rgba(4,6,8,.68);backdrop-filter:none}:root[data-theme="light"] .modal-back{background:rgba(40,50,60,.4)}
.modal,.kpop{background:var(--plate);border:0;box-shadow:var(--edge),var(--menu-shadow);border-radius:.5rem}
.modal .mh,.set-p>h3{font-weight:var(--w-strong);letter-spacing:0}
.mbtn{background:var(--btn);border:0;box-shadow:var(--btns);color:var(--tx);border-radius:.32rem;font-family:inherit;font-weight:var(--w-strong)}.mbtn:hover{background:var(--btnh);border:0;color:var(--tx)}
.mbtn.go{background:var(--go);box-shadow:var(--gos);color:var(--on)}.mbtn.go:hover{background:var(--goh);color:var(--on);filter:none}
.dcard,.tlmcard,.onlinebar{background:var(--raise);border:0;box-shadow:inset 0 1px 0 var(--hi),0 0 0 1px var(--cut);border-radius:.42rem}
.dct .csr-ic,.foot-link .csr-ic{color:var(--lb)}
.set-l{background:var(--hd);border-right:1px solid var(--cut)}.set-tabs button{border-radius:.3rem;font-family:inherit}.set-tabs button[aria-selected="true"]{background:var(--go);color:var(--on);box-shadow:var(--gos)}
.mbtn .csr-ic{display:inline-block;width:1.1rem;height:1.1rem;vertical-align:-.2rem;margin-right:.4rem}
.modal input[type=text],.modal select{background:var(--wellbg);border:0;box-shadow:var(--well);color:var(--tx);border-radius:.3rem}.modal select option{background:var(--panel);color:var(--tx)}
.modal input[type=checkbox]{accent-color:var(--accent)}
.kpop{left:13rem!important;top:auto!important;bottom:1.2rem;max-height:calc(100vh - 2.4rem);overflow:auto}.kpop::before{display:none}.kpop.sheet{left:0!important;bottom:0}.kh{letter-spacing:0}.khead .kic,.kacts .kbtn i{color:var(--tx);background:none}
.alert{background:var(--plate);border:0;box-shadow:inset .26rem 0 0 var(--warn),var(--edge),var(--menu-shadow);border-radius:.42rem;padding-left:1.1rem}.alert.bad{box-shadow:inset .26rem 0 0 var(--bad),var(--edge),var(--menu-shadow)}
.alert .ai{color:var(--warn)}.alert.bad .ai{color:var(--bad)}
.card,.profile{background:var(--plate);border:0;box-shadow:var(--edge),var(--drop);border-radius:.42rem;corner-shape:round;-webkit-backdrop-filter:none;backdrop-filter:none}
.card h3{font-weight:var(--w-strong);letter-spacing:0;text-transform:none;margin:-22px -24px 14px;padding:0 1rem;min-height:2.1rem;align-items:center;background:var(--hd);box-shadow:var(--hds);border-radius:.42rem .42rem 0 0;font-size:1.05rem}
.gt,.card h3 .u{letter-spacing:0;text-transform:none}
.foot-link,.act{border-radius:.32rem;background:var(--btn);border:0;box-shadow:var(--btns);color:var(--tx)}
@media(max-width:900px){
  html{font-size:15px}.s-nav{width:3.6rem;padding:.8rem 0}main{margin-left:3.6rem}.s-brand{padding:0 0 .8rem;justify-content:center}.s-brand div,.s-i span,.s-i .chev,.s-kes span{display:none}
  .navn{position:absolute;right:.15rem;top:.1rem;margin:0;font-size:.72rem}.s-i,.s-i.sub{margin:0 .5rem;padding:0;justify-content:center;height:2.6rem}.s-i>svg:first-child{width:1.3rem;height:1.3rem}.s-foot{padding:.6rem .5rem 0}.s-foot .s-i{padding:0}.s-foot .s-i .csr-ic{width:1.3rem;height:1.3rem}.s-kes{justify-content:center;margin:0 .5rem .4rem;padding:.4rem 0}.s-moved{left:4rem;width:min(20rem,calc(100vw - 6rem))}
  /* only icons: a line instead of the name, a ground under the open group */
  #nav{scrollbar-width:none}.s-mgn{height:1px;padding:0;margin:.4rem .8rem;background:var(--l2)}.s-mgn span{display:none}.s-subs{background:var(--hover-tint)}.s-i[data-fold] .chev{display:block;position:absolute;right:.35rem;bottom:.3rem;width:.5rem;margin:0}#nav .navlive{position:absolute;right:.4rem;top:.35rem;margin:0}
  .scopemenu,.bellmenu{left:4rem;width:min(22rem,calc(100vw - 4.6rem))}.s-page{padding-left:.9rem;padding-right:.9rem}.s-head{flex-wrap:wrap;gap:.5rem 1rem}.s-head .rt{flex-wrap:wrap;gap:.5rem .7rem;margin-left:0;text-align:left}.s-head .rt .s-find{flex:1 1 100%;width:100%}.s-ht{flex-wrap:wrap;gap:.3rem 1rem}.kpop:not(.sheet){left:4rem!important}
}
@media(prefers-reduced-motion:reduce){.s-i .chev{transition:none}}
"""

# the mark: a copper chevron over a steel one, each lit on the left and shaded on the right.
# The same drawing as csr.ico and the preview card, which tools/make_icon.py draws. Kestrel has its own colors.
LOGO = ('<svg viewBox="0 0 90 110" aria-label="CSR">'
        '<polygon points="45,4 45,30 22,58 4,58" fill="url(#lgcl)"/><polygon points="45,4 86,58 68,58 45,30" fill="url(#lgcr)"/>'
        '<polygon points="45,44 45,68 38,78 20,78" fill="url(#lgsl)"/><polygon points="45,44 70,78 52,78 45,68" fill="url(#lgsr)"/>'
        '<rect x="42.6" y="88.5" width="4.8" height="17" rx="2.4" fill="url(#lgcr)"/></svg>')

# the browser tab's icon: the same mark without the drop, as wide as the square
ICON = ("""<link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='2 -2 86 86'>"""
        """<polygon points='45,4 45,30 22,58 4,58' fill='%23e5985f'/><polygon points='45,4 86,58 68,58 45,30' fill='%23ae5a2b'/>"""
        """<polygon points='45,44 45,68 38,78 20,78' fill='%23b5bfc8'/><polygon points='45,44 70,78 52,78 45,68' fill='%23748089'/></svg>">""")

DEFS = r"""<svg class="s-defs" aria-hidden="true"><defs>
<linearGradient id="bz" x1="0" y1="0" x2=".5" y2="1"><stop offset="0" stop-color="#aab5c0"/><stop offset=".3" stop-color="#4b545e"/><stop offset=".62" stop-color="#1c2126"/><stop offset="1" stop-color="#5a646f"/></linearGradient>
<linearGradient id="bz2" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#050608"/><stop offset="1" stop-color="#6b7681"/></linearGradient>
<radialGradient id="ds" cx=".5" cy=".26" r=".85"><stop offset="0" stop-color="#3f4851"/><stop offset=".55" stop-color="#1e2429"/><stop offset="1" stop-color="#0c0f12"/></radialGradient>
<radialGradient id="dsh" cx=".5" cy=".56" r=".5"><stop offset=".8" stop-color="#000" stop-opacity="0"/><stop offset="1" stop-color="#000" stop-opacity=".75"/></radialGradient>
<linearGradient id="arc" x1="0" y1="0" x2="1" y2="1"><stop offset="0" style="stop-color:var(--arc1)"/><stop offset="1" style="stop-color:var(--arc2)"/></linearGradient>
<linearGradient id="lgcl" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#f6b78d"/><stop offset="1" stop-color="#d57a42"/></linearGradient>
<linearGradient id="lgcr" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#cf7038"/><stop offset="1" stop-color="#8c421d"/></linearGradient>
<linearGradient id="lgsl" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#d3dbe2"/><stop offset="1" stop-color="#97a3ae"/></linearGradient>
<linearGradient id="lgsr" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#8f9ba6"/><stop offset="1" stop-color="#586370"/></linearGradient>
</defs></svg>"""

FRAME_HTML = DEFS + r"""
<div class="app">
  <aside class="s-nav" id="side">
    <button class="s-brand" id="homeBtn" type="button" title="Overview">""" + LOGO + r"""<div><b>CSR</b><span>Citizen Service Record</span></div></button>
    <button class="s-fs" id="fsBtn" type="button" title="Search Everything" aria-haspopup="dialog"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.2"/><path d="M15.2 15.2l5.3 5.3"/></svg><span>Search</span><small id="fsKey">Ctrl K</small></button>
    <nav id="nav" aria-label="Pages"></nav>
    <div class="s-foot">
      <a class="s-kes" id="navKestrel" href="#kestrel" style="display:none"><i data-ic="tablet"></i><span><b>Kestrel K-7</b><small>On Your Tablet</small></span></a>
      <div class="bellwrap" id="bellWrap" style="display:none">
        <button class="s-i" id="bellBtn" type="button" title="Alerts"><i data-ic="bell"></i><span>Alerts</span><b class="navn" id="bellBadge"></b></button>
        <div class="bellmenu" id="bellMenu"><div class="bm-head"><span>Alerts</span><button class="bm-clear" id="bellClear" type="button">Clear All</button></div><div class="bm-list" id="bellList"></div></div>
      </div>
      <button class="s-i" id="dataBtn" type="button" title="Settings" style="display:none"><i data-ic="tools"></i><span>Settings</span></button>
      <hr>
      <div id="scopeWrap">
        <button class="s-i s-me" id="scopeBtn" type="button" aria-haspopup="dialog" aria-expanded="false" aria-controls="scopeMenu">
          <i class="dot"></i><span class="sp-acct" id="spAcct"></span><span class="sp-chan" id="spChan">LIVE</span><i class="sp-att" id="spAtt" title="Check your main account"></i><svg class="chev" viewBox="0 0 10 7" aria-hidden="true"><path d="M1 6l4-4 4 4" fill="none" stroke="currentColor" stroke-width="1.4"/></svg></button>
        <div class="scopemenu" id="scopeMenu" role="dialog" aria-label="Account and CSR">
          <div class="coach" id="mainHint" role="note">
            <div class="coach-t">More Than One Account</div>
            <div class="coach-b">CSR opened <b id="hintWho">this one</b>, it has the most sessions. Pick another below if it isn&rsquo;t your main.</div>
            <div class="coach-a"><button class="mbtn go" id="hintSet">Keep as Main</button><button class="mbtn" id="hintNo">Not Now</button></div>
          </div>
          <div id="acctList" role="group" aria-label="Account"></div>
          <hr>
          <button class="am" id="refreshBtn" type="button" style="display:none"><i data-ic="refresh"></i><span>Refresh Data</span></button>
          <button class="am" id="themeBtn" type="button"><i id="themeIc"></i><span>Appearance</span><small id="themeTx">Dark</small></button>
          <hr>
          <a class="am" id="issuesLnk" href="https://github.com/archelium/csr/blob/main/KNOWN_ISSUES.md" target="_blank" rel="noopener"><i data-ic="warning"></i><span>Known Issues</span></a>
          <button class="am" id="tourBtn" type="button"><i data-ic="compass"></i><span>Take the Tour</span></button>
          <button class="am" id="aboutBtn" type="button"><i data-ic="info"></i><span>About &amp; Legal</span></button>
          <hr>
          <div class="am-s"><b id="smState">Checking</b><div id="smBody"></div></div>
          <div id="smActs"></div>
          <div class="am-g" id="gen"></div>
        </div>
      </div>
      <button class="upl" id="verLine" type="button">CSR __CSR_VERSION__</button>
    </div>
  </aside>
  <main>
    <div class="content" id="content"></div>
  </main>
</div>
"""

# Menu, scope switch, pictures and drawn parts. Uses $, esc, fmt and the scope functions of the page.
STEEL_JS = r"""
// the hours are measured, so they are drawn again once the typeface is there
document.fonts.load('700 20px "Hanken Grotesk"','0').then(f=>{ if(f.length&&section==='overview') redraw(); }).catch(()=>{});

// ---- the menu, sorted by what you want to do: [name of the group, its pages]. A page shows up once SECTIONS has it, its name comes from there
const NAV=[['',['overview']],['Play',['next','blueprints','reputation','plan','places']],['Ships and Gear',['ships','loadouts','items']],['Record',['career','pc']]];
// these two fold
const NAV_FOLD={career:['Career',['missions','flight','combat','economy','activity','orgs']],pc:['Game and PC',['stability','system']]};
const navHome=k=>Object.keys(NAV_FOLD).find(f=>NAV_FOLD[f][1].includes(k))||'';
const NAV_PAGES=NAV.flatMap(g=>g[1]).flatMap(k=>NAV_FOLD[k]?NAV_FOLD[k][1]:[k]);
const NAV_IC={overview:'M2 13V7l6-4 6 4v6zM6 13V9h4v4',next:'M2 8h10M8 4l4 4-4 4M14.5 3v10',blueprints:'M2 2h12v12H2zM5 5h6v6H5zM8 2v3M8 11v3M2 8h3M11 8h3',reputation:'M8 1.5l5.5 2.2v4C13.5 11 11 13.5 8 14.5 5 13.5 2.5 11 2.5 7.7v-4zM5.5 7.5l2 2 3-3.5',
  plan:'M3.5 12.5a1.5 1.5 0 1 0 0-.01M12.5 3.5a1.5 1.5 0 1 0 0-.01M5 12.5h5a2.25 2.25 0 0 0 0-4.5H6a2.25 2.25 0 0 1 0-4.5h5',places:'M8 14.5S3 10 3 6.3a5 5 0 0 1 10 0C13 10 8 14.5 8 14.5zM8 8a1.7 1.7 0 1 0 0-.01',missions:'M4 2h8v12H4zM6 5.5h4M6 8h4M6 10.5h2.5',
  ships:'M8 1.5l1.5 6 5 3v1.5l-5-1v2l1.5 1.5H5l1.5-1.5v-2l-5 1V10.5l5-3z',flight:'M2 12c4 0 6-1.5 8-6M7.5 6.5L10.5 5l1.3 3M2 14.5h12',combat:'M8 1.5v3M8 11.5v3M1.5 8h3M11.5 8h3M12.5 8a4.5 4.5 0 1 0 0 .01',economy:'M2 13.5h12M3.5 13v-4M6.5 13V6M9.5 13V8M12.5 13V3',
  loadouts:'M2 4.5h7M13 4.5h1M9 2.5h4v4H9zM2 11.5h1M7 11.5h7M3 9.5h4v4H3z',items:'M2.5 3h11M2.5 6.5h11M2.5 10h11M2.5 13.5h11M6 3v10.5',activity:'M8 4v4l3 2M14 8a6 6 0 1 0 0 .01',stability:'M1.5 8.5h3l2-5 3 9 2-4h3',system:'M2 3h12v8H2zM6 13.5h4M8 11v2.5',orgs:'M6 7a2.3 2.3 0 1 0 0-.01M2 13.5c0-3 8-3 8 0M11 7.5a2 2 0 1 0-.5-3.5M12 10c1.5.3 2.5 1.5 2.5 3',legacy:'M3 3l10 10M13 3L3 13M2 11l3 3M14 11l-3 3',career:'M8 1.5a4.1 4.1 0 1 0 0 8.2 4.1 4.1 0 0 0 0-8.2M5.6 9l-1.4 5.5L8 12.6l3.8 1.9L10.4 9',pc:'M1.5 3h8.5v7H1.5zM5.7 10v3.2M3.5 13.2h4.5M12.3 3h2.2v10.2h-2.2z'};
// which ones are open, kept in the browser. navAt: the page the menu was drawn for last
let navOpen=(()=>{ try{ return JSON.parse(localStorage.getItem('csr_menu'))||{}; }catch(e){ return {}; } })(), navAt='';
function navFold(k,on){ if(!!navOpen[k]===on) return; navOpen[k]=on; try{ localStorage.setItem('csr_menu',JSON.stringify(navOpen)); }catch(e){} }
function navSec(){ return section==='ship' ? 'ships' : section==='mine' ? 'next' : section; }
function navIcon(k){ return `<svg viewBox="0 0 16 16" aria-hidden="true"><path d="${NAV_IC[k]}"/></svg>`; }
function renderNav(){
  // a page inside a closed group opens it, however you got there. Closing it again on that page is up to you
  const cur=navSec(), home=navHome(cur), moved=navAt!==cur, el=$('#nav'), was=document.activeElement, key=was&&el.contains(was)?was.dataset.sec?`[data-sec="${was.dataset.sec}"]`:`[data-fold="${was.dataset.fold}"]`:'';
  if(home&&moved) navFold(home,true); navAt=cur;
  const live='<i class="navlive" id="navLive"></i>';
  const li=(k,c)=>SECTIONS[k]?`<button type="button" class="s-i ${c||''} ${k===cur?'on':''}" data-sec="${k}" ${k===cur?'aria-current="page"':''} title="${esc(SECTIONS[k].title)}">${navIcon(k)}<span>${esc(SECTIONS[k].title)}</span>${k==='stability'&&navOpen.pc?live:''}</button>`:'';
  const fold=k=>{ const [t,L]=NAV_FOLD[k], on=!!navOpen[k]; return `<button type="button" class="s-i ${!on&&home===k?'in':''}" data-fold="${k}" aria-expanded="${on}" aria-controls="nav-${k}" title="${t}">${navIcon(k)}<span>${t}</span>${k==='pc'&&!on?live:''}<svg class="chev" viewBox="0 0 10 7" aria-hidden="true"><path d="M1 1l4 4 4-4" fill="none" stroke="currentColor" stroke-width="1.6"/></svg></button><div class="s-subs" id="nav-${k}" role="group" aria-label="${t}" ${on?'':'hidden'}>${L.map(p=>li(p,'sub')).join('')}</div>`; };
  el.innerHTML=NAV.map(([t,L])=>`<div class="s-mgr" ${t?`role="group" aria-label="${t}"`:''}>${t?`<div class="s-mgn" aria-hidden="true"><span>${t}</span></div>`:''}${L.map(k=>NAV_FOLD[k]?fold(k):li(k)).join('')}</div>`).join('');
  if(key){ const b=el.querySelector(key); if(b) b.focus({preventScroll:true}); }
  if(moved){ const b=el.querySelector('.s-i.on'); if(b) b.scrollIntoView({block:'nearest'}); }
  navMore(); if(typeof LAST_WATCH!=='undefined' && LAST_WATCH) navLive(LAST_WATCH);
}
$('#nav').onclick=e=>{
  const s=e.target.closest('[data-sec]'); if(s){ gotoSec(s.dataset.sec); return; }
  const f=e.target.closest('[data-fold]'); if(!f) return; const k=f.dataset.fold; navFold(k,!navOpen[k]); renderNav();
  // its last page is in view, above the fade
  if(navOpen[k]){ const n=$('#nav'), low=$('#nav-'+k).getBoundingClientRect().bottom+3*parseFloat(getComputedStyle(document.documentElement).fontSize)-n.getBoundingClientRect().bottom; if(low>0) n.scrollTop+=low; } navMore(); };
// the last row fades while more follows below
function navMore(){ const n=$('#nav'); n.classList.toggle('more',n.scrollHeight-n.clientHeight-n.scrollTop>4); }
$('#nav').addEventListener('scroll',navMore,{passive:true}); addEventListener('resize',navMore);
$('#navKestrel').onclick=e=>{ e.preventDefault(); kestrelOpen(); };

// ---- the scope switch: All Time, since the wipe, one patch
function scopeSeg(cls){
  const era=Object.keys(A().eras||{}).find(k=>k.startsWith('since-')), pre=Object.keys(A().eras||{}).filter(k=>k.startsWith('pre-')), L=(A().order||[]).slice().reverse();
  const b=(k,t)=>`<button type="button" data-scope="${k}" class="${current===k?'on':''}" aria-pressed="${current===k}">${t}</button>`;
  const own=current!=='all'&&current!==era;
  return `<div class="s-seg ${cls||''}" role="group" aria-label="Period">${b('all','All Time')}${era?b(era,'Since '+era.slice(6)):''}`+
    (L.length+pre.length?`<select data-scopesel class="${own?'on':''}" aria-label="Patch">${own?'':'<option value="">Patch</option>'}${L.map(k=>[k,pShort(k)]).concat(pre.map(k=>[k,'Before '+k.slice(4)])).map(([k,t])=>`<option value="${k}" ${k===current?'selected':''}>${esc(t)}</option>`).join('')}</select>`:'')+`</div>`;
}
function setScope(k){ if(!k||k===current) return; current=k; render(); }
document.addEventListener('click',e=>{ const b=e.target.closest('[data-scope]'); if(b) setScope(b.dataset.scope); });
document.addEventListener('change',e=>{ if(e.target.matches('[data-scopesel]')) setScope(e.target.value); });

// ---- pictures. The app serves them at /api/pic. While one loads, offline, for an item without a
// picture and in a saved copy of the page the silhouette of its type stands in the same box.
const SIL={
  ship:'M50 6l5 34 37 26v9l-35-9-2 14 11 9v5H34v-5l11-9-2-14-35 9v-9l37-26z',
  helmet:'M50 14c22 0 34 15 34 36v24c0 8-10 14-20 14H36c-10 0-20-6-20-14V50c0-21 12-36 34-36zM27 50v12c0 5 3 8 8 8h30c5 0 8-3 8-8V50c-14-7-32-7-46 0z',
  core:'M34 12l8 7h16l8-7 14 8 6 24-9 4v22l-9 18H32l-9-18V48l-9-4 6-24z',arms:'M24 12c12 0 17 8 16 20l-3 26 4 26c0 6-4 8-8 8s-8-2-9-8l-7-28 1-34c0-6 2-10 6-10zM76 12c-12 0-17 8-16 20l3 26-4 26c0 6 4 8 8 8s8-2 9-8l7-28-1-34c0-6-2-10-6-10z',
  legs:'M28 8h44l5 34-5 26 4 24H57l-4-46h-6l-4 46H24l4-24-5-26z',backpack:'M36 16c0-6 4-8 14-8s14 2 14 8h8c6 0 9 4 9 10v56c0 6-4 10-10 10H29c-6 0-10-4-10-10V26c0-6 3-10 9-10zM30 56v18h40V56z',
  suit:'M42 6h16l3 12 17 6 6 34-9 3-6-22-2 20 5 35H57l-5-32h-4l-5 32H28l5-35-2-20-6 22-9-3 6-34 17-6z',
  rifle:'M4 44h52l4-6h16v6h20v7H72l-2 5h-9l5 22H54l-6-20H36l-4 16H22l3-18-21-4z',pistol:'M14 32h72v15H58l-3 9H43l-7 28H18l8-34H14z',mag:'M36 8h26l2 40-10 44-24-6 8-38z',
  shipgun:'M4 44h40v-4h16v-6h26l10 8v18l-12 10H56l-6-10H4v-5h28v-6H4z',cooler:'M10 34l16-14h54l10 10v32L74 80H18L10 70zM22 38v28h8V38zM38 38v28h8V38zM54 38v28h8V38zM70 38v28h8V38z',
  shield:'M50 8l34 12v26c0 24-16 38-34 46C32 84 16 70 16 46V20zM50 24L30 31v16c0 14 9 23 20 29 11-6 20-15 20-29V31z',power:'M22 24h56v52H22zM34 12h10v12H34zM56 12h10v12H56zM34 76h10v12H34zM56 76h10v12H56zM52 32L38 54h10l-4 16 18-24H51z',
  drive:'M14 38h10l8-14h36l8 14h10v24H76l-8 14H32l-8-14H14zM50 36a14 14 0 1 0 0 28 14 14 0 0 0 0-28z',mining:'M8 42h34l10-10h22l18 12v12L74 68H52L42 58H8v-5h22v-6H8z',shirt:'M34 14l16 8 16-8 24 16-9 18-11-5v45H30V43l-11 5-9-18z',
  optic:'M12 40h12v-6h50l14 10v14L74 68H24v-6H12zM36 72h24v10H36z',item:'M50 10l36 18v44L50 90 14 72V28zM50 20L26 32l24 12 24-12z',outpost:'M50 28a22 22 0 1 0 0 44 22 22 0 0 0 0-44z',place:'M14 84V44l24-14v14l24-14v14h24v40zM28 60v12h12V60zM56 60v12h12V60z',
  body:'M50 12a38 38 0 1 0 0 76 38 38 0 0 0 0-76zM50 22a28 28 0 0 1 26 18c-14 6-38 6-52 0a28 28 0 0 1 26-18z',unknown:'M50 14a36 36 0 0 1 25 10l-7 7a26 26 0 0 0-18-7zM80 30a36 36 0 0 1 6 24l-10-1a26 26 0 0 0-4-17zM84 64a36 36 0 0 1-17 18l-4-9a26 26 0 0 0 12-13zM56 86a36 36 0 0 1-25-6l6-8a26 26 0 0 0 18 4zM22 72a36 36 0 0 1-8-24l10 1a26 26 0 0 0 6 17zM18 38a36 36 0 0 1 18-20l4 9a26 26 0 0 0-13 14z'};
// changes with the pictures, else the browser shows the ones from before an update for a day
const PIC_V='__PIC_V__';
const PIC_OFF=location.protocol==='file:';
function picSrc(kind,key,s){ return `/api/pic?k=${kind}&c=${encodeURIComponent(key)}&s=${s||480}&v=${PIC_V}`; }
function picOk(img){ img.parentNode.classList.add('ok'); }
// what to draw: kind ship, concept (announced only), item, place or made (a place from the game files), key the class or the place's name, o.sil the silhouette, o.s 480 or 1600 (made 960), o.now: load at once
function picHtml(kind,key,o={}){
  const sil=SIL[o.sil]||SIL[kind]||SIL.item;
  return `<span class="s-pic ${kind==='place'||kind==='made'?'photo':kind==='ship'||kind==='paint'||kind==='concept'?'paint':''} ${o.cls||''}" aria-hidden="true"><svg viewBox="0 0 100 100"><path fill-rule="evenodd" d="${sil}"/></svg>`+
    (key&&!PIC_OFF?`<img src="${picSrc(kind,key,o.s)}" alt="" ${o.now?'':'loading="lazy"'} decoding="async" onload="picOk(this)" onerror="this.remove()">`:'')+`</span>`;
}
function slotHtml(kind,key,o={}){ return `<span class="s-slot ${o.c||''}" style="${o.st||''}">${picHtml(kind,key,o)}${o.in||''}</span>`; }

// ---- parts
const secBox=(t,r,body,st,cls)=>`<section class="s-sec ${cls||''}" style="${st||''}"><div class="s-hd"><h2>${t}</h2>${r&&r[0]==='<'?r:`<span>${r||''}</span>`}</div><div class="s-bd">${body}</div></section>`;
// a search field with its clear button. Escape clears it too
const findBox=(id,hint,q,style)=>`<div class="s-find" style="${style||''}"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" aria-hidden="true"><circle cx="10.5" cy="10.5" r="6.2"/><path d="M15.2 15.2l5.3 5.3"/></svg><input class="s-inp" id="${id}" type="search" placeholder="${hint}" aria-label="${hint}" value="${attrEsc(q)}" autocomplete="off" spellcheck="false"><button type="button" class="s-clr" aria-label="Clear Search"><svg viewBox="0 0 12 12" aria-hidden="true"><path d="M2.5 2.5l7 7M9.5 2.5l-7 7" fill="none" stroke="currentColor" stroke-width="1.5"/></svg></button></div>`;
// beside Clear Filters where a page found nothing: the same word everywhere
const fsBtn=q=>`<button type="button" class="s-btn" data-fs="${attrEsc(q||'')}">Search Everything</button>`;
const findClear=i=>{ i.value=''; i.dispatchEvent(new Event('input',{bubbles:true})); i.focus(); };
document.addEventListener('click',e=>{ const b=e.target.closest('.s-clr'); if(b) findClear(b.previousElementSibling); });
// "/" puts the cursor into the page's search (R16), on a page without one into the search over everything
document.addEventListener('keydown',e=>{ if(e.key!=='/'||e.ctrlKey||e.altKey||e.metaKey||e.defaultPrevented||/^(INPUT|TEXTAREA|SELECT)$/.test(e.target.tagName||'')||document.querySelector('.modal-back.on,.hg-o,.tour,#csrTerm.on')) return;
  const f=[...document.querySelectorAll('#content .s-find input')].find(x=>x.getClientRects().length); if(f){ e.preventDefault(); f.focus(); f.select(); } else if(typeof fsOpen==='function'&&fsOpen()) e.preventDefault(); });
document.addEventListener('keydown',e=>{ if(e.key==='Escape'&&e.target.matches('.s-find input')&&e.target.value){ e.preventDefault(); findClear(e.target); } });
// the head of a page. back: the way back, always the small link above the title. h: the title, small: behind it, tabs: beside it. At the right st: how things are, find: the search, rt: what can be done, the main button last
const backLink=(t,attr)=>`<a href="#" class="s-back" ${attr}>\u2039 ${t}</a>`;
// a page by what is open on it: the ship, the item, the loadout. A way back names that, unless it is the name of the page it stands on (here). A ship is always named, "Ship" says nothing
const pageName=(k,here)=>{ const n=k==='ship'?SHIP:k==='items'?IT.sel&&IT.d&&(IT.d.by[IT.sel]||{}).n:k==='blueprints'?BP.key!=null&&(bpRow(BP.key)||[])[1]:k==='loadouts'?LO.view==='one'&&LO.cur&&LO.cur.name:'', t=(SECTIONS[k]||{}).title||''; return n&&(n!==here||k==='ship')?n:t; };
const backName=(k,here)=>esc(pageName(k,here));
document.addEventListener('click',e=>{ if(e.target.closest('.s-back')) e.preventDefault(); });
const pageHead=o=>`<div class="s-head ${o.cls||''}"><div class="s-hl">${o.back||(typeof fsBack==='function'?fsBack():'')}<div class="s-ht">${o.own||`<h1 class="s-cutoff">${o.h}${o.small?`<small>${o.small}</small>`:''}</h1>`}${o.tabs||''}</div></div><div class="rt">${o.st||''}${o.find||''}${o.rt||''}</div></div>`;
const headBox=(t,rt)=>pageHead({h:t,rt});
// a page with nothing on it: what is missing, a line, the way on
const noneBox=(t,s,bt)=>`<div class="s-plate s-none"><b>${t}</b>${s?`<span class="s-m">${s}</span>`:''}${bt?`<div class="bt">${bt}</div>`:''}</div>`;
const scaleBar=(a,b,c,st)=>`<span class="s-scale" style="${st||''}"><i class="${c||''}" style="width:${Math.max(0,Math.min(100,b?a/b*100:0)).toFixed(1)}%"></i>${c==='est'?`<s style="left:calc(${Math.min(100,b?a/b*100:0).toFixed(1)}% + 2px)"></s>`:''}</span>`;
const discHtml=(s,c)=>`<em class="s-disc ${c||''}">${s}</em>`;
const niceScale=(mx,k=4)=>{ const r=(mx||1)/k,e=10**Math.floor(Math.log10(r)),s=[1,2,2.5,5,10].map(q=>q*e).find(q=>q*k>=mx*.999&&q>=r*.999)||10*e,n=Math.max(1,Math.ceil(mx/s-1e-9)); return {s,n,max:s*n}; };
// rows: [label, value, light?, text, attributes]. o.k steps, o.h head room, o.mk marks inside the well, o.below under the labels
function colsHtml(a,o={}){
  const mx=Math.max(...a.map(x=>x[1]),0)||1,q=niceScale(mx*(o.h||1.12),o.k||4),L=[...Array(q.n+1)].map((_,i)=>i);
  return `<div class="s-cols" style="${o.st||''}"><div class="ya">${L.map(i=>`<s style="bottom:${i/q.n*100}%">${i===q.n?'':fmt(+(i*q.s).toFixed(4))}</s>`).join('')}</div><div class="pl">${L.slice(1,-1).map(i=>`<hr style="bottom:${i/q.n*100}%">`).join('')}`+
    `<div class="bs">${a.map(([n,v,on,d,at])=>`<${at?'button type="button" '+at:'div'} class="${on?'on':''}"><b>${d??fmt(v)}</b><i style="height:${(v/q.max*100).toFixed(2)}%"></i></${at?'button':'div'}>`).join('')}</div>${o.mk||''}</div>`+
    `<div class="xa">${a.map(([n,v,on])=>`<span class="${on?'on':''}">${n||'&nbsp;'}</span>`).join('')}</div>${o.below?`<div style="grid-column:2;padding:0 .6rem">${o.below}</div>`:''}</div>`; }
// hours without a needless decimal
const hrs=h=>h>=10||h===0?fmt(Math.round(h)):h>=.05?h.toFixed(1):'<0.1';

// ---- a faction's coin. p: counted part of the way to the next standing, null not counted, undefined no ring.
// o.own: the player's own entry, the unknown part has no marks then
const FAC_SHORT={'Interstellar Transport Guild':'Transport Guild','United Resource Workers':'Resource Workers','Cornerstone Developments':'Cornerstone','Academy of Science':'Science Academy','Shubin Interstellar':'Shubin','Hockrow Agency':'Hockrow','Eckhart Security':'Eckhart','Clovus Darneely':'C. Darneely','Recco Battaglia':'R. Battaglia','Wildstar Racing':'Wildstar','Citizens For Prosperity':'CFP','InterSec Defense Solutions':'InterSec','Bounty Hunters Guild':'Bounty Guild','Northrock Service Group':'Northrock','Red Wind Linehaul':'Red Wind','Ling Family Hauling':'Ling Family','Rayari Incorporated':'Rayari','Highpoint Wilderness Specialists':'Highpoint','Klescher Rehabilitation Facilities':'Klescher','United Wayfarers Club':'UWC','Unified Distribution Management':'UDM','Civilian Defense Force':'CDF','Tecia "Twitch" Pacheco':'Twitch Pacheco','Foxwell Enforcement':'Foxwell','Hurston Dynamics':'Hurston','Crusader Industries':'Crusader','Adagio Holdings':'Adagio','Wikelo Emporium':'Wikelo'};
// a faction with several rep tracks: "Eckhart Security (Security)" is the track Security of Eckhart Security
const facBase=f=>f.replace(/ \([^()]*\)$/,''), facTrack=f=>(/ \(([^()]*)\)$/.exec(f)||[])[1]||'';
const facName=f=>FAC_SHORT[facBase(f)]||facBase(f), facShort=f=>facName(f)+(facTrack(f)?` (${facTrack(f)})`:'');
const FAC_WIDE={'Foxwell Enforcement':1.36,'InterSec Defense Solutions':1.34,'Adagio Holdings':1.2,'Wikelo Emporium':1.12,'Red Wind Linehaul':1.24,'Bit Zeros':1.2,'Ling Family Hauling':1.2,'United Wayfarers Club':1.14,'Civilian Defense Force':1.08,'Hockrow Agency':1.05,'Northrock Service Group':1.05,'Hurston Dynamics':1.08,'FTL Courier':1.1};
const FAC_LUM={'Headhunters':1.75,'Foxwell Enforcement':1.25,'InterSec Defense Solutions':1.35,'Northrock Service Group':2.6,'ArcCorp':1.5,'Red Wind Linehaul':1.2,'Hockrow Agency':1.2,'United Wayfarers Club':1.15,'Unified Distribution Management':1.4,'Civilian Defense Force':1.5};
const FAC_FACE=['Recco Battaglia','Miles Eckhart','Vaughn','Ruto','Tecia "Twitch" Pacheco','Wallace Klim','Clovus Darneely'];
let coinN=0;
function coinHtml(f,p,o={}){
  const P=(a,q)=>[60+q*Math.sin(a*6.28318),60-q*Math.cos(a*6.28318)].map(v=>v.toFixed(2)), id='coin'+ ++coinN;
  let s='<circle cx="60" cy="60" r="58" fill="url(#bz)"/><circle cx="60" cy="60" r="56" fill="#0a0c0f"/>';
  if(p!==undefined&&!o.own) for(let i=0;i<40;i++){ const q=i/40,M=i%10===0; if(p!=null&&q<p+.012&&i) continue; s+=`<path d="M${P(q,M?46.5:48.5)}L${P(q,54)}" stroke="${p==null?'#3f4852':M?'#c9d3de':'#7d8792'}" stroke-width="${M?1.9:1.3}"/>`; }
  if(o.own) s+='<circle cx="60" cy="60" r="50.5" fill="none" stroke="#2a3037" stroke-width="6"/>';
  if(p>0){ const e=Math.min(p,.999), d=`M${P(0,50.5)}A50.5 50.5 0 ${e>.5?1:0} 1 ${P(e,50.5)}`; s+=`<path d="${d}" fill="none" stroke="#000" stroke-width="8.5"/><path d="${d}" fill="none" stroke="url(#arc)" stroke-width="6"/>`; }
  const R=p===undefined?53:44, dimmed=p===null?.5:1, who=facBase(f), ini=who.replace(/"[^"]*" /,'').split(' ').map(w=>w[0]).join('').slice(0,2).toUpperCase();
  s+=`<circle cx="60" cy="60" r="${R}" fill="url(#bz2)"/><circle cx="60" cy="60" r="${R-1.6}" fill="url(#ds)"/><text x="60" y="70" text-anchor="middle" font-size="28" style="font-weight:var(--w-strong)" fill="#98a2ad">${esc(ini)}</text>`;
  if(!PIC_OFF){ const u=picSrc('faction',who), miss=`onerror="this.closest('.s-coin').classList.add('ini');this.remove()"`;
    if(FAC_FACE.includes(who)) s+=`<clipPath id="${id}"><circle cx="60" cy="60" r="${R-2}"/></clipPath><image href="${u}" x="${60-R}" y="${60-R*.92}" width="${2*R}" height="${2*R}" preserveAspectRatio="xMidYMid slice" clip-path="url(#${id})" opacity="${dimmed}" ${miss}/>`;
    else { const k=R*1.34*(FAC_WIDE[who]||1); s+=`<g class="lg"><image href="${u}" x="${60-k/2}" y="${60-k/2}" width="${k}" height="${k}" style="filter:brightness(${FAC_LUM[who]||1.05})" opacity="${dimmed}" ${miss}/></g>`; } }
  return `<svg class="s-coin ${PIC_OFF?'ini':''}" viewBox="0 0 120 120" style="${o.st||''}" aria-hidden="true">${s}<circle cx="60" cy="60" r="${R-1.6}" fill="url(#dsh)"/></svg>`;
}
""".replace("__PIC_V__", sc_assets.mark(sc_show._manifest().get("packs")))
