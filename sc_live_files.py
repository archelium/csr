"""What Kestrel's MAIN page loads on its own: /live/scene.js, /live/main.js the places of one planet or moon (/live/places?b=Daymar)
and the plan of a site of Nyx I (/live/site?i=12).
The page asks for them with a version made from their content. A browser keeps that copy for a year, an update changes the address."""
import gzip
import hashlib
import json
import threading
import urllib.parse

import sc_bodies
import sc_csr_weather
import sc_mining
import sc_poi_data
import sc_sites
import sc_slate_emblem
import sc_slate_fight
import sc_slate_flight
import sc_slate_jobs
import sc_slate_k2
import sc_slate_paid
import sc_slate_main
import sc_slate_mine
import sc_slate_died
import sc_slate_hold
import sc_slate_mini
import sc_slate_sun
import sc_slate_pc
import sc_slate_phone
import sc_slate_off
import sc_slate_row
import sc_slate_route
import sc_slate_scene
import sc_slate_squad
import sc_slate_squad_nav
import sc_slate_lamps
import sc_slate_tabs
import sc_slate_temp

CTYPE = "text/javascript; charset=utf-8"
CACHE = "private, max-age=31536000, immutable"
_LOCK = threading.Lock()
_BUILT = {}


def bodies():
    """{name: [system, parent, radius km, [x, y] in Gm, number of places, sizes of its surface
    picture]}, what the maps need before a body is opened."""
    return {n: [b["sys"], b["parent"], b["r"], [round(c, 4) for c in b["c"][:2]], len(sc_poi_data.PLACES.get(n) or []), sc_bodies.sizes(n)]
            for n, b in sc_poi_data.BODIES.items()}


def places(body):
    """[[name, kind, type, x, y, z in km from the middle, 1 named or 0], ...], named ones first. None for an unknown body.
    Two more where the temperature can be worked out: the day's middle and how far it goes up and down, in C."""
    rows = sc_poi_data.PLACES.get(body)
    if rows is None:
        return None
    warm = sc_csr_weather.days(body, rows, sc_poi_data.BODIES[body]["r"])
    return [[r[0], r[1], r[2], round(r[3] / 1000, 1), round(r[4] / 1000, 1), round(r[5] / 1000, 1), r[8], *(w or ())]
            for r, w in sorted(zip(rows, warm), key=lambda q: not q[0][8])]


def _places_version():
    return hashlib.sha256(json.dumps([places(b) for b in sc_poi_data.PLACES], ensure_ascii=False).encode("utf-8")).hexdigest()[:12]


def _scene():
    s, e = sc_slate_scene.SCENE_JS.replace("__SPIN__", sc_slate_scene.SPIN_JS), sc_slate_emblem
    s = s.replace("__EMBLEM_SH__", e.EMBLEM_SH_JS).replace("__EMBLEM__", e.EMBLEM_TURN_JS.replace("if (typeof module !== 'undefined') module.exports = {EMR, EMT, emNew, emTurn};\n", "") + e.EMBLEM_JS)
    js = lambda o: json.dumps(o, ensure_ascii=False, separators=(",", ":"))
    return s.replace("(()=>{\n", "(()=>{\nconst BOD=" + js(bodies()) + ",PLC={},PLV=" + js(_places_version()) + ";\n" + sc_bodies.BODY_JS, 1)


