"""Data of the Mission Plan and Places pages. No page code. `core` is the running sc_stats module, handed in
because CSR starts it as __main__.

places_gz()   every place of the three systems, once, as one compressed file for /api/places
seen()        at which of them a player's sessions were
plan()        the accepted missions as stops in order, with the player's own places and order
act()         what the two pages change, kept in csr_plan.json beside the archive
for_kestrel() the route handed over to Kestrel, part of the live view's poll

A place is a row number of sc_poi_data.py on the wire (with `rev`, so an old page can't point at another place)
and "system|body|name|x|y|z" on disk, which outlives an update of the list."""
import gzip
import json
import math
import os
import re
import threading
import time
import zlib
from collections import Counter

import sc_bodies
import sc_csr_data
import sc_livelog
import sc_plan
import sc_poi_pics
import sc_ship_log

FILE = "csr_plan.json"
KEEP_SET = 100          # missions with a place set by hand, the oldest go first
MAX_OWN = 30            # places added by hand
HERE_S = 600            # a position read off the screen counts as the start for this long
SPEED = 1025            # m/s, for the flight time next to the distance
#: planets whose turn is known: centre from the star in Gm, angle in degrees at a moment, unix seconds. See sc_slate_surf
TURN = {"Nyx I": {"c": [6.4693392197629, -3.7944254691675, 0], "h": 2.48, "a0": 346.0730602709338, "t0": 1798167655}}


# ---- every place -------------------------------------------------------------------------
def pic_key(system, name, kind=""):
    """(whose, key) of a place's picture at /api/pic?k=place. whose is "own", "similar" or "", the key is the
    one sc_poi_pics.py lists the picture under."""
    src, _ = sc_poi_pics.pic(system, name, kind)
    if src == "wiki":
        both = f"{system}|{name}"
        return "own", both if both in sc_poi_pics.EXACT else name
    if src == "type":
        return "similar", next((s for s, _ in sc_poi_pics.SERIES if name.startswith(s)), f"{kind}|{system}")
    return "", ""


def _index(seen, v):
    return seen.setdefault(v, len(seen))


def places(cat, raw=None):
    """The place list for the page, see places_gz(). raw: sc_poi_data, for what the catalog leaves out."""
    systems = list(sc_plan.SYSTEMS)
    bodies = list(cat.bodies)
    at = {b: i for i, b in enumerate(bodies)}
    types, areas, regions, pics = {}, {"": 0}, {"": 0}, {}
    extra = [r[8:11] for rows in list(raw.PLACES.values()) + list(raw.SPACE.values()) for r in rows] if raw else []
    rows, full = [], {}
    for i, p in enumerate(cat.rows):
        name = sc_csr_data.plain(p["name"])
        if name != p["name"]:
            full[i] = p["name"]
        whose, key = pic_key(p["sys"], p["name"], p["type"])
        named, qt, arr = extra[i] if extra else (1, -1, 0)
        rows.append([name, at[p["body"]] if p["body"] else -1 - systems.index(p["sys"]), _index(types, (p["type"], p["group"])),
                     *(round(v) for v in p["xyz"]), _index(areas, p["area"]), _index(regions, p["region"]), named, qt, arr,
                     {"own": 1, "similar": 2}.get(whose, 0), _index(pics, key) if whose == "similar" or key != p["name"] else -1])
    return {"s": [[k, v] for k, v in sc_plan.SYSTEMS.items()],
            "b": [[b, systems.index(v["sys"]), v.get("parent") or "", v["r"], v.get("h") or 0, v.get("c") or [0, 0, 0], sc_bodies.sizes(b)] for b, v in cat.bodies.items()],
            "t": [list(t) for t in types], "a": list(areas), "g": list(regions), "k": list(pics), "p": rows, "f": full, "turn": TURN}


_FILE = {}
_FILE_LOCK = threading.Lock()


def places_gz():
    """(rev, compressed JSON) of the place list, made once. (None, None) without sc_poi_data.py."""
    with _FILE_LOCK:
        if not _FILE:
            cat = sc_csr_data.catalog()
            if cat is None:
                return None, None
            import sc_poi_data
            d = places(cat, sc_poi_data)
            text = json.dumps(d, ensure_ascii=False, separators=(",", ":"))
            rev = "%08x" % zlib.crc32(text.encode("utf-8"))
            _FILE.update(rev=rev, gz=gzip.compress(('{"rev":"%s",' % rev + text[1:]).encode("utf-8"), 6, mtime=0))
        return _FILE["rev"], _FILE["gz"]


