"""Packs the models and pictures that are loaded from GitHub, and writes sc_assets.json (see sc_assets.py).

    python tools/build_assets.py OUT [--motion INDEX] [--guns DIR] [--pics DIR ...] [--tag models-1]

OUT gets one file per pack, its name carries its hash. Upload them to the release before a CSR
version that lists them. Files of an earlier list are never changed, older versions still use them.
Models: sc_ship_meshes.bin and the other mesh files, ships in --motion (KHM1 plus motion.json, listed in
ship-motion/work/more/index.json) replace theirs. Guns: --guns holds CLASS.khm1.gz, one mesh per ship gun, and
groups.json {CLASS: file} for guns that look the same. Pictures: --pics holds index.json {kind: {key: {size: file}}},
give it once per folder (csr-pics, csr-pics-body, site-pics). --add keeps every pack of the current list and only writes the
packs of the --pics folders."""
import argparse
import glob
import gzip
import hashlib
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import sc_slate_meshes as M  # noqa: E402


def from_bin(name):
    p = os.path.join(HERE, name)
    idx, base = M.read_index(p)
    with open(p, "rb") as fh:
        raw = fh.read()
    return {k: raw[base + o:base + o + n] for k, (o, n) in idx.items()}


def ships(index):
    """index: ship-motion/work/more/index.json {class: "more/FILE" or "all/FILE"}, with aliases.json beside it. Mesh
    and moving parts always come from the same file. Classes it lacks keep the mesh of sc_ship_meshes.bin."""
    mesh, move = from_bin(M.FILE), {}
    if not index:
        return mesh, move
    top, files = os.path.dirname(os.path.dirname(index)), {}
    where = {k.lower(): v for k, v in json.load(open(index, encoding="utf-8")).items()}
    names = json.load(open(os.path.join(os.path.dirname(index), "aliases.json"), encoding="utf-8"))
    for box in ("same_ship", "by_name"):
        for k, v in names[box].items():
            if v.lower() in where:
                where.setdefault(k.lower(), where[v.lower()])
    for cls, f in where.items():
        if f not in files:
            p = os.path.join(top, f)
            with open(p + ".khm1.gz", "rb") as fh:
                blob = fh.read()
            if not M.roundtrip_ok(blob):
                raise SystemExit("damaged: " + f)
            with open(p + ".motion.json", encoding="utf-8") as fh:
                mot = json.load(fh)
            files[f] = blob, gzip.compress(json.dumps(mot, separators=(",", ":")).encode(), 9, mtime=0) if mot.get("clips") or mot.get("mounts") else None
        mesh[cls], mot = files[f]
        if mot:
            move[cls] = mot
        else:
            move.pop(cls, None)
    return mesh, move


def guns(folder):
    """{"gun_class": mesh}, zero point where the gun hangs on its mount."""
    out = {}
    for cls, f in json.load(open(os.path.join(folder, "groups.json"), encoding="utf-8")).items():
        with open(os.path.join(folder, f + ".khm1.gz"), "rb") as fh:
            blob = fh.read()
        if not M.roundtrip_ok(blob):
            raise SystemExit("damaged: " + f)
        out["gun_" + cls.lower()] = blob
    return out


def without(old, packs):
    """the list without the packs of these names, its pieces numbered again"""
    keep = [n for n, b in enumerate(old["blobs"]) if b[0] not in packs]
    new = {n: i for i, n in enumerate(keep)}
    items = {k: {key: new[n] for key, n in v.items() if n in new} for k, v in old["items"].items()}
    return {"tag": old["tag"], "packs": {k: v for k, v in old["packs"].items() if k not in packs},
            "items": {k: v for k, v in items.items() if v}, "blobs": [old["blobs"][n] for n in keep]}


def main():
    a = argparse.ArgumentParser()
    a.add_argument("out")
    a.add_argument("--motion")
    a.add_argument("--guns")
    a.add_argument("--pics", action="append", default=[])
    a.add_argument("--tag", default="models-1")
    a.add_argument("--add", action="store_true")
    a = a.parse_args()
    os.makedirs(a.out, exist_ok=True)
    # pack -> {item name: {key: bytes}}
    packs = {}
    if not a.add:
        mesh, move = ships(a.motion)
        packs = {"ships": {"mesh": mesh, "motion": move}, "armor": {"mesh": from_bin(M.ARMOR_FILE)},
                 "hand": {"mesh": from_bin(M.HAND_FILE)}, "parts": {"mesh": from_bin(M.COMPONENT_FILE)}}
    if a.guns:
        packs["guns"] = {"mesh": guns(a.guns)}
    for pics in a.pics:
        for kind, rows in json.load(open(os.path.join(pics, "index.json"), encoding="utf-8")).items():
            for key, sizes in rows.items():
                for size, f in sizes.items():
                    with open(os.path.join(pics, f), "rb") as fh:
                        packs.setdefault(f"pics-{kind}-{size}", {}).setdefault(f"{kind}-{size}", {})[key.lower()] = fh.read()
    out = {"tag": a.tag, "packs": {}, "items": {}, "blobs": []}
    if a.add:
        with open(os.path.join(HERE, "sc_assets.json"), encoding="utf-8") as fh:
            out = without(json.load(fh), packs)
    for pack, items in packs.items():
        body, where = bytearray(), {}
        for name, rows in items.items():
            for key in sorted(rows):
                b = rows[key]
                sha = hashlib.sha256(b).hexdigest()
                if sha not in where:
                    where[sha] = len(out["blobs"])
                    out["blobs"].append([pack, len(body), len(b), sha])
                    body += b
                old = out["items"].setdefault(name, {}).setdefault(key, where[sha])
                if old != where[sha]:
                    raise SystemExit(f"{name} {key} is in two packs")
        f = f"{pack}-{hashlib.sha256(body).hexdigest()[:10]}.bin"
        out["packs"][pack] = {"file": f, "size": len(body)}
        dst = os.path.join(a.out, f)
        if not os.path.isfile(dst):
            with open(dst, "wb") as fh:
                fh.write(body)
        print(f"{f}  {len(body) / 1e6:.1f} MB  {len(where)} pieces")
    with open(os.path.join(HERE, "sc_assets.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, separators=(",", ":"))
    print("sc_assets.json", os.path.getsize(os.path.join(HERE, "sc_assets.json")), "bytes,", len(out["blobs"]), "pieces")
    stale = set(glob.glob(os.path.join(a.out, "*.bin"))) - {os.path.join(a.out, p["file"]) for p in out["packs"].values()}
    if stale:
        print("not in this list:", *map(os.path.basename, stale))


if __name__ == "__main__":
    main()
