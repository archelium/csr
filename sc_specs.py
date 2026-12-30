"""Technical specs of ships, ship guns, parts, personal weapons, attachments and armor, and what a loadout adds up to.
The data is sc_specs.json, made by tools/build_specs.py from the game's files.

  specs: [{...}], each one once. of: {class lowercased: [number, name, maker, class, grade]}, short when the end is empty. makers: [name]. ships: {class lowercased: {...}}
  k kind (KINDS), s size, hp, kg, use power segments, em, ir, own 1 for a gun or mount made for one ship
  gun, utility, weapon: dmg and boom by type, drop [metres without loss, loss a metre, least], v m/s, range m, modes, mag rounds, cap shots, regen shots/s
  modes: m name, rpm, x hits a shot, n shots a burst, wait s, charge s, full damage factor when charged, dps for beams, dmg when it fires the magazine's second kind of shot, hot % of heat where it takes over
  armor: slot, w weight, cut % taken off by type, temp [low, high], rad REM, scrub REM/s, cores that a backpack fits
  t what else decides where a part goes: torpedo, bomb, ground, mining, Small, Medium, Gadget
  weapon: fit {o optic, b barrel, u underbarrel: [smallest, largest, ammo]}. attachment: at o b u, ammo b e
  armor: hold {p primary, s secondary, a sidearm, b backpack: [smallest, largest]}
  ship: scm, boost, max m/s, turn [pitch, yaw, roll], kg, hull [part, HP], armor HP, take and stop by damage type, sig [ir, em, cross section], fuel, load, name when CSR has none, walk [walking, running] m/s of a suit
  load: [[slot, stock class or "", smallest size, largest size, 1 when locked, unknown or kept for this ship's own part, kind of part when the stock class can't say it, [the only classes that fit]]]
  module: scu cargo, open 1 when it holds cargo and the files don't say how much, beds [number, tier]
  ship with module slots: scu cargo without its modules, mods [[slot, stock class or "", [classes that fit], 1 when it can stay empty]]
brings: {module class: [[slot, stock class or "", smallest, largest, 1 when closed, kind, t]]}, the slots it adds below its own
was: {class of an old variant: [ship, {slot: module}, old name]}, variants that became one ship with modules. Their own entries in ships stay, for logs
editions: {standard ship: [[class, label, where from]]}, Standard first. model: {weapon or armor: number of its model in its row}, without the ones that have the first
with: {weapon class: {o, b, u: attachment it comes with}}. racks: {rack class: [[slot, smallest, largest, the t it takes, "" plain, a bar between two, the missile in it when it comes loaded]]}. also: {the game's class: ship} where the two differ
Damage types: p physical, e energy, d distortion, t thermal, b biochemical, s stun."""
import json
import os
import re

NAME = "sc_specs.json"
HIDDEN = re.compile(r"_lowpoly|_ai_|_dummy|_fake|_prop$|_test|template|_unmanned|_npc|_nointeract|_citcon|_ea_|_gungame|^bengal_|^vlk_|_pdc_|_aagun|_securitynetwork|_fps_balance|_turret_super|_mauler|(?<!_f7cm_mk2)_turret$|_default(_|$)|_banu_s01_placeholder|_name$|_namea?_scitem|_temp_bomb|_bengal_|^behr_massdriver_s12|^behr_laserrepeater_s10|^vncl_gen2_(?!plasmacannon_s5)|_vncl_cleaver")
KINDS = ("gun", "utility", "missile", "rack", "mount", "shield", "power", "cooler", "quantum", "radar", "life", "module", "weapon", "attachment", "magazine", "armor")


class Specs:
    """path(): the file. Without it there are no specs, that is all."""

    def __init__(self, path):
        self._path, self._d = path, None

    @property
    def d(self):
        if self._d is None:
            try:
                with open(self._path(), encoding="utf-8") as fh:
                    d = json.load(fh)
                ok = isinstance(d["ships"], dict) and all(0 <= i[0] < len(d["specs"]) for i in d["of"].values())
            except (OSError, ValueError, KeyError, TypeError):
                ok = False
            self._d = d if ok else {"specs": [], "of": {}, "ships": {}}
        return self._d

    def of(self, cls):
        n = self.d["of"].get(str(cls or "").lower())
        return None if n is None else self.d["specs"][n[0]]

    def ship(self, cls):
        return self.d["ships"].get(str(cls or "").lower())

    @staticmethod
    def shot(x):
        """Damage of one trigger pull in the first firing mode, direct hits."""
        m = (x.get("modes") or [{}])[0]
        return sum(x.get("dmg", {}).values()) * m.get("x", 1)

    @classmethod
    def dps(cls, x):
        """Peak damage a second in the first mode. None for bursts, charged shots and several pellets: how the game counts those is not checked."""
        m = (x.get("modes") or [{}])[0]
        if m.get("m") == "beam":
            return sum(m.get("dps", {}).values()) or None
        if m.get("m") not in ("single", "auto") or m.get("x", 1) != 1 or not x.get("dmg"):
            return None
        return cls.shot(x) * m["rpm"] / 60

    def total(self, cls, change=None):
        """What a ship's parts add up to. change: {slot: class, "" for empty}. open: slots with a gun that has no peak damage number."""
        ship = self.ship(cls)
        if ship is None:
            return None
        t = dict.fromkeys(("dps", "volley", "shield", "regen", "make", "use", "cool", "em", "ir", "kg"), 0)
        t["open"] = []
        for slot, stock, *_ in ship["load"]:
            x = self.of((change or {}).get(slot, stock))
            if x is None:
                continue
            for k in ("shield", "make", "use", "cool", "em", "ir", "kg"):
                t[k] += x.get(k, 0)
            if x["k"] == "shield":
                t["regen"] += x.get("regen", 0)
            if x["k"] == "gun" and x.get("dmg"):
                dps = self.dps(x)
                t["dps"] += dps or 0
                t["volley"] += self.shot(x)
                if dps is None:
                    t["open"].append(slot)
        return t


