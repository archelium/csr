"""Build sc_ship_meshes.bin: a low-poly hull per ship for Kestrel's WebGL hologram.

    py -3 tools/build_ship_meshes.py [--extract D:\\SC-Extract\\Data] [--converter cgf-converter.exe]
                                     [--tris 20000] [--work DIR] [--only CLASS,...] [--pack-only]
                                     [--priority below|idle] [--no-game-pause] [--worker I/N]

Per unique model in tools/ship_models.json (class -> exterior .cga, the same picks as the outlines):
convert with cgf-converter to glTF, keep hull parts, pre-cluster on a 640-cell grid, keep faces seen from
outside (depth buffer from 26 directions, each face turned toward a side it was seen from), quadric edge
collapse to --tris, quantize to 12 bits, gzip. Blobs are cached in --work, so a stopped run resumes.

Runs at below-normal priority (--priority idle for less) and stops whenever StarCitizen.exe is running, unless
--no-game-pause: the user plays on this PC. Parallel: start N processes with --worker 1/N .. N/N. Each takes every
Nth model, a lock file per model keeps two workers off the same one, results are written atomically, and the
last worker to finish packs sc_ship_meshes.bin. Progress and the PID go to <work>/progress-<I>.json.
Needs an unp4k extract of Data.p4k and cgf-converter. Developer tool, not part of the app."""
import argparse
import ctypes
import gzip
import heapq
import itertools
import json
import math
import os
import re
import shutil
import struct
import subprocess
import sys
import tempfile
import time

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import sc_slate_meshes  # noqa: E402

BELOW_NORMAL = 0x00004000
IDLE = 0x00000040
NORMAL = 0x00000020
SKIP = {'int', 'interior', 'glow', 'decal', 'decals', 'light', 'lights', 'proxy', 'physics', 'visarea', 'collision',
        'dashboard', 'seat', 'ladder', 'mfd', 'screen', 'holo', 'fx', 'helper', 'occluder', 'audio', 'shield',
        'shields', 'canopy_glass', 'glass', 'flame', 'trail'}


# ---------- guard: below-normal priority, never while the game runs ----------
def low_priority(cls=BELOW_NORMAL):
    """child processes (cgf-converter) inherit an idle or below-normal class"""
    if os.name == 'nt':
        from ctypes import wintypes
        k = ctypes.windll.kernel32
        k.GetCurrentProcess.restype = wintypes.HANDLE   # untyped, the 64-bit handle gets cut and the call fails
        k.SetPriorityClass.argtypes = [wintypes.HANDLE, wintypes.DWORD]
        if not k.SetPriorityClass(k.GetCurrentProcess(), cls):
            print('Could not lower the priority.', flush=True)


def pid_alive(pid):
    if os.name != 'nt':
        try:
            os.kill(pid, 0); return True
        except OSError:
            return False
    from ctypes import wintypes
    k = ctypes.windll.kernel32
    k.OpenProcess.restype = wintypes.HANDLE
    k.GetExitCodeProcess.argtypes = [wintypes.HANDLE, ctypes.POINTER(ctypes.c_ulong)]
    k.CloseHandle.argtypes = [wintypes.HANDLE]
    h = k.OpenProcess(0x1000, False, pid)   # PROCESS_QUERY_LIMITED_INFORMATION
    if not h:
        return False
    code = ctypes.c_ulong(); ok = k.GetExitCodeProcess(h, ctypes.byref(code)); k.CloseHandle(h)
    return bool(ok) and code.value == 259   # STILL_ACTIVE


def lock_held(lock):
    """a lock counts while the process that wrote it runs; a stale one is removed"""
    try:
        pid = int(open(lock).read().strip() or 0)
    except (OSError, ValueError):
        return False
    if pid and pid_alive(pid):
        return True
    try:
        os.remove(lock)
    except OSError:
        pass
    return False


def game_running():
    if os.name != 'nt':
        return False
    out = subprocess.run(['tasklist', '/FI', 'IMAGENAME eq StarCitizen.exe', '/NH'], capture_output=True, text=True,
                         creationflags=BELOW_NORMAL).stdout
    return 'StarCitizen.exe' in out


