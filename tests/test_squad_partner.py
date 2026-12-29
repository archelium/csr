"""The made-up member of tools/squad_partner.py: near you, on your server, and what it can't know it says."""
import math
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tools")]
import sc_squad  # noqa: E402
import squad_partner as sp  # noqa: E402

YOU = [-6.164, 656.49, -754.321]


class PartnerTests(unittest.TestCase):
    def partner(self, you):
        t = [0.0]
        p = sp.Partner("http://127.0.0.1:9#" + "k" * 24, sc_squad.new_code(), say=lambda s: None, now=lambda: t[0])
        p.you = lambda: you
        self.addCleanup(p.q.aes.close)
        return p, t

    def test_it_stays_around_you_and_moves(self):
        p, t = self.partner({"n": 1, "body": "Nyx I", "at": YOU, "shard": "x"})
        seen = []
        for _ in range(30):
            t[0] += 1
            m = p.about()
            at = (m["x"], m["y"], m["z"])
            self.assertAlmostEqual(math.dist(at, YOU) * 1000, sp.RADIUS_M, delta=1.5)
            seen.append(at)
        self.assertGreater(max(math.dist(seen[0], s) for s in seen) * 1000, 15)
        self.assertLess(max(math.dist(a, b) for a, b in zip(seen, seen[1:])) * 1000, 5.5)

    def test_without_your_place_only_its_status(self):
        p, t = self.partner(None)
        t[0] += 1
        self.assertNotIn("body", p.about())
        self.assertEqual(p.about()["hp"], 100)

    def test_every_step_of_the_plot_can_be_sent(self):
        for _, _, do in sp.PLOT:
            if isinstance(do, dict):
                got = sc_squad.read_status(sc_squad._status({"full": True, **do}))
                for k, v in do.items():
                    self.assertEqual(got[k], v)


if __name__ == "__main__":
    unittest.main()
