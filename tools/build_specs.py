"""Builds sc_specs.json: technical specs of ships, ship guns, parts, personal weapons, attachments and armor, from the game's own records.

    python tools/build_specs.py --dcb <folder with libs/> --loc <global.ini> --vxml <Data/Scripts/Entities/Vehicles/Implementations/Xml> --version <build>

Run it after a patch, after tools/build_item_names_game.py. Close the game first. What the fields mean is in sc_specs.py.
A value the records don't have is left out, never guessed. Items without a name in the game are left out."""
import argparse
import datetime
import glob
import json
import os
import re
import struct
import sys
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools"))
sys.path.insert(0, HERE)
import build_cargo  # noqa: E402
import build_item_names_game  # noqa: E402
import sc_specs  # noqa: E402
DAMAGE = {"DamagePhysical": "p", "DamageEnergy": "e", "DamageDistortion": "d", "DamageThermal": "t", "DamageBiochemical": "b", "DamageStun": "s"}
RESIST = {"PhysicalResistance": "p", "EnergyResistance": "e", "DistortionResistance": "d", "ThermalResistance": "t", "BiochemicalResistance": "b", "StunResistance": "s"}
KIND = {"WeaponGun": "gun", "WeaponMining": "utility", "TractorBeam": "utility", "SalvageHead": "utility", "Missile": "missile", "Bomb": "missile", "Torpedo": "missile",
        "MissileLauncher": "rack", "GroundVehicleMissileLauncher": "rack", "BombLauncher": "rack", "Turret": "mount", "TurretBase": "mount", "UtilityTurret": "mount",
        "Shield": "shield", "PowerPlant": "power", "Cooler": "cooler", "QuantumDrive": "quantum", "Radar": "radar", "LifeSupportGenerator": "life",
        "WeaponPersonal": "weapon", "WeaponAttachment": "attachment"}
ROUND = {"BallTurret", "CanardTurret", "NoseMounted"}        # turrets that are swapped as a whole
OPEN = ("WeaponGun", "MissileLauncher", "Shield", "PowerPlant", "Cooler", "QuantumDrive", "Radar")      # an empty slot of a module is for the first of these it takes
SLOT = {"Char_Armor_Helmet": "helmet", "Char_Armor_Torso": "core", "Char_Armor_Arms": "arms", "Char_Armor_Legs": "legs", "Char_Armor_Undersuit": "undersuit",
        "Char_Armor_Backpack": "backpack"}
DOCKED = "NOITEM_Vehicle"
TYPE = {"GroundVehicleMissileLauncher": "ground", "BombLauncher": "bomb", "Bomb": "bomb", "WeaponMining": "mining", "TractorBeam": "tractor", "SalvageHead": "salvage"}
HOLD = {"wep_stocked_3": "p", "wep_stocked_2": "s", "wep_sidearm": "a", "backpack": "b"}
FIT = {"optics_attach": "o", "barrel_attach": "b", "underbarrel_attach": "u"}
ATTACH = {"IronSight": "o", "Barrel": "b", "BottomAttachment": "u"}
NOT_YOURS = re.compile(r"_ai_|_ai$|unmanned|template|display|_test|derelict|eaobjective|orbital_sentry|hijacked|_swarm|_dead$|_temp$|_fw\d|_pu$|_pu_|_module$")
FOLDERS = ("ships", "weapons", "characters/human/armor", "characters/human/starwear")


def num(v):
    try:
        f = round(float(v), 4)
    except (TypeError, ValueError):
        return None
    return int(f) if f == int(f) else f


def val(node, path, key):
    e = node.find(path) if node is not None else None
    return num(e.get(key)) if e is not None else None


def keep(d):
    return {k: v for k, v in d.items() if v not in (None, 0, "", {}, [])}


def damage(e):
    return keep({s: num(e.get(k)) for k, s in DAMAGE.items() if float(e.get(k) or 0) >= .01}) if e is not None else {}      # 0.0001 stands for "none, but count the hit"


def hits(action):
    """Hits of one shot: pellets times the launcher's own multiplier."""
    p = action.find(".//SProjectileLauncher")
    return num(float(p.get("pelletCount") or 1) * float(p.get("damageMultiplier") or 1)) if p is not None else 1


def mode(a):
    """One firing mode, None when its numbers can't be read straight off."""
    t = a.tag
    if t == "SWeaponActionFireSingleParams":
        return keep({"m": "single", "rpm": num(a.get("fireRate")), "x": hits(a)})
    if t == "SWeaponActionFireRapidParams":
        return keep({"m": "auto", "rpm": num(a.get("fireRate")), "x": hits(a)})
    if t == "SWeaponActionFireBurstParams":
        return keep({"m": "burst", "rpm": num(a.get("fireRate")), "x": hits(a), "n": num(a.get("shotCount")), "wait": num(a.get("cooldownTime"))})
    if t == "SWeaponActionFireChargedParams":
        full = val(a, "maxChargeModifier", "damageMultiplier")
        return keep({"m": "charge", "x": hits(a), "charge": num(a.get("chargeTime")), "wait": num(a.get("cooldownTime")), "full": full if full != 1 else None})
    if t in ("SWeaponActionFireBeamParams", "SWeaponActionFireHealingBeamParams"):
        return keep({"m": "beam" if "Healing" not in t else "heal", "dps": damage(a.find("damagePerSecond/DamageInfo")),
                     "range": [r for r in (num(a.get("fullDamageRange")), num(a.get("zeroDamageRange"))) if r]})
    if t == "SWeaponActionParallelParams":           # several barrels with one pull of the trigger
        inner = [mode(x) for x in a.find("weaponActions") or ()]
        if not inner or any(not m or m["m"] != "single" or m.get("rpm") != inner[0].get("rpm") for m in inner):
            return None
        return dict(inner[0], x=num(sum(m["x"] for m in inner)))
    if t == "SWeaponActionSequenceParams":
        steps = [(q, [mode(x) for x in q.find("weaponAction") if x.tag.startswith("SWeaponAction")] if q.find("weaponAction") is not None else []) for q in a.iter("SWeaponSequenceEntryParams")]
        if len(steps) == 1 and len(steps[0][1]) == 1 and steps[0][1][0]:
            m = steps[0][1][0]
            if m["m"] == "burst" or m["m"] == "single" and not float(steps[0][0].get("delay") or 0):       # no pace of its own, the shot's counts
                return m
        if a.get("mode") == "Automatically" and len(steps) > 1 and all(len(i) == 1 and i[0] and i[0]["m"] == "single" and i[0]["x"] == steps[0][1][0]["x"] for _, i in steps) \
                and all(not float(q.get("delay") or 0) for q, _ in steps[1:]):
            return {"m": "burst", "x": steps[0][1][0]["x"], "n": len(steps)}         # all with one pull, the files give no pace between them
        sec = shots = hit = 0
        for q in a.iter("SWeaponSequenceEntryParams"):
            inner = [mode(x) for x in q.find("weaponAction") if x.tag.startswith("SWeaponAction")] if q.find("weaponAction") is not None else []
            d, times = float(q.get("delay") or 0), max(1, int(float(q.get("repetitions") or 1)))
            if len(inner) != 1 or not inner[0] or inner[0]["m"] != "single" or q.get("unit") not in ("RPM", "Seconds") or not d:
                return None
            sec += times * (60 / d if q.get("unit") == "RPM" else d)
            shots += times
            hit += times * inner[0]["x"]
        return {"m": "auto", "rpm": num(60 * shots / sec), "x": num(hit / shots)} if sec else None
    return None


