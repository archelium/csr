"""Power pips by key press: which keys, in which order, and never outside the game. Nothing here sends a real key."""
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_keys as K  # noqa: E402
import sc_stats  # noqa: E402

F5, F6, F7, F8, ALT = 63, 64, 65, 66, 56


class KeyTests(unittest.TestCase):
    def setUp(self):
        self.sent, self.slept, self.in_front, self.brought = [], [], [True] * 99, []
        self.k = K.Keys(front=lambda: self.in_front.pop(0), send=lambda c, up: self.sent.append((c, up)) or True, sleep=self.slept.append,
                        bring=lambda: self.brought.append(1) or True)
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

    def test_a_tap_on_the_same_pc_gives_the_game_the_front_back(self):
        """a browser on the gaming PC, or a touch screen on it: the tap itself put the browser in front"""
        self.in_front[:0] = [False]
        self.assertTrue(self.k.run({"reset": 1}, self.dir, here=True)["ok"])
        self.assertEqual((len(self.brought), self.downs()), (1, [F8]))
        self.assertTrue(self.k.run({"reset": 1}, self.dir, here=True)["ok"])             # in front already
        self.in_front[:0] = [False]
        self.assertEqual(self.k.run({"reset": 1}, self.dir)["status"], "NOT_IN_FRONT")   # a tablet never moves windows
        self.k.bring = lambda: False
        self.in_front[:0] = [False, False]
        self.assertEqual(self.k.run({"reset": 1}, self.dir, here=True), {"ok": False, "status": "NOT_IN_FRONT", "part": False})
        self.assertEqual((len(self.brought), self.downs()), (1, [F8, F8]))

    def test_same_pc(self):
        import types
        h = lambda c, me: types.SimpleNamespace(client_address=(c, 5), connection=types.SimpleNamespace(getsockname=lambda: (me, 7890)))      # noqa: E731
        self.assertEqual([sc_stats._same_pc(h(*q)) for q in (("127.0.0.1", "127.0.0.1"), ("192.0.2.5", "192.0.2.5"), ("192.0.2.9", "192.0.2.5"))], [True, True, False])
        self.assertFalse(sc_stats._same_pc(types.SimpleNamespace()))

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


class PipsTests(unittest.TestCase):
    """The switch, the presets on the PC and the bars."""

    def setUp(self):
        self.cfg, self.ran, self.answer = {"power_keys": True}, [], {"ok": True, "status": "OK"}
        keys = mock.Mock(run=lambda body, d, here=False: self.ran.append((body, d)) or self.answer)
        self.p = K.Pips(lambda: self.cfg, lambda ch: self.cfg.update(ch) or self.cfg, lambda: ("LIVE", "C:/x"), keys)

    def test_off_by_default_and_sends_nothing(self):
        self.assertIs(sc_stats.TLM_DEFAULTS["power_keys"], True)
        self.cfg["power_keys"] = False
        self.assertEqual(self.p.do({"preset": 0})["status"], "OFF")
        self.assertEqual(self.ran, [])

    def test_setting_must_be_a_bool(self):
        self.assertEqual(sc_stats.validate_tlm_settings({"power_keys": True}), (True, {"power_keys": True}))
        self.assertFalse(sc_stats.validate_tlm_settings({"power_keys": 1})[0])

    def test_no_game(self):
        self.p.channel = lambda: None
        self.assertEqual(self.p.do({"reset": 1})["status"], "NO_GAME")
        self.assertEqual(self.ran, [])

    def test_bars_only_after_a_known_start(self):
        self.assertIsNone(self.p.do({"group": "weapons", "op": "up"})["pips"]["last"])
        self.assertEqual(self.p.do({"reset": 1})["pips"]["last"], {"weapons": 0, "engine": 0, "shields": 0})
        self.assertEqual(self.p.do({"group": "weapons", "op": "up"})["pips"]["last"]["weapons"], 1)
        self.assertEqual(self.p.do({"group": "engine", "op": "min"})["pips"]["last"]["engine"], "min")
        self.assertEqual(self.p.do({"group": "engine", "op": "down"})["pips"]["last"]["engine"], "min")
        self.assertIsNone(self.p.do({"group": "engine", "op": "up"})["pips"]["last"]["engine"])      # one over the lowest: how far from the reset?
        self.assertIsNone(self.p.do({"group": "engine", "op": "up"})["pips"]["last"]["engine"])
        self.assertEqual(self.p.do({"group": "engine", "op": "max"})["pips"]["last"]["engine"], "max")
        self.assertEqual(self.p.do({"reset": 1})["pips"]["last"]["engine"], 0)

    def test_preset_is_lit_until_something_else_is_sent(self):
        r = self.p.do({"preset": 0})["pips"]
        self.assertEqual((r["preset"], r["last"]), (0, {"weapons": "max", "engine": 0, "shields": 1}))
        self.assertEqual(self.ran, [({"preset": {"weapons": "max", "engine": 0, "shields": 1}}, "C:/x")])
        self.assertIsNone(self.p.do({"group": "shields", "op": "up"})["pips"]["preset"])

    def test_another_ship_forgets(self):
        snap = lambda c: {"vehicle": {"state": {"class_name": c}}}      # noqa: E731
        self.p.state(snap("A"))
        self.p.do({"preset": 1})
        self.assertEqual(self.p.state(snap("A"))["preset"], 1)
        self.assertEqual(self.p.state({})["preset"], 1)
        self.assertIsNone(self.p.state(snap("B"))["last"])

    def test_stopped_halfway_forgets_refused_does_not(self):
        self.p.do({"preset": 1})
        self.answer = {"ok": False, "status": "NOT_IN_FRONT", "part": False}
        self.assertEqual(self.p.do({"preset": 2})["pips"]["preset"], 1)
        self.answer = {"ok": False, "status": "NOT_IN_FRONT", "part": True}
        self.assertIsNone(self.p.do({"preset": 2})["pips"]["last"])

    def test_save_works_while_switched_off(self):
        self.cfg["power_keys"] = False
        r = self.p.do({"save": 3, "to": {"name": "  brawl <b>!", "weapons": 3, "engine": "min", "shields": -3}})
        self.assertTrue(r["ok"])
        self.assertEqual(r["pips"]["presets"][3], {"name": "BRAWL B", "weapons": 3, "engine": "min", "shields": -3})
        self.assertEqual(self.ran, [])

    def test_bad_bodies(self):
        good = {"name": "A", "weapons": 0, "engine": 0, "shields": 0}
        for bad in (None, [], {}, {"preset": 4}, {"preset": True}, {"preset": {"weapons": 1}}, {"group": "coolers", "op": "up"},
                    {"group": "weapons", "op": "off"}, {"save": 9, "to": good}, {"save": 0, "to": {**good, "weapons": 4}},
                    {"save": 0, "to": {**good, "name": "<>"}}, {"save": 0}):
            self.assertEqual(self.p.do(bad)["status"], "NOT_ALLOWED", bad)
        self.assertEqual(self.ran, [])
        self.assertNotIn("pip_presets", self.cfg)

    def test_broken_saved_presets_are_the_defaults(self):
        self.cfg["pip_presets"] = [{"name": "X"}, 5]
        self.assertEqual(self.p.state()["presets"], K.PRESETS)


if __name__ == "__main__":
    unittest.main()
