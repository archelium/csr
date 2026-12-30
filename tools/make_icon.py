#!/usr/bin/env python3
"""Draw the CSR ship-chevron mark and save it as csr.ico (multi-size).

DEVELOPER TOOL — not part of the app, and not needed to build or run it. CSR itself
is standard-library only; this script is the one thing in the repo that needs a
package (Pillow), which is why it lives in tools/ rather than beside the source.
The generated csr.ico is committed, so a fresh clone builds an exe without ever
running this. Re-run it only to change the mark:

    pip install pillow
    python tools/make_icon.py           # writes csr.ico + csr_icon.png at the repo root

Mirrors the SVG mark in sc_csr_steel.py (viewBox 0 0 90 110): a copper chevron over a
steel one, each lit on the left and shaded on the right, and a copper drop. Below
32 px the drop is left out and the chevrons fill the square.
"""
import os

from PIL import Image, ImageDraw

COPPER_L = ("#f6b78d", "#d57a42")
COPPER_R = ("#cf7038", "#8c421d")
STEEL_L = ("#d3dbe2", "#97a3ae")
STEEL_R = ("#8f9ba6", "#586370")

# outline, then its colors from top to bottom
PARTS = [
    ([(45, 4), (45, 30), (22, 58), (4, 58)], COPPER_L),
    ([(45, 4), (86, 58), (68, 58), (45, 30)], COPPER_R),
    ([(45, 44), (45, 68), (38, 78), (20, 78)], STEEL_L),
    ([(45, 44), (70, 78), (52, 78), (45, 68)], STEEL_R),
]
DROP = (42.6, 88.5, 47.4, 105.5)


def _rgb(c):
    return tuple(int(c[i:i + 2], 16) for i in (1, 3, 5))


def draw_mark(img, scale, ox, oy, drop=True):
    """Draw the mark on `img`, its 90x110 box scaled by `scale` with the corner at ox, oy."""
    def fill(shape, colors, y0, y1):
        mask = Image.new("L", img.size)
        shape(ImageDraw.Draw(mask))
        a, b = _rgb(colors[0]), _rgb(colors[1])
        strip = Image.new("RGB", (1, img.size[1]))
        for y in range(img.size[1]):
            t = min(1.0, max(0.0, ((y - oy) / scale - y0) / (y1 - y0)))
            strip.putpixel((0, y), tuple(round(a[i] + (b[i] - a[i]) * t) for i in range(3)))
        img.paste(strip.resize(img.size), (0, 0), mask)

    for pts, colors in PARTS:
        px = [(ox + x * scale, oy + y * scale) for x, y in pts]
        ys = [y for _, y in pts]
        fill(lambda d: d.polygon(px, fill=255), colors, min(ys), max(ys))
    if drop:
        x0, y0, x1, y1 = DROP
        box = [ox + x0 * scale, oy + y0 * scale, ox + x1 * scale, oy + y1 * scale]
        fill(lambda d: d.rounded_rectangle(box, (x1 - x0) / 2 * scale, fill=255), COPPER_R, y0, y1)


def render(size, supersample=8):
    """Render the mark centered on a transparent square canvas of `size` px."""
    S = size * supersample
    img = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    small = size < 32
    x0, y0, x1, y1 = 4, 4, 86, (78 if small else DROP[3])
    pad = 0 if small else 0.055
    scale = S * (1 - 2 * pad) / max(x1 - x0, y1 - y0)
    draw_mark(img, scale, (S - (x0 + x1) * scale) / 2, (S - (y0 + y1) * scale) / 2, drop=not small)
    return img.resize((size, size), Image.LANCZOS)


def render_test(size):
    """A test copy's icon: the mark with a white T on magenta, the color of sc_test_mark.COLOR."""
    img = render(size)
    d, n = ImageDraw.Draw(img), size
    a = n - round(n * .58)
    d.rectangle([a, a, n - 1, n - 1], fill="#d4009a")
    w = n - a                               # whole pixels, or the T is a blur at 16
    bar, m = max(2, round(w * .2)), max(1, round(w * .16))
    d.rectangle([a + m, a + m, n - 1 - m, a + m + bar - 1], fill="white")
    stem = bar + (w - bar) % 2
    x = a + (w - stem) // 2
    d.rectangle([x, a + m, x + stem - 1, n - 1 - m], fill="white")
    return img


def main():
    # Always write to the repo root, not the working directory — this script lives in
    # tools/ but csr.spec expects csr.ico beside the source.
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    sizes = [256, 128, 64, 48, 32, 24, 16]     # largest first = base
    imgs = [render(s) for s in sizes]
    ico = os.path.join(root, "csr.ico")
    png = os.path.join(root, "csr_icon.png")
    # write every distinct-size render into the ICO (base + appended)
    imgs[0].save(ico, format="ICO", append_images=imgs[1:],
                 sizes=[(s, s) for s in sizes])
    test = [render_test(s) for s in sizes]
    test[0].save(os.path.join(root, "csr_test.ico"), format="ICO", append_images=test[1:], sizes=[(s, s) for s in sizes])
    render(256).save(png, format="PNG")
    print("wrote %s + %s (sizes: %s)" % (ico, png, sizes))


if __name__ == "__main__":
    main()
