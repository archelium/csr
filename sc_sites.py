"""What the game files say about a site of Nyx I: turrets, watchtowers, landing pads, spawns, doors and what is inside.

sc_sites.json.gz, written by tools/build_sites.py: {"guns": {turret size: [damage, shots a minute, reach m, health]},
"north": {"x,y,z": [north on the plan in degrees, anticlockwise from right, and where the site stands: its zero in the planet's
turning frame in metres, then how it is turned as a quaternion w, x, y, z]}, "sites": {picture number: site}}. A site goes with
its layout, the number is the one of sc_poi_made.py. Its places are metres on the site plan, x right and y up from the
middle, then the height over the site's zero:

  p [width, height, turned by, middle x, middle y]   t [[size, x, y, h]]   w watchtowers   l landing pads [[x, y, size]]
  k keycard doors   d other doors   a ladders   m terminals   g safes   e elevator stops   n rooms [[name, x, y, h]]
  s [[x, y, h, {who: how many}, with a keycard]]   b [[name, x, y]]   c {what: how many}   f faction
  q {difficulty: {who: how many}} what the spawn lists hold at once, "Social" where no fighters are   d2 [seconds until the next one comes]
  x tiles and h buildings the plan is put together from [[name, x, y, h, turned by]]

sc_site_plans.json.gz says where the slice pictures lie (kind "slice" of the packs): {"tiles": {name: [left, top, width, height]},
"floors": {building: {"box": [left, top, right, bottom] in decimetres, "f": [{n name, z and hi its height, p like a tile's, f the
floor's outline in decimetres}]}}, "pads": {landing pad: [width, length of its free flat part]}}. Metres in the piece's own frame, y down. The picture of a floor is called building-number.

sc_inside.json.gz, written by tools/build_inside.py: the same for stations, contested zones and facilities, whose interiors the files keep
whole. {"places": {body or system: {"x,y,z": [area]}}, "areas": {area: {name, hostile, all: where the picture of all levels lies, f: its
levels like the floors above, lowest first, o: the one to open with, and the lists of a site}}}. More lists: r fuse doors, u fuses, v [[name, x, y, h]] keycards and
compboards. Which way they lie is not proven, so there is no north and no position of yours on them.

sc_outposts.json.gz, written by tools/build_outposts.py: outposts on the planets and moons of Stanton and Pyro in the shape of the first two files. {"sites":
{body: {"x,y,z": site with its north and at}}, "tiles", "floors"}. Their pictures are a kind of their own, "outpost". hostile: people shoot at you there.
"""
import gzip
import json
import math
import os
import re
import threading

FILE = "sc_sites.json.gz"
PLANS = "sc_site_plans.json.gz"
INSIDE = "sc_inside.json.gz"
OUTPOSTS = "sc_outposts.json.gz"
#: factions whose sites the game fills with fighters. At all the others guards and workers appear
HOSTILE = frozenset(("FirstLegion", "Criminal", "Moraine", "ShatteredBlade"))
NAMES = {"FirstLegion": "First Legion", "ShatteredBlade": "Shattered Blade", "PeoplesAlliance": "People's Alliance", "Criminal": "Outlaws",
         "Civilian": "Civilians"}
#: what a building is called when the game shows no name over it
KIND = {"command": "Command Building", "logistics": "Logistics", "generic": "Side Building", "habitation": "Housing", "storage": "Storage",
        "maintenance": "Maintenance", "guildhall": "Guild Hall", "bridge": "Bridge"}
_DATA = {}
_LIB = {}
_IN = {}
_OUT = {}
#: the only body whose sites are in the first file
BODY = "Nyx I"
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
    return _read(_LIB, PLANS, {"tiles": {}, "floors": {}, "pads": {}})


def insides():
    return _read(_IN, INSIDE, {"areas": {}, "places": {}})


def outposts():
    return _read(_OUT, OUTPOSTS, {"sites": {}, "tiles": {}, "floors": {}})


def outpost_of(body, xyz):
    """The outpost at xyz (metres) on a body, None without a plan."""
    return outposts()["sites"].get(body, {}).get(",".join(str(round(v)) for v in xyz))


