"""Squad: party members' live positions through a relay of your own (relay/csr_relay.py).

A squad is a code of ten characters. The squad's id on the relay and the key both come out of it, the relay only ever gets
the id. A message is sealed here with AES-256-GCM, Windows' own (bcrypt.dll), and opened on the other members' PCs.
Off until you start or join one, the code is only in memory. Sends every SEND_S, also when you stand still."""
import base64
import ctypes
import hashlib
import hmac
import http.client
import json
import os
import random
import re
import ssl
import threading
import time

import sc_poi_data
import sc_squad_marks
import sc_squad_where

ALPHABET = "0123456789ABCDEFGHJKMNPQRSTVWXYZ"       # no I, L, O, U
CODE_LEN = 10                                       # 50 bits, every guess costs a scrypt run
SEND_S = 1.0
RETRY_MAX_S = 15.0
RETRY_SOON_S = 120.0        # a lost connection is tried again quickly this long, then less and less often
RETRY_SOON = (1.0, 2.5)     # each member at its own moment, and never more often than SEND_S
STALE_S = 8.0               # older than this is a last known position
LOST_S = 60.0               # and older than this no signal
DROP_S = 600.0              # then the member leaves the list
LONGEST_S = 12 * 3600       # a squad ends after this
PAD = 896                   # every message has this size, it says nothing about what's in it
PAD_MAX = 1172              # what a later CSR may send, the relay takes no more
ANSWER_MAX = 64 * 1024
MEMBERS_MAX = 15            # without you
STATES = ("up", "down", "dead")
SEATS = ("foot", "eva", "seat")
PARTS = ("h", "t", "la", "ra", "ll", "rl")          # as in sc_livelog's injuries
LEVELS = ("", "min", "mod", "sev")
# goes up only when an older CSR could not read a message any more. A new field gets a new letter, older ones skip it
VERSION = 1


# ---- the code ----------------------------------------------------------------

def new_code():
    raw = "".join(ALPHABET[b & 31] for b in os.urandom(CODE_LEN))
    return raw[:5] + "-" + raw[5:]


def clean_code(text):
    """The code as typed: small letters, spaces, O for 0, I or L for 1. None when it isn't one."""
    if not isinstance(text, str):
        return None
    raw = re.sub(r"[\s-]", "", text).upper().translate(str.maketrans("OIL", "011"))
    return raw[:5] + "-" + raw[5:] if len(raw) == CODE_LEN and all(c in ALPHABET for c in raw) else None


def keys_of(code):
    """(squad id for the relay, 32 byte key). Slow on purpose, about 0.1 s."""
    root = hashlib.scrypt(code.encode(), salt=b"csr-squad-1", n=2 ** 15, r=8, p=1, maxmem=64 * 1024 * 1024, dklen=32)
    return (hmac.new(root, b"room", hashlib.sha256).hexdigest()[:32], hmac.new(root, b"seal", hashlib.sha256).digest())


# ---- AES-256-GCM out of bcrypt.dll ---------------------------------------------

class _AuthInfo(ctypes.Structure):
    _fields_ = [("cbSize", ctypes.c_ulong), ("dwInfoVersion", ctypes.c_ulong), ("pbNonce", ctypes.c_void_p),
                ("cbNonce", ctypes.c_ulong), ("pbAuthData", ctypes.c_void_p), ("cbAuthData", ctypes.c_ulong),
                ("pbTag", ctypes.c_void_p), ("cbTag", ctypes.c_ulong), ("pbMacContext", ctypes.c_void_p),
                ("cbMacContext", ctypes.c_ulong), ("cbAAD", ctypes.c_ulong), ("cbData", ctypes.c_ulonglong),
                ("dwFlags", ctypes.c_ulong)]


