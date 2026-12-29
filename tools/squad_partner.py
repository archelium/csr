"""A made-up squad member to try Squad alone: joins your squad and walks around you, shoots, gets hurt, goes down, marks things.

    python tools/squad_partner.py

It asks for the uplink link and the squad code, both stay hidden and only in memory. It says what it does, so you see whether Kestrel
shows it. Without your position it can only send its status. Ctrl+C or Enter ends it, then it leaves the squad."""
import getpass
import math
import os
import re
import sys
import threading
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import sc_squad  # noqa: E402
import sc_squad_live  # noqa: E402

NAME = "Test_Partner"
RADIUS_M, WALK_MS = 12.0, 3.0
GUN, PISTOL = "behr_rifle_ballistic_01", "klwe_pistol_energy_01"
#: (seconds in, what it does, changes of its state). Starts over after LAP_S
PLOT = [(0, "walks around you, full health, 6 magazines", {"st": "up", "hp": 100, "o2": 100, "hr": 92, "injuries": {}, "mags": [6, 0]}),
        (20, "shoots: 4 magazines left, 1 of them used", {"mags": [4, 1], "hr": 128}),
        (35, "is hit: 62 % health, left arm minor", {"hp": 62, "injuries": {"la": "min"}, "hr": 141}),
        (50, "is badly hurt: 28 %, torso severe. Amber", {"hp": 28, "injuries": {"t": "sev", "la": "min"}, "hr": 156}),
        (65, "goes DOWN. Red, first in the list", {"st": "down", "hp": 0, "hr": 38}),
        (85, "is back up and healed", {"st": "up", "hp": 100, "injuries": {}, "hr": 104}),
        (95, "marks a weapon: a soft sound, a line on MAIN, a marker on NAV", "weapon"),
        (115, "sends you an order, GO HERE: another sound. Tap ON IT or walk there", "go"),
        (150, "stands still", "still")]
LAP_S = 170


