"""sc_hold: the ship's hold, the load along a plan and its order."""
import json
import re
import shutil
import subprocess
import unittest

import sc_csr_hold
import sc_hold as H
import sc_trades

TABLE = {"rsi_galaxy": [[64, 16, 16, "No Module"], [576, 32, 32, "Cargo Module"]], "crus_spirit_c1": [[64, 32, 32]], "drak_corsair": [[72, 32, 24]],
         "cnou_nomad": [[0, 0, 0], [24, 0, 0]]}
# the plan of the mockup: ice, aluminum, spirits, pieces
PLAN = [{"lo": [[None, "Pressurized Ice", "a"], [None, "Aluminum", "b"]]},
        {"un": [[8, "Pressurized Ice", "a"]], "lo": [[None, "Distilled Spirits", "c"]]},
        {"un": [[90, "Distilled Spirits", "c"]], "lo": [[None, "Construction Pieces", "d"]]},
        {"un": [[85, "Aluminum", "b"]]},
        {"un": [[39, "Construction Pieces", "d"]]}]


class Ship(unittest.TestCase):
    def test_a_sure_ship(self):
        self.assertEqual(H.hold_of("CRUS_Spirit_C1_Collector_Indust_900000000001", table=TABLE),
                         {"cls": "crus_spirit_c1", "scu": 64, "box": 32, "low": 32, "sure": True, "opts": []})

    def test_a_ship_that_is_not_sure_counts_with_the_smaller_hold_and_asks(self):
        h = H.hold_of("RSI_Galaxy", table=TABLE)
        self.assertEqual((h["scu"], h["sure"], h["opts"]), (64, False, [[64, "No Module"], [576, "Cargo Module"]]))

    def test_the_answer_is_kept_and_can_be_changed(self):
        own = H.set_own({}, "RSI_Galaxy", 576, TABLE)
        h = H.hold_of("RSI_Galaxy", own, TABLE)
        self.assertEqual((h["scu"], h["box"], h["sure"], len(h["opts"])), (576, 32, True, 2))
        self.assertEqual(H.set_own(own, "RSI_Galaxy", None, TABLE), {})

    def test_a_typed_size(self):
        h = H.hold_of("CNOU_Nomad", H.set_own({}, "CNOU_Nomad", 20, TABLE), TABLE)
        self.assertEqual((h["scu"], h["box"], h["sure"]), (20, None, True))

    def test_an_unknown_ship(self):
        h = H.hold_of("XXXX_New_Ship", table=TABLE)
        self.assertEqual((h["cls"], h["scu"], h["sure"], h["opts"]), ("xxxx_new_ship", None, False, []))
        h = H.hold_of("XXXX_New_Ship", H.set_own({}, "XXXX_New_Ship", 50, TABLE), TABLE)
        self.assertEqual((h["scu"], h["typed"], h["opts"]), (50, True, []))
        self.assertIsNone(H.hold_of(None))

    def test_bad_answers(self):
        for cls, scu in (("RSI_Galaxy", -1), ("RSI_Galaxy", "576"), ("RSI_Galaxy", True), ("RSI_Galaxy", 1e9), ("", 5), ("a b<c", 5)):
            self.assertIsNone(H.set_own({}, cls, scu, TABLE), (cls, scu))

    def test_the_file(self):
        h = sc_trades.cargo()["holds"]
        self.assertEqual([h[k][0][0] for k in ("crus_spirit_c1", "crus_starlifter_c2", "drak_caterpillar", "misc_starlancer_max", "rsi_constellation_taurus")],
                         [64, 696, 576, 224, 174])
        self.assertEqual([r[0] for r in h["rsi_galaxy"]], [64, 576])
        self.assertTrue(all(1 <= len(v) <= 3 and all(r[0] >= 0 for r in v) for v in h.values()))

    def test_the_largest_box_of_a_contract(self):
        self.assertEqual(H.contract_box("Iasi_HaulCargo_AtoB_Supply_PartySupplies"), 24)
        self.assertEqual(H.contract_box("Iasi_Salvage_Medium"), 0)
        self.assertIsNone(H.contract_box("No_Such_Contract"))


