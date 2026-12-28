"""Ores by place, refinery orders and the ORES and REFINERY cards."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest

import sc_csr_mine
import sc_live_files
import sc_livelog
import sc_mining
import sc_poi_data
import sc_slate_mine

NODE = shutil.which("node")
D = sc_mining.data()


def snap(*path):
    return {"actor": {"state": {"location": {"hierarchy": [{"id": i, "display_name": n} for i, n in path]}}}}


NYX, STN, PYR = ("NyxSolarSystem", "Nyx System"), ("StantonSolarSystem", "Stanton System"), ("PyroSolarSystem", "Pyro System")


class Data(unittest.TestCase):
    def test_every_ore_has_a_number(self):
        for code, name, sysn, ship, veh, hand, ref in D["places"]:
            self.assertIn(sysn, ("stanton", "pyro", "nyx"))
            self.assertIn(ref, {r[0] for r in D["refineries"] if r[1] == sysn} | {None})
            for ore in ship:
                self.assertGreater((D["nyx"] if code == "nyx1" else D["ores"])[ore], 1000, (name, ore))
            for g in veh + hand:
                self.assertIn(g, D["gems"])
        self.assertEqual({v[0] for v in D["gems"].values() if v[1] == "veh"}, {4000})
        self.assertEqual({v[0] for v in D["gems"].values() if v[1] == "hand"}, {3000})

    def test_shares_add_up(self):
        for p in D["places"]:
            if p[0] != "nyx1":
                self.assertAlmostEqual(sum(p[3].values()), 100, delta=3, msg=p[1])

    def test_nyx_one_has_its_own_numbers(self):
        self.assertEqual((D["ores"]["Tin"], D["nyx"]["Tin"]), (4195, 2098))
        self.assertEqual({p[0]: p for p in D["places"]}["stanton2b"][3], {"Silicon": 35, "Quartz": 35, "Agricium": 28, "Quantainium": 2})

    def test_bodies_and_refineries(self):
        codes = {p[0] for p in D["places"]}
        for name, b in sc_poi_data.BODIES.items():
            if name not in ("ArcCorp", "Crusader", "Pyro V", "Nyx II", "Nyx III"):
                self.assertIn(b["code"], codes, name)
        self.assertEqual(len(D["refineries"]), 20)
        self.assertLess(os.path.getsize(os.path.join(os.path.dirname(sc_mining.__file__), "sc_ores.json")), 20000)


class Where(unittest.TestCase):
    def test_body(self):
        self.assertEqual(sc_mining.where(snap(NYX, ("NyxStar", "Nyx"), ("Nyx1", "Nyx I"))), "nyx1")
        self.assertEqual(sc_mining.where(snap(STN, ("StantonStar", "Stanton"), ("Stanton2", "Crusader"), ("Stanton2b", "Daymar"))), "stanton2b")

    def test_old_city_at_the_end_is_not_the_place(self):
        self.assertEqual(sc_mining.where(snap(NYX, ("NyxStar", "Nyx"), ("Nyx1", "Nyx I"), ("Stanton4_NewBabbage", "New Babbage"))), "nyx1")

    def test_stations(self):
        w = lambda s, pid, name: sc_mining.where(snap(s, ("Star", "Star"), (pid, name)))
        self.assertEqual(w(STN, "RR_ARC_L1", "ARC-L1 Wide Forest Station"), "stanton3_l1")
        self.assertEqual(w(PYR, "x", "Checkmate"), "pyro2_l4")
        self.assertEqual(w(NYX, "AsteroidClusterBase_Nyx_Social_Keeger_002", "People's Service Station Delta"), "nyx_keegerbelt")
        self.assertIsNone(w(NYX, "RR_JP_NyxCastra", "Stanton Gateway"))

    def test_open_space_by_position(self):
        p = next(r for r in sc_poi_data.SPACE["stanton"] if r[0] == "ARC L1")
        pos = lambda dx, age: {"server": {"pos": {"x": p[3] / 1e9 + dx, "y": p[4] / 1e9, "z": 0, "age": age}}}
        s = snap(STN, ("StantonStar", "Stanton"))
        self.assertEqual(sc_mining.where(s, pos(.004, 3)), "stanton3_l1")
        self.assertIsNone(sc_mining.where(s, pos(.004, 900)))
        self.assertIsNone(sc_mining.where(s, pos(1, 3)))

    def test_nothing_known(self):
        for s in (None, {}, snap(), {"actor": {"state": {"location": {"hierarchy": None}}}}):
            self.assertIsNone(sc_mining.where(s))
            self.assertIsNone(sc_mining.refinery_here(s))

    def test_refinery_names(self):
        self.assertEqual(sc_mining.station("MIC-L1 Shallow Frontier Station"), "MIC-L1")
        self.assertEqual(sc_mining.station("Stanton Gateway", "nyx"), "Stanton Gateway (Nyx)")
        self.assertEqual(sc_mining.station("Orbituary"), "Orbituary")
        self.assertEqual(sc_mining.station("Ruin Station", "pyro"), "Ruin")
        self.assertEqual(sc_mining.station("Somewhere New"), "Somewhere New")
        self.assertEqual(sc_mining.refinery_here(snap(NYX, ("NyxStar", "Nyx"), ("x", "Levski"))), "Levski")
        self.assertIsNone(sc_mining.refinery_here(snap(STN, ("StantonStar", "Stanton"), ("x", "ARC-L3 Modern Express Station"))))


class Need(unittest.TestCase):
    def test_open_ones_with_the_recipes_name(self):
        L = [["Tin", "1.20 SCU", False, "HAVEN"], ["Iron", "2.08 SCU", True, "x"], ["Pressurized Ice", "1.80 SCU", False, "x"], ["Glacosite", "170", False, "x"],
             ["Degnous Root", "1", False, "x"]]
        self.assertEqual(sc_mining.need(L), {"Tin": "1.20 SCU", "Ice": "1.80 SCU", "Glacosite": "170"})
        self.assertEqual(sc_mining.need(None), {})


class Orders(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.t = 1_800_000_000.0
        self.r = self.new()

    def new(self):
        return sc_mining.Refinery(lambda: os.path.join(self.dir.name, sc_mining.FILE), now=lambda: self.t)

    def add(self, st="MIC-L1", m=60):
        r = self.r.act("me", {"do": "add", "st": st, "min": m})
        self.assertTrue(r["ok"])
        return next(o for o in r["orders"] if o["st"] == st)

    def hear(self, t=None, st="MIC-L1 Shallow Frontier Station", n=1, login=False):
        self.r.listen("me", [{"t": self.t if t is None else t, "n": n, "st": st, "login": login}])
        return self.r.orders("me")

    def test_counts_down_to_ready_and_survives_a_restart(self):
        self.add(m=90)
        self.t += 1800
        o = self.new().orders("me")[0]
        self.assertEqual((o["ready"], o["left"], o["all"]), (False, 3600, 5400))
        self.t += 3601
        self.assertTrue(self.new().orders("me")[0]["ready"])

    def test_the_games_line_closes_the_order(self):
        self.add(m=60)
        self.t += 3300
        L = self.hear()
        self.assertEqual([(o["st"], o["ready"], o["log"]) for o in L], [("MIC-L1", True, True)])

    def test_a_much_later_order_stays_open(self):
        self.add(m=600)
        self.assertEqual([o["ready"] for o in self.hear()], [True, False])

    def test_one_line_counts_once(self):
        t = self.t
        self.assertEqual(len(self.hear(t)), 1)
        self.r = self.new()
        self.assertEqual(len(self.hear(t)), 1)

    def test_login_line_is_no_second_order(self):
        self.hear(login=True)
        for _ in range(3):
            self.t += 7200
            self.assertEqual(len(self.hear(login=True)), 1)
        self.t += 7200
        self.assertEqual(len(self.hear()), 2)

    def test_login_line_for_an_order_whose_time_is_over(self):
        self.add(m=30)
        self.t += 9000
        self.assertEqual(len(self.hear(login=True)), 1)

    def test_line_after_clear_brings_nothing_back(self):
        o = self.add(m=10)
        self.t += 601
        self.assertEqual(self.r.act("me", {"do": "clear", "id": o["id"]})["orders"], [])
        self.t += 30
        self.assertEqual(self.hear(), [])

    def test_several_at_once(self):
        self.assertEqual(len(self.hear(n=2)), 2)

    def test_bad_orders(self):
        for b in (None, [], {}, {"do": "add"}, {"do": "add", "st": "Moon", "min": 5}, {"do": "add", "st": "Levski", "min": 0}, {"do": "add", "st": "Levski", "min": True},
                  {"do": "add", "st": "Levski", "min": 6000}, {"do": "add", "st": ["Levski"], "min": 5} and {"do": "add", "st": "x" * 900, "min": 5}, {"do": "clear", "id": "nope"}):
            self.assertFalse(self.r.act("me", b)["ok"], b)
        self.assertEqual(self.r.act(None, {"do": "add", "st": "Levski", "min": 5})["status"], "NO_ACCOUNT")

    def test_full(self):
        for _ in range(sc_mining.MOST):
            self.add(m=5)
        self.assertEqual(self.r.act("me", {"do": "add", "st": "Levski", "min": 5})["status"], "FULL")

    def test_accounts_are_apart_and_a_broken_file_is_kept(self):
        self.add()
        self.assertEqual(self.r.orders("PTU/me"), [])
        p = os.path.join(self.dir.name, sc_mining.FILE)
        with open(p, "w") as fh:
            fh.write("{broken")
        self.assertEqual(self.new().orders("me"), [])
        self.assertTrue(os.path.exists(p + ".bad"))

    def test_odd_file(self):
        for d in ([], {"acct": []}, {"acct": {"me": {"orders": [1, {"id": "a", "st": "x", "t1": "z"}]}}}, {"acct": {"me": {"orders": 5}}}):
            self.assertEqual([o for a in sc_mining.clean(d)["acct"].values() for o in a["orders"]], [])


class Log(unittest.TestCase):
    LINE = '<2026-07-10T{}Z> [Notice] <SHUDEvent_OnNotification> Added notification "A Refinery Work Order has been Completed at MIC-L1 Shallow Frontier Station: " [3] to queue. New queue size: 4, MissionId: [00000000-0000-0000-0000-000000000000], ObjectiveId: [] [Team_CoreGameplayFeatures][Missions][Comms]\n'

    def test_login_and_later(self):
        s = sc_livelog.LogState()
        s.feed(self.LINE.format("09:45:59.550"))
        s.feed("<2026-07-10T09:46:06.876Z> Loading screen for pu : SC_Frontend closed after 61.52 seconds\n")
        s.feed(self.LINE.format("10:20:00.000"))
        got = s.state()["refined"]
        self.assertEqual([(x["st"], x["n"], x["login"]) for x in got], [("MIC-L1 Shallow Frontier Station", 1, True), ("MIC-L1 Shallow Frontier Station", 1, False)])

    def test_several(self):
        self.assertEqual(sc_mining.DONE_RE.match("3 Refinery Work Orders have been Completed at Orbituary: ").groups(), ("3", "Orbituary"))


@unittest.skipUnless(NODE, "node not installed")
class Model(unittest.TestCase):
    def js(self, expr):
        code = sc_slate_mine.MINE_MODEL_JS + "\nconst D=" + json.dumps(sc_mining.file()) + ";console.log(JSON.stringify(" + expr + "))"
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "m.js")
            with open(p, "w", encoding="utf-8") as fh:
                fh.write(code)
            r = subprocess.run([NODE, p], capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_a_number_names_the_rock(self):
        self.assertEqual(self.js("mineHits(4196,minePlace(D,'nyx1').ores)"), [{"o": "Tin", "n": 2}])
        self.assertEqual(self.js("mineHits(11655,minePlace(D,'stanton2b').ores)"), [{"o": "Agricium", "n": 3}])
        self.assertEqual(self.js("[mineHits(0,D.ores),mineHits(4197,D.ores),minePlace(D,'x')]"), [[], [], None])

    def test_up_to_six_rocks_are_clear_at_a_place(self):
        got = self.js("D.places.flatMap(p=>{const o=minePlace(D,p[0]).ores;return Object.values(o).flatMap(v=>[1,2,3,4,5,6].map(n=>mineHits(v*n,o,6)).filter(h=>h.length>1).map(h=>[p[1],v*h[0].n]))})")
        self.assertEqual({tuple(x[:1]) for x in got}, {("Nyx I",)})       # 6 Savrilium is 5 Aslarite there, the card shows both
        self.assertEqual(len(got), 2)

    def test_time(self):
        self.assertEqual(self.js("[mineTime('930').min,mineTime('').min,mineLeft(4320),mineLeft(59),mineLeft(50700)]"), [570, 0, "1 h 12 min", "1 min", "14 h 05 min"])


@unittest.skipUnless(NODE, "node not installed")
class Stops(unittest.TestCase):
    def js(self, expr):
        code = sc_csr_mine.MINE_MODEL_JS + "\nconst D=" + json.dumps(sc_mining.file()) + ",N=c=>D.places.find(p=>p[0]===c)[1];console.log(JSON.stringify(" + expr + "))"
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "m.js")
            with open(p, "w", encoding="utf-8") as fh:
                fh.write(code)
            r = subprocess.run([NODE, p], capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_fewest_stops(self):
        got = self.js("mineStopsIn(D,['Corundum','Lindinium','Tin','Borase','Riccite','Glacosite']).map(N)")
        self.assertEqual(got[:2], ["Adir", "Arial"])
        self.assertIn(got[2], ("Glaciem Ring", "Keeger Belt"))
        self.assertEqual(len(got), 3)

    def test_what_has_no_place_is_left_out(self):
        self.assertEqual(self.js("[mineStopsIn(D,['Degnous Root']),mineStopsIn(D,[]),mineStopsIn(D,['Degnous Root','Tin']).map(N)]"), [[], [], ["Hurston"]])

    def test_everything_at_once_ends_and_covers(self):
        got = self.js("(()=>{const m=Object.keys(D.ores).concat(Object.keys(D.gems)),t=Date.now(),s=mineStopsIn(D,m);return [m.every(x=>minePlacesIn(D,x).some(p=>s.includes(p.c))),s.length,Date.now()-t]})()")
        self.assertTrue(got[0])
        self.assertLess(got[1], 10)
        self.assertLess(got[2], 3000)

    def test_places(self):
        L = self.js("minePlacesIn(D,'Pressurized Ice').concat(minePlacesIn(D,'Glacosite'),minePlacesIn(D,'Tin'))")
        self.assertTrue(all(p["num"] > 1000 for p in L))
        self.assertEqual([p["num"] for p in L if p["n"] == "Nyx I"], [4000, 2098])
        self.assertEqual(self.js("['stanton1a','stanton2b','pyro5c','pyro3','pyro3_l1','nyx1','nyx_keegerbelt','aaronhalo'].map(c=>mineKind(D,c))"),
                         ["Moon of Hurston", "Moon of Crusader", "Moon of Pyro V", "Planet", "Asteroids", "Planet", "Asteroid Belt", "Asteroid Belt"])

    def test_every_recipe_material_is_known_or_really_not_mined(self):
        with open(os.path.join(os.path.dirname(sc_mining.__file__), "sc_recipes.json"), encoding="utf-8") as fh:
            mats = [m[0] for m in json.load(fh)["materials"]]
        lost = self.js("%s.filter(m=>!minePlacesIn(D,m).length)" % json.dumps(mats))
        self.assertEqual(sorted(lost), ["Carinite", "Degnous Root", "Recycled Material Composite", "Saldynium (Ore)"])


class Page(unittest.TestCase):
    def test_the_page_carries_it(self):
        main = sc_live_files.built()["/live/main.js"][1]
        self.assertNotIn("__MINE__", main)
        for part in ("mineView(pilot)", '"nyx_keegerbelt"', "case'mine':"):
            self.assertIn(part, main)
        self.assertNotIn('"_by"', main)


if __name__ == "__main__":
    unittest.main()
