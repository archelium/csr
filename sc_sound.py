"""Warning sounds for Kestrel: finished WAVs from sc_sounds.bin (tools/build_sounds.py), written to CSR's folder. The tablet
fetches them, or CSR plays them on the PC."""
import array
import io
import json
import math
import os
import sys
import threading
import time
import wave
import zlib

RATE = 22050
PACK = "sc_sounds.bin"
MADE = ("rk_read", "rk_scroll", "rk_all", "joined")     # made here, the others come from the pack. rk_: while ranks are read off mobiGlas
CUES = ("pull", "sink", "gear", "misl", "misl2", "c_hull", "c_o2", "c_helm", "shields", "ready", "arrive", "share", "party", "launch", "w_power",
        "w_thrust", "w_hull", "h100", "h50", "h30", "h20", "h10", "order", "find") + MADE
VERSION = "12"               # new sounds need a new number, the files are kept
PLAY_GAP_S = 0.25           # one cue per 0.25 s, whatever a page sends
LEAD_S = 6.0                # two Kestrels open: the one that played last goes on, the other is heard after so long without it
_LOCK = threading.Lock()
_PLAY_LOCK = threading.Lock()
_LAST = [-1e9]
_LEAD = [None, -1e9]         # the page that plays, and when it last did


def tone(f0, f1, secs, vol=0.8):
    """A sweep from f0 to f1 Hz with a little second harmonic and soft ends."""
    n, out, ph = int(RATE * secs), array.array("h"), 0.0
    edge = max(1, int(RATE * 0.008))
    for i in range(n):
        ph += 2 * math.pi * (f0 + (f1 - f0) * i / n) / RATE
        env = min(1.0, i / edge, (n - i) / edge)
        out.append(int(32767 * vol * env * (0.8 * math.sin(ph) + 0.2 * math.sin(2 * ph))))
    return out


def swell(freqs, secs, vol=0.3):
    """Soft notes together, fading in and out like a breath."""
    n = int(RATE * secs)
    return array.array("h", (int(32767 * vol * math.sin(math.pi * i / n) ** 2
                                 * sum(math.sin(2 * math.pi * f * i / RATE) for f in freqs) / len(freqs))
                             for i in range(n)))


def bell(notes, vol=0.4):
    """Soft notes that fade out: [(Hz, starts at, seconds)]."""
    out = [0.0] * int(RATE * max(at + secs for _, at, secs in notes))
    for f, at, secs in notes:
        for i in range(int(RATE * secs)):
            t = i / RATE
            env = t / 0.09 if t < 0.09 else 200 ** (-(t - 0.09) / (secs - 0.09))
            out[int(RATE * at) + i] += vol * env * math.sin(2 * math.pi * f * t)
    return array.array("h", (int(32767 * max(-1.0, min(1.0, v))) for v in out))


def quiet(secs):
    return array.array("h", bytes(2 * int(RATE * secs)))


def tones(cue):
    """The part of a cue made without a voice."""
    if cue == "pull":
        whoop = tone(330, 700, 0.42) + quiet(0.03)
        return whoop + whoop
    if cue == "sink":
        return tone(700, 700, 0.12, 0.55) + quiet(0.06)
    if cue in ("misl", "misl2"):
        return (tone(1900, 1900, 0.07, 0.6) + quiet(0.05)) * 5
    if cue == "share":      # without the pack: the soft chord, again after 3 s
        return swell((294, 440, 587), 1.0, 0.45) + quiet(2.0) + swell((294, 440, 587), 1.0, 0.45)
    if cue == "order":      # the squad: two notes up for an order, one low pair for a find
        return bell(((392, 0, 0.55), (523, 0.26, 0.8)))
    if cue == "rk_read":    # ranks: one soft note, a low pair for "scroll down", two rising ones when all are read
        return bell(((392, 0, 0.6),), 0.3)
    if cue == "rk_scroll":
        return bell(((262, 0, 0.8), (220, 0.3, 1.0)), 0.36)
    if cue == "rk_all":
        return bell(((392, 0, 0.8), (523, 0.35, 1.2)), 0.32)
    if cue == "joined":     # somebody new in the party: three soft notes up
        return bell(((330, 0, 0.7), (392, 0.24, 0.7), (494, 0.48, 1.1)), 0.28)
    if cue == "find":
        return bell(((440, 0, 0.7), (330, 0.02, 0.7)), 0.3)
    if cue in ("launch", "arrive"):
        return swell((523,), 0.3, 0.45) + swell((659,), 0.5, 0.45)
    if cue == "party":
        return swell((659,), 0.3, 0.45) + swell((523,), 0.5, 0.45)
    if cue[1:].isdigit():   # the height on landing: a soft note, lower with every mark
        return swell(({"h100": 587, "h50": 523, "h30": 440, "h20": 392, "h10": 330}[cue],), 0.5, 0.45)
    if cue == "ready":      # a slow chord, repeats every 3.2 s
        return swell((392, 587), 1.5)
    return (tone(980, 980, 0.18, 0.7) + tone(660, 660, 0.24, 0.7) + quiet(0.06)) * 2


