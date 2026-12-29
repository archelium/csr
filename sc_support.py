"""The support file: what a player can save and send with a bug report. CSR sends nothing itself.

Only what is named here gets in. Settings go by SETTINGS, the state by the lists in report(): something new stays out until it is
added here. Every text goes through clean(), which takes out accounts, the Windows user, addresses, links, codes and keys.
The page shows the parts first (preview) and saves exactly what it showed (save).
"""
import collections
import io
import json
import os
import platform
import re
import shutil
import socket
import sys
import threading
import time
import zipfile

MOST = 50               # page errors and Kestrel keys kept, in memory only
LOG_MAX = 400_000       # of a log only the end
NOTE_MAX = 4000

_LOCK = threading.Lock()
_ERRORS = collections.OrderedDict()     # (page, message, file, line) -> [count, last time]
_KEYS = collections.deque(maxlen=MOST)  # (time, action, status, the game's message)
_SHOWN = {"id": 0, "parts": []}


# ---- what CSR notes while it runs
def note_error(body):
    """An error of a page: {"page", "m": message, "f": file, "l": line}. False when it isn't one."""
    if not isinstance(body, dict) or not isinstance(body.get("m"), str) or not body["m"].strip():
        return False
    line = body.get("l")
    key = ("Kestrel" if body.get("page") == "kestrel" else "CSR", " ".join(body["m"].split())[:300],
           re.sub(r"[?#].*", "", str(body.get("f") or ""))[:120], line if isinstance(line, int) and not isinstance(line, bool) else 0)
    with _LOCK:
        n = _ERRORS.pop(key, [0])[0]
        _ERRORS[key] = [n + 1, time.time()]
        while len(_ERRORS) > MOST:
            _ERRORS.popitem(last=False)
    return True


def note_key(action, status, message=""):
    """A Kestrel key and the game's answer. AUTO pings again and again, only its failures count."""
    if status == "RATE_LIMITED" or status == "OK" and "ping" in action.lower():
        return
    with _LOCK:
        _KEYS.append((time.time(), action, str(status), str(message or "")[:120]))


# ---- cleaning
_HOSTS = ("github.com", "api.github.com", "release-assets.githubusercontent.com", "api.star-citizen.wiki", "starcitizen.tools",
          "robertsspaceindustries.com", "archelium.com", "xparrow-lite.pages.dev", "127.0.0.1", "localhost")
_URL = re.compile(r"\b[a-z][a-z0-9+.-]*://[^\s\"'<>|)\]}]+", re.I)
_BARE = re.compile(r"[^\s\"'<>#]{3,}#[A-Za-z0-9_-]{16,}")                      # an uplink without its https://
_MAIL = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
_HOME = re.compile(r"(\b(?:Users|Documents and Settings|home)(?:\\\\|\\|/)+)([^\\/\r\n\"'<>|:*?]+)", re.I)
_IP4 = re.compile(r"(?<![\d.])(?!127\.0\.0\.1(?!\d)|0\.0\.0\.0(?!\d))(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)(?![\d.]*\d)")
_IP6 = re.compile(r"(?<![\w:])(?:(?:[0-9a-f]{1,4}:){4,7}[0-9a-f]{1,4}|(?:[0-9a-f]{1,4}(?::[0-9a-f]{1,4})*)?::(?:[0-9a-f]{1,4}(?::[0-9a-f]{1,4})*))(?![\w:])", re.I)
_NAMED = re.compile(r"\b((?:pass(?:phrase|word|wd)?|secret|token|(?:squad|invite)[ _-]?code|(?:phone|link|relay)[ _-]?key|authorization|bearer|code|key)[\"']?\s*[:=]\s*[\"']?)([^\s\"',;&}]{4,})", re.I)
_CODE = re.compile(r"(?<![0-9A-Za-z-])(?=[0-9A-Za-z-]*\d)[0-9A-HJKMNP-TV-Z]{5}-[0-9A-HJKMNP-TV-Z]{5}(?![0-9A-Za-z-])", re.I)
_LONG = re.compile(r"(?<![\w-])(?=[\w-]*\d)(?=[\w-]*[A-Za-z])[A-Za-z0-9-]{24,}(?![\w-])|(?<![\w-])(?=[\w-]*\d)(?=[\w-]*[a-z])(?=[\w-]*[A-Z])[\w-]{24,}(?![\w-])")
_ID = re.compile(r"(?<!\d)\d{11,}(?!\d)")
# lines that carry names: they go without looking the names up, a first scan may have failed before CSR knew them
_NAMES = [(re.compile(r"(citizens on record:).*"), r"\1 [Players]"), (re.compile(r"(\s(?:LIVE|PTU|EPTU|HOTFIX|TP|TECH-PREVIEW) · )[^:]+(:)"), r"\1[Player]\2")]