class Along(unittest.TestCase):
    def test_what_is_aboard_after_every_stop(self):
        self.assertEqual([s["scu"] for s in H.along(PLAN)], [93, 175, 124, 39, 0])
        self.assertEqual([s["next"] for s in H.along(PLAN)], [1, 2, 3, 4, None])

    def test_the_last_drop_off_goes_in_first(self):
        s = H.along(PLAN, {"c": 24, "b": 0})[1]
        self.assertEqual([(x["g"], x["to"], x["new"]) for x in s["load"]], [("Aluminum", 3, False), ("Distilled Spirits", 2, True)])
        self.assertEqual((s["box"], [x["g"] for x in s["off"]], s["way"]), (24, ["Pressurized Ice"], {}))

    def test_new_cargo_in_front_of_what_comes_off_earlier(self):
        s = H.along(PLAN)[2]
        self.assertEqual([x["g"] for x in s["load"]], ["Construction Pieces", "Aluminum"])
        self.assertEqual(s["way"], {0: [3]})

    def test_a_delivery_from_two_pickups_is_shared_and_says_so(self):
        s = H.along([{"lo": [[None, "Potassium", "a"]]}, {"lo": [[None, None, "a"]]}, {"un": [[139, "Potassium", "a"]]}])
        self.assertEqual([x["scu"] for x in s], [70, 139, 0])
        self.assertTrue(all(x["guess"] for x in s[1]["load"]))

    def test_one_pickup_for_two_deliveries(self):
        s = H.along([{"lo": [[None, "Potassium", "a"]]}, {"un": [[40, "Potassium", "a"]]}, {"un": [[60, "Potassium", "a"]]}])
        self.assertEqual(([x["scu"] for x in s], [x["q"] for x in s[0]["load"]], s[0]["load"][0]["guess"]), ([100, 60, 0], [60, 40], False))

    def test_cargo_loaded_before_the_plan_starts(self):
        s = H.along([{}, {"un": [[12, "Iron", "a"]]}])
        self.assertEqual((s[0]["scu"], s[0]["load"][0]["at"]), (12, None))

    def test_the_same_goods_of_two_contracts_are_marked(self):
        s = H.along([{"lo": [[None, "Potassium", "a"], [None, "Potassium", "b"], [None, "Iron", "c"]]}, {"un": [[5, "Potassium", "a"], [6, "potassium", "b"], [7, "Iron", "c"]]}])
        self.assertEqual({x["m"]: x["twin"] for x in s[0]["load"]}, {"a": True, "b": True, "c": False})

    def test_a_plan_without_cargo(self):
        self.assertEqual([s["scu"] for s in H.along([{}, {"un": [], "lo": []}])], [0, 0])
        self.assertEqual(H.along([]), [])


def task(role, text, cargo, mission):
    return {"role": role, "text": text, "cargo": cargo, "mission": mission}


