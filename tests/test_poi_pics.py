"""Every place's picture: the right source, no icons, nothing that shows another place as its own."""
import re
import unittest

import sc_poi_data as poi
from sc_poi_pics import EXACT, SERIES, TYPES, WIKI, pic


def places():
    for d in (poi.PLACES, poi.SPACE):
        for where, rows in d.items():
            s = (poi.BODIES.get(where) or {"sys": where})["sys"]
            for r in rows:
                yield s, r


class PoiPics(unittest.TestCase):
    def test_own_pictures(self):
        self.assertEqual(pic("stanton", "Kudre Ore", "Mining Outpost")[0], "wiki")
        self.assertGreater(len(WIKI), 320)
        self.assertEqual(len(set(WIKI.values())), len(WIKI))        # a shared picture is a type picture

    def test_no_icons(self):
        for f in [*WIKI.values(), *EXACT.values(), *TYPES.values()]:
            self.assertIsNone(re.search(r"icon|logo|\.svg$|unavailable", f, re.I), f)
            self.assertRegex(f, r"\.(jpg|jpeg|png|webp)$")

    def test_gateways_by_system(self):
        """the same name stands in several systems, each with its own picture"""
        got = {pic(s, r[0], r[2]) for s, r in places() if r[2] == "Gateway"}
        self.assertEqual(len(got), 7)
        self.assertEqual({src for src, _ in got}, {"wiki"})

    def test_a_name_means_one_place(self):
        """WIKI goes by name alone: none of its names may stand in two systems"""
        where = {}
        for s, r in places():
            if r[0] in WIKI:
                where.setdefault(r[0], set()).add(s)
        self.assertEqual({n for n, s in where.items() if len(s) > 1 and not all(x + "|" + n in EXACT for x in s)}, set())

    def test_type_pictures(self):
        self.assertEqual(pic("stanton", "Comm Array ST1-02", "Comm Array"), ("type", TYPES["Comm Array|stanton"]))
        self.assertEqual(pic("pyro", "Cave", "Cave")[0], "type")
        self.assertEqual(pic("nyx", "Moraine Base", "Outlaw Depot"), ("type", "game:PUBackdrop_Nyx_SocialStations"))
        kinds = {r[2] + "|" + s for s, r in places()}
        self.assertEqual(set(TYPES) - kinds, set())
        for start, _ in SERIES:
            self.assertTrue(any(r[0].startswith(start) for _, r in places()), start)

    def test_nothing_is_nothing(self):
        self.assertEqual(pic("nyx", "Meteorite", "Meteorite"), ("", ""))
        self.assertEqual(pic("nyx", "No Such Place", "No Such Type"), ("", ""))

    def test_planets_and_moons(self):
        for b, v in poi.BODIES.items():
            self.assertEqual(pic(v["sys"], b)[0], "wiki", b)


if __name__ == "__main__":
    unittest.main()
