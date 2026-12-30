"""The head of every page: the way back at the top left, at the right how things are, the search and what can be done, the main button last. RULES.md of the UX pass, R1 to R7."""
import glob
import json
import os
import re
import shutil
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import sc_csr_lean  # noqa: E402
import sc_csr_placedata as D  # noqa: E402
import sc_csr_places  # noqa: E402
import sc_csr_space  # noqa: E402
import sc_csr_steel  # noqa: E402
from tests import test_csr_loadouts as L  # noqa: E402
from tests import test_csr_pages2 as P2  # noqa: E402


def read(p):
    with open(p, encoding="utf-8") as fh:
        return fh.read()


CODE = {os.path.basename(p): read(p) for p in glob.glob(os.path.join(ROOT, "sc_csr*.py"))}


class Rule(unittest.TestCase):
    def test_nobody_builds_a_head_of_their_own(self):
        own = sorted({n for n, t in CODE.items() for _ in re.findall(r'<div class="s-head', t)})
        self.assertEqual(own, ["sc_csr_pages.py", "sc_csr_steel.py"])         # the Overview has your name in it
        self.assertEqual(CODE["sc_csr_pages.py"].count('<div class="s-head'), 1)

    def test_a_way_back_is_the_link(self):
        for n, t in CODE.items():
            self.assertNotRegex(t, r"Back to (Places|Search|Collection)", n)
            self.assertEqual(len(re.findall(r"\\u2039", t)), 1 if n == "sc_csr_steel.py" else 0, n)

    def test_a_way_back_names_what_is_open_there(self):
        """a ship said Your Ships wherever it came from, a place opened from a ship said Ship, 2026-12-30"""
        got = P2.page("(()=>{ SHIP='Asgard'; const a=[backName('ship'),backName('overview'),backName('flight'),backName('nothing')]; SHIP='<b>'; a.push(backName('ship')); SHIP='Asgard'; a.push(pageName('ship','Asgard')); return a; })()")
        self.assertEqual(got, ["Asgard", "Overview", "Flight &amp; Travel", "", "&lt;b&gt;", "Asgard"])

    def test_no_way_back_has_a_fixed_title_of_a_page(self):
        """each goes through backName. What is fixed is the list a page belongs to"""
        for n, t in CODE.items():
            for a in re.findall(r"backLink\(([^,]*),", t):
                self.assertNotIn(".title", a, n)

    def test_a_ship_leads_back_to_where_it_was_opened(self):
        got = P2.page("(()=>{ const r=[]; section='combat'; openShip('Asgard'); r.push(SHIP_FROM); section='ship'; openShip('M80'); r.push(SHIP_FROM); section='ships'; openShip('M80'); r.push(SHIP_FROM); return r; })()")
        self.assertEqual(got, ["combat", "combat", "ships"])

    def test_order(self):
        got = P2.page("pageHead({back:backLink('Places','data-siteback'),h:'Hickes',small:'Research',find:findBox('q','Find',''),st:'<i>Fine</i>',rt:'<button>Last</button>'})")
        at = [got.index(x) for x in ("s-back", "<h1", "Hickes", "Research", 'class="rt"', "Fine", 'id="q"', "Last")]
        self.assertEqual(at, sorted(at))
        self.assertIn("\u2039 Places", got)


