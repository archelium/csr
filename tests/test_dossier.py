"""What a mission to a site is planned with: people by difficulty, floors, landing room, cover, gravity and air."""
import json
import os
import re
import shutil
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import sc_air  # noqa: E402
import sc_csr_data  # noqa: E402
import sc_csr_places  # noqa: E402
import sc_csr_placedata as D  # noqa: E402
import sc_csr_site  # noqa: E402
import sc_poi_data as poi  # noqa: E402
import sc_sites  # noqa: E402

NODE = shutil.which("node")


def ask(name):
    rows, (rev, _) = sc_csr_data.catalog().rows, D.places_gz()
    code, body = D.site_answer({"i": str(next(i for i, p in enumerate(rows) if p["name"] == name)), "rev": rev})
    assert code == 200
    return json.loads(body)


class SpawnTests(unittest.TestCase):
    def test_the_easy_lists_are_the_people_on_the_map(self):
        """two scripts read the same closets, the numbers have to meet"""
        for k, s in sc_sites.load()["sites"].items():
            if s["f"] and "q" in s and s["q"]:
                shown = {}
                for x in s["s"]:
                    for w, n in x[3].items():
                        shown[w] = shown.get(w, 0) + n
                self.assertEqual(s["q"].get("Easy" if s["f"] in sc_sites.HOSTILE else "Social", {}), shown, k)

    def test_difficulties_stand_only_where_fighters_are(self):
        for s in sc_sites.load()["sites"].values():
            if s.get("q"):
                self.assertLessEqual(set(s["q"]), {"Easy", "Medium", "Hard"} if s["f"] in sc_sites.HOSTILE else {"Social"})
                self.assertLessEqual(set(s.get("d2", [])), {600, 1200})

    def test_nothing_is_said_without_a_faction(self):
        self.assertFalse([k for k, s in sc_sites.load()["sites"].items() if not s["f"] and s.get("q")])


class GroundTests(unittest.TestCase):
    def test_landing_room(self):
        s = ask("Covalex Shipping J9ND20")
        self.assertEqual(sum(p[2] for p in s["pads"]), len(s["l"]))
        sizes = sc_csr_data._sizes()
        for w, h, _, ship in s["pads"]:
            self.assertTrue(ship)
            with open(os.path.join(ROOT, "sc_ships_game.json"), encoding="utf-8") as fh:
                named = json.load(fh)["ships"]
            a, b, _ = next(v for c, v in sizes.items() if named.get(c, {}).get("name") == ship)
            self.assertTrue(max(a, b) <= max(w, h) and min(a, b) <= min(w, h), ship)

    def test_a_pad_no_ship_fits_names_none(self):
        self.assertEqual(sc_csr_data.fits(2, 2), "")

    def test_every_pad_has_its_free_part(self):
        lib = sc_sites.plans()
        self.assertEqual({k for k in lib["tiles"] if "landing_pad" in k}, set(lib["pads"]))
        for k, (w, h) in lib["pads"].items():
            m = int(re.search(r"_(\d+)m_", k)[1])
            self.assertTrue(m * .35 < w <= h < m, k)

    def test_cover_and_no_pads_at_illyana(self):
        s = ask("Liberated Stronghold Illyana")
        self.assertEqual(s["pads"], [])
        self.assertEqual(s["c"].get("cover", 0), sum("_cover_" in x[0] for x in s["x"]))


class AirTests(unittest.TestCase):
    def test_every_body(self):
        self.assertLessEqual(set(sc_air.AIR), set(poi.BODIES))
        self.assertEqual(sc_air.AIR["Nyx I"], (1.0, 1.1, 21))     # CSR's own recordings: 1.0 g, 1.1 atm
        self.assertTrue(all(0 < g <= 1 and 0 < a <= 3 and (o is None or 0 <= o <= 100) for g, a, o in sc_air.AIR.values()))

    @unittest.skipUnless(NODE, "node not installed")
    def test_the_rows(self):
        js = sc_csr_places.PLACES_JS
        js = js[js.index("const plAir="):js.index("function placesDetail()")]
        src = ("const PLC={air:{A:[1,1.1,21],B:[.36,.6,0],C:[1,.9,null]}};let B=['A',0,'',1000],X=[1000500,0,0];const pBody=()=>B,pXyz=()=>X;" + js +
               "const o=[plAir(0)];B=['B',0,'',1000];o.push(plAir(0));B=['C',0,'',1000];o.push(plAir(0));X=[1200000,0,0];o.push(plAir(0));B=null;o.push(plAir(0));process.stdout.write(JSON.stringify(o))")
        r = subprocess.run([NODE, "-"], input=src, capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr[-600:])
        self.assertEqual(json.loads(r.stdout), [[["Gravity and Air", t]] for t in ("1 g, 1.1 atm, 21% Oxygen", "0.36 g, 0.6 atm, No Oxygen", "1 g, 0.9 atm")] + [[], []])


class PageTests(unittest.TestCase):
    def test_the_page_has_the_rows(self):
        for t in ("'Landing Pads','By Model Size'", "secBox('Buildings'", "Mission Difficulty ${k}", "Next Spawn After", "Cover Groups Outside", "siteAir(i)"):
            self.assertIn(t, sc_csr_site.SITE_JS)

    def test_no_empty_card(self):
        """no picture and nothing to say about the ground: no card, and no picture slot without a picture"""
        self.assertIn("const side=[d.key||p[PR.PIC]||siteAir(i).length?secBox(", sc_csr_site.SITE_JS)
        self.assertIn("${d.key||p[PR.PIC]?`<span class=\"s-slot\"", sc_csr_site.SITE_JS)

    def test_kestrel_does_not_load_them(self):
        i = next(q[0] for q in sc_sites.spots() if q[1] == "Liberated Stronghold Illyana")
        self.assertFalse({"q", "d2", "pads"} & set(sc_sites.live(i)))

    def test_in_the_exe(self):
        with open(os.path.join(ROOT, "csr.spec"), encoding="utf-8") as fh:
            self.assertIn('"sc_air"', fh.read())


if __name__ == "__main__":
    unittest.main()