def places_answer(etag=None):
    """(code, body, content type, headers) for /api/places."""
    rev, gz = places_gz()
    if rev is None:
        return 404, "{}", "application/json", None
    head = {"ETag": f'"{rev}"', "Cache-Control": "no-cache"}
    if etag and rev in etag:
        return 304, b"", "application/json", head
    return 200, gz, "application/json; charset=utf-8", dict(head, **{"Content-Encoding": "gzip"})


# ---- where you were ----------------------------------------------------------------------
def match(cat, name, system=None, body=None):
    """Row number of the one place with this name, None when none or more than one fits. CSR's own names
    ("Checkmate Station", "GrimHEX") find the one of the game's files too."""
    by = cat.__dict__.get("_squashed")
    if by is None:
        by = cat._squashed = {}
        for i, p in enumerate(cat.rows):
            by.setdefault(sc_plan._squash(p["name"]), []).append(i)
    m = re.search(r"\s*\((stanton|pyro|nyx)\)$", str(name or ""), re.I)
    if m:
        name, system = name[:m.start()], m.group(1)
    key, low = sc_plan._squash(name), str(system or "").lower()
    if not key:
        return None
    for k in (key, re.sub(r"station$", "", key)):
        hits = [i for i in by.get(k, ()) if (low not in sc_plan.SYSTEMS or cat.rows[i]["sys"] == low)
                and (not body or cat.rows[i]["body"] == body)]
        if hits:
            return hits[0] if len(hits) == 1 else None
    return None


def seen(core, sessions, cat=None):
    """{row number: [sessions, first day, last day]} of the places the sessions were at. From the inventory
    requests and the place numbers of the log. A place the log can't tell from another is left out."""
    cat = sc_csr_data.catalog() if cat is None else cat
    if cat is None:
        return {}
    table = sc_ship_log.spot_table()
    where = sc_ship_log.Where(sc_ship_log.known_codes(sessions, table), table, core.place_name, {v.get("code") or b: b for b, v in cat.bodies.items()})
    out, known = {}, {}

    def once(kind, v, patch):
        k = (kind, v, patch)
        if k not in known:
            if kind == "code":
                name, system, _ = core.place_name(v, patch)
                known[k] = match(cat, name, system)
            else:
                p = where.number(v)
                known[k] = match(cat, p["name"], p["system"], p["area"] if p["area"] in cat.bodies else None) if p["name"] else None
        return known[k]
    for s in sessions:
        got = {once("code", c, s.get("patch")) for c in s.get("places") or []}
        got |= {once("number", x[1], None) for x in (s.get("shiplog") or {}).get("at") or []}
        day = s["start"].date().isoformat() if s.get("start") else None
        for i in got - {None}:
            r = out.setdefault(i, [0, day, day])
            r[0] += 1
            if day:
                r[1], r[2] = min(r[1] or day, day), max(r[2] or day, day)
    return out


# ---- where you are -----------------------------------------------------------------------
def ground_fix(body, pos, t):
    """A star-system position in Gm at the moment t as metres from the planet's centre in its own turning
    frame. None when the body's turn isn't known or the position is not near it."""
    b = TURN.get(body)
    if not b:
        return None
    x, y, z = ((pos[k] - b["c"][i]) * 1e9 for i, k in enumerate("xyz"))
    a = math.atan2(y, x) - math.radians(b["a0"] + (t - b["t0"]) / (b["h"] * 3600) * 360)
    h = math.hypot(x, y)
    return [h * math.cos(a), h * math.sin(a), z]


def here(reader, server, cat, now=None):
    """Your position as a place, read off the screen, None without a fresh one. Only for bodies whose turn is known."""
    now = time.time() if now is None else now
    for body in TURN:
        if not reader or body not in cat.bodies:
            continue
        r = cat.bodies[body]["r"] * 1000
        ground, pos = getattr(reader, "ground", None), getattr(reader, "pos", None)
        best = max((p for p in (ground, pos) if p and now - p["t"] < HERE_S and (not server or p.get("id") == server.get("shard"))),
                   key=lambda p: p["t"], default=None)
        if not best:
            continue
        xyz = [best[k] * 1000 for k in "xyz"] if best is ground else ground_fix(body, best, best["t"])
        if xyz and .9 * r < math.hypot(*xyz) < 1.25 * r:
            return {"name": "Your Position", "group": "you", "type": "", "xyz": xyz, "area": "", "region": "", "body": body,
                    "sys": cat.bodies[body]["sys"]}
    return None


