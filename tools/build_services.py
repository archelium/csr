"""Builds sc_services.py: what each place offers, from the game's own map records (the amenities on the mobiGlas map).

    python tools/build_services.py <folder with the extracted DataCore records>

The folder holds libs/foundry/records. Run it after a patch that changed the map, and after tools/build_pois.py: the names are the ones
of sc_poi_data.py. Places the list doesn't have are printed and left out. Close the game first, it reads some thousand files."""
import glob
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import sc_csr_data  # noqa: E402
import sc_csr_placedata  # noqa: E402
import sc_stats  # noqa: E402

OUT = os.path.join(HERE, "..", "sc_services.py")
# the types in the order of starmapamenitytypes.xml, which gives only their ids
ORDER = ("Event Docking Garage Hospital Clinic Refinery Weapons ShipItems Armor Clothing BuyVehicles RentVehicles BuyRentVehicles FoodCourt HangarS HangarM "
         "HangarL HangarXL LandingPadS LandingPadM LandingPadL LandingPadXL VehicleServices FreightElevator LoadingDock NoticeBoard AOS ITG Merc URW CFE2").split()
CODE = {"VehicleServices": "f", "Hospital": "H", "Clinic": "m", "Refinery": "r", "FreightElevator": "t", "Garage": "g", "ShipItems": "p", "Weapons": "w",
        "Armor": "a", "RentVehicles": "v", "BuyRentVehicles": "v", "FoodCourt": "e"}


def read(root, cat):
    """({system: {body or "": {name: codes}}}, [records without a place])"""
    with open(os.path.join(root, "starmapamenitytypes", "starmapamenitytypes.xml"), encoding="utf-8") as fh:
        ids = re.findall(r'value="([^"]+)"', fh.read())
    if len(ids) != len(ORDER):
        raise SystemExit(f"{len(ids)} types in the files, {len(ORDER)} known here: check ORDER")
    out, left = {}, []
    for f in glob.glob(os.path.join(root, "starmap", "pu", "**", "*.xml"), recursive=True):
        with open(f, encoding="utf-8") as fh:
            s = fh.read()
        i, n = s.find("<amenities"), re.search(r"StarMapObject\.(\S+) name=", s)
        if i < 0 or not n:
            continue
        got = {CODE.get(ORDER[ids.index(x)]) for x in re.findall(r'value="([^"]+)"', s[i:s.find("</amenities")]) if x in ids} - {None}
        name, system, _ = sc_stats.place_name(n.group(1))
        k = sc_csr_placedata.match(cat, name, system)
        if k is None:
            left.append(n.group(1))
        elif got:
            p = cat.rows[k]
            out.setdefault(p["sys"], {}).setdefault(p["body"] or "", {})[p["name"]] = "".join(c for c in dict.fromkeys(CODE.values()) if c in got)
    return out, left


def main():
    root = sys.argv[1]
    root = os.path.join(root, "libs", "foundry", "records") if os.path.isdir(os.path.join(root, "libs")) else root
    out, left = read(root, sc_csr_data.catalog())
    with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        fh.write('"""What each place offers, made by tools/build_services.py from the game\'s files. {system: {body, "" in space: {name: codes}}}.\n'
                 'f repair and fuel, H hospital, m clinic, r refinery, t commodity trading, g garage, p ship parts, w weapons, a armor, v ship rental, e food.\n'
                 'Names as in sc_poi_data.py. The words are the ones of the mobiGlas map."""\nSERVICES = {\n')
        for s in sorted(out):
            fh.write(f"    {s!r}: {{\n")
            for b in sorted(out[s]):
                fh.write(f"        {b!r}: {{\n" + "".join(f"            {n!r}: {c!r},\n" for n, c in sorted(out[s][b].items())) + "        },\n")
            fh.write("    },\n")
        fh.write("}\n")
    print(sum(len(r) for b in out.values() for r in b.values()), "places,", len(left), "records without one:", ", ".join(sorted(left)))


if __name__ == "__main__":
    main()
