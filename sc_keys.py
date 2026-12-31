"""Presses the player's own power keys in Star Citizen: the game has no telemetry command for power pips.

Only the pip actions below, only while the game's window is in front, only when the player taps a key in Kestrel. A tap in a browser
on the gaming PC itself puts that browser in front, then the game gets the front back first.
Keys come from the game's defaults (5.0) and the player's actionmaps.xml. On by default, a switch in Settings ("power_keys")."""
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
DEFAULTS.update({"v_weapon_countermeasure_decoy_launch": "h", "v_weapon_countermeasure_decoy_burst_increase": "ralt+h",
                 "v_weapon_countermeasure_decoy_burst_decrease": "lalt+h", "v_weapon_countermeasure_noise_launch": "j"})      # sc_decoys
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

    def __init__(self, front=sc_afk.game_in_front, send=_send, sleep=time.sleep, bring=sc_afk.bring_game):
        self.front, self.send, self.sleep, self.bring, self.busy = front, send, sleep, bring, threading.Lock()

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

    def run(self, body, channel_dir, here=False):
        """{"ok", "status"}: OK, NOT_ALLOWED, NOT_IN_FRONT, NO_KEY, BUSY or ERROR. "part": it stopped after the first key.
        here: the tap came from this PC."""
        todo = steps(body)
        if todo is None:
            return {"ok": False, "status": "NOT_ALLOWED"}
        keys = binds(channel_dir)
        if any(a not in keys for a, _ in todo):
            return {"ok": False, "status": "NO_KEY"}
        if not self.busy.acquire(blocking=False):
            return {"ok": False, "status": "BUSY"}
        try:
            if here and not self.front() and self.bring():
                self.sleep(.15)                 # the game takes a moment to listen again
            for n, (a, held) in enumerate(todo):
                if not self.front():
                    return {"ok": False, "status": "NOT_IN_FRONT", "part": n > 0}
                if not self.press(keys[a], held):
                    return {"ok": False, "status": "ERROR", "part": True}
                self.sleep(GAP_S)
            return {"ok": True, "status": "OK"}
        finally:
            self.busy.release()


# --- presets and what was sent last -----------------------------------------------------
# The game doesn't send its pips, and how many a column has and where the reset stands differs from ship to ship (4, 6 and 8 blocks
# with the reset at 1, 2 and 1 in a Centaurus). Known are only the steps sent since the reset, so that is what Kestrel shows.
STEP_MAX = 3                            # a preset goes this far from the reset, then comes max or min
NAME_MAX = 8
PRESETS = [{"name": "FIGHT", "weapons": "max", "engine": 0, "shields": 1},
           {"name": "TANK", "weapons": 0, "engine": 0, "shields": "max"},
           {"name": "RUN", "weapons": -2, "engine": "max", "shields": 0},
           {"name": "EVEN", "weapons": 0, "engine": 0, "shields": 0}]


def moved(v, op):
    """A column's value after a key: steps from the reset, "max", "min", or None when nobody knows. One less than a max is such a case."""
    if op in ("max", "min"):
        return op
    if v in ("max", "min"):
        return v if (v == "max") == (op == "up") else None
    return None if v is None else v + (1 if op == "up" else -1)


def clean_preset(p):
    """A preset from the page or the config, None when it isn't one."""
    if not isinstance(p, dict) or not isinstance(p.get("name"), str):
        return None
    name = re.sub(r"[^A-Z0-9 +-]", "", p["name"].upper()).strip()[:NAME_MAX].strip()
    out = {"name": name}
    for g in GROUPS:
        v = p.get(g)
        if v not in ("max", "min") and (isinstance(v, bool) or not isinstance(v, int) or abs(v) > STEP_MAX):
            return None
        out[g] = v
    return out if name else None


def clean_presets(rows):
    """Always four presets. A saved one that can't be read is the default again."""
    rows = rows if isinstance(rows, list) else []
    return [(clean_preset(rows[i]) if i < len(rows) else None) or dict(d) for i, d in enumerate(PRESETS)]


class Pips:
    """Kestrel's pips: the switch, the presets on this PC and the steps every device shows.
    `last` is None until a preset or RESET gave a known start, and again in another ship."""

    def __init__(self, settings, save, channel, keys=None):
        self.settings, self.save, self.channel, self.keys = settings, save, channel, keys or Keys()
        self.last, self.preset, self.ship = None, None, None

    def forget(self):
        self.last = self.preset = None

    def state(self, snap=None):
        """What the page shows. `snap`: the stream's frame, for the ship you sit in."""
        cls = (((snap or {}).get("vehicle") or {}).get("state") or {}).get("class_name")
        if cls and cls != self.ship:
            self.ship = cls
            self.forget()
        s = self.settings()
        return {"on": bool(s.get("power_keys")), "presets": clean_presets(s.get("pip_presets")),
                "last": dict(self.last) if self.last else None, "preset": self.preset}

    def reply(self, ok, status):
        return {"ok": ok, "status": status, "pips": self.state()}

    def do(self, body, here=False):
        """A tap in Kestrel: {"group", "op"}, {"reset": 1}, {"preset": 0-3} or {"save": 0-3, "to": preset}."""
        body = body if isinstance(body, dict) else {}
        rows = clean_presets(self.settings().get("pip_presets"))
        slot = body.get("save", body.get("preset"))
        known = isinstance(slot, int) and not isinstance(slot, bool) and 0 <= slot < len(rows)
        if "save" in body:
            new = clean_preset(body.get("to"))
            if not known or not new:
                return self.reply(False, "NOT_ALLOWED")
            if self.preset == slot and any(rows[slot][g] != new[g] for g in GROUPS):
                self.preset = None
            rows[slot] = new
            ok = self.save({"pip_presets": rows}) is not None
            return self.reply(ok, "OK" if ok else "NOT_SAVED")
        if "preset" in body:
            if not known:
                return self.reply(False, "NOT_ALLOWED")
            todo = {"preset": {g: rows[slot][g] for g in GROUPS}}
        else:
            todo = {k: body[k] for k in ("reset", "group", "op") if k in body}
        if steps(todo) is None:
            return self.reply(False, "NOT_ALLOWED")
        if not self.settings().get("power_keys"):
            return self.reply(False, "OFF")
        ch = self.channel()
        if not ch:
            return self.reply(False, "NO_GAME")
        r = self.keys.run(todo, ch[1], here)
        if r["ok"]:
            self.note(todo, slot)
        elif r.get("part"):
            self.forget()                   # stopped halfway: nobody knows where the pips are
        return self.reply(r["ok"], r["status"])

    def note(self, todo, slot):
        """Keep the steps in line with the keys that went out."""
        if "preset" in todo:
            self.last, self.preset = dict(todo["preset"]), slot
        elif todo.get("reset"):
            self.last, self.preset = {g: 0 for g in GROUPS}, None
        else:
            self.preset = None
            if self.last:
                self.last[todo["group"]] = moved(self.last[todo["group"]], todo["op"])
