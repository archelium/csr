"""Kestrel's map on MAIN: when it is large, what a hand does, the edge of a site, danger and the quiet time after it."""
import json
import os
import re
import shutil
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import sc_live_files  # noqa: E402
import sc_slate  # noqa: E402
import sc_slate_mini as M  # noqa: E402
import sc_slate_scene  # noqa: E402
import sc_slate_squad_nav  # noqa: E402

NODE = shutil.which("node")
RUN = r"""
/* L: [milliseconds, what changes]. big: a hand sets the size. Ten steps a second, like the page */
function play(auto,L,end){const m=miniNew(auto),s={foot:false,site:false,danger:false,held:false},out=[];let i=0,n=0;for(let now=1000;now<=end+1000;now+=100){while(i<L.length&&L[i][0]<=now-1000){const c={...L[i++][1]};if('big' in c)miniHand(m,c.big);delete c.big;Object.assign(s,c)}const b=m.big;miniStep(m,{...s,now});if(m.big!==b)out.push([now-1000,m.big])}return{out,big:m.big}}
"""


@unittest.skipUnless(NODE, "node not installed")
class SizeTests(unittest.TestCase):
    def play(self, steps, end=30000, auto=True):
        src = M.MINI_MODEL_JS + RUN + f"process.stdout.write(JSON.stringify(play({json.dumps(auto)},{json.dumps(steps)},{end})))"
        r = subprocess.run([NODE, "-"], input=src, capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        return json.loads(r.stdout)

    def test_large_on_foot_at_a_site_small_in_flight(self):
        r = self.play([[0, {}], [2000, {"foot": True, "site": True}], [9000, {"foot": False}]])
        self.assertEqual([b for _, b in r["out"]], [True, False])
        self.assertLess(r["out"][0][0], 4000)
        self.assertLess(r["out"][1][0], 10000)

    def test_opened_at_a_site_it_is_large_at_once(self):
        self.assertEqual(self.play([[0, {"foot": True, "site": True}]], 500)["out"], [[0, True]])

    def test_flying_over_a_site_changes_nothing(self):
        self.assertEqual(self.play([[1000, {"site": True}], [9000, {"site": False}]])["out"], [])

    def test_the_edge_of_a_site_does_not_flicker(self):
        edge = [[3000 + 900 * i, {"site": bool(i % 2)}] for i in range(20)]
        r = self.play([[0, {"foot": True, "site": True}]] + edge, 24000)
        self.assertEqual(r["out"], [[0, True]])
        r = self.play([[0, {"foot": True, "site": True}], [3000, {"site": False}]], 20000)
        self.assertEqual(len(r["out"]), 2)
        self.assertGreaterEqual(r["out"][1][0], 8000)

    def test_a_size_by_hand_holds_until_you_are_somewhere_else(self):
        r = self.play([[0, {"foot": True, "site": True}], [2000, {"big": False}], [20000, {"foot": False}], [23000, {"foot": True}]])
        self.assertFalse(any(b for t, b in r["out"] if 2000 <= t < 23000))
        self.assertTrue(r["big"])
        self.assertTrue(self.play([[1000, {"big": True}]])["big"])       # in the seat too

    def test_a_tap_before_the_first_reading_counts(self):
        r = subprocess.run([NODE, "-"], input=M.MINI_MODEL_JS + "const m=miniNew(true);miniHand(m,false);miniStep(m,{now:1,foot:true,site:true});process.stdout.write(String(m.big))", capture_output=True, text=True, timeout=30)
        self.assertEqual(r.stdout, "false")

    def test_auto_grow_off(self):
        self.assertEqual(self.play([[0, {"foot": True, "site": True}], [9000, {"foot": False}]], auto=False)["out"], [])

    def test_danger_brings_the_ship_back_and_the_map_returns_after_ten_calm_seconds(self):
        r = self.play([[0, {"foot": True, "site": True}], [3000, {"danger": True}], [5000, {"danger": False}]])
        self.assertEqual(r["out"][1], [3000, False])
        self.assertEqual(r["out"][2], [15000, True])

    def test_a_second_hit_starts_the_quiet_time_again(self):
        r = self.play([[0, {"foot": True, "site": True}], [3000, {"danger": True}], [5000, {"danger": False}], [12000, {"danger": True}], [13000, {"danger": False}]])
        self.assertEqual([t for t, _ in r["out"]], [0, 3000, 23000])

    def test_what_a_hand_does_in_a_fight_stays(self):
        r = self.play([[0, {"foot": True, "site": True}], [3000, {"danger": True}], [4000, {"big": True}], [6000, {"danger": False}]])
        self.assertTrue(r["big"])
        self.assertEqual([t for t, _ in r["out"]], [0, 3000])
        r = self.play([[0, {"foot": True, "site": True}], [3000, {"danger": True}], [5000, {"danger": False}], [7000, {"big": False}]])
        self.assertFalse(r["big"])                                        # and it doesn't come back afterwards

    def test_small_before_the_fight_is_small_after_it(self):
        self.assertEqual(self.play([[2000, {"danger": True}], [4000, {"danger": False}]])["out"], [])

    def test_into_the_ship_during_the_quiet_time(self):
        r = self.play([[0, {"foot": True, "site": True}], [3000, {"danger": True}], [5000, {"danger": False}], [7000, {"foot": False}]])
        self.assertFalse(r["big"])

    def test_nothing_moves_under_a_finger(self):
        r = self.play([[1000, {"held": True}], [2000, {"foot": True, "site": True}], [9000, {"held": False}]])
        self.assertGreaterEqual(r["out"][0][0], 9000)
        r = self.play([[0, {"foot": True, "site": True}], [2500, {"held": True}], [3000, {"danger": True}], [6000, {"held": False}]], 7000)
        self.assertEqual(r["out"][1], [6000, False])
        r = self.play([[0, {"foot": True, "site": True}], [3000, {"danger": True}], [5000, {"danger": False}], [14000, {"held": True}], [20000, {"held": False}]])
        self.assertGreaterEqual(r["out"][2][0], 20000)

    def test_the_one_that_grows_leaves_no_hole(self):
        src = M.MINI_MODEL_JS + """const S=[0,0,800,535],M=[820,99,316,480],o=[];for(let p=0;p<=1.001;p+=.05)for(const up of [true,false]){const[s,m]=miniRects(S,M,Math.min(1,p),up);o.push([up,s,m])}
          process.stdout.write(JSON.stringify([o,miniRects(S,M,0),miniRects(S,M,1)]))"""
        o, small, large = json.loads(subprocess.run([NODE, "-"], input=src, capture_output=True, text=True, timeout=30).stdout)
        self.assertEqual(small, [[0, 0, 800, 535], [820, 99, 316, 480]])
        self.assertEqual(large, [[820, 99, 316, 480], [0, 0, 800, 535]])
        for up, s, m in o:                                                # the growing one is never the smaller of the two for long
            for r in (s, m):
                self.assertGreaterEqual(min(r[2:]), 316)


@unittest.skipUnless(NODE, "node not installed")
class MapTests(unittest.TestCase):
    def js(self, expr):
        r = subprocess.run([NODE, "-"], input=M.MINI_MODEL_JS + f"process.stdout.write(JSON.stringify({expr}))", capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        return json.loads(r.stdout)

    def test_stops_keep_the_plans_numbers_and_share_a_place(self):
        stops = [{"name": a, "marker": a, "body": b} for a, b in (("Levski", None), ("Farm", "Nyx I"), ("Levski", None), ("Mine", "Nyx I"))]
        self.assertEqual([(m["t"], m["i"]) for m in self.js(f"stopMarks({json.dumps(stops)},()=>true)")], [("1,3", 0), ("2", 1), ("4", 3)])
        self.assertEqual([m["t"] for m in self.js(f"stopMarks({json.dumps(stops)},s=>s.body==='Nyx I')")], ["2", "4"])
        self.assertEqual(self.js("stopMarks(null,()=>true)"), [])

    def test_whole_planet_from_high_up_without_flicker(self):
        got = self.js("[5000,100000,119000,121000,100000,81000,79000,null].reduce((o,a)=>{o.push(wholeBody(o.length?o[o.length-1]:false,a));return o},[])")
        self.assertEqual(got, [False, False, False, True, True, True, False, False])

    def test_the_grid_opens_by_itself_on_main_only(self):
        self.assertIn("LP.view=a.grid&&!sq&&!(window.K7MAP&&K7MAP.docked())?false:null", sc_slate.sc_slate_plan.PLAN_JS)


@unittest.skipUnless(NODE, "node not installed")
class SpreadTests(unittest.TestCase):
    def spread(self, marks, me=None, was=None):
        src = re.search(r"function sqSpread\(.*?\n return out\}", sc_slate_squad_nav.SQUAD_NAV_JS, re.S).group(0)
        r = subprocess.run([NODE, "-"], input=src + f";process.stdout.write(JSON.stringify(sqSpread({json.dumps(marks)},{json.dumps(me)},{json.dumps(was)})))", capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr[-600:])
        return json.loads(r.stdout)

    def at(self, marks, got):
        return {m["id"]: (m["x"] + got[m["id"]][0], m["y"] + got[m["id"]][1]) for m in marks if isinstance(got[m["id"]], list)}

    def test_the_most_urgent_keeps_its_place_and_nobody_overlaps(self):
        marks = [{"id": "m1", "x": 0, "y": 0, "r": 4}, {"id": "m3", "x": 4, "y": 2, "r": 1}, {"id": "k1", "x": 2, "y": 5, "r": 5}]
        got = self.spread(marks, [6, 60])
        self.assertEqual(got["m3"], [0, 0])
        p = list(self.at(marks, got).values())
        self.assertEqual(len(p), 3)
        for i, a in enumerate(p):
            for b in p[i + 1:]:
                self.assertGreaterEqual(((a[0] - b[0]) ** 2 + (a[1] - b[1]) ** 2) ** .5, 37.9)

    def test_far_apart_nothing_moves(self):
        self.assertEqual(self.spread([{"id": "m1", "x": 0, "y": 0, "r": 4}, {"id": "m2", "x": 80, "y": 0, "r": 4}]), {"m1": [0, 0], "m2": [0, 0]})

    def test_who_finds_no_room_is_counted(self):
        marks = [{"id": f"m{i:02}", "x": 0, "y": 0, "r": 4} for i in range(14)]
        got = self.spread(marks)
        placed = self.at(marks, got)
        self.assertGreaterEqual(len(placed), 7)
        self.assertTrue(all(v["on"] in placed for v in got.values() if isinstance(v, dict)))
        self.assertEqual(len(got), 14)

    def test_a_place_once_taken_is_kept(self):
        marks = [{"id": "m1", "x": 0, "y": 0, "r": 4}, {"id": "m2", "x": 1, "y": 0, "r": 4}]
        self.assertEqual(self.spread(marks, None, {"m2": [0, 41]})["m2"], [0, 41])


@unittest.skipUnless(NODE, "node not installed")
class FightTests(unittest.TestCase):
    def js(self, expr):
        r = subprocess.run([NODE, "-"], input=M.MINI_MODEL_JS + f"process.stdout.write(JSON.stringify({expr}))", capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        return json.loads(r.stdout)

    def draw(self, v, w=306, h=265, hits=(), state=""):
        return self.js(f"fightSvg({{v:{json.dumps(v)},state:{json.dumps(state)},L:{json.dumps(list(hits))},now:100000,W:{w},H:{h},ship:z=>'<ship/>'}})")

    HITS = [{"k": "L", "d": 34, "t": 98000}, {"k": "R", "d": 18.4, "t": 91000}, {"k": "H", "d": 4, "t": 86000}, {"k": "F", "d": 9, "t": 20000}, {"k": "B", "d": 7, "t": 10000}]

    def test_only_in_space_combat(self):
        on = {"space": True, "foot": False, "travel": False, "plan": False, "big": False, "combat": True}
        self.assertTrue(self.js(f"fightOn({json.dumps(on)})"))
        for k in on:                                    # near a planet, on foot, in a jump, at a site, large, and when it is over
            self.assertFalse(self.js(f"fightOn({json.dumps(dict(on, **{k: not on[k]}))})"), k)

    def test_four_sides_with_their_colors(self):
        svg = self.draw({"F": 91, "R": 46, "B": 100, "L": 12}, hits=self.HITS)
        self.assertEqual(re.findall(r'stroke="var\(--(\w+)\)"', svg), ["bl", "am", "bl", "rd"])
        for t in ("91%", "46%", "100%", "12%", "Left", "\u221234%", "2 s", "Hull"):
            self.assertIn(f">{t}<", svg)

    def test_one_shield_is_one_ring(self):
        svg = self.draw({"S": 46})
        self.assertEqual(svg.count("<path"), 0)
        self.assertEqual(svg.count("<circle"), 2)
        self.assertIn(">46%<", svg)
        self.assertIn(">None<", svg)

    def test_off_and_none_show_no_number(self):
        for state in ("OFF", "NONE"):
            for v in ({"S": 0}, {"F": 0, "R": 0, "B": 0, "L": 0}):
                svg = self.draw(v, state=state)
                self.assertIn(f">{state}<", svg)
                self.assertNotIn("%", svg)

    def test_a_side_that_was_not_sent_is_a_dash(self):
        self.assertIn(">\u2014<", self.draw({"F": 91, "R": None, "B": 100, "L": 12}))

    def test_everything_stays_inside_at_every_size(self):
        """numbers at their widest, 100% on both sides. A letter is at most .62 of its height wide in this font"""
        for w, h in ((306, 265), (306, 210), (290, 180), (232, 420), (240, 300), (360, 208), (480, 330)):
            svg = self.draw({"F": 100, "R": 100, "B": 100, "L": 100}, w, h, [dict(q, d=100) for q in self.HITS])
            for x, y, z, a, t in re.findall(r'<text x="([-\d.]+)" y="([-\d.]+)" font-size="(\d+)"[^>]*text-anchor="(\w+)">([^<]*)<', svg):
                x, y, z, n = float(x), float(y), int(z), len(t) * int(z) * .62
                x0 = x - (n if a == "end" else n / 2 if a == "middle" else 0)
                self.assertTrue(x0 >= -1 and x0 + n <= w + 1 and y - z * .75 >= 0 and y <= h, (w, h, t, x0, x0 + n, y))


class PageTests(unittest.TestCase):
    def test_one_map_that_moves(self):
        main = sc_live_files.built()["/live/main.js"][1]
        self.assertIn("miniStep(MB.m", main)
        self.assertNotIn("/*__MINI__*/", main)
        self.assertEqual(len(re.findall(r'id=\\?"plV\\?"', sc_slate.slate_html() + main)), 1)
        self.assertIn(".navdock", sc_slate.slate_html())

    @unittest.skipUnless(NODE, "node not installed")
    def test_nav_open_when_the_game_goes_live(self):
        """its map moves into MAIN then: you follow it there, NAV's own page would be empty"""
        step = M.MINI_JS[M.MINI_JS.index("function mbStep("):]
        step = step[:step.index("if(k==='card')")] + "}"
        self.assertIn("go('ship')", step)
        src = ("const did=[],MB={kind:null,on:false,m:{big:false}},Q=()=>null,ovrE={},lay=()=>0,mbShow=()=>0,mbMeasure=()=>1,mbPlace=()=>0;let page='nav',kind=null;"
               "const mbKind=()=>kind,mbDock=k=>{MB.kind=k;MB.on=!!k&&k!=='card'},go=p=>{page=p;did.push(p)},mbHand=b=>did.push(b),document={querySelector:q=>q==='#page-'+page+'.on'?{}:null};" + step +
               "mbStep();kind='col';mbStep();mbStep();kind=null;mbStep();page='sys';kind='col';mbStep();kind=null;page='nav';mbStep();kind='card';mbStep();process.stdout.write(JSON.stringify(did))")
        r = subprocess.run([NODE, "-"], input=src, capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        self.assertEqual(json.loads(r.stdout), ["ship", True])

    def test_reduced_motion_jumps(self):
        self.assertIn("prefers-reduced-motion:reduce", M.MINI_JS)
        self.assertRegex(M.MINI_JS, r"mbCalm\.matches\)\{MB\.p=to")

    def test_small_picture_never_writes_a_cut_number(self):
        """100% beside a wide ship has no room in 316 pixels: the four boxes take over"""
        self.assertIn("SC.boxes=true", sc_slate_scene.SCENE_JS)
        self.assertRegex(M.MINI_CSS, r"\.kb\.sbx #nf\{display:grid\}")

    def test_in_the_exe(self):
        with open(os.path.join(ROOT, "csr.spec"), encoding="utf-8") as fh:
            self.assertIn('"sc_slate_mini"', fh.read())


if __name__ == "__main__":
    unittest.main()
