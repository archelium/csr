"""Made-up moments for Kestrel, one answer of /api/telemetry/live each: tools/slate_fit.py and pictures use them.
Everybody in them is invented. You are Sable. state(name) -> what goes into slate_dev's --state-file."""
import copy
import json
import math
import os
import sys
import time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import sc_sites  # noqa: E402

with open(os.path.join(HERE, "tests", "fixtures", "telemetry", "live50_frames.json"), encoding="utf-8") as fh:
    FRAMES = json.load(fh)
SITE = sc_sites.near("Nyx I", -765.087, 124.076, 636.478)["i"]
PLAN = sc_sites.live(SITE)
T0 = time.time()
UP = 39.7                                   # metres of the fourth floor
FOOT = ("in", "alone", "old", "lost", "typed", "typedopen", "out", "open", "many", "down", "dead")
NAMES = ("in", "alone", "old", "lost", "typed", "typedopen", "out", "open", "many", "down", "dead", "back", "backsite", "respawn", "respawnlost", "climb", "dive", "over", "landed", "high", "orbit", "space", "jump", "fight", "fight1", "combat", "missile", "master",
         "card", "cardfly", "cardrain", "cardnone", "hand", "logistics", "checkmate")
#: moments with the map open and a place picked: (the moment under it, planet, place). slate_fit picks it with CARD_JS
CARD = {"card": ("open", "Nyx I", "Liberated Stronghold Illyana"), "cardfly": ("landed", "Nyx I", "Liberated Stronghold Illyana"),
        "cardrain": ("open", "Hurston", "HDMS-Thedus"), "cardnone": ("open", "Daymar", None)}
CARD_JS = """(async()=>{const wait=n=>new Promise(r=>setTimeout(r,n)),body=%s,name=%s,K=KMAIN,phone=document.getElementById('app').classList.contains('phone');K.act('map:surf');await wait(500);
if(phone){if(name&&body==='Nyx I')K.act('to:'+encodeURIComponent(name));await wait(400);K.root.querySelector('#det').scrollIntoView({block:'end'});await wait(500);return}
if(body!=='Nyx I'){K.act('map:system');await wait(300);K.act('sys:stanton');K.act('sel:'+encodeURIComponent(body));await wait(300);K.act('open');await wait(1500)}
const q=name||(window.K7ATLAS.PLC[body]||[['']])[0][0];K.act('poi:'+encodeURIComponent(q));await wait(1300)})()"""
#: on foot without a reading: five minutes at the site, and plans picked with SITE. slate_fit taps it with HAND_JS
HAND = {"hand": (SITE, PLAN["name"]), **{k: next(q[:2] for q in sc_sites.inner_spots() if n in q[1]) for k, n in (("logistics", "Logistics"), ("checkmate", "Checkmate"))}}
HAND_JS = "(async()=>{const b=document.getElementById('plTab');if(b)b.click();await new Promise(r=>setTimeout(r,1500));return !!b})()"
HITS = {"fight": 5, "fight1": 3}              # how often the answer has to change until its hits are there
_N = {}


def world(px, py, h):
    """a point of the site plan in planet km"""
    ox, oy, oz, w, a, b, c = PLAN["at"]
    r = -PLAN["p"][2] * math.pi / 180
    co, si = math.cos(r), math.sin(r)
    v = [co * px + si * py + PLAN["p"][3], si * px - co * py + PLAN["p"][4], h]
    t = [2 * (b * v[2] - c * v[1]), 2 * (c * v[0] - a * v[2]), 2 * (a * v[1] - b * v[0])]
    return [(ox + v[0] + w * t[0] + b * t[2] - c * t[1]) / 1e3, (oy + v[1] + w * t[1] + c * t[0] - a * t[2]) / 1e3, (oz + v[2] + w * t[2] + a * t[1] - b * t[0]) / 1e3]


def _at(p, body="Nyx I"):
    return dict(zip("xyz", p), body=body)


