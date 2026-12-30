"""Trial: what the game only shows on the screen. The server's two-word name off the join popup ("Connecting to
responsive_vacuum."), and the player count off r_displayinfo's "pop. [shard 29, srv 3]". The game writes neither
anywhere. Looks only at the game's own window while it is in front: the whole picture between the lobby and the join,
the top right corner every 2 s while you play.
Pictures stay in memory. The position lines are read by sc_zonetext.py, the rest by the text recognition built into Windows,
run in a hidden PowerShell."""
import collections
import ctypes
import json
import math
import os
import re
import struct
import subprocess
import threading
import time

import sc_where
import sc_zonetext

LOOK_S = 0.35           # between looks, the popup can be gone in a second or two
LONG_S = 900            # stop looking after this long without a popup
TITLE_RE = re.compile(r"SERVER\s*QUEUE", re.I)
# two words, some servers have three. The third only on the same line, what follows the name is other text
NAME_RE = re.compile(r"onnecting\s+to\s+([a-z]{3,20})(?:[ _]{1,2}|\n)([a-z]{3,20})((?:[ _]{1,2}[a-z]{3,20}){0,2})(?![a-z_])", re.I)
GAME_EXE = "starcitizen.exe"
POP_S = 2.0             # between looks at the corner while you play
WHERE_S = 2.0           # between looks at the zone lines alone, once the display was read
WHERE_CUTS = [(190, 3), (180, 2), (200, 3), (180, 3), (190, 2), (210, 3)]   # (brightness, enlargement) of the cleaned pictures
POP_W, POP_H = .42, .36 # the corner, as parts of the picture
_N = r"([\dOolI|]{1,4})"
POP_RE = re.compile(r"shard\W{0,3}" + _N + r"\W{1,4}[a-z]{2,6}\W{0,3}" + _N + r"(?![\w])", re.I)

OCR_PS = r"""
$ErrorActionPreference='Stop'
Add-Type -AssemblyName System.Runtime.WindowsRuntime,System.Drawing
$null=[Windows.Media.Ocr.OcrEngine,Windows.Foundation,ContentType=WindowsRuntime]
$null=[Windows.Graphics.Imaging.BitmapDecoder,Windows.Foundation,ContentType=WindowsRuntime]
$null=[Windows.Storage.Streams.InMemoryRandomAccessStream,Windows.Foundation,ContentType=WindowsRuntime]
$as=([System.WindowsRuntimeSystemExtensions].GetMethods()|?{$_.Name -eq 'AsTask' -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1'})[0]
function Aw($op,$t){$k=$as.MakeGenericMethod($t).Invoke($null,@($op));$null=$k.Wait(8000);$k.Result}
$en=[Windows.Media.Ocr.OcrEngine]::TryCreateFromUserProfileLanguages()
if(-not $en){[Console]::Out.WriteLine('NONE');exit}
[Console]::Out.WriteLine('READY');[Console]::Out.Flush()
$in=New-Object IO.BinaryReader ([Console]::OpenStandardInput())
while($true){
 try{$w=$in.ReadInt32()}catch{exit}
 $h=$in.ReadInt32();$k=$in.ReadInt32();$raw=$in.ReadBytes($w*$h*4)
 if($raw.Length -lt $w*$h*4){exit}
 $f=[Drawing.Imaging.PixelFormat]::Format32bppRgb
 $b=New-Object Drawing.Bitmap $w,$h,$f
 $d=$b.LockBits((New-Object Drawing.Rectangle 0,0,$w,$h),'WriteOnly',$f)
 [Runtime.InteropServices.Marshal]::Copy($raw,0,$d.Scan0,$raw.Length);$b.UnlockBits($d)
 if($k -gt 1){$c=New-Object Drawing.Bitmap ($w*$k),($h*$k);$g=[Drawing.Graphics]::FromImage($c);$g.InterpolationMode='HighQualityBicubic';$g.DrawImage($b,0,0,$w*$k,$h*$k);$g.Dispose();$b.Dispose();$b=$c}
 $ms=New-Object IO.MemoryStream;$b.Save($ms,[Drawing.Imaging.ImageFormat]::Bmp);$b.Dispose();$by=$ms.ToArray()
 $ras=New-Object Windows.Storage.Streams.InMemoryRandomAccessStream
 $o=[System.IO.WindowsRuntimeStreamExtensions]::AsStreamForWrite($ras);$o.Write($by,0,$by.Length);$o.Flush();$ras.Seek(0)
 $dec=Aw ([Windows.Graphics.Imaging.BitmapDecoder]::CreateAsync($ras)) ([Windows.Graphics.Imaging.BitmapDecoder])
 $sb=Aw ($dec.GetSoftwareBitmapAsync()) ([Windows.Graphics.Imaging.SoftwareBitmap])
 $r=Aw ($en.RecognizeAsync($sb)) ([Windows.Media.Ocr.OcrResult]);$sb.Dispose();$ras.Dispose()
 $l=@($r.Lines|%{$x0=1e9;$y0=1e9;$x1=0;$y1=0;foreach($q in $_.Words){$z=$q.BoundingRect;$x0=[Math]::Min($x0,$z.X);$y0=[Math]::Min($y0,$z.Y);$x1=[Math]::Max($x1,$z.X+$z.Width);$y1=[Math]::Max($y1,$z.Y+$z.Height)}
  @{t=$_.Text;r=@([int]($x0/$k),[int]($y0/$k),[int](($x1-$x0)/$k),[int](($y1-$y0)/$k))}})
 [Console]::Out.WriteLine((ConvertTo-Json @{l=$l;a=$(if($r.TextAngle -eq $null){0}else{[double]$r.TextAngle})} -Compress -Depth 4));[Console]::Out.Flush()
}
"""


def level(lines, w, h, angle):
    """The lines where they are in the picture. When Windows thinks the text is tilted it turns the picture by `angle` degrees round its
    middle and gives every box in the turned one: 3 degrees are 40 pixels at the edge of a page (2026-12-30)."""
    a = math.radians(angle)
    s, c, out = math.sin(a), math.cos(a), []
    for t, (x, y, bw, bh) in lines:
        dx, dy = x + bw / 2 - w / 2, y + bh / 2 - h / 2
        flat = max(1, (bh - bw * abs(s)) / c)       # a turned line of text needs a higher box
        out.append((t, [round(w / 2 + dx * c - dy * s - bw / 2), round(h / 2 + dx * s + dy * c - flat / 2), bw, round(flat)]))
    return out


