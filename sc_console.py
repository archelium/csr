"""Types r_displayinfo into Star Citizen's console after a tap in Kestrel: open, text, Enter, close, about a third of a second.

Nothing else can be typed, only LEVELS. The text goes in as Unicode characters, not as keys: if the console didn't open, the ship gets no key
from it, and no keyboard layout matters. The console key and Enter are real keys, by their place on the keyboard. The game's window is
checked before every step, and nothing starts while a key is held down, its repeats would land in the text.
The game writes every change to Game.log ("r_DisplayInfo = 1 []"), so the answer is what happened, not what was sent."""
import ctypes
import os
import re
import time

import sc_keys

LEVELS = (0, 1, 4)                          # 1 has the "Zone:" lines CSR reads, seen on one PC on 2026-12-30. 4 when none was read
CONSOLE, ENTER = sc_keys.SCAN["tilde"], sc_keys.SCAN["enter"]
TAP_S, OPEN_S, TEXT_S, DONE_S = .04, .12, .05, .06
FREE_S, ECHO_S = 1.5, 3.0                   # how long to wait for held keys, and for the line in Game.log
ECHO_RE = re.compile(rb"r_DisplayInfo = (\d+)", re.I)


def send_text(text):
    """The characters in one go, Windows lets no other input in between."""
    class Ki(ctypes.Structure):
        _fields_ = [("vk", ctypes.c_ushort), ("scan", ctypes.c_ushort), ("flags", ctypes.c_ulong), ("time", ctypes.c_ulong),
                    ("extra", ctypes.c_void_p)]

    class U(ctypes.Union):
        _fields_ = [("ki", Ki), ("pad", ctypes.c_byte * (32 if ctypes.sizeof(ctypes.c_void_p) == 8 else 24))]

    class In(ctypes.Structure):
        _fields_ = [("type", ctypes.c_ulong), ("u", U)]
    ev = [In(1, U(ki=Ki(0, ord(c), 4 | up, 0, None))) for c in text for up in (0, 2)]
    return ctypes.WinDLL("user32").SendInput(len(ev), (In * len(ev))(*ev), ctypes.sizeof(In)) == len(ev)


def keys_held():
    """True while any key of the keyboard is down. Mouse buttons don't count."""
    u = ctypes.WinDLL("user32")
    u.GetAsyncKeyState.restype = ctypes.c_short
    return any(u.GetAsyncKeyState(vk) < 0 for vk in range(8, 255))


class LogEcho:
    """The level in Game.log's lines written since this was made. None: no such line yet."""

    def __init__(self, path):
        self.path, self.at = path, None
        try:
            self.at = os.path.getsize(path)
        except (OSError, TypeError):
            pass

    def level(self):
        try:
            with open(self.path, "rb") as fh:
                fh.seek(self.at)
                found = ECHO_RE.findall(fh.read())
        except OSError:
            return None
        return int(found[-1]) if found else None


class Console:
    """One tap, one run. `busy` is the lock of the power keys: the two never mix."""

    def __init__(self, front, busy, log=lambda: None, send=sc_keys._send, text=send_text, held=keys_held, sleep=time.sleep, now=time.monotonic):
        self.front, self.busy, self.log, self.send, self.text, self.held, self.sleep, self.now = front, busy, log, send, text, held, sleep, now

    def tap(self, code):
        try:
            return self.send(code, False)
        finally:
            self.sleep(TAP_S)
            self.send(code, True)

    def run(self, level):
        """{"ok", "status"}: OK, SENT (Game.log can't be read), NO_EFFECT, NOT_ALLOWED, NOT_IN_FRONT, KEYS_HELD, BUSY or ERROR.
        "open": it had to stop and the console may still be open."""
        if isinstance(level, bool) or level not in LEVELS:
            return {"ok": False, "status": "NOT_ALLOWED"}
        if not self.busy.acquire(blocking=False):
            return {"ok": False, "status": "BUSY"}
        try:
            return self._run(level)
        finally:
            self.busy.release()

    def _run(self, level):
        stop = lambda status, was_open=False: {"ok": False, "status": status, **({"open": True} if was_open else {})}      # noqa: E731
        if not self.front():
            return stop("NOT_IN_FRONT")
        end = self.now() + FREE_S
        while self.held():
            if self.now() >= end:
                return stop("KEYS_HELD")
            self.sleep(.02)
        echo = LogEcho(self.log())
        if not self.front():
            return stop("NOT_IN_FRONT")
        if not self.tap(CONSOLE):
            return stop("ERROR")
        self.sleep(OPEN_S)
        if not self.front():
            return stop("NOT_IN_FRONT", True)
        if self.held():                     # pressed just now: close it again, nothing was typed
            self.tap(CONSOLE)
            return stop("KEYS_HELD")
        good = self.text("r_displayinfo %d" % level)
        self.sleep(TEXT_S)
        for code, wait in ((ENTER, DONE_S), (CONSOLE, 0)):
            if not self.front():
                return stop("NOT_IN_FRONT", True)
            good = self.tap(code) and good
            self.sleep(wait)
        if not good:
            return stop("ERROR")
        if echo.at is None:
            return {"ok": True, "status": "SENT"}
        end = self.now() + ECHO_S
        while self.now() < end:
            if echo.level() == level:
                return {"ok": True, "status": "OK"}
            self.sleep(.1)
        return stop("NO_EFFECT")