def _url(m):
    u = m.group(0)
    host = re.sub(r"^[^/]*//(?:[^/@]*@)?", "", u).split("/")[0].split("?")[0].split("#")[0]
    if host.split(":")[0].lower() not in _HOSTS:
        return "[Link]"
    u = re.sub(r"[?#].*", "", u)
    return re.sub(r"(/citizens/|/orgs/)[^/]+", r"\1[Name]", u, flags=re.I)


def _word(w):
    """A name: anywhere in the text, a short one only on its own."""
    return re.compile(re.escape(w) if len(w) > 4 else r"(?<![A-Za-z0-9])" + re.escape(w) + r"(?![A-Za-z0-9])", re.I)


def clean(text, names=(), secrets=(), users=()):
    """`text` without personal things, line by line. names: the player's accounts, secrets: keys and codes CSR knows,
    users: the Windows user and the PC."""
    known = [(_word(s), "[Key]") for s in sorted({s for s in secrets if isinstance(s, str) and len(s) > 3}, key=len, reverse=True)]
    people = [(_word(n), "[Player]") for n in sorted({n for n in names if isinstance(n, str) and n.strip()}, key=len, reverse=True)]
    people += [(_word(n), "[User]") for n in sorted({n for n in users if isinstance(n, str) and len(n) > 1}, key=len, reverse=True)]
    out = []
    for line in str(text).splitlines():
        for rx, to in known + _NAMES:
            line = rx.sub(to, line)
        line = _BARE.sub(lambda m: m.group(0) if "://" in m.group(0) else "[Link]", line)
        line = _MAIL.sub("[Mail]", _URL.sub(_url, line))
        line = _HOME.sub(r"\1[User]", line)
        for rx, to in people:
            line = rx.sub(to, line)
        line = _NAMED.sub(r"\1[Key]", line)
        for rx, to in ((_IP4, "[IP]"), (_IP6, "[IP]"), (_CODE, "[Code]"), (_LONG, "[Key]"), (_ID, "[Id]")):
            line = rx.sub(to, line)
        out.append(line)
    return "\n".join(out)


# ---- the PC
def graphics():
    """The names of the graphics cards."""
    if os.name != "nt":
        return []
    try:
        import ctypes
        from ctypes import wintypes

        class Device(ctypes.Structure):
            _fields_ = [("cb", wintypes.DWORD), ("name", wintypes.WCHAR * 32), ("text", wintypes.WCHAR * 128),
                        ("flags", wintypes.DWORD), ("id", wintypes.WCHAR * 128), ("key", wintypes.WCHAR * 128)]
        out, i = [], 0
        while i < 32:
            d = Device()
            d.cb = ctypes.sizeof(d)
            if not ctypes.windll.user32.EnumDisplayDevicesW(None, i, ctypes.byref(d), 0):
                break
            if d.text and d.text not in out:
                out.append(d.text)
            i += 1
        return out
    except Exception:
        return []


def windows():
    try:
        v = sys.getwindowsversion()
        return f"Windows {11 if v.build >= 22000 else v.major}, build {v.build}"
    except AttributeError:
        return platform.platform()


