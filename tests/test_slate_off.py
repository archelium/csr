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
        self.assertEqual(rows, [["GAME CLOSED", "-----"], ["NO CSR LINK", "-r---"], ["NO TELEMETRY", "ga---"], ["MAIN MENU", "gg---"],
                                ["JOINING", "gggw-"], ["ON SERVER", "ggggg"], ["CONNECTION LOST", "ggr--"]])
        self.assertEqual(self.js("[offTitle({st:'lost',failed:true,cause:'Timed Out'}),offTitle({st:'nodata',reason:'pass'})[2]]"),
                         [["JOIN FAILED", "r", ["CAUSE", "TIMED OUT"]], ["CAUSE", "TELEMETRY OFF"]])
        self.assertEqual(self.js("[offSeq({st:'join',shard:null})[2],offSeq({st:'join',shard:'%s'},true).slice(2)]" % A),
                         [["JOINING", "w"], [["EUW1B 140", "g"], ["LOADED", "g"], ["SPAWNING", "w"]]])

    def test_load_bar(self):
        got = self.js("[offLoad([26,67],null),offLoad([26,67],35),offLoad([26,67],90),offLoad(null,30)]")
        self.assertEqual((got[0][0], got[0][3]), (0, False))
        self.assertTrue(got[1][1] < got[1][0] < got[1][2] <= 100)
        self.assertEqual((got[2][0], got[2][3]), (100, True))
        self.assertEqual(got[3], [50, 0, 0, False])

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
class LinkTests(unittest.TestCase):
    def test_csr_gone(self):
        src = re.search(r"const CSRL=.*?\n.*?\n", sc_slate.SLATE_JS).group(0)
        code = "let N=1000;Date.now=()=>N;" + src + """const o=[],s=x=>o.push(x&&[x.st,x.age]);s(offLink({off:null}));N+=5000;s(offLink(null));N+=6000;s(offLink(null));
N+=1000;s(offLink({off:{st:'menu',age:4,last:{a:1}}}));N+=3000;s(offLink(null));N+=9000;const x=offLink(null);s(x);process.stdout.write(JSON.stringify([o,x.last]))"""
        r = subprocess.run([NODE, "-e", code], capture_output=True, text=True, timeout=60)
        self.assertEqual(json.loads(r.stdout or "0"), [[None, None, ["csr", 11], ["menu", 4], ["menu", 4], ["csr", 12]], {"a": 1}], r.stderr[-300:])


class PageTests(unittest.TestCase):
    def test_served_with_main(self):
        txt = F.built()["/live/main.js"][1]
        self.assertNotIn("__OFF__", txt)
        for part in ("offStep(", "#ost", "offShard"):
            self.assertIn(part, txt)

    def test_the_keys_are_gone_off_a_server(self):
        self.assertRegex(O.OFF_CSS, r"\.off :is\([^)]*#deck[^)]*\)\{display:none!important\}")


if __name__ == "__main__":
    unittest.main()