def outpost(body, xyz):
    """The plan of an outpost in the shape of site(), None without one."""
    s = outpost_of(body, xyz)
    if s is None:
        return None
    return dict(s, c={**s.get("c", {}), **({} if not s["d"] else {"auto": len(s["d"])}), **({} if not s["a"] else {"ladder": len(s["a"])}), **({} if not s["m"] else {"term": len(s["m"])}),
                      **({} if not s["g"] else {"safe": len(s["g"])}), **({} if not s["k"] else {"chip": len(s["k"])})},
                key="", faction="", hostile=bool(s.get("hostile")), guns={str(t[0]): load()["guns"].get(str(t[0])) for t in s["t"]}, **_drawn(s, outposts()))


def inside_of(where, xyz):
    """The areas of the place at xyz (metres) on a body or in a system, [] without a plan."""
    return insides()["places"].get(where, {}).get(",".join(str(round(v)) for v in xyz), [])


#: metres between two areas on the sheet
GAP = 40
_LISTS = {"t": 1, "n": 1, "v": 1}


def inside(where, xyz):
    """The plan of a place's interiors in the shape of site(): every area side by side on one sheet. None without one."""
    lib, mine = insides()["areas"], inside_of(where, xyz)
    if not mine:
        return None
    wide = sum(lib[a]["all"][2] for a in mine) + GAP * (len(mine) - 1)
    high = max(lib[a]["all"][3] for a in mine)
    out = {k: [] for k in "twldkamgensxhbruv"}
    out.update(p=[round(wide + 4, 1), round(high + 4, 1), 0, 0, 0], c={}, tiles={}, floors={}, guns={}, key="", north=None, at=[], faction="",
               hostile=any(lib[a]["hostile"] for a in mine), inn=1)
    out["in"], left = [], -wide / 2
    for a in mine:
        d = lib[a]
        x, y, w, h = d["all"]
        ox, oy = round(left - x, 2), round(y + h / 2, 2)
        left += w + GAP
        name = "in-" + a
        out["x"].append([name, ox, oy, 0, 0])
        out["h"].append([name, ox, oy, 0, 0])
        out["tiles"][name] = d["all"]
        out["floors"][name] = d["f"]
        out["in"].append({"t": name, "x": ox, "y": oy, "h": 0, "a": 0, "mid": [round(ox + x + w / 2, 1), round(oy - y - h / 2, 1)], "w": w, "l": h, "size": [w, h], "name": d["name"], "m": d["o"]})
        for k in "tdkamgensruv":
            i = _LISTS.get(k, 0)
            out[k] += [[*q[:i], round(q[i] + ox, 1), round(q[i + 1] + oy, 1), *q[i + 2:]] for q in d.get(k, ())]
    out["b"] = [[b["name"], *b["mid"]] for b in out["in"]]
    return out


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


#: metres around the outermost turret, watchtower or corner of a plan where Kestrel shows it
AROUND = 200
_SPOTS = []


def spots():
    """[(number, name, picture, (x, y, z) in metres, reach in metres)] of every site, the number is its row on Nyx I."""
    if not _SPOTS:
        import sc_poi_data
        import sc_poi_made
        keys, at, d = sc_poi_made.rows(sc_poi_data), 0, load()
        for body, rows in sc_poi_data.PLACES.items():
            for i, r in enumerate(rows):
                k = keys[at + i] if keys else ""
                s = d["sites"].get(k[1:]) if k and body == BODY else None
                if s and ",".join(str(round(v)) for v in r[3:6]) in d["north"]:
                    far = max([math.hypot(*s["p"][:2]) / 2] + [math.hypot(t[1], t[2]) for t in s["t"]] + [math.hypot(w[0], w[1]) for w in s["w"]])
                    _SPOTS.append((i, r[0], k, tuple(r[3:6]), min(1400, far + AROUND)))
            at += len(rows)
    return _SPOTS


#: numbers of the outposts start here
OUTER = 50000
_OUTER = {}


