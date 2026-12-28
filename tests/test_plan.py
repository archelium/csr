"""sc_plan: places, stops, rep runs, the next blueprint. Every name and position here is made up."""
import itertools
import math
import os
import random
import sys
import unittest
from datetime import datetime
from unittest import mock

import sc_livelog
import sc_plan as P

R = 1000.0
MID = "00000000-0000-4000-8000-00000000000%d"


def at(lat, lon, r=R):
    a, b = math.radians(lat), math.radians(lon)
    return [round(r * 1000 * v) for v in (math.cos(a) * math.cos(b), math.cos(a) * math.sin(b), math.sin(a))]


def row(name, xyz, typ="Settlement"):
    return [name, "outpost", typ, *xyz, "Area", "", 1, 0, 0]


BODIES = {"Ona": {"sys": "stanton", "r": R}, "Ona II": {"sys": "stanton", "r": 300.0}, "Tuo": {"sys": "pyro", "r": 500.0}}
PLACES = {"Ona": [row("Red Camp", at(0, 0)), row("Blue Camp", at(0, 10)), row("Green Camp", at(0, 20)),
                  row("Campsite", at(10, 0)), row("Campsite", at(20, 0)), row("Twin", at(30, 0)),
                  row("Memorial", at(40, 0)), row("Post Lane", at(50, 0)), row("High Dock", at(0, 0, 1200.0), "Station")],
          "Ona II": [row("Twin", at(5, 5, 300.0)), row("Derelict Outpost", at(6, 6, 300.0))],
          "Tuo": [row("Far Lab", at(0, 0, 500.0)), row("Derelict Outpost", at(6, 6, 500.0))]}
SPACE = {"stanton": [row("Gate", [9 * 10 ** 9, 0, 0]), row("ON-L1 Calm Station", [8 * 10 ** 9, 5, 5])],
         "pyro": [row("Gate", [7 * 10 ** 9, 0, 0])]}
CAT = P.Catalog(BODIES, PLACES, SPACE)


def place(name, body=None):
    return CAT.named(name, body)[0]


def stop(name, *tasks, body=None):
    return {"place": place(name, body), "tasks": [
        {"mission": m, "title": m, "objective": f"{m}{role}{name}", "text": "", "role": role, "cargo": cargo}
        for m, role, cargo in tasks]}


def names(route):
    return [s["place"]["name"] for s in route["stops"]]


class Places(unittest.TestCase):
    def name(self, text, pos=None):
        p, why = P.resolve_place(text, pos, CAT)
        return (p["name"], p["body"], p["how"]) if p else why

    def test_whole_names(self):
        for text in ("Go to Red Camp", "Deliver 0/6 SCU of Iron to Red Camp", "Deliver Lockbox To Red Camp",
                     "Recover Lockbox from Red Camp", "Return to Red Camp.", "Clear Red Camp of All Hostiles ",
                     "Somebody Located at Red Camp", "Go to Red Camp on Ona to find the Target.", 'Go to "Red Camp"',
                     "Deliver Data to Red Camp's Freight Elevator", "Reach Red Camp above Ona"):
            self.assertEqual(self.name(text), ("Red Camp", "Ona", "name"), text)
        self.assertEqual(self.name("Deliver 0/2 SCU of Tin to ON-L1 Calm Station at the L1 Lagrange of Ona"),
                         ("ON-L1 Calm Station", None, "name"))

    def test_part_of_a_name_is_no_match(self):
        self.assertEqual(self.name("Deliver 0/9 SCU of Tin to Someone Memorial"), "none")
        self.assertEqual(self.name("Go to Post Lane West"), "none")
        self.assertEqual(self.name("Defeat Hostile Ships"), "none")
        self.assertEqual(self.name(""), "none")

    def test_two_with_one_name_stay_open(self):
        self.assertEqual(self.name("Go to Twin"), "several")
        self.assertEqual(self.name("Go to Campsite"), "several")
        self.assertEqual(self.name("Go to Twin on Ona II"), ("Twin", "Ona II", "name"))
        self.assertEqual(self.name("Go to Tuo Derelict Outpost"), ("Derelict Outpost", "Tuo", "name"))
        self.assertIsNone(CAT.find("Gate"))
        self.assertEqual(CAT.find("Gate (Pyro)")["sys"], "pyro")

    def test_marker_decides(self):
        x, y, z = at(20, 0)
        p, _ = P.resolve_place("Go to Campsite", [x + 40, y, z - 60], CAT)
        self.assertEqual((p["xyz"], p["how"]), (at(20, 0), "marker"))
        self.assertEqual(self.name("Go to Campsite", [x + 900, y, z]), "several")      # too far off
        self.assertEqual(self.name("Go to Campsite", [3.0, 1.0, 0.0]), "several")      # a zone of its own
        self.assertEqual(self.name("Go to Red Camp", at(20, 0)), "several")            # text and marker disagree
        self.assertEqual(self.name("Go to Remote Outpost near Red Camp", at(20, 0))[0], "Campsite")
        self.assertEqual(self.name("Go to Remote Outpost near Red Camp"), ("Red Camp", "Ona", "near"))

    def test_without_the_catalog(self):
        with mock.patch.dict(sys.modules, {"sc_poi_data": None}):
            self.assertIsNone(P.load_catalog())
        self.assertEqual(P.resolve_place("Go to Red Camp", None, None), (None, "no catalog"))


