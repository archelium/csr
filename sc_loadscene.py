"""What the loading page shows beside the progress: a random ship, your hours in it, your hours and how many ships you flew.

The numbers are the ones of the last finished scan, kept in csr_record.json: the page is up before the archive is read.
Only ships whose picture is on this PC are drawn. A few more pictures are fetched later, so the choice grows with each start."""
import json
import os
import random
import threading

FILE = "csr_record.json"
MORE = 6                # new pictures per start, about 90 kB each
MORE_AFTER = 45         # seconds, the start itself has the line


def record(data, names):
    """What to keep of a finished scan. names: {class: (name, maker)} of every ship in the Catalog."""
    ch = data.get("ch") or {}
    lab = "LIVE" if (ch.get("LIVE") or {}).get("acct") else data.get("default_channel")
    c, out = ch.get(lab) or {}, {}
    names = {k.lower(): list(v)[:2] for k, v in names.items() if v and v[0]}
    for handle, a in (c.get("acct") or {}).items():
        car, ships = a.get("career") or {}, {}
        for s in ((a.get("csr") or {}).get("ships") or {}).get("list") or []:
            n = (names.get(str(s.get("c") or "").lower()) or [s.get("n")])[0]      # the Catalog's name, the logs' can differ
            if n and s.get("h"):
                ships[n] = round(ships.get(n, 0) + s["h"], 1)
        out[handle] = {"h": car.get("hours") or 0, "ships": ships}
    return {"channel": lab, "primary": c.get("primary"), "acct": out, "names": names}


def save(folder, rec):
    p = os.path.join(folder, FILE)
    tmp = p + ".tmp"
    try:
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(rec, fh, ensure_ascii=False, separators=(",", ":"))
        os.replace(tmp, p)
        return True
    except OSError:
        return False


def load(folder):
    try:
        with open(os.path.join(folder, FILE), encoding="utf-8") as fh:
            rec = json.load(fh)
    except (OSError, ValueError):
        return {}
    return rec if isinstance(rec, dict) else {}


def split(rec, store):
    """(classes whose picture is here, one class for each picture that isn't)"""
    here, away, seen = [], [], set()
    names = rec.get("names")
    for cls in names if store and isinstance(names, dict) else ():
        n = store.find("ship-1600", cls)
        if n is None or n in seen:
            continue
        seen.add(n)
        (here if os.path.isfile(store.path(n)) else away).append(cls)
    return here, away


def scene(rec, main, store, last=None, rnd=random):
    """The answer of /api/scene. main: {channel: handle}. last: the class shown before, not twice in a row."""
    acct = rec.get("acct") if isinstance(rec.get("acct"), dict) else {}
    a = acct.get((main or {}).get(rec.get("channel"))) or acct.get(rec.get("primary")) or {}
    here, _ = split(rec, store)
    here = [c for c in here if c != last] or here
    ship = None
    if here:
        cls = rnd.choice(here)
        name = rec["names"][cls][0]
        ship = {"c": cls, "n": name, "h": (a.get("ships") or {}).get(name) or 0}
    return {"ship": ship, "h": a.get("h") or 0, "n": len(a.get("ships") or {})}


def more(rec, store, ok=lambda: True, after=MORE_AFTER, rnd=random):
    """Fetches a few more pictures in the background. ok() says no while the game runs or downloads are off."""
    def run():
        away = split(rec, store)[1]
        for cls in rnd.sample(away, min(MORE, len(away))):
            if not ok():
                return
            try:
                store.get("ship-1600", cls)
            except Exception:
                return
    t = threading.Timer(after, run)
    t.daemon = True
    t.start()
    return t
