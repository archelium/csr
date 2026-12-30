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

import sc_air
import sc_biomes
import sc_bodies
import sc_csr_data
import sc_csr_weather
import sc_hold
import sc_livelog
import sc_plan
import sc_poi_made
import sc_poi_pics
import sc_route
import sc_services
import sc_ship_log
import sc_sites
import sc_where

FILE = "csr_plan.json"
KEEP_SET = 100          # missions with a place set by hand, the oldest go first
MAX_OWN = 30            # places added by hand
HERE_S = 600            # a position read off the screen counts as the start for this long
HOLD_S = 60             # a new order has to save this much, or the stops would change places while you fly
#: every planet and moon: centre from the star in Gm, hours per turn, angle in degrees at a moment in unix seconds, None while unknown
TURN = {n: {"c": b["c"], "h": b["h"], "a0": a, "t0": t} for n, b in sc_where.BODIES.items() for a, t in (sc_where.sun_turns().get(n, (None, 0)),)}


# ---- every place -------------------------------------------------------------------------
def pic_key(system, name, kind="", made=""):
    """(whose, key) of a place's picture at /api/pic. whose is "own", "made", "similar" or "". The key is the one
    sc_poi_pics.py lists the photo under (k=place), for "made" the picture's number (k=made, sc_poi_made.py)."""
    src, _ = sc_poi_pics.pic(system, name, kind)
    if src == "wiki":
        both = f"{system}|{name}"
        return "own", both if both in sc_poi_pics.EXACT else name
    if made:
        return "made", made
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
    made = sc_poi_made.rows(raw) if raw else []
    rows, full, offers = [], {}, {}
    ground = [g for b, L in raw.PLACES.items() for g in sc_biomes.biomes(b, L)] if raw else []
    kinds = {}
    biome = {i: [_index(kinds, g[0]), int(g[1])] for i, g in enumerate(ground) if g}
    warm = [w for b, L in raw.PLACES.items() for w in sc_csr_weather.days(b, L, raw.BODIES[b]["r"])] if raw else []
    for i, p in enumerate(cat.rows):
        got = sc_services.SERVICES.get(p["sys"], {}).get(p["body"] or "", {}).get(p["name"])
        if got:
            offers[i] = got
        name = sc_csr_data.plain(p["name"])
        if name != p["name"]:
            full[i] = p["name"]
        whose, key = pic_key(p["sys"], p["name"], p["type"], made[i] if made else "")
        named, qt, arr = extra[i] if extra else (1, -1, 0)
        rows.append([name, at[p["body"]] if p["body"] else -1 - systems.index(p["sys"]), _index(types, (p["type"], p["group"])),
                     *(round(v) for v in p["xyz"]), _index(areas, p["area"]), _index(regions, p["region"]), named, qt, arr,
                     {"own": 1, "similar": 2, "made": 3}.get(whose, 0), _index(pics, key) if whose in ("similar", "made") or key != p["name"] else -1])
    return {"s": [[k, v] for k, v in sc_plan.SYSTEMS.items()],
            "b": [[b, systems.index(v["sys"]), v.get("parent") or "", v["r"], v.get("h") or 0, v.get("c") or [0, 0, 0], sc_bodies.sizes(b)] for b, v in cat.bodies.items()],
            "t": [list(t) for t in types], "a": list(areas), "g": list(regions), "k": list(pics), "p": rows, "f": full, "v": offers, "turn": TURN,
            "e": list(kinds), "m": biome, "air": sc_air.AIR, "w": {i: w for i, w in enumerate(warm) if w},
            **_plans(cat, made)}


def _plans(cat, made):
    """{"d": rows with a site plan, "fp": those that have floors to go through}. The others are only seen from above."""
    both, floors = [], []
    for i, k in enumerate(made):
        p = cat.rows[i]
        s, lib = sc_sites.load()["sites"].get(k[1:]) if sc_sites.has(k) else None, sc_sites.plans
        if s is None:
            s, lib = sc_sites.outpost_of(p["body"], p["xyz"]), sc_sites.outposts
        inner = s is None and bool(sc_sites.inside_of(p["body"] or p["sys"], p["xyz"]))
        if s is not None or inner:
            both.append(i)
            if inner or any(h[0] in lib()["floors"] for h in s["h"]):
                floors.append(i)
    return {"d": both, "fp": floors}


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
            _FILE.update(rows=cat.rows, site=set(d["d"]) - set(d["fp"]), floor=set(d["fp"]), rev=rev, gz=gzip.compress(('{"rev":"%s",' % rev + text[1:]).encode("utf-8"), 6, mtime=0))
        return _FILE["rev"], _FILE["gz"]


