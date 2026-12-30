"""Makes CSR-prices.json, the price file CSR loads from GitHub, and compares it with the one players have now.

    python tools/pack_prices.py [--new sc_shops.json] [--old FILE | --live] [--out build/CSR-prices.json] [--force]

--new is what tools/build_shops.py wrote. The current one is sc_shops.json of the last commit, --live takes the file on GitHub (one question,
nothing is changed there). It writes nothing when CSR would refuse the file, when its day isn't later than the current one's, or when too much
is gone or looks wrong. --force writes it after a look at the list, but never a file CSR would refuse. Uploading is up to you, the command
is printed at the end."""
import argparse
import hashlib
import json
import os
import statistics
import subprocess
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import sc_prices  # noqa: E402
import sc_update  # noqa: E402

GONE, WRONG, JUMP = .10, .02, 3        # shares of the prices that stop it, and the factor that looks wrong
SHOWN = 25


def table(d):
    """{(class, shop as text): aUEC}. The shops' numbers differ from file to file."""
    return {(c, ", ".join(x for x in d["shops"][n] if x)): p for c, rows in d["items"].items() for n, p, _ in rows}


def compare(old, new):
    """{"changed": [(class, shop, was, is)], "gone": [(class, shop, was)], "added", "wrong": [(class, shop, is, why)], "items_gone": [class]}"""
    a, b = table(old), table(new)
    out = {"changed": [(*k, a[k], b[k]) for k in sorted(a.keys() & b.keys()) if a[k] != b[k]], "gone": [(*k, a[k]) for k in sorted(a.keys() - b.keys())],
           "added": len(b.keys() - a.keys()), "items_gone": sorted(set(old["items"]) - set(new["items"])), "wrong": []}
    usual = {c: statistics.median(r[1] for r in rows) for c, rows in new["items"].items()}
    for (c, shop), p in sorted(b.items()):
        was = a.get((c, shop))
        if was:
            if not was / JUMP < p < was * JUMP:
                out["wrong"].append((c, shop, p, f"was {was:,}"))
        elif not usual[c] / JUMP < p < usual[c] * JUMP:
            out["wrong"].append((c, shop, p, f"usually {usual[c]:,.0f}"))
    return out


def stops(old, new, r):
    """Why the file shouldn't go out as it is."""
    n = max(1, len(table(old)))
    out = []
    if new["date"] <= old["date"]:
        out.append(f"The day {new['date']} is not later than {old['date']}, CSR would leave it alone")
    if len(r["gone"]) > GONE * n:
        out.append(f"{len(r['gone'])} of {n} prices are gone")
    if len(r["wrong"]) > WRONG * n:
        out.append(f"{len(r['wrong'])} prices look wrong")
    if 2 * len(new["items"]) < len(old["items"]):
        out.append("Half of the items are gone, CSR would refuse it")
    return out


def current(a):
    if a.live:
        asset = sc_update.prices_asset(sc_update.fetch_releases())
        if not asset:
            raise SystemExit("No price file on GitHub yet, leave --live out")
        return sc_update.fetch_small(asset), "GitHub"
    if a.old:
        with open(a.old, "rb") as fh:
            return fh.read(), a.old
    return subprocess.run(["git", "-C", HERE, "show", "HEAD:sc_shops.json"], capture_output=True, check=True).stdout, "the last commit"


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--new", default=os.path.join(HERE, "sc_shops.json"))
    g = ap.add_mutually_exclusive_group()
    g.add_argument("--old")
    g.add_argument("--live", action="store_true")
    ap.add_argument("--out", default=os.path.join(HERE, "build", sc_update.PRICES))
    ap.add_argument("--force", action="store_true")
    a = ap.parse_args(argv)
    with open(a.new, "rb") as fh:
        raw = fh.read()
    try:
        new = sc_prices.parse(raw)
    except ValueError as e:
        print(f"CSR would refuse this file: {e}")
        return 1
    b, where = current(a)
    old = sc_prices.parse(b)
    r = compare(old, new)
    print(f"Now, from {where}: {old['date']}, patch {old['patch']}, {len(old['items'])} items, {len(table(old))} prices, {len(old['shops'])} shops")
    print(f"New: {new['date']}, patch {new['patch']}, {len(new['items'])} items, {len(table(new))} prices, {len(new['shops'])} shops")
    print(f"{len(r['changed'])} changed, {r['added']} new, {len(r['gone'])} gone, {len(r['items_gone'])} items without any price now, {len(r['wrong'])} look wrong")
    for title, rows, line in (("Look wrong", r["wrong"], lambda x: f"{x[0]}  {x[1]}  {x[2]:,}  {x[3]}"),
                              ("Changed the most", sorted(r["changed"], key=lambda x: -abs(x[3] / x[2] - 1)), lambda x: f"{x[0]}  {x[1]}  {x[2]:,} -> {x[3]:,}"),
                              ("Items without a price now", r["items_gone"], str)):
        if rows:
            print(f"\n{title}:")
            for x in rows[:SHOWN]:
                print("  " + line(x))
            if len(rows) > SHOWN:
                print(f"  and {len(rows) - SHOWN} more")
    why = stops(old, new, r)
    for w in why:
        print("\nSTOP: " + w)
    if why and not a.force:
        print("\nNothing written.")
        return 2
    os.makedirs(os.path.dirname(os.path.abspath(a.out)), exist_ok=True)
    with open(a.out, "wb") as fh:
        fh.write(raw)
    print(f"\n{a.out}: {len(raw) / 1000:.0f} kB, sha256 {hashlib.sha256(raw).hexdigest()}\nUpload, after the OK:\n"
          f"  gh release upload prices \"{a.out}\" --clobber -R archelium/csr")
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    sys.exit(main())
