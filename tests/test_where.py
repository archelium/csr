"""Where you are: readings from the screen and /showlocation as a spot on a planet."""
import math
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_poi_data  # noqa: E402
import sc_screen as s  # noqa: E402
import sc_where as W  # noqa: E402

T0 = 1798193005                     # r_displayinfo 4 at New Hamlet, 2026-12-25: star system in Gm, planet in km
NYX = ((6.46897932, -3.7938044115, -0.0007014838), (-702.5615, -147.0842, -701.4838))


def root_of(body, local, angle):
    """The star-system position in Gm of a spot in km on a body turned by `angle` degrees."""
    c, a = sc_poi_data.BODIES[body]["c"], math.radians(angle)
    x, y, z = local
    return (c[0] + (x * math.cos(a) - y * math.sin(a)) / 1e6, c[1] + (x * math.sin(a) + y * math.cos(a)) / 1e6, c[2] + z / 1e6)


class ShowLocationTests(unittest.TestCase):
    def test_the_games_text(self):
        self.assertEqual(W.parse_showlocation("Coordinates: x:-367220625.759175 y:-10500554973.517893 z:-944160.325134"),
                         (-.367220625759175, -10.500554973517893, -.000944160325134))
        for bad in ("", None, "Coordinates: x:1 y:2", "my text Coordinates: x:1 y:2 z:3", "Coordinates: x:1 y:2 z:3 and more", "/showlocation"):
            self.assertIsNone(W.parse_showlocation(bad), bad)


class BodyTests(unittest.TestCase):
    def test_nearest_body(self):
        self.assertEqual(W.body_at(NYX[0]), "Nyx I")
        self.assertEqual(W.body_at(root_of("Daymar", (100, 200, 200), 10)), "Daymar")
        self.assertIsNone(W.body_at((1.0, 1.0, 0.0)))

    def test_only_in_your_system(self):
        self.assertIsNone(W.body_at(NYX[0], "pyro"))
        self.assertEqual(W.body_at(NYX[0], "nyx"), "Nyx I")


class TurnTests(unittest.TestCase):
    def setUp(self):
        fd, self.path = tempfile.mkstemp()
        os.close(fd)
        os.remove(self.path)
        self.addCleanup(lambda: os.path.exists(self.path) and os.remove(self.path))
        self.turns = W.Turns(self.path)

    def test_nyx_is_known(self):
        self.assertLess(math.dist(self.turns.ground("Nyx I", NYX[0], T0), NYX[1]), 1)

    def test_unknown_until_measured(self):
        spot = (100.0, 200.0, 200.0)
        self.assertIsNone(self.turns.ground("Daymar", root_of("Daymar", spot, 40), 1000))
        self.assertTrue(self.turns.measure("Daymar", root_of("Daymar", spot, 40), spot, 1000))
        # an hour later, somewhere else: 2.48 hours a turn
        later, there = 40 + 360 / 2.48, (-250.0, 90.0, -120.0)
        self.assertLess(math.dist(self.turns.ground("Daymar", root_of("Daymar", there, later), 4600), there), .001)

    def test_the_sun_angles_fit_the_measured_ones(self):
        # Hurston and Daymar turn as fast as Nyx I and stand the same way
        sun = lambda n, t: (W.SUN[n] + (t - W.SUN_T) / (W.BODIES[n]["h"] * 3600) * 360) % 360      # noqa: E731
        for n in ("Hurston", "Daymar"):
            self.assertLess(abs((sun(n, T0) - self.turns.angle("Nyx I", T0) + 180) % 360 - 180), .15)
        got = W.sun_turns({"Daymar": (1.0, 2.0)})
        self.assertEqual((got["Daymar"], got["Nyx I"]), ((1.0, 2.0), W.TURN["Nyx I"]))
        self.assertEqual({b["sys"] for n, b in W.BODIES.items() if n in got}, {"stanton", "nyx"})
        self.assertEqual(sum(b["sys"] == "stanton" for b in W.BODIES.values()), sum(W.BODIES[n]["sys"] == "stanton" for n in got))

    def test_a_measured_turn_is_kept(self):
        self.turns.measure("Daymar", root_of("Daymar", (100, 200, 200), 40), (100, 200, 200), 1000)
        self.assertAlmostEqual(W.Turns(self.path).angle("Daymar", 1000), 40, places=3)

    def test_nyx_can_be_corrected(self):
        self.assertTrue(self.turns.measure("Nyx I", *NYX, T0))
        self.assertLess(math.dist(self.turns.ground("Nyx I", NYX[0], T0), NYX[1]), .01)
        self.assertFalse(self.turns.measure("Nyx I", *NYX, T0 + .05))        # nothing new

    def test_lines_that_do_not_belong_together(self):
        self.assertFalse(self.turns.measure("Daymar", root_of("Daymar", (100, 200, 200), 40), (100, 200, 230), 1000))
        self.assertFalse(self.turns.measure("Daymar", root_of("Daymar", (1, 1, 300), 40), (1, 1, 300), 1000))       # over the pole

    def test_a_body_that_stands_still(self):
        self.turns.measure("Fuego", root_of("Fuego", (300, 300, 200), 70), (300, 300, 200), 1000)
        self.assertAlmostEqual(self.turns.angle("Fuego", 99999), 70, places=3)

    def test_broken_file(self):
        with open(self.path, "w") as fh:
            fh.write('{"Daymar": "x", "Nowhere": [1, 2]}')
        self.assertIsNone(W.Turns(self.path).angle("Daymar", 1))


