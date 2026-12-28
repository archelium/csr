"""The Trade Log: what you bought and sold at the commodity terminals. Data only, no page code and no network.

TradeLog reads one Game.log line by line and gives what sc_stats keeps per session as "trades":
  [[sec, "B" or "S", resource id, SCU, aUEC, place code, ship class, stamp], ...]
sec counts from the first line, stamp is the log's own time in UTC.
book() turns the sessions of one account into trades and what is left over.

What the logs show, 1,432 LIVE logs from Apr 2025 to Dec 2026, 83 buys and 16 sales:
- A line is a request. A refused one has an error line within 6 seconds, 10 of 10. A finished one has none.
- The price is the whole load, without the auto-load fee. A buy counts in hundredths of an SCU, a sale in SCU.
- The goods are named by an id only. The names come from sc_cargo.json.
- Most buys are materials and supplies nobody sells again. Only goods you sold are a trade."""
import json
import os
import re
from collections import defaultdict
from datetime import datetime, timedelta

MARKS = ("SendCommodity", "CommodityTransactionResponse", "<RequestLocationInventory>", "granted control token for '")
KIND_RE = re.compile(r"SendCommodity(Buy|Sell)Request> Sending")
GOODS_RE = re.compile(r"resourceGUID\[([0-9a-f-]{36})\]")
PRICE_RE = re.compile(r"\b(?:price|amount)\[([\d.]+)\]")
AMOUNT_RE = re.compile(r"\bquantity\[([\d.]+)( cSCU)?\]")
ERROR_RE = re.compile(r"Commodity Transaction Response Error .*?type\[(Buy|Sell)ing\]")
PLACE_RE = re.compile(r"requested inventory for Location\[([^\]]+)\]")
SHIP_RE = re.compile(r"granted control token for '([A-Z]{3,4}_[A-Za-z0-9_]+?)_\d{6,}'")
REFUSED_S = 10
MAX_SCU = 100_000           # a request the game refuses can carry a nonsense amount
KEEP_DAYS = 14              # goods sold later than this after a buy came from somewhere else
PIECES_S = 3600             # a load sold in pieces at one place is one trade


def _secs(a, b):
    try:
        return round((datetime.fromisoformat(b) - datetime.fromisoformat(a)).total_seconds())
    except (TypeError, ValueError):
        return None


class TradeLog:
    def __init__(self):
        self.rows, self.place, self.ship = [], None, None

    def feed(self, line, stamp):
        if "SendCommodity" in line:
            k, g = KIND_RE.search(line), GOODS_RE.search(line)
            p, q = PRICE_RE.search(line), AMOUNT_RE.search(line)
            if k and stamp and g and p and q:
                n = float(q.group(1)) / (100 if q.group(2) else 1)
                self.rows.append([None, k.group(1)[0], g.group(1), round(n, 2), round(float(p.group(1))), self.place, self.ship, stamp])
        elif "CommodityTransactionResponse" in line:
            m = ERROR_RE.search(line)
            if m and stamp:
                for i in range(len(self.rows) - 1, -1, -1):
                    r = self.rows[i]
                    if r[1] == m.group(1)[0]:
                        d = _secs(r[7], stamp)
                        if d is not None and 0 <= d <= REFUSED_S:
                            del self.rows[i]
                        break
        elif "<RequestLocationInventory>" in line:
            m = PLACE_RE.search(line)
            if m and not m.group(1).startswith("INVALID"):
                self.place = m.group(1)
        else:
            m = SHIP_RE.search(line)
            if m:
                self.ship = m.group(1)

    def result(self, first, sec):
        """sec(first, stamp) gives the seconds between two stamps, None for a bad one."""
        for r in self.rows:
            r[0] = sec(first, r[7])
        return [r for r in self.rows if r[0] is not None and 0 < r[3] <= MAX_SCU and r[4] > 0]


# ---- the goods by id ---------------------------------------------------------------------
_CARGO = None


def cargo(path=None):
    """sc_cargo.json, read once. Empty parts without the file."""
    global _CARGO
    if path is None and _CARGO is not None:
        return _CARGO
    try:
        with open(path or os.path.join(os.path.dirname(os.path.abspath(__file__)), "sc_cargo.json"), encoding="utf-8") as fh:
            d = json.load(fh)
    except (OSError, ValueError):
        d = {}
    d = {k: d.get(k) if isinstance(d.get(k), dict) else {} for k in ("goods", "holds", "boxes")}
    if path is None:
        _CARGO = d
    return d


# ---- buys matched with sales ---------------------------------------------------------------
def lot_id(row):
    """What a mark on a buy goes by. The log's own time, so it is the same on every PC."""
    return f"{row[7]}|{row[2][:8]}|{row[4]}"