def _around(body):
    """spots() of any body"""
    if body == BODY:
        return spots()
    if not _OUTER:
        import sc_poi_data
        n = OUTER
        for b, rows in sc_poi_data.PLACES.items():
            got = _OUTER[b] = []
            for r in rows:
                n += 1
                s = outpost_of(b, r[3:6])
                if s:
                    got.append((n, r[0], "", tuple(r[3:6]), min(1400, math.hypot(*s["p"][:2]) / 2 + math.hypot(*s["p"][3:5]) + AROUND)))
    return _OUTER.get(body, ())


def near(body, x, y, z):
    """The site you are at, {"i", "n"}, from a position in km from the planet's middle. None away from all of them."""
    got = min(((math.dist(p, (x * 1000, y * 1000, z * 1000)) - far, i, n) for i, n, _, p, far in _around(body)), default=(1, 0, ""))
    return {"i": got[1], "n": got[2]} if got[0] <= 0 else None


CLOSE_M = 5000              # sites offered by hand


def close(body, x, y, z, room=0):
    """[{"i", "n", "m": metres to its edge}] of the sites round a place, nearest first, three at most. room: metres the place can be off."""
    got = sorted((max(0, math.dist(p, (x * 1000, y * 1000, z * 1000)) - far), i, n) for i, n, _, p, far in _around(body))
    return [{"i": i, "n": n, "m": round(m)} for m, i, n in got[:3] if m <= CLOSE_M + room]


class Hold:
    """The site you are at, kept while the screen can't be read. In a fight a minute without a reading is normal, and the map must
    not go for it. It ends with a position outside, twice in a row, or when you can't be there any longer: another server, a
    respawn, a ship that has flown far enough."""

    FOOT_S, SEAT_S = 1200, 60       # without any reading
    ROOM = 100                      # metres past the edge before you count as gone
    ROUGH = 1500                    # a reading in whole kilometres is off by less than this

    def __init__(self):
        self.at = self.key = self.seen = self.last = None
        self.out = self.flown = 0
        self.spot = None            # (body, (x, y, z) in km, metres it can be off) of the last reading

    def drop(self):
        self.at, self.out, self.flown = None, 0, 0

    def step(self, now, shard, foot, speed, exact=None, rough=None, dead=None, keep=False):
        """foot: on foot, speed: m/s in a seat, None when it isn't sent. exact, rough: {"x", "y", "z" in km, "body", "t", "err"} of this
        server or None. dead: when you last died. keep: exact was typed and still holds (sc_where.Kept), it has no time limit. Returns ({"i", "n"} or None, close())."""
        if shard != self.key:
            self.drop()
            self.key, self.seen, self.spot = shard, None, None
        dt, self.last = min(5, max(0, now - (self.last or now))), now
        if not foot and speed:
            self.flown += speed * dt
        for r, room in ((exact, 0), (rough, rough and min(self.ROUGH, 1500 * (rough.get("err") or 1)))):
            if not r or self.seen is not None and r["t"] <= self.seen or now - r["t"] > self.SEAT_S and not (keep and r is exact):
                continue
            self.seen, at = r["t"], (r["x"], r["y"], r["z"])
            self.spot, self.flown = (r["body"], at, room), 0
            here = near(r["body"], *at) if not room else None
            if here:
                self.at, self.out = here, 0
            elif self.at:
                still = any(c["i"] == self.at["i"] and c["m"] <= self.ROOM + room for c in close(r["body"], *at))
                self.out = 0 if still else self.out + 1
                if self.out >= 2:
                    self.drop()
        if self.at and self.seen is not None:
            quiet = now - self.seen
            if quiet > (self.FOOT_S if foot else self.SEAT_S) and not keep or not foot and self.flown > 2500 or dead and self.seen < dead < now - 20:
                self.drop()
        return self.at, close(self.spot[0], *self.spot[1], self.spot[2]) if self.spot and (keep or now - self.seen < self.FOOT_S) and self.flown < 20000 else []


#: numbers of the places with a plan of their insides start here
INNER = 100000
#: metres around a place in space, and on a planet, that count as there
REACH = (15000, 1200)
_INNER = []


