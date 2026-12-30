"""The pages of sc_csr_pages2, the progress window and what an org's page says: their logic, run in Node."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_assets  # noqa: E402
import sc_show  # noqa: E402
import sc_csr_load  # noqa: E402
import sc_csr_bp  # noqa: E402
import sc_csr_next  # noqa: E402
import sc_csr_pages  # noqa: E402
import sc_csr_mine  # noqa: E402
import sc_csr_pages2  # noqa: E402
import sc_csr_steel  # noqa: E402
import sc_csr_trades  # noqa: E402
import sc_names  # noqa: E402
import sc_stats  # noqa: E402

NODE = shutil.which("node")
SCRIPT = sc_csr_steel.STEEL_JS + sc_csr_pages.PAGES_JS + sc_csr_bp.BP_JS + sc_csr_next.NEXT_JS + sc_csr_pages2.PAGES2_JS + sc_csr_trades.TRADES_JS + sc_csr_mine.script()
VIEW = {"missions": {"total": 4, "complete": 2, "fail": 1, "abandon": 1, "rate": 50}, "hours": 5, "sessions": 2, "months": {"2026-05": 7200},
        "outcomes": {"clean": 2, "crash": 1}, "outcomes_rated": 3, "rough_pct": 33.3, "avg_min": 95, "longest_h": 3, "active_days": 2, "streak": 1}


def node(js):
    fd, path = tempfile.mkstemp(suffix=".js")
    with os.fdopen(fd, "w", encoding="utf-8") as fh:
        fh.write(js)
    try:
        r = subprocess.run([NODE, path], capture_output=True, text=True, encoding="utf-8", timeout=60)
    finally:
        os.remove(path)
    if r.returncode:
        raise AssertionError(r.stderr[-1500:])
    return json.loads(r.stdout)


def page(expr, data=None):
    """A value of the page's own script, with a stand-in for the browser."""
    html = sc_stats.HTML_TEMPLATE
    body = max(re.findall(r"<script>(.*?)</script>", html, re.S), key=len)
    data = data or {"log_count": 2, "generated": "today", "channels": ["LIVE"], "default_channel": "LIVE", "ch": {"LIVE": {"primary": "Me", "accounts": [{"handle": "Me", "sessions": 2}], "settings": None, "acct": {
        "Me": {"career": VIEW, "patches": {}, "order": ["5.0"], "eras": {}, "patch_playtime": [], "profile": None, "orgs": []}}}}}
    body = body.replace("/*__STEEL_JS__*/", SCRIPT).replace("/*__UPDATE_JS__*/", "function renderUpdates(){}").replace("/*__DATA__*/", json.dumps(data))
    stub = """
const mk=()=>new Proxy(function(){},{get:(t,k)=>k===Symbol.toPrimitive?()=>0:k===Symbol.iterator?function*(){}:k==='length'?0:k==='forEach'?()=>{}:k in t?t[k]:mk(),set:(t,k,v)=>{t[k]=v;return true},apply:()=>mk(),has:()=>true});
const boxes={}; globalThis.document=new Proxy({},{get:(t,k)=>k==='querySelector'?q=>q==='#content'?boxes.c=boxes.c||{classList:{},querySelectorAll:()=>[],innerHTML:''}:mk():k==='querySelectorAll'?()=>[]:k==='hidden'?true:mk(),set:()=>true});
globalThis.location={protocol:'file:',hash:'',reload(){}}; globalThis.localStorage={getItem:()=>null,setItem(){}}; Object.defineProperty(globalThis,'navigator',{value:{},configurable:true});
globalThis.addEventListener=()=>{}; globalThis.window=globalThis; globalThis.scrollTo=()=>{}; globalThis.scrollY=0; globalThis.matchMedia=()=>({matches:false,addEventListener(){}});
globalThis.innerWidth=1440; globalThis.innerHeight=900; globalThis.CSS={supports:()=>true}; globalThis.getComputedStyle=()=>({fontSize:'16px',getPropertyValue:()=>''});
globalThis.setInterval=()=>0; globalThis.setTimeout=()=>0; globalThis.fetch=()=>new Promise(()=>{}); globalThis.requestAnimationFrame=()=>0;
"""
    return node(stub + body + "\n;process.stdout.write(JSON.stringify(" + expr + "));process.exit(0);")


