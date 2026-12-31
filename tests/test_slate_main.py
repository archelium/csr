"""Kestrel's MAIN page: served files, the view turned by hand, what the scene is told, the keys, the loader."""
import gzip
import http.client
import json
import os
import re
import shutil
import subprocess
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_live_files as F  # noqa: E402
import sc_poi_data  # noqa: E402
import sc_slate  # noqa: E402
import sc_slate_main as M  # noqa: E402
import sc_slate_pips  # noqa: E402
import sc_slate_scene as S  # noqa: E402
import sc_slate_steel  # noqa: E402
import sc_stats  # noqa: E402

NODE = shutil.which("node")


def node(src, inp=""):
    r = subprocess.run([NODE, "-e", src], input=inp, capture_output=True, text=True, encoding="utf-8", timeout=60)
    if r.returncode:
        raise AssertionError(r.stderr[-1500:])
    return json.loads(r.stdout)


class FileTests(unittest.TestCase):
    def test_page_asks_for_the_versions_that_are_served(self):
        html = sc_slate.slate_html()
        for path in F.SCRIPTS:
            m = re.search(re.escape(path) + r"\?v=([0-9a-f]{12})", html)
            self.assertTrue(m, path)
            self.assertEqual(m.group(1), F.built()[path][0])

    def test_served_gzipped_and_for_a_year(self):
        code, body, ctype, extra = F.serve("/live/scene.js?v=1")
        self.assertEqual((code, extra["Content-Encoding"]), (200, "gzip"))
        self.assertIn("immutable", extra["Cache-Control"])
        self.assertIn("javascript", ctype)
        self.assertEqual(gzip.decompress(body).decode("utf-8"), F.built()["/live/scene.js"][1])

    def test_page_and_files_stay_under_the_limit(self):
        self.assertLess(len(sc_slate.slate_html()), 700_000)
        for path, (_, txt, _) in F.built().items():
            self.assertLess(len(txt), 428_000, path)       # main.js went over 345 kB with the card for where you died, over 360 with the large map in flight and HOLD's rules, over 370 with the place card down to the keys, over 389 with the fight page, over 414 with MAIN on a phone

    def test_places_of_one_body(self):
        code, body, _, extra = F.serve("/live/places?b=Nyx%20I&v=1")
        rows = json.loads(gzip.decompress(body))
        self.assertEqual((code, len(rows)), (200, len(sc_poi_data.PLACES["Nyx I"])))
        self.assertIn("immutable", extra["Cache-Control"])
        named = [r[6] for r in rows]
        self.assertEqual(named, sorted(named, reverse=True))        # the map opens on the first one
        r = sorted(sum(x * x for x in q[3:6]) ** .5 for q in rows)[len(rows) // 2]
        self.assertLess(abs(r - 1000), 20)                          # km, not metres

    def test_places_of_nowhere(self):
        self.assertEqual(F.serve("/live/places?b=Earth")[0], 404)
        self.assertEqual(F.serve("/live/places")[0], 404)

    def test_scene_carries_the_bodies_not_their_places(self):
        txt = F.built()["/live/scene.js"][1]
        self.assertIn('"Daymar":["stanton","Crusader",295.0', txt)
        self.assertNotIn("Mayday", txt)

    @unittest.skipUnless(NODE, "node not installed")
    def test_scripts_parse(self):
        for path, (_, txt, _) in F.built().items():
            r = subprocess.run([NODE, "--check", "-"], input=txt, capture_output=True, text=True, encoding="utf-8", timeout=60)
            self.assertEqual(r.returncode, 0, path + r.stderr[:400])


class TabletServerTests(unittest.TestCase):
    def setUp(self):
        self.port = sc_stats.start_phone_server([0], key="k1", live=lambda: {}, host="127.0.0.1")
        self.addCleanup(sc_stats.stop_phone_server)

    def get(self, path, cookie=None):
        c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=10)
        c.request("GET", path, headers={"Cookie": cookie} if cookie else {})
        r = c.getresponse()
        b = r.read()
        c.close()
        return r, b

    def test_files_need_the_key(self):
        site = F.sc_sites.spots()[0][0]
        for p in F.SOURCES:
            self.assertEqual(self.get(f"{p}?b=Daymar&i={site}")[0].status, 403, p)
            r, b = self.get(f"{p}?b=Daymar&i={site}&k=k1")
            self.assertEqual(r.status, 200, p)
            self.assertEqual(r.getheader("Content-Encoding"), "gzip")
            self.assertEqual(r.headers.get_all("Cache-Control"), [F.CACHE])
            gzip.decompress(b)

    def test_surface_pictures_come_through_the_link_with_its_key(self):
        """2026-12-27: the page asked for k=body, the link's own k went over it. No tablet got a surface."""
        with mock.patch.object(sc_stats.sc_assets, "get", lambda name, key: b"pic" if (name, key) == ("body-1024", "Nyx I") else None):
            r, b = self.get("/api/pic?kind=body&c=Nyx+I&s=1024&k=k1")
            self.assertEqual((r.status, b), (200, b"pic"))
            self.assertEqual(self.get("/api/pic?kind=body&c=Nyx+I&s=1024")[0].status, 403)
        for path, (_, txt, _) in F.built().items():
            self.assertEqual(re.findall(r"/api/[a-z/]+\\?(?:[^'\"`]*&)?k=", txt), [], path)

    def test_cookie_is_enough(self):
        self.assertEqual(self.get("/live/main.js", f"{sc_stats.PHONE_COOKIE}=k1")[0].status, 200)

    def test_other_answers_are_not_kept(self):
        self.assertEqual(self.get("/live?k=k1")[0].headers.get_all("Cache-Control"), ["no-store"])


