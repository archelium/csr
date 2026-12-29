"""Where the game is while you are not on a server: closed, no telemetry, menu, joining, connection lost.
The stream names the state itself (game.state), Game.log says how a visit ended. Used by /api/telemetry/live for Kestrel's MAIN.
Keeps the last visit, your last position and the load times, so a crash or a restart of the game loses nothing."""
import json
import os
import time

FILE = "slate_last_session.json"
GAP_S = 15              # no data for that long before the page says so
LOST_S = 300            # how long a lost connection stays the headline
SAVE_S = 30
MIN_LOADS, MAX_LOADS = 3, 40
CAUSES = {"30000": "Timed Out", "30028": "Inactivity", "30024": "Server Not Responding", "30013": "Server Error",
          "30015": "Signed In Elsewhere", "41045": "Timed Out", "41058": "Player Query", "41070": "Timed Out",
          "64004": "Location Not Found", "64008": "Location Not Found", "64010": "Location Not Found",
          "67001": "Server Database", "70003": "Login Timed Out", "70006": "Client Check Failed"}
LEFT = (None, "30016", "30010", "30076")        # you left yourself, or the menu's own channel


def shard_of(snap):
    """The server the stream is connected to, None on the menu's local one or without debug info."""
    s = (((snap or {}).get("game") or {}).get("debug") or {}).get("shard_id")
    return s if isinstance(s, str) and s.startswith("pub_") else None


def lost(end):
    return bool(end) and end.get("code") not in LEFT


def decide(tlm, play, now):
    """None on a server, else "closed", "nodata", "menu", "join" or "lost"."""
    play, snap = play or {}, (tlm or {}).get("snapshot") or {}
    phase, state = play.get("phase"), (tlm or {}).get("state")
    if state == "idle":
        return "closed"
    if state != "live" or not snap:
        return "nodata"
    gs = (snap.get("game") or {}).get("state")
    if gs == "LOADING":
        if phase in ("join", "in") or shard_of(snap):       # "in": the log is a few seconds ahead of the stream
            return "join"
    elif gs != "FRONT_END":                     # IN_GAME, or a build that doesn't send it
        if gs or snap.get("actor") or phase not in ("menu", "join"):
            return None
        if phase == "join":
            return "join"
    end = play.get("end")
    return "lost" if phase == "menu" and lost(end) and now - (end.get("t") or 0) < LOST_S else "menu"


def place_of(snap):
    """{"n": the place, "sys": "nyx"} the stream names, or None."""
    st = ((snap or {}).get("actor") or {}).get("state") or {}
    path = [h for h in ((st.get("location") or {}).get("hierarchy") or []) if isinstance(h, dict) and h.get("display_name")]
    if not path:
        return None
    top = str(path[0].get("id") or path[0]["display_name"])
    for tail in ("SolarSystem", " System"):
        if top.endswith(tail):
            top = top[:-len(tail)]
    return {"n": path[-1]["display_name"], "sys": top.lower() or None}


def typical(secs):
    """[low, high] seconds of a join: the middle 80 % of the known ones."""
    v = sorted(secs)
    if len(v) < MIN_LOADS:
        return None
    cut = len(v) // 10
    return [round(v[cut]), round(v[-1 - cut])]


