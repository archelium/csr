"""Settings > Downloads: what of the 3D models and pictures is on this PC, by kind, and what goes again.

The pieces belong to the two stores (sc_assets.py for Kestrel and the pictures, sc_show.py for the 3D models of the desktop), both keep
them in CSR-data\\models under their SHA-256. This file only counts, fetches and deletes pieces the two lists name.

Kinds. Every piece has one home, KINDS below. A kind needs its own models and pictures, and every texture its models use, also the
ones another kind brought along: ships, armor and weapons share many. sc_show_uses.json.gz says which model uses which texture
(tools/build_show_uses.py). "My Ships" is a choice out of the others: the 3D models, textures, factory paints and pictures of the ships
the player flew.

What is kept. "On purpose" are the kinds whose Download was clicked, and the ones that are complete. My Ships only when it was clicked.
A stopped download is not on purpose.
  Remove       takes a kind's own pieces and its textures. A piece stays when another kind on purpose needs it, or when a model that
               stays on this PC uses it.
  Size limit   takes what wasn't used for the longest time, on purpose last and only when nothing else is left. Nothing used or fetched
               in the last YOUNG_S. A download that can't fit is refused before it starts.
  Unused for   takes what wasn't used for so many days, never what is there on purpose.
The date of a file is its last use, written at most once a day. No limit and no days is what everybody starts with."""
import collections
import gzip
import json
import os
import shutil
import sys
import threading
import time

import sc_assets

FILE = "sc_show_uses.json.gz"
KINDS = ("ships", "armor", "fps", "guns", "pictures", "kestrel")
MINE = "mine"
LIMITS = (None, 500, 1000, 2000, 3000)           # MB
DAYS = (None, 30, 90, 180)
FLOW_S = 12                      # the speed is the mean of this long
YOUNG_S = 600
SPARE = .95                                      # the limit takes a bit more than it has to, or every piece would start it again
MB = 1000 * 1000
MODELS = {"ship": "ships", "armor": "armor", "gun": "guns"}
TEXTURES = (("armor-", "armor"), ("hand-", "fps"), ("parts-", "guns"),
            ("textures-i", "fps"), ("textures-k", "fps"), ("textures-l", "fps"))      # by the name of the pack, the rest are the ships'. i, k and l: muzzle flashes, heat and smoke


def uses():
    try:
        with gzip.open(os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__))), FILE), "rt", encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def settings(saved):
    """The saved choices, checked: {limit, days, pause, kept}."""
    s = saved if isinstance(saved, dict) else {}
    kept = s.get("kept") if isinstance(s.get("kept"), list) else []
    pick = lambda v, of: v if type(v) is int and v in of else None
    return {"limit": pick(s.get("limit"), LIMITS), "days": pick(s.get("days"), DAYS), "pause": s.get("pause") is not False,
            "kept": [k for k in KINDS + (MINE,) if k in kept]}


