"""Your own places: spots you saved, where you left your ship, and the exact position of a death.

csr_spots.json: {"v": 1, "acct": {account key: {"saved": [spot], "ship": spot, "exact": [spot]}}}
  spot: {id, t (unix), sys, body (None in space), xyz (metres from the body's middle in its turning frame, in space from
  the star), err (km), name (saved)}
  the ship: cls, xyz is your seat when you left it, head (degrees from north, None in space or unknown), shard and seen (the
  server it stands on, when CSR last saw you there)
The deaths themselves are in the career archive (sc_deaths). "exact" only adds the position CSR had at that moment.

Keeper looks once a second while the game sends telemetry. A death takes the last position read before it, when that one is
fresh and two readings agree. From the moment you go down nothing counts until you are back, so the bed you wake up in is
never the place. The game often leaves its ACTOR_DEAD event out. What it does show: your health goes when you are down, and
comes back bit by bit when someone picks you up. When you die, your vitals go for a moment and come back full at the bed."""
import itertools
import json
import math
import os
import threading
import time
import zlib

FILE = "csr_spots.json"
MOST = 300                  # saved spots of an account
MOST_EXACT = 3000
FRESH_S = 12                # a position older than this says nothing about a death
SURE_KM = 2.0               # with more error than this it isn't exact
WAIT_S = 90                 # how long SAVE SPOT waits for /showlocation
SAVE_KM = .3
SAVED_S = 4                 # the key says SAVED for so long
STILL_MS = 5.0              # a ship slower than this stays where you leave it
RUN_MS = 8.0
MATCH_S = (-45, 95)         # the log's line of a death against the moment CSR saw it: the body list comes 30 s after it, your vitals go 20 s after it
NEAR_KM = 15
BACK_S = 600                # back on the same server within this: a crash, your ship still stands there. Later it is a new login
UNDO_S, UNDO_LATE_S = 5, 3   # UNDO on Kestrel after REMOVE, and what a slow tablet gets on top
SEEN_S = 60                 # how often "seen" is written
NAME_MAX = 40
SAME_S = 90
_LOCK = threading.RLock()
_REMOVED = itertools.count(1)     # two removals in one millisecond are still two


def _spot_ok(s):
    return isinstance(s, dict) and isinstance(s.get("t"), (int, float)) and math.isfinite(s["t"]) and s.get("sys") in ("stanton", "pyro", "nyx") and isinstance(s.get("xyz"), list) \
        and len(s["xyz"]) == 3 and all(isinstance(v, (int, float)) and math.isfinite(v) for v in s["xyz"]) and (s.get("body") is None or isinstance(s["body"], str)) \
        and isinstance(s.get("id"), str) and isinstance(s.get("err", 0), (int, float))


def clean(d):
    out = {}
    for key, a in ((d or {}).get("acct") or {}).items() if isinstance(d, dict) and isinstance(d.get("acct"), dict) else ():
        if not isinstance(a, dict):
            continue
        got = {k: [s for s in a.get(k) or [] if _spot_ok(s) and (k == "exact" or isinstance(s.get("name"), str) and 0 < len(s["name"]) <= NAME_MAX)] if isinstance(a.get(k), list) else [] for k in ("saved", "exact")}
        if _spot_ok(a.get("ship")) and isinstance(a["ship"].get("cls"), str):
            got["ship"] = a["ship"]
        out[key] = got
    return {"v": 1, "acct": out}


def merge(base, incoming):
    """Both, each spot once. The newer ship."""
    out = clean(base)
    for key, a in clean(incoming)["acct"].items():
        have = out["acct"].setdefault(key, {"saved": [], "exact": []})
        for k in ("saved", "exact"):
            ids = {s["id"] for s in have[k]}
            have[k] = sorted(have[k] + [s for s in a[k] if s["id"] not in ids], key=lambda s: s["t"])
        if a.get("ship") and (not have.get("ship") or a["ship"]["t"] > have["ship"]["t"]):
            have["ship"] = a["ship"]
    return out


