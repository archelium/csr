"""What the redesigned pages read: one "csr" block per account next to sc_stats' own numbers, and one
for everybody. Data only. `core` is the running sc_stats module, handed in because CSR starts it as
__main__.

account()  ships and their history, the rep plan, playtime per day
shared()   what each standing of a faction opens
missions() the accepted missions, their stops and the globe under them, asked for while the page is open"""
import json
import math
import os
import re
from collections import Counter, defaultdict
from datetime import timedelta

import sc_plan
import sc_rep
import sc_ship_log
import sc_tlm_stats
import sc_trades

FLOWN_S = 60            # a ship you held for less was only sat in
FLIGHTS = 6             # the Ship page lists this many
GLOBE_POINTS = 420


def _sizes():
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "sc_ship_sizes.json")
    try:
        with open(path, encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


# ---- ships -------------------------------------------------------------------------------
def patch_hours(row):
    """Hours of one ship on one patch: time aboard where the build logs it, else time in the seat."""
    return max(row["seat"], row["aboard"] or 0)


def _spot(p):
    """A place for the page: [name, planet or system it is at, kind]."""
    if not p:
        return None
    if p["name"]:
        return [plain(p["name"]), p["area"] or p["system"] or "", "place"]
    if p["area"]:
        return [p["area"], p["system"] or "", "body"]
    return [p["system"], "", "system"] if p["system"] else None


def _history(h):
    f, los = h["flights"], h["losses"]
    return {"takeoffs": f["takeoffs"],
            "flights": [[r["at"], r["secs"], _spot(r["start"]), _spot(r["end"])] for r in f["rows"][:FLIGHTS]],
            "lost": [[r["at"], r["patch"], r["reason"], r["by"], _spot(r["place"])] for r in los["rows"] if r["kind"] == "lost"],
            "self": los["self_destruct"]}


def ships(core, sessions, tlm_index=None):
    """{"list": [{n, c, man, size, h, per: {patch: hours}, first, last, p0, ...history}], most hours first,
    "since": first recording with flights, "takeoffs": {patch: n} of all ships, "gaps": [[patches]]}
    n is the name, c the class its picture and size go by."""
    named = core.ship_namer()
    classes, first, last = defaultdict(Counter), {}, {}
    names = set()
    for s in sessions:
        day = s["start"].date().isoformat() if s.get("start") else None
        for src in ("seat", "aboard", "ships"):
            keys = s.get(src) or {}
            for k in keys:
                n = named(k)
                if not n:
                    continue
                names.add(n)
                if core._ship_is_cls(k):
                    classes[n][k] += 1
                if day and src != "aboard":
                    first[n], last[n] = min(day, first.get(n, day)), max(day, last.get(n, day))
    ctx = core.ship_context(sessions, tlm_index)
    size, out, takeoffs, gaps, since = _sizes(), [], Counter(), [], None
    for n in names:
        h = core.ship_history(n, sessions, ctx=ctx)
        per = {r["patch"]: round(patch_hours(r), 2) for r in h["hours"]["rows"]}
        since, gaps = h["flights"]["since"] or since, h["losses"]["gaps"]
        takeoffs.update(r["patch"] for r in h["flights"]["rows"])
        if sum(r["seat"] for r in h["hours"]["rows"]) * 3600 < FLOWN_S or n not in first:
            continue
        cls = classes[n].most_common(1)[0][0] if classes[n] else ""
        rec = core.SHIPS.display(cls)[2] if cls else None
        flown = [p for p, v in per.items() if v >= .01]
        out.append(dict(_history(h), n=n, c=cls, man=(rec or {}).get("man") or "", size=size.get(cls.lower()),
                        h=round(sum(per.values()), 1), per={p: v for p, v in per.items() if v >= .01},
                        first=first[n], last=last[n], p0=flown[0] if flown else None))
    out.sort(key=lambda r: (-r["h"], r["n"]))
    return {"list": out, "since": since, "takeoffs": dict(takeoffs), "gaps": [g["patches"] for g in gaps]}


# ---- rep and blueprints --------------------------------------------------------------------
def rep_key(channel, account):
    """Whose rep an entry is. PTU and the Tech Preview have their own."""
    return account if channel in (None, "LIVE") else f"{channel}/{account}"


def owned_keys(core, sessions):
    """Catalog keys of every blueprint received, on any patch."""
    names = {n for s in sessions for n in (s.get("blueprints") or {})}
    return {k for k in (core.blueprint_info(n)[3] for n in names) if k}


def plan(core, sessions, own=None, marks=()):
    """Rep and the way to every missing blueprint for one account, marks are the ones marked as owned by hand:
    {"rep": {faction: {have, source, counted, proven, entry, now, next, need, gap, done, runs, from}},
     "path": {blueprint key: [mission row, rep gap, faction, runs for it, still missing,
     pool size, runs in all, about]},
     "counted": [finished contracts CSR knows the rep of, all finished]}
    runs: the best three open contracts, [mission row, rep, highest rep, runs at most, systems].
    from: what the counted rep comes from, [title, runs, rep, highest rep, sum]. One line, without a rep
    per run, stands for everything before 5.0."""
    if not core.MIS.ok:
        return None
    rows, facs, counted = core.MIS.rows, core.MIS.factions, core.known_rep(sessions)
    now, before = core.rep_done(sessions)
    givers = core.rep_givers(sessions)
    old, giver = sc_rep.carried(before, facs, givers)
    into, giver = defaultdict(dict), Counter(giver)
    matched = sum(n for cls, n in before.items() if sc_rep.gave(cls, givers))
    for fac, n in old.items():
        if n:
            into[fac][None] = [f"Before {sc_rep.SCALE}", giver[fac], None, None, n]
    for cls, n in now.items():
        i = core._rep_match(cls)
        if i is None:
            continue
        matched += n
        giver[rows[i][sc_plan.GIVER]] += n
        for fac, (lo, hi) in sc_plan.rep_gains(rows[i]).items():
            if lo <= 0:
                continue
            title = sc_plan.title_of(rows[i]) or "Other Contracts"
            e = into[fac].setdefault((title, lo, hi), [title, 0, lo, hi, 0])
            e[1] += n
            e[4] += n * lo
    rep = {}
    for fac in list(facs) + [f for f in counted if f not in facs]:
        r, best = sc_plan.rep_runs(fac, rows, facs, counted, own), {}
        for c in r["contracts"]:                # one line per name, its variants differ in the place only
            e = best.setdefault((sc_plan.title_of(rows[c["row"]]), c["rep"], c["rep_max"]), [c["row"], c["rep"], c["rep_max"], c["runs"], []])
            e[4] += [x for x in c["systems"] if x not in e[4]]
        rep[fac] = {"have": r["have"], "source": r["source"], "counted": r["counted"], "proven": r["proven"],
                    "entry": r["entry"], "now": r["standing"], "next": r["next"], "need": r["next_rep"], "gap": r["gap"],
                    "done": giver.get(fac, 0), "runs": list(best.values())[:3],
                    "from": sorted(into[fac].values(), key=lambda e: -e[4])[:3]}
        if rep[fac]["proven"]:
            rep[fac]["proven"] = {k: rep[fac]["proven"][k] for k in ("rep", "standing", "reason")}
    path = {}
    if core.BPS.ok:
        have = owned_keys(core, sessions) | set(marks or ())
        for k, p in sc_plan.blueprint_paths(None, core.BPS.rows, rows, facs, counted, own, have).items():
            path[k] = [p["row"], p["gap"], p["faction"], p["rep_runs"], p["missing"], p["pool"], p["runs"]]
    return {"rep": rep, "path": path, "counted": [matched, sum(now.values()) + sum(before.values())]}


def shared(core):
    """{"stand": {faction: [[standing, rep, contracts, [blueprint key]]]}}, None without the missions."""
    if not core.MIS.ok:
        return None
    return {"stand": sc_plan.standings(core.BPS.rows if core.BPS.ok else [], core.MIS.rows, core.MIS.factions)}


SHARD_RE = re.compile(r"^[a-z]+_([a-z]+\d+)[a-z]?_\d+_(\d+)$")


def servers(core, sessions, idx):
    """How the servers you were on ran, from the recordings, newest first:
    [[start, patch, region, shard number, seconds, average FPS, lowest, slow %, ping, highest ping, your FPS,
    graphics %, processor %, [FPS over time]]]. None without a recording that has it."""
    if not idx:
        return None
    matched, _ = sc_tlm_stats.match(sessions, idx)
    out = []
    for s in sessions:
        for e in matched.get(id(s)) or ():
            start = sc_tlm_stats._parse_iso(e.get("started"))
            for r in e.get("servers") or () if start else ():
                m = SHARD_RE.match(r[0])
                if m:
                    out.append([(start + timedelta(seconds=r[1])).isoformat(timespec="seconds"), s.get("patch"),
                                core.REGION_NAMES.get(m.group(1), m.group(1).upper()), m.group(2)] + r[2:])
    out.sort(key=lambda r: r[0], reverse=True)
    return out or None


def account(core, sessions, channel, handle):
    """The "csr" block of one account."""
    try:
        idx = sc_tlm_stats.load_index(sc_tlm_stats.tlm_dir(core.app_dir()))
    except Exception:
        idx = None
    play = sc_plan.playtime(sessions)
    own = sc_plan.own_rep(core.load_config(), rep_key(channel, handle))
    return {"ships": ships(core, sessions, idx), "plan": plan(core, sessions, own, core.load_prefs()["owned"].get(rep_key(channel, handle))),
            "days": play["rows"] if play["by"] == "day" else None,
            "trades": trades(core, sessions), "key": rep_key(channel, handle),
            "servers": servers(core, sessions, idx)}


def trades(core, sessions):
    """The Trade Log of one account, None without a buy or a sale."""
    return sc_trades.page(sessions, lambda code, patch: core.place_name(code, patch)[0], core.ship_namer())


# ---- accepted missions -----------------------------------------------------------------------
_CATALOG = []


def catalog():
    """The place catalog, read once. None without its file."""
    if not _CATALOG:
        _CATALOG.append(sc_plan.load_catalog())
    return _CATALOG[0]


def plain(name):
    """A place's name without the site code the game's map ends it with ("Covalex Center R1YW67")."""
    return re.sub(r"\s+(?=\w*\d)(?=\w*[A-Z])[A-Z0-9]{5,6}\b", "", str(name or "")).strip()


def _unit(p, n=1000):
    r = math.hypot(*p) or 1
    return [round(v / r * n) for v in p]


def _task(t):
    word = {"pickup": "Pick Up", "deliver": "Deliver"}.get(t["role"])
    if not word:
        return t["text"].rstrip(".: ") or t["title"]
    return f"{word} {t['cargo'].title()}" if t["cargo"] else word


def missions(core, state, here=None, cat=None):
    """The accepted missions of a log state:
    {"n", "placed", "body", "km", "asked_km", "elsewhere", "start", "stops": [{name, area, km, task}],
     "route": unit vectors, "globe": [unit vectors], "open": [titles without a place]}.
    here: name of the last known place, the start of the route when it is on the same body."""
    cat = catalog() if cat is None else cat
    rows, facs = (core.MIS.rows, core.MIS.factions) if core.MIS.ok else ([], {})
    ms = sc_plan.open_missions(state, rows, core._mis_match, facs, cat)
    stops, left = sc_plan.mission_stops(ms)
    out = {"n": len(ms), "placed": len(ms) - len(left), "body": None, "km": 0, "asked_km": None, "elsewhere": 0,
           "start": None, "stops": [], "route": [], "globe": [], "open": [m["title"] for m in left]}
    if not stops or cat is None:
        return out
    start = cat.find(here) if here else None
    if start and (not start["body"] or not any((s["place"]["sys"], s["place"]["body"]) == (start["sys"], start["body"]) for s in stops)):
        start = None
    r = sc_plan.plan_route(stops, start, cat=cat)
    out.update(body=r["body"], km=r["km"], asked_km=r["as_accepted_km"], start=start and plain(start["name"]),
               elsewhere=sum(len(e["stops"]) for e in r["elsewhere"]),
               stops=[{"name": plain(s["place"]["name"]), "area": s["place"]["area"], "km": s["leg_km"], "task": _task(s["tasks"][0]),
                       "more": len(s["tasks"]) - 1} for s in r["stops"]])
    if r["body"]:
        out["route"] = [_unit(p["xyz"]) for p in ([start] if start else []) + [s["place"] for s in r["stops"]]]
        pts = [p["xyz"] for p in cat.rows if p["body"] == r["body"]]
        out["globe"] = [_unit(p) for p in pts[::max(1, math.ceil(len(pts) / GLOBE_POINTS))]]
    return out
