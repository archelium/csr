"""Kestrel's SITE map: which site you are at, its data, your place and floor on the plan."""
import gzip
import json
import math
import os
import re
import shutil
import subprocess
import sys
import time
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_live_files  # noqa: E402
import sc_sites  # noqa: E402
import sc_slate  # noqa: E402
import sc_slate_plan  # noqa: E402
import sc_slate_walk  # noqa: E402
import sc_stats  # noqa: E402

NODE = shutil.which("node")
ILLYANA = (-765.087, 124.076, 636.478)
# a page with nothing on it: the plan draws into elements that swallow everything. isPointInPath is a real one, for whole outlines
STUB = r"""
globalThis.window=globalThis;const EL=()=>new Proxy(function(){},{get:(t,k)=>k==='classList'?{toggle(){},add(){},remove(){}}:k==='style'?{setProperty(){}}:k==='clientWidth'?800:k==='clientHeight'?600:k==='querySelectorAll'?()=>[]:k==='getBoundingClientRect'?()=>({left:10,top:20,width:800,height:600}):()=>EL(),set:()=>true});
globalThis.Path2D=class{constructor(p){this.R=[];for(const m of p.matchAll(/M(-?\d+) ?(-?\d+)l([^zM]*)/g)){let x=+m[1],y=+m[2];const q=[[x,y]],v=(m[3].match(/-?\d+/g)||[]).map(Number);for(let i=0;i+1<v.length;i+=2){x+=v[i];y+=v[i+1];q.push([x,y])}this.R.push(q)}}};
const inside=(p,x,y)=>{let n=false;for(const q of p.R)for(let i=0,j=q.length-1;i<q.length;j=i++){const[a,b]=q[i],[c,d]=q[j];if(b>y!==d>y&&x<(c-a)*(y-b)/(d-b)+a)n=!n}return n};
globalThis.document={createElement:()=>({getContext:()=>({isPointInPath:inside})}),querySelector:()=>EL(),querySelectorAll:()=>[]};
globalThis.api=p=>p;
globalThis.K7SHIP={own:()=>null,you(){},plan(){}};
""" + sc_slate_walk.WALK_JS


@unittest.skipUnless(NODE, "node not installed")
class MissingPicture(unittest.TestCase):
    """The browser stretched its broken-picture sign over the plan"""
    def test_hidden_asked_for_again_and_said(self):
        """a pack can take minutes to arrive: never given up, and the map says that its walls are missing"""
        src = sc_slate_plan.PLAN_JS
        fn = src[src.index("const missMs="):src.index("function paintSite(")]
        r = subprocess.run([NODE, "-"], input="""const L=[],W=[],T=[];globalThis.setTimeout=(f,n)=>{if(n!==700)W.push(n);f()};
const w={textContent:'',hidden:true},e={style:{},dataset:{},isConnected:true,h:'/api/pic?c=a&s=1',getAttribute(){return this.h},setAttribute(k,v){this.h=v;L.push(v)}},S={floor:1},$=q=>q==='#plW'?w:{querySelectorAll:()=>[e]};
""" + fn + """for(let i=0;i<9;i++){miss(e);T.push(w.textContent)}came(e);process.stdout.write(JSON.stringify([L.length,L[0],L[8],W,T[0],T[8],w.textContent,w.hidden,e.style.visibility]))""",
                           capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr[-500:])
        self.assertEqual(json.loads(r.stdout), [9, "/api/pic?c=a&s=1&r=1", "/api/pic?c=a&s=1&r=9", [4000, 8000, 16000, 32000, 60000, 60000, 60000, 60000, 60000],
                                                "LOADING PLAN", "PLAN NOT LOADED, TRYING AGAIN", "", True, ""])
        self.assertIn('onerror="K7PLAN.miss(this)"', src)


