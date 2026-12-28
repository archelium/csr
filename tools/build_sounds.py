"""Build sc_sounds.bin: Kestrel's finished warning sounds, one mixed WAV per cue.

    py -3 tools/build_sounds.py [--src D:\\SC-Extract\\kestrel-sounds]

Sources (Envato, not in the repo): Soft Sci-Fi Alarm Loop 1 by StormwaveAudio, Soft Alarm by Sound-Ideas, voice.mp3,
voice2.mp3, voice3.mp3, voice4.mp3 and voice5.mp3 with the spoken words. The other tones are made here. Needs ffmpeg. Developer tool, not part of the app."""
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
         'arrive': ('voice4.mp3', 9.85, 10.52), 'h100': ('voice5.mp3', 0, 1.02), 'h50': ('voice5.mp3', 1.50, 2.20), 'h30': ('voice5.mp3', 2.55, 3.30),
         'h20': ('voice5.mp3', 3.68, 4.40), 'h10': ('voice5.mp3', 4.77, 5.33)}
# the voice without its hiss, and evened out: as it came every S and K was sharp
WARM = ('deesser=i=0.6:m=0.6:f=0.4,equalizer=f=2800:t=o:w=1.2:g=-4,highshelf=f=4000:g=-8,lowpass=f=7000,'
        'acompressor=threshold=-26dB:ratio=3:attack=4:release=90')
# three levels, in LUFS as a small speaker plays it (nothing below 350 Hz): act now, look, for information
SMALL = 'highpass=f=350:p=2,'
NOW, LOOK, INFO = -16.5, -20, -22.5
LEVEL = {'pull': NOW, 'w_power': NOW, 'w_thrust': NOW, 'w_hull': NOW, 'misl': LOOK, 'misl2': -25, 'c_hull': LOOK, 'c_o2': LOOK, 'c_helm': LOOK,
         'shields': LOOK, 'sink': LOOK, 'gear': LOOK, 'ready': INFO, 'arrive': INFO, 'share': INFO, 'party': INFO, 'launch': INFO,
         'h100': LOOK, 'h50': LOOK, 'h30': LOOK, 'h20': LOOK, 'h10': LOOK, 'order': INFO, 'find': INFO}


def load(path, a=0.0, b=None, af='anull'):
    raw = subprocess.run(['ffmpeg', '-v', 'error', '-i', path, '-af', af, '-ac', '1', '-ar', str(R), '-f', 's16le', '-'], capture_output=True, check=True).stdout
    s = array.array('h', raw)
    return [v / 32768 for v in s[int(a * R):int(b * R) if b else None]]