# ---------- glTF ----------
def node_mat(n):
    if 'matrix' in n:
        m = n['matrix']
        return [[m[c * 4 + r] for c in range(4)] for r in range(4)]
    t = n.get('translation', [0, 0, 0]); x, y, z, w = n.get('rotation', [0, 0, 0, 1]); s = n.get('scale', [1, 1, 1])
    R = [[1 - 2 * (y * y + z * z), 2 * (x * y - z * w), 2 * (x * z + y * w)],
         [2 * (x * y + z * w), 1 - 2 * (x * x + z * z), 2 * (y * z - x * w)],
         [2 * (x * z - y * w), 2 * (y * z + x * w), 1 - 2 * (x * x + y * y)]]
    return [[R[i][0] * s[0], R[i][1] * s[1], R[i][2] * s[2], t[i]] for i in range(3)] + [[0, 0, 0, 1]]


def matmul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(4)) for j in range(4)] for i in range(4)]


def accessor(g, binb, i):
    a = g['accessors'][i]; bv = g['bufferViews'][a['bufferView']]
    fmt = {5120: 'b', 5121: 'B', 5122: 'h', 5123: 'H', 5125: 'I', 5126: 'f'}[a['componentType']]
    n = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4}[a['type']]
    size = struct.calcsize(fmt) * n; stride = bv.get('byteStride') or size
    off = bv.get('byteOffset', 0) + a.get('byteOffset', 0); cnt = a['count']
    if stride == size:
        return list(struct.iter_unpack('<' + fmt * n, binb[off:off + cnt * size]))
    return [struct.unpack_from('<' + fmt * n, binb, off + k * stride) for k in range(cnt)]


class Gltf:
    """a converted model: node world matrices by index, node index by name (lower case)"""
    def __init__(self, path):
        self.g = json.load(open(path))
        self.bin = open(os.path.join(os.path.dirname(path), self.g['buffers'][0]['uri']), 'rb').read()
        self.N = self.g['nodes']; self.parent = {}; self.world = {}
        for i, n in enumerate(self.N):
            for c in n.get('children', []):
                self.parent[c] = i
        self.names = {}
        for i, n in enumerate(self.N):
            self.names.setdefault(n.get('name', '').lower(), i)

    def W(self, i):
        if i not in self.world:
            m = node_mat(self.N[i]); self.world[i] = matmul(self.W(self.parent[i]), m) if i in self.parent else m
        return self.world[i]

    def subtree(self, r):
        out, todo = [], [r]
        while todo:
            i = todo.pop(); out.append(i); todo.extend(self.N[i].get('children', []))
        return out

    def tris(self, nodes=None, M=None, rel=None):
        """hull triangles of the given nodes (all by default); rel: express them in that node's frame;
        M: then place them with this matrix"""
        g, out = self.g, []
        for i in (nodes if nodes is not None else range(len(self.N))):
            n = self.N[i]
            if 'mesh' not in n:
                continue
            toks = set(re.split(r'[^a-z0-9]+', (n.get('name', '') + ' ' + g['meshes'][n['mesh']].get('name', '')).lower()))
            if toks & SKIP or any(t.startswith(('glow', 'decal', 'light', 'proxy', 'interior')) for t in toks):
                continue
            w = self.W(i)
            if rel is not None:
                w = matmul(affine_inv(rel), w)
            if M is not None:
                w = matmul(M, w)
            r0, r1, r2, _ = w
            for pr in g['meshes'][n['mesh']]['primitives']:
                P = [(r0[0] * x + r0[1] * y + r0[2] * z + r0[3], r1[0] * x + r1[1] * y + r1[2] * z + r1[3],
                      r2[0] * x + r2[1] * y + r2[2] * z + r2[3]) for x, y, z in accessor(g, self.bin, pr['attributes']['POSITION'])]
                idx = [t[0] for t in accessor(g, self.bin, pr['indices'])] if 'indices' in pr else list(range(len(P)))
                out.extend((P[idx[k]], P[idx[k + 1]], P[idx[k + 2]]) for k in range(0, len(idx) - 2, 3))
        return out


def affine_inv(m):
    a = [r[:3] for r in m[:3]]
    det = (a[0][0] * (a[1][1] * a[2][2] - a[1][2] * a[2][1]) - a[0][1] * (a[1][0] * a[2][2] - a[1][2] * a[2][0])
           + a[0][2] * (a[1][0] * a[2][1] - a[1][1] * a[2][0])) or 1e-12
    inv = [[(a[(j + 1) % 3][(i + 1) % 3] * a[(j + 2) % 3][(i + 2) % 3] - a[(j + 1) % 3][(i + 2) % 3] * a[(j + 2) % 3][(i + 1) % 3]) / det
            for j in range(3)] for i in range(3)]
    t = [m[0][3], m[1][3], m[2][3]]
    ti = [-sum(inv[i][k] * t[k] for k in range(3)) for i in range(3)]
    return [inv[0] + [ti[0]], inv[1] + [ti[1]], inv[2] + [ti[2]], [0, 0, 0, 1]]


