"""Mission Plan and Places: the place list, where you were, the plan with places and order set by hand, the endpoints' data."""
import gzip
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_biomes  # noqa: E402
import sc_csr_data  # noqa: E402
import sc_csr_pages  # noqa: E402
import sc_csr_placedata as D  # noqa: E402
import sc_csr_places as P  # noqa: E402
import sc_csr_space  # noqa: E402
import sc_csr_steel  # noqa: E402
import sc_plan  # noqa: E402
import sc_poi_data as poi  # noqa: E402
import sc_poi_made  # noqa: E402
import sc_poi_pics  # noqa: E402
import sc_slate_surf  # noqa: E402
import sc_stats  # noqa: E402

R = 1e6
MID = "%08d-1111-4111-8111-111111111111"


def on(lon, lat=0):
    a, b = math.radians(lon), math.radians(lat)
    return [R * math.cos(b) * math.cos(a), R * math.cos(b) * math.sin(a), R * math.sin(b)]


def small():
    row = lambda name, pos, area="": [name, "facility", "Lab", *pos, area, ""]
    return sc_plan.Catalog({"Nyx I": {"sys": "nyx", "r": 1000, "code": "nyx1"}, "Bloom": {"sys": "pyro", "r": 200, "code": "pyro3"}},
                           {"Nyx I": [row("Start Lab", on(0)), row("One Q1QQ11", on(10), "Ridge"), row("Two", on(20)), row("Three", on(30))],
                            "Bloom": [row("Moon Base", [2e5, 0, 0])]},
                           {"nyx": [["Levski", "city", "Landing Zone", 9e9, 0, 0, "", ""]]})


def mission(n, *objs):
    return {"id": MID % n, "title": f"Job {n}", "objectives": [
        {"id": f"{role}_{k}", "text": text, "state": "active", "optional": False, "role": role, "place": place, "why": "" if place else "none"}
        for k, (role, text, place) in enumerate(objs)]}


