"""sc_cargo.json from the unpacked game files: the goods, how much every ship holds, and the largest box of each
hauling contract. Run it again after a patch.

  python tools/build_cargo.py --records D:/SC-Extract/dcb/libs/foundry/records --loc D:/SC-Extract/loc/Data/Localization/english/global.ini
                              --matrix matrix.json --version 5.0.205

--matrix is RSI's ship list (https://robertsspaceindustries.com/ship-matrix/index), saved before. A ship counts as sure when
the game files and RSI name the same hold. The others keep both numbers, and CSR asks. They are printed.

{"version", "goods": {resource id: [name, picture class]},
 "holds": {ship class: [[SCU, largest box, box it surely takes, label], ...]},     one entry: sure. More: the player picks
 "boxes": {contract class: largest box in SCU, 0 for any}}"""
import argparse
import glob
import json
import os
import re
import sys
import xml.etree.ElementTree as ET

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CELL = 1.25
BOX = {1: (1, 1, 1), 2: (2, 1, 1), 4: (2, 2, 1), 8: (2, 2, 2), 16: (4, 2, 2), 24: (6, 2, 2), 32: (8, 2, 2)}
REF_RE = re.compile(r'__ref="([^"]+)"')
GUID_RE = re.compile(r"[0-9a-f]{8}-[0-9a-f-]{27}")
ENTRY_RE = re.compile(r'<SItemPortLoadoutEntryParams itemPortName="([^"]*)"([^>]*)>')
# not flown by players
SKIP_RE = re.compile(r"_(ai|pu|npc|unmanned|boarded|shipboarded|temp|template|display|tutorial|invulnerable|indestructible|nointerior|"
                     r"hijacked|drug|swarm|test|s42|derelict|wreck|dead|bis\d*|fw\d*|fw22nfz|ea|tsg|advocacy|pir)(_|$)")
# RSI's names where they differ from the class
RSI = {"crus_spirit_c1": "C1 Spirit", "crus_star_runner": "Mercury", "crus_starlifter_a2": "A2 Hercules", "crus_starlifter_c2": "C2 Hercules",
       "crus_starlifter_m2": "M2 Hercules", "argo_mpuv": "MPUV", "aegs_hammerhead_gs": "Hammerhead", "aegs_redeemer": "Redeemer",
       "rsi_constellation_andromeda_gs": "Constellation Mk IV Andromeda", "rsi_constellation_aquila_gs": "Constellation Mk IV Aquila",
       "rsi_aurora_gs_cl": "Aurora Mk I CL", "rsi_aurora_gs_es": "Aurora Mk I ES", "rsi_aurora_gs_ln": "Aurora Mk I LN",
       "rsi_aurora_gs_lx": "Aurora Mk I LX", "rsi_aurora_gs_mr": "Aurora Mk I MR", "rsi_aurora_gs_se": "Aurora Mk I SE"}
# ships whose hold comes with a module the player may or may not have fitted: {class: [(label, item class)]}
MODULES = {"rsi_galaxy": [("Cargo Module", "rsi_galaxy_module_cargo")]}


def read(path):
    with open(path, encoding="utf-8", errors="replace") as fh:
        return fh.read()


def stem(path):
    return os.path.basename(path)[:-4].lower()


def scu(cells):
    return cells[0] * cells[1] * cells[2]


def fits(box, room):
    return all(a <= b + .01 for a, b in zip(sorted(box), sorted(room)))


def largest(room):
    return max([n for n, b in BOX.items() if fits(b, room)] or [0])