def _loc(*names):
    return {"hierarchy": [{"display_name": "Nyx System", "id": "NyxSolarSystem"}, {"display_name": "Nyx", "id": "NyxStar"}] + [{"display_name": n, "id": n.replace(" ", "")} for n in names]}


def _frame(src, *names):
    f = copy.deepcopy(FRAMES[src])
    st = f["actor"]["state"]
    st.update(player_name="Sable", location=_loc(*names))
    st.pop("uec_balance", None)
    return f


def _snapshot(k):
    ill = ("Nyx I", "Liberated Stronghold Illyana")
    if k in FOOT or k == "old" or k in HAND:
        f = _frame("eva", *(ill if k not in HAND or k == "hand" else (HAND[k][1],)))
        a = f["actor"]
        a["state"]["locomotion"] = "ON_FOOT"
        a["environment"] = {"external_temperature": 21 if k in ("in", "alone", "old", "lost", "many") else -4, "breathable_atmosphere": False}
        a["vitals"].update(heart_rate=112, pressure=.7, gravity=1.0, oxygen={"current": .83, "max": 1.0})
        a["vitals"]["health"]["current"] = 92.0
        if k in ("down", "dead"):
            a["vitals"]["health"].pop("current")
        return f
    if k in HITS:
        """space combat, a ship with four shield sides and one with a single shield. Every answer is a little worse than the one before"""
        n = _N[k] = min(_N.get(k, -1) + 1, HITS[k])
        f = _frame("corsair_decoupled" if k == "fight" else "ghost_space", "People's Service Station Lambda")
        v = f["vehicle"]["state"]
        i = v["flight"]["instruments"]
        i.update(atmospheric_density=0.0, speed=214.0, g_meter={"current": 4.8, "max": 7.1})
        for x in ("radar_altitude", "altitude", "sea_level_altitude"):
            i.pop(x, None)
        faces = [[1, 1, 1, 1], [1, 1, 1, .66], [1, .82, 1, .66], [1, .46, 1, .33], [.91, .46, 1, .12], [.91, .46, 1, .12]][n] if k == "fight" else [[1.0], [.8], [.46], [.46]][n]
        v["shields"] = {"faces": faces, "level": sum(faces) / len(faces)}
        v["health"] = .96 if n == HITS[k] else 1.0
        v["annunciators"].update(hit="MAJOR_ON", shld="MINOR_ON")
        return f
    if k in ("space", "jump"):
        f = _frame("galaxy_qt", "People's Service Station Lambda")
        i = f["vehicle"]["state"]["flight"]["instruments"]
        i.update(atmospheric_density=0.0, speed=214.0, g_meter={"current": 1.2, "max": 5.8})
        if k == "space":
            f["vehicle"]["state"].pop("quantum_travel", None)
        return f
    f = _frame("corsair_decoupled", *ill)
    v = f["vehicle"]["state"]
    i = v["flight"]["instruments"]
    i.update(atmospheric_density=.72, radar_altitude=184.0, altitude=1240.0, sea_level_altitude=1240.0, speed=96.0, vertical_speed_indicator=-4.2, heading=212.0, g_meter={"current": 1.0, "max": 5.2})
    v["shields"] = {"faces": [1.0, 1.0, 1.0, 1.0], "level": 1.0}
    if k == "landed":
        i.update(radar_altitude=3.1, speed=0.0, vertical_speed_indicator=0.0)
        v["flight"].setdefault("status", {})["landed"] = True
    if k == "high":
        i.update(radar_altitude=14200.0, altitude=14200.0, sea_level_altitude=14200.0, speed=1025.0, atmospheric_density=.2)
    if k == "orbit":
        i.update(altitude=150000.0, sea_level_altitude=150000.0, speed=1025.0, atmospheric_density=0.0)
        i.pop("radar_altitude")
    if k in ("combat", "missile"):
        v["shields"] = {"faces": [1.0, 1.0, .58, 1.0], "level": .9}
        v["annunciators"].update({"hit": "MAJOR_ON"} if k == "combat" else {"misl": "MAJOR_ON"})
        i.update(speed=148.0, g_meter={"current": 3.4, "max": 5.2})
    if k == "master":
        v["annunciators"].update(pwr="MAJOR_OFF", thr="MAJOR_ON", hit="MAJOR_ON")
        v["health"] = .22
    return f