@unittest.skipUnless(shutil.which("node"), "node not installed")
class KeyOrderTests(unittest.TestCase):
    def test_folding_guns_follow_their_power(self):
        src = re.search(r"function gunsOut\(.*?\n", M.MAIN_JS).group(0) + re.search(r"KD=\{.*?\};", S.SCENE_JS).group(0).replace("KD=", "const KD=") \
            + re.search(r"function driveOf\(.*?\n", S.SCENE_JS).group(0)
        code = src + """const d=(k,label,kind)=>driveOf({kind:kind||'weapon',label},k);
console.log(JSON.stringify([[gunsOut(true,{powerplants:true,weapons:true}),gunsOut(true,{powerplants:true,weapons:false}),gunsOut(true,{powerplants:false,weapons:true}),gunsOut(true,{}),gunsOut(true,null),gunsOut(false,null)],
[d('ORIG_m80','weapon_mains'),d('ORIG_m80','missile_mains'),d('KRIG_S65_Stingray','cannon'),d('KRIG_S65_Stingray','missile_bay'),d('CRUS_Spirit_A1','bomb_bay'),d('ARGO_MPUV_1T','weapon_arms'),d('ANVL_Hornet_F7C','hardpoint_left_bay'),d('ORIG_m80','gear','gear'),d('x','docking_collar','door')]]))"""
        out = subprocess.run([shutil.which("node"), "-e", code], capture_output=True, text=True)
        self.assertEqual(json.loads(out.stdout or "0"), [[True, False, False, False, False, True],
                         ["guns", "msl", "guns", None, None, None, "msl", "gear", None]], out.stderr[-300:])

    def plan(self, mounts, *lists):
        src = re.search(r"function gunPlan\(.*?\n return out\}\n", S.SCENE_JS, re.S).group(0)
        out = node(src + f"const M={json.dumps(mounts)};console.log(JSON.stringify({json.dumps(lists)}.map(g=>gunPlan(M,g))))")
        return out if len(lists) > 1 else out[0]

    @staticmethod
    def mount(size, stock, x, z=0.0, y=0.0, turret=0):
        return {"port": "p", "size": size, "stock": stock, "p": [x, y, z], "q": [0, 0, 0, 1], "joint": -1, "turret": turret}

    M80 = [mount(5, "KLWE_LaserRepeater_S5", -2.44, -1.5), mount(5, "KLWE_LaserRepeater_S5", 2.44, -1.5),
           mount(4, "KLWE_LaserRepeater_S4", -7.74, -12.25), mount(4, "KLWE_LaserRepeater_S4", 7.76, -12.25)]

    def test_guns_go_to_the_mounts_of_their_size(self):
        b4, b5, k4, k5 = "ESPR_BallisticCannon_S4", "ESPR_BallisticCannon_S5", "KLWE_LaserRepeater_S4", "KLWE_LaserRepeater_S5"
        live = [[b4, "1035302678791", False], [b5, "1035302678798", False], [b5, "1035302678751", False], [b4, "1035302678784", False]]
        full, turned, none, one, twice = self.plan(self.M80, live, live[::-1], [], live[1:2], live + live)
        self.assertEqual(full, [b5, b5, b4, b4])
        self.assertEqual(turned, full)              # the game's order changes from second to second
        self.assertEqual(none, [k5, k5, k4, k4])    # nothing sent: as sold
        self.assertEqual(one, [b5, k5, k4, k4])
        self.assertEqual(twice, full)               # one number, one gun

    def test_two_of_a_kind_go_left_and_right(self):
        m = self.mount
        six = [m(3, "K_S3", -2, 5), m(3, "K_S3", 2, 5), m(3, "K_S3", -4), m(3, "K_S3", 4), m(3, "K_S3", 0, 9), m(2, "K_S2", 0, 1)]
        live = [["A_S3", "11"], ["B_S3", "12"], ["A_S3", "13"], ["B_S3", "14"], ["C_S3", "15"]]
        self.assertEqual(self.plan(six, live), ["A_S3", "A_S3", "B_S3", "B_S3", "C_S3", "K_S2"])
        # what the ship is sold with goes back to where it was
        clipper = [m(3, "GATS_S3", -2, 5), m(3, "GATS_S3", 2, 5), m(3, "AMRS_S3", -9), m(3, "AMRS_S3", 9)]
        live = [["AMRS_S3", "404"], ["GATS_S3", "447"], ["AMRS_S3", "458"], ["GATS_S3", "487"]]
        self.assertEqual(self.plan(clipper, live), ["GATS_S3", "GATS_S3", "AMRS_S3", "AMRS_S3"])

    def test_turrets_and_smaller_guns(self):
        m = self.mount
        ship = [m(4, "T_S4", -1, 0, 3, 1), m(4, "T_S4", 1, 0, 3, 1), m(4, "P_S4", -3), m(4, "P_S4", 3)]
        pilot, gunner, both, small = self.plan(ship, [["X_S4", "1", False], ["X_S4", "2", False]], [["Y_S4", "3", True], ["Y_S4", "4", True]],
                                               [["X_S4", "1", False], ["Y_S4", "3", True], ["X_S4", "2", False], ["Y_S4", "4", True]],
                                               [["Z_S3", "5", False]])
        self.assertEqual(pilot, ["T_S4", "T_S4", "X_S4", "X_S4"])
        self.assertEqual(gunner, ["Y_S4", "Y_S4", "P_S4", "P_S4"])
        self.assertEqual(both, ["Y_S4", "Y_S4", "X_S4", "X_S4"])
        self.assertEqual(small.count("Z_S3"), 1)
        self.assertEqual(self.plan(ship, [["TOOL", "9", False], ["BIG_S6", "8", False]]), ["T_S4", "T_S4", "P_S4", "P_S4"])

    def test_tablets_fill_the_screen_to_the_bottom(self):
        """2026-12-27: an empty strip as high as the iPad's home bar, back after beta.20."""
        import sc_slate_steel
        with open(sc_slate_steel.__file__, encoding="utf-8") as fh:
            css = fh.read()
        rules = re.findall(r"#app:not\(\.phone\)\{margin:([^;]*);", css)
        self.assertEqual(len(rules), 1)
        self.assertNotIn("inset-bottom", rules[0])

    def test_nav_surface_points_match_its_markers(self):
        """The picture behind the NAV map: the ground under a marker is the marker's own spot, in both views."""
        import sc_slate_surf
        at = re.search(r"const navAt=.*?\n", S.SCENE_JS).group(0)
        code = sc_slate_surf.SURF_MODEL_JS + at + """
const u=surfUnit([-44.8,698,-715]),v=surfUnit([-60,712,-690]),A=surfAxes(u),B={r:1000},w=surfTo(B,u,v),km=80,b=w.b*SRAD,off=p=>Math.hypot(p[0]-v[0],p[1]-v[1],p[2]-v[2])*1000;
const n=navAt(Math.sin(b)*w.km/km,Math.cos(b)*w.km/km,{near:true,km,r:1000,u,e:A.e,n:A.n}),g=navAt(surfDot(v,A.e)*2,surfDot(v,A.n)*2,{near:false,z:2,u,e:A.e,n:A.n});
console.log(JSON.stringify([off(n)<.05,off(g)<.05,navAt(.9,.9,{near:false,z:1,u,e:A.e,n:A.n})]))"""
        r = subprocess.run([shutil.which("node"), "-e", code], capture_output=True, text=True)
        self.assertEqual(json.loads(r.stdout or "0"), [True, True, None], r.stderr[-400:])

    def test_a_bed_on_a_ship_without_gunner_seat(self):
        """The heading flipped between HULL and SHIP HULL every second in the Zeus ES's bed."""
        import sc_slate
        with open(sc_slate.__file__, encoding="utf-8") as fh:
            src = re.search(r"function seatFor\(.*?\n", fh.read()).group(0)
        code = src + "console.log(JSON.stringify([seatFor('crew',false),seatFor('crew',true),seatFor('gunner',false),seatFor(null,true),seatFor('foot',false),seatFor('eva',true)]))"
        out = subprocess.run([shutil.which("node"), "-e", code], capture_output=True, text=True).stdout
        self.assertEqual(json.loads(out), ["pilot", "gunner", "pilot", "pilot", "foot", "eva"])

    def test_the_display_reminder(self):
        src = re.search(r"function dispHint\(.*?\n", M.MAIN_JS).group(0)
        code = "const DSP={msg:'',keep:0},dspLevel=()=>1,ic=k=>'';" + src + "const f=(live,display)=>dispHint({live,log:{server:{display}}}).includes('data-a=\"dsp:1\"');" \
            "console.log(JSON.stringify([f(true,false),f(true,true),f(true,null),f(false,false),dispHint({live:true,log:null})]))"
        out = subprocess.run([shutil.which("node"), "-e", code], capture_output=True, text=True).stdout
        self.assertEqual(json.loads(out), [True, False, False, False, ""])

    def test_ping_sits_under_nav_and_scm(self):
        src = re.search(r"function pingUnder\(.*?\n", M.MAIN_JS).group(0)
        code = src + """const k=s=>s.split(' ').map(i=>i==='nav'||i==='ping'?{sg:[['press:'+i]]}:{i}),n=x=>x.sg?x.sg[0][0].slice(6):x.i;
const f=(s,c)=>pingUnder(k(s),c).map(n).indexOf('ping');
console.log(JSON.stringify([f('nav guns qt gear wings vtol ping doors locks lights atc destr',6),f('nav guns qt gear ping doors locks lights atc power destr',3),f('nav qt ping',6),f('qt gear ping doors locks lights',3)]))"""
        out = subprocess.run([shutil.which("node"), "-e", code], capture_output=True, text=True).stdout
        self.assertEqual(json.loads(out), [6, 3, 2, 2])