@unittest.skipUnless(NODE, "needs node")
class Logic(unittest.TestCase):
    def test_a_track_shares_its_faction(self):
        got = page("[facBase('Eckhart Security (Security)'),facTrack('Eckhart Security (Security)'),facShort('Eckhart Security (Security)'),facShort('Covalex'),facName('Northrock Service Group (Bounty Hunting)')]")
        self.assertEqual(got, ["Eckhart Security", "Security", "Eckhart (Security)", "Covalex", "Northrock"])
        self.assertEqual(page("[coinHtml('Dead Saints (Hauling)').includes('>DS<'),picSrc('faction',facBase('Dead Saints (Hauling)'))]"),
                         [True, "/api/pic?k=faction&c=Dead%20Saints&s=480&v=" + sc_assets.mark(sc_show._manifest()["packs"])])

    def test_a_new_player_reads_the_right_words(self):
        """2026-12-30, seen with one session on 5.0: "Logged From 4.10.3" where there was just nothing yet"""
        combat = lambda k: page("p2CombatShips(%s)" % json.dumps(dict(VIEW, ship_kills=k, deaths=0, death_ships=[])))
        self.assertIn("No Ship Kills in This Period", combat({"empty": True}))
        self.assertNotIn("Logged From", combat({"empty": True}))
        self.assertIn("Kills Are Logged From 4.10.3", combat(None))             # an older patch: the game didn't log it

    def test_no_code_name_is_shown(self):
        names = page("['EXCEPTION_ACCESS_VIOLATION','EXCEPTION_BREAKPOINT','STATUS_CRYENGINE_GPU_CRASH','STATUS_CRYENGINE_NEW_ONE',null].map(e=>p2Fault(e).n)")
        self.assertEqual(names[0], "Memory Error")
        self.assertEqual(names[3:], ["Unknown Crash", "Unknown Crash"])
        self.assertFalse([n for n in names if "_" in n])
        self.assertEqual(page("['SelfDestruct','ShipItemCritical','Combat',null].map(p2Cause)"), ["Self-Destruct", "Critical Damage", "Combat", "Unknown"])

    def test_a_crash_says_what_it_was(self):
        got = page("""[p2CrashNote({loop:['2026-05-01T10:00:00','2026-05-01T10:12:00','2026-05-01T10:06:00'].sort()}),
          p2CrashNote({last_err:[{tag:'Failed attachment',cls:'Vehicle_Screen_MFD',ship:'Polaris'}]}),p2CrashNote({last_err:[{tag:'CSCLoading::X'}],seen:5}),
          p2CrashNote({exception:'STATUS_CRYENGINE_OUT_OF_SYSMEM',ws_mb:2048,free_mb:1024}),p2CrashNote({seen:1})]""")
        self.assertEqual(got, ["3 Crashes in a Row, 12 min", "Polaris Parts Were Loading", "Same Crash 5 Times", "2.0 GB in Use, 1.0 GB Free", ""])

    def test_who_destroyed_a_ship(self):
        got = page("['Me','Unmanned','',  'MFC','PU_Pilots-Human','Rival'].map(k=>p2Killer(k,'MFC').replace(/<[^>]+>/g,''))")
        self.assertEqual(got, ["You", "Unknown", "Unknown", "Unknown", "NPC", "Rival"])

    def test_driver_numbers(self):
        got = page("[p2Drv('32.00.16.2147','NVIDIA GeForce RTX 4080'),p2Drv('32.00.15.9636','GeForce'),p2Drv('621.14.0.0',''),p2Drv('32.0.12011.1036','AMD Radeon')]")
        self.assertEqual(got, ["621.47", "596.36", "621.14", "32.0.12011.1036"])

    def test_places_go_by_the_bare_name(self):
        self.assertEqual(page("['Ruin Station above Pyro VI','Stanton Gateway (Nyx)','Nyx System','Area18'].map(p2PlaceKey)"),
                         ["Ruin Station", "Stanton Gateway", "", "Area18"])

    def test_a_split_leaves_out_what_is_nothing(self):
        got = page("p2Split([['A',999],['B',0],['C',1]])")
        self.assertIn("A 100 %, C <1 %".replace("<", "&lt;"), got)
        self.assertNotIn("B", re.sub(r"<[^>]+>", " ", got))
        self.assertIn("Nothing Here", page("p2Split([['A',0]])"))

    def test_checks_only_judge_what_is_known(self):
        self.assertEqual(page("p2Checks({},null)"), [])
        got = page("p2Checks({gpu:'NVIDIA X',ram_mb:15800,vram_mb:4000,dlss:'Available'},{Upscaling:'0'}).map(k=>[k[0],!!k[1]])")
        self.assertEqual(got, [["Graphics Card", True], ["Memory", False], ["Video Memory", False], ["Upscaling", False]])

    def test_every_page_draws_with_and_without_data(self):
        tabs = {"missions": [None], "combat": ["ships", "gear", "injuries"], "economy": ["money", "trades"], "flight": ["ships", "travel", "records"],
                "activity": ["play", "foot"], "stability": ["overview", "crashes", "connection", "inventory"],
                "system": ["machine", "speed", "settings"], "orgs": [None], "legacy": ["pu", "ac"]}
        got = page("(()=>{const out={};for(const [s,L] of Object.entries(%s)) for(const t of L) for(const v of [view(),{hours:0,sessions:0,avg_min:0,longest_h:0,active_days:0,streak:0}]){ section=s; if(t) p2TabOf[s]=t; "
                   "try{ SECTIONS[s].fn(v); out[s+t+(v===view())]=boxes.c.innerHTML; }catch(e){ out[s+t+(v===view())]='ERR '+e.stack; } } return out;})()" % json.dumps(tabs))
        for k, h in got.items():
            self.assertTrue(h.startswith('<div class="s-page'), k + h[:300])
            text = re.sub(r"<style.*?</style>|<[^>]+>", " ", h)
            self.assertNotRegex(text, r"undefined|NaN|null|\[object|guaranteed|EXCEPTION_|, so | ; ", k)

    def test_trades_and_the_marks_on_what_is_left(self):
        """A lost load counts against the profit, one for your own use doesn't. Another period shows only its own."""
        left = {"id": "L1", "n": "Methane", "c": "", "q": 10, "cost": 400, "at": "2026-05-02T10:00", "frm": "Port A Station", "ship": "Caterpillar", "patch": "5.0", "traded": True}
        trades = {"trades": [{"n": "Methane", "c": "", "q": 100, "cost": 1000, "got": 1500, "at": "2026-05-01T10:00", "secs": 1800, "frm": "Port A Station", "to": "Port B", "ship": "Caterpillar", "patch": "5.0"}],
                  "left": [left, dict(left, id="L2", n="Copper", cost=70, traded=False)], "found": [{"n": "Bexalite", "c": "", "q": 2, "got": 90, "at": "2026-05-01T10:00", "to": "", "patch": "4.2"}]}
        run = lambda mark, scope: page("(()=>{A().csr={key:'Me',trades:%s}; section='economy'; current=%s; if(%s) prefGet=()=>({Me:%s}); return trBody()})()" % (json.dumps(trades), json.dumps(scope), json.dumps(bool(mark)), json.dumps(mark or {})))
        text = lambda h: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", h))
        h = run(None, "all")
        self.assertRegex(text(h), r"500 Trade Profit.* 50 % Profit on Cost.* 1,000 per Hour")
        self.assertIn('data-trmark="lost" data-trid="L1"', h)
        self.assertRegex(text(h), r"Bought for Own Use 70 aUEC .*Copper")
        self.assertIn("Port A <", h)                                    # "Station" is left out
        h = text(run({"L1": "lost"}, "all"))
        self.assertRegex(h, r"100 Trade Profit.*Cargo Lost.*\u2212400")
        self.assertIn("Nothing Open", h)
        self.assertRegex(text(run({"L1": "use"}, "all")), r"500 Trade Profit.*Bought for Own Use 470 aUEC")
        h = text(run(None, "4.2"))
        self.assertIn("No Trades in This Period", h)
        self.assertRegex(h, r"Sold Without Buying 90 aUEC")


