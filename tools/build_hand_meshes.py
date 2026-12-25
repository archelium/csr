"""Models for what the on-foot figure holds: guns, handheld tools, knives and pens (sc_slate_hand).

  py -3 tools/build_hand_meshes.py [--part 0/4]   build the models into --work, run several parts at once
  py -3 tools/build_hand_meshes.py --write        write sc_hand_meshes.bin from them

Reads the item records (converted Game2.dcb), puts the parts of each model together with its default magazine and
clusters them. A model sits in grip space: its origin is where the game hangs it on the right hand (RightWeaponBone),
x to the right, y up, -z to the muzzle. Colour variants share a model.
sc_hand_meshes.bin (sc_slate_meshes format) has hand_<model> per model and hand_meta, gzipped JSON:
  rest   arm joints of the standing figure, {L|R + bone: {p: position, a: [X, Y, Z axes]}}
  guns   {model: left wrist in grip space, 3 rows of 4} for everything held with two hands
  len    {model: metres from the grip to the muzzle}
  items  {item class: [model, pose]}, heads {multi-tool head class: model}
  fit    {model: changes to its pose}, from tools/hand_fit.json (tools/hand_fit.js)
Needs an extract of Objects/fps_weapons (unp4k filter "fps_weapons/") and the human extract. Developer tool."""
import argparse
import glob
import gzip
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "tools"))
import build_armor_meshes as armor  # noqa: E402
import build_figure_meshes as fig  # noqa: E402
import sc_slate_meshes  # noqa: E402

ITEMS = "libs/foundry/records/entities/scitem"
PATH_RE = re.compile(r'path="([^"]+\.(?:skin|cdf|cga|cgf))"', re.I)
MAG_RE = re.compile(r'itemPortName="magazine_attach" entityClassName="([^"]+)"')
CELL = 0.005
UNFOLD = 102.0          # degrees the multi-tool's handle swings down, it lies folded in the file
FOLDED = {"grip", "grip_bottom_part", "grip_bottom_rubber", "grip_connection", "trigger"}
SKIP = ("bullet", "muzzle_flash")
UNIT = [[1.0, 0.0, 0.0, 0.0], [0.0, 1.0, 0.0, 0.0], [0.0, 0.0, 1.0, 0.0]]


def cry_xml(path):
    """[(tag, attributes)] of a CryXmlB file"""
    with open(path, "rb") as fh:
        b = fh.read()
    if b[:7] != b"CryXmlB":
        raise ValueError("not CryXmlB")
    _, nodes, count, attrs, _, _, _, strings, _ = struct.unpack_from("<9I", b, 8)
    text = lambda o: b[strings + o:b.index(b"\0", strings + o)].decode("latin1")
    out = []
    for i in range(count):
        tag, _, na, _, _, first = struct.unpack_from("<IIHHII", b, nodes + i * 28)
        out.append((text(tag), {text(k): text(v) for k, v in
                                (struct.unpack_from("<II", b, attrs + (first + j) * 8) for j in range(na))}))
    return out


def bone_matrix(p, axes):
    """A bone (game axes X, Y, Z) as a matrix for the converter's coordinates (x, z, -y)"""
    x, y, z = axes
    return [[x[k], z[k], -y[k], p[k]] for k in range(3)]


def mul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(3)) + (a[i][3] if j == 3 else 0.0) for j in range(4)] for i in range(3)]


def put(m, v):
    return [m[i][0] * v[0] + m[i][1] * v[1] + m[i][2] * v[2] + m[i][3] for i in range(3)]


def convert(src, a):
    """glTF of a model. Some materials stop the converter: then once more without them.
    Made in a folder of this process and moved, several parts can run at once."""
    name = os.path.splitext(os.path.basename(src))[0]
    out, tmp = os.path.join(a.work, "gltf", name + ".gltf"), os.path.join(a.work, "tmp%d" % os.getpid())
    if os.path.isfile(out):
        return out
    os.makedirs(tmp, exist_ok=True)

    def run(f, root):
        subprocess.run([a.converter, f, "-objectdir", root, "-gltf", "-notex", "-outdir", tmp],
                       capture_output=True, timeout=600, creationflags=0x40 if os.name == "nt" else 0)
        return os.path.isfile(os.path.join(tmp, name + ".gltf"))
    if not run(src, a.fps):
        for f in glob.glob(glob.escape(src) + "*"):
            shutil.copy(f, tmp)
        run(os.path.join(tmp, os.path.basename(src)), tmp)
    try:
        for ext in (".bin", ".gltf"):
            if os.path.isfile(os.path.join(tmp, name + ext)):
                os.replace(os.path.join(tmp, name + ext), os.path.join(a.work, "gltf", name + ext))
    except PermissionError:
        pass                    # another part is reading the same file, it is there already
    shutil.rmtree(tmp, ignore_errors=True)
    return out if os.path.isfile(out) else None


