"""What the planning pages need: open missions, their places, the order of stops, rep runs,
the next blueprint and playtime per day. Data only, no page code and no network.

Everything works on plain data handed in: the state of sc_livelog.LogState, the rows of
sc_missions.json and sc_blueprints.json, the sessions of the archive. sc_poi_data.py is used
when it is there, without it no place is found and everything else still works.

Rules measured on 1,427 LIVE logs, Apr 2025 to Dec 2026:
- A marker line gives the exact position of an objective, metres from the centre of the body in
  the frame sc_poi_data.py uses. The two agree within 160 m.
- A contract you don't work on often has no announced objective. Its markers are in the log from the start.
- A finished contract gives one to three blueprints out of its pool, only ones you don't have.
  Since 4.8: 58 of 58 gave at least one with two or more missing, 3 of 9 with one missing,
  1 of 264 with the pool complete. Of 283 received 8 came a second time.
- The log never shows rep, and nothing for a failed or abandoned contract either."""
import math
import re
from collections import Counter, defaultdict
from datetime import datetime, timedelta

EXACT_STOPS = 8             # every order is tried up to here
MARKER_M = 250              # a marker this close to a place is at that place
LOCAL_FRAME_M = 50_000      # positions smaller than this are inside a station or a cluster
ORBIT_KM = 20               # higher than this counts as a climb, not as ground
SYSTEMS = {"stanton": "Stanton", "pyro": "Pyro", "nyx": "Nyx"}

# ---- places ----------------------------------------------------------------------------
# what contracts call a city's spaceport
ALIASES = {"teasa spaceport": "Lorville", "riker memorial spaceport": "Area18", "riker memorial": "Area18",
           "nb int spaceport": "New Babbage", "august dunlow spaceport": "Orison"}
_CONNECT = re.compile(r"\b(?:to|from|at|near|in|reach|clear|on)\s+", re.I)
_TAILS = re.compile(r"(?:'s freight elevators?|\s+at the l\d lagrange of .+|\s+of all hostiles|\s+to find\b.*"
                    r"|\s+to search\b.*)\s*$", re.I)
_BODY_TAIL = re.compile(r"\s+(?:on|above|orbiting)\s+([A-Za-z]+(?: [IVX]+)?)$", re.I)
_SYS_TAIL = re.compile(r"\s*\((stanton|pyro|nyx)\)$", re.I)


def norm(s):
    """A place name without case, quotes and punctuation."""
    s = str(s or "").lower().replace("\u2019", "'").replace("\u2018", "'")
    s = re.sub(r"[\"\u201c\u201d.,:;]", " ", s)
    s = re.sub(r"\s+", " ", s).strip()
    return s[4:] if s.startswith("the ") else s


class Catalog:
    """The place catalog, indexed by name and searchable by position."""

    def __init__(self, bodies, places, space):
        self.bodies = bodies
        self.rows = []
        self.by_name = defaultdict(list)
        self.body_names = {b.lower(): b for b in bodies}
        for body, rows in places.items():
            for r in rows:
                self._add(r, body, bodies[body]["sys"])
        for system, rows in space.items():
            for r in rows:
                self._add(r, None, system)

    def _add(self, r, body, system):
        p = {"name": r[0], "group": r[1], "type": r[2], "xyz": [r[3], r[4], r[5]], "area": r[6] or "",
             "region": r[7] or "", "body": body, "sys": system}
        self.rows.append(p)
        self.by_name[norm(r[0])].append(p)

    def named(self, name, body=None):
        """All places with exactly this name. "Nyx Gateway (Stanton)" takes only that system."""
        m = _SYS_TAIL.search(str(name or ""))
        system = m.group(1).lower() if m else None
        key = norm(name[:m.start()] if m else name)
        hits = self.by_name.get(key) or self.by_name.get(norm(ALIASES.get(key, ""))) or []
        return [p for p in hits if (not body or p["body"] == body) and (not system or p["sys"] == system)]

    def find(self, name, body=None):
        """The one place with this name, None when there is none or more than one."""
        hits = self.named(name, body)
        return dict(hits[0]) if len(hits) == 1 else None

    def at(self, pos):
        """Places within MARKER_M of a marker position, nearest first."""
        if not pos or math.hypot(*pos) < LOCAL_FRAME_M:
            return []
        x, y, z = pos
        near = []
        for p in self.rows:
            a, b, c = p["xyz"]
            if abs(a - x) <= MARKER_M and abs(b - y) <= MARKER_M and abs(c - z) <= MARKER_M:
                d = math.dist(p["xyz"], pos)
                if d <= MARKER_M:
                    near.append((d, p))
        return [p for _, p in sorted(near, key=lambda q: q[0])]


def load_catalog():
    """The catalog from sc_poi_data.py, None without that file."""
    try:
        import sc_poi_data as poi
        return Catalog(poi.BODIES, poi.PLACES, poi.SPACE)
    except (ImportError, AttributeError, KeyError, IndexError):
        return None


def _phrases(text):
    """(phrase, near?) for every part of an objective that could be a place name, longest first."""
    t = re.sub(r"^\s*OPTIONAL:\s*", "", str(text or ""), flags=re.I).strip().rstrip(".: ").replace("\u2019", "'")
    out = []
    for m in _CONNECT.finditer(t):
        out.append((t[m.end():].strip(), m.group(0).strip().lower() == "near"))
    return out