class Store:
    """The file. path() is None before CSR has a folder."""

    def __init__(self, path):
        self.path, self._d, self.rev = path, None, 0

    def data(self):
        with _LOCK:
            if self._d is None:
                self._d = clean(self._read())
            return self._d

    def _read(self):
        p = self.path()
        try:
            with open(p, encoding="utf-8") as fh:
                return json.load(fh)
        except (OSError, TypeError):
            return {}
        except ValueError:
            try:                            # kept, the next save writes a new one
                os.replace(p, p + ".bad")
            except OSError:
                pass
            return {}

    def acct(self, key):
        return self.data()["acct"].get(key) or {"saved": [], "exact": []}

    def change(self, key, fn):
        """fn(account's part) changes it. True when saved."""
        with _LOCK:
            d = json.loads(json.dumps(self.data()))
            a = d["acct"].setdefault(key, {"saved": [], "exact": []})
            fn(a)
            return self._write(d)

    def take(self, incoming):
        with _LOCK:
            return self._write(merge(self.data(), incoming))

    def _write(self, d):
        p = self.path()
        if not p:
            return False
        try:
            with open(p + ".part", "w", encoding="utf-8") as fh:
                json.dump(d, fh, separators=(",", ":"))
            os.replace(p + ".part", p)
        except OSError:
            return False
        self._d, self.rev = d, self.rev + 1
        return True


def near_name(cat, body, xyz):
    """The named place next to a spot, None when none is close."""
    best = min(((math.dist(p["xyz"], xyz), p["name"]) for p in cat.rows if p["body"] == body and p["name"] != p["type"]), default=None) if cat and body else None
    return best[1] if best and best[0] <= NEAR_KM * 1000 else None


