"""The marker between two readings (sc_slate_walk.py), with a real run: Covalex Complex L2EO13, 2026-12-28 18:02 to 18:08, 109 readings
as [seconds, age when it came in, x, y, z in km]."""
import gzip
import json
import os
import shutil
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.dirname(HERE))
sys.path.insert(0, HERE)
import sc_live_files  # noqa: E402
import sc_sites  # noqa: E402
import sc_slate  # noqa: E402
import sc_slate_plan  # noqa: E402
import sc_slate_walk  # noqa: E402
from test_slate_plan import STUB  # noqa: E402

NODE = shutil.which("node")
TOOLS = r"""
const go=(list,o={})=>{let M=null;for(const[t,x,y=0,late=.9]of list)M=K7WALK.feed(M,{x,y,t,now:t+late,...o});return M},run=[[0,0],[3,18],[6,36],[9,54]];
const say=v=>process.stdout.write(JSON.stringify(v));
"""


@unittest.skipUnless(NODE, "node not installed")
class Walk(unittest.TestCase):
    def js(self, expr, more=""):
        src = "globalThis.window=globalThis;" + (more if "const K7WALK=" in more else sc_slate_walk.WALK_JS + more) + TOOLS + "say(%s)" % expr
        r = subprocess.run([NODE, "-"], input=src, capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        return json.loads(r.stdout)

    def test_it_is_where_you_are_now(self):
        """6 m/s: 1.4 s after the last reading you are 8.4 m on"""
        self.assertAlmostEqual(self.js("K7WALK.at(go(run),10.4).x"), 62.4, 1)

    def test_it_stops_after_three_seconds_and_the_ring_grows(self):
        a, b, r0, r1, r2 = self.js("(M=>[K7WALK.at(M,12.9).x,K7WALK.at(M,40).x,K7WALK.ring(M,12.9),K7WALK.ring(M,15),K7WALK.ring(M,40)])(go(run))")
        self.assertAlmostEqual(a, b, 3)
        self.assertAlmostEqual(b, 54 + 3.9 * 6, 1)
        self.assertEqual((r0, r2), (0, 20))
        self.assertTrue(0 < r1 < 20)

    def test_no_jump_on_a_correction(self):
        """you turned round a corner: the marker comes from where it was drawn, and is there after 0.4 s"""
        step, first, there = self.js("""(()=>{const M=go(run),was=K7WALK.at(M,12.9),N=K7WALK.feed(M,{x:54,y:18,t:12,now:12.9}),a=K7WALK.at(N,12.9);let s=0,l=a;
          for(let t=12.91;t<14;t+=.01){const p=K7WALK.at(N,t);s=Math.max(s,Math.hypot(p.x-l.x,p.y-l.y));l=p}const e=K7WALK.at(N,13.3);return[s,Math.hypot(a.x-was.x,a.y-was.y),[e.x,e.y]]})()""")
        self.assertLess(first, .001)
        self.assertLess(step, 1.5)
        self.assertAlmostEqual(there[0], 54, 1)
        self.assertAlmostEqual(there[1], 18 + 1.3 * 6, 1)

    def test_more_than_60_m_is_a_jump(self):
        self.assertEqual(self.js("K7WALK.at(K7WALK.feed(go(run),{x:300,y:0,t:12,now:12.9}),12.9)"), {"x": 300, "y": 0})

    def test_standing_is_still(self):
        self.assertEqual(self.js("(M=>[10.4,11,13,16].map(t=>K7WALK.at(M,t).x))(go([[0,5],[3,5.1],[6,5],[9,5.1]]))"), [5.1] * 4)
        self.assertEqual(self.js("(M=>[K7WALK.ring(M,16),K7WALK.ring(M,18)>0])(go([[0,5],[3,5],[9,5]]))"), [0, True])

    def test_a_wrong_reading_does_not_send_it_running(self):
        """10 m off while you stand: a few metres more. 30 m off: nothing more. The next good one brings it back and it stays"""
        for off, most in ((10, 14), (30, 30.01)):
            far, back = self.js("""(()=>{const S=[[0,0],[3,0],[6,0],[9,%d]],M=go(S),N=K7WALK.feed(M,{x:0,y:0,t:12,now:12.9});
              return[Math.max(...[10,11,12,12.9].map(t=>K7WALK.at(M,t).x)),[13.4,14,16].map(t=>K7WALK.at(N,t).x)]})()""" % off)
            self.assertLess(far, most)
            self.assertEqual(back, [0, 0, 0])

    def test_never_out_of_the_room_of_the_plan(self):
        self.assertAlmostEqual(self.js("K7WALK.at(go(run,{same:x=>x<=60.5}),12.9).x"), 60, 1)

    def test_a_car_needs_two_readings(self):
        one, two = self.js("[[[0,0],[1,20]],[[0,0],[1,20],[2,40]]].map(l=>(M=>K7WALK.at(M,l.at(-1)[0]+1.5).x)(go(l)))")
        self.assertAlmostEqual(one, 20, 1)
        self.assertAlmostEqual(two, 70, 1)

    def test_a_ship_is_left_to_its_own_speed(self):
        self.assertEqual(self.js("(M=>[K7WALK.at(M,10).x,K7WALK.at(M,12).x])(go([[9,0,0,0],[9.25,20,0,0],[9.5,40,0,0]],{pred:1}))"), [40, 40])

    def test_the_same_reading_of_a_member_again(self):
        """its age is rounded, the time wobbles"""
        self.assertEqual(self.js("(()=>{const S=new Map();for(const[t,x]of run)K7WALK.take(S,'a',{x,y:0,t,now:t+.9});const M=S.get('a');return[K7WALK.take(S,'a',{x:54,y:0,t:9.05,now:10})===M,K7WALK.take(S,'a',{x:54,y:0,t:12,now:12.9})===M]})()"),
                         [True, False])

    def test_the_page_has_it(self):
        self.assertIn("window.K7WALK=K7WALK", sc_slate.slate_html())

    def test_the_real_run(self):
        """how far the marker is off while you move, over all moments. Before: 11.6 m in the median, 20.6 m for nine of ten"""
        with open(os.path.join(HERE, "walk_l2eo13.json"), encoding="utf-8") as fh:
            rows = json.load(fh)
        i = sc_sites.near("Nyx I", *rows[0][2:])["i"]
        site = gzip.decompress(sc_live_files.serve("/live/site?i=%s&v=1" % i)[1]).decode("utf-8")
        plan = STUB + sc_slate_plan.PLAN_JS[:sc_slate_plan.PLAN_JS.index("window.K7PLAN=K7PLAN")]
        got = self.js("""(()=>{K7PLAN.load(D,{tiles:D.tiles,floors:D.floors});const R=ROWS.map(([t,age,...k])=>({t,a:t+age,...K7PLAN.planAt(...k)})),E=[],Z=[];let M=null,i=0,k=0;
          const floor=(x,y,h)=>{const w=K7PLAN.worldAt(x,y,h),p=K7PLAN.planAt(w.x,w.y,w.z);return p&&p.floor};
          for(let t=R[0].a;t<R.at(-1).t;t+=.05){while(i<R.length&&R[i].a<=t){const r=R[i++];M=K7WALK.feed(M,{x:r.px,y:r.py,t:r.t,now:t,same:(x,y)=>floor(x,y,r.h)===r.floor})}while(R[k+1].t<=t)k++;
           const a=R[k],b=R[k+1],q=(t-a.t)/(b.t-a.t),v=Math.hypot(b.px-a.px,b.py-a.py)/(b.t-a.t),z=R[k-1]||a,u=Math.hypot(a.px-z.px,a.py-z.py),p=K7WALK.at(M,t),e=Math.hypot(p.x-a.px-(b.px-a.px)*q,p.y-a.py-(b.py-a.py)*q);
           (v>=.4||u>1?E:Z).push(e)}const s=(a,f)=>a.sort((x,y)=>x-y)[Math.floor(f*(a.length-1))];return[s(E,.5),s(E,.9),s(E,1),s(Z,.9)]})()""",
                      plan + ";const D=" + site + ",ROWS=" + json.dumps(rows) + ";")
        self.assertLess(got[0], 7)
        self.assertLess(got[1], 15.5)
        self.assertLess(got[2], 23)
        self.assertLess(got[3], .3)


if __name__ == "__main__":
    unittest.main()
