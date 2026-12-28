"""Packs the plans of the interiors (stations, contested zones, facilities) as sc_inside.json.gz. They come from
D:/SC-Extract/site-pics/tools: inner.py finds the floors, inmake.py draws them, work/n1.py says which place has which.
The pictures are a kind of their own, "inside": tools/build_assets.py OUT --add --pics .../inside, later --renew inside.

  python tools/build_inside.py D:/SC-Extract/site-pics"""
import glob
import gzip
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
B = sys.argv[1]
import sc_poi_data  # noqa: E402


def read(*path):
    with open(os.path.join(B, *path), encoding="utf-8") as fh:
        return json.load(fh)


have = {os.path.basename(p)[5:-5]: json.load(open(p, encoding="utf-8")) for p in glob.glob(os.path.join(B, "work", "inner", "plan-*.json"))}
scope = {}
with open(os.path.join(B, "tools", "areas.py"), encoding="utf-8") as fh:
    exec(fh.read(), scope)
order = [a for a in scope["AREAS"] if a in have]
rows = {(b, *r[3:6]): r for d in (sc_poi_data.PLACES, sc_poi_data.SPACE) for b, L in d.items() for r in L}
body = {v["code"]: n for n, v in sc_poi_data.BODIES.items()}
places, used, lost = {}, set(), 0
for L in read("work", "inner.json").values():
    for q in L:
        names = {n.split("/")[-1][:-7] for n, *_ in q["in_"]}
        names |= {scope["SAME"][n] for n in names if n in scope["SAME"]}
        mine = [a for a in order if have[a]["i"] in names]
        w = body[q["body"]] if q["body"] else q["sys"]
        if not mine:
            continue
        if (w, *q["row"][3:6]) not in rows:
            lost += 1
            continue
        places.setdefault(w, {})[",".join(map(str, q["row"][3:6]))] = mine
        used.update(mine)
areas, drawn = {}, {}
for a in order:
    if a in used:
        d = have[a]
        areas[a] = {k: v for k, v in d.items() if v not in ([], {}) and k != "f"}
        # lowest first, o: the one to open with. A picture keeps the number it was drawn with
        up = sorted(range(len(d["f"])), key=lambda i: d["f"][i]["z"])
        areas[a]["f"] = [{k: v for k, v in d["f"][i].items() if k != "b"} for i in up]
        first = scope["FIRST"].get(a)
        areas[a]["o"] = up.index(next((i for i, f in enumerate(d["f"]) if f["n"] == first), 0))
        for f in areas[a]["f"]:
            f["n"] = scope["LABEL"].get((a, f["n"]), f["n"])
        drawn.update({"in-%s-%d" % (a, n): "in-%s-%d" % (a, i) for n, i in enumerate(up)})
out = os.path.join(HERE, "sc_inside.json.gz")
with open(out, "wb") as fh:
    fh.write(gzip.compress(json.dumps({"areas": areas, "places": places}, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode("utf-8"), 9, mtime=0))
names = [n for a in areas for n in ["in-" + a] + ["in-%s-%d" % (a, i) for i in range(len(areas[a]["f"]))]]
os.makedirs(os.path.join(B, "inside"), exist_ok=True)
with open(os.path.join(B, "inside", "index.json"), "w", encoding="utf-8") as fh:
    json.dump({"inside": {n: {"1": "../slices/" + drawn.get(n, n) + ".webp"} for n in names}}, fh)
print(len(areas), "areas,", sum(map(len, places.values())), "places,", lost, "not in the list,", os.path.getsize(out), "bytes,", len(names), "pictures",
      sum(os.path.getsize(os.path.join(B, "slices", drawn.get(n, n) + ".webp")) for n in names) // 1024, "KB")
