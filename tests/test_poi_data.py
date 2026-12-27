"""The place catalog made by tools/build_pois.py: complete, plausible positions, the built-in Nyx I markers agree with it."""
import math
import unittest

from sc_poi_data import BODIES, PLACES, SPACE
from sc_slate_marks import MARKS

GROUPS = {"city", "outpost", "facility", "security", "derelict", "wreck", "cave", "outlaw", "other", "space"}
MOONS = {"Hurston": 4, "Crusader": 3, "ArcCorp": 2, "microTech": 3, "Pyro V": 7}


class PoiData(unittest.TestCase):
    def test_every_planet_and_moon(self):
        self.assertEqual(len([b for b in BODIES.values() if b["sys"] == "stanton"]), 16)
        self.assertEqual(len([b for b in BODIES.values() if b["sys"] == "pyro"]), 12)
        self.assertIn("Nyx I", BODIES)
        for p, n in MOONS.items():
            self.assertEqual(sum(b["parent"] == p for b in BODIES.values()), n, p)
        self.assertEqual(set(PLACES), set(BODIES))

    def test_rows(self):
        for where, rs in [*PLACES.items(), *SPACE.items()]:
            for r in rs:
                self.assertEqual(len(r), 11, r)
                self.assertTrue(r[0] and "UNINIT" not in r[0] and not r[0].startswith("@"), r)
                self.assertIn(r[1], GROUPS, r)
                self.assertTrue(all(isinstance(v, int) for v in r[3:6]), r)
                self.assertIn(r[9], (-1, 0, 1), r)
                self.assertFalse(r[9] == 1 and not r[10], r)       # a quantum target has a distance to drop out at

    def test_ground_places_are_on_the_ground(self):
        """a cave, an outpost or a bunker sits within a few km of the body's radius"""
        for body, rs in PLACES.items():
            for r in rs:
                if r[1] in ("cave", "outpost", "security", "derelict"):
                    self.assertLess(abs(math.hypot(*r[3:6]) / 1000 - BODIES[body]["r"]), 8, (body, r))

    def test_known_places(self):
        at = lambda b, n: next(r for r in PLACES[b] if r[0] == n)
        for b, n in (("Hurston", "Lorville"), ("ArcCorp", "Area18"), ("microTech", "New Babbage"), ("Crusader", "Orison"), ("Yela", "Grim HEX"),
                     ("Bloom", "Orbituary"), ("Daymar", "Kudre Ore"), ("Monox", "Jackson's Swap"), ("Ignis", "Ashland")):
            self.assertEqual(at(b, n)[9], 1, n)
        self.assertTrue(any(r[0] == "Levski" for r in SPACE["nyx"]))
        self.assertTrue(any(r[0] == "Checkmate" for r in SPACE["pyro"]))
        # Port Tressler hangs above New Babbage
        a, b = (at("microTech", n)[3:6] for n in ("New Babbage", "Port Tressler"))
        cos = sum(x * y for x, y in zip(a, b)) / math.hypot(*a) / math.hypot(*b)
        self.assertGreater(cos, .99)

    def test_nyx_markers_agree(self):
        have = {r[0]: r for r in PLACES["Nyx I"]}
        for n, x, y, z, _ in MARKS["Nyx I"]:
            if n in have and have[n][8]:
                self.assertLess(math.dist((x, y, z), have[n][3:6]), 10, n)
        self.assertGreater(sum(r[8] for r in PLACES["Nyx I"]), 630)

    def test_no_place_twice(self):
        for b, rs in PLACES.items():
            k = [(r[0], *r[3:6]) for r in rs]
            self.assertEqual(len(k), len(set(k)), b)


if __name__ == "__main__":
    unittest.main()
