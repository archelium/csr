"""Dev preview for the Kestrel slate: the page plus a telemetry capture replayed in a loop.

  py -3 tools/slate_dev.py --fixture takeoff [--port 7895] [--log path/to/Game.log] [--state waiting] [--range -170:]
  py -3 tools/slate_dev.py --frame eva --log path/to/Game.log --scan "path/to/logbackups/*.log"
  py -3 tools/slate_dev.py --recording %LOCALAPPDATA%/CSR/telemetry/LIVE/<file>.jsonl.gz [--start 1500] [--speed 4]

Serves /live, /api/telemetry/live and /api/telemetry/ship like CSR does, with no key,
plus /slate_audit.js (load it in the page, then auditLive({touch: true})).
For layout work and the browser audit only. Nothing here ships in the exe."""
import argparse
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
import urllib.parse

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import sc_keys  # noqa: E402
import sc_live_files  # noqa: E402
import sc_livelog  # noqa: E402
import sc_slate  # noqa: E402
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--fixture", default="takeoff", choices=("takeoff", "landing"))
    ap.add_argument("--port", type=int, default=7895)
    ap.add_argument("--log", default=None, help="a Game.log to tail for the log state")
    ap.add_argument("--state", default="live", choices=("live", "waiting"))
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
    ap.add_argument("--models", default=None,
                    help="folder with <CLASS>.khm1.gz and <CLASS>.motion.json, served instead of CSR's own ship models")
    ap.add_argument("--state-file", default=None, help="JSON merged over every live answer, e.g. {\"log\": {...}}")
    a = ap.parse_args()

    def model(path):
        """(mesh, motion) of a ship from --models. Variants fall back to their base class: DRAK_Corsair_Exec_Military -> DRAK_Corsair."""
        c = re.sub(r"\W", "", urllib.parse.parse_qs(urllib.parse.urlsplit(path).query).get("c", [""])[0])
        while a.models and c.count("_") >= 1:
            f = os.path.join(a.models, c)
            if os.path.exists(f + ".khm1.gz") and os.path.exists(f + ".motion.json"):
                with open(f + ".khm1.gz", "rb") as m, open(f + ".motion.json", "rb") as n:
                    return m.read(), n.read()
            c = c.rsplit("_", 1)[0]
        return None
    lo, hi = (int(x) if x else None for x in a.range.split(":"))
    fr = frames(a.fixture)[lo:hi] if not a.recording else None
    rec = recording(a.recording) if a.recording else None
    play = {"i": 0, "flat": {}, "ev": []}
    lock = threading.Lock()
    t0 = time.time()

    def rec_frame():
        """Apply recording rows up to the play clock; loops at the end."""
        end = rec[-1]["t"] if rec else 0
        clock = a.start + (time.time() - t0) * a.speed
        if end:
            clock = a.start + (clock - a.start) % max(1.0, end - a.start)
        if play["i"] and rec[play["i"] - 1]["t"] > clock:
            play.update(i=0, flat={})
        while play["i"] < len(rec) and rec[play["i"]]["t"] <= clock:
            r = rec[play["i"]]
            for k in r.get("-") or []:
                play["flat"].pop(k, None)
            play["flat"].update({k: v for k, v in r.items() if k not in ("t", "-", "ev")})
            for e in r.get("ev") or []:
                play["ev"].append({"t": time.time() - (clock - r["t"]) / a.speed, "type": e})
            play["i"] += 1
        play["ev"] = play["ev"][-50:]
        return unflatten(play["flat"]), list(play["ev"])
    scanned = [sc_stats.scan_log(f) for g in a.scan for f in sorted(glob.glob(g))]
    sc_stats._SURFACE = sc_stats.surface_by_channel(scanned)
    tail = sc_livelog.LiveTail(lambda: a.log, lambda c: sc_stats.place_name(c)[0]) if a.log else None

    held = {"name": a.frame}
    afk = {"on": False, "away": 0, "after": 300, "n": 0, "err": "", "ago": None}

    pcfg = {"power_keys": a.pips != "off"}
    fake = sc_keys.Keys(front=lambda: a.pips != "away", send=lambda c, up: True)
    if a.pips == "nokey":
        fake.run = lambda body, d: {"ok": False, "status": "NO_KEY"}
    pips = sc_keys.Pips(lambda: pcfg, lambda ch: pcfg.update(ch) or pcfg, lambda: ("LIVE", ""), fake)

    def live():
        if held["name"]:
            with open(a.frames_file, encoding="utf-8") as fh:
                return {"state": "live", "reason": "", "snapshot": json.load(fh)[held["name"]], "events": []}
        if a.state != "live":
            return {"state": a.state, "reason": "", "snapshot": {}, "events": []}
        if rec is not None:
            with lock:
                snap, evs = rec_frame()
                n = play["i"]
            return {"t": n, "state": "live", "reason": "", "snapshot": snap, "events": evs}
        i = int((time.time() - t0) * 14) % len(fr)
        snap, evs = fr[i]
        return {"state": "live", "reason": "", "snapshot": snap, "events": [{"t": time.time(), "type": e} for e in evs]}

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
                data["log"] = sc_livelog.share_ages(tail.state()) if tail else sc_livelog.LogState().state()
                data["names"] = sc_stats._slate_gun_names(data.get("snapshot"), data["log"]["loadout"].values())
                data["gear"] = sc_stats._slate_gear(data["log"]["loadout"].values())
                data["lastShip"] = sc_stats._slate_last_ship(data.get("snapshot"))
                data["seatShip"] = sc_stats._slate_seat_ship(data.get("snapshot"), data["log"].get("channels"))
                data["afk"] = afk
                data["pips"] = pips.state(data.get("snapshot"))
                sv = urllib.parse.parse_qs(p.query).get("sv", [None])[0]
                data["surface"] = sc_stats.surface_payload(data["log"].pop("surface", None), sv)
                if a.state_file:
                    with open(a.state_file, encoding="utf-8") as fh:
                        for k, v in json.load(fh).items():
                            data[k] = {**data[k], **v} if isinstance(v, dict) and isinstance(data.get(k), dict) else v
                self._send(200, json.dumps(sc_stats._json_safe(data), default=str))
            elif p.path == "/api/telemetry/fast":
                sc_stats.serve_fast(self, live)
            elif p.path == "/api/telemetry/ship":
                body = sc_stats.tlm_api_get(self.path, None, None, None)
                self._send(404, "{}") if body is None else self._send(200, body)
            elif p.path == "/api/telemetry/sound":
                blob = sc_stats.sc_sound.cue_bytes(urllib.parse.parse_qs(p.query).get("c", [None])[0], tempfile.gettempdir())
                self._send(404, "{}") if blob is None else self._send(200, blob, "audio/wav")
            elif p.path in sc_live_files.SOURCES:
                self._send(200, *sc_live_files.serve(p.path))
            elif p.path == "/api/telemetry/motion":
                got = model(self.path)
                self._send(404, "{}") if got is None else self._send(200, got[1])
            elif p.path == "/api/telemetry/mesh":
                got = model(self.path)
                blob = got[0] if got else sc_stats.tlm_mesh(self.path)
                self._send(404, "{}") if blob is None else self._send(200, blob, "application/octet-stream",
                                                                       {"Content-Encoding": "gzip"})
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
            if urllib.parse.urlsplit(self.path).path == "/api/telemetry/afk":     # the switch only, nothing is pressed
                n = int(self.headers.get("Content-Length") or 0)
                afk["on"] = bool(json.loads(self.rfile.read(min(n, 1024)) or b"{}").get("on"))
                self._send(200, json.dumps({"ok": True, "afk": afk}))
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