@unittest.skipUnless(NODE, "node not installed")
class SiteInFlight(unittest.TestCase):
    """2026-12-29: flying over places on Nyx I the map was on SITE most of the time"""
    def js(self, body):
        src = sc_slate_plan.PLAN_JS
        fn = src[src.index("function planPick("):src.index("function planPoll(")]
        r = subprocess.run([NODE, "-"], input="let foot=false;const LP={at:null,pick:null,view:null,slow:{on:null,at:null}},MODEL={log:{}},planPoll=()=>0;" + fn + body, capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr[-500:])
        return json.loads(r.stdout)

    def fly(self, steps):
        """[(seconds, on foot, m/s)] -> is the site map open after each"""
        return self.js("const S={on:null,at:null};process.stdout.write(JSON.stringify(%s.map(([t,f,v])=>planSlow(S,f,v,t*1000))))" % json.dumps(steps))

    def test_passing_over_doesnt_open_it(self):
        self.assertEqual(self.fly([(t, False, 180) for t in range(5)]), [False] * 5)
        self.assertEqual(self.fly([(0, False, 180), (1, False, 30), (2, False, 180), (3, False, 180)]), [False] * 4)      # slow for a moment only

    def test_landing_opens_it_and_leaving_closes_it(self):
        self.assertEqual(self.fly([(0, False, 180), (1, False, 70), (3, False, 60), (4, False, 95), (9, False, 110), (10, False, 130), (12, False, 180)]),
                         [False, False, True, True, True, True, False])

    def test_on_foot_and_without_a_speed_at_once(self):
        self.assertEqual(self.fly([(0, False, 180), (1, True, None)]), [False, True])
        self.assertEqual(self.fly([(0, False, None)]), [True])          # a rover sends no speed

    def test_slow_near_a_site_it_opens_before_you_are_there(self):
        self.assertEqual(self.js("""const out=[],V={shard:'a',ground:{age:1},close:[{i:100007,m:50},{i:7,m:900}]},step=()=>{LP.at=planPick(V);out.push(LP.at?LP.at.i:0)};
LP.slow.on=false;step();LP.slow.on=true;step();V.close[1].m=1400;step();V.close[1].m=1600;step();V.close[1].m=1400;step();V.close[1].m=900;foot=true;step();foot=false;V.ground.age=60;step();process.stdout.write(JSON.stringify(out))"""),
                         [0, 7, 7, 0, 0, 0, 0])      # fast, slow, still, too far, not near enough again, on foot, no reading

    def test_a_picked_site_goes_when_you_are_far_from_it(self):
        self.assertEqual(self.js("""const out=[],V={shard:'a',close:[{i:7}],ground:{age:1}};LP.pick={i:7,sh:'a'};const step=()=>out.push((planPick(V)||{}).i||0);step();V.close=[{i:9}];V.ground.age=60;step();
V.ground.age=1;step();process.stdout.write(JSON.stringify(out))"""), [7, 7, 0])

    def test_the_page_uses_it(self):
        self.assertIn("LP.view==null?(slow||!own)&&!MAPF.manual:LP.view", sc_slate_plan.PLAN_JS)