def inner_spots():
    """[(number, name, body or None, system, (x, y, z) in metres)] of every place with a plan of its insides."""
    if not _INNER:
        import sc_poi_data
        rows = [(r, b, sc_poi_data.BODIES[b]["sys"]) for b, L in sc_poi_data.PLACES.items() for r in L] + [(r, None, s) for s, L in sc_poi_data.SPACE.items() for r in L]
        _INNER.extend((INNER + i, r[0], b, s, tuple(r[3:6])) for i, (r, b, s) in enumerate(rows) if inside_of(b or s, r[3:6]))
    return _INNER


def near_inside(body=None, at=None, system=None, name=None):
    """The place with a plan of its insides you are at: from a position in km from a body's middle, or in km in a system, or by the name the
    log has for it when every place called that has the same plan. {"i", "n", "m": metres}, None away from all of them."""
    got = None
    if at:
        far = min(((math.dist(p, [v * 1000 for v in at]), i, n) for i, n, b, s, p in inner_spots() if (b == body if body else b is None and system in (None, s))), default=None)
        got = far[1:] + (round(far[0]),) if far and far[0] <= REACH[bool(body)] else None
    elif name:
        short = lambda n: n.lower() == "station" or re.sub(r"\s*station$", "", n.lower())
        hits = [(i, n, tuple(inside_of(b or s, p))) for i, n, b, s, p in inner_spots() if short(n) == short(name) and system in (None, s)]
        got = (*hits[0][:2], 0) if len({h[2] for h in hits}) == 1 else None       # many are called alike: fine when they are built alike
    return {"i": got[0], "n": got[1], "m": got[2]} if got else None


def live(i):
    """What Kestrel draws of a site, with each floor's outline to tell the floors apart. None for an unknown number."""
    if i >= INNER:
        s = next((q for q in inner_spots() if q[0] == i), None)
        d = inside(s[2] or s[3], s[4]) if s else None
        return d and {**{k: v for k, v in d.items() if k not in ("w", "c", "guns", "key", "in", "q", "d2", "pads")}, "name": s[1], "areas": [b["name"] for b in d["in"]], "first": [b["m"] for b in d["in"]]}
    body = BODY
    if i >= OUTER:
        _around("")
        body = next((b for b, L in _OUTER.items() if any(q[0] == i for q in L)), "")
    s = next((q for q in _around(body) if q[0] == i), None)
    if s is None:
        return None
    d = site(s[2], s[3]) if body == BODY else outpost(body, s[3])
    floors = (plans() if body == BODY else outposts())["floors"]
    d.update(name=s[1], body=body, floors={t: floors[t]["f"] for t in d["floors"]})
    return {k: v for k, v in d.items() if k not in ("w", "c", "guns", "key", "in", "q", "d2", "pads")}


def site(key, xyz):
    """Everything the site page draws, None without data."""
    d = load()
    s = d["sites"].get(str(key or "")[1:])
    if s is None:
        return None
    f = s.get("f") or ""
    at = d["north"].get(",".join(str(round(v)) for v in xyz)) or [None]
    s = dict(s, c={**s["c"], **{k: n for k, n in (("cover", sum("_cover_" in q[0] for q in s["x"])),) if n}})
    return dict(s, key=key, north=at[0], at=at[1:], faction=NAMES.get(f, f), hostile=f in HOSTILE,
                guns={str(t[0]): d["guns"].get(str(t[0])) for t in s["t"]}, **_drawn(s))


def _drawn(s, lib=None):
    lib = lib or plans()
    inside = buildings(s, lib["floors"])
    pads = {}
    for q in s["x"]:
        if q[0] in lib.get("pads", ()):
            pads[tuple(lib["pads"][q[0]])] = pads.get(tuple(lib["pads"][q[0]]), 0) + 1
    return {"in": inside, "pads": [[*map(round, p), n] for p, n in sorted(pads.items(), reverse=True)], "tiles": {q[0]: lib["tiles"][q[0]] for q in s["x"] if q[0] in lib["tiles"]},
            "floors": {b["t"]: [{k: v for k, v in f.items() if k != "f"} for f in lib["floors"][b["t"]]["f"]] for b in inside}}
