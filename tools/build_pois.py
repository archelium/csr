"""Builds sc_poi_data.py: every place in Stanton, Pyro and Nyx with its exact position, from the game's own files.

Bodies: each planet's and moon's socpak lists its places with a position in metres from the centre, in the frame that turns
with the body. Most carry a starmap record (DCB extract), which has the name (global.ini), whether the starmap shows it and
how close quantum travel gets. Nyx I nests sector > cluster (the area) > location and spells the names out, see
build_surface_marks.py. Space: <sys>system.socpak and the containers it links (Lagrange points, gateways, belts), in metres
from the star. The turn a star or planet starts with is its spin, positions under it are not turned.

Places without a name keep the type their files give away (a cave system, a crashed Caterpillar) and are flagged. Mission
markup, city tiles, turrets and loose props are left out and counted. Nothing is placed by guessing.

Needs an unp4k extract of ObjectContainers/PU/system/{stanton,pyro,nyx}, the DCB records and global.ini. Developer tool.

  py -3 tools/build_pois.py --oc D:/SC-Extract/oc --dcb D:/SC-Extract/dcb
      --loc D:/SC-Extract/loc/Data/Localization/english/global.ini [--report report.txt]
"""
import argparse
import collections
import glob
import json
import math
import os
import re
import xml.etree.ElementTree as ET
import zipfile

from build_surface_marks import times, turn

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "sc_poi_data.py")
SYSTEMS = ("stanton", "pyro", "nyx")
BODY = re.compile(r"/(stanton\d[a-f]?|pyro\d[a-f]?|nyx\d)\.socpak$")
SPIN = re.compile(r"/(stantonstar|pyrostar|nyxstar|stanton\d[a-f]?|pyro\d[a-f]?|nyx\d)\.socpak$")
#: a place this high above the ground is in orbit, km
ORBIT = 60

