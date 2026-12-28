"""What a contract paid. The game's log has no aUEC since 5.0, but the telemetry stream has the balance, and it
rises when a contract ends. Measured on 30 recordings, Nov 25 to Dec 28 2026: 41 contracts finished, each with one rise
between 0.2 s before and 1.6 s after its <EndMission>, and no rise belonged to anything else.

EndLog   reads one Game.log line by line for the session key "pay": which contracts were open and when they ended
rises()  the balance going up, out of a recording's index entry
join()   puts both together over all sessions of an account, gives copies of the sessions with "_pay"
view()   the numbers of a period for the Missions page
Live     the same for the game that is running, for Kestrel's card

Rules:
- Two contracts that end within 2 s of each other can't be told apart. They keep one sum and stay out of the averages.
- Time runs from accepting to the end, only while a session ran. A minute with several paid contracts open is split
  between them, otherwise three contracts done at once would look three times as slow.
- A rise next to a sale at a terminal is left out."""
import re
import statistics
import threading
from datetime import datetime, timedelta

MARKS = ("<EndMission", "Contract Accepted:", "CLocalMissionPhaseMarker::CreateMarker", "SellRequest>", 'Added notification "')
END_RE = re.compile(r"MissionId\[([0-9a-fA-F-]{36})\].*?CompletionType\[([^\]]+)\]")
ACC_RE = re.compile(r'Added notification "Contract Accepted:\s*(.*?)" \[\d+\].*?MissionId: \[([0-9a-fA-F-]{36})\]')
GEN_RE = re.compile(r"missionId \[([0-9a-fA-F-]{36})\], generator name \[[^\]]*\], contract \[([^\]]*)\]")
BARE_RE = re.compile(r'Added notification "(.*?)" \[\d+\].*?MissionId: \[([0-9a-fA-F-]{36})\]')
BEFORE_S, AFTER_S = 3, 8        # how far a rise may be from the end. The log and the recording count whole seconds
SAME_S = 2                      # contracts this close share their rise
SALE_S = 10                     # a rise this soon after a sale is the sale
ENOUGH = 3                      # runs a contract needs before it is ranked
AT_ONCE_S = 600                 # contracts open together that end this close are one trip
LAST = 5
SINCE = (0, 4, 10, "")          # sc_stats.patch_key of the first game version with a balance in its telemetry


def clean(title):
    """A contract's title without the game's markup, rep and target: "Cease and Desist - (Name) <EM4>[50 Rep]</EM4>"."""
    t = re.sub(r"<EM\d>.*?</EM\d>|<[^>]*>", " ", str(title or ""))
    t = re.sub(r"\[[^\]]*(?:Rep|BP)[^\]]*\]", " ", t)
    return re.sub(r"\s+", " ", re.sub(r"\s-\s\([^)]*\)", " ", t)).strip(" :")


class EndLog:
    """{"open": {id: [sec, title]}, "end": {id: [sec, 1 when complete]}, "cls": {id: class}, "sold": [sec]}.
    ids are the first 13 characters of the mission id, sec counts from the first line."""

    def __init__(self):
        self.open, self.end, self.kind, self.sold, self.title = {}, {}, {}, [], {}

    def feed(self, line, stamp):
        if "CLocalMissionPhaseMarker::CreateMarker" in line:
            m = GEN_RE.search(line)
            if m:
                self.kind[m.group(1)[:13]] = m.group(2)
        elif "<EndMission" in line:
            m = END_RE.search(line)
            if m:
                self.end.setdefault(m.group(1)[:13], (stamp, m.group(2).strip().lower() == "complete"))
        elif "Contract Accepted:" in line:
            m = ACC_RE.search(line)
            if m and m.group(2).strip("0-"):
                self.open.setdefault(m.group(2)[:13], (stamp, clean(m.group(1))))
        elif "SellRequest>" in line:
            self.sold.append(stamp)
        elif self.end:                  # 5.0 announces a finished contract by its bare title
            m = BARE_RE.search(line)
            i = m and m.group(2)[:13]
            if i in self.end and i not in self.open and i not in self.title and "Objective" not in m.group(1):
                self.title[i] = clean(m.group(1))

    def result(self, first, sec):
        at = lambda stamp: sec(first, stamp)
        out = {"open": {i: [at(s), t] for i, (s, t) in self.open.items() if at(s) is not None},
               "end": {i: [at(s), int(ok)] for i, (s, ok) in self.end.items() if at(s) is not None}}
        ids = set(out["open"]) | set(out["end"])
        out["cls"] = {i: c for i, c in self.kind.items() if i in ids}
        out["title"] = {i: t for i, t in self.title.items() if t}
        out["sold"] = sorted({at(s) for s in self.sold if at(s) is not None})
        return {k: v for k, v in out.items() if v}


