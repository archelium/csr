"""Adds Nyx's QT points from the game files to Kestrel's STARMAP in sc_slate.py.

Reads Data/ObjectContainers/PU/system/nyx/nyxsystem.socpak (unp4k extract of Data.p4k, filter
"ObjectContainers/PU/system/nyx"), sums each child container's position down the tree, names it
through its starmap record (DCB extract) and global.ini.

Named points (transit points, BRK breaker stations) go in as 'station', drawn with a label.
Unnamed repeats (QV Breaker Station, QV Extraction Station) go in as 'poi', drawn as a dot.
Entries the starmap already has are left alone. Developer tool, not part of the app.

  py -3 tools/build_starmap_nyx.py --oc D:/SC-Extract/oc --dcb D:/SC-Extract/dcb
      --loc D:/SC-Extract/loc/Data/Localization/english/global.ini
"""
import argparse
import glob
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
SLATE = os.path.join(HERE, "..", "sc_slate.py")
STAR = "Nyx"
GENERIC = {"QV Breaker Station", "QV Extraction Station"}
SKIP = {"Nyx", "Nyx I", "Nyx - Pyro Jump Point", "Nyx - Stanton Jump Point"}


def read_soc(path):
    z = zipfile.ZipFile(path)
    name = os.path.splitext(os.path.basename(path))[0] + ".xml"
    i = z.getinfo(name)
    i.orig_filename = name   # the pack's local headers use backslashes
    return ET.fromstring(z.open(i).read())


def points(root):
    out = []

    def walk(el, base):
        for ch in el.findall("./ChildObjectContainers/Child"):
            p = [float(v) for v in ch.get("pos", "0,0,0").split(",")]
            ab = [base[k] + p[k] for k in range(3)]
            if ch.get("starMapRecord"):
                out.append((ch.get("starMapRecord"), ab))
            walk(ch, ab)
    walk(root, [0.0, 0.0, 0.0])
    return out


def starmap_names(dcb, guids, loc):
    names = {}
    for f in glob.glob(os.path.join(dcb, "libs/foundry/records/starmap/**/*.xml"), recursive=True):
        with open(f, encoding="utf-8", errors="replace") as fh:
            head = fh.read(4000)
        m = re.search(r'__ref="([0-9a-f-]{36})"', head)
        if not m or m.group(1) not in guids:
            continue
        n = re.search(r'\bname="@?([^"]+)"', head)
        key = n.group(1) if n else ""
        names[m.group(1)] = loc.get(key.lower(), key)
    return names


def read_loc(path):
    loc = {}
    with open(path, encoding="utf-8-sig", errors="replace") as fh:
        for line in fh:
            if "=" in line:
                k, v = line.split("=", 1)
                loc[k.strip().lower()] = v.strip()
    return loc


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--oc", required=True)
    ap.add_argument("--dcb", required=True)
    ap.add_argument("--loc", required=True)
    a = ap.parse_args()
    root = read_soc(os.path.join(a.oc, "Data/ObjectContainers/PU/system/nyx/nyxsystem.socpak"))
    pts = points(root)
    names = starmap_names(a.dcb, {g for g, _ in pts}, read_loc(a.loc))
    with open(SLATE, encoding="utf-8") as fh:
        src = fh.read()
    m = re.search(r"const STARMAP=(\{.*?\});\n", src, re.S)
    sm = json.loads(m.group(1))
    have = {r[0] for r in sm["nyx"]}
    add = []
    for g, ab in pts:
        nm = names.get(g)
        if not nm or nm in SKIP or nm in have:
            continue
        kind = "poi" if nm in GENERIC else "station"
        if kind == "station":
            have.add(nm)
        add.append([nm, kind, STAR, round(ab[0] / 1e9, 4), round(ab[1] / 1e9, 4)])
    add.sort(key=lambda r: (r[1], r[0], r[3], r[4]))
    sm["nyx"] = [r for r in sm["nyx"] if r[1] != "poi"] + add
    new = json.dumps(sm, ensure_ascii=False, separators=(",", ":"))
    src = src[:m.start(1)] + new + src[m.end(1):]
    with open(SLATE, "w", encoding="utf-8") as fh:
        fh.write(src)
    print("nyx: +%d stations, +%d points" % (sum(r[1] == "station" for r in add),
                                             sum(r[1] == "poi" for r in add)))


if __name__ == "__main__":
    sys.exit(main())
