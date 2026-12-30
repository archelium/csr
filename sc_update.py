"""CSR's updater: finds a new release, downloads and checks it, swaps CSR.exe and undoes a bad update.

Steps: download to CSR-data\\update, check size and SHA-256, run the new exe once with --self-test,
then replace the running exe. The old one stays as CSR-previous.exe. The old process waits until the
new one answers, or puts everything back.

After the swap the old process can't import anything it has not loaded yet: PyInstaller reads modules
from the exe by path and finds the new file. Everything used from there on is imported here.
"""
import hashlib
import http.client  # noqa: F401  loaded before the swap
import json
import os
import re
import secrets
import shutil
import ssl
import subprocess
import threading
import time
import urllib.error
import urllib.parse
import urllib.request

import sc_prices

RELEASES_API = "https://api.github.com/repos/archelium/csr/releases?per_page=100"
RELEASES_PAGE = "https://github.com/archelium/csr/releases"
DOWNLOAD_PREFIX = "https://github.com/archelium/csr/releases/download/"
#: a download may only be redirected to these, over HTTPS
HOSTS = frozenset({"api.github.com", "github.com", "objects.githubusercontent.com",
                   "release-assets.githubusercontent.com"})
SCHEME = "https"
ASSET = "CSR.exe"
PRICES = "CSR-prices.json"          # shop prices, in any release (sc_prices.py)
MAX_SIZE = 300 * 1000 * 1000
NOTES_MAX = 40000                 # characters of release notes kept per version
HISTORY = 40                      # versions before the running one in What's New
CHECK_S = 3600
RETRY_S = 300                     # after a failed check, twice as long each time up to CHECK_S. GitHub allows 60 requests an hour from one address
GAP_S = 10                        # by hand: no second question within this after GitHub answered
FRESH_S = 60                      # Update asks for the newest version when the last check is older than this
FRESH_WAIT_S = 1.0                # and starts with the one it knows when GitHub takes longer
START_S = 300                     # CSR just started: checks again when the last one is older than this
QUIET_S = 600                     # after the game closed, and without an open page
HEALTH_S = 90                     # how long the new version gets to answer
SELFTEST_S = 90
PROMPT_S = 600
NO_WINDOW = getattr(subprocess, "CREATE_NO_WINDOW", 0)
BACKUP_FILES = ("csr_archive.json", "csr_config.json", "csr_prefs.json", "csr_spots.json", "csr_loadouts.json", "csr_refinery.json")
MODES = ("ask", "auto", "off")
RUNNING = ("download", "verify", "prompt", "install", "restart")

_VER_RE = re.compile(r"^v?(\d+)\.(\d+)\.(\d+)(?:-([0-9A-Za-z.]+))?$")
_SHA_RE = re.compile(r"^sha256:([0-9a-f]{64})$")


class UpdateError(Exception):
    """`code` is what the page shows a text for."""
    def __init__(self, code, detail=""):
        super().__init__(f"{code} {detail}".strip())
        self.code = code


class Cancelled(Exception):
    pass


# --- versions and release notes ----------------------------------------------------------

def version_key(v):
    """Sortable key for "1.11.0" or "2.0.0-beta.2". A release sorts after its pre-releases.
    None for anything else."""
    m = _VER_RE.match(str(v or "").strip())
    if not m:
        return None
    pre = m.group(4)
    parts = tuple((0, int(x), "") if x.isdigit() else (1, 0, x) for x in (pre or "").split(".") if x)
    return (int(m.group(1)), int(m.group(2)), int(m.group(3)), 1 if pre is None else 0, parts)


def is_beta(v):
    k = version_key(v)
    return bool(k) and k[3] == 0


def _entry(r):
    return {"version": str(r.get("tag")).lstrip("v"), "url": r.get("url") or RELEASES_PAGE,
            "date": str(r.get("date") or "")[:10]}


def update_info(releases, current):
    """{"current", "stable", "beta"}: stable is the newest release newer than `current`,
    beta the newest pre-release newer than both `current` and the newest release.
    Each is {"version", "url", "date"} or None."""
    out = {"current": current, "stable": None, "beta": None}
    for ch, r in _newest(releases, current).items():
        out[ch] = _entry(r)
    return out


def _newest(releases, current):
    cur = version_key(current)
    if cur is None:
        return {}
    best = {}
    for r in releases or []:
        if not isinstance(r, dict) or r.get("draft"):
            continue
        k = version_key(r.get("tag"))
        if k is None:
            continue
        ch = "beta" if r.get("prerelease") else "stable"
        if ch not in best or k > best[ch][0]:
            best[ch] = (k, r)
    top = best["stable"][0] if "stable" in best else None
    return {ch: r for ch, (k, r) in best.items() if k > cur and not (ch == "beta" and top and k <= top)}


def pick_target(releases, current, betas):
    """The release to update to, or None. With betas the newest of both, else stable only."""
    n = _newest(releases, current)
    return (n.get("beta") if betas else None) or n.get("stable")


