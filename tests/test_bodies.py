"""Surface pictures of planets and moons: where a place is in the picture, which size, what happens without one."""
import json
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import sc_assets  # noqa: E402
import sc_bodies  # noqa: E402
import sc_csr_places  # noqa: E402
import sc_live_files  # noqa: E402
import sc_poi_data as poi  # noqa: E402
import sc_slate_scene  # noqa: E402

NODE = shutil.which("node")
try:
    import build_planet_maps as maps
except ImportError:             # needs numpy and Pillow
    maps = None

FAKE = r"""
let NOW = 1000, ASKED = [], GONE = 0, STATUS = {}, TIDY = null, WOKE = 0;
globalThis.performance = {now: () => NOW};
globalThis.setInterval = f => { TIDY = f; return 1; }; globalThis.clearInterval = () => { TIDY = null; };
globalThis.setTimeout = f => { queueMicrotask(f); return 1; };
globalThis.fetch = async u => { ASKED.push(u); return {ok: !STATUS[u], status: STATUS[u] || 200, blob: async () => u}; };
globalThis.createImageBitmap = async b => ({width: String(b).includes('4096') ? 4096 : 1024, height: String(b).includes('4096') ? 2048 : 512, close() {}});
const gl = new Proxy({}, {get: (_, k) => k === 'createTexture' ? () => ({}) : k === 'deleteTexture' ? () => { GONE++; } : /^[A-Z_0-9]+$/.test(k) ? 1 : () => null});
const rest = () => new Promise(f => setImmediate(() => setImmediate(() => setImmediate(f))));
const B = new BodyPics(gl, (n, s) => n + s, () => { WOKE++; });
"""


def node(src):
    r = subprocess.run([NODE, "-e", sc_bodies.BODY_JS + src], capture_output=True, text=True, encoding="utf-8", timeout=60)
    if r.returncode:
        raise AssertionError(r.stderr[-1500:])
    return json.loads(r.stdout)


class SizesTests(unittest.TestCase):
    def store(self, items):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        return sc_assets.Store({"items": items, "blobs": []}, d.name)

    def test_small_first_and_only_what_is_listed(self):
        s = self.store({"body-1024": {"nyx i": 0, "daymar": 1}, "body-4096": {"nyx i": 2}})
        self.assertEqual(sc_bodies.sizes("Nyx I", s), [1024, 4096])
        self.assertEqual(sc_bodies.sizes("Daymar", s), [1024])
        self.assertEqual(sc_bodies.sizes("Crusader", s), [])

    def test_a_list_without_pictures_asks_for_nothing(self):
        self.assertEqual(sc_bodies.sizes("Daymar", self.store({"mesh": {"x": 0}})), [])

    def test_kestrel_gets_them_with_its_bodies(self):
        for n, b in sc_live_files.bodies().items():
            self.assertIsInstance(b[5], list, n)


