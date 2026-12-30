"""Live Game.log state for the Kestrel slate.

`LiveTail` follows the newest channel's Game.log while the game runs and keeps a small
state: where you are, the zone, recent HUD notices, contracts and their objectives,
prompts waiting for an answer in game, the party, the quantum target, ships destroyed
nearby, your deaths, injuries, the gear you put on, blueprints received and the surface
places the game starts tracking as you near them (5.0, `surface_point`).
A truncated or replaced log (new session) starts the state over.

The patterns are CSR's own (sc_stats.py). tests/test_livelog.py fails if they drift."""
import calendar
import os
import re
import threading
import time

import sc_deaths
import sc_mining

NOTIF_RE = re.compile(r'Added notification "(.*?)" \[(\d+)\]')
CONTRACT_NOTIF_RE = re.compile(r"^Contract (Accepted|Complete|Failed):\s*(.+?)\s*$")
JURIS_RE = re.compile(r"^(?:Entered (.+?) Jurisdiction|Journal Entry Added: Jurisdiction: (.+?))\s*$")
INJURY_RE = re.compile(r"^(Minor|Moderate|Severe|Critical) Injury Detected - ([A-Za-z ]+?) - Tier (\d)", re.I)
VKILL_RE = re.compile(
    r"<Vehicle Destroyed> Vehicle '[^']+' \[(\d+)\] class '([^']+)' "
    r"\(owner player \[(\d+)\], driver \[\d+\]\) destroyed: reason \[(\w+)\] "
    r"level \[(\d+)\] -> \[(\d+)\] .*?killer '([^']*)' \[(\d+)\]")
# your character id: the owner id on your ships' <Vehicle Destroyed> lines
GEID_RE = re.compile(r"<AccountLoginCharacterStatus_Character> .*? geid (\d+) .*? name (\S+)")
ACTOR_KILL_RE = re.compile(
    r"<Actor Death> CActor::Kill: '([^']+)' \[\d+\] in zone '([^']*)' "
    r"killed by '([^']+)' \[\d+\] using '([^']*)' \[Class [^\]]*\] "
    r"with damage type '([^']*)'")
BLUEPRINT_RE = re.compile(r'Received Blueprint: (.*?): " \[(\d+)\]')
PLACE_RE = re.compile(r"<RequestLocationInventory> Player\[([^\]]+)\] requested inventory for Location\[([^\]]+)\]")
HAUL_RE = re.compile(r"^New Objective: Deliver (\d+)/(\d+) SCU of (.+?) to (.+?):?\s*$")
ATTACH_RE = re.compile(r"AttachmentReceived> Player\[[^\]]+\] Attachment\[[^,]+,\s*([^,]+),")
ATTACH_PORT_RE = re.compile(r"Port\[([a-zA-Z0-9_]+)\]")
# an item leaving you, by id: put down or handed in, stored in an inventory, dragged to the ground.
# A plain drop from the hand writes nothing.
GONE_RE = re.compile(r"AdditiveStatePlace::\w+\] '[^']*' \[\d+\] (?:placed '[^']*' \[(\d+)\]|placing '[^']*' \[(\d+)\](?! in itemport))"
                     r"|<Add Inventory Management Move>.*?Type\[Store\].*?StoredEntity\[\w*?_(\d+)\]"
                     r"|<OnInventoryStoreItem> Entity\[\w*?_(\d+) "
                     r"|drag and drop to ground item \[(\d+)\]")
GONE_MARKS = ("AdditiveStatePlace::", "Type[Store]", "<OnInventoryStoreItem>", "drag and drop to ground")
LOGIN_RE = re.compile(r"Handle\[([^\]]+)\]")
# mission ends (abandon raises no HUD notice) and the mission id a notice carries, as in sc_stats
MISSION_RE = re.compile(r"MissionId\[([^\]]+)\].*?CompletionType\[([^\]]+)\]")
# Leaving to the menu drops every open contract, and the game logs no EndMission for them.
# A 30k back onto the same shard keeps them: the marker is drawn again a second after spawning.
# Seen on every rejoin in 103 logs, Oct - Dec 2026.
JOIN_ADDR_RE = re.compile(r"<Join PU>.*?address\[([^\]]*)\](?:.*?port\[(\d+)\])?")
SHARD_RE = re.compile(r"<Join PU>.*?shard\[([^\]]*)\]")
SERVER_DROP_RE = re.compile(r"<Channel (?:Process )?Disconnect(?:ed|ion)> cause=(\d+)")
LOADED_RE = re.compile(r"Loading screen for (\S+) : \S+ closed after ([\d.]+) seconds")
MENU_MARK = "Requesting game mode Frontend_Main"
MAX_EVENTS, MAX_LOADS, LOAD_HUNG_S = 60, 40, 900
LEFT_CODES = {"30016", "30028"}       # you left, or were kicked for being idle
SEEN_MISSION_RE = re.compile(r"(?:MissionId: \[|missionId \[|MissionId\[)([0-9a-f-]{36})\]")
SEEN_MISSION_MARKS = ("CLocalMissionPhaseMarker::CreateMarker", 'Added notification "', "<EndMission>")
# drawn right before the Accepted notice: the contract's class, who generated it, and where the objective
# is. Metres from the centre of the body in its turning frame, or of a station's own zone.
CONTRACT_MARK_RE = re.compile(
    r"<CLocalMissionPhaseMarker::CreateMarker> .*?missionId \[([0-9a-f-]{36})\], generator name \[([^\]]*)\], "
    r"contract \[([^\]]*)\].*?objectiveId \[([^\]]*)\](?:.*?position \[x: (\S+), y: (\S+), z: ([^\]\s]+)\])?")
MAX_MARKED = 60
NOTIF_MISSION_RE = re.compile(r"MissionId: \[([0-9a-f-]+)\], ObjectiveId: \[([^\]]*)\]")
END_KIND = {"complete": "complete", "abandon": "abandoned", "fail": "failed", "failed": "failed"}
# the item's id, third field of Attachment[...]: the same id on a new port means the item moved
ATTACH_ID_RE = re.compile(r"Attachment\[[^,\]]+,\s*[^,\]]+,\s*(\d+)\]")
LINE_TS_RE = re.compile(r"^<(\d{4})-(\d\d)-(\d\d)T(\d\d):(\d\d):(\d\d)(?:\.\d+)?Z>")