# ---- the balance ---------------------------------------------------------------------------
class Rises:
    """[[seconds, aUEC]] each time the balance went up, for a recording's index entry. The stream leaves the balance out
    now and then, the last one it did send stays."""
    KEEP = 2000

    def __init__(self):
        self.rows, self.last = [], None

    def step(self, t, v):
        if isinstance(v, (int, float)) and not isinstance(v, bool):
            if self.last is not None and v > self.last and len(self.rows) < self.KEEP:
                self.rows.append([round(t, 1), round(v - self.last)])
            self.last = v


def rises(entry):
    """[(time, aUEC)] of an index entry. One from before they were kept has its balance curve, as long as it wasn't thinned."""
    try:
        if isinstance(entry.get("rises"), list):
            t0 = datetime.fromisoformat(entry["started"])
            return [(t0 + timedelta(seconds=t), v) for t, v in entry["rises"]]
        curve = (entry.get("sum") or {}).get("uec_series") or []
        if len(curve) >= 200:           # sc_tlm_stats.SERIES_MAX
            return []
        return [(datetime.fromisoformat(b[0]), b[1] - a[1]) for a, b in zip(curve, curve[1:]) if b[1] > a[1]]
    except (KeyError, TypeError, ValueError):
        return []


def pair(ends, ups, sold=()):
    """Which rise belongs to which end. ends: [(time, id)] in seconds, ups: [(time, aUEC)].
    -> [([ids], aUEC)], several ids when they can't be told apart. An end without a rise isn't in it."""
    ends = sorted(ends)
    groups = []
    for t, i in ends:
        if groups and t - groups[-1][0][-1][0] <= SAME_S:
            groups[-1][0].append((t, i))
        else:
            groups.append(([(t, i)], []))
    for t, v in ups:
        if any(0 <= t - s <= SALE_S for s in sold):
            continue
        near = [(min(abs(t - e) for e, _ in g[0]), k) for k, g in enumerate(groups)
                if any(-BEFORE_S <= t - e <= AFTER_S for e, _ in g[0])]
        if near:
            groups[min(near)[1]][1].append(v)
    return [([i for _, i in g], round(sum(v))) for g, v in groups if v]


# ---- over all sessions ---------------------------------------------------------------------
def shares(spans):
    """{id: seconds}. spans: [(from, to, id)], a second with several ids open is split between them."""
    marks = sorted([(a, 1, i) for a, b, i in spans if b > a] + [(b, 0, i) for a, b, i in spans if b > a])
    out, now, prev = {}, {}, None
    for t, on, i in marks:
        if now and t > prev:
            part = (t - prev) / len(now)
            for k in now:
                out[k] = out.get(k, 0) + part
        prev = t
        now[i] = now.get(i, 0) + (1 if on else -1)
        if not now[i]:
            del now[i]
    return out


def join(sessions):
    """Copies of the sessions with "_pay": [{"at", "ids", "pay", "names": [[title, class]], "s": seconds or None,
    "from": the start}], one per rise that a contract explains. sessions: one account's, with "_rises" where a recording is."""
    base = datetime(2020, 1, 1)
    num = lambda t: (t - base).total_seconds()
    runs = sorted((s for s in sessions if s.get("pay") and s.get("start")), key=lambda s: s["start"])
    title, cls, spans, found = {}, {}, {}, []
    for s in runs:
        p, t0 = s["pay"], num(s["start"])
        for i, (sec, name) in (p.get("open") or {}).items():
            title.setdefault(i, name)
            end = (p.get("end") or {}).get(i)
            spans.setdefault(i, []).append((t0 + sec, t0 + (end[0] if end else s.get("dur") or 0)))
        for i, name in (p.get("title") or {}).items():
            title.setdefault(i, name)
        cls.update(p.get("cls") or {})
        if s.get("_rises"):
            ends = [(t0 + e[0], i) for i, e in (p.get("end") or {}).items() if e[1]]
            for ids, v in pair(ends, [(num(t), v) for t, v in s["_rises"]], [t0 + x for x in p.get("sold") or ()]):
                found.append((s, ids, v, max(t for t, i in ends if i in ids)))
    if not found:
        return sessions
    part = shares([(a, b, i) for _, ids, _, _ in found for i in ids for a, b in spans.get(i, ())])
    rows = {}
    for s, ids, v, at in found:
        secs = [part.get(i) for i in ids]
        rows.setdefault(id(s), []).append({
            "at": (base + timedelta(seconds=at)).isoformat(timespec="seconds"), "ids": ids, "pay": v,
            "names": [[title.get(i) or "", cls.get(i)] for i in ids], "s": None if None in secs else round(sum(secs)),
            "from": min((a for i in ids for a, _ in spans.get(i, ())), default=None), "to": at})
    return [dict(s, _pay=rows[id(s)]) if id(s) in rows else s for s in sessions]


def three(v):
    """Three digits are all an hourly figure is good for."""
    return int(float(f"{v:.3g}"))


