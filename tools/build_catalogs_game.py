"""Writes sc_blueprints.json and sc_missions.json from the game's own records, in the shapes
BlueprintIndex and MissionIndex keep. The SC-Wiki API is behind the game after a big patch.

  py -3 tools/build_catalogs_game.py --dcb D:/SC-Extract/dcb
      --loc D:/SC-Extract/loc/Data/Localization/english/global.ini --version 5.0.205-LIVE.13468618
      [--check scmdb.json] [--starstrings contracts.ini]

--version is the build the records were unpacked from. --check compares with a merged-*.json of
scmdb.net and prints every kind of difference, nothing of it goes into the lists.
--starstrings is src/For_Tool_Creators/contracts.ini of github.com/MrKraken/StarStrings. Where its blueprints differ, it wins:
a contract that is switched off in the game but has blueprints there stays, marked "nr", and a text that only one
contract uses adds the blueprints missing here.

Blueprints: k record name, c output class, n name, g category, d default, u [[contract, chance, title]], m len(u).
Missions: [debug, title, faction, rank index, standing, its rep, rep given, [[faction, rep]...], blueprints?,
[systems], wiki url, {"also": [[faction, standing, rep]...], "once": 1, "min": minutes, "nr": 1 not released,
"cat": the category it stands under in mobiGlas, Contracts, only when the game has a name for it}].
A faction can keep several tracks (Covalex: Hauling and Standing), each with its own steps. The one most contracts
use goes by the faction's name, the others are "Covalex (Standing)". Affinity is a hidden value, it is left out.
"also" are further standings the contract asks for, in 5.0 mostly the guild's.
Older contracts (ContractLegacy) only name a mission broker entry, standing, rep, title and place are in there.
Contracts marked notForRelease or workInProgress, or with a handler or template marked so, are left out, see --starstrings.
Developer tool, not part of the app."""
import argparse
import collections
import datetime
import glob
import json
import os
import re
import sys
import xml.etree.ElementTree as ET
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..")
KINDS = ("Contract", "CareerContract", "ContractLegacy")
SYSTEMS = ("Stanton", "Pyro", "Nyx")
#: faction track and its scope: mobiGlas shows them, sc_delphi reads them, no contract counts for them
SHOWN = (("Civilian Defense Force", "Emergency"), ("Foxwell Enforcement (Security)", "Security"))
REF = re.compile(r'__ref="([0-9a-f-]{36})"')


def read(p):
    with open(p, encoding="utf-8", errors="replace") as fh:
        return fh.read()


def parse_all(pattern):
    out = []
    for f in glob.glob(pattern, recursive=True):
        try:
            out.append((f, ET.parse(f).getroot()))
        except ET.ParseError:
            print("unreadable:", f)
    return out


def off(e):
    return e is not None and (e.get("notForRelease") == "1" or e.get("workInProgress") == "1")


