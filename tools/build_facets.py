"""Builds sc_facets.json: what the game's own item texts and ship records call a thing, for the filters of the Catalog and Loadouts.

    python tools/build_facets.py --dcb <folder with libs/> --loc <global.ini>

Run it after tools/build_specs.py, it takes the classes from there. Kept apart from sc_specs.json: pieces with the same numbers share
a row there, a word more would split them. A word the files don't have is left out.

{"version": of sc_specs.json, "facets": [{t, d, m}], "of": {class: number}, "ships": {class: {size, role, career, ground}}}
  t  type: Pistol, SMG, ... / Cannon, Repeater, ... / Reflex, Suppressor, ... / Light, Medium, Heavy, Super Heavy, Flight Suit, ...
  d  what a weapon or ship gun fires: Ballistic, Laser, Electron, Plasma, Distortion, ...
  m  magnification of an optic [smallest, largest]
  ships: size is the game's own number, 1 to 6 (10 the Mauler). RSI's words for it: 1 and 2 Small, 3 Medium, 4 and 5 Large, 6 Capital.
  Snub is a role. role and career as the game shows them"""
import argparse
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [HERE, os.path.join(HERE, "tools")]
import build_specs as B  # noqa: E402

SHOTS = "Mass Driver|Ballistic|Laser|Distortion|Neutron|Tachyon|Plasma"
MAKES = "Rocket Pod|Scattergun|Repeater|Gatling|Cannon|Beam"
WEIGHT = {"Light": "Light", "Medium": "Medium", "Heavy": "Heavy"}


def clean(s):
    return re.sub(r"\s+", " ", (s or "").replace("\xa0", " ")).strip()


def armor(text, sub):
    """The game's word for a piece of armor. Without a text the weight in its record."""
    w = clean(B.label(text, "Item Type"))
    w = re.sub(r"^(Light|Medium|Heavy|Super Heavy) (?:Armor|Helmet|Backpack)$", r"\1", w)
    return w or WEIGHT.get(sub, "")


def gun(text, name):
    w = clean(B.label(text, "Item Type")).replace("Canon", "Cannon") or name
    t, d = re.search(MAKES, w), re.search(SHOTS, w)
    return t[0] if t else "", d[0] if d else ""


def fires(text):
    """Ballistic, or what kind of energy: "Energy (Laser)" and "Laser" are the same."""
    w = clean(B.label(text, "Class"))
    m = re.fullmatch(r"Energy \((\w+)\)", w)
    return m[1] if m else w if w not in ("Gadget", "Melee") else ""


def zoom(text):
    n = [float(x) for x in re.findall(r"([\d.]+)x", B.label(text, "Magnification"))]
    return [int(x) if x == int(x) else x for x in (n[0], n[-1])] if n else None


def facet(kind, name, text, sub):
    o = {}
    if kind == "armor":
        o["t"] = armor(text, sub)
    elif kind == "gun":
        o["t"], o["d"] = gun(text, name)
    elif kind == "weapon":
        o["t"], o["d"] = clean(B.label(text, "Item Type")), fires(text)
    elif kind == "attachment":
        o["t"], o["m"] = clean(B.label(text, "Type") or B.label(text, "Item Type")), zoom(text)
    return {k: v for k, v in o.items() if v}


def ship(c, loc):
    v, a = c.find("VehicleComponentParams"), B.attach(c)

    def word(k):
        return clean(loc.get((v.get(k) or "").lstrip("@").lower(), "")) if v is not None else ""
    o = {"size": B.num(a.get("Size")) if a is not None else None, "role": word("vehicleRole"), "career": word("vehicleCareer"),
         "ground": 1 if a is not None and a.get("SubType") == "Vehicle_GroundVehicle" else 0}
    if v is None and a is not None and a.get("SubType") == "Vehicle_PowerSuit":          # the ATLS: its text says what it is for
        o.update(role=B.label(B.words(c, loc)[1], "Focus"), ground=1)
    return {k: x for k, x in o.items() if x}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dcb", required=True)
    ap.add_argument("--loc", required=True)
    a = ap.parse_args()

    def read(name):
        with open(os.path.join(HERE, name), encoding="utf-8") as fh:
            return json.load(fh)
    specs, rec, loc = read("sc_specs.json"), B.Records(a.dcb), B.texts(a.loc)
    facets, seen, of = [], {}, {}
    for c, row in specs["of"].items():
        k = specs["specs"][row[0]]["k"]
        if k not in ("armor", "gun", "weapon", "attachment") or c not in rec.by_name or len(row) < 2:
            continue
        r = rec.parse(rec.by_name[c])
        o = facet(k, row[1], B.words(r, loc)[1], B.attach(r).get("SubType"))
        if o:
            key = json.dumps(o, sort_keys=True)
            if key not in seen:
                seen[key] = len(facets)
                facets.append(o)
            of[c] = seen[key]
    files = B.fleet(rec, loc, read("sc_ships_game.json")["ships"])[0]
    ships = {c: ship(rec.parse(files[c]), loc) for c in specs["ships"] if c in files}
    for base, L in specs.get("editions", {}).items():           # an edition whose text says nothing is for the same as its standard ship
        for c, *_ in L[1:]:
            if c in ships and base in ships and not ships[c].get("role") and ships[base].get("role"):
                ships[c]["role"] = ships[base]["role"]
    with open(os.path.join(HERE, "sc_facets.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump({"version": specs["version"], "facets": facets, "of": of, "ships": ships}, fh, ensure_ascii=False, separators=(",", ":"))
    print(len(of), "items,", len(facets), "different,", len(ships), "ships")


if __name__ == "__main__":
    main()
