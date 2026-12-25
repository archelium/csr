"""Draws Kestrel's Home Screen icon (180x180) from the page's own logo and writes sc_slate_icon.py. Needs Pillow."""
import base64
import io
import os
import textwrap

from PIL import Image, ImageDraw, ImageFilter

N, K = 180, 4                       # drawn four times as large, then scaled down
S = N * K
OUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "sc_slate_icon.py")


def fade(a, b):
    im = Image.new("RGB", (1, S))
    for y in range(S):
        t = y / (S - 1)
        im.putpixel((0, y), tuple(round(p + (q - p) * t) for p, q in zip(a, b)))
    return im.resize((S, S))


def main():
    z = S * .70 / 104               # the logo is 90 x 110 with its marks from 4 to 107
    at = lambda *p: [((x - 45) * z + S / 2, (y - 55.5) * z + S / 2) for x, y in p]
    im = fade((13, 42, 54), (4, 13, 18))
    mark, grey = Image.new("L", (S, S)), Image.new("L", (S, S))
    d = ImageDraw.Draw(mark)
    d.polygon(at((45, 4), (86, 58), (68, 58), (45, 30), (22, 58), (4, 58)), fill=255)
    (x, y0), (_, y1) = at((45, 90), (45, 104))
    r = 3 * z
    d.rounded_rectangle((x - r, y0 - r, x + r, y1 + r), r, fill=255)
    ImageDraw.Draw(grey).polygon(at((45, 44), (70, 78), (52, 78), (45, 68), (38, 78), (20, 78)), fill=255)
    im.paste((91, 209, 230), (0, 0), mark.filter(ImageFilter.GaussianBlur(S * .035)).point(lambda v: v * 2 // 5))
    im.paste(fade((120, 226, 244), (47, 150, 172)), (0, 0), mark)
    im.paste((190, 208, 215), (0, 0), grey)
    b = io.BytesIO()
    im.resize((N, N), Image.LANCZOS).save(b, "PNG", optimize=True)
    rows = "\n".join('    "%s"' % r for r in textwrap.wrap(base64.b64encode(b.getvalue()).decode(), 110))
    with open(OUT, "w", encoding="utf-8", newline="\n") as fh:
        fh.write('"""Kestrel\'s Home Screen icon, 180x180 PNG. Made by tools/make_slate_icon.py."""\nimport base64\n\n'
                 "ICON = base64.b64decode(\n%s)\n" % rows)
    print(len(b.getvalue()), "bytes")


if __name__ == "__main__":
    main()