@unittest.skipUnless(NODE, "node not installed")
class SpinTests(unittest.TestCase):
    """the ship turned by hand"""

    def js(self, body):
        return node("const module={exports:{}};" + S.SPIN_JS + "const K=module.exports;const run=(o,t0,t1,f)=>{for(let t=t0;t<t1;t+=.02){spinTick(o,.02,t);f&&f(o,t)}};"
                    "process.stdout.write(JSON.stringify((()=>{" + body + "})()))")

    def test_all_the_way_round_and_under_the_hull(self):
        got = self.js("const o=spinNew();spinGrab(o,0);for(let i=0;i<100;i++)spinDrag(o,10,-10,.02,0);return [o.yaw,o.pit,o.el]")
        self.assertGreater(got[0], 360)
        self.assertEqual(got[1], got[2][0])         # held at the lowest view

    def test_runs_on_a_little_then_goes_back(self):
        got = self.js("const o=spinNew();spinGrab(o,0);for(let i=0;i<10;i++)spinDrag(o,8,0,.02,0);const y0=o.yaw;spinDrop(o,.01,0);run(o,0,2);const y1=o.yaw;"
                      "run(o,2,5.9);const y2=o.yaw;run(o,5.9,6.5);const y3=o.yaw,b=o.home!=null;run(o,6.5,7.2);return [y0,y1,y2,y3,b,o.yaw,o.pit,o.zm,spinAway(o)]")
        self.assertGreater(got[1], got[0] + 5)
        self.assertAlmostEqual(got[1], got[2], delta=2)
        self.assertTrue(0 < got[3] < got[2] and got[4])
        self.assertEqual(got[5:], [0, 0, 1, False])

    def test_a_finger_that_rests_leaves_no_push(self):
        got = self.js("const o=spinNew();spinGrab(o,0);for(let i=0;i<10;i++)spinDrag(o,8,0,.02,0);const y=o.yaw;spinDrop(o,.3,.5);run(o,.5,3);return o.yaw-y")
        self.assertEqual(got, 0)

    def test_never_back_while_the_finger_is_down(self):
        got = self.js("const o=spinNew();spinGrab(o,0);spinDrag(o,60,20,.02,0);const y=o.yaw;run(o,0,30);return [o.yaw-y,o.down,o.home]")
        self.assertEqual(got, [0, True, None])

    def test_home_at_once_takes_the_finger_off(self):
        # double tap, or a red state came up
        got = self.js("const o=spinNew();spinGrab(o,0);spinDrag(o,900,-90,.02,0);const g=spinHome(o,1),y=o.yaw;run(o,1,2.1);return [g,Math.abs(y)<=180,o.down,o.yaw,o.pit,spinHome(o,3)]")
        self.assertEqual(got, [True, True, False, 0, 0, False])

    def test_zoom_has_limits_and_goes_back_too(self):
        got = self.js("const o=spinNew();for(let i=0;i<50;i++)spinZoom(o,.9,0);const a=o.zm;for(let i=0;i<50;i++)spinZoom(o,1.2,0);const b=o.zm;run(o,0,7.2);return [a,b,o.zm,o.lim]")
        self.assertEqual(got[:2], got[3])
        self.assertEqual(got[2], 1)

    def test_idle_after_the_return(self):
        got = self.js("const o=spinNew();let n=0;spinGrab(o,0);spinDrag(o,60,0,.02,0);spinDrop(o,.3,0);run(o,0,8);for(let t=8;t<12;t+=.02)if(spinTick(o,.02,t))n++;return n")
        self.assertEqual(got, 0)

    def test_the_circle(self):
        got = self.js("const c=spinHit(810,446,[44,246,14,6]);return [c,spinIn(c,[c.x,c.y]),spinIn(c,[c.x+c.r+1,c.y]),spinIn(c,[60,60]),spinIn(c,[780,200])]")
        self.assertEqual(got[1:], [True, False, False, False])      # not over the hull number, not over the list

    def test_wired_to_red_states_and_labels(self):
        self.assertIn("if(SC)SC.home()", M.MAIN_JS)
        for k in ("K2.lw==='pull'?'pull'", "S.mis?'mis'", "waOn()?'ma'", "K2.lv[x]===2"):
            self.assertIn(k, M.MAIN_JS)