@unittest.skipUnless(NODE, "needs node")
class WhereARowLeads(unittest.TestCase):
    PLC = """(globalThis.PLC={p:[['Checkmate',1,0],['Grim HEX',0,0],['Levski',2,0],['Stanton Gateway',-2,0],['Stanton Gateway',-3,0],['Depot',0,0],['Depot',0,0],['Point',1,0]],b:[['Hurston',0],['Crusader',0],['Delamar',2]],s:[['stanton','Stanton'],['pyro','Pyro'],['nyx','Nyx']],f:{7:'Point A of Crusader'},t:[['','city']],a:[''],v:{}},globalThis.plcP=i=>PLC.p[i],globalThis.pSys=i=>PLC.p[i][1]>=0?PLC.b[PLC.p[i][1]][1]:-1-PLC.p[i][1],globalThis.placesBest=ok=>PLC.p.findIndex((p,i)=>ok(i)))"""

    def test_a_place_opens_in_places(self):
        got = page("(" + self.PLC + ",['Levski','Stanton Gateway (Nyx)','Stanton Gateway (Pyro)','Depot','Point A of Crusader','Teasa Spaceport','Hurston','Checkmate Station','GrimHEX','Depot 008'].map(p2PlaceAt))")
        self.assertEqual(got, [[2], [4], [3], [5, 6], [7], [], [1], [0], [1], [5, 6]])

    def test_a_name_has_room_on_a_phone(self):
        self.assertIn("--tw:23.4rem", page("p2Table([['','4rem'],['Name',''],['A','5.6rem',1],['B','4.8rem',1]],[['a','b','c','d']])"))

    def test_a_website_is_marked(self):
        got = page("[p2Bars([{n:'A',v:1,href:'https://x'}]),p2Bars([{n:'B',v:1,item:'c'}])]")
        self.assertIn("Opens a Website", got[0])
        self.assertNotIn("Opens a Website", got[1])