def geometry(src, a, unfold=None):
    """(points, triangles, {node: matrix}) of one .skin, .cga or .cgf"""
    path = convert(src, a)
    if not path:
        raise ValueError("no glTF for " + src)
    with open(path, encoding="utf-8") as fh:
        g = json.load(fh)
    with open(os.path.join(os.path.dirname(path), g["buffers"][0]["uri"]), "rb") as fh:
        blob = fh.read()
    pos, tris, nodes = [], [], {}

    def mesh(m, mat):
        for q in m["primitives"]:
            o = len(pos)
            pos.extend(put(mat, v) for v in fig.accessor(g, blob, q["attributes"]["POSITION"]))
            tris.extend(o + i[0] for i in fig.accessor(g, blob, q["indices"]))

    if src.lower().endswith(".skin"):
        for m in g["meshes"]:
            mesh(m, UNIT)
        mid = [(min(v[i] for v in pos) + max(v[i] for v in pos)) / 4 for i in range(3)]    # the converter adds the middle twice
        for v in pos:
            for i in range(3):
                v[i] -= mid[i]
        if unfold:
            names, k = [g["nodes"][j].get("name") for j in g["skins"][0]["joints"]], 0
            c, s = math.cos(math.radians(UNFOLD)), math.sin(math.radians(UNFOLD))
            for m in g["meshes"]:
                for q in m["primitives"]:
                    at = q["attributes"]
                    for js, ws in zip(fig.accessor(g, blob, at["JOINTS_0"]), fig.accessor(g, blob, at["WEIGHTS_0"])):
                        if names[js[max(range(4), key=lambda i: ws[i])]] in FOLDED:
                            y, z = pos[k][1] - unfold[1], pos[k][2] - unfold[2]
                            pos[k][1], pos[k][2] = unfold[1] + y * c + z * s, unfold[2] - y * s + z * c
                        k += 1
        return pos, tris, nodes

    def walk(i, mat):
        n = g["nodes"][i]
        r, t = armor.quat_rows(n.get("rotation", [0, 0, 0, 1])), n.get("translation", [0, 0, 0])
        mat = mul(mat, [r[k] + [t[k]] for k in range(3)])
        nodes[n.get("name")] = mat
        if "mesh" in n and "hud" not in (n.get("name") or "").lower():      # the pane a sight throws up
            mesh(g["meshes"][n["mesh"]], mat)
        for c in n.get("children", []):
            walk(c, mat)
    for i in g["scenes"][0]["nodes"]:
        walk(i, UNIT)
    return pos, tris, nodes


def model(path, a):
    """(points, triangles, {helper: matrix}, magazine helper) of a model with all its parts"""
    src = os.path.join(a.fps, path)
    if not path.lower().endswith(".cdf"):
        return geometry(src, a) + ("magAttach",)
    pos, tris, marks, mag = [], [], {}, "magAttach"

    def add(got, mat):
        o = len(pos)
        pos.extend(put(mat, v) for v in got[0])
        tris.extend(o + i for i in got[1])
        for k, m in got[2].items():
            marks.setdefault(k, mul(mat, m))
    x = cry_xml(src)
    base = next(at["File"] for t, at in x if t == "Model")
    if base.lower().endswith(".chr"):
        marks.update({k: bone_matrix(p, ax) for k, (_, p, ax) in fig.chr_bones(os.path.join(a.fps, base)).items()})
    else:
        add(geometry(os.path.join(a.fps, base), a), UNIT)
    for t, at in x:
        if t != "Attachment":
            continue
        if at.get("AName") == "magazine_attachment":
            mag = at.get("BoneName") or mag
        f = at.get("Binding", "")
        if at.get("AName") in SKIP or not f.lower().endswith((".skin", ".cgf", ".cga")) or "_hud" in f.lower() or "/ammo/" in f.lower().replace("\\", "/"):
            continue
        skin = at.get("Type") == "CA_SKIN"
        fold = marks["grip"] if skin and "grip_locker" in marks and "grip" in marks else None
        try:
            got = geometry(os.path.join(a.fps, f), a, [r[3] for r in fold] if fold else None)
        except (ValueError, KeyError, OSError) as e:
            print("part left out", f, e, flush=True)
            continue
        add(got, UNIT if skin else marks.get(at.get("BoneName"), UNIT))
    if not pos:
        raise ValueError("no parts")
    return pos, tris, marks, mag