@unittest.skipUnless(NODE, "node not installed")
class ModelTests(unittest.TestCase):
    def js(self, body, extra=""):
        return node("const module={exports:{}};" + M.MAIN_MODEL_JS + extra + "process.stdout.write(JSON.stringify((()=>{" + body + "})()))")

    def test_shield_sides_go_round_clockwise(self):
        self.assertEqual(self.js("return [m3Sides({F:1,B:2,L:3,R:4}),m3Sides({S:7}),m3Sides({F:null,B:null,L:null,R:null})]"),
                         [[1, 4, 2, 3], [7, 7, 7, 7], [None] * 4])

    # local tops of the line above .6, one per beat
    BEATS = "const tops=O=>O.filter((q,i)=>i&&i<O.length-1&&q[1]>.6&&q[1]>=O[i-1][1]&&q[1]>O[i+1][1]);"

    def test_a_new_heart_rate_leaves_the_drawn_beats_alone(self):
        """2026-12-27: the game sends 58.9, 60.1, 59.5 ... about once a second and the whole line jumped with each."""
        got = self.js(self.BEATS + """const E={t:0,s:[]},R=[58.9,60.1,59.5,60.2,59.6,61,59.8,120,60];let was=null,worst=0,n=0;
            for(let k=0;k<30*18;k++){ecgStep(E,1/30,R[Math.floor(k/30)%9]);if(k<150)continue;const T=tops(ecgLine(E,300)).map(q=>q[0]);
              if(was)for(const x of T){if(x>290||x<5)continue;const d=Math.min(...was.map(y=>Math.abs(y-2.5-x)));worst=Math.max(worst,d);n++}was=T}
            return [worst,n]""")
        self.assertLess(got[0], .7)                 # it only scrolls, 2.5 px a picture
        self.assertGreater(got[1], 1000)

    def test_every_spike_keeps_its_height(self):
        for bpm in (60, 110, 180):
            low, n = self.js(self.BEATS + "const E={t:0,s:[]};let low=9,n=0;for(let k=0;k<300;k++){ecgStep(E,.0337,%d);if(k<150)continue;"
                             "for(const q of tops(ecgLine(E,260))){low=Math.min(low,q[1]);n++}}return [low,n]" % bpm)
            self.assertGreater(low, .9, bpm)
            self.assertGreater(n, 400)

    def test_gear_states_of_the_recordings(self):
        self.assertEqual(self.js("return ['DEPLOYED','DEPLOYING','RETRACTING','RETRACTED',null].map(m3Out)"), [1, 1, 0, 0, None])

    def test_only_a_new_red_state_closes_the_map(self):
        self.assertEqual(self.js("return [m3Fresh([],['hull']),m3Fresh(['hull'],['hull']),m3Fresh(['hull'],['hull','mis']),m3Fresh(['hull'],[])]"),
                         [True, False, True, False])

    def test_worn_pieces_become_one_mesh(self):
        got = self.js("const p=(x,s)=>({pos:new Uint16Array([x<<12|0,0,0,x<<12|4095,4095,4095]),idx:new Uint16Array([0,1,1]),nv:2,q:[1/4095,1/4095,1/4095,s,s,s],cen:[null,null,x===2?[1,2,3,4]:null]});"
                      "const m=figMerge([p(0,0),p(2,1)]);const at=i=>[0,1,2].map(a=>+(((a?m.pos[i*3+a]:m.pos[i*3]&4095)*m.q[a]+m.q[a+3])).toFixed(2));"
                      "return [m.nv,[...m.idx],[0,1,2,3].map(i=>m.pos[i*3]>>12),[0,1,2,3].map(at),m.cen[2]]")
        self.assertEqual(got, [4, [0, 1, 1, 2, 3, 3], [0, 0, 2, 2], [[0, 0, 0], [1, 1, 1], [1, 1, 1], [2, 2, 2]], [1, 2, 3, 4]])


