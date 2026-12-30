"""The dashboard's other pages in the Steel look: Missions, Combat, Economy, Flight & Travel, Activity,
Stability, Your Machine, Orgs & Profile and Legacy Combat. Styling and script, on top of sc_csr_steel.py
and sc_csr_pages.py. The numbers are sc_stats' own. pics() finds the class a picture goes by for the ships
and items the pages name.

Every class starts with "p2-", every function with "p2"."""
import os
import json

import sc_assets
import sc_csr_items


def _pic_keys(kind):
    """Classes the picture packs have, empty until the packs are there."""
    try:
        return set(sc_assets.store().keys(f"{kind}-480"))
    except Exception:
        return set()


def _views(data):
    for ch in (data.get("ch") or {}).values():
        for acct in (ch.get("acct") or {}).values():
            yield acct.get("career") or {}
            yield from (acct.get("patches") or {}).values()
            yield from (acct.get("eras") or {}).values()


def _named(v):
    """(ship names, item names) one view lists."""
    kills, haul, legacy = v.get("ship_kills") or {}, v.get("haul") or {}, v.get("legacy") or {}
    ships = [r[0] for k in ("ships_top", "death_ships") for r in v.get(k) or []]
    ships += [r[0] for r in kills.get("top") or []] + [r["ship"] for r in kills.get("lost") or []]
    items = [r[0] for r in v.get("weapons_top") or []] + [r[0] for r in (v.get("gear_lost") or {}).get("top") or []]
    items += [r[0] for r in haul.get("com") or []]
    for venue in legacy.values():
        ships += [r[0] for r in (venue or {}).get("top_ram_ships") or []]
        items += [r[0] for k in ("top_weapons_ship", "top_weapons_fps") for r in (venue or {}).get(k) or []]
    both = [r[0] for r in v.get("top_items") or []]
    return ships + both, items + both


def _best(classes, have):
    """The class with a picture, else the plainest one."""
    ordered = sorted(classes, key=lambda c: (len(c), c))
    return next((c for c in ordered if c.lower() in have), ordered[0])


def _ship_words(name):
    """The words a class has to have for a name: "Aurora Mk I LN" goes by aurora and ln."""
    return {w for w in name.lower().replace("-", " ").split() if w not in ("mk", "i", "ii", "hercules")}


def _ship_classes(core, flown, wanted=()):
    """{ship name: [classes]}: every hull the size table knows, and what the account flew. A wanted name
    without one takes the classes with all of its words."""
    out = {}
    try:
        with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "sc_ship_sizes.json"), encoding="utf-8") as fh:
            sizes = list(json.load(fh))
    except (OSError, ValueError):
        sizes = []
    for cls in sizes if core.SHIPS.ok else []:
        name = (core.SHIPS.display(cls) or [None])[0]
        if name:
            out.setdefault(name, []).append(cls)
    for name, cls in flown:
        if cls:
            out.setdefault(name, []).append(cls)
    for name in wanted:
        words, second = _ship_words(name), "II" in name.split()
        near = [c for c in sizes if words and words <= set(c.split("_")) and ("mk2" in c) == second]
        if name not in out and near:
            out[name] = near
    return out


def pics(core, data):
    """{"ship": {name: class}, "item": {name: class}} for every name a page lists."""
    ships, items = set(), set()
    for v in _views(data):
        s, i = _named(v)
        ships.update(s)
        items.update(i)
    flown = [(s["n"], s["c"]) for ch in (data.get("ch") or {}).values() for a in (ch.get("acct") or {}).values()
             for s in (((a.get("csr") or {}).get("ships") or {}).get("list") or [])]
    by_ship, by_item = _ship_classes(core, flown, ships), {}
    if core.ITEMS.ok:
        for cls, name in core.ITEMS.idx.items():
            if name in items:
                by_item.setdefault(name, []).append(cls)
    have_s, have_i = _pic_keys("ship"), _pic_keys("item")
    spec = sc_csr_items.SPECS
    return {"ship": {n: _best(by_ship[n], have_s) for n in sorted(ships) if n in by_ship},
            "item": {n: _best(by_item[n], have_i) for n in sorted(items) if n in by_item},
            # the names with a page in the Catalog
            "spec": {n: c for of, know in ((by_ship, spec.ship), (by_item, spec.of)) for n in sorted(of) if n in ships or n in items for c in sorted(of[n], key=len)[:9] if know(c)}}


PAGES2_CSS = r"""
.p2-pg{padding-bottom:1.1rem;height:100vh;min-height:54rem}.p2-pg>.s-grid,.p2-pg .s-grid>.s-col{min-height:0}.p2-lead{padding:.95rem 1.3rem}
.p2-kp{display:flex;gap:1rem 0;min-width:0}.p2-kp>div{padding:0 1.35rem;border-left:1px solid var(--rule);box-shadow:inset 1px 0 0 var(--hi2);min-width:0;white-space:nowrap}
.p2-kp:not(.g)>div:first-child{padding-left:0;border:0;box-shadow:none}.p2-kp b{display:block;font-size:1.85rem;line-height:1.15}.p2-kp span{display:block;font-size:.92rem}.p2-kp i{display:block;font-style:normal;font-size:.82rem;color:var(--lb);overflow:hidden;text-overflow:ellipsis}
.p2-kp.big b{font-size:3.1rem;line-height:1.05}.p2-kp.big>div:first-child b{color:var(--accent-text)}.p2-kp.big span{font-size:1.02rem;margin-top:.2rem}.p2-kp.sm b{font-size:1.4rem}.p2-kp.sm>div{padding:0 .85rem}
.p2-kp.wide>div{flex:1 1 auto}.p2-kp.plate{background:var(--plate);box-shadow:var(--edge),var(--drop);border-radius:.42rem;padding:.65rem 1.2rem;flex:none}
.p2-kp.g{display:grid;grid-template-columns:repeat(var(--c,3),minmax(0,1fr));gap:.65rem 0}.p2-kp.g>div{padding:0 .4rem 0 .8rem}.p2-kp.g>div:nth-child(3n+1){padding-left:0;border:0;box-shadow:none}
.p2-na b{color:var(--dm)}
/* rows with a bar, their scale under them */
.p2-bars{display:grid;grid-template-columns:fit-content(var(--w,12rem)) minmax(2rem,1fr) auto;column-gap:.8rem;grid-template-rows:repeat(var(--rows),minmax(1.72rem,1fr)) 1.1rem;max-height:calc(var(--rows)*2.3rem + 1.1rem);flex:1 1 auto;min-height:0;overflow:auto;scrollbar-width:thin;scrollbar-color:var(--ln) transparent}.p2-bars.p2-tall{max-height:calc(var(--rows)*4.4rem + 1.1rem)}
.p2-bars.p{grid-template-columns:3.9rem fit-content(var(--w,12rem)) minmax(2rem,1fr) auto;max-height:calc(var(--rows)*3.4rem + 1.1rem)}
.p2-bars>*{display:grid;grid-column:1/-1;grid-template-columns:subgrid;align-items:center;border-top:1px solid var(--rule);box-shadow:inset 0 1px 0 var(--hi2);min-height:0;color:inherit}.p2-bars>*:first-child{border-top:0;box-shadow:none}
.p2-bars .s-slot{width:3.9rem;height:calc(100% - .3rem)}.p2-bars .s-coin{width:auto;height:calc(100% - .2rem);max-height:2.5rem;margin:auto}.p2-bars a:hover,.p2-bars button:hover{background:var(--hover-tint)}
.p2-out{color:var(--dm);font-size:.8em}.p2-bars button{all:unset;box-sizing:border-box;cursor:pointer;display:grid;grid-column:1/-1;grid-template-columns:subgrid;align-items:center;border-top:1px solid var(--rule);box-shadow:inset 0 1px 0 var(--hi2)}.p2-bars button:first-child{border:0;box-shadow:none}.p2-bars button:focus-visible,.p2-bars a:focus-visible{outline:2px solid var(--tx);outline-offset:-2px}
.p2-bars u{height:.68rem;border-radius:2px;text-decoration:none;display:block;position:relative;background:var(--wellbg);box-shadow:var(--well);overflow:hidden}.p2-bars u i{display:block;height:100%;background:var(--fill)}
.p2-bars u::after{content:"";position:absolute;inset:0;background:repeating-linear-gradient(90deg,transparent 0 calc(100%/var(--n) - 1px),var(--ln) calc(100%/var(--n) - 1px) calc(100%/var(--n)))}
.p2-bars .v{text-align:right;white-space:nowrap;font-variant-numeric:tabular-nums}.p2-bars .v small{color:var(--lb);font-size:.84rem}
.p2-pg .s-empty{max-height:11rem}.p2-bars>.ax{position:sticky;bottom:0;background:color-mix(in srgb,var(--panel2),var(--panel));border:0;box-shadow:none;align-items:start;height:1.1rem;font-size:.76rem;color:var(--dm)}.p2-ax{container-type:inline-size;position:relative;height:1.1rem;grid-column:2}.p2-bars.p .p2-ax{grid-column:3}
.p2-ax s{position:absolute;top:0;text-decoration:none;transform:translateX(-50%);padding-top:.25rem;line-height:1}.p2-ax s:first-child{transform:none}.p2-ax s:last-child{transform:translateX(-100%)}@container (max-width:7.5rem){.p2-ax .mid{display:none}}
/* one bar cut into its parts */
.p2-split{display:flex;height:1.05rem;gap:2px;padding:3px;border-radius:.25rem;background:var(--wellbg);box-shadow:var(--well)}.p2-split i{display:block;border-radius:1px;min-width:3px}
.p2-c0{background:var(--fill)}.p2-c1{background:var(--g2)}.p2-c2{background:var(--g3)}.p2-c3{background:var(--g4)}.p2-c4{background:var(--g5)}.p2-c5{background:var(--ln)}.p2-cr{background:var(--bad)}
.p2-pct{display:flex;justify-content:space-between;font-size:.74rem;color:var(--dm);height:1.05rem;margin:0 3px;padding-top:.32rem;line-height:1;background:repeating-linear-gradient(90deg,var(--tick) 0 1px,transparent 1px calc((100% - 1px)/10)) 0 2px/100% .2rem no-repeat}
.p2-leg{display:flex;flex-wrap:wrap;gap:.55rem 1.7rem;margin-top:.55rem}.p2-leg>div{display:grid;grid-template-columns:.7rem auto;gap:.05rem .5rem;align-items:center;font-size:.9rem;color:var(--lb)}.p2-leg i{width:.7rem;height:.7rem;border-radius:2px}
.p2-leg b{grid-column:2;font-size:1.15rem;color:var(--tx);white-space:nowrap}.p2-leg small{font-size:.84rem;color:var(--lb);font-weight:var(--w-text)}
.p2-facts{display:grid;grid-template-columns:repeat(var(--c,1),minmax(0,1fr));gap:0 1.8rem}.p2-facts>div{display:flex;justify-content:space-between;align-items:center;gap:1rem;border-top:1px solid var(--rule);box-shadow:inset 0 1px 0 var(--hi2);padding:.36rem 0;min-width:0}
.p2-facts.c1>div:first-child,.p2-facts.c2>div:nth-child(-n+2),.p2-facts.c3>div:nth-child(-n+3),.p2-facts.c4>div:nth-child(-n+4){border:0;box-shadow:none}.p2-facts span{color:var(--lb)}.p2-facts b{text-align:right;white-space:nowrap}.p2-facts.fill{flex:1;grid-auto-rows:minmax(0,1fr);max-height:calc(var(--k,8)*4rem)}
.p2-regs{display:grid;grid-template-columns:repeat(var(--n),minmax(0,1fr));gap:.9rem}.p2-reg{display:grid;grid-template-columns:minmax(0,1fr) repeat(3,auto);gap:0 1.3rem;padding:.7rem 1.1rem;align-items:end;white-space:nowrap}.p2-reg h2{font-size:1.25rem}.p2-reg b{display:block;font-size:1.4rem;line-height:1.15}.p2-reg span{font-size:.84rem}
.p2-ln{display:block;width:calc(100% - 1.4rem);margin-left:1.4rem;height:1.5rem;background:var(--wellbg);box-shadow:var(--well);border-radius:.2rem}.p2-ln path{fill:none;stroke:var(--accent);stroke-width:1.6;vector-effect:non-scaling-stroke}.p2-ln .g{stroke:var(--g3);stroke-width:1;stroke-dasharray:3 3}.p2-tb .pl{padding-left:1.4rem}
@media(max-width:900px){.p2-regs{grid-template-columns:minmax(0,1fr)}}@media(max-width:560px){.p2-reg{gap:0 .7rem;padding:.6rem .8rem}.p2-reg h2{font-size:1.1rem}.p2-reg b{font-size:1.1rem}.p2-reg span{font-size:.76rem}}
.p2-tb{font-size:.94rem;table-layout:fixed}.p2-tb td{height:var(--h,2.1rem);padding-top:0;padding-bottom:0;overflow:hidden;text-overflow:ellipsis}.p2-tb td .s-slot{width:3.3rem;height:calc(var(--h,2.1rem) - .3rem)}.p2-tb td .s-coin{width:1.75rem}.p2-tb a:hover{text-decoration:underline;text-underline-offset:.2rem}
.p2-sort{all:unset;cursor:pointer;white-space:nowrap}.p2-sort:hover,.p2-sort.on{color:var(--tx)}.p2-sort:focus-visible{outline:2px solid var(--tx);outline-offset:2px}.p2-two i.b{background:var(--g4)}
.p2-photo{position:relative;border-radius:.35rem;overflow:hidden;box-shadow:var(--slots);background:var(--slot);min-width:0}.p2-photo::after{content:"";position:absolute;inset:0;background:linear-gradient(transparent 20%,rgba(8,10,12,.65) 62%,rgba(8,10,12,.92))}
.p2-photo p{position:absolute;left:.9rem;right:.9rem;bottom:.5rem;z-index:1;display:flex;justify-content:space-between;align-items:flex-end;gap:1rem;color:#f1f5f9}.p2-photo p span{color:#dfe5eb;font-size:.88rem;white-space:nowrap}.p2-photo b{font-size:1.4rem;line-height:1.2}
.p2-ship{display:grid;grid-template-columns:minmax(0,1fr) 21rem;gap:1.6rem;align-items:center;padding:.95rem 1.3rem;background:var(--plate)}.p2-ship .im{position:relative;height:13rem;border-radius:.35rem;background:var(--tile0);box-shadow:var(--slots);cursor:pointer;all:unset;display:block;position:relative;height:13rem;border-radius:.35rem;background:var(--tile0);box-shadow:var(--slots);cursor:pointer}
.p2-ship .nm{font-size:2.6rem;line-height:1.15;font-weight:var(--w-strong)}
.p2-types{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:.7rem 1rem}.p2-types b{font-size:1.2rem;line-height:1.1}.p2-types .s-scale{height:.45rem;margin:.25rem 0}.p2-types span.s-m{font-size:.86rem}
.p2-heat{display:grid;grid-template-columns:2.4rem repeat(24,minmax(0,1fr)) 5.2rem;grid-template-rows:2rem repeat(7,minmax(1.1rem,1fr)) 1.2rem;gap:2px;flex:1;min-height:0}.p2-heat i{border-radius:1px}.p2-heat span{font-size:.82rem;color:var(--lb);align-self:center}
.p2-heat .t{align-self:end;background:var(--g3)}.p2-heat .w{display:flex;align-items:center;gap:.4rem;font-size:.82rem;color:var(--lb);padding-left:.3rem}.p2-heat .w u{height:.5rem;background:var(--g3);display:block}
.p2-inj{display:grid;grid-template-columns:minmax(0,1fr) 19rem minmax(0,1fr);gap:1.4rem;flex:1;min-height:0}.p2-inj svg{width:100%;height:100%;min-height:0;display:block;position:absolute;inset:0}.p2-inj .fg{position:relative;border-radius:.35rem;background:var(--hangar);box-shadow:var(--slots)}
.p2-inj .sd{display:grid;grid-template-rows:auto repeat(6,minmax(0,1fr))}.p2-inj .sd>div{border-top:1px solid var(--rule);box-shadow:inset 0 1px 0 var(--hi2);display:flex;flex-direction:column;justify-content:center;gap:.25rem;min-width:0}.p2-inj .sd>div:first-child{border:0;box-shadow:none;padding-bottom:.3rem}
.p2-inj .sd p{display:flex;justify-content:space-between;align-items:baseline;gap:.6rem}.p2-inj .sd p b{font-size:1.35rem}.p2-inj .sd small{font-size:.84rem;color:var(--lb)}.p2-inj .rt p{flex-direction:row-reverse}.p2-inj .rt small{text-align:right}.p2-inj .rt .s-scale i{background:var(--g2)}.p2-inj .lf .s-scale{transform:scaleX(-1)}
.p2-years{display:flex;gap:min(1.1rem,1.2%);font-size:.8rem;color:var(--dm)}.p2-years span{border-top:1px solid var(--ln);padding-top:.1rem}
.p2-chart{display:grid;grid-template-columns:auto minmax(0,1fr);grid-template-rows:minmax(0,1fr) auto;gap:0 .6rem;flex:1;min-height:0}.p2-chart .y{display:flex;flex-direction:column;justify-content:space-between;font-size:.8rem;color:var(--dm);text-align:right}.p2-chart svg{width:100%;height:100%;min-height:0;display:block;background:var(--wellbg);box-shadow:var(--well);border-radius:3px}
.p2-chart .x{grid-column:2;display:flex;justify-content:space-between;font-size:.82rem;color:var(--lb);padding-top:.3rem}
.s-warn{color:var(--warn)}.p2-pg .s-cols .bs b{white-space:nowrap}
.p2-live{display:flex;align-items:center;gap:.7rem;padding:.55rem 1.1rem;min-height:1.3rem;flex:none;white-space:nowrap;font-size:.92rem}.p2-live>i{width:.7rem;height:.7rem;border-radius:50%;background:var(--ok);box-shadow:0 0 0 2px var(--cut);flex:none}.p2-live>i.off{background:var(--g4)}.p2-live .ch{margin-left:auto;display:flex;gap:1.4rem;color:var(--lb)}.p2-live>.s-m{overflow:hidden;text-overflow:ellipsis}
.p2-cz{grid-template-columns:2.2rem minmax(0,1fr);gap:.5rem;padding:.28rem 0;width:100%}.p2-cz>b{font-size:1.15rem;text-align:right;padding-right:.3rem}.p2-cz small{display:block;font-size:.84rem;color:var(--lb)}
.p2-thin .s-cols .bs,.p2-thin .s-cols .xa{gap:1px}.p2-thin .s-cols .xa>span{overflow:visible;text-align:left}
.p2-chk{display:flex;gap:.8rem;border-top:1px solid var(--rule);box-shadow:inset 0 1px 0 var(--hi2);padding:.5rem 0}.p2-chk:first-child{border:0;box-shadow:none}.p2-chk svg{width:1.1rem;height:1.1rem;flex:none;margin-top:.1rem}
.p2-lv{display:flex;gap:2px;width:4.7rem;padding:2px;background:var(--wellbg);box-shadow:var(--well);border-radius:2px;box-sizing:border-box}.p2-lv i{flex:1;height:.42rem;background:var(--ln)}.p2-lv i.o{background:var(--fill)}
.p2-orgs{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(21rem,100%),1fr));gap:.8rem;max-height:19rem;overflow:auto;padding:2px}.p2-org{display:grid;grid-template-columns:6rem minmax(0,1fr);gap:.6rem 1.1rem;align-items:center;align-content:start;padding:.9rem 1.1rem}.p2-org .s-slot{width:6rem;height:6rem;display:grid;place-items:center;color:var(--lb);font-size:1.4rem}.p2-org .s-slot img{max-width:86%;max-height:86%}.p2-org .nm{display:block;font-size:1.3rem}.p2-org .nm a:hover{text-decoration:underline;text-underline-offset:.2rem}
.p2-org .ft{grid-column:1/-1}.p2-org .ft p{font-size:.86rem;line-height:1.35;margin-top:.4rem;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical;overflow:hidden}
@media(max-width:900px){.p2-pg{height:auto}.p2-pg .p2-bars,.p2-pg .s-scroll{max-height:none}.p2-pg .s-cols{min-height:12rem}.p2-pg>.s-plate{grid-template-columns:minmax(0,1fr)!important}.p2-pg .s-grid{height:auto!important}.p2-pg .s-head .s-seg{overflow-x:auto;max-width:100%}.p2-pg .s-grid{grid-template-columns:minmax(0,1fr)!important}.p2-kp{flex-wrap:wrap}.p2-ship,.p2-inj{grid-template-columns:minmax(0,1fr)}.p2-inj .fg{height:24rem}.p2-facts{--c:1!important}}
@media(max-width:700px){.p2-tb{min-width:var(--tw)}.p2-pg .s-bd:has(>.p2-tb),.p2-pg .s-scroll:has(>.p2-tb){overflow:auto!important}.p2-tb:has(.p2-two){min-width:calc(var(--tw) - 9.5rem)}.p2-tb:has(.p2-two) :is(col,th,td):nth-child(3){display:none}.p2-live{flex-wrap:wrap;white-space:normal}.p2-live .ch{margin:0;flex-wrap:wrap;gap:.1rem 1.1rem}}
"""

