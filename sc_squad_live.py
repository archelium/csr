"""The squad you are in, for Kestrel: starts and joins one, says about you what you agreed to share, and ends it.

Off without an uplink, the link of a relay: from CSR's settings or out of an invite, after a yes on Kestrel. The code and the others' data are only in memory. sc_squad.py talks to the relay."""
import re
import secrets
import threading
import time

import sc_squad
import sc_squad_where

CODE_RES = [re.compile(rf"(?<![0-9A-Za-z-])([0-9A-Za-z]{{5}}){dash}([0-9A-Za-z]{{5}})(?![0-9A-Za-z-])") for dash in ("-", "")]
CLOSED_S = 300          # the game may crash and come back, then the squad goes on
GROUND_S = 600          # an older position isn't sent any more
LOOK_S = 6
GONE_S = 5              # no vitals this long while downed: dead
SAID = {"NO_RELAY": "No Squad Uplink in CSR's settings.", "NO_NAME": "Join a server first.", "NO_CODE": "No squad code on the PC's clipboard.",
        "BUSY": "The clipboard is in use. Try again.", "BROKEN": "That invite isn't complete. Copy it again.", "LATE": "Paste the invite again.", "NOT_SAVED": "CSR couldn't save the uplink.", "BAD_CODE": "That's not a squad code.", "ON": "You're in a squad already.", "OFF": "You're in no squad.",
        "NO_PLACE": "Your position isn't known.", "NO_UPLINK": "This code needs an uplink. Ask for the whole invite.", "GONE": "That's gone already.", "BAD": "Bad request."}


ASK_S = 120             # a question about an uplink is open this long


def find_code(text):
    """The squad code in a chat line, None without one. With its dash, else ten signs in a row with a digit among them."""
    for rx in CODE_RES:
        for m in rx.finditer(text or ""):
            code = sc_squad.clean_code(m.group(1) + m.group(2)) if rx is CODE_RES[0] or re.search(r"\d", m.group(0)) else None
            if code:
                return code
    return None


def find_invite(text):
    """(code, link, whole) out of a chat line. link is None without an uplink in it, whole False when the one in it is broken."""
    code = find_code(text)
    if not code:
        return None, None, True
    m = re.search(re.escape(code[:5]) + "-?" + re.escape(code[-5:]), text, re.I)       # find_code() may have read an O as a zero
    link, whole = sc_squad.invite_link(text[m.end():]) if m else (None, True)
    return code, link, whole


class Life:
    """up, down or dead out of the telemetry's events and health. None before health was seen."""

    def __init__(self):
        self.st, self.seen, self.up_at, self.gone_at = None, None, None, None

    def step(self, events, vitals, now):
        new = [e for e in events or [] if self.seen is not None and e.get("t", 0) > self.seen]
        self.seen = max([e.get("t", 0) for e in events or []] + [self.seen or 0])
        hp = ((vitals or {}).get("health") or {}).get("current")
        for e in new:
            kind = str(e.get("type"))
            self.st = "down" if "DOWNED" in kind else "up" if "RESPAWN" in kind else "dead" if "DEAD" in kind else self.st
        self.gone_at = None if vitals else self.gone_at or now
        if hp is not None and hp > 0:
            self.up_at = self.up_at or now
            if self.st is None or self.st == "dead" or self.st == "down" and now - self.up_at >= 2:
                self.st = "up"
        else:
            self.up_at = None
            if hp == 0 and self.st == "up":
                self.st = "down"
            elif self.st == "down" and self.gone_at and now - self.gone_at >= GONE_S:
                self.st = "dead"
        return self.st


def _num(v):
    return v if isinstance(v, (int, float)) and not isinstance(v, bool) and v == v and abs(v) < 1e9 else None


def _part(v, most=100):
    """A gauge as whole percent."""
    cur, top = _num((v or {}).get("current")), _num((v or {}).get("max"))
    if cur is None:
        return None
    return max(0, min(100, round(cur * 100 if top is not None and top <= 1.0001 else cur)))


def carried(log):
    """What the log says you carry, by the names of the fields in sc_squad."""
    lo = {k: str(v) for k, v in (log.get("loadout") or {}).items() if v and v != "Default"}
    if not lo:
        return {}
    pens = [v.lower() for k, v in lo.items() if re.fullmatch(r"(med|oxy)Pen_attach_\d+", k)]
    return {"hand": lo.get("weapon_attach_hand_right"), "primary": lo.get("wep_stocked_3"), "secondary": lo.get("wep_stocked_2"), "sidearm": lo.get("wep_sidearm"),
            "mags": log.get("spare"), "med": sum("consumable_healing" in v for v in pens), "oxy": sum("consumable_oxygen" in v for v in pens),
            "throw": sum(bool(re.fullmatch(r"grenade_attach_\d+", k)) for k in lo)}


