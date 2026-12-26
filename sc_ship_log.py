"""One ship's history for the Ship page: flights, losses, hours per patch. Data only.

ShipLog reads one Game.log line by line and gives what sc_stats keeps per session as "shiplog":
  losses  [{sec, cls, kind, reason, by, zone, crippled}]
  at      [[sec, number, landed]], every change of the inventory location
  codes   {number: location code} for every number an inventory was opened at
sec counts from the first line. The functions below read that from sessions.

What the logs show, 1,427 LIVE logs from Apr 2025 to Dec 2026:
- Destroyed ships are logged up to 4.4.162, with the zone but without the owner, and again from
  4.10.200, with the owner but without a place. Nothing in between.
- 149 of 165 self-destructs of the old format name the player. The time from leaving the seat is
  the same for a ship type every time (44 s for a Zeus, 19 s for an Intrepid), that is the
  self-destruct countdown. The other 16 name the ship itself, 14 of them long after the seat was
  left, nearly all in a hangar. The game may have cleared those away, the log doesn't say.
- The number of a place is the same for every character, server and patch it was seen on."""
import json
import os
import re
from collections import Counter
from datetime import datetime, timedelta

SPOT_RE = re.compile(r"<Update Inventory Location> Player \[[^\]]*\] is changing location\. "
                     r"Landing \[\d+\] -> \[(\d+)\]\. Location \[\d+\] -> \[(\d+)\]")
OPEN_RE = re.compile(r"<RequestLocationInventory> Player\[[^\]]*\] requested inventory for Location\[([^\]]+)\]")
SEAT_RE = re.compile(r"granted control token for '([A-Za-z][A-Za-z0-9_]+?)_(\d{6,})'")
OLD_RE = re.compile(r"<Vehicle Destruction> CVehicle::OnAdvanceDestroyLevel: Vehicle '([^']+)' \[(\d+)\] in zone '([^']*)'"
                    r".*? advanced from destroy level (\d+) to (\d+) caused by '([^']*)' \[(\d+)\] with '([^']*)'")
NEW_RE = re.compile(r"<Vehicle Destroyed> Vehicle '[^']+' \[(\d+)\] class '([^']+)' \(owner player \[(\d+)\], driver \[\d+\]\) "
                    r"destroyed: reason \[(\w+)\] level \[(\d+)\] -> \[(\d+)\] .*?killer '([^']*)' \[(\d+)\]")
MARKS = ("<Update Inventory Location>", "<RequestLocationInventory>", "granted control token for '", "<Vehicle Destr")
FLIGHT_MIN_S = 30           # shorter hops are bounces on the pad, 52 of 151 landed flights
NEAR_S = 900                # a location older than this says nothing about where a ship was lost


def loss_kind(reason, by):
    """"lost", "self_destruct" (you started it) or "unsure" (a self-destruct nobody is named for,
    the game may have cleared the ship away). Only "lost" is a loss. A self-destruct with
    somebody else behind it is theirs, so it counts."""
    if reason.lower() != "selfdestruct":
        return "lost"
    return "self_destruct" if by == "you" else "unsure" if by in ("ship", "none") else "lost"


