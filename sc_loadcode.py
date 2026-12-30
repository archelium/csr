"""A loadout as one line of text to give to somebody else: "CSR1-..." with the ship, the changed parts, the paint, the name and
the game version in it. No server, nothing is looked up.

CSR1- base64url( 4 bytes CRC-32 of the rest, then the raw deflate of compact JSON )
  {"o": ship, "n": name, "g": game version, "p": paint, "i": {part class: [slot, ...]}}      "" is an empty slot, a person has no "o"
WORDS primes the compression with what nearly every code holds. It belongs to CSR1 and must never change, a new one needs CSR2.

A code comes from strangers: its length, its unpacked size and every field are checked, nothing in it is used as it is.
read() keeps a part only when the slot is one of that ship and the part is in the Catalog, and says what it left out."""
import base64
import binascii
import json
import re
import struct
import zlib

HEAD = "CSR1-"
LONG = 6000                 # characters of a code, a capital ship with every part changed stays under 3,000
WIDE = 40000                # bytes of what is in it
SLOTS = 600
NAME = 60
WORDS = (b'{"o":"rsi_misc_drak_crus_anvl_aegs_orig_argo_tmbl_mrai_gama_vncl_espr_krig_cnou_","n":"","g":"5.0.205-LIVE.","p":"Paint_","i":{"":['
         b'"hardpoint_shield_generator_left","hardpoint_shield_generator_right","hardpoint_power_plant_left","hardpoint_power_plant_right","hardpoint_cooler_left",'
         b'"hardpoint_cooler_right","hardpoint_quantum_drive","hardpoint_radar","hardpoint_missilerack_left_wing/missile_01_attach","/missile_02_attach","hardpoint_turret_'
         b'top/hardpoint_class_2","hardpoint_gun_nose/hardpoint_class_2","hardpoint_weapon_left/hardpoint_class_2","hardpoint_weapon_right/hardpoint_class_2"],'
         b'"mrck_s03_behr_":["misl_s02_ir_fski_ignite":["qdrv_wetk_s01_":["cool_jspn_s01_scitem":["powr_amrs_s01_scitem":["shld_godi_s01_scitem":["'
         b'gats_ballisticgatling_s3":["klwe_laserrepeater_s3":["behr_lasercannon_s4":["')
_CLS, _SLOT, _PAINT = re.compile(r"[a-z0-9_\-.]{1,120}\Z"), re.compile(r"[A-Za-z0-9_\-./ ]{1,200}\Z"), re.compile(r"[A-Za-z0-9_\-]{1,120}\Z")
_GAME = re.compile(r"[0-9A-Za-z.\-]{1,40}\Z")


class Bad(ValueError):
    """The text is no code of ours. Its message is for the player."""


def _name(s):
    return " ".join("".join(c if c.isprintable() else " " for c in str(s or "")).split())[:NAME]


