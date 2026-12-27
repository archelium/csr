import json
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import sc_csr_pages2  # noqa: E402
import sc_stats  # noqa: E402

TOOLS = "https://media.starcitizen.tools"


class PackImagesTests(unittest.TestCase):
    def test_each_picture_is_stored_once(self):
        img = "data:image/jpeg;base64," + "A" * 400
        data = {"cards": {"all": {"ships": [{"img": img}]}, "4.10": {"ships": [{"img": img}]}},
                "note": "data:image/x;short"}
        packed = sc_stats._pack_images(data)
        self.assertEqual(packed["ART"], [img])
        tag = sc_stats._ART_TAG + "0"
        self.assertEqual(packed["cards"]["all"]["ships"][0]["img"], tag)
        self.assertEqual(packed["cards"]["4.10"]["ships"][0]["img"], tag)
        self.assertEqual(packed["note"], "data:image/x;short")     # too short to be a picture

    def test_no_pictures_no_store(self):
        self.assertNotIn("ART", sc_stats._pack_images({"a": 1}))

    def test_tag_survives_json(self):
        img = "data:image/png;base64," + "B" * 300
        s = json.dumps(sc_stats._pack_images({"x": img}))
        self.assertIn("\\u0001art:0", s)


class PicsTests(unittest.TestCase):
    """The class every ship and item picture goes by."""
    VIEW = {"ships_top": [["Asgard", 3]], "death_ships": [["Nobody Knows", 1]], "weapons_top": [["Gallant Rifle", 9, False]],
            "ship_kills": {"top": [["Blade", 2]], "lost": [{"ship": "M80"}]}, "haul": {"com": [["Waste", 7]]},
            "top_items": [["Reclaimer", 5, 1]], "legacy": {"pu": {"top_weapons_ship": [["M7A Cannon", 4]]}, "ac": None}}

    def test_every_list_is_read(self):
        ships, items = sc_csr_pages2._named(self.VIEW)
        self.assertEqual(ships, ["Asgard", "Nobody Knows", "Blade", "M80", "Reclaimer"])
        self.assertEqual(items, ["Gallant Rifle", "Waste", "M7A Cannon", "Reclaimer"])

    def test_a_class_with_a_picture_wins_and_unknown_names_are_left_out(self):
        core = mock.Mock()
        core.SHIPS.ok, core.ITEMS.ok = True, True
        core.SHIPS.display.side_effect = lambda c: {"anvl_asgard": ("Asgard", "", {})}.get(c)
        core.ITEMS.idx = {"klwe_rifle": "Gallant Rifle", "klwe_rifle_black": "Gallant Rifle", "crate_waste": "Waste"}
        data = {"ch": {"LIVE": {"acct": {"a": {"career": self.VIEW, "patches": {}, "eras": {},
                                               "csr": {"ships": {"list": [{"n": "M80", "c": "ORIG_m80"}]}}}}}}}
        with mock.patch.object(sc_csr_pages2, "_pic_keys", lambda k: {"klwe_rifle_black"}):
            got = sc_csr_pages2.pics(core, data)
        self.assertEqual(got["item"], {"Gallant Rifle": "klwe_rifle_black", "Waste": "crate_waste"})
        self.assertEqual(got["ship"], {"Asgard": "anvl_asgard", "M80": "ORIG_m80", "Blade": "vncl_blade", "Reclaimer": "aegs_reclaimer"})     # the last two by their words

    def test_no_packs_still_gives_the_plain_class(self):
        self.assertEqual(sc_csr_pages2._best(["a_long_one", "a"], set()), "a")


if __name__ == "__main__":
    unittest.main()