@unittest.skipUnless(shutil.which("node"), "no node")
class Pages(unittest.TestCase):
    def test_loadout(self):
        h = L.page(L.Markup.SHIP + "loPage(); return El('#content').innerHTML;")
        head = h[:h.index('class="hg-b')]
        self.assertLess(head.index('data-lo="list"'), head.index('id="loName"'))
        acts = re.findall(r'data-(?:lo|rn)="(\w+)"', head[head.index('class="rt"'):])
        self.assertEqual(acts, ["undo", "share", "open", "share", "open", "fresh", "copy", "stock", "gone", "discard", "save"])
        menu = head[head.index('id="loMenu"'):head.index('id="loState"')]
        self.assertIn('data-lo="gone"', menu)
        for w in ("Share", "Randomize"):
            self.assertIn(f"<span>{w}</span>", head)

    def test_your_ships(self):
        got = P2.page("(()=>{ SHIP_Q=''; secShips(); return document.querySelector('#content').innerHTML; })()")
        self.assertIn("Your Ships", got)
        self.assertIn("No Ships Yet", got)

    def test_an_empty_page_has_one_look(self):
        """R10: large in the middle, with the way on"""
        for n in ("sc_csr_places.py", "sc_csr_pages.py", "sc_csr_mine.py"):
            self.assertIn("noneBox(", CODE[n], n)
        got = P2.page("noneBox('Nothing Found','x','<button>Clear Filters</button>')")
        self.assertIn('class="s-plate s-none"', got)
        self.assertLess(got.index("Nothing Found"), got.index("Clear Filters"))

    def test_numbers_that_say_something(self):
        def rec(st, fn):
            return P2.page(f"{fn}({{tlm:{{n_tlm:1,n_sessions:1,stats:{json.dumps({k: {'v': v, 'n': 1} for k, v in st.items()})}}}}})")
        self.assertIn("In a Crash", rec({"max_g": 795.6}, "p2FlightRec"))
        self.assertNotIn("In a Crash", rec({"max_g": 9.1}, "p2FlightRec"))
        foot = rec({"min_health": 0, "min_ext_temp": -273.1, "t_no_air": 5, "n_dead": 2}, "p2Foot")
        for w in ("Lowest Health", "Coldest", "Out of Air"):
            self.assertNotIn(w, foot)
        self.assertIn("Deaths", foot)
        foot = rec({"min_health": 12, "min_ext_temp": -80}, "p2Foot")
        self.assertIn("Lowest Health", foot)
        self.assertIn("Coldest", foot)

    def test_open_now(self):
        got = P2.page("(()=>{ SECTIONS.plan=SECTIONS.plan||{title:'Mission Plan'}; MISN=null; const a=misOpenHtml(); MISN={n:2,live:true,acc:[[null,'<b>One</b>'],[3,'Two']]}; const b=misOpenHtml(); MISN.live=false; return [a,b,misOpenHtml()]; })()")
        self.assertEqual(got[0], "")
        self.assertIn("2 Open Now", got[1])
        self.assertIn("&lt;b&gt;One", got[1])
        self.assertIn('data-goto="plan"', got[1])
        self.assertIn("2 Open, Last Known", got[2])


