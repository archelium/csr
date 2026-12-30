"""Packs the plans of the outposts on Stanton's and Pyro's planets and moons as sc_outposts.json.gz, from outposts.json (tools/outsite.py of
D:/SC-Extract/site-pics, drawn by outer.py and outdraw.py). Writes the index of their pictures too, a kind of their own: "outpost".

  python tools/build_outposts.py D:/SC-Extract/site-pics
  python tools/build_assets.py OUT --add --pics D:/SC-Extract/site-pics/outpost"""
import gzip
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import sc_poi_data as poi  # noqa: E402

B = sys.argv[1]
with open(os.path.join(B, "outposts.json"), encoding="utf-8") as fh:
    d = json.load(fh)
known = {b: {",".join(str(round(v)) for v in r[3:6]) for r in L} for b, L in poi.PLACES.items()}
lost = [(b, k) for b, L in d["sites"].items() for k in L if k not in known.get(b, ())]
assert not lost, lost[:5]


def box(floors):
    """the box round every floor of a building, in decimetres"""
    x0, y0 = min(f["p"][0] for f in floors), min(f["p"][1] for f in floors)
    return [round(v * 10) for v in (x0, y0, max(f["p"][0] + f["p"][2] for f in floors), max(f["p"][1] + f["p"][3] for f in floors))]


d["floors"] = {k: {"box": box(v), "f": v} for k, v in d["floors"].items()}
out = os.path.join(HERE, "sc_outposts.json.gz")
with open(out, "wb") as fh:
    fh.write(gzip.compress(json.dumps(d, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode("utf-8"), 9, mtime=0))
names = sorted(d["tiles"]) + sorted(f"{k}-{i}" for k, v in d["floors"].items() for i in range(len(v["f"])))
os.makedirs(os.path.join(B, "outpost"), exist_ok=True)
with open(os.path.join(B, "outpost", "index.json"), "w", encoding="utf-8") as fh:
    json.dump({"outpost": {n: {"1": "../slices/" + n + ".webp"} for n in names}}, fh)
print({b: len(v) for b, v in d["sites"].items()}, len(d["tiles"]), "views,", len(d["floors"]), "buildings,", os.path.getsize(out), "bytes,", len(names), "pictures",
      sum(os.path.getsize(os.path.join(B, "slices", n + ".webp")) for n in names) // 1024, "KB")
