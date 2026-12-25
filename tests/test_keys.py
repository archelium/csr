"""Power pips by key press: which keys, in which order, and never outside the game. Nothing here sends a real key."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_keys as K  # noqa: E402

F5, F6, F7, F8, ALT = 63, 64, 65, 66, 56


class KeyTests(unittest.TestCase):
    def setUp(self):
        self.sent, self.slept, self.in_front = [], [], [True] * 99
        self.k = K.Keys(front=lambda: self.in_front.pop(0), send=lambda c, up: self.sent.append((c, up)) or True, sleep=self.slept.append)
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.dir = td.name

    def bind(self, *rows):
        p = os.path.join(self.dir, "user", "client", "0", "Profiles", "default")
        os.makedirs(p)
        with open(os.path.join(p, "actionmaps.xml"), "w", encoding="utf-8") as fh:
            fh.write('<ActionMaps><ActionProfiles><actionmap name="x">%s</actionmap></ActionProfiles></ActionMaps>' % "".join(
                '<action name="v_engineering_assignment_%s"><rebind input="%s"/></action>' % r for r in rows))

    def downs(self):
        return [c for c, up in self.sent if not up]

    def test_one_more_and_one_less(self):
        self.assertTrue(self.k.run({"group": "weapons", "op": "up"}, self.dir)["ok"])
        self.assertEqual(self.sent, [(F5, False), (F5, True)])
        self.sent.clear()
        self.k.run({"group": "shields", "op": "down"}, self.dir)
        self.assertEqual(self.sent, [(ALT, False), (F7, False), (F7, True), (ALT, True)])

    def test_max_is_held(self):
        self.k.run({"group": "engine", "op": "max"}, self.dir)
        self.assertEqual(self.downs(), [F6])
        self.assertIn(K.HOLD_S, self.slept)

    def test_preset_starts_from_reset_and_ends_with_max(self):
        self.k.run({"preset": {"weapons": "max", "shields": 2, "engine": -1}}, self.dir)
        self.assertEqual(self.downs(), [F8, ALT, F6, F7, F7, F5])
        self.assertEqual(sorted(c for c, up in self.sent if up), sorted(self.downs()))

    def test_only_into_the_game(self):
        self.in_front = [False]
        self.assertEqual(self.k.run({"reset": 1}, self.dir)["status"], "NOT_IN_FRONT")
        self.assertEqual(self.sent, [])
        self.in_front = [True, True, False]
        self.assertEqual(self.k.run({"preset": {"weapons": 3}}, self.dir)["status"], "NOT_IN_FRONT")
        self.assertEqual(self.downs(), [F8, F5])
        self.assertEqual(len(self.sent), 4)     # let go of both

    def test_refuses_anything_else(self):
        for b in (None, {}, {"group": "cooler", "op": "up"}, {"group": "weapons", "op": "f4"}, {"preset": {"weapons": 99}},
                  {"preset": {"weapons": True}}, {"preset": {"x": 1}}, {"preset": []}, {"action": "v_eject"}):
            self.assertEqual(self.k.run(b, self.dir)["status"], "NOT_ALLOWED", b)
        self.assertEqual(self.sent, [])

    def test_own_keybinds(self):
        self.bind(("weapons_increase", "kb1_ralt+np_7"), ("engine_increase", "js1_button3"), ("shields_increase", "kb1_ "))
        self.k.run({"group": "weapons", "op": "up"}, self.dir)
        self.assertEqual(self.downs(), [0xE038, 71])
        self.sent.clear()
        self.assertTrue(self.k.run({"group": "engine", "op": "up"}, self.dir)["ok"])     # a stick button leaves the default key
        self.assertEqual(self.downs(), [F6])
        self.assertEqual(self.k.run({"group": "shields", "op": "up"}, self.dir)["status"], "NO_KEY")     # cleared by the player

    def test_one_at_a_time(self):
        self.k.busy.acquire()
        self.assertEqual(self.k.run({"reset": 1}, self.dir)["status"], "BUSY")


if __name__ == "__main__":
    unittest.main()
