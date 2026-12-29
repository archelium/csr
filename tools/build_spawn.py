"""Builds sc_spawn.json.gz: the parts of every ship in the order the game numbers them when it spawns the ship.

    python tools/build_spawn.py --dcb <folder with libs/> --loc <global.ini>

Run it after tools/build_specs.py. The order was read off the logs: a part, then what is in it, slots by the CRC-32C of their
name, rising. The log prints the same checksum as PortCrc.

{"version": of sc_specs.json, "ships": {class: [[slot path, part class], ...]}}, stock parts, everything in the ship included."""
import argparse
import gzip
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [HERE, os.path.join(HERE, "tools")]
import build_specs as B  # noqa: E402

DEEP = 8


def _table():
    out = []
    for i in range(256):
        for _ in range(8):
            i = (i >> 1) ^ (0x82F63B78 if i & 1 else 0)
        out.append(i)
    return out


_T = _table()


def crc32c(text):
    c = 0xFFFFFFFF
    for b in text.encode("utf-8"):
        c = (c >> 8) ^ _T[(c ^ b) & 255]
    return c ^ 0xFFFFFFFF


def order(rec, c, own=None, path="", deep=0):
    """[[path, class]] of everything in a record's stock loadout. own: what the ship puts in instead of the part's own."""
    es = [(e, rec.of(e)) for e in (own if own is not None and len(own) else B.entries(c))]
    out = []
    for e, g in sorted((x for x in es if x[1]), key=lambda x: crc32c(x[0].get("itemPortName") or "")):
        here = f"{path}/{e.get('itemPortName')}" if path else e.get("itemPortName") or ""
        out.append([here, B.cls(g)])
        inner = e.find("loadout/SItemPortLoadoutManualParams/entries")
        if deep < DEEP:
            out += order(rec, rec.parse(g), list(inner) if inner is not None else None, here, deep + 1)
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dcb", required=True)
    ap.add_argument("--loc", required=True)
    a = ap.parse_args()
    with open(os.path.join(HERE, "sc_ships_game.json"), encoding="utf-8") as fh:
        ships = json.load(fh)["ships"]
    with open(os.path.join(HERE, "sc_specs.json"), encoding="utf-8") as fh:
        specs = json.load(fh)
    rec = B.Records(a.dcb)
    files = B.fleet(rec, B.texts(a.loc), ships)[0]
    out = {k: order(rec, rec.parse(f)) for k, f in sorted(files.items()) if k in specs["ships"]}
    raw = json.dumps({"version": specs["version"], "ships": out}, separators=(",", ":")).encode("utf-8")
    with open(os.path.join(HERE, "sc_spawn.json.gz"), "wb") as fh:
        fh.write(gzip.compress(raw, 9, mtime=0))
    print(len(out), "ships,", sum(map(len, out.values())), "parts, most", max(map(len, out.values())), os.path.getsize(os.path.join(HERE, "sc_spawn.json.gz")), "bytes")


if __name__ == "__main__":
    main()
