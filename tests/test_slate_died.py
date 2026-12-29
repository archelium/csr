"""The card for where you died: what it says, when it goes, and what CSR sends for it."""
import json
import os
import shutil
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT]
import sc_live_files  # noqa: E402
import sc_slate_died  # noqa: E402

NODE = shutil.which("node")


def card(**o):
    base = {"last": {"id": "l1", "t": 1000, "name": "Liberated Stronghold Illyana", "sys": "nyx", "body": "Nyx I", "level": "exact"},
            "spot": {"id": "l1", "r": 0, "sys": "nyx"}, "now": 1240, "shut": "", "km": None, "gm": 40.5, "sys": "nyx", "on": False}
    js = sc_slate_died.DIED_MODEL_JS + "process.stdout.write(JSON.stringify(diedCard(" + json.dumps(dict(base, **o)) + ")))"
    return json.loads(subprocess.run([NODE, "-e", js], capture_output=True, text=True, encoding="utf-8", timeout=30, check=True).stdout)


@unittest.skipUnless(NODE, "needs node")
class Card(unittest.TestCase):
    def test_far_away(self):
        c = card()
        self.assertEqual((c["place"], c["far"], c["key"]), ("Nyx I, Liberated Stronghold Illyana", "gm", "SET"))
        self.assertEqual(card(sys="stanton")["far"], "sys")
        self.assertEqual(card(gm=None)["far"], "")

    def test_on_the_planet(self):
        c = card(km=1.1, gm=None, on=True)
        self.assertEqual((c["place"], c["far"], c["key"]), ("Liberated Stronghold Illyana", "km", "CLEAR"))

    def test_a_region_is_only_near(self):
        c = card(spot={"id": "l1", "r": 12, "sys": "nyx"}, km=40, last={"id": "l1", "t": 1000, "name": "Eastern Expanse", "sys": "nyx", "body": "Nyx I", "level": "region"})
        self.assertEqual((c["place"], c["key"], c["rough"]), ("Near Eastern Expanse", "TO SITE", True))
        self.assertTrue(card(spot={"id": "l1", "r": 12, "sys": "nyx"}, km=11)["there"])

    def test_without_a_position_it_says_what_is_known(self):
        lost = {"id": "l1", "t": 1000, "name": "Illyana", "sys": "nyx", "body": "Nyx I", "level": "last"}
        c = card(spot=None, last=lost)
        self.assertEqual((c["place"], c["far"], c["key"]), ("Nyx I, Near Illyana", "", ""))
        self.assertEqual(card(spot=None, last=dict(lost, name="Nyx I", level="body"))["place"], "Nyx I")
        self.assertEqual(card(spot=None, last=dict(lost, name="", body=None, level="none"))["place"], "Place Unknown")

    def test_when_it_goes(self):
        self.assertIsNone(card(now=1000 + 7200))
        self.assertIsNone(card(shut="l1"))
        self.assertIsNotNone(card(shut="l0"))
        self.assertIsNone(card(last=None))
        self.assertTrue(card(km=.02)["there"])
        self.assertFalse(card(km=.04)["there"])

    def test_time_and_name(self):
        self.assertEqual(card()["ago"], "4 min ago")
        self.assertEqual(card(now=1010)["ago"], "just now")
        self.assertEqual(card(now=1000 + 4800)["ago"], "1 h 20 min ago")
        self.assertTrue(card(last={"id": "l1", "t": 1000, "name": "Shubin FOB Q7X1A", "sys": "nyx", "body": "Nyx I", "level": "exact"})["place"].endswith("Shubin FOB"))


class Files(unittest.TestCase):
    def test_it_is_on_the_page(self):
        js = sc_live_files._main()
        for x in ("function diedCard", "function diedLine", "#dcd"):
            self.assertIn(x, js)


if __name__ == "__main__":
    unittest.main()
