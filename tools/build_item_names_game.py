"""Item display names from the game files, for classes the SC-Wiki item API doesn't list.

  python tools/build_item_names_game.py [D:/SC-Extract/dcb] [D:/SC-Extract/loc/Data/Localization/english/global.ini]

Reads every item record under the converted Game2.dcb (unforge) libs/foundry/records/entities/scitem,
takes its <Localization Name="@key"> and looks the key up in global.ini (unp4k). Writes
sc_item_names_game.json {class lowercased: display name} with only the classes missing from
sc_item_names.json, so the wiki keeps the last word. sc_names.ItemIndex fills gaps from it.
5.0 added armor sets and guns (Morozov-SH First Legion, Model-K2 Rifle...) the wiki didn't have yet.

Each item's maker comes from its Manufacturer="<guid>" reference, resolved against
libs/foundry/records/scitemmanufacturer. "makers" holds {class: maker code} for the classes
written here, "man" holds {maker code: maker name}."""
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOC_RE = re.compile(r'<Localization\b[^>]*\bName="@([^"]+)"')
BAD = ("LOC_UNINITIALIZED", "LOC_EMPTY", "LOC_PLACEHOLDER")
MAN_RE = re.compile(r'\bManufacturer="([0-9a-f-]{36})"')
REF_RE = re.compile(r'\bCode="([^"]*)"[^>]*\b__ref="([0-9a-f-]{36})"')
NO_MAKER = ("", "UNKN", "PLACEHOLDER", "NONE", "GEND", "GENF")   # GEND/GENF: generic "Consumable"


def load_ini(path):
    out = {}
    with open(path, encoding="utf-8-sig", errors="replace") as fh:
        for ln in fh:
            k, sep, v = ln.rstrip("\r\n").partition("=")
            if sep:
                out[k.split(",", 1)[0].strip().lower()] = v.strip()
    return out


def _loc_name(loc, key):
    name = loc.get(key.lower(), "")
    if not name or "PLACEHOLDER" in name.upper() or name.startswith("@"):
        return ""
    return re.sub(r"\s+", " ", name.replace("\\n", " ")).strip()


def build_makers(dcb, loc):
    """{record guid: (code, name)} for every SCItemManufacturer record."""
    out = {}
    root = os.path.join(dcb, "libs", "foundry", "records", "scitemmanufacturer")
    for f in glob.glob(os.path.join(root, "**", "*.xml"), recursive=True):
        with open(f, encoding="utf-8", errors="replace") as fh:
            head = fh.read(4000)
        m = REF_RE.search(head)
        if not m or m.group(1).upper() in NO_MAKER:
            continue
        n = LOC_RE.search(head)
        name = _loc_name(loc, n.group(1)) if n and not any(b in n.group(1) for b in BAD) else ""
        name = re.sub(r"^PH\s+", "", name)        # CIG marks a temporary name with "PH "
        out[m.group(2)] = (m.group(1).upper(), name)
    return out


def build(dcb, ini, makers_out=None):
    """{class: display name}. With makers_out, also fills it with {class: (code, name)}."""
    loc = load_ini(ini)
    mk = build_makers(dcb, loc) if makers_out is not None else {}
    records = os.path.join(dcb, "libs", "foundry", "records", "entities", "scitem")
    out = {}
    for f in glob.glob(os.path.join(records, "**", "*.xml"), recursive=True):
        cls = os.path.basename(f)[:-4].lower()
        with open(f, encoding="utf-8", errors="replace") as fh:
            text = fh.read(20000)
        m = LOC_RE.search(text)
        if not m or any(b in m.group(1) for b in BAD):
            continue
        name = _loc_name(loc, m.group(1))
        if not name:
            continue
        out[cls] = name
        if makers_out is not None:
            ref = MAN_RE.search(text)
            if ref and ref.group(1) in mk:
                makers_out[cls] = mk[ref.group(1)]
    return out


def wiki_spelling(makers, meta):
    """{maker code: the wiki's name for it}, from the classes both sides give a maker for.
    The wiki writes "Musashi Industrial and Starflight Concern", the game "... & ...".
    Most common pairing wins."""
    from collections import Counter
    votes = {}
    for cls, (code, _name) in makers.items():
        w = (meta.get(cls) or ["", "", ""])[2]
        if w and w.lower() != "consumable":
            votes.setdefault(code, Counter())[w] += 1
    return {c: v.most_common(1)[0][0] for c, v in votes.items()}


def main():
    dcb = sys.argv[1] if len(sys.argv) > 1 else r"D:\SC-Extract\dcb"
    ini = sys.argv[2] if len(sys.argv) > 2 else r"D:\SC-Extract\loc\Data\Localization\english\global.ini"
    makers = {}
    game = build(dcb, ini, makers)
    with open(os.path.join(HERE, "sc_item_names.json"), encoding="utf-8") as fh:
        table = json.load(fh)
    wiki, meta = table["names"], table.get("meta") or {}
    missing = {k: v for k, v in sorted(game.items()) if k not in wiki}
    # a maker for every class the wiki has no maker for
    need = sorted(k for k in makers if k in missing or not (meta.get(k) or ["", "", ""])[2])
    by_cls = {k: makers[k][0] for k in need}
    man = {c: n for c, n in sorted(set(makers[k] for k in need)) if n and n != c}
    man.update((c, n) for c, n in wiki_spelling(makers, meta).items() if c in man)
    with open(os.path.join(HERE, "sc_item_names_game.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump({"source": "LIVE game files", "names": missing, "makers": by_cls, "man": man},
                  fh, ensure_ascii=False, separators=(",", ":"))
    print(f"{len(game)} named items in the game files, {len(missing)} missing from the wiki table, "
          f"{len(by_cls)} with a maker")


if __name__ == "__main__":
    main()