L = lambda *q: [(t, [0, y, 90, 14]) for t, y in q]        # noqa: E731


class ZoneTests(unittest.TestCase):
    """The zone lines of r_displayinfo as Windows reads them."""

    def test_the_camera_line(self):
        for text, cam in (("CamDir: 110 -54 172 FOY: 15 Focal: 3.00", (110, -54, 172)), ("camD1r:   6 -42  134 FOV: 72", (6, -42, 134)),
                          ("CamDir: IIO -54 172 FOV: 15", (110, -54, 172)), ("CamDir: 110 -54 FOV: 15", None), ("Zone: Root Pos: 1.0000km 2.0000km 3.0000km", None)):
            self.assertEqual(s.cam_in(L((text, 5))), cam, text)

    def test_the_look_direction(self):
        # a saved picture over New Hamlet, 2026-12-25 10:03:25 UTC, horizon level
        g, a = (-702.5616, -147.0847, -701.4838), W.Turns().angle("Nyx I", 1798193005)
        self.assertEqual(W.look("Nyx I", g, (-165, -28, 62), a), (221.6, 22.4))
        self.assertEqual(W.look("Nyx I", g, (-165, 28, 62), a), (221.6, 22.4))              # the screen lost a minus
        self.assertIsNone(W.look("Nyx I", g, (165, 28, 62), a))                             # two lost: no guess
        self.assertIsNone(W.look("Nyx I", (0.0, 1.0, 1000.0), (-165, -28, 62), a))          # at a pole there is no north
        # from a banking ship, looking down at Fort Goring: not level
        self.assertIsNone(W.look("Nyx I", (-704.2521, -146.1493, -703.6112), (110, -54, 172), W.Turns().angle("Nyx I", 1798203220)))

    def test_decimals_and_names(self):
        got = s.zones_in(L(("Zone: AEGS_Gladius_1014662727155 Pos: -0.00m 8.26m 0.30m", 20),
                           ("Zone: OOC_Stanton_2b_Daymar Pos: 153.4123km -201.7741km 149.0312km", 38),
                           ("Zone: Root Pos: -18930539.5312km -2610158.7655km 12.3456km", 56)))
        self.assertEqual(got, [("", (-0.0, .00826, .0003)), ("Daymar", (153.4123, -201.7741, 149.0312)),
                               ("root", (-18930539.5312, -2610158.7655, 12.3456))])

    def test_a_line_in_pieces(self):
        got = s.zones_in([("SolarSystem_990413166080 Pos:", [0, 60, 90, 14]), ("-18930539.5312km -2610158.7655km 12.3456km", [200, 62, 90, 12]),
                          ("Zone: Pos: 153.4123km --201. 7741km 149.0312km", [0, 40, 90, 14])])
        self.assertEqual(got, [("", (153.4123, -201.7741, 149.0312)), ("root", (-18930539.5312, -2610158.7655, 12.3456))])

    def test_a_minus_read_as_a_digit(self):
        self.assertEqual(s.zones_in(L(("Zone: Root Pos: 02433423.6904km -2610158.7655km 12.3456km", 5))), [])

    def test_letters_that_look_like_digits(self):
        # what Windows made of it, 2026-12-27
        self.assertEqual(s.zones_in(L(("zone: Root Pos: -1893e6e7.7412km -26e99S9.8232km -2O7.7119km", 5))), [("root", (-18930607.7412, -2609959.8232, -207.7119))])
        self.assertEqual(s.zones_in(L(("zone: nyxl Pos: 156.o7e6km -806.S17ekm 573.7389kn", 5))), [("Nyx I", (156.0706, -806.517, 573.7389))])

    def test_half_a_number_is_none(self):
        for t in ("-1893#6e7.7412km -2609959.8232km -207.7119km", "-18930607.7412km -2609959.8232km -&7.7119km",
                  "-18930607.7412km -2609959.823km -207.7119km"):
            self.assertEqual(s.zones_in(L(("Zone: Root Pos: " + t, 5))), [], t)
        self.assertIsNone(s.pos_in(L(("Zone: SolarSystem Pos: -1893e6e7.7412km -26e9959.8232km -2e7.7119km", 5), ("Zone: Root Pos: -1893e6e7.7412km -26e9959.8232km -2e7.7119km", 23))))

    def test_star_line_without_its_name(self):
        self.assertEqual(s.zones_in(L(("Pos: 6468621.5384km -3794825.1698km 573.7389km", 5)))[0][0], "root")

    def test_two_readings_have_to_agree(self):
        v = (153.4123, -201.7741, 149.0312)
        self.assertIsNone(s.settle([v]))
        self.assertEqual(s.settle([v, v]), v)
        self.assertEqual(s.settle([v, (153.4123, 201.7741, 149.0312)]), v)         # a lost minus
        self.assertIsNone(s.settle([v, (153.4123, -201.7741, 149.8312)]))
        self.assertEqual(s.settle([v, (153.9123, -201.7741, 149.0312), (153.4123, -201.7741, 749.0312), v]), v)


