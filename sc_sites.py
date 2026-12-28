"""What the game files say about a site of Nyx I: turrets, watchtowers, landing pads, spawns, doors and what is inside.

sc_sites.json.gz, written by tools/build_sites.py: {"guns": {turret size: [damage, shots a minute, reach m, health]},
"north": {"x,y,z": [north on the plan in degrees, anticlockwise from right, and where the site stands: its zero in the planet's
turning frame in metres, then how it is turned as a quaternion w, x, y, z]}, "sites": {picture number: site}}. A site goes with
its layout, the number is the one of sc_poi_made.py. Its places are metres on the site plan, x right and y up from the
middle, then the height over the site's zero:

  p [width, height, turned by, middle x, middle y]   t [[size, x, y, h]]   w watchtowers   l landing pads [[x, y, size]]
  k keycard doors   d other doors   a ladders   m terminals   g safes   e elevator stops   n rooms [[name, x, y, h]]
  s [[x, y, h, {who: how many}, with a keycard]]   b [[name, x, y]]   c {what: how many}   f faction
  x tiles and h buildings the plan is put together from [[name, x, y, h, turned by]]

sc_site_plans.json.gz says where the slice pictures lie (kind "slice" of the packs): {"tiles": {name: [left, top, width, height]},
"floors": {building: {"box": [left, top, right, bottom] in decimetres, "f": [{n name, z and hi its height, p like a tile's, f the
floor's outline in decimetres}]}}}. Metres in the piece's own frame, y down. The picture of a floor is called building-number.
"""
import gzip
import json
import math
import os
import threading

FILE = "sc_sites.json.gz"
PLANS = "sc_site_plans.json.gz"
#: factions whose sites the game fills with fighters. At all the others guards and workers appear
HOSTILE = frozenset(("FirstLegion", "Criminal", "Moraine", "ShatteredBlade"))
NAMES = {"FirstLegion": "First Legion", "ShatteredBlade": "Shattered Blade", "PeoplesAlliance": "People's Alliance", "Criminal": "Outlaws",
         "Civilian": "Civilians"}
#: what a building is called when the game shows no name over it
KIND = {"command": "Command Building", "logistics": "Logistics", "generic": "Side Building", "habitation": "Housing", "storage": "Storage",
        "maintenance": "Maintenance", "guildhall": "Guild Hall", "bridge": "Bridge"}
_DATA = {}
_LIB = {}
_LOCK = threading.Lock()


def _read(into, name, none):
    with _LOCK:
        if not into:
            try:
                with gzip.open(os.path.join(os.path.dirname(os.path.abspath(__file__)), name), "rt", encoding="utf-8") as fh:
                    into.update(json.load(fh))
            except (OSError, ValueError):
                into.update(none)
        return into


def load():
    return _read(_DATA, FILE, {"guns": {}, "north": {}, "sites": {}})


def plans():
    return _read(_LIB, PLANS, {"tiles": {}, "floors": {}})


def buildings(s, floors):
    """The buildings with a floor plan: [{t, name, x, y, h, a, mid, size on the plan, w and l its sides
    when it is turned by a % 90}], biggest first. A name the game shows inside one is its
    name, two of a kind get numbers."""
    out, left = [], list(s["b"])
    for t, x, y, h, a in s["h"]:
        if t not in floors:
            continue
        x0, y0, x1, y1 = (v / 10 for v in floors[t]["box"])
        r = math.radians(a)
        c, q = math.cos(r), math.sin(r)
        u, v = (x0 + x1) / 2, -(y0 + y1) / 2
        out.append({"t": t, "x": x, "y": y, "h": h, "a": a, "mid": [round(x + c * u - q * v, 1), round(y + q * u + c * v, 1)],
                    "w": round((x1 - x0) if int(a / 90) % 2 == 0 else (y1 - y0), 1), "l": round((y1 - y0) if int(a / 90) % 2 == 0 else (x1 - x0), 1),
                    "size": [round(abs(c) * (x1 - x0) + abs(q) * (y1 - y0), 1), round(abs(q) * (x1 - x0) + abs(c) * (y1 - y0), 1)]})
    out.sort(key=lambda b: -b["size"][0] * b["size"][1])
    for b in out:
        near = [n for n in left if abs(n[1] - b["mid"][0]) < b["size"][0] / 2 and abs(n[2] - b["mid"][1]) < b["size"][1] / 2]
        n = min(near, key=lambda n: math.hypot(n[1] - b["mid"][0], n[2] - b["mid"][1]), default=None)
        if n:
            left.remove(n)
        b["name"] = n[0] if n else KIND.get(b["t"].split("_")[0], "Building")
    names = [b["name"] for b in out]
    for i, b in enumerate(out):
        if names.count(b["name"]) > 1:
            b["name"] += f" {names[:i + 1].count(b['name'])}"
    return out


def has(key):
    """key: the picture of a place, "m12"."""
    return bool(key) and key[1:] in load()["sites"]


def site(key, xyz):
    """Everything the site page draws, None without data."""
    d = load()
    s = d["sites"].get(str(key or "")[1:])
    if s is None:
        return None
    f = s.get("f") or ""
    at = d["north"].get(",".join(str(round(v)) for v in xyz)) or [None]
    return dict(s, key=key, north=at[0], at=at[1:], faction=NAMES.get(f, f), hostile=f in HOSTILE,
                guns={str(t[0]): d["guns"].get(str(t[0])) for t in s["t"]}, **_drawn(s))


def _drawn(s):
    lib = plans()
    inside = buildings(s, lib["floors"])
    return {"in": inside, "tiles": {q[0]: lib["tiles"][q[0]] for q in s["x"] if q[0] in lib["tiles"]},
            "floors": {b["t"]: [{k: v for k, v in f.items() if k != "f"} for f in lib["floors"][b["t"]]["f"]] for b in inside}}
