"""sc_ship_log: flights, losses, places by number. Every name, id and position here is made up."""
import json
import os
import re
import tempfile
import unittest
from collections import Counter
from datetime import datetime

import sc_ship_log as L
import sc_stats
import sc_tlm_stats as TS

T0 = datetime(2030, 1, 1, 10)
ME, ME_ID = "Pilot_A", "200000000001"


def stamp(sec):
    return f"2030-01-01T{10 + sec // 3600:02d}:{sec % 3600 // 60:02d}:{sec % 60:02d}"


def spot(n, land=None):
    return (f"[Notice] <Update Inventory Location> Player [{ME}] is changing location. Landing [0] -> [{n if land is None else land}]. "
            f"Location [0] -> [{n}]. Pending [0] [Team][Inventory]")


def opened(code):
    return f"[Notice] <RequestLocationInventory> Player[{ME}] requested inventory for Location[{code}] [Team]"


def seat(cls, vid):
    return f"[Notice] <Vehicle Control Flow> granted control token for '{cls}_{vid}' [Team]"


def old(cls, vid, killer, kid, why, zone="OOC_Stanton_1b_Aberdeen", frm=0, to=2):
    return (f"[Notice] <Vehicle Destruction> CVehicle::OnAdvanceDestroyLevel: Vehicle '{cls}_{vid}' [{vid}] in zone '{zone}' "
            f"[pos x: 0.0, y: 0.0, z: 0.0 vel x: 0.0, y: 0.0, z: 0.0] driven by 'unknown' [0] advanced from destroy level "
            f"{frm} to {to} caused by '{killer}' [{kid}] with '{why}' [Team]")


def new(cls, vid, owner, killer, kid, why, frm=0, to=2):
    return (f"[Notice] <Vehicle Destroyed> Vehicle '{cls}_{vid}' [{vid}] class '{cls}' (owner player [{owner}], driver [0]) "
            f"destroyed: reason [{why}] level [{frm}] -> [{to}] flags [1] killer '{killer}' [{kid}] authority [0] [Team]")


def log(*lines):
    s = L.ShipLog()
    for sec, line in lines:
        s.feed(line, stamp(sec))
    diff = lambda a, b: round((datetime.fromisoformat(b) - datetime.fromisoformat(a)).total_seconds())
    return s.result(stamp(0), ME, ME_ID, diff)


V = "9000000%05d"


class Losses(unittest.TestCase):
    def kinds(self, *lines):
        return [(r["cls"], r["kind"], r["by"]) for r in log(*lines)["losses"]]

    def test_self_destruct_is_no_loss(self):
        a, b, c = V % 1, V % 2, V % 3
        self.assertEqual(self.kinds((1, seat("ACME_Ox", a)), (9, old("ACME_Ox", a, ME, ME_ID, "SelfDestruct", "Hangar_MediumTop_RestStop_77777777"))),
                         [("ACME_Ox", "self_destruct", "you")])
        self.assertEqual(self.kinds((1, seat("ACME_Ox", b)), (9, old("ACME_Ox", b, f"ACME_Ox_{b}", b, "SelfDestruct"))),
                         [("ACME_Ox", "unsure", "ship")])
        self.assertEqual(self.kinds((1, seat("ACME_Ox", c)), (9, old("ACME_Ox", c, "Rival", "5", "SelfDestruct"))),
                         [("ACME_Ox", "lost", "other")])

    def test_only_ships_you_sat_in_count_in_the_old_format(self):
        a = V % 1
        self.assertEqual(self.kinds((9, old("ACME_Ox", a, "Rival", "5", "Combat"))), [])
        self.assertEqual(self.kinds((1, seat("ACME_Ox", a)), (8, old("ACME_Ox", a, "Rival", "5", "Combat", to=1))), [])

    def test_new_format_goes_by_the_owner(self):
        a, b, c = V % 1, V % 2, V % 3
        got = self.kinds((1, new("ACME_Ox", a, ME_ID, "none", "0", "Collision")), (2, new("ACME_Bee", b, "777", ME, ME_ID, "Combat")),
                         (3, new("ACME_Bee", c, ME_ID, ME, ME_ID, "SelfDestruct")), (4, new("ACME_Bee", c, ME_ID, ME, ME_ID, "SelfDestruct", 2, 3)))
        self.assertEqual(got, [("ACME_Ox", "lost", "none"), ("ACME_Bee", "self_destruct", "you")])

    def test_crippled_first(self):
        a = V % 1
        r = log((1, seat("ACME_Ox", a)), (5, old("ACME_Ox", a, "Rival", "5", "Combat", to=1)),
                (30, old("ACME_Ox", a, ME, ME_ID, "SelfDestruct", frm=1)))["losses"]
        self.assertEqual([(x["kind"], x["crippled"], x["sec"], x["zone"]) for x in r], [("self_destruct", True, 30, "OOC_Stanton_1b_Aberdeen")])


