"""Dev preview for the Kestrel slate: the page plus a telemetry capture replayed in a loop.

  py -3 tools/slate_dev.py --fixture takeoff [--port 7895] [--log path/to/Game.log] [--state waiting] [--range -170:]
  py -3 tools/slate_dev.py --frame eva --log path/to/Game.log --scan "path/to/logbackups/*.log"
  py -3 tools/slate_dev.py --recording %LOCALAPPDATA%/CSR/telemetry/LIVE/<file>.jsonl.gz [--start 1500] [--speed 4]

With --recording and --log of the same evening the log comes line by line in step with the recording. /seek?t=390 jumps,
&speed=0 holds, &state=idle closes the game.
Serves /live, /api/telemetry/live and /api/telemetry/ship like CSR does, with no key,
plus /slate_audit.js (load it in the page, then auditLive({touch: true})).
For layout work and the browser audit only. Nothing here ships in the exe."""
import argparse
import collections
import datetime
import glob
import re
import zlib
import http.server
import json
import os
import sys
import tempfile
import threading
import time
import types
import urllib.parse

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import body_dev  # noqa: E402
import sc_assets  # noqa: E402
import sc_console  # noqa: E402
import sc_decoys  # noqa: E402
import sc_feed  # noqa: E402
import sc_keys  # noqa: E402
import sc_live_files  # noqa: E402
import sc_livelog  # noqa: E402
import sc_mining  # noqa: E402
import sc_myspots  # noqa: E402
import sc_off  # noqa: E402
import sc_servers  # noqa: E402
import sc_slate  # noqa: E402
import sc_squad_live  # noqa: E402
import sc_stats  # noqa: E402
import sc_telemetry as tlm  # noqa: E402
from tests.tlm_helpers import read_desc, read_raw  # noqa: E402

FIX = os.path.join(HERE, "tests", "fixtures", "telemetry")


def frames(name):
    s = tlm.Schema.from_blobs(read_desc(os.path.join(FIX, f"live-4.10-{name}.bin.desc")))
    out = []
    for _, msg in read_raw(os.path.join(FIX, f"live-4.10-{name}.bin")):
        f = s.decode(tlm.RESP_TYPE, msg)
        out.append(({k: v for k, v in f.items() if k != "events"}, tlm.frame_events(f)))
    return out


IDX_RE = re.compile(r"^(.*)\[(\d+)\]$")


def unflatten(flat):
    """A recording row's dotted keys ("weapons.weapons[3].name") back into the stream's nested frame."""
    out = {}
    for key, val in flat.items():
        cur, parts = out, key.split(".")
        for i, part in enumerate(parts):
            m = IDX_RE.match(part)
            name, idx = (m.group(1), int(m.group(2))) if m else (part, None)
            last = i == len(parts) - 1
            if idx is None:
                if last:
                    cur[name] = val
                else:
                    cur = cur.setdefault(name, {})
            else:
                lst = cur.setdefault(name, [])
                while len(lst) <= idx:
                    lst.append({})
                if last:
                    lst[idx] = val
                else:
                    cur = lst[idx]
    return out


def recording(path):
    """[(t, flat-delta row)] from a CSR recording (.jsonl.gz, still open is fine)."""
    raw = open(path, "rb").read()
    txt = zlib.decompressobj(31).decompress(raw).decode("utf-8", "replace")
    rows = []
    for ln in txt.splitlines()[1:]:
        try:
            rows.append(json.loads(ln))
        except ValueError:
            pass
    return rows


class StepLog:
    """A Game.log fed up to a moment (unix seconds). Going back starts over."""

    def __init__(self, path, place):
        self.path, self.place, self.at = path, place, None
        with open(path, encoding="utf-8", errors="replace") as fh:
            t, self.lines = 0, []
            for ln in fh:
                t = sc_livelog.line_time(ln) or t
                self.lines.append((t, ln.rstrip("\n")))

    def state(self, now):
        if self.at is None or now < self.at:
            self.st, self.i = sc_livelog.LogState(self.place), 0
        while self.i < len(self.lines) and self.lines[self.i][0] <= now:
            self.st.feed(self.lines[self.i][1], self.lines[self.i][0])
            self.i += 1
        self.at = now
        return self.st.state()


