"""One hologram mesh per worn armor piece, for Kestrel's on-foot figure.

  py -3 tools/build_armor_meshes.py [--dcb D:/SC-Extract/dcb] [--human D:/SC-Extract/human/Data] [--only CLASS,...]

Reads the armor item records (converted Game2.dcb), takes the worn male model of each, and builds it in the
same pose, place and scale as tools/build_figure_meshes.py: metres, body part in the top 4 bits of x,
arm bone and weight in the top 4 bits of y and z.
Colour variants share a model. Writes sc_armor_meshes.bin (sc_slate_meshes format), its index has one entry
per item class. Finished models are kept in --work, a second run only builds what is missing.
Needs extracts of Objects/Characters/Human (male_v7, backpack). Developer tool, not part of the app."""
import argparse
import collections
import glob
import gzip
import json
import os
import re
import struct
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, "tools"))
import build_figure_meshes as fig  # noqa: E402
import sc_slate_meshes  # noqa: E402

PATH_RE = re.compile(r'path="([^"]+\.(?:skin|cdf|cga|cgf|chr))"', re.I)
NOT_WORN = ("female", "crate", "prop", "carry")
CELL = 0.013
REF_CORE = "objects/characters/human/male_v7/armor/rrs/m_rrs_specialist_heavy_core_01.skin"


def worn_models(dcb):
    """{item class: model path} for every rated armor piece"""
    with open(os.path.join(HERE, "sc_gear_game.json"), encoding="utf-8") as fh:
        gear = json.load(fh)["gear"]
    root, out = os.path.join(dcb, "libs/foundry/records/entities/scitem/characters/human"), {}
    for f in glob.glob(os.path.join(root, "**", "*.xml"), recursive=True):
        c = os.path.splitext(os.path.basename(f))[0].lower()
        if c not in gear:
            continue
        with open(f, encoding="utf-8", errors="replace") as fh:
            g = [x.lower().replace("\\", "/") for x in PATH_RE.findall(fh.read())]
        g = [x for x in g if not any(w in x for w in NOT_WORN)]
        k = [x for x in g if "male_v7" in x and x.endswith(".skin")] or [x for x in g if x.endswith(".cdf")] or g
        if k:
            out[c] = k[0][:-4] + ".skin" if k[0].endswith(".cdf") else k[0]     # a .cdf names its .skin
    return out


def source(human, path):
    base, ext = os.path.splitext(os.path.join(human, path))
    for p in (base + "_lod1" + ext, base + ext):
        if os.path.isfile(p):
            return p
    return None


def bind(path, name):
    """(position, rotation rows) of a joint in the bind pose, or None"""
    with open(path, encoding="utf-8") as fh:
        g = json.load(fh)
    s = (g.get("skins") or [None])[0]
    names = [g["nodes"][j].get("name") for j in s["joints"]] if s else []
    if name not in names:
        return None
    with open(os.path.join(os.path.dirname(path), g["buffers"][0]["uri"]), "rb") as fh:
        m = fig.accessor(g, fh.read(), s["inverseBindMatrices"])[names.index(name)]
    r = [[m[0], m[4], m[8]], [m[1], m[5], m[9]], [m[2], m[6], m[10]]]
    t = m[12:15]
    return ([-sum(r[k][i] * t[k] for k in range(3)) for i in range(3)], [[r[k][i] for k in range(3)] for i in range(3)])


