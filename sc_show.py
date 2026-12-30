"""The 3D ships, FPS weapons and armor of the Catalog and the Loadouts: what /api/3d sends. Desktop only.

The pieces are in packs of their own on GitHub, listed in sc_show.json like sc_assets.json lists its own, fetched one by one,
checked and kept in CSR-data\\models like the pictures. Settings > Downloads fetches many at once (sc_downloads.py).

sc_show.json: tag, packs, items {ship, gun: {class: n}, tex: {hash: n}}, blobs, and for the ships with a model of their own
  paints {class: [[tag, name in the game]]}, the first one is the factory paint. rest {class: {clip: 1}} moving parts that are out in flight.
  base {class: ship whose model it uses}, look {class: tag of its own paint among that ship's}.
  items also has paint-480 and paint-960 {"ship~tag": n}: pictures of a ship in its paints, fetched when a page shows one.
Hand weapons, tools, attachments and magazines: items hand {model: n}, hand-480 and hand-960 {class: n, also of ship guns}, and hand {model: [[class, name]]},
  every skin is a class of its own.
sc_lamps.json {ship with a model of its own: [lamp]}, a lamp is [kind, joint, place, direction or 0, cosine of its cone, color, power,
  reach, rhythm or 0]. Kinds: h headlights, n navigation, l landing, e emergency, b hull, c cockpit. A rhythm is [seconds before it starts,
  seconds dark, seconds lit]. Places, colors and rhythms are from the game's files.
Armor: items armor {"model~m" or "~f": n}, and armor {model: {slot, g: bodies it has, skins: [[class, name]], back: {body: [place,
  rotation] where a core carries a backpack}}}. armor also has "" with the usual places. Pictures are with the FPS weapons."""
import json
import os
import sys
import urllib.parse

import sc_assets

FILE = "sc_show.json"
LAMPS = "sc_lamps.json"
DATA = {"fire": "sc_fire.json", "gear": "sc_gear.json", "missiles": "sc_missiles.json"}
# sc_gear.json: places for weapons on armor and for attachments on weapons, stances of the arms
# sc_fire.json: what guns and turrets need to shoot: {"guns": {class: ...}, "ships": {ship: {joint: ...}}}, see arm() in sc_csr_show_gl.py
# sc_missiles.json: where missiles and racks hang and how a missile flies, see hang()
KINDS = {"ship": "application/octet-stream", "gun": "application/octet-stream", "hand": "application/octet-stream", "armor": "application/octet-stream", "act": "application/json", "tex": "image/webp"}
# act: how a hand weapon moves, its fire modes, shots and reload, by model. See acts() and arm2() in sc_csr_show_gl.py
_STORE = None


class Store(sc_assets.Store):
    _hand = None
    _worn = None
    lamps = {}

    def find(self, name, key):
        """A ship variant without a model of its own gets its base ship's. A gun has its own or none."""
        have, key = self.m.get("items", {}).get(name) or {}, str(key or "").lower()
        if name == "ship":
            while key not in have and key.split("_")[0] in sc_assets.MAKERS and sc_assets.SHIP.match(key):
                key = key.rsplit("_", 1)[0]
        return have.get(key)

    def paints(self, cls):
        """{base, look, paints, pics: the paints with a picture} of a ship, also with 3D switched off. None when nothing is known."""
        s = self.ship(cls)
        have = self.m.get("items", {}).get("paint-480") or {}
        return s and {"base": s["ship"], "look": s["look"], "paints": s["paints"], "pics": [t for t, _ in s["paints"] if f"{s['ship']}~{t}".lower() in have]}

    def picture(self, key, size):
        """The picture of "ship~tag", None when there is none."""
        ship, _, tag = str(key or "").lower().partition("~")
        s = tag and size in ("480", "960") and self.ship(ship)
        try:
            return self.get(f"paint-{size}", f"{s['ship']}~{tag}") if s else None
        except sc_assets.Offline:
            return None

    def hand(self, cls):
        """ship() for a hand weapon: the model it shares with its other skins. None without one."""
        if self._hand is None:
            self._hand = {c: k for k, v in (self.m.get("hand") or {}).items() for c, _ in v}
        cls = str(cls or "").lower()
        key = self._hand.get(cls)
        n = self.find("hand", key)
        if n is None and (g := self.find("gun", cls)) is not None:      # a ship gun has a model of its own for every look
            return {"ship": cls, "hand": "gun", "look": cls, "paints": [], "rest": {},
                    "size": self.m["blobs"][g][2], "here": os.path.isfile(self.path(g))}
        return None if n is None else {"ship": key, "hand": 1, "act": int(self.find("act", key) is not None), "look": cls, "paints": self.m["hand"][key], "rest": {},
                                       "size": self.m["blobs"][n][2], "here": os.path.isfile(self.path(n))}

    def worn(self, cls):
        """(model, its entry) of a piece of armor, (None, None) without one."""
        a = self.m.get("armor") or {}
        if self._worn is None:
            self._worn = {c: k for k, v in a.items() for c, _ in v.get("skins", [])}
        key = self._worn.get(str(cls or "").lower())
        return (key, a[key]) if key else (None, None)

    def armor(self, cls):
        """ship() for a piece of armor."""
        key, a = self.worn(cls)
        n = a and self.find("armor", f"{key}~{a['g'][0]}")
        return None if n is None else {"ship": key, "armor": a["slot"], "look": str(cls).lower(), "paints": [], "rest": {},
                                       "size": self.m["blobs"][n][2], "here": os.path.isfile(self.path(n))}

    def wear(self, classes):
        """What the page needs to dress a figure: {class: {id, slot, g, back}}, "" has the usual places for a backpack."""
        out = {"": (self.m.get("armor") or {}).get("", {})}
        for c in classes[:12]:
            key, a = self.worn(c)
            if key:
                out[c.lower()] = {"id": key, "slot": a["slot"], "g": a["g"], "back": a.get("back")}
        return out

    def ship(self, cls):
        """What the page has to know before it loads one, None without a model."""
        n = self.find("ship", cls)
        if n is None:
            return None
        have, key = self.m["items"]["ship"], str(cls).lower()
        while key not in have:
            key = key.rsplit("_", 1)[0]
        base = self.m.get("base", {}).get(key, key)
        look, paints = self.m.get("look", {}).get(key) or "Default", self.m.get("paints", {}).get(base) or []
        if look != "Default":               # a variant with a paint of its own: that one is its factory paint
            paints = [[look, next((n for t, n in paints if t == look), "")]] + [p for p in paints if p[0] not in ("Default", look)]
        return {"ship": base, "paints": paints, "rest": self.m.get("rest", {}).get(base) or {},
                "look": look, "lamps": self.lamps.get(base) or [], "size": self.m["blobs"][n][2], "here": os.path.isfile(self.path(n))}