def wav(samples):
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(samples.tobytes())
    return b.getvalue()


def _packed(cue):
    """A cue's finished WAV from the pack, None when the pack is missing."""
    p = os.path.join(getattr(sys, "_MEIPASS", os.path.dirname(os.path.abspath(__file__))), PACK)
    try:
        with open(p, "rb") as fh:
            if fh.read(4) != b"CSRS":
                return None
            n = int.from_bytes(fh.read(4), "little")
            at = json.loads(fh.read(n)).get(cue)
            if not at:
                return None
            fh.seek(8 + n + at[0])
            return zlib.decompress(fh.read(at[1]))
    except (OSError, ValueError, zlib.error):
        return None


def cue_file(cue, folder):
    """Path of a cue's WAV, written on the first call. None for an unknown cue. Without the pack plain tones, tried again next time."""
    if cue not in CUES:
        return None
    with _LOCK:
        d = os.path.join(folder, "sounds")
        path = os.path.join(d, "%s-%s.wav" % (cue, VERSION))
        if os.path.exists(path):
            return path
        os.makedirs(d, exist_ok=True)
        blob = wav(tones(cue)) if cue in MADE else _packed(cue)
        if blob is None:
            blob, path = wav(tones(cue)), os.path.join(d, "%s-tone.wav" % cue)
        tmp = path + ".part"
        with open(tmp, "wb") as fh:
            fh.write(blob)
        os.replace(tmp, path)
        return path


def volume_file(cue, folder, vol):
    """The cue at vol percent for playing on the PC, winsound has no volume. One file per cue, for the last volume."""
    src = cue_file(cue, folder)
    if vol >= 100:
        return src
    path = os.path.join(folder, "sounds", "%s-pc.wav" % cue)
    with _LOCK:
        if _PC_VOL.get(cue) != (vol, src) or not os.path.exists(path):
            with wave.open(src, "rb") as w:
                a = array.array("h", w.readframes(w.getnframes()))
            k = (vol / 100) ** 2        # the same curve as on the page
            with open(path + ".part", "wb") as fh:
                fh.write(wav(array.array("h", (int(v * k) for v in a))))
            os.replace(path + ".part", path)
            _PC_VOL[cue] = (vol, src)
    return path


_PC_VOL = {}


def cue_bytes(cue, folder):
    try:
        path = cue_file(cue, folder)
        if path is None:
            return None
        with open(path, "rb") as fh:
            return fh.read()
    except OSError:
        return None


def play(body, folder):
    """Play a cue on the PC: {"cue": name, "vol": 10-100}, "stop" ends the one playing. {"ok", "status", "secs"}.
    by: the page that asks. Several Kestrels see the same and would all ask, only one of them is heard."""
    cue = body.get("cue") if isinstance(body, dict) else None
    if cue != "stop" and cue not in CUES:
        return {"ok": False, "status": "NOT_ALLOWED"}
    try:
        import winsound
    except ImportError:
        return {"ok": False, "status": "NO_SOUND"}
    with _PLAY_LOCK:
        by, now = body.get("by"), time.monotonic()
        if isinstance(by, str):
            if by != _LEAD[0] and now - _LEAD[1] < LEAD_S:
                return {"ok": True, "status": "OTHER"}
            _LEAD[:] = by, now
        try:
            if cue == "stop":
                winsound.PlaySound(None, 0)
                return {"ok": True, "status": "OK"}
            if now - _LAST[0] < PLAY_GAP_S:
                return {"ok": False, "status": "RATE_LIMITED"}
            _LAST[0] = now
            vol = body.get("vol")
            vol = max(10, min(100, vol)) if isinstance(vol, int) and not isinstance(vol, bool) else 100
            winsound.PlaySound(None, 0)     # the file may be playing, Windows keeps it open
            path = volume_file(cue, folder, vol)
            with wave.open(path, "rb") as w:
                secs = round(w.getnframes() / w.getframerate(), 2)
            winsound.PlaySound(path, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
        except (RuntimeError, OSError):
            return {"ok": False, "status": "NO_SOUND"}
    return {"ok": True, "status": "OK", "secs": secs}