class Keeper:
    """store, live() the recorder's live state, log() the live log state, reader() sc_screen's Reader or None, key(handle) the
    account key, name(body, xyz) a name for a new spot."""

    def __init__(self, store, live, log, reader, key, name=lambda body, xyz: None, now=time.time, say=lambda s: None):
        self.store, self.live, self.log, self.reader, self.key, self.name, self.now, self.say = store, live, log, reader, key, name, now, say
        self.hist = []              # [reading], oldest first: {t, sys, body, xyz, err, v}
        self.seen_t = 0.0           # events up to here are done
        self.dead = False           # down, dead or without a body: until you are back
        self.fell = None            # {"t", "q": the reading then, "sure": it was a death, "gone": the body went}, until it is known
        self.since = 0.0            # readings before this don't count: the moment you were back
        self.veh = None             # (class, m/s, heading) while you fly
        self.armed = None           # (from, account key) while SAVE SPOT waits
        self.saved = None           # (when, id)
        self.lock = threading.RLock()

    # -- readings
    @staticmethod
    def _speed(snap):
        v = ((((snap.get("vehicle") or {}).get("state") or {}).get("flight") or {}).get("instruments") or {}).get("speed")
        return float(v) if isinstance(v, (int, float)) and 0 <= v < 1e6 else None

    @staticmethod
    def _head(snap):
        """The way the nose points, degrees from north. In space the number means nothing, _left leaves it out there."""
        v = ((((snap.get("vehicle") or {}).get("state") or {}).get("flight") or {}).get("instruments") or {}).get("heading")
        return round(float(v) % 360, 1) if isinstance(v, (int, float)) and math.isfinite(v) else None

    @staticmethod
    def _system(snap):
        rows = (((snap.get("actor") or {}).get("state") or {}).get("location") or {}).get("hierarchy") or []
        name = str((rows[0] or {}).get("id") or "").lower() if rows and isinstance(rows[0], dict) else ""
        return next((s for s in ("stanton", "pyro", "nyx") if name.startswith(s)), None)

    def _collect(self, snap, shard, v):
        r = self.reader()
        g, p = (r.ground, r.pos) if r else (None, None)
        last = self.hist[-1]["t"] if self.hist else 0
        got = None
        if g and g["id"] == shard and g["t"] > last and (not p or g["t"] >= p["t"] - 1):
            import sc_where
            got = {"t": g["t"], "sys": sc_where.BODIES[g["body"]]["sys"], "body": g["body"], "xyz": [round(g[c] * 1000, 1) for c in "xyz"], "err": g["err"]}
        elif p and p["id"] == shard and p["t"] > last and self._system(snap):
            import sc_where
            if sc_where.body_at(tuple(p[c] for c in "xyz")) is None:
                got = {"t": p["t"], "sys": self._system(snap), "body": None, "xyz": [round(p[c] * 1e9) for c in "xyz"], "err": p["err"]}
        if got and got["t"] > self.since and not self.dead:
            got.update(v=v, src=(g if got["body"] else p)["src"])
            self.hist = [q for q in self.hist if got["t"] - q["t"] < 60][-30:] + [got]
            return got
        return None

    def _at(self, t):
        """The reading for the moment t: before it, fresh, and backed by a second one or by /showlocation. Its error grows with your speed."""
        rows = [q for q in self.hist if self.since < q["t"] <= t]
        if not rows or t - rows[-1]["t"] > FRESH_S:
            return None
        q = rows[-1]
        if q["src"] != "showlocation":
            ok = any(w["body"] == q["body"] and w["sys"] == q["sys"]
                     and math.dist(w["xyz"], q["xyz"]) <= 100 + 1.5 * max(RUN_MS, w["v"] or 0, q["v"] or 0) * (q["t"] - w["t"]) for w in rows[:-1] if q["t"] - w["t"] < 30)
            if not ok:
                return None
        return dict(q, err=round((q["err"] or 0) + (RUN_MS if q["v"] is None else q["v"]) * (t - q["t"]) / 1000, 3))

    @staticmethod
    def _spot(q, t, kind, **kw):
        return dict({"id": f"{kind}{round(t * 10):x}", "t": round(t, 1), "sys": q["sys"], "body": q["body"], "xyz": q["xyz"], "err": q["err"]}, **kw)

    # -- one look
    def tick(self):
        with self.lock:
            d = self.live() or {}
            snap = d.get("snapshot") or {}
            if d.get("state") != "live" or not snap:
                self.hist, self.veh = [], None
                return
            log = self.log() or {}
            shard, me = (log.get("server") or {}).get("shard"), log.get("me")
            if not shard or not me or log.get("joining"):
                self.hist, self.veh = [], None
                return
            key, actor = self.key(me), (snap.get("actor") or {}).get("state") or {}
            self._login(key, shard, (log.get("server") or {}).get("t"))
            v = self._speed(snap)
            new = [e for e in d.get("events") or [] if e.get("t", 0) > self.seen_t]
            self.seen_t = max([e["t"] for e in new], default=self.seen_t)
            self._body(snap, new, key, log)
            got = self._collect(snap, shard, v)
            if not self.dead:
                for e in new:
                    if "LEAVE_SEAT" in str(e.get("type") or ""):
                        self._left(e["t"], key, shard)
                # the game doesn't always say so: seen 2026-12-29, out of a Hornet without a word
                if self.veh and actor.get("locomotion") == "ON_FOOT" and not snap.get("vehicle"):
                    self._left(self.now(), key, shard)
            cls = ((snap.get("vehicle") or {}).get("state") or {}).get("class_name")
            if cls and actor.get("crew_role") == "PILOT":
                self.veh = (cls, v, self._head(snap))
                ship = self.store.acct(key).get("ship")
                if ship and ship.get("cls") == cls:
                    self.store.change(key, lambda a: a.pop("ship", None))        # you are back in it
            ship = self.store.acct(key).get("ship")
            if ship and any(k.get("mine") and k.get("cls") == ship.get("cls") and (k.get("t") or 0) > ship["t"] for k in log.get("kills") or []):
                self.store.change(key, lambda a: a.pop("ship", None))
            if self.armed and self.now() - self.armed[0] > WAIT_S:
                self.armed = None
            if self.armed and got and got["t"] > self.armed[0]:
                self._save(got, key)

    def _login(self, key, shard, joined):
        """A ship doesn't outlast your visit. Another server, or the same one again after a while: gone. The same server within
        minutes is a crash or a lost connection, the ship still stands there. joined: when the log says you came to this server."""
        ship, t = self.store.acct(key).get("ship"), self.now()
        if not ship:
            return
        seen = ship.get("seen") or ship["t"]
        if ship.get("shard") not in (None, shard) or isinstance(joined, (int, float)) and joined - seen > BACK_S:
            self.store.change(key, lambda a: a.pop("ship", None))
        elif t - seen >= SEEN_S or not ship.get("shard"):
            self.store.change(key, lambda a: a["ship"].update(shard=shard, seen=round(t, 1)))

    def _body(self, snap, events, key, log):
        """Down, dead, picked up or back at a bed."""
        h = ((snap.get("actor") or {}).get("vitals") or {}).get("health") or {}
        up, gone = (h.get("current") or 0) > 0, h.get("max") is None and h.get("current") is None
        fell = [e["t"] for e in events if any(k in str(e.get("type") or "") for k in ("ACTOR_DOWNED", "ACTOR_DEAD"))]
        if not self.dead and (fell or not up):
            t = min(fell) if fell else self.now()
            self.fell = {"t": t, "q": self._at(t), "sure": False, "gone": False}
            self.dead, self.veh, self.armed = True, None, None
        f = self.fell
        if f:
            died = [e["t"] for e in events if "ACTOR_DEAD" in str(e.get("type") or "")]
            if died and not f["sure"]:
                f.update(sure=True, died=died[0])
            was = f["sure"]
            if gone and self.dead:
                f["sure"], f["gone"] = f["sure"] or f.get("down", False), True
            elif self.dead and not up:
                f["down"] = True
            elif self.dead and f.get("down") and h["current"] >= (h.get("max") or 100) - .5:
                f["sure"] = True            # whole at once: a new body, the gap was too short to see. Picked up you start low
            # the log lists your body up to a minute and a half later
            f["sure"] = f["sure"] or any(-10 <= (x.get("t") or 0) - f["t"] <= MATCH_S[1] for x in log.get("deaths") or [])
            if f["sure"] and not was and "died" not in f:
                f["died"] = self.now() if f.get("down") else f["t"]     # you can lie there for minutes before
            if f["sure"]:
                q, self.fell = f["q"], None if up else dict(f, q=None)
                if q and q["err"] <= SURE_KM:
                    spot = self._spot(q, f["died"], "d")
                    self.store.change(key, lambda a: a.update(exact=(a["exact"] + [spot])[-MOST_EXACT:]))
            elif self.now() - f["t"] > MATCH_S[1] and up:
                self.fell = None
        if self.dead and up:
            back = not f or f["sure"] or f["gone"]
            self.dead = False
            if back:                        # somewhere else now
                self.since, self.hist = self.now(), []
            else:
                self.fell = None            # picked up

    def _left(self, t, key, shard):
        if self.veh:
            (cls, v, head), self.veh = self.veh, None
            q = self._at(t)
            if q and q["err"] <= SAVE_KM and (v or 0) <= STILL_MS:
                spot = self._spot(q, t, "h", cls=cls, head=head if q["body"] else None, shard=shard, seen=round(self.now(), 1))
                self.store.change(key, lambda a: a.update(ship=spot))

    # -- SAVE SPOT
    def _save(self, q, key):
        a = self.store.acct(key)
        base = self.name(q["body"], q["xyz"])
        used = {s.get("name") for s in a["saved"]}
        name = next(n for n in ([base] if base else []) + [f"{(base or 'Spot')[:NAME_MAX - 4]} {i}" for i in range(2 if base else 1, MOST + 2)] if n not in used)
        spot = self._spot(q, self.now(), "s", name=name)
        self.armed = None
        if self.store.change(key, lambda a: a["saved"].append(spot)):
            self.saved = (self.now(), spot["id"])
            return True
        return False

    def press(self):
        """The SAVE SPOT key. {"ok", "status"}: SAVED, WAIT (type /showlocation), FULL, DEAD, NO_SERVER or NOT_SAVED."""
        with self.lock:
            if self.armed:
                self.armed = None           # a second press takes it back
                return {"ok": True, "status": "OFF"}
            log, d = self.log() or {}, self.live() or {}
            me = log.get("me")
            if not me or not (log.get("server") or {}).get("shard") or log.get("joining") or d.get("state") != "live":
                return {"ok": False, "status": "NO_SERVER"}
            if self.dead:
                return {"ok": False, "status": "DEAD"}
            key = self.key(me)
            if len(self.store.acct(key)["saved"]) >= MOST:
                return {"ok": False, "status": "FULL"}
            q = self._at(self.now())
            if q and q["err"] <= SAVE_KM:
                return {"ok": True, "status": "SAVED"} if self._save(q, key) else {"ok": False, "status": "NOT_SAVED"}
            self.armed = (self.now(), key)
            return {"ok": True, "status": "WAIT"}

    def waiting(self):
        a = self.armed
        return bool(a and self.now() - a[0] <= WAIT_S)

    def status(self):
        with self.lock:
            t = self.now()
            return {"wait": max(0, round(WAIT_S - (t - self.armed[0]))) if self.waiting() else 0,
                    "saved": self.saved[1] if self.saved and t - self.saved[0] < SAVED_S else None}

    def run(self):
        while True:
            try:
                self.tick()
            except Exception as e:          # never takes CSR down
                self.say("spots: %s" % e)
            time.sleep(1.0)