@unittest.skipUnless(NODE, "no node")
class PageTests(unittest.TestCase):
    def test_where_a_direction_is_in_the_picture(self):
        got = node("console.log(JSON.stringify([[1,0,0],[0,1,0],[-1,0,0],[0,-1,0],[0,0,5],[0,0,-5]].map(bodyUV)))")
        for uv, want in zip(got, [(0, .5), (.25, .5), (.5, .5), (.75, .5), (None, 0), (None, 1)]):
            if want[0] is not None:
                self.assertAlmostEqual(uv[0], want[0])
            self.assertAlmostEqual(uv[1], want[1])

    def test_every_place_by_latitude_and_longitude(self):
        rows = [r[3:6] for r in poi.PLACES["microTech"] + poi.PLACES["Nyx I"][:200]]
        for v, uv in zip(rows, node("console.log(JSON.stringify(%s.map(bodyUV)))" % json.dumps(rows))):
            lon, lat = math.degrees(math.atan2(v[1], v[0])) % 360, math.degrees(math.asin(v[2] / math.dist(v, (0, 0, 0))))
            self.assertAlmostEqual(uv[0] * 360 % 360, lon, 6)
            self.assertAlmostEqual(90 - uv[1] * 180, lat, 6)

    def test_size(self):
        got = node("console.log(JSON.stringify([bodySize([1024,4096],500,0),bodySize([1024,4096],950,1024),bodySize([1024,4096],800,1024),"
                   "bodySize([1024,4096],800,4096),bodySize([1024,4096],600,4096),bodySize([1024],5000,0),bodySize([],5000,0)]))")
        self.assertEqual(got, [1024, 4096, 1024, 4096, 1024, 1024, 0])

    def test_small_one_first_then_the_large_one(self):
        got = node(FAKE + """(async () => { const o = [], z = e => e && e.size, H = [1024, 4096];
          o.push(z(B.get('N', H, 2000)), ASKED.slice()); await rest(); o.push(z(B.get('N', H, 2000)), ASKED.slice()); await rest(); await rest(); await rest(); await rest();
          o.push(z(B.get('N', H, 2000)), WOKE); console.log(JSON.stringify(o)); })()""")
        self.assertEqual(got, [None, ["N1024"], 1024, ["N1024", "N4096"], 4096, 2])

    def test_without_one_the_globe_stays_plain_and_asks_again_later(self):
        got = node(FAKE + """(async () => { const o = []; STATUS.N1024 = 503;
          o.push(B.get('X', [], 500), B.get('N', [1024], 500)); await rest(); o.push(B.get('N', [1024], 500)); await rest(); o.push(ASKED.length);
          NOW += 61000; STATUS = {}; B.get('N', [1024], 500); await rest(); o.push(!!B.get('N', [1024], 500), ASKED.length); console.log(JSON.stringify(o)); })()""")
        self.assertEqual(got, [None, None, None, 1, True, 2])

    def test_what_is_not_on_screen_is_let_go(self):
        got = node(FAKE + """(async () => { const o = []; B.get('N', [1024], 500); B.get('M', [1024], 500); await rest(); const n = B.get('N', [1024], 500);
          B.still = e => e === n; NOW += 10000; TIDY(); o.push(GONE); NOW += 15000; TIDY(); o.push(GONE, [...B.m.keys()]); B.end(); o.push(GONE, B.m.size); console.log(JSON.stringify(o)); })()""")
        self.assertEqual(got, [0, 1, ["N1024"], 2, 0])

    def test_kestrels_shader_turns_the_way_its_marks_do(self):
        """The shader's way back from the globe on screen to the body, written out in the shader, against gPt() that places the marks."""
        s = sc_slate_scene.SCENE_JS
        q = re.search(r"vec3 q=(vec3\(n\.x,[^;]+\));", s).group(1)
        p = re.search(r"vec3 p=(vec3\(-q\.z\*cg[^;]+?\)),t=", s).group(1)
        gpt = re.search(r"function gPt\(u\)\{.+?\]\}", s).group(0)
        far = node("const RAD=Math.PI/180,cl=(x,a,b)=>x<a?a:x>b?b:x,vec3=(x,y,z)=>({x,y,z});let A;" + gpt + """
          let far=0;for(const gy of[0,40,-130])for(const gp of[0,25,-70])for(const u of[[1,0,0],[.6,.64,.48],[-.36,.48,-.8],[0,-.6,.8]]){A={gy,gp};const v=gPt(u),n=vec3(...v),c=Math.cos(gp*RAD),s=Math.sin(gp*RAD),cg=Math.cos(gy*RAD),sg=Math.sin(gy*RAD);
            const q=""" + q + ",p=" + p + """;far=Math.max(far,Math.hypot(p.x-u[0],p.y-u[1],p.z-u[2]))}console.log(far)""")
        self.assertLess(far, 1e-9)

    def test_csr_draws_without_webgl(self):
        self.assertIn("if(!gl) return null;", sc_csr_places.PLACES_JS)
        self.assertIn("if(tex){", sc_csr_places.PLACES_JS)


@unittest.skipUnless(maps, "no numpy")
class FitTests(unittest.TestCase):
    """The proof the pictures rest on, with a made-up height map that has every place at its own height."""

    def elev(self, turn=0):
        import numpy as np
        lon, lat, h = maps.ground("Hurston")
        a = np.full((512, 1024), 0.0)
        for o, b, z in zip(lon, lat, h):
            y, x = int((90 - b) / 180 * 512), int((o + turn) % 360 / 360 * 1024)
            a[max(0, y - 2):y + 3, max(0, x - 2):x + 3] = z
        return a

    def test_right_way_round(self):
        f = maps.fit("Hurston", self.elev())
        self.assertTrue(maps.proven(f), f)

    def test_turned_map_is_refused(self):
        self.assertFalse(maps.proven(maps.fit("Hurston", self.elev(90))))

    def test_mirrored_map_is_refused(self):
        self.assertFalse(maps.proven(maps.fit("Hurston", self.elev()[:, ::-1])))

    def test_gas_giants_have_nothing_to_prove(self):
        self.assertFalse(maps.proven(None))


if __name__ == "__main__":
    unittest.main()
