"""Item display names from the game files, for classes the SC-Wiki item API doesn't list.

  python tools/build_item_names_game.py [D:/SC-Extract/dcb] [D:/SC-Extract/loc/Data/Localization/english/global.ini]

Reads every item record under the converted Game2.dcb (unforge) libs/foundry/records/entities/scitem,
takes its <Localization Name="@key"> and looks the key up in global.ini (unp4k). Writes
sc_item_names_game.json {class lowercased: display name} with only the classes missing from
sc_item_names.json, so the wiki keeps the last word. sc_names.ItemIndex fills gaps from it.
5.0 added armor sets and guns (Morozov-SH First Legion, Model-K2 Rifle...) the wiki didn't have yet."""
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOC_RE = re.compile(r'<Localization\b[^>]*\bName="@([^"]+)"')
BAD = ("LOC_UNINITIALIZED", "LOC_EMPTY", "LOC_PLACEHOLDER")


def load_ini(path):
    out = {}
    with open(path, encoding="utf-8-sig", errors="replace") as fh:
        for ln in fh:
            k, sep, v = ln.rstrip("\r\n").partition("=")
            if sep:
                out[k.split(",", 1)[0].strip().lower()] = v.strip()
    return out


def build(dcb, ini):
    loc = load_ini(ini)
    records = os.path.join(dcb, "libs", "foundry", "records", "entities", "scitem")
    out = {}
    for f in glob.glob(os.path.join(records, "**", "*.xml"), recursive=True):
        cls = os.path.basename(f)[:-4].lower()
        with open(f, encoding="utf-8", errors="replace") as fh:
            m = LOC_RE.search(fh.read(20000))
        if not m or any(b in m.group(1) for b in BAD):
            continue
        name = loc.get(m.group(1).lower(), "")
        if not name or "PLACEHOLDER" in name.upper() or name.startswith("@"):
            continue
        out[cls] = re.sub(r"\s+", " ", name.replace("\\n", " ")).strip()
    return out


def main():
    dcb = sys.argv[1] if len(sys.argv) > 1 else r"D:\SC-Extract\dcb"
    ini = sys.argv[2] if len(sys.argv) > 2 else r"D:\SC-Extract\loc\Data\Localization\english\global.ini"
    game = build(dcb, ini)
    with open(os.path.join(HERE, "sc_item_names.json"), encoding="utf-8") as fh:
        wiki = json.load(fh)["names"]
    missing = {k: v for k, v in sorted(game.items()) if k not in wiki}
    with open(os.path.join(HERE, "sc_item_names_game.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump({"source": "LIVE game files", "names": missing}, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"{len(game)} named items in the game files, {len(missing)} missing from the wiki table")


if __name__ == "__main__":
    main()
