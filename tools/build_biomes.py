"""Builds sc_biomes.py, the biome of every place, from the lists worked out of the planet files.

Those lists (biomes.json, biomes_share.json, names.json) and how they are made: README.md in the folder given.
Nyx I: from the climate map and the ranges the game's own plants grow in. Other bodies: the name of the ground brush.
Left out: Barren Rock and every body where only a color name exists, that would be a guess.

  py -3 tools/build_biomes.py D:/SC-Extract/biomes
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import sc_poi_data as poi  # noqa: E402

GUESS = {"Barren Rock"}
SKIP = {"Cellin"}               # its brush ranges don't match its own table
BORDER = .7                     # share of the ground around the place that has the same biome

HEAD = '''"""The biome of every place, made by tools/build_biomes.py from the game's planet files.

NAMES: a letter each. AT: {body: (check, letters)}, one letter per row of sc_poi_data.PLACES[body]: "." unknown,
a capital when another biome is close."""
import zlib

'''
CODE = '''

def check(rows):
    """Changes with every place added, moved or renamed."""
    return zlib.crc32("|".join(f"{r[0]},{r[3]},{r[4]},{r[5]}" for r in rows).encode("utf-8"))


def biomes(body, rows):
    """[(name, another one close by) or None] for the rows of a body. All None when the list is for other rows."""
    crc, letters = AT.get(body, (0, ""))
    if len(letters) != len(rows) or crc != check(rows):
        return [None] * len(rows)
    return [None if c == "." else (NAMES[c.lower()], c.isupper()) for c in letters]
'''


def main(root):
    at, share = (json.load(open(os.path.join(root, f), encoding="utf-8")) for f in ("biomes.json", "biomes_share.json"))
    names = sorted({v[0] for b in at if b not in SKIP for v in at[b].values()} - GUESS)
    code = {n: "abcdefghijklmnopqrstuvwxyz"[i] for i, n in enumerate(names)}
    space = {}
    exec(HEAD + CODE.replace("AT.get", "{}.get"), space)
    out = [HEAD + "NAMES = " + json.dumps({c: n for n, c in code.items()}), "AT = {"]
    for b, rows in poi.PLACES.items():
        s = ""
        for r in rows:
            k = f"{r[0]}|{r[3]}|{r[4]}|{r[5]}"
            v = at.get(b, {}).get(k)
            c = code.get(v[0], ".") if v and b not in SKIP else "."
            s += c.upper() if share.get(b, {}).get(k, 1) < BORDER else c
        if s.strip("."):
            out.append(f"    {json.dumps(b)}: ({space['check'](rows)},")
            out += [f"        {json.dumps(s[i:i + 100])}" for i in range(0, len(s), 100)]
            out[-1] += "),"
    with open(os.path.join(HERE, "..", "sc_biomes.py"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write("\n".join(out) + "\n}\n" + CODE)


if __name__ == "__main__":
    main(sys.argv[1])
