"""Extra rows for the Kestrel slate's ship data: hover bikes, ground vehicles and ships the main tables miss.

  python tools/build_slate_extra.py [--records D:/SC-Extract/dcb] [--vdefs D:/SC-Extract/vxml-conv]
         [--vxml D:/SC-Extract/vxml-all/Data] [--loc .../english/global.ini] [--shapes FILE] [--cache DIR]

Writes tools/slate_ships_extra.json: {class: row}. tools/build_slate_ships.py merges it into sc_slate_ships.py.
Rows have the same fields as the main tables plus "kind" (space, gravlev, ground) and "topSpeed" (m/s, ground
vehicles only).

Inputs:
  scunpacked-data   per-ship JSON from github.com/StarCitizenWiki/scunpacked-data (ships/<class>.json), fetched
                    into --cache (default .superpowers/ship-data/scunpacked) on first use. Used where it has the
                    class, with the same rules as the main tables (seats, turrets, guns, components, speeds).
  --records         unforge of the game's Game2.dcb. The classes scunpacked lacks (M60, Raptor, Pelican, Auxilia,
                    MFC, Ursa variants) are read from the entity record and its default loadout. Every class also
                    gets its kind, its ejecting seats (SCItemSeatEjectParams) and its seat types from here.
  --vdefs/--vxml    the game's vehicle definitions (Scripts/Entities/Vehicles/Implementations/Xml). --vdefs holds
                    them converted to text XML; a missing one is converted from --vxml with --unforge. Used for
                    who fires each turret (as .superpowers/ship-data/shipctl.py) and a ground vehicle's top speed.
  --loc             english global.ini from Data.p4k (unp4k), for names, careers and roles.
  --shapes          top-down outlines {class: [length, width, outline, hardpoints]}, made from the game models by
                    .superpowers/ship-data/extra_shapes.py (cgf-converter + shipshape.py). Optional: a class
                    without one gets shape null and Kestrel draws it from its size.
Names of guns and components come from sc_item_names.json.

The Caterpillar's cockpit is the Drake Command Module, a vehicle of its own. scunpacked lists no pilot seat for
the Caterpillar, so its row takes the module's pilot, co-pilot and tractor seats and the module's guns.
"""
import argparse
import collections
import glob
import json
import os
import re
import subprocess
import sys
import urllib.request
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(HERE, "tools", "slate_ships_extra.json")
BASE = "https://raw.githubusercontent.com/StarCitizenWiki/scunpacked-data/master/ships/"

# LIVE 5.0.205 classes a player can own and sit in. Paints for events, AI, templates and test entities are left out.
CLASSES = [
    # spaceships
    "DRAK_Caterpillar", "DRAK_Caterpillar_Pirate", "ORIG_m60",
    # hover bikes
    "MRAI_Pulse", "MRAI_Pulse_LX", "ORIG_X1", "ORIG_X1_Force", "ORIG_X1_Velocity", "XIAN_Nox", "XIAN_Nox_Kue",
    "XIAN_Nox_Collector_Mod", "DRAK_Dragonfly", "DRAK_Dragonfly_Pink", "DRAK_Dragonfly_Yellow", "CNOU_HoverQuad",
    # ground vehicles
    "RSI_Ursa_Rover", "RSI_Ursa_Rover_Emerald", "RSI_Ursa_Rover_Prison", "RSI_Ursa_Rover_Survey",
    "RSI_Ursa_Medivac", "RSI_Ursa_Medivac_Stealth", "RSI_Lynx",
    "TMBL_Cyclone", "TMBL_Cyclone_AA", "TMBL_Cyclone_MT", "TMBL_Cyclone_RC", "TMBL_Cyclone_RN", "TMBL_Cyclone_TR",
    "TMBL_Nova", "TMBL_Storm", "TMBL_Storm_AA",
    "ANVL_Spartan", "ANVL_Ballista", "ANVL_Centurion", "ANVL_Auxilia", "DRAK_Mule",
    "GRIN_ROC", "GRIN_ROC_DS", "GRIN_PTV", "GRIN_STV", "GRIN_UTV", "GRIN_MDC", "GRIN_MTC", "GRIN_MFC",
    "MISC_Raptor", "MISC_Raptor_Cargo", "ARGO_CSV_Cargo",
]
# the Caterpillar's cockpit
COCKPIT = {"DRAK_Caterpillar": "DRAK_Command_Module", "DRAK_Caterpillar_Pirate": "DRAK_Command_Module"}
MAKERS = ['Consolidated Outland', 'Crusader Industries', 'Roberts Space Industries', 'Aegis', 'Anvil', 'Aopoa', 'Argo',
          'ARGO', 'Banu', 'C.O.', 'Crusader', 'Drake', 'Esperia', 'Gatac', 'Greycat', 'Kruger', 'MISC', 'Mirai', 'Origin',
          'RSI', 'Tumbril', 'Vanduul', 'CNOU', "Grey's", 'Musashi', "Xi'an"]