class ShipLog:
    def __init__(self):
        self.seats = {}             # vehicle id -> class, ships whose pilot seat you took
        self.events = []            # (stamp, vehicle id, class, owner, reason, from, to, killer, killer id, zone)
        self.at, self.codes, self.clash = [], {}, set()
        self._now = None

    def feed(self, line, stamp):
        if "<Update Inventory Location>" in line:
            m = SPOT_RE.search(line)
            if m:
                land, now = m.groups()
                self._now = now if now != "0" else None
                if self._now and (not self.at or self.at[-1][1:] != [now, int(land == now)]):
                    self.at.append([stamp, now, int(land == now)])
        elif "<RequestLocationInventory>" in line:
            m = OPEN_RE.search(line)
            if m and self._now and not m.group(1).startswith("INVALID"):
                if self.codes.setdefault(self._now, m.group(1)) != m.group(1):
                    self.clash.add(self._now)
        elif "granted control token for '" in line:
            m = SEAT_RE.search(line)
            if m:
                self.seats[m.group(2)] = m.group(1)
        elif "<Vehicle Destroyed>" in line:
            m = NEW_RE.search(line)
            if m:
                vid, cls, owner, why, frm, to, killer, kid = m.groups()
                self.events.append((stamp, vid, cls, owner, why, int(frm), int(to), killer, kid, None))
        elif "<Vehicle Destruction>" in line:
            m = OLD_RE.search(line)
            if m and m.group(2) in self.seats:
                _name, vid, zone, frm, to, killer, kid, why = m.groups()
                self.events.append((stamp, vid, self.seats[vid], None, why, int(frm), int(to), killer, kid,
                                    re.sub(r"_\d{6,}$", "", zone)))

    def result(self, first, me, me_id, sec):
        """What to keep. sec(first, stamp) gives the seconds between two stamps, None for a bad one."""
        me, out, gone = (me or "").lower(), [], set()
        hit = {v[1] for v in self.events if v[6] == 1}
        for stamp, vid, cls, owner, why, frm, to, killer, kid, zone in self.events:
            if to < 2 or vid in gone or (owner is not None and (not me_id or owner != me_id)):
                continue
            gone.add(vid)
            by = ("you" if (me and killer.lower() == me) or (me_id and kid == me_id) else
                  "ship" if kid == vid else "none" if killer.lower() in ("", "none", "unknown") else "other")
            out.append({"sec": sec(first, stamp), "cls": cls, "kind": loss_kind(why, by), "reason": why, "by": by,
                        "zone": zone, "crippled": frm == 1 or vid in hit})
        at = [[sec(first, t), n, land] for t, n, land in self.at]
        return {"losses": out, "at": [a for a in at if a[0] is not None],
                "codes": {n: c for n, c in self.codes.items() if n not in self.clash}}


# ---- places by number ------------------------------------------------------------------
_TABLE = None


def spot_table(path=None):
    """sc_spots.json: {"places": {number: location code}, "sites": {number: [name, body]},
    "areas": {number: [name, system]}}. Empty without the file."""
    global _TABLE
    if path is None and _TABLE is not None:
        return _TABLE
    where = path or os.path.join(os.path.dirname(os.path.abspath(__file__)), "sc_spots.json")
    try:
        with open(where, encoding="utf-8") as fh:
            t = json.load(fh)
    except (OSError, ValueError):
        t = {}
    t = {k: t.get(k) if isinstance(t.get(k), dict) else {} for k in ("places", "sites", "areas")}
    if path is None:
        _TABLE = t
    return t


def known_codes(sessions, table=None):
    """{number: location code}, the table plus what these sessions prove themselves. A number the
    player's own logs give another code than the table, or two codes, is dropped."""
    out, bad = dict((table or {}).get("places") or {}), set()
    for s in sessions:
        for n, code in ((s.get("shiplog") or {}).get("codes") or {}).items():
            if out.setdefault(n, code) != code:
                bad.add(n)
    return {n: c for n, c in out.items() if n not in bad}