class Missions(unittest.TestCase):
    TS = "<2030-01-01T10:00:00.000Z> "

    def setUp(self):
        self.s = sc_livelog.LogState()

    def mark(self, mid, oid, pos, cls="Job_Easy", gen="AcmeWorks_CareerBoard"):
        self.s.feed(self.TS + "[Notice] <CLocalMissionPhaseMarker::CreateMarker> Creating objective marker: missionId "
                    f"[{mid}], generator name [{gen}], contract [{cls}], contractDefinitionId[x], objectiveId [{oid}], "
                    "markerEntityId [1], zoneHostId [2], position [x: %.6f, y: %.6f, z: %.6f] [Team][Missions]" % tuple(pos), 1)

    def note(self, text, mid, oid=""):
        self.s.feed(self.TS + f'[Notice] <SHUDEvent_OnNotification> Added notification "{text}: " [1] to queue. '
                    f"New queue size: 1, MissionId: [{mid}], ObjectiveId: [{oid}] [Team]", 1)

    def open(self, **kw):
        return P.open_missions(self.s.missions(), cat=CAT, **kw)

    def test_open_missions(self):
        a, b, c = (MID % i for i in (1, 2, 3))
        self.mark(a, "aa01", at(10, 0))
        self.note("Contract Accepted:  First Job <EM4>[100/300 Rep] [BP]</EM4>", a)
        self.note("New Objective: Go to Campsite", a, "aa01")
        self.note("Contract Accepted:  Second Job", b)
        self.note("Contract Accepted:  Third Job", c)
        self.note("New Objective: Neutralize Target", c, "cc01")
        self.s.feed(self.TS + f"<EndMission> Ending mission for player. MissionId[{b}] CompletionType[Abandon] Reason[x]", 1)
        got = self.open(factions=("Acme Works", "Acme"))
        self.assertEqual([(m["title"], m["giver"], m["cls"], m["bp"]) for m in got],
                         [("First Job", "Acme Works", "Job_Easy", True), ("Third Job", None, None, False)])
        o = got[0]["objectives"][0]
        self.assertEqual((o["text"], o["state"], o["role"], o["place"]["xyz"], o["place"]["how"]),
                         ("Go to Campsite", "active", "other", at(10, 0), "marker"))
        self.assertEqual(P.mission_stops(got)[1],
                         [{"mission": c, "title": "Third Job", "text": "Neutralize Target", "why": "none"}])

    def test_places_still_to_come(self):
        a, b, c = (MID % i for i in (1, 2, 3))
        self.mark(a, "aa01", at(10, 0), cls="CB_MG_G_Eckhart_Locate_Locked-KillHVT_H")
        self.note("Contract Accepted:  Ferret Out", a)
        self.note("New Objective: Go to Campsite", a, "aa01")
        self.mark(b, "bb01", at(20, 0), cls="CB_MG_R_Eckhart_LocateMultiChain-KillHVT_Multi_M")
        self.note("Contract Accepted:  Clear the Board", b)
        self.note("New Objective: Ping Located at Red Camp", b, "bb01")
        self.note("Contract Accepted:  Plain", c)
        got = self.open()
        self.assertEqual([m["later"] for m in got], [1, 1, 0])
        self.assertEqual(got[1]["objectives"][0]["place"]["xyz"], at(20, 0))        # the marker, not the name
        self.mark(a, "aa02", at(0, 10), cls="CB_MG_G_Eckhart_Locate_Locked-KillHVT_H")
        self.note("New Objective: Go to Blue Camp", a, "aa02")
        self.assertEqual(self.open()[0]["later"], 0)

    def test_untracked_contract_uses_its_markers(self):
        a = MID % 1
        self.mark(a, "dropoff_77_0", at(0, 10))
        for i in range(3):
            self.mark(a, f"pickup_77_{i}", at(0, 0))
        self.mark(a, "ab12", [5, 5, 5])
        self.note("Contract Accepted:  Box Run", a)
        stops, left = P.mission_stops(self.open())
        self.assertEqual(left, [])
        self.assertEqual([(s["place"]["name"], s["tasks"][0]["role"]) for s in stops],
                         [("Blue Camp", "deliver"), ("Red Camp", "pickup")])
        self.assertEqual(names(P.plan_route(stops, place("Blue Camp"), cat=CAT)), ["Red Camp", "Blue Camp"])
        # once announced, only what the HUD says counts
        self.note("New Objective: Deliver Lockbox To Blue Camp", a, "dropoff_77_0")
        self.assertEqual(len(self.open()[0]["objectives"]), 1)

    def test_kestrels_state_is_unchanged(self):
        self.mark(MID % 1, "aa01", at(10, 0))
        self.note("Contract Accepted:  First Job", MID % 1)
        self.note("New Objective: Go to Campsite", MID % 1, "aa01")
        c = self.s.state()["contracts"][0]
        self.assertEqual(set(c["objectives"][0]), {"text", "state", "optional"})
        self.assertFalse({"cls", "gen", "marks"} & set(c))

    def test_a_player_can_set_the_place(self):
        self.note("Contract Accepted:  Job", MID % 1)
        self.note("New Objective: Go to Twin", MID % 1, "aa01")
        ms = self.open()
        self.assertEqual(P.mission_stops(ms)[1][0]["why"], "several")
        stops, left = P.mission_stops(ms, {(MID % 1, "aa01"): place("Twin", "Ona")})
        self.assertEqual((stops[0]["place"]["body"], left), ("Ona", []))

    def test_giver_by_title_only_when_certain(self):
        rows = [["A", "Same Title", "One"], ["B", "Same Title", "Two"], ["C", "Own Title", "One"]]
        self.assertIsNone(P.mission_giver({"name": "Same Title"}, rows))
        self.assertEqual(P.mission_giver({"name": "own title"}, rows), "One")
        self.assertEqual(P.mission_giver({"name": "Same Title", "cls": "b"}, rows, {"b": 1}.get), "Two")

    def test_roles(self):
        for text, want in (("Collect package From Red Camp", "pickup"), ("Recover Lockbox from Red Camp", "pickup"),
                           ("Deliver 0/3 SCU of Tin to X", "deliver"), ("Collect and deliver one of the following", "other"),
                           ("Go to X", "other"), ("OPTIONAL: Retrieve Data", "pickup"), ("Collection Point", "other")):
            self.assertEqual(P.objective_role(text), want, text)
        self.assertEqual(P.objective_role("Need 0/5 of Scrip", "dropoff_1_0"), "deliver")