MISSILE_RE = re.compile(r'(MRCK|MSD|GMRCK|.*Missile)', re.I)
REF_RE = re.compile(r'__ref="([0-9a-f-]{36})"')
HEAD_RE = re.compile(r'<EntityClassDefinition\.([^\s>]+)')
ATTACH_RE = re.compile(r'<AttachDef Type="([^"]*)" SubType="([^"]*)" Size="([^"]*)"')


# ---------------------------------------------------------------- scunpacked rules (shipcaps*.py, turretfix.py)

def fetch(cls, cache):
    p = os.path.join(cache, cls.lower() + ".json")
    if not os.path.exists(p):
        try:
            with urllib.request.urlopen(BASE + cls.lower() + ".json", timeout=60) as r:
                raw = r.read()
        except Exception:
            return None
        with open(p, "wb") as fh:
            fh.write(raw)
    with open(p, encoding="utf-8") as fh:
        return json.load(fh)


def walk_names(o, out):
    if isinstance(o, dict):
        n = o.get('Name')
        if isinstance(n, str):
            out.append(n)
        for v in o.values():
            walk_names(v, out)
    elif isinstance(o, list):
        for v in o:
            walk_names(v, out)


def loadout_ports(o, out):
    if isinstance(o, dict):
        hp = o.get('HardpointName') or o.get('PartName')
        if hp:
            out.append((hp, o.get('ClassName') or '', o.get('Type') or o.get('Types') or ''))
        for v in o.values():
            loadout_ports(v, out)
    elif isinstance(o, list):
        for v in o:
            loadout_ports(v, out)


def items(o, path, out):
    """(type, class, [hardpoint path]) for every fitted item."""
    if isinstance(o, dict):
        hp = o.get('HardpointName')
        p2 = path + ([hp] if hp else [])
        t, c = str(o.get('Type') or ''), o.get('ClassName')
        if c:
            out.append((t, c, p2))
        for v in o.values():
            if isinstance(v, (dict, list)):
                items(v, p2, out)
    elif isinstance(o, list):
        for v in o:
            items(v, path, out)


def turret_rows(d):
    rows = []
    for kind, key in (('m', 'MannedTurrets'), ('r', 'RemoteTurrets'), ('p', 'PdcTurrets')):
        for t in d.get(key) or []:
            mounts = t.get('Mounts') or []
            n = len(mounts) or len(t.get('WeaponSizes') or []) or 1
            gun = ''
            for m in mounts:
                pc = m.get('PayloadClassNames') or []
                if pc:
                    gun = pc[0]
                    break
            if not gun:
                w = t.get('Weapons') or []
                if w and isinstance(w, list) and isinstance(w[0], dict):
                    gun = w[0].get('ClassName') or ''
            k = 'x' if 'Missile' in (t.get('TurretType') or '') else kind
            size = (t.get('WeaponSizes') or [None])[0]
            rows.append([t.get('HardpointName'), k, n, gun, size, bool(t.get('IsPilotSlaveable'))])
    return rows


def short(n):
    for m in sorted(MAKERS, key=len, reverse=True):
        if n.startswith(m + ' ') and len(n) > len(m) + 1:
            return n[len(m) + 1:]
    return n


def gsize(k):
    m = re.search(r'_S(\d+)', k or '')
    return int(m.group(1)) if m else None


