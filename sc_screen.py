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


def look_pop(ocr, window=game_window, shot=grab):
    """One look at the corner: (what, counts, the line that didn't parse)."""
    win = window()
    if win is None:
        return "away", None, None
    x, y, w, h = win
    cw, ch = int(w * POP_W), int(h * POP_H)
    raw = shot(x + w - cw, y, cw, ch, cw, ch)
    lines = ocr.read(cw, ch, raw)
    if h <= 1700 and any(re.search(r"shard|pop\W|fps|srv|server", t, re.I) for t, _ in lines):
        lines = ocr.read(cw, ch, raw, 2)        # display text is there: once more, twice as large
    pop = pop_in(lines)
    if pop:
        return "pop", pop, None
    odd = next((t for t, _ in lines if re.search(r"shard\W{0,3}[\dOolI|]", t, re.I)), None)
    return ("odd" if odd else "none"), None, odd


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
        self.pop = None             # {"id": shard, "shard": players, "srv": players, "t": when}
        self.told = 0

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
            what, pop, odd = self.look_pop(self.eye)
        except (OSError, ValueError):
            self.next = self.now() + 30         # a new reader after a pause
            return self.rest()
        if pop:
            self.pop = {"id": srv["shard"], "shard": pop[0], "srv": pop[1], "t": self.now()}
        elif odd and self.told < 5:
            self.told += 1
            self.say("player count: could not read %r" % odd[:80])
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
