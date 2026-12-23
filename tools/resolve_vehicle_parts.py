"""Which models make up a vehicle, for tools/build_ship_meshes.py.

    py -3 tools/resolve_vehicle_parts.py CLASS [CLASS ...] [--dcb D:\\SC-Extract\\dcb] [--vxml D:\\SC-Extract\\vxml-conv] [--write]

Many vehicles are assembled from items: the MFC is the MXC cab plus its rear module, a Spartan is a cab plus a
body, rovers get their wheels from the vehicle definition. Reads the unforged game database (Game2.dcb records)
and the converted vehicle definitions:
  - main model: the vehicle record's geometry
  - parts: default-loadout items whose geometry is an exterior vehicle part, placed at the port's helper node,
    nested loadouts placed inside their parent item
  - wheels: vehicle-definition Parts with a SubPart model, placed at the node of the same name
Prints {"main": cga, "parts": [[parent, node, cga, piece], ...]} per class (parent -1 = the main model, else the
index of the part it sits in; piece = the one node of the model to use, for wheels, else null). --write merges them into tools/ship_models.json. Developer tool, not part of the app."""
import argparse
import json
import os
import re
import sys
import xml.etree.ElementTree as ET

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
# exterior parts that change the silhouette; interior fittings and small items stay out
KEEP = re.compile(r'rear|module|body|bed|roof|cargo|container|flatbed|canopy|windshield|turret|arm|wheel|tire|track|'
                  r'door|hatch|blastshield|missile|rack_s0|brush|ramp|mount', re.I)
DROP = re.compile(r'interior|/int/|_int_|screen|seat|storage|locker|weapon_?rack|weaponrack|personal|button|panel|'
                  r'fuelport|fuel_port|fabricator|light|decal|glass|mfd|cooler|powerplant|shield_gen|relay|fuse|'
                  r'medbay|bed_|suitlocker|cargoslot|_glows|controller', re.I)


WHEEL = re.compile(r'tire|tyre|wheel|rim|track|hub', re.I)


def norm(p):
    return p.replace('\\', '/')


def index_records(root):
    """GUID -> path and class name (lower) -> path, from the first bytes of every record"""
    by_ref, by_name = {}, {}
    ref_re = re.compile(r'__ref="([0-9a-f-]{36})"'); name_re = re.compile(r'^<\s*EntityClassDefinition\.([^\s>]+)')
    for d, _, files in os.walk(root):
        for f in files:
            if not f.endswith('.xml'):
                continue
            p = os.path.join(d, f)
            try:
                with open(p, encoding='utf-8', errors='replace') as fh:
                    head = fh.read(700)
            except OSError:
                continue
            m = ref_re.search(head)
            if m:
                by_ref[m.group(1)] = p
            n = name_re.search(head)
            if n:
                by_name[n.group(1).lower()] = p
    return by_ref, by_name


def geometry(path):
    """first .cga geometry path of a record"""
    try:
        s = open(path, encoding='utf-8', errors='replace').read()
    except OSError:
        return None
    m = re.search(r'path="([^"]+\.cga)"', s)
    return m.group(1) if m else None


def keep(cga):
    return bool(cga) and cga.lower().startswith(('objects/vehicles/', 'objects/spaceships/')) and \
        KEEP.search(os.path.basename(cga)) and not DROP.search(cga)


def resolve(cls, recroot, vxml, idx):
    by_ref, by_name = idx
    rec = by_name.get(cls.lower())
    if not rec:
        for sub in ('groundvehicles', 'spaceships'):
            p = os.path.join(recroot, sub, cls.lower() + '.xml')
            if os.path.exists(p):
                rec = p; break
    if not rec:
        return None, 'no record'
    main = geometry(rec)
    if not main:
        return None, 'no geometry'
    root = ET.parse(rec).getroot()
    parts = []

    def item_of(e):
        ref = e.get('entityClassReference'); nm = e.get('entityClassName')
        p = by_ref.get(ref) if ref else by_name.get(nm.lower()) if nm else None
        return p

    def walk(entries, parent):
        for e in entries:
            port = e.get('itemPortName'); p = item_of(e)
            cga = geometry(p) if p else None
            here = parent
            if port and keep(cga):
                parts.append([parent, port, norm(cga), None]); here = len(parts) - 1
            kids = e.findall('./loadout/SItemPortLoadoutManualParams/entries/SItemPortLoadoutEntryParams')
            if kids:
                walk(kids, here)
    loadouts = root.findall('.//SEntityComponentDefaultLoadoutParams/loadout/SItemPortLoadoutManualParams/entries')
    for L in loadouts[:1]:
        walk(L.findall('./SItemPortLoadoutEntryParams'), -1)
    # wheels from the vehicle definition
    m = re.search(r'vehicleDefinition="([^"]+)"', open(rec, encoding='utf-8', errors='replace').read())
    if m:
        vx = os.path.join(vxml, os.path.basename(m.group(1)).lower())
        if os.path.exists(vx):
            seen = set()
            for part in ET.parse(vx).getroot().iter('Part'):
                for sp in part.findall('./SubPart'):
                    fn = sp.get('filename') or ''; gn = sp.get('geometryname') or ''
                    nm = part.get('name')
                    # the tire / rim / track piece only; the suspension arms come with the cab
                    if fn.lower().endswith('.cga') and nm and (nm, fn.lower(), gn) not in seen and not DROP.search(fn) \
                            and (not gn or WHEEL.search(gn)):
                        seen.add((nm, fn.lower(), gn)); parts.append([-1, nm, norm(fn), gn or None])
    return {'main': norm(main), 'parts': parts}, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('classes', nargs='+')
    ap.add_argument('--dcb', default=r'D:\SC-Extract\dcb')
    ap.add_argument('--vxml', default=r'D:\SC-Extract\vxml-conv')
    ap.add_argument('--write', action='store_true')
    a = ap.parse_args()
    recroot = os.path.join(a.dcb, 'libs', 'foundry', 'records', 'entities')
    idx = index_records(recroot)
    out, bad = {}, {}
    for c in a.classes:
        r, why = resolve(c, recroot, a.vxml, idx)
        if r:
            out[c] = r
        else:
            bad[c] = why
    print(json.dumps(out, indent=1))
    if bad:
        print('UNRESOLVED', json.dumps(bad), file=sys.stderr)
    if a.write:
        p = os.path.join(HERE, 'tools', 'ship_models.json')
        models = json.load(open(p, encoding='utf-8'))
        models.update(out)
        with open(p, 'w', encoding='utf-8') as fh:
            json.dump(dict(sorted(models.items())), fh, indent=0)
    return 0


if __name__ == '__main__':
    sys.exit(main())