class Rules:
    """The main tables' rules, applied to one scunpacked-shaped ship dict."""

    def __init__(self, names, ctl):
        self.names = names
        self.ctl = ctl  # {class: {hardpoint: pilot|gunner|both}} from the vehicle definitions

    def gname(self, c):
        return self.names.get((c or '').lower()) or c or 'unknown gun'

    def nm(self, c):
        n = self.names.get(c.lower())
        if n:
            return n
        m = re.match(r'[A-Z]{4}_[A-Z]{3,4}_S\d+_(.+?)(_SCItem)?$', c)
        return m.group(1).replace('_', ' ') if m else c

    def group(self, lst):
        cnt = collections.Counter(lst)
        return [[self.nm(c), (lambda m: int(m.group(1)) if m else None)(re.search(r'_S(\d+)_', c + '_')), n]
                for c, n in cnt.most_common()]

    def row(self, d):
        cls = d['ClassName']
        names = []
        walk_names(d.get('Parts') or [], names)
        ports = []
        loadout_ports(d.get('Loadout') or [], ports)
        blob = ' '.join(f'{a} {b}' for a, b, _ in ports).lower()
        seat = d.get('Seating') or {}
        seats = [[s.get('HardpointName'), s.get('Role'), s.get('SeatType'), bool(s.get('HasEjection'))]
                 for s in seat.get('Seats') or []]
        thrust = ((d.get('Propulsion') or {}).get('ThrustCapacity') or {})
        vtol = (thrust.get('Vtol') or 0) > 0 or 'thruster_vtol' in blob
        wing_parts = [n for n in names if re.search(
            r'(?i)wing.*(mechanism|retract|rotat|fold|actuat|hinge|deploy)|(fold|deploy).*wing', n)]
        w = d.get('Weaponry') or {}
        c = {'name': d.get('Name'), 'class': cls, 'career': d.get('Career'), 'role': d.get('Role'), 'seats': seats,
             'vtol': bool(vtol), 'wings': bool(wing_parts), 'missiles': ((w.get('Missiles') or {}).get('Count') or 0),
             'turrets': turret_rows(d)}
        # shipcaps2
        its = []
        items(d.get('Loadout'), [], its)
        types = ' '.join(t for t, _, _ in its)
        clss = ' '.join(k for _, k, _ in its)
        c['mining'] = 'WeaponMining' in types
        c['salvage'] = 'SalvageHead' in types
        c['tractor'] = bool(re.search(r'TractorBeam', types + ' ' + clss))
        turret_hp = {r[0] for r in c['turrets']}
        pg = [(k, p) for t, k, p in its if t.startswith('WeaponGun') and not (p and p[0] in turret_hp)
              and not any('turret' in (h or '').lower() for h in p[:1])]
        c['pilotGunList'] = [[self.gname(k), str(gsize(k) or '')] for k, _ in pg]
        for r in c['turrets']:
            r[3] = self.gname(r[3]) if r[3] else 'empty mount'
        c['short'] = short(c['name'] or cls)
        has_turret_seat = any(re.search(r'turret|gunner', s[1] or '', re.I) for s in seats)
        c['slaved'] = []
        if not has_turret_seat:
            for r in [r for r in c['turrets'] if r[1] in 'mr']:
                c['pilotGunList'] += [[r[3], str(r[4] or '')]] * int(r[2])
            c['turrets'] = [r for r in c['turrets'] if r[1] not in 'mr']
        else:
            c['slaved'] = [[r[0], r[2], r[3], r[4]] for r in c['turrets'] if r[1] == 'r' and r[5]]
        c['pilotTurrets'] = None
        self.sys(c, d, its)
        self.turretfix(c, d, its)
        return c

    def sys(self, c, d, its):
        by = collections.defaultdict(list)
        for t, k, _ in its:
            by[t.split('.')[0]].append(k)
        cms = [k for t, k, _ in its if t == 'WeaponDefensive.CountermeasureLauncher']
        sd = [k for t, k, _ in its if t.startswith('SelfDestruct')]
        sdsec = 0
        if sd:
            m = re.search(r'(\d+)s', sd[0])
            sdsec = int(m.group(1)) if m else 1
        face = ((d.get('ShieldController') or {}).get('FaceType')) or \
            (((d.get('Systems') or {}).get('ShieldController') or {}).get('FaceType'))
        g = self.group
        c['sys'] = {
            'power': g(by['PowerPlant']), 'cool': g(by['Cooler']), 'shield': g(by['Shield']),
            'qd': g(by['QuantumDrive']), 'jump': g(by['JumpDrive']), 'radar': g(by['Radar']),
            'life': g(by['LifeSupportGenerator']), 'fuel': len(by['FuelTank']), 'qfuel': len(by['QuantumFuelTank']),
            'main': len(by['MainThruster']), 'mav': len(by['ManneuverThruster']),
            'decoy': sum(1 for k in cms if re.search(r'flare|decoy', k, re.I)),
            'noise': sum(1 for k in cms if re.search(r'chaff|noise', k, re.I)),
            'mineLaser': g(by['WeaponMining']), 'salvHead': g(by['SalvageHead']), 'tractorBeam': g(by['TractorBeam']),
            'selfDestruct': sdsec, 'faces': face or ('None' if not by['Shield'] else 'Unknown'),
            'docking': bool(by['DockingCollar']),
        }

    def turretfix(self, c, d, its):
        T = {}
        for key in ('MannedTurrets', 'RemoteTurrets', 'PdcTurrets'):
            for t in d.get(key) or []:
                T[t.get('HardpointName')] = t
        for r in c['turrets']:
            t = T.get(r[0])
            if not t:
                continue
            ms, racks = [], []
            for m in t.get('Mounts') or []:
                pc = m.get('PayloadClassNames') or []
                if any('Missile' in str(x) for x in (m.get('PayloadTypes') or [])) or (pc and MISSILE_RE.match(pc[0])):
                    racks.append(pc[0] if pc else '')
                    continue
                ms.append((pc[0] if pc else '', m.get('Size') or (m.get('WeaponSizes') or [None])[0]))
            if not ms and not racks:
                ms = [('', sz) for sz in t.get('WeaponSizes') or []]
            guns = [[self.gname(k) if k else 'empty mount', s] for k, s in ms]
            while len(r) < 7:
                r.append(None)
            if not ms and racks:
                nm = self.gname(racks[0])
                m_ = re.search(r'_S0?(\d+)', racks[0] or '')
                if nm == racks[0]:
                    nm = f'S{m_.group(1)} missile rack' if m_ else 'missile rack'
                r[1] = 'x'
                r[3] = nm
                r[6] = []
                continue
            if ms:
                big = max(range(len(ms)), key=lambda i: (ms[i][1] or 0))
                r[2] = len(ms)
                r[3] = guns[big][0]
                r[4] = ms[big][1]
            r[6] = guns
        guns_all = [(k, p) for ty, k, p in its if ty.startswith('WeaponGun') and p and not MISSILE_RE.match(k)]
        oldsz = {g[0]: g[1] for g in c['pilotGunList'] if g[1]}
        idx_tur = [t.get('HardpointName') for key in ('MannedTurrets', 'RemoteTurrets') for t in (d.get(key) or [])]
        has_seat = any(re.search(r'turret|gunner', s_[1] or '', re.I) for s_ in c['seats'])
        rows_hp = {r[0] for r in c['turrets']}
        if has_seat:
            extra = collections.OrderedDict()
            for k, p in guns_all:
                if p[0] not in rows_hp and 'turret' in p[0].lower():
                    extra.setdefault(p[0], []).append([self.gname(k), gsize(k)])
            for hp, g in extra.items():
                big = max(g, key=lambda q: q[1] or 0)
                c['turrets'].append([hp, 'u', len(g), big[0], big[1], False, g])
        else:
            sz = lambda k: str(gsize(k) or oldsz.get(self.gname(k), ''))
            pg = [[self.gname(k), sz(k)] for k, p in guns_all if p[0] not in idx_tur and p[0] not in rows_hp]
            conv = [[self.gname(k), sz(k)] for hp in idx_tur for k, p in guns_all if p[0] == hp]
            new = pg + conv
            c['pilotTurrets'] = [[hp, n] for hp in idx_tur for n in [sum(1 for k, p in guns_all if p[0] == hp)] if n]
            if collections.Counter(map(tuple, new)) != collections.Counter(map(tuple, c['pilotGunList'])):
                c['pilotGunList'] = new
        other_seat = any(re.search(r'turret|gunner|copilot|cohelm', (s_[0] or '') + ' ' + (s_[1] or ''), re.I)
                         and not re.search(r'seat_pilot$', s_[0] or '') for s_ in c['seats'])
        for r in c['turrets']:
            while len(r) < 8:
                r.append(None)
            if r[1] in 'mu':
                r[7] = 'gunner'
            elif r[1] == 'r':
                r[7] = ('both' if other_seat else 'pilot') if r[5] else 'gunner'
            if r[1] in 'rmu':
                r[7] = self.ctl.get(c['class'], {}).get(r[0], r[7])
        c['slaved'] = [[r[0], r[2], r[3], r[4], r[6]] for r in c['turrets'] if r[1] == 'r' and r[5]]


