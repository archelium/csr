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
"""
import gzip
import json
import os
import threading

FILE = "sc_sites.json.gz"
#: factions whose sites the game fills with fighters. At all the others guards and workers appear
HOSTILE = frozenset(("FirstLegion", "Criminal", "Moraine", "ShatteredBlade"))
NAMES = {"FirstLegion": "First Legion", "ShatteredBlade": "Shattered Blade", "PeoplesAlliance": "People's Alliance", "Criminal": "Outlaws",
         "Civilian": "Civilians"}
_DATA = {}
_LOCK = threading.Lock()


def load(path=None):
    with _LOCK:
        if not _DATA:
            try:
                with gzip.open(path or os.path.join(os.path.dirname(os.path.abspath(__file__)), FILE), "rt", encoding="utf-8") as fh:
                    _DATA.update(json.load(fh))
            except (OSError, ValueError):
                _DATA.update(guns={}, north={}, sites={})
        return _DATA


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
                guns={str(t[0]): d["guns"].get(str(t[0])) for t in s["t"]})
