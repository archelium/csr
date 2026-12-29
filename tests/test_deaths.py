"""Where you died: what the log says about it, what CSR makes of it, and the exact spot CSR had at that moment."""
import json
import os
import re
import sys
import tempfile
import types
import unittest
from datetime import datetime
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_csr_data  # noqa: E402
import sc_deaths  # noqa: E402
import sc_livelog  # noqa: E402
import sc_myspots  # noqa: E402
import sc_stats  # noqa: E402
import sc_where  # noqa: E402

ME, ME_ID = "TestPilot", "200000000001"
# lines of LIVE logs, handles and ids replaced
DEAD = ("<{t}.614Z> [Notice] <[ActorState] Dead> [ACTOR STATE][CSCActorControlStateDead::PrePhysicsUpdate] Actor '{me}' [200000000001] ejected from zone "
        "'ORIG_m80_1000000000018' [1000000000018] to zone '{z}' [990000000870] due to previous zone being in a destroyed vehicle with detached interior. [Team_ActorFeatures][Actor]")
KILL = ("<{t}.553Z> [Notice] <Actor Death> CActor::Kill: '{me}' [200000000001] in zone '{z}' killed by '{by}' [200000000002] using 'unknown' [Class unknown] "
        "with damage type 'Crash' from direction x: 0.000000, y: 0.000000, z: 0.000000 [Team_ActorTech][Actor]")
BODY = ("<{t}.664Z> [Notice] <Adding non kept item [CSCActorCorpseUtils::PopulateItemPortForItemRecoveryEntitlement]> Item '{c}_{i} - Class({c}) - "
        "Context(Streamable Runtime-spawned) - Socpak()', Recorded data is: Port Name 'x', Class GUID: 'dbaa8a7d-755f-4104-8b24-7b58fd1e76f6', KeptId: '{i}' [Team_CoreGameplayFeatures][Unknown]")
SPOT = ("<{t}.871Z> [Notice] <Update Inventory Location> Player [TestPilot] is changing location. Landing [0] -> [0]. Location [0] -> [{n}]. Pending [0] [Team_CoreGameplayFeatures][Inventory]")
INV = "<{t}.527Z> [Notice] <RequestLocationInventory> Player[TestPilot] requested inventory for Location[{c}] [Team_CoreGameplayFeatures][Inventory]"
WORN = ("<{t}.706Z> [Notice] <AttachmentReceived> Player[TestPilot] Attachment[{c}_{i}, {c}, {i}] Status[persistent] Port[Armor_Torso] Elapsed[34.956966] [Team_CoreGameplayFeatures][Inventory]")
RULES = '<{t}.408Z> [Notice] <Channel Created> map="megamap" gamerules="{r}" hostType="Replicant" remoteAddr=<local>:12300 [Team_Network][Network][Gateway]'
TORSO, TORSO_ID = "slaver_armor_core_01_01_01", "300000000001"


def at(m, s=0):
    return f"2026-12-27T13:{m:02d}:{s:02d}"


def body(m, s=0, items=((TORSO, TORSO_ID), ("body_01_noMagicPocket", "300000000002"))):
    return [BODY.format(t=at(m, s), c=c, i=i) for c, i in items]


def read(*lines, own=(TORSO_ID, "300000000002")):
    log = sc_deaths.DeathLog()
    for ln in lines:
        log.feed(ln, ln[1:20], sc_stats.stamp_secs)
    return log.result(at(0), ME, set(own), sc_stats.CORPSE_BODY_RE, sc_stats.stamp_secs)


