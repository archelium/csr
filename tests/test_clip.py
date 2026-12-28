"""The real clipboard calls, on a clipboard of their own: a new window station has one, the user's isn't touched."""
import os
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

APART = r"""
import ctypes, sys
sys.path.insert(0, sys.argv[1])
u, vp = ctypes.WinDLL("user32", use_last_error=True), ctypes.c_void_p
u.CreateWindowStationW.restype = u.CreateDesktopW.restype = u.GetProcessWindowStation.restype = vp
u.CreateWindowStationW.argtypes, u.SetProcessWindowStation.argtypes = [ctypes.c_wchar_p, ctypes.c_uint32, ctypes.c_uint32, vp], [vp]
u.CreateDesktopW.argtypes, u.SetThreadDesktop.argtypes = [ctypes.c_wchar_p, vp, vp, ctypes.c_uint32, ctypes.c_uint32, vp], [vp]
u.GetUserObjectInformationW.argtypes = [vp, ctypes.c_int, vp, ctypes.c_uint32, vp]
def name():
    b = ctypes.create_unicode_buffer(200)
    u.GetUserObjectInformationW(u.GetProcessWindowStation(), 2, b, 400, None)
    return b.value
was = name()
st = u.CreateWindowStationW(None, 0, 0x37F, None)
if not st or not u.SetProcessWindowStation(st) or name() == was:
    print("no station", ctypes.get_last_error()); sys.exit(3)
d = u.CreateDesktopW("csrtest", None, None, 0, 0x1FF, None)
if not d or not u.SetThreadDesktop(d):
    print("no desktop", ctypes.get_last_error()); sys.exit(3)
import sc_where
out = []
for text in ("CSR Squad 7K3QF-9XW2M", "\u00e4 \u20ac \U0001f680", ""):
    out += [sc_where.clip_set(text), sc_where.clip_text() == text]
sc_where.clip_set("last")
held = u.OpenClipboard(None)
import threading
r = []
t = threading.Thread(target=lambda: (u.SetThreadDesktop(d), r.append(sc_where.clip_set("no")))); t.start(); t.join(5)
u.CloseClipboard()
out += [bool(held), r, sc_where.clip_text()]
sc_where.clip_set("")
print(out)
"""


@unittest.skipUnless(os.name == "nt", "Windows")
class ClipTests(unittest.TestCase):
    def test_a_text_goes_in_and_comes_out(self):
        r = subprocess.run([sys.executable, "-c", APART, ROOT], capture_output=True, text=True, timeout=30)
        if r.returncode == 3:
            self.skipTest(r.stdout.strip())
        self.assertEqual(r.returncode, 0, r.stderr[-600:])
        self.assertEqual(r.stdout.strip(), str([True, True, True, True, True, True, True, [False], "last"]))


if __name__ == "__main__":
    unittest.main()