# ---------------------------------------------------------------- game records

class Records:
    def __init__(self, dcb, cache):
        self.root = os.path.join(dcb, "libs", "foundry", "records")
        self.cache = cache
        self._idx = None
        self._loadouts = {}

    def entity_path(self, cls):
        for kind in ("spaceships", "groundvehicles"):
            p = os.path.join(self.root, "entities", kind, cls.lower() + ".xml")
            if os.path.exists(p):
                return p
        return None

    def index(self):
        """{guid or class lower: [class, type, subtype, size, path]} for ship and vehicle items. Cached."""
        if self._idx is not None:
            return self._idx
        cp = os.path.join(self.cache, "records_index.json")
        if os.path.exists(cp):
            with open(cp, encoding="utf-8") as fh:
                self._idx = json.load(fh)
            return self._idx
        idx = {}
        for sub in ("ships", "vehicles", "weapons", "weaponmounts"):
            for f in glob.glob(os.path.join(self.root, "entities", "scitem", sub, "**", "*.xml"), recursive=True):
                with open(f, encoding="utf-8", errors="replace") as fh:
                    t = fh.read()
                h, r, a = HEAD_RE.search(t), REF_RE.search(t), ATTACH_RE.search(t)
                if not h or not r:
                    continue
                v = [h.group(1), a.group(1) if a else "", a.group(2) if a else "", a.group(3) if a else "",
                     os.path.relpath(f, self.root).replace("\\", "/")]
                idx[r.group(1)] = v
                idx[h.group(1).lower()] = v
        os.makedirs(self.cache, exist_ok=True)
        with open(cp, "w", encoding="utf-8") as fh:
            json.dump(idx, fh, separators=(",", ":"))
        self._idx = idx
        return idx

    def item(self, ref=None, name=None):
        idx = self.index()
        return idx.get(ref) if ref else idx.get((name or "").lower())

    def read(self, rel):
        with open(os.path.join(self.root, rel), encoding="utf-8", errors="replace") as fh:
            return fh.read()

    @staticmethod
    def _entries(el):
        """The loadout entries directly under an element's <loadout>."""
        lo = el.find("loadout")
        if lo is None:
            return []
        out = []
        for man in lo:
            ents = man.find("entries")
            if ents is not None:
                out += [e for e in ents if e.tag == "SItemPortLoadoutEntryParams"]
        return out

    def item_loadout(self, rel):
        """An item's own default loadout entries (turrets and racks carry their guns and missiles there)."""
        if rel not in self._loadouts:
            root = ET.fromstring(self.read(rel))
            dl = root.find("Components/SEntityComponentDefaultLoadoutParams")
            self._loadouts[rel] = self._entries(dl) if dl is not None else []
        return self._loadouts[rel]

    def tree(self, entries, depth=0):
        """scunpacked-shaped Loadout: [{HardpointName, ClassName, Type, Loadout:[...]}]."""
        out = []
        for e in entries:
            port = e.get("itemPortName")
            it = self.item(ref=e.get("entityClassReference")) if e.get("entityClassReference") else \
                self.item(name=e.get("entityClassName")) if e.get("entityClassName") else None
            node = {"HardpointName": port}
            if it:
                node.update(ClassName=it[0], Type=f"{it[1]}.{it[2]}" if it[2] else it[1], Size=int(it[3] or 0),
                            _path=it[4])
                kids = self._entries(e)
                if not kids and depth < 4:
                    kids = self.item_loadout(it[4])
                node["Loadout"] = self.tree(kids, depth + 1) if kids else []
            out.append(node)
        return out

    def entity(self, cls):
        p = self.entity_path(cls)
        if not p:
            return None
        with open(p, encoding="utf-8", errors="replace") as fh:
            text = fh.read()
        root = ET.fromstring(text)
        vc = root.find("Components/VehicleComponentParams")
        dl = root.find("Components/SEntityComponentDefaultLoadoutParams")
        bb = vc.find("maxBoundingBoxSize") if vc is not None else None
        return {"class": HEAD_RE.search(text).group(1), "path": p, "text": text, "vc": vc.attrib if vc is not None else {},
                "bbox": [float(bb.get(k)) for k in ("x", "y", "z")] if bb is not None else None,
                "loadout": self.tree(self._entries(dl)) if dl is not None else [],
                "ground": os.sep + "groundvehicles" + os.sep in p}

    def seat_info(self, rel):
        """(seat type, ejects) from a seat or manned-turret record."""
        t = self.read(rel)
        m = re.search(r'<SCItemSeatParams [^>]*seatType="([^"]*)"', t)
        return (m.group(1) if m else ""), bool(re.search(r'<SCItemSeatEjectParams\b', t))

    def self_destruct(self, rel):
        m = re.search(r'<SSCItemSelfDestructComponentParams [^>]*\btime="([\d.]+)"', self.read(rel))
        return int(float(m.group(1))) if m else None

    def ifcs(self, loadout):
        for n in loadout:
            if n.get("Type", "").startswith("FlightController"):
                m = re.search(r'<IFCSParams [^>]*>', self.read(n["_path"]))
                if m:
                    a = dict(re.findall(r'(\w+)="([^"]*)"', m.group(0)))
                    return {"ScmSpeed": float(a.get("scmSpeed", 0)), "BoostSpeedForward": float(a.get("boostSpeedForward", 0)),
                            "MaxSpeed": float(a.get("maxSpeed", 0))}
        return None

    def shield_faces(self, loadout):
        for n in loadout:
            if n.get("Type", "").startswith("ShieldController"):
                m = re.search(r'\bfaceType="([^"]*)"', self.read(n["_path"]), re.I)
                if m:
                    return m.group(1)
        return None


