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
