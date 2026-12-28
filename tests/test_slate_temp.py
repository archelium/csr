"""Temperature on Kestrel's place card: the numbers in the place file, the block with and without them, its wiring."""
import gzip
import json
import os
import re
import shutil
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_csr_weather as W  # noqa: E402
import sc_live_files as F  # noqa: E402
import sc_poi_data as poi  # noqa: E402
import sc_slate_main as M  # noqa: E402
import sc_slate_surf as surf  # noqa: E402
import sc_slate_temp as T  # noqa: E402

NODE = shutil.which("node")
ILLYANA = "Liberated Stronghold Illyana"


class PlaceFile(unittest.TestCase):
    def test_the_same_numbers_as_csr(self):
        want = {(r[0], *(round(v / 1000, 1) for v in r[3:6])): w for r, w in zip(poi.PLACES["Nyx I"], W.days("Nyx I", poi.PLACES["Nyx I"], 1000))}
        rows = json.loads(gzip.decompress(F.serve("/live/places?b=Nyx%20I&v=1")[1]))
        self.assertEqual(len(rows), len(poi.PLACES["Nyx I"]))
        for r in rows:
            w = want[(r[0], *r[3:6])]
            self.assertEqual(r[7:], list(w) if w else [], r[0])

    def test_no_other_body_has_any(self):
        for b in poi.PLACES:
            if b != "Nyx I":
                self.assertEqual({len(r) for r in F.places(b)} - {7}, set(), b)

    def test_no_second_copy_of_the_formula(self):
        self.assertIn("spread:%s," % W.SPREAD, T.TEMP_MODEL_JS)
        self.assertIn(W.COURSE_JS, T.TEMP_MODEL_JS)
        self.assertIn(W.COURSE_JS, W.WEATHER_JS)
        with open(T.__file__, encoding="utf-8") as fh:
            src = fh.read()
        for n in (W.THIN, W.MEAN, W.SWING):
            self.assertNotIn(str(n).lstrip("-0"), src)


@unittest.skipUnless(NODE, "node is not installed")
class Block(unittest.TestCase):
    def ask(self, sel, rows, body="Nyx I", org=None):
        code = surf.SURF_MODEL_JS + T.TEMP_MODEL_JS + T.TEMP_JS + f"""
const R2=Math.PI/180,PLCN={{[{json.dumps(body)}]:{json.dumps(rows)}}},PL={{org:{json.dumps(org)}}},Q=()=>({{clientWidth:228}}),bodyLoad=()=>{{}},surfNow=()=>Date.now()/1000,dd=(a,b)=>a+'='+b+';';
console.log(JSON.stringify(tempCard({json.dumps(dict(sel, body=body))},dd)));"""
        r = subprocess.run([NODE, "-"], input=code, capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr[-900:])
        return json.loads(r.stdout)

    def test_with_numbers(self):
        rows = F.places("Nyx I")
        q = next(r for r in rows if r[0] == ILLYANA)
        for sel in ({"n": ILLYANA, "q": q}, {"n": ILLYANA, "q": [ILLYANA, "security", 0, 0, "Stronghold"]}):     # off the globe, off the map around you
            block, facts = self.ask(sel, rows)
            now = int(re.search(r"<b>(\u2212?\d+)</b><u>°C ±5</u><i>CALCULATED</i>", block)[1].replace("\u2212", "-"))
            self.assertTrue(q[7] - q[8] - 1 <= now <= q[7] + q[8] + 1)
            self.assertIn("Low, High=%d to %d °C;" % (round(q[7] - q[8]), round(q[7] + q[8])), facts)
            self.assertIn("Possible Weather=Rain or Snow;", facts)
            self.assertRegex(facts, r"Sun(set|rise)=\d\d:\d\d, (now|\d+ min|\d h \d+ min);$")
            self.assertIn("<svg", block)
            self.assertNotIn("NaN", block + facts)
            self.assertNotRegex(block + facts, r"(?i)suit|cloud")

    def test_without_numbers_there_is_nothing(self):
        orbit = next(r for r in F.places("Nyx I") if len(r) == 7)
        hur = F.places("Hurston")
        self.assertEqual(self.ask({"n": orbit[0], "q": orbit}, F.places("Nyx I")), ["", ""])
        self.assertEqual(self.ask({"n": hur[0][0], "q": hur[0]}, hur, "Hurston"), ["", ""])
        moon = F.places("Daymar")
        self.assertEqual(self.ask({"n": moon[0][0], "q": moon[0]}, moon, "Daymar"), ["", ""])
        self.assertEqual(self.ask({"n": "@1", "q": ["Death", "mk", 0, 0, "Death", {"id": "1"}]}, F.places("Nyx I")), ["", ""])
        self.assertEqual(self.ask({"n": ILLYANA, "q": [ILLYANA, "security", 0, 0, "Stronghold"]}, None), ["", ""])       # not loaded yet
        self.assertEqual(self.ask({"n": "x", "q": ["x", "other", 0, 0, ""]}, [], "Nowhere"), ["", ""])

    def test_weather_alone_where_there_is_no_temperature(self):
        """the same list as CSR's, on the ground only"""
        for body in poi.PLACES:
            rows = F.places(body)
            if not rows:
                continue
            low = min(rows, key=lambda r: sum(v * v for v in r[3:6]))
            block, facts = self.ask({"n": low[0], "q": low}, rows, body)
            if body in W.KINDS:
                self.assertIn(f"Possible Weather={W.KINDS[body]};", facts, body)
            else:
                self.assertEqual(facts, "", body)
            self.assertEqual(bool(block), body == "Nyx I", body)

    def test_two_of_a_name_the_one_picked_counts(self):
        a, b = ["Campsite", "other", "", 1000, 0, 0, 1, 10, 4], ["Campsite", "other", "", 999.8, 20, 0, 1, 30, 4]
        for east, mid in ((0, 10), (20, 30)):
            _, facts = self.ask({"n": "Campsite", "q": ["Campsite", "other", east, 0, ""]}, [a, b], org=[1, 0, 0])
            self.assertIn("Low, High=%d to %d °C;" % (mid - 4, mid + 4), facts)


class Wiring(unittest.TestCase):
    def test_main_carries_it_once(self):
        js = F.built()["/live/main.js"][1]
        self.assertEqual(js.count("function tempCard("), 1)
        self.assertNotIn("/*__TEMP__*/", js)
        self.assertIn(".tps #zoom", js)

    def test_the_card_never_covers_the_middle_of_the_map(self):
        """upright and on the Edge it stands where the list was, not beside it"""
        self.assertIn(".tp:not(.ph) #list{display:none}.tps .ls.sel{right:14px;", T.TEMP_CSS)
        self.assertRegex(M.MAIN_JS, r"toggle\('tps',tp&&!phone&&Q\('#sc'\)\.clientHeight<520")

    def test_the_key_stays_after_the_facts(self):
        self.assertIn("${T[0]}<dl>${d}</dl>${key}`", M.MAIN_JS)


if __name__ == "__main__":
    unittest.main()
