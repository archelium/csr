"""Writes sc_ship_middle.json: where the middle of a ship's outline (SHAPE, sc_slate_ships.py) lies from the ship's own zero.

  python tools/build_ship_middle.py D:/SC-Extract/Data D:/SC-Extract/site-pics/tools

{class: [right, forward] in m}. The game's display counts from the ship's zero, the outlines are centered. First folder: an extract with
Objects/Spaceships (the models of tools/ship_models.json), second: geo.py, which reads them. A model whose length isn't the outline's
(moving parts, assembled vehicles) is left out: no middle is better than a wrong one. Needs numpy. Developer tool."""
import json
import os
import sys

import numpy as np

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [HERE, sys.argv[2]]
import geo  # noqa: E402
import sc_slate_ships  # noqa: E402

geo.EX = sys.argv[1].rstrip("/\\") + "/"
with open(os.path.join(HERE, "tools", "ship_models.json"), encoding="utf-8") as fh:
    MODELS = json.load(fh)
by, out, left = {}, {}, []
for cls, row in json.loads(sc_slate_ships.SHIPS_JSON).items():
    m = MODELS.get(cls)
    if row.get("shape") and m:
        by.setdefault(m if isinstance(m, str) else m["main"], []).append((cls, row["shape"]))
for path, ships in sorted(by.items()):
    g = geo.mesh(path)
    used = np.unique(g["I"])
    v = g["P"][used[used < len(g["P"])]]
    lo, hi = v.min(0), v.max(0)
    mid, size, (length, width) = (lo + hi) / 2, hi - lo, ships[0][1][:2]
    if abs(size[1] - length) >= max(.6, .04 * length):
        left.append(os.path.basename(path))
        continue
    same = abs(size[0] - width) < max(.6, .04 * width)          # else something stands out on one side: a ship is even
    x = round(float(mid[0]), 1) if same and abs(mid[0]) > .25 else 0
    out.update({c: [x, round(float(mid[1]), 1)] for c, _ in ships})
with open(os.path.join(HERE, "sc_ship_middle.json"), "w", encoding="utf-8", newline="\n") as fh:
    json.dump(out, fh, sort_keys=True, separators=(",", ":"))
print(len(out), "ships, left out:", *left)