class Routes(unittest.TestCase):
    def test_ground_distance(self):
        quarter = math.pi / 2 * R
        a, b = {"xyz": at(0, 0)}, {"xyz": at(0, 90)}
        self.assertAlmostEqual(P.ground_km(a, b, R), quarter, places=2)
        self.assertAlmostEqual(P.ground_km(a, {"xyz": at(0, 180)}, R), 2 * quarter, places=2)
        self.assertEqual(P.ground_km(a, a, R), 0)
        self.assertAlmostEqual(P.ground_km({"xyz": at(0, 0, R + 3)}, b, R), quarter, places=2)     # a hill
        self.assertAlmostEqual(P.ground_km(place("High Dock"), place("Red Camp"), R), 200, places=2)

    def test_shortest_order(self):
        r = P.plan_route([stop("Green Camp", ("a", "other", None)), stop("Blue Camp", ("b", "other", None))],
                         place("Red Camp"), cat=CAT)
        leg = round(math.radians(10) * R, 1)
        self.assertEqual((names(r), r["km"], r["exact"]), (["Blue Camp", "Green Camp"], round(2 * math.radians(10) * R, 1), True))
        self.assertEqual([s["leg_km"] for s in r["stops"]], [leg, leg])
        self.assertAlmostEqual(r["as_accepted_km"], 3 * leg, delta=.2)

    def test_pickup_first(self):
        s = [stop("Blue Camp", ("a", "deliver", "tin")), stop("Green Camp", ("a", "pickup", "tin"))]
        r = P.plan_route(s, place("Red Camp"), cat=CAT)
        self.assertEqual(names(r), ["Green Camp", "Blue Camp"])
        self.assertIsNone(r["as_accepted_km"])

    def test_only_the_same_cargo_waits(self):
        s = [stop("Blue Camp", ("a", "deliver", "tin")), stop("Green Camp", ("a", "pickup", "iron")),
             stop("Red Camp", ("a", "pickup", "tin"))]
        self.assertEqual(P._pickups_before(s)[0], {2})

    def test_two_places_that_need_each_other(self):
        s = [stop("Red Camp", ("a", "pickup", None), ("b", "deliver", None)),
             stop("Blue Camp", ("a", "deliver", None), ("b", "pickup", None))]
        r = P.plan_route(s, place("Red Camp"), cat=CAT)
        seen = [(x["place"]["name"], t["mission"], t["role"]) for x in r["stops"] for t in x["tasks"]]
        for m in "ab":
            roles = [q[2] for q in seen if q[1] == m]
            self.assertEqual(roles, ["pickup", "deliver"])
        self.assertAlmostEqual(r["km"], 2 * math.radians(10) * R, delta=.2)

    def test_other_bodies_are_kept_apart(self):
        s = [stop("Blue Camp", ("a", "deliver", None)), stop("Far Lab", ("a", "pickup", None)), stop("ON-L1 Calm Station", ("c", "other", None))]
        r = P.plan_route(s, place("Red Camp"), cat=CAT)
        self.assertEqual((names(r), r["stops"][0]["waits"]), (["Blue Camp"], ["Far Lab"]))
        self.assertEqual([(e["body"], e["sys"], len(e["stops"])) for e in r["elsewhere"]], [("Tuo", "pyro", 1), (None, "stanton", 1)])
        self.assertAlmostEqual(r["km"], math.radians(10) * R, delta=.1)
        space = P.plan_route(s, place("ON-L1 Calm Station"), cat=CAT)
        self.assertEqual((space["stops"], space["km"], len(space["elsewhere"])), ([], 0.0, 3))

    def test_no_start_and_no_stops(self):
        r = P.plan_route([stop(n, ("a", "other", None)) for n in ("Green Camp", "Red Camp", "Blue Camp")], cat=CAT)
        self.assertEqual((r["body"], r["stops"][0]["leg_km"]), ("Ona", 0.0))
        self.assertAlmostEqual(r["km"], math.radians(20) * R, delta=.1)
        self.assertEqual(P.plan_route([], place("Red Camp"), cat=CAT)["stops"], [])
        self.assertIsNone(P.plan_route([])["body"])

    def random_stops(self, rng, n):
        return [{"place": {"name": str(i), "sys": "stanton", "body": "Ona", "xyz": at(rng.uniform(-80, 80), rng.uniform(-180, 180))},
                 "tasks": [{"mission": i // 2, "title": "", "objective": str(i), "text": "", "cargo": None,
                            "role": "pickup" if i % 2 else "deliver"}]} for i in range(n)]

    def test_exact_against_every_order(self):
        rng = random.Random(4)
        for _ in range(5):
            s = self.random_stops(rng, 6)
            r = P.plan_route(s, place("Red Camp"), cat=CAT)
            best = min(sum(P.ground_km(a, b, R) for a, b in zip([place("Red Camp")] + [s[i]["place"] for i in o], [s[i]["place"] for i in o]))
                       for o in itertools.permutations(range(6)) if all(o.index(i + 1) < o.index(i) for i in (0, 2, 4)))
            self.assertAlmostEqual(r["km"], best, delta=.1)

    def test_search_above_eight(self):
        rng = random.Random(5)
        s = self.random_stops(rng, 14)
        r = P.plan_route(s, place("Red Camp"), cat=CAT)
        self.assertFalse(r["exact"])
        order = [int(n) for n in names(r)]
        self.assertEqual(sorted(order), list(range(14)))
        for i in range(0, 14, 2):
            self.assertLess(order.index(i + 1), order.index(i))
        near = self.random_stops(rng, 8)
        best = P.plan_route(near, place("Red Camp"), cat=CAT)["km"]
        with mock.patch.object(P, "EXACT_STOPS", 0):
            self.assertLess(P.plan_route(near, place("Red Camp"), cat=CAT)["km"], best * 1.3)