class Spots(unittest.TestCase):
    def test_numbers_and_codes(self):
        r = log((5, spot(111)), (6, opened("Port_X")), (7, spot(111)), (9, spot(222, 0)), (10, opened("INVALID")), (12, spot(0)), (13, opened("Port_Y")))
        self.assertEqual(r["at"], [[5, "111", 1], [9, "222", 0]])
        self.assertEqual(r["codes"], {"111": "Port_X"})

    def test_a_number_with_two_codes_proves_nothing(self):
        self.assertEqual(log((5, spot(111)), (6, opened("Port_X")), (7, opened("Port_Y")))["codes"], {})
        s = [{"shiplog": {"codes": {"1": "A", "2": "B"}}}, {"shiplog": {"codes": {"1": "C"}}}, {}]
        self.assertEqual(L.known_codes(s, {"places": {"2": "B", "3": "D"}}), {"2": "B", "3": "D"})
        # the player's own log beats the table: a number that means something else for them is dropped
        self.assertEqual(L.known_codes(s[:1], {"places": {"1": "Z", "3": "D"}}), {"2": "B", "3": "D"})

    def where(self):
        table = {"places": {}, "sites": {"5": ["Ruin", "Aberdeen"]}, "areas": {"5": ["Aberdeen", "Stanton"], "6": ["Aberdeen", "Stanton"]}}
        return L.Where({"1": "Port_X"}, table, lambda c: (c.replace("_", " "), "Stanton", "Station"), {"Stanton1b": "Aberdeen"})

    def test_where(self):
        w = self.where()
        pick = lambda p: (p["name"], p["area"], p["system"])
        self.assertEqual(pick(w.number("1")), ("Port X", None, "Stanton"))
        self.assertEqual(pick(w.number("5")), ("Ruin", "Aberdeen", "Stanton"))
        self.assertEqual(pick(w.number("6")), (None, "Aberdeen", "Stanton"))
        self.assertEqual(pick(w.number("7")), (None, None, None))
        self.assertEqual(pick(w.telemetry("Stanton1b", "x", "5")), ("Ruin", "Aberdeen", "Stanton"))
        self.assertEqual(pick(w.telemetry("Pyro3", "Bloom", "5")), (None, "Bloom", "Pyro"))       # the number is an old one
        self.assertEqual(pick(w.telemetry("NyxSolarSystem", "Nyx System", "5")), (None, None, "Nyx"))
        self.assertEqual(pick(w.telemetry("Port_X", "X", "5")), ("Port X", None, "Stanton"))
        self.assertEqual(pick(w.telemetry(None, None, "6")), (None, "Aberdeen", "Stanton"))
        self.assertEqual(pick(w.zone("OOC_Stanton_1b_Aberdeen")), (None, "Aberdeen", "Stanton"))
        self.assertEqual(pick(w.zone("Hangar_LargeTop_NewBabbage")), ("Hangar, New Babbage", None, None))
        self.assertEqual(pick(w.zone("Hangar_MediumFront_RestStop_Pyro")), ("Hangar", None, "Pyro"))
        self.assertEqual(pick(w.zone("layout_int_science")), (None, None, None))

    def test_table(self):
        t = L.spot_table()
        self.assertGreater(len(t["places"]), 100)
        for part in t.values():
            self.assertTrue(all(re.fullmatch(r"\d{1,10}", n) for n in part))
        self.assertFalse(set(t["places"]) & set(t["sites"]))
        self.assertTrue(all(re.fullmatch(r"[\w().' -]+", c) for c in t["places"].values()))
        self.assertEqual(L.spot_table(os.path.join(tempfile.gettempdir(), "not-there.json")), {"places": {}, "sites": {}, "areas": {}})


