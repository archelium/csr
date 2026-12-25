"""Quantum drive speeds and tank sizes for Kestrel's jump board, printed as the QT_DATA line of sc_slate_nav.py.

  py -3 tools/build_quantum_data.py [--dcb D:/SC-Extract/dcb]

Reads the converted DataForge records: driveSpeed and stageTwoAccelRate of every drive (scitem/ships/quantumdrive), the
capacity of every ship's quantum tank (scitem/ships/fueltanks). Drives go by the name the ship data uses, tanks by ship
class. Only drives and ships Kestrel knows are kept. Developer tool, not part of the app."""
import argparse
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_slate_ships  # noqa: E402

plain = lambda s: re.sub(r"[^a-z0-9]", "", s.lower())       # noqa: E731


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dcb", default="D:/SC-Extract/dcb")
    base = os.path.join(ap.parse_args().dcb, "libs/foundry/records/entities/scitem/ships/")
    ships = json.loads(sc_slate_ships.SHIPS_JSON)
    files = {}
    for f in glob.glob(base + "quantumdrive/*.xml"):
        s = open(f, encoding="utf-8", errors="replace").read()
        m = re.search(r'<params driveSpeed="([\d.]+)".*?stageTwoAccelRate="([\d.]+)"', s)
        if m:
            files[plain(os.path.basename(f))] = [round(float(m[1]) / 1e6), round(float(m[2]) / 1e6, 2)]
    drives, lost = {}, set()
    for v in ships.values():
        for d in (v.get("sys") or {}).get("qd") or []:
            hit = next((files[k] for k in files if plain(d[0]) + "scitem" in k), None)
            drives[d[0]] = hit
            lost |= set() if hit else {d[0]}
    tanks = {}
    for f in glob.glob(base + "fueltanks/qtnk_*.xml"):
        m = re.search(r'standardCargoUnits="([\d.]+)"', open(f, encoding="utf-8", errors="replace").read())
        if m:
            tanks[os.path.basename(f)[5:-4].lower()] = float(m[1])
    out = {}
    for k, v in ships.items():
        if (v.get("sys") or {}).get("qd"):
            # the tank with the most name parts in common, all of them have to be in the class
            have = set(k.lower().split("_"))
            best = max((t for t in tanks if len(t.split("_")) > 1 and set(t.split("_")) <= have), key=len, default=None)
            if best:
                out[k] = tanks[best]
            else:
                lost.add(k)
    print("QT_DATA = r'''%s'''" % json.dumps({"drives": {k: v for k, v in sorted(drives.items()) if v}, "tanks": dict(sorted(out.items()))},
                                               separators=(",", ":")))
    print("%d drives, %d ships, without data: %s" % (len(drives), len(out), sorted(lost)), file=sys.stderr)


if __name__ == "__main__":
    main()