def con(dbg, giver, need, gains, systems=("Nyx",), standing="Pro"):
    return [dbg, dbg.replace("_", " "), giver, 1, standing if need else "", need, gains[0][1] if gains else 0, gains, True, list(systems), ""]


LADDER = {"c": 5000, "l": [["Hostile", -1], ["Neutral", 0], ["Pro", 1000], ["Expert", 3000]]}
FACTIONS = {"Acme": LADDER, "Bolt": LADDER}
ROWS = [con("Acme_Easy", "Acme", 0, [["Acme", 100]]), con("Acme_Hard", "Acme", 1000, [["Acme", 400]]),
        con("Acme_Intro", "Acme", 0, [["Acme", 900]]), con("Acme_Old", "Acme", 0, [["Acme", 900]], systems=()),
        con("Acme_Mixed", "Acme", 0, [["Acme", 60], ["Acme", 300]]), con("Acme_Pays_Bolt", "Acme", 1000, [["Bolt", 500]]),
        con("Nobody_Job", "", 1000, []), con("Mia_Job", "Acme", 0, [["Mia", 70]])]
MATCH = {r[0]: i for i, r in enumerate(ROWS)}.get


class Rep(unittest.TestCase):
    def test_counted_minimum(self):
        got = P.counted_rep({"Acme_Easy": 3, "Acme_Mixed": 2, "Acme_Pays_Bolt": 1, "Mia_Job": 1, "Unknown": 9}, ROWS, MATCH)
        self.assertEqual(got, {"Acme": 3 * 100 + 2 * 60, "Bolt": 500, "Mia": 70})

    def test_runs(self):
        r = P.rep_runs("Acme", ROWS, FACTIONS, {"Acme": 350}, done={0: 3})
        self.assertEqual((r["standing"], r["next"], r["next_rep"], r["gap"], r["source"]), ("Neutral", "Pro", 1000, 650, "counted"))
        self.assertEqual([(c["id"], c["rep"], c["rep_max"], c["runs"], c["done"]) for c in r["contracts"]],
                         [("Acme_Easy", 100, 100, 7, 3), ("Acme_Mixed", 60, 300, 11, 0)])

    def test_faction_paid_not_the_giver(self):
        self.assertEqual(P.rep_runs("Bolt", ROWS, FACTIONS, {"Bolt": 5000})["contracts"], [])
        r = P.rep_runs("Bolt", ROWS, FACTIONS, {"Acme": 1000})          # the standing asked for is Acme's
        self.assertEqual([(c["id"], c["runs"]) for c in r["contracts"]], [("Acme_Pays_Bolt", 2)])
        m = P.rep_runs("Mia", ROWS, FACTIONS, {"Mia": 70})              # no standings in the data
        self.assertEqual((m["next"], m["gap"], m["contracts"][0]["runs"]), (None, None, None))

    def test_own_entry(self):
        own = {"Acme": {"rep": 2900, "counted": 300, "at": None}}
        self.assertEqual(P.rep_have("Acme", {"Acme": 350}, own), (2950, "entry"))
        self.assertEqual(P.rep_have("Acme", {"Acme": 4000}, own), (6600, "entry"))
        self.assertEqual(P.rep_have("Acme", {"Acme": 350}, {"Acme": {"rep": 10, "counted": 350}}), (350, "counted"))
        r = P.rep_runs("Acme", ROWS, FACTIONS, {"Acme": 350}, own)
        self.assertEqual((r["next"], r["gap"], r["contracts"][0]["id"], r["contracts"][0]["runs"]), ("Expert", 50, "Acme_Hard", 1))
        self.assertIsNone(P.rep_runs("Acme", ROWS, FACTIONS, {"Acme": 3000})["gap"])

    def test_unknown_gate_is_never_open(self):
        self.assertEqual(P.contract_gap(ROWS[6], FACTIONS, {}), (None, None))

    def test_validation(self):
        ok = lambda v: P.validate_own_rep({"faction": "Acme", "rep": v}, FACTIONS)
        for v, want in ((0, 0), (5000, 5000), ("1,650", 1650), (" 1 650 ", 1650), ("", None), (None, None)):
            self.assertEqual(ok(v), (True, ("Acme", want)), v)
        for v in (-1, 5001, True, 1.5, "abc", "-5", [], "9" * 30, "\u00b2"):
            self.assertFalse(ok(v)[0], v)
        self.assertEqual(P.validate_own_rep({"faction": "Nope", "rep": 1}, FACTIONS), (False, "Unknown faction."))
        self.assertFalse(P.validate_own_rep({"faction": [], "rep": 1}, FACTIONS)[0])
        self.assertFalse(P.validate_own_rep([], FACTIONS)[0])

    def test_damaged_config(self):
        for bad in (None, {}, {P.REP_KEY: 3}, {P.REP_KEY: {"p": []}}, {P.REP_KEY: {"p": {"Acme": 5, "Bolt": {"rep": "x"}}}}):
            self.assertEqual(P.own_rep(bad, "p"), {})
        self.assertEqual(P.with_own_rep({P.REP_KEY: "x"}, "p", "Acme", 5, now=datetime(2030, 1, 1)),
                         {"p": {"Acme": {"rep": 5, "counted": 0, "at": "2030-01-01T00:00:00"}}})


