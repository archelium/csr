"""Ships the RSI matrix doesn't list yet are named from the game files (sc_ships_game.json)."""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_names  # noqa: E402

MATRIX = [{"name": "M50", "man": "Origin Jumpworks", "code": "ORIG", "url": "", "size": "small",
           "type": "competition", "focus": "Racing", "img_small": "", "img_large": "x"}]


class GameShipTests(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        path = os.path.join(td.name, "matrix.json")
        with open(path, "w", encoding="utf-8") as fh:
            json.dump({"fetched": "2026-12-22", "ships": MATRIX}, fh)
        self.idx = sc_names.ShipIndex(cache=path)
        self.assertTrue(self.idx.load(allow_fetch=False))

    def test_m60_named_from_the_game(self):
        name, man, rec = self.idx.display("ORIG_M60")
        self.assertEqual((name, man, rec["focus"]), ("M60", "Origin Jumpworks", "Light Fighter"))
        self.assertIs(self.idx.record_by_name("M60"), rec)

    def test_matrix_still_wins(self):
        self.assertEqual(self.idx.display("ORIG_M50")[0], "M50")
        self.assertNotIn("game", self.idx.match("ORIG_M50"))

    def test_unknown_class_keeps_the_old_fallback(self):
        self.assertEqual(self.idx.display("ORIG_Nothing_Here")[0], "ORIG Nothing Here")

    def test_wiki_titles(self):
        self.assertEqual(self.idx.wiki_title("M60"), "M60")
        self.assertEqual(self.idx.wiki_title("Carrack w/C8X"), "Carrack")      # matrix edition name
        self.assertEqual(self.idx.wiki_title("Mercury"), "Mercury Star Runner")  # disambiguation page
        self.assertEqual(self.idx.wiki_title("Corsair PYAM Exec"), "Corsair")  # game variant
        self.assertEqual(self.idx.wiki_title("Gladius"), "Gladius")
        self.assertEqual(self.idx.wiki_map()["Corsair PYAM Exec"], "Corsair")


if __name__ == "__main__":
    unittest.main()