def _dll():
    d = ctypes.WinDLL("bcrypt")
    p, u = ctypes.c_void_p, ctypes.c_ulong
    d.BCryptOpenAlgorithmProvider.argtypes = [ctypes.POINTER(p), ctypes.c_wchar_p, ctypes.c_wchar_p, u]
    d.BCryptSetProperty.argtypes = [p, ctypes.c_wchar_p, p, u, u]
    d.BCryptGenerateSymmetricKey.argtypes = [p, ctypes.POINTER(p), p, u, p, u, u]
    for f in (d.BCryptEncrypt, d.BCryptDecrypt):
        f.argtypes = [p, p, u, p, p, u, p, u, ctypes.POINTER(u), u]
    d.BCryptDestroyKey.argtypes = [p]
    d.BCryptCloseAlgorithmProvider.argtypes = [p, u]
    for f in (d.BCryptOpenAlgorithmProvider, d.BCryptSetProperty, d.BCryptGenerateSymmetricKey, d.BCryptEncrypt,
              d.BCryptDecrypt, d.BCryptDestroyKey, d.BCryptCloseAlgorithmProvider):
        f.restype = ctypes.c_long
    return d


class Aes:
    """AES-GCM with a 12 byte nonce and a 16 byte tag."""

    def __init__(self, key):
        self.d, self.alg, self.key = _dll(), ctypes.c_void_p(), ctypes.c_void_p()
        self.lock = threading.Lock()
        self._ok(self.d.BCryptOpenAlgorithmProvider(ctypes.byref(self.alg), "AES", None, 0))
        mode = ctypes.create_unicode_buffer("ChainingModeGCM")
        self._ok(self.d.BCryptSetProperty(self.alg, "ChainingMode", mode, ctypes.sizeof(mode), 0))
        self._ok(self.d.BCryptGenerateSymmetricKey(self.alg, ctypes.byref(self.key), None, 0, key, len(key), 0))

    @staticmethod
    def _ok(status):
        if status:
            raise OSError(f"bcrypt 0x{status & 0xffffffff:08x}")

    def _run(self, fn, nonce, data, aad, tag):
        n, a = ctypes.create_string_buffer(nonce, 12), ctypes.create_string_buffer(aad, max(1, len(aad)))
        i = _AuthInfo(cbSize=ctypes.sizeof(_AuthInfo), dwInfoVersion=1, cbNonce=12, cbAuthData=len(aad), cbTag=16,
                      pbNonce=ctypes.addressof(n), pbAuthData=ctypes.addressof(a), pbTag=ctypes.addressof(tag))
        out, done = ctypes.create_string_buffer(max(1, len(data))), ctypes.c_ulong()
        with self.lock:
            st = fn(self.key, data, len(data), ctypes.byref(i), None, 0, out, len(data), ctypes.byref(done), 0)
        return st, out.raw[:done.value]

    def seal(self, nonce, data, aad):
        tag = ctypes.create_string_buffer(16)
        st, out = self._run(self.d.BCryptEncrypt, nonce, data, aad, tag)
        self._ok(st)
        return out + tag.raw

    def open(self, nonce, sealed, aad):
        """The text, None when a single bit of it was changed or the key is another one."""
        if len(sealed) < 16:
            return None
        st, out = self._run(self.d.BCryptDecrypt, nonce, sealed[:-16], aad, ctypes.create_string_buffer(sealed[-16:], 16))
        return None if st else out

    def close(self):
        with self.lock:
            if self.key:
                self.d.BCryptDestroyKey(self.key)
                self.d.BCryptCloseAlgorithmProvider(self.alg, 0)
                self.key = self.alg = None


# ---- one message ---------------------------------------------------------------

def shard_mark(shard):
    """Says whether two members are on the same server, not on which."""
    return hashlib.sha256(b"csr-shard " + shard.encode()).hexdigest()[:8] if shard else None


def _status(me):
    """The second half of a message, only with Full Status. What isn't known stays out."""
    inj = me.get("injuries") or {}
    out = {"h": me.get("st"), "hp": me.get("hp"), "o": me.get("o2"), "hr": me.get("hr"),
           "i": "".join(str(LEVELS.index(inj.get(p) or "")) for p in PARTS).rstrip("0") or None,
           "g": me.get("hand"), "g1": me.get("primary"), "g2": me.get("secondary"), "g3": me.get("sidearm"),
           "m": me.get("mags"), "md": me.get("med"), "ox": me.get("oxy"), "th": me.get("throw"),
           "w": me.get("seat"), "sh": me.get("ship"), "r": me.get("role")}
    out = {k: round(v) if isinstance(v, float) else v[:40] if isinstance(v, str) else v for k, v in out.items() if v not in (None, "")}
    return out