def resolve_place(text, pos=None, cat=None):
    """(place, why) of an objective. why is "" when the place is certain, else
    "no catalog", "several" (more than one place fits) or "none" (no known place named).
    A place is taken from the marker position first, then from a name that fits completely.
    `how` in the place says which: "marker", "name" or "near" (the text says near it)."""
    if cat is None:
        return None, "no catalog"
    low = " " + norm(text) + " "
    hits = cat.at(pos)
    if len(hits) > 1:
        said = [p for p in hits if " " + norm(p["name"]) + " " in low]
        hits = said if len(said) == 1 else hits
    marked = hits[0] if len(hits) == 1 else None
    several = len(hits) > 1
    for phrase, near in _phrases(text):
        phrase, body = _TAILS.sub("", phrase).strip(), None
        found = cat.named(phrase)
        m = _BODY_TAIL.search(phrase)
        if not found and m and m.group(1).lower() in cat.body_names:
            body = cat.body_names[m.group(1).lower()]
            phrase = _TAILS.sub("", phrase[:m.start()])
            found = cat.named(phrase, body)
        if not found:                       # "Daymar Derelict Outpost"
            for key, b in cat.body_names.items():
                if phrase.lower().startswith(key + " "):
                    found = found or cat.named(phrase[len(key) + 1:], b)
        if len(found) == 1:
            if marked and not near and found[0] is not marked:
                return None, "several"      # seen twice in the logs: text and marker disagree
            return dict(marked, how="marker") if marked else dict(found[0], how="near" if near else "name"), ""
        several = several or len(found) > 1
    if marked:
        return dict(marked, how="marker"), ""
    return None, "several" if several else "none"


# ---- open missions -----------------------------------------------------------------------
_PICKUP = re.compile(r"^(?:collect|recover|retrieve|pick ?up|acquire|obtain|salvage)\b", re.I)
_DELIVER = re.compile(r"^(?:deliver|drop ?off|bring|transport|hand in|turn in)\b", re.I)
_BOTH = re.compile(r"^(?:collect|recover|retrieve|pick ?up) and (?:deliver|return)\b", re.I)
_CARGO_OUT = re.compile(r"^deliver (?:\d+/\d+ )?(?:scu of )?(.+?) to\b", re.I)
_CARGO_IN = re.compile(r"^(?:collect|recover|retrieve|pick ?up) (?:\d+/\d+ )?(?:scu of )?(.+?) from\b", re.I)


def objective_role(text, oid=None):
    """"pickup", "deliver" or "other". From the objective's id when the game names it there
    ("pickup_...", "dropoff_..."), else from the first words of the text."""
    kind = str(oid or "").split("_")[0].lower()
    if kind in ("pickup", "dropoff"):
        return "pickup" if kind == "pickup" else "deliver"
    t = re.sub(r"^\s*OPTIONAL:\s*", "", str(text or ""), flags=re.I).strip()
    if _BOTH.match(t):
        return "other"
    return "pickup" if _PICKUP.match(t) else "deliver" if _DELIVER.match(t) else "other"


def _cargo(text):
    m = _CARGO_OUT.match(str(text or "")) or _CARGO_IN.match(str(text or ""))
    return norm(m.group(1)) if m else None


def _squash(s):
    return re.sub(r"[^a-z0-9]", "", str(s or "").lower())


def mission_giver(contract, rows=(), match=None, factions=()):
    """The giver of an accepted contract, None when it isn't certain. By contract class
    (`match` gives the row index, sc_stats._mis_match), then the generator name in the log
    ("HockrowAgency_CareerBoard"), then the title when every contract with it has one giver."""
    cls = contract.get("cls")
    i = match(cls) if cls and match else None
    if i is not None and rows[i][2]:
        return rows[i][2]
    gen = _squash(str(contract.get("gen") or "").split("_")[0])
    hit = [f for f in factions if gen and _squash(f) == gen]
    if len(hit) == 1:
        return hit[0]
    title = norm(contract.get("name"))
    givers = {r[2] for r in rows if title and norm(r[1]) == title}
    return givers.pop() or None if len(givers) == 1 else None


# contracts that name a further place only once you found the intel, or picked up the data. It can be anywhere on the
# planet, 105 to 1,996 km away in the logs. "Clear the Board" has two targets, each "Located at" a place or still to find
_CHAIN = re.compile(r"_Locate(?:_Locked)?-Kill|Espionage_Download_Single_E", re.I)
_BOARD = re.compile(r"LocateMultiChain", re.I)
_LOCATED = re.compile(r"\blocated at\b", re.I)


def places_to_come(cls, objectives):
    """How many places the game hasn't named yet. objectives: open_missions()', finished ones too."""
    if _BOARD.search(cls or ""):
        return max(0, 2 - sum(1 for o in objectives if _LOCATED.search(o["text"])))
    if _CHAIN.search(cls or ""):
        return int(len({_key(o["place"]) for o in objectives if o["place"]}) < 2)
    return 0


def open_missions(state, rows=(), match=None, factions=(), cat=None):
    """Accepted and still open missions of LogState.missions(), in the order accepted:
    [{id, title, giver, cls, rep, bp, t, objectives: [{id, text, state, optional, role, place, why}]}]
    state is active, complete, withdrawn or failed. A contract without any announced
    objective gets them from its markers, with an empty text, where a marker stands at a known place.
    later: how many places are still to come, see places_to_come()."""
    out = []
    for n, c in enumerate((state or {}).get("contracts") or []):
        if c.get("status") != "active":
            continue
        objs = []
        for k, o in enumerate(c.get("objectives") or []):
            place, why = resolve_place(o["text"], o.get("pos"), cat)
            if not place and o.get("pos") and _LOCATED.search(o["text"]):
                place, why = resolve_place("", o["pos"], cat)       # the name is off now and then, the marker isn't
            objs.append({"id": o.get("id") or f"{n}-{k}", "text": o["text"], "state": o.get("state"),
                         "optional": bool(o.get("optional")), "role": objective_role(o["text"], o.get("id")),
                         "place": place, "why": why})
        if not objs:
            for oid, pos in (c.get("marks") or {}).items():
                place, why = resolve_place("", pos, cat)
                if place:
                    objs.append({"id": oid, "text": "", "state": "active", "optional": False,
                                 "role": objective_role("", oid), "place": place, "why": why})
        out.append({"id": c.get("mid") or f"n{n}", "title": c.get("name"),
                    "giver": mission_giver(c, rows, match, factions), "cls": c.get("cls"),
                    "rep": c.get("rep"), "bp": bool(c.get("bp")), "t": c.get("t"), "objectives": objs,
                    "later": places_to_come(c.get("cls"), objs)})
    return out


# ---- stops and their order ---------------------------------------------------------------
def _key(p):
    return (p["sys"], p["body"], *p["xyz"])