def fly(*steps):
    """steps: (t, class or None, landed, location id)"""
    f = TS._Flights()
    for t, cls, landed, loc in steps:
        st = {TS.HIER % (0, "id"): "NyxSolarSystem", TS.HIER % (2, "id"): loc, TS.HIER % (2, "display_name"): loc.lower()}
        if cls:
            st[TS.CLASS] = cls
            if landed:
                st[TS.LANDED] = True
        f.step(t, st, bool(cls))
    return f.result()


class Flights(unittest.TestCase):
    def test_from_landed_to_landed(self):
        self.assertEqual(fly((0, "Ox", True, "A"), (5, "Ox", False, "A"), (50, "Ox", False, "B"), (95, "Ox", True, "B")),
                         [[5, 90, "Ox", 45, ["A", "a"], ["B", "b"]]])

    def test_out_of_the_seat_on_the_way(self):
        up = [(0, "Ox", True, "A"), (5, "Ox", False, "A"), (20, "Ox", False, "A"), (30, None, False, "A")]
        self.assertEqual(fly(*up, (40, "Ox", False, "B"), (60, "Ox", True, "B"))[0][:2], [5, 55])
        self.assertEqual(fly(*up, (4000, "Ox", True, "B")), [[5, None, "Ox", 15, ["A", "a"], None]])     # landed unseen
        self.assertEqual(fly(*up, (40, "Bee", True, "B")), [[5, None, "Ox", 15, ["A", "a"], None]])
        self.assertEqual(fly(*up), [[5, None, "Ox", 15, ["A", "a"], None]])

    def test_starts_in_the_air(self):
        self.assertEqual(fly((0, "Ox", False, "A"), (50, "Ox", True, "B")), [])

    def test_import_takes_only_clean_flights(self):
        good = [[5, None, "Ox", 1.5, ["A", "a"], None]]
        self.assertTrue(sc_stats._flights_ok(good))
        for bad in ("x", [[1]], [[-1, None, "Ox", 1, None, None]], [[1, None, 5, 1, None, None]], [[1, None, "Ox", 1, ["A"], None]],
                    [[float("nan"), None, "Ox", 1, None, None]]):
            self.assertFalse(sc_stats._flights_ok(bad), bad)


def sess(day, patch="9.0", **kw):
    return {"start": datetime(2030, 1, day, 10), "dur": 7200, "patch": patch, "build": None, "channel": "LIVE", **kw}


