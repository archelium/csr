"""FEED's three lists for Kestrel: people the log names, blueprints of this session, and where you were when a ship was lost.

The log says who destroyed a ship, invited you or sent money, never where. The place is your own at that moment, noted while
CSR runs. Entries from before have none."""
import re

FRESH_S = 30            # an entry seen later than this after it happened gets no place
PEOPLE_MAX = 30
SHIP_ID_RE = re.compile(r"[A-Z]{3,4}_\w+_\d{6,}")
#: prompt: what to say about who sent it. {what} is the amount of money
SAID = {"party": "Party invite", "launch": "Party launch", "friend": "Friend request", "money": "Offered you {what}"}


def is_person(name):
    """A killer's name in the log can be a ship, an NPC or nobody."""
    return bool(name) and not SHIP_ID_RE.fullmatch(name) and not re.match(r"(unknown|PU_|AIModule_|NPC_)", name, re.I)


def people(log):
    """[{"n": name, "k": kind, "t": time, "cls": ship, "lv": level, "mine", "what": text, "place"}], one row a person with the last
    thing they did, newest first."""
    rows = []
    me = (log.get("me") or "").lower()
    for k in log.get("kills") or []:
        if not k.get("by_me") and not k.get("npc") and k.get("reason") != "Collision" and is_person(k.get("killer")):
            rows.append({"n": k["killer"], "k": "kill", "t": k["t"], "cls": k["cls"], "lv": k["level"], "mine": k["mine"], "place": k.get("place")})
    for a in log.get("asks") or []:
        if a["kind"] in SAID and is_person(a.get("who")):
            text = "Sent you {what}" if a["kind"] == "money" and a.get("took") else SAID[a["kind"]]
            rows.append({"n": a["who"], "k": a["kind"], "t": a["t"], "what": text.format(what=a.get("what") or "money"), "place": a.get("place")})
    out = {}
    for r in sorted((r for r in rows if r["t"] is not None and r["n"].lower() != me), key=lambda r: -r["t"]):
        out.setdefault(r["n"].lower(), r)
    return list(out.values())[:PEOPLE_MAX]


class Places:
    """Adds "place" to the log's kills and prompts. Remembers what it said, a place never changes later."""

    def __init__(self):
        self.at = {}

    def step(self, log, place, now):
        seen = {}
        for kind in ("kills", "asks"):
            for r in log.get(kind) or []:
                key = (kind, r["t"], r.get("cls"), r.get("killer"), r.get("kind"), r.get("who"))
                if key in self.at:
                    seen[key] = self.at[key]
                else:
                    seen[key] = place if place and r["t"] is not None and -5 <= now - r["t"] <= FRESH_S else None
                r["place"] = seen[key]
        self.at = seen


def place_of(snapshot):
    """The last named place of the telemetry's location, None without one."""
    st = ((snapshot or {}).get("actor") or {}).get("state") or {}
    names = [h.get("display_name") for h in (st.get("location") or {}).get("hierarchy") or [] if isinstance(h, dict)]
    return next((n for n in reversed(names) if n), None)


def blueprints(rows, info):
    """The session's blueprints for the page, newest first. `info`: a logged name -> (shown name, category, kind, key, class, alias)."""
    out = []
    for r in reversed(rows or []):
        name, cat, kind, _, cls, _ = info(r["n"])
        out.append({"t": r["t"], "n": name, "cat": cat, "kind": kind, "cls": cls or "", "from": r["from"]})
    return out