def modes(actions, second=None):
    """The firing modes, the ones without a pace last. second: damage of the second kind of shot in the magazine.
    hot: the mode takes over at this much heat, in %."""
    out = []

    def put(a, hot=None):
        m = mode(a)
        if m and any(p.get("projectileType") == "Secondary" for p in a.iter("SProjectileLauncher")):
            m = dict(m, dmg=second) if second else None
        if m and hot:
            m = dict(m, hot=hot)
        if m and m not in out and (m.get("rpm") or m.get("n") or m["m"] in ("charge", "beam", "heal")):
            out.append(m)

    for a in actions if actions is not None else ():
        if a.tag != "SWeaponActionDynamicConditionParams":
            put(a)
            continue
        for x in a.find("defaultWeaponAction") or ():
            put(x)
        for c in a.iter("SConditionalWeaponAction"):
            h = c.find("condition/SWeaponConditionHeatLevel/comparer")
            if h is not None and h.get("mode", "").startswith("Greater"):
                for x in c.find("weaponAction") or ():
                    put(x, num(100 * float(h.get("value"))))
    return sorted(out, key=lambda m: m["m"] == "burst" and not m.get("rpm"))


def heat(c):
    """How long a gun fires until it overheats: [heat of one shot, how much it holds, seconds until it fires again]. None when shots don't heat it."""
    h = c.find(".//SWeaponSimplifiedHeatParams")
    shots = [num(a.get("heatPerShot")) for a in c.iter() if a.get("heatPerShot")]
    if h is None or not shots or not shots[0] or not num(h.get("overheatTemperature")) or float(h.get("temperatureAfterOverheatFix") or 0):
        return None
    return [shots[0], num(float(h.get("overheatTemperature")) - float(h.get("minTemperature") or 0)), num(h.get("overheatFixTime"))]


def ammo(r):
    b = r.find(".//BulletProjectileParams")
    v, life = num(r.get("speed")), float(r.get("lifetime") or 0)
    out = {"v": v, "range": round(v * life) if v else None}
    if b is not None:
        def lost(k):
            return sum(damage(b.find(f"damageDropParams/*/{k}/DamageInfo")).values())
        out["dmg"] = damage(b.find("damage/DamageInfo"))
        out["boom"] = damage(b.find(".//explosionParams/damage/DamageInfo"))
        if lost("damageDropPerMeter"):
            out["drop"] = [lost("damageDropMinDistance"), lost("damageDropPerMeter"), lost("damageDropMinDamage")]
    return keep(out)


class Records:
    """Record files by class name and by id, and the small records the items point at."""

    def __init__(self, dcb):
        self.root = os.path.join(dcb, "libs/foundry/records")
        self.by_name, self.by_ref, self.tree, self.holds = {}, {}, {}, build_cargo.Holds(self.root)
        files = glob.glob(os.path.join(self.root, "entities/**/*.xml"), recursive=True) + glob.glob(os.path.join(self.root, "actor/actors/argo_atls*.xml"))
        with ThreadPoolExecutor(8) as pool:
            for f, ref in zip(files, pool.map(self.head, files)):
                self.by_name[os.path.basename(f)[:-4].lower()] = f
                self.by_ref[ref] = f
        self.ammo = self.small("ammoparams", ammo)
        self.pace = self.small("actor/stanceinfo/transporters", lambda r: [num(r.find("speeds").get(k)) for k in ("defaultSpeed", "sprintSpeed")] if r.find("speeds") is not None else None)
        self.resist = self.small("damage", lambda r: keep({s: num(100 - 100 * float(e.get("Multiplier"))) for k, s in RESIST.items() for e in r.iter(k)}))

    @staticmethod
    def head(f):
        with open(f, encoding="utf-8", errors="replace") as fh:
            m = re.search(r'__ref="([^"]+)"', fh.read(2500))
        return m[1] if m else f

    def small(self, folder, fn):
        out = {}
        for f in glob.glob(os.path.join(self.root, folder, "**/*.xml"), recursive=True):
            r = ET.parse(f).getroot()
            out[r.get("__ref")] = fn(r)
        return out

    def cargo(self, f, text=""):
        """{scu} an item holds: its cargo grids, else what its text in the game says. {open: 1} when it has a grid of unknown size."""
        k = self.holds.name.get(cls(f)) if self.holds else None
        n = self.holds.sum([g for g in self.holds.grids(k) if g not in self.holds.lift])[0] if k else 0      # cargo only passes over a lift
        said = re.search(r"additional ([\d,]+) SCU", text)
        if n or said:
            return {"scu": n or int(said[1].replace(",", ""))}
        return {"open": 1} if any(attach(self.parse(g)) is not None and attach(self.parse(g)).get("Type") == "CargoGrid" for g in map(self.of, entries(self.parse(f))) if g) else {}

    def hold(self, f):
        """SCU of a ship with what is in it, like tools/build_cargo.py counts it."""
        return self.holds.sum(self.holds.ship(build_cargo.read(f)))[0]

    def parse(self, f):
        if f not in self.tree:
            self.tree[f] = ET.parse(f).getroot().find("Components")
        return self.tree[f]

    def of(self, e):
        """The record a loadout entry names. The id counts, the class name beside it can be left over from an older loadout."""
        return self.by_ref.get(e.get("entityClassReference")) or self.by_name.get((e.get("entityClassName") or "").lower())


def cls(f):
    return os.path.basename(f)[:-4].lower()


def attach(c):
    return c.find("SAttachableComponentParams/AttachDef") if c is not None else None


def entries(c):
    e = c.find(".//SEntityComponentDefaultLoadoutParams/loadout/SItemPortLoadoutManualParams/entries") if c is not None else None
    return list(e) if e is not None else []


