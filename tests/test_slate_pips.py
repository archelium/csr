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
class ModelTests(unittest.TestCase):
    def js(self, expr):
        src = "const module={exports:{}};" + P.PIPS_MODEL_JS + "process.stdout.write(JSON.stringify(%s))" % expr
        r = subprocess.run([NODE, "-e", src], capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_bars_match_the_server(self):
        vals = ["min", -3, -2, -1, 0, 1, 2, 3, "max"]
        self.assertEqual(self.js("PIP_V"), vals)
        self.assertEqual(self.js("PIP_V.map(pipLv)"), [sc_keys.level(v) for v in vals])
        self.assertEqual(self.js("[PIP_N,PIP_AT,PIP_G]"), [sc_keys.BARS, sc_keys.RESET_AT, list(sc_keys.GROUPS)])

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

    def test_ground_vehicles_get_the_key_too(self):
        # the Spartan sends no power block and has no quantum key (2026-12-26)
        self.assertIn("D.list.splice(k<0?D.list.length:k,0,{id:'pgp'", P.PIPS_JS)
        self.assertIn("VK()!=='space'&&!!(MODEL.pips&&MODEL.pips.on)", sc_slate_k2p.K2P_JS)

    def test_key_stays_while_the_ship_is_cold(self):
        # Asgard with its engines off (2026-12-26): FLIGHT READY took the only slot
        self.assertIn("PGC.s&&pgOk('p')){let k=D.list.findIndex(b=>b.id==='hail')", sc_slate.slate_html())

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
        with mock.patch.object(sc_stats, "_PIPS", mock.Mock(do=lambda b: got.append(b) or {"ok": True, "status": "OK"})):
            self.assertEqual(post("/api/telemetry/pips")[0], 403)
            self.assertEqual(post("/api/telemetry/pips?k=bad")[0], 403)
            self.assertEqual(got, [])
            self.assertEqual(post("/api/telemetry/pips?k=k1")[0], 200)
        self.assertEqual(got, [{"reset": 1}])


if __name__ == "__main__":
    unittest.main()
