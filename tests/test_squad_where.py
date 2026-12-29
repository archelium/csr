"""Where a member is, by name: only places of the star map get into a message or out of one."""
import json
import os
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import sc_squad as sq  # noqa: E402
import sc_squad_live  # noqa: E402
import sc_squad_where as w  # noqa: E402


def snap(*rows):
    return {"actor": {"state": {"location": {"hierarchy": [{"id": i, "display_name": n} for i, n in rows]}}}}


STANTON = [("StantonSolarSystem", "Stanton System"), ("StantonStar", "Stanton")]


class PlaceTests(unittest.TestCase):
    def test_as_the_game_sends_it(self):
        self.assertEqual(w.place_of(snap(*STANTON, ("Stanton4", "microTech"), ("Stanton4_NewBabbage", "New Babbage"))), ["stanton", "microTech", "New Babbage"])
        self.assertEqual(w.place_of(snap(("NyxSolarSystem", "Nyx System"), ("NyxStar", "Nyx"), ("Nyx_Levski", "Levski"))), ["nyx", "Levski"])
        self.assertEqual(w.place_of(snap(*STANTON)), ["stanton"])                        # in space
        self.assertEqual(w.place_of(snap(("NyxSolarSystem", "Nyx System"), ("NyxStar", "Nyx"), ("X", "People's Service Station Delta"))), ["nyx", "People's Service Station Delta"])

    def test_nothing_but_places(self):
        """a hangar, a ship or a player's name under a place isn't sent, the place above it is"""
        for name in ("Pilot_X's Hangar", "Pilot_X", "Drake Cutlass Black", "", None, 5, "<b>x</b>"):
            self.assertEqual(w.place_of(snap(*STANTON, ("Stanton4", "microTech"), ("x", name))), ["stanton", "microTech"], name)
        for bad in (None, {}, snap(), snap(("Elsewhere", "Terra System")), {"actor": {"state": {"location": {"hierarchy": "x"}}}}, {"actor": {"state": {"location": {"hierarchy": [None]}}}}):
            self.assertIsNone(w.place_of(bad))

    def test_taking_in(self):
        self.assertEqual(w.read_place(["stanton", "microTech", "New Babbage"]), ["stanton", "microTech", "New Babbage"])
        for bad in (None, "stanton", [], ["terra"], ["stanton", "Pilot_X"], ["nyx", "microTech"], ["stanton", "microTech", "New Babbage", "x"], [["stanton"]], ["stanton", ["microTech"]], ["stanton", None]):
            self.assertIsNone(w.read_place(bad), bad)

    def test_it_goes_out_with_both_choices(self):
        s = snap(*STANTON, ("Stanton4", "microTech"))
        for full in (True, False):
            me = sc_squad_live.about_me(s, {"me": "A", "server": {"shard": "x"}}, None, None, "up", full, 100)
            m = sq.unpack(sq.pack(1, me))
            self.assertEqual((m["place"], m["body"], bool(m["status"])), (["stanton", "microTech"], None, full))
        self.assertNotIn("microTech", sq.pack(2, me, bye=True).decode())


