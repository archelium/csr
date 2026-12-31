"""Your rank with every faction, read off mobiGlas > Rep (Delphi) while you open the pages. The game sends no reputation and logs none.

One look: the text of the picture (Windows' own recognition, sc_screen.Ocr) says whose page it is and where the rank names stand.
Four cards a row, in the order of the ladder. Over each name is its bar: bright as far as you are, the ranks before are full.
Everything is measured in heights of the text, so the size of the picture doesn't matter. Nothing here saves or sends anything.
Reader looks twice a second while the button on the Reputation page is on and the game is in front. A rank counts when two looks agree.
A faction with a second section has a bright scroll bar, so CSR can say "Scroll Down". Two factions had one on 18 real pages, the
rank lists have eight with two ladders: only the picture tells."""
import difflib
import re
import threading
import time
from collections import Counter

NOISE = re.compile(r"payment|bonus|^\W*\d+\s*[%*S]|^.{0,1}$", re.I)
NAV = {"home", "health", "comms", "contracts", "maps", "journal", "assets", "wallet", "landing", "vehicles"}
SURE = .72                      # how alike a read name and a known one have to be
LINE = .3                       # of a card's edge, elsewhere it is 0. The next card can see it too, it is this one's right edge
COLUMNS = (-1.24, 2.03, 5.3, 8.56)      # where the names of the cards begin, from the word "Dossier" in its widths
NEAR = .95                      # a bar this far counts as full, its ends are soft in a small picture


def _norm(s):
    return re.sub(r"[^a-z0-9]", "", s.lower().replace("|", "i"))


def alike(a, b):
    return difflib.SequenceMatcher(None, _norm(a), _norm(b)).ratio()


def named(rank, text):
    """How much a card's text starts like a rank's name. Some cards have a line about their reward under it."""
    n, t = _norm(rank), _norm(text)
    return max(alike(n, t), alike(n, t[:len(n)]))


def base(faction):
    return re.sub(r"\s*\(.*\)$", "", faction)


