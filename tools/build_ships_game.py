"""Writes sc_ships_game.json: ship names, makers and roles from the game's own localization, for
hulls the RSI ship matrix doesn't list yet (5.0's Origin M60). CSR only uses an entry when the
matrix has no match for that exact class.

  py -3 tools/build_ships_game.py --loc D:/SC-Extract/loc/Data/Localization/english/global.ini

Reads vehicle_Name<CLASS> and the "Manufacturer:" / "Focus:" lines of vehicle_Desc<CLASS>.
The name drops the maker, the matrix style ("M60", not "Origin M60").
Developer tool, not part of the app.
"""
import argparse
import json
import os
import re
import sys
import urllib.parse
import urllib.request

WIKI_API = "https://starcitizen.tools/api.php"
UA = {"User-Agent": "CSR ship-name tool (github.com/archelium/csr)"}
# maker prefixes the wiki drops from page titles
PREFIX = re.compile(r"^(C\.O\.|HM6|CHCO|KRF|GRIN|Esperia|Vanduul|Grey's|Anvil|Argo|Aegis|Drake|MISC|Origin|RSI)\s+")


def _existing(titles):
    """{title: page it lands on} for the titles with a wiki page (redirects followed)."""
    out = {}
    titles = [t for t in dict.fromkeys(titles) if t]
    for i in range(0, len(titles), 50):
        chunk = titles[i:i + 50]
        q = urllib.parse.urlencode({"action": "query", "format": "json", "redirects": 1, "titles": "|".join(chunk)})
        d = json.loads(urllib.request.urlopen(urllib.request.Request(WIKI_API + "?" + q, headers=UA), timeout=30).read())
        hop = {r["from"]: r["to"] for r in d["query"].get("normalized", []) + d["query"].get("redirects", [])}
        real = {pg["title"] for pg in d["query"]["pages"].values() if "missing" not in pg and "invalid" not in pg}
        for t in chunk:            # several names can redirect to one page: follow each forward
            x = t
            for _ in range(4):
                x = hop.get(x, x)
            if x in real:
                out[t] = x
    return out


def _candidates(name):
    """The name, then without a maker prefix, then shorter and shorter: a variant
    ("Corsair PYAM Exec", "F8C Lightning Wikelo War Special") falls back to its hull."""
    base = PREFIX.sub("", name).replace(" w/C8X", "")
    out = [name, base]
    words = base.split()
    for k in range(len(words) - 1, 0, -1):
        out.append(" ".join(words[:k]))
    return list(dict.fromkeys(c for c in out if c))


# the rules land these on the wrong page: the wiki redirects "Advocacy Avenger" to the
# organisation, "GRIN Mining Bot" falls back to the generic Mining page
WIKI_PIN = {"Advocacy Avenger": "Avenger Stalker", "GRIN Mining Bot": "Greycat Industrial",
            "Mercury 2951 BIS": "Mercury Star Runner",    # "Mercury" is a disambiguation page
            "Cutlass 2949 Best In Show Edition": "Cutlass Black",
            "Hornet F7A Mk II PYAM Exec": "F7A Hornet Mk II"}


def wiki_titles(names):
    """{name: wiki page title} for names whose own title isn't a page, worked out in two
    rounds of lookups. A name with no page on any candidate is left out."""
    cands = {n: _candidates(n) for n in names}
    found = _existing([c for cs in cands.values() for c in cs])
    out = {}
    for n, cs in cands.items():
        # a real page beats a category page (no lead image), when both are on offer
        hits = [found[c] for c in cs if c in found]
        hit = next((h for h in hits if not h.startswith("Category:")), hits[0] if hits else None)
        if hit and hit != n:
            out[n] = hit
    out.update({n: t for n, t in WIKI_PIN.items() if n in cands})
    return out

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "..", "sc_ships_game.json")
NAME = re.compile(r"^vehicle_Name([A-Za-z]{3,5}_[A-Za-z0-9_]+?)(_short)?=(.*)$")
DESC = re.compile(r"^vehicle_Desc([A-Za-z]{3,5}_[A-Za-z0-9_]+?)=(.*)$")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--loc", required=True)
    ap.add_argument("--no-wiki", action="store_true", help="skip the wiki title lookups (network)")
    a = ap.parse_args()
    full, short, desc = {}, {}, {}
    with open(a.loc, encoding="utf-8-sig", errors="replace") as fh:
        for line in fh:
            line = line.rstrip("\n")
            m = NAME.match(line)
            if m:
                (short if m.group(2) else full)[m.group(1).lower()] = m.group(3).strip()
                continue
            m = DESC.match(line)
            if m:
                desc[m.group(1).lower()] = m.group(2)
    out = {}
    for key, nm in sorted(full.items()):
        nm = nm.replace("\\n", " ").strip()      # one name carries a literal \\n (CSV-SM)
        if not nm or nm.startswith("@") or "PLACEHOLDER" in nm.upper():
            continue
        d = desc.get(key, "").replace("\\n", "\n")
        man = re.search(r"Manufacturer:\s*([^\n]+)", d)
        focus = re.search(r"Focus:\s*([^\n]+)", d)
        man = man.group(1).strip() if man else ""
        # the full name minus the maker, the matrix and wiki style ("Origin M60" -> "M60").
        # The _short names are HUD abbreviations ("Constltn. MkIV Andr."), never used.
        name = nm
        lead = nm.split(" ", 1)
        if len(lead) == 2 and man and (lead[0].lower() == man.split()[0].lower()
                                        or lead[0].upper() == key.split("_")[0].upper()):
            name = lead[1]
        out[key] = {"name": name, "full": nm, "man": man, "focus": focus.group(1).strip() if focus else ""}
    if not a.no_wiki:
        titles = wiki_titles(sorted({v["name"] for v in out.values()}))
        for v in out.values():
            if v["name"] in titles:
                v["wiki"] = titles[v["name"]]
    with open(OUT, "w", encoding="utf-8") as fh:
        json.dump({"source": "global.ini vehicle_Name / vehicle_Desc", "ships": out}, fh,
                  ensure_ascii=False, separators=(",", ":"))
    print("%d ships -> %s" % (len(out), OUT))


if __name__ == "__main__":
    sys.exit(main())