def ports(c, names=None):
    """The slots of an item: [(name, smallest, largest, tags a part must have)], names: only these."""
    return [(p.get("Name"), num(p.get("MinSize")) or 0, num(p.get("MaxSize")) or 0, p.get("RequiredPortTags") or "") for p in c.iter("SItemPortDef") if names is None or p.get("Name") in names]


def takes(c):
    """What each slot of a rack takes, in the words of a missile's own t: "" a plain missile, more than one with a bar between."""
    out = []
    for p in c.iter("SItemPortDef"):
        w = [TYPE.get(t.get("Type")) or ("" if e.get("value") in (None, "Missile") else e.get("value")) for t in p.iter("SItemPortDefTypes") for e in list(t.iter("Enum")) or [t]]
        out.append("|".join(dict.fromkeys(w)))
    return out


def rounds(tags):
    """The ammo a barrel attachment or slot is for: b ballistic, e energy, both or nothing said."""
    return "".join(w[0] for w in ("ballistic", "energy") if w + "_attach" in tags)


def agreed(o, text):
    """An armor piece without the values its own text in the game puts differently: whole families, and which of the two counts is not checked."""
    def said(pattern):
        m = re.search(pattern, text)
        return [float(x.replace(",", "")) for x in m.groups()] if m else None
    cut, temp = said(r"Damage Reduction: ([\d.]+)"), said(r"Temp\. Rating: (-?[\d.]+) / (-?[\d.]+)")
    rad, scrub = said(r"Radiation Protection: ([\d,.]+)"), said(r"Radiation Scrub Rate: ([\d,.]+)")
    near = {"cut": cut and o.get("cut") and abs(o["cut"].get("p", 0) - cut[0]) < .6, "temp": temp and o.get("temp") and temp == o["temp"],
            "rad": rad and abs((o.get("rad") or 0) - rad[0]) < 1, "scrub": scrub and abs((o.get("scrub") or 0) - scrub[0]) < .6}
    return {k: v for k, v in o.items() if k not in near or near[k] is not False}


def item(rec, f, text, module=False):
    """The specs of one item, None when it is of no kind we list. text: its description in the game. module: it goes into a module slot."""
    c = rec.parse(f)
    a = attach(c)
    if a is None:
        return None
    kind, slot = KIND.get(a.get("Type")) or ("module" if module else None), SLOT.get(a.get("Type"))
    if kind == "attachment" and a.get("SubType") == "Magazine":
        kind = "magazine"
    if not kind and not slot:
        return None
    o = {"k": kind or "armor", "s": num(a.get("Size")), "hp": val(c, "SHealthComponentParams", "Health"), "kg": val(c, ".//SEntityRigidPhysicsControllerParams", "Mass"), "own": 1 if (a.get("RequiredTags") or "_atls" in cls(f)) and kind in ("gun", "mount", "rack", "utility") else 0}
    o["t"] = TYPE.get(a.get("Type")) or (a.get("SubType") if a.get("SubType") in ("GroundVehicleMissile", "Torpedo", "Rocket") else None if kind != "weapon" else a.get("SubType"))
    if kind == "weapon" and o["t"] in ("Small", "Medium", "Large"):
        o["fit"] = {FIT[n]: [lo, hi] + [rounds(t)] * (n == "barrel_attach") for n, lo, hi, t in ports(c, FIT)}
    elif kind == "attachment":
        o.update(at=ATTACH.get(a.get("SubType")), ammo=rounds(a.get("Tags") or "") or None)
    elif slot:
        o["hold"] = {HOLD[n]: [lo, hi] for n, lo, hi, _ in ports(c, HOLD)}
    res = c.find("ItemResourceComponentParams")
    if res is not None:
        for d in res.iter("consumption"):
            if d.get("resource") == "Power":
                o.setdefault("use", val(d, "resourceAmountPerSecond/SPowerSegmentResourceUnit", "units"))      # a quantum drive counts in another unit
        for d in res.iter("generation"):
            if d.get("resource") in ("Power", "Coolant"):
                u = d.find("resourceAmountPerSecond/*")
                o.setdefault("make" if d.get("resource") == "Power" else "cool", num(u.get("units") or u.get("standardResourceUnits")))
        o["em"], o["ir"] = val(res, ".//EMSignature", "nominalSignature"), val(res, ".//IRSignature", "nominalSignature")
    if kind in ("gun", "weapon", "utility"):
        w, box = c.find("SCItemWeaponComponentParams"), c.find("SAmmoContainerComponentParams")
        mag = next((rec.of(e) for e in entries(c) if e.get("itemPortName") == "magazine_attach"), None) or (rec.by_ref.get(w.get("ammoContainerRecord")) if w is not None and box is None else None)
        if mag:
            box = rec.parse(mag).find("SAmmoContainerComponentParams")
        o["modes"] = modes(w.find("fireActions") if w is not None else None, (rec.ammo.get(box.get("secondaryAmmoParamsRecord")) or {}).get("dmg") if box is not None else None)
        reg = c.find(".//SWeaponRegenConsumerParams")
        if reg is not None:
            o.update(cap=num(reg.get("maxAmmoLoad")), regen=num(reg.get("maxRegenPerSec")), wait=num(reg.get("regenerationCooldown")))
        elif box is not None:
            o["mag"] = num(box.get("maxAmmoCount"))
        if kind == "gun":
            o["heat"] = heat(c)
        if box is not None and any(m["m"] in ("single", "auto", "burst", "charge") for m in o["modes"]):
            shots = [rec.ammo.get(box.get(k)) or {} for k in ("ammoParamsRecord", "secondaryAmmoParamsRecord")]
            if all("dmg" in m for m in o["modes"]):  # it never fires the first kind
                o["modes"], shots = [{k: v for k, v in m.items() if k != "dmg"} for m in o["modes"]], shots[1:]
            o.update(shots[0])
    elif kind == "magazine":
        box = c.find("SAmmoContainerComponentParams")
        o["mag"] = num(box.get("maxAmmoCount")) if box is not None else None
    elif kind == "attachment":
        for tag in ("weaponStats", "recoilModifier", "spreadModifier", "aimModifier"):
            e = c.find(f".//{tag}")
            if e is not None:
                # recoil has a dozen factors, nearly always all the same: one number then, else none
                f_ = keep({re.sub("Multiplier$", "", k): num(v) for k, v in e.attrib.items() if not k.startswith("__") and num(v) not in (None, 0, 1)})
                if tag == "recoilModifier":
                    f_ = {"recoil": next(iter(f_.values()))} if len(set(f_.values())) == 1 else {}
                o.setdefault("mod", {}).update(f_)
    elif kind == "missile":
        m = c.find("SCItemMissileParams")
        m = c.find("SCItemBombParams") if m is None else m
        o.update(boom=damage(m.find(".//explosionParams/damage/DamageInfo")) if m is not None else None, v=val(m, ".//GCSParams", "linearSpeed"), arm=num(m.get("armTime")) if m is not None else None)
        t = m.find(".//targetingParams") if m is not None else None
        if t is not None:
            far = num(t.get("lockRangeMax"))
            if far and far > 0:                      # -1 on rockets: they don't lock
                o.update(seek=t.get("trackingSignalType"), lock=[num(t.get("lockRangeMin")), far], locktime=num(t.get("lockTime")))
    elif kind == "shield":
        g = c.find("SCItemShieldGeneratorParams")
        if g is not None:
            o.update(shield=num(g.get("MaxShieldHealth")), regen=num(g.get("MaxShieldRegen")), down=num(g.get("DownedRegenDelay")), hurt=num(g.get("DamagedRegenDelay")))
    elif kind == "quantum":
        q = c.find("SCItemQuantumDriveParams")
        o.update(speed=val(q, "params", "driveSpeed"), fuel=num(q.get("quantumFuelRequirement")) if q is not None else None, wait=val(q, "params", "cooldownTime"))
        o.update(acc=[val(q, "params", k) for k in ("stageOneAccelRate", "stageTwoAccelRate")] if val(q, "params", "stageTwoAccelRate") else None, spool=val(q, "params", "spoolUpTime"))
    elif kind == "module":
        m = re.search(r"(\d+)x Tier (\d) medical bed", text)
        o.update(rec.cargo(f, text), s=None, beds=[int(m[1]), int(m[2])] if m else None)
    elif kind == "radar":
        o["aim"] = val(c, ".//aimAssist", "distanceMaxAssignment")
    elif slot:
        t, r = c.find(".//TemperatureResistance"), c.find(".//RadiationResistance")
        suit = c.find("SCItemSuitArmorParams")
        w = a.get("SubType")
        o.update(slot=slot, w=w[0] if w in ("Light", "Medium", "Heavy") else None, cut=rec.resist.get(suit.get("damageResistance")) if suit is not None else None,
                 temp=[num(t.get("MinResistance")), num(t.get("MaxResistance"))] if t is not None and (num(t.get("MinResistance")) or num(t.get("MaxResistance"))) else None, rad=val(c, ".//RadiationResistance", "MaximumRadiationCapacity"),
                 scrub=num(r.get("RadiationDissipationRate")) if r is not None else None)
        o = agreed(o, text)
        m = re.search(r"Core Compatibility: ([^\\]+)", text)
        if m:
            o["cores"] = "LMH" if m[1].strip() == "All" else "".join(w[0] for w in re.findall("Light|Medium|Heavy", m[1]))
    return {"k": o.pop("k"), "s": o.pop("s") or 0, **keep(o)}