def plan_of(p):
    """What CSR has of this place of the list: "floor" a site plan with floors, "site" one from above, else ''."""
    i = p.get("i")
    if i is None or not places_gz()[0] or not 0 <= i < len(_FILE["rows"]) or list(_FILE["rows"][i]["xyz"]) != list(p.get("xyz") or ()):
        return ""
    return "site" if i in _FILE["site"] else "floor" if i in _FILE["floor"] else ""


def places_answer(etag=None):
    """(code, body, content type, headers) for /api/places."""
    rev, gz = places_gz()
    if rev is None:
        return 404, "{}", "application/json", None
    head = {"ETag": f'"{rev}"', "Cache-Control": "no-cache"}
    if etag and rev in etag:
        return 304, b"", "application/json", head
    return 200, gz, "application/json; charset=utf-8", dict(head, **{"Content-Encoding": "gzip"})


def site_answer(q):
    """(code, body) for /api/site?i=ROW&rev=REV, what the game files say about one site. The rev of the place list
    keeps an old page from asking for another place."""
    cat = sc_csr_data.catalog()
    rev, _ = places_gz()
    try:
        i = int(q.get("i", ""))
        p = cat.rows[i] if cat and q.get("rev") == rev and i >= 0 else None
    except (ValueError, IndexError):
        p = None
    if p:
        import sc_poi_data
        made = sc_poi_made.rows(sc_poi_data)
        s = sc_sites.site(made[i] if made else "", p["xyz"]) or sc_sites.outpost(p["body"], p["xyz"]) or sc_sites.inside(p["body"] or p["sys"], p["xyz"])
        if s:
            s["key"] = made[i] if made else ""
            s["pads"] = [[*q, sc_csr_data.fits(q[0], q[1])] for q in s.get("pads", ())]
            return 200, json.dumps(s, ensure_ascii=False, separators=(",", ":"))
    return 404, "{}"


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
    requests, the place numbers of the log and the objectives that sent them there. A place the log can't tell from another is left out."""
    cat = sc_csr_data.catalog() if cat is None else cat
    if cat is None:
        return {}
    table = sc_ship_log.spot_table()
    where = sc_ship_log.Where(sc_ship_log.known_codes(sessions, table), table, core.place_name, {v.get("code") or b: b for b, v in cat.bodies.items()})
    out, known = {}, {}

    def once(kind, v, patch):
        k = (kind, v, patch)
        if k not in known:
            if kind == "name":
                known[k] = match(cat, v)
            elif kind == "code":
                name, system, _ = core.place_name(v, patch)
                known[k] = match(cat, name, system)
            else:
                p = where.number(v)
                known[k] = match(cat, p["name"], p["system"], p["area"] if p["area"] in cat.bodies else None) if p["name"] else None
        return known[k]
    for s in sessions:
        got = {once("code", c, s.get("patch")) for c in s.get("places") or []}
        got |= {once("number", x[1], None) for x in (s.get("shiplog") or {}).get("at") or []}
        got |= {once("name", n, None) for n in s.get("reached") or []}
        day = s["start"].date().isoformat() if s.get("start") else None
        for i in got - {None}:
            r = out.setdefault(i, [0, day, day])
            r[0] += 1
            if day:
                r[1], r[2] = min(r[1] or day, day), max(r[2] or day, day)
    return out


# ---- where you are -----------------------------------------------------------------------
def here(reader, server, cat, now=None):
    """Your position as a place, read off the screen or from /showlocation, None without a fresh one."""
    p, now = getattr(reader, "ground", None), time.time() if now is None else now
    if not p or p["body"] not in cat.bodies or now - p["t"] >= HERE_S and p["t"] != getattr(reader, "kept", None) or server and p.get("id") != server.get("shard"):
        return None
    return {"name": "Your Position", "group": "you", "type": "", "xyz": [p[k] * 1000 for k in "xyz"], "area": "", "region": "",
            "body": p["body"], "sys": cat.bodies[p["body"]]["sys"]}


# ---- the stored part ---------------------------------------------------------------------
_LOCK = threading.RLock()


def _path(core):
    return os.path.join(core.app_dir(), FILE)