def pack(seq, me, bye=False, marks=None):
    """`me`: {"name", "body", "x", "y", "z" (km, the planet's turning frame), "age", "look" (degrees from north, optional), "shard", "place", "space" (sc_squad_where)} and, with "full", what
    _status() takes. `marks`: sc_squad_marks.Marks.out(). Nothing else goes out."""
    at = me.get("body") and [round(me[k], 4) for k in "xyz"]
    msg = {"v": VERSION, "q": seq, "n": (me.get("name") or "").encode()[:60].decode(errors="ignore"), "s": shard_mark(me.get("shard"))}
    if bye:
        msg = {"v": VERSION, "q": seq, "x": 1}
    elif at:
        msg.update(b=me["body"], p=at, a=round(me.get("age") or 0, 1))
        if me.get("look") is not None:
            msg["d"] = round(me["look"]) % 360
    if me.get("space") and not bye:
        msg["w"] = sc_squad_where.write_space(me["space"])
    if me.get("place") and not bye:
        msg["l"] = me["place"]
    if me.get("full") and not bye:
        msg["f"] = _status(me)
    if marks and not bye:
        msg.update({k: marks[k] for k in ("kb", "k", "r") if k in marks})
    # too long names cost the least important part, never the position
    for drop in (None, "note", "g2", "g1", "g3", "sh", "r", "g", "l", "w"):
        (msg if drop in ("l", "w") else msg.get("f", {})).pop(drop, None)
        if drop == "note" and "k" in msg:
            msg["k"] = [r[:8] for r in msg["k"]]
        raw = json.dumps(msg, ensure_ascii=False, separators=(",", ":")).encode()
        if len(raw) <= PAD:
            break
    else:
        raise ValueError("message too long")
    return raw.ljust(PAD)


def _num(v, most):
    return isinstance(v, (int, float)) and not isinstance(v, bool) and -most <= v <= most      # NaN and infinity fail too


def _whole(v, most):
    return v if isinstance(v, int) and not isinstance(v, bool) and 0 <= v <= most else None


def _word(v):
    return v if isinstance(v, str) and re.fullmatch(r"[\w .'-]{1,40}", v) else None


def read_status(f):
    """A member's status, every value checked on its own. None when they share only the position."""
    if not isinstance(f, dict):
        return None
    m, i = f.get("m"), f.get("i")
    m = m if isinstance(m, list) and len(m) == 2 and all(_whole(v, 99) is not None for v in m) and m[1] <= m[0] else None
    i = i if isinstance(i, str) and re.fullmatch(r"[0-3]{0,6}", i) else ""
    return {"st": f.get("h") if f.get("h") in STATES else None, "hp": _whole(f.get("hp"), 100), "o2": _whole(f.get("o"), 100),
            "hr": _whole(f.get("hr"), 400), "injuries": {p: LEVELS[int(v)] for p, v in zip(PARTS, i) if v != "0"},
            "hand": _word(f.get("g")), "primary": _word(f.get("g1")), "secondary": _word(f.get("g2")), "sidearm": _word(f.get("g3")),
            "mags": m, "med": _whole(f.get("md"), 99), "oxy": _whole(f.get("ox"), 99), "throw": _whole(f.get("th"), 99),
            "seat": f.get("w") if f.get("w") in SEATS else None, "ship": _word(f.get("sh")), "role": _word(f.get("r"))}


