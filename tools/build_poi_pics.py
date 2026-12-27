"""Builds sc_poi_pics.py: which picture each place of the catalog has, and where it comes from.

Only file names are stored. Wiki pictures load from starcitizen.tools like CSR's other art, by the md5 path of their name.

  wiki  the place itself: the lead image of its page, or a file picked by hand below
  type  a place of the same kind, picked by hand below. Not this place

The game's own textures (starmap records, previewImagePath and locationImagePath) were compared too: every place with one has a
wiki picture. The only one used is the backdrop of the Nyx asteroid stations, "game:" in front. It has to ship with CSR to show.

A page the wiki files under "Infoboxes using placeholder image" shows an icon of its planet: left out. A picture several pages
share is a type picture. Everything picked by hand was looked at on 2026-12-28, the tool only checks that the files are there.

Developer tool, needs the network. Run it again after a patch or when the wiki has more pictures.

  py -3 tools/build_poi_pics.py [--report report.txt]
"""
import argparse
import collections
import concurrent.futures
import json
import os
import sys
import time
import urllib.parse
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import sc_names  # noqa: E402
import sc_poi_data as poi  # noqa: E402

OUT = os.path.join(HERE, "..", "sc_poi_pics.py")
API = "https://starcitizen.tools/api.php?"
ICON = "Infoboxes using placeholder image"
#: names the wiki uses for something else first
PAGE = {"ArcCorp": "ArcCorp (planet)", "microTech": "MicroTech (planet)"}
#: "system|name": the place itself. Gateway names repeat in every system
EXACT = {
    "stanton|Pyro Gateway": "Pyro Gateway, Stanton System.jpg", "stanton|Nyx Gateway": "Magnus Gateway, Stanton System.jpg",
    "stanton|Terra Gateway": "Terra Gateway, Stanton System.jpg", "pyro|Nyx Gateway": "Nyx Gateway Station (Pyro).png",
    "pyro|Stanton Gateway": "Stanton Gateway and jump point, Pyro system.webp", "nyx|Pyro Gateway": "Pyro Gateway Station (Nyx).png",
    "nyx|Stanton Gateway": "Stanton Gateway Station (Nyx).png", "stanton|Klescher Rehabilitation Facility": "Klescher-facility-02.png",
    "stanton|Benny Henge": "Benny Henge 1.webp", "stanton|Javelin Wreck": "Javelin Wreck (UEES Flyssa), Daymar, Alpha 3.17.jpg"}
#: a series of one design: how the name starts -> picture
SERIES = (("People's Service Station", "wiki", "People'sServiceStation1.png"), ("QV Breaker Station", "wiki", "Rockcracker QV Breaker stations.webp"),
          ("QV Extraction Station", "wiki", "QV Extraction stations.jpg"), ("Wikelo Emporium", "wiki", "@Wikelo Emporium Kinga Station"),
          ("Keeger Belt Cluster", "wiki", "Keeger Belt.png"),
          ("QV Logistics Station", "game", "PUBackdrop_Nyx_SocialStations"), ("Moraine Base", "game", "PUBackdrop_Nyx_SocialStations"))
#: "type|system" -> picture. @name: that place's own picture
TYPES = {
    "Abandoned FOB|stanton": "@Scuttle", "Asteroid Base|pyro": "@PYAM-SUPVISR-3-4", "Asteroid Cluster|nyx": "The Glaciem Ring.png",
    "Asteroid Cluster|pyro": "@PYAM-SUPVISR-3-5", "Asteroid Cluster|stanton": "Stanton-crusader-yela-asteroids-3.1.png",
    "Bunker|stanton": "@HDSF-Hobart", "Cave|stanton": "Sand Cave 1.jpg", "Cave|pyro": "Sand Cave 1.jpg", "Cave|nyx": "Sand Cave 1.jpg",
    "Comm Array|stanton": "Hurston-comm-array-3.3.7.png", "Data Center|pyro": "@Farro Data Center IX", "Data Center|stanton": "@MT DataCenter E2Q-NSG-Y",
    "Derelict Settlement|stanton": "@Picker's Field", "Distribution Center|stanton": "@Covalex Distribution Centre S4DC05",
    "Drug Lab|stanton": "@Raven's Roost", "Farming Outpost|nyx": "Nyx I Outpost.jpg", "Jump Point|nyx": "Flying through a jump point.png",
    "Jump Point|pyro": "Flying through a jump point.png", "Jump Point|stanton": "Flying through a jump point.png",
    "Lagrange Point|stanton": "@CRU L3", "Lazarus Complex|pyro": "Valakkar egg specimen at ASD Lazarus research lab.webp",
    "Mining Outpost|pyro": "@Last Ditch", "Moisture Farm|nyx": "Nyx I Outpost.jpg", "Onyx Facility|stanton": "Onyx lobby asop.jpg",
    "Orison Platform|stanton": "@Prospect Point", "Outlaw Depot|pyro": "@Watcher's Depot", "Race Track|stanton": "Snake Pit Alpha 3.17.2.jpg",
    "Security Post|stanton": "@Security Post Opal", "Settlement|nyx": "Nyx I Outpost.jpg", "Transport Hub|pyro": "@Lazarus Transport Hub Phoenix-II"}

CODE = '''

def pic(system, name, kind=""):
    """(source, file) of a place's picture: "wiki" shows the place, "type" one of the same kind, ("", "") is none.
    A file starting with "game:" is a texture from the game, everything else a starcitizen.tools file."""
    f = EXACT.get(system + "|" + name) or WIKI.get(name)
    if f:
        return "wiki", f
    f = next((f for start, f in SERIES if name.startswith(start)), None) or TYPES.get(kind + "|" + system)
    return ("type", f) if f else ("", "")
'''


