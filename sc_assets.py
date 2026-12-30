"""3D models and pictures that are too big for CSR.exe, loaded from GitHub the first time they're needed.

They sit in a few pack files on a release of their own (tag models-N, no version number, the updater
skips it). sc_assets.json lists every piece: pack, place in the pack, size, SHA-256. One piece is
fetched with a Range request, checked and kept in CSR-data\\models. After that it's read from there.
sc_downloads.py counts, limits and removes what is in that folder.

sc_assets.json: {"tag", "packs": {name: {"file", "size"}}, "items": {name: {key lower: n}},
                 "blobs": [[pack, offset, length, sha256], ...]}"""
import hashlib
import http.client
import json
import os
import re
import stat
import sys
import threading
import time
import urllib.error

import sc_update

FILE = "sc_assets.json"
MAX_BLOB = 40 * 1000 * 1000
RUN_MAX = 4 * 1000 * 1000        # a download of many fetches neighbours together, up to this much
WAIT_S = 25                      # how long a page's request waits for a download
TOUCH_S = 24 * 3600              # the date of a file says when it was last used, to the day
REST_S = 20                      # no new try this long after a failed one
LINK_S = 240                     # GitHub's signed address of a pack is good for a few minutes


#: a ship class with something after maker and model, armor and parts never lose their ending
SHIP = re.compile(r"(?!comp_|hand_|figure_)[a-z]{3,4}_[a-z0-9]+_[a-z0-9_]+$")
MAKERS = frozenset("aegs aopo anvl argo banu cnou crus drak espr gama grin krig misc mrai orig rsi tmbl vncl xian xnaa".split())


class Offline(Exception):
    """The piece exists and can't be fetched right now."""


class Missing(Offline):
    """GitHub answers, but this pack isn't there or isn't the right one. The others are not affected."""


class Stopped(Exception):
    """The download was stopped by its button."""


class Wrong(ValueError):
    """An answer, but not the bytes that were asked for."""