# 5.0 surface places: the game starts tracking a place as you near it. Coordinates are metres
# from the planet centre. The name is missing on small spots (meteorite probes).
#   SURROGATE enabling grid surrogate tracking for cluster_ht_a_compound_l_002_low (Under Gap)
#   (-6164.377980 656490.255346 -754321.233211) in grid of nyx1
SURF_MARK = "grid surrogate tracking"
_NUM = r"(-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?)"
SURF_RE = re.compile(r"grid surrogate tracking for (\S+) (?:\((.+)\) )?\(" + _NUM + " " + _NUM + " " + _NUM
                     + r"\) in grid of (\S+)")
SURF_KIND_RE = re.compile(r"^(cluster|sector)_ht_a_([a-z]+)")


def surface_point(line):
    """(grid, key, [x, y, z, kind, named]) for a surface tracking line, else None. Named places
    key by name, unnamed ones by their code. Only clusters (kind from the code: habitation,
    science, xs, meteorite...) and terrain sectors (kind "sector") count."""
    m = SURF_RE.search(line)
    if not m:
        return None
    code, name, x, y, z, grid = m.groups()
    k = SURF_KIND_RE.match(code.lower())
    if not k:
        return None
    kind = "sector" if k.group(1) == "sector" else k.group(2)
    name = (name or "").strip()
    return grid.lower(), name or code, [round(float(x)), round(float(y)), round(float(z)), kind, bool(name)]


# Many notices run over two or more lines, each with its own timestamp:
#   Added notification "New Member Joined
#   Pilot_A has joined the party.: " [263] to queue. ...
NOTIF_ML_RE = re.compile(NOTIF_RE.pattern, re.S)
NOTIF_END_RE = re.compile(r'" \[\d+\]')
NOTIF_ID_RE = re.compile(r'" \[(\d+)\]')
TS_PREFIX_RE = re.compile(r"^<[^>]*>\s?")
EVENT_RE = re.compile(r"^\[(?:Notice|Error|Warning|Trace|Info|Debug)\]")   # a new log event, not a continuation
OWN_RE = re.compile(r"AttachmentReceived> Player\[([^\]]+)\]")
# 5.0 writes no death line. When you die, the items lost with your body are listed in one burst:
# "Adding non kept item [CSCActorCorpseUtils::PopulateItemPortForItemRecoveryEntitlement]> Item '<class>_<id> ..."
# Bursts also come for other players' bodies, so a burst only counts when it lists armor you wear.
CORPSE_MARK = "PopulateItemPortForItemRecoveryEntitlement"
CORPSE_CLS_RE = re.compile(r"Item '[^']*? - Class\(([^)]+)\)")
MARKER_RE = re.compile(r"(Streamed in|Streaming out) party marker id \d+\. TrackedEntityId: (\d+)")
QT_SEL_RE = re.compile(r"Player has selected point (\S+) as their destination")
QT_ROUTE_RE = re.compile(r"Successfully calculated route to (\S+) fuel estimate ([\d.]+)")
QT_SURF_RE = re.compile(r"Adding surface location (\S+) to end of route")
QT_FROM_RE = re.compile(r"Projected Start Location is (.+?) for route to destination (\S+)")
OBJ_RE = re.compile(r"^(New Objective|Objective Complete|Objective Withdrawn|Objective Failed):\s*(.+)$")
OBJ_STATE = {"New Objective": "active", "Objective Complete": "complete",
             "Objective Withdrawn": "withdrawn", "Objective Failed": "failed"}
DROP_RE = re.compile(r"^Deliver (\d+)/(\d+) SCU of (.+?) to (.+?)$")
REP_RE = re.compile(r"\[([\d/,]+) Rep\]")
MONEY_ASK_RE = re.compile(r"^(.+?) wants to send you (.+)$")
MONEY_SENT_RE = re.compile(r"^(.+?) has sent you$")
MEMBER_RE = {"New Member Joined": re.compile(r"^(.+) has joined the party\.$"),
             "Member Left": re.compile(r"^(.+) has left the party\.$"),
             "New Party Leader": re.compile(r"^(.+) is now party leader\.$"),
             "Party": re.compile(r"^(.+) connected\.$")}
NEW_QUIET_S = 10        # after you join a server or a party nobody counts as new for so long
PARTY_GONE = ("You have left the party.", "You have been kicked from the party.", "Party Disbanded")

MAX_NOTICES = 40
MAX_KILLS = 30
MAX_CONTRACTS = 30
MAX_ASKS = 20
# boarding a ship or vehicle joins its voice channel, 'Greycat MFC : its owner'
CHANNEL_RE = re.compile(r"^You have (joined|left) channel '(.+?) : ")
SHARE_MID_RE = re.compile(r"<MissionShared> .*?missionId\[([0-9a-fA-F-]+)\]")
# what happens to a prompt's banner. A party prompt's text runs over two lines, this is the second
SHARE_ACT_RE = re.compile(r'(?:Notification "Contract Shared: .*|> Party Invite Received: Accept Invitation\?: |'
                          r'> Party Launching: Join Party In PU\?: )" \[(\d+)\], Action: (\w+)')
MS_RE = re.compile(r"^<[^>]*?\.(\d{3})Z?>")


def _apart(a, b):
    return b - a


def _ms(line):
    """The milliseconds of a line's timestamp, line_time drops them."""
    m = MS_RE.match(line)
    return int(m.group(1)) / 1000 if m else 0.0
MAX_PLACES = 10
MAX_DEATHS = 20
MAX_BPS = 40
BP_AFTER_S = 6          # a contract's blueprints come this soon after it, 28 of 28 did. The receipt itself names none
MAX_OBJECTIVES = 20
PARTS = {"head": "h", "torso": "t", "chest": "t", "body": "t", "left arm": "la", "right arm": "ra",
         "left leg": "ll", "right leg": "rl"}