def unpack(raw):
    """A member's message, checked field by field. None for anything odd."""
    try:
        q = json.loads(raw)
    except (ValueError, RecursionError):
        return None
    if not isinstance(q, dict) or q.get("v") != VERSION or not isinstance(q.get("q"), int) or not 0 < q["q"] < 2 ** 53:
        return None
    name = q.get("n") if isinstance(q.get("n"), str) else ""
    out = {"seq": q["q"], "name": re.sub(r"[^\w .-]", "", name)[:40] or "UNKNOWN",
           "status": read_status(q.get("f")),
           "shard": q["s"] if isinstance(q.get("s"), str) and re.fullmatch(r"[0-9a-f]{8}", q["s"]) else None,
           "place": sc_squad_where.read_place(q.get("l")), "space": None, "body": None, "at": None, "look": None, "age": 0.0, "bye": q.get("x") == 1, **sc_squad_marks.read_marks(q)}
    b, p, a = q.get("b"), q.get("p"), q.get("a")
    if isinstance(b, str) and b in sc_poi_data.BODIES and isinstance(p, list) and len(p) == 3 and _num(a, 1e6) and a >= 0 \
            and all(_num(v, 3 * sc_poi_data.BODIES[b]["r"]) for v in p):
        out.update(body=b, at=tuple(float(v) for v in p), age=float(a), look=_whole(q.get("d"), 359))
    far = sc_squad_where.read_space(q.get("w"))
    if far and (out["at"] is None or far["age"] < out["age"]):      # they left the body, its reading is only for an older CSR
        out.update(space=far, age=far["age"], body=None, at=None, look=None)
    return out


# ---- the relay's address -------------------------------------------------------

LINK_RE = re.compile(r"(https?)://([a-z0-9](?:[a-z0-9.-]{0,251}[a-z0-9])?)(?::([0-9]{1,5}))?/?#([A-Za-z0-9_-]{20,128})", re.I)


def parse_link(link):
    """(https?, host, port, relay key) out of https://host#key. None when it isn't one. Without https only on this PC. Nothing but
    host, port and key: no user, path or query."""
    m = LINK_RE.fullmatch(link.strip()) if isinstance(link, str) and len(link) < 500 else None
    if not m:
        return None
    tls, host, port = m.group(1).lower() == "https", m.group(2).lower(), m.group(3) and int(m.group(3))
    if ".." in host or not (tls or host in ("127.0.0.1", "localhost")) or port is not None and not 0 < port < 65536:
        return None
    return tls, host, port, m.group(4)


def link_host(link):
    """The part of a link that may be shown: the host, with a port of its own."""
    at = parse_link(link)
    return at and at[1] + (f":{at[2]}" if at[2] else "")


def _check(at):
    """Four signs after the key. A chat that swallowed a sign of it is noticed before anything is saved."""
    return hashlib.sha256(f"{at[1]}|{at[2] or ''}|{at[3]}".encode()).hexdigest()[:4]


def invite(code, link):
    """One line for a chat with the uplink and the code. Without https:// no chat makes a preview of it."""
    at = parse_link(link)
    return f"CSR Squad {code} {'' if at[0] else 'http://'}{link_host(link)}#{at[3]}.{_check(at)}"


INVITE_RE = re.compile(r"^[ \t]+`?((?:https?://)?[^\s#`]{3,300}#[^\s`]{1,200})", re.I)


def invite_link(rest):
    """The link out of what follows the code in a text: (link, True), (None, False) for a broken one, (None, True) without any."""
    m = INVITE_RE.match(rest)
    if not m:
        return None, True
    text, _, check = m.group(1).rpartition(".")
    link = text if "://" in text else "https://" + text
    at = parse_link(link) if "#" in text else None
    return (link, True) if at and check.lower() == _check(at) else (None, False)


ERRORS = {403: "Uplink key is wrong.", 409: "Squad is full.", 429: "Uplink is busy.", 503: "Uplink is full."}


