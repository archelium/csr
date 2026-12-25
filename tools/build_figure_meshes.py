"""Armored person meshes for Kestrel's on-foot hologram, light, medium and heavy.

  py -3 tools/build_figure_meshes.py [--human D:/SC-Extract/human/Data] [--converter cgf-converter.exe] [--work DIR]

Converts the game's male body and one armor set per weight (.skin, LOD 2) to glTF with cgf-converter,
fixes the converter's offset (it adds each mesh's bounding-box centre twice), turns the arms down from the
game's pose with the skin weights, marks every vertex with its body part from its strongest bone and clusters
the mesh to a few thousand triangles. Writes sc_figure_meshes.bin in the sc_ship_meshes.bin format
(sc_slate_meshes), classes figure_l / figure_m / figure_h. The body part sits in the top 4 bits of each
vertex's x value: 0 torso, 1 head, 2 left arm, 3 right arm, 4 left leg, 5 right leg.
For the arms that hold something (sc_slate_hand) the top 4 bits of y are the arm bone (BONES, 0 none) and the
top 4 bits of z the weight on that bone's parent, 0 to 15.
Needs an extract of Objects/Characters/Human/male_v7. Developer tool, not part of the app."""
import argparse
import base64
import ctypes
import glob
import gzip
import json
import math
import os
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import sc_slate_meshes  # noqa: E402

SETS = {
    "figure_l": ["m_cds_combat_light_core_03", "m_cds_combat_light_arms_03", "m_cds_combat_medium_legs_03",  # light legs end at the ankle
                
                 "m_cds_combat_light_helmet_03"],
    "figure_m": ["m_cds_combat_medium_core_03", "m_cds_combat_medium_arms_03", "m_cds_combat_medium_legs_03",
                 "m_cds_combat_medium_helmet_03"],
    "figure_h": ["m_cds_heavy_armor_01_core", "m_cds_heavy_armor_01_arms", "m_cds_heavy_armor_01_legs",
                 "m_basl_combat_heavy_helmet_01"],
}
BODY = "m_body"
HEAD = "Objects/Characters/Human/heads/male/pu/protos_human_male_face_t1_pu/protos_human_male_face_t1_pu_head_lod1.skin"
BARE = {"figure_body": [BODY, HEAD], "figure_head": [HEAD]}  # under real armor pieces; the undersuit replaces the body
PARTS = {"torso": 0, "head": 1, "larm": 2, "rarm": 3, "lleg": 4, "rleg": 5}
CELL = 0.009          # cluster size in metres
HAND_CELL = 0.0065    # the same for hands and fingers
SKELETON = "Objects/Characters/Human/male_v7/export/bhm_skeleton_v7.chr"
# arm bones: 0 none, 1 clavicle, 2 upper arm, 3 forearm, 4 hand, index 5-7, middle 8-10, ring and little 11-13, thumb 14-15
BONES = {"Shoulder": 1, "Arm": 2, "ForeArm": 3, "Hand": 4, "HandIndex1": 5, "HandIndex2": 6, "HandIndex3": 7,
         "HandMiddle1": 8, "HandMiddle2": 9, "HandMiddle3": 10, "HandRing1": 11, "HandRing2": 12, "HandRing3": 13,
         "HandPinky1": 11, "HandPinky2": 12, "HandPinky3": 13, "HandThumb1": 14, "HandThumb2": 15, "HandThumb3": 15}
BONE_PARENT = [0, 0, 1, 2, 3, 4, 5, 6, 4, 8, 9, 4, 11, 12, 4, 14]
ARM_DOWN = 38.0       # degrees the arms turn down. The game's pose already hangs them about 31, 69 in all
LEG_OUT = 4.0         # degrees each leg turns out, feet apart
FORE = ("ForeArm", "Hand", "Finger", "Thumb", "Index", "Middle", "Ring", "Pinky", "Wrist")


def idle():
    if os.name == "nt":
        k = ctypes.windll.kernel32
        from ctypes import wintypes
        k.GetCurrentProcess.restype = wintypes.HANDLE
        k.SetPriorityClass.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        k.SetPriorityClass(k.GetCurrentProcess(), 0x40)


def part_of(name):
    n = name or ""
    side = "l" if n.startswith("Left") else "r" if n.startswith("Right") else ""
    if any(w in n for w in ("Neck", "Head", "Helmet", "Jaw", "Eye", "Lip", "Brow", "Cheek", "Nose", "Tongue")):
        return "head"
    if side and any(w in n for w in ("ForeArm", "Hand", "Finger", "Thumb", "Index", "Middle", "Ring", "Pinky",
                                     "Elbow", "Wrist")) or (side and n[len("Left" if side == "l" else "Right"):].startswith("Arm")):
        return side + "arm"
    if side and any(w in n for w in ("UpLeg", "Leg", "Foot", "Toe", "Thigh", "Achill", "Ankle", "Knee", "Calf", "Glut")):
        return side + "leg"
    return "torso"


