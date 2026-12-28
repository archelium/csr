"""Mining: which ores are where you are, and your refinery orders.

sc_ores.json comes from the game files (tools/build_mining.py). The game's telemetry says which planet or station you are at,
nothing about rocks. In open space the place comes from the position on the screen, when there is one.

csr_refinery.json: {"v": 1, "acct": {account key: {"heard": unix, "orders": [order]}}}
  order: {id, st (station), t0 (when you typed it in, None for one only the log knows), t1 (when it is ready), log (the game said so),
          off (when you cleared it)}
An order is ready when its time is over or the game says so, whichever comes first. The game writes "A Refinery Work Order has been
Completed at X" when it happens, and once at every login while an order waits. The line at login is never a second order."""
import datetime
import json
import math
import os
import re
import sys
import threading
import time
import uuid

FILE = "csr_refinery.json"
DONE_RE = re.compile(r"^(?:A Refinery Work Order has been|(\d+) Refinery Work Orders have been) Completed at (.+?)\s*:?\s*$")
MOST = 30
MOST_MIN = 99 * 60 + 59
EARLY_S = 900               # the game's line may come this much before the time you typed
KEEP_OFF_S = 2 * 86400      # a cleared order is remembered, its line may still come
KEEP_S = 14 * 86400
POS_S = 180                 # a position on the screen older than this says nothing
NEAR_GM = .05
BODY_RE = re.compile(r"^(stanton|pyro|nyx)(\d[a-f]?)$")
LPOINT_RE = re.compile(r"\b(ARC|CRU|HUR|MIC|PYR\d)[- ]L(\d)\b", re.I)
_LOCK = threading.RLock()
_DATA = {}


def data():
    """sc_ores.json, {} when it can't be read."""
    if not _DATA:
        base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
        try:
            with open(os.path.join(base, "sc_ores.json"), encoding="utf-8") as fh:
                _DATA.update(json.load(fh))
        except (OSError, ValueError):
            pass
    return _DATA


def file():
    """sc_ores.json as it is, for the page."""
    return {k: v for k, v in data().items() if k[0] != "_"}


def _codes():
    d = data()
    if "_by" not in d:
        d["_by"] = {p[1].upper(): p[0] for p in d.get("places", [])}
        d["_all"] = {p[0] for p in d.get("places", [])}
    return d["_by"], d["_all"]


def _points():
    d = data()
    if "_pts" not in d:
        import sc_poi_data
        by, _ = _codes()
        d["_pts"] = [(s, by[n], [v / 1e9 for v in r[3:6]]) for s, rows in sc_poi_data.SPACE.items() for r in rows
                     for n in [r[0].upper().replace(" L", "-L")] if n in by]
    return d["_pts"]


def _place_of(name, pid=""):
    by, _ = _codes()
    m = LPOINT_RE.search(name)
    if m and f"{m[1]}-L{m[2]}".upper() in by:
        return by[f"{m[1]}-L{m[2]}".upper()]
    for n, code in data().get("at", {}).items():
        if n.lower() == name.lower():
            return code
    low = (pid + " " + name).lower()
    return next((c for k, c in (("keeger", "nyx_keegerbelt"), ("glaciem", "nyx_glaciemring"), ("levski", "nyx_glaciemring"),
                                ("akiro", "pyro_akirocluster"), ("aaron", "aaronhalo")) if k in low), None)


def _path(snap):
    h = ((((snap or {}).get("actor") or {}).get("state") or {}).get("location") or {}).get("hierarchy")
    return [(str(x.get("id") or ""), str(x.get("display_name") or "")) for x in h if isinstance(x, dict)] if isinstance(h, list) else []