def edges(s, ms=6):
    n = min(len(s) // 2, R * ms // 1000)
    return [v * min(1, i / n, (len(s) - 1 - i) / n) for i, v in enumerate(s)]


def pcm(s):
    return array.array('h', (int(max(-1, min(1, v)) * 32000) for v in s))


def lufs(s, af=''):
    """integrated loudness, the cue repeated to 6 s"""
    a = pcm(s)
    r = subprocess.run(['ffmpeg', '-hide_banner', '-i', '-', '-af', af + 'ebur128', '-f', 'null', '-'], capture_output=True,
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


def level(s, target):
    """a finished cue at its level, by gain alone: limiting would make it sharp again"""
    k = min(10 ** ((target - lufs(s, SMALL)) / 20), .97 / max(map(abs, s)))
    return [v * k for v in s]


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
    say = {k: normal(edges(load(os.path.join(a.src, v[0]), v[1], v[2], WARM), 25), -20) for k, v in VOICE.items()}
    soft, pure = (1, .12, .03), (1, .08, .01)
    chord = normal(room([sum(v) for v in zip(*(note(h, 1.0, .16, .5, soft) for h in (294, 392, 494)))]), -20)
    pair = lambda x, y: normal(room(mix([(0, note(x, .28, .035, .21, soft)), (.2, note(y, .5, .035, .375, soft))], .8)), -20)
    f = lambda n, x, y, ms: edges(load(os.path.join(a.src, n + '.wav'), x, y), ms)
    burst = f('Soft Alarm', 0, .74, 14)                     # a middle pitch, small speakers carry it
    horn = normal(burst + gap(.08) + burst, -19)
    pulses = f('Soft Sci-Fi Alarm Loop 1', 0, 1.62, 20)[:int(1.08 * R)]
    # a slow start and a long fade, nearly pure tones
    swell = lambda hz, sec, up: normal(room([sum(v) for v in zip(*(note(h, sec, up, sec - up - .02, pure) for h in hz))], .2), -22)
    beat = swell((370,), .6, .14)
    muted = normal(edges(load(os.path.join(a.src, 'Soft Alarm.wav'), 0, .74, 'lowpass=f=1100,lowpass=f=1100'), 45), -22)
    after = lambda t, k, at: mix([(0, t), (at, say[k])], max(len(t) / R, at + len(say[k]) / R) + .1)
    whoop = [math.sin(math.pi * i / (.42 * R)) ** 1.2 * (math.sin(p) + .08 * math.sin(2 * p))
             for i in range(int(.42 * R)) for p in [2 * math.pi * (330 * i / R + 370 * i * i / R / R / .84)]]
    rise = normal(room(mix([(0, note(392, .9, .12, .5, (1, .1))), (.3, note(587, 1.0, .12, .6, (1, .1))), (.6, note(784, 1.2, .12, .8, (1, .08)))], 1.9)), -21)
    cues = {
        'pull': normal(whoop + gap(.03) + whoop, -20) + say['pull'],
        'sink': after(swell((330,), .6, .12), 'sink', .45),
        'gear': say['gear'] + gap(.2),
        'misl': mix([(0, beat), (1.1, beat), (1.9, say['misl'])], 2.9),
        'misl2': mix([(0, beat), (1.1, beat), (2.2, beat)], 3.2),
        'c_hull': after(muted, 'hull', .75), 'c_o2': after(muted, 'o2', .75), 'c_helm': after(muted, 'helm', .75),
        'shields': mix([(0, normal(pulses, -20)), (1.12, say['shields'])], 1.27 + len(say['shields']) / R),
        'share': mix([(0, chord), (.95, say['share']), (3.0, chord)], 4.4),
        'party': mix([(0, pair(659, 523)), (.8, say['party'])], 2.1),
        'launch': mix([(0, pair(523, 659)), (.8, say['launch'])], 1.95),
        'arrive': mix([(0, rise), (1.45, say['arrive'])], 2.27),
        'ready': swell((392, 587), 1.5, .45),
    }
    cues.update((k, say[k]) for k in ('h100', 'h50', 'h30', 'h20', 'h10'))
    cues.update((k, [v / 32768 for v in sc_sound.tones(k)]) for k in ('order', 'find'))
    for k in ('power', 'thrust', 'hull'):
        cues['w_' + k] = horn + gap(.1) + say[k] + gap(.25)
    idx, body = {}, b''
    for k, s in cues.items():
        s = level(s, LEVEL[k])
        w = zlib.compress(sc_sound.wav(pcm(s)), 9)
        idx[k] = [len(body), len(w), round(len(s) / R, 2)]; body += w
        print('%-9s %.2f s  %d KB  %.1f LUFS  small speaker %.1f  peak %.2f' % (k, len(s) / R, len(w) // 1024, lufs(s), lufs(s, SMALL), max(map(abs, s))))
    head = json.dumps(idx, separators=(',', ':')).encode()
    with open(os.path.join(HERE, sc_sound.PACK), 'wb') as fh:
        fh.write(b'CSRS' + len(head).to_bytes(4, 'little') + head + body)
    print(os.path.getsize(os.path.join(HERE, sc_sound.PACK)) // 1024, 'KB')


if __name__ == '__main__':
    main()
