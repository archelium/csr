"""How each server ran while you were on it, from the stream's debug info (once a second).

Stays reads a recording for the Servers page and, live, what Kestrel shows for the server you are on. A stay
ends when the shard changes or nothing came for GAP_S. As a row of the index:
  [shard, start s, seconds, average FPS, lowest FPS, slow %, ping, highest ping, your FPS, graphics %, processor %, [FPS over time]]
Seconds are measured ones. ping and your FPS are medians. graphics and processor: share of the time one of them took
HOLD of a frame or more."""
import re
from collections import Counter, deque

SLOW_FPS = 15
HOLD = .85
GAP_S = 120
MIN_S = 60                  # shorter stays say nothing
POINTS = 60                 # of the line over a stay
STEP_S = 1.0
MAX_STEP_S = 10.0           # a recording in Light detail has a row every 5 s
NOW_S = 60                  # what holds you back is judged over the last minute
SHARD_RE = re.compile(r"^[a-z]+_[a-z]{2}[a-z0-9]*_\d+_\d+$")
D = "game.debug."
_num = lambda v: isinstance(v, (int, float)) and not isinstance(v, bool)


def _median(hist):
    half, seen = sum(hist.values()) / 2, 0
    for v in sorted(hist):
        seen += hist[v]
        if seen >= half:
            return v
    return None


def read(get):
    """One reading out of the stream's flat keys, None without a server. The stream leaves out a zero."""
    shard = get(D + "shard_id")
    if not isinstance(shard, str) or not SHARD_RE.match(shard):
        return None
    fps = get(D + "server.fps")
    if not _num(fps):
        fps = 0.0 if any(_num(get(D + "server." + k)) for k in ("min_frame_time_ms", "max_frame_time_ms", "hitch_count")) else None
    frame, gpu, cpu = get(D + "frame_time_ms"), get(D + "gpu_ms"), get(D + "main_thread_ms")
    hold = None
    if _num(frame) and frame > 0:
        hold = "gpu" if _num(gpu) and gpu >= HOLD * frame else "cpu" if _num(cpu) and cpu >= HOLD * frame else ""
    ping, own = get(D + "network.ping_ms"), get(D + "fps")
    return shard, fps, ping if _num(ping) else None, own if _num(own) else None, hold


class Stay:
    def __init__(self, shard, t):
        self.shard, self.t0, self.last = shard, t, t
        self.secs = self.area = self.slow = 0.0
        self.low = self.high = None
        self.ping, self.own, self.hold, self.held = Counter(), Counter(), Counter(), 0.0
        self.line = []              # [sum, seconds] per minute
        self.recent = deque()

    def add(self, t, dt, fps, ping, own, hold):
        self.last = t
        if fps is not None:
            self.secs += dt
            self.area += fps * dt
            self.slow += dt if fps < SLOW_FPS else 0
            self.low = fps if self.low is None else min(self.low, fps)
            i = int((t - self.t0) // 60)
            while len(self.line) <= i:
                self.line.append([0.0, 0.0])
            self.line[i][0] += fps * dt
            self.line[i][1] += dt
        if ping is not None:
            self.ping[round(ping)] += dt
            self.high = max(self.high or 0, round(ping))
        if own is not None:
            self.own[round(own)] += dt
        if hold is not None:
            self.held += dt
            self.hold[hold] += dt
            self.recent.append((t, hold))
            while self.recent and t - self.recent[0][0] > NOW_S:
                self.recent.popleft()

    def average(self):
        return self.area / self.secs if self.secs else None

    def points(self):
        rows = [b for b in self.line if b[1]]
        n = max(1, -(-len(rows) // POINTS))
        parts = [rows[i:i + n] for i in range(0, len(rows), n)]
        return [round(sum(b[0] for b in p) / sum(b[1] for b in p), 1) for p in parts]

    def row(self):
        pct = lambda a, b: round(100 * a / b) if b else None
        return [self.shard, round(self.t0), round(self.secs), round(self.average(), 1), round(self.low, 1), pct(self.slow, self.secs),
                _median(self.ping), self.high, _median(self.own), pct(self.hold["gpu"], self.held), pct(self.hold["cpu"], self.held), self.points()]

    def now(self):
        """What holds you back right now: "gpu", "cpu" or "". A half of the last minute has to say so."""
        c = Counter(h for _t, h in self.recent)
        top = max(("gpu", "cpu"), key=lambda k: c[k])
        return top if self.recent and c[top] * 2 >= len(self.recent) else ""


class Stays:
    def __init__(self):
        self.rows, self.cur, self._t, self.shards = [], None, None, []

    def step(self, t, get):
        if self._t is not None and 0 <= t - self._t < STEP_S:
            return
        dt = STEP_S if self._t is None or t < self._t else min(t - self._t, MAX_STEP_S)
        self._t = t
        got = read(get)
        if self.cur and (t < self.cur.last or t - self.cur.last > GAP_S or (got and got[0] != self.cur.shard)):
            self._close()
        if not got:
            return
        if self.cur is None:
            self.cur, dt = Stay(got[0], t), STEP_S
            if got[0] not in self.shards:
                self.shards.append(got[0])
        self.cur.add(t, dt, *got[1:])

    def _close(self):
        if self.cur and self.cur.secs >= MIN_S:
            self.rows.append(self.cur.row())
        self.cur = None

    def result(self):
        self._close()
        return self.rows

    def live(self):
        """The server you are on, for Kestrel: {shard, secs, avg, low, slow %, hold, servers}, None off a server."""
        c = self.cur
        if c is None or not c.secs:
            return None
        return {"shard": c.shard, "secs": round(c.last - c.t0), "avg": round(c.average(), 1), "low": round(c.low, 1),
                "slow": round(100 * c.slow / c.secs), "hold": c.now(), "servers": len(self.shards)}
