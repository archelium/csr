"""Item makers from the game files, and the wiki search for guns the wiki types differently."""
import importlib.util
import os
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import sc_names  # noqa: E402
import sc_stats  # noqa: E402

_spec = importlib.util.spec_from_file_location("build_item_names_game",
                                               os.path.join(HERE, "tools", "build_item_names_game.py"))
builder = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(builder)

ASD = "055fe7c5-2e02-4e3a-aacb-f289563fabbd"
UNKN = "11111111-2222-3333-4444-555555555555"


def _write(root, rel, text):
    p = os.path.join(root, *rel.split("/"))
    os.makedirs(os.path.dirname(p), exist_ok=True)
    with open(p, "w", encoding="utf-8") as fh:
        fh.write(text)


class BuilderTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        root = self.tmp.name
        rec = "libs/foundry/records/"
        _write(root, rec + "scitemmanufacturer/asd.xml",
               f'<SCItemManufacturer.ASD Code="ASD" __type="SCItemManufacturer" __ref="{ASD}">\n'
               '  <Localization Name="@manufacturer_NameASAD" ShortName="@LOC_EMPTY" />\n'
               '</SCItemManufacturer.ASD>')
        _write(root, rec + "scitemmanufacturer/unkn.xml",
               f'<SCItemManufacturer.UNKN Code="UNKN" __type="SCItemManufacturer" __ref="{UNKN}">\n'
               '  <Localization Name="@manufacturer_NameUNKN" />\n</SCItemManufacturer.UNKN>')
        _write(root, rec + "entities/scitem/weapons/asad_rifle_energy_01.xml",
               '<E><Localization Name="@item_NameASAD_Rifle" />'
               f'<AttachDef Type="WeaponPersonal" Manufacturer="{ASD}" /></E>')
        _write(root, rec + "entities/scitem/weapons/none_gun_01.xml",
               f'<E><Localization Name="@item_NameNone" /><AttachDef Manufacturer="{UNKN}" /></E>')
        self.ini = os.path.join(root, "global.ini")
        with open(self.ini, "w", encoding="utf-8") as fh:
            fh.write("manufacturer_NameASAD,P=PH Associated Science and Development\n"
                     "manufacturer_NameUNKN=Unknown\n"
                     "item_NameASAD_Rifle=Model-K2 Rifle\nitem_NameNone=Mystery Gun\n")

    def tearDown(self):
        self.tmp.cleanup()

    def test_item_maker_from_its_manufacturer_record(self):
        makers = {}
        names = builder.build(self.tmp.name, self.ini, makers)
        self.assertEqual(names["asad_rifle_energy_01"], "Model-K2 Rifle")
        self.assertEqual(makers["asad_rifle_energy_01"], ("ASD", "Associated Science and Development"))

    def test_unknown_maker_is_left_out(self):
        makers = {}
        names = builder.build(self.tmp.name, self.ini, makers)
        self.assertIn("none_gun_01", names)
        self.assertNotIn("none_gun_01", makers)

    def test_names_only_without_makers(self):
        self.assertEqual(builder.build(self.tmp.name, self.ini)["asad_rifle_energy_01"], "Model-K2 Rifle")

    def test_wiki_spelling_wins(self):
        makers = {"a": ("MIS", "Musashi Industrial & Starflight Concern"),
                  "b": ("MIS", "Musashi Industrial & Starflight Concern"),
                  "c": ("MIS", "x"), "d": ("GEN", "Consumable")}
        meta = {"a": ["", "", "Musashi Industrial and Starflight Concern"],
                "b": ["", "", "Musashi Industrial and Starflight Concern"],
                "c": ["", "", "Other"], "d": ["", "", "Consumable"]}
        self.assertEqual(builder.wiki_spelling(makers, meta),
                         {"MIS": "Musashi Industrial and Starflight Concern"})


class GameMakerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.idx = sc_names.ItemIndex()
        cls.idx.load(allow_fetch=False)

    def test_model_k2_is_asd(self):
        self.assertEqual(self.idx.maker_code("asad_rifle_energy_01"), "ASD")
        self.assertEqual(self.idx.maker("asad_rifle_energy_01"), "Associated Sciences & Development")

    def test_skin_takes_its_base_gun_maker(self):
        self.assertEqual(self.idx.maker("asad_rifle_energy_01_tint01"), "Associated Sciences & Development")

    def test_unknown_class(self):
        self.assertEqual(self.idx.maker("zzzz_nothing_01"), "")

    def test_model_k2_card_gets_the_asd_logo(self):
        with mock.patch.object(sc_names, "ITEMS", self.idx):
            code = sc_names.weapon_maker_code("asad_rifle_energy_01").upper()
            self.assertEqual(code, "ASAD")
            with mock.patch.object(sc_stats, "_man_logo", side_effect=lambda n: "logo:" + n), \
                    mock.patch.object(sc_stats, "_gun_img", return_value=None):
                e = sc_stats._gun_entry("Model-K2 Rifle", 3, {"Model-K2 Rifle": ["Rifle", "Energy", code, ""]})
        self.assertEqual(e["man"], "Associated Sciences & Development")
        self.assertEqual(e["logo"], "logo:Associated Sciences & Development")

    def test_new_prefix_falls_back_to_the_game_maker(self):
        class Fake:
            def maker_code(self, cls):
                return "ASD" if cls.startswith("newp_") else ""

            def maker_name(self, code):
                return {"asd": "Associated Sciences & Development"}.get(code, "")
        with mock.patch.object(sc_names, "ITEMS", Fake()):
            self.assertEqual(sc_names.weapon_maker_code("newp_rifle_energy_01"), "asd")
            self.assertEqual(sc_names.weapon_maker_name("asd"), "Associated Sciences & Development")
            self.assertEqual(sc_names.weapon_maker_code("zzzz_rifle_01"), "")
            self.assertEqual(sc_names.weapon_maker_name("behr"), "Behring")


class WikiSearchTests(unittest.TestCase):
    def test_model_plus_type_word(self):
        self.assertEqual(sc_names.pick_search_title("Model-K2", ["Model-K2 DMR"]), "Model-K2 DMR")

    def test_skips_other_pages(self):
        titles = ["Model-K", "Model-K2 (disambiguation)", "Arclight Model-K2 Pistol", "Model-K2 DMR"]
        self.assertEqual(sc_names.pick_search_title("Model-K2", titles), "Model-K2 DMR")
        self.assertIsNone(sc_names.pick_search_title("Model-K2", ["Model-K22 Rifle"]))

    def test_gun_page_falls_back_to_the_search(self):
        with mock.patch.object(sc_names, "wiki_weapon_image", return_value=None), \
                mock.patch.object(sc_names, "wiki_search_title", return_value="Model-K2 DMR") as s, \
                mock.patch.object(sc_names, "wiki_gun_image", return_value="k2.jpg"):
            self.assertEqual(sc_stats._gun_page_img("Model-K2 Rifle"), "k2.jpg")
        s.assert_called_once_with("Model-K2")


if __name__ == "__main__":
    unittest.main()


class GunMarkLogoTests(unittest.TestCase):
    def test_asd_uses_the_mark_on_the_gun(self):
        import base64
        import sc_stats
        uri = sc_stats._man_logo("Associated Sciences & Development")
        self.assertTrue(uri.startswith("data:image/svg+xml;base64,"))
        svg = base64.b64decode(uri.split(",", 1)[1]).decode()
        self.assertIn("<title>ASD</title>", svg)
        self.assertIn("#e5484d", svg)   # the red triangle

