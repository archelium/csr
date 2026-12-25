"""Holo Bay: the DEFENSE hologram's data mapping (sc_slate.SLATE_HOLO_MODEL_JS) run in Node on LIVE 5.0 frames."""
import copy
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_slate  # noqa: E402
import sc_slate_ships  # noqa: E402

FIX = os.path.join(os.path.dirname(os.path.abspath(__file__)), "fixtures", "telemetry")
NODE = shutil.which("node")
HARNESS = """const fs=require('fs');const m=require('./model.js');const H=require('./holo.js');
const p=JSON.parse(fs.readFileSync(0,'utf8'));const out={};
if(p.payload){const M=m.slateModel(p.payload,p.ship);out.state=H.holoState(M,p.ship)}
if(p.tint!==undefined)out.tint=p.tint.map(H.holoTint);
if(p.mesh){const s=p.mesh;const mk=w=>s.outline?H.meshOutline(s.shape,s.dims):H.meshParts(s.dims,s.tpl,w);
 const a=mk(1),b=mk(0),ext=g=>{let x0=1e9,x1=-1e9,z0=1e9,z1=-1e9;g.v.forEach(v=>{x0=Math.min(x0,v[0]);x1=Math.max(x1,v[0]);z0=Math.min(z0,v[2]);z1=Math.max(z1,v[2])});return[x1-x0,z1-z0]};
 out.mesh={faces:a.f.length,verts:a.v.length,ext:ext(a),extFolded:ext(b),bad:a.f.some(t=>t.some(i=>i<0||i>=a.v.length))}}
if(p.blob){const b=Buffer.from(p.blob,'base64'),ab=b.buffer.slice(b.byteOffset,b.byteOffset+b.length),m=H.holoMeshParse(ab);
 out.parsed=m&&{nv:m.nv,nt:m.nt,q:m.q,L:m.L,W:m.W,H:m.H,pos:Array.from(m.pos.slice(0,6)),idx:Array.from(m.idx.slice(0,6)),u32:m.idx instanceof Uint32Array,last:m.idx[m.idx.length-1]}}
if(p.junk)out.junk=H.holoMeshParse(new ArrayBuffer(40));
process.stdout.write(JSON.stringify(out));"""


def frames():
    with open(os.path.join(FIX, "live50_frames.json"), encoding="utf-8") as fh:
        return json.load(fh)


def payload(snap):
    return {"state": "live", "reason": "", "snapshot": snap, "events": [], "log": None, "names": {}}


