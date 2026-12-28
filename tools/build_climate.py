"""Builds sc_climate.py, the climate map's temperature at every place on Nyx I. Needs numpy and Pillow.

The map is nyx1_hum_temp, green, 0 to 255 for the planet's own range of -10 to 40 C, read between its pixels.
The folder is the one build_planet_maps.py works on: tools/dds.py and extract/Data/Textures/planets/global in it.

  py -3.10 tools/build_climate.py D:/SC-Extract/planets
"""
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))
import sc_biomes  # noqa: E402
import sc_poi_data as poi  # noqa: E402

BODY, LOW, HIGH = "Nyx I", -10, 40
MAP = "extract/Data/Textures/planets/global/nyx/nyx1/nyx1_hum_temp.dds"
TOP_KM = 6                      # the formula is checked up to 5.6 km

HEAD = '''"""The climate map's temperature at every place, made by tools/build_climate.py from the game's planet files.

AT: {body: (check, values)}, a tenth of a degree C per row of sc_poi_data.PLACES[body], None above the ground.
It is an average, not the temperature you meet. That one comes from sc_csr_weather.py."""
'''


def between(a, lon, lat):
    h, w = a.shape
    x, y = (lon % 360) / 360 * w - .5, (90 - lat) / 180 * h - .5
    i, j = math.floor(x), min(max(math.floor(y), 0), h - 2)
    fx, fy = x - i, min(max(y - j, 0), 1)
    g = lambda p, q: float(a[q, p % w])
    return (g(i, j) * (1 - fx) + g(i + 1, j) * fx) * (1 - fy) + (g(i, j + 1) * (1 - fx) + g(i + 1, j + 1) * fx) * fy


def main(root):
    sys.path.insert(0, os.path.join(root, "tools"))
    import dds
    green = dds.image(os.path.join(root, MAP))[..., 1]
    rows, out = poi.PLACES[BODY], []
    for r in rows:
        x, y, z = r[3:6]
        far = math.hypot(x, y, z)
        if far / 1000 - poi.BODIES[BODY]["r"] > TOP_KM:
            out.append(None)
            continue
        v = between(green, math.degrees(math.atan2(y, x)), math.degrees(math.asin(z / far)))
        out.append(round((LOW + (HIGH - LOW) * v / 255) * 10))
    lines = [", ".join(map(str, out[i:i + 24])) for i in range(0, len(out), 24)]
    with open(os.path.join(HERE, "..", "sc_climate.py"), "w", encoding="utf-8", newline="\n") as fh:
        fh.write(HEAD + f'AT = {{"{BODY}": ({sc_biomes.check(rows)}, [\n    ' + ",\n    ".join(lines) + "])}\n")


if __name__ == "__main__":
    main(sys.argv[1])
