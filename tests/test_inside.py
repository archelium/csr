"""Plans of stations, contested zones and facilities: the data, where they are offered, and that nothing pretends to know your place there."""
import json
import os
import shutil
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "tests"))
import sc_csr_data  # noqa: E402
import sc_csr_placedata as D  # noqa: E402
import sc_csr_site  # noqa: E402
import sc_poi_data as poi  # noqa: E402
import sc_sites  # noqa: E402
import sc_slate_plan  # noqa: E402
from test_slate_plan import STUB  # noqa: E402

NODE = shutil.which("node")
MARKS = "tdkamgensruv"


class Data(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.lib = sc_sites.insides()
        cls.spots = sc_sites.inner_spots()

    def test_every_area_is_whole(self):
        self.assertTrue(self.lib["areas"])
        with open(os.path.join(HERE, "sc_assets.json"), encoding="utf-8") as fh:
            pics = set(json.load(fh)["items"]["inside-1"])
        names = set()
        for a, d in self.lib["areas"].items():
            self.assertTrue(d["name"] and d["f"] and len(d["all"]) == 4, a)
            names |= {"in-" + a} | {f"in-{a}-{i}" for i in range(len(d["f"]))}
            self.assertEqual(len({f["n"] for f in d["f"]}), len(d["f"]), a)
            for f in d["f"]:
                self.assertTrue(f["f"].startswith("M") and f["p"][2] > 5 and f["p"][3] > 5 and f["z"] < f["hi"], (a, f["n"]))
        self.assertEqual({n.lower() for n in names}, pics)
        with open(os.path.join(HERE, "csr.spec"), encoding="utf-8") as fh:
            self.assertIn(sc_sites.INSIDE, fh.read())

    def test_every_place_is_in_the_list(self):
        """a place of the plans that sc_poi_data.py no longer has would never be found"""
        self.assertEqual({(b or s, ",".join(map(str, p))) for _, _, b, s, p in self.spots}, {(w, at) for w, L in self.lib["places"].items() for at in L})
        self.assertEqual({a for L in self.lib["places"].values() for q in L.values() for a in q}, set(self.lib["areas"]))

    def test_the_sheet_keeps_the_areas_apart(self):
        for i, n, b, s, p in self.spots[::9]:
            d = sc_sites.inside(b or s, p)
            box = [(q["mid"][0] - q["w"] / 2, q["mid"][0] + q["w"] / 2, q["mid"][1] - q["l"] / 2, q["mid"][1] + q["l"] / 2) for q in d["in"]]
            for (_, r, *_), (x, *_) in zip(box, box[1:]):
                self.assertGreater(x - r, 30, n)
            for k in MARKS:
                for q in d[k]:
                    x, y = q[1 if k in "tnv" else 0:][:2]
                    self.assertTrue(any(l - 2 <= x <= r + 2 and lo - 2 <= y <= hi + 2 for l, r, lo, hi in box), (n, k, q))

    def test_no_direction_and_no_place_of_yours(self):
        """which way they lie is not proven"""
        for i, n, b, s, p in self.spots[::9]:
            d = sc_sites.live(i)
            self.assertEqual((d["north"], d["at"], d["inn"]), (None, [], 1), n)
            self.assertEqual(len(d["areas"]), len(d["h"]))

    def test_where_it_is_offered(self):
        i, n, b, s, p = next(q for q in self.spots if q[2] is None)
        km = [v / 1000 for v in p]
        self.assertEqual(sc_sites.near_inside(at=[km[0] + 3, *km[1:]])["m"], 3000)
        self.assertIsNone(sc_sites.near_inside(at=[km[0] + 40, *km[1:]]))
        self.assertIsNone(sc_sites.near_inside(name="New Babbage"))
        self.assertIsNone(sc_sites.near_inside(name=None))
        self.assertIsNone(sc_sites.near_inside())
        self.assertIsNone(sc_sites.live(sc_sites.INNER - 1))
        self.assertIsNone(sc_sites.live(999999))

    def test_the_page_answers(self):
        cat, (rev, _) = sc_csr_data.catalog(), D.places_gz()
        listed = set(D.places(cat, poi)["d"])
        for i, p in enumerate(cat.rows):
            mine = sc_sites.inside_of(p["body"] or p["sys"], p["xyz"])
            if mine:
                self.assertIn(i, listed)
        code, body = D.site_answer({"i": str(i := next(i for i, p in enumerate(cat.rows) if p["name"] == "QV Logistics Station")), "rev": rev})
        d = json.loads(body)
        self.assertEqual((code, d["inn"]), (200, 1))
        self.assertTrue(d["key"].startswith("m"))


@unittest.skipUnless(NODE, "node not installed")
class OnKestrel(unittest.TestCase):
    def js(self, expr):
        i = next(q for q in sc_sites.inner_spots() if len(sc_sites.inside_of(q[2] or q[3], q[4])) > 1)[0]
        js = sc_slate_plan.PLAN_JS
        src = STUB + js[:js.index("window.K7PLAN=K7PLAN")] + ";const D=" + json.dumps(sc_sites.live(i)) + ";K7PLAN.load(D,D);process.stdout.write(JSON.stringify(%s))" % expr
        r = subprocess.run([NODE, "-"], input=src, capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        return json.loads(r.stdout)

    def test_the_plan_loads_without_a_position(self):
        n, you, near, at = self.js("[K7PLAN.S.B.length,K7PLAN.S.you,K7PLAN.tick(1).near.length,K7PLAN.planAt(1,2,3)]")
        self.assertGreater(n, 1)
        self.assertEqual((you, near, at), (None, 0, None))

    def test_a_squad_member_has_no_place_on_it(self):
        self.assertIsNone(self.js("(K7PLAN.setFloor({b:K7PLAN.S.B[0],i:0}),K7PLAN.planAt(-41,696,-716,'Nyx I'))"))

    def test_site_steps_through_it_and_the_sites_round_you(self):
        """offered, never opened by itself. The same taps as for a site nearby"""
        i = next(q for q in sc_sites.inner_spots() if len(sc_sites.inside_of(q[2] or q[3], q[4])) > 1)[0]
        js = sc_slate_plan.PLAN_JS
        pick = js[js.index("function planPick("):js.index("function planPoll(")]
        src = ("let polls=0;const foot=true,LP={at:null,pick:null,view:null,on:false,slow:{on:true}},planPoll=()=>{const V=MODEL.log.server;LP.at=planPick(V);LP.on=!!LP.at&&LP.view!==false;polls++};"
               "let MODEL={log:{server:{shard:'a',close:[{i:%d,n:'Station'},{i:5,n:'Outpost'}]}}};" % i + pick +
               "const out=[];planPoll();out.push(LP.on);for(let k=0;k<3;k++){planNext();out.push(LP.at.i)}"
               "MODEL.log.server.shard='b';planPoll();out.push(LP.at);planNext();MODEL.log.server.site={i:7};planPoll();out.push(LP.at.i,planNext());process.stdout.write(JSON.stringify(out))")
        r = subprocess.run([NODE, "-"], input=src, capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        self.assertEqual(json.loads(r.stdout), [False, i, 5, i, None, 7, False])

    def test_the_poll_offers_it_and_never_names_it_as_your_site(self):
        import types
        from unittest import mock
        import sc_stats
        _, n, _, _, p = next(q for q in sc_sites.inner_spots() if q[1] == "Checkmate")
        pos = {**{k: v / 1e9 for k, v in zip("xyz", p)}, "id": "s", "t": 1e12, "err": 0, "src": "screen"}
        for reader, place, offered in ((types.SimpleNamespace(ground=None, pos=pos, pop=None, mem=None, facing=None, shown=None, rough=None, turns=types.SimpleNamespace(map={})), None, True), (None, "Checkmate Station", True), (None, "New Babbage", False)):
            log = {"server": {"shard": "s", "t": 1}, "place": place}
            with mock.patch.object(sc_stats, "_SHARD_READER", reader), mock.patch.object(sc_stats, "_SHARD_NAMES", types.SimpleNamespace(map={})), mock.patch.object(sc_stats, "_SITE_HOLD", sc_sites.Hold()), \
                    mock.patch.object(sc_stats.sc_livelog, "get_state", lambda *a: log), mock.patch.object(sc_stats.sc_livelog, "share_ages", lambda s: s):
                srv = sc_stats.live_payload(lambda: {"snapshot": {}})["log"]["server"]
            self.assertNotIn("site", srv)
            self.assertEqual([c["n"] for c in srv.get("close", [])], [n] if offered else [])

    def test_the_header_says_there_is_no_position(self):
        self.assertEqual(sc_slate_plan.PLAN_JS.count("NO POSITION</i>"), 2)

    def test_areas_side_by_side_are_no_distances(self):
        """the round picture of a site would show them as if they lay so"""
        self.assertIn("!d.inn&&(n('t')||n('w'))?secBox('Approach'", sc_csr_site.SITE_JS)

    def test_every_level_has_a_short_key(self):
        """two levels of an area never share the word on their key"""
        import re
        for a, d in sc_sites.insides()["areas"].items():
            keys = [(re.findall(r"\d+$", f["n"]) or [f["n"].split(" ")[0]])[0] for f in d["f"]]
            self.assertEqual(len(keys), len(set(keys)), a)
            self.assertTrue(all(len(k) <= 11 for k in keys), a)
            self.assertEqual([f["z"] for f in d["f"]], sorted(f["z"] for f in d["f"]), a)
            self.assertLess(d["o"], len(d["f"]), a)

    def test_both_pages_ask_for_the_right_pictures(self):
        for js in (sc_csr_site.SITE_JS, sc_slate_plan.PLAN_JS):
            self.assertIn("startsWith('in-')?'inside':'slice'", js)


if __name__ == "__main__":
    unittest.main()