class Holds:
    def __init__(self, rec):
        self.rec, self.room, self.item, self.name, self.lift = rec, {}, {}, {}, set()
        for f in glob.glob(os.path.join(rec, "inventorycontainers", "**", "*cargo*.xml"), recursive=True):
            t = read(f)
            r = REF_RE.search(t)
            d = re.search(r'interiorDimensions x="([\d.]+)" y="([\d.]+)" z="([\d.]+)"', t)
            m = re.search(r'maxPermittedItemSize x="([\d.]+)" y="([\d.]+)" z="([\d.]+)"', t)
            if r and d:
                if stem(f).endswith("_cargolift"):
                    self.lift.add(r.group(1))
                self.room[r.group(1)] = tuple([round(float(x) / CELL, 2) for x in g.groups()] if g else None for g in (d, m))
        ships = os.path.join("scitem", "ships") + os.sep
        for f in glob.iglob(os.path.join(rec, "entities", "scitem", "**", "*.xml"), recursive=True):
            if ships not in f and "cargo" not in stem(f):
                continue                            # some holds are kept outside the ships' folder
            t = read(f)
            r = REF_RE.search(t)
            if r:
                self.item[r.group(1)] = (f.lower().replace("_", ""), t)      # the folder says it too
                self.name[stem(f)] = r.group(1)

    def parts(self, text):
        for m in ENTRY_RE.finditer(text):
            r, n = (re.search(rf'{k}="([^"]+)"', m.group(2)) for k in ("entityClassReference", "entityClassName"))
            k = r.group(1) if r and r.group(1) in self.item else self.name.get(n.group(1).lower()) if n else None
            if k:
                yield k

    def grids(self, k, depth=0):
        """Every cargo area an item brings, its own parts included."""
        where, text = self.item[k]
        out = [g for g in set(GUID_RE.findall(text)) if g in self.room] if 'Type="CargoGrid"' in text or "cargogrid" in where else []
        if depth < 4:
            for c in self.parts(text):
                out += self.grids(c, depth + 1)
        return out

    def ship(self, text):
        return [g for k in self.parts(text) for g in self.grids(k)]

    def sum(self, grids):
        """[SCU, largest box by the size of the areas, largest by the limit the files state]. A limit of one or two
        cells is left over from the template, the Hermes has it and takes 32."""
        rooms = [self.room[g] for g in grids]
        top = max([largest(d) for d, _ in rooms] or [0])
        said = max([min(largest(m), largest(d)) for d, m in rooms if m and max(m) > 2] or [0])
        return [round(sum(scu(d) for d, _ in rooms)), top, said if 2 < said < top else top]


def base_of(name, have):
    """The class a paint or edition belongs to ("misc_starlancer_max_collector_indust"), None when it is one itself."""
    parts = name.split("_")
    for n in range(len(parts) - 1, 1, -1):
        if "_".join(parts[:n]) in have:
            return "_".join(parts[:n])
    return None


def holds(rec, matrix, say):
    sys.path.insert(0, ROOT)
    import sc_names
    names = sc_names.ShipIndex()
    names.load(allow_fetch=False)
    rsi = {x["name"].strip(): x.get("cargocapacity") or 0 for x in matrix}
    h, raw = Holds(rec), {}
    for kind in ("spaceships", "groundvehicles"):
        for f in glob.glob(os.path.join(rec, "entities", kind, "*.xml")):
            if not SKIP_RE.search(stem(f)):
                raw[stem(f)] = h.sum(h.ship(read(f)))
    out, same, unsure, alone = {}, 0, [], 0
    for c in sorted(raw, key=len):
        got = raw[c]
        b = base_of(c, raw)
        if b and got == raw[b]:
            continue                                # the app falls back to the base class
        shown = names.display(c)
        want = rsi.get(RSI.get(c) or (shown[2] or {}).get("name") or shown[0])
        if c in MODULES:
            opts = [got + ["No Module"]]
            for label, item in MODULES[c]:
                m = h.sum([g for g in h.grids(h.name[item]) if g not in h.lift])      # cargo only passes over a lift
                opts.append([got[0] + m[0], max(got[1], m[1]), max(got[2], m[2]), label])
            unsure.append((c, [o[0] for o in opts]))
            out[c] = opts
        elif want is None:
            alone += 1
            if got[0]:
                out[c] = [got]
        elif abs(want - got[0]) <= 1:
            same += 1
            if got[0]:
                out[c] = [got]
        else:
            unsure.append((c, [got[0], round(want)]))
            out[c] = [o for o in ([*got], [round(want), got[1], got[2]]) if o[0]]
            if len(out[c]) == 1:
                out[c].insert(0, [0, 0, 0])
    say(f"holds: {same} agree with RSI, {len(unsure)} not sure, {alone} only in the game files")
    for c, n in unsure:
        say(f"  not sure: {c} {n}")
    return out


