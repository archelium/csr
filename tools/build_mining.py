"""Writes sc_ores.json from the game's own files: which ore is where, and the number the scanner shows for one rock.

  py -3 tools/build_mining.py --dcb D:/SC-Extract/dcb --oc D:/SC-Extract/oc --version 5.0.205-LIVE.13486822

--dcb and --oc as for build_pois.py, unpacked from the build named with --version. Run it after every patch.

Planets and moons except Nyx I, belts and Lagrange points: harvestable/providerpresets lists the rocks with their weight, a
socpak says which list it uses. In space the list hangs on an asteroid cloud, the cloud on the Lagrange point's socpak.
Nyx I (5.0) has its rocks in the planet file nyx1.ale, by kind of ground, without a weight for the whole planet.
The number is the rock's radar signature. The rocks of Nyx I have their own, about half.

ores    {name: number}, nyx {name: number on Nyx I}
gems    {name: [number, "veh" or "hand"]}
places  [code, name, system, {ship ore: percent of the ship rocks, null when not known}, [gems by vehicle], [gems by hand],
         nearest refinery in the system or null]
at      {station: code} of the stations at a Lagrange point or in a belt whose name doesn't say it
refineries  [[name, system]]"""
import argparse
import collections
import glob
import json
import math
import os
import re
import sys
import xml.etree.ElementTree as ET
import zipfile
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import sc_poi_data  # noqa: E402
import sc_stats  # noqa: E402

REC = "libs/foundry/records/"
FIXED = {"aaronhalo": ("Aaron Halo", "stanton"), "stanton2c_belt": ("Yela Belt", "stanton"), "pyro_akirocluster": ("Akiro Cluster", "pyro"),
         "nyx_glaciemring": ("Glaciem Ring", "nyx"), "nyx_keegerbelt": ("Keeger Belt", "nyx")}
STAR = {"stanton1": "HUR", "stanton2": "CRU", "stanton3": "ARC", "stanton4": "MIC"}
NAMES = {"aluminium": "Aluminum"}
CLOSE_GM = .05
REFINERY = 5                # its place in starmapamenitytypes, the order of @Maps_Amenities_* in the game
# not in the starmap record's list of services, the terminal is there
MORE_REFINERIES = [["Levski", "nyx"]]


def texts(root, pattern):
    files = glob.glob(os.path.join(root, REC, pattern), recursive=True)

    def read(p):
        with open(p, encoding="utf-8", errors="replace") as fh:
            return os.path.basename(p)[:-4], fh.read()
    with ThreadPoolExecutor(8) as ex:
        return list(ex.map(read, files))


def guid(s):
    return re.search(r'__ref="([^"]+)"', s).group(1)


def rock(name):
    """("ship"|"veh"|"hand", ore) of a preset or an entity, None for anything else."""
    n = re.sub(r"_v5$", "", name.lower())
    m = re.match(r"mining_(?:asteroid)?(?:common|uncommon|rare|epic|legendary)_(\w+)$|mineablerock_(?:surface|asteroid)(?:common|uncommon|rare|epic|legendary)_(\w+)$", n)
    kind = "ship"
    if not m:
        m, kind = re.match(r"(?:groundvehiclemining|mineablerock_groundvehicle)_([a-z]+)(?:_small|_large)?()$", n), "veh"
    if not m:
        m, kind = re.match(r"(?:fpsmining|mineablerock_fps)_([a-z]+)(?:_small|_large|_pure_small)?()$", n), "hand"
    ore = m and (m.group(1) or m.group(2))
    return (kind, NAMES.get(ore, ore.capitalize())) if ore and ore != "template" else None


def signature(s):
    m = re.search(r"<signatures>(.*?)</signatures>", s, re.S)
    return round(max([float(x) for x in re.findall(r'value="([^"]+)"', m.group(1))] or [0])) if m else 0


def entry(z, i):
    """The pack's local headers use backslashes, its directory doesn't."""
    for name in (i.filename, i.filename.replace("/", "\\")):
        i.orig_filename = name
        try:
            return z.open(i).read()
        except (zipfile.BadZipFile, KeyError):
            continue
    return b""