RANKS = {"c": 9000, "l": [["Trainee", 0], ["Rookie", 50], ["Master", 7000]]}
HAUL = {"Acme": LADDER, "Bolt": LADDER, "Red Line Haul": RANKS}


class Proven(unittest.TestCase):
    """Contracts the player accepted, mission ids and names are made up."""

    def log(self, *steps):
        """steps: (second, "join") | (second, "share", n) | (second, "accept", n, title, class, generator)"""
        a = P.AcceptLog()
        t = lambda s: f"2030-01-01T10:{s // 60:02d}:{s % 60:02d}"
        for sec, kind, *x in steps:
            if kind == "join":
                a.feed("<Join PU> address[1] shard[x]", t(sec))
                continue
            mid = f"{x[0]:08d}-0000-4000-8000-000000000000"
            if kind == "share":
                a.feed(f"[Notice] <MissionShared> Received share push message: ownerId[5] - missionId[{mid}] [Team]", t(sec))
                continue
            if len(x) > 2:
                a.feed(f"<CLocalMissionPhaseMarker::CreateMarker> Creating objective marker: missionId [{mid}], generator name [{x[3]}], "
                       f"contract [{x[2]}], contractDefinitionId[z]", t(sec))
            a.feed(f'<SHUDEvent_OnNotification> Added notification "Contract Accepted:  {x[1]}: " [4] to queue. New queue size: 1, '
                   f"MissionId: [{mid}], ObjectiveId: [] [Team]", t(sec))
        diff = lambda a, b: round((datetime.fromisoformat(b) - datetime.fromisoformat(a)).total_seconds())
        return a.result(t(0), diff)

    def sess(self, day, *steps, patch="9.0", done=None):
        return {"start": datetime(2030, 5, day, 10), "patch": patch, "accepts": self.log((0, "join"), *steps), "contracts_cls": done or {}}

    HARD = ("Hard Job <EM4>[BP]</EM4>", "Acme_Hard", "Acme_Generator")

    def proven(self, *sessions, **kw):
        return {f: (p["rep"], p["standing"], p["by"], p["at"][:10]) for f, p in P.proven_rep(sessions, ROWS, HAUL, **kw).items()}

    def test_own_contract_proves_its_standing(self):
        s = [self.sess(3, (300, "accept", 1, *self.HARD)), self.sess(4, (300, "accept", 2, *self.HARD))]
        self.assertEqual(self.proven(*s), {"Acme": (1000, "Pro", "wiki", "2030-05-03")})
        self.assertEqual(P.proven_rep(s, ROWS, HAUL)["Acme"]["reason"], "Pro Contract Accepted, May 3")

    def test_title_names_the_standing(self):
        s = self.sess(18, (300, "accept", 1, "Master Rank - Direct Bulk Cargo Haul", "Not_In_The_Wiki", "RedLine_Hauling"))
        self.assertEqual(self.proven(s), {"Red Line Haul": (7000, "Master", "title", "2030-05-18")})
        self.assertEqual(P.proven_rep([s], ROWS, HAUL)["Red Line Haul"]["reason"], "Master Rank Contract Accepted, May 18")
        for title in ("Trainee Rank - Haul", "Mastery of Nothing", "Expert Rank - Haul"):
            self.assertEqual(self.proven(self.sess(1, (300, "accept", 1, title, "X", "RedLine_Hauling"))), {}, title)

    def test_shared_contracts_prove_nothing(self):
        self.assertEqual(self.proven(self.sess(1, (290, "share", 1), (300, "accept", 1, *self.HARD))), {})
        self.assertEqual(self.proven(self.sess(1, (300, "accept", 1, *self.HARD), (900, "share", 1))), {})
        # shared in an older log, announced again in a later one
        old, late = self.sess(1, (290, "share", 1)), self.sess(2, (900, "accept", 1, *self.HARD))
        self.assertEqual(self.proven(old, late), {})
        self.assertEqual(self.proven(old, late, start="9.0"), {})

    def test_a_notice_right_after_joining_is_not_sure(self):
        early, late = self.sess(1, (60, "accept", 1, *self.HARD)), self.sess(2, (900, "accept", 1, *self.HARD))
        self.assertEqual(self.proven(early, late), {})
        a = P.AcceptLog()                       # no server join in the log at all
        a.feed('Added notification "Contract Accepted: X: " [4] MissionId: [00000001-0000-4000-8000-000000000000]', "2030-01-01T10:00:00")
        self.assertEqual(a.result("2030-01-01T10:00:00", lambda x, y: 0)["own"], {})

    def test_an_old_contract_announced_after_the_start_is_not_new(self):
        s = [self.sess(1, (300, "accept", 1, *self.HARD), patch="8.9"), self.sess(2, (900, "accept", 1, *self.HARD))]
        self.assertEqual(self.proven(*s, start="9.0"), {})
        self.assertEqual(self.proven(*s), {"Acme": (1000, "Pro", "wiki", "2030-05-01")})

    def test_giver_and_wiki_have_to_agree(self):
        ask = lambda cls, gen, rank=None, rows=ROWS: P.asked_standing(cls, gen, rank, {r[0].lower(): i for i, r in enumerate(rows)}, rows, HAUL)
        self.assertEqual(ask("acme_hard", "Acme_Generator"), ("Acme", "Pro", 1000))
        self.assertIsNone(ask("Acme_Hard", "Bolt_Generator"))
        self.assertIsNone(ask("Acme_Hard", "Somebody_Generator"))
        self.assertIsNone(ask("Acme_Hard_2", "Acme_Generator"))          # a class like it is not enough
        self.assertIsNone(ask("Acme_Easy", "Acme_Generator"))
        self.assertIsNone(ask("Odd", "Acme_Generator", rows=[con("Odd", "Acme", 1234, [["Acme", 1]])]))     # no step of the ladder
        self.assertEqual(ask("Acme_Hard", "RedLine_Hauling", "Master"), ("Red Line Haul", "Master", 7000))

    def test_generator_names(self):
        f = {"Red Line Haul": 1, "Mia Volt": 1, "Acme": 1, "Acme Two": 1, "Twin A": 1, "Twin B": 1}
        for gen, want in (("RedLine_Hauling", "Red Line Haul"), ("Acme_X", "Acme"), ("Twin_X", None), ("Volta_X", None), ("", None), (None, None)):
            self.assertEqual(P.generator_faction(gen, f), want, gen)
        self.assertEqual(P.generator_faction("Voltan_X", {"Mia Voltan": 1}), "Mia Voltan")

    def test_start_is_a_choice(self):
        s = [self.sess(1, (300, "accept", 1, *self.HARD), patch="8.9", done={"Acme_Easy": 9}), self.sess(5, patch="9.1", done={"Acme_Easy": 2}),
             self.sess(6, patch="preview", done={"Acme_Easy": 1}), self.sess(2, patch="preview", done={"Acme_Easy": 1})]
        self.assertEqual(P.proven_rep(s, ROWS, HAUL)["Acme"]["rep"], 1000)
        self.assertEqual(P.proven_rep(s, ROWS, HAUL, "9.0"), {})
        self.assertEqual([x["patch"] for x in P.since_start(s, "9.0")], ["9.1", "preview"])
        self.assertEqual(P.since_start(s, "10.0"), [])

    def test_the_highest_of_the_three(self):
        k = P.KnownRep({"Acme": 300}, {"Acme": {"rep": 1000}})
        self.assertEqual(P.rep_have("Acme", k), (1000, "proven"))
        self.assertEqual(P.rep_have("Acme", P.KnownRep({"Acme": 1200}, k.proven)), (1200, "counted"))
        self.assertEqual(P.rep_have("Acme", k, {"Acme": {"rep": 1500, "counted": 200}}), (1600, "entry"))    # not 1500 + 800
        self.assertEqual(P.rep_have("Acme", k, {"Acme": {"rep": 20, "counted": 300}}), (1000, "proven"))
        r = P.rep_runs("Acme", ROWS, FACTIONS, k)
        self.assertEqual((r["counted"], r["proven"]["rep"], r["have"], r["source"], r["gap"], r["contracts"][0]["id"]),
                         (300, 1000, 1000, "proven", 2000, "Acme_Hard"))


