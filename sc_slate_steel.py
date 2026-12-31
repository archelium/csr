"""Kestrel's look around MAIN: gray steel for the frame, the other pages, popups and full-screen cards.
recolor() turns the interface teal of the older parts into steel gray. Red, amber, green, blue and violet keep their meaning."""
import colorsys
import re

# interface colors with a fixed partner, everything else teal goes by its lightness
FIXED = {"5bd1e6": "d6dfe8", "2c9fb5": "8d98a3", "bfeaf3": "cdd5dd", "6fb8c8": "98a3ae", "3f6b78": "7a858f", "1f4c5e": "2b323a",
         "eafcff": "f6f8fa", "ff5468": "ff4d5c", "5be69a": "4fe08f", "9d8cff": "a48bff", "b58cff": "a48bff", "7ff0d8": "e3e8ed",
         "4f6f78": "7a858f", "5f8a96": "98a3ae", "8cc9d6": "aab4be"}
# logo, shields, water, planets
KEEP = {"4fb3c8", "5aa0ff", "3f8fa0", "2a6c7a", "7fc0ff", "8fb4ff", "9fb8d6", "6b8fb5", "9fc6d6"}
_HEX = re.compile(r"(?<![\w&-])#([0-9a-fA-F]{6}|[0-9a-fA-F]{3})(?![\w-])")
_RGB = re.compile(r"(rgba?\()\s*(\d+)\s*,\s*(\d+)\s*,\s*(\d+)")


def _steel(r, g, b):
    h, li, s = colorsys.rgb_to_hls(r / 255, g / 255, b / 255)
    if not 0.44 <= h <= 0.60 or s < 0.12:
        return None
    r, g, b = colorsys.hls_to_rgb(0.585, li * (0.86 if li < 0.3 else 1), min(s, 0.11))
    return round(r * 255), round(g * 255), round(b * 255)


def recolor(text):
    def hexa(m):
        c = m.group(1).lower()
        c = c if len(c) == 6 else "".join(x * 2 for x in c)
        if c in KEEP:
            return m.group(0)
        if c in FIXED:
            return "#" + FIXED[c]
        q = _steel(*(int(c[i:i + 2], 16) for i in (0, 2, 4)))
        return "#%02x%02x%02x" % q if q else m.group(0)

    def rgb(m):
        q = tuple(int(x) for x in m.group(2, 3, 4))
        fix = FIXED.get("%02x%02x%02x" % q) if max(q) < 256 else None
        q2 = tuple(int(fix[i:i + 2], 16) for i in (0, 2, 4)) if fix else _steel(*q)
        return "%s%d,%d,%d" % ((m.group(1),) + q2) if q2 else m.group(0)
    return _RGB.sub(rgb, _HEX.sub(hexa, text))


# the logo as on the Home Screen icon (sc_slate_icon.py)
LOGO = ('<svg viewBox="0 0 90 110" aria-label="Kestrel"><polygon points="45,4 86,58 68,58 45,30 22,58 4,58" fill="#4fb3c8"/>'
        '<polygon points="45,44 70,78 52,78 45,68 38,78 20,78" fill="#c3cdd4"/>'
        '<line x1="45" y1="89" x2="45" y2="103" stroke="#4fb3c8" stroke-width="7" stroke-linecap="round"/></svg>')