def _asset(r, name=ASSET, most=MAX_SIZE):
    """{"url", "size", "sha256"} of the release's CSR.exe, None when anything about it is off."""
    for a in r.get("assets") or []:
        if not isinstance(a, dict) or a.get("name") != name or a.get("state") != "uploaded":
            continue
        m, size = _SHA_RE.match(str(a.get("digest") or "").lower()), a.get("size")
        url = a.get("browser_download_url")
        if (m and isinstance(size, int) and 0 < size <= most
                and url == f"{DOWNLOAD_PREFIX}{r.get('tag_name')}/{name}"):
            return dict({"url": url, "size": size, "sha256": m.group(1)}, **({"day": str(a.get("updated_at") or "")} if name == PRICES else {}))
    return None


def prices_asset(releases):
    """The price file uploaded last, whichever release it is in. {"url", "size", "sha256", "day"} or None."""
    got = [r["prices"] for r in releases or [] if isinstance(r, dict) and isinstance(r.get("prices"), dict) and not r.get("draft")]
    return max(got, key=lambda a: a["day"], default=None)


def fetch_small(asset):
    """The bytes of a small asset, never more than announced."""
    with _open(asset["url"]) as r:
        b = r.read(asset["size"] + 1)
    if len(b) != asset["size"]:
        raise ValueError("another size than announced")
    return b


def slim_releases(raw):
    """GitHub's answer cut down to what CSR keeps."""
    return [{"tag": r.get("tag_name"), "prerelease": bool(r.get("prerelease")), "draft": bool(r.get("draft")),
             "url": r.get("html_url"), "date": r.get("published_at"), "body": str(r.get("body") or "")[:NOTES_MAX],
             "asset": _asset(r), "prices": _asset(r, PRICES, sc_prices.MAX_BYTES)} for r in raw if isinstance(r, dict)]


_INLINE_RE = re.compile(r"\*\*(.+?)\*\*|`([^`]+)`|\[([^\]]+)\]\([^)]*\)")


def _inline(text):
    """[[kind, text]] with kind "", "b" or "code". Plain text, the page escapes it."""
    out, pos = [], 0
    for m in _INLINE_RE.finditer(text):
        if m.start() > pos:
            out.append(["", text[pos:m.start()]])
        out.append(["b", m[1].replace("`", "")] if m[1] else ["code", m[2]] if m[2] else ["", m[3]])
        pos = m.end()
    if pos < len(text):
        out.append(["", text[pos:]])
    return out


NOTE_HEADS = {"New in CSR": "New in CSR", "New in Kestrel": "New in Kestrel", "New": "New", "Added": "New", "Improved": "Improved",
              "Changed": "Improved", "Fixed": "Fixed"}


def parse_notes(body):
    """{"New in CSR": [item], "New in Kestrel": [...], "New": [...], "Improved": [...], "Fixed": [...]} from the release
    notes, the headings before beta.32 (Added, Changed) too. An item is _inline()'s list."""
    out, head, cur = {}, None, None
    for ln in str(body or "").replace("\r", "").split("\n"):
        h = re.match(r"^#{2,4}\s+(.+?)\s*$", ln)
        if h:
            head, cur = (NOTE_HEADS.get(h[1])), None
        elif head in ("New", "New in CSR", "New in Kestrel") and re.match(r"^\*\*(CSR|Kestrel)\*\*\s*$", ln):
            head, cur = "New in " + ln.strip().strip("*"), None         # GitHub's text has them as bold lines under Added
        elif head and re.match(r"^\s*[-*] ", ln):
            cur = [re.sub(r"^\s*[-*] ", "", ln).strip()]
            out.setdefault(head, []).append(cur)
        elif cur is not None and ln.strip() and ln[:1] == " ":
            cur.append(ln.strip())
        elif not ln.strip() or ln[:1] != " ":
            cur = None
    return {k: [_inline(" ".join(i)) for i in v] for k, v in out.items()}


def notes_between(releases, old, new):
    """Notes of every version after `old` up to `new`, newest first. A stable version's notes
    cover its betas, so those are left out."""
    a, b = version_key(old), version_key(new)
    if not a or not b:
        return []
    got = []
    for r in releases or []:
        k = version_key(r.get("tag")) if isinstance(r, dict) and not r.get("draft") else None
        if k and a < k <= b and not (r.get("prerelease") and not is_beta(new)):
            got.append((k, dict(_entry(r), notes=parse_notes(r.get("body")))))
    return [e for _k, e in sorted(got, key=lambda x: x[0], reverse=True)]


def history(releases, current, target=None, fresh=()):
    """Every version for What's New, the newest first: what waits, what runs, the ones before. Betas only for those who run one.
    fresh: the versions that came with the last update, they are open like the new ones."""
    cur = version_key(current)
    new = notes_between(releases, current, target) if target else []
    old = [(k, r) for k, r in ((version_key(r.get("tag")), r) for r in releases or [] if isinstance(r, dict) and not r.get("draft"))
           if k and cur and k <= cur and (is_beta(current) or not r.get("prerelease"))]
    out = [dict(n, state="new", open=True) for n in new]
    for k, r in sorted(old, key=lambda x: x[0], reverse=True)[:HISTORY]:
        e = _entry(r)
        out.append(dict(e, notes=parse_notes(r.get("body")), state="installed" if k == cur else "", open=not new and (k == cur or e["version"] in fresh)))
    return out


# --- network -------------------------------------------------------------------------------

def _check_url(url):
    p = urllib.parse.urlsplit(url)
    if p.scheme != SCHEME or p.hostname not in HOSTS:
        raise UpdateError("offline", f"refused address {p.scheme}://{p.hostname}")