# the emergency services notice, then this 20 to 45 s later: you are back in a hospital bed with a healed body
SPAWN_MARK = "[CSessionManager::OnClientSpawned] Spawned!"
RESCUE_S = 300
# a med bed's surgery names every part, true for the ones it treated
HEAL_RE = re.compile(r"<MED BED HEAL> Actor: (\S+) .*Perform surgery event Success")
HEAL_PART_RE = re.compile(r"\b(head|torso|leftArm|rightArm|leftLeg|rightLeg): true\b")
HEAL_PARTS = {"head": "h", "torso": "t", "leftArm": "la", "rightArm": "ra", "leftLeg": "ll", "rightLeg": "rl"}
LEVEL = {"minor": "min", "moderate": "mod", "severe": "sev", "critical": "sev"}
GROUPS = (("alert", ("injury", "destroyed", "crimestat", "hostile", "warning")),
          ("msn", ("contract", "objective")),
          ("money", ("auec", "awarded", "reward")),
          ("people", ("party", "friend")),
          ("ship", ("hangar", "docking", "vehicle")),
          ("zone", ("armistice", "jurisdiction", "monitored")))


def clean(text):
    """A HUD notice as the player read it, minus markup (same rules as sc_stats._notif_clean)."""
    t = re.sub(r"</?EM\d>", "", text or "").replace("\xa0", " ")
    t = re.sub(r"\[[^\]]*\bRep\]\*?", "", t)
    t = re.sub(r"\[BP\]\*?", "", t)
    t = re.sub(r"\s+", " ", t).strip()
    return t.rstrip(":").strip()


def group_of(text):
    low = text.lower()
    # by how it starts: "New Objective: Neutralize all hostiles" is no alert, an item's name says nothing
    if low.startswith("received blueprint"):
        return "bp"
    if low.startswith(("new objective", "objective ", "contract ")):
        return "msn"
    for name, words in GROUPS:
        if any(w in low for w in words):
            return name
    return "tip"


def line_time(line):
    m = LINE_TS_RE.match(line)
    if not m:
        return None
    return float(calendar.timegm(tuple(int(x) for x in m.groups()) + (0, 0, 0)))


def rep_of(raw):
    """The rep a contract title's [N Rep] tag offers. A tiered tag (50/150/200) gives its top value."""
    m = REP_RE.search(raw or "")
    if not m:
        return None
    vals = [int(v.replace(",", "")) for v in m.group(1).split("/") if v.replace(",", "")]
    return max(vals) if vals else None


def real_mid(mid):
    """Notices outside a mission carry an all-zero MissionId."""
    return bool(mid) and mid.strip("0-") != ""


def title_match(shared, name):
    """A shared contract's title against an accepted one. Shared titles keep ~mission(...) placeholders."""
    parts = re.split(r"~mission\(\w*\)", shared)
    return re.fullmatch(".+?".join(re.escape(p) for p in parts), name) is not None


# QT route the player picked. 5.0 logs only a numeric id for the destination: the name comes from the
# telemetry stream once the jump starts. surface: the route ends on a planet's surface. from: start location.
QT_NONE = {"target": None, "id": None, "fuel": None, "surface": False, "from": None, "t": None}


# attackers the game only has a code for. The first that fits
_ATTACKERS = [(re.compile(p, re.I), n) for p, n in (
    (r"^AIModule_.*OrbitalSentry", "Orbital Sentry"), (r"^AIModule_.*_PDC(_|$)", "Point Defense Turret"),
    (r"^AIModule_.*SecurityNetwork", "Security Turret"), (r"^AIModule_", "Unmanned Turret"),
    (r"^PU_Pilots?(\W|_|$)", "NPC Pilot"), (r"^addon_fueltank", "Exploding Fuel Tank"))]


def attacker(name):
    """A readable name for what destroyed a vehicle, players and ships as they are."""
    return next((n for p, n in _ATTACKERS if p.search(name or "")), name)


GUN_RE = re.compile(r"_(rifle|smg|pistol|sniper|lmg|shotgun|glauncher|railgun)(_|$)")
GUN_PORTS = ("wep_stocked_3", "wep_stocked_2", "wep_sidearm")      # primary, secondary, sidearm


def gun_base(cls):
    """What a gun's class starts with, out of its magazine's: asad_rifle_energy_01_mag belongs to asad_rifle_energy_01_tint02."""
    return re.sub(r"_(mag|vial).*", "", str(cls).lower())


def is_gun(cls):
    c = str(cls or "").lower()
    return bool(GUN_RE.search(c)) and "_mag" not in c


def spare_mags(mags, gun):
    """[magazines on you for this gun, how many of them were in one before]. `mags`: {class: [all, used]}. Without a gun
    those of all guns. None for a tool. The medical gun's vials are no magazines."""
    if gun and not is_gun(gun):
        return None
    mine = [v for k, v in (mags or {}).items() if (str(gun).lower().startswith(gun_base(k)) if gun else GUN_RE.search(k))]
    return [sum(v[0] for v in mine), sum(v[1] for v in mine)]


