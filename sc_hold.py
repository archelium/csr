"""The Hold: does the cargo of a plan fit the ship, what goes in first, what stays aboard. Data only, no page code.

Stops are plain: [{"un": [[SCU, goods, contract id], ...], "lo": [[SCU or None, goods, contract id], ...]}, ...] in the
order they are flown. Only the amounts of "un" are used: the log names what has to arrive, a pickup says nothing about its
own amount. With several pickups for one delivery each gets its share, `guess` says so.

Holds and largest boxes come from sc_cargo.json (tools/build_cargo.py). A ship with more than one entry there isn't sure:
the player picks once, the answer is kept per ship."""
import re

import sc_plan
import sc_route
import sc_trades

EDITION_RE = re.compile(r"_\d{6,}$")
MAX_SCU = 100_000


def base_class(cls, table):
    """The class the table knows a ship by: its own, or without paint and edition. None when there is none."""
    parts = EDITION_RE.sub("", str(cls or "")).lower().split("_")
    for n in range(len(parts), 1, -1):
        if "_".join(parts[:n]) in table:
            return "_".join(parts[:n])
    return None


def hold_of(cls, own=None, table=None):
    """{"cls", "scu", "box", "low", "sure", "opts": [[SCU, label], ...], "typed": True for a size
    the player typed} for a ship class, None without a class.
    own: {class: SCU the player picked or typed}. Not sure counts with the smallest hold. box is the largest box the hold
    takes, None when not known, low the one it surely takes."""
    if not cls:
        return None
    table = sc_trades.cargo()["holds"] if table is None else table
    b = base_class(cls, table)
    key = b or EDITION_RE.sub("", str(cls)).lower()
    rows = [list(r) + [None] * (4 - len(r)) for r in table.get(b) or []]
    opts = [[r[0], r[3]] for r in rows]
    said = (own or {}).get(key)
    if isinstance(said, (int, float)) and not isinstance(said, bool):
        r = next((r for r in rows if r[0] == said), None)
        near = r or max((r for r in rows if r[1]), key=lambda r: r[1], default=None)
        out = {"cls": key, "scu": said, "box": near[1] or None if near else None, "low": near[2] or None if near else None, "sure": True, "opts": opts if len(opts) > 1 else []}
        return out if out["opts"] else dict(out, typed=True)
    if not rows:
        return {"cls": key, "scu": None, "box": None, "low": None, "sure": False, "opts": []}
    r = min(rows, key=lambda r: r[0])
    return {"cls": key, "scu": r[0], "box": r[1] or None, "low": r[2] or None, "sure": len(rows) == 1, "opts": opts if len(rows) > 1 else []}


def set_own(own, cls, scu, table=None):
    """The answers with one more, or without it when scu is None. None for a bad answer."""
    table = sc_trades.cargo()["holds"] if table is None else table
    key = base_class(cls, table) or EDITION_RE.sub("", str(cls or "")).lower()
    out = {k: v for k, v in (own or {}).items() if isinstance(v, (int, float))}
    if not re.fullmatch(r"[a-z0-9_]{3,80}", key):
        return None
    if scu is None:
        out.pop(key, None)
        return out
    if isinstance(scu, bool) or not isinstance(scu, (int, float)) or not 0 <= scu <= MAX_SCU:
        return None
    out[key] = scu
    return out


def contract_box(cls, table=None):
    """Largest box of a hauling contract in SCU, 0 when it sets no limit, None when not known."""
    table = sc_trades.cargo()["boxes"] if table is None else table
    return table.get(str(cls or "").lower())


def _norm(g):
    return re.sub(r"[^a-z0-9]", "", str(g or "").lower())


def items(stops):
    """Every piece of cargo: {"g", "q", "m": contract id, "at": stop it is loaded at, None when it is aboard already,
    "to": stop it comes off, "guess"}. Stops count from 0."""
    out = []
    for j, s in enumerate(stops):
        for q, g, m in s.get("un") or []:
            if not q:
                continue
            at = [i for i, p in enumerate(stops[:j]) for _q, pg, pm in p.get("lo") or [] if pm == m and (not pg or _norm(pg) == _norm(g))]
            if not at:
                out.append({"g": g, "q": q, "m": m, "at": None, "to": j, "guess": False})
                continue
            part, rest = divmod(int(q), len(at)) if q == int(q) else (q / len(at), 0)
            for k, i in enumerate(at):
                n = part + (1 if k < rest else 0)
                if n:
                    out.append({"g": g, "q": n, "m": m, "at": i, "to": j, "guess": len(at) > 1})
    return out


