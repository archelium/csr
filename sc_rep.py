"""Reputation from 4.8 to 4.10 on the 5.0 ranks. 5.0 kept everyone's rank and gave the ranks new, mostly
lower steps (Contractor 2,200 -> 750). A contract finished before it counts with its old amount on the
old steps, the rank that makes carries over with its new step. Progress inside a rank is left out: it's
a minimum. Where 5.0 has other ranks altogether (Northrock, FTL, the Civilian Defense Force) nothing carries over: two
contracts of the old Northrock career made a Contractor of an Applicant. sc_rep_410.json holds the last list before 5.0:
{"ladders": {faction: [[rank, rep]...]}, "rows": {contract class: [[faction, rep]...]}}."""
import json
import os
import re
import sys
from collections import Counter

FILE = "sc_rep_410.json"
SCALE = "5.0"                    # the patch the new steps came with
_TAIL = re.compile(r"(_\d+|_[a-z])+$")
_OLD = {}


def old_list():
    if not _OLD:
        base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
        try:
            with open(os.path.join(base, FILE), encoding="utf-8") as fh:
                _OLD.update(json.load(fh))
        except (OSError, ValueError):
            _OLD.update(ladders={}, rows={})
    return _OLD


def match(rows, cls):
    """What a logged contract class gave, None when the old list doesn't know it: exact, without its
    variant ending, by the longest shared beginning, or as one of a family that all give the same."""
    low = cls.lower()
    for k in (low, _TAIL.sub("", low)):
        if k in rows:
            return rows[k]
    near = [k for k in rows if len(k) >= 12 and low.startswith(k)]
    if near:
        return rows[max(near, key=len)]
    near = [k for k in rows if len(low) >= 12 and k.startswith(low)]
    if near:
        return rows[min(near, key=len)]
    toks = low.split("_")
    for n in range(len(toks) - 1, 2, -1):
        fam = [v for k, v in rows.items() if k.startswith("_".join(toks[:n]) + "_")]
        if fam:
            return fam[0] if all(v == fam[0] for v in fam) else None
    return None


def base(cls):
    """A contract class without its variant ending, lower case."""
    return _TAIL.sub("", str(cls or "").lower())


def least(rows, cls, giver=None):
    """[[faction, rep]] for a contract the old list lacks: the lowest its giver paid for the same kind
    ("Refueling_Pyro_Hard": refueling). giver: the faction the log names. Without one, only when one
    faction alone gives that kind."""
    kind = cls.lower().split("_")[0] + "_"
    paid = {}
    for k, v in rows.items():
        if k.startswith(kind):
            for fac, amount in v or ():
                if amount > 0:
                    paid[fac] = min(amount, paid.get(fac, amount))
    fac = giver or (next(iter(paid)) if len(paid) == 1 else None)
    return [[fac, paid[fac]]] if fac in paid else None


def gave(cls, givers=None):
    """What a contract from before 5.0 gave at least, None when nobody knows."""
    rows = old_list()["rows"]
    return match(rows, cls) or least(rows, cls, (givers or {}).get(base(cls)))


def convert(rep, old, new):
    """The new step of the rank that `rep` makes on the old ladder, by its name. 0 when 5.0 has no such rank."""
    old, new = [s for s in old if s[1] >= 0], [s for s in new if s[1] >= 0]
    at = max((i for i, s in enumerate(old) if rep >= s[1]), default=None)
    if at is None or not new:
        return 0
    return dict(new).get(old[at][0], 0)


def carried(done, factions, givers=None):
    """({faction: rep on the new steps}, {faction: contracts}) from {contract class: times} before 5.0.
    factions: today's, {name: {"l": [[rank, rep]...]}}. One that is gone in 5.0 is left out.
    givers: {base(class): faction}, who gave a contract by the log."""
    d, rep, n = old_list(), Counter(), Counter()
    for cls, times in (done or {}).items():
        for fac, amount in gave(cls, givers) or ():
            rep[fac] += amount * times
            n[fac] += times
    out = {f: convert(v, d["ladders"].get(f) or [], (factions.get(f) or {}).get("l") or []) for f, v in rep.items() if f in factions}
    return out, {f: n[f] for f in out}