class PlaceList(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cat = sc_plan.load_catalog()
        cls.d = json.loads(gzip.decompress(D.places_gz()[1]))

    def test_every_place_is_in_it(self):
        self.assertEqual(len(self.d["p"]), sum(map(len, [*poi.PLACES.values(), *poi.SPACE.values()])))
        for i in (0, 1500, 2500, 4000, len(self.d["p"]) - 1):
            r, p = self.d["p"][i], self.cat.rows[i]
            self.assertEqual(r[3:6], [round(v) for v in p["xyz"]])
            self.assertEqual(self.d["f"].get(str(i), r[0]), p["name"])
            self.assertEqual(self.d["b"][r[1]][0] if r[1] >= 0 else None, p["body"])
            self.assertEqual(self.d["s"][self.d["b"][r[1]][1] if r[1] >= 0 else -1 - r[1]][0], p["sys"])
            self.assertEqual(self.d["t"][r[2]], [p["type"], p["group"]])
            self.assertEqual((self.d["a"][r[6]], self.d["g"][r[7]]), (p["area"], p["region"]))

    def test_names_have_no_site_code_the_marker_name_keeps_it(self):
        i = next(i for i, p in enumerate(self.cat.rows) if p["name"] == "Covalex Center T4UC27")
        self.assertEqual((self.d["p"][i][0], self.d["f"][str(i)]), ("Covalex Center", "Covalex Center T4UC27"))

    def test_sent_once(self):
        code, body, _, head = D.places_answer()
        self.assertEqual((code, head["Content-Encoding"]), (200, "gzip"))
        self.assertLess(len(body), 120_000)
        code, body, _, _ = D.places_answer(head["ETag"])
        self.assertEqual((code, body), (304, b""))

    def test_not_in_the_page(self):
        self.assertNotIn("Covalex Center", P.PLACES_JS)

    def test_picture_keys(self):
        self.assertEqual(D.pic_key("stanton", "Aberdeen"), ("own", "Aberdeen"))
        self.assertEqual(D.pic_key("nyx", "Meteorite", "Meteorite"), ("", ""))
        self.assertEqual(D.pic_key("nyx", "Some Farm", "Settlement", "m7"), ("made", "m7"))      # its own layout beats a similar place
        self.assertEqual(D.pic_key("stanton", "Aberdeen", "", "m7"), ("own", "Aberdeen"))         # and a photo beats both
        # the wiki has a photo of these, the packs don't: no promise of a picture that never comes
        self.assertEqual(D.pic_key("pyro", "Ashland", "Trading Post"), ("", ""))
        self.assertEqual(D.pic_key("pyro", "Ashland", "Trading Post", "m7"), ("made", "m7"))
        self.assertEqual(D.pic_key("nyx", "Some Farm", "Settlement"), ("", ""))
        with mock.patch.object(D, "_PHOTOS", [{"settlement|nyx", "nyx|pyro gateway"}]):
            self.assertEqual(D.pic_key("nyx", "Some Farm", "Settlement"), ("similar", "Settlement|nyx"))
            self.assertEqual(D.pic_key("nyx", "Pyro Gateway", "Gateway"), ("own", "nyx|Pyro Gateway"))

    def test_every_promised_picture_is_in_the_packs(self):
        with open(os.path.join(os.path.dirname(P.__file__), "sc_assets.json"), encoding="utf-8") as fh:
            items = json.load(fh)["items"]
        have = {"own": items["place-480"], "similar": items["place-480"], "made": items["made-480"]}
        made = sc_poi_made.rows(poi)
        for p, m in zip(self.cat.rows, made):
            whose, key = D.pic_key(p["sys"], p["name"], p["type"], m)
            if whose:
                self.assertIn(key.lower(), {k.lower() for k in have[whose]} if whose != "made" else have[whose], p["name"])

    def test_picture_names(self):
        known = {*sc_poi_pics.WIKI, *sc_poi_pics.EXACT, *(k.split("|")[1] for k in sc_poi_pics.EXACT), *sc_poi_pics.TYPES, *(s for s, _ in sc_poi_pics.SERIES)}
        self.assertEqual({D.pic_key(p["sys"], p["name"], p["type"])[1] for p in self.cat.rows} - known, {""})

    def test_biomes(self):
        d = D.places(self.cat, poi)
        at = lambda name: next(((d["e"][m[0]], m[1]) for i, p in enumerate(self.cat.rows) if p["name"] == name for m in [d["m"].get(i)] if m), None)      # noqa: E731
        self.assertEqual([at(n)[0] for n in ("Liberated Fort Nash", "New Babbage", "Lorville")], ["Desert", "Snowy Forest", "Desert"])
        self.assertTrue(all(self.cat.rows[i]["body"] for i in d["m"]))
        self.assertGreater(sum(self.cat.rows[i]["body"] == "Nyx I" for i in d["m"]), 1000)
        self.assertNotIn("Barren Rock", d["e"])
        moved = [list(r) for r in poi.PLACES["Nyx I"]]
        moved[0][3] += 1
        self.assertEqual(set(sc_biomes.biomes("Nyx I", moved)), {None})        # a list for other rows says nothing

    def test_turn_is_the_one_kestrel_uses(self):
        src = json.loads(re.search(r"const SURF_SUN = (\{.*?\}), SURF_S0", sc_slate_surf.SURF_MODEL_JS).group(1))
        self.assertEqual({k: src["Nyx I"][k] for k in ("c", "h", "a0", "t0")}, D.TURN["Nyx I"])


class Seen(unittest.TestCase):
    def test_names_of_the_log_find_the_game_files(self):
        cat = sc_plan.load_catalog()
        at = lambda *a: (lambda i: cat.rows[i]["name"] if i is not None else None)(D.match(cat, *a))
        self.assertEqual((at("Checkmate Station", "Pyro"), at("GrimHEX", "Stanton"), at("Nyx Gateway (Stanton)")), ("Checkmate", "Grim HEX", "Nyx Gateway"))
        self.assertEqual((at("Cave"), at("Nowhere"), at(None), at("Nyx Gateway")), (None, None, None, None))

    def test_a_reached_objective_counts(self):
        cat, core = sc_plan.load_catalog(), mock.Mock()
        core.place_name = lambda code, patch=None: ("Elsewhere", "Nyx", "Other")
        line = "<2026-12-27T15:33:50.986Z> [Notice] <SHUDEvent_OnNotification> Added notification \"%s"
        lines = [line % t for t in ("Objective Complete: Go to Liberated Stronghold Illyana", "Objective Complete: Return to Ratbag's Lab: \" [4] to queue.",
                                    "New Objective: Go to Bladerun Habs: \" [5] to queue.", "Objective Complete: Protect Remaining Fuel Tanks\" [6] to queue.")]
        with tempfile.TemporaryDirectory() as d:
            with open(os.path.join(d, "Game.log"), "w", encoding="utf-8") as fh:
                fh.write("<2026-12-27T15:00:00.000Z> Log started\n" + "\n".join(lines) + "\n")
            self.assertEqual(sc_stats.scan_log(os.path.join(d, "Game.log"))["reached"], ["Liberated Stronghold Illyana", "Ratbag's Lab"])
        got = D.seen(core, [{"start": datetime(2026, 12, 27), "reached": ["Liberated Stronghold Illyana", "Campsite"]}], cat)
        self.assertEqual({cat.rows[i]["name"]: v for i, v in got.items()}, {"Liberated Stronghold Illyana": [1, "2026-12-27", "2026-12-27"]})

    def test_a_session_counts_once_per_place(self):
        cat, core = small(), mock.Mock()
        core.place_name = lambda code, patch=None: {"L": ("Levski", "Nyx", "City"), "T": ("Two", "Unknown", "Other")}.get(code, ("Elsewhere", "Nyx", "Other"))
        ses = [{"places": ["L", "L", "X"], "start": datetime(2026, 5, 2)}, {"places": ["L", "T"], "start": datetime(2026, 5, 1)}, {"start": None}]
        self.assertEqual(D.seen(core, ses, cat), {5: [2, "2026-05-01", "2026-05-02"], 2: [1, "2026-05-01", "2026-05-01"]})


class Plan(unittest.TestCase):
    def setUp(self):
        self.cat = small()
        self.at = {p["name"]: p for p in self.cat.rows}
        self.key = {n: D.key_of(p) for n, p in self.at.items()}

    def plan(self, ms, store=None, start="Start Lab"):
        return D.plan(ms, start and self.at[start], store, self.cat)

    def test_order_course_and_sums(self):
        a = self.at
        got = self.plan([mission(1, ("other", "Go", a["Three"])), mission(2, ("pickup", "Collect Tin from Two", a["Two"]), ("deliver", "Deliver Tin to One", a["One Q1QQ11"]))])
        self.assertEqual([(s["name"], s["course"]) for s in got["stops"]], [("Two", 90), ("Three", 90), ("One", 270)])
        self.assertEqual([round(s["km"]) for s in got["stops"]], [349, 174, 349])
        self.assertEqual(got["stops"][2]["waits"], ["Stop 1"])
        self.assertEqual(got["stops"][2]["before"], [got["stops"][0]["id"]])
        self.assertEqual((got["stops"][0]["ll"], got["stops"][0]["up"]), ([0, 20], 0))
        self.assertEqual((got["start"]["name"], got["route"], got["manual"]), ("Start Lab", 2, False))
        self.assertEqual([n for n, _ in got["asked"]["seq"]], [2, 1, 3])
        json.dumps(got)

    def test_accepted_order_that_delivers_first_has_no_length(self):
        a = self.at
        got = self.plan([mission(1, ("deliver", "Deliver Tin to One", a["One Q1QQ11"]), ("pickup", "Collect Tin from Two", a["Two"]))])
        self.assertIsNone(got["asked"])
        self.assertEqual([s["name"] for s in got["stops"]], ["Two", "One"])

    def test_own_order_kept_and_new_stops_fitted_in(self):
        a, k = self.at, self.key
        ms = [mission(1, ("other", "", a["One Q1QQ11"])), mission(2, ("other", "", a["Three"]))]
        got = self.plan(ms, {"order": [k["Three"], k["One Q1QQ11"]]})
        self.assertEqual(([s["name"] for s in got["stops"]], got["manual"]), (["Three", "One"], True))
        self.assertGreater(got["s"], got["short"])
        got = self.plan(ms + [mission(3, ("other", "", a["Two"]))], {"order": [k["Three"], k["One Q1QQ11"]]})
        self.assertEqual([s["name"] for s in got["stops"]], ["Two", "Three", "One"])       # on the way there
        self.assertFalse(self.plan(ms, {"order": [k["One Q1QQ11"], k["Three"]]})["manual"])       # that is the shortest

    def test_own_order_never_delivers_before_the_pickup(self):
        a, k = self.at, self.key
        ms = [mission(1, ("pickup", "Collect Tin from Two", a["Two"]), ("deliver", "Deliver Tin to One", a["One Q1QQ11"]))]
        got = self.plan(ms, {"order": [k["One Q1QQ11"], k["Two"]]})
        self.assertEqual(([s["name"] for s in got["stops"]], got["manual"]), (["Two", "One"], False))

    def test_place_set_by_hand(self):
        ms = [mission(1, ("other", "Reach Beacon", None)), mission(2), mission(3)]
        got = self.plan(ms, {"set": {MID % 1: self.key["Two"], MID % 2: self.key["Levski"]}})
        self.assertEqual((got["placed"], [m["title"] for m in got["open"]]), (2, ["Job 3"]))
        self.assertEqual((got["stops"][0]["tasks"], got["stops"][0]["set"]), (["Reach Beacon"], [MID % 1]))
        self.assertEqual((got["stops"][1]["name"], got["stops"][1]["tasks"], got["stops"][1]["zone"]), ("Levski", ["Job 2"], "Nyx, Space"))
        self.assertIsNone(ms[0]["objectives"][0]["place"])
        found = [mission(1, ("other", "Reach Beacon", self.at["Three"]))]          # the game's own marker wins
        self.assertEqual(self.plan(found, {"set": {MID % 1: self.key["Two"]}})["stops"][0]["name"], "Three")

    def test_own_places_and_other_bodies(self):
        got = self.plan([mission(1, ("pickup", "Collect Tin from Levski", self.at["Levski"]), ("deliver", "Deliver Tin to Two", self.at["Two"]))],
                        {"own": [self.key["Two"], self.key["Moon Base"], "nyx|Nyx I|Gone|1|2|3"]})
        two = next(s for s in got["stops"] if s["name"] == "Two")
        self.assertEqual((two["own"], two["tasks"], two["waits"]), (True, ["Deliver Tin", "Added by You"], ["Stop 1"]))
        self.assertEqual([(s["name"], s["zone"]) for s in got["stops"]], [("Levski", "Nyx, Space"), ("Two", "Nyx I"), ("Moon Base", "Bloom")])
        self.assertIsNone(got["stops"][2]["s"])        # this small catalog has no gateway to Pyro

    def test_empty_and_without_catalog(self):
        self.assertEqual((self.plan([])["stops"], self.plan([])["n"]), ([], 0))
        with mock.patch.object(sc_csr_data, "catalog", return_value=None):
            self.assertEqual(D.plan([mission(1)])["open"][0]["title"], "Job 1")

    def test_your_position_has_to_be_fresh(self):
        g = {"x": R / 1000, "y": 0, "z": 0, "t": 1000, "id": "s", "body": "Nyx I"}
        at = lambda server, now, **k: D.here(mock.Mock(ground=dict(g, **k)), server, self.cat, now)       # noqa: E731
        self.assertLess(math.dist(at({"shard": "s"}, 1005)["xyz"], [R, 0, 0]), 1)
        self.assertIsNone(at({"shard": "s"}, 1000 + D.HERE_S))
        self.assertIsNone(at({"shard": "other"}, 1005))
        self.assertIsNone(at(None, 1005, body="Nowhere"))
        self.assertIsNone(D.here(mock.Mock(ground=None), None, self.cat, 1005))


class Store(unittest.TestCase):
    TS = "<2026-12-24T20:00:00.000Z> "

    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        self.cat = small()
        for p in (mock.patch.object(sc_stats, "_APP_DIR", self.dir.name), mock.patch.object(sc_csr_data, "catalog", return_value=self.cat),
                  mock.patch.object(D, "places_gz", return_value=("rev", b"")), mock.patch.dict(sc_stats._CHANNEL_DIRS, {"LIVE": self.dir.name}, clear=True),
                  mock.patch.object(sc_stats, "_SHARD_READER", None), mock.patch.dict(D._REPLAY, at=None), mock.patch.dict(D._SENT, clear=True)):
            p.start()
            self.addCleanup(p.stop)
        self.log = {"contracts": [{"mid": MID % 1, "name": "Haul", "status": "active", "objectives": [{"id": "x", "text": "Go to Two", "state": "active"}]},
                                  {"mid": MID % 2, "name": "Lost", "status": "active", "objectives": []}]}

    def now(self, live=True):
        return D.current(sc_stats, live, {"place": "Start Lab"}, self.log)

    def act(self, **b):
        return D.act(sc_stats, b, self.now)

    def test_no_missions_after_the_game(self):
        self.assertTrue(self.now()["live"])
        got = self.now(False)
        self.assertEqual((got["live"], got["n"], [s["name"] for s in got["stops"]], got["start"]["name"]), (False, 0, [], "Start Lab"))
        self.assertEqual(self.now()["n"], 2)
        self.assertGreater(got["at"], 0)

    def test_stations_are_no_cities_on_the_map(self):
        js = P.PLACES_JS
        self.assertIn("['station','Stations','Station']", js)
        self.assertIn("t[1]='station'", js)
        for n in ("Glaciem Ring", "Keeger Belt"):
            self.assertIn(n, sc_csr_space.SPACE_JS)

    @unittest.skipUnless(shutil.which("node"), "node")
    def test_a_belt_is_whole_while_the_star_is_in_view(self):
        js = sc_csr_space.SPACE_JS + """
const span=(z,C)=>{ const S=286*z, q=beltCells(.3125,z,C,Math.hypot(890,580)/2/S,.88); return q&&[(q.i1-q.i0+1)/q.n,(q.i1-q.i0+1)*(q.r1-q.r0+1)]; };
console.log(JSON.stringify([1,2.8,3,3.2,5].map(z=>span(z,[0,0,0])).concat([span(8,[-.2,-.24,0]),span(60,[-.2,-.24,0])])));"""
        out = json.loads(subprocess.run(["node", "-e", js], capture_output=True, text=True, check=True).stdout)
        self.assertEqual([o[0] for o in out[:5]], [1, 1, 1, 1, 1])
        self.assertTrue(all(o[1] < 60000 for o in out), out)
        self.assertLess(out[6][0], .2)

    def test_no_missions_from_the_log_of_the_last_game(self):
        with open(os.path.join(self.dir.name, "Game.log"), "w", encoding="utf-8") as fh:
            fh.write(self.TS + f'[Notice] <SHUDEvent_OnNotification> Added notification "Contract Accepted:  Haul: " [1] to queue. New queue size: 1, MissionId: [{MID % 1}], ObjectiveId: [] [T]\n')
            fh.write(self.TS + f'[Notice] <SHUDEvent_OnNotification> Added notification "New Objective: Go to Two: " [1] to queue. New queue size: 1, MissionId: [{MID % 1}], ObjectiveId: [x] [T]\n')
        got = self.now(False)
        self.assertEqual((got["n"], got["stops"]), (0, []))

    def test_nothing_known(self):
        got = self.now(False)
        self.assertEqual((got["n"], got["stops"], got["at"]), (0, [], None))

    def test_changes(self):
        self.assertEqual([m["title"] for m in self.now()["open"]], ["Lost"])
        got = self.act(do="set", mission=MID % 2, i=3, rev="rev")
        self.assertEqual(([s["name"] for s in got["plan"]["stops"]], got["plan"]["open"]), (["Two", "Three"], []))
        got = self.act(do="order", ids=[s["id"] for s in reversed(got["plan"]["stops"])])
        self.assertTrue(got["plan"]["manual"])
        self.assertFalse(self.act(do="shortest")["plan"]["manual"])
        self.assertEqual(len(self.act(do="add", i=1, rev="rev")["plan"]["stops"]), 3)
        self.assertEqual(len(self.act(do="remove", id=D.key_of(self.cat.rows[1]))["plan"]["stops"]), 2)
        self.assertEqual(len(self.act(do="unset", mission=MID % 2)["plan"]["open"]), 1)

    def test_refused(self):
        for bad in ({"do": "set", "mission": MID % 2, "i": 3, "rev": "old"}, {"do": "add", "i": 99, "rev": "rev"}, {"do": "add", "i": True, "rev": "rev"},
                    {"do": "set", "mission": "n0", "i": 1, "rev": "rev"}, {"do": "order", "ids": "x"}, {"do": "nothing"}, {}):
            got = D.act(sc_stats, bad, self.now)
            self.assertFalse(got["ok"], bad)
            self.assertTrue(got["error"].endswith("."))
        self.assertFalse(D.act(sc_stats, [], self.now)["ok"])

    def test_one_place_for_kestrel(self):
        self.assertIsNone(D.for_kestrel(sc_stats))
        self.act(do="kestrel", i=1, rev="rev")
        self.assertEqual([(s["name"], s["marker"], s["body"]) for s in D.for_kestrel(sc_stats)["stops"]], [("One", "One Q1QQ11", "Nyx I")])
        self.assertEqual(self.now()["sent"]["ids"], [D.key_of(self.cat.rows[1])])
        self.act(do="kestrel_off")
        self.assertIsNone(D.for_kestrel(sc_stats))

    def test_kestrel_follows_the_plan(self):
        self.act(do="add", i=5, rev="rev")
        self.assertEqual(self.act(do="kestrel")["plan"]["sent"]["plan"], True)
        been = set()
        got = D.follow(self.now(), self.cat, been)
        self.assertEqual([(s["name"], s["zone"], s["task"]) for s in got["stops"]], [("Two", "Nyx I", "Go to Two"), ("Levski", "Nyx, Space", "Added by You")])
        self.log["contracts"][0]["objectives"][0]["state"] = "complete"
        got = D.follow(self.now(), self.cat, been)
        self.assertEqual([s["name"] for s in got["stops"]], ["Levski"])
        there = D.current(sc_stats, True, {"place": "Levski"}, self.log)
        self.assertIsNone(D.follow(there, self.cat, been))
        self.assertIsNone(D.follow(self.now(), self.cat, been))                    # it doesn't come back once you leave
        self.assertIsNone(D.follow(self.now(False), self.cat, set()))

    def test_button_waits_for_kestrel(self):
        import sc_slate
        with mock.patch.object(sc_slate, "SHOWS_ROUTE", True, create=True):
            self.assertTrue(self.now()["kestrel"])
        with mock.patch.object(sc_slate, "SHOWS_ROUTE", False, create=True):
            self.assertFalse(self.now()["kestrel"])

    def test_kestrel_has_one_route_the_last_one_handed_over(self):
        with mock.patch.object(sc_stats, "csr_plan", self.now), mock.patch.object(sc_stats._BOOK, "route", {"rev": "1", "id": "a", "t": 1}), \
                mock.patch.object(sc_stats._BOOK, "act", return_value={"ok": True}), mock.patch.object(sc_stats._BOOK, "page", return_value={}), \
                mock.patch.object(sc_stats.sc_livelog, "get_state", return_value={"me": "Me"}):
            self.assertTrue(sc_stats.plan_change({"do": "kestrel"})["ok"])
            self.assertIsNone(sc_stats._BOOK.route)
            self.assertTrue(D.load(sc_stats)["kestrel"])
            self.assertTrue(sc_stats.spots_page("LIVE", "Me", {"do": "rename", "id": "a", "name": "b"})["ok"])
            self.assertTrue(D.load(sc_stats)["kestrel"])
            self.assertTrue(sc_stats.spots_page("LIVE", "Me", {"do": "route", "id": "a"})["ok"])
            self.assertEqual(D.load(sc_stats)["kestrel"], {})
            sc_stats._BOOK.route = {"rev": "2", "id": "a", "t": 1}
            self.assertFalse(sc_stats.plan_change({"do": "nonsense"})["ok"])
            self.assertTrue(sc_stats._BOOK.route)

    def test_how_much_the_ship_holds_is_asked_once(self):
        self.log["contracts"][0]["objectives"] = [{"id": "x", "text": "Deliver 0/70 SCU of Tin to Two", "state": "active"}]
        with mock.patch.object(D, "_ship", return_value="RSI_Galaxy"):
            h = self.now()["hold"]
            self.assertEqual((h["ship"]["scu"], h["ship"]["sure"], h["stops"][0]["off"][0]["q"]), (64, False, 70))
            self.assertTrue(h["ship"]["name"])
            got = self.act(do="hold", cls=h["ship"]["cls"], scu=576)
            self.assertEqual((got["plan"]["hold"]["ship"]["scu"], got["plan"]["hold"]["ship"]["sure"]), (576, True))
            self.assertEqual(sc_stats.load_config()["holds"], {"rsi_galaxy": 576})
            for bad in ("9", -1, True, [], 1e12):
                self.assertFalse(self.act(do="hold", cls="rsi_galaxy", scu=bad)["ok"], bad)
            self.assertFalse(self.act(do="hold", cls=5, scu=5)["ok"])
            self.assertFalse(self.act(do="hold", cls="rsi_galaxy", scu=None)["plan"]["hold"]["ship"]["sure"])
        self.log["contracts"][0]["objectives"] = [{"id": "x", "text": "Go to Two", "state": "active"}]
        self.assertIsNone(self.now()["hold"])


class Markup(unittest.TestCase):
    def test_colors_only_in_the_tokens(self):
        rules = re.sub(r"--[\w-]+:[^;}]+", "", P.PLACES_CSS)
        self.assertIsNone(re.search(r"#[0-9a-f]{3,8}\b(?!.*\{)|rgba?\(", re.sub(r"/\*.*?\*/", "", rules)))
        self.assertIsNone(re.search(r"'#[0-9a-f]{3,8}'|rgba?\(", P.PLACES_JS))

    def test_styles_keep_to_their_own_classes(self):
        css = re.sub(r"/\*.*?\*/", "", P.PLACES_CSS, flags=re.S)
        for sel in re.findall(r"(?:^|\})\s*([^{}@]+)\{", css):
            for one in re.split(r",(?![^(]*\))", sel):
                self.assertRegex(one.strip(), r"^(?::root\[data-theme=\"light\"\] )?\.s-", one)

    def test_in_the_menu_not_in_a_saved_copy(self):
        self.assertIn("location.protocol==='file:'?{}:{plan:{title:'Mission Plan'", sc_stats.HTML_TEMPLATE)

    @unittest.skipUnless(shutil.which("node"), "no node")
    def test_script_parses(self):
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "p.js")
            with open(f, "w", encoding="utf-8") as fh:
                fh.write(sc_csr_steel.STEEL_JS + sc_csr_pages.PAGES_JS + sc_csr_space.SPACE_JS + P.PLACES_JS)
            r = subprocess.run(["node", "--check", f], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stderr[:800])


class SentRoute(unittest.TestCase):
    @unittest.skipUnless(__import__("shutil").which("node"), "needs node")
    def test_a_sent_mission_plan_leaves_the_place_card_alone(self):
        """after "Show on Kestrel" the plan says {"at", "plan": true}, without ids. The card stayed empty for every place, 2026-12-28"""
        import subprocess
        import sc_csr_places as page
        src = next(v for v in vars(page).values() if isinstance(v, str) and "const plSent=" in v)
        line = next(x for x in src.split("\n") if x.startswith("const plSent="))
        code = "const pKey=i=>'k'+i;%s;console.log(JSON.stringify([{sent:{at:1,plan:true}},{sent:null},{},{sent:{ids:['k3']}},{sent:{ids:['k3','k4']}},{sent:{ids:['k4']}}].map(p=>plSent(p,3))))" % line
        got = subprocess.run(["node", "-e", code], capture_output=True, text=True, timeout=30)
        self.assertEqual(json.loads(got.stdout), [False, False, False, True, False, False], got.stderr[-300:])


if __name__ == "__main__":
    unittest.main()
