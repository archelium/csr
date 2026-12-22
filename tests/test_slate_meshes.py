"""Ship hull meshes: the packed file, the per-class lookup behind /api/telemetry/mesh, the build tool's geometry."""
import gzip
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import sc_slate_meshes as M  # noqa: E402
import build_ship_meshes as B  # noqa: E402

CUBE_V = [(x, y, z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
CUBE_F = [(0, 1, 3), (0, 3, 2), (4, 6, 7), (4, 7, 5), (0, 4, 5), (0, 5, 1), (2, 3, 7), (2, 7, 6), (0, 2, 6), (0, 6, 4),
          (1, 5, 7), (1, 7, 3)]


class PackTests(unittest.TestCase):
    def test_roundtrip_u16(self):
        qv = [1, 2, 3, 4095, 0, 7]
        m = M.unpack_mesh(M.pack_mesh(qv, [0, 1, 1], [0.5, 0.25, 1.0, -1.0, -2.0, 3.0]))
        self.assertEqual((m["nv"], m["nt"], m["v"], m["f"]), (2, 1, qv, [0, 1, 1]))
        self.assertEqual(m["q"], [0.5, 0.25, 1.0, -1.0, -2.0, 3.0])

    def test_roundtrip_u32(self):
        nv = 66000
        m = M.unpack_mesh(M.pack_mesh([0] * nv * 3, [0, 1, nv - 1], [1] * 6))
        self.assertEqual(m["f"], [0, 1, nv - 1])

    def test_file_lookup_and_sharing(self):
        a = gzip.compress(M.pack_mesh([0, 0, 0, 1, 1, 1, 2, 2, 2], [0, 1, 2], [1] * 6))
        b = gzip.compress(M.pack_mesh([0, 0, 0, 3, 3, 3, 4, 4, 4], [0, 1, 2], [1] * 6))
        with tempfile.TemporaryDirectory() as td:
            p = os.path.join(td, M.FILE)
            M.write_bin(p, {"ANVL_Hornet_F7C": a, "ANVL_Hornet_F7CS_Mk2": a, "RSI_Galaxy": b})
            idx, _ = M.read_index(p)
            self.assertEqual(idx["anvl_hornet_f7c"], idx["anvl_hornet_f7cs_mk2"])   # one blob for a shared model
            self.assertEqual(M.mesh_gz("anvl_hornet_f7cs_MK2", p), a)
            self.assertEqual(M.mesh_gz("RSI_Galaxy", p), b)
            self.assertIsNone(M.mesh_gz("NOPE", p))
            self.assertIsNone(M.mesh_gz(None, p))
            self.assertTrue(M.roundtrip_ok(M.mesh_gz("RSI_Galaxy", p)))
            self.assertEqual(os.path.getsize(p) - M.read_index(p)[1], len(a) + len(b))

    def test_missing_file(self):
        self.assertIsNone(M.mesh_gz("RSI_Galaxy", os.path.join(tempfile.gettempdir(), "no-such-meshes.bin")))


class GeometryTests(unittest.TestCase):
    def test_visible_keeps_and_faces_out_a_cube(self):
        f = B.visible(CUBE_V, CUBE_F, res=48)
        self.assertEqual(len(f), 12)
        for t in f:   # every face turned outward
            a, b, c = (CUBE_V[i] for i in t)
            u = [b[i] - a[i] for i in range(3)]; w = [c[i] - a[i] for i in range(3)]
            n = [u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]]
            ctr = [(a[i] + b[i] + c[i]) / 3 for i in range(3)]
            self.assertGreater(sum(n[i] * ctr[i] for i in range(3)), 0)

    def test_visible_drops_hidden_inner_cube(self):
        inner = [(x * .3, y * .3, z * .3) for x, y, z in CUBE_V]
        f = B.visible(CUBE_V + inner, CUBE_F + [tuple(i + 8 for i in t) for t in CUBE_F], res=48)
        self.assertTrue(all(max(t) < 8 for t in f))

    def test_qem_reaches_target(self):
        v, f = B.cluster([tuple(CUBE_V[i] for i in t) for t in CUBE_F], 8)
        v2, f2 = B.qem([list(p) for p in v], [list(t) for t in f], 8)
        self.assertLessEqual(len(f2), 8)
        self.assertTrue(all(max(t) < len(v2) for t in f2))

    def test_quantize_12_bit(self):
        qv, qf, q = B.quantize([[0, 0, 0], [2, 4, 8]], [(0, 1, 1)])
        self.assertEqual(qv, [0, 0, 0, 4095, 4095, 4095])
        self.assertAlmostEqual(q[2] * 4095, 8)


if __name__ == "__main__":
    unittest.main()