#: what a code says about a place, first match wins: (pattern on "entityName file", group, type). None: not a place.
RULES = [(re.compile(p, re.I), g, t) for p, g, t in (
    (r"tiles_|dropship_landing|ai_landing_area|markup|rooftop_|turret|transitpillar|asteroidarena|platform_laser|holidaybox"
     r"|ds_fixture|_ovrly_|orison_bg|siege_all|prison_ext_addon|prison_building|borehole_b|ocmodifier|spce_hjck|mercenarymission"
     r"|sa_static|spacescape|gascloud|ambience|skybox|kopion_lab|orison_shipyard|game_logic|location_ht_a_probe|asteroidfield", None, None),
    (r"_(rock|sand|acidic)\d+_\w*(unoc|occu)|cave_", "cave", "Cave"),
    (r"terraformer", "facility", "Terraformer"),
    (r"meteorite", "other", "Meteorite"),
    (r"memorial", "other", "Memorial"),
    (r"campsite", "outpost", "Campsite"),
    (r"communications", "outpost", "Survey Site"),
    (r"rs_ext_\w+-\w+_jp|rs_ext_stan-", "city", "Gateway"),
    (r"rs_ext_|rs_asmbl|loc_rr_|rs_ass_", "city", "Station"),
    (r"ab_tsg|glaciem_ring_wtn|vsi_asmbl|wtn_", "city", "Station"),
    (r"childcloud_s|nav_buoy|rng_mrk|spt_\w+_strc|gds_|jp_structure|childcloud|gas_med|jumppointlocationsecurity|_segment_mission_"
     r"|_segment_|rs_ext_ptn|ast_cluster_med|kaboos|lg_child|fakelandingpad|debris_|_bg |emptyorbitoc|aaronhalo|occu_test", None, None),
    (r"bennyhenge", "other", "Benny Henge"),
    (r"relay_", "space", "Comm Relay"),
    (r"childcloud", "space", "Asteroid Cluster"),
    (r"asteroid_cluster|cluster_modular|asteroidcluster|nyx_asteroid_gen", "space", "Asteroid Cluster"),
    (r"privateminingasteroid", "space", "Mining Claim"),
    (r"shipgraveyard", "wreck", "Wreck Field"),
    (r"javelin.*crash", "wreck", "Javelin Wreck"),
    (r"drlct_\w*(caterpillar|ctplr|ctrplr)", "wreck", "Caterpillar Wreck"),
    (r"drlct_\w*(cutlass|cutlss)", "wreck", "Cutlass Wreck"),
    (r"drlct_\w*(starfarer|strfer)", "wreck", "Starfarer Wreck"),
    (r"drlct_\w*(freelancer|frlncr)", "wreck", "Freelancer Wreck"),
    (r"drlct_\w*(constellation|cnstltn)", "wreck", "Constellation Wreck"),
    (r"drlct_\w*rclmr", "wreck", "Reclaimer Wreck"),
    (r"drlct_890|drlct_\d+i_", "wreck", "Ship Wreck"),
    (r"wrecksite", "wreck", "Ship Wreck"),
    (r"drlct_stl?mnt|ruin_|hyrdona|bloodshotridge", "derelict", "Derelict Settlement"),
    (r"drlct|abandoned_", "derelict", "Derelict Outpost"),
    (r"pbay_cluster", "outpost", "Landing Pads"),
    (r"sr_layout", "facility", "Surface Relay"),
    (r"fob_abnd", "derelict", "Abandoned FOB"),
    (r"hideout", "security", "Bunker"),
    (r"col_bnkr|frontierbunker_occu(?!_test)", "security", "Frontier Bunker"),
    (r"securitypost|security_post|sp_opal|sp_wan|securitycenter|mtsc_", "security", "Security Post"),
    (r"asd_facility", "facility", "Onyx Facility"),
    (r"researchlab", "facility", "Lazarus Complex"),
    (r"shuttlestation|stmgn_shuttle", "facility", "Transport Hub"),
    (r"datalab|mtdc_", "facility", "Data Center"),
    (r"_dc_", "facility", "Distribution Center"),
    (r"orbtl_\d+_saf|orbtl_\d+_plat|util_a_orbital", "facility", "Orbital Laser Site"),
    (r"ugf_|oldsecdep|hdrso", "security", "Bunker"),
    (r"jumptown", "outlaw", "Drug Lab"),
    (r"stash_", "outlaw", "Stash"),
    (r"depot_otlw|outlaw", "outlaw", "Outlaw Depot"),
    (r"em_shelter", "outpost", "Emergency Shelter"),
    (r"rayari_cluster", "outpost", "Research Outpost"),
    (r"(hurdyn|arccorp|shubin)_cluster|_mng_|indy_miner|mng_twr", "outpost", "Mining Outpost"),
    (r"_frm_|indy_farmer|t_mills", "outpost", "Farming Outpost"),
    (r"_trdps?t?_", "outpost", "Trading Post"),
    (r"_scrp_", "outpost", "Scrapyard"),
    (r"_hmstd_", "outpost", "Homestead"),
    (r"xs_otpst", "outpost", "Small Outpost"),
    (r"racing_|rctrk|scramblerace|timetrial", "other", "Race Track"),
    (r"vlk_|sandvalakkar", "other", "Valakkar Site"),
    (r"iasiplatform", "other", "Event Platform"),
    (r"prison|borehole", "city", "Prison"),
    (r"lorville_city|area\d+_city|newbabbage|orison_loc|levski", "city", "Landing Zone"),
    (r"orison_cluster", "city", "Orison Platform"),
    (r"downtown|_city", "city", "City District"),
    (r"jumppoint_", "space", "Jump Point"),
    (r"(stanton|pyro|nyx)\d_l\d", "space", "Lagrange Point"),
    (r"commarray|comm_array|ca_", "space", "Comm Array"),
    (r"transitpoint", "space", "Transit Point"),
    (r"rckcrk|rockcrack", "city", "Breaker Station"),
    (r"ab_|asteroidbase|asteroid_base", "space", "Asteroid Base"),
    (r"grimhex|rs_|rr_|reststop|leo|station|covalex|kareah", "city", "Station"),
)]
#: Nyx I spells the kind in the code: location_ht_a_<kind>
NYX = {"science": ("facility", "Research Site"), "securitypost": ("security", "Security Post"), "compound": ("security", "Stronghold"),
       "outlaw": ("outlaw", "Supply Cache"), "construction": ("outpost", "Construction Site"), "surveyance": ("outpost", "Survey Site"),
       "habitation": ("outpost", "Settlement"), "logistics": ("facility", "Logistics Center"), "agriculture": ("outpost", "Farming Outpost"),
       "moisture": ("outpost", "Moisture Farm"), "extraction": ("outpost", "Mining Outpost"), "cave": ("cave", "Cave"),
       "campsite": ("outpost", "Campsite"), "communications": ("outpost", "Survey Site")}