class LogState:
    """State built from Game.log lines fed in order."""

    def __init__(self, place_name=None):
        self._place_name = place_name or (lambda code: None)
        self.reset()

    def reset(self):
        self._st = {"place": None, "jurisdiction": None, "armistice": None, "notices": [], "contracts": [],
                    "kills": [], "injuries": {}, "loadout": {}, "blueprints": 0, "bps": [], "seq": 0,
                    "asks": [], "party": {"members": [], "leader": None, "near": 0, "in": False},
                    "qt": dict(QT_NONE), "places": [], "me": None, "me_id": None, "deaths": [], "dead_at": None,
                    "surface": {}, "server": None, "joining": None,
                    "channels": [], "refined": []}
        self._nid = None
        self._marked = {}         # mission id -> {"cls", "gen", "pos": {objective id: [x, y, z]}}
        self._share_mids = []     # missions of shares whose notice is still to come
        self._bp_seen = set()     # one blueprint receipt is 2-4 lines sharing its notification id
        self._item_port = {}      # item id -> port it was last received on
        self._port_item = {}      # port -> item id on it
        self._fed = set()         # magazines that were in a gun, by id
        self._held = None         # class of the last gun in hand
        self._pend = None         # lines of a notice still waiting for its closing quote
        self._bare = None         # the last notice and its mission, a contract's end may come after it
        self._near = set()        # party markers streamed in
        self._heard = set()       # who was in this party before, in lower case
        self._quiet = None        # you joined a party then: who is named right after it was there before you
        self._qt_code = None      # raw quantum target, to pair the route line with it
        self._shard = None        # server shard you last joined
        self._drop = None         # disconnect code since then, None when none was logged
        self._phase = (None, None)    # "menu", "join", "in" or "quit", and since when
        self._cut = None              # disconnect code since the last join or menu
        self._end = None              # {"code", "t", "join": it never got onto the server} once you are off a server
        self._visit = self._next = None     # your last time on a server, the one being joined
        self._loads = []              # [[t, seconds]] of the joins in this log
        self._died, self._own = sc_deaths.DeathLog(), set()     # your deaths, the items you wore
        self._corpse = (None, False)  # (second of the current corpse burst, already counted as yours)

    def _event(self, kind, name, t):
        v = self._next or self._visit
        if v and v["t1"] is None:
            v["ev"].append({"t": t, "k": kind, "n": name})
            del v["ev"][:-MAX_EVENTS]
            if kind in v["n"]:
                v["n"][kind] += 1

    def _off(self, t, phase):
        """Off the server: the menu comes up or the game quits."""
        was, self._phase = self._phase[0], (phase, t)
        if was in ("in", "join"):
            self._end = {"code": self._cut, "t": t, "join": was == "join"}
            v = self._visit
            if was == "in" and v and v["t1"] is None:
                v.update(t1=t, code=self._cut)
        self._next = self._cut = None

    def _play(self, line, t):
        """Menu, join, on a server, from the lines every log has."""
        if MENU_MARK in line:
            self._off(t, "menu")
        elif "<SystemQuit>" in line:
            self._off(t, "quit")
        elif "Loading screen for " in line:
            m = LOADED_RE.search(line)
            if not m or m.group(1) == "Frontend_Main":
                return
            self._phase, self._end, self._cut = ("in", t), None, None
            if self._next:                      # none for Arena Commander and Star Marine
                self._visit, self._next = self._next, None
                if float(m.group(2)) <= LOAD_HUNG_S:
                    self._loads = (self._loads + [[t, float(m.group(2))]])[-MAX_LOADS:]

    def _joined(self, line, t=None):
        """A server join. Any but the first one drops the open contracts, unless a lost
        connection put you back on the same shard."""
        m = SHARD_RE.search(line)
        shard = m.group(1) if m else None
        lost = self._drop is not None and self._drop not in LEFT_CODES
        if self._shard is not None and not (lost and shard == self._shard):
            for c in self._st["contracts"]:
                if c["status"] == "active":
                    c["status"] = "dropped"
        self._shard, self._drop = shard, None
        if self._visit and self._visit["t1"] is None:       # from one server straight to the next
            self._visit.update(t1=t, code=self._cut)
        self._phase, self._cut, self._end = ("join", t), None, None
        self._next = {"shard": shard, "t0": t, "t1": None, "code": None, "ev": [],
                      "n": {"done": 0, "kill": 0, "death": 0, "bp": 0}}
        a = JOIN_ADDR_RE.search(line)
        self._st["server"] = {"shard": shard, "addr": a.group(1) if a else None,
                              "port": a.group(2) if a else None, "t": t}

    def _bp_from(self, t):
        """The contract a blueprint came with: the last one finished right before that promised one. None when there is none."""
        done = [c for c in self._st["contracts"] if c["status"] == "complete" and c["bp"]
                and t is not None and 0 <= t - c.get("end", c["t"]) <= BP_AFTER_S]
        return max(done, key=lambda c: c.get("end", c["t"]))["name"] if done else None

    def _qt_new(self, code, t):
        self._qt_code = code
        return dict(QT_NONE, target=self._place_name(code) or code, id=code, t=t)

    def _mark(self, line):
        m = CONTRACT_MARK_RE.search(line)
        if not m:
            return
        mid, gen, cls, oid, *pos = m.groups()
        rec = self._marked.pop(mid, None) or {"pos": {}}
        rec.update(gen=gen, cls=cls)
        try:
            rec["pos"][oid] = [round(float(v), 1) for v in pos]
        except (TypeError, ValueError):
            pass
        self._marked[mid] = rec
        while len(self._marked) > MAX_MARKED:
            del self._marked[next(iter(self._marked))]

    def died(self, body_re):
        """Your deaths in this log as sc_deaths writes them, sec is unix time."""
        return self._died.result(0, self._st["me"], self._own, body_re, _apart)

    def missions(self):
        """{"contracts": [...]} like state(), each contract also with cls and gen, each objective with
        its id and, where the game drew a marker, pos. marks has every marker of the contract, also
        of objectives the HUD hasn't announced. For sc_plan, Kestrel's state stays as it is."""
        out = []
        for c in self._st["contracts"]:
            rec = self._marked.get(c.get("mid")) or {"pos": {}}
            objs = [dict(o, pos=rec["pos"].get(o.get("id"))) for o in c["objectives"]]
            out.append(dict(c, objectives=objs, drops=[dict(d) for d in c["drops"]],
                            cls=rec.get("cls"), gen=rec.get("gen"), marks=dict(rec["pos"])))
        return {"contracts": out}

    def state(self):
        s = self._st
        me = (s["me"] or "").lower()
        p = s["party"]
        mags = self._mags()
        return {"place": s["place"], "jurisdiction": s["jurisdiction"], "armistice": s["armistice"],
                "notices": [dict(n) for n in s["notices"]],
                "contracts": [dict(c, objectives=[{k: o[k] for k in ("text", "state", "optional")}
                                                  for o in c["objectives"]],
                                   drops=[dict(d) for d in c["drops"]]) for c in s["contracts"]],
                "kills": [dict(k) for k in s["kills"]], "injuries": dict(s["injuries"]),
                "loadout": dict(s["loadout"]), "mags": mags, "spare": spare_mags(mags, self._gun()), "blueprints": s["blueprints"], "bps": [dict(b) for b in s["bps"]], "seq": s["seq"],
                "asks": [dict(a) for a in s["asks"]],
                "party": {"members": [m for m in p["members"] if m.lower() != me], "leader": p["leader"],
                          "near": len(self._near), "in": bool(p["in"] or p["members"] or self._near), **({"new": dict(p["new"])} if p.get("new") else {})},
                "qt": dict(s["qt"]), "places": [dict(x) for x in s["places"]], "me": s["me"], "me_id": s["me_id"],
                "deaths": [dict(d) for d in s["deaths"]], "dead_at": s["dead_at"],
                "server": dict(s["server"]) if s["server"] else None, "joining": s["joining"],
                "channels": list(s["channels"]), "refined": [dict(x) for x in s["refined"]],
                "play": {"phase": self._phase[0], "t": self._phase[1], "end": dict(self._end) if self._end else None,
                         "visit": dict(self._visit, ev=[dict(e) for e in self._visit["ev"]], n=dict(self._visit["n"]))
                         if self._visit else None, "loads": [list(x) for x in self._loads]},
                "surface": {g: {k: list(v) for k, v in pts.items()} for g, pts in s["surface"].items()}}

    def feed(self, line, t=None):
        if t is None:
            t = line_time(line) or time.time()
        s = self._st
        if any(k in line for k in sc_deaths.MARKS):
            self._died.feed(line, t, _apart)
        if "EALobbyQuit>" in line:      # leaving the menu's lobby: the region list and the join popup are next
            s["joining"] = t
        if MENU_MARK in line or "<SystemQuit>" in line or "Loading screen for " in line:
            self._play(line, t)
            return
        if "<Join PU>" in line:
            s["joining"], s["channels"] = None, []
            self._joined(line, t)
            return
        if "cause=" in line and "remoteAddr=<local>" not in line:
            m = SERVER_DROP_RE.search(line)
            if m:
                self._drop = self._cut = m.group(1)
        if any(c["status"] == "dropped" for c in s["contracts"]) and any(k in line for k in SEEN_MISSION_MARKS):
            m = SEEN_MISSION_RE.search(line)
            for c in s["contracts"] if m else ():
                if c["status"] == "dropped" and c.get("mid") == m.group(1):
                    c["status"] = "active"          # the game still has it
        if "CLocalMissionPhaseMarker::CreateMarker" in line:
            self._mark(line)
            return
        if "Received Blueprint:" in line:
            m = BLUEPRINT_RE.search(line)
            if m and (m.group(2), m.group(1)) not in self._bp_seen:
                self._bp_seen.add((m.group(2), m.group(1)))
                s["blueprints"] += 1
                s["bps"].append({"t": t, "n": m.group(1), "from": self._bp_from(t)})
                del s["bps"][:-MAX_BPS]
                self._event("bp", m.group(1), t)
        if SPAWN_MARK in line:
            if t is not None and s["dead_at"] is not None and 0 <= t - s["dead_at"] <= RESCUE_S:
                s["injuries"] = {}
            return
        if "<MED BED HEAL>" in line:
            m = HEAL_RE.search(line)
            if m and (not s.get("me") or m.group(1).lower() == s["me"].lower()):
                for k in HEAL_PART_RE.findall(line):
                    s["injuries"].pop(HEAL_PARTS[k], None)
            return
        if SURF_MARK in line:
            pt = surface_point(line)
            if pt:
                s["surface"].setdefault(pt[0], {})[pt[1]] = pt[2]
            return
        if '], Action: ' in line and SHARE_ACT_RE.search(line):
            self._share_step(line, t)
            return
        if self._pend is not None:
            body = TS_PREFIX_RE.sub("", line, count=1)
            if not EVENT_RE.match(body):
                self._pend.append(body)
                if NOTIF_END_RE.search(body):
                    whole, self._pend = "\n".join(self._pend), None
                    self._notif_line(whole, t)
                elif len(self._pend) > 8:
                    self._pend = None
                return
        if "<Vehicle Destroyed>" in line:
            m = VKILL_RE.search(line)
            if m:
                s["kills"].append({"t": t, "cls": m.group(2), "level": int(m.group(6)),
                                   "reason": m.group(4), "killer": attacker(m.group(7)), "npc": attacker(m.group(7)) != m.group(7),
                                   "by_me": s["me"] is not None and m.group(7) == s["me"],
                                   "mine": s["me_id"] is not None and m.group(3) == s["me_id"]})
                if s["kills"][-1]["by_me"]:
                    self._event("kill", m.group(2), t)
                del s["kills"][:-MAX_KILLS]
            return
        if "<MissionShared>" in line:
            m = SHARE_MID_RE.search(line)
            if m:
                self._share_mids = [q for q in self._share_mids if t - q[1] < 10] + [(m.group(1), t)]
            return
        if CORPSE_MARK in line:
            self._corpse_item(line, t)
            return
        if "<Actor Death>" in line:
            m = ACTOR_KILL_RE.search(line)
            if m and s["me"] is not None and m.group(1) == s["me"]:
                s["deaths"].append({"t": t, "killer": m.group(3), "zone": m.group(2)})
                self._event("death", None, t)
                del s["deaths"][:-MAX_DEATHS]
            return
        if "<RequestLocationInventory>" in line:
            m = PLACE_RE.search(line)
            if m and not m.group(2).startswith("INVALID"):
                name = self._place_name(m.group(2)) or m.group(2)
                if name != s["place"]:
                    s["places"].append({"name": name, "t": t})
                    del s["places"][:-MAX_PLACES]
                s["place"] = name
            return
        if "AttachmentReceived>" in line:
            m = OWN_RE.search(line)
            if m:
                s["me"] = m.group(1)          # attachment lines are only ever the player's own
            m, p = ATTACH_RE.search(line), ATTACH_PORT_RE.search(line)
            if m and p:
                self._attach(p.group(1), m.group(1).strip(), ATTACH_ID_RE.search(line))
            m = ATTACH_ID_RE.search(line)
            if m:
                self._own.add(m.group(1))
            return
        if any(k in line for k in GONE_MARKS):
            m = GONE_RE.search(line)
            if m:
                self._gone(next(x for x in m.groups() if x))
            return
        if "<CPartyMarkerComponent" in line:
            m = MARKER_RE.search(line)
            if m:
                (self._near.add if m.group(1) == "Streamed in" else self._near.discard)(m.group(2))
            return
        if "OnPlayerSelectedQuantumTarget" in line:
            m = QT_SEL_RE.search(line)
            if m:
                self._qt_code = m.group(1)
                s["qt"] = self._qt_new(m.group(1), t)
            return
        if "Projected Start Location is" in line:
            m = QT_FROM_RE.search(line)
            if m and m.group(2) == self._qt_code:
                s["qt"]["from"] = m.group(1).strip()
            return
        if "Adding surface location" in line:
            m = QT_SURF_RE.search(line)
            if m and m.group(1) == self._qt_code:
                s["qt"]["surface"] = True
            return
        if "Successfully calculated route" in line:
            m = QT_ROUTE_RE.search(line)
            if m:
                if m.group(1) != self._qt_code:
                    self._qt_code = m.group(1)
                    s["qt"] = self._qt_new(m.group(1), t)
                s["qt"]["fuel"] = float(m.group(2))
            return
        if "<AccountLoginCharacterStatus_Character>" in line:
            m = GEID_RE.search(line)
            if m:
                s["me_id"] = m.group(1)
            return
        if "Handle[" in line and "login" in line.lower():
            m = LOGIN_RE.search(line)
            if m:
                s["me"] = m.group(1)
            return
        if "<Decline invitation>" in line:
            self._close("party", None)
            return
        if "<EndMission>" in line:
            m = MISSION_RE.search(line)
            if m:
                hit = next((c for c in reversed(s["contracts"]) if c.get("mid") == m.group(1)), None)
                if hit and hit["status"] == "active":
                    hit["status"], hit["end"] = END_KIND.get(m.group(2).strip().lower(), "ended"), t
                    if hit["status"] in ("complete", "failed"):
                        self._event("done" if hit["status"] == "complete" else "failed", hit["name"], t)
                    if hit["status"] == "complete":       # 5.0 sends no Objective Complete for the last step
                        for o in hit["objectives"]:
                            if o.get("state") == "active":
                                o["state"] = "complete"
                    if self._bare and self._bare[1] == m.group(1):       # its notice came first
                        self._titled(*self._bare)
            return
        if 'Added notification "' in line:
            if NOTIF_RE.search(line):
                self._notif_line(line, t)
            else:
                self._pend = [line]

    def _notif_line(self, line, t):
        m = NOTIF_ML_RE.search(line)
        if not m:
            return
        mm = NOTIF_MISSION_RE.search(line)
        mid = mm.group(1) if mm else None
        n = NOTIF_ID_RE.search(line)
        self._nid = n.group(1) if n else None
        parts = [p for p in (clean(x) for x in m.group(1).split("\n")) if p]
        self._notice(": ".join(parts), t, mid, mm.group(2) if mm else None, parts, m.group(1))

    def _corpse_item(self, line, t):
        """One item of a corpse burst. The first item that is armor you wear makes it your death:
        injuries are gone, the death is listed."""
        m = CORPSE_CLS_RE.search(line)
        if not m:
            return
        sec = int(t) if t is not None else None
        if self._corpse[0] != sec:
            self._corpse = (sec, False)
        if self._corpse[1]:
            return
        s = self._st
        worn = {str(v).lower() for k, v in s["loadout"].items() if str(k).startswith("Armor_")}
        if m.group(1).strip().lower() in worn:
            self._corpse = (sec, True)
            s["injuries"] = {}
            s["deaths"].append({"t": t, "killer": None, "zone": None})
            self._event("death", None, t)
            del s["deaths"][:-MAX_DEATHS]

    def _gun(self):
        """The gun the magazine count is for: in hand, else the last one you held and still wear, else the first you wear."""
        lo = self._st["loadout"]
        hand = lo.get("weapon_attach_hand_right")
        if is_gun(hand):
            return hand
        worn = [lo[p] for p in GUN_PORTS if is_gun(lo.get(p))]
        return self._held if self._held in worn else worn[0] if worn else None

    def _attach(self, port, cls, idm):
        """An item lands on a port. It leaves the port it was on before (a drawn rifle leaves wep_stocked_3,
        a helmet hung on the hook leaves the hand), and whatever held this port before is gone from it."""
        lo = self._st["loadout"]
        iid = idm.group(1) if idm else None
        old = self._port_item.pop(port, None)
        if old is not None and old != iid:
            self._item_port.pop(old, None)
        if iid is not None:
            prev = self._item_port.get(iid)
            if prev is not None and prev != port and self._port_item.get(prev) == iid:
                lo.pop(prev, None)
                del self._port_item[prev]
            self._item_port[iid] = port
            self._port_item[port] = iid
        lo[port] = cls
        if port == "magazine_attach" and iid is not None:
            self._fed.add(iid)
        if port == "weapon_attach_hand_right" and is_gun(cls):
            self._held = cls

    def _mags(self):
        """Magazines on you by class: {class: [all, how many were in a gun before]}. A half empty one goes back to its
        slot and counts on, an empty one is dropped. How many rounds are left is in no log."""
        out = {}
        for port, cls in self._st["loadout"].items():
            if re.fullmatch(r"magazine_attach_\d+", port) and cls != "Default":
                n = out.setdefault(cls.lower(), [0, 0])
                n[0] += 1
                n[1] += self._port_item.get(port) in self._fed
        return out

    def _gone(self, iid):
        """The item left you: its port is empty again."""
        port = self._item_port.pop(iid, None)
        if port is not None and self._port_item.get(port) == iid:
            del self._port_item[port]
            self._st["loadout"].pop(port, None)

    def _ask(self, kind, who, what, t):
        asks = self._st["asks"]
        hit = next((a for a in asks if a["open"] and (a["kind"], a["who"], a["what"]) == (kind, who, what)), None)
        if hit:                   # the same prompt again (a contract shared twice) refreshes it
            asks.remove(hit)
        asks.append({"kind": kind, "who": who, "what": what, "t": t, "open": True, "nid": self._nid, "up": None, "fade": None,
                     "gone": None})
        del asks[:-MAX_ASKS]

    def _share_step(self, line, t):
        """A prompt's banner: Next = it's on screen, StartFade 5 s later (20 s for a party's), Remove. An answer removes it in the same moment
        it fades, left alone the two are a second apart."""
        m = SHARE_ACT_RE.search(line)
        a = m and next((a for a in reversed(self._st["asks"]) if a.get("nid") == m.group(1)), None)
        if not a:
            return
        t += _ms(line)
        if m.group(2) == "Next":
            a["up"] = t
        elif m.group(2) == "StartFade":
            a["fade"] = t
        elif m.group(2) == "Remove" and a["gone"] is None:
            a["gone"] = t
            if a["fade"] is not None and t - a["fade"] < .3:
                a["open"] = False

    def _close(self, kind, test, every=False):
        """Close the newest open ask of `kind` that passes `test` (any when None), or all of them."""
        for a in reversed(self._st["asks"]):
            if a["open"] and a["kind"] == kind and (test is None or test(a)):
                a["open"] = False
                if not every:
                    return

    def _contract_for(self, mid):
        cs = self._st["contracts"]
        return (next((c for c in reversed(cs) if real_mid(mid) and c.get("mid") == mid), None)
                or next((c for c in reversed(cs) if c["status"] == "active"), None))

    def _objective(self, kind, body, t, mid, oid):
        c = self._contract_for(mid)
        if not c:
            return
        opt = body.upper().startswith("OPTIONAL:")
        text = body[len("OPTIONAL:"):].strip() if opt else body
        objs = c["objectives"]
        o = (next((o for o in objs if oid and o["id"] == oid), None)
             or next((o for o in objs if o["text"] == text), None))
        if o is None:
            o = {"id": oid, "text": text, "optional": opt}
            objs.append(o)
            del objs[:-MAX_OBJECTIVES]
        # a respawn re-announces objectives: one that is done stays done
        if not (o.get("state") == "complete" and OBJ_STATE[kind] == "active" and oid and o["id"] == oid):
            o.update(text=text, state=OBJ_STATE[kind])
        m = DROP_RE.match(text)
        if m:
            a, b, cargo, to = int(m.group(1)), int(m.group(2)), m.group(3).strip(), m.group(4).strip()
            d = next((d for d in c["drops"] if (d["cargo"], d["to"]) == (cargo, to)), None)
            if d is None:
                c["drops"].append({"cargo": cargo, "a": a, "b": b, "to": to})
            else:
                d.update(a=a, b=b)
        live = [o for o in objs if o["state"] == "active"]
        c["objective"] = (live or objs)[-1]["text"]     # none left open: the last one, with its final count

    def _party(self, title, body, t=None):
        """Party notices: two lines, a title and the line naming who."""
        p = self._st["party"]
        if title in PARTY_GONE:
            p.update(members=[], leader=None, new=None, **{"in": False})
            self._near.clear()
            self._heard.clear()
            return True
        if title in ("You have joined", "You have created") and body == "party":
            p.update(members=[], leader=self._st["me"] if title == "You have created" else None, new=None, **{"in": True})
            self._heard.clear()
            self._quiet = t if title == "You have joined" else None
            if title == "You have joined":
                # the log names nobody who is already in it. Who invited you is, a minute ago at most
                who = next((a["who"] for a in reversed(self._st["asks"]) if a["kind"] == "party"), None)
                last = next((a["t"] for a in reversed(self._st["asks"]) if a["kind"] == "party"), 0)
                if who and t is not None and t - last <= 60:
                    p["members"].append(who)
                self._close("party", None)
            return True
        rx = MEMBER_RE.get(title)
        m = rx.match(body) if rx and body else None
        if not m:
            return False
        name = m.group(1).strip()
        known = next((x for x in p["members"] if x.lower() == name.lower()), None)
        if title == "Member Left":
            if known:
                p["members"].remove(known)
            if p["leader"] and p["leader"].lower() == name.lower():
                p["leader"] = None
            return True
        if not known and name.lower() != (self._st["me"] or "").lower():
            p["members"].append(name)
            if title == "New Member Joined" and name.lower() not in self._heard and self._settled(t) and not (
                    p.get("new") and 0 <= t - p["new"]["t"] < 5):       # several at once are one sound
                p["new"] = {"t": t, "who": name}
        self._heard.add(name.lower())
        if title == "New Party Leader":
            p["leader"] = name
        return True

    def _settled(self, t):
        """On a server and in the party for a while: the names that come with joining aren't new."""
        return (t is not None and self._phase[0] == "in" and self._phase[1] is not None and t - self._phase[1] >= NEW_QUIET_S
                and not (self._quiet is not None and 0 <= t - self._quiet < NEW_QUIET_S))

    def _asks(self, txt, parts, t, raw=None):
        title, body = parts[0], (parts[1] if len(parts) > 1 else "")
        if body == "Party Invite Received: Accept Invitation?":
            self._ask("party", title, None, t)
        elif body == "Friend Request: Add to Friends?":
            self._ask("friend", title, None, t)
        elif body == "Party Launching: Join Party In PU?" and title.startswith("Initiated by "):
            who = title[len("Initiated by "):].strip()
            self._ask("launch", who, None, t)
            p = self._st["party"]           # only the leader can launch
            if p["in"]:
                p["leader"] = who
                if who.lower() not in [x.lower() for x in p["members"]]:
                    p["members"].append(who)
        elif title == "Friend Added" and body:
            self._close("friend", lambda a: (a["who"] or "").lower() == body.lower())
        elif title in ("Party Launch Accepted", "Party Launch Failed"):
            self._close("launch", None, every=True)
        elif txt.startswith("Contract Shared: "):
            self._ask("contract", None, txt[len("Contract Shared: "):].strip(), t)
            mid = self._share_mids.pop(0)[0] if self._share_mids else None
            self._st["asks"][-1].update(mid=mid, rep=rep_of(raw), bp="[BP]" in (raw or ""))
        elif MONEY_ASK_RE.match(title):
            m = MONEY_ASK_RE.match(title)
            self._ask("money", m.group(1).strip(), m.group(2).strip(), t)
        elif MONEY_SENT_RE.match(title):
            who = MONEY_SENT_RE.match(title).group(1).strip()
            for a in reversed(self._st["asks"]):
                if a["open"] and a["kind"] == "money" and a["who"] == who:
                    a["open"], a["took"] = False, True
                    break
        else:
            return False
        return True

    def _titled(self, notice, mid):
        """5.0 ends a contract with its bare title as the notice. In the feed it reads as 4.x wrote it: Contract Complete: title."""
        c = next((c for c in reversed(self._st["contracts"]) if real_mid(mid) and c.get("mid") == mid and c["name"] == notice["text"]), None)
        if c:
            notice["group"] = "msn"
            if c["status"] in ("complete", "failed"):
                notice["text"] = f"Contract {c['status'].capitalize()}: {c['name']}"

    def _notice(self, txt, t, mid=None, oid=None, parts=None, raw=None):
        if not txt or "UNINITIALIZED" in txt:       # the game's own placeholder, a text it had not filled in yet
            return
        s = self._st
        s["notices"].append({"t": t, "text": txt, "group": group_of(txt)})
        self._titled(s["notices"][-1], mid)
        self._bare = (s["notices"][-1], mid)
        s["seq"] += 1             # notices are capped, the count of notices seen is not
        del s["notices"][:-MAX_NOTICES]
        parts = parts or [txt]
        m = sc_mining.DONE_RE.match(parts[0])
        if m:                     # at login the game says it again for an order that still waits
            s["refined"] = s["refined"][-19:] + [{"t": t, "n": int(m.group(1) or 1), "st": m.group(2),
                                                  "login": self._phase[0] != "in" or t - self._phase[1] < 120}]
        m = CHANNEL_RE.match(parts[0])
        if m:
            s["channels"] = [c for c in s["channels"] if c != m.group(2)][-4:] + ([m.group(2)] if m.group(1) == "joined" else [])
        if self._asks(txt, parts, t, raw):
            return
        if len(parts) > 1 and self._party(parts[0], parts[1], t):
            return
        if len(parts) == 1 and parts[0] in PARTY_GONE and self._party(parts[0], ""):
            return
        low = txt.lower()
        if "local emergency services are en route" in low:      # logged at every death, backspace included
            s["dead_at"] = t
        if low.startswith("entering armistice zone"):
            s["armistice"] = True
            return
        if low.startswith("leaving armistice zone"):
            s["armistice"] = False
            return
        m = JURIS_RE.match(txt)
        if m:
            s["jurisdiction"] = (m.group(1) or m.group(2)).strip()
            return
        m = CONTRACT_NOTIF_RE.match(txt)
        if m:
            status = {"Accepted": "active", "Complete": "complete", "Failed": "failed"}[m.group(1)]
            name = m.group(2)
            if status == "active":
                same = lambda a: real_mid(mid) and a.get("mid") == mid
                for a in s["asks"]:         # answered already by its banner, or taken later
                    if a["kind"] == "contract" and same(a):
                        a["open"], a["took"] = False, True
                        break
                else:
                    self._close("contract", lambda a: title_match(a["what"], name))
            by_mid = next((c for c in reversed(s["contracts"]) if real_mid(mid) and c.get("mid") == mid), None)
            hit = by_mid or next((c for c in reversed(s["contracts"]) if c["name"] == name), None)
            if hit and status != "active":
                if hit["status"] != status:
                    self._event("done" if status == "complete" else "failed", name, t)
                    hit["end"] = t
                hit["status"] = status
            elif status == "active" and by_mid and by_mid["status"] == "active":
                pass        # 5.0 re-announces open contracts after a respawn: same mission, keep it
            elif status == "active" or not hit:
                hit = {"name": name, "status": status, "objective": None, "t": t, "mid": mid,
                       "objectives": [], "drops": [], "rep": None, "bp": False}
                s["contracts"].append(hit)
                del s["contracts"][:-MAX_CONTRACTS]
            rep = rep_of(raw)
            if rep is not None:
                hit["rep"] = rep
            if "[BP]" in (raw or ""):
                hit["bp"] = True
            return
        m = OBJ_RE.match(txt)
        if m:
            self._objective(m.group(1), m.group(2).strip(), t, mid, oid)
            return
        m = INJURY_RE.match(txt)
        if m:
            part = PARTS.get(m.group(2).strip().lower())
            if part:
                s["injuries"][part] = LEVEL[m.group(1).lower()]


