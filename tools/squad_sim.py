"""Made-up squads over a real relay on this PC: how long a position takes from one member to the others, and what it costs.

    python tools/squad_sim.py                       three members for 30 s
    python tools/squad_sim.py --squads 20 --members 8
A member gets a new position every 2 s like CSR does (sc_stats' WHERE_S), all on one made-up site on Nyx I."""
import argparse
import ctypes
import math
import os
import random
import statistics
import subprocess
import sys
import tempfile
import threading
import time
from ctypes import wintypes

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import sc_squad  # noqa: E402

READ_S = 2.0
KEY = "simulation-key-0123456789"
# the address limit is lifted, here everyone comes from this PC
RELAY = ("import sys; sys.path.insert(0, sys.argv[1]); import csr_relay as r; r.IP_MEMBERS_MAX = 10**6; r.IP_RATE = (10**6, 10**6);"
         "s = r.Server(('127.0.0.1', 0), r.read_key()); print(s.server_address[1], flush=True); s.serve_forever()")


class Walk:
    """Someone on foot around a point on the ground, 1.5 to 6 m/s."""

    def __init__(self, i, seed):
        self.r = random.Random(seed)
        self.name, self.ang, self.t0 = f"Pilot_{chr(65 + i)}", self.r.uniform(0, 6.3), time.monotonic() - self.r.uniform(0, READ_S)
        self.x, self.y, self.v, self.n, self.made = 0.0, 0.0, self.r.uniform(1.5, 6), -1, {}

    def __call__(self):
        n = int((time.monotonic() - self.t0) / READ_S)
        if n != self.n:
            self.n = n
            self.ang += self.r.uniform(-.7, .7)
            self.x += math.cos(self.ang) * self.v * READ_S / 1000
            self.y += math.sin(self.ang) * self.v * READ_S / 1000
            self.made[(round(600 + self.x, 4), round(self.y, 4))] = self.t0 + n * READ_S
        return {"name": self.name, "body": "Nyx I", "x": 600 + self.x, "y": self.y, "z": 800.0, "st": "up", "shard": "sim",
                "age": time.monotonic() - self.t0 - n * READ_S}


def used(handle):
    """CPU seconds and MB of a process."""
    k, ps = ctypes.WinDLL("kernel32"), ctypes.WinDLL("psapi")
    t = [wintypes.FILETIME() for _ in range(4)]
    k.GetProcessTimes(wintypes.HANDLE(handle), *(ctypes.byref(v) for v in t))
    mem = (ctypes.c_size_t * 10)()
    ps.GetProcessMemoryInfo(wintypes.HANDLE(handle), ctypes.byref(mem), ctypes.sizeof(mem))
    return sum((v.dwHighDateTime << 32 | v.dwLowDateTime) / 1e7 for v in t[2:]), mem[2] / 2 ** 20


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--members", type=int, default=3)
    p.add_argument("--squads", type=int, default=1)
    p.add_argument("--seconds", type=float, default=30)
    a = p.parse_args()
    with tempfile.TemporaryDirectory() as tmp:
        path = os.path.join(tmp, "relay.key")
        with open(path, "w", encoding="ascii") as f:
            f.write(KEY)
        relay = subprocess.Popen([getattr(sys, "_base_executable", sys.executable), "-c", RELAY, os.path.join(ROOT, "relay")],
                                 stdout=subprocess.PIPE, env={**os.environ, "CSR_RELAY_KEY_FILE": path})
        try:
            run(a, relay)
        finally:
            relay.kill()
            relay.wait()


def run(a, relay):
    link = f"http://127.0.0.1:{int(relay.stdout.readline())}#{KEY}"
    squads = []
    for s in range(a.squads):
        code = sc_squad.new_code()
        walks = [Walk(i, s * 100 + i) for i in range(a.members)]
        squads.append((walks, [sc_squad.Squad(link, code, w) for w in walks]))
    everyone = [q for _, qs in squads for q in qs]
    for q in everyone:
        q.start()
        time.sleep(1 / len(everyone))
    time.sleep(3)
    cpu0, me0, t0 = used(relay._handle)[0], time.process_time(), time.monotonic()
    waits, seen, trips, errors = [], set(), [], set()
    walks, watch = squads[0]
    names = {w.name: w for w in walks}
    while time.monotonic() - t0 < a.seconds:
        for i, q in enumerate(watch):
            for m in q.state()["members"]:
                made = names[m["name"]].made.get((m["x"], m["y"]))
                if made and made > t0 and (i, m["name"], made) not in seen:
                    seen.add((i, m["name"], made))
                    waits.append(time.monotonic() - made)
        trips += [q.trip for q in everyone if q.trip]
        errors |= {q.error for q in everyone if q.error}
        time.sleep(.02)
    dt = time.monotonic() - t0
    cpu, mb = used(relay._handle)
    print(f"{a.squads} squads of {a.members}, {dt:.0f} s, errors: {sorted(errors) or 'none'}")
    print(f"position to the others   middle {statistics.median(waits):.2f} s, 95 % {sorted(waits)[int(len(waits) * .95)]:.2f} s, "
          f"most {max(waits):.2f} s, {len(waits)} positions")
    print(f"one exchange             middle {statistics.median(trips) * 1000:.1f} ms, most {max(trips) * 1000:.0f} ms")
    print(f"relay                    {(cpu - cpu0) / dt * 100:.1f} % of one core, {mb:.0f} MB")
    print(f"one member               {(time.process_time() - me0) / dt / len(everyone) * 100:.2f} % of one core with this measuring, "
          f"{threading.active_count()} threads in all")
    size = len('{"r":"","m":"","d":""}') + 48 + 1232
    print(f"bytes a second           about {size + 200} out, {(a.members - 1) * 1262 + 200} in, per member")
    for q in everyone:
        q.leave()
    everyone[-1].leave(wait=2)


if __name__ == "__main__":
    main()