def hull_tris(path):
    return Gltf(path).tris()


def assemble(main, parts, part_gltfs):
    """main: Gltf. parts: [[parent, node, cga, piece], ...]. part_gltfs: Gltf per part (None if it didn't convert).
    A loadout part sits at its host's helper node, else at the main model's node of that name; a wheel piece is that
    one node of its model, in its own frame, placed at the main model's node of the part's name, or the whole model
    when the converter merged the pieces. Returns (triangles, parts placed, parts skipped)."""
    tris = main.tris(); placed = [None] * len(parts); n_ok = n_skip = 0
    for i, (par, node, _cga, piece) in enumerate(parts):
        G = part_gltfs[i]
        host = main if par == -1 else part_gltfs[par]
        base = None if par == -1 else placed[par]
        hi = host.names.get(node.lower()) if host is not None else None
        if hi is None and par != -1:   # helper not in the parent item: the main model may carry it
            host, base, hi = main, None, main.names.get(node.lower())
        if G is None or hi is None or (host is not main and base is None):
            n_skip += 1; continue
        M = host.W(hi) if base is None else matmul(base, host.W(hi))
        placed[i] = M
        if piece:
            r = G.names.get(piece.lower())
            if r is None:   # pieces merged into one node: take the model whole
                tris += G.tris(M=M)
            else:
                tris += G.tris(G.subtree(r), M=M, rel=G.W(r))
        else:
            tris += G.tris(M=M)
        n_ok += 1
    return tris, n_ok, n_skip


# ---------- geometry ----------
def to_holo(tris):
    """glTF y-up, CryEngine ships face +Y = glTF -Z. Hologram: x right, y up, z to the nose, centred."""
    vs = [v for t in tris for v in t]
    c = [(min(v[i] for v in vs) + max(v[i] for v in vs)) / 2 for i in range(3)]
    return [tuple((v[0] - c[0], v[1] - c[1], -(v[2] - c[2])) for v in reversed(t)) for t in tris]


def cluster(tris, cells):
    vs = [v for t in tris for v in t]
    lo = [min(v[i] for v in vs) for i in range(3)]; hi = [max(v[i] for v in vs) for i in range(3)]
    cs = max(hi[i] - lo[i] for i in range(3)) / cells
    key = lambda v: (int((v[0] - lo[0]) / cs), int((v[1] - lo[1]) / cs), int((v[2] - lo[2]) / cs))
    acc = {}
    for v in vs:
        a = acc.setdefault(key(v), [0, 0, 0, 0]); a[0] += v[0]; a[1] += v[1]; a[2] += v[2]; a[3] += 1
    ids = {}; out_v = []
    for k, a in acc.items():
        ids[k] = len(out_v); out_v.append((a[0] / a[3], a[1] / a[3], a[2] / a[3]))
    seen = set(); out_f = []
    for t in tris:
        f = tuple(ids[key(v)] for v in t)
        if len(set(f)) == 3 and tuple(sorted(f)) not in seen:
            seen.add(tuple(sorted(f))); out_f.append(f)
    return out_v, out_f