def _stem(cls, kind):
    """What the skins of one thing have in common: "behr_rifle_ballistic_01" of "behr_rifle_ballistic_01_black02"."""
    m = re.match(r"(.+?_\d\d)(?:_.+)?$", cls) if kind in ("armor", "weapon", "magazine") else None
    return m[1] if m else ""


# same numbers as another one, but a body and a name of its own: {class: the class its row begins with}. Another color on the same body is a skin
OWN_ROW = {c: c for c in ("klwe_ubarrel_lasr_s1_02", "nvtc_ubarrel_flsh_s1_02", "nvtc_ubarrel_flsh_s1_03", "nvtc_ubarrel_flsh_s1_04",
                          "banu_melee_01_red01", "banu_melee_01_blue01", "banu_melee_01_green01")}
OWN_ROW.update({"rsi_deckcrew_undersuit_01_lum01_" + n: "rsi_deckcrew_undersuit_01_lum01_01" for n in ("01", "06", "07")})      # One Light, not Beacon


def catalog(specs):
    """The things worth a row, skins with the same numbers together: [[class, name, maker, class word, grade, spec number, [[class, name] of its skins]]].
    The plainest class stands for the rest. Mounts and things without a name are left out."""
    d, groups, base = specs.d, {}, {}
    chosen = {c for s in d.get("ships", {}).values() for p in s.get("load", ()) if len(p) > 6 for c in p[6] or ()}      # a slot for a few parts of its own, the nose of an Idris
    for cls in sorted(d["of"], key=lambda c: (len(c), c)):
        row = d["of"][cls]
        kind = d["specs"][row[0]]["k"]
        if kind == "mount" or kind == "rack" and d["specs"][row[0]].get("own") and cls not in chosen or len(row) < 2 or not row[1] or HIDDEN.search(cls):
            continue
        key = (OWN_ROW.get(cls) or _stem(cls, kind) or next((a for a in base.get(row[0], ()) if cls.startswith(a + "_")), cls), row[0])
        same = (row[1], row[0])
        g = groups.get(key) or groups.get(same)
        if g is None:
            g = [cls, row[1], row[2] if len(row) > 2 else -1, row[3] if len(row) > 3 else "", row[4] if len(row) > 4 else "", row[0], []]
            base.setdefault(row[0], []).append(cls)
        elif kind == "armor" or row[1] not in [g[1]] + [s[1] for s in g[6]]:      # event and reward copies of a weapon carry the same name
            g[6].append([cls, row[1]])
        groups[key] = groups[same] = g
    return _joined(list({id(g): g for g in groups.values()}.values()), d["specs"])


def plain(name):
    """A name as the player reads it, without the line breaks some have in the game's text."""
    return " ".join(str(name).replace("\\n", " ").split())


FAMILY = re.compile(r"(\S.*?\s(?:Helmet|Core|Arms|Legs|Backpack|Undersuit|Jacket|Pants))\b")
SUIT = re.compile(r"(\S.*?\s(?:Suit|Worksuit))\b")
QUOTED = re.compile(r'\s*"[^"]*"')


def family(name):
    """"Fortifier Helmet" of "Fortifier Helmet Icefall". Empty for a name without the word for the piece. A look in quotes doesn't count:
    "Novikov Helmet" of 'Novikov "Ascension" Helmet'."""
    name = QUOTED.sub("", plain(name)).strip()
    m = FAMILY.match(name) or SUIT.match(name)          # "Field Recon Suit Helmet" is a helmet
    return m[1] if m else ""


def _joined(rows, specs):
    """Rows of armor or weapons with the same numbers become one when a name begins with the whole name of another: "Warden Backpack"
    and "Warden Backpack Keystone", whose classes have nothing in common. The plain name stands for the row. Armor of one family does too:
    "Fortifier Helmet Base", "... Icefall", "... Maroon". Its versions differ in the climate they stand at most, the page shows the picked one's."""
    by, gone, fam = {}, set(), {}
    for r in sorted(rows, key=lambda r: (len(plain(r[1])), len(r[0]), r[0])):
        kind = specs[r[5]]["k"]
        if kind not in ("armor", "weapon", "magazine"):
            continue
        x = specs[r[5]]
        own = (kind == "armor" and family(r[1]) and (family(r[1]), x.get("slot"), x.get("w"), x.get("cores"))      # what it goes on counts
               or kind == "weapon" and (QUOTED.sub("", plain(r[1])).strip(), json.dumps(dict(x, kg=0), sort_keys=True)))      # a look weighs a little more
        top = next((t for t in by.setdefault(r[5], []) if (plain(r[1]) + " ").startswith(plain(t[1]) + " ")), None) or own and fam.get(own)
        if not top:
            if own:
                fam[own] = r
            by[r[5]].append(r)
            continue
        have = {n for _, n in [top[:2]] + top[6]}
        top[6] += [[c, n] for c, n in [r[:2]] + r[6] if kind == "armor" or n not in have]
        gone.add(id(r))
    return [r for r in rows if id(r) not in gone]


def default_path(folder):
    return os.path.join(folder, NAME)
