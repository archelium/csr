"""What a blueprint needs to be crafted, and what is left to gather for the ones you track. The data is sc_recipes.json, made by
tools/build_recipes.py from the game's files.

What you ticked off is in csr_prefs.json: {"gathered": {account: {material: amount}}}. The amount is the one needed at that moment. Track another
blueprint with the same material and it is open again, the tick was for less."""
import json
import math
import os

NAME = "sc_recipes.json"
MOST = 100


class Recipes:
    """path(): the file. Without it nothing shows, that is all."""

    def __init__(self, path):
        self._path, self._d = path, None

    @property
    def d(self):
        if self._d is None:
            try:
                with open(self._path(), encoding="utf-8") as fh:
                    d = json.load(fh)
                ok = isinstance(d["of"], dict) and all(0 <= i < len(d["recipes"]) for i in d["of"].values())
            except (OSError, ValueError, KeyError, TypeError):
                ok = False
            self._d = d if ok else {"materials": [], "recipes": [], "of": {}}
        return self._d

    def number(self, key):
        return self.d["of"].get(key, -1)

    def payload(self):
        """For the page: materials and recipes. A blueprint's row has the number of its recipe."""
        return {"m": self.d["materials"], "r": self.d["recipes"]} if self.d["of"] else None

    def gather(self, keys, ticks=None):
        """What the blueprints need together, the most first, pieces after SCU: [{n, piece, v, q: lowest quality or 0, f: [blueprint keys], on}]"""
        sums = {}
        for k in dict.fromkeys(keys):
            i = self.number(k)
            for mat, amount, _part, quality in self.d["recipes"][i][1] if i >= 0 else ():
                n, piece = self.d["materials"][mat]
                g = sums.setdefault(n, {"n": n, "piece": piece, "v": 0, "q": 0, "f": []})
                g["v"], g["q"] = round(g["v"] + amount, 4), max(g["q"], quality)
                if k not in g["f"]:
                    g["f"].append(k)
        for g in sums.values():
            g["on"] = (ticks or {}).get(g["n"], 0) >= g["v"] - 1e-6
        return sorted(sums.values(), key=lambda g: (g["piece"], -g["v"], g["n"]))


def clean(d):
    """Only accounts with materials and amounts."""
    out = {}
    for acct, row in d.items() if isinstance(d, dict) else ():
        if isinstance(acct, str) and isinstance(row, dict):
            got = {n: v for n, v in row.items() if isinstance(n, str) and isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v) and v > 0}
            if got:
                out[acct] = dict(list(got.items())[-MOST:])
    return out


def merge(base, incoming):
    out = clean(base)
    for acct, row in clean(incoming).items():
        have = out.setdefault(acct, {})
        for n, v in row.items():
            have[n] = max(v, have.get(n, 0))
    return out


def tick(d, acct, need, name, on):
    """The ticks after one more or one less. need: gather() without them. None when the material isn't needed."""
    g = next((g for g in need if g["n"] == name), None)
    if g is None:
        return None
    out, now = clean(d), {x["n"] for x in need}
    row = {n: v for n, v in (out.get(acct) or {}).items() if n in now and n != name}
    if on:
        row[name] = g["v"]
    out[acct] = row
    return clean(out)


def amount(v, piece):
    return f"{v:,.0f}" if piece else f"{v:.2f} SCU" if v >= .1 or round(v, 2) == v else f"{v:.4f}".rstrip("0") + " SCU"


def default_path(folder):
    return os.path.join(folder, NAME)