#: regions of space, what is in them are places of their own
OPEN = {"Lagrange Point", "Jump Point"}
NAMED = re.compile(r"^(.+?) \((.+)\)(-\d+)?$")
GENERIC = {"Campsite", "Cave", "Survey Site", "Derelict Outpost", "Asteroid Cluster", "Asteroid Mining Base", "Keeger Belt Cluster"}


def read(path, name=None):
    """a pack's own xml. Its member headers may spell the path with backslashes"""
    z, want = zipfile.ZipFile(path), (name or os.path.splitext(os.path.basename(path))[0] + ".xml").lower()
    for i in z.infolist():
        if i.filename.replace("\\", "/").lower().split("/")[-1] != want or i.filename.count("/") > 1:
            continue
        for spell in (i.filename, i.filename.replace("/", "\\")):
            i.orig_filename = spell
            try:
                return z.open(i).read()
            except zipfile.BadZipFile:
                pass
    return None


def nums(s, d):
    return [float(x) for x in (s or d).split(",")]


def rule(text, named=False):
    """(group, type), (None, None) for what is no place, ("?", "?") when no rule knows it. A named one is always a place"""
    return next(((g, t) for p, g, t in RULES if (g or not named) and p.search(text)), ("?", "?"))


class Names:
    """starmap records by id: name, whether the starmap shows it, how close quantum travel gets"""

    def __init__(self, dcb, loc):
        self.loc = {}
        with open(loc, encoding="utf-8-sig", errors="replace") as fh:
            for line in fh:
                if "=" in line:
                    k, v = line.split("=", 1)
                    self.loc[k.split(",")[0].strip().lower()] = v.strip()
        self.rec = {}
        for f in glob.glob(os.path.join(dcb, "libs/foundry/records/starmap/**/*.xml"), recursive=True):
            with open(f, encoding="utf-8", errors="replace") as fh:
                t = fh.read()
            m = re.search(r"<StarMapObject\.\S+ ([^>]*)>", t)
            if m:
                a = dict(re.findall(r'(\w+)="([^"]*)"', m.group(1)))
                r = re.search(r'arrivalRadius="([\d.]+)"', t)
                self.rec[a["__ref"]] = {"name": self.text(a.get("name")), "parent": a.get("parent"),
                                        "qt": a.get("hideInStarmap") == "0" and a.get("blockTravel") == "0",
                                        "arrive": float(r.group(1)) if r else 0}

    def text(self, key):
        """the name the game shows, '' when the key has none"""
        v = self.loc.get((key or "").lstrip("@").lower(), "")
        return "" if "UNINITIALIZED" in v or v.startswith("@") else v.strip().strip('"').strip()