@unittest.skipUnless(NODE, "node not installed")
class KeyTests(unittest.TestCase):
    """which keys the deck has: POWER always when the page can open, FLIGHT READY in QUANTUM's place while cold"""

    def deck(self, ids, master=True, ops=2, cold=False, power=True, seat="pilot", cells=12):
        js = sc_slate_pips.PIPS_JS
        js = js[js.index("BTN.pgp={"):]
        js = js[:js.index("(buildDeck);") + 12]
        src = ("const BTN={},PGC={s:%s};let seat=%s;const pgOk=()=>%s;let buildDeck=()=>({master:%s,ops:Array(%d).fill('x'),list:%s.map(id=>({id,kind:['eject','destr'].includes(id)?'guard':'tog'}))});"
               % (json.dumps(cold), json.dumps(seat), json.dumps(power), json.dumps(master), ops, json.dumps(ids.split())))
        return node(src + js + "process.stdout.write(JSON.stringify(buildDeck(%d).list.map(b=>b.id)))" % cells)

    def test_power_page_key(self):
        self.assertEqual(self.deck("qt gear wings ping doors locks lights atc hail coupled power destr"), "qt gear wings ping doors locks lights atc pgp destr".split())

    def test_cold_ship_keeps_both(self):
        # Asgard with its engines off (2026-12-26)
        self.assertEqual(self.deck("qt gear ping doors locks lights atc power destr", cold=True)[0], "fr")
        self.assertIn("pgp", self.deck("qt gear ping doors locks lights atc power destr", cold=True))

    def test_rover_gets_it_too(self):
        # the Spartan sends no power block and has no quantum key (2026-12-26)
        self.assertEqual(self.deck("ping doors locks lights power destr", master=False, ops=0), "ping doors locks lights pgp destr".split())

    def test_guards_never_go(self):
        got = self.deck("qt gear wings vtol ping doors locks lights atc hail coupled power eject destr")
        self.assertEqual(got[-2:], ["eject", "destr"])
        self.assertLessEqual(len(got), 10)