# ---- together with the log's deaths -----------------------------------------------------------
def with_exact(rows, exact):
    """rows: [(unix time, death, place)] by time. The exact position goes to the death the log writes for it, one without a line in
    the log is a row of its own. -> [(unix time, death, place)]"""
    out, left = [], sorted(exact, key=lambda s: s["t"])
    for t, d, p in rows:
        hit = next((s for s in left if MATCH_S[0] <= t - s["t"] <= MATCH_S[1]), None)
        if hit:
            left.remove(hit)
            p = dict(p, level="exact", sys=hit["sys"], body=hit["body"], xyz=[round(v) for v in hit["xyz"]], r=0, err=hit["err"], near=p.get("name"))
        out.append((t, d, p))
    out += [(s["t"], {}, {"level": "exact", "name": "", "sys": s["sys"], "body": s["body"], "xyz": [round(v) for v in s["xyz"]], "r": 0, "err": s["err"]}) for s in left]
    return sorted(out, key=lambda x: x[0])


# ---- what the pages show ----------------------------------------------------------------------
class Book:
    """The deaths of every account, their places worked out when the page is built, together with the running session."""

    def __init__(self, store):
        self.store, self.accts, self.lock = store, {}, threading.RLock()
        self.route = None           # {"rev", "id"}: a spot CSR's page handed to Kestrel
        self.removed = None         # {"key", "ship", "n", "until"}: the ship REMOVE took, for as long as UNDO shows
        self._memo, self._near = {}, {}

    def build(self, core, key, sessions, cat=None):
        import sc_csr_data
        import sc_csr_placedata
        import sc_deaths
        import sc_ship_log
        cat = sc_csr_data.catalog() if cat is None else cat
        if cat is None:
            return
        table = sc_ship_log.spot_table()
        where = sc_deaths.Where(cat, sc_ship_log.Where(sc_ship_log.known_codes(sessions, table), table, core.place_name,
                                                       {v.get("code") or b: b for b, v in cat.bodies.items()}),
                                lambda name, system=None, body=None: sc_csr_placedata.match(cat, name, system, body), core.place_name)
        who = lambda n: "You" if n == "you" else None if core.is_env(n) else "NPC" if core.is_npc(n) else n
        rows = [(s["start"].timestamp() + d["sec"], dict(d, patch=s.get("patch"), by=who(d.get("by"))), where.of(d)) for s in sessions if s.get("start") for d in s.get("died") or []]
        with self.lock:
            self.accts[key] = {"rows": sorted(rows, key=lambda r: r[0]), "where": where, "ships": core.ship_namer(), "cat": cat}

    def deaths(self, key, live=()):
        """[(unix time, death, place)] by time. live: the deaths of the running session, the archive may have them already."""
        with self.lock:
            a = self.accts.get(key)
        if not a:
            return with_exact([], self.store.acct(key)["exact"])
        old = [r[0] for r in a["rows"][-60:]]
        new = [(d["sec"], d, a["where"].of(d)) for d in live if not any(abs(t - d["sec"]) < SAME_S for t in old)]
        return with_exact(a["rows"] + sorted(new, key=lambda r: r[0]), self.store.acct(key)["exact"])

    def _name(self, key, p):
        """An exact death is named after the place next to it."""
        a, at = self.accts.get(key), (p["body"], *p["xyz"])
        if at not in self._near and a:
            self._near[at] = near_name(a["cat"], p["body"], p["xyz"])
        return self._near.get(at) or p.get("near") or p["body"] or "Space"

    def _ship(self, key, cls):
        a = self.accts.get(key)
        return (a["ships"](cls) if a else None) or None

    def page(self, key, live=()):
        """For CSR's Places: {"deaths": [[id, unix time, level, name, system, body, xyz or None, radius, error, ship, gear, by, patch,
        seconds since the inventory, place row]] newest first, "saved": [...], "ship": spot or None, "sent"}."""
        rows = []
        for t, d, p in reversed(self.deaths(key, live)):
            exact = p["level"] == "exact"
            rows.append(["l%d" % round(t), round(t), p["level"], self._name(key, p) if exact else p["name"], p["sys"], p["body"], p.get("xyz"), p.get("r") or 0, p.get("err"),
                         self._ship(key, d["ship"]) if d.get("ship") else None, d.get("gear"), d.get("by"), d.get("patch"),
                         d.get("ago") if p["level"] == "last" else None, p.get("i")])
        a = self.store.acct(key)
        ship = a.get("ship")
        return {"deaths": rows, "saved": sorted(a["saved"], key=lambda s: -s["t"]), "ship": dict(ship, name=self._ship(key, ship["cls"]) or ship["cls"]) if ship else None,
                "sent": self.route["id"] if self.route else None}

    def spots(self, key, live=()):
        """What Kestrel can show and route to, deaths at one place as one: [{id, k: "d", "s" or "h", name, sys, body, xyz (m), r (km),
        err (km), t, n}]. last: your latest death, when its place is known."""
        out, by = [], {}
        rows = self.deaths(key, live)
        for t, d, p in rows:
            if not p.get("xyz"):
                continue
            exact = p["level"] == "exact"
            g = by.setdefault(("x", t) if exact else (p["sys"], p["body"], p["name"]), {"n": 0})
            g.update(id="l%d" % round(t), k="d", name=self._name(key, p) if exact else p["name"], sys=p["sys"], body=p["body"], xyz=p["xyz"], r=p["r"], err=p.get("err"), t=round(t), n=g["n"] + 1)
        out += by.values()
        if rows and rows[-1][2].get("xyz"):
            max(out, key=lambda g: g["t"])["last"] = 1
        a = self.store.acct(key)
        out += [dict({k: s[k] for k in ("id", "name", "sys", "body", "xyz", "err")}, k="s", r=0, t=round(s["t"]), n=1) for s in a["saved"]]
        s = a.get("ship")
        if s:
            out.append(dict({k: s[k] for k in ("id", "sys", "body", "xyz", "err")}, name=self._ship(key, s["cls"]) or s["cls"], k="h", r=0, t=round(s["t"]), n=1,
                            **{"cls": s["cls"], "head": s.get("head")}))
        return out

    def died(self, key, live=()):
        """Your latest death with what is known of its place, also without a position: {id, t, name, sys, body, level}."""
        rows = self.deaths(key, live)
        if not rows:
            return None
        t, _, p = rows[-1]
        return {"id": "l%d" % round(t), "t": round(t), "name": self._name(key, p) if p["level"] == "exact" else p["name"], "sys": p["sys"], "body": p["body"], "level": p["level"]}

    def for_kestrel(self, key, live, have=None):
        """{"rev", "list" unless the page has that rev, "route", "undo" while the ship you removed can come back}."""
        memo = (key, self.store.rev, id(self.accts.get(key)), tuple(d["sec"] for d in live))
        if self._memo.get("for") != memo:
            rows = self.spots(key, live)
            self._memo = {"for": memo, "rows": rows, "rev": "%08x" % zlib.crc32(json.dumps(rows, sort_keys=True).encode("utf-8")), "died": self.died(key, live)}
        m = self._memo
        out = {"rev": m["rev"], "route": self.route, "died": m["died"]}
        undo = self.undo(key)
        if undo:
            out["undo"] = undo
        return out if have == m["rev"] else dict(out, list=m["rows"])

    def forget_ship(self, key, sid):
        """REMOVE on Kestrel. Only the ship that was on the screen, you may have left another one since."""
        with _LOCK:
            ship = self.store.acct(key).get("ship")
            if not ship or ship["id"] != sid:
                return {"ok": False, "status": "GONE"}
            if not self.store.change(key, lambda a: a.pop("ship", None)):
                return {"ok": False, "status": "NOT_SAVED"}
            t = time.time()
            self.removed = {"key": key, "ship": ship, "n": "%x-%x" % (round(t * 1000), next(_REMOVED)), "until": t + UNDO_S}
        if self.route and self.route["id"] == sid:
            self.route = None
        return {"ok": True, "status": "OK", "undo": self.undo(key)}

    def undo(self, key):
        """{"n", "name", "s": seconds left} for every tablet, None when there is nothing to bring back. A ship you left since ends it."""
        r = self.removed
        left = r["until"] - time.time() if r and r["key"] == key else 0
        return {"n": r["n"], "name": self._ship(key, r["ship"]["cls"]) or r["ship"]["cls"], "s": round(left, 2)} if left > 0 and not self.store.acct(key).get("ship") else None

    def ship_back(self, key, n):
        """UNDO on Kestrel: the same ship again, never in place of a newer one."""
        with _LOCK:
            r = self.removed
            if not r or r["key"] != key or r["n"] != n or time.time() > r["until"] + UNDO_LATE_S:
                return {"ok": False, "status": "GONE"}
            if self.store.acct(key).get("ship"):
                return {"ok": False, "status": "NEWER"}
            if not self.store.change(key, lambda a: a.update(ship=r["ship"])):
                return {"ok": False, "status": "NOT_SAVED"}
            self.removed = None
        return {"ok": True, "status": "OK"}

    def act(self, key, body, live=()):
        """A change from CSR's page: rename {id, name}, remove {id}, route {id}, route_off. {"ok", "error"}"""
        do, sid = body.get("do"), body.get("id")
        a = self.store.acct(key)
        if do == "route":
            if not any(s["id"] == sid for s in self.spots(key, live)):
                row = next((r for r in self.page(key, live)["deaths"] if r[0] == sid and r[6]), None)
                # one of several deaths at a place: the place is what Kestrel has
                sid = next((s["id"] for s in self.spots(key, live) if row and s["xyz"] == row[6] and s["body"] == row[5]), None)
                if sid is None:
                    return {"ok": False, "error": "The spot is gone. Reload the page."}
            self.route = {"rev": "%d" % round(time.time() * 10), "id": sid, "t": round(time.time())}
            return {"ok": True}
        if do == "route_off":
            self.route = None
            return {"ok": True}
        hit = next((s for s in a["saved"] if s["id"] == sid), None)
        if not hit or do not in ("rename", "remove"):
            return {"ok": False, "error": "The spot is gone. Reload the page." if do in ("rename", "remove") else "Bad request."}
        if do == "rename":
            name = " ".join(str(body.get("name") or "").split())[:NAME_MAX]
            if not name:
                return {"ok": False, "error": "The name is empty."}
            if any(s["name"] == name and s["id"] != sid for s in a["saved"]):
                return {"ok": False, "error": "Another spot has this name."}
            ok = self.store.change(key, lambda x: [s.update(name=name) for s in x["saved"] if s["id"] == sid])
        else:
            ok = self.store.change(key, lambda x: x.update(saved=[s for s in x["saved"] if s["id"] != sid]))
        return {"ok": True} if ok else {"ok": False, "error": "Not saved."}
