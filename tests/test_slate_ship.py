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
import sc_slate  # noqa: E402
import sc_slate_ship  # noqa: E402
import sc_slate_ships  # noqa: E402

NODE = shutil.which("node")
STUB = r"""
globalThis.window=globalThis;globalThis.setInterval=()=>0;globalThis.document={addEventListener(n,f){globalThis.CLICK=f},querySelector:()=>null,getElementById:()=>null};
let SHAPE=%s,MODEL={live:true,ship:{},flight:{heading:300,radarAlt:55.4,landed:false}},SPOTS={list:[]},shipK='RSI_Zeus_ES',seat='pilot';
"""


@unittest.skipUnless(NODE, "node not installed")
class Drawing(unittest.TestCase):
    def js(self, expr):
        shapes = {c: sc_slate_ships.ship_payload(c)["shape"] for c in ("RSI_Zeus_ES", "AEGS_Idris_P")}
        src = STUB % json.dumps(shapes) + sc_slate_ship.SHIP_JS + "process.stdout.write(JSON.stringify(%s))" % expr
        r = subprocess.run([NODE, "-"], input=src, capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        return json.loads(r.stdout)

    def test_one_icon_turned_and_of_fixed_size(self):
        a, b = self.js("[K7SHIP.mark({head:30}),K7SHIP.mark({head:0,size:17})]")
        self.assertIn("scale(1.000) rotate(30.0)", a)
        self.assertIn("scale(0.500) rotate(0.0)", b)                    # north is a direction
        self.assertNotIn("<circle", a)

    def test_an_unknown_direction_is_not_shown(self):
        for q in ("{head:null}", "{}", ""):
            got = self.js("K7SHIP.mark(%s)" % q)
            self.assertIn("<circle", got)
            self.assertNotIn("rotate", got)

    def test_yours_is_solid_the_parked_one_hollow(self):
        for head in ("0", "null"):
            own, parked = self.js("[true,false].map(own=>K7SHIP.mark({head:%s,own}))" % head)
            first = lambda t: re.search('fill="(#[0-9a-f]+)" stroke="(#[0-9a-f]+)"', t if head == "null" else t[t.rindex("<path"):]).groups()
            self.assertEqual(first(own)[0], "#f6f8fa")
            self.assertEqual(first(parked), ("#0b0e11", "#f6f8fa"))

    def test_an_old_position_is_amber(self):
        for head in ("0", "null"):
            old, new = self.js("[true,false].map(old=>K7SHIP.mark({head:%s,own:true,old}))" % head)
            self.assertIn("#ffb347", old)
            self.assertNotIn("ffb347", new)

    def test_undo_shows_until_it_is_pressed_or_over(self):
        """a second tablet: the poll brings the bar, a press sends which removal, a late poll doesn't bring it back"""
        got = self.js("""(()=>{const E={},box={querySelector:()=>({offsetTop:40}),append(e){E[e.id]=e}},out=[],on=[];let now=1e6;Date.now=()=>now;
          document.querySelector=()=>box;document.getElementById=i=>E[i]||null;document.createElement=()=>({style:{}});globalThis.esc=s=>s;globalThis.api=u=>u;
          globalThis.fetch=(u,o)=>{out.push(JSON.parse(o.body));return new Promise(()=>{})};
          const u={n:'a1',name:'Zeus',s:4.2},see=()=>!!E.shUndo&&!E.shUndo.hidden;const r=[];
          K7SHIP.undo(u);r.push(see(),E.shUndo.innerHTML.includes('animation-delay:-0.80s'));
          now+=4300;K7SHIP.undo(u);r.push(see());
          K7SHIP.undo({n:'a2',name:'Zeus',s:5});r.push(see());
          CLICK({target:{closest:q=>q==='[data-shu]'?{dataset:{shu:'a2'}}:null},stopPropagation(){}});r.push(see());
          K7SHIP.undo({n:'a2',name:'Zeus',s:4});r.push(see(),out);return r})()""")
        self.assertEqual(got, [True, True, False, True, False, False, [{"do": "ship_back", "n": "a2"}]])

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
        self.assertEqual(self.js("K7SHIP.own()"), {"cls": "RSI_Zeus_ES", "head": 300, "up": 55.4, "landed": False})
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
        for t in ('data-shc="route"', 'data-shc="off"', ">REMOVE</button>", "do:'ship_off'", "do:'ship_back'"):
            self.assertIn(t, h)
        self.assertIn("window.K7ROUTE=", sc_live_files.built()["/live/main.js"][1])
        self.assertLess(len(h), 700_000)

    def test_the_post(self):
        with open(sc_slate.__file__.replace("sc_slate.py", "sc_stats.py"), encoding="utf-8") as fh:
            src = fh.read()
        self.assertRegex(src, r'body\.get\("do"\) in \("ship_off", "ship_back"\):\n(.*\n){3}\s+return _BOOK\.forget_ship\(.*_BOOK\.ship_back\(')


if __name__ == "__main__":
    unittest.main()