class PageTests(unittest.TestCase):
    def test_nav_holds_the_guns_back(self):
        # 2026-12-27: GUNS and SCM looked live in NAV
        self.assertIn("o=jbOp(q,STATE.master)", M.MAIN_JS)     # no GUNS key in NAV at all

    def test_a_tap_never_drops_a_jump(self):
        self.assertIn("if(v==='qt'&&(MODEL.flight.quantum||{}).state==='traveling')break;", M.MAIN_JS)

    def test_nav_shields_are_off_not_damaged(self):
        self.assertIn("S.off=no||holoNavOff()||k2GenOff()", M.MAIN_JS)

    def test_a_rebuilt_column_is_drawn_again(self):
        # toggling full screen on the iPad: same size, new canvas
        self.assertIn("LAYK=k;HC.last=''", M.MAIN_JS)
        self.assertIn("SCALE_=pageZ;", M.MAIN_JS)

    def test_guards_need_two_taps(self):
        self.assertIn("case'guard':guardTap(v)", M.MAIN_JS)
        self.assertNotIn("press:eject", M.MAIN_JS)
        self.assertIn("(BTN[id]||{}).kind==='guard')guardTap(id)", sc_slate.sc_slate_warn.WARN_JS)

    def test_model_loader_waits_longer_each_time(self):
        js = S.SCENE_JS
        self.assertIn("r.status===404", js)
        self.assertIn("Retry-After", js)
        self.assertIn("3*2**n", js)

    def test_lamps_are_no_keys(self):
        css = M.MAIN_CSS
        self.assertIn(".ann i,.ann i.rd,.ann i.am{", css)
        for block in re.findall(r"\.(?:lmp|chip|ann i)[^{]*\{([^}]*)\}", css):
            self.assertNotIn("var(--caps)", block)
            self.assertNotIn("var(--cap)", block)


