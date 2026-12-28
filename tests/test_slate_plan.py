"""Kestrel's SITE map: which site you are at, its data, your place and floor on the plan."""
import gzip
import json
import os
import re
import shutil
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_live_files  # noqa: E402
import sc_sites  # noqa: E402
import sc_slate  # noqa: E402
import sc_slate_plan  # noqa: E402
import sc_slate_walk  # noqa: E402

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
        """only from a reading of this server, next to it"""
        with open(sc_slate.__file__.replace("sc_slate.py", "sc_stats.py"), encoding="utf-8") as fh:
            src = fh.read()
        self.assertRegex(src, r'srv\["ground"\] = .*\n\s+at = sc_sites\.near\(gnd\["body"\], gnd\["x"\], gnd\["y"\], gnd\["z"\]\)')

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