def load(core):
    """{"set": {mission id: place key}, "own": [place keys], "order": [stop ids], "last": {...}, "kestrel": {...}, "used": 1 once a route went to Kestrel}"""
    try:
        with open(_path(core), encoding="utf-8") as fh:
            d = json.load(fh)
    except (OSError, ValueError):
        d = {}
    d = d if isinstance(d, dict) else {}
    want = {"set": dict, "own": list, "order": list, "last": dict, "kestrel": dict, "used": int}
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


def plan(missions, start=None, store=None, cat=None, ship=None, hold=None, holds=None):
    """One order for every stop of sc_plan.open_missions(), over ground, through space and into other systems: {"n" accepted,
    "placed" with a place, "route" missions on the route, "s" (seconds), "short" (the shortest order's), "manual", "asked":
    {"s", "seq": [[stop, seconds]]} or None when that order delivers before the pickup, "ship", "fuel" (% of its quantum
    tank), "cls": {mission id: contract class}, "names": {mission id: title}, "body" (the first stop's, for the map), "sys", "start", "stops": [...], "open": [...]}.
    A stop: {id, i: row number, name, area, group, type, body, sys, zone, xyz, ll, up (m), course, km or gm of the way there,
    via: the gateway passed, fuel (%), s, at: seconds from the start, un, lo: [[SCU, goods, mission id]], on: SCU on board after it, tasks,
    waits, before: [ids], own: added by hand, mids: its missions, set: the ones placed by hand, mis: how many missions}.
    ship: its class. hold: the order shown so far, it stays while a new one saves less than HOLD_S.
    holds: the sizes of ships' holds the player gave. "hold" is sc_hold.for_plan()."""
    cat = sc_csr_data.catalog() if cat is None else cat
    store = store or {}
    out = {"n": len(missions), "placed": 0, "route": 0, "body": None, "sys": None, "s": 0, "short": 0, "manual": False, "asked": None,
           "ship": None, "fuel": None, "hold": None, "cls": {m["id"]: m["cls"] for m in missions if m.get("cls")}, "names": {m["id"]: m["title"] for m in missions}, "start": None, "stops": [], "open": []}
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
    ways = sc_route.Ways(cat, ship)

    def spot(p):
        on = p["body"]
        return {"xyz": [round(v) for v in p["xyz"]], "ll": lat_lon(p["xyz"]) if on else None, "up": round(ways.up_km(p) * 1000) if on else None}

    if start:
        out["start"] = dict({"name": sc_csr_data.plain(start["name"]), "area": start["area"], "group": start["group"], "type": start["type"], "body": start["body"],
                             "sys": start["sys"], "zone": ways.zone(start), "i": keys.get(key_of(start)), "you": start["group"] == "you"}, **spot(start))
    if not stops:
        return out
    route = sc_plan._split(stops)
    count, ids = Counter(), []
    for s in route:
        k = key_of(s["place"])
        count[k] += 1
        ids.append(k if count[k] == 1 else f"{k}|{count[k]}")
    order, dist, first, before = sc_route.order(route, start, ways)
    cost = lambda o: sc_plan._length(o, dist, first)
    out["short"] = round(cost(order))
    own = _insert(store["order"], ids, before, dist, first) if store.get("order") else None
    if own and own != order:
        order, out["manual"] = own, True
    elif hold and set(hold) == set(ids):
        old = [ids.index(i) for i in hold]
        if sc_plan._fits(old, before) and cost(old) - cost(order) < HOLD_S:
            order = old
    nth = {i: n for n, i in enumerate(order, 1)}
    waits = _waits(route, lambda j: f"Stop {nth[j]}")
    load = sc_route.cargo(missions, route, order)
    out["hold"] = sc_hold.for_plan([route[i] for i in order], missions, ship, holds)

    total, was, gas = 0.0, start, 0.0
    for i, box in zip(order, load):
        s, p, k = route[i], route[i]["place"], key_of(route[i]["place"])
        leg = ways.leg(was, p) if was else {"km": None, "gm": None, "s": None, "via": None}
        total += leg["s"] or 0
        fuel = ways.fuel(leg["gm"])
        gas = None if gas is None or (leg["gm"] and fuel is None) else gas + (fuel or 0)
        out["stops"].append({
            "id": ids[i], "i": keys.get(k), "name": sc_csr_data.plain(p["name"]), "area": p["area"], "group": p["group"], "type": p["type"],
            "body": p["body"], "sys": p["sys"], "zone": ways.zone(p), **spot(p), "course": course(was["xyz"], p["xyz"]) if leg["km"] is not None else None,
            "km": None if leg["km"] is None else round(leg["km"], 1), "gm": None if leg["gm"] is None else round(leg["gm"], 6),
            "via": leg["via"] and sc_csr_data.plain(leg["via"]), "fuel": None if fuel is None else round(fuel, 1),
            "s": None if leg["s"] is None else round(leg["s"]), "at": round(total), **(box or {"un": [], "lo": [], "on": None}),
            "tasks": _tasks(s), "later": 0, "waits": waits.get(i, []), "before": [ids[j] for j in sorted(before[i])],
            "own": any(t["role"] == "own" for t in s["tasks"]), "mis": len({t["mission"] for t in s["tasks"] if t["mission"]}),
            "mids": list(dict.fromkeys(t["mission"] for t in s["tasks"] if t["mission"])), "set": [t["mission"] for t in s["tasks"] if t["mission"] in by_hand], "titles": list(dict.fromkeys(t["title"] for t in s["tasks"] if t["title"]))})
        was = p
    for m in missions:                                  # said at the mission's last stop
        last = next((s for s in reversed(out["stops"]) if m["id"] in s["mids"]), None)
        if last:
            last["later"] += m.get("later") or 0
    head = route[order[0]]["place"]
    out.update(body=head["body"], sys=head["sys"], s=round(total), ship=ways.drive["ship"], fuel=None if gas is None else round(gas, 1),
               route=len({t["mission"] for s in route for t in s["tasks"] if t["mission"]}))
    if len(route) > 1 and sc_plan._fits(list(range(len(route))), before):
        at, seq = 0.0, []
        for n in range(len(route)):
            at += dist[n - 1][n] if n else first[n]
            seq.append([nth[n], round(at)])
        if at < sc_route.FAR_S:
            out["asked"] = {"s": round(at), "seq": seq}
    return out