def about_me(snapshot, log, ground, facing, life, full, now, space=None):
    """What sc_squad.pack() may send. ground and facing as sc_screen.Reader has them, space from sc_squad_where.Space."""
    actor = (snapshot or {}).get("actor") or {}
    st, vit = actor.get("state") or {}, actor.get("vitals") or {}
    shard = (log.get("server") or {}).get("shard")
    me = {"name": log.get("me"), "shard": shard, "full": full, "place": sc_squad_where.place_of(snapshot)}
    if space and not (ground and ground.get("id") == shard and ground["t"] >= space["t"] - 5):       # on a body its ground says more
        me["space"] = {**space, "age": now - space["t"]}
    if ground and ground.get("id") == shard and now - ground["t"] <= GROUND_S and not sc_squad_where.left(ground, me["place"], now):
        me.update(body=ground["body"], x=ground["x"], y=ground["y"], z=ground["z"], age=max(0, now - ground["t"]))
        if facing and facing.get("id") == shard and facing.get("body") == ground["body"] and now - facing["t"] <= LOOK_S:
            me["look"] = facing["head"]
    if full:
        seat = {"ON_FOOT": "foot", "EVA": "eva", "SEATED": "seat"}.get(str(st.get("locomotion") or "").upper())
        ship = (((snapshot or {}).get("vehicle") or {}).get("state") or {}).get("class_name") if seat == "seat" else None
        head = _num(((((((snapshot or {}).get("vehicle") or {}).get("state") or {}).get("flight") or {}).get("instruments") or {}).get("heading")))
        if ship and me.get("body") and head is not None:       # where the ship points says more than where you look
            me["look"] = head % 360
        me.update(carried(log), st=life, hp=_part(vit.get("health")), o2=_part(vit.get("oxygen")), hr=_num(vit.get("heart_rate")), injuries=log.get("injuries"),
                  seat=seat, ship=ship, role=str(st.get("crew_role") or "").lower() or None if seat == "seat" else None)
    return me