class Game:
    def __init__(self, dcb, loc):
        self.rec = os.path.join(dcb, "libs/foundry/records")
        self.loc = {}
        for line in read(loc).lstrip("\ufeff").splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                self.loc[k.split(",")[0].strip().lower()] = v.strip()
        by = lambda p: {r.get("__ref"): r for _, r in parse_all(os.path.join(self.rec, p))}
        self.standings, self.scopes = by("reputation/standings/**/*.xml"), by("reputation/scopes/**/*.xml")
        self.amounts = {k: int(float(r.get("reputationAmount") or 0)) for k, r in by("reputation/rewards/**/*.xml").items()}
        self.factions = by("factions/factionreputation/**/*.xml")
        self.templates = by("contracts/contracttemplates/**/*.xml")
        self.types = {k: self.loc.get((r.get("LocalisedTypeName") or "").lstrip("@").lower()) for k, r in by("missiontype/**/*.xml").items()}
        self.pools = {}
        for ref, r in by("crafting/blueprintrewards/**/*.xml").items():
            self.pools[ref] = [x.get("blueprintRecord") for x in r.iter("BlueprintReward")]
        star = by("starmap/**/*.xml")
        self.parents = {k: r.get("parent") for k, r in star.items()}
        self.brokers = by("missionbroker/**/*.xml")
        self.areas = {k: [x.get("value") for x in r.iter("Reference")] for k, r in by("missiondata/pu_missionlocality/**/*.xml").items()}
        self.star = {k: r.tag.split(".", 1)[-1] for k, r in star.items()}

    def category(self, ref):
        """The category of a contract by its template, None when the game has no name for it."""
        t = self.templates.get(ref)
        info = t.find(".//ContractDisplayInfo") if t is not None else None
        name = self.types.get(info.get("type")) if info is not None else None
        return name if name and name[0].isupper() else None       # "local" and "<= UNINITIALIZED =>" are no tabs

    def text(self, key):
        v = self.loc.get((key or "").lstrip("@").lower(), "") if (key or "").startswith("@") else ""
        return "" if re.search(r"placeholder|uninitialized", v, re.I) else re.sub(r"<[^>]+>", "", v).replace("\xa0", " ").strip()

    def faction(self, ref):
        r = self.factions.get(ref)
        return self.text(r.get("displayName")) if r is not None else ""

    def tracks(self):
        """Which track of a faction is its main one: {faction ref: scope ref}"""
        n = collections.defaultdict(collections.Counter)
        for h, c in self.contracts():
            br = self.brokers.get(c.get("missionBrokerEntry"))
            if off(h) or off(c) or off(br) or off(self.templates.get(c.get("template"))):
                continue
            for e in (c, br):
                for a in e.iter() if e is not None else ():
                    if a.tag in ("contractResultReputationAmounts", "SReputationAmountParams"):
                        n[a.get("factionReputation")][a.get("reputationScope")] += 1
        return {f: next((s for s, _ in c.most_common() if not self.hidden(s)), None) for f, c in n.items()}

    def hidden(self, scope):
        r = self.scopes.get(scope)
        return r is None or r.get("scopeName") == "Affinity"

    def track(self, ref, scope):
        """The name a faction's track goes by, "" for one that is hidden."""
        who = self.faction(ref)
        if not who or self.hidden(scope):
            return ""
        if not hasattr(self, "main"):
            self.main = self.tracks()
        if self.main.get(ref, scope) in (scope, None):
            return who
        s = self.scopes[scope]
        own = self.text(s.get("displayName")) or re.sub(r"(?<=[a-z])(?=[A-Z])", " ", s.get("scopeName").split("_")[0])
        return f"{who} ({own})"

    def ladder(self, scope):
        """[[standing ref, name, rep]...], lowest first, and the ceiling"""
        r = self.scopes.get(scope)
        if r is None:
            return [], 0
        out = []
        for x in r.iter("Reference"):
            s = self.standings.get(x.get("value"))
            if s is not None:
                out.append([x.get("value"), self.text(s.get("displayName")), int(float(s.get("minReputation") or 0))])
        m = r.find("standingMap")
        return sorted(out, key=lambda x: x[2]), int(float(m.get("reputationCeiling") or 0)) if m is not None else 0

    def standing(self, ref):
        s = self.standings.get(ref)
        return (self.text(s.get("displayName")), int(float(s.get("minReputation") or 0))) if s is not None else ("", 0)

    def systems(self, boxes, broker, name):
        """Star systems a contract's own places are in, else the one its name says."""
        got, places = set(), []
        for e in boxes:
            for x in e.iter() if e is not None else ():
                if x.tag == "ContractPrerequisite_Location":
                    places.append(x.get("locationAvailable"))
                elif x.tag == "ContractPrerequisite_Locality":
                    places += self.areas.get(x.get("localityAvailable"), [])
        if broker is not None:
            places.append(broker.get("locationMissionAvailable"))
            places += self.areas.get(broker.get("localityAvailable"), [])
        for ref in places:
            seen = 0
            while ref and seen < 12:
                n = self.star.get(ref, "")
                hit = next((s for s in SYSTEMS if re.match(s + r"(\d|_|$|system|star)", n, re.I)), None)
                if hit:
                    got.add(hit)
                    break
                ref, seen = self.parents.get(ref), seen + 1
        return [s for s in SYSTEMS if s in got] or [s for s in SYSTEMS if re.search(rf"(^|_){s}(\d|_|$)", name, re.I)]

    def contracts(self):
        for f, root in parse_all(os.path.join(self.rec, "contracts/contractgenerator/**/*.xml")):
            for h in root.iter():
                if not h.tag.startswith("ContractGeneratorHandler"):
                    continue
                for c in h.iter():
                    if c.tag in KINDS and c.get("debugName"):
                        yield h, c