class Site(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.i = sc_sites.near("Nyx I", *ILLYANA)["i"]

    def ask(self, url):
        code, body, ctype, head = sc_live_files.serve(url)
        return code, json.loads(gzip.decompress(body) if code == 200 else body)

    def test_the_pc_names_the_site(self):
        self.assertEqual(sc_sites.near("Nyx I", *ILLYANA)["n"], "Liberated Stronghold Illyana")
        x, y, z = ILLYANA
        self.assertIsNotNone(sc_sites.near("Nyx I", x + .3, y, z))
        self.assertIsNone(sc_sites.near("Nyx I", x + 3, y, z))
        self.assertIsNone(sc_sites.near("Daymar", *ILLYANA))
        self.assertIsNone(sc_sites.near(None, *ILLYANA))

    def test_every_site_names_itself(self):
        spots = sc_sites.spots()
        self.assertGreater(len(spots), 800)
        for i, name, _, at, _ in spots[::7]:
            self.assertEqual(sc_sites.near("Nyx I", *(v / 1000 for v in at)), {"i": i, "n": name})

    def test_its_data(self):
        code, d = self.ask(f"/live/site?i={self.i}&v=1")
        self.assertEqual((code, d["name"], d["hostile"], len(d["at"])), (200, "Liberated Stronghold Illyana", True, 7))
        for t, *_ in d["h"]:
            if t in d["floors"]:
                self.assertTrue(all(f["f"].startswith("M") and len(f["p"]) == 4 for f in d["floors"][t]))
        self.assertLess(len(json.dumps(d)), 80_000)
        for bad in ("", "x", "-1", "999999", "1e3", "\u00b2"):
            self.assertEqual(self.ask("/live/site?i=" + bad)[0], 404, bad)

    def test_the_poll_carries_the_site(self):
        """only from a reading of this server"""
        i, n, _, p, _ = sc_sites.spots()[0]
        now = time.time()
        g = dict(zip("xyz", (c / 1000 for c in p)), t=now - 3, id="s1", body="Nyx I", err=.001, src="screen")

        class R:
            ground, rough = g, None
        snap = {"actor": {"state": {"locomotion": "ON_FOOT"}}}
        with mock.patch.object(sc_stats, "_SHARD_READER", R), mock.patch.object(sc_stats, "_SITE_HOLD", sc_sites.Hold()):
            ask = lambda shard: sc_stats._site_now({"snapshot": snap, "log": {}}, {"shard": shard, "t": now - 60})
            self.assertEqual(ask("s1")["site"], {"i": i, "n": n})
            self.assertEqual(ask("s2"), {})


class Hold(unittest.TestCase):
    """The map stays at a site until you surely left it."""

    def setUp(self):
        self.h = sc_sites.Hold()
        self.i, self.n, _, self.p, self.far = sc_sites.spots()[0]

    def at(self, t, out=0, err=.001):
        """a reading `out` metres past the site's edge, straight up"""
        r = math.hypot(*self.p)
        k = (r + (self.far + out if out else 0)) / r / 1000
        return dict(zip("xyz", (c * k for c in self.p)), t=t, body="Nyx I", err=err)

    def go(self, now, exact=None, rough=None, foot=True, speed=None, shard="a", dead=None):
        at, _ = self.h.step(now, shard, foot, speed, exact, rough, dead)
        return at and at["i"]

    def test_a_fight_without_a_reading(self):
        g = self.at(100)
        self.assertEqual(self.go(101, g), self.i)
        for t in range(110, 1000, 30):
            self.assertEqual(self.go(t, g), self.i, t)
        self.assertIsNone(self.go(1400, g))

    def test_whole_kilometres_neither_end_nor_start_it(self):
        self.assertIsNone(self.go(10, rough=self.at(9, 900, 1)))
        self.go(101, self.at(100))
        for t in range(110, 400, 10):
            self.assertEqual(self.go(t, rough=self.at(t, 900, 1)), self.i)
        self.go(410, rough=self.at(410, 4000, 1))
        self.assertIsNone(self.go(420, rough=self.at(420, 4000, 1)))

    def test_one_odd_reading_is_not_the_way_out(self):
        self.go(101, self.at(100))
        self.assertEqual(self.go(103, self.at(103, 700)), self.i)
        self.assertEqual(self.go(105, self.at(105)), self.i)
        self.assertEqual(self.go(107, self.at(107, 60)), self.i)       # just past the edge
        self.go(109, self.at(109, 700))
        self.assertIsNone(self.go(111, self.at(111, 710)))

    def test_flying_away(self):
        self.go(101, self.at(100), foot=False, speed=0)
        self.assertEqual(self.go(130, self.at(100), foot=False, speed=0), self.i)
        got = [self.go(130 + t, self.at(100), foot=False, speed=300.0) for t in range(1, 20)]
        self.assertEqual((got[0], got[-1]), (self.i, None))

    def test_another_server_and_a_respawn(self):
        self.go(101, self.at(100))
        self.assertEqual(self.go(110, dead=105), self.i)
        self.assertIsNone(self.go(140, dead=105))
        self.go(201, self.at(200))
        self.assertIsNone(self.go(210, shard="b"))

    def test_sites_to_pick(self):
        _, more = self.h.step(101, "a", True, None, self.at(100, 800))
        self.assertEqual((more[0]["i"], len(more) <= 3), (self.i, True))
        self.assertTrue(750 <= more[0]["m"] <= 850)

    def test_the_page_has_it(self):
        h = sc_slate.slate_html()
        for i in ("plTab", "navPlan", "plV", "plK", "plH", "plC", "plF0"):
            self.assertEqual(len(re.findall('id="%s"' % i, h)), 1, i)
        self.assertIn('id=\\"planSquad\\"' if '\\"planSquad' in h else 'id="planSquad"', h)
        self.assertNotIn("sc_slate_plan", h)


@unittest.skipUnless(NODE, "node not installed")
class Plan(unittest.TestCase):
    def js(self, expr):
        d = sc_sites.live(sc_sites.near("Nyx I", *ILLYANA)["i"])
        part = sc_slate_plan.PLAN_JS.split("/* LP.at:")[0]
        src = STUB + part + "const D=%s;K7PLAN.load(D,{tiles:D.tiles,floors:D.floors});process.stdout.write(JSON.stringify(%s))" % (json.dumps(d), expr)
        r = subprocess.run([NODE, "-"], input=src, capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        return json.loads(r.stdout)

    def test_there_and_back(self):
        got = self.js("[[0,0,0],[120.5,-88.2,34],[-240,10,-3]].map(([x,y,h])=>{const w=K7PLAN.worldAt(x,y,h),p=K7PLAN.planAt(w.x,w.y,w.z);return Math.hypot(p.px-x,p.py-y,p.h-h)})")
        self.assertLess(max(got), .001)
        self.assertIsNone(self.js("K7PLAN.planAt(0,0,0)"))

    def test_a_room_is_on_its_floor(self):
        """the VIP Room is on the fourth floor of the Command Building, the entrance of the warehouse on the ground"""
        got = self.js("['VIP Room','Warehouse Entrance'].map(n=>{const r=D.n.find(q=>q[0]===n),w=K7PLAN.worldAt(r[1],-r[2],r[3]),p=K7PLAN.planAt(w.x,w.y,w.z);return[p.inside,p.floor!=null&&K7PLAN.plan.floors[p.floor].name]})")
        self.assertEqual(got, [[True, "Fourth"], [True, "Ground"]])

    def test_a_typed_position_stays(self):
        """from /showlocation: the marker stays, dimmed and with its age, as long as the PC says so"""
        got = self.js("""(()=>{const w=K7PLAN.worldAt(1,2,0);K7PLAN.feed({...w,t:1});const at=n=>K7PLAN.tick(n).lost;
          const a=[at(50),at(900)];K7PLAN.S.keep=true;const b=[at(900),K7PLAN.gone(899),K7PLAN.gone(null)];K7PLAN.S.keep=false;return[a,b,at(900),[9,99,130,3000,7200].map(K7PLAN.ageText)]})()""")
        self.assertEqual(got, [[False, True], [False, False, True], True, ["9 S OLD", "99 S OLD", "2 MIN OLD", "50 MIN OLD", "2 H OLD"]])

    def test_the_floor_follows_you(self):
        got = self.js("""(()=>{const r=D.n.find(q=>q[0]==='VIP Room'),at=(x,y,h,t,head)=>{const w=K7PLAN.worldAt(x,y,h);K7PLAN.feed({x:w.x,y:w.y,z:w.z,t,head});const f=K7PLAN.planFloor();return f==null?null:K7PLAN.plan.floors[f].name};
          return[at(r[1],-r[2],r[3],1),at(r[1],-r[2],20,3),at(-250,-150,1,5),K7PLAN.tick(6).lost,K7PLAN.tick(200).lost]})()""")
        # in the shaft between the second and the third floor the last floor stays, outside there is none
        self.assertEqual(got, ["Fourth", "Fourth", None, False, True])

    def test_the_nearest_things_know_the_floor(self):
        got = self.js("(()=>{const r=D.n.find(q=>q[0]==='VIP Room'),w=K7PLAN.worldAt(r[1],-r[2],r[3]);K7PLAN.feed({...w,t:1});return K7PLAN.tick(1).near.map(q=>[q.k,q.up,Math.round(q.d)])})()")
        near = {k: (up, d) for k, up, d in got}
        self.assertEqual(near["g"][0], 0)
        self.assertLess(near["g"][1], 15)
        self.assertLess(near["e"][0], 0)

    def test_another_body_is_not_on_the_plan(self):
        got = self.js("(()=>{const w=K7PLAN.worldAt(1,2,0);K7PLAN.S.d.body='Nyx I';return['Nyx I','Daymar',undefined].map(b=>!!K7PLAN.planAt(w.x,w.y,w.z,b))})()")
        self.assertEqual(got, [True, False, True])

    def test_the_grid_is_north_up_and_in_metres(self):
        """at the poles, the equator and in between: 100 m north is up, 50 m east is right, 12 m over you is 12 m"""
        got = self.js("""[[0,0,1000],[0,0,-1000],[1000,0,0],[0,-295,0],[-600,600,-500],[300,-200,900]].map(([x,y,z])=>{const g=K7PLAN.gridAt(x,y,z,'X');K7PLAN.load(g,g);
          const R=Math.hypot(x,y,z),u=[x/R,y/R,z/R],q=Math.hypot(u[0],u[1])||1e-9,e=[-u[1]/q,u[0]/q,0],n=[u[1]*e[2]-u[2]*e[1],u[2]*e[0]-u[0]*e[2],u[0]*e[1]-u[1]*e[0]],at=(E,N,U)=>[0,1,2].map(i=>[x,y,z][i]+(E*e[i]+N*n[i]+U*u[i])/1e3);
          const p=q>1e-6?K7PLAN.planAt(...at(50,100,12)):{px:50,py:-100,h:12},w=K7PLAN.worldAt(300,-400,5),b=K7PLAN.planAt(w.x,w.y,w.z);return[Math.hypot(p.px-50,p.py+100,p.h-12),Math.hypot(b.px-300,b.py+400,b.h-5),p.floor??null,K7PLAN.plan.floors.length,K7PLAN.plan.north]})""")
        for off, back, floor, floors, north in got:
            self.assertLess(off, .05)
            self.assertLess(back, .05)
            self.assertEqual((floor, floors, north), (None, 0, 90))

    def test_a_spot_picked_on_the_grid_has_your_height(self):
        got = self.js("(()=>{const g=K7PLAN.gridAt(-600,600,-500,'X');K7PLAN.load(g,g);const w=K7PLAN.worldAt(0,0,7);K7PLAN.feed({...w,t:1});K7PLAN.tick(1);const p=K7PLAN.pick(410,310);return[p.inside,p.floor,Math.round(p.h),Math.round(K7PLAN.planAt(p.x,p.y,p.z).h)]})()")
        self.assertEqual(got, [False, None, 7, 7])

    def test_a_long_name_goes_on_two_lines(self):
        part = sc_slate_plan.PLAN_JS
        fn = part[part.index("function lines(t)"):part.index("/* names keep their size")]
        names = ["VIP Room", "Long Hallway", "Elevator Security Check", "Elevator Security Check Waiting Room", "Warehouseentrancehallway"]
        r = subprocess.run([NODE, "-"], input=fn + "process.stdout.write(JSON.stringify(%s.map(lines)))" % json.dumps(names), capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr[-400:])
        self.assertEqual(json.loads(r.stdout), [["VIP Room"], ["Long Hallway"], ["Elevator", "Security Check"], ["Elevator Security", "Check Waiting Room"], ["Warehouseentrancehallway"]])

    def test_names_keep_clear_of_the_keys(self):
        """moving the plan runs it too, not only zooming. A hidden name has no width, it is measured while it shows"""
        js = sc_slate_plan.PLAN_JS
        self.assertIn(">.04)names();else clear()}", js)
        self.assertIn("['#plK','#plZ','#plC','#plS']", js)
        self.assertIn("if(g._w)return g._w;g.style.display='';", js)


if __name__ == "__main__":
    unittest.main()