def lines_of(raw, size=None):
    """The reader's answer as [(text, [x, y, w, h]), ...]. PowerShell 5 leaves control characters in its JSON as
    they are, strict parsing stopped the trial on its first real join (2026-12-25). size: put tilted text back, see level()."""
    d = json.loads(raw.decode("utf-8", "replace"), strict=False)
    out = [(re.sub(r"[\x00-\x1f\x7f]+", " ", x.get("t") or ""), x.get("r") or [0, 0, 0, 0]) for x in d.get("l") or []]
    return level(out, *size, d["a"]) if size and d.get("a") else out


class Ocr:
    """The hidden PowerShell with Windows' text recognition. One picture in, its lines out."""

    def __init__(self):
        self.p = subprocess.Popen(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", OCR_PS],
                                  stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
                                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0)
                                  | getattr(subprocess, "BELOW_NORMAL_PRIORITY_CLASS", 0))
        # a hung reader is ended, readline then returns
        self.ready = self._line(20).strip() == b"READY"

    def _line(self, secs):
        t = threading.Timer(secs, self.close)
        t.daemon = True
        t.start()
        try:
            return self.p.stdout.readline()
        finally:
            t.cancel()

    def read(self, w, h, raw, grow=1, straight=False):
        """[(text, [x, y, w, h]), ...] of a BGRX picture, top row first. straight: the boxes are where the text is, also when it was taken for tilted."""
        self.p.stdin.write(struct.pack("<iii", w, h, grow) + raw)
        self.p.stdin.flush()
        line = self._line(10)
        if not line:
            raise OSError("text reader ended")
        return lines_of(line, (w, h) if straight else None)

    def close(self):
        try:
            self.p.kill()
        except OSError:
            pass


def game_window():
    """(left, top, width, height) of the game's picture on the screen, None when another window is in front."""
    u, k = ctypes.WinDLL("user32", use_last_error=True), ctypes.WinDLL("kernel32", use_last_error=True)
    u.GetForegroundWindow.restype = ctypes.c_void_p
    try:
        u.SetThreadDpiAwarenessContext.argtypes = [ctypes.c_void_p]
        u.SetThreadDpiAwarenessContext(ctypes.c_void_p(-4))     # real pixels on a scaled display
    except AttributeError:
        pass
    hwnd = u.GetForegroundWindow()
    if not hwnd:
        return None
    pid = ctypes.c_ulong()
    u.GetWindowThreadProcessId(ctypes.c_void_p(hwnd), ctypes.byref(pid))
    k.OpenProcess.restype = ctypes.c_void_p
    ph = k.OpenProcess(0x1000, False, pid.value)                # name only
    if not ph:
        return None
    buf, n = ctypes.create_unicode_buffer(1024), ctypes.c_ulong(1024)
    ok = k.QueryFullProcessImageNameW(ctypes.c_void_p(ph), 0, buf, ctypes.byref(n))
    k.CloseHandle(ctypes.c_void_p(ph))
    if not ok or os.path.basename(buf.value).lower() != GAME_EXE:
        return None
    rc, pt = (ctypes.c_long * 4)(), (ctypes.c_long * 2)(0, 0)
    u.GetClientRect(ctypes.c_void_p(hwnd), rc)
    u.ClientToScreen(ctypes.c_void_p(hwnd), pt)
    return (pt[0], pt[1], rc[2], rc[3]) if rc[2] > 300 and rc[3] > 200 else None


def grab(x, y, w, h, tw, th):
    """BGRX bytes of a screen rectangle, scaled to tw x th."""
    u, g, vp = ctypes.WinDLL("user32"), ctypes.WinDLL("gdi32"), ctypes.c_void_p
    for f in (u.GetDC, g.CreateCompatibleDC, g.CreateCompatibleBitmap, g.SelectObject):
        f.restype = vp
    sdc = vp(u.GetDC(None))
    mdc = vp(g.CreateCompatibleDC(sdc))
    bmp = vp(g.CreateCompatibleBitmap(sdc, tw, th))
    old = vp(g.SelectObject(mdc, bmp))
    try:
        g.SetStretchBltMode(mdc, 4)
        if not g.StretchBlt(mdc, 0, 0, tw, th, sdc, x, y, w, h, 0x00CC0020):
            raise OSError("no picture")
        g.SelectObject(mdc, old)
        head = struct.pack("<IiiHHIIiiII", 40, tw, -th, 1, 32, 0, 0, 0, 0, 0, 0)
        out = ctypes.create_string_buffer(tw * th * 4)
        if not g.GetDIBits(mdc, bmp, 0, th, out, ctypes.create_string_buffer(head, 44), 0):
            raise OSError("no picture")
        return out.raw
    finally:
        g.SelectObject(mdc, old)
        g.DeleteObject(bmp)
        g.DeleteDC(mdc)
        u.ReleaseDC(None, sdc)


def name_in(lines):
    """'responsive_vacuum' from the popup's lines, None when it isn't there in full."""
    m = NAME_RE.search("\n".join(t for t, _ in lines))
    return "_".join([m.group(1), m.group(2)] + re.findall(r"[a-z]+", m.group(3), re.I)).lower() if m else None


