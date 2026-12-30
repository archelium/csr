"""The position on its way from the reader to Kestrel and the Mission Plan."""
import os
import sys
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_csr_placedata  # noqa: E402
import sc_livelog  # noqa: E402
import sc_plan  # noqa: E402
import sc_stats  # noqa: E402
import sc_where  # noqa: E402

LOG = {"server": {"shard": "a", "t": 1}, "contracts": [], "loadout": {}}


class PayloadTests(unittest.TestCase):
    def payload(self, **reader):
        r = mock.Mock(pop=None, mem=None, pos=None, ground=None, rough=None, facing=None, turns=sc_where.Turns())
        r.configure_mock(**reader)
        with mock.patch.object(sc_stats, "_SHARD_READER", r), mock.patch.object(sc_stats, "_SHARD_NAMES", mock.Mock(map={})), \
                mock.patch.object(sc_livelog, "get_state", lambda *a: {**LOG, "server": dict(LOG["server"])}):
            return sc_stats.live_payload(lambda: {"snapshot": {}})

    def test_nothing_gets_rounded_away(self):
        t = time.time() - 3.25
        d = self.payload(pos={"x": 6.4689793201, "y": -3.7938044115, "z": -.0007014838, "t": t, "id": "a", "err": .001, "src": "screen"},
                         ground={"x": 153.4123, "y": -201.7741, "z": 149.0312, "t": t, "id": "a", "body": "Daymar", "err": .001, "src": "screen"})
        srv = d["log"]["server"]
        self.assertEqual((srv["pos"]["x"], srv["pos"]["y"]), (6.4689793201, -3.7938044115))
        self.assertAlmostEqual(srv["pos"]["t"], t, places=3)
        self.assertAlmostEqual(srv["pos"]["age"], 3.25, delta=.2)
        self.assertEqual({k: srv["ground"][k] for k in ("x", "body", "err", "src")}, {"x": 153.4123, "body": "Daymar", "err": .001, "src": "screen"})

    def test_the_look_direction_goes_along(self):
        t = time.time() - 1
        ground = {"x": 1, "y": 2, "z": 3, "t": t, "id": "a", "body": "Nyx I", "err": .001, "src": "screen"}
        look = {"head": 221.6, "down": 22.4, "t": t, "id": "a", "body": "Nyx I"}
        self.assertEqual(self.payload(ground=ground, facing=look)["log"]["server"]["look"]["head"], 221.6)
        self.assertNotIn("look", self.payload(ground=ground, facing=dict(look, id="b"))["log"]["server"])     # another server

    def test_measured_turns_go_along(self):
        turns = sc_where.Turns()
        turns.map["Daymar"] = (40.0, 1000.0)
        self.assertEqual(self.payload(turns=turns)["turns"], {**{n: list(v) for n, v in sc_where.TURN.items()}, "Daymar": [40.0, 1000.0]})

    def test_another_server(self):
        self.assertNotIn("pos", self.payload(pos={"x": 1, "y": 1, "z": 1, "t": 9, "id": "b", "err": 1, "src": "screen"})["log"]["server"])


class NearTests(unittest.TestCase):
    def test_bodies_the_game_names(self):
        live = lambda: {"snapshot": {"actor": {"state": {"location": {"hierarchy": [      # noqa: E731
            {"display_name": "Stanton System"}, {"display_name": "Crusader"}, {"display_name": "Daymar"}, {"display_name": "Eager Flats"}]}}}}}
        self.assertEqual(sc_stats._bodies_near(live), ["Daymar", "Crusader"])       # the innermost first
        self.assertEqual(sc_stats._bodies_near(lambda: None), [])


class SettingTests(unittest.TestCase):
    def test_off_by_default(self):
        self.assertIs(sc_stats.TLM_DEFAULTS["read_clip"], False)
        self.assertEqual(sc_stats.validate_tlm_settings({"read_clip": True}), (True, {"read_clip": True}))
        self.assertFalse(sc_stats.validate_tlm_settings({"read_clip": "yes"})[0])

    def test_kestrel_can_switch_it_on(self):
        with mock.patch.object(sc_stats, "save_tlm_settings", return_value={}) as save:
            self.assertEqual(sc_stats.set_read_clip({"on": True}), {"ok": True, "clip": True})
            save.assert_called_once_with({"read_clip": True})
            for bad in (None, {}, {"on": "yes"}, {"on": 1}):
                self.assertFalse(sc_stats.set_read_clip(bad)["ok"])
            save.assert_called_once()


class PlanTests(unittest.TestCase):
    def test_start_on_any_planet(self):
        cat, g = sc_plan.load_catalog(), {"x": 153.4123, "y": -201.7741, "z": 149.0312, "t": 100, "id": "a", "body": "Daymar", "err": .001}
        got = sc_csr_placedata.here(mock.Mock(ground=g, pos=None), {"shard": "a"}, cat, 105)
        self.assertEqual((got["body"], got["sys"], [round(v, 1) for v in got["xyz"]]), ("Daymar", "stanton", [153412.3, -201774.1, 149031.2]))
        self.assertIsNone(sc_csr_placedata.here(mock.Mock(ground=g, pos=None), {"shard": "b"}, cat, 105))


class SpotTests(unittest.TestCase):
    def spots(self, *names):
        return sc_stats._spots_near(lambda: {"snapshot": {"actor": {"state": {"location": {"hierarchy": [{"display_name": n} for n in names]}}}}})

    def test_a_gateway_has_its_place_in_each_system(self):
        self.assertAlmostEqual(self.spots("Nyx System", "Nyx", "Stanton Gateway")[0][1], -23.3827, 3)
        self.assertAlmostEqual(self.spots("Pyro System", "Pyro", "Stanton Gateway")[0][1], 37.4357, 3)
        self.assertEqual(self.spots("Nyx System", "Nyx I"), [tuple(sc_stats.sc_where.BODIES["Nyx I"]["c"])])
        self.assertEqual((self.spots("Stanton Gateway"), self.spots()), ([], []))


class PaceTests(unittest.TestCase):
    def pace(self, actor, speed=None, state="live"):
        v = {"state": {"flight": {"instruments": {"speed": speed}}}} if speed is not None else None
        return sc_stats._pace(lambda: {"state": state, "snapshot": {"actor": {"state": actor}, "vehicle": v}})

    def test_pace(self):
        self.assertEqual(self.pace({"locomotion": "ON_FOOT"}), sc_stats.sc_screen.FOOT_KMS)
        self.assertAlmostEqual(self.pace({"locomotion": "SEATED", "seat_name": "x"}, 200.0), .5)
        self.assertIsNone(self.pace({"locomotion": "SEATED", "seat_name": "x"}))       # a Cyclone sends no speed
        self.assertIsNone(self.pace({"locomotion": "ON_FOOT"}, state="idle"))
        self.assertIsNone(sc_stats._pace(lambda: None))


if __name__ == "__main__":
    unittest.main()