# ---- the stored part ---------------------------------------------------------------------
_LOCK = threading.RLock()


def _path(core):
    return os.path.join(core.app_dir(), FILE)


def load(core):
    """{"set": {mission id: place key}, "own": [place keys], "order": [stop ids], "last": {...}, "kestrel": {...}}"""
    try:
        with open(_path(core), encoding="utf-8") as fh:
            d = json.load(fh)
    except (OSError, ValueError):
        d = {}
    d = d if isinstance(d, dict) else {}
    want = {"set": dict, "own": list, "order": list, "last": dict, "kestrel": dict}
    return {k: d[k] if isinstance(d.get(k), t) else t() for k, t in want.items()}


def save(core, store):
    p = _path(core)
    try:
        with open(p + ".tmp", "w", encoding="utf-8") as fh:
            json.dump(store, fh, ensure_ascii=False)
        os.replace(p + ".tmp", p)
        return True
    except OSError as e:
        core.cerr(f"could not save the plan: {e}")
        return False


def key_of(p):
    return "|".join([p["sys"], p["body"] or "", p["name"], *(str(round(v)) for v in p["xyz"])])


def _keys(cat):
    if "_keys" not in cat.__dict__:
        cat._keys = {key_of(p): i for i, p in enumerate(cat.rows)}
    return cat._keys


# ---- the plan ----------------------------------------------------------------------------
def lat_lon(xyz):
    r = math.hypot(*xyz) or 1
    return [round(math.degrees(math.asin(max(-1, min(1, xyz[2] / r)))), 3), round(math.degrees(math.atan2(xyz[1], xyz[0])), 3)]


def course(a, b):
    """Bearing in degrees from place a to place b on one body, None when they are the same spot."""
    (la, lo), (lb, mo) = ([math.radians(v) for v in lat_lon(p)] for p in (a, b))
    y, x = math.sin(mo - lo) * math.cos(lb), math.cos(la) * math.sin(lb) - math.sin(la) * math.cos(lb) * math.cos(mo - lo)
    return round(math.degrees(math.atan2(y, x))) % 360 if math.hypot(x, y) > 1e-7 else None


def _with_set(missions, chosen, cat):
    """The missions with the places set by hand, on the objective that has none, and which missions that were."""
    out, used, keys = [], set(), _keys(cat)
    for m in missions:
        i = keys.get(chosen.get(m["id"]))
        todo = [o for o in m["objectives"] if o["state"] == "active" and not o["optional"]]
        if i is not None and not any(o["place"] for o in todo):
            at = dict(cat.rows[i], how="set")
            last = todo[-1] if todo else {"id": "set", "text": "", "state": "active", "optional": False, "role": "other"}
            m = dict(m, objectives=[o for o in m["objectives"] if o is not last] + [dict(last, place=at, why="")])
            used.add(m["id"])
        out.append(m)
    return out, used


def _insert(order, ids, before, dist, first):
    """The player's order with the stops it doesn't know yet put where they add the least. None when it would
    deliver before the pickup."""
    out = [ids.index(i) for i in order if i in ids]
    out = list(dict.fromkeys(out))
    if not out:
        return None
    for n in (i for i in range(len(ids)) if i not in out):
        tries = [out[:k] + [n] + out[k:] for k in range(len(out) + 1)]
        ok = [t for t in tries if sc_plan._fits(t, {i: before[i] & set(t) for i in t})]
        if not ok:
            return None
        out = min(ok, key=lambda t: sc_plan._length(t, dist, first))
    return out if sc_plan._fits(out, before) else None


def _waits(stops, label):
    """{i: [names]}: what each delivery needs first, at another stop. label(j) names it."""
    out = {}
    for i, before in sc_plan._pickups_before(stops).items():
        out[i] = [label(j) for j in sorted(before)]
    return out


def _tasks(s):
    return list(dict.fromkeys("Added by You" if t["role"] == "own" else sc_csr_data._task(t) for t in s["tasks"]))


