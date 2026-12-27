"""Builds the surface maps of the planets and moons for the globes in CSR and Kestrel: csr-pics-body/index.json with its WebP
files, the input of tools/build_assets.py --pics.

Everything comes from the game's files. A planet's own file (<body>.ale inside its socpak, JSON) has a color for every
temperature and humidity (nearColorGlossLUT), the height scale and the sea. Textures/planets/global/<system>/<body> has the
height map (_elev) and the climate map (_clim: red humidity, green temperature). The game looks its colors up the same way, the
colors here are derived from those two. Nyx I is newer terrain and has its colors as pictures (_soil_color, _rock_color).

  sea     below the sea level of the planet's file, in the color of its ocean material. Frozen seas: snow by the ice mask
  relief  slopes of the height map, light from the northwest. No clouds

The maps are equirectangular, longitude 0 (the x axis) at the left edge, east to the right, north up. That is proven per body:
the heights of all places in sc_poi_data.py against the height map, over every longitude offset, both directions and both poles.
A body whose best fit isn't "no offset, not mirrored", or not clearly better than the next one, gets no map. ArcCorp, Crusader
and Pyro V have no height map, nothing to prove it with, and stay plain.

Needs an unp4k extract of Textures/planets/global and the planet socpaks (filters "planets/global",
"planets/ocean/frozen", "PU/system"), numpy and
Pillow. Developer tool.

  python tools/build_planet_maps.py --oc D:/SC-Extract/oc --tex D:/SC-Extract/planets/extract --out D:/SC-Extract/csr-pics-body
      [--only Daymar] [--check]   --check only prints the fits
"""
import argparse
import glob
import io
import json
import math
import os
import struct
import sys
import zipfile

import numpy as np
from PIL import Image

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import sc_poi_data as poi  # noqa: E402

SMALL, LARGE = 1024, 4096
#: the fit has to reach this, and beat every other one by this much
FIT, LEAD = .75, .1
#: metres below sea level where it is all sea. Bloom's plains lie within a few metres of it
SHORE = {"pyro3": (10, 20)}
#: bytes a file may have, the quality goes down until it fits
MOST = {SMALL: 90000, LARGE: 600000}


# --- files
def member(path, name):
    """one file of a pack. Its member headers may spell the path with backslashes"""
    z = zipfile.ZipFile(path)
    for i in z.infolist():
        if i.filename.replace("\\", "/").lower().split("/")[-1] != name:
            continue
        for spell in (i.filename, i.filename.replace("/", "\\")):
            i.orig_filename = spell
            try:
                return z.open(i).read()
            except zipfile.BadZipFile:
                pass
    raise SystemExit("no %s in %s" % (name, path))


def planet(oc, sys_, code):
    """the planet's settings"""
    b = member(os.path.join(oc, "Data/ObjectContainers/PU/system", sys_, code + ".socpak"), code + ".ale")
    n, at = struct.unpack_from("<II", b, 8)
    for i in range(n):
        kind, _, _, size, off = struct.unpack_from("<HHIII", b, at + 16 * i)
        if kind == 0x11:
            return json.loads(b[off:off + size].rstrip(b"\0").decode("latin1"))["data"]
    raise SystemExit("no settings for " + code)


def dds(path):
    """the biggest mip of a split .dds as an array"""
    b = open(path, "rb").read()
    h, w = struct.unpack_from("<II", b, 12)
    dx10 = b[84:88] == b"DX10"
    fmt, bits, head = struct.unpack_from("<I", b, 128)[0] if dx10 else 0, struct.unpack_from("<I", b, 88)[0], 148 if dx10 else 128
    parts = sorted((p for p in glob.glob(glob.escape(path) + ".*") if p.rsplit(".", 1)[1].isdigit()), key=lambda p: int(p.rsplit(".", 1)[1]))
    big = open(parts[-1], "rb").read() if parts else b[head:]
    if bits == 16:
        return np.frombuffer(big[:w * h * 2], "<u2").reshape(h, w)
    if fmt == 61:
        return np.frombuffer(big[:w * h], np.uint8).reshape(h, w)
    if bits == 32:
        return np.frombuffer(big[:w * h * 4], np.uint8).reshape(h, w, 4)
    one = bytearray(b[:head])
    struct.pack_into("<I", one, 28, 1)
    return np.array(Image.open(io.BytesIO(bytes(one) + big)))


def material(path):
    """colors of a .mtl (CryXmlB): Diffuse and the PublicParams, linear, and the file with the ice"""
    b = open(path, "rb").read()
    pairs, count = struct.unpack_from("<II", b, 20)
    text = struct.unpack_from("<I", b, 36)[0]
    out, last = {}, ""
    for i in range(count):
        k, v = (b[text + o:b.index(b"\0", text + o)].decode("latin1") for o in struct.unpack_from("<II", b, pairs + 8 * i))
        if k in ("Diffuse", "WaterShorelineTintColor", "DistanceOceanColor", "SnowTintColor"):
            out[k] = np.array([float(x) for x in v.split(",")])
        elif k == "Map":
            last = v
        elif k == "File" and last == "TexSlot3":        # the ice, seen from far above
            out["ice"] = v.replace("\\", "/").rsplit(".", 1)[0] + ".dds"
    return out


