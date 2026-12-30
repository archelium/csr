"""SURFACE map: the spot on Nyx I from the star-system position, and its sunrise and sunset."""
import json
import math
import os
import re
import shutil
import subprocess
import sys
import unittest
import xml.etree.ElementTree as ET

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_slate  # noqa: E402
import sc_slate_surf  # noqa: E402
from sc_slate_marks import MARKS  # noqa: E402
sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "tools"))
import build_surface_marks  # noqa: E402

NODE = shutil.which("node")
# r_displayinfo 4 on 2026-12-25: (UTC as unix time, star-system position in Gm, planet position in m)
AT_1703 = (1798193005, {"x": 6.46897932, "y": -3.7938044115, "z": -0.0007014838}, [-702561.5, -147084.2, -701483.8])
AT_1833 = (1798198422, {"x": 6.470004659, "y": -3.7946934488, "z": -0.0007018529}, [-703272.96, -141525.84, -701852.88])


@unittest.skipUnless(NODE, "node not installed")
class SurfTests(unittest.TestCase):
    def js(self, expr):
        src = ("const module={exports:{}};" + sc_slate_surf.SURF_MODEL_JS + "const B=SURF_SUN['Nyx I'];"
               "process.stdout.write(JSON.stringify(%s))" % expr)
        r = subprocess.run([NODE, "-e", src], capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_the_game_says_the_same_spot(self):
        # the phase comes from a reading at 03:00:55 UTC on another shard
        for t, gm, m in (AT_1703, AT_1833):
            km = self.js("surfTo(B,surfFix(B,%s,%d).u,surfUnit(%s)).km" % (json.dumps(gm), t, json.dumps(m)))
            self.assertLess(km, 1.0)

    def test_pins_that_touch_join(self):
        got = self.js("surfJoin([['a',10,10,false],['b',13,12,false],['c',40,10,false],['m',11,11,true]],7)")
        self.assertEqual(got, [["a", 10, 10, 1], ["c", 40, 10, 0], ["m", 11, 11, 0]])      # a mission's pin always shows

    def test_mission_places_that_share_a_name(self):
        """SC 5.0, 2026-12-28: "Go To Campsite" went to a campsite 2,710 km away, the marker stood 11 km off"""
        base = "[['Campsite',416650,566670,718570,'xs'],['Necro',1000,0,0,'cache'],['Post',5000,0,0,'outpost'],['Post',90000,0,0,'outpost']]"
        goals = ("[{name:'Campsite',area:'Last County',xyz:[-686520,-236693,-691806]},{name:'Campsite',area:'Vera Rest',xyz:[-639095,-395203,-666079]},"
                 "{name:'Necro',area:'X',xyz:[1200,0,0]},{name:'Post',area:'Hill',xyz:[5100,0,0]},{name:'Fort',area:'Y',xyz:[1,2,300000]},{name:'Campsite',area:'Last County',xyz:[-686500,-236693,-691806]}]")
        got = self.js("surfGoals(%s,%s)" % (base, goals))
        self.assertEqual(got["names"], ["Campsite, Last County", "Campsite, Vera Rest", "Necro", "Post, Hill", "Fort", "Campsite, Last County"])
        rows = {r[0]: r[1:4] for r in got["rows"]}
        self.assertEqual(rows["Campsite, Last County"], [-686520, -236693, -691806])
        self.assertEqual(rows["Campsite"], [416650, 566670, 718570])      # still on the map, without a mission
        self.assertEqual((rows["Post, Hill"], rows["Post"]), ([5100, 0, 0], [90000, 0, 0]))
        self.assertEqual(len(got["rows"]), 7)
        self.assertEqual(self.js("(b=>surfGoals(b,[]).rows===b)(%s)" % base), True)

    def test_new_hamlet(self):
        got = self.js("surfTo(B,surfUnit(%s),surfUnit([-705537,-135641,-700525]))" % json.dumps(AT_1833[2]))
        self.assertAlmostEqual(got["km"], 6.4, delta=1)

    def fly(self, gs, course, nose, secs=120, stop=None):
        """a flight with whole-kilometre readings every 7 s: [furthest off (tracked), furthest off (last reading), biggest step km, ok at the end]"""
        return self.js("""(()=>{let u=surfUnit([-702,-141,-702]),S=null,fix=null,o=[0,0,0],was=null;const step=(u,km,b)=>{const A=surfAxes(u);return surfUnit([0,1,2].map(i=>u[i]+(A.e[i]*Math.sin(b*SRAD)+A.n[i]*Math.cos(b*SRAD))*km/B.r))};
          for(let k=0;k<%d;k++){const t=1000+k*.5,gs=%s&&k*.5>%s?0:%d;u=step(u,gs*.5/1000,%d);if(k%%14===0){const p=u.map(x=>Math.round(x*B.r));fix={u:surfUnit(p),t}}
           S=surfTrack(S,B,fix,{gs,h:%d},t);if(k>80){o[0]=Math.max(o[0],surfTo(B,S.u,u).km);o[1]=Math.max(o[1],surfTo(B,fix.u,u).km);o[2]=Math.max(o[2],surfTo(B,was,S.u).km)}was=S.u}
          return [...o,S.ok]})()""" % (secs * 2, "true" if stop else "false", stop or 0, gs, course, nose))

    def test_marker_moves_between_readings(self):
        off, last, step, ok = self.fly(900, 60, 60)
        self.assertTrue(ok)
        self.assertLess(off, 1.6)
        self.assertGreater(last, 5.5)       # what the map showed before
        self.assertLess(step, 0.8)          # 0.45 km of flight per step and a little easing

    def exact(self, course, nose, secs=300, every=None, km=.001):
        """A flight at 200 m/s with an exact reading at the start, and every so many seconds: [km off at the end, error it claims, ok]"""
        return self.js("""(()=>{const M=SURF_SUN.Daymar;let u=surfUnit([153,-201,149]),S=null,fix=null;const step=(u,km,b)=>{const A=surfAxes(u);return surfUnit([0,1,2].map(i=>u[i]+(A.e[i]*Math.sin(b*SRAD)+A.n[i]*Math.cos(b*SRAD))*km/M.r))};
          for(let k=0;k<%d;k++){const t=1000+k*.5;if(k)u=step(u,.1,%d);if(k===0||%d&&k%%%d===0)fix={u:u.slice(),t,err:%s};S=surfTrack(S,M,fix,{gs:200,h:%d},t)}
          return [surfTo(M,S.u,u).km,S.err,S.ok]})()""" % (secs * 2, course, every or 0, (every or 1) * 2, km, nose))

    def test_one_exact_reading_lasts(self):
        off, err, ok = self.exact(60, 60)
        self.assertTrue(ok)
        self.assertLess(off, .3)                                # 60 km further, before it stayed where it was
        self.assertAlmostEqual(err, .6, delta=.05)              # one percent of the way

    def test_a_new_exact_reading_is_taken_at_once(self):
        off, err, ok = self.exact(60, 60, 301, every=100)
        self.assertTrue(ok)
        self.assertLess(off, .01)
        self.assertLess(err, .05)

    def test_opened_in_mid_flight(self):
        """Where the ship went before the page was open is not known. A reading of a moment ago is close enough to count back."""
        late = lambda age: self.js("(()=>{const M=SURF_SUN.Daymar,u=surfUnit([153,-201,149]);let S=null;for(let k=0;k<9;k++)S=surfTrack(S,M,{u,t:1000,err:.001},{gs:200,h:90},1000+%s+k*.5);return [S.ok,S.err,surfTo(M,u,S.u).km]})()" % age)      # noqa: E731
        self.assertEqual(late(90), [False, None, 0])
        ok, err, km = late(2)
        self.assertTrue(ok)
        self.assertAlmostEqual(km, 1.2, delta=.05)              # 6 s at 200 m/s

    def test_sideways_with_exact_readings(self):
        off, err, ok = self.exact(60, 150, 304, every=100)
        self.assertFalse(ok)                                    # the way between two readings says otherwise
        self.assertAlmostEqual(off, .6, delta=.15)              # the reading as it is, 3 s old

    def test_wrong_heading_is_noticed(self):
        off, last, step, ok = self.fly(900, 60, 150)
        self.assertFalse(ok)
        self.assertAlmostEqual(off, last, delta=0.05)   # the readings as they are

    def test_stopping(self):
        off, _, _, _ = self.fly(600, 200, 200, stop=60)
        self.assertLess(off, 1.8)

    def test_no_speed_no_guess(self):
        got = self.js("(()=>{const u=surfUnit([-702,-141,-702]),f={u,t:10};let S=surfTrack(null,B,f,{gs:900,h:0},10);S=surfTrack(S,B,f,null,11);return [S.ok,surfTo(B,S.u,u).km]})()")
        self.assertEqual(got, [False, 0])

    def test_day_and_night(self):
        day = self.js("surfSun(B,surfUnit(%s),%d)" % (json.dumps(AT_1703[2]), AT_1703[0]))
        night = self.js("surfSun(B,surfUnit(%s),%d)" % (json.dumps(AT_1833[2]), AT_1833[0]))
        self.assertTrue(day["day"])
        self.assertAlmostEqual(day["elev"], 38.5, delta=1)
        self.assertFalse(night["day"])
        self.assertEqual((day["next"], night["next"]), ("sunset", "sunrise"))
        self.assertAlmostEqual(night["s"] / 60, 33.7, delta=1)

    def test_countdown_ends_at_the_horizon(self):
        got = self.js("[0,1,2,3,4,5,6].map(i=>{const u=surfUnit([Math.cos(i),Math.sin(i),i/9-.3]),t=1798198422+i*777,"
                      "s=surfSun(B,u,t),e=surfSun(B,u,t+s.s);return [Math.abs(e.elev)<.01,s.s>0&&s.s<=2.48*1800+1,"
                      "surfSun(B,u,t+s.s+30).day===!s.day]})")
        self.assertTrue(all(all(x) for x in got), got)

    # ---- sunAhead: a place now, below a ship, at arrival
    HUB = [-693671, -239756, -683592]       # Covalex Hub G7DD04, Nyx I

    def test_sunrise_the_game_showed(self):
        """2026-12-28, stood outside at G7DD04: it cooled until 11:59:26 UTC, then warmed. That turn is the sunrise"""
        got = self.js("sunAhead({body:'Nyx I',u:%s,t:%d})" % (self.HUB, 1798459166 - 786))
        self.assertEqual((got["day"], got["next"], got["pole"]), (False, "sunrise", False))
        self.assertAlmostEqual(got["at"], 1798459166, delta=5)
        self.assertAlmostEqual(got["s"], 786, delta=5)

    def test_microtech_from_the_angle_read_in_the_game(self):
        """New Babbage, the horizon worked out here from the angle alone. No sunset was watched there yet"""
        a0, t0, h, c = 118.74694122607491, 1798369569.127, 4.12, sc_slate_surf._BODIES["microTech"]["c"]
        x, y, z = 520723, 419364, 743655
        star, spot = math.degrees(math.atan2(-c[1], -c[0])), math.degrees(math.atan2(y, x)) + a0       # both seen from outside at t0
        past = (spot - star) % 360
        want = ("sunset", (90 - past) % 360) if past < 90 or past > 270 else ("sunrise", 270 - past)
        got = self.js("sunAhead({body:'microTech',u:%s,t:%r})" % ([x, y, z], t0))
        self.assertEqual(got["next"], want[0])
        self.assertAlmostEqual(got["s"], want[1] / 360 * h * 3600, delta=1)

    def test_a_later_reading_of_nyx(self):
        """Read by CSR in the game on 2026-12-29, 113 hours after the one in use"""
        a, b = self.js("(()=>{const q={body:'Nyx I',u:%s,t:1798573212},a=sunAhead(q).at;surfTurns({'Nyx I':[139.16562434507037,1798573212.16]});return [a,sunAhead(q).at]})()" % self.HUB)
        self.assertAlmostEqual(a, b, delta=5)

    def test_agrees_with_todays_display(self):
        got = self.js("(()=>{let n=0,far=0,off=[];for(const k in SURF_SUN)for(let i=0;i<60;i++){const B=SURF_SUN[k],la=(i*37%169-84)*SRAD,lo=i*2.4,u=[Math.cos(la)*Math.cos(lo),Math.cos(la)*Math.sin(lo),Math.sin(la)],"
                      "t=1798198422+i*977,a=surfSun(B,u,t),b=sunAhead({body:k,u:u.map(v=>v*B.r*1e3),t});if(!a!==!b)off.push(k);if(!a||!b)continue;n++;far=Math.max(far,Math.abs(a.s-b.s),Math.abs(a.elev-b.elev));if(a.day!==b.day||a.next!==b.next)off.push(k)}return [n,far,off]})()")
        self.assertEqual((got[0], got[2]), (17 * 60, []))
        self.assertLess(got[1], .001)

    def test_agrees_with_csrs_places(self):
        import sc_csr_places
        src = sc_csr_places.PLACES_JS
        fn = src[src.index("function sunHour("):src.index("const inTime=")]
        got = self.js("(()=>{const PLC={turn:{}},PLN={},pBody=i=>[i.b],pXyz=i=>i.x;for(const k in SURF_SUN){const L=surfLit(SURF_SUN[k]);PLC.turn[k]=L?{...L}:null}%s;"
                      "return Object.keys(SURF_SUN).map((k,i)=>{const x=[3e5*Math.cos(i),3e5*Math.sin(i),2e5],a=sunAt({b:k,x}),b=sunAhead({body:k,u:x,t:Date.now()/1000});"
                      "return !a||!b?!a===!b:a[0].toLowerCase()===b.next&&Math.abs(a[1]-b.s)<1})})()" % fn)
        self.assertEqual(got, [True] * 29)

    def test_a_position_in_space_needs_no_turn(self):
        for t, gm, m in (AT_1703, AT_1833):
            a, b = self.js("[sunAhead({body:'Nyx I',u:%s,t:%d}),sunAhead({sys:'nyx',gm:%s,t:%d})]" % (json.dumps(m), t, json.dumps(gm), t))
            self.assertEqual((a["body"], a["next"]), (b["body"], b["next"]))
            self.assertAlmostEqual(a["s"], b["s"], delta=5)
        # 300 km up is the ground below. Monox has no known turn, its place doesn't know, the ship over it does
        got = self.js("(()=>{const c=SURF_SUN.Monox.c,at=k=>({x:c[0]-c[0]/Math.hypot(...c)*k/1e6,y:c[1]-c[1]/Math.hypot(...c)*k/1e6,z:c[2]}),q=k=>sunAhead({sys:'pyro',gm:at(k),t:1798198422});"
                      "return [q(530),q(830),q(1100),sunAhead({body:'Monox',u:[1,0,0],t:1798198422})]})()")
        self.assertEqual([got[2], got[3]], [None, None])
        for g in got[:2]:                                                    # the star straight above: noon, a quarter turn to go
            self.assertEqual((g["body"], g["day"], g["next"]), ("Monox", True, "sunset"))
            self.assertAlmostEqual(g["s"], 3.11 * 900, delta=1)

    def test_at_arrival(self):
        got = self.js("[0,1800,4000,9000].map(e=>{const q={body:'Nyx I',u:%s,t:1798458380},a=sunAhead({...q,eta:e}),b=sunAhead({...q,t:q.t+e});return [a.day===b.day,a.next===b.next,Math.abs(a.s-b.s)<.01,Math.abs(a.at-b.at)<.01,a.day]})" % self.HUB)
        self.assertEqual([g[:4] for g in got], [[True] * 4] * 4)
        self.assertEqual([g[4] for g in got][:2], [False, True])             # leaves at night, lands by day

    def test_near_a_pole_no_time(self):
        got = self.js("[90,-90,86,-86,84,-84].map(d=>sunAhead({body:'Nyx I',u:[Math.cos(d*SRAD),0,Math.sin(d*SRAD)],t:1798458380}))")
        for g in got[:4]:
            self.assertEqual((g["pole"], g["day"], g["next"], g["s"], g["at"]), (True, None, None, None, None))
        for g in got[4:]:
            self.assertFalse(g["pole"])
            self.assertGreater(g["s"], 0)

    def test_nothing_known(self):
        got = self.js("[{},{body:'Nowhere',u:[1,0,0],t:9},{body:'Bloom',u:[1,0,0],t:9},{body:'Fuego',u:[1,0,0],t:9},{body:'Nyx I',t:9},{body:'Nyx I',u:[1,0,0]},{sys:'nyx',gm:{x:null},t:9},{sys:'nyx',gm:{x:1,y:1,z:0},t:9},{sys:'none',gm:{x:1,y:1,z:0},t:9}].map(sunAhead)")
        self.assertEqual(got, [None] * 9)

    def test_known_bodies(self):
        got = self.js("Object.keys(SURF_SUN).filter(k=>sunAhead({body:k,u:[1,0,0],t:1798198422}))")
        self.assertEqual({sc_slate_surf._BODIES[n]["sys"] for n in got}, {"nyx", "stanton"})
        self.assertEqual(len(got), 17)

    def test_every_planet_and_moon(self):
        self.assertEqual(self.js("Object.keys(SURF_SUN).length"), 29)
        self.assertEqual(self.js("[SURF_SUN.Daymar.sys,SURF_SUN.Daymar.r,SURF_SUN.Daymar.h]"), ["stanton", 295, 2.48])

    def test_no_sun_while_the_turn_is_unknown(self):
        self.assertIsNone(self.js("surfSun(SURF_SUN.Monox,[1,0,0],1798198422)"))
        got = self.js("(()=>{surfTurns({Monox:[40,1798198422],Nowhere:[1,2]});return surfSun(SURF_SUN.Monox,[1,0,0],1798198422)})()")
        self.assertIn(got["next"], ("sunrise", "sunset"))
        self.assertIsNone(self.js("(()=>{surfTurns({Fuego:[40,1]});return surfSun(SURF_SUN.Fuego,[1,0,0],9)})()"))     # it stands still

    def test_sun_on_every_stanton_body_without_a_reading(self):
        self.assertEqual(self.js("Object.keys(SURF_SUN).filter(n=>SURF_SUN[n].sys==='stanton'&&!surfSun(SURF_SUN[n],[1,0,0],1798198422))"), [])
        self.assertIsNone(self.js("SURF_SUN.Daymar.a0"))                # the angle is too rough for a position
        a, b = self.js("(()=>{const f=()=>surfSun(SURF_SUN.Daymar,[1,0,0],1798198422).s,a=f();surfTurns({Daymar:[40,1798198422]});return [a,f()]})()")
        self.assertNotAlmostEqual(a, b, delta=60)                        # a measured one wins

    def test_which_planet(self):
        body = lambda *a: self.js("surfWhich(%s)" % ",".join(json.dumps(v) for v in a))       # noqa: E731
        self.assertEqual(body("stanton", ["Stanton System", "Crusader", "Daymar", "Eager Flats"], None), "Daymar")
        self.assertEqual(body("stanton", ["Stanton System"], "Hurston"), "Hurston")
        self.assertIsNone(body("stanton", ["Stanton System"], "Nyx I"))         # a reading from another system
        self.assertIsNone(body("stanton", [], None))
        self.assertEqual(body("nyx", [], None), "Nyx I")                        # its markers come with the page

    def test_error_in_words(self):
        self.assertEqual(self.js("[.001,.0472,.344,1.24].map(surfErr)"), ["10 m", "50 m", "340 m", "1.2 km"])

    def test_bearings(self):
        got = self.js("[[0,0,1],[0,1,0],[0,-1,0],[0,0,-1]].map(v=>Math.round(surfTo(B,[1,0,0],surfUnit([v[0]+1,v[1],v[2]])).b))")
        self.assertEqual(got, [0, 90, 270, 180])

    def test_the_ground_follows_the_finger(self):
        # drag right: what was west comes to the middle. Down: what was north
        got = self.js("[surfSpin([1,0,0],.5,0),surfSpin([1,0,0],0,.5),surfSpin([1,0,0],0,9)]")
        self.assertLess(got[0][1], -.4)
        self.assertGreater(got[1][2], .4)
        self.assertLess(got[2][2], 1)
        self.assertGreater(got[2][0], 0)

    def test_the_planets_own_line(self):
        got = self.js("surfGround(B,{x:-704,y:-146,z:-703})")
        self.assertAlmostEqual(got["up"], 5.6, delta=.1)
        self.assertLess(self.js("surfTo(B,surfGround(B,{x:-704,y:-146,z:-703}).u,surfUnit([-704.2521,-146.1492,-703.6111])).km"), 1)
        self.assertIsNone(self.js("surfGround(B,{x:-49,y:100,z:-3})"))      # the region's line
        self.assertAlmostEqual(self.js("surfGround(SURF_SUN.Daymar,{x:153.4123,y:-201.7741,z:149.0312})")["up"], -.7, delta=.5)

    def test_rings_and_the_way_back(self):
        self.assertEqual(self.js("surfRings(250)"), [50, 100, 150, 200])
        self.assertEqual(self.js("[10,40,1000].map(r=>surfRings(r).length)"), [4, 3, 4])
        got = self.js("[0,.5,1].map(f=>surfGlide([1,0,0],[0,1,0],f))")
        self.assertAlmostEqual(got[0][0], 1)
        self.assertAlmostEqual(got[1][0], got[1][1])
        self.assertAlmostEqual(got[2][1], 1)

    def test_only_near_the_planet(self):
        self.assertIsNone(self.js("surfFix(B,{x:6.4483,y:-3.8135,z:0},1798198422)"))     # PSS Delta
        self.assertIsNone(self.js("surfFix(B,null,1798198422)"))

    def test_near_the_planet(self):
        path = json.dumps(["Nyx System", "Nyx", "Nyx I"])
        near = lambda args: self.js("surfNear('Nyx I',%s)" % args)      # noqa: E731
        self.assertTrue(near(path + ",true,49982,false,false"))         # a jump just ended there, no reading
        self.assertTrue(near(path + ",false,null,false,false"))         # on foot
        self.assertFalse(near(path + ",true,null,false,false"))         # still named after a jump to PSS Delta
        self.assertFalse(near(path + ",true,49982,false,true"))         # a young reading says elsewhere
        self.assertTrue(near('["Nyx System"],true,null,true,false'))    # only the reading knows
        self.assertFalse(near('["Nyx System","Nyx","Stanton Gateway"],true,null,false,false'))

    def test_words(self):
        self.assertEqual(self.js("[20,34*60,75*60].map(surfIn2)"), ["NOW", "IN 34 MIN", "IN 1 H 15 MIN"])


class PageTests(unittest.TestCase):
    def test_in_the_page(self):
        h = sc_slate.slate_html()
        self.assertEqual(h.count('data-z="surf" hidden'), 1)     # NAV. MAIN has its own keys (sc_slate_main)
        self.assertEqual(h.count("function drawSurface("), 1)
        self.assertEqual(h.count("function surfOK("), 1)
        self.assertIn("surfBody(mapView)===localAnchor?'surf':'loc'", h)

    def test_the_first_question_waits_for_the_whole_page(self):
        """poll() needs the sounds and the ranks. They come after the block that starts it, a const can't be used before its line"""
        h = sc_slate.slate_html()
        self.assertRegex(h, r"layout\(\);render\(\);\s*(/\*[^*]*\*/\s*)?setTimeout\(\(\)=>\{poll\(\);fastOpen\(\)\},0\)")
        self.assertEqual(len(re.findall(r"(?<![\w.])poll\(\)", h)), 2)       # its own line and this one
        self.assertLess(h.index("async function poll("), h.index("const RKS="))


@unittest.skipUnless(shutil.which("node"), "needs node")
class DestinationTests(unittest.TestCase):
    def test_where_the_route_leads(self):
        src = sc_slate_surf.SURF_JS
        fn = src[src.index("function surfDest("):src.index("/* the ones on a body around u")]
        code = """const surfUnit=p=>{const l=Math.hypot(...p);return p.map(x=>x/l)},surfTo=(B,u,v)=>({km:B.r*Math.acos(u[0]*v[0]+u[1]*v[1]+u[2]*v[2]),b:90}),spotName=q=>q.last?'Last Death':q.name;
          %s
          const u=[1,0,0],B={r:1000},L=[{n:'Post',k:'security',v:[0,1,0],km:1570,b:90},{n:'Field',k:'sector',v:[0,1,0],km:1,b:0}],S=[{id:'a',body:'Nyx I',name:'Rock',xyz:[0,5,0]},{id:'b',body:'Nyx II',name:'X',xyz:[0,5,0]}],d=(n,id,body='Nyx I')=>{const r=surfDest({n,id,body},'Nyx I',L,S,B,u);return r&&[r.n,Math.round(r.km),!!r.p,r.id||null]};
          process.stdout.write(JSON.stringify([d('Post'),d('Rock','a'),d('X','b'),d('Post',null,'Nyx II'),d('Gone'),d('Field'),surfDest(null,'Nyx I',L,S,B,u)]))""" % fn
        r = subprocess.run(["node", "-"], input=code, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr[-600:])
        self.assertEqual(json.loads(r.stdout), [["Post", 1570, True, None], ["Rock", 1571, False, "a"], None, None, None, None, None])

    def test_the_arrow_stands_clear_of_the_keys(self):
        src = sc_slate_surf.SURF_JS
        code = src[src.index("const surfOn="):src.index("function surfDest(")] + """const K=[[80,350,232,420],[80,300,520,345]],at=K=>Array.from({length:72},(_,i)=>{const a=i*5*Math.PI/180,r=surfEdge(a,165,300,212,K),x=300+Math.sin(a)*r,y=212-Math.cos(a)*r;return [surfOn(K,[x-11,y-11,x+11,y+11]),r]});
          process.stdout.write(JSON.stringify([at([]),at(K.slice(0,1)),at(K)]))"""
        r = subprocess.run(["node", "-"], input=code, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr[-600:])
        free, one, two = json.loads(r.stdout)
        self.assertEqual({d for _, d in free}, {165})
        self.assertFalse(any(hit for hit, _ in one + two))
        self.assertLess(min(d for _, d in two), 90)



class MarkTests(unittest.TestCase):
    def test_markers_are_on_the_planet(self):
        M = MARKS["Nyx I"]
        with open(sc_slate.__file__, encoding="utf-8") as f:
            kinds = re.findall(r"(\w+):\['#", re.search(r"const SKIND=.*", f.read()).group(0))
        self.assertGreater(len(M), 600)
        for n, x, y, z, k in M:
            self.assertTrue(980e3 < (x * x + y * y + z * z) ** .5 < 1035e3, n)
        self.assertEqual(sorted({m[4] for m in M} - set(kinds)), [])

    def test_child_positions_turn_with_their_parent(self):
        half = 2 ** -.5
        root = ET.fromstring('<ObjectContainer><ChildObjectContainers><Child entityName="cluster_ht_a_x (Area)" pos="1000,0,0" rot="%f,0,0,%f">'
                             '<ChildObjectContainers><Child entityName="location_ht_a_securitypost_m_001 (Post A1)" pos="100,0,0" rot="1,0,0,0"/>'
                             '<Child entityName="location_ht_a_probe_xs_001" pos="5,0,0"/></ChildObjectContainers></Child></ChildObjectContainers></ObjectContainer>' % (half, half))
        self.assertEqual(build_surface_marks.marks(root), [["Post A1", 1000, 100, 0, "security"]])


if __name__ == "__main__":
    unittest.main()