class PlaceTests(unittest.TestCase):
    """One picture, read several times."""
    LOCAL = (153.4123, -201.7741, 149.0312)

    def read(self, *lines):
        return s.zones_in(L(*[(t, 18 * k) for k, t in enumerate(lines)]))

    def lines(self, name="OOC_Stanton_2b_Daymar", local=LOCAL):
        root = [c * 1e6 for c in root_of("Daymar", self.LOCAL, 40)]
        n = lambda v: " ".join("%.4fkm" % c for c in v)      # noqa: E731
        return "Zone: %s Pos: %s" % (name, n(local)), "Zone: SolarSystem_9 Pos: " + n(root), "Zone: Root Pos: " + n(root)

    def test_exact(self):
        r = self.read(*self.lines())
        got = s.place_in([r, r])
        self.assertEqual((got["body"], got["ground"], got["err"]), ("Daymar", self.LOCAL, s.FINE_KM))
        self.assertLess(math.dist(got["pos"], root_of("Daymar", self.LOCAL, 40)) * 1e6, .001)

    def test_the_planets_name_lost(self):
        r = self.read(*self.lines(name=""))
        self.assertEqual(s.place_in([r, r])["body"], "Daymar")          # as far from its middle as the other line says

    def test_one_pass_alone_is_not_enough(self):
        """Both star lines of one pass can be misread the same way."""
        r = self.read(*self.lines()[1:])
        self.assertIsNone(s.place_in([r, []])["pos"])
        self.assertIsNotNone(s.place_in([r, r])["pos"])

    def test_the_two_lines_confirm_each_other(self):
        r = self.read(*self.lines())
        got = s.place_in([r, []])
        self.assertEqual((got["body"], got["ground"]), ("Daymar", self.LOCAL))
        self.assertIsNotNone(got["pos"])

    def test_another_zones_line_is_not_the_planets(self):
        r = self.read(*self.lines(name="stanton2b_outpost", local=(150.0, 210.0, 170.0)))      # another height above the equator
        got = s.place_in([r, r])
        self.assertIsNone(got["ground"])
        self.assertIsNotNone(got["pos"])

    def test_only_the_planets_line(self):
        r = self.read(self.lines()[0])
        self.assertEqual(s.place_in([r, r])["body"], "Daymar")
        r = self.read(self.lines(name="")[0])
        self.assertIsNone(s.place_in([r, r])["ground"])                 # no name and nothing to tell it by
        self.assertEqual(s.place_in([r, r], ("Daymar",))["body"], "Daymar")

    def test_nothing(self):
        self.assertEqual(s.place_in([[], []]), {"pos": None, "ground": None, "body": None, "err": None})


