"""Does everything on Kestrel fit? Opens the real page in made-up moments (tools/slate_states.py) and lists every text or key that leaves
its panel, is cut, or lies under or on another one. Texts drawn into the 3D view and the horizon count too.

  py -3 tools/slate_fit.py [--states in,combat] [--sizes 1210x834,2560x720] [--packs folder;folder] [--shots folder] [--all]

One browser at idle priority. Without --packs the ships are outlines. --all also lists names that end in dots, they are allowed.
Ends with 1 when something doesn't fit. Run it before every release."""
import argparse
import base64
import collections
import ctypes
import json
import os
import shutil
import socket
import subprocess
import sys
import tempfile
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.dont_write_bytecode = True
import slate_states  # noqa: E402
from shoot import EDGE, WS  # noqa: E402

# w before a size: a window with a mouse on a PC, the others are touched
SIZES = ("1210x834", "1210x745", "834x1210", "2560x720", "720x2560", "390x844", "w1920x945", "w1366x640", "w1280x640")
IDLE = 0x40
READY = "typeof MODEL!=='undefined'&&MODEL.live&&!!(window.KMAIN&&KMAIN.root)&&(document.getElementById('app').classList.contains('phone')||!!(KMAIN.SC&&KMAIN.SC.on))"


def wait(ask, s=20):
    end = time.time() + s
    while time.time() < end:
        try:
            r = ask()
            if r:
                return r
        except (OSError, ValueError, StopIteration, KeyError):
            pass
        time.sleep(.1)
    raise SystemExit("no answer")