def find(root, base):
    hits = glob.glob(os.path.join(root, "**", base + "_lod1.skin"), recursive=True) or \
        glob.glob(os.path.join(root, "**", base + ".skin"), recursive=True)
    return hits[0] if hits else None


def convert(conv, src, human, work):
    out = os.path.join(work, os.path.splitext(os.path.basename(src))[0] + ".gltf")
    if not os.path.isfile(out):
        subprocess.run([conv, src, "-objectdir", human, "-gltf", "-notex", "-outdir", work],
                       capture_output=True, timeout=600, creationflags=0x40 if os.name == "nt" else 0)
    return out if os.path.isfile(out) else None


def accessor(g, blob, i):
    a, v = g["accessors"][i], None
    bv = g["bufferViews"][a["bufferView"]]
    comp = {5126: "f", 5125: "I", 5123: "H", 5121: "B"}[a["componentType"]]
    n = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}[a["type"]]
    size = struct.calcsize(comp)
    stride = bv.get("byteStride") or size * n
    start = bv.get("byteOffset", 0) + a.get("byteOffset", 0)
    v = []
    for k in range(a["count"]):
        o = start + k * stride
        v.append(struct.unpack_from("<%d%s" % (n, comp), blob, o))
    return v


def load(path):
    g = json.load(open(path, encoding="utf-8"))
    uri = g["buffers"][0]["uri"]
    blob = base64.b64decode(uri.split(",", 1)[1]) if uri.startswith("data:") else \
        open(os.path.join(os.path.dirname(path), uri), "rb").read()
    skin = g["skins"][0] if g.get("skins") else None
    names = [g["nodes"][j].get("name") for j in skin["joints"]] if skin else []
    ibm = accessor(g, blob, skin["inverseBindMatrices"]) if skin and "inverseBindMatrices" in skin else []
    joint_pos = {}
    for nm, m in zip(names, ibm):
        # column-major 4x4 inverse bind: world position = -R^T * t
        r = [[m[0], m[4], m[8]], [m[1], m[5], m[9]], [m[2], m[6], m[10]]]
        t = [m[12], m[13], m[14]]
        joint_pos[nm] = [-(r[0][i] * t[0] + r[1][i] * t[1] + r[2][i] * t[2]) for i in range(3)]
    pos, parts, armw, tris = [], [], [], []
    for mesh in g["meshes"]:
        for p in mesh["primitives"]:
            at = p["attributes"]
            pv = accessor(g, blob, at["POSITION"])
            jv = accessor(g, blob, at["JOINTS_0"]) if "JOINTS_0" in at else None
            wv = accessor(g, blob, at["WEIGHTS_0"]) if "WEIGHTS_0" in at else None
            idx = [i[0] for i in accessor(g, blob, p["indices"])]
            base = len(pos)
            for k, v in enumerate(pv):
                pos.append(list(v))
                if jv:
                    ws = list(zip(jv[k], wv[k]))
                    best = max(ws, key=lambda x: x[1])[0]
                    pt = part_of(names[best] if best < len(names) else "")
                    aw = {"larm": 0.0, "rarm": 0.0, "lfore": 0.0, "rfore": 0.0}
                    for j, w in ws:
                        nm = names[j] if j < len(names) else ""
                        q = part_of(nm)
                        if q in aw:
                            aw[q] += w
                            if any(x in nm for x in FORE):
                                aw[q[0] + "fore"] += w
                    parts.append(pt)
                    armw.append(aw)
                else:
                    parts.append("torso")
                    armw.append({"larm": 0.0, "rarm": 0.0, "lfore": 0.0, "rfore": 0.0})
            tris += [base + i for i in idx]
    # the converter adds the bounding-box centre twice: take half of it off
    lo = [min(v[i] for v in pos) for i in range(3)]
    hi = [max(v[i] for v in pos) for i in range(3)]
    c = [(lo[i] + hi[i]) / 2 for i in range(3)]
    for v in pos:
        for i in range(3):
            v[i] -= c[i] / 2
    return pos, parts, armw, tris, joint_pos


