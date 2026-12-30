"""Reads the position lines of r_displayinfo off the picture, without Windows' text recognition.

The game draws them in one fixed-width font, right-aligned, always at the same place: line n starts TOP + n * PITCH down, a
letter is CELL wide, all at 3840 x 2160. So nothing has to be searched for, only which letter fits its place best.

A letter is white with a dark shadow at its lower right. What a place should look like with a letter in it follows from how
bright the picture behind it is: on a dark picture the white tells the letters apart, on a white sky the shadow does.
Two pictures of a moving number lie on top of each other at its end. Such a digit is none, the number stops before it and says
how exact it is. Only the letters used here are in FONT.

Pure functions, a picture in, numbers out. sc_screen.py takes the picture and decides what a place is worth."""
import math

import sc_where

CELL, PITCH, TOP, EDGE = 11.25, 19.5, 10, 9     # pixels at 3840 x 2160: letter, line, first line, right border
ROWS, COLS, CAP = 18, 13, 3                     # a letter's raster, its capitals start in row CAP
SHADE = 1.0                                     # the shadow: one pixel down and right
FONT = {
    '0': ("0000100000000000000000000000003676200000004efffe2000000de002ec000005f30008f20000af00004f60000dd05702f80000ec0ef01f900"
          "00ec06502f90000cd00003f700009f00005f500003f5000af000000bf506f800000029efe80000000000000000000000000000000000000000000"),
    '1': ("000000000000000000000000000002468300000001feff600000000b32f400000000000f400000000002f400000000002f400000000002f400000"
          "000002f400000000002f400000000002f400000000002f400000000324f603000000fffffff000000000000000000000000000000000000000000"),
    '2': ("00000000000000000000000000000467740000000bfffefb000000a70004f800000000000ce02000000000bf01000000001f90000000000bf0000"
          "0000008f40000000007f40000000006f60000000007f60000000005f90002200000cfefefef000000000000000000000000000000000000000000"),
    '3': ("00000000000000000000000000002567630000000cffeff9000000520009f300000000000f600000000005f4000000069ad8000000009eff50000"
          "00000007f600000000000bd00000000000af00000000000dc00003b6214cf4000019defec50000000000000000000000000000000000000000000"),
    '4': ("000000000000000000000000000000003850000000000bfb0000000007cfc000000000f3ec00000000ad0fb00000004f30fc0000000f800fc0000"
          "008e000fc000002f6020fb000005ffffffff9000243342fd40000000000fc00000000000fc0000000000000000000000000000000000000000000"),
    '5': ("000000000000000000000000000008777784000000feeedf6000010f700000000000f702000000010f804200000000feefe9000000090009f8020"
          "00000000cf000000000007f000000000008f00000000000df00000c9222af5000009eefec50000000000000000000000000000000000000000000"),
    '6': ("0000000000000000000000000000001577500000000dffdf3000000bf50010000003f600000000208f00321000030ce5dfed500030dff400df000"
          "20bf60002f70020af20000fb00207f30000fb00002f70003f700000bf503df00000009efec2000000000000000000000000000000000000000000"),
    '7': ("00000000000000000000000000006777777700000ceeeeefd00000000000f500000000008f00000000000fa00000000005f50000000000af00000"
          "000000ea00000000005f20000000000cd00000000002f600000000009f20000000000dd0000000000000000000000000000000000000000000000"),
    '8': ("0000000000000000000000000000003776300000006ffeff6000002fb000cf000004f60004f000002f80007f0000005d98ae50000000cfffc0000"
          "003fa0009f200009f00000fa0000bf00000fd00009f20001fa00003fd203ef0000004befeb3000000000000000000000000000000000000000000"),
    '9': ("0000000000000000000000000000004676100000009fefff0000003f9003fd00000bf00009f30000ed00006f60000de00007f800007f0000cf900"
          "000de86bbf90000008de83f700000000006f40000000000cf0000008212bf4000000ceffc50000000000000000000000000000000000000000000"),
    '-': ("000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000"
          "0004eeee000000004ffff000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000"),
    '.': ("000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000"
          "00000000000000000000000000000000000000000000ef20000000000ef20000000000ef200000000000000000000000000000000000000000000"),
    ' ': ("000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000"
          "000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000"),
    'k': ("00000000000000000000000000000f900000000000f800000000000f800000000000f80006c400000f8006f7000000f807f70000000f85f600000"
          "000fdef300000000ff5de00000000f904f90000000f8007f5000000f8000cf100000f80003fb00000000000000000000000000000000000000000"),
    'm': ("0000000000000000000000000000000000000000000000000000000000000000006c6b819b300008fddfdcfd00007f40fd08f00007f30fa07f100"
          "07f20fa07f20007f20fa07f20007f20fa07f20008f20fa07f20007f20fa07f20007f20fa07f200000000000000000000000000000000000000000"),
    ':': ("00000000000000000000000000000000000000000000000000000000000000000000000000000000000ef10000000000ef00000000000ef000000"
          "00000000000000000000000000000000000000000000ac00000000000ef00000000000ef000000000000000000000000000000000000000000000"),
    '_': ("000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000"
          "000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000000"),
    'Z': ("00000000000000000000000000006877777850000bfeeeeef90000000000bf20000000006f70000000000fc0000000000af20000000005f600000"
          "00000ec00000000008f20000000004f70000000000ed00000000007f40202200000bfefefef900000000000000000000000000000000000000000"),
    'o': ("0000000000000000000000000000000000000000000000000000000000000000000005aba400000008fdcdf6000003f9000bf20000bf20004f700"
          "00fd00002fa0000fc00002fa0000de00003f900008f40007f500000ef405fd0000003befea2000000000000000000000000000000000000000000"),
    'n': ("0000000000000000000000000000000000000000000000000000000000000000000aa28ba3000000ddcdcfc000000cf7007f400000de2000f7000"
          "00dd0000f700000dd0000f700000dd0000f700000dd0000f700020dd0000f700000dd0000f7000000000000000000000000000000000000000000"),
    'e': ("0000000000000000000000000000000000000000000000000000000000000000000007ab700000002deccec000000cd2002f700004f50000ae000"
          "06feeeeeff00007f500000000005f500000000002eb000002000007fa3249f0000005befec9000000000000000000000000000000000000000000"),
    's': ("0000000000000000000000000000000000000000000000000000000000000000000004aba720000005fccce8000000fc00023000000fb00000000"
          "0008fb863000000004aefe600000000003fd00000000000af000000f4215fa000000bdfeea0000000000000000000000000000000000000000000"),
    'R': ("00000000000000000000000000006877750000030dfdeffd000030ee0005f900030ee0000cf00030ee0000bf00030ee0004f900030dfdeefa0000"
          "30df89af6000030ee0008f100030ee0000fa00030ee00008f00030ee00001f90030ee00000bf00000000000000000000000000000000000000000"),
    'S': ("0000000000000000000000000000004676500000009feeffb000005f80006800000de00000000000de000000000006fb630000000009ffff40000"
          "0000158cf800000000000cf000000000009f00000300000af00000ec3207fb000007beffd90000000000000000000000000000000000000000000"),
    'l': ("00000000000000000000000000006fefc00000000000fb00000000000fc00000000000fc00000000000fc00000000000fc00000000000fc000000"
          "00000fc00000000000fc00000000000fc00000000000ed000000000009f402000000000bffe000000000000000000000000000000000000000000"),
    't': ("00000000000000000000000000000004200000000002f900000000003f9000000008ccfdbcb000009ccfebcb00000002f900000000103f9000000"
          "00003f900000000003f900000000003f900000000002f900000000000fd122000000006deee000000000000000000000000000000000000000000"),
    'a': ("0000000000000000000000000000000000000000000000000000000000000000000038bb940000000fddcdf600000060000af000000000004f200"
          "0006ceffff300005fb3205f30000bf20006f30000bf0000cf400007f903bef4000009efea5f300000000000000000000000000000000000000000"),
    'r': ("000000000000000000000000000000000000000000000000000000000000000000002f22aba4000003f5fcbea000103fc60003000002f80000000"
          "0002f400000000002f200000000002f200000000002f200000000002f200000000002f20000000000000000000000000000000000000000000000"),
    'y': ("0000000000000000000000000000000000000000000000000000000000000000004b500003b50002eb00007f20000ad2000cb000003f5003f4000"
          "000cb00bc00000006f22f900000002d96f300000000aecd0000000005ff50000000000ee00000000000f900000000007f4000000009bec0000000"),
    'x': ("00000000000000000000000000000000000000000000000000000000000000000009c00004e000004f7002f90000007f20cf00000000bf3f00000"
          "00002ff70000000002ff6000000000af7f000000007f30ee0000003f9003f800000de00006f400000000000000000000000000000000000000000"),
    'p': ("0000000000000000000000000000000000000000000000000000000000000000000aa29b92000020eedecef000010df8000fa00010df00009f000"
          "10ee00007f00010ee00006f00000ef00008f00000df2000df00010dfe308f500010ed5efe8000010ee00000000020ee00000000000ee000000000"),
    'b': ("00000000000000000000000000007f000000000005f000000000005f000000000005f07ba40000005f9fbef5000005fb000cf000005f40003f500"
          "005f00000f900005f00000f900005f20002f700005f80206f200005fd704fb020005f4eef90000000000000000000000000000000000000000000"),
    'c': ("00000000000000000000000000000000000000000000000000000000000000000000008bb930000004feccdf000001fd00005000007f300000000"
          "00cf00000000010de00000000000af000000000004f700000000000bf7224d00000017dffe9000000000000000000000000000000000000000000"),
    'd': ("0000000000000000000000000000000000f700000000000f500000000000f50000004ab70f5000005febf9f500000fc000bf500005f30004f5000"
          "09f00000f500009f00000f500007f20002f500002f60208f500020bf407df50000009fee4f5000000000000000000000000000000000000000000"),
    'f': ("00000000000000000000000000000005dfef00000000fd00000000002f8000000208cbfdabb000209dcfdbcc00000001f800000000002f8000000"
          "00002f800000000002f800000000002f800000000002f800000000002f800000000002f8000000000000000000000000000000000000000000000"),
    'P': ("00000000000000000000000000007777750000000ffeefff000000fc0004fd00000fc0000af20000fc00009f20000fc0000bf00000fc0009fb000"
          "00ffffeda000000fd21100000000fc00000000000fc00000000000fc00000000000fc000000000000000000000000000000000000000000000000"),
    'C': ("0000000000000000000000000000000467520000000aefefe0000008e70029000002f800000000008e30000000000bd20000000000dd100000000"
          "00cd20000000000ad200000000007f400000000000ea000000000006fa325d00000006cefea000000000000000000000000000000000000000000"),
    'i': ("00000000000000000000000000000006f200000000005f0000000000000000000000bbbd200000000bbdf200000000006f000000000006f000000"
          "000006f000000000006f000000000007f000000000007f000000000208f20200000afdfffef000000000000000000000000000000000000000000"),
    'D': ("00000000000000000000000000007777630000020ffefef8000020fc0007f700020fc0000af20020fc00005f50020fc00002f70020fc00000f800"
          "20fc00000f80020fc00002f70020fc00006f40020fc0000cf00020fd124bf300020ffefeb40000000000000000000000000000000000000000000"),
    'F': ("000000000000000000000000000009777777400000feeeeee700000f900000000000f900000000000f900000000000fc78887000000feffffe000"
          "000f900000000000f900000000000f900000000000f900000000000f900000000000f900000000000000000000000000000000000000000000000"),
    'O': ("000000000000000000000000000000576300000000cffff7000000af500af300005ea0000f80000af60000cc0000cf40000be0000ef30000af000"
          "0df30000af0000cf40000be00009f70000db00003eb0003f6000007f803ed00000008dfeb30000000000000000000000000000000000000000000"),
    'V': ("00000000000000000000000000058100000850008f400003f80001f700008f30000fc0000bf000009f0000fb000000f2002f3000000f9007f0000"
          "000af10eb00000005f30f500000000f46f200000010f7cf000000000adfa0000000000ef300000000000000000000000000000000000000000000"),
}

