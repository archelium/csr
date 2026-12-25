"""Anti-AFK: when it acts, when it doesn't."""
import os
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import sc_afk  # noqa: E402
import sc_stats  # noqa: E402


def ship(heading=10.0, speed=0.0, qt=None):
    return {"vehicle": {"state": {"flight": {"instruments": {"heading": heading, "speed": speed}},
                                  "quantum_travel": {"state": qt}}}}


class KeeperTests(unittest.TestCase):
    def setUp(self):
        self.t, self.away, self.isOn, self.srv, self.frame, self.sent = 1000.0, 0.0, True, {"shard": "a"}, {}, []
        self.ok = True
        self.k = sc_afk.Keeper(lambda: self.isOn, lambda: self.srv, lambda: self.frame, self.press, lambda: self.away,
                               lambda: self.t)

    def press(self, act):
        self.sent.append(act)
        return {"ok": self.ok, "status": "OK" if self.ok else "FAILED"}

    def run_for(self, secs, away=True):
        for _ in range(int(secs)):
            self.t += 1
            self.away = self.away + 1 if away else 0.0
            self.k.step()

    def test_mobiglas_once_then_the_starmap(self):
        self.run_for(299)
        self.assertEqual(self.sent, [])
        self.run_for(2)
        self.assertEqual(self.sent, ["mobiglas"])
        self.run_for(800)
        self.assertEqual(self.sent, ["mobiglas"] + ["v_starmap"] * 3)
        self.assertEqual(self.k.status()["n"], 4)

    def test_never_more_than_ten_minutes_without_an_action(self):
        self.run_for(3600)
        self.assertGreaterEqual(len(self.sent), 14)     # the game drops you after 15

    def test_back_at_the_controls_starts_over(self):
        self.run_for(310)
        self.run_for(5, away=False)
        self.assertEqual(self.k.status()["n"], 0)
        self.run_for(320)
        self.assertEqual(self.sent, ["mobiglas", "mobiglas"])

    def test_off_or_no_server_sends_nothing(self):
        self.isOn = False
        self.run_for(1000)
        self.isOn, self.srv, self.away = True, None, 0
        self.run_for(1000)
        self.assertEqual(self.sent, [])

    def test_flying_with_sticks_is_not_away(self):
        for k in range(1000):
            self.frame = ship(heading=(k * 3) % 360, speed=100)
            self.run_for(1)
        self.assertEqual(self.sent, [])
        self.run_for(310)               # hands off: the ship flies straight on
        self.assertEqual(self.sent, ["mobiglas"])

    def test_parked_and_heading_wobble_is_away(self):
        for k in range(310):
            self.frame = ship(heading=359.6 if k % 2 else 0.3)
            self.run_for(1)
        self.assertEqual(self.sent, ["mobiglas"])

    def test_not_taken_is_tried_again(self):
        self.ok = False
        self.run_for(335)
        self.assertEqual(self.sent, ["mobiglas"] * 2)
        self.assertEqual((self.k.status()["err"], self.k.status()["n"]), ("FAILED", 0))
        self.ok = True
        self.run_for(40)
        self.assertEqual((self.k.status()["err"], self.k.status()["n"]), ("", 1))

    def test_actions_are_on_the_list(self):
        self.assertLessEqual(set(sc_afk.STEPS), sc_stats.SLATE_ACTIONS)

    def test_idle_reads(self):
        self.assertGreaterEqual(sc_afk.input_idle(), 0.0)


class SwitchTests(unittest.TestCase):
    def test_off_by_default(self):
        self.assertIs(sc_stats.TLM_DEFAULTS["anti_afk"], False)

    def test_switch(self):
        k = mock.Mock(status=lambda: {"on": True})
        with mock.patch.object(sc_stats, "_AFK", k), mock.patch.object(sc_stats, "save_tlm_settings", return_value={}) as save:
            self.assertEqual(sc_stats.set_anti_afk({"on": True}), {"ok": True, "afk": {"on": True}})
            save.assert_called_once_with({"anti_afk": True})
            for bad in ({}, None, {"on": 1}, []):
                self.assertFalse(sc_stats.set_anti_afk(bad)["ok"])
            save.assert_called_once()


if __name__ == "__main__":
    unittest.main()