def plan(missions, start=None, store=None, cat=None):
    """The plan of sc_plan.open_missions(): {"n" accepted, "placed" with a place, "route" missions on the route,
    "body", "sys", "km", "short" (the shortest order's km), "manual", "asked": {"km", "ids"} or None when that order
    delivers before the pickup, "start", "stops": [...], "other": [...], "open": [...]}.
    A stop: {id, i: row number, name, area, group, type, xyz, ll, up (m), course, leg, sum, tasks, waits, before: [ids],
    own: added by hand, set: [missions placed by hand], mis: how many missions}."""
    cat = sc_csr_data.catalog() if cat is None else cat
    store = store or {}
    out = {"n": len(missions), "placed": 0, "route": 0, "body": None, "sys": None, "km": 0, "short": 0, "manual": False, "asked": None,
           "start": None, "stops": [], "other": [], "open": [], "speed": SPEED}
    if cat is None:
        out["open"] = [{"mission": m["id"], "title": m["title"], "text": ""} for m in missions]
        return out
    keys = _keys(cat)
    missions, by_hand = _with_set(missions, store.get("set") or {}, cat)
    stops, left = sc_plan.mission_stops(missions)
    out["placed"], out["open"] = len(missions) - len(left), [{k: x[k] for k in ("mission", "title", "text")} for x in left]
    for k in store.get("own") or []:
        if k not in keys:
            continue
        p, task = cat.rows[keys[k]], {"mission": None, "title": None, "objective": k, "text": "", "role": "own", "cargo": None}
        s = next((s for s in stops if key_of(s["place"]) == k), None)
        if s:
            s["tasks"].append(task)
        else:
            stops.append({"place": p, "tasks": [task]})
    if not stops:
        return out
    where = lambda p: (p["sys"], p["body"])
    if start and (not start["body"] or not any(where(s["place"]) == where(start) for s in stops)):
        start = None
    best = sc_plan.plan_route(stops, start, cat=cat)
    home = (best["sys"], best["body"]) if best["body"] else None
    route = sc_plan._split([s for s in stops if home and where(s["place"]) == home])
    away = [s for s in stops if not home or where(s["place"]) != home]
    count, ids = Counter(), []
    for s in route:
        k = key_of(s["place"])
        count[k] += 1
        ids.append(k if count[k] == 1 else f"{k}|{count[k]}")
    sig = lambda s: (key_of(s["place"]), tuple((t["mission"], t["objective"]) for t in s["tasks"]))
    num = {sig(s): i for i, s in enumerate(route)}
    order = [num[sig(s)] for s in best["stops"]]
    before = sc_plan._pickups_before(route)
    r = cat.bodies[home[1]]["r"] if home else 1
    spots = [s["place"] for s in route]
    dist = [[sc_plan.ground_km(a, b, r) for b in spots] for a in spots]
    first = [sc_plan.ground_km(start, p, r) if start else 0.0 for p in spots]
    own = _insert(store.get("order") or [], ids, before, dist, first) if store.get("order") else None
    if own and own != order:
        order, out["manual"] = own, True
    given = list(range(len(route)))
    nth = {i: n for n, i in enumerate(order, 1)}
    everything = route + away
    waits = _waits(everything, lambda j: f"Stop {nth[j]}" if j < len(route) else sc_csr_data.plain(everything[j]["place"]["name"]))

    def row(s, i):
        p = s["place"]
        k = key_of(p)
        return {"id": ids[i] if i < len(route) else k, "i": keys.get(k), "name": sc_csr_data.plain(p["name"]), "area": p["area"], "group": p["group"],
                "type": p["type"], "body": p["body"], "sys": p["sys"], "tasks": _tasks(s), "waits": waits.get(i, []),
                "own": any(t["role"] == "own" for t in s["tasks"]), "mis": len({t["mission"] for t in s["tasks"] if t["mission"]}),
                "set": [t["mission"] for t in s["tasks"] if t["mission"] in by_hand], "titles": list(dict.fromkeys(t["title"] for t in s["tasks"] if t["title"]))}

    def ground(p):
        return {"xyz": [round(v) for v in p["xyz"]], "ll": lat_lon(p["xyz"]), "up": round(math.hypot(*p["xyz"]) - r * 1000)}
    total, prev = 0.0, None
    for i in order:
        leg = first[i] if prev is None else dist[prev][i]
        total += leg
        was = start if prev is None else spots[prev]
        out["stops"].append(dict(row(route[i], i), **ground(spots[i]), leg=round(leg, 1), sum=round(total, 1),
                                 course=course(was["xyz"], spots[i]["xyz"]) if was else None, before=[ids[j] for j in sorted(before[i])]))
        prev = i
    out.update(body=best["body"], sys=best["sys"], km=round(total, 1), short=best["km"],
               route=len({t["mission"] for s in route for t in s["tasks"] if t["mission"]}),
               other=[row(s, len(route) + n) for n, s in enumerate(away)])
    if len(route) > 1 or (route and start):
        if sc_plan._fits(given, before):
            at, sums = 0.0, []
            for n, i in enumerate(given):
                at += (dist[given[n - 1]][i] if n else first[i])
                sums.append([nth[i], round(at, 1)])
            out["asked"] = {"km": round(at, 1), "seq": sums}
    if start:
        out["start"] = dict({"name": sc_csr_data.plain(start["name"]), "area": start["area"], "group": start["group"], "type": start["type"],
                             "i": keys.get(key_of(start)), "you": start["group"] == "you"}, **ground(start))
    return out