class Where:
    """Turns numbers and codes into places. place_name(code) -> (name, system, kind),
    body_of: {"stanton4": "microTech"}."""

    def __init__(self, codes, table, place_name, body_of=None):
        self.codes, self.table, self.place_name = codes, table or {}, place_name
        self.body_of = {k.lower(): v for k, v in (body_of or {}).items()}

    def number(self, n):
        """{name, area, system, number}: name of the exact place or None, area the planet or moon."""
        out = {"name": None, "area": None, "system": None, "number": n}
        area = (self.table.get("areas") or {}).get(n)
        if area:
            out.update(area=area[0], system=area[1])
        if n in self.codes:
            name, system, _ = self.place_name(self.codes[n])
            out.update(name=name, system=system)
        elif n in (self.table.get("sites") or {}):
            out["name"], out["area"] = self.table["sites"][n]
        return out

    def telemetry(self, code, name, number=None):
        """A place from the stream's own location, made exact by the number where that is known."""
        num = self.number(number) if number else None
        low = str(code or "").lower()
        if not low:
            return num or {"name": None, "area": None, "system": None, "number": number}
        if low.endswith(("solarsystem", "star")):
            system = re.sub(r"(solarsystem|star)$", "", low).title()
            return dict(num, system=system) if num and num["system"] in (None, system) else \
                {"name": None, "area": None, "system": system, "number": number}
        m = re.fullmatch(r"(stanton|pyro|nyx)\d+[a-z]?", low)
        if m:
            area = self.body_of.get(low) or name
            same = num and num["area"] in (None, area) and num["system"] in (None, m.group(1).title())
            return {"name": num["name"] if same else None, "area": area, "system": m.group(1).title(), "number": number}
        n, system, _ = self.place_name(code)
        return {"name": n, "area": None, "system": system, "number": number}

    def zone(self, zone):
        """The zone of an old destruction line. A hangar says at which kind of place it was."""
        out = {"name": None, "area": None, "system": None, "number": None}
        z = str(zone or "")
        m = re.match(r"OOC_(Stanton|Pyro|Nyx)_(\d[a-z]?)_", z)
        if m:
            out.update(area=self.body_of.get((m.group(1) + m.group(2)).lower()), system=m.group(1))
        elif z.startswith("Hangar_"):
            tail = z.split("_")[2:]
            city = {"NewBabbage": "New Babbage", "Lorville": "Lorville", "Area18": "Area18", "Orison": "Orison",
                    "GrimHex": "GrimHEX", "Levski": "Levski"}.get(tail[0] if tail else "")
            out["name"] = f"Hangar, {city}" if city else "Hangar"
            if tail[-1:] == ["Pyro"]:
                out["system"] = "Pyro"
        elif z == "SolarSystem":
            out["name"] = "Space"
        return out


def _spot_at(s, sec, within=None):
    """The number that was current `sec` seconds into a session."""
    last = None
    for t, n, _land in (s.get("shiplog") or {}).get("at") or []:
        if t > sec:
            break
        last = (t, n)
    return last[1] if last and (within is None or sec - last[0] <= within) else None


# ---- one ship ----------------------------------------------------------------------------
def _day(s):
    return s["start"].isoformat(timespec="seconds") if isinstance(s.get("start"), datetime) else s.get("start")


def ship_losses(sessions, mine, where, logged):
    """Losses of one ship, newest first. mine(class) -> bool, logged(session) -> bool, whether that
    build writes destroyed ships at all.
    -> {rows: [{at, patch, kind, reason, by, crippled, place}], lost, self_destruct, unsure,
        sessions, unread, gaps: [{from, to, patches, sessions}]}
    sessions: how many the counts rest on. unread: builds that log it, but the log is gone.
    gaps: stretches without a line, dates of their first and last session."""
    rows, gaps, known, unread = [], [], 0, 0
    for s in sorted((s for s in sessions if isinstance(s.get("start"), datetime)), key=lambda s: s["start"]):
        if not logged(s):
            if not gaps or gaps[-1].get("done"):
                gaps.append({"from": _day(s), "to": _day(s), "patches": [], "sessions": 0})
            g = gaps[-1]
            g["to"], g["sessions"] = _day(s), g["sessions"] + 1
            if s.get("patch") and s["patch"] not in g["patches"]:
                g["patches"].append(s["patch"])
            continue
        if gaps:
            gaps[-1]["done"] = True
        if "shiplog" not in s:
            unread += 1
            continue
        known += 1
        for r in s["shiplog"]["losses"]:
            if not mine(r["cls"]):
                continue
            sec = r["sec"] or 0
            n = _spot_at(s, sec, NEAR_S) if r["zone"] is None else None
            place = where.zone(r["zone"]) if r["zone"] is not None else where.number(n) if n else None
            rows.append({"at": (s["start"] + timedelta(seconds=sec)).isoformat(timespec="seconds"), "patch": s.get("patch"),
                         "kind": r["kind"], "reason": r["reason"], "by": r["by"], "crippled": r["crippled"],
                         "place": place if place and any(place[k] for k in ("name", "area", "system")) else None})
    for g in gaps:
        g.pop("done", None)
    rows.sort(key=lambda r: r["at"], reverse=True)
    n = Counter(r["kind"] for r in rows)
    return {"rows": rows, "lost": n["lost"], "self_destruct": n["self_destruct"], "unsure": n["unsure"],
            "sessions": known, "unread": unread, "gaps": gaps}


