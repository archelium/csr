"""CSR's first page: when it comes, whose main account it asks for, the profiles before the page, and a fresh start from end to end."""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time
import unittest
import urllib.error
import urllib.request
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import sc_csr_first as F  # noqa: E402
import sc_stats  # noqa: E402

NODE = shutil.which("node")
LOG = """<2026-12-2{n}T18:00:00.000Z> Log started on Sun Dec 2{n} 18:00:00 2026
<2026-12-2{n}T18:00:01.000Z> [Notice] <Init> ProductVersion: 5.0.1.{n}
<2026-12-2{n}T18:00:05.000Z> [Notice] <Legacy login response> [CIG-net] User Login Success - Handle[{who}] - Time[1] [Team_GameServices][Login]
<2026-12-2{n}T18:0{n}:09.000Z> [Notice] <Expect Incoming Connection> nickname="{who}" playerGEID=20000000{n} uniqueID=1 [Team_Network]
<2026-12-2{n}T18:3{n}:00.000Z> [Notice] <SystemQuit> CSystem::Quit invoked
"""
# CSR from source with its own data folder, nobody is looked up
START = r"""
import sys,os
if __name__=='__main__':
    sys.path.insert(0,%r);sys.dont_write_bytecode=True;os.environ['LOCALAPPDATA']=sys.argv[1]
    import sc_stats as s
    s._APP_DIR=sys.argv[1];real=s.resolve_channels
    s.resolve_channels=lambda c=None,e=None,strict=False,**k:real(k.get('configured',c),e,True) if k.get('configured',c) else []
    s.profiles_ahead=lambda *a,**k:None;s.fetch_profile_cached=lambda h,force=False:(None,[])
    s.csr_banner=lambda:None
    s.serve(os.path.join(sys.argv[1],'CSR.html'),int(sys.argv[2]),open_browser=False)
"""


class WhenTests(unittest.TestCase):
    def test_only_on_a_first_start(self):
        self.assertTrue(F.wanted({}, 0))
        self.assertFalse(F.wanted({}, 40))                       # an install from before this page
        self.assertTrue(F.wanted({"first": "open"}, 40))         # closed half way
        self.assertFalse(F.wanted({"first": "done"}, 0))
        self.assertFalse(F.wanted(None, 5))

    def test_whose_main_account(self):
        ch = lambda *rows: {"accounts": [{"handle": h, "sessions": n} for h, n in rows]}
        d = {"default_channel": "LIVE", "ch": {"LIVE": ch(("Osei", 3), ("Sable", 30)), "PTU": ch(("Quill", 90))}}
        self.assertEqual(F.accounts(d), {"channel": "LIVE", "accounts": [["Sable", 30], ["Osei", 3]]})
        d = {"default_channel": "PTU", "ch": {"PTU": ch(("Quill", 9), ("Osei", 12))}}
        self.assertEqual(F.accounts(d), {"channel": "PTU", "accounts": [["Osei", 12], ["Quill", 9]]})
        self.assertEqual(F.accounts({"default_channel": "LIVE", "ch": {}})["accounts"], [])


class PageTests(unittest.TestCase):
    PAGE = sc_stats.FIRST_HTML()

    def test_nothing_left_to_fill_in(self):
        self.assertNotRegex(self.PAGE, r"/\*__|<!--__|/\*(FONT|LEAN)\*/|<!--ICON-->")
        self.assertIn("Hanken Grotesk", self.PAGE)
        self.assertNotIn("Welcome", self.PAGE)

    @unittest.skipUnless(NODE, "node not installed")
    def test_script_parses(self):
        js = "\n".join(re.findall(r"<script>(.*?)</script>", self.PAGE, re.S))
        r = subprocess.run([NODE, "--check", "-"], input=js, capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr[:400])

    def test_easy_on_the_graphics_card(self):
        for part in ("document.hidden||now-M.last<32", "1.3e6", "'low-power'", "prefers-reduced-motion:reduce", "webglcontextlost"):
            self.assertIn(part, self.PAGE)

    def test_every_step_of_the_scan_has_words(self):
        with open(os.path.join(ROOT, "sc_stats.py"), encoding="utf-8") as fh:
            src = fh.read()
        for phase in set(re.findall(r'set_progress\([^"\n]*"([^"]+)"', src)):
            self.assertIn(f"'{phase}'", F.PAGE_JS, phase)


class ProfileTests(unittest.TestCase):
    def test_a_few_at_once_and_only_who_is_missing(self):
        lock, now, most, asked = threading.Lock(), [0], [0], []

        def look(h, force=False):
            with lock:
                now[0] += 1
                most[0] = max(most[0], now[0])
                asked.append(h)
            time.sleep(.03)
            with lock:
                now[0] -= 1
        with mock.patch.object(sc_stats, "fetch_profile_cached", look), mock.patch.object(sc_stats, "profile_fresh", lambda h: h == "a"), mock.patch.dict(sc_stats._PROGRESS):
            sc_stats.profiles_ahead(["a", "b", "c", "b", "d", "e", "f", "g", None])
            self.assertEqual(sorted(asked), list("bcdefg"))
            self.assertTrue(1 < most[0] <= sc_stats.PROFILES_AT_ONCE)
            self.assertAlmostEqual(sc_stats._PROGRESS["frac"], .94)


