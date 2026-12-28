"""Writes sc_poi_made.py: which picture made from the game files each place of the catalog has.

  python tools/build_poi_made.py D:/SC-Extract/site-pics/made.json

made.json: [[name, x, y, z, picture number], ...], written by the run that makes the pictures (site-pics/tools). Places with the
same layout share a picture. The pictures themselves are packed by tools/build_assets.py --add --pics D:/SC-Extract/site-pics."""
import json
import os
import sys
import zlib

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import sc_poi_data as poi  # noqa: E402

HEAD = '''"""The pictures of places made from the game files, written by tools/build_poi_made.py.

NUMBERS: {body or system: picture number per row of sc_poi_data, in its order, -1 for none}. CHECK: what they were
counted on. When sc_poi_data.py changes without them they are left out, a wrong picture is worse than none."""
import zlib

'''
CODE = '''

def tables(raw):
    return [*raw.PLACES.items(), *raw.SPACE.items()]


def check(raw):
    return zlib.crc32(repr([[k, [r[3:6] for r in rows]] for k, rows in tables(raw)]).encode())


def rows(raw):
    """["m12" or ""] for every place, bodies first, then space, as the catalog counts them."""
    if check(raw) != CHECK:
        return []
    return ["" if n < 0 else f"m{n}" for k, _ in tables(raw) for n in NUMBERS[k]]


_NAMES = {}


def by_name(name, raw=None):
    """The picture of the one place with this name, "" when none or several have it."""
    if not _NAMES:
        if raw is None:
            import sc_poi_data as raw
        seen = {}
        for r, key in zip((r for _, t in tables(raw) for r in t), rows(raw)):
            seen.setdefault(r[0].lower(), []).append(key)
        _NAMES.update({n: k[0] for n, k in seen.items() if len(k) == 1 and k[0]} or {"": ""})
    return _NAMES.get(str(name or "").lower(), "")
'''


def main(src):
    want = {(n, x, y, z): i for n, x, y, z, i in json.load(open(src, encoding="utf-8"))}
    tables = [*poi.PLACES.items(), *poi.SPACE.items()]
    numbers = {k: [want.pop((r[0], *r[3:6]), -1) for r in rows] for k, rows in tables}
    if want:
        raise SystemExit(f"{len(want)} places of {src} are not in sc_poi_data.py, the first: {next(iter(want))}")
    check = zlib.crc32(repr([[k, [r[3:6] for r in rows]] for k, rows in tables]).encode())
    with open(os.path.join(HERE, "sc_poi_made.py"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(HEAD + f"CHECK = {check}\nNUMBERS = {{\n")
        for k, v in numbers.items():
            fh.write(f"    {json.dumps(k)}: {json.dumps(v, separators=(',', ':'))},\n")
        fh.write("}\n" + CODE)
    all_ = [n for v in numbers.values() for n in v if n >= 0]
    print(len(all_), "places,", len(set(all_)), "pictures")


if __name__ == "__main__":
    main(sys.argv[1])
