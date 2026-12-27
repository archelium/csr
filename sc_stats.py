#!/usr/bin/env python3
"""
CSR — Citizen Service Record  —  career dashboard for Star Citizen
==================================================================
Scans your entire Game.log history (the LIVE\\logbackups folder + the current
Game.log), extracts everything that's actually recorded, groups it by major
patch (4.1, 4.2, ... 4.9), and writes a single self-contained, interactive
web page: CSR.html  (no server, no dependencies — just open it).

What it CAN report (things SC writes to the client log):
  * Playtime — total, per patch, per month, sessions, avg/longest, active days
  * Ships flown  (from vehicle control-token events)  + your most-flown
  * Time aboard each ship (crew channel, 4.5.167+) and in its pilot seat
  * Missions — completed / failed / abandoned, completion rate
  * Deaths (ship-destruction deaths, plus the gear you lost on foot)
  * Ship kills and ships lost (<Vehicle Destroyed>, 4.10.3 onward)
  * Quantum-travel activity, hour-of-day / day-of-week play patterns
  * Most-drawn weapons & tools + reloads & carry (loadout preference)

What it CANNOT (SC no longer writes these to the client log):
  * K/D, accuracy, shots fired, damage — all server-side now. Ship kills are the
    one exception, from 4.10.3.

Usage:
    python sc_stats.py                 # auto-detect logs, write CSR.html
    python sc_stats.py --open          # also open it in your browser
    python sc_stats.py --logs "D:\\...\\LIVE\\logbackups"
"""

import argparse
import glob
import hmac
import html
import http.server
import json
import math
import os
import re
import secrets
import socket
import sys
import time
import shutil
import subprocess
import tempfile
import threading
import urllib.parse
import zipfile
import zlib
import webbrowser
from collections import defaultdict, Counter, deque
from datetime import datetime, timedelta, timezone

import sc_afk
import sc_names
import sc_qr
import sc_keys
import sc_livelog
import sc_live_files
import sc_slate
import sc_slate_icon
import sc_slate_ships
import sc_assets
import sc_rep
import sc_slate_meshes
import sc_screen
import sc_sound
import sc_telemetry
import sc_tlm_stats
import sc_update
import sc_update_ui

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

CSR_VERSION = "2.0.0-beta.29"
CSR_CONTACT = "support@archelium.com"      # publisher/contact (archelium.com)
# Bump whenever scan_log() learns to extract something new or fixes an extraction bug.
# A quick refresh reuses archived sessions only when they were parsed by THIS version,
# so improved parsing always re-reads old logs instead of silently keeping stale numbers.
PARSER_VERSION = 31


# --------------------------------------------------------------------------- #
#  Terminal UI  —  an in-universe "flight-recorder" console
#
#  Colours + block art dress the scan output up like a Star Citizen shipboard
#  terminal. Pure stdlib (ANSI escapes + Unicode blocks). Everything degrades to
#  clean plain text when stdout isn't a real terminal (pipes, the captured output
#  of a redirected run) or when NO_COLOR is set — so nothing ever breaks.
# --------------------------------------------------------------------------- #

# SC-HUD palette (truecolor; mirrors the dashboard --cyan / --amber)
_CY = "\033[38;2;91;209;230m"      # cyan   (primary)
_AMB = "\033[38;2;240;180;60m"     # amber  (accent / caution)
_GRN = "\033[38;2;120;222;150m"    # green  (ok)
_RED = "\033[38;2;235;110;110m"    # red    (alert)
_DIM = "\033[38;2;120;140;158m"    # slate  (secondary)
_WHT = "\033[38;2;228;237;244m"    # near-white (emphasis)
_BOLD = "\033[1m"
_RST = "\033[0m"

_ANSI = None


def _console_ready():
    """True only if we may emit the full ANSI + Unicode-block experience: stdout
    is a real terminal, colour isn't disabled, AND the console can encode UTF-8
    (block art). Enables VT processing on Windows. Cached. When False, every
    helper falls back to plain ASCII, so nothing ever raises or mojibakes."""
    global _ANSI
    if _ANSI is not None:
        return _ANSI
    # belt-and-suspenders: never let a stray glyph crash a run — keep the
    # console's encoding but replace anything it can't encode instead of raising.
    for _st in (sys.stdout, sys.stderr):
        try:
            _st.reconfigure(errors="replace")
        except Exception:
            pass
    ok = False
    try:
        ok = sys.stdout.isatty() and not os.environ.get("NO_COLOR")
    except Exception:
        ok = False
    if ok:
        # require UTF-8 out (the block art needs it); try to switch, else bail
        enc = (getattr(sys.stdout, "encoding", "") or "").lower().replace("-", "")
        if enc not in ("utf8", "utf8mb4"):
            try:
                sys.stdout.reconfigure(encoding="utf-8", errors="replace")
                sys.stderr.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                ok = False
        if ok and os.name == "nt":
            try:
                import ctypes
                k = ctypes.windll.kernel32
                h = k.GetStdHandle(-11)
                mode = ctypes.c_uint()
                k.GetConsoleMode(h, ctypes.byref(mode))
                k.SetConsoleMode(h, mode.value | 0x0004)  # VIRTUAL_TERMINAL_PROCESSING
            except Exception:
                ok = False
    _ANSI = bool(ok)
    return _ANSI


def leave_log():
    """During an update two CSRs run for a moment. The old one writes to update.log from here on,
    csr.log belongs to the new one."""
    if not _LOG["path"]:
        return
    old = sys.stdout
    try:
        sys.stdout = sys.stderr = open(os.path.join(app_dir(), "update.log"), "w", encoding="utf-8",
                                       errors="replace", buffering=1)
        _LOG["path"] = None
        old.close()
    except OSError:
        pass


def _paint(s, col):
    return f"{col}{s}{_RST}" if _console_ready() else s


def _g(fancy, plain):
    """Pick a Unicode glyph when the console supports it, else an ASCII stand-in."""
    return fancy if _console_ready() else plain


def clog(msg, col=_CY, tag="CSR", stream=None):
    """One themed console line:  [CSR] <msg>."""
    line = f"{_paint('[' + tag + ']', col)} {msg}"
    if _TUI["on"] and stream is None:
        tui_log(line)
        return
    print(line, file=stream or sys.stdout)


def cstep(msg):
    clog(f"{_paint(_g('▸', '>'), _CY)} {msg}")


def csub(msg):
    """A dim, indented sub-line under a step."""
    line = f"      {_paint(msg, _DIM)}"
    if _TUI["on"]:
        tui_log(line)
        return
    print(line)


def cok(msg):
    clog(f"{_paint(_g('✔', 'OK'), _GRN)} {_paint(msg, _WHT)}", _GRN)


def cwarn(msg):
    clog(f"{_paint(_g('▲', '!'), _AMB)} {msg}", _AMB)


def cerr(msg):
    clog(f"{_paint(_g('✖', 'x'), _RED)} {msg}", _RED, stream=sys.stderr)


def csr_banner():
    """The boot banner: 'CSR' in block art beside the in-universe title."""
    art = [
        " ██████╗███████╗██████╗ ",
        "██╔════╝██╔════╝██╔══██╗",
        "██║     ███████╗██████╔╝",
        "██║     ╚════██║██╔══██╗",
        "╚██████╗███████║██║  ██║",
        " ╚═════╝╚══════╝╚═╝  ╚═╝",
    ]
    side = [
        (_WHT + _BOLD, "CITIZEN SERVICE RECORD"),
        (_DIM, "─" * 30),
        (_CY, f"flight-recorder terminal   ·   v{CSR_VERSION}"),
        (_DIM, "your logs never leave this machine"),
        (_DIM, "fan-made · not affiliated with CIG / RSI"),
        (_AMB, f"uplink · {CSR_CONTACT.split('@')[-1]}"),
    ]
    if not _console_ready():
        print(f"\n  CSR - Citizen Service Record - flight-recorder terminal - v{CSR_VERSION}\n")
        return
    print()
    for i, row in enumerate(art):
        col, txt = side[i]
        print(f"  {_CY}{row}{_RST}   {col}{txt}{_RST}")
    print()


# --------------------------------------------------------------------------- #
#  Console TUI — a fixed frame instead of an endless scroll
# --------------------------------------------------------------------------- #
# The scan used to spool hundreds of lines up the window, so the header and the URL
# vanished within seconds. This keeps a StarLogs-style layout: a title box that stays
# put, a bordered pane whose contents scroll internally, and a status bar pinned to
# the bottom. It only engages on a real ANSI terminal — piped or redirected output
# falls straight through to plain lines, which is what the tests and CI see.
_TUI = {"on": False, "lines": [], "url": "", "chan": "", "status": "", "prog": None}
TUI_ROWS = 12                                  # log lines kept in the pane


def _vis_len(s):
    """Length of a string as it appears on screen (ANSI colour codes are invisible)."""
    return len(re.sub(r"\x1b\[[0-9;]*m", "", s))


def _fit(s, w):
    """Clip to w visible columns, keeping colour codes intact and closing them off."""
    if _vis_len(s) <= w:
        return s
    out, seen = [], 0
    i = 0
    while i < len(s) and seen < w - 1:
        if s[i] == "\x1b":
            j = s.find("m", i)
            if j == -1:
                break
            out.append(s[i:j + 1])
            i = j + 1
            continue
        out.append(s[i])
        seen += 1
        i += 1
    clipped = "".join(out) + "…"
    return clipped + (_RST if "" in clipped else "")


def tui_frame(w, h, url, chan, lines, status, prog, color=True):
    """Render the whole console as a list of rows. Pure — no I/O — so it can be
    unit-tested at any size without a terminal."""
    C = (lambda s, c: f"{c}{s}{_RST}") if color else (lambda s, c: s)
    w = max(46, min(w, 160))
    inner = w - 2
    rows = []

    def box_top(label, right=""):
        lab = f" {label} "
        pad = inner - len(lab) - (len(right) + 2 if right else 0)
        r = f"┌{C(lab, _CY)}{'─' * max(0, pad)}"
        if right:
            r += f"{C(' ' + right + ' ', _DIM)}"
        return r + "┐"

    def box_bot(right=""):
        if not right:
            return "└" + "─" * inner + "┘"
        lab = f" {right} "
        return "└" + "─" * max(0, inner - len(lab) - 2) + C(lab, _DIM) + "──┘"

    def row(s):
        return "│" + s + " " * max(0, inner - _vis_len(s)) + "│"

    rows.append(box_top(f"CSR · CITIZEN SERVICE RECORD", f"v{CSR_VERSION}"))
    rows.append(row(" " + C(url or "starting…", _CY) +
                    ("   " + C(chan, _DIM) if chan else "")))
    rows.append("└" + "─" * inner + "┘")

    body = max(3, min(TUI_ROWS, h - 9))          # pane height: buffer size, or less if the window is short
    keep = lines[-body:]
    rows.append(box_top("TELEMETRY"))
    for ln in keep:
        rows.append(row(" " + _fit(ln, inner - 2)))
    for _ in range(body - len(keep)):
        rows.append(row(""))
    rows.append(box_bot(f"{len(keep)}/{TUI_ROWS} lines"))

    if prog:
        done, total, label = prog
        frac = min(done / max(total, 1), 1.0)
        barw = max(10, inner - 34)
        fill = int(barw * frac)
        bar = C("█" * fill, _CY) + C("░" * (barw - fill), _DIM)
        rows.append(" " + bar + C(f" {frac * 100:3.0f}%", _AMB) +
                    C(f"  {label} {done}/{total}", _DIM))
    else:
        rows.append(" " + C(status or "", _DIM))
    rows.append(" " + C("Ctrl+C to power down · or use the status light in the page", _DIM))
    return rows


def tui_enable(url, chan):
    _TUI.update(on=_console_ready(), url=url, chan=chan)
    if _TUI["on"]:
        sys.stdout.write("\x1b[?25l")          # hide the cursor while we own the screen
        tui_render()


def tui_disable():
    if _TUI["on"]:
        _TUI["on"] = False
        try:
            sys.stdout.write("\x1b[?25h\n")    # cursor back
            sys.stdout.flush()
        except Exception:
            pass


def tui_log(line):
    _TUI["lines"].append(line)
    del _TUI["lines"][:-TUI_ROWS]
    tui_render()


def tui_render():
    if not _TUI["on"]:
        return
    try:
        size = shutil.get_terminal_size((90, 26))
        rows = tui_frame(size.columns, size.lines, _TUI["url"], _TUI["chan"],
                         _TUI["lines"], _TUI["status"], _TUI["prog"])
        out = ["\x1b[H"]                        # home, then clear each line as we draw
        for r in rows:
            out.append(r + "\x1b[K\n")
        out.append("\x1b[J")                    # wipe anything below the frame
        sys.stdout.write("".join(out))
        sys.stdout.flush()
    except Exception:
        _TUI["on"] = False                      # never let drawing break the scan


def cprogress(done, total, label="parsing telemetry"):
    """In-place HUD progress bar during the scan (plain periodic prints if no TTY)."""
    total = max(total, 1)
    frac = min(done / total, 1.0)
    if _TUI["on"]:
        # the frame owns the bottom bar — just update it and redraw in place
        _TUI["prog"] = None if done >= total else (done, total, label)
        tui_render()
        return
    if not _console_ready():
        if done % 400 == 0 or done >= total:
            print(f"[CSR]   {label}: {done}/{total}")
        return
    width = 26
    fill = int(frac * width)
    bar = _CY + "█" * fill + _DIM + "░" * (width - fill) + _RST
    pct = f"{_AMB}{int(frac * 100):3d}%{_RST}"
    sys.stdout.write(f"\r  {_paint('▐', _DIM)}{bar}{_paint('▌', _DIM)} {pct}  "
                     f"{_DIM}{label} {done}/{total}{_RST}   ")
    sys.stdout.flush()
    if done >= total:
        sys.stdout.write("\n")
        sys.stdout.flush()


# Live scan progress the served /api/status endpoint reports to the browser's
# loading terminal, so its bar reflects real work (0..1) instead of a fake creep.
_PROGRESS = {"frac": 0.0, "phase": "idle", "done": 0, "total": 0}


# --------------------------------------------------------------------------- #
#  Console window (Windows) — CSR is driven from the browser, so the black box
#  behind it is just clutter once the scan is done. It can be hidden and brought
#  back on demand; everything it printed is still there when you show it again.
# --------------------------------------------------------------------------- #
_CONSOLE_HIDDEN = False
# Where output goes when CSR has no console (the tray build): CSR-data\csr.log.
_LOG = {"path": None}


def route_output(want_console=False):
    """The exe lives in the tray and has no console. Its output goes to csr.log in the
    data folder, the last run's kept as csr.log.1. --console opens a console window
    for it instead. Run from a terminal, nothing changes."""
    if sys.stdout is not None and sys.stderr is not None:
        return
    if want_console and os.name == "nt":
        try:
            import ctypes
            if ctypes.windll.kernel32.AllocConsole():
                con = open("CONOUT$", "w", encoding="utf-8", errors="replace", buffering=1)
                sys.stdout = sys.stderr = con
                return
        except Exception:
            pass
    try:
        path = os.path.join(app_dir(), "csr.log")
        if os.path.isfile(path):
            try:
                os.replace(path, path + ".1")
            except OSError:
                pass
        f = open(path, "w", encoding="utf-8", errors="replace", buffering=1)
        sys.stdout = sys.stderr = f
        _LOG["path"] = path
    except Exception:
        sys.stdout = sys.stderr = open(os.devnull, "w")


def _console_hwnd():
    if os.name != "nt":
        return None
    try:
        import ctypes
        h = ctypes.windll.kernel32.GetConsoleWindow()
        return h or None
    except Exception:
        return None


def console_visible():
    """Ask Windows whether our console window is actually on screen."""
    h = _console_hwnd()
    if not h:
        return None
    try:
        import ctypes
        return bool(ctypes.windll.user32.IsWindowVisible(h))
    except Exception:
        return None


def show_console(visible):
    """Show/hide our own console window. Returns True if the state was applied."""
    global _CONSOLE_HIDDEN
    h = _console_hwnd()
    if not h:
        return False
    try:
        import ctypes
        u = ctypes.windll.user32
        # SW_HIDE / SW_SHOWNORMAL — SHOWNORMAL also un-minimises, so a console the
        # user had minimised before hiding comes back properly rather than staying gone
        u.ShowWindow(h, 1 if visible else 0)
        if visible:
            u.SetForegroundWindow(h)
        _CONSOLE_HIDDEN = not visible
        return True
    except Exception:
        return False


def set_progress(frac, phase, done=0, total=0):
    _PROGRESS.update(frac=max(0.0, min(1.0, frac)), phase=phase, done=done, total=total)


# --------------------------------------------------------------------------- #
#  Paths — split read-only bundled resources from a writable app-data dir so
#  the same code works when run as a script AND when frozen into a PyInstaller
#  one-file exe (where the script dir is a read-only temp extraction).
# --------------------------------------------------------------------------- #

def is_frozen():
    return getattr(sys, "frozen", False)


def resource_dir():
    """Where bundled read-only data lives (PyInstaller _MEIPASS, else script dir)."""
    return getattr(sys, "_MEIPASS", SCRIPT_DIR)


def _writable(path):
    try:
        os.makedirs(path, exist_ok=True)
        t = os.path.join(path, ".wtest")
        open(t, "w").close()
        os.remove(t)
        return True
    except Exception:
        return False


_APP_DIR = None


def app_dir():
    """Writable dir for config, caches and the generated page.

    The exe is self-contained/portable: it keeps its data in a CSR-data folder
    NEXT TO itself — delete that folder to wipe it, or run the whole thing from a
    USB stick with no trace left on the host. If the exe sits somewhere read-only
    (e.g. Program Files), it falls back to %LOCALAPPDATA%\\CSR."""
    global _APP_DIR
    if _APP_DIR:
        return _APP_DIR
    if is_frozen():
        beside = os.path.join(os.path.dirname(sys.executable), "CSR-data")
        _APP_DIR = beside if _writable(beside) else \
            os.path.join(os.environ.get("LOCALAPPDATA", os.path.expanduser("~")), "CSR")
    else:
        _APP_DIR = SCRIPT_DIR
    os.makedirs(_APP_DIR, exist_ok=True)
    return _APP_DIR


CONFIG_NAME = "csr_config.json"


def config_path():
    return os.path.join(app_dir(), CONFIG_NAME)


def _read_config_file(path):
    """Parsed config file. A UTF-8 BOM is fine, an empty or blank file is {}."""
    with open(path, encoding="utf-8-sig") as fh:
        text = fh.read()
    return json.loads(text) if text.strip() else {}


def load_config():
    try:
        return _read_config_file(config_path())
    except Exception:
        return {}


def save_config(cfg):
    """Write the config through a temp file and os.replace, so a crash or a failed write
    never leaves a half-written file. Returns True when saved."""
    path = config_path()
    tmp = "%s.%d.%d.tmp" % (path, os.getpid(), threading.get_ident())
    try:
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(cfg, fh, indent=2)
        os.replace(tmp, path)
        return True
    except Exception as e:
        cerr(f"could not save config: {e}")
        try:
            os.remove(tmp)
        except OSError:
            pass
        return False


#: request threads and the telemetry recorder read and write the config concurrently
_CONFIG_LOCK = threading.RLock()


def _config_for_update():
    """The saved config for a read-modify-write: {} when there is no file, None when the
    file is there but can't be read as a JSON object. Saving over that would wipe it."""
    path = config_path()
    if not os.path.exists(path):
        return {}
    try:
        cfg = _read_config_file(path)
    except Exception:
        return None
    return cfg if isinstance(cfg, dict) else None


def update_config(**kv):
    """Merge top-level keys into the saved config and save it. Keys not named are kept.
    Returns the saved config, or None when nothing was saved (unreadable file, failed
    write)."""
    with _CONFIG_LOCK:
        cfg = _config_for_update()
        if cfg is None:
            cerr(f"{config_path()} is unreadable. Not overwriting it.")
            return None
        cfg.update(kv)
        return cfg if save_config(cfg) else None


def remember_folder(path):
    """Save the linked StarCitizen folder without touching the rest of the config."""
    return update_config(live_path=path)


# --- new versions ----------------------------------------------------------------------
# sc_update.py does the work. One GitHub API call every 6 hours while CSR runs, cached in
# sc_updates.json. "updates" in csr_config.json holds the choice, "check_updates": false turns
# it off as before.
version_key, update_info = sc_update.version_key, sc_update.update_info
_UPDATER = {"u": None}


def updates_state():
    """What /api/status reports about new versions."""
    u = _UPDATER["u"]
    return u.state() if u else dict(update_info(None, CSR_VERSION), phase="idle", target=None, result=None)


def self_test(out):
    """--self-test: the updater runs a downloaded exe with this before it replaces anything. Loads
    what CSR needs, writes the version to `out`, touches no data."""
    global _APP_DIR
    _APP_DIR = os.path.dirname(os.path.abspath(out))      # or the downloaded exe makes a CSR-data beside itself
    for f in ("sc_ship_matrix.json", "sc_item_names.json", "sc_fonts_embed.css"):
        if not os.path.isfile(os.path.join(resource_dir(), f)):
            return 3
    if len(HTML_TEMPLATE) < 1000 or not sc_slate.slate_html():
        return 3
    with open(out, "w", encoding="utf-8") as fh:
        json.dump({"version": CSR_VERSION}, fh)
    return 0


TLM_DEFAULTS = {"record": True, "detail": "normal", "keep_days": None, "max_mb": 1000,
                "groups": sc_telemetry.DEFAULT_GROUPS, "phone": False, "phone_key": None, "read_name": False, "anti_afk": False,
                "power_keys": False, "pip_presets": None}
TLM_KEEP_DAYS = (None, 365, 90, 30)
TLM_MAX_MB = (None, 5000, 2000, 1000, 500, 250)
TLM_GROUP_NAMES = [g for g, _ in sc_telemetry.GROUPS] + ["other"]


def tlm_settings():
    """Telemetry settings: config "tlm" merged over TLM_DEFAULTS."""
    with _CONFIG_LOCK:
        saved = load_config().get("tlm")
    out = {k: (list(v) if isinstance(v, list) else v) for k, v in TLM_DEFAULTS.items()}
    if isinstance(saved, dict):
        out.update(saved)
    return out


def save_tlm_settings(changes):
    """Merge `changes` into config "tlm" and save. Other keys are kept. Returns the saved
    config, or None when nothing was saved."""
    with _CONFIG_LOCK:
        cfg = _config_for_update()
        if cfg is None:
            cerr(f"{config_path()} is unreadable. Not overwriting it.")
            return None
        cur = cfg.get("tlm")
        cur = cur if isinstance(cur, dict) else {}
        return update_config(tlm={**cur, **changes})


def validate_tlm_settings(body):
    """(True, cleaned) for a settings POST body, (False, error message) otherwise.
    Only record, detail, keep_days, max_mb, groups, phone, read_name, anti_afk and power_keys are taken. Other keys are dropped."""
    if not isinstance(body, dict):
        return False, "Bad request."
    out = {}
    for key in ("record", "phone", "read_name", "anti_afk", "power_keys"):
        if key in body:
            if not isinstance(body[key], bool):
                return False, f"{key} must be true or false."
            out[key] = body[key]
    if "detail" in body:
        if body["detail"] not in sc_telemetry.DETAIL_SECONDS:
            return False, "Unknown detail level."
        out["detail"] = body["detail"]
    if "keep_days" in body:
        v = body["keep_days"]
        if isinstance(v, bool) or v not in TLM_KEEP_DAYS:
            return False, "Keep must be forever, 365, 90 or 30 days."
        out["keep_days"] = v
    if "max_mb" in body:
        v = body["max_mb"]
        if isinstance(v, bool) or v not in TLM_MAX_MB:
            return False, "Space limit must be none, 5000, 2000, 1000, 500 or 250 MB."
        out["max_mb"] = v
    if "groups" in body:
        g = body["groups"]
        if not isinstance(g, list) or not all(isinstance(x, str) for x in g):
            return False, "groups must be a list of names."
        if not g:
            return False, "Pick at least one group, or turn recording off."
        bad = [x for x in g if x not in TLM_GROUP_NAMES]
        if bad:
            return False, f"Unknown group: {bad[0]}"
        out["groups"] = list(dict.fromkeys(g))
    return True, out


def tlm_settings_reply(status, saved):
    """Reply to a settings POST that was saved. A failing status() still reports the save
    with the saved settings. `saved` is the config save_tlm_settings returned."""
    try:
        return {"ok": True, **status()}
    except Exception:
        tlm = (saved or {}).get("tlm")
        s = {**TLM_DEFAULTS, **(tlm if isinstance(tlm, dict) else {})}
        return {"ok": True, "settings": {k: v for k, v in s.items() if k != "phone_key"}}


# --- phone listener --------------------------------------------------------------------
# A second HTTP server on the LAN that serves only the live view. Every request needs
# the private key from the link (?k=) or the cookie set on the first /live visit.

PHONE_PORTS = range(7890, 7900)
PHONE_COOKIE = "csrk"
_PHONE = {"srv": None, "port": None, "key": None, "live": None, "on_seen": None,
          "qr": (None, None)}
_PHONE_LOCK = threading.RLock()


def lan_ip():
    """This PC's address on the local network. A UDP connect picks the outgoing
    interface without sending anything. 127.0.0.1 when there is no network."""
    try:
        s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
        try:
            s.connect(("192.0.2.1", 9))
            ip = s.getsockname()[0]
        finally:
            s.close()
    except OSError:
        return "127.0.0.1"
    return ip if ip and ip != "0.0.0.0" else "127.0.0.1"


class _PhoneServer(http.server.ThreadingHTTPServer):
    # Windows lets SO_REUSEADDR bind a port another server already holds. Take it
    # exclusively so a busy port falls through to the next one.
    allow_reuse_address = False

    def server_bind(self):
        if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
            self.socket.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
        super().server_bind()


class _PhoneHandler(http.server.BaseHTTPRequestHandler):
    """Live view only: /live and /api/telemetry/live. Everything else is 404."""
    timeout = 10          # a silent connection can't hold a thread forever

    def _send(self, code, body, ctype="application/json; charset=utf-8", extra=None):
        b = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Content-Length", str(len(b)))
        if "Cache-Control" not in (extra or {}):
            self.send_header("Cache-Control", "no-store")
        for k, v in (extra or {}).items():
            self.send_header(k, v)
        self.end_headers()
        try:
            self.wfile.write(b)
        except Exception:
            pass

    def _cookie_key(self):
        for part in (self.headers.get("Cookie") or "").split(";"):
            name, _, value = part.strip().partition("=")
            if name == PHONE_COOKIE:
                return value
        return None

    def _key_ok(self, query):
        want = _PHONE["key"]
        if not want:
            return False
        want = want.encode("utf-8")
        for got in (query.get("k", [None])[0], self._cookie_key()):
            if got and hmac.compare_digest(got.encode("utf-8", "replace"), want):
                return True
        return False

    def do_GET(self):
        parts = urllib.parse.urlsplit(self.path)
        path = parts.path
        if path == "/apple-touch-icon.png":     # iPadOS asks for it without the key. Only the logo
            self._send(200, sc_slate_icon.ICON, "image/png")
            return
        if path not in ("/live", "/api/telemetry/live", "/api/telemetry/fast", "/api/telemetry/ship",
                        "/api/telemetry/sound", *ASSET_PATHS, *sc_live_files.SOURCES):
            self._send(404, "Not found.", "text/plain; charset=utf-8")
            return
        if not self._key_ok(urllib.parse.parse_qs(parts.query)):
            self._send(403, "Old or wrong link. Scan the QR code in CSR again.",
                       "text/plain; charset=utf-8")
            return
        if path == "/live":
            cookie = (f"{PHONE_COOKIE}={_PHONE['key']}; Path=/; Max-Age=31536000; "
                      f"HttpOnly; SameSite=Strict")
            self._send(200, LIVE_HTML(), "text/html; charset=utf-8",
                       extra={"Set-Cookie": cookie})
            return
        if path in sc_live_files.SOURCES:
            self._send(*sc_live_files.serve(self.path))
            return
        if path == "/api/telemetry/sound":
            blob = sc_sound.cue_bytes(urllib.parse.parse_qs(parts.query).get("c", [None])[0], app_dir())
            self._send(404, "{}") if blob is None else self._send(200, blob, "audio/wav")
            return
        if path in ASSET_PATHS:
            self._send(*asset_answer(self.path))
            return
        if path == "/api/telemetry/ship":
            body = tlm_api_get(self.path, None, None, None)
            if body is None:
                self._send(404, "{}")
            else:
                self._send(200, body)
            return
        if path == "/api/telemetry/fast":
            key, srv = _PHONE["key"], self.server       # a new link or switching access off ends the stream
            serve_fast(self, _PHONE["live"], lambda: _PHONE["key"] == key and _PHONE["srv"] is srv)
            return
        on_seen = _PHONE["on_seen"]
        if on_seen:
            on_seen()
        try:
            body = json.dumps(_json_safe(live_payload(_PHONE["live"], urllib.parse.parse_qs(parts.query).get("sv", [None])[0])), default=str)
        except Exception as e:
            self._send(200, json.dumps({"ok": False, "error": str(e)}))
            return
        self._send(200, body)

    def _not_found(self):
        self._send(404, "Not found.", "text/plain; charset=utf-8")

    def do_POST(self):
        """Deck keys and sounds on the PC, with the same key as the live page."""
        parts = urllib.parse.urlsplit(self.path)
        body = _read_action_body(self)      # read before any refusal, else Windows can cut the answer off
        if parts.path not in ("/api/telemetry/action", "/api/telemetry/sound", "/api/telemetry/afk", "/api/telemetry/pips"):
            self._not_found()
            return
        if not self._key_ok(urllib.parse.parse_qs(parts.query)):
            self._send(403, json.dumps({"ok": False, "status": "FORBIDDEN", "message": ""}))
            return
        self._send(200, json.dumps(sc_sound.play(body, app_dir()) if parts.path.endswith("/sound")
                                   else set_anti_afk(body) if parts.path.endswith("/afk")
                                   else _PIPS.do(body) if parts.path.endswith("/pips") else slate_action(body)))

    do_PUT = do_DELETE = do_PATCH = do_HEAD = do_OPTIONS = _not_found

    def log_message(self, *a):
        pass


def start_phone_server(port_range=PHONE_PORTS, key=None, live=None, on_seen=None,
                       host="0.0.0.0"):
    """Start the phone listener on the first free port in `port_range`. `key` defaults
    to the saved phone key, `live` returns the live payload, `on_seen` runs on each
    valid poll. Already running: takes the new key and callbacks, keeps its port.
    Returns the port, or None when no port in the range is free."""
    with _PHONE_LOCK:
        _PHONE["key"] = key if key is not None else tlm_settings().get("phone_key")
        if live is not None:
            _PHONE["live"] = live
        if on_seen is not None:
            _PHONE["on_seen"] = on_seen
        if _PHONE["srv"] is not None:
            return _PHONE["port"]
        for p in port_range:
            try:
                srv = _PhoneServer((host, p), _PhoneHandler)
            except OSError:
                continue
            _PHONE["srv"], _PHONE["port"] = srv, srv.server_address[1]
            threading.Thread(target=srv.serve_forever, name="phone", daemon=True).start()
            return _PHONE["port"]
        return None


def stop_phone_server():
    with _PHONE_LOCK:
        srv, _PHONE["srv"], _PHONE["port"] = _PHONE["srv"], None, None
    if srv is not None:
        try:
            srv.shutdown()
            srv.server_close()
        except Exception:
            pass


def phone_url():
    """The private link for the phone, or None when the listener isn't running."""
    port, key = _PHONE["port"], _PHONE["key"]
    if port is None or not key:
        return None
    return f"http://{lan_ip()}:{port}/live?k={urllib.parse.quote(key, safe='')}"


def new_phone_key():
    """Make and save a new phone key. Old links and cookies stop working. Returns the
    key, or None when the config couldn't be saved."""
    key = secrets.token_urlsafe(16)
    if save_tlm_settings({"phone_key": key}) is None:
        return None
    with _PHONE_LOCK:
        _PHONE["key"] = key
    return key


def sync_phone_server(live=None, on_seen=None, host="0.0.0.0", port_range=PHONE_PORTS):
    """Match the listener to the saved "phone" setting. On: makes a key if there is
    none and starts. Off: stops. Returns the port, or None when not listening. When it
    returns None with the setting on, _PHONE["why"] is "ports" or "config"."""
    with _PHONE_LOCK:                 # one sync at a time, listener and key stay in step
        _PHONE["why"] = None
        s = tlm_settings()
        if not s.get("phone"):
            stop_phone_server()
            return None
        key = s.get("phone_key") or new_phone_key()
        if not key:
            _PHONE["why"] = "config"
            return None
        port = start_phone_server(port_range, key=key, live=live, on_seen=on_seen, host=host)
        if port is None:
            _PHONE["why"] = "ports"
        return port


def phone_sync_error(port_range=PHONE_PORTS, **kw):
    """Run sync_phone_server. Returns None when fine, else a message naming the cause."""
    try:
        port = sync_phone_server(port_range=port_range, **kw)
    except Exception as e:
        _PHONE["why"] = "error"
        return f"tablet & phone access error: {e}"
    if port is not None or not tlm_settings().get("phone"):
        return None
    if _PHONE.get("why") == "config":
        return "tablet & phone access: cannot save the link key to csr_config.json."
    return f"tablet & phone access: no free port in {port_range.start}-{port_range.stop - 1}."


def phone_status():
    """The "phone" block of /api/telemetry/status."""
    if not tlm_settings().get("phone"):
        return {"on": False, "url": None}
    url = phone_url()
    svg = None
    if url:
        cached_url, cached_svg = _PHONE["qr"]
        if cached_url == url:
            svg = cached_svg
        else:
            svg = sc_qr.qr_svg(url)
            _PHONE["qr"] = (url, svg)
    # why: "ports", "config" or "error" when it is on but not listening
    return {"on": True, "url": url, "qr_svg": svg,
            "why": None if url else (_PHONE.get("why") or "error")}


# Game actions the Kestrel deck may send, and nothing else: a tablet with the link can't
# reach the rest of the game's 191 allowed actions. Checked against LIVE 5.0.205.
SLATE_ACTIONS = frozenset({
    # ship deck
    "v_toggle_qdrive_engagement", "v_toggle_landing_system", "v_transform_cycle", "v_vtol_toggle",
    "v_invoke_ping", "v_toggle_all_doors", "v_toggle_all_doorlocks", "v_lights", "v_atc_request",
    "v_target_hail", "v_ifcs_vector_decoupling_toggle", "v_power_toggle", "v_light_amplification_toggle",
    "v_master_mode_set_nav", "v_master_mode_set_scm",
    "v_set_guns_mode", "v_set_scan_mode", "v_set_mining_mode", "v_set_salvage_mode",
    # WEAPONS page and the GIMBALS key: explicit on and off, a tap on the state that is on sends nothing
    "v_weapon_gimbals_state_set_locked", "v_weapon_gimbals_state_set_unlocked",
    "v_weapon_staggered_fire_on", "v_weapon_staggered_fire_off",
    "v_weapon_pip_prec_line_on", "v_weapon_pip_prec_line_off", "v_weapon_pip_set_lead", "v_weapon_pip_set_lag",
    "v_weapon_pip_combination_type_set_single", "v_weapon_pip_combination_type_set_combined_weapon_group",
    "v_weapon_pip_fade_on", "v_weapon_pip_fade_off", "v_weapon_ui_scale_on", "v_weapon_ui_scale_off",
    # POWER page and FLIGHT READY. ESP has only a toggle in the game
    "v_flightready", "v_power_set_on", "v_power_set_off", "v_power_set_thrusters_on", "v_power_set_thrusters_off",
    "v_power_set_shields_on", "v_power_set_shields_off", "v_power_set_weapons_on", "v_power_set_weapons_off",
    "v_ifcs_gsafe_on", "v_ifcs_gsafe_off",
    "v_ifcs_proximity_assist_toggle",
    "v_ifcs_gravity_compensation_on", "v_ifcs_gravity_compensation_off",
    "v_ifcs_speed_limiter_on", "v_ifcs_speed_limiter_off",
    # danger keys (2 s hold on the page)
    "v_eject", "v_self_destruct", "v_emergency_exit", "v_open_all_doors",
    # on foot
    "mobiglas", "v_starmap", "toggleEquipHelmet", "toggle_flashlight", "visor_wipe",
    "emote_agree", "emote_angry", "emote_atease", "emote_attention", "emote_blah", "emote_bored",
    "emote_bow", "emote_burp", "emote_cheer", "emote_chicken", "emote_clap", "emote_come", "emote_cry",
    "emote_dance", "emote_disagree", "emote_failure", "emote_flex", "emote_flirt", "emote_gasp",
    "emote_gloat", "emote_greet", "emote_laugh", "emote_launch", "emote_point", "emote_rude",
    "emote_salute", "emote_sit", "emote_sleep", "emote_smell", "emote_taunt", "emote_threaten",
    "emote_wait", "emote_wave", "emote_whistle",
})
ACTION_GAP_S = 0.8          # one press per key per 0.8 s, whatever the page sends
_ACTION_LAST = {}
_ACTION_LOCK = threading.Lock()


def slate_action(body):
    """Send one deck key to the game. {"ok", "status", "message"}. status is the game's
    (OK, FILTERED...) or NOT_ALLOWED, RATE_LIMITED, NO_GAME, REFUSED, OFFLINE, ERROR."""
    name = (body or {}).get("action") if isinstance(body, dict) else None
    if not isinstance(name, str) or name not in SLATE_ACTIONS:
        return {"ok": False, "status": "NOT_ALLOWED", "message": ""}
    with _ACTION_LOCK:
        now = time.monotonic()
        if now - _ACTION_LAST.get(name, -1e9) < ACTION_GAP_S:
            return {"ok": False, "status": "RATE_LIMITED", "message": ""}
        _ACTION_LAST[name] = now
    ch = tlm_channel_now()
    if not ch:
        return {"ok": False, "status": "NO_GAME", "message": ""}
    r = sc_telemetry.trigger_action(ch[1], name)
    # with Game Telemetry Actions off the game answers FAILED with no text; the profile says why
    if r.get("status") == "FAILED" and sc_telemetry.read_profile(ch[1])["actions"] is False:
        r = {**r, "status": "ACTIONS_OFF"}
    return {"ok": r.get("status") == "OK", **r}


def _read_action_body(handler):
    """The small JSON body of an action POST, or None."""
    try:
        n = int(handler.headers.get("Content-Length") or 0)
    except ValueError:
        return None
    if n > 1024:
        try:
            handler.rfile.read(min(n, 65536))
        except OSError:
            pass
        return None
    if n <= 0:
        return None
    try:
        return json.loads(handler.rfile.read(n).decode("utf-8"))
    except (ValueError, OSError):
        return None


def local_request_ok(method, headers, port):
    """False for a request another site could have made through the browser: a Host
    other than this server (DNS rebinding), or a POST from a foreign Origin. No Origin
    (curl, scripts) is fine."""
    mine = {f"127.0.0.1:{port}", f"localhost:{port}"}
    host = (headers.get("Host") or "").strip().lower()
    if host not in mine:
        return False
    if method == "POST":
        origin = headers.get("Origin")
        if origin is not None and origin.strip().lower() not in {"http://" + h for h in mine}:
            return False
    return True


def _slate_log_path():
    """The Game.log of the channel being played, or None."""
    ch = tlm_channel_now()
    return os.path.join(ch[1], "Game.log") if ch else None


_SLATE_NAMES = {}
_SLATE_GEAR = {}


def restart_env(env=None):
    """The environment for a restarted CSR. A frozen exe that starts itself otherwise shares the old one's unpacked files,
    and those are deleted when the old one ends: no item names, armor or 3D models after a restart."""
    e = dict(os.environ if env is None else env)
    e["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    return e


def _slate_gear(items):
    """{class: [slot, weight, temp min, temp max, radiation, carry, ports, weapons, size]} for the worn pieces
    (sc_gear_game.json, built from the game files)."""
    if not _SLATE_GEAR:
        try:
            with open(os.path.join(resource_dir(), "sc_gear_game.json"), encoding="utf-8") as fh:
                _SLATE_GEAR.update(json.load(fh).get("gear") or {})
        except (OSError, ValueError, AttributeError):
            pass
    low = {str(i or "").lower() for i in items}
    return {c: _SLATE_GEAR[c] for c in low if c in _SLATE_GEAR}


def _slate_gun_names(snapshot, items=()):
    """{class: display name} for the guns in this frame and the given item classes
    (the Game.log loadout), from CSR's item names."""
    if not _SLATE_NAMES:
        try:
            with open(os.path.join(resource_dir(), "sc_item_names.json"), encoding="utf-8") as fh:
                _SLATE_NAMES.update(json.load(fh).get("names") or {})
        except (OSError, ValueError):
            pass
        try:        # 5.0 items the wiki doesn't list yet, named from the game files
            with open(os.path.join(resource_dir(), "sc_item_names_game.json"), encoding="utf-8") as fh:
                for k, v in (json.load(fh).get("names") or {}).items():
                    _SLATE_NAMES.setdefault(k, v)
        except (OSError, ValueError, AttributeError):
            pass
    out = {}
    guns = [re.sub(r"_\d{6,}$", "", str(w.get("name") or ""))
            for w in (((snapshot or {}).get("weapons") or {}).get("weapons") or [])]
    for cls in guns + [str(i or "") for i in items]:
        cls = cls.lower()
        if cls and cls in _SLATE_NAMES:
            out[cls] = _SLATE_NAMES[cls]
    return out


_SHARD_NAMES = None         # sc_screen.Names once the trial reader runs
_SHARD_READER = None


def start_name_reader():
    """The trial that reads the server's name off the join popup. Idle while the setting is off."""
    global _SHARD_NAMES, _SHARD_READER
    if os.name != "nt" or _SHARD_NAMES is not None:
        return
    _SHARD_NAMES = sc_screen.Names(os.path.join(app_dir(), "csr_shard_names.json"))
    r = sc_screen.Reader(lambda: bool(tlm_settings().get("read_name")),
                         lambda: sc_livelog.get_state(_slate_log_path, lambda code: place_name(code)[0]),
                         _SHARD_NAMES, cok)
    _SHARD_READER = r
    threading.Thread(target=r.run, name="shard-name", daemon=True).start()


_AFK = None                 # sc_afk.Keeper once CSR serves


def start_anti_afk(live):
    """The anti-AFK timer. Idle while the setting is off."""
    global _AFK
    if os.name != "nt" or _AFK is not None:
        return

    def server():
        st = sc_livelog.get_state(_slate_log_path, lambda code: place_name(code)[0])
        return None if st.get("joining") else st.get("server")
    _AFK = sc_afk.Keeper(lambda: bool(tlm_settings().get("anti_afk")), server,
                         lambda: (live() or {}).get("snapshot"), lambda act: slate_action({"action": act}))
    threading.Thread(target=_AFK.run, name="anti-afk", daemon=True).start()


def set_anti_afk(body):
    """{"on": bool} from Kestrel. {"ok", "afk"}."""
    on = body.get("on") if isinstance(body, dict) else None
    if not isinstance(on, bool) or _AFK is None or save_tlm_settings({"anti_afk": on}) is None:
        return {"ok": False}
    return {"ok": True, "afk": _AFK.status()}


# Kestrel's power pips. Off by default, keys only go out while the game is in front (sc_keys)
_PIPS = sc_keys.Pips(lambda: tlm_settings(), lambda ch: save_tlm_settings(ch), lambda: tlm_channel_now())


def live_payload(live, sv=None):
    """The live view's poll: telemetry state, display names for the guns in the frame, the
    live Game.log state (None when the log can't be read) and the known surface places
    (`sv`: the surface revision the page has, see surface_payload)."""
    data = dict(live())
    try:
        data["log"] = sc_livelog.share_ages(sc_livelog.get_state(_slate_log_path, lambda code: place_name(code)[0]))
        srv = data["log"].get("server")
        if srv and _SHARD_NAMES:
            srv["name"] = _SHARD_NAMES.map.get(srv.get("shard"))
            pop = _SHARD_READER and _SHARD_READER.pop
            if pop and pop["id"] == srv.get("shard") and pop["t"] >= (srv.get("t") or 0):
                srv["pop"] = {"shard": pop["shard"], "srv": pop["srv"], "age": round(time.time() - pop["t"])}
            mem = _SHARD_READER and _SHARD_READER.mem
            if mem:
                srv["mem"] = {"used": mem["used"], "total": mem["total"], "age": round(time.time() - mem["t"])}
            pos = _SHARD_READER and _SHARD_READER.pos
            if pos and pos["id"] == srv.get("shard") and pos["t"] >= (srv.get("t") or 0):
                srv["pos"] = {**{k: round(pos[k], 6) for k in "xyz"}, "t": round(pos["t"], 1), "age": round(time.time() - pos["t"])}
            gnd = _SHARD_READER and _SHARD_READER.ground
            if gnd and gnd["id"] == srv.get("shard") and gnd["t"] >= (srv.get("t") or 0):
                srv["ground"] = {**{k: gnd[k] for k in "xyz"}, "t": round(gnd["t"], 1), "age": round(time.time() - gnd["t"])}
    except Exception:
        data["log"] = None
    data["names"] = _slate_gun_names(data.get("snapshot"), ((data["log"] or {}).get("loadout") or {}).values())
    data["gear"] = _slate_gear(((data["log"] or {}).get("loadout") or {}).values())
    data["afk"] = _AFK.status() if _AFK else None
    data["app"] = CSR_VERSION            # an open page is older after an update: it offers to reload
    data["pips"] = _PIPS.state(data.get("snapshot"))
    data["lastShip"] = _slate_last_ship(data.get("snapshot"))
    data["bodyTemp"] = _slate_body_temp(data.get("snapshot"))
    data["seatShip"] = _slate_seat_ship(data.get("snapshot"), (data["log"] or {}).get("channels"))
    for c in ((data["log"] or {}).get("contracts") or []):
        c["info"] = _slate_mission_info(c.get("name"))
    data["surface"] = surface_payload((data["log"] or {}).pop("surface", None), sv)
    return data


def _slate_mission_info(title):
    """Type (CSR's mission rules), giver, standing, rep gain and blueprint flag for a contract title,
    from the mission index. Unknown titles get the type from the title alone."""
    t = str(title or "").strip().lower()
    row = next((r for r in (MIS.rows if MIS.ok else []) if str(r[1] or "").strip().lower() == t), None) if t else None
    if not row:
        return {"type": mission_type(t), "giver": None, "standing": None, "rep": None, "bp": False}
    return {"type": mission_type(row[0] or t), "giver": row[2] or None, "standing": row[4] or None,
            "rep": row[6] or None, "bp": bool(row[8])}


# the last vehicle block the stream sent, kept across page reloads and CSR restarts:
# the slate's LAST SHIP card shows it once you leave the seat
_SLATE_LAST = {"loaded": False, "data": None, "saved": 0}
SLATE_LAST_FILE = "slate_last_ship.json"
SLATE_LAST_SAVE_S = 30


def _keep_last_readings(veh, prev):
    """The game stops sending fuel (and hull) when you power the ship down before leaving the
    seat. Keep the last values it did send for the same ship. Returns a copy, the frame stays."""
    veh = json.loads(json.dumps(veh, default=str))
    state = veh.setdefault("state", {})
    ins = state.setdefault("flight", {}).setdefault("instruments", {})
    pins = ((prev.get("flight") or {}).get("instruments") or {})
    for k in ("hydrogen_fuel", "quantum_fuel"):
        if ins.get(k) is None and pins.get(k) is not None:
            ins[k] = pins[k]
    if state.get("health") is None and prev.get("health") is not None:
        state["health"] = prev["health"]
    return veh


def _slate_seat_ship(snap, channels=()):
    """Some vehicles send no vehicle block at all (Cyclone, 5.0): the seat's name still tells which one it is."""
    snap = snap or {}
    seat = (snap.get("actor") or {}).get("state") or {}
    if seat.get("locomotion") != "SEATED" or (snap.get("vehicle") or {}).get("state"):
        return None
    name = seat.get("seat_name")
    by_seat = sc_slate_ships.class_of_seat(name)
    if not by_seat:
        return sc_slate_ships.class_of_channel(channels, name)
    for ch in reversed(channels or []):     # variants share a seat: the HM6 Auxilia sits you in the Spartan's
        c = sc_slate_ships.class_of_channel([ch], name)
        if c and sc_slate_ships.same_series(by_seat, c):
            return c
    return by_seat


def _slate_last_ship(snapshot):
    """{"t": epoch, "vehicle": the stream's vehicle block} of the last ship you sat in, or None."""
    st = _SLATE_LAST
    path = os.path.join(_APP_DIR, SLATE_LAST_FILE) if _APP_DIR else None
    if not st["loaded"] and path:
        st["loaded"] = True
        try:
            with open(path, encoding="utf-8") as fh:
                d = json.load(fh)
            if isinstance(d, dict) and isinstance(d.get("vehicle"), dict):
                st["data"] = d
        except (OSError, ValueError):
            pass
    veh = (snapshot or {}).get("vehicle")
    cls = ((veh or {}).get("state") or {}).get("class_name") if isinstance(veh, dict) else None
    if cls:
        prev = ((st["data"] or {}).get("vehicle") or {}).get("state") or {}
        now = time.time()
        if prev.get("class_name") == cls:
            veh = _keep_last_readings(veh, prev)
        st["data"] = {"t": now, "vehicle": veh}
        if path and (prev.get("class_name") != cls or now - st["saved"] >= SLATE_LAST_SAVE_S):
            st["saved"] = now
            try:
                tmp = path + ".tmp"
                with open(tmp, "w", encoding="utf-8") as fh:
                    json.dump(_json_safe(st["data"]), fh, default=str)
                os.replace(tmp, path)
            except OSError:
                pass
    return st["data"]


# coldest and hottest surface temperature per planet and moon, in °C. In a seat the game only sends the
# cabin's 21 °C, this is what Kestrel can warn from before you step out. Stanton: starcitizen.tools,
# Nyx I: 324 readings from 16 recordings. None: no figure yet. What you measure yourself widens the range.
BODY_TEMPS = {
    "hurston": (0, 34), "arial": (78, 171), "aberdeen": (170, 237), "magda": (-80, 5), "ita": (-22, -10),
    "crusader": (16, 24), "cellin": (-41, 0), "daymar": (-40, 78), "yela": (-43, 0),
    "arccorp": None, "lyria": (-20, -4), "wala": (-19, -2),
    "microtech": (-84, 10), "calliope": (-124, -72), "clio": (-77, -32), "euterpe": (-118, -84),
    "pyro i": None, "monox": None, "bloom": None, "pyro iv": None, "pyro v": None, "terminus": None,
    "ignis": None, "vatra": None, "adir": None, "fairo": None, "fuego": None, "vuur": None,
    "nyx i": (-8, 44), "nyx ii": None, "nyx iii": None, "delamar": None,
}
CABIN_C = 21.0
BODY_TEMP_HOLD_S = 6        # a reading counts once it held steady this long, doors and ramps blend the two climates
SLATE_TEMPS_FILE = "slate_body_temps.json"
_SLATE_TEMPS = {"loaded": False, "seen": {}, "win": [], "body": None}


def _slate_body_temp(snapshot, now=None):
    """{"body", "min", "max"} of the planet or moon you're at, None when it has no figure yet.
    Learns from what the game sends while you're outside on foot."""
    st, now = _SLATE_TEMPS, time.time() if now is None else now
    path = os.path.join(_APP_DIR, SLATE_TEMPS_FILE) if _APP_DIR else None
    if not st["loaded"]:
        st["loaded"] = True
        try:
            with open(path or "", encoding="utf-8") as fh:
                st["seen"] = {k: [float(v[0]), float(v[1])] for k, v in json.load(fh).items() if k in BODY_TEMPS}
        except (OSError, ValueError, TypeError, IndexError, KeyError, AttributeError):
            pass
    actor = (snapshot or {}).get("actor") or {}
    state = actor.get("state") or {}
    names = [h.get("display_name") or "" for h in ((state.get("location") or {}).get("hierarchy") or [])
             if isinstance(h, dict)]
    body = next((n for n in names if n.lower() in BODY_TEMPS), None)
    if not body:
        st["win"], st["body"] = [], None
        return None
    key = body.lower()
    if st["body"] != key:
        st["win"], st["body"] = [], key
    t = (actor.get("environment") or {}).get("external_temperature")
    outside = (isinstance(t, (int, float)) and -200 < t < 400 and abs(t - CABIN_C) > 0.3
               and state.get("locomotion") not in (None, "SEATED"))
    if not outside:
        st["win"] = []
    else:
        st["win"].append((now, float(t)))
        while len(st["win"]) > 1 and now - st["win"][1][0] >= BODY_TEMP_HOLD_S:
            st["win"].pop(0)
        v = [x for _, x in st["win"]]
        if now - st["win"][0][0] >= BODY_TEMP_HOLD_S and max(v) - min(v) <= 3:
            old = st["seen"].get(key) or [min(v), max(v)]
            new = [min(old[0], *v), max(old[1], *v)]
            if key not in st["seen"] or new[0] < old[0] - 0.5 or new[1] > old[1] + 0.5:
                st["seen"][key] = new
                if path:
                    try:
                        tmp = path + ".tmp"
                        with open(tmp, "w", encoding="utf-8") as fh:
                            json.dump(st["seen"], fh)
                        os.replace(tmp, path)
                    except OSError:
                        pass
    r = [x for x in (BODY_TEMPS[key], st["seen"].get(key)) if x]
    return {"body": body, "min": round(min(x[0] for x in r)), "max": round(max(x[1] for x in r))} if r else None


def tlm_api_get(path, live, status, on_seen):
    """JSON body for GET /api/telemetry/live, /api/telemetry/status and
    /api/telemetry/ship?c=CLASS (None when the ship is unknown). A live poll counts as
    a page watching CSR."""
    parts = urllib.parse.urlsplit(path)
    if parts.path.endswith("/ship"):
        cls = urllib.parse.parse_qs(parts.query).get("c", [None])[0]
        ship = sc_slate_ships.ship_payload(cls)
        return None if ship is None else json.dumps(ship)
    if parts.path.endswith("/live"):
        on_seen()
        data = live_payload(live, urllib.parse.parse_qs(parts.query).get("sv", [None])[0])
    else:
        data = status()
    return json.dumps(_json_safe(data), default=str)


# GET /api/telemetry/fast: server-sent events with the numbers that move, one per game frame (about 20 a
# second). The full live payload stays on the page's slower poll.
FAST_POLL_S = 0.012         # how often a stream looks for a new frame
FAST_BEAT_S = 5.0           # a comment line when nothing changes, it also finds closed pages
FAST_MAX_STREAMS = 8
_FAST_SLOTS = threading.BoundedSemaphore(FAST_MAX_STREAMS)
_FAST_KEYS = ("class_name", "health", "shields", "annunciators", "quantum_travel", "master_mode")


def fast_frame(data):
    """The fast part of a live() result, in the stream's own shape. None without a ship block."""
    if data.get("state") != "live":
        return None
    veh = ((data.get("snapshot") or {}).get("vehicle") or {}).get("state")
    if not veh:
        return None
    out = {k: veh[k] for k in _FAST_KEYS if k in veh}
    fl = veh.get("flight") or {}
    out["flight"] = {k: fl[k] for k in ("instruments", "state") if k in fl}
    return {"t": data.get("t"), "v": out}


def serve_fast(handler, live, ok=lambda: True):
    """Answer `handler` with the event stream until the page goes away or ok() turns false."""
    handler.close_connection = True
    slots = _FAST_SLOTS
    if not slots.acquire(blocking=False):
        handler._send(503, "{}")
        return
    try:
        sock = handler.connection
        sock.settimeout(10)
        # no batching of small packets, and little queued for a slow link: late numbers are useless
        sock.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_SNDBUF, 8192)
        handler.send_response(200)
        handler.send_header("Content-Type", "text/event-stream; charset=utf-8")
        handler.send_header("Cache-Control", "no-store")
        handler.end_headers()
        handler.wfile.write(b"retry: 2000\n\n")
        last, sent = None, time.monotonic()
        while ok():
            data = live()
            now = time.monotonic()
            if data.get("t") != last:
                last = data.get("t")
                f = fast_frame(data)
                if f:
                    body = json.dumps(_json_safe(f), default=str, separators=(",", ":"))
                    handler.wfile.write(b"data: " + body.encode("utf-8") + b"\n\n")
                    sent = now
            if now - sent >= FAST_BEAT_S:
                handler.wfile.write(b":\n\n")
                sent = now
            time.sleep(FAST_POLL_S)
    except (OSError, ValueError):
        pass                # page closed
    finally:
        slots.release()


ASSET_PATHS = ("/api/telemetry/mesh", "/api/telemetry/motion", "/api/pic")


def asset_answer(path):
    """(code, body, content type, headers) for a model, its moving parts or a picture. 404 when there is
    none, 503 when it exists and can't be downloaded now."""
    u = urllib.parse.urlsplit(path)
    q = {k: v[0] for k, v in urllib.parse.parse_qs(u.query).items()}
    keep = {"Cache-Control": "private, max-age=86400"}
    try:
        if u.path == "/api/pic":
            b = sc_assets.get(f"{q.get('k')}-{q.get('s')}", q.get("c"))
            if b:
                return 200, b, "image/webp", keep
        elif u.path == "/api/telemetry/motion":
            b = sc_assets.get("motion", q.get("c"))
            if b:
                return 200, b, "application/json", {"Content-Encoding": "gzip"}
        else:
            b = sc_slate_meshes.mesh_gz(q.get("c"))
            if b:
                return 200, b, "application/octet-stream", {"Content-Encoding": "gzip"}
    except sc_assets.Offline:
        return 503, "{}", "application/json", {"Retry-After": str(sc_assets.REST_S)}
    return 404, "{}", "application/json", None


def models_on():
    return load_config().get("models") is not False


def models_switch(on):
    with _CONFIG_LOCK:
        cfg = load_config()
        cfg.pop("models", None)
        if not on:
            cfg["models"] = False
            sc_assets.store().cancel_all()
        return save_config(cfg)


def _json_safe(o):
    """NaN and infinity become None. JSON.parse in the page rejects them."""
    if isinstance(o, float):
        return o if math.isfinite(o) else None
    if isinstance(o, dict):
        return {k: _json_safe(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_json_safe(v) for v in o]
    return o


# What you choose in the page that should outlive the browser: pinned blueprints (per
# account) and your main account (per channel). Kept apart from csr_config.json, which
# a folder change rewrites whole.
PREFS_NAME = "csr_prefs.json"
PREF_KEYS = ("pins", "main")


def prefs_path():
    return os.path.join(app_dir(), PREFS_NAME)


def load_prefs():
    try:
        d = json.load(open(prefs_path(), encoding="utf-8"))
    except Exception:
        d = {}
    return {k: d.get(k) if isinstance(d.get(k), dict) else {} for k in PREF_KEYS}


def save_prefs(prefs):
    try:
        json.dump({k: prefs.get(k) or {} for k in PREF_KEYS}, open(prefs_path(), "w", encoding="utf-8"), indent=2)
        return True
    except Exception as e:
        cerr(f"could not save preferences: {e}")
        return False


def merge_prefs(base, incoming):
    """Fold another set of prefs into base: pins are added per account, existing order
    first. A channel's main account is only taken when base has none."""
    out = {k: dict(base.get(k) or {}) for k in PREF_KEYS}
    for acct, keys in ((incoming or {}).get("pins") or {}).items():
        if not isinstance(keys, list):
            continue
        have = list(out["pins"].get(acct) or [])
        out["pins"][acct] = have + [k for k in keys if isinstance(k, str) and k not in have]
    for ch, acct in ((incoming or {}).get("main") or {}).items():
        if isinstance(acct, str) and acct and not out["main"].get(ch):
            out["main"][ch] = acct
    return out


def prefs_script(prefs):
    """The prefs as a JS literal, safe inside a <script>."""
    return json.dumps(prefs, ensure_ascii=False).replace("</", "<\\/")


def _cache_fetched(path):
    """The "fetched" date of a JSON catalogue, or "" for a legacy bare-list file —
    cheap to read, and what decides whether a bundled copy should replace it."""
    try:
        with open(path, encoding="utf-8") as fh:
            head = fh.read(200)
        m = re.search(r'"fetched":\s*"(\d{4}-\d\d-\d\d)"', head)
        return m.group(1) if m else ""
    except OSError:
        return ""


def _cache_version(path):
    """Game version of a catalogue, (5, 0, 205) from "version": "5.0.205-LIVE...", () if none."""
    try:
        with open(path, encoding="utf-8") as fh:
            m = re.search(r'"version":\s*"([^"]*)"', fh.read(200))
        return sc_names._game_ver(m.group(1)) if m else ()
    except OSError:
        return ()


def cache_file(name):
    """A cache path in app_dir, seeded from the bundled copy — and RE-seeded when the
    bundled copy is newer. The old rule (copy only when missing) meant a 1.5.0 exe kept
    serving the ship matrix a 1.3.0 install had cached in July: the Constellation Mk V
    Centaurus stayed filed as a Phoenix Emerald and the blueprint planner had no
    missions, because the app never looked at the fresher file it shipped with.
    Catalogues carry a "fetched" date; a cached file without one is the legacy shape
    and always loses to a bundled copy that has one."""
    dst = os.path.join(app_dir(), name)
    src = os.path.join(resource_dir(), name)
    if os.path.isfile(src) and os.path.abspath(src) != os.path.abspath(dst):
        replace = not os.path.exists(dst)
        if not replace and name.endswith(".json"):
            bundled = _cache_fetched(src)
            replace = bool(bundled) and bundled > _cache_fetched(dst)
            # one for a newer game version always wins, one for an older never does
            a, b = _cache_version(src), _cache_version(dst)
            if a and b and a != b:
                replace = a > b
        if replace:
            try:
                import shutil
                shutil.copyfile(src, dst)
            except Exception:
                pass
    return dst


# Resolvers loaded once in main()/serve() with app-data cache paths.
SHIPS = sc_names.ShipIndex()
ITEMS = sc_names.ItemIndex()
BPS = sc_names.BlueprintIndex()
XP = sc_names.XparrowIcons()
MIS = sc_names.MissionIndex()

# --------------------------------------------------------------------------- #
#  Log discovery
# --------------------------------------------------------------------------- #

# Star Citizen release channels: (folder name, display label), in priority order.
# Career stats default to LIVE; PTU / TP / etc. are kept as separate datasets and
# reachable via the channel dropdown. EPTU = Evocati/early PTU; TECH-PREVIEW = TP.
SC_CHANNELS = [
    ("LIVE", "LIVE"),
    ("PTU", "PTU"),
    ("EPTU", "EPTU"),
    ("TECH-PREVIEW", "TP"),
    ("HOTFIX", "HOTFIX"),
]

# Channels folded into another for career purposes. HOTFIX is a live-service
# emergency-patch branch (real live play on a temporary build), so its sessions
# count toward the LIVE career rather than showing as a separate channel.
CHANNEL_ALIAS = {"HOTFIX": "LIVE"}


def _channel_label(folder_name):
    up = (folder_name or "").upper()
    for folder, label in SC_CHANNELS:
        if up == folder:
            return label
    return up or "LIVE"


def _is_cachegen_log(path):
    """True for the launcher's shader-cache runs (`PSOCacheGen Build(...) ….log`).
    They sit in logbackups next to the game logs but are not play sessions."""
    return os.path.basename(path or "").lower().startswith("psocachegen")


def _game_logs(paths):
    return [p for p in paths if not _is_cachegen_log(p)]


def _channel_files(folder):
    """(files, live) for one channel folder (…/LIVE): its logbackups + Game.log."""
    lb = os.path.join(folder, "logbackups")
    files = _game_logs(glob.glob(os.path.join(lb, "*.log"))) if os.path.isdir(lb) else []
    live = os.path.join(folder, "Game.log")
    return files, (live if os.path.isfile(live) else None)


def _has_subchannels(path):
    """True if `path` contains recognised channel subfolders (LIVE/PTU/…)."""
    for folder, _ in SC_CHANNELS:
        f, l = _channel_files(os.path.join(path, folder))
        if f or l:
            return True
    return False


def _is_sc_folder(path):
    """True if `path` is a channel folder (has logbackups/Game.log) OR a
    StarCitizen root that contains channel subfolders (LIVE/PTU/…)."""
    f, l = _channel_files(path)
    return bool(f or l) or _has_subchannels(path)


def _sc_root(path):
    """Canonical StarCitizen root for a picked path. If it already holds channel
    subfolders it IS the root; if it's a single channel folder (…/LIVE) the root
    is its parent (so siblings like PTU/TECH-PREVIEW get discovered too)."""
    if _has_subchannels(path):
        return path
    f, l = _channel_files(path)
    if f or l:
        return os.path.dirname(os.path.normpath(path))
    # A saved channel folder can VANISH during normal play. CIG's own procedure for
    # applying a hotfix is to rename LIVE to HOTFIX, patch through the launcher, then
    # rename it back — so a path stored as …\StarCitizen\LIVE does not exist for the
    # length of that window. Without this, CSR found NO channels at all during it, not
    # even PTU, which never moved. Climb to the parent when the parent is a root.
    parent = os.path.dirname(os.path.normpath(path))
    if parent and parent != path and _has_subchannels(parent):
        return parent
    return path


def _channels_under(root):
    """Ordered (label, files, live) for every channel under `root` (LIVE first).
    `root` may also itself be a lone channel folder."""
    found, seen = [], set()
    f, l = _channel_files(root)
    if f or l:                                    # root is itself a channel folder
        lab = _channel_label(os.path.basename(os.path.normpath(root)))
        found.append((lab, f, l))
        seen.add(lab)
    for folder, label in SC_CHANNELS:
        if label in seen:
            continue
        f, l = _channel_files(os.path.join(root, folder))
        if f or l:
            found.append((label, f, l))
            seen.add(label)
    pr = {label: i for i, (_, label) in enumerate(SC_CHANNELS)}
    found.sort(key=lambda t: pr.get(t[0], 99))    # LIVE first (dedup priority)
    return found


def find_logs_recursive(root, cap=20000):
    """Every *.log anywhere under `root`, for importing a folder someone copied off
    another PC. They rarely preserve the `StarCitizen\\LIVE\\logbackups` layout — it
    might be a bare pile of logs, or nested a few folders deep — so structure isn't
    required. Channel attribution doesn't need it either: each log names its own
    channel in its `Executable:` line, so LIVE/PTU/TP still separate correctly."""
    out = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if not d.startswith(".")]
        for fn in filenames:
            if fn.lower().endswith(".log") and not _is_cachegen_log(fn):
                out.append(os.path.join(dirpath, fn))
                if len(out) >= cap:
                    return out
    return out


def resolve_channels(configured=None, explicit_logs=None, strict=False):
    """Return an ordered list of (label, files, live) — one entry per SC channel.

    `configured` is the folder the user picked in onboarding; it may be the
    StarCitizen root (containing LIVE / PTU / TECH-PREVIEW) OR a single channel
    folder (…/LIVE) — both work. `explicit_logs` (a --logs logbackups path)
    forces a single LIVE channel. Channels come back LIVE-first so cross-folder
    duplicate sessions dedup under LIVE downstream.

    `strict` disables the auto-detect fallback and looks ONLY at `configured`.
    Importing a folder copied from another PC must never silently fall back to
    THIS machine's install — that would rescan your own logs and report an import
    of zero, which looks like the copied folder was empty."""
    if explicit_logs and os.path.isdir(explicit_logs):
        live = os.path.join(os.path.dirname(os.path.normpath(explicit_logs)), "Game.log")
        return [("LIVE", _game_logs(glob.glob(os.path.join(explicit_logs, "*.log"))),
                 live if os.path.isfile(live) else None)]

    roots = []
    if configured and os.path.isdir(configured):
        roots.append(_sc_root(configured))
    if strict:
        for root in roots:
            found = _channels_under(root) if root else None
            if found:
                return found
        return []
    for cfg in (os.path.join(SCRIPT_DIR, "starlogs_config.json"),
                os.path.join(SCRIPT_DIR, "StarLogs-v0.9.1", "starlogs_config.json")):
        if os.path.isfile(cfg):
            try:
                for entry in json.load(open(cfg, encoding="utf-8")).get("installations", {}).values():
                    p = entry.get("path")
                    if p and os.path.isdir(p):
                        roots.append(_sc_root(p))
            except Exception:
                pass
    for drive in ("C:", "D:", "E:"):
        base = rf"{drive}\Program Files\Roberts Space Industries\StarCitizen"
        roots.append(base)
        roots.append(os.path.join(base, "StarCitizen"))           # some installs nest it twice

    for root in roots:
        if root and os.path.isdir(root):
            found = _channels_under(root)
            if found:
                return found
    return []


# --------------------------------------------------------------------------- #
#  Graphics settings  —  read (never written) from the channel's own profile
# --------------------------------------------------------------------------- #

SETTINGS_REL = os.path.join("user", "client", "0", "Profiles", "default", "attributes.xml")
_ATTR_RE = re.compile(r'<Attr\s+name="([^"]+)"\s+value="([^"]*)"')
#: the settings worth surfacing. Translated into tier names on the JS side (_SETSCALE):
#: the numbers are positions on one global 1–5 scale, but each setting exposes its own
#: subset of it in the menu, so the mapping is per-setting.
_SETTING_KEYS = (
    # "SysSpec" is the MASTER preset — the only quality value CSR will ever write. The
    # per-feature entries below are read for display only: each has its own ceiling
    # (this machine sits at 3, 4 and 5 simultaneously under AutoDetect), and writing one
    # would mean deciding what the rest should become.
    "SysSpec", "AutoDetect", "Width", "Height", "WindowMode", "MotionBlur",
    "Upscaling", "UpscalingTechnique", "UpscalingModel",
    "SysSpec_TextureQuality", "SysSpec_TextureDetail", "SysSpec_TextureFiltering",
    "SysSpec_TextureGround", "SysSpec_ShadowMaps", "SysSpec_ShadowScreenSpace",
    "SysSpec_ObjectDetail", "SysSpec_ObjectViewDistance",
    "SysSpec_PlanetVolumetricClouds",
    "SysSpec_GasCloud", "SysSpec_Fog", "SysSpec_PostProcessing",
    "SysSpec_Shading", "SysSpec_VideoComms", "SysSpec_WaterSim", "SysSpec_WaterCaustics",
    # Deliberately absent: SysSpec_Particles, SysSpec_PlanetTerrainVirtualTextures and
    # the legacy no-underscore SysSpecPlanetVolumetricClouds. attributes.xml stores
    # them, but the Graphics menu has no row for any of them — so CSR can neither name
    # their tiers with confidence nor point you at a slider to change them.
)
#: settings live beside the install, NOT in the log folder, so they exist only for
#: channels on THIS machine — never for logs imported from another PC.
_SETTINGS_CACHE = {}


def read_settings(channel_dir):
    """Parsed attributes.xml for one channel folder, or None. Read-only, always:
    CSR never writes game config — altering files under an anti-cheat is not a risk
    worth taking for a stats tool."""
    if not channel_dir:
        return None
    path = os.path.join(channel_dir, SETTINGS_REL)
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            raw = dict(_ATTR_RE.findall(fh.read()))
    except OSError:
        return None
    out = {k: raw[k] for k in _SETTING_KEYS if k in raw}
    return out or None


def _channel_dir(files, live):
    """The channel's install folder, from its live Game.log or logbackups path."""
    if live:
        return os.path.dirname(os.path.normpath(live))
    if files:
        return os.path.dirname(os.path.dirname(os.path.normpath(files[0])))
    return None


#: channel label -> install folder, so a write can find the file again later
_CHANNEL_DIRS = {}

#: telemetry index entries no session claimed. Filled by the page build.
_TLM_UNMATCHED: list = []

#: surface places from the archive, {channel: {grid: {name or code: [x, y, z, kind, named]}}}. By channel: the same
#: spot had another name on the PTU and the Tech Preview. Filled by the page build, merged with the live log for the slate's SURFACE map.
_SURFACE: dict = {}


def merge_surface(*sources):
    """One {grid: {key: point}} from several, oldest first. Later sources win on the same key, and on the same spot:
    a patch can rename a place."""
    out = {}
    for src in sources:
        for grid, pts in (src or {}).items():
            if isinstance(pts, dict):
                g = out.setdefault(grid, {})
                for k, p in pts.items():
                    g.pop(k, None)      # the newest sighting goes last
                    g[k] = p
    for grid, g in out.items():
        kept, spots = {}, {}
        for k in reversed(g):
            p = g[k]
            if isinstance(p, (list, tuple)) and len(p) >= 5 and p[4]:
                near = spots.setdefault(p[3], [])
                if any(abs(p[0] - q[0]) < 300 and abs(p[1] - q[1]) < 300 and abs(p[2] - q[2]) < 300 for q in near):
                    continue
                near.append(p)
            kept[k] = p
        out[grid] = dict(reversed(kept.items()))
    return out


def surface_by_channel(sessions):
    """{channel: surface places of its sessions, the latest names}"""
    by = {}
    for s in sessions:
        if s.get("surface"):
            by.setdefault(s.get("channel") or "LIVE", []).append(s)
    first = lambda s: str((s.get("fp") or ("",))[0] or "") if isinstance(s.get("fp"), (list, tuple)) else ""
    return {c: merge_surface(*(s["surface"] for s in sorted(ss, key=first))) for c, ss in by.items()}


def surface_payload(log_surface=None, sv=None):
    """The slate's surface places: the archive of the channel being played plus the live log, rounded to 100 m.
    `grids` is left out when the page already has revision `sv`."""
    grids = {}
    now = tlm_channel_now()
    chan = CHANNEL_ALIAS.get(now[0], now[0]) if now else "LIVE"
    for grid, pts in merge_surface(_SURFACE.get(chan), log_surface).items():
        grids[grid] = {k: [int(round(p[0], -2)), int(round(p[1], -2)), int(round(p[2], -2)), p[3], 1 if p[4] else 0]
                       for k, p in pts.items()
                       if isinstance(p, (list, tuple)) and len(p) >= 5}
    marks = chan == "LIVE"      # the built-in marker names are LIVE's, other channels name the same spots differently
    rev = "%08x" % zlib.crc32(json.dumps([grids, marks], sort_keys=True).encode("utf-8"))
    return {"rev": rev} if sv == rev else {"rev": rev, "grids": grids, "marks": marks}

# 5.0 reads server.game.telemetry.*, 1.0 (TECH-PREVIEW) reads grpc.client.server.*.
# Both are written so one user.cfg works on every channel. 5.0 also has the switch in its
# Options menu (saved in the profile) and makes its own passphrase, so CSR writes none.
TLM_CFG_LINE = "grpc.client.server.enabled = true"
TLM_CFG_LINE_50 = "server.game.telemetry.enabled = 1"
_TLM_CFG_RE_10 = re.compile(r"^\s*grpc\.client\.server\.enabled\s*=\s*(true|1)\s*$", re.I)
_TLM_CFG_RE_50 = re.compile(r"^\s*server\.game\.telemetry\.enabled\s*=\s*(true|1)\s*$", re.I)
_TLM_APPLIED_NAMES = ("GRPC_CLIENT_SERVER_ENABLED", "grpc-client-server-enabled",
                      "SERVER_GAME_TELEMETRY_ENABLED", "server-game-telemetry-enabled")
_TLM_APPLIED_LINES = 300
# the game says at startup whether it started the telemetry service (line ~180)
_TLM_SERVICE_ON = ("Service 'sc.game.telemetry.v1.GameTelemetryService' registered",
                   "[sc.game.telemetry.v1.GameTelemetryService]:")
_TLM_SERVICE_OFF = ("<GRPC Server> No services configured", "No Star Engine services started")
_TLM_SERVICE_LINES = 1500


TLM_CHANNEL_FRESH_S = 600


def tlm_channel_now():
    """(label, folder) of the channel whose Game.log was written last, or None. A log
    not written in the last 10 minutes doesn't count."""
    best = None
    cutoff = time.time() - TLM_CHANNEL_FRESH_S
    for label, cdir in list(_CHANNEL_DIRS.items()):
        try:
            mt = os.path.getmtime(os.path.join(cdir, "Game.log"))
        except (OSError, TypeError):
            continue
        if mt < cutoff:
            continue
        if best is None or mt > best[0]:
            best = (mt, label, cdir)
    return (best[1], best[2]) if best else None


def _user_cfg_lines(path):
    """(1.0 enable line present, 5.0 enable line present) in a user.cfg."""
    try:
        with open(path, encoding="utf-8-sig", errors="replace") as fh:
            lines = fh.readlines()
    except OSError:
        return False, False
    return (any(_TLM_CFG_RE_10.match(ln) for ln in lines),
            any(_TLM_CFG_RE_50.match(ln) for ln in lines))


def user_cfg_state(channel_dir):
    """{"line": user.cfg has a telemetry enable line (either version), "line50": it has the
    5.0 one, "game": Game Telemetry in the game's own options (None without a profile),
    "applied": the game launched after user.cfg last changed and its Game.log names the
    setting in its first lines, "service": True when that log shows the game started its
    telemetry service, False when it says it started none, None when the log doesn't say}."""
    out = {"line": False, "line50": False, "game": None, "applied": False, "service": None}
    if not channel_dir:
        return out
    cfg = os.path.join(channel_dir, "user.cfg")
    log = os.path.join(channel_dir, "Game.log")
    has10, has50 = _user_cfg_lines(cfg)
    out["line"], out["line50"] = has10 or has50, has50
    out["game"] = sc_telemetry.read_profile(channel_dir)["enabled"]
    try:
        cfg_mt = os.path.getmtime(cfg)
    except OSError:
        cfg_mt = 0.0
    try:
        if os.path.getmtime(log) <= cfg_mt:
            return out                      # a log from before the last user.cfg edit
        with open(log, encoding="utf-8", errors="replace") as fh:
            for i, ln in enumerate(fh):
                if i >= _TLM_SERVICE_LINES:
                    break
                if i < _TLM_APPLIED_LINES and not out["applied"] and any(n in ln for n in _TLM_APPLIED_NAMES):
                    out["applied"] = True
                if any(n in ln for n in _TLM_SERVICE_ON):
                    out["service"] = True
                    break
                if any(n in ln for n in _TLM_SERVICE_OFF):
                    out["service"] = False
                    break
    except OSError:
        pass
    return out


def enable_user_cfg(channel_dir):
    """Add the telemetry enable lines for 5.0 and 1.0 to the channel's user.cfg, each one
    only when it's missing. No passphrase: the game makes its own. Every other line is kept and the old
    file is copied to user.cfg.csr-bak first. An existing backup is kept, so it always
    holds the file from before CSR first touched it. The game reads user.cfg only at
    launch, so this is safe while it runs. Returns (ok, message)."""
    if not channel_dir or not os.path.isdir(channel_dir):
        return False, "No folder for that channel."
    path = os.path.join(channel_dir, "user.cfg")
    has10, has50 = _user_cfg_lines(path)
    add_lines = ([] if has50 else [TLM_CFG_LINE_50]) + ([] if has10 else [TLM_CFG_LINE])
    if not add_lines:
        return True, "Already in user.cfg."
    try:
        data = b""
        if os.path.isfile(path):
            with open(path, "rb") as fh:
                data = fh.read()
            if not os.path.exists(path + ".csr-bak"):
                shutil.copy2(path, path + ".csr-bak")
        add = "".join(ln + "\r\n" for ln in add_lines).encode("utf-8")
        if data and not data.endswith(b"\n"):
            add = b"\r\n" + add
        with open(path, "ab") as fh:
            fh.write(add)
    except OSError as e:
        return False, f"Could not write user.cfg: {e}"
    return True, "Added to user.cfg. Restart the game to turn it on."


# --------------------------------------------------------------------------- #
#  Live event watcher  —  tails each channel's Game.log while you play and
#  raises a crash / disconnect event the dashboard can show within seconds.
# --------------------------------------------------------------------------- #

#: Star Citizen's crash artefacts. The folder is rewritten on every CTD and holds a
#: screenshot of the moment it happened, so it doubles as an independent trigger.
def crashes_dir():
    base = os.environ.get("LOCALAPPDATA")
    return os.path.join(base, "Star Citizen", "Crashes") if base else None


_WATCH = {
    "on": False,
    "tails": {},        # log path -> byte offset already scanned
    "events": [],       # newest last; bounded
    "seq": 0,
    "crash_stamp": None,   # mtime of the Crashes folder, for the second trigger
    "live": False,         # a game session is currently writing
    "checked": {},         # channel -> {ts, size, exists} so the UI can show activity
    "started": None,
    "raised": 0,           # total events raised since start
    "tests": 0,            # synthetic events fired from the dashboard
    "lock": threading.Lock(),
    "boot_pending": {},  # channel -> (time seen, is_test); see _scan_chunk
    "soft_last": {},     # channel -> time a lost-player alert was last raised
    "game": None,        # is StarCitizen.exe running? None until first checked
}
WATCH_FAST = 2.0        # seconds between checks while a session is writing
WATCH_SOFT_COOLDOWN = 600   # a stuck client keeps writing the marker; alert once per 10 min
WATCH_IDLE = 15.0       # …and while nothing is running
WATCH_LIVE_GAP = 30     # log untouched for this long => session no longer live

#  ---- is Star Citizen actually running? ------------------------------------------
#  A log's timestamp alone can't answer this. The game's shutdown is drawn out — it
#  writes its closing blocks, then the process lingers — so for ~30 s after you quit,
#  "last written 4 s ago" still looks exactly like an active session. Asking Windows
#  for the process list settles it immediately.
#
#  This reads NOTHING from the game. It takes the same process-name snapshot Task
#  Manager shows, needs no elevation, and deliberately never calls OpenProcess — a
#  handle INTO StarCitizen.exe is the thing an anti-cheat has an opinion about, and
#  CSR has no reason to want one. The cost of a snapshot is well under a millisecond.
SC_EXE = "starcitizen.exe"
_TH32CS_SNAPPROCESS = 0x00000002
_PROC_CACHE = {"ts": 0.0, "on": None}      # (checked at, running?) — None = unknown
_PROC_TTL = 1.5                            # a snapshot is cheap, but not free


def _proc_api():
    """(kernel32, PROCESSENTRY32W), built once and cached.

    The struct has to be created ONCE rather than per call: ctypes binds argtypes to
    the exact class object, so a second — even byte-identical — class definition makes
    every later call raise ArgumentError. Cached separately from the answer so a
    failure to build it is remembered as "can't ask" rather than retried every poll."""
    if "api" in _PROC_CACHE:
        return _PROC_CACHE["api"]
    api = None
    try:
        import ctypes
        from ctypes import wintypes

        class _PE32W(ctypes.Structure):
            _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD),
                        ("th32ProcessID", wintypes.DWORD),
                        ("th32DefaultHeapID", ctypes.POINTER(ctypes.c_ulong)),
                        ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
                        ("th32ParentProcessID", wintypes.DWORD),
                        ("pcPriClassBase", ctypes.c_long), ("dwFlags", wintypes.DWORD),
                        ("szExeFile", ctypes.c_wchar * 260)]

        k32 = ctypes.WinDLL("kernel32", use_last_error=True)
        # the default restype is a 32-bit int, which truncates a 64-bit HANDLE
        k32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
        k32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
        k32.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_PE32W)]
        k32.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_PE32W)]
        k32.CloseHandle.argtypes = [wintypes.HANDLE]
        api = (ctypes, k32, _PE32W)
    except Exception:
        api = None
    _PROC_CACHE["api"] = api
    return api


def _sc_process_running():
    """True/False if Windows could be asked, None if it couldn't (non-Windows, or the
    API refused). None means 'don\'t know' and every caller falls back to log mtime."""
    now = time.time()
    if now - _PROC_CACHE["ts"] < _PROC_TTL:
        return _PROC_CACHE["on"]
    _PROC_CACHE["ts"] = now
    api = _proc_api() if os.name == "nt" else None
    if api is None:
        _PROC_CACHE["on"] = None
        return None
    ctypes, k32, _PE32W = api
    try:
        snap = k32.CreateToolhelp32Snapshot(_TH32CS_SNAPPROCESS, 0)
        if not snap or snap == ctypes.c_void_p(-1).value:
            _PROC_CACHE["on"] = None
            return None
        try:
            e = _PE32W()
            e.dwSize = ctypes.sizeof(_PE32W)
            found = False
            ok = k32.Process32FirstW(snap, ctypes.byref(e))
            while ok:
                if e.szExeFile.lower() == SC_EXE:
                    found = True
                    break
                ok = k32.Process32NextW(snap, ctypes.byref(e))
        finally:
            k32.CloseHandle(snap)
        _PROC_CACHE["on"] = found
        return found
    except Exception:
        _PROC_CACHE["on"] = None
        return None

        class _PE32W(ctypes.Structure):
            _fields_ = [("dwSize", wintypes.DWORD), ("cntUsage", wintypes.DWORD),
                        ("th32ProcessID", wintypes.DWORD),
                        ("th32DefaultHeapID", ctypes.POINTER(ctypes.c_ulong)),
                        ("th32ModuleID", wintypes.DWORD), ("cntThreads", wintypes.DWORD),
                        ("th32ParentProcessID", wintypes.DWORD),
                        ("pcPriClassBase", ctypes.c_long), ("dwFlags", wintypes.DWORD),
                        ("szExeFile", ctypes.c_wchar * 260)]

        k32 = _PROC_CACHE.get("k32")
        if k32 is None:
            k32 = ctypes.WinDLL("kernel32", use_last_error=True)
            # the default restype is a 32-bit int, which truncates a 64-bit HANDLE
            k32.CreateToolhelp32Snapshot.restype = wintypes.HANDLE
            k32.CreateToolhelp32Snapshot.argtypes = [wintypes.DWORD, wintypes.DWORD]
            k32.Process32FirstW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_PE32W)]
            k32.Process32NextW.argtypes = [wintypes.HANDLE, ctypes.POINTER(_PE32W)]
            k32.CloseHandle.argtypes = [wintypes.HANDLE]
            _PROC_CACHE["k32"] = k32
        snap = k32.CreateToolhelp32Snapshot(_TH32CS_SNAPPROCESS, 0)
        if not snap or snap == ctypes.c_void_p(-1).value:
            _PROC_CACHE["on"] = None
            return None
        try:
            e = _PE32W()
            e.dwSize = ctypes.sizeof(_PE32W)
            found = False
            ok = k32.Process32FirstW(snap, ctypes.byref(e))
            while ok:
                if e.szExeFile.lower() == SC_EXE:
                    found = True
                    break
                ok = k32.Process32NextW(snap, ctypes.byref(e))
        finally:
            k32.CloseHandle(snap)
        _PROC_CACHE["on"] = found
        return found
    except Exception:
        _PROC_CACHE["on"] = None
        return None
MAX_EVENTS = 40


# called with each new event (the tray shows it as a Windows notification)
_EVENT_HOOKS = []


def _push_event(kind, severity, title, detail, extra=None):
    """Record an event for the dashboard. Deduped on (kind,title) within 60s so a
    crash seen by BOTH the log tail and the Crashes folder is reported once."""
    ev = _record_event(kind, severity, title, detail, extra)
    if ev:
        for hook in list(_EVENT_HOOKS):
            try:
                hook(dict(ev))
            except Exception:
                pass
    return ev


def _record_event(kind, severity, title, detail, extra=None):
    now = time.time()
    with _WATCH["lock"]:
        for e in reversed(_WATCH["events"]):
            if e["kind"] == kind and e["title"] == title and now - e["ts"] < 60:
                return None
            if now - e["ts"] > 60:
                break
        _WATCH["seq"] += 1
        ev = {"id": _WATCH["seq"], "ts": now, "kind": kind, "severity": severity,
              "title": title, "detail": detail, "seen": False}
        if extra:
            ev.update(extra)
        _WATCH["events"].append(ev)
        _WATCH["raised"] += 1
        del _WATCH["events"][:-MAX_EVENTS]
        return ev


def _scan_chunk(text, channel, test=False):
    """Raise events for anything noteworthy in freshly-appended log text.

    `test` marks synthetic events from the dashboard's buttons. They are never
    written to a log and so never reach the crash history — the flag lets the UI
    say so instead of offering a link to a record that will not contain them."""
    if CRASH_MARK in text:
        c = parse_crash_report(text) or {"exception": "UNKNOWN"}
        exc = c.get("exception") or "UNKNOWN"
        label, actionable, advice = CRASH_KIND.get(
            exc, ("Crash", False, "Star Citizen stopped unexpectedly."))
        _push_event("crash", "bad", f"{label} — {channel}",
                    c.get("gpu_msg") or advice,
                    {"exception": exc, "digest": c.get("digest"), "crash": c,
                     "actionable": actionable, "test": test})
    for line in text.splitlines():
        m = DISCO_RE.search(line) if "cause=" in line else None
        if not m or NET_LOCAL_MARK in line:
            continue
        code, reason = m.groups()
        if code in BENIGN_NET_CODES:
            continue
        meaning = NET_CODE_MEANING.get(code)
        _push_event("net", "warn" if meaning else "info",
                    f"{meaning or 'Disconnected (code ' + code + ')'} — {channel}",
                    f"{NET_TIMEOUT_TEXT} Code 30000." if code == "30000" else
                    f"Star Citizen reported code {code}: {reason.strip() or 'no reason given'}."
                    + (" That is a server-side fault — nothing on your PC caused it."
                       if code in NET_SERVER_SIDE else ""),
                    {"code": code, "test": test})
    # Lost your player. The marker repeats on every starmap interaction while the
    # client is stuck (26 times in 4 minutes in the session it was found in), and the
    # 60 s de-dup in _push_event would re-raise it every minute. One alert per
    # channel per cooldown is enough — nothing changes until the player relogs.
    if SOFT_MARK in text and SOFT_NULL in text:
        _now = time.time()
        _last = _WATCH["soft_last"].get(channel)
        if test or _last is None or _now - _last >= WATCH_SOFT_COOLDOWN:
            _WATCH["soft_last"][channel] = _now
            _push_event("soft", "bad", f"Lost your player — {channel}",
                        "The game is still running but your client has no player entity "
                        "any more: no body, nothing responds, and the starmap can't plot a "
                        "route. That is the server's replication layer, not your PC. It "
                        "doesn't recover on its own — exit to menu or close the game and "
                        "log back in.",
                        {"test": test})
    # Dropped to the main menu. Live, the "did play continue?" test can't be applied
    # yet — so the drop is only PARKED here. watch_tick() raises it once the log has
    # grown again, which is the player back in the game. If they had simply quit, the
    # log stops and the parked drop is discarded when the next session rotates it.
    # A parked return is confirmed by the client finishing a join to a PU server in a
    # later chunk — the player is back in. Checked before parking, so a fresh event in
    # this chunk cannot confirm itself.
    _pend = _WATCH["boot_pending"].get(channel)
    if _pend and all(k in text for k in PU_JOIN):
        _WATCH["boot_pending"].pop(channel, None)
        _push_event("boot", "warn", f"Back to the main menu — {channel}",
                    "Star Citizen returned you to the front end mid-session and you carried "
                    "on. It logs this as you asking to disconnect whether you did or the "
                    "server dropped you — since the 2026 builds the log cannot tell them apart.",
                    {"test": _pend[1]})
    if BOOT_FRONTEND in text and BOOT_DISCO_RE.search(text):
        cut = BOOT_DISCO_RE.search(text).start()
        if not any(k in text[max(0, cut - 4000):cut] for k in BOOT_INTENT):
            _WATCH["boot_pending"][channel] = (time.time(), test)


def watch_tick():
    """One pass over every watched log. Cheap: stat, then read only new bytes."""
    live = False
    now = time.time()
    # Asked once per tick and shared by every channel. None = couldn't be determined,
    # in which case the log's own timestamp is the only evidence and is used alone.
    game = _sc_process_running()
    _WATCH["game"] = game
    for label, cdir in list(_CHANNEL_DIRS.items()):
        path = os.path.join(cdir, "Game.log")
        try:
            st = os.stat(path)
        except OSError:
            _WATCH["checked"][label] = {"ts": now, "size": 0, "exists": False,
                                        "idle": None, "mtime": None}
            continue
        _WATCH["checked"][label] = {"ts": now, "size": st.st_size, "exists": True,
                                    "idle": round(now - st.st_mtime),
                                    "mtime": st.st_mtime}
        # A fresh timestamp only means a session is live if the game is still there.
        # Without this the ~30 s of shutdown writes read as "reading as you play"
        # after you have already quit — which is exactly what it looked like.
        if now - st.st_mtime < WATCH_LIVE_GAP and game is not False:
            live = True
        off = _WATCH["tails"].get(path)
        if off is None:
            # first sight of this log: start at the end, so starting CSR mid-session
            # doesn't replay an hour of history as "new" alerts
            _WATCH["tails"][path] = st.st_size
            continue
        if st.st_size < off:               # log rotated / new session started
            off = 0
        if st.st_size == off:
            continue
        try:
            with open(path, "rb") as fh:
                fh.seek(off)
                chunk = fh.read(st.st_size - off)
        except OSError:
            continue
        _WATCH["tails"][path] = st.st_size
        # A parked drop is confirmed by the log growing again well after it: the
        # player rejoined. Checked BEFORE this chunk is scanned, so a fresh drop in
        # this same chunk doesn't confirm itself.
        # A parked return that never sees a server join again was a log-off: forget it.
        _pend = _WATCH["boot_pending"].get(label)
        if _pend and now - _pend[0] >= 1200:
            _WATCH["boot_pending"].pop(label, None)
        _scan_chunk(chunk.decode("utf-8", "replace"), label)
    # second, independent trigger: SC's crash folder being rewritten
    cd = crashes_dir()
    if cd:
        try:
            stamp = os.path.getmtime(cd)
        except OSError:
            stamp = None
        if stamp and _WATCH["crash_stamp"] and stamp > _WATCH["crash_stamp"]:
            shot = os.path.join(cd, "screenshot.jpg")
            _push_event("crash", "bad", "Star Citizen crashed",
                        "A crash report was just written by the game.",
                        {"screenshot": os.path.isfile(shot)})
        if stamp:
            _WATCH["crash_stamp"] = stamp
    _WATCH["live"] = live
    return live


def watch_loop():
    cd = crashes_dir()
    _WATCH["started"] = time.time()
    try:
        _WATCH["crash_stamp"] = os.path.getmtime(cd) if cd and os.path.isdir(cd) else None
    except OSError:
        _WATCH["crash_stamp"] = None
    while _WATCH["on"]:
        try:
            live = watch_tick()
        except Exception:
            live = False                   # a watcher fault must never kill the app
        time.sleep(WATCH_FAST if live else WATCH_IDLE)


def start_watcher():
    if _WATCH["on"]:
        return
    _WATCH["on"] = True
    threading.Thread(target=watch_loop, daemon=True).start()


def watch_events(include_seen=False):
    with _WATCH["lock"]:
        return [dict(e) for e in _WATCH["events"] if include_seen or not e["seen"]]


def ack_events(upto_id=None):
    with _WATCH["lock"]:
        for e in _WATCH["events"]:
            if upto_id is None or e["id"] <= upto_id:
                e["seen"] = True


def watch_status():
    """What the watcher is doing, for the dashboard. Cheap enough to ride along on
    every /api/status poll."""
    now = time.time()
    # `ago` is when CSR last looked, which is the same instant for every channel — they
    # are all stat'ed in one pass. It belongs to the watcher, not to a channel, so it is
    # reported once below instead of being printed identically on each card.
    chans = [{"channel": k,
              "kb": round(v["size"] / 1024),
              "idle": v["idle"],
              "mtime": v.get("mtime"),      # epoch seconds; the per-channel fact
              "exists": v["exists"]}
             for k, v in sorted(_WATCH["checked"].items())]
    last = max((v["ts"] for v in _WATCH["checked"].values()), default=now)
    return {"on": _WATCH["on"], "live": _WATCH["live"],
            "poll": WATCH_FAST if _WATCH["live"] else WATCH_IDLE,
            "raised": _WATCH["raised"], "tests": _WATCH["tests"],
            # true / false / null — null means Windows couldn't be asked, and the UI
            # then says nothing about the game rather than guessing from the log
            "game": _WATCH.get("game"),
            "ago": round(now - last, 1) if _WATCH["checked"] else None,
            "uptime": round(now - _WATCH["started"]) if _WATCH["started"] else 0,
            "channels": chans}


#: Synthetic log text for the dashboard's test buttons. Fired through the SAME
#: _scan_chunk() the real tailer uses, so a passing test exercises the actual
#: parsing, classification and filtering — not a shortcut that only proves the
#: toast renders. 'benign' is the important one: it must produce NOTHING.
_TEST_CHUNKS = {
    "crash": (
        "Cloud Imperium Games public crash handler taking over...\n"
        "Exception STATUS_CRYENGINE_GPU_CRASH(0x2BADFF59) addr=0x1 digest=csrtest0001\n"
        "Is fatal error: No\nIs GPU crash: Yes\n"
        "- GPU crash message: GPU CRASH (async): simulated event from CSR's test button. [x]\n"
        "Is Timeout: No\nIs out of system memory: No\nIs out of video memory: No\n"
        "Process Memory Status: 14000MB working set size, 38000MB commit size (39000MB peak), 9000MB left\n"
        "System Memory Status: 63122MB total physical, 21000MB free physical, 75922MB commit limit\n"
        "All crash related data successfully handed over to crash info collector process\n"),
    "oom": (
        "Cloud Imperium Games public crash handler taking over...\n"
        "Exception STATUS_CRYENGINE_OUT_OF_SYSMEM(0xE0000008) addr=0x1 digest=csrtest0002\n"
        "Is out of system memory: Yes\n"
        "Process Memory Status: 31000MB working set size, 61000MB commit size (62000MB peak), 100MB left\n"
        "System Memory Status: 63122MB total physical, 900MB free physical, 75922MB commit limit\n"
        "All crash related data successfully handed over to crash info collector process\n"),
    "net": '<t> [Notice] <Channel Disconnected> cause=30024 reason="Back-end services are unresponsive"\n',
    "soft": ('<t> [Notice] <CMapDisplayStarMap::PopulateQuantumPath> No player entity available '
             'when populating quantum path, cancelling route. Vehicle entity: null, '
             'MapUserEntityId: 0 [Team_CGP5][UI]\n'
             '<t> [Notice] <CMapDisplayStarMap::CancelQuantumRoute> We are requesting a '
             'cancellation of the quantum route [Team_CGP5][UI]\n'),
    "benign": ('<t> [Notice] <Channel Disconnected> cause=30010 reason="Nub destroyed"\n' * 4 +
               '<t> [Notice] <Channel Disconnected> cause=30016 reason="Remote Disconnect - Player requested disconnect"\n'
               '<t> [Notice] <Channel Disconnected> cause=30028 reason="Remote Disconnect - player inactive"\n'),
}


def fire_test_event(kind):
    """Push synthetic log text through the real scanner. Returns events raised."""
    chunk = _TEST_CHUNKS.get(kind)
    if chunk is None:
        return None
    before = _WATCH["raised"]
    _WATCH["tests"] += 1
    # A counter in the channel name keeps the 60-second de-dup from silently
    # swallowing a second press, and makes clear on screen that it isn't real.
    fire_test_event.n = getattr(fire_test_event, "n", 0) + 1
    _scan_chunk(chunk, f"TEST #{fire_test_event.n}", test=True)
    return _WATCH["raised"] - before


def sc_is_running():
    """True if a Star Citizen client is up. Writing settings underneath a running
    game is pointless — it holds them in memory and rewrites the file on exit — so
    every write is refused while it's open."""
    if os.name != "nt":
        return False
    try:
        out = subprocess.run(["tasklist", "/FI", "IMAGENAME eq StarCitizen.exe", "/NH"],
                             capture_output=True, text=True, timeout=10,
                             creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        return "StarCitizen.exe" in (out.stdout or "")
    except Exception:
        return False                       # can't tell — don't block the user


def settings_backup_path(channel_dir):
    """Pristine copy — the state before CSR ever touched the file. Written once."""
    return os.path.join(channel_dir, SETTINGS_REL) + ".csr-backup"


def settings_prev_path(channel_dir):
    """Rolling copy — the state immediately before the LAST change. Rewritten every
    time, so a mis-click can be undone without discarding every later change too."""
    return os.path.join(channel_dir, SETTINGS_REL) + ".csr-prev"


def settings_restore_points(channel_dir):
    """What can be rolled back to, for the UI."""
    out = {}
    if not channel_dir:
        return out
    for key, path in (("prev", settings_prev_path(channel_dir)),
                      ("original", settings_backup_path(channel_dir))):
        try:
            out[key] = {"when": datetime.fromtimestamp(
                os.path.getmtime(path)).strftime("%d-%b-%Y %H:%M")}
        except OSError:
            pass
    return out


def restore_settings(channel_dir, which="prev"):
    """Copy a restore point back over attributes.xml. Same guards as writing."""
    if not channel_dir:
        return False, "no install folder for that channel"
    path = os.path.join(channel_dir, SETTINGS_REL)
    src = settings_prev_path(channel_dir) if which == "prev" \
        else settings_backup_path(channel_dir)
    if not os.path.isfile(src):
        return False, "no backup to restore from"
    if sc_is_running():
        return False, "Star Citizen is running — close it first, or it will overwrite this on exit"
    try:
        # the file being replaced becomes the new undo point, so restore is itself
        # undoable and the user can toggle back if they restored the wrong one
        if os.path.isfile(path):
            shutil.copy2(path, settings_prev_path(channel_dir) + ".swap")
        tmp = path + ".csr-tmp"
        shutil.copy2(src, tmp)
        os.replace(tmp, path)
        swap = settings_prev_path(channel_dir) + ".swap"
        if os.path.isfile(swap):
            os.replace(swap, settings_prev_path(channel_dir))
    except OSError as e:
        return False, f"could not restore: {e}"
    return True, "restored"


def write_settings(channel_dir, changes):
    """Apply {key: value} to a channel's attributes.xml, in place.

    Only the `value=` of existing <Attr> entries is rewritten — no keys are added,
    none removed, and the rest of the file is untouched byte-for-byte. The original
    is copied to <file>.csr-backup first (once, so the backup always represents the
    state before CSR ever touched it) which is what makes this reversible.

    Returns (ok, message, applied_dict)."""
    if not channel_dir:
        return False, "no install folder for that channel", {}
    path = os.path.join(channel_dir, SETTINGS_REL)
    if not os.path.isfile(path):
        return False, "settings file not found", {}
    if sc_is_running():
        return False, "Star Citizen is running — close it first, or it will overwrite this on exit", {}
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            text = fh.read()
    except OSError as e:
        return False, f"could not read settings: {e}", {}

    applied = {}
    for key, val in changes.items():
        val = str(val)
        pat = re.compile(r'(<Attr\s+name="%s"\s+value=")([^"]*)(")' % re.escape(key))
        m = pat.search(text)
        if not m:
            continue                       # never invent a setting the game didn't write
        if m.group(2) != val:
            applied[key] = [m.group(2), val]
            text = pat.sub(lambda mm: mm.group(1) + val + mm.group(3), text, count=1)
    if not applied:
        return True, "already set — nothing to change", {}

    try:
        backup = settings_backup_path(channel_dir)
        if not os.path.exists(backup):
            shutil.copy2(path, backup)          # pristine, written once
        shutil.copy2(path, settings_prev_path(channel_dir))   # undo point, every time
        # write via a temp file in the same folder, then replace: a crash mid-write
        # can't leave the game with a half-written settings file
        tmp = path + ".csr-tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            fh.write(text)
        os.replace(tmp, path)
    except OSError as e:
        return False, f"could not write settings: {e}", {}
    return True, f"applied {len(applied)} change(s)", applied


def revert_settings(channel_dir):
    """Restore the backup taken before CSR's first write."""
    if not channel_dir:
        return False, "no install folder for that channel"
    path = os.path.join(channel_dir, SETTINGS_REL)
    backup = settings_backup_path(channel_dir)
    if not os.path.isfile(backup):
        return False, "no CSR backup exists for this channel"
    if sc_is_running():
        return False, "Star Citizen is running — close it first"
    try:
        shutil.copy2(backup, path)
    except OSError as e:
        return False, f"could not restore: {e}"
    return True, "settings restored to the state before CSR changed them"


# --------------------------------------------------------------------------- #
#  Parsing helpers
# --------------------------------------------------------------------------- #

ENV_RE = re.compile(r"pub-sc-alpha-(\d)(\d)(\d)-")      # -> major.minor  (490 = 4.9)
BRANCH_RE = re.compile(r"sc-alpha-(\d+)\.(\d+)\.")       # fallback
# Tech-Preview *feature* branches carry no version at all (`Branch: scp-crafting`,
# `@env_session: 'ptu-scp-crafting-…'`), so the two patterns above find nothing and the
# session used to land in no patch bucket — it still counted toward the career, which is
# why a channel's career could exceed the sum of its patches. Those builds are named by
# their BRANCH rather than by FileVersion: the client reports "1.0.172" on them, and
# listing a "Patch 1.0" next to 4.10 implies a 1.0 release that hasn't happened.
NAMED_BRANCH_RE = re.compile(r"Branch:\s*([a-z][a-z0-9]*(?:-[a-z0-9]+)+)\s*$", re.I)
FILEVER_RE = re.compile(r"(?:File|Product)Version:\s*(\d+)\.(\d+)\.")
FULLVER_RE = re.compile(r"(?:File|Product)Version:\s*([\d.]+)")
# the log's `Executable:` line names the channel the session ACTUALLY ran from
# (…\LIVE\Bin64\, …\TECH-PREVIEW\Bin64\, …) — the ground truth for channel
# attribution, immune to logs being copied between channel folders.
EXE_CHANNEL_RE = re.compile(r"[\\/](LIVE|PTU|EPTU|TECH-PREVIEW|HOTFIX)[\\/]Bin64", re.I)
SHIP_RE = re.compile(r"control token for '([A-Za-z][A-Za-z0-9_]+?)_\d{6,}'")
MISSION_RE = re.compile(r"MissionId\[([^\]]+)\].*?CompletionType\[([^\]]+)\]")
ATTACH_RE = re.compile(r"AttachmentReceived> Player\[[^\]]+\] Attachment\[[^,]+,\s*([^,]+),")
# which port an attachment went to: hand = drawn/readied, stocked/sidearm = carried in loadout
ATTACH_PORT_RE = re.compile(r"Port\[([a-zA-Z0-9_]+)\]")
# reload proxy: an AmmoRepool request names the weapon's magazine class in Source[...]
# (the Source[...] group is also what makes this match once per request — see scan_log)
AMMO_RE = re.compile(r"Type\[AmmoRepool\].*?Source\[([a-zA-Z0-9_]+)\]")
# item transfer between inventories; same one-line-per-request rule as AMMO_RE
MOVE_RE = re.compile(r"Type\[Move\].*?Source\[([a-zA-Z0-9_]+)\]")
# looting: accessing an external inventory -> class + instance id (dedup by id)
LOOT_RE = re.compile(r"Requesting access token for User\[[^\]]+\] on Inventory\[([A-Za-z0-9_]+?)_(\d{6,})[,\]]")
# the entity id (3rd field) of anything the player attaches to themselves = gear they OWN
ATTACH_ID_RE = re.compile(r"AttachmentReceived> Player\[[^\]]+\] Attachment\[[^\]]*,\s*(\d{6,})\]")
# words that mark an accessed inventory as wearable gear (a corpse-loot candidate)
_GEAR_WORDS = ("_armor_", "_combat_", "_backpack", "_legs", "_core", "_helmet",
               "_utility_", "_flightsuit", "_arms", "_undersuit", "_pants", "_torso")
QT_RE = "Player Selected Quantum Target - Local"
# A selected target is an intention; the drive ARRIVING is a jump. Across the 2026
# archive selections outrun arrivals ~1.4x (re-targeting, aborted spool-ups), and a
# player who recalled "two jumps" had three arrivals — the one to a mission beacon
# had slipped their mind. Arrivals are the count; selections are kept as context.
QT_ARRIVE = "Quantum Drive Arrived - Arrived at Final Destination"
# HUD notifications (logged since 4.5) — the queue line appears once per notification id.
# Language packs decorate contract titles ([100 Rep], [BP]*, <EM4>…</EM4>); all stripped.
NOTIF_RE = re.compile(r'Added notification "(.*?)" \[(\d+)\]')
JURIS_RE = re.compile(r"^(?:Entered (.+?) Jurisdiction|Journal Entry Added: Jurisdiction: (.+?))\s*$")
CONTRACT_NOTIF_RE = re.compile(r"^Contract (Accepted|Complete|Failed):\s*(.+?)\s*$")
# "Minor Injury Detected - Left arm - Tier 2 Treatment Required" (HUD, 4.4+)
INJURY_RE = re.compile(r"^(Minor|Moderate|Severe|Critical) Injury Detected - ([A-Za-z ]+?) - Tier (\d)", re.I)
# "Quantum Travel Calibration Started By <pilot>" — names the pilot, so a jump under
# someone else's hands is a crew jump. The notice for one's own jumps only exists
# from 4.8; crew jumps are there from 4.4.
QT_CAL_RE = re.compile(r"^Quantum Travel Calibration Started By (\S+)")
# "New Objective: Deliver 0/183 SCU of Potassium to Ruin Station above Pyro VI"
HAUL_RE = re.compile(r"^New Objective: Deliver (\d+)/(\d+) SCU of (.+?) to (.+?):?\s*$")
NOTIF_MISSION_RE = re.compile(r"MissionId: \[([0-9a-f-]+)\], ObjectiveId: \[([^\]]*)\]")
# med-bed surgery: who, which bed, in which ship (none = a hospital), which parts
MEDBED_RE = re.compile(r"<MED BED HEAL> Actor: (\S+) .*?Perform surgery event Success, med bed name: (\S+), vehicle name: (\S+), (.*)$")
PU_JOIN = ('Context Establisher Done', 'gamerules="SC_Default"', 'establisher="Network"')


def server_seconds(events, end, dur):
    """Seconds on a game server: each join (PU_JOIN) runs until the next return to the menu
    ([CSessionManager::RequestFrontEnd]) or the end of the log. Never more than `dur`, the
    session's playtime. `events` is [("J"|"F", datetime)] in log order."""
    if not dur:
        return 0.0
    total, on = 0.0, None
    for kind, t in events:
        if kind == "J" and on is None:
            on = t
        elif kind == "F" and on is not None:
            total += max(0.0, (t - on).total_seconds())
            on = None
    if on is not None and end is not None:
        total += max(0.0, (end - on).total_seconds())
    return min(total, dur)
LZ_VISIT_GAP = 600           # armistice-zone entries closer than this are one visit


def _notif_clean(text):
    """A HUD notification's text as the player read it, minus markup and language-pack
    decorations: '<EM4>Help Protect Site [500 Rep] [BP]*</EM4>: ' -> 'Help Protect Site'."""
    t = re.sub(r"</?EM\d>", "", text or "").replace("\xa0", " ")
    t = re.sub(r"\[[^\]]*\bRep\]\*?", "", t)
    t = re.sub(r"\[BP\]\*?", "", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t.rstrip(":").strip()
DEAD_RE = "ActorState] Dead"
LOGIN_RE = re.compile(r"Handle\[([^\]]+)\]")
NICK_RE = re.compile(r'nickname="([^"]+)"')
# Fallback for reduced-logging builds (e.g. some 4.10 PTU) that drop the Handle[…]
# login line: the LOCAL player's own inventory/actor errors name them as the
# container owner. This is local-player-specific (CSCLocalPlayer… class), so it
# won't pick up the OTHER players whose names also appear in the log.
LOCAL_HANDLE_RE = re.compile(r"LocalPlayer\w*.*?owned by '([^']+)'")
CONTRACT_RE = re.compile(r"contract \[([A-Za-z][A-Za-z0-9_]+?)(?:_\d+)?\]")
MARKER_MID_RE = re.compile(r"missionId \[([0-9a-f-]{36})\]")
FLEET_RE = re.compile(r"Retrieved \d+ entitlements out of (\d+) vehic")
# Crafting blueprints (4.7+) reach the log ONLY as HUD notifications, and not in one
# shape: most builds queue each one ("Added notification … [id]") and then log its
# lifecycle (Next / StartFade / Remove) under <UpdateNotificationItem>. The text is
# whatever the player's UI shows: community language packs (StarStrings, ScCompLangPack)
# rename components ("Mil/1/D Tundra", 'MIL-2A "XL-1"'), append a [BP] badge and, in
# some versions, wrap the WHOLE string in <EM4>…</EM4> — so the quote is followed by
# markup, not by "Received". 15 blueprints vanished when the pattern was anchored on
# that quote. So nothing is anchored on it, every line form is matched, and receipts
# are deduplicated by the notification id, which is unique within a session. The
# name runs to the closing `: " [id]` and may itself contain quotes
# (Atzkav "Mirage" Sniper Rifle) — a [^"]* match truncates those to the bare model
# and silently merges every skin of a gun into one entry.
BLUEPRINT_RE = re.compile(r'Received Blueprint: (.*?): " \[(\d+)\]')


def _bp_clean(name):
    """The display name as the HUD shows it: markup tags and the [BP] badge removed,
    the occasional non-breaking space normalised (five of them in one player's logs)."""
    name = re.sub(r"</?EM\d>", "", name).replace("\xa0", " ")
    name = re.sub(r"\s*\[BP\]", "", name)
    return re.sub(r"\s+", " ", name).strip()
DEAD_ZONE_RE = re.compile(r"ejected from zone '([A-Za-z][A-Za-z0-9_]+?)_\d{6,}'")
COLLISION_RE = "FatalCollision"
# --- LEGACY combat (old format, only in pre-Nov-2025 / patch 4.1–4.3 logs) ---
ACTOR_KILL_RE = re.compile(
    r"<Actor Death> CActor::Kill: '([^']+)' \[\d+\] in zone '([^']*)' "
    r"killed by '([^']+)' \[\d+\] using '([^']*)' \[Class [^\]]*\] "
    r"with damage type '([^']*)'")
VDESTROY_RE = re.compile(
    r"<Vehicle Destruction> CVehicle::OnAdvanceDestroyLevel: Vehicle '([^']+)' \[\d+\] "
    r"in zone '([^']*)'.*?driven by '([^']*)' \[\d+\] "
    r"advanced from destroy level (\d+) to (\d+) caused by '([^']*)'")
# 4.10.3+: one line per vehicle damage-state change, with the killer and the owner's id.
VKILL_RE = re.compile(
    r"<Vehicle Destroyed> Vehicle '[^']+' \[(\d+)\] class '([^']+)' "
    r"\(owner player \[(\d+)\], driver \[\d+\]\) destroyed: reason \[(\w+)\] "
    r"level \[(\d+)\] -> \[(\d+)\] .*?killer '([^']*)' \[(\d+)\]")
GAMERULES_RE = re.compile(r'gamerules="([^"]+)"')
# shop purchases: item buys carry a price + item class + quantity; commodity buys
# carry a price only (the good is a resourceGUID we don't name).  client_price is
# the TOTAL for the transaction (it scales with quantity), so it sums as spend.
ITEMBUY_RE = re.compile(r"client_price\[([\d.]+)\].*?itemName\[([^\]]+)\] quantity\[(\d+)\]")
COMMBUY_RE = re.compile(r"\bprice\[([\d.]+)\]")

# --- machine profile & stability (all from the log's own startup header) -------
# Every build since 4.1 writes the same rig banner, so these work across the whole
# archive. NOTE: "D3D Adapter: Description" looks like the obvious GPU source but is
# absent from most 4.1/4.2/4.7 logs — the "Logging video adapters:" block is the one
# present everywhere, and it also says which adapter actually renders. We read that.
HOSTCPU_RE = re.compile(r"Host CPU:\s*(.+?)\s*$")
CORES_RE = re.compile(r"Logical CPU Count:\s*(\d+)")
RAM_RE = re.compile(r"(\d+)MB physical memory installed,\s*(\d+)MB available")
ADAPTER_RE = re.compile(r"^\s*-\s+(.+?)\s+\(vendor = 0x([0-9a-fA-F]+)")
VRAM_RE = re.compile(r"Dedicated video memory:\s*(\d+)\s*MB")
SUITABLE_RE = re.compile(r"Suitable rendering device:\s*(yes|no)", re.I)
DRIVER_RE = re.compile(r"Driver version \(UMD\):\s*([\d.]+)")
# Sessions that ran on Vulkan have no "D3D Adapter:" block at all — they report the
# driver through VulkanMetric instead. Reading both is what makes the driver timeline
# continuous across SC's DX11 → Vulkan transition, and tells us which renderer ran.
# One authoritative line naming the adapter actually chosen. Deliberately NOT the
# "VulkanMetric - Driver" lines: those repeat per enumerated device, so the last one
# read is the integrated GPU's driver (2.0.353), not the discrete card's (596.36.0.0).
VKCHOSEN_RE = re.compile(
    r"Chosen Vulkan GPU Device \((.+?)\) Driver Version \(([\d.]+)\)(?: Vulkan API \(([\d.]+)\))?")
DISPLAY_RE = re.compile(r"Current display mode is (\d+)x(\d+)")
OSVER_RE = re.compile(r"^Windows .*?\(build ([\d.]+)\)", re.M)
DLSS_RE = re.compile(r"GPU: DLSS Support\s*=\s*(.+?)\s*$")
# SC benchmarks the CPU and GPU on EVERY launch — a real per-session time series.
PERFIDX_RE = re.compile(r"Performance Index:\s*([\d.]+)\s*\(CPU\),\s*([\d.]+)\s*\(GPU\)")
# How the session ended. Seen in practice: 30016 (player quit / closed window) and
# 30024 (back-end services unresponsive). A log with no such line at all ended
# abnormally — crash, kill, or power loss.
QUIT_RE = re.compile(r"CSystem::Quit invoked with - cause=(\d+), reason=([^,]+)")

# --- crash reports -----------------------------------------------------------
# Star Citizen writes its own post-mortem into the log. This marker is EXCLUSIVE to
# crashes (0 hits across 200 clean logs), so it is positive evidence of a CTD rather
# than the inference-from-a-missing-quit-line we relied on before.
CRASH_MARK = "public crash handler taking over"
CRASH_MARK_B = CRASH_MARK.encode()
CRASH_TAIL = 40000         # bytes at the end of a log that the crash report is read from
CRASH_EXC_RE = re.compile(
    r"Exception (\w+)\((0x[0-9A-Fa-f]+)\)(?:\s+addr=\S+)?(?:\s+digest=([0-9a-f]+))?")
CRASH_FLAG_RE = re.compile(
    r"Is (fatal error|GPU crash|Timeout|out of system memory|out of video memory): (Yes|No)")
CRASH_GPUMSG_RE = re.compile(r"GPU crash message: ([^\[\n]+)")
CRASH_PMEM_RE = re.compile(
    r"Process Memory Status: (\d+)MB working set size, (\d+)MB commit size \((\d+)MB peak\)")
CRASH_SMEM_RE = re.compile(r"System Memory Status: (\d+)MB total physical, (\d+)MB free physical")

# --- frame-time / FPS --------------------------------------------------------
# Written on level unload AND on normal shutdown (present in 165/200 clean logs), so
# this is per-session performance data, not a crash-only artefact. The bucket columns
# are a frame-time histogram; the last one ("slower") is frames over 50 ms — hitches.
PROF_FPS_RE = re.compile(
    r"CPU \((MainThread|WholeFrame)\)\s*:\s*([\d.]+) FPS \(([\d.]+) ms\)\|([\d.%|\s]+)")
PROF_ENT_RE = re.compile(r"Entities\s+: Min: (\d+) Max: (\d+) Avg: (\d+)")
PROF_FRAMES_RE = re.compile(r"Frames\s+: (\d+)")
PROF_WSET_RE = re.compile(r"Memory \(WorkingSet\)\s*: Min: ([\d.]+) MB Max ([\d.]+)")

# --- network / session events ------------------------------------------------
DISCO_RE = re.compile(r'cause=(\d+) reason="([^"]*)"')
#  ---- dropped to the main menu -------------------------------------------------
#  Being kicked back to the front end mid-session is, in the log, indistinguishable
#  from quitting: BOTH are `cause=30016 reason="Remote Disconnect - Player requested
#  disconnect"`, and both carry isRemote=1 because the server closes the channel
#  either way. The game says the player asked to leave even when they did not.
#
#  Three signals together separate them, checked against 1,288 logs:
#    1. gamerules="SC_Default" — the persistent universe, not the front end or Arena
#       Commander (`Nub destroyed` on SC_Frontend fires constantly and means nothing).
#    2. no client-side quit request in the 20 s before it. When the player leaves on
#       purpose the client logs its own intent first (RequestQuitLobby / DisconnectCmd
#       / CSystem::Quit); when the server drops them, nothing precedes it.
#    3. the client goes back to the front end within 15 s, and then keeps logging for
#       another 2 minutes — i.e. the player rejoined and carried on, which is what
#       makes it a drop rather than the end of the session.
#  240 of the events that pass (1) and (3) are excluded by (2) as deliberate exits.
#
#  The 2026 builds (11010425 onward) broke signal (2): the client now writes
#  RequestQuitLobby ~7 s AFTER the disconnect, on entering the front end, for drops and
#  deliberate exits alike. All 274 qualifying events in the 2026 archive have no intent
#  before and a lobby quit after, and a session where the player confirmed a deliberate
#  "exit to menu" from a server queue looked identical to a drop. No network-fault line
#  precedes real drops reliably either (14%). So from 2026 the figure is honestly
#  "returned to the main menu mid-session", drops and exits together, and the UI says
#  so. The intent test stays: it still holds for 2025-era logs.
BOOT_INTENT = ("RequestQuitLobby", "DisconnectCmd", "CSystem::Quit")
BOOT_FRONTEND = "[CSessionManager::RequestFrontEnd]"
BOOT_DISCO_RE = re.compile(
    r'cause=30016 reason="Remote Disconnect - Player requested disconnect"'
    r'[^\n]*?gamerules="SC_Default"')
BOOT_INTENT_WINDOW = 20      # seconds a quit request stays "recent"
BOOT_FRONTEND_WINDOW = 15    # seconds allowed between the drop and the menu load
# (a return to the menu counts only if a PU server join follows it — see PU_JOIN; the old
#  "log kept growing for 120 s" test also passed a slow log-off)
#  ---- lost your player (a "soft crash") --------------------------------------------
#  The game keeps running and the log keeps growing, but the client no longer has a
#  player entity: no body, no interactions, nothing responds. The one line that is
#  EXCLUSIVE to that state is the starmap giving up on a route because there is no
#  player to route for — 0 hits across ~3,700 clean logs, 26 in the one session it
#  happened in. Everything else that session logged (LOST ENTITY PTR bursts, quantum
#  drives whose vehicle "does not exist", the Replicant unbinding the player) also
#  shows up in sessions that played on fine, so none of those can be the trigger.
#  The catch: the line is only written when the player opens the starmap or picks a
#  QT target. A soft crash where they close the game without touching the map leaves
#  no trace. Undercounting is the safe direction.
SOFT_MARK = "No player entity available when populating quantum path"
SOFT_NULL = "Vehicle entity: null"
SOFT_GAP = 600               # seconds; hits closer than this are the same episode
#  ---- servers -----------------------------------------------------------------------
#  Every PU server join names the shard: shard[pub_euw1b_12881860_020] is a Europe server
#  on build 12881860. Logged from June 2025. Four regions in practice, matching the four
#  the launcher offers; anything new falls back to its code rather than a guess.
JOIN_PU_RE = re.compile(r"<Join PU>.*?shard\[([a-z]+_([a-z]+\d+)[a-z]?_[^\]]*)\]")
REGION_NAMES = {"use1": "US East", "usw2": "US West", "euw1": "Europe",
                "ape1": "Asia", "apse2": "Australia"}
#  ---- gear lost on death -----------------------------------------------------------
#  About 30 s after a death the client builds the body's item-recovery record and logs
#  every item on it, one line each, all within the same second. The line also fires for
#  other bodies streamed in nearby (2,587 lists against 666 of the player's own across
#  the archive), so a list is the player's only when most of its item ids are gear they
#  attached to themselves earlier in the session. It covers on-foot deaths, which the
#  ship-death count can't see: 543 of the 666 have no death line near them.
CORPSE_ITEM_MARK = "Adding non kept item [CSCActorCorpseUtils"
CORPSE_ITEM_RE = re.compile(r"Item '[A-Za-z0-9_]+?_(\d{6,}) - Class\(([^)]+)\)")
CORPSE_GAP = 5               # seconds; one body's list is written inside one second
#: the body itself, not gear — present on every list, lost on none
CORPSE_BODY_RE = re.compile(r"(body_|pu_protos_|pu_head_|default_lensdisplay|hair|facial_hair|"
                            r"universal_stubble|universal_necksock|mobiglas|fp_visor)", re.I)
#: codes that fire during EVERY normal session — 30010 alone appears ~5× per log.
#: Alerting on these would bury a real fault in noise, so they are never raised.
BENIGN_NET_CODES = {"30010", "30016", "30028"}
#: the game's own menu channel closing on every load-in (cause=30076 DisconnectLight).
#: Its remote end is the client itself, a real disconnect names the server's address.
NET_LOCAL_MARK = "remoteAddr=<local>"
#: the ones worth interrupting someone for. The community calls these "30k errors";
#: there is no literal "30k" in the log — it is shorthand for the 30000-series codes.
NET_CODE_MEANING = {
    "30024": "Back-end services unresponsive",
    "30000": "Connection timed out",
    "30013": "Server raised a signal",
    "30015": "Signed in from somewhere else",
    "41045": "Timed out waiting for game rules",
    "41058": "Player query failed",
    "41070": "Timed out waiting for your character",
    "64004": "Server could not resolve your location",
    "64008": "Server could not resolve your location",
    "64010": "Location lookup timed out",
    "67001": "Server database unreachable",
    "70003": "Authentication timed out",
    "70006": "Client integrity violation",
}
#: which of the above are CIG's problem rather than the player's, so the alert can
#: say so outright instead of leaving someone to suspect their own connection
#: 30000 is not one of them: it only means nothing arrived for 30 s, and a dropped
#: connection at the player's end logs exactly the same line as a dead server
NET_SERVER_SIDE = {"30024", "30013", "41045", "41058", "41070",
                   "64004", "64008", "64010", "67001"}
NET_TIMEOUT_TEXT = "No data from the server for 30 s. Could be the server or your connection."
#: plain-English translation + whether the player can act on it
CRASH_KIND = {
    "STATUS_CRYENGINE_GPU_CRASH":  ("Graphics driver crash", True,
        "The GPU stopped responding. Star Citizen's own advice is to update or disable "
        "overlay/recording software (Discord, OBS, RTSS, GeForce Experience)."),
    "STATUS_CRYENGINE_OUT_OF_SYSMEM": ("Ran out of system memory", True,
        "The game exhausted available RAM. Closing background applications, or more RAM, "
        "is the only real fix."),
    "STATUS_CRYENGINE_WATCH_DOG":  ("Hang / watchdog timeout", True,
        "A frame took so long the game gave up on itself — often heavy streaming from a "
        "slow drive, or a stalled server."),
    "EXCEPTION_ACCESS_VIOLATION":  ("Game bug", False,
        "The client read memory it shouldn't have. This is a fault in Star Citizen — "
        "nothing on your machine caused it and no setting prevents it."),
    "EXCEPTION_BREAKPOINT":        ("Game assertion failed", False,
        "The client tripped one of its own internal checks. A build problem, not yours."),
    "STATUS_CRYENGINE_FATAL_ERROR": ("Fatal engine error", False,
        "The engine shut itself down deliberately after an unrecoverable error."),
}
CTX_ERR_WINDOW = 10        # seconds before the crash whose [Error] lines are kept as context
CTX_ERR_TOP = 3            # distinct error tags reported
CTX_FIELD_MAX = 120        # cap on any free-text field lifted from the log
CTX_ERR_RE = re.compile(r"\[Error\]\s*<([^>]*)>")
CTX_ERR_CLS_RE = re.compile(r"Class\(([A-Za-z0-9_]+)\)")
CTX_ERR_ENT_RE = re.compile(r"entity \[([A-Za-z][A-Za-z0-9_]+?)_\d{6,}")
CTX_ERR_TO_RE = re.compile(r"intent to attach to \[([A-Za-z][A-Za-z0-9_]+?)_\d{6,}")


def parse_crash_report(text):
    """Pull Star Citizen's post-mortem out of a log tail. Returns None if absent."""
    if CRASH_MARK not in text:
        return None
    out = {}
    m = CRASH_EXC_RE.search(text)
    if m:
        out["exception"], out["code"] = m.group(1), m.group(2)
        if m.group(3):
            out["digest"] = m.group(3)
    for k, v in CRASH_FLAG_RE.findall(text):
        if v == "Yes":
            out[{"fatal error": "fatal", "GPU crash": "gpu", "Timeout": "timeout",
                 "out of system memory": "oom", "out of video memory": "oovram"}[k]] = True
    m = CRASH_GPUMSG_RE.search(text)
    if m:
        out["gpu_msg"] = re.sub(r"\s+", " ", m.group(1)).strip()[:200]
    m = CRASH_PMEM_RE.search(text)
    if m:
        out["ws_mb"], out["peak_commit_mb"] = int(m.group(1)), int(m.group(3))
    m = CRASH_SMEM_RE.search(text)
    if m:
        out["sys_mb"], out["free_mb"] = int(m.group(1)), int(m.group(2))
    return out or None


class CrashContext:
    """What the client was doing when it went down. Fed every log line in order; at the
    crash, snapshot() reports only what the log actually said — a field it never saw is
    left out rather than guessed.

    phase: "loading" (launch, or between a PU join request and the join completing),
    "game" (in a PU session), "leaving" (the client asked for the front end but its
    loading screen hasn't shown yet — still the same place, the session is tearing
    down), "menu" (the front end is up), and "arena" / "starmarine" (an Arena Commander
    or Star Marine match: an EA_ game mode, which never logs a <Join PU>).

    Only a front-end request made from "game" counts as leaving: the client also writes
    one at launch (RequestFrontEndReason="ProcessBootRequest"), before any join."""

    def __init__(self):
        self.phase = "loading"         # a log starts mid-launch
        self.join_ts = None            # when the PU server join completed
        self.where = None              # last HUD jurisdiction
        self.ship_cls = None           # class of the ship last granted control
        self.errs = deque()            # (ts, tag, cls, to) of recent [Error] lines

    def feed(self, line, prefix):
        """One log line, in order. `prefix` is its raw _ts_prefix() (or None); it is only
        parsed on the rare lines that need a time, since this runs on every line."""
        if "Loading screen for Frontend_Main" in line:
            self.phase = "menu"
            self.where = self.ship_cls = None
        if "<Join PU>" in line:
            self.phase = "loading"
            self.where = self.ship_cls = self.join_ts = None
        if "Context Establisher Done" in line:
            if all(k in line for k in PU_JOIN):
                self.phase = "game"
                if self.join_ts is None:
                    self.join_ts = parse_dt(prefix)
            elif 'gamerules="EA_' in line:
                gm = GAMERULES_RE.search(line)
                self.phase = "starmarine" if gm and gm.group(1).startswith("EA_FPS") else "arena"
                self.where = self.ship_cls = self.join_ts = None
        if BOOT_FRONTEND in line and self.phase == "game":
            self.phase = "leaving"
        if 'Added notification "' in line:
            nm = NOTIF_RE.search(line)
            jm = JURIS_RE.match(_notif_clean(nm.group(1))) if nm else None
            if jm:
                self.where = (jm.group(1) or jm.group(2)).strip()
        if "granted control token for '" in line:
            m = SHIP_RE.search(line)
            if m:
                self.ship_cls = m.group(1)
        elif "releasing control token for '" in line or DEAD_RE in line:
            self.ship_cls = None
        if "[Error] <" in line and prefix:
            m = CTX_ERR_RE.search(line)
            ts = parse_dt(prefix) if m else None
            if ts:
                cm = CTX_ERR_CLS_RE.search(line) or CTX_ERR_ENT_RE.search(line)
                tm = CTX_ERR_TO_RE.search(line)
                self.errs.append((ts, m.group(1), cm.group(1) if cm else "",
                                  tm.group(1) if tm else ""))
                while (ts - self.errs[0][0]).total_seconds() > CTX_ERR_WINDOW:
                    self.errs.popleft()

    def snapshot(self, crash_ts):
        out = {"phase": self.phase}
        if self.phase in ("game", "leaving") and self.join_ts and crash_ts:
            out["into_s"] = max(0, int((crash_ts - self.join_ts).total_seconds()))
        if self.where:
            out["where"] = self.where[:CTX_FIELD_MAX]
        if self.ship_cls:
            out["ship_cls"] = self.ship_cls[:CTX_FIELD_MAX]
        if crash_ts:
            tags, classes, targets = Counter(), defaultdict(Counter), defaultdict(Counter)
            for ts, tag, cls, to in self.errs:
                if 0 <= (crash_ts - ts).total_seconds() <= CTX_ERR_WINDOW:
                    tags[tag] += 1
                    if cls:
                        classes[tag][cls] += 1
                    if to:
                        targets[tag][to] += 1
            last = []
            for tag, n in tags.most_common(CTX_ERR_TOP):
                e = {"tag": tag[:CTX_FIELD_MAX], "n": n}
                if classes[tag]:
                    e["cls"] = classes[tag].most_common(1)[0][0][:CTX_FIELD_MAX]
                if targets[tag]:
                    e["to"] = targets[tag].most_common(1)[0][0][:CTX_FIELD_MAX]
                last.append(e)
            if last:
                out["last_err"] = last
        return out


# Ship time. Boarding puts you in the ship's crew channel ("You have joined channel
# '<ship> : <owner>'", 5 lines per burst), getting off writes the matching "left" line.
# Both are in the log from build 10967244 (Dec 2025). A log that starts with you already
# aboard (bedlogged in the ship) has no join: a seat exit or "left" line for a ship with
# no channel line yet starts it at the PU join that began that stretch of play. Such a
# span almost never gets a "left" line (4 of 434 in a real archive), so it ends at that
# ship's last seat exit, the last sign you were aboard. A seat stint no stretch covers
# (after a death, or after the channel was left) counts as aboard for its own length.
# The Drake Command Module has its own channel and token. Its time goes to the
# Caterpillar or Ironclad seen in the same log.
# Seat time: the exit is the exact ClearDriver line. Builds up to 10633661 (Nov 2025)
# also logged the "granted" entry; later ones don't, and the first ItemNavigation or
# auto-dock line naming the ship since the last exit stands in for it.
SHIP_CHAN_RE = re.compile(r"You have (joined|left the) channel '(.+?) : ([^']+)'")
SHIP_TOKEN_RE = re.compile(r"(granted|releasing) control token for '([A-Za-z][A-Za-z0-9_]+?)_(\d{6,})'")
SHIP_NAV_RE = re.compile(r"\| (?:NOT )?AUTH \| ([A-Za-z][A-Za-z0-9_]+?)_(\d{6,})\[")
SHIP_DOCK_RE = re.compile(r"AutoDock vehicle \[([A-Za-z][A-Za-z0-9_]+?)_(\d{6,}) ")
SHIP_SPAN_MAX = 12 * 3600      # one stretch aboard or seated, same guard as party time
SHIP_UNLOC = "@vehicle_Name"   # some builds write the channel name as this key + the class


def _ship_model(cls):
    """'RSI_Constellation_Mk5_Centaurus' -> 'constellation': the word a crew channel
    name ('RSI Constellation Mk V Centaurus') shares with the game class."""
    parts = cls.split("_")
    return (parts[1] if len(parts) > 1 else parts[0]).lower()


def _ship_is_cls(key):
    return " " not in key and "_" in key


def _ship_key_has(key, model):
    """Does an aboard key (channel ship name, or a class) name the ship whose model word
    is `model`? Names split on anything not a letter or digit ('Aegis Idris-P')."""
    if _ship_is_cls(key):
        return _ship_model(key) == model
    return model in re.split(r"[^a-z0-9]+", key.lower())


def has_crew_channel(patch, build):
    """Does this build log crew-channel joins? From 4.5.167 (build 10967244) on. An
    unknown patch counts as yes. 4.10 rebranded the build to 1.0.x, so the patch decides
    first and the build only splits 4.5."""
    p = _ver_tuple(patch)
    if p == (0,):
        return True
    return p > (4, 5) or (p == (4, 5) and _ver_tuple(build)[:3] >= (4, 5, 167))


def logs_vehicle_kills(patch, build):
    """Does this build log <Vehicle Destroyed>? From 4.10.200 on. An empty patch counts
    as yes, like has_crew_channel. On 4.10 and on a named Tech-Preview branch the build
    decides."""
    if not patch:
        return True
    p = _ver_tuple(patch)
    if p == (0,):
        return _ver_tuple(build)[:3] >= (4, 10, 200)
    return p > (4, 10) or (p == (4, 10) and _ver_tuple(build)[:3] >= (4, 10, 200))


SHIP_HOSTS = {"caterpillar", "ironclad"}    # ships a Drake Command Module plugs into


def _ship_words(key):
    if _ship_is_cls(key):
        return {_ship_model(key)}
    return set(re.split(r"[^a-z0-9]+", key.lower()))


def _ship_is_cm(key):
    return "command module" in key.lower() or "command_module" in key.lower()


def _union_secs(spans):
    total, end = 0.0, None
    for a, b in sorted(spans):
        if end is None or a > end:
            total += (b - a).total_seconds()
            end = b
        elif b > end:
            total += (b - end).total_seconds()
            end = b
    return total


class ShipTime:
    """Time aboard each ship and in its pilot seat, for one log. Fed every line in
    order; result() closes whatever is still open at the log's last line. A log is one
    run of the game, so time offline never lands inside one."""

    def __init__(self, chan=True):
        self.chan = chan               # build logs crew channels (else no woke-aboard guess)
        self.anchor = None             # PU join that began this stretch of play
        self.open = {}                 # aboard key -> (start, owner)
        self.woke = {}                 # woke-aboard key -> last seat exit
        self.seen = set()              # aboard keys that had any line this log
        self.spans = []                # (key, start, end, owner)
        self.grant = {}                # entity id -> (class, granted at)  (old builds)
        self.first = {}                # entity id -> (class, first line) since the last exit
        self.stints = []               # (class, start, end) in the pilot seat
        self.hosts = []                # (time, key) a Caterpillar / Ironclad was seen

    def _close(self, key, end, name=None):
        start, owner = self.open.pop(key)
        last_exit = self.woke.pop(key, None)
        if last_exit and not name:             # only a "left" line outlasts the exit
            end = last_exit
        self.spans.append((name or key, start, end, owner))

    def _close_all(self, ts):
        for key in list(self.open):
            self._close(key, ts)
        for cls, t0 in self.grant.values():
            self.stints.append((cls, t0, ts))
        self.grant.clear()
        self.first.clear()
        self.anchor = None

    def _host(self, key, ts):
        if SHIP_HOSTS & _ship_words(key):
            self.hosts.append((ts, key))

    def _rekey(self, key, t):
        """A Command Module key -> the host it was plugged into: the host named by a
        channel if there is one (seat and aboard then share a key), the latest seen at
        or before `t`, else the first seen after."""
        if not _ship_is_cm(key) or not self.hosts:
            return key
        pool = [h for h in self.hosts if not _ship_is_cls(h[1])] or self.hosts
        before = [k for ts, k in pool if ts <= t]
        return before[-1] if before else pool[0][1]

    def feed(self, line, prefix):
        if "control token for '" in line:
            m = SHIP_TOKEN_RE.search(line)
            ts = parse_dt(prefix) if m else None
            if not ts:
                return
            kind, cls, eid = m.groups()
            self._host(cls, ts)
            if kind == "granted":
                self.grant.setdefault(eid, (cls, ts))
                return
            t0 = (self.grant.pop(eid, None) or self.first.get(eid) or (None, None))[1]
            if t0:
                self.stints.append((cls, t0, ts))
            self.first.clear()
            model = _ship_model(cls)
            woke = next((k for k in self.woke if _ship_key_has(k, model)), None)
            if woke:
                self.woke[woke] = ts
            elif any(_ship_key_has(k, model) for k in self.open):
                pass
            elif (self.chan and self.anchor
                    and not any(_ship_key_has(k, model) for k in self.seen)):
                self.open[cls] = (self.anchor, None)      # woke up aboard
                self.woke[cls] = ts
                self.seen.add(cls)
            elif self.chan and t0:
                self.spans.append((cls, t0, ts, None))    # at least the seat stint
        elif "channel '" in line and "notification" in line:
            m = SHIP_CHAN_RE.search(line)
            ts = parse_dt(prefix) if m else None
            if not ts:
                return
            kind, name, owner = m.group(1), m.group(2).strip(), m.group(3).strip()
            if name.startswith(SHIP_UNLOC):
                name = name[len(SHIP_UNLOC):]
            self._host(name, ts)
            woke = next((k for k in self.woke if k != name
                         and _ship_key_has(name, _ship_model(k))), None)
            if kind == "joined":
                if name not in self.open:
                    if woke:
                        self._close(woke, ts)
                    self.open[name] = (ts, owner)
            elif name in self.open:
                self._close(name, ts)
            elif woke:
                self._close(woke, ts, name)                # the woke-aboard span gets its name
            elif name not in self.seen and self.anchor:
                self.spans.append((name, self.anchor, ts, owner))
            self.seen.add(name)
        elif "[ItemNavigation]" in line or "AutoDock vehicle [" in line:
            m = SHIP_NAV_RE.search(line) or SHIP_DOCK_RE.search(line)
            if m and m.group(2) not in self.first:
                ts = parse_dt(prefix)
                if ts:
                    self.first[m.group(2)] = (m.group(1), ts)
                    self._host(m.group(1), ts)
        elif DEAD_RE in line or "Loading screen for Frontend_Main" in line:
            ts = parse_dt(prefix)
            if ts:
                self._close_all(ts)
        elif "Context Establisher Done" in line and all(k in line for k in PU_JOIN):
            ts = parse_dt(prefix)
            if ts:
                self.first.clear()
                if self.anchor is None:
                    self.anchor = ts

    def result(self, end, handle):
        if end:
            self._close_all(end)
        me = (handle or "").lower().strip()
        cap = timedelta(seconds=SHIP_SPAN_MAX)
        per_ship, seat, all_spans, crew = defaultdict(list), defaultdict(list), [], []
        for key, a, b, owner in self.spans:
            b = min(b, a + cap)
            if b <= a:
                continue
            per_ship[self._rekey(key, a)].append((a, b))
            all_spans.append((a, b))
            if owner and me and owner.lower() != me:
                crew.append((a, b))
        for cls, a, b in self.stints:
            b = min(b, a + cap)
            if b > a:
                seat[self._rekey(cls, a)].append((a, b))
        # per ship as one combined stretch: a ship and its Command Module overlap
        return {"aboard": {k: round(_union_secs(v)) for k, v in per_ship.items()},
                "aboard_secs": round(_union_secs(all_spans)),
                "crew_secs": round(_union_secs(crew)),
                "seat": {k: round(_union_secs(v)) for k, v in seat.items()
                         if round(_union_secs(v)) > 0}}


# Loading screens. The game writes one line when each screen closes, with how long it
# stayed up: "Loading screen for pu : SC_Frontend closed after 36.19 seconds". The
# screen opened that many seconds before its stamp. Every log has them. `Frontend_Main`
# is the main menu; `pu` is Stanton, the other systems carry their own name and the
# Arena Commander / Star Marine maps are `EA_<map>_<mode>`.
LOADING_RE = re.compile(r"Loading screen for (\S+) : \S+ closed after ([\d.]+) seconds")
LOAD_DEST = {"pu": "Stanton", "Frontend_Main": "menu"}
LOAD_HUNG = 900                # a screen up for 15 min is a hang, kept out of every number
PU_DESTS = ("Stanton", "Pyro", "Nyx")


def load_dest(raw):
    if raw.startswith("EA_"):
        return "Arena Commander"
    return LOAD_DEST.get(raw, raw)


class LoadScreens:
    """Loading-screen times, launch to login, and time on the main menu for one log."""

    def __init__(self):
        self.loads = []            # [dest, secs] per screen, hung ones left out
        self.hung = 0
        self.login_at = None       # first <LoginCompleted>
        self.startup_at = None     # when the first main-menu screen opened
        self.menu_at = None        # when the menu you are sitting on came up
        self.menu_s = 0.0
        self.load_s = 0.0          # seconds of every screen that was not hung

    def feed(self, line, prefix):
        if "Loading screen for " in line:
            m = LOADING_RE.search(line)
            close = parse_dt(prefix) if m else None
            if close is None:
                return
            secs = float(m.group(2))
            dest = load_dest(m.group(1))
            opened = close - timedelta(seconds=secs)
            if self.menu_at is not None:
                self.menu_s += max(0.0, (opened - self.menu_at).total_seconds())
                self.menu_at = None
            first_menu = dest == "menu" and self.startup_at is None
            if first_menu:
                self.startup_at = opened          # startup ends where this screen came up
            if dest == "menu":
                self.menu_at = close
            if secs > LOAD_HUNG:
                self.hung += 1
            else:
                self.loads.append([dest, secs])
                self.load_s += secs
        elif self.login_at is None and "<LoginCompleted>" in line:
            self.login_at = parse_dt(prefix)

    def result(self, first, last):
        """`first` / `last` are the log's first and last stamps (UTC datetimes)."""
        if self.menu_at is not None and last:
            self.menu_s += max(0.0, (last - self.menu_at).total_seconds())
        return {
            "loads": self.loads, "loads_hung": self.hung, "load_s": round(self.load_s, 1),
            "login_s": round((self.login_at - first).total_seconds(), 1)
            if self.login_at and first else None,
            "startup_s": round(max(0.0, (self.startup_at - first).total_seconds()), 1)
            if self.startup_at and first else None,
            "menu_s": round(self.menu_s, 1),
        }


def _mk_combat():
    """Empty per-venue combat tally (used for both PU and Arena Commander)."""
    return {"lc": Counter(), "wpn_ship": Counter(), "wpn_fps": Counter(),
            "ram": Counter(), "killed": Counter(), "killedby": Counter()}
SHOPNAME_RE = re.compile(r"shopName\[([^\]]+)\]")
_NPC_MARK = ("pu_pilots", "pu_human", "pu_populace", "pu_ai", "npc", "aimodule",
             "kopion", "quasigrazer", "marok", "vanduul", "ninetails", "criminal",
             "hostile", "enemy", "creature", "populationcontrol", "_ai_", "gunner",
             "outlaw", "pirate", "frigate", "turret", "guard", "soldier",
             # environment / props / mission entities (not real players)
             "hazard", "toggleable", "effect", "physical", "shipjacker", "_hub",
             "hub_", "module", "destructible", "prop_", "dummy", "target_",
             "sentry", "drone", "panel", "door", "elevator", "kiosk", "terminal",
             "container", "debris", "wreck", "station", "outpost", "bunker",
             "defense", "defence", "spawn", "mission", "interact", "trolley",
             "_medium_", "_light_", "_heavy_", "physicsgrid", "wildlife", "animal")
_NPCID_RE = re.compile(r"_\d{6,}$")


def _pretty_wpn(cls):
    """Clean a legacy ship-weapon class id -> readable name."""
    c = re.sub(r"_S\d+.*$", "", cls or "")        # drop size + spawn id
    c = re.sub(r"_\d{4,}$", "", c)
    return c.replace("_", " ").strip() or (cls or "")


def _merge_named(counter, namer):
    """Collapse a class->count Counter to displayname->count (drops None names)."""
    out = Counter()
    for cls, c in counter.items():
        nm = namer(cls)
        if nm:
            out[nm] += c
    return out


# ship-weapon manufacturer codes -> full names (for the fallback formatter)
_SHIPWPN_MAN = {
    "KLWE": "Klaus & Werner", "BEHR": "Behring", "MXOX": "MaxOx",
    "HRST": "Hurston Dynamics", "AMRS": "Amon & Reese", "APAR": "Apocalypse Arms",
    "GATS": "Gallenson Tactical", "KBAR": "Kroneg", "RSI": "RSI", "AEGS": "Aegis",
    "VNCL": "Vanduul", "ESPR": "Esperia", "BANU": "Banu", "GRIN": "Greycat",
}
# component words that mean a prefix match landed on a ship part, not a weapon
_NONWPN_WORDS = ("seat", "turret", "cockpit", "chair", "bed", "door", "hatch",
                 "panel", "console", "screen", "ladder", "elevator", "thruster",
                 "cooler", "shield generator", "radar", "quantum drive", "powerplant")
# words that confirm a class really is a weapon (so a ship-code prefix is fine)
_WPN_WORDS = ("cannon", "repeater", "laser", "gun", "rifle", "pistol", "smg", "lmg",
              "shotgun", "sniper", "gatling", "massdriver", "driver", "beam",
              "neutron", "distortion", "scattergun", "missile", "torpedo", "rack",
              "mrck", "melee", "launcher", "ballistic", "energy")


def _shipwpn_pretty(cls):
    """Readable fallback for an unresolved ship weapon: expand manufacturer code
    and split CamelCase.  KLWE_LaserRepeater_S1_ATLS -> Klaus & Werner Laser Repeater."""
    c = re.sub(r"_S\d+.*$", "", cls or "", flags=re.I)   # drop size + trailing
    c = re.sub(r"_\d{3,}.*$", "", c)
    parts = [p for p in c.split("_") if p]
    if not parts:
        return (cls or "").replace("_", " ")
    man = _SHIPWPN_MAN.get(parts[0].upper(), "")
    rest = " ".join(re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", p) for p in parts[1:])
    return (man + " " + rest).strip() or c.replace("_", " ")


def ram_ship(weapon):
    """If a kill's 'weapon' is actually a ship (a ram/collision kill), return the
    ship's display name; otherwise None."""
    if not weapon:
        return None
    low = weapon.lower()
    if any(w in low for w in _WPN_WORDS):
        return None
    if SHIPS.ok:
        rec = SHIPS.match(weapon)
        if rec:
            return rec["name"]
    return None


#: Handles seen while scanning. The legacy kill lines sometimes name the PLAYER in the
#: weapon field (a self-inflicted death), which would otherwise show up as a weapon
#: called after you. This used to be a hardcoded "archelium" — correct on exactly one
#: machine, and silently wrong for every other player.
_KNOWN_HANDLES = set()


def legacy_wpn_name(cls):
    """Resolve a legacy kill weapon to a clean name, or None to drop it
    (self/environment, or a ship used as a ramming 'weapon')."""
    if not cls:
        return None
    low = cls.lower().strip()
    if low in ("unknown", "none", "") or low in _KNOWN_HANDLES:
        return None
    # a bare ship name (no weapon word) = a collision/ram kill, not a weapon
    if SHIPS.ok and not any(w in low for w in _WPN_WORDS):
        if SHIPS.match(cls):
            return None
    if sc_names.ITEMS:
        c = cls.lower()
        # candidate keys: full (FPS "_01" models), ship weapon keeping "_sN" size
        # but dropping the trailing spawn id, and a big-id strip.
        cands = [c,
                 re.sub(r"(_s\d+)_\d+.*$", r"\1", c),     # KLWE_LaserRepeater_S4_5286 -> ..._s4
                 re.sub(r"_\d{4,}.*$", "", c)]
        for k in cands:
            hit = sc_names.ITEMS.idx.get(k)
            if hit:
                return sc_names._skin_strip(hit)
        r = sc_names.ITEMS.resolve(cands[1])              # prefix (skins) fallback
        if r and not any(w in r.lower() for w in _NONWPN_WORDS):
            return r
    return _shipwpn_pretty(cls)


# CONFIRMED real in-game store brands (the shop code reliably names the brand).
# NB: do NOT guess brands from ambiguous internal codes — e.g. SCShop_lt_a_casaba_*
# is a generic weapons/gear kiosk, NOT the Casaba Outlet clothing chain, so "casaba"
# is intentionally absent. Unbranded shops are labelled by what you buy there instead.
_SHOP_BRANDS = (
    ("centermass", "Centermass"), ("omegapro", "Omega Pro"), ("omega_pro", "Omega Pro"),
    ("platinumbay", "Platinum Bay"), ("cubbyblast", "Cubby Blast"),
    ("dumper", "Dumper's Depot"), ("newdeal", "New Deal"), ("astroarmada", "Astro Armada"),
    ("tammany", "Tammany & Sons"), ("keltco", "Kel-To"), ("kelto", "Kel-To"),
    ("garrity", "Garrity Defense"), ("cousincrow", "Cousin Crow's"),
    ("conscientious", "Conscientious Objects"), ("skutters", "Skutters"), ("shubin", "Shubin"),
)
# shop TYPE from a shopName keyword (used when there's no confirmed brand)
_SHOP_TYPES = (
    ("weaponsmith", "Weapons"), ("weaponsarmor", "Weapons & Armor"), ("shipweapons", "Ship weapons"),
    ("fpsitems", "Weapons"), ("weapon", "Weapons"), ("armorstall", "Armor"), ("armor", "Armor"),
    ("pharmacy", "Pharmacy"), ("hospital", "Pharmacy"), ("clinic", "Pharmacy"),
    ("stall_med", "Medical"), ("medical", "Medical"), ("blackmarket", "Black market"),
    ("cargo", "Cargo office"), ("refinery", "Refinery"), ("mining", "Mining"),
    ("hotdog", "Food & drink"), ("foodstall", "Food & drink"), ("food", "Food & drink"), ("bar", "Bar"),
    ("gadget", "Gadgets"), ("clothing", "Clothing"), ("admin", "Admin office"),
    ("trdpst", "Trading post"), ("tradepost", "Trading post"),
)
# location tokens to append when present
_SHOP_LOC = {
    "newbabbage": "New Babbage", "newbab": "New Babbage", "lorville": "Lorville",
    "area18": "Area18", "orison": "Orison", "grimhex": "GrimHex", "pyro": "Pyro",
    "nyx": "Nyx", "levski": "Levski", "reststop": "Rest Stop", "truckstop": "Truck Stop",
}
# item class -> shopping category (to label unbranded shops by what's bought there)
_ITEM_CAT = (
    ("fuelpod", "Fuel"), ("magazine", "Weapons"), ("_mag", "Weapons"), ("_ammo", "Weapons"),
    ("rifle", "Weapons"), ("pistol", "Weapons"), ("shotgun", "Weapons"), ("sniper", "Weapons"),
    ("_smg", "Weapons"), ("smg_", "Weapons"), ("_lmg", "Weapons"), ("lmg_", "Weapons"),
    ("gren", "Weapons"), ("launcher", "Weapons"), ("knife", "Weapons"),
    ("optics", "Weapon attachments"), ("scope", "Weapon attachments"), ("suppressor", "Weapon attachments"),
    ("cannon", "Ship weapons"), ("repeater", "Ship weapons"), ("scattergun", "Ship weapons"),
    ("helmet", "Armor & clothing"), ("armor", "Armor & clothing"), ("undersuit", "Armor & clothing"),
    ("_legs", "Armor & clothing"), ("_arms", "Armor & clothing"), ("_core", "Armor & clothing"),
    ("_torso", "Armor & clothing"), ("backpack", "Armor & clothing"), ("clothing", "Armor & clothing"),
    ("medical", "Medical"), ("healing", "Medical"), ("medpen", "Medical"), ("hemozal", "Medical"),
    ("canister", "Medical"), ("paramed", "Medical"),
    ("food", "Food & drink"), ("drink", "Food & drink"), ("bottle", "Food & drink"), ("ration", "Food & drink"),
    ("multitool", "Tools"), ("tractor", "Tools"), ("mining", "Tools"), ("salvage", "Tools"),
    ("scanner", "Tools"), ("gadget", "Tools"), ("hackingchip", "Tools"),
    ("box", "Cargo"), ("container", "Cargo"), ("carryable", "Cargo"),
    ("shield", "Ship components"), ("cooler", "Ship components"), ("quantum", "Ship components"),
    ("powerplant", "Ship components"), ("thruster", "Ship components"),
    ("missile", "Ship ordnance"), ("torpedo", "Ship ordnance"),
)


def _item_category(name):
    n = (name or "").lower()
    for k, v in _ITEM_CAT:
        if k in n:
            return v
    return "Other"


def _purchase_category(cls):
    """Consolidated 'what did you buy' bucket for a purchased item class.
    FPS vs ship weapons is decided by weapon words + size tokens (S0–S12)."""
    n = (cls or "").lower()
    if "fuelpod" in n:
        return "Fuel"
    # FPS weapons, attachments & ammo — checked before ship-size so an FPS optic
    # tagged _s1 isn't mistaken for a ship weapon
    if any(w in n for w in ("rifle", "pistol", "shotgun", "sniper", "_smg", "smg_", "_lmg",
            "lmg_", "gren", "knife", "melee", "rocket", "launcher", "_mag", "magazine", "_ammo",
            "optics", "scope", "suppressor", "barrel", "_grip", "_stock", "holo", "reflex")):
        return "FPS weapons & armor"
    if any(w in n for w in ("helmet", "armor", "undersuit", "_legs", "_arms", "_core",
            "_torso", "backpack", "clothing", "boots", "shoes", "_hat", "jacket", "gloves",
            "flightsuit", "mask", "pants", "shirt", "vest", "coat", "dress", "skirt", "_top_")):
        return "FPS weapons & armor"
    # ship weapons & components — size-tagged (S0–S12) or ship-part / ship-gun words
    if re.search(r"_s\d{1,2}(?=_|$)", n) or any(w in n for w in ("cannon", "repeater",
            "scattergun", "gatling", "massdriver", "laserrepeater", "ballistic_gun", "neutron",
            "distortion", "_qd_", "shield", "cooler", "powerplant", "thruster", "quantumdrive",
            "missile", "misl_", "torpedo", "bomb_", "emp_", "turret")):
        return "Ship weapons & components"
    if n.startswith("crlf_") or any(w in n for w in ("medical", "healing", "medpen", "medgun",
            "hemozal", "canister", "paramed", "oxypen", "oxygen", "radiation", "revival",
            "adren", "detox", "antirad", "cure", "_vial")):
        return "Medical"
    if any(w in n for w in ("food", "drink", "bottle", "ration", "bowl", "berries", "pizza",
            "coffee", "juice", "snack")):
        return "Food & drink"
    if any(w in n for w in ("multitool", "tractor", "mining", "salvage", "scanner", "binocular",
            "hackingchip", "beacon", "flashlight", "cutter", "tool")):
        return "Tools & gadgets"
    if any(w in n for w in ("playerdeco", "trophy", "_deco_", "furniture", "couch", "armchair",
            "beanbag", "_table_")):
        return "Decor & furniture"
    if any(w in n for w in ("box", "container", "carryable", "_scu", "pallet", "cargo")):
        return "Cargo"
    if SHIPS.ok and SHIPS.match(cls):
        return "Ships"
    return "Other"


# --- blueprints ------------------------------------------------------------------
# There is no ownership list anywhere in the client log — the crafting library is
# fetched from CIG's servers over gRPC and never written down — so what CSR can show
# is every blueprint the game ANNOUNCED while a log existed on this PC. Names are the
# HUD's display strings, matched back to item ids through the wiki item index; about
# nine in ten resolve, and the id then decides the category (an id is immune to a
# weapon maker called "…Arms"). The rest are judged from the name.
_BP_COMP_A = re.compile(r'^(MIL|IND|CIV|STL|STH|CMP)-(\d)([A-D])\s+"(.+)"\s*$', re.I)   # MIL-2A "JS-400"
_BP_COMP_B = re.compile(r'^(Mil|Ind|Civ|Stl|Sth|Cmp)/(\d)/([A-D])\s+(.+?)\s*$', re.I)    # Mil/2/A FR-76, Sth/2/A Umbra
_BP_CLASS = {"mil": "Military", "ind": "Industrial", "civ": "Civilian",
             "stl": "Stealth", "sth": "Stealth", "cmp": "Competition"}
_BP_COMP_KIND = (("cool_", "Cooler"), ("shld_", "Shield generator"), ("powr_", "Power plant"),
                 ("radr_", "Radar"), ("qdrv_", "Quantum drive"), ("fuel_", "Fuel nozzle"),
                 ("qtank", "Quantum fuel tank"), ("fueltank", "Fuel tank"))
_BP_SHIPGUN_KIND = (("laserrepeater", "Laser repeater"), ("lasercannon", "Laser cannon"),
                    ("ballisticcannon", "Ballistic cannon"), ("ballisticgatling", "Ballistic gatling"),
                    ("neutronrepeater", "Neutron repeater"), ("neutroncannon", "Neutron cannon"),
                    ("tachyoncannon", "Tachyon cannon"), ("massdriver", "Mass driver"),
                    ("tractorbeam", "Tractor beam"), ("scattergun", "Scattergun"), ("distortion", "Distortion"),
                    ("repeater", "Repeater"), ("cannon", "Cannon"), ("gatling", "Gatling"))
_BP_SLOT = (("helmet", "Helmet"), ("backpack", "Backpack"), ("_core", "Core"),
            ("_torso", "Core"), ("_arms", "Arms"), ("_legs", "Legs"), ("jacket", "Jacket"))
_BP_GUN_WORDS = ("pistol", "rifle", "smg", "lmg", "hmg", "sniper", "shotgun", "crossbow", "launcher", "railgun")
_BP_NAME_WPN = re.compile(r"\b(pistol|rifle|smg|lmg|hmg|shotgun|crossbow|sniper|railgun|launcher)\b", re.I)
_BP_NAME_ARM = re.compile(r"\b(helmet|core|arms|legs|backpack|armor|armour)\b", re.I)
_BP_NAME_SUIT = re.compile(r"\b(flight suit|flight helmet|racing helmet|racing flight suit|undersuit)\b", re.I)
_BP_NAME_MAG = re.compile(r"\b(magazine|battery)\b", re.I)
_BP_NAME_MINE = re.compile(r"\b(mining laser|scraper|salvage)\b", re.I)
_bp_rev = None
_bp_cache = {}


def _bp_norm(s):
    return re.sub(r"\s+", " ", (s or "").replace("\xa0", " ")).strip().lower()


def _bp_reverse_index():
    """display name -> item classes (shortest first = the base item before its skins),
    built once from the item index. 12k entries; a dict flip, not a search."""
    global _bp_rev
    if _bp_rev is None:
        rev = defaultdict(list)
        for cls, nm in (ITEMS.idx or {}).items():
            if isinstance(nm, str) and nm:
                rev[_bp_norm(nm)].append(cls)
        for v in rev.values():
            v.sort(key=len)
        _bp_rev = rev
    return _bp_rev


_BP_SLOT_WORDS = ("helmet", "backpack", "core", "torso", "arms", "legs")


def _bp_slot_of(text):
    """The armour slot word a name or class id carries, or ''."""
    t = (text or "").lower()
    return next((w for w in _BP_SLOT_WORDS if w in t), "")


def _bp_resolve(name):
    """Item class for a blueprint's display name, or None.

    The crafting catalogue is consulted first — its names are the game's own and its
    classes are the blueprint outputs themselves. The wiki item index comes second, and
    with a guard: it carries a few mislabelled skins (qrt_specialist_heavy_ARMS_01_01_13
    is filed as "Antium HELMET Jet"), so a class whose slot word contradicts the name's
    is refused rather than trusted. Tries the name as written, then without a magazine's
    "(30 cap)" suffix, then a language-pack component's bare model name."""
    by_cls, by_name = _bp_catalog_index()
    rev = _bp_reverse_index()
    cands = [name, re.sub(r"\s*\(\d+\s*cap\)\s*$", "", name, flags=re.I)]
    for rx in (_BP_COMP_B, _BP_COMP_A):
        m = rx.match(name)
        if m:
            cands.append(m.group(4))
    want = _bp_slot_of(name)
    for c in cands:
        hit = by_name.get(_bp_norm(c))
        if hit and len(hit) == 1:
            return hit[0]["c"]
    for c in cands:
        hit = rev.get(_bp_norm(c))
        if hit:
            ok = [k for k in hit if not want or not _bp_slot_of(k) or _bp_slot_of(k) == want]
            if ok:
                return ok[0]
    return None


def _bp_classify(cls, name):
    """(category, kind) for a blueprint. The item class is the authoritative signal —
    immune to renaming and to a weapon maker called '…Arms' — and the name is only
    consulted when there is no class or the class has no tell. Used for owned rows and
    for the whole catalogue, so both sides of the Owned / Missing toggle agree."""
    cls = (cls or "").lower()
    cat, kind = "Other", ""
    comp = _BP_COMP_A.match(name) or _BP_COMP_B.match(name)
    if comp or any(k in cls for k, _ in _BP_COMP_KIND):
        cat = "Ship components"
        typ = next((v for k, v in _BP_COMP_KIND if k in cls), "")
        sz = re.search(r"_s(\d{1,2})(?=_|$)", cls)
        bits = [typ] + (["S" + str(int(sz.group(1)))] if sz else [])
        if comp:   # a language pack put class / grade in the name — worth keeping
            bits.append(f"{_BP_CLASS.get(comp.group(1).lower(), comp.group(1))} grade {comp.group(3).upper()}")
        kind = " · ".join(b for b in bits if b)
    elif cls:
        if "_mag" in cls or "magazine" in cls or "battery" in cls:
            cat = "Magazines & batteries"
        elif ("mining" in cls and "laser" in cls) or cls.startswith("salvage_") or "mining_pod" in cls or "mining_modules" in cls:
            cat = "Mining & salvage"
            kind = ("Mining laser" if "laser" in cls else "Ore pod" if "pod" in cls
                    else "Mining module" if "modules" in cls else "Salvage module")
        elif "flightsuit" in cls or "undersuit" in cls or "_suit_" in cls:
            cat = "Flight suits"
            kind = next((v for k, v in _BP_SLOT if k in cls), "Suit" if "helmet" not in cls else "")
        elif any(k in cls for k, _ in _BP_SLOT) or "_armor" in cls or "armor_" in cls:
            cat = "Armor"
            slot = next((v for k, v in _BP_SLOT if k in cls), "")
            weight = next((w.title() for w in ("light", "medium", "heavy") if "_" + w + "_" in cls), "")
            kind = " · ".join(x for x in (weight, slot) if x)
        elif re.search(r"_s\d{1,2}(?=_|$)", cls) or any(k in cls for k, _ in _BP_SHIPGUN_KIND):
            cat = "Ship weapons"
            kind = next((v for k, v in _BP_SHIPGUN_KIND if k in cls), "")
            sz = re.search(r"_s(\d{1,2})(?=_|$)", cls)
            if sz:
                kind = (kind + " · " if kind else "") + "S" + str(int(sz.group(1)))
        elif any(g in cls for g in _BP_GUN_WORDS):
            cat = "FPS weapons"
            gtype, ammo = sc_names.gun_class_labels(cls, name)
            kind = " ".join(x for x in (ammo, gtype) if x)
        elif any(w in cls for w in ("optics", "scope", "suppressor", "barrel", "_grip", "_stock", "reflex", "holo", "underbarrel")):
            cat = "Weapon attachments"
        elif any(w in cls for w in ("medical", "medpen", "medgun", "hemozal", "paramed", "oxypen")):
            cat = "Medical"
        elif any(w in cls for w in ("food", "drink", "bottle", "ration", "snack")):
            cat = "Food & drink"
        elif any(w in cls for w in ("shirt", "pants", "jacket", "boots", "shoes", "gloves", "_hat", "hat_", "coat", "dress", "skirt", "vest", "hood", "beanie", "scarf", "glasses", "mask")):
            cat = "Clothing"
        elif any(w in cls for w in ("multitool", "tractor", "scanner", "cutter", "gadget", "beacon", "flashlight")):
            cat = "Tools & gadgets"
        elif cls.startswith("carryable") or "_deco" in cls or "flair" in cls or "plushie" in cls or "poster" in cls:
            cat = "Flair & decor"
    if cat == "Other":                       # no class, or a class with no tell — judge the name
        if _BP_NAME_MAG.search(name):
            cat = "Magazines & batteries"
        elif _BP_NAME_MINE.search(name):
            cat = "Mining & salvage"
        elif _BP_NAME_SUIT.search(name):
            cat = "Flight suits"
        elif _BP_NAME_WPN.search(name):
            cat = "FPS weapons"
        elif _BP_NAME_ARM.search(name):
            cat = "Armor"
    if not kind:                             # nothing to read a kind from — take it off the name
        mk = re.search(r"\b(Battery|Magazine|Backpack|Helmet|Core|Arms|Legs|Flight Suit|Undersuit|Jacket)\b", name, re.I)
        if mk:
            kind = mk.group(1).title()
    return cat, kind


_bp_cat_idx = None


def _bp_catalog_index():
    """(by class, by normalised name) over the crafting catalogue, built once."""
    global _bp_cat_idx
    if _bp_cat_idx is None:
        by_cls, by_name = {}, defaultdict(list)
        for r in (BPS.rows if BPS.ok else []):
            by_cls[r["c"]] = r
            by_name[_bp_norm(r["n"])].append(r)
        _bp_cat_idx = (by_cls, by_name)
    return _bp_cat_idx


def _bp_tokens(s):
    return set(re.findall(r"[a-z0-9]+", _bp_norm(s)))


def _bp_match(name, cls):
    """The catalogue entry an owned blueprint corresponds to, or None.

    Class first — exact and immune to renaming. Then the name as the catalogue spells
    it (the item index sometimes hands back a sibling variant's class, e.g. helmet_03
    for a blueprint whose output is helmet_01). Then the one catalogue entry whose name
    contains every word of the logged one, which is how a language pack's 'BlackFire
    Racing Helmet' finds 'Neutrino Racing Helmet BlackFire'. A name that fits several
    entries is left unmatched rather than guessed."""
    by_cls, by_name = _bp_catalog_index()
    if not by_cls:
        return None
    if cls and cls.lower() in by_cls:
        rec = by_cls[cls.lower()]
        # a class came from the item index, which is occasionally mislabelled — only
        # believe it if the catalogue's name and the logged name have a word in common
        if _bp_tokens(name) & _bp_tokens(rec["n"]):
            return rec
    for c in (name, re.sub(r"\s*\(\d+\s*cap\)\s*$", "", name, flags=re.I)):
        hit = by_name.get(_bp_norm(c))
        if hit and len(hit) == 1:
            return hit[0]
    t = _bp_tokens(name)
    if len(t) >= 2:
        cands = [r for r in BPS.rows if t <= _bp_tokens(r["n"])]
        if len(cands) == 1:
            return cands[0]
    return None


def blueprint_info(name):
    """(display name, category, kind, catalogue key, class, alias) for a blueprint as the
    HUD announced it. The display name is the catalogue's — the game's own English,
    unaffected by whatever language pack the player runs — falling back to the item
    index, then to the logged text. `alias` is the logged text when it differs, so a
    search for what the player actually saw still finds the row. Cached per name:
    finalize() runs once per patch view and the same names come round every time."""
    if name in _bp_cache:
        return _bp_cache[name]
    cls = (_bp_resolve(name) or "").lower()
    rec = _bp_match(name, cls)
    if rec:
        cls = rec["c"]
    display = (rec["n"] if rec else None) or ((ITEMS.idx or {}).get(cls) if cls else None) or name
    display = display.replace("\xa0", " ").strip()
    cat, kind = _bp_classify(cls, name)
    alias = name if _bp_norm(name) != _bp_norm(display) else ""
    out = (display, cat, kind, (rec or {}).get("k") or "", cls, alias)
    _bp_cache[name] = out
    return out


# ship-weapon makers, for a family that has no name of its own (Behring's M3A..M8A
# share nothing but "Cannon"); unknown codes fall back to the code itself
_BP_SHIP_MAN = {"amrs": "Amon & Reese", "apar": "Apocalypse Arms", "asad": "ASAD", "banu": "Banu",
                "behr": "Behring", "espr": "Esperia", "gats": "Gallenson Tactical", "grin": "Greycat",
                "hrst": "Hurston Dynamics", "jokr": "Joker Engineering", "kbar": "Knightbridge Arms",
                "klwe": "Klaus & Werner", "krig": "Kruger Intergalactic", "kron": "Kroneg",
                "mxox": "MaxOx"}
_BP_ARM_SLOTS = ("helmet", "core", "arms", "legs", "backpack")
_BP_SETSLOT_RE = re.compile(r"\b(Racing Flight Suit|Racing Helmet|Flight Helmet|Flight Suit|Undersuit|Helmet|Core|Arms|Legs|Backpack|Armor|Suit)\b", re.I)
_BP_FAM_DROP = re.compile(r"^(?:[IVX]+|\d+|Mark|Mk\.?|\(S\d+\)|S\d+)$", re.I)
_BP_FAM_GENERIC = frozenset(("cannon", "repeater", "gatling", "scattergun", "tractor", "beam", "mass",
                             "driver", "ballistic", "laser", "series", "distortion", "neutron", "tachyon"))


def _bp_set_name(name):
    return re.sub(r"\s{2,}", " ", _BP_SETSLOT_RE.sub("", name)).strip()


def _bp_sets(rows):
    """Armour sets, read off the class ids: `cds_legacy_armor_heavy_arms_01_01_17` is
    slot *arms* of set `cds_legacy_armor_heavy_01_01_17` — the pieces of one set share
    the variant number, so grouping on it holds even where the names don't (the ADP
    set's helmet is the "Balor HCH"). Flight suits pair helmet and suit by name instead;
    their variant numbers don't line up. Returns [name, category, weight, pieces] with
    pieces [[slot index, key, piece name]]; single-piece groups are not sets and are
    left out."""
    groups = {}
    for key, name, cls, cat, kind, _d, _m, *_ in rows:
        low = (cls or "").lower()
        if cat == "Armor":
            toks = low.split("_")
            slot = next((s for s in _BP_ARM_SLOTS if s in toks), None)
            if not slot:
                continue
            g = groups.setdefault(("Armor", "_".join(t for t in toks if t != slot)), [])
            g.append((_BP_ARM_SLOTS.index(slot), key, name, kind))
        elif cat == "Flight suits":
            si = 0 if ("helmet" in low or "helmet" in name.lower()) else 1
            groups.setdefault(("Flight suits", _bp_set_name(name).lower()), []).append((si, key, name, kind))
    out = []
    for (cat, _base), pcs in groups.items():
        if len(pcs) < 2:
            continue
        pcs.sort()
        # what the non-helmet pieces call themselves, slot word dropped; helmets don't vote
        names = [_bp_set_name(n) for si, _k, n, _ in pcs if si != 0] or [_bp_set_name(pcs[0][2])]
        cnt = Counter(names)
        name = max(cnt, key=lambda x: (cnt[x], len(x)))
        weight = next((k.split(" \u00b7 ")[0] for _s, _k, _n, k in pcs
                       if k.split(" \u00b7 ")[0] in ("Light", "Medium", "Heavy")), "")
        out.append([name, cat, weight, [[si, k, n] for si, k, n, _ in pcs]])
    out.sort(key=lambda s: (s[1], s[0].lower()))
    return out


def _bp_fam_name(names, maker, kind):
    """A name for a size family: the words every member shares once the size tells
    (III, -1, Mark 2, (S1), HV-S1) are dropped. If nothing distinctive survives, the
    maker fronts it: M3A..M8A become "Behring Cannon"."""
    if len(names) == 1:
        return names[0]
    per = []
    for n in names:
        toks = []
        for t in n.split():
            t = re.sub(r"-(?:\d+|S\d+|[IVX]+)$", "", t)
            t = re.sub(r"^\d+-", "", t)
            if t and not _BP_FAM_DROP.match(t) and t.lower() != "series":
                toks.append(t)
        per.append(toks)
    common = [t for t in per[0] if all(t in p for p in per[1:])]
    own = [t for t in common if t.strip('"\u201c\u201d').lower() not in _BP_FAM_GENERIC]
    # a bare model code ("FL", "GT", "NN") isn't a name either — front it with the maker
    if not own or max(len(t) for t in own) < 4:
        common = [maker] + (common or [kind or "weapon"])
    return " ".join(common)


def _bp_families(rows):
    """Ship weapons grouped by class with the size token removed: `klwe_laserrepeater_s1`
    .. `_s6` is one family, the Hazard-Zone `_s1_mr01` variants another. Returns
    [name, kind, sizes] with sizes [[size, key, item name]]; one-size families included
    (the page counts them separately)."""
    fam = {}
    for key, name, cls, cat, kind, _d, _m, *_ in rows:
        if cat != "Ship weapons":
            continue
        m = re.search(r"_s(\d{1,2})(?=_|$)", cls or "")
        if not m:
            continue
        base = cls[:m.start()] + cls[m.end():]
        fam.setdefault(base, []).append((int(m.group(1)), key, name, kind))
    out = []
    for base, members in fam.items():
        members.sort()
        code = base.split("_")[0]
        maker = _BP_SHIP_MAN.get(code, code.upper())
        typ = (members[0][3] or "").split(" \u00b7 ")[0]
        out.append([_bp_fam_name([n for _s, _k, n, _ in members], maker, typ), typ,
                    [[s, k, n] for s, k, n, _ in members]])
    out.sort(key=lambda f: f[0].lower())
    return out


_mis_by_dbg = None


def _mis_index():
    """debug name (lower) -> row index, built once."""
    global _mis_by_dbg
    if _mis_by_dbg is None:
        _mis_by_dbg = {}
        for i, r in enumerate(MIS.rows if MIS.ok else []):
            _mis_by_dbg.setdefault(r[0].lower(), i)
    return _mis_by_dbg


_CLS_TAIL = re.compile(r"(_(stanton|pyro|nyx)\d|_\d+|_rank\d|_(veryeasy|easy|medium|hard|veryhard|super|local|choice))+$")


def _mis_match(cls):
    """Row index of the mission a logged contract class belongs to, or None. Exact
    first; then with the trailing variant tokens dropped; then the longest API name
    the class starts with. Missions CIG has retired are not in the API and stay None."""
    idx = _mis_index()
    low = cls.lower()
    if low in idx:
        return idx[low]
    base = _CLS_TAIL.sub("", low)
    if base in idx:
        return idx[base]
    cands = [k for k in idx if len(k) >= 12 and low.startswith(k)]
    if cands:
        return idx[max(cands, key=len)]
    cands = [k for k in idx if len(low) >= 12 and k.startswith(low)]
    if cands:
        return idx[min(cands, key=len)]
    return None


_fam_cache = {}


def _mis_family(cls):
    """A generated contract (Red Wind writes a route+commodity into every class name,
    the API lists a few dozen of them) matched to its FAMILY: the API rows sharing the
    longest token prefix of three or more tokens, when they all agree on faction and
    reputation. Returns a row index to take faction and rep from, or None. Never used
    to say "you completed this mission" — only to feed the reputation floor."""
    low = cls.lower()
    if low in _fam_cache:
        return _fam_cache[low]
    toks = low.split("_")
    idx = _mis_index()
    out = None
    for n in range(len(toks) - 1, 2, -1):
        pre = "_".join(toks[:n]) + "_"
        cands = [i for k, i in idx.items() if k.startswith(pre)]
        if cands:
            sig = {(MIS.rows[i][2], MIS.rows[i][6]) for i in cands}
            if len(sig) == 1 and MIS.rows[cands[0]][2]:
                out = cands[0]
            break
    _fam_cache[low] = out
    return out


def _rep_payload(contracts_cls, before=None):
    """{"rep_floor": [[faction, rep, completions, rank now, next rank, rep to next]],
        "contracts_matched": {mission row index: completions}}
    The floor is the reputation the matched completions alone would have earned —
    missions CIG has retired and event bonuses are invisible, so it is a
    minimum, never the standing itself. before: completions from before 5.0, see sc_rep."""
    if not MIS.ok or not (contracts_cls or before):
        return {"rep_floor": [], "contracts_matched": {}}
    rep, done, matched = Counter(), Counter(), Counter()
    for box, got in zip((rep, done), sc_rep.carried(before, MIS.factions)):
        box.update(got)
    for cls, n in contracts_cls.items():
        i = _mis_match(cls)
        if i is not None:
            matched[i] += n
        else:
            i = _mis_family(cls)
            if i is None:
                continue
        row = MIS.rows[i]
        gains = row[7] or ([[row[2], row[6]]] if row[2] and row[6] else [])
        if row[2]:                     # event missions have no faction and give no rep
            done[row[2]] += n
        low = {}                       # a contract can list a faction once per level, it pays one of them
        for fac, amt in gains:
            if fac:
                low[fac] = min(amt, low.get(fac, amt))
        for fac, amt in low.items():
            rep[fac] += amt * n
    out = []
    for fac in sorted(set(rep) | set(done), key=lambda f: -rep[f]):
        lad = (MIS.factions.get(fac) or {}).get("l") or []
        now, nxt = "", None
        for name, thr in lad:
            if rep[fac] >= thr:
                now = name
            elif nxt is None:
                nxt = [name, thr - rep[fac]]
        out.append([fac, rep[fac], done[fac], now, (nxt or ["", 0])[0], (nxt or ["", 0])[1]])
    return {"rep_floor": out, "contracts_matched": {str(i): n for i, n in matched.items()}}


def _missions_payload():
    """The mission index for the page: rows as cached (debug, title, faction, rank,
    standing, threshold, rep, gains, has blueprints, systems, url), standings that are
    CIG placeholders blanked, plus every faction's ladder."""
    if not MIS.ok:
        return None
    rows = []
    for r in MIS.rows:
        r = list(r)
        if "PLACEHOLDER" in (r[4] or ""):
            r[4], r[5] = "", 0
        rows.append(r)
    return {"version": MIS.version, "n": len(rows), "rows": rows, "factions": MIS.factions}


def _bp_catalog_payload():
    """The whole crafting catalogue for the page, classified the same way owned rows
    are: [key, name, class, category, kind, default?, unlocking missions] — plus the
    armour sets and ship-weapon size families the collection board is drawn from."""
    if not BPS.ok:
        return None
    rows = []
    idx = _mis_index()
    for r in BPS.rows:
        cat, kind = _bp_classify(r["c"], r["n"])
        # unlocking missions as [mission row index, chance]; a mission the index
        # doesn't know (retired, or the two caches out of step) keeps its title
        un = []
        for dbg, chance, title in (r.get("u") or []):
            i = idx.get((dbg or "").lower())
            un.append([i if i is not None else title, chance])
        rows.append([r["k"], r["n"], r["c"], cat, kind, 1 if r["d"] else 0, r["m"], un])
    # per blueprint, from the item catalogue: [class, grade, maker] and where its picture lives
    meta, img = {}, {}
    if ITEMS.ok:
        for r in rows:
            c = (r[2] or "").lower()
            if ITEMS.meta.get(c):
                meta[r[0]] = ITEMS.meta[c]
            elif ITEMS.maker(c):                 # 5.0 items the wiki lacks: the game names the maker
                meta[r[0]] = ["", "", ITEMS.maker(c)]
            d = art_src(ITEMS.imgs.get(c)) or XP.art(c)
            if d:
                img[r[0]] = d
    return {"version": BPS.version, "n": len(rows), "rows": rows,
            "sets": _bp_sets(rows), "fams": _bp_families(rows), "meta": meta, "img": img}


def _pretty_shop(name, cats=None):
    low = (name or "").lower()
    brand = next((v for k, v in _SHOP_BRANDS if k in low), None)
    loc = next((v for k, v in _SHOP_LOC.items() if k in low), None)
    if brand:
        return f"{brand} · {loc}" if loc and loc not in brand else brand
    # no confirmed brand: shop TYPE from the name, else from what was bought there
    typ = next((v for k, v in _SHOP_TYPES if k in low), None)
    if not typ and cats:
        typ = cats.most_common(1)[0][0]
    if typ:
        return f"{typ} · {loc}" if loc and loc not in typ else typ
    n = re.sub(r"^sc?shop_", "", low)
    n = re.sub(r"[-_](small|base|a|b|c|\d+)$", "", n)
    n = re.sub(r"[-_](small|base|\d+)", " ", n)
    return " ".join(w.capitalize() for w in re.split(r"[_\s]+", n) if w).strip() or (name or "")


# generic ship-part words the item index returns when a ship class prefix-matches
# a sub-component (aegs_redeemer -> ..._bed -> "Bed"); reject these so a ship
# purchase never shows up as a piece of its own furniture.
_PART_WORDS = frozenset((
    "bed", "seat", "access", "station", "console", "manned turret", "turret",
    "mining arm", "ladder", "door", "hatch", "screen", "panel", "chair", "couch",
    "elevator", "lift", "storage", "cargo grid", "component", "interior"))


def purchase_display(cls):
    """Resolve a purchased item's class id to a readable name.

    Items (weapons, armour, consumables, mags, containers) come from the SC-Wiki
    item index; ships bought for aUEC (yes, ships are shop-buyable) come from the
    RSI matrix.  Ships are tried BEFORE the item index's fuzzy prefix fallback,
    which otherwise latches a ship class onto one of its sub-parts."""
    if not cls:
        return cls
    low = cls.lower()
    # 1. exact / lightly-cleaned item-index keys (precise, skin-stripped)
    for k in (low,
              re.sub(r"(_\d{2})(_\d{2})+$", r"\1", low),   # drop skin variant tail
              sc_names.strip_variant(low),
              re.sub(r"(_\d{2,})+$", "", low)):
        hit = sc_names.ITEMS.idx.get(k) if sc_names.ITEMS else None
        if hit:
            return sc_names._skin_strip(hit)
    # 1b. a magazine the index doesn't list (a gun newer than the index, like the
    #     Arlington): named after its gun. Before the prefix fallback, which would
    #     return the gun's own name for its magazine.
    if low.endswith("_mag"):
        return f"{sc_names.weapon_display(low[:-4])[0]} Magazine"
    # 2. ships (buyable for aUEC) — before the noisy prefix fallback
    if SHIPS.ok:
        rec = SHIPS.match(cls)
        if rec:
            return rec["name"]
    # 3. item-index prefix fallback, but never a bare ship-part word
    if sc_names.ITEMS:
        r = sc_names.ITEMS.resolve(low)
        if r and r.strip().lower() not in _PART_WORDS:
            return r
    # 4. the curated arms table (guns the index doesn't list yet)
    model = sc_names.WEAPON_MODELS.get(sc_names.strip_variant(low))
    if model:
        return model
    # 5. prettify (drop trailing id/size segments)
    pretty = re.sub(r"\s+", " ", re.sub(r"(_\d{2,})+$", "", cls).replace("_", " ")).strip()
    return pretty.title() or cls


_SHIP_JUNK = ("default", "dummy", "placeholder", "template", "spawndummy",
              "test_", "_test", "prototype_",
              # ship sub-parts / modules that emit control tokens but aren't
              # flyable ships (e.g. DRAK_Command_Module), and NPC/AI variants
              "_module", "_ai_", "_npc")


def is_ship_junk(cls):
    """Placeholder / streaming / sub-part / NPC entities that show up on
    control-token lines but aren't real player-flyable ships (e.g. 'Default',
    'DRAK_Command_Module', a Vanduul '..._AI_VAN')."""
    c = (cls or "").lower()
    return any(j in c for j in _SHIP_JUNK)


def is_env(name):
    return (name or "").strip().lower() in ("", "unknown", "n/a")


def is_npc(name):
    """Distinguish game entities/NPCs from real player handles. Real RSI handles
    are simple tokens (at most one underscore); entities use multi-underscore
    descriptive names, type words, or numeric id segments."""
    n = (name or "").lower()
    if any(m in n for m in _NPC_MARK):
        return True
    if _NPCID_RE.search(name or ""):          # long spawn id suffix
        return True
    if (name or "").count("_") >= 2:          # e.g. Shipjacker_HUB_Medium_01_001
        return True
    if re.search(r"_\d{2,}$", name or ""):    # trailing numeric id segment
        return True
    return False


# ship vs FPS combat, decided by damage type first, then weapon
_FPS_DMG = ("bullet", "takedown", "melee", "bleedout", "knife")
_SHIP_DMG = ("vehicledestruction", "electricarc", "collision", "crash")
_FPS_WPN = ("rifle", "pistol", "smg", "lmg", "shotgun", "sniper", "knife",
            "melee", "gren", "grenade")
_SHIP_WPN = ("cannon", "repeater", "massdriver", "laser", "gatling", "distortion",
             "scattergun", "neutron", "ballistic_gun", "_s1", "_s2", "_s3", "_s4",
             "_s5", "_s6", "_s7", "_s8", "_s9", "_s10")


def combat_kind(weapon, dtype):
    """Return 'ship', 'fps', or None (environmental/self) for a legacy kill.
    The weapon identifies the tool most reliably; damage type is the fallback
    (e.g. an energy rifle deals 'ElectricArc' but is still an FPS weapon)."""
    w = (weapon or "").lower()
    if any(k in w for k in _FPS_WPN):
        return "fps"
    if any(k in w for k in _SHIP_WPN):
        return "ship"
    d = (dtype or "").lower()
    if d in _FPS_DMG:
        return "fps"
    if d in _SHIP_DMG:
        return "ship"
    return None
# Systems are read ONLY from location strings (OOC_/jumppoint_ zone names), never
# from arbitrary text — otherwise player names like "odinvinci"/"Devon_Nyx" leak in.
# Star Citizen currently has three: Stanton, Pyro, Nyx.
STARSYS = ("stanton", "pyro", "nyx")

# Classify held items. Guns vs tools/utility vs noise we drop entirely.
def _ts_prefix(line):
    # line like: <2026-06-29T15:07:59.037Z> ...
    if line[:1] == "<":
        return line[1:20]        # '2026-06-29T15:07:59'
    return None


def parse_dt(prefix):
    try:
        return datetime.strptime(prefix, "%Y-%m-%dT%H:%M:%S")
    except (ValueError, TypeError):
        return None


_MONTHS = {m: i for i, m in enumerate(
    "jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}
#: "Game Build(12248363) 19 Jul 26 (22 04 12).log" — the rotated name, in LOCAL time
LOGNAME_DT_RE = re.compile(
    r"(\d{1,2}) ([A-Za-z]{3}) (\d{2}) \((\d{2}) (\d{2}) (\d{2})\)\.log$", re.I)


def _utc_offset_secs(path, first_dt, mtime):
    """Seconds to add to a log's UTC timestamps to get the player's wall clock.

    Star Citizen stamps every line in UTC but names its rotated logs in local time,
    so the pair gives the offset that applied on the machine that WROTE the log —
    which is the right answer for a folder imported from a friend in another zone.
    The live `Game.log` carries no date in its name, so it falls back to this
    machine's own offset at the time the file was last written (DST included)."""
    m = LOGNAME_DT_RE.search(os.path.basename(path))
    if m and first_dt:
        try:
            local = datetime(2000 + int(m.group(3)), _MONTHS[m.group(2).lower()],
                             int(m.group(1)), int(m.group(4)), int(m.group(5)),
                             int(m.group(6)))
        except (ValueError, KeyError):
            local = None
        if local:
            # every real timezone is a whole number of quarter-hours from UTC, so
            # snapping there absorbs the second or two between the game creating the
            # file and writing its first line
            q = round((local - first_dt).total_seconds() / 900.0) * 900
            if abs(q) <= 14 * 3600:
                return q
    if mtime:
        return round((datetime.fromtimestamp(mtime)
                      - datetime.fromtimestamp(mtime, timezone.utc).replace(tzinfo=None)
                      ).total_seconds())
    return 0


def detect_patch(fh):
    """(patch, build) for a session.

    `patch` is what a player calls the version. The build's own branch tag wins when
    it carries one (a 1.0-branded client still running the 4.8 branch is a 4.8
    session); a named feature branch becomes its own patch; FileVersion is the last
    resort. `build` is the client's full version string — the only version a
    Tech-Preview feature branch has, so it's kept to show alongside its name."""
    fh.seek(0)
    fver = branch = build = None
    for i, line in enumerate(fh):
        if build is None:
            mb2 = FULLVER_RE.search(line)
            if mb2:
                build = mb2.group(1)
        m = ENV_RE.search(line)
        if m:
            return f"{m.group(1)}.{m.group(2)}", build
        m2 = BRANCH_RE.search(line)
        if m2:
            return f"{int(m2.group(1))}.{int(m2.group(2))}", build
        if branch is None and "Branch:" in line:
            mb = NAMED_BRANCH_RE.search(line.rstrip())
            if mb:
                branch = mb.group(1).lower()
        if fver is None:
            m3 = FILEVER_RE.search(line)
            if m3:
                fver = f"{int(m3.group(1))}.{int(m3.group(2))}"
        if i > 120:
            break
    return (branch or fver), build


def _part_label(k):
    """leftArm -> Left arm, as the HUD would say it."""
    return re.sub(r"(?<=[a-z])([A-Z])", lambda m: " " + m.group(1).lower(), k).capitalize()


def _sum_parts(injuries):
    """[[part, notices]] from the Severity|Part|Tier counter, worst-hit first."""
    c = Counter()
    for k, n in injuries.items():
        c[k.split("|")[1]] += n
    return c.most_common()


def _lz_visits(stamps):
    """Distinct landing-zone visits from armistice-zone entries. The notification fires
    on every re-entry — walking in and out of a hangar gave twelve in one stay — so
    entries closer together than LZ_VISIT_GAP are one visit."""
    n, last = 0, None
    for t in sorted(stamps):
        if last is None or (t - last).total_seconds() > LZ_VISIT_GAP:
            n += 1
        last = t
    return n


# ---- places visited: RequestLocationInventory codes -> display names ----
# The game asks for your stored items when you land or dock somewhere, and again whenever
# an inventory or shop screen opens there. Flying past a place doesn't log it.
PLACE_RE = re.compile(r"<RequestLocationInventory> Player\[([^\]]+)\] requested inventory for Location\[([^\]]+)\]")
# Home inventory check. Capacity is in micro-SCU (5,000,000,000 = 5,000 SCU).
INV_READ_RE = re.compile(r"(?:Source|Target)\[(\d+):Location:(\d+)\] Capacity\[(\d+)\] UsedCapacity\[(\d+)")
INV_SORT_RE = re.compile(r"Queued Request\[(\d+)\] Type\[Sort\].*?Source Inventory\[(\d+):Location:(\d+)\]")
INV_DONE_RE = re.compile(r"Request\[(\d+)\] for '[^']*' \[\d+\] Type\[Sort\] Result\[(\w+)\]")
INV_BUDGET_RE = re.compile(r'size (\d+) is greater than .*?entityName="([^"]*)"')
REWARDS_RE = re.compile(r"You.ve Earned: (\d+) Reward")
INV_CAP_BYTES = 1000000            # a remote method over this is not replicated at all
_PLACE_BODY = {  # the planet or moon number in a location code
    "Stanton1": "Hurston", "Stanton1a": "Arial", "Stanton1b": "Aberdeen", "Stanton1c": "Magda",
    "Stanton1d": "Ita", "Stanton2": "Crusader", "Stanton2a": "Cellin", "Stanton2b": "Daymar",
    "Stanton2c": "Yela", "Stanton3": "ArcCorp", "Stanton3a": "Lyria", "Stanton3b": "Wala",
    "Stanton4": "microTech", "Stanton4a": "Calliope", "Stanton4b": "Clio", "Stanton4c": "Euterpe",
}
_PLACE_PLANET = {"HUR": "Hurston", "CRU": "Crusader", "ARC": "ArcCorp", "MIC": "microTech"}
_ROMAN = ("", "I", "II", "III", "IV", "V", "VI")


def _place_table():
    # names checked against starcitizen.tools; the game's own RestStop_* object names agree
    t = {}
    for code, name in (("RR_HUR_LEO", "Everus Harbor"), ("RR_CRU_LEO", "Seraphim Station"),
                       ("RR_ARC_LEO", "Baijini Point"), ("RR_MIC_LEO", "Port Tressler")):
        t[code] = (name, "Stanton", "Station")
    for code, name in (
            ("HUR_L1", "HUR-L1 Green Glade Station"), ("HUR_L2", "HUR-L2 Faithful Dream Station"),
            ("HUR_L3", "HUR-L3 Thundering Express Station"), ("HUR_L4", "HUR-L4 Melodic Fields Station"),
            ("HUR_L5", "HUR-L5 High Course Station"), ("CRU_L1", "CRU-L1 Ambitious Dream Station"),
            ("CRU_L4", "CRU-L4 Shallow Fields Station"), ("CRU_L5", "CRU-L5 Beautiful Glen Station"),
            ("ARC_L1", "ARC-L1 Wide Forest Station"), ("ARC_L2", "ARC-L2 Lively Pathway Station"),
            ("ARC_L3", "ARC-L3 Modern Express Station"), ("ARC_L4", "ARC-L4 Faint Glen Station"),
            ("ARC_L5", "ARC-L5 Yellow Core Station"), ("MIC_L1", "MIC-L1 Shallow Frontier Station"),
            ("MIC_L2", "MIC-L2 Long Forest Station"), ("MIC_L3", "MIC-L3 Endless Odyssey Station"),
            ("MIC_L4", "MIC-L4 Red Crossroads Station"), ("MIC_L5", "MIC-L5 Modern Icarus Station")):
        t["RR_" + code] = (name, "Stanton", "Rest stop")
    for code, name, kind in (
            ("P2_L4", "Checkmate Station", "Rest stop"), ("P3_LEO", "Orbituary", "Station"),
            ("P3_L1", "Starlight Service Station", "Rest stop"), ("P3_L3", "Patch City", "Rest stop"),
            ("P5_L2", "Gaslight", "Rest stop"), ("P5_L4", "Rod's Fuel 'N Supplies", "Rest stop"),
            ("P5_L5", "Rat's Nest", "Rest stop"), ("P6_LEO", "Ruin Station", "Station"),
            ("P6_L3", "Endgame", "Rest stop"), ("P6_L4", "Dudley & Daughters", "Rest stop"),
            ("P6_L5", "Megumi Refueling", "Rest stop")):
        t["RR_" + code] = (name, "Pyro", kind)
    # RR_JP_<from><to>: the gateway on the <from> side, named for where it leads
    for code, name, system in (
            ("StantonPyro", "Pyro Gateway (Stanton)", "Stanton"),
            ("StantonTerra", "Terra Gateway (Stanton)", "Stanton"),
            ("StantonMagnus", "Magnus Gateway (Stanton)", "Stanton"),
            ("PyroStanton", "Stanton Gateway (Pyro)", "Pyro"),
            ("PyroNyx", "Nyx Gateway (Pyro)", "Pyro"),
            ("NyxPyro", "Pyro Gateway (Nyx)", "Nyx"),
            # Stanton - Nyx (4.4 on): CIG reused the Magnus gate in Stanton and the Castra
            # gate in Nyx. The game's route log names them Nyx Gateway and Stanton Gateway.
            ("NyxCastra", "Stanton Gateway (Nyx)", "Nyx")):
        t["RR_JP_" + code] = (name, system, "Jump point")
    t["Nyx_Kaboos"] = ("QV Logistics Station", "Nyx", "Station")          # Kaboos_Starmap_Name
    for n, greek in enumerate(("Alpha", "Delta", "Theta", "Lambda", "Omicron"), 1):
        t[f"AsteroidClusterBase_Nyx_Social_Keeger_{n:03d}"] = (
            f"People's Service Station {greek}", "Nyx", "Station")
    for part in "abc":
        t["AsteroidClusterBase_Pyro_Dungeon_Executive_001" + part] = ("PYAM-EXHANG-0-1", "Pyro", "Station")
    t["Stanton4b_RayariHydro_McGarth"] = ("Rayari McGrath Research Outpost", "Stanton", "Facility")
    t["Stanton4_EMShelter_Nuisquat"] = ("Nuiqsut Emergency Shelter", "Stanton", "Outpost")
    for code, name, system, kind in (
            ("Stanton1_Lorville", "Lorville", "Stanton", "City"),
            ("Stanton2_Orison", "Orison", "Stanton", "City"),
            ("Stanton3_Area18", "Area18", "Stanton", "City"),
            ("Stanton4_NewBabbage", "New Babbage", "Stanton", "City"),
            ("Nyx_Levski", "Levski", "Nyx", "City"),
            ("GrimHEX", "GrimHEX", "Stanton", "Station"),
            ("PrisonMine_Stanton1b", "Klescher Rehabilitation Facility", "Stanton", "Facility"),
            ("Stanton4_Dunboro", "Dunboro", "Stanton", "Outpost"),
            ("Stanton1_PickersField", "Picker's Field", "Stanton", "Outpost"),
            ("Stanton1_Rappel", "Rappel", "Stanton", "Outpost"),
            ("Stanton1_Zephyr", "Zephyr", "Stanton", "Outpost"),
            ("Stanton4_AstorsClearing", "Astor's Clearing", "Stanton", "Outpost"),
            ("Stanton2c_RayariHydro_DeakinsResearch", "Deakins Research Outpost", "Stanton", "Facility"),
            ("Stanton2a_RayariHydro_HickesResearch", "Hickes Research Outpost", "Stanton", "Facility"),
            ("Stanton4_RayariHydro_Deltana", "Rayari Deltana Research Outpost", "Stanton", "Facility"),
            ("Stanton4a_RayariHydro_Kaltag", "Rayari Kaltag Research Outpost", "Stanton", "Facility"),
            ("Stanton4a_RayariHydro_Anvik", "Rayari Anvik Research Outpost", "Stanton", "Facility"),
            ("Stanton4b_RayariHydro_Cantwell", "Rayari Cantwell Research Outpost", "Stanton", "Facility"),
            ("Stanton2a_TerraMillsHydro_HydroFarm", "Terra Mills HydroFarm", "Stanton", "Outpost"),
            ("Stanton2c_DrugLab_Jumptown", "Jumptown", "Stanton", "Outpost"),
            ("Stanton4a_DrugLab_RavensRoost", "Raven's Roost", "Stanton", "Outpost"),
            ("Stanton2b_Stash_NuenWasteManagement", "Nuen Waste Management", "Stanton", "Outpost"),
            ("Stanton4_Stash_TheNecropolis", "The Necropolis", "Stanton", "Outpost"),
            ("Stanton2b_JunkSite_BriosBreakerYard", "Brio's Breaker Yard", "Stanton", "Facility"),
            ("Stanton3b_JunkSite_SamsonSonsSalvageCenter", "Samson & Son's Salvage Center", "Stanton", "Facility"),
            ("Stanton2a_IndyMiner_TramMyers", "Tram & Myers Mining", "Stanton", "Outpost"),
            ("Stanton4c_IndyFarm_BudsGrowery", "Bud's Growery", "Stanton", "Outpost")):
        t[code] = (name, system, kind)
    for n, base in (("1", "Dasi"), ("2", "Selo"), ("4", "Kinga")):    # the three Wikelo asteroid bases
        t["TheCollectorAsteroid_Stanton" + n] = (f"Wikelo Emporium {base} Station", "Stanton", "Wikelo")
    return {k.lower(): v for k, v in t.items()}


_PLACES = _place_table()


def _place_words(s):
    """CamelCase tokens as words. Digits stay glued: S4DC05 is one token."""
    s = re.sub(r"(?<=[a-z])(?<!Mc)(?=[A-Z])|(?<=[A-Z])(?=[A-Z][a-z])", " ", s)
    return s.replace("micro Tech", "microTech")


def _place_system(code):
    if re.match(r"RR_(HUR|CRU|ARC|MIC)_", code):
        return "Stanton"
    if re.match(r"RR_P\d", code):
        return "Pyro"
    m = re.match(r"RR_JP_(Stanton|Pyro|Nyx|Terra|Magnus|Castra)", code)
    m = m or re.search(r"(Stanton|Pyro|Nyx)", code, re.I)
    return m.group(1).title() if m else "Unknown"


def _place_label(code):
    """(name, kind) built from the code alone, for places with no confirmed name."""
    m = re.match(r"RR_(?:(HUR|CRU|ARC|MIC)|P(\d))_(?:LEO|L(\d))$", code)
    if m:
        where = _PLACE_PLANET[m.group(1)] if m.group(1) else "Pyro " + _ROMAN[int(m.group(2))]
        if m.group(3):
            return f"{where} L{m.group(3)} rest stop", "Rest stop"
        return f"{where} orbit station", "Station"
    m = re.match(r"RR_JP_([A-Z][a-z]+)([A-Z][a-z]+)$", code)
    if m:
        return f"{m.group(2)} jump point ({m.group(1)})", "Jump point"
    m = re.match(r"TheCollectorAsteroid_(Stanton\d)$", code)
    if m:
        return f"Wikelo asteroid ({_PLACE_BODY.get(m.group(1), m.group(1))})", "Wikelo"
    m = re.match(r"Outpost_OLP_Stanton\d[a-z]?_([A-Za-z]+)$", code)
    if m:
        return f"{m.group(1)} OLP", "Station"
    m = re.match(r"Outpost_PAF_Stanton\d[a-z]?_([A-Za-z]+)_(\d)$", code)
    if m:
        return f"{m.group(1)} PAF-{_ROMAN[int(m.group(2))]}", "Outpost"
    m = re.match(r"Stanton\d[a-z]?_HurdynMining_HDMS([A-Za-z]+)$", code)
    if m:
        return f"HDMS-{m.group(1)}", "Facility"
    m = re.match(r"Stanton\d[a-z]?_ArcCorp(?:Mining)?_Area(\d+)$", code)
    if m:
        return f"ArcCorp Mining Area {m.group(1)}", "Facility"
    m = re.match(r"Stanton\d[a-z]?_Shubin(?:Mining)?_(\w+)$", code)
    if m:
        tail = m.group(1)
        tail = tail.replace("_", "-") if "_" in tail else re.sub(r"^([A-Za-z]+)(\d+)$", r"\1-\2", tail)
        return f"Shubin Mining Facility {tail}", "Facility"
    m = re.match(r"Stanton(\d[a-z]?)_ASD_Delve_Facility_(\d+)$", code)
    if m:   # the game's own pattern: Stanton3a ... 002 = Onyx Facility S3A2
        return f"Onyx Facility S{m.group(1).upper()}{int(m.group(2))}", "Facility"
    m = re.match(r"Stanton(\d)[a-z]?_DistributionCentre_(\w+?)_(.+)$", code)
    if m:
        body, firm, site = m.group(1), m.group(2), m.group(3)
        named = {"Covalex": f"Covalex Distribution Centre {site}",
                 "microTech": f"microTech Logistics Depot {site}",
                 "Hurston": f"HDPC-{site}",
                 "SakuraSun": f"Sakura Sun {site} Workcenter",
                 "Astro": f"Cry-Astro Processing Plant {site.replace('Plant', '')}"}.get(firm)
        g = re.match(r"Complex([A-Z])$", site)
        if firm == "Greycat" and g:
            named = f"Greycat Stanton {_ROMAN[int(body)]} Production Complex-{g.group(1)}"
        return named or " ".join(_place_words(p) for p in (firm + "_" + site).split("_")), "Facility"
    m = re.match(r"Pyro\d_ASD_Monorail_LazarusTransportHub_([A-Za-z]+)_\d([A-C])$", code)
    if m:   # 1A/1B/1C = Phoenix-I/II/III
        return f"Lazarus Transport Hub {m.group(1)}-{_ROMAN['ABC'.index(m.group(2)) + 1]}", "Facility"
    m = re.match(r"Pyro\d_ASD_Monorail_(.+)$", code)
    if m:
        return " ".join(_place_words(p) for p in m.group(1).split("_")), "Facility"
    m = re.match(r"Stanton(\d)[a-z]?_EMShelter_(\w+)$", code)
    if m:   # Crusader's moons call them Aid Shelters, microTech Emergency Shelters
        kind = "Emergency Shelter" if m.group(1) == "4" else "Aid Shelter"
        return f"{_place_words(m.group(2))} {kind}", "Outpost"
    m = re.match(r"Stanton\d[a-z]?_RayariHydro_([A-Za-z]+)$", code)
    if m:
        return f"Rayari {m.group(1)} Research Outpost", "Facility"
    m = re.match(r"Nyx_TSG_QVExtractionStation_(\d+)$", code)
    if m:
        return f"QV Extraction Station {m.group(1)}", "Station"
    m = re.match(r"AsteroidClusterBase_Nyx_Social_Keeger_(\d+)$", code)
    if m:
        return f"Keeger Belt {m.group(1)}", "Station"
    m = re.match(r"(?i)pyro(\d[a-z]?)_Outpost_col_(?:xs|s|m)_(.+)$", code)
    if m:
        return f"Pyro {m.group(1)} outpost {m.group(2).replace('_', ' ')}", "Outpost"
    m = re.match(r"(?i)(?:cluster|location|sector)_ht_\w*?_([a-z]+-\d+)$", code)
    if m:   # one of the named-in-brackets codes that came without its name
        return f"Unnamed site {m.group(1)}", "Outpost"
    m = re.match(r"(?:Stanton\d[a-z]?|Pyro\d[a-z]?|Nyx|AsteroidClusterBase_Pyro|AsteroidClusterBase_Nyx)_(.+)$", code)
    rest = m.group(1) if m else code
    kind = "Other"
    if re.match(r"(Stash|EMShelter|IndyMiner|IndyFarm|DrugLab)_", rest):
        kind = "Outpost"
    elif rest.startswith(("RayariHydro_", "JunkSite_")):
        kind = "Facility"
    return " ".join(_place_words(p) for p in rest.split("_")), kind


_PLACE_LOC = None


def _place_loc():
    """The game's own names for outposts and Onyx facilities, keyed by lower-case code.
    Built from global.ini by tools/place_names.py."""
    global _PLACE_LOC
    if _PLACE_LOC is None:
        try:
            with open(os.path.join(resource_dir(), "sc_place_names.json"), encoding="utf-8") as fh:
                _PLACE_LOC = json.load(fh)
        except (OSError, ValueError):
            _PLACE_LOC = {}
    return _PLACE_LOC


def _patch_key(p):
    return tuple(int(x) for x in re.findall(r"\d+", str(p or ""))[:3]) or (0,)


# A code whose place changed with a patch: (from patch, name from then on)
_PLACE_RENAMED = {"rr_jp_stantonmagnus": ((4, 4), ("Nyx Gateway (Stanton)", "Stanton", "Jump point"))}


def place_name(code, patch=None):
    """(name, system, kind) for a location code. Names come from the game's localisation,
    the route log or the wiki, else are built from the code. Kind is City, Station,
    Rest stop, Jump point, Outpost, Facility, Wikelo or Other. `patch` matters for codes
    CIG reused: RR_JP_StantonMagnus is the Nyx Gateway from 4.4."""
    # newer location codes carry their own name: "cluster_ht_a_agriculture_l_002 (Green Dale)"
    m = re.match(r"^(.+?)\s*\(([^()]+)\)\s*$", code)
    if m:
        base = m.group(1)
        kind = "Other" if base.lower().startswith("sector_") else "Outpost"
        return m.group(2).strip(), _place_system(base), kind
    low = code.lower()
    ren = _PLACE_RENAMED.get(low)
    if ren and (patch is None or _patch_key(patch) >= ren[0]):
        return ren[1]
    hit = _PLACES.get(low)
    if hit:
        return hit
    name, kind = _place_label(code)
    # the object name and the localisation key can disagree on CIG's own typos
    game = _place_loc().get(low) or _place_loc().get(low.replace("_tsrpst_", "_trdpst_"))
    if game:
        if game == "Derelict Outpost":
            kind = "Outpost"
        return game, _place_system(code), (kind if kind != "Other" else "Outpost")
    return name, _place_system(code), kind


# ---- out of air: [STAMINA] suffocation / depressurization notices ----
# The game writes a start and a stop notice per kind, followed by a detail block of
# [STAMINA] lines (no [Notice] tag) that says whether a helmet was on. On real logs the two
# kinds start within a second of each other 97% of the time, so the pairs are merged into
# one out-of-air episode per overlapping stretch.
AIR_RE = re.compile(r"\[STAMINA\] Player (started|stopped) (suffocating|depressurization)> Player\[([^\]]+)\]")
AIR_MIN = 2.0              # shorter episodes are airlock and room-transition blips


def _stamp_dt(line):
    """The full-precision stamp of a log line (UTC, milliseconds), or None."""
    try:
        return datetime.strptime(line[1:24], "%Y-%m-%dT%H:%M:%S.%f")
    except ValueError:
        return None


def air_episodes(spans, me):
    """Merge the (player, start, end, helmet off?) spans of `me` into out-of-air episodes.
    Returns {"eps": [secs, ...], "nohelm": n}, or None when no episode reaches AIR_MIN."""
    mine = sorted((s, e, nh) for a, s, e, nh in spans if not me or a.lower() == me)
    merged = []
    for s, e, nh in mine:
        if merged and s <= merged[-1][1]:
            merged[-1][1] = max(merged[-1][1], e)
            merged[-1][2] = merged[-1][2] or nh
        else:
            merged.append([s, e, nh])
    eps = [(e - s).total_seconds() for s, e, _nh in merged if (e - s).total_seconds() >= AIR_MIN]
    if not eps:
        return None
    return {"eps": [round(x, 1) for x in eps],
            "nohelm": sum(1 for s, e, nh in merged if nh and (e - s).total_seconds() >= AIR_MIN)}


def inventory_check(reads, votes, sorts, budget, rewards, me, me_id):
    """Fold one session's inventory lines into the `inv` dict, None when there are none.
    reads: (player id, location id) -> [max used, capacity], micro-SCU.
    votes: location id -> Counter of the Location[...] codes requested just before a reading.
    sorts: (player id, location id) -> [ok, failed]. budget: (size, hard, entity name) rows."""
    mine = lambda pid: not me_id or pid == me_id
    locs = {}
    for (pid, loc), (used, cap) in reads.items():
        if mine(pid):
            code = votes[loc].most_common(1)[0][0] if votes.get(loc) else ""
            locs[loc] = [used, cap, code]
    srt = {loc: list(r) for (pid, loc), r in sorts.items() if mine(pid)}
    bud = [[size, hard] for size, hard, who in budget if not me or who.lower() == me]
    if not (locs or srt or bud or rewards):
        return None
    return {"locs": locs, "sorts": srt, "budget": bud, "rewards": rewards}


SHIP_CLASS_RE = re.compile(r"^[A-Z]{3,5}_")     # a maker code: AEGS_, RSI_, VNCL_


def ship_kill_events(events, me, me_id):
    """Fold the <Vehicle Destroyed> events of one session into the `ship_kills` dict.
    events: (vehicle id, class, owner id, reason, from, to, killer, killer id) in log order.
    One event per vehicle, the line with its highest level. None when none is about you.
    The line also fires for things that aren't ships (Orbital_Sentry_SecurityNetwork). A
    victim counts only when its class starts with a maker code."""
    best = {}
    for ev in events:
        if ev[0] not in best or ev[5] >= best[ev[0]][5]:
            best[ev[0]] = ev

    def mine(name, pid):
        return bool(pid and pid == me_id) or bool(me and name.lower() == me)
    kills, crip, reasons, lost, players, seen = Counter(), Counter(), Counter(), [], 0, False
    for _vid, cls, owner, reason, _frm, to, killer, kid in best.values():
        own = bool(me_id) and owner == me_id
        by_me = mine(killer, kid)
        if not (own or by_me):
            continue
        seen = True
        if own:
            if to >= 2:
                lost.append({"cls": cls, "reason": reason, "killer": killer})
        elif SHIP_CLASS_RE.match(cls):
            if to >= 2:
                kills[cls] += 1
                reasons[reason] += 1
                if owner:
                    players += 1
            elif to == 1:
                crip[cls] += 1
    if not seen:
        return None
    return {"kills": dict(kills), "crippled": dict(crip), "by_reason": dict(reasons),
            "player_ships": players, "lost": lost}


def scan_log(path):
    """Extract one session's stats from a single Game.log file."""
    try:
        _st = os.stat(path)
        _mtime, _size = int(_st.st_mtime), _st.st_size
    except OSError:
        _mtime, _size = 0, 0
    patch = None
    first = last = None
    ships = set()
    ship_events = Counter()            # ship class -> control-token count (≈ flights)
    missions = {}                      # id -> completion type
    weapons = Counter()                # weapon class -> times DRAWN into hand
    reloads = Counter()                # weapon class -> reloads (AmmoRepool to 4.9; magazine port from 4.10)
    mag_sec = None                     # second currently being counted for attachment bursts
    mag_att_n = 0                      # AttachmentReceived lines in that second
    mag_pending = []                   # (weapon class, magazine id) attached in that second
    mag_last = {}                      # weapon class -> magazine id currently in its port
    repools = 0                        # AmmoRepool requests (topping a magazine up from a box)
    injuries = Counter()               # "Severity|Part|Tier" -> notices
    medbed = []                        # (actor, in a ship?, [parts]) per surgery
    places = []                        # (player, location code) per inventory request
    surface = {}                       # grid -> {name or code: [x, y, z, kind, named]} (5.0 surface places)
    air_open = {}                      # (kind, player) -> [start, helmet off?] while a notice is open
    air_blk = None                     # the open record whose [STAMINA] detail block is being read
    air_spans = []                     # (player, start, end, helmet off?) per closed pair
    vkills = []                        # <Vehicle Destroyed> events (4.10.3+), see ship_kill_events
    inv_reads = {}                     # (player id, location id) -> [max used, capacity]
    inv_votes = defaultdict(Counter)   # location id -> Location[...] codes requested before a reading
    inv_code = None                    # the last Location[...] an inventory was requested for
    inv_sorts = {}                     # (player id, location id) -> [sorts ok, sorts failed]
    inv_queued = {}                    # request number -> (player id, location id) of a queued Sort
    inv_budget = []                    # (size, hard?, entity name) of inventory operations over budget
    inv_rewards = 0                    # reward items announced
    me_id = None                       # your player id, from a line that pairs it with your handle
    me_h = me_q = me_p = me_re = None  # the handle me_id is searched for, and its line probes
    crew_jumps = Counter()             # pilot -> jumps under their hands
    party_open = None                  # when the current party invite was accepted
    party_acc = 0                      # invites accepted
    party_secs = 0.0                   # seconds spent in someone's party
    crimestat = 0                      # CrimeStat Rating Increased notices
    haul_obj = {}                      # (mission, objective) -> (SCU, commodity, destination)
    contract_cls = {}                  # mission id -> contract class (from its marker line)
    mag_method = False                 # True once the patch is known to be 4.10+
    carried = Counter()                # weapon class -> times CARRIED (stowed/holstered)
    loot_boxes = Counter()             # container size -> crates looted (unique instances)
    loot_box_ids = set()               # container instance ids (dedup)
    loot_gear_ids = set()              # external wearable-gear inventories accessed (corpse loot)
    own_ids = set()                    # entity ids the player attached to self (owned gear)
    transfers = 0                      # Type[Move] inventory transfers
    contracts = Counter()
    death_ships = Counter()
    systems = set()
    shops = Counter()
    combat = {"pu": _mk_combat(), "ac": _mk_combat()}   # split by game mode
    venue = "pu"                       # current mode: 'pu' | 'ac' (from gamerules)
    deaths = 0
    collisions = 0
    qt = 0                             # quantum jumps completed (drive arrived)
    qt_targets = 0                     # quantum targets selected (intentions)
    hangars = 0                        # 'Hangar Request Completed' notifications
    juris = Counter()                  # jurisdiction -> times entered (HUD notification)
    lz_entries = []                    # armistice-zone entry stamps -> visits after dedupe
    contracts_acc = Counter()          # contract display name -> accepted
    contracts_done = Counter()         # contract display name -> completed
    contracts_failed = Counter()
    acc_title = {}                     # mission id -> title from its Contract Accepted notice
    end_title = {}                     # mission id -> title from the bare notice after <EndMission> (5.0)
    end_wait = set()                   # ended mission ids still waiting for that notice
    notice_end = set()                 # mission ids a "Contract Complete/Failed:" notice already counted
    hud_n = 0                         # HUD notifications seen at all (era detection)
    pu_joins = []                      # times the client finished joining a PU server
    srv_ev = []                        # ("J" joined a server | "F" back to the menu, UTC time)
    fleet_max = 0
    purchases = 0
    spend = 0.0                        # aUEC across item + commodity buys
    commodity_spend = 0.0
    commodity_buys = 0
    item_spend = Counter()             # item class -> aUEC
    item_qty = Counter()               # item class -> units
    shop_cat = defaultdict(Counter)    # shopName -> category -> count (what you buy where)
    buy_cat = Counter()                # purchase category -> count (what you buy)
    claims = 0
    blueprints = Counter()             # blueprint name -> times the HUD announced it (4.7+)
    bp_seen = set()                    # (notification id, name) already counted this session
    systems_incomplete = True
    handle = None
    handle_fb = None                   # fallback handle (reduced-logging builds)
    saw_login = False                  # did the normal Handle[…login] line appear?
    channel = None
    nlines = 0
    # --- machine profile / stability (startup header + exit line) ---
    rig = {}
    perf = None                        # [cpu_index, gpu_index] from the launch benchmark
    exit_cause = exit_reason = None
    _adp = None                        # adapter being described across the next few lines
    _adps = []                         # every adapter the client enumerated
    _in_hdr = True                     # header parsing stops once the benchmark is read
    saw_crash = False                  # SC's own crash handler ran in this session
    crash_at = None                    # UTC stamp of the last line before it did
    # The crash report sits in the log's last 40 KB. Read that tail first: only a log
    # whose tail holds the handler's banner gets a CrashContext fed line by line, so the
    # ~95% of logs that never crashed don't pay for it in the hot loop below.
    crash_tail = None
    try:
        with open(path, "rb") as fh:
            fh.seek(max(0, fh.seek(0, 2) - CRASH_TAIL))
            _raw = fh.read()
        if CRASH_MARK_B in _raw:
            crash_tail = _raw.decode("utf-8", "replace")
    except OSError:
        pass
    ctx = CrashContext() if crash_tail else None   # phase / place / ship / errors
    ship_time = ShipTime()             # time aboard each ship and in its pilot seat
    load_t = LoadScreens()             # loading screens, launch to login, time on the menu
    boots = []                         # dropped back to the main menu, mid-session
    boot_pending = None                # a drop awaiting its front-end confirmation
    softs = []                         # lost the player entity ("soft crash"), by episode
    soft_last = None                   # last hit, so a stuck stretch counts once
    boot_intent = None                 # last time the CLIENT asked to leave
    prof = {}                          # last Level Profile Statistics block (FPS etc.)
    net_events = Counter()             # non-benign disconnect codes seen
    servers = []                       # [region code, shard] per PU server join, in order
    corpse_lists = []                  # per body: [(item id, class)] the game listed on it
    corpse_at = None                   # when the list being read last grew
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            patch, build = detect_patch(fh)
            ship_time.chan = has_crew_channel(patch, build)
            # 4.10 dropped the AmmoRepool inventory request that reloads were read from.
            # From there a reload is the magazine landing on the weapon's magazine port —
            # counted only when it arrives ALONE, because zone changes re-attach every
            # worn item in a burst of 20-50 lines in the same second, magazines included.
            # Checked against a session with six known magazines fired: six, exactly.
            mag_method = _ver_tuple(patch) >= (4, 10)
            fh.seek(0)
            for line in fh:
                nlines += 1
                p = _ts_prefix(line)
                if p:
                    if first is None:
                        first = p
                    last = p
                if ctx is not None and not saw_crash:
                    ctx.feed(line, p)
                ship_time.feed(line, p)
                if "Loading screen for " in line or (load_t.login_at is None and "<LoginCompleted>" in line):
                    load_t.feed(line, p)
                if "<Vehicle Destroyed>" in line:
                    m = VKILL_RE.search(line)
                    if m:
                        vid, vcls, owner, why, frm, to, kname, kid = m.groups()
                        vkills.append((vid, vcls, owner if owner != "0" else "", why,
                                       int(frm), int(to), kname, kid if kid != "0" else ""))
                if me_id is None and (handle or handle_fb):
                    if (handle or handle_fb) != me_h:
                        me_h = handle or handle_fb
                        me_q, me_p = "'" + me_h + "' [", "Player " + me_h + "["
                        me_re = re.compile(r"(?:'%s' \[|Player %s\[)(\d+)\]" % (re.escape(me_h), re.escape(me_h)))
                    if me_q in line or me_p in line:
                        m = me_re.search(line)
                        if m and m.group(1) != "0":
                            me_id = m.group(1)
                if air_blk is not None:         # detail lines carry the stamp, then [STAMINA]
                    if line[27:36] == "[STAMINA]":
                        if "Not Wearing Helmet" in line:
                            air_blk[1] = True
                    else:
                        air_blk = None
                if "[STAMINA] Player " in line:
                    m = AIR_RE.search(line)
                    at = _stamp_dt(line) if m else None
                    if at:
                        key = (m.group(2), m.group(3))
                        if m.group(1) == "started":
                            air_open[key] = air_blk = [at, False]
                        elif key in air_open:
                            rec = air_open.pop(key)
                            air_spans.append((m.group(3), rec[0], at, rec[1]))
                # --- startup rig banner: cheap, and switched off once we're past it ---
                if _in_hdr:
                    if "Host CPU:" in line:
                        m = HOSTCPU_RE.search(line)
                        if m:
                            rig["cpu"] = m.group(1)
                    elif "Logical CPU Count:" in line:
                        m = CORES_RE.search(line)
                        if m:
                            rig["cores"] = int(m.group(1))
                    elif "physical memory installed" in line:
                        m = RAM_RE.search(line)
                        if m:
                            rig["ram_mb"] = int(m.group(1))
                            rig["ram_free_mb"] = int(m.group(2))
                    elif "(vendor = 0x" in line:
                        m = ADAPTER_RE.search(line.split("> ", 1)[-1])
                        _adp = {"gpu": m.group(1)} if m else None
                    elif _adp is not None and "Dedicated video memory:" in line:
                        m = VRAM_RE.search(line)
                        if m:
                            _adp["vram_mb"] = int(m.group(1))
                    elif _adp is not None and "Suitable rendering device:" in line:
                        m = SUITABLE_RE.search(line)
                        # the adapter that actually renders is the one worth reporting
                        if m and m.group(1).lower() == "yes" and "gpu" not in rig:
                            rig.update(_adp)
                        # every adapter is remembered too, so we can tell later whether
                        # the game picked the best one (laptops routinely render on the
                        # integrated chip while a discrete card sits idle)
                        _adps.append(_adp)
                        _adp = None
                    elif "Driver version (UMD)" in line:
                        m = DRIVER_RE.search(line)
                        if m:
                            rig["driver"] = m.group(1)
                            rig.setdefault("api", "DirectX 11")
                    elif "Chosen Vulkan GPU Device" in line:
                        m = VKCHOSEN_RE.search(line)
                        if m:
                            rig["api"] = "Vulkan"    # overrides any D3D default
                            rig["driver"] = m.group(2)
                            if m.group(3):
                                rig["vk_api"] = m.group(3)
                    elif "Loaded Vulkan DLL" in line:
                        rig["api"] = "Vulkan"
                    elif "Current display mode is" in line:
                        m = DISPLAY_RE.search(line)
                        if m:
                            rig["res"] = f"{m.group(1)}x{m.group(2)}"
                    elif "64 bit (build" in line:
                        m = OSVER_RE.search(line.split("> ", 1)[-1])
                        if m:
                            rig["os_build"] = m.group(1)
                    elif "DLSS Support" in line:
                        m = DLSS_RE.search(line)
                        if m:
                            rig["dlss"] = m.group(1)
                    elif "Performance Index:" in line:
                        m = PERFIDX_RE.search(line)
                        if m:
                            perf = [float(m.group(1)), float(m.group(2))]
                    elif nlines > 900:
                        # Fixed line bound rather than stopping at the benchmark: builds
                        # order the banner differently, and driver/DLSS sit AFTER the
                        # Performance Index in the 2026 builds. The whole banner lands
                        # inside the first ~150 lines, so 900 is slack, not cost.
                        _in_hdr = False
                # how the session ended (near EOF, so checked on every line)
                if exit_cause is None and "CSystem::Quit" in line:
                    m = QUIT_RE.search(line)
                    if m:
                        exit_cause = m.group(1)
                        exit_reason = m.group(2).strip()
                elif not saw_crash and CRASH_MARK in line:
                    saw_crash = True
                    # the handler's own banner carries no timestamp, so the newest
                    # stamped line before it is the moment the game went down
                    crash_at = last
                # performance: keep the LAST profile block (one is written per level)
                if "CPU (" in line and " FPS (" in line:
                    m = PROF_FPS_RE.search(line)
                    if m:
                        # buckets are percentages of frames under 16/20/25/…/50 ms,
                        # with the final column being everything slower — the hitches
                        buckets = [b.strip().rstrip("%") for b in m.group(4).split("|")]
                        buckets = [float(b) for b in buckets if b]
                        prof[m.group(1)] = [float(m.group(2)), float(m.group(3)), buckets]
                elif "Entities  " in line and "Min:" in line:
                    m = PROF_ENT_RE.search(line)
                    if m:
                        prof["ent"] = [int(m.group(1)), int(m.group(2)), int(m.group(3))]
                elif "Memory (WorkingSet)" in line:
                    m = PROF_WSET_RE.search(line)
                    if m:
                        prof["ws"] = [float(m.group(1)), float(m.group(2))]
                elif "Frames  " in line:
                    m = PROF_FRAMES_RE.search(line)
                    if m:
                        prof["frames"] = int(m.group(1))
                # network faults worth surfacing — benign per-session chatter excluded
                elif "cause=" in line and "reason=" in line:
                    m = DISCO_RE.search(line)
                    if m and m.group(1) not in BENIGN_NET_CODES and NET_LOCAL_MARK not in line:
                        net_events[m.group(1)] += 1
                    if BOOT_DISCO_RE.search(line):
                        _bt = parse_dt(p) if p else None
                        if _bt and not (boot_intent and
                                        0 <= (_bt - boot_intent).total_seconds()
                                        <= BOOT_INTENT_WINDOW):
                            boot_pending = _bt
                elif boot_pending is not None and BOOT_FRONTEND in line:
                    _ft = parse_dt(p) if p else None
                    if _ft and 0 <= (_ft - boot_pending).total_seconds() <= BOOT_FRONTEND_WINDOW:
                        boots.append(boot_pending)
                    boot_pending = None
                if "Quit" in line or "Disconnect" in line:
                    if any(k in line for k in BOOT_INTENT):
                        boot_intent = parse_dt(p) if p else boot_intent
                if SOFT_MARK in line and SOFT_NULL in line:
                    _st = parse_dt(p) if p else None
                    if _st:
                        if soft_last is None or (_st - soft_last).total_seconds() > SOFT_GAP:
                            softs.append(_st)
                        soft_last = _st
                if all(k in line for k in PU_JOIN):
                    _pj = parse_dt(p) if p else None
                    if _pj:
                        pu_joins.append(_pj)
                        srv_ev.append(("J", _pj))
                elif BOOT_FRONTEND in line:
                    _fe = parse_dt(p) if p else None
                    if _fe:
                        srv_ev.append(("F", _fe))
                # cheap substring gates before any regex
                if channel is None and "Bin64" in line:      # the Executable: line
                    m = EXE_CHANNEL_RE.search(line)
                    if m:
                        channel = _channel_label(m.group(1))
                if "Handle[" in line and "login" in line.lower():
                    saw_login = True                       # normal login-line logging present
                    if handle is None:
                        m = LOGIN_RE.search(line)
                        if m:
                            handle = m.group(1)
                elif handle is None and handle_fb is None and "owned by '" in line and "LocalPlayer" in line:
                    m = LOCAL_HANDLE_RE.search(line)
                    if m:
                        handle_fb = m.group(1)
                elif "<LoginCompleted>" in line:
                    saw_login = True                       # 5.0 dropped the Handle[...] login line
                elif handle is None and handle_fb is None and "<Expect Incoming Connection>" in line:
                    m = NICK_RE.search(line)               # 5.0: the client's own connection names you
                    if m:
                        handle_fb = m.group(1)
                if 'gamerules="' in line:
                    gm = GAMERULES_RE.search(line)
                    if gm:
                        g = gm.group(1)
                        if g[:3] == "EA_":          # Arena Commander modes
                            venue = "ac"
                        elif g == "SC_Default":      # persistent universe
                            venue = "pu"
                        # SC_Frontend (menu) leaves the venue unchanged
                if "control token for" in line:
                    m = SHIP_RE.search(line)
                    if m:
                        ships.add(m.group(1))
                        ship_events[m.group(1)] += 1   # each pilot-seat entry ≈ a flight
                elif "<EndMission" in line:
                    m = MISSION_RE.search(line)
                    if m:
                        missions[m.group(1)] = m.group(2)
                        end_wait.add(m.group(1))
                elif "Received Blueprint:" in line:
                    # one receipt is 2-4 lines (queue, continuation, lifecycle) sharing an id
                    m = BLUEPRINT_RE.search(line)
                    if m and (m.group(2), m.group(1)) not in bp_seen:
                        bp_seen.add((m.group(2), m.group(1)))
                        blueprints[_bp_clean(m.group(1))] += 1
                elif DEAD_RE in line:
                    deaths += 1
                    m = DEAD_ZONE_RE.search(line)
                    if m:
                        death_ships[m.group(1)] += 1
                elif COLLISION_RE in line and "PlayerPilot: 1" in line:
                    collisions += 1
                elif QT_ARRIVE in line:
                    qt += 1
                elif QT_RE in line:
                    qt_targets += 1
                elif 'Added notification "' in line:
                    if "Earned: " in line:       # the text runs over several lines, no closing quote
                        m = REWARDS_RE.search(line)
                        if m:
                            inv_rewards += int(m.group(1))
                    nm = NOTIF_RE.search(line)
                    if nm:
                        hud_n += 1
                        txt = _notif_clean(nm.group(1))
                        if end_wait and "Objective" not in txt:
                            # 5.0 announces a finished contract by its bare title
                            mo = NOTIF_MISSION_RE.search(line)
                            if mo and mo.group(1) in end_wait:
                                end_wait.discard(mo.group(1))
                                if not CONTRACT_NOTIF_RE.match(txt):
                                    end_title[mo.group(1)] = txt
                        if txt.startswith("Hangar Request Completed"):
                            hangars += 1
                        elif txt.startswith("Entering Armistice Zone"):
                            _lz = parse_dt(p) if p else None
                            if _lz:
                                lz_entries.append(_lz)
                        else:
                            jm = JURIS_RE.match(txt)
                            if jm:
                                juris[(jm.group(1) or jm.group(2)).strip()] += 1
                            else:
                                cm = CONTRACT_NOTIF_RE.match(txt)
                                if cm:
                                    (contracts_acc if cm.group(1) == "Accepted" else
                                     contracts_done if cm.group(1) == "Complete" else
                                     contracts_failed)[cm.group(2)] += 1
                                    mo = NOTIF_MISSION_RE.search(line)
                                    if mo:
                                        if cm.group(1) == "Accepted":
                                            acc_title[mo.group(1)] = cm.group(2)
                                        else:
                                            notice_end.add(mo.group(1))
                                elif txt.startswith("New Objective: Deliver "):
                                    hm = HAUL_RE.match(txt)
                                    mo = NOTIF_MISSION_RE.search(line)
                                    if hm and mo:
                                        haul_obj[(mo.group(1), mo.group(2))] = (
                                            int(hm.group(2)), hm.group(3).strip(), hm.group(4).strip())
                                elif "Injury Detected" in txt:
                                    im = INJURY_RE.match(txt)
                                    if im:
                                        injuries[f"{im.group(1).capitalize()}|{im.group(2).strip().capitalize()}|{im.group(3)}"] += 1
                                elif txt.startswith("Quantum Travel Calibration Started By "):
                                    qm = QT_CAL_RE.match(txt)
                                    if qm:
                                        crew_jumps[qm.group(1)] += 1
                                elif txt.startswith("CrimeStat Rating Increased"):
                                    crimestat += 1
                elif sc_livelog.SURF_MARK in line:
                    pt = sc_livelog.surface_point(line)
                    if pt:
                        surface.setdefault(pt[0], {})[pt[1]] = pt[2]
                elif "<MED BED HEAL>" in line:
                    mb = MEDBED_RE.search(line)
                    if mb:
                        parts = [k for k, v in re.findall(r"(\w+): (true|false)", mb.group(4)) if v == "true"]
                        medbed.append((mb.group(1), mb.group(3) != "none", parts))
                elif "<RequestLocationInventory>" in line:
                    m = PLACE_RE.search(line)
                    if m and not m.group(2).startswith("INVALID"):
                        places.append((m.group(1), m.group(2)))
                        inv_code = m.group(2)
                elif "<OnDragInventoryItemModifyTarget>" in line:
                    for m in INV_READ_RE.finditer(line):
                        key, used, cap = (m.group(1), m.group(2)), int(m.group(4)), int(m.group(3))
                        row = inv_reads.get(key)
                        if row is None:
                            inv_reads[key] = [used, cap]
                        elif used > row[0]:
                            row[0], row[1] = used, cap
                        if inv_code:
                            inv_votes[m.group(2)][inv_code] += 1
                elif "Type[Sort]" in line:
                    if "Result[" in line:
                        m = INV_DONE_RE.search(line)
                        key = inv_queued.pop(m.group(1), None) if m else None
                        if key:
                            tally = inv_sorts.setdefault(key, [0, 0])
                            if m.group(2) == "Failed":
                                tally[1] += 1
                            elif m.group(2) == "Succeed":
                                tally[0] += 1
                    elif "Queued Request[" in line and ":Location:" in line:
                        m = INV_SORT_RE.search(line)
                        if m:
                            inv_queued[m.group(1)] = (m.group(2), m.group(3))
                elif "Over Budget" in line and "InventoryManagementOperation" in line:
                    m = INV_BUDGET_RE.search(line)
                    if m:
                        inv_budget.append((int(m.group(1)), "(Soft Limit)" not in line, m.group(2)))
                elif "<Join PU>" in line:
                    m = JOIN_PU_RE.search(line)
                    if m:
                        servers.append([m.group(2), m.group(1)])
                elif CORPSE_ITEM_MARK in line:
                    m = CORPSE_ITEM_RE.search(line)
                    _ct = parse_dt(p) if p else None
                    if m and _ct:
                        if corpse_at is None or (_ct - corpse_at).total_seconds() > CORPSE_GAP:
                            corpse_lists.append([])
                        corpse_lists[-1].append((m.group(1), m.group(2)))
                        corpse_at = _ct
                elif "<Accept invitation>" in line:
                    party_acc += 1
                    party_open = party_open or (parse_dt(p) if p else None)
                elif "<Leave group>" in line:
                    _lv = parse_dt(p) if p else None
                    if party_open and _lv and _lv > party_open:
                        party_secs += min((_lv - party_open).total_seconds(), 12 * 3600)
                    party_open = None
                elif "AttachmentReceived" in line:
                    if mag_method:
                        sec = line[1:20]                       # <YYYY-MM-DDTHH:MM:SS
                        if sec != mag_sec:
                            if mag_att_n <= 2:                 # a quiet second: those were real swaps
                                for wcls, changed in mag_pending:
                                    if changed:
                                        reloads[wcls] += 1
                            mag_sec, mag_att_n, mag_pending = sec, 0, []
                        mag_att_n += 1
                        if "Port[magazine_attach]" in line and "Status[persistent]" in line:
                            mm = ATTACH_RE.search(line)
                            mi = ATTACH_ID_RE.search(line)
                            if mm and mm.group(1).strip().endswith("_mag"):
                                # the same magazine re-attaching is the game re-syncing the
                                # port (a tractor beam does it every few seconds while in
                                # use); a reload brings a different one. Tracked on every
                                # attach, counted only in a quiet second.
                                wcls, mid = mm.group(1).strip()[:-4], (mi.group(1) if mi else None)
                                mag_pending.append((wcls, mag_last.get(wcls) != mid))
                                mag_last[wcls] = mid
                    mo = ATTACH_ID_RE.search(line)
                    if mo:
                        own_ids.add(mo.group(1))       # this entity is gear the player owns
                    if ("weapon_attach_hand" in line or "wep_stocked" in line
                            or "wep_sidearm" in line):
                        m = ATTACH_RE.search(line)
                        if m:
                            cls = m.group(1).strip()
                            if "weapon_attach_hand" in line:
                                weapons[cls] += 1      # drawn into hand
                            else:
                                carried[cls] += 1      # stowed on back / holstered = carried
                # One inventory request spans several log lines, and the wording changed
                # between eras: 4.1 writes "Request[N] Type[X] Player[…]", later builds
                # write "Queued Request[N] Type[X] for 'handle'". The <InventoryManagement‐
                # Request> tag carrying a Source[itemclass] appears exactly ONCE per request
                # in both, so it is the format-agnostic way to count each action a single time.
                # 4.10 renamed the tag: <InventoryManagementRequest> became
                # <Inventory Mgmt Request Queued>, with the "Queued Request[N] Type[X] …
                # Source[class]" text unchanged. Both are accepted; the 4.10 sessions read
                # 4.10 still writes them: a repool tops a magazine up from a box, which
                # is not a reload. From 4.10 reloads are the magazine swaps read off the
                # weapon's port (above) and repools are kept as their own count; before
                # 4.10 the repool was the only reload signal there was, so it stays one.
                elif ("<InventoryManagementRequest>" in line or "<Inventory Mgmt Request Queued>" in line) and "AmmoRepool" in line:
                    m = AMMO_RE.search(line)
                    if m:
                        repools += 1
                        if not mag_method:
                            # magazine class -> weapon class (drop the trailing _mag)
                            reloads[re.sub(r"_mag$", "", m.group(1))] += 1
                elif ("<InventoryManagementRequest>" in line or "<Inventory Mgmt Request Queued>" in line) and "Type[Move]" in line:
                    if MOVE_RE.search(line):
                        transfers += 1                 # item moved between inventories
                elif "Requesting access token" in line and "on Inventory[" in line:
                    m = LOOT_RE.search(line)
                    if m:
                        cls, eid = m.group(1), m.group(2)
                        if cls.startswith("Lootable_Container"):
                            if eid not in loot_box_ids:
                                loot_box_ids.add(eid)
                                low = cls.lower()
                                size = ("Large" if "large" in low else "Medium" if "medium" in low
                                        else "Small" if "small" in low else "Other")
                                loot_boxes[size] += 1
                        elif any(w in cls.lower() for w in _GEAR_WORDS):
                            loot_gear_ids.add(eid)     # corpse-loot candidate; filtered vs own_ids
                elif "contract [" in line:
                    m = CONTRACT_RE.search(line)
                    if m:
                        contracts[m.group(1)] += 1
                        mi = MARKER_MID_RE.search(line)
                        if mi:
                            contract_cls[mi.group(1)] = m.group(1)
                elif "entitlements out of" in line:
                    m = FLEET_RE.search(line)
                    if m:
                        fleet_max = max(fleet_max, int(m.group(1)))
                elif "BuyRequest" in line and "Sending" in line:
                    # covers old SendStandardItemBuyRequest (4.1-4.7) and new
                    # SendShopBuyRequest / SendCommodityBuyRequest (4.8+)
                    purchases += 1
                    sm = SHOPNAME_RE.search(line)
                    shop = sm.group(1) if sm else None
                    if shop:
                        shops[shop] += 1
                    if "Commodity" in line:          # cargo/trade good (resourceGUID)
                        cm = COMMBUY_RE.search(line)
                        if cm:
                            amt = float(cm.group(1))
                            spend += amt
                            commodity_spend += amt
                            commodity_buys += 1
                            buy_cat["Cargo"] += 1          # commodities are cargo/trade goods
                            if shop:
                                shop_cat[shop]["Commodities"] += 1
                    else:                            # named item / ship purchase
                        im = ITEMBUY_RE.search(line)
                        if im:
                            price = float(im.group(1))
                            iname = im.group(2).strip()
                            spend += price
                            item_spend[iname] += price
                            item_qty[iname] += int(im.group(3))
                            buy_cat[_purchase_category(iname)] += 1
                            if shop:
                                shop_cat[shop][_item_category(iname)] += 1
                elif "New Insurance Claim Request" in line:
                    claims += 1     # old insurance system only (pre-4.8)
                elif "CActor::Kill" in line:
                    m = ACTOR_KILL_RE.search(line)
                    if m and handle:
                        victim, _z, killer, weapon, dtype = m.groups()
                        vic_me, kil_me = victim == handle, killer == handle
                        kind = combat_kind(weapon, dtype)      # 'ship' | 'fps' | None
                        C = combat[venue]
                        if vic_me and (kil_me or dtype.lower() in ("suicide", "selfdestruct")):
                            C["lc"]["suicide"] += 1
                        elif vic_me:
                            pvp = not (is_npc(killer) or is_env(killer))
                            if pvp:
                                C["killedby"][killer] += 1
                            if kind:
                                C["lc"]["%s_death_%s" % (kind, "pvp" if pvp else "pve")] += 1
                        elif kil_me:
                            pvp = not (is_npc(victim) or is_env(victim))
                            if pvp:
                                C["killed"][victim] += 1
                            ramship = ram_ship(weapon)     # ship used to ram them
                            if ramship:
                                C["lc"]["ram_kill_%s" % ("pvp" if pvp else "pve")] += 1
                                C["ram"][ramship] += 1
                            good_wpn = weapon and weapon.lower() not in ("unknown", "", handle.lower())
                            if kind:
                                C["lc"]["%s_kill_%s" % (kind, "pvp" if pvp else "pve")] += 1
                                if good_wpn and not ramship:
                                    (C["wpn_ship"] if kind == "ship" else C["wpn_fps"])[weapon] += 1
                elif "OnAdvanceDestroyLevel" in line:
                    m = VDESTROY_RE.search(line)
                    if m and handle:
                        _veh, _z, driver, _frm, to, causer = m.groups()
                        if int(to) >= 2:
                            if causer == handle and driver != handle:
                                combat[venue]["lc"]["veh_kills"] += 1
                            if driver == handle:
                                combat[venue]["lc"]["veh_losses"] += 1
                # systems: only from unambiguous world-location strings
                if ("OOC_" in line or "jumppoint_" in line) and systems_incomplete:
                    ll = line.lower()
                    for sysname in STARSYS:
                        if "_" + sysname in ll or sysname + "_" in ll:
                            systems.add(sysname.title())
                    systems_incomplete = len(systems) < 3
    except Exception as e:
        print(f"  ! error {os.path.basename(path)}: {e}", file=sys.stderr)

    if handle is None:                 # no normal login line — use the fallback
        handle = handle_fb
    ship_t = ship_time.result(parse_dt(last), handle)
    load_res = load_t.result(parse_dt(first), parse_dt(last))

    # Did the game render on the best card it could see? Storing just the verdict
    # (rather than the whole adapter list, on every session, forever) keeps the
    # archive small. A card with MORE dedicated memory than the one actually chosen
    # is the reliable tell for the integrated-GPU and software-fallback cases alike.
    if _adps and rig.get("gpu"):
        best = max(_adps, key=lambda a: a.get("vram_mb") or 0)
        if (best.get("gpu") != rig.get("gpu")
                and (best.get("vram_mb") or 0) > (rig.get("vram_mb") or 0)):
            rig["gpu_better"] = best.get("gpu")
            rig["gpu_better_vram"] = best.get("vram_mb")

    dt0, dt1 = parse_dt(first), parse_dt(last)
    # Every line the game logs is stamped in UTC, but a player thinks in wall clock —
    # "it crashed at 10pm", not "at 15:16Z". Shift once, here, so every date, hour and
    # crash time downstream is already in the clock the session was actually played on.
    tz_off = _utc_offset_secs(path, dt0, _mtime)
    if tz_off:
        if dt0:
            dt0 += timedelta(seconds=tz_off)
        if dt1:
            dt1 += timedelta(seconds=tz_off)
    # A drop counts only if play carried on afterwards. One that lands within two
    # minutes of the last line is the player quitting, which looks identical.
    # A return to the menu counts only if the player then joined a server again. The old
    # test — "the log kept growing for two minutes" — also passed a slow log-off that sat
    # in the front end for 2½ minutes before quitting.
    boots = [b for b in boots if any(j > b for j in pu_joins)]
    boots = [(b + timedelta(seconds=tz_off)).isoformat(timespec="seconds") for b in boots]
    softs = [(t + timedelta(seconds=tz_off)).isoformat(timespec="seconds") for t in softs]

    dur = 0.0
    if dt0 and dt1 and dt1 > dt0:
        dur = (dt1 - dt0).total_seconds()
        if dur > 12 * 3600:            # guard against a log left open for days
            dur = 0.0
    srv = server_seconds(srv_ev, parse_dt(last), dur)

    # "limited data" = a real-length session that produced NO gameplay signal AND
    # is missing the normal Handle[…login] line — the signature of a game build
    # that logged far less than usual (e.g. some 4.10 PTU builds). Requiring the
    # missing login line is what separates this from an ordinary quiet/AFK session
    # on a normal build (those still log the login). Playtime counts; the rest is
    # simply absent from the log.
    # corpse loot = external wearable-gear inventories accessed that the player never
    # equipped (own worn gear also emits access-token lines, so we subtract it out).
    corpse_loots = len(loot_gear_ids - own_ids)
    # gear lost on death: the lists on the player's own body, body parts left out
    gear_lost, _gl_seen = None, set()
    for lst in corpse_lists:
        ids = {i for i, _c in lst}
        if sum(1 for i in ids if i in own_ids) * 2 < len(ids) or ids <= _gl_seen:
            continue                   # someone else's body, or the same list again
        _gl_seen |= ids
        gear = [c for _i, c in lst if not CORPSE_BODY_RE.match(c)]
        if gear_lost is None:
            gear_lost = {"sizes": [], "cls": Counter()}
        gear_lost["sizes"].append(len(gear))
        gear_lost["cls"].update(gear)

    gameplay = bool(ships or weapons or missions or contracts
                    or deaths or purchases or qt or fleet_max or loot_boxes or transfers)
    limited = (dur >= 900) and not saw_login and not gameplay

    # How the session ended. 30016 is the player leaving (console quit or closing the
    # window); 30024 is CIG's back end going unresponsive. No exit line at all means
    # the process died without shutting down — a crash, a kill, or lost power.
    # Exception: the LIVE "Game.log" is the file the game is writing right now, so a
    # missing exit line there just means "still running". Calling that a crash would
    # invent one every single scan. A genuinely crashed session whose log is still
    # named Game.log is therefore counted as 'open' too — undercounting crashes is the
    # safe direction, since the alternative is accusing the game of a crash it may not
    # have had.
    # SC's own crash handler is positive proof, so it outranks every inference below.
    crash = None
    if saw_crash:
        # a banner earlier than the tail (the log ran on after it) has no report to read
        # and no context: the same tail decides both
        crash = (parse_crash_report(crash_tail) if crash_tail else None) or {"exception": "UNKNOWN"}
        _cat = parse_dt(crash_at)
        if ctx is not None:
            crash.update(ctx.snapshot(_cat))
        if _cat:
            crash["at"] = (_cat + timedelta(seconds=tz_off)).isoformat(timespec="seconds")
        outcome = "crash"
    elif exit_cause == "30016":
        outcome = "clean"
    elif exit_cause == "30024":
        outcome = "backend"
    elif exit_cause:
        outcome = "other"
    elif os.path.basename(path).lower() == "game.log":
        outcome = "open"
    else:
        # died without writing a report — a kill, a power cut, or the crash handler
        # itself went down. Kept apart from confirmed crashes rather than merged.
        outcome = "died"

    if mag_method and mag_att_n <= 2:          # the last second of the log
        for wcls, changed in mag_pending:
            if changed:
                reloads[wcls] += 1
    # ---- HUD-derived extras resolved once the handle is known ----
    _me = (handle or handle_fb or "").lower()
    medbed_n = sum(1 for a, _ship, _p in medbed if not _me or a.lower() == _me)
    medbed_ship = sum(1 for a, ship, _p in medbed if ship and (not _me or a.lower() == _me))
    places_seen = sorted({c for a, c in places if not _me or a.lower() == _me})
    air = air_episodes(air_spans, _me)
    ship_kills = ship_kill_events(vkills, _me, me_id)
    inv = inventory_check(inv_reads, inv_votes, inv_sorts, inv_budget, inv_rewards, _me, me_id)
    medbed_parts = Counter()
    for a, _ship, parts in medbed:
        if not _me or a.lower() == _me:
            medbed_parts.update(parts)
    if _me:
        crew_jumps.pop(_me, None)
        for k in [k for k in crew_jumps if k.lower() == _me]:
            crew_jumps.pop(k, None)
    _end = parse_dt(last)                      # UTC, like party_open; dt1 is already local
    if party_open and _end and _end > party_open:
        party_secs += min((_end - party_open).total_seconds(), 12 * 3600)
    # 5.0 dropped the "Contract Complete:" / "Contract Failed:" notices: count by mission id
    for mid, st in missions.items():
        if st in ("Complete", "Fail") and mid not in notice_end:
            title = end_title.get(mid) or acc_title.get(mid)
            if title:
                (contracts_done if st == "Complete" else contracts_failed)[title] += 1
    haul_scu = haul_lost = haul_runs = haul_max = 0
    haul_com, haul_dest, _per = Counter(), Counter(), Counter()
    for (mid, _oid), (n, com, dest) in haul_obj.items():
        st = missions.get(mid)
        if st == "Complete":
            haul_scu += n; haul_com[com] += n; haul_dest[dest] += n; _per[mid] += n
        elif st:
            haul_lost += n
    haul_runs = len(_per)
    haul_max = max(_per.values()) if _per else 0
    # contracts COMPLETED by class — `contracts` above counts markers, i.e. contracts
    # taken; this one is what a reputation estimate can be built on
    contracts_cls = Counter(c for mid, c in contract_cls.items() if missions.get(mid) == "Complete")
    return {
        "patch": patch, "build": build, "start": dt0, "dur": dur, "srv": srv,
        "ships": ships, "ship_events": ship_events, "missions": missions, "weapons": weapons,
        **load_res,
        "aboard": ship_t["aboard"], "aboard_secs": ship_t["aboard_secs"],
        "crew_secs": ship_t["crew_secs"], "seat": ship_t["seat"],
        "reloads": reloads, "repools": repools, "carried": carried,
        "loot_boxes": loot_boxes, "transfers": transfers, "corpse_loots": corpse_loots,
        "deaths": deaths, "collisions": collisions, "death_ships": death_ships,
        "qt": qt, "qt_targets": qt_targets, "contracts": contracts, "systems": systems,
        "hangars": hangars, "juris": dict(juris), "hud_n": hud_n,
        "lz_visits": _lz_visits(lz_entries),
        "contracts_acc": dict(contracts_acc), "contracts_done": dict(contracts_done),
        "contracts_failed": dict(contracts_failed),
        "injuries": dict(injuries), "medbed_n": medbed_n, "medbed_ship": medbed_ship,
        "medbed_parts": dict(medbed_parts), "crew_jumps": dict(crew_jumps),
        "places": places_seen, "surface": surface, "air": air, "ship_kills": ship_kills, "inv": inv,
        "party_acc": party_acc, "party_secs": round(party_secs), "crimestat": crimestat,
        "haul_scu": haul_scu, "haul_runs": haul_runs, "haul_lost": haul_lost, "haul_max": haul_max,
        "haul_com": dict(haul_com), "haul_dest": dict(haul_dest),
        "contracts_cls": dict(contracts_cls),
        "fleet_max": fleet_max, "purchases": purchases, "claims": claims,
        "blueprints": dict(blueprints),
        "shops": shops, "combat": combat,
        "spend": spend, "commodity_spend": commodity_spend,
        "commodity_buys": commodity_buys,
        "item_spend": item_spend, "item_qty": item_qty,
        "shop_cat": shop_cat, "buy_cat": buy_cat,
        "handle": handle,
        # machine profile + launch benchmark + how the session ended
        "rig": rig or None,
        "perf": perf,
        "outcome": outcome,
        "exit_reason": exit_reason,
        "crash": crash,                # SC's own post-mortem, when it ran
        "prof": prof or None,          # FPS / frame-time histogram for the session
        "net_events": dict(net_events),
        "boots": boots,                # times the server dropped you to the main menu
        "softs": softs,                # times the client lost your player entity
        "servers": servers,            # [region, shard] per PU server join, in order
        "gear_lost": gear_lost,        # {sizes: items per death, cls: class -> count}
        "limited": limited,           # session ran on a reduced-logging build
        # the channel this session ACTUALLY ran on (from its Executable: path),
        # so attribution survives logs being copied between channel folders.
        "channel": channel,
        # session fingerprint for cross-folder dedup: two byte-identical copies of
        # the same session (e.g. a LIVE log copied into the PTU folder) share the
        # same start/end timestamp and line count, so they collapse to one.
        "fp": (first, last, nlines),
        # provenance, so a quick refresh can skip files that haven't changed since
        # they were parsed (see _file_key / scan_channels).
        "_src": os.path.basename(path),
        "_mt": _mtime, "_sz": _size, "_pv": PARSER_VERSION,
    }


# --------------------------------------------------------------------------- #
#  Aggregation
# --------------------------------------------------------------------------- #

def blank_patch():
    return {
        "sessions": 0, "seconds": 0.0, "longest": 0.0, "srv_seconds": 0.0, "srv_of": 0.0,
        "days": set(), "months": defaultdict(float),
        "by_hour": [0] * 24, "by_dow": [0] * 7,
        "weekhour": [[0] * 24 for _ in range(7)],
        "durations": [],
        "ships": Counter(), "ship_set": set(), "ship_first": {}, "ship_last": {},
        "ship_events": Counter(),
        "aboard": Counter(), "seat": Counter(),   # ship key -> seconds aboard / in the pilot seat
        "aboard_secs": 0.0, "crew_secs": 0.0,
        "pre_chan": 0,                 # sessions on builds before crew channels (no aboard time)
        "missions": {}, "weapons": Counter(),
        "reloads": Counter(), "repools": 0, "carried": Counter(),
        "loot_boxes": Counter(), "transfers": 0, "corpse_loots": 0,
        "contracts": Counter(), "systems": Counter(),
        "death_ships": Counter(),
        "deaths": 0, "collisions": 0, "qt": 0, "qt_targets": 0, "fleet_max": 0,
        "hangars": 0, "lz_visits": 0, "hud_n": 0,
        "juris": Counter(), "juris_sessions": Counter(),
        "contracts_acc": Counter(), "contracts_done": Counter(), "contracts_failed": Counter(),
        "injuries": Counter(), "medbed_n": 0, "medbed_ship": 0, "medbed_parts": Counter(),
        "crew_jumps": Counter(), "crew_sessions": Counter(),
        "party_acc": 0, "party_secs": 0.0, "party_sessions": 0, "crimestat": 0,
        "haul_scu": 0, "haul_runs": 0, "haul_lost": 0, "haul_max": 0, "haul_sessions": 0,
        "haul_com": Counter(), "haul_dest": Counter(),
        "contracts_cls": Counter(),
        "purchases": 0, "claims": 0, "shops": Counter(),
        # blueprints (4.7+): receipts per name, first/last date, sessions seen in, per month
        "bp_recv": Counter(), "bp_first": {}, "bp_last": {}, "bp_sessions": Counter(),
        "bp_months": Counter(),
        "spend": 0.0, "commodity_spend": 0.0, "commodity_buys": 0,
        "item_spend": Counter(), "item_qty": Counter(),
        "shop_cat": defaultdict(Counter), "buy_cat": Counter(),
        "combat": {"pu": _mk_combat(), "ac": _mk_combat()},
        "first": None, "last": None, "build": None, "build_at": None,
        "limited_sessions": 0, "limited_seconds": 0.0,
        # machine profile / stability
        "rig_events": [],              # (date, rig) per session, for the spec timeline
        "perf": [],                    # (date, cpu_index, gpu_index) launch benchmarks
        "outcomes": Counter(),         # clean | backend | crash | died | other | open
        "crashes": [],                 # (date, crash dict) — SC's own post-mortems
        "play": [],                    # (local start datetime, seconds) per session
        "digests": Counter(),          # crash signature -> times hit
        "fps": [],                     # (date, avg fps, avg ms, hitch %) per session
        "net_events": Counter(),       # non-benign disconnect codes
        "boots": [],                   # local-time stamps of drops to the main menu
        "boot_sessions": 0,            # sessions that suffered at least one
        "softs": [],                   # local-time stamps of lost-player episodes
        "soft_sessions": 0,
        # servers: joins per region, sessions per region, distinct shards, hops
        "regions": Counter(), "region_sessions": Counter(), "shards": set(),
        "server_joins": 0, "join_sessions": 0, "hops": 0, "hop_sessions": 0,
        "region_last": None, "region_last_at": None,
        # gear lost on death: items per death, and what they were
        "gl_sizes": [], "gl_cls": Counter(),
        # loading screens: [dest, secs] per screen, hung ones counted apart, the longest
        # PU load as [secs, date, dest], launch-to-login secs per session
        "loads": [], "loads_hung": 0, "load_slowest": None, "login_secs": [],
        # where the hours went: seconds per bucket, "old" holds sessions with no load data
        "split": Counter(),
        # places visited: name -> [system, kind, sessions, first local date]
        "places": {},
        # out of air: episode seconds, those without a helmet, sessions with one, longest
        "air_eps": [], "air_nohelm": 0, "air_sessions": 0, "air_longest": None,
        # ship kills (4.10.3+): victim class -> n for kills and crippled, reasons, player-owned
        # kills, losses, and the seconds played on builds that log the line (the per-hour base)
        "sk_kills": Counter(), "sk_crip": Counter(), "sk_reason": Counter(), "sk_players": 0,
        "sk_lost": [], "sk_sessions": 0, "sk_kill_sessions": 0, "vd_secs": 0,
        # home inventory: [local date, start, inv dict] per session that logged anything
        "inv": [],
        # telemetry recordings matched to these sessions (sc_tlm_stats career accumulator)
        "tlm": sc_tlm_stats.new_acc(),
    }


def _session_deaths(s):
    """Deaths in one session. 5.0 dropped the <[ActorState] Dead> line from Game.log, so a
    5.0+ session with no log deaths takes the telemetry recording's ACTOR_DEAD count."""
    n = s.get("deaths") or 0
    if n:
        return n
    try:
        major = int(str(s.get("patch") or "0").split(".")[0])
    except ValueError:
        major = 0
    t = s.get("_tlm") or {}
    return int(t.get("n_dead") or 0) if major >= 5 else 0


def fold(agg, s):
    if s.get("handle"):
        _KNOWN_HANDLES.add(s["handle"].lower().strip())
    agg["sessions"] += 1
    sc_tlm_stats.fold_tlm(agg["tlm"], s.get("_tlm"), s.get("start"))
    agg["seconds"] += s["dur"]
    agg["longest"] = max(agg["longest"], s["dur"])
    if s.get("srv") is not None:
        agg["srv_seconds"] += s["srv"]
        agg["srv_of"] += s["dur"]
    if s.get("limited"):
        agg["limited_sessions"] += 1
        agg["limited_seconds"] += s["dur"]
    agg["deaths"] += _session_deaths(s)
    agg["collisions"] += s["collisions"]
    agg["qt"] += s["qt"]
    agg["qt_targets"] += s.get("qt_targets", 0)
    agg["hangars"] += s.get("hangars", 0)
    agg["lz_visits"] += s.get("lz_visits", 0)
    agg["hud_n"] += s.get("hud_n", 0)
    _j = s.get("juris") or {}
    agg["juris"].update(_j)
    for k in _j:
        agg["juris_sessions"][k] += 1
    agg["contracts_acc"].update(s.get("contracts_acc") or {})
    agg["contracts_done"].update(s.get("contracts_done") or {})
    agg["contracts_failed"].update(s.get("contracts_failed") or {})
    agg["injuries"].update(s.get("injuries") or {})
    agg["medbed_n"] += s.get("medbed_n", 0)
    agg["medbed_ship"] += s.get("medbed_ship", 0)
    agg["medbed_parts"].update(s.get("medbed_parts") or {})
    _cj = s.get("crew_jumps") or {}
    agg["crew_jumps"].update(_cj)
    for k in _cj:
        agg["crew_sessions"][k] += 1
    agg["party_acc"] += s.get("party_acc", 0)
    agg["party_secs"] += s.get("party_secs", 0) or 0
    if s.get("party_secs"):
        agg["party_sessions"] += 1
    agg["crimestat"] += s.get("crimestat", 0)
    agg["haul_scu"] += s.get("haul_scu", 0)
    agg["haul_runs"] += s.get("haul_runs", 0)
    agg["haul_lost"] += s.get("haul_lost", 0)
    agg["haul_max"] = max(agg["haul_max"], s.get("haul_max", 0))
    if s.get("haul_scu"):
        agg["haul_sessions"] += 1
    agg["haul_com"].update(s.get("haul_com") or {})
    agg["haul_dest"].update(s.get("haul_dest") or {})
    agg["contracts_cls"].update(s.get("contracts_cls") or {})
    agg["fleet_max"] = max(agg["fleet_max"], s["fleet_max"])
    agg["purchases"] += s["purchases"]
    agg["claims"] += s["claims"]
    agg["shops"].update(s["shops"])
    agg["spend"] += s["spend"]
    agg["commodity_spend"] += s["commodity_spend"]
    agg["commodity_buys"] += s["commodity_buys"]
    agg["item_spend"].update(s["item_spend"])
    agg["item_qty"].update(s["item_qty"])
    for shop, cats in s["shop_cat"].items():
        agg["shop_cat"][shop].update(cats)
    agg["buy_cat"].update(s["buy_cat"])
    for v in ("pu", "ac"):
        for key, ctr in s["combat"][v].items():
            agg["combat"][v][key].update(ctr)
    if s["dur"] > 0:
        agg["durations"].append(round(s["dur"] / 60))
    for ship in s["ships"]:
        agg["ships"][ship] += 1
        agg["ship_set"].add(ship)
    agg["ship_events"].update(s.get("ship_events", {}))   # control-token count (≈ flights)
    agg["aboard"].update(s.get("aboard") or {})
    agg["seat"].update(s.get("seat") or {})
    agg["aboard_secs"] += s.get("aboard_secs", 0) or 0
    agg["crew_secs"] += s.get("crew_secs", 0) or 0
    if not has_crew_channel(s.get("patch"), s.get("build")):
        agg["pre_chan"] += 1
    for mid, ctype in s["missions"].items():
        agg["missions"][mid] = ctype          # last completion type wins
    # The build shown for a scope is the one from its most RECENT session. It used to be
    # the numerically largest version string, which broke in 4.10 when CIG rebranded the
    # client's FileVersion from 4.9.188.x to 1.0.191.x — a numeric compare would have
    # pinned "4.9.188" as the latest build for as long as the archive existed.
    b = s.get("build")
    if b:
        st = s.get("start")
        if not agg.get("build") or (st and (agg.get("build_at") is None or st > agg["build_at"])):
            agg["build"] = b
            agg["build_at"] = st or agg.get("build_at")
    agg["weapons"].update(s["weapons"])
    agg["reloads"].update(s.get("reloads", {}))
    agg["repools"] += s.get("repools", 0)
    agg["carried"].update(s.get("carried", {}))
    agg["loot_boxes"].update(s.get("loot_boxes", {}))
    agg["transfers"] += s.get("transfers", 0)
    agg["corpse_loots"] += s.get("corpse_loots", 0)
    agg["contracts"].update(s["contracts"])
    agg["death_ships"].update(s["death_ships"])
    agg["outcomes"][s.get("outcome") or "unknown"] += 1
    _d = s["start"].date().isoformat() if s.get("start") else None
    if s.get("start"):
        agg["play"].append((s["start"], s["dur"]))
    if s.get("rig"):
        agg["rig_events"].append((_d, s["rig"]))
    if s.get("perf"):
        agg["perf"].append((_d, s["perf"][0], s["perf"][1]))
    if s.get("crash"):
        agg["crashes"].append((_d, s["crash"]))
        if s["crash"].get("digest"):
            agg["digests"][s["crash"]["digest"]] += 1
    _p = s.get("prof") or {}
    _wf = _p.get("WholeFrame") or _p.get("MainThread")
    if _wf and _wf[0]:
        # the final bucket is frames slower than 50 ms — the ones you actually feel
        hitch = _wf[2][-1] if len(_wf) > 2 and _wf[2] else 0
        agg["fps"].append((_d, _wf[0], _wf[1], hitch))
    _bp = s.get("blueprints") or {}
    if _bp:
        agg["bp_recv"].update(_bp)
        for nm in _bp:
            agg["bp_sessions"][nm] += 1
        if _d:
            for nm in _bp:
                if nm not in agg["bp_first"] or _d < agg["bp_first"][nm]:
                    agg["bp_first"][nm] = _d
                if nm not in agg["bp_last"] or _d > agg["bp_last"][nm]:
                    agg["bp_last"][nm] = _d
            agg["bp_months"][_d[:7]] += sum(_bp.values())
    agg["net_events"].update(s.get("net_events") or {})
    _bt = s.get("boots") or []
    if _bt:
        agg["boots"].extend(_bt)
        agg["boot_sessions"] += 1
    _sf = s.get("softs") or []
    if _sf:
        agg["softs"].extend(_sf)
        agg["soft_sessions"] += 1
    # A hop is joining a DIFFERENT server than the one you were on. Rejoining the same
    # shard after a drop is a reconnect, not a move.
    _sv = s.get("servers") or []
    if _sv:
        agg["join_sessions"] += 1
        agg["server_joins"] += len(_sv)
        _hops = sum(1 for a, b in zip(_sv, _sv[1:]) if a[1] != b[1])
        agg["hops"] += _hops
        if _hops:
            agg["hop_sessions"] += 1
        for reg, shard in _sv:
            agg["regions"][reg] += 1
            agg["shards"].add(shard)
        for reg in {r for r, _sh in _sv}:
            agg["region_sessions"][reg] += 1
        st = s.get("start")
        if st and (agg["region_last_at"] is None or st > agg["region_last_at"]):
            agg["region_last"], agg["region_last_at"] = _sv[-1][0], st
    _gl = s.get("gear_lost")
    if _gl:
        agg["gl_sizes"].extend(_gl.get("sizes") or [])
        agg["gl_cls"].update(_gl.get("cls") or {})
    _pl = {}
    for code in s.get("places") or []:
        name, sysn, kind = place_name(code, s.get("patch"))
        _pl.setdefault(name, (sysn, kind))      # two codes can share a name
    for name, (sysn, kind) in _pl.items():
        row = agg["places"].setdefault(name, [sysn, kind, 0, _d])
        row[2] += 1
        if _d and (not row[3] or _d < row[3]):
            row[3] = _d
    _air = s.get("air")
    if _air:
        agg["air_eps"].extend(_air["eps"])
        agg["air_nohelm"] += _air["nohelm"]
        agg["air_sessions"] += 1
        _top = max(_air["eps"])
        if agg["air_longest"] is None or _top > agg["air_longest"][0]:
            agg["air_longest"] = [_top, _d]
    _inv = s.get("inv")
    if _inv:
        agg["inv"].append([_d, s["start"].isoformat() if s.get("start") else "", _inv])
    if logs_vehicle_kills(s.get("patch"), s.get("build")):
        agg["vd_secs"] += s["dur"]
    _sk = s.get("ship_kills")
    if _sk:
        agg["sk_kills"].update(_sk["kills"])
        agg["sk_crip"].update(_sk["crippled"])
        agg["sk_reason"].update(_sk["by_reason"])
        agg["sk_players"] += _sk["player_ships"]
        agg["sk_lost"].extend(dict(r, date=_d) for r in _sk["lost"])
        agg["sk_sessions"] += 1
        if _sk["kills"]:
            agg["sk_kill_sessions"] += 1
    _ld = s.get("loads") or []
    agg["loads"].extend(_ld)
    agg["loads_hung"] += s.get("loads_hung", 0)
    for dest, secs in _ld:
        slow = agg["load_slowest"]
        if dest in PU_DESTS and (slow is None or secs > slow[0]):
            agg["load_slowest"] = [secs, _d, dest]
    if s.get("login_s") is not None:
        agg["login_secs"].append(s["login_s"])
    # Sessions archived before loading screens were read have no "loads" key at all, and
    # their hours can't be split. They go in one bucket of their own.
    if "loads" not in s:
        agg["split"]["old"] += max(0, s["dur"])
    elif s["dur"] > 0:
        head = (s.get("startup_s") or 0) + (s.get("load_s") or 0) + (s.get("menu_s") or 0)
        agg["split"]["startup"] += s.get("startup_s") or 0
        agg["split"]["loading"] += s.get("load_s") or 0
        agg["split"]["menu"] += s.get("menu_s") or 0
        if has_crew_channel(s.get("patch"), s.get("build")):
            aboard = s.get("aboard_secs") or 0
            agg["split"]["aboard"] += aboard
            agg["split"]["foot"] += max(0, s["dur"] - head - aboard)
        else:
            agg["split"]["unsplit"] += max(0, s["dur"] - head)
    for sys_ in s["systems"]:
        agg["systems"][sys_] += 1
    dt = s["start"]
    if dt:
        d = dt.date().isoformat()
        agg["days"].add(d)
        agg["months"][dt.strftime("%Y-%m")] += s["dur"]
        agg["by_hour"][dt.hour] += 1
        agg["by_dow"][dt.weekday()] += 1
        agg["weekhour"][dt.weekday()][dt.hour] += 1
        for ship in s["ships"]:
            if ship not in agg["ship_first"] or d < agg["ship_first"][ship]:
                agg["ship_first"][ship] = d
            if ship not in agg["ship_last"] or d > agg["ship_last"][ship]:
                agg["ship_last"][ship] = d
        if agg["first"] is None or dt < agg["first"]:
            agg["first"] = dt
        if agg["last"] is None or dt > agg["last"]:
            agg["last"] = dt


#: fields whose change means the MACHINE changed. Deliberately excludes driver and
#: renderer: those are per-session software settings — a player who alternates between
#: the DX11 and Vulkan builds would otherwise generate a "hardware change" every launch.
_RIG_SIG = ("cpu", "gpu", "vram_mb", "ram_mb", "res", "os_build")
#: human labels for those fields, used by the change timeline
_RIG_LABEL = {"cpu": "Processor", "gpu": "Graphics card", "vram_mb": "Video memory",
              "ram_mb": "System memory", "res": "Resolution", "os_build": "Windows build"}


def _rig_summary(events):
    """(latest rig, hardware timeline, renderer split, driver history).

    The timeline names only the fields that actually changed between consecutive
    configurations, so a RAM upgrade reads as a RAM upgrade rather than as a whole
    new machine. Driver versions are tracked per renderer because DirectX and Vulkan
    report entirely different numbering for the same physical driver (32.00.15.9649
    vs 596.36.0.0) — comparing them across APIs would invent upgrades."""
    ev = sorted((e for e in events if e[0]), key=lambda e: e[0])
    if not ev:
        return (events[-1][1] if events else None), [], {}, []
    # Memory sizes are quantised: the driver reports the same 16 GB card as 16047 MB
    # one month and 16045 the next, which is not an upgrade. 256 MB granularity keeps
    # real changes (a new card, another DIMM) while dropping that jitter.
    def sig(r):
        out = []
        for k in _RIG_SIG:
            v = r.get(k)
            out.append(v // 256 if k in ("vram_mb", "ram_mb") and isinstance(v, int) else v)
        return tuple(out)
    changes, prev, seen = [], None, set()
    renderer = Counter()
    drv = {}                              # (api, driver) -> [first, last, sessions]
    for date, r in ev:
        s = sig(r)
        if prev is None:
            prev = s
        elif s != prev:
            diff = [_RIG_LABEL[k] for i, k in enumerate(_RIG_SIG)
                    if s[i] != prev[i] and s[i] is not None and prev[i] is not None]
            # One row per day per kind of change: toggling resolution three times in
            # an evening is one "you changed resolution", not three upgrades.
            if diff and (date, tuple(diff)) not in seen:
                seen.add((date, tuple(diff)))
                changes.append([date, diff,
                                {k: r.get(k) for k in _RIG_SIG if r.get(k) is not None}])
            prev = s
        if r.get("api"):
            renderer[r["api"]] += 1
        if r.get("driver"):
            k = (r.get("api") or "?", r["driver"])
            if k in drv:
                drv[k][1] = date
                drv[k][2] += 1
            else:
                drv[k] = [date, date, 1]
    drivers = sorted(([a, d] + v for (a, d), v in drv.items()), key=lambda x: x[2])
    return ev[-1][1], changes[-12:], dict(renderer), drivers[-14:]


def _perf_summary(perf):
    """Mean/min/max of the launch benchmark. The per-session number is noisy —
    the spread is returned alongside the mean so the UI can show it, rather than
    letting one unlucky launch read as a verdict on the machine."""
    if not perf:
        return None
    cpu = [p[1] for p in perf]
    gpu = [p[2] for p in perf]
    mean = lambda xs: round(sum(xs) / len(xs), 1)
    return {"n": len(perf),
            "cpu": mean(cpu), "cpu_min": round(min(cpu), 1), "cpu_max": round(max(cpu), 1),
            "gpu": mean(gpu), "gpu_min": round(min(gpu), 1), "gpu_max": round(max(gpu), 1)}


CRASH_LOOP_GAP_S = 1800   # same bug again within this long of the last one = a crash loop


def _ship_display_name(cls):
    """Real ship name for a class id, or None. SHIPS.display() would hand back a
    prettified class for an unmatched model; a crash row must not show that as a name."""
    rec = SHIPS.match(cls) if SHIPS.ok else None
    return rec["name"] if rec and rec.get("name") else None


def enrich_crash(crash, ship_name=None):
    """Copy of a crash dict with ship display names added: `ship` from ship_cls, and on
    each last_err item the attach target ("to") or else its own class. Names the game
    gives but the ship index can't resolve are left off, not guessed. Never touches the
    archived dict. `ship_name` is callable(cls) -> str | None."""
    out = dict(crash)
    if not ship_name:
        return out
    nm = ship_name(out["ship_cls"]) if out.get("ship_cls") else None
    if nm:
        out["ship"] = nm
    if out.get("last_err"):
        errs = []
        for e in out["last_err"]:
            e = dict(e)
            nm = next((n for n in (ship_name(e[k]) for k in ("to", "cls") if e.get(k)) if n), None)
            if nm:
                e["ship"] = nm
            errs.append(e)
        out["last_err"] = errs
    return out


def group_crash_rows(crashes, ship_name=None):
    """Rows for the crash list, newest first. `crashes` is [(date, crash)]. The same
    bug (full digest) crashing again within CRASH_LOOP_GAP_S of its previous crash is
    one crash loop: one row carrying the earliest crash's fields plus `loop`, every
    crash's `at` oldest to newest. A crash with no digest or no `at` can't be matched,
    so it always stands alone. Rows sort by the loop's latest crash."""
    seen, first = Counter(), {}
    for d, c in crashes:
        dg = c.get("digest")
        if dg:
            seen[dg] += 1
            if d and (dg not in first or d < first[dg]):
                first[dg] = d
    groups, open_loop = [], {}   # open_loop: digest -> its latest group
    for d, c in sorted(crashes, key=lambda x: x[1].get("at") or x[0] or ""):
        dg, at = c.get("digest"), c.get("at")
        g = open_loop.get(dg) if dg and at else None
        if g is not None:
            gap = (datetime.fromisoformat(at) - datetime.fromisoformat(g["ats"][-1])).total_seconds()
            if gap <= CRASH_LOOP_GAP_S:
                g["ats"].append(at)
                continue
        g = {"d": d, "c": c, "ats": [at] if at else []}
        groups.append(g)
        if dg and at:
            open_loop[dg] = g
    rows = []
    for g in groups:
        c = enrich_crash(g["c"], ship_name)
        dg = c.get("digest")
        row = {"at": c.get("at"), "date": g["d"],
               "exception": c.get("exception") or "UNKNOWN", "digest": dg,
               "ws_mb": c.get("ws_mb"), "free_mb": c.get("free_mb"), "gpu_msg": c.get("gpu_msg"),
               "phase": c.get("phase"), "into_s": c.get("into_s"), "where": c.get("where"),
               "ship": c.get("ship"), "last_err": c.get("last_err") or None,
               "seen": seen[dg] if dg else 1, "first": first.get(dg),
               "loop": g["ats"] if len(g["ats"]) > 1 else None}
        rows.append((g["ats"][-1] if g["ats"] else g["d"] or "",
                     {k: v for k, v in row.items() if v is not None}))
    rows.sort(key=lambda r: r[0], reverse=True)
    return [r for _, r in rows]


def crash_breakdown(crashes, play, quiet_hours=50):
    """Crashes split into the ones the player can fix and the ones that are Star
    Citizen's. `crashes` is [(date, crash)], `play` is [(session start, seconds)].
    A "yours" type is quiet once `quiet_hours` of play started after its last crash;
    a crash with no `at` counts from midnight of its date. Game bugs report how many
    distinct digests they spread over and the most repeated one. None without crashes."""
    if not crashes:
        return None
    by = {}   # exception -> [n, latest datetime or None, latest date string, digest counts]
    for d, c in crashes:
        exc = c.get("exception") or "UNKNOWN"
        at = c.get("at")
        when = datetime.fromisoformat(at) if at else (datetime.fromisoformat(d) if d else None)
        day = at[:10] if at else d
        e = by.setdefault(exc, [0, None, None, Counter()])
        e[0] += 1
        if when and (e[1] is None or when > e[1]):
            e[1], e[2] = when, day
        if c.get("digest"):
            e[3][c["digest"]] += 1

    def quiet(since):
        return since is not None and sum(dur for st, dur in play if st > since) >= quiet_hours * 3600

    yours, game = [], []
    for exc, (n, when, day, dgs) in by.items():
        if CRASH_KIND.get(exc, (None, False))[1]:
            yours.append({"exc": exc, "n": n, "last": day, "quiet": quiet(when), "_when": when})
        else:
            top = dgs.most_common(1)
            game.append({"exc": exc, "n": n, "distinct": len(dgs),
                         "worst": [top[0][0][:8], top[0][1]] if top and top[0][1] > 1 else None})
    yours.sort(key=lambda y: -y["n"])
    game.sort(key=lambda g: -g["n"])
    whens = [y["_when"] for y in yours if y["_when"]]
    latest = max(whens) if whens else None
    last_day = max((y["last"] for y in yours if y["last"]), default=None)
    for y in yours:
        del y["_when"]
    return {"yours": yours, "game": game,
            "yours_n": sum(y["n"] for y in yours), "game_n": sum(g["n"] for g in game),
            "yours_last": last_day, "yours_quiet": quiet(latest)}


def _episode_summary(stamps, sessions_hit, agg):
    """Count, rate and trend for a list of local-time event stamps (menu drops, lost
    players). Rate per 10 hours played, not a raw count: a heavy month would otherwise
    always look worse than a light one. Months are the player's own, from the stamps."""
    stamps = sorted(stamps)
    if not stamps:
        return None
    by_month = Counter(b[:7] for b in stamps)
    hrs_month = {k: v / 3600.0 for k, v in agg["months"].items()}
    # months with too little play are dropped: one event in 40 minutes reads as a
    # catastrophic rate and says nothing. Quiet months stay in at 0, on purpose —
    # that is how you see when this started.
    trend = [[k, round(by_month.get(k, 0) / h * 10, 2), by_month.get(k, 0), round(h, 1)]
             for k, h in sorted(hrs_month.items()) if h >= 5]
    hours = agg["seconds"] / 3600.0
    return {
        "n": len(stamps),
        "sessions": sessions_hit,
        "session_pct": round(sessions_hit / agg["sessions"] * 100, 1) if agg["sessions"] else 0,
        "per10h": round(len(stamps) / hours * 10, 2) if hours >= 1 else None,
        "last": stamps[-1],
        "recent": stamps[-8:][::-1],
        "trend": trend[-14:],
    }


def region_label(code):
    return REGION_NAMES.get(code) or (code or "?").upper()


def _server_summary(agg):
    """Regions you played on and how often you changed server mid-session. Regions are
    merged by name, so a second US-East zone letter doesn't split the bar."""
    if not agg["server_joins"]:
        return None
    joins, sess = Counter(), Counter()
    for code, n in agg["regions"].items():
        joins[region_label(code)] += n
    for code, n in agg["region_sessions"].items():
        sess[region_label(code)] += n
    js = agg["join_sessions"]
    return {
        "joins": agg["server_joins"],
        "sessions": js,
        "shards": len(agg["shards"]),
        "hops": agg["hops"],
        "hop_sessions": agg["hop_sessions"],
        "hop_pct": round(100 * agg["hop_sessions"] / js, 1) if js else 0,
        "regions": [[k, n, sess[k]] for k, n in joins.most_common()],
        "last": region_label(agg["region_last"]) if agg["region_last"] else None,
    }


def _median(vals):
    v = sorted(vals)
    n = len(v)
    return v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2


def _loading_summary(agg):
    """Loading-screen times: the PU loads (Stanton, Pyro, Nyx) as the headline, every
    destination for the split, plus launch to login. None when no screen was logged."""
    loads = agg["loads"]
    if not loads:
        return None
    pu = sorted(secs for dest, secs in loads if dest in PU_DESTS)
    by = defaultdict(list)
    for dest, secs in loads:
        by[dest].append(secs)
    by_dest = [[d, len(by[d]), round(_median(by[d]), 1)]
               for d in (*PU_DESTS, "Arena Commander") if d in by]
    by_dest.sort(key=lambda r: -r[1])
    slow = agg["load_slowest"]
    return {
        "n": len(pu),
        "median": round(_median(pu), 1) if pu else None,
        "p90": round(pu[math.ceil(0.9 * len(pu)) - 1], 1) if pu else None,
        "slowest": [round(slow[0], 1), slow[1], slow[2]] if slow else None,
        "total_s": round(sum(secs for _d, secs in loads)),
        "by_dest": by_dest,
        "login_med": round(_median(agg["login_secs"]), 1) if agg["login_secs"] else None,
        "login_n": len(agg["login_secs"]),
        "hung": agg["loads_hung"],
    }


INV_PART_DAYS = 7        # a reading is judged against the week either side of it
INV_SERIES = 80          # sessions in the per-session chart


def _inv_when(st):
    try:
        return datetime.fromisoformat(st[:19]) if st else None
    except ValueError:
        return None


def inv_partial_flags(reads):
    """reads: [(datetime or None, used)] in time order -> [bool], True for a partial load.

    The game logs an inventory's used capacity only when you move an item, and only what
    the client has loaded by then. Some sessions load part of it, so the reading dips far
    below the real figure. A reading is partial when the highest reading in the week before
    it and the highest in the week after are both at least twice as big. A reading with
    nothing in the week after is judged on the reading just before it. A real clear-out
    stays low afterwards and isn't flagged."""
    w = timedelta(days=INV_PART_DAYS)
    out = []
    for i, (t, u) in enumerate(reads):
        if t is None:
            out.append(False)
            continue
        prior = [x for tt, x in reads[:i] if tt and timedelta(0) <= t - tt <= w]
        after = [x for tt, x in reads[i + 1:] if tt and timedelta(0) <= tt - t <= w]
        before = (max(prior) if after else prior[-1]) if prior else 0
        out.append(before > 0 and before >= 2 * u and (not after or max(after) >= 2 * u))
    return out


def _inventory_summary(agg):
    """The home inventory: the location read in the most sessions. A session's figure is
    its maximum reading, since an inventory dips while its pages load. Sessions that
    loaded only part of it are flagged and skipped for the headline. None when no
    session logged an inventory line."""
    rows = sorted(agg["inv"], key=lambda r: r[1])
    if not rows:
        return None
    seen, codes, reads = Counter(), defaultdict(Counter), defaultdict(list)
    for d, st, inv in rows:
        for loc, (used, cap, code) in inv["locs"].items():
            if cap > 0:
                seen[loc] += 1
                reads[loc].append((_inv_when(st), d, used, cap))
                if code:
                    codes[loc][code] += 1

    def label(loc):
        return place_name(codes[loc].most_common(1)[0][0])[0] if codes.get(loc) else "Unnamed location"

    home = home_loc = None
    if seen:
        loc = home_loc = max(seen, key=lambda k: (seen[k], reads[k][-1][1] or "", k))
        rs = reads[loc]
        part = inv_partial_flags([(t, u) for t, _d, u, _c in rs])
        full = [r for r, p in zip(rs, part) if not p] or rs
        _t, d, used, cap = full[-1]
        last = rs[-1]
        latest = ({"used": round(last[2] / 1e6), "pct": round(100 * last[2] / last[3], 1), "date": last[1]}
                  if part[-1] else None)
        months = {}
        for (_t, rd, u, c), p in zip(rs, part):
            if rd and not p:
                ym = rd[:7]
                months[ym] = max(months.get(ym, 0), 100 * u / c)
        series = [[rd, round(100 * u / c, 1), round(u / 1e6), 1 if p else 0]
                  for (_t, rd, u, c), p in zip(rs, part)][-INV_SERIES:]
        flagged = [r[1] for r, p in zip(rs, part) if p]
        ok = fail = 0
        for _d, _st, inv in rows:
            tally = inv["sorts"].get(loc)
            if tally:
                ok += tally[0]
                fail += tally[1]
        home = {"name": label(loc), "used": round(used / 1e6), "cap": round(cap / 1e6),
                "pct": round(100 * used / cap, 1), "date": d, "sessions": seen[loc],
                "latest": latest, "partial": [len(flagged), len(rs), flagged[-1] if flagged else None],
                "months": [[k, round(v, 1)] for k, v in sorted(months.items())],
                "series": series, "sorts": [ok, fail]}
    req = None
    for d, _st, inv in reversed(rows):
        if inv["budget"]:
            size = max(b[0] for b in inv["budget"])
            req = {"kb": round(size / 1000), "pct": round(100 * size / INV_CAP_BYTES, 1), "date": d}
            break
    hard = [d for d, _st, inv in rows for b in inv["budget"] if b[1]]
    # other places: the highest reading in the week up to the last one, so one partial
    # load doesn't stand for the whole place
    others = []
    for k, rs in reads.items():
        if k == home_loc:
            continue
        t_last = rs[-1][0]
        recent = [r for r in rs if t_last is None or (r[0] and t_last - r[0] <= timedelta(days=INV_PART_DAYS))] or rs[-1:]
        _t, d, u, c = max(recent, key=lambda r: r[2] / r[3])
        others.append([label(k), round(100 * u / c, 1), d])
    others.sort(key=lambda r: (-r[1], r[0]))
    return {"home": home, "req": req, "hard": [len(hard), hard[-1] if hard else None],
            "rewards": sum(inv["rewards"] for _d, _st, inv in rows), "others": others[:5]}


def _places_summary(agg):
    """Distinct places, most visited first. None when no inventory request was logged."""
    rows = [[n, sy, k, c, d] for n, (sy, k, c, d) in agg["places"].items()]
    if not rows:
        return None
    rows.sort(key=lambda r: (-r[3], r[0]))
    kinds = Counter(r[2] for r in rows)
    return {"n": len(rows), "rows": rows, "home": rows[0][0],
            "by_kind": [[k, n] for k, n in sorted(kinds.items(), key=lambda kv: (-kv[1], kv[0]))]}


def _air_summary(agg):
    """Out-of-air episodes, None when there are none in this scope."""
    eps = agg["air_eps"]
    if not eps:
        return None
    return {"n": len(eps), "secs": round(sum(eps)), "median": round(_median(eps), 1),
            "longest": agg["air_longest"],
            "nohelm": agg["air_nohelm"], "sessions": agg["air_sessions"]}


def vehicle_ship_name(cls):
    """Ship name for a <Vehicle Destroyed> class. NPC classes carry a faction suffix that
    starts at a PU or AI token (AEGS_Gladius_PU_AI_CRIM, VNCL_Stinger_AI_Super_Vandull,
    DRAK_Cutlass_Black_PU_Boarding). Everything from that token on comes off, then the model
    is matched by its exact matrix name so Vanguard Harbinger and Sabre Firebird stay
    themselves. A base hull the matrix only lists as variants (ORIG_600i: Touring, Explorer,
    Executive Edition) keeps its plain name rather than picking one. Otherwise falls back to
    the matrix match, then to the class without its maker code."""
    parts = cls.split("_")
    for k in range(2, len(parts)):         # maker and model are never a suffix
        if parts[k].lower() in ("pu", "ai"):
            parts = parts[:k]
            break
    base = "_".join(parts)
    plain = " ".join(parts[1:] or parts)
    if SHIPS.ok:
        want = plain.lower()
        for n, rec in SHIPS.by_name.items():
            if n and n.lower() == want and rec.get("name"):
                return rec["name"]
        toks = want.split()
        fits = [n for n in SHIPS.by_name if n and all(t in n.lower().split() for t in toks)]
        if len(fits) > 1:
            return plain
        nm = _ship_display_name(base)
        if nm:
            return nm
    return plain


def _ship_kills_summary(agg):
    """Ships you destroyed and lost (4.10.3+). {"empty": True} when builds that log the line
    were played but none was about you, None when no such build is in scope."""
    if not agg["sk_sessions"]:
        return {"empty": True} if agg["vd_secs"] else None
    top, crip = Counter(), Counter()
    for cls, n in agg["sk_kills"].items():
        top[vehicle_ship_name(cls)] += n
    for cls, n in agg["sk_crip"].items():
        crip[vehicle_ship_name(cls)] += n
    kills = sum(top.values())
    hours = agg["vd_secs"] / 3600
    lost = []
    for r in reversed(agg["sk_lost"]):
        k = re.sub(r"_\d{6,}$", "", r["killer"])
        if k != r["killer"]:
            k = vehicle_ship_name(k)
        lost.append({"ship": vehicle_ship_name(r["cls"]), "reason": r["reason"],
                     "killer": "" if k.lower() in ("none", "") else k, "date": r.get("date")})
    lost_n = len(lost)
    lost.sort(key=lambda r: r["date"] or "", reverse=True)      # newest first, stable inside a day
    return {"kills": kills, "crippled": sum(crip.values()), "player_ships": agg["sk_players"],
            "per10h": round(kills / hours * 10, 1) if hours >= 1 else None,
            "hours": round(hours, 1), "sessions": agg["sk_kill_sessions"],
            "top": [[k, n] for k, n in sorted(top.items(), key=lambda kv: (-kv[1], kv[0]))[:10]],
            "by_reason": [[k, n] for k, n in sorted(agg["sk_reason"].items(), key=lambda kv: (-kv[1], kv[0]))],
            "lost": lost[:10], "lost_n": lost_n}


def _hours_split(agg):
    """Seconds per bucket: where the logged hours went. None for an empty scope."""
    if not agg["sessions"]:
        return None
    out = {k: round(agg["split"].get(k, 0)) for k in
           ("startup", "loading", "menu", "aboard", "foot", "unsplit", "old")}
    out["total"] = sum(out.values())
    return out


def _gear_category(cls):
    """What kind of thing a lost item was. Order matters: a magazine's class carries
    its gun's name, and an optic carries a size tag."""
    n = cls.lower()
    if n.endswith("_mag") or "_mag_" in n or "rocket" in n or "_ammo" in n or "_battery" in n:
        return "Magazines & ammo"
    if "gren" in n:
        return "Grenades"
    if any(w in n for w in ("optics", "barrel", "ubarrel", "_lasr", "flashlight")):
        return "Weapon attachments"
    if n.startswith("crlf_consumable") or "_vial" in n or "medpen" in n:
        return "Medical"
    if any(w in n for w in ("multitool", "tractor", "medgun", "salvage", "mining", "scanner", "cutter")):
        return "Tools"
    if any(w in n for w in ("helmet", "_core", "_arms", "_legs", "backpack", "undersuit",
                            "armor", "flightsuit", "_torso")):
        return "Armor"
    if sc_names.weapon_display(cls)[1] == "gun":
        return "Weapons"
    return "Other"


def _gear_lost_summary(agg):
    sizes = sorted(agg["gl_sizes"])
    if not sizes:
        return None
    cats, named = Counter(), Counter()
    for cls, n in agg["gl_cls"].items():
        cat = _gear_category(cls)
        cats[cat] += n
        nm = sc_names.weapon_display(cls)[0] if cat == "Weapons" else purchase_display(cls)
        named[nm] += n
    return {
        "n": len(sizes),
        "items": sum(sizes),
        "median": sizes[len(sizes) // 2],
        "max": sizes[-1],
        "weapons": cats.get("Weapons", 0),
        "cats": cats.most_common(),
        "top": named.most_common(10),
    }


def finalize(agg):
    miss = Counter(agg["missions"].values())
    complete = miss.get("Complete", 0)
    fail = miss.get("Fail", 0)
    abandon = miss.get("Abandon", 0)
    total_m = complete + fail + abandon

    # ---- ships: resolve to real names via RSI matrix, merge variants ----
    ship_named = Counter()
    ship_size, ship_role = Counter(), Counter()
    for cls, c in agg["ships"].items():
        if is_ship_junk(cls):
            continue
        name, man, rec = SHIPS.display(cls)
        ship_named[name] += c
        if rec:
            if rec.get("size"):
                ship_size[rec["size"].strip().title()] += c
            if rec.get("focus"):
                ship_role[rec["focus"].strip()] += c
    # first/last date each ship (by name) was flown in this scope
    ship_first_named, ship_last_named = {}, {}
    for cls, d in agg["ship_first"].items():
        if is_ship_junk(cls):
            continue
        nm = SHIPS.display(cls)[0]
        if nm not in ship_first_named or d < ship_first_named[nm]:
            ship_first_named[nm] = d
    for cls, d in agg["ship_last"].items():
        if is_ship_junk(cls):
            continue
        nm = SHIPS.display(cls)[0]
        if nm not in ship_last_named or d > ship_last_named[nm]:
            ship_last_named[nm] = d
    # take-offs (control-token count) per ship name — times you took the pilot seat
    ship_takeoffs = Counter()
    for cls, c in agg["ship_events"].items():
        if is_ship_junk(cls):
            continue
        ship_takeoffs[SHIPS.display(cls)[0]] += c
    # time aboard (crew channel) and in the pilot seat, per ship name. An aboard key is
    # the channel's ship name, or a class (a woke-aboard span, or an unlocalized name).
    def _named(key):
        if not _ship_is_cls(key):
            rec = SHIPS.match_display(key)
            return rec["name"] if rec else key
        return None if is_ship_junk(key) else SHIPS.display(key)[0]
    ship_aboard, ship_seat = Counter(), Counter()
    for src, dst in ((agg["aboard"], ship_aboard), (agg["seat"], ship_seat)):
        for key, secs in src.items():
            nm = _named(key)
            if nm:
                dst[nm] += secs
    # Ranked by time aboard whenever the scope has any. It only exists from 4.5.167
    # (Dec 2025): a scope with older sessions says so, one with none ranks by sessions.
    by_time = sum(ship_aboard.values()) > 0
    order = (sorted(ship_named, key=lambda n: (-ship_aboard.get(n, 0), -ship_named[n]))[:12]
             if by_time else [n for n, _ in ship_named.most_common(12)])
    # most-flown ships: [name, sessions, first_date, last_date, takeoffs, aboard_h, seat_h]
    top_ships = [[n, ship_named[n], ship_first_named.get(n), ship_last_named.get(n),
                  ship_takeoffs.get(n, 0),
                  round(ship_aboard.get(n, 0) / 3600, 1), round(ship_seat.get(n, 0) / 3600, 1)]
                 for n in order]

    # ---- weapons: resolve names, drop noise, merge variants, split gun/tool ----
    gun_named, tool_named = Counter(), Counter()
    gun_meta = {}
    for cls, c in agg["weapons"].items():
        if sc_names.is_noise(cls):
            continue
        name, kind = sc_names.weapon_display(cls)
        if kind is None:          # armour / attachment / cosmetic / melee — not rankable
            continue
        if kind == "tool":
            tool_named[name] += c
        else:
            gun_named[name] += c
            if name not in gun_meta:
                man = sc_names.weapon_maker_code(cls).upper()
                g = sc_names.ITEMS.gun(cls) if sc_names.ITEMS is not None else None
                gun_meta[name] = list(sc_names.gun_class_labels(cls, name)) + [man, (g or ["", "", ""])[2] or ""]
    # reloads (from AmmoRepool) & carry (stowed/holstered) resolved to gun names,
    # reusing the same display resolver so they line up with the drawn-weapon names.
    def _resolve_guns(src):
        out = Counter()
        for cls, c in src.items():
            if sc_names.is_noise(cls):
                continue
            name, kind = sc_names.weapon_display(cls)
            if kind == "gun":
                out[name] += c
        return out
    gun_reloads = _resolve_guns(agg["reloads"])
    gun_carried = _resolve_guns(agg["carried"])
    guns = gun_named.most_common(12)
    tools = tool_named.most_common(8)
    top_w = [[n, c, False] for n, c in guns] + [[n, c, True] for n, c in tools]

    # ---- mission types (from contract-name keywords) ----
    mtypes = Counter()
    for root, c in agg["contracts"].items():
        mtypes[mission_type(root)] += c
    # ---- death ships resolved to names ----
    dship = Counter()
    for cls, c in agg["death_ships"].items():
        dship[SHIPS.display(cls)[0]] += c
    # ---- session-length distribution buckets (minutes) ----
    buckets = [("<15m", 0, 15), ("15-30m", 15, 30), ("30-60m", 30, 60),
               ("1-2h", 60, 120), ("2-4h", 120, 240), ("4h+", 240, 99999)]
    dist = [0] * len(buckets)
    for d in agg["durations"]:
        for i, (_, lo, hi) in enumerate(buckets):
            if lo <= d < hi:
                dist[i] += 1
                break
    deaths = agg["deaths"]
    coll = agg["collisions"]

    # ---- combat (pre-2026 only), split by venue (PU vs Arena Commander) ----
    def _venue_combat(C):
        lc = C["lc"]

        def _mode(kind):
            kp, kv = lc[kind + "_kill_pvp"], lc[kind + "_kill_pve"]
            dp, dv = lc[kind + "_death_pvp"], lc[kind + "_death_pve"]
            kills, deaths = kp + kv, dp + dv
            return {
                "kill_pvp": kp, "kill_pve": kv, "kills": kills,
                "death_pvp": dp, "death_pve": dv, "deaths": deaths,
                "kd": round(kills / deaths, 2) if deaths else (float(kills) if kills else 0),
                "pvp_kd": round(kp / dp, 2) if dp else float(kp or 0),
            }
        return {
            "has_data": sum(lc.values()) > 0,
            "ship": _mode("ship"), "fps": _mode("fps"),
            "suicide": lc["suicide"], "veh_kills": lc["veh_kills"],
            "ram_kills": lc["ram_kill_pvp"] + lc["ram_kill_pve"],
            "ram_kill_pvp": lc["ram_kill_pvp"],
            "top_ram_ships": C["ram"].most_common(8),
            "top_weapons_ship": _merge_named(C["wpn_ship"], legacy_wpn_name).most_common(10),
            "top_weapons_fps": _merge_named(C["wpn_fps"], legacy_wpn_name).most_common(10),
            "top_killed": C["killed"].most_common(10),
            "top_killedby": C["killedby"].most_common(10),
        }

    legacy = {
        "pu": _venue_combat(agg["combat"]["pu"]),
        "ac": _venue_combat(agg["combat"]["ac"]),
    }
    shops_named = Counter()
    for s, c in agg["shops"].items():
        shops_named[_pretty_shop(s, agg["shop_cat"].get(s))] += c
    # ---- purchased items: resolve class -> name, keep spend + qty ----
    item_spend_named = Counter()
    item_qty_named = Counter()
    for cls, amt in agg["item_spend"].items():
        nm = purchase_display(cls)
        item_spend_named[nm] += amt
        item_qty_named[nm] += agg["item_qty"][cls]
    # ---- blueprints (4.7+): one row per distinct name, newest first ----
    # Two logged spellings of one blueprint (a language pack changing format between
    # versions) merge into one row once they resolve to the same catalogue entry.
    bp_merged = {}
    for nm, n in agg["bp_recv"].items():
        display, cat, kind, key, cls, alias = blueprint_info(nm)
        k = key or display.lower()
        row = bp_merged.get(k)
        first = agg["bp_first"].get(nm)
        if row is None:
            bp_merged[k] = [display, cat, kind, first, n, agg["bp_sessions"].get(nm, 0), key, alias]
        else:
            row[3] = min(x for x in (row[3], first) if x) if (row[3] or first) else None
            row[4] += n
            row[5] += agg["bp_sessions"].get(nm, 0)
            if alias and alias not in row[7]:
                row[7] = (row[7] + " / " + alias) if row[7] else alias
    bp_rows = list(bp_merged.values())
    bp_rows.sort(key=lambda r: (r[3] or "", r[0].lower()), reverse=True)
    bp_cats = Counter(r[1] for r in bp_rows).most_common()
    bp_firsts = [r[3] for r in bp_rows if r[3]]
    top_items = [[n, round(item_spend_named[n]), item_qty_named[n]]
                 for n, _ in item_spend_named.most_common(12)]
    # purchase categories: keep the top 8 named buckets, roll the rest into "Other"
    _bc = agg["buy_cat"].most_common()
    _bc_top = [[n, c] for n, c in _bc if n != "Other"][:8]
    _bc_keep = {n for n, _ in _bc_top}
    _bc_other = sum(c for n, c in _bc if n not in _bc_keep)
    buy_cats = _bc_top + ([["Other", _bc_other]] if _bc_other else [])
    # ---- machine profile & stability ----
    rig_now, rig_changes, renderer, drivers = _rig_summary(agg["rig_events"])
    oc = agg["outcomes"]
    # Only sessions we actually know the ending of are rated.
    #  'open'    = the log the game is still writing; it has no ending yet.
    #  'unknown' = archived by a CSR older than this parser AND its source log is
    #              gone from disk, so it can never be re-read. Counting either as
    #              good or bad would quietly bias the stability figure, so both stay
    #              out of the denominator and are reported separately instead.
    rated = (oc.get("clean", 0) + oc.get("backend", 0) + oc.get("crash", 0)
             + oc.get("died", 0) + oc.get("other", 0))
    rough = oc.get("crash", 0) + oc.get("backend", 0) + oc.get("died", 0)
    # ---- crashes ----
    crashes = sorted((c for c in agg["crashes"] if c[0]), key=lambda c: c[0])
    last_crash = None
    if crashes:
        d, c = crashes[-1]
        last_crash = enrich_crash(c, _ship_display_name)
        last_crash["date"] = d
        dg = c.get("digest")
        last_crash["seen"] = agg["digests"].get(dg, 1) if dg else 1
    causes = Counter(c.get("exception") or "UNKNOWN" for _, c in agg["crashes"])
    # Every crash, newest first, for the paged history; repeats of one bug fold into a
    # loop row. Only the fields the list shows — the full post-mortem would multiply the
    # page size for data nothing reads.
    crash_list = group_crash_rows(crashes, _ship_display_name)
    fpsrows = [f for f in agg["fps"] if f[0]]
    fps_sum = None
    if fpsrows:
        vals = [f[1] for f in fpsrows]
        ms = [f[2] for f in fpsrows]
        hh = [f[3] for f in fpsrows]
        srt = sorted(vals)
        fps_sum = {"n": len(vals),
                   "avg": round(sum(vals) / len(vals), 1),
                   "median": round(srt[len(srt) // 2], 1),
                   "min": round(min(vals), 1), "max": round(max(vals), 1),
                   "ms": round(sum(ms) / len(ms), 1),
                   "hitch": round(sum(hh) / len(hh), 2)}
    # ---- dropped to the main menu / lost your player ----
    boot_sum = _episode_summary(agg["boots"], agg["boot_sessions"], agg)
    soft_sum = _episode_summary(agg["softs"], agg["soft_sessions"], agg)
    return {
        "tlm": sc_tlm_stats.finalize_tlm(agg["tlm"], agg["sessions"]),
        "boots": boot_sum,
        "soft": soft_sum,
        "servers": _server_summary(agg),
        "loading": _loading_summary(agg),
        "hours_split": _hours_split(agg),
        "places": _places_summary(agg),
        "inventory": _inventory_summary(agg),
        "air": _air_summary(agg),
        "ship_kills": _ship_kills_summary(agg),
        "gear_lost": _gear_lost_summary(agg),
        "gun_meta": gun_meta,
        "legacy": legacy,
        "shops": shops_named.most_common(10),
        "buy_cats": buy_cats,
        "sessions": agg["sessions"],
        "hours": round(agg["seconds"] / 3600, 1),
        # time on a server, from the sessions whose logs CSR read with this parser
        "srv_hours": round(agg["srv_seconds"] / 3600, 1),
        "srv_of_hours": round(agg["srv_of"] / 3600, 1),
        "limited_sessions": agg["limited_sessions"],
        "limited_hours": round(agg["limited_seconds"] / 3600, 1),
        "avg_min": round(agg["seconds"] / agg["sessions"] / 60) if agg["sessions"] else 0,
        "longest_h": round(agg["longest"] / 3600, 1),
        "active_days": len(agg["days"]),
        "streak": longest_streak(agg["days"]),
        "deaths": deaths,
        "death_causes": {"collision": coll, "other": max(0, deaths - coll)},
        "death_ships": dship.most_common(8),
        "qt": agg["qt"],
        # Star Citizen only began writing a player-attributable quantum-jump event
        # ("Player Selected Quantum Target - Local") in 4.4. Older builds log a
        # <Create Travel Envelope> error instead, but that fires for EVERY ship in the
        # area — including other players' — so it can't be counted as yours. A scope
        # with no jumps at all therefore means "not recorded", shown as N/A not 0.
        "qt_known": agg["qt"] > 0,
        "qt_targets": agg["qt_targets"],
        # ---- HUD-notification metrics (logged from 4.5) ----
        "hud_known": agg["hud_n"] > 0,
        "hangars": agg["hangars"],
        "lz_visits": agg["lz_visits"],
        "juris": [[k, agg["juris_sessions"][k], agg["juris"][k]]
                  for k, _ in agg["juris_sessions"].most_common()],
        "contracts_named": [[n, c, agg["contracts_done"].get(n, 0), agg["contracts_failed"].get(n, 0)]
                            for n, c in agg["contracts_acc"].most_common(14)],
        "contracts_named_total": sum(agg["contracts_acc"].values()),
        # injuries (HUD, 4.4+) and med-bed surgeries (client event, every patch)
        "injuries": [[*k.split("|"), n] for k, n in agg["injuries"].most_common()],
        "injuries_total": sum(agg["injuries"].values()),
        "injuries_severe": sum(n for k, n in agg["injuries"].items() if k.split("|")[0] in ("Severe", "Critical")),
        "injury_parts": _sum_parts(agg["injuries"]),
        "medbed": {"n": agg["medbed_n"], "ship": agg["medbed_ship"],
                   "parts": [[_part_label(k), n] for k, n in agg["medbed_parts"].most_common()]},
        # crew jumps + party time (4.4+) and CrimeStat rises
        "crew_jumps_total": sum(agg["crew_jumps"].values()),
        "crew_pilots": [[k, agg["crew_sessions"][k], agg["crew_jumps"][k]]
                        for k, _ in agg["crew_sessions"].most_common(12)],
        "party": {"accepts": agg["party_acc"], "hours": round(agg["party_secs"] / 3600, 1),
                  "sessions": agg["party_sessions"]},
        "crimestat": agg["crimestat"],
        # cargo hauling: SCU on delivery objectives of contracts that completed (4.5+)
        "haul": {"scu": agg["haul_scu"], "runs": agg["haul_runs"], "lost": agg["haul_lost"],
                 "max": agg["haul_max"], "sessions": agg["haul_sessions"],
                 "com": agg["haul_com"].most_common(10), "dest": agg["haul_dest"].most_common(10)},
        # reputation floors + matched completions, for the blueprint planner
        **_rep_payload(agg["contracts_cls"]),
        "fleet_max": agg["fleet_max"],
        "purchases": agg["purchases"],
        "spend": round(agg["spend"]),
        "commodity_spend": round(agg["commodity_spend"]),
        "commodity_buys": agg["commodity_buys"],
        "item_spend": round(agg["spend"] - agg["commodity_spend"]),
        "top_items": top_items,
        "claims": agg["claims"],
        "blueprints": bp_rows,
        "bp_unique": len(bp_rows),
        "bp_receipts": sum(agg["bp_recv"].values()),
        "bp_repeats": sum(1 for r in bp_rows if r[4] > 1),
        "bp_cats": bp_cats,
        "bp_months": sorted(agg["bp_months"].items()),
        "bp_since": min(bp_firsts) if bp_firsts else None,
        "ships_unique": len(agg["ship_set"]),
        "ships_top": top_ships,
        "ships_rank": "time" if by_time else "sessions",
        "ships_since": "Dec 2025" if by_time and agg["pre_chan"] else None,
        "ships_flown_total": sum(agg["ships"].values()),
        "takeoffs_total": sum(agg["ship_events"].values()),
        "aboard_hours": round(agg["aboard_secs"] / 3600, 1),
        "crew_hours": round(agg["crew_secs"] / 3600, 1),
        "ship_size": ship_size.most_common(),
        "ship_role": ship_role.most_common(8),
        "weapons_top": top_w,
        "guns_distinct": len(gun_named),
        "tools_distinct": len(tool_named),
        "gun_reloads": dict(gun_reloads),
        "gun_carried": dict(gun_carried),
        "reloads_total": sum(gun_reloads.values()),
        "repools_total": agg["repools"],
        "carried_total": sum(gun_carried.values()),
        "drawn_total": sum(gun_named.values()),
        "loot_boxes": dict(agg["loot_boxes"]),
        "containers_looted": sum(agg["loot_boxes"].values()),
        "transfers": agg["transfers"],
        "corpse_loots": agg["corpse_loots"],
        "missions": {"complete": complete, "fail": fail, "abandon": abandon,
                     "total": total_m,
                     "rate": round(100 * complete / total_m) if total_m else 0},
        "mission_types": mtypes.most_common(10),
        "systems": agg["systems"].most_common(10),
        "months": dict(agg["months"]),
        "by_hour": agg["by_hour"],
        "by_dow": agg["by_dow"],
        "weekhour": agg["weekhour"],
        "session_dist": [[buckets[i][0], dist[i]] for i in range(len(buckets))],
        "first": agg["first"].date().isoformat() if agg["first"] else None,
        "last": agg["last"].date().isoformat() if agg["last"] else None,
        "build": agg.get("build"),
        # ---- System & Stability ----
        "rig": rig_now,
        "rig_changes": rig_changes,
        "renderer": renderer,
        "drivers": drivers,
        "perf_index": _perf_summary(agg["perf"]),
        "outcomes": {"clean": oc.get("clean", 0), "backend": oc.get("backend", 0),
                     "crash": oc.get("crash", 0), "died": oc.get("died", 0),
                     "other": oc.get("other", 0),
                     "open": oc.get("open", 0), "unknown": oc.get("unknown", 0)},
        "last_crash": last_crash,
        "crash_causes": causes.most_common(),
        "crash_list": crash_list,
        "crash_breakdown": crash_breakdown(agg["crashes"], agg["play"]),
        "crash_repeats": [[d, n] for d, n in agg["digests"].most_common(5) if n > 1],
        "fps": fps_sum,
        "net_events": dict(agg["net_events"]),
        "outcomes_rated": rated,
        "rough_pct": round(100 * rough / rated, 1) if rated else 0,
    }


# mission-type keyword map (matched against contract-name roots)
_MTYPE_RULES = (
    ("killship", "Combat"), ("eliminate", "Combat"), ("bounty", "Bounty"),
    ("combat", "Combat"), ("gauntlet", "Combat"), ("defen", "Combat"),
    ("enforcement", "Bounty"), ("mercenary", "Combat"),
    ("shipmining", "Mining"), ("fpsmine", "Mining"), ("mining", "Mining"),
    ("salvage", "Salvage"), ("delivery", "Delivery"), ("cargo", "Hauling"),
    ("haul", "Hauling"), ("transport", "Delivery"), ("courier", "Delivery"),
    ("investigat", "Investigation"), ("discovery", "Exploration"),
    ("scan", "Exploration"), ("rescue", "Medical / Rescue"), ("medical", "Medical / Rescue"),
    ("repair", "Repair"), ("refuel", "Refuel"), ("pilotschool", "Training"),
    ("tutorial", "Training"), ("intro", "Training"), ("racing", "Racing"),
    ("shubin", "Mining"), ("reclaimer", "Salvage"), ("fps", "FPS / Ground"),
)


def mission_type(root):
    r = root.lower()
    for key, label in _MTYPE_RULES:
        if key in r:
            return label
    return "Other"


def longest_streak(days):
    if not days:
        return 0
    ds = sorted(datetime.strptime(d, "%Y-%m-%d").date() for d in days)
    best = run = 1
    for i in range(1, len(ds)):
        if (ds[i] - ds[i - 1]).days == 1:
            run += 1
            best = max(best, run)
        elif ds[i] != ds[i - 1]:
            run = 1
    return best


UNKNOWN_PATCH = "unknown"


def _ver_tuple(v):
    """'1.0.172.14271' -> (1,0,172,14271) so builds compare numerically."""
    out = []
    for part in str(v or "").split("."):
        out.append(int(part) if part.isdigit() else 0)
    return tuple(out)


def patch_key(k):
    """Numbered patches first, in version order; named feature branches after them
    (alphabetical); the unlabelled catch-all last."""
    try:
        a, b = k.split(".")[:2]
        return (0, int(a), int(b), "")
    except (ValueError, AttributeError):
        return (2, 0, 0, "") if k == UNKNOWN_PATCH else (1, 0, 0, str(k))


# Persistent-universe wipes: the patch that reset everyone's progress. CSR opens on the
# stats since the latest one, and keeps the ones before it as their own scope.
WIPES = ["4.8"]


def _ver_at_least(patch, wipe):
    """True/False for a numbered patch against a wipe's version, None when the patch has
    no number (a feature preview, an unversioned build)."""
    try:
        a = tuple(int(x) for x in str(patch).split(".")[:2])
        b = tuple(int(x) for x in str(wipe).split(".")[:2])
    except ValueError:
        return None
    return a >= b if len(a) == 2 else None


def split_by_wipe(sessions, wipe):
    """(after, before) lists of sessions. Numbered patches go by version. A session
    without one goes by date, against the first session on the wipe patch or later.
    Both lists come back empty when nothing was played on or after the wipe."""
    starts = [s["start"] for s in sessions if s.get("start") and _ver_at_least(s.get("patch"), wipe)]
    if not starts:
        return [], []
    w0 = min(starts)
    after, before = [], []
    for s in sessions:
        v = _ver_at_least(s.get("patch"), wipe)
        if v is None:
            v = bool(s.get("start") and s["start"] >= w0)
        (after if v else before).append(s)
    return after, before


def _rep_since_wipe(sessions):
    """rep_floor from the contracts completed since the latest wipe: 4.8 took all reputation.
    Blueprints stayed, so everything else in the career keeps counting from the start."""
    since = split_by_wipe(sessions, WIPES[-1])[0] if WIPES else sessions
    now = split_by_wipe(since, sc_rep.SCALE)[0]
    new = {id(s) for s in now}
    done, before = Counter(), Counter()
    for s in since:
        (done if id(s) in new else before).update(s.get("contracts_cls") or {})
    return _rep_payload(done, before)["rep_floor"]


def build_eras(sessions):
    """{'since-4.8': stats, 'pre-4.8': stats} for the latest wipe. Empty when there was
    no play before it (then the career is the same thing) or none after it."""
    wipe = WIPES[-1] if WIPES else None
    if not wipe:
        return {}
    after, before = split_by_wipe(sessions, wipe)
    if not after or not before:
        return {}
    eras = {}
    for key, part in ((f"since-{wipe}", after), (f"pre-{wipe}", before)):
        agg = blank_patch()
        for s in part:
            fold(agg, s)
        eras[key] = finalize(agg)
    return eras


def build_account(sessions, handle, fresh_profile=False):
    """Aggregate one account's sessions into {career, patches, eras, showcase, profile...}."""
    per_patch = defaultdict(blank_patch)
    career = blank_patch()
    for s in sessions:
        fold(per_patch[s["patch"] or UNKNOWN_PATCH], s)
        fold(career, s)
    # Keep the catch-all bucket: a session whose build carries no version anywhere still
    # counts toward the career, so dropping it here would make the career exceed the sum
    # of its patches with no visible explanation.
    patches = {k: finalize(v) for k, v in per_patch.items()}
    # Order by WHEN YOU PLAYED each build, not by version string. Numbered patches
    # release in order so the two agree there, but a Tech-Preview feature branch has
    # no version to sort by — and sorting those after the numbers put 4.10 (last week)
    # before previews from February. Version order is only the tie-breaker.
    order = sorted(patches.keys(),
                   key=lambda k: (patches[k].get("first") or "9999", patch_key(k)))
    career_f = finalize(career)
    career_f["rep_floor"] = _rep_since_wipe(sessions)
    eras = build_eras(sessions)
    prof, orgs = fetch_profile_cached(handle, force=fresh_profile)
    months = sorted({m for k in patches for m in patches[k]["months"]})
    return {
        "career": career_f, "patches": patches, "order": order, "months": months,
        "patch_playtime": [[k, patches[k]["hours"]] for k in order],
        "eras": eras,
        "showcase": build_showcase(career_f, patches, order, eras),
        "profile": prof,
        "orgs": orgs,
    }


def build_channel(sessions, fresh_profile=False):
    """Group one channel's already-scanned sessions by account → dataset."""
    by_acct = defaultdict(list)
    for s in sessions:
        by_acct[s["handle"]].append(s)
    accounts = sorted([h for h in by_acct if h], key=lambda h: -len(by_acct[h]))
    primary = accounts[0] if accounts else "Citizen"
    if accounts and None in by_acct:
        # menu-only sessions (no login) fold into the primary account
        by_acct[primary].extend(by_acct.pop(None))
        accounts.sort(key=lambda h: -len(by_acct[h]))
    elif None in by_acct:
        # never logged in on this channel — keep the sessions under "Citizen"
        by_acct["Citizen"] = by_acct.pop(None)
        accounts, primary = ["Citizen"], "Citizen"

    csub("citizens on record: " + ", ".join(f"{h} ({len(by_acct[h])})" for h in accounts))
    acct = {h: build_account(by_acct[h], h, fresh_profile) for h in accounts}
    return {
        "primary": primary,
        "accounts": [{"handle": h, "sessions": len(by_acct[h])} for h in accounts],
        "acct": acct,
        "log_count": len(sessions),
    }


def _file_key(name, mtime, size):
    """Identity of a log FILE as parsed. Rotated backups never change once written,
    so an identical (name, mtime, size) means re-reading it would produce exactly the
    same session — that's what makes a quick refresh safe."""
    return (name, int(mtime or 0), int(size or 0))


def _reuse_map(sessions):
    """Archived sessions keyed by source file, for quick-refresh reuse. Only sessions
    parsed by the CURRENT parser qualify; older ones are re-read so parser fixes land."""
    out = {}
    for s in sessions:
        if s.get("_pv") == PARSER_VERSION and s.get("_src"):
            out[_file_key(s["_src"], s.get("_mt"), s.get("_sz"))] = s
    return out


SCAN_POOL_MIN = 24     # fewer logs to read than this parse in-process: a pool takes ~1 s to start


def _scan_workers():
    """Half the logical CPUs, 2 to 8. Leaves room for the game if it's running."""
    return max(2, min(8, (os.cpu_count() or 2) // 2))


def _end_with_parent():
    """In a scan worker: end when CSR does, also when it is killed. A worker waits on a pipe it
    holds open itself, so it would never notice."""
    import multiprocessing
    parent = multiprocessing.parent_process()
    if parent:
        threading.Thread(target=lambda: (parent.join(), os._exit(1)), daemon=True).start()


def stop_scan_workers():
    """End the scan's worker processes before CSR leaves."""
    import multiprocessing
    for _ in range(20):
        kids = multiprocessing.active_children()
        if not kids:
            return
        for k in kids:
            try:
                k.terminate()
                k.join(.1)
            except (OSError, ValueError, AssertionError):
                pass


def _parse_logs(paths, on_done):
    """scan_log over every path → {path: session}, calling on_done(n) as each one
    finishes. A full re-read (every log, after a parser bump) runs in worker
    processes. scan_log touches no shared state, so each log parses on its own. Any
    pool failure (a frozen exe that can't spawn, a blocked process) falls back to
    one process."""
    out = {}
    if len(paths) >= SCAN_POOL_MIN:
        import concurrent.futures as cf
        import pickle
        try:
            with cf.ProcessPoolExecutor(max_workers=_scan_workers(), initializer=_end_with_parent) as ex:
                futs = {ex.submit(scan_log, p): p for p in paths}
                for f in cf.as_completed(futs):
                    out[futs[f]] = f.result()
                    on_done(len(out))
            return out
        except (cf.process.BrokenProcessPool, OSError, RuntimeError, pickle.PicklingError):
            out = {}
    for p in paths:
        out[p] = scan_log(p)
        on_done(len(out))
    return out


def scan_channels(channels, reuse=None):
    """Scan the log files, dedup by fingerprint, and stamp each session with its
    FINAL channel (content `Executable:` path, folder as fallback, HOTFIX folded
    into LIVE). Returns (sessions, dropped).

    `reuse` (quick refresh) maps an unchanged log file to its already-parsed session,
    so only new or modified logs — including the live Game.log, which grows every
    session — are actually read. The rest parse first (in parallel when there are
    many), then every session is folded in file order, so dedup and channel stamping
    don't depend on which worker finished first."""
    reuse = reuse or {}
    seen = set()
    reused = 0
    out = []
    total_files = sum(len(f) + (1 if l else 0) for _, f, l in channels)
    dropped = 0
    cstep("decrypting & parsing flight telemetry")
    jobs = []                          # (folder label, path, reused session or None), in file order
    first = {}                         # file key → the first path seen with it
    for folder_label, files, live in channels:
        # current graphics settings for this channel (local installs only)
        cdir = _channel_dir(files, live)
        lbl = CHANNEL_ALIAS.get(folder_label, folder_label)
        s_ = read_settings(cdir)
        if s_:
            _SETTINGS_CACHE[lbl] = s_
        if cdir:
            _CHANNEL_DIRS[lbl] = cdir
            rp = settings_restore_points(cdir)
            if rp:
                s_ = s_ or {}
                # dated restore points, so the UI can offer "undo the last change"
                # separately from "put everything back the way it was"
                for k, v in rp.items():
                    s_["_csr_" + k] = v["when"]
                _SETTINGS_CACHE[lbl] = s_
        for path in list(files) + ([live] if live else []):
            s = None
            try:
                st = os.stat(path)
                key = _file_key(os.path.basename(path), int(st.st_mtime), st.st_size)
            except OSError:
                key = None
            if reuse and key:
                s = reuse.get(key)
                if s is not None:
                    reused += 1
            # the same log copied into another channel folder: parse it once, the
            # fingerprint dedup below drops the copy exactly as before
            if s is None and key in first:
                jobs.append((folder_label, first[key], None))
                continue
            if key:
                first[key] = path
            jobs.append((folder_label, path, s))

    def _progress(n):
        i = reused + n
        cprogress(i, total_files)
        if i % 15 == 0:                # feed the browser terminal's bar (parse = 8..85%)
            set_progress(0.08 + 0.77 * i / total_files, "parsing flight telemetry", i, total_files)

    todo = list(dict.fromkeys(p for _, p, s in jobs if s is None))
    copies = sum(1 for _, _, s in jobs if s is None) - len(todo)
    parsed = _parse_logs(todo, lambda n: _progress(n + copies * n // max(1, len(todo))))
    for folder_label, path, s in jobs:
        if s is None:
            s = parsed[path]
        fp = s.get("fp")
        if fp in seen:                 # duplicate within this scan (folder copies)
            dropped += 1
            continue
        seen.add(fp)
        chan = s.get("channel") or folder_label   # content wins; folder is the fallback
        s["channel"] = CHANNEL_ALIAS.get(chan, chan)   # store the FINAL channel
        out.append(s)
    cprogress(total_files, total_files)    # ensure the bar closes at 100%
    set_progress(0.85, "parsing flight telemetry", total_files, total_files)
    if reused:
        csub(f"quick refresh: reused {reused:,} unchanged log(s), "
             f"read {total_files - reused:,}")
    return out, dropped


def build_from_sessions(sessions, fresh_profile=False):
    """Bucket already-scanned sessions by their stored channel → per-channel
    datasets. Sessions come from the archive (accumulated) + this run's scan."""
    global _TLM_UNMATCHED, _SURFACE
    _SURFACE = surface_by_channel(sessions)
    # copies carry `_tlm`, the archive's own dicts stay as they are. Telemetry never
    # fails the page: a bad index leaves the cards out.
    try:
        sessions, _TLM_UNMATCHED = sc_tlm_stats.attach(
            sessions, sc_tlm_stats.load_index(sc_tlm_stats.tlm_dir(app_dir())))
    except Exception as e:
        cwarn(f"telemetry stats skipped: {e}")
        _TLM_UNMATCHED = []
    buckets = defaultdict(list)
    for s in sessions:
        buckets[s.get("channel") or "LIVE"].append(s)
    if not buckets:
        return None
    pr = {label: idx for idx, (_, label) in enumerate(SC_CHANNELS)}
    order = sorted(buckets, key=lambda c: (pr.get(c, 99), c))   # LIVE first
    ch, total = {}, 0
    for c in order:
        n = len(buckets[c])
        cstep(f"{_paint(c, _WHT)} channel — {n:,} flight records on file")
        ch[c] = build_channel(buckets[c], fresh_profile)
        ch[c]["settings"] = _SETTINGS_CACHE.get(c)
        total += n
    return {
        "channels": order,
        "default_channel": order[0],
        "ch": ch,
        "generated": datetime.now().strftime("%d-%b-%Y %H:%M"),
        "log_count": total,
        "bp_catalog": _bp_catalog_payload(),
        "missions": _missions_payload(),
        "xp": XP.payload(),
    }


# --------------------------------------------------------------------------- #
#  Persistent session archive  —  your career survives log deletion, and merges
#  across PCs. Every parsed session is kept in app_dir/csr_archive.json, deduped
#  by fingerprint; the dashboard is built from the archive ∪ the current scan.
# --------------------------------------------------------------------------- #

ARCHIVE_VERSION = 1


def archive_path():
    return os.path.join(app_dir(), "csr_archive.json")


def _json_default(o):
    # Counter/defaultdict are dict subclasses (JSON-native); only these two aren't
    if isinstance(o, set):
        return sorted(o)
    if isinstance(o, datetime):
        return o.isoformat()
    raise TypeError(f"not JSON-serializable: {type(o)}")


def _fp_key(fp):
    return tuple(fp) if isinstance(fp, list) else fp


def _deser_session(d):
    """Rehydrate a stored session: start → datetime, fp → tuple. Everything else
    (Counters/sets stored as dict/list) is consumed fine by fold() as-is."""
    d = dict(d)
    st = d.get("start")
    try:
        d["start"] = datetime.fromisoformat(st) if isinstance(st, str) else st
    except Exception:
        d["start"] = None
    d["fp"] = _fp_key(d.get("fp"))
    # Parser 9 moved session times from the log's UTC stamps to the player's wall
    # clock. Sessions written by an older parser whose log has since been deleted can
    # never be re-read, so they are shifted here instead — otherwise the same chart
    # would mix two clocks 7-ish hours apart. `_tzf` makes it happen exactly once.
    if d.get("_pv", 0) < 9 and not d.get("_tzf") and d.get("start") and d.get("_mt"):
        try:
            mt = d["_mt"]
            off = round((datetime.fromtimestamp(mt)
                         - datetime.fromtimestamp(mt, timezone.utc).replace(tzinfo=None)
                         ).total_seconds())
            d["start"] += timedelta(seconds=off)
        except Exception:
            pass
        d["_tzf"] = 1
    return d


def _from_cachegen(s):
    """Session archived from a PSOCacheGen log (written before those were skipped)."""
    return _is_cachegen_log(str(s.get("_src") or ""))


#: a scan, an import and the start read and write the archive on different threads
_ARCHIVE_LOCK = threading.RLock()
#: True while the archive is there but Windows won't let CSR read it. Nothing is saved over it then.
_ARCHIVE_UNREAD = False


class NewerArchive(ValueError):
    """The archive was written by a later CSR with another format. `sessions` is what this one can read."""
    def __init__(self, sessions):
        super().__init__("archive from a newer CSR")
        self.sessions = sessions


def _read_archive_file(path):
    """The stored sessions of an archive file, not rehydrated. ValueError when it is damaged,
    NewerArchive when a later version wrote it."""
    with open(path, encoding="utf-8") as fh:
        raw = json.load(fh)
    if isinstance(raw, dict) and isinstance(raw.get("v"), int) and raw["v"] > ARCHIVE_VERSION:
        got = raw.get("sessions")
        raise NewerArchive([s for s in got if isinstance(s, dict)] if isinstance(got, list) else [])
    if not isinstance(raw, dict) or not isinstance(raw.get("sessions"), list):
        raise ValueError("not a CSR archive")
    return [s for s in raw["sessions"] if isinstance(s, dict)]


def _salvage_sessions(path):
    """The whole sessions at the start of an archive that was cut short."""
    out = []
    try:
        with open(path, encoding="utf-8", errors="replace") as fh:
            text = fh.read()
        pos = text.index('"sessions": [') + len('"sessions": [')
        dec = json.JSONDecoder()
        while True:
            s, pos = dec.raw_decode(text, pos)
            if isinstance(s, dict):
                out.append(s)
            if text[pos:pos + 2] != ", ":
                break
            pos += 2
    except (OSError, ValueError):
        pass
    return out


def _rehydrate(raw):
    return [_deser_session(s) for s in raw if not _from_cachegen(s)]


def _archive_backup():
    try:
        return _rehydrate(_read_archive_file(archive_path() + ".bak"))
    except (OSError, ValueError):
        return []


def _repair_archive(path):
    """The archive can't be parsed: keep it under another name and carry on with what it
    still holds plus the backup."""
    global _ARCHIVE_UNREAD
    got = merge_sessions(_rehydrate(_salvage_sessions(path)), _archive_backup())
    aside = os.path.join(os.path.dirname(path),
                         "csr_archive.damaged-%s.json" % datetime.now().strftime("%Y%m%d-%H%M%S"))
    try:
        os.replace(path, aside)
    except OSError as e:
        _ARCHIVE_UNREAD = True
        cerr(f"archive is damaged and could not be moved: {e}")
        return got
    cwarn(f"archive was damaged, {len(got):,} sessions recovered. The damaged file is kept: {aside}")
    if got:
        save_archive(got)
        _push_event("archive", "warn", "Career History Repaired",
                    f"The history file was damaged. {len(got):,} sessions recovered. The damaged file is kept.")
    else:
        _push_event("archive", "bad", "Career History Damaged",
                    "The history file could not be read. It is kept as " + os.path.basename(aside) + ".")
    return got


def load_archive():
    """Every session on file. A damaged file is repaired, one that can't be opened is left alone."""
    global _ARCHIVE_UNREAD
    path = archive_path()
    with _ARCHIVE_LOCK:
        for wait in (.2, .5, 1, None):
            try:
                raw = _read_archive_file(path)
                _ARCHIVE_UNREAD = False
                return _rehydrate(raw)
            except FileNotFoundError:
                _ARCHIVE_UNREAD = False
                got = _archive_backup()
                if got:
                    save_archive(got)
                    _push_event("archive", "warn", "Career History Restored",
                                f"The history file was missing. {len(got):,} sessions restored from the backup.")
                return got
            except NewerArchive as e:
                _ARCHIVE_UNREAD = True        # never saved over: this version would lose what it doesn't know
                cerr("archive is from a newer CSR, nothing is saved to it")
                _push_event("archive", "bad", "Career History From A Newer CSR",
                            "This version can't save to it. Update CSR.")
                try:
                    return _rehydrate(e.sessions)
                except Exception:
                    return []
            except ValueError:
                _ARCHIVE_UNREAD = False
                return _repair_archive(path)
            except OSError as e:          # locked by another program, no access
                if wait is None:
                    _ARCHIVE_UNREAD = True
                    cerr(f"could not open archive: {e}")
                    _push_event("archive", "bad", "Career History Not Available",
                                "Windows can't open the history file. Nothing is saved until it can.")
                    return _archive_backup()
                time.sleep(wait)


def save_archive(sessions):
    """Write the archive through a temp file, so a kill or a power cut leaves the old one whole.
    The version before it stays as csr_archive.json.bak. Returns True when saved."""
    path = archive_path()
    tmp = "%s.%d.tmp" % (path, os.getpid())
    with _ARCHIVE_LOCK:
        if _ARCHIVE_UNREAD:
            cerr("archive not saved: the one on file could not be read")
            return False
        try:
            payload = {"v": ARCHIVE_VERSION, "app": "CSR", "version": CSR_VERSION,
                       "saved": datetime.now().isoformat(), "sessions": sessions}
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(payload, fh, default=_json_default)
                fh.flush()
                os.fsync(fh.fileno())
            if os.path.exists(path):
                try:
                    shutil.copyfile(path, tmp + "2")
                    os.replace(tmp + "2", path + ".bak")
                except OSError as e:
                    cwarn(f"archive backup skipped: {e}")
            for wait in (.2, .5, 1, None):    # a virus scanner can hold the file for a moment
                try:
                    os.replace(tmp, path)
                    return True
                except PermissionError:
                    if wait is None:
                        raise
                    time.sleep(wait)
        except Exception as e:
            cerr(f"could not save archive: {e}")
            for p in (tmp, tmp + "2"):
                try:
                    os.remove(p)
                except OSError:
                    pass
            return False


def _nlines(s):
    fp = s.get("fp") or (None, None, 0)
    return (fp[2] if isinstance(fp, (list, tuple)) and len(fp) > 2 else 0) or 0


def _session_id(s):
    """Stable identity for a play session. A session's start timestamp + account
    + channel is unique (you can't start two sessions in the same second on the
    same channel). This lets a still-growing live Game.log — whose byte-count
    fingerprint changes every scan — collapse to ONE session instead of piling up
    partial copies in the archive. Falls back to the raw fingerprint when there's
    no timestamp (empty/menu-only logs)."""
    fp = s.get("fp") or (None, None, None)
    first = fp[0] if isinstance(fp, (list, tuple)) else None
    if first:
        return ("s", s.get("channel"), s.get("handle"), first)
    return ("fp", _fp_key(s.get("fp")))


def merge_sessions(*groups):
    """Union sessions across groups, deduped by session identity. When the same
    session appears more than once (a folder copy, or the live log re-scanned as
    it grew), the most complete version — largest line count — wins."""
    best, order = {}, []
    for g in groups:
        for s in g:
            if _from_cachegen(s):
                continue
            k = _session_id(s)
            if k not in best:
                best[k] = s
                order.append(k)
            elif _nlines(s) > _nlines(best[k]):
                best[k] = s
    return [best[k] for k in order]


def import_archive_file(path_or_sessions):
    """Merge another archive (a path/JSON string of the export, or a session
    list) into the local archive. Returns (added, total)."""
    incoming = path_or_sessions
    if isinstance(path_or_sessions, str):
        try:
            raw = json.loads(path_or_sessions) if path_or_sessions.lstrip()[:1] in "{[" \
                else json.load(open(path_or_sessions, encoding="utf-8"))
            incoming = [_deser_session(s) for s in raw.get("sessions", [])]
        except Exception as e:
            cerr(f"import failed: {e}")
            return 0, len(load_archive())
    existing = load_archive()
    before = len(existing)
    merged = merge_sessions(existing, incoming)
    if not save_archive(merged):
        return 0, before
    return len(merged) - before, len(merged)


_TLM_CHANNEL_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,31}$")
_TLM_FILE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}\.jsonl\.gz$")
_ARCHIVE_MEMBER_RE = re.compile(r"^CSR-archive-[A-Za-z0-9_.-]{1,40}\.json$")
IMPORT_ZIP_MAX = 2 * 1024 ** 3


def _archive_object(archive_file=None):
    path = archive_file or archive_path()
    try:
        with open(path, encoding="utf-8") as fh:
            obj = json.load(fh)
    except Exception:
        obj = None
    if not isinstance(obj, dict):
        obj = {"v": ARCHIVE_VERSION, "app": "CSR", "version": CSR_VERSION,
               "saved": datetime.now().isoformat(), "sessions": []}
    obj["prefs"] = load_prefs()           # pins and main accounts ride along
    return obj


def export_zip_file(root=None, archive_file=None):
    """Zip the archive and every recording into a temp file. Returns (path, filename).
    The caller deletes the file."""
    root = root or sc_tlm_stats.tlm_dir(app_dir())
    stamp = datetime.now().strftime("%Y-%m-%d")
    obj = _archive_object(archive_file)
    obj["telemetry"] = list(sc_tlm_stats.load_index(root).values())
    fd, tmp = tempfile.mkstemp(suffix=".zip", prefix="csr-export-")
    os.close(fd)
    try:
        with zipfile.ZipFile(tmp, "w", zipfile.ZIP_STORED, allowZip64=True) as z:
            z.writestr("CSR-archive-%s.json" % stamp,
                       json.dumps(obj, default=_json_default))
            for f in sc_tlm_stats.recording_files(root):
                chan = os.path.basename(os.path.dirname(f))
                try:
                    z.write(f, "telemetry/%s/%s" % (chan, os.path.basename(f)))
                except OSError:
                    pass
    except Exception:
        os.remove(tmp)
        raise
    return tmp, "CSR-backup-%s.zip" % stamp


def export_payload(include_recordings, root=None, archive_file=None):
    """(body, content type, filename) for the JSON export: the archive plus the telemetry
    summaries. The zip with recordings is streamed from export_zip_file instead."""
    if include_recordings:
        raise ValueError("use export_zip_file for recordings")
    root = root or sc_tlm_stats.tlm_dir(app_dir())
    obj = _archive_object(archive_file)
    obj["telemetry"] = list(sc_tlm_stats.load_index(root).values())
    stamp = datetime.now().strftime("%Y-%m-%d")
    return (json.dumps(obj, default=_json_default).encode("utf-8"), "application/json",
            "CSR-archive-%s.json" % stamp)


class ImportTooLarge(ValueError):
    pass


_TOO_LARGE = "Import stopped. A recording in the zip is too large."
_WIN_RESERVED = re.compile(r"^(CON|PRN|AUX|NUL|COM[1-9]|LPT[1-9])$", re.I)
_TLM_ENTRY_KEYS = ("file", "channel", "started", "ended", "build", "groups", "v", "sum", "empty")
_TLM_GROUP_NAMES = frozenset([g for g, _ in sc_telemetry.GROUPS] + ["other", "force_feedback"])
TLM_MEMBER_MAX = 256 * 1024 ** 2
TLM_TOTAL_MAX = 8 * 1024 ** 3
ARCHIVE_MEMBER_MAX = 256 * 1024 ** 2
TLM_ENTRIES_MAX = 100000
TLM_SUM_MAX = 256 * 1024


def _safe_name(rx, name):
    return (isinstance(name, str) and bool(rx.fullmatch(name))
            and not _WIN_RESERVED.match(name.split(".")[0]))


def _finite(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _sum_value_ok(key, v):
    """One value of an imported `sum`: a number, a dict of numbers, or for uec_series a
    list of [time, number] pairs."""
    if not isinstance(key, str):
        return False
    if key == "uec_series":
        return isinstance(v, list) and all(
            isinstance(p, list) and len(p) == 2 and isinstance(p[0], str) and _finite(p[1])
            for p in v)
    if isinstance(v, dict):
        return all(isinstance(k, str) and _finite(x) for k, x in v.items())
    return _finite(v)


def _clean_entry(e):
    """Whitelisted, type-checked copy of an imported index entry. None when it fails."""
    if not isinstance(e, dict) or not _safe_name(_TLM_FILE_RE, e.get("file")):
        return None
    out = {"file": e["file"]}
    for k in _TLM_ENTRY_KEYS[1:]:
        if k not in e:
            continue
        v = e[k]
        if k == "channel":
            if v is not None and not _safe_name(_TLM_CHANNEL_RE, v):
                return None
        elif k in ("started", "ended", "build"):
            if v is not None and not (isinstance(v, str) and len(v) <= 64):
                return None
        elif k == "groups":
            if not isinstance(v, list) or any(not isinstance(g, str) or g not in _TLM_GROUP_NAMES for g in v):
                return None
        elif k == "v":
            if not isinstance(v, int) or isinstance(v, bool):
                return None
        elif k == "sum":
            if not isinstance(v, dict) or not all(_sum_value_ok(kk, x) for kk, x in v.items()):
                return None
            try:
                if len(json.dumps(v)) > TLM_SUM_MAX:
                    return None
            except (TypeError, ValueError):
                return None
        elif k == "empty":
            if not isinstance(v, bool):
                return None
        out[k] = v
    return out


def _copy_bounded(src, out, limit):
    """Copy at most `limit` bytes. Returns the count. ImportTooLarge when there is more."""
    n = 0
    while True:
        chunk = src.read(1024 * 1024)
        if not chunk:
            return n
        n += len(chunk)
        if n > limit:
            raise ImportTooLarge(_TOO_LARGE)
        out.write(chunk)


def _date_recording(path):
    """Set an imported recording's modified time to its start time from the file name.
    A fresh mtime would read as a file still being written (sc_tlm_stats.RECENT_S)."""
    try:
        t = datetime.strptime(os.path.basename(path)[:15], "%Y%m%d-%H%M%S").timestamp()
    except ValueError:
        t = time.time() - 3600
    try:
        os.utime(path, (t, t))
    except OSError:
        pass


def import_telemetry(entries, files, root=None):
    """Add index entries and recording files that are not there yet (same file name).
    `files` maps "<channel>/<file>" to bytes or a callable returning (stream, header size).
    Returns how many recordings were added. Raises ImportTooLarge past the size limits
    (what was added before stays)."""
    root = root or sc_tlm_stats.tlm_dir(app_dir())
    added = set()
    total = 0
    with sc_tlm_stats._index_lock:
        idx = sc_tlm_stats.load_index(root)
        try:
            have = {os.path.basename(p) for p in sc_tlm_stats.recording_files(root)}
            for e in (entries[:TLM_ENTRIES_MAX] if isinstance(entries, list) else []):
                c = _clean_entry(e)
                if c is not None and c["file"] not in idx:
                    idx[c["file"]] = c
                    added.add(c["file"])
            for key, src in (files or {}).items():
                chan, _sep, name = str(key).partition("/")
                if (not _safe_name(_TLM_CHANNEL_RE, chan) or not _safe_name(_TLM_FILE_RE, name)
                        or name in have):
                    continue
                d = os.path.join(root, chan)
                os.makedirs(d, exist_ok=True)
                dest, tmp = os.path.join(d, name), os.path.join(d, name + ".import.tmp")
                try:
                    with open(tmp, "wb") as out:
                        if isinstance(src, (bytes, bytearray)):
                            if len(src) > TLM_MEMBER_MAX or total + len(src) > TLM_TOTAL_MAX:
                                raise ImportTooLarge(_TOO_LARGE)
                            out.write(src)
                            total += len(src)
                        else:
                            stream, declared = src()
                            with stream:
                                if declared > TLM_MEMBER_MAX or total + declared > TLM_TOTAL_MAX:
                                    raise ImportTooLarge(_TOO_LARGE)
                                total += _copy_bounded(
                                    stream, out, min(TLM_MEMBER_MAX, TLM_TOTAL_MAX - total))
                    os.replace(tmp, dest)
                    _date_recording(dest)
                except Exception as ex:
                    try:
                        os.remove(tmp)
                    except OSError:
                        pass
                    if not isinstance(ex, OSError):
                        raise
                    continue
                have.add(name)
                added.add(name)
        finally:
            if added:
                sc_tlm_stats.save_index(root, idx)
    return len(added)


def import_zip_file(path, root=None, archive_file=None, merge=True):
    """Merge a CSR backup zip. Returns {"added", "total", "telemetry"}. Only members shaped
    `CSR-archive-*.json` and `telemetry/<channel>/<file>.jsonl.gz` are read."""
    root = root or sc_tlm_stats.tlm_dir(app_dir())
    with zipfile.ZipFile(path) as z:
        arch = [i for i in z.infolist() if _ARCHIVE_MEMBER_RE.match(i.filename)]
        if not arch:
            raise ValueError("no CSR archive in that zip")
        if arch[0].file_size > ARCHIVE_MEMBER_MAX:
            raise ValueError("archive file too large")
        with z.open(arch[0]) as f:
            raw = f.read(ARCHIVE_MEMBER_MAX + 1)
        if len(raw) > ARCHIVE_MEMBER_MAX:
            raise ValueError("archive file too large")
        try:
            obj = json.loads(raw.decode("utf-8", "replace"))
            sessions = [_deser_session(x) for x in obj.get("sessions", [])]
            entries = obj.get("telemetry")
        except Exception:
            raise ValueError("that archive can't be read")
        del raw
        added = total = 0
        if merge:
            added, total = import_archive_file(sessions)
            if isinstance(obj.get("prefs"), dict):     # the backup's pins and main accounts
                try:
                    save_prefs(merge_prefs(load_prefs(), obj["prefs"]))
                except Exception:
                    pass
        files = {}
        for i in z.infolist():
            parts = i.filename.split("/")
            if (len(parts) == 3 and parts[0] == "telemetry" and not i.is_dir()
                    and _safe_name(_TLM_CHANNEL_RE, parts[1])
                    and _safe_name(_TLM_FILE_RE, parts[2])):
                files["%s/%s" % (parts[1], parts[2])] = (
                    lambda n=i: (z.open(n), n.file_size))
        n = import_telemetry(entries, files, root=root)
    return {"added": added, "total": total, "telemetry": n}


def import_log_folder(path):
    """Merge a folder of raw Game.log files copied from another PC.

    The natural way to move a career between machines is to copy the log folder,
    not to install CSR on the old PC just to press Export — and a log folder runs
    to hundreds of MB, far too much to push through a browser file upload. So the
    folder is picked natively and read here, straight off disk.

    Accepts a StarCitizen folder, a single channel folder, or any folder with
    logbackups underneath. Channel attribution still comes from each log's own
    `Executable:` path, so copied logs land in the right career regardless of the
    folder they were dropped in. Returns (added, total, scanned)."""
    # strict: never fall back to this PC's own install if the pick was wrong.
    # Try the normal channel layout first (it labels folders nicely), then accept ANY
    # folder containing .log files at any depth — copied folders rarely keep the
    # original structure, and each log names its own channel anyway.
    channels = resolve_channels(path, strict=True)
    if not channels:
        set_progress(0.03, "locating log files")
        logs = find_logs_recursive(path)
        if not logs:
            raise ValueError("no .log files found in that folder (or anything under it)")
        channels = [("LIVE", logs, None)]      # label is a placeholder; see scan_channels
    scanned, _dropped = scan_channels(channels)
    if not scanned:
        raise ValueError("found .log files, but none were readable Star Citizen sessions")
    set_progress(0.88, "merging into archive", len(scanned), len(scanned))
    existing = load_archive()
    before = len(existing)
    # existing first: a session already on file keeps its version unless the
    # incoming copy is more complete (merge_sessions prefers the longer log)
    merged = merge_sessions(existing, scanned)
    if not save_archive(merged):
        raise ValueError("the career history could not be saved")
    return len(merged) - before, len(merged), len(scanned)


# --------------------------------------------------------------------------- #
#  Online data — everything CSR fetches from somewhere other than your logs
# --------------------------------------------------------------------------- #
# Ship & weapon art, manufacturer logos, your RSI dossier, org list and org logos.
# All of it is essentially STATIC: artwork never changes, an enlist date never
# changes, org membership shifts maybe once a year. So the policy is "fetch once,
# keep it" rather than a short poll — CSR used to re-scrape the profile on every
# single rebuild (~35 requests) which is what made a refresh take ~27 seconds.
#
#   * missing        -> fetched on demand
#   * present        -> reused, no request at all
#   * very old       -> refreshed on its own after PROFILE_TTL_D days
#   * "Update now"   -> user forces a re-fetch of everything (joined an org, new
#                       ships released, or a lookup failed while offline)
#
# The manual button matters more than the timer: it is the honest answer to "my
# org changed", and it means the automatic interval can stay long and cheap.
PROFILE_TTL_D = 30
ONLINE_META = "sc_online.json"


def _online_meta_path():
    return os.path.join(app_dir(), ONLINE_META)


def online_meta():
    try:
        return json.load(open(_online_meta_path(), encoding="utf-8"))
    except Exception:
        return {}


def stamp_online(key):
    m = online_meta()
    m[key] = datetime.now().isoformat()
    try:
        json.dump(m, open(_online_meta_path(), "w", encoding="utf-8"))
    except OSError:
        pass


def refresh_online_data():
    """Force a re-fetch of everything CSR pulls from the network.

    Clears the profile/org cache, drops logo and wiki-image lookups that previously
    FAILED (a cached null means "tried once, got nothing" — usually the source was down,
    and without this they would never be retried) and picks every gun's picture again.
    Pictures themselves are loaded by the page, so a new render shows up on its own."""
    global _PROFILE_CACHE
    _PROFILE_CACHE = {}
    try:
        os.remove(_profile_cache_path())
    except OSError:
        pass
    dropped = 0
    for cache in (_MAN_IMG, _WIKI_LEAD):
        for k in [k for k, v in cache.items() if not v]:
            del cache[k]
            dropped += 1
    _GUN_PICK.clear()                  # gun pictures are chosen again from the wiki
    save_img_cache()
    reload_catalogues()
    stamp_online("forced")
    return dropped


def _profile_cache_path():
    return os.path.join(app_dir(), "sc_profile.json")


def load_profile_cache():
    try:
        return json.load(open(_profile_cache_path(), encoding="utf-8"))
    except Exception:
        return {}


def save_profile_cache(cache):
    try:
        json.dump(cache, open(_profile_cache_path(), "w", encoding="utf-8"))
    except OSError:
        pass


_PROFILE_CACHE = None


def fetch_profile_cached(handle, force=False):
    """(profile, orgs) for a handle, re-scraped at most once a day.

    A network failure falls back to whatever is cached regardless of age — a
    dropped connection should never blank out your dossier."""
    global _PROFILE_CACHE
    if _PROFILE_CACHE is None:
        _PROFILE_CACHE = load_profile_cache()
    key = (handle or "").lower()
    ent = _PROFILE_CACHE.get(key)
    if ent and not force:
        try:
            age = (datetime.now() - datetime.fromisoformat(ent["at"])).total_seconds()
            if age < PROFILE_TTL_D * 86400:
                return ent.get("profile"), ent.get("orgs")
        except Exception:
            pass
    try:
        prof = sc_names.fetch_profile(handle)
        orgs = sc_names.fetch_orgs(handle)
    except Exception:
        if ent:                       # offline: stale data beats no data
            return ent.get("profile"), ent.get("orgs")
        return None, []
    _PROFILE_CACHE[key] = {"at": datetime.now().isoformat(), "profile": prof, "orgs": orgs}
    save_profile_cache(_PROFILE_CACHE)
    stamp_online("profile")
    return prof, orgs


# Persisted to disk (app_dir/sc_images.json): maker logos (small, embedded in the page),
# the picture chosen for each gun and each wiki page's lead image (urls the page loads).
_MAN_IMG = {}
_GUN_PICK = {}      # gun name -> chosen picture URL, re-chosen by Update now


def _img_cache_path():
    return os.path.join(app_dir(), "sc_images.json")


def load_img_cache():
    try:
        d = json.load(open(_img_cache_path(), encoding="utf-8"))
        if d.get("man_v") == _MAN_VER:
            _MAN_IMG.update(d.get("man", {}))
        _GUN_PICK.update(d.get("pick", {}))
        _WIKI_LEAD.update(d.get("lead", {}))
        csub(f"art cache mounted — {len(_GUN_PICK)} arms · {len(_MAN_IMG)} makers")
    except Exception:
        pass


def save_img_cache():
    try:
        json.dump({"man": _MAN_IMG, "man_v": _MAN_VER, "pick": _GUN_PICK, "lead": _WIKI_LEAD},
                  open(_img_cache_path(), "w", encoding="utf-8"))
    except Exception as e:
        cerr(f"could not save image cache: {e}")


# Some makers' logos live under a wiki page that isn't their common name.
_LOGO_NAME_OVERRIDE = {}
# Pin a maker to a SPECIFIC wiki logo file when its default is broken or a wordmark.
_LOGO_FILE_OVERRIDE = {
    "Volt": "Verified Offworld Laser Technologies svg.svg",   # default JP0704 svg renders black
    "Anvil Aerospace": "AnvilAerospace.svg",                  # emblem, not the wordmark lockup
    "Sakura Sun": "Sakura Sun - JP0904.svg",                  # the page's lead image is a photo
    "Vanduul": "VanduulSwarmLogo.png",                        # the page's lead image is a Vanduul
}
# Makers whose mark on the item isn't the wiki's corporate logo. ASD's guns carry a red
# triangle over an ASD wordmark (Model-K2), not the lilac star on the wiki. Cropped from the
# game's own decal sheet, fps_weapons/weapons_v7/asad/textures/asad_decals_1_diff.dds.
_LOGO_DATA_OVERRIDE = {
    "Associated Sciences & Development": "data:image/png;base64,iVBORw0KGgoAAAANSUhEUgAAAIAAAACMCAYAAAC0/KGwAABcz0lEQVR42u29d7ymV1Uvvtba7SlvO21ahhQSAmToBIEAdxgggIBBwDNKjSAClyIoKqIX3zl4vfd6rT+5KHBBpFnmcAnSpEkyoAhIAIEJSYAE0qad9pan7Lp+f8wMjCFACKmY/fmcz3nPe562n732qt+1FsBP4BgCEAPg13buPPVbT3zq67/ysz9/TwAABsAbcToCAFx0vwee+8kHPOT3eDiUcOPOu0MO+kmc1I7FRUQAzil/aR/4xfl4+oEv7HrsOQjAPBx+3zkzDAkA+Mpzdj1hE5m3COdfdumF//IEAOC9sCjuJIA7wGAAWlxeTv9+zjl3d8zPX2vbKgV/Vz+pnwMAsLx0yQ/YzUsMADCeTM73IRAEP+GqesXbX/nKchGWmX8COcFPHgcYDgEBeK6/6SXGKBJEpPO8kcqczW98o9oNy/GGFpIBEAH44nPO2caIpzcxHAGECYZw+n0//W/PR4C0vLhIdxLA7Xn3D4eES0vp8BOf/IjQNk+GFCwwRMHYaq3v+oVP/fspx4jke3fyscXNhH6EMnKbJgqZyoLWeSi8f8mXHv3oM3cvL8fhT9g7o58g1o97lpaAX/CCgqR5FUmFMUmOwaeQQjBIfRmm9wMAgEu+VwwsH/stWJ5KwggkmsHEYx9CgJg6ULnnADPuWFzEOwng9jgWF2kJIF15zaFnA8A9SRkMkQMDNc7amGtFmXO7/sNqn3j68nLau7goBMFpPkQ0Uk8lgvIhZI3z62lUPfVTD3zEA37SuAD9pJh9sLyc/nnX40+/bjR51VcPHkyr0zGVGrDQWgiOfmrrSFX7yLcOhxleTw8YAhAC8Jnf3jgZAz+CUrShtXOcUhk5NoljbF3FUK3/t72/+qv5iebinQRwOzL7QlP/t9MGs6edNjtbNTHqb6yP4tXrG5NpTFYKNZLed+7+mS+fdX094DhblyI8pIl+CyhxiJTElFI3xegkCo1CLWDix2/79L89bQkg7f0JeXd0x5f9Q9q9vBz52c++p0F8og9hpSN12FZ2Jyf1Z4Q2ujhi22qlGq9ZZ08atNU5AAAXXXTRd+a+/6yzGAAgIpzDRKtSaUjMtSA6YkwBQqrWAzQh8cbAped88zGL/UWA9JNgFtIdXfGDIcCFsFOuHhm9ei7LckJsEkGwzlqFCbf1u9ed1u+NZYjqQD0W355uPGzITBft25eOX2NpaSlduHNnhik+CJG6KcRaIWJmMiM4SJ+cDSmtA6kUrHtwu374ZQjAy3DHNwvv6BNAXFpKsz+Vnjhq7cNnijIKThhjrKUUyvl49aiuZnyM2wdGx+3SHDnJFA9++EtfOrN0fAcfEwW9sb9XTHGbkmKVOUqUQkutRBKiP424aftglrZ1inWl5UGl6HGfe+xj77Ib7vgKId2hzT4A4CefP+iY7FXWu1C1tgmctJSi1kIdkSRnCcVWI5UgJUFIwV2Uva1fu/Z0AIDlxUU67hn0MdyHEg4yKR0QjqxtY+scr1TVOpCIRmcegAEgHOFgGzUJzwDmO0XAbejxwyWAdMXagRehEKcKEBvWWYoxordsbdtuG7fjnucwCd655OOUZXYYlWAD9SMAABYBYBGWEwDg13x9r2/Zyh2ZViUk6hdKeAlc91XmO5La2tWrAeiISDzIpXR9wEdfeu7PPOwYJ6E7CeBWNvtwaSl95Zxdp8fkz59ORocAEnaKLETnVDXZ2OaCFzZyXtVtxoCbGLEbYihRKBEYH3ThzqGE5b0JAfhTJ997cCbpe8zpzF03HeffmGyolcQntzF2cy0HRsrZEOL9a+c2ecZZlrJkTgrb+qUXDocZANxh4wR3SALYA8OjYiClXyai3GiTgrepnlRTjiEqLaEwps2kPqzzspU6c1LpgoQobfAQx9XJevbLswjIAABl15zRU+bkGWXs6UUp+wCjtdp+++LJRjrgppCY1zWKqU8MTCK4yKi73Si1Ovsun/7sTyMAAwzvJIBbY+xdXBQIS+m6xz/lQbnJnx0A84TQUVkeIpGpfFgJMVURkRNRK7ydhsm0ct63MYSRd26dCeb7VXjA8WumTD1eFNkACFtWypYmc3ft5P7+/YGxnuuvjFbXr2qqQ0BEEuFATLHlEBOGOArj6S994fGPXwBY4juiQnhHe2Dcf9ZZfPnjH2+Y4CVFlhEiBc+ptNbNCkFhbnY2IyV7KXGBxHPeOoWCDEpJ1jtyTRPYNrMYXPVdBAgdBuQcmOcyIeSgLMtp027rStPZqk1+ksnyKrqZg03VWfMu1wxzdV1tsq2VSop79Jr4CgTg45zpTgK45aJ9uLS0lEqRPyFxerCzvlKQusi8YUyxKgDb6Jup1nKCxMkHjyovoipzqTRp4mSFFIqKzrt2fOIjnzoO8njAkx7zVu/ajyVvG2au2Yeghfyaj3ytSzEUqOp75GWzXcu2ZvZX1FO77mwjASZKqm+3dftT/3TOrtMRltIdjQvQHcrps7TE4yc9fR4JX+W901PbTJLUI23yKAk1AiKwaGsbgYAOUoKrICUXrbs2uXQwhXhlYv6SP/Me/xsAYP9RkAfh0pLzrXt9iDFzbZuCs6A1bQ/JSySVtcHxuveridHPR87nSCWbuP5GUylrPegA28u6+oOdR+FjdyhtkO5IZh8C8JXT1Rd6F08RKKaEnEDIA0hohSQhtZIImCSJxMCaU0wmMxYBVD2tnOM0TYTvvv/b33gtA9ASQMJjDqEr7nH6p4nEl5h5OwrRESR6jGh8jITIuVEagdDElLK5TkkLShZ9IdU3xqPTL52O7oohPO0NH/n47iWA9PeLdxz4GN2RgB4fut/Dz4oonm9MPrUhzUCEk6Ote21T5z5EiDFmzrbzGH3tmjYvkArXTjNENFIr44Wqr9p69/cfM9n4+PWXFxdp9/JyTMCvIYBpkWULIUFQQFkbfCsYc/bOtNHZoii89S3HYOO8NG5OajNTZPagt/Frk8lvvfX8lw8Wl5fvMHGCOwQB7FlaAgCAguKvZMBbbFvFosiczjQKBmlINInZ+5i+DlJ+u6kbAQC5JaFRZt9OKU2D91vETO89P/u+v5rAMfjX8evvXl6ODEO6/8Wf+Vzi9KbGWhGsmyCkCaeQT32QbYxFG7g/mk7StKqVS+yvrmtODHab1PIuQlnVtve869e+8MvHrk13EsDNFO1bAkhfeOh/eRAAP1YAj4WUOSdeVUp+DZEmCHANAF8npYha6YYISEhZAYoGgQfBuwVGuFCcfpePMAyJABLcACCUAdCo7P/GEL4cY3I+hkZAipnSdWSYNjGKgBBJkGmR8jlTZJuzomqCl7nO6G55r+3E8MIv/fyzz0SA+IMQyHcSwI00+wCWmHfuzGzrFzXjIUh+w1mLEEO/mdaiDf6IjSnGEEhKVaYQjRSkY2KpkMm5MOsjb06d/K/OftOb/DJcgnzDN+JlWKQzP7fvGinwXdpk/RCS70p1kDi6xrc+MK8oqbCTdc1mpbEjEE1hfDfTbUgJdLcvOklsK649/NuIeKcOcHNo/gjA/9amJyeE+ykhFSVRcUxXx5ga610rSXYIRBeAWx+cs9GB1nkgxIlPKSXvQsqyN9//wo99lAFoNyzH73e/RVhOQxhSb6bzfibYn2d61qaga+czRGkYKWgSPrL3SVKHiEkyzNYuyNZb5X1j2tRSM954yhfO/ZlduLSU9t7OFUK6XcO8APjgo35mc6GzX5rt9voacR6RFpBoEwPM93q9LUpJLaW8KxHNM/O8UmoGpawBUUPiMiKu5Aub//vR6OHwh7Eb3gMAWz/2sSpE/nPvPQLika5Wk0wpmUkxYWZmIESE9Uld10c21ia1940NwQvCtmOyFCEZWFt7+ZCHtLh8+84noNs5/+drR6NfHE8n8+DCCkY/rZM/1DSNr6fjvKrqsDEeVz76hhJGSTIwilDbNhMCHHI8bZTCBXd7zzuvBQBcgqX0w+951Jlz3y9/5gMhxI8pxE1CCCmQYkJMIcXVFFNV1S2v2UZt2HpysB77KsQWEtVIgBmiHxA+8vlP/tqz8Ki+cScB/KjZPUsA6dvn7Dqd2O3sZ1nMc10GRDAouVMWKIXAkGImCUtMMYUQcmedi03DpVFBIwqW+gvfnLvLmxGRTzT7fniw6SjxWU5/TkJVeVaowhhvEJQymahtm6Z11QOkvEppHpB0JmTklHjaWl+HqFAohqZ6xZXnn78FjkYL6U4C+BEWAABwXE1ebl17qgQuSMmaBEGK/i4CcDNySqXRspNlXWQuAdJMs7Em28k41OvrUFu/qTX57//yR5fXGIaEPwIBHHUODenBl3758izrvNcn6McUwUjBjbNUeZdCDJEA2k15WRmgigC58lZU3iVE4jo4QO9Od1dd9woE4OXbaT4B3R5l/xJA+tiZ9zzviA2PAoamrStTTScsOE3Zeb2xsVYHnxLaMHa19dOqCeP1DRc4ZSQwBubNIfkv/vvowAePKpJL/KMT4RIwAJLo/A1wWMUQuxwjVL4lz9aOg8NpikWTYmJCwQJiofW3CqmioMTRO2CAUZw2i5/a9bgdi8vL6fZoFtLtEObF/PjH9/omf4HjQBnJFENsYtsyWz+HiNHZANb6amO8XrngakJIWqm6Y/JYSN0jFJOYdX7vhRdf7OF6Xr8bO5aOye4zP/fha7Is+x8ohSIUaZAXIYKgXGnYXHRaI5QcKJOAUUqkXq/oKC1UijESIdlcm5P7VfMbeBOe4T8fBzjm779itdothb63ZjyYAKdKynVJMiLSEQEMWoqaEIMypgKEVSCsAPBoHEDIfsry9937wn/8NB9N+Eg/Dk0yDElm+NFOln/eSCM7WeEUiV7PFKNMmhoBMkQWKYGJAAshpRBSavOs0DEmwwiWgB+8b9euc3Dp9hctpNuT4gdLS7z//g89ZRTiLwWFol/mIWCaSyDzum1FwiQQkRTyFKMF59quMeZkj2hdSskJpFrLZs2kvzu24fjHtUJgCHDavn1tnnffgYKopzPe0hmITGWUK8RCIhSSvFQQjFYsUBhgEoTCEyN2TLGeQhBq0vwuLx7NKro9mYV0e0vrFiR+FSDeRaQUMiG7EKJJKfYUiQ4xzjJDCIis8ww6nW7GAAYQFgLETnBOA+I7Hvaxjx0+tvt/bLZ7fNdu/9Q/XpggXdgEP9PJ84OAKbTOipioAdIASNF65wVCVFoiEoraWtHYJjpnffJhx6Wjy59+VLTcfvIJ6PYE8vzM/X7qrMq2D1AkRjICC8BSMKYmWNBSdQXQqlImZtrMIjNJIYUmukIgHjZSgM7zS9wpW/+crxfsubl8EgXQG0mKNSTMiHi7INFrghN169n5BD4m8M5K75rQtnVsgguNa6daSeWsG8dp/dILF8/fsud2VGyCbjeK386d0rbulSNOW9fbVrTOFTEkLYmiUXIlEscosAuCpWutCBEjEDifkkghGpNSJ3L4v/d75zurm6r4/SCFkIdDut+XP3el0uIiz+HMnBRrKaUioZECMDgcuyagNEgkZZZl1DEFcmKNSD3Hwq2Nxpu7377iFUe5wPBOAvhOdg8Af+rg2s9miPceEB1ckLpVSD7EGKTWHkH0K+tGLgbLKTEqsSKNrghFllIUEIKwSv3Lkf/5ex8fAnyfaN+PH5JmAJxUo7fVTXtw6nxuY1olxMApQWJMpdSpcTVESJjpjCUkSUgaAfVcbkACjCej9ed++hGP+imEpdtFPgHdHvz9XzjjjIVSmd81JosYfXK+RS0kZEU+6zhlQtCcElIWJltTSjFKYmWUiIyMiTNiVuu5fN2uXbvCHrhl7K3jZuG9/u3fDkaE1zNzABAAiGiUJEPCSlLSaAMRITaubTjFUgk5QaBp5NSdKQqnUXCq61cNh0Pa85+dAxx3uTrTf66W6nRKIe/mxXxZdvo2uGldVy1GZiCZCyW3NsGrqmps1fqFUV3nja1WYki9rNv9yLn/+q//djOYfTfCLAS6d6nfnin1TcJ0RpEVUphCRaQOc8oEQMhQOS0wTVOYWmeT905ohNgxynWMXushPu4JH/roE24PWUV0W+/+fz5jx+kK4CmS8AoCrgNzzQzrhLAWma8FgVYIOqCkJKVUNyUWk+DQxtARjMSCvuEGM6/nm1nuf1+zEABw377QTJs/1ko1ymiurUuJ0AHAmhbkCDlKoVRucutDaEdtAxPb1hv11AMnRECPgK+59ElPn99zG5uFdFtH+wZl91cI4hnONeSjzzaatlyra0OEs7nJTk3MXetsnNaV4hA7PngXOR4KnJIx+Wlptn/B2R//wFVwC2j+3zdOMBzSAy//4odNVvw/KQQGBGdjdOvBNy7xCJCSjykoEPmWmUGZK2kmvsnHddNDwDzXep1Q3Hv90HUvWrqNq4/J29Lff8Fpd3vERjt+/HxWVD6EerWygkg6RUlPOMrUtlyo3EmJLSCm1jZAJgdvuSkQ86jlfpo5bfnW2P03NBKq11OwD6cUtxlIoiSYSyFKTpwIyQfXFDWCRCFDJjJBApuDzTSgszzyNvZJPfNfdj3hHQ9bXv4230oEfHvgAAgA8Ont2/MFpV7FiIOpc0EKKbWUQSIIJeRAGRO7eVc1tu261vaBWUklVeUbzYCDIs9nRV688V7LfzGFxUW6NV8eLi0lhiFt/6f3Xr4+3Xh/imGgCZNGYiI2wIk5xaSVDq2PXpCoI7PzMflBVgIibkyiPzxJLktrh37ztqw5RLeF3b8EkExn9sml0Kf3ZTEGVGsu0dWCOQpMbZvYWcySMhrLPKtSSNGH2GWgTo5KdoToRoH/9I0nPvrdxwtE3foK7FGzcE6mvxwHd0UmtfEhTUdVs0oMKTqbcfJBK0k+hjgOrZzYMFsKU8xnZTMr1RoC1htV/Ysffth/ORcB0m1Rjlbc6tk9APDIrWfOKyV+LTBrSGwtJ25DOwBM1XpMnoi2dZUOmRCsleIyz0VCngilpNSKg5RXT1X2a499w+uvveg2Yp37AHgHgHjwtddOnjU/F0thnspAEy2ErqLnTCmSpEQbowdO3pDoU+TVTCqXpMxiSE1fyLm+yeeiC9tOfdEv//2RfQtpH+zjn2QOgAjAIqdXBUg/DcgxpVCWQtyTiDYR4WBgTF8LyUYKzLWKgoRQxqzkRWctASZAKkR/sG/XJz/+pWNAjwS30TheKEoL8a5cZZ+RSOXU2WgTKw+Ah5oWEEBKwnFk8ECk8sxYIyXPlh0hSOSQUq29e+QjP/jRZy7B0q3OBejWjPYhQPrI3e52v4T8nAjo2+D12NX1xDowqIASZYY5K4RAG0PXxaASJgwasWltJkgWRmYrm7POG5gZ99wOMIsAgLsuuWTKvv39NvnYKzo6EcWVxralEGLaNuYb60cCkWi0ljxtGxxbCy2kUhmlqmj1hqtbEcNzLjz//MEi3LpZRbc6B+DAr2JOHeJgFZIxKjNK0VRIEKRExUSVAHCSE0dO1vkwqsZ1JEllhGSuC+3bT3nf3123G4BuDMjzVjELAWjHVy/+UGC+4IirupVvJ8RBSIQkiNy27txsG0OGnKwWwlXO2sa2SjKs9vKOC0gHs8T38F+99CXHieonigCO7/73nnrPRyCIhxHQAWDuIJJQUg9mirw2SgUikUIMVRtc8sEnzywiIIYEjgBNJLj4c/c8/Y0MgHuZb/PFh+/WGUYAgGu5fb1BWt9sMtSAduraqp8X00zKVpNoBGBWGtNKANURsoNI7JlrFFJhiEbW7a988j4POvPWBJHSraT48cfucY+5joDf8ZKsA3QaVdsw84pvVIiYSOgWhe45SeOkVMOkEgEm5mA0hgUbXZtS/P1X/dWx3D7E2w3EavexNLDFr31t/126/T+IwJs9cCFl1q1bt6WqJoDIeZ0ithxASlFOYwhCooiR9cSnGZ8wQEqz623964i3nlJLt8LuIATg4PCZU05nGE5WQcoTwggQhAHGxjXzMfoNJdEqFPNGmyLL9DwCRIg81kpfLLuDlz7os/9y0TGHye1m939nLB0tEXPSpy983bptfrOO7qqNZtJMfOOlUn0bQmmEbIxQehqdajg1LqXMKLk+o2UrSBQNp4pTPO+zj3j0Q/FWihPQLe3x2w0QP3LmfU4DwP/aEbIxjE4gdoBwoBA5E7iCiKEJAYzSK7nUBRP+UzL5s6ccnxpJLP7N4x/1i/e56MP7bitv2Y1VCI9FDOGxl33tDSf3Oo8OGp5Yzs48jQX+tkS6REmFRqqWmUMVXEKm1BWqZE5qkOcxF/JISUT5aPTSz7/gBerWiBPgLZ3Zi7CU9t3r/r8vE7w4BLsWErsAqcgY9DiFbw+UkkpmWeXTZNtgQBb48vWz7vrLu972tvaG9AiAO0bbmus/65HzzutefdWRV2zqdR976cp1m0KkuieLoidw9t+nR0Rf6qlhEX1kIWXCVSV//en7v/z3t/S8bzEOsBeOVvP68r0e9NDWh6fUMdhMZ1hKXfSzLhuTq7mss0kSikzLuUGRbYoIV8pTt7x819ve1n7+gQ9UfKz713FtG+4g43jVEQYgHg7pQtgpF973vklflH9urR3l0sz0MtONIk4m0QUf2GZC5B2lFpBSYWMUJeArLnzC4hYAuEWrj9Et5yQ5iy/cuVOS0S/vaj2vhOgM8kIyiYkWSmupQ6/s+SQ0tT4cTsCdrNN7272Wl9cYFsXZF1/s8WgJF4Y74EAARoCES0tpF+wLF+7cKU+/+OOj+U7xhr7JAhKO5vMCC6HWEMn3teFcUewIAQTsezaeLA5d+0t41OOIdygCOMq2llJv3Dxda/3oQZ6PmujjmmtzIcSMj8E30atxNQXrOVdKZ2jMP3/hRc/56NHmDd8/hfuOOnbt2xeGANR7+E996Jrx6KIjo3F2aHWlU9maJKK7ajKaXjMdHQw+1OOQRhvB1jCpfvFddzv7rrsBbrGi1HRLAT2++qCdW3wIv74+naynGP3WTtcDoA8poEBgLSVqKcKsICTgTOXZH+7evTvu+Alu0rjnWCSxK+Wfbu30aqU1khACEo+3q6wthc66xsgcKas4Jhdsfwaal1y48zthe7zdE8AOONq9o7bVs4xSWzKTYR18Y51rBWJPC2mBU5AASivJSWInFcV777vv45/h4ZB2A8SfVAI4bto9bP+X/k1p9Z5CZzODPFMDo22WZatGmhgQZS5oJkAsUOG0q/CRwj78wd8pb397JoDjFTj+/Zxz7p5p/RyIPKYUWUsCIckHAJ46W6WUBABUzvuyRjoyPfO0Pzra9Qt+4sdx0+7bq9f9FQF9HWKkOUEmxDAopHAcoyNgOSNUHxiljJTV4+q33/y853VviaLUdLNPjhmrsf2tadNsAwbtYux7nwSgHCgiQE7dlGIeY2LLKfMzndft/Ou/vvpo+fel9JNOAEsAaRkW6clXXnko0+ptbeLeNEZlU4CVaqSUIFCILQGN+8ocCAgN+vbeC5//4i/eEnECujnNviWAdMmDHvloyXSeJLSZkRmkpI3S8wLIcHA2QwRF5JlTxkr88+XPeMa7jmUGMfwnGUdrEQGduenMd7iEF29436uDr5oQpi6GmAjsKNgDMYUOIrRG0oFg66d9cnFxAW9mLkA3l79/PyzzlTt3ZhDjr0shkhAGI0gMkSH6kBkBSaD0iYhAYEaIU22yN77whS+sd9xGmL7b0kTcAYD4gTfVK6H+PaUllEIWnkgcco1vQ4iWKVtpHFvvWSaeKRJt9Zd965fgaB2j2xcBHO/e0Ub5Ag/xYQHYghCmyLJ8btA1SgtWUsVOlgES5VKZeV/kH/jgvz76Ez/pih/8gADSXgDxhEu/ug9JftiobLYgETXiSmLaMChSYJYxxVmXUlcgaLTt+R86+yE7j7WtE7cLAhgeS+v+1uOeudV7/8okSOR5Dpw8OVsDIfuyLDHv93KSslRSF5agdnc783VL+JMv83/Q2H+M6x20/o+P+DSWSN1pimrEkYAAa4jgAbxgSmMfaudiVLV/xYXDC+X+m0kf+LGp6KLhEHHfPn5Wr/s7xHAuEdoWmSgmHYLn1kZiQjuqpokSeIHUt1L9ycP+8b1/uxdA3OtY+7b/jGPfsbj/2RsrK/91YUEwwzkI2AhEnVIwGpmmKcTElKMQqaPkKLrm7MGVn7zqmYeu+/KxYlp8m3GA40WcP3vfB91PSjq/KM1qobMrBFKsnRUdnZHOcxw3bZJAVknZ84RfuWrHGf+bAXDxDuTfh1s23QynCt7SRve5BHGKCVJgbghgDIguMIceiVUA7gnCFS3p177w3Ocu3BxmIf2Y9fuBh0PKtXmNIolFp/v5gJyUg1yTDJO2pXVfy0HZVYUuSBLpotf9n7vf8pa1WxvLf3tWCAEAH/flL1e5ypYlydMUQFmQlikhasYqYnA2upnoU4eYuJ1W2/Hr337esepjdJsQwPLRBUxf/sdP/ExMfC4zV2tHVnd4G84CyeJIcnYE0c+pwglJHjENGhKfnCw++d1DAMLbAMt/eyaCIQDt3DJ7gUvxU0CQG0KnpZrTpLuAVAmS01zTJIKXgsThvGqe+eWzz77r7uXlH6vuEN3U3b+4vJy+/PCHzyDCaxAxSK0VkZBKYArMKSeRlShCiM7FtiEXfV0PZn/z7Be+0O8ZDgHu3P3Xe6VHk06FgNdMU1ifcAAAnESArpJZjISFTaFnhCoS4gQ45qFNL4XbRAc4xr77ncGLZ/r9B8YQvED2RWl4I7iYGZ1yFDJjyADYAKdNjRZ/ffb7/u6zexcXBS4t3bn7b6gKCQA96etfv0IRXZBiGkxTm1qIsVDaWxAbExZ1JrUTgL1cGSeEfs5Fj3niE5YAbnJRanmT6vksL8dPPvzhC5O6fV4uxDTLsuRS0nXjy65QmCkthZBAgK0UZFDn3/CznT9iAIQ7Wf8PVQg/kuk/aav24RmLbR5BCIgLnEJd+egsAiCCdYlzSNFsif7FzPyPgJhuSmkcuqk4so6DFwtABTEmQGBGwIHJ6l5eIKIgLQWREIRSmXq2/78fcsEF19yp+P1wXWAZgB5/ySVrAsQbIiISwNrhtkUbg1ZE5ZptJTCYkKIN0X+V6ub0Sx/x2KchAO+9CQoh/ahm3xJAuuy/POrcUuhXdnRxQBFl4F3KACgStkmJpJXiCBBYy75T6p9Hr3jJX/Odit+N9RCmIQAtnLrt3Yn4qy2nkzJI8q6ZMad3Cu7r7BAwjQXCJg9qq6HCKEwv/eL559+kXkX0oyZ2Xn7GGSY27hUJUikFIANfFxMDInFd1VlT1REhuUxnFQiBAdMf7tq1K8Cdit+PpBDu2rcvBEi/XwBO54UqEoCzwVUKeVZKGiAJ6aLrBg6lTrAtu/rgL9yUaOGPwAGGiEtLyXcXHpyCv0eIYb127qRp6w+kxBRDRKnULBLmrmmSs/Vsg/CuB1z48Q/dqfj96ArhXgDxjCuu+LzA9PdKKmUoS0eaaq4OXkOKvcgAgAlC8iLF0IhJ/ayvPPYp9z1eweRmJQA+1rvnG095yibdyV4LOteKlBMcu4N+j5VWY2Ek5HlRCRLsnB8kpb943eaZ1zAA7l9evnPnw48eJxgCEGv9lyDUxW3yg0IqMkxRMUmI9rBGqjKd1x7gIAa/pVNPfp/37hU3e17A3sVFsXt5OV76sEf9b47xN0jKNWCQmdZeGrO+sbqyLrPsnkIqFVK4QmX56/tnnvKO+de9bnzhzp3yyKZNfCyd+ni20Hc/LH73++tlFMGJ55xwOMBZZzEsLcHy4iIuLi/fZshhBsDlxUWC5aNPtrgIxz/e8IS+z/eLsMzL31mLxe/MfvHoAsVLHviIrW10u9nZX3De3zMTAjrd3nXjttVlnhXRu1WMnFjKM6+V8LzHfu5f/3YvgLgxUVa8sfV8/vneZ989E/ITEkGRUl1iSMRQg1Kzvq0vEXn29WzQf1+N4R/u88EPrp947q3VXOq2aGh1a97zUyffe0Z1+JnE4uc7Ze/Mgxvr1Mn01KQwMllHeO/v8S1ff62591nnLC4vVydWNrvJBMAAeNHOneIU1q/zMT6NIa1x4JODazOSYhWL3oUJ4M/vte/D/3z8nM8/8IHq7KO1+uHS//LoF3OKWyilVlHRsRTCtKpSLk1DKWpOSZRKJKkltC4Bpag9iQSdvPXTSnb7M8QhRB9DJMREQlBdN2uubaPIzYi2zX/8aC7Brbcgx+/FL35x57KvXPbEL6+ubdqC3J0hpStrU6FNJQ3JJGUAJqu1Kq6aVLi910XgxOO2TSSFL7XitY1R3oSwfshOVRYjndydy4P1vmHOgfRk3y/c9Q2vXVp2n9i5U+7aty8AAOw96yx9ppl91Mpo5UUdox9mSFZa6g2p5CnrbTXIi+JX7/u5f/mz45z7JhPA8bSkSx74kAcwyneR0etV055GAqdC0MekFG/b8c8XffZEdrh4lD3zRTt3mrmp/fNCZ89sY/BTZ+uTyv7WaUqpdhYxptUMcd5kWeRgRQQEBgLFCQIRVJAmGQDmOuu0iX2upU3MUUqFK6ur67ooDlhfd5Bh0pnf8uwzP/zeb94a6WNDANoDwBfd64F3X+h0/9BD2vGl9VXYAjCzJe8NkCgB8BEhqCKj8qZpU66Uua5u/fZBT2gldfCpGTdVhcjlgY1Rfz4rVg4001H0rlwwxTaD4ogPoWiBear5r8Pijt/Zv7QcAAB2AOBx1s7DIX31gg+dyySexiHcJ8vMjlHbKiD89y1bZn/65I9+dJ1/CBeQNybFaX8z/qotF36VULyIi+If1ibTdz7m3//l2u8qiENEWEp8zM5HAP7i2P5xZvQvayEO+OgnB9pW9LLcGpLXIYreONgjQQgqUhJTDypyjFJSiwhTLYVurXeZyWJudE8CQvS2lQwNx5Qbk7WZVKGu4+He7NyDQwr/69O/+qvP2fOnf2pvDU6AALyP+Fcjpx2t90ciJESUiEqCNnLNM9QT51SekgUCudFU1aAopQ8ex9NRlWXd1sbkFsrcxg5bHSFsBAyalBx7f2i2UDXENG68G3NIj1bvvvzaJYA/2wsgjoXQce/iIuHSUgSAjwDAR644+5y7196/wjNim3X/8kEPfegGf/SjP74I+I9+Sv5OXj4DEAyHcNy8YwCE4dEK2Fft+8yfrY7GL8mV3siNhJW62ph4ny9kpUohTCH4TorxcBV9n4TAnil6zCw6WjXrztrZTml8iI0PMaijjQHJRz8GEswxlqbbrSa1bQ5vrPlNs7NzgmgmW5h55yl7//blvHOnXN60iReXl482alpehsXhkAEAli+5BGEZYHF41nf+XjzrLL6BVO/v7vfjhhkALJ91ltx9ySXuSz/10EfZNrylV5Y8djZdNp2snaTlwvbBbD9GjomElVJaTjElYNxorUCl+eTMmEPrK8yoN66sp/n9Nm22bVXJlKL7dl0RceoqTkoj2xhTZiPXjulwIbC7dfPW/3GfT3/inddT7nAvLNJ+WOabqmvhjwr+4KMsEK5/w+Py5stnP/R5Rqo/cRGIUxKZFLFK/pCPsdMzHQzOyuisgxhlk7wyytSdLO+54GlQ5M3Yth4QkRJx5X2QUshBp0wo0TvrK+tsrvLCbVTNRCqhZrt9qJqGim5xyhElfulB77vg3bfk7n/v3c/pZjR527zJ711oY9ebJnzLN2GTlMXW3sw2RERjskAMdV1X06RkkUBgG73dnudZ1VTQBB5fOlqf0cas3cXkZcYpfbuaxBiTUhxMRyhA4LwKsU4AzggZtgxmjrTe/a8HfvGz79sLi+L6HVBPqCXAe46V4rsl0sNvMNjAi4sCl5fjlY983K8x8DN96+Ra25wSY0xb+zMxcDicYswSUKlRwHg8UqGtYp5lIdcZCiVNTJxIKAbwVQJArTJ2KbkQQldnOmpB3lnnW2sVQApRyHWZlarUqr8xrVel5JM880bZ6b1jzU3/hcZNjKagZmPEuijStn6fL50eMRAA7rn5VFdbyym0ogUIZdmn5JvIEKx1lazaVhyctHxS0fciJRqFRvbyHOrKnqKBf0kS3rMJ9urNRRenwdK3mwmebPo4Pz+nWlcrowsWiLlvqzVQeV63lji1NQGVbYgyJ7p66uzCFW0Vt2qtZoURV9Y1TmM4PIu4KSIPukIql6IvULYAcrK5W1bB2WTz7C8f+Ll/fseFJyiFcCuWiv2exb9w506Jy8vhGw879/yE8BoAXAneXdamsN0gyBBD8MGjMToLIQnnmtaHNiMlKTL6kKKvbdTdvIDK1cmnRD2dJeRIRIhE1JEM3tX1tHE+Fp1uVjVtCyiKyWQSYl7mR6NRMNFEW6yt/psbTRqBFDJm0RBwB5NzdZV0ZedcSsSxPhxtLaqmzRxhk8WQm0yHyrqAjm1sAncp6ZzDBkkBUxcHA5BQljQnAD2E2CYX5nxwXCWGjYi6iJ7mvE8QYCozmiEh0ZEsvjVa040PcGZeFk0MMiQex+jqjpDxFFPCXKbqaWuTQx53CVVglHXEqgMJChIyAdZNdOZQDdOFLIuibn/r4vs/9NsP3LfvkzfW1r/lMIGLi2LXvn3hskc85qVK4WtTDOvBeaWU3MLMV0uhOsG7FFKEqqqN90EA4WGpVEMkVVEUstfpag9gWu8zl2IWEksbo0hCgtYaANADY0qMghAxAUStFAAAEhBvtFW7butOZrIYEU1MvM4peQaOHIMotHRGiKlRsgLGQ5rk2riq1hHYeUytTyGkYDlFn3zw0KYEDXAoSdUROAlBnCsZhaBxCPFQTGkklaSZsoh1iJ0YXFzIMssI7FOIKIVrp5PGNQ1Vzg104tI6q1ebujsoCj3QOmRC3TUyb1/zriOknjEot/SA7iqA75E4zWvETCAJADYawUlka60ll2JPSCEguNd++XFPeuhugMg/ZnPqm3zyhTt3ytM+9KF46c5zF4ngT4OzAEkISdRmimZHrd8QUtkyMz2dZRMXYkdJtUYknCDKpTYCCK0gotpHkTglQ5gGWUcmIWSIaI0SwoUQldDYWo9CZ44EgRACp9H7TtHx3TwrpSCe6c5J27q2MKbTuhA7QkgffNZaG7zzqSxLWUere9oUkWEjSopJibja1JBLBZnQxJyqKvhRYAyUyBOgFYK6697jwGRZpjK9Xk2LmBKYTIxzbbIMRDsNlvs6kyAVhxTFbH8ACVLbuqAGSumtZV4fbB1DinKtmjQzJuv5BHR1UzV5iqGx3tSJS/YRHIdUsaMMKJOIqfJ+WrNvBECrEOczoiLEWCGnc5956l0uPuXDHz7w46CD6aaigXft2xeu2PXY56gY/8rXTcuMSVHipq5EAgq5Uac23o6KrLgu+SiKvEgkRQghIgBGRmCttGTgkNgFJAo1UJDEXhB4EKxWJlMBicHa1iN7guRAxJgAmWJKVCosMaVIzjcbGyuSU0jSGK+NYo+sOUU0eaEsItTet1oaACEhV5lwIcxkUuchoWh80pxYIoIzhJmChMAWBCSVIqc2BDhSTejAZI2YKAOl+LANvSunY7cRvfDOd523XS1IHKltvHp13YUQZ1EyTm07Ic+YY6I6hFgxd8dtS4lTIxRhJGmmmOIYoreSkIWUBsmVpKY9oUFAMjkqY6Th2U7fR0AgQmBnF2ht8tcXPfi/3BOPhZBvFQ4wBKBd+/alSx/+6Mcbod8iCOqmtdHoTHBKEYlS5JS3iRsjZJEpvQ5IGwxps7e+YoSRVDJHxJpjAAZWE9dqoxQ4INKEjoEpIPQSY+NDUNE5kJICxNQqqaONzEoJzLTKXQjovaextSiEGChBq03bUIwR2+BZStUWOksuROdjEkYpnO/1qmvW1/suRRCQYlcpoYVccSmm2vnZGJKP7GpBogso4iS2GhEgxkgOkmujb6XQNHI2SsAwo3TpkreIKEgYrwEFAKfD0zFQSjlG9i55tbXTp47KtDYGBUPR+pAREs4q5Zrgv2URr/AMUQHP1CkZBJaKhBRSRcvJCUZDABMfAwDJnJ2bJ073+tlHP/KjL/rqV6tjhbhvOQ5w3Lf/7w95zL1Tgjf7mGpHsjVlhzr9UouiyLyQQWX5wXXnkYmMT2lLY1tvW3vIGA1KaRCMI6UoJyUFSmU7nU5a6PTagTFrR3yKHgUyQrV1bqElKWrE1JCUQmijHUZnU4QYIE6a1gopqqJT+rLsOqN0CsH6UdtMc2GCoqyaTmufkUgznW7NwYeV8Xq1MZm0Wqo0apqpRIyHmzETpfbapgnXNLVtU6QYMRJJK0nEKkaVqcx1srwhTBsLWRHn8jzce3aTPLk7KAyhm1OFmTeF2pQZdyRU9tLpmk+M2TREw4Ll5qycrlTjVgqIPSXrrjGXCJJXHvBu4pj9VqldRsIQEawz2wkEG1NYCQhQkpAlyCxXasGj0IdCcoEBEtMot+mMzV/7xm8MmekWtwJ2HHOsGPAnIdNJnMKUHZRKCu88O4xRsG8NFqbomDyXQphunjlM6e5SiiJEPszJnkICa+85olRZG7zWKp/1JJyWqukTwMRaMlImb6sFgdAwQhJCsg9pkOtMaoRSCDUZV9NO8CFqpW2monTed2UAjs5bUHFTvzBJK2gaVzvABA54PpBopk3jUgqFT07Nm54aMaRvrK7Nracw3yMJs0pXIEkSh6RA4j27cwUiaJu8VEzOIMq2bd0khmlJQgfG/FAzVrPBByNUQd53JEBaMKpTx5hq6wspUTfOhWubI2mzzkwpxUwOfPVqDNjU7uS7kx50BFsJ3FWAnYykUEo3bYz+iHUrCDAN00khBfa7xJum1gJCmnS0ETbAXWHPHokA7kfFBf5IBPAdrxnyqvf+UyY3kRP7lFIdQ8ggRp9J3YQQBlJQr03JsYDWZNqmGEufwiSmsI5GZ9W07uc54STF8WZVGBSyG0LgrtFYeW8PtxY7WhEhtgEhERFqRSUz10CoOaW2W3bK1rYBiUK0LjFDNzFHjYhS0OUWYp7lxdTblnOjRnNczK21ru4X+SGT/PYjdqLWmombuNhseBs7Rs50SWLj0xhSGwZljxNyUIgzM51SbtgWokvJxxQHRR5GdbVmvesjkKhS4iw4udK0YbYodE9SgwilIdQClb2sGVc5UdJI2ZptQEKWa0GiI+igijxpIPE0gZ0QGiDqKBRoiWxfZalEuvaqamqvC7bZxLTOwDqSMIzsqtBGlvmV27Zt41sbvooAgDwc0t7FRcGLi4KZiRf3imPwMRwOhzQcDomHQ+JjxwLid8TJ3sVFwXwUvTI8VhLu+PfHYM7EzLh3cVFcuHOn5L17xfFrDY/97+j1j5579O+jpdmYGY8pRsjMxEP+znMcV2SHR5EzOBzCd5+Tjx43POHzd+9z9DMA0BCAeO9ecewacPwY+O498fh3w+8idPA77+nodY7OZ3FRwHBIR8MqR48/8X48HBIiACLC8Xdz/Lvj97oTQnPnuNUrheIP8BbijfAm4vf5+/te74dc+MbcF3/A5xs6/4aejW/g2eGHHPeD5vn9nuv7eWDxB3lm7xx3jjvHnePOcee4c9w57hx3jtuuX8CQh7RjeQfu37+fd+zYgQAAu3fvjnCL+iYY9wDgjuXlH2le+/fv5z179sDyj3ge3LydVa6XA7EMi8e+2b9/P1+yYwcCLMNZi2fxjuWj73P//v0MALBnzx6+PbXQgeH3SU26hRwWuPcEh8x/5nFT3gPeErsQEfn1b3/jOSqTuzdt2TLQQh0O3l943iOf+I/MgDdXU6S9e/eKE7nKBRdeOMgKedJoY3WOSBaFMUDGeETEdjphz7Fsp00z6A7c4cMHZyKk0ezMrLr8m99oTj/l5FR0e1l30MHrrrlOhxiid960zRSLspeyLEt1WylImAAglp3SK1TyyNoRGLVTnilL6OZd7vT76J1TzEwMwUqVp/W1EZDwvGV+C0VErMc1VLaC6XTKnc4Aq2oUJ82UB1lfaK1pNB3xyuoqb960VShDLrW+qhpbVL5y/aLPnSxTqFT65pVX2EKZjQjNgaVfXdr4Qe8Gbo3u4Xv37hWIGN/3yY/96uGVA/+rmYw1oaikEo5T+pUL9n3kf+3Z8+nXMu/Bo+CeH4PV79mDu3fvjs961rPKJz/3F57Y7XZ2IYp7cuS7K61LZhbCSBuDa0mIqYs+08r0J2myPqpGyAQLktShFNNo0O+1k6YqbEzlqBqXRNiBQEErFaoKZhjQkZBcZGWOJLhtm2nburEqTSm1kh1RxuATrLarLu92JQN2kTAhqIaIklKKBUL0Kaq2DbpxtiKUIIREJVBmKqsBUJIkyssSrXeQ5ZmvmslMyeWk7HY+X/T7Z3V9Y6qNapUy02mbhsqspLzMqhSLb73uXW9eKYv8E97bz75w9/O+cnzxh8MhLf2AxFx5M+58QsT4wX+96NwY3R9AEq4oBqtaZkhC1gkiKhSvufcjHnw1Ir7l2PHpJrWfPSrv+E/+4g+fveXkU/9rWZQnJc9CCt5QWo6dB89MSQqtOFkbQlgLIfTyrJD9br+u6kkvz4uvKaUqYODBYGb7pJoCAFNoPWSFiSigNjIjIrVmtG6RiIgka6EsI7dVPa0RIWqljZQqiJzouuuua0brI8zLHIzRmBKPELEymebkSFfTpvQpcF7mlGJyrW9ASe289LYZ1zLrz44gMWMKxkjZalPkddv4vMisEIJCGwgwaSnJOQ5RGMoTxFJlekuM8Z4+xPu2tV973dveeFk513v/aeWWD+7atSv8ICKQNxfbBwDeu3dvv64nQyHEYRKoJpNKX3311emUu56ak1JJsFifrq3+zvB1f/CPiHjdiXkGP4J4gb1792qaNf8revekTn+wVQhxtfXOMSaGwBBiKpVQioFBK2O8r0xRlJUQkstS5a2tMyW0y/M8n1bTPhCqFBO3dQOn3e30Ym3lCE8n09QKKQWhSAkMEbKzAX3CpIWSUWUGEljbWuO9y/q9Qdw8v0ltrI9ASinyLEtCChaCSFL0U9e4wdzAVk0donM2MZTdsjfgxBoQQ2ROJAWgQGKkEoCSyXSdaZlCiDFFG1vnUlVVWJQFBeulcz4KEoFItBtr62vIOJFabgeAe4lET/jspV987+ve9rY/e9n5519+/N1d331MN1tTaEROPfE7WuLZRhlMidVkPKoBuPU+1KF1GyzSWEo6dev8pt/7bi+oH+0+w+EQ1ZbuHyegl7koBDNdGVOQ2ihKnHTdtl1MohZSJwBuQ/IbJBDyLJshgjJBalDQxmg82hZT2KSkKoSgzsLCPEyntV5dXUWVZVEKUSipZW4KIEKhpBAIkdumyapxDb4JtL6x0UemXJHmGJLv9How6PcREfCaa68JrrZZ8nFeKz1DimYRYIsAsU1KOUgpRqnkqjRyRUrVcGTXtPWgtlUXlGyVMfLQoYMQo2/qthamzFEpEbO8SK21QSndZlkeVKZCbrIw05+hzGSzWqtVpeTVGOFakuoxgZu/+/O/efMvIyIPeXi0mA/cjKVih8Mh7dq1K/3tB95zTwb470qrb5V5J1nXHuh1e3Wn6GgUcJiJG0nSoCBqXbPjnve/z0WPfcSuqxcXF8Ull1zCN1LEpFf/ye/v5ph+u66qVSnEbJZlEhKMlVYeGLRSSidOjkgkpeT6ZLTqAaEvSAMQhRRTbZvWCEFaSJkLSZO6qSUSQpZlHEMUApCbusGil4u2tcJbFxOnbHVlPQNkkkZOym5hSQhBkkSZd2yILWR5zqTIRBdlrgtOmKLzlhExWGcZgGXipBAp8973Y/B9EkI656uV1ZXDeV7UKSZo6nqGCKFT9lKn32058kiROtW3rQ82CkSUG6N17JYd6uQ5tt4dqZtmJliPzDzSxvRdcJB3ir4SotBCPPZJT3vK3K/f+xUfGwLQvn37bsZawRddhACAsp//WZaZHSHEKKScWutDjF4SYGPynJVUVDeNZ0xYV5Vztd3+lF/5mfd3XCee+EA/yLL40Gcu3J5Cep3zdgzAodftgpQykhB9AAjeu/XgfYYAIARPxqOR9CHOIGARI29ASrppm9S0bRJSEgPrqqlqQPAxRu50OgAAoq4rijEGZlAxRkKBXipF3nqZZabu9wetlJK883o6nlCn2yUEwBADI1JeN43cvHmzjimmlJg5JR+CZxKknPNekKDEHPMi5xBiP4ZQHDlypDc3M5MIcBJTmnobrFFakSQXfWzLTrnNOS+lVgEFuLZ1WOSZMybzMaYmhCicd4GkwE0LC0WMwbetzXWmQ5Fnzrb28ec+8bHqt37tNz9x4qajm0HrTw94zEOetrCw8AwplUiJ55u2OdPa9sy6bk5m5lPX19Zm6rreVmZlV6JUAuWV2085eecZM/d+ydLSUtq7d+8PfI7l5WUCANhYXf9piXQWJlgABjXZWB8zw2EUeK2U5LXSXSOzEL2LzbQy08kGFVmJM/15r7TKBIq2mbYtp+TbtiHmaDtlV+V57pXW6yBACCnWgEG52EqVqUZJ5ZVWXHRKN+j3o5I6aKljluXc63YaYIg+eCRSMUX2/V4/SCXj+mS9RUKQUgQhiG1dhcsuvbytm4knJayUMuR5EWcHM02/228XZufr8Xg8w4lnFuYXNg36M1pJeU0zaa6ZTqrBNddcmxVlgbMzM6mbd8Wg0wtFXoL1nhl50Ol0qCxKVdV17qKXjXPRGI0Cha6t5aa2owj4yj995xueury8HI/7C8SPo/gtLy/Ds17ykhkU8JdKyg4A+2PIlRIYVExBZGUhCKlBABRCbEJCWbdNJzdZrYS8z3m/8NT3//x5TxvBUdbE34fQ4LWvfS08dNcjfmXL5q1nWO9CTMH6EJmk6BplNHJwiVNDSsK0mprJtO7Nzs3NA+DAW6esq1VW5tA0lTBG98q8nMdEufM2D9FntrEJEZXWei7GqMcb69jvz/SRMG+bRpSZ7k0mlZRaFVlutCKtAvsyclLdTtkLMWpOKWfgTAoqgrc5MBaBY6csS+Nab4hEsWXz1k5d1QIR8rIouza44tCBg2pSjTGEmBVFiZPpZLNScqbodLbXdaVbZxtjlDHSyBB9nxHyjdFoAMibjDa+yItJprNua9sSBZRtazPXuJGU0nkfFqQQ7Wg05rquo9H6IT993pM+9upf+43V4XBIN9kKWF5epqWlpfjX7//7F3nv7yaIWEoFUqoohKQYInKCmDiC0ir3PrB1beVCcJPxuFMuFBw59Bj4lxHxd5kZl5aWvi/7X2HuvWf5nXe75tpr1geDfpUSt8rojASqEDx421JRFJsSwMa0rj8UUzrMgLlEIVAACsDGOacB0GOIEiUIpbSJMSktsQrWx6pq2+jDFu+jAIDGWZeRECamMEkJKHHSzbSisls2GBrXhBYYQCIJYuCUZTkLgUCkStvUQmfaeQ4ppgRC6qbX6WFZlFRNJ877ZJiBfHDQuDahEtGwpG63O2lX620JOE2m45IBqizL1rUxxXQ8PhKRpTYqZwAFQHcDgIIZtrWtzdu2ZdJCaaX8pLZyMp70jTGspQyzMzNl0za+3x+c6Z17NQA8b8+ePTfNDBwOh7R79+64/E//sMO2/vnMPIkxEiHF4FgCuipxIpLkbGNjA03slB0ptaqPrKwIJHTG6JJI2qZpnv+OC5Y/hoifuiF7dc+ePQgA/Jl//vj8pi2bysu/fpkvyqwQRGnQHyillCQgblurfeLc++b3nv+UZ77xPwta5n3ve19x2E7Pql3zhBjjCxTorMzyujTSeyYDjJIDm8wIKWVe5nleIcB5b3vP394TEb8mb2oAiZnF3g9fsNS27SwAjBBRMnNgZh84sNFZACSvpIxV01qTZUSIRQgxIlAkKeoQnG3qNp/ZOvNrb73ywn/71l9f9L2w5j17jubrS2UyhNgpClxf2+Atm7aatrHTGCIJFAoSY9u2V3zpS5f9DQDwXt4rFmGRl5eXcXFxkb/b2WzPd36f+L89x+51PHC1f3H/d4Mui/v5+PHwnXLJ373m9b+/oaDS8eOXl5dx/+Ii7zh27+XlZVxeXoazjiOu9xz9OfE5jj0yAABcsmMHLp4QCDrvvPNqAPg8AHz+N/5g+Hnd1H+itDR5rke+9TPMkAMzMwqIKdJ4suHbxs3Ztv0FABjiTfW/L3/0H3YzwDvrpjlkrQ0AmM/MzkippB6NN/JBf2CrSR0gsfPRN5u2bMqrybRz4MABO+gN/GBmpmnaNh9tjLwxRizMz+154sMf84br+7CPc4WLvvCFu00mq3/jXLX5wIEjuGnTFq+1nGZ5Lqq60kWRG+fd1/7vO9/zlOc85jF2YWEBjxw5wje+/vUNL9z+xUXeA3CTom3D4ZBgz7EV3XNCb709xwh7zx5Y+vHrJ+JwOMQdO3bg7t2742//yX9/wNatm99cFEXcWN2Y09pogZhCjJ2QoiJBUFVVyRG+euZZ9z8Hb4oPfsdDHzpgsvuY+YxqWh3x1llE0N1+rzBZliVOCAyGma+01v2VIHxlp98V48lYtnXVdovCM0NjXVxQUo/yIm+ZuZpMjzz5/PPOv+o/VCI59vnzl146f+2hb79HK3PywcMHMMboN81vDjGGFJJXg15hDx1elzGJF55/3lP33RJBruXlZVpcXEy3q9DriQR34VAu7VoK7/rwu59mrfvNxjYD29hSCe3rqh4ggh7M9AGYRNs2Ex/Dz8ibovj97Yff8wKtzMmAuJEnVihE9N4WTWvFpq1b2uC8DjFKH90f7z73vDf+1QXvvE8RzFO7nd5YII2quqk5pTzFxNpkShrlMPFCWcz8OjO//EQxcPxlv//ud1+773VXfLP2k1N6ZYev+Na3VGFUk5dljkK4jfVJiwCbAOJfvPcT//jGyrVXdcqSgNCJGMPKykHs9DZJBJAEECKx9iFwt9eN4Nmsr6+tRvS9bncmVs3U+MYbQbLSGr955MD4ACIegWO5+Dcm0vayl73MLNxz+6n3OPPuQkrJ3/zGN8Sm2c0RFYrpxpqfn9smmuCm55+3+6qbiwCWdi3F4XBI7x3//Xt/Wj11V6nLe+Yqz1vf9kwwM9a1VkiZxuMx1k1jYoiPkD+q4vdnb/+Le02n9bkzSn1TGXNmkrGeTibG5IbbuhXra+tcZEVuW/v5A1+74l3MjH/74b/9/RTTw4NvO8bkHdf4GnMKlHCUZzkEF0xe5Kvcto9889+/65xf/oVn/cuQmZaOBYv27t0rdiPG//dPH/ykD25Xpouglc5XV1fULJJixOlsvyek81zVrfIh/oZr2pTNzxnXOgeCainNpCjMbHARldZjH+125njYt1YIKWdI0rp3IJSQLlfZSeBTSsyKhJ6U/WztD970p1+zTfvRHfc4871Pe9zTDn8/3/pxkXWvhzzgNGnUpzY2JrkNravq1rR91850ByJb2NoKpYTG+EEA+MUfNSbygxjVjh07aGn3UnzcBeddEjw8zmgzAsTrCKjOi/IUIuoaY5rR+qhFgPvTj+jwh9mZ+VelGHHl8KppqiYAQpMXOfeLviiLMnjnhVSCCPG/vfSlL51efPHF8hk//Yz9pui8QQghUECtO1pLoYTJs0ACdXQBBQpBRHN5bl79oQ99yByVnfAfkC+seZ9S2Qgk8MLWTebIeKxdiq7X7ZMymdAm971eFxvfjpFwSiQ3Glu3hLJpXQx1PamF5GuFEK0Qai0lqCbjyVo1ra5OANL7cLBtmyAEtRFx1Qe/2lpboIDNSpmnKp290Sa66K173/XME0UUXL9/LgD05+flYHY2k4qSs74IIZLRhsYb43baNGJldUWP1se3GAJJmXK/zlQWOMz7xp8cOeYA6duutt/wzk86vW5vYX7zHN1YxW9paSm95T3vfL7JzBO3nbQtocBthw8fNBsbG93RxrqaTtYYgCMCxxD8W57yqJ/+yJCH9P73vz8yM8Zm+iZOfBkhFQJRphRzIurHFEEoWfjgZ4ko+OgfetXGkRcsLS2lIR9VUo9+Zvq5RzzpCk7wNgTR6ZXd8V1O2m6no/EEgIXzwacYPAlCjkFJqWiyvk62dRUDSyGk9IH9eFpDa5sBxxC1xBlhxAxJ2iIFOW1UdN73XQgh+ZC8tSUyJwDYUEpVStJh7912Xeq//NCnPzE8rhMBf29Qy8eYlJJHirxc6Xd7B+bm59Z6vV4jpbJa6VYbQ0obd3Mv/PHNEup0tUQxVlIiEaUsM90Y49a6bfIQw9VG6wPM0d0YAsDFxcX0kS99qez1B49r6saGGOaFoPVOr7vS6/WmZVly46bB2XoqpLzyiq9f+9sAgHtgDx/TcvG8XeetCMQ/bqdt6V0ShIgoYBJSrE2mrZJSKKUaIDqQFebX//Stf3nqEi6l4y7LPQA8HA5pIou/SD5dVE/rLVs2bU7Tum4OHzrcSiKWSgcicoSCMiVrwsR5ZkzbtFmWmbbb7dUkBAohKykwHS2EmLIYYyOEvFYrpaUQAWKqlBARkVSM0SfmFIKfFkVmm7r1Gxvj1cl0/Gt/9+H3/s7S0lIa7vlea6rIBaXAHUWqi4BaKFkzs0OgCEQjI/U6IfmbmwD27NnDAAAW66n1boyABpA5L7MWgBtppJqfm9+cZ/koencl3QjZj4jI1do1j8l1tjA7M39EGW1NYQ5LLa3OjOh0e9XC5lM2IgvjrH3Xy84/f3Xv3r10nE0iYmJmesqjnrgXEC6wresRCjTSpF63H1Y31uDwyuEpCSKpBJGgmf6g/+pjEzoufnjPnj383F272ia2r5w21SfG4+mMyXTnyPphss7ldVNV1loZA6vptHWB5UiSrrXWG0rIejzZ8JwSNm1Fo2mdvGfLCayzfsVZC66pBRHWSJQl5JykmEbksRTCEAqyPsp+v+di8nkb2pH19kV//ldvesSxeIY4UQZIKTnLM12WZdHtdjtlUc5JiQtZRvOI1BMK+8S+vKVEwGR9JMfjiairurnu4LX4rSu/TRgFOxvq1dVVHo1Hm9c21rfTD7GNxdLSUrpg34fPyYrid3WuT1GK0Da2OzuzcHKZd/rOuXWGFKrpZFuRF9ctqN6bhsMhLS4uXt+jBwDAPqQ/Sj6MjTIihGgmo1FIzFIqpYMPTUxJIOGhGOLT3vKedz4JEdPwWAYxIvJwOKRnPPZnr1ud+J/3wb15fmZejEeT2el0ovI8VxzYAqe66BagpAhNU8eYUpsXeZJSgQ8ehZBotHFEZIUQUySoiLCbALMsyynP86CEioA80VrlRKSyPCNAIk7ASmoxWR9hr99Vm07e9BJmxu/M9xjBVlMH1tvkY0jA0BqlHQC6xLguBYEgqUxRphO8nTcXB0AAgJleZ1O37Gxp27bvbZztluU2rdUsJC4QsVhbXc2C95p+iOxnZsYsy34DkRYAYaoyXUgpe771kiOHcT1KzLFMMXFw7nce97jHVTt27Pgerfa4HH/WE5/ylbqu/yak0APmCphdkeUuy7MVKWXmvcuAgFAgZkX2ss9//vPqRE/Y0tJRsfAbz3lO9Yvn/cLvohDPP2nr9n+49prrrkLGjpByEIIHQuwwpE3rG+tz1WTSD5xKQXJgtCkylZE2upfn+cAI5aVU2wPHuybGubptTnLeSR98jghFjCnnxOxDsETUtL7RJstQYia1MU1K8Zw3/M1bzzhOnMef07kKJqNRaqqax6NREUOA4GMCokZrKYWUCELe7HWNd+zYgcyMnf7MGVKKsmlad5et28Opp5zKRSfXvV43n52dFXe7293tyXc9bSJ/GADjze99x3lbN5/0CBDwrbZyfSGVMMKMV8crhclMJ4ZEQqlensT7Fs978kd/kI28B4BhOKSfetIj//c3PvPFJ0jVvUuWZ01j2w0EvM46ezcpZUw+TntFd7XodO59xeGrn7O0tPQfMIRLS0vpuAL27Cc87TMA8Jnf+p+/NXNkdcuZvX737ih4gAR5XddKkGiAIcTgrW1dRgQwrUcolSKlMkSBtqOKTtM0OhF6X7V97Jiota69D/fFCOdESMiYfMJYCMIUAqMuFIzWVkNR9ha6Jw8eCgBf37FjB+5f3M+wBFAUOcWIsixLmownrqnr3Dk38tFj6Tsyyw0mDDc7lH1xcZERkf/v8jsfmjgqobAxhfHWuuR98CH6JAJR0S0Jbfqq/AEeP7jws5/dcnjj0GtSTBWklOWdThucR0LM8jyntmlGyEjBh4PtavMHx7GBP8CM5MW9i7Q0f+b4j9/yZ6/Px+M/n5/flOssKyDytrZpU6/To0k1zWxw1JdUX/mtK1/+8+f//D8BwLdPtJePA0OP77qlVy+tA8Bnj/3cbN6/v/qHv32xIPyfSqqVzGQ5A02dbzpKq6RVRvV0ikT6wQDw9v2L+78zdxvQEafIwEYqiZ1uKZDIj6eTMjM5CaLY1A3evMk4RzfJH77z/5ySot+li3xSxpKllDBtphxj0iQFSiWprRtAwi/KG96pe3BpaSk99Kcf9VuC5FmZzC9vQ1U01WRNKWkiiJmy0z20sTGykNKZTdPuee4znvHl85/+9B+K9F3evRyZmfYsL79jVsXz1tdXHiBF5rVSKIzU3geMMWxOiLauRm4ymXRPOuXUVyLiy44t9veIlutnBV3fr39i4Ob6AZzvFwM4RmTxwgsvfOM3Vq9ZlELcW+usBWbOMg3RR87zguq6SbVdnzv23ngPHJXBqWnIA6Az3tVtrXSuGgIkBJCEyGsrq1hNJje3qxoBADKWv0cCTkaksZASSBBJo9AYLdqqScGH8ttXXXV1x/c/L28opWsJl9K7PnDBAyfV5Dl1Wx3RmZQsIKUQ59upJ0KadoryEDDfFZAuvve2u73+hhbn+3XW2HM0COIu+vxF/+3IkfE7AoRiZX11AFP0naJ0KUaf50ZX1jEQTsoyf9Q7P/DuXc960s9duLi4KJZvoAnCcY7wY6bJ/YcCDcfwjuGtF/ytDyGUIfi1lFKIMbaEFF307DlG31px3FE2PNodDUbNmIu8tFUzKZumDr1+j1vXaE6gAdhFTqSM+fFT4fbswWM6VwSA+I5/+H+vYYpPm1bVtaGuBAkq29pOv3n5JREE1d3eDHX7vaKumg8u/c6rD8sb2P0AFz5Sot34PaXUjNa68sELjJBCSCUiriilita3pc5U79B1R/7w7J87ux4Oh3R9xe/71e4/JsMJEb/y7o+9791GmFdtnl8YJcZ2PN3g0cY4EfckGd0GH5rg2qLb6yx97POf/8K5Z589vh5uAG+m2D+f+PuYuElv2bt3QSg8yzkbtNRCk6amaUCQYEQCow0Xs/p4iPyovrq0BPOdWYGZjJwSSak8M2CujQSNCASklRb9mXl5IsEhIjDf+KmcSPR/8OY/6G7adOqrSdFv+uDXSZBOnIRtrPA2ULfT44OHD/um9XJ2ZiaedvL2vd+DCTyO8XtQnha1lmenlNaMyWVZdqUQcsEYJUiQ0Vp3mPgMkcsPXPlv+z983FN4Q40V3v7KV5bHuhbg9xIwIxbmTQzxMgAgYzLR7fekyTMzGld08NpDOSEqpVSDiXesHb7meQDA17vXLRWZow/8yz+dojL6/4jEvM4MCRBolCalFQIitG0LAkiYzIyub8458EJpLaWU1lrrY4zOGJmib/14MpbeeuCjwSV+7XfF2I/0gP9n797O29//d/d66/v/5hWdYv7jDOkl2og1KQVa3xrXtiIvMz+Y7cMpZ9zNPOKRj+w85CEPmd+yecsXDn3j2s8yM8oT2d3i4mL60Cc/tACMzzMqrxpbd40xigglEY0RYTbGNJ5Mp1EKyIB5z5ve9Ca/9Y1b6YZ2/t773e+s7ic++Xefe8wT/wd+7IN/d2IPG0TkYxbD4b3/9P7XIuJfxGCFAna5UdN80IfVlTUxGZFQOm9b6454657xe//fH515n/ueBUWme6PK9VdWDjMgt/1ONxdSkvfBuSZg0cmREcg3lo+sHd6obevPOO1utluWLDXG1vrTxpNpBxDqlFJrlGZkzJu2yYUU+Pp3vnmS5fldpFT39W27opTqhBSiiEIGFzURpuhjQgC5MR5dcdwE23+MIMkYtLYtY4gbAJgrLXMXY4yIMrYxJo5TlHD2uz747vfWdSunk0nW73U8ABJIElJKJ4QSTT2dZip3bdNoH6IREgdSSieFImlUZ2Nj7aSUONNGGw6xioHJWV9oUDXmFI3OKMXoQwjkbCIkhKquf3dpacnt2LFDyBPtR0RM77nwH1+pRDq9dS2kmAQn5uBDL7h4UBtlZaYOc20fliL+2dMf/dRv3lCK1x4A5J07xQfXR69Ybyd36Qm19OVHP/Fz915evpJhSAhHKX737t1pOBxSx4qPrHPzWa3NLu/CKpJs67pOW7dt6dzt7ncPX7/scm6aSq0cWekCwHkkhJtUbe6dh06nO+u9WwcEgYSSSCRliHWelWsrK77IS9HpdK8SSvlrrr7Kbj/ppLCwaU5HtvcmIuCUrCBBRMK2bRtCiCLE0KldszaaTnCmP5hkJtOT8SQoo7goSiSkBMCOmVkqZTGYz10/GqRRxwSOkLA8umAClVK8sT4CBE69bk+kyJtGo/GpKXE0mcFOr5M7660LAZWWiRi1kHIspRgn4KKqq17ZKVkw6izPZAihWl/baHr93qrJsp6t20Hwbt22loUQnSwvUuJUpZQ8CVGToLkU4p889ynP+KchM+1GjMdr3B3F+H3svfcH9s9SEhuhJFSTKdZ1bSVJLstiIEjWmtQZSuvL1icH/viGzD6Go/2FvxnCuT7GXXfJu2tCqY719kUIwMuLl5woCviSHTvwCU94grWt/f0YoBIyU03dmiNraxQDp/H6KJ1y0slyy7btUeaZ2Ziu6auuvsZEZltkBRmtDwUXRkIbJ6ScmNw4EAz9frftdjojJKiAoZqZmd3Yunnz+PCRQ3z5Fd/qBR+n1tlpW7djAWKCjADImQu2JklXZR2zgoRyPJ4oZjY+xCilikYrwSkmZpY+2Lyuq6+etrbwqeMEfdxpNRlPyKgsRh+FNgqRhfcu2Lqpw8xMXyKwHG2MDBKukYQgjFyztl03RttOXlZlXjByckaZKoTYjseTw0Jh1R90Q9kpNgBgCgLrbtlpCSn31imhBPsQQWsdUQinjWYlVKqqauqC7UzG4y+6w5PXDnlIe45zqhNFQF50XpEX5VxkGBijBBN7IFTjydjXtl5gSt0U04Ktmz96/s8+f3JCouZ/6DB67c6d80eq+GrDYrCl0+2yaw66FJ71d0986mN2Ly/HE9qbwPLu3ZGZ6XlPe/YXmMPfaKlm2EflpxPudEsmJGABKaUUzzzzbsXpp5weBJE+dPhQOWkmKJRM0mgusxIkKlVXDVnbBu9cKjqdrOwUseiUHiIXOs/p5LuctkWh2HrwuoOh0HksB6X0yRckSUspRVEU/RBiz1Denx3MbMzOzo5X11fqwUwPUFLufGBAABdciCHp2tu37nrurvZYLOA77yJwDD6GdjqZKomy2zaNq6a17Ha6mcxyHYArQSL2+wPdLXuBAPtGZ1EISSpTKvgYlc6Diw7G1dj3+72s2+0FIkIiJBssA3AGgnSW5yilSEVRBAAWIUTwzrKz1jpvQ1bk80aYLzmgn3vhC1842gPfLShBxxW/uz/i/k9NKZ3LIK5ZW18/fNVVVzEzq2oyJeftel3Xo+lkqrz37/+q+sIFQx5+D+tfPtYePoJ+BQg6WQhxtdR61C06iQBKv3rktXuHQ70HvkcpZGDANo3/dDzauGYyGRVSSLO+uh5QoAzRUYxBeufjlq1baTAzC5u3bI6cuF5fW5XMMZuMxtTvDaZaap84hbpuw+HDh2FjNLLdbtfPzs1lzKlofdvdsnkL9Hs9cfDQgUYQwaDfB0SESTWJAOiNVEJJ2W2athhPxg4QV9fXNzaC8+10MvXT6dTHGHpKqM89/Mz7L//HWMDRCW2dnQNJAoqioEF/EDKTYdPWOacUV1dWWBAVnKKwzgqpVWO0cQGASMpAJL3R+XQ8nYC1VhR5zoPBoAMMgoh8Ag4pcc0xtVoJtWlhE2emoBCilEKyMVpoo0lJNUmc5gnpW6ThOb/2zF+64th6f4dQaf/+/bz34+8/qZ/3Xt26duKdNcFbO5qOpogktmzZwlJK3dTtmJCOWBv+aGnXUthzooP+hKZRn73/g852dfuLK7bS/bw4I4RIuZAyNnXbrccPnf3YRc9ZAkjL8N1e94jIwz1DfO6Tnnuwrid/GFMSKPIgSLG3XpIg1EYLBnARGZSQabY7j/Pz8zw3N2dSip2N9SPl6uqRbuSEUmlZdEq1adOmMDMzA947ZYOrOaU5byvTuIa7/Y7Ztm1LeeTAajhy6EhcX10/GuhREltn8xBjOxj0DUnckmfFtm7ZlTHEVGT5pCjLnmL1jQMHrnzR/e53v2rPnj3fE/vw2kslpVZG1yygElLoMsvbwhiem5kP0QeJFLMiy0TRyUEVynlnlY+BvfUwqcd5axsuVAGz8wtaSiGkFpqkyMtOqedm5jNBzCHYyvpWMLH3zidmoMa20cegnfcnE+M/ZAJ+9vwnPv3yG3LT09LSUkqcniqE6GhpDti6Xe2UvXTGaWeMu51OFTmtCSlJkpz1Prx197lP/MpxrvEfgAjLy7x3cVHkCV+DSm6mGOY39XuQaTUIMXZLk68mUGMD8OIvvvzlg92wHE/kAscAIPRfn/WCtwPAx4QiOTM/AKFFjIF1Na1ICmEybTAhyNpVAAlBCdPeZdvJ47ucfFpdt1O3snK4FpxSW9fQtI3XOptKpbmpxpkpsjkgFZTUMTFEoYzZvn17mFYTu7p+yDbTZuysbzqdzthoU3W7vYPbt26/pijyI1mZsZAiT5z6Sqh96PHpr37xq6/4nlyGY/vi8DWH4cChw3zowLXruTYxpKCs9b5ubbsxWmtb6yohjZ82lYMEVI9qAiavldLTZorra2tsTBbzbt5KgdZG5wXJpKVWmc44pbDBSJnOykBIVgoxUpkcdcqsW+R5V5E6zCm+7EN/c8HTn3neM1eGx/S877F1P/SZCx+ilX5xa1uR59lAaLk1+jDHEbZZ73spJvLWdbRRlx0arbyZmfE46uQ7ux8WxRJAuvvFl+4mEj99XT09NJuVByTSFBGSlqS1lAMmmhaAc+krly8Nh0Pa8z2w9D0AAMkH96dlUYbGNkUIUWtlciO1QUbdukZLQT0EKGJwuXWN9t4plNLMzC70ZmZnutPxuHPouuvkaGMUGFgKKZKSanuKqciyXHrnDCLo6XQCdVPNnHzyyfLkU07xVVXnk8mkl2LaVJZlX0m5HRg2M6ceMGzmBJfHGH9j1V/71Becf/7lP6jwgq8cVJOx6nV6cymmznRcFSHE+cm4gqZpFST2bWMdMHQ31jd0UzUycepYa0UIIcuyXG6aW8gJsWjaVgsiIUhEBBGtbSFBJGZIADCvtM6NNopTDCnFi1OKr5quN2f/4pOf/n+Wl5cjM+PS93HRywPXHXz2TL+/2qaWQfEkhLCeII3Ah4EkHnEI45TCLAnx1y/f/UtHtu7tiqWjHStPsPmX04ce//ger4x+Fvu9S3Dipt1OTi7LQDFyAj8RCKaH2GsTHewJeca5l1552sPh7d888SUuHQWOICJe/PYP/N2bm6p5ZPAheWUqiKFwwZKNViQH/ZmZBR9TawEwWudYI4KzTiJS7PbmekVe2EMrB1cuu+xrYmZm1maUfyu0jRda46SuvVYy1ySi4qPOmE7RoVNPPTlc9rXLlGA0xV3KJqQofAgqIXzNu/gpncx7n/Wkn7v2xpRe2XzS1qoabXxdZ8ZMmqmPzgsiZEBcicwMHDqI5BWprrOuIsI03hhnRkkwQiQpdUSB5F2ogHGUEs9ESFXjpttjhEO5ycqmbsRkNLGDgV0zRn7J1v6i8ZUrn3/pS186PQG9/ANh7P8/kdlwVDTwpiMAAAAASUVORK5CYII=",
}
# bump when the logo choices above change: cached logos are fetched again once
_MAN_VER = 2


def _man_logo(name):
    """Manufacturer logo (data-URI) from the SC wiki, cached. A cached null means
    'tried, none' so we don't re-hit the network."""
    if not name:
        return None
    if name in _LOGO_DATA_OVERRIDE:
        return _LOGO_DATA_OVERRIDE[name]
    if name not in _MAN_IMG:
        if name in _LOGO_FILE_OVERRIDE:
            url = sc_names.wiki_file_logo(_LOGO_FILE_OVERRIDE[name])
        else:
            url = sc_names.wiki_manufacturer_logo(_LOGO_NAME_OVERRIDE.get(name, name))
        _MAN_IMG[name] = sc_names.fetch_data_uri(url, max_bytes=200_000)
    return _MAN_IMG[name]


def _ship_img(rec):
    """The large store render's url: the page loads it."""
    return (rec.get("img_large") or rec.get("img_small")) if rec else None


def _gun_pick(name, api_url=None):
    """URL of the picture for a gun card, chosen once and saved until Update now.
    A hand-pinned wiki file, else a product shot from the gun's wiki page by file
    name, else the item catalogue's image unless it's an action shot, else any page
    file named after the gun. Nothing is saved when nothing is found, so a later run
    tries again."""
    if _GUN_PICK.get(name):
        return _GUN_PICK[name]
    pin = sc_names.GUN_IMG_FILE.get(name)
    u = (pin and sc_names.wiki_file_logo(pin, size=640)) or sc_names.wiki_gun_image(name)
    if not u and api_url:
        import urllib.parse
        fname = urllib.parse.unquote(api_url.split("?")[0].rsplit("/", 1)[-1])
        u = api_url if sc_names.gun_image_score(fname) >= 0 else None
    u = u or sc_names.wiki_gun_image(name, min_score=0) or _gun_page_img(name)
    if u:
        _GUN_PICK[name] = u
    return u


def _gun_img(name, url=None):
    """The gun card picture's url (see _gun_pick). A miss is retried on the next run:
    the wiki gets pages later than the game gets guns."""
    return _gun_pick(name, url)


def _gun_page_img(name):
    titles = [name]
    short = re.sub(r"\s+(Rifle|SMG|LMG|Pistol|Shotgun|Sniper( Rifle)?|"
                   r"Assault Rifle|Energy Assault Rifle|Laser Sniper Rifle)$", "", name).strip()
    if short and short != name:
        titles.append(short)
    if short == name and " " not in name:       # a bare model name: try the wiki's typed titles
        titles += [f"{name} Rifle", f"{name} Pistol", f"{name} SMG", f"{name} Shotgun"]
    for t in titles:
        u = sc_names.wiki_weapon_image(t)
        if u:
            return u
    # the wiki may give the gun another type word: Model-K2 Rifle is its Model-K2 DMR
    hit = sc_names.wiki_search_title(short or name)
    if hit and hit not in titles:
        return sc_names.wiki_gun_image(hit, min_score=0) or sc_names.wiki_weapon_image(hit)
    return None


def _ship_entry(name, count, first=None, last=None, takeoffs=0, aboard=0, seat=0, rank="sessions",
                since=None):
    rec = SHIPS.record_by_name(name)
    man = rec["man"] if rec else ""
    return {"name": name, "man": man,
            "code": (rec.get("code") if rec else "") or "",
            "size": (rec.get("size") if rec else "") or "",
            "role": (rec.get("focus") or rec.get("type") if rec else "") or "",
            "url": (rec.get("url") if rec else "") or "",
            "count": count, "first": first, "last": last, "takeoffs": takeoffs,
            "aboard": aboard, "seat": seat, "rank": rank, "since": since,
            "logo": _man_logo(man), "img": _ship_img(rec)}


def _gun_entry(name, count, meta, reloads=0, carried=0, reloads_known=True):
    gtype, ammo, man, img = ((meta.get(name) or []) + ["", "", "", ""])[:4]
    full = sc_names.weapon_maker_name(man)   # BEHR -> Behring
    return {"name": name, "count": count, "type": gtype, "ammo": ammo, "code": man,
            "man": full, "logo": _man_logo(full), "img": _gun_img(name, img or None),
            "reloads": reloads, "carried": carried,
            # False when the whole scope logged no reloads at all (a build that never
            # wrote ammo-repool events) — the card then shows N/A instead of a bare 0,
            # so "never reloaded" is never confused with "not recorded".
            "reloads_known": reloads_known}


def _view_showcase(v):
    rank, since = v.get("ships_rank", "sessions"), v.get("ships_since")
    ships = [_ship_entry(n, c, (t[0] if t else None), (t[1] if len(t) > 1 else None),
                         (t[2] if len(t) > 2 else 0), (t[3] if len(t) > 3 else 0),
                         (t[4] if len(t) > 4 else 0), rank, since)
             for n, c, *t in v["ships_top"][:3]]
    meta = v.get("gun_meta", {})
    rl, ca = v.get("gun_reloads", {}), v.get("gun_carried", {})
    known = bool(v.get("reloads_total"))
    guns = [_gun_entry(n, c, meta, rl.get(n, 0), ca.get(n, 0), known)
            for n, c, tool in v["weapons_top"] if not tool][:3]
    return {"ships": ships, "guns": guns}


def build_showcase(career, patches, order, eras=None):
    """Top-3 ships + guns with artwork & classification, per patch, era AND career."""
    cstep("retrieving hull & armament imagery from the fleet registry")
    out = {"all": _view_showcase(career)}
    for k in order:
        out[k] = _view_showcase(patches[k])
    for k, v in (eras or {}).items():
        out[k] = _view_showcase(v)
    return out


# ---- list art: pictures for the ranked lists on Flight, Combat, Missions, Economy and
# Blueprints, and the Overview cards. The page holds where each picture lives and the
# browser loads it when it's on screen: the scan downloads nothing, the page stays small,
# and a new render at the source shows up on its own. Sizes are picked in the page.
_WIKI_LEAD = {}         # starcitizen.tools page title -> lead image url, "" when none


_XP_NAMES = {}


def _xp_by_name(name):
    """A fan icon for an item CSR knows by name only: its class from the item catalogue,
    then xparrow-lite's list."""
    if not (XP.ok and ITEMS.ok and name):
        return None
    if not _XP_NAMES:
        for cls, n in sorted(ITEMS.idx.items(), key=lambda kv: len(kv[0])):   # base class first
            if cls in XP.ids:
                _XP_NAMES.setdefault(n, cls)
    cls = _XP_NAMES.get(name)
    return XP.art(cls) if cls else None


def art_src(src):
    """Where a picture lives, compact for the page: ["r", small, large] for an RSI ship
    matrix record, ["w", "a/ab/File.png"] for a starcitizen.tools file (the page asks the
    wiki for the width it needs), ["u", url] for anything else, None for nothing."""
    if not src:
        return None
    if isinstance(src, dict):
        big = src.get("img_large")
        return ["r", src.get("img_small") or big, big] if big else None
    m = re.match(r"https://media\.starcitizen\.tools/(?:thumb/)?(\w/\w\w/[^/?]+)", src)
    return ["w", m.group(1)] if m else ["u", src]


def _wiki_leads(titles):
    """Lead image urls for starcitizen.tools pages, 40 titles a call, cached."""
    import urllib.parse
    todo = [t for t in dict.fromkeys(titles) if t and t not in _WIKI_LEAD]
    for i in range(0, len(todo), 40):
        chunk = todo[i:i + 40]
        try:
            q = urllib.parse.urlencode({"action": "query", "format": "json", "redirects": 1,
                                        "prop": "pageimages", "piprop": "thumbnail",
                                        "pithumbsize": 600, "titles": "|".join(chunk)})
            req = urllib.request.Request("https://starcitizen.tools/api.php?" + q, headers=sc_names._UA)
            d = json.loads(urllib.request.urlopen(req, timeout=20, context=sc_names._SSL).read())
        except Exception:
            return
        back = {}
        for r in d["query"].get("normalized", []) + d["query"].get("redirects", []):
            back[r["to"]] = back.get(r["from"], r["from"])
        for p in d["query"].get("pages", {}).values():
            _WIKI_LEAD[back.get(p.get("title"), p.get("title"))] = (p.get("thumbnail") or {}).get("source") or ""
        for t in chunk:
            _WIKI_LEAD.setdefault(t, "")


def _view_lists(v):
    """The picture-carrying lists of one view as (kind, [names in display order]). A row
    of top_items is a ship when the matrix knows it, else an item."""
    haul = v.get("haul") or {}
    bought = [r[0] for r in v.get("top_items") or []]
    return [
        ("ship", [r[0] for r in v.get("ships_top") or []]),
        ("ship", [r[0] for r in v.get("death_ships") or []]),
        ("ship", [r[0] for r in ((v.get("ship_kills") or {}).get("top") or [])]),
        ("mixed", bought),
        ("gun", [w[0] for w in v.get("weapons_top") or [] if not w[2]]),
        ("item", [w[0] for w in v.get("weapons_top") or [] if w[2]]),
        ("item", [r[0] for r in ((v.get("gear_lost") or {}).get("top") or [])]),
        ("place", [r[0] for r in ((v.get("places") or {}).get("rows") or [])[:15]]),
        ("commodity", [r[0] for r in haul.get("com") or []]),
        ("place", [r[0] + " System" for r in v.get("systems") or []]),
        ("place", [r[0] for r in haul.get("dest") or []]),
    ]


def _views(data):
    for ch in (data.get("ch") or {}).values():
        for acct in (ch.get("acct") or {}).values():
            yield acct.get("career") or {}
            yield from (acct.get("patches") or {}).values()


def _is_system(name):
    return bool(re.search(r"\bSystem$", name or ""))


def _wiki_file(name):
    """art_src for a starcitizen.tools file by name. MediaWiki keeps an upload under the
    md5 of its name, so the path needs no lookup."""
    import hashlib
    import urllib.parse
    n = name.replace(" ", "_")
    h = hashlib.md5(n.encode("utf-8")).hexdigest()
    return ["w", f"{h[0]}/{h[:2]}/{urllib.parse.quote(n)}"]


# A place whose own wiki page has no picture. Systems: their page image is a star map.
# Stations of one design share a picture: every gateway, service station, Onyx facility
# and QV station looks like its siblings.
_SYSTEM_ART = {"Stanton": "Stanton Star Starmap.png", "Pyro": "Pyro star.webp", "Nyx": "Glaciem Ring.png"}
_PLACE_FAMILY = (
    (r"^People's Service Station", ("file", "People'sServiceStation1.png")),
    (r"^Klescher", ("file", "Klescher-facility-02.png")),
    (r"^Onyx Facility", ("page", "Onyx Facility (ASD)")),
    (r"^QV (Extraction|Logistics|Breaker)", ("page", "QV Breaker stations")),
)
_PLACE_ALIAS = {"NB Int. Spaceport": "New Babbage Interstellar Spaceport"}
# The SCU crates goods travel in, by commodity type: the catalogue pictures commodities
# this way too (Titanium is "Cargo - Metal")
_CARGO_CRATE = (
    (r"hydrogen|quantum fuel|\bfuel\b", "Cargo - Gas - Hydrogen.png"),
    (r"astatine|chlorine|fluorine|iodine|nitrogen|\bgas\b", "Cargo - Gas - Astatine.png"),
    (r"medical", "Cargo - Medical Supplies.png"),
    (r"agricultur|fertili", "Cargo - Agricultural Supplies.png"),
    (r"food|spirits|produce|beverage", "Cargo - Non-Perishable Foodstuff.png"),
    (r"scrap|salvage|recycled|construction", "Cargo - Scrap.png"),
    (r"waste", "Cargo - Waste.png"),
    (r"alumin|titanium|iron|copper|gold|tungsten|\btin\b|steel|agricium|laranite|taranite|bexalite|"
     r"borase|hephaestanite|stileron|riccite|lindinium|ouratite|savrilium|cobalt|aslarite|metal",
     "Cargo - Metal.png"),
    (r"potassium|silicon|quartz|diamond|corundum|beryl|\bice\b|sadaryx|carinite|jaclium|mineral|"
     r"hadanite|aphorite|dolivine|janalite",
     "Cargo - Minerals.png"),
)


def _place_titles(n):
    """Wiki page titles to try for a place, most specific first. Mission text names a
    destination in full ("Gaslight at the L2 Lagrange of Pyro V"), the wiki doesn't."""
    n = _PLACE_ALIAS.get(n, n)
    short = re.sub(r"\s+(at the|above|on|near|in orbit of)\s.*$", "", n)
    out = [n, short, re.sub(r"\s*\(.*?\)$", "", short)]
    m = re.match(r"^(\w+) Gateway \((\w+)\)$", short)
    if m:                     # its twins: the same gateway name in the other systems
        out += [f"{m.group(1)} Gateway ({z})" for z in ("Pyro", "Stanton", "Nyx") if z not in m.groups()]
    return list(dict.fromkeys(t for t in out if t))


def _place_art(n):
    """art_src for a place: its wiki page's picture, a system's picture, or its family's."""
    sysname = re.sub(r"\s+System$", "", n)
    if sysname in _SYSTEM_ART:
        return _wiki_file(_SYSTEM_ART[sysname])
    for t in _place_titles(n):
        if _WIKI_LEAD.get(t):
            return art_src(_WIKI_LEAD[t])
    for rx, (how, what) in _PLACE_FAMILY:
        if re.search(rx, n):
            return _wiki_file(what) if how == "file" else art_src(_WIKI_LEAD.get(what))
    return None


def _item_titles(n):
    """Wiki titles for an item the catalogue has no picture of: as named, then without a
    capacity or size tag ("Killshot Rifle Magazine (45 Cap)", "Ship Ammunition - Size 4")."""
    return list(dict.fromkeys([n, re.sub(r"\s*\(.*?\)$", "", n), re.sub(r"\s+-\s+Size \d+$", "", n)]))


def build_list_art(data):
    """{kind: {name: source}} for every picture-carrying list in every view and the
    Overview cards (see art_src). A name with no picture is left out: the page draws the
    list's icon in its place."""
    rows, commodities = set(), set()
    for v in _views(data):
        for kind, ns in _view_lists(v):
            if kind == "commodity":
                commodities.update(ns)
                kind = "item"
            rows.update((("ship" if SHIPS.record_by_name(n) else "item") if kind == "mixed" else kind, n)
                        for n in ns)
    # blueprint sets and size ladders you've started: the core piece, the first owned size
    owned = set()
    for v in _views(data):
        owned.update(r[6] for r in v.get("blueprints") or [] if len(r) > 6 and r[6])
    cat = _bp_catalog_payload() if BPS.ok else None
    bp = {}
    if cat:
        cls_of = {r[0]: r[2] for r in cat["rows"]}
        for name, _c, _w, pcs in cat["sets"]:
            o = sum(1 for _s, k, _n in pcs if k in owned)
            if o:
                core = next((p for p in pcs if p[0] == 1), pcs[0])     # slot 1 is the core
                bp[name] = cls_of.get(core[1])
        for f in cat["fams"]:
            if any(p[1] in owned for p in f[2]):
                bp[f[0]] = cls_of.get(f[2][0][1])
    rows.update(("bp", n) for n in bp)
    # where each subject's picture lives
    picks = {}                                       # (kind, name) -> wiki url or rsi record
    no_pic = [n for k, n in rows if k == "item" and not (ITEMS.ok and ITEMS.image_for(n))]
    _wiki_leads([t for k, n in rows if k == "place" for t in _place_titles(n)]
                + [t for n in no_pic for t in _item_titles(n)]
                + [SHIPS.wiki_title(n) for k, n in rows if k == "ship" and not (SHIPS.record_by_name(n) or {}).get("img_large")]
                + [what for _rx, (how, what) in _PLACE_FAMILY if how == "page"])
    gun_meta = {}
    for v in _views(data):
        for n, m in (v.get("gun_meta") or {}).items():
            if len(m) > 3 and m[3]:
                gun_meta.setdefault(n, m[3])
    for kind, n in rows:
        rec = SHIPS.record_by_name(n) if kind == "ship" else None
        if rec and rec.get("img_large"):
            picks[(kind, n)] = rec
        elif kind == "ship":
            picks[(kind, n)] = _WIKI_LEAD.get(SHIPS.wiki_title(n))
        elif kind == "gun":
            picks[(kind, n)] = _gun_pick(n, gun_meta.get(n))
        elif kind == "item":
            u = (ITEMS.image_for(n) if ITEMS.ok else None) or next(
                (_WIKI_LEAD[t] for t in _item_titles(n) if _WIKI_LEAD.get(t)), None)
            crate = None
            if not u and n in commodities:
                crate = next((f for rx, f in _CARGO_CRATE if re.search(rx, n, re.I)), None)
            picks[(kind, n)] = _wiki_file(crate) if crate else (u or _xp_by_name(n))
        elif kind == "bp":
            c = (bp.get(n) or "").lower()
            picks[(kind, n)] = (ITEMS.imgs.get(c) if ITEMS.ok else None) or XP.art(c)
        elif kind == "place":
            picks[(kind, n)] = _place_art(n)

    out = defaultdict(dict)
    for (kind, n), p in picks.items():
        d = p if isinstance(p, list) else art_src(p)
        if d:
            out[kind][n] = d
    return dict(out)


_ART_TAG = "\u0001art:"


def _pack_images(data):
    """Every data-uri in the page, stored once. Strings are swapped for a tag the page
    swaps back on load: the same ship render sat in every patch view's showcase and
    took half of a 20 MB page."""
    store, seen = [], {}

    def walk(x):
        if isinstance(x, dict):
            return {k: walk(v) for k, v in x.items()}
        if isinstance(x, list):
            return [walk(v) for v in x]
        if isinstance(x, str) and x.startswith("data:image/") and len(x) > 200:
            k = seen.get(x)
            if k is None:
                k = seen[x] = len(store)
                store.append(x)
            return f"{_ART_TAG}{k}"
        return x
    packed = walk(data)
    if store:
        packed["ART"] = store
    return packed


# --------------------------------------------------------------------------- #
#  HTML rendering
# --------------------------------------------------------------------------- #

def render_html(data):
    # Log text rides along in the data (crash errors, notifications); a "</script>" in it
    # would end the page's script early. "<\/" is the same string to JSON.parse and JS.
    wiki = SHIPS.wiki_map() if SHIPS.ok else {}          # ship name -> wiki page title
    if wiki:
        data = dict(data, WIKI=wiki)
    payload = json.dumps(_pack_images(data), separators=(",", ":")).replace("</", "<\\/")
    fonts = sc_names.fetch_google_fonts_embed(cache_file("sc_fonts_embed.css"))
    return (HTML_TEMPLATE
            .replace("/*__FONTS__*/", fonts)
            .replace("/*__SCROLL_CSS__*/", SCROLL_CSS)
            .replace("/*__UPDATE_CSS__*/", sc_update_ui.UPDATE_CSS)
            .replace("/*__UPDATE_JS__*/", sc_update_ui.UPDATE_JS)
            .replace("<!--__TERMINAL__-->", TERMINAL_HTML)
            .replace("__CSR_VERSION__", CSR_VERSION)
            .replace("__CSR_CONTACT__", CSR_CONTACT)
            .replace("/*__DATA__*/", payload))


# --------------------------------------------------------------------------- #
#  Animated "flight-recorder" loading terminal — a full-screen SC-MFD overlay
#  shown in the BROWSER while a scan runs (onboarding + Refresh + Import).
#  Injected into both the dashboard and the onboarding page via <!--__TERMINAL__-->.
#  Exposes window.CSRTerm.start() / .finish(cb).
# --------------------------------------------------------------------------- #
TERMINAL_HTML = r"""
<style>
/* ===== CSR loading terminal — dense SC-MFD HUD (cyan/amber) ===== */
#csrTerm{position:fixed;inset:0;z-index:9000;display:none;align-items:center;justify-content:center;
  padding:16px;background:radial-gradient(130% 120% at 50% -10%,#0a1119,#02040a 72%);
  font-family:'Share Tech Mono',ui-monospace,'Cascadia Mono',Consolas,monospace}
#csrTerm.on{display:flex;animation:ctIn .35s ease}
@keyframes ctIn{from{opacity:0}to{opacity:1}}
#csrTerm *{box-sizing:border-box}
#csrTerm .ct-mfd{position:relative;width:min(1120px,97vw);max-height:95vh;border:1px solid rgba(91,209,230,.32);
  border-radius:14px;overflow:hidden;color:#a9bccd;background:linear-gradient(180deg,#070d15,#04070c);
  box-shadow:0 26px 90px rgba(0,0,0,.75),inset 0 0 100px rgba(91,209,230,.04)}
#csrTerm .ct-mfd::before{content:"";position:absolute;inset:0;pointer-events:none;opacity:.4;
  background-image:linear-gradient(rgba(91,209,230,.12) 1px,transparent 1px),linear-gradient(90deg,rgba(91,209,230,.12) 1px,transparent 1px);
  background-size:32px 32px;mask:radial-gradient(130% 100% at 50% 20%,#000 45%,transparent 82%)}
#csrTerm .ct-mfd::after{content:"";position:absolute;inset:0;pointer-events:none;z-index:8;
  background:repeating-linear-gradient(180deg,rgba(0,0,0,0) 0 2px,rgba(0,0,0,.13) 2px 3px);animation:ctFlick 4.5s infinite steps(60)}
@keyframes ctFlick{0%,97%{opacity:.5}98%{opacity:.24}100%{opacity:.5}}
#csrTerm .ct-sweep{position:absolute;left:0;right:0;height:130px;z-index:2;pointer-events:none;
  background:linear-gradient(180deg,transparent,rgba(91,209,230,.08),transparent);animation:ctSweep 6s linear infinite}
@keyframes ctSweep{0%{transform:translateY(-150px)}100%{transform:translateY(820px)}}
#csrTerm .ct-tick{position:absolute;width:14px;height:14px;border-color:#5bd1e6;z-index:6;opacity:.85}
#csrTerm .ct-tl{top:8px;left:8px;border-left:2px solid;border-top:2px solid}
#csrTerm .ct-tr{top:8px;right:8px;border-right:2px solid;border-top:2px solid}
#csrTerm .ct-bl{bottom:8px;left:8px;border-left:2px solid;border-bottom:2px solid}
#csrTerm .ct-br{bottom:8px;right:8px;border-right:2px solid;border-bottom:2px solid}
#csrTerm .ct-head{position:relative;z-index:5;display:flex;align-items:center;gap:13px;padding:12px 18px 10px;border-bottom:1px solid rgba(91,209,230,.18)}
#csrTerm .ct-chev{width:26px;height:31px;flex:none;filter:drop-shadow(0 0 8px rgba(91,209,230,.55))}
#csrTerm .ct-title b{color:#eaf2f8;font-size:14.5px;letter-spacing:.16em;font-family:'Chakra Petch',system-ui,sans-serif;font-weight:700}
#csrTerm .ct-title small{display:block;color:#5bd1e6;font-size:9px;letter-spacing:.3em;margin-top:2px}
#csrTerm .ct-hd-r{margin-left:auto;text-align:right;color:#6c8093;font-size:9.5px;letter-spacing:.16em;line-height:1.55}
#csrTerm .ct-hd-r b{color:#f0b43c}#csrTerm .ct-hd-r .cx{color:#5bd1e6}
/* Escape hatch — hidden during a healthy scan, revealed when the run FAULTs so a
   dead/closed CSR app can never leave the overlay covering the dashboard. */
#csrTerm .ct-exit{display:none;margin-left:14px;font-family:inherit;font-size:10px;
  letter-spacing:.18em;color:#eb6e6e;background:rgba(235,110,110,.08);cursor:pointer;
  border:1px solid rgba(235,110,110,.45);border-radius:7px;padding:7px 12px;transition:.13s}
#csrTerm .ct-exit:hover{background:rgba(235,110,110,.18);color:#ffd9d9}
#csrTerm.failed .ct-exit{display:block;animation:ctIn .3s ease}
#csrTerm.failed .ct-mfd{border-color:rgba(235,110,110,.4)}
#csrTerm .ct-main{position:relative;z-index:5;display:grid;grid-template-columns:1fr 258px}
/* The feed lives in its own bordered sub-window (StarLogs-style) so the CSR header,
   telemetry and progress stay put while only the log text moves inside the frame. */
#csrTerm .ct-console{padding:13px 14px;border-right:1px solid rgba(91,209,230,.14);height:262px}
/* No overflow clip here: the title and footer deliberately straddle the border, and
   clipping the pane sliced both of them in half. The inner scroller does the clipping
   instead — it needs min-height:0, or a flex child refuses to shrink below its content
   and the feed spills out of the frame. */
#csrTerm .ct-pane{position:relative;height:100%;border:1px solid rgba(91,209,230,.30);
  border-radius:8px;background:rgba(2,6,11,.55);padding:13px 14px 12px;
  display:flex;flex-direction:column;justify-content:flex-end}
/* title + footer sit ON the border, like a labelled frame */
#csrTerm .ct-pane-t,#csrTerm .ct-pane-f{position:absolute;background:#060c14;
  padding:1px 8px;line-height:1.25;font-size:9px;letter-spacing:.22em;
  text-transform:uppercase;white-space:nowrap;z-index:2}
#csrTerm .ct-pane-t{top:-7px;left:13px;color:#5bd1e6}
#csrTerm .ct-pane-t b{color:#eaf2f8;font-weight:600}
#csrTerm .ct-pane-f{bottom:-7px;right:13px;color:#6c8093;letter-spacing:.16em}
#csrTerm .ct-pane-f b{color:#8ba0b2;font-weight:600;font-variant-numeric:tabular-nums}
#csrTerm .ct-scroll{flex:1 1 auto;min-height:0;overflow:hidden;
  display:flex;flex-direction:column;justify-content:flex-end}
#csrTerm #ct-feed{font-size:11px;line-height:1.5;color:#8ba0b2}
#csrTerm #ct-feed .ct-ln{opacity:0;animation:ctLn .1s forwards;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
@keyframes ctLn{from{opacity:0;transform:translateY(2px)}to{opacity:1;transform:none}}
#csrTerm #ct-feed .ct-hl{color:#eaf2f8;font-size:11.5px}
#csrTerm .cx{color:#5bd1e6}#csrTerm .cd{color:#5a6e81}#csrTerm .ca{color:#f0b43c}#csrTerm .cw{color:#dfe9f2}#csrTerm .cg{color:#78de96}#csrTerm .cr{color:#eb6e6e}
#csrTerm .ct-side{padding:11px 13px;display:flex;flex-direction:column;gap:11px}
#csrTerm .ct-sh{font-size:8px;letter-spacing:.22em;color:#5a6e81;margin-bottom:6px}
#csrTerm .ct-sh b{color:#5bd1e6}
#csrTerm .ct-chart{display:flex;align-items:flex-end;gap:3px;height:46px}
#csrTerm .ct-chart i{flex:1;background:linear-gradient(180deg,#5bd1e6,rgba(91,209,230,.2));border-radius:1px;transition:height .22s ease;min-height:2px;height:20%}
#csrTerm .ct-stats{display:grid;grid-template-columns:1fr 1fr;gap:8px}
#csrTerm .ct-stat{border:1px solid rgba(91,209,230,.16);border-radius:7px;padding:6px 9px;background:rgba(91,209,230,.03)}
#csrTerm .ct-stat .k{font-size:7.5px;letter-spacing:.14em;color:#5a6e81}
#csrTerm .ct-stat .v{font-size:15px;color:#eaf2f8;font-variant-numeric:tabular-nums;margin-top:2px}
#csrTerm .ct-stat .v small{font-size:9px;color:#6c8093}
#csrTerm .ct-wave{height:30px;display:flex;align-items:center;gap:2px}
#csrTerm .ct-wave i{width:2px;background:#f0b43c;opacity:.85;border-radius:1px;transition:height .18s}
#csrTerm .ct-tasks{position:relative;z-index:5;display:grid;grid-template-columns:repeat(3,1fr);gap:9px 16px;padding:12px 16px;border-top:1px solid rgba(91,209,230,.16)}
#csrTerm .ct-task .tl{display:flex;justify-content:space-between;align-items:baseline;font-size:8.5px;letter-spacing:.14em;color:#6c8093;margin-bottom:4px}
#csrTerm .ct-task .tl b{color:#8ba0b2;transition:color .2s}
#csrTerm .ct-task.act .tl b,#csrTerm .ct-task.done .tl b{color:#eaf2f8}
#csrTerm .ct-task .tl .tp{color:#5a6e81}
#csrTerm .ct-task.act .tl .tp{color:#f0b43c}#csrTerm .ct-task.done .tl .tp{color:#78de96}
#csrTerm .ct-trail{height:7px;border:1px solid rgba(91,209,230,.22);border-radius:2px;background:rgba(0,0,0,.4);overflow:hidden}
#csrTerm .ct-tfill{height:100%;width:0;background:linear-gradient(90deg,rgba(91,209,230,.4),#5bd1e6);transition:width .3s;box-shadow:0 0 7px rgba(91,209,230,.35)}
#csrTerm .ct-task.act .ct-tfill{background:linear-gradient(90deg,rgba(240,180,60,.45),#f0b43c);box-shadow:0 0 7px rgba(240,180,60,.4)}
#csrTerm .ct-task.done .ct-tfill{background:linear-gradient(90deg,rgba(120,222,150,.45),#78de96);box-shadow:0 0 7px rgba(120,222,150,.4)}
#csrTerm .ct-master{position:relative;z-index:5;display:flex;align-items:center;gap:13px;padding:10px 16px 4px}
#csrTerm .ct-mlabel{font-size:9px;letter-spacing:.2em;color:#6c8093;min-width:58px}
#csrTerm .ct-mrail{flex:1;height:16px;border:1px solid rgba(91,209,230,.3);border-radius:3px;background:rgba(0,0,0,.45);position:relative;overflow:hidden}
#csrTerm #ct-mfill{position:absolute;inset:0 100% 0 0;background:linear-gradient(90deg,rgba(91,209,230,.55),#5bd1e6);box-shadow:0 0 16px rgba(91,209,230,.6);transition:right .3s ease}
#csrTerm #ct-mfill::after{content:"";position:absolute;inset:0;background:repeating-linear-gradient(90deg,transparent 0 11px,rgba(0,0,0,.28) 11px 13px)}
#csrTerm #ct-mpct{color:#f0b43c;font-size:15px;min-width:48px;text-align:right;font-variant-numeric:tabular-nums}
#csrTerm .ct-metrics{position:relative;z-index:5;display:flex;border-top:1px solid rgba(91,209,230,.16);background:rgba(3,6,11,.5)}
#csrTerm .ct-mc{flex:1;min-width:0;display:flex;flex-direction:column;gap:2px;padding:9px 14px;border-right:1px solid rgba(91,209,230,.09)}
#csrTerm .ct-mc:last-child{border-right:0}
#csrTerm .ct-mc .k{font-size:8px;letter-spacing:.16em;color:#5a6e81}
#csrTerm .ct-mc .v{font-size:12.5px;color:#dfe9f2;font-variant-numeric:tabular-nums;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#csrTerm .ct-mc .v.cx{color:#5bd1e6}#csrTerm .ct-mc .v.ca{color:#f0b43c}
@media(max-width:760px){#csrTerm .ct-main{grid-template-columns:1fr}#csrTerm .ct-side{display:none}#csrTerm .ct-tasks{grid-template-columns:repeat(2,1fr)}#csrTerm .ct-metrics{flex-wrap:wrap}}
</style>
<div id="csrTerm"><div class="ct-mfd">
  <span class="ct-tick ct-tl"></span><span class="ct-tick ct-tr"></span><span class="ct-tick ct-bl"></span><span class="ct-tick ct-br"></span>
  <div class="ct-sweep"></div>
  <div class="ct-head">
    <svg class="ct-chev" viewBox="0 0 90 110"><polygon points="45,4 86,58 68,58 45,30 22,58 4,58" fill="#5bd1e6"/>
      <polygon points="45,44 70,78 52,78 45,68 38,78 20,78" fill="#e7edf2" opacity=".85"/>
      <line x1="45" y1="90" x2="45" y2="104" stroke="#5bd1e6" stroke-width="4" stroke-linecap="round"/></svg>
    <div class="ct-title"><b>CITIZEN&nbsp;SERVICE&nbsp;RECORD</b><small>FLIGHT-RECORDER TERMINAL</small></div>
    <div class="ct-hd-r">NODE&nbsp;<b>CSR-01</b>&nbsp;&middot;&nbsp;STANTON<br><span class="cx" id="ct-clock">--:--:--</span>&nbsp;&middot;&nbsp;v__CSR_VERSION__</div>
    <button class="ct-exit" id="ct-exit" type="button" title="Return to your dashboard (ESC)">&#10006;&nbsp;CLOSE</button>
  </div>
  <div class="ct-main">
    <div class="ct-console">
      <div class="ct-pane">
        <span class="ct-pane-t">&#9670;&nbsp; Telemetry Feed &#183; <b>Live</b></span>
        <div class="ct-scroll"><div id="ct-feed"></div></div>
        <span class="ct-pane-f" id="ct-feedcount">standing by</span>
      </div>
    </div>
    <div class="ct-side">
      <div><div class="ct-sh"><b>&#9670;</b> SIGNAL FLUX</div><div class="ct-chart" id="ct-chart"></div></div>
      <div><div class="ct-sh"><b>&#9670;</b> DATA STREAM</div><div class="ct-wave" id="ct-wave"></div></div>
      <div class="ct-stats">
        <div class="ct-stat"><div class="k">FILES</div><div class="v" id="ct-s-files">0<small id="ct-s-total"></small></div></div>
        <div class="ct-stat"><div class="k">RECORDS</div><div class="v" id="ct-s-sess">0</div></div>
        <div class="ct-stat"><div class="k">RATE&nbsp;/s</div><div class="v" id="ct-s-rate">0</div></div>
        <div class="ct-stat"><div class="k">ELAPSED</div><div class="v" id="ct-s-time">0.0s</div></div>
      </div>
    </div>
  </div>
  <div class="ct-tasks" id="ct-tasks"></div>
  <div class="ct-master">
    <div class="ct-mlabel">MASTER</div><div class="ct-mrail"><div id="ct-mfill"></div></div><div id="ct-mpct">0%</div>
  </div>
  <div class="ct-metrics">
    <div class="ct-mc"><div class="k">PHASE</div><div class="v cx" id="ct-m-phase">STANDBY</div></div>
    <div class="ct-mc"><div class="k">CHANNELS</div><div class="v" id="ct-m-chan">LIVE&nbsp;&middot;&nbsp;PTU&nbsp;&middot;&nbsp;TP</div></div>
    <div class="ct-mc"><div class="k">INTEGRITY</div><div class="v ca" id="ct-m-int">NOMINAL</div></div>
    <div class="ct-mc"><div class="k">LINK</div><div class="v cx">127.0.0.1&nbsp;&middot;&nbsp;SECURE</div></div>
  </div>
</div></div>
<script>
window.CSRTerm=(function(){
  var F,mfill,mpct,chart,wave,tasks={},clock,done=false,cb=null,boot=false;
  var prog=0,target=6,raf=0,pollT=0,streamT=0,fxT=0,clockT=0,t0=0,lastDone=0,lastMs=0,lastPhase='';
  var TASKS=[['uplink','UPLINK',0,.05],['registry','REGISTRY',.02,.08],['decrypt','DECRYPT',.05,.10],
             ['parse','PARSE',.10,.85],['compile','COMPILE',.85,.92],['render','RENDER',.92,1]];
  var PH={'linking to fleet registry':['LINKING',1],'parsing flight telemetry':['PARSING',3],
    'locating log files':['SCANNING',1],'merging into archive':['MERGING',3],
    'compiling service record':['COMPILING',4],'embedding hull &amp; armament imagery':['RENDERING',4],
    'embedding hull & armament imagery':['RENDERING',4],'complete':['COMPLETE',5]};
  function $(id){return document.getElementById(id);}
  function clamp(x){return x<0?0:x>1?1:x;}
  function rnd(n){return Math.floor(Math.random()*n);}
  function hex(n){var s='';for(var i=0;i<n;i++)s+='0123456789ABCDEF'[rnd(16)];return s;}
  function build(){
    F=$('ct-feed');mfill=$('ct-mfill');mpct=$('ct-mpct');chart=$('ct-chart');wave=$('ct-wave');clock=$('ct-clock');
    var box=$('ct-tasks');box.innerHTML='';tasks={};
    TASKS.forEach(function(t){var d=document.createElement('div');d.className='ct-task';
      d.innerHTML='<div class="tl"><b>'+t[1]+'</b><span class="tp">0%</span></div><div class="ct-trail"><div class="ct-tfill"></div></div>';
      box.appendChild(d);tasks[t[0]]={el:d,fill:d.querySelector('.ct-tfill'),pct:d.querySelector('.tp')};});
    if(!chart.children.length){for(var i=0;i<11;i++)chart.appendChild(document.createElement('i'));}
    if(!wave.children.length){for(var j=0;j<28;j++){var w=document.createElement('i');w.style.height='6px';wave.appendChild(w);}}
  }
  var HULL=['Drake Cutlass','Anvil Carrack','RSI Polaris','MISC Freelancer','Crusader Intrepid','Aegis Gladius',
    'Origin 400i','Argo MOLE','Banu Merchantman','RSI Zeus','Aegis Reclaimer','Drake Corsair','Anvil Carrack',
    'RSI Constellation','Origin 890 Jump','Drake Cutlass Black','MISC Prospector','Aegis Retaliator','Crusader A2 Hercules',
    'RSI Perseus','Drake Vulture','Origin 300i','Anvil C8X Pisces','Aegis Sabre','Consolidated Nomad'];
  var SYS=['Stanton','Pyro','Nyx','Terra','Magnus','Odin','Castra','Sol','Ellis','Kellog'];
  var LOC=['Port Olisar','Everus Harbor','Lorville','Area18','New Babbage','GrimHEX','Orison','Seraphim Station',
    'microTech','Baijini Point','Klescher Rehabilitation','Ruin Station','Checkmate','the tram platform','a freight elevator'];
  var ITEM=['railgun','warbond ship','armor set','tractor beam','medgun','multi-tool','mining laser','pledged Idris',
    'FPS backpack','entire inventory','favorite helmet','ship weapon','quantum drive','box of laglory','crate of Cruz'];
  function pick(a){return a[rnd(a.length)];}
  // Don't repeat a joke while it's still on screen or fresh in memory. Each template
  // remembers when it was last used; picking prefers anything unseen in the last 30s,
  // and if the pool is exhausted it falls back to whichever line is oldest — so the
  // spacing is always the best the pool allows rather than collapsing to random.
  var NO_REPEAT_MS=30000, lastUsed={};
  function pickFresh(pool, spare){
    var now=Date.now();
    function scan(p){
      // a line never shown yet counts as infinitely old, so it is always eligible —
      // otherwise nothing qualifies as "fresh" during the first 30 s of a scan and
      // the picker degenerates to walking the pool in order
      var fresh=[], oldest=null, at=Infinity;
      for(var i=0;i<p.length;i++){
        var t=(p[i] in lastUsed) ? lastUsed[p[i]] : -Infinity;
        if(now-t>=NO_REPEAT_MS) fresh.push(p[i]);
        if(t<at){ at=t; oldest=p[i]; }
      }
      return {fresh:fresh, oldest:oldest, at:at};
    }
    var a=scan(pool), chosen=null;
    if(a.fresh.length) chosen=a.fresh[rnd(a.fresh.length)];
    else if(spare){                       // this pool is used up — borrow from the other
      var b=scan(spare);
      if(b.fresh.length) chosen=b.fresh[rnd(b.fresh.length)];
    }
    // Nothing eligible: return null rather than repeat. The caller waits a moment and
    // asks again, which makes the 30 s rule absolute instead of best-effort — the only
    // visible effect is an occasional slightly longer gap between lines.
    if(chosen) lastUsed[chosen]=now;
    return chosen;
  }
  // proper thousands grouping — digits only, no hex letters ever
  function grp(n){return String(Math.floor(n)).replace(/\B(?=(\d{3})+(?!\d))/g,',');}
  function auec(){var mags=[999,9999,99999,999999,9999999,49999999];return grp(1+Math.floor(Math.random()*pick(mags)));}
  // The jokes exaggerate, but the NUMBERS have to stay believable or they stop being
  // funny and just read as broken. So each quantity is bounded to a plausible range:
  //   {usd}  real money — a big spender, not a fantasy: $2k–$60k, never millions
  //   {crit} hull left after hitting something at quantum speed: 1–4%
  //   {gm}   distance to the nearest station when stranded: 18–34 Gm
  function usd(){return '$'+grp(2000+rnd(58000));}
  function tok(s){return s.replace(/\{h8\}/g,function(){return hex(8);}).replace(/\{h4\}/g,function(){return hex(4);})
    .replace(/\{auec\}/g,function(){return auec();})
    .replace(/\{usd\}/g,function(){return usd();})
    .replace(/\{crit\}/g,function(){return rnd(4)+1;})
    .replace(/\{gm\}/g,function(){return rnd(17)+18;})
    .replace(/\{p3\}/g,function(){return rnd(23)+1;})
    .replace(/\{n2\}/g,function(){return rnd(99)+1;}).replace(/\{n\}/g,function(){return rnd(9999);})
    .replace(/\{sys\}/g,function(){return pick(SYS);}).replace(/\{loc\}/g,function(){return pick(LOC);})
    .replace(/\{item\}/g,function(){return pick(ITEM);})
    .replace(/\{hull\}/g,function(){return pick(HULL);});}
  var TECH=[
    '<span class="cx">OK</span> <span class="cd">0x{h8}</span> entity resolved &#183; verified across <span class="cw">{n2}</span> shards in <span class="cd">{n}ms</span>',
    '<span class="cd">indexing hull registry</span> <span class="cw">{hull}</span> &#183; loadout port_{h4} <span class="cg">valid</span> &#183; checksum <span class="cd">{h8}</span>',
    '<span class="cd">session</span> <span class="cd">{h8}</span> decoded &#183; <span class="cx">{n2}</span> events tallied &#183; fingerprint <span class="cd">{h8}&#8228;{h4}</span> <span class="cx">match</span>',
    '<span class="cd">telemetry stream</span> chunk {n} &#183; <span class="cx">decoded</span> &#183; buffer {n2}% &#183; region <span class="cw">{sys}</span> <span class="cg">nominal</span>',
    '<span class="cd">cross-referencing patch tags</span> &#183; {n2} manifests &#183; <span class="cx">{n} entries</span> reconciled &#183; clock drift <span class="cd">0.0{n2}s</span>',
    '<span class="cd">de-duplicating flight records</span> &#183; {n} scanned &#183; <span class="cg">{n2} collapsed</span> &#183; archive integrity <span class="cx">100%</span>',
    '<span class="cd">resolving weapon manifest</span> &#183; port hardpoint_{h4} &#183; <span class="cx">{n2}</span> mounts mapped &#183; <span class="cg">ok</span>',
    '<span class="cd">walking quantum log</span> &#183; {n} jumps parsed &#183; drift <span class="cd">{n2}km</span> &#183; frame <span class="cx">{h4}</span> locked',
    '<span class="cd">hashing kill ledger</span> &#183; <span class="cw">{n2}</span> engagements &#183; PvP/PvE split reconciled &#183; <span class="cg">sealed</span>',
    '<span class="cd">reconciling ledger</span> &#183; opening balance <span class="cw">{auec}</span> aUEC &#183; <span class="cx">books balanced</span>',
    '<span class="cd">rebuilding career index</span> &#183; {n2} channels &#183; LIVE / PTU / TP &#183; merge <span class="cg">clean</span>',
    '<span class="cd">verifying signatures</span> &#183; <span class="cx">{h8}</span> &#183; no tampering &#183; chain of custody <span class="cg">intact</span>',
    '<span class="cd">normalising timestamps</span> &#183; {n} records &#183; UTC offset <span class="cd">+0{n2}:00</span> &#183; <span class="cg">aligned</span>',
    '<span class="cd">rebuilding loadout index</span> &#183; {n2} ports &#183; {n} attachments &#183; orphans <span class="cg">0</span>',
    '<span class="cd">scanning container manifests</span> &#183; {n} crates &#183; seal <span class="cx">{h4}</span> &#183; <span class="cg">unbroken</span>',
    '<span class="cd">collating death records</span> &#183; {n2} incidents &#183; cause-of-loss resolved &#183; <span class="cx">filed</span>',
    '<span class="cd">indexing mission contracts</span> &#183; {n} filed &#183; {n2}% closed &#183; ledger <span class="cg">consistent</span>',
    '<span class="cd">verifying archive integrity</span> &#183; {n} blocks &#183; parity <span class="cx">{h4}</span> &#183; <span class="cg">no corruption</span>',
    '<span class="cd">mapping hardpoints</span> &#183; <span class="cw">{hull}</span> &#183; {n2} mounts &#183; size class <span class="cx">S{n2}</span> <span class="cg">ok</span>'
  ];
  var FUN=[
    '<span class="cd">spooling quantum drive for jump to</span> <span class="cw">{sys}</span> &#183; calibration {n2}% &#183; <span class="cx">aligned</span>',
    '<span class="cd">pinging</span> <span class="cw">{loc}</span> &#183; deprecated in patch 3.{p3}, rerouting to <span class="cw">{loc}</span>',
    '<span class="cd">estimating time to</span> <span class="cw">1.0 release</span> &#183; recomputing &#183; <span class="ca">Soon&#8482;</span>',
    '<span class="cd">buffing planet tech to</span> v{n2} &#183; polishing the rocks &#183; <span class="cd">please stand by (again)</span>',
    '<span class="cd">applying server meshing</span> &#183; stitching {n2} shards &#183; status <span class="ca">tentative</span> &#183; do not hold breath',
    '<span class="cd">reticulating splines &#183; herding NPCs at</span> <span class="cw">{loc}</span> &#183; {n2} wandered into the sea',
    '<span class="cd">counting your aUEC</span> &#183; balance <span class="cw">{auec}</span> &#183; still not enough for an <span class="cw">Idris</span>',
    '<span class="cd">bed-logging Citizen</span> &#183; dreams backed up &#183; <span class="cg">consciousness cached</span> to shard',
    '<span class="cd">rendering</span> <span class="cw">890 Jump</span> interior &#183; loading {n2}% &#183; frames located <span class="cx">eventually</span>',
    '<span class="cd">verifying pledge</span> &#183; melting nothing today &#183; wallet <span class="cg">safe</span> &#183; concept ship <span class="ca">on sale</span>',
    '<span class="cd">checking Squadron 42 status</span> &#183; still <span class="ca">When It&#8217;s Done&#8482;</span> &#183; roadmap to the roadmap updated',
    '<span class="cd">calculating server FPS</span> &#183; result: <span class="cw">{n2}</span> &#183; rounding down to 4 &#183; <span class="cd">good enough</span>',
    '<span class="cd">ordering ship at ASOP terminal</span> &#183; retrieval timer <span class="cw">{n2} min</span> &#183; go make a coffee',
    '<span class="cd">tuning quantum boil</span> &#183; fuel at {n2}% &#183; <span class="cd">may explode, may not, thrilling</span>',
    '<span class="cd">syncing wishlist</span> &#183; {n2} concept jpegs &#183; total <span class="cw">{usd}</span> of real money &#183; <span class="ca">please seek help</span>',
    '<span class="cd">boarding tram to</span> <span class="cw">{loc}</span> &#183; tram arriving in {n2}s &#183; tram is <span class="cd">imaginary</span>',
    '<span class="cd">plotting Daymar rally route</span> &#183; {n2} racers &#183; expected survivors <span class="cw">{crit}</span> &#183; <span class="ca">good luck</span>',
    '<span class="cd">reviewing patch notes</span> &#183; <span class="cw">{n2}</span> fixes &#183; {n2} new bugs &#183; net <span class="ca">character building</span>',
    '<span class="cd">deploying to</span> <span class="cw">Pyro</span> &#183; lawlessness {n2}% &#183; loot {n2}% &#183; regret <span class="cw">100%</span>',
    '<span class="cd">wishing you a happy</span> <span class="cw">IAE</span> &#183; warbond total <span class="cw">{usd}</span> &#183; your bank account <span class="cr">disagrees</span>',
    '<span class="cd">buffing NPC aim</span> &#183; now {n2}% &#183; they can see through walls &#183; <span class="cd">as intended</span>',
    '<span class="cd">loading character customizer</span> &#183; still no beards &#183; <span class="ca">on the roadmap since 2016</span>',
    '<span class="cd">queueing for</span> <span class="cw">{loc}</span> elevator &#183; {n2} in line &#183; estimated wait <span class="ca">a patch or two</span>',
    '<span class="cd">consulting the roadmap</span> &#183; item moved to <span class="ca">next quarter</span> &#183; again &#183; <span class="cd">shocking absolutely no one</span>',
    '<span class="cd">counting hours in the</span> <span class="cw">{hull}</span> &#183; mostly spent walking to the elevator &#183; <span class="cd">worth it</span>',
    '<span class="cd">simulating cargo physics</span> &#183; {n2} boxes &#183; {n2} achieved orbit unprompted &#183; <span class="ca">feature</span>',
    '<span class="cd">polling shard population</span> &#183; <span class="cw">{n2}</span> citizens in <span class="cw">{sys}</span> &#183; {n2}% currently stuck in a door',
    '<span class="cd">calculating distance to</span> <span class="cw">{loc}</span> &#183; {gm} Gm &#183; brew something, this will take a while',
    '<span class="cd">indexing your hangar</span> &#183; {n2} ships &#183; {n2} you forgot you owned &#183; <span class="cd">one is still in the wrong system</span>',
    '<span class="cd">restoring insurance claim</span> &#183; expedite fee <span class="cw">{auec}</span> aUEC &#183; or wait <span class="ca">{n2} minutes</span>',
    '<span class="cd">checking gravity at</span> <span class="cw">{loc}</span> &#183; {n2}% nominal &#183; do not jump, you will not come back down'
  ];
  var WARN=[
    'freight elevator unresponsive &#183; attempting manual override &#183; override also stuck',
    'unable to assign power pips &#183; opening engineering menu &#183; menu has despawned',
    'fire detected in engine bay &#183; locating extinguisher &#183; someone left it on the floor &#183; needs recharge',
    'setting jump point &#183; NAV refuses to route &#183; have you tried flying there manually?',
    'hydration critical &#183; Citizen dying of thirst &#183; dispensing <span class="cw">Cruz</span> &#183; vending machine ate your aUEC',
    'error <span class="cw">30000</span> &#183; connection to shard lost &#183; blaming the elevator',
    'ship impounded at <span class="cw">{loc}</span> &#183; reason: existing &#183; fine <span class="cw">{auec}</span> aUEC',
    'tractor beam flung cargo into orbit &#183; recovery odds {n2}% &#183; wishing it well',
    'quantum fuel at <span class="cw">{crit}%</span> &#183; nearest station <span class="cw">{gm} Gm</span> away &#183; this is fine',
    'seat ejected Citizen on spawn &#183; medical bed occupied &#183; respawning at <span class="cw">{loc}</span>',
    'cannot find workaround for bug #{n} &#183; escalating to engineering &#183; <span class="ca">need to wait until next patch</span>',
    'welp, just lost my <span class="cw">{item}</span> to a bug &#183; filing claim #{n} &#183; recovery in next patch <span class="cd">(maybe)</span>',
    'CIG has been notified &#183; issue reproduced &#183; marked <span class="ca">fixed in a future release&#8482;</span>',
    'attempting to exit ship &#183; character stuck in geometry &#183; only fix is <span class="cw">/killself</span>',
    'inventory desync detected &#183; your <span class="cw">{item}</span> is on another shard &#183; please <span class="cw">re-log</span> and pray',
    'elevator arrived without a floor &#183; Citizen introduced to the void &#183; <span class="cd">claim ship at</span> <span class="cw">{loc}</span>',
    'armistice zone disabled &#183; friendly fire enabled &#183; hangar is now <span class="cr">a warzone</span>',
    'long-term persistence wiped &#183; <span class="cw">{item}</span> gone &#183; account reset &#183; <span class="cd">it builds character</span>',
    'cargo clipped through the floor &#183; {n2} SCU lost to the planet &#183; <span class="cd">gravity remains undefeated</span>',
    'ship exploded on hangar spawn &#183; cause: <span class="cd">looked at it wrong</span> &#183; claim timer {n2} min',
    'quantum travel interrupted by <span class="cd">an asteroid that wasn&#8217;t there</span> &#183; hull integrity <span class="cw">{crit}%</span>',
    'medical gown equipped &#183; cannot remove &#183; all armor lost &#183; <span class="cr">this is now your look</span>',
    'sent to <span class="cw">Klescher</span> for a crime you didn&#8217;t commit &#183; sentence: {n2} min of mining',
    'tried to refuel &#183; refueling arm bugged &#183; now stranded <span class="cw">{gm} Gm</span> from anywhere &#183; <span class="cd">soft death imminent</span>',
    'party member fell through the map &#183; VOIP replaced with <span class="cd">radio static</span> &#183; reforming group',
    'pressed <span class="cw">Backspace</span> to respawn &#183; nothing happened &#183; pressed it {n2} more times &#183; still nothing',
    'delivery box refuses to be picked up &#183; mission failed &#183; reputation -{n2} &#183; <span class="cd">the box wins</span>',
    'server meshing replication lag &#183; you are now {n2}s in the past &#183; <span class="cd">enjoy the flashback</span>'
  ];
  function fakeLine(){
    var r=Math.random(), t;
    if(r<.15){
      t=pickFresh(WARN);
      return t ? {html:'<span class="cr">&#9888; '+tok(t)+'</span>',warn:true} : null;
    }
    // if the chosen category has nothing fresh left, borrow from the other
    t = r<.52 ? pickFresh(FUN,TECH) : pickFresh(TECH,FUN);
    return t ? {html:tok(t),warn:false} : null;
  }
  var FEED_MAX=15, feedSeen=0;
  function push(html,hl){var d=document.createElement('div');d.className='ct-ln'+(hl?' ct-hl':'');d.innerHTML=html;
    F.appendChild(d);while(F.children.length>FEED_MAX)F.removeChild(F.firstChild);
    feedSeen++;
    var fc=$('ct-feedcount');
    // Deliberately NOT "showing N/15": the pane only fits ~11 rows, so the buffer
    // count would overstate what you can actually see. Buffer depth + total logged
    // are both true regardless of how tall the frame ends up.
    if(fc) fc.innerHTML='buffer <b>'+F.children.length+'</b> &#183; <b>'+
      feedSeen+'</b> logged';}
  function streamTick(){
    if(done&&prog>=100){streamT=0;return;}
    var L=fakeLine();
    if(!L){                       // every line is still inside its no-repeat window
      streamT=setTimeout(streamTick,400);
      return;
    }
    push(L.html,!!L.warn);
    // Regular lines: 399-631ms — tuned by eye over several passes; slow enough to read
    // a full line without pausing. Warnings hold 2340-3640ms so the joke has time to land.
    var delay=L.warn?(2340+rnd(1300)):(399+rnd(233));
    streamT=setTimeout(streamTick,delay);
  }
  var TAG='<span class="cx">[CSR]</span> <span class="cx">&#9656;</span> ';
  function tick(){prog+=Math.max(.3,(target-prog)*0.06);if(prog>target)prog=target;if(prog>100)prog=100;
    mfill.style.right=(100-prog)+'%';mpct.textContent=Math.round(prog)+'%';
    TASKS.forEach(function(t){var f=clamp((prog/100-t[2])/(t[3]-t[2]));var o=tasks[t[0]];if(!o)return;
      o.fill.style.width=(f*100)+'%';o.pct.textContent=Math.round(f*100)+'%';
      o.el.className='ct-task'+(f>=1?' done':(f>0?' act':''));});
    raf=requestAnimationFrame(tick);}
  function fx(){for(var i=0;i<chart.children.length;i++)chart.children[i].style.height=(12+rnd(80)+ (i===rnd(11)?18:0))+'%';
    var ph=prog/100;for(var j=0;j<wave.children.length;j++){var amp=6+Math.round((2+rnd(22))*(0.4+ph));wave.children[j].style.height=amp+'px';}}
  function fmtClock(){var d=new Date();function p(n){return(n<10?'0':'')+n;}return p(d.getHours())+':'+p(d.getMinutes())+':'+p(d.getSeconds());}
  function poll(){
    fetch('/api/status',{cache:'no-store'}).then(function(r){return r.json();}).then(function(s){
      if(!s)return;var pr=s.progress||{},f=(pr.frac!=null?pr.frac:0);
      var t=Math.min(done?100:99,f*100);if(t>target)target=t;
      var now=Date.now();
      if(pr.total){$('ct-s-files').firstChild.nodeValue=pr.done;$('ct-s-total').textContent=' / '+pr.total;
        var dm=(now-lastMs)/1000;if(dm>0&&lastMs){var rt=Math.max(0,Math.round((pr.done-lastDone)/dm));$('ct-s-rate').textContent=rt;}
        lastDone=pr.done;lastMs=now;}
      if(s.sessions!=null)$('ct-s-sess').textContent=(s.sessions).toLocaleString();
      if(pr.phase&&pr.phase!==lastPhase){lastPhase=pr.phase;var m=PH[pr.phase];
        if(m){$('ct-m-phase').textContent=m[0];
          if(pr.phase!=='complete')push(TAG+pr.phase+(pr.total?(' <span class="cd">'+pr.done+' / '+pr.total+'</span>'):''),true);}}
      if(boot&&s.configured)finish(function(){location.reload();});
    }).catch(function(){});
  }
  function start(opts){build();if(!F)return;boot=!!(opts&&opts.boot);done=false;prog=0;target=6;cb=null;lastPhase='';
    lastDone=0;lastMs=0;t0=Date.now();F.innerHTML='';$('csrTerm').classList.add('on');
    push(TAG+'powering on flight-recorder terminal',true);
    setTimeout(function(){push(TAG+'uplink to fleet registry established',true);},420);
    setTimeout(function(){push(TAG+'ship &amp; munitions registries synced',true);},820);
    cancelAnimationFrame(raf);raf=requestAnimationFrame(tick);
    clearTimeout(streamT);streamT=0;setTimeout(streamTick,900);
    clearInterval(fxT);fx();fxT=setInterval(fx,220);
    clearInterval(clockT);clock.textContent=fmtClock();clockT=setInterval(function(){clock.textContent=fmtClock();
      var e=(Date.now()-t0)/1000;$('ct-s-time').textContent=e.toFixed(1)+'s';},1000);
    clearInterval(pollT);setTimeout(poll,260);pollT=setInterval(poll,450);}
  // The backend got ~20x faster, so a quick refresh finished in about a second and the
  // terminal flashed past showing two lines. For anything the user deliberately asked
  // for, hold it on screen long enough to actually be read; a boot pass gets out of the
  // way immediately, since nobody asked to look at it.
  var MIN_SHOW_MS=3000;
  function finish(done_cb){if(done)return;
    var waited=Date.now()-t0, hold=boot?0:Math.max(0,MIN_SHOW_MS-waited);
    if(hold){ setTimeout(function(){finish(done_cb);},hold); return; }
    cb=done_cb;done=true;target=100;clearInterval(pollT);
    $('ct-m-phase').textContent='COMPLETE';$('ct-m-int').textContent='SEALED';
    setTimeout(function(){clearTimeout(streamT);
      push('<span class="cg">[CSR] &#10004; service record compiled &#8212; sealed</span>',true);
      push('<span class="cd">      opening dashboard&#8230;</span>');
      setTimeout(function(){clearInterval(fxT);clearInterval(clockT);cancelAnimationFrame(raf);if(cb)cb();},820);},340);}
  // Tear the overlay down and hand the page back. Without this a failed scan (most
  // often: the CSR app was closed, so /api/refresh never answers) left the terminal
  // covering the dashboard with no way out.
  function close(){
    clearInterval(pollT);clearTimeout(streamT);clearInterval(fxT);clearInterval(clockT);
    cancelAnimationFrame(raf);
    var el=$('csrTerm'); if(el){el.classList.remove('on');el.classList.remove('failed');}
    done=true;
  }
  function fail(msg){done=true;clearInterval(pollT);clearTimeout(streamT);
    $('ct-m-phase').textContent='FAULT';$('ct-m-int').textContent='DEGRADED';
    push('<span class="cr">[CSR] &#10006; '+(msg||'scan failed')+'</span>',true);
    push('<span class="cd">      press ESC or use the button above to return to your dashboard</span>');
    var el=$('csrTerm'); if(el) el.classList.add('failed');   // reveals the exit button
    if(boot) { var b=$('ct-exit'); if(b) b.textContent='RELOAD'; }
  }
  // ESC always dismisses a FAILED run (never a healthy one — that would strand the scan)
  document.addEventListener('keydown',function(e){
    if(e.key==='Escape'){var el=$('csrTerm'); if(el&&el.classList.contains('failed')) exit();}
  });
  function exit(){ if(boot) location.reload(); else close(); }
  var xb=$('ct-exit'); if(xb) xb.onclick=exit;
  return {start:start,finish:finish,fail:fail,close:close};
})();
</script>
"""


def BOOT_HTML():
    """Minimal page that opens straight onto the loading terminal while the
    first scan runs in the background, then reloads into the dashboard."""
    return (BOOT_TEMPLATE
            .replace("/*__FONTS__*/", sc_names.fetch_google_fonts_embed(cache_file("sc_fonts_embed.css")))
            .replace("<!--__TERMINAL__-->", TERMINAL_HTML)
            .replace("__CSR_VERSION__", CSR_VERSION))


BOOT_TEMPLATE = r"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>CSR · booting…</title>
<style>/*__FONTS__*/ html,body{margin:0;height:100%;background:#02040a}</style></head><body>
<!--__TERMINAL__-->
<script>window.addEventListener('load',function(){
  // A startup pass that reused every log finishes in well under a second, so by the
  // time this page loads the dashboard is often already built. Check first and go
  // straight there rather than flashing the terminal for half a second.
  fetch('/api/status',{cache:'no-store'}).then(function(r){return r.json();}).then(function(s){
    if(s&&s.configured&&!s.busy){ location.reload(); return; }
    CSRTerm.start({boot:true});
  }).catch(function(){ CSRTerm.start({boot:true}); });
});</script>
</body></html>"""


# One scrollbar for every box that scrolls, on the dashboard and the setup page. Don't set
# scrollbar-width or scrollbar-color on an element: Chrome and Edge then ignore the
# ::-webkit-scrollbar rules for it and draw the system bar. scrollbar-width:none is fine.
# Touch-only devices keep their own overlay bars.
SCROLL_CSS = r"""
  :root{color-scheme:dark;--sb-thumb:var(--hover-line,#2b4056);--sb-hover:var(--dim)}
  :root[data-theme="light"]{color-scheme:light;--sb-hover:color-mix(in srgb,var(--muted) 50%,var(--hover-line))}
  @media (any-pointer:fine){
    ::-webkit-scrollbar{width:12px;height:12px;background:transparent}
    ::-webkit-scrollbar-track{background:transparent;margin:var(--sb-inset,0px)}
    ::-webkit-scrollbar-corner{background:transparent}
    ::-webkit-scrollbar-button{display:none}
    ::-webkit-scrollbar-thumb{background:var(--sb-thumb) padding-box;border:3px solid transparent;border-radius:6px}
    ::-webkit-scrollbar-thumb:hover,::-webkit-scrollbar-thumb:active{background-color:var(--sb-hover)}
    @supports not selector(::-webkit-scrollbar){ *{scrollbar-width:thin;scrollbar-color:var(--sb-thumb) transparent} }
  }
"""

HTML_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="referrer" content="no-referrer">
<title>CSR · Citizen Service Record</title>
<link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 90 110'><polygon points='45,4 86,58 68,58 45,30 22,58 4,58' fill='%235bd1e6'/><polygon points='45,44 70,78 52,78 45,68 38,78 20,78' fill='%23e7edf2' opacity='0.85'/><line x1='45' y1='90' x2='45' y2='104' stroke='%235bd1e6' stroke-width='3' stroke-linecap='round'/></svg>">
<style>
/*__FONTS__*/
  :root{
    --font-display:'Chakra Petch','Segoe UI',system-ui,sans-serif;
    --font-mono:'Share Tech Mono',ui-monospace,Consolas,monospace;
    --bg:#070b11; --bg2:#0b1119; --panel:#111a26; --panel2:#0d1622;
    --line:#1d2c3d; --txt:#dbe7f4; --muted:#8fa7bd; --dim:#647a90;
    --amber:#f4a92a; --cyan:#5bd1e6; --green:#4ade80; --red:#ff5468;
    --purple:#b98bff; --orange:#ff9147;
    /* structural (theme-swapped) */
    --track:#0a121c; --track-line:#16222f; --tile:#0c1622; --grid:#152234;
    --hover-line:#2b4056; --sel-chev:7089a1;
    --glow1:#14283a; --glow2:#1a1330;
    --sidebar-bg:rgba(9,13,19,.7); --topbar-bg:rgba(10,14,20,.82);
    --card-shadow:none; --heat-rgb:63,208,230; --hud-grid:rgba(91,209,230,.035);
  }
  :root[data-theme="light"]{
    --bg:#eef2f7; --bg2:#e4eaf1; --panel:#ffffff; --panel2:#f4f8fc;
    --line:#d3dde8; --txt:#17232f; --muted:#5a6b7d; --dim:#93a2b3;
    --amber:#b9770c; --cyan:#0e93a8; --green:#238a4b; --red:#d8384c;
    --purple:#6f45bd; --orange:#d95f22;
    --track:#e7edf4; --track-line:#d3dde8; --tile:#e9eff5; --grid:#dde5ee;
    --hover-line:#9db2c7; --sel-chev:5a6b7d;
    --glow1:#d6e6f6; --glow2:#e7defb;
    --sidebar-bg:rgba(255,255,255,.72); --topbar-bg:rgba(247,250,253,.86);
    --card-shadow:0 1px 2px rgba(23,35,47,.05); --heat-rgb:13,130,150; --hud-grid:rgba(14,147,168,.06);
  }
/*__SCROLL_CSS__*/
  *{box-sizing:border-box}
  html,body{margin:0}
  body{font-family:var(--font-display);color:var(--txt);letter-spacing:.2px;
    background:
      radial-gradient(1000px 500px at 85% -5%, var(--glow1) 0%, rgba(0,0,0,0) 55%),
      radial-gradient(900px 500px at 0% 0%, var(--glow2) 0%, rgba(0,0,0,0) 50%),
      var(--bg);
    min-height:100vh}
  /* subtle HUD grid projected behind everything (fades toward the bottom) */
  body::before{content:"";position:fixed;inset:0;pointer-events:none;z-index:0;
    background-image:linear-gradient(var(--hud-grid) 1px,transparent 1px),
      linear-gradient(90deg,var(--hud-grid) 1px,transparent 1px);
    background-size:48px 48px;
    -webkit-mask-image:radial-gradient(130% 100% at 50% -12%, #000 22%, transparent 72%);
    mask-image:radial-gradient(130% 100% at 50% -12%, #000 22%, transparent 72%)}
  .app{position:relative;z-index:1}
  /* faint CRT scanlines over the whole UI — flight-recorder screen feel, kept
     low enough not to hurt readability */
  .app::after{content:"";position:fixed;inset:0;pointer-events:none;z-index:40;
    background:repeating-linear-gradient(180deg,rgba(0,0,0,0) 0 3px,var(--scan) 3px 4px)}
  :root{--scan:rgba(8,16,22,.12)}
  :root[data-theme="light"]{--scan:rgba(60,90,110,.03)}
  a{color:var(--cyan)}
  a.lk{color:inherit;text-decoration:none;border-bottom:1px dotted transparent;transition:.12s}
  a.lk:hover{color:var(--cyan);border-bottom-color:var(--cyan)}
  .show-name a.lk:hover{color:var(--cyan)}
  /* HUD telemetry readout type — Share Tech Mono */
  .kpi .l,.kpi .s,.tb-sub,.patch-meta,.bar-row .vv,.axis,.tt,.acc-lbl,
  .selwrap>span,.section-title .tag,.row-title .tag,.side-foot,.show-count,
  .show-sub,.chip-c,.brand-sub,.vpill .vc,.frow .fdate,.frow .fsub{font-family:var(--font-mono)}
  .wrap{max-width:1180px;margin:0 auto;padding:0 20px 80px}
  header{padding:30px 0 18px;display:flex;align-items:flex-end;gap:18px;flex-wrap:wrap}
  h1{font-size:26px;margin:0;letter-spacing:.5px;font-weight:800}
  h1 .d{color:var(--amber)}
  .sub{color:var(--muted);font-size:13px;margin-top:4px}
  .who{color:var(--cyan);font-weight:700}
  .spacer{flex:1}
  .gen{color:var(--dim);font-size:11px;text-align:right}

  .hero{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:14px;margin:8px 0 26px}
  .kpi{background:linear-gradient(180deg,var(--panel),var(--panel2));border:1px solid var(--line);
    border-radius:14px;padding:18px 18px 16px;position:relative;overflow:hidden;box-shadow:var(--card-shadow)}
  .kpi::after{content:"";position:absolute;left:0;top:0;height:3px;width:100%;
    background:linear-gradient(90deg,var(--amber),var(--cyan))}
  .kpi::before{content:"";position:absolute;top:9px;right:9px;width:9px;height:9px;
    border-top:1px solid var(--cyan);border-right:1px solid var(--cyan);opacity:.45}
  .kpi .v{font-size:30px;font-weight:800;line-height:1;letter-spacing:.5px}
  /* Overview snapshot: four headline tiles, then a strip of supporting numbers.
     Eight equal tiles used to wrap into a lopsided 6 + 2. */
  .snap .hero{grid-template-columns:repeat(auto-fit,minmax(210px,1fr))}
  .minis{display:grid;grid-template-columns:repeat(auto-fit,minmax(178px,1fr));gap:10px;margin:12px 0 26px}
  .mini{display:flex;align-items:center;gap:10px;padding:11px 14px;border-radius:10px;
    background:var(--panel2);border:1px solid var(--line);position:relative;overflow:hidden}
  .mini::before{content:"";position:absolute;left:0;top:0;bottom:0;width:2px;background:var(--cyan);opacity:.55}
  .mini .mi{display:flex;align-items:center;color:var(--cyan);flex:none}
  .mini .mi .csr-ic{width:20px;height:20px;stroke-width:1.6}
  .mini .mv{font-size:19px;font-weight:800;font-variant-numeric:tabular-nums;letter-spacing:.4px}
  .mini .ml{font-size:10.5px;text-transform:uppercase;letter-spacing:.6px;color:var(--muted);
    margin-left:auto;text-align:right;line-height:1.25}
  .mini.na{opacity:.72}.mini.na::before{background:var(--line)}
  .mini.na .mv{color:var(--dim);font-size:16px}.mini.na .mi{color:var(--dim)}
  .kpi.warn .v{color:var(--amber)}
  .kpi.bad .v{color:var(--red)}
  /* a stat this patch's game build never recorded — muted so it reads "absent", not "zero" */
  .kpi.na .v{color:var(--dim);font-size:24px}
  .kpi.na::after{background:linear-gradient(90deg,var(--line),transparent)}
  .kpi .l{font-size:11px;text-transform:uppercase;letter-spacing:.7px;color:var(--muted);margin-top:8px}
  .kpi .s{font-size:11px;color:var(--dim);margin-top:3px}

  .section-title{font-size:13px;text-transform:uppercase;letter-spacing:1.2px;color:var(--muted);
    margin:30px 0 12px;display:flex;align-items:center;gap:10px}
  .section-title::before{content:"▲";color:var(--cyan);font-size:9px}
  .section-title .tag{color:var(--dim);font-weight:400;text-transform:none;letter-spacing:0;font-size:11px}

  .showcase{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}
  @media(max-width:720px){.showcase{grid-template-columns:1fr}}
  .show-card{background:linear-gradient(180deg,var(--panel),var(--panel2));border:1px solid var(--line);
    border-radius:14px;overflow:hidden;display:flex;flex-direction:column}
  .show-img{height:132px;background-size:cover;background-position:center;position:relative;
    overflow:hidden;background-color:var(--tile)}
  /* periodic cyan light sweep across the art (flight-recorder scanner) */
  .show-img::after{content:"";position:absolute;top:-25%;bottom:-25%;width:46%;left:-60%;z-index:1;
    pointer-events:none;transform:skewX(-16deg);
    background:linear-gradient(90deg,transparent,rgba(120,220,245,.16),transparent);
    animation:hudsweep 6s ease-in-out infinite}
  @keyframes hudsweep{0%{left:-60%}55%,100%{left:165%}}
  @media(prefers-reduced-motion:reduce){.show-img::after{animation:none;display:none}}
  .show-img.placeholder{display:flex;align-items:center;justify-content:center;font-size:44px;
    background:radial-gradient(120px 80px at 50% 40%,var(--panel),var(--tile))}
  /* manufacturer logo badge (bottom-right of the art) — on a light "placard" so
     the many dark-coloured maker logos (Anvil, Drake, MISC, Origin, K&W…) stay
     visible on both dark and light dashboards */
  /* light placard for BOTH themes (dark maker logos need a light backing); the
     badge stays the same size but the logo fills more of it */
  .show-logo-badge{position:absolute;right:10px;bottom:10px;z-index:2;height:54px;min-width:58px;max-width:162px;
    display:flex;align-items:center;justify-content:center;padding:4px 9px;border-radius:11px;
    background:linear-gradient(180deg,#fbfcfe,#eef2f7);border:1px solid rgba(255,255,255,.55);
    box-shadow:0 4px 14px rgba(0,0,0,.45),inset 0 0 0 1px rgba(120,150,180,.12)}
  .show-logo-badge img{max-height:46px;max-width:150px;object-fit:contain;display:block}
  .show-rank{position:absolute;top:9px;left:9px;background:rgba(6,12,18,.82);color:var(--amber);
    font-weight:800;font-size:12px;padding:3px 9px;border-radius:20px;border:1px solid #2b4056}
  .show-tag{position:absolute;top:9px;right:9px;background:rgba(6,12,18,.82);color:var(--cyan);
    font-size:10px;padding:3px 8px;border-radius:20px;text-transform:uppercase;letter-spacing:.5px}
  .show-body{padding:12px 14px 14px;position:relative}
  .show-man{position:absolute;top:12px;right:12px;font-family:var(--font-mono);font-size:10px;font-weight:700;
    letter-spacing:.08em;color:var(--cyan);border:1px solid var(--line);border-radius:6px;padding:3px 7px;
    background:var(--tile);white-space:nowrap}
  /* real manufacturer logo (from the SC wiki) in the maker sub-line */
  .show-sub.logo{margin-top:5px;min-height:26px;display:flex;align-items:center}
  .show-logo{height:23px;max-width:150px;object-fit:contain;object-position:left center;display:block}
  :root[data-theme="light"] .show-logo{filter:brightness(0) saturate(0) opacity(.72)}
  .show-name{font-weight:800;font-size:16px;line-height:1.15;padding-right:46px}
  .show-sub{color:var(--muted);font-size:12px;margin-top:2px}
  .show-count{color:var(--amber);font-size:13.5px;margin-top:8px;font-weight:700}
  .show-count.g{color:var(--cyan)}
  /* flight-recorder HUD chips: take-offs + first/last flown */
  .mchips{display:flex;flex-wrap:wrap;gap:6px;margin-top:8px}
  .mchip{display:flex;flex-direction:column;gap:1px;padding:4px 8px 4px 9px;position:relative;
    border:1px solid var(--track-line);border-left:2px solid var(--cyan);border-radius:4px;
    background:rgba(91,209,230,.05)}
  .mchip.to{border-left-color:var(--amber);background:rgba(240,180,60,.06)}
  .mchip .mk{font-family:var(--font-mono);font-size:8.5px;letter-spacing:.12em;color:var(--muted)}
  .mchip .mv{font-family:var(--font-mono);font-size:12.5px;color:var(--txt);font-variant-numeric:tabular-nums;line-height:1.15;font-weight:600}
  .mchip.to .mv{color:var(--amber)}
  /* data the game build never recorded — muted so it reads as "absent", not "zero" */
  .mchip.na{border-left-color:var(--line);background:transparent}
  .mchip.na .mv{color:var(--dim);font-weight:500}
  .bar-row .vv .vv-u{font-family:var(--font-mono);font-size:9.5px;color:var(--dim);letter-spacing:.06em}
  .bar-row .bsub .mchips{margin-top:5px}
  /* machine spec sheet — a read-out panel, one row per component */
  .specs{display:grid;grid-template-columns:repeat(auto-fit,minmax(238px,1fr));gap:1px;
    background:var(--line);border:1px solid var(--line);border-radius:10px;overflow:hidden}
  .spec{display:flex;flex-direction:column;gap:3px;padding:11px 14px;background:var(--panel)}
  .spec .sk{font-family:var(--font-mono);font-size:8.5px;letter-spacing:.14em;
    text-transform:uppercase;color:var(--muted)}
  .spec .sv{font-size:13.5px;color:var(--txt);font-weight:600;line-height:1.3;word-break:break-word}
  .spec .ss{font-family:var(--font-mono);font-size:10px;color:var(--dim)}
  .spec.na .sv{color:var(--dim);font-weight:500}
  /* dated list of hardware / driver changes */
  .tline{display:flex;flex-direction:column;gap:0;margin-top:2px}
  .tev{display:flex;gap:12px;align-items:baseline;padding:8px 2px;border-bottom:1px dashed var(--line)}
  .tev:last-child{border-bottom:0}
  /* filler rows that keep a paged list the same height on its short last page */
  .tev.ghost{border-bottom-color:transparent;pointer-events:none}
  .tev .td{font-family:var(--font-mono);font-size:11px;color:var(--amber);
    white-space:nowrap;min-width:88px;font-variant-numeric:tabular-nums}
  .tev .tw{font-size:12.5px;color:var(--txt)}
  .tev .tv{font-family:var(--font-mono);font-size:11px;color:var(--dim);margin-left:auto;
    white-space:nowrap;padding-left:10px}
  /* crash rows: line 1 = when · where · verdict, line 2 = what happened + a details toggle.
     Both lines stay on one line each (ellipsis) so every row, ghost padding included,
     is the same height and the card does not move between pages. */
  .tev.crow{--cin:132px;flex-direction:column;align-items:stretch;gap:3px}
  .crow .cl1,.crow .cl2{display:flex;gap:12px;min-width:0}
  .crow .cl1{align-items:baseline}
  /* fixed stamp column: line 2 and the details indent to exactly where line 1's text starts */
  .crow .td{flex:none;width:120px;min-width:120px}
  .crow .cl2{align-items:center;min-height:24px;padding-left:var(--cin)}
  .crow .cl1{align-items:center}
  .crow .cl1 .tw .cs{color:var(--dim)}
  .crow .cl1 .tv{flex:none;white-space:nowrap}
  .crow .cl1 .tw{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:var(--muted)}
  .crow .cs{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;
    font-size:12px;color:var(--dim)}
  .crow .cdet{width:auto;flex:none;padding:0 9px;line-height:20px;font-size:11px}
  .crow .cdt{display:grid;grid-template-columns:max-content minmax(0,1fr);gap:3px 14px;
    margin:6px 0 2px var(--cin);padding:8px 11px;border-left:2px solid var(--line);background:var(--panel);
    font-family:var(--font-mono);font-size:10.5px;color:var(--txt)}
  .crow .cdt[hidden]{display:none}
  .crow .cdt .dk{color:var(--dim);letter-spacing:.08em;text-transform:uppercase;font-size:9.5px}
  .crow .cdt .dv{min-width:0;overflow-wrap:anywhere}
  .card h3 .cclr{width:auto;display:inline;padding:1px 8px;font-size:11px;line-height:1.4;
    text-transform:none;letter-spacing:.03em}
  /* "Your last crash": the where/phase line, same look as a row's line 1 text */
  .cwhere{font-size:13.5px;color:var(--muted);margin:2px 0 8px}
  /* phone widths: stamp + verdict on line 1, where/when on its own line, then the
     sentence (up to two lines). The sentence box is always two lines tall so the
     ghost rows still match. */
  @media (max-width:600px){
    .tev.crow{--cin:0px}
    .crow .cl1{flex-wrap:wrap;row-gap:2px}
    .crow .td{width:auto;min-width:0;order:1}
    .crow .cl1 .tv{order:2}
    .crow .cl1 .tw{order:3;flex:0 0 100%}
    .crow .cs{white-space:normal;display:-webkit-box;-webkit-box-orient:vertical;-webkit-line-clamp:2;
      line-height:17px;min-height:34px}
    .crow .cdt{margin-left:0}
  }
  /* "What has crashed you": yours to fix | Star Citizen bugs. Each row is a button that filters
     Every crash; stacks under 700px. */
  .cbcols{display:grid;grid-template-columns:1fr 1fr;gap:6px 28px}
  .cbcol{min-width:0}
  .cbh{font-family:var(--font-mono);font-size:10.5px;text-transform:uppercase;letter-spacing:.14em;
    color:var(--cyan);margin:6px 0 2px}
  .tev.cbrow{flex-direction:column;align-items:stretch;gap:2px;--cbi:56px}
  .cbrow .cbtn{display:flex;gap:12px;align-items:baseline;width:100%;padding:0;margin:0;border:0;
    background:transparent;font:inherit;color:inherit;text-align:left;cursor:pointer}
  .cbrow .cbtn:hover .tw{color:var(--cyan)}
  .cbrow .td{min-width:44px;flex:none}
  .cbrow .tw{min-width:0}
  .cbrow .cbq{color:var(--green)}
  .cbrow .cbsub{padding-left:var(--cbi);font-size:11.5px;color:var(--dim);overflow-wrap:anywhere}
  .cbrow .cbw{width:auto;display:inline;padding:0 7px;font-size:11px;line-height:1.5;letter-spacing:.03em}
  @media (max-width:700px){
    .cbcols{grid-template-columns:1fr}
    .cbrow .cbtn{flex-wrap:wrap;row-gap:2px}
  }
  /* configuration health check — diagnosis rows, never tuning advice */
  .chk{display:flex;gap:11px;align-items:flex-start;padding:11px 13px;border-radius:9px;
    border:1px solid var(--line);border-left:3px solid var(--dim);background:var(--panel);margin-top:9px}
  .chk .ci{flex:0 0 auto;width:19px;height:19px;color:var(--dim);margin-top:1px}
  .chk .ci svg{width:19px;height:19px}
  .chk .ct2{font-size:13.5px;color:var(--txt);font-weight:600;margin-bottom:2px}
  .chk .cd{font-size:12.5px;color:var(--muted);line-height:1.6}
  .chk.bad{border-left-color:#ff5468} .chk.bad .ci{color:#ff5468}
  .chk.warn{border-left-color:var(--amber)} .chk.warn .ci{color:var(--amber)}
  .chk.ok{border-left-color:#4ade80} .chk.ok .ci{color:#4ade80}
  /* current graphics settings, shown as raw values (the tier names aren't knowable) */
  .setg{display:grid;grid-template-columns:repeat(auto-fit,minmax(176px,1fr));gap:7px;margin-top:4px}
  .setg .st{display:flex;justify-content:space-between;gap:10px;align-items:baseline;
    padding:7px 11px;border:1px solid var(--line);border-radius:7px;background:var(--panel2)}
  .setg .st b{font-family:var(--font-mono);font-size:12.5px;color:var(--cyan);font-weight:600}
  .setg .st span{font-size:11.5px;color:var(--muted)}
  /* live crash / disconnect alerts — fixed so they land wherever you're reading */
  #alerts{position:fixed;right:18px;bottom:18px;z-index:900;display:flex;flex-direction:column;
    gap:9px;max-width:min(430px,calc(100vw - 36px))}
  .alert{display:flex;gap:11px;align-items:flex-start;padding:13px 14px;border-radius:11px;
    border:1px solid var(--line);border-left:3px solid var(--amber);
    background:var(--panel);box-shadow:0 10px 30px rgba(0,0,0,.42);animation:alertIn .26s ease-out}
  @keyframes alertIn{from{opacity:0;transform:translateY(10px)}to{opacity:1;transform:none}}
  .alert.bad{border-left-color:#ff5468}
  .alert .ai{flex:0 0 auto;width:20px;height:20px;color:var(--amber);margin-top:1px}
  .alert.bad .ai{color:#ff5468}
  .alert .ai svg{width:20px;height:20px}
  .alert .at{font-size:13.5px;font-weight:700;color:var(--txt);margin-bottom:3px}
  .alert .ad{font-size:12px;color:var(--muted);line-height:1.55}
  .alert .ax{margin-left:auto;background:none;border:0;color:var(--dim);cursor:pointer;
    font-size:17px;line-height:1;padding:0 2px}
  .alert .ax:hover{color:var(--txt)}
  .alert .amore{margin-top:7px;font-family:var(--font-mono);font-size:10.5px;color:var(--dim)}
  /* ---- watchdog: scanner head + per-channel status lights ---- */
  /* A dot alone reads as decoration. The sweeping bar is the thing that says "this is
     running right now", and it is the first element in the card for that reason. */
  .wscan{border:1px solid var(--line);border-radius:10px;background:var(--panel2);
    padding:14px 16px;margin-bottom:13px}
  .wscan-top{display:flex;align-items:center;gap:11px;flex-wrap:wrap}
  .wscan .wdot{width:11px;height:11px;border-radius:50%;background:#4ade80;flex:none;
    animation:sPulse 1.9s ease-out infinite}
  .wscan.hot .wdot{background:var(--amber);animation-duration:.85s}
  .wscan.dead .wdot{background:#5a6e81;animation:none}
  .wscan .wst{font-family:var(--font-display);font-size:15px;letter-spacing:.02em;color:var(--txt)}
  .wscan.hot .wst{color:var(--amber)}
  .wscan .wsub{font-family:var(--font-mono);font-size:11px;letter-spacing:.07em;
    color:var(--dim);margin-left:auto}
  .wtrack{position:relative;height:5px;border-radius:3px;overflow:hidden;margin-top:12px;
    background:rgba(120,150,180,.14)}
  .wtrack::after{content:"";position:absolute;top:0;bottom:0;width:34%;border-radius:3px;
    background:linear-gradient(90deg,transparent,#4ade80,transparent);
    animation:wsweep 2.6s cubic-bezier(.5,0,.5,1) infinite}
  .wscan.hot .wtrack::after{background:linear-gradient(90deg,transparent,var(--amber),transparent);
    animation-duration:1.15s}
  .wscan.dead .wtrack::after{animation:none;opacity:.25;
    background:linear-gradient(90deg,transparent,#5a6e81,transparent)}
  @keyframes wsweep{0%{left:-34%}100%{left:100%}}
  @media(prefers-reduced-motion:reduce){
    .wtrack::after{animation:none;left:0;width:100%;opacity:.5}
    .wscan .wdot{animation:none}}
  .slights{display:grid;grid-template-columns:repeat(auto-fit,minmax(232px,1fr));gap:10px}
  .slight{display:flex;align-items:center;gap:12px;padding:13px 15px;border-radius:9px;
    border:1px solid var(--line);background:var(--panel2);font-family:var(--font-mono)}
  .slight .dot{flex:0 0 auto;width:10px;height:10px;border-radius:50%;background:var(--dim);
    box-shadow:0 0 0 0 rgba(0,0,0,0)}
  .slight.live .dot{background:#4ade80;animation:sPulse 1.9s ease-out infinite}
  .slight.idle .dot{background:var(--cyan);opacity:.75}
  .slight.off  .dot{background:#5a6e81;opacity:.5}
  @keyframes sPulse{0%{box-shadow:0 0 0 0 rgba(74,222,128,.55)}70%{box-shadow:0 0 0 7px rgba(74,222,128,0)}
    100%{box-shadow:0 0 0 0 rgba(74,222,128,0)}}
  .slight .sn{font-size:13.5px;color:var(--txt);font-weight:700;letter-spacing:.05em}
  .slight .sm{margin-left:auto;text-align:right;font-size:11px;color:var(--dim);line-height:1.5}
  .slight .sm b{color:var(--txt);font-weight:700;letter-spacing:.04em}
  .slight.live .sm b{color:#4ade80}
  .wbar{display:flex;flex-wrap:wrap;gap:9px;margin-top:12px}
  .wbar span{font-family:var(--font-mono);font-size:11px;letter-spacing:.06em;color:var(--dim);
    border:1px solid var(--line);border-radius:7px;padding:7px 11px;background:var(--panel2)}
  .wbar b{color:var(--cyan);font-weight:700}
  /* paste-the-path escape hatch: the native folder dialog can end up behind the
     browser on some setups, and there has to be a way through that doesn't depend on
     winning a fight with Windows over window focus */
  .pastefall{margin-top:9px}
  /* only raised while the picker is actually open — as a standing warning it would
     read as a defect on the setups where the dialog does come to the front */
  .pastehint{display:none;font-size:11px;line-height:1.45;color:var(--amber);
    border-left:2px solid var(--amber);padding-left:8px;margin-bottom:9px}
  .pastehint.on{display:block}
  .linky{background:none;border:0;padding:0;cursor:pointer;font-size:11.5px;
    color:var(--dim);text-decoration:underline;text-underline-offset:3px}
  .linky:hover{color:var(--cyan)}
  .pasterow{display:none;gap:7px;margin-top:9px;flex-direction:column}
  .pasterow.on{display:flex}
  .pasterow input{font-family:var(--font-mono);font-size:11.5px;color:var(--txt);
    background:var(--panel2);border:1px solid var(--line);border-radius:7px;padding:8px 10px}
  .pasterow input:focus{outline:none;border-color:var(--cyan)}
  /* ---- blueprint library: compact filter pills + search, list rows reuse .tline ---- */
  .vpill.sm{font-size:12px;padding:6px 11px;border-radius:8px}
  .vpill.sm .vc{font-size:10px;margin-left:5px;opacity:.75}
  .bpbar{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin:6px 0 12px}
  .bpq{font-family:var(--font-mono);font-size:11.5px;color:var(--txt);background:var(--panel2);
    border:1px solid var(--line);border-radius:8px;padding:7px 10px;flex:1;min-width:190px}
  .bpq:focus{outline:none;border-color:var(--cyan)}
  .bpk{font-family:var(--font-mono);font-size:10px;letter-spacing:.04em;color:var(--dim);margin-left:9px}
  .bpx{color:var(--amber);font-weight:600}
  .bph{font-family:var(--font-mono);font-size:10px;color:var(--dim)}
  .bpsep{width:1px;height:22px;background:var(--line);margin:0 4px}
  /* planner */
  .bppl{font-family:var(--font-mono);font-size:10px;letter-spacing:.06em;color:var(--cyan);cursor:pointer;margin-left:9px;text-transform:uppercase}
  .bppl:hover{text-decoration:underline}
  .bpph{display:flex;gap:10px;align-items:baseline;flex-wrap:wrap;padding:4px 2px 10px;font-size:13.5px}
  .bpok{font-family:var(--font-mono);font-size:10px;letter-spacing:.06em;color:var(--green);text-transform:uppercase}
  .bpst{font-family:var(--font-mono);font-size:10px;letter-spacing:.04em;padding:2px 7px;border-radius:4px;margin-left:8px;white-space:nowrap}
  .bpst.ok{color:var(--green);border:1px solid var(--green)} .bpst.no{color:var(--amber);border:1px solid var(--amber)}
  /* collection board: armour sets, weapon size ladders, component grid */
  .bsets{display:flex;flex-direction:column}
  .bset,.blad{display:flex;gap:12px;align-items:center;padding:7px 2px;border-bottom:1px dashed var(--line);font-size:12.5px}
  .bset .bsn,.blad .bsn{flex:1;min-width:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
  .bsl{display:flex;gap:4px;flex:none}
  .bsq,.bdot{display:inline-flex;align-items:center;justify-content:center;width:18px;height:18px;border:1px solid var(--dim);
    font-family:var(--font-mono);font-size:10px;font-style:normal;color:var(--dim);box-sizing:border-box}
  .bsq{border-radius:3px} .bdot{border-radius:50%;width:17px;height:17px}
  .bsq.on,.bdot.on{background:var(--cyan);border-color:var(--cyan);color:var(--bg);font-weight:700}
  .bsq.na,.bdot.na{border-style:dotted;opacity:.3}
  .bsc{font-family:var(--font-mono);font-size:11px;width:34px;text-align:right;flex:none}
  .bsgo{font-size:11px;color:var(--amber);width:150px;flex:none;text-align:right;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
  .bsgo.done{color:var(--green)} .bsgo.dim{color:var(--dim)}
  .bsets .foot-link{align-self:flex-start;margin-top:8px}
  .bgrid-wrap{overflow-x:auto}
  .bgrid{border-collapse:separate;border-spacing:3px;width:100%;font-size:12px}
  .bgrid th{font-family:var(--font-mono);font-weight:400;font-size:10px;letter-spacing:.08em;color:var(--dim);text-transform:uppercase;padding:4px 6px;text-align:left;white-space:nowrap}
  .bgrid thead th{text-align:center}
  .bgrid td{text-align:center;padding:9px 4px;border:1px solid var(--line);border-radius:4px;font-family:var(--font-mono);
    background:rgba(var(--heat-rgb),calc(var(--f,0)*.5))}
  .bgrid td b{font-weight:700;color:var(--txt)} .bgrid td span{color:var(--dim);font-size:10px}
  .bgrid td.full{border-color:var(--cyan)} .bgrid td.na{border-style:dotted;background:transparent}
  @media (max-width:900px){ .bsgo{display:none} }
  /* pager under a long list */
  .pager{display:flex;align-items:center;gap:12px;margin-top:12px;flex-wrap:wrap}
  .pager .pgi{font-family:var(--font-mono);font-size:10.5px;letter-spacing:.09em;color:var(--dim)}
  .pager .foot-link[disabled]{opacity:.35;cursor:default;pointer-events:none}
  /* ---- collapsible detail panels ---- */
  details.fold{border:1px solid var(--line);border-radius:9px;background:var(--panel2);
    margin-top:9px;overflow:hidden}
  details.fold>summary{cursor:pointer;list-style:none;padding:10px 13px;display:flex;
    align-items:center;gap:9px;font-size:12px;color:var(--muted);user-select:none}
  details.fold>summary::-webkit-details-marker{display:none}
  details.fold>summary::before{content:"▸";color:var(--cyan);font-size:10px;transition:transform .15s}
  details.fold[open]>summary::before{transform:rotate(90deg)}
  details.fold>summary:hover{color:var(--txt)}
  details.fold>summary b{color:var(--txt);font-weight:600}
  details.fold>summary .cnt{margin-left:auto;font-family:var(--font-mono);font-size:10px;color:var(--dim)}
  /* section footnotes: one line, folded detail */
  details.fold.nf{margin-top:26px;background:transparent;border:0;border-top:1px solid var(--line);border-radius:0;overflow:visible}
  details.fold.nf>summary{padding:14px 0 0;font-size:11.5px;color:var(--dim);line-height:1.6;align-items:baseline}
  details.fold.nf>summary .nfm{margin-left:auto;padding-left:12px;font-family:var(--font-mono);font-size:10px;letter-spacing:.09em;color:var(--dim);text-transform:uppercase;flex:none}
  details.fold.nf[open]>summary .nfm{opacity:.45}
  details.fold.nf .nfb{padding:10px 0 2px 17px;font-size:11.5px;color:var(--dim);line-height:1.6}
  details.fold .foldbody{padding:2px 13px 11px}
  /* ---- setting level meter ---- */
  .setg2{display:grid;grid-template-columns:repeat(auto-fit,minmax(216px,1fr));gap:8px}
  .sitem{padding:9px 11px;border:1px solid var(--line);border-radius:8px;background:var(--panel2)}
  .sitem .sk2{font-size:11.5px;color:var(--muted);display:flex;justify-content:space-between;gap:8px}
  .sitem .sk2 b{color:var(--txt);font-family:var(--font-mono);font-size:11.5px}
  .lvl{display:flex;gap:3px;margin-top:6px}
  .lvl i{flex:1;height:4px;border-radius:2px;background:var(--track-line)}
  .lvl i.on{background:linear-gradient(90deg,var(--cyan),rgba(91,209,230,.6))}
  .lvl.max i.on{background:linear-gradient(90deg,var(--amber),rgba(240,180,60,.6))}
  /* ---- beta badge + action grid ---- */
  .beta{display:inline-flex;align-items:center;gap:5px;padding:2px 7px;border-radius:4px;
    border:1px solid rgba(240,180,60,.45);background:rgba(240,180,60,.1);color:var(--amber);
    font-family:var(--font-mono);font-size:8.5px;letter-spacing:.16em;vertical-align:middle}
  .acts{display:grid;grid-template-columns:repeat(auto-fit,minmax(250px,1fr));gap:9px}
  .act{padding:12px 13px;border:1px solid var(--line);border-radius:9px;background:var(--panel2)}
  .act .at2{font-size:12.5px;color:var(--txt);font-weight:600;margin-bottom:3px}
  .act .ad2{font-size:11.5px;color:var(--dim);line-height:1.5;margin-bottom:9px}
  .act .row{display:flex;gap:7px;flex-wrap:wrap}
  .act button{font-family:inherit}
  .act .warn{color:var(--amber)}
  /* shareable summary block */
  .sharebox{margin-top:12px}
  .sharebox textarea{width:100%;box-sizing:border-box;min-height:132px;resize:vertical;
    background:var(--panel2);color:var(--txt);border:1px solid var(--line);border-radius:9px;
    padding:12px 13px;font-family:var(--font-mono);font-size:11.5px;line-height:1.65}

  .card{position:relative;background:linear-gradient(180deg,var(--panel),var(--panel2));border:1px solid var(--line);
    border-radius:14px;padding:18px;box-shadow:var(--card-shadow)}
  /* flight-recorder corner brackets (all four corners) */
  .card::before,.card::after{content:"";position:absolute;width:13px;height:13px;
    border-color:var(--cyan);opacity:.45;pointer-events:none;z-index:1}
  .card::before{top:6px;left:6px;border-left:1.5px solid;border-top:1.5px solid;border-top-left-radius:3px}
  .card::after{bottom:6px;right:6px;border-right:1.5px solid;border-bottom:1.5px solid;border-bottom-right-radius:3px}
  .card h3{margin:0 0 14px;font-size:13px;font-weight:700;color:var(--txt);
    text-transform:uppercase;letter-spacing:.6px;display:flex;align-items:center;gap:8px}
  /* HUD tick before every card title */
  .card h3::before{content:"";width:3px;height:12px;background:var(--cyan);border-radius:1px;
    box-shadow:0 0 6px rgba(91,209,230,.5);flex:none}
  .card h3 .u{color:var(--dim);font-weight:400;text-transform:none;letter-spacing:0;font-size:11.5px}
  .grid2{display:grid;grid-template-columns:1fr 1fr;gap:16px}
  .grid3{display:grid;grid-template-columns:1.3fr 1fr 1fr;gap:16px}
  @media(max-width:820px){.grid2,.grid3{grid-template-columns:1fr}}

  /* patch tabs */
  .tabs{display:flex;flex-wrap:wrap;gap:8px;margin:6px 0 4px}
  .tab{border:1px solid var(--line);background:var(--panel);color:var(--muted);
    padding:8px 15px;border-radius:10px;cursor:pointer;font-size:13px;font-weight:600;
    transition:.15s;user-select:none}
  .tab:hover{color:var(--txt);border-color:var(--hover-line)}
  .tab.active{color:#06121f;background:linear-gradient(90deg,var(--amber),#ffca5f);
    border-color:var(--amber)}
  .tab.all.active{background:linear-gradient(90deg,var(--cyan),#8fe6f2)}

  /* legacy PU/AC venue toggle */
  .vtoggle{display:flex;gap:10px;margin:2px 0 6px;flex-wrap:wrap}
  .vpill{font-family:inherit;font-size:14px;font-weight:600;cursor:pointer;
    border:1px solid var(--line);background:var(--panel);color:var(--muted);
    padding:10px 18px;border-radius:11px;transition:.14s}
  .vpill:hover:not(:disabled){color:var(--txt);border-color:var(--hover-line)}
  .vpill.on{color:#06121f;background:linear-gradient(90deg,var(--amber),#ffca5f);border-color:var(--amber)}
  .vpill:disabled{opacity:.4;cursor:not-allowed}
  .vpill .vc{font-family:var(--mono);font-size:11.5px;opacity:.8;margin-left:7px}

  /* bars */
  .bars{display:flex;flex-direction:column;gap:11px}
  .bar-row{display:block}
  .bar-head{display:flex;justify-content:space-between;align-items:baseline;gap:12px;margin-bottom:5px}
  .bar-row .nm{color:var(--txt);font-size:13.5px;font-weight:600;line-height:1.2}
  .bar-row .rk{color:var(--dim);font-weight:700;margin-right:7px}
  .bar-track{background:var(--track);border-radius:6px;height:14px;overflow:hidden;border:1px solid var(--track-line)}
  .bar-fill{height:100%;border-radius:6px;background:linear-gradient(90deg,var(--cyan),#2b9fb3)}
  .bar-row .vv{color:var(--muted);font-variant-numeric:tabular-nums;font-size:12.5px;white-space:nowrap}
  .bar-row .bsub{font-family:var(--font-mono);color:var(--dim);font-size:10.5px;
    letter-spacing:.03em;margin:-1px 0 6px 22px}
  .bar-row .bsub b{color:var(--cyan);font-weight:400}
  .tool .bar-fill{background:linear-gradient(90deg,var(--purple),#7d5bb0)}

  /* first-flight date list */
  .flist{display:flex;flex-direction:column}
  .frow{display:flex;justify-content:space-between;align-items:baseline;gap:14px;
    padding:10px 2px;border-bottom:1px solid rgba(30,42,56,.55)}
  .frow:last-child{border-bottom:0}
  .frow .fnum{color:var(--dim);font-weight:700;font-size:12px;margin-right:9px;
    font-variant-numeric:tabular-nums}
  .frow .fship{font-size:14px;font-weight:600;flex:1;min-width:0}
  .frow .fsub{color:var(--muted);font-size:11.5px;font-weight:400;margin-left:8px}
  .frow .fdate{font-family:ui-monospace,Consolas,monospace;font-size:13px;color:var(--amber);
    font-variant-numeric:tabular-nums;white-space:nowrap;letter-spacing:.02em}

  .empty{color:var(--dim);font-size:12.5px;padding:8px 0}
  .legend{display:flex;gap:14px;flex-wrap:wrap;font-size:12px;color:var(--muted);margin-top:10px}
  .legend i{width:10px;height:10px;border-radius:3px;display:inline-block;margin-right:5px;vertical-align:middle}

  .mono{font-variant-numeric:tabular-nums}
  .kpi .v{font-variant-numeric:tabular-nums}

  /* showcase classification chips */
  .show-chips{display:flex;gap:6px;flex-wrap:wrap;margin-top:7px}
  .chip-c{font-size:10.5px;padding:3px 8px;border-radius:6px;border:1px solid var(--line);
    background:var(--tile);color:var(--muted);text-transform:uppercase;letter-spacing:.4px;white-space:nowrap}
  .chip-c.sz{color:#06121f;font-weight:700;border:0}
  .chip-c.sz.Small{background:#6fbf7f}.chip-c.sz.Medium{background:#42d0e6}
  .chip-c.sz.Large{background:#f4a92a}.chip-c.sz.Capital{background:#ff5468}
  .chip-c.sz.Vehicle,.chip-c.sz.Gravlev{background:#8aa0b8}
  .chip-c.energy{border-color:#3fd0e6;color:#3fd0e6}
  .chip-c.ballistic{border-color:#f4a92a;color:#f4a92a}
  .chip-c.hybrid{border-color:#b98bff;color:#b98bff}

  /* RSI profile strip */
  .profile{display:flex;align-items:center;gap:16px;background:linear-gradient(180deg,var(--panel),var(--panel2));
    border:1px solid var(--line);border-radius:14px;padding:14px 18px;margin:4px 0 8px}
  .profile img{width:58px;height:58px;border-radius:10px;object-fit:cover;border:1px solid var(--line);background:var(--tile)}
  .profile .pmain{display:flex;flex-direction:column;gap:2px}
  .profile .ph{font-size:17px;font-weight:800}
  .profile .psub{color:var(--muted);font-size:12.5px}
  .profile .pfacts{margin-left:auto;display:flex;gap:22px;flex-wrap:wrap;text-align:right}
  .profile .pf .l{font-size:10px;text-transform:uppercase;letter-spacing:.6px;color:var(--dim)}
  .profile .pf .v{font-size:13.5px;color:var(--txt);font-weight:600}
  @media(max-width:680px){.profile .pfacts{margin-left:0;width:100%;text-align:left}}
  .note{color:var(--dim);font-size:11.5px;margin-top:26px;line-height:1.6;border-top:1px solid var(--line);padding-top:14px}
  svg{display:block;width:100%;height:auto;overflow:visible}
  .tt{fill:var(--txt);font-size:11px}
  .axis{fill:var(--muted);font-size:11px}
  rect.hover:hover{opacity:.82;cursor:default}
  rect.hitcol{cursor:pointer}
  rect.hitcol:hover{fill:rgba(91,209,230,.07)}
  .chart-reset{font-family:var(--font-mono);font-size:11px;letter-spacing:.05em;text-transform:none;
    cursor:pointer;color:var(--cyan);background:transparent;border:1px solid var(--line);
    border-radius:7px;padding:5px 11px;transition:.13s;white-space:nowrap}
  .chart-reset:hover{border-color:var(--cyan);background:rgba(91,209,230,.09)}
  .patch-meta{color:var(--muted);font-size:12.5px;margin:2px 0 20px}

  /* app shell: sidebar + main */
  .app{display:flex;min-height:100vh}
  .sidebar{width:222px;flex:0 0 222px;border-right:1px solid var(--line);
    background:var(--sidebar-bg);position:sticky;top:0;height:100vh;display:flex;
    flex-direction:column;padding:18px 12px;gap:4px;z-index:20}
  /* the logo doubles as a home button — resets channel/account/patch to defaults */
  .brand{display:flex;align-items:center;gap:10px;padding:4px 8px 15px;width:100%;
    background:none;border:0;font-family:inherit;text-align:left;cursor:pointer;
    border-radius:10px;transition:.13s}
  .brand:hover .brand-mark{filter:drop-shadow(0 0 10px rgba(91,209,230,.75))}
  .brand:hover .brand-name{color:var(--cyan)}
  .brand:focus-visible{outline:1px solid var(--cyan);outline-offset:2px}
  .brand-mark{width:28px;height:34px;flex:none;filter:drop-shadow(0 0 6px rgba(91,209,230,.35))}
  .brand-mark .c1{fill:var(--cyan)}
  .brand-mark .c2{fill:currentColor;opacity:.82}
  .brand-mark .c3{stroke:var(--cyan);stroke-width:3;stroke-linecap:round}
  .brand-name{font-family:var(--font-display);font-weight:700;font-size:22px;letter-spacing:4px;
    line-height:1;color:var(--txt)}
  .brand-sub{font-family:var(--font-mono);font-size:7.5px;letter-spacing:1.5px;color:var(--muted);
    margin-top:5px;white-space:nowrap}
  nav a{position:relative;display:flex;align-items:center;gap:10px;padding:10px 13px;border-radius:10px;
    color:var(--muted);font-size:14px;font-weight:600;cursor:pointer;text-decoration:none;transition:.13s}
  nav a span{font-size:15px;width:23px;height:23px;display:flex;align-items:center;justify-content:center}
  nav a span .csr-ic{width:22px;height:22px;display:block}
  .csr-ic{width:1em;height:1em}
  .show-img.placeholder .csr-ic{width:60px;height:60px;color:var(--dim);opacity:.65;stroke-width:1.4}
  /* inline HUD icons that replaced emoji across tiles, titles, callouts & buttons */
    .kpi .v .csr-ic{width:23px;height:23px;color:var(--cyan);vertical-align:-2px;margin-right:8px;stroke-width:1.6}
    .row-title .csr-ic{width:18px;height:18px;color:var(--cyan);vertical-align:-2px;margin-right:6px;stroke-width:1.6}
    .callout .ci .csr-ic{width:24px;height:24px;color:var(--cyan);stroke-width:1.6}
    .mbtn .csr-ic,.dct .csr-ic{width:18px;height:18px;vertical-align:-2px;margin-right:6px;stroke-width:1.6}
    .iconbtn .csr-ic{width:20px;height:20px;stroke-width:1.6}
    .vpill .csr-ic{width:17px;height:17px;vertical-align:-2px;margin-right:5px;stroke-width:1.6}
  /* the watcher's heartbeat, in the nav — green while CSR is tailing your logs, and
     faster while Star Citizen is actually writing one. Hidden entirely for a saved
     copy of the page, where nothing is running behind it. */
  .navlive{display:none;width:7px;height:7px;border-radius:50%;background:#4ade80;
    margin-left:auto;flex:none;box-shadow:0 0 0 0 rgba(74,222,128,.55)}
  .navlive.on{display:block;animation:navpulse 2.4s ease-in-out infinite}
  .navlive.hot{animation-duration:1s;background:var(--amber);
    box-shadow:0 0 0 0 rgba(244,169,42,.55)}
  @keyframes navpulse{
    0%{box-shadow:0 0 0 0 rgba(74,222,128,.5);opacity:1}
    70%{box-shadow:0 0 0 6px rgba(74,222,128,0);opacity:.55}
    100%{box-shadow:0 0 0 0 rgba(74,222,128,0);opacity:1}}
  @media(prefers-reduced-motion:reduce){.navlive.on{animation:none}}
  nav a:hover{background:var(--panel);color:var(--txt)}
  nav a.active{background:linear-gradient(90deg,rgba(244,169,42,.18),rgba(63,208,230,.06));
    color:var(--txt);box-shadow:inset 2px 0 0 var(--amber)}
  /* CSS tooltip for the collapsed (icon-only) sidebar */
  nav a::after{content:attr(data-label);position:absolute;left:calc(100% + 10px);top:50%;
    transform:translateY(-50%);background:var(--panel);color:var(--txt);font-family:var(--font-mono);
    font-size:11px;letter-spacing:.06em;padding:6px 10px;border:1px solid var(--line);border-radius:7px;
    white-space:nowrap;opacity:0;pointer-events:none;transition:opacity .12s;z-index:30;
    box-shadow:0 8px 22px rgba(0,0,0,.45);display:none}
  .side-foot{margin-top:auto;color:var(--dim);font-size:10.5px;padding:10px 12px;line-height:1.5;
    display:flex;flex-direction:column;gap:12px}
  .side-foot #gen{line-height:1.55}
  main{flex:1;min-width:0}
  /* The bar itself still spans the window so its rule and blur reach both edges; the
     controls inside are capped to the same 1180px column the content uses, so they
     line up with the cards below instead of drifting off to the right. */
  .topbar{position:sticky;top:0;z-index:5;display:flex;align-items:center;gap:16px;
    flex-wrap:wrap;padding:14px 26px;border-bottom:1px solid var(--line);
    background:var(--topbar-bg);backdrop-filter:blur(6px);
    max-width:1232px;box-sizing:border-box}
  .tb-title{display:flex;flex-direction:column;gap:2px}
  .tb-titlerow{display:flex;align-items:center;gap:10px;flex-wrap:wrap}
  #secTitle{font-size:19px;font-weight:800}
  .scope-badge{font-family:var(--font-mono);font-size:10px;letter-spacing:.09em;text-transform:uppercase;
    color:var(--cyan);border:1px solid var(--line);border-radius:20px;padding:3px 10px;white-space:nowrap}
  .scope-badge.patch{color:var(--amber);border-color:rgba(244,169,42,.42)}
  .tb-sub{color:var(--muted);font-size:12px}.tb-sub b{color:var(--cyan)}
  /* topbar controls: account + patch dropdowns, theme toggle */
  .tb-controls{margin-left:auto;display:flex;align-items:flex-end;gap:14px;flex-wrap:wrap}
  .selwrap{display:flex;flex-direction:column;gap:4px}
  .selwrap>span{font-size:9.5px;text-transform:uppercase;letter-spacing:.14em;color:var(--dim);padding-left:2px}
  .selwrap select{font-family:inherit;font-size:13px;font-weight:600;color:var(--txt);
    background:var(--panel);border:1px solid var(--line);border-radius:9px;
    padding:8px 32px 8px 12px;cursor:pointer;appearance:none;-webkit-appearance:none;min-width:150px;
    transition:.13s;
    background-image:url('data:image/svg+xml,%3Csvg xmlns=%22http://www.w3.org/2000/svg%22 width=%2210%22 height=%226%22%3E%3Cpath d=%22M1 1l4 4 4-4%22 stroke=%22%23808fa2%22 stroke-width=%221.6%22 fill=%22none%22 stroke-linecap=%22round%22 stroke-linejoin=%22round%22/%3E%3C/svg%3E');
    background-repeat:no-repeat;background-position:right 12px center}
  .selwrap select:hover{border-color:var(--hover-line)}
  .selwrap select:focus{outline:none;border-color:var(--cyan)}
  /* The patch list is "Career" and a set of two-digit versions — the 150px floor meant
     for handle-length names is dead space here. The ‹ › steppers flank it, so it reads
     as a control rather than a stray box at this size. */
  .selwrap.patch select{font-weight:700;min-width:0;width:112px}
  /* patch stepper: ‹ dropdown › for walking patches without opening the list */
  .patchnav{display:flex;align-items:flex-end;gap:6px}
  .stepbtn{align-self:flex-end;display:flex;align-items:center;justify-content:center;
    cursor:pointer;color:var(--muted);background:var(--panel);border:1px solid var(--line);
    border-radius:9px;padding:0;width:30px;height:34px;transition:.13s}
  .stepbtn:hover:not(:disabled){border-color:var(--hover-line);color:var(--cyan)}
  .stepbtn:disabled{opacity:.34;cursor:default}
  .stepbtn .csr-ic{width:18px;height:18px;stroke-width:2}
  .acctnav{display:flex;align-items:flex-end;gap:6px;position:relative}
  /* one-time coach mark: only ever shown to people who actually have several
     accounts, and only until they answer it (choice remembered in this browser) */
  .coach{display:none;position:absolute;top:calc(100% + 12px);right:0;z-index:60;width:300px;
    background:linear-gradient(180deg,var(--panel),var(--panel2));border:1px solid var(--cyan);
    border-radius:12px;padding:14px 15px;box-shadow:0 16px 44px rgba(0,0,0,.6);
    animation:coachIn .28s ease}
  .coach.on{display:block}
  .coach::before{content:"";position:absolute;top:-7px;right:16px;width:12px;height:12px;
    background:var(--panel);border-left:1px solid var(--cyan);border-top:1px solid var(--cyan);
    transform:rotate(45deg)}
  @keyframes coachIn{from{opacity:0;transform:translateY(-6px)}to{opacity:1;transform:none}}
  .coach-t{font-weight:800;font-size:13.5px;color:var(--cyan);margin-bottom:6px}
  .coach-b{font-size:12px;line-height:1.6;color:var(--muted)}
  .coach-b b{color:var(--txt)}
  .coach-a{display:flex;gap:8px;margin-top:12px}
  .coach-a .mbtn{font-size:11.5px;padding:7px 11px}
  @media(max-width:760px){.coach{right:auto;left:0;width:min(300px,86vw)}}
  .stepbtn.pin.on{color:var(--amber);border-color:rgba(240,180,60,.5);background:rgba(240,180,60,.08)}
  .stepbtn.pin.on:hover{color:var(--amber)}
  /* One square for every top-bar button. They were 44px while the bell came out at 40
     and the status light at 34, which read as three sizes of the same thing. */
  .iconbtn{align-self:flex-end;display:inline-flex;align-items:center;justify-content:center;
    font-size:15px;line-height:1;cursor:pointer;color:var(--txt);width:34px;height:34px;
    background:var(--panel);border:1px solid var(--line);border-radius:9px;padding:0;transition:.13s}
  .iconbtn:hover{border-color:var(--hover-line)}
  #refreshBtn{font-size:17px}
  /* alert bell — the standing record of everything the watcher has raised. The
     toasts are transient by design; this is where they go once you dismiss them. */
  .bellwrap{position:relative;align-self:flex-end}
  .iconbtn.bell{position:relative;overflow:visible;color:var(--muted)}
  .iconbtn.bell svg{width:18px;height:18px;display:block}
  .bellwrap.has .iconbtn.bell{color:#ff5468}
  .bellwrap.has .iconbtn.bell{border-color:rgba(235,110,110,.5)}
  .bbadge{display:none;position:absolute;top:-6px;right:-6px;min-width:17px;height:17px;
    padding:0 4px;border-radius:9px;background:#ff5468;color:#fff;font-family:var(--font-mono);
    font-size:10px;font-weight:700;line-height:17px;text-align:center;
    box-shadow:0 0 0 2px var(--panel)}
  .bbadge.on{display:block;animation:alertIn .22s ease-out}
  .bellmenu{display:none;position:absolute;top:calc(100% + 10px);right:0;z-index:70;width:330px;
    background:linear-gradient(180deg,var(--panel),var(--panel2));border:1px solid var(--line);
    border-radius:12px;box-shadow:0 16px 44px rgba(0,0,0,.6);text-align:left;overflow:hidden}
  .bellmenu.on{display:block;animation:coachIn .2s ease}
  .bm-head{display:flex;align-items:center;justify-content:space-between;gap:9px;
    padding:11px 13px;border-bottom:1px solid var(--line);font-family:var(--font-mono);
    font-size:10px;letter-spacing:.16em;text-transform:uppercase;color:var(--muted)}
  .bm-clear{background:none;border:0;color:var(--dim);cursor:pointer;font-family:var(--font-mono);
    font-size:10px;letter-spacing:.1em;text-transform:uppercase;padding:0}
  .bm-clear:hover{color:var(--txt)}
  .bm-list{max-height:min(60vh,420px);overflow-y:auto}
  .bm-ev{display:flex;gap:10px;padding:11px 13px;border-bottom:1px solid var(--line);
    border-left:3px solid var(--amber)}
  .bm-ev:last-child{border-bottom:0}
  .bm-ev.bad{border-left-color:#ff5468}
  .bm-ev.new{background:rgba(255,84,104,.06)}
  .bm-ev .bi{flex:0 0 auto;width:16px;height:16px;color:var(--amber);margin-top:2px}
  .bm-ev.bad .bi{color:#ff5468}
  .bm-ev .bi svg{width:16px;height:16px}
  .bm-ev .bt{font-size:12.5px;font-weight:700;color:var(--txt)}
  .bm-ev .bd{font-size:11.5px;color:var(--muted);line-height:1.55;margin-top:2px}
  .bm-ev .bw{font-family:var(--font-mono);font-size:9.5px;letter-spacing:.1em;color:var(--dim);margin-top:4px}
  .bm-ev .bw a{color:var(--accent);cursor:pointer;text-decoration:none;margin-left:9px}
  .bm-ev .bw a:hover{text-decoration:underline}
  .bm-empty{padding:20px 13px;text-align:center;font-size:11.5px;color:var(--dim)}
  /* CSR status light — green pulse while the app is serving this page, grey when
     you're looking at a saved copy with nothing running behind it */
  .statuswrap{position:relative;align-self:flex-end}
  /* Just the light. The words "CSR ON" cost 50px of top bar to say what a green
     pulsing dot already says; the full state moves to a hover tooltip, and the click
     still opens the menu that can actually do something about it. */
  .statusbtn{display:flex;align-items:center;justify-content:center;cursor:pointer;
    font-family:var(--font-mono);font-size:10px;letter-spacing:.14em;color:var(--muted);
    background:var(--panel);border:1px solid var(--line);border-radius:9px;
    padding:0;width:34px;height:34px;transition:.13s;position:relative}
  .statusbtn:hover{border-color:var(--hover-line);color:var(--txt)}
  .statusbtn .st-tx{display:none}
  .statusbtn::after{content:attr(data-tip);position:absolute;top:calc(100% + 9px);right:0;
    background:var(--panel);color:var(--txt);font-family:var(--font-mono);font-size:11px;
    letter-spacing:.05em;padding:7px 11px;border:1px solid var(--line);border-radius:7px;
    white-space:nowrap;opacity:0;pointer-events:none;transition:opacity .12s;z-index:40;
    box-shadow:0 8px 22px rgba(0,0,0,.45)}
  .statusbtn:hover::after,.statusbtn:focus-visible::after{opacity:1}
  .dot{width:9px;height:9px;border-radius:50%;flex:none;background:var(--dim);
    box-shadow:0 0 0 0 rgba(0,0,0,0)}
  .online .dot{background:#4ade80;animation:pulse 2.1s ease-in-out infinite}
  .offline .dot{background:#6b7a88}
  .busy .dot{background:var(--amber);animation:pulse .9s ease-in-out infinite}
  @keyframes pulse{
    0%,100%{box-shadow:0 0 0 0 rgba(74,222,128,.55)}
    70%{box-shadow:0 0 0 6px rgba(74,222,128,0)}}
  .busy .dot{animation-name:pulseAmber}
  @keyframes pulseAmber{
    0%,100%{box-shadow:0 0 0 0 rgba(244,169,42,.6)}
    70%{box-shadow:0 0 0 6px rgba(244,169,42,0)}}
  .statusmenu{display:none;position:absolute;top:calc(100% + 10px);right:0;z-index:70;width:264px;
    background:linear-gradient(180deg,var(--panel),var(--panel2));border:1px solid var(--line);
    border-radius:12px;padding:14px;box-shadow:0 16px 44px rgba(0,0,0,.6);text-align:left}
  .statusmenu.on{display:block;animation:coachIn .2s ease}
  .sm-head{display:flex;align-items:center;gap:9px;font-weight:800;font-size:13.5px;margin-bottom:7px}
  .sm-body{font-size:11.5px;line-height:1.6;color:var(--muted)}
  .sm-acts{display:flex;gap:8px;margin-top:12px;flex-wrap:wrap}
  .sm-acts .mbtn{font-size:11.5px;padding:7px 11px}
  .sm-acts .mbtn.danger{border-color:rgba(235,110,110,.45);color:#eb6e6e;background:rgba(235,110,110,.08)}
  .sm-acts .mbtn.danger:hover{background:rgba(235,110,110,.18);color:#ffd9d9}
  @media(max-width:760px){.tb-controls{margin-left:0;width:100%}}

  /* refresh confirm modal + progress overlay */
  .modal-back{position:fixed;inset:0;background:rgba(4,8,13,.72);backdrop-filter:blur(3px);
    display:none;align-items:center;justify-content:center;z-index:60;padding:24px}
  .modal-back.on{display:flex}
  .modal{background:linear-gradient(180deg,var(--panel),var(--panel2));border:1px solid var(--line);
    border-radius:16px;padding:28px 28px 24px;max-width:430px;width:100%;text-align:center;
    box-shadow:0 24px 70px rgba(0,0,0,.55)}
  .modal .mh{font-family:var(--font-display);font-weight:700;font-size:19px;letter-spacing:.5px;margin-bottom:9px}
  .modal .mb{color:var(--muted);font-size:13.5px;line-height:1.6;margin-bottom:22px}
  .modal .mactions{display:flex;gap:10px;justify-content:center}
  .mbtn{font-family:var(--font-display);font-weight:700;font-size:14px;letter-spacing:.5px;cursor:pointer;
    border-radius:10px;padding:11px 20px;border:1px solid var(--line);transition:.13s}
  .mbtn.ghost{background:transparent;color:var(--muted)}
  .mbtn.ghost:hover{color:var(--txt);border-color:var(--hover-line)}
  .mbtn.go{color:#06121f;background:linear-gradient(90deg,var(--cyan),#8fe6f2);border:0}
  .mbtn.go:hover{filter:brightness(1.08)}
  .mspin{width:34px;height:34px;border-radius:50%;border:3px solid var(--line);border-top-color:var(--cyan);
    animation:csrspin .8s linear infinite;margin:2px auto 16px}
  @keyframes csrspin{to{transform:rotate(360deg)}}
  /* settings window: cards, telemetry rows */
  .dmnote{font-size:11.5px;color:var(--dim);margin:2px 0 0}
  .tlmcard{text-align:left;margin-top:14px;border:1px solid var(--line);border-radius:12px;padding:14px 16px}
  .tlmcard .ol-t{margin-bottom:8px}
  .tlmrow{display:flex;align-items:center;gap:12px;flex-wrap:wrap;margin:8px 0;font-size:13px;color:var(--muted)}
  .tlmrow>label,.tlmrow>.tlml{min-width:120px;color:var(--txt)}
  .tlmrow.tlmhint{margin-top:-4px;font-size:12px}
  .tlmrow select{background:var(--panel2);color:var(--txt);border:1px solid var(--line);border-radius:8px;padding:5px 8px}
  .tlmgroups{display:flex;flex-wrap:wrap;gap:6px 16px}
  .tlmgroups label{display:flex;align-items:center;gap:6px;font-size:13px;color:var(--muted)}
  .tlmqr{display:flex;align-items:center;gap:14px;flex-wrap:wrap}
  .tlmqr svg{width:132px;height:132px;background:#fff;border-radius:8px;padding:6px}
  .tlmqr .tlmurl{word-break:break-all;font-size:12px;color:var(--txt)}
  .tlmcard .tlmbtn{font-size:12px;padding:6px 12px}
  .tlmcard .mbtn.danger{border-color:rgba(235,110,110,.45);color:#eb6e6e}
  .tlmerr{color:#ff5468;font-size:12px;min-height:16px}
  .onlinebar{display:flex;align-items:center;gap:14px;text-align:left;margin-top:14px;
    padding:12px 14px;border:1px solid var(--line);border-radius:11px;background:var(--panel2)}
  .onlinebar .ol-t{font-weight:700;font-size:13px}
  .onlinebar .ol-s{font-size:11.5px;color:var(--muted);line-height:1.55;margin-top:3px}
  .onlinebar .mbtn{flex:none;white-space:nowrap}
  #olWhen{color:var(--dim);font-family:var(--font-mono);font-size:10.5px}
  .datarow{display:flex;gap:12px;text-align:left;margin-bottom:6px;align-items:stretch}
  .dcard{flex:1 1 0;min-width:0;display:flex;flex-direction:column;border:1px solid var(--line);
    border-radius:12px;padding:16px 15px;background:var(--panel2)}
  .dct{font-family:var(--font-display);font-weight:700;font-size:13.5px;letter-spacing:.4px;margin-bottom:7px}
  .dcd{color:var(--muted);font-size:12px;line-height:1.55;margin-bottom:14px;flex:1 1 auto}
  .dcard .mbtn{width:100%;padding:10px 12px;font-size:12.5px;box-sizing:border-box;margin-top:auto}
  @media(max-width:520px){.datarow{flex-direction:column}}
  @media(max-width:820px){.datarow.three{flex-wrap:wrap}.datarow.three .dcard{flex:1 1 45%}}
  /* about / legal modal */
  .modal.about{max-width:560px;text-align:left;max-height:86vh;overflow:auto;padding:26px 28px 22px}
  .about-head{display:flex;align-items:center;gap:14px;border-bottom:1px solid var(--line);padding-bottom:16px;margin-bottom:6px}
  .about-name{font-family:var(--font-display);font-weight:700;font-size:17px;letter-spacing:.5px}
  .about-ver{font-family:var(--font-mono);font-size:11px;color:var(--muted);letter-spacing:.04em;margin-top:3px}
  .about-body p{color:var(--muted);font-size:12.8px;line-height:1.65;margin:9px 0}
  .about-body b{color:var(--txt);font-weight:600}
  .ab-k{font-family:var(--font-mono);font-size:10.5px;text-transform:uppercase;letter-spacing:.1em;color:var(--dim);margin-right:4px}
  .ab-sec{font-family:var(--font-mono);font-size:10.5px;text-transform:uppercase;letter-spacing:.14em;
    color:var(--cyan);margin:18px 0 2px}
  .ab-warranty{font-size:11.5px;color:var(--dim);border-top:1px solid var(--line);padding-top:12px;margin-top:16px}
  .foot-link{font-family:var(--font-mono);font-size:11px;letter-spacing:.05em;cursor:pointer;color:var(--muted);
    background:transparent;border:1px solid var(--line);border-radius:7px;padding:6px 10px;transition:.13s;width:100%}
  .foot-link:hover{color:var(--cyan);border-color:var(--hover-line)}
  /* .foot-link is width:100% for the sidebar footer it was written for. In a button
     row it has to size to its own label, and an <a> has to be boxed like a <button>
     or it renders as a bare underlined link sitting next to one. */
  .row{display:flex;gap:9px;flex-wrap:wrap;align-items:center}
  .row .foot-link,.pager .foot-link{width:auto;display:inline-flex;align-items:center;
    justify-content:center;gap:7px;text-decoration:none;font-size:11.5px;padding:9px 14px;line-height:1}
  .row .foot-link .csr-ic,.pager .foot-link .csr-ic{width:15px;height:15px;flex:none;stroke-width:1.7}
  .row .foot-link.danger{border-color:rgba(235,110,110,.45);color:#eb6e6e;background:rgba(235,110,110,.08)}
  .foot-disc{color:var(--dim);font-size:9.5px;line-height:1.5;margin-top:9px;font-family:var(--font-mono);letter-spacing:.03em}
  .content{padding:22px 26px 70px;max-width:1180px}
  .limited-note{margin:14px 26px 0;max-width:1180px;padding:10px 14px;border-radius:8px;
    font-size:12.5px;line-height:1.5;color:var(--text);
    background:rgba(240,180,60,.10);border:1px solid rgba(240,180,60,.42);
    border-left:3px solid var(--amber)}
  .limited-note b{color:var(--amber);font-family:var(--font-display);letter-spacing:.02em}
  .limited-note a{color:var(--cyan)}
  @media(max-width:760px){.limited-note{margin:12px 14px 0}
    .sidebar{width:64px;flex-basis:64px;padding:18px 10px;align-items:center}
    .brand{justify-content:center;padding:4px 0 12px}.brand-tx{display:none}
    nav{width:100%;display:flex;flex-direction:column;align-items:center;gap:4px}
    /* gap:0 + font-size:0 so the invisible text label doesn't shove the icon off-centre */
    /* collapsed rail: the dot rides the icon's top-right corner instead of the row end */
    .navlive{position:absolute;top:7px;right:7px;margin-left:0}
    nav a{justify-content:center;gap:0;font-size:0;padding:0;width:44px;height:44px;border-radius:11px}
    nav a span{font-size:18px;width:auto}
    /* symmetric active pill (no left inset bar when icon-only) */
    nav a.active{box-shadow:none;background:linear-gradient(180deg,rgba(91,209,230,.20),rgba(91,209,230,.08));
      border:1px solid rgba(91,209,230,.4)}
    nav a.active span{color:var(--cyan)}
    nav a::after{display:block}                 /* enable the hover tooltip */
    nav a:hover::after{opacity:1}               /* ...and actually show it on hover */
    .side-foot{display:none}.content{padding:18px 14px 60px}}

  .row-title{font-size:12px;text-transform:uppercase;letter-spacing:1px;color:var(--muted);
    margin:26px 0 12px;display:flex;align-items:center;gap:9px}
  .row-title::before{content:"▲";color:var(--cyan);font-size:8.5px}
  .row-title:first-child{margin-top:2px}
  .row-title .tag{color:var(--dim);font-weight:400;text-transform:none;letter-spacing:0;font-size:11px}

  /* grouped sub-sections (Combat = ship / FPS / looting). A numbered badge, an icon
     tile and a full-width rule make each group read as its own block. */
  .gsec{margin:30px 0 0;padding:18px 0 4px;border-top:1px solid var(--line);position:relative}
  .gsec:first-of-type{margin-top:20px}
  .gsec::before{content:"";position:absolute;top:-1px;left:0;width:86px;height:2px;
    background:linear-gradient(90deg,var(--cyan),transparent)}
  .ghead{display:flex;align-items:center;gap:13px;margin-bottom:16px}
  .gnum{font-family:var(--font-mono);font-size:10px;letter-spacing:.14em;color:var(--cyan);
    border:1px solid var(--line);border-radius:6px;padding:4px 7px;background:rgba(91,209,230,.06)}
  .gic{width:42px;height:42px;flex:none;display:flex;align-items:center;justify-content:center;
    border:1px solid var(--line);border-radius:10px;background:var(--panel);color:var(--cyan)}
  .gic .csr-ic{width:24px;height:24px;stroke-width:1.6}
  .gt{font-family:var(--font-display);font-size:16px;font-weight:800;letter-spacing:.05em;
    text-transform:uppercase;color:var(--txt);line-height:1.15}
  .gs{font-family:var(--font-mono);font-size:11px;color:var(--dim);margin-top:3px;letter-spacing:.02em}
  .gbody>.hero{margin-top:0}
  @media(max-width:760px){.gnum{display:none}.gt{font-size:14px}.gs{font-size:10px}}

  /* heatmap */
  .heat{display:grid;grid-template-columns:34px repeat(24,1fr);gap:2px}
  .heat .hc{aspect-ratio:1;border-radius:2px;background:var(--tile)}
  .heat .hl{font-size:9.5px;color:var(--dim);display:flex;align-items:center}
  .heat .hx{font-size:8.5px;color:var(--dim);text-align:center}

  /* org cards */
  .orgs{display:grid;grid-template-columns:1fr 1fr;gap:14px}
  @media(max-width:700px){.orgs{grid-template-columns:1fr}}
  .org-card{display:flex;gap:14px;align-items:center;background:linear-gradient(180deg,var(--panel),var(--panel2));
    border:1px solid var(--line);border-radius:14px;padding:15px 17px}
  .org-card img{width:52px;height:52px;border-radius:10px;object-fit:cover;background:var(--tile);border:1px solid var(--line)}
  .org-card .ologo{width:52px;height:52px;border-radius:10px;background:var(--tile);display:flex;
    align-items:center;justify-content:center;font-size:22px;border:1px solid var(--line)}
  .org-card .ologo .csr-ic{width:30px;height:30px;color:var(--cyan);stroke-width:1.5}
  .org-card .oname{font-weight:800;font-size:15px}
  .org-card .osub{color:var(--muted);font-size:12px;margin-top:2px}
  .org-card .obadge{margin-left:auto;text-align:right}
  .org-card .obadge .k{font-size:10px;text-transform:uppercase;color:var(--dim);letter-spacing:.5px}
  .org-card .obadge .m{font-size:15px;font-weight:700;color:var(--cyan)}
  .kind-main{color:var(--amber);font-size:10px;text-transform:uppercase;letter-spacing:.6px;font-weight:700}
  .kind-aff{color:var(--purple);font-size:10px;text-transform:uppercase;letter-spacing:.6px;font-weight:700}
  .note{color:var(--dim);font-size:11.5px;margin-top:26px;line-height:1.6;border-top:1px solid var(--line);padding-top:14px}
  /* section explainer callout */
  .callout{display:flex;gap:13px;align-items:flex-start;
    background:linear-gradient(180deg,var(--panel),var(--panel2));
    border:1px solid var(--line);border-left:3px solid var(--cyan);border-radius:12px;
    padding:14px 17px;margin:2px 0 18px;font-size:12.8px;line-height:1.6;color:var(--muted);box-shadow:var(--card-shadow)}
  .callout .ci{font-size:19px;flex:none;line-height:1.3}
  .callout b{color:var(--txt);font-weight:600}
  .callout .ct{color:var(--cyan)}
  .clink{color:var(--cyan);cursor:pointer;font-weight:600;white-space:nowrap;
    border-bottom:1px solid transparent;transition:border-color .12s}
  .clink:hover{border-bottom-color:var(--cyan)}

/* ==== CSR Hybrid — primitives layer (spec 1) ==================================
   Appended AFTER every other rule. It only restyles existing classes: no markup,
   ids, data-* attributes or JS change, so group()/kpiRow()/miniTile()/cardHTML()/
   barsCard()/hbars()/noteFold()/.vpill/.tline/.pager/.bp* keep working as-is.
   Delete the block to roll back. Values match Superdesign drafts 421d38a3 (dark,
   v9) and e9ce8ba7 (light, v2).
   ========================================================================== */

/* ---- tokens: additions + contrast fixes ---- */
:root{
  --dim:#7d93a9;                                   /* was #647a90: 4.1:1 -> 5.7:1 on panels */
  --r-lg:20px; --r-md:14px; --r-sm:10px;
  --glass:rgba(17,26,38,.62); --glass-line:rgba(29,44,61,.7);
  --glass-shadow:0 8px 32px rgba(0,0,0,.22);
  --tint-cyan:rgba(91,209,230,.10); --tint-amber:rgba(244,169,42,.14);
  --scan:transparent;                              /* scanlines off (Origin calm) */
}
:root[data-theme="light"]{
  --dim:#586a7d; --muted:#4f6072;                  /* was #93a2b3: 2.6:1 -> 5.0:1 */
  --cyan:#0b7d90; --amber:#9a6206;                 /* text-safe on white (4.8 / 5.1:1) */
  --red:#c8303f; --green:#1f8a4a;
  --glass:rgba(255,255,255,.74); --glass-line:rgba(203,214,226,.9);
  --glass-shadow:0 1px 2px rgba(23,35,47,.05),0 10px 30px rgba(23,35,47,.07);
  --tint-cyan:rgba(14,147,168,.10); --tint-amber:rgba(212,138,18,.14);
  --scan:transparent;
}

/* ---- accessibility baseline ---- */
:focus-visible{outline:2px solid var(--cyan);outline-offset:2px}
@media (prefers-reduced-motion:reduce){*,*::before,*::after{transition:none!important;animation:none!important}}

/* ---- surfaces: card / kpi / mini / callout / fold share one glass panel ---- */
.card,.kpi,.mini,.callout,details.fold:not(.nf){
  background:var(--glass);border:1px solid var(--glass-line);box-shadow:var(--glass-shadow);
  -webkit-backdrop-filter:blur(24px);backdrop-filter:blur(24px)}
.card{border-radius:var(--r-lg);padding:22px 24px}
.card::before,.card::after{display:none}        /* corner brackets: hero + patch chart only */
.card h3{font-size:15px;font-weight:500;letter-spacing:.06em;margin:0 0 16px}
.card h3::before{display:none}
.card h3 .u{font-family:var(--font-mono);font-size:12px;color:var(--dim)}
.grid2,.grid3{gap:20px}

/* ---- section titles ---- */
.row-title{font-size:16px;font-weight:500;letter-spacing:.06em;color:var(--txt);margin-top:34px}
.row-title::before{display:none}
.row-title .tag{font-family:var(--font-mono);font-size:12px;color:var(--dim)}

/* ---- group(n, icon, title, sub, body) ---- */
.gsec{margin:44px 0 0;padding:0;border-top:0}
.gsec:first-of-type{margin-top:22px}
.gsec::before{display:none}
.ghead{gap:14px;margin-bottom:18px}
.gnum{font-size:11px;border-radius:999px;padding:4px 9px;background:var(--tint-cyan);border-color:transparent}
.gic{width:44px;height:44px;border-radius:var(--r-md);background:var(--glass);border-color:var(--glass-line)}
.gt{font-size:18px;font-weight:600;letter-spacing:.04em}
.gs{font-size:12px}

/* ---- kpiRow([[icon,value,label,sub,'na']]) ---- */
.hero{gap:16px}
.kpi{border-radius:var(--r-lg);padding:20px 22px 18px}
.kpi::after,.kpi::before{display:none}           /* accent line belongs to the page hero only */
.kpi .v{font-size:34px;font-weight:500;letter-spacing:-.01em}
.kpi .l{font-family:var(--font-mono);font-size:11px;letter-spacing:.1em;margin-top:10px}
.kpi .s{font-family:var(--font-mono);font-size:12px;color:var(--dim);margin-top:4px}
.kpi.na .v{font-size:26px}

/* ---- miniTile ---- */
.minis{gap:12px}
.mini{border-radius:var(--r-md);padding:12px 16px}
.mini::before{display:none}
.mini .mv{font-family:var(--font-mono);font-weight:400;font-size:20px}
.mini .ml{font-family:var(--font-mono);font-size:11px;letter-spacing:.1em}

/* ---- hbars() / barsCard ---- */
.bars{gap:14px}
.bar-head .nm{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}  /* long ship names ellipsise */
.bar-row .nm{font-size:14px;font-weight:500}
.bar-row .rk{font-family:var(--font-mono);font-weight:400}
.bar-row .vv{font-family:var(--font-mono);font-size:13px}
.bar-row .vv .vv-u,.bar-row .bsub{font-size:11px}
.bar-track{height:8px;border-radius:999px;border:0;background:var(--track)}
.bar-fill{border-radius:999px}

/* ---- pills: .vpill / .vpill.sm (+ .vc) ---- */
.vpill{border-radius:999px;font-weight:500;background:var(--glass);border-color:var(--glass-line)}
.vpill.on{background:var(--tint-amber);border-color:var(--amber);color:var(--amber)}
.vpill.sm{border-radius:999px;padding:6px 13px}
.vpill.sm .vc,.vpill .vc{font-size:11px}

/* ---- Blueprint/planner bits ---- */
.bpbar{gap:8px;margin:8px 0 14px}
.bpq{height:34px;border-radius:999px;padding:0 14px;font-size:12px;background:var(--glass);border:1px solid var(--glass-line)}
.bpq:focus{outline:none}.bpq:focus-visible{outline:2px solid var(--cyan);outline-offset:2px}
.bpk,.bph,.bpok,.bpst{font-size:11px}
.bpst{border-radius:999px}
.bset,.blad{font-size:13px;padding:8px 2px}
.bgrid th,.bgrid td span{font-size:11px}
.bgrid td{border-radius:var(--r-sm)}

/* ---- .tline > .tev(.td .tw .tv) ---- */
.tev{padding:10px 2px;border-bottom-style:solid;border-bottom-color:var(--glass-line)}
.tev .td,.tev .tv{font-size:11.5px}
.tev .tw{font-size:13.5px}

/* ---- .pager ---- */
.pager .pgi{font-size:11px}

/* ---- noteFold() / details.fold ---- */
details.fold:not(.nf){border-radius:var(--r-md)}
details.fold.nf{margin-top:30px;padding:14px 18px;border-radius:var(--r-md);
  background:var(--glass);border:1px solid var(--glass-line)}
details.fold.nf>summary{padding:0;font-size:13.5px;color:var(--muted)}
details.fold.nf>summary .nfm{font-size:11px;color:var(--cyan)}
.note{font-size:13px}

/* ---- callout / empty ---- */
.callout{border-radius:var(--r-md);font-size:13.5px}
.empty{font-size:13px}

/* ---- stacking: glass (backdrop-filter) makes stacking contexts; keep topbar popovers
        (#mainHint, #bellMenu, #statusMenu) above page cards ---- */
.topbar{z-index:30}

/* ==== CSR Hybrid — shell layer (spec 2) =======================================
   Appended after the spec-1 primitives block. Goes with the spec-2 topbar markup
   (scope pill + popover) and the shell JS next to maybeShowHint(). Sidebar markup
   is unchanged.
   ========================================================================== */

:root{ --menu-bg:rgba(13,20,30,.97); --menu-shadow:0 18px 48px rgba(0,0,0,.55);
  --hover-tint:rgba(255,255,255,.06); --soft:rgba(255,255,255,.04); }
:root[data-theme="light"]{ --menu-bg:rgba(255,255,255,.98); --menu-shadow:0 18px 48px rgba(23,35,47,.16);
  --hover-tint:rgba(23,35,47,.05); --soft:rgba(23,35,47,.04); }

/* ---- sidebar: floating glass rail ---- */
.sidebar{width:232px;flex:0 0 232px;height:calc(100vh - 32px);top:16px;margin:16px 0 16px 16px;
  padding:24px 14px 16px;border:1px solid var(--glass-line);border-radius:var(--r-lg);
  background:var(--glass);box-shadow:var(--glass-shadow);
  -webkit-backdrop-filter:blur(24px);backdrop-filter:blur(24px)}
.brand{padding:0 8px 26px}
.brand-mark{width:30px;height:37px}
.brand-name{font-size:21px}
.brand-sub{font-size:10px;letter-spacing:.04em}
nav a{min-height:42px;padding:0 12px;font-weight:500;border-left:3px solid transparent;border-radius:10px}
nav a:hover{background:var(--hover-tint)}
nav a.active{background:linear-gradient(90deg,var(--tint-amber),var(--tint-cyan) 140%);color:var(--amber);
  box-shadow:none;border-left-color:var(--amber);border-radius:0 10px 10px 0}
nav a.active span{color:var(--amber)}
.side-foot{font-size:11px;border-top:1px solid var(--glass-line);padding:14px 4px 0}
.side-foot .foot-link{min-height:36px;border:1px solid var(--glass-line);border-radius:var(--r-sm)}
nav a::after{background:var(--menu-bg);border-color:var(--glass-line);box-shadow:var(--menu-shadow)}

/* icon rail from 1120px (was 760px) — same rules the app already uses at 760 */
@media(max-width:1120px){
  .sidebar{width:76px;flex-basis:76px;padding:20px 10px;align-items:center}
  .brand{justify-content:center;padding:0 0 18px}.brand-tx{display:none}
  nav{width:100%;display:flex;flex-direction:column;align-items:center;gap:4px}
  .navlive{position:absolute;top:7px;right:7px;margin-left:0}
  nav a{justify-content:center;gap:0;font-size:0;padding:0;width:46px;height:46px;min-height:0;border-left:0;border-radius:12px}
  nav a span{font-size:18px;width:auto}
  nav a.active{border:1px solid rgba(244,169,42,.45);border-radius:12px}
  nav a::after{display:block} nav a:hover::after,nav a:focus-visible::after{opacity:1}
  .side-foot{display:none}
}
@media(max-width:760px){ .sidebar{width:64px;flex-basis:64px;margin:10px 0 10px 10px;height:calc(100vh - 20px);top:10px} }

/* ---- topbar: title · scope pill · tools ---- */
.topbar{z-index:30;gap:18px;padding:22px 32px 16px;border-bottom:0;
  background:color-mix(in srgb,var(--bg) 90%,transparent);-webkit-backdrop-filter:blur(14px);backdrop-filter:blur(14px)}
  /* no mask or overflow on .topbar: the scope, bell and status popovers hang below it */
/* the bar and the cards share one fluid width and the same side padding, so their
   edges line up at any window size */
.topbar,.content,.limited-note{max-width:none}
.content{padding-left:32px;padding-right:32px}
.limited-note{margin-left:32px;margin-right:32px}
/* charts keep their aspect ratio. On a very wide window a full-width chart stops
   growing taller here and centres in its card */
.content .card svg{max-height:460px}
#secTitle{font-size:28px;font-weight:600;letter-spacing:-.01em}
.scope-badge{font-size:11px;border-radius:6px;padding:3px 8px;border-color:rgba(91,209,230,.45)}
.scope-badge.patch{border-color:rgba(244,169,42,.55)}
.tb-sub{font-size:13px}

.tb-scope{display:flex;align-items:center;gap:6px}
.stepbtn{width:40px;height:40px;border-radius:50%;border:0;background:var(--soft);align-self:center}
.stepbtn:hover:not(:disabled){background:var(--hover-tint);color:var(--txt)}
.scopewrap{position:relative}
.scopepill{display:flex;align-items:center;gap:10px;height:40px;padding:0 16px;border-radius:999px;cursor:pointer;
  font-family:inherit;font-size:14px;color:var(--txt);background:var(--glass);border:1px solid var(--glass-line);
  -webkit-backdrop-filter:blur(16px);backdrop-filter:blur(16px);max-width:min(46vw,420px)}
.scopepill:hover{background:var(--hover-tint)}
.scopepill[aria-expanded="true"]{border-color:var(--cyan)}
.sp-k{font-family:var(--font-mono);font-size:11px;letter-spacing:.1em;text-transform:uppercase;color:var(--muted);white-space:nowrap}
.sp-k.sel{color:var(--amber)}
.sp-acct{font-weight:500;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.sp-dot{width:4px;height:4px;border-radius:50%;background:var(--glass-line);flex:none}
.sp-att{display:none;width:7px;height:7px;border-radius:50%;background:var(--amber);box-shadow:0 0 6px rgba(244,169,42,.7);flex:none}
.sp-att.on{display:block}
.sp-chev{width:12px;height:8px;flex:none;fill:none;stroke:var(--dim);stroke-width:1.6;stroke-linecap:round;stroke-linejoin:round}

.scopemenu{display:none;position:absolute;top:calc(100% + 10px);left:0;z-index:70;width:340px;padding:18px;
  background:var(--menu-bg);border:1px solid var(--glass-line);border-radius:16px;box-shadow:var(--menu-shadow)}
.scopemenu.on{display:flex;flex-direction:column;gap:14px;animation:coachIn .18s ease}
.scopemenu .selwrap{width:100%}
.scopemenu .selwrap select,.scopemenu .selwrap.patch select{width:100%;min-width:0;height:40px;border-radius:var(--r-sm);
  background-color:var(--panel2);font-weight:500}
.scopemenu .acctnav{width:100%;align-items:flex-end}
.scopemenu .acctnav .selwrap{flex:1;min-width:0}
.scopemenu .stepbtn.pin{width:40px;height:40px;border-radius:var(--r-sm);border:1px solid var(--glass-line);background:var(--soft)}
.scopemenu .patchnav{width:100%}
.selwrap>span{font-family:var(--font-mono);font-size:11px;letter-spacing:.12em}

/* the coach mark now lives inline at the top of the scope menu */
.scopemenu .coach{position:static;width:auto;margin:-4px -4px 0;padding:12px 14px;border-radius:12px;
  background:var(--tint-cyan);border:1px solid rgba(91,209,230,.45);box-shadow:none;animation:none}
.scopemenu .coach::before{display:none}
.coach-b{font-size:13px}.coach-a .mbtn{font-size:13px;min-height:34px}

/* tool buttons: one 40px round size, borderless */
.tb-controls{align-items:center;gap:2px}
.iconbtn,.statusbtn{width:40px;height:40px;border-radius:50%;border:0;background:transparent;color:var(--muted);align-self:center}
.iconbtn:hover,.statusbtn:hover{background:var(--hover-tint);color:var(--txt)}
.bellwrap,.statuswrap{align-self:center}
.bellwrap.has .iconbtn.bell{background:rgba(255,84,104,.10)}
.tb-sep{width:1px;height:24px;background:var(--glass-line);margin:0 8px}
.bbadge{top:-2px;right:-2px;font-size:11px;box-shadow:0 0 0 2px var(--bg)}
.bellmenu,.statusmenu{background:var(--menu-bg);border-color:var(--glass-line);border-radius:16px;box-shadow:var(--menu-shadow)}
.bm-head,.bm-clear{font-size:11px}.bm-ev .bt{font-size:13.5px}.bm-ev .bd,.sm-body{font-size:13px}.bm-ev .bw{font-size:11px}
.bm-empty{font-size:13px}
.sm-acts .mbtn{font-size:13px;min-height:34px}
.statusbtn::after,nav a::after{font-size:11px}

/* ---- top-right menus: layout pass ---- */
.modal{position:relative}
/* scrollbars: clear of the rounded corners, and inside the right padding of the long modal */
.modal,.sidebar,.kpop,.bellmenu,.statusmenu,.upanel{--sb-inset:12px}
@media(any-pointer:fine){
  .modal.about{scrollbar-gutter:stable;padding-right:16px}
}
.mx{position:absolute;top:12px;right:14px;background:none;border:0;color:var(--muted);font-size:24px;line-height:1;
  cursor:pointer;padding:4px 8px;border-radius:8px}
.mx:hover{color:var(--txt);background:var(--hover-tint)}
.modal .mb{font-size:14px;margin-bottom:18px}
.modal.rfm{max-width:560px}
.modal.rfm .mactions{margin-top:16px}
.datarow{gap:12px;margin-bottom:0}
.dcard{padding:16px;border-radius:12px}
.dct{display:flex;align-items:center;gap:8px;font-size:14.5px;margin-bottom:8px}
.dct .csr-ic{margin:0;width:18px;height:18px;color:var(--cyan);flex:none}
.dcd{font-size:13px;line-height:1.55;margin-bottom:16px}
.dcard .mbtn{font-size:13px;min-height:40px}
.dfoot{display:block;margin-top:10px;min-height:20px;font-size:12px;color:var(--dim);line-height:1.45}
.dfoot.tlmchk{display:flex;align-items:center;gap:7px;color:var(--muted);cursor:pointer}
.dfoot.tlmchk input{margin:0}
.linky{font-size:12px}
.pastehint{font-size:12px}
.onlinebar{margin-top:0;padding:14px 16px;border-radius:12px;gap:18px}
.onlinebar .ol-s{font-size:13px;margin-top:0;color:var(--muted)}
#olWhen,#mdlWhen{display:block;margin-top:6px;font-size:11.5px;line-height:1.5}
#mdlWhen{color:var(--dim);font-variant-numeric:tabular-nums}#mdlBar{margin-top:12px}#mdlBar .tlmchk{display:flex;gap:8px;align-items:center;margin-top:8px}
#olWhen .olstale{display:block;color:var(--amber);font-family:inherit;font-size:12.5px;font-weight:600;margin-top:4px}
.tlmcard{margin-top:0;padding:4px 16px 14px;border-radius:12px;background:var(--panel2)}
.tlmrow{font-size:13.5px;margin:0;padding:9px 0;border-bottom:1px solid var(--line);min-height:36px;box-sizing:border-box}
.tlmrow>label,.tlmrow>.tlml{min-width:170px}
.tlmrow.tlmhint{padding:0 0 10px 182px;margin-top:-4px;font-size:12px;color:var(--dim);min-height:0}
.tlmrow:has(+ .tlmhint){border-bottom:0}
.tlmrow select{font-size:13px;min-height:32px}
.tlmgroups{flex:1;min-width:0;gap:8px 16px}
.tlmcard .tlmbtn{font-size:12.5px;min-height:32px;padding:6px 14px}
.tlmcard .mbtn.danger{background:rgba(235,110,110,.06)}
.tlmcard .mbtn.danger:hover{background:rgba(235,110,110,.16);color:#ffd9d9}
#tlmDisk{min-width:170px;color:var(--txt)}
.tlmcard>.dmnote{margin-top:10px;font-size:12px}
.tlmerr:empty{display:none}
.dmnote{font-size:12px}
@media(max-width:640px){
  .tlmrow>label,.tlmrow>.tlml,#tlmDisk{min-width:0;flex:1 1 100%}
  .tlmrow.tlmhint{padding-left:0}
  .onlinebar{flex-direction:column;align-items:stretch}
  .modal{padding:22px 18px 18px}
}
/* ==== settings window: sections on the left, one on the right, always the same size ==== */
.modal.setw{display:grid;grid-template-columns:232px minmax(0,1fr);max-width:1000px;height:min(720px,calc(100vh - 48px));padding:0;text-align:left;overflow:hidden}
.set-l{display:flex;flex-direction:column;min-height:0;padding:26px 14px 22px;border-right:1px solid var(--glass-line);
  background:linear-gradient(180deg,rgba(91,209,230,.05),transparent 55%)}
.set-l .mh{margin:0 0 18px;padding:0 12px}
.set-tabs{display:flex;flex-direction:column;gap:4px}
.set-tabs button{display:flex;align-items:center;gap:12px;height:44px;padding:0 12px;border:0;border-radius:10px;background:transparent;
  color:var(--muted);font:500 14.5px var(--font-display);text-align:left;cursor:pointer;transition:.13s}
.set-tabs button:hover{background:var(--hover-tint);color:var(--txt)}
.set-tabs button[aria-selected="true"]{background:var(--tint-cyan);color:var(--cyan)}
.set-tabs .csr-ic{width:19px;height:19px;margin:0;flex:none}
.setw :is(button,input,select,a):focus-visible{outline:2px solid var(--cyan);outline-offset:2px}
.set-n{margin:auto 0 0;padding:16px 12px 0;font-size:12px;line-height:1.5;color:var(--muted)}
.set-r{min-height:0;overflow-y:auto;padding:26px 28px 24px}
.set-p>h3{margin:0 40px 18px 0;font-size:19px;font-weight:600;line-height:1.3}
.set-p .mb{margin:14px 0 0;min-height:18px}
.setw .tlmrow.tlmhint{display:block}
.setw .tlmrow:has(+ .tlmerr){border-bottom:0}
@media(any-pointer:fine){ .set-r{scrollbar-gutter:stable;padding-right:16px} }
@media(max-width:760px){
  #dataModal{padding:12px}
  .modal.setw{height:min(720px,calc(100vh - 24px));grid-template-columns:minmax(0,1fr);grid-template-rows:auto minmax(0,1fr)}
  .set-l{padding:16px 10px 8px;border-right:0;border-bottom:1px solid var(--glass-line)}
  .set-l .mh{margin:0 0 10px;padding:0 8px}
  .set-n{display:none}
  .set-tabs{display:grid;grid-template-columns:repeat(5,minmax(0,1fr));gap:2px}
  .set-tabs button{flex-direction:column;justify-content:center;gap:5px;height:54px;padding:0;font-size:11.5px;white-space:nowrap}
  .set-r{padding:16px 18px 18px}
  .set-p>h3{display:none}
  .setw .tlmrow:has(>input,>select)>label{flex:1 1 0}
  .setw .datarow{flex-direction:column}.setw .datarow.three .dcard{flex:none}
}
@media(max-width:760px) and (any-pointer:fine){ .set-r{padding-right:6px} }
/* alerts + status menus */
.bellmenu{width:360px}
.bm-head{padding:12px 14px}
.bm-clear{padding:4px 6px;margin:-4px -6px;border-radius:6px}
.bm-clear:hover{background:var(--hover-tint)}
.bm-ev{padding:12px 14px;gap:11px}
.bm-ev.new:not(.bad){background:rgba(244,169,42,.06)}
.bm-ev .bw{display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin-top:6px}
.bm-ev .bw a{margin-left:auto;font-family:inherit;letter-spacing:0;font-size:12px}
.statusmenu{width:300px;padding:16px}
.sm-head{font-size:14.5px;margin-bottom:6px}
.sm-acts{display:grid;grid-template-columns:1fr 1fr;gap:8px;margin-top:14px}
.sm-acts .mbtn{width:100%;padding:8px 10px;min-height:36px}
.sm-acts #smAuto,.sm-acts .dmnote{grid-column:1/-1}
.sm-acts .mbtn:not(.danger){background:transparent;color:var(--txt);border-color:var(--line)}
.sm-acts .mbtn:not(.danger):hover{border-color:var(--hover-line);background:var(--hover-tint)}
.sm-acts .mbtn.on{border-color:rgba(74,222,128,.5);color:#4ade80}
@media(max-width:760px){
  .bellmenu,.statusmenu{position:fixed;top:auto;left:12px;right:12px;width:auto;max-height:75vh;overflow:auto}
}
/* Kestrel drawer actions */
.kacts{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:14px}
.kacts .kbtn{display:inline-flex;align-items:center;justify-content:center;gap:8px;min-height:40px;padding:8px 12px;
  font-size:13px;text-decoration:none;color:var(--txt);box-sizing:border-box}
.kacts .kbtn i{display:inline-grid;width:17px;height:17px;color:var(--amber)}
.kacts .kbtn i svg{width:17px;height:17px}
.kacts .kbtn:hover{border-color:rgba(244,169,42,.55)}
.kon{width:100%;min-height:42px}
.kstat{display:flex;gap:10px;align-items:center;margin-top:14px;padding-top:12px;border-top:1px solid var(--line);font-size:12.5px;color:var(--txt)}
.kstat span{font-family:var(--font-mono);font-size:11px;letter-spacing:.12em;text-transform:uppercase;color:var(--dim)}

.ov-srv b{color:var(--txt)}.ov-cov{color:var(--dim)}
.statusbtn{position:relative}

/* ---- modals + limited-data banner ---- */
.modal-back{background:rgba(4,8,13,.6);backdrop-filter:blur(6px)}
:root[data-theme="light"] .modal-back{background:rgba(23,35,47,.25)}
.modal{border-radius:var(--r-lg);background:var(--menu-bg);border-color:var(--glass-line);box-shadow:var(--menu-shadow)}
.limited-note{margin:6px 32px 0;border-radius:var(--r-md);font-size:13.5px}

@media(max-width:760px){
  .topbar{padding:14px 14px 10px;gap:10px}
  .tb-scope{order:3;width:100%}
  .scopepill{flex:1;max-width:none}
  .scopemenu{width:min(340px,calc(100vw - 100px))}
  .tb-controls{margin-left:auto;width:auto}
  .limited-note{margin:6px 14px 0}
}

/* ==== CSR Hybrid — Overview layer (spec 3) ====================================
   Appended after the spec-2 shell block. Pairs with heroHTML / clusterHTML / pbars /
   showCard. New classes are prefixed ov- / pb- / sig- so nothing collides with .hero
   (kpiRow) or .bar-*.
   ========================================================================== */

/* ---- pilot hero: the ONE panel with the accent line, HUD grid and a bracket ---- */
.ov-hero{position:relative;overflow:hidden;display:flex;align-items:center;justify-content:space-between;
  flex-wrap:wrap;gap:28px;padding:30px 34px;margin-bottom:6px;border-radius:var(--r-lg);
  background:var(--glass);border:1px solid var(--glass-line);box-shadow:var(--glass-shadow);
  -webkit-backdrop-filter:blur(24px);backdrop-filter:blur(24px)}
.ov-hero::before{content:"";position:absolute;inset:0 0 auto 0;height:3px;background:linear-gradient(90deg,var(--cyan),var(--amber))}
.ov-hero::after{content:"";position:absolute;inset:0;pointer-events:none;
  background-image:linear-gradient(var(--hud-grid) 1px,transparent 1px),linear-gradient(90deg,var(--hud-grid) 1px,transparent 1px);
  background-size:48px 48px;-webkit-mask-image:radial-gradient(100% 100% at 50% 0,#000 20%,transparent 80%);
  mask-image:radial-gradient(100% 100% at 50% 0,#000 20%,transparent 80%)}
.ov-hero>*{position:relative;z-index:1}
.ov-who{display:flex;align-items:center;gap:24px;min-width:0}
.ov-ava{flex:none;width:92px;height:92px;border-radius:24px;padding:2px;background:linear-gradient(135deg,var(--cyan),var(--amber));box-shadow:0 8px 30px rgba(0,0,0,.35)}
.ov-ava img,.ov-ava-ph{width:100%;height:100%;border-radius:22px;object-fit:cover;display:flex;align-items:center;justify-content:center;background:var(--panel2);color:var(--dim)}
.ov-ava-ph .csr-ic{width:44px;height:44px;stroke-width:1.4}
.ov-id{min-width:0}
.ov-tags{display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin-bottom:8px}
.ov-rank{font-size:17px;font-weight:500;color:var(--cyan)}
.ov-tag{font-family:var(--font-mono);font-size:11px;letter-spacing:.1em;padding:3px 8px;border-radius:6px;border:1px solid var(--glass-line);color:var(--muted)}
.ov-handle{margin:0 0 8px;font-size:44px;font-weight:700;line-height:1.05;letter-spacing:-.01em;color:var(--txt)}
.ov-handle a.lk{color:inherit;text-decoration:none}
.ov-handle a:hover{color:var(--cyan)}
.ov-handle .ext{font-size:22px;color:var(--dim);font-weight:400}
.ov-org{font-size:26px;font-weight:300;color:var(--dim);margin-left:12px;text-decoration:none}
.ov-sub{font-size:14px;color:var(--muted);margin-bottom:14px}.ov-sub b{color:var(--txt);font-weight:500}
.ov-sum{display:flex;flex-wrap:wrap;gap:4px 18px;font-family:var(--font-mono);font-size:13px;letter-spacing:.08em;text-transform:uppercase;color:var(--dim)}
.ov-sum b{color:var(--txt);font-weight:400}
.ov-nums{display:flex;align-items:center;gap:34px}
.ov-ring{display:flex;flex-direction:column;align-items:center;gap:8px}
.ov-rg{position:relative;width:76px;height:76px}
.ov-rg svg{width:76px;height:76px;transform:rotate(-90deg)}
.ov-rg circle{fill:none;stroke-width:4}.ov-rt{stroke:var(--glass-line)}.ov-rv{stroke:var(--cyan);stroke-linecap:round}
.ov-rg span{position:absolute;inset:0;display:flex;align-items:center;justify-content:center;font-family:var(--font-mono);font-size:18px}
.ov-k{font-family:var(--font-mono);font-size:11px;letter-spacing:.1em;text-transform:uppercase;color:var(--dim);text-align:center}
.ov-k.c{color:var(--cyan);text-align:right;margin-top:6px}
.ov-big{text-align:right}
.ov-n{font-size:80px;font-weight:300;line-height:.95;letter-spacing:-.03em;font-variant-numeric:tabular-nums}
.ov-s{font-family:var(--font-mono);font-size:12px;color:var(--dim);margin-top:3px}

/* ---- chart + clusters row ---- */
.ov-mid{display:grid;grid-template-columns:minmax(0,8fr) minmax(0,4fr);gap:20px}
.ov-chart{display:flex;flex-direction:column}
.ov-chart::after{display:block;content:"";position:absolute;top:12px;right:12px;width:16px;height:16px;left:auto;bottom:auto;
  border:0;border-top:2px solid var(--cyan);border-right:2px solid var(--cyan);border-radius:0;opacity:.8}  /* the one card bracket */
.ov-chart h3{display:flex;align-items:center;justify-content:space-between;gap:12px;padding-right:22px}
.ov-chart #patchChart{flex:1;display:flex}
.chart-reset{border-radius:999px;font-size:12px;min-height:30px;padding:0 12px;color:var(--amber);border-color:rgba(244,169,42,.55);background:var(--tint-amber)}
.ov-clusters{display:grid;grid-template-rows:repeat(3,1fr);gap:16px}
.ov-cl{padding:16px 20px;display:flex;flex-direction:column;justify-content:center;border-radius:var(--r-lg);
  background:var(--glass);border:1px solid var(--glass-line);box-shadow:var(--glass-shadow)}
.ov-ch{font-family:var(--font-mono);font-size:11px;letter-spacing:.1em;text-transform:uppercase;color:var(--dim);
  border-bottom:1px solid var(--glass-line);padding-bottom:6px;margin-bottom:12px}
.ov-cp{display:flex;justify-content:space-between;gap:12px}.ov-cp>div:last-child{text-align:right}
.ov-cv{font-family:var(--font-mono);font-size:22px;color:var(--txt);font-variant-numeric:tabular-nums}
.ov-cv.red{color:var(--red)}.ov-cv.na{color:var(--dim);font-size:18px}
.ov-ck{font-family:var(--font-mono);font-size:11px;letter-spacing:.1em;text-transform:uppercase;color:var(--muted)}

/* ---- pbars(): patch chart as buttons ---- */
.pb-plot{position:relative;flex:1;min-height:270px;margin-left:36px}
.pb-gl{position:absolute;left:0;right:0;height:1px;background:var(--grid)}
.pb-gl span{position:absolute;right:calc(100% + 8px);top:-7px;font-family:var(--font-mono);font-size:11px;color:var(--dim)}
.pb-bars{position:absolute;inset:0;display:flex}
.pb-bar{flex:1;min-width:0;position:relative;display:flex;flex-direction:column;align-items:center;padding:28px 0 30px;
  background:none;border:0;border-radius:10px;color:inherit;font:inherit;cursor:pointer}
.pb-bar:hover{background:var(--tint-cyan)}
.pb-trk{position:relative;flex:1;width:100%;display:flex;justify-content:center}
.pb-col{position:absolute;bottom:0;width:min(36px,62%);border-radius:6px 6px 2px 2px;border-top:2px solid var(--cyan);
  background:linear-gradient(180deg,color-mix(in srgb,var(--cyan) 80%,transparent),color-mix(in srgb,var(--cyan) 18%,transparent))}
.pb-val{position:absolute;display:flex;flex-direction:column;align-items:center;gap:2px;font-family:var(--font-mono);font-size:11px;color:var(--muted);white-space:nowrap}
.pb-peak{font-style:normal;font-size:11px;letter-spacing:.12em;color:var(--cyan);border:1px solid color-mix(in srgb,var(--cyan) 45%,transparent);border-radius:4px;padding:0 4px}
.pb-x{position:absolute;bottom:6px;max-width:100%;padding:0 2px;font-family:var(--font-mono);font-size:12px;color:var(--dim);overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.pb-bar.sel .pb-col{border-top-color:var(--amber);box-shadow:0 0 18px color-mix(in srgb,var(--amber) 30%,transparent);
  background:linear-gradient(180deg,var(--amber),color-mix(in srgb,var(--amber) 25%,transparent))}
.pb-bar.sel .pb-val,.pb-bar.sel .pb-x{color:var(--amber)}
.pb-bars.has-sel .pb-bar:not(.sel) .pb-col{opacity:.45}
/* a wipe scope: the patches outside it stay, faded */
.pb-bar.out .pb-col{opacity:.18}
.pb-bar.out .pb-val,.pb-bar.out .pb-x{opacity:.4}
.pb-tip{display:none;position:absolute;top:-8px;left:50%;transform:translate(-50%,-100%);z-index:20;width:max-content;max-width:260px;
  padding:9px 11px;border-radius:10px;background:var(--menu-bg);border:1px solid var(--glass-line);box-shadow:var(--menu-shadow);
  font-family:var(--font-mono);font-size:12px;line-height:1.5;color:var(--muted);text-align:left;white-space:normal;pointer-events:none}
.pb-tip b{color:var(--txt);font-weight:400}
.pb-bar:hover .pb-tip,.pb-bar:focus-visible .pb-tip{display:block}
.pb-bar:first-child .pb-tip{left:0;transform:translate(0,-100%)}
.pb-bar:last-child .pb-tip{left:auto;right:0;transform:translate(0,-100%)}

/* ---- signature cards (ships + guns share .sig) ---- */
.showcase{gap:20px}
.sig{display:flex;flex-direction:column;overflow:hidden;border-radius:var(--r-lg);
  background:var(--glass);border:1px solid var(--glass-line);box-shadow:var(--glass-shadow)}
.sig-art{position:relative;height:172px;background-size:cover;background-position:center;background-color:var(--panel2)}
.sig-art::after{content:"";position:absolute;inset:auto 0 0 0;height:60px;background:linear-gradient(0deg,var(--panel2),transparent);opacity:.9}
:root[data-theme="light"] .sig-art::after{display:none}
.sig-art.ph{display:flex;align-items:center;justify-content:center;color:var(--dim)}
.sig-art.ph .csr-ic{width:60px;height:60px;stroke-width:1.4;opacity:.6}
.sig-rank{position:absolute;top:12px;left:12px;z-index:2;font-family:var(--font-mono);font-size:12px;padding:3px 8px;border-radius:6px;
  background:var(--menu-bg);border:1px solid var(--glass-line);color:var(--amber)}
.sig-placard{position:absolute;right:12px;bottom:12px;z-index:2;height:58px;min-width:58px;max-width:150px;padding:8px;border-radius:14px;
  display:flex;align-items:center;justify-content:center;background:linear-gradient(180deg,#fbfcfe,#eef2f7);box-shadow:0 6px 20px rgba(0,0,0,.4)}
.sig-placard img{max-height:42px;max-width:132px;object-fit:contain;display:block}
.sig-body{padding:14px 20px 18px;display:flex;flex-direction:column;gap:9px;min-width:0}
.sig-name{margin:0;font-size:22px;font-weight:700;min-width:0}
.sig-name a,.sig-name>.nm{display:flex;align-items:baseline;gap:6px;min-width:0;color:var(--txt);text-decoration:none}
.sig-name a:hover{color:var(--cyan)}
.sig-name .nm{overflow:hidden;text-overflow:ellipsis;white-space:nowrap}   /* Constellation Mk IV Phoenix */
.sig-name .ext{font-size:15px;color:var(--dim);font-weight:400;flex:none}
.sig .show-chips{margin-top:0}
.chip-c{font-size:11px;letter-spacing:.08em;text-transform:uppercase;border-radius:5px}
.chip-c.mk{color:var(--muted)}
.sig-count{font-family:var(--font-mono);font-size:15px;color:var(--amber)}
.sig-count.g{color:var(--cyan)}
/* HUD chips: one row of key + value pills (also restyles any other .mchip) */
.mchips{gap:6px;margin-top:0}
.mchip{flex-direction:row;align-items:center;gap:6px;padding:4px 8px;white-space:nowrap;border-radius:6px;
  border:1px solid var(--glass-line);background:var(--soft)}
.mchip.to{border-left-color:var(--glass-line);background:var(--soft)}
.mchip .mk{font-size:11px;letter-spacing:.1em;color:var(--dim)}
.mchip .mv,.mchip.to .mv{font-size:12px;font-weight:400;color:var(--cyan)}
.mchip:not(.to) .mv{color:var(--txt)}
.mchip.na{background:transparent}.mchip.na .mv{color:var(--dim)}

/* the art scanner sweep is off on the Overview (calm); chart sweeps elsewhere stay */
.sig-art::before{display:none}

/* ---- old Overview blocks no longer rendered (safe to delete later): .profile on
        Overview, .snap, .show-card/.show-img/.show-body. .profile stays for Orgs: ---- */
.profile{border-radius:var(--r-lg);background:var(--glass);border:1px solid var(--glass-line);box-shadow:var(--glass-shadow)}
.profile img{border-radius:16px}
.profile .pf .l{font-family:var(--font-mono);font-size:11px;letter-spacing:.1em}

@media(max-width:1180px){ .ov-mid{grid-template-columns:1fr} .ov-clusters{grid-template-rows:none;grid-template-columns:repeat(3,1fr)} }
@media(max-width:1000px){ .showcase{grid-template-columns:repeat(2,minmax(0,1fr))} .ov-n{font-size:64px} .ov-hero{padding:26px} }
@media(max-width:760px){
  .ov-clusters{grid-template-columns:1fr} .showcase{grid-template-columns:1fr}
  .ov-handle{font-size:32px}.ov-org{font-size:20px} .ov-nums{width:100%;justify-content:space-between}
  .pb-plot{margin-left:30px} .pb-peak{display:none}
}

/* ==== CSR Hybrid — split bar (spec 4) — after the spec-3 block ==== */
.sb{display:flex;flex-direction:column;gap:14px}
.sb-head{display:flex;align-items:baseline;gap:10px}
.sb-big{font-size:34px;font-weight:500;line-height:1;font-variant-numeric:tabular-nums;color:var(--txt)}
.sb-small{font-family:var(--font-mono);font-size:11px;letter-spacing:.1em;text-transform:uppercase;color:var(--muted)}
.sb-bar{display:flex;gap:3px;height:14px;border-radius:999px;overflow:hidden;background:var(--track)}
.sb-seg{min-width:4px;height:100%}
.sb-seg:first-child{border-radius:999px 0 0 999px}.sb-seg:last-child{border-radius:0 999px 999px 0}
.sb-seg:only-child{border-radius:999px}
.sb-legend{list-style:none;margin:0;padding:0;display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:8px 24px}
.sb-row{display:flex;align-items:center;gap:10px;padding:6px 0;border-bottom:1px solid var(--glass-line);font-size:14px}
.sb-sw{width:10px;height:10px;border-radius:3px;flex:none}
.sb-l{flex:1;min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap;color:var(--txt)}
.sb-v{font-family:var(--font-mono);font-size:13px;color:var(--muted);font-variant-numeric:tabular-nums}
.sb-p{font-family:var(--font-mono);font-size:13px;color:var(--txt);min-width:4ch;text-align:right;font-variant-numeric:tabular-nums}
.sb-empty{opacity:.5}

/* ==== CSR Hybrid — Blueprints polish (spec 5) — after the spec-4 block ====
   CSS only (plus BP_PAGE 25 -> 20 in the JS). No markup or id changes. */

/* 1. Armour sets: two columns that read DOWN then across (CSS columns, not grid), so
      the progress-sorted order is kept. Only the armour card has .bpbar right before
      .bsets — the ship-weapon ladders card has no tabs and is untouched. */
.bpbar + .bsets{display:block;columns:2 460px;column-gap:44px}
.bpbar + .bsets>.bset{break-inside:avoid}
.bpbar + .bsets>.foot-link,.bpbar + .bsets>.empty{column-span:all;display:inline-flex;margin-top:12px}
.bsgo{width:150px}                 /* fixed, so the slot squares line up row to row */
#bpBoard>.grid2{margin-top:20px}    /* armour card no longer touches the ladders/grid row */

/* 2. Slot squares: a slot the set doesn't have reads as "no such piece", not as an
      empty (missing) box — faint centre dot, no border. */
.bsq.na,.bdot.na{border-color:transparent;opacity:1;position:relative}
.bsq.na::after,.bdot.na::after{content:"";position:absolute;inset:0;margin:auto;width:4px;height:4px;border-radius:50%;background:var(--glass-line)}
.bsq,.bdot{width:20px;height:20px;font-size:11px}
.bsq{border-radius:5px}
.bsq.on,.bdot.on{color:#06121f}
:root[data-theme="light"] .bsq.on,:root[data-theme="light"] .bdot.on{color:#fff}

/* 3. Ship components grid: a complete cell (owned = total) gets a SOLID fill with
      dark text — the 50% heat tint left "8/8" at ~1.5:1. */
.bgrid td{border-radius:var(--r-sm);border-color:var(--glass-line)}
.bgrid td.full{background:var(--cyan);border-color:var(--cyan)}
.bgrid td.full b,.bgrid td.full span{color:#06121f}
:root[data-theme="light"] .bgrid td.full b,:root[data-theme="light"] .bgrid td.full span{color:#fff}
.bgrid td.na{border-color:transparent}

.bppl{font-size:11px}

/* 5. Library list: date column, name and category align on one baseline grid */
#bpList .tev{display:grid;grid-template-columns:96px minmax(0,1fr) auto;align-items:baseline;column-gap:16px}
#bpList .tev .tw{min-width:0}
#bpList .tev .tv{margin-left:0}

/* ==== spec 6: HUD polish (Nov 2026) ==== */
/* type baseline: one scale, nothing under 12px, mono for numbers and labels only */
:root{--fs-xs:12px;--fs-sm:13px;--fs-md:14px}
.kpi .l{font-size:var(--fs-xs);letter-spacing:.08em}
.kpi .s,.gs,.card h3 .u{font-family:var(--font-display);font-size:var(--fs-sm);letter-spacing:0;
  text-transform:none;color:var(--muted)}
.callout{font-size:var(--fs-md);line-height:1.6}
.patch-meta,.foot-disc,.side-foot,.bppl{font-size:var(--fs-xs)}
.bar-row .nm{font-size:var(--fs-md)}
.bar-row .vv{font-size:var(--fs-sm)}
.kpi .v,.bar-row .vv{font-variant-numeric:tabular-nums}
/* small labels, chips and table cells that sat at 8.5–11.5px. Selectors match the rules
   they override, so the later one wins at the same specificity */
.tev .td,.tev .tv,.mchip .mk,.bar-row .vv .vv-u,.bgrid td span,.bgrid th,.sitem .sk2,.sitem .sk2 b,
.vpill.sm .vc,details.fold.nf > summary .nfm,details.fold.nf .nfb,.cbrow .cbsub,.cbrow .cbw,.pb-gl span,
.wbar span,.row .foot-link,.pager .foot-link,.spec .ss,.profile .pf .l,.ov-ch,.slight .sm,.ov-tag,.ov-k,
.cbh,.pager .pgi,details.fold > summary .cnt,.act .ad2,.bpk,.gnum,.bph,.sp-k,.scope-badge,.pb-val,
.sb-small,.ov-ck,.chip-c,.card h3 .u,.bsc .u,.bset .bsgo,.pb-peak,.wscan .wsub,.amore{font-size:var(--fs-xs)}
/* heatmap and spec-sheet axis labels and tiny badges sit in cells too narrow for 12px */
.heat .hl,.heat .hx,.spec .sk,.beta,.kind-main,.kind-aff,.org-card .obadge .k{font-size:11px}

/* panels: bevelled top-right and bottom-left corners, a cyan top edge, a faint lit top.
   corner-shape cuts the border and background together, so nothing inside is clipped.
   Browsers without it keep the asymmetric radius. */
.card,.kpi,.callout{border-radius:3px 14px 3px 14px;corner-shape:round bevel round bevel}
.card,.kpi{border-top-color:color-mix(in srgb,var(--cyan) 55%,transparent);
  background-image:linear-gradient(180deg,color-mix(in srgb,var(--cyan) 6%,transparent),transparent 45%)}
.callout{border-left:3px solid var(--cyan)}
/* readouts */
.kpi .v{font-size:38px;color:color-mix(in srgb,var(--txt) 90%,var(--cyan));
  text-shadow:0 0 18px color-mix(in srgb,var(--cyan) 35%,transparent)}
.kpi .l::before{content:"";display:inline-block;width:6px;height:6px;background:var(--cyan);
  margin-right:8px;vertical-align:1px}
/* group heads: a rule with a lit cyan rail under the title */
.ghead{position:relative;padding-bottom:12px;border-bottom:1px solid var(--line)}
.ghead::after{content:"";position:absolute;left:0;bottom:-1px;width:140px;height:2px;background:var(--cyan);
  box-shadow:0 0 10px color-mix(in srgb,var(--cyan) 60%,transparent)}
.gnum{color:var(--amber);background:var(--tint-amber)}
.card h3{letter-spacing:.12em}
/* bars: a lit gradient, amber for the top entry of a list */
.bar-fill{background:linear-gradient(90deg,color-mix(in srgb,var(--cyan) 30%,transparent),var(--cyan));
  box-shadow:0 0 8px color-mix(in srgb,var(--cyan) 35%,transparent)}
.bar-row:first-child .rk,.bar-row:first-child .vv{color:var(--amber)}
/* light theme: glows read as smudges on white */
:root[data-theme="light"] .kpi .v{text-shadow:none;color:var(--txt)}
:root[data-theme="light"] .ghead::after,:root[data-theme="light"] .bar-fill{box-shadow:none}

/* sidebar: scrolls inside itself when the window is short, and lists the open tab's
   groups ("On this page") in the space under the nav on long pages */
.sidebar{overflow-x:hidden;overflow-y:auto}
.side-toc{display:flex;flex-direction:column;gap:1px;flex:1 1 auto;min-height:0;overflow-y:auto;
  margin:16px 0 12px;padding:14px 4px 0;border-top:1px solid var(--line)}
.side-toc[hidden]{display:none}
.toc-h{font-family:var(--font-mono);font-size:var(--fs-xs);letter-spacing:.12em;text-transform:uppercase;
  color:var(--dim);padding:0 10px 8px}
.side-toc button{all:unset;box-sizing:border-box;cursor:pointer;display:flex;gap:10px;align-items:baseline;
  padding:6px 10px;border-radius:6px;color:var(--muted);font-size:var(--fs-sm);line-height:1.3}
.side-toc button i{font-style:normal;font-family:var(--font-mono);font-size:var(--fs-xs);color:var(--dim)}
.side-toc button:hover{color:var(--txt);background:var(--tint-cyan)}
.side-toc button.on{color:var(--cyan);background:var(--tint-cyan)}
.side-toc button.on i{color:var(--amber)}
.side-toc button:focus-visible{outline:2px solid var(--cyan);outline-offset:-2px}
@media(max-width:1120px),(max-height:760px){ .side-toc{display:none} }
@media(max-height:720px){ .side-foot{gap:8px} .foot-disc{display:none} }

/* ---- page art (layout B): a hero on the page's #1, top-3 picture tiles, row thumbnails.
   A subject with no picture keeps its slot: the list's icon on a dark panel, same size,
   so rows stay aligned and the ranking never skips anyone. */
.phero{position:relative;height:290px;border-radius:var(--r-lg,12px);overflow:hidden;margin:6px 0 16px;
  border:1px solid rgba(91,209,230,.24);background:#070b11 linear-gradient(135deg,#0d1824,#070b11)}
.phero.nok{height:190px}
.phero .phi{position:absolute;inset:0}
.phero .phi>img{object-position:center 45%}
.phi>img,.bgi>img,.bthumb>img,.bxth>img,.sig-art>img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover;display:block}
.bgi,.bthumb,.bxth,.sig-art{position:relative;overflow:hidden}
.phero .phi.ph{display:flex;align-items:center;justify-content:flex-end;padding-right:6%;color:rgba(91,209,230,.16)}
.phero .phi.ph .csr-ic{width:240px;height:240px;stroke-width:.8}
.phero::after{content:"";position:absolute;inset:0;pointer-events:none;
  background:linear-gradient(90deg,rgba(7,11,17,.96) 0%,rgba(7,11,17,.8) 32%,rgba(7,11,17,.18) 72%,rgba(7,11,17,0) 100%),
             linear-gradient(0deg,rgba(7,11,17,.92),rgba(7,11,17,0) 48%)}
.phero .ph-tx{position:absolute;left:32px;top:22px;z-index:2;max-width:70%}
.phero .ph-eb{font-family:var(--font-mono);font-size:var(--fs-xs,12px);letter-spacing:.16em;text-transform:uppercase;color:#f4a92a}
.phero .ph-t{font-family:var(--font-display);font-size:34px;font-weight:700;line-height:1.1;margin-top:8px;color:#fff;
  white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.phero .ph-t a{color:inherit;text-decoration:none}
.phero .ph-t a:hover{color:#5bd1e6}
.phero .ph-s{font-family:var(--font-mono);font-size:var(--fs-sm,13px);color:#9fb4c6;margin-top:8px}
.phero .ph-k{position:absolute;left:24px;right:24px;bottom:18px;z-index:2}
.phero .ph-k .hero{margin:0;display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:12px}
.phero .ph-k .kpi{background:rgba(10,18,28,.74);backdrop-filter:blur(6px);border-color:rgba(91,209,230,.22);
  padding:12px 16px;min-height:0;color:#dbe7f4}
.phero .ph-k .kpi .v{font-size:26px;color:#fff}
.phero .ph-k .kpi .l,.phero .ph-k .kpi .s{color:#9fb4c6}
.bgal{display:grid;grid-template-columns:repeat(3,minmax(0,1fr));gap:12px;margin:2px 0 14px}
.bgt{position:relative;border-radius:var(--r-md,8px);overflow:hidden;background:var(--tile);border:1px solid var(--line);
  display:flex;flex-direction:column;min-width:0}
.bgt .bgi{display:block;aspect-ratio:16/9;max-height:170px;background-size:cover;background-position:center;background-color:#0b1520}
.bgt .bgr{position:absolute;left:9px;top:9px;font-family:var(--font-mono);font-size:var(--fs-xs,12px);
  background:rgba(7,11,17,.82);color:#5bd1e6;border:1px solid rgba(91,209,230,.35);border-radius:4px;padding:1px 7px}
.bgt:first-child .bgr{color:#f4a92a;border-color:rgba(244,169,42,.55)}
.bgt .bgn{padding:9px 11px 10px;display:flex;flex-direction:column;gap:3px;min-width:0}
.bgt .bgnm{font-size:var(--fs-md,14px);font-weight:600;color:var(--txt);line-height:1.25;overflow-wrap:anywhere}
.bgt .bgnm a{color:inherit}
.bgt .bgv{font-family:var(--font-mono);font-size:var(--fs-sm,13px);color:var(--cyan)}
.bgt:first-child .bgv{color:var(--amber)}
.bar-row.art{display:grid;grid-template-columns:56px minmax(0,1fr);column-gap:12px;align-items:center}
.bar-row.art>.bthumb{grid-row:1/span 4;width:56px;height:32px;border-radius:4px;background-size:cover;
  background-position:center;background-color:#0b1520;border:1px solid rgba(91,209,230,.16)}
.bar-row.art>*:not(.bthumb){grid-column:2;min-width:0}
.bgi.ph,.bthumb.ph,.bxth.ph{display:flex;align-items:center;justify-content:center;color:rgba(91,209,230,.42);
  background:repeating-linear-gradient(135deg,#0b1520 0 6px,#0d1926 6px 12px)}
.bgi.ph .csr-ic{width:34%;height:auto;max-height:60%}
.bthumb.ph .csr-ic,.bxth.ph .csr-ic{width:18px;height:18px}
.bsn.bxa{display:flex!important;align-items:center;gap:10px}
.bsn.bxa .bxth{flex:none;width:52px;height:30px;border-radius:4px;background-size:cover;background-position:center;
  background-color:#0b1520;border:1px solid rgba(91,209,230,.16)}
:root[data-theme="light"] .bgi.ph,:root[data-theme="light"] .bthumb.ph,:root[data-theme="light"] .bxth.ph{
  color:rgba(14,147,168,.5);background:repeating-linear-gradient(135deg,#e7edf4 0 6px,#eef3f8 6px 12px)}
/* ---- Blueprints collection: totals, every category in the armour-set row style, album */
.bxtot{margin-bottom:20px}
.bxr{display:grid;grid-template-columns:repeat(auto-fill,minmax(150px,1fr));gap:10px}
.bxr-c{background:var(--tile);border:1px solid var(--line);border-radius:8px;padding:10px 12px;min-width:0}
.bxr-n{font-family:var(--font-mono);font-size:var(--fs-xs,11px);letter-spacing:.1em;text-transform:uppercase;color:var(--muted);
  white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.bxr-v{display:flex;align-items:baseline;gap:4px;margin-top:4px}
.bxr-v b{font-size:22px;color:var(--txt);font-weight:600;font-variant-numeric:tabular-nums}
.bxr-v span{color:var(--dim);font-family:var(--font-mono)}
.bxr-v em{margin-left:auto;font-style:normal;font-family:var(--font-mono);color:var(--cyan);font-size:var(--fs-sm,13px)}
.bxr-b{height:4px;background:var(--track);border-radius:2px;margin-top:8px;overflow:hidden}
.bxr-b i{display:block;height:100%;background:var(--cyan)}
#bpBoard>.bxboard,#bpBoard>.bxalb{margin-top:20px}
.bxboard .bsl{flex-wrap:wrap;justify-content:flex-end}
.bxboard .bset .bsn{min-width:170px}
.bxboard.one .bpbar + .bsets{columns:1}
.bxboard.one .bset .bsn{flex:0 0 190px}
.bxboard.one .bsl{flex:1;flex-wrap:nowrap;justify-content:flex-start;overflow:hidden}
.bxboard.one .bsgo{width:90px}
.bxboard.one .bsq{width:18px;height:18px;font-size:10px;border-radius:4px}
.ccol{display:inline-flex;gap:3px;flex:none;margin-right:10px}
.chead{border-bottom:1px solid var(--line)!important;padding-top:0!important}
.chead .ccol{font-family:var(--font-mono);font-size:10.5px;letter-spacing:.1em;text-transform:uppercase;color:var(--muted)}
.bsq.on.new{background:var(--amber);border-color:var(--amber)}
[data-bpplan]{cursor:pointer}
.bphunt{margin-bottom:20px;align-items:start}
.bphit{border-bottom:1px dashed var(--line)}
.bphit:last-child{border-bottom:0}
.bph-r{display:flex;align-items:center;gap:10px;padding:8px 2px;cursor:pointer;min-width:0}
.bph-r:hover{background:var(--tint-cyan)}
.bph-s{flex:none;width:66px;text-align:center;font-family:var(--font-mono);font-size:10.5px;letter-spacing:.06em;padding:2px 0;border-radius:4px;border:1px solid}
.bph-s.ok{color:var(--cyan);border-color:var(--cyan)} .bph-s.no{color:var(--amber);border-color:var(--amber)}
.bph-s.ns{color:var(--dim);border-color:var(--dim);border-style:dashed}
.bph-n{flex:1;min-width:0;display:flex;flex-direction:column}
.bph-n b{font-weight:600;color:var(--txt);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.bph-n .bpk{margin:0;white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.bph-p{flex:0 1 46%;min-width:0;font-size:12px;color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.bph-p .bpst{margin:0 6px 0 0}
.bphit.own .bph-p{color:var(--dim)}
.pinwrap{position:relative;align-self:center}
.pinwrap .iconbtn{position:relative;overflow:visible}
.pinwrap .iconbtn svg{width:18px;height:18px;display:block}
.pinwrap.has .iconbtn{color:var(--amber);border-color:rgba(244,169,42,.5)}
#pinBtn.pinlbl{width:auto;padding:0 10px 0 9px;gap:7px;display:inline-flex;align-items:center}
#pinBtn.pinlbl .pl-t{font-family:var(--font-mono);font-size:11px;letter-spacing:.1em;text-transform:uppercase}
#pinBtn.pinlbl .pl-n{display:none;background:var(--amber);color:#06121f;font-family:var(--font-mono);font-size:11px;font-weight:700;
  border-radius:8px;padding:0 6px;line-height:17px}
#pinBtn.pinlbl .pl-n.on{display:inline-block}
@media(max-width:760px){ #pinBtn.pinlbl .pl-t{display:none} }
.pinmenu{width:380px}
.pm-it{display:flex;align-items:center;gap:10px;padding:10px 13px;border-bottom:1px solid var(--line);cursor:pointer}
.pm-it:last-child{border-bottom:0}
.pm-it:hover{background:var(--tint-cyan)}
.pm-it.own{opacity:.7}
.pm-tx{flex:1;min-width:0;display:flex;flex-direction:column;gap:2px}
.pm-tx b{font-size:13px;color:var(--txt);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.pm-tx span{font-size:11.5px;color:var(--muted);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.pm-tx .bpst{margin:0 5px 0 0}
.pm-empty{padding:14px 13px;font-size:13px;color:var(--muted)}
.bpin.lbl{width:auto;padding:0 12px;height:30px;margin-left:auto;font-size:12.5px;font-family:var(--font-mono);letter-spacing:.04em;
  border:1px solid var(--amber);color:var(--amber);white-space:nowrap}
.bpin.lbl.sm{height:24px;padding:0 8px;font-size:11px;margin-left:0;border-color:var(--line);color:var(--muted)}
.bpin.lbl:hover{border-color:var(--amber);color:var(--amber)}
.bpin.lbl.on,.bpin.lbl.sm.on{background:var(--amber);border-color:var(--amber);color:#06121f}
.ac .pic .bpin.lbl.sm{background:rgba(7,11,17,.8);color:#cfe3f3;border-color:rgba(91,209,230,.35)}
.ac .pic .bpin.lbl.sm.on{background:var(--amber);color:#06121f;border-color:var(--amber)}
.bpret{margin-top:8px}
.bpret summary{cursor:pointer;font-family:var(--font-mono);font-size:11px;letter-spacing:.06em;color:var(--dim);padding:4px 2px}
.bpret summary:hover{color:var(--muted)}
.bph-c{flex:none;width:14px;height:14px;display:grid;place-items:center;color:var(--dim)}
.bph-c::before{content:'';width:6px;height:6px;border-right:1.5px solid currentColor;border-bottom:1.5px solid currentColor;transform:translateX(-2px) rotate(-45deg)}
.bphit.open .bph-c::before{transform:translateY(2px) rotate(-135deg)}
.bph-x{padding:4px 0 12px 76px}
.bpin{all:unset;box-sizing:border-box;flex:none;cursor:pointer;width:24px;height:24px;display:inline-grid;place-items:center;border-radius:5px;
  color:var(--dim);font-size:15px;line-height:1}
.bpin:hover{color:var(--amber);background:var(--tint-amber,rgba(244,169,42,.12))}
.bpin.on{color:var(--amber)}
.bpin:focus-visible{outline:2px solid var(--cyan)}
.bpph .bpin{margin-right:6px}
.ac .pic .bpin{position:absolute;left:6px;top:6px;z-index:1;background:rgba(7,11,17,.72)}
.bpst.ns{color:var(--dim);border:1px dashed var(--dim)}
@media(max-width:900px){ .bph-p{display:none} .bph-x{padding-left:0} }
.bsq.ns,.bdot.ns{border-style:dashed;opacity:.45}
.ac.ns .st{border-style:dashed}
.ac.ns:not(.on) .pic img{opacity:.6}
.bxr-m{font-family:var(--font-mono);font-size:10.5px;color:var(--dim);margin-top:6px;display:flex;flex-direction:column;line-height:1.35}
.bxr-m span{white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.bxtot .bxkey{display:flex;flex-wrap:wrap;gap:16px;margin-top:12px;font-family:var(--font-mono);font-size:11px;color:var(--muted)}
.bxtot .bxkey span{display:inline-flex;align-items:center;gap:6px}
.bxtot .bxkey .bsq{width:14px;height:14px;cursor:default;border-radius:3px}
.bsq[data-bpplan]:hover,.bdot[data-bpplan]:hover{outline:2px solid var(--cyan);outline-offset:1px}
/* the Kestrel K-7 entry: first in the sidebar, amber, a device, not a page */
#nav a.nav-kestrel{margin:0 0 10px;min-height:52px;color:var(--amber);border:1px solid rgba(244,169,42,.45);border-left-width:1px;
  background:linear-gradient(90deg,rgba(244,169,42,.16),rgba(244,169,42,.03))}
#nav a.nav-kestrel:hover{background:linear-gradient(90deg,rgba(244,169,42,.26),rgba(244,169,42,.06));color:var(--amber)}
#nav a.nav-kestrel .kt{display:flex;flex-direction:column;font-style:normal;line-height:1.2;min-width:0}
#nav a.nav-kestrel .kt b{font-weight:700;letter-spacing:.02em}
#nav a.nav-kestrel .kt small{font-family:var(--font-mono);font-size:10.5px;letter-spacing:.04em;color:var(--muted);white-space:nowrap}
@media(max-width:760px){ #nav a.nav-kestrel{box-shadow:0 0 0 2px rgba(244,169,42,.45)} #nav a.nav-kestrel .kt{display:none} }
/* the Kestrel K-7 code: a drawer beside the sidebar entry, a bottom sheet on phones */
.kpop{display:none;position:fixed;z-index:61;width:min(430px,calc(100vw - 24px));padding:18px 18px 14px;
  background:var(--menu-bg,var(--panel));border:1px solid rgba(244,169,42,.45);border-radius:var(--r-lg,16px);
  box-shadow:var(--menu-shadow,0 24px 70px rgba(0,0,0,.55));animation:kin .16s ease-out}
.kpop.on{display:block}
.kpop::before{content:"";position:absolute;left:-7px;top:calc(var(--ka,28px) - 6px);width:12px;height:12px;
  background:inherit;border-left:1px solid rgba(244,169,42,.45);border-bottom:1px solid rgba(244,169,42,.45);transform:rotate(45deg)}
.kpop.sheet{left:0;right:0;bottom:0;top:auto;width:auto;max-height:88vh;overflow:auto;border-radius:18px 18px 0 0;
  border-bottom:0;animation:kup .2s ease-out;padding-bottom:max(14px,env(safe-area-inset-bottom))}
.kpop.sheet::before{display:none}
@keyframes kin{from{opacity:0;transform:translateX(-6px)}to{opacity:1;transform:none}}
@keyframes kup{from{transform:translateY(30px);opacity:0}to{transform:none;opacity:1}}
.kx{position:absolute;top:8px;right:10px;background:none;border:0;color:var(--muted);font-size:22px;line-height:1;cursor:pointer;padding:4px 8px}
.kx:hover{color:var(--txt)}
.kh{font-family:var(--font-display);font-weight:700;font-size:17px;letter-spacing:.4px}
.khead{display:flex;gap:12px;align-items:center;margin:0 26px 14px 0}
.khead .kic{display:grid;place-items:center;width:40px;height:40px;border-radius:12px;color:var(--amber);background:rgba(244,169,42,.12);flex:none}
.khead .kic svg{width:22px;height:22px}
.ksub{font-size:13.5px;color:var(--muted);margin-top:2px}
.kstep{font-size:14px;line-height:1.5;color:var(--txt);margin:0 0 14px}
.kqr{display:flex;gap:18px;align-items:center;flex-wrap:wrap}
.kcode{background:#fff;border-radius:10px;padding:8px;width:168px;height:168px;flex:none;box-sizing:border-box}
.kcode svg{width:100%;height:100%;display:block}
.ksteps{margin:0;padding-left:18px;font-size:13px;line-height:1.55;color:var(--txt);flex:1;min-width:170px}
.kurl{display:flex;gap:8px;align-items:center;flex-wrap:wrap;margin:14px 0 8px}
.kurl code{font-family:var(--font-mono);font-size:12px;color:var(--cyan);word-break:break-all;flex:1 1 100%}
.kstat{margin-top:12px;font-family:var(--font-mono);font-size:12px;color:var(--muted)}
.kerr{color:var(--red);font-size:13px;min-height:4px;margin-top:6px}
/* xparrow-lite icons are 128 px on transparent: shown whole, never blown up */
img[src*="xparrow-lite.pages.dev"]{object-fit:scale-down!important}
/* their pictures are see-through: hide the placeholder icon behind them */
*:has(> img[src*="xparrow-lite.pages.dev"]) > svg{visibility:hidden}
/* the top menu: a page's sections as tabs, icon, name and headline number. Sticks under
   the top bar on wide screens, scrolls sideways when it doesn't fit */
.snav-at{height:0}
.snav{display:block;min-width:0;max-width:100%;box-sizing:border-box;position:sticky;top:var(--tbh,0px);z-index:12;margin:0 0 4px;padding:5px;border:1px solid var(--line);border-radius:14px;
  background:var(--topbar-bg);backdrop-filter:blur(12px);-webkit-backdrop-filter:blur(12px)}
.snav-in{display:flex;gap:3px;width:100%;min-width:0;overflow-x:auto;scrollbar-width:none;scroll-snap-type:x proximity;overscroll-behavior-x:contain}
.snav-in::-webkit-scrollbar{display:none}
.snav-in.ovf{-webkit-mask-image:linear-gradient(90deg,#000 calc(100% - 48px),transparent);mask-image:linear-gradient(90deg,#000 calc(100% - 48px),transparent)}
.snav-in.ovl{-webkit-mask-image:linear-gradient(90deg,transparent,#000 48px);mask-image:linear-gradient(90deg,transparent,#000 48px)}
.snav-in.ovf.ovl{-webkit-mask-image:linear-gradient(90deg,transparent,#000 48px,#000 calc(100% - 48px),transparent);mask-image:linear-gradient(90deg,transparent,#000 48px,#000 calc(100% - 48px),transparent)}
.snav-b{all:unset;box-sizing:border-box;flex:none;scroll-snap-align:start;display:flex;align-items:center;gap:9px;min-height:44px;padding:7px 14px;
  border-radius:10px;color:var(--muted);cursor:pointer;font-size:14px;font-weight:500;white-space:nowrap;transition:background .12s,color .12s}
.snav-b i{display:grid;place-items:center;width:20px;height:20px;flex:none}
.snav-b i svg{width:19px;height:19px;display:block}
.snav-b b{font-family:var(--font-mono);font-size:11px;font-weight:500;line-height:1;padding:4px 7px;border-radius:999px;background:rgba(139,155,180,.14);color:var(--muted)}
.snav-b b.warn{color:var(--amber);background:rgba(244,169,42,.14)} .snav-b b.bad{color:var(--red);background:rgba(255,84,104,.14)} .snav-b b.ok{color:var(--green);background:rgba(74,222,128,.12)}
.snav-b:hover{color:var(--txt);background:rgba(139,155,180,.08)}
.snav-b.on{color:var(--cyan);background:var(--tint-cyan);box-shadow:inset 0 -2px 0 var(--cyan)}
.snav-b.on b:not(.warn):not(.bad):not(.ok){background:rgba(91,209,230,.18);color:var(--cyan)}
.snav-b:focus-visible{outline:2px solid var(--cyan);outline-offset:-2px}
@media (prefers-reduced-motion:reduce){ .snav-b{transition:none} }
.snav-sep{flex:none;width:1px;align-self:stretch;margin:8px 3px;background:var(--line)}
.snav-cap{font-size:13.5px;color:var(--muted);margin:10px 4px 16px}
.snav + .gsec,.snav + .spage{margin-top:16px}
.snav-cap + .gsec,.snav-cap + .spage{margin-top:0}
.gsec.tabbed{margin-top:0}
.gsec.tabbed>.ghead{display:none}
.gsec[hidden]{display:none!important}
.spage{min-width:0;display:flex;flex-direction:column;gap:20px}
.spage>*{margin-top:0!important}
.lstrip{margin:0 0 12px}
/* Blueprints collection: the five pages as chips, Rows or Cards at the end */
.bpcat{display:flex;align-items:center;gap:6px;flex-wrap:wrap}
.bpc{all:unset;box-sizing:border-box;display:flex;align-items:center;gap:8px;min-height:40px;padding:6px 12px;border:1px solid var(--line);border-radius:10px;
  color:var(--muted);cursor:pointer;font-size:13.5px;white-space:nowrap}
.bpc i{display:grid;place-items:center;width:18px;height:18px} .bpc i svg{width:17px;height:17px}
.bpc b{font-family:var(--font-mono);font-size:11px;font-weight:500;color:var(--dim)}
.bpc:hover{color:var(--txt);border-color:rgba(91,209,230,.4)}
.bpc.on{color:var(--cyan);border-color:var(--cyan);background:var(--tint-cyan)} .bpc.on b{color:var(--cyan)}
.bpc:focus-visible{outline:2px solid var(--cyan)}
.bpcat .vt{margin-left:auto;display:flex;border:1px solid var(--line);border-radius:8px;overflow:hidden}
.bpcat .vt button{all:unset;cursor:pointer;padding:9px 14px;font-family:var(--font-mono);font-size:11.5px;color:var(--muted)}
.bpcat .vt button.on{background:var(--cyan);color:#06121f}
.bpcat .vt button:focus-visible{outline:2px solid var(--cyan)}
/* Stability: the live watcher as one line on every page */
.lstrip>.card{padding:10px 14px;margin:0}
.lstrip #watchBody{display:flex;align-items:center;gap:10px 16px;flex-wrap:wrap}
.lstrip .wscan{flex:1 1 320px;min-width:0;padding:0;border:0;background:none;margin:0;box-shadow:none}
.lstrip .wscan-top{margin:0}
.lstrip .wtrack,.lstrip .wbar{display:none}
.lstrip .slights{display:flex;gap:8px;margin:0;flex-wrap:wrap}
.lstrip .slight{padding:4px 10px;min-height:0;gap:8px}
.lstrip .slight .sm{font-size:0;line-height:1}
.lstrip .slight .sm b{font-size:11px}
.stov{align-items:start}
.invpart{color:var(--amber)}
#bugMsg{font-size:13px;line-height:1.55;color:var(--muted)}
.sp-h .vt{margin-left:auto;display:flex;border:1px solid var(--line);border-radius:7px;overflow:hidden;align-self:center}
.sp-h .vt button{all:unset;cursor:pointer;padding:5px 14px;font-family:var(--font-mono);font-size:11px;color:var(--muted)}
.sp-h .vt button.on{background:var(--cyan);color:#06121f}
.sp-h .vt button:focus-visible{outline:2px solid var(--cyan)}
#bpBoard{display:flex;flex-direction:column;gap:20px}
#bpBoard>*{margin-top:0!important}
.bpov{display:grid;grid-template-columns:minmax(0,1.1fr) minmax(0,1fr);gap:20px;align-items:start}
.bpov-c{display:flex;flex-direction:column;gap:20px;min-width:0}
.bpov-c>.card{margin:0}
.bprec .tev[data-bpplan]{cursor:pointer}
.bprec .tev[data-bpplan]:hover .tw{color:var(--cyan)}
.bxr-c[data-bpv]{cursor:pointer}
.bxr-c[data-bpv]:hover{border-color:var(--cyan)}
.bph-r[data-bpplan]{cursor:pointer}
.bpdr{position:fixed;top:0;right:0;bottom:0;width:min(470px,100vw);z-index:90;box-sizing:border-box;padding:18px 20px 28px;overflow:auto;
  background:linear-gradient(180deg,var(--panel),var(--panel2));border-left:1px solid var(--line);box-shadow:-18px 0 48px rgba(0,0,0,.5);
  transform:translateX(105%);transition:transform .18s ease;visibility:hidden}
.bpdr.on{transform:none;visibility:visible}
@media (prefers-reduced-motion:reduce){ .bpdr{transition:none} }
.bpdr .dr-h{display:flex;align-items:center;gap:10px;margin-bottom:12px}
.bpdr .dr-x{all:unset;cursor:pointer;margin-left:auto;font-family:var(--font-mono);font-size:12px;color:var(--dim);border:1px solid var(--line);border-radius:6px;padding:3px 9px}
.bpdr .dr-x:hover{color:var(--txt)}
.bpdr .dr-x:focus-visible{outline:2px solid var(--cyan)}
.bpdr .dr-pic{position:relative;aspect-ratio:16/9;border-radius:8px;overflow:hidden;margin-bottom:12px;background:#0b1520;display:grid;place-items:center;color:var(--dim)}
.bpdr .dr-pic>svg{width:36px;height:36px}
.bpdr .dr-pic img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.bpdr .dr-eb{font-family:var(--font-mono);font-size:11px;letter-spacing:.14em;text-transform:uppercase;color:var(--dim)}
.bpdr .dr-id{display:flex;flex-direction:column;gap:4px;margin:2px 0 14px}
.bpdr .dr-nm{font-family:var(--font-display);font-size:22px;font-weight:600;line-height:1.2;color:var(--txt)}
.bpdr .dr-nm a{color:inherit;text-decoration:none}
.bpdr .dr-nm a:hover{color:var(--cyan)}
.bpdr .dr-sp{font-size:13px;color:var(--muted)}
.bpdr .dr-row{display:flex;align-items:center;gap:10px;flex-wrap:wrap;margin-top:10px}
.bpdr .dr-row .bpin.lbl{margin-left:auto}
.bpdr .dr-state{font-size:12.5px;font-weight:600;padding:6px 11px;border-radius:8px;border:1px solid transparent}
.bpdr .dr-state.ok{color:var(--green);background:rgba(74,222,128,.1);border-color:rgba(74,222,128,.3)}
.bpdr .dr-state.no{color:var(--amber);background:rgba(244,169,42,.1);border-color:rgba(244,169,42,.3)}
.bpdr .dr-state.ns{color:var(--muted);border:1px dashed var(--dim)}
.bpdr .dr-sum{display:flex;align-items:baseline;gap:10px;flex-wrap:wrap;padding:12px 0 2px;border-top:1px solid var(--line);font-size:13.5px;color:var(--muted)}
.bpdr .dr-sum b{color:var(--txt)}
.bpdr .dr-sum .ok{margin-left:auto;color:var(--green);font-size:12.5px}
.bpdr .dr-sum .no{margin-left:auto;color:var(--amber);font-size:12.5px}
.bpdr .dr-fac{margin-top:12px;border:1px solid var(--line);border-radius:12px;overflow:hidden}
.bpdr .dr-fh{display:flex;align-items:baseline;gap:10px;padding:9px 14px;background:rgba(91,209,230,.06);border-bottom:1px solid var(--line)}
.bpdr .dr-fh b{font-size:13px;font-weight:600;color:var(--txt);min-width:0}
.bpdr .dr-fh span{margin-left:auto;flex:none;font-family:var(--font-mono);font-size:11px;color:var(--dim)}
.bpdr .dr-m{padding:10px 14px;border-bottom:1px solid var(--line)}
.bpdr .dr-m:last-child{border-bottom:0}
.bpdr .dr-m1{display:flex;align-items:flex-start;gap:12px}
.bpdr .dr-m1>a,.bpdr .dr-m1>span:first-child{flex:1;min-width:0;font-size:14px;line-height:1.35;color:var(--txt);text-decoration:none}
.bpdr .dr-m1>a:hover{color:var(--cyan)}
.bpdr .dr-st{flex:none;font-family:var(--font-mono);font-size:10.5px;letter-spacing:.03em;padding:3px 9px;border-radius:999px;white-space:nowrap;margin-top:1px}
.bpdr .dr-st.ok{color:var(--green);background:rgba(74,222,128,.1);border:1px solid rgba(74,222,128,.35)}
.bpdr .dr-st.no{color:var(--amber);background:rgba(244,169,42,.1);border:1px solid rgba(244,169,42,.35)}
.bpdr .dr-m2{margin-top:4px;font-size:12px;color:var(--muted);display:flex;flex-wrap:wrap;gap:2px 0}
.bpdr .dr-m2 i{font-style:normal;color:var(--dim);margin:0 6px}
.bpdr .dr-m2 .g1{color:var(--cyan)}
.bpdr .dr-m2 .gp{color:var(--amber)}
.bpdr .dr-empty{font-size:13.5px;color:var(--muted);padding:14px 0;border-top:1px solid var(--line)}
.bpdr .bpret{margin-top:14px}
.bpdr .dr-gone .dr-g{display:flex;gap:12px;justify-content:space-between;padding:6px 2px;font-size:12.5px;color:var(--dim);border-bottom:1px dashed var(--line)}
.bpdr .dr-gone .dr-g em{font-style:normal;font-family:var(--font-mono);font-size:11px;flex:none}
@media(max-width:1100px){ .bpov{grid-template-columns:1fr} }
/* phones and tablets: the top bar scrolls away so the menu gets the top of the screen */
@media(max-width:760px){
  .topbar{position:relative}
  /* two rows: the page title with pins, alerts and status, then the scope picker with
     backup, refresh and theme. The handle, scope badge and patch arrows are already in
     the picker */
  .topbar{display:grid;grid-template-columns:minmax(0,1fr) auto auto auto;
    grid-template-areas:"title pin bell status" "scope data refresh theme";
    align-items:center;column-gap:2px;row-gap:8px;padding:10px 12px 8px}
  .tb-title{grid-area:title;min-width:0}
  .tb-titlerow{flex-wrap:nowrap;min-width:0}
  #secTitle{font-size:21px;white-space:nowrap;overflow:hidden;text-overflow:ellipsis;min-width:0}
  #secScope,.tb-sub,.tb-sep,#patchPrev,#patchNext{display:none!important}
  .tb-controls{display:contents}
  #pinWrap{grid-area:pin} .bellwrap{grid-area:bell} .statuswrap{grid-area:status}
  #dataBtn{grid-area:data} #refreshBtn{grid-area:refresh} #themeBtn{grid-area:theme}
  .tb-scope{grid-area:scope;order:0;width:auto;min-width:0;margin-right:6px}
  .scopewrap{flex:1;min-width:0}
  .scopepill{width:100%;height:36px;padding:0 12px;gap:7px;min-width:0}
  .scopepill .sp-acct{min-width:0;overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
  .iconbtn,.statusbtn{width:36px;height:36px}
  #pinBtn.pinlbl{padding:0 9px}
  .statusbtn .st-tx{display:none}
  /* the scope line on one line, swipe for the rest */
  .patch-meta{white-space:nowrap;overflow-x:auto;scrollbar-width:none;margin-bottom:12px}
  .patch-meta::-webkit-scrollbar{display:none}
  .patch-meta{-webkit-mask-image:linear-gradient(90deg,#000 calc(100% - 36px),transparent);mask-image:linear-gradient(90deg,#000 calc(100% - 36px),transparent)}

  .snav{border-radius:0;border-left:0;border-right:0;margin-left:-14px;margin-right:-14px;padding:4px 8px}
  .snav-b{padding:7px 11px;font-size:13px;gap:7px}
  .snav-cap{margin:8px 2px 12px;font-size:13px}
  .bpcat{flex-wrap:nowrap;overflow-x:auto;scrollbar-width:none;margin:0 -14px;padding:0 14px}
  .bpcat::-webkit-scrollbar{display:none}
  .bpc{flex:none}
  /* the page banner: figures only, no notes or icons, so it fits a phone screen */
  .phero .ph-k .kpi{padding:10px 12px}
  .phero .ph-k .kpi .s,.phero .ph-k .kpi .v .csr-ic,.phero .ph-k .kpi .v svg{display:none}
  .phero .ph-k .kpi .v{font-size:21px}
  .lstrip .slight{flex:none;width:auto}
  .lstrip .slights{gap:6px;display:flex!important;flex-direction:row;flex-wrap:wrap;grid-template-columns:none}
  .lstrip .wscan-top{flex-wrap:wrap;row-gap:2px}
  /* headline tiles two to a row */
  .hero{grid-template-columns:repeat(2,minmax(0,1fr))!important;gap:10px}
  .kpi{padding:12px 14px}
  .kpi .v{font-size:26px}
}
/* narrow phones: the picker keeps channel and handle. The scope line under it names the patch */
@media(max-width:440px){ #spPatch,.scopepill i.sp-dot:nth-of-type(2){display:none} }
.ac[data-bpplan]:hover{border-color:var(--cyan)}
.alb{display:grid;grid-template-columns:repeat(auto-fill,minmax(168px,1fr));gap:10px}
.ac{position:relative;background:var(--tile);border:1px solid var(--track-line);border-radius:8px;overflow:hidden;display:flex;flex-direction:column;min-width:0}
.ac .pic{position:relative;aspect-ratio:16/10;display:grid;place-items:center;color:rgba(91,209,230,.35);
  background:repeating-linear-gradient(135deg,#0b1520 0 6px,#0d1926 6px 12px)}
.ac .pic .csr-ic{width:28px;height:28px}
.ac .pic img{position:absolute;inset:0;width:100%;height:100%;object-fit:cover}
.ac:not(.on) .pic img{filter:grayscale(1) brightness(.55)}
.ac .st{position:absolute;right:7px;top:7px;font-family:var(--font-mono);font-size:10.5px;padding:1px 6px;border-radius:4px;
  background:rgba(7,11,17,.82);color:#8fa7bd;border:1px solid rgba(91,209,230,.2)}
.ac.on{border-color:rgba(91,209,230,.45)} .ac.on .st{color:#5bd1e6;border-color:rgba(91,209,230,.5)}
.ac.new{border-color:rgba(244,169,42,.6)} .ac.new .st{color:#f4a92a;border-color:rgba(244,169,42,.6)}
.ac .bd{padding:8px 10px 10px;display:flex;flex-direction:column;gap:5px;min-width:0}
.ac .nm{font-size:13px;font-weight:600;color:var(--txt);line-height:1.2;overflow-wrap:anywhere}
.ac:not(.on) .nm{color:var(--muted)}
.ac .cp{display:flex;flex-wrap:wrap;gap:4px}
.ac .cp i{font-style:normal;font-family:var(--font-mono);font-size:10.5px;padding:1px 5px;border-radius:3px;border:1px solid var(--line);color:var(--muted)}
.ac .cp i.gA{color:var(--amber);border-color:var(--amber)}
.agh{display:flex;align-items:baseline;gap:10px;margin:18px 0 10px}
.agh b{font-family:var(--font-display);font-size:15px;color:var(--txt)}
.agh span{font-family:var(--font-mono);font-size:12px;color:var(--dim)}
.bxalb .bpq{margin-left:auto}
:root[data-theme="light"] .ac .pic{background:repeating-linear-gradient(135deg,#e7edf4 0 6px,#eef3f8 6px 12px);color:rgba(14,147,168,.45)}
@media(max-width:900px){ .bxboard.one .bsl{overflow-x:auto} .bxboard.one .bset .bsn{flex-basis:130px} }
@media(max-width:760px){ .bgal{grid-template-columns:1fr 1fr} .bgal .bgt:nth-child(3){display:none}
  .phero{height:auto;min-height:300px} .phero.nok{min-height:200px}
  .phero .ph-tx{left:20px;right:20px;top:20px;max-width:none}
  .phero .ph-t{white-space:normal;font-size:26px}
  .phero .ph-k{position:relative;left:auto;right:auto;bottom:auto;padding:150px 12px 12px}
  .phero .ph-k .hero{grid-template-columns:1fr 1fr;gap:8px}
  .phero .ph-k .kpi{padding:10px 12px} .phero .ph-k .kpi .v{font-size:22px} }
/*__UPDATE_CSS__*/
</style>
</head>
<body>
<div class="app">
  <aside class="sidebar">
    <button class="brand" id="homeBtn" type="button" title="Back to Overview — resets channel, account and patch to their defaults">
      <svg class="brand-mark" viewBox="0 0 90 110" fill="none" aria-label="CSR logo">
        <polygon class="c1" points="45,4 86,58 68,58 45,30 22,58 4,58"/>
        <polygon class="c2" points="45,44 70,78 52,78 45,68 38,78 20,78"/>
        <line class="c3" x1="45" y1="90" x2="45" y2="104"/>
      </svg>
      <div class="brand-tx"><div class="brand-name">CSR</div>
        <div class="brand-sub">CITIZEN SERVICE RECORD</div></div>
    </button>
    <nav id="nav">
      <a href="#kestrel" id="navKestrel" class="nav-kestrel" data-label="Kestrel K-7" style="display:none" title="Kestrel K-7 Flight Slate: open it on a tablet or phone"><span>📟</span><em class="kt"><b>Kestrel K-7</b><small>Flight Slate</small></em></a>
      <a data-sec="overview" data-label="Overview" class="active"><span>📊</span> Overview</a>
      <a data-sec="flight" data-label="Flight &amp; Travel"><span>🚀</span> Flight &amp; Travel</a>
      <a data-sec="combat" data-label="Combat"><span>💀</span> Combat</a>
      <a data-sec="legacy" data-label="Legacy Combat"><span>⚔️</span> Legacy Combat</a>
      <a data-sec="missions" data-label="Missions"><span>🎯</span> Missions</a>
      <a data-sec="economy" data-label="Economy"><span>💰</span> Economy</a>
      <a data-sec="blueprints" data-label="Blueprints"><span>📐</span> Blueprints</a>
      <a data-sec="activity" data-label="Activity"><span>📆</span> Activity</a>
      <a data-sec="system" data-label="Your Machine"><span>🖥️</span> Your Machine</a>
      <a data-sec="stability" data-label="Stability &amp; Crashes"><span>🩺</span> Stability<i class="navlive" id="navLive" title="CSR is watching your logs"></i></a>
      <a data-sec="orgs" data-label="Orgs &amp; Profile"><span>🪪</span> Orgs &amp; Profile</a>
    </nav>
    <div class="side-toc" id="sideToc" aria-label="On this page" hidden></div>
    <div class="side-foot">
      <div id="updBox"></div>
      <button class="foot-link" id="aboutBtn">About &amp; legal</button>
      <div id="gen"></div>
      <div class="foot-disc">Fan-made · not affiliated with CIG / RSI</div>
    </div>
  </aside>
  <main>
    <div class="topbar">
      <div class="tb-title">
        <div class="tb-titlerow"><span id="secTitle">Overview</span><span id="secScope" class="scope-badge"></span></div>
        <span class="tb-sub">Citizen <b class="who" id="who"></b></span></div>
      <div class="tb-scope">
        <button class="stepbtn" id="patchPrev" type="button" title="Previous patch (←)" aria-label="Previous patch"></button>
        <div class="scopewrap" id="scopeWrap">
          <button class="scopepill" id="scopeBtn" type="button" aria-haspopup="dialog" aria-expanded="false" aria-controls="scopeMenu" title="Channel, account and patch">
            <span class="sp-k" id="spChan">LIVE</span><i class="sp-dot" aria-hidden="true"></i><span class="sp-acct" id="spAcct"></span><i class="sp-dot" aria-hidden="true"></i><span class="sp-k" id="spPatch">CAREER</span><i class="sp-att" id="spAtt" title="Multiple accounts detected — check your main"></i><svg class="sp-chev" viewBox="0 0 12 8" aria-hidden="true"><path d="M1 1.5l5 5 5-5"/></svg>
          </button>
          <div class="scopemenu" id="scopeMenu" role="dialog" aria-label="Channel, account and patch">
            <div class="coach" id="mainHint" role="note">
              <div class="coach-t">Multiple accounts detected</div>
              <div class="coach-b">CSR auto-selects the account with the highest activity as your
                main — currently <b id="hintWho">this one</b>. If that isn&rsquo;t your main account,
                choose another below and press <b>&#9733;</b>.</div>
              <div class="coach-a"><button class="mbtn go" id="hintSet">&#9733; Keep as main</button>
                <button class="mbtn ghost" id="hintNo">Not now</button></div>
            </div>
            <label class="selwrap" id="chanWrap" style="display:none"><span>Channel</span><select id="chanSel"></select></label>
            <div class="acctnav" id="acctWrap">
              <label class="selwrap"><span>Account</span><select id="acctSel"></select></label>
              <button class="stepbtn pin" id="mainBtn" type="button" title="Set as your main account" aria-label="Set as your main account"></button>
            </div>
            <div class="patchnav">
              <label class="selwrap patch"><span>Patch</span><select id="patchSel"></select></label>
            </div>
          </div>
        </div>
        <button class="stepbtn" id="patchNext" type="button" title="Next patch (→)" aria-label="Next patch"></button>
      </div>
      <div class="tb-controls">
        <div class="pinwrap" id="pinWrap" style="display:none">
          <button class="iconbtn" id="pinBtn" type="button" title="Pinned blueprints" aria-label="Pinned blueprints" aria-haspopup="true" aria-expanded="false">★<span class="bbadge pbadge" id="pinBadge"></span></button>
          <div class="bellmenu pinmenu" id="pinMenu">
            <div class="bm-head"><span>Pinned Blueprints</span><button class="bm-clear" id="pinGo" type="button">Open Blueprints</button></div>
            <div class="bm-list" id="pinList"></div>
          </div>
        </div>
        <button class="iconbtn" id="dataBtn" title="Settings" aria-label="Settings" style="display:none">💾</button>
        <button class="iconbtn" id="refreshBtn" title="Refresh data — re-scan your logs" aria-label="Refresh data" style="display:none">⟳</button>
        <button class="iconbtn" id="themeBtn" title="Toggle light / dark" aria-label="Toggle theme">🌙</button>
        <i class="tb-sep" aria-hidden="true"></i>
        <div class="bellwrap" id="bellWrap" style="display:none">
          <button class="iconbtn bell" id="bellBtn" type="button" title="Crash &amp; disconnect alerts" aria-label="Alerts">🔔<span class="bbadge" id="bellBadge"></span></button>
          <div class="bellmenu" id="bellMenu">
            <div class="bm-head"><span>Alerts</span><button class="bm-clear" id="bellClear">Clear all</button></div>
            <div class="bm-list" id="bellList"></div>
          </div>
        </div>
        <div class="statuswrap">
          <button class="statusbtn" id="statusBtn" type="button" aria-label="CSR status">
            <span class="dot"></span><span class="st-tx" id="statusTx">CSR</span>
          </button>
          <div class="statusmenu" id="statusMenu">
            <div class="sm-head"><span class="dot"></span><span id="smState">Checking…</span></div>
            <div class="sm-body" id="smBody"></div>
            <div class="sm-acts" id="smActs"></div>
          </div>
        </div>
      </div>
    </div>
    <div class="limited-note" id="limitedNote" style="display:none"></div>
    <div class="content" id="content"></div>
  </main>
</div>

<div class="modal-back" id="refreshModal">
  <div class="modal rfm">
    <div class="mh">Refresh Data</div>
    <div class="mb">Scan your Star Citizen logs for new sessions.</div>
    <div class="datarow">
      <div class="dcard">
        <div class="dct" data-ic="refresh">Quick refresh</div>
        <div class="dcd">Reads new and changed logs only. Takes a few seconds.</div>
        <button class="mbtn go" id="rfGo">Quick refresh</button>
      </div>
      <div class="dcard">
        <div class="dct" data-ic="reload">Full re-scan</div>
        <div class="dcd">Re-reads every log. Run it after a CSR update to apply parser fixes to older sessions.</div>
        <button class="mbtn ghost" id="rfFull">Full re-scan</button>
      </div>
    </div>
    <div class="mactions"><button class="mbtn ghost" id="rfCancel">Cancel</button></div>
  </div>
</div>
<div class="modal-back" id="offlineModal">
  <div class="modal">
    <div class="mh">CSR Is Not Running</div>
    <div class="mb">This is the last saved copy of your dashboard. Start <b>CSR</b> to refresh or import.</div>
    <div class="mactions"><button class="mbtn go" id="offClose">Close</button></div>
  </div>
</div>
<div class="modal-back" id="refreshBusy">
  <div class="modal"><div class="mspin"></div>
    <div class="mh" id="rfBusyTx">Scanning logs…</div>
    <div class="mb">The page reloads when the scan finishes.</div></div>
</div>
<div class="modal-back" id="dataModal">
  <div class="modal setw" role="dialog" aria-modal="true" aria-labelledby="setTitle">
  <div class="set-l">
    <div class="mh" id="setTitle">Settings</div>
    <div class="set-tabs" id="setTabs" role="tablist" aria-orientation="vertical" aria-labelledby="setTitle">
      <button type="button" role="tab" id="setTab-updates" data-set="updates" data-ic="refresh" aria-controls="set-updates">Updates</button>
      <button type="button" role="tab" id="setTab-transfer" data-set="transfer" data-ic="transfer" aria-controls="set-transfer">Transfer</button>
      <button type="button" role="tab" id="setTab-online" data-set="online" data-ic="satellite" aria-controls="set-online">Online Data</button>
      <button type="button" role="tab" id="setTab-telemetry" data-set="telemetry" data-ic="pulse" aria-controls="set-telemetry">Telemetry</button>
      <button type="button" role="tab" id="setTab-kestrel" data-set="kestrel" data-ic="tablet" aria-controls="set-kestrel">Kestrel</button>
    </div>
    <p class="set-n"><span id="dmCount">—</span> in the archive. Sessions stay here after Star Citizen deletes old logs.</p>
  </div>
  <div class="set-r">
  <section class="set-p" id="set-updates" role="tabpanel" aria-labelledby="setTab-updates" hidden>
    <h3>Updates</h3>
  </section>
  <section class="set-p" id="set-transfer" role="tabpanel" aria-labelledby="setTab-transfer" hidden>
    <h3>Transfer</h3>
    <div class="datarow three">
      <div class="dcard">
        <div class="dct" data-ic="export">Export backup</div>
        <div class="dcd">Your full career in one file. Use it as a backup or to move CSR to another PC.</div>
        <button class="mbtn go" id="dmExport">Download archive</button>
        <label class="dfoot tlmchk"><input type="checkbox" id="dmExportTlm"> <span id="dmExportTlmLbl">Include telemetry</span></label>
      </div>
      <div class="dcard">
        <div class="dct" data-ic="transfer">Import logs</div>
        <div class="dcd">Load a <b>Game.log</b> folder copied from another PC. CSR does not need to be installed there.</div>
        <button class="mbtn go" id="dmLogsBtn">Choose log folder…</button>
        <div class="dfoot pastefall">
          <div class="pastehint" id="dmHint">The folder picker can open behind this window. Check the taskbar, or paste the path below.</div>
          <button class="linky" id="dmPasteToggle">Paste a folder path</button>
          <div class="pasterow" id="dmPasteRow">
            <input type="text" id="dmPastePath" spellcheck="false"
                   placeholder="D:\path\to\logbackups">
            <button class="mbtn go" id="dmPasteGo">Use this folder</button>
          </div>
        </div>
      </div>
      <div class="dcard">
        <div class="dct" data-ic="import">Import backup</div>
        <div class="dcd">Load one or more <b>.json</b> or <b>.zip</b> backups exported from CSR.</div>
        <button class="mbtn ghost" id="dmImportBtn">Choose backup files…</button>
        <div class="dfoot">Merged by session, no duplicates.</div>
        <input type="file" id="dmFile" accept=".json,.zip,.csr,application/json,application/zip" multiple style="display:none">
      </div>
    </div>
    <div class="mb" id="dmMsg" role="status"></div>
  </section>
  <section class="set-p" id="set-online" role="tabpanel" aria-labelledby="setTab-online" hidden>
    <h3>Online Data</h3>
    <div class="onlinebar">
      <div>
        <div class="ol-s">Ship and weapon art, manufacturer logos, your RSI profile and orgs, plus the ship,
          item, mission and blueprint catalogues. Update after a patch or when art is missing.
          Takes about 2 minutes.</div>
        <div id="olWhen"></div>
      </div>
      <button class="mbtn ghost" id="olBtn">Update now</button>
    </div>
    <div class="onlinebar" id="mdlBar">
      <div>
        <div class="ol-s"><b>3D Models and Pictures.</b> Downloaded from GitHub the first time they're needed, then kept on this PC.</div>
        <label class="tlmchk"><input type="checkbox" id="mdlOn"> <span>Download when needed</span></label>
        <div id="mdlWhen"></div>
      </div>
      <button class="mbtn ghost" id="mdlBtn">Download All</button>
    </div>
  </section>
  <section class="set-p" id="set-telemetry" role="tabpanel" aria-labelledby="setTab-telemetry" hidden>
    <h3>Telemetry</h3>
    <div class="tlmcard" id="tlmCard">
      <div id="tlmChannels"></div>
      <div class="tlmrow"><span class="tlml">Recorder</span><span id="tlmRec">—</span></div>
      <div class="tlmrow"><label for="tlmRecord">Record telemetry</label>
        <input type="checkbox" id="tlmRecord"></div>
      <div class="tlmrow"><label for="tlmDetail">Detail</label>
        <select id="tlmDetail">
          <option value="full">Full · 1.7 MB per hour</option>
          <option value="normal">Normal · 0.4 MB per hour</option>
          <option value="light">Light · 0.1 MB per hour</option>
        </select></div>
      <div class="tlmrow"><label for="tlmKeep">Keep recordings</label>
        <select id="tlmKeep">
          <option value="">Forever</option>
          <option value="365">1 year</option>
          <option value="90">3 months</option>
          <option value="30">1 month</option>
        </select></div>
      <div class="tlmrow"><label for="tlmMax">Space limit</label>
        <select id="tlmMax">
          <option value="">No limit</option>
          <option value="5000">5 GB</option>
          <option value="2000">2 GB</option>
          <option value="1000">1 GB</option>
          <option value="500">500 MB</option>
          <option value="250">250 MB</option>
        </select></div>
      <div class="tlmrow tlmhint">Oldest recordings go first. Career stats from them stay.</div>
      <div class="tlmrow"><span class="tlml">Groups</span><div class="tlmgroups" id="tlmGroups"></div></div>
      <div class="tlmrow"><span id="tlmDisk">—</span>
        <button class="mbtn ghost tlmbtn danger" id="tlmDeleteAll">Delete all recordings</button></div>
      <div class="tlmrow" id="tlmUnmatched" style="display:none"></div>
      <div class="tlmerr" id="tlmErr"></div>
      <div class="dmnote">Detail and group changes apply to the next recording.</div>
    </div>
  </section>
  <section class="set-p" id="set-kestrel" role="tabpanel" aria-labelledby="setTab-kestrel" hidden>
    <h3>Kestrel</h3>
    <div class="tlmcard" id="kesCard">
      <div class="tlmrow"><label for="tlmPhone">Tablet &amp; phone access</label>
        <input type="checkbox" id="tlmPhone"></div>
      <div class="tlmrow" id="tlmPhoneBox" style="display:none">
        <div class="tlmqr"><div id="tlmQr"></div>
          <div><div class="tlmurl" id="tlmUrl"></div>
            <button class="mbtn ghost tlmbtn" id="tlmNewLink" style="margin-top:8px">New link</button>
            <div class="dmnote">Windows asks to allow CSR on the network once. Allow private networks.</div></div></div>
      </div>
      <div class="tlmrow"><label for="tlmReadName">Read server name, player count, position and video memory off the screen (trial)</label>
        <input type="checkbox" id="tlmReadName"></div>
      <div class="tlmrow tlmhint">The name comes from the join popup. For the rest, type <code>r_displayinfo 4</code> in the game's console for a few seconds, then <code>r_displayinfo 0</code>. Pictures are never saved or sent.</div>
      <div class="tlmrow"><label for="tlmPowerKeys">Power pips from Kestrel</label>
        <input type="checkbox" id="tlmPowerKeys"></div>
      <div class="tlmrow tlmhint">Kestrel's pip keys press your own power keys on this PC, F5 to F8 unless you changed them. Only while the game is in front.</div>
      <div class="tlmerr" id="kesErr"></div>
    </div>
  </section>
  </div>
  <button class="mx" id="dmX" type="button" title="Close" aria-label="Close">×</button>
  </div>
</div>

<div class="kpop" id="kModal" role="dialog" aria-labelledby="kTitle">
  <button class="kx" id="kClose" title="Close" aria-label="Close">×</button>
  <div class="khead"><span class="kic" id="kIc"></span>
    <div><div class="kh" id="kTitle">Kestrel K-7 Flight Slate</div>
      <div class="ksub">Scan with a tablet or phone on the same Wi-Fi.</div></div></div>
  <div id="kBody"><div class="dmnote">Loading…</div></div>
  <div class="kerr" id="kErr"></div>
  <div class="kacts">
    <button class="mbtn ghost kbtn" id="kSettings" type="button"><i data-ic="tools"></i>Kestrel Settings</button>
    <a class="mbtn ghost kbtn" id="kPc" href="/live" target="_blank" rel="noopener"><i data-ic="display"></i>Open on this PC</a></div>
</div>

<div class="modal-back" id="aboutModal">
  <div class="modal about">
    <div class="about-head">
      <svg class="brand-mark" style="width:34px;height:41px" viewBox="0 0 90 110" fill="none">
        <polygon class="c1" points="45,4 86,58 68,58 45,30 22,58 4,58"/>
        <polygon class="c2" points="45,44 70,78 52,78 45,68 38,78 20,78"/>
        <line class="c3" x1="45" y1="90" x2="45" y2="104"/></svg>
      <div><div class="about-name">CSR — Citizen Service Record</div>
        <div class="about-ver">Version __CSR_VERSION__ · a Star Citizen career dashboard</div></div>
    </div>
    <div class="about-body">
      <p><span class="ab-k">Made by</span> <b>archelium</b> · <a class="lk" href="https://archelium.com" target="_blank" rel="noopener">archelium.com</a><br>
         <span class="ab-k">Contact</span> <a class="lk" href="mailto:__CSR_CONTACT__">__CSR_CONTACT__</a></p>

      <div class="ab-sec">Disclaimer</div>
      <p>CSR is an <b>unofficial, fan-made tool</b>. It is <b>not affiliated with, endorsed, sponsored, or approved by
         Cloud Imperium Games (CIG) or Roberts Space Industries (RSI)</b>. “Star Citizen”, “Squadron 42”, and related
         names, logos and imagery are trademarks of Cloud Imperium Rights LLC. All ship names, artwork and game data
         belong to their respective owners and are shown here for informational, non-commercial use.</p>

      <div class="ab-sec">Privacy</div>
      <p>CSR runs <b>entirely on your computer</b>. It reads only your local Star Citizen log files and your public RSI
         profile. There is <b>no analytics, no tracking, and none of your data is sent anywhere</b>. Ship/weapon artwork
         and your public profile are fetched from official sources only while the dashboard is being built.</p>

      <div class="ab-sec">Data sources</div>
      <p>Ships &amp; art — RSI Ship Matrix. Item names &amp; pictures — Star Citizen Wiki. Icons for items the wiki has
         no picture of — <a class="lk" href="https://xparrow-lite.pages.dev" target="_blank" rel="noopener">xparrow-lite</a>.
         Profile &amp; orgs — your public RSI pages. Fonts — Chakra Petch &amp; Share Tech Mono (Google Fonts, OFL).</p>

      <div class="ab-sec">Found a bug or have feedback?</div>
      <p>Reports genuinely help — the button below opens your email app with a short template (and the version
         pre-filled). Nothing is sent automatically.</p>

      <p class="ab-warranty">Provided “as is”, without warranty of any kind. Some figures are inferred from log text and
         may be approximate — see the notes on each section.</p>
    </div>
    <div class="mactions"><button class="mbtn ghost" id="bugBtn">📮 Report a bug</button>
      <button class="mbtn go" id="aboutClose">Close</button></div>
  </div>
</div>

<script>
const DATA = /*__DATA__*/;
// Pins and your main account, saved in CSR's data folder by the app. They survive a new
// browser, a port change and a restored backup. The standalone file has no app to save
// through and keeps them in this browser.
const PREFS = null/*__PREFS__*/;
function prefGet(k, lsKey){
  if(PREFS) return PREFS[k]||(PREFS[k]={});
  try{ return JSON.parse(localStorage.getItem(lsKey)||'{}')||{}; }catch(e){ return {}; }
}
function prefSet(k, lsKey, val){
  if(PREFS){ PREFS[k]=val;
    fetch('/api/prefs',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({[k]:val})}).catch(()=>{});
    return; }
  try{ localStorage.setItem(lsKey, JSON.stringify(val)); }catch(e){}
}
// once: what an older CSR kept in this browser moves into the data folder
(function(){
  if(!PREFS) return;
  try{
    if(localStorage.getItem('csr_prefs_moved')==='1') return;
    const pins=JSON.parse(localStorage.getItem('csr_bp_pins')||'{}')||{}, main=JSON.parse(localStorage.getItem('csr_main_acct')||'{}')||{};
    let changed=false;
    const P=PREFS.pins||(PREFS.pins={}), M=PREFS.main||(PREFS.main={});
    Object.entries(pins).forEach(([a,ks])=>{ if(!Array.isArray(ks)) return; const have=P[a]||[];
      const add=ks.filter(k=>typeof k==='string'&&!have.includes(k)); if(add.length){ P[a]=have.concat(add); changed=true; } });
    Object.entries(main).forEach(([ch,a])=>{ if(a&&!M[ch]){ M[ch]=a; changed=true; } });
    if(changed) fetch('/api/prefs',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({pins:P, main:M})}).catch(()=>{});
    localStorage.setItem('csr_prefs_moved','1');
  }catch(e){}
})();
// every picture is stored once in DATA.ART; views carry a tag in its place
(function unpackArt(){
  const S=DATA.ART||[], T='\u0001art:', n=T.length;
  const fix=o=>{ for(const k in o){ const x=o[k];
    if(typeof x==='string'){ if(x.charCodeAt(0)===1 && x.startsWith(T)) o[k]=S[+x.slice(n)]; }
    else if(x && typeof x==='object') fix(x); } };
  fix(DATA); delete DATA.ART;
})();
// every web link opens in a new tab, including any built without a target
document.addEventListener('click', e=>{ const a=e.target.closest && e.target.closest('a[href^="http"]');
  if(a && a.target!=='_blank'){ a.target='_blank'; a.rel='noopener'; } }, true);
const LART=DATA.list_art||{};
const ART_IC={ship:'ship', gun:'gun', item:'cargo', place:'planet', bp:'blueprints'};
function lart(kind, name){ const k=LART[kind]; return (k && k[name]) || null; }
// Pictures load from their source when on screen. Each size is a list of urls, best
// first: the wiki answers 404 for a width past the original's, RSI lacks a hub render for
// some hulls, so a failed url steps to the next and the last failure leaves the icon.
const WIKI_MEDIA='https://media.starcitizen.tools/';
function artUrls(d, size){
  if(!d) return [];
  if(d[0]==='r'){ const sm=d[1], lg=d[2];
    return [[sm, lg], [lg, sm], [lg.replace('store_large','store_hub_large'), lg]][size]; }
  if(d[0]==='x'){ const x=DATA.xp; if(!x) return [];       // xparrow-lite fan icon, 128 px
    if(d[2]==='t') return [x.base+'thumbs/sc/'+d[1]+'.webp'];   // armour and clothing, 256 px
    return [x.base+(d[2]==='s'?'icons/ship/128/':'icons/128/')+d[1]+'.webp?v='+encodeURIComponent((x.v||{})[d[2]]||'')]; }
  if(d[0]==='w'){ const p=d[1], n=p.split('/').pop(), orig=WIKI_MEDIA+p;
    const t=w=>`${WIKI_MEDIA}thumb/${p}/${w}px-${n}${/\.webp$/i.test(n)?'':'.webp'}`;
    // the wiki resizes to fixed widths only (240, 320, 480, 640, 800, 960, 1200, 1280):
    // 200 or 400 px answers 404 unless someone asked for that file at that width before
    return [[t(240), t(320), orig], [t(640), t(480), orig], [t(1280), t(960), t(800), orig]][size]; }
  return [d[1]];
}
function artNext(img){
  const rest=(img.dataset.alt||'').split('|').filter(Boolean);
  if(rest.length){ img.dataset.alt=rest.slice(1).join('|'); img.src=rest[0]; } else img.remove();
}
function artImg(urls, eager){
  return urls.length ? `<img src="${esc(urls[0])}" data-alt="${esc(urls.slice(1).join('|'))}" alt=""`+
    ` ${eager?'fetchpriority="high"':'loading="lazy"'} decoding="async" onerror="artNext(this)">` : '';
}
// a picture box in one of three sizes (0 row, 1 tile, 2 hero). The list's icon on a
// hatched panel sits under the picture: it shows while loading, offline, and for
// anything with no picture at all.
function artBox(kind, name, size, cls){
  const u=artUrls(lart(kind, name), size);
  return `<span class="${cls} ph"${u.length?` role="img" aria-label="${esc(name)}"`:' aria-hidden="true"'}>`+
    `${ICON[ART_IC[kind]]||ICON.cargo}${artImg(u)}</span>`;
}
// the page opens on its #1: picture, name, a value line, and the first KPI row moved in
function mountHero(kind, name, eyebrow, sub, href, kpis=true){
  const c=$('#content'); if(!c || !name) return;
  const u=artUrls(lart(kind, name), 2);
  const img=`<div class="phi ph"${u.length?` role="img" aria-label="${esc(name)}"`:' aria-hidden="true"'}>`+
    `${ICON[ART_IC[kind]]||ICON.cargo}${artImg(u, true)}</div>`;
  const t = href ? link(href, esc(name)) : esc(name);
  const h=document.createElement('div'); h.className='phero'+(kpis?'':' nok');
  h.innerHTML=img+`<div class="ph-tx"><div class="ph-eb">${esc(eyebrow)}</div><div class="ph-t" title="${esc(name)}">${t}</div>`+
    `<div class="ph-s">${sub||''}</div></div><div class="ph-k"></div>`;
  const row=kpis && c.querySelector('.hero'); if(row) h.querySelector('.ph-k').append(row); else h.classList.add('nok');
  const meta=c.querySelector('.patch-meta');
  if(meta) meta.after(h); else c.prepend(h);
}
const $ = s => document.querySelector(s);
const fmt = n => n.toLocaleString();
const auec = n => n>=1e9?(n/1e9).toFixed(2)+'B':n>=1e6?(n/1e6).toFixed(1)+'M':n>=1e3?(n/1e3).toFixed(0)+'k':fmt(n);
const MON = ['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
const DOW = ['Mon','Tue','Wed','Thu','Fri','Sat','Sun'];
let current = 'all';
// channel (LIVE / PTU / TP) → account → patch. Career stats are per-channel.
let currentChannel = DATA.default_channel;
const C = () => DATA.ch[currentChannel] || {primary:'Citizen',accounts:[],acct:{}};

// ---- main account -------------------------------------------------------- //
// CSR guesses your main by session count, which is wrong for anyone whose alt has
// more hours (a fresh reinstall, an org alt, a shared PC). You can pin the real one;
// the choice is stored per channel in CSR's data folder and wins over the guess.
const MAIN_KEY='csr_main_acct';
function mainMap(){ return prefGet('main', MAIN_KEY); }
function savedMain(ch){
  const h=mainMap()[ch];
  return (h && C().acct && C().acct[h]) ? h : null;   // ignore a handle that's gone
}
function setMain(ch,handle){
  const m={...mainMap()};
  if(handle) m[ch]=handle; else delete m[ch];
  prefSet('main', MAIN_KEY, m);
}
// One-time prompt so multi-account users learn the ★ exists instead of silently
// getting whichever handle happened to have the most sessions.
const HINT_KEY='csr_main_hint';
function hintSeen(){ try{ return localStorage.getItem(HINT_KEY)==='1'; }catch(e){ return true; } }
function markHintSeen(){ try{ localStorage.setItem(HINT_KEY,'1'); }catch(e){} }
function defaultAccount(){ return savedMain(currentChannel) || C().primary; }
let currentAccount = defaultAccount();
const A = () => C().acct[currentAccount] || {career:{},patches:{},order:[],showcase:{},patch_playtime:[]};
current = defaultScope();

function esc(s){return (s||'').replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));}

// ---- original SC-styled HUD icon set (inline SVG, inherits currentColor) ----
const _SVG = inner => '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" '+
  'stroke-linecap="round" stroke-linejoin="round" class="csr-ic" aria-hidden="true">'+inner+'</svg>';
const ICON = {
  overview:_SVG('<rect x="3.5" y="3.5" width="7" height="7" rx="1.3"/><rect x="13.5" y="3.5" width="7" height="7" rx="1.3"/><rect x="3.5" y="13.5" width="7" height="7" rx="1.3"/><rect x="13.5" y="13.5" width="7" height="7" rx="1.3"/>'),
  flight:_SVG('<path d="M4 14.5l8-7.5 8 7.5"/><path d="M7 20l5-4.5 5 4.5"/>'),
  combat:_SVG('<circle cx="12" cy="12" r="7.5"/><path d="M12 1.8v3.4M12 18.8v3.4M1.8 12h3.4M18.8 12h3.4"/><circle cx="12" cy="12" r="1.7" fill="currentColor" stroke="none"/>'),
  legacy:_SVG('<path d="M6 6l12 12M18 6L6 18"/><path d="M5 9.2l3-3M19 9.2l-3-3"/>'),
  missions:_SVG('<rect x="5" y="4" width="14" height="17" rx="2"/><path d="M9 4V3a1 1 0 011-1h4a1 1 0 011 1v1"/><path d="M8.6 12.4l2.4 2.4 4.4-5.2"/>'),
  travel:_SVG('<path d="M12 2.6l8 9.4-8 9.4-8-9.4z"/><circle cx="12" cy="12" r="2.4"/>'),
  economy:_SVG('<circle cx="12" cy="12" r="8"/><path d="M12 7v10M14.2 9.3c-.7-.7-1.7-1-2.7-1-1.5 0-2.7.9-2.7 2s1.2 2 2.7 2 2.7.9 2.7 2-1.2 2-2.7 2c-1 0-2-.3-2.7-1"/>'),
  activity:_SVG('<path d="M2.5 12h4l2.6-6.5 4 13 2.4-6.5H21"/>'),
  orgs:_SVG('<path d="M12 2.6l7.5 3v6.4c0 4.2-3.2 7.4-7.5 9.4-4.3-2-7.5-5.2-7.5-9.4V5.6z"/><path d="M9 12.4l2.4 2.4 4-4.6"/>'),
  system:_SVG('<rect x="6.6" y="6.6" width="10.8" height="10.8" rx="1.8"/><rect x="10.1" y="10.1" width="3.8" height="3.8" rx=".8"/><path d="M9.6 3.3v3.3M14.4 3.3v3.3M9.6 17.4v3.3M14.4 17.4v3.3M3.3 9.6h3.3M3.3 14.4h3.3M17.4 9.6h3.3M17.4 14.4h3.3"/>'),
  memory:_SVG('<rect x="2.6" y="7.8" width="18.8" height="8.6" rx="1.4"/><path d="M6.2 16.4v2.4M10.1 16.4v2.4M13.9 16.4v2.4M17.8 16.4v2.4"/><path d="M6.4 11h3.2M12.2 11h5.4"/>'),
  display:_SVG('<rect x="2.7" y="4.3" width="18.6" height="12.4" rx="1.8"/><path d="M8.4 20.5h7.2M12 16.7v3.8"/><path d="M6.2 8.1h5.2"/>'),
  pulse:_SVG('<path d="M2.6 12.4h4.2l2-4.6 3.2 9.2 2.2-6 1.6 3.2h5.6"/>'),
  ship:_SVG('<path d="M12 2.4c2.9 2.7 4.1 6.6 4.1 10.8L12 16.4 7.9 13.2c0-4.2 1.2-8.1 4.1-10.8z"/><path d="M7.9 12.6L4 17.6l4-1.4M16.1 12.6L20 17.6l-4-1.4"/><circle cx="12" cy="9.4" r="1.7"/>'),
  gun:_SVG('<path d="M3 8.6h14.2V11H14l-1.2 3.4h-2.2V11H8.4v4.2H6.1V11H3z"/><path d="M17.2 8.6H21v1.2h-3.8"/>'),
  fleet:_SVG('<path d="M9 2.6c2.2 2 3.1 5 3.1 8.2L9 13.2 5.9 10.8C5.9 7.6 6.8 4.6 9 2.6z"/><path d="M16.5 8.2c1.6 1.5 2.3 3.7 2.3 6l-2.3 1.8-2.3-1.8c0-2.3.7-4.5 2.3-6z" opacity=".55"/>'),
  target:_SVG('<circle cx="12" cy="12" r="8.2"/><circle cx="12" cy="12" r="4.3"/><circle cx="12" cy="12" r="1" fill="currentColor" stroke="none"/>'),
  deaths:_SVG('<path d="M6 11.4C6 7.8 8.7 5 12 5s6 2.8 6 6.4c0 1.9-.9 3.2-1.8 4V18a1 1 0 01-1 1H8.8a1 1 0 01-1-1v-2.6C6.9 14.6 6 13.3 6 11.4z"/><circle cx="9.6" cy="11.6" r="1.25" fill="currentColor" stroke="none"/><circle cx="14.4" cy="11.6" r="1.25" fill="currentColor" stroke="none"/><path d="M10.4 19v-2M13.6 19v-2"/>'),
  kills:_SVG('<path d="M12 3l1.7 4.2 4.5-1.3-1.3 4.5L21 12l-4.1 1.6 1.3 4.5-4.5-1.3L12 21l-1.7-4.2-4.5 1.3 1.3-4.5L3 12l4.1-1.6L5.8 5.9l4.5 1.3z"/><circle cx="12" cy="12" r="2"/>'),
  damage:_SVG('<path d="M12 2.8c3 3 5 5.6 5 9.1a5 5 0 01-10 0c0-1.7.7-3.1 1.8-4.3.3 1.2 1 2 2 2.3-.5-2.7.4-5.3 1.2-7.1z"/>'),
  time:_SVG('<circle cx="12" cy="13.6" r="7"/><path d="M12 13.6V9.6"/><path d="M9.4 2.9h5.2"/><path d="M12 2.9v2.6"/><path d="M18.6 7.2L20 5.8"/>'),
  calendar:_SVG('<rect x="4" y="5.4" width="16" height="14.6" rx="2"/><path d="M4 9.6h16"/><path d="M8 3.4v3M16 3.4v3"/><path d="M8 13h2.2M13.8 13H16M8 16.4h2.2M13.8 16.4H16"/>'),
  space:_SVG('<circle cx="12" cy="12" r="2.6"/><ellipse cx="12" cy="12" rx="9" ry="3.5" transform="rotate(28 12 12)"/><circle cx="19.7" cy="8.7" r="1" fill="currentColor" stroke="none"/>'),
  planet:_SVG('<circle cx="11" cy="11" r="5.6"/><ellipse cx="11" cy="11" rx="9.6" ry="3.3" transform="rotate(-24 11 11)"/>'),
  satellite:_SVG('<path d="M10.6 5.1l3.3 3.3-2.6 2.6-3.3-3.3z"/><path d="M14 9l4.4 4.4a5.3 5.3 0 01-5.3 0"/><path d="M4 20a8.2 8.2 0 018.2-8.2"/><circle cx="4.4" cy="19.6" r="1.2" fill="currentColor" stroke="none"/><path d="M15 4.5l4.5 4.5"/>'),
  tools:_SVG('<path d="M14.6 6.4a3.4 3.4 0 00-4.4 4.3L4 16.9 6.1 19l6.2-6.2a3.4 3.4 0 004.3-4.4l-2.1 2.1-1.9-.5-.5-1.9z"/><path d="M14.5 14.5L19 19"/>'),
  scales:_SVG('<path d="M12 4v16"/><path d="M7 7h10"/><path d="M7 7l-3 5.5a2.6 2.6 0 005.2 0z"/><path d="M17 7l-3 5.5a2.6 2.6 0 005.2 0z" opacity=".85"/><path d="M8.5 20h7"/>'),
  credits:_SVG('<ellipse cx="12" cy="7" rx="6.4" ry="2.5"/><path d="M5.6 7v5c0 1.4 2.8 2.5 6.4 2.5s6.4-1.1 6.4-2.5V7"/><path d="M5.6 12v4.6c0 1.4 2.8 2.5 6.4 2.5s6.4-1.1 6.4-2.5V12"/>'),
  spend:_SVG('<ellipse cx="10" cy="7" rx="6" ry="2.4"/><path d="M4 7v5c0 1.3 2.7 2.4 6 2.4 1 0 2-.1 2.8-.3"/><path d="M4 12v4.4c0 1.3 2.7 2.4 6 2.4"/><path d="M17 12v7M17 19l2.4-2.4M17 19l-2.4-2.4"/>'),
  shop:_SVG('<path d="M3.5 4.5h2l1.9 10.4h9.2l1.7-7.7H7"/><circle cx="9" cy="19" r="1.4"/><circle cx="16.2" cy="19" r="1.4"/>'),
  cargo:_SVG('<path d="M12 2.8l8.2 4.3v9.8L12 21.2l-8.2-4.3V7.1z"/><path d="M3.8 7.1L12 11.4l8.2-4.3M12 11.4v9.8"/>'),
  profile:_SVG('<rect x="3" y="5.4" width="18" height="13.2" rx="2"/><circle cx="8.6" cy="11" r="2.2"/><path d="M5.4 16c.4-1.7 1.7-2.5 3.2-2.5s2.8.8 3.2 2.5"/><path d="M14 10.2h4M14 13.4h4"/>'),
  hall:_SVG('<path d="M3.5 20.5h17"/><path d="M5 20.5V9.5l7-4 7 4v11"/><path d="M8.5 20.5v-6h7v6"/><path d="M5 9.5h14"/>'),
  members:_SVG('<circle cx="8.4" cy="9" r="2.6"/><circle cx="15.6" cy="9" r="2.6"/><path d="M4 18.6c.5-2.7 2.2-4.1 4.4-4.1 1.3 0 2.4.5 3.1 1.4"/><path d="M12.5 15.9c.7-.9 1.8-1.4 3.1-1.4 2.2 0 3.9 1.4 4.4 4.1"/>'),
  npc:_SVG('<rect x="5" y="8" width="14" height="11" rx="2.6"/><path d="M12 4.6v3.4"/><circle cx="12" cy="4" r="1.2" fill="currentColor" stroke="none"/><circle cx="9.6" cy="13" r="1.15" fill="currentColor" stroke="none"/><circle cx="14.4" cy="13" r="1.15" fill="currentColor" stroke="none"/><path d="M9.8 16h4.4"/><path d="M5 11.6H3.4M20.6 11.6H19"/>'),
  warning:_SVG('<path d="M12 4l8.5 15.2H3.5z"/><path d="M12 9.8v4.2"/><circle cx="12" cy="16.7" r="1" fill="currentColor" stroke="none"/>'),
  yes:_SVG('<circle cx="12" cy="12" r="8.4"/><path d="M8.3 12.2l2.6 2.6 4.8-5.6"/>'),
  medical:_SVG('<rect x="4" y="6" width="16" height="13" rx="2"/><path d="M12 9.5v6M9 12.5h6"/><path d="M9 6V4.5h6V6"/>'),
  no:_SVG('<circle cx="12" cy="12" r="8.4"/><path d="M9 9l6 6M15 9l-6 6"/>'),
  day:_SVG('<circle cx="12" cy="12" r="3.9"/><path d="M12 2.6v2.5M12 18.9v2.5M2.6 12h2.5M18.9 12h2.5M5.1 5.1l1.8 1.8M17.1 17.1l1.8 1.8M18.9 5.1l-1.8 1.8M6.9 17.1l-1.8 1.8"/>'),
  night:_SVG('<path d="M20 14.4A8 8 0 019.6 4 8 8 0 1020 14.4z"/>'),
  backup:_SVG('<path d="M5 4.5h11L19.5 8v11.4a1 1 0 01-1 1H5.5a1 1 0 01-1-1v-14a1 1 0 011-1z"/><path d="M8 4.5v4h6v-4"/><rect x="8" y="12.4" width="8" height="6"/>'),
  export:_SVG('<path d="M12 3.4v9.6"/><path d="M8 9l4 4 4-4"/><path d="M5 16.5v2.5a1 1 0 001 1h12a1 1 0 001-1v-2.5"/>'),
  import:_SVG('<path d="M12 13.4V3.8"/><path d="M8 7.8l4-4 4 4"/><path d="M5 16.5v2.5a1 1 0 001 1h12a1 1 0 001-1v-2.5"/>'),
  bug:_SVG('<path d="M12 8.5v10"/><ellipse cx="12" cy="13.2" rx="4.1" ry="5.1"/><path d="M9.6 7a2.4 2.4 0 014.8 0"/><path d="M8 10.4L5.2 8.6M16 10.4l2.8-1.8M7.9 13.4H4.4M16.1 13.4h3.5M8 16.6l-2.8 1.8M16 16.6l2.8 1.8"/>'),
  quit:_SVG('<path d="M14 3.6H6a1 1 0 00-1 1v14.8a1 1 0 001 1h8"/><path d="M10.5 12h9.5M17 9l3 3-3 3"/>'),
  reload:_SVG('<rect x="8" y="3.2" width="8" height="6.6" rx="1"/><rect x="8.8" y="9.8" width="6.4" height="10.4" rx="1"/><path d="M10.2 6h3.6"/>'),
  refresh:_SVG('<path d="M20 6.5v5h-5"/><path d="M4 17.5v-5h5"/><path d="M18.4 11a6.6 6.6 0 00-11.4-2.7L4 11M20 13l-3 2.7A6.6 6.6 0 015.6 13"/>'),
  transfer:_SVG('<path d="M4 8.5h13"/><path d="M13.5 5l3.5 3.5-3.5 3.5"/><path d="M20 15.5H7"/><path d="M10.5 12L7 15.5 10.5 19"/>'),
  prev:_SVG('<path d="M14.5 5.5L8 12l6.5 6.5"/>'),
  next:_SVG('<path d="M9.5 5.5L16 12l-6.5 6.5"/>'),
  stability:_SVG('<rect x="2.8" y="4.4" width="18.4" height="12.8" rx="2.2"/><path d="M6 11.4h2.4l1.5-3.2 2.4 6.4 1.6-3.2H18"/><path d="M8.8 20.4h6.4"/><path d="M12 17.2v3.2"/>'),
  bell:_SVG('<path d="M18 16.4H6l1.5-2.3V10a4.5 4.5 0 019 0v4.1z"/><path d="M10.2 19a1.9 1.9 0 003.6 0"/><path d="M12 5.5V3.6"/>'),
  star:_SVG('<path d="M12 3.4l2.6 5.7 6.2.7-4.6 4.2 1.3 6.1L12 17l-5.5 3.1 1.3-6.1L3.2 9.8l6.2-.7z"/>'),
  starOn:_SVG('<path d="M12 3.4l2.6 5.7 6.2.7-4.6 4.2 1.3 6.1L12 17l-5.5 3.1 1.3-6.1L3.2 9.8l6.2-.7z" fill="currentColor"/>'),
  blueprints:_SVG('<rect x="3.5" y="3.5" width="17" height="17" rx="1.8"/><path d="M3.5 9h17"/><path d="M9 9v11.5"/><path d="M12.5 13h5M12.5 16.5h3.5"/>'),
  tablet:_SVG('<rect x="2.8" y="5" width="18.4" height="14" rx="2.2"/><path d="M6 8.5h9M6 11.5h12M6 14.5h7"/><circle cx="18.6" cy="15.6" r=".9" fill="currentColor" stroke="none"/>'),
  search:_SVG('<circle cx="10.5" cy="10.5" r="6.2"/><path d="M15.2 15.2l5.3 5.3"/>'),
  helmet:_SVG('<path d="M4 15.5a8 8 0 0116 0V19H4z"/><path d="M7.5 13.2h9l-1 3.3h-7z"/>'),
  mag:_SVG('<rect x="8" y="2.8" width="8" height="18.4" rx="1.6"/><path d="M8 8.4h8M8 13.6h8"/>')
};
function icon(name){ return ICON[name]||''; }

// ---- external link helpers ----
const RSI='https://robertsspaceindustries.com';
const wikiURL = name => 'https://starcitizen.tools/'+encodeURIComponent((((DATA&&DATA.WIKI)||{})[name]||name||'').replace(/ /g,'_'));
const citizenURL = h => `${RSI}/citizens/${encodeURIComponent(h||'')}`;
const orgURL = sid => `${RSI}/orgs/${encodeURIComponent(sid||'')}`;
function link(url, txt, cls){ return url ? `<a href="${url}" target="_blank" rel="noopener" class="${cls||''}">${txt}</a>` : txt; }

// ---- reusable builders ----
function kpiRow(cards){
  return `<div class="hero">`+cards.map(([i,v,l,s,cls])=>
    `<div class="kpi ${cls||''}"><div class="v">${i} ${v}</div><div class="l">${l}</div><div class="s">${s||''}</div></div>`).join('')+`</div>`;
}
// Quantum jumps are only in the log from patch 4.4 onward — older builds have no
// player-attributable jump event, so those scopes read N/A rather than a false 0.
function qtTile(v){
  return v.qt_known===false
    ? [icon('space'), 'N/A', 'Quantum jumps', 'not logged before patch 4.4', 'na']
    : [icon('space'), fmt(v.qt), 'Quantum jumps', v.qt_targets ? `arrivals · ${fmt(v.qt_targets)} targets set` : 'arrivals'];
}
// Your ASOP vehicle count only appears in the log from 4.8 ("Retrieved N entitlements
// out of M vehicules"). Older builds report an "entitlements" figure that counts pledge
// items, not ships — it reads 42, 68, then 209, 227 while the real fleet is ~60 — so it
// is deliberately NOT used rather than showing a number that is wrong.
// Crew-channel lines are in the log from build 10967244 (Dec 2025).
function aboardTile(v){
  if(!v.aboard_hours) return [icon('time'), 'N/A', 'Time aboard ships', 'crew channel, from Dec 2025', 'na'];
  return [icon('time'), v.aboard_hours+'h', 'Time aboard ships',
          v.crew_hours ? `${v.crew_hours}h in other players’ ships` : 'crew channel, from Dec 2025'];
}
function fleetTile(n){
  return n ? [icon('fleet'), n, 'Fleet size', 'ships at ASOP (all-time)']
           : [icon('fleet'), 'N/A', 'Fleet size', 'not logged before patch 4.8', 'na'];
}
function cardHTML(title, unit, innerId, extra){
  return `<div class="card" ${extra||''}><h3>${title}${unit?` <span class="u">— ${unit}</span>`:''}</h3><div id="${innerId}"></div></div>`;
}
function barsCard(title, unit, innerId){
  return `<div class="card"><h3>${title}${unit?` <span class="u">— ${unit}</span>`:''}</h3><div class="bars" id="${innerId}"></div></div>`;
}
// A titled group of cards. Used where one tab holds several distinct subjects (the
// Combat tab covers ship combat, on-foot combat and looting) — the numbered badge and
// full-width rule make the boundaries obvious instead of relying on a small caption.
// ---- the top menu: one tab per section of a page, with its icon, its name and its headline
// number. Only the open tab shows. Pages built from group() get it on their own; Blueprints
// and Stability build theirs from their own pages. The open tab is kept per page.
let TABS={}; try{ TABS=JSON.parse(localStorage.getItem('csr_tabs')||'{}')||{}; }catch(e){}
function tabsSave(){ try{ localStorage.setItem('csr_tabs', JSON.stringify(TABS)); }catch(e){} }
// items: [attributes, icon html, name, number, number class, open?] or '|' for a divider
function snavHTML(items, label, cap){
  return `<div class="snav-at"></div><nav class="snav" aria-label="${esc(label)}"><div class="snav-in">`+
    items.map(x=>x==='|' ? '<span class="snav-sep" aria-hidden="true"></span>' :
      `<button type="button" class="snav-b${x[5]?' on':''}" ${x[0]}${x[5]?' aria-current="page"':''}>`+
      `<i>${x[1]}</i><span class="snav-l">${esc(x[2])}</span>`+
      (x[3]!==''&&x[3]!=null?`<b class="${x[4]||''}">${esc(String(x[3]))}</b>`:'')+`</button>`).join('')+
    `</div></nav>`+(cap?`<div class="snav-cap">${cap}</div>`:'');
}
// the menu sticks under the top bar, which only sticks on wide screens
function snavTop(){
  const t=document.querySelector('.topbar');
  const h=t && getComputedStyle(t).position==='sticky' ? Math.round(t.getBoundingClientRect().height) : 0;
  document.documentElement.style.setProperty('--tbh', h+'px');
  document.querySelectorAll('.snav-in').forEach(x=>{
    const fade=()=>{ x.classList.toggle('ovf', x.scrollWidth>x.clientWidth+2 && x.scrollLeft+x.clientWidth<x.scrollWidth-2);
      x.classList.toggle('ovl', x.scrollLeft>2); };
    if(!x.dataset.fade){ x.dataset.fade='1'; x.addEventListener('scroll', fade, {passive:true}); }
    fade(); });
  return h;
}
// after a tab change: the open tab in view inside the menu, and the page back at the menu
// when it had scrolled past it
function snavSettle(){
  const c=$('#content'); if(!c) return;
  const on=c.querySelector('.snav-b.on'), box=on&&on.parentElement;
  if(box && box.scrollWidth>box.clientWidth) box.scrollLeft=on.offsetLeft-box.clientWidth/2+on.offsetWidth/2;
  const at=c.querySelector('.snav-at'), tb=snavTop();
  if(at){ const y=at.getBoundingClientRect().top; if(y<tb) scrollToY(window.pageYOffset+y-tb); }
}
const NO_TABS=['overview','orgs'];
function tabify(){
  const c=$('#content'); if(!c || NO_TABS.includes(section) || c.querySelector('.snav')) return;
  const gs=[...c.children].filter(e=>e.classList.contains('gsec') && e.id);
  if(gs.length<2){ snavTop(); return; }
  const act=gs.find(g=>g.id===TABS[section])||gs[0];
  const items=gs.map((g,i)=>{
    // the number on a tab: the section's first headline figure. The first section's
    // figures may have moved up into the page's banner
    const k=g.querySelector('.kpi')||(i===0?c.querySelector('.phero .kpi'):null);
    let n=k?((k.querySelector('.v')||{}).textContent||'').trim():'';
    if(n.length>9||n==='N/A'||n==='\u2014') n='';
    const cls=k&&/\b(bad|warn)\b/.exec(k.className);
    return [`data-tab="${g.id}"`, (g.querySelector('.gic')||{}).innerHTML||'', (g.querySelector('.gt')||{}).textContent||'', n, cls?cls[1]:'', g===act]; });
  gs[0].insertAdjacentHTML('beforebegin', snavHTML(items, 'Sections', esc((act.querySelector('.gs')||{}).textContent||'')));
  gs.forEach(g=>{ g.classList.add('tabbed'); g.hidden=g!==act; });
  snavTop();
}
document.addEventListener('click', e=>{
  const b=e.target.closest('#content .snav [data-tab]'); if(!b) return;
  const c=$('#content'), id=b.dataset.tab; TABS[section]=id; tabsSave();
  c.querySelectorAll('.gsec.tabbed').forEach(g=>{ g.hidden=g.id!==id; });
  c.querySelectorAll('.snav [data-tab]').forEach(x=>{ const on=x===b; x.classList.toggle('on',on);
    if(on) x.setAttribute('aria-current','page'); else x.removeAttribute('aria-current'); });
  const g=document.getElementById(id), cap=c.querySelector('.snav-cap');
  if(cap) cap.textContent=g?((g.querySelector('.gs')||{}).textContent||''):'';
  snavSettle();
});
window.addEventListener('resize', ()=>snavTop());
function group(n, ic, title, sub, body){
  return `<section class="gsec" id="grp-${n}">`+
    `<div class="ghead"><div class="gnum">${String(n).padStart(2,'0')}</div>`+
    `<div class="gic">${icon(ic)}</div>`+
    `<div class="gtx"><div class="gt">${title}</div><div class="gs">${sub||''}</div></div></div>`+
    `<div class="gbody">${body}</div></section>`;
}
// ISO YYYY-MM-DD -> DD-Mon-YYYY (e.g. 2025-07-27 -> 27-Jul-2025)
const ddmm = s => { const p=(s||'').split('-'); return p.length===3 ? `${String(p[2]).padStart(2,'0')}-${MON[+p[1]-1]||p[1]}-${p[0]}` : (s||''); };
// flight-recorder HUD chips: take-offs + first/last flown, for a ship
// ---- ship chips: TAKE-OFFS + one FLOWN range chip (was FIRST FLOWN + LAST FLOWN) ----
function shipMetaHTML(to,first,last,aboard,seat,sess){
  const cell=(k,v,cls,ttl)=>`<span class="mchip ${cls||''}"${ttl?` title="${ttl}"`:''}><span class="mk">${k}</span><span class="mv">${v}</span></span>`;
  let out='';
  if(sess) out+=cell('SESSIONS',fmt(sess),'','Play sessions this ship appeared in');
  if(to) out+=cell('TAKE-OFFS',fmt(to),'to');
  if(aboard) out+=cell('ABOARD',aboard+'h','','Time aboard, from the ship’s crew channel');
  if(seat) out+=cell('SEAT',seat+'h','','Time in the pilot seat');
  if(first) out+=cell('FLOWN', ddmm(first)+(last&&last!==first?' → '+ddmm(last):''), '', 'First and last time you flew it');
  return out?`<div class="mchips">${out}</div>`:'';
}
// HUD chips for a gun card: reloads (from AmmoRepool) + times carried in loadout.
// The RELOADS chip is always rendered so cards stay visually consistent: a real count
// when the scope recorded reloads, otherwise N/A (that build never logged them).
function gunMetaHTML(reloads,carried,known){
  const cell=(k,v,cls,ttl)=>`<span class="mchip ${cls||''}"${ttl?` title="${ttl}"`:''}><span class="mk">${k}</span><span class="mv">${v}</span></span>`;
  let out = known
    ? cell('RELOADS',fmt(reloads||0),'to','Magazine top-ups recorded for this weapon')
    : cell('RELOADS','N/A','na','This patch’s game build never wrote reload events to the log');
  if(carried) out+=cell('CARRIED',fmt(carried),'','Times stowed on your back or holstered');
  return `<div class="mchips">${out}</div>`;
}
// "Mon D, YYYY" / "Month D, YYYY" -> DD-Mon-YYYY (for the scraped RSI enlist date)
function fmtLongDate(s){
  const m=(s||'').match(/^([A-Za-z]{3,9})\.?\s+(\d{1,2}),?\s+(\d{4})$/); if(!m) return s||'';
  const names=['january','february','march','april','may','june','july','august','september','october','november','december'];
  const i=names.findIndex(n=>n.startsWith(m[1].toLowerCase().slice(0,3)));
  return `${String(m[2]).padStart(2,'0')}-${i>=0?MON[i]:m[1]}-${m[3]}`;
}
function toItems(pairs, color, link){
  // link: true|'wiki' -> SC wiki ; 'citizen' -> RSI player profile ; else none
  const url = n => (link==='citizen') ? citizenURL(n) : (link ? wikiURL(n) : null);
  return (pairs||[]).map(([n,c])=>({label:n, full:n, value:c, disp:fmt(c), color, href:url(n)}));
}

// ---- showcase (top ships / guns with art + classification) ----
function chip(txt, cls){ return txt ? `<span class="chip-c ${cls||''}">${esc(txt)}</span>` : ''; }
// ---- signature card: ONE builder for ships and guns (Hybrid redesign, spec 3) ----
// Both kinds keep the manufacturer placard on the art (no logo -> maker name as a text
// chip). Ships get shipMetaHTML chips, guns keep gunMetaHTML (RELOADS / N/A, CARRIED).
function showCard(item, rank, kind){
  const url = wikiURL(item.name);
  const placard = item.logo ? `<div class="sig-placard"><img src="${item.logo}" alt="${esc(item.man||'')}" title="${esc(item.man||'')}" loading="lazy"></div>` : '';
  const au=artUrls(lart(kind, item.name), 1), urls=au.length ? au : (item.img ? [item.img] : []);
  const art = `<div class="sig-art ph"${urls.length?` role="img" aria-label="${esc(item.name)}"`:''}>`+
    `${kind==='ship'?ICON.ship:ICON.gun}${artImg(urls)}<span class="sig-rank">#${rank}</span>${placard}</div>`;
  const maker = item.logo ? '' : (item.man ? `<span class="chip-c mk">${esc(item.man)}</span>` : (item.code ? `<span class="chip-c mk">${esc(item.code)}</span>` : ''));
  let chips, cnt;
  if(kind==='ship'){
    chips = chip(item.size, 'sz '+(item.size||''))+chip(item.role)+maker;   // existing .chip-c.sz.Large etc.
    cnt = item.rank==='time' && item.aboard
      ? `<div class="sig-count" title="Time aboard, from the ship’s crew channel">${item.aboard}h aboard</div>`+
        shipMetaHTML(item.takeoffs, item.first, item.last, 0, item.seat, item.count)
      : `<div class="sig-count" title="Distinct play sessions this ship appeared in — not individual flights">${fmt(item.count)} sessions flown</div>`+
        shipMetaHTML(item.takeoffs, item.first, item.last, item.aboard, item.seat);
  } else {
    chips = chip(item.type)+chip(item.ammo, (item.ammo||'').toLowerCase())+maker;
    cnt = `<div class="sig-count g" title="How many times you drew this weapon into your hand — not shots fired (SC doesn't log those)">drawn ${fmt(item.count)}×</div>`+
          gunMetaHTML(item.reloads, item.carried, item.reloads_known!==false);
  }
  const name = url
    ? `<a class="lk" href="${url}" target="_blank" rel="noopener" title="${esc(item.name)}"><span class="nm">${esc(item.name)}</span> <span class="ext" aria-hidden="true">↗</span></a>`
    : `<span class="nm" title="${esc(item.name)}">${esc(item.name)}</span>`;
  return `<article class="sig">${art}<div class="sig-body"><h3 class="sig-name">${name}</h3>`+
    `<div class="show-chips">${chips}</div>${cnt}</div></article>`;
}
function showcaseHTML(){
  const sc = (A().showcase && A().showcase[current]) || {ships:[],guns:[]};
  const scope = current==='all' ? 'career' : isEra(current) ? scopeLabel() : ('patch '+current);
  const ships = sc.ships.map((s,i)=>showCard(s,i+1,'ship')).join('') || '<div class="empty">No ships flown in this scope.</div>';
  const guns  = sc.guns.map((g,i)=>showCard(g,i+1,'gun')).join('')  || '<div class="empty">No weapons drawn in this scope.</div>';
  const s0 = sc.ships[0]||{};
  const how = s0.rank==='time' ? 'most time aboard'+(s0.since?' since '+s0.since:'') : 'most-flown';
  return `<div class="row-title">Signature Ships <span class="tag">· ${how} · ${scope} · art from RSI</span></div>`+
    `<div class="showcase">${ships}</div>`+
    `<div class="row-title">Signature Guns <span class="tag">· most-drawn · ${scope}</span></div>`+
    `<div class="showcase">${guns}</div>`;
}
function profileHTML(){
  const p = A().profile; if(!p) return '';
  const av = p.avatar ? `<img src="${p.avatar}" alt="">` : '';
  const org = p.org_name ? `${esc(p.org_name)} [${esc(p.org_sid||'')}] · ${esc(p.org_rank||'')}` : 'No affiliation';
  const facts = [['Citizen record', p.record],['Rank', p.rank],['Enlisted', fmtLongDate(p.enlisted)],['Fluency', p.fluency],['Location', p.location]]
    .filter(f=>f[1]).map(f=>`<div class="pf"><div class="l">${f[0]}</div><div class="v">${esc(f[1])}</div></div>`).join('');
  const orgL = p.org_sid ? link(orgURL(p.org_sid), org, 'lk') : org;
  return `<div class="profile">${av}<div class="pmain"><div class="ph">${link(citizenURL(p.handle), esc(p.handle)+' ↗','lk')}</div><div class="psub">${orgL}</div></div><div class="pfacts">${facts}</div></div>`;
}
// ---- weekday x hour heatmap ----
function heatmap(el, grid){
  let max=1; grid.forEach(r=>r.forEach(x=>{ if(x>max) max=x; }));
  let h='<div class="heat"><div class="hl"></div>';
  for(let x=0;x<24;x++) h+=`<div class="hx">${x%3===0?x:''}</div>`;
  DOW.forEach((d,r)=>{ h+=`<div class="hl">${d}</div>`;
    for(let c=0;c<24;c++){ const v=grid[r][c]; const a=v?(0.12+0.88*v/max):0;
      h+=`<div class="hc" style="background:rgba(var(--heat-rgb),${a.toFixed(2)})" title="${d} ${c}:00 — ${v} sessions"></div>`; } });
  h+='</div>'; el.innerHTML=h;
}

// ---- vertical bar chart with Y-axis gridlines + labels ----
function niceMax(v){
  if(v<=0) return 1;
  const p=Math.pow(10,Math.floor(Math.log10(v)));
  for(const m of [1,1.2,1.5,2,2.5,3,4,5,6,8,10]){ if(p*m>=v) return p*m; }
  return p*10;
}
function vbars(el, items, opts={}){
  const rot=!!opts.rot;
  const W=opts.w||380, H=opts.h||210;
  const padL=36, padR=12, padT=14, padB=rot?52:26;
  const plotW=W-padL-padR, plotH=H-padT-padB;
  const max=niceMax(Math.max(1,...items.map(d=>d.value)));
  const n=items.length, step=plotW/n, bw=Math.min(opts.maxbw||40, step*0.7);
  const yOf=v=>padT+plotH*(1-v/max);
  let s=`<svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMidYMid meet">`;
  // gridlines + y labels
  const lines=4;
  for(let g=0; g<=lines; g++){
    const val=max*g/lines, y=yOf(val);
    s+=`<line x1="${padL}" y1="${y.toFixed(1)}" x2="${W-padR}" y2="${y.toFixed(1)}" style="stroke:var(--grid)"/>`;
    s+=`<text class="axis" x="${padL-6}" y="${(y+3).toFixed(1)}" text-anchor="end">${opts.fmtY?opts.fmtY(val):Math.round(val)}</text>`;
  }
  const click=!!opts.onClick;
  items.forEach((d,i)=>{
    const bx=padL + i*step + (step-bw)/2, by=yOf(d.value), bh=padT+plotH-by;
    s+=`<rect class="hover" x="${bx.toFixed(1)}" y="${by.toFixed(1)}" width="${bw.toFixed(1)}" height="${Math.max(0,bh).toFixed(1)}" rx="2.5" fill="${d.color||'var(--cyan)'}"><title>${esc(d.full||d.label)}: ${d.disp!==undefined?d.disp:d.value}</title></rect>`;
    const lx=bx+bw/2, ly=H-padB+13;
    if(rot) s+=`<text class="axis" x="${lx.toFixed(1)}" y="${ly}" text-anchor="end" transform="rotate(-45 ${lx.toFixed(1)} ${ly})">${esc(d.label)}</text>`;
    else if(d.label!=='') s+=`<text class="axis" x="${lx.toFixed(1)}" y="${ly}" text-anchor="middle">${esc(d.label)}</text>`;
  });
  // full-height transparent hit columns for click-to-filter
  if(click){
    items.forEach((d,i)=>{
      const cx0=padL + i*step;
      s+=`<rect class="hitcol" data-i="${i}" x="${cx0.toFixed(1)}" y="${padT}" width="${step.toFixed(1)}" height="${(H-padT-4).toFixed(1)}" fill="transparent"><title>${esc(d.full||d.label)}: ${d.disp!==undefined?d.disp:d.value} — click to filter</title></rect>`;
    });
  }
  s+='</svg>';
  el.innerHTML=s;
  if(click){
    el.querySelectorAll('rect.hitcol').forEach(r=>
      r.addEventListener('click',()=>opts.onClick(items[+r.dataset.i], +r.dataset.i)));
  }
}

// ---- horizontal bar list ----
// opts.art = picture kind (ship, gun, item, place) or per row d.ak: the top 3 become
// picture tiles (4+ rows only) and the rest get a thumbnail
function hbars(el, items, opts={}){
  if(!items.length){ el.innerHTML='<div class="empty">None recorded here.</div>'; return; }
  const max=Math.max(1,...items.map(d=>d.value));
  const kindOf=d=>d.ak||opts.art, key=d=>d.full||d.label;
  const galN = opts.art && items.length>=4 ? 3 : 0;
  const disp=d=>d.disp!==undefined?d.disp:d.value;
  const tile=(d,i)=>{ const nm = d.href ? link(d.href, esc(d.label), 'lk') : esc(d.label);
    return `<div class="bgt">${artBox(kindOf(d), key(d), 1, 'bgi')}<span class="bgr">#${i+1}</span>`+
      `<div class="bgn"><span class="bgnm">${nm}</span><span class="bgv">${disp(d)}</span></div></div>`; };
  const gal = galN ? `<div class="bgal">${items.slice(0,galN).map(tile).join('')}</div>` : '';
  el.innerHTML = gal + items.slice(galN).map((d,j)=>{ const i=j+galN;
    const pct=Math.max(2, 100*d.value/max);
    const nm = d.href ? link(d.href, esc(d.label), 'lk') : esc(d.label);
    const sub = d.subHtml ? `<div class="bsub">${d.subHtml}</div>` : (d.sub ? `<div class="bsub">${esc(d.sub)}</div>` : '');
    const k=kindOf(d), th = k ? artBox(k, key(d), 0, 'bthumb') : '';
    return `<div class="bar-row ${d.tool?'tool':''}${k?' art':''}"${d.title?` title="${esc(d.title)}"`:''}>`+th+
      `<div class="bar-head"><div class="nm"><span class="rk">${i+1}</span>${nm}</div>`+
      `<div class="vv">${disp(d)}</div></div>`+sub+
      `<div class="bar-track"><div class="bar-fill" style="width:${pct}%"></div></div></div>`;
  }).join('');
}

// ---- donut: tilted 3D ring with leader-line labels (SC star-map vibe) ----
// ---- flat split bar (Hybrid redesign, spec 4) — the share chart on Flight, Combat,
// Missions and Stability. It replaced a tilted 3D ring whose leader labels collided
// when there were several small slices and whose tilt misreported area; one 100% bar
// plus a legend shows the same shares exactly. Hull-size colours are keyed by NAME so
// a size keeps its colour across patches — the palette the .chip-c.sz.* chips use.
const SIZE_COLOR={Small:'#6fbf7f',Medium:'#42d0e6',Large:'#f4a92a',Capital:'#ff5468',
  Vehicle:'#8aa0b8',Gravlev:'#8aa0b8',Snub:'#b98bff'};
function splitbar(el, parts, center){
  const all=(parts||[]).filter(p=>p.value>0), total=all.reduce((a,p)=>a+p.value,0);
  const head=`<div class="sb-head"><span class="sb-big">${center.big}</span>`+
    `<span class="sb-small">${esc(center.small||'')}</span></div>`;
  if(!total){ el.innerHTML=`<div class="sb">${head}<div class="sb-bar sb-empty"></div><div class="empty">Nothing recorded in this scope.</div></div>`; return; }
  const pct=p=>100*p.value/total, lbl=p=>{ const q=pct(p); return q<1?'<1%':Math.round(q)+'%'; };
  // segments are visual only (aria-hidden); the legend carries every number for
  // screen readers and keyboard users, so there's nothing to focus in the bar itself
  const segs=all.map(p=>`<span class="sb-seg" style="flex:${p.value} 0 0;background:${p.color}" title="${esc(p.label)}: ${fmt(p.value)} (${lbl(p)})"></span>`).join('');
  const rows=all.map(p=>`<li class="sb-row"><i class="sb-sw" style="background:${p.color}"></i>`+
    `<span class="sb-l">${esc(p.label)}</span><span class="sb-v">${fmt(p.value)}</span><span class="sb-p">${lbl(p)}</span></li>`).join('');
  el.innerHTML=`<div class="sb">${head}<div class="sb-bar" aria-hidden="true">${segs}</div><ul class="sb-legend">${rows}</ul></div>`;
}

const NOTE = noteFold(
  `Built from your client logs. Playtime, ships, missions, deaths, travel and loadout are real. K/D and accuracy aren't in the log any more. Ship kills are logged from 4.10.3.`,
  `CIG moved combat server-side in the 2026 builds. A weapon's drawn count is how often you pulled it into your hand, not shots fired. Reloads are magazine swaps read off the weapon from 4.10 (ammo-box repools are counted separately), and the repool events before that; carried comes from your stow and holster slots. Armour, attachments and props are left out of the loadout lists. The log names ship deaths. On-foot deaths only show up as gear lost, read from the list the game writes for your body.`);
// Patch labels. A numeric version reads "Patch 4.8"; a Tech-Preview feature branch
// carries no version at all (Branch: scp-crafting) so it is named after the feature
// it was previewing, and 'unknown' is the catch-all for anything else.
// "scp-crafting" -> "Crafting"
function pFeature(p){
  return p.replace(/^scp-/,'').replace(/[-_]+/g,' ').replace(/\b\w/g,c=>c.toUpperCase());
}
// the scope CSR opens on: since the latest wipe when there was play before it, else the career
const isEra = k => /^(since|pre)-/.test(k||'');
// is patch k inside wipe scope e? By number, else by when it was first played
function inEra(e, k){
  const m=/^(since|pre)-(.+)$/.exec(e||''); if(!m) return true;
  const n=s=>{ const p=String(s).split('.').map(Number); return p.length>=2&&p.every(x=>!isNaN(x)) ? p[0]*1000+p[1] : null; };
  const a=n(k), w=n(m[2]); let after;
  if(a!=null && w!=null) after=a>=w;
  else { const f=(A().patches[k]||{}).first, s=((A().eras||{})['since-'+m[2]]||{}).first; after=!!(f&&s&&f>=s); }
  return m[1]==='since' ? after : !after;
}
function defaultScope(){ return Object.keys(A().eras||{}).find(k=>k.startsWith('since-'))||'all'; }
// full label for headings and the dropdown
function pLabel(p){
  if(p==='all') return 'Career';
  if(/^since-/.test(p)) return 'Since '+p.slice(6)+' wipe';
  if(/^pre-/.test(p)) return 'Before '+p.slice(4)+' wipe';
  if(p==='unknown') return 'Unversioned build';
  if(/^\d/.test(p)) return 'Patch '+p;
  return pFeature(p)+' Preview';
}
// short label for chart axes, where space is tight
function pShort(p){
  if(p==='all') return 'Career';
  if(/^since-/.test(p)) return p.slice(6)+'+';
  if(/^pre-/.test(p)) return 'Pre-'+p.slice(4);
  if(p==='unknown') return '—';
  if(/^\d/.test(p)) return p;
  return pFeature(p)+' TP';
}
// the build string a patch actually ran, when we know it (a feature branch's only
// version) — shown so a preview isn't just a bare name
function pBuild(p){
  const v=(A().patches[p]||{}).build;
  return (v && !/^\d/.test(p)) ? v : '';
}
const scopeLabel = () => current==='all' ? 'entire career' : pLabel(current).toLowerCase();
function metaLine(v){ return `<div class="patch-meta">${scopeLabel()} · ${v.first?ddmm(v.first):'—'} → ${v.last?ddmm(v.last):'—'} · ${fmt(v.hours)} h · ${fmt(v.sessions)} sessions · ${v.active_days} active days</div>`; }
// One plain sentence on the page; the detail one click away. Most people only need to
// know whether to trust the number. The rest can open it.
function noteFold(line, more){
  if(!more) return `<div class="note">${line}</div>`;
  return `<details class="fold nf"><summary>${line}<span class="nfm">more</span></summary><div class="nfb">${more}</div></details>`;
}
function callout(icon, html){ return `<div class="callout"><span class="ci">${icon}</span><div>${html}</div></div>`; }

// ==== SECTION RENDERERS ====
const SECTIONS = {
  overview:{title:'Overview', fn:secOverview},
  flight:{title:'Flight & Travel', fn:secFlight},
  combat:{title:'Combat', fn:secCombat},
  legacy:{title:'Legacy Combat', fn:secLegacy},
  missions:{title:'Missions', fn:secMissions},
  // Travel merged into Flight (it only had 2 stats; fuel/distance/POI aren't logged).
  // Kept as an alias so an existing bookmark or in-page link still resolves.
  travel:{title:'Flight & Travel', fn:secFlight, alias:'flight'},
  economy:{title:'Economy', fn:secEconomy},
  blueprints:{title:'Blueprints', fn:secBlueprints},
  activity:{title:'Activity', fn:secActivity},
  system:{title:'Your Machine', fn:secSystem},
  stability:{title:'Stability & Crashes', fn:secStability},
  orgs:{title:'Orgs & Profile', fn:secOrgs},
};

// Compact secondary stat — a horizontal strip rather than another big tile, so the
// snapshot reads as "four headline numbers, then supporting detail" instead of eight
// equal-weight cards wrapping into a lopsided 6 + 2.
function miniTile(ic, val, label, na){
  return `<div class="mini${na?' na':''}"><span class="mi">${ic}</span>`+
    `<span class="mv">${val}</span><span class="ml">${label}</span></div>`;
}
// ---- pilot hero (Overview only). Works without a scraped profile: the handle falls
// back to the account name, avatar to a glyph, and the RSI facts are simply omitted.
function heroHTML(v){
  const p = A().profile || null;
  const handle = (p && p.handle) || currentAccount || 'Citizen';
  const av = (p && p.avatar) ? `<img src="${p.avatar}" alt="${esc(handle)}’s RSI avatar">` : `<span class="ov-ava-ph">${icon('profile')}</span>`;
  const tags = p ? [p.rank ? `<span class="ov-rank">${esc(p.rank)}</span>` : '',
      p.enlisted ? `<span class="ov-tag">ENLISTED ${esc(fmtLongDate(p.enlisted).toUpperCase())}</span>` : '',
      p.record ? `<span class="ov-tag">CITIZEN ${esc(p.record)}</span>` : ''].join('') : '';
  const org = (p && p.org_sid) ? link(orgURL(p.org_sid), `[${esc(p.org_sid)}]`, 'ov-org') : '';
  const sub = p ? [p.org_name ? `${esc(p.org_name)} · ${esc(p.org_rank||'Member')}` : 'No affiliation',
      p.fluency ? `Fluency <b>${esc(p.fluency.split(',').map(s=>s.trim()).join(', '))}</b>` : '',
      p.location ? `Location <b>${esc(p.location)}</b>` : ''].filter(Boolean).join(' · ') : '';
  const m = v.missions||{total:0,rate:0}, R=32, C=2*Math.PI*R;
  const ring = m.total
    ? `<svg viewBox="0 0 72 72" aria-hidden="true"><circle class="ov-rt" cx="36" cy="36" r="${R}"/><circle class="ov-rv" cx="36" cy="36" r="${R}" stroke-dasharray="${C.toFixed(1)}" stroke-dashoffset="${(C*(1-m.rate/100)).toFixed(1)}"/></svg><span>${m.rate}%</span>`
    : `<svg viewBox="0 0 72 72" aria-hidden="true"><circle class="ov-rt" cx="36" cy="36" r="${R}"/></svg><span>—</span>`;
  return `<section class="ov-hero" aria-label="Pilot">`+
    `<div class="ov-who"><div class="ov-ava">${av}</div><div class="ov-id">`+
      (tags?`<div class="ov-tags">${tags}</div>`:'')+
      `<h2 class="ov-handle">${link(citizenURL(handle), esc(handle)+' <span class="ext" aria-hidden="true">↗</span>', 'lk')}${org}</h2>`+
      (sub?`<div class="ov-sub">${sub}</div>`:'')+
      `<div class="ov-sum"><span><b>${fmt(v.active_days)}</b> days</span><span><b>${fmt(v.sessions)}</b> sessions</span><span>avg <b>${v.avg_min}</b> min</span><span><b>${fmt(v.ships_unique)}</b> ships</span></div>`+
    `</div></div>`+
    `<div class="ov-nums"><div class="ov-ring" title="${fmt(m.total)} missions ended, ${m.rate}% completed"><div class="ov-rg">${ring}</div><div class="ov-k">of ${fmt(m.total)}<br>missions done</div></div>`+
      `<div class="ov-big"><div class="ov-n">${fmt(Math.round(v.hours))}</div><div class="ov-k c">Hours played</div>${srvLine(v)}<div class="ov-s">longest ${v.longest_h} h session</div></div></div>`+
  `</section>`;
}

// ---- three stat clusters (replaces the six minis on the Overview) ----
function clusterHTML(v){
  const qt=qtTile(v), na=qt[4]==='na';
  const cell=(val,label,cls,ttl)=>`<div${ttl?` title="${ttl}"`:''}><div class="ov-cv ${cls||''}">${val}</div><div class="ov-ck">${label}</div></div>`;
  const cl=(h,a,b)=>`<section class="ov-cl"><div class="ov-ch">${h}</div><div class="ov-cp">${a}${b}</div></section>`;
  return `<div class="ov-clusters">`+
    cl('Flight', cell(fmt(v.takeoffs_total||0),'Take-offs'), cell(qt[1],'Quantum jumps', na?'na':'', na?'Not logged before patch 4.4':''))+
    cl('Combat', cell(fmt(v.deaths),'Ship deaths','red'), cell(fmt(v.drawn_total||0),'Weapons drawn'))+
    cl('Logistics', cell(fmt(v.containers_looted||0),'Containers looted'), cell(fmt(v.transfers||0),'Items moved'))+
  `</div>`;
}

// ---- patch chart as real buttons (keyboard, aria-pressed, hover/focus card) ----
// items: {key,label,value,disp,full}. Amber = the selected patch ONLY; the peak gets a
// PEAK tag. Bars are % heights, so the card can stretch to the cluster column.
function pbars(el, items, opts={}){
  const max=niceMax(Math.max(1,...items.map(d=>d.value))), peak=Math.max(...items.map(d=>d.value));
  const grid=[0,.25,.5,.75,1].map(f=>`<div class="pb-gl" style="bottom:calc(30px + (100% - 58px) * ${f})"><span>${opts.fmtY?opts.fmtY(max*f):Math.round(max*f)}</span></div>`).join('');
  const bars=items.map((d,i)=>{ const h=Math.max(1.5, 100*d.value/max).toFixed(2), sel=d.key===opts.sel,
      out=opts.inScope && !opts.inScope(d.key);
    return `<button type="button" class="pb-bar${sel?' sel':''}${out?' out':''}" data-i="${i}" aria-pressed="${sel}" aria-label="${esc(d.full)}: ${esc(d.disp)}. ${sel?'Selected — press to view career':'Filter to this patch'}">`+
      `<span class="pb-tip" role="tooltip"><b>${esc(d.disp)}</b> · ${esc(d.full)}</span>`+
      `<span class="pb-trk"><span class="pb-val" style="bottom:calc(${h}% + 6px)">${d.value===peak?'<i class="pb-peak">PEAK</i>':''}${esc(d.disp)}</span>`+
      `<span class="pb-col" style="height:${h}%"></span></span><span class="pb-x" title="${esc(d.full)}">${esc(d.label)}</span></button>`; }).join('');
  el.innerHTML=`<div class="pb-plot">${grid}<div class="pb-bars${opts.sel?' has-sel':''}">${bars}</div></div>`;
  el.querySelectorAll('.pb-bar').forEach(b=>b.onclick=()=>opts.onClick&&opts.onClick(items[+b.dataset.i]));
}

function secOverview(v){
  const reset = current!==defaultScope() ? `<button class="chart-reset" id="patchReset">↩ ${pLabel(defaultScope())}</button>` : '';
  const chartCard = `<section class="card ov-chart"><h3><span>Playtime by Patch <span class="u">— click a bar to filter</span></span>${reset}</h3>`+
    `<div id="patchChart"></div></section>`;
  $('#content').innerHTML = heroHTML(v)+
    `<div class="row-title">Snapshot <span class="tag">${scopeLabel()}</span></div>`+
    `<div class="ov-mid">${chartCard}${clusterHTML(v)}</div>`+
    showcaseHTML()+`${NOTE}`;
  // axis gets the short name; the hover card carries the full name, the build string
  // (a feature preview's only version) and when you played it
  const pfull = k => {
    const p=A().patches[k]||{}, b=pBuild(k);
    const when = p.first ? ddmm(p.first)+(p.last&&p.last!==p.first?' → '+ddmm(p.last):'') : '';
    return pLabel(k)+(b?' · build '+b:'')+(when?' · '+when:'');
  };
  const items = A().patch_playtime.map(([k,h])=>({key:k, label:pShort(k), value:h, disp:fmt(Math.round(h))+' h', full:pfull(k)}));
  pbars($('#patchChart'), items, {sel: (current==='all'||isEra(current))?null:current, fmtY:x=>Math.round(x)+'h',
    inScope: isEra(current) ? k=>inEra(current, k) : null,
    onClick:(it)=>{ current = (current===it.key) ? defaultScope() : it.key; renderPatches(); render(); }});
  const rb=$('#patchReset'); if(rb) rb.onclick=()=>{ current=defaultScope(); renderPatches(); render(); };
}

// Places visited: the game asks for your stored items when you land or dock somewhere,
// and again each time an inventory or shop screen opens there.
function placesHTML(v){
  const p=v.places;
  if(!p) return '';
  const k=Object.fromEntries(p.by_kind);
  const out=(k.Outpost||0)+(k.Facility||0), st=(k.Station||0)+(k['Rest stop']||0);
  return kpiRow([
      [icon('planet'), fmt(p.n), 'Places visited', 'distinct places'],
      [icon('hall'), esc(p.home), 'Home base', `${fmt(p.rows[0][3])} ${p.rows[0][3]===1?'session':'sessions'}`],
      [icon('cargo'), fmt(out), 'Outposts & facilities', `${fmt(k.Outpost||0)} outposts · ${fmt(k.Facility||0)} facilities`],
      [icon('space'), fmt(st), 'Stations & rest stops', `${fmt(k.Station||0)} stations · ${fmt(k['Rest stop']||0)} rest stops`],
    ])+
    barsCard('Most Visited Places','sessions · top 15','placeBars')+
    noteFold(`Logged when you land or dock, and when an inventory or shop screen opens. Flybys don’t show.`);
}
// ==== telemetry cards ====
// From recordings matched to sessions (v.tlm). A stat a recording didn't have is absent:
// its tile is left out, never shown as 0. Coverage is counted per stat.
const tlmStats = v => (v.tlm && v.tlm.stats) || {};
const tlmOn = v => !!(v.tlm && v.tlm.n_tlm);
const tlmSess = n => `${fmt(n)} ${n===1?'session':'sessions'}`;
// whole tanks without ".0", two decimals below 1
const tlmTanks = x => {
  if(!x) return '0 tanks';
  if(x<0.01) return '<0.01 tanks';
  const s = x>=1 ? (Number.isInteger(+x.toFixed(1)) ? fmt(Math.round(x)) : x.toFixed(1)) : x.toFixed(2);
  return s+(s==='1'?' tank':' tanks');
};
const tlmNum = x => fmt(+x.toFixed(2));
// tiles: {k: key or [keys], ic, label, f(values...)}. opts.keys: stats used by opts.body.
function tlmCard(title, sub, tiles, v, opts={}){
  const t=v.tlm, st=tlmStats(v);
  if(!t || !t.n_tlm) return '';
  const ks=x=>[].concat(x.k);
  const shown=tiles.filter(x=>ks(x).every(k=>st[k]));
  const used=(opts.keys||[]).filter(k=>st[k]);
  const ns=shown.flatMap(x=>ks(x).map(k=>st[k].n)).concat(used.map(k=>st[k].n));
  if(!ns.length) return '';
  const top=Math.max(...ns);
  const minis=shown.map(x=>{
    const n=Math.min(...ks(x).map(k=>st[k].n));
    return miniTile(icon(x.ic), x.f(...ks(x).map(k=>st[k].v)), x.label+(n<top?` (${tlmSess(n)})`:''));
  }).join('');
  return `<div class="card"${opts.id?` id="${opts.id}"`:''}><h3>${title}${sub?` <span class="u">— ${sub}</span>`:''}</h3>`+
    (minis?`<div class="minis">${minis}</div>`:'')+(used.length&&opts.body?opts.body:'')+
    `<div class="bsub">From ${fmt(top)} of ${fmt(t.n_sessions)} sessions with telemetry</div></div>`;
}
// One group per page holding that page's telemetry cards. Nothing when no card has data.
function tlmGroup(n, ic, cards){
  return cards ? group(n, ic, 'Telemetry', 'From your telemetry recordings', cards) : '';
}
function tlmPair(a, b){
  return a&&b ? `<div class="grid2" style="margin-top:16px">${a}${b}</div>` : (a||b ? `<div style="margin-top:16px">${a||b}</div>` : '');
}
// split bar of durations in seconds. Minutes under 2 h, hours above.
function tlmSplit(el, parts, small){
  if(!el) return;
  const total=parts.reduce((a,p)=>a+(p.value||0),0), u=total>=7200?3600:60;
  splitbar(el, parts.map(p=>({...p, value:Math.round((p.value||0)/u*10)/10})),
    {big:loadSecs(total), small:small+(u===60?' · minutes':' · hours')});
}
// running balance as a step line, points evenly spaced, dates under it
function stepLine(el, pts){
  if(!el) return;
  if(pts.length<2){ el.innerHTML='<div class="empty">No balance changes yet.</div>'; return; }
  const W=560, H=200, padL=64, padR=12, padT=14, padB=26, plotW=W-padL-padR, plotH=H-padT-padB;
  const vals=pts.map(p=>p[1]);
  let lo=Math.min(...vals), hi=Math.max(...vals);
  if(hi===lo){ hi+=1; lo-=1; }
  const r=hi-lo;
  const yf=n=>Math.abs(n)>=1e6&&r>=1e5 ? (n/1e6).toFixed(r>=1e6?1:2)+'M'
    : Math.abs(n)>=1e3&&r>=100 ? (n/1e3).toFixed(r>=1e3?0:1)+'k' : fmt(Math.round(n));
  const x=i=>padL+plotW*i/(pts.length-1), y=val=>padT+plotH*(1-(val-lo)/r);
  let s=`<svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="xMidYMid meet">`;
  for(let g=0; g<=4; g++){
    const val=lo+r*g/4, yy=y(val).toFixed(1);
    s+=`<line x1="${padL}" y1="${yy}" x2="${W-padR}" y2="${yy}" style="stroke:var(--grid)"/>`+
       `<text class="axis" x="${padL-6}" y="${(+yy+3).toFixed(1)}" text-anchor="end">${yf(val)}</text>`;
  }
  let d=`M${x(0).toFixed(1)} ${y(vals[0]).toFixed(1)}`;
  for(let i=1;i<pts.length;i++) d+=` H${x(i).toFixed(1)} V${y(vals[i]).toFixed(1)}`;
  s+=`<path d="${d}" fill="none" style="stroke:var(--cyan)" stroke-width="2"/>`;
  if(pts.length<=120) pts.forEach((p,i)=>{
    s+=`<circle cx="${x(i).toFixed(1)}" cy="${y(p[1]).toFixed(1)}" r="2.5" style="fill:var(--cyan)"><title>${esc(ddmm(p[0].slice(0,10)))} ${esc(p[0].slice(11,16))}: ${fmt(p[1])} aUEC</title></circle>`;
  });
  const marks=[...new Set([0, Math.floor((pts.length-1)/2), pts.length-1])];
  marks.forEach(i=>{
    const anchor=i===0?'start':i===pts.length-1?'end':'middle';
    s+=`<text class="axis" x="${x(i).toFixed(1)}" y="${H-6}" text-anchor="${anchor}">${esc(ddmm(pts[i][0].slice(0,10)))}</text>`;
  });
  el.innerHTML=s+'</svg>';
}
function tlmWallet(v){
  return tlmCard('Wallet', 'aUEC', [
    {k:'uec_end', ic:'credits', label:current==='all'?'Balance now':'Latest balance', f:auec},
    {k:'uec_earned', ic:'credits', label:'Earned', f:auec},
    {k:'uec_spent', ic:'spend', label:'Spent', f:auec},
    {k:['uec_earned','uec_spent'], ic:'scales', label:'Net', f:(e,s)=>(e>s?'+':e<s?'−':'')+auec(Math.abs(e-s))},
    {k:'uec_max_rise', ic:'credits', label:'Biggest rise', f:auec},
    {k:'uec_max_drop', ic:'spend', label:'Biggest drop', f:auec},
  ], v, {id:'tlm-wallet', keys:['uec_end'], body:`<div id="tlmWalletChart"></div>`});
}
function tlmWalletMount(v){ stepLine($('#tlmWalletChart'), (v.tlm||{}).wallet_series||[]); }
// the settings a player toggles, in card order. The rest stay recorded, not shown.
const IFCS_SHOWN=[['ifcs_coupled','Coupled'], ['ifcs_esp','ESP'], ['ifcs_g_safe','G-safe'],
  ['ifcs_cruise_mode','Cruise'], ['ifcs_speed_limiter','Speed limiter'], ['ifcs_proximity_assist','Proximity assist'],
  ['ifcs_gravity_compensation','Gravity compensation'], ['flight_light_amplification','Light amplification']];
function tlmFlightCards(v){
  const km=m=>(m>=100000 ? fmt(Math.round(m/1000)) : (m/1000).toFixed(1))+' km';
  const rec=tlmCard('Flight records', '', [
    {k:'top_speed', ic:'flight', label:'Top speed', f:x=>fmt(Math.round(x))+' m/s'},
    {k:'max_g', ic:'pulse', label:'Max G', f:x=>x.toFixed(1)+' G'},
    {k:'dist_m', ic:'space', label:'Distance flown', f:km},
    {k:'takeoffs', ic:'flight', label:'Take-offs', f:fmt},
    {k:'landings', ic:'planet', label:'Landings', f:fmt},
    {k:'gear_cycles', ic:'tools', label:'Gear cycles', f:fmt},
    {k:'t_boost', ic:'time', label:'Boost time', f:loadSecs},
    {k:'n_boost_critical', ic:'warning', label:'Boost ran out', f:fmt},
    {k:'h2_used', ic:'cargo', label:'Hydrogen used', f:tlmTanks},
    {k:'qt_used', ic:'satellite', label:'Quantum fuel used', f:tlmTanks},
  ], v, {id:'tlm-flight', keys:['t_nav','t_scm'], body:`<div id="tlmModes"></div>`});
  const fly=tlmCard('How you fly', 'share of flight time', [], v,
    {id:'tlm-ifcs', keys:['t_ifcs'], body:`<div class="bars" id="tlmIfcs"></div>`});
  const wpn=tlmCard('Weapons', 'presets by time used', [], v,
    {id:'tlm-presets', keys:['presets'], body:`<div class="bars" id="tlmPresets"></div>`});
  return rec+tlmPair(fly, wpn);
}
function tlmFlightMount(v){
  const st=tlmStats(v);
  if(st.t_nav||st.t_scm) tlmSplit($('#tlmModes'), [
    {label:'NAV', value:(st.t_nav||{}).v, color:'#b98bff'},
    {label:'SCM', value:(st.t_scm||{}).v, color:'#42d0e6'}], 'flying');
  const fi=$('#tlmIfcs');
  if(fi && st.t_ifcs){
    const den=(st.t_flying_ifcs||{}).v||0;
    const t=st.t_ifcs.v;
    hbars(fi, IFCS_SHOWN.filter(([k])=>t[k]>0).map(([k,name])=>{
      const pct=den ? Math.min(100, Math.round(100*t[k]/den)) : 0;
      return {label:name, value:pct, disp:pct+'%', title:loadSecs(t[k])};
    }));
  }
  const pr=$('#tlmPresets');
  if(pr && st.presets) hbars(pr, Object.entries(st.presets.v).sort((a,b)=>b[1]-a[1])
    .map(([k,s])=>({label:k, value:s, disp:loadSecs(s), color:'#f4a92a'})));
}
const LIGHT_NAMES={misl:'Missile', hit:'Hit', prox:'Proximity', shld:'Shields', pwr:'Power', wpn:'Weapons',
  thr:'Thrusters', cool:'Cooling', qdrv:'Quantum drive', radr:'Radar'};
const LIGHT_FIRST=['misl','hit','prox'];
function tlmCombatCards(v){
  return tlmCard('Warnings &amp; countermeasures', 'warnings by light', [
    {k:'cm_used', ic:'target', label:'Decoys used', f:x=>fmt(x.DECOY||0)},
    {k:'cm_used', ic:'satellite', label:'Noise used', f:x=>fmt(x.NOISE||0)},
  ], v, {id:'tlm-warn', keys:['warn'], body:`<div class="bars" id="tlmWarn"></div>`});
}
function tlmCombatMount(v){
  const el=$('#tlmWarn'), w=(tlmStats(v).warn||{}).v;
  if(!el || !w) return;
  const rank=k=>{ const i=LIGHT_FIRST.indexOf(k); return i<0?99:i; };
  hbars(el, Object.entries(w).sort((a,b)=>rank(a[0])-rank(b[0]) || b[1]-a[1])
    .map(([k,n])=>({label:LIGHT_NAMES[k]||k, value:n, disp:fmt(n), color:'#ff9147'})));
}
function tlmActivityCards(v){
  const body=tlmCard('On foot &amp; in seat', 'time split', [], v,
    {id:'tlm-body', keys:['t_on_foot','t_eva','t_seated','t_pilot','t_gunner','t_crew'],
     body:`<div class="grid2"><div id="tlmLoco"></div><div id="tlmCrew"></div></div>`});
  const temp=x=>Math.round(x)+' °C';
  const surv=tlmCard('Survival', '', [
    {k:'n_downed', ic:'medical', label:'Times downed', f:fmt},
    {k:'n_dead', ic:'deaths', label:'Deaths', f:fmt},
    {k:'t_no_air', ic:'warning', label:'Out of air', f:loadSecs},
    {k:'min_health', ic:'medical', label:'Lowest health', f:x=>fmt(Math.round(x))},
    {k:'t_starving', ic:'time', label:'Starving', f:loadSecs},
    {k:'t_dehydrated', ic:'time', label:'Dehydrated', f:loadSecs},
    {k:'max_radiation', ic:'warning', label:'Peak radiation', f:tlmNum},
    {k:'max_intox', ic:'pulse', label:'Peak intoxication', f:tlmNum},
    {k:'max_ext_temp', ic:'day', label:'Hottest surroundings', f:temp},
    {k:'min_ext_temp', ic:'night', label:'Coldest surroundings', f:temp},
  ], v, {id:'tlm-survival'});
  return tlmPair(body, surv);
}
function tlmActivityMount(v){
  const st=tlmStats(v), s=k=>(st[k]||{}).v;
  if(st.t_on_foot||st.t_eva||st.t_seated) tlmSplit($('#tlmLoco'), [
    {label:'On foot', value:s('t_on_foot'), color:'#4ade80'},
    {label:'EVA', value:s('t_eva'), color:'#b98bff'},
    {label:'Seated', value:s('t_seated'), color:'#42d0e6'}], 'on foot, EVA, seated');
  if(st.t_pilot||st.t_gunner||st.t_crew) tlmSplit($('#tlmCrew'), [
    {label:'Pilot', value:s('t_pilot'), color:'#42d0e6'},
    {label:'Gunner', value:s('t_gunner'), color:'#ff9147'},
    {label:'Crew', value:s('t_crew'), color:'#f4a92a'}], 'pilot, gunner, crew');
}

function secFlight(v){
  // per-session/per-hour rates only mean something where jumps were actually logged
  const jps = (v.qt_known!==false && v.sessions) ? (v.qt/v.sessions).toFixed(1) : null;
  const jph = (v.qt_known!==false && v.hours>0) ? (v.qt/v.hours).toFixed(1) : null;
  $('#content').innerHTML=metaLine(v)+
    group(1,'ship','Ships &amp; Hulls','What you flew — hulls, sizes and roles',
      kpiRow([
        [icon('ship'), v.ships_unique, 'Distinct ships', `types piloted`],
        [icon('flight'), fmt(v.ships_flown_total), 'Ship boardings', `sessions × ship`],
        [icon('space'), fmt(v.takeoffs_total||0), 'Take-offs', `flights recorded`],
        aboardTile(v),
        fleetTile(v.fleet_max),
      ])+
      cardHTML('Ship Size Mix','sessions by hull size','sizeChart')+
      `<div class="grid2" style="margin-top:16px">`+
      barsCard('Most-Flown Ships', v.ships_rank==='time' ? `hours aboard${v.ships_since?' since '+v.ships_since:''} · sessions · take-offs · seat · first / last` : 'sessions flown · take-offs · aboard · seat · first / last','shipBars')+
      barsCard('Roles Flown','sessions by ship role','roleBars')+`</div>`
    )+
    group(2,'satellite','Travel &amp; Navigation','Where you went — quantum travel and the systems you visited',
      kpiRow([
        qtTile(v),
        [icon('planet'), v.systems.length, 'Systems visited', `of 3 in the 'verse`],
        (jps!==null ? [icon('flight'), jps, 'Jumps / session', `average per play session`]
                    : [icon('flight'), 'N/A', 'Jumps / session', `no jump data`, 'na']),
        (jph!==null ? [icon('time'), jph, 'Jumps / hour', `travel intensity`]
                    : [icon('time'), 'N/A', 'Jumps / hour', `no jump data`, 'na']),
      ])+
      barsCard('Systems Visited','sessions with location activity there','sysBars')+
      noteFold(
        `Systems come from location names in the log. `+(tlmOn(v) ? `Fuel and distance aren't in the game log. Flight records come from telemetry.`
          : `Fuel and distance aren't logged. Turn on telemetry in <a class="clink" onclick="event.preventDefault();setOpen('telemetry')">Settings &gt; Telemetry</a> to record them.`),
        `Stanton, Pyro and Nyx are the only live systems. A session counts for one if any location there shows up. Refuelling is a server-side transaction. The client only logs an error with no amount.`+(tlmOn(v) ? ` Fuel used comes from telemetry. Refuel spend isn't recorded.` : ` Fuel used and refuel spend can't be shown.`)+` Fuel pods bought at a shop count under Economy as purchases.`)
    )+
    group(3,'planet','Where You\u2019ve Been','Jurisdictions, armistice zones and hangar requests from the HUD, plus the places you landed',
      (v.hud_known ? kpiRow([
        [icon('hall'), fmt(v.hangars||0), 'Hangars requested', 'ASOP hangar calls completed'],
        [icon('planet'), fmt(v.lz_visits||0), 'Landing-zone visits', 'armistice-zone stays, 10 min apart or more'],
        [icon('space'), fmt((v.juris||[]).length), 'Jurisdictions', 'whose space you entered'],
        (()=>{ const p=(v.juris||[]).filter(([k])=>/Ungoverned|Rough & Ready|People/.test(k)).reduce((a,[,s])=>a+s,0);
               return p ? [icon('warning'), fmt(p), 'Pyro sessions', 'entered Ungoverned / Rough & Ready / People\u2019s Alliance space'] : [icon('warning'), '0', 'Pyro sessions', 'no lawless space entered', 'na']; })(),
      ])+kpiRow([
        [icon('members'), fmt(v.crew_jumps_total||0), 'Jumps as crew', `quantum jumps under someone else’s hands`],
        (v.party&&v.party.hours ? [icon('orgs'), v.party.hours+'h', 'In a party', `${fmt(v.party.accepts)} invites accepted · ${fmt(v.party.sessions)} sessions`]
                                : [icon('orgs'), '0', 'In a party', `no invites accepted (time as host isn’t logged)`, 'na']),
        [icon('warning'), fmt(v.crimestat||0), 'CrimeStat rises', `times your rating went up`],
      ])+`<div class="grid2">`+barsCard('Jurisdictions Entered','sessions · total entries','jurisBars')+
      barsCard('Pilots You Flew With','sessions · jumps under their hands','crewBars')+`</div>`
      : `<div class="card"><div class="empty">The HUD notices these come from are only in the log from patch 4.5 onward.</div></div>`)+
      placesHTML(v)+
      noteFold(
        `From the HUD notices the game writes to the log, 4.5 onward.`,
        `A jurisdiction is who owns the space: UEE for open Stanton space, the four corporations for their planets, Ungoverned, Rough &amp; Ready and People\u2019s Alliance for Pyro, Klescher for prison. Armistice-zone notices fire at every hangar door, so entries within ten minutes count as one visit. The calibration notice names the pilot, so a jump someone else started is a crew jump. Party time runs from accepting an invite to leaving the group; a party you host leaves no trace.`))+
    tlmGroup(4,'pulse',tlmFlightCards(v))
  ;
  tlmFlightMount(v);
  const byTime = v.ships_rank==='time';
  const shipItems=(v.ships_top||[]).map(([n,c,first,last,to,aboard,seat])=>({label:n, full:n,
    value: byTime ? aboard : c, href:wikiURL(n),
    disp: byTime ? `${aboard} <span class="vv-u">h</span>` : `${fmt(c)} <span class="vv-u">sess</span>`,
    subHtml: byTime ? shipMetaHTML(to,first,last,0,seat,c) : shipMetaHTML(to,first,last,aboard,seat)}));
  hbars($('#shipBars'), shipItems, {art:'ship'});
  if(shipItems.length) mountHero('ship', shipItems[0].label, byTime?'Most time aboard':'Most-flown ship',
    shipItems[0].disp, shipItems[0].href);
  // the headline counts ships; the bar measures sessions by hull size (the caption says so)
  const sz=v.ship_size.map(([n,c])=>({label:n,value:c,color:SIZE_COLOR[n]||'#8aa0b8'}));
  splitbar($('#sizeChart'), sz, {big:fmt(v.ships_unique), small:'distinct ships · bar = sessions by hull size'});
  hbars($('#roleBars'), toItems(v.ship_role,'#5bd1e6'));
  hbars($('#sysBars'), toItems(v.systems,'#b98bff').map(d=>({...d, full:d.label+' System'})), {art:'place'});
  const jb=$('#jurisBars'); if(jb) hbars(jb, (v.juris||[]).map(([k,s,n])=>({label:k, value:s, disp:`${fmt(s)} <span class="vv-u">sess</span> · ${fmt(n)} entries`})));
  const pb=$('#placeBars'); if(pb) hbars(pb, ((v.places||{}).rows||[]).slice(0,15).map(([nm,sy,kd,n,first])=>({label:nm, value:n,
    disp:`${fmt(n)} <span class="vv-u">sess</span>`, title:`${sy} · ${kd.toLowerCase()}${first?' · first visit '+ddmm(first):''}`})), {art:'place'});
  const cw=$('#crewBars'); if(cw){ const rows=(v.crew_pilots||[]).map(([k,s,n])=>({label:k, value:s, disp:`${fmt(s)} <span class="vv-u">sess</span> · ${fmt(n)} jumps`, color:'#b98bff'}));
    if(rows.length) hbars(cw, rows); else cw.innerHTML='<div class="empty">Every jump here was your own.</div>'; }
}

// Out of air: suffocation and depressurization notices, merged into one episode per stretch.
function airHTML(v){
  const a=v.air;
  if(!a) return '';
  return `<div style="margin-top:16px">`+kpiRow([
      [icon('warning'), fmt(a.n), 'Out of air episodes', `in ${fmt(a.sessions)} ${a.sessions===1?'session':'sessions'}`],
      [icon('time'), loadSecs(a.secs), 'Time without air', `median ${loadSecs(a.median)}`],
      [icon('pulse'), loadSecs(a.longest[0]), 'Longest', a.longest[1]?ddmm(a.longest[1]):'—'],
      [icon('deaths'), fmt(a.nohelm), 'Helmet off', 'no helmet'],
    ])+noteFold(`Episodes under 2 s are left out.`)+`</div>`;
}
// Ship kills from <Vehicle Destroyed> lines (4.10.3 onward): your kills, crippled ships and losses.
function shipKillsHTML(v){
  const k=v.ship_kills;
  if(!k) return '';
  if(k.empty) return `<div class="card" style="margin-top:16px"><div class="empty">No ship kills in this scope.</div></div>`;
  const rw=x=>x.replace(/([a-z])([A-Z])/g,'$1 $2').toLowerCase();
  const lost=(k.lost||[]).map(r=>`<div class="row"><span>${esc(r.ship)}</span> <span class="sub" style="margin:0">${esc(rw(r.reason))}${r.killer?' · '+esc(r.killer):''}${r.date?' · '+ddmm(r.date):''}</span></div>`).join('');
  const why=(k.by_reason||[]).map(([r,n])=>`${fmt(n)} ${esc(rw(r))}`).join(', ')||'none';
  return `<div style="margin-top:16px">`+kpiRow([
      [icon('kills'), fmt(k.kills), 'Ships destroyed', why],
      [icon('damage'), fmt(k.crippled), 'Crippled', `not destroyed`],
      [icon('target'), fmt(k.player_ships), 'Player ships', `owned by other players`],
      (k.per10h!=null ? [icon('time'), fmt(k.per10h), 'Per 10 h', `over ${fmt(k.hours)} h logged`]
                      : [icon('time'), 'N/A', 'Per 10 h', `under 1 h logged`, 'na']),
    ])+
    barsCard('Ships You Destroyed','top 10 by name','shipKillBars')+
    (lost ? `<div class="card" style="margin-top:16px"><h3>Ships You Lost <span class="u">— latest ${fmt((k.lost||[]).length)}${k.lost_n>k.lost.length?' of '+fmt(k.lost_n):''}, newest first</span></h3>${lost}</div>` : '')+
    `</div>`;
}
function secCombat(v){
  const dc=v.death_causes;
  const guns=v.weapons_top.filter(w=>!w[2]), tools=v.weapons_top.filter(w=>w[2]);
  const lb=v.loot_boxes||{};
  const lootSub=['Small','Medium','Large','Other'].filter(k=>lb[k]).map(k=>fmt(lb[k])+' '+k[0]).join(' · ')||'crates & lockers';
  const info = callout(icon('satellite'),
    `Current-patch combat (${scopeLabel()}). The 2026 builds log your ship deaths. Ship kills are logged from 4.10.3. No K/D or damage. `+
    `On-foot deaths only show up as the gear you lost. `+
    `Loadout is ranked by how often you drew each weapon. Your old kills are under `+
    `<a class="clink" onclick="gotoSec('legacy')">Legacy Combat</a> →.`);
  $('#content').innerHTML=metaLine(v)+info+
    group(1,'ship','Ship Combat','Ship kills and losses from the client log',
      kpiRow([
        [icon('deaths'), v.deaths, 'Ship deaths', `ships you lost`],
        [icon('kills'), dc.collision, 'By collision', `flew into something`],
        [icon('damage'), dc.other, 'Destroyed / other', `shot down, hazards…`],
      ])+
      cardHTML('How Your Ship Was Lost','ship-destruction deaths only','causeChart')+
      `<div style="margin-top:16px">`+barsCard('Ships You Died in Most','deaths per ship','deathShips')+`</div>`+
      shipKillsHTML(v)
    )+
    group(2,'deaths','Gear Lost on Death','What was on your body when you died, on foot or in a ship',
      gearLostHTML(v))+
    group(3,'gun','FPS Combat','Your on-foot loadout — ranked by how often you drew each weapon',
      kpiRow([
        [icon('gun'), v.guns_distinct||guns.length, 'Guns carried', `distinct weapons`],
        (v.reloads_total
          ? [icon('reload'), fmt(v.reloads_total), 'Reloads', v.repools_total ? `magazine swaps · ${fmt(v.repools_total)} repools from ammo boxes` : `magazine swaps`]
          : [icon('reload'), 'N/A', 'Reloads', `not logged in this patch`, 'na']),
        [icon('tools'), v.tools_distinct||tools.length, 'Tools carried', `distinct utility`],
      ])+
      `<div class="grid2">`+
      barsCard('Favorite Guns','times drawn','gunBars')+
      barsCard('Tools & Utility','times drawn','toolBars')+`</div>`
    )+
    group(4,'medical','Injuries &amp; Treatment','What hurt you, and where you had it fixed',
      ((v.injuries_total||(v.medbed&&v.medbed.n)) ? kpiRow([
        [icon('warning'), fmt(v.injuries_total||0), 'Injuries', `HUD warnings, 4.4 onward`],
        [icon('damage'), fmt(v.injuries_severe||0), 'Severe or worse', `needed a proper bed`],
        [icon('medical'), fmt(v.medbed.n||0), 'Med-bed treatments', `surgeries that went through`],
        [icon('ship'), fmt(v.medbed.ship||0), 'In a ship’s medbay', `the rest in a hospital`],
      ])+`<div class="grid2">`+
      barsCard('Where It Hurt','injury warnings by body part','injBars')+
      barsCard('What the Bed Fixed','body parts treated','medBars')+`</div>`
      : `<div class="card"><div class="empty">No injuries or treatments in this scope. Injury warnings are in the log from 4.4; med-bed surgeries from every patch.</div></div>`)+
      airHTML(v)
    )+
    group(5,'cargo','Looting &amp; Inventory','What you hauled — client-side events, so this spans every patch',
      kpiRow([
        [icon('cargo'), fmt(v.containers_looted||0), 'Containers looted', lootSub],
        [icon('transfer'), fmt(v.transfers||0), 'Items transferred', `moved between inventories`],
        [icon('deaths'), fmt(v.corpse_loots||0), 'Corpse loots (approx.)', `gear stripped off NPC bodies`],
      ])
    )+
    tlmGroup(6,'warning',tlmCombatCards(v))+
    `${NOTE}`;
  tlmCombatMount(v);
  hbars($('#gunBars'), toItems(guns.map(w=>[w[0],w[1]]), null, true), {art:'gun'});
  hbars($('#toolBars'), toItems(tools.map(w=>[w[0],w[1]]), null, true).map(x=>({...x,tool:true})), {art:'item'});
  splitbar($('#causeChart'), [{label:'Collision',value:dc.collision,color:'#ff9147'},{label:'Destroyed / other',value:dc.other,color:'#ff5468'}], {big:v.deaths, small:'ship deaths'});
  hbars($('#deathShips'), toItems(v.death_ships,'#ff5468', true), {art:'ship'});
  const skb=$('#shipKillBars'); if(skb) hbars(skb, toItems((v.ship_kills||{}).top,'#4ade80', true), {art:'ship'});
  const ib=$('#injBars'); if(ib) hbars(ib, (v.injury_parts||[]).map(([k,n])=>({label:k, value:n, disp:fmt(n), color:'#ff9147'})));
  const mb=$('#medBars'); if(mb) hbars(mb, ((v.medbed||{}).parts||[]).map(([k,n])=>({label:k, value:n, disp:fmt(n), color:'#4ade80'})));
  const gl=v.gear_lost;
  const gc=$('#glCats'); if(gc&&gl) splitbar(gc, gl.cats.map(([k,n])=>({label:k, value:n, color:GEAR_COLOR[k]||'#8b9bb4'})),
    {big:fmt(gl.items), small:'items lost'});
  const gt=$('#glTop'); if(gt&&gl) hbars(gt, toItems(gl.top,'#ff5468', true), {art:'item'});
  // the first numbers on this page are ship deaths: they stay under Ship combat, not on a gun
  if(guns.length) mountHero('gun', guns[0][0], 'Most-drawn gun', `drawn ${fmt(guns[0][1])}×`, wikiURL(guns[0][0]), false);
}
const GEAR_COLOR={'Magazines & ammo':'#f4a92a','Grenades':'#ff9147','Medical':'#4ade80','Tools':'#b98bff',
  'Armor':'#42d0e6','Weapon attachments':'#6fbf7f','Weapons':'#ff5468'};
function gearLostHTML(v){
  const g=v.gear_lost;
  if(!g) return `<div class="card"><div class="empty">No gear lost to a death in this scope. `+
    `The game lists what was on your body about 30 seconds after you die.</div></div>`;
  return kpiRow([
      [icon('deaths'), fmt(g.n), 'Deaths with gear lost', 'on foot and in ships'],
      [icon('cargo'), fmt(g.items), 'Items lost', `${fmt(g.median)} per death, typically`],
      [icon('gun'), fmt(g.weapons), 'Guns lost', 'not counting magazines'],
      [icon('warning'), fmt(g.max), 'Most in one death', 'items on the body'],
    ])+
    callout(icon('satellite'),
      `About 30 seconds after you die, the game writes down everything on your body. That list is the only `+
      `trace an on-foot death leaves, so this counts deaths the ship-death figure above can't see. `+
      `Your body itself (head, hair, mobiGlas) is left out.`)+
    `<div class="grid2">`+
    cardHTML('What You Lose','items by kind','glCats')+
    barsCard('Lost Most Often','items, across every death','glTop')+`</div>`;
}

function renderCombat(v, L, o){
  const head=(o.prefix||'');
  if(!L || !L.has_data){
    $('#content').innerHTML=head+
      `<div class="card"><div class="empty" style="padding:24px 4px;font-size:14px;line-height:1.7">${o.empty}</div></div>`;
    if(o.after) o.after();
    return;
  }
  const sh=L.ship, fp=L.fps;
  $('#content').innerHTML=head+metaLine(v)+
    group(1,'ship','Ship Combat','Kills and losses while flying — from the era the log recorded them',
      kpiRow([
        [icon('target'), fmt(sh.kill_pvp), 'PvP ship kills', `players downed`],
        [icon('deaths'), fmt(sh.death_pvp), 'PvP ship deaths', `killed by players`],
        [icon('scales'), sh.pvp_kd, 'Ship PvP K/D', `ratio`],
        [icon('npc'), fmt(sh.kill_pve), 'PvE ship kills', `NPC ships`],
        [icon('ship'), fmt(L.veh_kills), 'Ships destroyed', `vehicles blown up`],
        [icon('kills'), fmt(L.ram_kills), 'Ram kills', `by collision`],
      ])+
      `<div class="grid2">`+
      barsCard('Deadliest Ship Weapons','kills dealt','lcWpnS')+
      barsCard('Ships You Rammed With','ram / collision kills','lcRam')+`</div>`
    )+
    group(2,'gun','FPS Combat','Kills and losses on foot',
      kpiRow([
        [icon('target'), fmt(fp.kill_pvp), 'PvP FPS kills', `players downed`],
        [icon('deaths'), fmt(fp.death_pvp), 'PvP FPS deaths', `killed by players`],
        [icon('scales'), fp.pvp_kd, 'FPS PvP K/D', `ratio`],
        [icon('npc'), fmt(fp.kill_pve), 'PvE FPS kills', `NPCs on foot`],
        [icon('warning'), fmt(L.suicide), 'Suicides', `self-inflicted`],
      ])+
      barsCard('Deadliest FPS Weapons','kills dealt','lcWpnF')
    )+
    group(3,'members','Rivals',o.rivalsTag,
      `<div class="grid2">`+
      barsCard('Players You Killed Most','PvP kills','lcKilled')+
      barsCard('Players Who Killed You Most','PvP deaths','lcBy')+`</div>`
    )+
    `<div class="note">${o.note}</div>`;
  hbars($('#lcWpnS'), toItems(L.top_weapons_ship, '#ff9147', true));
  hbars($('#lcRam'), toItems(L.top_ram_ships, '#ff5468', true));
  hbars($('#lcWpnF'), toItems(L.top_weapons_fps, '#42d0e6', true));
  hbars($('#lcKilled'), toItems(L.top_killed, '#4ade80', 'citizen'));
  hbars($('#lcBy'), toItems(L.top_killedby, '#ff5468', 'citizen'));
  if(o.after) o.after();
}

let legacyVenue='pu';
function _lgKills(L){ return L ? (L.ship.kills+L.fps.kills) : 0; }
function secLegacy(v){
  const lg=v.legacy||{}, pu=lg.pu, ac=lg.ac;
  const puHas=pu&&pu.has_data, acHas=ac&&ac.has_data;
  if(legacyVenue==='pu'&&!puHas&&acHas) legacyVenue='ac';
  if(legacyVenue==='ac'&&!acHas&&puHas) legacyVenue='pu';
  const pill=(k,label,L,has)=>`<button class="vpill ${legacyVenue===k?'on':''}" data-v="${k}" ${has?'':'disabled'}>`+
    `${label}<span class="vc">${has?fmt(_lgKills(L))+' kills':'no data'}</span></button>`;
  const anyData = puHas || acHas;
  const info = callout(icon('legacy'),
    `Real kills, deaths and K/D — but only from 4.3 and earlier; CIG stopped logging combat client-side in 4.4, which is why `+
    `<a class="clink" onclick="gotoSec('combat')">Combat</a> can only show ship deaths. The toggle keeps the `+
    `<b class="ct">Persistent Universe</b> apart from <b class="ct">Arena Commander</b>, where scores get lopsided by design.`);
  const prefix=`<div class="row-title">Legacy Combat <span class="tag">real PvP / PvE — pre-4.4 patches (4.3 &amp; below)</span></div>`+
    (anyData ? info : '')+
    `<div class="vtoggle">${pill('pu',icon('space')+' Persistent Universe',pu,puHas)}${pill('ac',icon('combat')+' Arena Commander',ac,acHas)}</div>`;
  const wire=()=>document.querySelectorAll('#content .vpill').forEach(b=>b.onclick=()=>{
    if(!b.disabled&&b.dataset.v!==legacyVenue){ legacyVenue=b.dataset.v; secLegacy(view()); tabify(); }});
  const opts = legacyVenue==='pu' ? {
      prefix, after:wire, rivalsTag:'open-world PvP · ship + on-foot',
      empty:`No <b>persistent-universe</b> combat for <b>${scopeLabel()}</b> — pick a pre-4.4 patch (4.3 or below) or Career.`,
      note:`Open-world combat only; Arena Commander is on the other toggle. Ship vs FPS is split by the killing blow. Nothing after 4.3 — CIG stopped logging combat client-side.`
    } : {
      prefix, after:wire, rivalsTag:'lobby PvP · ship + on-foot',
      empty:`No <b>Arena Commander</b> matches for <b>${scopeLabel()}</b> — pick a pre-4.4 patch (4.3 or below) or Career.`,
      note:`Arena Commander matches, kept out of your PU record. Scores here get lopsided by design — private matches, reward farming, feeding a friend.`
    };
  renderCombat(v, lg[legacyVenue], opts);
}

function secEconomy(v){
  const fleet = A().career.fleet_max;   // account-level (ASOP list), not per-patch
  const comm = v.commodity_spend||0;
  const K=kpiRow([
    [icon('spend'), auec(v.spend||0), 'aUEC spent', `on items${comm?' & cargo':''} this scope`],
    [icon('shop'), fmt(v.purchases), 'Purchases', `buy transactions`],
    [icon('hall'), (v.shops||[]).length, 'Stores used', `distinct shops`],
    fleetTile(fleet),
  ]);
  // Always rendered, even at zero. Hiding it when you bought no bulk cargo made the
  // page change shape between patches, which reads as missing data rather than "none".
  const commRow = group(2,'cargo','Cargo &amp; Commodities','Bulk trade goods, split from ordinary item purchases',
    kpiRow([
      (comm ? [icon('cargo'), auec(comm), 'Spent on cargo', `${fmt(v.commodity_buys||0)} commodity buys`]
            : [icon('cargo'), '0', 'Spent on cargo', `no bulk cargo bought in this scope`, 'na']),
      [icon('shop'), auec(v.item_spend||0), 'Spent on items', `ships, gear, gun mags…`],
    ]));
  $('#content').innerHTML=metaLine(v)+
    group(1,'spend','Spending','Where your aUEC went — every shop purchase your client sent',
      K+`<div class="grid2">`+barsCard('Top Items Bought','ranked by aUEC spent · qty shown','itemBars')+
      barsCard('What You Buy','purchases by item category','catBars')+`</div>`)+commRow+
    tlmGroup(3,'credits',tlmWallet(v))+
    noteFold(
      `Spend is real — the log carries the price of every purchase. `+(tlmOn(v) ? `Balance, earnings and sales aren't in the game log. Wallet is from telemetry.`
        : `Balance, earnings and sales aren't logged. Turn on telemetry in <a class="clink" onclick="event.preventDefault();setOpen('telemetry')">Settings &gt; Telemetry</a> to record them.`),
      `Purchases are grouped by item category rather than store; the shop codes in the log aren't reliable brand names. Fleet size is your ASOP list read at a terminal, so it includes ships bought with aUEC as well as pledges.`);
  const bought=(v.top_items||[]).map(([n,amt,q])=>({label:n, value:amt, disp:auec(amt)+' · ×'+fmt(q), href:wikiURL(n),
    ak: lart('ship', n) ? 'ship' : 'item'}));
  hbars($('#itemBars'), bought, {art:'item'});
  // the page opens on the biggest ship you bought; with none, on the top purchase
  const topShip=bought.find(d=>d.ak==='ship'), lead=topShip||bought[0];
  if(lead) mountHero(lead.ak, lead.label, topShip?'Biggest ship purchase':'Top purchase', lead.disp, lead.href);
  hbars($('#catBars'), (v.buy_cats||[]).map(([n,c])=>({label:n, value:c, disp:fmt(c)+' buys'})));
  tlmWalletMount(v);
}

// ---- Blueprints (4.7+) ----
// The game announces each blueprint you receive as a HUD notification, and that is the
// ONLY trace it leaves in the client log — there is no ownership list to reconcile
// against. Owned rows are the ones CSR has seen you receive. The Missing side comes from
// the SC-Wiki's extraction of the game data (DATA.bp_catalog, ~1,600 blueprints), so
// "missing" means "never seen received in your logs on this PC", not "confirmed absent".
// 20 to a page for the same reason the crash list pages: 1,600 rows in a scroll box is
// a haystack.
const BP_PAGE=20;
let bpPage=0, bpCat='all', bpQ='', bpMode='owned';
const bpSkin = n => (n||'').replace(/\s*"[^"]*"\s*/g,' ').replace(/\s+/g,' ').trim();   // 'Arclight "Midnight" Pistol' -> wiki page for the gun
function bpOwnedKeys(){
  // the all-time library of this account — Missing is judged against everything you
  // own, even while a patch scope narrows the Owned list to what arrived then
  const s=new Set(); ((A().career||{}).blueprints||[]).forEach(r=>{ if(r[6]) s.add(r[6]); else s.add('n:'+r[0].toLowerCase()); }); return s;
}
function bpMissingRows(){
  const cat=DATA.bp_catalog; if(!cat) return [];
  const own=bpOwnedKeys();
  // same shape as an owned row: [name, cat, kind, first, recv, sess, key, alias] + [default, missions]
  return cat.rows.filter(r=>!own.has(r[0]) && !own.has('n:'+r[1].toLowerCase()))
    .map(r=>[r[1], r[3], r[4], null, 0, 0, r[0], '', r[5], r[6]])
    .sort((a,b)=>a[1]===b[1]? a[0].localeCompare(b[0]) : a[1].localeCompare(b[1]));
}
function bpBase(v){ return bpMode==='missing' ? bpMissingRows() : (v.blueprints||[]); }
function bpRows(v){
  let rows=bpBase(v);
  if(bpCat!=='all') rows=rows.filter(r=>r[1]===bpCat);
  if(bpQ){ const q=bpQ.toLowerCase(); rows=rows.filter(r=>r[0].toLowerCase().includes(q)||(r[2]||'').toLowerCase().includes(q)||r[1].toLowerCase().includes(q)||(r[7]||'').toLowerCase().includes(q)); }
  return rows;
}
function bpListHTML(v){
  const rows=bpRows(v), base=bpBase(v);
  if(!rows.length){
    const msg = !base.length ? (bpMode==='missing' ? 'Nothing missing — or no catalogue to compare against.' : 'No blueprints received in this scope.') : 'Nothing matches that filter.';
    return `<div class="tline"><div class="tev"><span class="tw" style="color:var(--dim)">${msg}</span></div></div>`;
  }
  const pages=Math.ceil(rows.length/BP_PAGE); bpPage=Math.min(bpPage,pages-1);
  const slice=rows.slice(bpPage*BP_PAGE,(bpPage+1)*BP_PAGE);
  const pad=Array.from({length:Math.max(0,BP_PAGE-slice.length)},
    ()=>`<div class="tev ghost"><span class="td">&nbsp;</span><span class="tw">&nbsp;</span></div>`).join('');
  const body=slice.map(r=>{
    const [n,cat,kind,first,recv,sess,key,alias,dflt,missions]=r;
    const nm=link(wikiURL(bpSkin(n)),esc(n),'lk');
    const aka=alias?`<span class="bpk" title="as your UI showed it">shown as ${esc(alias)}</span>`:'';
    const plan=(DATA.missions&&key)?` <a class="bppl" data-bpplan="${esc(key)}" title="which missions drop it, and what they need">plan</a>`:'';
    if(bpMode==='missing'){
      const how = dflt ? 'known from the start' : (missions ? `${missions} unlocking mission${missions===1?'':'s'}` : 'no mission source listed');
      return `<div class="tev"><span class="td" style="color:var(--dim)">missing</span>`+
        `<span class="tw">${nm}${kind?`<span class="bpk">${esc(kind)}</span>`:''}${plan}</span>`+
        `<span class="tv">${esc(cat)} <span class="bph">· ${how}</span></span></div>`;
    }
    return `<div class="tev"><span class="td">${first?ddmm(first):'—'}</span>`+
      `<span class="tw">${nm}${kind?`<span class="bpk">${esc(kind)}</span>`:''}${aka}${plan}</span>`+
      `<span class="tv">${esc(cat)}${recv>1?` <span class="bpx" title="received ${recv} times across ${sess} session${sess===1?'':'s'}">×${recv}</span>`:''}</span></div>`;
  }).join('');
  const nav=pages>1?`<div class="pager"><button class="foot-link" data-bpg="${bpPage-1}" ${bpPage?'':'disabled'}>← ${bpMode==='missing'?'Back':'Newer'}</button>`+
    `<span class="pgi">${bpPage*BP_PAGE+1}–${bpPage*BP_PAGE+slice.length} of ${fmt(rows.length)}</span>`+
    `<button class="foot-link" data-bpg="${bpPage+1}" ${bpPage<pages-1?'':'disabled'}>${bpMode==='missing'?'Next':'Older'} →</button></div>`:'';
  return `<div class="tline">${body}${pad}</div>${nav}`;
}
// ---- the collection board ----
// A collector's question is not "how far along is Armour" but "which set am I one
// piece from finishing" — so armour is shown as sets with a square per slot, ship
// weapons as size ladders (one family per row, S1..S6), and components as a type × size
// grid. Sets and families come from the catalogue (DATA.bp_catalog.sets / .fams); the
// page only decides which squares are filled. Singles are not sets and stay in the list.
let bpSetTab='partial', bpSetAll=false, bpFamAll=false;
let bpLead=null;
const BPB={comp:{tab:'all',all:false}, fps:{tab:'all',all:false}, gear:{tab:'all',all:false}, arm:{tab:'all',all:false}};
// the collection's five pages and the catalogue categories on each
const BP_GROUPS=[['armour','Armour',['Armor','Flight suits']], ['comp','Ship Components',['Ship components']],
  ['sw','Ship Weapons',['Ship weapons']], ['fps','FPS Weapons',['FPS weapons']],
  ['gear','Magazines & Gear',['Magazines & batteries','Mining & salvage','Clothing','Flair & decor']]];
const BP_GROUP_IC={armour:'helmet', comp:'system', sw:'target', fps:'gun', gear:'mag'};
function bpGroupOf(cat){ const g=BP_GROUPS.find(x=>x[2].includes(cat)); return g?g[0]:'gear'; }
// which Blueprints page is open, kept in this browser
const BPV=(()=>{ let o={}; try{ o=JSON.parse(localStorage.getItem('csr_bp_view')||'{}')||{}; }catch(e){}
  return {page:o.page||'overview', grp:o.grp||'comp', view:o.view||'rows'}; })();
function bpSaveView(){ try{ localStorage.setItem('csr_bp_view', JSON.stringify(BPV)); }catch(e){} }
const BPA={cat:'Ship components', mode:'all', q:'', page:0};
const BP_CLASSES=['Military','Civilian','Industrial','Stealth','Competition',''];
const BP_CLS_SHORT={Military:'MIL', Civilian:'CIV', Industrial:'IND', Stealth:'STL', Competition:'CMP', '':'Other'};
const BP_CATS=['Armor','Ship components','FPS weapons','Ship weapons','Flight suits','Magazines & batteries','Mining & salvage','Clothing','Flair & decor'];
// when each blueprint first arrived, by catalogue key and by name
// The SC-Wiki records two sources for a blueprint: given by default, or the missions that
// drop it. With neither, it may come from an event (the XenoThreat batch did) or not be
// obtainable yet.
function bpNoSource(r){ return !!r && !r[5] && !(r[6] || (r[7]||[]).length); }
const BP_NOSRC_TIP=' \u00b7 no known source: no mission drops it';
function bpRecv(){ const m={}; ((A().career||{}).blueprints||[]).forEach(r=>{ if(r[6]) m[r[6]]=r[3]; m['n:'+r[0].toLowerCase()]=r[3]; }); return m; }
// ---- the planner ----
// A blueprint drops from missions; a mission needs a standing with a faction; a
// standing is reputation, which the game never writes to the log. So the planner shows
// the gate from the SC-Wiki's mission data and, against it, the reputation your
// MATCHED completions alone would have earned — a floor, never your standing.
const MIS_F = {DBG:0, TITLE:1, FAC:2, RANK:3, STAND:4, THR:5, REP:6, GAINS:7, HASBP:8, SYS:9, URL:10};
function bpFloorOf(fac){ const r=((A().career||{}).rep_floor||[]).find(x=>x[0]===fac); return r ? r[1] : 0; }
function bpRankAt(fac, rep){ const lad=((DATA.missions||{}).factions||{})[fac]; if(!lad) return ''; let now=''; (lad.l||[]).forEach(([n,t])=>{ if(rep>=t) now=n; }); return now; }
// ---- a blueprint's pathway: every mission that drops it, open ones first, then the
// smallest rep gap. Shared by the planner, Find a blueprint and Pinned.
function bpOwnedRow(row){ const own=bpOwnedKeys(); return own.has(row[0])||own.has('n:'+row[1].toLowerCase()); }
function bpPaths(row){
  const M=DATA.missions; if(!M) return [];
  return (row[7]||[]).map(([mi,ch])=>{
    if(typeof mi!=='number') return {retired:true, title:String(mi), ch:ch||0, open:false, gap:Infinity};
    const m=M.rows[mi], fac=m[MIS_F.FAC], thr=m[MIS_F.THR]||0, floor=fac?bpFloorOf(fac):0, open=!fac||!thr||floor>=thr;
    return {mi, m, fac, thr, floor, ch:ch||0, open, gap:open?0:thr-floor, title:m[MIS_F.TITLE]}; })
    .sort((a,b)=>(b.open-a.open)||(a.gap-b.gap)||(b.ch-a.ch)||String(a.title).localeCompare(String(b.title)));
}
const bpChance=ch=>ch>=1?'guaranteed':ch>0?Math.round(ch*100)+'% drop':'';
// one line: where to go next for it
function bpBestHTML(row){
  if(row[5]) return `<span class="bpst ok">default</span> available from the start`;
  const ps=bpPaths(row), live=ps.filter(p=>!p.retired);
  if(!ps.length) return `<span class="bpst ns">no known source</span> no mission drops it`;
  if(!live.length) return `<span class="bpst ns">retired</span> only from missions the wiki no longer lists`;
  const p=live[0], ch=bpChance(p.ch), more=live.length>1?` \u00b7 +${live.length-1} more`:'';
  return p.open ? `<span class="bpst ok">open now</span> ${esc(p.title)}${ch?' \u00b7 '+ch:''}${more}`
                : `<span class="bpst no">${fmt(p.gap)} rep to go</span> ${esc(p.title)} \u00b7 ${esc(p.fac)}${more}`;
}
// the drawer's body: who it is, owned or not, then every mission that drops it grouped by
// faction, the faction's standing once at the top of its group
function bpPathHTML(row){
  const owned=bpOwnedRow(row), recv=bpRecv(), d=recv[row[0]]||recv['n:'+row[1].toLowerCase()];
  const matched=(A().career||{}).contracts_matched||{}, meta=((DATA.bp_catalog||{}).meta||{})[row[0]]||[];
  const spec=[row[3], row[4], meta[0]&&meta[0]+(meta[1]?' grade '+meta[1]:''), meta[2]].filter(Boolean).map(esc).join(' \u00b7 ');
  const state = owned ? ['ok', `In your library${d?' since '+ddmm(d):''}`] : row[5] ? ['ok','Known from the start']
    : bpNoSource(row) ? ['ns','Missing \u00b7 no known source'] : ['no','Missing'];
  const head=`<div class="dr-id"><div class="dr-nm">${link(wikiURL(bpSkin(row[1])),esc(row[1]),'')}</div>`+
    (spec?`<div class="dr-sp">${spec}</div>`:'')+
    `<div class="dr-row"><span class="dr-state ${state[0]}">${state[1]}</span>${bpPinBtn(row[0], true)}</div></div>`;
  const ps=bpPaths(row);
  if(!ps.length) return head+`<div class="dr-empty">${row[5] ? 'Available by default. No mission needed.'
    : 'No mission drops this. It may come from an event (your XenoThreat rewards did) or not be obtainable yet.'}</div>`;
  // missions the wiki no longer lists are folded away: they can't be run
  const live=ps.filter(p=>!p.retired), gone=ps.filter(p=>p.retired);
  const goneH=gone.length?`<details class="bpret"><summary>${fmt(gone.length)} retired or unknown mission${gone.length===1?'':'s'}</summary><div class="dr-gone">`+
    gone.map(p=>`<div class="dr-g"><span>${esc(p.title)}</span><em>${bpChance(p.ch)}</em></div>`).join('')+`</div></details>`:'';
  if(!live.length) return head+`<div class="dr-empty">No mission running now drops this.</div>`+goneH;
  const nOpen=live.filter(p=>p.open).length, allG=live.every(p=>p.ch>=1);
  const sum=`<div class="dr-sum"><span><b>${fmt(live.length)}</b> mission${live.length===1?'':'s'} drop${live.length===1?'s':''} it${allG?`, ${live.length===1?'':'all '}guaranteed`:''}</span>`+
    (nOpen?`<span class="ok">${fmt(nOpen)} open to you</span>`:`<span class="no">none open to you yet</span>`)+`</div>`;
  // one group per faction, in path order: the faction with something open comes first
  const groups=[], at={};
  live.forEach(p=>{ const k=p.fac||''; if(!(k in at)){ at[k]=groups.length; groups.push({fac:k, ps:[]}); } groups[at[k]].ps.push(p); });
  const body=groups.map(g=>{
    const floor=g.fac?bpFloorOf(g.fac):0, rank=g.fac?bpRankAt(g.fac,floor):'';
    const fh=`<div class="dr-fh"><b>${esc(g.fac||'No faction')}</b>`+
      (g.fac?`<span title="Rep from your matched completions since 4.8">you: ${rank?esc(rank)+' \u00b7 ':''}${fmt(floor)} rep</span>`:'')+`</div>`;
    return `<div class="dr-fac">`+fh+g.ps.map(p=>{
      const m=p.m, done=matched[String(p.mi)]||0, stand=m[MIS_F.STAND], ch=bpChance(p.ch);
      const nm=m[MIS_F.URL]?link(m[MIS_F.URL],esc(m[MIS_F.TITLE]),''):`<span>${esc(m[MIS_F.TITLE])}</span>`;
      const st=p.open?`<span class="dr-st ok">Open</span>`:`<span class="dr-st no">${fmt(p.gap)} rep to go</span>`;
      const bits=[ch&&!allG?`<span class="${p.ch>=1?'g1':'gp'}">${ch}</span>`:'', m[MIS_F.REP]?`+${fmt(m[MIS_F.REP])} rep`:'',
        !p.open&&stand?`needs ${esc(stand)} (${fmt(p.thr)})`:'', done?`done \u00d7${fmt(done)}`:''].filter(Boolean).join('<i>\u00b7</i>');
      return `<div class="dr-m"><div class="dr-m1">${nm}${st}</div>${bits?`<div class="dr-m2">${bits}</div>`:''}</div>`; }).join('')+`</div>`; }).join('');
  return head+sum+body+goneH;
}
// ---- pinned blueprints: kept in CSR's data folder, per account, like your main account
const BP_PIN_KEY='csr_bp_pins';
function bpPinMap(){ return prefGet('pins', BP_PIN_KEY); }
function bpPins(){ return bpPinMap()[currentAccount]||[]; }
function bpTogglePin(k){
  const m=bpPinMap(), l=(m[currentAccount]||[]).filter(x=>x!==k);
  if(l.length===(m[currentAccount]||[]).length) l.unshift(k);
  m[currentAccount]=l; prefSet('pins', BP_PIN_KEY, m);
}
// a labelled button everywhere: small in lists and on cards, full size where a blueprint is opened
const bpPinFace=on=>on?'\u2605 Pinned':'\u2606 Pin';
function bpPinBtn(k, big){ const on=bpPins().includes(k);
  return `<button type="button" class="bpin lbl${big?'':' sm'} ${on?'on':''}" data-bppin="${esc(k)}" aria-pressed="${on}" title="${on?'Unpin':'Pin it to track it'}">${bpPinFace(on)}</button>`; }
// pinned and still to get
function bpPinTodo(){ const cat=DATA.bp_catalog; if(!cat) return 0; const by={}; cat.rows.forEach(r=>{ by[r[0]]=r; });
  return bpPins().map(k=>by[k]).filter(r=>r&&!bpOwnedRow(r)).length; }
function bpPinsChanged(){
  document.querySelectorAll('#content [data-bppin], #bpDrawer [data-bppin]').forEach(x=>{ const on=bpPins().includes(x.dataset.bppin);
    x.classList.toggle('on',on); x.textContent=bpPinFace(on); x.setAttribute('aria-pressed',on); x.title=on?'Unpin':'Pin it to track it'; });
  const pc=$('#bpPinned'); if(pc) pc.innerHTML=bpPinnedHTML();
  const tp=$('#bptPin');
  if(tp){ const n=bpPins().length?fmt(bpPinTodo()):''; let b=tp.querySelector('b');
    if(n && !b){ b=document.createElement('b'); tp.append(b); }
    if(b){ if(n) b.textContent=n; else b.remove(); } }
  renderPinMenu();
}
// the top-bar pin menu: every pin with its next step, from any page. The badge counts
// the ones still to get.
function renderPinMenu(){
  const w=$('#pinWrap'), cat=DATA.bp_catalog; if(!w) return;
  w.style.display=cat?'':'none'; if(!cat) return;
  const by={}; cat.rows.forEach(r=>{ by[r[0]]=r; });
  const rows=bpPins().map(k=>by[k]).filter(Boolean), todo=rows.filter(r=>!bpOwnedRow(r)), got=rows.filter(bpOwnedRow);
  const b=$('#pinBadge'); if(b){ b.textContent=todo.length; b.classList.toggle('on', todo.length>0); }
  w.classList.toggle('has', todo.length>0);
  const l=$('#pinList'); if(!l) return;
  if(!rows.length){ l.innerHTML=`<div class="pm-empty">Nothing pinned. Pin a blueprint on the Blueprints page and it shows here with its next step.</div>`; return; }
  const recv=bpRecv();
  l.innerHTML=todo.concat(got).map(r=>{ const o=bpOwnedRow(r), d=recv[r[0]]||recv['n:'+r[1].toLowerCase()];
    const st=o?['ok','OWNED']:r[5]?['ok','DEFAULT']:bpNoSource(r)?['ns','MISSING']:['no','MISSING'];
    return `<div class="pm-it${o?' own':''}" data-pmopen="${esc(r[0])}" title="Show every mission that drops it">`+
      `<span class="bph-s ${st[0]}">${st[1]}</span><div class="pm-tx"><b>${esc(r[1])}</b><span>${o?`received ${d?ddmm(d):''}`:bpBestHTML(r)}</span></div>`+
      `<button type="button" class="bpin lbl sm on" data-pmun="${esc(r[0])}" title="Unpin">\u2605 Pinned</button></div>`; }).join('');
}
function pinMenu(on){
  const m=$('#pinMenu'), b=$('#pinBtn'); if(!m) return;
  m.classList.toggle('on', !!on); if(b) b.setAttribute('aria-expanded', on?'true':'false');
  if(on){ renderPinMenu(); if(typeof openScope==='function') openScope(false); if(typeof bellMenu==='function') bellMenu(false); if(typeof statusMenu==='function') statusMenu(false); }
}
// the drawer: any blueprint, opened in place from any page. Picture, status, pin and every
// mission that drops it. Esc, the close button or a click outside closes it.
let bpDrKey='';
function bpDrawer(k){
  let d=$('#bpDrawer');
  if(!k){ if(d) d.classList.remove('on'); bpDrKey=''; return; }
  const cat=DATA.bp_catalog, r=cat&&cat.rows.find(x=>x[0]===k); if(!r) return;
  if(!d){ d=document.createElement('aside'); d.id='bpDrawer'; d.className='bpdr'; d.setAttribute('role','dialog');
    document.body.append(d);
    d.addEventListener('click', e=>{
      if(e.target.closest('[data-bpdrx]')){ bpDrawer(null); return; }
      const pin=e.target.closest('[data-bppin]'); if(pin){ e.preventDefault(); bpTogglePin(pin.dataset.bppin); bpPinsChanged(); } }); }
  const was=bpDrKey; bpDrKey=k;
  const im=(cat.img||{})[k];
  d.setAttribute('aria-label', r[1]);
  d.innerHTML=`<div class="dr-h"><span class="dr-eb">Blueprint</span><button type="button" class="dr-x" data-bpdrx title="Close">Esc \u2715</button></div>`+
    (im?`<div class="dr-pic">${ICON.blueprints}${artImg(artUrls(im,1), true)}</div>`:'')+bpPathHTML(r);
  d.classList.add('on'); if(was!==k) d.scrollTop=0;
}
// redraw an open drawer after a refresh or an account switch
function bpDrawerRefresh(){ const d=$('#bpDrawer'); if(bpDrKey && d && d.classList.contains('on')) bpDrawer(bpDrKey); }
document.addEventListener('keydown', e=>{ if(e.key==='Escape' && bpDrKey) bpDrawer(null); });
document.addEventListener('click', e=>{ if(!bpDrKey || !e.target.isConnected) return;
  if(e.target.closest('#bpDrawer,[data-bpplan],[data-pmopen],.pinwrap')) return; bpDrawer(null); });
// a result or a pinned blueprint: owned or not at a glance, the next step, the full path on open
function bpHitRow(row){
  const o=bpOwnedRow(row), recv=bpRecv(), d=recv[row[0]]||recv['n:'+row[1].toLowerCase()];
  const st=o?['ok','OWNED']:row[5]?['ok','DEFAULT']:bpNoSource(row)?['ns','MISSING']:['no','MISSING'];
  return `<div class="bphit${o?' own':''}"><div class="bph-r" data-bpplan="${esc(row[0])}" title="Show every mission that drops it">`+
    `<span class="bph-s ${st[0]}">${st[1]}</span>`+
    `<span class="bph-n"><b>${esc(row[1])}</b><span class="bpk">${esc(row[3])}${row[4]?' \u00b7 '+esc(row[4]):''}</span></span>`+
    `<span class="bph-p">${o?`received ${d?ddmm(d):''}`:bpBestHTML(row)}</span>${bpPinBtn(row[0])}<span class="bph-c" aria-hidden="true"></span></div></div>`;
}
let bpFindQ='';
function bpFindHTML(){
  return `<h3>Find a Blueprint <span class="u">\u2014 do you have it, and where it drops</span></h3>`+
    `<div class="bpbar"><input class="bpq" id="bpFindQ" type="search" placeholder="Name, maker, class or grade\u2026" value="${esc(bpFindQ)}" spellcheck="false" autocomplete="off"></div>`+
    `<div id="bpFindOut">${bpFindList()}</div>`;
}
function bpFindList(){
  const cat=DATA.bp_catalog, q=bpFindQ.trim().toLowerCase();
  if(!q) return `<div class="empty">Type a name, maker, class or grade. Each result says owned or missing and where to get it. Click one for every mission that drops it.</div>`;
  const meta=cat.meta||{}, alias={};
  ((A().career||{}).blueprints||[]).forEach(b=>{ if(b[6]&&b[7]) alias[b[6]]=b[7]; });
  const words=q.split(/\s+/).filter(Boolean);
  const hits=cat.rows.map(r=>{ const hay=[r[1],r[3],r[4],...(meta[r[0]]||[]),alias[r[0]]||''].join(' ').toLowerCase();
      if(!words.every(w=>hay.includes(w))) return null;
      const n=r[1].toLowerCase(); return [n===q?0:n.startsWith(q)?1:n.includes(q)?2:3, r]; })
    .filter(Boolean).sort((a,b)=>a[0]-b[0]||a[1][1].localeCompare(b[1][1]));
  if(!hits.length) return `<div class="empty">Nothing in the catalogue matches that.</div>`;
  return hits.slice(0,15).map(([,r])=>bpHitRow(r)).join('')+
    (hits.length>15?`<div class="bph" style="margin-top:8px">${fmt(hits.length-15)} more. Add a word to narrow it.</div>`:'');
}
function bpPinnedHTML(){
  const cat=DATA.bp_catalog, by={}; cat.rows.forEach(r=>{ by[r[0]]=r; });
  const rows=bpPins().map(k=>by[k]).filter(Boolean), todo=rows.filter(r=>!bpOwnedRow(r)), got=rows.filter(bpOwnedRow);
  const h=`<h3>Pinned <span class="u">\u2014 ${rows.length?`${fmt(todo.length)} to get \u00b7 ${fmt(got.length)} got`:'what you\u2019re going after'}</span></h3>`;
  if(!rows.length) return h+`<div class="empty">Pin a blueprint from Find, the collection or its missions. It stays here with its next step until it\u2019s in your library.</div>`;
  return h+todo.concat(got).map(r=>bpHitRow(r)).join('');
}
function bpFloorsHTML(){
  const rows=(A().career||{}).rep_floor||[];
  if(!rows.length) return `<div class="empty">No contract completed since 4.8 matched a mission the SC-Wiki lists.</div>`;
  return `<div class="tline">`+rows.slice(0,14).map(([fac,rep,done,now,nxt,togo])=>
    `<div class="tev"><span class="td">${fmt(rep)} <span class="bph">rep</span></span>`+
    `<span class="tw">${esc(fac)}<span class="bpk">${now?esc(now):'no rank yet'}${nxt?` · ${fmt(togo)} to ${esc(nxt)}`:''}</span></span>`+
    `<span class="tv"><span class="bph">${fmt(done)} completed</span></span></div>`).join('')+`</div>`;
}
const BP_SLOTS={'Armor':['Helmet','Core','Arms','Legs','Backpack'], 'Flight suits':['Helmet','Suit']};
function bpBoardHTML(catalog){
  const own=bpOwnedKeys(); const has=(k,n)=>own.has(k)||own.has('n:'+(n||'').toLowerCase());
  // --- armour sets
  const RK={}; catalog.rows.forEach(r=>{ RK[r[0]]=r; });
  const ns=k=>bpNoSource(RK[k]);
  const sets=(catalog.sets||[]).map(s=>{ const pcs=s[3].map(p=>({si:p[0],key:p[1],n:p[2],on:has(p[1],p[2])}));
    const o=pcs.filter(p=>p.on).length; return {name:s[0],cat:s[1],w:s[2],pcs,o,t:pcs.length}; });
  const B={partial:sets.filter(s=>s.o&&s.o<s.t), complete:sets.filter(s=>s.o===s.t), untouched:sets.filter(s=>!s.o)};
  B.partial.sort((a,b)=>(a.t-a.o)-(b.t-b.o)||b.o-a.o||a.name.localeCompare(b.name));
  B.complete.sort((a,b)=>b.t-a.t||a.name.localeCompare(b.name));
  B.untouched.sort((a,b)=>b.t-a.t||a.name.localeCompare(b.name));
  if(!B[bpSetTab].length) bpSetTab=B.partial.length?'partial':B.complete.length?'complete':'untouched';
  bpLead = B.partial[0] || B.complete[0] || null;      // the page's hero: your closest set
  const tabs=[['partial','Started'],['complete','Complete'],['untouched','Untouched']].map(([k,l])=>
    `<button class="vpill sm ${bpSetTab===k?'on':''}" data-bpst="${k}">${l} <span class="vc">${fmt(B[k].length)}</span></button>`).join('');
  const LIM=24, list=B[bpSetTab], shown=bpSetAll?list:list.slice(0,LIM);
  const setRow=s=>{ const labels=BP_SLOTS[s.cat]||[];
    const sq=labels.map((L,i)=>{ const p=s.pcs.filter(x=>x.si===i);
      if(!p.length) return `<i class="bsq na" title="no ${L.toLowerCase()} in the catalogue for this set"></i>`;
      return p.map(x=>{ const n=!x.on&&ns(x.key);
        return `<i class="bsq ${x.on?'on':''}${n?' ns':''}" data-bpplan="${esc(x.key)}" title="${esc(x.n)} — ${x.on?'owned':'missing'}${n?BP_NOSRC_TIP:' · click for its missions'}">${L[0]}</i>`; }).join(''); }).join('');
    const togo=s.pcs.filter(p=>!p.on).map(p=>labels[p.si]||'').filter(Boolean);
    const tail= s.o===s.t ? `<span class="bsgo done">complete</span>`
      : s.o ? `<span class="bsgo" title="${esc(togo.join(', '))}">${esc(togo.join(', '))} to go</span>`
      : `<span class="bsgo dim">${s.t} pieces</span>`;
    const sub=[s.w, s.cat==='Flight suits'?'Flight suit':''].filter(Boolean).join(' · ');
    return `<div class="bset"><span class="bsn bxa">${artBox('bp', s.name, 0, 'bxth')}<span>${esc(s.name)}${sub?`<span class="bpk">${esc(sub)}</span>`:''}</span></span>`+
      `<span class="bsl">${sq}</span><span class="bsc">${s.o}<span class="u">/${s.t}</span></span>${tail}</div>`; };
  const more=list.length>LIM?`<button class="foot-link" data-bpsa="1">${bpSetAll?'Show fewer':`Show all ${fmt(list.length)}`}</button>`:'';
  const setsCard=`<div class="card"><h3>Armour Sets <span class="u">— ${fmt(B.complete.length)} complete · ${fmt(B.partial.length)} started · ${fmt(B.untouched.length)} untouched</span></h3>`+
    `<div class="bpbar">${tabs}</div><div class="bsets">${shown.map(setRow).join('')||'<div class="empty">Nothing here.</div>'}${more}</div></div>`;
  // --- ship-weapon size ladders
  const fams=(catalog.fams||[]).map(f=>{ const sz=f[2].map(p=>({s:p[0],key:p[1],n:p[2],on:has(p[1],p[2])}));
    return {name:f[0],kind:f[1],sz,o:sz.filter(p=>p.on).length,t:sz.length}; });
  const ladders=fams.filter(f=>f.t>1), singles=fams.filter(f=>f.t===1);
  const maxS=Math.max(1,...ladders.flatMap(f=>f.sz.map(p=>p.s)));
  ladders.sort((a,b)=>(b.o/b.t)-(a.o/a.t)||b.o-a.o||b.t-a.t||a.name.localeCompare(b.name));
  const started=ladders.filter(f=>f.o), rest=ladders.filter(f=>!f.o);
  const lad=f=>{ const dots=Array.from({length:maxS},(_,i)=>i+1).map(s=>{ const p=f.sz.find(x=>x.s===s);
      if(!p) return `<i class="bdot na"></i>`;
      const n=!p.on&&ns(p.key);
      return `<i class="bdot ${p.on?'on':''}${n?' ns':''}" data-bpplan="${esc(p.key)}" title="${esc(p.n)} — ${p.on?'owned':'missing'}${n?BP_NOSRC_TIP:' · click for its missions'}">${s}</i>`; }).join('');
    return `<div class="blad"><span class="bsn bxa">${artBox('bp', f.name, 0, 'bxth')}<span>${esc(f.name)}<span class="bpk">${esc(f.kind)}</span></span></span><span class="bsl">${dots}</span><span class="bsc">${f.o}<span class="u">/${f.t}</span></span></div>`; };
  const restH=rest.length?(bpFamAll?rest.map(lad).join(''):'')+`<button class="foot-link" data-bpfa="1">${bpFamAll?'Hide':'Show'} the ${fmt(rest.length)} you haven\u2019t started</button>`:'';
  // --- every other blueprint, in the same row style as the armour sets
  const meta=r=>(catalog.meta||{})[r[0]]||[], typeOf=r=>(r[4]||'').split(' \u00b7 ')[0];
  const sizeOf=r=>{ const m=(r[4]||'').match(/\bS(\d+)\b/); return m?+m[1]:null; };
  const recv=bpRecv(), cut=Date.now()-30*864e5;
  const byCatAll={}; catalog.rows.forEach(r=>(byCatAll[r[3]]=byCatAll[r[3]]||[]).push(r));
  const on=r=>has(r[0],r[1]), fresh=r=>{ const d=recv[r[0]]||recv['n:'+r[1].toLowerCase()]; return d && Date.parse(d)>=cut; };
  const sq=(r,label)=>{ const m=meta(r), o=on(r);
    const t=[r[1], m[0]&&m[0]+(m[1]?' grade '+m[1]:''), m[2]].filter(Boolean).join(' \u00b7 ')+(o?' \u2014 owned':' \u2014 missing');
    const n=!o&&bpNoSource(r);
    return `<i class="bsq ${o?(fresh(r)?'on new':'on'):''}${n?' ns':''}" data-bpplan="${esc(r[0])}" title="${esc(t)}${n?BP_NOSRC_TIP:' \u00b7 click for its missions'}">${esc(label||'')}</i>`; };
  const pic=rs=>{ const img=catalog.img||{}, r=rs.find(x=>on(x)&&img[x[0]])||rs.find(x=>img[x[0]]);
    return `<span class="bxth ph">${ICON.blueprints}${r?artImg(artUrls(img[r[0]],0)):''}</span>`; };
  const status=rs=>{ const o=rs.filter(on).length; return o===rs.length?'complete':o?'partial':'untouched'; };
  const row=(name,sub,rs,squares)=>{ const o=rs.filter(on).length, t=rs.length;
    const tail = o===t ? `<span class="bsgo done">complete</span>` : o ? `<span class="bsgo">${t-o} to go</span>` : `<span class="bsgo dim">${t} to find</span>`;
    return {st:status(rs), o, html:`<div class="bset"><span class="bsn bxa">${pic(rs)}<span>${esc(name)}${sub?`<span class="bpk">${esc(sub)}</span>`:''}</span></span>`+
      `<span class="bsl">${squares}</span><span class="bsc">${o}<span class="u">/${t}</span></span>${tail}</div>`}; };
  const ORDER={partial:0, complete:1, untouched:2};
  const oneRs=(byCatAll['Ship weapons']||[]).filter(r=>singles.some(f=>f.sz.some(p=>p.key===r[0])));
  const oneRow=oneRs.length?row('One-size weapons','one size only',oneRs,oneRs.map(r=>sq(r,'')).join('')).html:'';
  const ladCard=`<div class="card"><h3>Ship Weapons by Size <span class="u">— one family per row, S1 to S${maxS}</span></h3>`+
    `<div class="bsets">${started.map(lad).join('')||'<div class="empty">No ladder started yet.</div>'}${restH}${oneRow}</div></div>`;
  const board=(id,title,sub,rows,opt={})=>{ const B=BPB[id];
    if(B.tab!=='all' && !rows.some(x=>x.st===B.tab)) B.tab='all';
    const shown=rows.filter(x=>B.tab==='all'||x.st===B.tab), lim=opt.lim||999, cut2=B.all?shown:shown.slice(0,lim);
    const n=k=>rows.filter(x=>k==='all'||x.st===k).length;
    const tabs=[['all','All'],['partial','Started'],['complete','Complete'],['untouched','Untouched']].filter(([k])=>k==='all'||n(k))
      .map(([k,l])=>`<button class="vpill sm ${B.tab===k?'on':''}" data-bpb="${id}:${k}">${l} <span class="vc">${fmt(n(k))}</span></button>`).join('');
    const more=shown.length>lim?`<button class="foot-link" data-bpb="${id}:+">${B.all?'Show fewer':`Show all ${fmt(shown.length)}`}</button>`:'';
    return `<div class="card bxboard${opt.one?' one':''}"><h3>${title} <span class="u">\u2014 ${sub}</span></h3><div class="bpbar">${tabs}</div>`+
      `<div class="bsets">${opt.head||''}${cut2.map(x=>x.html).join('')||'<div class="empty">Nothing here.</div>'}${more}</div></div>`; };
  const byCat={}; catalog.rows.forEach(r=>(byCat[r[3]]=byCat[r[3]]||[]).push(r));
  const cnt=c=>{ const rs=byCat[c]||[], miss=rs.filter(r=>!on(r));
    return {o:rs.filter(on).length, t:rs.length, ns:miss.filter(bpNoSource).length, mi:miss.filter(r=>!bpNoSource(r)).length}; };
  // collection totals
  const totals=`<div class="card bxtot"><h3>Collection <span class="u">\u2014 every blueprint in the game, ${fmt(catalog.rows.length)} in all</span></h3><div class="bxr">`+
    BP_CATS.filter(c=>byCat[c]).map(c=>{ const k=cnt(c), p=k.t?Math.round(100*k.o/k.t):0;
      return `<div class="bxr-c" data-bpv="collection" data-bpvg="${bpGroupOf(c)}" title="Open ${esc(c.toLowerCase())}"><div class="bxr-n">${esc(c)}</div><div class="bxr-v"><b>${fmt(k.o)}</b><span>/${fmt(k.t)}</span><em>${p}%</em></div>`+
        `<div class="bxr-b"><i style="width:${Math.max(p,1)}%"></i></div>`+
        `<div class="bxr-m" title="Missing: ${fmt(k.mi)} that a mission drops, ${fmt(k.ns)} with no known source"><span>${fmt(k.mi)} from missions</span><span>${fmt(k.ns)} no known source</span></div></div>`; }).join('')+
      `</div><div class="bxkey"><span><i class="bsq on"></i>owned</span><span><i class="bsq on new"></i>this month</span>`+
      `<span><i class="bsq"></i>missing, a mission drops it</span><span><i class="bsq ns"></i>missing, no known source</span></div></div>`;
  // ship components: a row per type and size, a fixed column per class, the grade on each square
  const comps=byCat['Ship components']||[], runs=[];
  [...new Set(comps.map(typeOf))].forEach(t=>{ const rt=comps.filter(r=>typeOf(r)===t);
    [...new Set(rt.map(sizeOf))].sort((a,b)=>(a??99)-(b??99)).forEach(z=>runs.push([t,z,rt.filter(r=>sizeOf(r)===z)])); });
  const CW={}; BP_CLASSES.forEach(c=>{ CW[c]=Math.max(0,...runs.map(([,,rs])=>rs.filter(r=>(meta(r)[0]||'')===c).length)); });
  const cols=BP_CLASSES.filter(c=>CW[c]), colW=c=>CW[c]*21-3;
  const compRows=runs.map(([t,z,rs])=>row(t, z!=null?'S'+z:'', rs, cols.map(c=>`<span class="ccol" style="width:${colW(c)}px">`+
    rs.filter(r=>(meta(r)[0]||'')===c).sort((a,b)=>(meta(a)[1]||'Z').localeCompare(meta(b)[1]||'Z')).map(r=>sq(r, meta(r)[1]||'')).join('')+`</span>`).join('')));
  const compHead=`<div class="bset chead"><span class="bsn"></span><span class="bsl">`+cols.map(c=>`<span class="ccol" style="width:${colW(c)}px" title="${c||'No class'}">${CW[c]>4?(c||'Other'):BP_CLS_SHORT[c]}</span>`).join('')+
    `</span><span class="bsc"></span><span class="bsgo dim">letter = grade</span></div>`;
  const compCard=board('comp','Ship Components', `${fmt(cnt('Ship components').o)} of ${fmt(comps.length)} \u00b7 every component by size, class and grade`, compRows, {one:true, head:compHead});
  // FPS weapons: a row per gun, the base gun first (\u25c6), then its variants
  const fam={}; (byCat['FPS weapons']||[]).forEach(r=>{ const f=r[1].replace(/\s*["\u201c][^"\u201d]*["\u201d]\s*/g,' ').replace(/\s+/g,' ').trim(); (fam[f]=fam[f]||[]).push(r); });
  const fpsRows=Object.entries(fam).map(([f,rs])=>{ rs.sort((a,b)=>(a[1].length-b[1].length)||a[1].localeCompare(b[1]));
    return row(f, rs[0][4], rs, rs.map((r,i)=>sq(r, i?'':'\u25c6')).join('')); })
    .sort((a,b)=>ORDER[a.st]-ORDER[b.st]||b.o-a.o);
  if(BPB.fps.tab==='all' && !BPB.fps.set){ BPB.fps.tab=fpsRows.some(x=>x.st==='partial')?'partial':'all'; BPB.fps.set=1; }
  const fpsCard=board('fps','FPS Weapons', `${fmt(cnt('FPS weapons').o)} of ${fmt(cnt('FPS weapons').t)} \u00b7 a row per gun, \u25c6 the base gun, then its variants`, fpsRows, {lim:16, one:true});
  // everything else, so every blueprint has a row: magazines by maker, mining by maker, the
  // one-size ship weapons, armour and flight-suit pieces outside a set, clothing, decor
  const inSet=new Set((catalog.sets||[]).flatMap(st=>st[3].map(p=>p[1])));
  const gear=[], arm=[];
  const add=(name,sub,rs,to)=>{ if(rs.length) (to||gear).push(row(name,sub,rs,rs.map(r=>sq(r,'')).join(''))); };
  const by=(rs,f)=>{ const g={}; rs.forEach(r=>{ const k=f(r); (g[k]=g[k]||[]).push(r); }); return Object.entries(g).sort((a,b)=>a[0].localeCompare(b[0])); };
  by(byCat['Magazines & batteries']||[], r=>(r[4]||'Magazine')+'|'+(meta(r)[2]||'Other makers')).forEach(([k,rs])=>{ const [kind,mk]=k.split('|'); add(mk, kind, rs); });
  by(byCat['Mining & salvage']||[], r=>(r[4]||'Mining')+'|'+(r[4]==='Mining laser'?(meta(r)[2]||'Other makers'):'')).forEach(([k,rs])=>{ const [kind,mk]=k.split('|'); add(mk||kind, mk?kind:'Mining & salvage', rs); });
  by((byCat['Armor']||[]).filter(r=>!inSet.has(r[0])), r=>(r[4]||'Armour').split(' \u00b7 ').pop()).forEach(([k,rs])=>add(k, 'Armour, no set', rs, arm));
  by((byCat['Flight suits']||[]).filter(r=>!inSet.has(r[0])), r=>r[4]||'Flight suit').forEach(([k,rs])=>add(k, 'Flight suit, no set', rs, arm));
  ['Clothing','Flair & decor'].forEach(c=>add(c, '', byCat[c]||[]));
  Object.keys(byCat).filter(c=>!BP_CATS.includes(c)).forEach(c=>add(c, '', byCat[c]));
  const gearCard=board('gear','Magazines, Mining &amp; More', 'magazines, batteries, mining, clothing and decor', gear, {lim:24});
  const armCard=arm.length?board('arm','Pieces Outside a Set', 'armour and flight-suit pieces that aren\u2019t part of a set', arm, {lim:14}):'';
  return {totals, sets:setsCard, arm:armCard, comp:compCard, lad:ladCard, fps:fpsCard, gear:gearCard};
}
// the album: one category at a time, every blueprint a card with its picture
function bpAlbumHTML(catalog, cats){
  const byCat={}; catalog.rows.forEach(r=>(byCat[r[3]]=byCat[r[3]]||[]).push(r));
  const list=(cats||BP_CATS).filter(c=>byCat[c]);
  if(!list.includes(BPA.cat)) BPA.cat=list[0]||Object.keys(byCat)[0];
  const own=bpOwnedKeys(), on=r=>own.has(r[0])||own.has('n:'+r[1].toLowerCase());
  const tabs=list.length<2?'':list.map(c=>`<button class="vpill sm ${c===BPA.cat?'on':''}" data-bpac="${esc(c)}">${esc(c)} <span class="vc">${fmt(byCat[c].filter(on).length)}/${fmt(byCat[c].length)}</span></button>`).join('');
  const modes=[['all','All'],['owned','Owned'],['missing','Missing']].map(([k,l])=>`<button class="vpill sm ${BPA.mode===k?'on':''}" data-bpam="${k}">${l}</button>`).join('');
  return `<h3>Cards <span class="u">\u2014 every blueprint with its picture</span></h3>${tabs?`<div class="bpbar">${tabs}</div>`:''}`+
    `<div class="bpbar">${modes}<input class="bpq" id="bpAlbQ" type="search" placeholder="Search ${esc(BPA.cat.toLowerCase())}\u2026" value="${esc(BPA.q)}" spellcheck="false" autocomplete="off"></div>`+
    `<div id="bpAlbList">${bpAlbumList(catalog)}</div>`;
}
function bpAlbumList(catalog){
  const own=bpOwnedKeys(), recv=bpRecv(), cut=Date.now()-30*864e5;
  const meta=r=>(catalog.meta||{})[r[0]]||[], img=catalog.img||{};
  const on=r=>own.has(r[0])||own.has('n:'+r[1].toLowerCase());
  const q=BPA.q.trim().toLowerCase();
  const sizeOf=r=>{ const m=(r[4]||'').match(/\bS(\d+)\b/); return m?+m[1]:null; };
  let rs=catalog.rows.filter(r=>r[3]===BPA.cat);
  if(BPA.mode!=='all') rs=rs.filter(r=>on(r)===(BPA.mode==='owned'));
  if(q) rs=rs.filter(r=>[r[1], r[4], ...meta(r)].join(' ').toLowerCase().includes(q));
  const grp=r=>(r[4]||BPA.cat).split(' \u00b7 ')[0];
  rs.sort((a,b)=>grp(a).localeCompare(grp(b))||(sizeOf(a)??99)-(sizeOf(b)??99)||(on(b)-on(a))||
    (BP_CLASSES.indexOf(meta(a)[0]||'')-BP_CLASSES.indexOf(meta(b)[0]||''))||(meta(a)[1]||'Z').localeCompare(meta(b)[1]||'Z')||a[1].localeCompare(b[1]));
  if(!rs.length) return `<div class="empty">${q?'Nothing matches that.':'Nothing here.'}</div>`;
  const PER=48, pages=Math.ceil(rs.length/PER);
  BPA.page=Math.max(0, Math.min(BPA.page||0, pages-1));
  const shown=rs.slice(BPA.page*PER, BPA.page*PER+PER); let out='', last=null;
  shown.forEach(r=>{ const g=grp(r);
    if(g!==last){ if(last!==null) out+='</div>'; const all=rs.filter(x=>grp(x)===g);
      out+=`<div class="agh"><b>${esc(g)}</b><span>${fmt(all.filter(on).length)} of ${fmt(all.length)}</span></div><div class="alb">`; last=g; }
    const m=meta(r), o=on(r), d=recv[r[0]]||recv['n:'+r[1].toLowerCase()], nw=o&&d&&Date.parse(d)>=cut, z=sizeOf(r);
    const st = o ? (nw?'NEW \u00b7 '+ddmm(d).slice(0,6):'OWNED') : r[5] ? 'default' : (r[6]?fmt(r[6])+(r[6]===1?' mission':' missions'):'no known source');
    out+=`<div class="ac ${o?'on':''} ${nw?'new':''}${!o&&bpNoSource(r)?' ns':''}" data-bpplan="${esc(r[0])}" title="${esc(r[1])} \u00b7 click for its missions"><div class="pic">${ICON.blueprints}${bpPinBtn(r[0])}${img[r[0]]?artImg(artUrls(img[r[0]],1)):''}<span class="st">${st}</span></div>`+
      `<div class="bd"><div class="nm">${esc(r[1])}</div><div class="cp">${z!=null?`<i>S${z}</i>`:''}${m[0]?`<i>${BP_CLS_SHORT[m[0]]||esc(m[0])}</i>`:''}`+
      `${m[1]?`<i class="g${esc(m[1])}">${esc(m[1])}</i>`:''}${m[2]?`<i>${esc(m[2])}</i>`:''}</div></div></div>`; });
  out+='</div>';
  if(pages>1) out+=`<div class="pager"><button class="foot-link" data-bpap="${BPA.page-1}" ${BPA.page?'':'disabled'}>\u2190 Back</button>`+
    `<span class="pgi">${fmt(BPA.page*PER+1)}\u2013${fmt(BPA.page*PER+shown.length)} of ${fmt(rs.length)}</span>`+
    `<button class="foot-link" data-bpap="${BPA.page+1}" ${BPA.page<pages-1?'':'disabled'}>Next \u2192</button></div>`;
  return out;
}
// owned / total per category, on one shared scale so the bars are comparable
function bpProgressHTML(ownedCats, totalCats){
  const cats=[...new Set([...totalCats.map(c=>c[0]), ...ownedCats.map(c=>c[0])])];
  const own=Object.fromEntries(ownedCats), tot=Object.fromEntries(totalCats);
  const rows=cats.map(c=>({c, o:own[c]||0, t:Math.max(tot[c]||0, own[c]||0)})).sort((a,b)=>b.t-a.t);
  if(!rows.length) return '<div class="empty">None recorded here.</div>';
  const max=Math.max(1,...rows.map(r=>r.t));
  return rows.map((r,i)=>`<div class="bar-row"><div class="bar-head"><div class="nm"><span class="rk">${i+1}</span>${esc(r.c)}</div>`+
    `<div class="vv">${fmt(r.o)} <span class="u">/ ${fmt(r.t)}</span></div></div>`+
    `<div class="bar-track" style="position:relative"><div class="bar-fill" style="width:${(100*r.t/max).toFixed(1)}%;opacity:.22"></div>`+
    `<div class="bar-fill" style="width:${(100*r.o/max).toFixed(1)}%;position:absolute;left:0;top:0"></div></div></div>`).join('');
}
function secBlueprints(v){
  const car=A().career||{};
  const catalog=DATA.bp_catalog||null;
  if(!catalog) bpMode='owned';
  const owned=v.blueprints||[];
  const missing=catalog?bpMissingRows():[];
  const base=bpBase(v);
  // category pills follow the side you're looking at
  const catCount={}; base.forEach(r=>{ catCount[r[1]]=(catCount[r[1]]||0)+1; });
  const cats=Object.entries(catCount).sort((a,b)=>b[1]-a[1]);
  if(bpCat!=='all' && !cats.some(([c])=>c===bpCat)) bpCat='all';
  const total=catalog?catalog.n:0, ownedAll=car.bp_unique||0;
  const pct=total?Math.round(100*ownedAll/total):0;
  const K=kpiRow([
    catalog ? [icon('blueprints'), `${fmt(ownedAll)} <span class="u">/ ${fmt(total)}</span>`, 'Blueprints owned', `${pct}% of the crafting catalogue · ${esc(String(catalog.version||'').split('-')[0])}`]
            : [icon('blueprints'), fmt(ownedAll), 'Blueprints owned', 'distinct · all-time on this account'],
    current==='all'||isEra(current) ? [icon('import'), fmt(v.bp_receipts||0), 'Times received', `${fmt(v.bp_repeats||0)} received more than once`]
                    : [icon('import'), fmt(v.bp_unique||0), 'Received in '+esc(pLabel(current)), `${fmt(v.bp_receipts||0)} notifications`],
    catalog ? [icon('overview'), fmt(missing.length), 'Still missing', 'never seen received in your logs']
            : [icon('overview'), fmt(cats.length), 'Categories', cats.length?esc(cats[0][0])+' is the largest':'—'],
    v.bp_since ? [icon('day'), ddmm(v.bp_since), 'First blueprint', 'earliest receipt in this scope']
               : [icon('day'), 'N/A', 'First blueprint', 'not logged before patch 4.7', 'na'],
  ]);
  const modes = catalog ? `<button class="vpill sm ${bpMode==='owned'?'on':''}" data-bpm="owned">Owned <span class="vc">${fmt(owned.length)}</span></button>`+
    `<button class="vpill sm ${bpMode==='missing'?'on':''}" data-bpm="missing">Missing <span class="vc">${fmt(missing.length)}</span></button><span class="bpsep"></span>` : '';
  const pills=`<button class="vpill sm ${bpCat==='all'?'on':''}" data-bpc="all">All <span class="vc">${fmt(base.length)}</span></button>`+
    cats.map(([c,n])=>`<button class="vpill sm ${bpCat===c?'on':''}" data-bpc="${esc(c)}">${esc(c)} <span class="vc">${fmt(n)}</span></button>`).join('');
  const bar=`<div class="bpbar">${modes}${pills}<input class="bpq" id="bpQ" type="search" placeholder="Search blueprints…" value="${esc(bpQ)}" spellcheck="false" autocomplete="off"></div>`;
  const listTitle = bpMode==='missing' ? `Not Yet in Your Library <span class="u">— every catalogue blueprint you haven't been seen to receive</span>`
    : current==='all'||isEra(current) ? `Your Library <span class="u">— every blueprint you've received${current==='all'?'':' '+esc(scopeLabel())}, newest first</span>`
                      : `Received in ${esc(pLabel(current))} <span class="u">— newest first</span>`;
  // ---- one page at a time, picked from the menu down the left
  const P=catalog?bpBoardHTML(catalog):null;
  if(!catalog && !['library','history'].includes(BPV.page)) BPV.page='library';
  if(BPV.page==='standing' && !DATA.missions) BPV.page='overview';
  const own=catalog?bpOwnedKeys():new Set(), on=r=>own.has(r[0])||own.has('n:'+r[1].toLowerCase());
  const byCat={}; if(catalog) catalog.rows.forEach(r=>(byCat[r[3]]=byCat[r[3]]||[]).push(r));
  const grpCats=g=>g[0]==='gear'?g[2].concat(Object.keys(byCat).filter(c=>!BP_CATS.includes(c))):g[2];
  const gcount=g=>{ const rs=grpCats(g).flatMap(c=>byCat[c]||[]); return [rs.filter(on).length, rs.length]; };
  const G=BP_GROUPS.find(x=>x[0]===BPV.grp)||BP_GROUPS[1];
  const [cO,cT]=[ownedAll,total];
  const tab=(page,ic,label,n,attr)=>[`data-bpv="${page}"${attr||''}`, icon(ic), label, n, '', BPV.page===page];
  const nav=snavHTML((catalog?[tab('overview','overview','Overview',''), tab('find','search','Find a Blueprint',''),
      tab('pinned','star','Pinned',bpPins().length?fmt(bpPinTodo()):'',' id="bptPin"'), '|',
      tab('collection','blueprints','Collection',`${fmt(cO)}/${fmt(cT)}`)]:[])
    .concat(DATA.missions&&catalog?[tab('standing','scales','Standing','')]:[])
    .concat(['|', tab('library','import','Your Library',fmt(owned.length)), tab('history','calendar','Unlock History','')]), 'Blueprints',
    {standing:'Where your completed contracts put you with each faction', library:'Every blueprint the game told you it handed over',
     history:'When the blueprints arrived, and how far along each category is'}[BPV.page]||'');
  const listCard=`<div class="card"><h3>${listTitle}</h3>${bar}<div id="bpList">${bpListHTML(v)}</div></div>`;
  const aboutFold=noteFold(
      `Blueprints the game announced to you, counted once each. The log has no ownership list, so this is a minimum.`,
      `Only the Received Blueprint notice is logged. The library itself sits on CIG\u2019s servers. Blueprints from before 4.7, or from another PC whose logs weren\u2019t imported, won\u2019t appear. Language packs (StarStrings, ScCompLangPack) rename items in the notice. CSR matches them back to the real item and keeps your wording as a search alias. <span class="bpx">\u00d72</span> marks a duplicate drop. PTU and Tech Preview run a copy of your account and get their own libraries. Armour sets are read off the game\u2019s item ids (pieces of one set share a variant number), ship-weapon families off the class with the size removed.${catalog?` Missing is measured against the SC-Wiki\u2019s extraction of the game data (${fmt(catalog.n)} blueprints, ${esc(String(catalog.version||'').split('-')[0])}). That includes blueprints you can\u2019t get yet.`:''}`);
  const recent=owned.slice().sort((a,b)=>String(b[3]).localeCompare(String(a[3]))).slice(0,10);
  const recentCard=`<div class="card"><h3>Latest Unlocks <span class="u">\u2014 newest first</span></h3>`+(recent.length?`<div class="tline bprec">`+
    recent.map(b=>`<div class="tev"${b[6]?` data-bpplan="${esc(b[6])}" title="Show every mission that drops it"`:''}><span class="td">${ddmm(b[3])}</span>`+
      `<span class="tw">${esc(b[0])}<span class="bpk">${esc(b[2]||'')}</span></span><span class="tv"><span class="bph">${esc(b[1])}</span></span></div>`).join('')+`</div>`
    :`<div class="empty">No blueprints received in this scope.</div>`)+`</div>`;
  let body='';
  if(BPV.page==='overview') body=`<div class="bpov"><div class="bpov-c"><div class="card" id="bpPinned">${bpPinnedHTML()}</div>${recentCard}</div>`+
    `<div class="bpov-c">${P.totals}</div></div>`+aboutFold;
  else if(BPV.page==='find') body=`<div class="card" id="bpFind">${bpFindHTML()}</div>`;
  else if(BPV.page==='pinned') body=`<div class="card" id="bpPinned">${bpPinnedHTML()}</div>`;
  else if(BPV.page==='collection'){
    // the five collection pages as a row of chips, Rows or Cards at the end
    body=`<div class="bpcat" role="group" aria-label="Collection">`+BP_GROUPS.map(g=>{ const [o,t]=gcount(g), on=g===G;
        return `<button type="button" class="bpc${on?' on':''}" data-bpv="collection" data-bpvg="${g[0]}"${on?' aria-pressed="true"':' aria-pressed="false"'}>`+
          `<i>${icon(BP_GROUP_IC[g[0]])}</i><span>${esc(g[1])}</span><b>${fmt(o)}/${fmt(t)}</b></button>`; }).join('')+
      `<div class="vt" role="group" aria-label="Show as">${[['rows','Rows'],['cards','Cards']].map(([k,l])=>`<button type="button" data-bpvv="${k}" class="${BPV.view===k?'on':''}" aria-pressed="${BPV.view===k}">${l}</button>`).join('')}</div></div>`+
      `<div id="bpBoard">${BPV.view==='cards'?`<div class="card bxalb" id="bpAlbum">${bpAlbumHTML(catalog, grpCats(G))}</div>`
        :{armour:P.sets+P.arm, comp:P.comp, sw:P.lad, fps:P.fps, gear:P.gear}[G[0]]}</div>`; }
  else if(BPV.page==='standing') body=
      `<div class="card"><h3>Standing Floors <span class="u">\u2014 rep from your matched completions since 4.8</span></h3>${bpFloorsHTML()}</div>`+
      noteFold(`A floor, not your standing. The game never writes reputation to the log. Missions CIG has retired and event bonuses are missing. 4.8 wiped all reputation, older contracts don't count.`,
        `Each completed contract in your log is matched to the SC-Wiki\u2019s mission list by its class name and credited with that mission\u2019s reputation. Generated hauling contracts are matched by family. Gates and ladders come from the same data (${esc(String(DATA.missions.version||'').split('-')[0])}). If you know your real rank is higher, the plan is at least that good.`);
  else if(BPV.page==='library') body=listCard+aboutFold;
  else body=`<div class="grid2">`+cardHTML('Received per Month','notifications, not distinct blueprints','bpMonths')+
      cardHTML(catalog?'Progress by category':'By category', catalog?'owned / in the catalogue':'distinct blueprints in this scope','bpCats')+`</div>`;
  $('#content').innerHTML=metaLine(v)+K+nav+`<div class="spage" id="bpMain">${body}</div>`;
  const content=$('#content');
  if(content && !content.dataset.bpWired){ content.dataset.bpWired='1';
    content.addEventListener('click', e=>{
      if(section!=='blueprints') return;
      const pin=e.target.closest('[data-bppin]');
      if(pin && content.contains(pin)){ e.preventDefault(); e.stopPropagation(); bpTogglePin(pin.dataset.bppin); bpPinsChanged(); return; }
      if(e.target.closest('a')) return;            // a wiki link inside a row opens itself
      const nav=e.target.closest('[data-bpv]');
      if(nav && content.contains(nav)){ BPV.page=nav.dataset.bpv; if(nav.dataset.bpvg) BPV.grp=nav.dataset.bpvg; bpSaveView();
        secBlueprints(view()); buildToc(); snavSettle();
        if(BPV.page==='find'){ const f=$('#bpFindQ'); if(f) f.focus({preventScroll:true}); } return; }
      const vv=e.target.closest('[data-bpvv]');
      if(vv && content.contains(vv)){ BPV.view=vv.dataset.bpvv; bpSaveView(); secBlueprints(view()); return; }
      const b=e.target.closest('[data-bpplan]');
      if(b && content.contains(b)){ e.preventDefault(); bpDrawer(b.dataset.bpplan); } }); }
  const draw=()=>{ const el=$('#bpList'); if(!el) return; el.innerHTML=bpListHTML(v); wire(); };
  const wire=()=>document.querySelectorAll('#content [data-bpg]').forEach(b=>b.onclick=()=>{
    bpPage=+b.dataset.bpg; draw();
    const el=$('#bpList'); if(el) scrollToY(el.getBoundingClientRect().top+window.pageYOffset-160);
  });
  // pills re-render the whole section (cheap); the search box only redraws the list, so
  // typing never loses focus
  document.querySelectorAll('#content [data-bpc]').forEach(b=>b.onclick=()=>{ bpCat=b.dataset.bpc; bpPage=0; secBlueprints(v); });
  document.querySelectorAll('#content [data-bpm]').forEach(b=>b.onclick=()=>{ bpMode=b.dataset.bpm; bpCat='all'; bpPage=0; secBlueprints(v); });
  const q=$('#bpQ'); if(q) q.oninput=()=>{ bpQ=q.value; bpPage=0; draw(); };
  wire();
  // the collection redraws on its own; nothing else on the page depends on its tabs
  // a card titled like the page repeats the page head: drop its title
  const dedupe=()=>document.querySelectorAll('#bpBoard > .card > h3').forEach(h=>{
    if(h.firstChild && h.firstChild.textContent.trim().toLowerCase()===G[1].toLowerCase()) h.style.display='none'; });
  const board=()=>{ const el=$('#bpBoard'); if(!el||!catalog) return; const P2=bpBoardHTML(catalog);
    el.innerHTML={armour:P2.sets+P2.arm, comp:P2.comp, sw:P2.lad, fps:P2.fps, gear:P2.gear}[G[0]]; wireBoard(); dedupe(); };
  const wireBoard=()=>{
    document.querySelectorAll('#bpBoard [data-bpst]').forEach(b=>b.onclick=()=>{ bpSetTab=b.dataset.bpst; bpSetAll=false; board(); });
    document.querySelectorAll('#bpBoard [data-bpsa]').forEach(b=>b.onclick=()=>{ bpSetAll=!bpSetAll; board(); });
    document.querySelectorAll('#bpBoard [data-bpfa]').forEach(b=>b.onclick=()=>{ bpFamAll=!bpFamAll; board(); });
    document.querySelectorAll('#bpBoard [data-bpb]').forEach(b=>b.onclick=()=>{ const [id,k]=b.dataset.bpb.split(':');
      if(k==='+') BPB[id].all=!BPB[id].all; else { BPB[id].tab=k; BPB[id].all=false; } board(); });
  };
  const album=()=>{ const el=$('#bpAlbum'); if(!el||!catalog) return; el.innerHTML=bpAlbumHTML(catalog, grpCats(G)); wireAlbum(); };
  const wireAlbum=()=>{
    document.querySelectorAll('#bpAlbum [data-bpac]').forEach(b=>b.onclick=()=>{ BPA.cat=b.dataset.bpac; BPA.q=''; BPA.page=0; album(); });
    document.querySelectorAll('#bpAlbum [data-bpam]').forEach(b=>b.onclick=()=>{ BPA.mode=b.dataset.bpam; BPA.page=0; album(); });
    // a page change redraws the cards only and brings the top back into view
    const pager=()=>document.querySelectorAll('#bpAlbum [data-bpap]').forEach(b=>b.onclick=()=>{ BPA.page=+b.dataset.bpap;
      const l=$('#bpAlbList'); if(l){ l.innerHTML=bpAlbumList(catalog); pager(); }
      const a=$('#bpAlbum'); if(a) scrollToY(a.getBoundingClientRect().top+window.pageYOffset-90); });
    pager();
    const q=$('#bpAlbQ'); if(q) q.oninput=()=>{ BPA.q=q.value; BPA.page=0; const l=$('#bpAlbList'); if(l){ l.innerHTML=bpAlbumList(catalog); pager(); } };
  };
  wireBoard(); wireAlbum(); dedupe();
  // the menu's search box and Find's own box share one query
  const findOut=()=>{ const o=$('#bpFindOut'); if(o) o.innerHTML=bpFindList(); };
  const fq=$('#bpFindQ'); if(fq) fq.oninput=()=>{ bpFindQ=fq.value; const t=$('#bpTreeQ'); if(t) t.value=bpFindQ; findOut(); };
  const tq=$('#bpTreeQ'); if(tq) tq.oninput=()=>{ bpFindQ=tq.value;
    if(BPV.page!=='find'){ BPV.page='find'; bpSaveView(); secBlueprints(view()); buildToc();
      const n=$('#bpTreeQ'); if(n){ n.focus(); n.setSelectionRange(n.value.length,n.value.length); } return; }
    const f=$('#bpFindQ'); if(f) f.value=bpFindQ; findOut(); };
  if(bpLead) mountHero('bp', bpLead.name, bpLead.o===bpLead.t?'Complete armour set':'Closest armour set',
    `${bpLead.o} of ${bpLead.t} pieces`, wikiURL(bpLead.name));
  snavTop();
  if(!$('#bpMonths')) return;
  const months=v.bp_months||[];
  if(months.length) vbars($('#bpMonths'), months.map(([m,n])=>({label:MON[+m.slice(5,7)-1]+' '+m.slice(2,4), full:m, value:n})), {w:560,h:200,rot:months.length>9});
  else $('#bpMonths').innerHTML='<div style="color:var(--dim);font-size:12px;padding:8px 2px">Nothing in this scope</div>';
  if(catalog){
    const totals={}; catalog.rows.forEach(r=>{ totals[r[3]]=(totals[r[3]]||0)+1; });
    const ownedCats={}; ((car.blueprints)||[]).forEach(r=>{ ownedCats[r[1]]=(ownedCats[r[1]]||0)+1; });
    $('#bpCats').innerHTML='<div class="bars">'+bpProgressHTML(Object.entries(ownedCats), Object.entries(totals))+'</div>';
  } else {
    $('#bpCats').innerHTML='<div class="bars" id="bpCatsBars"></div>';
    hbars($('#bpCatsBars'), (v.bp_cats||[]).map(([c,n])=>({label:c, value:n, disp:fmt(n)})));
  }
}

function secMissions(v){
  const m=v.missions;
  const K=kpiRow([
    [icon('missions'), fmt(m.total), 'Missions ended', `all outcomes`],
    [icon('yes'), fmt(m.complete), 'Completed', `${m.rate}% rate`],
    [icon('no'), fmt(m.fail), 'Failed', ``],
    [icon('quit'), fmt(m.abandon), 'Abandoned', ``],
  ]);
  const h=v.haul||{};
  const H = h.scu ? group(3,'cargo','Cargo Hauling','SCU delivered on hauling contracts you completed, from the delivery objectives, 4.5 onward',
      kpiRow([
        [icon('cargo'), fmt(h.scu), 'SCU delivered', `${fmt(h.runs)} contracts · ${fmt(h.sessions)} sessions`],
        [icon('yes'), fmt(h.max), 'Biggest contract', `SCU on one run`],
        [icon('no'), fmt(h.lost), 'SCU not delivered', `contracts that failed or were abandoned`],
        [icon('scales'), fmt(h.runs ? Math.round(h.scu/h.runs) : 0), 'SCU per contract', `average`],
      ])+`<div class="grid2">`+barsCard('By Commodity','SCU delivered','haulComBars')+barsCard('By Destination','SCU delivered','haulDestBars')+`</div>`+
      noteFold(`A contract counts when it completes. The SCU is its delivery target. Partial drops on a run that failed or was abandoned aren’t counted.`)) : '';
  $('#content').innerHTML=metaLine(v)+K+
    group(1,'missions','Outcomes','Completed, failed and abandoned, and the kinds of mission',
      cardHTML('Outcomes','completed / failed / abandoned','missionChart')+
      `<div style="margin-top:16px">`+barsCard('Mission Types','by contract category','typeBars')+`</div>`)+
    ((v.contracts_named||[]).length ? group(2,'yes','Contracts','Every contract by the name the game gave it, 4.5 onward',
      barsCard('Contracts by Name','accepted · completed — as the game titled them (4.5+)','contractBars')+
      noteFold(`Contract names come from the HUD notices (4.5 onward), language-pack tags stripped. Accepted but not completed covers failed, abandoned, lost on log-off, or still open.`)) : '')+H;
  splitbar($('#missionChart'), [{label:'Completed',value:m.complete,color:'#4ade80'},{label:'Failed',value:m.fail,color:'#ff5468'},{label:'Abandoned',value:m.abandon,color:'#f4a92a'}], {big:(m.rate||0)+'%', small:m.total+' total'});
  hbars($('#typeBars'), toItems(v.mission_types,'#4ade80'));
  const cb=$('#contractBars'); if(cb) hbars(cb, (v.contracts_named||[]).map(([n,a,d,f])=>({label:n, full:n, value:a, disp:`${fmt(a)} <span class="vv-u">acc</span> · ${fmt(d)} done${f?` · ${fmt(f)} failed`:''}`})));
  const hc=$('#haulComBars'); if(hc) hbars(hc, (h.com||[]).map(([k,n])=>({label:k, value:n, disp:fmt(n)+' SCU', color:'#f4a92a'})), {art:'item'});
  const hd=$('#haulDestBars'); if(hd) hbars(hd, (h.dest||[]).map(([k,n])=>({label:k, value:n, disp:fmt(n)+' SCU', color:'#5bd1e6'})), {art:'place'});
  // the page opens on your top hauling destination: a station or city, not a whole system
  const dest=(h.dest||[]).find(([k])=>!/\bSystem$/.test(k));
  if(dest) mountHero('place', dest[0], 'Top hauling destination', `${fmt(dest[1])} SCU delivered`, wikiURL(dest[0]));
}


// Where the logged hours went. Buckets come from finalize() as seconds; zero ones drop out.
const HOURS_PARTS=[['startup','Starting up','#8b9bb4'],['loading','Loading screens','#ff9147'],
  ['menu','Main menu','#b98bff'],['aboard','Aboard a ship','#42d0e6'],['foot','On foot','#6fbf7f'],
  ['unsplit','In game (before Dec 2025)','#f4a92a'],['old','Not split (log deleted)','#5f6b7d']];
function hoursCard(v){
  const h=v.hours_split;
  if(!h || !h.total) return '';
  return `<div class="card" style="margin-top:16px"><h3>Where Your Hours Go <span class="u">— hours by activity</span></h3>`+
    `<div id="hoursChart"></div>`+
    (h.unsplit>0 ? `<div class="bsub">Aboard time is logged from Dec 2025.</div>` : '')+`</div>`;
}
function hoursChart(v){
  const el=$('#hoursChart'), h=v.hours_split;
  if(!el || !h) return;
  splitbar(el, HOURS_PARTS.map(([k,label,color])=>({label, value:Math.round(h[k]/360)/10, color})),
    {big:fmt(Math.round(h.total/3600)), small:'hours logged'});
}
// time on a server next to playtime. Sessions read before this figure existed (logs since
// deleted) aren't in it: the line says what share of playtime it covers.
function srvPct(v){ return v.srv_of_hours>0 ? Math.round(100*v.srv_hours/v.srv_of_hours) : null; }
function srvCover(v){ return v.hours>0 ? v.srv_of_hours/v.hours : 0; }
function srvLine(v){
  const p=srvPct(v); if(p==null) return '';
  const part=srvCover(v)<0.95?` <span class="ov-cov" title="From ${fmt(Math.round(v.srv_of_hours))} of ${fmt(Math.round(v.hours))} h. Older sessions whose logs are gone have no join data.">· ${fmt(Math.round(v.srv_of_hours))} h with data</span>`:'';
  return `<div class="ov-s ov-srv"><b>${fmt(Math.round(v.srv_hours))} h</b> on a server · ${p}%${part}</div>`;
}
function secActivity(v){
  const sp=srvPct(v);
  const K=kpiRow([
    [icon('calendar'), v.active_days, 'Active days', `days you logged in`],
    [icon('planet'), sp==null?'—':fmt(Math.round(v.srv_hours))+'h', 'On a server', sp==null?'no join data':`${sp}% of playtime`+(srvCover(v)<0.95?` · ${fmt(Math.round(v.srv_of_hours))} h with data`:'')],
    [icon('damage'), v.streak, 'Longest streak', `consecutive days`],
    [icon('time'), v.avg_min+'m', 'Avg session', `per play session`],
    [icon('night'), v.longest_h+'h', 'Longest session', `single sitting`],
  ]);
  $('#content').innerHTML=metaLine(v)+K+
    group(1,'calendar','Playtime','Hours per month, and what you spent them on',
      cardHTML('Playtime by Month','hours per calendar month','monthChart')+hoursCard(v))+
    group(2,'time','When You Play','Weekday, hour and how long you play',
      cardHTML('When You Play','sessions started · weekday × hour','heatChart')+
      `<div class="grid3" style="margin-top:16px">`+
      cardHTML('By Hour','play start time','hourChart')+
      cardHTML('By Weekday','','dowChart')+
      barsCard('Session Length','how long you play','distBars')+`</div>`)+
    tlmGroup(3,'activity',tlmActivityCards(v));
  const ms=Object.keys(v.months).sort();
  const mitems=ms.map(m=>{const [y,mm]=m.split('-');return {label:MON[+mm-1]+" '"+y.slice(2), value:+(v.months[m]/3600).toFixed(1), disp:(v.months[m]/3600).toFixed(0)+' h', full:m, color:'#3fd0e6'};});
  if(mitems.length) vbars($('#monthChart'), mitems, {h:230, w:Math.max(560,mitems.length*54), rot:true, fmtY:x=>x+'h'});
  else $('#monthChart').innerHTML='<div class="empty">No month data.</div>';
  hoursChart(v);
  heatmap($('#heatChart'), v.weekhour);
  vbars($('#hourChart'), v.by_hour.map((c,i)=>({label:(i%3===0?String(i):''), value:c, full:i+':00', disp:c+' sessions', color:'#b98bff'})), {h:210, maxbw:16});
  vbars($('#dowChart'), v.by_dow.map((c,i)=>({label:DOW[i], value:c, full:DOW[i], disp:c+' sessions', color:'#f4a92a'})), {h:210});
  hbars($('#distBars'), (v.session_dist||[]).map(([n,c])=>({label:n, value:c, disp:fmt(c)})));
  tlmActivityMount(v);
}

// ---- System & Stability ----
// Windows reports memory MINUS what the hardware reserves, so a 64 GB machine logs
// 63122 MB (61.6 GiB) and a 16 GB card logs 16045 MB. Rounding up to the nearest real
// capacity is what makes it match the sticker: step 4 for system RAM (which is always
// short by a few percent), step 1 for video memory.
const gbz = (mb, step) => {
  if(!mb) return null;
  const g=mb/1024; if(g<1) return mb+' MB';
  const s=step||1;
  return Math.ceil(g/s)*s+' GB';
};
function specRow(k, val, sub){
  return `<div class="spec${val?'':' na'}"><span class="sk">${k}</span>`+
    `<span class="sv">${esc(val||'Not recorded')}</span>`+
    (sub&&val?`<span class="ss">${esc(sub)}</span>`:'')+`</div>`;
}
// Per-patch series for a metric, in the account's own patch order. Used for both the
// stability and benchmark trends so they line up with the Overview playtime chart.
function patchSeries(pick){
  const P=A().patches||{};
  return (A().order||[]).map(k=>({k, p:P[k]})).filter(x=>x.p).map(x=>{
    const val=pick(x.p);
    return val===null||val===undefined ? null : {key:x.k, label:pShort(x.k), full:pLabel(x.k), ...val};
  }).filter(Boolean);
}
// ---- configuration health check ----
// Strictly diagnosis: each entry is something objectively misconfigured or below a
// published requirement. No entry predicts a frame-rate gain, because CSR has no
// frame-rate data to verify one against — see the note rendered under the list.
function healthChecks(r, st){
  const out=[];
  const gb = mb => Math.round((mb||0)/1024);
  if(r.gpu_better){
    out.push(['bad','no',`Star Citizen is not using your fastest graphics card`,
      `It rendered on <b>${esc(r.gpu)}</b> while <b>${esc(r.gpu_better)}</b> `+
      `(${gb(r.gpu_better_vram)} GB) sat idle. On laptops this is usually fixed in `+
      `Windows Graphics settings or your GPU control panel by forcing Star Citizen onto the discrete card.`]);
  }
  if(r.ram_mb){
    const g=Math.ceil(r.ram_mb/1024/4)*4;
    if(g<16) out.push(['bad','warning',`${g} GB system memory is below Star Citizen's minimum`,
      `The game asks for 16 GB and behaves best with 32 GB. Below 16 GB, stutter and long loads are expected rather than unusual.`]);
    else if(g<32) out.push(['warn','memory',`${g} GB system memory meets the minimum, not the recommendation`,
      `Star Citizen's stated minimum is 16 GB; 32 GB is what it recommends. This is the most common upgrade for the money.`]);
  }
  // Only meaningful when the game is on the right card — otherwise this reports the
  // idle integrated chip's memory, which is both wrong and beside the point.
  if(!r.gpu_better && r.vram_mb && r.vram_mb/1024 < 7.5)
    out.push(['warn','display',
      `${r.vram_mb<1024?r.vram_mb+' MB':gb(r.vram_mb)+' GB'} of video memory is on the low side`,
      `Star Citizen's own guidance is 8 GB or more, and texture settings are what usually have to give below that.`]);
  if(st){
    if(st.Upscaling==='0' && /available/i.test(r.dlss||''))
      out.push(['warn','pulse',`Upscaling is off, but your GPU reports DLSS as available`,
        `Your driver advertises DLSS and Star Citizen currently has upscaling disabled. Whether to use it is your call — CSR can't measure the difference.`]);
    if(st.AutoDetect==='1')
      out.push(['ok','yes',`Graphics settings were chosen automatically`,
        `<code>AutoDetect</code> is on, so Star Citizen picked these from its own launch benchmark rather than you setting them.`]);
  }
  if(!out.length) out.push(['ok','yes',`Nothing obviously misconfigured`,
    `Your hardware clears Star Citizen's stated requirements and the game is using the right graphics card.`]);
  return out;
}
function healthHTML(r, st){
  return healthChecks(r,st).map(([lvl,ic,title,detail])=>
    `<div class="chk ${lvl}"><span class="ci">${icon(ic)}</span>`+
    `<div><div class="ct2">${title}</div><div class="cd">${detail}</div></div></div>`).join('');
}
// Human-readable labels for the settings we can name with confidence. The SysSpec_*
// scale is shown as a bare number on purpose — see _SETTING_KEYS in the Python side.
// Labels as the in-game Graphics menu writes them, so what CSR shows matches what
// you see when you go looking for the setting.
const _SETLBL={AutoDetect:'Auto-detect', MotionBlur:'Motion blur', Upscaling:'Upscaling',
  UpscalingTechnique:'Upscaling technique', UpscalingModel:'Upscaling model',
  SysSpec:'Overall quality preset', SysSpec_TextureQuality:'Textures quality',
  SysSpec_TextureDetail:'Detail textures', SysSpec_TextureFiltering:'Texture filtering',
  SysSpec_TextureGround:'Ground textures', SysSpec_ShadowMaps:'Shadow maps',
  SysSpec_ShadowScreenSpace:'Screen space shadows', SysSpec_ObjectDetail:'Object detail',
  SysSpec_ObjectViewDistance:'Object view distance',
  SysSpec_PlanetVolumetricClouds:'Planet volumetric clouds quality',
  SysSpec_GasCloud:'Gas clouds',
  SysSpec_WaterSim:'Water simulation', SysSpec_WaterCaustics:'Water caustics',
  SysSpec_Fog:'Fog', SysSpec_PostProcessing:'Post effects',
  SysSpec_Shading:'Shader quality', SysSpec_VideoComms:'Video comms'};
// The stored number is a position on ONE global tier scale, but most settings only
// offer PART of it in the menu. Ground textures is the setting that proves it: the
// menu offers just Low and High, and stores High as 3 — so the number is a global
// tier, not an index into that setting's own two-item list.
const SPEC_TIERS=['Low','Medium','High','Very High','Ultra'];
const specTier=v=>SPEC_TIERS[parseInt(v,10)-1]||null;
// Values each setting actually offers, and any slot the menu renames, read off the
// in-game Graphics tab. Anything not listed here offers the full 1–5.
const _SETSCALE={
  SysSpec_TextureDetail:{opts:[1,2,3]},
  SysSpec_TextureFiltering:{opts:[1,2,3]},
  SysSpec_TextureGround:{opts:[1,3]},
  SysSpec_ShadowScreenSpace:{opts:[1,2,3,4], names:{1:'Off'}},
  SysSpec_PlanetVolumetricClouds:{opts:[1,2,3,4,5], names:{5:'Photo Mode (Slow)'}},
  SysSpec_GasCloud:{opts:[1,2,3,4]},
  SysSpec_WaterCaustics:{opts:[1,2,3,4]},
  SysSpec_WaterSim:{opts:[1,2,3,4]},
  SysSpec_Shading:{opts:[1,2,3,4]},
  SysSpec_PostProcessing:{opts:[1,2,3,4]},
  SysSpec_VideoComms:{opts:[1,2,3,4]},
};
const _FULLSCALE=[1,2,3,4,5];
const _setOpts=k=>(_SETSCALE[k]||{}).opts||_FULLSCALE;
function setTier(k,v){
  const n=parseInt(v,10); if(isNaN(n)) return null;
  const nm=(_SETSCALE[k]||{}).names||{};
  return nm[n] || (n<=0 ? 'Off' : specTier(n));
}
// The upscaling settings are enums, not quality tiers, and only the values actually
// observed against the menu are named — anything else falls back to the raw number
// rather than guessing at an ordering that hasn't been checked.
const _ENUM={
  Upscaling:{'2':'Quality (66%)'},
  UpscalingTechnique:{'2':'NVidia DLSS/DLAA'},
  UpscalingModel:{'1':'Transformer'},
};
const _ONOFF=v=>v==='1'?'On':(v==='0'?'Off':v);
const _YESNO=v=>v==='1'?'Yes':(v==='0'?'No':v);   // the menu words motion blur Yes/No
const _setName=k=>_SETLBL[k]||k.replace(/^SysSpec_?/,'').replace(/([a-z])([A-Z])/g,'$1 $2');
// The meter counts the options this setting actually has, not the global 1–5 — so a
// setting sitting at its own ceiling reads as full instead of looking short of Ultra.
function levelHTML(k,val){
  const n=parseInt(val,10); if(isNaN(n)||n<1) return '';
  const opts=_setOpts(k);
  const rank=opts.indexOf(n)+1 || opts.filter(o=>o<=n).length;
  if(rank<1) return '';
  return `<div class="lvl${rank>=opts.length?' max':''}">`+
    opts.map((_,i)=>`<i class="${i<rank?'on':''}"></i>`).join('')+`</div>`;
}
function settingsHTML(st){
  if(!st) return '';
  const item=(k,v,lvl)=>`<div class="sitem"><div class="sk2"><span>${esc(_setName(k))}</span>`+
    `<b>${esc(String(v))}</b></div>${lvl||''}</div>`;
  const toggles=['AutoDetect','MotionBlur'].filter(k=>st[k]!==undefined)
    .map(k=>item(k, k==='MotionBlur'?_YESNO(st[k]):_ONOFF(st[k]))).join('');
  const ups=['Upscaling','UpscalingTechnique','UpscalingModel'].filter(k=>st[k]!==undefined)
    .map(k=>item(k,(_ENUM[k]||{})[st[k]]||st[k])).join('');
  // No "Custom (…)" label on the master: sub-settings sitting below the preset number
  // are usually just at their own ceiling (Ultra puts ground textures at 3, its max),
  // and the menu still calls that a clean Ultra. Report the stored preset, nothing more.
  const specs=Object.keys(st).filter(k=>k.indexOf('SysSpec')===0)
    .sort((a,b)=>a==='SysSpec'?-1:b==='SysSpec'?1:_setName(a).localeCompare(_setName(b)))
    .map(k=>item(k, setTier(k,st[k])||st[k], levelHTML(k,st[k]))).join('');
  return `<div class="card"><h3>Current Graphics Settings <span class="u">— read from your profile</span></h3>`+
    `<div class="setg2">`+toggles+ups+specs+`</div></div>`;
}
// ---- settings guidance ----
// This is guidance, not measurement. Star Citizen DOES log per-session frame rate (see
// the Performance group), but it is a whole-session average over whatever you happened
// to be doing — so comparing before/after a settings change only means something across
// many comparable sessions, which CSR does not yet have. Until then the advice below
// stays delegated to CIG's own AutoDetect rather than inventing a rule.
// Only two values are ever written: the master preset and the AutoDetect flag. The 20
// per-feature SysSpec_* values are left alone — each has its own ceiling (this machine
// sits at 3, 4 and 5 simultaneously with AutoDetect on), so setting one by hand means
// deciding what all the others should become, which is exactly the advice CSR can't check.
// NOTE — there is deliberately no "your hardware should be on preset N" function here.
// An earlier draft had one (a VRAM/RAM/resolution rule of thumb) and it was tested
// against the only ground truth available: Star Citizen's own AutoDetect had chosen
// preset 5 for this machine, and the heuristic said 3. It also put a 4090 at 4K on 3.
// A rule that contradicts CIG's own tuning on the one case we can check is not worth
// shipping, and a whole-session FPS average is too coarse to settle it. So the advice
// below delegates the hard question to AutoDetect — which is calibrated by CIG against
// the same launch benchmark CSR reads — and otherwise offers only relative nudges the
// player can evaluate with their own eyes.
function settingsAdvice(v){
  const st=(C()||{}).settings;
  if(!st) return '';
  const cur=st.SysSpec!==undefined?parseInt(st.SysSpec,10):null;
  const auto=st.AutoDetect==='1';
  const canWrite=!!(SERVED&&C().settings);
  if(!canWrite) return `<div class="card"><div class="empty">Open CSR as an app to change settings.</div></div>`;
  const act=(k,val,label)=>`<button class="foot-link setact" data-k="${k}" data-v="${val}">${esc(label)}</button>`;
  const cards=[];
  cards.push(`<div class="act"><div class="at2">Auto-detect ${auto?'is on':'is off'}</div>`+
    `<div class="ad2">Star Citizen re-picks every setting from the benchmark it runs at launch.</div>`+
    `<div class="row">${act('AutoDetect',1,auto?'Re-run auto-detect':'Turn auto-detect on')}</div></div>`);
  if(cur!==null){
    const btns=[cur>1?act('SysSpec',cur-1,'↓ '+specTier(cur-1)):'',
                cur<5?act('SysSpec',cur+1,'↑ '+specTier(cur+1)):''].join('');
    cards.push(`<div class="act"><div class="at2">Overall quality — ${esc(specTier(cur)||cur)}</div>`+
      `<div class="ad2">CSR states no opinion on the right value. Move one step and judge by eye.</div>`+
      `<div class="row">${btns}</div></div>`);
  }
  const rp=[];
  if(st._csr_prev) rp.push(`<button class="foot-link setrevert" data-which="prev">Undo last change</button>`);
  if(st._csr_original) rp.push(`<button class="foot-link setrevert" data-which="original">Restore original</button>`);
  if(rp.length) cards.push(`<div class="act"><div class="at2">Restore</div>`+
    `<div class="ad2">Undo point ${esc(st._csr_prev||'—')}`+
    `${st._csr_original?` · original from ${esc(st._csr_original)}`:''}.</div>`+
    `<div class="row">${rp.join('')}</div></div>`);
  return `<div class="card"><h3>Change Settings <span class="beta">BETA</span> `+
    `<span class="u">— use at your own risk</span></h3>`+
    `<div class="bsub" style="margin-bottom:10px">Only the overall preset and the auto-detect flag are `+
    `ever written. <b>Close Star Citizen first.</b> A copy is saved before every change.</div>`+
    `<div class="acts">${cards.join('')}</div>`+
    `<div id="setMsg" class="bsub" style="margin-top:9px"></div></div>`;
}
// ---- crash analysis ----
// Mirrors CRASH_KIND on the Python side: the game's own exception names, translated,
// with a flag for whether the player can act on it.
const CRASH_KIND={
  STATUS_CRYENGINE_GPU_CRASH:['Graphics driver crash',true],
  STATUS_CRYENGINE_OUT_OF_SYSMEM:['Ran out of system memory',true],
  STATUS_CRYENGINE_WATCH_DOG:['Hang / watchdog timeout',true],
  EXCEPTION_ACCESS_VIOLATION:['Game bug',false],
  EXCEPTION_BREAKPOINT:['Game assertion failed',false],
  STATUS_CRYENGINE_FATAL_ERROR:['Fatal engine error',false],
};
// An exception the table doesn't know shows as its own name; a missing one, or the
// parser's UNKNOWN stand-in, shows as "Unknown crash". Neither is something to act on.
const crashKind=e=>CRASH_KIND[e]||[(!e || e==='UNKNOWN') ? 'Unknown crash' : e, false];
const crashLabel=e=>crashKind(e)[0];
// "19-Jul-2026 22:16" — the wall clock the session was played on, already converted
// on the Python side. Older archived crashes carry only a date; they fall back to it.
function whenStamp(at, date){
  if(!at) return ddmm(date);
  const p=String(at).split('T');
  return ddmm(p[0])+(p[1]?' '+p[1].slice(0,5):'');
}
// What the player was doing when it went down, from the CrashContext fields the Python side
// attaches (phase / where / ship / into_s). "leaving" = the game had already started
// unloading to the main menu; "arena" / "starmarine" = an Arena Commander or Star Marine
// match. A word for the phase is only shown when there is no ship.
const PHASE_WORD={loading:'Loading',menu:'Main menu',game:'In game',leaving:'Leaving to menu',
  arena:'Arena Commander',starmarine:'Star Marine'};
const fmtInto=s=>{ const h=Math.floor(s/3600), m=Math.floor(s%3600/60);
  return h ? h+' h '+m+' m' : m ? m+' m' : s+' s'; };
const gbOf=mb=>(mb/1024).toFixed(1)+' GB';
const attrEsc=s=>esc(String(s)).replace(/"/g,'&quot;');
function loopSpanMin(c){
  const L=c.loop;
  if(!L || L.length<2) return null;
  const a=Date.parse(L[0]), b=Date.parse(L[L.length-1]);
  return isNaN(a)||isNaN(b) ? null : Math.max(1, Math.round((b-a)/60000));
}
// line 1, left: "Polaris · UEE · 1 h 12 m in", loops add "3 crashes in 12 min, same bug".
// A part the data doesn't have is left out; a row with none of them returns ''.
function crashWhere(c){
  const p=[];
  if(c.ship) p.push(c.ship); else if(PHASE_WORD[c.phase]) p.push(PHASE_WORD[c.phase]);
  if(c.where) p.push(c.where);
  if(typeof c.into_s==='number') p.push(fmtInto(c.into_s)+' in');
  if(c.loop && c.loop.length>1){
    const m=loopSpanMin(c);
    p.push(c.loop.length+' crashes'+(m!=null?' in '+m+' min':'')+', same bug');
  }
  return p.join(' · ');
}
// Failed-attachment lines say a ship's parts were being spawned. Only name the ship when
// the index resolved one (err.ship); a Vehicle_* class alone only says it was a vehicle part.
const VEHICLE_PART_RE=/^Vehicle_/;
const ERR_PHRASE={
  'Failed attachment':err=>(err.ship || VEHICLE_PART_RE.test(err.cls||''))
    ? `Crashed while ${err.ship ? err.ship+' ' : 'ship '}parts were streaming in.`
    : 'Crashed while items were being attached.',
};
// The game's message, unless it is only the "GPU CRASH (async):" header with nothing after it.
const gpuMsgOf=c=>{ const m=(c.gpu_msg||'').trim(); return m && !/:$/.test(m) ? m : null; };
function crashVerdictText(c){
  const act=(CRASH_KIND[c.exception]||[0,false])[1];
  return gpuMsgOf(c) || (act
    ? 'Star Citizen reported a fault you may be able to do something about.'
    : 'This was a fault inside Star Citizen. Nothing on your machine caused it, and no setting would have prevented it.');
}
// [sentence, where it came from]; the source lets "Your last crash" show only the
// last_err sentence above its own explanation instead of repeating it.
function crashSentenceSrc(c){
  if(c.loop && c.loop.length>1)
    return ['Crash loop. It went down the same way each time'+
      (c.phase==='loading' && typeof c.into_s!=='number' ? ' on launch' : '')+'.', 'loop'];
  if(c.exception==='STATUS_CRYENGINE_OUT_OF_SYSMEM' && c.ws_mb)
    return [gbOf(c.ws_mb)+' in use'+(c.free_mb!=null?', '+gbOf(c.free_mb)+' free':'')+'.', 'mem'];
  if(c.exception==='STATUS_CRYENGINE_GPU_CRASH' && gpuMsgOf(c)) return [gpuMsgOf(c), 'gpu'];
  const e=(c.last_err||[])[0];
  if(e && Object.prototype.hasOwnProperty.call(ERR_PHRASE, e.tag)) return [ERR_PHRASE[e.tag](e), 'err'];
  return [crashVerdictText(c), 'verdict'];
}
const crashSentence=c=>crashSentenceSrc(c)[0];
function lastCrashHTML(v){
  const c=v.last_crash;
  if(!c) return `<div class="card"><div class="empty">No crash has been recorded in this scope. `+
    `Star Citizen writes a report whenever it crashes, so this stays empty until it does.</div></div>`;
  const [label,actionable]=crashKind(c.exception);
  const where=crashWhere(c);
  const [sent,sentSrc]=crashSentenceSrc(c);
  const gb=mb=>mb?(mb/1024).toFixed(1)+' GB':null;
  const chips=[];
  if(c.ws_mb) chips.push(['MEMORY IN USE', gb(c.ws_mb)]);
  if(c.peak_commit_mb) chips.push(['PEAK COMMIT', gb(c.peak_commit_mb)]);
  if(c.free_mb!=null) chips.push(['FREE AT CRASH', gb(c.free_mb)]);
  if(c.seen>1) chips.push(['TIMES HIT', String(c.seen)]);
  return `<div class="card"><h3>Your Last Crash <span class="u">— ${esc(whenStamp(c.at, c.date))}</span></h3>`+
    (where?`<div class="cwhere">${esc(where)}</div>`:'')+
    `<div class="chk ${actionable?'warn':'bad'}" style="margin-top:2px">`+
    `<span class="ci">${icon(actionable?'warning':'bug')}</span><div style="flex:1">`+
    `<div class="ct2">${esc(label)}</div>`+
    (sentSrc==='err'?`<div class="cd" style="margin-bottom:4px">${esc(sent)}</div>`:'')+
    `<div class="cd">${esc(crashVerdictText(c))}`+
    (c.seen>1?` <b>You have hit this exact crash ${c.seen} times.</b>`:'')+`</div>`+
    `<div class="mchips">`+chips.map(([k,val])=>
      `<span class="mchip"><span class="mk">${k}</span><span class="mv">${esc(val)}</span></span>`).join('')+
    `</div>`+
    `<div class="amore" style="margin-top:8px;font-family:var(--font-mono);font-size:10.5px;color:var(--dim)">`+
    `${esc(c.exception||'')}${c.code?' '+esc(c.code):''}${c.digest?' · digest '+esc(c.digest.slice(0,12)):''}</div>`+
    `<div class="row" style="margin-top:11px">`+
    `<button class="foot-link" id="bugCopy">${icon('export')} Copy a bug report</button>`+
    `<a class="foot-link" href="${IC_URL}" target="_blank" rel="noopener">`+
    `${icon('satellite')} Open the Issue Council</a></div>`+
    `<div class="bsub" id="bugMsg" style="margin-top:7px">`+
    (CRASH_SEARCH[c.exception]
      ? `Nothing is sent anywhere. Search the Issue Council for <b>${esc(CRASH_SEARCH[c.exception])}</b> `+
        `before filing. Someone may have reported it already.`
      : `Nothing is sent anywhere. <b>${esc(c.exception||'This exception')}</b> is too generic to `+
        `search for. It only means the game touched memory it shouldn't have. File the copied report as it is.`)+
    `</div></div></div></div>`;
}
// ---- crash history: every crash, paged ----
// The aggregate above says WHAT keeps breaking; this says WHEN. 20 to a page rather
// than a scroll box, because a career's worth of crashes in a 300px scroller is a
// haystack — with pages you can at least see how many there are.
const CRASH_PAGE=20;
let crashPage=0;
// {kind:'exc'|'digest', val, label[, prefix]} narrows the list to one exception or one digest
// (prefix: val is the start of the digest, as the breakdown card only has 8 characters);
// null shows everything. Rows are filtered before paging.
let crashFilter=null;
function setCrashFilter(f){
  crashFilter=f||null; crashPage=0; if(f && section==='stability'){ SV.page='crashes'; svSave(); } render();
  const el=$('#crashList'); if(el) scrollToY(el.getBoundingClientRect().top+window.pageYOffset-160);
}
// Details under a row: everything the row's two lines leave out. Fields the data
// doesn't carry are not listed.
function crashDetailsHTML(c){
  const R=[];
  const add=(k,val)=>{ if(val!=null && val!=='') R.push(`<span class="dk">${k}</span><span class="dv">${esc(String(val))}</span>`); };
  add('Exception', (c.exception||'')+(c.code?' '+c.code:''));
  add('Digest', c.digest);
  add('Phase', PHASE_WORD[c.phase]);
  add('Memory', [c.ws_mb?gbOf(c.ws_mb)+' in use':'', c.free_mb!=null?gbOf(c.free_mb)+' free':''].filter(Boolean).join(', '));
  add('Game said', gpuMsgOf(c));
  (c.last_err||[]).forEach(e=>add('Last error', e.tag+' ×'+e.n+(e.cls?' · '+e.cls:'')+(e.to?' → '+e.to:'')));
  if(c.seen>1) add('Seen', c.seen+' times'+(c.first?', first '+ddmm(c.first):''));
  if(c.loop && c.loop.length>1) add('Crashes', c.loop.map(a=>whenStamp(a, c.date)).join(' · '));
  return `<div class="cdt" hidden>${R.join('')}</div>`;
}
function crashListHTML(v){
  const all=v.crash_list||[];
  if(!all.length) return '';
  const fkey=crashFilter ? (crashFilter.kind==='digest' ? 'digest' : 'exception') : null;
  const rows=crashFilter ? all.filter(r=>crashFilter.prefix
    ? String(r[fkey]||'').startsWith(crashFilter.val) : r[fkey]===crashFilter.val) : all;
  const pages=Math.max(1, Math.ceil(rows.length/CRASH_PAGE));
  crashPage=Math.min(crashPage, pages-1);
  const start=crashPage*CRASH_PAGE;
  const slice=rows.slice(start, start+CRASH_PAGE);
  // The last page is nearly always short. Padding it out with empty rows of the same
  // height keeps the card exactly the same size on every page, so paging doesn't make
  // the whole layout jump up under the cursor. A ghost row carries the same elements
  // as a real one (including a hidden toggle button) so the two lines match in height.
  const pad=rows.length ? Array.from({length:Math.max(0, CRASH_PAGE-slice.length)},
    ()=>`<div class="tev crow ghost"><div class="cl1"><span class="td">&nbsp;</span><span class="tw">&nbsp;</span>`+
      `<button class="foot-link cdet" tabindex="-1" aria-hidden="true" style="visibility:hidden">▸</button></div></div>`).join('') : '';
  const body=slice.map((c,i)=>{
    const [label,act]=crashKind(c.exception);
    const where=crashWhere(c), [sent,src]=crashSentenceSrc(c);
    // one line per crash. The stock "fault inside Star Citizen" sentence is left to the label;
    // a sentence that says something about this crash rides after the place
    const extra=src==='verdict'?'':sent, tip=[where,sent].filter(Boolean).join(' \u00b7 ');
    return `<div class="tev crow"><div class="cl1"><span class="td" style="color:${act?'var(--amber)':'#8b9bb4'}">`+
      `${esc(whenStamp(c.at, c.date))}</span>`+
      `<span class="tw" title="${attrEsc(tip)}">${where?esc(where):'&nbsp;'}${extra?`<span class="cs"> \u00b7 ${esc(extra)}</span>`:''}</span>`+
      `<span class="tv" style="color:${act?'var(--amber)':'#8b9bb4'}">${esc(label)}</span>`+
      `<button class="foot-link cdet" data-cdet="${start+i}" aria-expanded="false" aria-label="Details" title="Details">▸</button></div>`+
      crashDetailsHTML(c)+`</div>`;
  }).join('') || `<div class="empty">No crash in this scope matches.</div>`;
  const nav=pages>1 ? `<div class="pager">`+
    `<button class="foot-link" data-cpg="${crashPage-1}" ${crashPage?'':'disabled'}>← Newer</button>`+
    `<span class="pgi">${start+1}–${start+slice.length} of ${fmt(rows.length)}</span>`+
    `<button class="foot-link" data-cpg="${crashPage+1}" ${crashPage<pages-1?'':'disabled'}>Older →</button>`+
    `</div>` : '';
  const sub=crashFilter
    ? `showing ${esc(crashFilter.label||'')} — <button class="foot-link cclr" data-cflt-clear>clear</button>`
    : 'newest first';
  return `<div class="card" style="margin-top:16px"><h3>Every Crash `+
    `<span class="u">— ${sub}</span></h3>`+
    `<div class="tline" id="crashList">${body}${pad}</div>${nav}</div>`;
}
// ---- taking a crash further ----
// There is no public database keyed on Star Citizen's crash codes: the wiki has one
// error-code page (30000) and none for the rest, and the Issue Council is searched by
// symptom, not by exception or by CIG's crash digest. So CSR does NOT pretend to have
// matched your crash to a known bug — it offers a SEARCH, clearly labelled as one, and
// a ready-made report, which is the thing that actually gets a bug fixed.
// navigator.clipboard is unavailable on file:// pages, which is exactly how a saved
// CSR.html gets opened — so there is always a hidden-textarea fallback.
function copyText(text, done){
  const fallback=()=>{
    const ta=document.createElement('textarea');
    ta.value=text; ta.setAttribute('readonly','');
    ta.style.cssText='position:fixed;top:-1000px;opacity:0';
    document.body.appendChild(ta); ta.select();
    let ok=false; try{ ok=document.execCommand('copy'); }catch(e){}
    ta.remove(); done(ok);
  };
  if(navigator.clipboard&&navigator.clipboard.writeText)
    navigator.clipboard.writeText(text).then(()=>done(true), fallback);
  else fallback();
}
// Terms that describe the SYMPTOM someone would actually have filed under. Where a
// crash class is too generic to search usefully, there is deliberately no entry:
// EXCEPTION_ACCESS_VIOLATION just means "the game touched memory it shouldn't have",
// and the 29 of them in this archive are 29 different bugs. Searching that returns
// other people's unrelated crashes, which is worse than offering nothing.
const CRASH_SEARCH={
  STATUS_CRYENGINE_GPU_CRASH:'GPU crash',
  STATUS_CRYENGINE_OUT_OF_SYSMEM:'out of memory',
  STATUS_CRYENGINE_WATCH_DOG:'freeze watchdog',
  STATUS_CRYENGINE_FATAL_ERROR:'fatal error',
};
// The Issue Council is an Apollo app; its deep-link search parameter is not documented
// and could not be confirmed, so CSR links to the project itself rather than shipping a
// ?search= that may quietly be ignored. The term goes on the clipboard instead.
const IC_URL='https://issue-council.robertsspaceindustries.com/projects/STAR-CITIZEN/issues';
function bugReportText(v, c){
  const r=v.rig||{}, L=[];
  L.push(`Build       ${v.build||'—'}${v.patch_label?` (${v.patch_label})`:''}`);
  L.push(`When        ${whenStamp(c.at, c.date)} (local)`);
  L.push(`Crash       ${crashLabel(c.exception)}`);
  L.push(`Exception   ${c.exception||'—'}${c.code?' '+c.code:''}`);
  if(c.digest) L.push(`Digest      ${c.digest}`);
  if(gpuMsgOf(c)) L.push(`Game said   ${gpuMsgOf(c)}`);
  if(c.ws_mb) L.push(`Memory      ${(c.ws_mb/1024).toFixed(1)} GB in use`+
    (c.free_mb!=null?`, ${(c.free_mb/1024).toFixed(1)} GB free`:''));
  if(PHASE_WORD[c.phase]) L.push(`Phase       ${PHASE_WORD[c.phase]}`);
  if(c.where) L.push(`Where       ${c.where}`);
  if(c.ship) L.push(`Ship        ${c.ship}`);
  if(typeof c.into_s==='number') L.push(`Time in     ${fmtInto(c.into_s)}`);
  (c.last_err||[]).forEach((e,i)=>
    L.push(`${i?'            ':'Last errors '}${e.tag} ×${e.n}${e.cls||e.to?` (${[e.cls,e.to&&'→ '+e.to].filter(Boolean).join(' ')})`:''}`));
  if(c.seen>1) L.push(`Frequency   hit this exact signature ${c.seen} times`);
  L.push('');
  if(r.cpu) L.push(`CPU         ${r.cpu}${r.cores?` (${r.cores} threads)`:''}`);
  if(r.gpu) L.push(`GPU         ${r.gpu}${r.vram_mb?` · ${Math.round(r.vram_mb/1024)} GB`:''}`);
  if(r.driver) L.push(`Driver      ${r.driver}${r.api?` (${r.api})`:''}`);
  if(r.ram_mb) L.push(`RAM         ${Math.ceil(r.ram_mb/1024/4)*4} GB`);
  if(r.res) L.push(`Display     ${r.res}`);
  if(r.os_build) L.push(`Windows     ${r.os_build}`);
  L.push('');
  if(CRASH_SEARCH[c.exception])
    L.push(`Search the Issue Council for "${CRASH_SEARCH[c.exception]}" before filing this.`);
  L.push(`(collected from my own client log by CSR — add what you were doing before you submit)`);
  return L.join('\n');
}
// One line of advice for each fault the player can act on. The longer text is CRASH_KIND on
// the Python side, which the bug report uses.
const CRASH_FIX={
  STATUS_CRYENGINE_GPU_CRASH:'Update the driver, or turn off overlays and recorders — Discord, OBS, RTSS, GeForce Experience.',
  STATUS_CRYENGINE_OUT_OF_SYSMEM:'Close background apps; more RAM is the only real fix.',
  STATUS_CRYENGINE_WATCH_DOG:"Often a slow drive or a stalled server; move the game to an SSD if it isn't on one.",
};
// A memory-access violation is the one game bug worth saying more about; the rest use CRASH_KIND.
const gameBugLabel=e=>e==='EXCEPTION_ACCESS_VIOLATION' ? 'Game bug (memory access)' : crashLabel(e);
const shortDay=d=>ddmm(d).slice(0,6);   // 2026-07-11 -> 11-Jul
function crashCausesHTML(v){
  const b=v.crash_breakdown;
  if(!b) return '';
  const tot=b.yours_n+b.game_n;
  const yours=b.yours.map(y=>{
    const when=!y.last ? '' : y.quiet
      ? `<span class="tv cbq" title="${attrEsc(ddmm(y.last))}">none since ${esc(shortDay(y.last))} ✓</span>`
      : `<span class="tv" title="${attrEsc(ddmm(y.last))}">last ${esc(shortDay(y.last))}</span>`;
    const fix=CRASH_FIX[y.exc];
    return `<div class="tev cbrow"><button class="cbtn" data-cbexc="${attrEsc(y.exc)}" data-cblabel="${attrEsc(crashLabel(y.exc))}">`+
      `<span class="td" style="color:var(--amber)">${fmt(y.n)}×</span>`+
      `<span class="tw">${esc(crashLabel(y.exc))}</span>${when}</button>`+
      (fix?`<div class="cbsub">${esc(fix)}</div>`:'')+`</div>`;
  }).join('');
  const game=b.game.map(g=>{
    const lab=gameBugLabel(g.exc);
    const bugs=g.distinct ? (g.distinct===1 ? '1 bug' : fmt(g.distinct)+' distinct bugs') : '';
    const worst=g.worst
      ? `worst: <button class="foot-link cbw" data-cbdg="${attrEsc(g.worst[0])}" data-cblabel="${attrEsc(lab+' '+g.worst[0])}" `+
        `title="Show this one in Every crash">${esc(g.worst[0])} ×${fmt(g.worst[1])}</button>` : '';
    const meta=[bugs,worst].filter(Boolean).join(' · ');
    return `<div class="tev cbrow"><button class="cbtn" data-cbexc="${attrEsc(g.exc)}" data-cblabel="${attrEsc(lab)}">`+
      `<span class="td" style="color:#8b9bb4">${fmt(g.n)}×</span><span class="tw">${esc(lab)}</span></button>`+
      (meta?`<div class="cbsub">${meta}</div>`:'')+`</div>`;
  }).join('');
  const none=t=>`<div class="empty">${t}</div>`;
  const last=b.yours_last ? shortDay(b.yours_last) : '';
  const sum=b.yours_n
    ? `<b>${fmt(b.yours_n)} of ${fmt(tot)}</b> were yours to fix`+
      (last ? (b.yours_quiet ? ` — none of those since ${esc(last)}.` : ` — the last on ${esc(last)}.`) : '.')
    : `All of these are bugs in Star Citizen itself. Nothing on your machine caused them.`;
  return `<div class="card" style="margin-top:16px"><h3>What Has Crashed You `+
    `<span class="u">— ${fmt(tot)} report${tot===1?'':'s'} from the game itself</span></h3>`+
    `<div class="cbcols">`+
    `<div class="cbcol"><div class="cbh">Yours to fix — ${fmt(b.yours_n)}</div>`+
      `<div class="tline">${yours||none('Nothing on your machine caused a crash.')}</div></div>`+
    `<div class="cbcol"><div class="cbh">Star Citizen bugs — ${fmt(b.game_n)}</div>`+
      `<div class="tline">${game||none('None.')}</div></div>`+
    `</div><div class="bsub" style="margin-top:10px">${sum}</div></div>`;
}
function fpsHTML(v){
  const f=v.fps;
  if(!f) return '';
  return kpiRow([
    [icon('pulse'), f.avg, 'Average FPS', `median ${f.median} · across ${fmt(f.n)} sessions`],
    [icon('time'), f.ms+' ms', 'Average frame time', `lower is smoother`],
    [icon('warning'), f.hitch+'%', 'Frames over 50 ms', `the stutters you actually feel`],
  ])+callout(icon('satellite'),
    `A <b>whole-session average</b> written when a level unloads, not a live counter. `+
    `Sessions here range ${f.min}–${f.max} FPS.`);
}
// ---- live watcher status + test controls ----
// Only meaningful in the local app: a standalone CSR.html has no server behind it.
function watchHTML(){
  if(!SERVED) return `<div class="card"><div class="empty">Live monitoring runs in the CSR app.</div></div>`;
  return `<div class="card"><div id="watchBody"><div class="bsub">connecting…</div></div></div>`;
}
// The nav dot is the watcher's only presence outside its own tab: green while CSR is
// tailing, amber and faster while Star Citizen is actively writing a log.
function navLive(w){
  const d=$('#navLive'); if(!d) return;
  const on=!!(SERVED && w && w.on);
  d.classList.toggle('on', on);
  d.classList.toggle('hot', !!(on && w.live));
  if(on) d.title = (w.live ? 'Session live — checking every '+w.poll+'s'
                          : 'Watching your logs — checking every '+w.poll+'s')+
                   (TLM_LINE?'\nTelemetry: '+TLM_LINE:'');
}
let TLM_LINE='';
function tlmLine(t){
  if(!t||t.state==='idle') return '';
  if(t.state==='live') return t.file?'recording':(t.reason==='write'?"can't write the file":'live, not recording');
  if(t.state==='waiting') return 'waiting for the game';
  if(t.state==='off') return t.reason==='schema'?'no schema':(t.reason==='other'?'recording in another CSR window'
    :t.reason==='pass'?'game refused the connection':'off in the game');
  return '';
}
var LAST_WATCH=null;
function renderWatch(w){
  if(w) LAST_WATCH=w;
  navLive(w);
  const el=$('#watchBody'); if(!el||!w) return;
  if(!w.on){ el.innerHTML=`<div class="wscan dead"><div class="wscan-top">`+
    `<span class="wdot"></span><span class="wst">Not watching</span>`+
    `<span class="wsub">nothing is being read</span></div><div class="wtrack"></div></div>`; return; }
  const ago=s=>s<1?'now':(s<60?Math.round(s)+'s':(s<3600?Math.round(s/60)+'m':Math.round(s/3600)+'h'));
  // "seen now ago" — ago() returns the word "now", which doesn't take the suffix.
  const seen=s=>s==null?'':(s<1?'checked just now':'checked '+ago(s)+' ago');
  // When THIS log was last written — the one fact that actually differs per channel.
  // Today's logs get a bare clock time; older ones carry the date, so a channel you
  // last touched in May doesn't read as though it were this morning.
  const MONS=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
  const written=mt=>{
    if(!mt) return '';
    const d=new Date(mt*1000), n=new Date(), p=x=>String(x).padStart(2,'0');
    const clock=p(d.getHours())+':'+p(d.getMinutes());
    return d.toDateString()===n.toDateString() ? clock
      : p(d.getDate())+' '+MONS[d.getMonth()]+' '+clock;
  };
  const lights=(w.channels||[]).map(c=>{
    // w.game===false is authoritative: the game is gone, so nothing is live no matter
    // how fresh the log looks. undefined/null means we couldn't ask — fall back to age.
    const live=c.idle!=null&&c.idle<30&&w.game!==false;
    const cls=!c.exists?'off':(live?'live':'idle');
    const state=!c.exists?'no log':(live?'SESSION LIVE':'idle '+ago(c.idle));
    return `<div class="slight ${cls}"><span class="dot"></span>`+
      `<span class="sn">${esc(c.channel)}</span>`+
      `<span class="sm"><b>${state}</b><br>`+
      (c.exists ? `${fmt(c.kb)} KB${c.mtime?' · written '+esc(written(c.mtime)):''}`
                : 'never written on this PC')+`</span></div>`;
  }).join('');
  // Three states, because "the game is running" and "the log is being written" are
  // different questions and only the pair of them tells you where you are.
  const headline = w.live ? 'Session live — reading as you play'
    : w.game===true ? 'Star Citizen is open — waiting for it to write'
    : w.game===false ? 'Star Citizen is closed — watching for the next session'
    : 'Watching your logs';
  const scan=`<div class="wscan ${w.live?'hot':''}">`+
    `<div class="wscan-top"><span class="wdot"></span>`+
    `<span class="wst">${headline}</span>`+
    `<span class="wsub">every ${w.poll}s</span></div>`+
    `<div class="wtrack"></div></div>`;
  el.innerHTML=scan+
    `<div class="slights">${lights||'<div class="bsub">No channels watched.</div>'}</div>`+
    // "checked N ago" lives here, once: every channel is stat'ed in the same pass, so
    // printing it on each card just repeated one number three times.
    `<div class="wbar"><span>Poll <b>${w.poll}s</b></span>`+
    (w.ago!=null?`<span>All channels <b>${esc(seen(w.ago))}</b></span>`:'')+
    `<span>Events raised <b>${fmt(w.raised)}</b></span>`+
    `<span>Watching for <b>${ago(w.uptime)}</b></span>`+
    (TLM_LINE?`<span>Telemetry: <b>${esc(TLM_LINE)}</b></span>`:'')+`</div>`;
}
// ---- inline confirmation ----
// The button arms into its own confirm rather than opening a modal, so destructive
// actions stay two-step without leaving the terminal look.
function confirmBtn(btn, label, run){
  if(btn.dataset.armed==='1') return;
  const orig=btn.innerHTML, cls=btn.className;
  btn.dataset.armed='1'; btn.innerHTML=label; btn.className=cls+' danger';
  const cancel=document.createElement('button');
  cancel.className='foot-link'; cancel.textContent='Cancel';
  btn.after(cancel);
  let done=false;
  const reset=()=>{ if(done) return; done=true;
    btn.innerHTML=orig; btn.className=cls; delete btn.dataset.armed; cancel.remove(); };
  cancel.onclick=e=>{ e.stopPropagation(); reset(); };
  btn.onclick=e=>{ e.stopPropagation(); reset(); run(); };
  setTimeout(()=>{ if(!done) reset(); }, 8000);
}
// A block the player can paste into Discord. This is how a newcomer gets a baseline
// without CSR ever sending anything anywhere — veterans post theirs, and the numbers
// become comparable because the benchmark index is the game's own normalised score.
function shareText(v){
  const r=v.rig||{}, pi=v.perf_index, oc=v.outcomes||{}, rated=v.outcomes_rated||0;
  const L=[];
  L.push(`— CSR rig & stability card —`);
  if(r.cpu) L.push(`CPU      ${r.cpu}${r.cores?` (${r.cores} threads)`:''}`);
  if(r.gpu) L.push(`GPU      ${r.gpu}${r.vram_mb?` · ${Math.round(r.vram_mb/1024)} GB`:''}`);
  if(r.ram_mb) L.push(`RAM      ${Math.ceil(r.ram_mb/1024/4)*4} GB`);
  if(r.res) L.push(`Display  ${r.res}${r.api?` · ${r.api}`:''}`);
  if(r.driver) L.push(`Driver   ${r.driver}`);
  if(pi) L.push(`SC index CPU ${pi.cpu} / GPU ${pi.gpu}  (game's own launch benchmark, ${fmt(pi.n)} launches)`);
  if(rated>=10) L.push(`Sessions ${fmt(rated)} rated · ${(100-v.rough_pct).toFixed(1)}% ended normally `+
    `(${fmt(oc.crash||0)} crash, ${fmt(oc.backend||0)} back-end)`);
  else if(rated) L.push(`Sessions ${fmt(rated)} rated — too few for a rate`);
  L.push(`Scope    ${scopeLabel()}${v.first?` · ${ddmm(v.first)} → ${ddmm(v.last)}`:''}`);
  if(v.fps) L.push(`FPS      ${v.fps.avg} avg · ${v.fps.ms} ms · ${v.fps.hitch}% frames over 50ms (${fmt(v.fps.n)} sessions)`);
  if(v.last_crash) L.push(`Crashes  ${(v.crash_causes||[]).map(([e,n])=>n+'× '+crashLabel(e)).join(', ')}`);
  return L.join('\n');
}
// A new player has no career to chart, and suppressed percentages tell them nothing.
// For thin scopes CSR answers in words instead — which is what they actually came for.
function newcomerVerdict(v, oc, rated, thin){
  if(!thin) return '';
  const bad=(oc.crash||0)+(oc.backend||0), srv=oc.backend||0;
  let s=`<b>You have ${fmt(rated)} completed session${rated===1?'':'s'} so far</b> — `+
    `not enough for a meaningful percentage, so here it is in plain terms. `;
  if(!bad) s+=`<b>Every one of them ended normally.</b> Nothing so far suggests a problem at your end.`;
  else{
    s+=`<b>${fmt(bad)}</b> ended badly`;
    s+= srv===bad ? `, and <b>all of them were Star Citizen's servers going unresponsive</b> — nothing about your PC caused those, and no upgrade would have prevented them.`
       : (srv ? `; <b>${fmt(srv)}</b> of those was the server side, not your machine.` : `.`);
    s+=` A handful of bad sessions is normal in this game — come back once you have a few dozen and the number will start to mean something.`;
  }
  return callout(icon('profile'), s);
}
// ---- back to the main menu ----
// The thing players describe as "it just booted me to the menu for no reason". Star
// Citizen records it as the PLAYER asking to disconnect, which is why it has never
// shown up in any stat. Since the 2026 builds a deliberate exit to menu leaves the SAME
// trace, so this counts both and is labelled that way — see BOOT_DISCO_RE.
// A dated list with the gap to the entry before it — these arrive in clusters (five in
// one evening, 8 minutes apart), and the gap is what you actually want to see.
function recentHTML(recent){
  if(!(recent||[]).length) return '';
  return `<div class="card" style="margin-top:16px">`+
    `<h3>Most Recent <span class="u">— newest first</span></h3><div class="tline">`+
    recent.map((t,i)=>{
      const p=String(t).split('T');
      const prev=recent[i+1];
      let gap='';
      if(prev){
        const d=(new Date(t)-new Date(prev))/60000;
        gap = d<90 ? `${Math.round(d)} min after the previous one`
            : d<2880 ? `${Math.round(d/60)} h after the previous one` : '';
      }
      return `<div class="tev"><span class="td">${esc(ddmm(p[0]))} ${esc((p[1]||'').slice(0,5))}</span>`+
        `<span class="tw"></span><span class="tv">${esc(gap)}</span></div>`;
    }).join('')+`</div></div>`;
}
function bootsHTML(v){
  const b=v.boots;
  if(!b) return `<div class="card"><div class="empty">No mid-session returns to the main menu in this scope. `+
    `CSR looks for a disconnect that puts you back in the front end while you are still `+
    `playing, followed by more play.</div></div>`;
  const rate=b.per10h!=null ? b.per10h.toFixed(2) : '—';
  const kpis=kpiRow([
    [icon('warning'), fmt(b.n), 'Returns to the menu', 'server drops and exits to menu, together'],
    [icon('time'), rate, 'Per 10 hours played', 'the rate is what to compare'],
    [icon('profile'), b.session_pct+'%', 'Sessions affected', `${fmt(b.sessions)} of your sessions`],
  ]);
  const recent=recentHTML(b.recent);
  // Full width, not half: vbars renders into a viewBox that scales to the container, so
  // a 900px-wide chart squeezed into a half-width column loses its height too and the
  // bars end up as slivers.
  const trend=(b.trend||[]).length>1
    ? `<div style="margin-top:16px">`+
      barsCard('Returns to the Menu per 10 Hours Played','by month — quiet months shown at zero','bootTrend')+
      `</div>`
    : '';
  return kpis+
    callout(icon('satellite'),
      `The game logs every one of these as “Player requested disconnect”, whether the server dropped you or you chose Exit to menu. `+
      `Since the 2026 builds the log can't tell the two apart, so both are counted. If you never use Exit to menu, these are all drops.`)+
    noteFold(`Why drops and exits can't be separated any more`,
      `Up to the 2025 builds the client wrote its own quit request before a deliberate exit, which is how CSR told them apart. In every 2026 build that line comes about 7 s after the disconnect, for drops and exits alike — checked across 274 events and one session where I knew which was which. 4.10 lets you switch shards from the menu, so some of these will be you.`)+
    trend+recent;
}
function softHTML(v){
  const s=v.soft;
  if(!s) return `<div class="card"><div class="empty">No lost-player episodes in this scope. `+
    `CSR looks for the starmap refusing to plot a route because the client has no player entity `+
    `— the line Star Citizen writes when you are stuck in space with no body.</div></div>`;
  const rate=s.per10h!=null ? s.per10h.toFixed(2) : '—';
  const kpis=kpiRow([
    [icon('bug'), fmt(s.n), 'Lost your player', 'episodes — hits 10 min apart or more'],
    [icon('time'), rate, 'Per 10 hours played', 'the rate is what to compare'],
    [icon('profile'), s.session_pct+'%', 'Sessions affected', `${fmt(s.sessions)} of your sessions`],
  ]);
  const recent=recentHTML(s.recent);
  const trend=(s.trend||[]).length>1
    ? `<div style="margin-top:16px">`+
      barsCard('Lost Your Player per 10 Hours Played','by month — quiet months shown at zero','softTrend')+
      `</div>`
    : '';
  return kpis+
    callout(icon('satellite'),
      `Star Citizen doesn't log losing your player as anything. The only line that gives it away is the starmap `+
      `cancelling a route because there is no player to route for, so CSR only sees an episode once you open the `+
      `map or pick a QT target. Close the game without touching the map and it isn't counted. `+
      `This is the server's replication layer breaking, not your PC — relogging is the only fix.`)+
    noteFold(`How this line was picked`,
      `Checked against about 3,700 logs: it appears in none of the clean ones. The other things that session logged — `+
      `LOST ENTITY PTR bursts, quantum drives whose ship “does not exist”, the Replicant unbinding the player — `+
      `all turn up in sessions that played on fine, so none of them can be the trigger.`)+
    trend+recent;
}
const REGION_COLOR={'US East':'#42d0e6','US West':'#5bd1e6','Europe':'#b98bff','Asia':'#f4a92a','Australia':'#4ade80'};
function serversHTML(v){
  const s=v.servers;
  if(!s) return `<div class="card"><div class="empty">No server joins in this scope. `+
    `The log names the server you join from June 2025 onward.</div></div>`;
  const top=s.regions[0]||['—',0,0];
  return kpiRow([
      [icon('satellite'), esc(top[0]), 'Main region', `${Math.round(100*top[1]/s.joins)}% of server joins`],
      [icon('pulse'), fmt(s.shards), 'Servers joined', `${fmt(s.joins)} joins in ${fmt(s.sessions)} sessions`],
      [icon('transfer'), fmt(s.hops), 'Server hops', 'moved to a different server mid-session'],
      [icon('profile'), s.hop_pct+'%', 'Sessions with a hop', `${fmt(s.hop_sessions)} of ${fmt(s.sessions)}`],
    ])+
    callout(icon('satellite'),
      `The region comes from the server ID the game joins: <b>pub_euw1b_…</b> is Europe. A hop is joining a `+
      `different server in the same session — after a 30k, a crash recovery or a shard switch from the menu. `+
      `Rejoining the server you were on isn't counted.`)+
    `<div class="grid2">`+
    cardHTML('Joins by Region','share of '+fmt(s.joins)+' joins','regionChart')+
    ((A().order||[]).length>1 ? barsCard('Sessions with a Hop, by Patch','% of sessions that joined a server','hopsByPatch')
      : '<div class="card"><div class="empty">Only one patch in this scope.</div></div>')+
    `</div>`;
}
const invCls=p=>p>=100?'bad':(p>=80?'warn':'');
const invColor=p=>p>=100?'#ff5468':(p>=80?'#ff9147':'var(--cyan)');
function inventoryHTML(v){
  const i=v.inventory;
  if(!i) return `<div class="card"><div class="empty">No inventory readings in this scope.</div></div>`;
  const h=i.home, rq=i.req, hd=i.hard;
  const hp = h ? Math.round(h.pct) : 0;
  // the headline is the last full load. A newer session that loaded only part of it is
  // named under it
  const pctTile = h ? [icon('cargo'), hp+'%', 'Home inventory full',
      `${fmt(h.used)} of ${fmt(h.cap)} SCU · ${esc(h.name)}${h.date?' · '+ddmm(h.date):''}`+
      (h.latest?`<br><span class="invpart">${h.latest.date?ddmm(h.latest.date)+' ':''}loaded only ${fmt(h.latest.used)} SCU</span>`:''), invCls(hp)]
    : [icon('cargo'), 'N/A', 'Home inventory full', 'no capacity reading here', 'na'];
  const sorts = h ? h.sorts : [0,0];
  const sortTile = [icon('transfer'), fmt(sorts[1]), 'Failed sorts', `${fmt(sorts[0])} worked`,
    sorts[1] ? 'bad' : ''];
  const reqTile = rq ? [icon('system'), fmt(rq.kb)+' KB', 'Largest inventory request',
      `${rq.pct}% of the 1 MB cap${rq.date?' · '+ddmm(rq.date):''}`, invCls(rq.pct)]
    : [icon('system'), 'N/A', 'Largest inventory request', 'none over budget here', 'na'];
  const hardTile = [icon('warning'), fmt(hd[0]), 'Operations dropped over 1 MB',
    hd[0] ? `last ${ddmm(hd[1])}` : 'none dropped', hd[0] ? 'bad' : ''];
  const pt = h && h.partial;
  const partTile = pt ? [icon('pulse'), fmt(pt[0]), 'Partial loads',
      pt[0] ? `${fmt(pt[0])} of ${fmt(pt[1])} sessions · last ${ddmm(pt[2])}` : `none in ${fmt(pt[1])} sessions`, pt[0] ? 'warn' : '']
    : [icon('pulse'), 'N/A', 'Partial loads', 'no capacity reading here', 'na'];
  return kpiRow([pctTile, partTile, sortTile, reqTile, hardTile])+
    callout(icon('cargo'),
      `Over <b>100%</b> the game counts the inventory as overloaded. Sort sends the whole inventory in one request `+
      `and fails once that request is too big. Anything over 1 MB is dropped.`+
      (i.rewards ? ` Reward items announced in this scope: <b>${fmt(i.rewards)}</b>.` : ''))+
    (h && h.series.length ? cardHTML('Home Inventory per Session',
        `% full, last ${fmt(h.series.length)} sessions that read it · grey: partial load`,'invBySession')+
        noteFold(`The game logs your home inventory only when you move an item, and only what it has loaded by then. Sometimes that's part of it. Partial loads are grey and skipped.`,
          `A reading counts as partial when the highest reading in the week before it and the highest in the week after are both at least twice as big. The newest reading has no week after yet and is judged on the one before it. A real clear-out stays low afterwards and isn't flagged.`)
      : '<div class="card"><div class="empty">No capacity readings in this scope.</div></div>')+
    (i.others.length ? barsCard('Other Locations','highest % full in the last week each was read','invOthers')
      : '<div class="card"><div class="empty">No other inventories read.</div></div>');
}
// Loading screens: the game logs how long each one stayed up. PU = Stanton, Pyro, Nyx.
const loadSecs=x=>x===null||x===undefined ? '—'
  : x>=3600 ? Math.floor(x/3600)+'h '+String(Math.floor(x%3600/60)).padStart(2,'0')+'m'
  : (x>=60 ? Math.floor(x/60)+'m '+String(Math.round(x%60)).padStart(2,'0')+'s' : Math.round(x)+'s');
function loadingHTML(v){
  const l=v.loading;
  if(!l) return `<div class="card"><div class="empty">No loading screens in this scope.</div></div>`;
  const sl=l.slowest;
  return kpiRow([
      [icon('time'), loadSecs(l.median), 'Median PU load', l.n ? `p90 ${loadSecs(l.p90)} · ${fmt(l.n)} loads` : 'no PU loads here'],
      [icon('warning'), sl?loadSecs(sl[0]):'—', 'Slowest PU load', sl?`${sl[1]?ddmm(sl[1])+' · ':''}${esc(sl[2])}`:'no PU loads here'],
      [icon('pulse'), (l.total_s/3600).toFixed(1)+'h', 'On loading screens', 'every destination, menu included'],
      [icon('system'), loadSecs(l.login_med), 'Launch to login', l.login_n ? `median of ${fmt(l.login_n)} launches` : 'no login logged'],
    ])+
    callout(icon('time'),
      `The game logs how long each loading screen stayed up. Hung screens over 15 min are left out`+
      (l.hung ? `, ${fmt(l.hung)} here` : '')+`.`)+
    `<div class="grid2">`+
    barsCard('Median Load by Destination','seconds','loadByDest')+
    ((A().order||[]).length>1 ? barsCard('Median PU Load by Patch','seconds','loadByPatch')
      : '<div class="card"><div class="empty">Only one patch in this scope.</div></div>')+
    `</div>`;
}
// One renderer, two tabs: `STAB` picks which half of System & Stability to draw.
// which Stability page is open, kept in this browser
var SV=(()=>{ let o={}; try{ o=JSON.parse(localStorage.getItem('csr_stab_view')||'{}')||{}; }catch(e){} return {page:o.page||'overview'}; })();
function svSave(){ try{ localStorage.setItem('csr_stab_view', JSON.stringify(SV)); }catch(e){} }
function secStability(v){ return secSystem(v, true); }
function secSystem(v, STAB){
  const r=v.rig||{}, pi=v.perf_index, oc=v.outcomes||{}, rated=v.outcomes_rated||0;
  const rend=v.renderer||{}, rendTotal=Object.values(rend).reduce((a,b)=>a+b,0);
  const rendSub=rendTotal ? Object.entries(rend).sort((a,b)=>b[1]-a[1])
    .map(([k,n])=>`${k} ${Math.round(100*n/rendTotal)}%`).join(' · ') : '';

  // ---- 01 machine ----
  const specs = `<div class="specs">`+
    specRow('Processor', r.cpu, r.cores?`${r.cores} logical cores`:'')+
    specRow('Graphics', r.gpu, gbz(r.vram_mb)?`${gbz(r.vram_mb)} video memory`:'')+
    specRow('System memory', gbz(r.ram_mb,4))+
    specRow('Display mode', r.res)+
    specRow('Renderer', r.api, rendSub)+
    specRow('GPU driver', r.driver, r.api?`as reported by ${r.api}`:'')+
    specRow('Windows build', r.os_build)+
    specRow('DLSS', r.dlss)+
    `</div>`;
  // History lives behind a fold: it's reference material you consult occasionally,
  // not something worth pushing the specs off the screen every visit.
  const fold=(title,count,body)=>`<details class="fold"><summary><b>${title}</b>`+
    `<span class="cnt">${count}</span></summary><div class="foldbody">${body}</div></details>`;
  const changes=(v.rig_changes||[]);
  const changeCard = changes.length
    ? fold('Changes over time', changes.length+(changes.length===1?' change':' changes'),
        `<div class="tline">`+changes.slice().reverse().map(([d,what,snap])=>
          `<div class="tev"><span class="td">${ddmm(d)}</span><span class="tw">${esc(what.join(', '))}</span>`+
          `<span class="tv">${esc([snap.res, gbz(snap.ram_mb,4), snap.os_build].filter(Boolean).join(' · '))}</span></div>`).join('')+
        `</div>`)
    : '';
  const drivers=(v.drivers||[]);
  const driverCard = drivers.length>1
    ? fold('GPU driver history', drivers.length+' versions',
        `<div class="tline">`+drivers.slice().reverse().map(([api,dv,f,l,n])=>
          `<div class="tev"><span class="td">${ddmm(f)}</span>`+
          `<span class="tw">${esc(dv)} <span class="u">${esc(api)}</span></span>`+
          `<span class="tv">${fmt(n)} session${n===1?'':'s'}</span></div>`).join('')+
        `</div>`)
    : '';

  // ---- 02 stability ----
  // A percentage off a handful of sessions is noise dressed up as a finding — one
  // crash in three logs is not "33% unstable". Below the threshold we show the raw
  // count instead of a rate.
  const MIN_RATE=10, thin=rated<MIN_RATE;
  const okPct=(100-v.rough_pct).toFixed(1)+'%';
  const stabKpis = rated ? kpiRow([
    [icon('yes'), thin?`${fmt(oc.clean||0)}/${fmt(rated)}`:okPct, 'Sessions ended normally',
      thin?`too few rated sessions for a rate`:`${fmt(oc.clean||0)} of ${fmt(rated)}`],
    [icon('bug'), fmt(oc.crash||0), 'Crashes', `the game reported these itself`],
    [icon('warning'), fmt(oc.died||0), 'Died without a report', `kill, power loss, or driver reset`],
    [icon('satellite'), fmt(oc.backend||0), 'Back-end unresponsive', `CIG services, not your PC`],
  ]) : '';
  // Sessions archived before CSR read exit codes, whose logs Star Citizen has since
  // deleted, can never be classified. Saying so is better than quietly shrinking the base.
  const unk=oc.unknown||0;
  const unkNote = unk ? ` <b>${fmt(unk)} older session${unk===1?'':'s'}</b> in this scope `+
    `predate this feature and their logs are gone, so they can’t be rated — they’re excluded, not assumed good.` : '';
  const stabNote = callout(icon('warning'),
    `<b>Crashes</b> are ones the game reported itself. <b>Died without a report</b> means the log just stops `+
    `— kill, power loss, or a driver reset. <b>Back-end</b> is CIG's servers, not your PC.`+unkNote);

  // ---- 03 benchmark ----
  const benchKpis = pi ? kpiRow([
    [icon('system'), pi.cpu, 'CPU index', `range ${pi.cpu_min}–${pi.cpu_max}`],
    [icon('display'), pi.gpu, 'GPU index', `range ${pi.gpu_min}–${pi.gpu_max}`],
    [icon('pulse'), fmt(pi.n), 'Launches benchmarked', `higher is faster`],
  ]) : `<div class="card"><div class="empty">No launch benchmark recorded in this scope.</div></div>`;
  // Framed as a COMPARABLE SCORE, not a trend. Measured across this archive, the
  // index cannot resolve driver changes (±1–2%) or renderer changes (sign flips
  // between patches) against a per-launch spread of ~250 points. Presenting the
  // per-patch line as a trend would invite a conclusion the measurement can't carry.
  const benchNote = callout(icon('scales'),
    `Not a frame-rate — a hardware score, comparable <b>between machines</b> but too noisy to `+
    `compare against itself`+
    (pi&&pi.n>=5&&pi.gpu_max>pi.gpu_min?`: the same hardware here scores <b>${pi.gpu_min}–${pi.gpu_max}</b>`:'')+
    `. Read the average, ignore small moves.`);

  // ---- "is it me, or was it the game?" ----
  // The most useful thing this data can tell a newcomer: patches differ enormously,
  // and the patch you happened to start on colours your whole impression of SC.
  const pv=(A().patches)||{}, ranked=(A().order||[])
    .map(k=>({k, p:pv[k]})).filter(x=>x.p && (x.p.outcomes_rated||0)>=MIN_RATE)
    .map(x=>({k:x.k, pct:x.p.rough_pct||0, n:x.p.outcomes_rated}));
  let ctx='';
  if(ranked.length>=2){
    const best=ranked.reduce((a,b)=>b.pct<a.pct?b:a), worst=ranked.reduce((a,b)=>b.pct>a.pct?b:a);
    const here=ranked.find(x=>x.k===current);
    ctx = callout(icon('scales'),
      `<b>How rough a patch feels is mostly the patch, not your PC.</b> On this same machine `+
      `<b>${pLabel(worst.k)}</b> ended badly <b>${worst.pct}%</b> of the time, while `+
      `<b>${pLabel(best.k)}</b> managed <b>${best.pct}%</b> — a ${(worst.pct/Math.max(best.pct,0.1)).toFixed(0)}× `+
      `difference with nothing changed at your end.`+
      (here?` You're looking at <b>${pLabel(here.k)}</b> at <b>${here.pct}%</b>.`:'')+
      ` If you started playing during a bad one, that was the build — not something you did wrong.`);
  }

  const hasPatchTrend=(A().order||[]).length>1;
  const st=(C()||{}).settings;
  const shareCard = `<div class="card" style="margin-top:16px"><h3>Share Your Setup `+
    `<span class="u">— paste into Discord so others have something to compare against</span></h3>`+
    `<div class="bsub">Nothing is uploaded. CSR has no server — this is just text for you to copy.</div>`+
    `<div class="sharebox"><textarea id="shareTxt" readonly></textarea>`+
    `<button class="foot-link" id="shareCopy" style="margin-top:9px">${icon('export')} Copy to clipboard</button>`+
    `</div></div>`;

  // Order tells a story: the rig you play on → what CSR is watching right now → what
  // broke → how often it breaks. Live monitoring used to sit above Your machine and
  // three groups away from Crashes, which read as two unrelated features.
  // Split in two tabs at 8 groups: the machine you play on barely changes, while the
  // stability side is live and is what you open CSR to check. Mixing them meant
  // scrolling past your CPU model to find out what crashed you an hour ago.
  // Stability is one page at a time, picked from a menu down the left. The live watcher
  // sits on every page as one line.
  let stabHTML='';
  if(STAB){
    const b=v.boots, sf=v.soft, sv=v.servers, inv=v.inventory, lc=v.last_crash;
    const PAGES=['overview','crashes','menu','lost','outcomes','servers','inventory'];
    if(!PAGES.includes(SV.page)) SV.page='overview';
    const hp=inv&&inv.home?Math.round(inv.home.pct):null, top=sv&&sv.regions&&sv.regions[0];
    const it=(page,ic,label,n,cls)=>[`data-sv="${page}"`, icon(ic), label, n, cls, SV.page===page];
    const CAP={overview:'Headline numbers, your last crash and what has crashed you', crashes:'What Star Citizen said went wrong',
      menu:'Returned to the front end mid-session and carried on. A server drop or an exit to menu.',
      lost:'The game kept running but your client had no player entity. No body, nothing responds.',
      outcomes:'How your sessions ended', servers:'Which region you played on, and how often you changed server mid-session',
      inventory:'How full your home inventory is, and whether Sort still works'};
    const nav=snavHTML([it('overview','overview','Overview',''), it('crashes','bug','Crashes',fmt(oc.crash||0)), '|',
      it('menu','quit','Back to Menu',b?fmt(b.n):'0',b&&b.n?'warn':'ok'),
      it('lost','space','Lost Player',sf?fmt(sf.n):'0',sf&&sf.n?'warn':'ok'), '|',
      it('outcomes','pulse','Outcomes',rated?(thin?`${fmt(oc.clean||0)}/${fmt(rated)}`:okPct):''),
      it('servers','satellite','Servers',top?top[0]:''), it('inventory','cargo','Inventory',hp!=null?hp+'%':'',hp!=null?invCls(hp):'')],
      'Stability', CAP[SV.page]);
    const rough=hasPatchTrend?barsCard('Rough Sessions by Patch','% ending badly','roughByPatch')
      :'<div class="card"><div class="empty">Only one patch in this scope.</div></div>';
    let body='';
    if(SV.page==='overview') body=(rated?kpiRow([
        [icon('yes'), thin?`${fmt(oc.clean||0)}/${fmt(rated)}`:okPct, 'Sessions ended normally', thin?'too few rated sessions for a rate':`${fmt(oc.clean||0)} of ${fmt(rated)}`],
        [icon('bug'), fmt(oc.crash||0), 'Crashes', lc&&lc.date?`last ${ddmm(lc.date)}`:'the game reported these itself'],
        [icon('no'), b&&b.per10h!=null?b.per10h.toFixed(2):'0', 'Back to menu per 10 h', b?`${fmt(b.n)} in all`:'none in this scope'],
        [icon('satellite'), sv?sv.hop_pct+'%':'N/A', 'Sessions with a server hop', sv?`${fmt(sv.hop_sessions)} of ${fmt(sv.sessions)}`:'no server joins here', sv?'':'na'],
      ]):'')+`<div class="grid2 stov">${lastCrashHTML(v)}${rated?rough:''}</div>`+crashCausesHTML(v)+NOTE;
    else if(SV.page==='crashes') body=lastCrashHTML(v)+crashCausesHTML(v)+crashListHTML(v);
    else if(SV.page==='menu') body=bootsHTML(v);
    else if(SV.page==='lost') body=softHTML(v);
    else if(SV.page==='servers') body=serversHTML(v);
    else if(SV.page==='inventory') body=inventoryHTML(v);
    else body=(rated ? stabKpis+ctx+newcomerVerdict(v,oc,rated,thin)+stabNote+
        `<div class="grid2">`+cardHTML('How Sessions Ended','share of '+fmt(rated)+' sessions','outcomeChart')+rough+`</div>`
        : `<div class="card"><div class="empty">No completed sessions rated yet.</div></div>`);
    stabHTML=metaLine(v)+`<div class="lstrip">${watchHTML()}</div>`+nav+`<div class="spage" id="stMain">${body}</div>`;
  }
  $('#content').innerHTML = STAB ? stabHTML : (metaLine(v)+
    group(1,'system','Your Machine','What the game reports your rig as',
      specs+changeCard+driverCard)+
    group(2,'yes','Configuration Check','What you are running, and anything measurably wrong',
      settingsHTML(st)+
      `<div style="margin-top:16px">`+healthHTML(r,st)+`</div>`+
      `<div style="margin-top:16px">`+settingsAdvice(v)+`</div>`)+
    group(3,'pulse','Performance','Frame rate the game recorded for itself',
      fpsHTML(v) || `<div class="card"><div class="empty">No frame-rate statistics in this scope.</div></div>`)+
    group(4,'time','Loading Screens','How long each screen stayed up, and the launch before it',
      loadingHTML(v))+
    group(5,'system','Hardware Score','Star Citizen’s own benchmark — comparable between machines',
      benchKpis+benchNote+
      (pi&&hasPatchTrend?`<div style="margin-top:16px">`+
        barsCard('Score per Patch','differences this small are noise','gpuByPatch')+`</div>`:'')+
      shareCard)+
    `${NOTE}`);

  // ---- apply / revert settings (app mode only) ----
  const msg=(t,bad)=>{ const e=$('#setMsg'); if(e){ e.innerHTML=t; e.style.color=bad?'#ff5468':'var(--dim)'; } };
  // Every write is two-step: the button arms itself into a confirm, and the file is
  // copied to an undo point before the change lands.
  document.querySelectorAll('.setact').forEach(b=>{
    b.onclick=()=>confirmBtn(b, 'Confirm', async ()=>{
      const k=b.dataset.k, val=b.dataset.v;
      b.disabled=true; msg('Applying…');
      try{
        const r=await fetch('/api/settings-apply',{method:'POST',
          body:JSON.stringify({channel:currentChannel, changes:{[k]:+val}})});
        const j=await r.json();
        if(!j.ok){ msg(esc(j.error||j.msg||'could not apply'), true); b.disabled=false; return; }
        const ch=Object.entries(j.applied||{}).map(([kk,[a,bb]])=>`${esc(kk)}: ${a} → ${bb}`).join(', ');
        msg(`${esc(j.msg)}${ch?` (${ch})`:''} · restart Star Citizen to see it`);
        setTimeout(()=>location.reload(), 1500);
      }catch(e){ msg('Could not reach CSR.', true); b.disabled=false; }
    });
  });
  document.querySelectorAll('.setrevert').forEach(b=>{
    b.onclick=()=>confirmBtn(b, 'Confirm restore', async ()=>{
      b.disabled=true; msg('Restoring…');
      try{
        const r=await fetch('/api/settings-revert',{method:'POST',
          body:JSON.stringify({channel:currentChannel, which:b.dataset.which})});
        const j=await r.json();
        msg(esc(j.msg||''), !j.ok);
        if(j.ok) setTimeout(()=>location.reload(), 1500); else b.disabled=false;
      }catch(e){ msg('Could not reach CSR.', true); b.disabled=false; }
    });
  });

  if(STAB) document.querySelectorAll('#content [data-sv]').forEach(b=>b.onclick=()=>{ SV.page=b.dataset.sv; svSave(); render(); snavSettle(); });
  if(STAB && LAST_WATCH) renderWatch(LAST_WATCH);
  if(SERVED) pollStatus();          // fills the Live monitoring card immediately
  document.querySelectorAll('[data-cpg]').forEach(b=>{
    b.onclick=()=>{ crashPage=+b.dataset.cpg; render();
      const el=$('#crashList'); if(el) scrollToY(el.getBoundingClientRect().top+window.pageYOffset-160); };
  });
  document.querySelectorAll('[data-cdet]').forEach(b=>{
    b.onclick=()=>{
      const d=b.closest('.tev').querySelector('.cdt'); if(!d) return;
      const open=d.hidden; d.hidden=!open;
      b.setAttribute('aria-expanded', String(open)); b.textContent=open?'▾':'▸';
    };
  });
  document.querySelectorAll('[data-cflt-clear]').forEach(b=>{ b.onclick=()=>setCrashFilter(null); });
  document.querySelectorAll('[data-cbexc]').forEach(b=>{
    b.onclick=()=>setCrashFilter({kind:'exc', val:b.dataset.cbexc, label:b.dataset.cblabel});
  });
  document.querySelectorAll('[data-cbdg]').forEach(b=>{
    b.onclick=()=>setCrashFilter({kind:'digest', val:b.dataset.cbdg, prefix:true, label:b.dataset.cblabel});
  });
  const bug=$('#bugCopy');
  if(bug && v.last_crash) bug.onclick=()=>{
    copyText(bugReportText(v, v.last_crash), ok=>{
      const m=$('#bugMsg');
      if(m) m.innerHTML = ok
        ? `Copied. Paste it into an <b>Issue Council</b> report and add what you were doing.`
        : `Could not reach the clipboard — select the text manually.`;
      bug.innerHTML=icon(ok?'yes':'no')+(ok?' Copied':' Copy failed');
      setTimeout(()=>{ bug.innerHTML=icon('export')+' Copy a bug report'; },2200);
    });
  };
  // Monthly rate bars for an episode block (menu drops, lost players): same shape,
  // same thresholds, only the noun in the hover differs.
  const episodeTrend=(el, blk, noun)=>{
    if(!el || !blk || (blk.trend||[]).length<2) return;
    const MONS=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
    const lbl=k=>{ const p=k.split('-'); return (MONS[+p[1]-1]||p[1])+' '+p[0].slice(2); };
    vbars(el, blk.trend.map(([k,rate,n,h])=>({
      label:lbl(k), value:rate, disp:rate.toFixed(2),
      full:`${lbl(k)} — ${n} ${noun}${n===1?'':'s'} in ${h} h played`,
      color:rate>=3?'#ff5468':(rate>=1?'#ff9147':'var(--cyan)')})),
      {h:250, w:Math.max(560, blk.trend.length*74), maxbw:54, fmtY:x=>x.toFixed(1)});
  };
  episodeTrend($('#bootTrend'), v.boots, 'drop');
  episodeTrend($('#softTrend'), v.soft, 'episode');
  if(STAB && v.servers){
    const rc=$('#regionChart');
    if(rc) splitbar(rc, v.servers.regions.map(([k,n])=>({label:k, value:n, color:REGION_COLOR[k]||'#8b9bb4'})),
      {big:esc(v.servers.regions[0][0]), small:'main region'});
    const hb=$('#hopsByPatch');
    if(hb){
      // same floor as the rough-sessions chart: a patch with a handful of sessions can't carry a %
      const series=patchSeries(p=>{
        const q=p.servers; if(!q || q.sessions<MIN_RATE) return null;
        return {value:q.hop_pct, disp:q.hop_pct+'%', n:q.sessions};
      });
      if(!series.length) hb.innerHTML='<div class="empty">Not enough sessions per patch yet.</div>';
      else vbars(hb, series.map(s=>({...s, full:`${s.full} — ${s.disp} of ${fmt(s.n)} sessions`,
          color:s.value>=40?'#ff9147':'var(--cyan)'})),
        {h:230, w:Math.max(460, series.length*70), maxbw:48, fmtY:x=>Math.round(x)+'%'});
    }
  }
  if(STAB && v.inventory){
    const i=v.inventory, im=$('#invBySession');
    if(im && i.home){
      // one bar per session, a date under every few. Partial loads grey
      const se=i.home.series, every=Math.max(1, Math.ceil(se.length/14));
      const lbl=d=>d?ddmm(d).slice(0,6):'';
      vbars(im, se.map(([d,p,u,part],k)=>({label:k%every===0?lbl(d):'', value:p, disp:Math.round(p)+'%',
          full:`${d?ddmm(d):''} — ${fmt(u)} SCU${part?', partial load':''}`, color:part?'#5f6b7d':invColor(p)})),
        {h:240, w:Math.max(640, se.length*13), maxbw:10, fmtY:x=>Math.round(x)+'%'});
    }
    const io=$('#invOthers');
    if(io) hbars(io, i.others.map(([n,p,d])=>({label:n, value:p, disp:Math.round(p)+'%', color:invColor(p),
      title:d?ddmm(d):''})));
  }
  if(!STAB && v.loading){
    const bd=$('#loadByDest');
    if(bd) hbars(bd, v.loading.by_dest.map(([k,n,med])=>({label:k, value:med, disp:loadSecs(med),
      title:`${fmt(n)} load${n===1?'':'s'}`})));
    const lp=$('#loadByPatch');
    if(lp){
      const series=patchSeries(p=>{
        const q=p.loading; if(!q || q.n<MIN_RATE) return null;
        return {value:q.median, disp:loadSecs(q.median), n:q.n};
      });
      if(!series.length) lp.innerHTML='<div class="empty">Not enough loads per patch yet.</div>';
      else vbars(lp, series.map(s=>({...s, full:`${s.full} — ${fmt(s.n)} loads`, color:'var(--cyan)'})),
        {h:230, w:Math.max(460, series.length*70), maxbw:48, fmtY:x=>Math.round(x)+'s'});
    }
  }
  const sx=$('#shareTxt');
  if(sx){
    sx.value=shareText(v);
    const btn=$('#shareCopy');
    if(btn) btn.onclick=()=>{
      sx.select();
      const done=()=>{ btn.innerHTML=icon('yes')+' Copied'; setTimeout(()=>{ btn.innerHTML=icon('export')+' Copy to clipboard'; },1800); };
      // execCommand fallback matters here: navigator.clipboard is unavailable on
      // file:// pages, which is exactly how the standalone CSR.html gets opened.
      if(navigator.clipboard&&navigator.clipboard.writeText)
        navigator.clipboard.writeText(sx.value).then(done,()=>{ try{document.execCommand('copy');done();}catch(e){} });
      else { try{ document.execCommand('copy'); done(); }catch(e){} }
    };
  }
  if(rated && STAB && $('#outcomeChart')){
    splitbar($('#outcomeChart'), [
      {label:'Normal exit', value:oc.clean||0, color:'#4ade80'},
      {label:'Crash (reported)', value:oc.crash||0, color:'#ff5468'},
      {label:'Died, no report', value:oc.died||0, color:'#c2557a'},
      {label:'Back-end down', value:oc.backend||0, color:'#ff9147'},
      {label:'Other', value:oc.other||0, color:'#8b9bb4'},
    ].filter(p=>p.value>0), {big:thin?`${oc.clean||0}/${rated}`:(100-v.rough_pct).toFixed(0)+'%',
                             small:'ended normally'});
  }
  if(rated && STAB && $('#roughByPatch')){
    if(hasPatchTrend){
      // Same rule per bar: a patch you launched three times can't carry a percentage.
      const all=patchSeries(p=>{
        const n=p.outcomes_rated||0; if(!n) return null;
        return {value:p.rough_pct||0, disp:(p.rough_pct||0)+'%', n};
      });
      const series=all.filter(s=>s.n>=MIN_RATE), dropped=all.length-series.length;
      const el=$('#roughByPatch');
      if(!series.length){ el.innerHTML='<div class="empty">Not enough rated sessions per patch yet.</div>'; }
      else{
        vbars(el, series.map(s=>({...s,
          full:`${s.full} — ${s.disp} of ${fmt(s.n)} sessions ended badly`,
          color:s.value>=20?'#ff5468':(s.value>=10?'#ff9147':'var(--cyan)')})),
          {h:230, w:Math.max(460, series.length*70), maxbw:48, fmtY:x=>Math.round(x)+'%'});
        // Never drop bars silently — a shorter chart would otherwise read as "no such patch".
        if(dropped) el.insertAdjacentHTML('beforeend',
          `<div class="bsub" style="margin-top:8px">${dropped} patch${dropped===1?'':'es'} hidden `+
          `— fewer than ${MIN_RATE} rated sessions.</div>`);
      }
    }
  }
  if(pi&&hasPatchTrend&&!STAB){
    const series=patchSeries(p=>{
      const q=p.perf_index; if(!q) return null;
      return {value:q.gpu, disp:String(q.gpu), lo:q.gpu_min, hi:q.gpu_max, n:q.n};
    });
    vbars($('#gpuByPatch'), series.map(s=>({...s,
      full:`${s.full} — avg ${s.disp} across ${fmt(s.n)} launches (spread ${s.lo}–${s.hi})`})),
      {h:230, w:Math.max(460, series.length*70), maxbw:48});
  }
}

function secOrgs(v){
  const orgs=(A().orgs||[]).map(o=>{
    const logo = o.logo?`<img src="${o.logo}">`:`<div class="ologo">${o.kind==='main'?icon('hall'):icon('members')}</div>`;
    const kind = o.kind==='main'?'<span class="kind-main">Main org</span>':'<span class="kind-aff">Affiliate</span>';
    const mem = o.members?`<div class="obadge"><div class="k">Members</div><div class="m">${fmt(+o.members)}</div></div>`:'';
    const rank = o.rank?` · ${esc(o.rank)}`:'';
    const nm = o.sid && o.sid!=='REDACTED' ? link(orgURL(o.sid), esc(o.name||o.sid)+' ↗','lk') : esc(o.name||'Redacted');
    return `<div class="org-card">${logo}<div><div class="oname">${nm}</div><div class="osub">${kind} · [${esc(o.sid)}]${rank}</div></div>${mem}</div>`;
  }).join('') || '<div class="empty">No public orgs found.</div>';
  $('#content').innerHTML =
    group(1,'profile','Citizen Record','Your public RSI profile',profileHTML())+
    group(2,'orgs','Organizations','Public affiliations, as anyone can see them on RSI',
      `<div class="orgs">${orgs}</div>`)+
    `<div class="note">This is the same public information any player can see on your RSI profile — including affiliate orgs, which is how someone can spot an affiliation you didn't announce.</div>`;
}

// ==== NAV + PATCH ORCHESTRATION ====
let section='overview';
function view(){ return current==='all' ? A().career : ((A().eras||{})[current] || A().patches[current] || A().career); }
function render(){
  updateScopePill();
  $('#secTitle').textContent=SECTIONS[section].title;
  const sb=$('#secScope');
  if(sb){ sb.textContent = pLabel(current);
    sb.classList.toggle('patch', current!=='all'); }
  renderLimitedNote();
  SECTIONS[section].fn(view());
  tabify();
  buildToc();
  renderPinMenu();
  bpDrawerRefresh();
}
// "On this page": the open tab's groups in the sidebar, the one in view lit. Only for
// tabs with three or more groups. CSS hides it on the icon rail and on short windows.
function buildToc(){
  const el=$('#sideToc'); if(!el) return;
  const gs=[...document.querySelectorAll('#content .gsec[id]')];
  if(gs.length<3 || $('#content .snav')){ el.hidden=true; el.innerHTML=''; return; }
  el.innerHTML='<div class="toc-h">On This Page</div>'+gs.map(g=>
    `<button type="button" data-g="${g.id}"><i>${esc((g.querySelector('.gnum')||{}).textContent||'')}</i>`+
    `${esc((g.querySelector('.gt')||{}).textContent||'')}</button>`).join('');
  el.hidden=false;
  el.querySelectorAll('button').forEach(b=>b.onclick=()=>{
    const g=document.getElementById(b.dataset.g); if(!g) return;
    const tb=document.querySelector('.topbar');
    scrollToY(g.getBoundingClientRect().top+window.pageYOffset-(tb?tb.offsetHeight:0)-12);
  });
  tocSpy();
}
function tocSpy(){
  const el=$('#sideToc'); if(!el||el.hidden) return;
  const gs=[...document.querySelectorAll('#content .gsec[id]')]; if(!gs.length) return;
  const tb=document.querySelector('.topbar'), line=(tb?tb.offsetHeight:0)+40;
  let cur=gs[0].id;
  for(const g of gs){ if(g.getBoundingClientRect().top<=line) cur=g.id; else break; }
  if(window.innerHeight+window.pageYOffset>=document.documentElement.scrollHeight-4) cur=gs[gs.length-1].id;
  el.querySelectorAll('button').forEach(b=>b.classList.toggle('on', b.dataset.g===cur));
}
window.addEventListener('scroll', tocSpy, {passive:true});
// banner shown when the current view includes sessions from a game build that
// logged far less than usual (playtime counts; weapons/kills/missions may be missing)
function renderLimitedNote(){
  const el=$('#limitedNote'); if(!el) return;
  const v=view(); const n=(v&&v.limited_sessions)||0;
  if(n>0){
    const h=(v.limited_hours||0), s=n>1?'s':'', those=n>1?'those sessions':'that session';
    el.style.display='';
    el.innerHTML=`${icon('warning')} <b>Limited data</b> — ${fmt(n)} session${s} (${h} h) ran on a game `+
      `build that logged less than usual (seen on some 4.10 PTU builds). The playtime is `+
      `counted, but weapons, kills, ships and missions from ${those} weren't recorded in the log.`;
  } else { el.style.display='none'; }
}

// patch selector (dropdown — saves horizontal space vs a row of tabs), plus a
// ‹ › stepper so you can walk patches without opening the list every time.
// eras first (since the wipe, the career, before the wipe), then every patch
const scopeList = () => { const e=Object.keys(A().eras||{});
  return e.filter(k=>k.startsWith('since-')).concat(['all'], e.filter(k=>k.startsWith('pre-')), A().order||[]); };
function renderPatches(){
  const sel=$('#patchSel'); if(!sel) return;
  // A <select> is as wide as its WIDEST option, so "Career (all patches)" and
  // "Patch 4.1" were setting the width of the whole control. The field is captioned
  // PATCH directly above it, so the word is redundant inside every row.
  let h='';
  scopeList().forEach(p=>{
    if(p==='all'||isEra(p)){ h+=`<option value="${p}">${pLabel(p)}</option>`; return; }
    const v=pBuild(p); h+=`<option value="${p}">${pShort(p)}${v?' · '+v:''}</option>`; });
  sel.innerHTML=h; sel.value=current;
  const L=scopeList(), i=L.indexOf(current);
  const pv=$('#patchPrev'), nx=$('#patchNext');
  if(pv){ pv.innerHTML=icon('prev'); pv.disabled = i<=0; }
  if(nx){ nx.innerHTML=icon('next'); nx.disabled = i<0 || i>=L.length-1; }
}
function stepPatch(d){
  const L=scopeList(), i=L.indexOf(current);
  if(i<0) return;
  const j=i+d; if(j<0||j>=L.length) return;
  current=L[j]; renderPatches(); render();
}
$('#patchSel').onchange=e=>{ current=e.target.value; renderPatches(); render(); };
$('#patchPrev').onclick=()=>stepPatch(-1);
$('#patchNext').onclick=()=>stepPatch(1);
// keyboard: ← / → step patches (ignored while typing in a field)
document.addEventListener('keydown',e=>{
  if(e.target.matches('input,select,textarea')||e.metaKey||e.ctrlKey||e.altKey) return;
  if(e.key==='ArrowLeft') stepPatch(-1);
  else if(e.key==='ArrowRight') stepPatch(1);
});

document.querySelectorAll('#nav a').forEach(a=>{
  if(!a.dataset.sec){   // the Kestrel K-7 opens its own window, not a page
    const ls=a.querySelector('span'); if(ls&&a.id==='navKestrel') ls.innerHTML=ICON.tablet;
    if(a.id==='navKestrel') a.onclick=e=>{ e.preventDefault(); kestrelOpen(); };
    return; }
  const s=a.querySelector('span'); if(s&&ICON[a.dataset.sec]) s.innerHTML=ICON[a.dataset.sec];  // swap emoji → HUD glyph
  a.onclick=(e)=>{ e.preventDefault();
    section=a.dataset.sec; document.querySelectorAll('#nav a').forEach(x=>x.classList.toggle('active',x===a)); render();
    scrollToY(0); };   // a new tab starts at its top, not where the last one was scrolled to
});
// swap emoji → HUD glyph on the top-bar chrome buttons & modal headings
(function(){
  const set=(sel,name,after)=>{const el=document.querySelector(sel);
    if(el) el.innerHTML=icon(name)+(after||'');};
  set('#dataBtn','tools'); set('#refreshBtn','refresh');
  set('#bugBtn','bug',' Report a bug');
})();
// jump to a section from an in-content link (e.g. Combat → Legacy Combat)
// Smooth scrolling is unreliable — it is a no-op under reduced-motion settings and in
// some automation/embedded contexts, which silently left the page where it was. These
// jumps must always land, so they are instant.
function scrollToY(y){
  y=Math.max(0, Math.round(y));
  try{ window.scrollTo({top:y, behavior:'auto'}); }catch(e){ window.scrollTo(0,y); }
  if(Math.abs(window.scrollY-y)>2) document.documentElement.scrollTop=y;   // last resort
}
function gotoSec(sec){
  // follow an alias (e.g. the retired 'travel' section now lives inside 'flight')
  const s=SECTIONS[sec]; if(s&&s.alias) sec=s.alias;
  const a=document.querySelector(`#nav a[data-sec="${sec}"]`);
  if(a){ a.click(); scrollToY(0); }
}

// channel selector (LIVE / PTU / TP — hidden when only one channel was found)
const CHAN_LABEL={LIVE:'LIVE',PTU:'PTU',EPTU:'EPTU',TP:'Tech Preview',HOTFIX:'Hotfix'};
function renderChannels(){
  const wrap=$('#chanWrap'), sel=$('#chanSel'); if(!wrap||!sel) return;
  const chans=DATA.channels||[];
  if(chans.length<2){ wrap.style.display='none'; return; }
  wrap.style.display='flex';
  sel.innerHTML=chans.map(c=>{
    const n=(DATA.ch[c]||{}).log_count||0;
    return `<option value="${esc(c)}">${esc(CHAN_LABEL[c]||c)} · ${fmt(n)}</option>`;}).join('');
  sel.value=currentChannel;
}
$('#chanSel').onchange=e=>{
  currentChannel=e.target.value; currentAccount=defaultAccount(); current=defaultScope();
  $('#who').textContent=currentAccount;
  renderAccts(); renderPatches(); render(); updateGen();
};

// CSR logo = home: back to Overview with channel, account and patch reset to defaults
// (the pinned main account counts as the default, not the most-played guess).
$('#homeBtn').onclick=()=>{
  currentChannel=DATA.default_channel;
  currentAccount=defaultAccount();
  current=defaultScope();
  section='overview';
  document.querySelectorAll('#nav a').forEach(x=>x.classList.toggle('active',x.dataset.sec==='overview'));
  $('#who').textContent=currentAccount;
  renderChannels(); renderAccts(); renderPatches(); render(); updateGen();
  scrollToY(0);
};

// account selector (dropdown — hidden when this channel has only one account)
function renderAccts(){
  const wrap=$('#acctWrap'), sel=$('#acctSel'); if(!wrap||!sel) return;
  // always visible for consistency across channels — even a single account is
  // shown (as a one-entry list) rather than hiding the control entirely.
  const accts=(C().accounts||[]);
  const list=accts.length?accts:[{handle:currentAccount||'Citizen',sessions:0}];
  wrap.style.display='flex';
  sel.disabled=list.length<2;
  const pinned=savedMain(currentChannel);
  sel.innerHTML=list.map(a=>
    `<option value="${esc(a.handle)}">${a.handle===pinned?'★ ':''}${esc(a.handle)} · ${fmt(a.sessions)}</option>`).join('');
  sel.value=currentAccount;
  const b=$('#mainBtn');
  if(b){
    const isMain = pinned===currentAccount;
    // only worth offering when there's more than one account to choose between
    b.style.display = list.length<2 ? 'none' : 'flex';
    b.classList.toggle('on', isMain);
    b.innerHTML = isMain ? icon('starOn') : icon('star');
    b.title = isMain
      ? `${currentAccount} is your main account — click to unset (CSR will fall back to the most-played account)`
      : `Set ${currentAccount} as your main account for ${CHAN_LABEL[currentChannel]||currentChannel} — CSR will open here by default`;
  }
}
$('#acctSel').onchange=e=>{ currentAccount=e.target.value; current=defaultScope();
  $('#who').textContent=currentAccount; renderAccts(); renderPatches(); render(); };
$('#mainBtn').onclick=()=>{
  setMain(currentChannel, savedMain(currentChannel)===currentAccount ? null : currentAccount);
  answerHint();           // pressing the star IS an answer
  renderAccts();
};

// ---- first-run "pick your main account" coach mark ----------------------- //
// Two kinds of dismissal, and conflating them is why this never got seen: a stray
// click anywhere used to mark it permanently answered, so it vanished for good
// within a second of the dashboard loading. Now only an explicit answer is final;
// clicking elsewhere just gets it out of the way and it returns next launch.
function hideHint(){ const el=$('#mainHint'); if(el) el.classList.remove('on'); updateScopePill(); }
function answerHint(){ markHintSeen(); hideHint(); }
function maybeShowHint(tries){
  const el=$('#mainHint'); if(!el) return;
  // only when it's genuinely useful: several accounts, none pinned yet, not yet answered
  const many=(C().accounts||[]).length>1;
  if(!many || savedMain(currentChannel) || hintSeen()){ hideHint(); return; }
  // The scan terminal sits at z-index 9000 and covers the whole page. On a first run
  // it is up for the entire scan, so showing the hint underneath it means the user
  // never sees it — and it only ever fires once per load. Wait for the terminal to go.
  const term=$('#csrTerm');
  if(term && term.classList.contains('on')){
    if((tries||0) < 600) setTimeout(()=>maybeShowHint((tries||0)+1), 500);
    return;
  }
  const who=$('#hintWho'); if(who) who.textContent=currentAccount;
  el.classList.add('on');
  openScope(true); updateScopePill();
}
$('#hintSet').onclick=()=>{ setMain(currentChannel,currentAccount); answerHint(); renderAccts(); };
$('#hintNo').onclick=answerHint;

// ==== CSR Hybrid — shell JS (spec 2) =========================================
// The channel / account / patch selects live in a popover behind one scope pill.
// #chanSel/#acctSel/#patchSel/#mainBtn/#hintSet/#hintNo/#patchPrev/#patchNext keep
// their existing handlers; render() refreshes the pill text, maybeShowHint() opens
// the popover when the coach mark fires, hideHint() clears the attention dot.
// scope pill text: channel · account · patch, kept in sync from render()
function updateScopePill(){
  const ch=$('#spChan'), ac=$('#spAcct'), pt=$('#spPatch'), att=$('#spAtt'); if(!ac) return;
  if(ch) ch.textContent = CHAN_LABEL[currentChannel]||currentChannel;
  ac.textContent = currentAccount||'Citizen';
  if(pt){ pt.textContent = pShort(current);
    pt.classList.toggle('sel', current!==defaultScope()); }
  // amber dot = the first-run "pick your main" question is still open
  if(att) att.classList.toggle('on',
    (C().accounts||[]).length>1 && !savedMain(currentChannel) && !hintSeen());
}
// scope popover. While the coach mark is up it is the question being asked, so a
// stray outside click doesn't close it (same rule as before: only an answer is final).
function openScope(on){
  const m=$('#scopeMenu'), b=$('#scopeBtn'); if(!m||!b) return;
  m.classList.toggle('on', !!on); b.setAttribute('aria-expanded', on?'true':'false');
  if(on){ statusMenu(false); if(typeof bellMenu==='function') bellMenu(false); }
}
$('#scopeBtn').onclick=e=>{ e.stopPropagation(); openScope(!$('#scopeMenu').classList.contains('on')); };
document.addEventListener('click',e=>{
  if(e.target.closest('#scopeWrap')) return;
  const hint=$('#mainHint'); if(hint && hint.classList.contains('on')) return;
  openScope(false);
});
// the bell and status buttons stopPropagation(), so the document listener above never
// sees those clicks — close the scope menu from their capture phase instead
['#statusBtn','#bellBtn'].forEach(s=>{ const b=$(s); if(b) b.addEventListener('click',()=>{
  const hint=$('#mainHint'); if(!(hint && hint.classList.contains('on'))) openScope(false); }, true); });
document.addEventListener('keydown',e=>{
  if(e.key!=='Escape' || !$('#scopeMenu').classList.contains('on')) return;
  hideHint();                 // gets it out of the way; it returns next launch (not answered)
  openScope(false); $('#scopeBtn').focus();
});
// Deliberately NO click-anywhere dismissal. It shows once per page load, so a stray
// click used to bury it until the next reload — which is why it was never seen. It
// now stays until answered with one of the two buttons above.

// light / dark theme toggle (persisted)
function applyTheme(t){
  document.documentElement.setAttribute('data-theme', t);
  const b=$('#themeBtn'); if(b) b.innerHTML = t==='light' ? icon('day') : icon('night');
  try{ localStorage.setItem('sc_theme', t); }catch(e){}
}
let theme='dark';
try{ theme = localStorage.getItem('sc_theme') || 'dark'; }catch(e){}
applyTheme(theme);
$('#themeBtn').onclick=()=>{
  applyTheme(document.documentElement.getAttribute('data-theme')==='light' ? 'dark' : 'light');
};

// ---- local-app mode: in-page Refresh (only when served by the CSR app) ----
function modal(id,on){ const m=$('#'+id); if(m) m.classList.toggle('on', on); }
// ---- Kestrel K-7: made for a tablet. Opening it shows a code to scan on a device on the
// same network, with the PC as the fallback.
function kestrelPlace(){
  const pop=$('#kModal'), a=$('#navKestrel');
  if(!pop.classList.contains('on')) return;
  pop.classList.toggle('sheet', innerWidth<=760);
  if(innerWidth<=760 || !a){ pop.style.left=pop.style.top=''; return; }
  const r=a.getBoundingClientRect();
  pop.style.left=Math.round(r.right+12)+'px';
  pop.style.top=Math.round(Math.max(12, Math.min(r.top, innerHeight-pop.offsetHeight-12)))+'px';
  pop.style.setProperty('--ka', Math.round(r.top+r.height/2-parseFloat(pop.style.top))+'px');
}
function kestrelOpen(){
  const pop=$('#kModal');
  if(pop.classList.contains('on')){ $('#kClose').click(); return; }
  modal('kModal', true); kestrelPlace();
  const ic=$('#kIc'); if(ic) ic.innerHTML=ICON.tablet;
  document.querySelectorAll('#kModal i[data-ic]').forEach(i=>{ if(!i.firstChild) i.innerHTML=ICON[i.dataset.ic]||''; });
  $('#kErr').textContent='';
  kestrelLoad();
}
function kestrelLoad(){
  return fetch('/api/telemetry/status',{cache:'no-store'}).then(r=>r.json()).then(st=>{ kestrelRender(st); kestrelPlace(); })
    .catch(()=>{ $('#kBody').innerHTML='<div class="dmnote">CSR isn’t running. Start CSR.exe and try again.</div>'; });
}
function kestrelRender(st){
  const s=(st&&st.settings)||{}, ph=(st&&st.phone)||{}, body=$('#kBody');
  const rec=st&&st.recorder ? `<div class="kstat"><span>Recorder</span>${esc(tlmRecText(st.recorder,st.channels))}</div>` : '';
  if(!s.phone){
    body.innerHTML=`<div class="kstep"><b>Tablet &amp; phone access is off.</b> Turn it on to serve Kestrel on your
      local network (ports 7890-7899). Only Kestrel is exposed. Nothing leaves your network.</div>
      <button class="mbtn go kon" id="kOn">Turn on tablet &amp; phone access</button>${rec}`;
    $('#kOn').onclick=()=>{ $('#kOn').disabled=true;
      tlmPost('/api/telemetry/settings',{phone:true}).then(res=>{
        if(!res.ok) $('#kErr').textContent=res.error||'Could not turn it on.';
        kestrelLoad(); }).catch(()=>{ $('#kErr').textContent='Lost contact with CSR.'; }); };
    return;
  }
  if(!ph.url){
    body.innerHTML=`<div class="kstep">${ph.why==='ports'?'Tablet &amp; phone access did not start. Ports 7890-7899 are in use.'
      :ph.why==='config'?'Tablet &amp; phone access did not start. Cannot save the link key to csr_config.json.'
      :'Tablet &amp; phone access did not start.'}</div>${rec}`;
    return;
  }
  body.innerHTML=`<div class="kqr"><div class="kcode">${ph.qr_svg||''}</div>
      <ol class="ksteps"><li>Connect your tablet or phone to the same Wi-Fi as this PC.</li>
        <li>Scan the code with its camera, or open the link.</li>
        <li>Add it to the home screen for a full-screen slate.</li>
        <li>On an iPad or iPhone, tap Kestrel once. The screen then stays on.</li></ol></div>
    <div class="kurl"><code id="kUrl">${esc(ph.url)}</code><button class="mbtn ghost tlmbtn" id="kCopy">Copy link</button>
      <button class="mbtn ghost tlmbtn" id="kNew" title="Old links and devices stop working">New link</button></div>
    <div class="dmnote">Windows asks to allow CSR on the network once. Allow private networks.</div>${rec}`;
  $('#kCopy').onclick=()=>copyText(ph.url, ok=>{ $('#kCopy').textContent=ok?'Copied':'Copy failed';
    setTimeout(()=>{ const b=$('#kCopy'); if(b) b.textContent='Copy link'; },1600); });
  $('#kNew').onclick=()=>confirmBtn($('#kNew'),'Confirm. Old links stop working.',()=>{
    tlmPost('/api/telemetry/new-link').then(res=>{ if(!res.ok) $('#kErr').textContent=res.error||'Could not save.'; kestrelLoad(); })
      .catch(()=>{ $('#kErr').textContent='Lost contact with CSR.'; }); });
}
$('#kClose').onclick=()=>{ modal('kModal', false); if(location.hash==='#kestrel') history.replaceState(null,'',location.pathname+location.search); };
document.addEventListener('mousedown', e=>{ const pop=$('#kModal');
  if(pop.classList.contains('on') && !pop.contains(e.target) && !e.target.closest('#navKestrel')) $('#kClose').click(); });
addEventListener('resize', kestrelPlace);
document.addEventListener('keydown', e=>{ if(e.key==='Escape' && $('#kModal').classList.contains('on')) $('#kClose').click(); });
$('#kSettings').onclick=()=>{ $('#kClose').click(); setOpen('kestrel'); };
let SERVED=false;
// probe the local server; if absent (opened as a plain file), the buttons stay hidden
fetch('/api/status').then(r=>r.ok?r.json():Promise.reject()).then(s=>{
  // SERVED flips here, asynchronously — anything whose visibility depends on it has
  // to be told again, or it stays hidden from the one render that ran before this.
  SERVED=true; $('#refreshBtn').style.display=''; $('#dataBtn').style.display='';
  $('#navKestrel').style.display='';
  if(location.hash==='#kestrel') kestrelOpen();
  renderBell();
  if(s) renderUpdates(s.updates);
  if(s&&s.sessions!=null) $('#dmCount').textContent=fmt(s.sessions)+' sessions';
  if(s&&s.online){ ONLINE=s.online; olWhen(); }
  if(s){ CSR_CONSOLE={hidden:!!s.console_hidden,supported:!!s.console_supported,log:!!s.log_file,autostart:s.autostart}; }
  setStatus(s&&s.busy?'busy':'online');
  // the System tab hides its apply buttons until it knows CSR is app-hosted
  if(section==='system'||section==='stability') render();
}).catch(()=>setStatus('offline'));
// The polling interval is started further down, immediately after POLL_MS and
// pollStatus are declared — calling setPollRate() from here would hit the temporal
// dead zone on POLL_MS and abort the rest of this script.
$('#refreshBtn').onclick=()=>modal('refreshModal',true);
/*__UPDATE_JS__*/
$('#rfCancel').onclick=()=>modal('refreshModal',false);
function runRefresh(full){
  modal('refreshModal',false);
  // Pre-flight: if the CSR app has been closed the scan can never run, so say that
  // plainly instead of opening a terminal that would sit there waiting on nothing.
  fetch('/api/status',{cache:'no-store'}).then(r=>r.json()).then(()=>{
    CSRTerm.start();
    fetch('/api/refresh'+(full?'?full=1':''),{method:'POST'}).then(r=>r.json()).then(res=>{
      if(res.ok){ CSRTerm.finish(()=>location.reload()); }
      else{ CSRTerm.fail('refresh failed — check the CSR window'); }
    }).catch(()=>{ CSRTerm.fail('Lost contact with CSR.'); });
  }).catch(()=>modal('offlineModal',true));
}
$('#rfGo').onclick=()=>runRefresh(false);
$('#rfFull').onclick=()=>runRefresh(true);
$('#offClose').onclick=()=>modal('offlineModal',false);

// ---- CSR status light -------------------------------------------------------
// A dashboard page outlives the app that made it: you can open a saved CSR.html with
// nothing running behind it, and then Refresh/Import silently can't work. The light
// makes that state visible, and offers the two things a page CAN do to a live app.
// It cannot START CSR — a web page has no way to launch a program on your PC — so
// when it's offline the menu explains what to run instead.
let CSR_STATE='checking';
let CSR_CONSOLE={hidden:false,supported:false,log:false,autostart:null};
function setStatus(st, note){
  CSR_STATE=st;
  const w=$('#statusBtn').parentElement;
  w.classList.remove('online','offline','busy');
  w.classList.add(st==='busy'?'busy':st==='online'?'online':'offline');
  $('#statusTx').textContent = st==='online'?'CSR ON':st==='busy'?'WORKING':'OFFLINE';
  // the label is hidden now, so the same words go to the hover tooltip and to the
  // accessible name — a bare coloured dot has neither on its own
  const tip={online:'CSR running',
             busy:'CSR scanning logs',
             offline:'CSR not running. Saved copy.'}[st] || 'CSR status';
  const stBtn=$('#statusBtn');
  stBtn.dataset.tip=tip; stBtn.setAttribute('aria-label', tip); stBtn.title='';
  const m={online:['CSR is running','Refresh, import and backup are available.'],
           busy:['Scanning…','Reading your logs. The page updates when done.'],
           offline:['CSR is not running','Saved copy. Start CSR to refresh or import.']}[st];
  $('#smState').textContent=m[0];
  $('#smBody').innerHTML=(note||m[1]);
  const conBtn = (CSR_CONSOLE.supported
    ? `<button class="mbtn" id="smConsole">${CSR_CONSOLE.hidden?'Show':'Hide'} console</button>` : '')+
    (CSR_CONSOLE.log ? `<button class="mbtn" id="smLog">Open log</button>` : '')+
    (CSR_CONSOLE.autostart!=null ? `<button class="mbtn${CSR_CONSOLE.autostart?' on':''}" id="smAuto" aria-pressed="${!!CSR_CONSOLE.autostart}">Start with Windows: ${CSR_CONSOLE.autostart?'on':'off'}</button>` : '');
  $('#smActs').innerHTML = st==='offline'
    ? `<span class="dmnote">Start <b>CSR.exe</b>, then reload this page.</span>`
    : conBtn+`<button class="mbtn" id="smRestart">Restart</button>`+
      `<button class="mbtn danger" id="smStop">Shut down</button>`;
  const rb=$('#smRestart'), sb=$('#smStop'), cb=$('#smConsole'), lb=$('#smLog'), ab=$('#smAuto');
  if(lb) lb.onclick=()=>{ fetch('/api/open-log',{method:'POST'}).catch(()=>{}); };
  if(ab) ab.onclick=()=>{
    fetch('/api/autostart',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({on:!CSR_CONSOLE.autostart})}).then(r=>r.json()).then(r=>{
        CSR_CONSOLE.autostart=r.autostart; setStatus(CSR_STATE);
      }).catch(()=>{});
  };
  if(rb) rb.onclick=csrRestart;
  if(sb) sb.onclick=csrShutdown;
  if(cb) cb.onclick=()=>{
    fetch('/api/console',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({show:CSR_CONSOLE.hidden})}).then(r=>r.json()).then(r=>{
        CSR_CONSOLE.hidden=r.hidden; setStatus(CSR_STATE);
      }).catch(()=>{});
  };
}
// ---- live crash / disconnect alerts ----
// Rendered wherever you happen to be reading. Dismissing tells the server, so the
// same crash doesn't reappear on the next poll or in another tab.
// Jump to the Crashes group itself. gotoSec('system') alone is a no-op when you're
// already on that tab, which is where most of the links into this live.
function gotoCrashes(){
  bellMenu(false);
  SV.page='crashes'; svSave();
  if(section!=='stability') gotoSec('stability'); else render();
  setTimeout(snavSettle, 60);
}
function alertHost(){
  let el=$('#alerts');
  if(!el){ el=document.createElement('div'); el.id='alerts'; document.body.appendChild(el); }
  return el;
}
// ---- alert bell ----
// The toasts are transient on purpose — they interrupt once and get out of the way.
// The bell is where they live afterwards, for as long as the page is open. The
// durable record of real crashes is the Crashes group in System & Stability; events
// you have already dismissed are not re-sent by the server, so a reload starts clean.
const NOTIF=[]; let notifUnread=0;
function notifTime(ts){
  if(!ts) return '';
  const d=new Date(ts*1000), p=n=>String(n).padStart(2,'0');
  return p(d.getHours())+':'+p(d.getMinutes());
}
function renderBell(){
  const wrap=$('#bellWrap'); if(!wrap) return;
  wrap.style.display=SERVED?'':'none';
  const b=$('#bellBadge');
  if(b){ b.textContent=notifUnread>9?'9+':String(notifUnread); b.classList.toggle('on',notifUnread>0); }
  wrap.classList.toggle('has',notifUnread>0);
  const list=$('#bellList'); if(!list) return;
  list.innerHTML = NOTIF.length ? NOTIF.map((e,i)=>
    `<div class="bm-ev ${e.severity==='bad'?'bad':''}${i<notifUnread?' new':''}">`+
    `<span class="bi">${icon(e.severity==='bad'?'bug':'warning')}</span>`+
    `<div style="flex:1"><div class="bt">${esc(e.title)}</div>`+
    `<div class="bd">${esc(e.detail||'')}</div>`+
    `<div class="bw">${esc(notifTime(e.ts))}${e.test?' · simulated':''}`+
    (e.kind==='crash'&&!e.test?`<a onclick="gotoCrashes()">See crash history →</a>`:'')+
    `</div></div></div>`).join('')
    : `<div class="bm-empty">No alerts since this page opened.</div>`;
}
function notifAdd(e){
  if(NOTIF.some(x=>x.id===e.id)) return false;
  NOTIF.unshift(e);
  if(NOTIF.length>40) NOTIF.length=40;
  notifUnread++; renderBell(); return true;
}
function bellMenu(on){
  const m=$('#bellMenu'); if(!m) return;
  m.classList.toggle('on',on);
  if(on&&notifUnread){ notifUnread=0; renderBell(); }   // opening it IS the read receipt
}
function crashExtra(e){
  const c=e.crash||{}; const bits=[];
  if(c.ws_mb) bits.push(`${(c.ws_mb/1024).toFixed(1)} GB in use`);
  if(c.sys_mb&&c.free_mb!=null) bits.push(`${(c.free_mb/1024).toFixed(1)} GB free of ${Math.ceil(c.sys_mb/1024/4)*4} GB`);
  if(e.exception) bits.push(e.exception);
  return bits.join(' · ');
}
function showAlert(e){
  if(!notifAdd(e)) return;      // already toasted this page-load — bell keeps the record
  const host=alertHost();
  const d=document.createElement('div');
  d.className='alert '+(e.severity==='bad'?'bad':'');
  d.dataset.id=e.id;
  const extra=e.kind==='crash'?crashExtra(e):'';
  d.innerHTML=`<span class="ai">${icon(e.severity==='bad'?'bug':'warning')}</span>`+
    `<div style="flex:1"><div class="at">${esc(e.title)}</div>`+
    `<div class="ad">${esc(e.detail||'')}</div>`+
    (extra?`<div class="amore">${esc(extra)}</div>`:'')+
    // Real crashes link to the history they're actually in. Simulated ones say so
    // instead: they are never written to a log, so the Crashes section would show
    // the last REAL crash and imply it was the one just fired.
    (e.kind!=='crash' ? ''
      : e.test ? `<div class="amore">Simulated — not saved to your crash history</div>`
      : `<div class="amore"><a class="clink" onclick="gotoCrashes()">See crash history →</a></div>`)+
    `</div><button class="ax" title="Dismiss">×</button>`;
  d.querySelector('.ax').onclick=()=>{
    d.remove();
    fetch('/api/events-ack',{method:'POST',body:JSON.stringify({id:e.id})}).catch(()=>{});
  };
  host.appendChild(d);
}
let POLL_MS=6000, pollTimer=null;
function setPollRate(ms){
  if(ms===POLL_MS && pollTimer) return;
  POLL_MS=ms;
  if(pollTimer) clearInterval(pollTimer);
  pollTimer=setInterval(pollStatus, POLL_MS);
}
function pollStatus(){
  return fetch('/api/status',{cache:'no-store'}).then(r=>r.ok?r.json():Promise.reject())
    .then(s=>{ if(s&&s.online){ONLINE=s.online; olWhen();}
               if(s){CSR_CONSOLE={hidden:!!s.console_hidden,supported:!!s.console_supported,log:!!s.log_file,autostart:s.autostart};}
               if(s&&s.events) s.events.forEach(showAlert);
               if(s) TLM_LINE=tlmLine(s.tlm);
               if(s&&s.watch) renderWatch(s.watch);
               if(s&&JSON.stringify(s.updates)!==JSON.stringify(window.CSR_UPDATES)) renderUpdates(s.updates);
               // check in more often while Star Citizen is actually writing its log,
               // so a crash surfaces in ~5s instead of ~8s; back off when it isn't
               if(s) setPollRate(s.session_live?3000:6000);
               setStatus(s&&s.busy?'busy':'online'); return true; })
    .catch(()=>{ setStatus('offline'); return false; });
}
// keep the light honest — /api/status is a trivial read, so this costs nothing.
// Also surfaces any crash that happened while the page was closed, on first poll.
setPollRate(6000);
pollStatus();
{ const bb=$('#bellBtn'), bc=$('#bellClear');
  // swap the emoji placeholder for the HUD glyph, same as the sidebar does. This
  // rewrites the badge span, so it has to happen before the first renderBell().
  if(bb) bb.innerHTML=icon('bell')+'<span class="bbadge" id="bellBadge"></span>';
  if(bb) bb.onclick=e=>{ e.stopPropagation();
    bellMenu(!$('#bellMenu').classList.contains('on')); };
  if(bc) bc.onclick=e=>{ e.stopPropagation();
    // ack every one so the server stops re-sending them to this or any other tab
    NOTIF.forEach(v=>fetch('/api/events-ack',{method:'POST',body:JSON.stringify({id:v.id})}).catch(()=>{}));
    NOTIF.length=0; notifUnread=0; renderBell(); };
  document.addEventListener('click',e=>{ if(!e.target.closest('.bellwrap')) bellMenu(false); });
}
renderBell();
{ const pb=$('#pinBtn'), pg=$('#pinGo'), pl=$('#pinList');
  if(pb){ pb.classList.add('pinlbl'); pb.innerHTML=icon('star')+'<span class="pl-t">Pinned</span><span class="pl-n" id="pinBadge"></span>'; }
  if(pb) pb.onclick=e=>{ e.stopPropagation(); pinMenu(!$('#pinMenu').classList.contains('on')); };
  if(pg) pg.onclick=e=>{ e.stopPropagation(); pinMenu(false); BPV.page='pinned'; bpSaveView();
    const a=document.querySelector('#nav a[data-sec="blueprints"]'); if(section==='blueprints') render(); else if(a) a.click(); };
  if(pl) pl.addEventListener('click', e=>{ e.stopPropagation();
    const un=e.target.closest('[data-pmun]'); if(un){ bpTogglePin(un.dataset.pmun); bpPinsChanged(); return; }
    const it=e.target.closest('[data-pmopen]'); if(it){ pinMenu(false); bpDrawer(it.dataset.pmopen); } });
  document.addEventListener('click',e=>{ if(!e.target.closest('.pinwrap')) pinMenu(false); });
  document.addEventListener('keydown',e=>{ if(e.key==='Escape' && $('#pinMenu') && $('#pinMenu').classList.contains('on')){ pinMenu(false); if(pb) pb.focus(); } });
}
renderPinMenu();
function csrShutdown(){
  $('#smBody').textContent='Shutting down…';
  fetch('/api/shutdown',{method:'POST'}).catch(()=>{});
  // the process is going away, so the reply may never land — just watch it disappear
  setTimeout(()=>{ statusMenu(false); setStatus('offline'); }, 700);
}
function csrRestart(){
  $('#smBody').textContent='Restarting — this page will reconnect on its own.';
  setStatus('busy','Restarting…');
  fetch('/api/restart',{method:'POST'}).catch(()=>{});
  // poll until it answers again, then reload. CSR restarts with --no-browser so no
  // second tab opens; this tab is the one that comes back.
  let tries=0;
  const wait=setInterval(()=>{
    tries++;
    fetch('/api/status',{cache:'no-store'}).then(r=>{
      if(r.ok){ clearInterval(wait); location.reload(); }
    }).catch(()=>{ if(tries>40){ clearInterval(wait); setStatus('offline'); } });
  }, 500);
}
function statusMenu(on){ const m=$('#statusMenu'); if(m) m.classList.toggle('on', on); }
$('#statusBtn').onclick=e=>{ e.stopPropagation();
  const m=$('#statusMenu'); statusMenu(!m.classList.contains('on')); };
document.addEventListener('click',e=>{ if(!e.target.closest('.statuswrap')) statusMenu(false); });

// ---- online data: fetched once and kept, with an explicit way to update ----
let ONLINE={};
function olWhen(){
  const el=$('#olWhen'); if(!el) return;
  const ts=ONLINE.profile||ONLINE.forced, c=ONLINE.catalogues||{};
  const ago=d=>{ const n=Math.floor((Date.now()-new Date(d))/86400000); return n<1?'today':n===1?'yesterday':n+' days ago'; };
  let s = ts ? 'Updated '+ago(ts) : 'Never updated';
  const cat=['ships','items','missions','blueprints'].filter(k=>c[k]).map(k=>`${k} ${ago(c[k])}`).join(', ');
  if(cat) s += ` · Catalogues: ${cat}`;
  if(c.stale) s += `<b class="olstale">A catalogue is over ${c.max_days} days old. Update to get new ships, items, missions and blueprints.</b>`;
  el.innerHTML=s;
}
$('#olBtn').onclick=()=>{
  const b=$('#olBtn'), was=b.textContent;
  b.disabled=true; b.textContent='Updating…';
  modal('dataModal',false); CSRTerm.start();
  fetch('/api/refresh-online',{method:'POST'}).then(r=>r.json()).then(res=>{
    if(res.ok){ CSRTerm.finish(()=>location.reload()); }
    else{ b.disabled=false; b.textContent=was; CSRTerm.fail(res.error||'update failed'); }
  }).catch(()=>{ b.disabled=false; b.textContent=was;
    CSRTerm.fail('Lost contact with CSR.'); });
};

// ---- 3D models and pictures from GitHub ----
let MDL=null, mdlT=0;
function mdlShow(m){
  if(m) MDL=m; if(!MDL||!$('#mdlBar')) return;
  const mb=n=>fmt(Math.round(n/1e6))+' MB', full=MDL.have>=MDL.total, b=$('#mdlBtn');
  $('#mdlBar').hidden=!MDL.total; $('#mdlOn').checked=MDL.on;
  $('#mdlWhen').textContent=full?`All on this PC, ${mb(MDL.of)}`:`${mb(MDL.bytes)} of ${mb(MDL.of)} on this PC`+(MDL.error&&!MDL.running?'. No connection to GitHub, try again later.':'');
  b.textContent=MDL.running?'Stop':'Download All'; b.disabled=full||(!MDL.on&&!MDL.running);
  clearTimeout(mdlT); if(MDL.running&&$('#set-online').offsetParent) mdlT=setTimeout(mdlLoad,1000);
}
function mdlLoad(){ fetch('/api/models').then(r=>r.json()).then(mdlShow).catch(()=>{}); }
function mdlPost(w){ fetch('/api/models/'+w,{method:'POST'}).then(r=>r.json()).then(r=>mdlShow(r.models)).catch(()=>{}); }
$('#mdlBtn').onclick=()=>mdlPost(MDL&&MDL.running?'cancel':'all');
$('#mdlOn').onchange=e=>mdlPost(e.target.checked?'on':'off');

// ---- settings window ----
// setOpen('telemetry') opens one section. Without a name it's Updates while one is waiting,
// otherwise the section that was open last.
let setLast='updates', setFrom=null;
const setTabs=[...document.querySelectorAll('#setTabs button')];
setTabs.forEach(b=>{ b.insertAdjacentHTML('afterbegin', icon(b.dataset.ic)); b.onclick=()=>setShow(b.dataset.set); });
function setShow(name){
  setLast=name;
  setTabs.forEach(b=>{ const on=b.dataset.set===name; b.setAttribute('aria-selected',on); b.tabIndex=on?0:-1;
    $('#set-'+b.dataset.set).hidden=!on; });
  $('.set-r').scrollTop=0;
}
function setOpen(name){
  if(!SERVED){ modal('offlineModal',true); return; }
  const u=window.CSR_UPDATES||{}, waiting=u.target||(u.phase&&u.phase!=='idle');
  setFrom=document.activeElement;
  $('#dmMsg').textContent=''; olWhen(); mdlLoad(); setShow(name||(waiting?'updates':setLast));
  modal('dataModal',true); tlmOpen(true); $('#setTab-'+setLast).focus({preventScroll:true});
}
function setClose(){
  modal('dataModal',false); tlmOpen(false);
  (setFrom&&setFrom.getClientRects().length?setFrom:$('#dataBtn')).focus({preventScroll:true});
}
$('#dataBtn').onclick=()=>setOpen();
$('#dmX').onclick=setClose;
$('#setTabs').onkeydown=e=>{
  const n=setTabs.length, i=setTabs.indexOf(document.activeElement),
    to={ArrowDown:i+1,ArrowRight:i+1,ArrowUp:i-1,ArrowLeft:i-1,Home:0,End:n-1}[e.key];
  if(i<0||to==null) return;
  e.preventDefault(); const b=setTabs[(to+n)%n]; setShow(b.dataset.set); b.focus();
};
// Escape closes the top window only, Tab stays inside. Capture: runs before the update dialog closes itself
document.addEventListener('keydown',e=>{
  if(!$('#dataModal').classList.contains('on')||document.querySelector('.uback.on,#csrTerm.on')) return;
  if(e.key==='Escape'){ e.stopPropagation(); setClose(); return; }
  if(e.key!=='Tab') return;
  const f=[...document.querySelectorAll('#dataModal :is(button,input,select,a[href])')].filter(x=>x.tabIndex>=0&&!x.disabled&&x.getClientRects().length),
    i=f.indexOf(document.activeElement);
  if(i<0||(e.shiftKey?i===0:i===f.length-1)){ e.preventDefault(); f[e.shiftKey&&i>=0?f.length-1:0].focus(); }
},true);
// ---- telemetry and Kestrel sections ----
const TLM_GROUP_LABELS=[['wallet','Wallet'],['vitals','Vitals'],['surroundings','Surroundings'],
  ['you','You'],['events','Events'],['flight','Flight'],['ship','Ship systems'],
  ['weapons','Weapons'],['settings','Settings'],['turret','Turret'],
  ['force_feedback','Force feedback'],['other','Other']];
const tlmMB=b=>(b/1048576).toFixed(b>=104857600?0:1)+' MB';
function tlmRecText(r,chs){
  r=r||{};
  const ch=(chs||{})[r.channel]||{};
  if(r.state==='live'){
    if(r.file) return 'Recording · '+tlmMB(r.bytes||0);
    return r.reason==='write' ? "Live. Recording stopped, can't write the file." : 'Live, not recording';
  }
  if(r.state==='waiting') return 'Waiting for the game';
  if(r.state==='off'&&r.reason==='port'&&ch.service===false) return 'This game build started no telemetry service';
  if(r.state==='off') return r.reason==='schema' ? 'No telemetry schema for this game build.'
    : r.reason==='other' ? 'Recording in another CSR window.'
    : r.reason==='pass' ? 'Game refused the connection. Turn on Game Telemetry in Options > Comms, FOIP, VR & Head Tracking.'
    : 'Telemetry off in the game';
  return 'Game not running';
}
function tlmErr(t){ $('#tlmErr').textContent=$('#kesErr').textContent=t||''; }
function tlmPost(path,body){
  return fetch(path,{method:'POST',body:JSON.stringify(body||{})}).then(r=>r.json());
}
function tlmSave(change){
  tlmErr('');
  return tlmPost('/api/telemetry/settings',change).then(res=>{
    if(!res.ok){ tlmErr(res.error||'Could not save.'); }
    tlmLoad();
  }).catch(()=>{ tlmErr('Lost contact with CSR.'); tlmLoad(); });
}
function tlmRenderChannels(chs){
  const box=$('#tlmChannels'); if(!box) return;
  box.textContent='';
  Object.keys(chs||{}).forEach(lab=>{
    const c=chs[lab]||{};
    const t=c.game===true?'On in the game options'
      :c.line&&c.applied&&c.service===false?'Enabled, but this game build started no telemetry service'
      :c.line50&&c.applied?'Enabled in user.cfg':(c.line50?'Enabled. Applies on next game launch.'
      :c.line?'Old setting only. Enable again for 5.0.':'Disabled in user.cfg');
    const row=document.createElement('div'); row.className='tlmrow';
    const n=document.createElement('span'); n.className='tlml'; n.textContent=lab;
    const m=document.createElement('span'); m.textContent=t;
    row.append(n,m);
    if(!c.line50&&c.game!==true){
      const b=document.createElement('button');
      b.className='mbtn ghost tlmbtn'; b.id='tlmEnable-'+lab; b.textContent='Enable';
      b.onclick=()=>confirmBtn(b,'Confirm',()=>{
        tlmErr('');
        tlmPost('/api/telemetry/enable',{channel:lab}).then(res=>{
          if(!res.ok) tlmErr(res.msg||'Could not change user.cfg.');
          tlmLoad();
        }).catch(()=>tlmErr('Lost contact with CSR.'));
      });
      row.append(b);
    }
    box.append(row);
  });
}
function tlmRender(st){
  const s=st.settings||{};
  tlmRenderChannels(st.channels);
  $('#tlmRecord').checked=!!s.record;
  $('#tlmDetail').value=s.detail||'normal';
  $('#tlmKeep').value=s.keep_days==null?'':String(s.keep_days);
  $('#tlmMax').value=s.max_mb==null?'':String(s.max_mb);
  const on=new Set(s.groups||[]), had=(document.activeElement.dataset||{}).g;
  $('#tlmGroups').innerHTML=TLM_GROUP_LABELS.map(([k,l])=>
    `<label><input type="checkbox" data-g="${k}"${on.has(k)?' checked':''}>${esc(l)}</label>`).join('');
  $('#tlmGroups').querySelectorAll('input').forEach(i=>{
    i.onchange=()=>{
      const g=[...$('#tlmGroups').querySelectorAll('input:checked')].map(x=>x.dataset.g);
      tlmSave({groups:g});
    };
    if(had&&i.dataset.g===had) i.focus({preventScroll:true});      // the list was built anew
  });
  $('#tlmPhone').checked=!!s.phone;
  $('#tlmReadName').checked=!!s.read_name;
  $('#tlmPowerKeys').checked=!!s.power_keys;
  const ph=st.phone||{};
  $('#tlmPhoneBox').style.display=(s.phone&&ph.url)?'':'none';
  $('#tlmQr').innerHTML=ph.qr_svg||'';
  $('#tlmUrl').textContent=ph.url||'';
  if(s.phone&&!ph.url) $('#kesErr').textContent=(ph.why==='ports'?"Tablet & phone access did not start. Ports 7890-7899 are in use."
    :ph.why==='config'?"Tablet & phone access did not start. Cannot save the link key to csr_config.json."
    :"Tablet & phone access did not start.");
  tlmLive(st);
}
// the parts that change while the game runs
function tlmLive(st){
  $('#tlmRec').textContent=tlmRecText(st.recorder,st.channels);
  const cap=st.settings&&st.settings.max_mb;
  $('#tlmDisk').textContent='Recordings use '+tlmMB(st.disk||0)+(cap?' of '+(cap>=1000?cap/1000+' GB':cap+' MB'):'')+'.';
  $('#dmExportTlmLbl').textContent='Include telemetry ('+tlmMB(st.disk||0)+')';
  const u=st.unmatched||[], box=$('#tlmUnmatched');
  if(u.length){
    const names=u.map(e=>typeof e==='string'?e:(e&&(e.file||e.name))||'').filter(Boolean);
    box.style.display='';
    box.textContent=u.length+' unmatched recording'+(u.length===1?'':'s')+': '+
      names.slice(0,10).join(', ')+(names.length>10?' +'+(names.length-10)+' more':'');
  }else box.style.display='none';
}
function tlmLoad(){
  return fetch('/api/telemetry/status',{cache:'no-store'}).then(r=>r.json()).then(st=>{
    if(st&&st.settings) tlmRender(st);
  }).catch(()=>{});
}
$('#tlmRecord').onchange=e=>tlmSave({record:e.target.checked});
$('#tlmDetail').onchange=e=>tlmSave({detail:e.target.value});
$('#tlmKeep').onchange=e=>tlmSave({keep_days:e.target.value===''?null:+e.target.value});
$('#tlmMax').onchange=e=>tlmSave({max_mb:e.target.value===''?null:+e.target.value});
$('#tlmPhone').onchange=e=>tlmSave({phone:e.target.checked});
$('#tlmReadName').onchange=e=>tlmSave({read_name:e.target.checked});
$('#tlmPowerKeys').onchange=e=>tlmSave({power_keys:e.target.checked});
$('#tlmNewLink').onclick=()=>{
  tlmErr('');
  tlmPost('/api/telemetry/new-link').then(res=>{ if(!res.ok) tlmErr(res.error||'Could not save.'); tlmLoad(); })
    .catch(()=>tlmErr('Lost contact with CSR.'));
};
$('#tlmDeleteAll').onclick=()=>confirmBtn($('#tlmDeleteAll'),'Confirm. Deletes every recording. Career stats stay.',()=>{
  tlmErr('');
  tlmPost('/api/telemetry/delete-all').then(res=>{ if(!res.ok) tlmErr(res.error||'Could not delete.'); tlmLoad(); })
    .catch(()=>tlmErr('Lost contact with CSR.'));
});
let tlmTimer=null;
function tlmOpen(on){
  clearInterval(tlmTimer);
  if(!on) return;
  tlmLoad();
  tlmTimer=setInterval(()=>{
    if(!$('#dataModal').classList.contains('on')){ clearInterval(tlmTimer); return; }
    if($('#dataModal [data-armed]')) return;
    fetch('/api/telemetry/status',{cache:'no-store'}).then(r=>r.json()).then(st=>{
      if(st&&st.settings) tlmLive(st);
    }).catch(()=>{});
  },4000);
}

$('#dmExport').onclick=()=>{
  const z=$('#dmExportTlm').checked;
  window.location='/api/export'+(z?'?tlm=1':'');
  $('#dmMsg').innerHTML='<span style="color:var(--cyan)">'+(z?'Preparing backup…':'Downloading archive…')+'</span>';
};
// The three card titles carried emoji: ⬇ and ⬆ rendered as plain glyphs in the text
// colour, but 📁 came out as a full-colour emoji — one yellow icon in a row of white
// ones. Swap all three for the HUD set so they match each other and the rest of the UI.
document.querySelectorAll('.dct[data-ic]').forEach(e=>{
  if(ICON[e.dataset.ic]) e.insertAdjacentHTML('afterbegin', icon(e.dataset.ic));
});
$('#dmImportBtn').onclick=()=>$('#dmFile').click();
$('#dmFile').onchange=e=>{
  const files=[...e.target.files]; e.target.value=''; if(!files.length) return;
  modal('dataModal',false); CSRTerm.start();
  const zips=files.filter(f=>/\.zip$/i.test(f.name)), jsons=files.filter(f=>!/\.zip$/i.test(f.name));
  // zips go up one at a time as raw bytes, the JSON backups are combined and imported once
  const sendZips=()=>zips.reduce((p,f)=>p.then(()=>fetch('/api/import-zip',{method:'POST',
      headers:{'Content-Type':'application/zip'},body:f}).then(r=>r.json()).then(res=>{
        if(!res.ok) throw new Error(res.error||'bad file'); })), Promise.resolve());
  Promise.all(jsons.map(f=>f.text())).then(texts=>{
    let sessions=[], telemetry=[], bad=0, prefs={pins:{}, main:{}};
    texts.forEach(t=>{ try{ const d=JSON.parse(t); if(d&&Array.isArray(d.sessions)){ sessions=sessions.concat(d.sessions); if(Array.isArray(d.telemetry)) telemetry=telemetry.concat(d.telemetry); } else bad++;
      const q=d&&d.prefs; if(q){ Object.entries(q.pins||{}).forEach(([a,ks])=>{ prefs.pins[a]=[...new Set((prefs.pins[a]||[]).concat(ks||[]))]; });
        Object.entries(q.main||{}).forEach(([c,a])=>{ if(!prefs.main[c]) prefs.main[c]=a; }); } }catch(_){ bad++; } });
    if(!sessions.length&&!zips.length){ CSRTerm.fail(bad?'those files aren’t CSR backups':'nothing to import'); return; }
    return sendZips().then(()=>{
      if(!sessions.length){ CSRTerm.finish(()=>location.reload()); return; }
      return fetch('/api/import',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({sessions,telemetry,prefs})})
        .then(r=>r.json()).then(res=>{
          if(res.ok){ CSRTerm.finish(()=>location.reload()); }
          else{ CSRTerm.fail('import failed: '+(res.error||'bad file')); }
        });
    });
  }).catch(e=>{ CSRTerm.fail(e&&e.message?'import failed: '+e.message:'is the CSR app still running?'); });
};
// Escape hatch for the native dialog. It shares runImportFolder() with the picker, so
// both routes go through exactly the same import — only the way the path is obtained
// differs. Kept collapsed so it doesn't compete with the button for attention.
$('#dmPasteToggle').onclick=()=>{
  const row=$('#dmPasteRow'); row.classList.toggle('on');
  if(row.classList.contains('on')) $('#dmPastePath').focus();
};
$('#dmPasteGo').onclick=()=>{
  const v=$('#dmPastePath').value.trim().replace(/^["']|["']$/g,'');
  if(!v) return;
  modal('dataModal',false); CSRTerm.start(); runImportFolder(v);
};
$('#dmPastePath').addEventListener('keydown',e=>{ if(e.key==='Enter') $('#dmPasteGo').click(); });
// Shared by the native picker and the paste box.
function runImportFolder(path){
  return fetch('/api/import-logs',{method:'POST',headers:{'Content-Type':'application/json'},
                                   body:JSON.stringify({path})})
    .then(r=>r.json()).then(r2=>{
      if(r2.ok){ CSRTerm.finish(()=>location.reload()); }
      else{ CSRTerm.fail(r2.error||'could not read that folder'); }
    })
    .catch(()=>CSRTerm.fail('Lost contact with CSR.'));
}
// Import a copied Game.log FOLDER. The folder is picked natively and read by the
// app off disk — a log folder is hundreds of MB, far too much to upload through
// the browser, and this also saves installing CSR on the other PC just to Export.
$('#dmLogsBtn').onclick=()=>{
  const btn=$('#dmLogsBtn'), was=btn.textContent;
  btn.disabled=true; btn.textContent='Waiting for folder…';
  // The dialog frequently opens BEHIND the browser and no amount of Win32 coaxing has
  // fixed it (see pick_folder_dialog). So say so plainly the moment it's opened, and
  // put the paste box in reach in the same breath rather than leaving it to be found.
  $('#dmHint').classList.add('on'); $('#dmPasteRow').classList.add('on');
  // Step 1 — native folder dialog. The terminal stays closed while it's open;
  // showing a progress readout over an unanswered dialog looked like a hang.
  fetch('/api/pick-import-folder',{method:'POST'}).then(r=>r.json()).then(res=>{
    btn.disabled=false; btn.textContent=was; $('#dmHint').classList.remove('on');
    // A failed picker used to look exactly like Cancel — the button just reset and
    // nothing happened, with no way to tell the dialog had never opened.
    if(!res.ok && res.error){
      modal('dataModal',false); CSRTerm.fail(res.error); return;
    }
    if(!res.ok) return;                       // cancelled: stay in the panel
    // Step 2 — folder chosen, NOW show the terminal and do the work
    modal('dataModal',false); CSRTerm.start();
    return runImportFolder(res.path);
  }).catch(()=>{
    btn.disabled=false; btn.textContent=was; $('#dmHint').classList.remove('on');
    modal('dataModal',false);
    CSRTerm.fail('Lost contact with CSR.');
  });
};

// about / legal modal
const CSR_VER='__CSR_VERSION__', CSR_MAIL='__CSR_CONTACT__';
$('#aboutBtn').onclick=()=>modal('aboutModal',true);
$('#aboutClose').onclick=()=>modal('aboutModal',false);
$('#bugBtn').onclick=()=>{
  const body='What happened:\n\n\nWhat I expected:\n\n\nSteps to reproduce:\n\n\n'+
    '— — —\nCSR v'+CSR_VER+'\nData generated: '+DATA.generated+'\nBrowser: '+navigator.userAgent;
  location.href='mailto:'+CSR_MAIL+'?subject='+encodeURIComponent('CSR bug report (v'+CSR_VER+')')+
    '&body='+encodeURIComponent(body);
};
// click backdrop to dismiss any modal
document.querySelectorAll('.modal-back').forEach(b=>b.onclick=e=>{ if(e.target===b){ if(b.id==='dataModal') setClose(); else b.classList.remove('on'); } });

// footer: total logs across channels, or this channel's count when multiple exist
function updateGen(){
  const multi=(DATA.channels||[]).length>1;
  const n = multi ? ((DATA.ch[currentChannel]||{}).log_count||0) : DATA.log_count;
  const tag = multi ? `${fmt(n)} ${CHAN_LABEL[currentChannel]||currentChannel} logs` : `${fmt(n)} logs`;
  $('#gen').innerHTML = `generated ${DATA.generated}<br>${tag} · v__CSR_VERSION__`;
}
$('#who').textContent = currentAccount;
renderChannels(); renderAccts(); renderPatches(); render(); updateGen();
// Show the coach mark once the page has actually settled — on a first run the
// dashboard arrives via a reload straight out of the loading terminal, and firing
// too early meant it appeared mid-paint. Only ever shown to multi-account users
// who haven't answered it yet.
if(document.readyState==='complete') setTimeout(maybeShowHint,1200);
else window.addEventListener('load',()=>setTimeout(maybeShowHint,1200));
</script>
<!--__TERMINAL__-->
</body>
</html>
"""


# --------------------------------------------------------------------------- #
#  Entry point
# --------------------------------------------------------------------------- #

ONBOARD_TEMPLATE = r"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>CSR · Setup</title>
<link rel="icon" href="data:image/svg+xml,<svg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 90 110'><polygon points='45,4 86,58 68,58 45,30 22,58 4,58' fill='%235bd1e6'/><polygon points='45,44 70,78 52,78 45,68 38,78 20,78' fill='%23e7edf2' opacity='0.85'/><line x1='45' y1='90' x2='45' y2='104' stroke='%235bd1e6' stroke-width='3' stroke-linecap='round'/></svg>">
<style>
/*__FONTS__*/
  :root{--bg:#070b11;--panel:#111a26;--panel2:#0d1622;--line:#1d2c3d;--txt:#cddcec;--muted:#7089a1;--dim:#43566b;
    --cyan:#5bd1e6;--red:#ff5468;
    --font-display:'Chakra Petch','Segoe UI',system-ui,sans-serif;
    --font-mono:'Share Tech Mono',ui-monospace,Consolas,monospace;}
/*__SCROLL_CSS__*/
  *{box-sizing:border-box}html,body{margin:0}
  body{font-family:var(--font-display);color:var(--txt);min-height:100vh;display:flex;
    align-items:center;justify-content:center;padding:24px;background:
      radial-gradient(1000px 500px at 85% -5%,#14283a 0,rgba(0,0,0,0) 55%),
      radial-gradient(900px 500px at 0% 0%,#1a1330 0,rgba(0,0,0,0) 50%),var(--bg);}
  .box{max-width:560px;width:100%;background:linear-gradient(180deg,var(--panel),var(--panel2));
    border:1px solid var(--line);border-radius:16px;padding:44px 40px 32px;text-align:center}
  .mark{width:60px;height:73px;margin:0 auto 18px;display:block;filter:drop-shadow(0 0 10px rgba(91,209,230,.4))}
  .mark .c1{fill:var(--cyan)}.mark .c2{fill:var(--txt);opacity:.85}
  .mark .c3{stroke:var(--cyan);stroke-width:3;stroke-linecap:round}
  h1{font-size:26px;letter-spacing:7px;margin:0 0 5px;font-weight:700}
  .sub{font-family:var(--font-mono);font-size:11px;letter-spacing:3px;color:var(--muted);
    text-transform:uppercase;margin-bottom:24px}
  p{color:var(--muted);font-size:14px;line-height:1.65;margin:0 auto 26px;max-width:450px}
  p b{color:var(--txt);font-weight:600}
  .btn{font-family:var(--font-display);font-weight:700;letter-spacing:1px;font-size:15px;cursor:pointer;
    color:#06121f;background:linear-gradient(90deg,var(--cyan),#8fe6f2);border:0;border-radius:11px;
    padding:13px 26px;transition:.14s}
  .btn:hover{filter:brightness(1.08)}.btn:disabled{opacity:.5;cursor:default;filter:none}
  .orline{font-family:var(--font-mono);font-size:10px;letter-spacing:.14em;text-transform:uppercase;
    color:var(--dim);margin:18px 0 10px;position:relative}
  .pathrow{display:flex;gap:8px;max-width:440px;margin:0 auto}
  .pathrow input{flex:1;min-width:0;font-family:var(--font-mono);font-size:12px;color:var(--txt);
    background:var(--panel);border:1px solid var(--line);border-radius:9px;padding:10px 12px}
  .pathrow input:focus{outline:none;border-color:var(--cyan)}
  .btn2{font-family:var(--font-display);font-weight:700;font-size:13px;cursor:pointer;color:var(--txt);
    background:transparent;border:1px solid var(--line);border-radius:9px;padding:0 16px;transition:.13s}
  .btn2:hover{border-color:var(--cyan);color:var(--cyan)}
  .spin{width:26px;height:26px;border-radius:50%;border:3px solid var(--line);border-top-color:var(--cyan);
    animation:sp .8s linear infinite;margin:16px auto 0;display:none}
  @keyframes sp{to{transform:rotate(360deg)}}
  .msg{font-family:var(--font-mono);font-size:12px;margin-top:16px;min-height:16px;letter-spacing:.03em}
  .msg.err{color:var(--red)}.msg.ok{color:var(--cyan)}
  .hint{font-family:var(--font-mono);font-size:10.5px;color:var(--dim);margin-top:24px;line-height:1.7;
    border-top:1px solid var(--line);padding-top:16px}
</style></head><body>
<div class="box">
  <svg class="mark" viewBox="0 0 90 110" fill="none">
    <polygon class="c1" points="45,4 86,58 68,58 45,30 22,58 4,58"/>
    <polygon class="c2" points="45,44 70,78 52,78 45,68 38,78 20,78"/>
    <line class="c3" x1="45" y1="90" x2="45" y2="104"/>
  </svg>
  <h1>CSR</h1>
  <div class="sub">Citizen Service Record</div>
  <p>Welcome, Citizen. To build your career dashboard, point CSR at your
     <b>StarCitizen</b> folder — the one that holds <b>LIVE</b> (and <b>PTU</b> /
     <b>TECH-PREVIEW</b> if you run them). CSR finds each channel automatically.</p>
  <button class="btn" id="pick">Select StarCitizen folder…</button>
  <div class="orline">or paste the path</div>
  <div class="pathrow">
    <input id="pathIn" type="text" spellcheck="false"
           placeholder="C:\Program Files\Roberts Space Industries\StarCitizen">
    <button class="btn2" id="usePath">Use</button>
  </div>
  <div class="spin" id="spin"></div>
  <div class="msg" id="msg"></div>
  <div class="hint">Usually C:\Program Files\Roberts Space Industries\StarCitizen &nbsp;(a LIVE folder works too)<br>
     Your logs never leave your PC · CSR v__CSR_VERSION__<br>
     Fan-made — not affiliated with CIG / RSI · <a style="color:var(--muted)" href="mailto:__CSR_CONTACT__">__CSR_CONTACT__</a></div>
</div>
<script>
const $=s=>document.querySelector(s);
const msg=$('#msg'), spin=$('#spin');
function busy(on){ $('#pick').disabled=on; $('#usePath').disabled=on; spin.style.display=on?'block':'none'; }
async function scanAndGo(){                       // folder is set on the server; run the scan
  CSRTerm.start();
  try{
    const j=await (await fetch('/api/refresh',{method:'POST'})).json();
    if(j.ok){ CSRTerm.finish(()=>location.reload()); }
    else{ CSRTerm.fail('scan failed — check the CSR window'); }
  }catch(e){ CSRTerm.fail('is the CSR window still open?'); }
}
$('#pick').onclick=async()=>{
  msg.className='msg'; msg.textContent='Opening folder picker…';
  try{
    const j=await (await fetch('/api/pick-folder',{method:'POST'})).json();
    if(j.cancelled){ msg.textContent=''; return; }
    if(!j.ok){ msg.className='msg err'; msg.textContent=(j.error||'Could not read that folder.')+' You can paste the path below instead.'; return; }
    scanAndGo();
  }catch(e){ msg.className='msg err'; msg.textContent='Picker unavailable — paste your LIVE folder path below instead.'; }
};
$('#usePath').onclick=async()=>{
  const path=$('#pathIn').value.trim();
  if(!path){ $('#pathIn').focus(); return; }
  msg.className='msg'; msg.textContent='Checking folder…';
  try{
    const j=await (await fetch('/api/set-folder',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({path})})).json();
    if(!j.ok){ msg.className='msg err'; msg.textContent=j.error||'That folder doesn’t look right.'; return; }
    scanAndGo();
  }catch(e){ msg.className='msg err'; msg.textContent='Setup failed — is the CSR window still open?'; }
};
$('#pathIn').addEventListener('keydown',e=>{ if(e.key==='Enter') $('#usePath').click(); });
</script>
<!--__TERMINAL__-->
</body></html>"""


def ONBOARD_HTML():
    return (ONBOARD_TEMPLATE
            .replace("/*__FONTS__*/", sc_names.fetch_google_fonts_embed(cache_file("sc_fonts_embed.css")))
            .replace("/*__SCROLL_CSS__*/", SCROLL_CSS)
            .replace("<!--__TERMINAL__-->", TERMINAL_HTML)
            .replace("__CSR_VERSION__", CSR_VERSION)
            .replace("__CSR_CONTACT__", CSR_CONTACT))


def LIVE_HTML():
    """The Kestrel K-7 slate (sc_slate) with the fonts filled in."""
    return sc_slate.slate_html().replace("/*__APP__*/", CSR_VERSION).replace(
        "/*__FONTS__*/", sc_names.fetch_google_fonts_embed(cache_file("sc_fonts_embed.css")))


_RESOLVERS_LOADED = False


def catalogue_ages():
    """{"ships": date, "blueprints": date, "missions": date, "stale": bool} — when each
    catalogue was last pulled, and whether any is past CACHE_MAX_DAYS."""
    ages = {"ships": SHIPS.fetched, "items": ITEMS.fetched, "blueprints": BPS.fetched,
            "missions": MIS.fetched}
    ages["stale"] = any(sc_names.cache_is_stale(v) for v in ages.values())
    ages["max_days"] = sc_names.CACHE_MAX_DAYS
    return ages


def reload_catalogues():
    """Re-pull the ship matrix, the mission index and the crafting catalogue — on the
    player's say-so (Settings > Online Data > Update now), never at boot: the
    catalogue needs one API call per blueprint and takes about two minutes."""
    global _bp_rev, _bp_cat_idx, _mis_by_dbg
    cstep("pulling the ship matrix")
    SHIPS.load(force=True)
    cstep("pulling the item catalogue — names, gun types and images")
    if ITEMS.load(force=True):
        sc_names.ITEMS = ITEMS
    cstep("pulling the contract registry")
    MIS.load(force=True)
    cstep("pulling the xparrow-lite icon lists")
    XP.load(force=True)
    cstep("pulling the crafting catalogue — one call per blueprint, about two minutes")
    BPS.load(force=True)
    # armour and clothing CSR has no picture of: ask xparrow-lite for each thumbnail
    cat = _bp_catalog_payload()
    if cat:
        todo = [r[2] for r in cat["rows"] if r[0] not in cat["img"] and r[3] in ("Armor", "Flight suits", "Clothing")]
        if todo:
            cstep(f"looking for {len(todo)} armour pictures on xparrow-lite")
            XP.probe_thumbs(todo)
    cok(f"catalogues refreshed — {len(SHIPS.by_name):,} hulls · {len(ITEMS.idx):,} items · {len(MIS.rows):,} missions · {len(BPS.rows):,} blueprints")
    _bp_rev, _bp_cat_idx, _mis_by_dbg = None, None, None
    _bp_cache.clear(); _fam_cache.clear()


def load_resolvers():
    """Load ship + item name indexes once (from app-data caches). A stale catalogue is
    reported, not refreshed — see reload_catalogues()."""
    global _RESOLVERS_LOADED
    if _RESOLVERS_LOADED:
        return
    SHIPS.cache_path = cache_file("sc_ship_matrix.json")
    ITEMS.cache_path = cache_file("sc_item_names.json")
    if SHIPS.load():
        cstep(f"ship registry synced — {len(SHIPS.by_name):,} hulls on file")
    else:
        cwarn("ship registry offline — falling back to raw hull codes")
    if ITEMS.load():
        sc_names.ITEMS = ITEMS
        cstep(f"munitions database synced — {len(ITEMS.idx):,} entries on file")
    else:
        cwarn("munitions database offline — using curated arms table")
    MIS.cache_path = cache_file("sc_missions.json")
    if MIS.load():
        cstep(f"contract registry synced — {len(MIS.rows):,} missions · {len(MIS.factions)} factions")
    else:
        cwarn("contract registry offline — blueprint planner unavailable")
    XP.cache_path = cache_file("sc_xparrow.json")
    if XP.load():
        cstep(f"fan icons on file — {len(XP.ids):,} classes from xparrow-lite")
    BPS.cache_path = cache_file("sc_blueprints.json")
    if BPS.load():
        cstep(f"crafting catalogue synced — {len(BPS.rows):,} blueprints ({BPS.version or 'unknown build'})")
    else:
        cwarn("crafting catalogue offline — blueprints shown without the missing list")
    ages = catalogue_ages()
    if ages["stale"]:
        cwarn(f"a catalogue is more than {ages['max_days']} days old — Settings > Online Data > Update now re-pulls them (about two minutes)")
    _RESOLVERS_LOADED = True


def generate(out_path, explicit_logs=None, live_path=None, quick=False):
    """Scan logs, merge with the persistent archive, build the dashboard HTML.
    The archive is the source of truth, so history survives log deletion and any
    imported sessions from other PCs are included. Returns data or None.

    quick=True re-reads only logs that are new or changed since the last scan
    (rotated backups never change), which is the normal refresh. A full scan
    re-parses everything and is what you want after a CSR update."""
    set_progress(0.02, "linking to fleet registry")
    load_resolvers()
    load_img_cache()
    channels = resolve_channels(live_path, explicit_logs)
    archived = load_archive()
    scanned, dropped = ([], 0)
    if channels:
        cstep("locating black-box archives — " + ", ".join(
            f"{_paint(lab, _WHT)} ({len(f) + (1 if l else 0)})" for lab, f, l in channels))
        scanned, dropped = scan_channels(channels,
                                         reuse=_reuse_map(archived) if quick else None)

    sessions = merge_sessions(scanned, archived)
    if not sessions:
        return None
    new_count = len(sessions) - len(archived)
    if archived:
        csub(f"archive: {len(archived):,} on file "
             f"{('· +' + format(new_count, ',') + ' new') if new_count > 0 else '· up to date'}")
    if dropped:
        csub(f"purged {dropped:,} duplicate records (cross-channel copies)")
    save_archive(sessions)                 # persist the union so history is never lost

    set_progress(0.88, "compiling service record")
    # a Full re-scan re-fetches your RSI dossier too; Quick refresh uses the
    # cached copy (refreshed on its own once a day) so it stays fast
    data = build_from_sessions(sessions, fresh_profile=not quick)
    if not data:
        return None
    set_progress(0.93, "fetching list pictures")
    try:
        data["list_art"] = build_list_art(data)
    except Exception as e:                 # pictures are decoration: never fail the page
        cwarn(f"list pictures skipped: {e}")
        data["list_art"] = {}
    set_progress(0.96, "embedding hull & armament imagery")
    save_img_cache()
    html_out = render_html(data)
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(html_out)
    set_progress(1.0, "complete")
    dc = data["ch"][data["default_channel"]]
    prim = dc["acct"][dc["primary"]]
    cok(f"service record compiled — {data['log_count']:,} sessions across "
        f"{len(data['channels'])} channel(s)")
    csub(f"{data['default_channel']} · {dc['primary']}: {prim['career']['hours']} h over "
         f"{prim['career']['sessions']} sessions, {len(prim['order'])} patches · "
         f"channels: {', '.join(data['channels'])}")
    csub(f"dossier written {_g('→', '->')} {out_path}")
    return data


# --------------------------------------------------------------------------- #
#  Local-app mode: tiny stdlib HTTP server + native folder picker
# --------------------------------------------------------------------------- #

def pick_folder_dialog():
    """Open the native Windows 'select folder' dialog via Windows PowerShell's WinForms
    FolderBrowserDialog — so we don't have to bundle Tcl/Tk (~3-4 MB) just for a picker.

    Returns the chosen path, None if cancelled, or False if the picker itself failed.

    KNOWN LIMITATION: the dialog often opens BEHIND the browser. Three approaches were
    tried and all three failed on a real machine; they're recorded so the next person
    (or the next me) doesn't spend the afternoon re-deriving them:

      * `$owner.TopMost = $true` — TopMost sets z-order between windows; it does not
        make the shell's Browse-For-Folder dialog (a separate #32770 window) topmost.
      * AllowSetForegroundWindow() + SetForegroundWindow() — Windows only honours these
        for a process that ALREADY holds the foreground. CSR's console is hidden and the
        browser owns the foreground, so the grant is refused and the call is a no-op.
      * SetWindowPos(HWND_TOPMOST) from a WinForms timer inside ShowDialog's modal pump.
        This needs no foreground rights and the timer does fire, but the dialog still
        came up behind the browser.

    The root problem is that CSR's foreground-activation rights are already spent: the
    click happens in the BROWSER, so the browser is what Windows considers to have
    earned the right to raise a window — not the background HTTP handler reacting to it.
    Rather than escalate (a visible always-on-top shim, forced input-thread attachment),
    the UI now states plainly that the dialog may be behind, and offers a paste-the-path
    box that doesn't depend on window focus at all. Fix the picker if a clean way turns
    up, but the import path is no longer blocked on it.

    The SetWindowPos timer is kept: it is harmless, and on setups where the browser is
    not fullscreen it is what makes the dialog visible at all.
    """
    init = r"C:\Program Files\Roberts Space Industries\StarCitizen\StarCitizen"
    if not os.path.isdir(init):
        init = r"C:\Program Files\Roberts Space Industries\StarCitizen"
    # Written to a temp .ps1 and run with -File: this outgrew -Command, where every
    # embedded quote needs escaping twice and a typo fails silently at runtime.
    script = """
Add-Type -AssemblyName System.Windows.Forms
Add-Type -AssemblyName System.Drawing
Add-Type -Namespace CSR -Name Win -MemberDefinition @'
  [DllImport("user32.dll", SetLastError=true)]
  public static extern IntPtr FindWindowEx(IntPtr p, IntPtr c, string cls, string title);
  [DllImport("user32.dll")]
  public static extern uint GetWindowThreadProcessId(IntPtr h, out uint pid);
  [DllImport("user32.dll")]
  public static extern bool SetWindowPos(IntPtr h, IntPtr after, int x, int y,
                                         int cx, int cy, uint flags);
  [DllImport("user32.dll")]
  public static extern bool IsWindowVisible(IntPtr h);
'@

$owner = New-Object System.Windows.Forms.Form
$owner.ShowInTaskbar = $false
$owner.Opacity = 0
$owner.StartPosition = 'Manual'
$owner.Location = New-Object System.Drawing.Point(-4000,-4000)
$owner.Size = New-Object System.Drawing.Size(1,1)
$owner.TopMost = $true
$owner.Show()

# Lift the shell dialog above every other window once it exists. HWND_TOPMOST = -1;
# SWP_NOMOVE|SWP_NOSIZE|SWP_SHOWWINDOW = 0x0043. This does not need foreground rights.
$me = [System.Diagnostics.Process]::GetCurrentProcess().Id
$timer = New-Object System.Windows.Forms.Timer
$timer.Interval = 120
$timer.Add_Tick({
  $h = [IntPtr]::Zero
  while ($true) {
    $h = [CSR.Win]::FindWindowEx([IntPtr]::Zero, $h, '#32770', $null)
    if ($h -eq [IntPtr]::Zero) { break }
    $pid_out = 0
    [void][CSR.Win]::GetWindowThreadProcessId($h, [ref]$pid_out)
    if ($pid_out -eq $me -and [CSR.Win]::IsWindowVisible($h)) {
      [void][CSR.Win]::SetWindowPos($h, [IntPtr](-1), 0, 0, 0, 0, 0x0043)
      $timer.Stop()
      break
    }
  }
})
$timer.Start()

$dlg = New-Object System.Windows.Forms.FolderBrowserDialog
$dlg.Description = 'Select your StarCitizen folder (contains LIVE, PTU, ...)'
$dlg.ShowNewFolderButton = $false
$seed = '__INIT__'
if (Test-Path $seed) { $dlg.SelectedPath = $seed }
$result = $dlg.ShowDialog($owner)
$timer.Stop()
$owner.Close()
if ($result -eq [System.Windows.Forms.DialogResult]::OK) {
  [Console]::Out.Write($dlg.SelectedPath)
}
""".replace("__INIT__", init.replace("'", "''"))

    tmp = None
    try:
        import subprocess
        import tempfile
        fd, tmp = tempfile.mkstemp(suffix=".ps1", text=True)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(script)
        r = subprocess.run(
            ["powershell", "-NoProfile", "-STA", "-ExecutionPolicy", "Bypass",
             "-WindowStyle", "Hidden", "-File", tmp],
            capture_output=True, text=True, timeout=600,
            creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        if r.returncode != 0:
            # PowerShell itself failed (missing, blocked, WinForms unavailable). This
            # used to be indistinguishable from "user pressed Cancel", so the button
            # silently reset and nobody could tell the picker was broken.
            cerr(f"folder picker failed: {(r.stderr or '').strip()[:200]}")
            return False
        return (r.stdout or "").strip() or None      # None = cancelled
    except Exception as e:
        cerr(f"folder picker unavailable: {e}")
        return False                                  # False = broken, not cancelled
    finally:
        if tmp:
            try:
                os.remove(tmp)
            except OSError:
                pass


# ---- the tray icon -------------------------------------------------------------- #
TRAY = {"t": None}


def STOP_HINT():
    if _LOG["path"]:
        return "quit from the tray icon or the status light in the page"
    return "press Ctrl+C to power down · or use the status light in the page"


def _tray_mod():
    try:
        import csr_tray
        return csr_tray
    except Exception:
        return None


def autostart_state():
    """True/False for Start with Windows, None where it can't be set."""
    m = _tray_mod()
    return m.autostart_enabled() if m else None


def set_autostart(on):
    m = _tray_mod()
    return bool(m and m.set_autostart(on))


def tray_tip(text=None):
    if TRAY["t"]:
        TRAY["t"].set_tip(text or "CSR \u00b7 watching your logs")


def start_tray(url, refresh, quit_):
    """CSR's icon in the notification area: click for the dashboard, right-click for
    the menu. Crashes and disconnects pop up as Windows notifications."""
    m = _tray_mod()
    if not m:
        return None

    def open_dash():
        webbrowser.open(url)

    def open_log():
        if _LOG["path"] and os.path.isfile(_LOG["path"]):
            os.startfile(_LOG["path"])
        else:
            os.startfile(app_dir())

    def toggle_autostart():
        m.set_autostart(not m.autostart_enabled())

    items = [("!Open dashboard", open_dash),
             ("Kestrel K-7 (show code)", lambda: webbrowser.open(url + "#kestrel")),
             ("Refresh logs", refresh),
             None,
             ("Start with Windows", (toggle_autostart, m.autostart_enabled)),
             ("Open log", open_log),
             ("Open data folder", lambda: os.startfile(app_dir())),
             None,
             ("Quit CSR", quit_)]
    ico = os.path.join(SCRIPT_DIR, "csr.ico")
    t = m.Tray("CSR \u00b7 watching your logs", items, ico_path=ico)
    if not t.start():
        return None
    TRAY["t"] = t

    def on_event(ev):
        if ev.get("severity") in ("bad", "warn"):
            t.notify(ev.get("title") or "CSR", ev.get("detail") or "",
                     "error" if ev.get("severity") == "bad" else "warn")
    _EVENT_HOOKS.append(on_event)
    return t


# One CSR per Windows user: a named lock held for the life of the process. Checking it
# is instant, where probing ports costs ~0.6 s per closed port on Windows.
_INSTANCE = {"h": None}


def claim_instance():
    """True when no other CSR is running for this user. Keeps the lock."""
    if os.name != "nt":
        return True
    try:
        import ctypes
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.CreateMutexW.restype = ctypes.c_void_p
        h = k.CreateMutexW(None, False, "Local\\CSR-Citizen-Service-Record")
        already = ctypes.get_last_error() == 183          # ERROR_ALREADY_EXISTS
        _INSTANCE["h"] = h
        return not already
    except Exception:
        return True


def release_instance():
    """Let go of the lock, so a restarted CSR can take it."""
    h, _INSTANCE["h"] = _INSTANCE["h"], None
    if h and os.name == "nt":
        try:
            import ctypes
            ctypes.windll.kernel32.CloseHandle(ctypes.c_void_p(h))
        except Exception:
            pass


def running_csr(port):
    """The address of a CSR already serving on this PC, else None."""
    import urllib.request
    for p in range(port, port + 12):
        try:
            with urllib.request.urlopen(f"http://127.0.0.1:{p}/api/status", timeout=0.6) as r:
                d = json.loads(r.read().decode("utf-8", "replace"))
            if isinstance(d, dict) and "watch" in d and "configured" in d:
                return f"http://127.0.0.1:{p}/"
        except Exception:
            continue
    return None


def serve(out_path, port=7878, explicit_logs=None, open_browser=True,
          hide_console=True):
    import http.server
    import threading
    import queue

    cfg = load_config()
    state = {"html": None, "configured": False, "generated": None,
             "log_count": 0, "live_path": cfg.get("live_path"),
             "explicit": explicit_logs, "busy": False, "sessions": len(load_archive()),
             "has_work": False, "seen": time.time()}
    gen_lock = threading.Lock()
    pick_req, pick_res = queue.Queue(), queue.Queue()

    def _power_down(restart):
        """Stop CSR from the page or the tray. On restart, relaunch with --no-browser so
        the tab you're already looking at is reused instead of a duplicate opening."""
        time.sleep(0.35)                      # let the HTTP reply flush
        _close_down()
        if restart:
            clog(f"{_paint(_g('⟳', '~'), _CY)} restarting…", _CY)
            try:
                import subprocess as _sp
                time.sleep(0.4)               # let the socket fully close
                _sp.Popen(_start_command(), cwd=os.getcwd(), env=restart_env())
                os._exit(0)
            except Exception as e:
                cerr(f"restart failed: {e}")
        tui_disable()
        clog(f"{_paint(_g('◼', '#'), _AMB)} terminal powered down. fly safe, Citizen.", _AMB)
        os._exit(0)

    def _start_command():
        # Popen, NOT os.execv: on Windows execv doesn't quote its arguments, so an
        # install path containing spaces ("G:\\My Drive\\…") is split and the
        # relaunch dies with "can't open file". Popen quotes properly.
        args = [a for a in sys.argv[1:] if a != "--no-browser"] + ["--no-browser"]
        return [sys.executable] + ([] if is_frozen() else [os.path.abspath(sys.argv[0])]) + args

    def _close_down():
        """Everything CSR holds, let go of. The process itself stays."""
        if TRAY["t"]:
            TRAY["t"].stop()                  # no dead icon left behind
        try:
            recorder.stop()                   # close an open recording cleanly
        except Exception:
            pass
        stop_phone_server()
        try:
            srv.shutdown()
            srv.server_close()                # release the port before the new process
        except Exception:
            pass
        stop_scan_workers()
        release_instance()                    # a restarted CSR takes the lock

    def ready_banner():
        """Re-print how to stop CSR once the scan output has finished, then get out of
        the way — CSR is driven from the browser, so the console is only clutter.

        The banner is printed before scanning starts, so on a first run the progress
        output pushes it off screen — leaving no visible hint of how to quit."""
        print()
        cok(f"ready — {_paint(url, _CY)}")
        csub(STOP_HINT())
        print()

    def watchdog():
        """If the console is hidden and no page has polled for a while, nothing is
        watching CSR at all — a browser tab was closed and the app would otherwise
        linger invisibly with no way to reach it short of Task Manager. Quit cleanly.
        Only ever applies while hidden; with the console visible, Ctrl+C is right there."""
        GRACE = 900                          # 15 min — long enough for a background tab
        while True:
            time.sleep(30)
            if recorder.connected:           # the game is streaming: stay up
                state["seen"] = time.time()
            if TRAY["t"] or not _CONSOLE_HIDDEN:  # the tray icon is the way back in
                continue
            if time.time() - state.get("seen", 0) > GRACE:
                show_console(True)
                clog(f"{_paint(_g('◼', '#'), _AMB)} no dashboard open for 15 minutes — "
                     f"powering down.", _AMB)
                stop_scan_workers()
                os._exit(0)

    def do_generate(quick=False):
        with gen_lock:
            state["busy"] = True
            tray_tip("CSR \u00b7 scanning your logs")
            try:
                data = generate(out_path, state["explicit"], state["live_path"],
                                quick=quick)
            except Exception as e:
                cerr(f"refresh error: {e}")
                data = None
            finally:
                state["busy"] = False
                tray_tip()
            if not data:
                state["configured"] = False
                return False
            state["html"] = open(out_path, encoding="utf-8").read()
            state["configured"] = True
            state["generated"] = data["generated"]
            state["log_count"] = data["log_count"]
            state["sessions"] = data["log_count"]
            return True

    class UpdateHost:
        """What the updater may use of CSR."""
        base_port = port                      # `port` itself is set once the server has one
        config, save_config = staticmethod(load_config), staticmethod(update_config)
        command = staticmethod(_start_command)
        leave = staticmethod(os._exit)

        @staticmethod
        def blocked():
            if _sc_process_running():
                return "game"
            if recorder.connected:
                return "recording"
            return "scan" if state["busy"] else None

        @staticmethod
        def last_page():
            return state["seen"]

        @staticmethod
        def close_down():
            _close_down()
            leave_log()

        @staticmethod
        def log(text):
            clog(text, _CY)

    # Telemetry recorder: its own thread, records while the game streams. Index upkeep
    # and the page rebuild after a recording closes run on tlm_worker, never on the
    # recorder thread or a request thread.
    tlm_root = sc_tlm_stats.tlm_dir(app_dir())
    sc_assets.setup(os.path.join(app_dir(), "models"), models_on)
    tlm_wake = threading.Event()

    def tlm_skip():
        f = recorder.status().get("file")
        return frozenset((f, os.path.basename(f))) if f else frozenset()

    def tlm_housekeeping():
        """Index new recordings, apply retention. True when the index changed."""
        try:
            skip = tlm_skip()
            before = sc_tlm_stats.load_index(tlm_root)
            sc_tlm_stats.refresh_index(tlm_root, skip=skip)
            s = tlm_settings()
            sc_tlm_stats.apply_retention(tlm_root, s.get("keep_days"), datetime.now(), skip=skip)
            cap = s.get("max_mb")
            if cap in TLM_MAX_MB and cap:
                sc_tlm_stats.apply_size_cap(tlm_root, cap * 1024 * 1024, skip=skip)
            return sc_tlm_stats.load_index(tlm_root) != before
        except Exception as e:
            cerr(f"telemetry index error: {e}")
            return False

    def tlm_worker():
        while True:
            tlm_wake.wait()
            tlm_wake.clear()
            if tlm_housekeeping() and (state["configured"] or state["has_work"]):
                do_generate(quick=True)

    def tlm_closed(_path):
        # refresh_index leaves files written in the last RECENT_S alone: wait that out
        t = threading.Timer(sc_tlm_stats.RECENT_S + 1, tlm_wake.set)
        t.daemon = True
        t.start()

    recorder = sc_telemetry.Recorder(
        tlm_root, get_settings=lambda: {**tlm_settings(), "csr": CSR_VERSION},
        game_running=_sc_process_running, pick_channel=tlm_channel_now,
        on_close=tlm_closed)

    def tlm_status():
        s = tlm_settings()
        return {"settings": {k: v for k, v in s.items() if k != "phone_key"},
                "recorder": recorder.status(),
                "channels": {lab: user_cfg_state(cdir)
                             for lab, cdir in list(_CHANNEL_DIRS.items())},
                "disk": sc_tlm_stats.disk_usage(tlm_root),
                "unmatched": _TLM_UNMATCHED,
                "phone": phone_status()}

    def phone_seen():
        state["seen"] = time.time()          # a live view polling (PC or phone) counts

    def phone_sync():
        err = phone_sync_error(live=recorder.live, on_seen=phone_seen)
        if err:
            cerr(err)

    start_name_reader()
    start_anti_afk(recorder.live)
    csr_banner()
    # scanning runs in the BACKGROUND so the browser can open onto the animated
    # loading terminal immediately, instead of waiting for the scan to finish.
    state["has_work"] = bool(resolve_channels(state["live_path"], state["explicit"]) or state["sessions"])
    if not state["has_work"]:
        cwarn("no flight recorder linked yet — the browser will walk you through setup.")

    class H(http.server.BaseHTTPRequestHandler):
        def _send(self, code, body, ctype="application/json; charset=utf-8", extra=None):
            b = body.encode("utf-8") if isinstance(body, str) else body
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(b)))
            if "Cache-Control" not in (extra or {}):
                self.send_header("Cache-Control", "no-store")
            for k, v in (extra or {}).items():
                self.send_header(k, v)
            self.end_headers()
            try:
                self.wfile.write(b)
            except Exception:
                pass

        def _refused(self, method):
            """403 for a request another site could have sent. True when refused."""
            if local_request_ok(method, self.headers, port):
                return False
            self.close_connection = True
            self._send(403, json.dumps({"ok": False, "error": "Forbidden."}))
            return True

        def do_GET(self):
            if self._refused("GET"):
                return
            p = self.path.split("?")[0]
            if p in ("/", "/index.html", "/CSR.html", "/sc_stats.html"):
                if state["configured"] and state["html"]:
                    html = state["html"].replace("null/*__PREFS__*/", prefs_script(load_prefs()), 1)
                    self._send(200, html, "text/html; charset=utf-8")
                elif state["busy"] or state["has_work"]:
                    self._send(200, BOOT_HTML(), "text/html; charset=utf-8")   # scanning → terminal
                else:
                    self._send(200, ONBOARD_HTML(), "text/html; charset=utf-8")
            elif p == "/live":
                self._send(200, LIVE_HTML(), "text/html; charset=utf-8")
            elif p == "/api/status":
                state["seen"] = time.time()    # heartbeat — see the watchdog in serve()
                self._send(200, json.dumps({
                    "configured": state["configured"], "live_path": state["live_path"],
                    "generated": state["generated"], "log_count": state["log_count"],
                    "sessions": state["sessions"], "busy": state["busy"],
                    "online": {**online_meta(), "catalogues": catalogue_ages()},
                    "console_hidden": _CONSOLE_HIDDEN,
                    "log_file": bool(_LOG["path"]),
                    "autostart": autostart_state(),
                    "console_supported": _console_hwnd() is not None,
                    "progress": _PROGRESS,
                    # live crash/disconnect watcher: unseen events + whether a game
                    # session is currently writing (the page polls faster while it is)
                    "events": watch_events(),
                    "session_live": _WATCH["live"],
                    "watch": watch_status(),
                    "tlm": recorder.status(),
                    "updates": updates_state()}))
            elif p == "/api/update/notes":
                self._send(200, json.dumps({"notes": _UPDATER["u"].notes() if _UPDATER["u"] else []}))
            elif p in sc_live_files.SOURCES:
                self._send(*sc_live_files.serve(self.path))
            elif p == "/api/telemetry/sound":
                blob = sc_sound.cue_bytes(urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).get("c", [None])[0], app_dir())
                self._send(404, "{}") if blob is None else self._send(200, blob, "audio/wav")
            elif p in ASSET_PATHS:
                self._send(*asset_answer(self.path))
            elif p == "/api/models":
                self._send(200, json.dumps(sc_assets.store().state()))
            elif p == "/api/telemetry/fast":
                serve_fast(self, recorder.live)
            elif p in ("/api/telemetry/live", "/api/telemetry/status", "/api/telemetry/ship"):
                try:
                    body = tlm_api_get(self.path, recorder.live, tlm_status, phone_seen)
                except Exception as e:
                    self._send(200, json.dumps({"ok": False, "error": str(e)}))
                    return
                self._send(200, body) if body is not None else self._send(404, "{}")
            elif p == "/api/export":
                # hand over the accumulated archive as a downloadable backup
                want_zip = "tlm=1" in (self.path.split("?", 1)[1] if "?" in self.path else "")
                try:
                    if want_zip:
                        self._send_zip()
                        return
                    raw, ctype, fname = export_payload(False, root=tlm_root)
                except Exception as e:
                    self._send(500, json.dumps({"ok": False, "error": str(e)}))
                    return
                self._send(200, raw, ctype,
                           extra={"Content-Disposition": f'attachment; filename="{fname}"'})
            else:
                self._send(404, "{}")

        def _accept_folder(self, path):
            """Validate the picked folder + save it; scanning happens on a follow-up
            /api/refresh so the page can show a spinner. Accepts either your
            StarCitizen folder (which holds LIVE / PTU / …) or a single channel
            folder. Sends the JSON reply."""
            path = (path or "").strip().strip('"')
            if not path:
                self._send(200, json.dumps({"ok": False, "error": "No folder path given."}))
                return
            if not _is_sc_folder(path):
                self._send(200, json.dumps({"ok": False,
                    "error": "That doesn't look right — pick your StarCitizen folder (the "
                             "one containing LIVE / PTU), or a LIVE folder directly."}))
                return
            if remember_folder(path) is None:
                self._send(200, json.dumps({"ok": False, "error":
                    f"Could not save {config_path()}. Folder not saved."}))
                return
            state["live_path"] = path
            self._send(200, json.dumps({"ok": True, "path": path}))

        def _send_zip(self):
            tmp, fname = export_zip_file(tlm_root)
            try:
                with open(tmp, "rb") as f:
                    size = os.fstat(f.fileno()).st_size
                    self.send_response(200)
                    self.send_header("Content-Type", "application/zip")
                    self.send_header("Content-Length", str(size))
                    self.send_header("Cache-Control", "no-store")
                    self.send_header("Content-Disposition", f'attachment; filename="{fname}"')
                    self.end_headers()
                    try:
                        shutil.copyfileobj(f, self.wfile, 1024 * 1024)
                    except Exception:
                        pass
            finally:
                os.remove(tmp)

        def _body_to_file(self, limit):
            """Read the request body into a temp file. Returns its path, None when over limit."""
            n = int(self.headers.get("Content-Length", 0) or 0)
            if n <= 0 or n > limit:
                self.close_connection = True
                return None
            fd, tmp = tempfile.mkstemp(suffix=".zip", prefix="csr-import-")
            try:
                with os.fdopen(fd, "wb") as out:
                    left = n
                    while left > 0:
                        chunk = self.rfile.read(min(1024 * 1024, left))
                        if not chunk:
                            break
                        out.write(chunk)
                        left -= len(chunk)
                if left:
                    raise OSError("upload cut short")
            except Exception:
                os.remove(tmp)
                raise
            return tmp

        def _body(self):
            n = int(self.headers.get("Content-Length", 0) or 0)
            return self.rfile.read(n).decode("utf-8", "replace") if n else ""

        def do_POST(self):
            if self._refused("POST"):
                return
            p = self.path.split("?")[0]
            if p == "/api/refresh":
                # ?full=1 re-parses every log; default reads only new/changed ones
                full = "full=1" in (self.path.split("?", 1)[1] if "?" in self.path else "")
                ok = do_generate(quick=not full)
                self._send(200 if ok else 500, json.dumps({
                    "ok": ok, "generated": state["generated"],
                    "log_count": state["log_count"]}))
            elif p == "/api/pick-folder":
                pick_req.put(True)
                path = pick_res.get()              # main thread runs the dialog
                if path is False:                  # the picker itself failed
                    self._send(200, json.dumps({"ok": False, "error":
                        "the folder picker could not open - see the CSR console"}))
                    return
                if not path:                       # user pressed Cancel
                    self._send(200, json.dumps({"ok": False, "cancelled": True}))
                    return
                self._accept_folder(path)
            elif p == "/api/set-folder":           # paste-the-path fallback
                try:
                    path = json.loads(self._body() or "{}").get("path", "")
                except Exception:
                    path = ""
                self._accept_folder(path)
            elif p == "/api/open-log":             # the tray build's log, in Notepad
                ok = bool(_LOG["path"] and os.path.isfile(_LOG["path"]))
                if ok:
                    try:
                        os.startfile(_LOG["path"])
                    except Exception:
                        ok = False
                self._send(200, json.dumps({"ok": ok}))
            elif p == "/api/autostart":            # Start with Windows on/off
                try:
                    on = bool(json.loads(self._body() or "{}").get("on"))
                except Exception:
                    on = False
                ok = set_autostart(on)
                self._send(200, json.dumps({"ok": ok, "autostart": autostart_state()}))
            elif p == "/api/prefs":                # pins / main account from the page
                try:
                    inc = json.loads(self._body() or "{}")
                except Exception:
                    inc = {}
                cur = load_prefs()
                for k in PREF_KEYS:
                    if isinstance(inc.get(k), dict):
                        cur[k] = inc[k]
                ok = save_prefs(cur)
                self._send(200, json.dumps({"ok": ok}))
            elif p == "/api/import":               # merge another PC's archive
                body = self._body()
                if not body.strip():
                    self._send(200, json.dumps({"ok": False, "error": "empty file"}))
                    return
                try:
                    added, total = import_archive_file(body)
                    try:
                        tl = json.loads(body).get("telemetry")
                    except Exception:
                        tl = None
                    n = import_telemetry(tl, {}, root=tlm_root)
                except Exception as e:
                    self._send(200, json.dumps({"ok": False, "error": str(e)}))
                    return
                try:                               # the backup's pins and main accounts
                    inc = json.loads(body).get("prefs")
                    if isinstance(inc, dict):
                        save_prefs(merge_prefs(load_prefs(), inc))
                except Exception:
                    pass
                note = None
                if n:
                    try:
                        sc_tlm_stats.refresh_index(tlm_root, skip=tlm_skip())
                    except Exception as e:
                        note = "Recordings imported, index update failed: %s" % e
                do_generate()                      # rebuild the dashboard from the merged archive
                self._send(200, json.dumps({"ok": True, "added": added, "total": total,
                                            "telemetry": n, "note": note,
                                            "log_count": state["log_count"]}))
            elif p == "/api/import-zip":           # backup zip with recordings
                try:
                    tmp = self._body_to_file(IMPORT_ZIP_MAX)
                except Exception as e:
                    self._send(200, json.dumps({"ok": False, "error": str(e)}))
                    return
                if tmp is None:
                    self._send(200, json.dumps({"ok": False, "error": "file is empty or over 2 GB"}))
                    return
                note = None
                try:
                    res = import_zip_file(tmp, root=tlm_root)
                    try:
                        sc_tlm_stats.refresh_index(tlm_root, skip=tlm_skip())
                    except Exception as e:
                        note = "Recordings imported, index update failed: %s" % e
                except zipfile.BadZipFile:
                    self._send(200, json.dumps({"ok": False, "error": "not a zip file"}))
                    return
                except Exception as e:
                    self._send(200, json.dumps({"ok": False, "error": str(e)}))
                    return
                finally:
                    os.remove(tmp)
                do_generate()
                self._send(200, json.dumps({"ok": True, **res, "note": note,
                                            "log_count": state["log_count"]}))
            elif p == "/api/console":
                try:
                    want = bool(json.loads(self._body() or "{}").get("show"))
                except Exception:
                    want = True
                ok = show_console(want)
                self._send(200, json.dumps({"ok": ok, "hidden": _CONSOLE_HIDDEN,
                                            "visible": console_visible(),
                                            "supported": _console_hwnd() is not None}))
            elif p == "/api/shutdown":
                self._send(200, json.dumps({"ok": True}))
                # reply first, then bring the process down from a side thread so the
                # browser actually receives the response
                threading.Thread(target=_power_down, args=(False,), daemon=True).start()
            elif p in ("/api/models/all", "/api/models/cancel", "/api/models/on", "/api/models/off"):
                self._body()
                st = sc_assets.store()
                ok = {"all": st.start_all, "cancel": st.cancel_all, "on": lambda: models_switch(True),
                      "off": lambda: models_switch(False)}[p.rsplit("/", 1)[1]]()
                self._send(200, json.dumps({"ok": bool(ok), "models": st.state()}))
            elif p in ("/api/update/start", "/api/update/cancel", "/api/update/seen", "/api/update/check",
                       "/api/update/settings"):
                u, what, ok = _UPDATER["u"], p.rsplit("/", 1)[1], False
                body = self._body()
                if u and what == "settings":
                    try:
                        ok = u.set_settings(json.loads(body or "{}"))
                    except ValueError:
                        ok = False
                elif u:
                    ok = {"start": u.start, "cancel": u.cancel, "seen": lambda: (u.seen(), True)[1],
                          "check": lambda: u.check(force=True)}[what]()
                self._send(200, json.dumps({"ok": bool(ok), "updates": updates_state()}))
            elif p == "/api/restart":
                self._send(200, json.dumps({"ok": True, "port": port}))
                threading.Thread(target=_power_down, args=(True,), daemon=True).start()
            elif p == "/api/refresh-online":
                # re-pull everything that comes from the network, then rebuild the
                # page. quick=True: logs haven't changed, only the online data has.
                try:
                    retried = refresh_online_data()
                except Exception as e:
                    self._send(200, json.dumps({"ok": False, "error": str(e)}))
                    return
                ok = do_generate(quick=True)
                self._send(200 if ok else 500,
                           json.dumps({"ok": ok, "retried": retried}))
            elif p == "/api/pick-import-folder":
                # Picking is its own request so the browser can wait for the native
                # dialog BEFORE opening the loading terminal — otherwise the terminal
                # sat there animating over a modal dialog the user hadn't answered yet.
                pick_req.put(True)
                path = pick_res.get()              # main thread runs the native dialog
                if path is False:                  # the picker itself failed
                    self._send(200, json.dumps({"ok": False, "error":
                        "the folder picker could not open - see the CSR console"}))
                    return
                if not path:                       # user pressed Cancel
                    self._send(200, json.dumps({"ok": False, "cancelled": True}))
                    return
                self._send(200, json.dumps({"ok": True, "path": path.strip().strip('"')}))
            elif p == "/api/import-logs":          # merge a copied folder of Game.logs
                try:
                    path = json.loads(self._body() or "{}").get("path", "")
                except Exception:
                    path = ""
                if not path:
                    self._send(200, json.dumps({"ok": False, "error": "no folder given"}))
                    return
                try:
                    added, total, scanned = import_log_folder(path.strip().strip('"'))
                except Exception as e:
                    self._send(200, json.dumps({"ok": False, "error": str(e)}))
                    return
                # merging changes the archive, so the page has to be rebuilt from it.
                # quick=True: the imported logs are already in the archive, and this
                # PC's own logs haven't changed, so there's nothing to re-read.
                do_generate(quick=True)
                self._send(200, json.dumps({"ok": True, "added": added, "total": total,
                                            "scanned": scanned,
                                            "log_count": state["log_count"]}))
            elif p == "/api/settings-apply":
                # Writes to the game's own settings file, so it is deliberately narrow:
                # only keys CSR understands, only for a known channel, always backed up,
                # and never while the game is running.
                try:
                    req = json.loads(self._body() or "{}")
                except Exception:
                    req = {}
                chan = req.get("channel")
                changes = req.get("changes") or {}
                allowed = {"AutoDetect", "SysSpec"}
                changes = {k: v for k, v in changes.items()
                           if k in allowed and str(v).lstrip("-").isdigit()}
                if not changes:
                    self._send(200, json.dumps({"ok": False, "error": "nothing valid to apply"}))
                    return
                ok, msg, applied = write_settings(_CHANNEL_DIRS.get(chan), changes)
                if ok and applied:
                    _SETTINGS_CACHE.pop(chan, None)
                    do_generate(quick=True)     # refresh the page's settings snapshot
                self._send(200, json.dumps({"ok": ok, "msg": msg, "applied": applied}))
            elif p == "/api/test-event":
                try:
                    kind = (json.loads(self._body() or "{}") or {}).get("kind", "crash")
                except Exception:
                    kind = "crash"
                n = fire_test_event(kind)
                self._send(200, json.dumps(
                    {"ok": n is not None, "raised": n or 0, "kind": kind}))
            elif p == "/api/events-ack":
                try:
                    upto = json.loads(self._body() or "{}").get("id")
                except Exception:
                    upto = None
                ack_events(upto)
                self._send(200, json.dumps({"ok": True}))
            elif p == "/api/settings-revert":
                try:
                    req = json.loads(self._body() or "{}")
                except Exception:
                    req = {}
                chan = req.get("channel")
                which = "original" if req.get("which") == "original" else "prev"
                ok, msg = restore_settings(_CHANNEL_DIRS.get(chan), which)
                if ok:
                    _SETTINGS_CACHE.pop(chan, None)
                    do_generate(quick=True)
                self._send(200, json.dumps({"ok": ok, "msg": msg, "which": which}))
            elif p == "/api/telemetry/settings":
                try:
                    req = json.loads(self._body() or "{}")
                except Exception:
                    req = None
                ok, res = validate_tlm_settings(req)
                if not ok:
                    self._send(200, json.dumps({"ok": False, "error": res}))
                    return
                saved = save_tlm_settings(res)
                if saved is None:
                    self._send(200, json.dumps({"ok": False, "error":
                        f"Could not save {config_path()}. Settings not changed."}))
                    return
                if "keep_days" in res or "max_mb" in res:
                    tlm_wake.set()             # apply the new retention off this thread
                if "phone" in res:
                    phone_sync()
                self._send(200, json.dumps(_json_safe(tlm_settings_reply(tlm_status, saved)),
                                           default=str))
            elif p == "/api/telemetry/new-link":
                if new_phone_key() is None:
                    self._send(200, json.dumps({"ok": False, "error":
                        f"Could not save {config_path()}. Link not changed."}))
                    return
                self._send(200, json.dumps(_json_safe({"ok": True, **tlm_status()}),
                                           default=str))
            elif p == "/api/telemetry/sound":
                self._send(200, json.dumps(sc_sound.play(_read_action_body(self), app_dir())))
            elif p == "/api/telemetry/afk":
                self._send(200, json.dumps(set_anti_afk(_read_action_body(self))))
            elif p == "/api/telemetry/pips":
                self._send(200, json.dumps(_PIPS.do(_read_action_body(self))))
            elif p == "/api/telemetry/action":
                self._send(200, json.dumps(slate_action(_read_action_body(self))))
            elif p == "/api/telemetry/enable":
                try:
                    chan = (json.loads(self._body() or "{}") or {}).get("channel")
                except Exception:
                    chan = None
                cdir = _CHANNEL_DIRS.get(chan) if isinstance(chan, str) else None
                ok, msg = enable_user_cfg(cdir)
                self._send(200, json.dumps({"ok": ok, "msg": msg,
                                            "state": user_cfg_state(cdir)}))
            elif p == "/api/telemetry/delete-all":
                n = sc_tlm_stats.delete_all_recordings(tlm_root, skip=tlm_skip())
                self._send(200, json.dumps({"ok": True, "deleted": n,
                                            "disk": sc_tlm_stats.disk_usage(tlm_root)}))
            else:
                self._send(404, "{}")

        def log_message(self, *a):
            pass

    srv = None
    for p in range(port, port + 12):
        try:
            srv = http.server.ThreadingHTTPServer(("127.0.0.1", p), H)
            port = p
            break
        except OSError:
            continue
    if srv is None:
        cerr("could not bind a local port.")
        sys.exit(1)

    url = f"http://127.0.0.1:{port}/"
    print()
    cok(f"terminal online — {_paint(url, _CY)}")
    csub(STOP_HINT())
    print()
    threading.Thread(target=srv.serve_forever, daemon=True).start()
    start_tray(url, lambda: threading.Thread(target=do_generate, kwargs={"quick": True}, daemon=True).start(),
               lambda: _power_down(False))
    threading.Thread(target=watchdog, daemon=True).start()
    start_watcher()      # tail Game.log for crashes / disconnects while you play
    recorder.start()     # record the game's telemetry stream while it runs
    phone_sync()         # phone view, when it's on in settings
    threading.Thread(target=tlm_worker, name="tlm-index", daemon=True).start()

    UpdateHost.port = port                    # the one that was free
    _UPDATER["u"] = updater = sc_update.Updater(UpdateHost, CSR_VERSION, app_dir(),
                                                sys.executable if is_frozen() else None)

    def update_loop():
        news = updater.take_news()
        if news and TRAY["t"]:
            TRAY["t"].notify("CSR Updated", f"{news} is running. Click for what's new.")
        while True:
            try:
                updater.tick()
            except Exception as e:
                cwarn(f"updater: {e!r}")
            time.sleep(30)                # cheap: a real call only every 6 hours
    threading.Thread(target=update_loop, name="updates", daemon=True).start()
    # Hide the console straight away rather than after the scan: the browser's
    # flight-recorder terminal is already showing that progress, so leaving this
    # window up means two things reporting the same thing. Everything printed while
    # hidden is still in the scrollback when you bring it back.
    if hide_console and _console_hwnd():
        csub("hiding this window — bring it back from the status light in the page")
        print()
        time.sleep(1.1)                       # long enough to read the URL first
        show_console(False)
    # from here the console is a fixed frame rather than a scrolling log
    chans = " · ".join(lab for lab, _f, _l in
                       (resolve_channels(state["live_path"], state["explicit"]) or []))
    tui_enable(url, chans)
    # open the browser NOW so it lands on the loading terminal while we scan
    # skipped on a restart — the tab that asked for it is still open and polling
    if open_browser:
        threading.Timer(0.4, lambda: webbrowser.open(url)).start()
    if state["has_work"]:
        # Startup is a QUICK pass: unchanged log files are reused from the archive, so
        # relaunching CSR is near-instant instead of re-reading every log again. New and
        # modified logs are still read, and an archive written by an older parser is
        # rejected wholesale by _reuse_map — so a CSR update still re-parses everything
        # exactly once, automatically, without anyone having to ask for a full re-scan.
        # The telemetry index is brought up to date afterwards on tlm_worker, which
        # rebuilds once more only if that changed anything.
        threading.Thread(
            target=lambda: (do_generate(quick=True), ready_banner(), tlm_wake.set()),
            daemon=True).start()
    else:
        tlm_wake.set()
        ready_banner()
    try:
        while True:
            try:
                pick_req.get(timeout=0.3)
            except queue.Empty:
                continue
            pick_res.put(pick_folder_dialog())
    except KeyboardInterrupt:
        tui_disable()
        print()
        clog(f"{_paint(_g('◼', '#'), _AMB)} terminal powered down. fly safe, Citizen.", _AMB)
        recorder.stop()
        stop_phone_server()
        stop_scan_workers()
        srv.shutdown()


def main():
    ap = argparse.ArgumentParser(description="CSR — Citizen Service Record · Star Citizen career dashboard")
    ap.add_argument("--logs", help="path to a LIVE\\logbackups folder (forces a single LIVE channel)")
    ap.add_argument("--live", help="your StarCitizen folder (holds LIVE/PTU/…), or a single channel folder")
    ap.add_argument("--out", default=None, help="output HTML path")
    ap.add_argument("--serve", action="store_true",
                    help="run as a local app: in-page Refresh + first-run onboarding")
    ap.add_argument("--port", type=int, default=7878)
    ap.add_argument("--open", action="store_true", help="open the result in a browser (one-shot mode)")
    ap.add_argument("--quick", action="store_true",
                    help="re-read only new/changed logs (default is a full re-scan)")
    ap.add_argument("--no-browser", action="store_true",
                    help="serve without opening a browser tab (used when restarting)")
    ap.add_argument("--allow-second", action="store_true", help=argparse.SUPPRESS)   # dev: run beside an installed CSR
    ap.add_argument("--self-test", metavar="FILE", help=argparse.SUPPRESS)       # the updater checks a download
    ap.add_argument("--apply-update", nargs=3, metavar=("FILE", "SHA256", "TOKEN"), help=argparse.SUPPRESS)  # with admin rights
    ap.add_argument("--console", action="store_true",
                    help="show a console window with CSR's output (it lives in the tray otherwise)")
    args = ap.parse_args()
    if args.self_test:
        sys.exit(self_test(args.self_test))
    if args.apply_update:
        sys.exit(sc_update.apply_update(sys.executable, *args.apply_update) if is_frozen() else 2)
    serving = args.serve or (is_frozen() and not args.open and not args.out)
    # one CSR at a time: a second start opens the running one's dashboard and leaves,
    # before it touches the log the running one is writing
    if serving and not args.allow_second and not claim_instance():
        other = running_csr(args.port)
        if other and not args.no_browser:
            webbrowser.open(other)
        return
    route_output(want_console=args.console)

    out_path = args.out or os.path.join(app_dir(), "CSR.html")

    # The packaged exe launches the app experience by default.
    if serving:
        serve(out_path, args.port, explicit_logs=args.logs,
              open_browser=not args.no_browser, hide_console=not args.console)
        return

    csr_banner()
    live_path = args.live or load_config().get("live_path")
    data = generate(out_path, explicit_logs=args.logs, live_path=live_path,
                    quick=args.quick)
    if not data:
        cerr("no flight recorder found. Pass --live \"...\\StarCitizen\", "
             "or run with --serve to link your StarCitizen folder.")
        sys.exit(1)
    if args.open:
        webbrowser.open("file:///" + out_path.replace("\\", "/"))


if __name__ == "__main__":
    import multiprocessing
    multiprocessing.freeze_support()    # scan workers in the frozen exe start here, not in main()
    main()
