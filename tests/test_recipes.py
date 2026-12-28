"""What a blueprint needs, and the list of what is left to gather for the tracked ones."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import types
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_csr_pages  # noqa: E402
import sc_recipes  # noqa: E402
import sc_stats  # noqa: E402

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
NODE = shutil.which("node")
REAL = sc_recipes.Recipes(lambda: sc_recipes.default_path(HERE))
D = {"materials": [["Iron", 0], ["Tin", 0], ["Glacosite", 1]],
     "recipes": [[2940, [[0, 2.08, "Frame", 0], [2, 170, "Core", 0]]], [60, [[0, .5, "Shell", 500], [0, .25, "Barrel", 0], [1, 1.2, "Case", 0]]]],
     "of": {"A": 0, "B": 1, "C": 0}}


class Data(unittest.TestCase):
    def test_every_blueprint_has_a_recipe(self):
        with open(os.path.join(HERE, "sc_blueprints.json"), encoding="utf-8") as fh:
            keys = [r["k"] for r in json.load(fh)["rows"]]
        self.assertEqual([k for k in keys if REAL.number(k) < 0], [])
        for sec, need in REAL.d["recipes"]:
            self.assertTrue(need and sec >= 0)
            self.assertTrue(all(v > 0 and 0 <= m < len(REAL.d["materials"]) for m, v, _p, _q in need))

    def test_names_are_the_games(self):
        names = [n for n, _ in REAL.d["materials"]]
        self.assertEqual(len(names), len(set(names)))
        self.assertEqual([n for n in names if "_" in n or n.lower().startswith("harvestable")], [])
        self.assertIn("Recycled Material Composite", names)
        self.assertEqual([p for _s, need in REAL.d["recipes"] for _m, _v, p, _q in need if "PLACEHOLDER" in p], [])

    def test_no_file_no_list(self):
        r = sc_recipes.Recipes(lambda: "nope.json")
        self.assertIsNone(r.payload())
        self.assertEqual((r.number("A"), r.gather(["A"])), (-1, []))


class Gather(unittest.TestCase):
    def setUp(self):
        self.r = sc_recipes.Recipes(lambda: None)
        self.r._d = D

    def test_sums_over_the_tracked_ones(self):
        got = self.r.gather(["A", "B", "gone"])
        self.assertEqual([(g["n"], g["v"], g["q"], g["f"]) for g in got], [("Iron", 2.83, 500, ["A", "B"]), ("Tin", 1.2, 0, ["B"]), ("Glacosite", 170, 0, ["A"])])

    def test_a_tick_is_for_the_amount_then(self):
        t = sc_recipes.tick({}, "me", self.r.gather(["A"]), "Iron", True)
        self.assertEqual(t, {"me": {"Iron": 2.08}})
        self.assertTrue(self.r.gather(["A"], t["me"])[0]["on"])
        self.assertFalse(self.r.gather(["A", "B"], t["me"])[0]["on"])
        self.assertTrue(next(g for g in self.r.gather(["B"], t["me"]) if g["n"] == "Iron")["on"])      # needs less than you had

    def test_off_unknown_and_no_longer_needed(self):
        need = self.r.gather(["A"])
        self.assertEqual(sc_recipes.tick({"me": {"Iron": 2.08}, "you": {"Tin": 1}}, "me", need, "Iron", False), {"you": {"Tin": 1}})
        self.assertIsNone(sc_recipes.tick({}, "me", need, "Tin", True))
        self.assertEqual(sc_recipes.tick({"me": {"Tin": 5}}, "me", need, "Iron", True), {"me": {"Iron": 2.08}})

    def test_junk_and_merge(self):
        self.assertEqual(sc_recipes.clean({"a": {"Iron": "x", "Tin": -1, "B": True, "C": float("inf")}, "b": 3}), {})
        self.assertEqual(sc_recipes.merge({"a": {"Iron": 1}}, {"a": {"Iron": 3, "Tin": 2}}), {"a": {"Iron": 3, "Tin": 2}})

    def test_amounts(self):
        a = sc_recipes.amount
        self.assertEqual([a(2.08, 0), a(1.8, 0), a(.31, 0), a(.02, 0), a(.0078, 0), a(1700, 1)], ["2.08 SCU", "1.80 SCU", "0.31 SCU", "0.02 SCU", "0.0078 SCU", "1,700"])


class Saved(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.path = os.path.join(t.name, "csr_prefs.json")
        r = sc_recipes.Recipes(lambda: None)
        r._d = D
        for p in (mock.patch.object(sc_stats, "prefs_path", lambda: self.path), mock.patch.object(sc_stats, "_RECIPES", r)):
            p.start()
            self.addCleanup(p.stop)
        sc_stats.save_prefs({"pins": {"me": ["A"]}, "main": {"LIVE": "me"}, "owned": {"me": {"X": "2026-12-28"}}})

    def test_tick_keeps_the_rest_of_the_file(self):
        self.assertEqual(sc_stats.save_gathered("me", {"n": "Iron", "on": True}), {"ok": True, "gathered": {"Iron": 2.08}})
        p = sc_stats.load_prefs()
        self.assertEqual((p["pins"], p["owned"], p["gathered"]), ({"me": ["A"]}, {"me": {"X": "2026-12-28"}}, {"me": {"Iron": 2.08}}))
        for who, b in ((None, {"n": "Iron", "on": True}), ("me", {"n": "Iron"}), ("me", {"n": "Tin", "on": True}), ("you", {"n": "Iron", "on": True}), ("me", None)):
            self.assertFalse(sc_stats.save_gathered(who, b)["ok"])

    def test_kestrels_list_follows_the_file(self):
        with mock.patch.object(sc_stats, "BPS", types.SimpleNamespace(ok=True, rows=[{"k": "A", "n": "Alpha"}])):
            self.assertIsNone(sc_stats.gather_live({}))
            self.assertEqual(sc_stats.gather_live({"me": "me"}), [["Iron", "2.08 SCU", False, "Alpha"], ["Glacosite", "170", False, "Alpha"]])
            sc_stats.save_gathered("me", {"n": "Iron", "on": True})
            os.utime(self.path, (1, 1))
            self.assertTrue(sc_stats.gather_live({"me": "me"})[0][2])

    def test_an_import_adds_them(self):
        got = sc_stats.merge_prefs(sc_stats.load_prefs(), {"gathered": {"me": {"Iron": 2.08}}, "owned": {"me": {"Y": "2026-12-01"}}})
        self.assertEqual((got["gathered"], sorted(got["owned"]["me"])), ({"me": {"Iron": 2.08}}, ["X", "Y"]))

    def test_the_page_hands_every_backups_prefs_over_whole(self):
        with open(sc_stats.__file__, encoding="utf-8") as fh:
            src = fh.read()
        self.assertIn("if(d&&d.prefs) prefs.push(d.prefs);", src)


@unittest.skipUnless(NODE, "node not installed")
class Page(unittest.TestCase):
    def js(self, body):
        src = sc_csr_pages.PAGES_JS
        a = src.index("const RCP=")
        code = """const fmt=n=>n.toLocaleString('en-US'),esc=s=>s,attrEsc=s=>s;let currentAccount='me',PINS=[],PREFS={gathered:{}};const mineBtn=()=>'',bpPins=()=>PINS,bpRow=k=>ROWS.find(r=>r[0]===k);