class ReaderTests(unittest.TestCase):
    def setUp(self):
        fd, self.path = tempfile.mkstemp()
        os.close(fd)
        os.remove(self.path)
        self.addCleanup(lambda: os.path.exists(self.path) and os.remove(self.path))
        self.clock, self.looks = [1000.0], []
        self.turns = W.Turns(self.path)
        self.st = {"server": {"shard": "a", "t": 1}, "joining": None}

        class Eye:
            ready = True

            def close(self):
                pass

        def look(eye, strip, near=()):
            r = self.looks.pop(0)
            self.clock[0] += .5                 # reading takes a moment
            return ("text", [], None, None, [], r)
        self.r = s.Reader(lambda: True, lambda: self.st, None, lambda t: None, Eye, None, lambda x: None, lambda: self.clock[0],
                          look, turns=self.turns)

    def exact(self, spot, angle):
        return {"pos": root_of("Daymar", spot, angle), "ground": spot, "body": "Daymar", "err": s.FINE_KM}

    def test_the_moment_of_the_picture_counts(self):
        self.looks = [self.exact((100.0, 200.0, 200.0), 40)]
        self.r.step_pop()
        self.assertEqual(self.r.ground, {"x": 100.0, "y": 200.0, "z": 200.0, "t": 1000.0, "id": "a", "body": "Daymar", "err": s.FINE_KM, "src": "screen"})
        self.assertEqual(self.r.pos["t"], 1000.0)

    def test_position_is_read_between_the_full_looks(self):
        spots, quick, full = [(100.0 + k / 100, 200.0, 200.0) for k in range(60)], [], []

        def where(eye, near, first):
            quick.append(self.clock[0])
            return "text", self.exact(spots[len(quick)], 40), (190, 3)

        def look(eye, strip, near=()):
            full.append(self.clock[0])
            return "text", [(45, 3), (45, 3)], None, (1000, 2000), [], self.exact(spots[0], 40)
        self.r.look_where, self.r.look_pop = where, look
        end = self.clock[0] + 90
        while self.clock[0] < end:
            self.r.step_pop()
            self.clock[0] += .5
        late = [t for t in quick if t > 1030]
        self.assertLessEqual(max(b - a for a, b in zip(late, late[1:])), 4)
        self.assertLessEqual(len([t for t in full if t > 1030]), 7)     # the rest stays rare: 15 s, then 5 to confirm the count
        self.assertEqual(self.r.cut, (190, 3))

    def test_a_quick_look_at_a_closed_display_asks_for_a_full_one(self):
        self.looks = [self.exact((100.0, 200.0, 200.0), 40)]
        self.r.step_pop()
        self.r.full, self.r.next = self.clock[0] + 15, 0
        self.r.look_where = lambda eye, near, first: ("none", None, first)
        self.r.step_pop()
        self.assertEqual(self.r.full, 0)

    def test_showlocation_after_one_look_at_the_planet(self):
        spot, there = (100.0, 200.0, 200.0), (-250.0, 90.0, -120.0)
        self.r.heard(root_of("Daymar", there, 40), 990.0)
        self.assertIsNone(self.r.ground)                    # this planet's turn isn't known yet
        self.assertEqual(self.r.pos["src"], "showlocation")
        self.looks = [self.exact(spot, 40)]
        self.r.step_pop()
        self.r.heard(root_of("Daymar", there, 40 + 360 / 2.48), 4600.0)
        g = self.r.ground
        self.assertLess(math.dist((g["x"], g["y"], g["z"]), there), .001)
        self.assertEqual((g["body"], g["src"], g["t"]), ("Daymar", "showlocation", 4600.0))

    def test_showlocation_in_space_takes_the_ground_away(self):
        self.r.heard(NYX[0], T0)
        self.assertEqual(self.r.ground["body"], "Nyx I")
        self.r.heard((1.0, 1.0, 0.0), T0 + 60)
        self.assertIsNone(self.r.ground)

    def test_a_misread_digit_is_left_out(self):
        """2026-12-27 over Pheobe on Nyx I: 698 read as 693, 5 km off and 3 km under the ground."""
        good, bad = (-44.8466, 698.0591, -715.0055), (-44.8466, 693.0591, -715.0055)
        self.r.take(1000.0, "a", "screen", None, bad, "Nyx I", s.FINE_KM)
        self.assertIsNone(self.r.ground)
        self.r.take(1001.0, "a", "screen", None, good, "Nyx I", s.FINE_KM)
        self.assertEqual(self.r.ground["y"], good[1])

    def test_a_misread_star_line_is_left_out(self):
        """2026-12-27 on foot at Pheobe: 22 km under the ground, the ship 45 km away on Kestrel."""
        bad, t = (6.4688085988, -3.7948312347, -0.0007149267), 1798358638.097
        self.r.heard((6.468736170383144, -3.794779914383615, -0.000715008442411), t - 54)
        good = dict(self.r.ground)
        self.assertLess(math.hypot(*self.turns.ground("Nyx I", bad, t)), 980)
        self.r.take(t, "a", "screen", bad, None, "Nyx I", s.FINE_KM)
        self.assertEqual((self.r.ground, self.r.pos["src"]), (good, "showlocation"))

    def test_a_lone_star_line_does_not_vouch_for_the_next(self):
        self.r.heard(NYX[0], T0)
        self.r.take(T0 + 100, "a", "screen", NYX[0], None, "Nyx I", s.FINE_KM)
        self.assertEqual(self.r.sure["t"], T0)

    def test_a_jump_away_from_a_sure_spot_is_left_out(self):
        spot, off = (100.0, 200.0, 200.0), (105.0, 200.0, 200.0)
        self.looks = [self.exact(spot, 40)]
        self.r.step_pop()
        self.r.take(1002.0, "a", "screen", None, off, "Daymar", s.FINE_KM)
        self.assertEqual(self.r.ground["x"], 100.0)
        self.r.take(1010.0, "a", "screen", None, off, "Daymar", s.FINE_KM)      # flown there by now
        self.assertEqual(self.r.ground["x"], 105.0)

    def test_on_foot_only_a_run_away_counts(self):
        """2026-12-27: the ship 800 to 900 m away for a moment while walking around it."""
        self.r.pace = lambda: s.FOOT_KMS
        self.looks = [self.exact((100.0, 200.0, 200.0), 40)]
        self.r.step_pop()
        self.r.take(1002.0, "a", "screen", None, (100.85, 200.0, 200.0), "Daymar", s.FINE_KM)
        self.assertEqual(self.r.ground["x"], 100.0)
        self.r.take(1004.0, "a", "screen", None, (100.02, 200.0, 200.0), "Daymar", s.FINE_KM)
        self.assertEqual(self.r.ground["x"], 100.02)

    def test_whole_kilometres_on_foot_are_only_rough(self):
        """2026-12-29: 150 readings in whole km during a fight. None of them moves the marker, not even after five minutes."""
        self.r.pace = lambda: s.FOOT_KMS
        self.looks = [self.exact((100.0, 200.0, 200.0), 40)]
        self.r.step_pop()
        for t in (1010.0, 1100.0, 1400.0, 2000.0):
            self.r.take(t, "a", "screen", None, (100, 200, 201), "Daymar", 1)
            self.assertEqual((self.r.ground["x"], self.r.ground["t"]), (100.0, 1000.0))
            self.assertEqual((self.r.rough["z"], self.r.rough["t"]), (201, t))

    def test_a_hundred_metres_on_foot_are_rough_too(self):
        """the own reader stops before a blurred digit: both lines agree, but only to 0.1 km"""
        self.r.pace = lambda: s.FOOT_KMS
        self.looks = [self.exact((100.0, 200.0, 200.0), 40)]
        self.r.step_pop()
        self.r.take(1003.0, "a", "screen", None, (100.05, 200.05, 200.05), "Daymar", .1)
        self.assertEqual((self.r.ground["x"], self.r.rough["x"], self.r.sure["t"]), (100.0, 100.05, 1000.0))
        self.r.take(1005.0, "a", "screen", None, (100.015, 200.005, 200.005), "Daymar", .01)
        self.assertEqual(self.r.ground["x"], 100.015)

    def test_whole_kilometres_do_without_anything_better(self):
        self.r.fast = s.FOOT_KMS
        self.r.take(1000.0, "a", "screen", None, (100, 200, 201), "Daymar", 1)
        self.assertEqual(self.r.ground["z"], 201)

    def test_the_fastest_since_the_last_sure_spot_counts(self):
        self.r.pace = lambda: .4
        self.looks = [self.exact((100.0, 200.0, 200.0), 40)]
        self.r.step_pop()
        self.r.hurry()
        self.r.pace = lambda: s.FOOT_KMS                    # landed and got out
        self.r.hurry()
        self.r.take(1003.0, "a", "screen", None, (101.0, 200.0, 200.0), "Daymar", s.FINE_KM)
        self.assertEqual(self.r.ground["x"], 101.0)

    GATE = (-13.49993161, -23.382701964, -3.6662e-05)       # Stanton Gateway in Nyx

    def screen(self, t, pos):
        self.r.take(t, "a", "screen", pos, None, W.body_at(pos), s.FINE_KM)
        return self.r.pos and tuple(self.r.pos[c] for c in "xyz")

    def test_a_lost_minus_comes_back_from_the_place(self):
        """2026-12-27 at Stanton Gateway: y without its minus, the other side of the system."""
        self.r.spots = lambda: [self.GATE]
        x, y, z = -13.4999315899, -23.3827024785, -3.69826e-05
        self.assertEqual(self.screen(1000.0, (x, -y, z)), (x, y, z))
        self.assertEqual(self.screen(1002.0, (x, y, z)), (x, y, z))

    def test_a_lost_minus_next_to_the_last_position(self):
        x, y, z = -13.49, -23.38, 0.0
        self.assertIsNone(self.screen(1000.0, (x, y, z)))           # nothing to compare with
        self.assertEqual(self.screen(1002.0, (x, y, z)), (x, y, z))
        self.assertEqual(self.screen(1004.0, (x, -y, z)), (x, y, z))
        self.assertEqual(self.r.pos["t"], 1002.0)

    def test_the_reading_with_the_minus_wins(self):
        x, y, z = -13.49, -23.38, 0.0
        self.screen(1000.0, (x, -y, z))
        self.screen(1002.0, (x, -y, z))
        self.assertEqual(self.screen(1004.0, (x, y, z)), (x, y, z))

    def test_the_menu_is_no_place(self):
        for t in (1000.0, 1002.0):
            self.assertIsNone(self.screen(t, (-0.0, 5e-11, 1.74e-09)))

    NYX1 = (6.4686724663, -3.795236594, 2.014e-07)

    def test_dropped_digits_at_a_planet(self):
        """2026-12-27 at Nyx I: y read as -6.911 km."""
        bad = (6.4686608579, -6.911e-06, 2.014e-07)
        self.r.spots = lambda: [self.NYX1]
        self.assertEqual(self.screen(1000.0, self.NYX1), self.NYX1)
        self.assertEqual(self.screen(1014.0, bad), self.NYX1)
        self.assertEqual(self.screen(1016.0, self.NYX1), self.NYX1)
        self.assertEqual(self.screen(1018.0, bad), self.NYX1)       # each one alone

    def test_a_jump_away_from_a_planet_counts_from_the_second_reading(self):
        self.r.spots = lambda: [self.NYX1]
        self.screen(1000.0, self.NYX1)
        far = [(6.0 - .5 * k, -3.5 + .4 * k, 0.0) for k in range(3)]
        self.assertEqual(self.screen(1002.0, far[0]), self.NYX1)
        self.assertEqual(self.screen(1004.0, far[1]), far[1])
        self.assertEqual(self.screen(1006.0, far[2]), far[2])

    def test_quantum_travel_goes_on(self):
        for k in range(8):
            got = self.screen(1000.0 + 2 * k, (-3.0 + .12 * k, .3 - .12 * k, 0.0))
        self.assertAlmostEqual(got[0], -2.16)
        self.assertAlmostEqual(got[1], -.54)

    def test_on_foot_a_jump_in_space_needs_three_readings(self):
        self.r.pace = lambda: s.FOOT_KMS
        self.r.spots = lambda: [self.GATE]
        self.r.fast = s.FOOT_KMS
        x, y, z = self.GATE
        self.screen(1000.0, self.GATE)
        off = (x, y + .005, z)
        self.assertEqual(self.screen(1002.0, off), self.GATE)
        self.assertEqual(self.screen(1004.0, self.GATE), self.GATE)
        self.assertEqual([self.screen(1006.0 + 2 * k, off) for k in range(3)], [self.GATE, self.GATE, off])

    def test_an_older_picture_does_not_replace_showlocation(self):
        self.r.heard(NYX[0], T0)
        self.r.take(T0 - .6, "a", "screen", None, (-44.8, 698.0, -715.0), "Nyx I", s.FINE_KM)
        self.assertEqual((self.r.ground["src"], self.r.ground["t"]), ("showlocation", T0))

    def test_showlocation_without_a_server(self):
        self.st["server"] = None
        self.assertFalse(self.r.heard(NYX[0], T0))
        self.assertIsNone(self.r.pos)


