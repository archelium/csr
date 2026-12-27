"""Build sc_sounds.bin: Kestrel's finished warning sounds, one mixed WAV per cue.

    py -3 tools/build_sounds.py [--src D:\\SC-Extract\\kestrel-sounds]

Sources (Envato, not in the repo): Soft Sci-Fi Alarm Loop 1 by StormwaveAudio, Soft Alarm by Sound-Ideas, voice.mp3,
voice2.mp3, voice3.mp3 and voice4.mp3 with the spoken words. The whoops and 'ready' are made by sc_sound. Needs ffmpeg. Developer tool, not part of the app."""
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
# file and seconds of each spoken line
VOICE = {'power': ('voice.mp3', 2.44, 3.65), 'thrust': ('voice2.mp3', 0, 1.10), 'hull': ('voice.mp3', 5.63, 6.72), 'misl': ('voice2.mp3', 1.53, 2.41),
         'share': ('voice3.mp3', 0, 1.34), 'party': ('voice3.mp3', 1.89, 3.11), 'pull': ('voice.mp3', 0, .70), 'sink': ('voice.mp3', 1.12, 1.98),
         'o2': ('voice4.mp3', 0, 1.06), 'helm': ('voice4.mp3', 1.50, 2.61), 'gear': ('voice4.mp3', 2.97, 3.83), 'shields': ('voice4.mp3', 4.23, 5.30), 'launch': ('voice4.mp3', 5.71, 6.71),
         'arrive': ('voice4.mp3', 9.85, 10.52)}
# loudness of a line in LUFS, -18 for the others. The calm ones are only a question or news
LINE = {'pull': -13, 'sink': -16, 'share': -19.5, 'party': -19.5, 'launch': -19.5, 'arrive': -19.5}
CALM = ('share', 'party', 'launch', 'arrive')


def load(path, a=0.0, b=None, af='anull'):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-af', af, '-ac', '1', '-ar', str(R), '-f', 's16le', '-'], capture_output=True, check=True).stdout
    s = array.array('h', raw)
    return [v / 32768 for v in s[int(a * R):int(b * R) if b else None]]


def edges(s, ms=6):
    n = min(len(s) // 2, R * ms // 1000)
    return [v * min(1, i / n, (len(s) - 1 - i) / n) for i, v in enumerate(s)]


# loudness of a finished cue in LUFS where the parts don't set it
LUFS = {'w_power': -16, 'w_thrust': -16, 'w_hull': -16, 'ready': -21}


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
    say = {k: normal(edges(load(os.path.join(a.src, v[0]), v[1], v[2], 'highshelf=f=4500:g=-4' if k in CALM else 'highshelf=f=5000:g=-2'), 12), LINE.get(k, -18))
           for k, v in VOICE.items()}
    soft, tone = (1, .12, .03), (1, .22, .07)
    chord = normal(room([sum(v) for v in zip(*(note(h, 1.0, .16, .5, soft) for h in (294, 392, 494)))]), -20)
    pair = lambda x, y: normal(room(mix([(0, note(x, .28, .035, .21, soft)), (.2, note(y, .5, .035, .375, soft))], .8)), -20)
    f = lambda n, x, y, ms: edges(load(os.path.join(a.src, n + '.wav'), x, y), ms)
    burst = f('Soft Alarm', 0, .74, 14)                     # a middle pitch, small speakers carry it
    horn = normal(burst + gap(.08) + burst, -15)
    pulses = f('Soft Sci-Fi Alarm Loop 1', 0, 1.62, 20)[:int(1.08 * R)]
    beat = note(784, .1, .01, .06, (1, .2))
    pairs = (beat + gap(.06) + beat + gap(.44)) * 4         # missile lock: an even double beat
    knock = normal(room(mix([(i * .13, note(784, .18, .012, .126, tone)) for i in range(3)], .44), .15), -19.5)
    crit = lambda k: mix([(0, knock), (.66, say[k])], .81 + len(say[k]) / R)
    rise = normal(room(mix([(0, note(392, .9, .12, .5, (1, .1))), (.3, note(587, 1.0, .12, .6, (1, .1))), (.6, note(784, 1.2, .12, .8, (1, .08)))], 1.9)), -21)
    cues = {
        'pull': normal([v / 32768 for v in sc_sound.tones('pull')], -10) + say['pull'],
        'sink': edges(normal(room(note(587, .2, .012, .14, tone), .15), -18)[:int(.24 * R)]) + say['sink'],
        'gear': say['gear'] + gap(.2),
        'misl': normal(pairs, -19)[:int(1.67 * R)] + gap(.08) + say['misl'] + gap(.2),
        'misl2': normal(pairs, -22),
        'c_hull': crit('hull'), 'c_o2': crit('o2'), 'c_helm': crit('helm'),
        'shields': mix([(0, normal(pulses, -18)), (1.12, say['shields'])], 1.27 + len(say['shields']) / R),
        'share': mix([(0, chord), (.95, say['share']), (3.0, chord)], 4.4),
        'party': mix([(0, pair(659, 523)), (.8, say['party'])], 2.1),
        'launch': mix([(0, pair(523, 659)), (.8, say['launch'])], 1.95),
        'arrive': mix([(0, rise), (1.45, say['arrive'])], 2.27),
        'ready': [v / 32768 for v in sc_sound.tones('ready')],
    }
    for k in ('power', 'thrust', 'hull'):
        cues['w_' + k] = horn + gap(.1) + say[k] + gap(.25)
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
