"""PULL UP and SINK RATE: how late is still safe. The three times a ship hit the ground in the recordings of December 2026, and the limits by mass.

A row: seconds before the hit, radar height, climb rate, speed, height above sea level. The radar repeats the height above sea level over 500 m."""
import json
import os
import shutil
import subprocess
import sys
import unittest
import unittest.mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT]
import sc_slate  # noqa: E402
import sc_slate_k2  # noqa: E402
import sc_stats  # noqa: E402

NODE = shutil.which("node")
HITS = {
    "zeus_mountain": [[-8.97,5970.4,-76.2,192.7,5968.2],[-8.86,5961.7,-77.5,192.3,5959.6],[-8.72,5950.9,-79.1,191.7,5948.8],[-8.61,5942.1,-80.4,191.4,5939.9],[-8.5,5933.1,-81.6,191.2,5930.8],[-8.36,5921.6,-83.2,191.0,5919.2],[-8.25,5912.1,-84.5,190.9,5909.7],[-8.13,5902.6,-85.8,191.0,5900.2],[-8.0,5890.8,-87.6,191.3,5888.4],[-7.89,5881.0,-89.1,191.6,5878.5],[-7.78,5871.2,-90.6,192.0,5868.7],[-7.66,5861.1,-92.0,192.3,5858.5],[-7.53,5848.2,-93.5,192.1,5845.7],[-7.42,5838.1,-94.6,191.9,5835.6],[-7.31,5827.8,-95.8,191.6,5825.1],[-7.17,5814.2,-97.2,191.2,5811.5],[-7.05,5803.1,-98.4,190.9,5800.4],[-6.91,5789.4,-99.8,190.7,5786.7],[-6.8,5778.2,-100.9,190.6,5775.4],[-6.66,5763.7,-102.5,190.7,5760.8],[-6.51,5748.7,-104.4,191.0,5745.6],[-6.39,5736.3,-106.0,191.5,5733.2],[-6.28,5723.8,-107.9,192.4,5720.7],[-6.13,5708.1,-110.3,193.8,5705.1],[-6.02,5695.9,-111.4,194.4,5692.9],[-5.91,5683.7,-112.1,194.6,5680.6],[-5.77,5668.2,-112.8,194.8,5665.1],[-5.66,5655.5,-113.2,194.8,5652.3],[-5.55,5642.9,-113.7,194.9,5639.8],[-5.41,5627.2,-114.2,194.9,5624.0],[-5.3,5614.3,-114.6,194.9,5611.1],[-5.16,5598.1,-115.1,194.9,5594.8],[-5.01,5581.4,-115.6,194.9,5578.0],[-4.89,5567.9,-116.0,194.9,5564.5],[-4.75,5550.7,-116.5,194.9,5547.2],[-4.6,5533.2,-117.0,194.9,5529.8],[-4.44,5515.6,-117.4,194.9,5511.9],[-4.29,5497.5,-117.8,194.9,5493.9],[-4.14,5479.7,-117.8,194.9,5476.1],[-4.02,5465.6,-117.4,194.8,5462.1],[-3.87,5448.1,-116.4,194.8,5444.5],[-3.75,5433.9,-115.4,194.8,5430.4],[-3.63,5419.8,-114.2,194.7,5416.2],[-3.47,5402.1,-112.4,194.0,5398.7],[-3.32,5385.0,-110.3,192.9,5381.6],[-3.16,5367.9,-108.0,191.4,5364.5],[-3.0,264.0,-105.4,189.5,5347.4],[-2.85,247.9,-102.8,187.5,5331.3],[-2.73,238.2,-100.6,185.7,5318.9],[-2.58,219.2,-97.8,183.1,5304.1],[-2.46,207.1,-95.5,180.7,5292.9],[-2.32,191.3,-92.5,177.5,5279.1],[-2.2,179.3,-90.1,174.9,5268.4],[-2.05,166.5,-87.1,171.5,5255.3],[-1.9,142.3,-84.2,169.0,5242.2],[-1.75,125.7,-81.1,167.0,5229.8],[-1.6,113.7,-77.7,164.9,5217.8],[-1.48,101.7,-74.7,163.3,5208.4],[-1.33,85.9,-70.8,161.3,5197.4],[-1.18,73.9,-66.9,159.4,5187.1],[-1.06,65.8,-63.8,157.9,5179.3],[-0.94,58.8,-60.8,156.4,5171.9],[-0.8,50.7,-57.1,154.6,5163.4],[-0.65,42.5,-53.3,152.8,5155.2],[-0.51,35.0,-49.4,150.9,5147.6],[-0.36,29.0,-45.6,149.1,5140.4],[-0.24,22.4,-42.4,147.7,5135.1],[-0.09,15.9,-38.5,145.9,5129.0],[0.06,9.4,-34.7,144.3,5123.6],[0.18,6.5,-6.1,128.0,5121.3],[0.3,6.0,18.9,122.3,5120.9]],
    "hornet_drop": [[-3.99,51.6,-0.0,0.0,536.4],[-3.88,51.6,-0.0,0.0,536.4],[-3.73,51.6,-0.0,0.0,536.4],[-3.54,51.6,-0.0,0.0,536.4],[-3.43,51.6,-0.0,0.0,536.4],[-3.29,51.6,-0.0,0.0,536.4],[-3.12,51.6,-0.7,0.7,536.4],[-2.98,51.5,-2.1,2.1,536.2],[-2.87,51.3,-3.2,3.2,535.9],[-2.72,50.8,-4.6,4.6,535.4],[-2.61,50.3,-5.6,5.6,534.9],[-2.47,49.5,-7.0,7.0,534.0],[-2.36,48.7,-8.1,8.1,533.2],[-2.25,47.8,-9.1,9.1,532.2],[-2.11,46.5,-10.4,10.4,530.9],[-2.0,45.4,-11.4,11.4,529.7],[-1.85,43.7,-12.8,12.8,527.9],[-1.7,41.8,-14.1,14.1,526.0],[-1.55,39.6,-15.4,15.4,523.8],[-1.4,37.2,-16.7,16.7,521.4],[-1.24,34.6,-18.1,18.1,518.7],[-1.09,31.8,-19.4,19.4,515.9],[-0.97,29.6,-20.4,20.4,513.6],[-0.86,27.2,-21.4,21.4,511.1],[-0.74,24.7,-22.4,22.4,508.5],[-0.62,22.0,-23.3,23.4,505.8],[-0.5,19.2,-24.3,24.3,503.0],[-0.38,16.3,-25.3,25.3,500.0],[-0.25,13.1,-26.3,26.4,496.8],[-0.08,8.7,-20.6,20.6,492.6],[0.08,5.3,-18.6,19.1,489.0],[0.21,3.7,-3.7,3.9,488.8]],
    "m80_touch": [[-4.97,56.1,1.1,31.3,3334.1],[-4.86,56.7,1.8,34.1,3334.2],[-4.74,57.0,2.3,36.9,3334.4],[-4.59,58.3,2.4,40.5,3334.8],[-4.43,61.0,0.1,44.4,3335.1],[-4.32,62.2,-3.0,42.8,3335.0],[-4.2,63.0,-3.6,41.6,3334.6],[-4.05,63.9,-3.4,37.7,3334.1],[-3.9,64.0,-2.7,34.6,3333.6],[-3.75,64.2,-1.4,38.4,3333.2],[-3.63,64.6,0.0,38.4,3333.1],[-3.52,64.8,0.0,34.8,3333.1],[-3.4,64.9,1.2,37.7,3333.2],[-3.28,65.0,1.7,40.9,3333.4],[-3.17,65.2,2.1,39.0,3333.6],[-3.05,65.5,1.9,35.3,3333.9],[-2.93,65.7,1.7,31.5,3334.1],[-2.81,66.0,1.5,27.9,3334.4],[-2.69,66.2,0.9,24.3,3334.6],[-2.53,66.3,-1.1,19.2,3334.6],[-2.4,66.1,-4.2,15.7,3334.4],[-2.23,63.0,-9.7,18.6,3333.4],[-2.06,59.9,-16.1,30.9,3331.3],[-1.94,61.6,-20.3,41.2,3329.1],[-1.81,59.0,-22.9,48.9,3326.4],[-1.69,56.2,-23.8,52.5,3323.6],[-1.56,53.2,-22.7,49.9,3320.7],[-1.44,50.3,-21.7,47.2,3317.9],[-1.31,47.4,-20.6,44.6,3315.2],[-1.18,44.3,-19.5,42.0,3312.6],[-1.01,36.7,-18.1,38.5,3309.4],[-0.89,34.9,-17.0,35.9,3307.1],[-0.76,30.1,-15.9,33.3,3305.0],[-0.63,25.8,-14.7,30.4,3303.1],[-0.5,22.7,-13.3,27.4,3301.3],[-0.33,19.9,-11.3,23.0,3299.3],[-0.16,18.0,-9.1,18.2,3297.8],[0.0,16.7,-6.8,13.5,3296.6],[0.16,15.9,-4.3,8.6,3295.9]]
}
RUN = """const M=module.exports,fly=(L,o)=>{let S=null;return L.map(r=>{S=M.lowAlt(S,{gnd:r[1]!=null&&r[1]<500?r[1]:null,vsi:r[2],speed:r[3],alt:r[4],gear:'RETRACTED',landed:false,...o},r[0]);return S.w})};
/* straight down at v m/s from 6000 m, the ground is known: the heights where red and amber start */
const down=(v,o)=>{const L=[];for(let t=0,h=6000;h>1;t+=.05,h-=v*.05)L.push([t,h<500?h:null,-v,v,h]);let S={w:null,t:-9,ter:0,td:0,tt:0},r=null,a=null;for(const q of L){S=M.lowAlt({...S,ter:0,td:0},{gnd:q[1],vsi:q[2],speed:q[3],alt:q[4],gear:'RETRACTED',landed:false,...o},q[0]);if(S.w==='pull'&&r==null)r=q[4];if(S.w==='sink'&&a==null&&r==null)a=q[4]}return[a,r]};
"""