class Partner:
    def __init__(self, link, code, say=print, now=time.monotonic):
        self.say, self.now, self.t0, self.step_n, self.at, self.angle, self.still = say, now, now(), 0, None, 0.0, False
        self.last, self.near, self.refs, self.heard = now(), None, {}, set()
        self.me = {"name": NAME, "full": True, "seat": "foot", "hand": GUN, "primary": GUN, "sidearm": PISTOL, "med": 2, "oxy": 1, "throw": 2, **PLOT[0][2]}
        self.q = sc_squad.Squad(link, code, self.about)

    # -- the ground around a place: x east, y north, in metres --

    @staticmethod
    def axes(p):
        r = math.sqrt(sum(v * v for v in p))
        u = [v / r for v in p]
        h = math.hypot(u[0], u[1])
        e = [-u[1] / h, u[0] / h, 0.0] if h > 1e-9 else [0.0, 1.0, 0.0]
        return e, [u[1] * e[2] - u[2] * e[1], u[2] * e[0] - u[0] * e[2], u[0] * e[1] - u[1] * e[0]]

    @classmethod
    def beside(cls, p, east, north):
        e, n = cls.axes(p)
        return [p[i] + (e[i] * east + n[i] * north) / 1000 for i in range(3)]

    def you(self):
        """The nearest thing to you: the first member with a position."""
        with self.q.lock:
            for o in self.q.members.values():
                m = o["m"]
                if m["at"] and o["n"]:
                    return {"n": o["n"], "body": m["body"], "at": list(m["at"]), "shard": m["shard"]}
        return None

    def about(self):
        """Asked by the squad's thread once a second."""
        now, you = self.now(), self.you()
        dt, self.last = now - self.last, now
        if you:
            if self.at is None or self.body != you["body"] or math.dist(self.at, you["at"]) > .3:
                self.at, self.body = self.beside(you["at"], RADIUS_M, 0), you["body"]
            if not (self.still or self.me["st"] == "down"):
                self.angle += WALK_MS * dt / RADIUS_M
                goal = self.beside(you["at"], RADIUS_M * math.cos(self.angle), RADIUS_M * math.sin(self.angle))
                way = math.dist(goal, self.at) * 1000
                k = min(1.0, WALK_MS * 1.6 * dt / way) if way > .01 else 1.0
                e, n = self.axes(self.at)
                d = [b - a for a, b in zip(self.at, goal)]
                if way > .3:
                    self.look = math.degrees(math.atan2(sum(a * b for a, b in zip(d, e)), sum(a * b for a, b in zip(d, n)))) % 360
                self.at = [a + v * k for a, v in zip(self.at, d)]
        self.near = you
        me = dict(self.me)
        if self.at and you:
            me.update(body=self.body, x=self.at[0], y=self.at[1], z=self.at[2], age=0, look=getattr(self, "look", 0))
        return me

    def tick(self):
        t = (self.now() - self.t0) % LAP_S
        n = max(i for i, p in enumerate(PLOT) if p[0] <= t)
        if n != self.step_n or not self.refs.get("begun"):
            self.refs["begun"], self.step_n = True, n
            _, what, do = PLOT[n]
            self.still = do == "still"
            if isinstance(do, dict):
                self.me.update(do)
            elif do in ("weapon", "go"):
                if not self.near:
                    what = "would mark something now, but doesn't know where you are"
                else:
                    at = self.beside(self.near["at"], -18, 14) if do == "weapon" else self.beside(self.near["at"], 20, 10)
                    self.refs[do] = self.q.mark(do, self.near["body"], at, self.near["n"] if do == "go" else None)
            self.q.wake.set()
            self.say(f"{time.strftime('%H:%M:%S')}  {NAME} {what}")
        for m in self.q.state()["marks"]:
            if m["by"] not in (0, None) and m["ref"] not in self.heard:
                self.heard.add(m["ref"])
                self.say(f"{time.strftime('%H:%M:%S')}  You marked: {m['kind']}")
            for a in m["answers"] if m["by"] == 0 else ():
                if (m["ref"], a["says"]) not in self.heard:
                    self.heard.add((m["ref"], a["says"]))
                    self.say(f"{time.strftime('%H:%M:%S')}  Your answer arrived: " + {"yes": "ON IT", "no": "CAN'T", "there": "you are there", "taken": "TAKEN"}[a["says"]])


def main():
    # the partner is on your server: it repeats the mark your own message carries
    link = getpass.getpass("Uplink link, stays hidden: ").strip()
    if not sc_squad.parse_link(link):
        sys.exit("That's not a link. It looks like https://host#key.")
    typed = getpass.getpass("Squad code, stays hidden: ")
    code = sc_squad_live.find_code(typed) or sc_squad.clean_code(re.sub(r"[^0-9A-Za-z]", "", typed))
    if not code:
        sys.exit("That's not a squad code. It has 10 signs.")
    p = Partner(link, code)
    mark = sc_squad.shard_mark
    sc_squad.shard_mark = lambda s: (p.near or {}).get("shard") if s is None else mark(s)
    p.q.start()
    done = threading.Event()
    threading.Thread(target=lambda: (sys.stdin.readline(), done.set()), daemon=True).start()
    print("Joining. Press Enter to end.", flush=True)
    was, told = None, 0.0
    try:
        while not done.wait(.2):
            s = p.q.state()
            now = s["error"] or ("nobody" if not s["members"] else "blind" if not p.near else "near")
            if now != was and time.monotonic() - told > 3:
                was, told = now, time.monotonic()
                print({"nobody": "Connected. Nobody else is in this squad yet: is the code right, and is your squad still on?",
                       "blind": "Your squad is found. Your position isn't there yet: type r_displayinfo 4 in the game.",
                       "near": "Your squad is found, with your position."}.get(now, now), flush=True)
            if s["members"]:
                p.tick()
    except KeyboardInterrupt:
        pass
    p.q.leave(wait=5)
    print(f"{NAME} left the squad.")


if __name__ == "__main__":
    main()
