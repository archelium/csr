"""Markers and orders of a squad: what a member puts on the map for the others.

Every message carries the sender's own open markers and answers, all of them (sc_squad.py). Who comes in late or misses a
message has them a second later, and a marker that is no longer in its sender's list is gone. Nothing is kept on the relay."""
import re

import sc_poi_data

#: kind: (letter on the wire, seconds it lives). go, watch and group are orders, the rest are finds. A new kind gets a new
#: letter, an older CSR skips the ones it doesn't know
KINDS = {"go": ("g", 1800), "watch": ("w", 600), "group": ("r", 1800), "enemy": ("e", 60), "loot": ("l", 7200),
         "weapon": ("p", 7200), "ammo": ("a", 7200), "med": ("m", 7200)}
ORDERS = ("go", "watch", "group")
FINDS = ("loot", "weapon", "ammo", "med")
ANSWERS = {"yes": "y", "no": "n", "there": "h", "taken": "t"}
_KIND, _ANSWER = {v[0]: k for k, v in KINDS.items()}, {v: k for k, v in ANSWERS.items()}
MARKS_MAX = 5           # open ones of a member, the oldest goes first
ANSWERS_MAX = 8
NOTE_MAX = 20
THERE_KM, THERE_UP_KM = .008, .004      # this near to an order counts as there
ROUGH_UP_KM = .03                       # outside a building the map only knows the height roughly
KEEP_ANSWER_S = 30      # an answer goes out this long after its marker was last seen
REF_RE = re.compile(r"[0-9a-f]{6}:\d{1,6}")


def clean_note(text):
    return re.sub(r"[^\w .,!?'-]", "", text if isinstance(text, str) else "").strip()[:NOTE_MAX]


def _int(v, lo, hi):
    return isinstance(v, int) and not isinstance(v, bool) and lo <= v <= hi


def read_marks(q):
    """{"marks": [...], "answers": {ref: answer}} out of a member's message, every entry checked on its own."""
    out = {"marks": [], "answers": {}}
    body, rows, ans = q.get("kb"), q.get("k"), q.get("r")
    if isinstance(body, str) and body in sc_poi_data.BODIES and isinstance(rows, list):
        far = int(sc_poi_data.BODIES[body]["r"] * 3e4)
        for r in rows[:MARKS_MAX]:
            if not (isinstance(r, list) and len(r) >= 8 and _int(r[0], 1, 999999) and isinstance(r[1], str) and r[1] in _KIND
                    and all(_int(v, -far, far) for v in r[2:5]) and _int(r[5], 0, 10 ** 6)
                    and isinstance(r[6], str) and re.fullmatch(r"([0-9a-f]{6})?", r[6]) and _int(r[7], 0, 1)):
                continue
            out["marks"].append({"i": r[0], "kind": _KIND[r[1]], "body": body, "at": tuple(v / 1e4 for v in r[2:5]), "age": r[5],
                                 "to": r[6] or None, "rough": r[7] == 1, "note": clean_note(r[8]) if len(r) > 8 else ""})
    if isinstance(ans, list):
        for r in ans[:ANSWERS_MAX]:
            if isinstance(r, list) and len(r) == 2 and isinstance(r[0], str) and REF_RE.fullmatch(r[0]) and isinstance(r[1], str) and r[1] in _ANSWER:
                out["answers"][r[0]] = _ANSWER[r[1]]
    return out


