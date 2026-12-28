"""One order for all mission stops: ways over ground, in space and through gateways, the cargo after each stop, Kestrel's rows."""
import json
import os
import shutil
import subprocess
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_csr_placedata as D  # noqa: E402
import sc_plan  # noqa: E402
import sc_route as R  # noqa: E402
import sc_slate_route  # noqa: E402
import sc_stats  # noqa: E402

MID = "%08d-1111-4111-8111-111111111111"
CAT = sc_plan.load_catalog()


def find(name, system):
    return next(p for p in CAT.rows if name in p["name"] and p["sys"] == system)


HABS, STORE = find("Killjoy Habs", "nyx"), find("Mayday's Storage", "nyx")
DELTA, LEVSKI = find("Service Station Delta", "nyx"), find("Levski", "nyx")
BAIJINI, EVERUS = find("Baijini Point", "stanton"), find("Everus Harbor", "stanton")


def mission(n, *objs):
    return {"id": MID % n, "title": f"Job {n}", "objectives": [
        {"id": f"{k}", "text": text, "state": "active", "optional": False, "role": sc_plan.objective_role(text), "place": place, "why": ""}
        for k, (text, place) in enumerate(objs)]}


def haul(n, scu, goods, a, b, done=0):
    return mission(n, (f"Collect {goods} from {a['name']}", a), (f"Deliver {done}/{scu} SCU of {goods} to {b['name']}", b))


class Ways(unittest.TestCase):
    def setUp(self):
        self.w = R.Ways(CAT, "RSI_Galaxy")

    def test_ground(self):
        leg = self.w.leg(HABS, STORE)
        self.assertAlmostEqual(leg["s"], leg["km"] * 1000 / R.SPEED)
        self.assertEqual((leg["gm"], leg["via"]), (None, None))

    def test_space_counts_take_off_and_landing(self):
        leg = self.w.leg(DELTA, LEVSKI)
        self.assertAlmostEqual(leg["gm"], 17.8, delta=.2)
        self.assertAlmostEqual(leg["s"], R.OFF_S + 123 + R.LAND_S, delta=3)

    def test_other_system_goes_through_the_gateways(self):
        leg = self.w.leg(LEVSKI, BAIJINI)
        self.assertEqual(leg["via"], "Stanton Gateway")
        self.assertAlmostEqual(leg["gm"], 107.5, delta=1)

    def test_zones(self):
        self.assertEqual([self.w.zone(p) for p in (HABS, DELTA, BAIJINI)], ["Nyx I", "Nyx, Space", "Stanton, Space"])

    def test_unknown_ship_has_times_but_no_fuel(self):
        w = R.Ways(CAT, "SOME_New_Ship")
        self.assertIsNone(w.fuel(10))
        self.assertGreater(w.leg(DELTA, LEVSKI)["s"], 0)
        self.assertIsNone(w.drive["ship"])


class Order(unittest.TestCase):
    def test_a_planet_is_finished_before_it_is_left(self):
        got = D.plan([mission(1, ("Go to Killjoy Habs", HABS)), haul(2, 8, "Pressurized Ice", DELTA, LEVSKI), mission(3, ("Go there", STORE)),
                      haul(4, 90, "Distilled Spirits", LEVSKI, BAIJINI), haul(5, 85, "Aluminum", DELTA, EVERUS)], dict(HABS), {}, CAT, "RSI_Galaxy")
        self.assertEqual([s["name"].split()[-1] for s in got["stops"]], ["Habs", "Storage", "Delta", "Levski", "Harbor", "Point"])
        self.assertEqual([s["on"] for s in got["stops"]], [0, 0, 93, 175, 90, 0])
        self.assertEqual((got["stops"][3]["un"], got["stops"][3]["lo"]), ([[8, "Pressurized Ice", MID % 2]], [[90, "Distilled Spirits", MID % 4]]))
        self.assertEqual((got["ship"], got["manual"], got["stops"][4]["via"]), ("Galaxy", False, "Stanton Gateway"))
        self.assertTrue(10 < got["fuel"] < 30)
        self.assertEqual(got["s"], got["stops"][-1]["at"])
        json.dumps(got)

    def test_contract_classes_come_along(self):
        self.assertEqual(D.plan([dict(mission(1, ("Go", HABS)), cls="HaulCargo_X"), mission(2)], None, {}, CAT)["cls"], {MID % 1: "HaulCargo_X"})

    def test_the_order_shown_stays_for_a_small_gain(self):
        ms = [mission(1, ("Go", HABS)), mission(2, ("Go", STORE))]
        first = D.plan(ms, dict(HABS), {}, CAT)
        ids = [s["id"] for s in first["stops"]]
        self.assertEqual([s["id"] for s in D.plan(ms, dict(STORE), {}, CAT, hold=ids)["stops"]], ids if first["s"] < D.HOLD_S else ids[::-1])
        self.assertEqual([s["id"] for s in D.plan(ms, dict(HABS), {}, CAT, hold=["gone"])["stops"]], ids)


