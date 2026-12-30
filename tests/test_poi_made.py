"""Pictures of places made from the game files: every place its own layout, nothing on a wrong row."""
import json
import os
import sys
import types
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import sc_csr_placedata as D  # noqa: E402
import sc_poi_data as poi  # noqa: E402
import sc_poi_made as made  # noqa: E402
import sc_poi_pics  # noqa: E402

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def rows():
    return [((poi.BODIES.get(k) or {"sys": k})["sys"], r) for k, t in made.tables(poi) for r in t]


class PoiMade(unittest.TestCase):
    def setUp(self):
        self.keys = made.rows(poi)

    def test_one_entry_per_place(self):
        self.assertEqual(len(self.keys), len(rows()))
        for k, t in made.tables(poi):
            self.assertEqual(len(made.NUMBERS[k]), len(t), k)

    def test_a_changed_list_shows_none(self):
        other = types.SimpleNamespace(PLACES={"Nyx I": [["A", "b", "c", 1, 2, 3]]}, SPACE={})
        self.assertEqual(made.rows(other), [])

    def test_every_picture_is_in_the_packs(self):
        with open(os.path.join(HERE, "sc_assets.json"), encoding="utf-8") as fh:
            items = json.load(fh)["items"]
        want = {k for k in self.keys if k}
        for name in ("made-480", "made-960"):
            self.assertEqual(want - set(items[name]), set(), name)

    def test_photos_come_first(self):
        for (s, r), k in zip(rows(), self.keys):
            whose = D.pic_key(s, r[0], r[2], k)[0]
            if sc_poi_pics.pic(s, r[0], r[2])[0] == "wiki" and ({r[0].lower(), f"{s}|{r[0]}".lower()} & D._photos()):
                self.assertEqual(whose, "own", r[0])
            elif k:
                self.assertEqual(whose, "made", r[0])

    def test_no_picture_for_regions_caves_and_meteorites(self):
        for (_, r), k in zip(rows(), self.keys):
            if r[2] in ("Cave", "Meteorite", "Lagrange Point", "Jump Point", "Transit Point"):
                self.assertEqual(k, "", r[0])

    def test_by_name_only_when_one_place_has_it(self):
        self.assertEqual(made.by_name("Campsite"), "")
        self.assertEqual(made.by_name(None), "")
        i = next(i for i, (_, r) in enumerate(rows()) if r[0] == "Liberated Stronghold Illyana")
        self.assertTrue(self.keys[i])
        self.assertEqual(made.by_name("liberated stronghold illyana"), self.keys[i])

    def test_a_made_picture_is_not_called_a_photo(self):
        """both cards take the words from one list, the place's own and the one of a spot"""
        import sc_csr_places
        import sc_csr_spots
        self.assertIn("PIC_CAP={2:'Similar Place',3:'Made From the Game Files'}", sc_csr_places.PLACES_JS)
        for js in (sc_csr_places.PLACES_JS, sc_csr_spots.SPOTS_JS):
            self.assertEqual(js.count("'Photo of This Place'"), 1)
            self.assertRegex(js, r"PIC_CAP\[[^;{}]*\]\]\|\|'Photo of This Place'")


if __name__ == "__main__":
    unittest.main()
