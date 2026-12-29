"""Builds where to get an item, two files kept apart:

  sc_sources.json  from the game files: what the game may roll as loot, what contracts give
  sc_shops.json    from UEX (uexcorp.space), reported by players: shops and prices. CSR works without it

    python tools/build_shops.py --dcb <folder with libs/> --uex <folder for the answers> [--fetch] [--only game|uex]

Run it after tools/build_specs.py and before a release. --fetch asks UEX once, five calls with two seconds between, and keeps the answers
under <folder>/<today>. Without it the newest folder there is read. No key, no account, nothing about the player is sent.

sc_sources.json: {"version", "loot": [class], "gives": {class: ["Wikelo" | "Contract"]}}
sc_shops.json: {"from": "UEX", "patch", "date", "shops": [[shop, place, system]], "items": {class: [[shop number, aUEC, days before date]]}}, cheapest first"""
import argparse
import datetime
import glob
import json
import os
import re
import sys
import time
import urllib.request
import xml.etree.ElementTree as ET
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [HERE, os.path.join(HERE, "tools")]
import sc_specs  # noqa: E402

API = "https://api.uexcorp.space/2.0/"
CALLS = {"items_prices_all": "items_prices_all", "vehicles_purchases_prices_all": "vehicles_purchases_prices_all", "terminals_item": "terminals?type=item",
         "terminals_vehicle_buy": "terminals?type=vehicle_buy", "vehicles": "vehicles", "game_versions": "game_versions"}
LOOT = "bed8e09b-a5f2-4f4e-9be9-ab618ebfbd58"            # the game's tag CanGenerateAsLoot
GIVES = {"ContractResult_Item", "ItemAwardEntityClass"}   # what a contract gives. HaulingOrder_EntityClass is what it asks for
SHIPS = {"novatank": "tmbl_nova"}                         # UEX's names that are nobody else's


def plain(name):
    return sc_specs.plain(name).lower()


def squeeze(name):
    return re.sub(r"[^a-z0-9]", "", name.lower().replace("\u016b", "u"))


def head(path):
    """(class, id, may be loot) of a record."""
    with open(path, encoding="utf-8", errors="replace") as fh:
        text = fh.read(8000)
    m = re.search(r'__ref="([0-9a-f-]{36})"', text)
    tags = re.search(r"<tags>(.*?)</tags>", text.partition("<Components>")[0], re.S)
    return os.path.basename(path)[:-4].lower(), m[1] if m else "", bool(tags) and LOOT in tags[1]


def rewards(root, of_id):
    """{class: who gives it} out of the contract records. of_id: {id: class}."""
    out = {}
    for f in sorted(glob.glob(os.path.join(root, "contracts/**/*.xml"), recursive=True)):
        with open(f, encoding="utf-8", errors="replace") as fh:
            text = fh.read()
        if not any(g in text for g in GIVES):
            continue
        who = "Wikelo" if "thecollector" in os.path.basename(f).lower() else "Contract"
        for e in ET.fromstring(text).iter():
            c = of_id.get(e.get("entityClass")) if e.tag in GIVES else None
            if c:
                out.setdefault(c, set()).add(who)
    return {c: sorted(v) for c, v in sorted(out.items())}


def game(dcb, specs):
    root = os.path.join(dcb, "libs/foundry/records")
    files = glob.glob(os.path.join(root, "entities/**/*.xml"), recursive=True) + glob.glob(os.path.join(root, "actor/actors/argo_atls*.xml"))
    if not files:
        raise SystemExit("No records in " + dcb)
    with ProcessPoolExecutor() as pool:
        rows = list(pool.map(head, files, chunksize=300))
    known = {**{c: c for c in specs["of"]}, **{c: c for c in specs["ships"]}, **specs["also"]}
    of_id = {i: known[c] for c, i, _ in rows if c in known}
    return {"version": specs["version"], "loot": sorted(c for c, _, loot in rows if loot and c in specs["of"]), "gives": rewards(root, of_id)}, of_id


def fetch(folder):
    os.makedirs(folder, exist_ok=True)
    for name, call in CALLS.items():
        path = os.path.join(folder, name + ".json")
        if os.path.isfile(path):
            continue
        req = urllib.request.Request(API + call, headers={"User-Agent": "Mozilla/5.0 (compatible; data build)"})
        with urllib.request.urlopen(req, timeout=90) as r:
            body = r.read()
        if json.loads(body).get("status") != "ok":
            raise SystemExit(f"UEX: no answer for {name}")
        with open(path, "wb") as fh:
            fh.write(body)
        time.sleep(2)


