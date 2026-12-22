"""Adds QT points from the game files to Kestrel's STARMAP in sc_slate.py, for Stanton, Pyro and Nyx.

Reads Data/ObjectContainers/PU/system/<sys>/<sys>system.socpak (unp4k extract of Data.p4k, filter
"<sys>system.socpak"; for Nyx "ObjectContainers/PU/system/nyx"), sums each child container's position
down the tree, names it through its starmap record (DCB extract) and global.ini.

  - Lagrange points ("CRU L2", "PYR1 L4") go in as 'lstation' named like the existing ones (CRU-L2).
  - Named one-offs (transit points, BRK breaker stations) go in as 'station', drawn with a label.
  - Repeats and coded points (QV stations, comm arrays, mining bases, Pyro clusters, RAB/RMB) go in as
    'poi', drawn as a dot with the name on hover.
Entries the starmap already has are left alone. Jump points are skipped (the map has the gateways).
Developer tool, not part of the app.

  py -3 tools/build_starmap_points.py --oc D:/SC-Extract/oc --dcb D:/SC-Extract/dcb
      --loc D:/SC-Extract/loc/Data/Localization/english/global.ini [--system stanton --system pyro --system nyx]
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
STARS = {"stanton": "Stanton", "pyro": "Pyro", "nyx": "Nyx"}
LAGRANGE = re.compile(r"^([A-Z]{3}\d?) L(\d)$")
POI = re.compile(r"^(QV Breaker Station|QV Extraction Station)$|^(Comm Array |Mining Base #|Cluster |RAB-|RMB-|PYAM-)")
NAMED = re.compile(r"^(Transit Point |QV Breaker Station BRK-)")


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


def classify(name):
    """(kind, map name) for a game point, or None to skip."""
    m = LAGRANGE.match(name)
    if m:
        return "lstation", "%s-L%s" % m.groups()
    if NAMED.match(name):
        return "station", name
    if POI.match(name):
        return "poi", name
    return None


def build(sm, sysn, pts, names):
    have = {r[0] for r in sm[sysn] if r[1] != "poi"}
    add = []
    for g, ab in pts:
        c = names.get(g) and classify(names[g])
        if not c or c[1] in have:
            continue
        kind, nm = c
        if kind != "poi":
            have.add(nm)
        add.append([nm, kind, "" if kind == "lstation" else STARS[sysn], round(ab[0] / 1e9, 4), round(ab[1] / 1e9, 4)])
    add.sort(key=lambda r: (r[1], r[0], r[3], r[4]))
    sm[sysn] = [r for r in sm[sysn] if r[1] != "poi"] + add
    return add


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--oc", required=True)
    ap.add_argument("--dcb", required=True)
    ap.add_argument("--loc", required=True)
    ap.add_argument("--system", action="append", choices=sorted(STARS))
    a = ap.parse_args()
    loc = read_loc(a.loc)
    with open(SLATE, encoding="utf-8") as fh:
        src = fh.read()
    m = re.search(r"const STARMAP=(\{.*?\});\n", src, re.S)
    sm = json.loads(m.group(1))
    for sysn in a.system or sorted(STARS):
        root = read_soc(os.path.join(a.oc, "Data/ObjectContainers/PU/system/%s/%ssystem.socpak" % (sysn, sysn)))
        pts = points(root)
        add = build(sm, sysn, pts, starmap_names(a.dcb, {g for g, _ in pts}, loc))
        print("%s: +%d lagrange, +%d stations, +%d points" % (sysn, sum(r[1] == "lstation" for r in add),
              sum(r[1] == "station" for r in add), sum(r[1] == "poi" for r in add)))
    new = json.dumps(sm, ensure_ascii=False, separators=(",", ":"))
    src = src[:m.start(1)] + new + src[m.end(1):]
    with open(SLATE, "w", encoding="utf-8") as fh:
        fh.write(src)


if __name__ == "__main__":
    sys.exit(main())