def goods(rec, ini):
    text = {}
    for line in read(ini).splitlines():
        k, _, v = line.partition("=")
        if k.lower().startswith("items_commodities_"):
            text[k.lower().split(",")[0]] = v.strip()
    out = {}
    for f in sorted(glob.glob(os.path.join(rec, "entities", "scitem", "carryables", "tractorbeamonly", "**", "*commodity*.xml"), recursive=True)):
        t = read(f)
        entry = set(re.findall(r'<ResourceContainerDefaultCompositionEntry entry="([^"]+)"', t))
        loc = re.search(r'<Localization Name="@([^"]+)"', t)
        name = text.get(loc.group(1).lower()) if loc else None
        ship = re.search(r"_ship(?:ammunition_(size)(\d+)|(countermeasures_\w+))$", stem(f))
        if ship:                            # these crates carry a name of their own, the terminal says something else
            name = text.get("items_commodities_" + (f"shipammo_size_{ship.group(2)}" if ship.group(1) else ship.group(3)))
        if len(entry) == 1 and name:
            g = entry.pop()
            if g not in out or "_8scu_" in stem(f):         # one crate of each, the 8 SCU one where there is one
                out[g] = [name, stem(f)]
    return out


def boxes(rec):
    """{contract class: largest box}. The contract's own words first, then its cargo list, then its template."""
    size = lambda x: [int(n) for y in x.iter() if y.tag in ("HaulingOrderContent_Resource", "HaulingOrder_Resource")
                      for n in [y.get("maxContainerSize") or ""] if re.fullmatch(r"-?\d+", n)]
    tpl = {}
    for f in glob.glob(os.path.join(rec, "contracts", "contracttemplates", "*.xml")):
        r = ET.parse(f).getroot()
        tpl[r.get("__ref")] = size(r)
    out = {}
    for f in glob.glob(os.path.join(rec, "contracts", "contractgenerator", "**", "*.xml"), recursive=True):
        for c in ET.parse(f).getroot().iter():
            if c.tag not in ("CareerContract", "Contract") or not c.get("debugName"):
                continue
            own = size(c) or tpl.get(c.get("template")) or []
            said = [int(m.group(1)) for p in c.iter("MissionProperty") if p.get("extendedTextToken") == "MissionMaxSCUSize"
                    for o in p.iter("MissionPropertyValueOption_StringHash") for m in [re.search(r"(\d+)", o.get("textId") or "")] if m]
            if own or said:
                k = c.get("debugName").lower()
                out[k] = max([out.get(k, 0), *own, *said, 0])
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    for k in ("records", "loc", "matrix", "version"):
        ap.add_argument("--" + k, required=True)
    ap.add_argument("--out", default=os.path.join(ROOT, "sc_cargo.json"))
    a = ap.parse_args()
    with open(a.matrix, encoding="utf-8") as fh:
        matrix = json.load(fh)["data"]
    d = {"version": a.version, "goods": goods(a.records, a.loc), "holds": holds(a.records, matrix, print), "boxes": boxes(a.records)}
    with open(a.out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump(d, fh, ensure_ascii=False, separators=(",", ":"), sort_keys=True)
    print({k: len(v) for k, v in d.items() if isinstance(v, dict)}, os.path.getsize(a.out), "bytes")


if __name__ == "__main__":
    main()
