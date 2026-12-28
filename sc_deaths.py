"""Every death a Game.log shows, with what the log says about where.

DeathLog reads one log and gives what sc_stats keeps per session as "died", so a death outlives its log:
  [{sec, ship, zone, num, inv, ago, by, why, gear}], keys without a value are left out
sec counts from the first line. ship: the ship it happened in. zone: the zone the line names. num: the number of the
place you were at (from 4.8). inv, ago: the last place an inventory was opened at and the seconds since. gear: items lost.

What the logs show, 1,433 LIVE logs from Apr 2025 to Dec 2026, 853 deaths outside Arena Commander:
- "[ActorState] Dead" comes when you die in a ship that is destroyed, with the zone you end up in.
- "<Actor Death>" names the zone of every death up to 4.4, nothing since.
- About 30 s after any death the items of your body are listed in one burst. On foot it is the only trace.
- One death can write all three. Lines within SAME_S are one.

Where.of() makes a place of it: {level, name, sys, body, xyz, r}. level is place, region, body, space, last or none.
Only a place and a region have xyz, in metres from the body's middle (in space from the star), r is the region's
radius in km. "last" is where an inventory was opened before, it says little about the spot."""
import math
import re

import sc_ship_log

DEAD_RE = re.compile(r"<\[ActorState\] Dead>.*?Actor '([^']+)' \[\d+\] ejected from zone '([^']*)' \[\d+\] to zone '([^']*)'")
KILL_RE = re.compile(r"<Actor Death> CActor::Kill: '([^']+)' \[\d+\] in zone '([^']*)' killed by '([^']*)' \[\d+\] using '[^']*' \[Class [^\]]*\]"
                     r" with damage type '([^']*)'")
ITEM_RE = re.compile(r"Item '[A-Za-z0-9_]+?_(\d{6,}) - Class\(([^)]+)\)")
RULES_RE = re.compile(r'gamerules="([^"]+)"')
MARKS = ("<[ActorState] Dead>", "<Actor Death>", "Adding non kept item [CSCActorCorpseUtils", "<Update Inventory Location>",
         "<RequestLocationInventory>", 'gamerules="')
SAME_S = 90
BURST_S = 5
ID_RE = re.compile(r"_\d{6,}$")
SHIP_RE = re.compile(r"^(?:AEGS|ANVL|ARGO|BANU|CNOU|CRUS|DRAK|ESPR|GAMA|GLSN|GREY|GRIN|KRIG|MISC|MRAI|ORIG|RSI|TMBL|VNCL|XIAN|XNAA)_", re.I)