def book(sessions, keep_days=KEEP_DAYS):
    """{"trades": [...], "left": [...], "found": [...]}, newest first.
    trades: {g, q, cost, got, at, secs, frm, to, ship, patch}   a sale and the buys it came from
    left:   {id, g, q, cost, at, frm, ship, patch, traded}      bought and not sold. traded: you sold these goods before
    found:  {g, q, got, at, to, patch}                          sold without a buy: mined, salvaged, looted
    A sale takes the oldest buys of the same goods first. `at` is in your local time like the sessions."""
    rows, seen = [], set()
    for s in sessions:
        got = s.get("trades") or []
        if not got or not s.get("start"):
            continue
        for r in got:
            k = (r[7], *r[1:5])
            if k not in seen:                   # one log kept twice
                seen.add(k)
                rows.append((r, s.get("patch"), (s["start"] + timedelta(seconds=r[0])).isoformat(timespec="minutes")))
    rows.sort(key=lambda x: x[0][7])
    lots, trades, found, last = defaultdict(list), [], [], {}
    for r, patch, at in rows:
        _, kind, g, q, v, place, ship, t = r
        if kind == "B":
            lots[g].append({"id": lot_id(r), "g": g, "q": q, "all": q, "cost": v, "t": t, "at": at, "frm": place, "ship": ship, "patch": patch})
            continue
        need, cost, first = q, 0.0, None
        for b in lots[g]:
            age = _secs(b["t"], t)
            if need <= .005 or b["q"] <= .005 or age is None or age > keep_days * 86400:
                continue
            n = min(need, b["q"])
            cost += b["cost"] * n / b["all"]
            b["q"], need, first = b["q"] - n, need - n, first or b
        done = q - need
        if first:
            got, prev = v * done / q, last.get((g, place))
            if prev and prev["lot"] == first["id"] and _secs(prev["t"], t) <= PIECES_S:
                e = prev["row"]
                e["q"], e["cost"], e["got"], e["at"] = e["q"] + done, e["cost"] + cost, e["got"] + got, at
                e["secs"] = _secs(first["t"], t)
            else:
                e = {"g": g, "q": done, "cost": cost, "got": got, "at": at, "secs": _secs(first["t"], t),
                     "frm": first["frm"], "to": place, "ship": ship or first["ship"], "patch": patch}
                trades.append(e)
            last[(g, place)] = {"lot": first["id"], "t": t, "row": e}
        if need > .005:
            found.append({"g": g, "q": need, "got": v * need / q, "at": at, "to": place, "patch": patch})
    sold = {e["g"] for e in trades}
    left = [{"id": b["id"], "g": g, "q": b["q"], "cost": b["cost"] * b["q"] / b["all"], "at": b["at"], "frm": b["frm"], "ship": b["ship"],
             "patch": b["patch"], "traded": g in sold} for g, L in lots.items() for b in L if b["q"] > .005]
    for e in trades + left + found:
        e["q"] = round(e["q"], 2)
        for k in ("cost", "got"):
            if k in e:
                e[k] = round(e[k])
    for L in (trades, left, found):
        L.sort(key=lambda e: e["at"], reverse=True)
    return {"trades": trades, "left": left, "found": found}


def page(sessions, place, ship):
    """What the Trades tab gets: book() with names. place(code, patch) and ship(class) name things."""
    b, goods = book(sessions), cargo()["goods"]
    if not (b["trades"] or b["left"] or b["found"]):
        return None
    for L in b.values():
        for e in L:
            name = goods.get(e.pop("g")) or ["Unknown Goods", ""]
            e["n"], e["c"] = name[0], name[1]
            for k in ("frm", "to"):
                if k in e:
                    e[k] = place(e[k], e["patch"]) if e[k] else ""
            if "ship" in e:
                e["ship"] = (ship(e["ship"]) if e["ship"] else None) or ""
    return b


# ---- marks set by hand ---------------------------------------------------------------------
MARK_KINDS = ("use", "lost")


def clean_marks(d):
    """{account key: {lot id: "use" or "lost"}} without anything else."""
    return {a: {i: m for i, m in v.items() if isinstance(i, str) and len(i) < 80 and m in MARK_KINDS}
            for a, v in (d if isinstance(d, dict) else {}).items() if isinstance(a, str) and isinstance(v, dict)}


def change_marks(marks, account, ids, mark):
    """The marks with `mark` on every id, or without them when it is empty. None for a bad request."""
    if not isinstance(account, str) or not account or mark not in (*MARK_KINDS, "") or not isinstance(ids, list) or not ids \
            or not all(isinstance(i, str) and 0 < len(i) < 80 for i in ids):
        return None
    out = clean_marks(marks)
    mine = {k: v for k, v in out.get(account, {}).items() if k not in ids}
    out[account] = {**mine, **({i: mark for i in ids} if mark else {})}
    return out


def merge_marks(base, incoming):
    """A backup's marks added to the ones here. What is set here stays."""
    out = clean_marks(base)
    for a, v in clean_marks(incoming).items():
        out[a] = {**v, **out.get(a, {})}
    return out