def bp(key, *src):
    return {"k": key, "n": key.upper(), "u": [[dbg, chance, dbg] for dbg, chance in src]}


BPS = [bp("a", ("Acme_Easy", 1.0)), bp("b", ("Acme_Easy", 1.0)), bp("c", ("Acme_Easy", 1.0)), bp("d", ("Acme_Easy", 1.0)),
       bp("e", ("Acme_Hard", 1.0)), bp("f", ("Acme_Intro", 1.0), ("Gone", 1.0)), bp("g", ("Acme_Mixed", .25)), bp("h")]


class Blueprints(unittest.TestCase):
    def next(self, tracked, rep=0, owned=()):
        return P.next_blueprint(tracked, BPS, ROWS, FACTIONS, {"Acme": rep}, owned=owned)

    def test_fewest_runs(self):
        p = self.next(["a", "e"], rep=900)
        self.assertEqual((p["key"], p["rep_runs"], p["missing"], p["runs"], p["reason"]),
                         ("e", 1, 1, 2, "100 rep to go, then 1 of 1 still missing"))
        p = self.next(["a", "e"], rep=0)
        self.assertEqual((p["key"], p["open"], p["runs"], p["runs_most"], p["reason"]),
                         ("a", True, 3, 4, "Open now, 4 of 4 still missing"))

    def test_owned_ones_shrink_the_pool(self):
        p = self.next(["a"], owned=("b", "c", "d"))
        self.assertEqual((p["missing"], p["runs"], p["runs_most"]), (1, 1, 1))

    def test_chance(self):
        self.assertEqual(self.next(["g"])["runs"], 4)

    def test_a_contract_switched_off_comes_last(self):
        off = con("Acme_Off", "Acme", 0, [["Acme", 5000]]) + [{"nr": 1}]
        rows, stock = ROWS + [off], [bp("x", ("Acme_Off", 1.0)), bp("y", ("Acme_Off", 1.0), ("Acme_Hard", 1.0)), bp("z", ("Acme_Hard", 1.0))]
        got = P.blueprint_paths(None, stock, rows, FACTIONS, {"Acme": 0})
        self.assertEqual({k: (p["id"], p["off"]) for k, p in got.items()}, {"x": ("Acme_Off", True), "y": ("Acme_Hard", False), "z": ("Acme_Hard", False)})
        self.assertEqual(P.next_blueprint(["x", "z"], stock, rows, FACTIONS, {"Acme": 0})["key"], "z")
        self.assertNotIn("Acme_Off", [c["id"] for c in P.rep_runs("Acme", rows, FACTIONS, {"Acme": 0})["contracts"]])
        self.assertEqual(P.standings(stock, rows, FACTIONS)["Acme"], P.standings([bp("y", ("Acme_Hard", 1.0)), bp("z", ("Acme_Hard", 1.0))], ROWS, FACTIONS)["Acme"][:1] + [["Pro", 1000, 2, ["y", "z"]]] + [["Expert", 3000, 0, []]])

    def test_nothing_to_suggest(self):
        self.assertIsNone(self.next([]))
        self.assertIsNone(self.next(["a"], owned=("a",)))
        self.assertIsNone(self.next(["f", "h", "unknown"]))      # intro, retired, no source


class Playtime(unittest.TestCase):
    def test_days_for_a_new_player(self):
        s = [{"start": datetime(2030, 1, 1, 23), "dur": 7200, "patch": "9.0"},
             {"start": "2030-01-04T10:00:00", "dur": 1800, "patch": "9.0"}, {"start": None, "dur": 50, "patch": None}]
        self.assertEqual(P.playtime(s), {"by": "day", "rows": [["2030-01-01", 1.0], ["2030-01-02", 1.0], ["2030-01-03", 0.0], ["2030-01-04", .5]]})
        self.assertEqual(P.hours_per_day(s, days=2), [["2030-01-03", 0.0], ["2030-01-04", .5]])
        self.assertEqual(P.playtime([]), {"by": "day", "rows": []})

    def test_patches_in_the_order_played(self):
        s = [{"start": datetime(2030, 3, 1), "dur": 3600, "patch": "9.10"}, {"start": datetime(2030, 1, 1), "dur": 7200, "patch": "9.9"}]
        self.assertEqual(P.playtime(s), {"by": "patch", "rows": [["9.9", 2.0], ["9.10", 1.0]]})


if __name__ == "__main__":
    unittest.main()
