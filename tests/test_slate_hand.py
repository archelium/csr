"""Held items on Kestrel's figure: the arm bits in the meshes, the item picked from the loadout, the arm solver."""
import gzip
import json
import math
import os
import shutil
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "tools"))
import build_figure_meshes as F  # noqa: E402
import build_hand_meshes as H  # noqa: E402
import sc_slate_hand  # noqa: E402
import sc_slate_meshes as M  # noqa: E402

NODE = shutil.which("node")


def meta():
    return json.loads(gzip.decompress(M.mesh_gz("hand_meta")))


class BuildTests(unittest.TestCase):
    def test_bone_of_a_joint_is_the_nearest_arm_bone_above(self):
        skel = {"RightElbow_def": ("RightForeArm", 0, 0), "RightForeArm": ("RightArm", 0, 0), "Spine": (None, 0, 0)}
        self.assertEqual([F.bone_code(n, skel) for n in ("RightElbow_def", "LeftHand", "Spine", None)], [3, 4, 0, 0])

    def test_pair_keeps_bone_and_parent(self):
        w = [0.0] * 16
        w[3], w[2] = .75, .25
        self.assertEqual(F.bone_pair(w), (3, .25))
        self.assertEqual(F.bone_pair([1.0] + [0.0] * 15), (0, 0.0))

    def test_pack_puts_the_arm_in_the_spare_bits(self):
        m = M.unpack_mesh(F.pack([[0, 0, 0], [1, 2, 3]], ["torso", "rarm"], [0, 1, 1], [(0, 0.0), (4, .2)]))
        self.assertEqual(m["v"], [0, 0, 0, 4095 | 3 << 12, 4095 | 4 << 12, 4095 | 3 << 12])

    def test_poses(self):
        left = [[1, 0, 0, 0], [0, 1, 0, 0], [0, 0, 1, -.15]]
        w = "objects/fps_weapons/weapons_v7/"
        got = [H.pose_of(w + "behr/rifle/a.cdf", left, .5), H.pose_of(w + "behr/pistol/a.cdf", left, .2),
               H.pose_of(w + "none/launcher/a.cdf", left, .5), H.pose_of(w + "rrs/knife/a.cgf", None, .2)]
        self.assertEqual(got, ["long", "pistol", "launcher", "one"])


class PackTests(unittest.TestCase):
    def test_every_item_has_its_model_and_pose(self):
        m = meta()
        self.assertGreater(len(m["items"]), 400)
        for c, (model, pose) in m["items"].items():
            self.assertIn("%s:{yaw" % pose, sc_slate_hand.HAND_JS, c)
            self.assertIsNotNone(M.mesh_gz("hand_" + model), c)
            if pose != "one":
                self.assertIn(model, m["guns"], c)
        for model in m["heads"].values():
            self.assertIsNotNone(M.mesh_gz("hand_" + model))
        for c in ("grin_multitool_01_black01", "crlf_medgun_01", "behr_rifle_ballistic_01", "ksar_pistol_energy_01"):
            self.assertIn(c, m["items"])

    def test_arm_pieces_carry_bones(self):
        for c in ("cds_armor_light_arms_01_03_01", "hdtc_undersuit_01_01_02", "figure_body", "figure_m"):
            m = M.unpack_mesh(gzip.decompress(M.mesh_gz(c)))
            bones = {y >> 12 for y in m["v"][1::3]}
            self.assertTrue({2, 3} <= bones, (c, bones))

    def test_every_model_can_be_downloaded(self):
        """The mesh files aren't in the exe. Its list must know every piece they hold."""
        import json
        with open(os.path.join(ROOT, "csr.spec"), encoding="utf-8") as fh:
            spec = fh.read()
        with open(os.path.join(ROOT, "sc_assets.json"), encoding="utf-8") as fh:
            known = json.load(fh)["items"]["mesh"]
        self.assertIn("sc_assets.json", spec)
        self.assertIn(M.FIGURE_FILE, spec)
        for name in (M.FILE, M.ARMOR_FILE, M.HAND_FILE, M.COMPONENT_FILE):
            self.assertNotIn(name, spec)
            self.assertEqual(set(M.read_index(os.path.join(ROOT, name))[0]) - set(known), set(), name)