class FreshStart(unittest.TestCase):
    """the server of a new install: folder, scan, main account, tour, dashboard"""

    def setUp(self):
        self.dir = tempfile.mkdtemp(prefix="csr-first-")
        self.addCleanup(shutil.rmtree, self.dir, ignore_errors=True)
        self.data = os.path.join(self.dir, "data")
        os.makedirs(self.data)
        self.game = os.path.join(self.dir, "StarCitizen")
        logs = os.path.join(self.game, "LIVE", "logbackups")
        os.makedirs(logs)
        for n, who in enumerate(("Sable", "Sable", "Osei")):
            with open(os.path.join(logs, f"Game Build(1000{n}) 2{n} Dec 26 (18 0{n} 00).log"), "w", encoding="utf-8") as fh:
                fh.write(LOG.format(n=n, who=who))
        run = os.path.join(self.dir, "run.py")
        with open(run, "w", encoding="utf-8") as fh:
            fh.write(START % ROOT)
        import socket
        with socket.socket() as s:
            s.bind(("127.0.0.1", 0))
            self.port = s.getsockname()[1]
        self.start = lambda: subprocess.Popen([sys.executable, "-B", run, self.data, str(self.port)], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

    def ask(self, path, body=None):
        r = urllib.request.Request(f"http://127.0.0.1:{self.port}{path}", None if body is None else json.dumps(body).encode(), {"Content-Type": "application/json"})
        return urllib.request.urlopen(r, timeout=20).read().decode("utf-8")

    def until(self, ok, s=40):
        end = time.time() + s
        while time.time() < end:
            try:
                j = json.loads(self.ask("/api/first"))
                if ok(j):
                    return j
            except OSError:
                pass
            time.sleep(.1)
        self.fail("no answer in time")

    def config(self):
        with open(os.path.join(self.data, "csr_config.json"), encoding="utf-8") as fh:
            return json.load(fh)

    def test_from_the_folder_to_the_dashboard(self):
        p = self.start()
        try:
            j = self.until(lambda j: True)
            self.assertFalse(j["work"] or j["ready"] or j["finished"])
            self.assertIn("CSRFIRST", self.ask("/"))
            self.assertFalse(json.loads(self.ask("/api/set-folder", {"path": self.dir}))["ok"])
            self.assertTrue(json.loads(self.ask("/api/set-folder", {"path": self.game}))["ok"])
            self.ask("/api/refresh", {})
            j = self.until(lambda j: j["ready"])
            self.assertEqual((j["who"], j["sessions"], j["main"]), ({"channel": "LIVE", "accounts": [["Sable", 2], ["Osei", 1]]}, 3, None))
            self.assertIn("CSRFIRST", self.ask("/"))                          # not finished: a reload stays here
            self.assertFalse(json.loads(self.ask("/api/first", {"main": {"LIVE": "Nobody"}}))["ok"])
            self.assertTrue(json.loads(self.ask("/api/first", {"main": {"LIVE": "Osei"}}))["ok"])
            self.assertEqual(json.loads(self.ask("/api/first"))["main"], "Osei")
            self.assertEqual(self.config()["first"], "open")
            self.assertTrue(json.loads(self.ask("/api/first", {"done": True, "tour": True}))["ok"])
            page = self.ask("/")
            self.assertNotIn("CSRFIRST", page)
            self.assertIn('"Osei"', page)
            c = self.config()
            self.assertEqual((c["first"], c["tour"]), ("done", "open"))
            self.assertTrue(json.loads(self.ask("/api/tour", {"state": "done"}))["ok"])
            self.assertFalse(json.loads(self.ask("/api/tour", {"state": "again"}))["ok"])
            self.assertEqual(self.config()["tour"], "done")
        finally:
            p.kill()
            p.wait()

    def test_an_empty_folder_says_so(self):
        shutil.rmtree(os.path.join(self.game, "LIVE", "logbackups"))
        os.makedirs(os.path.join(self.game, "LIVE", "logbackups"))
        with open(os.path.join(self.data, "csr_config.json"), "w", encoding="utf-8") as fh:
            json.dump({"live_path": self.game}, fh)
        p = self.start()
        try:
            self.until(lambda j: True)
            try:
                self.ask("/api/refresh", {})
            except urllib.error.HTTPError as e:
                self.assertEqual(e.code, 500)
                e.close()
            self.assertIn("No logs in this folder", self.until(lambda j: j["error"])["error"])
        finally:
            p.kill()
            p.wait()


if __name__ == "__main__":
    unittest.main()
