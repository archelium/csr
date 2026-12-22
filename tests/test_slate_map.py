"""Kestrel map auto-follow (sc_slate.SLATE_MAP_MODEL_JS) run in Node."""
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
BASE = {"sys": "stanton", "place": "", "deep": 0, "qt": "idle", "landed": False, "foot": False, "eva": False,
        "atmo": False, "onBody": False, "surf": True}


@unittest.skipUnless(NODE, "node not installed")
class MapFollowTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._td = tempfile.TemporaryDirectory()
        with open(os.path.join(cls._td.name, "m.js"), "w", encoding="utf-8") as fh:
            fh.write(sc_slate.SLATE_MAP_MODEL_JS)

    @classmethod
    def tearDownClass(cls):
        cls._td.cleanup()

    def js(self, expr):
        r = subprocess.run([NODE, "-e", "const M=require('./m.js');process.stdout.write(JSON.stringify(" + expr + "))"],
                           cwd=self._td.name, capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def mode(self, **kw):
        return self.js("M.mapWant(%s)" % json.dumps(dict(BASE, **kw)))["mode"]

    def test_open_space_is_system(self):
        self.assertEqual(self.mode(), "sys")

    def test_quantum_is_system(self):
        self.assertEqual(self.mode(deep=2, place="Port Tressler", qt="aligning"), "sys")
        self.assertEqual(self.mode(deep=2, qt="traveling", atmo=True, onBody=True), "sys")

    def test_near_station_or_moon_is_local(self):
        self.assertEqual(self.mode(deep=2, place="Port Tressler"), "loc")
        self.assertEqual(self.mode(deep=2, place="Daymar", onBody=True), "loc")   # in space near a moon

    def test_hangar_at_station_is_local(self):
        self.assertEqual(self.mode(deep=2, place="Everus Harbor", landed=True), "loc")

    def test_landed_or_in_atmosphere_is_surface(self):
        self.assertEqual(self.mode(deep=2, place="Hurston", landed=True, onBody=True), "surf")
        self.assertEqual(self.mode(deep=1, place="Hurston", atmo=True), "surf")

    def test_surface_needs_places(self):
        self.assertEqual(self.mode(deep=1, place="Hurston", atmo=True, surf=False), "loc")
        self.assertEqual(self.mode(deep=2, place="Lorville", foot=True, onBody=True, surf=False), "loc")

    def test_on_foot(self):
        self.assertEqual(self.mode(deep=3, place="Lorville", foot=True, onBody=True), "surf")
        self.assertEqual(self.mode(deep=2, place="Port Tressler", foot=True), "loc")
        self.assertEqual(self.mode(deep=2, place="PSS Lambda", foot=True, eva=True, onBody=True), "loc")   # EVA floats

    def test_system_follows(self):
        w = self.js("M.mapWant(%s)" % json.dumps(dict(BASE, sys="nyx")))
        self.assertEqual((w["sys"], w["mode"]), ("nyx", "sys"))
        self.assertIsNone(self.js("M.mapWant({sys:null})"))

    def test_tap_sticks_until_situation_changes(self):
        got = self.js("""(()=>{const w1=M.mapWant(%s),w2=M.mapWant(%s);
          const a=M.mapFollow('',w1,false), b=M.mapFollow(a.key,w1,true), c=M.mapFollow(b.key,w1,false),
                d=M.mapFollow(b.key,w2,true);
          return [a.apply,a.manual,b.apply,b.manual,c.apply,d.apply,d.manual,d.key===w2.key]})()""" % (
            json.dumps(dict(BASE, deep=2, place="Port Tressler")), json.dumps(dict(BASE, deep=2, place="Everus Harbor"))))
        # first sight applies; after a tap the same situation holds; a new place applies and clears the tap
        self.assertEqual(got, [True, False, False, True, True, True, False, True])


class MapPageTests(unittest.TestCase):
    def test_wired(self):
        js = sc_slate.SLATE_JS
        self.assertIn("mapFollow(MAPF.key", js)
        self.assertEqual(js.count("MAPF.manual=true"), 5)   # system, surface place, local place, phone mode, map mode
        self.assertNotIn("MAPSET", js)
        self.assertIn("mapWant(", sc_slate.slate_html())


if __name__ == "__main__":
    unittest.main()