def started(path):
    """When a recording began, unix seconds."""
    head = json.loads(zlib.decompressobj(31).decompress(open(path, "rb").read(), 4096).decode("utf-8", "replace").splitlines()[0])
    return datetime.datetime.fromisoformat(head["started_utc"]).replace(tzinfo=datetime.timezone.utc).timestamp()


def fake_console(state_file):
    """sc_console with a stand-in for the keyboard and for Game.log. A file <state file>.game says how the game behaves:
    away (another window), leaves (it goes away after the text), held (a key is down), mute (no answer), else it takes the command."""
    log = (state_file or os.path.join(tempfile.gettempdir(), "slate_dev")) + ".gamelog"
    open(log, "a").close()
    did = []

    def how():
        try:
            with open((state_file or "") + ".game", encoding="utf-8") as fh:
                return fh.read().strip()
        except OSError:
            return ""

    def send(code, up):
        did.append(code)
        if code == sc_console.ENTER and up and how() != "mute":
            with open(log, "a") as fh:
                fh.write("<t>     r_DisplayInfo = %s []\n" % did[-3].split()[-1])
        return True

    def front():
        return how() != "away" and not (how() == "leaves" and did and isinstance(did[-1], str))
    return sc_console.Console(front, threading.Lock(), lambda: log, send, lambda t: did.append(t) or True, lambda: how() == "held")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fixture", default="takeoff", choices=("takeoff", "landing"))
    ap.add_argument("--port", type=int, default=7895)
    ap.add_argument("--log", default=None, help="a Game.log to tail for the log state")
    ap.add_argument("--state", default="live", choices=("live", "waiting", "idle"))
    ap.add_argument("--range", default=":", help="frames to loop, python slice a:b (landing -170: is on foot)")
    ap.add_argument("--recording", default=None, help="a CSR recording (.jsonl.gz) to replay instead of a fixture")
    ap.add_argument("--start", type=float, default=0.0, help="recording: start at this many seconds in")
    ap.add_argument("--speed", type=float, default=1.0, help="recording: playback speed")
    ap.add_argument("--frame", default=None,
                    help="hold one LIVE 5.0 frame from tests/fixtures/telemetry/live50_frames.json, e.g. galaxy_qt; "
                         "change it live with /frame?name=eva")
    ap.add_argument("--frames-file", default=os.path.join(FIX, "live50_frames.json"),
                    help="where --frame looks its name up (default: the LIVE 5.0 fixture)")
    ap.add_argument("--scan", action="append", default=[],
                    help="Game.log files (glob) scanned once for the SURFACE map's archive places")
    ap.add_argument("--pips", default="on", choices=("on", "off", "away", "nokey"),
                    help="Kestrel's pip keys: work, turned off, game not in front, no key set. Nothing is ever pressed")
    ap.add_argument("--send-to-game", action="store_true",
                    help="deck keys go to the running game through CSR's allowlist; default answers OK and sends nothing")
    ap.add_argument("--packs", default=None, help="folder with the model packs of sc_assets.json. Without it they come from the release")
    ap.add_argument("--bodies", default=None, help="folder with the surface pictures of build_planet_maps.py, see body_dev.py")
    ap.add_argument("--offline", action="store_true", help="models can't be downloaded: 503, the outline stays")
    ap.add_argument("--state-file", default=None, help="JSON merged over every live answer, e.g. {\"log\": {...}}")
    ap.add_argument("--spots", default=None, help="folder with a csr_archive.json and csr_spots.json: your deaths and spots. A copy, SAVE SPOT writes to it")
    ap.add_argument("--relay", default=None, help="a relay link, http://127.0.0.1:8787#key: a real squad over it. The clipboard is one in memory")
    ap.add_argument("--me", default="Sable", help="your name in the squad")
    ap.add_argument("--clip", default="", help="what is on that clipboard")
    a = ap.parse_args()
    store = sc_assets.setup(tempfile.mkdtemp(prefix="k7models"), lambda: not a.offline)
    if a.packs:
        def local(pack, first, size):
            with open(os.path.join(a.packs, store.m["packs"][pack]["file"]), "rb") as fh:
                fh.seek(first)
                return fh.read(size)
        store._range = local
    if a.bodies:
        body_dev.add(store, a.bodies)
    lo, hi = (int(x) if x else None for x in a.range.split(":"))
    fr = frames(a.fixture)[lo:hi] if not a.recording else None
    rec = recording(a.recording) if a.recording else None
    play = {"i": 0, "flat": {}, "ev": [], "stays": sc_servers.Stays()}
    lock = threading.Lock()
    t0 = time.time()
    seek = {"start": a.start, "t0": t0}

    def rec_frame():
        """Apply recording rows up to the play clock; loops at the end."""
        end = rec[-1]["t"] if rec else 0
        clock = seek["start"] + (time.time() - seek["t0"]) * a.speed
        if end:
            clock = a.start + (clock - a.start) % max(1.0, end - a.start)
        if play["i"] and rec[play["i"] - 1]["t"] > clock:
            play.update(i=0, flat={}, stays=sc_servers.Stays())
        while play["i"] < len(rec) and rec[play["i"]]["t"] <= clock:
            r = rec[play["i"]]
            for k in r.get("-") or []:
                play["flat"].pop(k, None)
            play["flat"].update({k: v for k, v in r.items() if k not in ("t", "-", "ev")})
            for e in r.get("ev") or []:
                play["ev"].append({"t": time.time() - (clock - r["t"]) / max(a.speed, .01), "type": e})
            play["stays"].step(r["t"], play["flat"].get)
            play["i"] += 1
        play["ev"] = play["ev"][-50:]
        return unflatten(play["flat"]), list(play["ev"])
    scanned = [sc_stats.scan_log(f) for g in a.scan for f in sorted(glob.glob(g))]
    sc_stats._SURFACE = sc_stats.surface_by_channel(scanned)
    place = lambda c: sc_stats.place_name(c)[0]
    step = StepLog(a.log, place) if a.log and rec else None
    tail = sc_livelog.LiveTail(lambda: a.log, place) if a.log and not rec else None
    began = started(a.recording) if rec else 0
    moment = lambda: began + seek["start"] + (time.time() - seek["t0"]) * a.speed if rec else time.time()
    keeper = sc_off.Keeper(clock=moment)

    book = spots = None
    if a.spots:
        with open(os.path.join(a.spots, "csr_archive.json"), encoding="utf-8") as fh:
            sessions = [sc_stats._deser_session(s) for s in json.load(fh)["sessions"]]
        me = collections.Counter(s.get("handle") for s in sessions if s.get("handle") and (s.get("channel") or "LIVE") == "LIVE").most_common(1)[0][0]
        store2 = sc_myspots.Store(lambda: os.path.join(a.spots, sc_myspots.FILE))
        book = sc_myspots.Book(store2)
        book.build(sc_stats, me, sc_stats.account_sessions(sessions, "LIVE", me))
        read = types.SimpleNamespace(ground=None, pos=None)
        spots = sc_myspots.Keeper(store2, lambda: live(), lambda: dict(step.state(moment()), me=me), lambda: read, lambda h: me,
                                  name=lambda body, xyz: sc_myspots.near_name(sc_stats.sc_csr_data.catalog(), body, xyz), now=moment)

    gather = {"list": None}
    if a.spots:         # your tracked blueprints out of the same folder's csr_prefs.json
        with open(os.path.join(a.spots, "csr_prefs.json"), encoding="utf-8") as fh:
            pins = (json.load(fh).get("pins") or {}).get(me) or []
        with open(os.path.join(HERE, "sc_blueprints.json"), encoding="utf-8") as fh:
            names = {r["k"]: r["n"] for r in json.load(fh)["rows"]}
        gather["list"] = [[g["n"], sc_stats.sc_recipes.amount(g["v"], g["piece"]), False, names.get(g["f"][0], "") if len(g["f"]) == 1 else f"{len(g['f'])} blueprints"]
                          for g in sc_stats._RECIPES.gather(pins)]

    held = {"name": a.frame}
    refinery = sc_mining.Refinery(lambda: None)
    feed_at = sc_feed.Places()
    sc_stats.BPS.load()
    afk = {"on": False, "away": 0, "after": 300, "n": 0, "err": "", "ago": None}

    pcfg = {"power_keys": a.pips != "off"}
    fake = sc_keys.Keys(front=lambda: a.pips != "away", send=lambda c, up: True)
    if a.pips == "nokey":
        fake.run = lambda body, d: {"ok": False, "status": "NO_KEY"}
    display = fake_console(a.state_file)
    pips = sc_keys.Pips(lambda: pcfg, lambda ch: pcfg.update(ch) or pcfg, lambda: ("LIVE", ""), fake)

    # a made-up ship for DECOY and NOISE: set to 1, every launch takes that many off what is left
    cms = {"burst": 1, "DECOY": 48, "NOISE": 5, "down": set()}

    def cm_send(c, up):
        down, scan = cms["down"], sc_keys.SCAN
        (down.discard if up else down.add)(c)
        if not up and c == scan["h"] and scan["ralt"] in down:
            cms["burst"] += 1
        elif not up and c == scan["h"] and scan["lalt"] in down:
            cms["burst"] = max(1, cms["burst"] - 1)
        elif not up and c in (scan["h"], scan["j"]):
            k, n = ("DECOY", cms["burst"]) if c == scan["h"] else ("NOISE", 1)
            threading.Timer(.3, lambda: cms.update({k: max(0, cms[k] - n)})).start()
        return True
    decoys = sc_decoys.Decoys(lambda: pcfg, lambda ch: pcfg.update(ch) or pcfg, lambda: ("LIVE", ""), sc_keys.Keys(front=lambda: a.pips != "away", send=cm_send, bring=lambda: False),
                              lambda: {"vehicle": {"state": {"class_name": "dev"}}, "weapons": {"countermeasures": [{"type": k, "amount": cms[k]} for k in ("DECOY", "NOISE")]}})

    def live():
        if held["name"]:
            with open(a.frames_file, encoding="utf-8") as fh:
                return {"state": "live", "reason": "", "snapshot": json.load(fh)[held["name"]], "events": []}
        if a.state != "live":
            return {"state": a.state, "reason": "", "snapshot": {}, "events": []}
        if rec is not None:
            with lock:
                snap, evs = rec_frame()
                n, stay = play["i"], play["stays"].live()
            return {"t": n, "state": "live", "reason": "", "snapshot": snap, "events": evs, "stay": stay}
        i = int((time.time() - t0) * 14) % len(fr)
        snap, evs = fr[i]
        return {"state": "live", "reason": "", "snapshot": snap, "events": [{"t": time.time(), "type": e} for e in evs]}

    clip, share, last, up = {"text": a.clip}, {"full": True}, {}, {"link": a.relay}

    def spot():
        g = ((last.get("log") or {}).get("server") or {}).get("ground")
        g = g and dict(g, id=last["log"]["server"].get("shard"), t=time.time())
        look = ((last.get("log") or {}).get("server") or {}).get("look")
        return types.SimpleNamespace(ground=g, facing=g and look and dict(look, id=g["id"], body=g["body"], t=time.time()))
    squad = sc_squad_live.Keeper(lambda: up["link"], live, lambda: dict(last.get("log") or {}, me=a.me), spot, lambda: True, lambda: share["full"],
                                 lambda on: share.update(full=on), lambda: clip["text"], lambda t: clip.update(text=t) or True, set_link=lambda v: up.update(link=v))

    class H(http.server.BaseHTTPRequestHandler):
        def _send(self, code, body, ctype="application/json; charset=utf-8", extra=None):
            b = body.encode("utf-8") if isinstance(body, str) else body
            self.send_response(code)
            self.send_header("Content-Type", ctype)
            self.send_header("Content-Length", str(len(b)))
            for k, v in {"Cache-Control": "no-store", **(extra or {})}.items():
                self.send_header(k, v)
            self.end_headers()
            self.wfile.write(b)

        def do_GET(self):
            p = urllib.parse.urlsplit(self.path)
            if p.path == "/live":
                self._send(200, sc_slate.slate_html().replace("/*__FONTS__*/", ""), "text/html; charset=utf-8")
            elif p.path == "/api/telemetry/live":
                data = live()
                if tail:
                    tail.poll()
                with lock:
                    data["log"] = step.state(moment()) if step else sc_livelog.share_ages(tail.state()) if tail else sc_livelog.LogState().state()
                feed_at.step(data["log"], sc_feed.place_of(data.get("snapshot")), moment() if step else time.time())
                data["people"] = sc_feed.people(data["log"])
                data["bps"] = sc_feed.blueprints(data["log"].pop("bps", None), lambda n: sc_stats.blueprint_info(sc_stats._bp_clean(n)))
                data["names"] = sc_stats._slate_gun_names(data.get("snapshot"), data["log"]["loadout"].values())
                data["gear"] = sc_stats._slate_gear(data["log"]["loadout"].values())
                data["lastShip"] = sc_stats._slate_last_ship(data.get("snapshot"))
                data["paid"] = sc_stats._PAID.step(moment() if step else time.time(), (((data.get("snapshot") or {}).get("actor") or {}).get("state") or {}).get("uec_balance"), data["log"].get("contracts"))
                data["seatShip"] = sc_stats._slate_seat_ship(data.get("snapshot"), data["log"].get("channels"))
                data["afk"] = afk
                data["pips"] = pips.state(data.get("snapshot"))
                data["decoys"] = decoys.state()
                data["mining"] = sc_mining.live(refinery, "dev", data.get("snapshot"), data["log"], gather["list"])
                sv = urllib.parse.parse_qs(p.query).get("sv", [None])[0]
                data["surface"] = sc_stats.surface_payload(data["log"].pop("surface", None), sv)
                data["squad"] = squad.state()
                data["names"].update(sc_stats._slate_gun_names(None, squad.classes()))
                if a.state_file:
                    with open(a.state_file, encoding="utf-8") as fh:
                        for k, v in json.load(fh).items():
                            data[k] = {**data[k], **v} if isinstance(v, dict) and isinstance(data.get(k), dict) else v
                if "off" not in data:
                    data["off"] = keeper.step(data, data["log"])
                data["gather"] = gather["list"]
                last["log"] = data["log"]
                if spots:
                    data["spots"] = dict(book.for_kestrel(me, [], urllib.parse.parse_qs(p.query).get("sp", [None])[0]), **spots.status())
                data = sc_stats._json_safe(data)
                g = ((data.get("log") or {}).get("server") or {}).get("ground")
                if spots and g:
                    read.ground = dict(g, id=((step.state(moment()).get("server") or {}).get("shard")))
                    spots.tick()
                self._send(200, json.dumps(data, default=str))
            elif p.path == "/api/telemetry/fast":
                sc_stats.serve_fast(self, live)
            elif p.path == "/api/telemetry/ship":
                body = sc_stats.tlm_api_get(self.path, None, None, None)
                self._send(404, "{}") if body is None else self._send(200, body)
            elif p.path == "/api/telemetry/sound":
                blob = sc_stats.sc_sound.cue_bytes(urllib.parse.parse_qs(p.query).get("c", [None])[0], tempfile.gettempdir())
                self._send(404, "{}") if blob is None else self._send(200, blob, "audio/wav")
            elif p.path in sc_live_files.SOURCES:
                self._send(*sc_live_files.serve(self.path))
            elif p.path in sc_stats.ASSET_PATHS:
                code, body, ctype, extra = sc_stats.asset_answer(self.path)
                self._send(code, body, ctype, extra)
            elif p.path == "/seek":
                q = urllib.parse.parse_qs(p.query)
                with lock:
                    seek.update(start=float(q.get("t", [0])[0]), t0=time.time())
                    play.update(i=0, flat={}, ev=[])
                a.state, a.speed = q.get("state", [a.state])[0], float(q.get("speed", [a.speed])[0])
                self._send(200, json.dumps(seek))
            elif p.path == "/frame":
                held["name"] = urllib.parse.parse_qs(p.query).get("name", [held["name"]])[0]
                self._send(200, json.dumps({"frame": held["name"]}))
            elif p.path == "/shift_check.js":
                with open(os.path.join(os.path.dirname(os.path.abspath(__file__)), "shift_check.js"), encoding="utf-8") as fh:
                    self._send(200, fh.read(), "text/javascript; charset=utf-8")
            elif p.path == "/hand_fit.js":
                with open(os.path.join(HERE, "tools", "hand_fit.js"), encoding="utf-8") as fh:
                    self._send(200, fh.read(), "text/javascript; charset=utf-8")
            elif p.path == "/slate_audit.js":
                with open(os.path.join(HERE, "tools", "slate_audit.js"), encoding="utf-8") as fh:
                    self._send(200, fh.read(), "text/javascript; charset=utf-8")
            else:
                self._send(404, "{}")

        def do_POST(self):
            if urllib.parse.urlsplit(self.path).path == "/api/telemetry/sound":   # named here, never played
                n = int(self.headers.get("Content-Length") or 0)
                print("sound", self.rfile.read(min(n, 1024)), flush=True)
                self._send(200, '{"ok": true, "status": "OK"}')
                return
            if urllib.parse.urlsplit(self.path).path == "/api/telemetry/gather":
                n = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(min(n, 1024)) or b"{}")
                for g in gather["list"] or []:
                    if g[0] == body.get("n"):
                        g[2] = bool(body.get("on"))
                self._send(200, '{"ok": true}')
                return
            if urllib.parse.urlsplit(self.path).path == "/api/telemetry/spots" and spots:
                n = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(min(n, 1024)) or b"{}")
                if body.get("do"):
                    book.route = None
                r = {"ok": True, "status": "OK"} if body.get("do") else spots.press()
                print("spots", body, "->", r["status"], flush=True)
                self._send(200, json.dumps(r))
                return
            if urllib.parse.urlsplit(self.path).path == "/api/telemetry/squad":
                n = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(min(n, 1024)) or b"{}")
                r = squad.do(body)
                print("squad", body.get("do"), "->", r["status"], flush=True)
                self._send(200, json.dumps(r))
                return
            if urllib.parse.urlsplit(self.path).path == "/api/telemetry/afk":     # the switch only, nothing is pressed
                n = int(self.headers.get("Content-Length") or 0)
                afk["on"] = bool(json.loads(self.rfile.read(min(n, 1024)) or b"{}").get("on"))
                self._send(200, json.dumps({"ok": True, "afk": afk}))
                return
            if urllib.parse.urlsplit(self.path).path == "/api/telemetry/refinery":    # kept in memory
                n = int(self.headers.get("Content-Length") or 0)
                r = dict(refinery.act("dev", json.loads(self.rfile.read(min(n, 1024)) or b"{}")), ok=True)
                print("refinery", r["status"], flush=True)
                self._send(200, json.dumps(r))
                return
            if urllib.parse.urlsplit(self.path).path == "/api/telemetry/display":    # the real run with stand-ins, no key goes out
                n = int(self.headers.get("Content-Length") or 0)
                r = display.run((json.loads(self.rfile.read(min(n, 1024)) or b"{}")).get("level"))
                print("display", r, flush=True)
                self._send(200, json.dumps(r))
                return
            if urllib.parse.urlsplit(self.path).path == "/api/telemetry/decoys":    # the real run in a made-up ship, no key goes out
                n = int(self.headers.get("Content-Length") or 0)
                r = decoys.do(json.loads(self.rfile.read(min(n, 1024)) or b"{}"))
                print("decoys", r, flush=True)
                self._send(200, json.dumps(r))
                return
            if urllib.parse.urlsplit(self.path).path == "/api/telemetry/pips":    # a sender that presses nothing
                n = int(self.headers.get("Content-Length") or 0)
                body = json.loads(self.rfile.read(min(n, 1024)) or b"{}")
                r = pips.do(body)
                print("pips", body, "->", r["status"], flush=True)
                self._send(200, json.dumps(r))
                return
            if urllib.parse.urlsplit(self.path).path != "/api/telemetry/action":
                self._send(404, "{}")
                return
            n = int(self.headers.get("Content-Length") or 0)
            body = json.loads(self.rfile.read(n) or b"{}") if 0 < n <= 1024 else None
            if a.send_to_game:
                r = sc_stats.slate_action(body)
            else:
                ok = isinstance(body, dict) and body.get("action") in sc_stats.SLATE_ACTIONS
                r = {"ok": ok, "status": "OK" if ok else "NOT_ALLOWED", "message": ""}
            print("action", body, "->", r.get("status"), flush=True)
            self._send(200, json.dumps(r))

        def log_message(self, *args):
            pass

    srv = http.server.ThreadingHTTPServer(("127.0.0.1", a.port), H)
    print(f"slate dev: http://127.0.0.1:{a.port}/live  ({a.recording or a.fixture}, {len(rec or fr)} rows)")
    srv.serve_forever()


if __name__ == "__main__":
    main()