def cryxml(b):
    """The game's binary XML."""
    if b[:7] != b"CryXmlB":
        return ET.fromstring(b)
    _, nodes, count, attrs, n_attrs, _, _, text, _ = struct.unpack_from("<9I", b, 8)

    def word(o):
        return b[text + o:b.index(b"\0", text + o)].decode("utf-8", "replace")
    pairs = [struct.unpack_from("<2I", b, attrs + 8 * i) for i in range(n_attrs)]
    made, root = [], None
    for i in range(count):
        tag, _, na, _, parent, first, _, _ = struct.unpack_from("<2I2Hi3I", b, nodes + 28 * i)
        e = ET.Element(word(tag), {word(k): word(v) for k, v in pairs[first:first + na]})
        made.append(e)
        if parent < 0:
            root = e
        else:
            made[parent].append(e)
    return root


def variant(r, name, patch=None):
    """A vehicle file with one of its variants applied: single values by id, then whole blocks from the variant's own file."""
    m = next((m for m in r.iter("Modification") if (m.get("name") or "").lower() == (name or "").lower()), None) if name else None
    if m is None:
        return r
    by_id = {e.get("id"): e for e in r.iter() if e.get("id")}
    for x in m.iterfind("Elems/Elem"):
        if x.get("idRef") in by_id:
            by_id[x.get("idRef")].set(x.get("name"), x.get("value"))
    new = patch(m.get("patchFile")) if patch and m.get("patchFile") else None
    for block in new if new is not None else ():
        i = next((i for i, c in enumerate(r) if c.tag == block.tag and c.get("id") == block.get("id")), None)
        if i is not None:
            r[i] = block
    return r


def closed(flags, tags):
    """Is a slot out of the player's hands: locked, or kept for one ship's own part? "$uneditable" also sits on slots you can change, it says nothing."""
    return 1 if tags or "uneditable" in (flags or "").split() else 0


def holds(types):
    """The kind of part an open slot is for, only the ones a player hangs on a ship."""
    return "gun" if "WeaponGun" in types else "missile" if types & {"Missile", "Bomb"} else None


def hangs(types):
    """What else a slot for one ship's own parts takes: the nose of the Idris has guns and a torpedo launcher."""
    return {"gun"} | ({"rack"} if "MissileLauncher" in types else set())


def free(flags):
    """Does the game say outright that a player can change this slot?"""
    w = set((flags or "").split())
    return bool({"editable", "$editable"} & w) and not w & {"uneditable", "invisible"}


def vehicle_open(r):
    """Slots of a vehicle file a player can change: {slot: (name, smallest, largest, tags, kind, kinds a tag may bring)}."""
    off = {x for p in r.iter("Part") if p.get("skipPart") in ("1", "true") for x in p.iter("Part")}      # this variant has them switched off
    out = {}
    for p in r.iter("Part"):
        q = p.find("ItemPort")
        if q is not None and p not in off:
            a = {k.lower(): v for k, v in q.attrib.items()}
            types = {t.get("type") for t in q.iter("Type")}
            k = holds(types)
            if k and free(a.get("flags")) and num(a.get("maxsize")):
                out[p.get("name").lower()] = (p.get("name"), num(a.get("minsize")) or 0, num(a.get("maxsize")), a.get("requiredtags") or "", k, hangs(types))
    return out


def entity_open(c):
    """The same out of a record."""
    out = {}
    for p in c.iter("SItemPortDef"):
        types = {t.get("Type") for t in p.iter("SItemPortDefTypes")}
        k = holds(types)
        if k and free(p.get("Flags")) and num(p.get("MaxSize")):
            out[(p.get("Name") or "").lower()] = (p.get("Name"), num(p.get("MinSize")) or 0, num(p.get("MaxSize")), p.get("RequiredPortTags") or "", k, hangs(types))
    return out