class Keeper:
    """step() once per poll. `path`: () -> where to keep the last session, None: nowhere."""

    def __init__(self, path=lambda: None, clock=time.time):
        self.path, self.clock = path, clock
        self.st, self.since, self.gap = None, None, None        # what is shown, since when, first poll without data
        self.older = []         # joins from the logs CSR scanned, seconds
        self.d, self.loaded, self.saved, self.kept = {"last": None, "loads": []}, False, 0, None

    def seed(self, sessions, dests):
        """The joins of earlier sessions, oldest first."""
        self.older = [s for x in sessions for d, s in x.get("loads") or [] if d in dests][-MAX_LOADS:]

    def _load(self):
        self.loaded = True
        try:
            with open(self.path() or "", encoding="utf-8") as fh:
                d = json.load(fh)
            if isinstance(d, dict):
                last, loads = d.get("last"), d.get("loads")
                self.d["last"] = last if isinstance(last, dict) and isinstance(last.get("n"), dict) and last.get("t0") else None
                self.d["loads"] = [x for x in loads if isinstance(x, list) and len(x) == 2] if isinstance(loads, list) else []
        except (OSError, ValueError):
            pass

    def _save(self, now, force):
        p, txt = self.path(), json.dumps(self.d)
        if not p or txt == self.kept or not force and now - self.saved < SAVE_S:
            return
        self.saved = now
        try:
            with open(p + ".tmp", "w", encoding="utf-8") as fh:
                fh.write(txt)
            os.replace(p + ".tmp", p)
            self.kept = txt
        except OSError:
            pass

    def _keep(self, tlm, log, play, st, now):
        """The visit in this log, with where you were and the contracts still open."""
        v, old = play.get("visit"), self.d["last"] or {}
        for x in play.get("loads") or []:
            if x not in self.d["loads"]:
                self.d["loads"] = (self.d["loads"] + [x])[-MAX_LOADS:]
        if not v or not v.get("t0"):
            return
        same = old.get("t0") == v["t0"]
        last = dict(v, seen=old.get("seen") if same else None, place=old.get("place") if same else None,
                    open=old.get("open") if same else [])
        if v["t1"] is None and st is None:
            last["seen"] = now
            p = place_of(tlm.get("snapshot"))
            if p:
                last["place"] = dict(p, t=now)
        if not last["place"]:
            p = next((p for p in reversed(log.get("places") or []) if (p.get("t") or 0) >= v["t0"]), None)
            last["place"] = {"n": p["name"], "sys": None, "t": p["t"]} if p else None
        if play.get("phase") != "join":         # a join to another server drops them
            last["open"] = [{"n": c["name"], "o": c.get("objective"), "t": c.get("t")}
                            for c in log.get("contracts") or [] if c.get("status") == "active"]
        self.d["last"] = last

    def step(self, tlm, log, written=None, names=None):
        """The page's `off` block, None on a server."""
        now = self.clock()
        if not self.loaded:
            self._load()
        log = log or {}
        play = log.get("play") or {}
        st = decide(tlm, play, now)
        if st == "nodata":
            self.gap = self.gap or now
            fresh = self.since is None and play.get("phase") == "in"        # CSR itself just started
            if (fresh or self.since is not None and self.st != "nodata") and now - self.gap < GAP_S:
                st = self.st                    # the stream pauses for seconds, also in play
        else:
            self.gap = None
        self._keep(tlm or {}, log, play, st, now)
        changed = self.since is None or st != self.st
        if changed:
            self.st, self.since = st, now
        self._save(now, changed)
        if st is None:
            return None
        end, last = play.get("end") or {}, self.d["last"]
        at = {"join": {"join": play.get("t"), "in": (play.get("visit") or {}).get("t0")}.get(play.get("phase")), "lost": end.get("t"),
              "menu": play.get("t") if play.get("phase") == "menu" else None, "closed": written}.get(st)
        shard = shard_of((tlm or {}).get("snapshot")) if st == "join" else None
        if st == "join" and not shard and play.get("phase") in ("join", "in"):
            shard = (log.get("server") or {}).get("shard")
        if last:
            last = dict(last, name=(names or {}).get(last.get("shard")), t1=last["t1"] or last.get("seen") or written,
                        cause=self.cause(last.get("code")))
        return {"st": st, "age": round(max(0, now - (at or self.since)), 1), "cause": self.cause(end.get("code")) if st == "lost" else None,
                "failed": bool(st == "lost" and end.get("join")), "reason": (tlm or {}).get("reason") or None, "why": (tlm or {}).get("why") or None,
                "shard": shard, "name": (names or {}).get(shard), "last": last, "load": typical((self.older + [s for _, s in self.d["loads"]])[-MAX_LOADS:])}

    @staticmethod
    def cause(code):
        return None if code in LEFT else CAUSES.get(code, "Code " + str(code))