class _Redirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        _check_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def _open(url, headers=None, timeout=20):
    """Certificates are always checked here, unlike for CSR's pictures and catalogues."""
    _check_url(url)
    op = urllib.request.build_opener(urllib.request.HTTPSHandler(context=ssl.create_default_context()), _Redirects())
    return op.open(urllib.request.Request(url, headers={"User-Agent": "CSR-update-check", **(headers or {})}),
                   timeout=timeout)


def fetch_releases():
    with _open(RELEASES_API, {"Accept": "application/vnd.github+json"}) as r:
        raw = json.loads(r.read(20 * 1000 * 1000))
    if not isinstance(raw, list):
        raise ValueError("not a release list")
    return slim_releases(raw)


def sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for b in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(b)
    return h.hexdigest()


def download(asset, part, tick):
    """Fetch the exe into `part`. Goes on where a stopped download ended. `tick(bytes)` runs per
    block and may raise to stop, what is there stays."""
    size = asset["size"]
    have = os.path.getsize(part) if os.path.isfile(part) else 0
    if have > size:
        os.remove(part)
        have = 0
    if have == size:
        tick(have)
        return
    if shutil.disk_usage(os.path.dirname(part)).free < size * 3 + 100 * 1000 * 1000:
        raise UpdateError("space")
    try:
        with _open(asset["url"], {"Range": f"bytes={have}-"} if have else None) as r:
            if have and not (r.status == 206 and
                             str(r.headers.get("Content-Range") or "").startswith(f"bytes {have}-")):
                have = 0
            with open(part, "r+b" if have else "wb") as fh:
                fh.seek(have)
                while True:
                    tick(have)
                    b = r.read(256 * 1024)
                    if not b:
                        break
                    have += len(b)
                    if have > size:
                        break
                    fh.write(b)
    except (urllib.error.URLError, http.client.HTTPException, ssl.SSLError, TimeoutError, ConnectionError) as e:
        raise UpdateError("offline", str(e))
    if have < size:
        raise UpdateError("offline", "connection ended early")
    if have > size:
        os.remove(part)
        raise UpdateError("damaged", "longer than announced")
    tick(have)


# --- files ---------------------------------------------------------------------------------

def child_env():
    """A frozen exe that starts another one otherwise hands it its own unpacked files."""
    return dict(os.environ, PYINSTALLER_RESET_ENVIRONMENT="1")


def _retry(fn, *a):
    """A virus scanner can hold a file for a moment."""
    for wait in (.2, .5, 1, 2, None):
        try:
            return fn(*a)
        except PermissionError:
            if wait is None:
                raise
            time.sleep(wait)


def _remove(*paths):
    for p in paths:
        try:
            os.remove(p)
        except OSError:
            pass


class Swap:
    """The files beside the exe, and the two moves."""

    def __init__(self, exe):
        self.exe, d = exe, os.path.dirname(exe)
        self.new, self.prev = os.path.join(d, "CSR-new.exe"), os.path.join(d, "CSR-previous.exe")
        self.failed = os.path.join(d, "CSR-failed.exe")

    def writable(self):
        p = os.path.join(os.path.dirname(self.exe), ".csr-write-%d" % os.getpid())
        try:
            open(p, "x").close()
            os.remove(p)
            return True
        except OSError:
            return False

    def place(self, staged, sha):
        """Copy the download beside the exe and check the copy, the one that will run."""
        shutil.copyfile(staged, self.new)
        if sha256_file(self.new) != sha:
            _remove(self.new)
            raise UpdateError("damaged", "copy does not match")

    def forward(self):
        """The new exe takes the name in one step, the running one becomes CSR-previous.exe."""
        _remove(self.prev)
        if os.name != "nt":
            os.replace(self.exe, self.prev)
            os.replace(self.new, self.exe)
            return
        import ctypes
        k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.ReplaceFileW.argtypes = [ctypes.c_wchar_p] * 3 + [ctypes.c_uint32, ctypes.c_void_p, ctypes.c_void_p]

        def do():
            if not k.ReplaceFileW(self.exe, self.new, self.prev, 0, None, None):
                raise ctypes.WinError(ctypes.get_last_error())
        try:
            _retry(do)
        except OSError:
            if not os.path.isfile(self.exe) and os.path.isfile(self.prev):
                os.rename(self.prev, self.exe)       # Windows can stop halfway
            raise

    def back(self):
        """Plain renames: ReplaceFileW can't use a running exe as its source."""
        _remove(self.failed)
        _retry(os.replace, self.exe, self.failed)
        _retry(os.rename, self.prev, self.exe)
        _remove(self.failed)


def backup_data(data_dir):
    d = os.path.join(data_dir, "before-update")
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d, exist_ok=True)
    for f in BACKUP_FILES:
        if os.path.isfile(os.path.join(data_dir, f)):
            shutil.copy2(os.path.join(data_dir, f), os.path.join(d, f))


def restore_data(data_dir):
    for f in BACKUP_FILES:
        src = os.path.join(data_dir, "before-update", f)
        if os.path.isfile(src):
            tmp = os.path.join(data_dir, f + ".undo")
            shutil.copy2(src, tmp)
            _retry(os.replace, tmp, os.path.join(data_dir, f))


