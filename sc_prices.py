"""Shop prices without a new CSR: the newer of the file that came with CSR and the one loaded from CSR's GitHub.

The file is an asset called CSR-prices.json of any release of archelium/csr. sc_update.py finds it in the list of releases it asks for
anyway, with size and SHA-256, so an unchanged file is never loaded twice and no extra API call is made. The shops' sites are never asked.
What arrives counts as untrusted: parse() takes nothing but numbers in range and short plain names. On any failure the last good prices stay."""
import hashlib
import json
import os
import re
import threading
from datetime import date, timedelta

MAX_BYTES = 3 * 1000 * 1000
MAX_SHOPS, MAX_ITEMS, MAX_ROWS, MAX_PRICE = 5000, 20000, 1000, 10 ** 11
_CLASS = re.compile(r"[a-z0-9][a-z0-9_.\-]{0,119}")
_PATCH = re.compile(r"\d{1,3}\.\d{1,3}[0-9A-Za-z.\-]{0,40}")
_DATE = re.compile(r"\d{4}-\d\d-\d\d")


def _no(why):
    raise ValueError(why)


def _text(v, most, empty=False):
    return v if isinstance(v, str) and len(v) <= most and v.isprintable() and (empty or v.strip()) else _no("text")


def _int(v, low, high):
    return v if type(v) is int and low <= v <= high else _no("number")


def parse(raw, today=None):
    """The prices out of the file's bytes, only the fields CSR knows. ValueError when anything is off. A date ahead of time is refused, it
    would win over every later file."""
    if not isinstance(raw, bytes) or len(raw) > MAX_BYTES:
        _no("size")
    try:
        d = json.loads(raw.decode("utf-8"), parse_constant=_no, parse_float=_no)
    except RecursionError:
        _no("form")
    if not isinstance(d, dict) or not isinstance(d.get("shops"), list) or not isinstance(d.get("items"), dict):
        _no("form")
    day = d.get("date")
    if not isinstance(day, str) or not _DATE.fullmatch(day) or date.fromisoformat(day) > (today or date.today()) + timedelta(days=2):
        _no("date")
    patch = d.get("patch")
    if not isinstance(patch, str) or not _PATCH.fullmatch(patch):
        _no("patch")
    if not 0 < len(d["shops"]) <= MAX_SHOPS or not 0 < len(d["items"]) <= MAX_ITEMS:
        _no("count")
    shops = []
    for s in d["shops"]:
        if not isinstance(s, list) or len(s) != 3:
            _no("shop")
        shops.append([_text(s[0], 120), _text(s[1], 120, True), _text(s[2], 60, True)])
    items = {}
    for c, rows in d["items"].items():
        if not _CLASS.fullmatch(c) or not isinstance(rows, list) or not 0 < len(rows) <= MAX_ROWS:
            _no("item")
        out = []
        for r in rows:
            if not isinstance(r, list) or len(r) != 3:
                _no("price")
            out.append([_int(r[0], 0, len(shops) - 1), _int(r[1], 1, MAX_PRICE), None if r[2] is None else _int(r[2], 0, 36500)])
        items[c] = sorted(out, key=lambda r: (r[1], r[0]))
    return {"from": _text(d.get("from"), 40), "patch": patch, "date": day, "shops": shops, "items": items}


def _load(path):
    """(prices, sha) of a file, ({}, "") without a good one."""
    try:
        with open(path, "rb") as fh:
            raw = fh.read(MAX_BYTES + 1)
        return parse(raw), hashlib.sha256(raw).hexdigest()
    except (OSError, ValueError):
        return {}, ""


class Prices:
    """own: the file that came with CSR. setup() says where the loaded one is kept."""

    def __init__(self, own):
        self.lock, self.own, self.path, self.now = threading.RLock(), own, None, None

    def setup(self, folder):
        with self.lock:
            self.path, self.now = os.path.join(folder, "sc_prices.json") if folder else None, None

    def _both(self):
        """[own, loaded] as (prices, sha), read once."""
        with self.lock:
            if self.now is None:
                self.now = [_load(self.own), _load(self.path) if self.path else ({}, "")]
            return self.now

    def current(self):
        """(prices, sha) in use. The loaded file only wins with a later day, so a CSR with newer prices isn't held back by an old download."""
        own, got = self._both()
        return got if got[0] and got[0]["date"] > own[0].get("date", "") else own

    def state(self):
        """What the page needs to know: which prices, from when, for which patch."""
        d, sha = self.current()
        return {"date": d["date"], "patch": d["patch"], "rev": sha[:12]} if d else None

    def _mark(self, sha, why):
        """Remembers a file that isn't used ("old" or "bad"), with the day of CSR's own: after a change of version it counts again."""
        try:
            with open(self.path + ".seen", "w", encoding="utf-8") as fh:
                fh.write(f"{sha} {why} {self._both()[0][0].get('date', '')}")
        except OSError:
            pass

    def _marked(self, sha):
        try:
            with open(self.path + ".seen", encoding="utf-8") as fh:
                was, why, day = fh.read(200).split(" ")
        except (OSError, ValueError):
            return None
        return why if was == sha and day == self._both()[0][0].get("date", "") else None

    def wanted(self, asset, again=False):
        """True when the asset is a file CSR doesn't know yet. again: also one that was broken the last time."""
        if not asset or not self.path:
            return False
        own, got = self._both()
        if asset["sha256"] in (own[1], got[1]) or asset["day"] < own[0].get("date", ""):      # uploaded before CSR's own prices were read
            return False
        return self._marked(asset["sha256"]) in ((None, "bad") if again else (None,))

    def take(self, raw, asset):
        """Checks the bytes and keeps them. "new", or "old" when what CSR has is newer. ValueError for a broken file, nothing is changed then."""
        with self.lock:
            sha = hashlib.sha256(raw).hexdigest()
            if sha != asset["sha256"]:
                _no("checksum")
            try:
                d = parse(raw)
                own = self._both()[0][0]
                if own and 2 * len(d["items"]) < len(own["items"]):
                    _no("half of the items are gone")
            except ValueError:
                self._mark(sha, "bad")
                raise
            if d["date"] <= self.current()[0].get("date", ""):
                self._mark(sha, "old")
                return "old"
            tmp = self.path + ".tmp"
            with open(tmp, "wb") as fh:
                fh.write(raw)
                fh.flush()
                os.fsync(fh.fileno())
            os.replace(tmp, self.path)
            self.now = [self._both()[0], (d, sha)]
            return "new"