def vehicle(r):
    """Mass, the strongest hull part and slot sizes out of a vehicle file."""
    parts = [(p.get("name"), num(p.get("damageMax"))) for p in r.iter("Part") if num(p.get("damageMax"))]
    slots = {}
    for p in r.iter("Part"):
        q = p.find("ItemPort")
        if q is not None:
            a = {k.lower(): v for k, v in q.attrib.items()}                # both minSize and minsize occur
            slots[p.get("name").lower()] = (num(a.get("minsize")) or 0, num(a.get("maxsize")) or 0, closed(a.get("flags"), a.get("requiredtags")))
    kg = sum(float(p.get("mass") or 0) for p in r.iter("Part"))
    return {"kg": round(kg), "hull": list(max(parts, key=lambda x: x[1])) if parts else None}, slots


def entity_ports(c):
    """The slots in a record: [name, smallest, largest, closed]."""
    return [((p.get("Name") or "").lower(), num(p.get("MinSize")) or 0, num(p.get("MaxSize")) or 0, closed(p.get("Flags"), p.get("RequiredPortTags"))) for p in c.iter("SItemPortDef")]


def tags(s):
    """"$" before a tag or flag says nothing."""
    return {x.lstrip("$").lower() for x in (s or "").split()}


def port(p):
    """What a slot says about the parts it takes, from a record or from a vehicle file."""
    a = {k.lower(): v for k, v in p.attrib.items()}
    types = [(t.get("Type") or t.get("type"), [x.get("value") for x in t.iter("Enum")] or [w for w in (t.get("subtypes") or t.get("subTypes") or t.get("SubTypes") or "").split(",") if w])
             for t in p.iter() if t.tag in ("Type", "SItemPortDefTypes")]
    return {"types": types, "lo": num(a.get("minsize")) or 0, "hi": num(a.get("maxsize")) or 0, "flags": tags(a.get("flags")),
            "need": tags(a.get("requiredtags") or a.get("requiredporttags")), "has": tags(a.get("porttags")), "shut": closed(a.get("flags"), a.get("requiredtags") or a.get("requiredporttags"))}


def fits(p, i):
    """Does an item go into a slot: type, size, and the tags each asks of the other."""
    return any(t == i["type"] and (not sub or i["sub"] in sub or i["sub"] in ("UNDEFINED", "", None)) for t, sub in p["types"]) and p["lo"] <= i["s"] <= p["hi"] and p["need"] <= i["tags"] and i["need"] <= p["has"]


def shelf(rec, loc):
    """{class: what decides where it fits} of everything a ship can carry."""
    out = {}
    for f in sorted(glob.glob(os.path.join(rec.root, "entities/scitem/ships", "**/*.xml"), recursive=True)):
        a = attach(rec.parse(f)) if "template" not in f.lower() else None
        if a is not None:
            out[cls(f)] = {"type": a.get("Type"), "sub": a.get("SubType"), "s": num(a.get("Size")) or 0, "tags": tags(a.get("Tags")), "need": tags(a.get("RequiredTags")), "name": words(rec.parse(f), loc)[0]}
    return out


def swaps(slots, items):
    """The module and turret slots a player can change, of {slot: (port, stock)}: [[slot, stock, [what fits], 1 when it can stay empty]].
    A slot that only swaps and holds nothing is out of reach, a module slot with a single part for it is no choice. A turret slot
    counts when something else than its stock turret goes in."""
    out = []
    for n, (p, stock) in sorted(slots.items()):
        module, turret = any(t == "Module" for t, _ in p["types"]), any(t == "Turret" and set(sub) & ROUND for t, sub in p["types"]) and not any(t == "WeaponGun" for t, _ in p["types"])
        if "editable" not in p["flags"] or not (module or turret) or "swaponly" in p["flags"] and not stock:
            continue
        fit = [c for c, i in items.items() if i["name"] and fits(p, i)]
        if len(fit) > 1 if module else set(fit) - {stock}:
            out.append([n, stock, fit] + [1] * ("swaponly" not in p["flags"]))
    return out


def brings(rec, f, items):
    """The slots a module comes with: [[slot, part or "", smallest, largest, 1 when closed, kind, t]]. A closed slot that only one
    part fits has that part."""
    out = []

    def walk(f, path, own, deep):
        c = rec.parse(f)
        there = {(e.get("itemPortName") or "").lower(): e for e in own or entries(c)}
        for p in c.iter("SItemPortDef"):
            q, here, e = port(p), path + (p.get("Name") or ""), there.get((p.get("Name") or "").lower())
            g = rec.of(e) if e is not None else None
            if not g and q["shut"]:
                one = [k for k, i in items.items() if i["type"] in KIND and i["need"] & q["has"] | i["tags"] & q["need"] and fits(q, i)]
                g = rec.by_name[one[0]] if len(one) == 1 else None
            t = attach(rec.parse(g)).get("Type") if g and attach(rec.parse(g)) is not None else None if g else next((k for k in OPEN if any(k == w for w, _ in q["types"])), None)
            if t not in KIND or not g and q["shut"]:
                continue
            out.append([here, cls(g) if g else "", q["lo"], q["hi"], q["shut"], KIND[t], TYPE.get(t, "")])
            if g and deep < 4 and KIND[t] not in ("gun", "utility", "missile"):
                inner = e.find("loadout/SItemPortLoadoutManualParams/entries") if e is not None else None
                walk(g, here + "/", list(inner) if inner is not None else None, deep + 1)
    walk(f, "", None, 0)
    return out