def _member(n, name, at, hp, note=None):
    s = {"st": "up", "hp": hp, "o2": 88, "hr": 104, "injuries": note or {}, "mags": [4, 1], "hand": None, "primary": None, "secondary": None, "sidearm": None}
    return dict({"id": f"m{n}", "n": n, "name": name, "status": s, "look": 40 * n, "age": .6, "link": "live", "shard": "same"}, **_at(world(*at)))


def state(k):
    if k in ("back", "backsite"):               # up again after a death, older spots nearer than it
        out = state("out" if k == "back" else "alone")
        at = lambda e, n: [c * 1e3 for c in world(e, n, 2)]
        spot = lambda i, e, n, **q: dict({"id": "l%d" % i, "k": "d", "name": "Liberated Stronghold Illyana", "sys": "nyx", "body": "Nyx I", "xyz": at(e, n), "r": 0, "err": .03, "t": T0 - 90000 * i, "n": 1}, **q)
        out["spots"]["list"] += [spot(i, 40 * i, 60) for i in range(2, 7)] + [spot(1, 900, -400, t=T0 - 240, last=1)]
        out["spots"]["rev"] = "back"
        return out
    if k in ("typed", "typedopen"):             # twelve minutes after /showlocation, at the site and on open ground
        out = state("alone" if k == "typed" else "open")
        srv = out["log"]["server"]
        srv["ground"].update(t=time.time() - 720, age=720, src="showlocation", err=.036, keep=True)
        srv.pop("look")
        return out
    if k in ("respawn", "respawnlost"):         # up again in a station far away. Lost: only the name of the site is known
        out = state("back")
        out["squad"] = {"on": False, "full": False, "code": "", "error": "", "members": [], "marks": []}
        for x in ("ground", "look", "site"):
            out["log"]["server"].pop(x, None)
        out.pop("route", None)
        a = out["snapshot"]["actor"]
        a["state"]["location"] = _loc("People's Service Station Theta")
        a["environment"] = {"external_temperature": 21, "breathable_atmosphere": True}
        L = [q for q in out["spots"]["list"] if q["k"] == "d"]
        if k == "respawnlost":
            L = [q for q in L if not q.get("last")]
            out["spots"]["died"] = {"id": "l9", "t": T0 - 240, "name": "Liberated Stronghold Illyana", "sys": "nyx", "body": "Nyx I", "level": "last"}
        out["spots"].update(list=L, rev=k)
        return out
    if k in ("climb", "dive"):                  # 80 degrees up and down, high enough for no warning
        out = state("over")
        out["snapshot"]["vehicle"]["state"]["flight"]["instruments"].update(speed=200.0, vertical_speed_indicator=197.0 if k == "climb" else -197.0, radar_altitude=14200.0,
                                                                            altitude=14200.0, sea_level_altitude=14200.0)
        return out
    t, k = time.time(), CARD.get(k, (k,))[0]
    if _N.get("last") != k:
        _N.clear()
        _N["last"] = k
    objectives = [{"text": "Eliminate the Commander", "state": "active", "optional": False}, {"text": "Recover the Data Drive From the Server Room", "state": "active", "optional": True}]
    log = {"contracts": [{"name": "Clear Out Liberated Stronghold Illyana", "status": "active", "objective": None, "t": T0 - 900, "mid": "11111111-1111-4111-8111-111111111111", "objectives": objectives}],
           "place": None, "jurisdiction": "Shattered Blade", "armistice": False}
    server = {"shard": "pub_euw1b_5000000_001", "t": T0 - 3000, "region": "euw1b"}
    ground = k not in ("space", "jump", "fight", "fight1") and k not in HAND
    if ground:
        me = {"in": (45, 45, UP), "many": (45, 45, UP), "alone": (45, 45, UP), "old": (45, 45, UP), "lost": (45, 45, UP), "down": (45, 45, UP), "dead": (45, 45, UP), "landed": (-150, -70, 3), "high": (-30, 70, 14200), "orbit": (-30, 70, 150000), "open": (2600, 900, 2)}.get(k, (-88, -34, 1.7) if k == "out" else (-30, 70, 184))
        server["ground"] = dict(_at(world(*me)), t=t, age=.4, err=.0001)
        server["look"] = {"head": 212, "down": 4, "t": t, "age": .4}
        if k not in ("open", "high", "orbit"):
            server["site"] = {"i": SITE, "n": PLAN["name"]}
    if k in ("old", "lost"):                      # the site map stays without a reading
        server["ground"].update(t=t - (30 if k == "old" else 305), age=30 if k == "old" else 305)
        server.pop("look")
    if k in HAND:
        server["close"] = [{"i": HAND[k][0], "n": HAND[k][1], "m": 0}]
    log["server"] = server
    crew = [_member(1, "Morrow", (38, 49, UP), 100), _member(2, "Halden", (53, 50, UP), 34, {"t": "mod"}), _member(3, "Quill", (47, 38, 35.7), 88)] if ground and k not in ("high", "orbit", "open", "alone", "old", "lost") else []
    if k == "many":
        crew += [_member(4, "Captain_Wilhelmina_IV", (30, 60, UP), 12, {"ra": "sev"}), _member(5, "TheLongestHandleAllowed", (60, 30, UP), 61), _member(6, "Osei", (20, 44, 1.7), 99), _member(7, "Marlowe-Vance", (44, 52, UP), 77)]
    mark = {"ref": "a1", "kind": "enemy" if k in ("in", "many") else "go", "by": 1, "age": 9, "to": None, "forYou": k == "out", "you": None, "note": "", "rough": False, "yes": [], "no": []}
    squad = {"on": bool(crew), "full": True, "code": "", "error": "", "members": crew, "marks": [dict(mark, **_at(world(24, 48, UP)))] if crew else []}
    out = {"snapshot": _snapshot(k), "events": [], "log": log, "squad": squad, "people": None}
    if k in ("space", "jump", "over", "high", "orbit", "out", "open"):
        stop = lambda n, body, xyz, **q: dict({"name": n, "marker": n, "type": "", "area": None, "system": "nyx", "body": body, "xyz": xyz, "gm": None, "s": 95, "fuel": 4, "un": [], "lo": [[24, "Medical Supplies"]]}, **q)
        out["route"] = {"rev": "r1", "at": T0, "plan": True, "stops": [stop("Illyana Freight Elevator", "Nyx I", [c * 1e3 for c in world(60, -150, 2)]), stop("Stinson's Commune", "Nyx I", [c * 1e3 for c in world(90000, -120000, 2)]), stop("Levski", None, None), stop("People's Service Station Theta", None, None)]}
    if k in FOOT:
        spot = [c * 1e3 for c in world(-128, -52, 3)]
        out["spots"] = {"rev": "ship", "route": None, "list": [{"id": "s1", "k": "h", "name": "Corsair", "cls": "DRAK_Corsair", "sys": "nyx", "body": "Nyx I", "xyz": spot, "t": T0 - 1500, "head": 118}]}
        out["lastShip"] = {"t": T0 - 1500, "vehicle": _snapshot("over")["vehicle"]}
    if k in ("down", "dead"):
        out["events"] = [{"t": t, "type": "ACTOR_STATUS_DOWNED"}] + ([{"t": t, "type": "ACTOR_DEAD"}] if k == "dead" else [])
    return out
