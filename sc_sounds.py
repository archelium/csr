"""Which sounds play, how loud and where: one choice for CSR and every Kestrel, kept in csr_config.json under "sounds".

"on": all of them. "vol": 10 to 100. "out": "tab", "pc" or "both". "groups" and "set": what was switched, {id: bool}, the rest is
as it comes. A group that is off keeps the choice of its sounds, all off keeps everything. "own": the player changed something here,
until then a Kestrel may hand over what its browser had before 2.0.0-beta.49."""

#: (id, name, comes switched on, ((id, name, when it plays, its cues, comes switched on), ...))
GROUPS = (
    ("flight", "Flight Warnings", True, (
        ("pull", "Pull Up", "Ground ahead", ("pull",), True),
        ("sink", "Sink Rate", "Coming down too fast", ("sink",), True),
        ("gear", "Gear", "Low with the gear up", ("gear",), True))),
    ("combat", "Combat", True, (
        ("misl", "Missile Lock", "A missile has you", ("misl", "misl2"), True),
        ("shields", "Shields Down", "In a fight", ("shields",), True),
        ("c_hull", "Hull Critical", "Little of it left", ("c_hull",), True),
        ("w_power", "Power Lost", "Power plant out", ("w_power",), True),
        ("w_thrust", "Thrusters Lost", "Thrusters out", ("w_thrust",), True),
        ("w_hull", "Hull Failing", "Gone in under 10 s", ("w_hull",), True))),
    ("suit", "Oxygen and Helmet", True, (
        ("c_o2", "Low Oxygen", "In your suit", ("c_o2",), True),
        ("c_helm", "Helmet", "Open vehicle, bad air", ("c_helm",), True))),
    ("heights", "Landing Heights", False, tuple(
        ("h%d" % m, "%d m" % m, "Gear out, coming down", ("h%d" % m,), True) for m in (100, 50, 30, 20, 10))),
    ("squad", "Mission and Squad", True, (
        ("share", "Contract Shared", "Somebody shares one with you", ("share",), True),
        ("party", "Party Invite", "You are invited", ("party",), True),
        ("launch", "Party Launch", "The leader starts", ("launch",), True),
        ("joined", "Party Joined", "Somebody new in your party", ("joined",), False),
        ("order", "Squad Order", "An order for you", ("order",), True),
        ("find", "Squad Marker", "Somebody marked a place", ("find",), True))),
    ("quantum", "Quantum", True, (
        ("ready", "Jump Ready", "Until you jump", ("ready",), True),
        ("arrive", "Arrived", "At the target", ("arrive",), True))),
    ("ranks", "Reading Ranks", True, (
        ("rk_read", "Faction Read", "The next one can be opened", ("rk_read",), True),
        ("rk_scroll", "Scroll Down", "A second section follows", ("rk_scroll",), True),
        ("rk_all", "All Read", "Every faction is in", ("rk_all",), True))),
)
KEY = "sounds"
OUTS = ("tab", "pc", "both")
_GROUP = {g[0]: g[2] for g in GROUPS}
_SOUND = {s[0]: s[4] for g in GROUPS for s in g[3]}
_OF_CUE = {c: (g[0], s[0]) for g in GROUPS for s in g[3] for c in s[3]}


def _flags(v, known):
    return {k: b for k, b in v.items() if k in known and isinstance(b, bool)} if isinstance(v, dict) else {}


def _vol(v):
    return max(10, min(100, round(v))) if isinstance(v, (int, float)) and not isinstance(v, bool) and v == v and abs(v) < 1e6 else None


def clean(cfg):
    """What the config has, damaged parts left out. rank_tone: the switch the reading window had before."""
    s = (cfg or {}).get(KEY)
    s = s if isinstance(s, dict) else {}
    groups = _flags(s.get("groups"), _GROUP)
    if "ranks" not in groups and (cfg or {}).get("rank_tone") is False:
        groups["ranks"] = False
    return {"on": s.get("on") is not False, "vol": _vol(s.get("vol")) or 100, "out": s["out"] if s.get("out") in OUTS else "tab",
            "groups": groups, "set": _flags(s.get("set"), _SOUND), "own": s.get("own") is True}


def group_on(s, g):
    return s["groups"].get(g, _GROUP[g])


def sound_on(s, k):
    """The switch of one sound, whatever its group says."""
    return s["set"].get(k, _SOUND[k])


def plays(s, cue):
    """Is this cue wanted now."""
    g, k = _OF_CUE.get(cue, (None, None))
    return bool(g and s["on"] and group_on(s, g) and sound_on(s, k))


def public(s):
    """For the pages: "groups" {id: [switch, sounds on, sounds]}, "off": the cues that don't play."""
    return {"on": s["on"], "vol": s["vol"], "out": s["out"],
            "groups": {g[0]: [group_on(s, g[0]), sum(sound_on(s, q[0]) for q in g[3]), len(g[3])] for g in GROUPS},
            "set": {k: sound_on(s, k) for k in _SOUND}, "off": sorted(c for c in _OF_CUE if not plays(s, c))}


def before(s, old):
    """What a Kestrel's browser had: {"mode": all, ground or off, "out": dev or pc, "vol", "hgt"}. The first one counts, after it only one
    that was silent, and nothing once the player changed something here. None: leave it."""
    if s["own"] or not isinstance(old, dict) or old.get("mode") not in ("all", "ground", "off"):
        return None
    mode, hgt = old["mode"], old.get("hgt") is True
    if mode == "off" and not hgt:
        return dict(s, on=False, moved=True)
    if s.get("moved"):
        return None
    groups = dict(s["groups"], heights=hgt)
    if mode != "all":
        groups.update({g: False for g in ("combat", "suit", "squad", "quantum")}, flight=mode == "ground")
    return dict(s, groups=groups, vol=_vol(old.get("vol")) or 100, out="pc" if old.get("out") == "pc" else "tab", moved=True)


def change(cfg, body):
    """(the new value for the config, "") or (None, what is wrong). body: {"on"}, {"vol"}, {"out"}, {"group": id, "on"},
    {"sound": id, "on"} or {"old": what a browser had}. The value is None too when nothing changes."""
    s = clean(cfg)
    saved = (cfg or {}).get(KEY)
    s["moved"] = isinstance(saved, dict) and saved.get("moved") is True
    body = body if isinstance(body, dict) else {}
    if "old" in body:
        return before(s, body["old"]), ""
    on = body.get("on")
    if "vol" in body and _vol(body["vol"]):
        s["vol"] = _vol(body["vol"])
    elif body.get("out") in OUTS:
        s["out"] = body["out"]
    elif not isinstance(on, bool):
        return None, "Bad request."
    elif "group" in body:
        g = next((g for g in GROUPS if g[0] == body["group"]), None)
        if not g:
            return None, "Unknown group."
        s["groups"][g[0]] = on
        if on and not any(sound_on(s, q[0]) for q in g[3]):       # on with nothing in it: as it comes
            s["set"] = {k: v for k, v in s["set"].items() if k not in {q[0] for q in g[3]}}
    elif "sound" in body:
        if body["sound"] not in _SOUND:
            return None, "Unknown sound."
        s["set"][body["sound"]] = on
    else:
        s["on"] = on
    return dict(s, own=True), ""


def page():
    """The list for CSR's page: [id, name, [[id, name, when], ...]]"""
    return [[g[0], g[1], [[s[0], s[1], s[2]] for s in g[3]]] for g in GROUPS]
