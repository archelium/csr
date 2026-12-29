"""CSR's own reader of r_displayinfo's position lines, on pictures drawn here with its letters."""
import math
import os
import random
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import sc_screen  # noqa: E402
import sc_where  # noqa: E402
import sc_zonetext as z  # noqa: E402

SHIP = "Zone: RSI_Zeus_ES_1023098495191 Pos: -2.18m 8.14m -0.12m"
CAM = "CamDir: -165 -28   62 FOV: 72 Focal: 3.00 FStop: 64.0"
SPOT = (-702.5613, -147.0843, -701.4838)


def star_of(ground, body="Nyx I", turn=0.):
    c, s = math.cos(turn), math.sin(turn)
    at = [v * 1e6 for v in sc_where.BODIES[body]["c"]]
    return at[0] + ground[0] * c - ground[1] * s, at[1] + ground[0] * s + ground[1] * c, at[2] + ground[2]


def km(v):
    return " ".join("%.4fkm" % q for q in v)


def draw(lines, back=lambda x, y: 20, scale=1., second=None, change=lambda v: v, w=1000, h=230):
    """A corner, BGRX. lines: [text] from the second line on. second: other lines lying over them, half and half."""
    look = z.look_at(scale)
    px = [[back(x, y) for x in range(w)] for y in range(h)]
    cover = [[[0., 0.] for _ in range(w)] for _ in range(h)]
    for text, part in ((lines, .5 if second else 1.), (second or [], .5)):
        for n, t in enumerate(text, 1):
            line = z.Line(None, look, w - z.EDGE * scale, math.floor((z.TOP + z.PITCH * n) * scale + .5))
            for k, c in enumerate(reversed(t)):
                if c not in z.FONT or c == " ":
                    continue
                x, qx, y, qy = line.place(k)
                ink, shade, _ = look.letter(c, qx, qy)
                for i, (a, b) in enumerate(zip(ink, shade)):
                    if (a or b) and 0 <= x + i % look.wide < w:
                        q = cover[y + i // look.wide][x + i % look.wide]
                        q[0] += a * part
                        q[1] += b * part
    out = bytearray()
    for r, cs in zip(px, cover):
        for v, (a, b) in zip(r, cs):
            a, b = min(1., a), min(1., b)
            v = max(0, min(255, round(change(255 * a + 5 * b + v * max(0., 1 - a - b)))))
            out += bytes((v, v, v, 0))
    return bytes(out), w, h


def corner(ground, name="nyx1", body="Nyx I", stars=True):
    s = km(star_of(ground, body))
    return [CAM, SHIP, "Zone: %s Pos: %s" % (name, km(ground))] + (["Zone: SolarSystem_990 Pos: " + s, "Zone: Root Pos: " + s] if stars else [])


def noisy(low, high, seed=1):
    r = random.Random(seed)
    v = [[r.randint(low, high) for _ in range(140)] for _ in range(40)]
    return lambda x, y: v[y // 6][x // 8]


class ReadTests(unittest.TestCase):
    def read(self, pic, screen=(3840, 2160), near=("Nyx I",), scale=1.):
        return z.read(*pic, screen, near, scale)[0]

    def right(self, e, ground=SPOT):
        self.assertIsNotNone(e)
        for a, b in zip(e["ground"], ground):
            self.assertAlmostEqual(a, b, delta=e["err"])
        for a, b in zip(e["pos"], star_of(ground)):
            self.assertAlmostEqual(a * 1e6, b, delta=e["pos_err"])

    def test_every_background(self):
        for name, back in (("night", noisy(0, 40)), ("forest", noisy(30, 160)), ("sky", noisy(215, 235)), ("snow", noisy(200, 255)), ("white", lambda x, y: 255)):
            with self.subTest(name):
                e = self.read(draw(corner(SPOT), back))
                self.right(e)
                self.assertEqual((e["body"], e["err"], e["cam"]), ("Nyx I", .001, (-165, -28, 62)))

    def test_brighter_pictures(self):
        for name, f in (("+30%", lambda v: v * 1.3), ("gamma", lambda v: 255 * (max(0, v) / 255) ** .6), ("contrast", lambda v: 128 + (v - 128) * 1.4)):
            for back in (noisy(0, 60), noisy(190, 230)):
                with self.subTest(name):
                    self.right(self.read(draw(corner(SPOT), back, change=f)))

    def test_other_sizes_are_found(self):
        pic = draw(corner(SPOT), noisy(0, 60), 2 / 3, w=700, h=172)
        e, size = z.read(*pic, (2560, 1440), ("Nyx I",))
        self.right(e)
        self.assertAlmostEqual(size, 2 / 3, delta=.001)
        # the same size on a small screen
        self.assertEqual(z.read(*draw(corner(SPOT), noisy(0, 60)), (1920, 1080), ("Nyx I",))[1], 1.)

    def test_a_1080p_screen(self):
        """13 px a line is the size without any enlargement, 19.5 px at 2160. In full screen and in a window."""
        for screen in ((1920, 1080), (1920, 1017), (1600, 900)):
            for size in (2 / 3, 5 / 6, 1.):
                with self.subTest(screen=screen, size=size):
                    e, got = z.read(*draw(corner(SPOT), noisy(0, 60), size, w=round(1000 * size), h=round(230 * size)), screen, ("Nyx I",))
                    self.right(e)
                    self.assertAlmostEqual(got, size, delta=.001)

    def test_a_size_nobody_expects_is_measured_once(self):
        pic, screen = draw(corner(SPOT), noisy(0, 60), .72, w=720, h=200), (1920, 1079)
        self.addCleanup(z._FOUND.clear)
        self.addCleanup(z._TRIED.clear)
        self.assertIsNone(z.read(*pic, screen, ("Nyx I",))[0])
        self.assertAlmostEqual(z.find(*pic, screen), .72, delta=.002)
        self.right(z.read(*pic, screen, ("Nyx I",))[0])
        self.assertIsNone(z.find(*pic, screen))
        empty = draw([], w=720, h=200)
        for _ in range(4):
            self.assertIsNone(z.find(*empty, (1000, 700)))
        self.assertEqual(z._TRIED[1000, 700], 3)

    def test_two_pictures_on_top_of_each_other_cut_the_number(self):
        a, b = (-702.5613, -147.0843, -701.4838), (-702.5688, -147.0792, -701.4871)
        e = self.read(draw(corner(a), second=corner(b)))
        self.assertGreaterEqual(e["err"], .01)
        self.right(e, a)
        self.right(e, b)
        # a whole number in between is no number
        self.assertIsNone(self.read(draw(corner((-702.9, -147.9, -701.9), stars=False), second=corner((-706.9, -142.9, -705.9), stars=False))))

    def test_more_zones_inside_a_building(self):
        lines = corner(SPOT)
        lines[2:2] = ["Zone: room_%d Pos: 1.10m 2.41m 3.80m" % n for n in range(4)]
        self.right(self.read(draw(lines, h=270)))

    def test_deep_space(self):
        s = (-13413267.6707, -23297693.0070, -35.2057)
        e = self.read(draw([CAM, SHIP, "Zone: SolarSystem_990401166073 Pos: " + km(s), "Zone: Root Pos: " + km(s)]))
        self.assertEqual((e["ground"], e["body"]), (None, None))
        for a, b in zip(e["pos"], s):
            self.assertAlmostEqual(a * 1e6, b, places=3)

    def test_a_planets_line_alone(self):
        e = self.read(draw(corner(SPOT, stars=False)))
        self.assertEqual((e["pos"], e["body"], e["err"]), (None, "Nyx I", .01))
        for body, b in sc_where.BODIES.items():
            if body in ("Daymar", "Hurston", "ArcCorp"):
                g = (.6 * b["r"], -.8 * b["r"], 1.5)
                e = self.read(draw(corner(g, b["code"], body, stars=False)), near=())
                self.assertEqual(e and e["body"], body)

    def test_lines_that_do_not_fit_each_other(self):
        lines = corner(SPOT)
        lines[-1] = lines[-1].replace("-701.4838", "-707.4838")
        self.right(self.read(draw(lines)))                      # the star system's two differ, the planet's says which is right
        self.assertIsNone(self.read(draw(lines[:2] + lines[3:]), near=()))      # without it nobody can tell
        lines = corner(SPOT)
        lines[2] = lines[2].replace("-701.4838", "-707.4838")
        self.assertIsNone(self.read(draw(lines))["ground"])     # the planet's is another place

    def test_nothing_there(self):
        for back in (lambda x, y: 0, lambda x, y: 255, noisy(0, 255)):
            self.assertEqual(z.read(*draw([], back), (3840, 2160)), (None, None))


class WiringTests(unittest.TestCase):
    """Windows' recognition is only asked when the own reader finds no line."""

    class Eye:
        def __init__(self):
            self.n = 0

        def read(self, w, h, raw, grow=1):
            self.n += 1
            return []

    def look(self, pic, first=None):
        raw, w, h = pic
        eye = self.Eye()
        win = lambda: (0, 0, 3840, 2160)        # noqa: E731

        def shot(x, y, cw, ch, tw, th):
            row = b"\x00" * (4 * (tw - w))
            rows = [row + raw[k * w * 4:(k + 1) * w * 4] for k in range(min(h, th))]
            return b"".join(rows) + b"\x00" * (4 * tw * (th - len(rows)))
        return sc_screen.look_where(eye, ("Nyx I",), first, win, shot), eye.n

    def test_own_reader_first(self):
        (what, e, first), asked = self.look(draw(corner(SPOT)))
        self.assertEqual((what, e["body"], first, asked), ("text", "Nyx I", ("own", 1.), 0))
        self.assertEqual(self.look(draw(corner(SPOT)), first)[1], 0)

    def test_windows_when_no_line_is_found(self):
        (what, e, _), asked = self.look(draw([]), ("own", 1.))
        self.assertEqual((what, e, asked), ("none", None, len(sc_screen.WHERE_CUTS)))

    def test_a_coarse_reading_does_not_turn_the_planet(self):
        got = []

        class Turns:
            def measure(self, *a):
                got.append(a)

            def angle(self, *a):
                return None
        r = sc_screen.Reader(lambda: True, lambda: {}, None, turns=Turns())
        e = {"pos": tuple(v / 1e6 for v in star_of(SPOT)), "ground": SPOT, "body": "Nyx I", "err": .01, "pos_err": .1}
        r.exact(1., "a", e)
        self.assertEqual(got, [])
        r.exact(2., "a", dict(e, err=.001, pos_err=.001))
        self.assertEqual(len(got), 1)


if __name__ == "__main__":
    unittest.main()