def containers(oc, lists):
    """({socpak: its own xml}, {rock list: socpaks that use it}, bytes of nyx1.ale)"""
    own, users, ale = {}, collections.defaultdict(set), b""
    keys = {g.encode(): n for g, n in lists.items()}
    for p in glob.glob(os.path.join(oc, "**", "*.socpak"), recursive=True):
        base = os.path.basename(p)[:-7].lower()
        with zipfile.ZipFile(p) as z:
            for i in z.infolist():
                n = i.filename.replace("\\", "/").split("/")[-1].lower()
                if n == base + ".xml":
                    own[base] = entry(z, i).decode("utf-8", "replace").lower()
                if base == "nyx1" and n == "nyx1.ale":
                    ale = entry(z, i)
                elif n.endswith((".xml", ".soc", ".entxml")) and i.file_size < 3e7:
                    d = entry(z, i)
                    for k, name in keys.items():
                        if k in d:
                            users[name].add(base)
    return own, users, ale


def lagrange_name(base):
    m = re.match(r"(stanton|pyro)(\d)_l(\d)$", base)
    return f"{STAR.get(m[1] + m[2], 'PYR' + m[2])}-L{m[3]}" if m else None


def build(a):
    ent = {guid(s): (n, signature(s)) for n, s in texts(a.dcb, "entities/mineable/*.xml")}
    preset = {}
    for n, s in texts(a.dcb, "harvestable/harvestablepresets/**/*.xml"):
        m = re.search(r'entityClass="([^"]+)"', s)
        if m and m.group(1) in ent and rock(n):
            preset[guid(s)] = (*rock(n), ent[m.group(1)][1])
    ores, nyx, gems, lists, rocks = {}, {}, {}, {}, {}

    def number(into, name, v):
        if into.setdefault(name, v) != v:
            sys.exit(f"{name} has two numbers: {into[name]} and {v}")

    for n, s in texts(a.dcb, "harvestable/providerpresets/system/**/*.xml"):
        got = {"ship": {}, "veh": set(), "hand": set()}
        for e in ET.fromstring(s).iter("HarvestableElement"):
            k = preset.get(e.get("harvestable"))
            w = float(e.get("relativeProbability") or 0)
            if not k or w <= 0:
                continue
            if k[0] == "ship":
                got["ship"][k[1]] = got["ship"].get(k[1], 0) + w
                number(ores, k[1], k[2])
            else:
                got[k[0]].add(k[1])
                number(gems, k[1], (k[2], k[0]))
        if got["ship"]:
            lists[guid(s)] = n[4:] if n.startswith("hpp_") else n
            total = sum(got["ship"].values())
            got["ship"] = {o: round(100 * v / total) for o, v in sorted(got["ship"].items(), key=lambda q: -q[1])}
            rocks[lists[guid(s)]] = got

    own, users, ale = containers(a.oc, lists)
    if not own or not ale:
        sys.exit("No socpaks in --oc")
    places = []
    body = {v["code"]: (n, v["sys"]) for n, v in sc_poi_data.BODIES.items()}

    def add(code, name, sysn, got):
        places.append([code, name, sysn, got["ship"], sorted(got["veh"]), sorted(got["hand"])])

    for name, got in rocks.items():
        if name in body:
            add(name, *body[name], got)
        elif name in FIXED:
            add(name, *FIXED[name], got)
    points = {}
    for base, xml in own.items():
        if lagrange_name(base):
            used = {n for n, u in users.items() if n in rocks and any(c + ".socpak" in xml for c in u)}
            if used:
                if len(used) > 1:
                    sys.exit(f"{base} uses {used}")
                points[base] = used.pop()
    for base in sorted(points):
        add(base, lagrange_name(base), re.match(r"[a-z]+", base)[0], rocks[points[base]])

    got = {"ship": {}, "veh": set(), "hand": set()}
    for g in set(re.findall(rb'"entityClass": "([0-9a-f-]{36})"', ale)):
        n = ent.get(g.decode())
        k = n and rock(n[0])
        if k and k[0] == "ship":
            got["ship"][k[1]] = None
            number(nyx, k[1], n[1])
        elif k:
            got[k[0]].add(k[1])
            number(gems, k[1], (n[1], k[0]))
    got["ship"] = dict(sorted(got["ship"].items()))
    add("nyx1", *body["nyx1"], got)

    at, refineries = {}, []
    space = [(r[0], s, r[1], r[3:6]) for s, L in sc_poi_data.SPACE.items() for r in L]
    lag = {lagrange_name(b): b for b in points}
    marks = [(lag.get(n.replace(" L", "-L")), xyz) for n, s, k, xyz in space if n.replace(" L", "-L") in lag]
    for n, s, k, xyz in space:
        if k == "city" and not re.match(r"[A-Z]{3}-L\d", n):
            near = min(((math.dist(xyz, m) / 1e9, c) for c, m in marks if c), default=None)
            if near and near[0] < CLOSE_GM:
                at[n] = near[1]
    types = re.findall(r'value="([^"]+)"', texts(a.dcb, "starmapamenitytypes/starmapamenitytypes.xml")[0][1])
    for n, s in texts(a.dcb, "starmap/pu/**/*.xml"):
        i, m = s.find("<amenities"), re.search(r"StarMapObject\.(\S+) ", s)
        if m and i >= 0 and types[REFINERY] in s[i:s.find("</amenities")]:
            name, sysn = sc_stats.place_name(m.group(1))[:2]
            name = re.sub(r"^([A-Z]{3}-L\d)\b.*", r"\1", name).replace(" Station", "")
            if not re.search(r"rest stop|orbit station", name):        # records of stations that were never built
                refineries.append([name, sysn.lower()])
    refineries = sorted(refineries + MORE_REFINERIES, key=lambda q: (["stanton", "pyro", "nyx"].index(q[1]), q[0]))
    spot = {}                   # where the refineries are, in Gm from the star
    for name, sysn in refineries:
        base = re.sub(r"\s*\(.*", "", name)
        for n, s, k, xyz in space:
            if s == sysn and (n == base or n == base + " Station" or n.startswith(base + " ") and re.match(r"[A-Z]{3}-L\d$", base)):
                spot[name] = (sysn, [v / 1e9 for v in xyz])
        for b, rows in sc_poi_data.PLACES.items():
            if name not in spot and sc_poi_data.BODIES[b]["sys"] == sysn and any(r[0] in (base, base + " Station") for r in rows):
                spot[name] = (sysn, sc_poi_data.BODIES[b]["c"])
    lost = [r[0] for r in refineries if r[0] not in spot]
    if lost:
        print("no position:", lost)
    for p in places:
        c = next((v["c"] for v in sc_poi_data.BODIES.values() if v["code"] == p[0].split("_")[0]), None) if "_l" not in p[0] else next(
            ([v / 1e9 for v in m] for b, m in marks if b == p[0]), None)
        near = min(((math.dist(c, xyz), n) for n, (s, xyz) in spot.items() if s == p[2]), default=None) if c else None
        p.append(near[1] if near else "Levski" if p[0] == "nyx_glaciemring" else None)
    return {"v": 1, "build": a.version, "ores": dict(sorted(ores.items())), "nyx": dict(sorted(nyx.items())),
            "gems": {n: list(v) for n, v in sorted(gems.items())}, "places": sorted(places, key=lambda p: p[0]), "at": at, "refineries": refineries}


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--dcb", required=True)
    ap.add_argument("--oc", required=True)
    ap.add_argument("--version", required=True)
    ap.add_argument("--out", default=os.path.join(HERE, "sc_ores.json"))
    a = ap.parse_args()
    d = build(a)
    with open(a.out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(d, fh, ensure_ascii=False, separators=(",", ":"))
        fh.write("\n")
    print(f"{len(d['ores'])} ores, {len(d['gems'])} gems, {len(d['places'])} places, {len(d['refineries'])} refineries, {os.path.getsize(a.out)} bytes")
