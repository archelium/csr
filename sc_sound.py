"""Warning sounds for Kestrel. The tones are made here, the words are spoken once by the PC's own Windows voice and
kept as WAV files in CSR's folder. The tablet fetches the files, or CSR plays them on the PC."""
import array
import io
import math
import os
import subprocess
import threading
import time
import wave

RATE = 22050
WORDS = {"pull": "Pull up!", "sink": "Sink rate."}
CUES = ("pull", "sink", "misl", "alarm", "ready")
VERSION = "1"               # new sounds need a new number, the files are kept
PLAY_GAP_S = 0.25           # one cue per 0.25 s, whatever a page sends
_LOCK = threading.Lock()
_PLAY_LOCK = threading.Lock()
_LAST = [-1e9]


def tone(f0, f1, secs, vol=0.8):
    """A sweep from f0 to f1 Hz with a little second harmonic and soft ends."""
    n, out, ph = int(RATE * secs), array.array("h"), 0.0
    edge = max(1, int(RATE * 0.008))
    for i in range(n):
        ph += 2 * math.pi * (f0 + (f1 - f0) * i / n) / RATE
        env = min(1.0, i / edge, (n - i) / edge)
        out.append(int(32767 * vol * env * (0.8 * math.sin(ph) + 0.2 * math.sin(2 * ph))))
    return out


def bell(freq, secs, vol=0.5):
    """A struck note that rings out."""
    n = int(RATE * secs)
    return array.array("h", (int(32767 * vol * min(1.0, i / 90) * math.exp(-5.0 * i / n) * (1 - i / n)
                                 * (0.75 * math.sin(2 * math.pi * freq * i / RATE)
                                    + 0.25 * math.sin(4 * math.pi * freq * i / RATE))) for i in range(n)))


def mix(*parts):
    """Overlay samples, each (start in seconds, samples)."""
    n = max(int(RATE * at) + len(a) for at, a in parts)
    out = [0] * n
    for at, a in parts:
        o = int(RATE * at)
        for i, v in enumerate(a):
            out[o + i] += v
    return array.array("h", (max(-32767, min(32767, v)) for v in out))


def quiet(secs):
    return array.array("h", bytes(2 * int(RATE * secs)))


def tones(cue):
    """The part of a cue made without a voice."""
    if cue == "pull":
        whoop = tone(450, 1500, 0.32) + quiet(0.05)
        return whoop + whoop
    if cue == "sink":
        return tone(700, 700, 0.12, 0.55) + quiet(0.06)
    if cue == "misl":
        return (tone(1900, 1900, 0.07, 0.6) + quiet(0.05)) * 5
    if cue == "ready":      # G5 C6 E6 rising
        return mix((0, bell(784, 0.7)), (0.13, bell(1047, 0.7)), (0.26, bell(1319, 1.0)))
    return (tone(980, 980, 0.18, 0.7) + tone(660, 660, 0.24, 0.7) + quiet(0.06)) * 2


def wav(samples):
    b = io.BytesIO()
    with wave.open(b, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(RATE)
        w.writeframes(samples.tobytes())
    return b.getvalue()


def speak(text, path):
    """Samples of the words in the Windows voice, None when there is no voice. text is one of WORDS."""
    if os.name != "nt":
        return None
    script = ("Add-Type -AssemblyName System.Speech;$s=New-Object System.Speech.Synthesis.SpeechSynthesizer;"
              "$f=New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(%d,"
              "[System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen,[System.Speech.AudioFormat.AudioChannel]::Mono);"
              "$s.Rate=0;$s.Volume=100;$s.SetOutputToWaveFile($env:CSR_WAV,$f);$s.Speak($env:CSR_SAY);$s.Dispose()" % RATE)
    try:
        subprocess.run(["powershell", "-NoProfile", "-NonInteractive", "-Command", script], timeout=20, check=True,
                       env=dict(os.environ, CSR_WAV=path, CSR_SAY=text), stdout=subprocess.DEVNULL,
                       stderr=subprocess.DEVNULL, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
        with wave.open(path, "rb") as w:
            if w.getframerate() != RATE or w.getnchannels() != 1 or w.getsampwidth() != 2:
                return None
            a = array.array("h", w.readframes(w.getnframes()))
    except (OSError, subprocess.SubprocessError, wave.Error, EOFError):
        return None
    finally:
        try:
            os.remove(path)
        except OSError:
            pass
    loud = [i for i, v in enumerate(a) if abs(v) > 500]
    if not loud:
        return None
    a = a[max(0, loud[0] - 200):loud[-1] + 400]
    k = 32000 / max(1, max(abs(v) for v in a))
    return array.array("h", (int(v * k) for v in a))


def cue_file(cue, folder, say=speak):
    """Path of a cue's WAV, made on the first call. None for an unknown cue. Without a voice the tones are used and
    not kept, the voice gets another try after a restart."""
    if cue not in CUES:
        return None
    with _LOCK:
        d = os.path.join(folder, "sounds")
        path = os.path.join(d, "%s-%s.wav" % (cue, VERSION))
        plain = os.path.join(d, "%s-tone.wav" % cue)
        if os.path.exists(path):
            return path
        if cue in _NO_VOICE and os.path.exists(plain):
            return plain
        os.makedirs(d, exist_ok=True)
        body = tones(cue)
        if cue in WORDS:
            words = say(WORDS[cue], os.path.join(d, cue + "-voice.tmp"))
            if words is None:
                _NO_VOICE.add(cue)
                path = plain
            else:
                body = body + words + quiet(0.05)
        tmp = path + ".part"
        with open(tmp, "wb") as fh:
            fh.write(wav(body))
        os.replace(tmp, path)
        return path


_NO_VOICE = set()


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
    """Play a cue on the PC: {"cue": name}, "stop" ends the one playing. {"ok", "status"}."""
    cue = body.get("cue") if isinstance(body, dict) else None
    if cue != "stop" and cue not in CUES:
        return {"ok": False, "status": "NOT_ALLOWED"}
    try:
        import winsound
    except ImportError:
        return {"ok": False, "status": "NO_SOUND"}
    with _PLAY_LOCK:
        try:
            if cue == "stop":
                winsound.PlaySound(None, 0)
                return {"ok": True, "status": "OK"}
            now = time.monotonic()
            if now - _LAST[0] < PLAY_GAP_S:
                return {"ok": False, "status": "RATE_LIMITED"}
            _LAST[0] = now
            winsound.PlaySound(cue_file(cue, folder), winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
        except (RuntimeError, OSError):
            return {"ok": False, "status": "NO_SOUND"}
    return {"ok": True, "status": "OK"}