class Log(unittest.TestCase):
    def test_a_ship_that_blows_up(self):
        got = read(DEAD.format(t=at(5), me=ME, z="cluster_ht_a_extraction_l_004_hq_high (Free Crest)"))
        self.assertEqual(got, [{"sec": 300, "ship": "ORIG_m80", "zone": "cluster_ht_a_extraction_l_004_hq_high (Free Crest)"}])

    def test_on_foot_the_body_is_the_only_trace(self):
        got = read(SPOT.format(t=at(2), n="2627827560"), INV.format(t=at(3), c="Stanton4_NewBabbage"), *body(9, 30))
        self.assertEqual(got, [{"sec": 570, "num": "2627827560", "inv": "Stanton4_NewBabbage", "ago": 390, "gear": 1}])

    def test_the_lines_of_one_death_are_one(self):
        got = read(DEAD.format(t=at(5), me=ME, z="pyro3"), KILL.format(t=at(5), me=ME, z="ORIG_m80_1000000000018", by=ME), *body(5, 31))
        self.assertEqual(got, [{"sec": 300, "ship": "ORIG_m80", "zone": "pyro3", "by": "you", "why": "Crash", "gear": 1}])

    def test_two_deaths_in_a_row_stay_two(self):
        self.assertEqual(len(read(*body(5), *body(6, 10, [(TORSO, "300000000009")]), own={TORSO_ID, "300000000002", "300000000009"})), 2)

    def test_others_and_arena_commander_are_left_out(self):
        self.assertEqual(read(DEAD.format(t=at(5), me="SomeoneElse", z="pyro3")), [])
        self.assertEqual(read(*body(5), own=()), [])
        self.assertEqual(read(RULES.format(t=at(1), r="EA_SquadronBattle"), *body(5)), [])
        self.assertEqual(len(read(RULES.format(t=at(1), r="EA_SquadronBattle"), RULES.format(t=at(4), r="SC_Default"), *body(5))), 1)

    def test_scan_log_keeps_them_with_the_session(self):
        lines = [f"<{at(0)}.000Z> Log started", f"<{at(0, 1)}.744Z> [Notice] <AccountLoginCharacterStatus_Character> Character: createdAt 1 - updatedAt 1 - geid {ME_ID} - accountId 1 "
                 f"- name {ME} - state STATE_CURRENT [Team_GameServices][Login]", f"<{at(0, 2)}.000Z> [Notice] <Legacy login response> [CIG-net] User Login Success - Handle[{ME}] - Time[1]",
                 WORN.format(t=at(1), c=TORSO, i=TORSO_ID), DEAD.format(t=at(5), me=ME, z="sector_ht_a_grass_001 (Eastern Expanse)"), f"<{at(20)}.000Z> end"]
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "Game.log")
            with open(p, "w", encoding="utf-8") as fh:
                fh.write("\n".join(lines) + "\n")
            s = sc_stats.scan_log(p)
        self.assertEqual(s["died"], [{"sec": 300, "ship": "ORIG_m80", "zone": "sector_ht_a_grass_001 (Eastern Expanse)"}])
        self.assertEqual(s["_pv"], sc_stats.PARSER_VERSION)
        self.assertEqual(json.loads(json.dumps(s["died"])), s["died"])

    def test_the_running_log_has_them_at_once(self):
        st = sc_livelog.LogState()
        for ln in [WORN.format(t=at(1), c=TORSO, i=TORSO_ID)] + body(5, items=((TORSO, TORSO_ID),)):
            st.feed(ln)
        got = st.died(sc_stats.CORPSE_BODY_RE)
        self.assertEqual([(d["sec"], d["gear"]) for d in got], [(datetime.fromisoformat(at(5) + "+00:00").timestamp(), 1)])