def rest_joints(joints, skel):
    """The arm joints where build_figure_meshes.arms_down leaves them"""
    out = {}
    names = ["Shoulder", "Arm", "ForeArm", "Hand", "WeaponBone"] + ["Hand%s%d" % (f, i) for f in ("Index", "Middle", "Ring", "Thumb") for i in (1, 2, 3)]
    for key, side in (("L", "Left"), ("R", "Right")):
        p = joints[side + "Arm"]
        t = math.radians(fig.ARM_DOWN) * (-1 if p[0] > 0 else 1)
        c, s = math.cos(t), math.sin(t)
        down = lambda v: [v[0] * c - v[1] * s, v[0] * s + v[1] * c, v[2]]
        about = lambda f, o, v: [o[i] + x for i, x in enumerate(f([v[k] - o[k] for k in range(3)]))]
        e, h = about(down, p, joints[side + "ForeArm"]), about(down, p, joints[side + "Hand"])
        th = .8 * ((math.pi - math.atan2(h[2] - e[2], h[1] - e[1]) + math.pi) % (2 * math.pi) - math.pi)
        c2, s2 = math.cos(th), math.sin(th)
        bend = lambda v: [v[0], v[1] * c2 - v[2] * s2, v[1] * s2 + v[2] * c2]
        for n in names:
            _, q, ax = skel[side + n]
            if n != "Shoulder":
                q, ax = about(down, p, q), [down(x) for x in ax]
            if n not in ("Shoulder", "Arm"):
                q, ax = about(bend, e, q), [bend(x) for x in ax]
            out[key + n] = {"p": [round(x, 4) for x in q], "a": [[round(x, 4) for x in r] for r in ax]}
    return out


def records(dcb, *folders):
    for d in folders:
        for f in sorted(glob.glob(os.path.join(dcb, ITEMS, d, "*.xml"))):
            with open(f, encoding="utf-8", errors="replace") as fh:
                yield os.path.splitext(os.path.basename(f))[0].lower(), fh.read()


def first_model(text, fps):
    got = [x.lower().replace("\\", "/") for x in PATH_RE.findall(text)]
    got = [x for x in got if "/fps_weapons/" in x]
    # the main model comes first, damage and quality variants after it. Some records name files the game lacks
    return next((x for x in got if os.path.isfile(os.path.join(fps, x))), None)


def wanted(dcb, fps):
    """({item class: model path}, {model path: magazine model path}, {head class: model path})"""
    mags = {c: first_model(t, fps) for c, t in records(dcb, "weapons/magazines")}
    items, mag, heads = {}, {}, {}
    for c, t in records(dcb, "weapons/fps_weapons", "weapons/melee", "weapons/devices", "consumables"):
        m = first_model(t, fps)
        if not m or "/deployables/" in m or "template" in c:
            continue
        items[c] = m
        d = MAG_RE.search(t)
        g = mags.get(d.group(1).lower()) if d else None
        if g and ("/ammo/" not in g or "/launcher/" in m):      # a round stands in for some magazines
            mag.setdefault(m, g)
    for c, t in records(dcb, "weapons/weapon_modifier"):
        if c.startswith("grin_multitool_01_") and first_model(t, fps):
            heads[c] = first_model(t, fps)
    return items, mag, heads


def pose_of(path, left, length):
    """The pose for a model: by what it is, then by where the left hand goes"""
    if "/knife" in path or "melee" in path or "combatknife" in path or "_pen" in path or "/mining/gdgt" in path or not left:
        return "one"
    if "/hmg/" in path:
        return "hip"
    if "/launcher/" in path:
        return "launcher"
    if "medical_gun" in path:
        return "med"
    if "multitool" in path:
        return "tool"
    return "long" if length > .33 else "pistol"