@unittest.skipUnless(NODE, "node not installed")
class HoloTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._td = tempfile.TemporaryDirectory()
        for name, src in (("model.js", sc_slate.SLATE_MODEL_JS), ("holo.js", sc_slate.SLATE_HOLO_MODEL_JS),
                          ("run.js", HARNESS)):
            with open(os.path.join(cls._td.name, name), "w", encoding="utf-8") as fh:
                fh.write(src)
        cls.F = frames()

    @classmethod
    def tearDownClass(cls):
        cls._td.cleanup()

    def run_js(self, **inp):
        r = subprocess.run([NODE, "run.js"], cwd=self._td.name, capture_output=True, text=True,
                           input=json.dumps(inp), timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def state(self, snap):
        cls = (((snap.get("vehicle") or {}).get("state") or {}).get("class_name"))
        return self.run_js(payload=payload(snap), ship=sc_slate_ships.ship_payload(cls) if cls else None)["state"]

    def veh(self, name):
        s = copy.deepcopy(self.F[name])
        return s, s["vehicle"]["state"]

    def test_heading_flying_seat(self):
        st = self.state(self.F["galaxy_qt"])
        self.assertAlmostEqual(st["hdg"], 218.752, places=2)

    def test_heading_missing_in_turret(self):
        self.assertIsNone(self.state(self.F["corsair_turret"])["hdg"])

    def test_heading_wraps(self):
        s, v = self.veh("corsair_decoupled")
        v["flight"]["instruments"]["heading"] = 360.0
        self.assertEqual(self.state(s)["hdg"], 0)

    def test_shield_sides_front_back_left_right(self):
        s, v = self.veh("corsair_decoupled")
        v["shields"]["faces"] = [0.9, 0.5, 0.25, 0.75]   # proto order: Front, Back, Left, Right
        st = self.state(s)
        self.assertFalse(st["bubble"])
        self.assertEqual(st["faces"], {"F": 90, "B": 50, "L": 25, "R": 75})

    def test_vehicle_without_shields_draws_no_shell(self):
        s, v = self.veh("corsair_decoupled")
        v["class_name"], v["type"] = "MISC_Raptor", "GROUND"    # ship data: faces "None"
        v.pop("shields", None)
        self.assertTrue(self.state(s)["noShield"])
        self.assertFalse(self.state(self.F["corsair_decoupled"])["noShield"])

    def test_bubble_ship_all_sides_equal(self):
        s, v = self.veh("ghost_space")
        v["shields"]["faces"] = [0.4]
        v["shields"]["level"] = 0.4
        st = self.state(s)
        self.assertTrue(st["bubble"])
        self.assertEqual(set(st["faces"].values()), {40})

    def test_nav_shields_off(self):
        st = self.state(self.F["galaxy_qt"])   # NAV, all faces 0
        self.assertTrue(st["navOff"])
        s, v = self.veh("corsair_decoupled")
        v["shields"]["faces"] = [0, 0, 0, 0]  # SCM at 0 is damage, not NAV
        self.assertFalse(self.state(s)["navOff"])

    def test_hull_tint(self):
        t = self.run_js(tint=[100, 75, 74, 25, 24, 0, None])["tint"]
        cyan, amber, red, grey = [91, 209, 230], [255, 179, 71], [255, 84, 104], [120, 170, 185]
        self.assertEqual(t, [cyan, cyan, amber, amber, red, red, grey])
        s, v = self.veh("corsair_decoupled")
        v["health"] = 0.5
        st = self.state(s)
        self.assertEqual(st["hull"], 50)
        self.assertEqual(st["tint"], amber)

    def test_gear_states(self):
        for raw, target, moving in (("DEPLOYED", 1, False), ("DEPLOYING", 1, True), ("RETRACTING", 0, True),
                                    ("RETRACTED", 0, False)):
            s, v = self.veh("corsair_decoupled")
            v["flight"]["state"]["gear"] = raw
            st = self.state(s)
            self.assertEqual((st["gear"]["target"], st["gear"]["moving"]), (target, moving), raw)

    def test_vtol_and_wings_states(self):
        s, v = self.veh("corsair_decoupled")
        v["flight"]["state"]["vtol"] = "DEPLOYING"
        v["flight"]["state"]["transformation"] = "RETRACTING"
        st = self.state(s)
        self.assertEqual(st["vtol"], {"target": 1, "moving": True})
        self.assertEqual(st["wings"], {"target": 0, "moving": True})

    def test_unsent_states_read_none(self):
        st = self.state(self.F["galaxy_qt"])        # Galaxy sends no VTOL and no wings state
        self.assertIsNone(st["vtol"])
        self.assertIsNone(st["wings"])
        self.assertEqual(st["gear"], {"target": 0, "moving": False})

    def test_quantum(self):
        st = self.state(self.F["galaxy_qt"])
        self.assertEqual(st["qt"]["state"], "traveling")
        s, v = self.veh("galaxy_qt")
        v["quantum_travel"].update(state="ALIGNING", spool_ratio=0.4)
        st = self.state(s)
        self.assertEqual(st["qt"]["state"], "aligning")
        self.assertAlmostEqual(st["qt"]["spool"], 0.4)

    def test_missile_lock(self):
        s, v = self.veh("corsair_decoupled")
        v["annunciators"]["misl"] = "MAJOR_FLASHING"
        self.assertTrue(self.state(s)["misl"])

    def test_on_foot_no_ship(self):
        st = self.state(self.F["eva"])
        self.assertFalse(st["ship"])

    def test_outline_mesh(self):
        p = sc_slate_ships.ship_payload("DRAK_Corsair")
        m = self.run_js(mesh={"outline": True, "shape": p["shape"], "dims": p["dims"]})["mesh"]
        self.assertGreater(m["faces"], 100)
        self.assertFalse(m["bad"])
        self.assertAlmostEqual(m["ext"][0], p["shape"][1], delta=p["shape"][1] * 0.1)  # width
        self.assertAlmostEqual(m["ext"][1], p["shape"][0], delta=p["shape"][0] * 0.1)  # length

    def test_mesh_blob_parse(self):
        import base64
        import sc_slate_meshes
        qv = [0, 0, 0, 4095, 0, 0, 0, 4095, 0, 0, 0, 4095]
        raw = sc_slate_meshes.pack_mesh(qv, [0, 1, 2, 0, 2, 3], [0.01, 0.002, 0.02, -20.5, -4.1, -41.0])
        got = self.run_js(blob=base64.b64encode(raw).decode(), junk=True)
        m = got["parsed"]
        self.assertEqual((m["nv"], m["nt"], m["u32"]), (4, 2, False))
        self.assertEqual(m["pos"], qv[:6])
        self.assertEqual(m["idx"], [0, 1, 2, 0, 2, 3])
        self.assertAlmostEqual(m["W"], 40.95, places=2)
        self.assertAlmostEqual(m["H"], 8.19, places=2)
        self.assertAlmostEqual(m["L"], 81.9, places=2)
        self.assertIsNone(got["junk"])

    def test_mesh_blob_parse_u32(self):
        import base64
        import sc_slate_meshes
        nv = 70000
        raw = sc_slate_meshes.pack_mesh([i % 4096 for i in range(nv * 3)], [0, 1, nv - 1], [1, 1, 1, 0, 0, 0])
        m = self.run_js(blob=base64.b64encode(raw).decode())["parsed"]
        self.assertTrue(m["u32"])
        self.assertEqual(m["last"], nv - 1)

    def test_parts_mesh_folds_wings(self):
        m = self.run_js(mesh={"outline": False, "dims": [22, 20, 5], "tpl": "fighter"})["mesh"]
        self.assertGreater(m["faces"], 100)
        self.assertFalse(m["bad"])
        self.assertLess(m["extFolded"][0], m["ext"][0] * 0.8)
        big = self.run_js(mesh={"outline": False, "dims": [84, 30, 14], "tpl": "capital"})["mesh"]
        self.assertGreater(big["faces"], 100)


class HoloPageTests(unittest.TestCase):
    def test_parts_in_page(self):
        html = sc_slate.slate_html()
        for k in ('id="defsvg"', "holoCv", "holoHdg", "hmini", "prefers-reduced-motion", "holoState(",
                  "webglcontextlost", "webglcontextrestored", "/api/telemetry/mesh", "OES_standard_derivatives"):
            self.assertIn(k, html, k)
        self.assertLess(len(html), 630_000)

    def test_beta5_deck_untouched(self):
        js = sc_slate.SLATE_JS
        for k in ("function guardTap(", "function sdBar(", "AP_STEPS=[3000,2000,1000]", "COVER_MS=4000"):
            self.assertIn(k, js, k)


class MeshRetryTests(unittest.TestCase):
    def test_retry_time_is_reachable_from_the_other_scripts(self):
        import sc_slate
        js = sc_slate.SLATE_HOLO_JS
        self.assertLess(js.index("const MESH_RETRY="), js.index("(function(){"))


if __name__ == "__main__":
    unittest.main()
