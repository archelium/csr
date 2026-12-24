"""Armor ratings from the game files, for Kestrel's suit rating and radiation estimate.

  python tools/build_gear_game.py [D:/SC-Extract/dcb] [D:/SC-Extract/loc/Data/Localization/english/global.ini]

Reads the armor item records of the converted Game2.dcb (unforge) and the numbers in their item
descriptions (global.ini). Writes sc_gear_game.json:
  {"gear": {class lowercased: [slot, weight, temp min, temp max, radiation REM, carry uSCU, ports, weapons, size]}}
ports: counts of the item's own attach ports {mag, gren, med, oxy, util, bp, side}, bp = largest backpack size.
weapons: [[Primary|Secondary, max size]] from wep_stocked_3 / wep_stocked_2. size: the item's own size (backpacks).
CSR sends Kestrel only the pieces you are wearing. Developer tool, not part of the app."""
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools"))
from build_item_names_game import load_ini  # noqa: E402

PORT_RE = re.compile(r'<SItemPortDef\b[^>]*?\sName="([A-Za-z_]+?)(?:_(\d+))?"[^>]*')
MAX_RE = re.compile(r'\sMaxSize="(\d+)"')
SIZE_RE = re.compile(r'<AttachDef\b[^>]*\bSize="(\d+)"')
PORTS = {"magazine_attach": "mag", "grenade_attach": "gren", "medPen_attach": "med", "oxyPen_attach": "oxy",
         "utility_attach": "util", "wep_sidearm": "side"}


def ports(s):
    """attach ports of one item record: counts, backpack size, stocked weapon slots"""
    out, weap = {}, []
    for m in PORT_RE.finditer(s):
        name, num, tag = m.group(1), m.group(2), m.group(0)
        mx = MAX_RE.search(tag)
        mx = int(mx.group(1)) if mx else None
        if name in PORTS:
            out[PORTS[name]] = out.get(PORTS[name], 0) + 1
        elif name == "backpack":
            out["bp"] = max(out.get("bp", 0), mx or 0)
        elif name == "wep_stocked" and num in ("2", "3"):
            weap.append(["Primary" if num == "3" else "Secondary", mx])
    weap.sort(key=lambda w: w[0] != "Primary")
    return out, weap


DEF_RE = re.compile(r'<AttachDef\b[^>]*\bType="Char_Armor_(\w+)"[^>]*\bSubType="(\w*)"')
DESC_RE = re.compile(r'<Localization\b[^>]*\bDescription="@([^"]+)"')
SLOTS = {"Helmet": "helmet", "Torso": "core", "Arms": "arms", "Legs": "legs", "Undersuit": "undersuit",
         "Backpack": "backpack"}
NUM = r"(-?[\d.,]+)"


def ratings(text):
    t = re.search(r"Temp\. Rating:\s*" + NUM + r"\s*/\s*" + NUM, text)
    r = re.search(r"Radiation Protection:\s*" + NUM, text)
    c = re.search(r"Carrying Capacity:\s*" + NUM + r"\s*([Kk]?)", text)
    num = lambda s: float(s.replace(",", ""))
    carry = None
    if c:
        carry = num(c.group(1))
        # some texts drop the K ("8.0 uSCU" on a heavy core)
        if c.group(2) or carry < 1000:
            carry *= 1000
    return [int(num(t.group(1))) if t else None, int(num(t.group(2))) if t else None,
            int(num(r.group(1))) if r else None, int(carry) if carry is not None else None]


def build(dcb, ini):
    loc, out = load_ini(ini), {}
    root = os.path.join(dcb, "libs/foundry/records/entities/scitem/characters/human")
    for f in glob.glob(os.path.join(root, "**", "*.xml"), recursive=True):
        with open(f, encoding="utf-8", errors="replace") as fh:
            s = fh.read()
        d, k = DEF_RE.search(s), DESC_RE.search(s)
        if not d or not k or d.group(1) not in SLOTS:
            continue
        r = ratings(loc.get(k.group(1).lower(), ""))
        if any(v is not None for v in r):
            w = d.group(2)[:1].upper()
            pt, wp = ports(s)
            sz = SIZE_RE.search(s)
            out[os.path.splitext(os.path.basename(f))[0].lower()] = ([SLOTS[d.group(1)], w if w in "LMH" and w else None] + r
                                                                    + [pt, wp, int(sz.group(1)) if sz else None])
    return out


if __name__ == "__main__":
    dcb = sys.argv[1] if len(sys.argv) > 1 else "D:/SC-Extract/dcb"
    ini = sys.argv[2] if len(sys.argv) > 2 else "D:/SC-Extract/loc/Data/Localization/english/global.ini"
    gear = build(dcb, ini)
    with open(os.path.join(HERE, "sc_gear_game.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump({"gear": dict(sorted(gear.items()))}, fh, separators=(",", ":"))
    print(len(gear), "pieces")
