"""Kestrel's page while you are off a server: names, times, lamps, the load bar, the tape, the curves."""
import json
import os
import re
import shutil
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_live_files as F  # noqa: E402
import sc_slate  # noqa: E402
import sc_slate_k2  # noqa: E402
import sc_slate_snd  # noqa: E402
import sc_slate_emblem as E  # noqa: E402
import sc_slate_off as O  # noqa: E402

NODE = shutil.which("node")
A = "pub_euw1b_13459838_140"


@unittest.skipUnless(NODE, "node not installed")
class ModelTests(unittest.TestCase):
    def js(self, expr, src=""):
        r = subprocess.run([NODE, "-e", O.OFF_MODEL_JS + src + ";process.stdout.write(JSON.stringify(" + expr + "))"],
                           capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        return json.loads(r.stdout)

    def test_names(self):
        self.assertEqual(self.js("[offShard('%s'),offShard('pub_apse2a_1_010'),offShard('other'),offShard(null),offName('calm_seas'),offName('US EAST'),offName(null)]" % A),
                         ["EUW1B 140", "APSE2A 010", "OTHER", None, "Calm Seas", "Us East", None])

    def test_spans(self):
        self.assertEqual(self.js("[offSpan(4),offSpan(192.9),offSpan(3600),offSpan(187200),offSpan(null),offSpan(-3),offHours(28813),offHours(300)]"),
                         ["00:04", "03:12", "1:00:00", "2 d 4 h", "—", "00:00", "8 h 00 min", "5 min"])

    def test_title_and_lamps_of_every_state(self):
        rows = self.js("['closed','csr','nodata','menu','join','in','lost'].map(st=>{const o={st,shard:st==='join'||st==='in'?'%s':null,cause:st==='lost'?'Timed Out':null,reason:st==='nodata'?'pass':null};"
                       "return [offTitle(o)[0],offSeq(o).map(x=>x[1]||'-').join('')]})" % A)
        self.assertEqual(rows, [["GAME CLOSED", "-----"], ["NO CSR LINK", "-a---"], ["NO TELEMETRY", "ga---"], ["MAIN MENU", "gg---"],
                                ["JOINING", "gggw-"], ["ON SERVER", "ggggg"], ["CONNECTION LOST", "gga--"]])
        self.assertEqual(self.js("[offTitle({st:'lost',failed:true,cause:'Timed Out'}),offTitle({st:'nodata',reason:'pass'})[2]]"),
                         [["JOIN FAILED", "a", ["CAUSE", "TIMED OUT"]], ["CAUSE", "TELEMETRY OFF"]])
        self.assertEqual(self.js("['reserved','used','free',null].map(why=>offTitle({st:'nodata',reason:'port',why})[2][1])"),
                         ["PORT RESERVED", "PORT IN USE", "TELEMETRY OFF", "TELEMETRY OFF"])
        self.assertEqual(self.js("[offSeq({st:'join',shard:null})[2],offSeq({st:'join',shard:'%s'},true).slice(2)]" % A),
                         [["JOINING", "w"], [["EUW1B 140", "g"], ["LOADED", "g"], ["SPAWNING", "w"]]])

    def test_what_to_do_when_no_data_comes(self):
        got = self.js("[{st:'csr'},{st:'nodata',reason:'pass'},{st:'nodata',reason:'port',why:'reserved'},{st:'nodata',reason:'other'},{st:'nodata',reason:'schema'}].map(o=>offHelp(o)[0])")
        self.assertEqual(got, ["Start CSR on the PC", "Turn On Game Telemetry", "See CSR on the PC", "Close the Other CSR", "Update CSR"])
        self.assertEqual(self.js("['menu','join','in','lost','closed'].map(st=>offHelp({st}))"), [None] * 5)
        self.assertIn("still loading", self.js("offHelp({st:'nodata',reason:'port',why:'free'})[1]"))       # every start of the game looks like this

    def test_the_bell_stays_on_the_upright_edge(self):
        # 2026-12-29: off a server the empty place of the AIR band pushed the bell out of the top bar
        import sc_slate_steel
        self.assertIn("#app.tall.offs #airMk{width:0}", sc_slate_steel.STEEL_CSS)
        self.assertIn("app.classList.toggle('offs',on)", O.OFF_JS)

    def ring(self, o, s="0"):
        return self.js("offRing(%s,%s)" % (o, s))

    def test_ring_of_every_state(self):
        for st, lit, fill, brk in (("closed", .12, 0, 0), ("nodata", .12, 0, 0), ("menu", 1, 1, 0), ("lost", .55, 1, 1), ("csr", .55, 1, 1), ("in", 1, 1, 0)):
            r = self.ring("{st:'%s',load:[26,62]}" % st)
            self.assertEqual((r["lit"], r["fill"], r["brk"], r["typ"], r["late"], r["key"]), (lit, fill, brk, None, False, st), st)
        self.assertLess(self.ring("{st:'closed'}")["ring"], self.ring("{st:'menu'}")["ring"])
        self.assertLess(self.ring("{st:'menu'}")["ring"], self.ring("{st:'join'}")["ring"])

    def test_ring_fills_with_the_load(self):
        f = self.js("[0,15,31,61,62].map(s=>offRing({st:'join',load:[26,62]},s).fill*72)")
        self.assertEqual([round(x, 3) for x in f], [0, 16, 34, 68, 69])          # whole segments
        r = self.ring("{st:'join',load:[26,62]}", "31")
        self.assertEqual(r["typ"][1], .96)
        self.assertAlmostEqual(r["typ"][0], 26 / 62 * .96)

    def test_ring_never_closes_before_you_are_in(self):
        for load in ("[26,62]", "[26,26]", "null"):
            for s in (62, 63, 900, 1e6):
                self.assertLess(self.ring("{st:'join',load:%s}" % load, str(s))["fill"], .97, (load, s))
        white, late = self.ring("{st:'join',load:[26,62]}", "62"), self.ring("{st:'join',load:[26,62]}", "62.5")
        self.assertEqual((white["late"], late["late"]), (False, True))
        self.assertEqual(late["col"], self.ring("{st:'lost'}")["col"])
        self.assertNotEqual(white["col"], late["col"])

    def test_what_moves(self):
        got = self.js("['closed','nodata','menu','join','in','lost','csr'].map(st=>offRing({st,load:null},5).move)")
        self.assertEqual(got, [True, True, True, True, False, False, False])

    def test_ring_without_known_times(self):
        f = self.js("[1,10,30,90,600].map(s=>offRing({st:'join',load:null},s))")
        self.assertEqual([x["fill"] for x in f], sorted(x["fill"] for x in f))
        self.assertEqual({(x["late"], x["typ"]) for x in f}, {(False, None)})

    def test_tape_marks(self):
        for h in (.1, 1, 8, 40):
            full = self.js("offTicks(1000,1000+%f*3600,3600).filter(x=>x[1]).length" % h)
            self.assertTrue(1 <= full <= 10, (h, full))

    def test_tape_drops_the_least_important_first(self):
        ev = "[{k:'death',t:1},{k:'bp',t:2},{k:'kill',t:3},{k:'done',t:4},{k:'bp',t:5}]"
        self.assertEqual(self.js("[5,4,3,1,0].map(n=>offPick(%s,n).map(e=>e.t).join(''))" % ev), ["12345", "1345", "134", "1", ""])

    def test_curves_hold_the_new_server_only(self):
        got = self.js("""(()=>{let J=null;const N=(shard,ping,sfps)=>({shard,ping,sfps});
J=offSample(J,{shard:null,age:0},N('local_shard',5,null),100);const a=J.L.length;
J=offSample(J,{shard:'%s',age:1},N('pub_old_1_1',50,30),101);const b=J.L.length;
J=offSample(J,{shard:'%s',age:2},N('%s',180,null),102);J=offSample(J,{shard:'%s',age:2.3},N('%s',181,null),102.3);
J=offSample(J,{shard:'%s',age:30},N('%s',182,9),130);const c=J.L;
J=offSample(J,{shard:'pub_x_1_2',age:1},N('pub_x_1_2',90,null),400);return [a,b,c,J.L]})()""" % ((A,) * 7))
        self.assertEqual(got[:2], [0, 0])
        self.assertEqual([(round(x["t"]), x["p"], x["f"]) for x in got[2]], [(2, 180, None), (30, 182, 9)])
        self.assertEqual([x["p"] for x in got[3]], [90])


@unittest.skipUnless(NODE, "node not installed")
class TurnTests(unittest.TestCase):
    """the emblem turns, coasts to a stop or glides to the front"""

    def js(self, body):
        r = subprocess.run([NODE, "-e", "const module={exports:{}};" + E.EMBLEM_TURN_JS + """const run=(o,go,inn,s,f)=>{let n=0;for(let i=0;i<s*30;i++){const y=o.y,v=o.v;if(emTurn(o,go,inn,1/30))n=i+1;f&&f(o,y,v)}return n/30},
mod=y=>((y-EMR)%Math.PI+Math.PI)%Math.PI,off=y=>Math.min(mod(y),Math.PI-mod(y));process.stdout.write(JSON.stringify((()=>{""" + body + "})()))"],
                           capture_output=True, text=True, timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr[-600:])
        return json.loads(r.stdout)

    def test_once_round_in_13_seconds(self):
        got = self.js("const o=emNew();run(o,true,false,3);const y=o.y;run(o,true,false,13);return o.y-y")
        self.assertAlmostEqual(got, 6.2832, 2)

    def test_still_from_the_start(self):
        self.assertEqual(self.js("const o=emNew();const n=run(o,false,false,2);return [n,o.y===EMR]"), [0, True])

    def test_from_any_angle_to_the_front_in_time_and_without_a_jump(self):
        got = self.js("""let worst=0,slow=0,jump=0,back=0;for(let a=0;a<26;a++){const o=emNew();run(o,true,false,3+a/2);const t=run(o,false,true,3,(o,y)=>{jump=Math.max(jump,o.y-y);back=Math.min(back,o.y-y)});
worst=Math.max(worst,off(o.y));slow=Math.max(slow,t)}return [worst,slow,jump,back]""")
        self.assertLess(got[0], 1e-6)
        self.assertLess(got[1], 3)
        self.assertLess(got[2], 2.5 / 30)
        self.assertGreaterEqual(got[3], 0)

    def test_a_lost_connection_lets_it_coast_but_not_edge_on(self):
        got = self.js("""let slow=0,edge=9,fast=0;for(let a=0;a<26;a++){const o=emNew();run(o,true,false,3+a/2);const v0=o.v,t=run(o,false,false,9,o=>{fast=Math.max(fast,o.v-v0)});
slow=Math.max(slow,t);edge=Math.min(edge,Math.abs((((o.y%Math.PI)+Math.PI)%Math.PI)-Math.PI/2));const y=o.y;run(o,false,false,5);if(o.y!==y)return 'moves'}return [slow,edge,fast]""")
        self.assertLess(got[0], 6)
        self.assertGreater(got[1], .5)
        self.assertLessEqual(got[2], 1e-9)

    def test_goes_on_after_a_stop(self):
        self.assertTrue(self.js("const o=emNew();run(o,true,false,4);run(o,false,false,8);const y=o.y;run(o,true,false,2);return o.y>y+.3"))


@unittest.skipUnless(NODE, "node not installed")
class LinkTests(unittest.TestCase):
    def test_no_alarms_until_you_are_in(self):
        J = sc_slate.SLATE_JS
        src = re.search(r"let OFFEND=0;.*?\n", J).group(0) + re.search(r"const CSRL=.*?\n.*?\n", J).group(0)
        code = "let N=1000,MODEL={};Date.now=()=>N;" + src + """const o=[],go=(p,dt)=>{N+=dt;MODEL={off:offLink(p)};o.push(offQuiet())};
go({off:null},0);go({off:{st:'menu',age:1}},100);go({off:{st:'join',age:1}},100);go({off:null},100);go({off:null},2900);go({off:null},200);go({off:null},100);process.stdout.write(JSON.stringify(o))"""
        r = subprocess.run([NODE, "-e", code], capture_output=True, text=True, timeout=60)
        self.assertEqual(json.loads(r.stdout or "0"), [False, True, True, True, True, False, False], r.stderr[-300:])
        for js in (sc_slate_k2.K2_JS, sc_slate_snd.SND_JS, sc_slate.SLATE_VITALS_JS):
            self.assertIn("offQuiet()", js)

    def test_csr_gone(self):
        src = re.search(r"const CSRL=.*?\n.*?\n", sc_slate.SLATE_JS).group(0)
        code = "let N=1000,OFFEND=0;Date.now=()=>N;" + src + """const o=[],s=x=>o.push(x&&[x.st,x.age]);s(offLink({off:null}));N+=5000;s(offLink(null));N+=6000;s(offLink(null));
N+=1000;s(offLink({off:{st:'menu',age:4,last:{a:1}}}));N+=3000;s(offLink(null));N+=9000;const x=offLink(null);s(x);process.stdout.write(JSON.stringify([o,x.last]))"""
        r = subprocess.run([NODE, "-e", code], capture_output=True, text=True, timeout=60)
        self.assertEqual(json.loads(r.stdout or "0"), [[None, None, ["csr", 11], ["menu", 4], ["menu", 4], ["csr", 12]], {"a": 1}], r.stderr[-300:])


class PageTests(unittest.TestCase):
    def test_served_with_main(self):
        txt = F.built()["/live/main.js"][1]
        self.assertNotIn("__OFF__", txt)
        self.assertIn("const OFF_PIC=\"data:image/webp;base64,", txt)
        for part in ("offStep(", "#ost", "offShard"):
            self.assertIn(part, txt)

    def test_emblem_is_in_the_scene(self):
        txt = F.built()["/live/scene.js"][1]
        self.assertNotIn("__EMBLEM", txt)
        self.assertNotIn("module.exports = {EMR", txt)
        for part in ("SH.emb=", "function emBuild(", "function emTurn(", "emStep(dt)", "emDraw(vp,C)"):
            self.assertIn(part, txt)

    def test_the_keys_are_gone_off_a_server(self):
        self.assertRegex(O.OFF_CSS, r"\.off :is\([^)]*#deck[^)]*\)\{display:none!important\}")


if __name__ == "__main__":
    unittest.main()