class LiveTail:
    """Follows one Game.log. `path_fn` returns the file to follow (or None)."""

    def __init__(self, path_fn, place_name=None):
        self._path_fn = path_fn
        self._state = LogState(place_name)
        self._path = None
        self._pos = 0
        self._rest = b""
        self._lock = threading.Lock()

    def poll(self):
        with self._lock:
            path = self._path_fn()
            if not path or not os.path.isfile(path):
                return
            size = os.path.getsize(path)
            if path != self._path or size < self._pos:
                self._state.reset()
                self._path, self._pos, self._rest = path, 0, b""
            if size == self._pos:
                return
            with open(path, "rb") as fh:
                fh.seek(self._pos)
                chunk = fh.read(size - self._pos)
            self._pos += len(chunk)
            data = self._rest + chunk
            lines = data.split(b"\n")
            self._rest = lines.pop()
            for raw in lines:
                self._state.feed(raw.decode("utf-8", "replace").rstrip("\r"))

    def state(self):
        with self._lock:
            return self._state.state()

    def missions(self):
        with self._lock:
            return self._state.missions()

    def died(self, body_re):
        with self._lock:
            return self._state.died(body_re)

    def written(self):
        """When the followed log was last written, None without one."""
        try:
            return os.path.getmtime(self._path)
        except (OSError, TypeError):
            return None