def quat_rows(q):
    x, y, z, w = q
    return [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
            [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
            [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]


def build_pack(src, full, a, mount, cell):
    """A backpack: rigid, hung on the core's backpack_attach_1 by its own backpack_attach_1_loc"""
    gl, gf = fig.convert(a.converter, src, a.human, a.work), fig.convert(a.converter, full, a.human, a.work)
    if not gl or not gf:
        return None
    with open(gf, encoding="utf-8") as fh:
        loc = next((n for n in json.load(fh)["nodes"] if n.get("name") == "backpack_attach_1_loc"), {})
    tl, rl = loc.get("translation", [0, 0, 0]), quat_rows(loc.get("rotation", [0, -.7071, .7071, 0]))
    with open(gl, encoding="utf-8") as fh:
        g = json.load(fh)
    with open(os.path.join(a.work, g["buffers"][0]["uri"]), "rb") as fh:
        raw = fh.read()
    pos, tris, (p, r) = [], [], mount
    for m in g["meshes"]:
        for q in m["primitives"]:
            o = len(pos)
            for v in fig.accessor(g, raw, q["attributes"]["POSITION"]):
                d = [v[i] - tl[i] for i in range(3)]
                u = [sum(rl[k][i] * d[k] for k in range(3)) for i in range(3)]      # into the mount's frame
                pos.append([p[i] + sum(r[i][k] * u[k] for k in range(3)) for i in range(3)])
            tris += [o + i[0] for i in fig.accessor(g, raw, q["indices"])]
    cp, cpt, ct = fig.cluster(pos, ["torso"] * len(pos), tris, cell)
    blob = gzip.compress(fig.pack(cp, cpt, ct), 9)
    return blob if sc_slate_meshes.roundtrip_ok(blob) else None


def build(src, a, joints, cell, skel):
    gl = fig.convert(a.converter, src, a.human, a.work)
    if not gl:
        return None
    pos, parts, armw, tris, own = fig.load(gl)
    if not own:
        return None             # no skeleton: a rigid piece, placed by its attach point
    fig.arms_down(pos, armw, joints)
    fig.legs_apart(pos, parts, joints)
    arms = fig.arm_weights(gl, skel)
    cp, cpt, ct, cw = fig.cluster(pos, parts, tris, cell, arms)
    blob = gzip.compress(fig.pack(cp, cpt, ct, cw), 9)
    return blob if sc_slate_meshes.roundtrip_ok(blob) else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dcb", default="D:/SC-Extract/dcb")
    ap.add_argument("--human", default="D:/SC-Extract/human/Data")
    ap.add_argument("--converter", default=r"C:\Users\antho\Tools\sc-models\cgf-converter.exe")
    ap.add_argument("--work", default="D:/SC-Extract/armor-work")
    ap.add_argument("--cell", type=float, default=CELL)
    ap.add_argument("--only", default="")
    ap.add_argument("--part", default="0/1", help="k/n: build only every n-th model, for running several at once")
    a = ap.parse_args()
    fig.idle()
    os.makedirs(a.work, exist_ok=True)
    models = worn_models(a.dcb)
    if a.only:
        models = {c: models[c] for c in a.only.lower().split(",") if c in models}
    body = fig.convert(a.converter, fig.find(os.path.join(a.human, "Objects/Characters/Human/male_v7"), fig.BODY), a.human, a.work)
    joints = fig.load(body)[4]
    skel = fig.chr_bones(os.path.join(a.human, fig.SKELETON))
    # packs hang where the reference core carries them, "mounts" has the other cores' difference
    ref = bind(fig.convert(a.converter, source(a.human, REF_CORE), a.human, a.work), "backpack_attach_1_override")
    mount = ref
    done, bad = {}, collections.Counter()
    todo = sorted(set(models.values()))
    k, m = (int(x) for x in a.part.split("/"))
    todo = [p for i, p in enumerate(todo) if i % m == k]
    for n, path in enumerate(todo, 1):
        out = os.path.join(a.work, re.sub(r"[^a-z0-9]+", "_", path) + "_%d_a.gz" % round(a.cell * 10000))
        if not os.path.isfile(out):
            src = source(a.human, path)
            blob = None
            try:
                full = os.path.join(a.human, path)
                blob = None if not src else build_pack(src, full, a, mount, a.cell) if "/backpack/" in path \
                    else build(src, a, joints, a.cell, skel)
            except (ValueError, KeyError, IndexError, struct.error, OSError) as e:
                print("failed", path, type(e).__name__, e, flush=True)
            if blob is None:
                bad["not unpacked" if not src else "no mesh"] += 1
                print("-", "missing" if not src else "skipped", path, flush=True)
                continue
            with open(out, "wb") as fh:
                fh.write(blob)
        with open(out, "rb") as fh:
            done[path] = fh.read()
        if n % 20 == 0 or n == len(todo):
            print(n, "of", len(todo), round(sum(map(len, done.values())) / 1e6, 1), "MB", flush=True)
    blobs = {c: done[p] for c, p in models.items() if p in done}
    if not a.only and m == 1:
        sc_slate_meshes.write_bin(os.path.join(HERE, "sc_armor_meshes.bin"), blobs)   # shared models once
    print(len(blobs), "pieces,", len(done), "models,", dict(bad), round(sum(map(len, done.values())) / 1e6, 1), "MB")


if __name__ == "__main__":
    main()
