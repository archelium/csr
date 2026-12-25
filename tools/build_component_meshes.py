"""Build sc_components.json and sc_component_meshes.bin for Kestrel's Master Warning.

    py -3 tools/build_component_meshes.py [--extract D:\\SC-Extract\\Data] [--records D:\\SC-Extract\\dcb\\...\\entities]
                                          [--jobs 5] [--tris 5000] [--work DIR] [--only CLASS,...]

Per class in tools/ship_models.json: the stock power plants, shield generators, coolers, radar, life support and main
thrusters from its loadout record, placed at the helper nodes of the exterior model, in the hologram's axes and centred
like sc_ship_meshes.bin (x right, y up, z to the nose, metres). Also the pilot seat, for the directions.
sc_components.json: {"ships": {class: {"s": pilot seat, GROUP: {"m": mesh name, "at": [[x, y, z, 9 rotation numbers?], ...]}}}}
Models and results are cached in --work. Below-normal priority, stops while StarCitizen.exe runs. Developer tool."""
import argparse
import base64
import concurrent.futures as cf
import glob
import hashlib
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [HERE, os.path.join(HERE, 'tools')]
import build_ship_meshes as B  # noqa: E402
import sc_slate_meshes  # noqa: E402

GROUPS = {'PowerPlant': 'powerplants', 'Shield': 'shield_generators', 'Cooler': 'coolers', 'Radar': 'sensors',
          'LifeSupportGenerator': 'life_support', 'LifeSupportSystem': 'life_support', 'MainThruster': 'engines'}
CONVERTER = r'C:\Users\antho\Tools\sc-models\cgf-converter.exe'


def convert(cga, extract, out):
    os.makedirs(out, exist_ok=True)
    subprocess.run([CONVERTER, os.path.join(extract, cga), '-objectdir', extract, '-gltf', '-notex', '-outdir', out,
                    '-loglevel', 'error'], capture_output=True, timeout=900,
                   creationflags=B.BELOW_NORMAL if os.name == 'nt' else 0)
    g = os.path.join(out, os.path.splitext(os.path.basename(cga))[0] + '.gltf')
    return g if os.path.exists(g) else None


def items(records):
    """{guid or class name, lower case: (group, model path, class)} of every ship item that can fail"""
    out = {}
    for d in ('powerplant', 'shieldgenerator', 'cooler', 'radar', 'lifesupport', 'thrusters'):
        for f in glob.glob(os.path.join(records, 'scitem', 'ships', d, '**', '*.xml'), recursive=True):
            s = open(f, encoding='utf-8', errors='replace').read()
            t = re.search(r'<AttachDef[^>]*\bType="([A-Za-z]+)"', s)
            if not t or t.group(1) not in GROUPS:
                continue
            m = re.search(r'path="([^"]+\.cg[af])"', s, re.I)
            r = re.search(r'__ref="([0-9a-f-]{36})"', s[:3000])
            v = (GROUPS[t.group(1)], m and m.group(1).replace('\\', '/'))
            out[os.path.splitext(os.path.basename(f))[0].lower()] = v
            if r:
                out[r.group(1)] = v
    return out


def loadout(records, cls, IT):
    """[(port, group, model)] of the ship's stock components"""
    for d in ('spaceships', 'groundvehicles'):
        f = os.path.join(records, d, cls.lower() + '.xml')
        if os.path.exists(f):
            break
    else:
        return []
    out = []
    for m in re.finditer(r'<SItemPortLoadoutEntryParams\b([^>]*)>', open(f, encoding='utf-8', errors='replace').read()):
        a = dict(re.findall(r'(\w+)="([^"]*)"', m.group(1)))
        v = IT.get(a.get('entityClassReference', '').lower()) or IT.get(a.get('entityClassName', '').lower())
        if v:
            out.append((a.get('itemPortName', '').lower(), v[0], v[1]))
    return out


def box_of(pts):
    lo = [1e9] * 3; hi = [-1e9] * 3
    for p in pts:
        for i in range(3):
            if p[i] < lo[i]: lo[i] = p[i]
            if p[i] > hi[i]: hi[i] = p[i]
    return [(lo[i] + hi[i]) / 2 for i in range(3)], [hi[i] - lo[i] for i in range(3)]


def ship_nodes(job):
    """helper nodes of one exterior model, in glTF space, with the model's centre"""
    spec, extract, cache = job
    if os.path.exists(cache):
        return
    if B.game_running():
        raise SystemExit('StarCitizen.exe is running.')
    tmp = tempfile.mkdtemp(prefix='csr-comp-')
    try:
        g = convert(spec if isinstance(spec, str) else spec['main'], extract, os.path.join(tmp, 'm'))
        if not g:
            return
        G = B.Gltf(g)
        if isinstance(spec, str):
            tris = G.tris()
        else:
            conv, parts = {}, spec['parts']
            for n, p in enumerate(parts):
                if p[2] not in conv:
                    q = convert(p[2], extract, os.path.join(tmp, 'p%d' % n)); conv[p[2]] = q and B.Gltf(q)
            tris = B.assemble(G, parts, [conv[p[2]] for p in parts])[0]
        c, dim = box_of(p for t in tris for p in t)
        nodes = {n: [[round(x, 4) for x in r] for r in G.W(i)[:3]] for n, i in G.names.items() if n and 'mesh' not in G.N[i]}
        json.dump({'c': c, 'dim': dim, 'nodes': nodes}, open(cache + '.tmp', 'w')); os.replace(cache + '.tmp', cache)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def component(job):
    cga, extract, cache, tris = job
    if os.path.exists(cache):
        return
    if B.game_running():
        raise SystemExit('StarCitizen.exe is running.')
    tmp = tempfile.mkdtemp(prefix='csr-comp-')
    try:
        g = convert(cga, extract, tmp)
        t = B.Gltf(g).tris() if g else []
        if len(t) < 20:
            return
        mid, dim = box_of(p for x in t for p in x)
        z = B.build_mesh(None, tris, 256, 256, raw=t)
        json.dump({'mid': mid, 'dim': dim, 'z': base64.b64encode(z).decode()}, open(cache + '.tmp', 'w')); os.replace(cache + '.tmp', cache)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def place(node, mid, c):
    """component centre and rotation in the hologram's frame. Rotation left out when it is none"""
    p = [sum(node[i][j] * mid[j] for j in range(3)) + node[i][3] - c[i] for i in range(3)]
    s = (1, 1, -1)
    rot = [round(s[i] * node[i][j] * s[j], 2) + 0.0 for i in range(3) for j in range(3)]
    at = [round(p[0], 2), round(p[1], 2), round(-p[2], 2)]
    return at if rot == [1, 0, 0, 0, 1, 0, 0, 0, 1] else at + rot


