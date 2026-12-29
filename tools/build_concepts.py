"""Builds sc_concepts.json: the ships RSI has announced that are not in the game, for their pages in the Catalog.

    python tools/build_concepts.py [--pics OUT] [--cut DIR] [--matrix FILE]

Needs the network. Name, maker, role, size, crew, cargo and the picture are RSI's ship matrix, the state of production is the
one starcitizen.tools gives, the loaner is api.star-citizen.wiki's (RSI's loaner list). What RSI leaves empty or at 0 is left out.
A ship that sc_specs.json has is in the game files and gets no page here, so run this again after tools/build_specs.py.
--pics: also writes the pictures and their index.json, for tools/build_assets.py OUT --add --pics OUT.
--cut: a folder with KEY.png, ships cut out on a transparent background. They replace RSI's picture.

sc_concepts.json: {"fetched", "ships": {key: {name, maker, role, size, dim [length, width, height] m, crew [least, most], scu,
state "In Concept" or "In Production", loaner [ship class], url}}}. key: maker's code and name, like a class of the game."""
import argparse
import datetime
import io
import json
import os
import re
import time
import urllib.error
import urllib.parse
import urllib.request
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MATRIX = "https://robertsspaceindustries.com/ship-matrix/index"
API = "https://api.star-citizen.wiki/api/v3/vehicles/"
WIKI = "https://starcitizen.tools/api.php?action=query&format=json&prop=revisions&rvprop=content&rvslots=main&redirects=1&titles="
UA = {"User-Agent": "CSR data build", "Accept": "application/json"}
# loaners the wiki names shorter than the game does
SHORT = {"defender": "banu_defender", "c2 hercules": "crus_starlifter_c2", "mpuv cargo": "argo_mpuv", "idris-p": "aegs_idris_p", "cyclone": "tmbl_cyclone",
         "arrow": "anvl_arrow", "nomad": "cnou_nomad", "polaris": "rsi_polaris", "carrack": "anvl_carrack"}


def fetch(url, tries=3):
    for i in range(tries):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=60) as r:
                return r.read()
        except OSError:
            if i == tries - 1:
                raise
            time.sleep(2 * (i + 1))


def key(code, name):
    return re.sub(r"[^a-z0-9]+", "_", f"{code} {name}".lower()).strip("_")


def plain(s):
    return re.sub(r"[^a-z0-9]+", " ", str(s or "").lower()).strip()


def words(role):
    """RSI's " / " between two roles as a comma."""
    return ", ".join(w.strip() for w in str(role or "").split("/") if w.strip())


def state(text):
    """The state of production in a wiki page's own box."""
    m = re.search(r"\|\s*productionstate\s*=\s*([^\n|<]*)", text or "")
    return "In Production" if m and re.search(r"active production", m[1], re.I) else "In Concept"


def number(v):
    try:
        f = float(v or 0)
    except (TypeError, ValueError):
        return None
    return (int(f) if f == int(f) else f) or None


def ship(x, page, loaners, classes):
    """One entry of the list. x: RSI's, page: the wiki page's text, loaners: names, classes: {plain name: class}."""
    dim = [number(x.get(k)) for k in ("length", "beam", "height")]
    crew = [n for n in (number(x.get("min_crew")), number(x.get("max_crew"))) if n]
    out = {"name": x["name"].strip(), "maker": x["manufacturer"]["name"], "role": words(x.get("focus")), "size": str(x.get("size") or "").title(),
           "dim": dim if all(dim) else None, "crew": sorted(set(crew)), "scu": number(x.get("cargocapacity")), "state": state(page),
           "loaner": [c for c in (SHORT.get(n.lower()) or classes.get(plain(n)) for n in loaners) if c], "url": "https://robertsspaceindustries.com" + (x.get("url") or "")}
    return {k: v for k, v in out.items() if v}


def in_game(name, code, ships, names):
    """Is it in the game files? By the class it would have, or by its name."""
    return key(code, name) in ships or plain(name) in names


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--pics")
    ap.add_argument("--cut")
    ap.add_argument("--matrix")
    a = ap.parse_args()

    def load(name):
        with open(os.path.join(HERE, name), encoding="utf-8") as fh:
            return json.load(fh)
    ships, game = load("sc_specs.json")["ships"], load("sc_ships_game.json")["ships"]
    names = {}
    for c in sorted(ships, key=len, reverse=True):          # the plainest class of a name stays
        g = game.get(c) or {}
        for n in (g.get("name"), g.get("wiki"), ships[c].get("name")):
            if n and not (n == g.get("wiki") and plain(n) != plain(g.get("name"))):
                names[plain(n)] = c
    raw = json.loads(open(a.matrix, encoding="utf-8").read() if a.matrix else fetch(MATRIX))["data"]
    want = [x for x in raw if x["production_status"] != "flight-ready" and not in_game(x["name"], x["manufacturer"]["code"], ships, names)]
    w = json.loads(fetch(WIKI + urllib.parse.quote("|".join(x["name"].strip() for x in want))))["query"]
    to = {r["from"]: r["to"] for r in w.get("redirects", [])}
    text = {p["title"]: p["revisions"][0]["slots"]["main"]["*"] for p in w["pages"].values() if "revisions" in p}
    out, index = {}, {}

    def more(x):
        n = x["name"].strip()
        try:
            loan = [q["name"] for q in json.loads(fetch(API + urllib.parse.quote(n))).get("data", {}).get("loaner") or []]
        except urllib.error.HTTPError:
            loan = []
        k = key(x["manufacturer"]["code"], n)
        cut = os.path.join(a.cut, k + ".png") if a.cut else ""
        src = cut if os.path.isfile(cut) else x["media"][0]["source_url"] if x.get("media") else None
        return n, k, loan, picture(src, a.pics, k) if a.pics and src else None
    with ThreadPoolExecutor(4) as pool:
        got = list(pool.map(more, want))
    for x, (n, k, loan, pic) in zip(want, got):
        out[k] = ship(x, text.get(to.get(n, n)), loan, names)
        lost = [q for q in loan if not (SHORT.get(q.lower()) or names.get(plain(q)))]
        print(f"{k}: {out[k]['state']}, loaner {', '.join(out[k].get('loaner', [])) or 'none'}" + (f"   not found: {lost}" if lost else ""))
        if pic:
            index[k] = pic
    # an edition without a loaner or page of its own has those of its ship
    for k, o in out.items():
        base = next((b for b in out if b != k and k.startswith(b + "_")), None)
        if base and "loaner" not in o and "loaner" in out[base]:
            o["loaner"] = out[base]["loaner"]
    with open(os.path.join(HERE, "sc_concepts.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump({"fetched": datetime.date.today().isoformat(), "ships": dict(sorted(out.items()))}, fh, ensure_ascii=False, indent=1)
    if a.pics:
        with open(os.path.join(a.pics, "index.json"), "w", encoding="utf-8") as fh:
            json.dump({"concept": index}, fh, indent=1)
    print(len(out), "ships")


def picture(src, folder, k):
    """Both sizes of one picture. src: RSI's address, or a file with a cut-out, which stays transparent."""
    from PIL import Image
    im = Image.open(src).convert("RGBA") if os.path.isfile(src) else Image.open(io.BytesIO(fetch(src))).convert("RGB")
    os.makedirs(folder, exist_ok=True)
    out = {}
    for size in (480, 1600):
        q = im.copy()
        q.thumbnail((size, size), Image.LANCZOS)
        out[str(size)] = f"{k}-{size}.webp"
        q.save(os.path.join(folder, out[str(size)]), "WEBP", quality=82, method=6)
    return out


if __name__ == "__main__":
    main()
