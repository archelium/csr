"""Saved loadouts: what you would put on a ship or on yourself.

csr_loadouts.json: {"v": 1, "loadouts": [loadout]}
  loadout: {id, name, kind "ship" or "person", of (ship class, "" for a person), game (build of the specs), changed (unix),
            items: {slot: {"c": class, "" for an empty slot}}}
A ship's items are only the slots that differ from its stock parts, so a patch that changes the stock parts doesn't touch what
you picked. Numbers are never stored, they come from sc_specs.json each time. Fields this version doesn't know stay as they
are: a crafted part will keep its quality in its slot, a paint its place in the loadout."""
import json
import math
import os
import re
import threading
import time

FILE = "csr_loadouts.json"
MOST = 500
NAME_MAX = 60
BIG = 40000                 # characters of one loadout, a capital ship with every slot changed has about 15,000
_ID, _CLS = re.compile(r"[a-z0-9]{6,24}\Z"), re.compile(r"[a-z0-9_\-.]{0,120}\Z")
_LOCK = threading.RLock()


def one(d):
    """A loadout as it is kept, None when it is none."""
    if not isinstance(d, dict) or not _ID.match(str(d.get("id") or "")) or d.get("kind") not in ("ship", "person"):
        return None
    of, items, t = d.get("of") or "", d.get("items"), d.get("changed")
    if not isinstance(of, str) or not _CLS.match(of) or bool(of) != (d["kind"] == "ship") or not isinstance(items, dict):
        return None
    if isinstance(t, bool) or not isinstance(t, (int, float)) or not math.isfinite(t):
        return None
    got = {k: v for k, v in items.items() if isinstance(k, str) and 0 < len(k) <= 200 and isinstance(v, dict) and isinstance(v.get("c"), str) and _CLS.match(v["c"])}
    name = " ".join(str(d.get("name") or "").split())[:NAME_MAX] or "Loadout"
    out = dict(d, of=of, name=name, items=got)
    return out if len(json.dumps(out)) <= BIG else None


def clean(d):
    """Each id once, the later change wins. The newest first."""
    by = {}
    for x in d.get("loadouts") if isinstance(d, dict) and isinstance(d.get("loadouts"), list) else ():
        x = one(x)
        if x and (x["id"] not in by or x["changed"] > by[x["id"]]["changed"]):
            by[x["id"]] = x
    return {"v": 1, "loadouts": sorted(by.values(), key=lambda x: -x["changed"])[:MOST]}


def merge(base, incoming):
    return clean({"loadouts": clean(base)["loadouts"] + clean(incoming)["loadouts"]})


class Store:
    """The file. path() is None before CSR has a folder."""

    def __init__(self, path, now=time.time):
        self.path, self.now, self._d = path, now, None

    def data(self):
        with _LOCK:
            if self._d is None:
                self._d = clean(self._read())
            return self._d

    def _read(self):
        p = self.path()
        try:
            with open(p, encoding="utf-8") as fh:
                return json.load(fh)
        except (OSError, TypeError):
            return {}
        except ValueError:
            try:                            # kept, the next save writes a new one
                os.replace(p, p + ".bad")
            except OSError:
                pass
            return {}

    def take(self, incoming):
        with _LOCK:
            return self._write(merge(self.data(), incoming))

    def act(self, body):
        """{"do": "save", "loadout": {...}} or {"do": "remove", "id"}. Answers like the page expects it."""
        body = body if isinstance(body, dict) else {}
        with _LOCK:
            L = self.data()["loadouts"]
            if body.get("do") == "save" and isinstance(body.get("loadout"), dict):
                x = one(dict(body["loadout"], changed=round(self.now(), 1)))
                if x is None:
                    return {"ok": False, "error": "Not a loadout."}
                rest = [o for o in L if o["id"] != x["id"]]
                if len(rest) >= MOST:
                    return {"ok": False, "error": f"No more than {MOST} loadouts."}
                L = [x] + rest
            elif body.get("do") == "remove":
                L = [o for o in L if o["id"] != body.get("id")]
            else:
                return {"ok": False, "error": "Bad request."}
            if not self._write({"v": 1, "loadouts": L}):
                return {"ok": False, "error": "Not saved. The file could not be written."}
        return {"ok": True}

    def _write(self, d):
        p = self.path()
        if not p:
            return False
        try:
            with open(p + ".part", "w", encoding="utf-8") as fh:
                json.dump(d, fh, ensure_ascii=False, separators=(",", ":"))
            os.replace(p + ".part", p)
        except OSError:
            return False
        self._d = d
        return True


WORN = {"armor_helmet": "helmet", "armor_torso": "core", "armor_arms": "arms", "armor_legs": "legs", "armor_undersuit": "undersuit", "backpack": "backpack",
        "wep_stocked_3": "p", "wep_stocked_2": "s", "wep_sidearm": "a"}


def worn(ports):
    """{slot: {"c": class}} of what the game's log says you wear. Attachments are left out: the log doesn't say on which weapon."""
    return {WORN[k.lower()]: {"c": str(c).lower()} for k, c in (ports or {}).items() if str(k).lower() in WORN and c}
