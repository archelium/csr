"""Technical specs of ships, ship guns, parts, personal weapons, attachments and armor, and what a loadout adds up to.
The data is sc_specs.json, made by tools/build_specs.py from the game's files.

  specs: [{...}], each one once. of: {class lowercased: number}. ships: {class lowercased: {...}}
  k kind (KINDS), s size, hp, kg, use power segments, em, ir
  gun, weapon: dmg and boom by type, drop [metres without loss, loss a metre, least], v m/s, range m, modes, mag rounds, cap shots, regen shots/s
  modes: m name, rpm, x hits a shot, n shots a burst, wait s, charge s, full damage factor when charged, dps for beams
  armor: slot, w weight, cut % taken off by type, temp [low, high], rad REM, scrub REM/s, cores that a backpack fits
  ship: scm, boost, max m/s, turn [pitch, yaw, roll], kg, hull [part, HP], armor HP, take and stop by damage type, sig [ir, em, cross section], fuel, load
  load: [[slot, stock class or "", smallest size, largest size]]
Damage types: p physical, e energy, d distortion, t thermal, b biochemical, s stun."""
import json
import os

NAME = "sc_specs.json"
KINDS = ("gun", "missile", "rack", "mount", "shield", "power", "cooler", "quantum", "radar", "life", "weapon", "attachment", "magazine", "armor")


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
                ok = isinstance(d["ships"], dict) and all(0 <= i < len(d["specs"]) for i in d["of"].values())
            except (OSError, ValueError, KeyError, TypeError):
                ok = False
            self._d = d if ok else {"specs": [], "of": {}, "ships": {}}
        return self._d

    def of(self, cls):
        n = self.d["of"].get(str(cls or "").lower())
        return None if n is None else self.d["specs"][n]

    def ship(self, cls):
        return self.d["ships"].get(str(cls or "").lower())

    @staticmethod
    def shot(x):
        """Damage of one trigger pull in the first firing mode, direct hits."""
        m = (x.get("modes") or [{}])[0]
        return sum(x.get("dmg", {}).values()) * m.get("x", 1)

    @classmethod
    def dps(cls, x):
        """Peak damage a second in the first mode. None for bursts and charged shots: their pauses are not checked in the game."""
        m = (x.get("modes") or [{}])[0]
        if m.get("m") == "beam":
            return sum(m.get("dps", {}).values()) or None
        if m.get("m") not in ("single", "auto") or not x.get("dmg"):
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


def default_path(folder):
    return os.path.join(folder, NAME)