def free_port():
    """Windows keeps whole ranges of ports to itself, others after every start"""
    while True:                                  # Edge refuses some low ones, 6668 among them (ERR_UNSAFE_PORT)
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            if s.getsockname()[1] > 11000:
                return s.getsockname()[1]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--states", default=",".join(slate_states.NAMES))
    ap.add_argument("--sizes", default=",".join(SIZES))
    ap.add_argument("--packs", default=None)
    ap.add_argument("--shots", default=None)
    ap.add_argument("--port", type=int, default=0, help="for the page. Without it a free one")
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()
    a.port, debug = a.port or free_port(), free_port()
    if os.name == "nt":
        ctypes.windll.kernel32.SetPriorityClass(ctypes.c_void_p(-1), IDLE)
    tmp = tempfile.mkdtemp(prefix="slate-fit-")
    sf, url = os.path.join(tmp, "state.json"), f"http://127.0.0.1:{a.port}"

    def put(k):
        with open(sf + ".new", "w", encoding="utf-8") as fh:
            json.dump(slate_states.state(k), fh)
        for _ in range(50):
            try:
                return os.replace(sf + ".new", sf)
            except OSError:
                time.sleep(.02)
    names, sizes = a.states.split(","), [(s[0] == "w", *map(int, s.lstrip("w").split("x"))) for s in a.sizes.split(",")]
    put(names[0])
    cmd = [sys.executable, "-B", os.path.join(HERE, "slate_dev.py"), "--frame", "eva", "--state-file", sf, "--port", str(a.port)]
    if a.packs:                                  # several folders as one, by hard link
        one = os.path.join(tmp, "packs")
        os.makedirs(one)
        for d in reversed(a.packs.split(";")):
            for f in os.listdir(d):
                if os.path.isfile(os.path.join(d, f)):
                    if os.path.exists(os.path.join(one, f)):
                        os.remove(os.path.join(one, f))
                    try:
                        os.link(os.path.join(d, f), os.path.join(one, f))
                    except OSError:
                        shutil.copyfile(os.path.join(d, f), os.path.join(one, f))
        cmd += ["--packs", one]
    else:
        cmd += ["--offline"]
    srv = subprocess.Popen(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=IDLE)
    edge = subprocess.Popen([EDGE, "--headless=new", "--hide-scrollbars", "--use-angle=d3d11", "--mute-audio", f"--remote-debugging-port={debug}",
                             f"--user-data-dir={os.path.join(tmp, 'edge')}", "about:blank"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, creationflags=IDLE)
    found = collections.OrderedDict()
    try:
        page = wait(lambda: next(t for t in json.load(urllib.request.urlopen(f"http://127.0.0.1:{debug}/json")) if t["type"] == "page"))
        def up():
            if srv.poll() is not None:
                raise SystemExit(f"slate_dev.py ended with {srv.returncode}, start it by hand to see why: {' '.join(cmd[2:])}")
            return urllib.request.urlopen(url + "/live").status == 200
        wait(up, 40)
        ws = WS(page["webSocketDebuggerUrl"])
        ws.call("Page.enable")
        ws.call("Runtime.enable")
        with open(os.path.join(HERE, "slate_fit.js"), encoding="utf-8") as fh:
            js = fh.read()
        ws.call("Page.addScriptToEvaluateOnNewDocument", source=js + "\nfitInstall();")

        def ev(code):
            r = ws.call("Runtime.evaluate", expression=code, returnByValue=True, awaitPromise=True)
            if "exceptionDetails" in r:
                raise SystemExit(str(r["exceptionDetails"].get("exception", {}).get("description"))[:900])
            return r["result"].get("value")

        def look(k, size, how, moving=False):
            for q in ev(f"fitCheck({'true' if moving else 'false'})"):
                if q["kind"] != "shortened" or a.all:
                    found.setdefault((q["kind"], q["where"], q["text"]), [q["by"]]).append(f"{size} {k} {how}")
            if a.shots and not moving:
                os.makedirs(a.shots, exist_ok=True)
                with open(os.path.join(a.shots, f"{k}-{how}-{size}.png"), "wb") as fh:
                    fh.write(base64.b64decode(ws.call("Page.captureScreenshot", format="png")["data"]))
        for win, w, h in sizes:
            size = f"{'w' if win else ''}{w}x{h}"
            ws.call("Emulation.setTouchEmulationEnabled", enabled=not win, maxTouchPoints=5)
            ws.call("Emulation.setDeviceMetricsOverride", width=w, height=h, deviceScaleFactor=1, mobile=False)
            fresh = True
            for k in names:
                put(k)
                if fresh or k in ("down", "dead"):          # the rest follows on the open page, like in the game
                    ws.call("Page.navigate", url=url + "/live")
                    time.sleep(.3)
                    wait(lambda: ev(READY))
                    put(k)
                fresh = k in ("down", "dead", "master")
                for _ in range(slate_states.HITS.get(k, 0)):
                    time.sleep(.7)
                    put(k)
                time.sleep(1.6)
                if k in slate_states.HAND:
                    ev(slate_states.HAND_JS)
                    fresh = True
                if k in slate_states.CARD:                  # the map with a place picked, over the page
                    ev(slate_states.CARD_JS % tuple(map(json.dumps, slate_states.CARD[k][1:])))
                    look(k, size, "page")
                    fresh = True
                    continue
                if not ev("KMAIN.mini.on"):
                    look(k, size, "page")
                    continue
                for how in ("small", "large"):
                    ev(f"KMAIN.hand({'true' if how == 'large' else 'false'})")
                    for _ in range(2):
                        time.sleep(.1)
                        look(k, size, how, True)
                    time.sleep(.75)
                    look(k, size, how)
                err = ev("(window.SLATE_ERRORS||[]).slice(0,3)")
                if err:
                    found.setdefault(("script error", "", err[0][:160]), [""]).append(f"{size} {k}")
            print(size, "done", flush=True)
    finally:
        edge.kill()
        srv.kill()
        edge.wait()
        time.sleep(.3)
        shutil.rmtree(tmp, ignore_errors=True)
    for (kind, where, text), (by, *at) in found.items():
        print(f"{kind}: \"{text}\" {where}{' by ' + by if by else ''}  [{len(at)}x] {', '.join(at[:3])}")
    print(f"{len(found)} things don't fit" if found else "everything fits")
    return 1 if found else 0


if __name__ == "__main__":
    sys.exit(main())