def plain(s):
    """A blueprint's name without the "(Cooler)" StarStrings adds, letters and digits only."""
    return re.sub(r"[^a-z0-9]", "", s.lower().replace("\xa0", " "))


def starstrings(path):
    """[([contracts of one text], [blueprint names])]"""
    out = []
    for line in read(path).lstrip("\ufeff").splitlines():
        text, sep, names = line.partition("=")[2].partition("Debug Name(s):</EM4>")
        at = text.find("Blueprint")
        if sep and at >= 0:
            who = [x.strip() for x in re.split(r"\\n|,|</?EM\d>|\s-\s", names)]
            out.append(([x for x in who if re.fullmatch(r"[\w\-./ ]{4,}", x)], [x.strip() for x in re.findall(r"\\n- ([^\\]+)", text[at:])]))
    return [x for x in out if x[0] and x[1]]


def missions(g, urls, keep=()):
    """keep: contracts in lower case that stay although they are switched off"""
    rows, seen, uses, left_out, unlock = [], set(), {}, 0, {}
    index = {}
    for h, c in g.contracts():
        name = c.get("debugName")
        br = g.brokers.get(c.get("missionBrokerEntry"))
        dark = off(h) or off(c) or off(br) or off(g.templates.get(c.get("template")))
        if dark and (name.lower() not in keep or not any(True for _ in c.iter("BlueprintRewards"))):
            left_out += 1
            continue
        fac_ref = h.get("factionReputation")
        title = next((g.text(p.get("value")) for p in list(c.iter("ContractStringParam")) + list(h.findall("contractParams//ContractStringParam"))
                      if p.get("param") == "Title"), "")
        gains, bps = [], []
        res = c.find("contractResults")
        for r in (res.iter() if res is not None else ()):
            flags = r.find("missionResults")
            first = flags[0].get("value") if flags is not None and len(flags) else "1"
            if first != "1" and r.tag != "BlueprintRewards":      # rep for failing or leaving. Wikelo gives a blueprint on accepting
                continue
            for a in r.findall("contractResultReputationAmounts"):
                n, who = g.amounts.get(a.get("reward"), 0), g.track(a.get("factionReputation"), a.get("reputationScope"))
                if n > 0 and who:
                    gains.append([who, n])
                    uses[who] = a.get("reputationScope")
            if r.tag == "BlueprintRewards":
                bps.append((r.get("blueprintPool"), round(float(r.get("chance") or 1), 3)))
        asks = []
        if c.get("minStanding"):
            asks.append((fac_ref, h.get("reputationScope"), c.get("minStanding")))
        own = c.find("additionalPrerequisites")
        base = h.find("defaultAvailability")
        for box in (own, base):
            for p in (box.iter("ContractPrerequisite_Reputation") if box is not None else ()):
                asks.append((p.get("factionReputation"), p.get("scope"), p.get("minStanding")))
        if br is not None:
            title = title or g.text(br.get("title"))
            box = br.find("missionResultReputationRewards")
            for q in (box[0].iter("SReputationAmountParams") if box is not None and len(box) else ()):
                n, who = g.amounts.get(q.get("reward"), 0), g.track(q.get("factionReputation"), q.get("reputationScope"))
                if n > 0 and who:
                    gains.append([who, n])
                    uses[who] = q.get("reputationScope")
            for q in br.findall("reputationRequirements//SReputationMissionGiverRequirementParams"):
                if (q.get("comparison") or "").startswith("Greater"):
                    asks.append((q.get("factionReputation"), q.get("reputationScope"), q.get("standing")))
        title = re.sub(r"~mission\(([^)|]*)[^)]*\)", r"[\1]", title)      # as the wiki writes it
        own_track = g.track(fac_ref, h.get("reputationScope")) if fac_ref else ""
        given = [w for w, _ in gains]
        fac = own_track if own_track in given or not given or c.get("minStanding") else given[0]
        fac = fac or g.faction(fac_ref) or next((g.track(a[0], a[1]) for a in asks if g.track(a[0], a[1])), "")
        main, also = None, []
        for ref, scope, st in asks:
            who = g.track(ref, scope)
            if not who or st not in g.standings:
                continue
            uses[who] = scope
            nm, need = g.standing(st)
            rank = next((i for i, x in enumerate(g.ladder(scope)[0]) if x[0] == st), None)
            if main is None and who == fac:
                main = (rank, nm, need)
            elif need > 0 and [who, nm, need] not in also and not (main and who == fac and need <= main[2]):
                also.append([who, nm, need])
        rank, nm, need = main or (None, "", 0)
        x = {"nr": 1} if dark else {}
        if also:
            x["also"] = also
        if c.get("onceOnly") == "1" or any(a.get("onceOnly") == "1" for a in ([base] if base is not None else [])):
            x["once"] = 1
        if g.category(c.get("template")):
            x["cat"] = g.category(c.get("template"))
        if res is not None and float(res.get("timeToComplete") or 0) > 0:
            x["min"] = int(float(res.get("timeToComplete")))
        amount = next((n for w, n in gains if w == fac), gains[0][1] if gains else 0)
        row = [name, title, fac, rank, nm, need, amount, gains, bool(bps), g.systems((c, base), br, name), urls.get(name.lower(), ""), x]
        index[c.get("id")] = (row, bps, c)
        for pool, chance in bps:
            for b in g.pools.get(pool, ()):
                u = unlock.setdefault(b, {})
                if name not in u or chance > u[name][1]:
                    u[name] = [name, chance, title]
        key = json.dumps(row, sort_keys=True)
        if key not in seen:
            seen.add(key)
            rows.append(row)
    facs = {}
    for who, scope in uses.items():
        steps, top = g.ladder(scope)
        steps = [[n, v] for _, n, v in steps if n]
        if steps:
            facs[who] = {"c": top, "l": steps}
    for who, scope in SHOWN:                    # tracks mobiGlas shows that no contract counts for
        r = next((r for r in g.scopes.values() if r.get("scopeName") == scope), None)
        steps, top = g.ladder(r.get("__ref")) if r is not None else ([], 0)
        steps = [[n, v] for _, n, v in steps if n]
        if steps and who not in facs:
            facs[who] = {"c": top, "l": steps}
    rows.sort(key=lambda r: (r[1].lower(), r[0].lower()))
    return rows, dict(sorted(facs.items())), unlock, index, left_out