class Catalog:
    def __init__(self, oc, names):
        self.root = os.path.join(oc, "Data/ObjectContainers/PU/system")
        self.names, self.bodies, self.rows, self.space = names, {}, {}, {}
        self.left, self.unknown, self.missing = collections.Counter(), collections.Counter(), collections.Counter()

    def path(self, name):
        m = re.search(r"/pu/system/(.+)$", name.replace("\\", "/"), re.I)
        p = m and os.path.join(self.root, m.group(1))
        return p if p and os.path.exists(p) else None

    def row(self, k, at, area="", region=""):
        """[name, group, type, x, y, z, area, region, named, qt, arrival km] or None when it is not a place"""
        rec = self.names.rec.get(k.get("starMapRecord"))
        code = "%s %s" % (k.get("entityName") or "", (k.get("name") or "").replace("\\", "/").split("/")[-1])
        name = rec["name"] if rec else ""
        g, t = rule(code, bool(name))
        if g == "?":        # no telling code: the name or the pieces it is built from say what it is
            built = " ".join((c.get("name") or "") for c in k.findall("./ChildObjectContainers/Child"))
            g, t = (("outpost", "Scrapyard") if re.search(r"Salvage|Breaker Yard|Reclamation", name) else ("city", "Station") if re.search(r"Station\b", name)
                    else ("other", "Landmark") if name
                    else ("derelict", "Derelict Outpost") if "/ruins/" in built else ("derelict", "Derelict Settlement") if "derelict_settlements" in built
                    else (g, t))
        if g in (None, "?"):
            (self.left if g is None else self.unknown)[re.sub(r"\d+", "#", re.sub(r"\{.*?\}", "", code))[:60]] += 1
            return None
        return [name or t, g, t] + [int(round(v)) for v in at] + [area, region, 1 if name and name not in GENERIC else 0,
                (0 if not rec or not rec["qt"] else 1 if rec["arrive"] else -1), round(rec["arrive"] / 1000, 1) if rec and rec["qt"] else 0]

    # ---- bodies ----
    def body(self, code, path, sysn, at, parent):
        data = read(path)
        root = ET.fromstring(data)
        num = lambda k: float(re.search(rb'%s="([-\d.]+)"' % k.encode(), data).group(1))
        name = self.body_name(code)
        self.bodies[name] = {"code": code, "sys": sysn, "parent": parent, "r": num("planetRadius") / 1000,
                             "h": round(num("planetRotationSpeed"), 4), "c": [round(v / 1e9, 9) for v in at]}
        self.rows[name] = rows = []
        for k in root.findall("./ChildObjectContainers/Child"):
            if code == "nyx1" and "sector_" in (k.get("entityName") or ""):
                self.sector(k, rows)
                continue
            r = self.row(k, nums(k.get("pos"), "0,0,0"))
            if r:
                rows.append(r)
        return name

    def body_name(self, code):
        """the name of the body's own starmap record"""
        moon = next((k for k in self.names.loc if re.fullmatch(code + r"_[a-z]+", k) and len(code) == 6), "")
        name = self.names.text(code) or self.names.text(moon)
        if not name:
            raise SystemExit("no name for " + code)
        return name

    def sector(self, k, rows):
        m = NAMED.match(k.get("entityName"))
        region = m.group(2) if m else ""

        def walk(e, p, q, area):
            for c in e.findall("./ChildObjectContainers/Child"):
                code = c.get("entityName") or ""
                v = turn(q, nums(c.get("pos"), "0,0,0"))
                at = [p[i] + v[i] for i in range(3)]
                n = NAMED.match(code)
                if code.startswith("location_"):
                    self.nyx(code, n, at, area, region, rows)
                walk(c, at, times(q, nums(c.get("rot"), "1,0,0,0")), n.group(2) if n and code.startswith("cluster_") else area)
        walk(k, nums(k.get("pos"), "0,0,0"), nums(k.get("rot"), "1,0,0,0"), "")

    def nyx(self, code, n, at, area, region, rows):
        """640 names end the code. Campsites, caves and survey sites share one name and end in a number"""
        kind = re.sub(r"^location_(ht|org)_a_", "", code).split("_")[0]
        own = n and not n.group(3) and n.group(2) not in GENERIC
        if kind == "probe" or kind == "game":
            self.left[re.sub(r"\d+", "#", code)[:40]] += 1
            return
        g, t = NYX.get(kind) or rule(code)
        if g in ("?", None):
            self.unknown[re.sub(r"\d+", "#", code)] += 1
            return
        # whether a marker can be picked for quantum travel is not in the files: -1
        rows.append([n.group(2) if n else t, g, t] + [int(round(v)) for v in at] + [area, region, 1 if own else 0, -1 if own else 0, 0])

    # ---- space ----
    def system(self, sysn):
        rows, bodies = [], []

        def walk(e, p, q, host, depth, inside=False):
            for k in e.findall("./ChildObjectContainers/Child"):
                name = (k.get("name") or "").replace("\\", "/")
                v = turn(q, nums(k.get("pos"), "0,0,0"))
                at = [p[i] + v[i] for i in range(3)]
                spin = SPIN.search(name.lower())
                rot = q if spin else times(q, nums(k.get("rot"), "1,0,0,0"))
                b, sub, near, own = BODY.search(name.lower()), self.path(name), host, inside
                if b:
                    near = self.body(b.group(1), sub, sysn, at, host) if sub else host
                    bodies.append(near)
                elif not spin and "skybox" not in name.lower():
                    r = self.row(k, at)
                    # what stands inside a place and has no name of its own is part of it
                    if r and (r[8] or not inside):
                        r[6] = host
                        rows.append(r)
                        own = r[2] not in OPEN
                walk(k, at, rot, near, depth + 1, own)
                if sub and not b and not spin and depth < 6:
                    data = read(sub)
                    if data:
                        walk(ET.fromstring(data), at, rot, near, depth + 1, own)
                elif name and not sub and "/pu/system/" in name.lower():
                    self.missing[name] += 1
        walk(ET.fromstring(read(os.path.join(self.root, sysn, sysn + "system.socpak"))), [0, 0, 0], [1, 0, 0, 0], "", 0)
        self.space[sysn] = self.once(rows)

    @staticmethod
    def once(rows):
        """a container and the station in it can share a name: one of them. The one quantum travel goes to stays"""
        out = []
        for r in sorted(rows, key=lambda r: -r[9]):
            if not any(o[0] == r[0] and math.dist(o[3:6], r[3:6]) < 2e6 for o in out):
                out.append(r)
        return sorted(out, key=lambda r: (r[1], r[0], r[3]))


