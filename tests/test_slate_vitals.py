"""Kestrel air band and heart-rate bands (sc_slate.SLATE_VITALS_MODEL_JS) run in Node."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_slate  # noqa: E402

NODE = shutil.which("node")


@unittest.skipUnless(NODE, "node not installed")
class VitalsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._td = tempfile.TemporaryDirectory()
        with open(os.path.join(cls._td.name, "v.js"), "w", encoding="utf-8") as fh:
            fh.write(sc_slate.SLATE_VITALS_MODEL_JS)

    @classmethod
    def tearDownClass(cls):
        cls._td.cleanup()

    def js(self, expr):
        r = subprocess.run([NODE, "-e", "const V=require('./v.js');process.stdout.write(JSON.stringify(" + expr + "))"],
                           cwd=self._td.name, capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_radiation_levels_by_suit(self):
        got = self.js("[[0,26000,true],[60,26000,true],[80,26000,true],[150,26000,true],[60,15200,true],[1,26000,false],"
                      "[1,null,true],[null,26000,true]].map(a=>V.radLevel(...a))")
        self.assertEqual(got, ["none", "low", "warn", "bad", "warn", "bad", "bad", None])

    def test_suit_fills_over_its_scrub_rate_and_clears_below(self):
        got = self.js("(()=>{let R=null,o=[];for(let t=0;t<=20;t++){R=V.radStep(R,1145.8,26000,t);o.push(R)}"
                      "const full=[...Array(20)].reduce((r,_,i)=>V.radStep(r,1145.8,26000,21+i),R);"
                      "const back=V.radStep(full,0,26000,41);return [o[0],o[10],full,back]})()")
        self.assertEqual((got[0]["dose"], got[0]["left"]), (0, 26))
        self.assertAlmostEqual(got[1]["dose"], 10000, places=3)
        self.assertAlmostEqual(got[1]["left"], 16, places=3)
        self.assertEqual((got[2]["frac"], got[2]["left"]), (1, 0))
        self.assertAlmostEqual(got[3]["dose"], 26000 - 145.8, places=3)
        self.assertIsNone(got[3]["left"])

    def test_connection_from_a_real_frame(self):
        # 2026-12-24, Nyx, EU shard. No packet loss is sent when it is 0
        dbg = {"fps": 34.99, "main_thread_ms": 25.47, "gpu_ms": 21.11, "shard_id": "pub_euw1b_1",
               "network": {"ping_ms": 174.85, "bits_per_second_in": 3698537, "bits_per_second_out": 489532},
               "server": {"fps": 30.0, "min_frame_time_ms": 32.6}}
        n = self.js("V.netInfo(%s)" % json.dumps(dbg))
        self.assertEqual((n["ping"], n["loss"], n["sfps"], n["hitch"]), (174.85, 0, 30.0, 0))
        self.assertIsNone(self.js("V.netInfo(undefined)"))
        v = lambda usual, **kw: self.js("V.netVerdict(%s,%s)" % (json.dumps(dict(n, **kw)), json.dumps(usual)))
        self.assertEqual(v(175)["cls"], "ok")
        self.assertEqual([v(175, loss=2)["link"], v(175, loss=6)["link"], v(175, ping=520)["link"]], ["warn", "bad", "bad"])
        self.assertEqual([v(175, sfps=12)["srv"], v(175, sfps=5)["srv"]], ["warn", "bad"])
        self.assertIn("connection looks fine", v(175, sfps=5)["txt"])
        self.assertIn("server itself runs fine", v(175, loss=6)["txt"])

    def test_heart_bands(self):
        got = self.js("[30,49,50,99,100,139,140,169,170,210,99.4,null,NaN].map(b=>{const x=V.hrBand(b);return x&&x[2]})")
        self.assertEqual(got, ["LOW", "LOW", "REST", "REST", "UP", "UP", "HIGH", "HIGH", "MAX", "MAX", "REST", None, None])

    def test_heart_colour_rises(self):
        got = self.js("[45,70,120,150,180].map(b=>V.hrBand(b)[3])")
        self.assertEqual(got, ["#ffb347", "#5be69a", "#ffd166", "#ff8a3d", "#ff5468"])

    def test_air_kind(self):
        got = self.js("[[true,1,0],[false,0.001,0],[true,0.6,-0.5],[false,0.4,0.2],[null,1,0],"
                      "[true,0.01,-0.5],[false,0.99,0.2],[true,1,-0.05]].map(a=>V.airKind(...a))")
        self.assertEqual(got, ["ok", "none", "vent", "rep", "unk", "ok", "none", "ok"])

    def test_air_text(self):
        got = self.js("[V.airText('ok',true),V.airText('none',false),V.airText('vent',false,'0.42 atm')]")
        self.assertEqual(got, [["CABIN AIR", "breathable"], ["NO AIR", "helmet on"], ["VENTING", "0.42 atm ↓"]])


class VitalsPageTests(unittest.TestCase):
    def test_slots_in_page(self):
        html = sc_slate.slate_html()
        for k in ("mkAir", "mkCab", "mkHr", "hrPill", "airband", "prefers-reduced-motion"):
            self.assertIn(k, html, k)


if __name__ == "__main__":
    unittest.main()