class DeathLog:
    def __init__(self):
        self.rows, self.bursts, self.seen = [], [], set()
        self.num = self.inv = self.inv_at = self.burst_at = None
        self.arena = False

    def _spot(self, stamp):
        return {"t": stamp, "num": self.num, "inv": self.inv, "inv_at": self.inv_at}

    def feed(self, line, stamp, secs):
        """secs(a, b): seconds from stamp a to stamp b, None for a bad one."""
        if "<Update Inventory Location>" in line:
            m = sc_ship_log.SPOT_RE.search(line)
            if m:
                self.num = m.group(2) if m.group(2) != "0" else None
        elif "<RequestLocationInventory>" in line:
            m = sc_ship_log.OPEN_RE.search(line)
            if m and not m.group(1).startswith("INVALID"):
                self.inv, self.inv_at = m.group(1), stamp
        elif 'gamerules="' in line:
            m = RULES_RE.search(line)
            if m:
                self.arena = m.group(1).startswith("EA_")
        elif self.arena:
            return
        elif "<[ActorState] Dead>" in line:
            m = DEAD_RE.search(line)
            if m:
                self.rows.append(dict(self._spot(stamp), kind="ship", who=m.group(1), ship=ID_RE.sub("", m.group(2)), zone=ID_RE.sub("", m.group(3))))
        elif "<Actor Death>" in line:
            m = KILL_RE.search(line)
            if m:
                zone = ID_RE.sub("", m.group(2))
                self.rows.append(dict(self._spot(stamp), kind="kill", who=m.group(1), by=m.group(3), why=m.group(4),
                                      **({"ship": zone} if SHIP_RE.match(zone) else {"zone": zone})))
        elif "Adding non kept item" in line:
            m = ITEM_RE.search(line)
            if m:
                gap = secs(self.burst_at, stamp) if self.burst_at else None
                if gap is None or not 0 <= gap <= BURST_S:
                    self.bursts.append(dict(self._spot(stamp), kind="body", items=[]))
                self.burst_at = stamp
                self.bursts[-1]["items"].append(m.groups())

    def result(self, first, me, own_ids, body_re, secs):
        """The deaths of the player `me`. own_ids: items they wore, a list of someone else's body holds other ones."""
        if first is None or first == "":
            return []
        me, rows, seen = (me or "").lower(), [], set()
        for r in self.rows:
            if me and r["who"].lower() == me:
                rows.append(dict(r))
        for b in self.bursts:
            ids = {i for i, _c in b["items"]}
            if sum(i in own_ids for i in ids) * 2 < len(ids) or ids <= seen:
                continue
            seen |= ids
            rows.append(dict({k: v for k, v in b.items() if k != "items"}, gear=sum(not body_re.match(c) for _i, c in b["items"])))
        out = []
        for r in rows:
            r["sec"] = secs(first, r.pop("t"))
            at = r.pop("inv_at")
            r["ago"] = None
            if at and r["sec"] is not None:
                r["ago"] = max(0, r["sec"] - (secs(first, at) or 0))
        for r in sorted((r for r in rows if r["sec"] is not None), key=lambda r: r["sec"]):
            r.pop("who", None)
            kind = r.pop("kind")
            if out and r["sec"] - out[-1]["sec"] < SAME_S and kind not in out[-1]["kind"]:
                out[-1]["kind"].append(kind)
                for k, v in r.items():      # another line of the same death adds what the first one lacks
                    if k in ("ship", "zone", "by", "why", "gear") and not out[-1].get(k):
                        out[-1][k] = v
                continue
            out.append(dict(r, kind=[kind]))
        for r in out:
            del r["kind"]
            r["sec"] = round(r["sec"])
            if r["ago"] is not None:
                r["ago"] = round(r["ago"])
            if not r.get("inv"):
                r["ago"] = None
            if r.get("by") and r["by"].lower() == me:
                r["by"] = "you"
        return [{k: v for k, v in r.items() if v is not None and v != ""} for r in out]


# ---- where ---------------------------------------------------------------------------------
_CITY = (("newbab", "New Babbage"), ("lorville", "Lorville"), ("area18", "Area18"), ("orison", "Orison"), ("grimhex", "GrimHEX"),
         ("levski", "Levski"))
_BELT = (("glaciemring", "Glaciem Ring", "nyx"), ("keeger", "Keeger Belt", "nyx"), ("tsg_gascloud", "Gas Cloud", "nyx"))
OPEN_SPACE = {"2493660041"}     # the number once you leave a station into open space