def seat_role(port, typ):
    p = port.lower()
    if typ.startswith("TurretBase") or re.search(r'turret|gunner', p):
        return "Turret"
    if re.search(r'co_?-?pilot|co_?driver', p):
        return "CoHelmsman"
    if re.search(r'pilot|driver', p):
        return "Helmsman"
    if 'passenger' in p:
        return "Passenger"
    if re.search(r'engineer|tractor', p):
        return "Engineering"
    return "Unknown"


def from_records(rec, ent, loc, roles):
    """A scunpacked-shaped ship dict built from the entity record, for classes scunpacked doesn't have.
    roles: {seat class lower: role} from scunpacked ships fitted with the same seat (the Ursa's passenger works the
    turret). Seats nobody else fits get a role from their hardpoint name."""
    vc, lo = ent["vc"], ent["loadout"]
    seats = []
    for n in lo:
        t = n.get("Type", "")
        if t.startswith("Seat.") or t == "Seat" or t.startswith("TurretBase"):
            st, ej = rec.seat_info(n["_path"])
            seats.append({"HardpointName": n["HardpointName"], "ClassName": n["ClassName"],
                          "Role": roles.get(n["ClassName"].lower()) or seat_role(n["HardpointName"], t),
                          "SeatType": st, "HasEjection": ej})
    manned, remote = [], []
    for n in lo:
        t = n.get("Type", "")
        if not (t.startswith("TurretBase") or (t.startswith("Turret.") and t != "Turret.GunTurret")):
            continue
        mounts = []
        for m in n.get("Loadout") or []:
            leaf = m
            while leaf.get("Loadout") and not leaf.get("Type", "").startswith(("WeaponGun", "Missile")):
                leaf = leaf["Loadout"][0]
            if not m.get("ClassName"):
                continue
            mounts.append({"HardpointName": m["HardpointName"], "Size": leaf.get("Size") or m.get("Size"),
                           "PayloadClassNames": [leaf["ClassName"]] if leaf.get("ClassName") else [],
                           "PayloadTypes": [leaf.get("Type", "")]})
        tur = {"HardpointName": n["HardpointName"], "TurretType": t, "Mounts": mounts,
               "WeaponSizes": [m["Size"] for m in mounts], "IsPilotSlaveable": False}
        (manned if t.startswith("TurretBase") else remote).append(tur)
    missiles = 0

    def count_missiles(nodes):
        nonlocal missiles
        for x in nodes:
            if x.get("Type", "").startswith("Missile.") or x.get("Type") == "Missile":
                missiles += 1
            count_missiles(x.get("Loadout") or [])
    count_missiles(lo)

    def L(key):
        v = loc.get((key or "").lstrip("@").lower())
        return v if v and v != "<= PLACEHOLDER =>" else None
    name = L(vc.get("vehicleName")) or ent["class"].replace("_", " ")
    sd = [n for n in lo if n.get("Type", "").startswith("SelfDestruct")]
    sdsec = rec.self_destruct(sd[0]["_path"]) if sd else None
    lo2 = lo
    if sdsec:  # the rule reads seconds from the class name: give it the record's timer
        lo2 = [dict(n, ClassName=f"SelfDestruct_{sdsec}s") if n in sd else n for n in lo]
    bb = sorted(ent["bbox"] or [0, 0, 0], reverse=True)  # scunpacked's order: longest first
    return {"ClassName": ent["class"], "Name": name, "ShortName": L(vc.get("vehicleName", "") + "_short"),
            "Career": L(vc.get("vehicleCareer")), "Role": L(vc.get("vehicleRole")),
            "Length": bb[0], "Width": bb[1], "Height": bb[2],
            "Seating": {"Seats": seats}, "Loadout": lo2, "MannedTurrets": manned, "RemoteTurrets": remote,
            "Weaponry": {"Missiles": {"Count": missiles}} if missiles else {},
            "ShieldController": {"FaceType": rec.shield_faces(lo)},
            "FlightCharacteristics": {"IFCS": rec.ifcs(lo)} if not ent["ground"] else None,
            "Parts": []}