def arms_down(pos, armw, joint_pos):
    """turn each arm about its shoulder joint, then the forearm about the elbow so it hangs, blended by skin weight"""
    for side, joint, fore, hand in (("larm", "LeftArm", "LeftForeArm", "LeftHand"), ("rarm", "RightArm", "RightForeArm", "RightHand")):
        p = joint_pos.get(joint)
        if not p:
            continue
        e0, h0 = joint_pos.get(fore), joint_pos.get(hand)
        # arm points away from the body along x: turn it down about z
        out = 1.0 if p[0] > 0 else -1.0
        a = math.radians(ARM_DOWN) * -out
        ca, sa = math.cos(a), math.sin(a)
        for v, aw in zip(pos, armw):
            w = aw[side]
            if w <= 0:
                continue
            dx, dy = v[0] - p[0], v[1] - p[1]
            rx, ry = p[0] + dx * ca - dy * sa, p[1] + dx * sa + dy * ca
            v[0] += w * (rx - v[0])
            v[1] += w * (ry - v[1])
        if not e0 or not h0:
            continue
        rot = lambda q: [p[0] + (q[0] - p[0]) * ca - (q[1] - p[1]) * sa, p[1] + (q[0] - p[0]) * sa + (q[1] - p[1]) * ca, q[2]]
        e, h = rot(e0), rot(h0)
        dy, dz = h[1] - e[1], h[2] - e[2]
        th = (math.pi - math.atan2(dz, dy))
        th = (th + math.pi) % (2 * math.pi) - math.pi
        th *= 0.8           # elbows a little bent, hands in front of the thighs
        ct, st = math.cos(th), math.sin(th)
        for v, aw in zip(pos, armw):
            w = aw[side[0] + "fore"]
            if w <= 0:
                continue
            yy, zz = v[1] - e[1], v[2] - e[2]
            v[1] += w * (e[1] + yy * ct - zz * st - v[1])
            v[2] += w * (e[2] + yy * st + zz * ct - v[2])


def legs_apart(pos, parts, joint_pos):
    """turn each leg out about its hip so the feet stand apart"""
    for side, joint, sgn in (("lleg", "LeftUpLeg", 1), ("rleg", "RightUpLeg", -1)):
        p = joint_pos.get(joint)
        if not p:
            continue
        out = 1.0 if p[0] > 0 else -1.0
        a = math.radians(LEG_OUT) * out
        ca, sa = math.cos(a), math.sin(a)
        for v, pt in zip(pos, parts):
            if pt != side:
                continue
            dx, dy = v[0] - p[0], v[1] - p[1]
            v[0], v[1] = p[0] + dx * ca - dy * sa, p[1] + dx * sa + dy * ca