GLOBE_POINTS = 420


def accepted(p, match=None):
    """[[row of the mission list or None, title]] of the accepted missions, for the blueprint they give"""
    names, cls = p.get("names") or {}, p.get("cls") or {}
    return [[match(cls[i]) if match and i in cls else None, t] for i, t in names.items()]


def brief(p, cat=None, match=None):
    """plan() for the small box on What's Next: the same stops in the same order. {"n", "placed", "live", "at", "s", "less" (seconds
    shorter than as accepted, None when that can't be flown), "systems", "start", "stops": [{name, s, task, more, with a plan: i its row, plan "site" or "floor"}], "body": the first
    stop's, "acc": [[row of the mission list or None, title]] of every accepted one, "route": unit vectors of the stops there, "globe": [unit vectors], "open": [titles without a place]}"""
    cat = sc_csr_data.catalog() if cat is None else cat
    unit = lambda v: [round(x / (math.hypot(*v) or 1) * 1000) for x in v]
    out = {"n": p["n"], "placed": p["placed"], "live": p.get("live", True), "at": p.get("at"), "s": p["s"], "less": p["asked"]["s"] - p["s"] if p["asked"] else None,
           "systems": len({s["sys"] for s in p["stops"]}), "start": p["start"] and p["start"]["name"], "body": p["body"], "acc": accepted(p, match), "route": [], "globe": [],
           "stops": [], "open": [m["title"] for m in p["open"]]}
    for s in p["stops"]:
        what = s["tasks"] if s["un"] or s["lo"] or not s["titles"] else s["titles"]
        out["stops"].append({"name": s["name"], "s": s["s"], "task": what[0] if what else "", "more": max(0, len(what) - 1), **({"i": s["i"], "plan": has} if (has := plan_of(s)) else {})})
    if p["body"] and cat:
        out["route"] = [unit(s["xyz"]) for s in ([p["start"]] if p["start"] else []) + p["stops"] if s["body"] == p["body"]]
        pts = [r["xyz"] for r in cat.rows if r["body"] == p["body"]]
        out["globe"] = [unit(v) for v in pts[::max(1, math.ceil(len(pts) / GLOBE_POINTS))]]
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
_HOLD = {"ids": None}           # the order shown last while the game runs


def _ship(core):
    """Class of the ship you fly or flew last, None when CSR never saw one."""
    try:
        return core._slate_last_ship(None)["vehicle"]["state"]["class_name"]
    except (AttributeError, KeyError, TypeError):
        return None


def _from_log(core, store, cat):
    """Where the last game ended, from its log. Read once per log."""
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
    return {"at": best[0], "start": _start(core, dict(tail.state(), server=None), cat), "ship": _ship(core)}