def port_state(port, connected=False):
    """Can the game have its port? Windows can reserve it for WSL, Docker or Hyper-V."""
    if connected:
        return "In use, CSR is connected"
    s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        s.bind(("127.0.0.1", port))
        return "Free"
    except OSError as e:
        code = getattr(e, "winerror", None) or e.errno
        return {10048: "In use", 98: "In use", 10013: "Reserved by Windows"}.get(code, f"Error {code}")
    finally:
        s.close()


def game_build(folder):
    """Version and change of a channel folder, from the game's build_manifest.id."""
    try:
        with open(os.path.join(folder, "build_manifest.id"), encoding="utf-8-sig") as fh:
            d = json.load(fh).get("Data") or {}
        return " ".join(str(x) for x in (d.get("Version"), d.get("RequestedP4ChangeNum") and "change " + str(d["RequestedP4ChangeNum"])) if x) or "Not known"
    except (OSError, ValueError, AttributeError):
        return "Not known"


def log_end(path):
    try:
        with open(path, "rb") as fh:
            fh.seek(0, 2)
            size = fh.tell()
            fh.seek(max(0, size - LOG_MAX))
            text = fh.read().decode("utf-8", "replace")
        return text if size <= LOG_MAX else "...\n" + text.split("\n", 1)[-1]
    except OSError:
        return ""


# ---- the parts
_YES = {True: "On", False: "Off", None: "Not known"}
# [name in the file, where it is in csr_config.json]. A new setting stays out until it stands here
SETTINGS = [("Record telemetry", "tlm", "record"), ("Detail", "tlm", "detail"), ("Keep, days", "tlm", "keep_days"), ("Space limit, MB", "tlm", "max_mb"),
            ("Groups", "tlm", "groups"), ("Tablet and phone access", "tlm", "phone"), ("Read off the screen", "tlm", "read_name"),
            ("Position from /showlocation", "tlm", "read_clip"), ("Anti-AFK", "tlm", "anti_afk"), ("Power pips", "tlm", "power_keys"),
            ("Squad, full status", "tlm", "squad_full"), ("Updates", "updates", "mode"), ("Betas", "updates", "betas")]


def _plain(v):
    """A setting as text, only simple values."""
    if v is None or isinstance(v, bool):
        return {None: "Not set"}.get(v, _YES.get(v))
    if isinstance(v, (int, float)):
        return str(v)
    if isinstance(v, str):
        return v[:40]
    return ", ".join(str(x)[:20] for x in v if isinstance(x, str))[:300] if isinstance(v, list) else "Not shown"


def _clock(t):
    return time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(t))


def _page(v):
    """What the page says about its window: only sizes and the browser's name."""
    v = v if isinstance(v, dict) else {}
    num = lambda k: v[k] if isinstance(v.get(k), (int, float)) and not isinstance(v.get(k), bool) else 0
    ua = str(v.get("ua") or "")
    m = re.search(r"(Edg|OPR|Firefox|Chrome|Version)/(\d+)", ua.replace("Chrome/", "Chrome/", 1) if "Edg/" not in ua and "OPR/" not in ua else re.sub(r"Chrome/\d+", "", ua))
    name = {"Edg": "Edge", "OPR": "Opera", "Version": "Safari"}.get(m.group(1), m.group(1)) + " " + m.group(2) if m else "Not known"
    return f"{num('sw'):g} x {num('sh'):g}, scale {num('dpr'):g}", f"{num('w'):g} x {num('h'):g}", name


