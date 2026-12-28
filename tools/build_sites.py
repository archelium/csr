"""Packs sites.json, what the game files say about every Nyx I site (D:/SC-Extract/site-pics/tools/sites.py), as sc_sites.json.gz.

  python tools/build_sites.py D:/SC-Extract/site-pics/sites.json"""
import gzip
import json
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
d = json.load(open(sys.argv[1], encoding="utf-8"))
assert d["guns"] and d["sites"] and d["north"]
out = os.path.join(HERE, "sc_sites.json.gz")
with open(out, "wb") as fh:
    fh.write(gzip.compress(json.dumps(d, ensure_ascii=False, separators=(",", ":"), sort_keys=True).encode("utf-8"), 9, mtime=0))
print(len(d["sites"]), "sites,", os.path.getsize(out), "bytes")
