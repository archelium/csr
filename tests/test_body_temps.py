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

    def test_vehicle_from_the_voice_channel(self):
        """LIVE 2026-12-25: the MFC's seat is GRIN_MXC_..., the log says which one you boarded"""
        import sc_livelog
        st = sc_livelog.LogState()
        for n, name in enumerate(("RSI Galaxy", "Greycat MFC")):
            st.feed("<2026-12-25T09:27:42.345Z> [Notice] <SHUDEvent_OnNotification> Added notification \"You have joined channel '%s : Pilot_A'." % name)
            st.feed('<2026-12-25T09:27:42.345Z> : " [%d] to queue. New queue size: 1, MissionId: [0], ObjectiveId: []' % (24 + n))
        ch = st.state()["channels"]
        self.assertEqual(ch, ["RSI Galaxy", "Greycat MFC"])
        snap = lambda seat: {"actor": {"state": {"locomotion": "SEATED", "seat_name": seat}}}
        f = sc_stats._slate_seat_ship
        self.assertEqual(f(snap("GRIN_MXC_SCItem_SeatDashboard_Pilot_1026347785858"), ch), "GRIN_MFC")
        self.assertIsNone(f(snap("GRIN_MXC_SCItem_SeatDashboard_Pilot_1"), ["RSI Galaxy"]))
        self.assertIsNone(f(snap("Shop_Chair_12"), ch))

    def test_variants_that_share_a_seat(self):
        # LIVE 5.0.205 (2026-12-26): the Auxilia sits you in ANVL_Spartan_SCItem_Seat_Driver and sends no vehicle block
        f = lambda seat, ch: sc_stats._slate_seat_ship({"actor": {"state": {"locomotion": "SEATED", "seat_name": seat}}}, ch)
        spartan, cyclone = "ANVL_Spartan_SCItem_Seat_Driver_1028833352281", "TMBL_Cyclone_SCItem_Seat_Driver_1"
        self.assertEqual(f(spartan, ["Anvil HM6 Auxilia"]), "ANVL_Auxilia")
        self.assertEqual(f(spartan, []), "ANVL_Spartan")
        self.assertEqual(f(spartan, ["Anvil HM6 Auxilia", "Anvil HM6 Spartan"]), "ANVL_Spartan")     # the newest
        self.assertEqual(f(spartan, ["Anvil Carrack"]), "ANVL_Spartan")     # parked inside another Anvil ship
        self.assertEqual(f(spartan, ["Anvil HM6 Auxilia", "Anvil Carrack"]), "ANVL_Auxilia")
        self.assertEqual(f(cyclone, ["Tumbril Cyclone RN"]), "TMBL_Cyclone_RN")
        self.assertEqual(f(cyclone, ["Tumbril Nova"]), "TMBL_Cyclone")


if __name__ == "__main__":
    unittest.main()
