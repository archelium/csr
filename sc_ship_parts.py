"""What the game's log and the telemetry say about the parts of your own ships. Data only.

Three sources:
  save   <Loadout Save Entries>: a change saved in the hangar's loadout manager, 5.0 and later. Ship number, part, slot.
  list   the errors a ship's parts write when it unloads: part and number. Now and then, sometimes the whole ship.
  guns   telemetry: the guns your seat fires, with their numbers, and the seat's number.

PartsLog reads one Game.log and gives what sc_stats keeps per session as "parts":
  own    [ship number]: the ships your terminals brought out or your saves name
  cls    {number: ship class}
  saves  [[stamp, ship number, [["+" or "-", part, its number, the number it hangs on, slot]]]]
  raw    [[part number, part class]], of any ship around, at: the stamp of the last one

A ship's parts get their numbers in one go, in the order of sc_spawn.json.gz (tools/build_spawn.py). The number of a part minus
the ship's leads to its slot. The player's own parts in between shift that, so only a place that is the single one possible or
clearly the closest counts. Everything else is "open": seen, slot not known. Nothing is filled in from stock here.

A ship has its number until it is brought out anew, after a claim for example. The loadout goes along, seen twice (Dec 2026)."""
import bisect
import gzip
import itertools
import json
import os
import re
from datetime import datetime, timezone

MARKS = ("EntityId", "GetPortFromId", "<Failed attachment>", "Loadout Save Entries", "granted control token for '", "starmap route data", "Vehicle Control Flow", "OnOwnerRemoved")
OWN_RE = re.compile(r"SetVehicleSpawn(?:ing|ed)Informations - VehicleEntityId: \[(\d{6,})\]")
SAVE_RE = re.compile(r"<Loadout Save Entries> The loadout save of entity (\d+) ")
ITEM_RE = re.compile(r"^<[^>]*>\s+(Attach|Detach) EntityId\[(\d+)\], EntityClass\[([A-Za-z0-9_\-.]+)\], Parent\[(\d+)\], Port\[([A-Za-z0-9_$\-. ]+)\]")
NAME_RE = re.compile(r"([A-Za-z][A-Za-z0-9_\-]*)_(\d{9,})(?!\d)")
SEAT_RE = re.compile(r"granted control token for '([A-Za-z][A-Za-z0-9_]+?)_(\d{6,})'")
MOST = 3000                 # parts kept from one log
REACH = 1500                # no ship has more parts than this
FITTED = ("gun", "utility", "rack", "shield", "power", "cooler", "quantum", "radar", "life", "module")


class PartsLog:
    def __init__(self):
        self.own, self.cls, self.saves, self.raw, self.at, self._open = [], {}, [], {}, None, None

    def feed(self, line, stamp):
        if "EntityClass[" in line and self._open is not None:
            m = ITEM_RE.search(line)
            if m:
                how, item, part, parent, port = m.groups()
                self._open.append(["+" if how == "Attach" else "-", part, int(item), int(parent), port])
                return
        if "<Loadout Save Entries>" in line:
            m = SAVE_RE.search(line)
            self._open = [] if m else None
            if m:
                self._mine(m[1])
                self.saves.append([stamp, int(m[1]), self._open])
        elif "VehicleEntityId" in line:
            m = OWN_RE.search(line)
            if m:
                self._mine(m[1])
        elif "granted control token for '" in line:
            m = SEAT_RE.search(line)
            if m:
                self.cls[int(m[2])] = m[1]
        elif "starmap route data" in line or "Vehicle Control Flow" in line or "OnOwnerRemoved" in line:
            if len(self.cls) < len(self.own) or any(n not in self.cls for n in self.own):
                for name, n in NAME_RE.findall(line):
                    if int(n) in self.own:
                        self.cls.setdefault(int(n), name)
        elif "GetPortFromId>" in line or "<Failed attachment>" in line:
            for name, n in NAME_RE.findall(line):
                if len(self.raw) < MOST:
                    self.raw[int(n)] = name
                    self.at = stamp

    def _mine(self, n):
        if int(n) not in self.own:
            self.own.append(int(n))

    def result(self):
        """None when the log says nothing."""
        out = {"own": self.own, "saves": [s for s in self.saves if s[2]], "raw": sorted([n, c] for n, c in self.raw.items())}
        if not any(out.values()):
            return None
        if out["raw"]:
            out["at"] = self.at
        out["cls"] = {str(n): c for n, c in self.cls.items()}
        return {k: v for k, v in out.items() if v}


