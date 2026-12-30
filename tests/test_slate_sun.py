"""Day or night on Kestrel: which place counts, what the line says, and that it is on the page."""
import json
import os
import shutil
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT]
import sc_live_files  # noqa: E402
import sc_slate_mini  # noqa: E402
import sc_slate_sun  # noqa: E402

NODE = shutil.which("node")
OK = {"body": "Nyx I", "u": [1, 0, 0]}
STOP = {"body": "Hurston", "u": [0, 1, 0], "eta": 95}
SKY = {"gm": {"x": 1, "y": 2, "z": 3}, "t": 900}


def run(js):
    r = subprocess.run([NODE, "-e", sc_slate_mini.MINI_MODEL_JS + sc_slate_sun.SUN_MODEL_JS + "process.stdout.write(JSON.stringify(" + js + "))"], capture_output=True, text=True, encoding="utf-8", timeout=30)
    if r.returncode:
        raise AssertionError(r.stderr[-900:])
    return json.loads(r.stdout)


def spot(**o):
    return run("sunSpot(" + json.dumps(dict({"foot": False, "ok": None, "h": None, "sky": None, "sys": "nyx", "jump": False, "stop": None, "t": 1000}, **o)) + ")")


@unittest.skipUnless(NODE, "needs node")
class Model(unittest.TestCase):
    def test_the_place_you_are_at_comes_first(self):
        self.assertEqual(spot(foot=True, ok=OK, stop=STOP)["where"], "")
        self.assertEqual(spot(ok=OK, h=3)["where"], "")
        self.assertEqual(spot(ok=OK, h=14200, stop=STOP), {"q": dict(OK, t=1000), "where": "BELOW"})

    def test_in_space_the_next_stop(self):
        self.assertEqual(spot(stop=STOP, sky=SKY), {"q": dict(STOP, t=1000), "where": "THERE"})
        self.assertEqual(spot(ok=OK, stop=STOP, jump=True)["where"], "THERE")
        self.assertEqual(spot(sky=SKY)["q"], dict(SKY, sys="nyx"))
        self.assertIsNone(spot(sky=dict(SKY, t=800)))           # too old for a ship that moves
        self.assertIsNone(spot(sky=SKY, foot=True))
        self.assertIsNone(spot())

    def test_the_line(self):
        self.assertEqual(run("[sunLine({day:true,s:900},'',0),sunLine({day:false,s:900},'THERE',-300),sunLine({day:false,s:4000},'BELOW',400),sunLine({day:true,s:20},'',0)]"),
                         [{"day": True, "word": "DAY", "next": "Night in 15 min"}, {"day": False, "word": "NIGHT THERE", "next": "Day in 20 min"},
                          {"day": False, "word": "NIGHT BELOW", "next": "Day in 1 h"}, {"day": True, "word": "DAY", "next": "Night now"}])
        self.assertEqual(run("[4000,900].map(s=>sunLine({day:false,s},'BELOW',0,true).next)"), ["Day in 1:07 h", "Day in 15 min"])      # a narrow panel
        self.assertEqual(run("[sunLine(null,'',0),sunLine({pole:true,day:null},'',0)]"), [None, None])


class Files(unittest.TestCase):
    def test_it_is_on_the_page(self):
        js = sc_live_files._main()
        for x in ("function sunPart", "sun:sunArrive", 'id=\\"msn\\"' if 'id=\\"msn\\"' in js else 'id="msn"'):
            self.assertIn(x, js)


@unittest.skipUnless(NODE, "needs node")
class NoPosition(unittest.TestCase):
    ON = {"live": True, "alive": True, "nopos": True, "near": True, "jump": False, "shown": False, "s": 20}

    def line(self, **o):
        return run("posLine(" + json.dumps(dict(self.ON, **o)) + ")")

    def test_it_says_what_brings_one(self):
        self.assertEqual(self.line(), {"word": "NO POSITION", "dsp": True, "cmd": None, "more": True})
        self.assertEqual(self.line(clip=True), {"word": "NO POSITION", "dsp": True, "cmd": None, "more": False})
        for shown in (True, None):                      # it is on already, or CSR doesn't read the screen
            self.assertEqual(self.line(shown=shown), {"word": "NO POSITION", "dsp": False, "cmd": None, "more": True})          # typing /showlocation brings nothing yet
            self.assertEqual(self.line(shown=shown, clip=True)["cmd"], "/showlocation")

    def test_the_switch_says_that_it_reads_the_clipboard(self):
        self.assertLess(sc_slate_sun.SUN_JS.index("READS THE CLIPBOARD"), sc_slate_sun.SUN_JS.index("TURN ON"))
        self.assertIn("if(v!=='on')return;fetch(api('/api/telemetry/clip')", sc_slate_mini.MINI_JS)

    def test_only_where_a_position_would_be(self):
        for o in ({"live": False}, {"alive": False}, {"nopos": False}, {"near": False}, {"jump": True}, {"s": 3}):
            self.assertIsNone(self.line(**o), o)


if __name__ == "__main__":
    unittest.main()
