"""Jump board: times and fuel against the recorded jumps."""
import json
import os
import shutil
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_slate  # noqa: E402
import sc_slate_nav  # noqa: E402

NODE = shutil.which("node")
# class, stock drive, Gm, seconds, % of the tank. From the recordings of 2026-12-22 to 25
JUMPS = [("RSI_Galaxy", ["Wanderer", 3, 1], 27.972, 148, 3.79), ("CRUS_Starlifter_A2", ["Pontes", 3, 1], 27.972, 148, 3.79),
         ("RSI_Zeus_ES", ["Khaos", 2, 1], 27.972, 136, 8.51), ("ORIG_m80", ["Torrent", 2, 1], 17.854, 97, 7.76),
         ("ORIG_m80", ["Torrent", 2, 1], 27.972, 135, 12.39), ("DRAK_Clipper", ["Flood", 1, 1], 27.972, 145, 13.93),
         ("DRAK_Clipper", ["Flood", 1, 1], 88.193, 432, 43.92)]


@unittest.skipUnless(NODE, "node not installed")
class NavTests(unittest.TestCase):
    def js(self, expr):
        src = "const module={exports:{}};" + sc_slate_nav.NAV_MODEL_JS + "process.stdout.write(JSON.stringify(%s))" % expr
        r = subprocess.run([NODE, "-e", src], capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_real_jumps(self):
        got = self.js("%s.map(([c,q,d])=>{const D=nvData(c,q);return [nvTime(D,d),nvFuel(D,d)]})" % json.dumps(JUMPS))
        for (cls, _, gm, sec, fuel), (t, f) in zip(JUMPS, got):
            self.assertLess(abs(t - sec) / sec, .12, (cls, gm, t))
            self.assertAlmostEqual(f, fuel, delta=.25, msg=cls)

    def test_nothing_made_up(self):
        got = self.js("[nvData('XXX_Ship',['Nope',2,1]),nvTime({v:null},5),nvFuel({fg:null},5),nvData('RSI_Galaxy',null)]")
        self.assertEqual(got, [{"v": None, "a": None, "fg": None}, None, None, {"v": None, "a": None, "fg": None}])

    def test_short_hops(self):
        self.assertLess(self.js("nvTime(nvData('RSI_Galaxy',['Wanderer',3,1]),.028)"), 10)     # PSS Delta took 4.7 s

    def test_in_the_page(self):
        self.assertEqual(sc_slate.slate_html().count("function hzNav("), 1)


if __name__ == "__main__":
    unittest.main()