def chr_bones(path):
    """{bone: (parent, position, [X, Y, Z axes])} of an #ivo .chr, turned into the converter's axes (x, z, -y)"""
    with open(path, "rb") as fh:
        b = fh.read()
    n, off = struct.unpack_from("<II", b, 8)
    chunks = [struct.unpack_from("<IIQ", b, off + i * 16) for i in range(n)]
    o = next(c[2] for c in chunks if c[0] == 0xC2011111)
    end = min([c[2] for c in chunks if c[2] > o] + [len(b)])
    count = struct.unpack_from("<I", b, o)[0]
    names = [x.decode("latin1") for x in b[o + 4 + count * 68:end].split(b"\0")][:count]
    turn = lambda v: [v[0], v[2], -v[1]]
    out = {}
    for i in range(count):
        q = o + 4 + i * 68
        par = struct.unpack_from("<I", b, q + 8)[0]
        x, y, z, w = struct.unpack_from("<4f", b, q + 40)
        r = [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
             [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
             [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]
        out[names[i]] = (names[par] if par < count else None, turn(struct.unpack_from("<3f", b, q + 56)),
                         [turn([r[k][c] for k in range(3)]) for c in range(3)])
    return out


def bone_code(name, skel):
    """The arm bone a joint belongs to: its own, or the nearest one above it. 0 for the rest of the body."""
    for _ in range(40):
        if not name:
            return 0
        for side in ("Left", "Right"):
            if name.startswith(side) and name[len(side):] in BONES:
                return BONES[name[len(side):]]
        name = skel[name][0] if name in skel else None
    return 0


def bone_pair(w):
    """16 bone weights to (bone, weight on its parent 0..1): the bone and parent that hold the most together"""
    if w[0] > .999:
        return 0, 0.0
    best = (0.0, 0, 0.0)
    for c in range(1, 16):
        s = w[c] + w[BONE_PARENT[c]]
        if w[c] > 0 and s > best[0] + 1e-6:
            best = (s, c, w[BONE_PARENT[c]] / s)
    return best[1], best[2]


def arm_weights(path, skel):
    """(bone, weight on its parent) per vertex, in load()'s order"""
    with open(path, encoding="utf-8") as fh:
        g = json.load(fh)
    with open(os.path.join(os.path.dirname(path), g["buffers"][0]["uri"]), "rb") as fh:
        blob = fh.read()
    codes = [bone_code(g["nodes"][j].get("name"), skel) for j in g["skins"][0]["joints"]] if g.get("skins") else []
    out = []
    for mesh in g["meshes"]:
        for p in mesh["primitives"]:
            at = p["attributes"]
            if "JOINTS_0" not in at:
                out += [(0, 0.0)] * g["accessors"][at["POSITION"]]["count"]
                continue
            for js, ws in zip(accessor(g, blob, at["JOINTS_0"]), accessor(g, blob, at["WEIGHTS_0"])):
                w = [0.0] * 16
                for j, x in zip(js, ws):
                    w[codes[j] if j < len(codes) else 0] += x
                out.append(bone_pair(w))
    return out


def cluster(pos, parts, tris, cell, arms=None):
    """vertex clustering per body part and arm bone, degenerate triangles dropped.
    With arms, (bone, parent weight) per vertex, a fourth list comes back: the same for the new vertices."""
    key, rep, newpos, newpart = {}, [], [], []
    for n, (v, pt) in enumerate(zip(pos, parts)):
        b, w = arms[n] if arms else (0, 0.0)
        c = min(cell, HAND_CELL) if b >= 4 else cell
        k = (int(math.floor(v[0] / c)), int(math.floor(v[1] / c)), int(math.floor(v[2] / c)), pt, b)
        if k not in key:
            key[k] = len(newpos)
            newpos.append([0.0, 0.0, 0.0, 0, 0.0, b])
            newpart.append(pt)
        i = key[k]
        q = newpos[i]
        q[0] += v[0]; q[1] += v[1]; q[2] += v[2]; q[3] += 1; q[4] += w
        rep.append(i)
    for q in newpos:
        for i in (0, 1, 2, 4):
            q[i] /= q[3]
    out, seen = [], set()
    for t in range(0, len(tris), 3):
        a, b, c = rep[tris[t]], rep[tris[t + 1]], rep[tris[t + 2]]
        if a == b or b == c or a == c:
            continue
        s = tuple(sorted((a, b, c)))
        if s in seen:
            continue
        seen.add(s)
        out += [a, b, c]
    r = ([q[:3] for q in newpos], newpart, out)
    return r + ([(q[5], q[4]) for q in newpos],) if arms else r


def pack(pos, parts, tris, arms=None):
    lo = [min(v[i] for v in pos) for i in range(3)]
    hi = [max(v[i] for v in pos) for i in range(3)]
    sc = [max(1e-6, (hi[i] - lo[i]) / 4095.0) for i in range(3)]
    qv = []
    for n, (v, pt) in enumerate(zip(pos, parts)):
        x, y, z = (int(round((v[i] - lo[i]) / sc[i])) for i in range(3))
        b, w = arms[n] if arms else (0, 0.0)
        qv += [x | (PARTS[pt] << 12), y | (b << 12), z | (min(15, int(round(w * 15))) << 12)]
    # sc_slate_meshes metres = u16 * scale + offset; the page takes the part and bone bits off first
    return sc_slate_meshes.pack_mesh(qv, tris, sc + lo)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--human", default="D:/SC-Extract/human/Data")
    ap.add_argument("--converter", default=r"C:\Users\antho\Tools\sc-models\cgf-converter.exe")
    ap.add_argument("--work", default=os.path.join(os.environ.get("TEMP", "."), "csr_figure_gltf"))
    ap.add_argument("--cell", type=float, default=CELL)
    a = ap.parse_args()
    idle()
    os.makedirs(a.work, exist_ok=True)
    root = os.path.join(a.human, "Objects", "Characters", "Human", "male_v7")
    blobs, skel = {}, chr_bones(os.path.join(a.human, SKELETON))
    for cls, pieces in [(c, [BODY] + p) for c, p in SETS.items()] + list(BARE.items()):
        P, PT, T, W = [], [], [], []
        for base in pieces:
            src = os.path.join(a.human, base) if base == HEAD else find(root, base)
            gl = convert(a.converter, src, a.human, a.work) if src else None
            if not gl:
                print("missing", base)
                continue
            pos, parts, armw, tris, joints = load(gl)
            if base == HEAD:
                parts = ["head"] * len(pos)
            arms_down(pos, armw, joints)
            legs_apart(pos, parts, joints)
            off = len(P)
            P += pos; PT += parts; T += [off + i for i in tris]; W += arm_weights(gl, skel)
            print(cls, os.path.basename(gl), len(pos), "verts", len(tris) // 3, "tris")
        cp, cpt, ct, cw = cluster(P, PT, T, a.cell, W)
        raw = pack(cp, cpt, ct, cw)
        blobs[cls] = gzip.compress(raw, 9)
        if not sc_slate_meshes.roundtrip_ok(blobs[cls]):
            raise SystemExit("bad blob " + cls)
        print(cls, len(cp), "verts", len(ct) // 3, "tris", len(blobs[cls]), "bytes")
    sc_slate_meshes.write_bin(os.path.join(HERE, "sc_figure_meshes.bin"), blobs)
    print("sc_figure_meshes.bin", os.path.getsize(os.path.join(HERE, "sc_figure_meshes.bin")), "bytes")


if __name__ == "__main__":
    main()