class Library:
    """load() gives the saved choices, save(dict) keeps them. running(): the game is on. ships(): classes the player flew."""

    def __init__(self, pics, show, folder, load=dict, save=lambda s: True, running=lambda: False, ships=list, use=None, now=time.time):
        self.stores, self.dir, self.load, self.save = (pics, show), folder, load, save
        self.running, self.ships, self.use, self.now = running, ships, use, now
        self.lock = threading.RLock()
        self.deleting = threading.Lock()             # one removal at a time
        self.wake = threading.Event()                # for the download thread
        self.over = threading.Event()                # for the housekeeper
        self.have = None                             # {number} on this PC
        self.total = self.gen = 0
        self.scanned = 0.0
        self.young = {}                              # sha256 -> last used or fetched while CSR runs
        self.queue, self.thread, self.error, self.paused = [], None, None, False
        self.batch = []                              # what was asked for since the queue was last empty: the bar for all of it
        self.broke = None                            # the kind an error ended, its bar stays with Try Again
        self.began = 0.0
        self.at, self.brought, self.flow = None, 0, collections.deque()     # (store, pack, first byte) under way, bytes since the start, (when, bytes)
        self._made, self._sums = None, (None, None)
        for st in self.stores:
            st.saved = lambda n, st=st: self._saved(st, n)
            st.used = lambda n, st=st: self._used(st, n)

    # --- what there is
    @property
    def x(self):
        """The index of all pieces, made when it is needed first."""
        with self.lock:
            if self._made is None:
                self._made = self._index()
            return self._made

    def _index(self):
        x = {"at": {}, "sha": [], "size": [], "src": [], "home": [], "tex": {}}
        at, home, tex = x["at"], {}, set()
        pics, show = self.stores
        for st in self.stores:
            for n, b in enumerate(st.m.get("blobs") or []):
                if b[3] not in at:
                    at[b[3]] = len(x["sha"])
                    x["sha"].append(b[3])
                    x["size"].append(b[2])
                    x["src"].append((st, n))
        num = lambda st, n: at[st.m["blobs"][n][3]]
        for name, rows in (pics.m.get("items") or {}).items():
            for n in rows.values():
                home[num(pics, n)] = "kestrel" if name in ("mesh", "motion") else "pictures"
        for name, rows in (show.m.get("items") or {}).items():
            for n in rows.values():
                pack = show.m["blobs"][n][0]
                if name == "tex":
                    kind = next((k for p, k in TEXTURES if pack.startswith(p)), "ships")
                    tex.add(num(show, n))
                elif name == "hand":
                    kind = "guns" if pack == "parts" else "fps"
                elif name == "act":
                    kind = "fps"
                else:
                    kind = MODELS.get(name, "pictures")
                home.setdefault(num(show, n), kind)
        u = (uses() if self.use is None else self.use) or {}
        keys = show.m.get("items", {}).get("tex") or {}
        names = [num(show, keys[t]) if t in keys else None for t in u.get("tex") or []]
        pick = lambda L: frozenset(names[i] for i in L if names[i] is not None)
        short = {sha[:16]: i for sha, i in at.items()}
        x["tex"] = {short[s]: pick(L) for s, L in (u.get("of") or {}).items() if s in short}
        x["look"] = {short[s]: {t: pick(L) for t, L in tags.items()} for s, tags in (u.get("look") or {}).items() if s in short}
        x["home"] = [home.get(i, "pictures") for i in range(len(x["sha"]))]
        x["own"] = {k: frozenset(i for i, h in enumerate(x["home"]) if h == k and i not in tex) for k in KINDS}
        x["need"] = {k: x["own"][k].union(*(x["tex"].get(i, ()) for i in x["own"][k])) for k in KINDS}
        x["loose"] = {k: frozenset(i for i in tex if x["home"][i] == k) for k in KINDS}
        for k in KINDS:                              # a texture whose own kind doesn't use it counts where it is used
            lost = x["loose"][k] - x["need"][k]
            for other in KINDS:
                move = lost & x["need"][other]
                if move:
                    x["loose"][other], x["loose"][k], lost = x["loose"][other] | move, x["loose"][k] - move, lost - move
        x["homes"] = {k: x["own"][k] | x["loose"][k] for k in KINDS}
        x["textures"] = frozenset(tex)
        return x

    def bytes(self, ids):
        size = self.x["size"]
        return sum(size[i] for i in ids)

    def mine(self):
        """(number of ships, the pieces they need, their models)"""
        pics, show = self.stores
        seen, need, models, x = set(), set(), set(), self.x
        num = lambda st, n: x["at"][st.m["blobs"][n][3]]
        for cls in self.ships() or ():
            cls = str(cls or "").lower()
            if not cls or cls in seen:
                continue
            seen.add(cls)
            for name in ("ship-480", "ship-1600"):
                n = pics.find(name, cls)
                if n is not None:
                    need.add(num(pics, n))
            s = show.ship(cls)
            if s:
                i = num(show, show.find("ship", cls))
                looks = x["look"].get(i) or {}
                models.add(i)
                need |= {i} | set(next(iter(looks.values()), ())) | set(looks.get(s["look"]) or ())
                for size in ("480", "960"):
                    n = show.find(f"paint-{size}", f"{s['ship']}~{s['look']}")
                    if n is not None:
                        need.add(num(show, n))
        return len(seen), frozenset(need), frozenset(models)

    # --- what is here
    def _saved(self, st, n):
        sha, limit = st.m["blobs"][n][3], self.limit()
        with self.lock:
            self.gen += 1
            self.young[sha] = self.now()
            i = None if self.have is None else self.x["at"][sha]
            if i is not None and i not in self.have:
                self.have.add(i)
                self.total += self.x["size"][i]
            if limit and (self.have is None or self.total > limit):
                self.over.set()

    def _used(self, st, n):
        with self.lock:
            self.young[st.m["blobs"][n][3]] = self.now()

    def limit(self):
        return (settings(self.load())["limit"] or 0) * MB

    def scan(self, dates=False):
        """Reads the folder: {number: last used}. What came or went meanwhile is not lost, the folder is read again then."""
        x = self.x
        for last in (False, False, True):
            with self.lock:
                gen = self.gen
            got = {x["at"][s]: t for s, (z, t) in sc_assets.listing(self.dir).items() if s in x["at"] and x["size"][x["at"][s]] == z}
            with self.lock:
                if self.gen == gen or last:
                    if self.have != set(got):
                        self.gen += 1
                    self.have, self.total, self.scanned = set(got), self.bytes(got), time.monotonic()
                    break
        if dates:
            with self.lock:
                now = self.now()
                self.young = {s: t for s, t in self.young.items() if now - t < YOUNG_S}
                return {i: max(t, self.young.get(x["sha"][i], 0)) for i, t in got.items()}
        return None

    def here(self):
        with self.lock:
            if self.have is None:
                self.scan()
            return frozenset(self.have)

    def count(self, have, mine):
        """What the page shows, by kind: {kind: pieces that count for it}, textures only with a model of the kind that uses them."""
        x = self.x
        used = {k: frozenset().union(*(x["tex"].get(i, ()) for i in x["own"][k] & have)) for k in KINDS}
        used_all = frozenset().union(*used.values())
        out = {k: ((x["own"][k] | used[k]) & have) | ((x["loose"][k] & have) - used_all) for k in KINDS}
        _, need, models = mine
        out[MINE] = need & have & (frozenset().union(models, *(x["tex"].get(i, ()) for i in models & have)) | (need - x["textures"]))
        return out

    def on_purpose(self, have, kept):
        x = self.x
        return [k for k in KINDS if k in kept or x["need"][k] and x["need"][k] <= have] + [MINE] * (MINE in kept)

    def leaving(self, kind, have, mine, kept, counts=None):
        """The pieces a Remove of this kind takes, see the rule at the top."""
        x = self.x
        if kind == "all":
            return frozenset(have)
        rows = (counts or self.count(have, mine))[kind]
        need = lambda k: mine[1] if k == MINE else x["need"][k]
        stay = frozenset().union(*(need(k) for k in self.on_purpose(have, kept) if k != kind))
        gone = {i for i in rows if i in x["tex"]} - stay
        rows = rows.union(*(x["tex"][i] & have for i in gone))
        return rows - stay - frozenset().union(*(x["tex"][i] for i in x["tex"] if i in have and i not in gone))

    # --- removing
    def _delete(self, ids):
        """{"files", "bytes", "in_use"}. What is being fetched or open right now stays."""
        out = {"files": 0, "bytes": 0, "in_use": 0}
        for i in ids:
            st, n = self.x["src"][i]
            with st.lock:
                got = None if n in st.busy else sc_assets.remove(self.dir, self.x["sha"][i])
            if got is None:
                out["in_use"] += 1
                continue
            with self.lock:
                self.gen += 1
                self.young.pop(self.x["sha"][i], None)
                if self.have is not None and i in self.have:
                    self.have.discard(i)
                    self.total -= self.x["size"][i]
            out["files"] += got > 0
            out["bytes"] += got
        return out

    def remove(self, kind):
        """kind: one of KINDS, "mine" or "all"."""
        if kind not in KINDS + (MINE, "all"):
            return None
        self.stop(kind)
        with self.lock:
            self.broke = None
        with self.deleting:
            self.scan()
            kept = settings(self.load())["kept"]
            ids = self.leaving(kind, self.here(), self.mine(), kept)
            self._keep([] if kind == "all" else [k for k in kept if k != kind])
            return self._delete(ids)

    def _keep(self, kept):
        self.change({"kept": kept})

    def change(self, new):
        """Saves some of the choices, the others stay."""
        with self.lock:
            s = dict(settings(self.load()), **new)
            return bool(self.save({k: v for k, v in s.items() if v not in (None, []) and not (k == "pause" and v)}))

    def too_much(self, limit, have, dates):
        """What the size limit takes now, longest unused first."""
        left = self.bytes(have)
        if not limit or left <= limit:
            return []
        s, now, x, out = settings(self.load()), self.now(), self.x, []
        need = lambda k: self.mine()[1] if k == MINE else x["need"][k]
        with self.lock:
            busy = set(self.queue)
        safe = frozenset().union(*(need(k) for k in {*self.on_purpose(have, s["kept"]), *busy}))
        for ids in (have - safe, have & safe):
            rest = len(ids)
            for i in sorted(ids, key=lambda i: dates.get(i, now)):
                if left <= limit * SPARE or now - dates.get(i, now) < YOUNG_S:
                    break
                out.append(i)
                left -= x["size"][i]
                rest -= 1
            if rest or left <= limit * SPARE:
                break
        return out

    def too_old(self, days, have, dates):
        if not days:
            return []
        now, x = self.now(), self.x
        mine, kept = self.mine()[1], self.on_purpose(have, settings(self.load())["kept"])
        safe = frozenset().union(*(mine if k == MINE else x["need"][k] for k in kept))
        return [i for i in have - safe if now - dates.get(i, now) > days * 86400]

    def set(self, new, sure=False):
        """New choices from the page. {"ok"}, or {"ask": bytes} when pieces would go now and nobody said yes yet."""
        if not isinstance(new, dict):
            return {"ok": False}
        good = {"limit": lambda v: v is None or type(v) is int and v in LIMITS, "days": lambda v: v is None or type(v) is int and v in DAYS,
                "pause": lambda v: isinstance(v, bool)}
        new = {k: v for k, v in new.items() if k in good}
        if not new or not all(good[k](v) for k, v in new.items()):
            return {"ok": False}
        with self.deleting:
            ids = []
            if new.get("limit") or new.get("days"):
                dates = self.scan(dates=True)
                have = self.here()
                old = self.too_old(new.get("days"), have, dates)
                ids = old + self.too_much((new.get("limit") or 0) * MB, have - set(old), dates)
            if ids and not sure:
                return {"ok": False, "ask": self.bytes(ids)}
            if not self.change(new):
                return {"ok": False}
            self.error = None
            self.wake.set()
            return dict(self._delete(ids), ok=True)

    def housekeep(self, old=True):
        """The size limit, and with old also the days."""
        s = settings(self.load())
        if not s["limit"] and not (old and s["days"]):
            return None
        with self.deleting:
            dates = self.scan(dates=True)
            have = self.here()
            gone = self.too_old(s["days"], have, dates) if old else []
            return self._delete(gone + self.too_much((s["limit"] or 0) * MB, have - set(gone), dates))

    def watch(self, say=lambda text: None):
        """The housekeeper's thread: when a piece went over the limit, every ten minutes, and once a day for the days."""
        day = 0.0
        while True:
            hit = self.over.wait(YOUNG_S)
            self.over.clear()
            old = time.monotonic() - day > 86400 or not day
            try:
                got = self.housekeep(old)
                if got and got["files"]:
                    say(f"{got['files']} downloaded files removed, {got['bytes'] / MB:.0f} MB")
            except Exception as e:
                say(f"! downloads: {e!r}")
            if old:
                day = time.monotonic()
            if hit:
                time.sleep(5)                        # not after every single piece

    # --- fetching
    def start(self, kind):
        """{"ok"}, or {"error": "limit" or "space", "need": bytes}: said before anything is fetched."""
        with self.lock:
            again = list(self.batch) if self.broke else []
        kinds = list(KINDS) if kind == "all" else again if kind == "again" else [kind]
        if kind not in KINDS + (MINE, "all", "again") or not kinds:
            return {"ok": False}
        x, s, mine = self.x, settings(self.load()), self.mine()[1]
        need = lambda k: mine if k == MINE else x["need"][k]
        have = self.here()
        with self.lock:
            line = {*self.queue, *kinds}
            full = frozenset().union(*(need(k) for k in line))
            keep = full.union(*(need(k) & have for k in self.on_purpose(have, s["kept"])))
            if s["limit"] and self.bytes(keep) > s["limit"] * MB:
                self.error = {"why": "limit", "need": self.bytes(keep)}
                return {"ok": False}
            if self.bytes(full - have) > self.space()[0]:
                self.error = {"why": "space", "need": self.bytes(full - have)}
                return {"ok": False}
            self.error = None
            if not self.queue:
                self.batch, self.began = [], time.monotonic()
            self.broke = None
            if self.thread is None:
                self.brought = 0
                self.flow.clear()
            self.queue += [k for k in kinds if k not in self.queue]
            self.batch += [k for k in kinds if k not in self.batch]
            self._keep([k for k in KINDS + (MINE,) if k in s["kept"] or k in kinds])
            if self.thread is None:
                self.thread = threading.Thread(target=self._work, name="models", daemon=True)
                self.thread.start()
        return {"ok": True}

    def stop(self, kind="all"):
        with self.lock:
            if self.broke and kind in ("all", self.broke):      # the × of a stopped one: nothing more to say
                self.broke = self.error = None
            out = [k for k in self.queue if kind in ("all", k)]
            self.queue, self.batch = [k for k in self.queue if k not in out], [k for k in self.batch if k not in out]
            if out:
                self._keep([k for k in settings(self.load())["kept"] if k not in out])
            self.wake.set()
        return True

    def _work(self):
        while True:
            with self.lock:
                kind = self.queue[0] if self.queue else None
                if kind is None:
                    self.thread = None
                    return
            try:
                err = self._bring(kind)
            except Exception as e:                   # the button has to come back whatever happens
                print(f"[CSR] ! downloads: {e!r}")
                err = "offline"
            with self.lock:
                self.paused = False
                if err == "missing":                 # the other kinds go on
                    self.error = {"why": err}
                    if kind in self.queue:
                        self.queue.remove(kind)
                elif err:
                    if self.queue:
                        self.broke, self.batch = self.queue[0], [k for k in self.batch if k in self.queue]
                    self.error, self.queue = {"why": err}, []
                elif kind in self.queue:
                    self.queue.remove(kind)

    def _bring(self, kind):
        off = lambda: self._tick() or kind not in self.queue
        x, have = self.x, self.here()
        want, gone = (self.mine()[1] if kind == MINE else x["need"][kind]) - have, set()
        for st in self.stores:
            for run in st.runs(x["src"][i][1] for i in want if x["src"][i][0] is st):
                ids = [x["at"][st.m["blobs"][n][3]] for n in run]
                pack = (id(st), st.m["blobs"][run[0]][0])
                if set(ids) <= self.here() or pack in gone:
                    continue
                for left in (2, 1, 0):
                    self._pause(off)
                    if off():
                        return None
                    first = st.m["blobs"][run[0]][1]
                    self.at = st, pack[1], first
                    try:
                        with st.slots:
                            st._fetch(run, off)
                        self.brought += st.m["blobs"][run[-1]][1] + st.m["blobs"][run[-1]][2] - first
                        break
                    except sc_assets.Stopped:
                        return None
                    except sc_assets.Missing:        # one pack isn't there: everything else still comes
                        gone.add(pack)
                        break
                    except sc_assets.Offline:
                        if not left:
                            return "offline"
                        self._rest(3)
                    finally:
                        self.at = None
                if pack not in gone and not set(ids) <= self.here():
                    return "space"                   # fetched and not kept: the disk is full or read-only
        return "missing" if gone else None

    def _pause(self, off):
        while not off() and settings(self.load())["pause"] and self.running():
            self.paused = True
            self.flow.clear()                        # the break is no slow download
            self._rest(3)
        self.paused = False

    def _rest(self, seconds):
        self.wake.wait(seconds)
        self.wake.clear()

    def _under_way(self):
        """Bytes of the request that runs now."""
        at = self.at
        return at[0].coming.get(at[1:], (0, 0))[0] if at else 0

    def _tick(self):
        t = time.monotonic()
        if not self.flow or t - self.flow[-1][0] >= .4:
            self.flow.append((t, self.brought + self._under_way()))
        while len(self.flow) > 2 and t - self.flow[1][0] > FLOW_S:
            self.flow.popleft()

    # --- for the page
    def progress(self, have, need, queue):
        """{"kind", "got", "of", "speed": bytes a second, "left": seconds, "kinds": {kind: {"got", "of", "left"}}} while something is fetched,
        broke: it ended with an error. got and of over everything asked for, a shared piece once. speed and left are None until they are known."""
        broke = None if queue else self.broke
        if broke:
            queue = [broke]
        if not queue:
            return None
        now, flow, more = time.monotonic(), list(self.flow), self._under_way()
        span = now - flow[0][0] if flow else 0
        speed = max(0, self.brought + more - flow[0][1]) / span if span >= 1.5 and not self.paused and not broke else None

        sure = speed and (span >= 8 or self.brought + more - flow[0][1] >= sc_assets.RUN_MAX)      # the first seconds would say hours

        def row(want, extra):
            of = self.bytes(want)
            got = min(of, self.bytes(want & have) + extra)
            return {"got": got, "of": of, "left": round((of - got) / speed) if sure else None}
        kinds = {k: row(need(k), more if k == queue[0] else 0) for k in queue}
        for k in queue[1:]:
            kinds[k]["left"] = None
        return dict(row(frozenset().union(*(need(k) for k in {*self.batch, *queue})), more), kind=queue[0], broke=bool(broke), age=round(now - self.began, 1), speed=speed and round(speed), kinds=kinds)

    def space(self):
        """(free bytes, drive)"""
        p = os.path.abspath(self.dir)
        while not os.path.isdir(p) and os.path.dirname(p) != p:
            p = os.path.dirname(p)
        try:
            return shutil.disk_usage(p).free, os.path.splitdrive(p)[0]
        except OSError:
            return float("inf"), ""

    def state(self):
        with self.lock:
            if self.have is None or not self.queue and time.monotonic() - self.scanned > 30:
                self.scan()
            have, gen, queue = frozenset(self.have), self.gen, list(self.queue)
        s, mine, x = settings(self.load()), self.mine(), self.x
        key = (gen, tuple(s["kept"]), mine[1])
        if self._sums[0] != key:
            counts, seen, bar, rows = self.count(have, mine), set(), {}, {}
            for k in KINDS + (MINE,):
                need = mine[1] if k == MINE else x["need"][k]
                rows[k] = {"have": self.bytes(counts[k]), "of": self.bytes(need), "full": bool(need) and need <= have,
                           "frees": self.bytes(self.leaving(k, have, mine, s["kept"], counts))}
            for k in KINDS:                          # in the bar every piece counts once, at home if its kind shows it
                bar[k] = counts[k] & x["homes"][k]
                seen |= bar[k]
            for k in KINDS:
                bar[k] = self.bytes(bar[k] | (counts[k] - seen))
                seen |= counts[k]
            self._sums = key, {"rows": rows, "bar": bar, "used": self.bytes(have), "of": self.bytes(frozenset().union(*x["need"].values())),
                               "full": all(rows[k]["full"] or not rows[k]["of"] for k in KINDS)}
        free, drive = self.space()
        return dict(self._sums[1], ships=mine[0], queue=queue, run=self.progress(have, lambda k: mine[1] if k == MINE else x["need"][k], queue), error=self.error, paused=self.paused, limit=s["limit"], days=s["days"],
                    pause=s["pause"], free=None if free == float("inf") else free, drive=drive)


_LIBRARY = None


def setup(*a, **k):
    global _LIBRARY
    _LIBRARY = Library(*a, **k)
    return _LIBRARY


def library():
    return _LIBRARY
