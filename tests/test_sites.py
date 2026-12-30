"""The site page's data: what the game files say about the places of Nyx I."""
import json
import os
import re
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import sc_csr_data  # noqa: E402
import sc_csr_placedata as D  # noqa: E402
import sc_csr_site  # noqa: E402
import sc_poi_data as poi  # noqa: E402
import sc_poi_made  # noqa: E402
import sc_sites  # noqa: E402

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


class Sites(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cat = sc_csr_data.catalog()
        cls.d = D.places(cls.cat, poi)
        cls.rev, _ = D.places_gz()
        cls.ill = next(i for i, p in enumerate(cls.cat.rows) if p["name"] == "Liberated Stronghold Illyana")

    def ask(self, i, rev=None):
        code, body = D.site_answer({"i": str(i), "rev": rev or self.rev})
        return code, json.loads(body)

    def test_illyana(self):
        """checked against the game's own files by hand, and the colors by the player who was there"""
        code, s = self.ask(self.ill)
        self.assertEqual((code, s["faction"], s["hostile"]), (200, "First Legion", True))
        self.assertEqual(sorted(t[0] for t in s["t"]), [1, 1, 3, 3, 6, 6, 8, 8, 8])
        self.assertEqual((len(s["w"]), len(s["s"]), len(s["k"]), len(s["l"])), (5, 42, 22, 0))
        self.assertEqual(sum(sum(x[3].values()) for x in s["s"]), 97)
        self.assertEqual((s["c"]["safe"], s["c"]["term"], s["c"]["elev"]), (4, 20, 2))
        self.assertEqual(s["guns"]["8"], [7628, 150, 2916, 255150])
        self.assertIn("Command Building", [b[0] for b in s["b"]])

    def test_every_listed_site_answers(self):
        self.assertGreater(len(self.d["d"]), 800)
        for i in self.d["d"][::9] + self.d["d"][-1:]:
            code, s = self.ask(i)
            self.assertEqual(code, 200)
            if s.get("inn"):
                continue
            self.assertIsNotNone(s["north"], self.cat.rows[i]["name"])
            self.assertEqual(self.cat.rows[i]["body"] == "Nyx I", s["key"][1:] in sc_sites.load()["sites"], self.cat.rows[i]["name"])
            self.assertTrue(all(s["guns"][str(t[0])] for t in s["t"]))

    def test_the_frame_puts_a_known_door_on_its_floor(self):
        """the site's frame turned back gives the plan's own metres: its zero is the plan's middle less the offset"""
        _, s = self.ask(self.ill)
        x, y, z, *q = s["at"]
        self.assertEqual([round(v) for v in (x, y, z)], [-765087, 124076, 636478])
        self.assertAlmostEqual(sum(v * v for v in q), 1, 5)
        self.assertEqual({round((k[2] + 1) / 4) for k in s["k"]}, {0, 1, 8, 9, 10} & {round((k[2] + 1) / 4) for k in s["k"]})
        self.assertTrue(all(abs(p[1]) < 700 and abs(p[2]) < 700 for p in s["t"]))

    def test_every_site_has_its_plan(self):
        """every piece of every site has a drawing but for freight elevators and pieces with nothing to see"""
        lib, none = sc_sites.plans(), {"freight_elevator_occu_001", "ht_a_game_logic_020m_001", "org_a_creature_quasi_020m_001", "org_a_creature_quasi_040m_001"}
        sites = sc_sites.load()["sites"]
        self.assertEqual({q[0] for s in sites.values() for q in s["x"]} - set(lib["tiles"]) - none, set())
        self.assertEqual({q[0] for s in sites.values() for q in s["h"]} - set(lib["floors"]) - none, set())
        self.assertTrue(all(any(q[0] in lib["tiles"] for q in s["x"]) for s in sites.values()))
        with open(os.path.join(HERE, "csr.spec"), encoding="utf-8") as fh:
            self.assertIn(sc_sites.PLANS, fh.read())

    def test_every_slice_has_its_picture(self):
        with open(os.path.join(HERE, "sc_assets.json"), encoding="utf-8") as fh:
            pics = set(json.load(fh)["items"]["slice-1"])
        lib = sc_sites.plans()
        names = set(lib["tiles"]) | {f"{b}-{i}" for b, v in lib["floors"].items() for i in range(len(v["f"]))}
        self.assertEqual({n.lower() for n in names}, pics)
        self.assertTrue(all(len(p) == 4 and p[2] > 0 and p[3] > 0 for p in list(lib["tiles"].values()) + [f["p"] for v in lib["floors"].values() for f in v["f"]]))
        self.assertIn("picSrc(name.startsWith('in-')?'inside':name.startsWith('o-')?'outpost':'slice',name,1)", sc_csr_site.SITE_JS)

    def test_floor_plans_of_illyana(self):
        _, s = self.ask(self.ill)
        self.assertEqual([b["name"] for b in s["in"]].count("Command Building"), 1)
        b = next(b for b in s["in"] if b["name"] == "Command Building")
        self.assertEqual([f["n"] for f in s["floors"][b["t"]]], ["Ground", "Second", "Third", "Fourth", "Fifth"])
        # rooms the game names lie on their building, and the VIP Room on the fourth floor
        x, y, h = next(n[1:] for n in s["n"] if n[0] == "VIP Room")
        self.assertTrue(abs(x - b["mid"][0]) < b["size"][0] / 2 and abs(y - b["mid"][1]) < b["size"][1] / 2)
        f = s["floors"][b["t"]][3]
        self.assertTrue(f["z"] - .2 < h - b["h"] < f["hi"])

    def test_every_building_has_its_own_name(self):
        for k in sc_sites.load()["sites"]:
            names = [b["name"] for b in sc_sites.site("m" + k, (0, 0, 0))["in"]]
            self.assertEqual(len(names), len(set(names)), k)
            self.assertTrue(all(names))

    def test_the_page_knows_every_floor(self):
        named = set(re.findall(r"(\w+):\['\w+ Floor'", sc_csr_site.SITE_JS))
        self.assertEqual({f["n"] for b in sc_sites.plans()["floors"].values() for f in b["f"]} - named, set())

    def test_an_old_page_or_a_place_without_one_gets_nothing(self):
        self.assertEqual(self.ask(self.ill, "00000000")[0], 404)
        self.assertEqual(self.ask(next(i for i, p in enumerate(self.cat.rows) if p["name"] == "New Babbage"))[0], 404)
        for i in ("-1", "x", "999999"):
            self.assertEqual(self.ask(i)[0], 404)

    def test_only_outlaw_factions_are_enemies(self):
        got = {}
        for i in self.d["d"]:
            _, s = self.ask(i)
            if self.cat.rows[i]["body"] == "Nyx I":
                got.setdefault(s["faction"], set()).add(s["hostile"])
        self.assertEqual({f for f, h in got.items() if h == {True}}, {"First Legion", "Outlaws", "Moraine", "Shattered Blade"})
        self.assertTrue(all(len(h) == 1 for h in got.values()))

    def test_the_app_serves_it(self):
        """the route stands in the page server, and a place without a photo gets its made picture"""
        from unittest import mock
        import sc_stats
        with open(sc_stats.__file__, encoding="utf-8") as fh:
            src = fh.read()
        self.assertRegex(src, r'elif p == "/api/site":\n.*\n\s+self\._send\(\*sc_csr_placedata\.site_answer\(')
        self.assertIn("fetch(`/api/site?i=", sc_stats.render_html({}))
        asked = []
        with mock.patch.object(sc_stats.sc_assets, "get", lambda n, k: asked.append((n, k)) or (b"x" if n == "made-480" else None)):
            self.assertEqual(sc_stats.asset_answer("/api/pic?k=place&s=480&c=Liberated%20Stronghold%20Illyana")[0], 200)
        self.assertEqual(asked[-1], ("made-480", sc_poi_made.by_name("Liberated Stronghold Illyana")))

    def test_marks_are_named_for_what_they_are(self):
        self.assertIn("Enemy Spawn", sc_csr_site.SITE_JS)
        self.assertNotIn("Spawn Closet", sc_csr_site.SITE_JS)

    def test_the_page_knows_every_kind_of_fighter(self):
        kinds = {k for s in sc_sites.load()["sites"].values() for x in s["s"] for k in x[3] if k.startswith("combatant_")}
        named = set(re.findall(r"(combatant_\w+):\[", sc_csr_site.SITE_JS))
        self.assertEqual(kinds - named, set())


if __name__ == "__main__":
    unittest.main()