def blueprints(g, unlock):
    bps, rows = {}, []
    for _, r in parse_all(os.path.join(g.rec, "crafting/blueprints/crafting/**/*.xml")):
        cb, cr = r.find(".//CraftingBlueprint"), r.find(".//CraftingProcess_Creation")
        if cb is not None and cr is not None:
            bps[r.get("__ref")] = (r.tag.split(".", 1)[-1], cr.get("entityClass"), (cb.get("category") or "")[:8])
    want, ents = {b[1] for b in bps.values()}, {}

    def entity(f):
        with open(f, encoding="utf-8", errors="replace") as fh:
            m = REF.search(fh.read(800))
        if m and m.group(1) in want:
            body = read(f)
            cls, nm = re.match(r"<\w+\.([^\s>]+)", body), re.search(r'<Localization[^>]*\bName="(@?[^"]+)"', body)
            ents[m.group(1)] = ((cls.group(1) if cls else "").lower(), g.text(nm.group(1) if nm.group(1)[0] == "@" else "@" + nm.group(1)) if nm else "")
    with ThreadPoolExecutor(6) as ex:
        list(ex.map(entity, glob.glob(os.path.join(g.rec, "entities/**/*.xml"), recursive=True)))
    defaults = set()
    for _, r in parse_all(os.path.join(g.rec, "crafting/globalparams/craftingglobalparams.xml")):
        for w in r.iter("DefaultBlueprintSelection_Whitelist"):
            defaults |= {x.get("value") for x in w.iter("Reference")}
    for ref, (key, ent, cat) in bps.items():
        cls, name = ents.get(ent, ("", ""))
        if cls and name and not re.search(r"test #|@LOC", name, re.I):
            u = sorted(unlock.get(ref, {}).values())
            rows.append({"k": key, "n": name, "c": cls, "d": ref in defaults, "m": len(u), "g": cat, "u": u})
    return sorted(rows, key=lambda r: r["k"].lower())


