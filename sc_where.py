"""Where you are: a star-system position as a spot on a planet or moon, and /showlocation off the clipboard.

A planet turns, a star-system position only becomes a spot on the ground with its angle at that moment. The game's files
have the hours per turn, not the angle. It is measured: r_displayinfo prints your position from the star and from the
planet's centre at once (sc_screen), the difference is the angle. One look is enough, it is kept in a small file."""
import ctypes
import itertools
import json
import math
import os
import re
import threading
import time

import sc_poi_data

BODIES = sc_poi_data.BODIES
#: angle in degrees at a moment in unix seconds, both measured. Good enough for a position
TURN = {"Nyx I": (346.0730602709338, 1798167655), "microTech": (118.74694122607491, 1798369569.1270046)}
#: angles at SUN_T after VerseTime (github.com/dydrmr/VerseTime), only for sunrise and sunset. They fit both of
#: TURN within 0.1 degrees, which is 1.7 km on the ground: too much for a position. Pyro's don't fit, so it waits for a reading
SUN_T = 1577836800          # 2020-01-01 UTC
SUN = {"ArcCorp": 178.718, "Crusader": 242.311, "Hurston": 117.481, "Aberdeen": 288.981, "Arial": 23.738,
       "Calliope": 204.335, "Cellin": 30.531, "Clio": 15.42, "Daymar": 117.482, "Euterpe": 162.554,
       "Ita": 233.818, "Lyria": 175.383, "Magda": 207.217, "Wala": 24.841, "Yela": 1.832}
NEAR = (.9, 1.35)           # how far from the middle still counts as there, in radii
CLIP_TRY_S = 3.0            # how long to keep trying when another program has the clipboard open
CLIP_S = .05                # between looks at the clipboard's change number. The planet moves 35 m in that time
SHOW_RE = re.compile(r"\s*Coordinates:\s*x:\s*(-?\d+(?:\.\d+)?)\s+y:\s*(-?\d+(?:\.\d+)?)\s+z:\s*(-?\d+(?:\.\d+)?)\s*")


def parse_showlocation(text):
    """(x, y, z) in Gm from the star out of what /showlocation copies, None for any other text."""
    m = SHOW_RE.fullmatch(text or "")
    return tuple(float(v) / 1e9 for v in m.groups()) if m else None


def from_centre(body, pos):
    """A star-system position in Gm as km from the body's middle, not turned."""
    return tuple((p - c) * 1e6 for p, c in zip(pos, BODIES[body]["c"]))


def at_radius(body, km):
    return NEAR[0] * BODIES[body]["r"] < km < NEAR[1] * BODIES[body]["r"]


def body_at(pos, system=None):
    """The planet or moon at a star-system position in Gm, None in space. system: only look in that one."""
    near = [(d / b["r"], n) for n, b in BODIES.items() if system in (None, b["sys"])
            for d in (math.hypot(*from_centre(n, pos)),) if at_radius(n, d)]
    return min(near)[1] if near else None


def sun_turns(measured=None):
    """{body: (angle, moment)} for sunrise and sunset. A measured angle wins."""
    return {**{n: (a, SUN_T) for n, a in SUN.items()}, **TURN, **(measured or {})}


class Turns:
    """How far each planet and moon has turned. Known for Nyx I and microTech, measured for the others."""

    def __init__(self, path=None):
        self.path, self.map = path, dict(TURN)
        try:
            with open(path or "", encoding="utf-8") as fh:
                for n, v in json.load(fh).items():
                    if n in BODIES and isinstance(v, list) and len(v) == 2:
                        self.map[n] = (float(v[0]), float(v[1]))
        except (OSError, ValueError, TypeError, AttributeError):
            pass

    def angle(self, body, t):
        """Degrees at t in unix seconds, None while unknown."""
        if body not in self.map:
            return None
        a, t0 = self.map[body]
        h = BODIES[body]["h"]
        return (a + ((t - t0) / (h * 3600) * 360 if h else 0)) % 360

    def ground(self, body, pos, t):
        """A star-system position in Gm at t as km from the body's middle in its own turning frame, None while its turn is unknown."""
        a = self.angle(body, t)
        if a is None:
            return None
        x, y, z = from_centre(body, pos)
        a = math.atan2(y, x) - math.radians(a)
        h = math.hypot(x, y)
        return (h * math.cos(a), h * math.sin(a), z)

    def drift(self, body, secs):
        """km the ground moves in so many seconds, at the equator."""
        h = BODIES[body]["h"]
        return 2 * math.pi * BODIES[body]["r"] / (h * 3600) * secs if h else 0.0

    def measure(self, body, pos, ground, t):
        """Learn the angle from both positions of one moment. True when it is news."""
        x, y, z = from_centre(body, pos)
        if abs(math.hypot(x, y, z) - math.hypot(*ground)) > .05 or abs(z - ground[2]) > .05:
            return False                    # not the same spot
        if math.hypot(x, y) < .1 * BODIES[body]["r"]:
            return False                    # over a pole the angle says nothing
        a = math.degrees(math.atan2(y, x) - math.atan2(ground[1], ground[0])) % 360
        old = self.angle(body, t)
        if old is not None and abs((a - old + 180) % 360 - 180) < .005:
            return False
        self.map[body] = (a, t)
        self.save()
        return True

    def save(self):
        if not self.path:
            return
        try:
            with open(self.path + ".part", "w", encoding="utf-8") as fh:
                json.dump({n: list(v) for n, v in self.map.items() if v != TURN.get(n)}, fh, indent=1)
            os.replace(self.path + ".part", self.path)
        except OSError:
            pass


