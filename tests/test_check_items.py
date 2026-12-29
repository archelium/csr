"""tools/check_items.py: what is in the game files and not in sc_specs.json."""
import os
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools"))
import check_items as c  # noqa: E402

XML = '<EntityClassDefinition.X><Components><AttachDef Type="%s" SubType="Light"><Localization Name="@Item_Name_X" /></AttachDef></Components></EntityClassDefinition.X>'


class Check(unittest.TestCase):
    def test_record(self):
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "New_Core_01.xml")
            for kind, want in (("Char_Armor_Torso", ("new_core_01", "Char_Armor_Torso", "Light", "item_name_x")), ("Cooler", None)):
                with open(f, "w", encoding="utf-8") as fh:
                    fh.write(XML % kind)
                got = c.record(f)
                self.assertEqual(got and got[:4], want)

    def test_only_a_named_piece_is_open(self):
        why = lambda cls, name, kind="Char_Armor_Torso", sub="", path="": c.reason(cls, kind, sub, name, path)
        self.assertEqual(why("new_core_01", "New Core"), "")
        for cls, name in (("sw_core", "New Core"), ("invisible_core", "New Core"), ("a_core", "PLACEHOLDER"), ("a_core", "PH - a_core"), ("a_core", ""), ("a_core", "TEST STRING NAME")):
            self.assertTrue(why(cls, name), (cls, name))
        self.assertTrue(why("jacket_01", "Jacket", "Char_Clothing_Torso_1"))
        self.assertEqual(why("gun_barrel", "", "WeaponAttachment", "Barrel"), "part of a ship gun")
        self.assertEqual(why("optic_01", "Optic", "WeaponAttachment", "IronSight"), "")

    def test_known_items_are_not_listed(self):
        rows = [("a", "Char_Armor_Torso", "", "k", "p"), ("b", "Char_Armor_Torso", "", "k", "p")]
        self.assertEqual(c.missing(rows, {"k": "Core"}, {"a": 1}), {"": [("b", "Char_Armor_Torso", "Core")]})


if __name__ == "__main__":
    unittest.main()