class Guns:
    """The guns of each seat you took, from a recording. Rows [seconds, ship class, number of the seat, [gun_number, ...]], once each.
    Seat and guns don't change in the same message, so both have to stand still for a moment."""
    KEYS = ("actor.state.seat_name", "vehicle.state.class_name", "weapons.weapons[")
    HOLD_S = 3

    def __init__(self):
        self.rows, self._now, self._t, self._done = [], None, 0.0, set()

    def step(self, t, state):
        m = NAME_RE.fullmatch(str(state.get(self.KEYS[0]) or ""))
        c = state.get(self.KEYS[1])
        now = None
        if m and c:
            names = sorted(str(v) for k, v in state.items() if k.startswith(self.KEYS[2]) and k.endswith("].name") and NAME_RE.fullmatch(str(v)))
            now = (str(c), int(m[2]), tuple(names)) if names else None
        if now != self._now:
            self._now, self._t = now, t
        elif now and now not in self._done and t - self._t >= self.HOLD_S:
            self._done.add(now)
            self.rows.append([round(self._t, 1), now[0], now[1], list(now[2])])


def local(stamp):
    """The log's UTC stamp as the time on this PC, like the recordings have it."""
    try:
        return datetime.fromisoformat(str(stamp)[:19]).replace(tzinfo=timezone.utc).astimezone().replace(tzinfo=None).isoformat(timespec="seconds")
    except (ValueError, OSError, OverflowError):
        return ""


# ---- numbers to slots
_SPAWN = None


def spawn(path=None):
    """{ship class: [[slot path, part class]]} in the order of the numbers."""
    global _SPAWN
    if path is None and _SPAWN is not None:
        return _SPAWN
    try:
        with gzip.open(path or os.path.join(os.path.dirname(os.path.abspath(__file__)), "sc_spawn.json.gz"), "rt", encoding="utf-8") as fh:
            d = json.load(fh)["ships"]
    except (OSError, ValueError, KeyError):
        d = {}
    if path is None:
        _SPAWN = d
    return d


def rising(pairs):
    """The longest run of (number, place) in which both rise."""
    best = []
    for i, a in enumerate(pairs):
        best.append(max((best[j] for j in range(i) if pairs[j][0] < a[0] and pairs[j][1] < a[1]), key=len, default=[]) + [a])
    return max(best, key=len, default=[])


def place(anchors, wanted):
    """The places of parts that are alike. anchors: rising [(number, place)] of parts whose place is sure, wanted: [(number, [places it could
    be in])]. [place or None]. A place is given when nothing else is possible, or when every other way to spread them is far worse."""
    wanted = sorted(wanted)
    rooms = []
    for n, cands in wanted:
        lo = max((a for a in anchors if a[0] < n), default=(None, 0))
        hi = min((a for a in anchors if a[0] > n), default=(None, 10 ** 9))
        rooms.append((lo, hi, [p for p in cands if lo[1] < p < hi[1]]))
    if any(not r[2] for r in rooms):
        return [r[2][0] if len(r[2]) == 1 else None for r in rooms]
    size = 1
    for r in rooms:
        size *= len(r[2])
    if size > 20000:
        return [None] * len(wanted)

    def cost(way):
        t = 0
        for (n, _), (lo, hi, _), p in zip(wanted, rooms, way):
            near = [abs((n - p) - (a[0] - a[1])) for a in (lo, hi) if a[0] is not None]
            t += min(near) if near else 0
        return t + sum(abs((b[0] - a[0]) - (y - x)) for (a, x), (b, y) in zip(zip(wanted, way), list(zip(wanted, way))[1:]))
    ways = sorted((cost(w), w) for w in itertools.product(*(r[2] for r in rooms)) if all(x < y for x, y in zip(w, w[1:])))
    if not ways:
        return [None] * len(wanted)
    if len(ways) == 1 or ways[0][0] * 3 + 5 < ways[1][0]:
        return list(ways[0][1])
    return [None] * len(wanted)