class Files:
    def __init__(self, oc, tex, name):
        self.body, self.name, self.tex = poi.BODIES[name], name, tex
        self.code, self.sys = self.body["code"], self.body["sys"]
        self.dir = os.path.join(tex, "Data/Textures/planets/global", self.sys, self.code)
        self.oc = oc

    def has(self, kind):
        found = [p for p in (os.path.join(self.dir, self.code + g + "_" + kind + ".dds") for g in ("_global", "")) if os.path.exists(p)]
        return found[0] if found else None

    def get(self, kind):
        return dds(self.has(kind))


# --- the fit
def at(a, lon, lat):
    """the map's value at places, longitude and latitude in degrees. A pixel's value stands on its upper left corner"""
    h, w = a.shape
    x, y = np.asarray(lon) / 360 % 1 * w, np.clip((90 - np.asarray(lat)) / 180 * h, 0, h - 1)
    x0, y0 = np.floor(x).astype(int), np.floor(y).astype(int)
    fx, fy, y1, x1 = x - x0, y - y0, np.minimum(y0 + 1, h - 1), (x0 + 1) % w
    a, x0 = a.astype(float), x0 % w
    return (a[y0, x0] * (1 - fx) + a[y0, x1] * fx) * (1 - fy) + (a[y1, x0] * (1 - fx) + a[y1, x1] * fx) * fy


def ground(name):
    """longitude, latitude and height in metres of every place on the ground"""
    v = np.array([r[3:6] for r in poi.PLACES.get(name, [])], float).reshape(-1, 3)
    r = np.linalg.norm(v, axis=1)
    h = r - poi.BODIES[name]["r"] * 1000
    k = np.abs(h) < 9000
    v, r, h = v[k], r[k], h[k]
    return np.degrees(np.arctan2(v[:, 1], v[:, 0])), np.degrees(np.arcsin(v[:, 2] / r)), h


def agree(a, b):
    a, b = a - a.mean(), b - b.mean()
    return float((a * b).sum() / max(1e-9, math.sqrt((a * a).sum() * (b * b).sum())))


def fit(name, elev):
    """(best, next best), each (correlation, longitude offset, direction, pole). Next best: another way round or over 6 degrees off"""
    lon, lat, h = ground(name)
    if len(h) < 10:
        return None
    got = sorted(((agree(at(elev, d * lon + o, p * lat), h), float(o), d, p)
                  for d in (1, -1) for p in (1, -1) for o in np.arange(0, 360, .5)), reverse=True)
    best = got[0]
    return best, next(g for g in got if g[2:] != best[2:] or 6 < abs(g[1] - best[1]) < 354)


def proven(f):
    return bool(f) and f[0][2:] == (1, 1) and min(f[0][1], 360 - f[0][1]) <= 1 and f[0][0] >= FIT and f[0][0] - f[1][0] >= LEAD


# --- the picture
def linear(c):
    return np.where(c <= .04045, c / 12.92, ((c + .055) / 1.055) ** 2.4)


def shown(c):
    c = np.clip(c, 0, 1)
    return np.where(c <= .0031308, c * 12.92, 1.055 * c ** (1 / 2.4) - .055)


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def fitted(a, w, h):
    """a map at w x h. The source's pixel values stand on their corners, those of a picture in the middle"""
    a = a.astype(np.float32)
    sh, sw = a.shape[:2]
    pad = 8
    a = np.concatenate([a[:, -pad:], a, a[:, :pad + 1]], 1)
    a = np.concatenate([a[:1].repeat(pad, 0), a, a[-1:].repeat(pad + 1, 0)], 0)
    box = (pad + .5, pad + .5, pad + .5 + sw, pad + .5 + sh)
    one = [np.array(Image.fromarray(c).resize((w, h), Image.BICUBIC, box=box)) for c in (np.moveaxis(a, 2, 0) if a.ndim == 3 else [a])]
    return np.stack(one, 2) if a.ndim == 3 else one[0]


def lookup(table, t, h):
    """the table's color at temperature t and humidity h, both 0 to 127, between its cells"""
    t0, h0 = np.floor(t).astype(int), np.floor(h).astype(int)
    t1, h1, a, b = np.minimum(t0 + 1, 127), np.minimum(h0 + 1, 127), (t - t0)[..., None], (h - h0)[..., None]
    return (table[t0, h0] * (1 - b) + table[t0, h1] * b) * (1 - a) + (table[t1, h0] * (1 - b) + table[t1, h1] * b) * a