class QuickLookTests(unittest.TestCase):
    def test_stops_once_both_lines_agree(self):
        spot, cuts = (100.0, 200.0, 200.0), []
        root = tuple(c * 1e6 for c in root_of("Daymar", spot, 40))
        both = [("Daymar", spot), ("root", root), ("root", root)]
        replies = [[], both, both, both]
        keep = s.zones_in, s.text_only
        s.zones_in, s.text_only = lambda lines: replies.pop(0), lambda raw, w, h, cut: cuts.append(cut) or (1, 1, b"")
        try:
            class Eye:
                def read(self, *a):
                    return [("Zone: Root Pos: 1km", [0, 0, 1, 1])]
            what, exact, cut = s.look_where(Eye(), ("Daymar",), None, lambda: (0, 0, 2560, 1440), lambda *a: b"")
        finally:
            s.zones_in, s.text_only = keep
        self.assertEqual((what, exact["body"], cut), ("text", "Daymar", s.WHERE_CUTS[1]))
        self.assertEqual(len(cuts), 2)                  # both lines of one picture say the same place

    def test_another_window_in_front(self):
        self.assertEqual(s.look_where(None, (), (190, 3), lambda: None), ("away", None, (190, 3)))


class ClipTests(unittest.TestCase):
    def setUp(self):
        self.seq, self.text, self.front, self.reads, self.got, self.on = [1], ["old"], [True], [0], [], [True]

        def text():
            self.reads[0] += 1
            return self.text[0]
        self.c = W.Clip(lambda: self.on[0], lambda pos, t: self.got.append((pos, t)), lambda: self.seq[0], text, lambda: self.front[0], lambda: 50.0)

    def copy(self, text):
        self.text[0] = text
        self.seq[0] += 1

    def test_a_position(self):
        self.c.step()
        self.assertEqual(self.reads[0], 0)              # what was there before stays unread
        self.copy("Coordinates: x:1000000000.0 y:2000000000.0 z:3000000.0")
        self.c.step()
        self.c.step()
        self.assertEqual(self.got, [((1.0, 2.0, .003), 50.0)])

    def test_never_looks_when_the_game_is_not_in_front(self):
        self.c.step()
        self.front[0] = False
        self.copy("Coordinates: x:1.0 y:2.0 z:3.0")
        self.c.step()
        self.front[0] = True
        self.c.step()
        self.assertEqual((self.reads[0], self.got), (0, []))

    def test_a_busy_clipboard_is_tried_again(self):
        self.c.step()
        self.copy(None)
        self.c.step()
        self.assertEqual(self.got, [])
        self.c.now = lambda: 50.4
        self.front[0] = False                           # back at the desktop already
        self.text[0] = "Coordinates: x:1000000000.0 y:2000000000.0 z:3000000.0"
        self.c.step()
        self.c.step()
        self.assertEqual(self.got, [((1.0, 2.0, .003), 50.0)])      # with the moment it was copied

    def test_a_copy_elsewhere_ends_the_retry(self):
        self.c.step()
        self.copy(None)
        self.c.step()
        self.front[0] = False
        self.copy("Coordinates: x:1.0 y:2.0 z:3.0")
        reads = self.reads[0]
        self.c.step()
        self.assertEqual((self.reads[0], self.got), (reads, []))

    def test_the_retry_ends(self):
        self.c.step()
        self.copy(None)
        self.c.step()
        self.c.now = lambda: 60.0
        self.c.step()
        reads = self.reads[0]
        self.c.step()
        self.assertEqual((self.reads[0], self.c.due), (reads, None))

    def test_other_text(self):
        self.c.step()
        self.copy("hello")
        self.c.step()
        self.assertEqual(self.got, [])

    def test_off(self):
        self.on[0] = False
        self.c.step()
        self.copy("Coordinates: x:1.0 y:2.0 z:3.0")
        self.c.step()
        self.on[0] = True
        self.c.step()
        self.assertEqual((self.reads[0], self.got), (0, []))


if __name__ == "__main__":
    unittest.main()
