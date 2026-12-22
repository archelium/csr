"""Writes sc_blueprints.json from the game's own records, in the shape BlueprintIndex keeps:
{"version", "fetched", "rows": [{k, n, c, d, m, g, u}]}. Used while the SC-Wiki API is behind the
game (5.0 shipped while the API still served 4.10.3).

  py -3 tools/build_blueprints_game.py --dcb D:/SC-Extract/dcb
      --loc D:/SC-Extract/loc/Data/Localization/english/global.ini
      --build "D:/Program Files/Roberts Space Industries/StarCitizen/LIVE/build_manifest.id"

  k  blueprint record name (BP_CRAFT_...)          from crafting/blueprints/crafting/**
  c  output item class, lowercase                 the CraftingProcess_Creation entityClass
  n  output item name                             the entity's Localization Name, via global.ini
  g  category id, first 8 characters              CraftingBlueprint category
  d  available by default                         craftingglobalparams default whitelist
  u  [[contract debug name, chance, title]]       contracts whose BlueprintRewards pool holds it
  m  len(u)
Dismantle recipes are left out, as the wiki's list does. Developer tool, not part of the app.
"""
import argparse
import datetime
import glob
import json
import os
import re
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "sc_blueprints.json")
REF = re.compile(r'__ref="([0-9a-f-]{36})"')


def read_loc(path):
    loc = {}
    with open(path, encoding="utf-8-sig", errors="replace") as fh:
        for line in fh:
            if "=" in line:
                k, v = line.split("=", 1)
                loc[k.strip().lower()] = v.strip()
    return loc


def parse(path):
    try:
        return ET.parse(path).getroot()
    except ET.ParseError:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dcb", required=True)
    ap.add_argument("--loc", required=True)
    ap.add_argument("--build", required=True, help="the channel's build_manifest.id, for the version")
    a = ap.parse_args()
    rec = os.path.join(a.dcb, "libs/foundry/records")
    loc = read_loc(a.loc)
    man = json.load(open(a.build, encoding="utf-8"))["Data"]
    # the wiki's style: 4.10.3-LIVE.13165946
    version = "%s-LIVE.%s" % (".".join(str(man.get("Version", "")).split(".")[:3]), man.get("RequestedP4ChangeNum") or "")

    # blueprints
    bps = {}
    for f in glob.glob(os.path.join(rec, "crafting/blueprints/crafting/**/*.xml"), recursive=True):
        r = parse(f)
        if r is None:
            continue
        cb = r.find(".//CraftingBlueprint")
        cr = r.find(".//CraftingProcess_Creation")
        if cb is None or cr is None:
            continue
        bps[r.get("__ref")] = {"k": r.tag.split(".", 1)[-1], "ent": cr.get("entityClass"),
                               "g": (cb.get("category") or "")[:8]}

    # output entities: class name and display name
    want = {b["ent"] for b in bps.values()}
    ents = {}
    for f in glob.glob(os.path.join(rec, "entities/**/*.xml"), recursive=True):
        with open(f, encoding="utf-8", errors="replace") as fh:
            head = fh.read(800)
        m = REF.search(head)
        if not m or m.group(1) not in want:
            continue
        with open(f, encoding="utf-8", errors="replace") as fh:
            body = fh.read()
        cls = re.match(r"<\w+\.([^\s>]+)", body)
        nm = re.search(r'<Localization[^>]*\bName="@?([^"]+)"', body)
        ents[m.group(1)] = ((cls.group(1) if cls else "").lower(),
                            loc.get(nm.group(1).lower(), "") if nm else "")

    # default blueprints
    defaults = set()
    gp = parse(os.path.join(rec, "crafting/globalparams/craftingglobalparams.xml"))
    if gp is not None:
        for w in gp.iter("DefaultBlueprintSelection_Whitelist"):
            defaults |= {x.get("value") for x in w.iter("Reference")}

    # reward pools -> blueprints (weight share = chance inside the pool)
    pools = {}
    for f in glob.glob(os.path.join(rec, "crafting/blueprintrewards/**/*.xml"), recursive=True):
        r = parse(f)
        if r is None:
            continue
        items = [(x.get("blueprintRecord"), float(x.get("weight") or 1)) for x in r.iter("BlueprintReward")]
        tot = sum(w for _, w in items) or 1.0
        pools[r.get("__ref")] = [(b, w / tot) for b, w in items]

    # contracts -> pools
    unlock = {}
    for f in glob.glob(os.path.join(rec, "contracts/**/*.xml"), recursive=True):
        r = parse(f)
        if r is None:
            continue
        for c in (e for e in r.iter() if e.tag in ("Contract", "CareerContract", "ContractLegacy")):
            dbg = c.get("debugName") or ""
            t = next((p.get("value") for p in c.iter("ContractStringParam") if p.get("param") == "Title"), "")
            title = loc.get(t.lstrip("@").lower(), "") if t else ""
            for br in c.iter("BlueprintRewards"):
                chance = float(br.get("chance") or 1)
                for b, _share in pools.get(br.get("blueprintPool"), []):   # the wiki's chance: per contract
                    unlock.setdefault(b, {})[dbg] = [dbg, round(chance, 3), title]

    rows = []
    for ref, b in bps.items():
        cls, name = ents.get(b["ent"], ("", ""))
        name = (name or "").replace("\xa0", " ").strip()
        if not cls or not name or re.search(r"placeholder|test #|@LOC", name, re.I):
            continue
        u = sorted(unlock.get(ref, {}).values())
        rows.append({"k": b["k"], "n": name, "c": cls, "d": ref in defaults, "m": len(u), "g": b["g"], "u": u})
    rows.sort(key=lambda r: r["k"].lower())
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump({"version": version, "fetched": datetime.date.today().isoformat(), "source": "game files",
                   "rows": rows}, fh, ensure_ascii=False, separators=(",", ":"))
    print("%d blueprints (%d default, %d with missions) -> %s, version %s"
          % (len(rows), sum(r["d"] for r in rows), sum(1 for r in rows if r["m"]), OUT, version))


if __name__ == "__main__":
    sys.exit(main())