def _text(name):
    try:
        with open(os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__))), name), encoding="utf-8") as fh:
            return fh.read()
    except OSError:
        return "{}"


def _part(cls):
    """A turret or module carries its ship's name in front. It has no model of its own and is not the ship."""
    import sc_csr_items
    d, k = sc_csr_items.SPECS.d, str(cls or "").lower()
    return k in d["of"] and k not in d["ships"]


def _lamps():
    try:
        with open(os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__))), LAMPS), encoding="utf-8") as fh:
            return json.load(fh)
    except (OSError, ValueError):
        return {}


def _manifest():
    base = getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__)))
    try:
        with open(os.path.join(base, FILE), encoding="utf-8") as fh:
            m = json.load(fh)
        return m if isinstance(m.get("items"), dict) and isinstance(m.get("blobs"), list) else {}
    except (OSError, ValueError, AttributeError):
        return {}


def setup(folder, enabled=lambda: True):
    global _STORE
    _STORE = Store(_manifest(), folder, enabled=enabled)
    _STORE.lamps = _lamps()
    return _STORE


def store():
    return _STORE


def paint_tags(cls):
    """The paints a ship can wear, None when that isn't known."""
    s = _STORE.paints(cls) if _STORE else None
    return [t for t, _ in s["paints"]] if s else None


def paint_picture(key, size):
    return _STORE.picture(key, size) if _STORE else None


def hand_picture(cls, size):
    """The new picture of a hand weapon, None when there is none or it can't be downloaded now."""
    try:
        return _STORE.get(f"hand-{size}", str(cls or "").lower()) if _STORE and size in ("480", "960") else None
    except sc_assets.Offline:
        return None


def answer(path, running=lambda: False, on=lambda: True):
    """(code, body, content type, headers) for /api/3d?k=js, k=info&c=class, k=ship, gun or tex&c=key.
    Switched off, no ship has a model: the page keeps its picture and shows no 3D button."""
    if "k=paints" in path:
        c = urllib.parse.parse_qs(urllib.parse.urlsplit(path).query).get("c", [""])[0]
        return 200, json.dumps((_STORE.paints(c) if _STORE else None) or {}, ensure_ascii=False), "application/json", None
    if not on():
        return 200 if "k=info" in path else 404, "{}", "application/json", None
    q = {k: v[0] for k, v in urllib.parse.parse_qs(urllib.parse.urlsplit(path).query).items()}
    kind, key = q.get("k"), q.get("c")
    if kind == "js":
        import sc_csr_show_gl
        return 200, sc_csr_show_gl.SHOW_GL, "text/javascript; charset=utf-8", {"Cache-Control": "no-cache"}
    if kind == "info":
        s = (_STORE.hand(key) or _STORE.armor(key) or (None if _part(key) else _STORE.ship(key))) if _STORE else None
        return 200, json.dumps(dict(s, game=bool(running())) if s else {}, ensure_ascii=False), "application/json", None
    if kind == "far":
        return 200, json.dumps({"far": _STORE.far() if _STORE else None}), "application/json", {"Cache-Control": "no-store"}
    if kind in DATA:
        return 200, _text(DATA[kind]), "application/json", None
    if kind == "wear":
        return 200, json.dumps(_STORE.wear(str(key or "").split(",")) if _STORE else {}), "application/json", None
    if kind in KINDS and _STORE:
        if q.get("again"):                    # Retry was pressed: don't wait out the pause after a failed download
            _STORE.wake()
        try:
            b = _STORE.get(kind, key)
        except sc_assets.Offline as e:
            return 503, json.dumps({"why": "off" if not _STORE.enabled() else "gone" if isinstance(e, sc_assets.Missing) else ""}), "application/json", {"Retry-After": str(sc_assets.REST_S)}
        if b:
            head = {"Cache-Control": "private, max-age=86400"} if kind == "tex" else {"Content-Encoding": "gzip", "Cache-Control": "no-cache"}
            return 200, b, KINDS[kind], head
    return 404, "{}", "application/json", None
