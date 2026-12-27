"""The still figure on CSR's Injuries tab: outlines of the armored person in sc_figure_meshes.bin.

  py -3 tools/build_body_outline.py [figure_l|figure_m|figure_h]

Draws the mesh from the front into a small grid, traces each body part and the lit surfaces, thins the lines
and prints the JavaScript constant BODY_FIG for sc_csr_pages2.py. The figure faces you, its right arm is on
your left. Developer tool, not part of the app."""
import gzip
import math
import os
import sys

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
import sc_slate_meshes  # noqa: E402

PARTS = ["t", "h", "la", "ra", "ll", "rl"]
H = 480


def load(cls):
    m = sc_slate_meshes.unpack_mesh(gzip.decompress(sc_slate_meshes.mesh_gz(cls)))
    q, v = m["q"], m["v"]
    pts, part = [], []
    for i in range(m["nv"]):
        x, y, z = (v[i * 3 + k] & 0xFFF for k in range(3))
        part.append(v[i * 3] >> 12)
        pts.append((x * q[0] + q[3], y * q[1] + q[4], z * q[2] + q[5]))
    return pts, part, [m["f"][i:i + 3] for i in range(0, len(m["f"]), 3)]


def raster(pts, part, faces):
    lo, hi = [min(p[k] for p in pts) for k in (0, 1)], [max(p[k] for p in pts) for k in (0, 1)]
    s = (H - 12) / (hi[1] - lo[1])
    w = int((hi[0] - lo[0]) * s) + 12
    ids, lit, zb = ([[None] * w for _ in range(H)] for _ in range(3))
    # x right of the figure, y up, z ahead is negative: seen from the front its right is on the left
    P = [((hi[0] - p[0]) * s + 6, (hi[1] - p[1]) * s + 6, -p[2]) for p in pts]
    for f in faces:
        a, b, c = (P[i] for i in f)
        d = (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
        if abs(d) < 1e-9:
            continue
        u, t = [b[k] - a[k] for k in range(3)], [c[k] - a[k] for k in range(3)]
        n = [u[1] * t[2] * s - u[2] * s * t[1], u[2] * s * t[0] - u[0] * t[2] * s, u[0] * t[1] - u[1] * t[0]]
        ln = math.hypot(*n) or 1
        sign = 1 if n[2] >= 0 else -1
        sh = sign * (-.35 * n[0] - .62 * n[1] + .7 * n[2]) / ln
        k = max(set(part[i] for i in f), key=[part[i] for i in f].count)
        for y in range(max(0, int(min(a[1], b[1], c[1]))), min(H - 1, int(max(a[1], b[1], c[1])) + 1) + 1):
            for x in range(max(0, int(min(a[0], b[0], c[0]))), min(w - 1, int(max(a[0], b[0], c[0])) + 1) + 1):
                g = ((b[0] - x) * (c[1] - y) - (b[1] - y) * (c[0] - x)) / d
                h = ((c[0] - x) * (a[1] - y) - (c[1] - y) * (a[0] - x)) / d
                e = 1 - g - h
                if min(g, h, e) < -1e-6:
                    continue
                z = g * a[2] + h * b[2] + e * c[2]
                if zb[y][x] is None or z > zb[y][x]:
                    zb[y][x], ids[y][x], lit[y][x] = z, k, sh
    return w, ids, lit


def loops(mask, w):
    """Closed outlines of a grid of booleans, along the cell edges."""
    nxt = {}
    on = lambda x, y: 0 <= x < w and 0 <= y < H and mask[y][x]
    for y in range(H):
        for x in range(w):
            if mask[y][x]:
                for a, b, o in (((x, y), (x + 1, y), (x, y - 1)), ((x + 1, y), (x + 1, y + 1), (x + 1, y)),
                                ((x + 1, y + 1), (x, y + 1), (x, y + 1)), ((x, y + 1), (x, y), (x - 1, y))):
                    if not on(*o):
                        nxt.setdefault(a, []).append(b)
    out = []
    while nxt:
        p = start = next(iter(nxt))
        ring = []
        while p in nxt:
            q = nxt[p].pop()
            if not nxt[p]:
                del nxt[p]
            ring.append(p)
            p = q
            if p == start:
                break
        out.append(ring)
    return out


def thin(p, eps):
    if len(p) < 3:
        return p
    (x0, y0), (x1, y1) = p[0], p[-1]
    ln = math.hypot(x1 - x0, y1 - y0)
    best, at = 0, 0
    for i in range(1, len(p) - 1):
        d = abs((x1 - x0) * (y0 - p[i][1]) - (x0 - p[i][0]) * (y1 - y0)) / ln if ln else math.hypot(p[i][0] - x0, p[i][1] - y0)
        if d > best:
            best, at = d, i
    return thin(p[:at + 1], eps)[:-1] + thin(p[at:], eps) if best > eps else [p[0], p[-1]]


def path(mask, w, least, eps):
    d = ""
    for r in loops(mask, w):
        area = abs(sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(r, r[1:] + r[:1]))) / 2
        if area < least:
            continue
        r = [((a[0] + b[0]) / 2, (a[1] + b[1]) / 2) for a, b in zip(r, r[1:] + r[:1])]
        k = len(r) // 2
        t = thin(r[:k + 1], eps)[:-1] + thin(r[k:] + r[:1], eps)[:-1]
        d += "M" + "L".join(f"{x / 2:.1f} {y / 2:.1f}".replace(".0", "") for x, y in t) + "Z"
    return d


def main():
    pts, part, faces = load(sys.argv[1] if len(sys.argv) > 1 else "figure_m")
    w, ids, lit = raster(pts, part, faces)
    out = {k: path([[c == i for c in r] for r in ids], w, 60, .9) for i, k in enumerate(PARTS)}
    out["hi"] = path([[c is not None and c > .86 for c in r] for r in lit], w, 90, 1.2)
    out["lo"] = path([[c is not None and c < .5 for c in r] for r in lit], w, 90, 1.2)
    print("const BODY_FIG={W:%d,H:%d,%s};" % (w // 2, H // 2, ",".join(f"{k}:'{v}'" for k, v in out.items())))


if __name__ == "__main__":
    main()