class Store:
    def __init__(self, manifest, folder, opener=None, enabled=lambda: True, now=time.monotonic):
        self.m, self.dir, self.enabled, self.now = manifest or {}, folder, enabled, now
        self.open = opener or sc_update._open
        self.lock = threading.Lock()
        self.busy = {}                       # blob number -> Event while someone fetches it
        self.slots = threading.BoundedSemaphore(4)
        self.rest = 0.0                      # no connection: nothing is asked for until then
        self.gone = {}                       # pack -> the same for this pack alone
        self.links = {}
        self.coming = {}                     # (pack, first byte) -> (bytes here, bytes in all) while it comes
        self.saved = self.used = lambda n: None      # sc_downloads.py listens here

    def wake(self):
        """Try Again was pressed: don't wait out the pauses."""
        self.rest = 0
        self.gone.clear()

    # --- looking up
    def find(self, name, key):
        """A piece's number. A ship variant without its own (..._Phoenix_Emerald) gets its base ship's."""
        have, key = self.m.get("items", {}).get(name) or {}, str(key or "").lower()
        if name in ("mesh", "motion") or name.startswith("ship-"):
            if key not in have and key + "_gs" in have:     # older logs: the Mk IV Aquila without its _GS
                key += "_gs"
            while key not in have and key.split("_")[0] in MAKERS and SHIP.match(key):
                key = key.rsplit("_", 1)[0]
        return have.get(key)

    def keys(self, name):
        return list(self.m.get("items", {}).get(name) or {})

    def path(self, n):
        sha = self.m["blobs"][n][3]
        return os.path.join(self.dir, sha[:2], sha + ".bin")

    def local(self, n):
        """The piece from disk, None when it's missing or damaged."""
        try:
            with open(self.path(n), "rb") as fh:
                b = fh.read()
        except OSError:
            return None
        if self._ok(n, b):
            self._touch(n)
            return b
        try:
            os.remove(self.path(n))
        except OSError:
            pass
        return None

    def _touch(self, n):
        self.used(n)
        try:
            if time.time() - os.stat(self.path(n)).st_mtime > TOUCH_S:
                os.utime(self.path(n))
        except OSError:
            pass

    def _ok(self, n, b):
        _, _, size, sha = self.m["blobs"][n]
        return len(b) == size and hashlib.sha256(b).hexdigest() == sha

    def get(self, name, key, wait=WAIT_S):
        """Bytes, or None when there is no such piece. Offline when it can't be had now."""
        n = self.find(name, key)
        if n is None:
            return None
        b = self.local(n)
        if b is not None:
            return b
        end = self.now() + wait
        while True:
            with self.lock:
                ev = self.busy.get(n)
                mine = ev is None
                if mine:
                    if not self.enabled() or self.now() < self.rest:
                        raise Offline()
                    if self.now() < self.gone.get(self.m["blobs"][n][0], 0):
                        raise Missing()
                    ev = self.busy[n] = threading.Event()
            if mine:
                try:
                    with self.slots:
                        return self._fetch([n])[n]
                finally:
                    with self.lock:
                        self.busy.pop(n, None)
                    ev.set()
            if not ev.wait(max(0, end - self.now())):
                raise Offline()
            b = self.local(n)
            if b is not None:
                return b

    # --- network
    def _fetch(self, run, stop=None):
        """Neighbouring pieces of one pack in one request: {number: bytes}, all of them saved. stop() ends it with Stopped."""
        blobs = self.m["blobs"]
        pack, first = blobs[run[0]][0], blobs[run[0]][1]
        size = blobs[run[-1]][1] + blobs[run[-1]][2] - first
        if not 0 < size <= MAX_BLOB:
            raise Offline()
        for last in (False, True):           # one hiccup is not offline: a second try with a fresh address
            try:
                data = self._range(pack, first, size, stop) if stop else self._range(pack, first, size)
                out = {n: data[blobs[n][1] - first:blobs[n][1] - first + blobs[n][2]] for n in run}
                if not all(self._ok(n, b) for n, b in out.items()):
                    raise Wrong("wrong content")
                break
            except (OSError, ValueError, http.client.HTTPException, sc_update.UpdateError) as e:
                self.links.pop(pack, None)
                why = f"{type(e).__name__} {getattr(e, 'code', None) or getattr(e, 'reason', None) or e}"[:160]
                print(f"[CSR] ! download from pack {pack} failed{' again' if last else ', trying again'}: {why}")
                if last:
                    code = getattr(e, "code", None)      # a number from GitHub, a word from sc_update
                    if isinstance(e, Wrong) or isinstance(code, int) and 400 <= code < 500 and code not in (408, 429):
                        self.gone[pack] = self.now() + REST_S
                        raise Missing(str(e))
                    self.rest = self.now() + REST_S
                    raise Offline(str(e))
        for n, b in out.items():
            self._save(n, b)
        return out

    def _range(self, pack, first, size, stop=None):
        link, until = self.links.get(pack, (None, 0))
        url = link if self.now() < until else (
            f"{sc_update.DOWNLOAD_PREFIX}{self.m['tag']}/{self.m['packs'][pack]['file']}")
        with self.open(url, {"Range": f"bytes={first}-{first + size - 1}"}) as r:
            if r.status != 206 or not str(r.headers.get("Content-Range") or "").startswith(f"bytes {first}-"):
                raise Wrong("no partial answer")
            if url is not link:
                self.links[pack] = (r.geturl(), self.now() + LINK_S)
            parts, got = [], 0
            try:
                while got < size:
                    self.coming[pack, first] = (got, size)
                    if stop and stop():
                        raise Stopped()
                    b = r.read(min(256 * 1024, size - got))
                    if not b:
                        raise ValueError("connection ended early")
                    parts.append(b)
                    got += len(b)
            finally:
                self.coming.pop((pack, first), None)
        return b"".join(parts)

    def far(self):
        """How much of what is being fetched right now is here, 0 to 1. None while nothing is."""
        c = list(self.coming.values())
        return round(sum(g for g, _s in c) / sum(s for _g, s in c), 3) if c else None

    def _save(self, n, b):
        p = self.path(n)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        tmp = "%s.%d.%d.tmp" % (p, os.getpid(), threading.get_ident())
        try:
            with open(tmp, "wb") as fh:
                fh.write(b)
            sc_update._retry(os.replace, tmp, p)
        except OSError:
            sc_update._remove(tmp)           # disk full or read-only: the piece still gets used
            return
        self.saved(n)

    # --- many at once
    def runs(self, want):
        """These pieces, cut into requests of neighbours."""
        blobs, out = self.m.get("blobs") or [], []
        for n in sorted(want, key=lambda i: (blobs[i][0], blobs[i][1])):
            b, last = blobs[n], blobs[out[-1][-1]] if out else None
            if last and last[0] == b[0] and last[1] + last[2] == b[1] and b[1] + b[2] - blobs[out[-1][0]][1] <= RUN_MAX:
                out[-1].append(n)
            else:
                out.append([n])
        return out