class Squad:
    """One squad you are in. `me_fn` gives what pack() takes, it is asked every SEND_S."""

    def __init__(self, link, code, me_fn, now=time.monotonic, ctx=None):
        self.link, self.code = parse_link(link), clean_code(code)
        if not self.link:
            raise ValueError("Uplink link is wrong.")
        if not self.code:
            raise ValueError("Squad code is wrong.")
        self.me_fn, self.now, self.ctx = me_fn, now, ctx or ssl.create_default_context()
        self.room, key = keys_of(self.code)
        self.aes = Aes(key)
        self.id = os.urandom(8).hex()
        self.seq, self.t0 = 0, now()
        self.marks = sc_squad_marks.Marks(self.id[:6])
        self.wake = threading.Event()
        self.members = {}           # id: {"n", "m": message, "t": when the reading was made, "seen"}
        self.error, self.trip = None, None
        self.refused = False        # the last try got an answer that asks to stay away
        self.lock = threading.Lock()
        self.conn = None
        self.stop = threading.Event()
        self.thread = None
        self.shard = None

    # -- wire --

    def _aad(self, member):
        return f"{VERSION}|{self.room}|{member}".encode()

    def seal(self, me, bye=False):
        self.seq += 1
        nonce = os.urandom(12)
        with self.lock:
            marks = None if bye else self.marks.out(self.now())
        return base64.b64encode(nonce + self.aes.seal(nonce, pack(self.seq, me, bye, marks), self._aad(self.id))).decode()

    def _post(self, sealed):
        tls, host, port, key = self.link
        body = json.dumps({"r": self.room, "m": self.id, "d": sealed})
        for again in (True, False):
            fresh = self.conn is None
            if fresh:
                self.conn = (http.client.HTTPSConnection(host, port, timeout=5, context=self.ctx)
                             if tls else http.client.HTTPConnection(host, port, timeout=5))
            try:
                self.conn.request("POST", "/v1/squad", body, {"Authorization": "Bearer " + key, "Content-Type": "application/json", "User-Agent": "CSR-Squad"})
                r = self.conn.getresponse()
                raw = r.read(ANSWER_MAX + 1)
                if r.status != 200 or len(raw) > ANSWER_MAX or r.will_close:
                    self._drop()
                return r.status, raw
            except (OSError, http.client.HTTPException):
                self._drop()
                if fresh or not again:      # a kept connection may have been closed meanwhile, once more on a new one
                    raise

    def _drop(self):
        if self.conn:
            self.conn.close()
            self.conn = None

    def step(self):
        """One exchange. True when it worked."""
        t, self.refused = self.now(), False
        try:
            me = self.me_fn() or {}
            self.shard = shard_mark(me.get("shard"))
            with self.lock:
                self.marks.tick(t, me.get("body"), me.get("body") and [me[k] for k in "xyz"])
            status, raw = self._post(self.seal(me))
            if status == 200:
                self.take(json.loads(raw)["m"], self.now())
                self.error = None
            else:
                self.refused = status in ERRORS
                # a proxy in front answers for itself too. The relay's own refusal is an empty object
                self.error = "Blocked on the way to the uplink." if status == 403 and raw != b"{}" else ERRORS.get(status, "Uplink doesn't work.")
        except (OSError, http.client.HTTPException, ValueError, KeyError, TypeError, AttributeError):
            self.error = "No connection to the uplink."
        self.trip = self.now() - t
        return self.error is None

    def take(self, got, t):
        """Everyone else's sealed positions. An old one sent again is dropped by its number."""
        with self.lock:
            for mid, v in list(got.items())[:64]:
                try:
                    if not re.fullmatch(r"[0-9a-f]{16}", mid) or mid == self.id:
                        continue
                    late, raw = v[0], base64.b64decode(v[1], validate=True)
                    text = self.aes.open(raw[:12], raw[12:], self._aad(mid)) if 12 + 16 < len(raw) <= 12 + PAD_MAX + 16 else None
                    m = unpack(text) if text else None
                    if not m or not _num(late, 1e6) or late < 0:
                        continue
                except (ValueError, TypeError, IndexError, KeyError):
                    continue
                old = self.members.get(mid)
                if old and m["seq"] <= old["m"]["seq"] or m["bye"] and not old:
                    continue
                if m["bye"]:                # off the list, the number is kept so an old position can't bring the member back
                    old.update(m=dict(old["m"], seq=m["seq"], name=""), n=None, seen=t)
                    self.marks.left(mid[:6])
                    continue
                if not old:
                    # back after a restart of CSR: a new id, the same name and number
                    twin = next((k for k, o in self.members.items() if o["n"] and o["m"]["name"] == m["name"] and t - o["seen"] > 3), None)
                    n = self.members.pop(twin)["n"] if twin else next(
                        (i for i in range(1, MEMBERS_MAX + 1) if i not in {o["n"] for o in self.members.values()}), None)
                    if n is None:
                        continue
                else:
                    n = old["n"]
                seen = t - late / 1000
                if not (m["shard"] and self.shard) or m["shard"] == self.shard:     # another server is another world
                    self.marks.take(mid[:6], m, seen)
                self.members[mid] = {"n": n, "m": m, "seen": seen, "t": seen - m["age"]}
            for mid in [k for k, o in self.members.items() if t - o["seen"] > DROP_S]:
                del self.members[mid]

    def state(self):
        """For the page: the squad without you, by number."""
        t, out = self.now(), []
        with self.lock:
            for mid, o in self.members.items():
                m, quiet = o["m"], t - o["seen"]
                if o["n"] is None:
                    continue
                age = t - o["t"] if m["at"] or m["space"] else quiet
                x, y, z = m["at"] or (None, None, None)
                far = m["space"] and {"sys": m["space"]["sys"], **dict(zip("xyz", m["space"]["at"]))}
                out.append({"id": mid, "n": o["n"], "name": m["name"], "status": m["status"], "place": m["place"], "space": far, "body": m["body"], "x": x, "y": y, "z": z, "look": m["look"],
                            "age": round(age, 1), "link": "live" if age <= STALE_S else "stale" if quiet <= LOST_S else "lost",
                            "shard": None if not (m["shard"] and self.shard) else "same" if m["shard"] == self.shard else "other"})
            marks = self.marks.state(t, {k[:6]: o["n"] for k, o in self.members.items() if o["n"]})
        return {"on": not self.stop.is_set(), "code": self.code, "marks": marks, "error": self.error, "members": sorted(out, key=lambda o: o["n"])}

    # -- markers, they go out at once --

    def mark(self, kind, body, at, to=None, note="", rough=False):
        """A marker on the map. `to`: a member's number, None for everyone. `rough`: outside a building. Returns its ref."""
        with self.lock:
            who = next((k[:6] for k, o in self.members.items() if o["n"] == to), None) if to else None
            if to and not who:
                raise ValueError("That member has left.")
            ref = self.marks.add(kind, body, at, self.now(), who, note, rough)
        self.wake.set()
        return ref

    def unmark(self, ref):
        with self.lock:
            ok = self.marks.drop(ref)
        self.wake.set()
        return ok

    def answer(self, ref, what):
        with self.lock:
            ok = self.marks.answer(ref, what, self.now())
        self.wake.set()
        return ok

    # -- life --

    def start(self):
        self.thread = threading.Thread(target=self._run, daemon=True, name="squad")
        self.thread.start()
        return self

    def _run(self):
        wait, good = SEND_S, self.now()
        while not self.stop.is_set() and self.now() - self.t0 < LONGEST_S:
            t = self.now()
            if self.step():
                wait, good = SEND_S, self.now()
            elif not self.refused and self.now() - good < RETRY_SOON_S:
                wait = random.uniform(*RETRY_SOON)
            else:
                wait = min(RETRY_MAX_S, wait * 2) * random.uniform(.8, 1.2)
            self.wake.wait(max(.05, wait - (self.now() - t)))
            if self.wake.is_set():
                self.wake.clear()
                self.stop.wait(.15)         # two taps in a row make one message
        self.stop.set()
        self._bye()
        self._drop()
        self.aes.close()

    def _bye(self):
        """Off the others' lists at once, however it ended. Without it they keep the last position for minutes."""
        for wait in (.5, 1.5, 0):
            try:
                if self._post(self.seal({}, True))[0] == 200:
                    return
            except (OSError, http.client.HTTPException):
                pass
            time.sleep(wait)

    def leave(self, wait=0):
        self.stop.set()
        self.wake.set()
        if self.thread and wait:
            self.thread.join(wait)