PAGES2_JS = r"""
// the still figure on Injuries, from the game model: tools/build_body_outline.py
const BODY_FIG={W:109,H:240,t:'M40.8 32.5L43.2 33.5L44.2 33L46.8 36L53.2 39.5L56.8 39.5L63.2 36L65.8 33L66.8 33.5L68.8 32.5L71.2 34.5L71.8 34L73.2 34.5L75.5 37.8L75.5 39.8L80.5 42.8L79 45.2L78.5 47.8L79 48.8L78 49.2L79 50.2L77.5 51.8L78 52.2L77.5 53.8L79.5 58.2L78.5 64.8L77 67.2L77 70.2L78.5 72.8L79 76.8L77 82.8L77.5 93.8L75.5 96.2L75.5 97.2L76.5 98.2L76.8 100.5L78.8 100L80.5 101.8L80.5 106.8L82 107.2L82 109.8L80.2 111.5L78.2 110L77.2 111L76.8 110L76.2 112.5L75.2 110.5L73.8 112L74.2 110.5L72.2 112L71.8 110.5L69.2 114.5L68.5 114.2L68.2 112L66 116.2L64 116.8L62.5 117.2L62.5 120.8L61.5 120.8L61.2 123.5L58.8 124L58.2 125.5L56.5 125.8L56.8 126.5L53.8 125.5L51.8 126L52 125.2L51.2 124.5L48.5 123.8L48.5 121.8L47.5 120.2L47.5 117.2L44.2 116.5L41.8 112L40.8 114.5L38.2 111L37.8 112L35.8 110.5L36.8 112.5L34.8 110.5L34 110.8L33.8 112L33.2 109.5L32.8 111L31.8 110L29.8 111.5L27.5 110.2L27.5 107.8L29.5 106.8L29.5 101.8L31.2 100L33.2 100.5L33.5 98.2L34.5 96.8L32.5 93.8L33 83.2L31 77.2L31.5 72.8L33 70.2L33 67.8L30.5 61.2L30.5 57.8L32.5 53.2L32 50.8L31 50.2L32 49.8L31 48.8L31.5 47.8L31 45.2L29.5 42.8L34.5 39.8L34.5 37.8L36.8 34.5L37.8 34L38.8 34.5Z',h:'M51.8 3.5L58.2 3.5L62.2 5.5L66 9.2L67 11.2L68 15.8L67.5 16.8L69 20.2L68 29.8L63.2 36L57.2 39L53.2 39.5L46.8 36L43.5 32.2L43 30.8L42 30.2L41.5 24.2L40.5 22.8L41 19.8L42.5 16.8L42 15.2L43 11.2L44 9.2L47.8 5.5Z',la:'M83.8 37.5L85.5 38.8L86 40.8L87.2 41.5L91.8 39L93 41.2L95 42.8L94.5 43.8L97.5 48.2L97 51.2L98 52.8L99 57.2L98 56.2L97.5 53.8L94.8 51.5L95.5 54.8L94.5 55.2L95 59.2L92.5 60.2L92 62.8L93 64.2L94.5 70.8L96.5 71.2L93.5 74.2L93 77.2L94.5 80.2L98 82.8L100.5 89.2L103 92.2L102.5 98.8L101.5 101.8L104 116.2L103.5 119.8L105 121.2L104.5 124.2L105.5 125.2L105.5 126.8L106.5 127.2L105.5 130.8L106 134.8L104.2 140.5L102.8 143L101.8 143L100.8 141.5L99 140.8L98 138.8L98.5 137.2L98 133.8L98.5 133.2L96.2 129L95.5 129.2L93.8 133.5L92.2 133.5L91.5 132.8L91.5 129.2L92.5 125.8L95.5 119.8L94 118.8L90.5 105.2L88 100.8L85.5 93.8L86 91.2L85.5 84.2L83.2 80L81.8 80L80.2 78.5L79.8 79.5L79 79.2L79 78.2L80 78.2L78.5 75.2L79 74.8L78 71.2L77 70.2L77 67.2L78.5 64.8L79.5 60.2L79.5 58.2L77.5 53.8L78 52.2L77.5 51.8L79 50.2L78 49.2L79 48.8L78.5 48.2L79 45.2L81 42.8L81 40.8L83 39.8L83 38.2Z',ra:'M25.2 37.5L26.2 37.5L27 39.8L29 40.8L29 42.8L31 45.2L31.5 47.8L31 48.8L32 49.2L31 50.2L32 50.8L32.5 53.2L30.5 57.8L30.5 61.2L33 67.8L33 70.2L31 74.2L30.5 76.8L31 79.2L30.2 79.5L30.5 78.2L29.8 78L28.2 80L26.8 80L24.5 83.8L24 95.2L22 100.8L19 106.2L16 118.2L14.5 119.2L17.5 126.2L18.5 132.8L17.8 133.5L16.2 133.5L13.8 128.5L11.5 132.8L12 133.8L11.5 134.2L11.5 139.8L10.2 141.5L7.2 143L4.5 138.2L4 134.8L4.5 131.2L3 127.2L3.2 126.5L4 126.8L5 124.8L5.5 123.2L5 121.2L6.5 119.8L6 115.2L7.5 108.2L7.5 104.2L8.5 101.2L7.5 99.8L7 92.2L8.5 90.8L9.5 87.8L10.5 87.2L10.5 85.2L11.5 83.2L14.5 81.2L17 76.8L16 75.8L16 73.8L13.5 71.2L15.5 70.8L17.5 63.8L17.5 60.2L15 59.8L15.5 57.8L15.5 55.2L14.5 54.8L15 52.2L13.8 52L12.2 53.5L13 50.8L12 50.2L12 49.2L15.5 43.8L15 42.2L16.2 42L18.2 39L22.8 41.5L24 40.8Z',ll:'M76.8 110L77.2 111L78.2 110L80.2 111.5L81.8 110L82.5 110.8L83 119.2L83.8 119L85 121.2L85.5 140.8L84 143.8L86.5 145.8L86.5 149.2L85 155.8L84 157.2L84 162.2L82.8 162L82.5 163.2L81 163.8L81 168.2L81.5 170.2L83.8 170L85 172.2L88.5 185.2L89 196.2L87.5 200.8L88 203.2L87.5 208.8L88 209.2L87 211.2L86.5 217.2L87.5 219.2L87 221.8L88 222.8L88.5 227.2L90 231.2L91.5 231.8L91.5 233.8L90.2 236L84.8 237L75.2 237L74.5 234.2L74 232.8L75 232.2L74.5 230.2L75.5 228.8L74 219.8L74.5 217.8L72.5 213.2L72 205.8L69 198.8L67 189.8L68 181.8L67 174.2L67.5 172.2L68.5 171.8L67 167.8L67 165.2L65.2 163.5L63.8 164L63 162.2L63.5 157.2L62 151.8L59 145.8L58 138.8L57 136.2L58.5 133.8L58.5 131.2L56.5 125.8L58.2 125.5L58.8 124L61.5 123.2L61.5 120.8L62.5 120.8L62.5 117.2L65.8 116.5L68.2 112L68.5 114.2L69.2 114.5L71.8 110.5L72.2 112L73.8 110.5L74.8 111L75.2 110.5L76.2 112.5Z',rl:'M33.2 109.5L33.8 112L34.2 110.5L36.8 112.5L35.5 110.8L36.2 110.5L37.8 112L38.2 111L40.8 114.5L41.8 112L44.2 116.5L47.5 117.2L47.5 120.2L48.5 121.8L48.5 123.8L51.2 124.5L52 125.2L51.8 126L54 125.8L52.5 127.2L51 133.2L53 135.8L50.5 147.2L47 154.2L46.5 163.8L44.8 163.5L43.8 164.5L43 164.2L43 167.2L41.5 171.2L42.5 172.2L42.5 178.8L42 179.2L42.5 192.8L39.5 202.8L38 205.2L37.5 212.2L35.5 217.8L35.5 221.8L34.5 224.2L35 225.8L34.5 228.8L35.5 230.8L35 232.2L36 232.8L36 233.8L34.8 237L22.2 236.5L19.8 236L18.5 234.2L18.5 231.8L20 231.2L20 229.8L21.5 226.8L23 217.8L23 212.2L22 209.2L22.5 200.8L21 196.8L21 187.2L24.5 173.2L26.2 170L28.5 170.2L29 167.2L29 163.8L27.8 163.5L27.2 162L26.2 162.5L25.5 161.2L26 157.8L23 147.8L23.5 145.2L26 143.8L25.5 141.2L24.5 141.2L25 120.8L27 118.8L27.5 110.8L28.8 110.5L29.8 111.5L31.8 110L32.8 111Z',hi:'M51.8 4L54.8 4.5L55.2 6.5L58.5 6.8L59 19.2L48.8 19.5L47 15.2L45.2 12L45.5 13.8L43.5 14.2L45.5 8.8L51.2 9L52 8.2L51.2 7.5L49.8 7L48.2 8L47.5 6.2L49.8 5L50.8 5.5L50.5 4.8ZM40.8 34L46.5 42.2L45.8 44L43.2 40.5L42.8 41.5L41.8 41L44 43.8L40.2 46L36.2 41.5L38.5 45.8L40.8 48L42.2 48L47.8 45L49.8 46L51 45.8L50.8 44.5L53.2 45.5L53.2 44.5L51.5 44.2L51 43.2L51.8 42.5L55.8 44L56.8 47.5L49.5 47.8L51.8 52.5L55.8 51.5L57.8 52.5L60.5 47.2L62.2 45.5L64.2 46L63 47.8L63.5 49.8L61.5 51.8L61.5 54.2L64.2 56L65.5 58.2L64.8 60L63 60.2L64.2 58L64.2 57L62 57.8L62.5 60.2L61.8 61L52.8 62L40.2 58.5L40.2 55L38.2 55.5L35.2 54.5L34.8 55.5L38.8 56L39 58.2L36.8 58.5L35.8 60L34.5 59.2L36 58.8L32.8 57L32 59.2L32 53.8L30.2 53L28.5 53.8L31.5 46.8L28.8 48L28.5 44.2L32.2 41L35.8 41.5L36.5 40.8L35.2 41L34.5 39.2L37 38.2L36 38.2L36 36.8L37.2 36L40.2 38.5L38.5 36.2L39.2 35L42.8 40.5L39.5 34.8ZM25.8 37.5L27.5 40.8L26 42.8L25.5 46.8L23.8 47.5L24 48.8L22.5 49.8L23.5 51.2L19.2 54L16.5 51.2L16.5 49.8L17.8 48.5L18 49.2L18 52.2L20 51.2L19 49.8L20 48.8L18 47.8L20.8 44L21.5 44.8L22 42.8L21 42.8L22.2 41.5L25 41.2ZM26.2 58L28.5 58.8L28.5 61.2L25 68.8L23 70.8L24 73.2L23.2 73.5L22.5 71.2L21.2 70.5L22 72.8L21 74.2L22 75.2L20.2 75L21 72.8L19.8 72.5L20 71.8L19.5 70.8L20.5 68.8L19.2 69.5L19 68.8L22.5 67.8L19.2 67.5L18 69.2L18 67.8L19.5 66.8L19.2 65L22.5 65.2L21.5 62.8L20 61.8L20.8 62L22.2 60ZM17.8 76L22 77.8L20.5 81.2L19.2 81L17 85.2L16.2 85L14.8 84.5L12.2 85.5L12 83.8L12.8 82L16 80.8ZM90.2 80.5L91.2 81.5L92.2 80.5L94 81.8L93.5 86.2L91 87.8L90 88.2L89 85.2L91 82.2L89.5 82.2ZM34.2 101L38.8 103.5L41 107.8L38.8 107L38 109.2L38.5 114.2L41 117.8L39.8 118L37.5 120.8L36 126.2L34 126.8L33.5 127.8L34.5 128.2L33.8 129L31 125.8L30 130.8L29.5 118.2L32.5 118.8L33.2 114L35 116.8L34.8 110.5L37.8 114L38.5 113.8L35 110.2L36.5 109.8L34.5 107.2L36 103.8ZM9.2 117L10.2 118L13 118.2L12.8 120L10 120.8L13.8 122L13.5 123.2L14.8 123L15.5 124.8L12.2 124.5L10.2 122L10.5 126.8L9.5 127.2L9 129.8L10.2 128.5L10.5 129.8L9.8 131L9 130.2L8.2 129.5L7.2 130.5L8 128.8L6 127.2L6.8 126.5L8.2 127L8 125.8L10 124.2L6.2 124.5L8.5 123.8L5.5 121.8L6.2 120L6.8 121.5L7.2 120.5L9 120.2L7.5 119.2Z',lo:'M62.8 6L66 9.2L68 15.8L66.5 17.8L67 18.2L66.2 18L65.5 19.2L66.8 21L69 20.2L68 29.8L66 32.2L67.5 35.8L63 42.2L62 44.2L62.5 45.2L60 45.8L60.5 47.8L57.8 52L56.5 51.8L56.5 49.2L58 47.2L57.5 45.8L58.8 44.5L59.8 45L62 42.8L62 40.8L64 39.8L63 39.8L63.8 38.5L64.5 38.8L65.5 33.8L63.5 35.8L62.8 38.5L61.2 37.5L58.5 38.2L58.8 42L55.8 42.5L57 39.8L54.2 39.5L54.2 37.5L52 38.2L53.2 38.5L53.2 39.5L50.8 38L50 39.2L49 41.2L51.5 43.8L48.5 41.8L49 40.8L44 32.8L45.8 32.5L46.8 35L49.8 36L51.8 38L53.2 36L55.8 36L57.5 33.8L56.8 33.5L55.8 35.5L54.2 35.5L53.8 34.5L56.5 34.2L55.5 33.8L55.8 33L53.5 33.8L53.5 30.2L54.2 29.5L55.8 30L56.5 28.8L56.5 22.2L57.2 21.5L57 26.8L58 26.2L58 21.2L55.8 20.5L49.2 21L47.5 19.8L58.8 19.5L58.5 13.2L62 13.2L59 9.2L64.2 9.5L64.2 8.5L62 8.8ZM43.8 18.5L45.2 18.5L46.5 19.8L44.5 19.8L44.5 22.2L45.8 22.5L46.5 24.8L48.8 25.5L50 27.2L50 30.8L48.5 31.2L52 33.8L51.8 37L50.5 35.2L51 34.2L46.5 30.2L46.2 28L48.8 30L49.5 29.8L48 28.2L49 28.2L47.2 25.5L47.2 28.5L45.8 26.5L46 27.8L45 27.2L45.2 25.5L44.2 25L42.8 26.5L42.8 25.5L42 26.8L43.5 27.8L45 31.2L44.8 32L43.8 31L43.5 32.2L41.5 27.2L42 20.8L41 20.8L41.8 20L43.2 20.5ZM27.2 41L29 42.2L28.5 46.2L26 46.8L25.5 52.8L22.8 53.5L19.5 57.2L18 60.2L19 63.8L18.2 63.5L17.8 64.5L18 63.2L17.5 60.2L16 59.8L17.5 59.2L19.5 53.8L25 50.2L23 49.2L25.5 47.8L26 44.8L27 45.2L26.5 41.8ZM90.8 44.5L92 46.8L91.5 47.8L95 50.2L94 50.8L95.5 54.8L94 56.2L94 59.8L92.5 60.2L92 62.8L94.5 70.8L96.5 71.2L93.5 74.2L93 76.8L95 81.2L91.8 76L91.2 77L89.2 77L86.8 79L84.8 79L84 80.2L85.8 80.5L87.5 83.2L87 87.2L86 87.2L87 88.2L86.2 89.5L85.5 88.2L86 85.8L84 80.8L80.5 78.8L81.2 77.5L83 78.2L81.2 76.5L79.5 77.8L83.8 74.5L84.5 74.8L83.8 77L84.2 78L85.8 75.5L86.2 76.5L87.5 75.8L87.8 71L88.5 71.2L88 72.8L89.5 73.8L88.5 74.8L90.5 74.2L89 72.8L91 72.8L91 71.2L90.2 72L90 70.8L91 70.2L90.8 69L92 69.8L91 68.2L92 66.8L90.2 67.5L91 65.2L89.2 65L90 66.8L89.2 66L88.8 67L87.8 65L87 67.2L86 67.2L87 64.8L86.2 64L85.8 65.5L84.5 63.8L84.8 63L86 63.2L85 62.2L86 59.8L84.5 58.8L85.5 57.2L84.2 56.5L82 58.2L81.5 55.2L82.2 54.5L83.5 55.2L83.5 53.8L82 52.2L83.8 52L84.8 53L87.2 51.5L90.8 54L89.5 51.2L91 49.2L90 49.2L90.5 45.8L89.5 45.8ZM87.2 53.5L84.2 54L84 54.8L84.8 56L88.2 56.5L89 55.8L89 60.2L87.5 60.8L87.5 62.2L88.2 63L90 61.8L89 61.8L90.5 59.2L89.5 58.8L90.2 57.5L91.2 59L92 58.8L92 57.8L90.5 57.2L91.5 55.8L88.2 54L87.8 54.5ZM76.8 53.5L78 54.2L78.8 56.5L80.8 56L81.5 57.2L79.5 58.8L78.5 64.8L77 67.2L80 74.8L78.5 74.8L79 76.8L76.5 84.8L77.5 90.2L77.5 93.8L75.5 96.2L76.5 98.8L76.5 100.8L75.5 101.2L76.5 102.8L74.5 104.2L75.5 101.8L74.5 101.8L74.2 100L70.5 103.8L68.2 109.5L65.8 109L61.5 110.2L61.5 113.2L62.5 114.8L61.8 115.5L61.8 114.5L60.8 116L60.8 114L58 118.2L60.2 116.5L61.2 118L62.5 117.2L62 122.8L58.5 125.8L59.2 127.5L57.8 128L56.2 126L54.2 125.5L52 128.8L51 133.2L53 135.8L51 145.2L47 154.2L47 160.8L46.2 159L45.5 163.2L43 164.2L43 167.2L41.5 171.2L42.5 172.2L42.5 192.8L38 205.2L37.5 212.2L35.5 217.8L35.5 220.8L34.5 221.2L35 226.8L34 228.8L35.5 230.8L35 236.8L25.2 237L19.8 236L18.5 234.2L19.8 233.5L20.2 235.5L24.8 235.5L27.2 236.5L29 235.8L29 234.2L30.8 232L31.8 232.5L32.5 231.8L32.5 228.2L31 227.2L31.2 226.5L26 226.8L26.2 226L30.2 226.5L31.5 225.2L30.8 222.5L25.8 222L22.8 225.5L22.8 223.5L21.5 225.8L22.8 222L23.8 223L25.2 221.5L30.8 222L31.5 221.2L29.5 220.8L31.5 220.2L31 218.8L32 213.8L31.5 211.8L30 210.8L30 204.2L32 203.8L32.8 199.5L33.5 201.2L35 192.8L39 189.8L34 192.8L34.5 183.8L33.5 182.8L34.2 182L35 182.8L35.5 179.8L32.8 180L32.5 177.2L33.2 176L35.5 175.8L32.8 176L32.8 175L31.2 176L31 175.2L30 171.8L32.8 170.5L34.2 172.5L35 170.8L33.8 171.5L33.5 169.2L35.5 169.2L35.5 167.2L39 164.8L38.5 163.2L40.5 161.8L36.2 161.5L36.2 160L33.5 160.2L34.2 159L38.8 159.5L39 157.8L36.5 157.2L38.8 154L41.5 153.8L41.8 149.5L38.5 153.2L39 142.2L44.5 130.2L44.5 125.2L47 128.8L47 125.8L45 123.2L46 119.8L47.2 118L47.8 120.5L48.2 120L50.8 122.5L53.8 123.5L54 120.8L56.5 120.2L52.2 119.5L51 121.2L52 121.8L51.2 122L50 120.8L50.5 119.8L53.2 118L56.8 118L61 110.2L61 109.2L59.8 110L60 108.8L59 108.2L60 103.8L55.5 102.2L56.2 101.5L60.2 103L59.2 100.5L51.8 100L49.8 101.5L49.5 100.2L50.2 99.5L60.2 99.5L60.5 98.8L58.5 97.8L61.2 96.5L61 98.8L62.2 99L65 89.2L62.2 91L62 89.2L66.5 86.8L66.5 85.2L64.2 84.5L63.2 88L61.5 85.8L62 83.8L61.2 83L58.5 84.2L59.2 83L61 82.8L59 81.2L60.8 78.5L61.5 78.8L61 80.8L63 81.2L62.8 83L65 81.2L64.8 80.5L63.5 80.8L65 77.8L62.2 79L61.5 77.8L63.5 73.8L59.8 75L59.2 73L57.2 73L56.5 75.2L58 74.8L57.8 77L52.2 76L52.5 69.8L50.5 67.8L53 67.2L50.5 65.2L59.2 65L58.5 66.2L62.2 68L64 66.8L63.8 65L65.8 65L64.5 66.2L65.8 67.5L67 63.8L66.2 64L65.2 62.5L62.2 65.5L60 66.2L61.5 63.2L63.5 61.8L60.5 61.2L62.8 60.5L64.2 61.5L65.8 59.5L68.8 58.5L69.8 56L71 56.2L70 56.8L71 57.8L70.8 60L71.8 60L72.2 58.5L74.2 60L75 59.2L74 58.2L77.5 56.8L74.8 57L75.8 55.5L71 55.8L74.8 54.5L75.8 55ZM30.8 56L31 62.8L35 68.2L32 71.2L31 75.8L33.5 80.2L34 84.2L35.5 86.8L33 84.2L30.8 76.5L30.8 79L29.8 78L28.2 80L26 80.8L24 85.2L24 95.2L19 106.2L16 118.2L14.5 119.2L16 122.8L15.2 123.5L15 122.2L13.5 119.2L14 117.8L13 117.2L13.5 114.2L12 116.8L14.5 103.8L15.2 102L16 103.2L17 101.2L15.5 101.8L17.5 100.2L18.5 93.2L18 89.8L20 88.8L20.5 86.8L19.5 83.2L20 81.8L20.8 84L21.5 82.2L24.5 80.2L25 79.2L23 78.8L25 77.8L25.5 75.2L28 75.8L27.5 75.2L29.5 71.2L28.5 67.8L30.5 68.2L29.5 65.2L30.5 61.2L30 58.8L28.5 58.2ZM95.8 81.5L99 84.2L99.5 87.2L103 92.8L102.5 98.8L101.5 97.2L101.5 101.8L103.5 112.8L103 115.8L104 116.2L103.5 121.2L104.5 121.8L104.5 124.2L106.5 128.2L105.5 129.2L106 134.8L105.5 137.2L104.5 137.8L105 139.2L102.8 143L101.5 142.8L102.5 142.2L102 141.2L104.5 137.2L103.2 138L103.5 136.2L102.5 135.8L104 135.2L104.5 133.2L103.8 132L102.2 132L102 135.8L100.8 137L101.5 132.2L100 131.8L101.2 130L102 131.2L101.5 128.8L99 127.2L100.5 126.2L99.5 123.8L101.5 121.8L101 117.2L102.5 116.8L101.2 116.5L99.8 118L100.2 115L99 115.2L99.2 116.5L97.8 117L97 116.2L99 114.8L98 105.8L95.5 106.8L96.5 106.2L97.5 103.2L95.2 102.5L95.5 104.2L94.5 104.2L94.5 102.2L96.5 100.8L97 98.2L95 98.2L93.5 93.2L94.8 91.5L95.8 93.5L98.5 92.2L97.5 91.8L97.5 90.2L98.5 89.8L97.5 87.8L96.2 89L93.5 86.2L94.2 85L96.5 84.2ZM42.2 87L43.8 87L45 88.8L43 89.2L43.5 91.2L44.5 91.2L43.5 99.8L45 108.2L43.8 109L42 109.2L44 108.2L42 97.2L43 95.2L42 89.2L43 88.2ZM88.2 91L89.5 92.8L90 96.8L88.8 96.5L87.5 97.8L89 99.2L92 107.2L94.5 116.8L95.5 117.8L95 118.2L96 118.8L95.2 119.5L94 118.8L90.5 105.2L85.5 93.8L85.5 91.8L86.8 93ZM77.8 100.5L79.5 104.8L79.5 108.2L77 111.8L77 118.2L79.5 131.2L80 115.2L81.5 109.2L81.5 115.2L82.2 113.5L83 114.8L82.5 123.2L84 123.2L83.8 119L85 121.2L85.5 140.8L84 141.2L84 143.8L86.5 145.8L86.5 148.8L85 155.8L83.5 156.2L84 158.2L83 160.8L83.8 160.5L84 161.8L81 163.8L81 168.2L82 170.8L81.5 174.8L82.2 174L83 177.8L84 177.2L84 170.2L88.5 185.2L89 196.2L87.5 200.8L88 206.8L87 208.8L87.5 210.8L86.5 217.2L89 227.8L88 228.2L89.5 228.8L90.5 233.2L91.5 232.8L90.2 236L84.8 237L75.2 237L75.8 234.5L76.2 236.5L79.8 236L82.8 236.5L83.5 235.8L83.8 234L80.5 233.8L82.2 232L84.8 231.5L84.5 229.8L86 229.2L86 227.8L84.5 226.2L85.5 225.8L84 223.8L84.2 222L79.2 222.5L77 224.2L77.5 225.2L76 226.8L76.5 228.2L75 227.2L75 225.2L75.8 226L78.8 222L82.8 222L85 220.8L84.5 217.2L83.8 217L83.2 218.5L82.5 217.8L83 213.2L81.8 214.5L79 214.2L81.5 213.8L81 209.2L82.2 209.5L83 208.2L82.2 208.5L82 207.2L80.5 206.8L81.5 203.8L80.5 178.8L77.8 179.5L77.2 178L73.8 176.5L74.5 179.2L72.8 179.5L73 176.8L71.2 177L70 173.8L70 171.2L71.5 170.8L71 167.2L71.8 169L74.2 169L76 167.2L76.2 165L77.2 167L78 166.2L78 163.8L79 163.2L77 161.2L77.2 160.5L71 159.8L73.2 159.5L73.5 157.8L74.5 157.2L74 155.8L75.5 151.8L75 146.8L77 143.2L77.5 140.2L77.5 128.8L74.5 116.8L75.5 109.8L76.5 108.8L76 104.2L77.2 103.5L78 106.8L79 106.2L77.5 102.8ZM12.8 126L15 126.8L14 128.2L16 131.2L15.2 131.5L13.5 128.8L11.5 132.8L11.2 140L10.8 141L10 140.2L9.5 136.2L10.5 135.2L10.5 131.2L11.5 129.2L10.5 129.2L12 127.8L10.8 127.5L9.8 128.5L9.5 127.8ZM59.8 141.5L61.2 144.5L64.8 142L66 143.8L63 146.2L64.5 152.2L64.2 153L63.2 152L63 153.2L65.5 157.8L65.5 159.8L67.2 162L68.5 161.8L68 164.8L70.5 167.8L69.8 169L69 167.8L68 167.2L68.8 172L67 167.8L68 165.8L67.2 166.5L67 165.2L64.5 163.2L63.8 160.5L63 162.2L63 154.8L60 148.8L58.5 143.2ZM30.8 147.5L29.5 151.8L29.8 153L31 151.2L30.5 156.8L30 158.2L28 159.2L28 162.2L29.8 160L30.5 160.2L30 161.8L31.5 161.8L30.2 163.5L28.2 163.5L25.5 161.2L25.5 158.8L26.8 160.5L26.5 157.8L29 157.8L29.2 154L28.5 156.8L27 156.8L28.5 154.8L29 150.8ZM40.2 172L37.5 178.8L37.8 180L39 179.8L39 183.2L39.2 184.5L40 183.8L41.5 174.2L41.5 172.2ZM67.8 172L70.5 184.8L70.2 185.5L69.5 184.8L69.5 187.8L74 203.2L72.2 209L72 205.8L69.5 200.2L71 198.2L69.5 190.2L68.5 188.2L69.2 199L67 189.8L68 181.8L67 176.2L67 174.8L68 174.2ZM23.2 206L24.2 210.5L25.5 210.2L25.2 209L27.5 208.8L25.2 214.5L23 217.2L23 209.2L22 209.2L22 207.2ZM78.2 207.5L78 209.2L76.5 210.2L77 213.2L75 216.8L75.8 218L76.5 217.8L76 222.8L74.8 222.5L74.5 221.8L75.2 222L72.5 213.2L72.5 209.8L73.8 211.5L74.8 211.5Z'};
// ==== the other pages ====
const p2TabOf=(()=>{ try{ return JSON.parse(localStorage.getItem('csr_page_tabs'))||{}; }catch(e){ return {}; } })();
function p2SetTab(sec,k){ p2TabOf[sec]=k; try{ localStorage.setItem('csr_page_tabs',JSON.stringify(p2TabOf)); }catch(e){} }
// a page: its name, its tabs [[key, label, body function]] or one body, the period at the right
function p2Page(sec,title,tabs,o={}){
  const many=Array.isArray(tabs), at=many?tabs.find(t=>t[0]===p2TabOf[sec])||tabs[0]:null, body=many?at[2]():tabs;
  const seg=many?`<div class="s-seg" role="tablist" aria-label="${title}">${tabs.map(t=>`<button type="button" role="tab" data-p2tab="${t[0]}" aria-selected="${t===at}" class="${t===at?'on':''}">${t[1]}</button>`).join('')}</div>`:'';
  $('#content').innerHTML=`<div class="s-page p2-pg ${o.cls||''}">${pageHead({h:title,tabs:seg,rt:(o.rt||'')+(o.noScope||!(A().order||[]).length?'':scopeSeg())})}${body}</div>`;
  if(o.done) o.done(at&&at[0]);
}
document.addEventListener('click',e=>{ const b=e.target.closest('[data-p2tab]'); if(b&&p2TabOf[section]!==b.dataset.p2tab){ p2SetTab(section,b.dataset.p2tab); if(section==='combat') oldScope(b.dataset.p2tab==='legacy'); redraw(); scrollTo(0,0); const n=$(`[data-p2tab="${b.dataset.p2tab}"]`); if(n) n.focus({preventScroll:true}); } });
const p2Dur=x=>loadSecs(x).replace(/(\d)([hms])\b/g,'$1 $2').replace(/ 0(\d)/g,' $1');
const p2Num=x=>typeof x==='number'?fmt(x):x;
const p2Sess=n=>plural(n,'Session');
const p2Hours=h=>`${hrs(h)} h`;
const p2Empty=(t,st)=>`<div class="s-empty" style="${st||''}">${t}</div>`;
const p2Tlm='Since Nov 2026';
const p2TlmOff=t=>`<div class="s-empty" style="gap:1.2rem">${t}<button type="button" class="s-btn" data-p2set="telemetry">Telemetry Settings</button></div>`;
document.addEventListener('click',e=>{ const b=e.target.closest('[data-p2set]'); if(b) setOpen(b.dataset.p2set); });
// big or small numbers side by side: [value, label, small line, tooltip]. A value of null reads N/A
const p2Kp=(a,c,st)=>`<div class="p2-kp ${c||''}" style="${st||''}">${a.filter(Boolean).map(([v,l,s,t])=>`<div class="${v==null?'p2-na':''}" ${t?`title="${attrEsc(t)}"`:''}><b>${v==null?'N/A':p2Num(v)}</b><span>${l}</span>${s?`<i>${s}</i>`:''}</div>`).join('')}</div>`;
const p2Facts=(a,c=1,cls)=>`<div class="p2-facts c${c} ${cls||''}" style="--c:${c};--k:${Math.ceil(a.filter(Boolean).length/c)}">${a.filter(Boolean).map(([k,v])=>`<div><span>${k}</span><b>${p2Num(v)}</b></div>`).join('')}</div>`;
// parts: [name, value, text, color class]
function p2Split(a){
  a=a.filter(x=>x[1]>0); const s=a.reduce((x,y)=>x+y[1],0); if(!s) return p2Empty('Nothing Here in This Period');
  const col=a.map((x,i)=>x[3]||'p2-c'+Math.min(5,i)), pc=v=>{ const p=100*v/s; return p<1?'<1':Math.round(p); };
  return `<div class="p2-split" role="img" aria-label="${attrEsc(a.map(x=>x[0]+' '+pc(x[1])+' %').join(', '))}">${a.map((x,i)=>`<i class="${col[i]}" style="flex:${x[1]} 1 0" title="${attrEsc(x[0])}"></i>`).join('')}</div><div class="p2-pct"><span>0</span><span>50</span><span>100 %</span></div><div class="p2-leg">${a.map((x,i)=>`<div><i class="${col[i]}"></i>${x[0]}<b>${x[2]??fmt(x[1])} <small>${pc(x[1])} %</small></b></div>`).join('')}</div>`;
}
const p2Short=v=>v>=1e9?+(v/1e9).toFixed(1)+'B':v>=1e6?+(v/1e6).toFixed(1)+'M':v>=1e4?+(v/1e3).toFixed(1)+'k':fmt(v);
// rows: {n name, v value, d text, p picture, t tooltip, ship: opens its page, item: class of a page in the Catalog, place: a name for Places, href}
function p2Bars(rows,o={}){
  if(!rows.length) return p2Empty(o.none||'Nothing Here in This Period');
  const q=niceScale(o.max||Math.max(...rows.map(r=>r.v))||1,o.k||4), pic=rows.some(r=>r.p);
  const row=r=>{ const t=r.t?`title="${attrEsc(r.t)}"`:'', in_=`${pic?r.p||'<span></span>':''}<span class="s-cutoff">${esc(r.n)}</span><u><i style="width:${Math.min(100,r.v/q.max*100).toFixed(1)}%"></i></u><span class="v">${r.d??fmt(r.v)}</span>`;
    return r.ship?`<button type="button" data-ship="${attrEsc(r.ship)}" ${t}>${in_}</button>`:r.item?`<button type="button" data-item="${attrEsc(r.item)}" ${t}>${in_}</button>`:r.place&&SECTIONS.places?`<button type="button" data-place="${attrEsc(r.place)}" ${t}>${in_}</button>`:r.href?`<a href="${r.href}" target="_blank" rel="noopener" ${t}>${in_.replace('</span>','<small class="p2-out" aria-label="Opens a Website"> \u2197</small></span>')}</a>`:`<div ${t}>${in_}</div>`; };
  return `<div class="p2-bars ${pic?'p':''}" style="--w:${o.w||'12rem'};--n:${q.n};--rows:${rows.length}">${rows.map(row).join('')}<div class="ax"><div class="p2-ax">${[...Array(q.n+1)].map((_,i)=>`<s class="${i&&i<q.n?'mid':''}" style="left:${i/q.n*100}%">${i===0||i===q.n||i*2===q.n?p2Short(+(i*q.s).toFixed(4)):''}</s>`).join('')}</div></div></div>`;
}
// a place out of a list: its card in Places, a planet or moon at its best known place, a name many places have as a search. The wiki for one
// CSR has no position of. "Stanton Gateway (Nyx)" is the one in Nyx
function p2PlaceAt(n){ const w=p2PlaceKey(n)||n, sys=(/\((\w+)\)$/.exec(n)||[])[1], b=PLC.b.findIndex(q=>q[0].toLowerCase()===w.toLowerCase()); if(b>=0) return [placesBest(i=>plcP(i)[1]===b)].filter(i=>i>=0);
  // the log's names differ a little: GrimHEX, Checkmate Station, a number behind the name
  const same=t=>t.toLowerCase().replace(/[^a-z0-9]/g,''), find=t=>{ const k=same(t); return PLC.p.map((p,i)=>i).filter(i=>same(plcP(i)[0])===k||same(PLC.f[i]||'')===k); }, L=[w,w.replace(/ Station$/,''),w.replace(/ \d+$/,'')].map(find).find(l=>l.length)||[], S=sys?L.filter(i=>PLC.s[pSys(i)][1]===sys):L; return S.length?S:L; }
document.addEventListener('click',e=>{ const b=e.target.closest('[data-place]'); if(!b) return; const n=b.dataset.place; plcLoad(()=>{ const L=p2PlaceAt(n); if(!L.length){ open(wikiURL(n),'_blank','noopener'); return; } if(L.length===1){ openPlace(L[0]); return; } plFrom(); SITE.i=null; Object.assign(PL,{mine:false,i:L[0],q:plcP(L[0])[0],sys:null,body:null,grp:new Set(),err:''}); PL.at=null; gotoSec('places'); }); });
// table: heads [text, width, right?], rows of cells
// --tw: what it needs so a column without a width, mostly the name, isn't squeezed away on a phone
const p2Table=(h,rows,st)=>`<table class="s-tb p2-tb" style="--tw:${+h.reduce((a,x)=>a+(parseFloat(x[1])||9),0).toFixed(1)}rem;${st||''}"><colgroup>${h.map(x=>`<col ${x[1]?`style="width:${x[1]}"`:''}>`).join('')}</colgroup><tr>${h.map(x=>`<th class="${x[2]?'s-r':''}">${x[0]}</th>`).join('')}</tr>${rows.map(r=>`<tr>${r.map((c,i)=>`<td class="${h[i][2]?'s-r s-n':''}">${c}</td>`).join('')}</tr>`).join('')}</table>`;

// ---- pictures by name
const p2Pics=()=>DATA.pics||{ship:{},item:{}};
const p2IsShip=n=>!!((DATA.WIKI||{})[n]||p2Pics().ship[n]&&!p2Pics().item[n]);
const p2Flown=n=>shipsOf().list.some(s=>s.n===n);
const p2Ship=n=>slotHtml('ship',p2Pics().ship[n]||'',{sil:'ship'});
// the silhouette for an item known by its name only
function p2Sil(n){
  const s=n.toLowerCase();
  return /magazine|battery|\bcap\b|refill/.test(s)?'mag':/pistol/.test(s)?'pistol':/scope|sight|laser pointer|attachment|telescopic|reflex/.test(s)?'optic':/helmet/.test(s)?'helmet':/\barms\b/.test(s)?'arms':/\blegs\b/.test(s)?'legs':/backpack/.test(s)?'backpack':/undersuit|flight suit/.test(s)?'suit':/\bcore\b|armor/.test(s)?'core':/multi-tool|tractor|cambio|mining/.test(s)?'mining'
    :/rifle|smg|lmg|shotgun|sniper/.test(s)?'rifle':/cannon|repeater|gatling|scattergun|missile|turret|laser beam/.test(s)?'shipgun':/jacket|shirt|pants|coat|hat|boots|gloves/.test(s)?'shirt':/shield/.test(s)?'shield':/cooler/.test(s)?'cooler':/quantum drive/.test(s)?'drive':/power plant/.test(s)?'power':'item';
}
const p2Item=(n,c)=>slotHtml('item',c||p2Pics().item[n]||'',{sil:p2Sil(n)});
// "Ruin Station above Pyro VI" and "Stanton Gateway (Nyx)" go by the bare name
const p2PlaceKey=n=>/\bSystem$/.test(n)?'':n.replace(/\s+(at the|above|on|near|in orbit of)\s.*$/,'').replace(/\s*\(.*?\)$/,'');
const p2Place=n=>slotHtml('place',p2PlaceKey(n),{sil:/\bSystem$/.test(n)?'body':'place'});
// a page in the Catalog, the wiki without one
const p2Spec=n=>SECTIONS.items&&(p2Pics().spec||{})[n]?{item:p2Pics().spec[n]}:{href:wikiURL(n)};
const p2ShipRow=(n,v,d,o)=>Object.assign({n,v,d,p:p2Ship(n)},p2Flown(n)?{ship:n}:p2Spec(n),o);
const p2ItemRow=(n,v,d,o)=>Object.assign({n,v,d,p:p2Item(n)},p2Spec(n),o);
// one typical piece for a group of items
const P2_KIND={'Magazines & ammo':['behr_rifle_ballistic_01_mag','mag'],'Magazines':['behr_rifle_ballistic_01_mag','mag'],'Medical':['crlf_medgun_01','item'],'Tools':['grin_multitool_01','mining'],'Tools & gadgets':['grin_multitool_01','mining'],'Armor':['cds_combat_medium_core_01_02_01','core'],'Grenades':['behr_gren_frag_01','item'],'Weapons':['behr_rifle_ballistic_01','rifle'],'Guns':['behr_rifle_ballistic_01','rifle'],
  'Weapon attachments':['behr_optics_holo_x1_s1','optic'],'FPS weapons & armor':['behr_rifle_ballistic_01','rifle'],'Ship weapons & components':['behr_lasercannon_s3','shipgun'],'Cargo':['carryable_tbo_fl_1scu_commodity_processedgoods_ventfilters','item'],'Food & drink':['food_burrito_01_a','item'],'Clothing':['987_jacket_01_01_01','shirt'],'Fuel':['carryable_2h_fl_05x05x05_commodity_gas_flammable_hydrogen','item']};
const p2KindRow=(n,v,d)=>({n:capWords(n),v,d,p:slotHtml('item',(P2_KIND[n]||[])[0]||'',{sil:(P2_KIND[n]||[])[1]||'item'})});

// ==== missions ====
let p2Givers=null;
const P2_NOCOIN=`<svg class="s-coin ini" viewBox="0 0 120 120" aria-hidden="true"><circle cx="60" cy="60" r="58" fill="url(#bz)"/><circle cx="60" cy="60" r="55" fill="url(#ds)"/><path transform="translate(28 28) scale(4)" d="${NAV_IC.missions}" fill="none" style="stroke:var(--g3)" stroke-width="1.1"/></svg>`;
// the faction behind a contract the log names by its title
function p2Giver(title){
  if(!p2Givers){ p2Givers=new Map(); ((DATA.missions||{}).rows||[]).forEach((m,i)=>{ const f=m[MR.FAC]||gainOf(i,'')[2], k=m[MR.TITLE].toLowerCase(); if(f&&k&&!p2Givers.has(k)) p2Givers.set(k,f); }); }
  const t=title.toLowerCase(); return p2Givers.get(t)||null;
}
// by which column the contracts stand: [column, upwards]. The names go up first, numbers down
const MIS_BY={c:1,up:false};
const misHead=(c,t)=>`<button type="button" class="p2-sort ${MIS_BY.c===c?'on':''}" data-misby="${c}" aria-label="${t}, ${MIS_BY.c===c?MIS_BY.up?'Upwards':'Downwards':'Sort'}">${t}${MIS_BY.c===c?MIS_BY.up?' \u25b4':' \u25be':''}</button>`;
document.addEventListener('click',e=>{ const b=e.target.closest('[data-misby]'); if(!b) return; const c=+b.dataset.misby; Object.assign(MIS_BY,{up:MIS_BY.c===c?!MIS_BY.up:!c,c}); redraw(); const n=$(`[data-misby="${c}"]`); if(n) n.focus({preventScroll:true}); });
function secMissions(v){
  const m=v.missions||{total:0,complete:0,fail:0,abandon:0,rate:0}, h=v.haul||{}, C=(v.contracts_named||[]).slice().sort((a,b)=>(MIS_BY.c?a[MIS_BY.c]-b[MIS_BY.c]:a[0].localeCompare(b[0],'en',{numeric:true}))*(MIS_BY.up?1:-1)||b[1]-a[1]||a[0].localeCompare(b[0])), top=Math.max(1,...C.map(c=>c[1])), T=v.mission_types||[], tt=Math.max(1,...T.map(x=>x[1]));
  const lead=`<div class="s-plate p2-lead" style="display:grid;grid-template-columns:auto minmax(0,1fr);gap:3.2rem;align-items:center">${p2Kp([m.total?[m.rate+' %',`of ${fmt(m.total)} Missions Done`]:['0','Missions Done']],'big')}<div>${p2Split([['Done',m.complete],['Abandoned',m.abandon,null,'p2-c3'],['Failed',m.fail,null,'p2-cr']])}</div></div>`;
  const rows=C.map(([n,a,d,f])=>{ const g=p2Giver(n); return [g?coinHtml(g):P2_NOCOIN,`<span title="${attrEsc(n)}">${esc(n)}</span>`,`<span class="s-scale p2-two"><i class="b" style="width:${(a/top*100).toFixed(1)}%"></i><i style="width:${(d/top*100).toFixed(1)}%"></i></span>`,fmt(a),fmt(d),f?`<span class="s-bad">${fmt(f)}</span>`:'<span class="s-m">0</span>']; });
  const contracts=secBox('Contracts',v.contracts_named_total?`${fmt(v.contracts_named_total)} Accepted`:'',C.length?p2Table([['','2.5rem'],[misHead(0,'Name'),''],['','9.5rem'],[misHead(1,'Accepted'),'5.9rem',1],[misHead(2,'Done'),'4.4rem',1],[misHead(3,'Failed'),'4.6rem',1]],rows,'--h:2.06rem'):p2Empty(v.hud_known?'No Contracts in This Period':'Contract Names Are Logged From 4.5'),'flex:1');
  const types=secBox('By Type','Missions',T.length?`<div class="p2-types">${T.map(([n,x])=>`<div><b>${fmt(x)}</b>${scaleBar(x,tt)}<span class="s-m s-cutoff" style="display:block">${esc(n.replace(' / ',' and '))}</span></div>`).join('')}</div>`:p2Empty('No Missions in This Period'),'flex:none');
  const best=(h.dest||[]).find(x=>!/\bSystem$/.test(x[0]))||(h.dest||[])[0];
  const cargo=h.scu?secBox('Cargo Hauling',plural(h.sessions,'Session'),(best?`<div class="p2-photo" style="height:5.4rem;margin-bottom:.7rem;flex:none">${picHtml('place',p2PlaceKey(best[0]),{sil:'place'})}<p><span>Top Destination<br><b>${esc(best[0])}</b></span><b style="font-size:1.1rem">${fmt(best[1])} SCU</b></p></div>`:'')+
      p2Kp([[h.scu,'SCU Delivered'],[h.runs,'Contracts'],[h.runs?Math.round(h.scu/h.runs):0,'SCU per Contract'],[h.max,'Biggest, SCU'],[h.lost,'Not Delivered, SCU']],'sm g'),'flex:none')+
      secBox('By Commodity','SCU',p2Bars((h.com||[]).map(([n,x])=>p2ItemRow(n,x,null,{href:null})),{w:'11rem'}),'flex:1')+secBox('By Destination','SCU',p2Bars((h.dest||[]).map(([n,x])=>({n,v:x,p:p2Place(n),...(/\bSystem$/.test(n)?{}:{place:n,href:wikiURL(n)})})),{w:'11rem'}),'flex:1')
    :secBox('Cargo Hauling','',p2Empty('Cargo Shows After the First Hauling Contract'),'flex:1');
  p2Page('missions','Missions',[['all','Accepted',()=>`<div id="misOpen" style="display:contents">${misOpenHtml()}</div>${lead}<div class="s-grid s-fill s-dn" style="grid-template-columns:minmax(0,1.68fr) minmax(0,1fr)"><div class="s-col">${contracts}${types}</div><div class="s-col">${cargo}</div></div>`],['paid','Paid',()=>payPage(v)]]); misLoad();
}
// the missions you have accepted, above the numbers of the past
const misOpenHtml=()=>{ const d=MISN; return !d||!d.n||!SECTIONS.plan?'':`<div class="s-plate s-look"><b>${fmt(d.n)} ${d.live?'Open Now':'Open, Last Known'}</b><span class="s-m s-cutoff">${(d.acc||[]).map(a=>esc(a[1])).join(', ')}</span><span class="bt">${goLink('plan','Mission Plan','s-btn')}</span></div>`; };
function misOpenDraw(){ const e=$('#misOpen'); if(e) e.innerHTML=misOpenHtml(); }

// ==== combat ====
const P2_CAUSE={ShipItemCritical:'Critical Damage',SelfDestruct:'Self-Destruct'};
const p2Cause=r=>P2_CAUSE[r]||capWords(String(r||'Unknown').replace(/([a-z])([A-Z])/g,'$1 $2'));
// who took a ship: you, a player with a link, an NPC, or nobody known
function p2Killer(k,ship){
  if(!k||k===ship||/^(unmanned|unknown|none)$/i.test(k)) return '<span class="s-m">Unknown</span>';
  if(k===currentAccount||k==='You') return '<span class="s-m">You</span>';
  if(/_NPC|^NPC|_Human|Pilots?_|^PU_|^AIModule/i.test(k)) return '<span class="s-m">NPC</span>';
  return `<a href="${citizenURL(k)}" target="_blank" rel="noopener"><b>${esc(k)}</b></a>`;
}
function secCombat(v){ p2Page('combat','Combat',[['ships','Ships',()=>p2CombatShips(v)],['gear','Gear',()=>p2CombatGear(v)],['injuries','Injuries',()=>p2CombatInj(v)],['legacy','Legacy',()=>p2Legacy((v.legacy||{})[p2TabOf.legacy==='ac'?'ac':'pu'])]],{rt:p2TabOf.combat==='legacy'?p2Venue():''}); }
function p2CombatShips(v){
  const dc=v.death_causes||{collision:0,other:0}, D=v.death_ships||[], k=v.ship_kills, st=tlmStats(v), w=(st.warn||{}).v, cm=(st.cm_used||{}).v||{};
  const lead=`<div class="s-plate p2-lead" style="display:grid;grid-template-columns:auto minmax(0,1fr) 19rem;gap:2.8rem;align-items:center;padding-block:.7rem">${p2Kp([[v.deaths||0,'Ships Lost']],'big')}<div>${v.deaths?p2Split([['Shot Down or Destroyed',dc.other],['Collision',dc.collision,null,'p2-c3']]):'<span class="s-m">No Ship Lost in This Period</span>'}</div>`+
    (D[0]?`<div style="display:flex;align-items:center;gap:1rem">${slotHtml('ship',p2Pics().ship[D[0][0]]||'',{st:'width:9rem;height:5.2rem;flex:none',now:1})}<div style="min-width:0"><span class="s-m">Lost Most</span><b class="s-cutoff" style="display:block;font-size:1.15rem">${esc(D[0][0])}</b>${plural(D[0][1],'Time')}</div></div>`:'<span></span>')+'</div>';
  const has=k&&!k.empty, why=has?(k.by_reason||[]).map(([r,n])=>`${fmt(n)} ${p2Cause(r)}`).join(', '):'';
  const kills=has?p2Kp([[k.kills,'Ships Destroyed',why],[k.crippled,'Crippled'],[k.player_ships,'Player Ships'],[k.per10h,'Per 10 h',k.hours!=null?`Over ${fmt(k.hours)} h Logged, Since 4.10.3`:'Since 4.10.3']],'plate wide'):'';
  const L=has?(k.lost||[]):[], no4='Kills Are Logged From 4.10.3', none=k?'No Ship Lost in This Period':no4;
  const warn=w||st.cm_used?p2Facts([...Object.entries(w||{}).sort((a,b)=>(p2WarnAt(a[0])-p2WarnAt(b[0]))||b[1]-a[1]).map(([n,x])=>[capWords(LIGHT_NAMES[n]||'Other'),x]),...(st.cm_used?[['Decoys',cm.DECOY||0],['Noise',cm.NOISE||0]]:[])],4):p2TlmOff('Record Telemetry to See Warnings');
  return lead+kills+`<div class="s-grid s-fill s-dn" style="grid-template-columns:minmax(0,1.75fr) minmax(0,1fr) minmax(0,1fr)"><div class="s-col">`+
    secBox('Last Ships Lost',L.length?(k.lost_n>L.length?`Last ${fmt(L.length)} of ${fmt(k.lost_n)}, Since 4.10.3`:`All ${fmt(L.length)} Since 4.10.3`):'',L.length?p2Table([['Date','5rem'],['','4rem'],['Ship',''],['Destroyed By','8.5rem'],['Cause','7.8rem',1]],L.map(r=>[`<span class="s-m">${r.date?dayShort(r.date):''}</span>`,p2Ship(r.ship),esc(r.ship),p2Killer(r.killer,r.ship),p2Cause(r.reason)])):p2Empty(has?'No Ship Lost Since 4.10.3':none),'flex:1')+
    secBox('Warnings and Countermeasures',w?p2Tlm:'',warn,'flex:none')+'</div>'+
    secBox('Ships You Destroyed',has?'Since 4.10.3':'',has&&(k.top||[]).length?p2Bars(k.top.map(([n,x])=>p2ShipRow(n,x)),{w:'8.5rem'}):p2Empty(k?'No Ship Kills in This Period':no4))+secBox('Ships You Died In','Losses',p2Bars(D.map(([n,x])=>p2ShipRow(n,x)),{w:'9.2rem',none:'No Ship Lost in This Period'}))+'</div>';
}
const p2WarnAt=k=>{ const i=LIGHT_FIRST.indexOf(k); return i<0?99:i; };
function p2CombatGear(v){
  const W=v.weapons_top||[], guns=W.filter(w=>!w[2]), tools=W.filter(w=>w[2]), lb=v.loot_boxes||{}, g=v.gear_lost, boxes=['Small','Medium','Large','Other'].filter(k=>lb[k]).map(k=>`${fmt(lb[k])} ${k}`).join(', ');
  const lead=`<div class="s-plate p2-lead">${p2Kp([[v.drawn_total??W.reduce((a,w)=>a+w[1],0),'Weapons Drawn',`${plural(v.guns_distinct||guns.length,'Gun')}, ${plural(v.tools_distinct||tools.length,'Tool')}`],[v.reloads_total||null,'Reloads',v.reloads_total?(v.repools_total?`${fmt(v.repools_total)} Repools From Ammo Boxes`:''):'Not Logged in This Period'],[v.containers_looted||0,'Containers Looted',boxes],[v.transfers||0,'Items Moved'],[v.corpse_loots||0,'Bodies Looted','Approximate']],'wide')}</div>`;
  const row=w=>p2ItemRow(w[0],w[1]);
  return lead+`<div class="s-grid s-fill s-dn" style="grid-template-columns:repeat(3,minmax(0,1fr))">${secBox('Favorite Guns','Times Drawn',p2Bars(guns.map(row),{w:'10.5rem',none:'No Gun Drawn in This Period'}))}<div class="s-col">${secBox('Tools','Times Drawn',p2Bars(tools.map(row),{w:'10.5rem',none:'No Tool Drawn in This Period'}),'flex:1')}`+
    secBox('Gear Lost on Death','What Was on the Body',g?p2Kp([[g.n,'Deaths'],[g.items,'Items',`${fmt(g.median)} per Death`],[g.weapons,'Guns'],[g.max,'Most at Once']],'sm'):p2Empty('No Gear Lost in This Period','min-height:4rem'),'flex:none')+'</div><div class="s-col">'+
    secBox('What You Lose','Items',p2Bars(g?g.cats.map(([n,x])=>p2KindRow(n,x)):[],{w:'9rem'}),'flex:1')+secBox('Lost Most Often','Items',p2Bars(g?g.top.map(([n,x])=>p2ItemRow(n,x)):[],{w:'9rem'}),'flex:1')+'</div></div>';
}
const P2_PARTS=[['h','Head'],['t','Torso'],['ra','Right arm'],['la','Left arm'],['rl','Right leg'],['ll','Left leg']];
function p2CombatInj(v){
  const mb=v.medbed||{n:0,ship:0,parts:[]}, a=v.air, inj=Object.fromEntries(v.injury_parts||[]), fix=Object.fromEntries(mb.parts||[]), mi=Math.max(1,...Object.values(inj)), mf=Math.max(1,...Object.values(fix)), sev={};
  (v.injuries||[]).forEach(([s,p,t,n])=>{ (sev[p]=sev[p]||{})[s]=((sev[p]||{})[s]||0)+n; });
  const lead=`<div class="s-plate p2-lead">${p2Kp([[v.injuries_total||0,'Injuries','Since 4.4'],[v.injuries_severe||0,'Severe or Worse'],[mb.n||0,'Med Bed Treatments',mb.n?`${fmt(mb.ship||0)} in a Ship, ${fmt(mb.n-(mb.ship||0))} in a Hospital`:''],[a?a.n:0,'Times Out of Air',a?`in ${plural(a.sessions,'Session')}`:'']],'big wide')}</div>`;
  const words=p=>Object.entries(sev[p]||{}).sort((x,y)=>y[1]-x[1]).map(([s,n])=>`${fmt(n)} ${s}`).join(', ');
  const side=(cls,head,m,mx,sub)=>`<div class="sd ${cls}"><div><p><span class="s-m">${head[0]}</span><span class="s-m">${head[1]}</span></p></div>${P2_PARTS.map(([k,p])=>`<div><p><b>${fmt(m[p]||0)}</b><span>${capWords(p)}</span></p>${scaleBar(m[p]||0,mx)}<small class="s-cutoff">${sub(p)||'&nbsp;'}</small></div>`).join('')}</div>`;
  // each part in the accent as strong as it was hurt often
  const F=BODY_FIG, fill=p=>{ const n=inj[p]||0; return n?`color-mix(in srgb,var(--accent) ${Math.round(28+72*n/mi)}%,var(--g4))`:'var(--g4)'; };
  const fig=`<svg viewBox="-6 -8 ${F.W+12} ${F.H+16}" preserveAspectRatio="xMidYMid meet" role="img" aria-label="Injuries by Body Part">${P2_PARTS.map(([k,p])=>`<path d="${F[k]}" style="fill:${fill(p)};stroke:var(--cut)" stroke-width=".7"><title>${capWords(p)}, ${plural(inj[p]||0,'Injury').replace('Injurys','Injuries')}</title></path>`).join('')}<path d="${F.hi}" fill="#fff" opacity=".13" pointer-events="none"/><path d="${F.lo}" fill="#000" opacity=".33" pointer-events="none"/></svg>`;
  const body=v.injuries_total||mb.n?`<div class="p2-inj">${side('lf',['Injuries','Body Part'],inj,mi,words)}<div class="fg">${fig}</div>${side('rt',['Treatments','Body Part'],fix,mf,p=>fix[p]?`${Math.round(100*fix[p]/Object.values(fix).reduce((x,y)=>x+y,0))} % of Treatments`:'')}</div>`:p2Empty('No Injuries or Treatments in This Period');
  return lead+`<div class="s-grid s-fill" style="grid-template-columns:minmax(0,3fr) minmax(0,1fr)">${secBox('Hurt and Treated','By Body Part',body)}${secBox('Without Air',a?'2 s and Longer':'',a?p2Facts([['Times',a.n],['Total',p2Dur(a.secs)],['Typical',p2Dur(a.median)],['Longest',p2Dur(a.longest[0])],['Longest On',a.longest[1]?dayLong(a.longest[1]):'Unknown'],['Helmet Off',a.nohelm],['Sessions',a.sessions]],1,'fill'):p2Empty('Never Out of Air in This Period'))}</div>`;
}

// ==== economy ====
// the balance over time, a step line on a scale. pts: [time, value]
function p2Steps(pts){
  if(pts.length<2) return p2Empty('Shows After the First Balance Change');
  const vals=pts.map(p=>p[1]), lo0=Math.min(...vals), hi0=Math.max(...vals), r=(hi0-lo0)||Math.max(1,hi0*.1), st=niceScale(r*1.1,4).s, lo=Math.max(0,Math.floor((lo0-r*.05)/st)*st), n=Math.max(2,Math.ceil((hi0-lo)/st)), hi=lo+n*st, w=1000, h=230, x=i=>(i*w/(pts.length-1)).toFixed(1), y=v=>(h-(v-lo)/(hi-lo)*h).toFixed(1);
  let d=`M0 ${y(vals[0])}`; for(let i=1;i<vals.length;i++) d+=`H${x(i)}V${y(vals[i])}`;
  const yf=v=>st>=1e6?+(v/1e6).toFixed(1)+'M':hi>=1e6?(v/1e6).toFixed(st>=1e5?1:2)+'M':p2Short(v), bw=w/(pts.length-1);
  const tip=pts.length<=160?pts.map((p,i)=>`<rect x="${(i*bw-bw/2).toFixed(1)}" width="${bw.toFixed(1)}" height="${h}" fill="transparent"><title>${dayLong(p[0])}, ${p[0].slice(11,16)}: ${fmt(p[1])} aUEC</title></rect>`).join(''):'';
  return `<div class="p2-chart"><div class="y">${[...Array(n+1)].map((_,i)=>`<span>${yf(hi-i*st)}</span>`).join('')}</div><svg viewBox="0 0 ${w} ${h}" preserveAspectRatio="none">${[...Array(n-1)].map((_,i)=>`<path d="M0 ${((i+1)*h/n).toFixed(1)}H${w}" style="stroke:var(--grid)" vector-effect="non-scaling-stroke"/>`).join('')}<path d="${d}V${h}H0Z" style="fill:var(--accent-dim)"/><path d="${d}" fill="none" style="stroke:var(--accent-text)" stroke-width="2" vector-effect="non-scaling-stroke"/>${tip}</svg><div class="x">${[0,Math.floor((pts.length-1)/2),pts.length-1].filter((i,k,a)=>a.indexOf(i)===k).map(i=>`<span>${dayShort(pts[i][0])}</span>`).join('')}</div></div>`;
}
function secEconomy(v){
  const st=tlmStats(v), x=k=>(st[k]||{}).v, has=st.uec_end, net=(x('uec_earned')||0)-(x('uec_spent')||0), comm=v.commodity_spend||0, fleet=A().career.fleet_max, B=v.top_items||[], sh=(v.shops||[]).length;
  const bal=has?`<div class="s-plate p2-lead" style="display:flex;flex-direction:column;gap:.7rem;min-height:0"><div style="display:flex;justify-content:space-between;align-items:flex-end"><div><span class="s-m">${current==='all'?'Balance':'Latest Balance'}</span><div class="s-key" style="font-size:2.7rem;line-height:1.1;font-weight:var(--w-strong)">${fmt(x('uec_end'))} <span class="s-m" style="font-size:1.1rem;font-weight:var(--w-text)">aUEC</span></div></div><span class="s-m">${p2Tlm}</span></div>${p2Steps((v.tlm||{}).wallet_series||[])}</div>`
    :`<div class="s-plate p2-lead" style="display:flex;flex-direction:column;gap:1rem">${p2Kp([[fmt(v.spend||0),'aUEC Spent in Shops']],'big')}${p2TlmOff('Record Telemetry to See Your Balance')}</div>`;
  const facts=[...(has?[['Earned',x('uec_earned')||0],['Spent',x('uec_spent')||0],['Net',(net>0?'+':'')+fmt(net)],['Biggest Rise',x('uec_max_rise')||0],['Biggest Drop',x('uec_max_drop')||0]]:[]),['Purchases',v.purchases||0],['Stores Used',sh],['Fleet Size',fleet?plural(fleet,'Ship'):'N/A']];
  const amt=(n,q)=>q>1?`${n}, ${fmt(q)}x`:n;
  const items=B.map(([n,a,q])=>Object.assign(p2IsShip(n)?p2ShipRow(n,a,fmt(a)):p2ItemRow(n,a,fmt(a)),{n:amt(n,q),t:`${n}, ${plural(q,'Unit')}`}));
  p2Page('economy','Economy',[['money','Money',()=>`<div class="s-grid" style="grid-template-columns:minmax(0,1fr) 18rem;grid-template-rows:minmax(0,1fr);height:19rem;flex:none">${bal}<div class="s-plate" style="padding:.4rem 1.1rem;display:flex;min-height:0">${p2Facts(facts,1,'fill')}</div></div>`+
    `<div class="s-grid s-fill s-dn" style="grid-template-columns:minmax(0,1.5fr) minmax(0,1fr)">${secBox('Top Items Bought','aUEC Spent',p2Bars(items,{w:'15rem',none:'Nothing Bought in This Period'}))}<div class="s-col">${secBox('Money Spent in Shops','aUEC',v.spend?p2Split([['Items and Ships',v.item_spend||0,fmt(v.item_spend||0)],[`Cargo, ${plural(v.commodity_buys||0,'Buy')}`,comm,fmt(comm),'p2-c2']]):p2Empty('Nothing Bought in This Period','min-height:4rem'),'flex:none')}${secBox('What You Buy','Purchases',p2Bars((v.buy_cats||[]).map(([n,c])=>p2KindRow(n,c)),{w:'13rem'}),'flex:1')}</div></div>`],['trades','Trades',trBody]]);
}

// ==== flight & travel ====
const p2Span=(a,b)=>{ const y=s=>s.slice(0,4), now=(A().career.last||'').slice(0,4), t=s=>y(s)===now?dayShort(s):`${MON[s.slice(5,7)-1]} ${y(s)}`; return !a?'':!b||b===a?t(a):`${t(a)} to ${t(b)}`; };
function secFlight(v){ p2Page('flight','Flight &amp; Travel',[['ships','Ships',()=>p2FlightShips(v)],['travel','Travel',()=>p2FlightTravel(v)],['records','Records',()=>p2FlightRec(v)]]); }
function p2FlightShips(v){
  const L=v.ships_top||[], time=v.ships_rank==='time', s=L[0], S=shipsOf(), to=S.since?Object.entries(S.takeoffs||{}).reduce((a,[p,k])=>a+(inScope(p)?k:0),0):(tlmStats(v).takeoffs||{}).v??null, fleet=v.fleet_max||A().career.fleet_max, n=S.list.length;
  if(!s) return S.list.length?p2Empty('No Flight in This Period','flex-direction:column;gap:1.1rem').replace('</div>','<button type="button" class="s-btn" data-scope="all">All Time</button></div>'):p2Empty('Ships Show After the First Flight');
  const lead=`<div class="s-plate p2-ship"><div style="min-width:0"><span class="s-m">${time?'Most Time Aboard':'Most Flown'}</span><div class="nm s-cutoff">${esc(s[0])}</div><span class="s-m">${[time&&s[5]?p2Hours(s[5]):'',p2Sess(s[1])].filter(Boolean).join(', ')}</span>`+
    p2Kp([[v.aboard_hours?p2Hours(v.aboard_hours):null,'Aboard Ships',v.aboard_hours?(v.crew_hours?`${p2Hours(v.crew_hours)} in Other Players\u2019 Ships`:'Since Dec 2025'):'Logged From Dec 2025'],[v.ships_unique,'Different Ships'],[v.ships_flown_total,'Ship Boardings','Sessions x Ship'],[to,'Take-offs',p2Tlm],[fleet||null,'Fleet Size',fleet?'Ships at ASOP, All Time':'Logged From 4.8']],'','margin-top:1.5rem')+
    `</div><button type="button" class="im" ${p2Flown(s[0])?`data-ship="${attrEsc(s[0])}"`:''} aria-label="${attrEsc(s[0])}">${picHtml('ship',p2Pics().ship[s[0]]||'',{s:1600,now:1})}</button></div>`;
  const rows=L.slice(0,24).map(r=>[p2Ship(r[0]),p2Flown(r[0])?`<a href="#" data-ship="${attrEsc(r[0])}" onclick="event.preventDefault()">${esc(r[0])}</a>`:p2Spec(r[0]).item?`<a href="#" data-item="${attrEsc(p2Spec(r[0]).item)}">${esc(r[0])}</a>`:link(wikiURL(r[0]),esc(r[0])),r[5]?p2Hours(r[5]):'<span class="s-m">\u2013</span>',fmt(r[1]),r[6]?p2Hours(r[6]):'<span class="s-m">\u2013</span>',`<span class="s-m">${p2Span(r[2],r[3])}</span>`]);
  return lead+`<div class="s-grid s-fill s-dn" style="grid-template-columns:minmax(0,1.35fr) minmax(0,1fr)"><div class="s-col">${secBox('Ship Size','Sessions',p2Split((v.ship_size||[]).map(([n,c])=>[esc(n),c])),'flex:none')}`+
    secBox('Most Flown Ships',v.ships_since?`Hours Since ${esc(v.ships_since)}`:'',p2Table([['','4rem'],['Ship',''],['Aboard','4.6rem',1],['Sessions','5.2rem',1],['Seat','4.4rem',1],['First to Last','11rem',1]],rows,'--h:2.05rem')+(n?`<div style="margin-top:auto;padding-top:.5rem">${goLink('ships',n>1?`All ${fmt(n)} Ships`:'Ships','s-btn s')}</div>`:''),'flex:1')+
    `</div>${secBox('Roles Flown','Sessions',p2Bars((v.ship_role||[]).map(([n,c])=>({n,v:c})),{w:'14rem'}).replace('p2-bars','p2-bars p2-tall'))}</div>`;
}
function p2FlightTravel(v){
  const P=v.places, R=P?P.rows:[], known=v.qt_known!==false&&v.qt!=null, per=(a,b)=>b>0?(a/b).toFixed(1):'0', party=v.party||{}, hud=v.hud_known, na='Logged From 4.5';
  const photo=r=>`<div class="p2-photo" style="height:10.5rem">${picHtml('place',p2PlaceKey(r[0]),{sil:'place',now:1})}<p><b class="s-cutoff">${esc(r[0])}</b><span>${p2Sess(r[3])}</span></p></div>`;
  const kp=p2Kp([[known?v.qt:null,'Quantum Jumps',known?`${per(v.qt,v.sessions)} per Session, ${per(v.qt,v.hours)} per Hour`:'Logged From 4.4'],P&&[P.n,'Places Seen',`Home Base ${esc(P.home)}`],[hud?v.hangars||0:null,'Hangars Requested',hud?'':na],[hud?v.lz_visits||0:null,'Landing Zone Visits',hud?'':na],[hud?v.crew_jumps_total||0:null,'Jumps as Crew',hud?'':na],[hud?p2Hours(party.hours||0):null,'In a Party',party.hours?`${plural(party.accepts,'Invite')}, ${p2Sess(party.sessions)}`:''],[hud?v.crimestat||0:null,'CrimeStat Rises',hud?'':na]],'plate wide sm');
  const jur=(v.juris||[]).map(([n,s,e])=>({n,v:s,d:`${fmt(s)} <small>${fmt(e)}</small>`,p:coinHtml(/^Klescher/.test(n)?'Klescher Rehabilitation Facilities':n)}));
  return (R.length?`<div class="s-grid" style="grid-template-columns:repeat(3,minmax(0,1fr))">${R.slice(0,3).map(photo).join('')}</div>`:'')+kp+`<div class="s-grid s-fill s-dn" style="grid-template-columns:repeat(3,minmax(0,1fr))"><div class="s-col">`+
    secBox('Systems','Sessions',p2Bars((v.systems||[]).map(([n,s])=>({n,v:s,href:wikiURL(n+' System')})),{w:'6rem'}),'flex:none')+secBox('Pilots You Flew With','Sessions, Jumps',p2Bars((v.crew_pilots||[]).map(([n,s,j])=>({n,v:s,d:`${fmt(s)} <small>${plural(j,'Jump')}</small>`,href:citizenURL(n)})),{w:'10rem',none:hud?'Every Jump Was Your Own':na}),'flex:1')+'</div>'+
    secBox('Most Seen Places','Sessions',p2Bars(R.slice(0,12).map(([n,sy,k,s,f])=>({n,v:s,p:p2Place(n),t:[sy,capWords(k),f?'First Seen '+dayLong(f):''].filter(Boolean).join(', '),place:n,href:wikiURL(n)})),{w:'11rem',none:'Places Show After the First Landing'}))+
    secBox('Whose Space','Sessions, Entries',p2Bars(jur,{w:'9.5rem',none:hud?'Nothing Here in This Period':na}))+'</div>';
}
// more than any ship pulls by itself
const P2_MAXG=30;
function p2FlightRec(v){
  const st=tlmStats(v), x=k=>(st[k]||{}).v; if(!tlmOn(v)) return p2TlmOff('Record Telemetry to See Flight Records');
  const km=m=>m>=1e5?fmt(Math.round(m/1000)):(m/1000).toFixed(1), tank=k=>st[k]&&capWords(tlmTanks(x(k))), row=(l,k,f)=>st[k]&&[l,f?f(x(k)):fmt(x(k))], cover=Math.max(0,...Object.values(st).map(s=>s.n||0));
  const lead=`<div class="s-plate p2-lead">${p2Kp([st.top_speed&&[fmt(Math.round(x('top_speed')))+' m/s','Top Speed'],st.max_g&&[x('max_g').toFixed(1)+' G','Highest G',x('max_g')>P2_MAXG?'In a Crash':''],st.dist_m&&[km(x('dist_m'))+' km','Flown']],'big wide')}</div>`;
  const T=x('t_ifcs')||{}, den=x('t_flying_ifcs')||0, u=((x('t_nav')||0)+(x('t_scm')||0))>=7200?[3600,' h']:[60,' min'], part=(n,k)=>[n,x(k)||0,((x(k)||0)/u[0]).toFixed((x(k)||0)/u[0]>=10?0:1)+u[1]];
  const pr=Object.entries(x('presets')||{}).sort((a,b)=>b[1]-a[1]).slice(0,8), as=IFCS_SHOWN.filter(([k])=>T[k]>0).map(([k,n])=>{ const p=den?Math.min(100,Math.round(100*T[k]/den)):0; return {n:n==='G-safe'?'G-Safe':capWords(n),v:p,d:p+' %',t:p2Dur(T[k])}; });
  return lead+`<div class="s-grid s-fill" style="grid-template-columns:repeat(3,minmax(0,1fr))">${secBox('Counts',p2Tlm,p2Facts([row('Take-offs','takeoffs'),row('Landings','landings'),row('Gear Cycles','gear_cycles'),row('Boost Time','t_boost',p2Dur),row('Boost Ran Out','n_boost_critical'),st.h2_used&&['Hydrogen Used',tank('h2_used')],st.qt_used&&['Quantum Fuel Used',tank('qt_used')],['Recorded Sessions',`${fmt(cover)} of ${fmt(v.tlm.n_sessions)}`]],1,'fill'))}<div class="s-col">${secBox('NAV and SCM','Time Flying',p2Split([part('SCM','t_scm'),part('NAV','t_nav').concat('p2-c2')]),'flex:none')}`+
    secBox('Weapon Presets','Time Used',p2Bars(pr.map(([n,s])=>({n,v:s/3600,d:p2Dur(s)})),{w:'9rem',none:'No Preset Used Yet'}),'flex:1')+`</div>${secBox('Flight Assists','Share of Flight Time',p2Bars(as,{w:'12rem',max:100}).replace('p2-bars','p2-bars p2-tall'))}</div>`;
}

// ==== activity ====
const P2_HOURS=[['aboard','Aboard a Ship'],['foot','On Foot'],['menu','Main Menu'],['loading','Loading Screens'],['startup','Starting Up'],['unsplit','In Game, Before Dec 2025'],['old','Not Split, Log Deleted']];
const P2_LEN={'<15m':'Under 15 min','15-30m':'15 to 30 min','30-60m':'30 to 60 min','1-2h':'1 to 2 h','2-4h':'2 to 4 h','4h+':'Over 4 h'};
const p2Min=m=>m>=60?`${Math.floor(m/60)} h${m%60?` ${Math.round(m%60)} m`:''}`:`${m} min`;
function secActivity(v){ p2Page('activity','Activity',[['play','Playtime',()=>p2Play(v)],['foot','On Foot',()=>p2Foot(v)]]); }
function p2Play(v){
  const sp=srvPct(v), h=v.hours_split, ms=Object.keys(v.months||{}).sort(), many=ms.length>14, yr=ms.reduce((a,m)=>{ const y=m.slice(0,4), z=a[a.length-1]; z&&z[0]===y?z[1]++:a.push([y,1]); return a; },[]);
  const kp=p2Kp([[v.active_days,'Active Days'],[v.streak,'Days in a Row, Longest'],[p2Min(v.avg_min),'Average Session'],[`${v.longest_h} h`,'Longest Session'],[sp==null?null:p2Hours(v.srv_hours),'On a Server',sp==null?'Not Logged':`${sp} % of Playtime`+(srvCover(v)<.95?`, ${p2Hours(v.srv_of_hours)} Known`:'')],[p2Hours(v.hours),'Played',p2Sess(v.sessions)]],'plate wide');
  const W=v.weekhour||[], mx=Math.max(1,...W.flat()), H=[...Array(24)].map((_,i)=>W.reduce((a,r)=>a+r[i],0)), D=W.map(r=>r.reduce((a,b)=>a+b,0)), hm=Math.max(1,...H), dm=Math.max(1,...D);
  const heat=`<div class="p2-heat"><span></span>${H.map((x,i)=>`<div class="t" style="height:${(x/hm*100).toFixed(0)}%" title="${i}:00, ${p2Sess(x)}"></div>`).join('')}<span></span>${W.map((r,d)=>`<span>${DOW[d]}</span>${r.map((x,i)=>`<i style="background:${x?`color-mix(in srgb,var(--accent) ${Math.round(12+88*x/mx)}%,transparent)`:'var(--soft)'}" title="${DOW[d]} ${i}:00, ${p2Sess(x)}"></i>`).join('')}<div class="w" title="${p2Sess(D[d])}"><u style="width:${(D[d]/dm*2.4).toFixed(2)}rem"></u>${fmt(D[d])}</div>`).join('')}<span></span>${H.map((_,i)=>`<span>${i%3?'':i}</span>`).join('')}<span></span></div>`;
  return kp+`<div class="s-grid s-dn" style="grid-template-columns:minmax(0,1.7fr) minmax(0,1fr);flex:1">${secBox('Hours per Month','',ms.length?colsHtml(ms.map((m,i)=>[MON[m.slice(5)-1],v.months[m]/3600,1,many&&v.months[m]<36e3?'':hrs(v.months[m]/3600)]),{st:'min-height:11rem',below:`<div class="p2-years">${yr.map(([y,n])=>`<span style="flex:${n}">${y}</span>`).join('')}</div>`}):p2Empty('Playtime Shows After the First Session'))}`+
    secBox('Where the Hours Go',h?p2Hours(h.total/3600):'',p2Bars(h?P2_HOURS.filter(([k])=>h[k]>0).map(([k,n])=>({n,v:h[k]/3600,d:p2Hours(h[k]/3600)})).sort((a,b)=>b.v-a.v):[],{w:'12.5rem'}).replace('p2-bars','p2-bars p2-tall'))+'</div>'+
    `<div class="s-grid s-dn" style="grid-template-columns:minmax(0,1.7fr) minmax(0,1fr);flex:1">${secBox('When You Play','Sessions Started',W.length?heat:p2Empty('Shows After the First Session'))}${secBox('Session Length','Sessions',p2Bars((v.session_dist||[]).map(([n,c])=>({n:P2_LEN[n]||n,v:c})),{w:'8rem'}).replace('p2-bars','p2-bars p2-tall'))}</div>`;
}
// out of air is on Combat, Injuries, from the longer record. Health 0 and the cold of space say nothing about you
const P2_SPACE=-200;
function p2Foot(v){
  const st=tlmStats(v), x=k=>(st[k]||{}).v; if(!tlmOn(v)) return p2TlmOff('Record Telemetry to See Your Time on Foot');
  const time=ks=>{ const s=ks.reduce((a,[k])=>a+(x(k)||0),0), u=s>=7200?[3600,' h']:[60,' min']; return p2Split(ks.map(([k,n,c])=>[n,x(k)||0,((x(k)||0)/u[0]).toFixed((x(k)||0)/u[0]>=10?0:1)+u[1],c])); }, temp=t=>`${Math.round(t)} \u00b0C`.replace('-','\u2212');
  const big=[['n_downed','Times Downed',fmt],['n_dead','Deaths',fmt],['min_health','Lowest Health',n=>fmt(Math.round(n))],['t_starving','Starving',p2Dur],['t_dehydrated','Dehydrated',p2Dur]].filter(r=>st[r[0]]&&!(r[0]==='min_health'&&Math.round(x(r[0]))<=0)).map(([k,l,f])=>[f(x(k)),l]);
  const rest=[['max_radiation','Peak Radiation',tlmNum],['max_intox','Peak Intoxication',tlmNum],['max_ext_temp','Hottest Surroundings',temp],['min_ext_temp','Coldest Surroundings',temp]].filter(r=>st[r[0]]&&!(r[0]==='min_ext_temp'&&x(r[0])<P2_SPACE)).map(([k,l,f])=>[l,f(x(k))]);
  return `<div class="s-grid" style="grid-template-columns:minmax(0,1fr) minmax(0,1fr)">${secBox('How You Move',p2Tlm,time([['t_seated','Seated'],['t_on_foot','On Foot','p2-c1'],['t_eva','EVA','p2-c3']]))}${secBox('Your Seat',p2Tlm,time([['t_pilot','Pilot'],['t_crew','Crew','p2-c1'],['t_gunner','Gunner','p2-c3']]))}</div>`+
    secBox('Survival',`${fmt((v.tlm||{}).n_tlm)} Recorded ${v.tlm.n_tlm===1?'Session':'Sessions'}`,(big.length?p2Kp(big,'big wide','padding:.6rem 0 1.1rem'):'')+(rest.length?p2Facts(rest,2):'')||p2Empty('Nothing Recorded Yet'));
}
// ==== stability ====
// what the game's own crash reports mean: [name, yours to fix, what to do]
const p2Fault=e=>{ const k=crashKind(e); return {n:k[0],yours:k[1],fix:CRASH_FIX[e]||''}; };
let p2CrashOf=null;                    // the crash list shows one kind only: {exc} or {digest, n}
const p2When=c=>c.at?`${dayShort(c.at)}, ${c.at.slice(11,16)}`:dayShort(c.date);
const p2Year=(d,ref)=>d.slice(0,4)===ref.slice(0,4)?'':` ${d.slice(0,4)}`;
// one short line about this crash alone, empty when nothing is known
function p2CrashNote(c){
  if(c.loop&&c.loop.length>1){ const m=loopSpanMin(c); return `${fmt(c.loop.length)} Crashes in a Row${m!=null?`, ${fmt(m)} min`:''}`; }
  const e=(c.last_err||[])[0];
  if(e&&e.tag==='Failed attachment') return e.ship?`${e.ship} Parts Were Loading`:VEHICLE_PART_RE.test(e.cls||'')?'Ship Parts Were Loading':'Items Were Loading';
  if(c.exception==='STATUS_CRYENGINE_OUT_OF_SYSMEM'&&c.ws_mb) return `${gbOf(c.ws_mb)} in Use${c.free_mb!=null?`, ${gbOf(c.free_mb)} Free`:''}`;
  return c.seen>1?`Same Crash ${fmt(c.seen)} Times`:'';
}
const p2CrashWhere=c=>[c.ship||PHASE_WORD[c.phase]||'',c.where||''].filter(Boolean).join(', ');
const p2Live=()=>SERVED?`<div class="s-plate p2-live" id="watchBody"><i class="off"></i><b>Connecting</b></div>`:'';
// the log watcher as one line: the game's state, then each channel
function renderWatch(w){
  if(w) LAST_WATCH=w; navLive(w); const el=$('#watchBody'); if(!el||!w) return;
  const ago=s=>s<60?`${Math.max(1,Math.round(s))} s`:s<3600?`${Math.round(s/60)} min`:s<172800?`${Math.round(s/3600)} h`:`${Math.round(s/86400)} days`;
  const at=t=>{ const d=new Date(t*1000), p=n=>String(n).padStart(2,'0'); return `${MON[d.getMonth()]} ${d.getDate()}, ${p(d.getHours())}:${p(d.getMinutes())}`; };
  const head=!w.on?'Not Watching':w.live?'Session Live':w.game===true?'Star Citizen Is Open':w.game===false?'Star Citizen Is Closed':'Watching Your Logs';
  const ch=(w.on?w.channels||[]:[]).map(c=>{ const live=c.exists&&c.idle!=null&&c.idle<30&&w.game!==false; return `<span title="${c.exists?`Written ${c.mtime?at(c.mtime):''}, ${fmt(c.kb)} KB`:'No Log on This PC'}">${esc(CHAN_LABEL[c.channel]||c.channel)} <b class="${live?'s-ok':''}">${!c.exists?'No Log':live?'Live':`Idle ${ago(c.idle)}`}</b></span>`; }).join('');
  el.innerHTML=`<i class="${w.on&&w.live?'':'off'}"></i><b>${head}</b>${w.on?`<span class="s-m">Every ${w.poll} s, ${plural(w.raised||0,'Alert')}${w.uptime?`, Watching for ${ago(w.uptime)}`:''}${TLM_LINE?`, Telemetry ${esc(capWords(TLM_LINE))}`:''}</span>`:''}<div class="ch">${ch}</div>`;
}
function secStability(v){
  p2Page('stability','Stability',[['overview','Overview',()=>p2Live()+p2StabMain(v)],['crashes','Crashes',()=>p2Live()+p2Crashes(v)],['connection','Connection',()=>p2Live()+p2Conn(v)],['servers','Servers',()=>p2Live()+p2Srv()],['inventory','Inventory',()=>p2Live()+p2Inv(v)]],{done(){
    if(LAST_WATCH) renderWatch(LAST_WATCH); if(SERVED) pollStatus();
    const b=$('#bugCopy'); if(b&&v.last_crash) b.onclick=()=>copyText(bugReportText(v,v.last_crash),ok=>{ b.textContent=ok?'Copied':'Not Copied'; setTimeout(()=>{ b.textContent='Copy a Bug Report'; },2200); });
    $('#content').querySelectorAll('[data-p2crash]').forEach(x=>x.onclick=()=>p2ShowCrashes(x.dataset.p2crash?JSON.parse(x.dataset.p2crash):null));
  }});
}
function p2ShowCrashes(f){ p2CrashOf=f; p2SetTab('stability','crashes'); if(section!=='stability') gotoSec('stability'); else { redraw(); scrollTo(0,0); } }
// share of rough sessions, bars for patches with enough sessions only
function p2ByPatch(pick,min,none){
  const L=patchSeries(p=>{ const q=pick(p); return q&&q.n>=min?q:null; });
  return L.length?colsHtml(L.map(s=>[esc(s.label),s.value,inScope(s.key),s.disp]),{k:3,h:1.2}):p2Empty(none||'Not Enough Sessions Yet');
}
function p2StabMain(v){
  const oc=v.outcomes||{}, n=v.outcomes_rated||0, c=v.last_crash, b=v.crash_breakdown, ok=oc.clean||0;
  const lead=`<div class="s-plate p2-lead" style="display:grid;grid-template-columns:auto minmax(0,1fr);gap:3rem;align-items:center">${p2Kp([n<10?[`${fmt(ok)} of ${fmt(n)}`,'Sessions Ended Normally']:[(100-v.rough_pct).toFixed(1)+' %',`of ${fmt(n)} Sessions Ended Normally`,oc.unknown?`${fmt(oc.unknown)} Older Sessions Unknown`:'']],'big')}<div>${p2Split([['Normal',ok],['Crash',oc.crash||0,null,'p2-cr'],['No Report',oc.died||0,null,'p2-c2'],['Servers',oc.backend||0,null,'p2-c3'],['Other',oc.other||0,null,'p2-c4']])}</div></div>`;
  let last=p2Empty('No Crash in This Period');
  if(c){ const f=p2Fault(c.exception), timed=typeof c.into_s==='number', where=[timed?`After ${fmtInto(c.into_s)}`:'',p2CrashWhere(c)].filter(Boolean).join(', '), note=p2CrashNote(c);
    last=`<b style="font-size:1.35rem" class="${f.yours?'s-warn':''}">${f.n}</b><p class="s-m" style="margin:.2rem 0 .7rem">${f.yours?esc(f.fix):'Bug in Star Citizen. Nothing on your PC caused it.'}</p>`+
      p2Facts([where&&['When',esc(where)],note&&['Seen',esc(note)],c.ws_mb&&['Memory in Use',gbOf(c.ws_mb)],c.free_mb!=null&&['Free at Crash',gbOf(c.free_mb)],c.peak_commit_mb&&['Peak Memory Reserved',gbOf(c.peak_commit_mb)]],1)+
      `<div style="margin-top:auto;padding-top:.8rem;display:flex;gap:.6rem"><button type="button" class="s-btn" id="bugCopy">Copy a Bug Report</button><a class="s-btn" href="${IC_URL}" target="_blank" rel="noopener">Issue Council</a></div>`; }
  const row=(x,yours)=>{ const f=p2Fault(x.exc), sub=yours?[x.last?(x.quiet?`None Since ${dayLong(x.last)}`:`Last ${dayLong(x.last)}`):'',f.fix].filter(Boolean).join('. '):[x.distinct?`${fmt(x.distinct)} Different ${x.distinct===1?'Bug':'Bugs'}`:'',x.worst?`The Most Frequent One ${fmt(x.worst[1])} Times`:''].filter(Boolean).join(', ');
    return `<button type="button" class="s-row p2-cz" data-p2crash="${attrEsc(JSON.stringify({exc:x.exc}))}"><b class="s-n">${fmt(x.n)}</b><span style="min-width:0"><span>${f.n}</span><small>${esc(sub)||'&nbsp;'}</small></span></button>`; };
  const col=(t,num,rows,none)=>`<div style="min-width:0"><div class="s-m" style="display:flex;justify-content:space-between;padding-bottom:.25rem"><span>${t}</span><span>${fmt(num)}</span></div>${rows||p2Empty(none)}</div>`;
  const why=b?`<div style="display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:1.6rem">${col('Yours to Fix',b.yours_n,b.yours.map(x=>row(x,1)).join(''),'None')}${col('Star Citizen Bugs',b.game_n,b.game.map(x=>row(x,0)).join(''),'None')}</div>`:p2Empty('No Crash in This Period');
  return lead+`<div class="s-grid s-fill s-dn" style="grid-template-columns:minmax(0,1.1fr) minmax(0,1fr)">${secBox('Rough Sessions by Patch','% Ending Badly',p2ByPatch(p=>({value:p.rough_pct||0,disp:(p.rough_pct||0)+' %',n:p.outcomes_rated||0}),10))}<div class="s-col">${secBox('Last Crash',c?p2When(c)+p2Year(c.date||c.at,v.last||c.date):'',last,'flex:1')}${secBox('What Crashed You',b?plural(b.yours_n+b.game_n,'Report'):'',why,'flex:none')}</div></div>`;
}
function p2Crashes(v){
  const all=v.crash_list||[], f=p2CrashOf, L=f?all.filter(c=>c.exception===f.exc):all, ref=v.last||'';
  if(!all.length) return secBox('Every Crash','',p2Empty('No Crash in This Period'),'flex:1');
  const many=a=>a.reduce((n,c)=>n+(c.loop&&c.loop.length>1?c.loop.length:1),0), kinds=[...new Set(all.map(c=>c.exception))].map(e=>[e,many(all.filter(c=>c.exception===e))]).sort((a,b)=>b[1]-a[1]);
  const seg=`<div class="s-seg s">${[[null,'All',many(all)]].concat(kinds.map(([e,n])=>[e,p2Fault(e).n,n])).map(([e,t,n])=>`<button type="button" data-p2crash="${e?attrEsc(JSON.stringify({exc:e})):''}" class="${(f?f.exc:null)===e?'on':''}">${t} ${fmt(n)}</button>`).join('')}</div>`;
  const rows=L.map(c=>{ const k=p2Fault(c.exception); return [`${p2When(c)}<span class="s-m">${p2Year(c.date||c.at,ref)}</span>`,`<b>${k.n}</b>`,esc(p2CrashWhere(c))||'<span class="s-m">Unknown</span>',`<span class="s-m">${esc(p2CrashNote(c))}</span>`,typeof c.into_s==='number'?fmtInto(c.into_s):'',k.yours?'<span class="s-warn">Yours to Fix</span>':'<span class="s-m">Not Yours to Fix</span>']; });
  return `<section class="s-sec" style="flex:1"><div class="s-hd" style="height:2.6rem"><h2>Every Crash</h2>${seg}</div><div class="s-bd"><div class="s-scroll" style="flex:1">${p2Table([['Date','11rem'],['What','13rem'],['Where',''],['Detail','17rem'],['After','6.5rem',1],['','10rem',1]],rows,'--h:2.15rem')}</div></div></section>`;
}
// an episode the log shows now and then: how often, and each month's rate per 10 h
function p2Episodes(e,none){
  if(!e) return p2Empty(none);
  const T=e.trend||[], lab=k=>MON[k.slice(5)-1];
  return p2Kp([[e.n,e.n===1?'Time':'Times',`in ${p2Sess(e.sessions)}, ${e.session_pct} %`],[e.per10h!=null?e.per10h.toFixed(2):null,'Per 10 h'],e.last&&[dayShort(e.last),'Last Time',e.last.slice(11,16),(e.recent||[]).slice(0,8).map(t=>`${dayShort(t)}, ${t.slice(11,16)}`).join('\n')]],'sm','margin-bottom:.7rem')+(T.length>1?colsHtml(T.map(([k,r])=>[lab(k),r,1,T.length>16?'':r?r.toFixed(1):'0']),{k:3,h:1.2}):'');
}
function p2Conn(v){
  const s=v.servers, top=s&&s.regions[0];
  const srv=s?p2Kp([[esc(top?top[0]:'Unknown'),'Main Region'],[s.shards,'Servers',`${fmt(s.joins)} Joins, ${p2Sess(s.sessions)}`],[s.hops,'Server Changes'],[s.hop_pct+' %','Sessions With One',`${fmt(s.hop_sessions)} of ${fmt(s.sessions)}`]],'sm','margin-bottom:.9rem')+p2Split(s.regions.map(([k,n])=>[esc(k),n])):p2Empty('Server Joins Are Logged From June 2025');
  return `<div class="s-grid s-fill s-dn" style="grid-template-columns:minmax(0,1fr) minmax(0,1fr);grid-template-rows:minmax(0,1.25fr) minmax(0,1fr)">${secBox('Back to the Menu','Server Drops and Exits, per 10 h',p2Episodes(v.boots,'Never Back to the Menu in This Period'))}${secBox('Lost Player','No Body, Nothing Responds, per 10 h',p2Episodes(v.soft,'Never Lost in This Period'))}${secBox('Servers','Joins by Region',srv)}${secBox('Sessions With a Server Change','% by Patch',p2ByPatch(p=>p.servers&&{value:p.servers.hop_pct,disp:p.servers.hop_pct+' %',n:p.servers.sessions},10))}</div>`;
}
// how each server ran, from the recordings. Slow: under 15 FPS, it runs at 30
const P2_SLOW=15;
function p2Srv(){
  const L=(csrOf().servers||[]).filter(r=>inScope(r[1])), long=L.filter(r=>r[4]>=300);
  if(!L.length) return p2TlmOff('Shows With Game Telemetry Debug Info On in the Game');
  const by={}; L.forEach(r=>{ const g=by[r[2]]=by[r[2]]||{s:0,f:0,w:0,p:0,q:0}; g.s+=r[4]; g.f+=r[5]*r[4]; g.w+=r[7]*r[4]; if(r[8]!=null){ g.p+=r[8]*r[4]; g.q+=r[4]; } });
  const R=Object.entries(by).sort((a,b)=>b[1].s-a[1].s).slice(0,4), hrsOf=s=>s<3570?plural(Math.max(1,Math.round(s/60)),'Minute'):plural(Math.round(s/3600),'Hour'), dur=s=>{ const m=Math.round(s/60); return m<60?`${m} min`:`${Math.floor(m/60)} h ${m%60} min`; };
  const head=R.map(([k,g])=>`<div class="s-plate p2-reg"><div style="min-width:0"><h2 class="s-cutoff">${esc(k)}</h2><span class="s-m">${hrsOf(g.s)}</span></div>${[[(g.f/g.s).toFixed(1),'Server FPS'],[Math.round(g.w/g.s)+' %','Slow'],[g.q?Math.round(g.p/g.q)+' ms':'\u2013','Ping']].map(([a,b])=>`<div><b>${a}</b><span class="s-m">${b}</span></div>`).join('')}</div>`).join('');
  const line=a=>{ const w=300,h=26,n=Math.max(1,a.length-1),y=v=>(h-1-Math.min(30,v)/30*(h-2)).toFixed(1); return `<svg class="p2-ln" viewBox="0 0 ${w} ${h}" preserveAspectRatio="none" aria-hidden="true"><path class="g" d="M0 ${y(P2_SLOW)}H${w}"/><path d="${a.length>1?a.map((v,i)=>`${i?'L':'M'}${(i/n*w).toFixed(1)} ${y(v)}`).join(''):`M0 ${y(a[0]||0)}H${w}`}"/></svg>`; };
  const at=t=>`${dayShort(t.slice(0,10))}, ${t.slice(11,16)}`, col=v=>v>=25?'s-ok':v<P2_SLOW?'s-bad':'';
  const rows=long.map(r=>[at(r[0]),esc(r[2]),r[3],dur(r[4]),line(r[13]),`<b class="${col(r[5])}">${r[5].toFixed(1)}</b>`,r[6].toFixed(1),`${r[7]} %`,r[8]==null?'\u2013':`${r[8]} ms`,r[10]==null?'\u2013':r[10]]);
  return `<div class="p2-regs" style="--n:${R.length}">${head}</div>`+secBox('Your Servers',`Slow Is Under ${P2_SLOW} FPS`,rows.length?`<div class="s-scroll" style="flex:1">${p2Table([['Date','8.4rem'],['Region','6rem'],['Shard','3.6rem'],['Time On It','7rem',1],['<span class="pl">Server FPS Over Time</span>',''],['Average','5rem',1],['Lowest','4.6rem',1],['Slow','4.2rem',1],['Ping','4.8rem',1],['Your FPS','5rem',1]],rows,'min-width:60rem')}</div>`:p2Empty('Shows After Five Minutes on a Server'),'flex:1;min-height:0');
}
const p2Full=p=>p>=100?'s-bad':p>=80?'s-warn':'';
function p2Inv(v){
  const i=v.inventory; if(!i) return p2Empty('Shows After Items Move in Your Home Inventory');
  const h=i.home, rq=i.req, hd=i.hard||[0], pt=h&&h.partial, S=(h&&h.series||[]).slice(-60), every=Math.max(1,Math.ceil(S.length/9)), sorts=h?h.sorts||[0,0]:[0,0];
  const lead=`<div class="s-plate p2-lead" style="display:grid;grid-template-columns:auto minmax(0,1fr);gap:3rem;align-items:center">${h?`<div class="p2-kp big"><div><b class="${p2Full(h.pct)}">${Math.round(h.pct)} %</b><span>Home Inventory Full</span><i>${fmt(h.used)} of ${fmt(h.cap)} SCU, ${esc(h.name)}${h.date?', '+dayShort(h.date):''}</i></div></div>`:p2Kp([[null,'Home Inventory Full','Not Read Yet']],'big')}`+
    p2Kp([[sorts[1],'Failed Sorts',`${fmt(sorts[0])} Worked`],[hd[0],'Dropped Over 1 MB',hd[1]?`Last ${dayShort(hd[1])}`:''],rq&&[`${fmt(rq.kb)} KB`,'Largest Request',`${Math.round(rq.pct)} % of 1 MB${rq.date?', '+dayShort(rq.date):''}`],pt&&[pt[0],'Partial Loads',pt[0]?`Last ${dayShort(pt[2])}`:`None in ${p2Sess(pt[1])}`],i.rewards&&[i.rewards,'Reward Items'],h&&h.latest&&[`${fmt(h.latest.used)} SCU`,'Loaded Last Time',h.latest.date?dayShort(h.latest.date):'']],'wide')+'</div>';
  const cols=S.length?colsHtml(S.map(([d,p,u,part],k)=>[k%every===0&&d?`<span style="position:relative;left:.2rem">${dayShort(d)}</span>`:'',p,!part,'']),{k:4,h:1.1}):p2Empty('Shows After Items Move in Your Home Inventory');
  return lead+`<div class="s-grid s-fill" style="grid-template-columns:minmax(0,1.7fr) minmax(0,1fr)">${secBox('Home Inventory by Session',S.some(x=>x[3])?'% Full, Partial Loads Gray':'% Full',`<div class="p2-thin" style="display:flex;flex:1;min-height:0">${cols}</div>`)}${secBox('Other Places','% Full',p2Bars((i.others||[]).map(([n,p,d])=>({n,v:p,d:`<span class="${p2Full(p)}">${p>=1?Math.round(p):p} %</span>`,p:p2Place(n),t:d?dayLong(d):''})),{w:'12rem',max:Math.max(100,...(i.others||[]).map(x=>x[1])),none:'No Other Inventory Read'}))}</div>`;
}

// ==== your machine ====
const p2Cpu=s=>(s||'').replace(/\((R|TM)\)/g,'').replace(/^(AMD|Intel)\s+/,'').replace(/\s+(\d+-Core )?Processor$/,'').replace(/\s+w\/.*$/,''), p2Gpu=s=>(s||'').replace(/^(NVIDIA|AMD)\s+/,'').replace(/\((R|TM)\)/g,'');
// Windows writes NVIDIA's 621.47 as 32.00.16.2147
function p2Drv(d,gpu){ const m=/^\d\d\.\d+\.\d+\.\d+$/.test(d||'')&&/NVIDIA|GeForce/i.test(gpu||'')?d.split('.').slice(2).join('').slice(-5):null; return m?`${+m.slice(0,3)}.${m.slice(3)}`:(d||'').replace(/(\.0)+$/,''); }
function secSystem(v){ p2Page('system','Your Machine',[['machine','Machine',()=>p2Machine(v)],['speed','Performance',()=>p2Speed(v)],['settings','Game Settings',()=>p2Settings(v)]],{done(k){ if(k==='settings') p2SetWire(); const b=$('#shareCopy'); if(b) b.onclick=()=>copyText($('#shareTxt').value,ok=>{ b.textContent=ok?'Copied':'Not Copied'; setTimeout(()=>{ b.textContent='Copy'; },2000); }); }}); }
function p2Machine(v){
  const r=v.rig||{}, R=Object.entries(v.renderer||{}).sort((a,b)=>b[1]-a[1]), rt=R.reduce((a,x)=>a+x[1],0), none='<span class="s-m">Not Recorded</span>', pi=v.perf_index;
  const big=(t,n,s)=>`<div style="min-width:0"><span class="s-m">${t}</span><div class="s-cutoff" style="font-size:1.6rem;line-height:1.3;font-weight:var(--w-strong)" title="${attrEsc(n||'')}">${n?esc(n):none}</div><span class="s-m">${s||'&nbsp;'}</span></div>`;
  const lead=`<div class="s-plate p2-lead" style="display:grid;grid-template-columns:1.25fr 1.1fr .7fr;gap:2rem">${big('Graphics',p2Gpu(r.gpu),gbz(r.vram_mb)?`${gbz(r.vram_mb)} Video Memory`:'')}${big('Processor',p2Cpu(r.cpu),r.cores?`${fmt(r.cores)} Logical Cores`:'')}${big('Memory',gbz(r.ram_mb,4),r.ram_free_mb?`${gbOf(r.ram_free_mb)} Free at Launch`:'')}</div>`;
  const win=r.os_build?r.os_build.replace(/^10\.0\.(\d+)$/,(m,b)=>`${+b>=22000?11:10}, Build ${b}`):null;
  const facts=`<div class="s-plate" style="padding:.35rem 1.3rem;flex:none">${p2Facts([['Display Mode',r.res?esc(r.res.replace('x',' x ')):none],['Renderer',R.length?R.map(([k,n])=>`${esc(k)}${R.length>1?` ${Math.round(100*n/rt)} %`:''}`).join(', '):r.api?esc(r.api):none],['GPU Driver',r.driver?esc(p2Drv(r.driver,r.gpu)):none],['Windows',win?esc(win):none],['DLSS',r.dlss?esc(r.dlss):none],['Benchmarked Launches',pi?pi.n:none]],3)}</div>`;
  const C=(v.rig_changes||[]).slice().reverse(), D=(v.drivers||[]).slice().reverse(), day=(d,p)=>`<span class="s-m">${dayLong(d)}</span>`;
  const what=(w,s)=>w.length>=3?`${p2Cpu(s.cpu)}, ${p2Gpu(s.gpu)}`:w.map(x=>capWords(x)).join(', '), now=(w,s)=>w.map(x=>({'Resolution':s.res,'System memory':gbz(s.ram_mb,4),'Video memory':gbz(s.vram_mb),'Processor':p2Cpu(s.cpu),'Graphics card':p2Gpu(s.gpu)}[x]||(s.os_build||'').replace(/^10\.0\./,''))).filter(Boolean).slice(0,1);
  const changes=C.length?`<div class="s-scroll" style="flex:1">${p2Table([['Date','8rem'],['What',''],['Now','11rem',1]],C.map(([d,w,s])=>[day(d),`<span title="${attrEsc(w.join(', '))}">${esc(what(w,s))}</span>`,esc(w.length>=3?[gbz(s.ram_mb,4),s.res].filter(Boolean).join(', '):now(w,s).join(', ')).replace(/(\d)x(\d)/,'$1 x $2')]))}</div>`:p2Empty('No Change Seen');
  const drv=D.length?`<div class="s-scroll" style="flex:1">${p2Table([['Since','8rem'],['Driver',''],['Renderer','7rem'],['Sessions','6rem',1]],D.map(([a,d,f,l,n])=>[day(f),esc(p2Drv(d,/^3\d\./.test(d)?r.gpu:'')),`<span class="s-m">${esc(a)}</span>`,fmt(n)]))}</div>`:p2Empty('No Driver Seen');
  return lead+facts+`<div class="s-grid s-fill" style="grid-template-columns:minmax(0,1.2fr) minmax(0,1fr)">${secBox('Changes',C.length?fmt(C.length):'',changes)}${secBox('GPU Drivers',D.length?fmt(D.length):'',drv)}</div>`+
    secBox('Share Your Setup','Nothing Is Uploaded',`<div style="display:flex;gap:1rem;align-items:stretch"><textarea class="s-inp" id="shareTxt" readonly aria-label="Your Setup as Text" style="flex:1;height:5.4rem;padding:.5rem .8rem;resize:none;font-size:.88rem;line-height:1.35">${esc(shareText(v))}</textarea><button type="button" class="s-btn p" id="shareCopy" style="align-self:center">Copy</button></div>`,'flex:none');
}
function p2Speed(v){
  const f=v.fps, l=v.loading, pi=v.perf_index;
  const lead=`<div class="s-plate p2-lead">${p2Kp([f?[f.avg,'FPS on Average',`Median ${f.median}, ${f.min} to ${f.max}, ${p2Sess(f.n)}`]:[null,'FPS on Average','Not Logged in This Period'],f&&[f.ms+' ms','Per Frame'],f&&[f.hitch+' %','Frames Over 50 ms'],pi&&[pi.gpu,'Hardware Score, GPU',`${pi.gpu_min} to ${pi.gpu_max}`],pi&&[pi.cpu,'Hardware Score, CPU',`${pi.cpu_min} to ${pi.cpu_max}`]],'wide')}</div>`;
  const s=l&&l.slowest, load=l?p2Kp([[p2Dur(l.median),'Into the Universe, Typical',`${plural(l.n,'Screen')}, 9 of 10 Under ${p2Dur(l.p90)}`],[p2Dur(l.login_med),'Launch to Login',l.login_n?`Typical, ${plural(l.login_n,'Launch').replace('Launchs','Launches')}`:''],s&&[p2Dur(s[0]),'Slowest',`${esc(s[2])}${s[1]?', '+dayLong(s[1]):''}`],[`${(l.total_s/3600).toFixed(1)} h`,'On Loading Screens','All Destinations'],[l.hung||0,'Hung','Over 15 min']],'wide'):p2Empty('No Loading Screen in This Period','min-height:4rem');
  return lead+secBox('Loading Screens','',load,'flex:none')+`<div class="s-grid s-fill" style="grid-template-columns:repeat(3,minmax(0,1fr))">${secBox('Load by Destination','Seconds, Typical',p2Bars(l?l.by_dest.map(([k,n,m])=>({n:k,v:m,d:`${Math.round(m)} s`,t:plural(n,'Load')})):[],{w:'10rem'}).replace('p2-bars','p2-bars p2-tall'))}`+
    secBox('Load by Patch','Seconds, Typical',p2ByPatch(p=>p.loading&&{value:p.loading.median||0,disp:Math.round(p.loading.median||0),n:p.loading.n},10,'Not Enough Loads Yet'))+secBox('Hardware Score by Patch','GPU',p2ByPatch(p=>p.perf_index&&{value:p.perf_index.gpu,disp:Math.round(p.perf_index.gpu),n:p.perf_index.n},1,'No Benchmark Yet'))+'</div>';
}
// what the log and the profile show about the setup: [name, good?, what it is]
function p2Checks(r,st){
  const g=r.ram_mb?Math.ceil(r.ram_mb/4096)*4:0, vr=r.vram_mb?r.vram_mb/1024:0, out=[];
  if(r.gpu) out.push(r.gpu_better?['Graphics Card',0,`Runs on ${p2Gpu(r.gpu)}. ${p2Gpu(r.gpu_better)} is idle. Set Star Citizen to High Performance in the Windows graphics settings.`]:['Graphics Card',1,p2Gpu(r.gpu)]);
  if(g) out.push(['Memory',g>=32,g>=32?`${g} GB`:g>=16?`${g} GB. Star Citizen recommends 32 GB.`:`${g} GB. Star Citizen needs 16 GB.`]);
  if(vr&&!r.gpu_better) out.push(['Video Memory',vr>=7.5,vr>=7.5?gbz(r.vram_mb):`${gbz(r.vram_mb)}. Star Citizen recommends 8 GB. Lower the textures.`]);
  if(st&&st.Upscaling!==undefined&&/available/i.test(r.dlss||'')) out.push(['Upscaling',st.Upscaling!=='0',st.Upscaling!=='0'?'On':'Off. Your card has DLSS.']);
  if(st&&st.AutoDetect!==undefined) out.push(['Auto-Detect',1,st.AutoDetect==='1'?'On. The game picked these settings itself.':'Off']);
  if(r.api) out.push(['Renderer',1,r.api]);
  return out;
}
const p2SetName=k=>({SysSpec:'Overall Quality',SysSpec_TextureQuality:'Textures',SysSpec_ObjectViewDistance:'View Distance',SysSpec_PlanetVolumetricClouds:'Planet Clouds',SysSpec_WaterSim:'Water',SysSpec_Shading:'Shaders',UpscalingTechnique:'Technique',UpscalingModel:'Model',AutoDetect:'Auto-Detect'}[k]||capWords(_setName(k)));
function p2Settings(v){
  const st=(C()||{}).settings, r=v.rig||{}, K=p2Checks(r,st), bad=K.filter(k=>!k[1]).length, can=SERVED&&st, cur=st&&st.SysSpec!==undefined?+st.SysSpec:null;
  const mark=ok=>ok?'<svg viewBox="0 0 16 16"><path d="M2 8.5l4 4 8-9" fill="none" style="stroke:var(--ok)" stroke-width="2.2"/></svg>':'<svg viewBox="0 0 16 16"><path d="M8 2l7 12H1zM8 6.5v3.5M8 11.7v.8" fill="none" style="stroke:var(--warn)" stroke-width="1.6"/></svg>';
  const check=secBox('Check',K.length?bad?`${fmt(K.length-bad)} Good, ${fmt(bad)} to Look At`:'All Good':'',K.map(([n,ok,d])=>`<div class="p2-chk">${mark(ok)}<div><b>${n}</b><div class="s-m">${esc(d)}</div></div></div>`).join('')||p2Empty('Shows After the First Session'),'flex:1');
  const row=(t,b)=>`<div style="display:flex;justify-content:space-between;align-items:center;gap:1rem"><span>${t}</span><span style="display:flex;gap:.5rem">${b}</span></div>`, act=(k,val,t)=>`<button type="button" class="s-btn s" data-p2act="${k}" data-v="${val}">${t}</button>`;
  const edit=secBox('Change Settings',can?'Close Star Citizen First':'',can?`<div style="display:grid;gap:.6rem">${row(`Auto-Detect Is ${st.AutoDetect==='1'?'On':'Off'}`,act('AutoDetect',1,st.AutoDetect==='1'?'Run Again':'Turn On'))}${cur?row(`Overall Quality, ${esc(specTier(cur)||cur)}`,(cur>1?act('SysSpec',cur-1,specTier(cur-1)):'')+(cur<5?act('SysSpec',cur+1,specTier(cur+1)):'')):''}`+
      (st._csr_prev?row(`<span class="s-m">Undo Point ${esc(st._csr_prev)}</span>`,'<button type="button" class="s-btn s" data-p2undo="prev">Undo Last Change</button>'):'')+(st._csr_original?row(`<span class="s-m">Original From ${esc(st._csr_original)}</span>`,'<button type="button" class="s-btn s" data-p2undo="original">Restore Original</button>'):'')+'</div><div id="setMsg" class="s-m" style="min-height:1.2rem;margin-top:.5rem"></div>':p2Empty(st?'Open CSR as an App to Change Settings':'No Star Citizen Profile Found','min-height:4rem'),'flex:none');
  const lv=(k,val)=>{ const n=parseInt(val,10), o=_setOpts(k), i=o.indexOf(n)+1||o.filter(x=>x<=n).length; return isNaN(n)?'':`<span class="p2-lv" title="${esc(setTier(k,val)||'')}">${o.map((_,j)=>`<i class="${j<i?'o':''}"></i>`).join('')}</span>`; };
  let now=p2Empty('No Star Citizen Profile Found');
  if(st){ const txt=[['AutoDetect',_ONOFF],['MotionBlur',_YESNO],['Upscaling',x=>(_ENUM.Upscaling[x]||x).replace(' (66%)',', 66 %')],['UpscalingTechnique',x=>(_ENUM.UpscalingTechnique[x]||x).replace(/^NVidia /,'')],['UpscalingModel',x=>_ENUM.UpscalingModel[x]||x]].filter(([k])=>st[k]!==undefined).map(([k,f])=>[p2SetName(k),esc(f(st[k]))]);
    if(st.Width&&st.Height) txt.push(['Resolution',`${esc(st.Width)} x ${esc(st.Height)}`]);
    const lev=Object.keys(st).filter(k=>/^SysSpec/.test(k)).sort((a,b)=>(a==='SysSpec'?-1:b==='SysSpec'?1:0)||p2SetName(a).localeCompare(p2SetName(b))).map(k=>[p2SetName(k),`<span style="display:flex;align-items:center;gap:.7rem">${esc(setTier(k,st[k])||st[k])}${lv(k,st[k])}</span>`]);
    now=p2Facts(txt.concat(lev),2,'fill'); }
  return `<div class="s-grid s-fill" style="grid-template-columns:minmax(0,1fr) minmax(0,1.7fr)"><div class="s-col">${check}${edit}</div>${secBox('Current Graphics Settings','From Your Profile',now)}</div>`;
}
// every write asks first. The server keeps an undo copy
function p2SetWire(){
  const msg=(t,bad)=>{ const e=$('#setMsg'); if(e){ e.textContent=t; e.className=bad?'s-bad':'s-m'; } };
  const send=(b,url,body,busy)=>{ b.disabled=true; msg(busy); fetch(url,{method:'POST',body:JSON.stringify(Object.assign({channel:currentChannel},body))}).then(r=>r.json()).then(j=>{ msg(j.ok?`${j.msg||'Done'}. Restart Star Citizen to see it.`.replace('..','.'):j.error||j.msg||'Not changed.',!j.ok); if(j.ok) setTimeout(()=>location.reload(),1500); else b.disabled=false; }).catch(()=>{ msg('CSR is not running.',true); b.disabled=false; }); };
  $('#content').querySelectorAll('[data-p2act]').forEach(b=>b.onclick=()=>sureAsk({t:'Change Game Settings?',n:`${p2SetName(b.dataset.p2act)}: ${b.textContent}`,go:'Change'},()=>send(b,'/api/settings-apply',{changes:{[b.dataset.p2act]:+b.dataset.v}},'Changing')));
  $('#content').querySelectorAll('[data-p2undo]').forEach(b=>b.onclick=()=>sureAsk({t:b.textContent+'?',n:(b.closest('div').querySelector('.s-m')||b).textContent,b:'The current settings are replaced.',go:b.dataset.p2undo==='prev'?'Undo':'Restore'},()=>send(b,'/api/settings-revert',{which:b.dataset.p2undo},'Restoring')));
}

// ==== orgs & profile ====
function secOrgs(v){
  const p=A().profile, O=A().orgs||[], acc=C().accounts||[], main=O.filter(o=>o.kind==='main').length, clean=s=>String(s||'').replace(/\s+/g,' ').replace(/\s+,/g,',').trim(), T=A().career||{};
  const when=s=>{ const m=/^([A-Za-z]{3})[a-z]*\.?\s+(\d{1,2}),?\s+(\d{4})$/.exec(clean(s)); return m?`${m[1]} ${m[2]}, ${m[3]}`:clean(s); };
  const lead=p?`<div class="s-plate p2-lead" style="display:grid;grid-template-columns:12rem minmax(0,1fr);gap:2rem;align-items:center"><span class="s-slot" style="height:12rem">${p.avatar?`<img src="${p.avatar}" alt="" style="width:100%;height:100%;object-fit:cover;display:block">`:picHtml('item','',{sil:'helmet'})}</span><div style="min-width:0"><div style="display:flex;justify-content:space-between;align-items:center;gap:1rem"><div class="s-cutoff" style="font-size:2.7rem;line-height:1.15;font-weight:var(--w-strong)">${esc(p.handle)}</div><a class="s-btn" target="_blank" rel="noopener" href="${citizenURL(p.handle)}">Profile on RSI</a></div>`+
      `<div class="s-m" style="font-size:1.05rem;margin-bottom:.8rem">${p.org_name?`${esc(p.org_name)}${p.org_rank?', '+esc(p.org_rank):''}`:'No Main Org'}</div>${p2Facts([['Citizen Record',esc(p.record||'Not Public')],['Rank',esc(clean(p.rank)||'Not Public')],['Enlisted',esc(when(p.enlisted)||'Not Public')],['Fluency',esc(clean(p.fluency)||'Not Public')],['Location',esc(clean(p.location)||'Not Shared')],['Orgs',O.length]],2)}</div></div>`
    :`<div class="s-plate p2-lead" style="display:flex;justify-content:space-between;align-items:center"><div><div style="font-size:2rem;font-weight:var(--w-strong)">${esc(currentAccount||'')}</div><span class="s-m">No RSI Profile Loaded Yet</span></div><a class="s-btn" target="_blank" rel="noopener" href="${citizenURL(currentAccount)}">Profile on RSI</a></div>`;
  const card=o=>{ const open=o.sid&&o.sid!=='REDACTED', facts=[o.members&&['Members',esc(fmt(+String(o.members).replace(/,/g,'')||0))],o.rank&&['Your Rank',esc(o.rank)],o.type&&['Type',esc(o.type)],o.commitment&&['Commitment',esc(o.commitment)],(o.does||[]).length&&['Activity',esc(o.does.join(', '))]].filter(Boolean);
    return `<div class="s-plate p2-org"><span class="s-slot">${o.logo?`<img src="${o.logo}" alt="">`:`<b>${esc(open?o.sid.slice(0,3):'?')}</b>`}</span><div style="min-width:0"><b class="s-cutoff nm">${open?`<a target="_blank" rel="noopener" href="${orgURL(o.sid)}">${esc(o.name||o.sid)}</a>`:'Hidden Org'}</b><span class="s-m">${o.kind==='main'?'Main Org':'Affiliate'}${open?`, ${esc(o.sid)}`:', Hidden on RSI'}</span></div><div class="ft">${facts.length?p2Facts(facts,2):''}${o.history?`<p class="s-m">${esc(o.history)}</p>`:''}</div></div>`; };
  const orgs=O.length?`<div class="p2-orgs">${O.map(card).join('')}</div>`:p2Empty('No Public Orgs');
  const party=T.party||{}, crew=(T.crew_pilots||[]).map(([n,s,j])=>({n,v:s,d:`${fmt(s)} <small>${plural(j,'Jump')}</small>`,href:citizenURL(n)}));
  const mates=secBox('Players You Flew With',party.hours?`${p2Hours(party.hours)} in a Party`:'All Time',p2Bars(crew,{w:'11rem',none:'No Flight With Another Pilot Yet'}));
  const rows=acc.map(a=>{ const n=typeof a==='string'?a:a.handle||a[0], q=((C().acct[n]||{}).career)||{}; return [n===currentAccount?`<b>${esc(n)}</b>`:esc(n),q.hours!=null?p2Hours(q.hours):'',fmt(q.sessions||0),`<span class="s-m">${q.first?dayLong(q.first):''}</span>`,`<span class="s-m">${q.last?dayLong(q.last):''}</span>`]; });
  const mine=secBox('Your Accounts',esc(CHAN_LABEL[currentChannel]||currentChannel||''),p2Table([['Account',''],['Hours','5rem',1],['Sessions','5.4rem',1],['First Session','8rem',1],['Last Session','8rem',1]],rows));
  p2Page('orgs','Orgs &amp; Profile',`${lead}<section class="s-sec" style="flex:none"><div class="s-hd"><h2>Orgs</h2><span>${O.length?`${main?'1 Main':'No Main'}, ${plural(O.length-main,'Affiliate')}`:''}</span></div><div class="s-bd">${orgs}</div></section><div class="s-grid s-fill" style="grid-template-columns:minmax(0,1fr) minmax(0,1.15fr)">${mates}${mine}</div>`,{noScope:1,rt:'Public on RSI'});
}

// ==== legacy combat ====
// a tab of Combat since beta.50, gotoSec('legacy') still leads there
const p2Venue=()=>`<div class="s-seg" role="group" aria-label="Game Mode">${[['pu','Persistent Universe'],['ac','Arena Commander']].map(([k,t])=>{ const on=(p2TabOf.legacy==='ac'?'ac':'pu')===k; return `<button type="button" data-p2venue="${k}" aria-pressed="${on}" class="${on?'on':''}">${t}</button>`; }).join('')}</div>`;
document.addEventListener('click',e=>{ const b=e.target.closest('[data-p2venue]'); if(!b) return; const k=b.dataset.p2venue; p2SetTab('legacy',k); redraw(); const n=$(`[data-p2venue="${k}"]`); if(n) n.focus({preventScroll:true}); });
function p2Legacy(L){
  if(!L||!L.has_data) return p2Empty('Kills Were Logged up to 4.3. Pick an Older Patch or All Time.');
  const s=L.ship, f=L.fps, box=(t,a)=>`<div style="min-width:0"><h2 style="margin-bottom:.7rem">${t}</h2>${p2Kp(a,'g')}</div>`, item=(n,x)=>p2ItemRow(n,x), who=(n,x)=>({n,v:x,href:citizenURL(n)}), none='None in This Period';
  return `<div class="s-plate p2-lead" style="display:grid;grid-template-columns:minmax(0,1fr) minmax(0,1fr);gap:2.4rem">${box('In Ships',[[s.kill_pvp,'PvP Kills'],[s.death_pvp,'PvP Deaths'],[s.pvp_kd,'PvP K/D'],[s.kill_pve,'PvE Kills'],[L.veh_kills,'Ships Destroyed'],[L.ram_kills,'Ram Kills']])}${box('On Foot',[[f.kill_pvp,'PvP Kills'],[f.death_pvp,'PvP Deaths'],[f.pvp_kd,'PvP K/D'],[f.kill_pve,'PvE Kills'],[L.suicide,'Suicides']])}</div>`+
    `<div class="s-grid s-dn" style="grid-template-columns:repeat(3,minmax(0,1fr));flex:1.35">${secBox('Deadliest Ship Weapons','Kills',p2Bars(L.top_weapons_ship.map(x=>item(...x)),{w:'11rem',none}))}${secBox('Deadliest Guns','Kills',p2Bars(L.top_weapons_fps.map(x=>item(...x)),{w:'11rem',none}))}${secBox('Ships You Rammed With','Kills',p2Bars(L.top_ram_ships.map(x=>p2ShipRow(...x)),{w:'10rem',none}))}</div>`+
    `<div class="s-grid s-dn" style="grid-template-columns:minmax(0,1fr) minmax(0,1fr);flex:1">${secBox('Players You Killed Most','PvP',p2Bars(L.top_killed.map(x=>who(...x)),{w:'12rem',none}))}${secBox('Players Who Killed You Most','PvP',p2Bars(L.top_killedby.map(x=>who(...x)),{w:'12rem',none}))}</div><span class="s-m" style="font-size:.86rem">4.3 and Older. The Game Stopped Logging Kills With 4.4.</span>`;
}
"""