def per_hour(rows):
    rows = [r for r in rows if r["s"]]
    secs = sum(r["s"] for r in rows)
    return three(sum(r["pay"] for r in rows) * 3600 / secs) if secs >= 60 else None


def kinds(rows, name):
    """Contracts of the same name together: [{"n", "g": giver, "i": mission row, "c": runs, "pay": middle, "lo", "hi",
    "min": per run, "ph": aUEC per hour, "ok": enough runs to rank}]. name(title, class) -> (name, giver, mission row)."""
    by = {}
    for r in rows:
        if len(r["ids"]) == 1:
            n, giver, i = name(*r["names"][0])
            by.setdefault((n.lower(), giver), []).append((r, n, i))
    out = []
    for (_, giver), L in by.items():
        got, timed = [r["pay"] for r, _, _ in L], [r["s"] for r, _, _ in L if r["s"]]
        ph = per_hour([r for r, _, _ in L])
        out.append({"n": L[-1][1], "g": giver, "i": next((i for _, _, i in reversed(L) if i is not None), None), "c": len(L),
                    "pay": round(statistics.median(got)), "lo": min(got), "hi": max(got),
                    "min": max(1, round(sum(timed) / len(timed) / 60)) if timed else None, "ph": ph, "ok": len(L) >= ENOUGH and ph is not None})
    return sorted(out, key=lambda k: (not k["ok"], -(k["ph"] or 0) if k["ok"] else -k["c"], -k["pay"], k["n"]))


def _row(r, name):
    return {"at": r["at"], "pay": r["pay"], "n": [name(*x)[0] for x in r["names"]], "min": max(1, round(r["s"] / 60)) if r["s"] else None,
            "ph": per_hour([r])}


def _trip(rows):
    """The last contracts that were open together and ended within a few minutes of each other."""
    L = [r for r in rows if r["from"] is not None]
    for k in range(len(L) - 1, 0, -1):
        got = [L[k]]
        for r in reversed(L[:k]):
            if got[-1]["to"] - r["to"] > AT_ONCE_S or r["to"] <= max(x["from"] for x in got) or r["from"] >= min(x["to"] for x in got):
                break
            got.append(r)
        if len(got) > 1:
            return got[::-1]
    return []


def view(rows, name):
    """What the Missions page shows of a period, None without a paid contract."""
    rows = sorted(rows, key=lambda r: r["at"])
    if not rows:
        return None
    trip, K = _trip(rows), kinds(rows, name)
    secs = max(r["to"] for r in trip) - min(r["from"] for r in trip) if trip else 0
    return {"n": sum(len(r["ids"]) for r in rows), "ph": per_hour(rows), "kinds": K,
            "last": [_row(r, name) for r in rows[:-LAST - 1:-1]],
            "both": next((_row(r, name) for r in reversed(rows) if len(r["ids"]) > 1), None),
            "trip": {"rows": [_row(r, name) for r in trip], "pay": sum(r["pay"] for r in trip), "min": round(secs / 60),
                     "ph": three(sum(r["pay"] for r in trip) * 3600 / secs) if secs >= 60 else None} if trip else None}


# ---- the running game ----------------------------------------------------------------------
class Live:
    """Kestrel's card for a contract that just paid. step() with every answer of the live view."""
    SHOW_S = 30

    def __init__(self):
        self.bal, self.ups, self.card, self.used, self._lock = None, [], None, set(), threading.Lock()

    def step(self, now, balance, contracts):
        """balance: aUEC or None while there is no telemetry. contracts: the log's, with "end" (unix seconds) once they
        are over. -> {"names", "pay", "rep", "min", "age"} or None."""
        with self._lock:                # the PC and the tablet both ask
            return self._step(now, balance, contracts)

    def _step(self, now, balance, contracts):
        if isinstance(balance, (int, float)) and not isinstance(balance, bool):
            if self.bal is not None and balance > self.bal:
                self.ups.append((now, balance - self.bal))
            self.bal = balance
        else:
            self.bal = None
        self.ups = [u for u in self.ups if now - u[0] <= AFTER_S + BEFORE_S]
        fresh = {c["mid"]: c for c in contracts or () if c.get("status") == "complete" and c.get("mid") and c.get("end")
                 and 0 <= now - c["end"] <= AFTER_S + BEFORE_S and c["mid"] not in self.used}
        for ids, v in pair([(c["end"], m) for m, c in fresh.items()], self.ups):
            L = [fresh[i] for i in ids]
            self.used.update(ids)
            self.ups = []
            start = min((c["t"] for c in L if c.get("t")), default=None)
            self.card = {"t": now, "names": [clean(c["name"]) for c in L], "pay": v, "rep": sum(c.get("rep") or 0 for c in L) or None,
                         "min": max(1, round((max(c["end"] for c in L) - start) / 60)) if start else None}
        if not self.card or not 0 <= now - self.card["t"] <= self.SHOW_S:
            return None
        return dict({k: v for k, v in self.card.items() if k != "t"}, age=round(now - self.card["t"], 1))
