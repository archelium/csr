"""Where a squad member is when no body's ground says it: by name, the system and at most two places, "stanton", "microTech", "New Babbage",
and in space as a position in the system.

The names come from the telemetry's location, no r_displayinfo needed. Only names of Kestrel's own star map go out and are taken in, so
nothing else can get into a message: no hangar, no ship, no player's name."""
import json
import math
import re

import sc_slate

_MAP = {}
SYSTEMS = ("stanton", "pyro", "nyx")
SPACE_S = 600           # an older position isn't sent any more
MOST_GM = 200           # no place of a system is that far out


def places():
    """{system: {name: (kind, parent, x, y in Gm)}} of the star map."""
    if not _MAP:
        for sys, rows in json.loads(re.search(r"^const STARMAP=(\{.*?\});$", sc_slate.SLATE_JS, re.M).group(1)).items():
            _MAP[sys] = {r[0]: tuple(r[1:5]) for r in rows if r[1] != "star"}
    return _MAP


def system_of(snapshot):
    """"stanton", "pyro" or "nyx" out of the location, None without one."""
    rows = ((((snapshot or {}).get("actor") or {}).get("state") or {}).get("location") or {}).get("hierarchy") or []
    first = str((rows[0] or {}).get("id") or "").lower() if isinstance(rows, list) and rows and isinstance(rows[0], dict) else ""
    return next((s for s in SYSTEMS if first == s + "solarsystem"), None)


def place_of(snapshot):
    """[system, place, ...], widest first. In space only the system. None without a location."""
    sys = system_of(snapshot)
    if not sys:
        return None
    rows = snapshot["actor"]["state"]["location"]["hierarchy"][1:]
    names = [h.get("display_name") for h in rows if isinstance(h, dict)]
    return [sys, *[n for n in names if isinstance(n, str) and n in places()[sys]][-2:]]


def read_place(v):
    """The same out of a message, None for anything that isn't on the star map."""
    if isinstance(v, list) and 1 <= len(v) <= 3 and v[0] in SYSTEMS and all(isinstance(n, str) and n in places()[v[0]] for n in v[1:]):
        return list(v)
    return None


def left(ground, place, now):
    """The place's name says you are no longer on the body of this older reading."""
    if not ground or now - ground["t"] <= 20 or not place or len(place) < 2:
        return False
    rows = places()[place[0]]
    around = {n for p in place[1:] for n in (p, rows[p][1])}
    return not around & {ground["body"], rows.get(ground["body"], ("", ""))[1]} - {""}


class Space:
    """Your last position in the system, never one out of the system you were in before."""

    def __init__(self):
        self.sys, self.since = None, 0

    def step(self, snapshot, pos, shard, now):
        """pos: sc_screen.Reader.pos. {"sys", "x", "y", "z" in Gm, "t"} or None."""
        sys = system_of(snapshot)
        if sys and sys != self.sys:
            self.sys, self.since = sys, now if self.sys else 0
        if not sys or not pos or pos.get("id") != shard or pos["t"] < self.since or now - pos["t"] > SPACE_S:
            return None
        return {"sys": sys, **{k: pos[k] for k in "xyz"}, "t": pos["t"]}


def write_space(s):
    """For the message. 1e-8 Gm is 10 m."""
    return [s["sys"], *(round(s[k], 8) for k in "xyz"), round(max(0, s.get("age") or 0), 1)]


def read_space(v):
    """{"sys", "at": (x, y, z), "age"}, None for anything odd."""
    if not isinstance(v, list) or len(v) != 5 or v[0] not in SYSTEMS or any(isinstance(n, bool) or not isinstance(n, (int, float)) for n in v[1:]):
        return None
    if not all(-MOST_GM <= n <= MOST_GM for n in v[1:4]) or not 0 <= v[4] < 1e6 or not math.isfinite(v[4]):
        return None
    return {"sys": v[0], "at": tuple(float(n) for n in v[1:4]), "age": float(v[4])}