def ship(rec, f, vxml, by_tag=lambda tags, kinds: []):
    c = rec.parse(f)
    v = c.find("VehicleComponentParams")
    m = re.search(r"([^/\\]+\.xml)$", (v.get("vehicleDefinition") if v is not None else "") or "")

    def load_file(name):
        f_ = os.path.join(vxml, name)
        if not os.path.isfile(f_):
            return None
        with open(f_, "rb") as fh:
            return cryxml(fh.read())
    r = load_file(m[1]) if m else None
    r = variant(r, v.get("modification"), lambda n: load_file(n + ".xml")) if r is not None else None
    o, slots = vehicle(r) if r is not None else ({}, {})
    can = {**(vehicle_open(r) if r is not None else {}), **entity_open(c)}
    for n, *size in entity_ports(c):                 # newer slots stand in the ship's record
        if n and not slots.get(n, (0, 0))[1]:
            slots[n] = tuple(size)
    first = {(e.get("itemPortName") or "").lower(): e for e in entries(c)}
    doors = {p.get("name"): port(p.find("ItemPort")) for p in r.iter("Part") if p.find("ItemPort") is not None} if r is not None else {}
    doors.update({p.get("Name"): port(p) for p in c.iter("SItemPortDef") if p.get("Name") and not doors.get(p.get("Name"), {}).get("hi")})
    own = tags(attach(c).get("Tags") if attach(c) is not None else "") | tags(r.get("itemPortTags") if r is not None else "")
    for p in doors.values():                         # a part's own tag can be answered by the slot, what the slot asks for, or the ship
        p["has"] = p["has"] | p["need"] | own
    held = {n: rec.of(first[n.lower()]) if n.lower() in first else None for n in doors}
    o["slots"] = {first[n.lower()].get("itemPortName") if n.lower() in first else n: (p, cls(held[n]) if held[n] else "") for n, p in doors.items()}
    load, empty, fuel = [], [], {"FuelTank": 0, "QuantumFuelTank": 0}

    def walk(es, path, sizes, deep, can):
        used = {(e.get("itemPortName") or "").lower() for e in es if rec.of(e)}
        for k, (n, lo, hi, tags, kind, kinds) in can.items():       # empty when you buy the ship
            only = by_tag(tags, kinds) if tags else None
            if k not in used and (not tags or only):
                empty.append([f"{path}/{n}" if path else n, "", lo, hi, 0, kind] + ([only] if only else []))
        for e in es:
            port, g = e.get("itemPortName") or "", rec.of(e)
            here = f"{path}/{port}" if path else port
            a = attach(rec.parse(g)) if g else None
            t = a.get("Type") if a is not None else None
            if t == DOCKED:                          # a craft of its own, with its own speed, armor and guns
                continue
            if g and t in KIND:
                lo, hi, shut = sizes.get(port.lower(), (0, 0, 1))
                shut = shut or 1 * (not hi and bool(num(a.get("Size"))))        # 0 to 0 is a real slot on bikes and rovers, elsewhere it was never filled in
                only = by_tag(can[port.lower()][3], can[port.lower()][5]) if can.get(port.lower(), ("",) * 5)[4] == KIND[t] else []
                load.append([here, cls(g), lo, hi] + ([0, KIND[t], only] if len(only) > 1 and cls(g) in only else [1] * shut))
            elif g and t in fuel:
                fuel[t] += val(rec.parse(g), ".//SStandardCargoUnit", "standardCargoUnits") or 0
            elif g and t == "FlightController":
                i = rec.parse(g).find(".//IFCSParams")
                if i is not None:
                    w = i.find(".//angularVelocity")
                    o.update(scm=num(i.get("scmSpeed")), boost=num(i.get("boostSpeedForward")), max=num(i.get("maxSpeed")), turn=[num(w.get(k)) for k in "xzy"] if w is not None else None)
            elif g and t == "Armor":
                p = rec.parse(g).find("SCItemVehicleArmorParams")
                o["armor"] = val(rec.parse(g), "SHealthComponentParams", "Health")
                if p is not None:
                    o.update(sig=[num(p.get(k)) for k in ("signalInfrared", "signalElectromagnetic", "signalCrossSection")], take=damage(p.find("damageMultiplier/DamageInfo")), stop=damage(p.find(".//deflectionValue")))
            if deep < 5 and KIND.get(t) not in ("gun", "utility"):            # what sits in a gun belongs to it, nobody picks it
                own = e.find("loadout/SItemPortLoadoutManualParams/entries")
                inner = list(own) if own is not None and len(own) else entries(rec.parse(g)) if g else []
                walk(inner, here, {n: size for n, *size in entity_ports(rec.parse(g))} if g and inner else {}, deep + 1, entity_open(rec.parse(g)) if g else {})

    walk(entries(c), "", slots, 0, can)
    load += empty
    o["walk"] = pace(rec, c)
    o.update(fuel=[num(fuel["FuelTank"]), num(fuel["QuantumFuelTank"])] if any(fuel.values()) else None)
    return dict(keep(o), load=load)


def called(c):
    """The key of a ship's name in the texts. The ATLS is a suit that walks, its name stands where an item has it."""
    v = c.find("VehicleComponentParams")
    a = attach(c)
    suit = a.find("Localization") if v is None and a is not None and a.get("SubType") == "Vehicle_PowerSuit" else None
    return ((v.get("vehicleName") if v is not None else suit.get("Name") if suit is not None else "") or "").lstrip("@").lower()


def pace(rec, c):
    """[walking, running] m/s of a suit, None for a ship."""
    p = c.find("SActorComponentParams")
    f = os.path.join(rec.root, "actor/actorstanceconfig_transport_powersuit_argo_atls.xml")
    if p is None or not os.path.isfile(f):
        return None
    with open(f, encoding="utf-8", errors="replace") as fh:
        text = fh.read()
    return next((v for k, v in sorted(rec.pace.items()) if v and k in text), None) if p.get("stancesDataRecord") in text else None


def fleet(rec, loc, ships):
    """({ship: record file}, {record's class: ship} where they differ, {ship: name} of the ones not in ships). The game renamed
    records, "rsi_aurora_gs_mr" is the rsi_aurora_mr: the ship's name in the texts is what stayed."""
    files, also, names, by = {k: rec.by_name[k] for k in ships if k in rec.by_name}, {}, {}, {}
    for k in sorted(rec.by_name, key=lambda k: (len(k), k)):
        f = rec.by_name[k].replace(os.sep, "/")
        if ("/spaceships/" in f or "/groundvehicles/" in f or "/actor/actors/argo_atls" in f) and not NOT_YOURS.search(k):
            word = called(rec.parse(rec.by_name[k]))
            if loc.get(word):
                by.setdefault(word, []).append(k)
    for word, L in by.items():
        k = word[len("vehicle_name"):] if word.startswith("vehicle_name") else ""
        if k in ships and k not in files:
            files[k] = rec.by_name[L[0]]
            if L[0] not in ships:
                also[L[0]] = k
        elif k not in ships and not any(c in files for c in L):
            files[L[0]], names[L[0]] = rec.by_name[L[0]], re.sub(r"\s+", " ", loc[word]).strip()
        for c in L:                             # the executive hangars have two of a ship under one name
            if re.search(r"_exec_", c) and rec.by_name[c] not in files.values():
                files[c], names[c] = rec.by_name[c], re.sub(r"\s+", " ", loc[word]).strip()
    return files, also, names


# editions that come as a family: class ending, label (None: what the ship's name ends with), where from. The files say it: the texts of
# the ships ("Wikelo here", "Teach's Ship Shop has outfitted"), PYAM-EXHANG on the walls of the executive hangars, Battaglia's jobs
FAMILY = ((r"_collector_\w+$|_stealth$", None, "Wikelo"), (r"_exec_(\w+)$|_pyam_exec$", "Executive Hangar", "Executive Hangar"), (r"_teach$", "Teach's Special", "Teach's Ship Shop"),
          (r"_battaglia$", "Alliance", "People's Alliance"))