def place(t):
    """[shop, place, system] of a terminal."""
    where = next((t[k] for k in ("city_name", "space_station_name", "outpost_name", "displayname") if t.get(k)), "")
    return [t["name"].split(" - ")[0].strip(), re.sub(r"\s*\((?:Stanton|Pyro|Nyx)\)$", "", where), t.get("star_system_name") or ""]


def shops(U, day, specs, of_id, names):
    """sc_shops.json. U: {name of the answer: its data}, names: {class of a ship: its name in CSR}."""
    ends = {t["id"]: place(t) for k in ("terminals_item", "terminals_vehicle_buy") for t in U[k] if t.get("is_available_live") and not t.get("is_player_owned")}
    by_name, ship = {}, dict(SHIPS)
    for c, r in specs["of"].items():
        if len(r) > 1 and r[1] and not sc_specs.HIDDEN.search(c):
            by_name.setdefault(plain(r[1]), []).append(c)
    other = {e[0] for L in specs["editions"].values() for e in L[1:]}
    for c in specs["ships"]:
        if c not in other and names.get(c):
            ship.setdefault(squeeze(names[c]), c)
    cars, got, order = {}, {}, []
    for v in U["vehicles"]:
        c, n = of_id.get(v.get("uuid") or ""), squeeze(v["name"])
        cars[v["id"]] = c if c in specs["ships"] else next((ship[x] for x in (n, n.replace("starfighter", ""), n.replace("starlifter", ""), squeeze(v.get("name_full") or "")) if x in ship), None)

    def put(c, p):
        if p["price_buy"] > 0 and p["id_terminal"] in ends:
            old = max(0, (day - datetime.date.fromtimestamp(p["date_modified"])).days)
            got.setdefault(c, {})[p["id_terminal"]] = (p["price_buy"], old)
    for p in U["items_prices_all"]:
        c = of_id.get(p.get("item_uuid") or "")
        for x in [c] if c in specs["of"] else by_name.get(plain(p["item_name"]), []) if not p.get("item_uuid") else []:
            put(x, p)
    for p in U["vehicles_purchases_prices_all"]:
        if cars.get(p["id_vehicle"]):
            put(cars[p["id_vehicle"]], p)
    items, seen = {}, {}
    for c in sorted(got):
        rows = {}
        for end, (price, old) in got[c].items():        # two terminals of a shop count once
            k = tuple(ends[end])
            if k not in seen:
                seen[k] = len(order)
                order.append(list(k))
            rows[seen[k]] = min(rows.get(seen[k], (price, old)), (price, old))
        items[c] = sorted(([n, *v] for n, v in rows.items()), key=lambda r: (r[1], r[0]))
    return {"from": "UEX", "patch": U["game_versions"].get("live") or "", "date": day.isoformat(), "shops": order, "items": items}


def write(name, data):
    path = os.path.join(HERE, name)
    with open(path, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(data, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"{name}: {os.path.getsize(path) // 1024} kB")


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dcb", required=True)
    ap.add_argument("--uex", required=True)
    ap.add_argument("--fetch", action="store_true")
    ap.add_argument("--only", choices=("game", "uex"))
    a = ap.parse_args()
    with open(os.path.join(HERE, "sc_specs.json"), encoding="utf-8") as fh:
        specs = json.load(fh)
    data, of_id = game(a.dcb, specs)
    if a.only != "uex":
        write("sc_sources.json", data)
        print(len(data["loot"]), "may be loot,", len(data["gives"]), "from contracts")
    if a.only != "game":
        if a.fetch:
            fetch(os.path.join(a.uex, datetime.date.today().isoformat()))
        days = sorted(d for d in os.listdir(a.uex) if re.fullmatch(r"\d{4}-\d\d-\d\d", d))
        U = {}
        for name in CALLS:
            with open(os.path.join(a.uex, days[-1], name + ".json"), encoding="utf-8") as fh:
                U[name] = json.load(fh)["data"]
        import sc_stats
        sc_stats.SHIPS.load(allow_fetch=False)
        out = shops(U, datetime.date.fromisoformat(days[-1]), specs, of_id, {c: n for c, (n, _) in sc_stats.spec_ships().items()})
        write("sc_shops.json", out)
        print(len(out["items"]), "for sale,", sum(map(len, out["items"].values())), "prices,", len(out["shops"]), "shops,", sum(c in specs["ships"] for c in out["items"]), "ships")


if __name__ == "__main__":
    main()