DIGITS, DARK, NOISE = "0123456789", 6, 9.       # DARK: how bright the shadow is, NOISE: of a flat pixel, both of 255
BLUR, SURE, FITS, THIN = 6., 20., .5, 5        # BLUR: how much better two digits on top of each other have to fit, SURE: the best than the next


class Look:
    """How the letters look at one size: scale 1 is 3840 x 2160. Kept between looks."""

    def __init__(self, scale):
        self.s, self.cell, self.pitch = scale, CELL * scale, PITCH * scale
        self.wide, self.high = math.ceil(self.cell) + 1, math.ceil(13.6 * scale) + 1      # a letter's window, from half a row over its capitals
        self.made, self.row = {}, {}
        self.fine = 4 if scale > .7 else 8              # steps of a pixel a letter can stand at, small ones need more

    def ink(self, c, fx, fy):
        """How much of each pixel of the window a letter covers, 0 to 1, at a quarter of a pixel right and down."""
        g, s = FONT[c], self.s
        n = 1 if s > .95 else 2 if s > .6 else 3
        out = []
        for y in range(self.high):
            for x in range(self.wide):
                a = 0
                for j in range(n):
                    v = (y + (j + .5) / n - fy) / s + CAP - .5
                    v0 = math.floor(v)
                    q = v - v0
                    for i in range(n):
                        u = (x + (i + .5) / n - fx) / s - .5
                        u0 = math.floor(u)
                        p = u - u0
                        for yy, wy in ((v0, 1 - q), (v0 + 1, q)):
                            if wy and 0 <= yy < ROWS:
                                for xx, wx in ((u0, 1 - p), (u0 + 1, p)):
                                    if wx and 0 <= xx < COLS:
                                        a += wy * wx * int(g[yy * COLS + xx], 16)
                out.append(min(1., a / (15 * n * n)))
        return out

    def letter(self, c, qx, qy):
        """(white, dark, see-through) of each pixel, at qx and qy steps of a pixel."""
        key = (c, qx, qy)
        if key not in self.made:
            a = self.ink(c, qx / self.fine, qy / self.fine)
            b = self.ink(c, qx / self.fine + SHADE * self.s, qy / self.fine + SHADE * self.s)
            self.made[key] = a, [(1 - p) * q for p, q in zip(a, b)], [(1 - p) * (1 - q) for p, q in zip(a, b)]
        return self.made[key]

    def model(self, c, qx, qy, spread, white, dark):
        """(what the letter gives, share of the background, weight of each pixel, cost of the weights), and the same thinned out."""
        key = (c, qx, qy, spread, white, dark)
        if key not in self.row:
            if len(self.row) > 6000:
                self.row.clear()
            a, k, v = self.letter(c, qx, qy)
            var = [NOISE ** 2 + (.12 * white * 4 * p * (1 - p)) ** 2 + (q * spread) ** 2 for p, q in zip(a, v)]
            m, w, z = [white * p + dark * q for p, q in zip(a, k)], [1 / q for q in var], [math.log(q) for q in var]
            self.row[key] = (m, v, w, sum(z)), (m[::THIN], v[::THIN], w[::THIN], sum(z[::THIN]))
        return self.row[key]