# and the single ones: {class: (standard, label)}
SINGLE = {"aegs_avenger_titan_renegade": ("aegs_avenger_titan", "Renegade"), "aegs_gladius_dunlevy": ("aegs_gladius", "Dunlevy"), "aegs_gladius_pir": ("aegs_gladius", "Pirate"),
          "aegs_gladius_valiant": ("aegs_gladius", "Valiant"), "aegs_sabre_comet": ("aegs_sabre", "Comet"), "anvl_carrack_expedition": ("anvl_carrack", "Expedition"),
          "anvl_hornet_f7c_wildfire": ("anvl_hornet_f7c", "Wildfire"), "anvl_hornet_f7cm_heartseeker": ("anvl_hornet_f7cm", "Heartseeker"),
          "anvl_hornet_f7cm_heartseeker_mk2": ("anvl_hornet_f7cm_mk2", "Heartseeker"), "anvl_lightning_f8c_exec": ("anvl_lightning_f8c", "Executive Edition"),
          "anvl_valkyrie_citizencon": ("anvl_valkyrie", "Liberator"), "cnou_mustang_alpha_citizencon2018": ("cnou_mustang_alpha", "CitizenCon 2948"),
          "drak_caterpillar_pirate": ("drak_caterpillar", "Pirate"), "drak_dragonfly_pink": ("drak_dragonfly", "Star Kitten"), "drak_dragonfly_yellow": ("drak_dragonfly", "Yellowjacket"),
          "krig_p72_archimedes_emerald": ("krig_p72_archimedes", "Emerald"), "orig_600i_executive": ("orig_600i_touring", "Executive Edition"), "rsi_ursa_rover_emerald": ("rsi_ursa_rover", "Fortuna"),
          **{f"argo_atls_geo_collector_grad0{n}": ("argo_atls_geo", w) for n, w in ((1, "Wikelo, Snowland"), (2, "Wikelo, Orange Line"), (3, "Wikelo, Cool Metal"))}}
BASE = {"crus_spirit_c1": "crus_c1_spirit", "anvl_hornet_f7_mk2": "anvl_hornet_f7cm_mk2"}        # standard ships with another class than their edition's

# variants the game made one ship with modules of. Their records are still in the files: {old class: (the ship, {slot: module})}
WAS = {c: ("argo_mpuv_base", {"hardpoint_module": "argo_mpuv_module_" + m}) for c, m in
       (("argo_mpuv", "1c_cargopod"), ("argo_mpuv_2951_bis", "1c_cargopod"), ("argo_mpuv_transport", "1p_passengerpod"), ("argo_mpuv_tractor", "1t_cargogrid"))}


def was(ships, of, names):
    """{old class: [the ship, {slot: module}, its old name]}, only where the ship has that slot and takes the module."""
    def takes(ship, mods):
        return ship in ships and all(any(m[0] == s and c in m[2] for m in ships[ship].get("mods", ())) and c in of for s, c in mods.items())
    return {c: [b, m, (names.get(c) or {}).get("name") or ""] for c, (b, m) in WAS.items() if takes(b, m)}


def editions(ships, title):
    """{standard class: [[class, label, where from]]}, Standard first. ships: the classes, title: {class: name in the game}."""
    out = {}
    for c in sorted(ships):
        base, label, source = (*SINGLE[c], "Wikelo" if SINGLE[c][1].startswith("Wikelo") else "") if c in SINGLE else (None, None, "")
        for end, word, who in FAMILY if not base else ():
            m = re.search(end, c)
            if m:
                base, source = BASE.get(c[:m.start()], c[:m.start()]), who
                name = title.get(c, "")
                if who == "Wikelo":
                    label = name[name.index("Wikelo"):] if "Wikelo" in name else "Executive Hangar" if "PYAM" in name else None
                    source = "Executive Hangar" if label == "Executive Hangar" else who
                else:
                    label = word
                break
        if base in ships and label and base != c:
            out.setdefault(base, []).append([c, label, source])
    for base, L in out.items():
        same = {x[1] for x in L if sum(y[1] == x[1] for y in L) > 1}
        for x in L:                                 # two of a kind: what they are built for stands in the record's name
            if x[1] in same:
                kind = "Stealth" if "stealth" in title.get(x[0] + " record", x[0]) else "Military"
                x[1] = f"{x[1]}, {kind}"
        L.sort(key=lambda x: (x[2] == "", x[2], x[1]))
        L.insert(0, [base, "Standard", ""])
    return dict(sorted(out.items()))


def shape(c):
    """The main model file of a weapon or a piece of armor."""
    g = c.find("SGeometryResourceParams//Geometry[@path]") if c is not None else None
    return g.get("path").lower() if g is not None else ""


def words(c, loc):
    """(name, description) of an item in the game, the name empty when it has no real one."""
    d = c.find("SAttachableComponentParams/AttachDef/Localization") if c is not None else None
    n, t = (loc.get((d.get(k) or "").lstrip("@").lower(), "") for k in ("Name", "Description")) if d is not None else ("", "")
    n = re.sub(r"\s+", " ", n).strip()
    return "" if "PLACEHOLDER" in n.upper() or n.startswith("@") or "_" in n else n, t


def label(text, key):
    """A line of the game's own item text: Manufacturer, Class, Grade."""
    m = re.search(rf"(?:^|\\n|\n){key}:\s*([^\\\n]+)", text)
    return m[1].strip() if m else ""


# makers without a named record of their own, the texts name them: {code: name}
MAKERS = {"QRT": "Quirinus Tech"}


def line_of(name):
    """The product line of a piece of armor: "Dust Devil" of "Dust Devil Armor Arms Dragoon". "" when the name has no word for the piece."""
    m = re.match(r"(.+?)\s+(?:Armor\s+)?(?:Helmet|Core|Arms|Legs|Backpack|Undersuit)\b", name)
    return m[1] if m else ""


def armor_makers(items, names):
    """{class: maker} of the armor the game has a maker for. items: [(class, name, text, (code, name) its record points to or None)],
    names: {code: name}. The record counts. A few point to another maker than the class and the texts of the line, those two win then.
    Without a record: the maker whose code the class begins with, else the one all other pieces of the line have. NVS is a shop."""
    own = {i[0]: names.get(i[0].split("_")[0].upper(), "") if not i[0].startswith("nvs_") else "" for i in items}
    said = {(line_of(name), own[cls]) for cls, name, text, _ in items if own[cls] and own[cls] in text and line_of(name)}
    out, lines = {}, {}
    for cls, name, text, record in items:
        if record and record[0] in names:
            maker, line = names[record[0]], line_of(name)
            if own[cls] and own[cls] != maker and maker not in text and ((line, own[cls]) in said or own[cls] in text):
                maker = own[cls]
            out[cls] = maker
            lines.setdefault(line, set()).add(maker)
    for cls, name, _, record in items:
        if cls not in out:
            known = lines.get(line_of(name), set()) if line_of(name) else set()
            maker = own[cls] or (next(iter(known)) if len(known) == 1 else "")
            if maker:
                out[cls] = maker
    return out


