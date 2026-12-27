"""sc_ship_sizes.json from sc_ship_meshes.bin: {ship class: [length, width, height]} in metres, measured
on the game's exterior models. Run it again whenever the meshes change."""
import gzip
import json
import os
import struct
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import sc_slate_meshes  # noqa: E402


def sizes(path):
    index, base = sc_slate_meshes.read_index(path)
    out = {}
    with open(path, "rb") as fh:
        for cls, (off, n) in index.items():
            fh.seek(base + off)
            sx, sy, sz = struct.unpack_from("<3f", gzip.decompress(fh.read(n)), 12)
            out[cls] = [round(v * 4095, 1) for v in (sz, sx, sy)]     # 12-bit vertices span the whole box
    return out


if __name__ == "__main__":
    got = sizes(os.path.join(ROOT, sc_slate_meshes.FILE))
    with open(os.path.join(ROOT, "sc_ship_sizes.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(got, fh, separators=(",", ":"), sort_keys=True)
    print(len(got), "ships")
