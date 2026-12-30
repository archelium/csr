"""POWER MANAGEMENT in Kestrel (sc_slate_pips): the bars, the preset editor, the page's wiring and the tablet's route."""
import http.client
import json
import os
import shutil
import subprocess
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_keys  # noqa: E402
import sc_slate  # noqa: E402
import sc_slate_k2p  # noqa: E402
import sc_slate_pips as P  # noqa: E402
import sc_stats  # noqa: E402

NODE = shutil.which("node")


@unittest.skipUnless(NODE, "node not installed")
class DisplayInfoTests(unittest.TestCase):
    def test_level_four_only_after_a_one_that_brought_nothing(self):
        fn = next(ln for ln in P.PIPS_JS.splitlines() if ln.startswith("const dspLevel="))
        js = "const DSP={on1:0},o=[];" + fn + "o.push(dspLevel());DSP.on1=Date.now()-5000;o.push(dspLevel());DSP.on1=Date.now()-13000;o.push(dspLevel());process.stdout.write(JSON.stringify(o))"
        r = subprocess.run([NODE, "-e", js], capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(json.loads(r.stdout), [1, 1, 4])
        self.assertIn("DSP.on1=0}const e=", P.PIPS_JS)       # read once: the next off starts at 1 again


@unittest.skipUnless(NODE, "node not installed")
class ModelTests(unittest.TestCase):
    def js(self, expr):
        src = "const module={exports:{}};" + P.PIPS_MODEL_JS + "process.stdout.write(JSON.stringify(%s))" % expr
        r = subprocess.run([NODE, "-e", src], capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_bars_match_the_server(self):
        vals = ["min", -3, -2, -1, 0, 1, 2, 3, "max"]
        self.assertEqual(self.js("PIP_V"), vals)
        self.assertEqual(max(v for v in vals if isinstance(v, int)), sc_keys.STEP_MAX)
        self.assertEqual(self.js("PIP_G"), list(sc_keys.GROUPS))

    def test_no_weapons_column_without_fitted_guns(self):
        """a Golem OX names its two repeaters in the stream, with the guns taken off it names none (2026-12-28)"""
        line = next(x for x in P.PIPS_JS.split("\n") if x.startswith("const ppGroups="))
        got = self.js("(()=>{let MODEL;const CAPS=()=>({pilotGunList:[1,1],sys:{shield:[1]}});%s;return [[1,1],[],null].map(w=>{MODEL={weapons:w};return ppGroups()})})()" % line)
        self.assertEqual(got, [["weapons", "engine", "shields"], ["engine", "shields"], ["engine", "shields"]])

    def test_steps_from_the_reset(self):
        """no pip count: ships have other columns, a Centaurus 4, 6 and 8 blocks with the reset at 1, 2 and 1"""
        got = self.js("[null,'min',-2,0,1,5,'max'].map(v=>[pipSays(v),pipBars(v).map(Number).join('')])")
        self.assertEqual(got, [["\u2014", "0000000"], ["MIN", "1111000"], ["\u22122", "0111000"], ["0", "0001000"], ["+1", "0001100"], ["+5", "0001111"], ["MAX", "0001111"]])

    def test_every_editor_value_can_be_saved(self):
        for v in self.js("PIP_V"):
            self.assertIsNotNone(sc_keys.clean_preset({"name": "A", "weapons": v, "engine": 0, "shields": 0}), v)

    def test_editor_steps(self):
        self.assertEqual(self.js("[pipStep(3,'up'),pipStep('max','up'),pipStep('max','down'),pipStep(-3,'down'),pipStep('min','down'),"
                                 "pipStep(0,'max'),pipStep(2,'min')]"), ["max", "max", 3, "min", "min", "max", "min"])

    def test_every_refusal_has_words(self):
        self.assertEqual(self.js("['OFF','NOT_IN_FRONT','NO_KEY','NO_GAME','ERROR'].map(pipMsg)"),
                         ["TURNED OFF IN CSR", "GAME NOT IN FRONT", "NO KEY SET", "NO GAME", "NOT SENT"])

    def test_name(self):
        self.assertEqual(self.js("pipName('brawl <3 now')"), "BRAWL 3 ")


class PageTests(unittest.TestCase):
    def test_in_the_page(self):
        html = sc_slate.slate_html()
        for s in ("/api/telemetry/pips", "function ppCombat", "MODEL.pips=", "POWER MANAGEMENT"):
            self.assertIn(s, html)


    def test_switch_in_the_settings(self):
        with open(sc_stats.__file__, encoding="utf-8") as fh:
            src = fh.read()
        self.assertIn('id="tlmPowerKeys"', src)
        self.assertIn("tlmSave({power_keys:e.target.checked})", src)

    def test_live_payload_has_the_pips(self):
        with mock.patch.object(sc_stats, "tlm_settings", lambda: {}):
            d = sc_stats.live_payload(lambda: {"state": "waiting", "snapshot": {}, "events": []})
        self.assertEqual(d["pips"], {"on": False, "presets": sc_keys.PRESETS, "last": None, "preset": None})


class RouteTests(unittest.TestCase):
    def test_tablet_needs_the_key(self):
        port = sc_stats.start_phone_server([0], key="k1", live=lambda: {}, host="127.0.0.1")
        self.addCleanup(sc_stats.stop_phone_server)
        got = []

        def post(path):
            c = http.client.HTTPConnection("127.0.0.1", port, timeout=5)
            c.request("POST", path, body='{"reset":1}', headers={"Content-Type": "application/json"})
            r = c.getresponse()
            out = r.status, r.read()
            c.close()
            return out
        with mock.patch.object(sc_stats, "_PIPS", mock.Mock(do=lambda b, here=False: got.append(b) or {"ok": True, "status": "OK"})):
            self.assertEqual(post("/api/telemetry/pips")[0], 403)
            self.assertEqual(post("/api/telemetry/pips?k=bad")[0], 403)
            self.assertEqual(got, [])
            self.assertEqual(post("/api/telemetry/pips?k=k1")[0], 200)
        self.assertEqual(got, [{"reset": 1}])


if __name__ == "__main__":
    unittest.main()