def visible(v, f, res):
    """faces seen from outside, each turned toward a direction it was seen from"""
    keep = {}
    ext = max(max(p[i] for p in v) - min(p[i] for p in v) for i in range(3)) or 1
    for d in itertools.product((-1, 0, 1), repeat=3):
        if d == (0, 0, 0):
            continue
        n = math.sqrt(sum(x * x for x in d)); d = [x / n for x in d]
        a = [1, 0, 0] if abs(d[0]) < .9 else [0, 1, 0]
        u = [a[1] * d[2] - a[2] * d[1], a[2] * d[0] - a[0] * d[2], a[0] * d[1] - a[1] * d[0]]
        un = math.sqrt(sum(x * x for x in u)); u = [x / un for x in u]
        w = [d[1] * u[2] - d[2] * u[1], d[2] * u[0] - d[0] * u[2], d[0] * u[1] - d[1] * u[0]]
        k = res / ext / 1.8
        P = [((p[0] * u[0] + p[1] * u[1] + p[2] * u[2]) * k + res / 2, (p[0] * w[0] + p[1] * w[1] + p[2] * w[2]) * k + res / 2,
              p[0] * d[0] + p[1] * d[1] + p[2] * d[2]) for p in v]
        zb = {}
        for fi, t in enumerate(f):
            A, B, C = P[t[0]], P[t[1]], P[t[2]]
            den = (B[1] - C[1]) * (A[0] - C[0]) + (C[0] - B[0]) * (A[1] - C[1])
            if abs(den) < 1e-9:
                continue
            for y in range(int(max(0, min(A[1], B[1], C[1]))), int(min(res - 1, max(A[1], B[1], C[1])) + 1)):
                for x in range(int(max(0, min(A[0], B[0], C[0]))), int(min(res - 1, max(A[0], B[0], C[0])) + 1)):
                    px, py = x + .5, y + .5
                    l1 = ((B[1] - C[1]) * (px - C[0]) + (C[0] - B[0]) * (py - C[1])) / den
                    l2 = ((C[1] - A[1]) * (px - C[0]) + (A[0] - C[0]) * (py - C[1])) / den
                    l3 = 1 - l1 - l2
                    if l1 < 0 or l2 < 0 or l3 < 0:
                        continue
                    z = l1 * A[2] + l2 * B[2] + l3 * C[2]
                    cur = zb.get((x, y))
                    if cur is None or z > cur[0]:
                        zb[(x, y)] = (z, fi)
        for _, fi in zb.values():
            keep.setdefault(fi, d)
    out = []
    for fi in sorted(keep):
        t = f[fi]; d = keep[fi]; a, b, c = v[t[0]], v[t[1]], v[t[2]]
        u = [b[i] - a[i] for i in range(3)]; w = [c[i] - a[i] for i in range(3)]
        n = [u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]]
        out.append(tuple(t) if n[0] * d[0] + n[1] * d[1] + n[2] * d[2] >= 0 else (t[0], t[2], t[1]))
    return out


def qem(v, f, target):
    """quadric edge collapse (Garland-Heckbert) to `target` triangles"""
    Q = [[0.0] * 10 for _ in v]
    for t in f:
        a, b, c = v[t[0]], v[t[1]], v[t[2]]
        u = [b[i] - a[i] for i in range(3)]; w = [c[i] - a[i] for i in range(3)]
        n = [u[1] * w[2] - u[2] * w[1], u[2] * w[0] - u[0] * w[2], u[0] * w[1] - u[1] * w[0]]
        ln = math.sqrt(n[0] ** 2 + n[1] ** 2 + n[2] ** 2)
        if ln < 1e-12:
            continue
        n = [x / ln for x in n]; d = -(n[0] * a[0] + n[1] * a[1] + n[2] * a[2]); A, B, C = n; wt = ln / 2
        for i in t:
            q = Q[i]
            for k, x in enumerate((A * A, A * B, A * C, A * d, B * B, B * C, B * d, C * C, C * d, d * d)):
                q[k] += x * wt

    def err(q, p):
        x, y, z = p
        return (q[0] * x * x + 2 * q[1] * x * y + 2 * q[2] * x * z + 2 * q[3] * x + q[4] * y * y + 2 * q[5] * y * z
                + 2 * q[6] * y + q[7] * z * z + 2 * q[8] * z + q[9])
    faces = {i: list(t) for i, t in enumerate(f)}
    vf = [set() for _ in v]
    for i, t in faces.items():
        for k in t:
            vf[k].add(i)
    alive = [True] * len(v); ver = [0] * len(v); heap = []

    def push(a, b):
        q = [Q[a][i] + Q[b][i] for i in range(10)]
        mid = [(v[a][i] + v[b][i]) / 2 for i in range(3)]
        e, j = min((err(q, p), j) for j, p in enumerate((v[a], v[b], mid)))
        heapq.heappush(heap, (e, a, b, ver[a], ver[b], j))
    for a, b in {tuple(sorted((t[k], t[(k + 1) % 3]))) for t in faces.values() for k in range(3)}:
        push(a, b)
    n = len(faces)
    while n > target and heap:
        _, a, b, va, vb, j = heapq.heappop(heap)
        if not (alive[a] and alive[b]) or va != ver[a] or vb != ver[b]:
            continue
        v[a] = [v[a], v[b], [(v[a][i] + v[b][i]) / 2 for i in range(3)]][j]
        Q[a] = [Q[a][i] + Q[b][i] for i in range(10)]
        alive[b] = False; ver[a] += 1
        for fi in list(vf[b]):
            t = faces.get(fi)
            if t is None:
                continue
            t = [a if x == b else x for x in t]
            if len(set(t)) < 3:
                for x in set(faces[fi]):
                    vf[x].discard(fi)
                del faces[fi]; n -= 1
            else:
                faces[fi] = t; vf[a].add(fi)
        vf[b] = set()
        for x in {x for fi in vf[a] for x in faces[fi] if x != a}:
            push(min(a, x), max(a, x))
    used = sorted({i for t in faces.values() for i in t}); remap = {o: k for k, o in enumerate(used)}
    return [v[i] for i in used], [tuple(remap[i] for i in t) for t in faces.values()]