def where(snap, log=None):
    """The code of the place you are at, as in sc_ores.json. None in open space without a position, or where nothing is known."""
    path = _path(snap)
    _, known = _codes()
    got = None
    for pid, name in path[1:]:                  # planet before moon. After a jump the game leaves the last city at the end
        m = BODY_RE.match(pid.lower())
        got = (m[0] if m[0] in known else None) if m else _place_of(name, pid) or got
    if got:
        return got
    if any(BODY_RE.match(pid.lower()) for pid, _ in path[1:]):
        return None
    sysn = next((s for s in ("stanton", "pyro", "nyx") if path and path[0][0].lower().startswith(s)), None)
    pos = ((log or {}).get("server") or {}).get("pos")
    if sysn and pos and pos.get("age", 1e9) < POS_S:
        near = min(((math.dist([pos[k] for k in "xyz"], p), c) for s, c, p in _points() if s == sysn), default=None)
        if near and near[0] < NEAR_GM:
            return near[1]
    return None


def station(name, sysn=None):
    """The short name of a refinery: "HUR-L1" for "HUR-L1 Green Glade Station". An unknown one keeps its name."""
    name = str(name or "").strip()
    m = LPOINT_RE.search(name)
    if m:
        return f"{m[1]}-L{m[2]}".upper()
    base = re.sub(r"\s*\(.*\)$|\s+Station$", "", name)
    hits = [r for r in data().get("refineries", []) if re.sub(r"\s*\(.*\)$", "", r[0]).lower() == base.lower()]
    exact = [r for r in hits if r[0].lower() == name.lower()]
    hits = exact or [r for r in hits if sysn and r[1] == sysn] or hits
    return hits[0][0] if len(hits) == 1 else base


def refinery_here(snap, log=None):
    """The refinery at the station you are at, None without one."""
    path = _path(snap)
    sysn = next((s for s in ("stanton", "pyro", "nyx") if path and path[0][0].lower().startswith(s)), None)
    names = {r[0] for r in data().get("refineries", [])}
    if any(BODY_RE.match(pid.lower()) for pid, _ in path[1:]):
        return None
    for name in [n for _, n in path[1:]] + [str((log or {}).get("place") or "")]:
        st = station(name, sysn)
        if st in names:
            return st
    return None


def _num(v):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def clean(d):
    out = {}
    for key, a in ((d or {}).get("acct") or {}).items() if isinstance(d, dict) and isinstance(d.get("acct"), dict) else ():
        if isinstance(a, dict):
            out[key] = {"heard": a["heard"] if _num(a.get("heard")) else 0,
                        "orders": [{"id": o["id"], "st": o["st"][:60], "t0": o.get("t0") if _num(o.get("t0")) else None, "t1": o["t1"],
                                    "log": bool(o.get("log")), "off": o.get("off") if _num(o.get("off")) else None}
                                   for o in a.get("orders") or [] if isinstance(o, dict) and isinstance(o.get("id"), str)
                                   and isinstance(o.get("st"), str) and _num(o.get("t1"))] if isinstance(a.get("orders"), list) else []}
    return {"v": 1, "acct": out}


def heard(orders, st, n, t, login=False):
    """The game's line: n orders at st are done. Changes the list."""
    for _ in range(max(1, min(n, MOST))):
        here = [o for o in orders if o["st"] == st]
        up = [o for o in here if not o["off"]]
        if login and any(o["log"] or o["t1"] <= t for o in up):
            for o in up:
                o["log"] = o["log"] or o["t1"] <= t
            return
        due = sorted((o for o in here if not o["log"] and o["t1"] <= t + EARLY_S), key=lambda o: (bool(o["off"]), o["t1"]))
        if due and not (login and due[0]["off"]):
            due[0].update(log=True, t1=min(due[0]["t1"], t))
        else:
            orders.append({"id": uuid.uuid4().hex[:8], "st": st, "t0": None, "t1": t, "log": True, "off": None})