class SizeTests(unittest.TestCase):
    LONG = {"name": "W" * 40, "body": "microTech", "x": -1234.5678, "y": -1234.5678, "z": -1234.5678, "age": 599.9, "look": 359, "shard": "s" * 60, "full": True, "st": "down", "hp": 100,
            "o2": 100, "hr": 199, "injuries": dict.fromkeys(sq.PARTS, "sev"), "hand": "g" * 40, "primary": "g" * 40, "secondary": "g" * 40, "sidearm": "g" * 40, "mags": [99, 99], "med": 99, "oxy": 99,
            "throw": 99, "seat": "seat", "ship": "s" * 40, "role": "passenger", "place": ["stanton", "ArcCorp Mining Area 141", "People's Service Station Delta"]}
    MARKS = {"kb": "microTech", "k": [[999999, "g", -29999999, -29999999, -29999999, 7199, "abcdef", 1, "n" * 20]] * 5, "r": [["abcdef:999999", "y"]] * 8}

    def test_the_largest_message_has_the_size_of_every_other(self):
        """The relay sees one size, and the same as from beta.44: it can't tell that a place is in it"""
        raw = sq.pack(2 ** 40, self.LONG, marks=self.MARKS)
        self.assertEqual((len(raw), len(sq.pack(1, {"name": "A"}))), (sq.PAD, sq.PAD))
        m = sq.unpack(raw)
        self.assertEqual((m["at"], len(m["marks"]), len(m["answers"])), ((-1234.5678,) * 3, 5, 1))      # the position and the markers are never what goes
        far = sq.unpack(sq.pack(2 ** 40, {**{k: v for k, v in self.LONG.items() if k not in ("body", "x", "y", "z", "age")},
                                          "space": {"sys": "stanton", "x": -123.12345678, "y": -123.12345678, "z": -123.12345678, "age": 599.9}}, marks=self.MARKS))
        self.assertEqual((far["space"]["at"], len(far["marks"])), ((-123.12345678,) * 3, 5))


# the code of beta.44, as it is in the repository's history
OLD = "v2.0.0-beta.44"


def old_code(tmp):
    for f in ("sc_squad.py", "sc_squad_marks.py", "sc_poi_data.py"):
        r = subprocess.run(["git", "-C", ROOT, "show", f"{OLD}:{f}"], capture_output=True)
        if r.returncode:
            return False
        with open(os.path.join(tmp, f), "wb") as fh:
            fh.write(r.stdout)
    return True


class Beta44Tests(unittest.TestCase):
    """beta.44 and this one in one squad"""

    def test_both_ways(self):
        with tempfile.TemporaryDirectory() as tmp:
            if not old_code(tmp):
                self.skipTest(OLD + " isn't in this copy of the repository")
            me = {k: v for k, v in SizeTests.LONG.items()}
            for new in (sq.pack(7, me), sq.pack(8, {"name": "A", "shard": "x", "place": ["stanton"], "space": {"sys": "stanton", "x": 12.5, "y": 1.25, "z": 0.5, "age": 3}}),
                        sq.pack(9, {"name": "A", "shard": "x", "place": ["stanton", "microTech", "New Babbage"]})):
                code = "import sys,json;sys.path.insert(0,sys.argv[1]);import sc_squad as s;m=s.unpack(sys.stdin.buffer.read());print(json.dumps([m['name'],m['body'],m['at'],bool(m['status']),m['shard']]))"
                r = subprocess.run([sys.executable, "-c", code, tmp], input=new, capture_output=True, timeout=30)
                self.assertEqual(r.returncode, 0, r.stderr[-500:])
                here = sq.unpack(new)
                self.assertEqual(json.loads(r.stdout), json.loads(json.dumps([here["name"], here["body"], here["at"], bool(here["status"]), here["shard"]])))
            code = "import sys,json;sys.path.insert(0,sys.argv[1]);import sc_squad as s;sys.stdout.buffer.write(s.pack(5,json.loads(sys.argv[2])))"
            r = subprocess.run([sys.executable, "-c", code, tmp, json.dumps({k: v for k, v in me.items() if k != "place"})], capture_output=True, timeout=30)
            m = sq.unpack(r.stdout)
            self.assertEqual((m["name"], m["body"], m["place"], m["status"]["hp"]), ("W" * 40, "microTech", None, 100))


