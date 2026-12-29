"""3D models and pictures that are too big for CSR.exe, loaded from GitHub the first time they're needed.

They sit in a few pack files on a release of their own (tag models-N, no version number, the updater
skips it). sc_assets.json lists every piece: pack, place in the pack, size, SHA-256. One piece is
fetched with a Range request, checked and kept in CSR-data\\models. After that it's read from there.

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
RUN_MAX = 4 * 1000 * 1000        # Download All fetches neighbours together, up to this much
WAIT_S = 25                      # how long a page's request waits for a download
REST_S = 20                      # no new try this long after a failed one
LINK_S = 240                     # GitHub's signed address of a pack is good for a few minutes


#: a ship class with something after maker and model, armor and parts never lose their ending
SHIP = re.compile(r"(?!comp_|hand_|figure_)[a-z]{3,4}_[a-z0-9]+_[a-z0-9_]+$")
MAKERS = frozenset("aegs aopo anvl argo banu cnou crus drak espr gama grin krig misc mrai orig rsi tmbl vncl xian xnaa".split())


class Offline(Exception):
    """The piece exists and can't be fetched right now."""


class Store:
    def __init__(self, manifest, folder, opener=None, enabled=lambda: True, now=time.monotonic):
        self.m, self.dir, self.enabled, self.now = manifest or {}, folder, enabled, now
        self.open = opener or sc_update._open
        self.lock = threading.Lock()
        self.busy = {}                       # blob number -> Event while someone fetches it
        self.slots = threading.BoundedSemaphore(4)
        self.rest = 0.0
        self.links = {}
        self.all = {"running": False, "error": None}
        self.stop = threading.Event()
        self._have = None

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
            return b
        try:
            os.remove(self.path(n))
        except OSError:
            pass
        return None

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
    def _fetch(self, run):
        """Neighbouring pieces of one pack in one request: {number: bytes}, all of them saved."""
        blobs = self.m["blobs"]
        pack, first = blobs[run[0]][0], blobs[run[0]][1]
        size = blobs[run[-1]][1] + blobs[run[-1]][2] - first
        if not 0 < size <= MAX_BLOB:
            raise Offline()
        for last in (False, True):           # one hiccup is not offline: a second try with a fresh address
            try:
                data = self._range(pack, first, size)
                out = {n: data[blobs[n][1] - first:blobs[n][1] - first + blobs[n][2]] for n in run}
                if not all(self._ok(n, b) for n, b in out.items()):
                    raise ValueError("wrong content")
                break
            except (OSError, ValueError, http.client.HTTPException, sc_update.UpdateError) as e:
                self.links.pop(pack, None)
                why = f"{type(e).__name__} {getattr(e, 'code', None) or getattr(e, 'reason', None) or e}"[:160]
                print(f"[CSR] ! download from pack {pack} failed{' again' if last else ', trying again'}: {why}")
                if last:
                    self.rest = self.now() + REST_S
                    raise Offline(str(e))
        for n, b in out.items():
            self._save(n, b)
        return out

    def _range(self, pack, first, size):
        link, until = self.links.get(pack, (None, 0))
        url = link if self.now() < until else (
            f"{sc_update.DOWNLOAD_PREFIX}{self.m['tag']}/{self.m['packs'][pack]['file']}")
        with self.open(url, {"Range": f"bytes={first}-{first + size - 1}"}) as r:
            if r.status != 206 or not str(r.headers.get("Content-Range") or "").startswith(f"bytes {first}-"):
                raise ValueError("no partial answer")
            if url is not link:
                self.links[pack] = (r.geturl(), self.now() + LINK_S)
            parts, got = [], 0
            while got < size:
                b = r.read(min(256 * 1024, size - got))
                if not b:
                    raise ValueError("connection ended early")
                parts.append(b)
                got += len(b)
        return b"".join(parts)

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
        with self.lock:
            if self._have is not None:
                self._have.add(n)

    # --- everything at once
    def _on_disk(self):
        if self._have is None:
            have = set()
            for n, b in enumerate(self.m.get("blobs") or []):
                try:
                    if os.path.getsize(self.path(n)) == b[2]:
                        have.add(n)
                except OSError:
                    pass
            with self.lock:
                self._have = have
        with self.lock:
            return set(self._have)

    def state(self):
        """For the settings window: pieces and bytes here, pieces and bytes in all."""
        blobs, have = self.m.get("blobs") or [], self._on_disk()
        return {"have": len(have), "total": len(blobs), "bytes": sum(blobs[n][2] for n in have),
                "of": sum(b[2] for b in blobs), "on": bool(self.enabled()), **self.all}

    def runs(self):
        """What's missing, cut into requests of neighbours."""
        blobs, have, out = self.m.get("blobs") or [], self._on_disk(), []
        for n in sorted(set(range(len(blobs))) - have, key=lambda i: (blobs[i][0], blobs[i][1])):
            b, last = blobs[n], blobs[out[-1][-1]] if out else None
            if last and last[0] == b[0] and last[1] + last[2] == b[1] and b[1] + b[2] - blobs[out[-1][0]][1] <= RUN_MAX:
                out[-1].append(n)
            else:
                out.append([n])
        return out

    def start_all(self):
        with self.lock:
            if self.all["running"] or not self.enabled():
                return False
            self.all = {"running": True, "error": None}
            self.stop.clear()
        threading.Thread(target=self._all, name="models", daemon=True).start()
        return True

    def cancel_all(self):
        self.stop.set()
        return True

    def _all(self):
        err = None
        try:
            for run in self.runs():
                for left in (2, 1, 0):
                    if self.stop.is_set():
                        return
                    try:
                        with self.slots:
                            self._fetch(run)
                        break
                    except Offline:
                        if not left:
                            err = "offline"
                            return
                        self.stop.wait(3)
        finally:
            self.all = {"running": False, "error": err}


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
            names = os.listdir(sub)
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