class RecolorTests(unittest.TestCase):
    def test_teal_becomes_steel(self):
        r = sc_slate_steel.recolor
        self.assertEqual(r("a{color:#5bd1e6;border:1px solid rgba(91,209,230,.4)}"), "a{color:#d6dfe8;border:1px solid rgba(214,223,232,.4)}")

    def test_meaning_stays(self):
        r = sc_slate_steel.recolor
        for c in ("#ffb347", "#5aa0ff", "#4fb3c8", "#ff2d43"):
            self.assertEqual(r(c), c)

    def test_ids_are_not_colors(self):
        for s in ("$('#deck')", "href=\"#i-ea\"", "&#39;"):
            self.assertEqual(sc_slate_steel.recolor(s), s)


class TabKeyTests(unittest.TestCase):
    def test_the_tabs_fill_the_side_and_a_phone_keeps_its_bar(self):
        html = sc_slate.slate_html()
        self.assertIn("#app:not(.phone) .osb.osb{clip-path:none;flex:1 1 0!important", html)
        self.assertIn("grid-template-columns:88px minmax(0,1fr)", html)
        self.assertIn("#app:not(.phone) .osb.osb.on{color:#0b0d10!important;background:var(--lit)", html)

    def test_feed_counts_what_is_new(self):
        html = sc_slate.slate_html()
        fn = re.search(r"let feedNew=0;function feedBadge\(open\)\{.*?\n", html).group(0)
        r = subprocess.run([shutil.which("node") or "node", "-e", "const e={style:{}},$=()=>e,needs=[{done:''},{done:'x'}],o=[];" + fn +
                            "for(const n of[0,4,140]){feedNew=n;feedBadge();o.push(e.textContent+'')}feedNew=0;feedBadge(0);o.push(e.style.display);process.stdout.write(JSON.stringify(o))"], capture_output=True, text=True, timeout=30)
        self.assertEqual(json.loads(r.stdout), ["1", "4", "99+", "none"])
        self.assertIn("unread=feedNew=0;feedBadge()", html)


if __name__ == "__main__":
    unittest.main()
