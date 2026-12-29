"""The place a squad member is at, by name: the system and at most two places, "stanton", "microTech", "New Babbage".

It comes from the telemetry's location, no r_displayinfo needed. Only names of Kestrel's own star map go out and are taken in, so
nothing else can get into a message: no hangar, no ship, no player's name."""
import json
import re

import sc_slate

_MAP = {}
SYSTEMS = ("stanton", "pyro", "nyx")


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
