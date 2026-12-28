"""Anti-AFK for Star Citizen. The game drops a player after 15 minutes without input ("player inactive", code 30028,
from 63 kicks in real logs). Once you've been away from the controls for 5 minutes this opens mobiGlas and then
switches the starmap in it every 4 minutes. Off by default."""
import ctypes
import os
import threading
import time

AWAY_S = 300            # away this long before it does anything
EVERY_S = 240
GAME_EXE = "starcitizen.exe"
STEPS = ("mobiglas", "v_starmap")       # the first time, then every time after


def input_idle():
    """Seconds since the last keyboard or mouse input on this PC, 0 when that can't be read."""
    if os.name != "nt":
        return 0.0

    class Info(ctypes.Structure):
        _fields_ = [("cbSize", ctypes.c_uint), ("dwTime", ctypes.c_uint)]
    i = Info(ctypes.sizeof(Info), 0)
    if not ctypes.windll.user32.GetLastInputInfo(ctypes.byref(i)):
        return 0.0
    k = ctypes.windll.kernel32
    k.GetTickCount.restype = ctypes.c_uint
    return ((k.GetTickCount() - i.dwTime) & 0xffffffff) / 1000.0


def _exe_of(hwnd):
    """File name of the program a window belongs to, in small letters. "" when Windows doesn't say."""
    u, k, vp = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32"), ctypes.c_void_p
    k.OpenProcess.restype = vp
    pid = ctypes.c_ulong()
    u.GetWindowThreadProcessId(vp(hwnd), ctypes.byref(pid))
    ph = k.OpenProcess(0x1000, False, pid.value) if pid.value else None         # name only
    if not ph:
        return ""
    buf, n = ctypes.create_unicode_buffer(1024), ctypes.c_ulong(1024)
    ok = k.QueryFullProcessImageNameW(vp(ph), 0, buf, ctypes.byref(n))
    k.CloseHandle(vp(ph))
    return os.path.basename(buf.value).lower() if ok else ""


def game_in_front():
    """True while the window in front belongs to the game."""
    if os.name != "nt":
        return False
    u = ctypes.WinDLL("user32")
    u.GetForegroundWindow.restype = ctypes.c_void_p
    return _exe_of(u.GetForegroundWindow()) == GAME_EXE


def bring_game():
    """The game's window to the front, True when it got there. For a tap in a browser on the same PC: that tap put the browser in front.
    Windows lets a program in the background do this only while it shares the input of the window that is in front."""
    if os.name != "nt":
        return False
    u, k, vp = ctypes.WinDLL("user32"), ctypes.WinDLL("kernel32"), ctypes.c_void_p
    u.GetForegroundWindow.restype = vp
    for f in (u.IsWindowVisible, u.IsIconic, u.SetForegroundWindow, u.BringWindowToTop, u.GetWindowTextLengthW):
        f.argtypes = [vp]
    u.ShowWindow.argtypes, u.GetWindowThreadProcessId.argtypes = [vp, ctypes.c_int], [vp, vp]
    found = []

    @ctypes.WINFUNCTYPE(ctypes.c_bool, vp, vp)
    def look(h, _):
        if u.IsWindowVisible(h) and u.GetWindowTextLengthW(h) and _exe_of(h) == GAME_EXE:
            found.append(h)
        return not found
    u.EnumWindows(look, None)
    if not found:
        return False
    me, other = k.GetCurrentThreadId(), u.GetWindowThreadProcessId(u.GetForegroundWindow(), None)
    tied = bool(other) and other != me and bool(u.AttachThreadInput(me, other, True))
    try:
        if u.IsIconic(found[0]):
            u.ShowWindow(found[0], 9)               # SW_RESTORE
        u.BringWindowToTop(found[0])
        u.SetForegroundWindow(found[0])
    finally:
        if tied:
            u.AttachThreadInput(me, other, False)
    for _ in range(20):
        if game_in_front():
            return True
        time.sleep(.05)
    return False


class GameInput:
    """Keyboard and mouse only reach the game while its window is in front. Work in another window is time away."""

    def __init__(self, front=game_in_front, raw=input_idle):
        self.front, self.raw, self.since, self.last = front, raw, None, None

    def idle(self, now):
        """Seconds since the last input the game got. Call it every couple of seconds."""
        if self.last is None:
            self.last = now
        if not self.front():
            self.since = None
        else:
            if self.since is None:
                self.since = now
            at = now - self.raw()
            if at >= self.since:
                self.last = max(self.last, at)
        return max(0.0, now - self.last)


class Flying:
    """Sticks don't count as input for Windows. A ship that turns or changes speed has someone at them."""

    def __init__(self):
        self.ref, self.at = None, None

    def idle(self, snap, now):
        """Seconds since the ship last turned 2 degrees or changed its speed by 3 m/s. None without flight data."""
        veh = ((snap or {}).get("vehicle") or {}).get("state") or {}
        i = (veh.get("flight") or {}).get("instruments") or {}
        if not i or (veh.get("quantum_travel") or {}).get("state") == "TRAVELING":
            self.ref = None
            return None
        cur = (i.get("heading") or 0.0, i.get("speed") or 0.0)
        if self.ref is None or abs((cur[0] - self.ref[0] + 180) % 360 - 180) > 2 or abs(cur[1] - self.ref[1]) > 3:
            self.ref, self.at = cur, now
        return now - self.at


class Keeper:
    """on: () -> bool, server: () -> the server you're on or None, snap: () -> the telemetry frame, press: action -> result."""

    def __init__(self, on, server, snap, press, idle=None, now=time.time):
        self.on, self.server, self.snap, self.press, self.idle, self.now = on, server, snap, press, idle or GameInput().idle, now
        self.fly, self.last, self.next, self.n, self.err, self.away = Flying(), None, None, 0, "", 0.0
        self.lock = threading.Lock()

    def step(self):
        """Once a second or so. The action sent, else None."""
        with self.lock:
            now = self.now()
            f, hands = self.fly.idle(self.snap(), now), self.idle(now)
            if not self.on() or not self.server():
                self.n, self.next, self.away, self.err = 0, None, 0.0, ""
                return None
            self.away = hands if f is None else min(hands, f)
            if self.away < AWAY_S:
                self.n, self.next, self.err = 0, None, ""      # back at the controls: mobiGlas first again the next time
                return None
            if self.next is not None and now < self.next:
                return None
            act = STEPS[min(self.n, len(STEPS) - 1)]
            r = self.press(act) or {}
            self.err = "" if r.get("ok") else (r.get("status") or "ERROR")
            self.next = now + (30 if self.err else EVERY_S)     # not taken: again in 30 s
            if not self.err:
                self.last, self.n = now, self.n + 1
            return act

    def status(self):
        on = bool(self.on())
        return {"on": on, "away": round(self.away), "after": AWAY_S, "n": self.n, "err": self.err,
                "ago": None if not self.last or not self.n else round(self.now() - self.last)}

    def run(self):
        while True:
            try:
                self.step()
            except Exception as e:
                self.err = type(e).__name__
            time.sleep(2.0)