# ---- live, last known, changes -----------------------------------------------------------
def _open(core, log, cat):
    rows, facs = (core.MIS.rows, core.MIS.factions) if core.MIS.ok else ([], {})
    return sc_plan.open_missions(log, rows, core._mis_match, facs, cat)


def _start(core, state, cat):
    you = here(getattr(core, "_SHARD_READER", None), state.get("server"), cat)
    if you:
        return you
    i = match(cat, state.get("place")) if state.get("place") else None
    return dict(cat.rows[i]) if i is not None else None


_REPLAY = {"at": None}


def _from_log(core, store, cat):
    """The missions still open when the last game ended, from its log. Read once per log."""
    best = None
    for d in list(core._CHANNEL_DIRS.values()):
        p = os.path.join(d, "Game.log")
        try:
            best = max(best or (0, ""), (os.path.getmtime(p), p))
        except (OSError, TypeError):
            continue
    if not best or best[0] <= (store["last"].get("at") or 0) or best == _REPLAY["at"]:
        return None
    _REPLAY["at"] = best
    tail = sc_livelog.LiveTail(lambda: best[1], lambda code: core.place_name(code)[0])
    tail.poll()
    return {"at": best[0], "missions": _open(core, tail.missions(), cat), "start": _start(core, dict(tail.state(), server=None), cat)}


def current(core, live, state=None, log=None):
    """The plan now: {"live", "at" (unix seconds, of the last known plan), "kestrel": may the button show, "sent": what
    Kestrel has, ...plan()}. live: the game runs, state and log are sc_livelog's then."""
    cat = sc_csr_data.catalog()
    with _LOCK:
        store = load(core)
        if cat is None:
            return dict(plan([]), live=live, at=None, rev=None, kestrel=False, sent=None)
        if live:
            now = {"at": time.time(), "missions": _open(core, log or {}, cat), "start": _start(core, state or {}, cat)}
            old = store["last"]
            if now["missions"] and (now["missions"] != old.get("missions") or (now["start"] != old.get("start") and now["at"] - (old.get("at") or 0) > 60)):
                store["last"] = now
                save(core, store)
            last = now
        else:
            new = _from_log(core, store, cat)
            if new and new["missions"]:
                store["last"] = new
                save(core, store)
            last = store["last"]
        return dict(plan(last.get("missions") or [], last.get("start"), store, cat), live=live, at=None if live else last.get("at"),
                    rev=places_gz()[0], kestrel=kestrel_shows(), sent=_sent(store["kestrel"]))


def _place(body, cat):
    """The key of the place a page means, None when its list is another one."""
    i = body.get("i")
    ok = body.get("rev") == places_gz()[0] and isinstance(i, int) and not isinstance(i, bool) and 0 <= i < len(cat.rows)
    return key_of(cat.rows[i]) if ok else None