def report(info, page=None):
    """[{"id", "t": title, "f": file name, "x": text}], cleaned. info: what CSR knows, see support_info in sc_stats.py."""
    screen, window, browser = _page(page)
    try:
        free = f"{shutil.disk_usage(info['folder']).free / 1e9:.1f} GB"
    except (OSError, KeyError):
        free = "Not known"
    sys_ = [("CSR", info["version"]), ("Saved", _clock(time.time())), ("Windows", windows()), ("Graphics card", ", ".join(graphics()) or "Not known"),
            ("Screen", screen), ("CSR's window", window), ("Browser", browser), ("Free disk space", free)]
    sys_ += [("Star Citizen " + c, game_build(d)) for c, d in sorted(info.get("channels", {}).items())] or [("Star Citizen", "No folder found")]
    sys_ += [("Last scan", str(info.get("scan") or "Not known")), ("Scan error", str(info.get("error") or "None"))]
    cfg = info.get("config") or {}
    sets = [(t, _plain((cfg.get(a) if isinstance(cfg.get(a), dict) else {}).get(k))) for t, a, k in SETTINGS]
    st = info.get("telemetry") or {}
    tlm = [("State", str(st.get("state") or "Not known")), ("Reason", str(st.get("reason") or "None")), ("Channel", str(st.get("channel") or "None")),
           ("Game running", _YES.get(st.get("game"), "Not known").replace("On", "Yes").replace("Off", "No")), ("Port 2942", str(st.get("port") or "Not known"))]
    for c, s in sorted((info.get("options") or {}).items()):
        tlm.append((c, f"Game Telemetry {_YES.get(s.get('game'), 'Not known')}, Actions {_YES.get(s.get('actions'), 'Not known')}, "
                       f"user.cfg {'set' if s.get('line') or s.get('line50') else 'not set'}, "
                       f"service {({True: 'started', False: 'not started'}).get(s.get('service'), 'not known')}"))
    with _LOCK:
        keys = [f"{_clock(t)}  {a}: {s}{', ' + m if m else ''}" for t, a, s, m in _KEYS]
        errs = [f"{_clock(t)}  {p}: {m}{f' ({f}:{ln})' if f else ''}{f', {n} times' if n > 1 else ''}" for (p, m, f, ln), (n, t) in _ERRORS.items()]
    rows = lambda L: "\n".join(f"{a}: {b}" for a, b in L)
    parts = [("pc", "CSR and PC", "csr-and-pc.txt", rows(sys_)), ("settings", "Settings", "settings.txt", rows(sets)), ("telemetry", "Telemetry", "telemetry.txt", rows(tlm)),
             ("keys", "Kestrel Keys", "kestrel-keys.txt", "\n".join(keys)), ("errors", "Page Errors", "page-errors.txt", "\n".join(errs)),
             ("log", "CSR Log", "csr-log.txt", log_end(os.path.join(info["folder"], "csr.log"))),
             ("log1", "CSR Log, Last Run", "csr-log-last-run.txt", log_end(os.path.join(info["folder"], "csr.log.1")))]
    who = (info.get("names") or (), info.get("secrets") or (), info.get("users") or ())
    return [{"id": i, "t": t, "f": f, "x": clean(x, *who).strip() or "Nothing."} for i, t, f, x in parts]


def preview(info, page=None):
    """The parts for the page. They are kept, so save() writes what was shown."""
    parts = report(info, page)
    with _LOCK:
        _SHOWN["id"] += 1
        _SHOWN["parts"] = parts
        return {"id": _SHOWN["id"], "name": file_name(info["version"]), "parts": [{k: p[k] for k in ("id", "t", "x")} for p in parts]}


def file_name(version, now=None):
    return f"csr-support-{version}-{time.strftime('%Y-%m-%d', time.localtime(now))}.zip"


def save(body):
    """The zip of the parts the player left ticked, with their own words. None when the preview is an older one."""
    b = body if isinstance(body, dict) else {}
    with _LOCK:
        if not _SHOWN["parts"] or b.get("id") != _SHOWN["id"]:
            return None
        parts = list(_SHOWN["parts"])
    want = b.get("parts") if isinstance(b.get("parts"), list) else []
    note = b.get("note").strip()[:NOTE_MAX] if isinstance(b.get("note"), str) else ""
    out = io.BytesIO()
    with zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as z:
        z.writestr("what-happened.txt", (note or "Nothing.") + "\n")
        for p in parts:
            if p["id"] in want:
                z.writestr(p["f"], p["x"] + "\n")
    return out.getvalue()
