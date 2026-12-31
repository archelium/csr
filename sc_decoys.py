"""DECOY and NOISE on Kestrel: a tap presses the player's own keys, only while the game is in front.

How the number is set (defaultProfile.xml, 5.0.205): a tap on the decoy key launches the burst the ship is set to, two more keys make it one larger
or smaller (RAlt+H, LAlt+H). Holding the decoy key sets it by time, but how fast it counts and where it ends is in no data file, so CSR uses
the exact keys. The burst itself isn't in the telemetry, the decoys that are left are: every launch is counted, and that count is the burst.
In a ship nobody launched from yet the burst is unknown. The first tap then launches what the ship is set to and CSR corrects it after that.
Noise has no number in the game, one tap is one launch."""
import threading
import time

import sc_keys

KEYS = {"launch": "v_weapon_countermeasure_decoy_launch", "more": "v_weapon_countermeasure_decoy_burst_increase",
        "less": "v_weapon_countermeasure_decoy_burst_decrease", "noise": "v_weapon_countermeasure_noise_launch"}
MOST, FIRST = 10, 3                         # the highest number to pick, and the one before anybody picked
STEP_S = .035                               # down and up of each step, the modifier stays down
SHOT_S, CALM_S, LATE_S = .3, .4, 1.2        # a decoy leaves every 0.13 to 0.2 s, then it has to stay quiet, the telemetry comes later


def amounts(snap):
    """{"decoy": n, "noise": n} of the ship you sit in, only the launchers it has. A launcher without an amount is empty."""
    out = {}
    for c in ((snap or {}).get("weapons") or {}).get("countermeasures") or []:
        for k in ("decoy", "noise"):
            if k in str(c.get("type") or "").lower():
                out[k] = out.get(k, 0) + int(c.get("amount") or 0)
    return out


def clean(rows):
    """{ship class: number}, "" for ships without one of their own."""
    rows = rows if isinstance(rows, dict) else {}
    return {str(k): v for k, v in rows.items() if isinstance(v, int) and not isinstance(v, bool) and 1 <= v <= MOST}


class Decoys:
    """keys: sc_keys.Keys, its lock is shared, so no two runs mix. snap: () -> the telemetry's frame."""

    def __init__(self, settings, save, channel, keys, snap, now=time.monotonic):
        self.settings, self.save, self.channel, self.keys, self.snap, self.now = settings, save, channel, keys, snap, now
        self.ship, self.burst, self.gen, self.lock = None, None, 0, threading.Lock()

    def look(self):
        """The amounts, and the burst is forgotten in another ship or out of the seat."""
        s = self.snap() or {}
        cls = ((s.get("vehicle") or {}).get("state") or {}).get("class_name")
        if cls != self.ship:
            self.ship, self.burst = cls, None
        return amounts(s)

    def number(self):
        rows = clean(self.settings().get("decoys"))
        return rows.get(self.ship or "", rows.get("", FIRST))

    def state(self):
        self.look()
        return {"n": self.number(), "most": MOST}

    def do(self, body, here=False):
        """{"decoy": 1}, {"noise": 1} or {"set": number}. {"ok", "status"} and with a launch "want" and "launched" (None: not counted)."""
        body = body if isinstance(body, dict) else {}
        n = body.get("set")
        if "set" in body and (isinstance(n, bool) or not isinstance(n, int) or not 1 <= n <= MOST) or not {"set", "decoy", "noise"} & set(body):
            return {"ok": False, "status": "NOT_ALLOWED"}
        have = self.look()
        if "set" in body:
            rows = clean(self.settings().get("decoys"))
            rows[self.ship or ""] = n
            if self.save({"decoys": rows}) is None:
                return {"ok": False, "status": "NOT_SAVED"}
            # the ship is set now, while there is time. A burst nobody knows is left alone, the first launch tells it
            if self.burst is not None and self.settings().get("power_keys"):
                self.locked(lambda codes: self.tune(codes, n), here)
            return {"ok": True, "status": "OK", "n": n}
        if not self.settings().get("power_keys"):
            return {"ok": False, "status": "OFF"}
        kind = "decoy" if "decoy" in body else "noise"
        if not have.get(kind):
            return {"ok": False, "status": "NONE_LEFT" if kind in have else "NOT_ALLOWED"}
        return self.launch(kind, min(self.number(), have[kind]) if kind == "decoy" else 1, here)

    def locked(self, job, here):
        """job(codes) with the keys to itself."""
        ch = self.channel()
        if not ch:
            return "NO_GAME"
        codes = sc_keys.binds(ch[1])
        k = self.keys
        if not k.busy.acquire(blocking=False):
            return "BUSY"
        try:
            if here and not k.front() and k.bring():
                k.sleep(.15)
            return job(codes) if k.front() else "NOT_IN_FRONT"
        finally:
            k.busy.release()

    def tune(self, codes, n):
        """The burst from what it is to n, one key press each."""
        d = n - self.burst
        keys = codes.get(KEYS["more" if d > 0 else "less"])
        if not d:
            return "OK"
        if not keys:
            return "NO_KEY"
        k, down = self.keys, []
        try:
            for c in keys[:-1]:
                down.append(c)
                if not k.send(c, False):
                    return "ERROR"
                k.sleep(STEP_S)
            for _ in range(abs(d)):
                if not k.front():
                    return "NOT_IN_FRONT"
                try:
                    if not k.send(keys[-1], False):
                        return "ERROR"
                    k.sleep(STEP_S)
                finally:
                    k.send(keys[-1], True)
                k.sleep(STEP_S)
                self.burst += 1 if d > 0 else -1
            return "OK"
        finally:
            for c in reversed(down):
                k.send(c, True)

    def launch(self, kind, want, here):
        with self.lock:
            self.gen += 1
            gen = self.gen
        start = {}

        def go(codes):
            key = codes.get(KEYS["launch" if kind == "decoy" else "noise"])
            if not key:
                return "NO_KEY"
            if kind == "decoy" and self.burst is not None:
                done = self.tune(codes, want)
                if done != "OK":
                    return done
                self.keys.sleep(STEP_S)
            if not self.keys.front():
                return "NOT_IN_FRONT"
            start["n"] = amounts(self.snap()).get(kind)
            return "OK" if self.keys.press(key, False) else "ERROR"
        status = self.locked(go, here)
        if status != "OK":
            return {"ok": False, "status": status}
        out = {"ok": True, "status": "OK", "want": want, "launched": None}
        n = self.count(kind, start.get("n"), want, gen)
        if n is None:                       # another tap came, or the ship is gone
            return out
        out["launched"] = n
        if kind == "decoy":
            self.burst = n if 0 < n < start["n"] else None       # an empty launcher doesn't tell the burst
            if self.burst is not None and self.burst != self.number():
                self.locked(lambda codes: self.tune(codes, self.number()) if gen == self.gen else "OK", False)
        return out

    def count(self, kind, before, want, gen):
        """How many left the ship: until enough did and it stayed quiet, or the time is up."""
        if before is None:
            return None
        t0 = calm = self.now()
        low, end = before, t0 + LATE_S + SHOT_S * want
        while self.now() < end:
            self.keys.sleep(.05)
            n = amounts(self.snap()).get(kind)
            if gen != self.gen or n is None:
                return None
            if n < low:
                low, calm = n, self.now()
                end = max(end, calm + CALM_S + .1)
            elif before - low >= want and self.now() - calm >= CALM_S:
                break
        return before - low