def look(ocr, window=game_window, shot=grab):
    """One look: "away" (the game isn't in front), "black", "none" (no popup), "blur" (popup, no name) or the name."""
    win = window()
    if win is None:
        return "away", None
    x, y, w, h = win
    tw = min(1280, w)
    th = max(1, h * tw // w)
    raw = shot(x, y, w, h, tw, th)
    if not any(raw[::4001]):
        return "black", None
    hit = next((r for t, r in ocr.read(tw, th, raw) if TITLE_RE.search(t)), None)
    if hit is None:
        return "none", None
    k = w / tw                      # the popup again in full size, twice as large for the reader
    bx, by, bw, bh = (v * k for v in hit)
    cx, cy = max(0, int(bx - .3 * bw)), max(0, int(by - bh))
    cw, ch = min(w - cx, int(3.2 * bw)), min(h - cy, int(9 * bh))
    name = name_in(ocr.read(cw, ch, shot(x + cx, y + cy, cw, ch, cw, ch), 2))
    return ("name" if name else "blur"), name


def pop_in(lines):
    """(players on the shard, players on this server) from r_displayinfo's lines, None when it isn't there."""
    for text, _ in lines:
        m = POP_RE.search(text)
        if m:
            a, b = m.groups()
            if len(b) > 1 and b[-1] in "1lI|" and not re.match(r"\s*[\])}]", text[m.end():]):
                b = b[:-1]                      # the closing bracket, read as a 1
            shard, srv = (int(re.sub(r"[lI|]", "1", re.sub(r"[Oo]", "0", g))) for g in (a, b))
            if 0 < shard <= 2000 and srv <= shard:
                return shard, srv
    return None


MEM_RE = re.compile(r"(?<![\w.])([\dOolI|]{3,6})\s*[/|l]\s*([\dOolI|]{4,6})\W*$")


def mem_in(lines):
    """(used, total) video memory in MB from the "VRAM(MB): 8372 / 15277" line, None when it isn't there. The reader often
    splits the line, the pieces are put together by height first. Its label can be missing."""
    rows = []
    for t, (x, y, _, h) in sorted(lines, key=lambda q: q[1][1] + q[1][3] / 2):
        mid = y + h / 2
        if rows and mid - rows[-1][0] < 6:
            rows[-1][1].append((x, t))
        else:
            rows.append((mid, [(x, t)]))
    for _, parts in rows:
        m = MEM_RE.search(" ".join(t for _, t in sorted(parts)))
        if m:
            used, total = (int(re.sub(r"[lI|]", "1", re.sub(r"[Oo]", "0", g))) for g in m.groups())
            if 2900 <= total <= 200000 and 100 <= used <= 1.1 * total:     # a lost last digit gives a tiny total
                return used, total
    return None


def same_mem(a, b):
    """Two readings that back each other up: the same total, used within a tenth of it."""
    return a[1] == b[1] and abs(a[0] - b[0]) <= .1 * a[1]


_KM = r"(?<!\w)(-?)\s?(\d{1,9})(?:[.,%]\d{0,4})?\s*km"
POS_RE = re.compile(_KM + r"\W{0,3}?\s*" + _KM + r"\W{0,3}?\s*" + _KM)


def pos_in(lines):
    """((x, y, z) in Gm from the star, sure) from the "Zone: Root Pos" line, None when it isn't there. The star system's
    zone has the same numbers: sure when both lines read the same."""
    rows = []
    for t, (_, y, _, h) in lines:
        m = POS_RE.search(t)
        if m:
            g = m.groups()
            rows.append((y + h / 2, tuple(int(g[k] + g[k + 1]) / 1e6 for k in (0, 2, 4))))
    if not rows:
        return None
    rows.sort()
    low, pos = rows[-1]
    root = any(re.search(r"\bRoot\b", t) and abs(y + h / 2 - low) < 12 for t, (_, y, _, h) in lines)
    twin = len(rows) > 1 and near(rows[-2][1], pos, 1e-4)
    return (pos, twin) if root or twin else None


FINE_KM = .001                  # both lines are printed to 0.1 m
COARSE_KM = .05                 # a reading this far off doesn't move the marker on foot
DEEP_KM = 2.0               # no place in the game files lies this far below a planet's nominal radius
SURE_S, FAST_KMS = 60, 1.5  # how long a sure position vouches for the next one, and how fast you can get away from it
QUANTUM_GMS = .3            # Gm per second, light speed. An M80 was read at .26
FOOT_S, FOOT_KMS = 300, .015        # the same on foot. A run is 7 m/s, a fall is faster
_CODES = {b["code"]: n for n, b in sc_where.BODIES.items()}
_CODE_RE = re.compile(r"(stanton|pyro|nyx)[_ ]?([\dlI])\s?([a-f]?)(?![a-z0-9])", re.I)
_D = "[0-9oOeQSslI|]"           # Windows reads some digits as letters
_DIGIT = str.maketrans("oOeQSslI|", "000055111")
# a whole number only: the end of a broken one is a wrong place. km come with four decimals, m with two
_ZNUM = re.compile(r"(?<![\w.,%&#\"'])([-\u2013\u2014~]*)\s?(" + _D + r"{1,9})\s?[.,\u00b7%']\s?(?:(" + _D + r"{4})\s?k|(" + _D + r"{2}))\s?[mn]")


def zones_in(lines):
    """[(zone, (x, y, z) in km), ...] of r_displayinfo's zone lines, top row first, decimals kept. zone: "root" for the star
    system's two lines, a planet's or moon's name, "" for the others and when it wasn't read."""
    rows = []
    for t, (x, y, _, h) in sorted(lines, key=lambda q: q[1][1] + q[1][3] / 2):
        mid = y + h / 2
        if rows and mid - rows[-1][0] < max(4, .5 * h):
            rows[-1][1].append((x, t))
        else:
            rows.append((mid, [(x, t)]))
    out = []
    for _, parts in rows:
        text = " ".join(t for _, t in sorted(parts))
        nums = [(sign, a.translate(_DIGIT), k.translate(_DIGIT), m.translate(_DIGIT)) for sign, a, k, m in _ZNUM.findall(text)]
        # 02433423: a minus and a digit run together
        if len(nums) != 3 or any(len(a) > 1 and a[0] == "0" for _, a, _, _ in nums):
            continue
        v = tuple((-1 if sign else 1) * float(a + "." + (k or m)) / (1 if k else 1000) for sign, a, k, m in nums)
        name = text[:_ZNUM.search(text).start()]
        m = _CODE_RE.search(name)
        # only the star system's numbers are that large
        root = re.search(r"\bR[o0]{2}t\b|S[o0][l1I]arS", name, re.I) or max(map(abs, v)) > 1e5
        out.append(("root" if root else _CODES.get(re.sub("[lI]", "1", m[1].lower() + m[2]) + m[3].lower(), "") if m else "", v))
    return out


_CAM_RE = re.compile(r"Cam\s?D[i1l][rt]\W{0,3}\s*([-\u2013\u2014~]?)\s?(" + _D + r"{1,3})\s+([-\u2013\u2014~]?)\s?(" + _D + r"{1,3})\s+([-\u2013\u2014~]?)\s?(" + _D + r"{1,3})(?=\s*(?:F[O0]|$))", re.I)


def cam_in(lines):
    """The three numbers of the CamDir line in degrees, None when it wasn't read."""
    rows = []
    for t, (x, y, _, h) in sorted(lines, key=lambda q: q[1][1] + q[1][3] / 2):
        mid = y + h / 2
        if rows and mid - rows[-1][0] < max(4, .5 * h):
            rows[-1][1].append((x, t))
        else:
            rows.append((mid, [(x, t)]))
    for _, parts in rows:
        m = _CAM_RE.search(" ".join(t for _, t in sorted(parts)))
        if m:
            v = tuple((-1 if m[i] else 1) * int(m[i + 1].translate(_DIGIT)) for i in (1, 3, 5))
            return v if all(abs(a) <= 180 for a in v) else None
    return None


def settle(reads):
    """One (x, y, z) out of several readings of the same picture, None unless two agree on every number to half a metre. A
    minus gets lost, it is never made up."""
    out = []
    for vals in zip(*reads):
        best = max(([b for b in vals if abs(abs(a) - abs(b)) < .0006] for a in vals), key=len)
        if len(best) < 2:
            return None
        out.append(-abs(best[0]) if min(best) < 0 else best[0])
    return tuple(out) or None


def _same_spot(body, star, v, km=.003):
    """A star-system position and one from the planet's middle, both in km, can be the same spot: it only turns about z."""
    far = sc_where.from_centre(body, [c / 1e6 for c in star])
    return abs(far[2] - v[2]) < km and abs(math.hypot(*far) - math.hypot(*v)) < km


def place_in(reads, near=()):
    """Where you are, from several readings (zones_in) of one picture: {"pos": Gm from the star, "ground": km from the middle
    of "body", "err": km}. near: the bodies the game says you're at, for a planet's line without its name."""
    # both star lines of one pass can be misread the same way: once per pass
    stars = [v for r in reads for v in {v for n, v in r if n == "root"}]
    pos = settle(stars)
    lines = [(n, v) for r in reads for n, v in {q for q in r if q[0] != "root"}]
    for v in () if pos else stars:          # or the planet's line says the same: as high above the equator, as far from the middle
        b = sc_where.body_at(tuple(c / 1e6 for c in v))
        if b and any(_same_spot(b, v, q) for _, q in lines):
            pos = v
            break
    pos = tuple(c / 1e6 for c in pos) if pos else None
    body = sc_where.body_at(pos) if pos else None
    if body:
        lines = [v for _, v in lines if _same_spot(body, [c * 1e6 for c in pos], v)] * 2
    elif not pos:
        named = [n for n, v in lines if n and sc_where.at_radius(n, math.hypot(*v))]
        body = named[0] if named else next((b for b in near if any(sc_where.at_radius(b, math.hypot(*v)) for n, v in lines if not n)), None)
        lines = [v for n, v in lines if body and n in (body, "") and sc_where.at_radius(body, math.hypot(*v))]
    ground = settle(lines) if body else None
    return {"pos": pos, "ground": ground, "body": body if pos or ground else None, "err": FINE_KM if pos or ground else None}


GROUND_NUM = re.compile(r"(?<![\d.,])([-\u2013\u2014~]*)\s?(\d{2,4})\s?['.,\u00b7]")
GROUND_NEAR = 4                 # readings of the last seconds are one place: that far you get at 300 m/s


def rows_of(lines):
    """The reader's pieces put together by height, left to right."""
    out = []
    for t, (x, y, _, h) in sorted(lines, key=lambda q: q[1][1] + q[1][3] / 2):
        mid = y + h / 2
        if out and abs(out[-1][0] - mid) < 14:
            out[-1][1].append((x, t))
        else:
            out.append((mid, [(x, t)]))
    return [" ".join(t for _, t in sorted(r)) for _, r in out]


def ground_in(lines, near=("Nyx I",)):
    """[(x, y, z)] in whole km from the planet's centre, from its own zone line ("Zone: nyx1 Pos: -704.2521km ..."): the
    decimals flicker while you move. The other zones' numbers are far too small, only a triple as long as the planet's
    radius counts. near: the bodies you can be at."""
    out = []
    for t in rows_of(lines):
        n = [(-1 if a else 1) * int(b) for a, b in GROUND_NUM.findall(t)]
        for k in range(len(n) - 2):
            if any(sc_where.at_radius(b, math.hypot(*n[k:k + 3])) for b in near):
                out.append(tuple(n[k:k + 3]))
    return out


def text_only(raw, w, h, cut, top=30, bottom=172, wide=920):
    """(width, height, BGRX) of the zone lines at the top right: what is nearly white turns black, the rest white. Forests,
    snow and tinted views behind the text go away."""
    bottom, x0, p = min(h, max(bottom, int(h * .08 / .36))), max(0, w - wide), 12
    look = bytes(0 if v > cut else 255 for v in range(256))
    n = w - x0 + 2 * p
    blank = b"\xff" * (n * 4)
    out = [blank] * p
    for y in range(min(top, h), bottom):
        a = raw[(y * w + x0) * 4:(y * w + w) * 4]
        line = bytes(map(min, a[0::4], a[1::4], a[2::4])).translate(look)
        row = bytearray(b"\xff" * (len(line) * 4))
        row[0::4] = row[1::4] = row[2::4] = line
        out.append(b"\xff" * (4 * p) + bytes(row) + b"\xff" * (4 * p))
    return n, len(out) + p, b"".join(out + [blank] * p)


def vote_ground(seen):
    """One place out of [(picture, (x, y, z))], or None. Two differently cleaned pictures have to agree on the numbers. A
    minus gets lost against the background, it is never made up: a third of the readings with one is enough."""
    best = []
    for _, v in seen:
        same = [(c, q) for c, q in seen if near(map(abs, v), map(abs, q), GROUND_NEAR)]
        if len({c for c, _ in same}) > 1 and len(same) > len(best):
            best = same
    if not best or 2 * len(best) <= len(seen):
        return None
    out = []
    for k in range(3):
        a = sorted(abs(q[k]) for _, q in best)[len(best) // 2]
        out.append(-a if 3 * sum(q[k] < 0 for _, q in best) >= len(best) else a)
    return tuple(out)


def look_ground(ocr, raw, w, h, near=("Nyx I",)):
    """([(picture, (x, y, z))], [zone lines]): what eight cleaned pictures say about the place on the planet."""
    seen, zones = [], []
    for cut in (180, 190, 200, 210):
        pic = text_only(raw, w, h, cut)
        for grow in (2, 3):
            lines = ocr.read(*pic, grow)
            seen += [(cut, v) for v in ground_in(lines, near)]
            zones.append(zones_in(lines))
    return seen, zones


def near(a, b, gm=.02):
    return all(abs(p - q) <= gm for p, q in zip(a, b))


def _marks(lines):
    """The middle of the two lines that read well, "Session" and "RL:"."""
    mid = {}
    for t, (_, y, _, lh) in lines:
        for k in ("Session", "RL:"):
            if t.startswith(k) and lh < 26:
                mid[k] = y + lh / 2
    return (mid["Session"], mid["RL:"]) if len(mid) == 2 and mid["RL:"] > mid["Session"] else None


def mem_row(lines):
    """The middle of the video memory line, worked out from the same two lines as the count's."""
    m = _marks(lines)
    return int(m[1] + 1.062 * (m[1] - m[0])) if m else None


def count_row(lines, h):
    """The middle of the count's line, in pixels. Its own line when it was found, else worked out from the two lines
    above and below that read well."""
    m = _marks(lines)
    if m:
        return int(m[0] + .757 * (m[1] - m[0]))
    return next((int(y + lh / 2) for t, (_, y, _, lh) in lines if re.search(r"restarts|pop\W|srv", t) and lh < 26), None)


class Strip:
    """The count's line layered over several looks. The text stays, the picture behind it moves: the darkest value of
    each pixel keeps the text and drops name tags and lights behind it."""
    W, H, PAD = 300, 24, 24     # two spare rows above and below, for the shifted cuts
    FEW = [(c, dy, 3) for c in (130, 150) for dy in (-1, 0, 1)]
    CUTS = [(c, dy, g) for c in (130, 150) for dy in (-1, 0, 1) for g in (3, 4)]

    def __init__(self):
        self.rows, self.at, self.n = None, None, 0
        self.mem = None         # the video memory line's own strip

    def add(self, raw, w, h, mid, now):
        if self.rows is None or abs(mid - self.at[0]) > 3 or now - self.at[1] > 8:
            self.rows, self.n = None, 0
        self.at = (mid, now)
        x0, y0 = max(0, w - self.W), max(0, min(h - self.H, mid - self.H // 2))
        rows = []
        for y in range(y0, y0 + self.H):
            a = raw[(y * w + x0) * 4:(y * w + w) * 4]
            rows.append(list(map(min, a[0::4], a[1::4], a[2::4])))
        self.rows = rows if self.rows is None else [list(map(min, a, b)) for a, b in zip(self.rows, rows)]
        self.n += 1

    def picture(self, cut, dy=0):
        """(width, height, BGRX bytes), black text on white with a margin."""
        p, w = self.PAD, len(self.rows[0]) + 2 * self.PAD
        blank = b"\xff" * (w * 4)
        out = [blank] * p
        for r in self.rows[2 + dy:self.H - 2 + dy]:
            line = bytes(0 if v > cut else 255 for v in r)
            out.append(b"\xff" * (4 * p) + b"".join(bytes((v,)) * 4 for v in line) + b"\xff" * (4 * p))
        return w, len(self.rows) - 4 + 2 * p, b"".join(out + [blank] * p)


def look_pop(ocr, strip, near=(), window=game_window, shot=grab, now=time.time):
    """One look at the corner: ("away" | "none" | "text", [counts read], position to a kilometre or None, video memory or
    None, readings of the place on the planet to a kilometre, exact place (place_in) or None). near: the bodies you're at."""
    win = window()
    if win is None:
        return "away", [], None, None, [], None
    x, y, w, h = win
    cw, ch = int(w * POP_W), int(h * POP_H)
    raw = shot(x + w - cw, y, cw, ch, cw, ch)
    if not any(re.search(r"shard|pop\W|fps|srv|server", t, re.I) for t, _ in ocr.read(cw, ch, raw)):
        return "none", [], None, None, [], None
    lines = ocr.read(cw, ch, raw, 2)            # display text is there: once more, twice as large
    got = [pop_in(lines)]
    mid = count_row(lines, ch)
    if mid is None and strip.at and now() - strip.at[1] < 8:
        mid = strip.at[0]                       # its neighbours didn't read this time, the text doesn't move
    if mid is not None:
        strip.add(raw, cw, ch, mid, now())
        if strip.n > 1:
            # the same line cut a little differently each time: one count has to win clearly
            n = collections.Counter(filter(None, (pop_in(ocr.read(*strip.picture(c, dy), g)) for c, dy, g in strip.CUTS)))
            top = n.most_common(2)
            if top and top[0][1] >= 3 and (len(top) < 2 or top[0][1] >= 2 * top[1][1]):
                got.append(top[0][0])
    mem, mid = mem_in(lines), mem_row(lines)
    if mem is None and mid is None and strip.mem and now() - strip.mem.at[1] < 8:
        mid = strip.mem.at[0]
    if mem is None and mid is not None:
        strip.mem = strip.mem or Strip()
        strip.mem.add(raw, cw, ch, mid, now())
        n = collections.Counter(filter(None, (mem_in(ocr.read(*strip.mem.picture(c, dy), g)) for c, dy, g in Strip.FEW)))
        top = n.most_common(2)
        if top and top[0][1] >= 2 and (len(top) < 2 or top[0][1] > top[1][1]):
            mem = top[0][0]
    pos, seen = pos_in(lines), []
    exact = sc_zonetext.read(raw, cw, ch, (w, h), near)[0]
    if not exact and sc_zonetext.find(raw, cw, ch, (w, h)):        # there is text, of a size nobody expected
        exact = sc_zonetext.read(raw, cw, ch, (w, h), near)[0]
    if exact:
        return "text", [g for g in got if g], None, mem, [], exact
    # Windows' recognition: the zone lines larger, until two readings of this picture agree
    zones, top, cam = [zones_in(lines)], min(ch, max(172, int(.24 * ch))), cam_in(lines)
    for grow in (3, 4):
        big = ocr.read(cw, top, raw[:cw * top * 4], grow)
        zones.append(zones_in(big))
        cam = cam_in(big) or cam
        exact = place_in(zones, near)
        if exact["ground"] or exact["pos"] and not exact["body"]:
            break
    if not exact["ground"] and (not (pos or exact["pos"]) and near or exact["body"]):
        seen, more = look_ground(ocr, raw, cw, ch, near or (exact["body"],))
        exact = place_in(zones + more, near)
    exact["cam"] = cam
    return "text", [g for g in got if g], pos, mem, seen, exact if exact["pos"] or exact["ground"] else None


def agreed(looks):
    """The count at least two looks agree on, None when nothing or two different ones do. looks: [[counts], ...]"""
    n = collections.Counter(c for got in looks for c in set(got)).most_common(2)
    return n[0][0] if n and n[0][1] >= 2 and (len(n) < 2 or n[0][1] > n[1][1]) else None


class Names:
    """Shard id -> the names read for it, kept in a small file. map: shard -> its current name.
    The file: {shard: [{"name", "first", "last" (UTC, None: unknown), "n": joins it was read at}]}, the last one read at the end.
    Before 2.0.0-beta.52 it was {shard: name}."""
    KEEP = 3000

    def __init__(self, path):
        self.path, self.map, self.log = path, {}, {}
        self.load()

    def load(self):
        """state: "ok", "damaged" (put aside before the next write) or "locked" (read again before the next write)"""
        self.state = "ok"
        try:
            with open(self.path, encoding="utf-8") as fh:
                d = json.load(fh)
        except FileNotFoundError:
            return
        except OSError:
            self.state = "locked"
            return
        except ValueError:
            d = None
        for k, v in d.items() if isinstance(d, dict) else ():
            v = [{"name": v, "first": None, "last": None, "n": 1}] if isinstance(v, str) else v
            if isinstance(v, list) and v and all(isinstance(q, dict) and isinstance(q.get("name"), str)
                                                 and isinstance(q.get("n"), int) for q in v):
                self.log[k] = v
            else:
                self.state = "damaged"
        if not isinstance(d, dict):
            self.state = "damaged"
        self.map = {k: v[-1]["name"] for k, v in self.log.items()}

    def put(self, shard, name, t=None):
        """One more reading. t: epoch seconds, now without it"""
        t = time.time() if t is None else t
        at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime(t))
        if self.state == "locked":
            mine, self.log = self.log, {}
            self.load()
            self.log.update(mine)
        rows = self.log.pop(shard, [])
        row = next((q for q in rows if q["name"] == name), None) or {"name": name, "first": None, "last": None, "n": 0}
        row = dict(row, first=row.get("first") or at, last=at, n=row["n"] + 1)
        self.log[shard] = [q for q in rows if q["name"] != name] + [row]
        self.log = dict(list(self.log.items())[-self.KEEP:])
        self.map = {k: v[-1]["name"] for k, v in self.log.items()}
        if self.state == "locked":
            return
        try:
            if self.state == "damaged":
                os.replace(self.path, "%s.damaged-%d" % (self.path, t))
                self.state = "ok"
            tmp = self.path + ".part"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(self.log, fh, indent=1)
            os.replace(tmp, self.path)
        except OSError:
            pass


def look_where(ocr, near=(), first=None, window=game_window, shot=grab):
    """A quick look at the zone lines alone: ("away" | "none" | "text", exact place (place_in) or None, what read well).
    CSR's own reader first, `first` is then ("own", the text's size). Windows' only when that one finds no line at all: cleaned
    pictures one after the other, `first` in front, until the planet's and the star system's line agree."""
    win = window()
    if win is None:
        return "away", None, first
    x, y, w, h = win
    cw, ch = int(w * POP_W), max(270, int(h * .125)) + 2        # inside a building there are more lines
    raw = shot(x + w - cw, y, cw, ch, cw, ch)
    own = first[1] if first and first[0] == "own" else None
    exact, size = sc_zonetext.read(raw, cw, ch, (w, h), near, own)
    if size:
        return "text", exact, ("own", size)
    first = None if own else first
    reads, any_text, good, exact, cam = [], False, None, None, None
    for cut in ([first] if first else []) + [c for c in WHERE_CUTS if c != first]:
        lines = ocr.read(*text_only(raw, cw, ch, cut[0]), cut[1])
        any_text = any_text or any(re.search(r"zone|pos\W|root", t, re.I) for t, _ in lines)
        z, cam = zones_in(lines), cam_in(lines) or cam
        if not z:
            continue
        good = good or cut
        reads.append(z)
        exact = place_in(reads, near)
        if exact["pos"] and (exact["ground"] or not exact["body"]):
            break
    if exact:
        exact["cam"] = cam
    return "text" if any_text else "none", exact if exact and (exact["pos"] or exact["ground"]) else None, good or first


def lost_minus(pos, ref, gm=.02):
    """Do these star-system positions in Gm only differ by the sign of a large number? The screen loses a minus, it never makes one up."""
    return near(map(abs, pos), map(abs, ref), gm) and any(p * r < 0 and min(abs(p), abs(r)) > gm for p, r in zip(pos, ref))


def game_window_gone(fn):
    """True while the game isn't in front, asked before a text reader is started for the corner."""
    return fn is look_pop and game_window() is None


class Reader:
    """Watches the log state and reads the popup of every join. on: () -> bool, state: () -> the live log state."""

    def __init__(self, on, state, names, say=lambda s: None, ocr=Ocr, look=look, sleep=time.sleep, now=time.time,
                 look_pop=look_pop, turns=None, near=lambda: ("Nyx I",), look_where=look_where,
                 pace=lambda: None, spots=lambda: ()):
        self.on, self.state, self.names, self.say = on, state, names, say
        self.ocr, self.look, self.sleep, self.now = ocr, look, sleep, now
        self.done = None            # the lobby exit already handled
        self.look_pop, self.eye, self.next = look_pop, None, 0
        # position: often and small. The rest hardly changes, a full look at `full`
        self.look_where, self.full, self.cut = look_where, 0, None
        # is r_displayinfo on? None until it was looked for. Off after three looks without it
        self.shown, self.blank = None, 0
        # spots: star-system positions of the station, planet or moon the game says you're at
        self.spots, self.first, self.odd = spots, None, 0
        self.pace, self.fast = pace, None       # km/s you can be moving at, None: unknown. The fastest since the last sure spot
        self.turns, self.near = turns or sc_where.Turns(), near     # near: () -> the bodies the game says you're at
        self.lock = threading.Lock()        # /showlocation comes from another thread
        self.pos, self.poss = None, []      # {"x", "y", "z" in Gm, "t", "err" in km, "src"}, the last reads
        self.sure = None            # the last spot both lines or /showlocation agreed on
        self.grounds = []
        self.ground = None          # {"x", "y", "z" in km from the middle of "body", "t", "err", "src"}
        self.rough = None           # the same, a reading too coarse or too odd for the marker. It still tells roughly where you are
        self.kept = None            # the time of a /showlocation that still holds (sc_where.Kept), it doesn't get too old
        self.facing = None          # {"head": degrees from north, "down", "t", "id", "body"}, only while the camera is level
        self.pop = None             # {"id": shard, "shard": players, "srv": players, "t": when}
        self.strip, self.seen, self.up = Strip(), [], None
        self.mem, self.mems = None, []      # {"used", "total" in MB, "t"}, the last reads

    def step(self):
        """Handle one join when there is one. True after a look at the screen."""
        if not self.on():
            return False
        t0 = (self.state() or {}).get("joining")
        if not t0 or t0 == self.done or self.now() - t0 > LONG_S:
            return False
        self.done = t0
        votes, seen, last = collections.Counter(), collections.Counter(), self.now()
        eye = self.ocr()
        try:
            if not eye.ready:
                self.say("server name: Windows has no text recognition for your language")
                return True
            while self.on() and self.now() - last < LONG_S:
                st = self.state() or {}
                if st.get("joining") != t0:
                    break
                try:
                    what, name = self.look(eye)
                except ValueError:
                    what, name = "garbled", None        # one bad answer, look again
                except OSError as e:
                    what, name = "failed", None
                    if seen["failed"] >= 3:
                        raise
                    eye.close()                         # a new reader, the old one may be gone
                    eye = self.ocr()
                seen[what] += 1
                if what in ("name", "blur"):
                    last = self.now()
                if name:
                    votes[name] += 1
                self.sleep(LOOK_S)
        except (OSError, ValueError) as e:
            self.say("server name: reader stopped, %s" % e)
        finally:
            eye.close()
        shard = ((self.state() or {}).get("server") or {})
        if votes and shard.get("shard") and (shard.get("t") or 0) >= t0:
            name, n = votes.most_common(1)[0]
            before = self.names.map.get(shard["shard"])
            self.names.put(shard["shard"], name, self.now())
            self.say("server name: %s is %s, %d of %d readings%s" % (
                shard["shard"], name, n, sum(votes.values()), ", was %s" % before if before and before != name else ""))
        else:
            self.say("server name: not read, looks %s" % dict(seen))
        return True

    def step_pop(self):
        """One look at the corner while you're on a server. The text reader stays up between looks."""
        st = (self.state() or {}) if self.on() else {}
        srv = st.get("server") or {}
        if not srv.get("shard") or st.get("joining"):
            return self.rest()
        if self.now() < self.next:
            return None
        self.next = self.now() + POP_S
        try:
            if self.eye is None:
                if game_window_gone(self.look_pop):
                    return None
                self.eye = self.ocr()
                if not self.eye.ready:
                    self.next = self.now() + 3600
                    return self.rest()
            t, near_by = self.now(), tuple(self.near())
            self.hurry()
            if self.up and t < self.full:
                what, exact, self.cut = self.look_where(self.eye, near_by, self.cut)
                self.next = self.now() + WHERE_S
                if exact:
                    self.exact(t, srv["shard"], exact)
                elif what != "text":
                    self.full = 0           # gone, or another window: the full look says so
                return what
            what, got, pos, mem, *rest = self.look_pop(self.eye, self.strip, near_by)
            exact = rest[1] if len(rest) > 1 else None
            if what != "away":
                self.blank = 0 if what == "text" else self.blank + 1
                self.shown = True if what == "text" else False if self.blank >= 3 else self.shown
            if exact:
                self.exact(t, srv["shard"], exact)
                pos = None
            elif rest and rest[0]:
                self.grounds = [q for q in self.grounds if self.now() - q[0] < 13] + [
                    (self.now(), ((self.now(), c), v)) for c, v in rest[0]]
                place = vote_ground([q for _, q in self.grounds])
                body = next((b for b in near_by if place and sc_where.at_radius(b, math.hypot(*place))), None)
                if body:
                    self.take(t, srv["shard"], "screen", None, place, body, 1)
            if mem:
                self.mems = [q for q in self.mems if self.now() - q[0] < 40]
                if any(same_mem(q, mem) for _, q in self.mems):
                    self.mem = {"used": mem[0], "total": mem[1], "t": self.now()}
                self.mems.append((self.now(), mem))
            if pos:
                self.poss = [q for q in self.poss if self.now() - q[0] < 12]
                if pos[1] or any(near(q, pos[0]) for _, q in self.poss):
                    self.take(t, srv["shard"], "screen", pos[0], None, sc_where.body_at(pos[0]), 1)
                self.poss.append((self.now(), pos[0]))
        except (OSError, ValueError):
            self.next = self.now() + 30         # a new reader after a pause
            return self.rest()
        self.seen = [q for q in self.seen if self.now() - q[0] < 12] + ([(self.now(), got)] if got else [])
        pop = agreed([g for _, g in self.seen])
        if pop and got:
            self.pop = {"id": srv["shard"], "shard": pop[0], "srv": pop[1], "t": self.now()}
        if what == "text":
            # the text is up: look more often, it's gone in seconds. Easy again once read, or when it stays up
            self.up = self.up or self.now()
            young = self.now() - self.up < 20
            all_in = pop and got and (not young or self.mem and self.now() - self.mem["t"] < 40)
            self.full = self.now() + (15 if all_in else .7 if young else 5)
            self.next = min(self.full, self.now() + WHERE_S)
        else:
            self.up = None
        return what

    def exact(self, t, shard, e):
        """An exact place off the display. Both lines at once also tell how far the planet has turned."""
        # the turn needs metres, a number read to a kilometre would move every place on the planet
        if e["pos"] and e["ground"] and max(e["err"], e.get("pos_err") or 0) <= 2 * FINE_KM:
            self.turns.measure(e["body"], e["pos"], e["ground"], t)
        self.take(t, shard, "screen", e["pos"], e["ground"], e["body"], e["err"])
        g, turn = self.ground, self.turns.angle(e["body"], t) if e["body"] else None
        if e.get("cam") and turn is not None and g and g["t"] == t:
            got = sc_where.look(e["body"], (g["x"], g["y"], g["z"]), e["cam"], turn)
            if got:
                self.facing = {"head": got[0], "down": got[1], "t": t, "id": shard, "body": e["body"]}

    def fits(self, t, shard, ground, body, turned=True):
        """Can one line of the display on its own be right? An 8 read as a 3 is off by km and looks the same in every enlargement."""
        if math.hypot(*ground) < sc_where.BODIES[body]["r"] - DEEP_KM:
            return False
        old, foot = self.sure, self.fast is not None and self.fast <= FOOT_KMS
        if not turned or not old or old["id"] != shard or old["body"] != body or not 0 <= t - old["t"] < (FOOT_S if foot else SURE_S):
            return True
        return math.dist(ground, old["at"]) < (.03 if foot else .3) + 2 * old.get("err", 0) + (FAST_KMS if self.fast is None else self.fast) * (t - old["t"])

    def hurry(self):
        """Keep the fastest you've been since the last sure spot."""
        v = self.pace()
        self.fast = FAST_KMS if v is None or self.fast is None else max(v, self.fast)

    def signs(self, t, shard, pos, twice=False):
        """A star-system position off the display with its minus back, None when it isn't to be trusted yet. twice: read twice already."""
        for q in self.spots():
            if lost_minus(pos, q):
                return tuple(math.copysign(p, r) if min(abs(p), abs(r)) > .02 else p for p, r in zip(pos, q))
        old = self.pos if self.pos and self.pos["id"] == shard and 0 <= t - self.pos["t"] < SURE_S else None
        if old:
            was = tuple(old[c] for c in "xyz")
            if lost_minus(pos, was, .02 + QUANTUM_GMS * (t - old["t"])):
                return pos if sum(p < 0 for p in pos) > sum(p < 0 for p in was) else None
            # on foot nobody gets far. A lift, a respawn or a ship around you: the third reading in a row counts
            foot = self.fast is not None and self.fast <= FOOT_KMS
            if foot and math.dist(pos, was) * 1e6 > 1 + FOOT_KMS * (t - old["t"]):
                self.odd += 1
                if self.odd < 3:
                    return None
        # nothing to compare with, or far from the planet you were at and by the game still are: a second reading has to say the same.
        # A number can lose most of its digits
        here = [q for q in self.spots() if not old or near(was, q)]
        if not twice and (here or not old) and not any(near(pos, q) for q in self.spots()):
            first, self.first = self.first, (t, shard, pos)
            if not (first and first[1] == shard and t - first[0] < 30 and near(pos, first[2], .02 + QUANTUM_GMS * (t - first[0]))
                    and not lost_minus(pos, first[2], .02 + QUANTUM_GMS * (t - first[0]))):
                return None
        self.odd, self.first = 0, None
        return pos

    def take(self, t, shard, src, pos, ground, body, err):
        """Keep a reading. Without the planet's own line the spot on it comes from its turn, where that is known."""
        with self.lock:
            if pos and math.hypot(*pos) < 1e-4:
                return                              # the main menu and the loading screen stand at zero
            if src == "screen" and pos and not ground:
                right = self.signs(t, shard, pos, err >= 1)
                if right is None:
                    return
                if right != tuple(pos):
                    pos, body = right, sc_where.body_at(right)
            if any(q and q["id"] == shard and q["t"] > t for q in (self.pos if pos else None, self.ground)):
                return                              # a /showlocation came in while this picture was read
            both = src != "screen" or pos and ground        # /showlocation, or two lines of the display that agree
            if src == "screen" and ground and err >= COARSE_KM and self.fast is not None and self.fast <= FOOT_KMS:
                # on foot 50 m and more off is nothing for a marker to stand on
                self.rough = dict(zip("xyz", ground), t=t, id=shard, body=body, err=err, src=src)
                if self.sure and self.sure["id"] == shard and self.sure["body"] == body:
                    return
            if not both and body:
                spot = ground or self.turns.ground(body, pos, t)
                far = spot or sc_where.from_centre(body, pos)       # its turn isn't known yet: the height still tells
                if not self.fits(t, shard, far, body, bool(spot)):
                    self.say("position: %s on %s can't be right, left out" % ([round(v, 1) for v in far], body))
                    return
            if pos:
                self.pos = dict(zip("xyz", pos), t=t, id=shard, err=err, src=src)
                if not ground and body:
                    ground = self.turns.ground(body, pos, t)
                    err = round(err + self.turns.drift(body, sc_where.CLIP_S), 3)
                if not ground and (self.ground or {}).get("body") != body:
                    self.ground = None              # you left
            if ground:
                self.ground = dict(zip("xyz", ground), t=t, id=shard, body=body, err=err, src=src)
                if both and err < COARSE_KM:
                    self.sure = {"at": tuple(ground), "t": t, "id": shard, "body": body, "err": err}
                    self.fast = self.pace()

    def heard(self, pos, t):
        """A position from /showlocation. False without a server."""
        srv = (self.state() or {}).get("server") or {}
        if not srv.get("shard"):
            return False
        self.take(t, srv["shard"], "showlocation", pos, None, sc_where.body_at(pos), FINE_KM)
        return True

    def rest(self):
        if self.eye is not None:
            self.eye.close()
            self.eye = None

    def run(self):
        while True:
            try:
                self.step()
                self.step_pop()
            except Exception as e:      # a trial must never take CSR down
                self.say("server name: %s" % e)
            self.sleep(1.0)
