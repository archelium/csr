"""How long it takes from one stop of the Mission Plan to the next, over ground, through space and into another system,
and what is on board after each. No page code, no network.

Ground: the distance at SPEED. Jumps: d / v + v / a from the drive's file like Kestrel's NAV card (sc_slate_nav), which is
the flight in quantum alone. What comes around it was measured on 30 recordings, Nov 25 to Dec 28 2026, the middle of each:
73 s from take-off to the jump (61 times), 50 s from one jump to the next (81), 159 s from the end of a jump to the
landing (54). Without them a hop to a station in orbit costs 5 s, and the plan leaves a planet to come back later.
The time inside a gateway isn't known and not counted."""
import json
import math
import re

import sc_plan
import sc_slate_nav
import sc_slate_ships

SPEED = 1025                    # m/s over ground
OFF_S, NEXT_S, LAND_S = 73, 50, 159
TYPICAL = (250, 11)             # Mm/s and Mm/s2 of a middling drive, for a ship CSR doesn't know
USE = {1: .00498, 2: .02038, 3: .02832}         # SCU of quantum fuel per Gm by drive size, see sc_slate_nav
SCU_RE = re.compile(r"(\d+)\s*/\s*(\d+)\s*SCU of\s+(.+?)\s+to\b", re.I)
_QT = {}


def drive(cls):
    """{"v", "a", "fuel": % of the tank per Gm or None, "ship": name or None} of a ship class, its stock drive."""
    if not _QT:
        _QT.update(json.loads(sc_slate_nav.QT_DATA))
    ship = sc_slate_ships.ship_payload(cls)
    key = (ship or {}).get("class")
    qd = (((ship or {}).get("sys") or {}).get("qd") or [None])[0]
    d = _QT["drives"].get(qd[0]) if qd else None
    tank = next((v for k, v in _QT["tanks"].items() if k.lower() == str(key or "").lower()), None)
    return {"v": (d or TYPICAL)[0], "a": (d or TYPICAL)[1], "ship": (ship or {}).get("short") if d else None,
            "fuel": USE[qd[1]] / tank * 100 if d and tank and qd[1] in USE else None}


def jump_s(d, gm):
    """Seconds in quantum for so many Gm."""
    m = gm * 1000
    return m / d["v"] + d["v"] / d["a"] if m > d["v"] * d["v"] / d["a"] else 2 * math.sqrt(m / d["a"])


class Ways:
    """Times between places. cat: sc_plan.Catalog, cls: the ship's class."""

    def __init__(self, cat, cls=None):
        self.cat, self.drive = cat, drive(cls)
        self.gates = {(p["sys"], next((s for s, n in sc_plan.SYSTEMS.items() if p["name"].startswith(n)), None)): p
                      for p in cat.rows if p["body"] is None and p["name"].endswith("Gateway")}

    def up_km(self, p):
        return math.hypot(*p["xyz"]) / 1000 - self.cat.bodies[p["body"]]["r"]

    def ground(self, p):
        """Is the place on the ground, not in space or in orbit?"""
        return bool(p["body"]) and self.up_km(p) <= sc_plan.ORBIT_KM

    def zone(self, p):
        """What the list files a stop under: the body, or the space of its system."""
        return p["body"] if self.ground(p) else sc_plan.SYSTEMS.get(p["sys"], p["sys"]) + ", Space"

    def at(self, p):
        """Gm from the star."""
        c = self.cat.bodies[p["body"]].get("c") if p["body"] else (0, 0, 0)
        return [a + v / 1e9 for a, v in zip(c, p["xyz"])] if c else None

    def _gm(self, a, b):
        a, b = self.at(a), self.at(b)
        return math.dist(a, b) if a and b else None

    def leg(self, a, b):
        """{"km" over ground or None, "gm" in quantum or None, "s": seconds, "via": systems' gateway passed or None}.
        s is None when there is no way between them or a body's place isn't known."""
        if self.ground(a) and self.ground(b) and a["body"] == b["body"]:
            km = sc_plan.ground_km(a, b, self.cat.bodies[a["body"]]["r"])
            return {"km": km, "gm": None, "s": km * 1000 / SPEED, "via": None}
        if a["sys"] == b["sys"]:
            gm = self._gm(a, b)
            if gm is None:
                return {"km": None, "gm": None, "s": None, "via": None}
            return {"km": None, "gm": gm, "s": OFF_S + jump_s(self.drive, gm) + LAND_S if gm > 1e-6 else 0.0, "via": None}
        g, h = self.gates.get((a["sys"], b["sys"])), self.gates.get((b["sys"], a["sys"]))
        one, two = (self._gm(a, g), self._gm(h, b)) if g and h else (None, None)
        if one is None or two is None:
            return {"km": None, "gm": None, "s": None, "via": None}
        s = OFF_S + jump_s(self.drive, one) + NEXT_S + jump_s(self.drive, two) + LAND_S
        return {"km": None, "gm": one + two, "s": s, "via": g["name"]}

    def fuel(self, gm):
        """% of the tank for so many Gm, None when it isn't known."""
        return self.drive["fuel"] * gm if self.drive["fuel"] is not None and gm is not None else None