# ---------------------------------------------------------------- vehicle definitions

def vdef(rec_ent, vdefs, vxml, unforge):
    """Parsed vehicle definition of an entity, converting it from CryXmlB when needed."""
    m = re.search(r'vehicleDefinition="([^"]+)"', rec_ent["text"])
    if not m:
        return None
    base = os.path.basename(m.group(1)).lower()
    dst = os.path.join(vdefs, base)
    if not os.path.exists(dst):
        src = None
        d = os.path.join(vxml, "Scripts", "Entities", "Vehicles", "Implementations", "Xml")
        for f in os.listdir(d) if os.path.isdir(d) else []:
            if f.lower() == base:
                src = os.path.join(d, f)
        if not src or not unforge:
            return None
        tmp = dst + ".tmp.xml"
        with open(src, "rb") as a, open(tmp, "wb") as b:
            raw = a.read()
            b.write(raw)
        if raw.startswith(b"CryXmlB"):
            subprocess.run([unforge, tmp], capture_output=True)
        os.replace(tmp, dst)
    try:
        return ET.parse(dst).getroot()
    except ET.ParseError:
        return None


def turret_ctl(root, rows):
    """shipctl.py: who fires each turret, from the ControllerDef tags in the vehicle definition."""
    own, ctrls, seat_tags = {}, [], set()
    for p in root.iter('Part'):
        ip = p.find('ItemPort')
        if ip is None:
            continue
        n = p.get('name') or ''
        cd = ip.find('ControllerDef')
        if cd is None:
            own.setdefault(n, set())
            continue
        tags = set((cd.get('controllableTags') or '').split())
        own[n] = tags
        if re.search(r'seat_pilot$', n):
            seat_tags |= tags
        grants, default_ok = set(), False
        for pg in cd.iter('PriorityGroup'):
            if pg.get('itemType') not in ('Turret', 'WeaponGun'):
                continue
            if pg.get('defaultPriority') not in ('no_control',):
                default_ok = True
            for t in pg.findall('tags'):
                pr = t.find('Priority').get('value') if t.find('Priority') is not None else None
                if pr not in ('no_control', '', None):
                    grants.add(t.get('tag'))
        if re.search(r'controller_weapon', n):
            ctrls.append((n, tags, grants, default_ok))
    is_pilot = lambda n, t: bool(t & (seat_tags | {'pilotSeat', 'weapon_controller_pilot'})) or \
        re.search(r'controller_weapon_pilot$', n)
    pil = [c for c in ctrls if is_pilot(c[0], c[1])] or [c for c in ctrls if c[0] == 'hardpoint_controller_weapon']
    oth = [c for c in ctrls if c not in pil]
    pilot_tags = set().union(*[c[1] for c in pil]) if pil else set()
    can = lambda c, T: c[3] if not T else bool(T & (c[2] | c[1]))
    out = {}
    for hp in rows:
        T = own.get(hp)
        if T is None:
            continue
        pilot_can = any(can(c, T) for c in pil)
        other_can = any(can(c, T) for c in oth) or bool(T - pilot_tags - {'pilotSeat'})
        if pilot_can or other_can:
            out[hp] = 'both' if pilot_can and other_can else 'pilot' if pilot_can else 'gunner'
    return out


