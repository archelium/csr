"""Lists wearables, personal weapons and attachments in the game files that sc_specs.json doesn't have, with the reason. Run it after a patch.

    python tools/check_items.py --dcb <folder with libs/> --loc <global.ini> [--all]

The first block is what needs a look: named items nobody left out on purpose. It should be empty, the exit code is 1 when it isn't.
--all lists the rest too, not only how many there are. Reads only, writes nothing."""
import argparse
import glob
import json
import os
import re
import sys
from concurrent.futures import ProcessPoolExecutor

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(HERE, "tools"))
from build_specs import texts  # noqa: E402

KINDS = ("Char_Armor_", "Char_Clothing_", "WeaponPersonal", "WeaponAttachment")
PARTS = ("Barrel", "FiringMechanism", "PowerArray", "Ventilation")
ATTACH = re.compile(r"<AttachDef\b[^>]*>")
WORDS = re.compile(r"<Localization\b[^>]*>")


def field(tag, key):
    m = re.search(rf'\b{key}="([^"]*)"', tag)
    return m[1] if m else ""


def record(path):
    """(class, type, sub type, key of the name, path) of an item record, None for anything else."""
    with open(path, encoding="utf-8", errors="replace") as fh:
        text = fh.read()
    a = ATTACH.search(text)
    if not a or not field(a[0], "Type").startswith(KINDS):
        return None
    w = WORDS.search(text, a.end())
    return os.path.basename(path)[:-4].lower(), field(a[0], "Type"), field(a[0], "SubType"), field(w[0], "Name").lstrip("@").lower() if w else "", path.replace("\\", "/")


def reason(cls, kind, sub, name, path):
    """Why an item is not in sc_specs.json. "" when nothing explains it."""
    if name == "TEST STRING NAME" or re.search(r"template|_test\b|_test_|mannequin", cls):
        return "test or template"
    if cls.startswith("invisible_"):
        return "invisible"
    if re.match(r"sw_", cls):
        return "base record without a model"
    if not name or "PLACEHOLDER" in name.upper() or name.startswith(("@", "PH -")) or "_" in name:
        return "part of a ship gun" if kind == "WeaponAttachment" and sub in PARTS else "no name in the game"
    if kind.startswith("Char_Clothing_"):
        return "clothing, not in the Catalog"
    if "/carryables/" in path:
        return "light stick or other thing to carry"
    return ""


def missing(rows, loc, known):
    """{reason: [(class, type, name)]} of the records that known lacks."""
    out = {}
    for cls, kind, sub, key, path in rows:
        if cls not in known:
            name = re.sub(r"\s+", " ", loc.get(key, "")).strip()
            out.setdefault(reason(cls, kind, sub, name, path), []).append((cls, kind, name))
    return {k: sorted(v) for k, v in sorted(out.items())}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dcb", required=True)
    ap.add_argument("--loc", required=True)
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()
    files = glob.glob(os.path.join(a.dcb, "libs/foundry/records/entities/scitem/**/*.xml"), recursive=True)
    if not files:
        raise SystemExit("No item records in " + a.dcb)
    with ProcessPoolExecutor() as pool:
        rows = [r for r in pool.map(record, files, chunksize=200) if r]
    with open(os.path.join(HERE, "sc_specs.json"), encoding="utf-8") as fh:
        known = json.load(fh)["of"]
    out = missing(rows, texts(a.loc), known)
    open_ = out.pop("", [])
    print(f"{len(rows)} items, {len(open_)} missing without a reason")
    for r in open_:
        print("  ", *r, sep="  ")
    for why, items in out.items():
        print(f"{len(items):5}  {why}")
        for r in items if a.all else ():
            print("         ", *r, sep="  ")
    return 1 if open_ else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
