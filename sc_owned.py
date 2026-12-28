"""Blueprints the player marks as owned by hand, for the ones from before the logs.

Kept in csr_prefs.json: {"owned": {account key: {blueprint key: day it was marked}}}. The account key is
sc_csr_data.rep_key's, PTU has a library of its own. A mark only adds. What the logs prove is never
stored here and never changed."""
import re

MOST = 5000                 # names in one list
DAY_RE = re.compile(r"^\d{4}-\d\d-\d\d$")
# what stands before a name in a list: a bullet, a number, a tick box
_LEAD = re.compile(r"^\s*(?:[-*\u2022\u00b7]\s+|\d{1,4}[.)]\s+)?(\[[ xX\u2713\u2714]?\]\s*|[\u2610\u2611\u2713\u2714]\s*)?")


def clean(owned):
    """Only well-formed marks of a prefs file or a backup."""
    out = {}
    for acct, marks in (owned if isinstance(owned, dict) else {}).items():
        if isinstance(acct, str) and isinstance(marks, dict):
            good = {k: d for k, d in marks.items() if isinstance(k, str) and k and isinstance(d, str) and DAY_RE.match(d)}
            if good:
                out[acct] = good
    return out


def merge(base, incoming):
    """Both sets of marks, the earlier day of a mark that is in both."""
    out = clean(base)
    for acct, marks in clean(incoming).items():
        have = out.setdefault(acct, {})
        for k, d in marks.items():
            have[k] = min(d, have.get(k, d))
    return out


def change(owned, key, on, off, known, proven, day):
    """The marks with `on` added and `off` taken away for one account. known: every blueprint key there is,
    proven: the keys the logs show, they need no mark."""
    out = clean(owned)
    mine = dict(out.get(key) or {})
    for k in off:
        mine.pop(k, None)
    for k in on:
        if k in known and k not in proven:
            mine.setdefault(k, day)
    out.pop(key, None)
    if mine:
        out[key] = mine
    return out


def names(text):
    """The names of a plain list, one per line, in order and each once. Bullets, numbers and tick boxes in front
    are dropped, a line with an empty box is left out. One single line may hold several names, split at ; or tab."""
    lines = [x for x in str(text or "").replace("\ufeff", "").splitlines() if x.strip()]
    if len(lines) == 1:
        lines = re.split(r"[;\t]", lines[0])
    out, seen = [], set()
    for line in lines[:MOST]:
        m = _LEAD.match(line)
        box, name = m.group(1), line[m.end():].strip().rstrip(";,").strip()
        if len(name) > 1 and name[0] == name[-1] == '"' and '"' not in name[1:-1]:
            name = name[1:-1].strip()
        if not name or (box and re.sub(r"[\[\]\s]", "", box) in ("", "\u2610")):
            continue
        low = re.sub(r"\s+", " ", name).lower()
        if low not in seen and len(name) <= 120:
            seen.add(low)
            out.append(name)
    return out


def match(text, find, have):
    """{"new": [keys], "have": how many are owned already, "unknown": [names]}. find(name) -> key or None."""
    new, had, unknown = [], set(), []
    for n in names(text):
        k = find(n)
        if not k:
            unknown.append(n)
        elif k in have:
            had.add(k)
        elif k not in new:
            new.append(k)
    return {"new": new, "have": len(had), "unknown": unknown}