def main():
    ap = argparse.ArgumentParser()
    for a in ("--oc", "--dcb", "--loc"):
        ap.add_argument(a, required=True)
    ap.add_argument("--report")
    a = ap.parse_args()
    c = Catalog(a.oc, Names(a.dcb, a.loc))
    for s in SYSTEMS:
        c.system(s)
    for v in c.rows.values():
        v.sort(key=lambda r: (-r[8], r[1], r[0], r[3]))
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write('"""Every place in Stanton, Pyro and Nyx, made by tools/build_pois.py from the game\'s files.\n\n'
                "BODIES: {name: code, sys, parent, r km, h hours per turn, c centre in Gm from the star}.\n"
                "PLACES: {body: rows}, metres from its centre in its own turning frame. SPACE: {system: rows}, metres from the star.\n"
                "Row: name, group, type, x, y, z, area (in space the body it belongs to), region, named, quantum travel (1 yes, 0 no,\n"
                '-1 not in the files), arrival distance in km."""\n')
        line = lambda r: json.dumps(r, ensure_ascii=False, separators=(",", ":"))
        f.write("BODIES = {\n" + "".join("    %s: %s,\n" % (line(k), line(v)) for k, v in c.bodies.items()) + "}\n")
        for n, d in (("PLACES", c.rows), ("SPACE", c.space)):
            f.write(n + " = {\n" + "".join("    %s: [\n%s    ],\n" % (line(k), "".join("        %s,\n" % line(r) for r in v)) for k, v in d.items()) + "}\n")
    rep = []
    for title, d in (("BODIES", c.rows), ("SPACE", c.space)):
        rep.append(title)
        for k, v in d.items():
            rep.append("%-14s %4d places  %4d named  %4d unnamed  %4d quantum  %s" % (k, len(v), sum(r[8] for r in v), sum(not r[8] for r in v),
                       sum(r[9] == 1 for r in v), dict(collections.Counter(r[1] for r in v))))
    for title, d in (("LEFT OUT", c.left), ("NOT RECOGNISED", c.unknown), ("FILE NOT UNPACKED", c.missing)):
        rep.append("%s %d" % (title, sum(d.values())))
        rep += ["  %4d %s" % (n, k) for k, n in d.most_common()]
    print("\n".join(rep))
    if a.report:
        with open(a.report, "w", encoding="utf-8") as f:
            f.write("\n".join(rep) + "\n")


if __name__ == "__main__":
    main()