class Keeper:
    """One squad at a time. link() is the relay link, live() the telemetry, log() the log state, reader() sc_screen's Reader or None,
    running() whether the game runs (None: unknown), full() what you share."""

    def __init__(self, link, live, log, reader, running, full, set_full, read_clip, write_clip, now=time.time, make=sc_squad.Squad, set_link=lambda link: None):
        self.link, self.live, self.log, self.reader, self.running = link, live, log, reader, running
        self.full, self.set_full, self.read_clip, self.write_clip = full, set_full, read_clip, write_clip
        self.now, self.make, self.set_link = now, make, set_link
        self.asked = None           # an uplink out of an invite, until the person on Kestrel says yes or no
        self.used = None
        self.squad, self.life, self.lock, self.space = None, Life(), threading.Lock(), sc_squad_where.Space()
        self.party = self.seq = self.closed = None

    # -- you --

    def me(self):
        """Asked by the squad's thread every second. Also ends the squad when the party or the game ended."""
        now, log, live = self.now(), self.log() or {}, self.live() or {}
        snap, r = live.get("snapshot") or {}, self.reader()
        self.life.step(live.get("events"), (snap.get("actor") or {}).get("vitals"), now)
        if self._over(log, now) and self.squad:
            self.squad.stop.set()
        far = self.space.step(snap, getattr(r, "pos", None), (log.get("server") or {}).get("shard"), now)
        return about_me(snap, log, r and r.ground, r and r.facing, self.life.st, bool(self.full()), now, far)

    def _over(self, log, now):
        if self.running() is False:
            self.closed = self.closed or now
            return now - self.closed > CLOSED_S
        self.closed = None
        inside, seq = bool((log.get("party") or {}).get("in")), log.get("seq") or 0
        if self.seq is not None and seq < self.seq:         # a new log, the game was started again
            self.party = None
        self.seq = seq
        left = self.party is True and not inside
        self.party = inside or (None if self.party is None else self.party and not left)
        return left

    # -- commands --

    def _no(self, why, text=None):
        return {"ok": False, "status": why, "message": text or SAID.get(why, "")}

    def _on(self):
        return self.squad if self.squad and not self.squad.stop.is_set() else None

    def _start(self, code):
        if not self.link():
            return self._no("NO_RELAY")
        if self._on():
            return self._no("ON")
        if not (self.log() or {}).get("me"):
            return self._no("NO_NAME")
        self.life, self.party, self.seq, self.closed = Life(), None, None, None
        try:
            self.used = self.link()
            self.squad = self.make(self.used, code, self.me)
        except ValueError as e:
            return self._no("BAD", str(e))
        self.squad.start()
        return {"ok": True, "status": "OK", "squad": self.state()}

    def do(self, body):
        body = body if isinstance(body, dict) else {}
        what = body.get("do")
        with self.lock:
            if what == "create":
                return self._start(sc_squad.new_code())
            if what == "join":
                code = sc_squad.clean_code(body.get("code"))
                return self._start(code) if code else self._no("BAD_CODE")
            if what == "paste":             # looked at once, at this tap. Only a code and a host leave the PC, never the key
                return self._paste()
            if what in ("accept", "decline"):
                return self._answer_uplink(what == "accept", body.get("ask"))
            if what == "share" and isinstance(body.get("full"), bool):
                self.set_full(body["full"])
                return {"ok": True, "status": "OK", "squad": self.state()}
            q = self._on()
            if not q:
                return self._no("OFF" if what in ("leave", "copy", "mark", "unmark", "answer") else "BAD")
            if what == "leave":
                q.leave()
                self.squad = None
                return {"ok": True, "status": "OK", "squad": self.state()}
            if what == "copy":
                return {"ok": True, "status": "OK"} if self.write_clip(sc_squad.invite(q.code, self.link() or self.used)) else self._no("BUSY")
            if what == "mark":
                return self._mark(q, body)
            if what in ("unmark", "answer"):
                ok = q.unmark(body.get("ref")) if what == "unmark" else q.answer(body.get("ref"), body.get("says"))
                return {"ok": True, "status": "OK", "squad": self.state()} if ok else self._no("GONE")
        return self._no("BAD")

    def _paste(self):
        self.asked = None
        text = self.read_clip()
        code, link, whole = find_invite(text or "")
        if not code:
            return self._no("BUSY" if text is None else "NO_CODE")
        if not whole:
            return self._no("BROKEN")
        if link and sc_squad.parse_link(link) != sc_squad.parse_link(self.link()):
            if self._on():
                return self._no("ON")
            self.asked = {"id": secrets.token_hex(8), "link": link, "code": code, "t": self.now()}
            return {"ok": True, "status": "ASK", "ask": self.asked["id"], "host": sc_squad.link_host(link), "replaces": sc_squad.link_host(self.link() or "")}
        return {"ok": True, "status": "OK", "code": code} if self.link() else self._no("NO_UPLINK")

    def _answer_uplink(self, yes, which):
        """The only way an uplink out of an invite gets saved. Nothing has asked its server anything before."""
        a, self.asked = self.asked, None
        if not a or which != a["id"] or self.now() - a["t"] > ASK_S:
            return self._no("LATE")
        if not yes:
            return {"ok": True, "status": "OK", "squad": self.state()}
        if self._on():
            return self._no("ON")
        self.set_link(a["link"])
        if self.link() != a["link"]:
            return self._no("NOT_SAVED")
        r = self._start(a["code"])
        return r if r["ok"] else {**r, "code": a["code"], "squad": self.state()}       # saved, but not on a server yet: the code waits on the page

    def _mark(self, q, body):
        """A marker at x, y, z (km) on "body", without them where you are."""
        at, on, rough = [body.get(k) for k in "xyz"], body.get("body"), bool(body.get("rough"))
        if at == [None] * 3:
            r = self.reader()
            g = r and r.ground
            if not g or self.now() - g["t"] > 60:
                return self._no("NO_PLACE")
            at, on, rough = [g[k] for k in "xyz"], g["body"], False
        if any(_num(v) is None for v in at) or body.get("to") is not None and not isinstance(body["to"], int):
            return self._no("BAD")
        try:
            ref = q.mark(body.get("kind"), on, at, body.get("to"), body.get("note") or "", rough)
        except (ValueError, TypeError) as e:
            return self._no("BAD", str(e))
        return {"ok": True, "status": "OK", "ref": ref, "squad": self.state()}

    def state(self):
        """For the page. uplink: there is one. Without it Kestrel only offers to paste an invite."""
        q = self._on()
        out = {"on": False, "full": bool(self.full()), "uplink": bool(self.link())}
        return dict(q.state(), **{"on": True, "full": out["full"], "uplink": True}) if q else out

    def classes(self):
        """The item classes in it, for their names."""
        q = self._on()
        out = set()
        for m in q.state()["members"] if q else ():
            out |= {m["status"][k] for k in ("hand", "primary", "secondary", "sidearm") if m["status"] and m["status"][k]}
        return out

    def close(self):
        """CSR ends: say goodbye, for a second at most."""
        q = self._on()
        if q:
            q.leave(wait=1)
