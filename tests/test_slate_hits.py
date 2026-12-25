"""Combat view's recent hits: shield and hull values that fell, from the stream to the list."""
import json
import os
import shutil
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_slate  # noqa: E402
import sc_slate_hits  # noqa: E402

NODE = shutil.which("node")
FULL = {"F": 100, "R": 100, "L": 100, "B": 100}


@unittest.skipUnless(NODE, "node not installed")
class HitTests(unittest.TestCase):
    def run_steps(self, steps, lit=True):
        """steps: (seconds, sides, hull, drain, key) -> the list after the last one as [side, loss]."""
        rows = [{"now": int(t * 1000), "v": v, "hull": h, "drain": d, "key": k, "lit": lit} for t, v, h, d, k in steps]
        src = ("const module={exports:{}};" + sc_slate_hits.HITS_MODEL_JS + "let s=null;for(const i of %s)s=hitStep(s,i);"
               "process.stdout.write(JSON.stringify(s.list.map(x=>[x.k,x.d])))" % json.dumps(rows))
        r = subprocess.run([NODE, "-e", src], capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_close_shots_are_one_hit(self):
        s = [(t * .25, dict(FULL, F=100 - t), 100, False, "a") for t in range(9)]
        self.assertEqual(self.run_steps(s), [["F", 8]])

    def test_a_pause_starts_a_new_hit(self):
        s = [(0, FULL, 100, False, "a"), (1, dict(FULL, F=90), 100, False, "a"), (8, dict(FULL, F=85), 100, False, "a"),
             (9, dict(FULL, F=85, L=70), 100, False, "a")]
        self.assertEqual(self.run_steps(s), [["L", 30], ["F", 5], ["F", 10]])

    def test_nav_and_run_down_are_no_hits(self):
        lvl = {k: 60 for k in FULL}
        self.assertEqual(self.run_steps([(0, FULL, 100, False, "a"), (1, lvl, 100, True, "a"), (2, FULL, 100, False, "a")]), [])
        # shields switched off in SCM: the HIT light stays dark
        self.assertEqual(self.run_steps([(0, FULL, 100, False, "a"), (1, lvl, 100, False, "a")], lit=False), [])

    def test_hull_needs_no_light(self):
        self.assertEqual(self.run_steps([(0, FULL, 100, False, "a"), (1, FULL, 96, False, "a")], lit=False), [["H", 4]])

    def test_hull_counts_in_nav(self):
        self.assertEqual(self.run_steps([(0, FULL, 100, True, "a"), (1, FULL, 97, True, "a")]), [["H", 3]])

    def test_bubble(self):
        self.assertEqual(self.run_steps([(0, {"S": 100}, 100, False, "a"), (1, {"S": 82}, 100, False, "a")]), [["S", 18]])

    def test_other_ship_starts_over(self):
        self.assertEqual(self.run_steps([(0, FULL, 100, False, "a"), (1, dict(FULL, F=50), 100, False, "a"),
                                         (2, {"S": 40}, 80, False, "b")]), [])

    def test_old_hits_leave_and_four_stay(self):
        s = [(0, FULL, 100, False, "a")] + [(i * 10, dict(FULL, F=100 - i), 100, False, "a") for i in range(1, 7)]
        self.assertEqual(len(self.run_steps(s)), 4)
        self.assertEqual(self.run_steps(s + [(300, dict(FULL, F=94), 100, False, "a")]), [])

    def test_missing_values(self):
        self.assertEqual(self.run_steps([(0, FULL, None, False, "a"), (1, dict(FULL, F=None), 90, False, "a"),
                                         (2, dict(FULL, F=40), None, False, "a")]), [])


class PageTests(unittest.TestCase):
    def test_in_the_page(self):
        h = sc_slate.slate_html()
        for s in ("function hitTick", 'id="cDef"', "SHIELD SIDES", "RECENT HITS"):
            self.assertIn(s, h)


if __name__ == "__main__":
    unittest.main()
