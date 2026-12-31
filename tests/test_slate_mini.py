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
/* L: [milliseconds, what changes]. big: a hand sets the size. Ten steps a second, like the page. hit, lock, stay: the page's own way to danger */
function play(L,end){const m=miniNew(),s={foot:false,site:false,danger:false,held:false,hold:null},o={},out=[];let i=0,r=null;for(let now=1000;now<=end+1000;now+=100){while(i<L.length&&L[i][0]<=now-1000){const c={...L[i++][1]};if('big' in c)miniHand(m,c.big);delete c.big;for(const k of['hit','fell','lock','stay','warn'])if(k in c){o[k]=c[k];delete c[k]}Object.assign(s,c)}
 r=hitReal(r,o.hit,now,o.fell);const y=mapYields({hold:s.hold!=null,stay:o.stay,hits:(o.hit||o.fell)&&r.real,lock:o.lock,warn:o.warn,down:s.down,was:m.danger}),b=out.length?out[out.length-1][1]:true;miniStep(m,{...s,danger:s.danger||y.danger,now});if(m.big!==b)out.push([now-1000,m.big])}return{out,big:m.big}}
"""


@unittest.skipUnless(NODE, "node not installed")
class SizeTests(unittest.TestCase):
    def play(self, steps, end=30000):
        src = M.MINI_MODEL_JS + RUN + f"process.stdout.write(JSON.stringify(play({json.dumps(steps)},{end})))"
        r = subprocess.run([NODE, "-"], input=src, capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        return json.loads(r.stdout)

    def test_the_map_is_the_large_picture_everywhere(self):
        r = self.play([[0, {}], [4000, {"foot": True}], [9000, {"site": True}], [16000, {"foot": False}]])
        self.assertEqual(r, {"out": [], "big": True})

    def test_the_ship_by_hand_is_kept_for_the_seat_and_on_foot(self):
        r = self.play([[2000, {"big": False}], [9000, {"foot": True}], [20000, {"foot": False}]])
        self.assertEqual([b for _, b in r["out"]], [False, True, False])          # on foot nothing was chosen: the map

    def test_a_reload_keeps_it(self):
        r = subprocess.run([NODE, "-"], input=M.MINI_MODEL_JS + "const o=k=>{const m=miniNew(k);miniStep(m,{now:1,foot:false});return m.big};process.stdout.write(JSON.stringify([o({seat:false}),o({foot:false}),o(null)]))", capture_output=True, text=True, timeout=30)
        self.assertEqual(json.loads(r.stdout), [False, True, True])

    def test_the_edge_of_a_site_does_not_end_it(self):
        edge = [[3000 + 900 * i, {"site": bool(i % 2)}] for i in range(20)]
        r = self.play([[0, {"foot": True, "site": True}], [1000, {"big": False}]] + edge, 24000)
        self.assertEqual(r["out"], [[1000, False]])

    def test_a_tap_before_the_first_reading_counts(self):
        r = subprocess.run([NODE, "-"], input=M.MINI_MODEL_JS + "const m=miniNew();miniHand(m,false);miniStep(m,{now:1,foot:true,site:true});process.stdout.write(String(m.big))", capture_output=True, text=True, timeout=30)
        self.assertEqual(r.stdout, "false")

    def test_danger_brings_the_ship_and_the_map_returns_after_ten_calm_seconds(self):
        self.assertEqual(self.play([[3000, {"danger": True}], [5000, {"danger": False}]])["out"], [[3000, False], [15000, True]])

    def test_a_second_hit_starts_the_quiet_time_again(self):
        r = self.play([[3000, {"danger": True}], [5000, {"danger": False}], [12000, {"danger": True}], [13000, {"danger": False}]])
        self.assertEqual([t for t, _ in r["out"]], [3000, 23000])

    def test_what_a_hand_does_in_a_fight_stays(self):
        r = self.play([[3000, {"danger": True}], [4000, {"big": True}], [6000, {"danger": False}]])
        self.assertEqual(r, {"out": [[3000, False], [4000, True]], "big": True})
        r = self.play([[3000, {"danger": True}], [5000, {"danger": False}], [7000, {"big": False}]])
        self.assertEqual(r["out"], [[3000, False], [15000, True]])        # the ship in a fight is no choice for later

    def test_the_ship_before_the_fight_is_the_ship_after_it(self):
        self.assertEqual(self.play([[1000, {"big": False}], [2000, {"danger": True}], [4000, {"danger": False}]])["out"], [[1000, False]])

    def test_nothing_moves_under_a_finger(self):
        r = self.play([[2500, {"held": True}], [3000, {"danger": True}], [6000, {"held": False}]], 7000)
        self.assertEqual(r["out"], [[6000, False]])
        r = self.play([[3000, {"danger": True}], [5000, {"danger": False}], [14000, {"held": True}], [20000, {"held": False}]])
        self.assertGreaterEqual(r["out"][1][0], 20000)

    def test_a_3d_map_or_combat_view_has_the_large_picture_while_it_is_open(self):
        for hold in (None, True):
            self.assertEqual(self.play([[0, {"hold": hold}], [2000, {"peek": True}], [9000, {"peek": False}]])["out"], [[2000, False], [9000, True]])

    # ---- being hit ----
    def test_a_scrape_is_no_fight(self):
        self.assertEqual(self.play([[3000, {"hit": True}], [3900, {"hit": False}]])["out"], [])
        self.assertEqual(self.play([[3000, {"hit": True}], [3900, {"hit": False}], [16000, {"hit": True}], [16900, {"hit": False}]])["out"], [])

    def test_under_fire_the_light_stays_on_or_comes_again(self):
        r = self.play([[3000, {"hit": True}], [8000, {"hit": False}]])
        self.assertEqual(r["out"], [[4500, False], [18000, True]])
        r = self.play([[3000, {"hit": True}], [3900, {"hit": False}], [6000, {"hit": True}], [6900, {"hit": False}]])
        self.assertEqual(r["out"], [[6000, False], [16900, True]])

    def test_falling_shields_do_not_wait_for_the_light(self):
        r = self.play([[0, {"hold": True}], [3000, {"hit": True}], [3300, {"fell": True}], [3900, {"hit": False}], [4300, {"fell": False}]])
        self.assertEqual(r["out"], [[3300, False], [14300, True]])
        self.assertIn("x.k!=='H'", M.MINI_JS)                             # the hull alone can be a bump

    def test_a_missile_lock_does_not_wait(self):
        self.assertEqual(self.play([[3000, {"lock": True}], [6000, {"lock": False}]])["out"], [[3000, False], [16000, True]])

    # ---- HOLD ----
    def test_a_held_map_stays_and_only_hits_take_it(self):
        hold = [[0, {"hold": True}]]
        self.assertEqual(self.play(hold + [[2000, {"foot": True}], [9000, {"foot": False}], [12000, {"lock": True}], [15000, {"lock": False, "warn": True}]])["out"], [])
        self.assertEqual(self.play(hold + [[3000, {"hit": True}], [8000, {"hit": False}]])["out"], [[4500, False], [18000, True]])

    def test_a_lock_keeps_the_ship_up_once_hits_brought_it(self):
        r = self.play([[0, {"hold": True}], [3000, {"hit": True, "lock": True}], [8000, {"hit": False}], [12000, {"lock": False}]])
        self.assertEqual(r["out"], [[4500, False], [22000, True]])

    def test_back_to_the_map_in_a_fight_holds_for_the_session(self):
        fight = [[0, {"hold": True}], [3000, {"hit": True}], [6000, {"big": True, "stay": "s1"}], [9000, {"hit": False}], [22000, {"hit": True}], [27000, {"hit": False}]]
        self.assertEqual(self.play(fight, 40000)["out"], [[4500, False], [6000, True]])
        again = fight + [[41000, {"stay": None}], [42000, {"hit": True}], [47000, {"hit": False}]]
        self.assertEqual(self.play(again, 60000)["out"][2:], [[43500, False], [57000, True]])

    def test_a_held_ship_stays_large(self):
        self.assertEqual(self.play([[0, {"hold": False}], [3000, {"hit": True}], [8000, {"hit": False}]])["out"], [[0, False]])

    def test_your_body_comes_through_a_hold(self):
        self.assertEqual(self.play([[0, {"hold": True, "foot": True}], [3000, {"down": True}], [9000, {"down": False}]])["out"], [[3000, False], [9000, True]])

    def test_the_session_ends_with_the_server(self):
        js = "[['s1',null,'s1'],['s1',null,null],['s1','csr',null],['s1','nodata','s1'],['?',null,'s1'],['s1','menu','s1'],['s1','lost',null],['s1',null,'s2'],[null,'menu','s2']].map(a=>stayOver(...a))"
        r = subprocess.run([NODE, "-"], input=M.MINI_MODEL_JS + f"process.stdout.write(JSON.stringify({js}))", capture_output=True, text=True, timeout=30)
        self.assertEqual(json.loads(r.stdout), [False, False, False, False, False, True, True, True, False])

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

    def test_on_the_small_ship_while_the_map_is_large(self):
        on = {"foot": False, "travel": False, "big": True, "warn": False, "combat": True}
        self.assertTrue(self.js(f"fightOn({json.dumps(on)})"))
        for k in on:                                    # on foot, in a jump, the ship large, a Master Warning, and when it is over
            self.assertFalse(self.js(f"fightOn({json.dumps(dict(on, **{k: not on[k]}))})"), k)
        self.assertNotIn("slot[name=nmap]{display:none}", M.MINI_CSS)     # the map is never taken away for it

    def test_no_name_twice(self):
        self.assertIn("if(String(s).toUpperCase()===String(b).toUpperCase())s='';", M.MINI_JS)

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
        for w, h in ((306, 265), (314, 222), (306, 210), (290, 180), (232, 420), (240, 300), (360, 208), (480, 330)):
            svg = self.draw({"F": 100, "R": 100, "B": 100, "L": 100}, w, h, [dict(q, d=100) for q in self.HITS])
            for x, y, z, a, t in re.findall(r'<text x="([-\d.]+)" y="([-\d.]+)" font-size="(\d+)"[^>]*text-anchor="(\w+)">([^<]*)<', svg):
                x, y, z, n = float(x), float(y), int(z), len(t) * int(z) * .62
                x0 = x - (n if a == "end" else n / 2 if a == "middle" else 0)
                self.assertTrue(x0 >= -1 and x0 + n <= w + 1 and y - z * .75 >= 0 and y <= h, (w, h, t, x0, x0 + n, y))


@unittest.skipUnless(NODE, "node not installed")
class SquadListTests(unittest.TestCase):
    def test_a_member_who_is_down_stays_in_the_list(self):
        """beta.43: with the map beside it the list on MAIN showed buttons only, and a member who is down is a <div class="sq dn">."""
        import re
        import sc_slate_mini
        import sc_slate_squad
        with open(sc_slate_squad.__file__, encoding="utf-8") as fh:
            self.assertIn('<div class="sq dn ', fh.read())
        with open(sc_slate_mini.__file__, encoding="utf-8") as fh:
            src = fh.read()
        self.assertIn("#ovr>#sq>:not(h3):not(button):not(.dn){display:none!important}", src)
        self.assertEqual(re.findall(r"#ovr>#sq>button", src), [])           # both places that count rows
        self.assertEqual(src.count("#ovr>#sq>:is(button,.dn)'"), 2)


class SideTests(unittest.TestCase):
    """The list beside the map: what stands in it, and that it fits"""
    N = {"tabs": 1, "clear": 0, "suit": 2, "ship": 1, "marks": 0, "doors": 6, "near": 20, "spots": 3, "died": 0, "save": 1, "squad": 0, "guns": 2, "cm": 1, "route": 0, "svc": 1, "svl": 0,
         "jump": 12, "planets": 0, "where": 2, "stops": 5}

    def side(self, room, v="A", n=None, **s):
        s = dict({"map": "site", "foot": True, "combat": False, "small": False, "sq": False, "tab": None, "svc": False, "n": dict(self.N, **(n or {}))}, **s)
        src = M.MINI_MODEL_JS + f"const s={json.dumps(s)},L=sidePlan('{v}',s),F=sideFit(L,s.n,{room});process.stdout.write(JSON.stringify([L.filter(b=>F[b[0]]).map(b=>[b[0],F[b[0]]]),L.filter(b=>F[b[0]]&&b[4]!==9).reduce((a,b)=>a+b[3]+F[b[0]]*SIDE_ROW,0)]))"
        r = subprocess.run([NODE, "-"], input=src, capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr[-600:])
        rows, high = json.loads(r.stdout)
        self.assertLessEqual(high, room)
        return dict(rows), [k for k, _ in rows]

    def test_at_a_site(self):
        self.assertEqual(self.side(460)[1], ["suit", "ship", "doors"])
        rows, order = self.side(238, n={"squad": 3, "marks": 1}, sq=True)
        self.assertEqual(order, ["ship", "marks", "doors"])                # the squad's own rows stand over it
        self.assertGreaterEqual(rows["doors"], 3)

    def test_a_fresh_death_stands_in_every_list(self):
        """2026-12-29: a tester's death was in CSR but not on Kestrel. At a site the list had no spots at all, elsewhere older ones nearby took its place"""
        for m in ("site", "grid", "surf", "sys", "loc"):
            for small in (True, False):
                for foot in (True, False):
                    for room in (124, 238, 460):
                        self.assertIn("died", self.side(room, map=m, small=small, foot=foot, n={"died": 1, "spots": 9, "marks": 3, "route": 5})[1], (m, small, foot, room))
        self.assertEqual(self.side(124, small=True, n={"died": 1})[1], ["died", "ship", "doors"])
        self.assertNotIn("died", self.side(177, foot=False, combat=True, n={"died": 1})[1])
        for m in ("site", "grid", "surf", "sys"):
            for foot in (True, False):
                self.assertEqual(self.side(460, map=m, foot=foot, n={"died": 1})[1][0], "died", (m, foot))       # before the suit and the services

    def test_only_the_latest_death_for_two_hours(self):
        import sc_slate_surf
        src = re.search(r"const DIED_S=.*", sc_slate_surf.SURF_JS).group(0)
        js = src + "const L=[{id:'a',t:100},{id:'b',t:200,last:1}];process.stdout.write(JSON.stringify([diedNow(L,300),diedNow(L,7399),diedNow(L,7400),diedNow([{id:'a',t:1}],2),diedNow(null,1)].map(q=>q&&q.id)))"
        got = subprocess.run([NODE, "-"], input=js, capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(json.loads(got.stdout), ["b", "b", None, None, None], got.stderr[-300:])

    def test_without_a_position_no_nearest(self):
        self.assertEqual(self.side(460, n={"doors": 0})[1], ["suit", "ship"])

    def test_elsewhere_and_the_other_maps(self):
        self.assertEqual(self.side(460, map="grid")[1], ["suit", "ship", "near", "save"])
        self.assertEqual(self.side(460, map="surf")[1], ["svc", "spots", "near", "save"])
        self.assertEqual(self.side(460, map="surf", svc=True, n={"svl": 9})[1], ["svc", "svl", "save"])
        self.assertEqual(self.side(460, map="sys")[1], ["svc", "jump", "spots", "where", "stops"])

    def test_the_system_list_always_ends_with_where_you_are(self):
        self.assertEqual(self.side(150, map="sys", foot=False)[1][-2:], ["where", "stops"])

    def test_flight_and_combat_leave_the_squad_to_its_tiles(self):
        self.assertEqual(self.side(177, foot=False, combat=True)[1], ["guns", "cm"])
        self.assertEqual(self.side(177, foot=False, n={"route": 4}), ({"route": 4}, ["route"]))
        for m in ("site", "grid", "surf", "sys"):
            for combat in (True, False):
                self.assertNotIn("squad", self.side(300, foot=False, map=m, combat=combat, n={"squad": 3})[1])

    def test_the_two_suit_lines_come_together_or_not(self):
        for room in range(90, 320, 5):
            self.assertIn(self.side(room, n={"marks": 1})[0].get("suit"), (None, 2), room)

    def test_small_map(self):
        self.assertEqual(self.side(124, small=True)[1], ["ship", "doors"])
        self.assertEqual(self.side(124, small=True, map="surf")[1], ["ship", "near"])

    def test_the_way_can_always_be_cleared_but_not_in_a_fight(self):
        self.assertEqual(self.side(460, n={"clear": 1})[1][0], "clear")
        self.assertNotIn("clear", self.side(200, foot=False, combat=True, n={"clear": 1})[1])

    def test_never_higher_than_its_room(self):
        n = dict(self.N, squad=8, marks=3, route=6)
        src = M.MINI_MODEL_JS + f"""const n={json.dumps(n)},bad=[];let k=0;for(let room=60;room<480;room+=7)for(const map of ['site','grid','surf','loc','sys'])for(const v of ['A','B'])for(const foot of [true,false])for(const tab of [null,'places'])for(const combat of [true,false]){{
          const L=sidePlan(v,{{map,foot,combat:combat&&!foot,small:false,sq:false,tab,svc:false,n}}),F=sideFit(L,n,room),h=L.filter(b=>F[b[0]]&&b[4]!==9).reduce((a,b)=>a+b[3]+F[b[0]]*SIDE_ROW,0);k++;if(h>room)bad.push([room,map,v,foot,tab,h])}}
          process.stdout.write(JSON.stringify([k,bad]))"""
        k, bad = json.loads(subprocess.run([NODE, "-"], input=src, capture_output=True, text=True, encoding="utf-8", timeout=30).stdout)
        self.assertEqual((k, bad), (60 * 5 * 2 * 2 * 2 * 2, []))

    def test_version_b_has_tabs(self):
        self.assertEqual(self.side(177, "B")[1], ["tabs", "ship", "doors"])
        self.assertEqual(self.side(177, "B", tab="places")[1][:2], ["tabs", "svc"])
        self.assertNotIn("tabs", self.side(124, "B", small=True)[1])

    def test_countdown(self):
        r = subprocess.run([NODE, "-"], input=M.MINI_MODEL_JS + "process.stdout.write(JSON.stringify([20,900,3570,4800,7200,-5].map(sunText)))", capture_output=True, text=True, timeout=30)
        self.assertEqual(json.loads(r.stdout), ["now", "15 min", "1 h", "1 h 20 min", "2 h", "now"])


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
        src = ("const did=[],MB={kind:null,on:false,m:{big:false}},mbWhy=()=>false,Q=()=>null,ovrE={},lay=()=>0,mbShow=()=>0,mbMeasure=()=>1,mbPlace=()=>0;let page='nav',kind=null;"
               "const mbKind=()=>kind,mbDock=k=>{MB.kind=k;MB.on=!!k&&k!=='card'},go=p=>{page=p;did.push(p)},mbHand=b=>did.push(b),document={querySelector:q=>q==='#page-'+page+'.on'?{}:null};" + step +
               "mbStep();kind='col';mbStep();mbStep();kind=null;mbStep();page='sys';kind='col';mbStep();kind=null;page='nav';mbStep();kind='card';mbStep();process.stdout.write(JSON.stringify(did))")
        r = subprocess.run([NODE, "-"], input=src, capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        self.assertEqual(json.loads(r.stdout), ["ship", True])

    def test_one_set_of_map_keys(self):
        """SITE, SURFACE and SPACE over the map, also while a 3D map is the large picture. No SYSTEM for the same thing"""
        import sc_slate_hold
        import sc_slate_main
        self.assertIn("(own?tb('map:surf'", sc_slate_main.MAIN_JS)
        self.assertNotIn("+'SYSTEM'", sc_slate_main.MAIN_JS)
        self.assertIn("if(mb3D()&&v!=='site')browse(v==='sys'?'system':'surf')", M.MINI_JS)
        self.assertIn("'WHOLE SYSTEM':'SPACE'", sc_slate_hold.HOLD_JS)

    def test_a_phone_in_flight_has_the_speed_before_the_squad(self):
        self.assertIn(".ph.mpf.sqh #you{order:2}", M.MINI_CSS)            # the speed has 1

    def test_the_map_keys_stand_above_any_card(self):
        """at the lower edge there is one card or two, of any height"""
        import sc_slate_died
        import sc_slate_hold
        self.assertIn(":is(#plZ,#plS){bottom:calc(var(--cdh,56px) + 18px)}", M.MINI_PAGE_CSS)
        self.assertIn(".ord #sfk{bottom:calc(var(--cdh,56px) + 16px)}", sc_slate_hold.TABS_CSS)
        self.assertIn("setProperty('--cdh',h+'px')", sc_slate_died.DIED_JS)

    def test_the_small_map_goes_along_with_the_3d_map(self):
        self.assertIn("mapMode=k==='surf'&&surfOK(mapView)?'surf':'sys'", M.MINI_JS)
        self.assertIn("K7MAP.d3()?null:holdMap(HOLD,", sc_slate.slate_html())

    def test_on_an_upright_bar_the_cards_leave_the_map_free(self):
        self.assertIn("bottom:calc(13px - var(--mh,0px))}", M.MINI_CSS)                        # below the map, over the ship or the body
        self.assertIn("RTC.contains(c)&&!(MB.kind==='two'&&mbBig())", M.MINI_JS)               # FOLLOW stays at the map's edge

    def test_power_groups_are_lamps(self):
        html = sc_slate.slate_html()
        self.assertIn('<div class="plm ', html)
        self.assertNotIn("data-g=", html)

    def test_a_tap_on_its_way_never_presses_what_came_under_it(self):
        self.assertIn("performance.now()-w.t<MINI.TURN&&on(e)", M.MINI_JS)
        self.assertIn("if(n==='pointerup'&&big)mbTap(true)", M.MINI_JS)

    @unittest.skipUnless(NODE, "node not installed")
    def test_map_leaves_a_combat_view_that_came_by_itself(self):
        """2026-12-31: hit, the fight page opened, 10 s later the map was large again underneath it. MAP did nothing until COMBAT VIEW was pressed"""
        cut = lambda js, a, b: js[js.index(a):js.index(b, js.index(a))]
        view = cut(sc_slate.SLATE_JS, "const CV={", "setInterval(()=>{const was=CV.on")
        hand = cut(M.MINI_JS, "function mbHand(", "const mbKeep")
        key = re.search(r"/\* NAV is the map.*?\*/(if\([^\n]*?\)mbTap\(true\))\}", M.MINI_JS).group(1)
        cv = re.search(r"if\(k==='cv'&&[^\n]*?return true\}", M.MINI_JS).group(0)
        js = ("let foot=false,combat=true,fight=true;const window={AS:{HIT:'maj'}},HOLD={},K7HOLD={big(){}},mbShard=()=>'s',MB={m:{big:true},fight0:false},ftOn=()=>fight&&CV.on,"
              "miniHand=(m,b)=>{m.big=b},mbKeep=()=>{},mbGo=()=>{},mbBig=()=>MB.m.big,mbStep=()=>{};" + view + hand +
              "function mbTap(b){mbHand(b)}const MAP=()=>{" + key + "},COMBAT=()=>{const k='cv';" + cv + "return false},out=[];"
              "const hit=()=>{CV.on=CV.manual=CV.sup=false;MB.m.big=true;window.AS.HIT='maj';cviewSync();out.push(CV.on)};"
              "hit();window.AS.HIT='';cviewSync();MAP();out.push(CV.on,MB.m.big);"          # after the hits: the map on the first press
              "hit();MAP();cviewSync();out.push(CV.on);"                                     # still under fire: it doesn't come back a second later
              "window.AS.HIT='';cviewSync();window.AS.HIT='maj';cviewSync();out.push(CV.on);"  # the next fight shows it again
              "hit();out.push(COMBAT(),CV.manual);"                                          # COMBAT VIEW is on the screen: the key leaves it, see act()
              "fight=false;hit();out.push(COMBAT(),CV.manual);"                              # no fight page here, the map is large: the key brings the ship
              "process.stdout.write(JSON.stringify(out))")
        r = subprocess.run([NODE, "-"], input=js, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr[-900:])
        self.assertEqual(json.loads(r.stdout), [True, False, True, True, False, True, True, False, False, True, True, True])

    def test_nav_is_the_map(self):
        self.assertIn("if(!mbBig()||CV.on)mbTap(true)},true);", M.MINI_JS)
        self.assertNotIn("mbTap(!MB.m.big)", M.MINI_JS)

    def test_a_scrape_never_reaches_the_page_as_danger(self):
        self.assertNotRegex(M.MINI_JS, r"mbDanger=\(\)=>[^;]*a\.hit")

    def test_the_small_ship_shows_its_guns(self):
        self.assertIn(".kb #num>#ng{grid-row:3", M.MINI_CSS)
        self.assertNotIn(".kb #ng,", M.MINI_CSS)

    def test_a_phone_has_the_fresh_death_on_its_map_card(self):
        """its lists stand two screens further down"""
        self.assertIn("function mbHead(){mbDied();", M.MINI_JS)
        self.assertIn("if(!e.target.closest('button'))go('nav')", M.MINI_JS)          # a tap on it doesn't open NAV
        self.assertIn('<button id="mdd" type="button">', M.MINI_JS)
        self.assertIn('#mdd s{width:0;height:0;border:', M.MINI_CSS)               # its arrow has a shape only in the lists otherwise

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