class PartnerTests(unittest.TestCase):
    """tools/squad_partner.py goes far away too"""

    def test_another_body_a_station_and_space(self):
        sys.path.insert(0, os.path.join(ROOT, "tools"))
        import squad_partner
        t = [0.0]
        p = squad_partner.Partner("http://127.0.0.1:9#" + "k" * 32, "7K3QF9XW2M", say=lambda text: None, now=lambda: t[0])
        for here in ("microTech", "Nyx I", "Terminus"):
            t[0], p.t0, p.near = 0.0, 0.0, {"n": 1, "body": here, "at": [600.0, 0.0, 0.0], "shard": "a"}
            got = {}
            for at in (256, 286, 316, 350, 356, 390):
                t[0] = float(at)
                p.tick()
                got[at] = sq.unpack(sq.pack(1, {**p.me, **p.away(t[0]), "shard": "a"}))
            self.assertNotIn(got[256]["body"], (here, None))
            self.assertEqual(len(got[286]["place"]), 2)
            self.assertIsNone(got[286]["space"])
            self.assertNotEqual(got[316]["space"]["at"], got[350]["space"]["at"])
            self.assertEqual((got[390]["space"]["at"], got[390]["age"]), (got[356]["space"]["at"], 34))
            t[0] = 401.0
            p.tick()
            self.assertIsNone(p.trip)


class SpaceTests(unittest.TestCase):
    def snap(self, *names):
        return {"actor": {"state": {"location": {"hierarchy": [{"id": n, "display_name": n} for n in names]}}}}

    def test_a_position_of_the_system_you_came_from_stays_here(self):
        s, pos = w.Space(), {"x": 1.0, "y": 2.0, "z": 0.0, "t": 100, "id": "a"}
        self.assertEqual(s.step(self.snap("StantonSolarSystem"), pos, "a", 110)["sys"], "stanton")
        self.assertIsNone(s.step(self.snap("NyxSolarSystem"), pos, "a", 120))
        self.assertEqual(s.step(self.snap("NyxSolarSystem"), dict(pos, t=125), "a", 130)["sys"], "nyx")
        self.assertIsNone(s.step(self.snap("NyxSolarSystem"), dict(pos, t=125), "b", 130))
        self.assertIsNone(s.step(self.snap("NyxSolarSystem"), dict(pos, t=125), "a", 900))
        self.assertIsNone(s.step({}, dict(pos, t=125), "a", 130))

    def test_there_and_back(self):
        space = {"sys": "nyx", "x": -13.123456789, "y": 23.5, "z": 0.01, "age": 4}
        m = sq.unpack(sq.pack(3, {"name": "Vess", "shard": "a", "space": space}))
        self.assertEqual((m["space"]["sys"], m["space"]["at"], m["age"], m["body"]), ("nyx", (-13.12345679, 23.5, 0.01), 4, None))

    def test_the_newer_of_ground_and_space_counts(self):
        me = {"name": "Vess", "shard": "a", "body": "Nyx I", "x": 600.0, "y": 1.0, "z": 1.0, "age": 30, "space": {"sys": "nyx", "x": 1.0, "y": 2.0, "z": 0.0, "age": 2}}
        self.assertEqual((lambda m: (m["body"], m["at"], m["age"]))(sq.unpack(sq.pack(1, me))), (None, None, 2))
        me["age"] = 1
        self.assertEqual((lambda m: (m["body"], m["space"], m["age"]))(sq.unpack(sq.pack(1, me))), ("Nyx I", None, 1))

    def test_nothing_odd_gets_in(self):
        for v in (None, [], ["sol", 1, 2, 3, 1], ["nyx", 1, 2, 3], ["nyx", 1, 2, 300, 1], ["nyx", True, 2, 3, 1], ["nyx", 1, 2, 3, -1], ["nyx", float("nan"), 2, 3, 1], ["nyx", 1, 2, 3, float("inf")], [["nyx"], 1, 2, 3, 1]):
            self.assertIsNone(w.read_space(v), v)

    def test_an_older_ground_goes_when_the_place_says_elsewhere(self):
        g = {"body": "microTech", "t": 100}
        self.assertTrue(w.left(g, ["stanton", "Crusader"], 200))
        self.assertFalse(w.left(g, ["stanton", "Crusader"], 110))
        self.assertFalse(w.left(g, ["stanton", "microTech", "New Babbage"], 200))
        self.assertFalse(w.left(g, ["stanton"], 200))


if __name__ == "__main__":
    unittest.main()
