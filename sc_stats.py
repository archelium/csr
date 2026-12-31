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
import atexit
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
import sc_csr_data
import sc_csr_filters
import sc_csr_search
import sc_csr_sure
import sc_csr_cards
import sc_csr_random
import sc_hold
import sc_csr_items
import sc_csr_loadouts
import sc_csr_loadfind
import sc_csr_loadgear
import sc_csr_loadsave
import sc_csr_shiplog
import sc_csr_show
import sc_csr_lean
import sc_csr_first
import sc_csr_load
import sc_loadscene
import sc_csr_mine
import sc_csr_pages
import sc_csr_placedata
import sc_csr_places
import sc_csr_ranks
import sc_csr_shops
import sc_csr_sounds
import sc_csr_space
import sc_csr_hold
import sc_csr_bp
import sc_csr_next
import sc_csr_site
import sc_sites
import sc_csr_spots
import sc_csr_weather
import sc_csr_pages2
import sc_csr_pay
import sc_csr_steel
import sc_csr_about
import sc_csr_connect
import sc_csr_where
import sc_csr_tour
import sc_csr_downloads
import sc_font
import sc_csr_trades
import sc_pay
import sc_deaths
import sc_feed
import sc_loadcode
import sc_loadouts
import sc_show
import sc_myspots
import sc_mining
import sc_plan
import sc_poi_made
import sc_qr
import sc_decoys
import sc_console
import sc_keys
import sc_livelog
import sc_live_files
import sc_off
import sc_owned
import sc_recipes
import sc_slate
import sc_slate_icon
import sc_slate_ships
import sc_squad
import sc_squad_live
import sc_support
import sc_csr_support
import sc_assets
import sc_downloads
import sc_rep
import sc_slate_meshes
import sc_screen
import sc_where
import sc_ship_log
import sc_ship_parts
import sc_sound
import sc_sounds
import sc_telemetry
import sc_tlm_stats
import sc_trades
import sc_update
import sc_update_ui
import sc_test_mark

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))

RUN = "%x" % int(time.time() * 1000)         # this start of CSR, a page opened by another one starts anew
CSR_VERSION = "2.0.0-beta.55"
CSR_CONTACT = "support@archelium.com"      # publisher/contact (archelium.com)
# Bump whenever scan_log() learns to extract something new or fixes an extraction bug.
# A quick refresh reuses archived sessions only when they were parsed by THIS version,
# so improved parsing always re-reads old logs instead of silently keeping stale numbers.
PARSER_VERSION = 39
# what the last step added is only in logs from this game version on, older ones keep what the version before it read
PARSER_STEP = (38, (5, 0))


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
    if total and phase.startswith("parsing"):
        _PROGRESS["logs"] = total            # stays, for the first page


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
        for n in range(5):
            try:
                os.replace(tmp, path)
                break
            except PermissionError:             # somebody reads it right now
                if n == 4:
                    raise
                time.sleep(.03)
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
# sc_update.py does the work. One GitHub API call at the start and every hour while CSR runs, cached in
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
    for f in ("sc_ship_matrix.json", "sc_item_names.json"):
        if not os.path.isfile(os.path.join(resource_dir(), f)):
            return 3
    if len(HTML_TEMPLATE) < 1000 or not sc_slate.slate_html():
        return 3
    with open(out, "w", encoding="utf-8") as fh:
        json.dump({"version": CSR_VERSION}, fh)
    return 0


TLM_DEFAULTS = {"record": True, "detail": "normal", "keep_days": None, "max_mb": 1000,
                "groups": sc_telemetry.DEFAULT_GROUPS, "phone": False, "phone_key": None, "read_name": True, "read_clip": False, "anti_afk": False,
                "power_keys": True, "pip_presets": None, "decoys": None, "relay": None, "squad_full": True}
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