class OneShip(unittest.TestCase):
    where = Spots.where

    def test_flights(self):
        s = [sess(1), sess(2, shiplog={"losses": [], "codes": {}, "at": [[0, "1", 1], [700, "6", 0], [900, "5", 1]]}), sess(3)]
        e = {"started": "2030-01-02T10:10:00", "flights": [[60, 300, "Ox", 300, ["Port_X", "X"], ["Stanton1b", "x"]], [400, 5, "Ox", 5, None, None],
                                                           [500, None, "Ox", 80, None, None], [600, 90, "Bee", 90, None, None]]}
        r = L.ship_flights(s, {id(s[1]): [e], id(s[2]): [{"started": "2030-01-03T10:00:00"}]}, lambda c: c == "Ox", self.where())
        self.assertEqual((r["takeoffs"], r["since"], r["recorded"], r["sessions"]), (2, "2030-01-02T10:10:00", 1, 2))
        a, b = r["rows"][1], r["rows"][0]
        self.assertEqual((a["at"], a["secs"], a["start"]["name"], a["end"]["name"], a["end"]["area"]),
                         ("2030-01-02T10:11:00", 300, "Port X", "Ruin", "Aberdeen"))
        self.assertEqual((b["landed"], b["secs"], b["end"]), (False, None, None))
        self.assertIsNone(L.ship_flights(s[:1], {}, lambda c: True, self.where())["since"])

    def test_losses_and_the_gap(self):
        row = lambda kind, sec=60, zone=None: {"sec": sec, "cls": "Ox", "kind": kind, "reason": "Combat", "by": "other", "zone": zone, "crippled": False}
        log_ = lambda *r, at=(): {"losses": list(r), "codes": {}, "at": list(at)}
        s = [sess(1, "1", shiplog=log_(row("lost", zone="OOC_Stanton_1b_Aberdeen"), row("self_destruct", zone="layout"))),
             sess(2, "2"), sess(4, "3"), sess(5, "4"),
             sess(6, "4", shiplog=log_(row("lost"), row("unsure", 5000), at=[[10, "6", 0]]))]
        r = L.ship_losses(s, lambda c: c == "Ox", self.where(), lambda q: q["patch"] in ("1", "4"))
        self.assertEqual((r["lost"], r["self_destruct"], r["unsure"], r["sessions"], r["unread"]), (2, 1, 1, 2, 1))
        self.assertEqual(r["gaps"], [{"from": "2030-01-02T10:00:00", "to": "2030-01-04T10:00:00", "patches": ["2", "3"], "sessions": 2}])
        self.assertEqual([(x["kind"], x["place"] and x["place"]["area"]) for x in r["rows"]],
                         [("unsure", None), ("lost", "Aberdeen"), ("lost", "Aberdeen"), ("self_destruct", None)])

    def test_hours(self):
        s = [sess(1, "1", seat={"Ox": 3600}), sess(2, "2", seat={"Ox": 1800}, seat_n={"Ox": 3, "Bee": 1}, aboard={}), sess(3, "2", seat={"Bee": 9}, aboard={"Ox": 7200})]
        r = L.ship_hours(s, "Ox", lambda k: k, lambda q: q["start"].day == 3)
        self.assertEqual(r["rows"], [{"patch": "1", "seat": 1.0, "aboard": None, "part": False, "seated": 0, "sessions": 1},
                                     {"patch": "2", "seat": .5, "aboard": 2.0, "part": True, "seated": 3, "sessions": 2}])
        self.assertEqual((r["seat_since"], r["aboard_since"]), ("2030-01-01T10:00:00", "2030-01-03T10:00:00"))

    def test_times_in_the_seat(self):
        t = lambda m, s=0: datetime(2030, 1, 1, 10, m, s)
        self.assertEqual(sc_stats._stretches([(t(1), t(2)), (t(2, 30), t(3)), (t(9), t(10))]), 2)
        self.assertEqual(sc_stats._stretches([]), 0)

    def test_which_builds_log_a_destroyed_ship(self):
        for patch, build, want in (("4.3", "4.3.161.1", True), ("4.4", "4.4.162.9", True), ("4.4", "4.4.163.1", False), ("4.9", "4.9.1.1", False),
                                   ("4.10", "4.10.197.1", False), ("4.10", "4.10.200.1", True), ("5.0", "5.0.205.1", True)):
            self.assertEqual(sc_stats.logs_lost_ships({"patch": patch, "build": build}), want, build)

    def test_from_a_log_to_the_page(self):
        vid = V % 1
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "Game.log")
            with open(path, "w", encoding="utf-8") as fh:
                for sec, line in ((0, "Branch: sc-alpha-4.3.0"), (1, f"<Legacy login response> Handle[{ME}] login"), (5, seat("DRAK_Corsair", vid)),
                                  (90, spot(141)), (95, opened("RR_HUR_LEO")), (99, old("DRAK_Corsair", vid, "Rival", "5", "Combat"))):
                    fh.write(f"<{stamp(sec)}.000Z> {line}\n")
            s = sc_stats.scan_log(path)
        self.assertEqual(s["shiplog"]["codes"], {"141": "RR_HUR_LEO"})
        json.dumps(s["shiplog"])
        name = sc_stats.SHIPS.display("DRAK_Corsair")[0]
        h = sc_stats.ship_history(name, [s], {})
        self.assertEqual((h["losses"]["lost"], h["losses"]["rows"][0]["place"]["area"]), (1, "Aberdeen"))
        self.assertEqual(h["flights"]["takeoffs"], 0)
        self.assertEqual(Counter(sc_stats.ship_history("Other", [s], None)["losses"])["lost"], 0)



class NoShipTests(unittest.TestCase):
    def test_a_vehicle_without_a_class_is_no_ship(self):
        import sc_stats
        self.assertIsNone(sc_stats.ship_namer()("Default"))


if __name__ == "__main__":
    unittest.main()