def top_speed(root):
    """A wheeled vehicle's top speed in m/s from its definition, or None."""
    if root is None:
        return None
    for p in root.iter('Power'):
        if p.get('topSpeed'):
            return float(p.get('topSpeed'))
    return None


# ---------------------------------------------------------------- build

def load_loc(path):
    out = {}
    if path and os.path.exists(path):
        with open(path, encoding="utf-8-sig", errors="replace") as fh:
            for line in fh:
                k, sep, v = line.rstrip("\n").partition("=")
                if sep:
                    out[k.strip().lower()] = v.strip()
    return out


def num(v):
    return int(v) if isinstance(v, (int, float)) and float(v).is_integer() else v


def build(a):
    with open(os.path.join(HERE, "sc_item_names.json"), encoding="utf-8") as fh:
        names = json.load(fh)["names"]
    loc = load_loc(a.loc)
    rec = Records(a.records, a.cache)
    shapes = {}
    if a.shapes and os.path.exists(a.shapes):
        with open(a.shapes, encoding="utf-8") as fh:
            shapes = json.load(fh)
    out, report = {}, []
    sp_top = {}  # vehicle definition -> scunpacked top speed, for variants scunpacked lacks
    todo = CLASSES + sorted(set(COCKPIT.values()))
    have = {cls: fetch(cls, a.cache) for cls in todo}
    roles = {}
    for d in have.values():
        for s in ((d or {}).get('Seating') or {}).get('Seats') or []:
            if s.get('ClassName') and s.get('Role'):
                roles.setdefault(s['ClassName'].lower(), s['Role'])
    # scunpacked classes first: their top speeds stand in for variants on the same vehicle definition
    for cls in sorted(todo, key=lambda k: not have[k]):
        ent = rec.entity(cls)
        if not ent:
            report.append(f"{cls}: no game record, skipped")
            continue
        d = have[cls]
        src = "scunpacked" if d else "game files"
        if not d:
            d = from_records(rec, ent, loc, roles)
        vd = vdef(ent, a.vdefs, a.vxml, a.unforge)
        ctl = {}
        if vd is not None:
            hps = [t.get('HardpointName') for k in ('MannedTurrets', 'RemoteTurrets') for t in d.get(k) or []]
            ctl = {d['ClassName']: turret_ctl(vd, hps)}
        c = Rules(names, ctl).row(d)
        # seats: the record's ejection block and seat type win, as in tools/build_slate_eject.py
        ports = {}
        for n in ent["loadout"]:
            t = n.get("Type", "")
            if n.get("_path") and (t.startswith("Seat") or t.startswith("TurretBase")):
                ports[n["HardpointName"]] = rec.seat_info(n["_path"])
        for s in c['seats']:
            if s[0] in ports:
                s[3] = s[3] or ports[s[0]][1]
                s[2] = s[2] or ports[s[0]][0]
        vc = ent["vc"]
        kind = "gravlev" if vc.get("isGravlevVehicle") == "1" else "ground" if ent["ground"] else "space"
        if d.get('ShortName'):
            c['short'] = d['ShortName']
        ifcs = (d.get('FlightCharacteristics') or {}).get('IFCS') or {}
        speeds = [num(ifcs.get(k)) for k in ('ScmSpeed', 'BoostSpeedForward', 'MaxSpeed')] if ifcs.get('ScmSpeed') else None
        top = None
        vkey = re.search(r'vehicleDefinition="([^"]+)"', ent["text"])
        vkey = os.path.basename(vkey.group(1)).lower() if vkey else None
        if kind == "ground":
            dc = ((d.get('DriveCharacteristics') or {}).get('Speed') or {})
            top = dc.get('WheelMaxSpeedMs')
            if top:
                sp_top.setdefault(vkey, top)
            else:
                top = sp_top.get(vkey) or top_speed(vd)
            top = round(top, 1) if top else None
        L, W, H = d.get('Length'), d.get('Width'), d.get('Height')
        size = d.get('Size') or (int(vd.get('size')) if vd is not None and (vd.get('size') or '').isdigit() else None)
        # gun ports the pilot sees, one per gun in loadout order: guns outside turrets
        its = []
        items(d.get('Loadout'), [], its)
        tur = {r[0] for r in c['turrets']}
        pp = [p[0] for t, k, p in its if t.startswith('WeaponGun') and p and 'turret' not in p[0].lower()
              and p[0] not in tur and not MISSILE_RE.match(k)]
        dims = [num(L), num(W), num(H), [p.lower().replace('hardpoint_', '') for p in pp], size] \
            if L is not None and W is not None else None
        row = {k: c[k] for k in ("name", "short", "career", "role", "seats", "vtol", "wings", "mining", "salvage",
                                 "tractor", "missiles", "turrets", "slaved", "pilotTurrets", "sys")}
        row["pilotGuns"] = c["pilotGunList"]
        row["shape"] = shapes.get(cls) or shapes.get(ent["class"])
        row["dims"] = dims
        row["speeds"] = speeds
        row["kind"] = kind
        if kind == "ground":
            row["topSpeed"] = top
        if not row["sys"]["selfDestruct"]:
            row["sys"]["selfDestruct"] = 0
        out[cls if d.get('ClassName', '').lower() == cls.lower() else ent["class"]] = row
        report.append(f"{cls}: {kind}, data from {src}, seats {[(s[0], s[1], s[3]) for s in row['seats']]}, "
                      f"shape {'yes' if row['shape'] else 'no'}, dims {dims[:3] if dims else None}, "
                      f"speeds {speeds}, top {top}, guns {len(row['pilotGuns'])}, turrets {len(row['turrets'])}")
    # the Caterpillar flies from its command module: take the module's seats and guns
    for cls, mod in COCKPIT.items():
        if cls in out and mod in out:
            m, c = out[mod], out[cls]
            helm = [s for s in m["seats"] if re.search(r'helm|engineer', s[1] or '', re.I)]
            c["seats"] = [s for s in c["seats"] if s[0] not in {h[0] for h in helm}] + [list(s) for s in helm]
            c["pilotGuns"] = list(m["pilotGuns"]) + list(c["pilotGuns"])
            c["pilotTurrets"] = list(m.get("pilotTurrets") or []) + list(c.get("pilotTurrets") or [])
            if c["dims"] and m["dims"]:
                c["dims"][3] = list(m["dims"][3]) + list(c["dims"][3])
            report.append(f"{cls}: seats and guns of {mod} added")
    for mod in set(COCKPIT.values()):
        if mod not in CLASSES:
            out.pop(mod, None)
    return out, report


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--records", default=r"D:\SC-Extract\dcb")
    ap.add_argument("--vdefs", default=r"D:\SC-Extract\vxml-conv")
    ap.add_argument("--vxml", default=r"D:\SC-Extract\vxml-all\Data")
    ap.add_argument("--unforge", default=r"C:\Users\antho\Tools\sc-models\unforge\unforge.cli.exe")
    ap.add_argument("--loc", default=r"D:\SC-Extract\loc\Data\Localization\english\global.ini")
    ap.add_argument("--shapes", default=os.path.join(HERE, ".superpowers", "ship-data", "extra_shapes.json"))
    ap.add_argument("--cache", default=os.path.join(HERE, ".superpowers", "ship-data", "scunpacked"))
    a = ap.parse_args()
    if not os.path.exists(a.unforge):
        a.unforge = None
    os.makedirs(a.cache, exist_ok=True)
    out, report = build(a)
    with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(out, fh, ensure_ascii=False, indent=0, sort_keys=True)
        fh.write("\n")
    print("\n".join(report))
    print(f"{len(out)} rows -> {OUT}")


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