def add_missing(rows, bp, texts):
    """Blueprints a text of a single contract names and the game files don't. How many were added."""
    by, titles, n = {}, {r[0].lower(): (r[0], r[1]) for r in rows}, 0
    for r in bp:
        by.setdefault(plain(r["n"]), r)
    for who, names in texts:
        if len(who) != 1 or who[0].lower() not in titles:
            continue
        name, title = titles[who[0].lower()]
        for x in names:
            r = by.get(plain(x)) or by.get(plain(re.sub(r"\s*\([^()]*\)$", "", x)))
            if r and name not in [u[0] for u in r["u"]]:
                r["u"] = sorted(r["u"] + [[name, 1.0, title]])
                r["m"] = len(r["u"])
                n += 1
    return n


def check(path, g, index):
    d = json.load(open(path, encoding="utf-8"))
    A, n, ex = d["contracts"] + d["legacyContracts"], collections.Counter(), {}

    def note(kind, *what):
        n[kind] += 1
        ex.setdefault(kind, []).append(what)
    for x in A:
        hit = index.get(x["id"])
        if not hit:
            note("only there, sub contract" if x.get("parentId") else "only there", x["debugName"])
            continue
        row, bps, c = hit
        ms = x.get("minStanding") or {}
        a, b = (ms.get("minReputation") or 0), row[5]
        note("standing same" if a == b else "standing differs", row[0], ms.get("name"), a, row[4], b)
        r = d["factionRewardsPools"][x["factionRewardsIndex"]] if x.get("factionRewardsIndex") is not None else []
        want = sorted((d["factions"].get(q["factionGuid"], {}).get("name"), q["amount"]) for q in r if q["amount"] > 0 and not g.hidden(q["scopeGuid"]))
        want = sorted((w, v) for w, v in want)
        mine = sorted((re.sub(r" \([A-Z][^()]*\)$", "", w), v) for w, v in row[7])
        note("rep same" if want == mine else "rep differs", row[0], want, row[7])
        note("blueprints same" if {q["blueprintPool"] for q in x.get("blueprintRewards") or []} == {p for p, _ in bps} else "blueprints differ", row[0])
        add = sorted((q["factionName"], q["minStanding"]["minReputation"]) for q in x.get("additionalStandings") or [] if (q.get("minStanding") or {}).get("minReputation", 0) > 0)
        note("also same" if add == sorted((w, v) for w, _, v in row[11].get("also", [])) else "also differs", row[0], add, row[11].get("also"))
        if x.get("systems"):
            note("system same" if sorted(x["systems"]) == sorted(row[9]) else "system differs", row[0], x["systems"], row[9])
    ids = {x["id"] for x in A}
    for i, (row, _, _) in index.items():
        if i not in ids:
            note("only here", row[0], row[1])
    for k in sorted(n):
        print("%-24s %5d" % (k, n[k]), *([] if k.endswith("same") else ex[k][:4]))


def main():
    ap = argparse.ArgumentParser()
    for x in ("--dcb", "--loc", "--version"):
        ap.add_argument(x, required=True)
    ap.add_argument("--check")
    ap.add_argument("--starstrings")
    ap.add_argument("--dry", action="store_true", help="only compare")
    a = ap.parse_args()
    g = Game(a.dcb, a.loc)
    dst = os.path.join(HERE, "sc_missions.json")
    urls = {r[0].lower(): r[10] for r in json.load(open(dst, encoding="utf-8"))["rows"] if r[10]}
    texts = starstrings(a.starstrings) if a.starstrings else []
    rows, facs, unlock, index, left_out = missions(g, urls, {x.lower() for who, _ in texts for x in who})
    if a.check:
        check(a.check, g, index)
    if a.dry:
        return print(len(rows), left_out, len(facs))
    bp = blueprints(g, unlock)
    print(add_missing(rows, bp, texts), "blueprints added by StarStrings,", sum(1 for r in rows if r[11].get("nr")), "contracts kept")
    head = {"version": a.version, "fetched": datetime.date.today().isoformat(), "source": "game files"}
    for name, body in (("sc_missions.json", {**head, "rows": rows, "factions": facs}), ("sc_blueprints.json", {**head, "rows": bp})):
        with open(os.path.join(HERE, name), "w", encoding="utf-8", newline="\n") as fh:
            json.dump(body, fh, ensure_ascii=False, separators=(",", ":"))
    print(f"{len(rows)} missions, {left_out} switched off, {len(facs)} factions. {len(bp)} blueprints, "
          f"{sum(r['d'] for r in bp)} default, {sum(1 for r in bp if r['m'])} with missions")


if __name__ == "__main__":
    sys.exit(main())
