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
            "spot": {"id": "l1", "r": 0, "sys": "nyx"}, "now": 1240, "shut": "", "km": None, "gm": 40.5, "sys": "nyx", "on": False, "foot": True, "up": 0}
    js = sc_slate_died.DIED_MODEL_JS + "process.stdout.write(JSON.stringify(diedCard(" + json.dumps(dict(base, **o)) + ")))"
    return json.loads(subprocess.run([NODE, "-e", js], capture_output=True, text=True, encoding="utf-8", timeout=30, check=True).stdout)


@unittest.skipUnless(NODE, "needs node")
class Card(unittest.TestCase):
    def test_far_away(self):
        c = card()
        self.assertEqual((c["place"], c["far"], c["key"]), ("Liberated Stronghold Illyana, Nyx I", "gm", "SET"))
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
        self.assertEqual((c["place"], c["far"], c["key"]), ("Near Illyana, Nyx I", "", ""))
        self.assertEqual(card(spot=None, last=dict(lost, name="Nyx I", level="body"))["place"], "Nyx I")
        self.assertEqual(card(spot=None, last=dict(lost, name="", body=None, level="none"))["place"], "Place Unknown")

    def test_when_it_goes(self):
        self.assertIsNone(card(now=1000 + 7200))
        self.assertIsNone(card(shut="l1"))
        self.assertIsNotNone(card(shut="l0"))
        self.assertIsNone(card(last=None))
        self.assertTrue(card(km=.008)["there"])
        self.assertFalse(card(km=.02)["there"])             # twenty metres off you are still looking

    def test_a_death_without_a_place_or_floor_ends_too(self):
        """no position to stand at: by its X or after two hours"""
        for o in ({"spot": None}, {"up": None, "km": 5}, {"spot": None, "last": {"id": "l1", "t": 1000, "name": "", "sys": None, "body": None, "level": "none"}}):
            self.assertFalse(card(**o)["there"])
            self.assertIsNone(card(shut="l1", **o))
            self.assertIsNone(card(now=1000 + 7200, **o))
        self.assertIn('data-a="died:x"', sc_slate_died.DIED_JS)

    def test_over_it_is_not_there(self):
        """2026-12-30: flying over the spot closed the card and took the route off"""
        self.assertFalse(card(km=.002, foot=False, up=-300)["there"])
        self.assertFalse(card(km=.002, up=8)["there"])      # two floors down
        self.assertTrue(card(km=.002, up=-1.5)["there"])
        self.assertTrue(card(km=.002, up=None)["there"])

    def test_time_and_name(self):
        self.assertEqual(card()["ago"], "4 min ago")
        self.assertEqual(card(now=1010)["ago"], "just now")
        self.assertEqual(card(now=1000 + 4800)["ago"], "1 h 20 min ago")
        self.assertTrue(card(last={"id": "l1", "t": 1000, "name": "Shubin FOB Q7X1A", "sys": "nyx", "body": "Nyx I", "level": "exact"})["place"].startswith("Shubin FOB,"))


@unittest.skipUnless(NODE, "needs node")
class OnTheSiteMap(unittest.TestCase):
    """The spot is marked on a site's map, also after the card is closed."""

    def plan(self, spot="{r:0,body:'Nyx I',xyz:[1000,2000,3000],t:1}", floor=1, on=False, body="Nyx I", you="{x:0,y:0}"):
        src = sc_slate_died.DIED_JS
        fn = src[src.index("/* the spot on a site's map"):src.index("function diedAct(v)")]
        js = ("const DC={},MODEL={live:true},S={life:'ok'},SPOT_D={d:'M0 0'},esc=x=>x,plFl=n=>[n.toUpperCase()+' FLOOR'],diedNow3=()=>({s:%s,on:%s});" % (spot, str(on).lower())
              + fn + "const P={S:{d:{body:'%s'}},planFloor:()=>%d,plan:{floors:[{name:'Ground'},{name:'Second'}]},planAt:()=>({px:10,py:20,floor:1}),far:()=>null};" % (body, floor)
              + "process.stdout.write(JSON.stringify(diedPlan(P,%s,2)))" % you)
        return json.loads(subprocess.run([NODE, "-e", js], capture_output=True, text=True, encoding="utf-8", timeout=30, check=True).stdout)

    def test_mark_and_floor(self):
        s = self.plan()
        self.assertIn("translate(10.0 20.0) scale(0.5000)", s)
        self.assertIn(">YOU DIED<", s)
        self.assertIn("YOU DIED, SECOND FLOOR", self.plan(floor=0))

    def test_the_way_only_when_it_is_set(self):
        self.assertNotIn("M0.0 0.0L10.0 20.0", self.plan())
        self.assertIn("M0.0 0.0L10.0 20.0", self.plan(on=True))
        self.assertNotIn("L10.0", self.plan(on=True, you="null"))

    def test_nothing_for_a_region_or_another_planet(self):
        self.assertEqual(self.plan(spot="{r:12,body:'Nyx I',xyz:[1,2,3]}"), "")
        self.assertEqual(self.plan(body="Daymar"), "")
        self.assertEqual(self.plan(spot="null"), "")


class Files(unittest.TestCase):
    def test_it_is_on_the_page(self):
        js = sc_live_files._main()
        for x in ("function diedCard", "function diedLine", "#dcd"):
            self.assertIn(x, js)


if __name__ == "__main__":
    unittest.main()
