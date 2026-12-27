"""Ship models as the browser reads them (sc_slate.SLATE_HOLO_MODEL_JS, holoMeshParse) run in Node."""
import base64
import json
import os
import shutil
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_slate  # noqa: E402
import sc_slate_k2  # noqa: E402
import sc_slate_meshes  # noqa: E402

NODE = shutil.which("node")


@unittest.skipUnless(NODE, "node not installed")
class MeshParseTests(unittest.TestCase):
    def parse(self, raw):
        src = ("const module={exports:{}};" + sc_slate.SLATE_HOLO_MODEL_JS + "const b=Buffer.from(require('fs').readFileSync(0,'utf8'),'base64');"
               "const m=holoMeshParse(b.buffer.slice(b.byteOffset,b.byteOffset+b.length));process.stdout.write(JSON.stringify(m&&{nv:m.nv,nt:m.nt,o:m.o,W:m.W,H:m.H,L:m.L,"
               "pos:[...m.pos.slice(0,6)],idx:[...m.idx.slice(0,6)],u32:m.idx instanceof Uint32Array,last:m.idx[m.idx.length-1]}))")
        r = subprocess.run([NODE, "-e", src], input=base64.b64encode(raw).decode(), capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_twelve_bit_steps(self):
        qv = [0, 0, 0, 4095, 0, 0, 0, 4095, 0, 0, 0, 4095]
        m = self.parse(sc_slate_meshes.pack_mesh(qv, [0, 1, 2, 0, 2, 3], [0.01, 0.002, 0.02, -20.5, -4.1, -41.0]))
        self.assertEqual((m["nv"], m["nt"], m["u32"]), (4, 2, False))
        self.assertEqual(m["pos"], qv[:6])
        self.assertEqual(m["idx"], [0, 1, 2, 0, 2, 3])
        for k, v in (("W", 40.95), ("H", 8.19), ("L", 81.9)):
            self.assertAlmostEqual(m[k], v, places=2)

    def test_fifteen_bit_steps_keep_their_size_and_zero_point(self):
        # the models with moving parts: the header scale covers 32767, their middle is not the ship's zero point
        m = self.parse(sc_slate_meshes.pack_mesh([0, 0, 0, 32767, 0, 0, 0, 32767, 0, 0, 0, 32767], [0, 1, 2, 0, 2, 3], [0.001, 0.0002, 0.002, -10.0, -4.0, -40.0]))
        self.assertAlmostEqual(m["W"], 32.767, places=2)
        self.assertAlmostEqual(m["L"], 65.53, places=1)
        self.assertEqual([round(x, 3) for x in m["o"]], [-10.0, -4.0, -40.0])

    def test_many_points(self):
        nv = 70000
        m = self.parse(sc_slate_meshes.pack_mesh([i % 4096 for i in range(nv * 3)], [0, 1, nv - 1], [1, 1, 1, 0, 0, 0]))
        self.assertTrue(m["u32"])
        self.assertEqual(m["last"], nv - 1)

    def test_junk(self):
        self.assertIsNone(self.parse(bytes(40)))


class RetryTests(unittest.TestCase):
    def test_retry_time_is_there_before_its_first_use(self):
        js = sc_slate_k2.K2_FIG_JS
        self.assertLess(js.index("const MESH_RETRY="), js.index("MESH_RETRY)"))

    def test_deck_rules_untouched(self):
        for k in ("function guardTap(", "function sdBar(", "AP_STEPS=[3000,2000,1000]", "COVER_MS=4000"):
            self.assertIn(k, sc_slate.SLATE_JS, k)


if __name__ == "__main__":
    unittest.main()
