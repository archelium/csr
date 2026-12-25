"""Trial: what the game only shows on the screen. The server's two-word name off the join popup ("Connecting to
responsive_vacuum."), and the player count off r_displayinfo's "pop. [shard 29, srv 3]". The game writes neither
anywhere. Looks only at the game's own window while it is in front: the whole picture between the lobby and the join,
the top right corner every 2 s while you play.
Pictures stay in memory. Text recognition is the one built into Windows, run in a hidden PowerShell."""
import collections
import ctypes
import json
import os
import re
import struct
import subprocess
import threading
import time

LOOK_S = 0.35           # between looks, the popup can be gone in a second or two
LONG_S = 900            # stop looking after this long without a popup
TITLE_RE = re.compile(r"SERVER\s*QUEUE", re.I)
NAME_RE = re.compile(r"onnecting\s+to\s+([a-z]{3,20})[ _]{1,2}([a-z]{3,20})(?![a-z_])", re.I)
GAME_EXE = "starcitizen.exe"
POP_S = 2.0             # between looks at the corner while you play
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
 [Console]::Out.WriteLine((ConvertTo-Json @{l=$l} -Compress -Depth 4));[Console]::Out.Flush()
}
"""


def lines_of(raw):
    """The reader's answer as [(text, [x, y, w, h]), ...]. PowerShell 5 leaves control characters in its JSON as
    they are, strict parsing stopped the trial on its first real join (2026-12-25)."""
    d = json.loads(raw.decode("utf-8", "replace"), strict=False)
    return [(re.sub(r"[\x00-\x1f\x7f]+", " ", x.get("t") or ""), x.get("r") or [0, 0, 0, 0]) for x in d.get("l") or []]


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

    def read(self, w, h, raw, grow=1):
        """[(text, [x, y, w, h]), ...] of a BGRX picture, top row first."""
        self.p.stdin.write(struct.pack("<iii", w, h, grow) + raw)
        self.p.stdin.flush()
        line = self._line(10)
        if not line:
            raise OSError("text reader ended")
        return lines_of(line)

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
    m = NAME_RE.search(" ".join(t for t, _ in lines))
    return (m.group(1) + "_" + m.group(2)).lower() if m else None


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


_KM = r"(-?)\s?(\d{1,9})(?:[.,%]\d{0,4})?\s*km"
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


GROUND_NUM = re.compile(r"(?<![\d.,])([-\u2013\u2014~]*)\s?(\d{2,4})\s?['.,\u00b7]")
GROUND_NEAR = 4                 # readings of the last seconds are one place: that far you get at 300 m/s
GROUND_R = (900, 1300)          # km from the planet's centre: Nyx I is 1000 km, up to a high orbit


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


def ground_in(lines):
    """[(x, y, z)] in whole km from the planet's centre, from its own zone line ("Zone: nyx1 Pos: -704.2521km ..."): the
    decimals flicker while you move. The other zones' numbers are far too small, only a triple as long as the planet's
    radius counts."""
    out = []
    for t in rows_of(lines):
        n = [(-1 if a else 1) * int(b) for a, b in GROUND_NUM.findall(t)]
        for k in range(len(n) - 2):
            if GROUND_R[0] <= sum(c * c for c in n[k:k + 3]) ** .5 <= GROUND_R[1]:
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


def look_ground(ocr, raw, w, h):
    """[(picture, (x, y, z))]: what eight cleaned pictures of the zone lines say about the place on the planet."""
    seen = []
    for cut in (180, 190, 200, 210):
        pic = text_only(raw, w, h, cut)
        for grow in (2, 3):
            seen += [(cut, v) for v in ground_in(ocr.read(*pic, grow))]
    return seen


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


def look_pop(ocr, strip, window=game_window, shot=grab, now=time.time):
    """One look at the corner: ("away" | "none" | "text", [counts read], position or None, video memory or None,
    readings of the place on the planet)."""
    win = window()
    if win is None:
        return "away", [], None, None, None
    x, y, w, h = win
    cw, ch = int(w * POP_W), int(h * POP_H)
    raw = shot(x + w - cw, y, cw, ch, cw, ch)
    if not any(re.search(r"shard|pop\W|fps|srv|server", t, re.I) for t, _ in ocr.read(cw, ch, raw)):
        return "none", [], None, None, None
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
    pos = pos_in(lines)
    return "text", [g for g in got if g], pos, mem, [] if pos else look_ground(ocr, raw, cw, ch)


def agreed(looks):
    """The count at least two looks agree on, None when nothing or two different ones do. looks: [[counts], ...]"""
    n = collections.Counter(c for got in looks for c in set(got)).most_common(2)
    return n[0][0] if n and n[0][1] >= 2 and (len(n) < 2 or n[0][1] > n[1][1]) else None


class Names:
    """Shard id -> name, kept in a small file."""

    def __init__(self, path):
        self.path, self.map = path, {}
        try:
            with open(path, encoding="utf-8") as fh:
                d = json.load(fh)
            self.map = {k: v for k, v in d.items() if isinstance(v, str)} if isinstance(d, dict) else {}
        except (OSError, ValueError):
            pass

    def put(self, shard, name):
        self.map.pop(shard, None)
        self.map[shard] = name
        self.map = dict(list(self.map.items())[-200:])
        try:
            tmp = self.path + ".part"
            with open(tmp, "w", encoding="utf-8") as fh:
                json.dump(self.map, fh, indent=1)
            os.replace(tmp, self.path)
        except OSError:
            pass


def game_window_gone(fn):
    """True while the game isn't in front, asked before a text reader is started for the corner."""
    return fn is look_pop and game_window() is None


class Reader:
    """Watches the log state and reads the popup of every join. on: () -> bool, state: () -> the live log state."""

    def __init__(self, on, state, names, say=lambda s: None, ocr=Ocr, look=look, sleep=time.sleep, now=time.time,
                 look_pop=look_pop):
        self.on, self.state, self.names, self.say = on, state, names, say
        self.ocr, self.look, self.sleep, self.now = ocr, look, sleep, now
        self.done = None            # the lobby exit already handled
        self.look_pop, self.eye, self.next = look_pop, None, 0
        self.pos, self.poss = None, []      # {"x", "y", "z" in Gm, "t"}, the last reads
        self.grounds = []
        self.ground = None          # {"x", "y", "z" in km from the planet's centre, "t"}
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
            self.names.put(shard["shard"], name)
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
            what, got, pos, mem, *rest = self.look_pop(self.eye, self.strip)
            if rest and rest[0]:
                self.grounds = [q for q in self.grounds if self.now() - q[0] < 13] + [
                    (self.now(), ((self.now(), c), v)) for c, v in rest[0]]
                place = vote_ground([q for _, q in self.grounds])
                if place:
                    self.ground = dict(zip("xyz", place), t=self.now(), id=srv["shard"])
            if mem:
                self.mems = [q for q in self.mems if self.now() - q[0] < 40]
                if any(same_mem(q, mem) for _, q in self.mems):
                    self.mem = {"used": mem[0], "total": mem[1], "t": self.now()}
                self.mems.append((self.now(), mem))
            if pos:
                self.poss = [q for q in self.poss if self.now() - q[0] < 12]
                if pos[1] or any(near(q, pos[0]) for _, q in self.poss):
                    self.pos = dict(zip("xyz", pos[0]), t=self.now(), id=srv["shard"])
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
            self.next = self.now() + (15 if all_in else .7 if young else 5)
        else:
            self.up = None
        return what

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
