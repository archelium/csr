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
            for new in (sq.pack(7, me), sq.pack(8, {"name": "A", "shard": "x", "place": ["stanton"], "space": ["stanton", 12.5, 1.25, 0.5], "age": 3}),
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


if __name__ == "__main__":
    unittest.main()