def write(d):
    """The code of a loadout as sc_loadouts keeps it."""
    parts = {}
    for slot, x in sorted((d.get("items") or {}).items()):
        parts.setdefault(x["c"], []).append(slot)
    o = {"o": d.get("of") or "", "n": _name(d.get("name")), "g": d.get("game") or "", "p": (d.get("look") or {}).get("paint") or "", "i": parts}
    raw = json.dumps({k: v for k, v in o.items() if v}, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    z = zlib.compressobj(9, zlib.DEFLATED, -15, 9, zlib.Z_DEFAULT_STRATEGY, WORDS)
    b = z.compress(raw) + z.flush()
    return HEAD + base64.urlsafe_b64encode(struct.pack(">I", zlib.crc32(b)) + b).decode().rstrip("=")


def unpack(text):
    """What is in a code, checked for shape only."""
    t = re.sub(r"\s+", "", text) if isinstance(text, str) and len(text) <= 2 * LONG else ""
    m = re.match(r"CSR(\d{1,3})-", t, re.I)
    if not m:
        raise Bad("This is not a CSR loadout code.")
    if m[1] != "1":
        raise Bad("This code needs a newer version of CSR.")
    body = t[m.end():]
    if len(t) > LONG or not re.fullmatch(r"[A-Za-z0-9_\-]+", body):
        raise Bad("This code is damaged.")
    try:
        b = base64.urlsafe_b64decode(body + "=" * (-len(body) % 4))
        if len(b) < 6 or struct.unpack(">I", b[:4])[0] != zlib.crc32(b[4:]):
            raise Bad("This code is damaged. Copy all of it.")
        z = zlib.decompressobj(-15, WORDS)
        raw = z.decompress(b[4:], WIDE)
        if not z.eof or z.unused_data:
            raise Bad("This code is damaged.")
        d = json.loads(raw.decode("utf-8"))
    except (binascii.Error, zlib.error, ValueError, RecursionError) as e:
        raise e if isinstance(e, Bad) else Bad("This code is damaged.") from None
    if not isinstance(d, dict) or not isinstance(d.get("i", {}), dict):
        raise Bad("This code is damaged.")
    items = {}
    for c, slots in d.get("i", {}).items():
        if (c and not _CLS.match(c)) or not isinstance(slots, list) or not all(isinstance(s, str) and _SLOT.match(s) for s in slots):
            raise Bad("This code is damaged.")
        items.update((s, c) for s in slots)
    of, paint, game = (d.get(k, "") for k in "opg")
    if len(items) > SLOTS or not all(isinstance(v, str) for v in (of, paint, game, d.get("n", ""))) or (of and not _CLS.match(of)):
        raise Bad("This code is damaged.")
    return {"kind": "ship" if of else "person", "of": of, "name": _name(d.get("n")) or "Loadout", "game": game if _GAME.match(game) else "",
            "paint": paint if _PAINT.match(paint) else "", "items": items}


def _modules(ship, items, have, brings):
    """The slots of a ship with the modules a code puts in: theirs instead of those of the ones they replace."""
    have = dict(have)
    for slot, stock, fit, *_ in ship.get("mods", ()):
        c = items.get(slot, stock).lower()
        if c != stock:
            have = {k: v for k, v in have.items() if not k.startswith(slot + "/")}
            have.update({f"{slot}/{b[0]}": b[1] for b in brings.get(c, ()) if c in fit})
        have[slot] = stock
    return have


GEAR = {"helmet", "core", "arms", "legs", "undersuit", "backpack", "p", "s", "a"} | {f"{k}/{a}" for k in "psa" for a in "obu"}


def read(text, specs, paints=lambda ship: None):
    """({kind, of, name, game, items, look}, what was left out: [[slot, class]]). specs: sc_specs.json, paints(ship): the tags it has, None
    when that isn't known."""
    d = unpack(text)
    ships, of, also = specs["ships"], d["of"].lower(), specs.get("also") or {}
    of = also.get(of, of)
    was = (specs.get("was") or {}).get(of) if d["kind"] == "ship" else None
    if was:                                          # a variant that is one ship with modules now
        of, d["items"] = was[0], {**was[1], **d["items"]}
    if d["kind"] == "ship" and of not in ships:
        raise Bad("This ship is not in your Catalog.")
    have = {p[0]: p[1] for p in ships[of]["load"]} if d["kind"] == "ship" else dict.fromkeys(GEAR)
    if d["kind"] == "ship":
        have = _modules(ships[of], d["items"], have, specs.get("brings") or {})
    lower = {k.lower(): k for k in have}
    items, out = {}, []
    mods = {m[0]: m for m in ships[of].get("mods", ())} if d["kind"] == "ship" else {}

    def known(s, c):
        """A module slot takes only its own modules."""
        return c in mods[s][2] or c == mods[s][1] or not c and len(mods[s]) > 3 if s in mods else not c or c in specs["of"]

    def rack(slot):
        """A missile slot of a rack: the ship's own, or one of a rack this code puts there."""
        up, _, last = slot.rpartition("/")
        host = d["items"].get(up, have.get(lower.get(up.lower())) if up.split("/")[0] in mods else None)
        return bool(host) and any(p[0].lower() == last.lower() for p in specs["racks"].get(host, ()))
    for slot, c in d["items"].items():
        c, s = c.lower(), lower.get(slot.lower()) or (slot if rack(slot) else None)
        if s and known(s, c):
            items[s] = {"c": c}
        else:
            out.append([slot, c])
    tags = paints(of) if d["kind"] == "ship" else []
    look = {"paint": d["paint"]} if d["paint"] and (tags is None or d["paint"] in tags) else {}
    if d["paint"] and not look:
        out.append(["paint", d["paint"]])
    return {"kind": d["kind"], "of": of, "name": d["name"], "game": d["game"], "items": items, "look": look}, out