def page(lines):
    """{"title", "tracks": [{"name", "cells": [(text, x, y, h)]}]} of a Delphi page, None for any other picture."""
    tabs = [r for t, r in lines if _norm(t) in ("dossier", "careerdossier")]
    if not tabs:
        return None
    tx, ty, tw, th = tabs[0]
    head = [(t, r) for t, r in lines if ty + 3 * th < r[1] < ty + 9 * th and r[3] > 1.6 * th and r[0] > tx - 14 * th]
    if not head:
        return None
    title = " ".join(t for t, r in sorted(head, key=lambda q: q[1][0]))
    x0, y1 = min(r[0] for _, r in head), max(r[1] + r[3] for _, r in head)
    nav = [r[1] for t, r in lines if _norm(t) in NAV]           # the row of apps under the page
    low = min((v for v in nav if sum(abs(v - q) < th for q in nav) > 2), default=1e9) - 2 * th
    body = [(t, r) for t, r in lines if r[0] > x0 - 3 * th and y1 + 4 * th < r[1] < low and r[3] < 1.7 * th and not NOISE.search(t)]
    if tw < 9 * th:                             # what stands beside the four columns is the game's display info. Wider: "Career Dossier" in one
        body = [(t, r) for t, r in body if any(abs((r[0] - tx) / tw - k) < .7 for k in COLUMNS)]
    mid = sorted(r[3] for _, r in body)[len(body) // 2] if body else th      # a card's name, a heading is taller
    heads = [(t, r) for t, r in body if r[3] > 1.25 * mid and abs(r[0] - x0) < 3 * th and len(_norm(t)) > 5]
    tracks = [{"name": t.title(), "y": r[1], "cells": []} for t, r in sorted(heads, key=lambda q: q[1][1])]
    tracks = tracks or [{"name": "", "y": 0, "cells": []}]
    for t, (x, y, w, h) in sorted(body, key=lambda q: q[1][1]):
        if any(r[1] == y and r[0] == x for _, r in heads):
            continue
        tr = next((q for q in reversed(tracks) if q["y"] < y), None)
        if tr is None:
            continue
        near = next((c for c in tr["cells"] if abs(c["x"] - x) < 3 * h and 0 < y - c["end"] < 2.4 * h), None)
        if near:
            near.update(text=near["text"] + " " + t, end=y)
        else:
            tr["cells"].append({"text": t, "x": x, "y": y, "end": y, "h": h})
    for t in tracks:                            # a speck that was read as "4." is no card
        t["cells"] = [c for c in t["cells"] if len(_norm(c["text"])) > 2]
    return {"title": title, "unit": th, "tracks": [t for t in tracks if t["cells"]]}


def in_glas(lines):
    """Is mobiGlas open, on whatever app? Its row of apps stands at the bottom."""
    nav = [r[1] for t, r in lines if _norm(t) in NAV]
    return any(sum(abs(v - q) < 20 for q in nav) > 3 for v in nav)


def below(px, w, h_all, lines):
    """Is there more under what the page shows? True, False at the end of a page with a second section, None when it has only one.
    A second section comes with a bright scroll bar at the right edge: white where you are, blue for the rest. The others have a thin
    gray line there. Its brightness goes with the light behind the glass (45 above the card, 70 with light from above), its colour
    doesn't: gray is never blue. Measured in widths of the word "Dossier"."""
    x, y, u, _ = next(r for t, r in lines if _norm(t) in ("dossier", "careerdossier"))
    side, white, blue = max(3, round(.09 * u)), [], []
    rows = range(int(y + 3.4 * u), min(h_all, int(y + 10.1 * u)), max(1, round(.04 * u)))
    for j in rows:
        hit = 0
        for i in range(int(x + 11.6 * u), min(w - side, int(x + 13.2 * u))):
            o, p, q = 4 * (j * w + i), 4 * (j * w + i - side), 4 * (j * w + i + side)
            red, more = px[o + 2] - max(px[p + 2], px[q + 2]), px[o] - max(px[p], px[q])
            if red > 60 and red > .7 * more:
                hit = 2
                break
            if more > 45 and red < .6 * more:
                hit = 1
        if hit:
            (white if hit == 2 else blue).append(j)
    if len(white) < .2 * len(rows) or len(blue) < .15 * len(rows) or len(white) + len(blue) < .7 * len(rows):
        return None
    return sum(white) / len(white) < sum(blue) / len(blue)


def grid(cells):
    """Cells in reading order as [(row, column, cell)]. A name whose first line wasn't read sits a line too low, it still is in its row."""
    if not cells:
        return []
    h = sorted(c["h"] for c in cells)[len(cells) // 2]
    rows = []
    for c in sorted(cells, key=lambda c: c["y"]):
        if rows and c["y"] - rows[-1][0]["y"] < 6 * h:
            rows[-1].append(c)
        else:
            rows.append([c])
    left, slot = min(c["x"] for c in cells), {}
    for i, r in enumerate(rows):
        for c in sorted(r, key=lambda c: (c["y"] > r[0]["y"] + .9 * h, c["x"])):       # one name a card, its other pieces go behind it
            k = (i, round((c["x"] - left) / (23 * h)))
            if k in slot:
                slot[k] = dict(slot[k], text=slot[k]["text"] + " " + c["text"])
            else:
                slot[k] = c
    return [(*k, c) for k, c in sorted(slot.items(), key=lambda q: q[0])]


def title_of(read, ladders):
    """The faction's own name for what was read, else what was read."""
    who = max((base(f) for f in ladders), key=lambda n: alike(n, read), default="")
    return who if alike(who, read) >= SURE else read.title()


def listed(lines, ladders):
    """[(faction, y)] from top to bottom of the list on the left of a Delphi page, only the known ones."""
    tab = next((r for t, r in lines if _norm(t) in ("dossier", "careerdossier")), None)
    if not tab:
        return []
    x, y, h = tab[0], tab[1], tab[3]
    names, out = {base(f) for f in ladders}, []
    for t, r in sorted(lines, key=lambda q: q[1][1]):
        if r[0] < x - 15 * h and y + h < r[1] < y + 70 * h and len(_norm(t)) > 3:
            who = max(names, key=lambda n: named(n, t), default=None)
            if who and named(who, t) >= SURE and who not in [n for n, _ in out]:       # a logo can have the name in it too
                out.append((who, r[1]))
    return out


def ladder_of(title, cells, ladders):
    """(faction, how sure) whose ladder these cards are: the name on the page, then the ladder with the most ranks in their places."""
    names = {base(f) for f in ladders}
    who = max(names, key=lambda n: alike(n, title), default=None)
    if who is None or alike(who, title) < SURE:
        return None, 0.0
    best = (None, 0.0)
    for f, steps in ladders.items():
        if base(f) == who:
            fit = [named(steps[4 * r + c][0], q["text"]) if 4 * r + c < len(steps) else 0 for r, c, q in cells]
            best = max(best, (f, sum(fit) / max(1, len(fit))), key=lambda q: q[1])
    return best if best[1] >= SURE else (None, best[1])


def bar(px, w, h_all, x, y, th):
    """How far the bar over a name at x, y is filled, 0 to 1, None when there is none. px: BGRX bytes. A pixel is compared with the
    card a little above it, so brightness, HDR and the light behind the glass don't matter."""
    def at(i, j):
        o = 4 * (j * w + i)
        return px[o], px[o + 1], px[o + 2]
    best, up, gap = None, max(3, round(.75 * th)), max(2, round(.35 * th))
    left, right = max(0, int(x - 1.0 * th)), min(w, int(x + 15 * th))
    for j in range(max(up, int(y - 2.6 * th)), min(h_all, int(y - .3 * th))):
        marks = []                              # 0 card, 1 empty bar, 2 filled bar
        for i in range(left, right):
            (b, g, r), (b0, g0, r0) = at(i, j), at(i, j - up)
            # full is mint, white in bright light, and haze leaves less room above the card. Empty is a little bluer than the card, by a share of its brightness
            marks.append(2 if g - g0 > max(25, min(60, .4 * (255 - g0))) and g - g0 > b - b0 else 1 if b - b0 > max(5, min(12, .15 * b0)) and g - g0 > max(3, min(7, .1 * g0)) and b - b0 > r - r0 else 0)
        on = next((k for k, m in enumerate(marks) if m), None)
        if on is None or abs(left + on - x) > 1.0 * th:
            continue
        end, k = on, on
        while k < len(marks) and k - end <= gap:
            end = k if marks[k] else end
            k += 1
        n = end - on + 1
        if 10 * th < n < 14.5 * th:
            lit = max((k for k in range(on, end + 1) if marks[k] == 2), default=on - 1) - on + 1
            if 3 < lit < n - 3 and at(left + on + lit - 3, j)[1] - at(left + on + lit + 2, j)[1] < 30:
                continue                        # it goes on just as bright: the light behind it hides where it ends
            full = (sum(m == 2 for m in marks[on:end + 1]), sum(m > 0 for m in marks[on:end + 1]))     # the brightest row, its edges are dim
            if best is None or full > best[1]:
                best = (lit / n, full)
    return None if best is None else best[0]


def outlined(px, w, h_all, x, y, th):
    """How much of a green line runs down the left edge of the card of the name at x, y, 0 to 1. The rank you are in has one."""
    rows, hit = range(max(0, int(y - 10 * th)), min(h_all, int(y + 4 * th)), max(1, int(th / 5))), 0
    side = max(2, round(.4 * th))
    for j in rows:
        for i in range(max(side, int(x - 5.9 * th)), max(side, int(x - 3.2 * th))):
            o, p, q = 4 * (j * w + i), 4 * (j * w + i - side), 4 * (j * w + i + side)
            up = [px[o + k] - max(px[p + k], px[q + k]) for k in (0, 1, 2)]
            if up[1] > 28 and up[1] > 1.6 * up[2] and up[1] >= up[0]:
                hit += 1
                break
    return hit / len(rows)


def standing(fills, lines, steps):
    """(rank number, progress in it): the card with the line around it, the ones before it full, the ones after it empty. Without a
    line every bar has to be full, that is the top. None when the picture says anything else."""
    real = [i for i, s in enumerate(steps) if s[1] >= 0]
    if any(fills.get(i) is None for i in real):
        return None
    now = [i for i in real if i in lines]
    if not now:
        return (real[-1], 1.0) if all(fills[i] > NEAR for i in real) else None
    if now[1:] not in ([], [now[0] + 1]) or any(fills[i] < NEAR for i in real if i < now[0]) or any(fills[i] > 1 - NEAR for i in real if i > now[0]):
        return None
    return now[0], fills[now[0]]


def section(faction, ladders):
    """The name of a ladder's section in mobiGlas: "Red Wind Linehaul (Standing)" says it, of the others the ranks do."""
    m = re.search(r"\((.*)\)$", faction)
    return m[1] if m else "Hauling" if any(s[0] == "Rookie" for s in ladders.get(faction) or ()) else "Standing"


def rep_of(steps, rank, part):
    """Rep at `part` of the way through a rank, the top rank is its step."""
    a = steps[rank][1]
    return a if rank + 1 >= len(steps) else round(a + part * (steps[rank + 1][1] - a))


def read(text, px, w, h, ladders):
    """[{"faction", "title", "track", "rank", "part", "rep"} or {"title", "track", "why"}] of one picture. [] when it isn't the page."""
    p = page(text)
    out = []
    for t in (p or {}).get("tracks", ()):
        cells = grid(t["cells"])
        who, sure = ladder_of(p["title"], cells, ladders)
        row = {"title": title_of(p["title"], ladders), "track": re.sub(r"^(?:\W+|[Il1]\s+)+", "", t["name"])}
        if who is None:
            if len(cells) < 4:                  # the Dossier tab, or a page still coming up
                continue
            out.append(dict(row, why="unknown"))
            continue
        steps, fills, lines = ladders[who], {}, set()
        for r, c, q in cells:
            top = min(k["y"] for rr, _, k in cells if rr == r)
            fills[4 * r + c] = next((v for v in (bar(px, w, h, q["x"], y, q["h"]) for y in (min(q["y"], top + .6 * q["h"]), top)) if v is not None), None)
            if outlined(px, w, h, q["x"], q["y"], q["h"]) > LINE:
                lines.add(4 * r + c)
        got = standing(fills, lines, steps)
        if got is None:
            out.append(dict(row, faction=who, why="part"))
            continue
        out.append(dict(row, faction=who, rank=steps[got[0]][0], part=round(got[1], 3), rep=rep_of(steps, *got), span=rep_of(steps, got[0], 1) - steps[got[0]][1]))
    return out


LOOK_S = .5                     # between looks
LEASE_S = 150                   # without a page asking for this long the reading ends. A browser behind the game asks once a minute
LONG_S = 1800
KEEP_S = 43200                  # what was read and neither saved nor discarded is still there when the page comes back this soon
TALL = 1440                     # larger pictures are taken in this height
LATE_S = 5                      # a page that isn't read by then gets the key Read Now
BURST = 6                       # looks after the key, every second one in the full size of the screen


class Reader:
    """Reads while it is on. rows: what was read, by faction track. Pictures stay in memory for one look.
    want: the factions CSR knows rep of. said("read", "scroll" or "all"): something for the ear.
    note(counts): what a reading was like, when it ends. No ranks and no names, see _count()."""

    def __init__(self, ladders, ocr=None, window=None, shot=None, sleep=time.sleep, now=time.monotonic, said=None, clock=time.time, note=None):
        import sc_screen
        self.ladders, self.ocr = ladders, ocr or sc_screen.Ocr
        self.window, self.shot, self.sleep, self.now = window or sc_screen.game_window, shot or sc_screen.grab, sleep, now
        self.lock, self.on, self.rows, self.wait = threading.Lock(), False, {}, {}
        self.state, self.last, self.asked, self.run_no = "off", None, 0.0, 0
        self.said, self.clock, self.want, self.two, self.told, self.here, self.full = said or (lambda kind: None), clock, [], set(), set(), None, False
        self.note, self.sum, self.cur = note or (lambda counts: None), Counter(), None
        self.names, self.gone, self.mixed = Counter(), Counter(), 0      # the list on the left: looks a name was on it, looks it was missing, looks out of order
        self._fresh()
        self.sent = {}              # {faction: rep} that is saved
        self.bar, self.loose = (None, None, 0), 0.0       # the scroll bar on the page that is open: (title, below(), looks). When something was read last

    def start(self, keep=False, want=()):
        """keep: go on with what was read, for the pages that are still missing. Also when the page was gone without saving or discarding."""
        with self.lock:
            if not keep and not (self.loose and self.clock() - self.loose < KEEP_S):
                self.rows, self.last, self.two, self.sent = {}, None, set(), {}
                self.names, self.gone, self.mixed = Counter(), Counter(), 0
            self.sum, self.cur = Counter(), None
            self._fresh()
            self.want, self.told, self.here, self.full = sorted({base(f) for f in want}), set(), None, False
            self.on, self.wait, self.state = True, {}, "away"
            self.asked, self.run_no = self.now(), self.run_no + 1
            n = self.run_no
        threading.Thread(target=self.run, args=(n,), name="ranks", daemon=True).start()

    def stop(self, over=False):
        """over: what was read is saved or thrown away, the next reading begins anew"""
        with self.lock:
            if over:
                self.loose = 0.0
            self.on, self.state = False, "off"

    def good(self):
        """[(faction, rep)] of all that was read"""
        with self.lock:
            return [(r["faction"], r["rep"]) for r in self.rows.values() if "rep" in r]

    def saved(self, ranks):
        """ranks: [(faction, rep)] that are saved now, None when that was taken back. Either way nothing waits any more."""
        with self.lock:
            self.sent = {**self.sent, **dict(ranks)} if ranks is not None else {}
            self.loose = 0.0

    def unsaved(self):
        """Factions whose rep was read and neither saved nor discarded"""
        with self.lock:
            return sorted({r["title"] for r in self.rows.values() if "rep" in r and self.sent.get(r["faction"]) != r["rep"]}) if self.loose else []

    def _fresh(self):
        """page: what the clock runs for, a section or "" when no faction is seen, since when. why: what is missing on it. left: looks of the
        key that are still to come, None without it. tried: what they saw, failed: "none" or "unsure" when they didn't help"""
        self.page, self.since, self.why, self.left, self.tried, self.failed = None, 0.0, "", None, set(), ""

    def press(self):
        """The key: several looks right away at the page that is open. Only the screen is read, the checks are the same."""
        with self.lock:
            ok = self.on and self.page is not None
            if ok and self.left is None:
                self.left, self.tried, self.failed = BURST, set(), ""
        return ok

    def listing(self, rows):
        """listed() of one look. A name counts at its second look. The list goes by the alphabet: a faction that belongs between two rows
        that follow each other isn't on it. With favorites on top it doesn't, then nothing is left out."""
        names = [n for n, _ in rows]
        gaps = [b[1] - a[1] for a, b in zip(rows, rows[1:])]
        with self.lock:
            self.names.update(names)
            if names != sorted(names):
                self.mixed += 1
            elif len(rows) > 3:
                self.gone.update({n for (a, _), (b, _), g in zip(rows, rows[1:], gaps) if g < 1.3 * min(gaps)
                                  for n in {base(f) for f in self.ladders} if a < n < b})

    def wanted(self):
        """What CSR knows rep of and what stands in the list, without what isn't on it"""
        on = {n for n, k in self.names.items() if k > 1}
        off = {n for n, k in self.gone.items() if k > 1} if self.mixed < 2 else set()
        return sorted({*self.want, *on} - (off - on))

    def _clock(self, state, seen, more):
        """After every look: is the page that is open still not read, and why?"""
        with self.lock:
            blind = not seen and state == "glas"
            page = self.cur[1] if seen else "" if blind else None
            if page is not None and "rep" in self.rows.get(page, {}):
                self._fresh()
                return
            if page != self.page and not (page is None and self.left is not None):
                self._fresh()
                self.page, self.since = page, self.now()
            if page is None:
                return
            r = next((r for r in seen if (r.get("faction") or (r["title"], r["track"])) == page), {})
            if "rep" in r:
                self.tried.add((r["rank"], round(r["part"], 1)))
            self.why = "faction" if blind else {"unknown": "ranks", "part": "bars" if more is None else "scroll"}.get(r.get("why"), self.why)
            if self.left is not None:
                self.left -= 1
                if self.left <= 0:
                    self.left, self.failed = None, "unsure" if len(self.tried) > 1 else "none"

    def _help(self):
        """None or {busy} while the key works, {why, failed} when a page has been open for LATE_S and isn't read"""
        if self.left is not None:
            return {"busy": True}
        late = self.page is not None and (self.failed or self.now() - self.since >= LATE_S)
        return {"busy": False, "why": self.why or "ranks", "failed": self.failed} if late else None

    def _done(self):
        """({faction: its read sections}, [factions with a second section in the rank lists that is missing])"""
        got = {}
        for r in self.rows.values():
            if "rep" in r:
                got.setdefault(r["title"], []).append(r["faction"])
        known = Counter(base(f) for f in self.ladders)
        return got, sorted(t for t in self.two if 0 < len(got.get(t, ())) < known[t])

    def _half(self, title, got):
        have = got.get(title, [])
        miss = [f for f in self.ladders if base(f) == title and f not in have]
        return {"name": title, "have": section(have[0], self.ladders) if have else "", "miss": section(miss[0], self.ladders) if len(miss) == 1 else ""}

    def progress(self):
        """{n, of: factions with a section that was read and all that are known, n never goes down, here: the one on the screen that goes on below, half: all of those, seen: opened, left and not read,
        left: not opened, now: {name, ok: this section is read} of the page on the screen, one
        that is read stays until the next is opened, help: see _help()}"""
        with self.lock:
            (got, half), want = self._done(), self.wanted()
            ok = bool(self.cur) and "rep" in self.rows.get(self.cur[1], {})
            seen = sorted({r["title"] for r in self.rows.values()} - set(got))
            help_, end = self._help(), bool(self.here) and not ok and self.bar[1] is False         # scrolled to the end, and that section isn't read
            return {"help": help_, "n": len(got), "of": len({*want, *got, *half, *seen}),
                    "here": self._half(self.here, got) if self.here in half and not end else None, "half": [self._half(t, got) for t in half],
                    "seen": [t for t in seen if t != self.here], "now": {"name": self.cur[0], "ok": ok} if self.cur and (self.here or ok and self.cur[0] not in half and not help_) else None,
                    "left": [t for t in want if t not in got and t not in half and t not in seen]}

    def answer(self):
        """What the page shows, and its sign of life."""
        with self.lock:
            self.asked = self.now()
            return {"on": self.on, "state": self.state, "last": self.last,
                    "rows": sorted(self.rows.values(), key=lambda r: (r.get("faction") or r["title"], r["track"]))}

    def take(self, seen, more=None):
        """The rows of one look. A rank counts at its second look alike, a page that can't be read at its fourth.
        more: below(). Two looks have to agree, also to take it back."""
        new = False
        with self.lock:
            for r in seen:
                k = r.get("faction") or (r["title"], r["track"])        # scrolled, a section can be without its heading
                old = self.wait.get(k)
                same = old and old[0].get("rank") == r.get("rank") and abs((old[0].get("part") or 0) - (r.get("part") or 0)) < .02
                n = old[1] + 1 if same else 1
                self.wait[k] = (r, n)
                mine = {q: v for q, v in self.rows.items() if v["title"] == r["title"]}
                if "rep" in r and n >= 2:
                    for q in [q for q, v in mine.items() if "rep" not in v and v.get("faction") in (None, r["faction"])]:    # half a page while it was scrolled
                        del self.rows[q]
                # what was read stays read. A page that is being scrolled has cut and misread headings, so the name of the section says nothing here
                elif "rep" in r or n < 4 or "rep" in self.rows.get(k, {}) or "faction" not in r and any("rep" in v for v in mine.values()):
                    continue
                new = new or "rep" in r and "rep" not in self.rows.get(k, {})
                self.rows[k] = dict(r, track=r["track"] or self.rows.get(k, {}).get("track", ""), at=self.clock())
                self.last = r["title"]
                if "rep" in r:
                    self.loose = self.clock()
            title = seen[0]["title"] if seen else None
            self.here = title
            if seen:                            # two sections can be on it, one that isn't read goes first
                self.cur = title, min((r.get("faction") or (title, r["track"]) for r in seen), key=lambda k: "rep" in self.rows.get(k, {}))
            self.bar = (title, more, self.bar[2] + 1 if self.bar[:2] == (title, more) else 1)
            if title and self.bar[2] > 1 and more is not False:
                (self.two.add if more else self.two.discard)(title)
            got, half = self._done()
            kind = "scroll" if title in half and more and title not in self.told else "read" if new else None
            if kind == "scroll":
                self.told.add(title)
            if got and not half and not self.full and all(t in got for t in self.wanted()):
                self.full, kind = True, "all" if new else kind
        if kind:
            self.said(kind)

    def look(self, eye):
        """"away" (the game isn't in front), "other" (no mobiGlas), "glas" (another app of it) or "page"."""
        win, begin = self.window(), self.now()
        if win is None:
            self.sum["away"] += 1
            return "away"
        x, y, w, h = win
        th = min(h, TALL if (self.left or 1) % 2 else 2 * TALL)
        tw = max(1, w * th // h)
        px = self.shot(x, y, w, h, tw, th)
        lines = eye.read(tw, th, px, 1, True)
        seen = read(lines, px, tw, th, self.ladders)
        more, there = below(px, tw, th, lines) if seen else None, page(lines)
        if not self.on:                         # ended while this look was at it: saved or discarded stays so
            return "off"
        self.listing(listed(lines, self.ladders))
        self.take(seen, more)
        self._count(seen, self.now() - begin, there)
        state = "page" if seen else "glas" if there or in_glas(lines) else "other"
        self._clock(state, seen, more)
        return state

    def _count(self, seen, secs, there):
        """looks: pictures looked at, secs: spent on them, page: with ranks on them, bars and names: of these the ones whose bars or
        whose cards weren't recognized, half: a Rep page without its cards"""
        self.sum.update(looks=1, secs=secs, page=bool(seen), half=bool(there and not seen), bars=any(r.get("why") == "part" for r in seen), names=any(r.get("why") == "unknown" for r in seen))

    def run(self, n):
        eye, bad, begin = None, 0, self.now()
        try:
            while True:
                with self.lock:
                    if not self.on or n != self.run_no:
                        return
                    if self.now() - self.asked > LEASE_S or self.now() - begin > LONG_S:
                        self.on, self.state = False, "late"
                        return
                try:
                    if eye is None:
                        eye = self.ocr()
                        if not eye.ready:
                            with self.lock:
                                self.on, self.state = False, "none"
                            return
                    st, bad = self.look(eye), 0
                except (OSError, ValueError):
                    bad += 1
                    if eye is not None:
                        eye.close()
                    eye, st = None, "other"
                    if bad > 3:                 # no picture of the game, or the recognition ended
                        with self.lock:
                            self.on, self.state = False, "fail"
                        return
                with self.lock:
                    if self.on and n == self.run_no:
                        self.state = st
                self.sleep(LOOK_S if self.left is None else .05)
        finally:
            if eye is not None:
                eye.close()
            if self.sum["looks"] and n == self.run_no:
                p = self.progress()
                self.note(dict(self.sum, read=p["n"], seen=len(p["seen"]), left=len(p["left"])))