@unittest.skipUnless(NODE, "node not installed")
class PageTests(unittest.TestCase):
    def js(self, code):
        src = sc_slate_hand.HAND_JS + "HAND.R=JSON.parse(require('fs').readFileSync(0,'utf8'));process.stdout.write(JSON.stringify((()=>{%s})()))" % code
        r = subprocess.run([NODE, "-e", src], input=json.dumps(meta()), capture_output=True, text=True, encoding="utf-8", timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        return json.loads(r.stdout)

    def pick(self, hand, last=None, **lo):
        lo["weapon_attach_hand_right"] = hand
        r = self.js("const r=handPick(%s,HAND.R,%s);return r&&[r.p,r.h]" % (json.dumps(lo), json.dumps(last)))
        return r

    def test_pick(self):
        self.assertEqual(self.pick("behr_rifle_ballistic_01")[0], "long")
        self.assertEqual(self.pick("GRIN_MultiTool_01_brandnew77"), ["tool", None])       # an unknown colour
        self.assertIsNotNone(self.pick("grin_multitool_01", module_attach="grin_multitool_01_tractorbeam")[1])
        for c in ("Drink_bottle_cruz_01_a", "ksar_gren_frag_01", "GPI_Carryables_1H_Lockbox", "cds_armor_medium_helmet_01", "Default", None):
            self.assertIsNone(self.pick(c), c)

    def test_a_magazine_keeps_the_gun(self):
        self.assertEqual(self.pick("behr_rifle_ballistic_01_mag", {"p": "long", "h": None}), ["long", None])
        self.assertIsNone(self.pick("behr_rifle_ballistic_01_mag"))

    def test_split_takes_the_bits_off(self):
        r = self.js("const p=new Uint16Array([5,7|3<<12,9|4<<12]),b=handSplit(p,1);return [[...p],[...b],handSplit(new Uint16Array([1,2,3]),1)]")
        self.assertEqual(r, [[5, 7, 9], [3 | 4 << 4], None])

    def test_hands_reach_every_grip(self):
        """both wrists land where the item wants them, no arm is stretched, the start is the hanging arm"""
        r = self.js("""const out=[],D=(a,b)=>hl(hs(a,b)),J=HAND.R.rest;for(const [m,p] of new Map(Object.values(HAND.R.items).map(x=>[x[0],x]))){
          const pose=p[1],P=handFitted(m,pose),g=HAND.R.guns[m],T=handPose(P,g,HAND.R.len[m]),T0=handPose(P,g,HAND.R.len[m],0);let left=0;
          if(g&&P.L)left=D(T.L[4].n,ha(P.g,hv(T.W,[g[0][3],g[1][3],g[2][3]-(P.slide||0)])));
          const arm=s=>Math.abs(D(T[s][2].n,T[s][3].n)-D(J[s+'Arm'].p,J[s+'ForeArm'].p))+Math.abs(D(T[s][3].n,T[s][4].n)-D(J[s+'ForeArm'].p,J[s+'Hand'].p));
          out.push([m,pose,left,arm('R')+(T.L?arm('L'):0),D(T0.R[4].n,J.RHand.p)+D(T0.R[3].n,J.RForeArm.p)])}return out""")
        self.assertGreater(len(r), 60)
        for m, pose, left, arm, start in r:
            self.assertLess(arm, .002, m)
            self.assertLess(start, .002, m)
            self.assertLess(left, .03, (m, pose))

    def test_long_guns_point_down_more(self):
        a, b = self.js("return [.7,1.2].map(l=>{const T=handPose(HPOSE.long,null,l),f=hv(T.W,[0,0,-1]);return Math.hypot(f[0],f[2])*l})")
        self.assertLess(b, .51)
        self.assertLess(a, .51)
        self.assertTrue(math.isfinite(b))


if __name__ == "__main__":
    unittest.main()