class Plan(unittest.TestCase):
    ROUTE = [{"tasks": [task("pickup", "Collect Distilled Spirits from A", "distilled spirits", "m1"), task("other", "Go to A", None, "m2")]},
             {"tasks": [task("deliver", "Deliver 10/90 SCU of Distilled Spirits to B", "distilled spirits", "m1")]}]
    MISSIONS = [{"id": "m1", "cls": "Iasi_HaulCargo_AtoB_Supply_PartySupplies"}, {"id": "m2", "cls": None}]

    def test_from_the_tasks_of_a_plan(self):
        p = H.for_plan(self.ROUTE, self.MISSIONS, "CRUS_Spirit_C1")
        self.assertEqual([(s["scu"], s["next"], s["box"]) for s in p["stops"]], [(80, 1, 24), (0, None, 0)])         # 10 are there already
        x = p["stops"][0]["load"][0]
        self.assertEqual((x["g"], x["to"], x["new"], x["c"]), ("Distilled Spirits", 1, True, "carryable_tbo_fl_8scu_commodity_processedgoods_distilledspirits"))
        self.assertEqual(p["ship"]["scu"], 64)

    def test_no_hold_without_cargo(self):
        self.assertIsNone(H.for_plan([{"tasks": [task("other", "Go to A", None, "m2")]}], self.MISSIONS, "CRUS_Spirit_C1"))

    def test_kestrel_counts_only_the_stops_it_shows(self):
        p = H.for_plan(self.ROUTE, self.MISSIONS, "RSI_Galaxy")
        k = H.for_kestrel(p, 0, {0: 1, 1: 2})
        self.assertEqual((k["scu"], k["cap"], k["sure"], k["caps"], k["load"]), (80, 64, False, [64, 576], [["Distilled Spirits", 80, 2, True]]))
        self.assertIsNone(H.for_kestrel(None, 0, {}))


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class Page(unittest.TestCase):
    STUB = """const fmt=n=>n.toLocaleString('en-US'),esc=s=>String(s),attrEsc=esc,planName=n=>n,scaleBar=()=>'',p2Ship=()=>'',p2Item=()=>'',pSlot=()=>'';let PLN=null,section='';const document={addEventListener(){}};"""

    def js(self, expr):
        r = subprocess.run(["node", "-e", self.STUB + sc_csr_hold.HOLD_JS + f";console.log(JSON.stringify({expr}))"], capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        return json.loads(r.stdout)

    def plan(self, cls, own=None):
        d = {"stops": [{"id": str(i), "name": n, "i": None} for i, n in enumerate(("Delta", "Levski", "Baijini", "Everus", "Melodic"))]}
        got = H.along(PLAN, {"c": 24, "a": 0, "b": 0, "d": 0})
        d["hold"] = {"ship": dict(H.hold_of(cls, own, TABLE), name="Ship"), "stops": [
            dict({k: s[k] for k in ("scu", "next", "box")}, guess=False, way=sorted({n for v in s["way"].values() for n in v}), load=s["load"], off=s["off"]) for s in got]}
        return json.dumps(d)

    def test_too_much_is_cut_off_at_the_door(self):
        h = self.js(f"hdPanel({self.plan('RSI_Galaxy')},1)")
        for t in ("111 Too Much", "64 or 576 SCU", "Module Not Confirmed", 'data-hdscu="576"', "After Levski"):
            self.assertIn(t, h)
        self.assertNotIn("Stop 3", h)
        h = self.js(f"hdPanel({self.plan('RSI_Galaxy', {'rsi_galaxy': 576})},1)")
        self.assertIn("401 SCU", h)
        self.assertRegex(h, r"Stop 4</i><i class=.nx.[^>]*>Stop 3")                 # back to door
        self.assertNotIn("Not Confirmed", h)

    def test_an_unknown_ship_asks_for_a_number(self):
        h = self.js(f"hdPanel({self.plan('XXXX_New_Ship')},1)")
        self.assertIn('id="hdIn"', h)
        self.assertIn("Hold Not Known", h)
        self.assertNotIn("Too Much", h)
        self.assertIn('value="50"', self.js(f"hdPanel({self.plan('XXXX_New_Ship', {'xxxx_new_ship': 50})},1)"))

    def test_load_list(self):
        h = re.sub(r"<[^>]+>", " ", self.js(f"hdLoad({self.plan('RSI_Galaxy')},2)"))
        self.assertRegex(h, r"Unload .*Distilled Spirits.*First In, Back .*Construction Pieces.*Aluminum.*On Board.*Last In, Door .*Leave a Way Out for Stop 4")
        self.assertIn("Hold Is Empty", self.js(f"hdLoad({self.plan('RSI_Galaxy')},4)"))

    def test_the_stop_on_show(self):
        p = self.plan("RSI_Galaxy")
        self.assertEqual(self.js(f"[hdAt({p}),(HD.id='3',hdAt({p})),(HD.id='gone',hdAt({p}))]"), [0, 3, 0])


if __name__ == "__main__":
    unittest.main()
