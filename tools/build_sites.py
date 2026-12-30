"""Packs what the game files say about every Nyx I site as sc_sites.json.gz and where the slice pictures of their plans lie as
sc_site_plans.json.gz. All of it comes from D:/SC-Extract/site-pics/tools: sites.py, slices.py for the pictures, vec.py for the
outline of each floor, dossier.py for the spawn lists by difficulty and the free part of each landing pad. Writes the index the pictures are packed with too (tools/build_assets.py --add --pics .../slices).

  python tools/build_sites.py D:/SC-Extract/site-pics"""
import gzip
import json
import os
import re
import statistics
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def read(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def write(name, d):
    out = os.path.join(HERE, name)
    with open(out, "wb") as fh:
        fh.write(gzip.compress(json.dumps(d, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode("utf-8"), 9, mtime=0))
    print(name, os.path.getsize(out), "bytes")


def box(floors):
    """the box most floors of a building agree on. Bridges and ramps stand out of one floor only"""
    return [round(statistics.median(v)) for v in zip(*(outline([f["f"]]) for f in floors))]


def outline(paths):
    """[left, top, right, bottom] of outlines like M10 20l5 0 0 5z, first point whole, the rest steps. Pieces under a tenth of the
    biggest one stand around the building and do not count."""
    rings = []
    for p in paths:
        for x, y, rest in re.findall(r"M(-?\d+) ?(-?\d+)l([^zM]*)", p):
            x, y = int(x), int(y)
            v = [int(n) for n in re.findall(r"-?\d+", rest)]
            ring = [(x, y)]
            for dx, dy in zip(v[::2], v[1::2]):
                x, y = x + dx, y + dy
                ring.append((x, y))
            rings.append((abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(ring, ring[1:] + ring[:1]))), ring))
    big = max(a for a, _ in rings) / 10
    xs, ys = zip(*(p for a, ring in rings if a >= big for p in ring))
    return [min(xs), min(ys), max(xs), max(ys)]


#: sites with fighters, sc_sites.HOSTILE
FIGHT = ("FirstLegion", "Criminal", "Moraine", "ShatteredBlade")
B = sys.argv[1]
d, tiles, slices, floors = (read(os.path.join(B, p)) for p in ("sites.json", "slices/tiles.json", "slices/floors.json", "work/vec-floors.json"))
assert d["guns"] and d["sites"] and d["north"]
more = read(os.path.join(B, "dossier.json"))
for k, s in d["sites"].items():
    if s.get("f"):              # without a faction the files don't say which lists count
        q = more["sites"][k]
        s["q"] = {p: q["q"][p] for p in (("Easy", "Medium", "Hard") if s["f"] in FIGHT else ("Social",)) if q["q"].get(p)}
        if q["d"] and s["q"]:
            s["d2"] = [q["d"][0], q["d"][-1]]
write("sc_sites.json.gz", d)
used = {q[0] for s in d["sites"].values() for q in s["x"]}, {q[0] for s in d["sites"].values() for q in s["h"]}
write("sc_site_plans.json.gz", {"pads": {k: v for k, v in more["pads"].items() if k in used[0]}, "tiles": {k: v for k, v in tiles.items() if k in used[0]},
                                "floors": {k: {"box": box(v), "f": [{"n": f["n"], "z": f["z"], "hi": f["hi"], "f": f["f"], "p": slices[f"{k}-{i}"]}
                                                                  for i, f in enumerate(v)]} for k, v in floors.items() if k in used[1]}})
names = [k for k in tiles if k in used[0]] + [f"{k}-{i}" for k, v in floors.items() if k in used[1] for i in range(len(v))]
with open(os.path.join(B, "slices", "index.json"), "w", encoding="utf-8") as fh:
    json.dump({"slice": {k: {"1": k + ".webp"} for k in names}}, fh)
print(len(d["sites"]), "sites, no drawing for", sorted((used[0] - set(tiles)) | (used[1] - set(floors))))