def tlm_public(s):
    """Settings for a page: no keys. Of the relay link only the host, its key opens the relay."""
    return {**{k: v for k, v in s.items() if k not in ("phone_key", "relay")}, "relay_host": sc_squad.link_host(s.get("relay"))}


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
    Only record, detail, keep_days, max_mb, groups, phone, read_name, read_clip, anti_afk, power_keys and relay
    are taken. Other keys are dropped."""
    if not isinstance(body, dict):
        return False, "Bad request."
    out = {}
    for key in ("record", "phone", "read_name", "read_clip", "anti_afk", "power_keys"):
        if key in body:
            if not isinstance(body[key], bool):
                return False, f"{key} must be true or false."
            out[key] = body[key]
    if "relay" in body:
        v = body["relay"]
        if v is not None and not (isinstance(v, str) and (not v.strip() or sc_squad.parse_link(v))):
            if isinstance(v, str) and "csr squad" in v.lower():
                return False, "That's a squad invite. Paste it on Kestrel's SQUAD tab."
            return False, "That's not a Squad Uplink link. It looks like https://host#key."
        out["relay"] = (v or "").strip() or None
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
        return {"ok": True, "settings": tlm_public(s)}


_PLAN_NOW = {}              # "channel|account" -> rep plan worked out since the page was built


def save_own_rep(body, sessions=None):
    """Save or remove the player's own rep with a faction. body: {"channel", "account", "faction", "rep"}, an
    empty rep removes it. {"ok": True, "plan": the account's plan with it} or {"ok": False, "error"}.
    Other keys of the config are kept."""
    body = body if isinstance(body, dict) else {}
    channel, account = body.get("channel") or "LIVE", body.get("account")
    if not isinstance(account, str) or not account or not isinstance(channel, str):
        return {"ok": False, "error": "No account."}
    ok, got = sc_plan.validate_own_rep(body, MIS.factions if MIS.ok else {})
    if not ok:
        return {"ok": False, "error": got}
    sessions = account_sessions(load_archive() if sessions is None else sessions, channel, account)
    if not sessions:
        return {"ok": False, "error": "No account."}
    key, counted = sc_csr_data.rep_key(channel, account), known_rep(sessions).get(got[0], 0)
    with _CONFIG_LOCK:
        cfg = _config_for_update()
        if cfg is None:
            return {"ok": False, "error": "The settings file can't be read."}
        cfg = update_config(**{sc_plan.REP_KEY: sc_plan.with_own_rep(cfg, key, *got, counted=counted)})
    if not cfg:
        return {"ok": False, "error": "Not saved."}
    plan = sc_csr_data.plan(sys.modules[__name__], sessions, sc_plan.own_rep(cfg, key), load_prefs()["owned"].get(key))
    _PLAN_NOW[f"{channel}|{account}"] = plan
    return {"ok": True, "plan": plan}


_RANKS = None               # sc_delphi.Reader once "Read Ranks From mobiGlas" was pressed


_RANKS_BACK = {}            # {"key": account key, "was": {faction: its entry before the reading, None without one}} for Undo
_RANKS_FOR = {}             # {"channel", "account", "key"} the reading was started for, only that account gets it
_RANKS_MARK = {"id": 0, "what": "", "held": [], "out": []}     # the last save or undo, for the screen that didn't press it
_KESTREL_AT = [-1e9]        # when a Kestrel last asked


def _sounds():
    """Read under the lock: every Kestrel asks four times a second, and Windows can't replace a file that is being read."""
    with _CONFIG_LOCK:
        return sc_sounds.clean(load_config())


def ranks_state():
    s = _sounds()
    more = {"unsaved": len(_RANKS.unsaved()) if _RANKS else 0, "account": _RANKS_FOR.get("account"), "mark": dict(_RANKS_MARK), "tone": s["on"] and sc_sounds.group_on(s, "ranks"), "sounds": s["on"], "kestrel": time.monotonic() - _KESTREL_AT[0] < 15}
    return dict(_RANKS.answer(), progress=_RANKS.progress(), **more) if _RANKS else {"on": False, "state": "off", "last": None, "rows": [], "progress": None, **more}


def ranks_live():
    """What Kestrel shows while ranks are read and while some that were read aren't saved, None otherwise."""
    new = len(_RANKS.unsaved()) if _RANKS else 0
    return dict(_RANKS.progress(), state=_RANKS.state, on=_RANKS.on, new=new, save=bool(_RANKS_FOR)) if new or _RANKS and _RANKS.on else None


def ranks_press(body=None):
    """The key Read Now, on Kestrel and in the guide. It looks at the screen, nothing goes to the game."""
    return {"ok": bool(_RANKS and _RANKS.press())}


def ranks_tablet(body):
    """The keys on Kestrel: Read Now, {"do": "save"} for all that was read, {"do": "anyway"} for what was held back, {"do": "undo"}.
    Goes to the account the reading was started for, with the checks of ranks_do()."""
    do = body.get("do") if isinstance(body, dict) else None
    if not do:
        return ranks_press()
    if not _RANKS or not _RANKS_FOR:
        return {"ok": False, "error": "Save it in CSR."}
    who = {"channel": _RANKS_FOR["channel"], "account": _RANKS_FOR["account"]}
    if do == "undo":
        got = ranks_do(dict(who, do="undo"))
    elif do in ("save", "anyway"):
        _RANKS.stop()
        held = {h["faction"] for h in _RANKS_MARK["held"]}
        ranks = [[f, n] for f, n in _RANKS.good() if do == "save" or f in held]
        got = ranks_do(dict(who, do="save", ranks=ranks, anyway=do == "anyway"))
    else:
        return {"ok": False, "error": "Bad request."}
    if not got["ok"]:
        return {"ok": False, "error": got["error"]}
    import sc_delphi
    base, ladders = sc_delphi.base, _RANKS.ladders
    name = lambda f: f"{base(f)} {sc_delphi.section(f, ladders)}" if sum(base(q) == base(f) for q in MIS.factions if MIS.factions[q].get("l")) > 1 else base(f)
    return {"ok": True, "did": _RANKS_MARK["what"], "n": len({base(f) for f in set(_RANKS.sent) - {q["faction"] for q in _RANKS_MARK["out"]}}),
            "held": [{"name": name(h["faction"]), "needs": h["standing"]} for h in _RANKS_MARK["held"]],
            "out": [{"name": name(q["faction"]), "why": q["why"]} for q in _RANKS_MARK["out"]]}


def _rank_note(c):
    """One line in csr.log for a reading: how it went, without ranks or names."""
    g = lambda k: c.get(k, 0)
    cstep(f"rep reading: {g('looks')} looks, {g('secs') / max(1, g('looks')):.2f} s each, {g('page')} on a page, bars not read {g('bars')}, cards not read {g('names')}, "
          f"page without cards {g('half')}, game not in front {g('away')}. Factions: {g('read')} read, {g('seen')} opened and not read, {g('left')} not opened")


def _rank_tone(kind):
    """On the tablet when that is chosen and one is there that can play, else on the PC."""
    s, cue, now = _sounds(), "rk_" + kind, time.monotonic()
    if not sc_sounds.plays(s, cue):
        return
    tab = s["out"] != "pc" and now - _HEARS_AT[0] < 5
    if tab:
        _TONE.update(key=_TONE["key"] + 1, cue=cue, t=now)
    if s["out"] != "tab" or not tab:
        sc_sound.play({"cue": cue, "vol": s["vol"]}, app_dir())


_HEARS_AT = [-1e9]          # when a Kestrel last asked whose tablet plays sounds
_TONE = {"key": 0, "cue": None, "t": -1e9}      # the last tone for the tablet


def sounds_live():
    """What every Kestrel plays, and a tone of the rank reader for the tablet."""
    out = sc_sounds.public(_sounds())
    del out["set"]
    if time.monotonic() - _TONE["t"] < 3:
        out["tone"] = {"key": _TONE["key"], "cue": _TONE["cue"]}
    return out


def sounds_do(body):
    """A switch in Settings > Sounds or on Kestrel, see sc_sounds.change()."""
    with _CONFIG_LOCK:
        cfg = _config_for_update()
        if cfg is None:
            return {"ok": False, "error": "The settings file can't be read."}
        new, err = sc_sounds.change(cfg, body)
        if err:
            return {"ok": False, "error": err}
        if new and not update_config(**{sc_sounds.KEY: new}):
            return {"ok": False, "error": "Not saved."}
    return {"ok": True, "sounds": sc_sounds.public(_sounds())}


def ranks_do(body):
    """The page's rank reader. {"do": "start", "keep", "want": [factions CSR knows rep of]}, {"do": "stop", "over": True when it was discarded}, {"do": "press"} for Read Now, {"do": "tone", "on"},
    {"do": "undo", "channel", "account"} or {"do": "save", "channel", "account", "ranks": [[faction, rep], ...], "anyway"}. Saving goes where
    typed rep goes, all in one write. held: what can't be right and wasn't saved, "anyway" saves it too."""
    global _RANKS
    body = body if isinstance(body, dict) else {}
    do = body.get("do")
    if do == "start":
        if not MIS.ok:
            return {"ok": False, "error": "No reputation data."}
        import sc_delphi
        _RANKS = _RANKS or sc_delphi.Reader({}, said=_rank_tone, note=_rank_note)
        _RANKS.ladders = {f: v.get("l") or [] for f, v in MIS.factions.items() if v.get("l")}
        want, who = body.get("want") if isinstance(body.get("want"), list) else [], _owned_account(body)
        if _RANKS.unsaved() and _RANKS_FOR and who and who[2] != _RANKS_FOR["key"]:      # what was read for another account isn't thrown away
            return dict(ranks_state(), ok=False, other=True, error="Rep of another account isn't saved.")
        _RANKS_FOR.clear()
        if who:
            _RANKS_FOR.update(channel=who[0], account=who[1], key=who[2])
        _RANKS_MARK.update(held=[], out=[])
        if not body.get("keep"):
            _RANKS_BACK.clear()
        _RANKS.start(bool(body.get("keep")), [f for f in want if isinstance(f, str) and f in _RANKS.ladders])
        return dict(ranks_state(), ok=True)
    if do == "stop":
        if _RANKS:
            _RANKS.stop(body.get("over") is True)
        return dict(ranks_state(), ok=True)
    if do == "press":
        return dict(ranks_state(), **ranks_press())
    if do == "tone":
        res = sounds_do({"group": "ranks", "on": body.get("on")})
        if not res["ok"]:
            return res
        return dict(ranks_state(), ok=True)
    if do == "undo":
        return _ranks_undo(body)
    if do == "plan":                            # after a key on Kestrel
        who = _owned_account(body)
        return _ranks_plan(load_config(), *who) if who else {"ok": False, "error": "No account."}
    if do != "save" or not isinstance(body.get("ranks"), list) or not 0 < len(body["ranks"]) <= 200:
        return {"ok": False, "error": "Bad request."}
    who = _owned_account(body)
    if who is None:
        return {"ok": False, "error": "No account."}
    channel, account, key, sessions = who
    got, out = [], []                           # out: what can't be stored, it never stops the others
    for r in body["ranks"]:
        ok, v = sc_plan.validate_own_rep({"faction": r[0], "rep": r[1]} if isinstance(r, list) and len(r) == 2 else None, MIS.factions if MIS.ok else {})
        if not (isinstance(r, list) and len(r) == 2 and isinstance(r[0], str) and type(r[1]) is int):
            return {"ok": False, "error": "Bad request."}
        if ok:
            got.append(v)
        else:
            out.append({"faction": r[0], "rep": r[1], "why": "CSR can't save rep below 0." if r[1] < 0 else v})
    if out and not got and body.get("anyway") is True:      # typed
        return {"ok": False, "error": out[0]["why"]}
    counted, held, seen = known_rep(sessions), [], {}
    for r in (_RANKS.answer()["rows"] if _RANKS else ()):
        if r.get("at") and "rep" in r:
            seen[r["faction"], r["rep"]] = datetime.fromtimestamp(r["at"])
    if body.get("anyway") is not True:          # a contract you accepted needs more than what was read: the reading is wrong
        for fac, rep in got:
            p, at = counted.proven.get(fac), seen.get((fac, rep)) or datetime.now()
            rank = sc_plan.standing_at(MIS.factions[fac].get("l"), rep)[0]
            if p and p["rep"] > rep and p["standing"] != rank and p["at"] <= at.isoformat():
                held.append({"faction": fac, "rep": rep, "standing": p["standing"]})
        got = [q for q in got if q[0] not in {h["faction"] for h in held}]
    with _CONFIG_LOCK:
        cfg = _config_for_update()
        if cfg is None:
            return {"ok": False, "error": "The settings file can't be read."}
        mine, was = dict(cfg), sc_plan.own_rep(cfg, key)
        for fac, rep in got:            # from the time it was read on, contracts are added on top
            mine[sc_plan.REP_KEY] = sc_plan.with_own_rep(mine, key, fac, rep, counted=counted.get(fac, 0), read=True, now=seen.get((fac, rep)))
        cfg = update_config(**{sc_plan.REP_KEY: mine[sc_plan.REP_KEY]}) if got else cfg
    if got and not cfg:
        return {"ok": False, "error": "Not saved."}
    if _RANKS_BACK.get("key") != key:
        _RANKS_BACK.clear()
        _RANKS_BACK.update(key=key, was={})
    for fac, _ in got:
        _RANKS_BACK["was"].setdefault(fac, was.get(fac))
    if _RANKS:
        _RANKS.stop(True)
        _RANKS.saved(got + [(q["faction"], q["rep"]) for q in out])
    names = {f for f, _ in got} | {h["faction"] for h in held + out}
    _RANKS_MARK.update(id=_RANKS_MARK["id"] + 1, what="saved", held=[h for h in _RANKS_MARK["held"] if h["faction"] not in names] + held,
                       out=[q for q in _RANKS_MARK["out"] if q["faction"] not in names] + out)
    return dict(_ranks_plan(cfg, channel, account, key, sessions), held=held, out=out, mark=dict(_RANKS_MARK))


def _ranks_undo(body):
    """Everything saved since the reading began is as before: typed entries are back, the others count again."""
    who = _owned_account(body)
    if who is None or _RANKS_BACK.get("key") != who[2] or not _RANKS_BACK["was"]:
        return {"ok": False, "error": "Nothing to undo."}
    channel, account, key, sessions = who
    with _CONFIG_LOCK:
        cfg = _config_for_update()
        if cfg is None:
            return {"ok": False, "error": "The settings file can't be read."}
        top = {a: dict(v) for a, v in (cfg.get(sc_plan.REP_KEY) or {}).items() if isinstance(v, dict)}
        mine = top.setdefault(key, {})
        for fac, e in _RANKS_BACK["was"].items():
            if e:
                mine[fac] = e
            else:
                mine.pop(fac, None)
        if not mine:
            del top[key]
        cfg = update_config(**{sc_plan.REP_KEY: top})
    if not cfg:
        return {"ok": False, "error": "Not saved."}
    _RANKS_BACK.clear()
    if _RANKS:
        _RANKS.saved(None)
    _RANKS_MARK.update(id=_RANKS_MARK["id"] + 1, what="undone", held=[], out=[])
    return dict(_ranks_plan(cfg, channel, account, key, sessions), mark=dict(_RANKS_MARK))


def _ranks_plan(cfg, channel, account, key, sessions):
    plan = sc_csr_data.plan(sys.modules[__name__], sessions, sc_plan.own_rep(cfg, key), load_prefs()["owned"].get(key))
    _PLAN_NOW[f"{channel}|{account}"] = plan
    return {"ok": True, "plan": plan}


def _owned_account(body):
    """(channel, account, key of its marks, its sessions) of a request, None for an account CSR doesn't have."""
    body = body if isinstance(body, dict) else {}
    channel, account = body.get("channel") or "LIVE", body.get("account")
    if not isinstance(account, str) or not account or not isinstance(channel, str):
        return None
    sessions = account_sessions(load_archive(), channel, account)
    return (channel, account, sc_csr_data.rep_key(channel, account), sessions) if sessions else None


def save_owned(body):
    """Mark blueprints as owned or take marks away. body: {"channel", "account", "on": [keys], "off": [keys]}.
    {"ok": True, "owned": the account's marks, "plan": its plan with them} or {"ok": False, "error"}."""
    who = _owned_account(body)
    if not who:
        return {"ok": False, "error": "No account."}
    on, off = ([k for k in body.get(x) or [] if isinstance(k, str)] if isinstance(body.get(x) or [], list) else [] for x in ("on", "off"))
    if not BPS.ok:
        return {"ok": False, "error": "Blueprint data is missing."}
    channel, account, key, sessions = who
    me = sys.modules[__name__]
    with _PREFS_LOCK:
        prefs = load_prefs()
        prefs["owned"] = sc_owned.change(prefs["owned"], key, on, off, {r["k"] for r in BPS.rows}, sc_csr_data.owned_keys(me, sessions),
                                         datetime.now().date().isoformat())
        if not save_prefs(prefs):
            return {"ok": False, "error": "Not saved."}
    marks = prefs["owned"].get(key) or {}
    plan = sc_csr_data.plan(me, sessions, sc_plan.own_rep(load_config(), key), marks)
    _PLAN_NOW[f"{channel}|{account}"] = plan
    return {"ok": True, "owned": marks, "plan": plan}


def check_owned_list(body):
    """What a pasted list of names holds, nothing is saved: {"ok": True, "new", "have", "unknown"}."""
    who = _owned_account(body)
    if not who:
        return {"ok": False, "error": "No account."}
    if not BPS.ok:
        return {"ok": False, "error": "Blueprint data is missing."}
    text = body.get("text")
    if not isinstance(text, str) or not text.strip():
        return {"ok": False, "error": "The list is empty."}
    if text.lstrip()[:1] in "{[" and text.rstrip()[-1:] in "}]" and '"' in text:
        return {"ok": False, "error": "This file format isn't supported yet. Use a list with one name per line."}
    twice = {n for n, c in Counter(_bp_norm(r["n"]) for r in BPS.rows).items() if c > 1}
    have = sc_csr_data.owned_keys(sys.modules[__name__], who[3]) | set(load_prefs()["owned"].get(who[2]) or {})
    # a name two blueprints share is for the player to pick
    got = sc_owned.match(text, lambda n: None if _bp_norm(n) in twice else blueprint_info(n)[3] or None, have)
    if not (got["new"] or got["have"] or got["unknown"]):
        return {"ok": False, "error": "The list is empty."}
    return {"ok": True, **got}


def accepted_missions():
    """What's Next's box: Mission Plan's stops in Mission Plan's order. See sc_csr_placedata.brief()."""
    return sc_csr_placedata.brief(csr_plan(), match=_mis_match if MIS.ok else None)


def csr_plan():
    """The plan for the Mission Plan page. See sc_csr_placedata.current()."""
    live = _sc_process_running()
    if live is None:
        live = tlm_channel_now() is not None
    st = sc_livelog.get_state(_slate_log_path, lambda code: place_name(code)[0]) if live else None
    out = sc_csr_placedata.current(sys.modules[__name__], live, st, sc_livelog.get_missions() if live else None)
    if _SHARD_READER:
        out["turns"] = {n: list(v) for n, v in _SHARD_READER.turns.map.items()}     # measured since the start too
    return out


# --- phone listener --------------------------------------------------------------------
# A second HTTP server on the LAN that serves only the live view. Every request needs
# the private key from the link (?k=) or the cookie set on the first /live visit.

PHONE_PORTS = range(7890, 7900)
PHONE_COOKIE = "csrk"
_PHONE = {"srv": None, "port": None, "key": None, "live": None, "on_seen": None,
          "qr": (None, None), "dev": {}}
PHONE_HERE_S = 20           # a device that asked within this time counts as connected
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


class _Server(http.server.ThreadingHTTPServer):
    def handle_error(self, request, client_address):
        """A page that was closed before its answer came is no error, everything else goes to csr.log."""
        if not isinstance(sys.exc_info()[1], ConnectionError):
            super().handle_error(request, client_address)


class _PhoneServer(_Server):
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
        if not _same_pc(self):
            _PHONE["dev"][self.client_address[0]] = time.monotonic()
        on_seen = _PHONE["on_seen"]
        if on_seen:
            on_seen()
        try:
            body = json.dumps(_json_safe(live_payload(_PHONE["live"], *_revs(parts.query))), default=str)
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
        if parts.path not in ("/api/telemetry/action", "/api/telemetry/sound", "/api/telemetry/sounds", "/api/telemetry/afk", "/api/telemetry/clip", "/api/telemetry/pips", "/api/telemetry/decoys", "/api/telemetry/display", "/api/telemetry/spots", "/api/telemetry/gather", "/api/telemetry/refinery", "/api/telemetry/rep", "/api/telemetry/squad", "/api/support/error"):
            self._not_found()
            return
        if not self._key_ok(urllib.parse.parse_qs(parts.query)):
            self._send(403, json.dumps({"ok": False, "status": "FORBIDDEN", "message": ""}))
            return
        self._send(200, json.dumps(sc_sound.play(body, app_dir()) if parts.path.endswith("/sound")
                                   else sounds_do(body) if parts.path.endswith("/sounds")
                                   else set_anti_afk(body) if parts.path.endswith("/afk")
                                   else set_read_clip(body) if parts.path.endswith("/clip")
                                   else _PIPS.do(body, _same_pc(self)) if parts.path.endswith("/pips")
                                   else _DECOYS.do(body, _same_pc(self)) if parts.path.endswith("/decoys")
                                   else display_press(body) if parts.path.endswith("/display")
                                   else spots_press(body) if parts.path.endswith("/spots")
                                   else gather_press(body) if parts.path.endswith("/gather")
                                   else refinery_press(body) if parts.path.endswith("/refinery")
                                   else ranks_tablet(body) if parts.path.endswith("/rep")
                                   else squad_press(body) if parts.path.endswith("/squad")
                                   else {"ok": sc_support.note_error(body)} if parts.path.endswith("/error") else slate_action(body)))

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


def phone_devices():
    """How many tablets and phones show Kestrel right now."""
    now = time.monotonic()
    for ip, t in list(_PHONE["dev"].items()):
        if now - t > PHONE_HERE_S:
            _PHONE["dev"].pop(ip, None)
    return len(_PHONE["dev"]) if _PHONE["srv"] is not None else 0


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
    return {"on": True, "url": url, "qr_svg": svg, "devices": phone_devices(),
            "why": None if url else (_PHONE.get("why") or "error")}


# Game actions the Kestrel deck may send, and nothing else: a tablet with the link can't
# reach the rest of the game's 191 allowed actions. Checked against LIVE 5.0.205.
SLATE_ACTIONS = frozenset({
    # ship deck
    "v_toggle_qdrive_engagement", "v_toggle_landing_system", "v_transform_cycle", "v_vtol_toggle",
    "v_invoke_ping", "v_toggle_all_doors", "v_toggle_all_doorlocks", "v_lights", "v_atc_request",
    "v_target_hail", "v_ifcs_vector_decoupling_toggle", "v_power_toggle", "v_light_amplification_toggle",
    "v_master_mode_set_nav", "v_master_mode_set_scm",
    "v_set_guns_mode", "v_set_quantum_mode", "v_set_scan_mode", "v_set_mining_mode", "v_set_salvage_mode",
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
    # job keys (sc_slate_jobs): remote turrets, docking, loading area, mining, salvage
    "v_enter_remote_turret_1", "v_enter_remote_turret_2", "v_enter_remote_turret_3",
    "v_toggle_docking_request", "v_atc_loading_area_request",
    "v_toggle_mining_laser_type", "v_mining_use_permanent_modifier", "v_mining_use_consumable1",
    "v_mining_use_consumable2", "v_mining_use_consumable3", "v_jettison_volatile_cargo",
    "v_salvage_focus_all_heads", "v_salvage_focus_left", "v_salvage_focus_right", "v_salvage_focus_fracture",
    "v_salvage_focus_disintegrate", "v_salvage_increase_beam_spacing", "v_salvage_decrease_beam_spacing",
    "v_salvage_cycle_modifiers_focused",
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
    """Send one deck key to the game and note its answer for the support file, see _slate_action."""
    r = _slate_action(body)
    if r["status"] != "NOT_ALLOWED":
        sc_support.note_key(body["action"], r["status"], r.get("message"))
    return r


def _slate_action(body):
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
    if r.get("status") != "OK" or "ping" not in name.lower():        # AUTO sends a ping again and again
        print(f"[CSR] > {time.strftime('%H:%M:%S')} Kestrel key {name}: {str(r.get('status'))[:40]}")
    return {"ok": r.get("status") == "OK", **r}


def support_people(log, squad):
    """(names, codes) of the people around you now: party, invites, who shot whom, squad. They can stand in an error's text."""
    log, squad = log or {}, squad or {}
    party = log.get("party") or {}
    names = [log.get("me"), party.get("leader"), *(party.get("members") or [])]
    names += [a.get("who") for a in log.get("asks") or []] + [k.get("killer") for k in log.get("kills") or []]
    names += [m.get("name") for m in squad.get("members") or []]
    code = squad.get("code")
    return [n for n in names if isinstance(n, str)], [code, code.replace("-", "")] if isinstance(code, str) else []


def support_info(state, recorder):
    """What CSR knows for the support file. sc_support takes only the parts it names out of this and cleans them."""
    dirs = dict(_CHANNEL_DIRS)
    cfg, tlm = load_config(), tlm_settings()
    names = set(_KNOWN_HANDLES)
    names.update(v for v in load_prefs()["main"].values() if isinstance(v, str))
    try:                                    # a scan that failed: the accounts of the earlier ones
        with open(archive_path(), encoding="utf-8") as fh:
            names.update(json.loads('"%s"' % h) for h in set(re.findall(r'"handle": ?"((?:[^"\\]|\\.)*)"', fh.read())))
    except (OSError, ValueError):
        pass
    secrets = [tlm.get("phone_key"), tlm.get("relay"), str(tlm.get("relay") or "").partition("#")[2]]
    secrets += [sc_telemetry.read_passphrase(d) for d in dirs.values()]
    try:
        people, codes = support_people(sc_livelog.get_state(_slate_log_path, lambda code: place_name(code)[0]), _SQUAD.state() if _SQUAD else None)
        names.update(people)
        secrets += codes
    except Exception as e:
        cwarn(f"support file, party: {e!r}")
    names = {n for n in names if n.strip().lower() not in ("none", "unknown")}      # no players: "Scan error: None" became [Player]
    game = _sc_process_running()
    return {"version": CSR_VERSION, "folder": app_dir(), "channels": dirs, "scan": state.get("generated"), "error": state.get("error"),
            "config": {**cfg, "tlm": tlm, "updates": cfg.get("updates")},
            "telemetry": {**recorder, "game": game, "port": sc_support.port_state(recorder.get("state") == "live", game, recorder.get("why"), sc_telemetry.port_look)},
            "options": {c: {**user_cfg_state(d), "actions": sc_telemetry.read_profile(d)["actions"]} for c, d in dirs.items()},
            "names": names, "secrets": secrets, "users": [os.environ.get("USERNAME"), os.environ.get("COMPUTERNAME")]}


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
    """The Game.log of the channel being played, or None. CSR started after the game: the last one, for Kestrel's last session."""
    ch = tlm_channel_now() or (None if sc_livelog.following() else tlm_channel_now(None))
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


def _bodies_near(live):
    """The planets and moons the game says you're at, the innermost first."""
    state = (((live() or {}).get("snapshot") or {}).get("actor") or {}).get("state") or {}
    names = [h.get("display_name") for h in ((state.get("location") or {}).get("hierarchy") or []) if isinstance(h, dict)]
    return [n for n in reversed(names) if n in sc_where.BODIES]


_SPOTS = {}                 # (system, name) -> star-system position in Gm of every station, planet and moon


def _spots_near(live):
    """Star-system positions of the station, planet or moon the game says you're at."""
    if not _SPOTS:
        rows = [(s, q) for s, rows in sc_where.sc_poi_data.SPACE.items() for q in rows]
        count = Counter((s, q[0]) for s, q in rows)
        _SPOTS.update({(s, q[0]): tuple(v / 1e9 for v in q[3:6]) for s, q in rows if count[s, q[0]] == 1})
        _SPOTS.update({(b["sys"], n): tuple(b["c"]) for n, b in sc_where.BODIES.items()})
    state = (((live() or {}).get("snapshot") or {}).get("actor") or {}).get("state") or {}
    names = [h.get("display_name") for h in ((state.get("location") or {}).get("hierarchy") or []) if isinstance(h, dict)]
    system = next((n[:-7].lower() for n in names if n and n.endswith(" System")), None)
    return [_SPOTS[system, n] for n in reversed(names) if (system, n) in _SPOTS]


def _ship_speed(snap):
    """m/s off the ship's instruments, None when it isn't sent."""
    f = ((snap.get("vehicle") or {}).get("state") or {}).get("flight") or {}
    v = (f.get("instruments") or {}).get("speed")
    return v if isinstance(v, (int, float)) and 0 <= v < 1e10 else None


def _pace(live):
    """How fast you can be moving in km/s: on foot a run, in a ship its speed with room to speed up. None when it isn't sent."""
    d = live() or {}
    snap = d.get("snapshot") or {}
    state = (snap.get("actor") or {}).get("state") or {}
    if d.get("state") != "live" or not state:
        return None
    if state.get("locomotion") == "ON_FOOT" and not state.get("seat_name"):
        return sc_screen.FOOT_KMS
    v = _ship_speed(snap)
    return v * 1.5 / 1000 + .2 if v is not None else None


def start_name_reader(live):
    """The trial that reads the screen, and the one that waits for /showlocation. Each idle while its setting is off."""
    global _SHARD_NAMES, _SHARD_READER
    if os.name != "nt" or _SHARD_NAMES is not None:
        return
    _SHARD_NAMES = sc_screen.Names(os.path.join(app_dir(), "csr_shard_names.json"))
    r = sc_screen.Reader(lambda: bool(tlm_settings().get("read_name")),
                         lambda: sc_livelog.get_state(_slate_log_path, lambda code: place_name(code)[0]),
                         _SHARD_NAMES, cok, turns=sc_where.Turns(os.path.join(app_dir(), "csr_planet_turns.json")),
                         near=lambda: _bodies_near(live), pace=lambda: _pace(live),
                         spots=lambda: _spots_near(live))
    _SHARD_READER = r
    clip = sc_where.Clip(lambda: bool(tlm_settings().get("read_clip") or _KEEPER and _KEEPER.waiting()), r.heard,
                         front=lambda: sc_screen.game_window() is not None, say=cok)
    threading.Thread(target=clip.run, name="showlocation", daemon=True).start()
    threading.Thread(target=r.run, name="shard-name", daemon=True).start()


# refinery orders and what is mined where you are, see sc_mining
_REFINERY = sc_mining.Refinery(lambda: os.path.join(app_dir(), sc_mining.FILE))


def _refinery_key(log):
    now, me = tlm_channel_now(None), (log or {}).get("me")
    return sc_csr_data.rep_key(CHANNEL_ALIAS.get(now[0], now[0]) if now else "LIVE", me) if me else None


def refinery_press(body=None):
    """An order typed in on Kestrel, or a finished one cleared."""
    return _REFINERY.act(_refinery_key(sc_livelog.get_state(_slate_log_path, lambda code: place_name(code)[0])), body)


# the squad, see sc_squad_live. Nothing of it runs without a relay link in the settings
_SQUAD = None


def start_squad(live):
    global _SQUAD
    if _SQUAD is None:
        _SQUAD = sc_squad_live.Keeper(lambda: tlm_settings().get("relay"), live, lambda: sc_livelog.get_state(_slate_log_path, lambda code: place_name(code)[0]),
                                      lambda: _SHARD_READER, _sc_process_running, lambda: tlm_settings().get("squad_full") is not False,
                                      lambda on: save_tlm_settings({"squad_full": on}), lambda: sc_where.clip_text(1000), sc_where.clip_set,
                                      set_link=lambda link: save_tlm_settings({"relay": link}))
        atexit.register(_SQUAD.close)


def squad_press(body=None):
    """The SQUAD page's keys on Kestrel."""
    return _SQUAD.do(body) if _SQUAD else {"ok": False, "status": "NO_RELAY", "message": ""}


# your deaths and spots, see sc_myspots. The keeper starts with the readers above
_SPOT_STORE = sc_myspots.Store(lambda: os.path.join(app_dir(), sc_myspots.FILE))
_BOOK = sc_myspots.Book(_SPOT_STORE)
_LOADOUTS = sc_loadouts.Store(lambda: os.path.join(app_dir(), sc_loadouts.FILE))
_KEEPER = None


def _spot_key(handle):
    now = tlm_channel_now(None)
    return sc_csr_data.rep_key(CHANNEL_ALIAS.get(now[0], now[0]) if now else "LIVE", handle)


def start_spots(live):
    global _KEEPER
    if _KEEPER is None:
        _KEEPER = sc_myspots.Keeper(_SPOT_STORE, live, lambda: sc_livelog.get_state(_slate_log_path, lambda code: place_name(code)[0]),
                                    lambda: _SHARD_READER, _spot_key, name=lambda body, xyz: sc_myspots.near_name(sc_csr_data.catalog(), body, xyz), say=cok)
        threading.Thread(target=_KEEPER.run, name="spots", daemon=True).start()


def spots_live(log, have=None):
    """The "spots" block of the live view: Kestrel's list and what the SAVE SPOT key says."""
    me = (log or {}).get("me")
    if not me:
        return None
    out = _BOOK.for_kestrel(_spot_key(me), sc_livelog.get_died(CORPSE_BODY_RE), have)
    return dict(out, **(_KEEPER.status() if _KEEPER else {"wait": 0, "saved": None}))


def spots_press(body=None):
    """The SAVE SPOT key, {"do": "clear"} when the route from CSR's page was taken off on Kestrel,
    {"do": "ship_off", "id"} for the ship you left, {"do": "ship_back", "n"} for its UNDO."""
    if isinstance(body, dict) and body.get("do") == "clear":
        _BOOK.route = None
        return {"ok": True, "status": "OK"}
    if isinstance(body, dict) and body.get("do") in ("ship_off", "ship_back"):
        me = sc_livelog.get_state(_slate_log_path, lambda code: place_name(code)[0]).get("me")
        if not me:
            return {"ok": False, "status": "NO_SERVER"}
        return _BOOK.forget_ship(_spot_key(me), body.get("id")) if body["do"] == "ship_off" else _BOOK.ship_back(_spot_key(me), body.get("n"))
    return _KEEPER.press() if _KEEPER else {"ok": False, "status": "NO_SERVER"}


def gather_press(body):
    """A tick from Kestrel, for the account the game's log names."""
    log = sc_livelog.get_state(_slate_log_path, lambda code: place_name(code)[0])
    return save_gathered(log.get("me"), body)


def plan_change(body):
    """/api/plan with a body, see sc_csr_placedata.act(). A route for Kestrel takes the place of one to a spot."""
    res = sc_csr_placedata.act(sys.modules[__name__], body, csr_plan)
    if res["ok"] and isinstance(body, dict) and body.get("do") == "kestrel":
        _BOOK.route = None
    return res


def spots_page(channel, account, body=None):
    """/api/spots: an account's deaths and spots, after a change when there is a body."""
    if not isinstance(account, str) or not account or not isinstance(channel, str):
        return {"ok": False, "error": "No account."}
    key = sc_csr_data.rep_key(channel, account)
    log = sc_livelog.get_state(_slate_log_path, lambda code: place_name(code)[0])
    mine = str(log.get("me") or "").lower() == account.lower() and _spot_key(account) == key
    live = sc_livelog.get_died(CORPSE_BODY_RE) if mine else []
    res = _BOOK.act(key, body, live) if isinstance(body, dict) else {"ok": True}
    if res["ok"] and isinstance(body, dict) and body.get("do") == "route":
        sc_csr_placedata.take_off(sys.modules[__name__])        # Kestrel has one route, the last one handed over
    return dict(res, **_BOOK.page(key, live)) if res["ok"] else res


def loadouts_act(b):
    """Save and remove, or a code to share: {"do": "code", "loadout"} makes one, {"do": "read", "text"} reads one and saves nothing."""
    do = b.get("do") if isinstance(b, dict) else None
    if do == "code":
        L = sc_loadouts.one(b.get("loadout"))
        return {"ok": True, "code": sc_loadcode.write(L)} if L else {"ok": False, "error": "Not a loadout."}
    if do == "read":
        try:
            L, out = sc_loadcode.read(b.get("text"), sc_csr_items.SPECS.d, sc_show.paint_tags)
        except sc_loadcode.Bad as e:
            return {"ok": False, "error": str(e)}
        return {"ok": True, "loadout": L, "out": out}
    return _LOADOUTS.act(b)


class _ShipParts:
    """What the logs know about the parts of your ships, worked out when the Loadouts page asks for it first."""

    def __init__(self):
        self.lock, self.src, self.got, self.at = threading.Lock(), {}, None, None

    def take(self, sessions):
        src = {}
        for s in sessions:
            if s.get("parts") and s.get("handle"):
                src.setdefault(sc_csr_data.rep_key(s.get("channel") or "LIVE", s["handle"]), []).append(s["parts"])
        with self.lock:
            self.src, self.got = src, None

    def known(self):
        """{account key: [ship, ...]}, see sc_ship_parts.Ships.read()."""
        try:
            at = os.stat(os.path.join(sc_tlm_stats.tlm_dir(app_dir()), sc_tlm_stats.INDEX_NAME)).st_mtime_ns
        except OSError:
            at = None
        with self.lock:
            if self.got is None or self.at != at:           # a recording was read since
                self.at = at
                idx = sc_tlm_stats.load_index(sc_tlm_stats.tlm_dir(app_dir())).values()
                ships = sc_ship_parts.Ships(sc_csr_items.SPECS.d)
                self.got = {}
                for key, parts in self.src.items():
                    chan = key.split("/")[0] if "/" in key else "LIVE"
                    L = ships.read([{"parts": p} for p in parts], [e for e in idx if CHANNEL_ALIAS.get(e.get("channel"), e.get("channel") or "LIVE") == chan])
                    if L:
                        self.got[key] = L
            return self.got


_PARTS = _ShipParts()


def loadouts_page():
    """/api/loadouts: the saved ones, what you wear now, what the logs know about your ships and the names you gave them."""
    log = sc_livelog.get_state(_slate_log_path, lambda code: place_name(code)[0])
    try:
        known = _PARTS.known()
    except Exception as e:
        cwarn(f"ship parts: {e!r}")
        known = {}
    d = _LOADOUTS.data()
    return {"loadouts": d["loadouts"], "ships": d.get("ships", []), "known": known, "worn": sc_loadouts.worn(log.get("loadout"))}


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


def set_read_clip(body):
    """/showlocation on or off, from Kestrel's line for a missing position. Off by default, it reads the clipboard."""
    on = body.get("on") if isinstance(body, dict) else None
    if not isinstance(on, bool) or save_tlm_settings({"read_clip": on}) is None:
        return {"ok": False}
    return {"ok": True, "clip": on}


def set_anti_afk(body):
    """{"on": bool} from Kestrel. {"ok", "afk"}."""
    on = body.get("on") if isinstance(body, dict) else None
    if not isinstance(on, bool) or _AFK is None or save_tlm_settings({"anti_afk": on}) is None:
        return {"ok": False}
    return {"ok": True, "afk": _AFK.status()}


# Kestrel's power pips. Off by default, keys only go out while the game is in front (sc_keys)
def _same_pc(handler):
    """True when a request comes from this PC itself, also over its own network address."""
    try:
        return handler.client_address[0] in ("127.0.0.1", "::1", handler.connection.getsockname()[0])
    except (OSError, AttributeError, IndexError):
        return False


_PIPS = sc_keys.Pips(lambda: tlm_settings(), lambda ch: save_tlm_settings(ch), lambda: tlm_channel_now())
_LIVE_NOW = [None]           # the telemetry's frame for the counters, set by every poll of Kestrel
_DECOYS = sc_decoys.Decoys(lambda: tlm_settings(), lambda ch: save_tlm_settings(ch), lambda: tlm_channel_now(), _PIPS.keys,
                           lambda: ((_LIVE_NOW[0]() if _LIVE_NOW[0] else None) or {}).get("snapshot"))
_CONSOLE = sc_console.Console(lambda: sc_screen.game_window() is not None, _PIPS.keys.busy, lambda: _slate_log_path())


def display_press(body):
    """Kestrel's TURN ON and TURN OFF for the game's display info: {"level": 0 or 1}. The switch of the power keys counts here too."""
    if not tlm_settings().get("power_keys"):
        return {"ok": False, "status": "OFF"}
    return _CONSOLE.run(body.get("level") if isinstance(body, dict) else None)


def _reading(p):
    return {"t": round(p["t"], 3), "age": round(time.time() - p["t"], 2), "err": p["err"], "src": p["src"]}


# where the game is while you are off a server, and your last session
_OFF = sc_off.Keeper(lambda: os.path.join(_APP_DIR, sc_off.FILE) if _APP_DIR else None)


def _revs(query):
    q = urllib.parse.parse_qs(query)
    return q.get("sv", [None])[0], q.get("sp", [None])[0], q.get("snd", [None])[0]


_FEED_AT = sc_feed.Places()
_SITE_HOLD, _SITE_LOCK = sc_sites.Hold(), threading.Lock()
_KEPT = sc_where.Kept()


def _on_foot(snap):
    state = ((snap or {}).get("actor") or {}).get("state") or {}
    return state.get("locomotion") == "ON_FOOT" and not state.get("seat_name") if state else True     # nothing sent: you can't have left


def _keep_typed(data, srv):
    """Mark the position in srv with "keep" while a /showlocation still holds."""
    R, snap = _SHARD_READER, data.get("snapshot") or {}
    if not R:
        return
    p = R.ground if "ground" in srv else R.pos if "pos" in srv else None
    where = ((snap.get("actor") or {}).get("state") or {}).get("location") or {}
    names = [h.get("display_name") for h in where.get("hierarchy") or [] if isinstance(h, dict)]
    on = _KEPT.step(time.time(), p, srv.get("shard"), names, _on_foot(snap), _ship_speed(snap), data["log"].get("dead_at"))
    R.kept = p["t"] if on else None
    if on:
        for k in ("ground", "pos"):
            if k in srv and srv[k]["src"] == "showlocation":
                srv[k]["keep"] = True


def _site_now(data, srv):
    """{"site": the one you are at, "close": others to pick by hand}, each only when there is one."""
    R, own = _SHARD_READER, lambda q: q if q and q["id"] == srv.get("shard") and q["t"] >= (srv.get("t") or 0) else None
    if not R or not srv.get("shard"):
        return {}
    snap = data.get("snapshot") or {}
    foot, v = _on_foot(snap), _ship_speed(snap)
    with _SITE_LOCK:
        at, more = _SITE_HOLD.step(time.time(), srv["shard"], foot, v, own(R.ground), own(getattr(R, "rough", None)),
                                   data["log"].get("dead_at"), bool((srv.get("ground") or {}).get("keep")))
    return {k: q for k, q in (("site", at), ("close", more)) if q}


def _inside_now(data, srv):
    """The station or facility you are at, when it has a plan of its insides: one more to pick by hand. From your place on the ground or in
    the system, without one from the log's last place."""
    g, p = srv.get("ground"), srv.get("pos")
    if g and (g["age"] < 120 or g.get("keep")):
        return sc_sites.near_inside(g["body"], [g[k] for k in "xyz"])
    if p and (p["age"] < 120 or p.get("keep")):
        return sc_sites.near_inside(at=[p[k] * 1e6 for k in "xyz"])
    return sc_sites.near_inside(name=data["log"].get("place")) if srv.get("shard") else None


def live_payload(live, sv=None, sp=None, hears=None):
    """The live view's poll: telemetry state, display names for the guns in the frame, the
    live Game.log state (None when the log can't be read) and the known surface places
    (`sv`: the surface revision the page has, see surface_payload, `sp`: the one of your spots)."""
    _KESTREL_AT[0] = time.monotonic()
    if hears:                           # its tablet can play a sound
        _HEARS_AT[0] = _KESTREL_AT[0]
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
            srv["clip"] = bool(tlm_settings().get("read_clip"))
            srv["display"] = _SHARD_READER.shown if _SHARD_READER and tlm_settings().get("read_name") else None
            pos = _SHARD_READER and _SHARD_READER.pos
            if pos and pos["id"] == srv.get("shard") and pos["t"] >= (srv.get("t") or 0):
                # 1e-10 Gm is 0.1 m. A planet moves 35 m in 0.05 s, the times keep their decimals too
                srv["pos"] = {**{k: round(pos[k], 10) for k in "xyz"}, **_reading(pos)}
            gnd = _SHARD_READER and _SHARD_READER.ground
            if gnd and gnd["id"] == srv.get("shard") and gnd["t"] >= (srv.get("t") or 0):
                srv["ground"] = {**{k: round(gnd[k], 4) for k in "xyz"}, "body": gnd["body"], **_reading(gnd)}
                see = _SHARD_READER.facing
                if see and see["id"] == gnd["id"] and see["body"] == gnd["body"]:
                    srv["look"] = {"head": see["head"], "down": see["down"], "t": round(see["t"], 3), "age": round(time.time() - see["t"], 2)}
            _keep_typed(data, srv)
            srv.update(_site_now(data, srv))
            inn = None if srv.get("site") else _inside_now(data, srv)
            if inn:
                srv["close"] = [inn] + srv.get("close", [])
    except Exception:
        data["log"] = None
    data["people"] = data["bps"] = None
    if data["log"]:
        try:        # FEED's lists
            _FEED_AT.step(data["log"], sc_feed.place_of(data.get("snapshot")) or data["log"].get("place"), time.time())
            data["people"] = sc_feed.people(data["log"])
            data["bps"] = sc_feed.blueprints(data["log"].pop("bps", None), lambda n: blueprint_info(_bp_clean(n)))
        except Exception:
            data["people"] = data["bps"] = None
    data["turns"] = {n: list(v) for n, v in _SHARD_READER.turns.map.items()} if _SHARD_READER else {}
    try:
        data["squad"] = _SQUAD.state() if _SQUAD else None
        more = _SQUAD.classes() if _SQUAD else ()
    except Exception:
        data["squad"], more = None, ()
    data["names"] = _slate_gun_names(data.get("snapshot"), [*((data["log"] or {}).get("loadout") or {}).values(), *more])
    data["gear"] = _slate_gear(((data["log"] or {}).get("loadout") or {}).values())
    data["afk"] = _AFK.status() if _AFK else None
    data["app"] = CSR_VERSION            # an open page is older after an update: it offers to reload
    data["pips"] = _PIPS.state(data.get("snapshot"))
    _LIVE_NOW[0] = live
    data["decoys"] = _DECOYS.state()
    data["lastShip"] = _slate_last_ship(data.get("snapshot"))
    data["off"] = _OFF.step(data, data["log"], sc_livelog.last_written(), _SHARD_NAMES.map if _SHARD_NAMES else None)
    (data["log"] or {}).pop("play", None)
    data["bodyTemp"] = _slate_body_temp(data.get("snapshot"))
    data["seatShip"] = _slate_seat_ship(data.get("snapshot"), (data["log"] or {}).get("channels"))
    try:
        goals = sc_csr_placedata.mission_places(sc_livelog.get_missions(), sc_csr_data.catalog())
    except Exception:
        goals = {}
    for c in ((data["log"] or {}).get("contracts") or []):
        c["info"] = _slate_mission_info(c.get("name"))
        c["at"] = goals.get(c.get("mid")) if c.get("status") == "active" else None
    data["paid"] = _PAID.step(time.time(), (((data.get("snapshot") or {}).get("actor") or {}).get("state") or {}).get("uec_balance"), (data["log"] or {}).get("contracts"))
    data["surface"] = surface_payload((data["log"] or {}).pop("surface", None), sv)
    try:
        data["spots"] = spots_live(data["log"], sp)
    except Exception:
        data["spots"] = None
    try:
        data["gather"] = gather_live(data["log"])
    except Exception:
        data["gather"] = None
    try:
        data["mining"] = sc_mining.live(_REFINERY, _refinery_key(data["log"]), data.get("snapshot"), data["log"], data["gather"])
    except Exception:
        data["mining"] = None
    (data["log"] or {}).pop("refined", None)
    data["ranks"] = ranks_live()
    data["sounds"] = sounds_live()
    data["route"] = sc_csr_placedata.for_kestrel(sys.modules[__name__])      # handed over from CSR's Mission Plan and Places
    return data


_PAID = sc_pay.Live()


def _pay_name(title, cls):
    """(name, giver, row of the mission list) of a paid contract."""
    i = _mis_match(cls) if cls and MIS.ok else None
    row = MIS.rows[i] if i is not None else None
    return (row and sc_plan.title_of(row)) or title or "Unknown Contract", (row and row[2]) or "", i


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
        # the mass decides how hard it brakes a sink. None: the page takes a slow ship
        return None if ship is None else json.dumps({**ship, "kg": (sc_csr_items.SPECS.ship(cls) or sc_csr_items.SPECS.ship(ship.get("class")) or {}).get("kg"),
                                                       "scu": (sc_hold.hold_of(cls) or {}).get("scu")})
    if parts.path.endswith("/live"):
        on_seen()
        data = live_payload(live, *_revs(parts.query))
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
            # Kestrel says kind: k is the key of the tablet link there
            kind = q.get("kind") or q.get("k")
            if kind == "paint":                 # "ship~paint". No picture of the paint yet: the ship's own, not kept
                b = sc_show.paint_picture(q.get("c"), q.get("s"))
                if b:
                    return 200, b, "image/webp", keep
                b = sc_assets.get("ship-480" if q.get("s") == "480" else "ship-1600", str(q.get("c") or "").partition("~")[0])
                return (200, b, "image/webp", {"Cache-Control": "no-cache"}) if b else (404, "{}", "application/json", None)
            b = sc_show.hand_picture(q.get("c"), q.get("s")) if kind == "item" else None
            b = b or sc_assets.get(f"{kind}-{480 if kind == 'item' else q.get('s')}", q.get("c"))
            if not b and kind == "place":       # no photo: the picture made from the game files
                b = sc_assets.get(f"made-{q.get('s')}", sc_poi_made.by_name(q.get("c")))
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
        return save_config(cfg)


def show_on():
    """Settings > Downloads > 3D Models in the Catalog, in Loadouts and on your ships' pages."""
    return load_config().get("show3d") is not False


def show_switch(on):
    with _CONFIG_LOCK:
        cfg = load_config()
        cfg.pop("show3d", None)
        if not on:
            cfg["show3d"] = False
        return save_config(cfg)


_MY_SHIPS = []              # class of every ship the player flew, from the last scan


def my_ships(data):
    """The classes on the Ships page, of every account. LIVE's, or those of the test servers when there is nothing on LIVE."""
    def flown(ch):
        return [s.get("c") for a in (ch.get("acct") or {}).values() for s in ((a.get("csr") or {}).get("ships") or {}).get("list") or []]
    ch = data.get("ch") or {}
    rows = flown(ch.get("LIVE") or {}) or [c for x in ch.values() for c in flown(x)]
    return list(dict.fromkeys(c.lower() for c in rows if c))


def downloads_setup(folder):
    """Both stores and what Settings > Downloads knows about them."""
    return sc_downloads.setup(sc_assets.setup(folder, models_on), sc_show.setup(folder, models_on), folder,
                              load=lambda: load_config().get("downloads"), save=lambda s: update_config(downloads=s) is not None,
                              running=_sc_process_running, ships=lambda: _MY_SHIPS)


def models_state():
    return dict(sc_downloads.library().state(), on=models_on(), show=show_on())


def models_post(what, body):
    """POST /api/models/<what>. body: {"kind"} for start, stop and remove, the new choices for set."""
    lib = sc_downloads.library()
    try:
        q = json.loads(body or "{}")
    except ValueError:
        q = None
    if not isinstance(q, dict):
        return {"ok": False}
    if what in ("on", "off"):
        got = {"ok": bool(models_switch(what == "on"))}
    elif what in ("3d-on", "3d-off"):
        got = {"ok": bool(show_switch(what == "3d-on"))}
    elif what == "set":
        got = lib.set({k: v for k, v in q.items() if k != "sure"}, q.get("sure") is True)
    else:
        kind = q.get("kind")
        if kind not in sc_downloads.KINDS + (sc_downloads.MINE, "all") + (("again",) if what == "start" else ()):
            return {"ok": False}
        got = {"start": lib.start, "stop": lambda k: {"ok": lib.stop(k)}, "remove": lambda k: dict(lib.remove(k), ok=True)}[what](kind)
    return dict(got, models=models_state())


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
# account), your main account (per channel) and the blueprints you marked as owned (sc_owned). Kept apart from csr_config.json, which
# a folder change rewrites whole.
PREFS_NAME = "csr_prefs.json"
PREF_KEYS = ("pins", "main", "owned", "gathered", "trades")
_RECIPES = sc_recipes.Recipes(lambda: sc_recipes.default_path(resource_dir()))
_PREFS_LOCK = threading.RLock()


def prefs_path():
    return os.path.join(app_dir(), PREFS_NAME)


def load_prefs():
    try:
        with open(prefs_path(), encoding="utf-8") as fh:
            d = json.load(fh)
    except Exception:
        d = {}
    d = d if isinstance(d, dict) else {}
    out = {k: d.get(k) if isinstance(d.get(k), dict) else {} for k in PREF_KEYS}
    out["owned"] = sc_owned.clean(out["owned"])
    out["gathered"] = sc_recipes.clean(out["gathered"])
    out["trades"] = sc_trades.clean_marks(out["trades"])
    return out


def save_trade_marks(body):
    """Mark loads in the trade log or take marks off. body: {"key": account, "ids": [lot ids], "mark": "use", "lost" or ""}."""
    b = body if isinstance(body, dict) else {}
    with _PREFS_LOCK:
        prefs = load_prefs()
        got = sc_trades.change_marks(prefs["trades"], b.get("key"), b.get("ids"), b.get("mark"))
        if got is None:
            return {"ok": False, "error": "Bad request."}
        prefs["trades"] = got
        return {"ok": True, "marks": got.get(b["key"]) or {}} if save_prefs(prefs) else {"ok": False, "error": "Not saved."}


def gather_list(account, prefs=None):
    """What an account's tracked blueprints still need, see sc_recipes."""
    prefs = load_prefs() if prefs is None else prefs
    pins = prefs["pins"].get(account)
    return _RECIPES.gather([k for k in pins if isinstance(k, str)] if isinstance(pins, list) else [], prefs["gathered"].get(account))


def save_gathered(account, body):
    """Tick a material off or on again. body: {"n": material, "on"}. {"ok", "gathered": the account's ticks} or {"ok": False, "error"}."""
    name, on = (body.get("n"), body.get("on")) if isinstance(body, dict) else (None, None)
    if not isinstance(account, str) or not account or not isinstance(name, str) or not isinstance(on, bool):
        return {"ok": False, "error": "Bad request."}
    with _PREFS_LOCK:
        prefs = load_prefs()
        got = sc_recipes.tick(prefs["gathered"], account, gather_list(account, prefs), name, on)
        if got is None:
            return {"ok": False, "error": "The list changed. Reload the page."}
        prefs["gathered"] = got
        if not save_prefs(prefs):
            return {"ok": False, "error": "Not saved."}
    return {"ok": True, "gathered": got.get(account) or {}}


_GATHER = {"at": None, "list": None}


def gather_live(log):
    """The list for Kestrel: [[material, amount, ticked, for what]]. Read again when the preferences change."""
    me = (log or {}).get("me")
    if not me:
        return None
    try:
        at = (me, os.stat(prefs_path()).st_mtime_ns)
    except OSError:
        return []
    if _GATHER["at"] != at:
        names = {r["k"]: r["n"] for r in BPS.rows} if BPS.ok else {}
        _GATHER.update(at=at, list=[[g["n"], sc_recipes.amount(g["v"], g["piece"]), g["on"],
                                     names.get(g["f"][0], "") if len(g["f"]) == 1 else f"{len(g['f'])} blueprints"] for g in gather_list(me)])
    return _GATHER["list"]


def save_prefs(prefs):
    try:
        with _PREFS_LOCK:
            try:                              # a file that can't be read is kept beside the new one
                with open(prefs_path(), encoding="utf-8") as fh:
                    json.load(fh)
            except ValueError:
                shutil.copyfile(prefs_path(), prefs_path() + ".bad")
            except OSError:
                pass
            with open(prefs_path() + ".part", "w", encoding="utf-8") as fh:
                json.dump({k: prefs.get(k) or {} for k in PREF_KEYS}, fh, indent=2)
            os.replace(prefs_path() + ".part", prefs_path())
        return True
    except Exception as e:
        cerr(f"could not save preferences: {e}")
        return False


def merge_prefs(base, incoming):
    """Fold another set of prefs into base: pins are added per account, existing order
    first. A channel's main account is only taken when base has none. Marked blueprints are added."""
    out = {k: dict(base.get(k) or {}) for k in PREF_KEYS}
    for acct, keys in ((incoming or {}).get("pins") or {}).items():
        if not isinstance(keys, list):
            continue
        have = list(out["pins"].get(acct) or [])
        out["pins"][acct] = have + [k for k in keys if isinstance(k, str) and k not in have]
    for ch, acct in ((incoming or {}).get("main") or {}).items():
        if isinstance(acct, str) and acct and not out["main"].get(ch):
            out["main"][ch] = acct
    out["owned"] = sc_owned.merge(out["owned"], (incoming or {}).get("owned"))
    out["gathered"] = sc_recipes.merge(out["gathered"], (incoming or {}).get("gathered"))
    out["trades"] = sc_trades.merge_marks(out["trades"], (incoming or {}).get("trades"))
    return out


def prefs_script(prefs):
    """The prefs as a JS literal, safe inside a <script>."""
    return json.dumps(prefs, ensure_ascii=False).replace("</", "<\\/")


def _cache_fetched(path):
    """The "fetched" date of a JSON catalogue, or "" for a legacy bare-list file —
    cheap to read, and what decides whether a bundled copy should replace it. A list that
    changed again on the same day has a "rev" behind it: "2026-12-28.2"."""
    try:
        with open(path, encoding="utf-8") as fh:
            head = fh.read(200)
        m = re.search(r'"fetched":\s*"(\d{4}-\d\d-\d\d)"(?:,\s*"rev":\s*(\d))?', head)
        return ".".join(x for x in m.groups() if x) if m else ""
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


def tlm_channel_now(fresh=TLM_CHANNEL_FRESH_S):
    """(label, folder) of the channel whose Game.log was written last, or None. A log
    not written in the last 10 minutes doesn't count. fresh=None: however old it is."""
    best = None
    cutoff = time.time() - fresh if fresh is not None else 0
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
        _push_event("crash", "bad", f"{label}, {channel}", advice,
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
            _push_event("soft", "bad", f"Lost Your Player, {channel}",
                        "No body, nothing responds. Server fault, relog to fix it.",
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
        _push_event("boot", "warn", f"Back to the Main Menu, {channel}",
                    "The server dropped you or you left to the menu. The log shows both the same.",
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
            _push_event("crash", "bad", "Star Citizen Crashed",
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
#: the game says you are there. "Go to Asteroid Mining Base" fits many places, sc_csr_placedata.seen() leaves those out
REACHED_RE = re.compile(r'Added notification "Objective Complete: (?:go|return|travel) to ([^"\r\n]+)', re.I)    # the closing quote is often on the next line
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
CONTRACT_RE = re.compile(r"contract \[([A-Za-z][A-Za-z0-9_-]+?)(?:_\d+)?\]")      # "Eckhart_Locate-KillHVT_H" has a hyphen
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
    "STATUS_CRYENGINE_GPU_CRASH": ("Graphics Driver Crash", True,
        "The graphics card stopped responding. Update the driver. Turn off overlays and recorders like Discord, OBS and RTSS."),
    "STATUS_CRYENGINE_OUT_OF_SYSMEM": ("Out of Memory", True, "Close other programs. More memory is the real fix."),
    "STATUS_CRYENGINE_WATCH_DOG": ("Game Froze", True, "Often a slow drive or a stalled server. Keep the game on an SSD."),
    "EXCEPTION_ACCESS_VIOLATION": ("Memory Error", False, "Bug in Star Citizen. Nothing on your PC caused it."),
    "EXCEPTION_BREAKPOINT": ("Game Stopped Itself", False, "Bug in Star Citizen. Nothing on your PC caused it."),
    "STATUS_CRYENGINE_FATAL_ERROR": ("Engine Error", False, "Bug in Star Citizen. Nothing on your PC caused it."),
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


def logs_lost_ships(session):
    """Does the build of this session write a line for a destroyed ship, old or new format?"""
    p, b = _ver_tuple(session.get("patch")), _ver_tuple(session.get("build"))[:3]
    old = (0,) < p and (p < (4, 4) or (p == (4, 4) and b <= (4, 4, 162)))
    return old or logs_vehicle_kills(session.get("patch"), session.get("build"))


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


def _stretches(spans, gap=60):
    """How many times: spans less than `gap` seconds apart are one."""
    n, end = 0, None
    for a, b in sorted(spans):
        n += end is None or (a - end).total_seconds() >= gap
        end = b if end is None else max(end, b)
    return n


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
                         if round(_union_secs(v)) > 0},
                "seat_n": {k: _stretches(v) for k, v in seat.items()}}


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
        elif re.search(r"_(?:u?barrel|optics)_", cls):          # they have a size too, S1 to S3
            cat = "Weapon attachments"
            kind = "Optic" if "_optics_" in cls else "Barrel attachment"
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


def _bp_shown(name):
    """The game leaves out a space in some names: "Stoic Suppressor3"."""
    return re.sub(r"(?<=[a-z]{3})(?=\d$)", " ", name.replace("\xa0", " ").strip())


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
    display = _bp_shown(display)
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


def _missions_payload():
    """The mission index for the page: rows as cached (debug, title, faction, rank,
    standing, threshold, rep, gains, has blueprints, systems, url), standings that are
    CIG placeholders blanked, plus every faction's ladder."""
    if not MIS.ok:
        return None
    rows = []
    for r in MIS.rows:
        r = list(r)
        r[1] = sc_plan.title_of(r)
        if "PLACEHOLDER" in (r[4] or ""):
            r[4], r[5] = "", 0
        rows.append(r)
    return {"version": MIS.version, "n": len(rows), "rows": rows, "factions": MIS.factions}


def spec_ships():
    """{class: (name, maker)} for the Catalog's ships."""
    out, makers = {}, {}
    for cls, g in SHIPS.game.items():
        makers.setdefault(cls.split("_")[0], []).append(g.get("man") or "")
    for cls in sc_csr_items.SPECS.d["ships"]:
        name, maker = (SHIPS.display(cls) or ("", ""))[:2] if SHIPS.ok else ("", "")
        game = SHIPS.game.get(cls) or {}
        if name == cls.replace("_", " "):        # no record: the class in plain words is no name
            name = ""
        name = name or game.get("name")
        if not name:                                # newer than CSR's own list, "Anvil Paladin" in the game's texts
            name = sc_csr_items.SPECS.d["ships"][cls].get("name") or ""
            first, _, rest = name.partition(" ")
            maker = max(sorted(set(filter(None, makers.get(cls.split("_")[0], [])))), key=makers.get(cls.split("_")[0], []).count, default="")
            if rest and (first == "RSI" or maker.startswith(first)):
                name = rest
        if name:
            out[cls] = (name, maker or game.get("man") or "")
    others = {n for c, (n, _) in out.items() if not c.startswith("vncl_")}
    for cls, (name, _) in out.items():              # the Vanduul's own beside Esperia's copy of it
        if cls.startswith("vncl_") and name in others:
            out[cls] = ("Vanduul " + name, "Vanduul")
    return out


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
        rows.append([r["k"], _bp_shown(r["n"]), r["c"], cat, kind, 1 if r["d"] else 0, r["m"], un, _RECIPES.number(r["k"])])
    # per blueprint, from the item catalogue: [class, grade, maker]
    meta = {}
    if ITEMS.ok:
        for r in rows:
            c = (r[2] or "").lower()
            if ITEMS.meta.get(c):
                meta[r[0]] = ITEMS.meta[c]
            elif ITEMS.maker(c):                 # 5.0 items the wiki lacks: the game names the maker
                meta[r[0]] = ["", "", ITEMS.maker(c)]
    return {"version": BPS.version, "n": len(rows), "rows": rows,
            "sets": _bp_sets(rows), "fams": _bp_families(rows), "meta": meta, "recipes": _RECIPES.payload(),
            "nospec": [r[0] for r in rows if not sc_csr_items.SPECS.of(r[2])]}


def _paid_shop(name):
    """Brand and place of a shop where both are certain, "" for the many whose code says little."""
    low = (name or "").lower()
    return _pretty_shop(name).replace(" \u00b7 ", ", ") if any(k in low for k, _ in _SHOP_BRANDS) else ""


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


def stamp_secs(a, b):
    """Seconds from one log stamp to another, None for a bad one."""
    a, b = parse_dt(a), parse_dt(b)
    return round((b - a).total_seconds()) if a and b else None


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
    reached = set()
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
    accepts = sc_plan.AcceptLog()      # contracts you accepted yourself, and the shared ones
    squad_log = sc_plan.SquadLog()     # how many people finished a contract with you
    trade_log = sc_trades.TradeLog()   # buys and sales at the commodity terminals
    pay_log = sc_pay.EndLog()           # when contracts were open and ended, for what they paid
    death_log = sc_deaths.DeathLog()
    ship_log = sc_ship_log.ShipLog()   # destroyed ships and the numbers of the places you were at
    parts_log = sc_ship_parts.PartsLog()   # what is fitted on your own ships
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
                if any(k in line for k in sc_ship_log.MARKS):
                    ship_log.feed(line, p)
                if any(k in line for k in sc_ship_parts.MARKS):
                    parts_log.feed(line, p)
                if any(k in line for k in sc_trades.MARKS):
                    trade_log.feed(line, p)
                if any(k in line for k in sc_pay.MARKS):
                    pay_log.feed(line, p)
                if any(k in line for k in sc_deaths.MARKS):
                    death_log.feed(line, p, stamp_secs)
                if any(k in line for k in sc_plan.ACCEPT_MARKS):
                    accepts.feed(line, p)
                if any(k in line for k in sc_plan.SQUAD_MARKS):
                    squad_log.feed(line)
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
                    rm = REACHED_RE.search(line)
                    if rm:
                        reached.add(rm.group(1).strip().rstrip(":").strip())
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

    _sec = stamp_secs
    shiplog = ship_log.result(first, _me, me_id, _sec)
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
    ship_parts = parts_log.result()
    return {
        "patch": patch, "build": build, "start": dt0, "dur": dur, "srv": srv,
        "ships": ships, "ship_events": ship_events, "missions": missions, "weapons": weapons,
        **load_res,
        "aboard": ship_t["aboard"], "aboard_secs": ship_t["aboard_secs"],
        "crew_secs": ship_t["crew_secs"], "seat": ship_t["seat"], "seat_n": ship_t["seat_n"],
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
        "places": places_seen, "reached": sorted(reached), "surface": surface, "shiplog": shiplog,
        "died": death_log.result(first, handle, own_ids, CORPSE_BODY_RE, _sec),
        "trades": trade_log.result(first, _sec),
        "accepts": accepts.result(first, _sec), "pay": pay_log.result(first, _sec) if patch_key(patch) >= sc_pay.SINCE else {}, "air": air, "ship_kills": ship_kills, "inv": inv,
        "party_acc": party_acc, "party_secs": round(party_secs), "crimestat": crimestat,
        "haul_scu": haul_scu, "haul_runs": haul_runs, "haul_lost": haul_lost, "haul_max": haul_max,
        "haul_com": dict(haul_com), "haul_dest": dict(haul_dest),
        "contracts_cls": dict(contracts_cls), "squad": squad_log.result(),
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
        **({"parts": ship_parts} if ship_parts else {}),     # see sc_ship_parts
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
        "pay": [],                      # what contracts paid, see sc_pay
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
    agg["pay"].extend(s.get("_pay") or ())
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


def ship_namer():
    """key -> ship name as CSR shows it, None for junk. A key is a class or the crew channel's ship name."""
    seen = {}

    def named(key):
        if key not in seen:
            if is_ship_junk(key):          # "Default": a vehicle the game had no class for
                seen[key] = None
            elif not _ship_is_cls(key):
                rec = SHIPS.match_display(key)
                seen[key] = rec["name"] if rec else key
            else:
                seen[key] = SHIPS.display(key)[0]
        return seen[key]
    return named


def ship_context(sessions, tlm_index=None):
    """What ship_history() needs for every ship of these sessions, worked out once."""
    table = sc_ship_log.spot_table()
    return (ship_namer(),
            sc_ship_log.Where(sc_ship_log.known_codes(sessions, table), table, place_name, _PLACE_BODY),
            sc_tlm_stats.match(sessions, tlm_index)[0] if tlm_index else {})


def ship_history(name, sessions, tlm_index=None, ctx=None):
    """Everything the Ship page needs about one ship, by its name as CSR shows it:
    {"flights": ..., "losses": ..., "hours": ...}, see sc_ship_log. sessions of one account and
    channel, tlm_index from sc_tlm_stats.load_index() or ctx from ship_context()."""
    named, where, matched = ctx or ship_context(sessions, tlm_index)

    def mine(cls):
        return named(cls) == name
    return {"flights": sc_ship_log.ship_flights(sessions, matched, mine, where),
            "losses": sc_ship_log.ship_losses(sessions, mine, where, logs_lost_ships),
            "hours": sc_ship_log.ship_hours(sessions, name, named,
                                            lambda s: has_crew_channel(s.get("patch"), s.get("build")))}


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
        raw = sc_livelog.attacker(r["killer"])
        k = re.sub(r"_\d{6,}$", "", raw)
        if k != raw:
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
    order = (sorted(ship_named, key=lambda n: (-ship_aboard.get(n, 0), -ship_named[n]))[:24]
             if by_time else [n for n, _ in ship_named.most_common(24)])
    # most-flown ships: [name, sessions, first_date, last_date, takeoffs, aboard_h, seat_h]
    top_ships = [[n, ship_named[n], ship_first_named.get(n), ship_last_named.get(n),
                  ship_takeoffs.get(n, 0),
                  round(ship_aboard.get(n, 0) / 3600, 1), round(ship_seat.get(n, 0) / 3600, 1)]
                 for n in order]

    # ---- weapons: resolve names, drop noise, merge variants, split gun/tool ----
    gun_named, tool_named = Counter(), Counter()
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
            bp_merged[k] = [display, cat, kind, first, n, agg["bp_sessions"].get(nm, 0), key, alias, cls]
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
        "pay": sc_pay.view(agg["pay"], _pay_name),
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
                            for n, c in agg["contracts_acc"].most_common(34)],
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
                 "com": agg["haul_com"].most_common(16), "dest": agg["haul_dest"].most_common(16)},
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


def split_by_wipe(sessions, wipe):
    """(after, before) lists of sessions, see sc_plan.since_start(). Both lists come back empty when
    nothing was played on or after the wipe."""
    after = sc_plan.since_start(sessions, wipe)
    if not after:
        return [], []
    ids = {id(s) for s in after}
    return after, [s for s in sessions if id(s) not in ids]


def _rep_match(cls):
    """Row index of the mission a contract class earns its rep from, None when the list has none."""
    i = _mis_match(cls)
    return _mis_family(cls) if i is None else i


def rep_done(sessions):
    """({contract class: times} since 5.0, the same from the last wipe until then). 4.8 took all reputation,
    5.0 kept the ranks and gave them new steps."""
    since = split_by_wipe(sessions, WIPES[-1])[0] if WIPES else sessions
    new = {id(s) for s in split_by_wipe(since, sc_rep.SCALE)[0]}
    now, before = Counter(), Counter()
    for s in since:
        (now if id(s) in new else before).update(s.get("contracts_cls") or {})
    return now, before


def rep_finished(sessions):
    """Every contract finished since 5.0, see sc_plan.finished()."""
    since = split_by_wipe(sessions, WIPES[-1])[0] if WIPES else sessions
    return sc_plan.finished(split_by_wipe(since, sc_rep.SCALE)[0])


def rep_givers(sessions):
    """{contract class: faction} by the generator the log names with each accepted contract."""
    out = {}
    for s in sessions:
        for _, cls, gen, _ in ((s.get("accepts") or {}).get("own") or {}).values():
            k = sc_rep.base(cls)
            if k and k not in out:
                out[k] = sc_plan.generator_faction(gen, MIS.factions)
    return {k: f for k, f in out.items() if f}


def known_rep(sessions):
    """Counted and proven rep since the last wipe as sc_plan.KnownRep. Contracts from before 5.0 count with
    their old amounts, the rank they made carries over (sc_rep). Blueprints stayed through the wipe, so
    everything else in the career keeps counting from the start."""
    if not MIS.ok:
        return sc_plan.KnownRep()
    before, log, counted = rep_done(sessions)[1], sc_plan.earned(rep_finished(sessions), MIS.rows, _rep_match), Counter()
    for _, gains in log:
        counted.update(gains)
    counted.update(sc_rep.carried(before, MIS.factions, rep_givers(sessions))[0])
    return sc_plan.KnownRep(counted, sc_plan.proven_rep(sessions, MIS.rows, MIS.factions, WIPES[-1] if WIPES else None), log)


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


def build_account(sessions, handle, fresh_profile=False, channel=None):
    """Aggregate one account's sessions into {career, patches, eras, profile, csr...}."""
    per_patch = defaultdict(blank_patch)
    career = blank_patch()
    sessions = sc_pay.join(sessions)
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
    eras = build_eras(sessions)
    prof, orgs = fetch_profile_cached(handle, force=fresh_profile)
    months = sorted({m for k in patches for m in patches[k]["months"]})
    return {
        "career": career_f, "patches": patches, "order": order, "months": months,
        "patch_playtime": [[k, patches[k]["hours"]] for k in order],
        "eras": eras,
        "csr": {**_account_csr(sessions, channel, handle), "pay": {k["n"].lower(): [k["pay"], k["ph"] if k["ok"] else None, k["c"]] for k in reversed(career_f["pay"]["kinds"])} if career_f["pay"] else {}, "seen": sc_csr_placedata.seen(sys.modules[__name__], sessions)},
        "profile": prof,
        "orgs": orgs,
    }


def _account_csr(sessions, channel, handle):
    try:
        _BOOK.build(sys.modules[__name__], sc_csr_data.rep_key(channel, handle), sessions)
    except Exception as e:              # the page works without the deaths
        cwarn(f"deaths skipped: {e!r}")
    return sc_csr_data.account(sys.modules[__name__], sessions, channel, handle)


def split_accounts(sessions):
    """({account: sessions}, accounts with the most sessions first, the first of them) of one channel."""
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
        # never logged in on this channel: keep the sessions under "Citizen"
        by_acct["Citizen"] = by_acct.pop(None)
        accounts, primary = ["Citizen"], "Citizen"
    return by_acct, accounts, primary


def account_sessions(sessions, channel, account):
    """The sessions one account's numbers rest on."""
    return split_accounts([s for s in sessions if (s.get("channel") or "LIVE") == channel])[0].get(account) or []


def build_channel(sessions, fresh_profile=False, channel=None):
    """Group one channel's already-scanned sessions by account → dataset."""
    by_acct, accounts, primary = split_accounts(sessions)
    csub("citizens on record: " + ", ".join(f"{h} ({len(by_acct[h])})" for h in accounts))
    acct = {h: build_account(by_acct[h], h, fresh_profile, channel) for h in accounts}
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
    parsed by the CURRENT parser qualify; older ones are re-read so parser fixes land. PARSER_STEP spares
    the logs the last fix has nothing in."""
    out, (was, since) = {}, PARSER_STEP
    for s in sessions:
        v = _ver_tuple(s.get("patch")) if s.get("_pv") == was else ()
        if (s.get("_pv") == PARSER_VERSION or v and v[0] and v < since) and s.get("_src"):
            out[_file_key(s["_src"], s.get("_mt"), s.get("_sz"))] = s
    return out


SCAN_POOL_MIN = 24     # fewer logs to read than this parse in-process: a pool takes ~1 s to start


def _scan_workers():
    """A quarter of the logical CPUs, 2 to 4, and 2 while the game runs. More saves little: 8 took 41 s, 3 took 45."""
    return 2 if _sc_process_running() else max(2, min(4, (os.cpu_count() or 2) // 4))


def _scan_worker_start():
    """In a scan worker: everything else on the PC goes first."""
    import ctypes
    try:
        k = ctypes.WinDLL("kernel32")
        k.GetCurrentProcess.restype = ctypes.c_void_p
        k.SetPriorityClass(ctypes.c_void_p(k.GetCurrentProcess()), 0x40)        # IDLE_PRIORITY_CLASS
    except (AttributeError, OSError):
        pass
    _end_with_parent()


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
            with cf.ProcessPoolExecutor(max_workers=_scan_workers(), initializer=_scan_worker_start) as ex:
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
    _PARTS.take(sessions)
    _OFF.seed(sessions, PU_DESTS)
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
    profiles_ahead((h for c in order for h in split_accounts(buckets[c])[1]), force=fresh_profile)
    ch, total = {}, 0
    for c in order:
        n = len(buckets[c])
        cstep(f"{_paint(c, _WHT)} channel — {n:,} flight records on file")
        ch[c] = build_channel(buckets[c], False, c)
        ch[c]["settings"] = _SETTINGS_CACHE.get(c)
        total += n
    return {
        "channels": order,
        "default_channel": order[0],
        "ch": ch,
        "pics": sc_csr_pages2.pics(sys.modules[__name__], {"ch": ch}),
        "generated": datetime.now().strftime("%d-%b-%Y %H:%M"),
        "log_count": total,
        "bp_catalog": _bp_catalog_payload(),
        "missions": _missions_payload(),
        "csr": sc_csr_data.shared(sys.modules[__name__]),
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
    obj["spots"] = _SPOT_STORE.data()     # so do saved spots and exact deaths
    obj["loadouts"] = _LOADOUTS.data()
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
_TLM_ENTRY_KEYS = ("file", "channel", "started", "ended", "build", "groups", "v", "sum", "empty", "flights", "rises")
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


def _flights_ok(v):
    num = lambda x: isinstance(x, (int, float)) and not isinstance(x, bool) and _finite(x) and x >= 0
    text = lambda x: isinstance(x, str) and len(x) <= 120
    place = lambda p: p is None or (isinstance(p, list) and len(p) == 2 and all(text(x) for x in p))
    return isinstance(v, list) and len(v) <= 5000 and all(
        isinstance(r, list) and len(r) == 6 and num(r[0]) and (r[1] is None or num(r[1])) and text(r[2])
        and num(r[3]) and place(r[4]) and place(r[5]) for r in v)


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
        elif k == "flights":
            if not _flights_ok(v):
                continue
        elif k == "rises":
            if not (isinstance(v, list) and len(v) <= 2000 and all(isinstance(r, list) and len(r) == 2 and all(_finite(x) for x in r) for r in v)):
                continue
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
            if isinstance(obj.get("spots"), dict):
                _SPOT_STORE.take(obj["spots"])
            if isinstance(obj.get("loadouts"), dict):
                _LOADOUTS.take(obj["loadouts"])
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
    """Fetch everything CSR pulls from the network again: shop prices and catalogues now, profiles and orgs
    at the next build. Returns how the prices went: "new", "same" or "failed"."""
    global _PROFILE_CACHE
    _PROFILE_CACHE = {}
    try:
        os.remove(_profile_cache_path())
    except OSError:
        pass
    cstep("loading the shop prices")
    prices = _UPDATER["u"].prices(sc_csr_shops.PRICES, force=True) if _UPDATER["u"] else "same"
    reload_catalogues()
    stamp_online("forced")
    return prices


def prices_state():
    """The prices in use for the page, with the reason when Update Now got no newer ones."""
    u, s = _UPDATER["u"], sc_csr_shops.PRICES.state()
    return dict(s or {}, failed=u.p_error) if u and u.p_error else s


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


_PROFILE_LOCK = threading.Lock()
PROFILES_AT_ONCE = 4


def profile_fresh(handle):
    """True when this handle's profile was looked up within the last day."""
    global _PROFILE_CACHE
    if _PROFILE_CACHE is None:
        _PROFILE_CACHE = load_profile_cache()
    try:
        at = datetime.fromisoformat(_PROFILE_CACHE[(handle or "").lower()]["at"])
        return (datetime.now() - at).total_seconds() < PROFILE_TTL_D * 86400
    except Exception:
        return False


def profiles_ahead(handles, force=False):
    """Look up the profiles a page needs before it is built, a few at once. One takes seconds, and a first start with ten accounts
    needs ten. fetch_profile_cached() finds them afterwards."""
    todo = [h for h in dict.fromkeys(handles) if h and (force or not profile_fresh(h))]
    if not todo:
        return
    import concurrent.futures as cf
    set_progress(0.88, "loading profiles", 0, len(todo))
    with cf.ThreadPoolExecutor(max_workers=PROFILES_AT_ONCE) as ex:
        for n, _ in enumerate(ex.map(lambda h: fetch_profile_cached(h, force=force), todo), 1):
            set_progress(0.88 + 0.06 * n / len(todo), "loading profiles", n, len(todo))
    set_progress(0.94, "compiling service record")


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
    with _PROFILE_LOCK:
        _PROFILE_CACHE[key] = {"at": datetime.now().isoformat(), "profile": prof, "orgs": orgs}
        save_profile_cache(_PROFILE_CACHE)
        stamp_online("profile")
    return prof, orgs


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
    return (HTML_TEMPLATE
            .replace("/*__SCROLL_CSS__*/", SCROLL_CSS)
            .replace("/*__UPDATE_CSS__*/", sc_csr_connect.CONNECT_CSS + sc_update_ui.UPDATE_CSS)
            .replace("/*__CONNECT_JS__*/", sc_csr_connect.script())
            .replace("/*__UPDATE_JS__*/", sc_update_ui.UPDATE_JS)
            .replace("<!--__FRAME__-->", sc_csr_steel.FRAME_HTML)
            .replace("<!--__SOUNDS__-->", sc_csr_sounds.SOUNDS_HTML)
            .replace("<!--__ABOUT__-->", sc_csr_about.html(CSR_VERSION))
            .replace("<!--__ICON__-->", sc_csr_steel.ICON + sc_csr_support.errors("csr"))
            .replace("/*__STEEL_CSS__*/", sc_font.FACE + sc_csr_lean.readable(sc_csr_steel.STEEL_CSS + sc_csr_sure.SURE_CSS + sc_csr_pages.PAGES_CSS + sc_csr_ranks.RANKS_CSS + sc_csr_bp.BP_CSS + sc_csr_next.NEXT_CSS + sc_csr_pages2.PAGES2_CSS + sc_csr_pay.PAY_CSS + sc_csr_places.PLACES_CSS + sc_csr_spots.SPOTS_CSS + sc_csr_site.SITE_CSS + sc_csr_weather.WEATHER_CSS + sc_csr_mine.MINE_CSS + sc_csr_hold.HOLD_CSS + sc_csr_trades.TRADES_CSS + sc_csr_items.ITEMS_CSS + sc_csr_cards.CARDS_CSS + sc_csr_shops.SHOPS_CSS + sc_csr_filters.FILTERS_CSS + sc_csr_loadouts.LOADOUTS_CSS + sc_csr_loadsave.LOADSAVE_CSS + sc_csr_loadgear.LOADGEAR_CSS + sc_csr_random.RANDOM_CSS + sc_csr_loadfind.LOADFIND_CSS + sc_csr_shiplog.SHIPLOG_CSS + sc_csr_show.SHOW_CSS + sc_csr_lean.LEAN_CSS + sc_csr_tour.TOUR_CSS + sc_csr_downloads.DOWNLOADS_CSS + sc_csr_sounds.SOUNDS_CSS + sc_csr_about.ABOUT_CSS + sc_csr_where.WHERE_CSS + sc_csr_search.SEARCH_CSS))
            .replace("/*__STEEL_JS__*/", sc_csr_steel.STEEL_JS + sc_csr_sure.SURE_JS + sc_csr_pages.PAGES_JS + sc_csr_ranks.RANKS_JS + sc_csr_bp.BP_JS + sc_csr_next.NEXT_JS + sc_csr_pages2.PAGES2_JS + sc_csr_pay.PAY_JS + sc_csr_space.SPACE_JS + sc_csr_places.PLACES_JS + sc_csr_spots.SPOTS_JS + sc_csr_site.SITE_JS + sc_csr_weather.WEATHER_JS + sc_csr_mine.script() + sc_csr_hold.HOLD_JS + sc_csr_trades.TRADES_JS + sc_csr_items.script() + sc_csr_cards.script() + sc_csr_shops.SHOPS_JS + sc_csr_filters.script() + sc_csr_loadouts.script() + sc_csr_show.script() + sc_csr_tour.TOUR_JS + sc_csr_downloads.DOWNLOADS_JS + sc_csr_sounds.script() + sc_csr_about.ABOUT_JS + sc_csr_where.script() + sc_csr_search.script())
            .replace("<!--__TERMINAL__-->", sc_csr_load.TERMINAL_HTML + sc_csr_support.WINDOW_HTML)
            .replace("__CSR_VERSION__", CSR_VERSION)
            .replace("__CSR_CONTACT__", CSR_CONTACT)
            .replace("__PORT_CMD__", sc_telemetry.PORT_FIX)
            .replace("/*__DATA__*/", payload))


# --------------------------------------------------------------------------- #
#  Animated "flight-recorder" loading terminal — a full-screen SC-MFD overlay
#  shown in the BROWSER while a scan runs (onboarding + Refresh + Import).
#  Injected into both the dashboard and the onboarding page via <!--__TERMINAL__-->.
#  Exposes window.CSRTerm.start() / .finish(cb).
# --------------------------------------------------------------------------- #
def FIRST_HTML():
    """The page of a first start, from the folder to the tour: sc_csr_first.py."""
    return sc_test_mark.page(sc_csr_first.page(SCROLL_CSS, sc_csr_lean.LEAN_CSS, sc_csr_steel.ICON).replace("__CSR_CONTACT__", CSR_CONTACT))


def BOOT_HTML():
    """The page of the first start: the progress window while the scan runs, then the dashboard."""
    return sc_test_mark.page(_load_page(sc_csr_load.BOOT_HTML))


def _load_page(html):
    return (html
            .replace("/*__SCROLL_CSS__*/", SCROLL_CSS)
            .replace("/*FONT*/", sc_font.FACE)
            .replace("/*LEAN*/", sc_csr_lean.LEAN_CSS)
            .replace("__CSR_VERSION__", CSR_VERSION)
            .replace("__CSR_CONTACT__", CSR_CONTACT))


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
<!--__ICON__-->
<style>
  :root{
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
  .wrap{max-width:1180px;margin:0 auto;padding:0 20px 80px}
  .who{color:var(--cyan);font-weight:var(--w-strong)}
  .hero{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:14px;margin:8px 0 26px}
  /* Overview snapshot: four headline tiles, then a strip of supporting numbers.
     Eight equal tiles used to wrap into a lopsided 6 + 2. */
  /* a stat this patch's game build never recorded — muted so it reads "absent"{display:grid;grid-template-columns:repeat(3,1fr);gap:14px}
  /* periodic cyan light sweep across the art (flight-recorder scanner) */
  /* data the game build never recorded — muted so it reads as "absent", not "zero" */
  /* machine spec sheet — a read-out panel, one row per component */
  /* dated list of hardware / driver changes */
  /* filler rows that keep a paged list the same height on its short last page */
  /* crash rows: line 1 = when · where · verdict, line 2 = what happened + a details toggle.
     Both lines stay on one line each (ellipsis) so every row, ghost padding included,
     is the same height and the card does not move between pages. */
  /* fixed stamp column: line 2 and the details indent to exactly where line 1's text starts */
  /* "Your last crash": the where/phase line, same look as a row's line 1 text */
  /* phone widths: stamp + verdict on line 1, where/when on its own line, then the
     sentence (up to two lines). The sentence box is always two lines tall so the
     ghost rows still match. */
  /* "What has crashed you": yours to fix | Star Citizen bugs. Each row is a button that filters
     Every crash; stacks under 700px. */
  /* configuration health check — diagnosis rows, never tuning advice */
  .chk{display:flex;gap:11px;align-items:flex-start;padding:11px 13px;border-radius:9px;
    border:1px solid var(--line);border-left:3px solid var(--dim);background:var(--panel);margin-top:9px}
  .chk.bad{border-left-color:#ff5468}
  .chk.warn{border-left-color:var(--amber)}
  .chk.ok{border-left-color:#4ade80}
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
  .alert .at{font-size:13.5px;font-weight:var(--w-strong);color:var(--txt);margin-bottom:3px}
  .alert .ad{font-size:12px;color:var(--muted);line-height:1.55}
  .alert .ax{margin-left:auto;background:none;border:0;color:var(--dim);cursor:pointer;
    font-size:17px;line-height:1;padding:0 2px}
  .alert .ax:hover{color:var(--txt)}
  .alert .amore{margin-top:7px;font-family:var(--font-mono);font-size:10.5px;color:var(--dim)}
  /* A dot alone reads as decoration. The sweeping bar is the thing that says "this is
     running right now", and it is the first element in the card for that reason. */
  @keyframes wsweep{0%{left:-34%}100%{left:100%}}
  @keyframes sPulse{0%{box-shadow:0 0 0 0 rgba(74,222,128,.55)}70%{box-shadow:0 0 0 7px rgba(74,222,128,0)}
    100%{box-shadow:0 0 0 0 rgba(74,222,128,0)}}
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
  /* pager under a long list */
  /* ---- collapsible detail panels ---- */
  /* section footnotes: one line, folded detail */
  /* ---- setting level meter ---- */
  /* ---- beta badge + action grid ---- */
  .beta{display:inline-flex;align-items:center;gap:5px;padding:2px 7px;border-radius:4px;
    border:1px solid rgba(240,180,60,.45);background:rgba(240,180,60,.1);color:var(--amber);
    font-family:var(--font-mono);font-size:8.5px;letter-spacing:.16em;vertical-align:middle}
  .act{padding:12px 13px;border:1px solid var(--line);border-radius:9px;background:var(--panel2)}
  .act .row{display:flex;gap:7px;flex-wrap:wrap}
  .act button{font-family:inherit}
  .act .warn{color:var(--amber)}
  /* shareable summary block */
  .card{position:relative;background:linear-gradient(180deg,var(--panel),var(--panel2));border:1px solid var(--line);
    border-radius:14px;padding:18px;box-shadow:var(--card-shadow)}
  /* flight-recorder corner brackets (all four corners) */
  .card::before,.card::after{content:"";position:absolute;width:13px;height:13px;
    border-color:var(--cyan);opacity:.45;pointer-events:none;z-index:1}
  .card::before{top:6px;left:6px;border-left:1.5px solid;border-top:1.5px solid;border-top-left-radius:3px}
  .card::after{bottom:6px;right:6px;border-right:1.5px solid;border-bottom:1.5px solid;border-bottom-right-radius:3px}
  .card h3{margin:0 0 14px;font-size:13px;font-weight:var(--w-strong);color:var(--txt);
    text-transform:uppercase;letter-spacing:.6px;display:flex;align-items:center;gap:8px}
  /* HUD tick before every card title */
  .card h3::before{content:"";width:3px;height:12px;background:var(--cyan);border-radius:1px;
    box-shadow:0 0 6px rgba(91,209,230,.5);flex:none}
  .card h3 .u{color:var(--dim);font-weight:400;text-transform:none;letter-spacing:0;font-size:11.5px}
  /* patch tabs */
  .tabs{display:flex;flex-wrap:wrap;gap:8px;margin:6px 0 4px}
  .tab{border:1px solid var(--line);background:var(--panel);color:var(--muted);
    padding:8px 15px;border-radius:10px;cursor:pointer;font-size:13px;font-weight:var(--w-strong);
    transition:.15s;user-select:none}
  .tab:hover{color:var(--txt);border-color:var(--hover-line)}
  /* legacy PU/AC venue toggle */
  /* bars */
  .bars{display:flex;flex-direction:column;gap:11px}
  /* first-flight date list */
  .empty{color:var(--dim);font-size:12.5px;padding:8px 0}
  /* showcase classification chips */
  /* RSI profile strip */
  .profile{display:flex;align-items:center;gap:16px;background:linear-gradient(180deg,var(--panel),var(--panel2));
    border:1px solid var(--line);border-radius:14px;padding:14px 18px;margin:4px 0 8px}
  .profile img{width:58px;height:58px;border-radius:10px;object-fit:cover;border:1px solid var(--line);background:var(--tile)}
  .profile .ph{font-size:17px;font-weight:var(--w-strong)}
  .note{color:var(--dim);font-size:11.5px;margin-top:26px;line-height:1.6;border-top:1px solid var(--line);padding-top:14px}
  svg{display:block;width:100%;height:auto;overflow:visible}
  rect.hover:hover{opacity:.82;cursor:default}
  /* app shell: sidebar + main */
  .app{display:flex;min-height:100vh}
  /* the logo doubles as a home button — resets channel/account/patch to defaults */
  .csr-ic{width:1em;height:1em}
  /* inline HUD icons that replaced emoji across tiles, titles, callouts & buttons */
    .mbtn .csr-ic,.dct .csr-ic{width:18px;height:18px;vertical-align:-2px;margin-right:6px;stroke-width:1.6}
  /* the watcher's heartbeat, in the nav — green while CSR is tailing your logs, and
     faster while Star Citizen is actually writing one. Hidden entirely for a saved
     copy of the page, where nothing is running behind it. */
  /* CSS tooltip for the collapsed (icon-only) sidebar */
  main{flex:1;min-width:0}
  /* The bar itself still spans the window so its rule and blur reach both edges; the
     controls inside are capped to the same 1180px column the content uses, so they
     line up with the cards below instead of drifting off to the right. */
  /* one-time coach mark: only ever shown to people who actually have several
     accounts, and only until they answer it (choice remembered in this browser) */
  /* One square for every top-bar button. They were 44px while the bell came out at 40
     and the status light at 34, which read as three sizes of the same thing. */
  /* Just the light. The words "CSR ON" cost 50px of top bar to say what a green
     pulsing dot already says; the full state moves to a hover tooltip, and the click
     still opens the menu that can actually do something about it. */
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
  /* refresh confirm modal + progress overlay */
  .modal-back{position:fixed;inset:0;background:rgba(4,8,13,.72);backdrop-filter:blur(3px);
    display:none;align-items:center;justify-content:center;z-index:60;padding:24px}
  .modal-back.on{display:flex}
  .modal{background:linear-gradient(180deg,var(--panel),var(--panel2));border:1px solid var(--line);
    border-radius:16px;padding:28px 28px 24px;max-width:430px;width:100%;text-align:center;
    box-shadow:0 24px 70px rgba(0,0,0,.55)}
  .modal .mh{font-family:var(--font-display);font-weight:var(--w-strong);font-size:19px;letter-spacing:.5px;margin-bottom:9px}
  .modal .mb{color:var(--muted);font-size:13.5px;line-height:1.6;margin-bottom:22px}
  .modal .mactions{display:flex;gap:10px;justify-content:center}
  .mbtn{font-family:var(--font-display);font-weight:var(--w-strong);font-size:14px;letter-spacing:.5px;cursor:pointer;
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
  .onlinebar .ol-s{font-size:11.5px;color:var(--muted);line-height:1.55;margin-top:3px}
  .onlinebar .mbtn{flex:none;white-space:nowrap}
  #olWhen{color:var(--dim);font-family:var(--font-mono);font-size:10.5px}
  .datarow{display:flex;gap:12px;text-align:left;margin-bottom:6px;align-items:stretch}
  .dcard{flex:1 1 0;min-width:0;display:flex;flex-direction:column;border:1px solid var(--line);
    border-radius:12px;padding:16px 15px;background:var(--panel2)}
  .dct{font-family:var(--font-display);font-weight:var(--w-strong);font-size:13.5px;letter-spacing:.4px;margin-bottom:7px}
  .dcd{color:var(--muted);font-size:12px;line-height:1.55;margin-bottom:14px;flex:1 1 auto}
  .dcard .mbtn{width:100%;padding:10px 12px;font-size:12.5px;box-sizing:border-box;margin-top:auto}
  @media(max-width:520px){.datarow{flex-direction:column}}
  @media(max-width:820px){.datarow.three{flex-wrap:wrap}.datarow.three .dcard{flex:1 1 45%}}
  .foot-link{font-family:var(--font-mono);font-size:11px;letter-spacing:.05em;cursor:pointer;color:var(--muted);
    background:transparent;border:1px solid var(--line);border-radius:7px;padding:6px 10px;transition:.13s;width:100%}
  .foot-link:hover{color:var(--cyan);border-color:var(--hover-line)}
  /* .foot-link is width:100% for the sidebar footer it was written for. In a button
     row it has to size to its own label, and an <a> has to be boxed like a <button>
     or it renders as a bare underlined link sitting next to one. */
  .row{display:flex;gap:9px;flex-wrap:wrap;align-items:center}
  .row .foot-link{width:auto;display:inline-flex;align-items:center;
    justify-content:center;gap:7px;text-decoration:none;font-size:11.5px;padding:9px 14px;line-height:1}
  .row .foot-link .csr-ic{width:15px;height:15px;flex:none;stroke-width:1.7}
  .row .foot-link.danger{border-color:rgba(235,110,110,.45);color:#eb6e6e;background:rgba(235,110,110,.08)}
  .content{padding:22px 26px 70px;max-width:1180px}
  @media(max-width:760px){                 /* enable the hover tooltip */               /* ...and actually show it on hover */.content{padding:18px 14px 60px}}
  /* grouped sub-sections (Combat = ship / FPS / looting). A numbered badge, an icon
     tile and a full-width rule make each group read as its own block. */
  .gt{font-family:var(--font-display);font-size:16px;font-weight:var(--w-strong);letter-spacing:.05em;
    text-transform:uppercase;color:var(--txt);line-height:1.15}
  @media(max-width:760px){.gt{font-size:14px}}
  /* heatmap */
  .heat{display:grid;grid-template-columns:34px repeat(24,1fr);gap:2px}
  .heat .hx{font-size:8.5px;color:var(--dim);text-align:center}
  /* org cards */
  .orgs{display:grid;grid-template-columns:1fr 1fr;gap:14px}
  @media(max-width:700px){.orgs{grid-template-columns:1fr}}
  .note{color:var(--dim);font-size:11.5px;margin-top:26px;line-height:1.6;border-top:1px solid var(--line);padding-top:14px}
  /* section explainer callout */
  .clink{color:var(--cyan);cursor:pointer;font-weight:var(--w-strong);white-space:nowrap;
    border-bottom:1px solid transparent;transition:border-color .12s}
  .clink:hover{border-bottom-color:var(--cyan)}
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
.card{
  background:var(--glass);border:1px solid var(--glass-line);box-shadow:var(--glass-shadow);
  -webkit-backdrop-filter:blur(24px);backdrop-filter:blur(24px)}
.card{border-radius:var(--r-lg);padding:22px 24px}
.card::before,.card::after{display:none}        /* corner brackets: hero + patch chart only */
.card h3{font-size:15px;font-weight:var(--w-strong);letter-spacing:.06em;margin:0 0 16px}
.card h3::before{display:none}
.card h3 .u{font-family:var(--font-mono);font-size:12px;color:var(--dim)}
/* ---- section titles ---- */
/* ---- group(n, icon, title, sub, body) ---- */
.gt{font-size:18px;font-weight:var(--w-strong);letter-spacing:.04em}
/* ---- kpiRow([[icon,value,label,sub,'na']]) ---- */
.hero{gap:16px}
           /* accent line belongs to the page hero only */
/* ---- miniTile ---- */
/* ---- hbars() / barsCard ---- */
.bars{gap:14px}
  /* long ship names ellipsise */
/* ---- callout / empty ---- */
.empty{font-size:13px}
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
/* the bar and the cards share one fluid width and the same side padding, so their
   edges line up at any window size */
.content{max-width:none}
.content{padding-left:32px;padding-right:32px}
/* charts keep their aspect ratio. On a very wide window a full-width chart stops
   growing taller here and centres in its card */
.content .card svg{max-height:460px}
/* ---- top-right menus: layout pass ---- */
.modal{position:relative}
/* scrollbars: clear of the rounded corners, and inside the right padding of the long modal */
.modal,.kpop{--sb-inset:12px}
@media(any-pointer:fine){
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
#olWhen{display:block;margin-top:6px;font-size:11.5px;line-height:1.5}
.onlinebar{flex-wrap:wrap}.onlinebar>div:first-child{flex:1 1 0;min-width:0}.onlinebar .mbtn{min-width:8.9rem}#olPrices{flex:1 0 100%;box-sizing:border-box;display:flex;align-items:center;gap:12px;padding-top:12px;border-top:1px solid var(--l1)}#olPrices[hidden]{display:none}#olPrices i{flex:none;width:20px;height:20px;color:var(--amber)}#olPrices i svg{width:100%;height:100%}#olPrices p{flex:1;min-width:0;margin:0;line-height:1.35}#olPrices b{display:block;color:var(--tx);font-size:13.5px;font-weight:var(--w-strong)}#olPrices small{color:var(--lb);font-size:12px}
#olWhen .olstale{display:block;color:var(--amber);font-family:inherit;font-size:12.5px;font-weight:var(--w-strong);margin-top:4px}
.tlmcard{margin-top:0;padding:4px 16px 14px;border-radius:12px;background:var(--panel2)}
.tlmrow{font-size:13.5px;margin:0;padding:9px 0;border-bottom:1px solid var(--line);min-height:36px;box-sizing:border-box}
.tlmrow>label,.tlmrow>.tlml{min-width:170px}
.tlmbeta{font-size:10px;font-weight:600;letter-spacing:.1em;color:var(--accent);margin-left:4px}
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
  .onlinebar{flex-direction:column;align-items:stretch}.onlinebar>div:first-child{flex:none}
  .modal{padding:22px 18px 18px}
}
/* ==== settings window: sections on the left, one on the right, always the same size ==== */
.modal.setw{display:grid;grid-template-columns:232px minmax(0,1fr);max-width:1180px;height:min(720px,calc(100vh - 48px));padding:0;text-align:left;overflow:hidden}
.set-l{display:flex;flex-direction:column;min-height:0;overflow-y:auto;padding:26px 14px 22px;border-right:1px solid var(--glass-line);
  background:linear-gradient(180deg,rgba(91,209,230,.05),transparent 55%)}
.set-l .mh{margin:0 0 18px;padding:0 12px}
.set-tabs{display:flex;flex-direction:column;gap:4px}
.set-tabs button{display:flex;align-items:center;gap:12px;height:44px;padding:0 12px;border:0;border-radius:10px;background:transparent;
  color:var(--muted);font:var(--w-strong) 14.5px var(--font-display);text-align:left;cursor:pointer;transition:.13s}
.set-tabs button:hover{background:var(--hover-tint);color:var(--txt)}
.set-tabs button[aria-selected="true"]{background:var(--tint-cyan);color:var(--cyan)}
.set-tabs .csr-ic{width:19px;height:19px;margin:0;flex:none}
.setw :is(button,input,select,a):focus-visible{outline:2px solid var(--tx);outline-offset:2px}
.setw.ptr [role="tab"]:focus-visible{outline:none}
.set-n{margin:auto 0 0;padding:16px 12px 0;font-size:12px;line-height:1.5;color:var(--muted)}
.set-r{min-height:0;overflow-y:auto;padding:26px 28px 24px}
.set-p>h3{margin:0 40px 18px 0;font-size:19px;font-weight:var(--w-strong);line-height:1.3}
.set-p .mb{margin:14px 0 0;min-height:18px}
.setw .tlmrow.tlmhint{display:block}
.tlmport>div{display:flex;gap:10px;align-items:flex-start;margin-top:6px}.tlmport code{flex:1;min-width:0;overflow-wrap:anywhere;user-select:all}
.setw .tlmrow:has(+ .tlmerr){border-bottom:0}
@media(any-pointer:fine){ .set-r{scrollbar-gutter:stable;padding-right:16px} }
@media(max-width:760px){
  #dataModal{padding:12px}
  .modal.setw{height:min(720px,calc(100vh - 24px));grid-template-columns:minmax(0,1fr);grid-template-rows:auto minmax(0,1fr)}
  .set-l{padding:16px 10px 8px;border-right:0;border-bottom:1px solid var(--glass-line)}
  .set-l .mh{margin:0 0 10px;padding:0 8px}
  .set-n{display:none}
  .set-tabs{display:grid;grid-auto-flow:column;grid-auto-columns:minmax(0,1fr);gap:2px}
  .set-tabs button{flex-direction:column;justify-content:center;gap:5px;height:54px;padding:0;font-size:11.5px;white-space:nowrap}
  .set-r{padding:16px 18px 18px}
  .set-p>h3{display:none}
  .setw .tlmrow:has(>input,>select)>label{flex:1 1 0}
  .setw .datarow{flex-direction:column}.setw .datarow.three .dcard{flex:none}
}
@media(max-width:760px) and (any-pointer:fine){ .set-r{padding-right:6px} }
/* Kestrel drawer actions */
.kacts{display:grid;grid-template-columns:1fr 1fr;gap:10px;margin-top:14px}
.kacts .kbtn{display:inline-flex;align-items:center;justify-content:center;gap:8px;min-height:40px;padding:8px 12px;
  font-size:13px;text-decoration:none;color:var(--txt);box-sizing:border-box}
.kacts .kbtn i{display:inline-grid;width:17px;height:17px;color:var(--amber)}
.kacts .kbtn i svg{width:17px;height:17px}
.kacts .kbtn:hover{border-color:rgba(244,169,42,.55)}
.kon{width:100%;min-height:42px}
/* ---- modals + limited-data banner ---- */
.modal-back{background:rgba(4,8,13,.6);backdrop-filter:blur(6px)}
:root[data-theme="light"] .modal-back{background:rgba(23,35,47,.25)}
.modal{border-radius:var(--r-lg);background:var(--menu-bg);border-color:var(--glass-line);box-shadow:var(--menu-shadow)}
/* ---- signature cards (ships + guns share .sig) ---- */
.sig{display:flex;flex-direction:column;overflow:hidden;border-radius:var(--r-lg);
  background:var(--glass);border:1px solid var(--glass-line);box-shadow:var(--glass-shadow)}   /* Constellation Mk IV Phoenix */
.profile img{border-radius:16px}
/* ==== CSR Hybrid — split bar (spec 4) — after the spec-3 block ==== */
.sb{display:flex;flex-direction:column;gap:14px}
/* type baseline: one scale, nothing under 12px, mono for numbers and labels only */
:root{--fs-xs:12px;--fs-sm:13px;--fs-md:14px}
.card h3 .u{font-family:var(--font-display);font-size:var(--fs-sm);letter-spacing:0;
  text-transform:none;color:var(--muted)}
/* small labels, chips and table cells that sat at 8.5–11.5px. Selectors match the rules
   they override, so the later one wins at the same specificity */
.row .foot-link,.card h3 .u,.amore{font-size:var(--fs-xs)}
/* heatmap and spec-sheet axis labels and tiny badges sit in cells too narrow for 12px */
.heat .hx,.beta{font-size:11px}
/* panels: bevelled top-right and bottom-left corners, a cyan top edge, a faint lit top.
   corner-shape cuts the border and background together, so nothing inside is clipped.
   Browsers without it keep the asymmetric radius. */
.card{border-radius:3px 14px 3px 14px;corner-shape:round bevel round bevel}
.card{border-top-color:color-mix(in srgb,var(--cyan) 55%,transparent);
  background-image:linear-gradient(180deg,color-mix(in srgb,var(--cyan) 6%,transparent),transparent 45%)}
/* readouts */
/* group heads: a rule with a lit cyan rail under the title */
.card h3{letter-spacing:.12em}
/* bars: a lit gradient, amber for the top entry of a list */
/* light theme: glows read as smudges on white */
/* ---- page art (layout B): a hero on the page's #1, top-3 picture tiles, row thumbnails.
   A subject with no picture keeps its slot: the list's icon on a dark panel, same size,
   so rows stay aligned and the ranking never skips anyone. */
/* ---- Blueprints collection: totals, every category in the armour-set row style, album */
[data-bpplan]{cursor:pointer}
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
.kh{font-family:var(--font-display);font-weight:var(--w-strong);font-size:17px;letter-spacing:.4px}
.khead{display:flex;gap:12px;align-items:center;margin:0 26px 14px 0}
.khead .kic{display:grid;place-items:center;width:40px;height:40px;border-radius:12px;color:var(--amber);background:rgba(244,169,42,.12);flex:none}
.khead .kic svg{width:22px;height:22px}
.ksub{font-size:13.5px;color:var(--muted);margin-top:2px}
.kerr{color:var(--red);font-size:13px;min-height:4px;margin-top:6px}
/* the top menu: a page's sections as tabs, icon, name and headline number. Sticks under
   the top bar on wide screens, scrolls sideways when it doesn't fit */
/* Stability: the live watcher as one line on every page */
/* phones and tablets: the top bar scrolls away so the menu gets the top of the screen */
@media(max-width:760px){
  /* two rows: the page title with pins, alerts and status, then the scope picker with
     backup, refresh and theme. The handle, scope badge and patch arrows are already in
     the picker */
  #dataBtn{grid-area:data} #refreshBtn{grid-area:refresh} #themeBtn{grid-area:theme}
  /* the scope line on one line, swipe for the rest */
  /* the page banner: figures only, no notes or icons, so it fits a phone screen */
  /* headline tiles two to a row */
  .hero{grid-template-columns:repeat(2,minmax(0,1fr))!important;gap:10px}
}
/* narrow phones: the picker keeps channel and handle. The scope line under it names the patch */
.ac[data-bpplan]:hover{border-color:var(--cyan)}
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
.ac .nm{font-size:13px;font-weight:var(--w-strong);color:var(--txt);line-height:1.2;overflow-wrap:anywhere}
.ac:not(.on) .nm{color:var(--muted)}
.ac .cp{display:flex;flex-wrap:wrap;gap:4px}
.ac .cp i{font-style:normal;font-family:var(--font-mono);font-size:10.5px;padding:1px 5px;border-radius:3px;border:1px solid var(--line);color:var(--muted)}
:root[data-theme="light"] .ac .pic{background:repeating-linear-gradient(135deg,#e7edf4 0 6px,#eef3f8 6px 12px);color:rgba(14,147,168,.45)}
/*__UPDATE_CSS__*/
/*__STEEL_CSS__*/
</style>
</head>
<body>
<!--__FRAME__-->
<div class="modal-back" id="refreshModal">
  <div class="modal rfm">
    <div class="mh">Refresh Data</div>
    <div class="mb">Scan your Star Citizen logs for new sessions.</div>
    <div class="datarow">
      <div class="dcard">
        <div class="dct" data-ic="refresh">Quick Refresh</div>
        <div class="dcd">Reads new and changed logs only. Takes a few seconds.</div>
        <button class="mbtn go" id="rfGo">Quick Refresh</button>
      </div>
      <div class="dcard">
        <div class="dct" data-ic="reload">Full Re-Scan</div>
        <div class="dcd">Re-reads every log. Run it after a CSR update to apply parser fixes to older sessions.</div>
        <button class="mbtn ghost" id="rfFull">Full Re-Scan</button>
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
      <button type="button" role="tab" id="setTab-downloads" data-set="downloads" data-ic="export" aria-controls="set-downloads">Downloads</button>
      <button type="button" role="tab" id="setTab-telemetry" data-set="telemetry" data-ic="pulse" aria-controls="set-telemetry">Telemetry</button>
      <button type="button" role="tab" id="setTab-kestrel" data-set="kestrel" data-ic="tablet" aria-controls="set-kestrel">Kestrel</button>
      <button type="button" role="tab" id="setTab-sounds" data-set="sounds" data-ic="speaker" aria-controls="set-sounds">Sounds</button>
      <button type="button" role="tab" id="setTab-about" data-set="about" data-ic="info" aria-controls="set-about">About</button>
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
        <div class="dct" data-ic="export">Export Backup</div>
        <div class="dcd">Your full career in one file. Use it as a backup or to move CSR to another PC.</div>
        <button class="mbtn go" id="dmExport">Download Archive</button>
        <label class="dfoot tlmchk"><input type="checkbox" id="dmExportTlm"> <span id="dmExportTlmLbl">Include telemetry</span></label>
      </div>
      <div class="dcard">
        <div class="dct" data-ic="transfer">Import Logs</div>
        <div class="dcd">Load a <b>Game.log</b> folder copied from another PC. CSR does not need to be installed there.</div>
        <button class="mbtn go" id="dmLogsBtn">Choose Log Folder</button>
        <div class="dfoot pastefall">
          <div class="pastehint" id="dmHint">The folder picker can open behind this window. Check the taskbar, or paste the path below.</div>
          <button class="linky" id="dmPasteToggle">Paste a Folder Path</button>
          <div class="pasterow" id="dmPasteRow">
            <input type="text" id="dmPastePath" spellcheck="false"
                   placeholder="D:\path\to\logbackups">
            <button class="mbtn go" id="dmPasteGo">Use This Folder</button>
          </div>
        </div>
      </div>
      <div class="dcard">
        <div class="dct" data-ic="import">Import Backup</div>
        <div class="dcd">Load one or more <b>.json</b> or <b>.zip</b> backups exported from CSR.</div>
        <button class="mbtn ghost" id="dmImportBtn">Choose Backup Files</button>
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
        <div class="ol-s">Your RSI profile and orgs, plus the ship,
          item, mission and blueprint catalogs. Update after a patch or when art is missing.
          Takes about 2 minutes.</div>
        <div id="olWhen"></div>
      </div>
      <button class="mbtn ghost" id="olBtn">Update Now</button>
      <div id="olPrices" hidden><i></i><p role="alert"><b></b><small></small></p><button class="mbtn ghost" id="olAgain" type="button">Try Again</button></div>
    </div>
  </section>
  <section class="set-p" id="set-downloads" role="tabpanel" aria-labelledby="setTab-downloads" hidden>
    <h3>Downloads</h3>
    <div class="dl">
      <div class="bx"><div class="dl-top"><span><b id="dlUsed">—</b> <span class="m" id="dlOf"></span></span><span class="m" id="dlFree"></span></div>
        <div class="dl-bar" id="dlBar" aria-hidden="true"></div><div class="dl-lg" id="dlLegend"></div></div>
      <div class="bx dl-run" id="dlRun" hidden><div class="dl-top"><b></b><span class="m"></span><button type="button" class="dl-x" aria-label="Close" title="Close" hidden>×</button></div><div class="dl-pb" role="progressbar" aria-valuemin="0" aria-valuemax="100" aria-label="All Downloads"><i></i></div><div class="dl-nf"><span></span><span></span></div><button type="button" class="s-btn s dl-go" hidden>Try Again</button></div>
      <div class="bx"><table><tbody id="dlRows"><tr><th scope="col">Models and Pictures</th><th scope="col" class="r">On This PC</th><th scope="col" class="r">All</th><th class="b"></th><th class="b"></th></tr></tbody></table>
        <div class="dl-msg" id="dlMsg" role="status"></div></div>
      <div class="bx dl-set">
        <label for="mdlOn">Download When Needed</label><input type="checkbox" class="sw" id="mdlOn">
        <label for="mdl3d">3D Models</label><input type="checkbox" class="sw" id="mdl3d">
        <label for="dlLimit">Size Limit</label><span class="selwrap"><select id="dlLimit"><option value="">No Limit</option><option value="500">500 MB</option><option value="1000">1 GB</option><option value="2000">2 GB</option><option value="3000">3 GB</option></select></span>
        <label for="dlDays">Remove If Unused For</label><span class="selwrap"><select id="dlDays"><option value="">Never</option><option value="30">30 Days</option><option value="90">90 Days</option><option value="180">180 Days</option></select></span>
        <label for="dlPause">Pause While the Game Runs</label><input type="checkbox" class="sw" id="dlPause">
      </div>
      <div class="dl-ft" id="dlAll"><button type="button" class="s-btn s">Remove All</button><button type="button" class="s-btn s">Download All</button></div>
    </div>
  </section>
  <section class="set-p" id="set-telemetry" role="tabpanel" aria-labelledby="setTab-telemetry" hidden>
    <h3>Telemetry</h3>
    <div class="tlmcard" id="tlmCard">
      <div id="tlmChannels"></div>
      <div class="tlmrow"><span class="tlml">Recorder</span><span id="tlmRec">—</span></div>
      <div class="tlmrow tlmhint tlmport" id="tlmPort" style="display:none">Run this in PowerShell as administrator, then restart the game.<div><code id="tlmPortCmd">__PORT_CMD__</code><button class="mbtn ghost tlmbtn" id="tlmPortCopy" type="button">Copy</button></div></div>
      <div class="tlmrow"><label for="tlmRecord">Record Telemetry</label>
        <input type="checkbox" id="tlmRecord"></div>
      <div class="tlmrow"><label for="tlmDetail">Detail</label>
        <select id="tlmDetail">
          <option value="full">Full · 1.7 MB per hour</option>
          <option value="normal">Normal · 0.4 MB per hour</option>
          <option value="light">Light · 0.1 MB per hour</option>
        </select></div>
      <div class="tlmrow"><label for="tlmKeep">Keep Recordings</label>
        <select id="tlmKeep">
          <option value="">Forever</option>
          <option value="365">1 year</option>
          <option value="90">3 months</option>
          <option value="30">1 month</option>
        </select></div>
      <div class="tlmrow"><label for="tlmMax">Space Limit</label>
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
        <button class="mbtn ghost tlmbtn danger" id="tlmDeleteAll">Delete All Recordings</button></div>
      <div class="tlmrow" id="tlmUnmatched" style="display:none"></div>
      <div class="tlmerr" id="tlmErr"></div>
      <div class="dmnote">Detail and group changes apply to the next recording.</div>
    </div>
  </section>
  <section class="set-p" id="set-kestrel" role="tabpanel" aria-labelledby="setTab-kestrel" hidden>
    <h3>Kestrel</h3>
    <div class="tlmcard" id="kesCard">
      <div class="tlmrow"><label for="tlmPhone">Tablet &amp; Phone Access</label>
        <input type="checkbox" id="tlmPhone"></div>
      <div class="tlmrow" id="tlmPhoneBox" style="display:none">
        <div class="tlmqr"><div id="tlmQr"></div>
          <div><div class="tlmurl" id="tlmUrl"></div>
            <button class="mbtn ghost tlmbtn" id="tlmNewLink" style="margin-top:8px">New Link</button>
            <div class="dmnote">Windows asks to allow CSR on the network once. Allow private networks.</div></div></div>
      </div>
      <div class="tlmrow"><label for="tlmReadName">Read server name, player count, position and video memory off the screen <b class="tlmbeta">BETA</b></label>
        <input type="checkbox" id="tlmReadName"></div>
      <div class="tlmrow tlmhint">The name comes from the join popup. For the player count and your position, type <code>r_displayinfo 1</code> in the game's console. Keep it on for a live position on Kestrel's maps. <code>r_displayinfo 4</code> adds the video memory. <code>r_displayinfo 0</code> turns it off. Pictures are never saved or sent.</div>
      <div class="tlmrow"><label for="tlmReadClip">Position From /showlocation</label>
        <input type="checkbox" id="tlmReadClip"></div>
      <div class="tlmrow tlmhint">Type <code>/showlocation</code> in the game's chat. The game copies your position, CSR picks it up from the clipboard. One position each time, without text on the screen. Other text is ignored.</div>
      <div class="tlmrow"><label for="tlmPowerKeys">Power, Decoys and Display Info From Kestrel <b class="tlmbeta">BETA</b></label>
        <input type="checkbox" id="tlmPowerKeys"></div>
      <div class="tlmrow tlmhint">Kestrel's pip keys press your own power keys on this PC, F5 to F8 unless you changed them. Only while the game is in front.</div>
      <div class="tlmrow"><label for="tlmRelay">Squad Uplink <b class="tlmbeta">BETA</b></label>
        <span id="tlmRelayOn" style="display:none"><b id="tlmRelayHost"></b> <button class="mbtn ghost tlmbtn" id="tlmRelayOff" type="button">Remove</button></span>
        <span id="tlmRelayIn"><input type="password" id="tlmRelay" placeholder="https://host#key" autocomplete="off" spellcheck="false"> <button class="mbtn ghost tlmbtn" id="tlmRelaySave" type="button">Save</button></span></div>
      <div class="tlmrow tlmhint" id="tlmRelayHint">Only for the owner of a group's server. Everyone else pastes an invite on Kestrel's SQUAD tab. Nothing is sent before you create or join a squad.</div>
      <div class="tlmerr" id="kesErr"></div>
    </div>
  </section>
  <!--__SOUNDS__-->
  <!--__ABOUT__-->
  </div>
  <button class="mx" id="dmX" type="button" title="Close" aria-label="Close">×</button>
  </div>
</div>

<div class="kpop" id="kModal" role="dialog" aria-labelledby="kTitle">
  <button class="kx" id="kClose" title="Close" aria-label="Close">×</button>
  <div class="khead"><span class="kic" id="kIc"></span>
    <div><div class="kh" id="kTitle">Kestrel K-7</div>
      <div class="ksub">Your ship on a tablet or phone</div></div></div>
  <div id="kBody"><div class="dmnote">Loading…</div></div>
  <div class="kerr" id="kErr"></div>
  <div class="kacts">
    <button class="mbtn ghost kbtn" id="kSettings" type="button"><i data-ic="tools"></i>Kestrel Settings</button>
    <a class="mbtn ghost kbtn" id="kPc" href="/live" target="_blank" rel="noopener"><i data-ic="display"></i>Open on this PC</a></div>
</div>

<script>
const DATA = /*__DATA__*/;
// Pins and your main account, saved in CSR's data folder by the app. They survive a new
// browser, a port change and a restored backup. The standalone file has no app to save
// through and keeps them in this browser.
const PREFS = null/*__PREFS__*/;
// rep you entered after the page was built
Object.entries(null/*__PLAN_NOW__*/||{}).forEach(([k,plan])=>{ const i=k.indexOf('|'), a=((DATA.ch[k.slice(0,i)]||{}).acct||{})[k.slice(i+1)]; if(a&&a.csr) a.csr.plan=plan; });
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
const $ = s => document.querySelector(s);
const fmt = n => n.toLocaleString();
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
const A = () => C().acct[currentAccount] || {career:{},patches:{},order:[],patch_playtime:[]};
current = defaultScope();

function esc(s){return (s||'').replace(/[&<>]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;'}[c]));}

// ---- original SC-styled HUD icon set (inline SVG, inherits currentColor) ----
const _SVG = inner => '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" '+
  'stroke-linecap="round" stroke-linejoin="round" class="csr-ic" aria-hidden="true">'+inner+'</svg>';
const ICON = {
  restart:_SVG('<path d="M19.5 12a7.5 7.5 0 1 1-2.2-5.3"/><path d="M19.5 3.5v4h-4"/>'),
  info:_SVG('<circle cx="12" cy="12" r="8.5"/><path d="M12 11v5.5M12 7.6v.2"/>'),
  overview:_SVG('<rect x="3.5" y="3.5" width="7" height="7" rx="1.3"/><rect x="13.5" y="3.5" width="7" height="7" rx="1.3"/><rect x="3.5" y="13.5" width="7" height="7" rx="1.3"/><rect x="13.5" y="13.5" width="7" height="7" rx="1.3"/>'),
  flight:_SVG('<path d="M4 14.5l8-7.5 8 7.5"/><path d="M7 20l5-4.5 5 4.5"/>'),
  combat:_SVG('<circle cx="12" cy="12" r="7.5"/><path d="M12 1.8v3.4M12 18.8v3.4M1.8 12h3.4M18.8 12h3.4"/><circle cx="12" cy="12" r="1.7" fill="currentColor" stroke="none"/>'),
  legacy:_SVG('<path d="M6 6l12 12M18 6L6 18"/><path d="M5 9.2l3-3M19 9.2l-3-3"/>'),
  missions:_SVG('<rect x="5" y="4" width="14" height="17" rx="2"/><path d="M9 4V3a1 1 0 011-1h4a1 1 0 011 1v1"/><path d="M8.6 12.4l2.4 2.4 4.4-5.2"/>'),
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
  compass:_SVG('<circle cx="12" cy="12" r="8.6"/><path d="M15.4 8.6l-2 4.8-4.8 2 2-4.8z"/>'),
  warning:_SVG('<path d="M12 4l8.5 15.2H3.5z"/><path d="M12 9.8v4.2"/><circle cx="12" cy="16.7" r="1" fill="currentColor" stroke="none"/>'),
  undo:_SVG('<path d="M8.5 5L4.5 9l4 4"/><path d="M4.5 9h9.2a5.3 5.3 0 010 10.600H9"/>'),
  copy:_SVG('<rect x="8.500" y="8.500" width="11.500" height="11.500" rx="1.800"/><path d="M15.500 8.500V5.800A1.800 1.800 0 0013.700 4H5.800A1.800 1.800 0 004 5.800v7.900a1.800 1.800 0 001.800 1.800h2.700"/>'),
  trash:_SVG('<path d="M4.500 6.800h15M9.500 6.800V4.600a1 1 0 011-1h3a1 1 0 011 1v2.200"/><path d="M6.500 6.800l.8 12.200a1.400 1.400 0 001.400 1.300h6.600a1.400 1.400 0 001.400-1.300l.8-12.200"/><path d="M10.200 10.800v5.600M13.800 10.800v5.600"/>'),
  share:_SVG('<circle cx="17.500" cy="5.800" r="2.300"/><circle cx="6.500" cy="12" r="2.300"/><circle cx="17.500" cy="18.200" r="2.300"/><path d="M8.600 10.900l6.800-3.900M8.600 13.100l6.800 3.900"/>'),
  close:_SVG('<path d="M6.5 6.5l11 11M17.5 6.5l-11 11"/>'),
  dice:_SVG('<rect x="4" y="4" width="16" height="16" rx="3"/><path d="M8.500 8.500h.01M15.500 8.500h.01M12 12h.01M8.500 15.500h.01M15.500 15.500h.01" stroke-width="2.600"/>'),
  lock:_SVG('<rect x="5.500" y="10.500" width="13" height="9.500" rx="1.800"/><path d="M8.500 10.500V8a3.500 3.500 0 017 0v2.500"/>'),
  yes:_SVG('<circle cx="12" cy="12" r="8.4"/><path d="M8.3 12.2l2.6 2.6 4.8-5.6"/>'),
  medical:_SVG('<rect x="4" y="6" width="16" height="13" rx="2"/><path d="M12 9.5v6M9 12.5h6"/><path d="M9 6V4.5h6V6"/>'),
  no:_SVG('<circle cx="12" cy="12" r="8.4"/><path d="M9 9l6 6M15 9l-6 6"/>'),
  day:_SVG('<circle cx="12" cy="12" r="3.9"/><path d="M12 2.6v2.5M12 18.9v2.5M2.6 12h2.5M18.9 12h2.5M5.1 5.1l1.8 1.8M17.1 17.1l1.8 1.8M18.9 5.1l-1.8 1.8M6.9 17.1l-1.8 1.8"/>'),
  night:_SVG('<path d="M20 14.4A8 8 0 019.6 4 8 8 0 1020 14.4z"/>'),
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
  speaker:_SVG('<path d="M4.500 9.500v5h3.300l4.200 3.400V6.100L7.800 9.500z"/><path d="M15.200 9.300a3.800 3.800 0 010 5.400"/><path d="M17.600 6.900a7.200 7.200 0 010 10.200"/>'),
  bell:_SVG('<path d="M18 16.4H6l1.5-2.3V10a4.5 4.5 0 019 0v4.1z"/><path d="M10.2 19a1.9 1.9 0 003.6 0"/><path d="M12 5.5V3.6"/>'),
  star:_SVG('<path d="M12 3.4l2.6 5.7 6.2.7-4.6 4.2 1.3 6.1L12 17l-5.5 3.1 1.3-6.1L3.2 9.8l6.2-.7z"/>'),
  starOn:_SVG('<path d="M12 3.4l2.6 5.7 6.2.7-4.6 4.2 1.3 6.1L12 17l-5.5 3.1 1.3-6.1L3.2 9.8l6.2-.7z" fill="currentColor"/>'),
  blueprints:_SVG('<rect x="3.5" y="3.5" width="17" height="17" rx="1.8"/><path d="M3.5 9h17"/><path d="M9 9v11.5"/><path d="M12.5 13h5M12.5 16.5h3.5"/>'),
  tablet:_SVG('<rect x="2.8" y="5" width="18.4" height="14" rx="2.2"/><path d="M6 8.5h9M6 11.5h12M6 14.5h7"/><circle cx="18.6" cy="15.6" r=".9" fill="currentColor" stroke="none"/>'),
  edit:_SVG('<path d="M4.5 19.5l1-4.2L16 4.800a1.500 1.500 0 012.100 0l1.100 1.100a1.500 1.500 0 010 2.100L8.700 18.500z"/><path d="M14 6.800l3.200 3.200"/>'),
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

// A titled group of cards. Used where one tab holds several distinct subjects (the
// Combat tab covers ship combat, on-foot combat and looting) — the numbered badge and
// full-width rule make the boundaries obvious instead of relying on a small caption.
// ---- the top menu: one tab per section of a page, with its icon, its name and its headline
// number. Only the open tab shows. Pages built from group() get it on their own; Blueprints
// and Stability build theirs from their own pages. The open tab is kept per page.
// ISO YYYY-MM-DD -> DD-Mon-YYYY (e.g. 2025-07-27 -> 27-Jul-2025)
const ddmm = s => { const p=(s||'').split('-'); return p.length===3 ? `${String(p[2]).padStart(2,'0')}-${MON[+p[1]-1]||p[1]}-${p[0]}` : (s||''); };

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
const scopeLabel = () => current==='all' ? 'entire career' : pLabel(current).toLowerCase();

// ==== SECTION RENDERERS ====
const SECTIONS = {
  overview:{title:'Overview', fn:secOverview},
  next:{title:'What\u2019s Next', fn:secNext},
  mine:{title:'Where to Mine', fn:secMine},
  blueprints:{title:'Blueprints', fn:secBlueprints},
  reputation:{title:'Reputation', fn:secReputation},
  // a saved copy of the page has no CSR behind it to ask for the places
  ...(location.protocol==='file:'?{}:{plan:{title:'Mission Plan', fn:secPlan}, places:{title:'Places', fn:secPlaces}, items:{title:'Catalog', fn:secItems}, loadouts:{title:'Loadouts', fn:secLoadouts}}),
  ships:{title:'Your Ships', fn:secShips},
  ship:{title:'Ship', fn:secShip},
  flight:{title:'Flight & Travel', fn:secFlight},
  combat:{title:'Combat', fn:secCombat},
  legacy:{title:'Legacy Combat', fn:secCombat, alias:'combat'},      // a tab of Combat, see gotoSec
  missions:{title:'Missions', fn:secMissions},
  // Travel merged into Flight (it only had 2 stats; fuel/distance/POI aren't logged).
  // Kept as an alias so an existing bookmark or in-page link still resolves.
  travel:{title:'Flight & Travel', fn:secFlight, alias:'flight'},
  economy:{title:'Economy', fn:secEconomy},
  activity:{title:'Activity', fn:secActivity},
  system:{title:'Your Machine', fn:secSystem},
  stability:{title:'Stability', fn:secStability},
  orgs:{title:'Orgs & Profile', fn:secOrgs},
};

// ==== telemetry ====
// From recordings matched to sessions (v.tlm). A stat a recording didn't have is absent.
const tlmStats = v => (v.tlm && v.tlm.stats) || {};
const tlmOn = v => !!(v.tlm && v.tlm.n_tlm);
// whole tanks without ".0", two decimals below 1
const tlmTanks = x => {
  if(!x) return '0 tanks';
  if(x<0.01) return '<0.01 tanks';
  const s = x>=1 ? (Number.isInteger(+x.toFixed(1)) ? fmt(Math.round(x)) : x.toFixed(1)) : x.toFixed(2);
  return s+(s==='1'?' tank':' tanks');
};
const tlmNum = x => fmt(+x.toFixed(2));
// the settings a player toggles, in card order. The rest stay recorded, not shown.
const IFCS_SHOWN=[['ifcs_coupled','Coupled'], ['ifcs_esp','ESP'], ['ifcs_g_safe','G-safe'],
  ['ifcs_cruise_mode','Cruise'], ['ifcs_speed_limiter','Speed limiter'], ['ifcs_proximity_assist','Proximity assist'],
  ['ifcs_gravity_compensation','Gravity compensation'], ['flight_light_amplification','Light amplification']];
const LIGHT_NAMES={misl:'Missile', hit:'Hit', prox:'Proximity', shld:'Shields', pwr:'Power', wpn:'Weapons',
  thr:'Thrusters', cool:'Cooling', qdrv:'Quantum drive', radr:'Radar'};
const LIGHT_FIRST=['misl','hit','prox'];
// time on a server next to playtime. Sessions read before this figure existed (logs since
// deleted) aren't in it: the line says what share of playtime it covers.
function srvPct(v){ return v.srv_of_hours>0 ? Math.round(100*v.srv_hours/v.srv_of_hours) : null; }
function srvCover(v){ return v.hours>0 ? v.srv_of_hours/v.hours : 0; }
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
// Per-patch series for a metric, in the account's own patch order. Used for both the
// stability and benchmark trends so they line up with the Overview playtime chart.
function patchSeries(pick){
  const P=A().patches||{};
  return (A().order||[]).map(k=>({k, p:P[k]})).filter(x=>x.p).map(x=>{
    const val=pick(x.p);
    return val===null||val===undefined ? null : {key:x.k, label:pShort(x.k), full:pLabel(x.k), ...val};
  }).filter(Boolean);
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
// ---- crash analysis ----
// Mirrors CRASH_KIND on the Python side: the game's own exception names, translated,
// with a flag for whether the player can act on it.
const CRASH_KIND={
  STATUS_CRYENGINE_GPU_CRASH:['Graphics Driver Crash',true],
  STATUS_CRYENGINE_OUT_OF_SYSMEM:['Out of Memory',true],
  STATUS_CRYENGINE_WATCH_DOG:['Game Froze',true],
  EXCEPTION_ACCESS_VIOLATION:['Memory Error',false],
  EXCEPTION_BREAKPOINT:['Game Stopped Itself',false],
  STATUS_CRYENGINE_FATAL_ERROR:['Engine Error',false],
};
// a report the table doesn't know is an unknown crash. The raw name stays in the copied report
const crashKind=e=>CRASH_KIND[e]||['Unknown Crash', false];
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
const PHASE_WORD={loading:'Loading',menu:'Main Menu',game:'In Game',leaving:'Leaving to Menu',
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
// Failed-attachment lines say a ship's parts were being spawned. Only name the ship when
// the index resolved one (err.ship); a Vehicle_* class alone only says it was a vehicle part.
const VEHICLE_PART_RE=/^Vehicle_/;
// The game's message, unless it is only the "GPU CRASH (async):" header with nothing after it.
const gpuMsgOf=c=>{ const m=(c.gpu_msg||'').trim(); return m && !/:$/.test(m) ? m : null; };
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
  STATUS_CRYENGINE_GPU_CRASH:'Update the graphics driver. Turn off overlays and recorders like Discord, OBS and RTSS.',
  STATUS_CRYENGINE_OUT_OF_SYSMEM:'Close other programs. More memory is the real fix.',
  STATUS_CRYENGINE_WATCH_DOG:'Often a slow drive or a stalled server. Keep the game on an SSD.',
};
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
    :t.reason==='pass'?'game refused the connection':t.why==='reserved'?'port 2942 reserved by Windows':t.why==='used'?'port 2942 in use':'off in the game');
  return '';
}
var LAST_WATCH=null;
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
  L.push('CSR Setup');
  if(r.cpu) L.push(`CPU      ${r.cpu}${r.cores?` (${r.cores} threads)`:''}`);
  if(r.gpu) L.push(`GPU      ${r.gpu}${r.vram_mb?` · ${Math.round(r.vram_mb/1024)} GB`:''}`);
  if(r.ram_mb) L.push(`RAM      ${Math.ceil(r.ram_mb/1024/4)*4} GB`);
  if(r.res) L.push(`Display  ${r.res}${r.api?` · ${r.api}`:''}`);
  if(r.driver) L.push(`Driver   ${r.driver}`);
  if(pi) L.push(`Score    CPU ${pi.cpu}, GPU ${pi.gpu} (launch benchmark, ${fmt(pi.n)} launches)`);
  if(rated>=10) L.push(`Sessions ${fmt(rated)} rated · ${(100-v.rough_pct).toFixed(1)}% ended normally `+
    `(${fmt(oc.crash||0)} crashes, ${fmt(oc.backend||0)} server failures)`);
  else if(rated) L.push(`Sessions ${fmt(rated)} rated, too few for a rate`);
  L.push(`Scope    ${scopeLabel()}${v.first?` · ${ddmm(v.first)} → ${ddmm(v.last)}`:''}`);
  if(v.fps) L.push(`FPS      ${v.fps.avg} avg · ${v.fps.ms} ms · ${v.fps.hitch}% frames over 50ms (${fmt(v.fps.n)} sessions)`);
  if(v.last_crash) L.push(`Crashes  ${(v.crash_causes||[]).map(([e,n])=>n+'× '+crashLabel(e)).join(', ')}`);
  return L.join('\n');
}
// Loading screens: the game logs how long each one stayed up. PU = Stanton, Pyro, Nyx.
const loadSecs=x=>x===null||x===undefined ? '—'
  : x>=3600 ? Math.floor(x/3600)+'h '+String(Math.floor(x%3600/60)).padStart(2,'0')+'m'
  : (x>=60 ? Math.floor(x/60)+'m '+String(Math.round(x%60)).padStart(2,'0')+'s' : Math.round(x)+'s');
/*__STEEL_JS__*/
// ==== NAV + PATCH ORCHESTRATION ====
let section='overview';
function view(){ return current==='all' ? A().career : ((A().eras||{})[current] || A().patches[current] || A().career); }
function render(){
  const S=SECTIONS[section];
  updateScopePill(); renderNav();
  document.title=(window.CSR_TEST?'TEST \u00b7 ':'')+S.title+' \u00b7 CSR';
  S.fn(view());
}
function stepPatch(d){
  const L=scopeList(), i=L.indexOf(current);
  if(i<0) return;
  const j=i+d; if(j<0||j>=L.length) return;
  current=L[j]; render();
}
// keyboard: ← / → step patches (ignored while typing in a field)
document.addEventListener('keydown',e=>{
  if(e.target.matches('input,select,textarea')||e.metaKey||e.ctrlKey||e.altKey) return;
  if(e.key==='ArrowLeft') stepPatch(-1);
  else if(e.key==='ArrowRight') stepPatch(1);
});

// swap emoji → HUD glyph on the top-bar chrome buttons & modal headings
(function(){
  const set=(sel,name,after)=>{const el=document.querySelector(sel);
    if(el) el.innerHTML=icon(name)+(after||'');};
  document.querySelectorAll('.s-foot i[data-ic]').forEach(i=>{ i.innerHTML=icon(i.dataset.ic); });
  set('#bugBtn','bug',' Report a Bug');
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
let scopeBack=null;
// the old kills are all from before 4.4: that tab opens on All Time when the scope has none, and gives the scope back on the way out
function oldScope(on){
  if(!on){ if(scopeBack&&current==='all') current=scopeBack; scopeBack=null; return; }
  const L=(((A().eras||{})[current]||(A().patches||{})[current]||A().career||{}).legacy)||{};
  if(current!=='all'&&![L.pu,L.ac].some(x=>x&&x.has_data)){ scopeBack=current; current='all'; }
}
function gotoSec(sec){
  if(sec==='legacy'&&typeof p2SetTab==='function') p2SetTab('combat','legacy');
  oldScope(sec==='legacy'||sec==='combat'&&typeof p2TabOf!=='undefined'&&p2TabOf.combat==='legacy');
  const s=SECTIONS[sec]; if(!s) return;
  if(sec!=='loadouts'&&typeof loHold==='function'&&!LO.pass&&loHold(()=>gotoSec(sec))) return;      // a loadout with changes asks first
  section=s.alias||sec; render(); scrollToY(0);      // a page starts at its top
}

// channel selector (LIVE / PTU / TP — hidden when only one channel was found)
const CHAN_LABEL={LIVE:'LIVE',PTU:'PTU',EPTU:'EPTU',TP:'Tech Preview',HOTFIX:'Hotfix'};
function renderChannels(){}      // channels and accounts are one list, see renderAccts

// CSR logo = home: back to Overview with channel, account and patch reset to defaults
// (the pinned main account counts as the default, not the most-played guess).
$('#homeBtn').onclick=()=>{
  currentChannel=DATA.default_channel;
  currentAccount=defaultAccount();
  current=defaultScope();
  section='overview';
  renderChannels(); renderAccts(); render(); updateGen();
  scrollToY(0);
};

// the account in the menu behind the name: the current one, folded. Opened: the channels as tabs, and the accounts of the one picked
let acctOpen=false, acctChan='';
function acctRows(ch){ const A=((DATA.ch||{})[ch]||{}).accounts||[]; return A.length?A:ch===currentChannel?[{handle:currentAccount||'Citizen',sessions:0}]:[]; }
function acctFold(on){ acctOpen=on; acctChan=currentChannel; renderAccts(); }
function renderAccts(){
  const el=$('#acctList'); if(!el) return;
  const chans=((DATA.channels||[]).length?DATA.channels:[currentChannel]).filter(c=>acctRows(c).length), all=chans.reduce((n,c)=>n+acctRows(c).length,0), many=all>1, me=currentAccount||'Citizen', nm=c=>esc(CHAN_LABEL[c]||c);
  if(!many) acctOpen=false; if(!chans.includes(acctChan)) acctChan=currentChannel;
  const A=acctRows(acctChan), star=(h)=>{ const main=savedMain(acctChan)===h; return A.length>1?`<button class="am-star ${main?'on':''}" type="button" data-am="${esc(h)}" aria-pressed="${main}" title="Main Account" aria-label="Main Account">${icon(main?'starOn':'star')}</button>`:''; };
  el.innerHTML=`<button class="am on" type="button" id="acctNow" ${many?`aria-expanded="${acctOpen}"`:'disabled'}>${icon('profile')}<span>${esc(me)}</span><small>${nm(currentChannel)}${many?'<svg class="chev" viewBox="0 0 10 7" aria-hidden="true"><path d="M1 1l4 4 4-4" fill="none" stroke="currentColor" stroke-width="1.4"/></svg>':''}</small></button>`+(acctOpen?`<div class="am-x">${chans.length>1?`<div class="s-seg s" role="group" aria-label="Channel">${chans.map(c=>`<button type="button" data-ach="${esc(c)}" class="${c===acctChan?'on':''}" aria-pressed="${c===acctChan}">${nm(c)}</button>`).join('')}</div>`:''}<div class="am-l">${A.map(a=>{ const on=acctChan===currentChannel&&a.handle===me; return `<div class="am-r"><button class="am" type="button" data-ac="${esc(a.handle)}" aria-pressed="${on}"><i>${on?icon('yes'):''}</i><span>${esc(a.handle)}</span><small title="Sessions">${fmt(a.sessions)}</small></button>${star(a.handle)}</div>`; }).join('')}</div></div>`:'');
  el.onclick=e=>{ const t=k=>e.target.closest(`[data-${k}]`); let b; e.stopPropagation();
    if(e.target.closest('#acctNow')){ acctFold(!acctOpen); $('#acctNow').focus(); }
    else if(b=t('ach')){ acctChan=b.dataset.ach; renderAccts(); $('#acctList [data-ach].on').focus(); }
    else if(b=t('am')){ const h=b.dataset.am; setMain(acctChan, savedMain(acctChan)===h?null:h); answerHint(); renderAccts(); }          // pressing the star IS an answer
    else if(b=t('ac')){ const h=b.dataset.ac, ch=acctChan; acctOpen=false; if(ch!==currentChannel||h!==currentAccount){ ownFlush(); currentChannel=ch; currentAccount=h; current=defaultScope(); renderAccts(); render(); updateGen(); }else renderAccts(); } };
  updateScopePill();
}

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
  // the first page has asked already
  if(!many || savedMain(currentChannel) || hintSeen() || (FIRST_RUN&&FIRST_RUN.first)){ hideHint(); return; }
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
  openScope(true); acctFold(true);
}
$('#hintSet').onclick=()=>{ setMain(currentChannel,currentAccount); answerHint(); renderAccts(); };
$('#hintNo').onclick=answerHint;

// ---- channel and account, in a window beside the menu
function updateScopePill(){
  const ac=$('#spAcct'); if(!ac) return;
  const many=(C().accounts||[]).length>1;
  $('#spChan').textContent = (DATA.channels||[]).length>1||currentChannel!=='LIVE' ? CHAN_LABEL[currentChannel]||currentChannel : '';     // one channel: the name gets the room
  ac.textContent = currentAccount||'Citizen';
  // the first-run question about the main account is still open
  $('#spAtt').classList.toggle('on', many && !savedMain(currentChannel) && !hintSeen() && !(FIRST_RUN&&FIRST_RUN.first));
}
// scope popover. While the coach mark is up it is the question being asked, so a
// stray outside click doesn't close it (same rule as before: only an answer is final).
function openScope(on){
  const m=$('#scopeMenu'), b=$('#scopeBtn'); if(!m||!b) return;
  m.classList.toggle('on', !!on); b.setAttribute('aria-expanded', on?'true':'false'); if(!on&&acctOpen) acctFold(false);
  if(on){ menuMoved(false); if(typeof bellMenu==='function') bellMenu(false); }
}
$('#scopeBtn').onclick=e=>{ e.stopPropagation(); openScope(!$('#scopeMenu').classList.contains('on')); };
document.addEventListener('click',e=>{
  if(e.target.closest('#scopeWrap')) return;
  const hint=$('#mainHint'); if(hint && hint.classList.contains('on')) return;
  openScope(false);
});
// the bell stops propagation, so the document listener above never
// sees those clicks — close the scope menu from their capture phase instead
['#bellBtn'].forEach(s=>{ const b=$(s); if(b) b.addEventListener('click',()=>{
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
  const b=$('#themeIc'); if(b){ b.innerHTML = icon(t==='light'?'day':'night'); $('#themeTx').textContent = t==='light'?'Light':'Dark'; }
  try{ localStorage.setItem('sc_theme', t); }catch(e){}
}
let theme='dark';
let USED_BEFORE=false;            // this browser has shown CSR before
try{ USED_BEFORE = localStorage.getItem('sc_theme')!==null; theme = localStorage.getItem('sc_theme') || 'dark'; }catch(e){}
applyTheme(theme);
$('#themeBtn').onclick=()=>{
  applyTheme(document.documentElement.getAttribute('data-theme')==='light' ? 'dark' : 'light');
};

// ---- local-app mode: in-page Refresh (only when served by the CSR app) ----
function modal(id,on){ const m=$('#'+id); if(!m) return; const was=m.classList.contains('on'); m.classList.toggle('on', on); if(POPS[id]&&was!==!!on) popFocus(id,on); }
// The import list, Read Ranks, the update window and the boxes of Loadouts: Tab stays inside, Escape closes from anywhere,
// the focus goes back to the button that opened it.
const POPS={sup:()=>$('#supC').click(), refreshModal:()=>modal('refreshModal',false), offlineModal:()=>modal('offlineModal',false), ownModal:()=>modal('ownModal',false), rkModal:()=>rkCancel()}, popFrom={};
function popFocus(id,on){
  if(on){ popFrom[id]=document.activeElement; return; }
  const b=popFrom[id]; popFrom[id]=null; if(b&&b!==document.body&&b.isConnected&&b.getClientRects().length) b.focus({preventScroll:true}); else if(id==='refreshModal') $('#scopeBtn').focus();   // its button is in a menu that is closed by now
}
function popKey(e){
  if((e.key!=='Tab'&&e.key!=='Escape')||$('#csrTerm.on')) return;
  const m=$('#sup.on')||$('#offlineModal.on')||$('#refreshModal.on')||$('#ownModal.on')||$('#rkModal.on')||$('.hg-o'); if(!m) return;
  if(e.key==='Escape'){ const shut=m.id?POPS[m.id]:m.className==='hg-o'&&hgShut; if(shut){ e.preventDefault(); e.stopPropagation(); shut(); } return; }   // the update window has its own
  const f=[...m.querySelectorAll('button,a[href],input,select,textarea,[tabindex="0"]')].filter(x=>!x.disabled&&x.tabIndex>=0&&x.getClientRects().length&&getComputedStyle(x).visibility!=='hidden');
  if(!f.length){ e.preventDefault(); return; }
  const i=f.indexOf(document.activeElement), out=!m.contains(document.activeElement);
  if(out||(e.shiftKey?i===0:i===f.length-1)){ e.preventDefault(); f[e.shiftKey?f.length-1:0].focus(); }
}
document.addEventListener('keydown',popKey,true);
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
  kestrelWatch(); kestrelLoad();
}
/*__CONNECT_JS__*/
$('#kClose').onclick=()=>{ modal('kModal', false); if(location.hash==='#kestrel') history.replaceState(history.state,'',location.pathname+location.search); };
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
  if(s&&s.sessions!=null) $('#dmCount').textContent=fmt(s.sessions)+(s.sessions===1?' session':' sessions');
  if(s&&s.online){ ONLINE=s.online; olWhen(); }
  try{ const o=sessionStorage.getItem('csr_open'); sessionStorage.removeItem('csr_open'); if(o) setOpen(o); }catch(e){}      // back in the window Update Now was clicked in
  if(s){ CSR_CONSOLE={hidden:!!s.console_hidden,supported:!!s.console_supported,log:!!s.log_file,autostart:s.autostart}; }
  setStatus(s&&s.busy?'busy':'online');
  // the System tab hides its apply buttons until it knows CSR is app-hosted
  if(section==='system'||section==='stability') render();
}).catch(()=>setStatus('offline'));
// The polling interval is started further down, immediately after POLL_MS and
// pollStatus are declared — calling setPollRate() from here would hit the temporal
// dead zone on POLL_MS and abort the rest of this script.
$('#refreshBtn').onclick=()=>{ openScope(false); modal('refreshModal',true); $('#rfGo').focus(); };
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
      else{ CSRTerm.fail('The refresh failed. Try again.'); }
    }).catch(()=>{ CSRTerm.fail('CSR is not running. Start it again.'); });
  }).catch(()=>{ modal('offlineModal',true); $('#offClose').focus(); });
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
  const w=$('#scopeWrap');
  w.classList.remove('online','offline','busy');
  w.classList.add(st==='busy'?'busy':st==='online'?'online':'offline');
  // a bare dot says nothing on its own
  const tip={online:'CSR running',
             busy:'CSR scanning logs',
             offline:'CSR not running. Saved copy.'}[st] || 'CSR status';
  $('#scopeBtn').title=tip;
  const m={online:['CSR is running','Refresh, import and backup are available.'],
           busy:['Scanning…','Reading your logs. The page updates when done.'],
           offline:['CSR is not running','Saved copy. Start CSR to refresh or import.']}[st];
  $('#smState').textContent=m[0];
  $('#smBody').innerHTML=(note||m[1]);
  $('#smBody').parentElement.hidden = st==='online'&&!note;      // nothing to say while all is well
  const row=(id,ic,t,x='',at='')=>`<button class="am" type="button" id="${id}"${at}>${icon(ic)}<span>${t}</span>${x?`<small>${x}</small>`:''}</button>`;
  const conBtn = (CSR_CONSOLE.supported
    ? row('smConsole','display',(CSR_CONSOLE.hidden?'Show':'Hide')+' Console') : '')+
    (CSR_CONSOLE.log ? row('smLog','missions','Open Log') : '')+
    (CSR_CONSOLE.autostart!=null ? row('smAuto','system','Start With Windows',CSR_CONSOLE.autostart?'On':'Off',` aria-pressed="${!!CSR_CONSOLE.autostart}"`) : '');
  $('#smActs').innerHTML = st==='offline'
    ? `<div class="am-s">Start <b>CSR.exe</b>, then reload this page.</div>`
    : conBtn+'<hr>'+row('smRestart','restart','Restart CSR')+row('smStop','quit','Quit CSR');
  const rb=$('#smRestart'), sb=$('#smStop'), cb=$('#smConsole'), lb=$('#smLog'), ab=$('#smAuto');
  if(lb) lb.onclick=()=>{ fetch('/api/open-log',{method:'POST'}).catch(()=>{}); };
  if(ab) ab.onclick=()=>{
    fetch('/api/autostart',{method:'POST',headers:{'Content-Type':'application/json'},
      body:JSON.stringify({on:!CSR_CONSOLE.autostart})}).then(r=>r.json()).then(r=>{
        CSR_CONSOLE.autostart=r.autostart; setStatus(CSR_STATE);
      }).catch(()=>{});
  };
  if(rb) rb.onclick=csrRestart;
  if(sb) sb.onclick=quitAsk;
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
  p2CrashOf=null; p2SetTab('stability','crashes');
  if(section!=='stability') gotoSec('stability'); else render();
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
  if(b) b.textContent=notifUnread>9?'9+':notifUnread?String(notifUnread):'';
  wrap.classList.toggle('has',notifUnread>0);
  const list=$('#bellList'); if(!list) return;
  list.innerHTML = NOTIF.length ? NOTIF.map((e,i)=>
    `<div class="bm-ev ${e.severity==='bad'?'bad':''}${i<notifUnread?' new':''}">`+
    `<span class="bi">${icon(e.kind==='update'?'refresh':e.severity==='bad'?'bug':'warning')}</span>`+
    `<div style="flex:1"><div class="bt">${esc(e.title)}</div>`+
    `<div class="bd">${esc(e.detail||'')}</div>`+
    `<div class="bw">${esc(notifTime(e.ts))}${e.test?' · simulated':''}`+
    (e.kind==='crash'&&!e.test?`<a onclick="gotoCrashes()">Crash History ›</a>`:'')+(e.kind==='update'?`<a onclick="bellMenu(false);setOpen('updates')">What’s New ›</a>`:'')+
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
  if(on) menuMoved(false);
  if(on&&window.updTold) updTold();
  if(on&&notifUnread){ notifUnread=0; renderBell(); }   // opening it IS the read receipt
}
function crashExtra(e){
  const c=e.crash||{}; const bits=[];
  if(c.ws_mb) bits.push(`${(c.ws_mb/1024).toFixed(1)} GB in Use`);
  if(c.sys_mb&&c.free_mb!=null) bits.push(`${(c.free_mb/1024).toFixed(1)} GB Free of ${Math.ceil(c.sys_mb/1024/4)*4} GB`);
  return bits.join(', ');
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
      : `<div class="amore"><a class="clink" onclick="gotoCrashes()">Crash History ›</a></div>`)+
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
               if(s&&s.online) wgNews(s.online.prices);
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
  if(bb) bb.onclick=e=>{ e.stopPropagation();
    bellMenu(!$('#bellMenu').classList.contains('on')); };
  if(bc) bc.onclick=e=>{ e.stopPropagation(); if(!NOTIF.length) return;
    sureAsk({t:'Clear All Alerts?',n:plural(NOTIF.length,'Alert'),lost:1,go:'Clear All'},()=>{
      // ack every one so the server stops re-sending them to this or any other tab
      NOTIF.forEach(v=>fetch('/api/events-ack',{method:'POST',body:JSON.stringify({id:v.id})}).catch(()=>{}));
      NOTIF.length=0; notifUnread=0; renderBell(); }); };
  document.addEventListener('click',e=>{ if(!e.target.closest('.bellwrap')) bellMenu(false); });
  document.addEventListener('keydown',e=>{ if(e.key==='Escape'&&$('#bellMenu').classList.contains('on')){ bellMenu(false); bb.focus(); } });
}
renderBell();
function quitAsk(){ openScope(false); sureAsk({at:$('#scopeBtn'),t:'Quit CSR?',b:'Kestrel disconnects and alerts stop.',go:'Quit CSR'},csrShutdown); }
function csrShutdown(){
  setStatus(CSR_STATE,'Shutting down…');
  fetch('/api/shutdown',{method:'POST'}).catch(()=>{});
  // the process is going away, so the reply may never land — just watch it disappear
  setTimeout(()=>{ openScope(false); setStatus('offline'); }, 700);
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
// ---- the menu got groups in beta.50, its bottom moved in beta.42: one hint, once, for people who knew the old one
function menuMoved(on){
  const K='csr.menu.50', OLD='csr.menu.42'; let el=$('#menuMoved');
  if(!on){ if(el) el.remove(); try{ localStorage.setItem(K,'1'); localStorage.setItem(OLD,'1'); }catch(e){} return; }
  let seen=true, foot=false; try{ seen=!!localStorage.getItem(K); foot=!localStorage.getItem(OLD); }catch(e){}
  if(seen||el) return; if(!USED_BEFORE){ menuMoved(false); return; }
  el=document.createElement('div'); el.id='menuMoved'; el.className='s-moved'; el.setAttribute('role','note');
  el.innerHTML='<b>The Menu Has Changed</b><p>Your statistics are under Career. Stability and Your Machine are under Game and PC. Legacy Combat is a tab of Combat.</p>'+(foot?'<p>Refresh Data, Appearance and Quit are behind your name.</p>':'')+'<button class="mbtn go" type="button">Got It</button>';
  el.querySelector('button').onclick=()=>menuMoved(false); document.body.append(el);
  // beside the two groups
  const g=$('#nav [data-fold="career"]'), r=g&&g.getBoundingClientRect(); if(r&&r.height) Object.assign(el.style,{bottom:'auto',top:Math.round(Math.max(12,Math.min(r.top-10,innerHeight-el.offsetHeight-12)))+'px'});
}
(function wait(n){ const busy=document.querySelector('#csrTerm.on,.modal-back.on,#mainHint.on,#scopeMenu.on,.tour')||document.hidden; if(!busy&&SERVED) menuMoved(true); else if(n<900) setTimeout(()=>wait(n+1),1000); })(0);

// ---- online data: fetched once and kept, with an explicit way to update ----
let ONLINE={};
function olWhen(){
  const el=$('#olWhen'); if(!el) return;
  const ts=ONLINE.profile||ONLINE.forced, c=ONLINE.catalogues||{};
  const ago=d=>{ const n=Math.floor((Date.now()-new Date(d))/86400000); return n<1?'today':n===1?'yesterday':n+' days ago'; };
  let s = ts ? 'Updated '+ago(ts) : 'Never updated';
  const cat=['ships','items','missions','blueprints'].filter(k=>c[k]).map(k=>`${k} ${ago(c[k])}`).join(', ');
  if(cat) s += ` · Catalogs: ${cat}`;
  if(ONLINE.prices) s += ` · Prices: ${dayLong(ONLINE.prices.date)}${wgPatch(ONLINE.prices.patch)}`;
  if(c.stale) s += `<b class="olstale">A catalog is over ${c.max_days} days old. Update to get new ships, items, missions and blueprints.</b>`;
  el.innerHTML=s;
  const why=(ONLINE.prices||{}).failed, t=why?'Shop Prices Not Updated':'', b=$('#olPrices b');
  $('#olPrices').hidden=!why; if(b.textContent!==t) b.textContent=t; $('#olPrices i').innerHTML=why?icon('warning'):''; $('#olPrices small').textContent=why?why==='damaged'?'File Damaged':'No Connection':'';
}
// only the prices, the rest of Update Now went through
$('#olAgain').onclick=()=>{
  const b=$('#olAgain'); b.disabled=true; b.textContent='Checking…';
  fetch('/api/prices',{method:'POST'}).then(r=>r.json()).then(p=>{ ONLINE.prices=p; wgNews(p); }).catch(()=>{}).then(()=>{ const had=document.activeElement===b||document.activeElement===document.body; b.disabled=false; b.textContent='Try Again'; olWhen(); if(had) (b.getClientRects().length?b:$('#olBtn')).focus(); });
};
$('#olBtn').onclick=()=>{
  const b=$('#olBtn'), was=b.textContent;
  b.disabled=true; b.textContent='Updating…';
  modal('dataModal',false); CSRTerm.start();
  fetch('/api/refresh-online',{method:'POST'}).then(r=>r.json()).then(res=>{
    if(res.ok){ CSRTerm.finish(()=>{ if(res.prices==='failed') try{ sessionStorage.setItem('csr_open','online'); }catch(e){} location.reload(); }); }
    else{ b.disabled=false; b.textContent=was; CSRTerm.fail(res.error||'The update failed.'); }
  }).catch(()=>{ b.disabled=false; b.textContent=was;
    CSRTerm.fail('CSR is not running. Start it again.'); });
};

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
  $('.set-r').scrollTop=0; if(name==='downloads') dlLoad(); if(name==='sounds') snLoad(); if(name==='about') abGo(true); if(name==='updates'&&window.updShow) updShow();
}
function setOpen(name){
  if(!SERVED&&name!=='about'){ modal('offlineModal',true); $('#offClose').focus(); return; }
  setTabs.forEach(b=>{ b.style.display=SERVED||b.dataset.set==='about'?'':'none'; });      // a page opened as a file has only About
  const u=window.CSR_UPDATES||{}, waiting=u.target||(u.phase&&u.phase!=='idle');
  setFrom=document.activeElement;
  $('#dmMsg').textContent=''; olWhen(); setShow(name||(waiting?'updates':setLast));
  modal('dataModal',true); if(SERVED) tlmOpen(true); if(setLast==='about') abGo(true);
  // the browser frames the tab after a click too when a key was used before
  const w=$('.setw'), ev=window.event; w.classList.toggle('ptr',!!(ev&&ev.type==='click'&&ev.detail)); w.onkeydown=()=>w.classList.remove('ptr');
  $('#setTab-'+setLast).focus({preventScroll:true});
}
function setClose(){
  modal('dataModal',false); tlmOpen(false); if(window.updShut) updShut();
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
// Escape closes the top window only, Tab stays inside. Capture: runs before the page's own keys
document.addEventListener('keydown',e=>{
  if(!$('#dataModal').classList.contains('on')||document.querySelector('#csrTerm.on,#sup.on')) return;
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
  if(r.state==='off'&&r.reason==='port'&&r.why==='reserved') return 'Windows has reserved port 2942. The game can\'t open it.';
  if(r.state==='off'&&r.reason==='port'&&r.why==='used') return 'Port 2942 is in use, not by the game\'s telemetry.';
  if(r.state==='off'&&r.reason==='port'&&ch.service===false) return 'This game build started no telemetry service';
  if(r.state==='off') return r.reason==='schema' ? 'No telemetry schema for this game build.'
    : r.reason==='other' ? 'Recording in another CSR window.'
    : r.reason==='pass' ? 'Game refused the connection. Turn on Game Telemetry in Options > Comms, FOIP, VR & Head Tracking.'
    : r.why==='free' ? 'Telemetry is off in the game, or the game is still loading.' : 'Telemetry off in the game';
  return 'Game not running';
}
const NEW_LINK={t:'Make a New Link?',b:'Old links and devices stop working.',lost:1,go:'New Link'};
function tlmErr(t){ $('#tlmErr').textContent=$('#kesErr').textContent=t||''; }
function tlmPost(path,body){
  return fetch(path,{method:'POST',body:JSON.stringify(body||{})}).then(r=>r.json());
}
function tlmSave(change){
  tlmErr('');
  return tlmPost('/api/telemetry/settings',change).then(res=>{
    if(!res.ok){ tlmErr(res.error||'Could not save.'); }
    tlmLoad();
  }).catch(()=>{ tlmErr('CSR is not running. Start it again.'); tlmLoad(); });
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
        }).catch(()=>tlmErr('CSR is not running. Start it again.'));
      });
      row.append(b);
    }
    box.append(row);
  });
}
function tlmRender(st){
  const s=st.settings||{}; tlmHas.keep_days=s.keep_days??null; tlmHas.max_mb=s.max_mb??null;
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
  $('#tlmReadClip').checked=!!s.read_clip;
  $('#tlmPowerKeys').checked=!!s.power_keys;
  $('#tlmRelayOn').style.display=s.relay_host?'':'none'; $('#tlmRelayIn').style.display=s.relay_host?'none':'';
  $('#tlmRelayHost').textContent=s.relay_host||'';
  $('#tlmRelayHint').textContent=(s.relay_host?'':"Only for the owner of a group's server. Everyone else pastes an invite on Kestrel's SQUAD tab. ")+'Nothing is sent before you create or join a squad.';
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
const tlmHas={disk:0,keep_days:null,max_mb:null};
function tlmLive(st){
  tlmHas.disk=st.disk||0;
  $('#tlmRec').textContent=tlmRecText(st.recorder,st.channels);
  $('#tlmPort').style.display=(st.recorder||{}).state==='off'&&(st.recorder||{}).why==='reserved'?'':'none';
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
$('#tlmPortCopy').onclick=()=>copyText($('#tlmPortCmd').textContent,ok=>{ const b=$('#tlmPortCopy'); b.textContent=ok?'Copied':'Not Copied'; setTimeout(()=>{ b.textContent='Copy'; },2200); });
function tlmLoad(){
  return fetch('/api/telemetry/status',{cache:'no-store'}).then(r=>r.json()).then(st=>{
    if(st&&st.settings) tlmRender(st);
  }).catch(()=>{});
}
$('#tlmRecord').onchange=e=>tlmSave({record:e.target.checked});
$('#tlmDetail').onchange=e=>tlmSave({detail:e.target.value});
// a shorter time or a smaller limit deletes recordings right away
const tlmLess=(e,key,over)=>{ const v=e.target.value===''?null:+e.target.value, was=tlmHas[key], go=()=>tlmSave({[key]:v}), t=e.target.selectedOptions[0].textContent;
  if(v!=null&&(was==null||v<was)&&over(v)) sureAsk({at:e.target,t:'Delete Older Recordings?',n:key==='max_mb'?`Over ${t}`:`Older Than ${capWords(t)}`,b:'Career stats stay.',lost:1,go:'Delete'},go,tlmLoad); else go(); };
$('#tlmKeep').onchange=e=>tlmLess(e,'keep_days',()=>tlmHas.disk>0);
$('#tlmMax').onchange=e=>tlmLess(e,'max_mb',v=>tlmHas.disk>v*1e6);
$('#tlmPhone').onchange=e=>tlmSave({phone:e.target.checked});
$('#tlmReadName').onchange=e=>tlmSave({read_name:e.target.checked});
$('#tlmReadClip').onchange=e=>tlmSave({read_clip:e.target.checked});
$('#tlmPowerKeys').onchange=e=>tlmSave({power_keys:e.target.checked});
$('#tlmRelaySave').onclick=()=>{ const i=$('#tlmRelay'),v=i.value.trim(); if(v){ i.value=''; tlmSave({relay:v}); } };
$('#tlmRelay').onkeydown=e=>{ if(e.key==='Enter') $('#tlmRelaySave').click(); };
$('#tlmRelayOff').onclick=()=>sureAsk({t:'Remove Server?',n:$('#tlmRelayHost').textContent,lost:1,go:'Remove'},()=>tlmSave({relay:null}));
$('#tlmNewLink').onclick=()=>sureAsk(NEW_LINK,()=>{
  tlmErr('');
  tlmPost('/api/telemetry/new-link').then(res=>{ if(!res.ok) tlmErr(res.error||'Could not save.'); tlmLoad(); })
    .catch(()=>tlmErr('CSR is not running. Start it again.'));
});
$('#tlmDeleteAll').onclick=()=>sureAsk({t:'Delete All Recordings?',n:tlmMB(tlmHas.disk),b:'Career stats stay.',lost:1,go:'Delete'},()=>{
  tlmErr('');
  tlmPost('/api/telemetry/delete-all').then(res=>{ if(!res.ok) tlmErr(res.error||'Could not delete.'); tlmLoad(); })
    .catch(()=>tlmErr('CSR is not running. Start it again.'));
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
    let sessions=[], telemetry=[], spots=[], loadouts=[], bad=0, prefs=[];
    texts.forEach(t=>{ try{ const d=JSON.parse(t); if(d&&Array.isArray(d.sessions)){ sessions=sessions.concat(d.sessions); if(Array.isArray(d.telemetry)) telemetry=telemetry.concat(d.telemetry); if(d.spots) spots.push(d.spots); if(d.loadouts) loadouts.push(d.loadouts); } else bad++;
      if(d&&d.prefs) prefs.push(d.prefs); }catch(_){ bad++; } });
    if(!sessions.length&&!zips.length){ CSRTerm.fail(bad?'Those files are not CSR backups.':'Nothing to import.'); return; }
    return sendZips().then(()=>{
      if(!sessions.length){ CSRTerm.finish(()=>location.reload()); return; }
      return fetch('/api/import',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({sessions,telemetry,prefs,spots,loadouts})})
        .then(r=>r.json()).then(res=>{
          if(res.ok){ CSRTerm.finish(()=>location.reload()); }
          else{ CSRTerm.fail('Not imported. '+(res.error||'The file is damaged.')); }
        });
    });
  }).catch(e=>{ CSRTerm.fail(e&&e.message?'Not imported. '+e.message:'CSR is not running. Start it again.'); });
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
      else{ CSRTerm.fail(r2.error||'Could not read that folder.'); }
    })
    .catch(()=>CSRTerm.fail('CSR is not running. Start it again.'));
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
    CSRTerm.fail('CSR is not running. Start it again.');
  });
};