def run_self_test(exe, out, version):
    """Start the new exe once. It loads itself, writes its version and ends. Nothing is replaced yet."""
    _remove(out)
    try:
        subprocess.run([exe, "--self-test", out], env=child_env(), timeout=SELFTEST_S, creationflags=NO_WINDOW)
        with open(out, encoding="utf-8") as fh:
            got = json.load(fh).get("version")
    except OSError as e:
        if isinstance(e, FileNotFoundError) and os.path.isfile(exe):
            raise UpdateError("selftest", "no answer")
        raise UpdateError("blocked", str(e))
    except (subprocess.TimeoutExpired, ValueError, AttributeError) as e:
        raise UpdateError("selftest", str(e))
    finally:
        _remove(out)
    if got != version:
        raise UpdateError("selftest", f"reports {got}")


#: this PC only, never through a proxy
_LOCAL = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def answering_version(port, others=()):
    """The version of the CSR that answers on `port`, or on one of `others`."""
    for p in (port, *others):
        try:
            with _LOCAL.open(f"http://127.0.0.1:{p}/api/status", timeout=2) as r:
                return json.loads(r.read())["updates"]["current"]
        except Exception:
            continue
    return None


def wait_healthy(proc, port, version, base):
    """True once the new version answers, False when it ended or took too long."""
    end, n = time.monotonic() + HEALTH_S, 0
    while time.monotonic() < end:
        n += 1
        if answering_version(port, range(base, base + 12) if n % 10 == 0 else ()) == version:
            return True
        if proc.poll() is not None:
            return False
        time.sleep(.3)
    return False


# --- folders that need admin rights --------------------------------------------------------
#
# The installed exe is started once more with admin rights and --apply-update. It only copies, checks and
# swaps, and stays until the outcome is known, so an undo needs no second prompt. Both sides talk
# through named events. CSR itself never runs with admin rights.

EVENTS = ("ready", "go", "swapped", "undo", "undone", "end")


class Events:
    def __init__(self, token, create):
        import ctypes
        self.k = k = ctypes.WinDLL("kernel32", use_last_error=True)
        k.CreateEventW.restype = k.OpenEventW.restype = ctypes.c_void_p
        k.CreateEventW.argtypes = [ctypes.c_void_p, ctypes.c_int, ctypes.c_int, ctypes.c_wchar_p]
        k.OpenEventW.argtypes = [ctypes.c_uint32, ctypes.c_int, ctypes.c_wchar_p]
        k.SetEvent.argtypes = k.CloseHandle.argtypes = [ctypes.c_void_p]
        k.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
        self.h = {}
        for n in EVENTS:
            name = f"Local\\CSR-update-{token}-{n}"
            h = k.CreateEventW(None, 1, 0, name) if create else k.OpenEventW(0x100002, 0, name)
            if not h:
                self.close()
                raise OSError(f"event {n}")
            self.h[n] = h

    def set(self, n):
        self.k.SetEvent(self.h[n])

    def is_set(self, n):
        return self.k.WaitForSingleObject(self.h[n], 0) == 0

    def wait(self, names, seconds, alive=lambda: True):
        """The first of `names` that is set, None after `seconds` or when alive() turns false."""
        end = time.monotonic() + seconds
        while True:
            for n in names:
                if self.is_set(n):
                    return n
            if time.monotonic() > end or not alive():
                return next((n for n in names if self.is_set(n)), None)
            time.sleep(.1)

    def close(self):
        for h in self.h.values():
            self.k.CloseHandle(h)
        self.h = {}


def apply_update(exe, staged, sha, token):
    """The helper with admin rights. Returns its exit code."""
    if not (re.fullmatch(r"[0-9a-f]{64}", sha or "") and re.fullmatch(r"[0-9a-f]{32}", token or "")
            and os.path.isabs(staged) and os.path.isfile(staged)):
        return 2
    sw = Swap(exe)
    ev = Events(token, create=False)
    try:
        try:
            sw.place(staged, sha)
        except UpdateError:
            return 3
        ev.set("ready")
        if ev.wait(("go", "end"), 180) != "go":
            _remove(sw.new)
            return 4
        sw.forward()
        ev.set("swapped")
        if ev.wait(("undo", "end"), HEALTH_S + 120) == "undo":
            sw.back()
            ev.set("undone")
        return 0
    except OSError:
        return 5
    finally:
        ev.close()


def run_elevated(exe, args):
    """Start `exe` through Windows' admin prompt. Returns the process handle. UpdateError
    "declined" when the user says no."""
    import ctypes
    from ctypes import wintypes as wt

    class Info(ctypes.Structure):
        _fields_ = [("cbSize", wt.DWORD), ("fMask", wt.ULONG), ("hwnd", wt.HWND), ("lpVerb", wt.LPCWSTR),
                    ("lpFile", wt.LPCWSTR), ("lpParameters", wt.LPCWSTR), ("lpDirectory", wt.LPCWSTR),
                    ("nShow", ctypes.c_int), ("hInstApp", wt.HINSTANCE), ("lpIDList", ctypes.c_void_p),
                    ("lpClass", wt.LPCWSTR), ("hkeyClass", wt.HKEY), ("dwHotKey", wt.DWORD),
                    ("hIcon", wt.HANDLE), ("hProcess", wt.HANDLE)]
    i = Info(cbSize=ctypes.sizeof(Info), fMask=0x40 | 0x400, lpVerb="runas", lpFile=exe,
             lpParameters=subprocess.list2cmdline(args), lpDirectory=os.path.dirname(exe), nShow=0)
    sh = ctypes.WinDLL("shell32", use_last_error=True)
    os.environ["PYINSTALLER_RESET_ENVIRONMENT"] = "1"
    try:
        if not sh.ShellExecuteExW(ctypes.byref(i)):
            code = ctypes.get_last_error()
            raise UpdateError("declined" if code == 1223 else "blocked", str(code))
    finally:
        os.environ.pop("PYINSTALLER_RESET_ENVIRONMENT", None)
    return i.hProcess


