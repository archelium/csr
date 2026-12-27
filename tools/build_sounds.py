"""Build sc_sounds.bin: Kestrel's finished warning sounds, one mixed WAV per cue.

    py -3 tools/build_sounds.py [--src D:\\SC-Extract\\kestrel-sounds]

Sources (Envato, not in the repo): Sci-Fi Spaceship Interface SFX Pack and Sci-Fi Alarm SFX Pack 1 by StormwaveAudio, voice.mp3,
voice2.mp3 and voice3.mp3 with the spoken words. 'ready' is the pulse sc_sound makes itself, PULL UP and SINK RATE are made on the PC. Needs ffmpeg. Developer tool, not part of the app."""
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
# file and seconds of each spoken line
VOICE = {'power': ('voice.mp3', 2.44, 3.65), 'thrust': ('voice2.mp3', 0, 1.10), 'hull': ('voice.mp3', 5.63, 6.72), 'misl': ('voice2.mp3', 1.53, 2.41),
         'share': ('voice3.mp3', 0, 1.34), 'party': ('voice3.mp3', 1.89, 3.11)}


def load(path, a=0.0, b=None, af='anull'):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-af', af, '-ac', '1', '-ar', str(R), '-f', 's16le', '-'], capture_output=True, check=True).stdout
    s = array.array('h', raw)
    return [v / 32768 for v in s[int(a * R):int(b * R) if b else None]]


def edges(s, ms=6):
    n = min(len(s) // 2, R * ms // 1000)
    return [v * min(1, i / n, (len(s) - 1 - i) / n) for i, v in enumerate(s)]


# loudness of the finished cues in LUFS: act now, look, gentle. 'ready' stays as sc_sound makes it (-21)
LUFS = {'misl': -18, 'w_power': -18, 'w_thrust': -18, 'w_hull': -18, 'alarm': -18}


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


def note(hz, sec, rise=.05, fall=.18, parts=(1, .28, .08)):
    """a soft tone with overtones"""
    n = int(R * sec)
    return [min(1, i / (rise * R), (n - 1 - i) / (fall * R)) ** 1.5 * .5 * sum(a * math.sin(2 * math.pi * hz * (k + 1) * i / R)
            for k, a in enumerate(parts)) for i in range(n)]


def room(s, wet=.22):
    """a little space behind a soft tone"""
    o = s + gap(.35)
    for d, g in ((.061, wet), (.097, wet * .7), (.151, wet * .45), (.223, wet * .28)):
        k = int(d * R)
        for i, x in enumerate(s):
            o[i + k] += x * g
    return o


def mix(parts, sec):
    """[(start, samples)] laid over each other"""
    o = gap(sec)
    for t, p in parts:
        i = int(t * R)
        for k, x in enumerate(p[:len(o) - i]):
            o[i + k] += x
    return o


def gap(sec):
    return [0.0] * int(sec * R)


def main():
    ap = argparse.ArgumentParser(); ap.add_argument('--src', default=r'D:\SC-Extract\kestrel-sounds'); a = ap.parse_args()
    f = lambda n, x=0.0, y=None: edges(load(os.path.join(a.src, n + '.wav'), x, y))
    calm = ('share', 'party')           # softer voice for what is only a question
    say = {k: normal(edges(load(os.path.join(a.src, v[0]), v[1], v[2], 'highshelf=f=4500:g=-4'), 12), -19.5) if k in calm else
           normal(edges(load(os.path.join(a.src, v[0]), v[1], v[2])), -18) for k, v in VOICE.items()}
    chord = normal(room([sum(v) for v in zip(*(note(h, 1.0, .16, .5, (1, .1, .02)) for h in (294, 440, 587)))]), -20)
    fall = normal(room(mix([(0, note(659, .28, .035, .21, (1, .12, .03))), (.2, note(523, .5, .035, .375, (1, .12, .03)))], .8)), -20)
    # two low pulses: the soft alarm an octave down and without its highs, as it came it was too sharp to repeat
    horn = normal(edges(load(os.path.join(a.src, 'Soft Sci-Fi Alarm Loop 1.wav'), 0, 1.68,
                             'aresample=44100,asetrate=44100*0.5,aresample=44100,lowpass=f=1300,lowpass=f=1300'), 25), -20)
    # pips closing in, as on a radar warning receiver
    pips = normal([v for d in (.26, .22, .18, .14, .10, .07, .05, .04, .03, .03) for v in note(988, .09, .008, .05, (1, .2)) + gap(d)], -19)
    cues = {
        'misl': pips + gap(.08) + say['misl'] + gap(.2),
        'alarm': f(UI + 'Critical Warning Loop 1', 0, 1.5),
        'share': mix([(0, chord), (.95, say['share']), (3.0, chord)], 4.4),
        'party': mix([(0, fall), (.8, say['party'])], 2.1),
        'launch': fall,
        'ready': [v / 32768 for v in sc_sound.tones('ready')],
    }
    for k in ('power', 'thrust', 'hull'):
        cues['w_' + k] = horn + gap(.12) + say[k] + gap(.3)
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