def along(stops, boxes=None):
    """One entry per stop, the hold when you leave it:
    {"scu", "load": [items, first in first], "next": the stop where something comes off next, "box": largest box among them,
     "off": [items that come off here], "way": {item index in load: [stops]}}
    An item counts as "new" when it is loaded at that stop. `way`: new cargo that stays longer than what is aboard already,
    the stops that need a way out past it. boxes: {contract id: largest box}. Same goods of two contracts are marked "twin"."""
    all_, out = items(stops), []
    for n in range(len(stops)):
        load = [dict(x, new=x["at"] == n, box=(boxes or {}).get(x["m"])) for x in all_ if x["to"] > n and (x["at"] is None or x["at"] <= n)]
        load.sort(key=lambda x: (-x["to"], x["new"], _norm(x["g"])))
        for x in load:
            x["twin"] = any(y["m"] != x["m"] and _norm(y["g"]) == _norm(x["g"]) for y in load)
        way = {}
        for i, x in enumerate(load):
            past = sorted({y["to"] for y in load if not y["new"] and y["to"] < x["to"]}) if x["new"] else []
            if past:
                way[i] = past
        out.append({"scu": sum(x["q"] for x in load), "load": load, "next": min((x["to"] for x in load), default=None),
                    "box": max((x["box"] for x in load if x["box"]), default=0), "off": [x for x in all_ if x["to"] == n], "way": way})
    return out


# ---- the plan's own stops ------------------------------------------------------------------
def moves(route):
    """The stops of a plan in the order they are flown as items() wants them. route: [{"tasks": [{role, text, cargo, mission}]}]"""
    out = []
    for s in route:
        un, lo = [], []
        for t in s["tasks"]:
            hit = sc_route.SCU_RE.search(t["text"] or "") if t["role"] == "deliver" else None
            if hit:
                un.append([max(0, int(hit.group(2)) - int(hit.group(1))), sc_route._name(hit.group(3)), t["mission"]])
            elif t["role"] == "pickup":
                lo.append([None, t["cargo"], t["mission"]])
        out.append({"un": un, "lo": lo})
    return out


_CRATES = {}


def crate(goods):
    """The picture class of a crate with these goods, "" when not known."""
    if not _CRATES:
        _CRATES.update({_norm(n): c for n, c in sc_trades.cargo()["goods"].values()})
    return _CRATES.get(_norm(goods), "")


def for_plan(route, missions, cls=None, own=None):
    """{"ship": hold_of() or None, "stops": [{"scu", "guess", "box", "next", "load": [{g, c, q, to, new, box, twin}], "off": [{g, c, q}],
    "way": [stops]}]} for a plan, None when nothing in it is counted in SCU. next, to and way count the stops from 0."""
    got = along(moves(route), {m["id"]: contract_box(m.get("cls")) for m in missions})
    if not any(s["load"] or s["off"] for s in got):
        return None
    return {"ship": hold_of(cls, own), "stops": [{
        "scu": s["scu"], "guess": any(x["guess"] for x in s["load"]), "box": s["box"], "next": s["next"],
        "load": [dict({k: x[k] for k in ("g", "q", "to", "new", "box", "twin")}, c=crate(x["g"])) for x in s["load"]],
        "off": [{"g": x["g"], "q": x["q"], "c": crate(x["g"])} for x in s["off"]],
        "way": sorted({n for v in s["way"].values() for n in v})} for s in got]}


def for_kestrel(hold, n, seat):
    """The hold when you leave stop n, with the stops numbered as Kestrel shows them. seat: {number in the plan: number there}."""
    if not hold or not hold["stops"][n]["load"] and not hold["stops"][n]["off"]:
        return None
    s, h = hold["stops"][n], hold["ship"] or {}
    return {"scu": s["scu"], "guess": s["guess"], "cap": h.get("scu"), "sure": bool(h.get("sure")), "caps": [o[0] for o in h.get("opts") or []],
            "load": [[x["g"], x["q"], seat.get(x["to"]), x["new"]] for x in s["load"]]}