def mission_stops(missions, chosen=None):
    """(stops, open) from open_missions(). One stop per place with everything to do there:
    {place, tasks: [{mission, title, objective, text, role, cargo}]}. Only active objectives,
    optional ones left out. `open` lists the missions without any place:
    [{mission, title, text, why}]. chosen: {(mission id, objective id): place} set by the player."""
    stops, order, left = {}, [], []
    for m in missions:
        todo = [o for o in m["objectives"] if o["state"] == "active" and not o["optional"]]
        placed = False
        for o in todo:
            p = (chosen or {}).get((m["id"], o["id"])) or o["place"]
            if not p:
                continue
            placed = True
            k = _key(p)
            if k not in stops:
                stops[k] = {"place": p, "tasks": []}
                order.append(k)
            stops[k]["tasks"].append({"mission": m["id"], "title": m["title"], "objective": o["id"],
                                      "text": o["text"], "role": o["role"], "cargo": _cargo(o["text"])})
        if not placed:
            o = todo[-1] if todo else None
            left.append({"mission": m["id"], "title": m["title"], "text": o["text"] if o else "",
                         "why": o["why"] if o else "none"})
    return [stops[k] for k in order], left


def _pickups_before(stops):
    """{i: set of stops that come before i}. A delivery waits for the pickups of its mission,
    only for those of the same cargo when the texts name one."""
    before = defaultdict(set)
    picks = defaultdict(list)
    for i, s in enumerate(stops):
        for t in s["tasks"]:
            if t["role"] == "pickup":
                picks[t["mission"]].append((i, t["cargo"]))
    for i, s in enumerate(stops):
        for t in s["tasks"]:
            if t["role"] != "deliver":
                continue
            ps = picks[t["mission"]]
            same = [j for j, c in ps if c and c == t["cargo"]]
            before[i].update(j for j in (same or [j for j, _ in ps]) if j != i)
    return before


def _loops(n, before):
    """Stops that wait for each other."""
    left = set(range(n))
    while True:
        free = {i for i in left if not before[i] & left}
        if not free:
            break
        left -= free
    # what only waits behind a loop is not part of it
    while True:
        end = {i for i in left if not any(i in before[j] for j in left)}
        if not end:
            return left
        left -= end


def _split(stops):
    """Stops with every loop opened: such a place is visited twice, first for the pickups."""
    loops = _loops(len(stops), _pickups_before(stops))
    out = []
    for i, s in enumerate(stops):
        late = [t for t in s["tasks"] if t["role"] == "deliver"]
        early = [t for t in s["tasks"] if t["role"] != "deliver"]
        if i in loops and late and early:
            out += [dict(s, tasks=early), dict(s, tasks=late)]
        else:
            out.append(s)
    return out