def act(core, body, now):
    """One change from the page. body: {"do", ...}, now(): the plan as it is then. {"ok": True, "plan"} or {"ok": False, "error"}.
      set {mission, i, rev}   unset {mission}     the place of a mission without one
      add {i, rev}            remove {id}         a place of your own
      order {ids}             shortest            the order by hand, back to the shortest
      kestrel {i, rev}        kestrel             one place, or the plan, handed to Kestrel
      kestrel_off                                 take it back"""
    body = body if isinstance(body, dict) else {}
    do, cat = body.get("do"), sc_csr_data.catalog()
    if cat is None:
        return {"ok": False, "error": "The place list is missing."}
    here_now = now() if do == "kestrel" and "i" not in body else None
    with _LOCK:
        s = load(core)
        mid = body.get("mission")
        if do in ("set", "add") or (do == "kestrel" and "i" in body):
            k = _place(body, cat)
            if k is None:
                return {"ok": False, "error": "The place list changed. Reload the page."}
        if do == "set":
            if not isinstance(mid, str) or len(mid) > 60 or not sc_livelog.real_mid(mid) or re.fullmatch(r"n\d+", mid):
                return {"ok": False, "error": "The log doesn't tell this mission apart from others."}
            s["set"].pop(mid, None)
            s["set"][mid] = k
            s["set"] = dict(list(s["set"].items())[-KEEP_SET:])
        elif do == "unset":
            s["set"].pop(mid if isinstance(mid, str) else None, None)
        elif do == "add":
            if k not in s["own"]:
                if len(s["own"]) >= MAX_OWN:
                    return {"ok": False, "error": f"{MAX_OWN} places are the most."}
                s["own"].append(k)
        elif do == "remove":
            s["own"] = [k for k in s["own"] if k != body.get("id")]
        elif do == "order":
            ids = body.get("ids")
            if not isinstance(ids, list) or not all(isinstance(i, str) and len(i) < 300 for i in ids) or len(ids) > 200:
                return {"ok": False, "error": "Bad request."}
            s["order"] = ids
        elif do == "shortest":
            s["order"] = []
        elif do == "kestrel":
            stops = [_kestrel_stop(dict(cat.rows[_keys(cat)[k]]), cat)] if "i" in body else [
                _kestrel_stop(dict(cat.rows[_keys(cat)[_stop_key(x["id"])]]), cat, x) for x in here_now["stops"] + here_now["other"]]
            if not stops:
                return {"ok": False, "error": "The plan is empty."}
            s["kestrel"] = {"at": round(time.time()), "stops": stops}
        elif do == "kestrel_off":
            s["kestrel"] = {}
        else:
            return {"ok": False, "error": "Bad request."}
        if not save(core, s):
            return {"ok": False, "error": "Not saved."}
        _SENT.clear()
    return {"ok": True, "plan": now()}


# ---- Kestrel -----------------------------------------------------------------------------
_SENT = {}


def kestrel_shows():
    """Whether Kestrel draws the route: sc_slate.SHOWS_ROUTE. The pages show no button before it does."""
    try:
        import sc_slate
        return bool(getattr(sc_slate, "SHOWS_ROUTE", False))
    except ImportError:
        return False


def _stop_key(sid):
    """A stop's place key without the number of the second visit."""
    return "|".join(sid.split("|")[:6])


def _kestrel_stop(p, cat, stop=None):
    on = p["body"]
    out = {"name": sc_csr_data.plain(p["name"]), "marker": p["name"], "type": p["type"], "area": p["area"], "system": p["sys"], "body": on,
           "xyz": [round(v) for v in p["xyz"]], "ll": lat_lon(p["xyz"]) if on else None,
           "up": round(math.hypot(*p["xyz"]) - cat.bodies[on]["r"] * 1000) if on else None}
    stop = stop or {}
    return dict(out, task=", ".join(stop.get("tasks") or []), leg=stop.get("leg"), sum=stop.get("sum"), course=stop.get("course"))


def _sent(route):
    return {"at": route["at"], "ids": ["|".join([p["system"], p["body"] or "", p["marker"], *map(str, p["xyz"])]) for p in route["stops"]]} if route.get("stops") else None


def for_kestrel(core):
    """The route for Kestrel or None: {"rev", "at" (unix seconds), "stops": [{name, marker (the game's name), type, area, system,
    body (None in space), xyz (metres from the body's centre in its turning frame, in space from the star), ll ([lat, lon]),
    up (m), task, leg and sum (km), course (degrees)}]}. In memory until it changes."""
    with _LOCK:
        if "route" not in _SENT:
            r = load(core)["kestrel"]
            _SENT["route"] = dict(r, rev=str(r["at"])) if r.get("stops") else None
        return _SENT["route"]