class Texts(unittest.TestCase):
    def test_every_scan_phase_has_a_name(self):
        with open(sc_stats.__file__, encoding="utf-8") as fh:
            phases = set(re.findall(r'set_progress\([^"\n]*"([^"]+)"', fh.read()))
        self.assertGreater(len(phases), 4)
        for p in phases:
            self.assertIn(f"'{p}':", sc_csr_load.TERMINAL_HTML)

    def test_setup_and_wait_pages_are_filled(self):
        for h in (sc_stats.ONBOARD_HTML(), sc_stats.BOOT_HTML()):
            self.assertNotIn("__", re.sub(r"window\.__\w+", "", h))
            self.assertIn("CSRTerm", h)
            self.assertIn("--accent", h)

    def test_the_figure_has_every_part(self):
        for part in ("h", "t", "la", "ra", "ll", "rl", "hi", "lo"):
            self.assertRegex(sc_csr_pages2.PAGES2_JS, r"[{,]%s:'M" % part)

    def test_what_an_org_page_says(self):
        h = ('<ul class="tags clearfix"><li class="model">Corporation</li> <li class="commitment">Regular</li></ul><ul class="focus clearfix">'
             '<li><img src="a.png" alt="Trading" /></li><li><img src="b.png" alt="Exploration" /></li></ul>'
             '<div class="content-tab active" id="tab-history"><h2>History</h2><div class="markitup-text"><p>Old &amp; <b>wise</b></p></div></div>')
        self.assertEqual(sc_names.org_details(h), {"type": "Corporation", "commitment": "Regular", "does": ["Trading", "Exploration"], "history": "Old & wise"})
        self.assertEqual(sc_names.org_details("<html></html>"), {})



@unittest.skipUnless(shutil.which("node"), "node not installed")
class LegacyScopeTests(unittest.TestCase):
    def test_opens_on_all_time_and_gives_the_scope_back(self):
        src = re.search(r"let scopeBack=null;\nfunction gotoSec\(sec\)\{.*?\n\}", sc_stats.HTML_TEMPLATE, re.S).group(0)
        code = """let current='since-4.8',section='';const SECTIONS={legacy:{},combat:{}},render=()=>{},scrollToY=()=>{};
let D={eras:{'since-4.8':{legacy:{pu:{has_data:false}}}},career:{legacy:{pu:{has_data:true}}},patches:{'4.3':{legacy:{pu:{has_data:true}}}}};const A=()=>D;
""" + src + """;const o=[];const go=s=>{gotoSec(s);o.push(current)};
go('legacy');go('combat');current='4.3';go('legacy');go('combat');current='since-4.8';go('legacy');current='4.3';go('combat');console.log(o.join())"""
        out = subprocess.run([shutil.which("node"), "-e", code], capture_output=True, text=True)
        self.assertEqual(out.stdout.strip(), "all,since-4.8,4.3,4.3,all,4.3", out.stderr[-300:])


if __name__ == "__main__":
    unittest.main()