class Cargo(unittest.TestCase):
    def loads(self, *ms):
        stops = sc_plan.mission_stops(list(ms))[0]
        return R.cargo(list(ms), stops, range(len(stops)))

    def test_two_pickups_of_one_delivery_have_no_amount(self):
        got = self.loads(mission(1, ("Collect Potassium from A", HABS), ("Collect Potassium from B", STORE), ("Deliver 0/138 SCU of Potassium to C", LEVSKI)))
        self.assertEqual([(x["lo"], x["on"]) for x in got[:2]], [([[None, "Potassium", MID % 1]], None), ([[None, "Potassium", MID % 1]], None)])
        self.assertEqual(got[2]["un"], [[138, "Potassium", MID % 1]])

    def test_already_on_board_and_partly_delivered(self):
        got = self.loads(mission(1, ("Deliver 40/90 SCU of Waste to A", HABS)), mission(2, ("Deliver 0/10 SCU of Tin to B", STORE)))
        self.assertEqual([(x["un"], x["on"]) for x in got], [([[50, "Waste", MID % 1]], 10), ([[10, "Tin", MID % 2]], 0)])

    def test_nothing_counted_in_scu(self):
        self.assertEqual(self.loads(mission(1, ("Go to A", HABS))), [None])


class Follow(unittest.TestCase):
    def test_kestrels_stops_and_near(self):
        p = dict(D.plan([haul(2, 8, "Ice", DELTA, LEVSKI)], dict(DELTA), {}, CAT, "RSI_Galaxy"), live=True)
        got = D.follow(p, CAT, set())
        self.assertEqual((got["plan"], got["stops"][0]["near"], got["stops"][1]["un"]), (True, True, [[8, "Ice", MID % 2]]))
        self.assertEqual(got["stops"][1]["marker"], LEVSKI["name"])
        h = got["stops"][0]["hold"]
        self.assertEqual((h["scu"], h["load"]), (8, [["Ice", 8, 2, True]]))


class MissionPlaces(unittest.TestCase):
    def test_the_marker_says_which_of_many(self):
        """two missions with "Campsite", 2026-12-28. One has no objective on the HUD yet, only its marker"""
        st = {"contracts": [
            {"mid": "a", "name": "Missing: Huan Chu", "status": "active", "drops": [], "objectives": [{"text": "Go To Campsite", "state": "active", "id": "1", "pos": [-686520, -236693, -691806]}]},
            {"mid": "b", "name": "Missing: Tyler Escobar", "status": "active", "drops": [], "objectives": [], "marks": {"2": [-639095, -395203, -666079]}},
            {"mid": "c", "name": "No Marker", "status": "active", "drops": [], "objectives": [{"text": "Go To Campsite", "state": "active", "id": "3"}]},
            {"mid": "d", "name": "Over", "status": "complete", "drops": [], "objectives": [{"text": "Go To Campsite", "state": "active", "id": "4", "pos": [-686520, -236693, -691806]}]}]}
        got = D.mission_places(st, CAT)
        self.assertEqual({k: (v["name"], v["area"], v["body"]) for k, v in got.items()}, {"a": ("Campsite", "Last County", "Nyx I"), "b": ("Campsite", "Vera Rest", "Nyx I")})
        self.assertIs(D.mission_places(st, CAT), got)
        st["contracts"][0]["status"] = "complete"
        self.assertEqual(list(D.mission_places(st, CAT)), ["b"])
        self.assertEqual(D.mission_places(st, None), {})


