"""Plans of the outposts on Stanton's and Pyro's planets and moons: every one stands where its place is, and a position on it is found again."""
import json
import math
import os
import re
import shutil
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import sc_csr_data  # noqa: E402
import sc_csr_placedata as D  # noqa: E402
import sc_poi_data as poi  # noqa: E402
import sc_sites  # noqa: E402
import sc_slate_plan  # noqa: E402

NODE = shutil.which("node")


def turn(q, v):
    w, a, b, c = q
    t = [2 * (b * v[2] - c * v[1]), 2 * (c * v[0] - a * v[2]), 2 * (a * v[1] - b * v[0])]
    return [v[0] + w * t[0] + b * t[2] - c * t[1], v[1] + w * t[1] + c * t[0] - a * t[2], v[2] + w * t[2] + a * t[1] - b * t[0]]


class DataTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.d = sc_sites.outposts()
        cls.all = [(b, k, s) for b, L in cls.d["sites"].items() for k, s in L.items()]

    def test_every_one_is_a_place_of_the_list(self):
        self.assertGreater(len(self.all), 200)
        for b, k, s in self.all:
            self.assertIn(k, {",".join(str(round(v)) for v in r[3:6]) for r in poi.PLACES[b]})
            self.assertLess(math.dist(s["at"][:3], [int(v) for v in k.split(",")]), 3)
            self.assertAlmostEqual(sum(v * v for v in s["at"][3:]), 1, 4)
            self.assertTrue(s["x"])

    def test_up_on_the_plan_is_up_on_the_planet(self):
        """the site's own up points away from the planet's middle, and its north lies along the ground towards the pole"""
        for b, k, s in self.all:
            p, q = s["at"][:3], s["at"][3:]
            r = math.hypot(*p)
            up = turn(q, [0, 0, 1])
            self.assertGreater(sum(a * c for a, c in zip(up, p)) / r, .9, (b, k))
            if abs(p[2]) / r < .95:
                a = math.radians(s["north"])
                n = turn(q, [math.cos(a), math.sin(a), 0])
                self.assertGreater(n[2], 0, (b, k))

    def test_every_piece_has_its_picture_and_its_floors(self):
        with open(os.path.join(ROOT, "sc_assets.json"), encoding="utf-8") as fh:
            pics = set(json.load(fh)["items"]["outpost-1"])
        names = set(self.d["tiles"]) | {f"{b}-{i}" for b, v in self.d["floors"].items() for i in range(len(v["f"]))}
        self.assertEqual({n.lower() for n in names}, pics)
        self.assertEqual({q[0] for *_, s in self.all for q in s["x"]}, set(self.d["tiles"]))
        self.assertEqual({q[0] for *_, s in self.all for q in s["h"]}, set(self.d["floors"]))
        for f in (f for v in self.d["floors"].values() for f in v["f"]):
            self.assertTrue(f["hi"] > f["z"] and f["p"][2] > 0 and f["p"][3] > 0 and re.match(r"M-?\d", f["f"]))

    def test_in_the_exe(self):
        with open(os.path.join(ROOT, "csr.spec"), encoding="utf-8") as fh:
            self.assertIn(sc_sites.OUTPOSTS, fh.read())


@unittest.skipUnless(NODE, "node not installed")
class KestrelTests(unittest.TestCase):
    def test_a_building_goes_by_its_name(self):
        js = re.search(r"plB=(b=>.*?\|\|'Building'),plNow", sc_slate_plan.PLAN_JS)[1]
        d = {"h": [["o-s1-b0", 1, 2, 0, 0], ["o-hab-b0", 5, 6, 0, 90], ["o-hab-b0", 50, 60, 0, 0]], "b": [["Garage", 0, 0], ["Housing", 0, 0], ["Storage", 0, 0]]}
        src = ("const LP={d:%s},PL_B={command:'Command Building'},plB=%s;process.stdout.write(JSON.stringify([['o-s1-b0',1,-2],['o-hab-b0',5,-6],['o-hab-b0',50,-60],"
               "['command_occu_001',0,0],['x_1',0,0]].map(([t,x,y])=>plB({t,x,y}))))" % (json.dumps(d), js))
        r = subprocess.run([NODE, "-"], input=src, capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr[-500:])
        self.assertEqual(json.loads(r.stdout), ["Garage", "Housing", "Storage", "Command Building", "Building"])

    def test_names_and_buildings_go_together(self):
        for b, L in sc_sites.outposts()["sites"].items():
            for k, s in L.items():
                self.assertEqual(len(s["b"]), len(s["h"]), (b, k))


class LiveTests(unittest.TestCase):
    def test_you_are_at_the_one_you_stand_in(self):
        for body, L in sc_sites.outposts()["sites"].items():
            for k in list(L)[::7]:
                x, y, z = (int(v) / 1000 for v in k.split(","))
                at = sc_sites.near(body, x, y, z)
                self.assertGreater(at["i"], sc_sites.OUTER)
                self.assertLess(at["i"], sc_sites.INNER)
                d = sc_sites.live(at["i"])
                self.assertEqual((d["body"], d["name"]), (body, at["n"]))
                self.assertNotIn("inn", d)
                self.assertFalse({"q", "in", "key"} & set(d))
        self.assertIsNone(sc_sites.near("Hurston", 0, 0, 1))
        self.assertEqual(sc_sites.near("Nyx I", -765.087, 124.076, 636.478)["n"], "Liberated Stronghold Illyana")

    def test_numbers_are_their_own(self):
        sc_sites.near("Hurston", 0, 0, 1)
        n = [q[0] for L in sc_sites._OUTER.values() for q in L]
        self.assertEqual(len(n), len(set(n)))
        self.assertLess(max(n), sc_sites.INNER)
        self.assertIsNone(sc_sites.live(sc_sites.OUTER))

    def test_the_site_page_opens_it(self):
        rows, (rev, _) = sc_csr_data.catalog().rows, D.places_gz()
        for name, faction in (("Ashland", False), ("Jumptown", True)):
            i = next(i for i, p in enumerate(rows) if p["name"] == name)
            code, body = D.site_answer({"i": str(i), "rev": rev})
            s = json.loads(body)
            self.assertEqual((code, s["hostile"]), (200, faction))
            self.assertTrue(s["in"] and all(b["name"] for b in s["in"]))
            self.assertEqual(len({b["name"] for b in s["in"]}), len(s["in"]))
            self.assertIsNotNone(s["north"])


if __name__ == "__main__":
    unittest.main()