def ground_km(a, b, radius_km):
    """Distance over the ground between two places on one body. To or from a station in orbit
    the difference in height comes on top."""
    ra, rb = math.hypot(*a["xyz"]), math.hypot(*b["xyz"])
    if not ra or not rb:
        return 0.0
    u, v = [x / ra for x in a["xyz"]], [x / rb for x in b["xyz"]]
    cross = math.hypot(u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
    arc = math.atan2(cross, sum(x * y for x, y in zip(u, v))) * radius_km
    high = [max(0.0, r / 1000 - radius_km) for r in (ra, rb)]
    return arc + (abs(high[0] - high[1]) if max(high) > ORBIT_KM else 0.0)


def _length(order, d, first):
    return first[order[0]] + sum(d[a][b] for a, b in zip(order, order[1:])) if order else 0.0


def _fits(order, before):
    seen = set()
    for i in order:
        if before[i] - seen:
            return False
        seen.add(i)
    return True


def _best_exact(n, d, first, before):
    best = [math.inf, None]

    def go(order, used, km):
        if km >= best[0]:
            return
        if len(order) == n:
            best[:] = [km, list(order)]
            return
        for i in sorted((i for i in range(n) if i not in used and not before[i] - used),
                        key=lambda i: d[order[-1]][i] if order else first[i]):
            go(order + [i], used | {i}, km + (d[order[-1]][i] if order else first[i]))
    go([], frozenset(), 0.0)
    return best[1]


def _best_search(n, d, first, before):
    """Nearest stop first from every possible first stop, then moves and turned sections until
    nothing gets shorter. Good, not proven shortest."""
    best = None
    for s in (i for i in range(n) if not before[i]):
        order, used = [s], {s}
        while len(order) < n:
            i = min((i for i in range(n) if i not in used and not before[i] - used), key=lambda i: d[order[-1]][i])
            order.append(i)
            used.add(i)
        km, better = _length(order, d, first), True
        while better:
            better = False
            for a in range(n):
                for b in range(n):
                    if a == b:
                        continue
                    moved = order[:a] + order[a + 1:]
                    moved.insert(b, order[a])
                    turned = order[:a] + order[a:b + 1][::-1] + order[b + 1:] if a < b else moved
                    for o in (moved, turned):
                        k = _length(o, d, first)
                        if k < km - 1e-9 and _fits(o, before):
                            order, km, better = o, k, True
        if best is None or km < best[0] - 1e-9:
            best = (km, order)
    return best[1]


def plan_route(stops, start=None, radius=None, cat=None):
    """The shortest order of stops on one body, from `start` (a place) or free when it is None.
    Body: the start's, else the one with the most stops.
    -> {body, sys, start, km, exact, as_accepted_km, stops: [{place, tasks, leg_km, sum_km, waits}],
        elsewhere: [{body, sys, stops}]}
    Stops on other bodies and in space are in `elsewhere`, without km. `waits` names places
    elsewhere that a delivery here needs first. as_accepted_km is None when that order would
    deliver before the pickup. radius in km, or taken from `cat`."""
    where = lambda p: (p["sys"], p["body"])
    count = Counter(where(s["place"]) for s in stops if s["place"]["body"])
    home = where(start) if start else count.most_common(1)[0][0] if count else None
    if home and not home[1]:
        home = None                         # a start in space: no ground to measure on
    here = _split([s for s in stops if home and where(s["place"]) == home])
    other, waits = {}, defaultdict(list)
    for s in stops:
        if not home or where(s["place"]) != home:
            other.setdefault(where(s["place"]), []).append(s)
    picks = [(s["place"]["name"], t) for ss in other.values() for s in ss for t in s["tasks"] if t["role"] == "pickup"]
    for i, s in enumerate(here):
        for t in s["tasks"]:
            if t["role"] == "deliver":
                ps = [(n, p) for n, p in picks if p["mission"] == t["mission"]]
                own = any(q["role"] == "pickup" and q["mission"] == t["mission"] and q["cargo"] == t["cargo"]
                          for h in here for q in h["tasks"])
                same = [n for n, p in ps if p["cargo"] and p["cargo"] == t["cargo"]]
                waits[i] += [n for n in (same or ([] if own else [n for n, _ in ps])) if n not in waits[i]]
    out = {"body": home[1] if home else None, "sys": home[0] if home else None, "start": start, "km": 0.0,
           "exact": True, "as_accepted_km": 0.0, "stops": [],
           "elsewhere": [{"body": b, "sys": s, "stops": v} for (s, b), v in other.items()]}
    if not here:
        return out
    r = radius if radius is not None else cat.bodies[home[1]]["r"]
    n, before = len(here), _pickups_before(here)
    ps = [s["place"] for s in here]
    d = [[ground_km(a, b, r) for b in ps] for a in ps]
    first = [ground_km(start, p, r) if start else 0.0 for p in ps]
    out["exact"] = n <= EXACT_STOPS
    order = (_best_exact if out["exact"] else _best_search)(n, d, first, before)
    given = list(range(n))
    out["as_accepted_km"] = round(_length(given, d, first), 1) if _fits(given, before) else None
    total, prev = 0.0, None
    for i in order:
        leg = first[i] if prev is None else d[prev][i]
        total, prev = total + leg, i
        out["stops"].append(dict(here[i], leg_km=round(leg, 1), sum_km=round(total, 1), waits=waits[i]))
    out["km"] = round(total, 1)
    return out


# ---- contracts and rep ---------------------------------------------------------------------
# columns of a row in sc_missions.json
DBG, TITLE, GIVER, _RANK, STANDING, THRESHOLD, REP, GAINS, HAS_BP, SYS, _URL, MORE = range(12)
_ONCE = re.compile(r"(?:^|_)(?:intro|story|tutorial)(?:_|\d|$)|intro$", re.I)


_SLOT_END = re.compile(r"(?:\s*(?:[:|\-]|\b(?:at|to|from|for|in|on|near)))?\s*[\[(]+(?:Location|Destination|Danger|Ship|TargetName)\b[^\])]*[\])]+\s*$", re.I)
_WORDS = re.compile(r"(?<=[a-z])(?=[A-Z])")


def title_of(row):
    """A contract's title without the placeholders the game fills in later: "Hunt Bounty: [TargetName]"
    -> "Hunt Bounty". The rank and the cargo size come from the row. "" when it has none."""
    t = str(row[TITLE] or "").replace("\\n", " ").strip()
    if t.startswith("<="):
        return ""
    if re.fullmatch(r"\[[^\]]*\]", t):                 # nothing but a placeholder: what kind of job it is
        kinds = (_WORDS.sub(" ", w) for w in str(row[DBG]).split("_")[1:])
        return next((k for k in kinds if " " in k and re.fullmatch(r"[A-Za-z ]+", k) and not re.search(r"Stanton|Pyro|Nyx|Region", k)), "")
    size = re.search(r"([A-Z][a-z]+)Grade", row[DBG] or "")
    t = t.replace("[ReputationRank]", row[STANDING] or "").replace("[CargoGradeToken]", size.group(1) if size else "")
    was = None
    while was != t:
        was, t = t, _SLOT_END.sub("", t)
    t = re.sub(r"\[(?:[A-Za-z]+\|)?([A-Za-z]+)\]", lambda m: _WORDS.sub(" ", re.sub(r"(Title|Name)$", "", m.group(1))) or "Job", t)
    return re.sub(r"\s+", " ", t).strip(" -|:")


def rep_gains(row):
    """{faction: (lowest, highest)} rep of one run. A faction listed twice is one contract with
    more than one level, its title reads [60/100 Rep]. They don't add up."""
    pairs = row[GAINS] or ([[row[GIVER], row[REP]]] if row[GIVER] and row[REP] else [])
    out = {}
    for fac, n in pairs:
        if fac:
            lo, hi = out.get(fac, (n, n))
            out[fac] = (min(lo, n), max(hi, n))
    return out


def counted_rep(done, rows, match):
    """{faction: rep} the finished contracts gave at least. done: {contract class: times},
    match: class -> row index or None. Use the counts since the last wipe."""
    rep = Counter()
    for cls, n in (done or {}).items():
        i = match(cls)
        if i is not None:
            for fac, (low, _) in rep_gains(rows[i]).items():
                rep[fac] += low * n
    return dict(rep)


def more(row):
    """What the lists from the game files add to a row: {"also", "once", "min", "nr"}. nr: switched off in the game."""
    return (row[MORE] if len(row) > MORE else None) or {}


def listed(row):
    """False for contracts to leave out: without a title, story and intro contracts and what can be done only
    once. A row from the wiki also needs a system there, the game files don't name one for every contract."""
    if not title_of(row) or more(row).get("once") or _ONCE.search(row[DBG] or ""):
        return False
    return (bool(row[SYS]) or len(row) > MORE) and not more(row).get("nr")


def times_done(done, rows, match):
    """{row index: times finished}. Two or more prove that a contract comes back. The game
    files and the log have no other mark for it."""
    out = Counter()
    for cls, n in (done or {}).items():
        i = match(cls)
        if i is not None:
            out[i] += n
    return dict(out)


# ---- standings proven by contracts you accepted yourself ------------------------------------
# A contract asks for a standing when you accept it. One shared with you doesn't. Measured on
# 4,520 accepted contracts, Dec 2025 to Dec 2026:
# - The game writes <MissionShared> with the mission id for every contract somebody shares. In 35
#   shared ones another player was in the contract before you, in none of the others.
# - After a rejoin the open contracts are announced again. The share is in the older log then
#   (62 times), so ids are compared over all sessions and only the first notice counts.
# - The wiki can list a class under another giver than the one in the log, so both must agree.
# - Hauling titles name the standing themselves: "Master Rank - Direct Bulk Cargo Haul".
SHARED_RE = re.compile(r"<MissionShared> .*?missionId\[([0-9a-fA-F-]{36})\]")
ACCEPT_RE = re.compile(r'Added notification "Contract Accepted:\s*(.*?)" \[\d+\].*?MissionId: \[([0-9a-fA-F-]{36})\]')
GEN_RE = re.compile(r"missionId \[([0-9a-fA-F-]{36})\], generator name \[([^\]]*)\], contract \[([^\]]*)\]")
RANK_RE = re.compile(r"^(?:<EM\d>)?\s*([A-Z][a-z]+)(?: Rank\b| \|)")
ACCEPT_MARKS = ("<MissionShared>", "Contract Accepted:", "CLocalMissionPhaseMarker::CreateMarker", "<Join PU>")
REJOIN_S = 120          # a notice this soon after joining a server can be an old contract
_MONTH = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


class AcceptLog:
    """Reads one Game.log line by line for the session key "accepts":
    {"own": {id: [sec, class, generator, standing named in the title or None]}, "shared": [id]}.
    ids are the first 13 characters of the mission id. sec counts from the first line."""

    def __init__(self):
        self.shared, self.own, self.kind, self.joined = {}, {}, {}, None

    def feed(self, line, stamp):
        if "CLocalMissionPhaseMarker::CreateMarker" in line:
            m = GEN_RE.search(line)
            if m:
                self.kind[m.group(1)[:13]] = (m.group(3), m.group(2))
        elif "<MissionShared>" in line:
            m = SHARED_RE.search(line)
            if m:
                self.shared[m.group(1)[:13]] = 1
        elif "<Join PU>" in line:
            self.joined = stamp
        elif "Contract Accepted:" in line:
            m = ACCEPT_RE.search(line)
            if m and m.group(2).strip("0-"):
                self.own.setdefault(m.group(2)[:13], (stamp, self.joined, m.group(1)))

    def result(self, first, sec):
        """sec(first, stamp) gives the seconds between two stamps, None for a bad one."""
        own, shared = {}, set(self.shared)
        for i, (at, joined, title) in self.own.items():
            t, since = sec(first, at), sec(joined, at) if joined else None
            if i in shared:
                continue
            if t is None or since is None or since < REJOIN_S:
                shared.add(i)           # can't tell, so it never counts, in later logs either
                continue
            m = RANK_RE.match(title)
            cls, gen = self.kind.get(i) or (None, None)
            if cls:
                own[i] = [t, cls, gen, m.group(1) if m else None]
        return {"own": own, "shared": sorted(shared)}


# ---- contracts done with others --------------------------------------------------------------
# 5.0 divides the rep of a contract between everybody in it. Measured on 2026-12-30, 74 contracts since Dec 21, ranks and
# bars read off mobiGlas: undivided the Mercenary Guild came to 8,700, divided to 4,793, mobiGlas showed 4,802.
# - <PlayerJoined> names the others, not you and not who was in it before you. Then the owner of the share and the party
#   around you count as well, and who left again: rather a few too many than too few, the count stays a minimum.
SQUAD_MARKS = ("<PlayerJoined>", "<MissionShared>", " party marker id ", "<EndMission>")
_SQ_JOIN = re.compile(r"<PlayerJoined> .*?mission_id ([0-9a-fA-F-]{36}) - player_id (\d+)")
_SQ_SHARE = re.compile(r"<MissionShared> .*?ownerId\[(\d+)\] - missionId\[([0-9a-fA-F-]{36})\]")
_SQ_NEAR = re.compile(r"(Streamed in|Streaming out) party marker id \d+\. TrackedEntityId: (\d+)")
_SQ_END = re.compile(r"<EndMission> .*?MissionId\[([0-9a-fA-F-]{36})\].*? PlayerId\[(\d+)\] CompletionType\[(\w+)\]")


class SquadLog:
    """Reads one Game.log line by line for the session key "squad": {id: people in it}, only contracts with more than
    you. One that is still open goes in too: after a rejoin its share is only in the older log. ids are the first 13
    characters of the mission id."""

    def __init__(self):
        self.members, self.near, self.out, self.me = {}, set(), {}, None

    def result(self):
        return {**{i: 1 + len(who - {self.me}) for i, who in self.members.items() if who - {self.me}}, **self.out}

    def feed(self, line):
        if "<EndMission>" in line:
            m = _SQ_END.search(line)
            if m:
                i, me = m.group(1)[:13], m.group(2)
                self.me = me
                others = self.members.pop(i, set()) - {me}
                if others and m.group(3) == "Complete":
                    self.out[i] = 1 + len(others | self.near - {me})
        elif " party marker id " in line:
            m = _SQ_NEAR.search(line)
            if m:
                (self.near.add if m.group(1) == "Streamed in" else self.near.discard)(m.group(2))
        elif "<MissionShared>" in line:
            m = _SQ_SHARE.search(line)
            if m:
                self.members.setdefault(m.group(2)[:13], set()).add(m.group(1))
        else:
            m = _SQ_JOIN.search(line)
            if m:
                self.members.setdefault(m.group(1)[:13], set()).add(m.group(2))


def finished(sessions):
    """[(time, contract class, people in it)] of every finished contract. One whose end isn't on file has its session's start."""
    out, squad = [], {}
    for s in sessions:
        for i, n in (s.get("squad") or {}).items():
            squad[i] = max(n, squad.get(i, 1))
    for s in sessions:
        left, pay = Counter(s.get("contracts_cls") or {}), s.get("pay") or {}
        for i, (sec, ok) in (pay.get("end") or {}).items():
            cls = re.sub(r"_\d+$", "", (pay.get("cls") or {}).get(i) or "")
            if ok and left[cls] > 0 and s.get("start"):
                left[cls] -= 1
                out.append((s["start"] + timedelta(seconds=sec), cls, squad.get(i, 1)))
        out += [(s.get("start"), cls, 1) for cls, n in left.items() for _ in range(n)]
    return out


def earned(done, rows, match):
    """[(time, {faction: rep})]: what each of finished() gave at least, your part of it."""
    out = []
    for at, cls, people in done:
        i = match(cls)
        if i is not None:
            out.append((at, {fac: int(low / people) for fac, (low, _) in rep_gains(rows[i]).items()}))
    return out


def generator_faction(gen, factions):
    """The faction behind a generator name ("RedWind_Hauling" -> Red Wind Linehaul), None when
    it isn't exactly one."""
    g = _squash(str(gen or "").split("_")[0])
    if len(g) < 3:
        return None
    hit = [f for f in factions if _squash(f) == g] or [f for f in factions if _squash(f).startswith(g)] \
        or [f for f in factions if len(g) >= 5 and _squash(f).endswith(g)]
    return hit[0] if len(hit) == 1 else None


def asked_standing(cls, gen, rank, index, rows, factions):
    """(faction, standing, rep) an accepted contract proves, None when that isn't certain. The title
    goes first, it is the game's own word. index: {class in lower case: row index}, exact names only."""
    fac = generator_faction(gen, factions)
    if not fac:
        return None
    steps = {n: need for n, need in factions[fac].get("l") or []}
    if rank in steps:
        return (fac, rank, steps[rank]) if steps[rank] > 0 else None
    i = index.get((cls or "").lower())
    if i is None:
        return None
    r = rows[i]
    if r[GIVER] != fac or (r[THRESHOLD] or 0) <= 0 or steps.get(r[STANDING]) != r[THRESHOLD]:
        return None
    return fac, r[STANDING], r[THRESHOLD]


def since_start(sessions, start=None):
    """The sessions to count: all of them, or from a patch on ("4.8"). A session on a build without a
    number goes by its date against the first one of that patch."""
    if start is None:
        return list(sessions)
    ver = lambda p: tuple(int(x) for x in str(p).split(".")[:2]) if re.fullmatch(r"\d+\.\d+(\.\d+)*", str(p or "")) else None
    want = ver(start)
    known = [s["start"] for s in sessions if s.get("start") and ver(s.get("patch")) and ver(s["patch"]) >= want]
    if not known:
        return []
    return [s for s in sessions if (ver(s.get("patch")) >= want if ver(s.get("patch"))
                                    else bool(s.get("start")) and s["start"] >= min(known))]


def proven_rep(sessions, rows, factions, start=None):
    """{faction: {rep, standing, at, id, by, reason}}, the highest standing an own accepted contract
    proves and the first time it did. by is "title" or "wiki".
    reason: "Master Rank Contract Accepted, May 18"."""
    index = {}
    for i, r in enumerate(rows):
        index.setdefault((r[DBG] or "").lower(), i)
    shared = {i for s in sessions for i in (s.get("accepts") or {}).get("shared") or ()}
    best, seen = {}, set()
    picked = {id(s) for s in since_start(sessions, start)}
    for s in sorted((s for s in sessions if s.get("start") and s.get("accepts")), key=lambda s: s["start"]):
        for i, (sec, cls, gen, rank) in sorted(s["accepts"]["own"].items(), key=lambda q: q[1][0]):
            if i in shared or i in seen:
                continue
            seen.add(i)
            if id(s) not in picked:
                continue
            got = asked_standing(cls, gen, rank, index, rows, factions)
            if not got or got[2] <= best.get(got[0], {"rep": 0})["rep"]:
                continue
            fac, name, need = got
            at = s["start"] + timedelta(seconds=sec)
            word = f"{name} Rank" if rank == name else name
            best[fac] = {"rep": need, "standing": name, "at": at.isoformat(timespec="seconds"), "id": cls,
                         "by": "title" if rank == name else "wiki",
                         "reason": f"{word} Contract Accepted, {_MONTH[at.month - 1]} {at.day}"}
    return best


class KnownRep(dict):
    """{faction: counted rep} with .proven beside it, see proven_rep(), and .log, see earned(). Goes wherever `counted`
    does. Kept apart, the player's own entry adds only what was earned after it."""

    def __init__(self, counted=(), proven=None, log=None):
        super().__init__(counted or {})
        self.proven, self.log = proven or {}, log

    def since(self, faction, at):
        """Rep from contracts finished after `at`, None when that can't be told."""
        if self.log is None or not at:
            return None
        try:
            at = datetime.fromisoformat(at)
            return sum(g.get(faction, 0) for t, g in self.log if t and t > at)
        except (TypeError, ValueError):
            return None


def rep_have(faction, counted, own=None):
    """(rep, source) to reckon with: the highest of the counted rep, the proven standing (KnownRep)
    and the player's own entry plus what was counted since. source: counted, proven or entry.
    An entry read off mobiGlas is what the game itself says, also when CSR had more."""
    low = (counted or {}).get(faction, 0)
    best = (low, "counted")
    p = getattr(counted, "proven", {}).get(faction)
    if p and p["rep"] > low:
        best = (p["rep"], "proven")
    e = (own or {}).get(faction)
    if e:
        later = counted.since(faction, e.get("at")) if isinstance(counted, KnownRep) else None
        mine = e["rep"] + max(0, low - e.get("counted", 0) if later is None else later)
        if mine >= best[0] or e.get("read") and not (p and p["rep"] > mine and p.get("at", "") > (e.get("at") or "")):
            best = (mine, "entry")
    return best


def standing_at(ladder, rep):
    """(standing now, (next standing, its rep) or None). ladder: [[name, min rep], ...]"""
    now, nxt = "", None
    for name, need in ladder or []:
        if rep >= need:
            now = name
        elif nxt is None:
            nxt = (name, need)
    return now, nxt


def gates(row, factions):
    """Every standing a contract asks for, [[faction, standing, rep]]. The first is the giver's, or the one of
    the only faction paid. In 5.0 many ask for a standing with a guild as well. None when a standing can't be
    tied to a faction."""
    out = [list(g) for g in more(row).get("also") or [] if g[2] > 0]
    need = row[THRESHOLD] or 0
    if need > 0 and "PLACEHOLDER" not in (row[STANDING] or ""):
        paid = [f for f in rep_gains(row) if f in factions]
        fac = row[GIVER] if row[GIVER] in factions else paid[0] if len(paid) == 1 else None
        if not fac:
            return None
        out.insert(0, [fac, row[STANDING], need])
    return out


def contract_gap(row, factions, counted, own=None):
    """(rep still missing for this contract, faction). With more than one standing the biggest gap.
    0 when it is open, None when the standing can't be tied to a faction."""
    asked = gates(row, factions)
    if asked is None:
        return None, None
    left = [(max(0, need - rep_have(fac, counted, own)[0]), fac) for fac, _, need in asked]
    return max(left, key=lambda g: g[0]) if left else (0, row[GIVER] or None)


def rep_runs(faction, rows, factions, counted, own=None, done=None, limit=None):
    """What brings a faction to its next standing:
    {faction, counted, proven, entry, have, source, standing, next, next_rep, gap,
     contracts: [{row, id, title, giver, systems, rep, rep_max, runs, done}]}
    contracts: open now and paying this faction, most rep first. runs is at most, from the lowest
    rep. gap and runs are None at the last standing. done: times_done()."""
    have, source = rep_have(faction, counted, own)
    now, nxt = standing_at((factions.get(faction) or {}).get("l"), have)
    gap = nxt[1] - have if nxt else None
    out = []
    for i, r in enumerate(rows):
        lo, hi = rep_gains(r).get(faction, (0, 0))
        if lo <= 0 or not listed(r) or contract_gap(r, factions, counted, own)[0] != 0:
            continue
        out.append({"row": i, "id": r[DBG], "title": r[TITLE], "giver": r[GIVER] or None, "systems": list(r[SYS]),
                    "rep": lo, "rep_max": hi, "runs": math.ceil(gap / lo) if gap else None,
                    "done": (done or {}).get(i, 0)})
    out.sort(key=lambda c: (-c["rep"], -c["done"], c["title"], c["id"]))
    return {"faction": faction, "counted": (counted or {}).get(faction, 0),
            "proven": getattr(counted, "proven", {}).get(faction),
            "entry": dict(own[faction]) if (own or {}).get(faction) else None, "have": have, "source": source,
            "standing": now, "next": nxt[0] if nxt else None, "next_rep": nxt[1] if nxt else None, "gap": gap,
            "contracts": out[:limit]}


# ---- the player's own rep, kept in csr_config.json as rep_own: {account: {faction: entry}} ----
REP_KEY = "rep_own"


def own_rep(cfg, account):
    """{faction: {rep, counted, at}} saved for an account, with read: True when it came off mobiGlas. Damaged entries are skipped."""
    top = (cfg or {}).get(REP_KEY)
    mine = top.get(account) if isinstance(top, dict) else None
    whole = lambda v: isinstance(v, int) and not isinstance(v, bool) and v >= 0
    return {f: {"rep": e["rep"], "counted": e["counted"] if whole(e.get("counted")) else 0,
                "at": e.get("at") if isinstance(e.get("at"), str) else None, **({"read": True} if e.get("read") is True else {})}
            for f, e in (mine.items() if isinstance(mine, dict) else ())
            if isinstance(e, dict) and whole(e.get("rep"))}


def validate_own_rep(body, factions):
    """(True, (faction, rep)) for {"faction": ..., "rep": ...}, (False, message) otherwise.
    An empty rep is None and removes the entry."""
    if not isinstance(body, dict):
        return False, "Bad request."
    fac, rep = body.get("faction"), body.get("rep")
    if not isinstance(fac, str) or fac not in factions:
        return False, "Unknown faction."
    if isinstance(rep, str):
        rep = re.sub(r"[\s,]", "", rep)
        if rep and not re.fullmatch(r"[0-9]{1,9}", rep):
            return False, "Rep must be a whole number."
        rep = int(rep) if rep else None
    if rep is None:
        return True, (fac, None)
    if isinstance(rep, bool) or not isinstance(rep, int):
        return False, "Rep must be a whole number."
    top = factions[fac].get("c") or 0
    if rep < 0 or (top and rep > top):
        return False, f"Rep must be 0 to {top:,}." if top else "Rep can't be negative."
    return True, (fac, rep)


def with_own_rep(cfg, account, faction, rep, counted=0, now=None, read=False):
    """The new value for the config's rep_own with this entry set, or removed when rep is None.
    `counted` is the counted minimum at this moment, later runs are added on top.
    read: it came off mobiGlas."""
    top = (cfg or {}).get(REP_KEY)
    top = {a: dict(v) for a, v in top.items() if isinstance(v, dict)} if isinstance(top, dict) else {}
    mine = top.setdefault(account, {})
    if rep is None:
        mine.pop(faction, None)
    else:
        mine[faction] = {"rep": int(rep), "counted": int(counted or 0),
                         "at": (now or datetime.now()).isoformat(timespec="seconds"), **({"read": True} if read else {})}
    if not mine:
        del top[account]
    return top


# ---- the next blueprint ----------------------------------------------------------------------
def blueprint_pools(bp_rows):
    """{contract class in lower case: {blueprint key: chance}}"""
    pools = defaultdict(dict)
    for b in bp_rows:
        for dbg, chance, *_ in b.get("u") or []:
            pools[(dbg or "").lower()][b["k"]] = chance
    return dict(pools)


def _best_rep_run(faction, rows, factions, counted, own):
    best = 0
    for r in rows:
        lo = rep_gains(r).get(faction, (0, 0))[0]
        if lo > best and listed(r) and contract_gap(r, factions, counted, own)[0] == 0:
            best = lo
    return best


def blueprint_paths(keys, bp_rows, rows, factions, counted, own=None, owned=(), pools=None):
    """{key: path} for these blueprints, keys without one left out. keys None: every blueprint. A path is
    the contract that gives it with the fewest runs, one new blueprint per run reckoned:
    {key, name, row, id, title, giver, systems, open, gap, faction, rep_runs, pool, missing, chance,
     pool_runs, runs, runs_most, reason}
    pool_runs is the average until this one comes, runs_most when it comes last. Both add the runs
    for the standing, runs is what to sort by."""
    pools = blueprint_pools(bp_rows) if pools is None else pools
    index, per_run, need = {(r[DBG] or "").lower(): i for i, r in enumerate(rows)}, {}, {}
    want, out = None if keys is None else set(keys), {}

    def rep_need(i):
        """(gap, faction, runs for all standings), None when it can't be told or earned. The gap is the
        one that takes the most runs."""
        asked = gates(rows[i], factions)
        if asked is None:
            return None
        left = [(max(0, q - rep_have(f, counted, own)[0]), f) for f, _, q in asked]
        left = [g for g in left if g[0]]
        if not left:
            return 0, contract_gap(rows[i], factions, counted, own)[1], 0
        for _, f in left:
            if f not in per_run:
                per_run[f] = _best_rep_run(f, rows, factions, counted, own)
            if not per_run[f]:
                return None
        runs = [math.ceil(g / per_run[f]) for g, f in left]
        gap, fac = left[runs.index(max(runs))]
        return gap, fac, sum(runs)

    for b in bp_rows:
        if want is not None and b["k"] not in want:
            continue
        best = None
        for dbg, chance, *_ in b.get("u") or []:
            i = index.get((dbg or "").lower())
            # one that is switched off in the game only when nothing else gives it
            off = i is not None and more(rows[i]).get("nr")
            if i is None or not chance or not (off and title_of(rows[i]) or listed(rows[i])):
                continue
            if i not in need:
                need[i] = rep_need(i)
            if need[i] is None:
                continue
            r, (gap, fac, rep) = rows[i], need[i]
            pool = pools.get(dbg.lower(), {})
            missing = sum(1 for k in pool if k not in owned) or 1
            avg = math.ceil((missing + 1) / 2 / chance)
            p = {"key": b["k"], "name": b["n"], "row": i, "id": r[DBG], "title": r[TITLE], "giver": r[GIVER] or None,
                 "systems": list(r[SYS]), "open": not gap, "gap": gap, "faction": fac, "rep_runs": rep,
                 "pool": len(pool), "missing": missing, "chance": chance, "pool_runs": avg, "runs": rep + avg,
                 "runs_most": rep + math.ceil(missing / chance), "off": bool(off)}
            if best is None or (p["off"], p["runs"], p["rep_runs"], p["title"], p["id"]) < \
                    (best["off"], best["runs"], best["rep_runs"], best["title"], best["id"]):
                best = p
        if best:
            best["reason"] = (f"Open now, {best['missing']} of {best['pool']} still missing" if best["open"] else
                              f"{best['gap']:,} rep to go, then {best['missing']} of {best['pool']} still missing")
            out[b["k"]] = best
    return out


def blueprint_path(key, bp_rows, rows, factions, counted, own=None, owned=(), pools=None):
    """The path of one blueprint, see blueprint_paths(). None when no listed contract gives it."""
    return blueprint_paths([key], bp_rows, rows, factions, counted, own, owned, pools).get(key)


def standings(bp_rows, rows, factions):
    """What each standing of a faction opens: {faction: [[standing, its rep, contracts, [blueprint key]]]}.
    A contract stands with its giver and with every other faction it asks a standing of. A blueprint
    counts once per faction, at the lowest standing that gives it. Standings below 0 are left out."""
    where, out = defaultdict(dict), {}
    for r in rows:
        if listed(r):
            at = where[(r[DBG] or "").lower()]
            if r[GIVER] in factions:
                at[r[GIVER]] = 0
            at.update((f, q) for f, _, q in gates(r, factions) or () if f in factions)
    n, low = Counter(x for at in where.values() for x in at.items()), {}
    for b in bp_rows:
        for dbg, chance, *_ in b.get("u") or []:
            for fac, q in (where.get((dbg or "").lower()) or {}).items() if chance else ():
                low[fac, b["k"]] = min(q, low.get((fac, b["k"]), q))
    keys = defaultdict(list)
    for (fac, k), need in low.items():
        keys[fac, need].append(k)
    for fac, f in factions.items():
        out[fac] = [[name, need, n[fac, need], keys[fac, need]] for name, need in f.get("l") or [] if need >= 0]
    return out


def next_blueprint(tracked, bp_rows, rows, factions, counted, own=None, owned=()):
    """The tracked blueprint with the fewest runs left, as blueprint_path(). On a tie the one
    tracked first. None when nothing tracked is missing or has a contract."""
    owned, best = set(owned), None
    paths = blueprint_paths([k for k in tracked or () if k not in owned], bp_rows, rows, factions, counted, own, owned)
    for key in tracked or ():
        p = paths.get(key)
        if p and (best is None or (p["off"], p["runs"]) < (best["off"], best["runs"])):
            best = p
    return best


# ---- playtime ------------------------------------------------------------------------------
def hours_per_day(sessions, days=30):
    """[["2026-12-24", hours]] from the first day played to the last, at most `days`, days without
    play as 0. A session past midnight counts on both days."""
    per = Counter()
    for s in sessions or ():
        at, left = s.get("start"), float(s.get("dur") or 0)
        if isinstance(at, str):
            try:
                at = datetime.fromisoformat(at)
            except ValueError:
                at = None
        while at and left > 0:
            midnight = datetime(at.year, at.month, at.day) + timedelta(days=1)
            part = min(left, (midnight - at.replace(tzinfo=None)).total_seconds())
            per[at.date()] += part
            at, left = midnight, left - part
    if not per:
        return []
    last = max(per)
    n = min(days, (last - min(per)).days + 1)
    return [[str(d), round(per[d] / 3600, 2)] for d in (last - timedelta(days=k) for k in range(n - 1, -1, -1))]


def playtime(sessions, days=30):
    """{"by": "patch", "rows": [[patch, hours]]} in the order played. With fewer than two patches
    {"by": "day", "rows": hours_per_day()}."""
    per, first = Counter(), {}
    for s in sessions or ():
        p, at = s.get("patch"), str(s.get("start") or "9999")
        if p and s.get("dur"):
            per[p] += s["dur"]
            first[p] = min(at, first.get(p, at))
    if len(per) < 2:
        return {"by": "day", "rows": hours_per_day(sessions, days)}
    return {"by": "patch", "rows": [[p, round(per[p] / 3600, 2)] for p in sorted(per, key=lambda p: first[p])]}