class Plans(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        import gzip
        cls.d = json.loads(gzip.decompress(D.places_gz()[1]))
        cls.plans = set(cls.d["d"])

    def test_all_kinds_of_places_have_some(self):
        self.assertGreater(len(self.plans), 1500)
        self.assertGreater(len([i for i in self.plans if self.d["p"][i][1] < 0]), 50)          # stations
        for i in (min(self.plans), max(self.plans)):
            self.assertEqual(D.site_answer({"i": str(i), "rev": self.d["rev"]})[0], 200)

    def test_a_stop_says_it(self):
        rows, i = D._FILE["rows"], min(self.plans)
        no = next(k for k in range(len(rows)) if k not in self.plans)
        self.assertEqual([D.has_plan(dict(rows[k], i=k)) for k in (i, no)], [True, False])
        self.assertFalse(D.has_plan(dict(rows[i], i=i, xyz=[1, 2, 3])))
        self.assertFalse(D.has_plan({"i": None}))

    @unittest.skipUnless(shutil.which("node"), "no node")
    def test_marks_filter_and_names(self):
        js = "const d=" + json.dumps({k: self.d[k] for k in ("p", "t", "b", "s", "f", "a", "d")}) + ";PLC=d;"
        got = P2.page("(()=>{ globalThis.MutationObserver=class{ observe(){} };" + sc_csr_space.SPACE_JS + sc_csr_places.PLACES_JS + js + """
          const two=PLC.p.map((_,i)=>i).filter(i=>plTwin(i)), cave=two.find(i=>plcP(i)[0]==='Cave'), other=two.find(i=>i!==cave&&plcP(i)[1]===plcP(cave)[1]);
          return [hasPlan(d.d[0]),two.length,plHint(cave),plHint(cave,other),plHint(PLC.p.findIndex(p=>p[0]==='New Babbage'))];
        })()""")
        self.assertFalse(got[0])                # a saved copy of the page has nobody to ask
        self.assertGreater(got[1], 2000)
        self.assertRegex(got[2], r"^\d+\.\d\u00b0 [NS], \d+\.\d\u00b0 [EW]$")
        self.assertRegex(got[3], r"^(North|South|East|West)")
        self.assertEqual(got[4], "")

    def test_enter_opens_the_place_that_was_found(self):
        """Lorville, Enter: Race Track opened, the nearest one, 2026-12-30"""
        js = "const d=" + json.dumps({k: self.d[k] for k in ("p", "t", "b", "s", "f", "a", "d")}) + ";PLC=d;d.hay=d.p.map(p=>p[0].toLowerCase());"
        got = P2.page("(()=>{ globalThis.MutationObserver=class{ observe(){} };const $=()=>({dataset:{pl:'7'}});" + sc_csr_space.SPACE_JS + sc_csr_places.PLACES_JS + js + "return ['Lorville','cave','xyzzy'].map(q=>{ PL.q=q; const i=placesEnter(); return i==null?null:i===7?'first':PLC.p[i][0]; }); })()")
        self.assertEqual(got, ["Lorville", "first", None])

    def test_where_you_are(self):
        js = "const d=" + json.dumps({k: self.d[k] for k in ("p", "t", "b", "s", "f", "a", "d")}) + ";PLC=d;"
        got = P2.page("(()=>{ globalThis.MutationObserver=class{ observe(){} };" + sc_csr_space.SPACE_JS + sc_csr_places.PLACES_JS + js + """
          const L=PLC.p.findIndex(p=>p[0]==='Lorville'), N=PLC.p.findIndex(p=>p[0]==='Levski'), M=PLC.p.findIndex(p=>p[0]==='New Babbage'); PLN={}; const none=plMe();
          PLN={start:{i:L,body:'Hurston',sys:'stanton'}}; const a=plMe(); PLN={start:{i:null,name:'Your Position',body:'Hurston',sys:'stanton',xyz:pXyz(L)}}; const b=plMe();
          return [none,a.n,a.km(L),a.km(N),b.n,Math.round(b.km(L)),b.km(N),Math.abs(a.km(M)-b.km(M))<1]; })()""")
        self.assertEqual(got, [None, "Lorville", 0, None, "Your Position", 0, None, True])

    def test_the_search_finds_them(self):
        """1,595 places have a plan, the words found 91 construction sites, 2026-12-30"""
        src = sc_csr_places.PLACES_JS
        take = src[src.index("const H=new Set(d.d||[])"):src.index("; PLC=d; }))")]
        js = "const d=" + json.dumps({k: self.d[k] for k in ("p", "t", "b", "s", "f", "a", "g", "e", "m", "d")}) + ";" + take + ";const hit=d.hay.filter(h=>'site plan'.split(' ').every(w=>h.includes(w)));"
        got = P2.page("(()=>{" + js + "return [hit.length,d.d.every(i=>d.hay[i].includes('site plan')),d.hay.filter(h=>h.includes('site plan')).length]; })()")
        self.assertTrue(got[1])
        self.assertEqual(got[2], len(self.d["d"]))
        self.assertLess(got[0] - got[2], 60)


@unittest.skipUnless(shutil.which("node"), "no node")
class Asking(unittest.TestCase):
    def test_what_is_lost_has_a_red_yes(self):
        got = L.page("const c={}; El('#sureGo').classList.toggle=(k,v)=>{ c[k]=v; }; const out=[]; for(const o of [{t:'Delete Loadout?',go:'Delete'},{t:'Discard?',go:'Discard',lost:1},{t:'Remove?',go:'Remove'},{t:'Save?',go:'Save'},{t:'Quit CSR?',go:'Quit CSR'}]){ sureAsk({...o,at:null},()=>{}); out.push(c.red); } return out;")
        self.assertEqual(got, [True, True, True, False, False])


class Kestrel(unittest.TestCase):
    def test_it_is_the_main_button_only_once_it_was_used(self):
        """R2: what needs a tablet isn't in front for players without one"""
        for attr in ("data-pnk=", "data-plk="):
            cls = re.search(r'class="([^"]*)" ' + attr, CODE["sc_csr_places.py"])[1]
            self.assertRegex(cls, r"^s-btn \$\{\w+\.used", attr)


class Words(unittest.TestCase):
    """R6: one word per action, on the pages that are not Draft's"""

    def test_none_of_the_old_ones(self):
        for n in ("sc_csr_places.py", "sc_csr_spots.py", "sc_csr_site.py", "sc_csr_filters.py", "sc_csr_loadouts.py", "sc_csr_loadgear.py", "sc_csr_show.py", "sc_csr_items.py", "sc_csr_loadfind.py"):
            self.assertNotRegex(CODE[n], r">Reset<|>Retry<|>Details<|Set as Route|Show on Kestrel|Floor Plan|Clear Place", n)


class SmallText(unittest.TestCase):
    def test_nothing_below_what_can_be_read(self):
        self.assertEqual(sc_csr_lean.readable("a{font-size:.7rem}b{font-size:.9rem}c{font-size:0}d{font-size:calc(.68rem)}"), "a{font-size:max(11.5px,.7rem)}b{font-size:.9rem}c{font-size:0}d{font-size:calc(.68rem)}")


if __name__ == "__main__":
    unittest.main()
