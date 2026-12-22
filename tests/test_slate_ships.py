"""Ship data for the Kestrel slate: one ship at a time, from the generated sc_slate_ships module."""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_slate_ships  # noqa: E402


class ShipDataTests(unittest.TestCase):
    def test_perseus_turrets(self):
        p = sc_slate_ships.ship_payload("RSI_Perseus")
        top = next(t for t in p["turrets"] if t[0] == "hardpoint_turret_manned_top")
        self.assertEqual([g[0] for g in top[6]].count("RSI Medusa Cannon"), 2)
        self.assertEqual(len(top[6]), 4)
        rt = next(t for t in p["turrets"] if t[0] == "hardpoint_turret_remote_top")
        self.assertEqual(rt[7], "both")

    def test_speeds_and_shape(self):
        p = sc_slate_ships.ship_payload("aegs_gladius")
        self.assertEqual(len(p["speeds"]), 3)
        self.assertGreater(len(p["shape"][2]), 10)

    def test_apollo_tier_speeds(self):
        self.assertEqual(sc_slate_ships.ship_payload("RSI_Apollo_Medivac_Tier_2")["speeds"],
                         sc_slate_ships.ship_payload("RSI_Apollo_Medivac")["speeds"])

    def test_eject_from_game_records(self):
        # the seat record's ejection block (SCItemSeatEjectParams) adds seats scunpacked misses
        seats = {x[0]: x[3] for x in sc_slate_ships.ship_payload("ANVL_Hornet_F7CM_Mk2")["seats"]}
        self.assertTrue(seats["hardpoint_seat_pilot"])

    def test_no_eject_from_a_leftover_handle(self):
        # the Galaxy's seats carry an "ejection" interaction but no ejection block: no eject in game
        for cls in ("RSI_Galaxy", "DRAK_Marauder"):
            seats = {x[0]: x[3] for x in sc_slate_ships.ship_payload(cls)["seats"]}
            self.assertFalse(seats["hardpoint_seat_pilot"], cls)

    def test_eject_keeps_scunpacked_seats(self):
        seats = {x[0]: x[3] for x in sc_slate_ships.ship_payload("AEGS_Gladius")["seats"]}
        self.assertTrue(seats["hardpoint_seat_pilot"])

    def test_unknown(self):
        self.assertIsNone(sc_slate_ships.ship_payload("NOPE_Ship"))
        self.assertIsNone(sc_slate_ships.ship_payload(""))
        self.assertIsNone(sc_slate_ships.ship_payload(None))

    def test_payload_keys(self):
        p = sc_slate_ships.ship_payload("RSI_Perseus")
        for k in ("class", "name", "short", "seats", "turrets", "pilotGuns", "pilotTurrets",
                  "shape", "dims", "speeds", "sys", "missiles"):
            self.assertIn(k, p)

    def test_caterpillar_pilot_seat(self):
        # the pilot sits in the Command Module: its seats ride on the Caterpillar row
        for cls in ("DRAK_Caterpillar", "DRAK_Caterpillar_Pirate"):
            p = sc_slate_ships.ship_payload(cls)
            self.assertIn(["hardpoint_seat_pilot", "Helmsman"], [s[:2] for s in p["seats"]], cls)
            self.assertEqual(p["kind"], "space")

    def test_new_5_0_ships(self):
        for cls in ("ORIG_m60", "MISC_Raptor"):
            p = sc_slate_ships.ship_payload(cls)
            self.assertTrue(p["seats"], cls)
            self.assertEqual(len(p["dims"]), 5, cls)
            self.assertGreater(p["dims"][0], 0, cls)
        m60 = sc_slate_ships.ship_payload("ORIG_m60")
        self.assertEqual(m60["seats"][0][1], "Helmsman")
        self.assertTrue(m60["seats"][0][3])  # the seat record has an ejection block
        self.assertEqual(len(m60["speeds"]), 3)

    def test_kind(self):
        self.assertEqual(sc_slate_ships.ship_payload("ORIG_X1")["kind"], "gravlev")
        self.assertEqual(sc_slate_ships.ship_payload("DRAK_Dragonfly")["kind"], "gravlev")
        cyc = sc_slate_ships.ship_payload("TMBL_Cyclone")
        self.assertEqual(cyc["kind"], "ground")
        self.assertIsNone(cyc["speeds"])
        self.assertGreater(cyc["topSpeed"], 0)
        for cls in ("AEGS_Gladius", "DRAK_Corsair", "RSI_Galaxy", "RSI_Perseus"):
            self.assertEqual(sc_slate_ships.ship_payload(cls)["kind"], "space", cls)

    def test_every_row_has_a_kind(self):
        kinds = {v.get("kind") for v in json.loads(sc_slate_ships.SHIPS_JSON).values()}
        self.assertEqual(kinds, {"space", "gravlev", "ground"})

    def test_lookup_ignores_case(self):
        for a, b in (("ORIG_M60", "ORIG_m60"), ("misc_raptor", "MISC_Raptor"), ("cnou_hoverquad", "CNOU_HoverQuad"),
                     ("AEGS_GLADIUS", "AEGS_Gladius")):
            p = sc_slate_ships.ship_payload(a)
            self.assertIsNotNone(p, a)
            self.assertEqual(p["class"], b)

    def test_module_size(self):
        self.assertLess(len(sc_slate_ships.SHIPS_JSON), 1_200_000)


if __name__ == "__main__":
    unittest.main()