class Refinery:
    """path() is None before CSR has a folder."""

    def __init__(self, path, now=time.time):
        self.path, self.now, self._d = path, now, None

    def _data(self):
        if self._d is None:
            d, p = {}, self.path()
            try:
                with open(p, encoding="utf-8") as fh:
                    d = json.load(fh)
            except (OSError, TypeError):
                pass
            except ValueError:
                try:                        # kept, the next save writes a new one
                    os.replace(p, p + ".bad")
                except OSError:
                    pass
            self._d = clean(d)
        return self._d

    def _acct(self, key):
        return self._data()["acct"].setdefault(key, {"heard": 0, "orders": []})

    def _save(self):
        p, now = self.path(), self.now()
        for a in self._d["acct"].values():
            a["orders"] = [o for o in a["orders"] if (now - o["off"] < KEEP_OFF_S if o["off"] else now - o["t1"] < KEEP_S)]
        if not p:
            return False
        try:
            with open(p + ".part", "w", encoding="utf-8") as fh:
                json.dump(self._d, fh, separators=(",", ":"))
            os.replace(p + ".part", p)
        except OSError:
            return False
        return True

    def listen(self, key, lines, sysn=None):
        """lines: [{t, n, st, login}] of the running Game.log. Each counts once, also after CSR was closed."""
        with _LOCK:
            a = self._acct(key)
            new = [x for x in lines or [] if x["t"] > a["heard"]]
            if not new:
                return
            for x in new:
                heard(a["orders"], station(x["st"], sysn), x["n"], x["t"], x.get("login"))
            a["heard"] = max(x["t"] for x in new)
            self._save()

    def act(self, key, body):
        """{"do": "add", "st", "min"} or {"do": "clear", "id"}."""
        bad = {"ok": False, "status": "BAD"}
        if not key:
            return {"ok": False, "status": "NO_ACCOUNT"}
        if not isinstance(body, dict):
            return bad
        with _LOCK:
            a, now = self._acct(key), self.now()
            if body.get("do") == "add":
                st, m = body.get("st"), body.get("min")
                if st not in {r[0] for r in data().get("refineries", [])} or not isinstance(m, int) or isinstance(m, bool) or not 0 < m <= MOST_MIN:
                    return bad
                if sum(not o["off"] for o in a["orders"]) >= MOST:
                    return {"ok": False, "status": "FULL"}
                a["orders"].append({"id": uuid.uuid4().hex[:8], "st": st, "t0": now, "t1": now + m * 60, "log": False, "off": None})
            elif body.get("do") == "clear":
                o = next((o for o in a["orders"] if o["id"] == body.get("id") and not o["off"]), None)
                if not o:
                    return bad
                o["off"] = now
            else:
                return bad
            ok = self._save()
        return {"ok": ok, "status": "OK" if ok else "NOT_SAVED", "orders": self.orders(key)}

    def orders(self, key):
        """For Kestrel, ready ones first. A tablet's clock can be off: seconds from now, and the PC's time of day."""
        with _LOCK:
            now = self.now()
            L = sorted((o for o in self._acct(key)["orders"] if not o["off"]), key=lambda o: (not (o["log"] or o["t1"] <= now), o["t1"]))
            return [{"id": o["id"], "st": o["st"], "ready": o["log"] or o["t1"] <= now, "log": bool(o["log"]), "left": max(0, round(o["t1"] - now)),
                     "all": round(o["t1"] - o["t0"]) if o["t0"] else None, "at": time.strftime("%H:%M", time.localtime(o["t1"])),
                     "days": (datetime.date.fromtimestamp(o["t1"]) - datetime.date.fromtimestamp(now)).days} for o in L]


# the recipes' names for the ores that have another one there
RECIPE_NAMES = {"Ice": "Pressurized Ice"}


def need(gather):
    """{ore or gem: amount} still open in To Gather, whose rows are [material, amount, ticked, for what]."""
    want = {g[0]: g[1] for g in gather or [] if not g[2]}
    d = data()
    return {n: want[RECIPE_NAMES.get(n, n)] for n in (*d.get("ores", {}), *d.get("gems", {})) if RECIPE_NAMES.get(n, n) in want}


def live(store, key, snap, log, gather=None):
    """The "mining" block of the live view."""
    path = _path(snap)
    sysn = next((s for s in ("stanton", "pyro", "nyx") if path and path[0][0].lower().startswith(s)), None)
    if key:
        store.listen(key, (log or {}).get("refined"), sysn)
    return {"at": where(snap, log), "ref": refinery_here(snap, log), "orders": store.orders(key) if key else [], "need": need(gather)}