FAR_S = 1e6                     # an order never needs a way that doesn't exist when there is another


def order(stops, start, ways):
    """(best order, seconds between stops, seconds from the start, what comes before what). stops: sc_plan's."""
    before = sc_plan._pickups_before(stops)
    at = [s["place"] for s in stops]
    cost = lambda a, b: (lambda s: FAR_S if s is None else s)(ways.leg(a, b)["s"])
    d = [[0.0 if i == j else cost(a, b) for j, b in enumerate(at)] for i, a in enumerate(at)]
    first = [cost(start, p) if start else 0.0 for p in at]
    n = len(stops)
    return (sc_plan._best_exact if n <= sc_plan.EXACT_STOPS else sc_plan._best_search)(n, d, first, before) if n else [], d, first, before


# ---- cargo ---------------------------------------------------------------------------------
def _name(c):
    return " ".join(w if w.isupper() else w[:1].upper() + w[1:] for w in str(c or "").split())


def cargo(missions, stops, seq):
    """[{"un": [[SCU, goods, mission id]], "lo": [[SCU or None, goods, mission id]], "on": SCU on board afterwards, None when it can't be known}]
    in the order seq, None instead of a stop's entry when nothing in the plan is counted in SCU.
    The game names an amount with the delivery only. A pickup gets it from there when it is the only one of its goods."""
    due, picks = {}, {}
    for m in missions:
        for o in m["objectives"]:
            if o["state"] != "active" or o.get("optional"):
                continue
            hit = SCU_RE.search(o["text"] or "")
            if o["role"] == "deliver" and hit:
                k = (m["id"], sc_plan._cargo(o["text"]))
                due[k] = due.get(k, 0) + max(0, int(hit.group(2)) - int(hit.group(1)))
            elif o["role"] == "pickup":
                k = (m["id"], sc_plan._cargo(o["text"]))
                picks[k] = picks.get(k, 0) + 1
    if not due:
        return [None] * len(seq)

    def want(t):
        """Keys of the deliveries a pickup is for."""
        k = (t["mission"], t["cargo"])
        return [k] if k in due else [x for x in due if x[0] == t["mission"]] if not t["cargo"] else []
    waiting = {x for s in stops for t in s["tasks"] if t["role"] == "pickup" for x in want(t)}
    on, out = sum(v for k, v in due.items() if k not in waiting), []
    for i in seq:
        un, lo = [], []
        for t in stops[i]["tasks"]:
            hit = SCU_RE.search(t["text"] or "") if t["role"] == "deliver" else None
            if hit:
                n = max(0, int(hit.group(2)) - int(hit.group(1)))
                un.append([n, _name(hit.group(3)), t["mission"]])
                on = None if on is None else on - n
            elif t["role"] == "pickup":
                keys = want(t)
                n = sum(due[k] for k in keys) if keys and picks.get((t["mission"], t["cargo"])) == 1 else None
                lo.append([n, _name(t["cargo"] or (keys[0][1] if len(keys) == 1 else "") or "Cargo"), t["mission"]])
                on = None if on is None or n is None else on + n
        out.append({"un": un, "lo": lo, "on": on if on is None or on >= 0 else None})
    return out
