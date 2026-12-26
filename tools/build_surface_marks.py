"""Builds sc_slate_marks.py: the named quantum markers on Nyx I with their positions, for Kestrel's SURFACE map.

Reads nyx1.socpak (unp4k extract of Data.p4k, filter "ObjectContainers/PU/system/nyx/nyx1.socpak"). Its nyx1.xml nests
sector > cluster (the area) > location (the marker), each with a position and turn relative to its parent. The names are
the ones Game.log writes. Developer tool, not part of the app. Run it again after a patch that moves the outposts.

  py -3 tools/build_surface_marks.py --oc D:/SC-Extract/oc
"""
import argparse
import json
import os
import re
import xml.etree.ElementTree as ET
import zipfile

HERE = os.path.dirname(os.path.abspath(__file__))
NAMED = re.compile(r"^(.+?) \((.+)\)$")
KIND = {"securitypost": "security", "outlaw": "cache", "moisture": "agriculture", "campsite": "xs", "game": "xs", "communications": "xs", "cave": "xs"}


def turn(q, v):
    """v turned by the unit quaternion q (w, x, y, z)"""
    w, x, y, z = q
    a = (y * v[2] - z * v[1], z * v[0] - x * v[2], x * v[1] - y * v[0])
    b = (y * a[2] - z * a[1], z * a[0] - x * a[2], x * a[1] - y * a[0])
    return [v[i] + 2 * (w * a[i] + b[i]) for i in range(3)]


def times(a, b):
    w, x, y, z = a
    W, X, Y, Z = b
    return [w * W - x * X - y * Y - z * Z, w * X + x * W + y * Z - z * Y, w * Y - x * Z + y * W + z * X, w * Z + x * Y - y * X + z * W]


def marks(root):
    """[[name, x, y, z, kind]] in metres from the planet's centre, file order"""
    out = []

    def walk(e, p, r):
        for k in e.findall("ChildObjectContainers/Child"):
            v = turn(r, [float(x) for x in k.get("pos", "0,0,0").split(",")])
            at, q = [p[i] + v[i] for i in range(3)], times(r, [float(x) for x in k.get("rot", "1,0,0,0").split(",")])
            m = NAMED.match(k.get("entityName") or "")
            if m and m.group(1).startswith("location_ht_a_"):
                kind = m.group(1)[len("location_ht_a_"):].split("_")[0]
                out.append([m.group(2)] + [int(round(x, -1)) for x in at] + [KIND.get(kind, kind)])
            walk(k, at, q)
    walk(root, [0, 0, 0], [1, 0, 0, 0])
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--oc", required=True)
    z = zipfile.ZipFile(os.path.join(ap.parse_args().oc, "Data/ObjectContainers/PU/system/nyx/nyx1.socpak"))
    info = next(i for i in z.infolist() if i.filename.replace("\\", "/").lower() in ("nyx1.xml", "nyx1/nyx1.xml"))
    try:
        data = z.read(info)
    except zipfile.BadZipFile:      # the header inside spells the path with backslashes
        info.orig_filename = info.filename.replace("/", "\\")
        data = z.read(info)
    got = marks(ET.fromstring(data))
    with open(os.path.join(HERE, "..", "sc_slate_marks.py"), "w", encoding="utf-8", newline="\n") as f:
        f.write('"""Named markers on Nyx I: [name, x, y, z in metres from the centre, kind]. Made by tools/build_surface_marks.py."""\n')
        f.write("MARKS = {'Nyx I': [\n" + "".join("    %s,\n" % json.dumps(m, ensure_ascii=False) for m in got) + "]}\n")
    print(len(got), "markers")


if __name__ == "__main__":
    main()