class Picture:
    """The darkest channel of the corner, top right. rows: bytes from the top."""

    def __init__(self, raw, w, h, wide=None):
        self.w, self.h, self.x0 = w, h, max(0, w - (wide or w))
        self.rows, self.raw = {}, raw

    def __getitem__(self, y):
        if y not in self.rows:
            a = self.raw[(y * self.w + self.x0) * 4:(y * self.w + self.w) * 4]
            self.rows[y] = bytes(map(min, a[0::4], a[1::4], a[2::4]))
        return self.rows[y]

    def cut(self, x, y, w, h):
        """A window as one list, pixels outside are None's place: the nearest one."""
        out, n = [], self.w - self.x0
        x -= self.x0
        for k in range(y, y + h):
            r = self[max(0, min(self.h - 1, k))]
            if 0 <= x and x + w <= n:
                out += r[x:x + w]
            else:
                out += [r[max(0, min(n - 1, i))] for i in range(x, x + w)]
        return out


def _cost(px, b, model):
    m, v, w, z = model
    return z + sum([q if (q := (p - i - b * j) ** 2 * k) < 40. else 40. for p, i, j, k in zip(px, m, v, w)])


class Line:
    """One line of text: cell 0 is its last letter. white, dark: how bright its letters and shadows are."""

    def __init__(self, pic, look, right, top, white=250, dark=DARK):
        self.p, self.k, self.right, self.top, self.white, self.dark, self.seen = pic, look, right, top, white, dark, {}

    def place(self, n):
        f = self.k.fine
        q, t = round((self.right - (n + 1) * self.k.cell) * f), round(self.top * f)
        return q // f, q % f, t // f, t % f

    def behind(self, n):
        """(brightness, spread) of the picture behind a letter, from the free rows over and under it."""
        s = self.k.s
        x, _, y, _ = self.place(n)
        a = self.p.cut(x - 2, y - max(2, round(4 * s)), self.k.wide + 4, max(1, round(3 * s)))
        a += self.p.cut(x - 2, y + math.ceil(13.4 * s) + 1, self.k.wide + 4, max(1, round(2 * s)))
        a.sort()
        a = a[len(a) // 10:len(a) - len(a) // 10]
        m = sum(a) / len(a)
        return m, (sum((v - m) ** 2 for v in a) / len(a)) ** .5

    def window(self, n):
        """What the letters at a place are compared with: ((the pixels, background, its place in the raster, spread), ...)."""
        if n not in self.seen:
            x, qx, y, qy = self.place(n)
            b, sp = self.behind(n)
            sp = next((q for q in (5, 10, 20, 40, 70) if sp * 1.3 < q), 100)
            self.seen[n] = self.p.cut(x, y, self.k.wide, self.k.high), b, qx, qy, sp
        return self.seen[n]

    def costs(self, n, letters):
        """[(cost, letter)], best first: how badly each letter explains the pixels at a place. All of them on every fifth pixel,
        those that can still win on every one."""
        px, b, qx, qy, sp = self.window(n)
        full, get = len(letters) < 4, self.k.model
        out = [(_cost(px if full else px[::THIN], b, get(c, qx, qy, sp, self.white, self.dark)[0 if full else 1]), c) for c in letters]
        out.sort()
        if not full:
            keep = [c for z, c in out[:4] if z < out[1][0] + 25]
            out = sorted((_cost(px, b, get(c, qx, qy, sp, self.white, self.dark)[0]), c) for c in keep)
            if self.misfit(n, out[0][1], out[0][0]) > FITS:         # none of them is it: all of them after all
                out = sorted(out + [(_cost(px, b, get(c, qx, qy, sp, self.white, self.dark)[0]), c) for c in letters if c not in keep])
        return out

    def two(self, n, a, c):
        """The cost of two letters lying on top of each other."""
        px, b, qx, qy, sp = self.window(n)
        (m1, v1, w1, z1), (m2, v2, w2, z2) = (self.k.model(q, qx, qy, sp, self.white, self.dark)[0] for q in (a, c))
        return _cost(px, b, ([(p + q) / 2 for p, q in zip(m1, m2)], [(p + q) / 2 for p, q in zip(v1, v2)],
                             [(p + q) / 2 for p, q in zip(w1, w2)], (z1 + z2) / 2))

    def misfit(self, n, c, cost):
        """How far a letter is from explaining its pixels, 1 is as expected."""
        _, _, qx, qy, sp = self.window(n)
        m, _, _, z = self.k.model(c, qx, qy, sp, self.white, self.dark)[0]
        return (cost - z) / len(m)

    def digit(self, n, also=""):
        """(letter, how sure) at a place, (None, 0) when two digits lie on top of each other or two fit alike."""
        got = self.costs(n, DIGITS + also)
        best, bad = got[0][1], self.misfit(n, got[0][1], got[0][0])
        sure = (got[1][0] - got[0][0]) / max(1., bad)       # where nothing fits well a small lead says little
        if best in DIGITS and bad > FITS:
            top = [c for _, c in self.costs(n, DIGITS)[:4]] if len(got) < 4 else [c for _, c in got[:4] if c in DIGITS]
            if any(self.two(n, a, c) - BLUR < got[0][0] for i, a in enumerate(top) for c in top[:i]):
                return None, 0
        return (best, sure) if sure > SURE else (None, sure)


    def lock(self, ends=("m",), reach=1.25):
        """Move the grid to where the last letters fit best, a quarter of a pixel at a time. ends: what they can be, the last one
        first. How much better they fit than no letters."""
        s, best, seen = max(1, round(4 * self.k.s ** .5)) / 4, None, {}
        r0, t0 = self.right, self.top

        def cost(dx, dy):
            if (dx, dy) not in seen:
                self.right, self.top, self.seen = r0 + dx, t0 + dy, {}
                seen[dx, dy] = sum(self.costs(n, c)[0][0] for n, c in enumerate(ends))
            return seen[dx, dy]
        best = min((cost(dx, dy), dx, dy) for dx in (-s, 0, s) for dy in (-.5, .5))
        step, e = True, 1 / self.k.fine
        while step:
            step = False
            for dx, dy in ((-e, 0), (e, 0), (0, -2 * e), (0, 2 * e)):
                q = best[1] + dx, best[2] + dy
                if max(map(abs, q)) <= reach and cost(*q) < best[0]:
                    best, step = (cost(*q),) + q, True
        self.right, self.top, self.seen = r0 + best[1], t0 + best[2], {}
        return sum(self.costs(n, " ")[0][0] for n in range(len(ends))) - best[0]

    def follow(self, n):
        """Move the grid sideways to the "m" at n: over a whole line a small error of the size adds up."""
        r0, got = self.right, []
        e = 1 / self.k.fine
        for d in (0, -e, e, -2 * e, 2 * e):
            self.right, self.seen = r0 + d, {}
            got.append((self.costs(n, "m")[0][0], abs(d), d))
        self.right, self.seen = r0 + min(got)[2], {}

    def light(self, text):
        """Learn how bright the letters and their shadows are, from a text known to stand at the end of the line."""
        aa = ak = kk = ap = kp = 0
        for n, c in enumerate(reversed(text)):
            x, qx, y, qy = self.place(n)
            b = self.behind(n)[0]
            for p, a, k, v in zip(self.p.cut(x, y, self.k.wide, self.k.high), *self.k.letter(c, qx, qy)):
                p -= b * v
                aa, ak, kk, ap, kp = aa + a * a, ak + a * k, kk + k * k, ap + a * p, kp + k * p
        d = aa * kk - ak * ak
        if d > 1e-6:
            # in steps: the models are kept
            self.white = max(150, min(255, 15 * round((ap * kk - kp * ak) / d / 15)))
            self.dark = max(0, min(110, 10 * round((kp * aa - ap * ak) / d / 10)))

    def number(self, n):
        """(sign, whole digits, decimals known, "km" or "m", the place before it), read from its last letter at n. None when it
        isn't whole: only decimals may be missing."""
        if self.costs(n, "m " + DIGITS)[0][1] != "m":
            return None
        km = self.costs(n + 1, "k" + DIGITS)[0][1] == "k"
        n += 1 + km
        many = 4 if km else 2
        dec = "".join(self.digit(n + many - 1 - i)[0] or "?" for i in range(many)).split("?")[0]
        n += many
        if self.costs(n, "." + DIGITS)[0][1] != ".":       # a dot is little to see on a white sky, but nothing else stands here
            return None
        whole = ""
        for n in range(n + 1, n + 13):
            c = self.digit(n, " -")[0]
            if c is None:
                return None
            if c in " -":
                break
            whole = c + whole
        else:
            return None
        if not whole or len(whole) > 1 and whole[0] == "0" or c == "-" and self.costs(n + 1, " -" + DIGITS)[0][1] != " ":
            return None
        return c == "-", whole, dec, "km" if km else "m", n + (c == "-") + 1

    def says(self, n, text, rivals=DIGITS + "-"):
        """Does the text stand there, its last letter at n?"""
        return all(self.costs(n + i, c + "".join(r for r in rivals if r != c))[0][1] == c for i, c in enumerate(reversed(text)))

    def code(self, n):
        """The planet or moon whose name ends at n, "" for any other name."""
        size = max(map(len, _CODES)) + 1
        got = [{c: self.costs(n + i, c)[0][0] for c in _LETTERS} for i in range(size)]
        low = [min(g.values()) for g in got]
        cost = lambda t: sum(got[i][c] - low[i] for i, c in enumerate(reversed(t)))     # noqa: E731
        best = min(_CODES, key=lambda t: cost(" " + t) / (len(t) + 1))
        return _CODES[best] if cost(" " + best) < SURE * len(best) else ""


_CODES = {b["code"]: n for n, b in sc_where.BODIES.items()}
_LETTERS = "".join(sorted(set("".join(_CODES)) | set("_lmeks ")))


class Num:
    """A number off the display. v in km, exact to err."""

    def __init__(self, sign, whole, dec, unit):
        self.sign, self.whole, self.dec, self.unit = sign, whole, dec, unit
        k = 1 if unit == "km" else .001
        self.err = 10. ** -len(dec) * k
        full = len(dec) == (4 if unit == "km" else 2)
        self.v = (-1 if sign else 1) * (float(whole + "." + (dec or "0")) + (0 if full else .5 * 10. ** -len(dec))) * k

    def short(self):
        return Num(self.sign, self.whole, self.dec[:2], self.unit)

    def same(self, o):
        n = min(len(self.dec), len(o.dec))
        return (self.sign, self.whole, self.unit, self.dec[:n]) == (o.sign, o.whole, o.unit, o.dec[:n])


def scales(w, h):
    """The sizes the text can have on a screen this large, the likeliest first. At 2160 a line is 19.5 px, one and a half times 13:
    as high as the picture, 13 px, or 13 px times a step of Windows' scaling."""
    out = [h / 2160, 2 / 3, 1., w / 3840, 5 / 6, 7 / 6, 4 / 3]
    return [s for i, s in enumerate(out) if .3 < s < 3 and not any(abs(s - q) < .004 for q in out[:i])]


def measure(raw, w, h):
    """The text's size when it is none of scales(), such as a picture the game enlarges to the screen. None without text. Every zone
    line ends with an "m" at the same border: the size with which the first ones stand where they should. Takes a second or two."""
    pic, best = Picture(raw, w, h, min(w, 60)), (0, None)
    for k in range(120):
        s = .42 * 1.0115 ** k
        if (TOP + 3 * PITCH) * s > h:
            break
        look = Look(s)
        fit = _end(pic, look, 2).lock()
        if fit > 2 * SURE:
            fit += _end(pic, look, 3).lock()
            if fit > best[0]:
                best = fit, s
    if best[1] is None:
        return None
    # finer: how far down the lines really stand
    look, up, down, good = Look(best[1]), 0, 0, []
    for n in range(2, 9):
        l = _end(pic, look, n)
        fit = l.lock()
        if fit > 2 * SURE:
            up, down = up + (TOP + PITCH * n) * l.top, down + (TOP + PITCH * n) ** 2
            good.append((fit, n))
    if not good:
        return None
    # and how wide the letters are: with the right size the letters further left still fit
    pic, fits = Picture(raw, w, h, min(w, 400)), []
    for k in range(-6, 7):
        s = up / down * (1 + k * .0015)
        look, cost = Look(s), 0
        for _, n in sorted(good)[-3:]:
            l = _end(pic, look, n)
            l.lock()
            cost += sum(l.costs(i, DIGITS + "-. km")[0][0] for i in range(1, 18))
        fits.append((cost, s))
    return min(fits)[1]


_FOUND, _TRIED = {}, {}


def find(raw, w, h, screen):
    """measure() for a screen on which there is text but read() found no line. Three times at most, then never again: it takes long.
    What it finds read() knows from then on."""
    if screen in _FOUND or _TRIED.get(screen, 0) >= 3 or read(raw, w, h, screen)[1]:
        return None                             # the size is right, the picture was bad
    _TRIED[screen] = _TRIED.get(screen, 0) + 1
    s = measure(raw, w, h)
    if s and zone_rows(Picture(raw, w, h, math.ceil(960 * s)), look_at(s))[1]:
        _FOUND[screen] = s
    return _FOUND.get(screen)


def _end(pic, look, n):
    s = look.s
    return Line(pic, look, pic.w - EDGE * s, math.floor((TOP + PITCH * n) * s + .5))


class Both(Line):
    """Two lines with the same text read as one: what one of them hides the other one shows."""

    def __init__(self, a, b):
        self.a, self.b = a, b

    def follow(self, n):
        self.a.follow(n)
        self.b.follow(n)

    def costs(self, n, letters):
        c = [{c: q.costs(n, c)[0][0] for c in letters} for q in (self.a, self.b)]
        return sorted((c[0][k] + c[1][k], k) for k in letters)

    def two(self, n, a, c):
        return self.a.two(n, a, c) + self.b.two(n, a, c)

    def misfit(self, n, c, cost):
        return max(q.misfit(n, c, q.costs(n, c)[0][0]) for q in (self.a, self.b))


def row(pic, look, n):
    """Line n at its place, or None without an "m" at its end."""
    s = look.s
    l = Line(pic, look, pic.w - EDGE * s, math.floor((TOP + PITCH * n) * s + .5))
    if l.lock() < 2 * SURE:
        return None
    l.light("m")
    return l


def numbers(l):
    """[x, y, z] of Num off a zone line in km and the place before them, None when one of them isn't whole."""
    out, at = [], 0
    while len(out) < 3:
        if out:
            l.follow(at)
        z = l.number(at)
        if z is None or not out and z[3] != "km":
            return None
        out.append(Num(*z[:4]))
        at = z[4]
    return (out[::-1], at) if l.says(at, "Pos:") else None


def zone_rows(pic, look, most=10):
    """How many zone lines there are, and [(planet's name, "root" for the star system or "" for no name, [x, y, z] of Num)] of
    those in km, from the top. The star system's are always the last two."""
    lines, gaps, seen = [], 0, 0
    for n in range(2, most + 2):
        l = row(pic, look, n)
        gaps = 0 if l else gaps + 1
        seen += bool(l)
        if gaps > 1:
            break
        if l and l.costs(1, "k" + DIGITS)[0][1] == "k":
            lines.append(l)
    out = [numbers(l) for l in lines]
    if len(lines) > 1 and None in out[-2:]:
        both = numbers(Both(*lines[-2:]))
        out[-2:] = [both, both]
    far = [q and max(abs(c.v) for c in q[0]) > 1e5 for q in out]
    rows = []
    for l, q, f in zip(lines, out, far):
        if q:
            # the name costs time, with the star system's line there it isn't needed
            ball = not f and not any(far) and any(sc_where.at_radius(b, math.hypot(*(c.v for c in q[0]))) for b in sc_where.BODIES)
            rows.append(("root" if f else l.code(q[1] + 5) if ball else "", q[0]))
    return seen, rows


def cam_row(pic, look):
    """The three numbers of the CamDir line in degrees, None when it isn't read in full."""
    s = look.s
    l = Line(pic, look, pic.w - EDGE * s, math.floor((TOP + PITCH) * s + .5))
    if l.lock((DIGITS, ".", DIGITS)) < 2 * SURE:
        return None
    # "FOV: 72 Focal: 3.00 FStop: 64.0": the numbers in it can be longer
    at = next((n for n in range(24, 36) if l.says(n, "FOV:", "FOV: laocpS" + DIGITS)), None)
    if at is None:
        return None
    out, n = [], at + 4
    while len(out) < 3:
        while l.costs(n, " -" + DIGITS)[0][1] == " " and n < 60:
            n += 1
        t = ""
        while len(t) < 4:
            c = l.digit(n, " -")[0]
            if c is None:
                return None
            if c == " ":
                break
            t, n = c + t, n + 1
            if c == "-":
                break
        if not t.lstrip("-") or abs(int(t)) > 180:
            return None
        out.append(int(t))
    while n < 60 and l.costs(n, " :-" + DIGITS)[0][1] == " ":
        n += 1
    return tuple(out[::-1]) if l.says(n, ":", " -" + DIGITS) else None


def place(rows, near=()):
    """Where you are, from zone_rows(): {"pos": Gm from the star, "ground": km from the middle of "body", "body", "err": km}. The
    star system stands there twice and the planet's line has to fit both. near: the bodies the game says you're at."""
    stars = [q for n, q in rows if n == "root"]
    pos = None
    if len(stars) > 1:
        a, b = stars[-2:]
        both = [max((p, q), key=lambda r: len(r.dec)) if p.same(q) else None for p, q in zip(a, b)]
        pos = both if None not in both else None
    lines = [(n, q) for n, q in rows if n != "root"]
    size = lambda q: math.hypot(*(p.v for p in q))      # noqa: E731
    ground = body = None
    for p in [pos] if pos else stars:
        b = sc_where.body_at(tuple(c.v / 1e6 for c in p))
        g = next((q for n, q in lines if b and n in (b, "") and _fits(b, p, q)), None)
        if g:
            pos, body, ground = p, b, g
            break
        body = b if pos else None
    if not pos:
        named = [(n, q) for n, q in lines if n and sc_where.at_radius(n, size(q))]
        got = named[:1] or [(b, q) for b in near for n, q in lines if not n and sc_where.at_radius(b, size(q))][:1]
        body, ground = got[0] if got else (None, None)
        if ground:                              # one line alone: a wrong last decimal wouldn't show, so they don't count
            ground = [q.short() for q in ground]
    if not pos and not ground:
        return None
    err = max(q.err for q in ground or pos)         # what a planet is read to counts there, the star system's numbers are longer
    return {"pos": tuple(q.v / 1e6 for q in pos) if pos else None, "ground": tuple(q.v for q in ground) if ground else None,
            "body": body, "err": max(.001, round(err, 4)), "pos_err": max(.001, round(max(q.err for q in pos), 4)) if pos else None}


def _fits(body, star, ground):
    """The star system's numbers and the planet's can be the same spot: it only turns about its axis."""
    far = sc_where.from_centre(body, [q.v / 1e6 for q in star])
    e = .003 + 2 * max(q.err for q in list(star) + list(ground))
    v = [q.v for q in ground]
    return abs(far[2] - v[2]) < e and abs(math.hypot(*far) - math.hypot(*v)) < e


_LOOKS = {}


def look_at(s):
    s = round(s, 4)
    return _LOOKS.setdefault(s, Look(s))


def read(raw, w, h, screen, near=(), scale=None):
    """(place() or None, with "cam", the text's size or None when no zone line is there). raw: the top right corner, BGRX, w x h.
    screen: (width, height) of the whole picture. scale: the size that was right the last time."""
    best = None
    if w < 40 or h < 40 or len(raw) < w * h * 4:
        return None, None
    known = [s for s in (scale, _FOUND.get(tuple(screen))) if s]
    for s in known + [s for s in scales(*screen) if s not in known]:
        pic = Picture(raw, w, h, math.ceil(960 * s))
        seen, rows = zone_rows(pic, look_at(s))
        if seen and (best is None or (len(rows), seen) > best[0]):
            best = (len(rows), seen), s, pic, rows
        if rows or s in known and seen > 2:
            break
    if best is None or not best[3] and best[0][1] < 3:       # one line that happens to fit is no size
        return None, None
    got = place(best[3], near)
    if got:
        got["cam"] = cam_row(best[2], look_at(best[1]))
    return got, best[1]