def current(core, live, state=None, log=None):
    """The plan now: {"live", "at" (unix seconds, of the last known plan), "kestrel": may the button show, "sent": what
    Kestrel has, ...plan()}. live: the game runs, state and log are sc_livelog's then."""
    cat = sc_csr_data.catalog()
    with _LOCK:
        store = load(core)
        if cat is None:
            return dict(plan([]), live=live, at=None, rev=None, kestrel=False, sent=None)
        if live:
            now = {"at": time.time(), "missions": _open(core, log or {}, cat), "start": _start(core, state or {}, cat), "ship": _ship(core)}
            old = store["last"]
            if now["missions"] != (old.get("missions") or []) or (now["start"] and (now["start"] != old.get("start") and now["at"] - (old.get("at") or 0) > 60)):
                store["last"] = dict(now, start=now["start"] or old.get("start"))
                save(core, store)
            last = now
        else:
            new = _from_log(core, store, cat)
            if new and new["start"]:
                store["last"] = new
                save(core, store)
            last = dict(store["last"], missions=[])         # logging off ends every mission
        p = plan(last.get("missions") or [], last.get("start"), store, cat, last.get("ship"), _HOLD["ids"] if live else None, core.load_config().get("holds"))
        if p["hold"] and p["hold"]["ship"]:
            p["hold"]["ship"]["name"] = core.ship_namer()(last["ship"]) or p["ship"] or ""
        _HOLD["ids"] = [x["id"] for x in p["stops"]] if live and not p["manual"] else None
        return dict(p, live=live, at=None if live else last.get("at"),
                    rev=places_gz()[0], kestrel=kestrel_shows(), used=bool(store["used"] or store["kestrel"]), sent=_sent(store["kestrel"]))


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
      kestrel_off                                 take it back
      hold {cls, scu}                             how much a ship holds, null to forget it"""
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
            if "i" not in body and not here_now["stops"]:
                return {"ok": False, "error": "The plan is empty."}
            s["used"] = 1
            s["kestrel"] = dict({"at": round(time.time())}, **({"stops": [_kestrel_stop(dict(cat.rows[_keys(cat)[k]]), cat)]} if "i" in body else {"plan": 1}))
        elif do == "kestrel_off":
            s["kestrel"] = {}
        elif do == "hold":
            own = sc_hold.set_own(core.load_config().get("holds"), body.get("cls") if isinstance(body.get("cls"), str) else None, body.get("scu"))
            if own is None:
                return {"ok": False, "error": "Not a size in SCU."}
            if not core.update_config(holds=own):
                return {"ok": False, "error": "Not saved."}
        else:
            return {"ok": False, "error": "Bad request."}
        if not save(core, s):
            return {"ok": False, "error": "Not saved."}
        _SENT.clear()
    return {"ok": True, "plan": now()}


# ---- Kestrel -----------------------------------------------------------------------------
_SENT = {}


def take_off(core):
    """Take the plan's or a place's route off Kestrel, another one was handed over."""
    with _LOCK:
        s = load(core)
        if s["kestrel"]:
            s["kestrel"] = {}
            save(core, s)
        _SENT.clear()


def kestrel_shows():
    """Whether Kestrel draws the route: sc_slate.SHOWS_ROUTE. The pages show no button before it does."""
    try:
        import sc_slate
        return bool(getattr(sc_slate, "SHOWS_ROUTE", False))
    except ImportError:
        return False


def _kestrel_stop(p, cat):
    on = p["body"]
    out = {"name": sc_csr_data.plain(p["name"]), "marker": p["name"], "type": p["type"], "area": p["area"], "system": p["sys"], "body": on,
           "xyz": [round(v) for v in p["xyz"]], "ll": lat_lon(p["xyz"]) if on else None,
           "up": round(math.hypot(*p["xyz"]) - cat.bodies[on]["r"] * 1000) if on else None}
    return dict(out, task="", zone=on or sc_plan.SYSTEMS.get(p["sys"], ""))


def _sent(route):
    return {"at": route["at"], "ids": ["|".join([p["system"], p["body"] or "", p["marker"], *map(str, p["xyz"])]) for p in route["stops"]]} if route.get("stops") else {"at": route["at"], "plan": True} if route.get("plan") else None


FOLLOW_S = 2                    # how often Kestrel's plan is worked out again
THERE_KM = 2                    # this close you are at a place of your own
_FOLLOW = {"t": 0, "route": None, "busy": False, "been": set()}


def mission_places(state, cat, last={}):
    """{mission id: {name, area, body, sys, xyz}}: where each open mission sends you now, from the game's marker where it drew one.
    Many places share a name (237 campsites on Nyx I), so the name alone is not enough. Worked out again only when something changed."""
    if not cat:
        return {}
    key = repr([(c.get("mid"), c.get("status"), [(o.get("text"), o.get("state"), o.get("pos")) for o in c.get("objectives") or []], c.get("marks"))
                for c in (state or {}).get("contracts") or []])
    if last.get("key") != key:
        out = {}
        for m in sc_plan.open_missions(state, cat=cat):
            p = next((o["place"] for o in m["objectives"] if o["state"] == "active" and not o["optional"] and o["place"]), None)
            if p and p["how"] == "marker":
                out[m["id"]] = {k: p[k] for k in ("name", "area", "body", "sys", "xyz")}
        last.update(key=key, out=out)
    return last["out"]


def follow(p, cat, been):
    """Kestrel's side of a plan(): the stops still ahead, None when there are none or the game is off. A mission's stop goes
    with its objective, one of your own once you were there. been: ids of those, kept by the caller."""
    if not p.get("live") or not p["stops"]:
        return None
    at = p["start"]
    for s in p["stops"]:
        if s["own"] and not s["mis"] and at and s["body"] == at["body"] and s["sys"] == at["sys"] and (
                s["i"] is not None and s["i"] == at["i"] or s["body"] and sc_plan.ground_km(s, at, cat.bodies[s["body"]]["r"]) < THERE_KM):
            been.add(s["id"])
    been &= {s["id"] for s in p["stops"]}
    L = [s for s in p["stops"] if s["id"] not in been]
    if not L:
        return None
    keep = ("name", "type", "area", "body", "zone", "xyz", "ll", "up", "course", "km", "gm", "via", "fuel", "s", "un", "lo", "on")
    stops = [dict({k: s[k] for k in keep}, system=s["sys"], marker=cat.rows[s["i"]]["name"] if s["i"] is not None else s["name"], task=", ".join(s["tasks"]),
                  title=", ".join(s["titles"])) for s in L]
    num = {s["id"]: n for n, s in enumerate(p["stops"])}
    stops[0]["hold"] = sc_hold.for_kestrel(p.get("hold"), num[L[0]["id"]], {num[s["id"]]: n for n, s in enumerate(L, 1)})
    stops[0]["near"] = bool(at and (at["i"] is not None and at["i"] == L[0]["i"] or L[0]["km"] is not None and L[0]["km"] < THERE_KM))
    if len(L) < len(p["stops"]) and L[0] is not p["stops"][0]:
        stops[0].update(km=None, gm=None, s=None, fuel=None, course=None)       # its way started somewhere else
    return {"plan": True, "at": round(time.time()), "stops": stops, "rev": "%08x" % zlib.crc32(json.dumps(stops).encode("utf-8"))}


def _follow_run(core):
    try:
        cat = sc_csr_data.catalog()
        _FOLLOW["route"] = follow(core.csr_plan(), cat, _FOLLOW["been"]) if cat else None
    except Exception as e:              # the live view goes on without the route
        core.cerr(f"route for Kestrel: {e!r}")
        _FOLLOW["route"] = None
    finally:
        _FOLLOW.update(t=time.time(), busy=False)


def for_kestrel(core):
    """The route for Kestrel or None: {"rev", "at" (unix seconds), "plan": True for the Mission Plan, which it follows, else one
    place, "stops": [{name, marker (the game's name), type, area, system, body (None in space), xyz (metres from the body's
    centre in its turning frame, in space from the star), ll ([lat, lon]), up (m), task, zone, and with a plan what plan() says
    of a stop}]}."""
    with _LOCK:
        if "route" not in _SENT:
            r = load(core)["kestrel"]
            _SENT["route"], _SENT["plan"] = dict(r, rev=str(r["at"])) if r.get("stops") else None, bool(r.get("plan"))
        if not _SENT["plan"]:
            return _SENT["route"]
        if not _FOLLOW["busy"] and not 0 <= time.time() - _FOLLOW["t"] < FOLLOW_S:
            _FOLLOW["busy"] = True
            threading.Thread(target=_follow_run, args=(core,), name="route", daemon=True).start()
        return _FOLLOW["route"]