_TAIL = {"tail": None, "thread": None}
_TAIL_LOCK = threading.Lock()
def share_ages(log, now=None):
    """Seconds since each prompt was logged, its banner came up and left. A tablet's clock can be off."""
    now = time.time() if now is None else now
    for a in (log or {}).get("asks") or []:
        if "up" in a:
            a["age"] = {k: None if a.get(f) is None else round(now - a[f], 2) for k, f in (("added", "t"), ("up", "up"), ("gone", "gone"))}
    new = ((log or {}).get("party") or {}).get("new")
    if new:
        new["age"] = round(now - new["t"], 2)
    return log


def get_missions():
    """LogState.missions() of the running tail, no contracts before get_state() started it."""
    tail = _TAIL["tail"]
    return tail.missions() if tail else {"contracts": []}


def get_died(body_re):
    """LogState.died() of the running tail."""
    tail = _TAIL["tail"]
    return tail.died(body_re) if tail else []


def following():
    """Has a Game.log been read already?"""
    tail = _TAIL["tail"]
    return bool(tail and tail._path)


def last_written():
    tail = _TAIL["tail"]
    return tail.written() if tail else None


POLL_S = .4         # a shared contract can be answered for 5 s, Kestrel counts them down


def get_state(path_fn, place_name=None):
    """The live log state. The first call starts one background tail on `path_fn`."""
    with _TAIL_LOCK:
        if _TAIL["tail"] is None:
            tail = LiveTail(path_fn, place_name)
            tail.poll()

            def run():
                while True:
                    time.sleep(POLL_S)
                    try:
                        tail.poll()
                    except Exception:
                        pass

            th = threading.Thread(target=run, name="livelog", daemon=True)
            th.start()
            _TAIL.update(tail=tail, thread=th)
        return _TAIL["tail"].state()
