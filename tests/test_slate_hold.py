"""AUTO and HOLD on Kestrel: what stays, what gives way, what comes through."""
import json
import os
import re
import shutil
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT]
import sc_slate  # noqa: E402
import sc_slate_hold  # noqa: E402
import sc_slate_main  # noqa: E402
import sc_slate_mini  # noqa: E402
import sc_slate_plan  # noqa: E402

NODE = shutil.which("node")


def run(js):
    r = subprocess.run([NODE, "-e", sc_slate_hold.HOLD_MODEL_JS + "const H=o=>({on:true,map:'surf',sys:null,far:false,big:false,...o});process.stdout.write(JSON.stringify(" + js + "))"], capture_output=True, text=True, encoding="utf-8", timeout=30)
    if r.returncode:
        raise AssertionError(r.stderr[-900:])
    return json.loads(r.stdout)


@unittest.skipUnless(NODE, "needs node")
class Model(unittest.TestCase):
    def test_auto_leaves_everything_to_kestrel(self):
        self.assertEqual(run("[holdMap(H({on:false}),{sys:'nyx',near:true,surf:true}),holdSite(H({on:false}),true,true),holdSite(H({on:false}),true,false)]"), [None, True, False])

    def test_a_held_map_stays_whatever_auto_wants(self):
        self.assertEqual(run("[holdSite(H(),true,true),holdSite(H({map:'site'}),true,false),holdSite(H({map:'site'}),false,true)]"), [False, True, False])
        self.assertEqual(run("holdMap(H({map:'sys'}),{sys:'nyx',near:true,surf:true})"), {"mode": "sys", "sys": "nyx"})
        self.assertEqual(run("holdMap(H({map:'sys',sys:'pyro'}),{sys:'nyx',near:true,surf:true})"), {"mode": "sys", "sys": "pyro"})

    def test_it_gives_way_to_the_next_wider_map(self):
        got = run("[{near:true,surf:true},{near:false,surf:true},{near:true,surf:false}].map(o=>['site','surf'].map(m=>holdMap(H({map:m}),{sys:'nyx',...o}).mode))")
        self.assertEqual(got, [["surf", "surf"], ["sys", "sys"], ["sys", "sys"]])
        self.assertEqual(run("holdMap(H({far:true}),{sys:'nyx',near:false,surf:true}).mode"), "surf")      # picked in space: that planet is what you want to see

    def test_the_keys(self):
        self.assertEqual(run("['site','surf','sys'].map(k=>holdKey(H({map:'site'}),k,'surf',k!=='site'))"), ["am", "see", ""])       # held, shown instead, free
        self.assertEqual(run("['site','surf','sys'].map(k=>holdKey(H({on:false}),k,'surf',k!=='site'))"), ["no", "on", ""])

    def test_what_a_restart_brings_back(self):
        self.assertEqual(run("holdLoad(JSON.stringify({on:true,map:'site',sys:'x',far:0,big:1}))"), {"on": True, "map": "site", "sys": None, "far": False, "big": True, "glob": False, "stay": None})
        self.assertEqual(run("holdLoad(JSON.stringify({on:true,map:'sys',big:true,stay:'pub_x'})).stay"), "pub_x")
        self.assertEqual(run("holdLoad(JSON.stringify({on:false,stay:'pub_x'}))")["stay"], "pub_x")       # in AUTO too
        for bad in ("null", "''", "'{'", "'[]'", "'{\"on\":true,\"map\":\"x\"}'"):
            self.assertFalse(run(f"holdLoad({bad})")["on"], bad)


class Page(unittest.TestCase):
    def test_every_place_that_decides_asks(self):
        self.assertIn("holdSite(HOLD,can,", sc_slate_plan.PLAN_JS)
        self.assertIn("hold:HOLD.on?phone||HOLD.big:null", sc_slate_mini.MINI_JS)
        self.assertIn("mapMode==='surf'&&!HOLD.on&&", sc_slate_mini.MINI_JS)    # nor the planet's view
        html = sc_slate.slate_html()
        self.assertIn("holdMap(HOLD,", html)
        self.assertLess(html.index("var HOLD=holdLoad"), html.index("K7HOLD.say()"))

    def test_only_a_hand_ends_it(self):
        """no server, no new day: HOLD is on until AUTO is pressed"""
        js = sc_slate_hold.HOLD_JS + sc_slate_mini.MINI_JS + sc_slate_main.MAIN_JS
        self.assertEqual(len(re.findall(r"HOLD\.on=false", js)), 1)
        self.assertEqual(len(re.findall(r"\bthis\.on\(\)", js)), 0)                # a map or a size you choose doesn't switch it on
        self.assertEqual(len(re.findall(r"K7HOLD\.on\(\)", js)), 2)
        self.assertEqual(len(re.findall(r"K7HOLD\.off\(\)", js)), 2)         # the switch in the top bar and the one over the map

    def test_warnings_do_not_ask(self):
        import sc_slate_warn
        for js in (sc_slate_warn.WARN_JS, sc_slate_warn.WARN_MODEL_JS):
            self.assertNotIn("HOLD", js)

    def test_keys_are_large_enough_for_a_finger(self):
        self.assertIn("#mtb button{flex:1 1 0;min-width:0;height:44px", sc_slate_hold.TABS_CSS)
        self.assertRegex(sc_slate_hold.HOLD_CSS, r"mapmodes button\{[^}]*height:44px")

    def test_auto_means_one_thing(self):
        self.assertNotIn("mapauto", sc_slate_mini.MINI_JS)
        self.assertNotIn("'AUTO',AP.on", sc_slate_main.MAIN_JS)
        self.assertEqual(len(re.findall(r'data-hd="[01]"', sc_slate.slate_html())), 2)


if __name__ == "__main__":
    unittest.main()
