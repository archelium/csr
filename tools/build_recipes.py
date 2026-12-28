"""Builds sc_recipes.json: what each blueprint needs and how long it takes, from the game's own records.

    python tools/build_recipes.py --dcb <folder with Game2.dcb and libs/> --loc <global.ini> --version <build>

Run it after a patch, after tools/build_catalogs_game.py. Reads only the crafting folder, some 1,700 small files. Close the game first.
The records name their materials by id only, the names come out of Game2.dcb itself.

  materials: [[name, 1 counted in pieces, 0 in SCU]]
  recipes:   [[seconds, [[material, amount, part, lowest quality or 0]]]], each one once
  of:        {blueprint key: number of its recipe}"""
import argparse
import datetime
import glob
import json
import mmap
import os
import re
import struct
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ANCHOR = ("0b83f4b2-1d15-4843-aa94-29f2b40a5cbe", b"EntityClassDefinition.Harvestable_Mineral_1H_Carinite\0")
# the ones whose record and text have different names
ALIAS = {"rmc": "Recycled Material Composite", "harvestable_degnous": "Degnous Root", "harvestable_ore_1h_saldyniumore": "Saldynium (Ore)", "quantanium": "Quantainium"}
PARTS = {"<= PLACEHOLDER =>": "", "Signal Provessor": "Signal Processor"}


def texts(path):
    out = {}
    with open(path, encoding="utf-8-sig", errors="replace") as fh:
        for line in fh:
            k, _, v = line.partition("=")
            out[k.split(",")[0].strip().lower()] = v.strip()
    return out


class Names:
    """The record names of Game2.dcb by id. A record is name, file and type as offsets, then its id."""

    def __init__(self, path):
        self.fh = open(path, "rb")
        self.m = mmap.mmap(self.fh.fileno(), 0, access=mmap.ACCESS_READ)
        at = re.compile(re.escape(ANCHOR[1]), re.I).search(self.m)
        if not at:
            raise SystemExit("the anchor record is gone from Game2.dcb, take another one")
        self.base = at.start() - self.offset(ANCHOR[0])

    def offset(self, ref):
        h = bytes.fromhex(ref.replace("-", ""))
        p = self.m.find(h[6:8][::-1] + h[4:6][::-1] + h[0:4][::-1] + h[8:][::-1])
        if p < 16:
            raise SystemExit(f"{ref} is not in Game2.dcb")
        return struct.unpack("<i", self.m[p - 16:p - 12])[0]

    def name(self, ref):
        a = self.base + self.offset(ref)
        return self.m[a:self.m.find(b"\0", a)].decode("latin1").split(".", 1)[-1]


def nice(name, loc):
    low = name.lower()
    if low in ALIAS:
        return ALIAS[low]
    for k in (f"items_commodities_{low}", f"item_name_{low}", f"item_name{low}"):
        if loc.get(k):
            return loc[k]
    return re.sub(r"(?i)^harvestable_(mineral|trophy|ore)_1h_", "", name).replace("_", " ").title()


def costs(node, loc, slot="", out=None):
    """[(kind, id, amount, part, quality)] of a recipe. A choice of one part has one way to fill it in every recipe so far."""
    out = [] if out is None else out
    for c in node:
        if c.tag == "CraftingCost_Select":
            info = c.find("nameInfo")
            name = loc.get((info.get("displayName") or "").lstrip("@").lower(), "") if info is not None else ""
            if c.find("options") is not None:
                costs(c.find("options"), loc, name or slot, out)
        elif c.tag == "CraftingCost_Resource":
            q = c.find(".//SStandardCargoUnit")
            if q is None:
                raise SystemExit("a resource without an amount in SCU")
            out.append((0, c.get("resource"), round(float(q.get("standardCargoUnits")), 4), slot, int(float(c.get("minQuality") or 0))))
        elif c.tag == "CraftingCost_Item":
            out.append((1, c.get("entityClass") or c.get("item"), int(float(c.get("quantity") or 1)), slot, int(float(c.get("minQuality") or 0))))
        elif c.tag in ("mandatoryCost", "optionalCosts"):
            costs(c, loc, slot, out)
    return out


def build(dcb, loc, names, keys):
    """keys: the blueprints of the catalog, others are left out."""
    mats, number, recipes, seen, of = [], {}, [], {}, {}
    for f in sorted(glob.glob(os.path.join(dcb, "libs/foundry/records/crafting/blueprints/crafting/**/*.xml"), recursive=True)):
        r = ET.parse(f).getroot()
        key = r.tag.split(".", 1)[-1]
        rc = r.find(".//CraftingRecipeCosts")
        if rc is None or key not in keys:
            continue
        t = rc.find(".//TimeValue_Partitioned")
        sec = sum(int(t.get(k) or 0) * n for k, n in (("days", 86400), ("hours", 3600), ("minutes", 60), ("seconds", 1))) if t is not None else 0
        need = []
        for kind, ref, amount, slot, quality in costs(rc, loc):
            if ref not in number:
                number[ref] = len(mats)
                mats.append([nice(names.name(ref), loc), kind])
            need.append([number[ref], amount, PARTS.get(slot, slot), quality if quality > 1 else 0])
        if need:
            k = json.dumps([sec, need])
            if k not in seen:
                seen[k] = len(recipes)
                recipes.append([sec, need])
            of[key] = seen[k]
    return mats, recipes, of


def main():
    ap = argparse.ArgumentParser()
    for x in ("--dcb", "--loc", "--version"):
        ap.add_argument(x, required=True)
    a = ap.parse_args()
    with open(os.path.join(HERE, "sc_blueprints.json"), encoding="utf-8") as fh:
        keys = [r["k"] for r in json.load(fh)["rows"]]
    mats, recipes, of = build(a.dcb, texts(a.loc), Names(os.path.join(a.dcb, "Game2.dcb")), set(keys))
    of = {k: of[k] for k in keys if k in of}
    with open(os.path.join(HERE, "sc_recipes.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump({"version": a.version, "fetched": datetime.date.today().isoformat(), "source": "game files", "materials": mats, "recipes": recipes, "of": of}, fh,
                  ensure_ascii=False, separators=(",", ":"))
    print(f"{len(of)} of {len(keys)} blueprints, {len(recipes)} recipes, {len(mats)} materials:", ", ".join(sorted(m[0] for m in mats)))


if __name__ == "__main__":
    main()