def _main():
    m, o, q = sc_slate_main, sc_slate_off, sc_slate_squad
    return ("(()=>{\nconst M3_CSS=" + json.dumps(sc_slate_pc.readable(sc_slate_k2.packed(m.MAIN_CSS + sc_slate_paid.PAID_CSS + sc_slate_route.ROUTE_CSS + sc_slate_mine.MINE_CSS + o.OFF_CSS + sc_slate_jobs.JOBS_CSS + sc_slate_temp.TEMP_CSS + q.SQUAD_CSS + sc_slate_squad_nav.SQUAD_NAV_CSS + sc_slate_died.DIED_CSS + sc_slate_sun.SUN_CSS + sc_slate_hold.TABS_CSS + sc_slate_mini.MINI_CSS + sc_slate_fight.FIGHT_CSS + sc_slate_row.key_css(m.MAIN_CSS) + sc_slate_row.ROW_CSS + sc_slate_flight.FLIGHT_CSS + sc_slate_phone.PHONE_CSS + sc_slate_tabs.TABS_M3_CSS + sc_slate_lamps.LAMPS_CSS))) + ",M3_ICONS=" + json.dumps(m.MAIN_ICONS + q.SQUAD_ICONS)
            + ";\n" + m.KIT_JS + m.HORIZON_JS + m.MAIN_MODEL_JS + sc_slate_fight.FIGHT_MODEL_JS + sc_slate_row.ROW_MODEL_JS + sc_slate_flight.FLIGHT_MODEL_JS + sc_slate_phone.PHONE_MODEL_JS + sc_slate_mini.MINI_MODEL_JS + sc_slate_died.DIED_MODEL_JS + sc_slate_sun.SUN_MODEL_JS + sc_slate_temp.TEMP_MODEL_JS + o.OFF_MODEL_JS + "const OFF_PIC=" + json.dumps(sc_slate_emblem.EMBLEM_PIC) + ";\n" + m.MAIN_JS.replace("/*__OFF__*/", o.OFF_JS).replace("/*__FIGHT__*/", sc_slate_fight.FIGHT_JS).replace("/*__ROW__*/", sc_slate_row.ROW_JS).replace("/*__FLIGHT__*/", sc_slate_flight.FLIGHT_JS).replace("/*__PHONE__*/", sc_slate_phone.PHONE_JS).replace("/*__MINI__*/", sc_slate_mini.MINI_JS + sc_slate_died.DIED_JS + sc_slate_sun.SUN_JS).replace("/*__TEMP__*/", sc_slate_temp.TEMP_JS).replace("/*__MINE__*/", "const ORES=" + json.dumps(sc_mining.file(), ensure_ascii=False, separators=(",", ":")) + ";" + sc_slate_mine.MINE_MODEL_JS + sc_slate_mine.MINE_JS).replace("/*__SQUAD__*/", q.SQUAD_MODEL_JS + q.SQUAD_JS + sc_slate_squad_nav.SQUAD_NAV_JS + "setInterval(squadTick,250);\n") + "})();\n")


SCRIPTS = {"/live/scene.js": _scene, "/live/main.js": _main}
PLACES = "/live/places"
SITE = "/live/site"
SOURCES = (*SCRIPTS, PLACES, SITE)


def built():
    """{path: (version, plain text, gzip)}, made once per run."""
    with _LOCK:
        if not _BUILT:
            for path, make in SCRIPTS.items():
                txt = sc_slate_k2.packed(make())
                raw = txt.encode("utf-8")
                _BUILT[path] = (hashlib.sha256(raw).hexdigest()[:12], txt, gzip.compress(raw, 9, mtime=0))
        return _BUILT


def urls():
    """The addresses the page loads. main.js first: it draws without the scene until that is there."""
    b = built()
    return [p + "?v=" + b[p][0] for p in ("/live/main.js", "/live/scene.js")]


def serve(url):
    """(code, gzip body, content type, extra headers) for an address under SOURCES."""
    u = urllib.parse.urlsplit(url)
    if u.path in (PLACES, SITE):
        q = urllib.parse.parse_qs(u.query)
        if u.path == PLACES:
            rows = places(q.get("b", [""])[0])
        else:
            n = q.get("i", [""])[0]
            rows = sc_sites.live(int(n)) if n.isascii() and n.isdigit() and len(n) < 7 else None
        if rows is None:
            return 404, "{}", "application/json; charset=utf-8", None
        body, ctype = gzip.compress(json.dumps(rows, ensure_ascii=False, separators=(",", ":")).encode("utf-8"), 6, mtime=0), "application/json; charset=utf-8"
    else:
        body, ctype = built()[u.path][2], CTYPE
    return 200, body, ctype, {"Content-Encoding": "gzip", "Cache-Control": CACHE}
