"""The console run with a stand-in for SendInput: no key ever leaves this test."""
import os
import sys
import tempfile
import threading
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_console as C  # noqa: E402


class Game:
    """front and held: what the checks answer, by the number of steps done so far. echo: what the game writes after Enter."""

    def __init__(self, front=lambda n: True, held=lambda t: False, echo=b"<t>     r_DisplayInfo = 1 []\n", takes=True, log=True):
        self.did, self.t, self.lock, self.echo, self.takes = [], 0.0, threading.Lock(), echo, takes
        fd, self.path = tempfile.mkstemp()
        os.write(fd, b"<old>     r_DisplayInfo = 1 []\n")
        os.close(fd)
        self.c = C.Console(lambda: front(len(self.did)), self.lock, lambda: self.path if log else None, self.send, self.text,
                           lambda: held(self.t), self.sleep, lambda: self.t)

    def sleep(self, s):
        self.t += s

    def send(self, code, up):
        self.did.append(("up" if up else "down", code))
        if code == C.ENTER and up and self.echo:
            with open(self.path, "ab") as fh:
                fh.write(self.echo)
        return self.takes

    def text(self, s):
        self.did.append(("text", s))
        return self.takes

    def run(self, level=1):
        try:
            return self.c.run(level)
        finally:
            os.unlink(self.path)


KEY = lambda c: [("down", c), ("up", c)]        # noqa: E731
FULL = KEY(C.CONSOLE) + [("text", "r_displayinfo 1")] + KEY(C.ENTER) + KEY(C.CONSOLE)


class ConsoleTests(unittest.TestCase):
    def test_one_run_and_the_games_own_answer(self):
        g = Game()
        self.assertEqual(g.run(), {"ok": True, "status": "OK"})
        self.assertEqual(g.did, FULL)
        self.assertLess(g.t, .6)
        g = Game(echo=b"r_DisplayInfo = 0 []\n")
        self.assertEqual(g.run(0), {"ok": True, "status": "OK"})
        self.assertIn(("text", "r_displayinfo 0"), g.did)

    def test_no_line_or_another_level_is_no_success(self):
        for echo in (b"", b"r_DisplayInfo = 0 []\n"):
            self.assertEqual(Game(echo=echo).run(), {"ok": False, "status": "NO_EFFECT"})
        self.assertEqual(Game(log=False).run(), {"ok": True, "status": "SENT"})

    def test_only_these_levels(self):
        for bad in (2, 3, 5, -1, "1", None, True, "1; quit", [1]):
            g = Game()
            self.assertEqual(g.run(bad), {"ok": False, "status": "NOT_ALLOWED"})
            self.assertEqual(g.did, [])

    def test_another_window_gets_nothing(self):
        g = Game(front=lambda n: False)
        self.assertEqual(g.run(), {"ok": False, "status": "NOT_IN_FRONT"})
        self.assertEqual(g.did, [])
        for cut in (2, 3, 5):               # after the console key, the text, Enter
            g = Game(front=lambda n: n < cut)
            self.assertEqual(g.run(), {"ok": False, "status": "NOT_IN_FRONT", "open": True})
            self.assertEqual(g.did, FULL[:cut])

    def test_held_keys(self):
        g = Game(held=lambda t: t < .5)
        self.assertEqual(g.run()["status"], "OK")       # let go in time
        g = Game(held=lambda t: True)
        self.assertEqual((g.run()["status"], g.did), ("KEYS_HELD", []))
        g = Game(held=lambda t: t > .1)                 # pressed while the console opens: closed again, nothing typed
        self.assertEqual((g.run()["status"], g.did), ("KEYS_HELD", KEY(C.CONSOLE) * 2))

    def test_one_at_a_time_and_every_key_comes_up(self):
        g = Game()
        g.lock.acquire()
        self.assertEqual((g.run()["status"], g.did), ("BUSY", []))
        g = Game(takes=False)
        self.assertEqual((g.run()["status"], g.did), ("ERROR", KEY(C.CONSOLE)))
        self.assertFalse(g.lock.locked())


class RouteTests(unittest.TestCase):
    def test_the_switch_of_the_power_keys_counts(self):
        import sc_stats
        from unittest import mock
        with mock.patch.object(sc_stats, "_CONSOLE") as con, mock.patch.object(sc_stats, "tlm_settings", lambda: {"power_keys": False}):
            self.assertEqual(sc_stats.display_press({"level": 1}), {"ok": False, "status": "OFF"})
            con.run.assert_not_called()
        with mock.patch.object(sc_stats, "_CONSOLE") as con, mock.patch.object(sc_stats, "tlm_settings", lambda: {"power_keys": True}):
            sc_stats.display_press({"level": 1})
            sc_stats.display_press("x")
            self.assertEqual([c.args for c in con.run.call_args_list], [(1,), (None,)])


if __name__ == "__main__":
    unittest.main()