class Places(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.book = sc_myspots.Book(sc_myspots.Store(lambda: None))
        cls.book.build(sc_stats, "me", [])
        cls.where = cls.book.accts["me"]["where"]

    def of(self, **d):
        return self.where.of(d)

    def test_a_region_is_a_circle(self):
        p = self.of(zone="cluster_ht_a_extraction_l_004_hq_high (Free Crest)")
        self.assertEqual((p["level"], p["name"], p["body"]), ("region", "Free Crest", "Nyx I"))
        self.assertGreater(p["r"], 1)
        pts = [q["xyz"] for q in self.book.accts["me"]["cat"].rows if "Free Crest" in (q["area"], q["region"])]
        self.assertTrue(all(sum((a - b) ** 2 for a, b in zip(p["xyz"], q)) ** .5 <= p["r"] * 1000 for q in pts))

    def test_a_body_has_no_spot(self):
        p = self.of(zone="pyro3")
        self.assertEqual((p["level"], p["body"]), ("body", "Bloom"))
        self.assertNotIn("xyz", p)

    def test_the_last_inventory_is_only_the_last_known(self):
        p = self.of(inv="Stanton4_NewBabbage", ago=600)
        self.assertEqual((p["level"], p["name"]), ("last", "New Babbage"))
        self.assertNotIn("xyz", p)

    def test_nothing_known(self):
        self.assertEqual(self.of(), {"level": "none", "name": "", "sys": None, "body": None})

    def test_only_a_known_spot_is_for_kestrel(self):
        s = lambda zone, sec: {"start": datetime(2026, 12, 20, 12), "patch": "5.0", "died": [dict({"sec": sec}, **zone)]}
        self.book.build(sc_stats, "me", [s({"zone": "pyro3"}, 10), s({"inv": "Stanton4_NewBabbage", "ago": 5}, 20), s({}, 30),
                                         s({"zone": "x (Free Crest)"}, 40), s({"zone": "x (Free Crest)"}, 5000)])
        self.assertEqual([r[2] for r in self.book.page("me")["deaths"]], ["region", "region", "none", "last", "body"])
        got = self.book.spots("me")
        self.assertEqual([(q["name"], q["n"], q.get("last")) for q in got], [("Free Crest", 2, 1)])


class Exact(unittest.TestCase):
    def test_goes_to_the_death_of_the_log(self):
        s = {"id": "d1", "t": 1000.0, "sys": "nyx", "body": "Nyx I", "xyz": [1.0, 2.0, 3.0], "err": .05}
        rows = [(900.0, {"gear": 1}, {"level": "none", "name": ""}), (1031.0, {"gear": 5}, {"level": "region", "name": "Free Crest", "r": 14})]
        got = sc_myspots.with_exact(rows, [s])
        self.assertEqual([(t, p["level"]) for t, _d, p in got], [(900.0, "none"), (1031.0, "exact")])
        self.assertEqual((got[1][2]["r"], got[1][2]["near"]), (0, "Free Crest"))

    def test_one_the_log_has_no_line_for_stays(self):
        s = {"id": "d1", "t": 1000.0, "sys": "nyx", "body": None, "xyz": [1.0, 2.0, 3.0], "err": .05}
        self.assertEqual([(t, p["level"]) for t, _d, p in sc_myspots.with_exact([(2000.0, {}, {"level": "none", "name": ""})], [s])], [(1000.0, "exact"), (2000.0, "none")])


SHARD = "pub_euw1b_10000000_100"
R = sc_where.BODIES["Nyx I"]["r"]


class Game:
    """A game that is played second by second, with a Keeper looking at it."""

    def __init__(self, path):
        self.t, self.hp, self.gone, self.ev, self.pos, self.ship, self.speed, self.read = 1000.0, 100, False, [], (0.0, 0.0), None, 0, True
        self.head = self.loco = None
        self.log = {"me": ME, "server": {"shard": SHARD}, "joining": None, "kills": [], "deaths": []}
        self.reader = types.SimpleNamespace(ground=None, pos=None)
        self.store = sc_myspots.Store(lambda: path)
        self.keeper = sc_myspots.Keeper(self.store, self.live, lambda: self.log, lambda: self.reader, lambda h: "me", name=lambda b, x: "Ratbag's Mine", now=lambda: self.t)

    def live(self):
        vit = {} if self.gone else {"health": {"max": 100, **({"current": self.hp} if self.hp else {})}}
        snap = {"actor": {"vitals": vit, "state": {"crew_role": "PILOT" if self.ship else "CREW", "locomotion": self.loco}}}
        if self.ship:
            snap["vehicle"] = {"state": {"class_name": self.ship, "flight": {"instruments": {"speed": self.speed, "heading": self.head}}}}
        return {"state": "live", "snapshot": snap, "events": self.ev[-50:]}

    def run(self, secs=1, src="screen", err=.05):
        for _ in range(secs):
            self.t += 1
            if self.read:
                self.reader.ground = {"x": self.pos[0], "y": self.pos[1], "z": R, "t": self.t, "id": SHARD, "body": "Nyx I", "err": err, "src": src}
            self.keeper.tick()
        return self

    def event(self, kind):
        self.ev.append({"t": self.t + .5, "type": kind})
        return self

    @property
    def exact(self):
        return [[round(v / 1000, 3) for v in s["xyz"][:2]] for s in self.store.acct("me")["exact"]]


class Keeping(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.path = os.path.join(d.name, sc_myspots.FILE)
        self.g = Game(self.path)

    def bed(self, g):
        """Back at a bed 100 km away."""
        g.gone, g.pos = False, (100.0, 0.0)
        g.hp = 100
        return g.run(20)

    def test_death_takes_the_spot_before_it_never_the_bed(self):
        g = self.g.run(10)
        g.event("ACTOR_DOWNED").event("ACTOR_DEAD").hp = 0
        g.run(18)
        g.gone = True
        g.run(2)
        self.bed(g)
        self.assertEqual(g.exact, [[0, 0]])

    def test_without_the_dead_event_the_body_that_goes_says_it(self):
        g = self.g.run(10)
        g.event("ACTOR_DOWNED").hp = 0
        g.run(18)
        self.assertEqual(g.exact, [])               # down is not dead
        g.gone = True
        g.run(2)
        self.bed(g)
        self.assertEqual(g.exact, [[0, 0]])

    def test_a_gap_too_short_to_see(self):
        g = self.g.run(10)
        g.event("ACTOR_DOWNED").hp = 0
        g.run(206)
        self.bed(g)
        self.assertEqual(g.exact, [[0, 0]])
        self.assertGreater(g.store.acct("me")["exact"][0]["t"], 1200)       # you died then, not when you went down

    def test_picked_up_is_no_death(self):
        g = self.g.run(10)
        g.event("ACTOR_DOWNED").hp = 0
        g.run(44)
        g.hp = 12
        g.run(120)
        self.assertEqual(g.exact, [])
        g.pos = (.05, 0)
        g.event("ACTOR_DEAD").hp = 0                # and later you do die
        g.run(5)
        self.assertEqual(len(g.exact), 1)

    def test_a_body_that_goes_at_once_waits_for_the_log(self):
        g = self.g.run(10)
        g.gone = True
        g.run(2)
        self.bed(g)
        self.assertEqual(g.exact, [])
        g.log["deaths"].append({"t": 1041.0})
        g.run(1)
        self.assertEqual(g.exact, [[0, 0]])

    def test_a_loading_screen_is_no_death(self):
        g = self.g.run(10)
        g.gone = True
        g.run(5)
        self.bed(g)
        self.assertEqual(self.bed(g).exact, [])

    def test_a_second_death_counts_too(self):
        g = self.g.run(10)
        for x in (0.0, 100.0):
            g.event("ACTOR_DEAD").hp = 0
            g.run(10)
            g.gone = True
            g.run(3)
            self.bed(g)
        self.assertEqual(g.exact, [[0, 0], [100, 0]])

    def test_dying_right_after_the_bed_has_no_spot_from_before(self):
        g = self.g.run(10)
        g.event("ACTOR_DEAD").hp = 0
        g.run(5)
        g.gone = True
        g.run(2)
        g.gone, g.hp, g.read = False, 100, False
        g.run(3)
        g.event("ACTOR_DEAD").hp = 0
        g.run(3)
        self.assertEqual(g.exact, [[0, 0]])

    def test_an_old_or_single_reading_is_not_exact(self):
        g = self.g.run(1)
        g.read = False
        g.run(3).event("ACTOR_DEAD").hp = 0
        g.run(2)
        self.assertEqual(g.exact, [])
        g = Game(self.path)
        g.run(10).read = False
        g.run(sc_myspots.FRESH_S + 3).event("ACTOR_DEAD").hp = 0
        g.run(2)
        self.assertEqual(g.exact, [])

    def test_a_fast_ship_is_not_exact(self):
        g = self.g
        g.ship, g.speed = "ORIG_m80", 900
        for i in range(10):
            g.pos = (i * .9, 0)
            g.run(1)
        g.read = False
        g.run(4).event("ACTOR_DEAD").hp = 0
        g.run(2)
        self.assertEqual(g.exact, [])

    def test_the_ship_you_left(self):
        g = self.g
        g.ship = "RSI_Zeus_ES"
        g.run(10).event("ACTOR_LEAVE_SEAT").ship = None
        g.run(2)
        self.assertEqual(g.store.acct("me")["ship"]["cls"], "RSI_Zeus_ES")
        g.ship = "RSI_Zeus_ES"
        g.run(1)
        self.assertIsNone(g.store.acct("me").get("ship"))

    def test_the_ship_you_left_without_a_word(self):
        """No ACTOR_LEAVE_SEAT, only ON_FOOT and no ship any more."""
        g = self.g
        g.ship = "ANVL_Hornet_F7CM_Mk2"
        g.run(10).ship = None
        g.run(1)
        self.assertIsNone(self.ship())              # a loading screen or a gap in the stream says nothing
        g.loco = "ON_FOOT"
        g.run(1)
        spot = self.ship()
        self.assertEqual(spot["cls"], "ANVL_Hornet_F7CM_Mk2")
        g.pos = (.2, 0)
        g.event("ACTOR_LEAVE_SEAT").run(5)          # the event comes late after all
        self.assertEqual(self.ship()["xyz"], spot["xyz"])

    def park(self, head=123.44):
        g = self.g
        g.ship, g.head = "RSI_Zeus_ES", head
        g.log["server"]["t"] = 900.0
        g.run(10).event("ACTOR_LEAVE_SEAT").ship = None
        g.run(2)
        return g

    def ship(self):
        return self.g.store.acct("me").get("ship")

    def test_the_ship_keeps_its_direction(self):
        s = self.park() and self.ship()
        self.assertEqual((s["head"], s["shard"]), (123.4, SHARD))
        got = [q for q in sc_myspots.Book(self.g.store).spots("me") if q["k"] == "h"][0]
        self.assertEqual((got["cls"], got["head"]), ("RSI_Zeus_ES", s["head"]))

    def test_without_a_direction_none_is_made_up(self):
        self.park(head=None)
        self.assertIsNone(self.ship()["head"])

    def test_a_crash_and_back_keeps_the_ship(self):
        g = self.park()
        g.run(5)
        g.t += 240
        g.log["server"] = {"shard": SHARD, "t": g.t}
        g.run(3)
        self.assertIsNotNone(self.ship())

    def test_a_new_login_takes_it_away(self):
        for shard, away in ((SHARD, 3600), ("pub_use1b_10000000_020", 60)):
            g = self.park()
            self.assertIsNotNone(self.ship())
            g.t += away
            g.log["server"] = {"shard": shard, "t": g.t}
            g.run(1)
            self.assertIsNone(self.ship(), (shard, away))
            g.log["server"] = {"shard": SHARD, "t": 900.0}

    def test_a_long_walk_or_csr_closed_is_no_login(self):
        g = self.park()
        g.run(200)
        self.assertGreater(self.ship()["seen"], g.t - 70)
        g.t += 7200                 # CSR was closed, the game went on
        g.run(2)
        self.assertIsNotNone(self.ship())

    def test_one_from_an_older_csr(self):
        """no server and no time with it: the time you left it counts"""
        g = self.park()
        g.store.change("me", lambda a: [a["ship"].pop(k) for k in ("shard", "seen", "head")])
        g.run(1)
        self.assertEqual(self.ship()["shard"], SHARD)
        g.store.change("me", lambda a: [a["ship"].pop(k) for k in ("shard", "seen")])
        g.t += 9000
        g.log["server"]["t"] = g.t
        g.run(1)
        self.assertIsNone(self.ship())

    def test_remove_on_kestrel(self):
        g = self.park()
        book, sid = sc_myspots.Book(g.store), self.ship()["id"]
        self.assertEqual(book.forget_ship("me", "h0"), {"ok": False, "status": "GONE"})
        self.assertIsNotNone(self.ship())
        book.route = {"rev": "1", "id": sid, "t": 1}
        self.assertTrue(book.forget_ship("me", sid)["ok"])
        self.assertIsNone(self.ship())
        self.assertIsNone(book.route)

    def removed(self):
        """a ship taken away by REMOVE, what it was, and the UNDO of the reply"""
        g = self.park()
        g.store.change("me", lambda a: a["ship"].update(xyz=[1.5, -2.5, 3.5]))
        book, was = sc_myspots.Book(g.store), json.loads(json.dumps(self.ship()))
        return book, was, book.forget_ship("me", was["id"])["undo"]

    def test_undo_brings_the_same_ship_back(self):
        book, was, undo = self.removed()
        self.assertTrue(4 < undo["s"] <= 5)
        rev = book.for_kestrel("me", [])["rev"]
        self.assertEqual(book.ship_back("me", undo["n"])["ok"], True)
        self.assertEqual(self.ship(), was)
        out = book.for_kestrel("me", [], rev)
        self.assertNotIn("undo", out)
        self.assertEqual([q["id"] for q in out["list"] if q["k"] == "h"], [was["id"]])
        self.assertEqual(sc_myspots.Store(self.g.store.path).acct("me")["ship"], was)       # in the file too

    def test_undo_from_another_tablet(self):
        """it gets the removal with its next look, also with an unchanged list. Only one of the two can press"""
        book, was, undo = self.removed()
        rev = book.for_kestrel("me", [])["rev"]
        other = book.for_kestrel("me", [], rev)["undo"]
        self.assertEqual((other["n"], other["name"]), (undo["n"], undo["name"]))
        self.assertNotIn("undo", book.for_kestrel("someone", []))
        self.assertEqual(book.ship_back("someone", undo["n"])["status"], "GONE")
        self.assertTrue(book.ship_back("me", other["n"])["ok"])
        self.assertEqual(book.ship_back("me", undo["n"]), {"ok": False, "status": "GONE"})
        self.assertEqual(self.ship(), was)

    def test_undo_leaves_a_newer_ship_alone(self):
        book, was, undo = self.removed()
        g = self.g
        g.ship = "DRAK_Cutlass_Black"
        g.run(10).event("ACTOR_LEAVE_SEAT").ship = None
        g.run(2)
        new = self.ship()
        self.assertEqual(new["cls"], "DRAK_Cutlass_Black")
        self.assertNotIn("undo", book.for_kestrel("me", []))
        self.assertEqual(book.ship_back("me", undo["n"]), {"ok": False, "status": "NEWER"})
        self.assertEqual(self.ship(), new)
        # and that one removed: its own UNDO, the old one is over
        last = book.forget_ship("me", new["id"])["undo"]
        self.assertEqual(book.ship_back("me", undo["n"])["status"], "GONE")
        self.assertTrue(book.ship_back("me", last["n"])["ok"])
        self.assertEqual(self.ship(), new)

    def test_undo_ends_after_five_seconds(self):
        book, was, undo = self.removed()
        book.removed["until"] -= 5.5
        self.assertNotIn("undo", book.for_kestrel("me", []))
        self.assertTrue(book.ship_back("me", undo["n"])["ok"])          # pressed at the last moment, slow to arrive
        undo = book.forget_ship("me", was["id"])["undo"]
        book.removed["until"] -= 20
        self.assertEqual(book.ship_back("me", undo["n"])["status"], "GONE")
        self.assertIsNone(self.ship())

    def test_a_ship_in_flight_or_destroyed_is_not_left(self):
        g = self.g
        g.ship, g.speed = "RSI_Zeus_ES", 60
        g.run(10).event("ACTOR_LEAVE_SEAT").ship = None
        g.run(2)
        self.assertIsNone(g.store.acct("me").get("ship"))
        g.ship, g.speed = "RSI_Zeus_ES", 0
        g.run(10).event("ACTOR_LEAVE_SEAT").ship = None
        g.run(2)
        g.log["kills"].append({"mine": True, "cls": "RSI_Zeus_ES", "t": g.t})
        g.run(1)
        self.assertIsNone(g.store.acct("me").get("ship"))

    def test_save_spot(self):
        g = self.g.run(10)
        self.assertEqual(g.keeper.press(), {"ok": True, "status": "SAVED"})
        g.run(1)
        self.assertEqual(g.keeper.press()["status"], "SAVED")
        self.assertEqual([s["name"] for s in g.store.acct("me")["saved"]], ["Ratbag's Mine", "Ratbag's Mine 2"])
        self.assertTrue(g.keeper.status()["saved"])

    def test_save_spot_waits_for_showlocation(self):
        g = self.g
        g.read = False
        g.run(3)
        self.assertEqual(g.keeper.press()["status"], "WAIT")
        self.assertTrue(g.keeper.waiting())
        g.run(5)
        g.read = True
        g.run(1, src="showlocation", err=.012)
        self.assertFalse(g.keeper.waiting())
        self.assertEqual(len(g.store.acct("me")["saved"]), 1)
        g.read = False
        g.run(20)
        g.keeper.press()
        self.assertEqual(g.keeper.press()["status"], "OFF")
        g.keeper.press()
        g.run(sc_myspots.WAIT_S + 2)
        self.assertFalse(g.keeper.waiting())

    def test_the_clipboard_is_read_only_while_it_waits(self):
        g, n, heard, text = self.g, [1], [], ["my secret"]
        g.read = False
        g.run(3)
        look = mock.Mock(side_effect=lambda: text[0])
        clip = sc_where.Clip(g.keeper.waiting, lambda pos, t: heard.append(pos), number=lambda: n[0], text=look, front=lambda: True, now=lambda: g.t)

        def copy(what):
            clip.step()
            n[0], text[0] = n[0] + 1, what
            clip.step()
        copy("my secret")
        self.assertEqual((look.call_count, heard), (0, []))
        g.keeper.press()
        copy("my secret")
        self.assertEqual((look.call_count, heard), (1, []))
        copy("Coordinates: x:12850457093.0 y:0.0 z:0.0")
        self.assertEqual(len(heard), 1)
        g.run(sc_myspots.WAIT_S + 2)
        copy("Coordinates: x:12850457093.0 y:0.0 z:0.0")
        self.assertEqual((look.call_count, len(heard)), (2, 1))

    def test_save_spot_refuses(self):
        self.g.log["server"] = {}
        self.assertEqual(self.g.keeper.press()["status"], "NO_SERVER")
        self.g.log["server"] = {"shard": SHARD}
        self.g.run(5).event("ACTOR_DEAD").hp = 0
        self.g.run(2)
        self.assertEqual(self.g.keeper.press(), {"ok": False, "status": "DEAD"})


class Stored(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dir = d.name
        self.store = sc_myspots.Store(lambda: os.path.join(self.dir, sc_myspots.FILE))
        self.book = sc_myspots.Book(self.store)
        self.spot = {"id": "s1", "t": 5.0, "sys": "nyx", "body": "Nyx I", "xyz": [1.0, 2.0, 3.0], "err": .012, "name": "Good Cave"}
        self.store.change("me", lambda a: a["saved"].append(self.spot))

    def test_junk_and_merge(self):
        bad = [dict(self.spot, xyz=[1, 2]), dict(self.spot, sys="moon"), dict(self.spot, name=5), dict(self.spot, id=None), "x", dict(self.spot, xyz=[1, 2, float("nan")])]
        self.assertEqual(sc_myspots.clean({"acct": {"me": {"saved": bad, "ship": dict(self.spot)}, "b": 4}}), {"v": 1, "acct": {"me": {"saved": [], "exact": []}}})
        self.assertTrue(self.store.take({"acct": {"me": {"saved": [self.spot, dict(self.spot, id="s2", t=1.0, name="B")]}}}))
        self.assertEqual([s["id"] for s in self.store.acct("me")["saved"]], ["s2", "s1"])

    def test_a_damaged_file_is_kept(self):
        p = os.path.join(self.dir, sc_myspots.FILE)
        with open(p, "w", encoding="utf-8") as fh:
            fh.write("{oops")
        st = sc_myspots.Store(lambda: p)
        self.assertEqual(st.acct("me")["saved"], [])
        self.assertTrue(os.path.isfile(p + ".bad"))

    def test_rename_remove_route(self):
        act = lambda **b: self.book.act("me", b)
        self.assertTrue(act(do="rename", id="s1", name="  Better   Cave ")["ok"])
        self.assertEqual(self.store.acct("me")["saved"][0]["name"], "Better Cave")
        self.assertFalse(act(do="rename", id="s1", name=" ")["ok"])
        self.assertTrue(act(do="route", id="s1")["ok"])
        self.assertEqual(self.book.for_kestrel("me", [])["route"]["id"], "s1")
        self.assertFalse(act(do="route", id="nope")["ok"])
        self.assertTrue(act(do="remove", id="s1")["ok"])
        self.assertFalse(act(do="remove", id="s1")["ok"])
        self.assertFalse(act(do="explode", id="s1")["ok"])

    def test_the_list_is_sent_once(self):
        a = self.book.for_kestrel("me", [])
        self.assertEqual([q["name"] for q in a["list"]], ["Good Cave"])
        self.assertNotIn("list", self.book.for_kestrel("me", [], a["rev"]))

    def test_goes_with_the_backup(self):
        with mock.patch.object(sc_stats, "_SPOT_STORE", self.store), mock.patch.object(sc_stats, "_APP_DIR", self.dir, create=True):
            obj = sc_stats._archive_object(os.path.join(self.dir, "none.json"))
        self.assertEqual(obj["spots"]["acct"]["me"]["saved"][0]["name"], "Good Cave")
        import sc_update
        self.assertIn(sc_myspots.FILE, sc_update.BACKUP_FILES)


class Page(unittest.TestCase):
    def test_wired(self):
        import sc_slate
        html = sc_slate.slate_html()
        self.assertIn("var SPOTS=", html)
        with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "csr.spec"), encoding="utf-8") as fh:
            spec = fh.read()
        for m in ("sc_deaths", "sc_myspots", "sc_csr_spots"):
            self.assertIn(f'"{m}"', spec)

    def test_only_what_the_page_may_do_over_the_network(self):
        with open(sc_stats.__file__, encoding="utf-8") as fh:
            src = fh.read()
        phone = src[src.index("class _PhoneHandler"):src.index("def start_phone_server")]
        self.assertIn("/api/telemetry/spots", phone)
        self.assertNotIn('"/api/spots"', phone)


if __name__ == "__main__":
    unittest.main()
