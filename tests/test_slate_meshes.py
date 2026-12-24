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

    def test_armor_file_after_ship_file(self):
        a = gzip.compress(M.pack_mesh([0, 0, 0, 1, 1, 1, 2, 2, 2], [0, 1, 2], [1] * 6))
        b = gzip.compress(M.pack_mesh([0, 0, 0, 3, 3, 3, 4, 4, 4], [0, 1, 2], [1] * 6))
        with tempfile.TemporaryDirectory() as td:
            M.write_bin(os.path.join(td, M.FILE), {"RSI_Galaxy": a})
            M.write_bin(os.path.join(td, M.ARMOR_FILE), {"cds_heavy_armor_01_core": b})
            old = M._path
            M._path = lambda name=M.FILE: os.path.join(td, name)
            try:
                self.assertEqual(M.mesh_gz("RSI_Galaxy"), a)
                self.assertEqual(M.mesh_gz("CDS_Heavy_Armor_01_Core"), b)
                self.assertEqual(M.mesh_gz("RSI_Galaxy"), a)   # both indexes stay cached
                self.assertIsNone(M.mesh_gz("nope"))
                self.assertIsNone(M.mesh_gz("figure_m"))
            finally:
                M._path = old
                M._INDEX.clear()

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


def tiny_gltf(td, name, nodes):
    """nodes: [(name, translation, children, has_mesh)] with one unit triangle mesh"""
    import json as _j
    import struct as _s
    data = _s.pack("<9f", 0, 0, 0, 1, 0, 0, 0, 1, 0) + _s.pack("<3H", 0, 1, 2) + b"\0\0"
    open(os.path.join(td, name + ".bin"), "wb").write(data)
    g = {"buffers": [{"uri": name + ".bin", "byteLength": len(data)}],
         "bufferViews": [{"buffer": 0, "byteOffset": 0, "byteLength": 36}, {"buffer": 0, "byteOffset": 36, "byteLength": 6}],
         "accessors": [{"bufferView": 0, "componentType": 5126, "count": 3, "type": "VEC3"},
                       {"bufferView": 1, "componentType": 5123, "count": 3, "type": "SCALAR"}],
         "meshes": [{"name": "hull", "primitives": [{"attributes": {"POSITION": 0}, "indices": 1}]}],
         "nodes": []}
    for nm, t, kids, mesh in nodes:
        n = {"name": nm, "translation": list(t), "children": kids}
        if mesh:
            n["mesh"] = 0
        g["nodes"].append(n)
    p = os.path.join(td, name + ".gltf")
    open(p, "w").write(_j.dumps(g))
    return p


class AssembleTests(unittest.TestCase):
    def test_affine_inverse(self):
        m = [[0, -2, 0, 5], [2, 0, 0, -1], [0, 0, 2, 3], [0, 0, 0, 1]]
        r = B.matmul(B.affine_inv(m), m)
        for i in range(4):
            for j in range(4):
                self.assertAlmostEqual(r[i][j], 1.0 if i == j else 0.0)

    def test_parts_land_on_helpers(self):
        with tempfile.TemporaryDirectory() as td:
            main = B.Gltf(tiny_gltf(td, "main", [("body", (0, 0, 0), [1, 2], True), ("hardpoint_rear", (0, 0, -4), [], False),
                                                ("AAsus_wheel_FL", (1, -1, 2), [], False)]))
            rear = B.Gltf(tiny_gltf(td, "rear", [("rear", (0, 0, 0), [], True)]))
            # the wheel model keeps its tire away from the origin: only the piece's own frame counts
            wheel = B.Gltf(tiny_gltf(td, "wheel", [("root", (0, 0, 0), [1], False), ("tire_fl", (7, 7, 7), [], True)]))
            parts = [[-1, "hardpoint_rear", "rear.cga", None], [-1, "AAsus_wheel_FL", "wheel.cga", "tire_fl"],
                     [-1, "no_such_helper", "rear.cga", None]]
            tris, ok, skip = B.assemble(main, parts, [rear, wheel, rear])
            self.assertEqual((ok, skip, len(tris)), (2, 1, 3))
            self.assertEqual(tris[1][0], (0, 0, -4))     # rear module at the helper
            self.assertEqual(tris[2][0], (1, -1, 2))     # tire piece at the wheel node, not at (7,7,7)
            # a rack whose helper the turret lacks lands on the main model's helper; a merged wheel goes whole
            parts = [[-1, "hardpoint_rear", "rear.cga", None], [0, "AAsus_wheel_FL", "rear.cga", None],
                     [-1, "AAsus_wheel_FL", "rear.cga", "tyre"]]
            tris, ok, skip = B.assemble(main, parts, [rear, rear, rear])
            self.assertEqual((ok, skip), (3, 0))
            self.assertEqual(tris[2][0], (1, -1, 2))
            self.assertEqual(tris[3][0], (1, -1, 2))

    def test_model_key(self):
        a = {"main": "x/GRIN_MXC.cga", "parts": [[-1, "hardpoint_rear", "x/GRIN_MFC_Rear.cga", None]]}
        b = {"main": "x/GRIN_MXC.cga", "parts": [[-1, "hardpoint_rear", "x/GRIN_MTC_Rear.cga", None]]}
        self.assertEqual(B.model_key("x/a.cga"), "x/a.cga")
        self.assertTrue(B.model_key(a).startswith("asm_GRIN_MXC.cga_"))
        self.assertNotEqual(B.model_key(a), B.model_key(b))   # MFC and MTC get their own mesh
        self.assertEqual(B.model_key(a), B.model_key(json_roundtrip(a)))


def json_roundtrip(o):
    import json as _j
    return _j.loads(_j.dumps(o))


if __name__ == "__main__":
    unittest.main()