def texts(path):
    out = {}
    with open(path, encoding="utf-8-sig", errors="replace") as fh:
        for line in fh:
            k, _, v = line.partition("=")
            out[k.split(",")[0].strip().lower()] = v.strip()
    return out


def build(rec, loc, ships, vxml):
    known, armor = build_item_names_game.build_makers(os.path.normpath(os.path.join(rec.root, "../../..")), loc), []
    specs, seen, of, makers, worn, racks, items, more = [], {}, {}, [], {}, {}, shelf(rec, loc), {}

    def put(f, module=False):
        name, text = words(rec.parse(f), loc)
        if name == "TEST STRING NAME":
            return
        o = item(rec, f, text, module)
        if o:
            k = json.dumps(o, sort_keys=True)
            if k not in seen:
                seen[k] = len(specs)
                specs.append(o)
            m = label(text, "Manufacturer")
            if o["k"] == "armor":
                armor.append((cls(f), name, text, known.get(attach(rec.parse(f)).get("Manufacturer"))))
            if m and m not in makers:
                makers.append(m)
            row = [seen[k], name, makers.index(m) if m else -1, label(text, "Class"), label(text, "Grade")]
            while row[-1] in ("", -1):
                row.pop()
            of[cls(f)] = row
            if o["k"] == "rack":
                full = {e.get("itemPortName"): cls(rec.of(e)) for e in entries(rec.parse(f)) if rec.of(e)}      # a few come loaded, the torpedo launcher of the Idris is one
                racks[cls(f)] = [[n, lo, hi, kind] + ([full[n]] if n in full else []) for (n, lo, hi, _), kind in zip(ports(rec.parse(f)), takes(rec.parse(f))) if hi]
            on = {FIT[e.get("itemPortName")]: cls(rec.of(e)) for e in entries(rec.parse(f)) if e.get("itemPortName") in FIT and rec.of(e)} if o["k"] == "weapon" else None
            if on:
                worn[cls(f)] = on

    for folder in FOLDERS:
        for f in sorted(glob.glob(os.path.join(rec.root, "entities/scitem", folder, "**/*.xml"), recursive=True)):
            if "template" not in f.lower() and words(rec.parse(f), loc)[0]:
                put(f)
    for c, m in armor_makers(armor, {**{c: n for c, n in known.values() if n}, **MAKERS}).items():
        if m not in makers:
            makers.append(m)
        of[c] = of[c][:2] + [makers.index(m)] + of[c][3:]
    tagged, once = {}, {}

    def by_tag(tags, kinds):
        """Named parts made for a slot that asks for a tag, one per name."""
        if not tags.startswith("$") or " " in tags:
            return []
        if not tagged:
            for k in list(of):
                a = attach(rec.parse(rec.by_name[k])) if specs[of[k][0]]["k"] in ("gun", "rack") and len(of[k]) > 1 and not re.search("_lowpoly|_tsg$", k) else None
                for w in (a.get("RequiredTags") or "").split() if a is not None else ():
                    if once.setdefault((w, of[k][1]), k) == k:
                        tagged.setdefault(w.lstrip("$").lower(), []).append(k)
        return [k for k in tagged.get(tags[1:].lower(), []) if specs[of[k][0]]["k"] in kinds]
    out = {}
    files, also, names = fleet(rec, loc, ships)
    for k in sorted(files):
        o = ship(rec, files[k], vxml, by_tag)
        mods = swaps(o.pop("slots"), items)
        if not o["load"]:                       # a module or a probe
            continue
        if mods:
            o["mods"] = mods
            o.update(keep({"scu": rec.hold(files[k]) - sum(rec.cargo(rec.by_name[m[1]]).get("scu", 0) for m in mods if m[1])}))
            for c in dict.fromkeys(c for m in mods for c in [m[1], *m[2]] if c):
                if c not in more:
                    more[c] = brings(rec, rec.by_name[c], items)
                for x in [c] + [b[1] for b in more[c] if b[1]]:
                    if x not in of:
                        put(rec.by_name[x], x == c)
        out[k] = o
        if k in names:
            out[k]["name"] = names[k]
        for p in out[k]["load"]:                # parts without a name of their own that a ship still carries
            if p[1] and p[1] not in of:
                put(rec.by_name[p[1]])
    title = {}
    for k in out:
        title[k], title[k + " record"] = loc.get(called(rec.parse(files[k])), ""), cls(files[k])
    eds = editions(out, title)
    rows = sc_specs.catalog(argparse.Namespace(d={"of": of, "specs": specs}))
    other = {}
    for r in rows:
        if specs[r[5]]["k"] in ("weapon", "armor"):
            seen_ = []
            for c in [r[0]] + [s[0] for s in r[6]]:
                g = shape(rec.parse(rec.by_name[c]))
                if g not in seen_:
                    seen_.append(g)
                if seen_.index(g):
                    other[c] = seen_.index(g)
    return specs, dict(sorted(of.items())), makers, out, dict(sorted(worn.items())), racks, also, {k: v for k, v in sorted(more.items()) if v}, eds, other


def main():
    ap = argparse.ArgumentParser()
    for x in ("--dcb", "--loc", "--vxml", "--version"):
        ap.add_argument(x, required=True)
    ap.add_argument("--out", default=os.path.join(HERE, "sc_specs.json"))
    a = ap.parse_args()

    def read(name, key):
        with open(os.path.join(HERE, name), encoding="utf-8") as fh:
            return json.load(fh)[key]
    known = read("sc_ships_game.json", "ships")
    specs, of, makers, ships, worn, racks, also, more, eds, other = build(Records(a.dcb), texts(a.loc), known, a.vxml)
    with open(a.out, "w", encoding="utf-8", newline="\n") as fh:
        json.dump({"version": a.version, "fetched": datetime.date.today().isoformat(), "source": "game files", "specs": specs, "makers": makers, "of": of, "with": worn, "racks": racks, "brings": more, "also": also, "was": was(ships, of, known), "editions": eds, "model": other, "ships": ships}, fh, ensure_ascii=False, separators=(",", ":"))
    kinds = {}
    for n, *_ in of.values():
        kinds[specs[n]["k"]] = kinds.get(specs[n]["k"], 0) + 1
    print(f"{len(of)} items, {len(specs)} different, {len(ships)} ships:", ", ".join(f"{v} {k}" for k, v in sorted(kinds.items())))


if __name__ == "__main__":
    main()