def look(body, ground, cam, turn, level=4.0, steep=75.0):
    """(heading from north, degrees down) of the camera from the display's CamDir, None when it can't be told. ground: where it
    stands, km from the body's middle in its turning frame. turn: the body's angle at that moment. The three numbers are turns about
    x, y and z in the star system's frame, whole degrees. On foot the camera is level: that also brings back a minus the screen
    lost, it never makes one up."""
    r = math.hypot(*ground)
    if math.hypot(ground[0], ground[1]) < .02 * r:
        return None
    u = [c / r for c in ground]
    h = math.hypot(u[0], u[1])
    e = (-u[1] / h, u[0] / h, 0)
    n = (u[1] * e[2] - u[2] * e[1], u[2] * e[0] - u[0] * e[2], u[0] * e[1] - u[1] * e[0])

    def dot(a, b):
        return sum(p * q for p, q in zip(a, b))

    def read(x, y, z):
        x, y, z = math.radians(x), math.radians(y), math.radians(z - turn)
        cx, sx, cy, sy, cz, sz = math.cos(x), math.sin(x), math.cos(y), math.sin(y), math.cos(z), math.sin(z)
        right = (cz * cy, sz * cy, -sy)
        front = (cz * sy * sx - sz * cx, sz * sy * sx + cz * cx, cy * sx)
        top = (cz * sy * cx + sz * sx, sz * sy * cx - cz * sx, cy * cx)
        deg = lambda v: math.degrees(math.asin(max(-1.0, min(1.0, v))))      # noqa: E731
        ok = abs(deg(dot(right, u))) <= level and dot(top, u) > 0 and abs(deg(dot(front, u))) <= steep
        return (round(math.degrees(math.atan2(dot(front, e), dot(front, n))) % 360, 1), round(-deg(dot(front, u)), 1)) if ok else None
    got = read(*cam)
    if got:
        return got
    more = {read(*c) for c in itertools.product(*((v, -v) if v > 0 else (v,) for v in cam))} - {None}
    return more.pop() if len(more) == 1 else None


def clip_number():
    """Windows counts every change of the clipboard."""
    return ctypes.WinDLL("user32").GetClipboardSequenceNumber()


