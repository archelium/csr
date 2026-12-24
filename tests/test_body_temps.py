"""Temperatures per planet and moon, learned on foot (sc_stats._slate_body_temp)."""
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_stats  # noqa: E402


def snap(body, temp, loco="ON_FOOT"):
    return {"actor": {"environment": {"external_temperature": temp}, "state": {"locomotion": loco, "location": {
        "hierarchy": [{"display_name": "X System"}, {"display_name": body}, {"display_name": "Some Outpost"}]}}}}


class BodyTempTests(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.dir = td.name
        for p in (mock.patch.object(sc_stats, "_APP_DIR", td.name),
                  mock.patch.object(sc_stats, "_SLATE_TEMPS", self.fresh())):
            p.start()
            self.addCleanup(p.stop)

    @staticmethod
    def fresh():
        return {"loaded": False, "seen": {}, "win": [], "body": None}

    def feed(self, body, temps, loco="ON_FOOT", t0=1000):
        for i, t in enumerate(temps):
            r = sc_stats._slate_body_temp(snap(body, t, loco), t0 + 2 * i)
        return r

    def test_known_body_from_the_seat(self):
        self.assertEqual(self.feed("microTech", [21.0], "SEATED"), {"body": "microTech", "min": -84, "max": 10})

    def test_unknown_body_and_station(self):
        self.assertIsNone(self.feed("Bloom", [21.0], "SEATED"))
        self.assertIsNone(self.feed("Stanton Gateway", [5.0] * 8))

    def test_learns_and_keeps(self):
        self.assertEqual(self.feed("Bloom", [18, 9, -12, -30, -31, -30, -30, -31]), {"body": "Bloom", "min": -31, "max": -30})
        with open(os.path.join(self.dir, sc_stats.SLATE_TEMPS_FILE), encoding="utf-8") as fh:
            self.assertEqual(list(json.load(fh)), ["bloom"])
        with mock.patch.object(sc_stats, "_SLATE_TEMPS", self.fresh()):
            self.assertEqual(self.feed("Bloom", [21.0], "SEATED"), {"body": "Bloom", "min": -31, "max": -30})

    def test_short_spike_and_cabin_do_not_count(self):
        self.assertIsNone(self.feed("Bloom", [21.0] * 8))
        self.assertIsNone(self.feed("Bloom", [-60, 21.0, -60, 21.0]))
        self.assertIsNone(self.feed("Bloom", [-273.15] * 8))
        self.assertEqual(self.feed("microTech", [-20, -20, -150, -20, -20, -20, -20])["min"], -84)

    def test_own_readings_widen_the_known_range(self):
        self.assertEqual(self.feed("microTech", [-95.0] * 6), {"body": "microTech", "min": -95, "max": 10})

    def test_broken_file(self):
        with open(os.path.join(self.dir, sc_stats.SLATE_TEMPS_FILE), "w", encoding="utf-8") as fh:
            fh.write("[1, 2")
        self.assertEqual(self.feed("Yela", [21.0], "SEATED")["min"], -43)


class SeatShipTests(unittest.TestCase):
    def test_vehicle_from_the_seat_name(self):
        f = sc_stats.sc_slate_ships.class_of_seat
        self.assertEqual(f("TMBL_Cyclone_SCItem_Seat_Driver_1022196342748"), "TMBL_Cyclone")
        self.assertEqual(str(f("RSI_Zeus_ES_SeatDashboard_Pilot_1")).lower(), "rsi_zeus_es")
        self.assertIsNone(f("Shop_Chair_12"))
        self.assertIsNone(f(None))


if __name__ == "__main__":
    unittest.main()