// about / legal modal
const CSR_VER='__CSR_VERSION__', CSR_MAIL='__CSR_CONTACT__';
$('#aboutBtn').onclick=()=>{ openScope(false); setOpen('about'); };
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
  $('#gen').innerHTML = `${tag}<br>Built ${DATA.generated}`;
}
renderChannels(); renderAccts(); render(); updateGen();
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

def ONBOARD_HTML():
    return sc_test_mark.page(_load_page(sc_csr_load.ONBOARD_HTML))


def LIVE_HTML():
    """The Kestrel K-7 slate (sc_slate)."""
    return sc_test_mark.page(sc_slate.slate_html().replace("/*__APP__*/", CSR_VERSION)
                             .replace("</title>", "</title>" + sc_csr_support.errors("kestrel"), 1))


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
    cstep("pulling the item catalog — names, gun types and images")
    if ITEMS.load(force=True):
        sc_names.ITEMS = ITEMS
    cstep("pulling the contract registry")
    MIS.load(force=True)
    cstep("pulling the crafting catalog — one call per blueprint, about two minutes")
    BPS.load(force=True)
    cok(f"catalogs refreshed — {len(SHIPS.by_name):,} hulls · {len(ITEMS.idx):,} items · {len(MIS.rows):,} missions · {len(BPS.rows):,} blueprints")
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
    BPS.cache_path = cache_file("sc_blueprints.json")
    if BPS.load():
        cstep(f"crafting catalog synced — {len(BPS.rows):,} blueprints ({BPS.version or 'unknown build'})")
    else:
        cwarn("crafting catalog offline — blueprints shown without the missing list")
    ages = catalogue_ages()
    if ages["stale"]:
        cwarn(f"a catalog is more than {ages['max_days']} days old — Settings > Online Data > Update Now re-pulls them (about two minutes)")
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
    set_progress(0.96, "embedding hull & armament imagery")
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
        TRAY["t"].set_tip(TRAY.get("test") or text or "CSR \u00b7 watching your logs")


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

    def quit_asked():
        if m.ask("CSR", "Quit CSR?\n\nKestrel disconnects and alerts stop."):
            quit_()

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
             ("Quit CSR", quit_asked)]
    ico, tip, test = os.path.join(SCRIPT_DIR, "csr.ico"), "CSR \u00b7 watching your logs", None
    if sc_test_mark.on():
        ico, tip = os.path.join(SCRIPT_DIR, "csr_test.ico"), sc_test_mark.label(url.rstrip("/").rsplit(":", 1)[-1])
        test = tip
        items = [(tip, open_dash), None] + [i for i in items if not i or i[0] != "Start with Windows"]
    TRAY["test"] = test
    t = m.Tray(tip, items, ico_path=ico, own=bool(test))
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
             "has_work": False, "seen": time.time(), "error": None, "who": None}
    state["first"] = sc_csr_first.wanted(load_config(), state["sessions"])
    if state["first"]:
        update_config(first="open")          # closed half way it goes on next time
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
            state["busy"], state["error"] = True, None
            tray_tip("CSR \u00b7 scanning your logs")
            try:
                data = generate(out_path, state["explicit"], state["live_path"],
                                quick=quick)
            except Exception as e:
                cerr(f"refresh error: {e}")
                data, state["error"] = None, f"The logs could not be read. {e}"
            finally:
                state["busy"] = False
                tray_tip()
            if not data:
                state["configured"] = False
                state["error"] = state["error"] or "No logs in this folder. Start the game once, or pick another folder."
                return False
            state["who"] = sc_csr_first.accounts(data)
            _MY_SHIPS[:] = my_ships(data)
            sc_loadscene.save(app_dir(), sc_loadscene.record(data, spec_ships()))
            state["html"] = open(out_path, encoding="utf-8").read()
            _PLAN_NOW.clear()                     # the new page has them built in
            state["configured"] = True
            state["generated"] = data["generated"]
            state["log_count"] = data["log_count"]
            state["sessions"] = data["log_count"]
            return True

    scene_seen = {"c": None, "more": False}

    def load_scene():
        """What the loading page shows beside the progress."""
        rec, st = sc_loadscene.load(app_dir()), sc_assets.store()
        out = sc_loadscene.scene(rec, load_prefs()["main"], st, scene_seen["c"])
        scene_seen["c"] = (out["ship"] or {}).get("c")
        if st and rec and not scene_seen["more"]:
            scene_seen["more"] = True
            sc_loadscene.more(rec, st, ok=lambda: models_on() and not _sc_process_running())
        return out

    def first_status():
        """What the first page asks for twice a second while the logs are read."""
        who = state["who"] or {}
        main = load_prefs()["main"].get(who.get("channel")) if state["configured"] else None
        return {"finished": not state["first"], "work": state["has_work"], "busy": state["busy"], "error": state["error"],
                "ready": bool(state["configured"] and state["html"]) and not state["busy"], "progress": _PROGRESS, "logs": _PROGRESS.get("logs"),
                "sessions": state["sessions"], "who": who, "label": sc_csr_first.LABEL.get(who.get("channel"), who.get("channel")),
                "main": main if any(h == main for h, _n in who.get("accounts") or []) else None}

    def first_answer(req):
        """{"main": {channel: handle}} saves the main account, {"done": true, "tour": bool} ends the first page."""
        if not isinstance(req, dict):
            return False
        if isinstance(req.get("main"), dict):
            who = state["who"] or {}
            ch, h = who.get("channel"), req["main"].get(who.get("channel"))
            if not any(h == a for a, _n in who.get("accounts") or []):
                return False
            with _PREFS_LOCK:
                cur = load_prefs()
                cur["main"][ch] = h
                return bool(save_prefs(cur))
        if req.get("done") is True:
            if update_config(first="done", tour="open" if req.get("tour") else "done") is None:
                cwarn("the first page comes again next time, csr_config.json could not be saved")
            state["first"] = False
            return True
        return False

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
    downloads_setup(os.path.join(app_dir(), "models"))

    def models_tidy():
        n, size = sc_assets.tidy(os.path.join(app_dir(), "models"), [sc_assets.store().m, sc_show.store().m])
        if n:
            clog(f"{n} old model files removed, {size / 1e6:.0f} MB", _CY)
        sc_downloads.library().watch(lambda text: clog(text, _CY))
    late = threading.Timer(120, models_tidy)       # not while the page opens
    late.daemon = True
    late.start()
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
        return {"settings": tlm_public(s),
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

    start_name_reader(recorder.live)
    start_anti_afk(recorder.live)
    start_spots(recorder.live)
    start_squad(recorder.live)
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
                if state["first"]:
                    self._send(200, FIRST_HTML(), "text/html; charset=utf-8")
                elif state["configured"] and state["html"]:
                    html = state["html"].replace("null/*__PREFS__*/", prefs_script(load_prefs()), 1)
                    html = html.replace("null/*__TOUR__*/", json.dumps(dict({k: load_config().get(k) for k in ("tour", "first")}, run=RUN)), 1)
                    html = html.replace("null/*__PLAN_NOW__*/", prefs_script(_PLAN_NOW), 1)
                    self._send(200, sc_test_mark.page(html), "text/html; charset=utf-8")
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
                    "online": {**online_meta(), "catalogues": catalogue_ages(), "prices": prices_state()},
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
            elif p == "/api/scene":
                self._send(200, json.dumps(load_scene()))
            elif p == "/api/first":
                state["seen"] = time.time()
                self._send(200, json.dumps(first_status()))
            elif p == "/api/ranks":
                self._send(200, json.dumps(ranks_state()))
            elif p == "/api/telemetry/sounds":
                self._send(200, json.dumps({"ok": True, "sounds": sc_sounds.public(_sounds())}))
            elif p == "/api/missions":
                try:
                    self._send(200, json.dumps(accepted_missions()))
                except Exception as e:
                    cwarn(f"accepted missions: {e}")
                    self._send(500, "{}")
            elif p == "/api/plan":
                try:
                    self._send(200, json.dumps(csr_plan()))
                except Exception as e:
                    cwarn(f"mission plan: {e!r}")
                    self._send(500, "{}")
            elif p == "/api/gathered":
                self._send(200, json.dumps(load_prefs()["gathered"]))
            elif p == "/api/spots":
                q = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
                try:
                    self._send(200, json.dumps(spots_page(q.get("channel", ["LIVE"])[0], q.get("account", [""])[0])))
                except Exception as e:
                    cwarn(f"spots: {e!r}")
                    self._send(500, "{}")
            elif p == "/api/places":
                self._send(*sc_csr_placedata.places_answer(self.headers.get("If-None-Match")))
            elif p == "/api/loadouts":
                try:
                    self._send(200, json.dumps(loadouts_page()))
                except Exception as e:
                    cwarn(f"loadouts: {e!r}")
                    self._send(500, "{}")
            elif p == "/api/3d":
                self._send(*sc_show.answer(self.path, sc_is_running, show_on))
            elif p == "/ranks-guide.webp":
                try:
                    with open(os.path.join(SCRIPT_DIR, "sc_ranks_guide.webp"), "rb") as fh:
                        self._send(200, fh.read(), "image/webp", {"Cache-Control": "max-age=86400"})
                except OSError:
                    self._send(404, "")
            elif p == "/api/shops":
                self._send(*sc_csr_shops.answer(self.headers.get("If-None-Match")))
            elif p == "/api/paid":
                q = {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).items()}
                who = _owned_account(q)
                self._send(200, json.dumps(sc_csr_shops.paid(who[3], _paid_shop, sc_csr_items.SPECS.d.get("also", {})) if who else {}))
            elif p == "/api/specs":
                self._send(*sc_csr_items.answer(spec_ships, self.headers.get("If-None-Match"), "ptu" if "v=ptu" in self.path else ""))
            elif p == "/api/site":
                q = urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query)
                self._send(*sc_csr_placedata.site_answer({k: v[0] for k, v in q.items()}))
            elif p == "/api/update/notes":
                u = _UPDATER["u"]
                self._send(200, json.dumps({"versions": u.history() if u else []}))
            elif p in sc_live_files.SOURCES:
                self._send(*sc_live_files.serve(self.path))
            elif p == "/api/telemetry/sound":
                blob = sc_sound.cue_bytes(urllib.parse.parse_qs(urllib.parse.urlsplit(self.path).query).get("c", [None])[0], app_dir())
                self._send(404, "{}") if blob is None else self._send(200, blob, "audio/wav")
            elif p in ASSET_PATHS:
                self._send(*asset_answer(self.path))
            elif p == "/api/models":
                self._send(200, json.dumps(models_state()))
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
            state["live_path"], state["error"] = path, None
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
            elif p == "/api/ranks":                # ranks read off mobiGlas
                try:
                    res = ranks_do(json.loads(self._body() or "{}"))
                except ValueError:
                    res = {"ok": False, "error": "Bad request."}
                self._send(200, json.dumps(res))
            elif p == "/api/rep":                  # the player's own rep with a faction
                try:
                    res = save_own_rep(json.loads(self._body() or "{}"))
                except ValueError:
                    res = {"ok": False, "error": "Bad request."}
                self._send(200, json.dumps(res))
            elif p in ("/api/owned", "/api/owned-list"):   # blueprints marked as owned, a list to check first
                try:
                    res = (save_owned if p == "/api/owned" else check_owned_list)(json.loads(self._body() or "{}"))
                except ValueError:
                    res = {"ok": False, "error": "Bad request."}
                self._send(200, json.dumps(res))
            elif p == "/api/spots":                # rename, remove, route
                try:
                    b = json.loads(self._body() or "{}")
                    res = spots_page(b.get("channel") or "LIVE", b.get("account"), b) if isinstance(b, dict) else {"ok": False, "error": "Bad request."}
                except ValueError:
                    res = {"ok": False, "error": "Bad request."}
                self._send(200, json.dumps(res))
            elif p == "/api/loadouts":             # save, remove
                try:
                    res = loadouts_act(json.loads(self._body() or "{}"))
                except ValueError:
                    res = {"ok": False, "error": "Bad request."}
                self._send(200, json.dumps(res))
            elif p == "/api/gathered":             # a material ticked off
                try:
                    b = json.loads(self._body() or "{}")
                    res = save_gathered(b.get("account"), b) if isinstance(b, dict) else {"ok": False, "error": "Bad request."}
                except ValueError:
                    res = {"ok": False, "error": "Bad request."}
                self._send(200, json.dumps(res))
            elif p == "/api/plan":                 # a place, a stop or the order set by hand
                try:
                    res = plan_change(json.loads(self._body() or "{}"))
                except ValueError:
                    res = {"ok": False, "error": "Bad request."}
                self._send(200, json.dumps(res))
            elif p == "/api/trades":               # a load marked as lost or for your own use
                try:
                    res = save_trade_marks(json.loads(self._body() or "{}"))
                except ValueError:
                    res = {"ok": False, "error": "Bad request."}
                self._send(200, json.dumps(res))
            elif p == "/api/first":                # the first page: your main account, then done
                try:
                    req = json.loads(self._body() or "{}")
                except ValueError:
                    req = None
                self._send(200, json.dumps({"ok": first_answer(req)}))
            elif p == "/api/tour":                 # shown, skipped or finished: every browser knows
                try:
                    st = json.loads(self._body() or "{}").get("state")
                except (ValueError, AttributeError):
                    st = None
                ok = st in ("open", "done") and update_config(tour=st) is not None
                self._send(200, json.dumps({"ok": ok}))
            elif p == "/api/prefs":                # pins / main account from the page
                try:
                    inc = json.loads(self._body() or "{}")
                except Exception:
                    inc = {}
                with _PREFS_LOCK:
                    cur = load_prefs()
                    for k in ("pins", "main"):     # marks have /api/owned, a page left open can't write over them
                        if isinstance(inc, dict) and isinstance(inc.get(k), dict):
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
                    inc = json.loads(body).get("prefs") or []          # one of each file
                    for d in [inc] if isinstance(inc, dict) else inc:
                        if isinstance(d, dict):
                            with _PREFS_LOCK:
                                save_prefs(merge_prefs(load_prefs(), d))
                    got = json.loads(body).get("spots") or []          # one of each file
                    for d in [got] if isinstance(got, dict) else got:
                        _SPOT_STORE.take(d)
                    got = json.loads(body).get("loadouts") or []
                    for d in [got] if isinstance(got, dict) else got:
                        _LOADOUTS.take(d)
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
            elif p in ("/api/models/start", "/api/models/stop", "/api/models/remove", "/api/models/set",
                       "/api/models/on", "/api/models/off", "/api/models/3d-on", "/api/models/3d-off"):
                self._send(200, json.dumps(models_post(p.rsplit("/", 1)[1], self._body())))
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
                          "check": u.check_now}[what]()
                self._send(200, json.dumps({"ok": bool(ok), "updates": updates_state()}))
            elif p == "/api/restart":
                self._send(200, json.dumps({"ok": True, "port": port}))
                threading.Thread(target=_power_down, args=(True,), daemon=True).start()
            elif p == "/api/prices":              # Try Again after Update Now got none
                if _UPDATER["u"]:
                    _UPDATER["u"].prices(sc_csr_shops.PRICES, force=True)
                self._send(200, json.dumps(prices_state()))
            elif p == "/api/refresh-online":
                # re-pull everything that comes from the network, then rebuild the
                # page. quick=True: logs haven't changed, only the online data has.
                try:
                    prices = refresh_online_data()
                except Exception as e:
                    self._send(200, json.dumps({"ok": False, "error": str(e)}))
                    return
                ok = do_generate(quick=True)
                self._send(200 if ok else 500, json.dumps({"ok": ok, "prices": prices}))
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
            elif p == "/api/telemetry/sounds":     # Settings > Sounds, and Kestrel on this PC
                self._send(200, json.dumps(sounds_do(_read_action_body(self))))
            elif p == "/api/telemetry/sound":
                self._send(200, json.dumps(sc_sound.play(_read_action_body(self), app_dir())))
            elif p == "/api/telemetry/clip":
                self._send(200, json.dumps(set_read_clip(_read_action_body(self))))
            elif p == "/api/telemetry/afk":
                self._send(200, json.dumps(set_anti_afk(_read_action_body(self))))
            elif p == "/api/telemetry/rep":
                self._send(200, json.dumps(ranks_tablet(_read_action_body(self))))
            elif p == "/api/telemetry/refinery":
                self._send(200, json.dumps(refinery_press(_read_action_body(self))))
            elif p == "/api/telemetry/gather":
                self._send(200, json.dumps(gather_press(_read_action_body(self))))
            elif p == "/api/telemetry/spots":
                self._send(200, json.dumps(spots_press(_read_action_body(self))))
            elif p == "/api/telemetry/squad":
                self._send(200, json.dumps(squad_press(_read_action_body(self))))
            elif p == "/api/telemetry/decoys":
                self._send(200, json.dumps(_DECOYS.do(_read_action_body(self), _same_pc(self))))
            elif p == "/api/telemetry/display":
                self._send(200, json.dumps(display_press(_read_action_body(self))))
            elif p == "/api/telemetry/pips":
                self._send(200, json.dumps(_PIPS.do(_read_action_body(self), _same_pc(self))))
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
            elif p == "/api/support/error":
                self._send(200, json.dumps({"ok": sc_support.note_error(_read_action_body(self))}))
            elif p == "/api/support/preview":      # the parts of the support file, shown before anything is saved
                page = _read_action_body(self)
                try:
                    code, out = 200, json.dumps(sc_support.preview(support_info(state, recorder.status()), page))
                except Exception as e:
                    cwarn(f"support file: {e!r}")
                    code, out = 500, "{}"
                self._send(code, out)
            elif p == "/api/support/save":
                try:
                    data = sc_support.save(json.loads(self._body() or "{}"))
                except ValueError:
                    data = None
                self._send(200, data, "application/zip") if data else self._send(409, "{}")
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
            srv = _Server(("127.0.0.1", p), H)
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
    sc_csr_shops.PRICES.setup(app_dir())
    _UPDATER["u"] = updater = sc_update.Updater(UpdateHost, CSR_VERSION, app_dir(),
                                                sys.executable if is_frozen() else None)

    def update_loop():
        news = updater.take_news()
        if news and TRAY["t"]:
            TRAY["t"].notify("CSR Updated", f"{news} is running. Click for what's new.")
        while True:
            try:
                updater.tick()
                if updater.prices(sc_csr_shops.PRICES) == "new":
                    clog(f"shop prices of {sc_csr_shops.PRICES.state()['date']} loaded", _CY)
            except Exception as e:
                cwarn(f"updater: {e!r}")
            time.sleep(30)                # cheap: a real call only every hour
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
    if args.allow_second:
        sc_test_mark.start()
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