def key(path):
    return re.sub(r"[^a-z0-9]+", "_", os.path.splitext(os.path.basename(path))[0])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dcb", default="D:/SC-Extract/dcb")
    ap.add_argument("--fps", default="D:/SC-Extract/fps/Data")
    ap.add_argument("--human", default="D:/SC-Extract/human/Data")
    ap.add_argument("--converter", default=r"C:\Users\antho\Tools\sc-models\cgf-converter.exe")
    ap.add_argument("--work", default="D:/SC-Extract/hand-work")
    ap.add_argument("--part", default="0/1", help="k/n: build only every n-th model")
    ap.add_argument("--write", action="store_true")
    a = ap.parse_args()
    fig.idle()
    os.makedirs(os.path.join(a.work, "gltf"), exist_ok=True)
    items, mags, heads = wanted(a.dcb, a.fps)
    todo = sorted(set(items.values()) | set(heads.values()))
    k, n = (int(x) for x in a.part.split("/"))
    for path in [] if a.write else todo[k::n]:
        out = os.path.join(a.work, key(path))
        if os.path.isfile(out + ".json"):
            continue
        try:
            pos, tris, marks, mag = model(path, a)
            if path in mags and mag in marks:
                try:
                    mp, mt, _, _ = model(mags[path], a)
                    tris += [len(pos) + i for i in mt]
                    pos += [put(marks[mag], v) for v in mp]
                except (ValueError, KeyError, StopIteration, OSError) as e:
                    print("no magazine", mags[path], e, flush=True)
        except (ValueError, KeyError, IndexError, StopIteration, struct.error, OSError) as e:
            print("failed", path, type(e).__name__, e, flush=True)
            continue
        cp, cpt, ct = fig.cluster(pos, ["torso"] * len(pos), tris, CELL)
        blob = gzip.compress(fig.pack(cp, cpt, ct), 9)
        if not sc_slate_meshes.roundtrip_ok(blob):
            raise SystemExit("bad blob " + path)
        with open(out + ".gz", "wb") as fh:
            fh.write(blob)
        num = lambda m: [[round(x, 4) for x in r] for r in m]
        with open(out + ".json", "w", encoding="utf-8") as fh:
            json.dump({"left": num(marks["L_IkGripTarget"]) if "L_IkGripTarget" in marks else None,
                       "head": num(marks["moduleAttach"]) if "moduleAttach" in marks else None,
                       "len": round(-min(v[2] for v in cp), 3), "tris": len(ct) // 3,
                       "box": [[round(f(v[i] for v in cp), 3) for i in range(3)] for f in (min, max)]}, fh)
        print(key(path), len(tris) // 3, "->", len(ct) // 3, "tris", len(blob), "bytes", flush=True)
    if not a.write:
        return
    skel = fig.chr_bones(os.path.join(a.human, fig.SKELETON))
    body = fig.convert(a.converter, fig.find(os.path.join(a.human, "Objects/Characters/Human/male_v7"), fig.BODY), a.human, "D:/SC-Extract/armor-work")
    info, blobs = {}, {}
    for path in todo:
        out = os.path.join(a.work, key(path))
        if os.path.isfile(out + ".json"):
            with open(out + ".json", encoding="utf-8") as fh:
                info[path] = json.load(fh)
            with open(out + ".gz", "rb") as fh:
                blobs["hand_" + key(path)] = fh.read()
    with open(os.path.join(HERE, "tools", "hand_fit.json"), encoding="utf-8") as fh:
        fit = json.load(fh)
    meta = {"fit": {m: x for m, x in fit.items() if "hand_" + m in blobs},
            "rest": rest_joints(fig.load(body)[4], skel),
            "guns": {key(p): i["left"] for p, i in info.items() if i["left"]},
            "len": {key(p): i["len"] for p, i in info.items()},
            "mount": next(i["head"] for p, i in info.items() if p.endswith("/gdgt_fps_grin_multitool.cdf")),
            "items": {c: [key(p), pose_of(p, info[p]["left"], info[p]["len"])] for c, p in sorted(items.items()) if p in info},
            "heads": {c: key(p) for c, p in sorted(heads.items()) if p in info}}
    blobs["hand_meta"] = gzip.compress(json.dumps(meta, separators=(",", ":"), sort_keys=True).encode(), 9)
    dst = os.path.join(HERE, "sc_hand_meshes.bin")
    sc_slate_meshes.write_bin(dst, blobs)
    print(len(meta["items"]), "items,", len(info), "of", len(todo), "models,", os.path.getsize(dst), "bytes")


if __name__ == "__main__":
    main()
