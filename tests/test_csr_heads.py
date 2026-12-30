"""The head of every page: the way back at the top left, the search beside the title, what can be done at the right with the main button last."""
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

    def test_order(self):
        got = P2.page("pageHead({back:backLink('Places','data-siteback'),h:'Hickes',small:'Research',mid:findBox('q','Find',''),rt:'<button>Last</button>'})")
        at = [got.index(x) for x in ("s-back", "<h1", "Hickes", "Research", 'id="q"', 'class="rt"', "Last")]
        self.assertEqual(at, sorted(at))
        self.assertIn("\u2039 Places", got)


@unittest.skipUnless(shutil.which("node"), "no node")
class Pages(unittest.TestCase):
    def test_loadout(self):
        h = L.page(L.Markup.SHIP + "loPage(); return El('#content').innerHTML;")
        head = h[:h.index('class="hg-b')]
        self.assertLess(head.index('data-lo="list"'), head.index('id="loName"'))
        acts = re.findall(r'data-(?:lo|rn)="(\w+)"', head[head.index('class="rt"'):])
        self.assertEqual(acts, ["undo", "copy", "stock", "gone", "share", "open", "discard", "save"])
        menu = head[head.index('id="loMenu"'):head.index('data-lo="share"')]
        self.assertIn('data-lo="gone"', menu)
        for w in ("Share", "Randomize"):
            self.assertIn(f"<span>{w}</span>", head)

    def test_your_ships(self):
        got = P2.page("(()=>{ SHIP_Q=''; secShips(); return document.querySelector('#content').innerHTML; })()")
        self.assertIn("Your Ships", got)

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
        cls.floor = set(cls.d["fp"])
        cls.site = set(cls.d["d"]) - cls.floor

    def test_two_kinds(self):
        self.assertTrue(self.floor < set(self.d["d"]))
        self.assertGreater(len(self.site), 1000)
        self.assertGreater(len(self.floor), 400)
        stations = [i for i in self.floor if self.d["p"][i][1] < 0]
        self.assertGreater(len(stations), 50)
        for i in (min(self.site), min(self.floor)):
            code, body = D.site_answer({"i": str(i), "rev": self.d["rev"]})
            self.assertEqual((code, bool(json.loads(body).get("inn"))), (200, i in self.floor))

    def test_a_stop_says_it(self):
        rows = D._FILE["rows"]
        i, j = min(self.site), min(self.floor)
        self.assertEqual([D.plan_of(dict(rows[k], i=k)) for k in (i, j)], ["site", "floor"])
        self.assertEqual(D.plan_of(dict(rows[i], i=i, xyz=[1, 2, 3])), "")
        self.assertEqual(D.plan_of({"i": None}), "")

    @unittest.skipUnless(shutil.which("node"), "no node")
    def test_marks_filter_and_names(self):
        js = "const d=" + json.dumps({k: self.d[k] for k in ("p", "t", "b", "s", "f", "a", "d", "fp")}) + ";PLC=d;"
        got = P2.page("(()=>{ globalThis.MutationObserver=class{ observe(){} };" + sc_csr_space.SPACE_JS + sc_csr_places.PLACES_JS + js + """
          const two=PLC.p.map((_,i)=>i).filter(i=>plTwin(i)), cave=two.find(i=>plcP(i)[0]==='Cave'), other=two.find(i=>i!==cave&&plcP(i)[1]===plcP(cave)[1]);
          return [plKind(d.d[0]),two.length,plHint(cave),plHint(cave,other),plHint(PLC.p.findIndex(p=>p[0]==='New Babbage'))];
        })()""")
        self.assertEqual(got[0], "")                # a saved copy of the page has nobody to ask
        self.assertGreater(got[1], 2000)
        self.assertRegex(got[2], r"^\d+\.\d\u00b0 [NS], \d+\.\d\u00b0 [EW]$")
        self.assertRegex(got[3], r"^(North|South|East|West)")
        self.assertEqual(got[4], "")


class SmallText(unittest.TestCase):
    def test_nothing_below_what_can_be_read(self):
        self.assertEqual(sc_csr_lean.readable("a{font-size:.7rem}b{font-size:.9rem}c{font-size:0}"), "a{font-size:max(11.5px,.7rem)}b{font-size:.9rem}c{font-size:0}")


if __name__ == "__main__":
    unittest.main()
