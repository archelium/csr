"""Temperature on the Places card: the numbers per place, the curve, and where there is none."""
import json
import math
import os
import re
import shutil
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_climate  # noqa: E402
import sc_csr_places as P  # noqa: E402
import sc_csr_weather as W  # noqa: E402
import sc_poi_data as poi  # noqa: E402

ROWS = poi.PLACES["Nyx I"]

# measured outdoors, December 2026: place, degrees the sun was past noon, C
MEASURED = [("Liberated Stronghold Illyana", 143, 11.8), ("Liberated Stronghold Illyana", -98, 5.9),
            ("Liberated Stronghold Livesey", -83, 23.3), ("Liberated Stronghold Livesey", 56, 37.9),
            ("Liberated Stronghold Olivia", -157, -3.1), ("Liberated Stronghold Victoria", -96, 20.6),
            ("Dagger's Edge Lab", -72, -7.6), ("Covalex Hub G7DD04", -90, 6.8), ("Covalex Hub G7DD04", 11, 12.4), ("Covalex Hub G7DD04", 60, 15.1), ("Diablo's Quarters", 74, 34.4)]


def day(name):
    return W.days("Nyx I", ROWS, 1000)[next(i for i, r in enumerate(ROWS) if r[0] == name)]


class Numbers(unittest.TestCase):
    def test_what_was_measured_is_within_the_spread(self):
        for name, sun, was in MEASURED:
            mid, swing = day(name)
            self.assertLess(abs(mid + swing * W.course(sun) - was), W.SPREAD, (name, sun))

    def test_two_straight_lines_that_turn_at_sunrise_and_past_noon(self):
        self.assertEqual([round(W.course(h), 9) for h in (-90, W.PEAK, 270, -15)], [-1, 1, -1, 0])
        for a, b, way in ((-90, W.PEAK, 1), (W.PEAK, 270, -1)):
            steps = [W.course(h + 1) - W.course(h) for h in range(a, b)]
            self.assertAlmostEqual(max(steps), min(steps))
            self.assertGreater(steps[0] * way, 0)

    def test_every_place_on_the_ground_has_one_none_in_orbit(self):
        for r, d in zip(ROWS, W.days("Nyx I", ROWS, 1000)):
            self.assertEqual(d is None, math.hypot(*r[3:6]) / 1000 - 1000 > 6, r[0])
            if d:
                self.assertTrue(-12 < d[0] - d[1] <= d[0] + d[1] < 54, r[0])

    def test_only_where_the_formula_is_proven(self):
        self.assertEqual(list(sc_climate.AT), ["Nyx I"])
        self.assertEqual(set(W.days("Hurston", poi.PLACES["Hurston"], 1000)), {None})

    def test_weather_kinds_name_real_planets(self):
        self.assertEqual(len(W.KINDS), 7)
        for b, kind in W.KINDS.items():
            self.assertIn(b, poi.BODIES)
            self.assertIn(kind, ("Rain", "Rain or Snow"))
        for b, rows in poi.PLACES.items():                                  # the limit parts the ground from orbit
            up = [math.hypot(*r[3:6]) / 1000 - poi.BODIES[b]["r"] for r in rows]
            if b in W.KINDS:
                self.assertFalse([u for u in up if 9 < u < 11], b)

    def test_a_list_for_other_rows_says_nothing(self):
        self.assertEqual(set(W.days("Nyx I", ROWS[1:] + ROWS[:1], 1000)), {None})


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class Curve(unittest.TestCase):
    def test_curve_and_sun(self):
        sun = "\n".join(re.findall(r"^function sun(?:Hour|At)\(.*$", P.PLACES_JS, re.M))
        js = W.WEATHER_JS.replace("setInterval(wxAgain,30000); addEventListener('resize',wxAgain);", "")
        code = f"""const T0=1798167655; Date.now=()=>T0*1000; const remPx=()=>1, PLN=null, inTime=s=>s+' s';
const PLC={{turn:{{N:{{c:[1,0,0],h:2.4,a0:0,t0:T0}}}},w:{{0:[10,4]}}}}, B=['N','','',1], X=[[-1,0,0],[1,0,0],[0,1,0]], pBody=i=>B, pXyz=i=>X[i];
{sun}
{js}
console.log(JSON.stringify([sunHour(0)[0],Math.abs(sunHour(1)[0]),sunHour(0,T0+2160)[0],sunAt(0),sunAt(1),wxHas(0),wxHas(1),wxT([10,4],60),wxT([10,4],-90),wxN(-3.4),wxCurve(0,400,120),[['Hurston',1.02],['Hurston',90],['Daymar',.3],['Nyx I',1]].map(([n,r])=>{{B[0]=n;B[3]=1;X[0]=[-1000*r,0,0];return wxKind(0)}})]))"""
        got = json.loads(subprocess.run(["node", "-e", code], capture_output=True, text=True, encoding="utf-8", check=True).stdout)
        noon, night, later, down, up, has, no, top, low, minus, svg, kinds = got
        self.assertAlmostEqual(noon, 0)
        self.assertAlmostEqual(night, 180)
        self.assertAlmostEqual(later, 90)                                   # a quarter turn on
        self.assertEqual([down[0], round(down[1])], ["Sunset", 2160])
        self.assertEqual([up[0], round(up[1])], ["Sunrise", 2160])
        self.assertEqual((has, no), (True, False))
        self.assertAlmostEqual(top, 14)
        self.assertAlmostEqual(low, 6)
        self.assertEqual(minus, "\u22123")
        self.assertIn(">14\u00b0<", svg)
        self.assertIn(">6\u00b0<", svg)
        self.assertIn("Day", svg)
        self.assertIn("Night", svg)
        self.assertNotIn("NaN", svg)
        self.assertEqual(kinds, ["Rain", "", "", "Rain or Snow"])


if __name__ == "__main__":
    unittest.main()
