"""Build sc_sounds.bin: Kestrel's finished warning sounds, one mixed WAV per cue.

    py -3 tools/build_sounds.py [--src D:\\SC-Extract\\kestrel-sounds]

Sources (Envato, not in the repo): Sci-Fi Spaceship Interface SFX Pack and Sci-Fi Alarm SFX Pack 1 by StormwaveAudio, voice.mp3
with the spoken words. 'ready' is the pulse sc_sound makes itself. Needs ffmpeg. Developer tool, not part of the app."""
import argparse
import array
import json
import math
import os
import re
import subprocess
import sys
import zlib

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import sc_sound  # noqa: E402

R = sc_sound.RATE
UI = 'Sci-Fi Spaceship Interface '
# seconds in voice.mp3
VOICE = {'pull': (0, .70), 'sink': (1.15, 1.98), 'power': (2.44, 3.65), 'thrust': (4.10, 5.11), 'hull': (5.63, 6.72), 'misl': (7.14, 8.51)}


def load(path, a=0.0, b=None):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-ac', '1', '-ar', str(R), '-f', 's16le', '-'], capture_output=True, check=True).stdout
    s = array.array('h', raw)
    return [v / 32768 for v in s[int(a * R):int(b * R) if b else None]]


def level(s, db):
    """scale to a loudness: RMS of the loud half of 20 ms blocks, peaks held under -1 dB by a soft knee"""
    n = R // 50
    e = sorted((sum(v * v for v in s[i:i + n]) / n for i in range(0, max(1, len(s) - n), n)), reverse=True)
    e = e[:max(1, len(e) // 2)]
    k = 10 ** (db / 20) / max(1e-6, math.sqrt(sum(e) / len(e)))
    return [math.tanh(v * k / .89) * .89 for v in s]


def edges(s, ms=6):
    n = min(len(s) // 2, R * ms // 1000)
    return [v * min(1, i / n, (len(s) - 1 - i) / n) for i, v in enumerate(s)]


# loudness of the finished cues in LUFS: act now, look, gentle. 'ready' stays as sc_sound makes it (-21)
LUFS = {'pull': -16, 'misl': -16, 'w_power': -16, 'w_thrust': -16, 'w_hull': -16, 'alarm': -18, 'sink': -18, 'share': -21}


def pcm(s):
    return array.array('h', (int(max(-1, min(1, v)) * 32000) for v in s))


def lufs(s):
    """integrated loudness, the cue repeated to 6 s"""
    a = pcm(s)
    r = subprocess.run(['ffmpeg', '-hide_banner', '-i', '-', '-af', 'ebur128', '-f', 'null', '-'], capture_output=True,
                       input=sc_sound.wav(a * max(1, 6 * R // len(a))))
    return float(re.findall(r'I:\s+(-?[\d.]+) LUFS', r.stderr.decode('utf-8', 'replace'))[-1])


def normal(s, target):
    for _ in range(4):
        d = target - lufs(s)
        if abs(d) < .15:
            break
        k = 10 ** (d / 20)
        s = [math.tanh(v * k / .92) * .92 if abs(v * k) > .6 else v * k for v in s]
    return s


def gap(sec):
    return [0.0] * int(sec * R)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--src', default=r'D:\SC-Extract\kestrel-sounds'); a = ap.parse_args()
    f = lambda n, x=0.0, y=None: edges(load(os.path.join(a.src, n + '.wav'), x, y))
    say = {k: level(edges(load(os.path.join(a.src, 'voice.mp3'), *v)), -13) for k, v in VOICE.items()}
    burst = level(f(UI + 'Collision Warning Loop 2', .04, .40), -14)
    klaxon = level(f('Strong Sci-Fi Alarm Loop 1', 0, 1.71), -13)
    cues = {
        'pull': burst + gap(.07) + burst + gap(.05) + say['pull'],
        'sink': level(f(UI + 'Panel Warning 1', .25, .51), -19) + gap(.05) + level(say['sink'], -15),
        'misl': level(f(UI + 'Missile Incoming Warning 1', 0, 1.27), -15) + gap(.03) + say['misl'],
        'alarm': level(f(UI + 'Critical Warning Loop 1', 0, 1.5), -17),
        'share': level(f(UI + 'Digital Notification 1', 0, .30), -21) + gap(.06) + level(f(UI + 'Digital Notification 1', 0, .30), -19),
        'ready': [v / 32768 for v in sc_sound.tones('ready')],
    }
    for k in ('power', 'thrust', 'hull'):
        cues['w_' + k] = klaxon + gap(.02) + say[k] + gap(.12)
    idx, body = {}, b''
    for k, s in cues.items():
        if k in LUFS:
            s = normal(s, LUFS[k])
        w = zlib.compress(sc_sound.wav(pcm(s)), 9)
        idx[k] = [len(body), len(w), round(len(s) / R, 2)]; body += w
        print('%-9s %.2f s  %d KB  %.1f LUFS  peak %.2f' % (k, len(s) / R, len(w) // 1024, lufs(s), max(map(abs, s))))
    head = json.dumps(idx, separators=(',', ':')).encode()
    with open(os.path.join(HERE, sc_sound.PACK), 'wb') as fh:
        fh.write(b'CSRS' + len(head).to_bytes(4, 'little') + head + body)
    print(os.path.getsize(os.path.join(HERE, sc_sound.PACK)) // 1024, 'KB')


if __name__ == '__main__':
    main()