def relief(height, km):
    """brightness from the slopes, 1 on flat ground. Scaled per body: the moons are far flatter than the planets"""
    h, w = height.shape
    lat = np.radians(90 - (np.arange(h) + .5) / h * 180)[:, None]
    dx = (np.roll(height, -1, 1) - np.roll(height, 1, 1)) / (2 * math.pi * km * 1000 / w * 2) / np.maximum(np.cos(lat), .15)
    dy = (np.roll(height, 1, 0) - np.roll(height, -1, 0)) / (math.pi * km * 1000 / h * 2)
    dy[0] = dy[-1] = 0
    s = dx - dy
    return 1 + .3 * np.tanh(s / (2.2 * max(1e-6, float(np.percentile(np.abs(s), 80)))))


def picture(f, w, data):
    h = w // 2
    sphere, ocean = data["General"]["tSphere"], data["oceanParams"]
    height = sphere["fScaleH"] * (fitted(f.get("elev"), w, h) / 65535 - sphere["fNegativeOffsetWorld"])
    if f.has("rock_color"):
        soil, rock = (linear(np.clip(fitted(f.get(k)[..., :3], w, h) / 255, 0, 1)) for k in ("soil_color", "rock_color"))
        much = step(.12, .5, fitted(f.get("soil_amount")[..., 0], w, h) / 255)[..., None]
        c = rock * (1 - much) + soil * much
    else:
        clim = np.clip(fitted(f.get("clim")[..., :2], w, h) / 2, 0, 127)
        c = lookup(linear(np.array(data["nearColorGlossLUT"]["mip0"], float)[..., :3] / 255), clim[..., 1], clim[..., 0])
    c = c * relief(height, f.body["r"])[..., None]
    if ocean["General"]["Enabled"]:
        depth = ocean["Geometry"]["OceanRadius"] - height
        sea = step(*SHORE.get(f.code, (-1, 5)), depth)[..., None]
        path = ocean["Geometry"]["MaterialOceanPlanet"].replace("\\", "/")
        m = material(os.path.join(f.tex, "Data", path if path.endswith(".mtl") else path + ".mtl"))
        if ocean["General"]["Frozen"]:
            ice = linear(dds(os.path.join(f.tex, "Data", m["ice"]))[..., :3] / 255).mean((0, 1)) + m.get("DistanceOceanColor", 0)
            snow = np.maximum(m["SnowTintColor"], .5)
            cover = step(.2, .75, fitted(f.get("frozen_ocean_mask"), w, h) / 255)[..., None] if f.has("frozen_ocean_mask") else .5
            water = ice * (1 - cover) + snow * cover
        else:
            shallow = (.35 * np.exp(-np.maximum(depth, 0) / 60))[..., None]
            water = m["Diffuse"] * (1 - shallow) + m.get("WaterShorelineTintColor", m["Diffuse"]) * shallow
        c = c * (1 - sea) + water * sea
    return Image.fromarray((shown(c) * 255 + .5).astype(np.uint8))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--oc", required=True)
    ap.add_argument("--tex", required=True)
    ap.add_argument("--out")
    ap.add_argument("--only")
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    index = {}
    for name in poi.BODIES:
        if a.only and name != a.only:
            continue
        f = Files(a.oc, a.tex, name)
        if not f.has("elev"):
            print("%-10s no height map, stays plain" % name)
            continue
        elev = f.get("elev")
        got = fit(name, elev)
        print("%-10s %4d places  r %.3f at %5.1f %+d %+d   next %.3f at %5.1f %+d %+d   source %d px%s" % (
            name, len(ground(name)[2]), *got[0], *got[1], elev.shape[1], "" if proven(got) else "   NOT PROVEN, stays plain"))
        if a.check or not proven(got):
            continue
        data = planet(a.oc, f.sys, f.code)
        os.makedirs(os.path.join(a.out, "body"), exist_ok=True)
        for size in (SMALL, LARGE) if elev.shape[1] >= LARGE else (SMALL,):
            file = "body/%s-%d.webp" % (f.code, size)
            im, q, b = picture(f, size, data), 86, None
            while b is None or (len(b.getvalue()) > MOST[size] and q > 40):
                q, b = q - 6, io.BytesIO()
                im.save(b, "WEBP", quality=q, method=6)
            with open(os.path.join(a.out, file), "wb") as fh:
                fh.write(b.getvalue())
            index.setdefault(name, {})[str(size)] = file
            print("           %s %d KB, quality %d" % (file, len(b.getvalue()) / 1000, q))
    if a.out and not a.check and not a.only:
        with open(os.path.join(a.out, "index.json"), "w", encoding="utf-8") as fh:
            json.dump({"body": index}, fh, indent=1)


if __name__ == "__main__":
    main()