def linked(st):
    """A link or junction, from its lstat. Python 3.11 sees a junction as a plain folder."""
    return stat.S_ISLNK(st.st_mode) or bool(getattr(st, "st_file_attributes", 0) & 0x400)


def listing(folder):
    """{sha256: (size, last used)} of the pieces in the folder. Only names this store gives, links are left out."""
    out = {}
    for d in range(256):
        sub = os.path.join(folder, f"{d:02x}")
        try:
            if linked(os.lstat(sub)):
                continue
            with os.scandir(sub) as rows:
                for e in rows:
                    m = re.fullmatch(r"([0-9a-f]{64})\.bin", e.name)
                    if m and e.name[:2] == f"{d:02x}":
                        st = e.stat(follow_symlinks=False)
                        if stat.S_ISREG(st.st_mode) and not linked(st):
                            out[m[1]] = (st.st_size, st.st_mtime)
        except OSError:
            continue
    return out


def remove(folder, sha):
    """Deletes one piece: its bytes, 0 when it was gone already, None when it stays: in use, no plain file, or a name that is no
    SHA-256. Never through a link or junction."""
    if not re.fullmatch(r"[0-9a-f]{64}", str(sha)):
        return None
    sub = os.path.join(folder, sha[:2])
    p = os.path.join(sub, sha + ".bin")
    try:
        if linked(os.lstat(sub)):
            return None
        st = os.lstat(p)
        if not stat.S_ISREG(st.st_mode) or linked(st):
            return None
        os.remove(p)
    except FileNotFoundError:
        return 0
    except OSError:
        return None
    return st.st_size


def tidy(folder, manifests, now=None, age=24 * 3600):
    """Removes pieces of earlier versions: (files, bytes). Only files with a name this store gives (sha[:2]/sha.bin, and what a broken
    download left behind), only when no list names them and nobody touched them for a day. Nothing at all when a list is missing."""
    if not manifests or not all(m.get("blobs") for m in manifests):
        return 0, 0
    keep = {b[3] for m in manifests for b in m["blobs"]}
    old = (time.time() if now is None else now) - age
    count = size = 0
    for d in range(256):
        sub = os.path.join(folder, f"{d:02x}")
        try:
            names = [] if linked(os.lstat(sub)) else os.listdir(sub)
        except OSError:
            continue
        for name in names:
            m = re.fullmatch(r"([0-9a-f]{64})\.bin(\.\d+\.\d+\.tmp)?", name)
            if not m or name[:2] != f"{d:02x}" or not m[2] and m[1] in keep:
                continue
            p = os.path.join(sub, name)
            try:
                st = os.lstat(p)
                if not stat.S_ISREG(st.st_mode) or st.st_mtime > old:
                    continue
                os.remove(p)
            except OSError:
                continue
            count, size = count + 1, size + st.st_size
    return count, size


# --- the one CSR uses --------------------------------------------------------------------

_STORE = None


def _manifest():
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    try:
        with open(os.path.join(base, FILE), encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def mark(also=None):
    """Short mark of the files this version downloads, another one when any of them changed. also: the packs of another list."""
    packs = dict(_manifest().get("packs", {}), **(also or {}))
    return hashlib.sha256(json.dumps(packs, sort_keys=True).encode()).hexdigest()[:8]


def setup(folder, enabled=lambda: True):
    global _STORE
    _STORE = Store(_manifest(), folder, enabled=enabled)
    return _STORE


def store():
    return _STORE


def get(name, key):
    """Bytes, None or Offline, see Store.get. None before setup()."""
    return _STORE.get(name, key) if _STORE else None