class Where:
    """cat: the place catalog, numbers: sc_ship_log.Where, match(name, system, body) -> row or None, place_name: sc_stats'."""

    def __init__(self, cat, numbers, match, place_name):
        self.cat, self.numbers, self.match, self.place_name = cat, numbers, match, place_name
        self.by_code = {str(v.get("code") or b).lower(): b for b, v in cat.bodies.items()}
        self._regions, self._memo = {}, {}

    def _sys(self, body):
        return self.cat.bodies[body]["sys"] if body else None

    def _place(self, name, system=None, body=None):
        i = self.match(name, system, body)
        if i is None:
            return None
        p = self.cat.rows[i]
        return {"level": "place", "name": p["name"], "sys": p["sys"], "body": p["body"] or None, "xyz": [round(v) for v in p["xyz"]], "r": 0, "i": i}

    def _body(self, body):
        return {"level": "body", "name": body, "sys": self._sys(body), "body": body} if body else None

    def _space(self, name, system=None):
        return {"level": "space", "name": name, "sys": system, "body": None}

    def region(self, name, body="Nyx I"):
        """A named region: the middle of its places and how far they reach."""
        if name not in self._regions:
            pts = [p["xyz"] for p in self.cat.rows if p["body"] == body and name in (p["area"], p["region"])]
            got = None
            if len(pts) > 1:
                mid = [sum(p[i] for p in pts) / len(pts) for i in range(3)]
                size, r = math.hypot(*mid) or 1, self.cat.bodies[body]["r"] * 1000
                mid = [v / size * r for v in mid]
                got = {"level": "region", "name": name, "sys": self._sys(body), "body": body, "xyz": [round(v) for v in mid],
                       "r": max(1, math.ceil(max(math.dist(mid, p) for p in pts) / 1000))}
            self._regions[name] = got
        return self._regions[name]

    def code(self, code):
        """A location code the log uses for an inventory."""
        name, system, _kind = self.place_name(code)
        m = re.match(r"(stanton|pyro|nyx)(\d[a-z]?)(?![a-z0-9])", code, re.I)
        body = self.by_code.get((m.group(1) + m.group(2)).lower()) if m else None
        return self._place(name, system, body) or self._place(name, system) or self._body(body) or \
            (self._space(name, str(system or "").lower() or None) if name and not m and system else None)

    def zone(self, zone):
        z = str(zone or "")
        low = z.lower()
        if not z or SHIP_RE.match(z):
            return None
        m = re.search(r"\(([^()]+)\)\s*$", z)
        if m:
            return self.region(m.group(1).strip()) or self._body("Nyx I")
        m = re.fullmatch(r"(?:rs_(?:int|ext)_)?p(\d)_?(l\d|leo)\d?(?:_contestedzone)?", low)
        if m:
            return self.code(f"RR_P{m.group(1)}_{m.group(2).upper()}")
        m = re.match(r"rs_(?:int|ext)_(cru|hur|arc|mic)-?_?(leo|l\d)", low)
        if m:
            return self.code(f"RR_{m.group(1).upper()}_{m.group(2).upper()}")
        for k, name in _CITY:
            if k in low:
                return self._place(name)
        for k, name, system in _BELT:
            if low.startswith(k):
                return self._space(name, system)
        if low == "solarsystem":
            return self._space("Space")
        m = re.match(r"ooc_(stanton|pyro|nyx)_(\d[a-z]?)_", low) or re.fullmatch(r"(stanton|pyro|nyx)(\d[a-z]?)", low) \
            or re.search(r"(?:^|_)(stanton|pyro|nyx)(\d[a-z]?)(?:_|$)", low)
        return self._body(self.by_code.get(m.group(1) + m.group(2))) if m else None

    def number(self, n):
        if n in OPEN_SPACE:
            return self._space("Space")
        p = self.numbers.number(n)
        if p["name"]:
            return self._place(p["name"], p["system"], p["area"] if p["area"] in self.cat.bodies else None) or \
                self._body(p["area"] if p["area"] in self.cat.bodies else None) or self._space(p["name"], str(p["system"] or "").lower() or None)
        if p["area"]:
            return self._body(p["area"]) if p["area"] in self.cat.bodies else self.region(p["area"]) or self._space(p["area"], str(p["system"] or "").lower() or None)
        return None

    def of(self, d):
        """The best the log says. The zone of the death itself goes before the number of the place, and a place before a body."""
        key = (d.get("zone"), d.get("num"), d.get("inv") if not d.get("num") else None)
        if key not in self._memo:
            order = {"place": 0, "region": 1, "body": 2, "space": 3}
            got = [p for p in (self.zone(d.get("zone")), self.number(d["num"]) if d.get("num") else None) if p]
            best = min(got, key=lambda p: order[p["level"]]) if got else None
            if best is None and d.get("inv") and not d.get("num"):
                p = self.code(d["inv"])
                best = {"level": "last", "name": p["name"], "sys": p["sys"], "body": p["body"]} if p else None
            self._memo[key] = best or {"level": "none", "name": "", "sys": None, "body": None}
        return self._memo[key]