def find_node(nodes, port):
    if port in nodes:
        return nodes[port]
    alt = port.replace('hardpoint_', '')
    return next((nodes[n] for n in (alt, 'hardpoint_' + port, port.replace('power_plant', 'powerplant'),
                                    port.replace('powerplant', 'power_plant')) if n in nodes), None)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--extract', default=r'D:\SC-Extract\Data')
    ap.add_argument('--records', default=r'D:\SC-Extract\dcb\libs\foundry\records\entities')
    ap.add_argument('--work', default=r'D:\SC-Extract\component-work')
    ap.add_argument('--jobs', type=int, default=5)
    ap.add_argument('--tris', type=int, default=5000)
    ap.add_argument('--only')
    a = ap.parse_args()
    B.low_priority()
    os.makedirs(a.work, exist_ok=True)
    M = json.load(open(os.path.join(HERE, 'tools', 'ship_models.json')))
    if a.only:
        M = {k: v for k, v in M.items() if k in a.only.split(',')}
    IT = items(a.records)
    L = {k: loadout(a.records, k, IT) or loadout(a.records, re.sub(r'_(BIS\d+|Showdown)$', '', k), IT) for k in M}
    key = lambda spec: hashlib.sha1(json.dumps(spec, sort_keys=True).encode()).hexdigest()[:16]
    ship_job = {key(v): (v, a.extract, os.path.join(a.work, 'ship_%s.json' % key(v))) for k, v in M.items() if L[k]}
    models = sorted({m for l in L.values() for _p, g, m in l if m and g != 'engines'})
    comp_job = {m: (m, a.extract, os.path.join(a.work, 'comp_%s_%d.json' % (key(m), a.tris)), a.tris) for m in models}
    print(len(ship_job), 'ship models,', len(comp_job), 'component models', flush=True)
    with cf.ProcessPoolExecutor(a.jobs, initializer=B.low_priority) as ex:
        fs = {ex.submit(ship_nodes, j): j[0] for j in ship_job.values()}
        fs.update({ex.submit(component, j): j[0] for j in comp_job.values()})
        for n, f in enumerate(cf.as_completed(fs), 1):
            if f.exception():
                print('failed:', fs[f] if isinstance(fs[f], str) else fs[f]['main'], repr(f.exception()), flush=True)
            if n % 20 == 0:
                print(n, '/', len(fs), flush=True)
    load = lambda p: json.load(open(p)) if os.path.exists(p) else None
    C = {m: load(j[2]) for m, j in comp_job.items()}
    name = lambda m: 'comp_' + os.path.splitext(os.path.basename(m))[0].lower()
    out, used, lost = {}, {}, {}
    for k, l in L.items():
        S = l and load(ship_job[key(M[k])][2])
        if not S:
            lost[k] = 'no loadout' if not l else 'no model'; continue
        r = {}
        for port, g, m in l:
            node = find_node(S['nodes'], port)
            if node is None:
                lost.setdefault(k, []).append(port); continue
            c = C.get(m)
            at = place(node, c['mid'] if c else [0, 0, 0], S['c'])
            if any(abs(at[i]) > S['dim'][i] / 2 + 3 for i in range(3)):   # outside the hull: a wrong helper
                lost.setdefault(k, []).append(port + ' outside'); continue
            e = r.setdefault(g, {'at': []})
            if c and 'm' not in e:
                e['m'] = name(m); used[name(m)] = c
            e['at'].append(at if g != 'engines' else at[:3])
        N = S['nodes']
        seat = next((N[n] for n in ('hardpoint_seat_pilot', 'hardpoint_seat_driver', 'hardpoint_pilot_seat', 'hardpoint_pilot_chair', 'hardpoint_seat') if n in N), None) \
            or next((N[n] for n in sorted(N) if 'seat' in n and ('pilot' in n or 'driver' in n) and 'copilot' not in n and 'access' not in n), None)
        if seat:
            r['s'] = place(seat, [0, 0, 0], S['c'])[:3]
        if len(r) > (1 if seat else 0):
            out[k] = r
    json.dump({'ships': out}, open(os.path.join(HERE, 'sc_components.json'), 'w'), separators=(',', ':'), sort_keys=True)
    sc_slate_meshes.write_bin(os.path.join(HERE, sc_slate_meshes.COMPONENT_FILE), {k: base64.b64decode(v['z']) for k, v in used.items()})
    json.dump(lost, open(os.path.join(a.work, 'lost.json'), 'w'), indent=1)
    print(len(out), 'ships,', len(used), 'models,', sum('s' in r for r in out.values()), 'with a pilot seat,',
          sum('powerplants' in r for r in out.values()), 'with a power plant')


if __name__ == '__main__':
    main()