STEEL_CSS = r"""
/* ===== steel: the frame of every page. Keys stand out of it (--cap, --caps), readouts are flat wells ===== */
:root{--bg:#050607;--panel:#15191d;--line:#2b323a;--c:#d6dfe8;--c2:#8d98a3;--txt:#cdd5dd;--dim:#98a3ae;--mute:#7a858f;--a:#ffb347;--r:#ff4d5c;--g:#4fe08f;--hi:#f6f8fa;
--ff:"Bahnschrift","DIN Alternate","Helvetica Neue",Arial,sans-serif;--steel:linear-gradient(180deg,#1d2227 0,#15191d 38%,#101316 100%);--edge:inset 0 1px 0 #ffffff24,inset 1px 0 0 #ffffff0a,inset -1px 0 0 #ffffff0a,inset 0 -1px 0 #000,0 0 0 1px #000,0 1px 0 1px #ffffff0b;
--well:inset 0 2px 4px #000,inset 0 0 0 1px #000,0 1px 0 #ffffff1c;--cap:linear-gradient(180deg,#323940 0,#252b31 12%,#1b2025 88%,#14181c 100%);--caps:inset 0 1px 0 #ffffff38,inset 1px 0 0 #ffffff12,inset -1px 0 0 #ffffff0c,inset 0 -2px 1px #00000090,0 0 0 1px #000,0 2px 3px #000;
--lit:linear-gradient(180deg,#f3f7fa,#cdd7e0 40%,#b5c0cb)}
html,body{font-family:var(--ff);background:#050607!important}
/* logo and top bar above, pages left (below when upright), the page in the rest */
#app,#app.phone,#app.portrait,#app.portrait.feedpage,#app.feedpage{display:grid;gap:5px!important;padding:4px!important;background:#050607!important;border-radius:0!important;box-shadow:none!important;border:0!important;box-sizing:border-box}
/* down to the edge on tablets: the home bar lies over the page, its strip stays black otherwise */
#app:not(.phone){margin:var(--sat,env(safe-area-inset-top,0px)) env(safe-area-inset-right,0px) 0 env(safe-area-inset-left,0px);grid-template-columns:88px minmax(0,1fr)!important;grid-template-rows:42px minmax(0,1fr)!important}
#app.portrait:not(.phone){grid-template-columns:minmax(0,1fr)!important;grid-template-rows:42px minmax(0,1fr) 60px!important}#app.wide:not(.phone){grid-template-rows:38px minmax(0,1fr)!important}
#app.phone{grid-template-columns:minmax(0,1fr)!important;grid-template-rows:38px minmax(0,1fr) 52px!important}
#app .threat,#app .threat.hot{display:flex;align-items:center;grid-column:1/-1!important;grid-row:1!important;height:auto!important;margin:0!important;padding:0 7px 0 186px!important;gap:12px;font-size:13px!important;letter-spacing:0!important;color:var(--dim)!important;background:var(--steel)!important;border:0!important;border-radius:7px!important;box-shadow:var(--edge)!important;overflow:hidden}
#app .threat.hot{box-shadow:var(--edge),inset 0 -2px 0 #ff4d5c!important}
#app .brand,#app.portrait .brand,#app:is(.wide,.tall) .brand{display:flex!important;position:absolute;left:4px;top:4px;bottom:auto;width:174px;height:42px;flex-direction:row;align-items:center;gap:9px;padding:0 0 0 15px;box-sizing:border-box;z-index:7;pointer-events:none;box-shadow:1px 0 0 #000,2px 0 0 #ffffff12}
#app.wide .brand{height:38px}#app .brand svg{width:27px;height:33px;opacity:1;filter:drop-shadow(0 1px 0 #000)}#app .brand b{display:block;font-size:15px;line-height:16px;letter-spacing:.2em;color:var(--hi);text-shadow:none}#app .brand i{display:block;font-size:10.5px;line-height:12px;font-weight:600;letter-spacing:.16em;color:var(--dim);text-shadow:none}
#app .threat i,#app .brand i{font-style:normal}#app .threat button{cursor:pointer}#app .threat>span{white-space:nowrap;flex:none}#app .threat .loc{font-size:16px;font-weight:700;color:var(--hi)!important;flex:0 1 auto;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}#app .threat .loc svg.ic{width:16px;height:16px;vertical-align:-3px;margin-right:7px;color:var(--dim)}#app .threat .sep{display:none!important}#app .threat .zn{font-size:12px;font-weight:600;letter-spacing:.05em}#app .threat .sct{font-size:13px;letter-spacing:0;color:var(--txt)}#app .threat .pct i{font-size:12px;letter-spacing:.05em;font-weight:600;color:var(--dim)}#app .threat .pct b{font-size:13.5px}
#app .threat :is(.chip,.k2chip,#k2shc){font:700 12px/16px var(--ff);border-radius:3px!important;padding:3px 9px;letter-spacing:.04em;text-shadow:none!important;height:auto;flex:none}#app .threat :is(.chip,.k2chip).r{color:#fff!important;background:radial-gradient(ellipse at 50% 50%,#f8414f 0,#cf1c2b 50%,#8d0c18 100%)!important;border:0!important;box-shadow:0 0 0 1px #000,0 0 10px 1px #ff3b4a80!important}#app .threat :is(.chip,.k2chip).a{color:#1c1000!important;background:radial-gradient(ellipse at 50% 50%,#ffd488 0,#ffa92e 45%,#b86a08 100%)!important;border:0!important;box-shadow:0 0 0 1px #000,0 0 10px #ffae3a60!important}
#app .threat .bell,#app .threat #sndBtn{height:32px!important;min-width:42px!important;border:0!important;border-radius:5px!important;color:#7f8a95!important;background:var(--cap)!important;box-shadow:var(--caps)!important;position:relative;padding:0 8px!important;gap:6px;display:inline-flex;align-items:center;justify-content:center;flex:none;font:600 13px var(--ff)}#app.wide .threat .bell,#app.wide .threat #sndBtn{height:29px!important}
#app .threat .bell svg,#sndBtn svg{width:18px;height:18px;fill:none;stroke:currentColor;stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round}#app .threat #k2net{display:inline-flex;align-items:center;gap:6px;flex:none}#app .threat #k2net svg.ic{width:16px;height:16px}#app .threat .pct{display:flex;align-items:baseline;gap:5px}#app .threat .bell.scr .led{display:none}#app .threat .bell.scr.on,#app .threat #sndBtn:not(.off){color:#fff!important}#app .threat .bell.scr.on::before,#sndBtn:not(.off):not(.lock)::before{content:"";position:absolute;inset:auto 12px 4px;height:2px;border-radius:1px;background:#f2f7fb;box-shadow:0 0 5px #dfeaf5}#app .threat #sndBtn.lock,#app .threat .bell.scr.wait{color:var(--a)!important}
#app .threat .bell .bb{position:absolute;top:2px;right:3px;min-width:0;height:auto;padding:0;background:none;color:var(--hi);font-size:10.5px;line-height:12px}#app .threat .bell.open{color:#fff!important;background:linear-gradient(180deg,#0a0c0e,#14181c)!important;box-shadow:var(--well)!important}
#airMk{margin-left:auto;width:158px;height:26px}#app.portrait #airMk{width:138px}#app.tall #airMk{width:104px}#app.tall .threat #k2net svg{display:none}#app .threat #k2net{height:32px;min-width:0!important;border:0!important;background:none!important;box-shadow:none!important;margin-left:0!important;padding:0 4px!important;font:600 13px var(--ff);letter-spacing:0;color:var(--dim)!important;font-variant-numeric:tabular-nums}#app .threat #k2net i{font-style:normal;font-size:12px;letter-spacing:.05em}#app .threat #k2net b{font-size:13.5px;color:var(--hi);text-align:left}#app .threat #k2net b.sf{min-width:42px}#app .threat #k2net b.pg{min-width:46px}#app .threat #k2net b.warn{color:var(--a)}#app .threat #k2net b.bad{color:var(--r)}#app .threat #k2net.off::after{display:none}
#app .threat #k2afk{display:inline-flex;align-items:center;padding:0 8px;font:700 11.5px var(--ff);letter-spacing:.06em;cursor:pointer;flex:none;margin-left:0!important;border-radius:3px;height:22px;border:0!important;background:#cdd7e0!important;color:#0b0d10!important}#app .threat #k2afk.bad{background:var(--a)!important}#app .threat #k2afk+#k2net{margin-left:0!important}#app .threat #scrBtn{margin:0 0 0 2px!important}#app .threat :is(#sndBtn,#bellBtn){margin:0 0 0 -7px!important}
#app .bezel,#app.portrait .bezel,#app.phone .bezel{grid-column:1!important;grid-row:2!important;margin:0!important;display:flex!important;flex-direction:column;gap:3px;padding:5px;background:var(--steel);border-radius:7px;box-shadow:var(--edge);min-height:0}
#app.portrait:not(.phone) .bezel{grid-row:3!important;flex-direction:row;padding:4px}#app.phone .bezel{grid-row:3!important;flex-direction:row!important;padding:4px;gap:2px}
#app .osb,#app:not(.phone):not(.portrait) .osb{position:relative;cursor:pointer;flex:0 1 66px;min-height:40px;width:auto;display:flex!important;flex-direction:column!important;align-items:center;justify-content:center;gap:5px!important;padding:0!important;font:600 11px var(--ff)!important;letter-spacing:.07em!important;color:var(--dim)!important;background:none!important;border:0!important;border-radius:5px!important;box-shadow:none!important;text-shadow:none!important;transform:none!important}
#app .osb::after{display:none!important}#app .osb svg.ic{width:21px;height:21px}#app .osb.on{color:#fff!important;background:linear-gradient(180deg,#0a0c0e,#14181c)!important;box-shadow:var(--well)!important}#app .osb.on::before{content:"";position:absolute;left:3px;top:12px;bottom:12px;width:3px;border-radius:2px;background:#f2f7fb;box-shadow:0 0 7px #cfdce8}
#app:is(.portrait,.phone) .osb{flex:1 1 0!important;min-height:0!important;gap:3px!important}#app:is(.portrait,.phone) .osb.on::before{left:28%;right:28%;top:2px;bottom:auto;width:auto;height:3px}#app:is(.portrait,.phone) .osb svg.ic{width:19px;height:19px}#app.phone .osb{font-size:10.5px!important;letter-spacing:.03em!important}#app #moreBtn{display:none!important}
/* every place but a phone: keys over the whole side (upright: the whole width), found without looking. White is where you are */
#app:not(.phone) .bezel{gap:5px;padding:5px}#app:not(.phone) .osb.osb{clip-path:none;flex:1 1 0!important;gap:9px!important;font-size:14px!important;letter-spacing:.05em!important;color:var(--txt)!important;background:var(--cap)!important;box-shadow:var(--caps)!important}#app:not(.phone) .osb.osb svg.ic{width:27px;height:27px}#app:not(.phone) .osb.osb.on{color:#0b0d10!important;background:var(--lit)!important}#app:not(.phone) .osb.osb.on svg.ic{color:#0b0d10}#app:not(.phone) .osb.osb.on::before{display:none}
#app.portrait:not(.phone) .osb.osb{gap:3px!important;font-size:12.5px!important}#app.portrait:not(.phone) .osb.osb svg.ic{width:21px;height:21px}#app:not(.phone) .osb .bdg.bdg{top:6px;right:7px;font-size:13px;line-height:20px;min-width:20px;border-radius:10px;padding:0 5px;letter-spacing:0}#app.portrait:not(.phone) .osb .bdg.bdg{top:3px;right:12%;line-height:17px;min-width:17px;font-size:12px}
#app .osb .bdg{position:absolute;color:#1c1000;font-weight:700;top:3px;right:5px;background:var(--a);border-radius:7px;font-size:10px;line-height:14px;min-width:14px;text-align:center;box-sizing:border-box;padding:0 3px}
#app main{grid-column:2!important;grid-row:2!important;min-width:0;padding:0!important;margin:0!important}#app:is(.portrait,.phone) main{grid-column:1!important}
#app #page-ship.on,#app.phone #page-ship.on{display:block!important;height:100%;padding:0!important;margin:0!important}#m3{display:block;height:100%;touch-action:manipulation}#app main:has(#page-ship.on){overflow:hidden!important}
#app.portrait .threat,#app.portrait .threat.hot{padding-left:160px!important;gap:10px}#app.portrait .brand{width:148px;padding-left:12px;gap:8px}#app.portrait .brand b{font-size:13px}#app.portrait .threat .pct{display:none!important}#app.portrait .threat #k2net i{display:none}
#app.tall .threat,#app.tall .threat.hot{padding-left:54px!important}#app.tall .brand{width:46px}#app.tall .brand span,#app.tall .threat .sct{display:none!important}#app.tall.offs #airMk{width:0}
#app.phone .brand{display:flex!important;width:132px;height:38px;gap:8px;padding-left:10px}#app.phone .brand svg{width:22px;height:27px}#app.phone .brand b{font-size:12px;letter-spacing:.14em}#app.phone .brand i{display:none}#app.phone .threat,#app.phone .threat.hot{padding:0 4px 0 142px!important;gap:7px}#app.phone .threat #k2net{display:none!important}#app.phone .threat .bell{min-width:38px!important}#app.phone .threat #scrBtn{margin-left:auto!important}
#app.phone .threat:has(.chip.r,.chip.a,.k2chip) .clock,#app.portrait .threat:has(.chip,.k2chip,#k2shc) .sct{display:none!important}#app .threat .loc{min-width:52px}#app .threat:has(.k2chip~.k2chip,.k2chip~.chip,.chip~.k2chip) .pct{display:none!important}#app .threat .k2chip{flex:0 1 auto;min-width:44px;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}#airMk,#app .threat :is(.bell,#k2net,#sndBtn){flex:none}
#ticker:empty{display:none!important}#app.tkon .airband:is(.ok,.unk,.hel){visibility:hidden}#ticker{border-radius:4px;background:#07090b;box-shadow:var(--well)}#ticker .tki{font-size:13px}#ticker .tl{font-size:11px;letter-spacing:.08em}
#app.offs .threat :is(.sct,#k2net,#airMk),#app.offs .airband{visibility:hidden!important}#app.offs .threat .sct{display:none}#app .threat .loc.ost{flex:none}#app .threat .loc.ost.r{color:#ff4d5c!important}#app .threat .loc.ost.a{color:#ffb347!important}
/* pages: panels, headings, keys */
#app .panel,#bellPanel{background:var(--steel)!important;border:0!important;border-radius:7px!important;box-shadow:var(--edge)!important}#app .panel::before,#app .panel::after{display:none!important}
#app .page:not(#page-ship).on{padding:0!important;gap:5px!important}#app .page:not(#page-ship) .two{gap:5px!important}#app .ph{font-size:12px;font-weight:600;letter-spacing:.1em;color:var(--dim)}
#app .btn{border:0!important;border-radius:6px!important;background:var(--cap)!important;box-shadow:var(--caps)!important;text-shadow:none!important}#app .btn::after{display:none!important}#app .btn.lit{background:var(--lit)!important;color:#0b0d10!important}#app .btn.lit *{color:#0b0d10!important}
#app :is(.filters button,.sysbtn,.mapmodes button,.mapbtn){border:0!important;border-radius:5px;background:var(--cap)!important;box-shadow:var(--caps);color:var(--txt)!important;font-weight:600}#app :is(.filters button.on,.sysbtn.on,.mapmodes button.on){background:var(--lit)!important;color:#0b0d10!important}#app .filters button.on i{color:#39424b!important}
/* on and off is only shown there: lamps in one dark strip, nothing that looks like a key */
#app #pgroups{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:0 14px;padding:3px 11px;border-radius:5px;background:#07090b;box-shadow:var(--well)}.plm{display:flex;align-items:center;gap:8px;min-width:0;height:31px;font-size:13px;font-weight:600;letter-spacing:.03em;color:var(--dim)}.plm .ic{width:17px;height:17px;flex:none}.plm span{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}.plm b{color:var(--txt)}.plm.gn :is(b,.ic){color:#7df0b0}.plm.gn b{text-shadow:0 0 8px #4fe08f80}
#app .sys{border:0!important;border-radius:5px;clip-path:none!important;background:#07090b!important;box-shadow:var(--well)!important}#app .sys::before,#app .sys::after{display:none!important}#app .sys.warnmin{box-shadow:var(--well),inset 3px 0 0 var(--a)!important}#app .sys.warnmaj{box-shadow:var(--well),inset 3px 0 0 var(--r)!important}#app .sys .st{border:0!important;background:none!important;padding:0!important;font-size:13px;font-weight:700}#app .sys .st.min{color:var(--a)!important}#app .sys .st.maj{color:#ff6a73!important}#app .sys .part{font-size:12px}
#bellPanel{top:46px!important;right:8px!important}
/* popups, WEAPONS and POWER: the deck's keys */
#k2netpop,#k2sndpop,#k2pg,.emenu{background:var(--steel)!important;border:0!important;border-radius:8px!important;box-shadow:var(--edge),0 16px 50px #000!important;font-family:var(--ff)}#k2pg{border-radius:7px!important}
:is(#k2sndpop button,#k2netpop .af button,#k2pg .k,#k2pg .ppk,#k2pg .pvi,#k2pg .px,.sdbtn){border:0!important;border-radius:5px!important;background:var(--cap)!important;box-shadow:var(--caps)!important;color:var(--txt)!important}
:is(#k2sndpop button.on,#k2netpop .af button.on,#k2pg .k.on,#k2pg .ppk.on,#k2pg .pvi.lit){background:var(--lit)!important;color:#0b0d10!important}:is(#k2pg .ppk.on,#k2pg .pvi.lit) *{color:#0b0d10!important}#k2pg .k.cov{box-shadow:var(--caps),inset 0 0 0 1px #6b4f22!important}#k2pg :is(.k,.pvi).open{background:linear-gradient(180deg,#ff4451,#c81a26)!important;color:#fff!important}#k2pg .k.fr.g{color:#7df0b0!important;box-shadow:var(--caps),inset 0 0 0 1px #2f9d63!important}
/* pips in COMBAT VIEW: a tap adds one, a hold fills up. Presets on the left, both in room nothing else uses */
#m3pips{position:absolute;inset:0;pointer-events:none;z-index:3;font-family:var(--ff)}#m3pips .cpv{display:block!important}#m3pips :is(.pvc,.ppk){pointer-events:auto;border:0!important;background:var(--cap)!important;box-shadow:var(--caps)!important;border-radius:5px!important;color:var(--txt)!important;transform:none!important;margin:0!important}
#m3pips .pv{position:absolute;right:14px;bottom:13px;width:228px;height:42px;display:grid;grid-template-columns:none;grid-auto-flow:column;grid-auto-columns:minmax(0,1fr);gap:6px}#m3pips .pvc{display:flex!important;flex-direction:row-reverse;align-items:center;gap:6px!important;padding:0 8px!important;height:42px}#m3pips .pvc svg{width:18px!important;height:15px!important;margin:0!important;flex:none}
#m3pips .pvb{display:flex!important;flex-direction:row!important;flex:1;height:20px;gap:1.5px!important;padding:2px!important;background:#050708!important;border:0!important;border-radius:2px;box-shadow:var(--well)}#m3pips .pvb u,#m3pips .pvb::before{display:none!important}#m3pips .pvb b{flex:1;margin:0!important;height:16px!important;line-height:16px!important;font-size:14px!important}
#m3pips .pps{position:absolute;left:14px;bottom:34px;width:158px;display:grid!important;grid-template-columns:repeat(4,minmax(0,1fr))!important;gap:5px!important}#m3pips .ppk{height:32px!important;padding:4px 5px!important;display:block!important}#m3pips .ppk>b,#m3pips .ppk::before{display:none!important}#m3pips .ppk .m{height:100%;padding:0!important;gap:3px}#m3pips .ppk .m u{height:4px!important;background:#07090b}#m3pips .ppk .m u.f{background:#aab6c1}#m3pips .ppk.on{background:var(--lit)!important}#m3pips .ppk.on .m u{background:#0b0d1026}#m3pips .ppk.on .m u.f{background:#0b0d10}
#m3pips .pph{position:absolute;left:14px;bottom:70px;font-size:0;border:0;margin:0}#m3pips .pph em{display:none}#m3pips .pph em:is(.bad,.ok,.w){display:block;font-size:12px;font-weight:600;letter-spacing:.04em}
.waitp{border:0;border-radius:8px;background:var(--steel);box-shadow:var(--edge),0 16px 50px #000;font-family:var(--ff)}.waitp b{color:var(--hi)}#k2new{background:var(--lit)!important;color:#0b0d10!important;border-radius:6px}
#app .airband{border-radius:3px;font-family:var(--ff);border:0!important;background:#07090b!important;box-shadow:var(--well)!important;color:var(--dim)!important}#app .airband.ok b{color:var(--g)}#app .airband.none.hel{background:#07090b!important;color:var(--dim)!important}#app .airband.none.hel span{color:var(--hi)}#app .airband b{letter-spacing:.05em;font-weight:600}#app .airband.none:not(.hel){background:radial-gradient(ellipse at 50% 50%,#d22433 0,#b81826 50%,#850b16 100%)!important;color:#fff!important}#app .airband.vent{color:var(--a)!important}
/* Master Warning: the deck's own keys, covers and confirm as before */
#k2ma,#k2mb{font-family:var(--ff)}
#k2ma .wk button{position:relative;overflow:hidden;display:grid!important;grid-template-columns:calc(46px*var(--u,1)) minmax(0,1fr);grid-template-rows:1fr 1fr;column-gap:calc(12px*var(--u,1));align-items:center;text-align:left;padding:8px calc(14px*var(--u,1));min-height:58px;border:0!important;border-radius:6px;background:var(--cap)!important;box-shadow:var(--caps)!important;color:#e8edf2!important;font-family:var(--ff)}
#k2ma .wk .wi{grid-row:1/3;width:calc(46px*var(--u,1));height:calc(46px*var(--u,1));display:grid;place-items:center;border-radius:50%;background:#090b0d;box-shadow:var(--well);color:#a9b4bf}#k2ma .wk .wi svg{width:62%;height:62%;fill:none;stroke:currentColor;stroke-width:1.7;stroke-linecap:round;stroke-linejoin:round}#k2ma .wk .wi .bl{fill:currentColor;fill-opacity:.16}
#k2ma .wk span{align-self:end;font-size:calc(15px*var(--u,1));line-height:1.1;font-weight:700;letter-spacing:.03em}#k2ma .wk small{align-self:start;margin:0;font-size:calc(12.5px*var(--u,1));line-height:1.3;color:var(--dim)!important;font-weight:600;letter-spacing:0}#k2ma .wk small:empty{display:none}#k2ma .wk span:has(+small:empty){grid-row:1/3;align-self:center}
#k2ma .wk .g{background:var(--lit)!important;color:#0b0d10!important;box-shadow:inset 0 1px 0 #fff,inset 0 -2px 1px #7f8b9788,0 0 0 1px #000,0 0 14px #cfdce860!important}#k2ma .wk .g small{color:#39424b!important}#k2ma .wk .g .wi{color:#fff}
#k2ma .wk .cv{box-shadow:var(--caps),inset 0 0 0 1px #6b4f22!important}#k2ma .wk .cv::before{content:"";position:absolute;inset:0 0 auto;height:6px;background:repeating-linear-gradient(115deg,#d79a35 0 8px,#15110a 8px 16px)}#k2ma .wk .cv .wi{color:#d6a452}
#k2ma .wk .open{background:linear-gradient(180deg,#ff4451,#c81a26)!important;color:#fff!important}#k2ma .wk .open small,#k2ma .wk .open .wi{color:#fff!important}#k2ma .wk .bad small{color:var(--r)!important}#k2ma .wk button:active{filter:brightness(.82)}
#app .m3map{position:absolute!important;inset:8px 262px 8px 176px;width:auto!important;height:auto!important;margin:0!important;padding:0!important;border:0!important;background:none!important;box-shadow:none!important;display:grid!important;place-items:center;z-index:2}#app .m3map[hidden]{display:none!important}#app.phone .m3map{inset:0}#app .m3map svg{width:100%;height:100%;display:block}#mapsrc{display:none}
"""

# the scripts of MAIN come on their own: main.js at once, the scene after it
STEEL_JS = r"""
/* ---------- MAIN lives in /live/main.js and /live/scene.js ---------- */
function m3Load(u,f,n){const e=document.createElement('script');e.src=api(u);e.onload=()=>f&&f();e.onerror=()=>{e.remove();setTimeout(()=>m3Load(u,f,(n||0)+1),Math.min(30,2*2**(n||0))*1000)};document.head.appendChild(e)}
m3Load(M3_URLS[0],()=>m3Load(M3_URLS[1],()=>window.KMAIN.start3()));
/* the rules of the old cards stay: warnings, alerts and the state of the ship are worked out here, MAIN draws them */
hud=function(){k2Low();k2Alerts()};
"""