def js(expr):
    r = subprocess.run([NODE, "-"], input="const module={exports:{}};" + sc_slate.SLATE_MAP_MODEL_JS + ";Object.assign(module.exports,{lowAlt,lowBrake,lowStop,lowBelly});" + RUN + "process.stdout.write(JSON.stringify(%s))" % expr,
                       capture_output=True, text=True, encoding="utf-8", timeout=30)
    if r.returncode:
        raise AssertionError(r.stderr[-900:])
    return json.loads(r.stdout)


@unittest.skipUnless(NODE, "needs node")
class LowTests(unittest.TestCase):
    def hit(self, name, **o):
        """(seconds before the hit of the first warning, of PULL UP)"""
        w = js("fly(%s,%s)" % (json.dumps(HITS[name]), json.dumps(o)))
        at = [r[0] for r in HITS[name]]
        return -at[next(i for i, x in enumerate(w) if x)], -at[w.index("pull")]

    def test_no_hit_without_a_warning(self):
        first, red = self.hit("zeus_mountain", len=46, kg=276600)      # a mountain 5.1 km high, the radar saw it 3 s before
        self.assertGreater(first, 6)
        self.assertGreater(red, 2.8)
        self.assertGreater(self.hit("hornet_drop", len=22, kg=68317)[1], 1.3)       # let go at 51 m, the fall took 3.5 s
        self.assertGreater(self.hit("m80_touch", len=11.5, kg=135649)[1], 1.5)

    def test_there_is_room_to_stop_at_pull_up(self):
        """with a second to react, and the braking measured for its class"""
        for kg, length, best in ((48552, 21, 25), (380456, 53, 18), (2339240, 94, 9), (37854373, 243, 6.4)):
            for v in (20, 50, 100, 200):
                amber, red = js("down(%s,{kg:%s,len:%s})" % (v, kg, length))
                room = red - js("lowBelly(%s,%s,%s)" % (length, v, v))
                self.assertGreater(room, v * 1.0 + v * v / 2 / best, (kg, v))
                self.assertGreaterEqual((amber - red) / v, 1, (kg, v))              # amber leaves time before red

    def test_later_than_before_where_it_is_safe(self):
        """2026-12-30: "way too early". Before: 302, 318 and 446 m"""
        got = [round(js("down(50,{kg:%s,len:%s})" % q)[1]) for q in ((48552, 21), (380456, 53), (2339240, 94))]
        self.assertTrue(got[0] < 170 and got[1] < 200 and got[2] < 310, got)

    def test_what_isnt_known_counts_as_worse(self):
        q = [{"kg": 48552, "len": 21}, {"len": 21}, {"len": 82.5}, {"len": 243}, {}, {"kg": 48552, "weak": True}, {"kg": 48552, "air": 0}, {"kg": 48552, "air": .7}]
        self.assertEqual(js("%s.map(q=>Math.round(lowBrake(q)*10)/10)" % json.dumps(q)), [17, 14, 7, 5, 7, 8.5, 13.6, 17])     # no mass: never the lightest

    def test_a_hold_counts_as_full(self):
        """it isn't sent. 1.95 t of goods and a box of .25 a SCU, from the game files"""
        self.assertAlmostEqual(js("lowBrake({kg:276600,len:46,scu:128})"), 14 / (1 + 128 * 2.2 / 276.6), places=3)
        for kg, length, scu, best in ((380456, 53, 72, 18), (2339240, 94, 696, 9), (276600, 46, 128, 18)):            # Corsair, Hercules C2, Zeus CL
            full = best / (1 + scu * 2.2 / (kg / 1000))
            for v in (20, 50, 100):
                red = js("down(%s,{kg:%s,len:%s,scu:%s})" % (v, kg, length, scu))[1]
                self.assertGreater(red - js("lowBelly(%s,%s,%s)" % (length, v, v)), v * 1.2 + v * v / 2 / full, (kg, v))

    def test_the_switch_for_full_holds(self):
        """off. On, a C2 is told at the heights of beta.48 again: 446 m at 50 m/s"""
        model = sc_slate.SLATE_MAP_MODEL_JS
        self.assertIn("const LOW_HOLD_AS_BEFORE = false;", model)
        c2 = "down(50,{kg:2339240,len:94,scu:696})[1]"
        self.assertLess(js(c2), 420)
        with unittest.mock.patch.object(sc_slate, "SLATE_MAP_MODEL_JS", model.replace("LOW_HOLD_AS_BEFORE = false", "LOW_HOLD_AS_BEFORE = true")):
            self.assertAlmostEqual(js(c2), 446, delta=3)
            self.assertLess(js("down(50,{kg:48552,len:21})[1]"), 170)              # no hold, no change

    def test_slow_with_the_gear_in_is_gear(self):
        """a Hornet, 11 m/s at 43 m, 2026-12-29: a landing with the gear forgotten"""
        w = js("fly([...Array(40)].map((_,i)=>[i*.1,60-i*1.2,-12,12,60-i*1.2]),{kg:68317,len:22})")
        self.assertIn("gear", w)
        self.assertIn("pull", w[w.index("gear"):])                                                   # nobody reacts: the last second is PULL UP
        self.assertGreater(60 - w.index("pull") * 1.2, 12 + 12 ** 2 / 2 / 25 + 4)                    # and there is that second
        self.assertNotIn("sink", w)

    def test_sink_rate_is_spoken_once_a_descent(self):
        say = lambda L: js("(()=>{let S=null,n=0,was=false;return %s.map(r=>{S=M.lowAlt(S,{gnd:r[1],vsi:r[2],speed:60,alt:r[1],gear:'RETRACTED',landed:false,kg:380456,len:53},r[0]);const k=S.say&&!was;was=S.say;return k?S.w:0}).filter(Boolean)})()" % json.dumps(L))
        level = lambda t0, n, v, h=240: [[t0 + i * .1, h, -v] for i in range(n)]
        self.assertEqual(say(level(0, 120, 45)), ["sink"])                                          # twelve seconds, said once
        self.assertEqual(say(level(0, 60, 30, 150) + level(6, 60, 42, 200)), ["sink", "sink"])                # clearly worse
        self.assertEqual(say(level(0, 60, 45) + level(6, 20, -5) + level(8, 60, 45)), ["sink", "sink"])       # after a climb

    def test_bikes_stay_as_they_were(self):
        w = js("[125,75,70].map(h=>fly([[0,h,-19.6,40,h]],{kg:5600,len:4,bike:true})[0])")
        self.assertEqual(w[2], "pull")                      # 2 s and 6.5 m/s2: 69 m, and half its length
        self.assertEqual([x == "pull" for x in w], [False, False, True])          # the page shows a bike PULL UP only

    def test_let_go_from_a_hover(self):
        """it falls faster every moment. The Hornet hit after 3.5 s, told 1.7 s before without this and 2.0 s before with the old rule"""
        self.assertGreaterEqual(self.hit("hornet_drop", len=22, kg=68317)[1], 1.7)
        hop = [[i * .1, 60 - i * i * .02, -i * .4, i * .4, 60 - i * i * .02] for i in range(20)]
        self.assertEqual(set(js("fly(%s,{kg:68317,len:22})" % json.dumps(hop))), {None})                  # a gentle start of a landing is none

    def test_a_landing_is_quiet(self):
        for o in ({"gear": "DEPLOYED"}, {"gear": "DEPLOYING"}):
            self.assertEqual(js("[...new Set(fly([...Array(80)].map((_,i)=>[i*.1,80-i,-10,10,80-i]),%s))]" % json.dumps(dict(o, kg=380456, len=53))), [None])
        self.assertNotIn("pull", js("fly([...Array(60)].map((_,i)=>[i*.1,70-i,-10,12,70-i]),{kg:380456,len:53})"))        # gear forgotten, but slow

    def test_it_stays_until_the_danger_is_over_and_ends_in_a_climb(self):
        fall = [[i * .1, 200 - i * 5, -50, 60, 200 - i * 5] for i in range(20)]
        save = [[2 + i * .1, 100 - i, -50 + i * 5, 60, 100 - i] for i in range(10)] + [[3 + i * .1, 90 + i, 3, 60, 90 + i] for i in range(5)]
        w = js("fly(%s,{kg:48552,len:21})" % json.dumps(fall + save))
        on = [i for i, x in enumerate(w) if x == "pull"]
        self.assertEqual(on, list(range(on[0], on[-1] + 1)))                          # no gap
        self.assertEqual(w[-5:], [None] * 5)                                            # climbing: off with the first reading

    def test_no_amber_a_moment_before_red(self):
        """a cliff: the ground is suddenly there. Red a second later says it alone"""
        red = js("down(50,{kg:48552,len:21})")[1]
        first = lambda h: js("fly([[0,%s,-50,50,%s]],{kg:48552,len:21})" % (h, h))[0]
        self.assertEqual([first(red - 5), first(red + 25), first(red + 70)], ["pull", None, "sink"])

    def test_nose_down_at_a_slow_sink(self):
        """a Zeus, 2026-12-25: 19.6 m/s, braked at 48 m and touched at 28 m with its nose. Told at 60 m it stops above that"""
        w = lambda h: js("fly([[0,%s,-19.6,20,%s]],{kg:276600,len:46})" % (h, h))[0]
        self.assertEqual(w(60), "pull")
        self.assertGreater(60 - 19.6 - 19.6 ** 2 / 2 / 18, 28)

    def test_the_voice_asks_for_it(self):
        import sc_slate_snd
        self.assertIn("sink:live&&K2.lwSay", sc_slate_snd.SND_JS)
        self.assertIn("K2.lwSay=w==='sink'&&!!K2.low.say", sc_slate_k2.K2_JS)

    def test_the_blind_warning_is_said_once_a_descent(self):
        w = js("fly([...Array(300)].map((_,i)=>[i*.1,null,-120,130,6400-i*12]),{kg:48552,len:21})")
        self.assertTrue(30 <= w.count("sink") <= 60, w.count("sink"))
        self.assertEqual(w[80:200], [None] * 120)

    def test_one_wild_value_is_no_dive(self):
        """an M80 at 5.8 m/s, one reading of 28.9. A quantum jump starts the same way"""
        w = js("fly([...Array(20)].map((_,i)=>[i*.05,29-i*.2,i===10?-28.9:-5.8,292,29-i*.2]),{kg:135649,len:11.5})")
        self.assertEqual(w, [None] * 20)

    def test_the_page_gets_the_mass(self):
        get = lambda c: json.loads(sc_stats.tlm_api_get("/api/telemetry/ship?c=" + c, None, None, None))
        self.assertEqual(get("AEGS_Gladius")["kg"], 48552)
        self.assertEqual((get("RSI_Zeus_CL")["kg"], get("RSI_Zeus_CL")["scu"]), (276600, 128))
        self.assertIn("scu:(SKG[shipK]||[])[1],air:f.density,bike:bk,weak:", sc_slate_k2.K2_JS)


if __name__ == "__main__":
    unittest.main()