class Ships:
    """Everything known about your ships, from the sessions and recordings of one account."""

    def __init__(self, specs, order=None):
        self.specs, self.order = specs, spawn() if order is None else order
        self.of = specs["of"]

    def kind(self, cls):
        row = self.of.get(cls.lower())
        return self.specs["specs"][row[0]]["k"] if row else ""

    def size(self, cls):
        row = self.of.get(cls.lower())
        return self.specs["specs"][row[0]].get("s") if row else None

    def _ship(self, cls):
        c = (cls or "").lower()
        return (self.specs.get("also") or {}).get(c, c)

    def read(self, sessions, recordings=()):
        """[{n: number, of: ship class, at: last seen, slots: {slot: [part or "", day, source]}, open: [[part, day, source]], paint: [tag, day]}],
        the oldest first. Only ships with something known."""
        own, cls, saves, raw, guns = set(), {}, {}, {}, {}
        for s in sessions:
            p = s.get("parts") or {}
            own.update(p.get("own") or ())
            cls.update({int(n): c for n, c in (p.get("cls") or {}).items()})
            for x in p.get("saves") or ():
                saves.setdefault(x[1], []).append([local(x[0]), *x[1:]])
        for r in recordings:
            for x in r.get("guns") or ():
                cls.setdefault(-x[2], x[1])
        nums = sorted(own)

        def mine(n, reach=REACH):
            i = bisect.bisect_right(nums, n) - 1
            return nums[i] if i >= 0 and 0 < n - nums[i] < reach else None
        for s in sessions:
            p = s.get("parts") or {}
            for n, c in p.get("raw") or ():
                k = mine(n)
                if k:
                    raw.setdefault(k, {}).setdefault(local(p.get("at")), {})[n - k] = c.lower()
                elif n in own:
                    cls.setdefault(n, c)
        for r in recordings:
            for day, c, seat, names in r.get("guns") or ():
                k = mine(seat)
                if k and self._ship(cls.get(k) or c) == self._ship(c):
                    cls.setdefault(k, c)
                    guns.setdefault(k, []).append((day, names))
        out = []
        for n in nums:
            c = self._ship(cls.get(n))
            if c in self.specs["ships"] and c in self.order and (n in saves or n in raw or n in guns):
                x = self.one(n, c, sorted(saves.get(n, ()), key=lambda s: s[0] or ""), raw.get(n, {}), guns.get(n, []))
                if x["slots"] or x["open"] or x["paint"]:
                    out.append(x)
        return sorted(out, key=lambda x: x["at"])

    def one(self, n, cls, saves, raw, guns):
        order, ship = self.order[cls], self.specs["ships"][cls]
        at = {p.lower(): i + 1 for i, (p, _) in enumerate(order)}
        ids = {p[0].lower(): p[0] for p in ship["load"]}
        ids.update({m[0].lower(): m[0] for m in ship.get("mods", ())})
        facts, open_, paint, last = {}, {}, None, ""

        def fact(path, part, stamp, how):
            nonlocal last
            last = max(last, stamp or "")
            s = ids.get(path.lower())
            if s and (s not in facts or facts[s][3] <= (stamp or "")):
                facts[s] = [part, (stamp or "")[:10], how, stamp or ""]
        # what is sure: parts there is only one of, and the numbers of parts a save took out of a slot of the ship itself
        times, sure = {}, set()
        for _, c in order:
            times[c] = times.get(c, 0) + 1
        for parts in raw.values():
            for off, c in parts.items():
                if times.get(c) == 1 and self.kind(c) not in FITTED:
                    sure.add((off, next(i + 1 for i, (_, k) in enumerate(order) if k == c)))
        for _, _, items in saves:
            for sign, _c, item, parent, port in items:
                if sign == "-" and parent == n and 0 < item - n < REACH and port.lower() in at:
                    sure.add((item - n, at[port.lower()]))
        anchors = rising(sorted(sure))
        slots = [(i + 1, p, self.kind(c), self.size(c)) for i, (p, c) in enumerate(order)]

        def spread(parts):
            """{number: path} of [(number, class)], alike ones together."""
            groups, got = {}, {}
            for off, c in parts:
                groups.setdefault((self.kind(c), self.size(c)), []).append(off)
            for (k, size), offs in groups.items():
                cands = [i for i, p, k2, s2 in slots if k2 == k and (s2 == size or k == "module") and p.lower() in ids]
                offs = sorted(set(offs))
                for off, i in zip(offs, place(anchors, [(o, cands) for o in offs])):
                    got[off] = order[i - 1][0] if i else None
            return got
        for stamp, parts in raw.items():
            last = max(last, stamp)
            fit = [(o, c) for o, c in parts.items() if self.kind(c) in FITTED]
            got = spread(fit)
            for o, c in fit:
                if got[o]:
                    fact(got[o], c, stamp, "list")
                else:
                    open_[o] = [c, stamp[:10], "list"]
            for o, c in parts.items():
                if c.startswith("paint_"):
                    paint = [c, stamp[:10], stamp]
        for day, names in sorted(guns, key=lambda g: g[0] or ""):
            last = max(last, day or "")
            seen = [(int(m[2]) - n, m[1].lower()) for m in map(NAME_RE.fullmatch, names) if m and self.kind(m[1])]
            inside = [(o, c) for o, c in seen if 0 < o < REACH]
            got = spread(inside)
            for o, c in inside:
                if got.get(o):
                    fact(got[o], c, day, "guns")
                else:
                    open_.setdefault(o, [c, (day or "")[:10], "guns"])
        where = {}                              # number of a part a save put in -> its slot
        for stamp, _, items in saves:
            nested = sorted({p for _, _, _, p, _ in items if p != n and p not in where and 0 < p - n < REACH})
            ports = {p: next(x[4] for x in items if x[3] == p) for p in nested}
            for port in set(ports.values()):
                P = [p for p in nested if ports[p] == port]
                sizes = {p: self.size(next(x[1] for x in items if x[3] == p)) for p in P}
                hosts = {p: [i for i, path, _, _ in slots if (path + "/" + port).lower() in at and (sizes[p] is None or self.size(order[at[(path + "/" + port).lower()] - 1][1]) == sizes[p])] for p in P}
                for p, i in zip(P, place(anchors, [(p - n, hosts[p]) for p in P])):
                    if i:
                        where[p] = order[i - 1][0]
            for sign, c, item, parent, port in sorted(items, key=lambda x: x[0], reverse=True):       # "-" before "+"
                path = port if parent == n else where[parent] + "/" + port if parent in where else None
                if c.lower().startswith("paint_") or port.lower() == "hardpoint_paint":
                    paint = [c if sign == "+" else "", (stamp or "")[:10], stamp or ""] if not paint or paint[2] <= (stamp or "") else paint
                    last = max(last, stamp or "")
                    continue
                if path is None:
                    last = max(last, stamp or "")
                    if self.kind(c) in FITTED and sign == "+":
                        open_[item] = [c.lower(), (stamp or "")[:10], "save"]
                    continue
                if sign == "-":
                    where.pop(item, None)
                    fact(path, "", stamp, "save")
                    if not any(x[0] == "+" and x[3] == parent and x[4] == port for x in items):
                        continue
                else:
                    where[item] = path
                    fact(path, c.lower(), stamp, "save")
        seen = {f[0] for f in facts.values()}
        left = [x for x in open_.values() if x[0] not in seen or x[2] != "guns"]
        return {"n": n, "of": cls, "at": last, "slots": {s: f[:3] for s, f in sorted(facts.items())}, "open": sorted(left), "paint": paint and paint[:2]}
