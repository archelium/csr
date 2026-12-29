"""A position from /showlocation stays until the next one: when it ends, and what the live view and the plan make of it."""
import os
import sys
import time
import types
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import sc_csr_placedata  # noqa: E402
import sc_sites  # noqa: E402
import sc_stats  # noqa: E402
import sc_where  # noqa: E402

AT = (-693.6922, -239.7423, -683.5744)      # Covalex Hub G7DD04


def spot(t=1000., src="showlocation", shard="a", body="Nyx I", at=AT):
    return dict(zip("xyz", at), t=t, id=shard, body=body, err=.036, src=src)


class KeptTests(unittest.TestCase):
    """step(now, reading, shard, names of the game's place, on foot, speed, died) -> does it still hold."""

    def run_it(self, *steps, read=None):
        k = sc_where.Kept()
        return [k.step(*s) if len(s) > 6 else k.step(s[0], read or spot(), "a", ("Nyx System", "Nyx", "Nyx I"), *s[1:]) for s in steps]

    def test_on_foot_it_has_no_end(self):
        self.assertEqual(self.run_it((1001, True, None, None), (1061, True, None, None), (9000, True, None, None)), [True] * 3)

    def test_only_what_was_typed(self):
        self.assertEqual(self.run_it((1001, True, None, None), read=spot(src="screen")), [False])
        self.assertFalse(sc_where.Kept().step(1001, None, "a", (), True, None, None))

    def test_another_server(self):
        self.assertFalse(sc_where.Kept().step(1001, spot(), "b", (), True, None, None))

    def test_another_body_for_good(self):
        k, on, off = sc_where.Kept(), ("Nyx System", "Nyx", "Nyx I"), ("Nyx System", "Nyx", "Levski")
        got = [k.step(t, spot(), "a", names, True, None, None) for t, names in ((1001, on), (1010, off), (1012, on), (1020, off), (1040, off), (1050, on))]
        self.assertEqual(got, [True, True, True, True, False, False])       # a flicker isn't leaving, once left it stays so
        self.assertTrue(sc_where.Kept().step(1001, spot(), "a", (), True, None, None))      # the game says nothing

    def test_a_ship_that_leaves(self):
        steps = [(1000 + 2 * n, False, 0., None) for n in range(100)]           # sitting in it is not leaving
        self.assertEqual(self.run_it(*steps), [True] * 100)
        got = self.run_it(*[(1000 + 2 * n, False, 100., None) for n in range(12)], (1030, True, None, None))
        self.assertEqual((got[0], got[3], got[-2], got[-1]), (True, True, False, False))

    def test_a_vehicle_without_speed(self):
        got = self.run_it(*[(1001 + 10 * n, False, None, None) for n in range(9)])
        self.assertEqual((got[0], got[5], got[-1]), (True, True, False))
        # in and out again before that
        self.assertEqual(self.run_it((1001, False, None, None), (1030, True, None, None), (1055, False, None, None), (1080, False, None, None)), [True] * 4)

    def test_a_death(self):
        self.assertEqual(self.run_it((1001, True, None, 900.), (1010, True, None, 1005.)), [True, False])

    def test_the_next_one_starts_over(self):
        k = sc_where.Kept()
        a = k.step(1010, spot(), "a", (), True, None, 1005.)
        b = k.step(1021, spot(t=1020.), "a", (), True, None, 1005.)
        self.assertEqual((a, b), (False, True))


class HoldTests(unittest.TestCase):
    def test_the_site_stays_with_it(self):
        for keep in (False, True):
            h = sc_sites.Hold()
            at = h.step(1001, "a", True, None, spot(), keep=keep)[0]
            self.assertIsNotNone(at)
            self.assertEqual(h.step(3000, "a", True, None, spot(), keep=keep)[0], at if keep else None)

    def test_in_a_parked_ship(self):
        h = sc_sites.Hold()
        at = h.step(1001, "a", True, None, spot(), keep=True)[0]
        self.assertEqual(h.step(1200, "a", False, 0., spot(), keep=True)[0], at)
        self.assertIsNone(h.step(1201, "a", False, 0., spot(), keep=False)[0])


class LiveTests(unittest.TestCase):
    def ground(self, src, age=900., foot="ON_FOOT", dead=None):
        now = time.time()
        r = types.SimpleNamespace(pos=None, ground=spot(now - age, src), rough=None, facing=None, pop=None, mem=None, shown=True,
                                  turns=types.SimpleNamespace(map={}))
        snap = {"actor": {"state": {"locomotion": foot, "location": {"hierarchy": [{"display_name": "Nyx System"}, {"display_name": "Nyx I"}]}}}}
        log = {"server": {"shard": "a", "t": now - 5000}, "dead_at": dead and now - dead, "place": None}
        with mock.patch.object(sc_stats, "_SHARD_READER", r), mock.patch.object(sc_stats, "_SHARD_NAMES", types.SimpleNamespace(map={})), \
                mock.patch.object(sc_stats, "_SITE_HOLD", sc_sites.Hold()), mock.patch.object(sc_stats, "_KEPT", sc_where.Kept()), \
                mock.patch.object(sc_stats.sc_livelog, "get_state", lambda *a: log), mock.patch.object(sc_stats.sc_livelog, "share_ages", lambda q: q):
            d = sc_stats.live_payload(lambda: {"snapshot": snap, "state": "live"})
        return d["log"]["server"], r

    def test_marked_with_its_true_age(self):
        s, r = self.ground("showlocation")
        self.assertIs(s["ground"]["keep"], True)
        self.assertAlmostEqual(s["ground"]["age"], 900, delta=5)
        self.assertEqual(r.kept, r.ground["t"])
        s, r = self.ground("screen")
        self.assertNotIn("keep", s["ground"])
        self.assertIsNone(r.kept)

    def test_not_after_a_death(self):
        self.assertNotIn("keep", self.ground("showlocation", dead=60)[0]["ground"])

    def test_the_route_still_starts_there(self):
        cat = types.SimpleNamespace(bodies={"Nyx I": {"sys": "nyx"}})
        r = types.SimpleNamespace(ground=spot(1000.), kept=None)
        self.assertIsNone(sc_csr_placedata.here(r, {"shard": "a"}, cat, 3000.))
        r.kept = 1000.
        self.assertEqual(sc_csr_placedata.here(r, {"shard": "a"}, cat, 3000.)["body"], "Nyx I")


if __name__ == "__main__":
    unittest.main()