def quantize(v, f, bits=12):
    top = (1 << bits) - 1
    lo = [min(p[i] for p in v) for i in range(3)]; hi = [max(p[i] for p in v) for i in range(3)]
    sc = [(hi[i] - lo[i]) / top or 1 for i in range(3)]
    return [round((p[i] - lo[i]) / sc[i]) for p in v for i in range(3)], [i for t in f for i in t], sc + lo


def build_mesh(gltf, tris=20000, pre=640, res=512, raw=None):
    """gltf (or raw triangles in glTF space) -> gzip blob"""
    t = to_holo(raw if raw is not None else hull_tris(gltf))
    v, f = cluster(t, pre)
    f = visible(v, f, res)
    used = sorted({i for x in f for i in x}); remap = {o: k for k, o in enumerate(used)}
    v = [list(v[i]) for i in used]; f = [[remap[i] for i in x] for x in f]
    v, f = qem(v, f, tris)
    qv, qf, q = quantize(v, f)
    return gzip.compress(sc_slate_meshes.pack_mesh(qv, qf, q), 9)


def model_key(spec):
    """cache key: the model path, or for an assembled vehicle its main model plus a hash of its parts"""
    if isinstance(spec, str):
        return spec
    import hashlib
    return 'asm_' + os.path.basename(spec['main']) + '_' + hashlib.sha1(json.dumps(spec, sort_keys=True).encode()).hexdigest()[:10]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--extract', default=r'D:\SC-Extract\Data')
    ap.add_argument('--converter', default=r'C:\Users\antho\Tools\sc-models\cgf-converter.exe')
    ap.add_argument('--tris', type=int, default=20000)
    ap.add_argument('--work', default=os.path.join(tempfile.gettempdir(), 'csr-ship-meshes'))
    ap.add_argument('--only', default=None)
    ap.add_argument('--pack-only', action='store_true')
    ap.add_argument('--priority', choices=('below', 'idle', 'normal'), default='below')
    ap.add_argument('--no-game-pause', action='store_true', help="keep going while StarCitizen.exe runs")
    ap.add_argument('--worker', default='1/1', help="I/N: this process builds every Nth model, starting at I")
    ap.add_argument('--wait-for-game', action='store_true', help="wait while StarCitizen.exe runs instead of stopping")
    a = ap.parse_args()
    prio = {'idle': IDLE, 'normal': NORMAL}.get(a.priority, BELOW_NORMAL)
    low_priority(prio)
    wi, wn = (int(x) for x in a.worker.split('/'))
    models = json.load(open(os.path.join(HERE, 'tools', 'ship_models.json'), encoding='utf-8'))
    only = set(a.only.split(',')) if a.only else None
    os.makedirs(a.work, exist_ok=True)
    uniq = sorted({model_key(p): model_key(p) for c, p in models.items() if not only or c in only}.values())
    entry = {model_key(p): p for p in models.values()}
    blob_path = lambda rel: os.path.join(a.work, re.sub(r'[^A-Za-z0-9_]+', '_', rel.lower()) + '.%d.gz' % a.tris)
    mine = [rel for k, rel in enumerate(uniq) if k % wn == wi - 1]
    prog = os.path.join(a.work, 'progress-%d.json' % wi)

    def report(cur=None):
        done = sum(os.path.exists(blob_path(r)) for r in uniq)
        tmpf = prog + '.tmp'
        with open(tmpf, 'w') as fh:
            json.dump({'pid': os.getpid(), 'worker': a.worker, 'priority': a.priority, 'done': done, 'total': len(uniq),
                       'mine_left': sum(not os.path.exists(blob_path(r)) for r in mine), 'current': cur,
                       't': time.strftime('%H:%M:%S')}, fh)
        os.replace(tmpf, prog)
    for k, rel in enumerate(mine):
        out = blob_path(rel)
        if a.pack_only or os.path.exists(out):
            continue
        if not a.no_game_pause and game_running():
            report('waiting: StarCitizen.exe is running' if a.wait_for_game else None)
            if not a.wait_for_game:
                print('StarCitizen.exe is running. Stopped, run again later to resume.')
                return 2
            print('StarCitizen.exe is running. Waiting.', flush=True)
            while game_running():
                time.sleep(60)
            print('Game closed. Going on.', flush=True)
        lock = out + '.lock'
        if os.path.exists(lock) and lock_held(lock):
            continue   # another worker has it
        try:
            fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
        except FileExistsError:
            continue
        os.write(fd, str(os.getpid()).encode()); os.close(fd)
        report(rel)
        t0 = time.time(); tmp = tempfile.mkdtemp(prefix='csr-gltf-')
        try:
            def convert(cga, sub):
                d = os.path.join(tmp, sub); os.makedirs(d, exist_ok=True)
                subprocess.run([a.converter, os.path.join(a.extract, cga), '-objectdir', a.extract, '-gltf', '-notex',
                                '-outdir', d, '-loglevel', 'error'],
                               capture_output=True, timeout=900, creationflags=prio if os.name == 'nt' else 0)
                g = os.path.join(d, os.path.splitext(os.path.basename(cga))[0] + '.gltf')
                return g if os.path.exists(g) else None
            spec = entry[rel]
            if isinstance(spec, str):
                g = convert(spec, 'main')
                if not g:
                    print('%3d/%d %s: no glTF' % (k + 1, len(mine), rel), flush=True); continue
                blob = build_mesh(g, a.tris); note = ''
            else:
                g = convert(spec['main'], 'main')
                if not g:
                    print('%3d/%d %s: no glTF' % (k + 1, len(mine), rel), flush=True); continue
                conv = {}
                for j, cga in enumerate(sorted({p[2].lower(): p[2] for p in spec['parts']}.values())):
                    path = convert(cga, 'p%d' % j)
                    conv[cga.lower()] = Gltf(path) if path else None
                tris, n_ok, n_skip = assemble(Gltf(g), spec['parts'], [conv[p[2].lower()] for p in spec['parts']])
                blob = build_mesh(None, a.tris, raw=tris); note = ', %d parts placed, %d skipped' % (n_ok, n_skip)
            if sc_slate_meshes.roundtrip_ok(blob):
                with open(out + '.part', 'wb') as fh:
                    fh.write(blob)
                os.replace(out + '.part', out)
            print('%3d/%d %s: %d KB, %ds%s' % (k + 1, len(mine), os.path.basename(rel), len(blob) // 1024, time.time() - t0, note), flush=True)
        except Exception as e:  # one bad model shouldn't stop the fleet
            print('%3d/%d %s: FAILED %s: %s' % (k + 1, len(mine), rel, type(e).__name__, e), flush=True)
        finally:
            shutil.rmtree(tmp, ignore_errors=True)
            try:
                os.remove(lock)
            except OSError:
                pass
            report()
    report()
    if not a.pack_only and any(os.path.exists(blob_path(r) + '.lock') and lock_held(blob_path(r) + '.lock') for r in uniq):
        print('Other workers are still building. The last one packs.')
        return 0
    blobs = {}
    for cls, rel in models.items():
        p = blob_path(model_key(rel))
        if os.path.exists(p):
            blobs[cls] = open(p, 'rb').read()
    dst = os.path.join(HERE, sc_slate_meshes.FILE)
    sc_slate_meshes.write_bin(dst + '.part', blobs)
    os.replace(dst + '.part', dst)
    print('%s: %d classes, %d models, %.1f MB' % (sc_slate_meshes.FILE, len(blobs), len(set(blobs.values())),
                                                  os.path.getsize(dst) / 1e6))
    return 0


if __name__ == '__main__':
    sys.exit(main())
