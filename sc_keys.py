"""Presses the player's own power keys in Star Citizen: the game has no telemetry command for power pips.

Only the pip actions below, only while the game's window is in front, only when the player taps a key in Kestrel.
Keys come from the game's defaults (5.0) and the player's actionmaps.xml. Off by default ("power_keys")."""
import ctypes
import os
import re
import threading
import time
import xml.etree.ElementTree as ET

import sc_afk

GROUPS = ("weapons", "engine", "shields")
DEFAULTS = {"v_engineering_assignment_reset": "f8"}
for _g, _k in zip(GROUPS, ("f5", "f6", "f7")):
    DEFAULTS["v_engineering_assignment_%s_increase" % _g] = DEFAULTS["v_engineering_assignment_%s_max" % _g] = _k
    DEFAULTS["v_engineering_assignment_%s_decrease" % _g] = DEFAULTS["v_engineering_assignment_%s_min" % _g] = "lalt+" + _k
TAP_S, HOLD_S, GAP_S = .05, .6, .07         # max and min are the same keys, held
MAX_TAPS = 12

# scan codes (set 1); 0xE0xx are the extended ones
SCAN = {c: n for n, c in enumerate("1234567890", 2)}
SCAN.update({c: n for n, c in enumerate("qwertyuiop", 16)})
SCAN.update({c: n for n, c in enumerate("asdfghjkl", 30)})
SCAN.update({c: n for n, c in enumerate("zxcvbnm", 44)})
SCAN.update({"f%d" % n: 58 + n for n in range(1, 11)})
SCAN.update({"np_%s" % c: n for c, n in zip("789", (71, 72, 73))})
SCAN.update({"np_%s" % c: n for c, n in zip("456", (75, 76, 77))})
SCAN.update({"np_%s" % c: n for c, n in zip("1230", (79, 80, 81, 82))})
SCAN.update({"f11": 87, "f12": 88, "minus": 12, "equals": 13, "backspace": 14, "tab": 15, "lbracket": 26, "rbracket": 27,
             "enter": 28, "semicolon": 39, "apostrophe": 40, "tilde": 41, "backslash": 43, "comma": 51, "period": 52,
             "slash": 53, "space": 57, "capslock": 58, "np_multiply": 55, "np_subtract": 74, "np_add": 78, "np_period": 83,
             "lshift": 42, "rshift": 54, "lctrl": 29, "lalt": 56, "rctrl": 0xE01D, "ralt": 0xE038, "np_divide": 0xE035,
             "np_enter": 0xE01C, "home": 0xE047, "up": 0xE048, "pgup": 0xE049, "left": 0xE04B, "right": 0xE04D,
             "end": 0xE04F, "down": 0xE050, "pgdn": 0xE051, "insert": 0xE052, "delete": 0xE053})


def binds(channel_dir):
    """{action: [scan codes]} from the defaults and the player's rebinds. An action without a keyboard key is left out."""
    keys = dict(DEFAULTS)
    p = os.path.join(channel_dir or "", "user", "client", "0", "Profiles", "default", "actionmaps.xml")
    try:
        for a in ET.parse(p).iter("action"):
            if a.get("name") in keys:
                for r in a.iter("rebind"):
                    m = re.match(r"^kb\d+_(.*)$", r.get("input") or "")
                    if m:
                        keys[a.get("name")] = m.group(1).strip()
    except (OSError, ET.ParseError):
        pass
    out = {}
    for a, k in keys.items():
        codes = [SCAN.get(x.strip()) for x in k.split("+")] if k else []
        if codes and None not in codes:
            out[a] = codes
    return out


def _send(code, up):
    """One key event through SendInput, by scan code."""
    class Ki(ctypes.Structure):
        _fields_ = [("vk", ctypes.c_ushort), ("scan", ctypes.c_ushort), ("flags", ctypes.c_ulong), ("time", ctypes.c_ulong),
                    ("extra", ctypes.c_void_p)]

    class U(ctypes.Union):
        _fields_ = [("ki", Ki), ("pad", ctypes.c_byte * (32 if ctypes.sizeof(ctypes.c_void_p) == 8 else 24))]

    class In(ctypes.Structure):
        _fields_ = [("type", ctypes.c_ulong), ("u", U)]
    i = In(1, U(ki=Ki(0, code & 0xFF, 8 | (2 if up else 0) | (1 if code > 0xFF else 0), 0, None)))
    return ctypes.WinDLL("user32").SendInput(1, ctypes.byref(i), ctypes.sizeof(In)) == 1


def steps(body):
    """[(action, held)] for a tap in Kestrel, None when it isn't one: {"reset": 1}, {"group": g, "op": up|down|max|min}
    or {"preset": {g: -12..12 or "max" or "min"}}. A preset starts from the game's reset. Max and min come last, the one
    given as "max" last of all: it takes from the others."""
    if not isinstance(body, dict):
        return None
    act = lambda g, op: "v_engineering_assignment_%s_%s" % (g, op)       # noqa: E731
    if body.get("reset"):
        return [("v_engineering_assignment_reset", False)]
    g, op = body.get("group"), body.get("op")
    if g in GROUPS and op in ("up", "down"):
        return [(act(g, "increase" if op == "up" else "decrease"), False)]
    if g in GROUPS and op in ("max", "min"):
        return [(act(g, op), True)]
    p = body.get("preset")
    if not isinstance(p, dict) or any(k not in GROUPS for k in p):
        return None
    low, taps, high = [], [], []
    for k in GROUPS:
        v = p.get(k, 0)
        if v == "min":
            low.append((act(k, "min"), True))
        elif v == "max":
            high.append((act(k, "max"), True))
        elif isinstance(v, int) and not isinstance(v, bool) and abs(v) <= MAX_TAPS:
            (taps if v > 0 else low).extend([(act(k, "increase" if v > 0 else "decrease"), False)] * abs(v))
        else:
            return None
    return [("v_engineering_assignment_reset", False)] + low + taps + high


class Keys:
    """Runs the steps one after the other. It stops when the game leaves the front, and always lets go of what it holds."""

    def __init__(self, front=sc_afk.game_in_front, send=_send, sleep=time.sleep):
        self.front, self.send, self.sleep, self.busy = front, send, sleep, threading.Lock()

    def press(self, codes, held):
        down = []
        try:
            for c in codes:
                if not self.send(c, False):
                    return False
                down.append(c)
                self.sleep(.02)
            self.sleep(HOLD_S if held else TAP_S)
            return True
        finally:
            for c in reversed(down):
                self.send(c, True)

    def run(self, body, channel_dir):
        """{"ok", "status"}: OK, NOT_ALLOWED, NOT_IN_FRONT, NO_KEY, BUSY or ERROR."""
        todo = steps(body)
        if todo is None:
            return {"ok": False, "status": "NOT_ALLOWED"}
        keys = binds(channel_dir)
        if any(a not in keys for a, _ in todo):
            return {"ok": False, "status": "NO_KEY"}
        if not self.busy.acquire(blocking=False):
            return {"ok": False, "status": "BUSY"}
        try:
            for a, held in todo:
                if not self.front():
                    return {"ok": False, "status": "NOT_IN_FRONT"}
                if not self.press(keys[a], held):
                    return {"ok": False, "status": "ERROR"}
                self.sleep(GAP_S)
            return {"ok": True, "status": "OK"}
        finally:
            self.busy.release()