class Marks:
    """`me`: the first six signs of your member id. A marker's ref is "<who>:<number>"."""

    def __init__(self, me):
        self.me, self.n = me, 0
        self.own = {}           # number: {"kind", "body", "at", "t", "to", "rough", "note"}
        self.theirs = {}        # ref: the same
        self.mine = {}          # ref: [answer, when the marker was last there]
        self.said = {}          # who: {ref: answer}
        self.gone = set()       # taken, a late message doesn't bring them back

    # -- yours --

    def add(self, kind, body, at, t, to=None, note="", rough=False):
        """A new marker of yours. `rough`: its height is a guess, for a spot outside a building. Returns its ref."""
        if kind not in KINDS or body not in sc_poi_data.BODIES:
            raise ValueError("Unknown marker.")
        if any(m["body"] != body for m in self.own.values()):
            self.own.clear()        # you are on another planet now
        if kind == "group":         # one place to meet
            self.own = {n: m for n, m in self.own.items() if m["kind"] != "group"}
        self.n += 1
        self.own[self.n] = {"kind": kind, "body": body, "at": tuple(at), "t": t, "to": to, "rough": bool(rough), "note": clean_note(note)}
        while len(self.own) > MARKS_MAX:
            del self.own[min(self.own)]
        return f"{self.me}:{self.n}"

    def drop(self, ref):
        """Undo or cancel a marker of yours."""
        who, _, n = str(ref).partition(":")
        return who == self.me and n.isdigit() and self.own.pop(int(n), None) is not None

    def answer(self, ref, what, t):
        """Yes, no or there to an order, taken to a find. A find of your own just goes away."""
        m = self.theirs.get(ref)
        if what == "taken" and self.drop(ref):
            return True
        if not m or what not in ANSWERS or (what == "taken") != (m["kind"] not in ORDERS):
            return False
        self.mine[ref] = [what, t]
        if what == "taken":
            self._take_away(ref)
        while len(self.mine) > ANSWERS_MAX:
            del self.mine[min(self.mine, key=lambda r: self.mine[r][1])]
        return True

    def _take_away(self, ref):
        self.gone.add(ref)
        self.theirs.pop(ref, None)
        self.drop(ref)

    # -- wire --

    def out(self, t):
        """The part of your message with markers."""
        self.tick(t)
        q = {}
        if self.own:
            q["kb"] = next(iter(self.own.values()))["body"]
            q["k"] = [[n, KINDS[m["kind"]][0], *(round(v * 1e4) for v in m["at"]), int(t - m["t"]), m["to"] or "", int(m["rough"])]
                      + ([m["note"]] if m["note"] else []) for n, m in self.own.items()]
        if self.mine:
            q["r"] = [[ref, ANSWERS[a[0]]] for ref, a in self.mine.items()]
        return q

    def take(self, who, got, seen):
        """A newer message of `who`, sent at `seen`: its list replaces the one before."""
        now = set()
        for m in got["marks"]:
            ref = f"{who}:{m['i']}"
            now.add(ref)
            if ref in self.gone or m["age"] > KINDS[m["kind"]][1]:
                continue
            if ref not in self.theirs:
                self.theirs[ref] = {k: m[k] for k in ("kind", "body", "at", "to", "rough", "note")} | {"t": seen - m["age"]}
            if ref in self.mine:
                self.mine[ref][1] = seen
        for ref in [r for r in self.theirs if r.startswith(who + ":") and r not in now]:
            del self.theirs[ref]
        for ref in now & set(self.mine):        # a taken find its sender still lists: say it again
            self.mine[ref][1] = seen
        self.said[who] = got["answers"]
        for ref, a in got["answers"].items():
            m = self.theirs.get(ref) or self.own.get(int(ref[7:])) if ref.startswith(self.me) else self.theirs.get(ref)
            if a == "taken" and (m is None or m["kind"] not in ORDERS):
                self._take_away(ref)

    def left(self, who):
        """A member left. Their orders end, what they found stays."""
        for ref in [r for r, m in self.theirs.items() if r.startswith(who + ":") and m["kind"] in ORDERS]:
            del self.theirs[ref]
        self.said.pop(who, None)

    def tick(self, t, body=None, at=None):
        """Old ones go. With your position: an order you reached is answered by itself."""
        for d in (self.own, self.theirs):
            for k in [k for k, m in d.items() if t - m["t"] > KINDS[m["kind"]][1]]:
                del d[k]
        for ref in [r for r, a in self.mine.items() if t - a[1] > KEEP_ANSWER_S]:
            del self.mine[ref]
        if at:
            for ref, m in self.theirs.items():
                if m["kind"] in ("go", "group") and m["body"] == body and m["to"] in (None, self.me) and self.mine.get(ref, [""])[0] not in ("no", "there"):
                    r = sum(v * v for v in m["at"]) ** .5 or 1
                    d = [a - b for a, b in zip(at, m["at"])]
                    up = sum(a * b for a, b in zip(d, m["at"])) / r
                    if abs(up) <= (ROUGH_UP_KM if m["rough"] else THERE_UP_KM) and max(0, sum(v * v for v in d) - up * up) <= THERE_KM ** 2:
                        self.mine[ref] = ["there", t]

    # -- page --

    def state(self, t, number):
        """[{ref, kind, by, to, x, y, z, body, age, note, answers, you, forYou}], newest first. `number`: {six signs: the member's
        number}, you are 0. to is None for everyone. by is None when the sender has left."""
        out = []
        rows = [(f"{self.me}:{n}", m) for n, m in self.own.items()] + list(self.theirs.items())
        num = dict(number, **{self.me: 0})
        for ref, m in rows:
            who = ref[:6]
            you = self.mine.get(ref, [None])[0]
            says = [{"n": num[w], "says": a[ref]} for w, a in self.said.items() if ref in a and w in num]
            out.append({"ref": ref, "kind": m["kind"], "by": num.get(who), "to": num.get(m["to"], -1) if m["to"] else None,
                        **dict(zip("xyz", m["at"])), "body": m["body"], "age": round(t - m["t"], 1), "note": m["note"],
                        "answers": sorted(says, key=lambda a: a["n"]), "you": you,
                        "forYou": who != self.me and m["kind"] in ORDERS and m["to"] in (None, self.me) and you not in ("no", "there")})
        return sorted(out, key=lambda m: m["age"])