def ship_flights(sessions, matched, mine, where, min_s=FLIGHT_MIN_S):
    """Flights of one ship from telemetry, newest first. matched: sc_tlm_stats.match()[0].
    -> {rows: [{at, secs, patch, landed, start, end}], takeoffs, since, recorded, sessions}
    A take-off is a flight of at least min_s seconds. secs and end are None when no landing was
    seen. since: the first recording with flight data, None without any. recorded of sessions:
    how many sessions since then have one."""
    rows, since, have = [], None, 0
    good = [s for s in sessions if isinstance(s.get("start"), datetime)]
    for s in good:
        entries = [e for e in matched.get(id(s)) or [] if isinstance(e.get("flights"), list)]
        have += bool(entries)
        for e in entries:
            t0 = datetime.fromisoformat(e["started"])
            since = min(since or t0, t0)
            off = (t0 - s["start"]).total_seconds()
            for t, secs, cls, last, a, b in e["flights"]:
                if not mine(cls) or (secs if secs is not None else last) < min_s:
                    continue
                end = None
                if secs is not None:
                    end = where.telemetry(*(b or (None, None)), _spot_at(s, off + t + secs + 5))
                rows.append({"at": (t0 + timedelta(seconds=t)).isoformat(timespec="seconds"),
                             "secs": None if secs is None else round(secs), "patch": s.get("patch"), "landed": secs is not None,
                             "start": where.telemetry(*(a or (None, None)), _spot_at(s, off + t)), "end": end})
    rows.sort(key=lambda r: r["at"], reverse=True)
    return {"rows": rows, "takeoffs": len(rows), "since": since.isoformat(timespec="seconds") if since else None,
            "recorded": have, "sessions": sum(1 for s in good if since and s["start"] >= since - timedelta(hours=1))}


def ship_hours(sessions, name, named, chan):
    """Hours of one ship per patch, in the order played: {rows: [{patch, seat, aboard, part, seated,
    sessions}], seat_since, aboard_since}. seated: how often you took the pilot seat, a break under a
    minute is no new time. named(key) -> ship name, chan(session) -> whether that build logs who
    is aboard. aboard is None on patches without it. On 4.5 it covers only a part of the patch,
    part is True then."""
    per, seat0, aboard0 = {}, None, None
    for s in sorted((s for s in sessions if isinstance(s.get("start"), datetime)), key=lambda s: s["start"]):
        p = per.setdefault(s.get("patch") or "unknown", {"seat": 0, "aboard": 0, "seated": 0, "sessions": 0, "on": 0, "off": 0})
        seat = sum(v for k, v in (s.get("seat") or {}).items() if named(k) == name)
        aboard = sum(v for k, v in (s.get("aboard") or {}).items() if named(k) == name)
        seat0 = seat0 or ("seat" in s and _day(s)) or None
        if chan(s) and "aboard" in s:
            aboard0 = aboard0 or _day(s)
            p["on"] += 1
        else:
            p["off"] += 1
        p["seat"] += seat
        p["seated"] += sum(v for k, v in (s.get("seat_n") or {}).items() if named(k) == name)
        p["aboard"] += aboard
        p["sessions"] += bool(seat or aboard)
    rows = [{"patch": k, "seat": round(p["seat"] / 3600, 2), "aboard": round(p["aboard"] / 3600, 2) if p["on"] else None,
             "part": bool(p["on"] and p["off"]), "seated": p["seated"], "sessions": p["sessions"]} for k, p in per.items()]
    return {"rows": rows, "seat_since": seat0, "aboard_since": aboard0}