def clip_text(most=200):
    """The first characters of the text on the clipboard, "" without any, None while another program has it open."""
    u, k, vp = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32"), ctypes.c_void_p
    u.GetClipboardData.restype = k.GlobalLock.restype = vp
    k.GlobalSize.restype = ctypes.c_size_t
    for _ in range(5):
        if u.OpenClipboard(None):
            break
        time.sleep(.02)                     # another program has it open
    else:
        return None
    try:
        h = vp(u.GetClipboardData(13))      # CF_UNICODETEXT
        p = k.GlobalLock(h) if h else None
        if not p:
            return ""
        try:
            return ctypes.wstring_at(p, min(most, k.GlobalSize(h) // 2)).split("\0")[0]
        finally:
            k.GlobalUnlock(h)
    finally:
        u.CloseClipboard()


def clip_set(text):
    """Put a text on the clipboard. False while another program has it open. It needs a window of ours as its owner: after
    EmptyClipboard() without one SetClipboardData() may fail."""
    u, k, vp = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32"), ctypes.c_void_p
    k.GlobalAlloc.restype = k.GlobalLock.restype = u.SetClipboardData.restype = vp
    k.GlobalAlloc.argtypes, k.GlobalLock.argtypes, k.GlobalUnlock.argtypes, k.GlobalFree.argtypes = [ctypes.c_uint, ctypes.c_size_t], [vp], [vp], [vp]
    u.SetClipboardData.argtypes = [ctypes.c_uint, vp]
    u.CreateWindowExW.restype = vp
    u.CreateWindowExW.argtypes = [ctypes.c_uint32, ctypes.c_wchar_p, ctypes.c_wchar_p, ctypes.c_uint32, *[ctypes.c_int] * 4, vp, vp, vp, vp]
    u.OpenClipboard.argtypes = u.DestroyWindow.argtypes = [vp]
    raw = text.encode("utf-16-le") + b"\0\0"
    win = u.CreateWindowExW(0, "STATIC", None, 0, 0, 0, 0, 0, vp(-3), None, None, None)     # HWND_MESSAGE: never on screen
    if not win:
        return False
    try:
        for _ in range(5):
            if u.OpenClipboard(win):
                return _clip_fill(u, k, raw)
            time.sleep(.02)
        return False
    finally:
        u.DestroyWindow(win)


def _clip_fill(u, k, raw):
    """The clipboard is open and ours: the text in, then closed."""
    try:
        h = k.GlobalAlloc(2, len(raw))          # GMEM_MOVEABLE. Windows owns it once it is set
        p = h and k.GlobalLock(h)
        if not p:
            return False
        ctypes.memmove(p, raw, len(raw))
        k.GlobalUnlock(h)
        u.EmptyClipboard()
        if u.SetClipboardData(13, h):
            return True
        k.GlobalFree(h)
        return False
    finally:
        u.CloseClipboard()


class Kept:
    """A position from /showlocation stays until the next one, a player types it once and walks on. It ends when you can't be near it any
    longer: another server or body, a ship that flew off, a vehicle that doesn't tell its speed, a death. Ended is ended."""

    AWAY_S = 15             # the game's place names flicker
    FAR_M = 1000            # flown since then
    BLIND_S = 60            # in a vehicle without speed

    def __init__(self):
        self.lock, self.t = threading.Lock(), None
        self.over, self.last, self.off, self.blind, self.flown = False, None, None, 0., 0.

    def step(self, now, read, shard, names, foot, speed, died):
        """Does the reading still hold? read: {"t", "id", "body", "src"} or None. names: the places the game says you're at, outermost first,
        empty when it doesn't. foot: on foot, speed: the vehicle's in m/s or None. died: when you last died or None."""
        if not read or read["src"] != "showlocation":
            return False
        with self.lock:
            if read["t"] != self.t:
                self.t, self.over, self.last, self.off, self.blind, self.flown = read["t"], False, None, None, 0., 0.
            dt, self.last = min(30, max(0, now - (now if self.last is None else self.last))), now
            self.off = None if not read.get("body") or not names or read["body"] in names else self.off or now
            if foot:
                self.blind = 0.
            elif speed is None:
                self.blind += dt
            else:
                self.flown += speed * dt
            if read["id"] != shard or died and died > read["t"] or self.off and now - self.off >= self.AWAY_S \
                    or self.flown > self.FAR_M or self.blind > self.BLIND_S:
                self.over = True
            return not self.over


class Clip:
    """Waits for /showlocation. The text is only looked at when it was copied while the game is in front."""

    def __init__(self, on, heard, number=clip_number, text=clip_text, front=lambda: False, now=time.time, say=lambda s: None):
        self.on, self.heard, self.number, self.text, self.front, self.now, self.say = on, heard, number, text, front, now, say
        self.last = self.due = None     # due: (change number, when) of a copy that isn't read yet

    def step(self):
        """One look. Seconds until the next one."""
        if not self.on():
            self.last = self.due = None
            return 1.0
        n, t = self.number(), self.now()
        was, self.last = self.last, n
        if was is not None and n != was:
            self.due = (n, t) if self.front() else None
        if self.due:
            text = self.text()
            if text is None:                # busy: again, until something newer is copied
                if t - self.due[1] > CLIP_TRY_S:
                    self.due = None
                    self.say("/showlocation: another program kept the clipboard open")
                return CLIP_S
            (_, at), self.due = self.due, None
            pos = parse_showlocation(text)
            if pos:
                self.say("/showlocation: %s" % ("read" if self.heard(pos, at) else "read, no server known yet"))
        return CLIP_S

    def run(self):
        while True:
            try:
                wait = self.step()
            except Exception as e:          # never takes CSR down
                self.say("/showlocation: %s" % e)
                wait = 1.0
            time.sleep(wait)
