"""Packs the models and pictures that are loaded from GitHub, and writes sc_assets.json (see sc_assets.py).

    python tools/build_assets.py OUT [--motion DIR] [--pics DIR ...] [--tag models-1]

OUT gets one file per pack, its name carries its hash. Upload them to the release before a CSR
version that lists them. Files of an earlier list are never changed, older versions still use them.
Models: sc_ship_meshes.bin and the other mesh files, ships in --motion (KHM1 plus motion.json, from
ship-motion/work/all) replace theirs. Pictures: --pics holds index.json {kind: {key: {size: file}}},
give it once per folder (csr-pics, csr-pics-body)."""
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

KEEP_OLD = {"aegs_vanguard_hoplite"}     # the game's record names the plain Vanguard hull


def from_bin(name):
    p = os.path.join(HERE, name)
    idx, base = M.read_index(p)
    with open(p, "rb") as fh:
        raw = fh.read()
    return {k: raw[base + o:base + o + n] for k, (o, n) in idx.items()}


def ships(motion):
    mesh, move = from_bin(M.FILE), {}
    if motion:
        groups = json.load(open(os.path.join(os.path.dirname(motion.rstrip("/\\")), "groups.json"), encoding="utf-8"))
        for g in groups:
            blob = mot = None
            for c in g:
                p = os.path.join(motion, c)
                if os.path.isfile(p + ".khm1.gz"):
                    blob = open(p + ".khm1.gz", "rb").read()
                    mot = json.load(open(p + ".motion.json", encoding="utf-8"))
                    break
            if not blob:
                print("no model:", g[0])
                continue
            if not M.roundtrip_ok(blob):
                raise SystemExit("damaged: " + g[0])
            packed = gzip.compress(json.dumps(mot, separators=(",", ":")).encode(), 9, mtime=0)
            for c in g:
                if c.lower() in KEEP_OLD:
                    continue
                mesh[c.lower()], move[c.lower()] = blob, packed
    return mesh, move


def main():
    a = argparse.ArgumentParser()
    a.add_argument("out")
    a.add_argument("--motion")
    a.add_argument("--pics", action="append", default=[])
    a.add_argument("--tag", default="models-1")
    a = a.parse_args()
    os.makedirs(a.out, exist_ok=True)
    mesh, move = ships(a.motion)
    # pack -> {item name: {key: bytes}}
    packs = {"ships": {"mesh": mesh, "motion": move}, "armor": {"mesh": from_bin(M.ARMOR_FILE)},
             "hand": {"mesh": from_bin(M.HAND_FILE)}, "parts": {"mesh": from_bin(M.COMPONENT_FILE)}}
    for pics in a.pics:
        for kind, rows in json.load(open(os.path.join(pics, "index.json"), encoding="utf-8")).items():
            for key, sizes in rows.items():
                for size, f in sizes.items():
                    with open(os.path.join(pics, f), "rb") as fh:
                        packs.setdefault(f"pics-{kind}-{size}", {}).setdefault(f"{kind}-{size}", {})[key.lower()] = fh.read()
    out = {"tag": a.tag, "packs": {}, "items": {}, "blobs": []}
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