const D=""" + json.dumps(D) + """;const DATA={bp_catalog:{recipes:{m:D.materials,r:D.recipes}}},ROWS=['A','B','C'].map(k=>[k,'Name '+k,'','','',0,0,[],D.of[k]]);
""" + src[a:src.index("function gatherDraw()", a)] + "\nconsole.log(JSON.stringify((()=>{" + body + "})()))"
        r = subprocess.run([NODE, "-"], input=code, capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr[-600:])
        return json.loads(r.stdout)

    def test_the_same_list_as_the_program(self):
        r = sc_recipes.Recipes(lambda: None)
        r._d = D
        got = self.js("PINS=['A','B'];PREFS.gathered.me={Tin:1.2,Iron:2.08};return gatherOf().map(t=>[t.n,t.v,t.q,t.on,t.f.map(r=>r[0]),amtText(t.v,t.piece)])")
        want = [[g["n"], g["v"], g["q"], g["on"], g["f"], sc_recipes.amount(g["v"], g["piece"])] for g in r.gather(["A", "B"], {"Tin": 1.2, "Iron": 2.08})]
        self.assertEqual(got, want)

    def test_a_recipe_has_boxes_only_when_tracked(self):
        a, b = self.js("const x=recipeBox(ROWS[0]);PINS=['A'];return [x,recipeBox(ROWS[0])]")
        self.assertNotIn("data-gat", a)
        self.assertIn("Craft Time 49 min", a)
        self.assertEqual(b.count("data-gat"), 2)

    def test_craft_time(self):
        self.assertEqual(self.js("return [10,2940,5190,9060].map(craftText)"), ["10 s", "49 min", "1 h 27 min", "2 h 31 min"])


if __name__ == "__main__":
    unittest.main()
