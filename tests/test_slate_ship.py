"""Your ship on Kestrel's maps: one drawing for all of them, the arrow at the edge, its card."""
import json
import os
import re
import shutil
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_live_files  # noqa: E402
import sc_myspots  # noqa: E402
import sc_slate  # noqa: E402
import sc_slate_ship  # noqa: E402
import sc_slate_ships  # noqa: E402

NODE = shutil.which("node")
STUB = r"""
globalThis.window=globalThis;globalThis.setInterval=()=>0;globalThis.document={addEventListener(){},querySelector:()=>null,getElementById:()=>null};
let SHAPE=%s,MODEL={live:true,ship:{},flight:{heading:300,radarAlt:55.4,landed:false},log:{server:{seat:[0,12]}}},SPOTS={list:[]},shipK='RSI_Zeus_ES',seat='pilot',COVER_MS=4000;
"""


@unittest.skipUnless(NODE, "node not installed")
class Drawing(unittest.TestCase):
    def js(self, expr):
        shapes = {c: sc_slate_ships.ship_payload(c)["shape"] for c in ("RSI_Zeus_ES", "AEGS_Idris_P")}
        src = STUB % json.dumps(shapes) + sc_slate_ship.SHIP_JS + "process.stdout.write(JSON.stringify(%s))" % expr
        r = subprocess.run([NODE, "-"], input=src, capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        return json.loads(r.stdout)

    def test_true_size_then_a_small_one(self):
        far, near = self.js("[K7SHIP.mark('RSI_Zeus_ES',{head:30,k:.1}),K7SHIP.mark('RSI_Zeus_ES',{head:30,k:4,in:[0,12]})]")
        length = sc_slate_ships.ship_payload("RSI_Zeus_ES")["shape"][0]
        self.assertAlmostEqual(float(re.search(r"scale\(([\d.]+)\)", far)[1]) * length, 28, 1)     # never under 28 pixels
        self.assertIn("rotate(30.0) translate(0.0 48.0) scale(4.0000)", near)                       # 12 m from the seat back to the middle, 4 px a metre
        self.assertIn("translate(0.0 0.0)", self.js("K7SHIP.mark('RSI_Zeus_ES',{head:30,k:.1,in:[0,12]})").replace("-0.0", "0.0"))

    def test_an_unknown_direction_is_not_shown(self):
        for q in ("{head:null,k:4}", "{k:4}"):
            got = self.js("K7SHIP.mark('RSI_Zeus_ES',%s)" % q)
            self.assertIn("<circle", got)
            self.assertNotIn("rotate", got)
        self.assertIn("<circle", self.js("K7SHIP.mark('RSI_Hermes',{head:10,k:4})"))        # one without an outline
        self.assertIn("rotate(0.0)", self.js("K7SHIP.mark('RSI_Zeus_ES',{head:0,k:4})"))    # north is a direction

    def test_yours_and_the_parked_one_look_different(self):
        own, parked = self.js("[true,false].map(own=>K7SHIP.mark('RSI_Zeus_ES',{head:0,k:1,own}))")
        self.assertIn('fill="#eef3f7"', own)
        self.assertIn('fill="#3a454f"', parked)

    def test_an_old_position_is_dashed_in_amber(self):
        for head in ("0", "null"):
            old, new = self.js("[true,false].map(old=>K7SHIP.mark('RSI_Zeus_ES',{head:%s,k:1,own:true,old}))" % head)
            self.assertIn('stroke="#ffb347"', old)
            self.assertIn("stroke-dasharray", old)
            self.assertNotIn("ffb347", new)

    def test_the_arrow_at_the_edge(self):
        pad = "[34,34,34,46]"
        self.assertIsNone(self.js(f"K7SHIP.edge(100,-50,700,700,{pad})"))
        right = self.js(f"K7SHIP.edge(4000,0,700,700,{pad})")
        self.assertEqual([right["x"], right["y"], right["a"]], [666, 350, 90])
        down = self.js(f"K7SHIP.edge(0,900,700,700,{pad})")
        self.assertEqual([down["x"], down["y"], down["a"]], [350, 654, 180])
        # keys in the corner: it slides along the edge until it is clear of them
        got = self.js("K7SHIP.free({x:660,y:650,a:0},700,700,[[460,640,690,690]])")
        self.assertTrue(got["y"] < 610 or got["x"] < 440, got)

    def test_you_in_your_ship(self):
        self.assertEqual(self.js("K7SHIP.own()"), {"cls": "RSI_Zeus_ES", "head": 300, "in": [0, 12], "up": 55.4, "landed": False})
        self.assertEqual(self.js("K7SHIP.title()"), "55 m ABOVE GROUND")
        self.assertEqual(self.js("(MODEL.flight.landed=true,K7SHIP.title())"), "LANDED")
        self.assertEqual(self.js("(MODEL.flight.radarAlt=null,K7SHIP.title())"), None)
        for q in ("seat='foot'", "MODEL.ship=null", "MODEL.live=false"):
            self.assertIsNone(self.js(f"({q},K7SHIP.own())"), q)

    def test_the_grid_for_a_ship_nearby(self):
        near = "(seat='foot',SPOTS.list=[{k:'h',body:'Nyx I',xyz:[%d,0,0]}],K7SHIP.near({body:'Nyx I',x:1,y:0,z:0}))"
        self.assertEqual(self.js(near % 1400), 400)
        self.assertIsNone(self.js(near % 9000))
        self.assertIsNone(self.js("(SPOTS.list=[{k:'h',body:'Nyx I',xyz:[1400,0,0]}],K7SHIP.near({body:'Nyx I',x:1,y:0,z:0}))"))      # you sit in one


class Wired(unittest.TestCase):
    def test_the_page(self):
        h = sc_slate.slate_html()
        for t in ('data-shc="route"', 'data-shc="off"', "'CONFIRM':'REMOVE'", "do:'ship_off'"):
            self.assertIn(t, h)
        self.assertIn("window.K7ROUTE=", sc_live_files.built()["/live/main.js"][1])
        self.assertLess(len(h), 700_000)

    def test_the_post(self):
        with open(sc_slate.__file__.replace("sc_slate.py", "sc_stats.py"), encoding="utf-8") as fh:
            src = fh.read()
        self.assertRegex(src, r'body\.get\("do"\) == "ship_off":\n.*\n\s+return _BOOK\.forget_ship\(')

    def test_the_middles(self):
        """in the build, for most ships, and never outside of the hull"""
        self.assertIsNone(sc_myspots.in_ship("", "", (0, 0, 0)))
        ships = json.loads(sc_slate_ships.SHIPS_JSON)
        self.assertGreater(len(sc_myspots._MIDDLE), 280)
        for c, (x, y) in sc_myspots._MIDDLE.items():
            self.assertTrue(abs(x) < ships[c]["shape"][1] / 2 and abs(y) < ships[c]["shape"][0] / 2 + 1, c)
        with open(os.path.join(os.path.dirname(sc_slate.__file__), "csr.spec"), encoding="utf-8") as fh:
            self.assertIn(sc_myspots.MIDDLE_FILE, fh.read())


if __name__ == "__main__":
    unittest.main()