def handle_alive(h):
    import ctypes
    k = ctypes.WinDLL("kernel32")
    k.WaitForSingleObject.argtypes = [ctypes.c_void_p, ctypes.c_uint32]
    return k.WaitForSingleObject(h, 0) != 0


# --- the updater ---------------------------------------------------------------------------

class Updater:
    """One per CSR. `host` gives it the rest of CSR:

    config() and save_config(**kv), blocked() -> "game", "recording", "scan" or None,
    last_page() -> when a CSR page last asked for something, close_down() stops everything but the
    process, command() -> how to start CSR again, port and base_port, log(text), leave(code)."""

    def __init__(self, host, version, data_dir, exe=None, now=time.time):
        self.host, self.version, self.data, self.exe, self.now = host, version, data_dir, exe, now
        self.dir = os.path.join(data_dir, "update")
        self.cache = os.path.join(data_dir, "sc_updates.json")
        self.result_file = os.path.join(self.dir, "result.json")
        self.last_file = os.path.join(self.dir, "last.json")         # which versions the last update went over, for What's New
        self.releases, self.checked, self.check_error = None, 0.0, False
        self.asked, self.asking = None, threading.Lock()     # when GitHub was asked last, one question at a time
        self.by_hand = False                 # checks are off, but the player looked: what was found can be installed
        self.started = False                 # this run has checked once
        self.failed, self.wait = 0.0, 0      # when a check last failed, and how long to leave GitHub alone after it
        self.p_failed, self.p_wait = 0.0, 0  # the same for the price file
        self.p_error = None                  # why Update Now got no prices, "offline" or "damaged". Stays until they are right again
        self.p_at = 0.0                      # when that was
        self.lock = threading.RLock()
        self.cancel_flag = threading.Event()
        self.thread = None
        self.last_blocked = now() - QUIET_S + 120       # a fresh start waits 2 minutes, not 10
        self.st = {"phase": "idle", "error": None, "got": 0, "speed": 0, "waiting": None, "target": None}
        self.result = self._load_result()
        self._load_cache()
        self._tidy()
        if self.settings().get("queued") and self.mode() != "off":
            self.st["phase"] = "queued"

    # -- settings --
    def settings(self):
        s = self.host.config().get("updates")
        return s if isinstance(s, dict) else {}

    def mode(self):
        if self.host.config().get("check_updates") is False:
            return "off"
        m = self.settings().get("mode")
        return m if m in MODES else "ask"

    def betas(self):
        b = self.settings().get("betas")
        return b if isinstance(b, bool) else is_beta(self.version)

    def _save(self, **kv):
        s = {k: v for k, v in dict(self.settings(), **kv).items() if v is not None}
        extra = {"check_updates": s["mode"] != "off"} if "mode" in kv else {}
        return self.host.save_config(updates=s, **extra) is not None

    def set_settings(self, req):
        """Takes {"mode", "betas"}. False for anything else or when it can't be saved."""
        if not isinstance(req, dict) or not req or set(req) - {"mode", "betas"}:
            return False
        if ("mode" in req and req["mode"] not in MODES) or ("betas" in req and not isinstance(req["betas"], bool)):
            return False
        with self.lock:
            if not self._save(**req):
                return False
            if "mode" in req:
                self.by_hand = False
            if req.get("mode") == "off":
                self.cancel()
            if self.st["phase"] in ("queued", "ready", "failed") and (
                    req.get("mode") == "off" or self._changed_target()):
                self._phase("idle")
        return True

    # -- the release list --
    def _load_cache(self):
        try:
            with open(self.cache, encoding="utf-8") as fh:
                d = json.load(fh)
            if isinstance(d, dict) and isinstance(d.get("releases"), list):
                self.checked, self.releases = float(d.get("t") or 0), d["releases"]
                if any(isinstance(r, dict) and not {"asset", "prices"} <= set(r) for r in self.releases):
                    self.checked = 0.0             # written by a CSR that kept less
        except (OSError, ValueError, TypeError):
            pass

    def check(self, force=False):
        """Refresh the list when it's older than CHECK_S, at the start than START_S. The last good one stays on any failure."""
        if (self.mode() == "off" or os.environ.get("CSR_NO_UPDATE_CHECK")) and not force:      # the variable is for test copies
            return False
        if not force and 0 <= self.now() - self.checked < (CHECK_S if self.started else START_S):
            self.started = True
            return True
        if not force and 0 <= self.now() - self.failed < self.wait:
            return False
        with self.asking:
            if force and self._asked_since(GAP_S):
                return not self.check_error
            return self._ask()

    def check_now(self):
        """The button: also while checks are off, they stay off."""
        self.by_hand = True
        return self.check(force=True)

    def _asked_since(self, seconds):
        return self.asked is not None and 0 <= self.now() - self.asked < seconds

    def _unasked(self, e):
        """No connection: GitHub never heard it, the next click may ask at once."""
        if not getattr(e, "code", 0):
            self.asked = None

    def _ask(self):
        self.asked = self.now()
        try:
            rel = fetch_releases()
        except Exception as e:
            self._unasked(e)
            self.check_error, self.failed, self.wait = True, self.now(), min(CHECK_S, max(RETRY_S, self.wait * 2))
            try:                                    # over the limit: GitHub says when it counts from zero again
                h = e.headers if getattr(e, "code", 0) in (403, 429) else {}
                if h.get("X-RateLimit-Remaining") == "0":
                    self.wait = min(CHECK_S, max(RETRY_S, int(h.get("X-RateLimit-Reset")) - time.time() + 5))
            except (AttributeError, TypeError, ValueError):
                pass
            self.host.log(f"update check failed: {e}")
            return False
        if self.thread and self.thread.is_alive():      # an update began meanwhile, the page stays with its version
            return True
        return self._took(rel)

    def _took(self, rel):
        self.releases, self.checked, self.check_error, self.wait = rel, self.now(), False, 0
        self.started = True
        try:
            with open(self.cache + ".tmp", "w", encoding="utf-8") as fh:
                json.dump({"t": self.checked, "releases": rel}, fh)
            os.replace(self.cache + ".tmp", self.cache)
        except OSError:
            pass
        if self.st["phase"] == "failed" and self._changed_target():     # what failed was another version
            self._phase("idle")
        return True

    def _freshen(self):
        """Update was pressed: is there a newer one by now? No answer in a second, or none at all, changes nothing."""
        if (self.target() is None or os.environ.get("CSR_NO_UPDATE_CHECK") or self.st["phase"] == "ready"
                or 0 <= self.now() - self.checked < FRESH_S or 0 <= self.now() - self.failed < self.wait
                or self.thread and self.thread.is_alive() or not self.asking.acquire(timeout=FRESH_WAIT_S)):
            return
        try:
            if self._asked_since(FRESH_S):              # a second click waited for the first
                return
            got, self.asked = [], self.now()

            def ask():
                try:
                    got.append(fetch_releases())
                except Exception as e:
                    self._unasked(e)
            t = threading.Thread(target=ask, name="update-fresh", daemon=True)
            t.start()
            t.join(FRESH_WAIT_S)
            if got:
                self._took(got[0])
        finally:
            self.asking.release()

    def prices(self, store, force=False):
        """Loads newer shop prices into `store` (sc_prices.Prices). The list of releases says whether there are any, so nothing is asked for
        here but the file itself. "new", "same" or "failed". force: the player clicked, the list is asked for again first."""
        if force:
            if not 0 <= self.now() - self.checked < 60 and not self.check(force=True):
                self.p_error, self.p_at = "offline", self.now()
                return "failed"
        elif self.mode() == "off" or os.environ.get("CSR_NO_UPDATE_CHECK") or 0 <= self.now() - self.p_failed < self.p_wait:
            return "same"
        a = prices_asset(self.releases)
        if not store.wanted(a, force):
            if self.checked > self.p_at and not store.wanted(a, True):      # a list from before the failure proves nothing
                self.p_error = None
            return "same"
        try:
            got = store.take(fetch_small(a), a)
        except Exception as e:
            self.p_failed, self.p_wait = self.now(), min(CHECK_S, max(RETRY_S, self.p_wait * 2))
            self.host.log(f"shop prices not loaded: {e}")
            if force or self.p_error:
                self.p_error, self.p_at = "offline" if isinstance(e, OSError) else "damaged", self.now()
            return "failed"
        self.p_wait, self.p_error = 0, None
        return "new" if got == "new" else "same"

    def target(self):
        """The release to offer, None when up to date, or when updates are off and nobody looked by hand."""
        return None if self.mode() == "off" and not self.by_hand else pick_target(self.releases, self.version, self.betas())

    def _changed_target(self):
        t = self.target()
        return (t and _entry(t)["version"]) != self.st["target"]

    # -- what the page sees --
    def state(self):
        info = update_info(self.releases, self.version)
        with self.lock:
            st, res = dict(self.st), self.result
        t = self.target()
        out = {"current": self.version, "mode": self.mode(), "betas": self.betas(), "off": self.mode() == "off",
               "checked": self.checked or None, "check_error": self.check_error, "stable": info["stable"],
               "beta": info["beta"], "target": None, "phase": st["phase"], "error": st["error"], "got": st["got"],
               "speed": st["speed"], "waiting": st["waiting"], "game": self.host.blocked() in ("game", "recording"),
               "result": res}
        if t:
            a = t.get("asset")
            e = _entry(t)
            out["target"] = dict(e, beta=bool(t.get("prerelease")), size=a["size"] if a else None,
                                 can=bool(a and self.exe),
                                 count=len(notes_between(self.releases, self.version, e["version"])),
                                 admin=bool(self.exe) and not self._writable())
        return out

    _can_write = None

    def _writable(self):
        if self._can_write is None:
            self._can_write = Swap(self.exe).writable()
        return self._can_write

    def news(self):
        """What came with the version that runs, also later: every version the last update went over, else this one alone."""
        old = None
        try:
            with open(self.last_file, encoding="utf-8") as fh:
                r = json.load(fh)
            old = str(r["from"]) if r["to"] == self.version else None
        except (OSError, ValueError, KeyError, TypeError):
            pass
        got = notes_between(self.releases, old, self.version) if old else []
        mine = version_key(self.version)
        return got or [dict(_entry(r), notes=parse_notes(r.get("body"))) for r in self.releases or []
                       if isinstance(r, dict) and mine and version_key(r.get("tag")) == mine and not r.get("draft")]

    def history(self):
        """What's New, from the list that is there already. It asks GitHub for nothing."""
        t = self.target()
        return history(self.releases, self.version, _entry(t)["version"] if t else None, {n["version"] for n in self.news()})

    def _phase(self, phase, **kw):
        with self.lock:
            self.st.update({"phase": phase, "error": None, "waiting": None, "speed": 0}, **kw)

    # -- result of the last update, kept over the restart --
    def _load_result(self):
        try:
            with open(self.result_file, encoding="utf-8") as fh:
                r = json.load(fh)
            if r["to"] == self.version:
                return {"ok": True, "from": str(r["from"]), "to": r["to"], "auto": bool(r.get("auto")),
                        "told": bool(r.get("told"))}
            if r["from"] == self.version and r.get("error"):
                return {"ok": False, "from": r["from"], "to": str(r["to"]), "error": r["error"], "told": True}
        except (OSError, ValueError, KeyError, TypeError):
            pass
        return None

    def _write_result(self, **r):
        os.makedirs(self.dir, exist_ok=True)
        with open(self.result_file + ".tmp", "w", encoding="utf-8") as fh:
            json.dump(r, fh)
        _retry(os.replace, self.result_file + ".tmp", self.result_file)

    def take_news(self):
        """Once after an Automatic update: the version for the Windows notification."""
        r = self.result
        if r and r["ok"] and r["auto"] and not r["told"]:
            r["told"] = True
            try:
                self._write_result(**r)
            except OSError:
                pass
            return r["to"]
        return None

    def seen(self):
        """The page showed the result. It doesn't come up again."""
        with self.lock:
            r, self.result = self.result, None
            if r and r.get("ok"):
                try:
                    with open(self.last_file + ".tmp", "w", encoding="utf-8") as fh:
                        json.dump({"from": r["from"], "to": r["to"]}, fh)
                    os.replace(self.last_file + ".tmp", self.last_file)
                except OSError:
                    pass
            _remove(self.result_file)

    def _tidy(self):
        """Leftovers beside the exe and downloads that are no longer newer."""
        if self.exe:
            sw = Swap(self.exe)
            _remove(sw.new, sw.failed)
        try:
            for f in os.listdir(self.dir):
                m = re.match(r"^CSR-(.+)\.(part|exe)$", f)
                k = version_key(m[1]) if m else None
                if k and k <= version_key(self.version):
                    _remove(os.path.join(self.dir, f))
        except OSError:
            pass

    # -- buttons --
    def start(self, auto=False):
        """Update, Try Again or Restart Now. False when there is nothing to start."""
        if not auto:
            self._freshen()
        with self.lock:
            if self.thread and self.thread.is_alive():
                return False
            t = self.target()
            if not t or not t.get("asset") or not self.exe:
                return False
            v = _entry(t)["version"]
            if not auto:
                self.seen()
            if not auto and self.host.blocked() in ("game", "recording"):
                self._save(queued=True)
                self._phase("queued", target=v)
                return True
            self.cancel_flag.clear()
            self._phase("download", target=v, got=0)
            self.thread = threading.Thread(target=self._run, args=(t, auto), name="update", daemon=True)
            self.thread.start()
            return True

    def cancel(self):
        """Stops until the install begins. What is downloaded stays."""
        with self.lock:
            if self.st["phase"] in ("install", "restart"):
                return False
            self.cancel_flag.set()
            self._save(queued=None)
            if not (self.thread and self.thread.is_alive()):
                self._phase("idle")
            return True

    # -- the background tick, about every 30 s --
    def tick(self):
        now = self.now()
        if self.host.blocked() in ("game", "recording"):
            self.last_blocked = now
        if self.thread and self.thread.is_alive():
            return
        self.check()
        t, ph = self.target(), self.st["phase"]
        if ph == "ready" and self._changed_target():      # a newer one came out while this one waited
            self._phase("idle")
            ph = "idle"
        if not t or not t.get("asset") or not self.exe:
            return
        v = _entry(t)["version"]
        quiet = now - self.last_blocked >= QUIET_S
        if ph == "queued":
            if quiet:
                self.start()
        elif self.mode() == "auto" and v not in (self.settings().get("skip") or []):
            if ph == "idle" and quiet:
                self.start(auto=True)
            elif ph == "ready" and quiet and now - self.host.last_page() >= QUIET_S and self._writable():
                self.start(auto=True)

    # -- the work --
    def _tick_download(self, size):
        mem = {"t": time.monotonic(), "n": None, "chk": 0.0}

        def tick(n):
            if self.cancel_flag.is_set():
                raise Cancelled()
            t = time.monotonic()
            if t - mem["chk"] > 2:
                mem["chk"] = t
                if self.host.blocked() in ("game", "recording"):
                    raise UpdateError("game")
            with self.lock:
                self.st["got"] = n
                if mem["n"] is None:
                    mem["n"] = n
                elif t - mem["t"] >= 1:
                    s = (n - mem["n"]) / (t - mem["t"])
                    self.st["speed"] = int(s if not self.st["speed"] else self.st["speed"] * .6 + s * .4)
                    mem["t"], mem["n"] = t, n
        return tick

    def _gate(self):
        """Before the point of no return: no game, no recording, no scan."""
        while True:
            if self.cancel_flag.is_set():
                raise Cancelled()
            b = self.host.blocked()
            if b in ("game", "recording"):
                raise UpdateError("game")
            with self.lock:
                self.st["waiting"] = b
            if not b:
                return
            time.sleep(.5)

    def _run(self, t, auto):
        v, a = _entry(t)["version"], t["asset"]
        try:
            os.makedirs(self.dir, exist_ok=True)
            part, staged = os.path.join(self.dir, f"CSR-{v}.part"), os.path.join(self.dir, f"CSR-{v}.exe")
            if not os.path.isfile(staged):
                for f in os.listdir(self.dir):
                    if f.endswith((".part", ".exe")) and f != os.path.basename(part):
                        _remove(os.path.join(self.dir, f))
                download(a, part, self._tick_download(a["size"]))
                _retry(os.replace, part, staged)
            self._phase("verify", got=a["size"])
            if os.path.getsize(staged) != a["size"] or sha256_file(staged) != a["sha256"]:
                _remove(staged)
                raise UpdateError("damaged")
            if self.cancel_flag.is_set():
                raise Cancelled()
            run_self_test(staged, os.path.join(self.dir, "self-test.json"), v)
            if auto and (not self._writable() or self.now() - self.host.last_page() < QUIET_S):
                self._phase("ready")
                return
            self._gate()
            self._install(v, staged, a["sha256"], auto)
        except Cancelled:
            self._phase("idle")
        except UpdateError as e:
            self.host.log(f"update to {v} stopped: {e}")
            if e.code == "game":
                if not auto:
                    self._save(queued=True)
                self._phase("idle" if auto else "queued")
            else:
                self._fail(e.code, v, auto)
        except Exception as e:
            self.host.log(f"update to {v} stopped: {e!r}")
            self._fail("files", v, auto)

    def _fail(self, code, v, auto):
        if code in ("selftest", "blocked"):
            self._skip(v)
        self._save(queued=None)
        if auto and code == "offline":
            self._phase("idle")            # the next tick tries again
        else:
            self._phase("failed", error=code)

    def _skip(self, v):
        """Automatic leaves this version alone from now on."""
        self._save(skip=sorted(set((self.settings().get("skip") or [])[-20:]) | {v}))

    def _install(self, v, staged, sha, auto):
        sw, ev, h = Swap(self.exe), None, None
        self._save(queued=None)
        if self._writable():
            self._phase("install")
            sw.place(staged, sha)
        else:
            self._phase("prompt")
            token = secrets.token_hex(16)
            ev = Events(token, create=True)
            try:
                h = run_elevated(self.exe, ["--apply-update", staged, sha, token])
                if ev.wait(("ready",), PROMPT_S, lambda: handle_alive(h)) != "ready":
                    raise UpdateError("files", "helper ended")
                self._gate()
                with self.lock:
                    self._phase("install")
            except BaseException:
                ev.set("end")
                ev.close()
                raise
        try:
            backup_data(self.data)
            self._write_result(**{"from": self.version, "to": v, "auto": auto})
            self._phase("restart")
        except OSError:
            _remove(sw.new)
            if ev:
                ev.set("end")
            raise
        time.sleep(1.5)                    # the page picks up "restart" before the server goes away
        self._swap_and_watch(sw, ev, h, v)

    def _swap_and_watch(self, sw, ev, h, v):
        """From here on CSR is down. Ends the process on every path."""
        host, code = self.host, None
        try:
            host.close_down()
        except Exception as e:
            host.log(f"close down: {e!r}")
        swapped = False
        try:
            if ev:
                ev.set("go")
                if ev.wait(("swapped",), 60, lambda: handle_alive(h)) != "swapped":
                    raise UpdateError("files", "helper could not swap")
            else:
                sw.forward()
            swapped = True
            p = subprocess.Popen(host.command(), env=child_env())
            if wait_healthy(p, host.port, v, host.base_port):
                host.log(f"updated to {v}")
                if ev:
                    ev.set("end")
                return host.leave(0)
            code = "nostart"
            host.log(f"{v} did not answer, putting the old version back")
            subprocess.run(["taskkill", "/PID", str(p.pid), "/T", "/F"], capture_output=True, creationflags=NO_WINDOW)
            p.wait(10)
        except Exception as e:
            host.log(f"update to {v} failed: {e!r}")
            code = code or getattr(e, "code", None) or ("blocked" if swapped else "files")
        try:
            if swapped:
                if ev:
                    ev.set("undo")
                    if ev.wait(("undone",), 60, lambda: handle_alive(h)) != "undone":
                        host.log("the old version could not be put back")
                else:
                    sw.back()
                restore_data(self.data)
            else:
                _remove(sw.new)
                if ev:
                    ev.set("end")
            self._skip(v)
            self._write_result(**{"from": self.version, "to": v, "error": code})
        except Exception as e:
            host.log(f"undo: {e!r}")
        exe = self.exe if os.path.isfile(self.exe) else sw.prev
        subprocess.Popen([exe] + host.command()[1:], env=child_env())
        host.leave(0)