def ask(**q):
    url = API + urllib.parse.urlencode(dict(q, action="query", format="json"))
    for n in range(4):
        try:
            req = urllib.request.Request(url, headers=sc_names._UA)
            with urllib.request.urlopen(req, timeout=25, context=sc_names._SSL) as r:
                return json.load(r)
        except Exception:
            if n == 3:
                raise
            time.sleep(2 + 3 * n)


def leads(names):
    """{name: (picture or None, categories)} of the pages these names lead to, 40 a call"""
    def one(chunk):
        titles = {n: PAGE.get(n, n) for n in chunk}
        back, pages, more = {}, {}, {}
        while True:
            d = ask(redirects=1, titles="|".join(titles.values()), prop="pageimages|categories", piprop="name", pilimit=50, cllimit="max", **more)
            for k in ("normalized", "redirects"):
                back.update((x["from"], x["to"]) for x in d["query"].get(k, []))
            for p in d["query"].get("pages", {}).values():
                t = pages.setdefault(p["title"], [None, set()])
                t[0] = p.get("pageimage") or t[0]
                t[1].update(c["title"].split(":", 1)[1] for c in p.get("categories", []))
            more = d.get("continue")
            if not more:
                break
        out = {}
        for n, t in titles.items():
            for _ in range(4):
                t = back.get(t, t)
            out[n] = tuple(pages.get(t, (None, set())))
        return out
    got = {}
    with concurrent.futures.ThreadPoolExecutor(3) as ex:
        for o in ex.map(one, [names[i:i + 40] for i in range(0, len(names), 40)]):
            got.update(o)
    return got


def missing(files):
    """the files the wiki does not have"""
    gone, files = [], sorted(files)
    for i in range(0, len(files), 40):
        d = ask(titles="|".join("File:" + f for f in files[i:i + 40]))
        gone += [p["title"] for p in d["query"]["pages"].values() if "missing" in p]
    return gone


def places():
    """(system, name, type, named) of every place"""
    for d in (poi.PLACES, poi.SPACE):
        for where, rows in d.items():
            s = (poi.BODIES.get(where) or {"sys": where})["sys"]
            for r in rows:
                yield s, r[0], r[2], r[8]


def build():
    names = list(dict.fromkeys([n for _, n, _, own in places() if own] + list(poi.BODIES)))
    got = {n: f for n, (f, cats) in leads(names).items() if f and ICON not in cats}
    shared = collections.Counter(got.values())
    wiki = {n: f.replace("_", " ") for n, f in sorted(got.items()) if shared[f] == 1}

    def own(f):
        return wiki[f[1:]] if f.startswith("@") else f          # KeyError: that place lost its picture, pick another
    series = [[s, ("game:" if src == "game" else "") + own(f)] for s, src, f in SERIES]
    types = {k: own(f) for k, f in TYPES.items()}
    gone = missing({*EXACT.values(), *types.values(), *(f for _, f in series if not f.startswith("game:"))})
    if gone:
        raise SystemExit("not on the wiki any more: " + ", ".join(gone))
    return wiki, series, types


def report(pic):
    n, by = collections.defaultdict(collections.Counter), collections.defaultdict(collections.Counter)
    for s, name, kind, own in places():
        src, f = pic(s, name, kind)
        k = src if src != "type" else "type, game file" if f.startswith("game:") else "type"
        n[s][k or "none"] += 1
        n[s, "named"][k or "none"] += bool(own)
        by[kind, s][k or "none"] += 1
    out = ["PLACES"] + ["%-8s %5d  %s" % (s, sum(n[s].values()), dict(n[s])) for s in ("stanton", "pyro", "nyx")]
    out += ["", "WITH THEIR OWN NAME"] + ["%-8s %5d  %s" % (s, sum(n[s, "named"].values()), dict(n[s, "named"])) for s in ("stanton", "pyro", "nyx")]
    out += ["", "TYPES WITH NOTHING"] + ["%-22s %-8s %4d" % (k, s, c["none"]) for (k, s), c in sorted(by.items(), key=lambda x: -x[1]["none"]) if c["none"]]
    bare = [b for b, v in poi.BODIES.items() if not pic(v["sys"], b)[1]]
    return "\n".join(out + ["", "PLANETS AND MOONS WITHOUT ONE: " + (", ".join(bare) or "none")])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--report")
    a = ap.parse_args()
    wiki, series, types = build()
    line = lambda v: json.dumps(v, ensure_ascii=False)
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        f.write('"""The picture each place of sc_poi_data has, made by tools/build_poi_pics.py. File names only: starcitizen.tools\n'
                'files, or "game:" textures that would have to ship with CSR."""\n')
        for n, d in (("WIKI", wiki), ("EXACT", EXACT), ("TYPES", types)):
            f.write(n + " = {\n" + "".join("    %s: %s,\n" % (line(k), line(v)) for k, v in d.items()) + "}\n")
        f.write("SERIES = [\n" + "".join("    %s,\n" % line(s) for s in series) + "]\n" + CODE)
    ns = {}
    with open(OUT, encoding="utf-8") as f:
        exec(f.read(), ns)
    rep = report(ns["pic"])
    print(rep)
    if a.report:
        with open(a.report, "w", encoding="utf-8") as f:
            f.write(rep + "\n")


if __name__ == "__main__":
    main()