class Brief(unittest.TestCase):
    MISSIONS = [haul(1, 90, "Spirits", LEVSKI, BAIJINI), haul(2, 8, "Ice", DELTA, LEVSKI), mission(3, ("Go to nowhere", None))]

    def test_whats_next_has_mission_plans_order(self):
        """Across bodies and systems, with the player's own order and with one place visited twice."""
        p = D.plan(self.MISSIONS, dict(DELTA), {}, CAT, "RSI_Galaxy")
        for q in (p, D.plan(self.MISSIONS + [haul(4, 5, "Tin", LEVSKI, DELTA)], dict(DELTA), {}, CAT), D.plan(self.MISSIONS, None, {}, CAT)):
            b = D.brief(q, CAT)
            self.assertEqual([(s["name"], s["s"]) for s in b["stops"]], [(s["name"], s["s"]) for s in q["stops"]])
            self.assertEqual((b["n"], b["placed"], b["s"], b["body"]), (q["n"], q["placed"], q["s"], q["body"]))
        self.assertGreater(len({s["sys"] for s in p["stops"]}), 1)
        self.assertEqual((D.brief(p, CAT)["systems"], D.brief(p, CAT)["open"]), (2, ["Job 3"]))
        json.dumps(D.brief(p, CAT))

    def test_the_page_gets_it_from_the_same_plan(self):
        p = dict(D.plan(self.MISSIONS, dict(DELTA), {}, CAT), live=False, at=5)
        with mock.patch.object(sc_stats, "csr_plan", return_value=p):
            got = sc_stats.accepted_missions()
        self.assertEqual([s["name"] for s in got["stops"]], [s["name"] for s in p["stops"]])
        self.assertEqual((got["live"], got["at"]), (False, 5))

    def test_a_task_is_the_cargo_or_the_contract(self):
        b = D.brief(D.plan([haul(2, 8, "Ice", DELTA, LEVSKI), mission(5, ("Clear it", BAIJINI))], dict(DELTA), {}, CAT), CAT)
        self.assertEqual({s["name"]: s["task"] for s in b["stops"]}[BAIJINI["name"]], "Job 5")
        self.assertEqual(b["stops"][0]["task"], "Pick Up Ice")

    def test_nothing_accepted(self):
        b = D.brief(D.plan([], None, {}, CAT), CAT)
        self.assertEqual((b["n"], b["stops"], b["open"], b["less"]), (0, [], [], None))


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class Page(unittest.TestCase):
    def js(self, expr, live=None):
        x = "{esc:s=>s,mmss:s=>s+'s',gmT:v=>v+' Gm',kmT:v=>v+' km',shortN:n=>n,fuel:20,spot:()=>null}"
        code = sc_slate_route.ROUTE_MODEL_JS + sc_slate_route.ROUTE_JS + f";const MODEL={json.dumps(live or {})},X={x};console.log(JSON.stringify({expr}))"
        return json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, encoding="utf-8", timeout=30, check=True).stdout)

    def test_rows(self):
        s = [{"system": "nyx", "fuel": 5}, {"system": "stanton", "fuel": 14}, {"system": "stanton", "fuel": 3}, {"system": "stanton", "fuel": 1}]
        got = self.js(f"routeRows({json.dumps(s)},9,20)")
        self.assertEqual([r.get("h") or r["k"] for r in got], [1, "STANTON", 2, 3, 4])
        self.assertEqual([bool(r.get("no")) for r in got], [False, False, False, True, True])
        self.assertEqual(self.js(f"routeRows({json.dumps(s)},4,20)")[-1], {"more": 2})

    def test_card(self):
        stop = {"name": "Levski", "marker": "Levski", "system": "nyx", "gm": 17.8, "s": 355, "un": [[8, "Ice"]], "lo": [[None, "Tin"]], "title": "", "near": False}
        live = {"live": True, "route": {"plan": True, "stops": [stop, dict(stop, name="B")]}}
        got = self.js("route3(()=>'',X)", live)
        for t in ("NEXT STOP", "2 LEFT", "355s, 17.8 Gm", "UNLOAD", ">8<", "LOAD", ">—<"):
            self.assertIn(t, got)
        self.assertIn("To the End", self.js("routeList(9,X)", live))
        here = {"live": True, "route": {"plan": True, "stops": [dict(stop, un=[], lo=[], near=True)]}}
        self.assertEqual((self.js("route3(()=>'',X)", here), self.js("routeList(9,X)", here), self.js("route3(()=>'',X)", {"live": True})), ("", "", ""))

    def test_stops_with_the_same_name(self):
        L = [{"name": "Fort", "area": "A"}, {"name": "Campsite", "area": "Last County"}, {"name": "Campsite", "area": "Vera Rest"}]
        self.assertEqual(self.js(f"(L=>L.map(s=>[routeName(s,L),routeName(s,L,1)]))({json.dumps(L)})"),
                         [["Fort", "Fort"], ["Campsite, Last County", "Last County"], ["Campsite, Vera Rest", "Vera Rest"]])

    def test_a_tap_goes_to_the_places_own_name(self):
        s = {"name": "Campsite", "marker": "Campsite", "area": "Last County", "system": "nyx", "s": 5}
        live = {"live": True, "route": {"plan": True, "stops": [s, dict(s, area="Vera Rest")]}}
        self.assertIn('data-a="to:Campsite%2C%20Last%20County"', self.js("routeList(9,{...X,spot:s=>[11,0,'Campsite, '+s.area]})", live))
        self.assertIn('data-a="jsel:Campsite"', self.js("routeList(9,X)", live))

    def test_hold(self):
        h = {"scu": 227, "guess": False, "cap": 64, "sure": False, "caps": [64, 576], "load": [["Ammo", 32, 6, False], ["Tin", 20, 5, True], ["Aluminum", 85, 3, False], ["Spirits", 90, 2, True]]}
        v = self.js(f"holdView({json.dumps(h)},3)")
        self.assertEqual((v["over"], v["next"], v["more"], [r["g"] for r in v["rows"]]), (163, 2, 2, ["Aluminum", "Spirits"]))
        self.assertEqual([b[0] for b in v["bar"]], [6, 5, 3])                               # what is too much is cut off at the door
        self.assertAlmostEqual(sum(b[1] for b in v["bar"]) + v["overPc"], 100, places=3)
        v = self.js(f"holdView({json.dumps(dict(h, cap=576, sure=True))},3)")
        self.assertEqual((v["over"], [b[0] for b in v["bar"]]), (0, [6, 5, 3, 2]))
        self.assertIsNone(self.js("holdView({scu:0,cap:64,load:[]},3)"))
        stop = {"name": "Levski", "marker": "Levski", "system": "nyx", "gm": 17.8, "s": 355, "fuel": 1, "un": [], "lo": [], "near": False}
        got = self.js("routeList(9,{...X,room:310})", {"live": True, "route": {"plan": True, "stops": [dict(stop, hold=h)] + [stop] * 7}})
        for t in ("HOLD AFTER LEVSKI", "227", "64 or 576 SCU", "+2 more", "Aluminum", "To the End"):
            self.assertIn(t, got)
        self.assertEqual(got.count('data-a="jsel'), 2)                                      # the list gives way to the hold
        fit = lambda room, most=7: self.js(f"routeFit({json.dumps(h)},{room},{most})")
        self.assertEqual((fit(2000), fit(400), fit(280), fit(240)), ([7, 3], [6, 3], [2, 3], [2, 2]))
        self.assertEqual(self.js("routeFit(null,300,7)"), [7, 3])


if __name__ == "__main__":
    unittest.main()
