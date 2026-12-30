"""The updater: which release, the download, the swap and the undo. GitHub is a local server here."""
import hashlib
import http.server
import json
import os
import re
import sys
import tempfile
import threading
import time
import unittest
import unittest.mock
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_update as U  # noqa: E402

os.environ.pop("CSR_NO_UPDATE_CHECK", None)      # set for test copies of CSR, these tests are about the check itself

EXE = bytes(range(256)) * 4096                 # 1 MB
SHA = hashlib.sha256(EXE).hexdigest()


def gh(tag, pre=True, body="", **asset):
    a = {"name": "CSR.exe", "state": "uploaded", "size": len(EXE), "digest": "sha256:" + SHA,
         "browser_download_url": f"{U.DOWNLOAD_PREFIX}{tag}/CSR.exe"}
    a.update(asset)
    return {"tag_name": tag, "prerelease": pre, "draft": False, "html_url": "https://github.com/x", "body": body,
            "published_at": "2026-12-28T00:00:00Z", "assets": [a]}


class PickTests(unittest.TestCase):
    def pick(self, rel, cur, betas):
        t = U.pick_target(U.slim_releases(rel), cur, betas)
        return t and t["tag"]

    def test_betas_only_when_wanted(self):
        rel = [gh("v2.1.0-beta.1"), gh("v2.0.0", pre=False)]
        self.assertEqual(self.pick(rel, "2.0.0-beta.9", True), "v2.1.0-beta.1")
        self.assertEqual(self.pick(rel, "2.0.0-beta.9", False), "v2.0.0")
        self.assertIsNone(self.pick(rel, "2.0.0", False))

    def test_never_a_downgrade(self):
        rel = [gh("v2.0.0-beta.3"), gh("v1.11.0", pre=False)]
        self.assertIsNone(self.pick(rel, "2.0.0-beta.3", True))
        self.assertIsNone(self.pick(rel, "2.0.0-beta.4", True))
        self.assertIsNone(self.pick(rel, "2.0.0-beta.3", False))     # stays until a newer stable

    def test_an_asset_with_anything_off_is_refused(self):
        ok = U.slim_releases([gh("v2.0.0")])[0]["asset"]
        self.assertEqual(ok["sha256"], SHA)
        for bad in ({"name": "csr.zip"}, {"digest": None}, {"digest": "sha256:12"}, {"digest": "md5:" + SHA},
                    {"size": U.MAX_SIZE + 1}, {"size": "9"}, {"state": "new"},
                    {"browser_download_url": "https://evil.example/CSR.exe"},
                    {"browser_download_url": U.DOWNLOAD_PREFIX + "v1.0.0/CSR.exe"}):
            self.assertIsNone(U.slim_releases([gh("v2.0.0", **bad)])[0]["asset"], bad)


class NotesTests(unittest.TestCase):
    BODY = ("Intro.\r\n\r\n### Added\n- **Pips,** off by `default`.\n  Second line.\n- See [here](https://x.y).\n\n"
            "### Fixed\n- <script>alert(1)</script>\n\n### SHA-256\n```\n- abc  CSR.exe\n```\n")

    def test_the_newest_changelog_shows_in_full(self):
        with open(os.path.join(os.path.dirname(U.__file__), "CHANGELOG.md"), encoding="utf-8") as fh:
            c = fh.read()
        top = re.search(r"^## \[2\.0\.0-beta\.\d+\][^\n]*\n(.*?)^## \[", c, re.S | re.M).group(1)
        n = U.parse_notes(top)
        self.assertEqual(list(n), [h for h in ("New in CSR", "New in Kestrel", "Improved", "Fixed") if "### " + h + "\n" in top])
        self.assertEqual(sum(map(len, n.values())), len(re.findall(r"^- ", top, re.M)))

    def test_headings_and_items(self):
        n = U.parse_notes(self.BODY)
        self.assertEqual(list(n), ["New", "Fixed"])
        self.assertEqual(n["New"][0], [["b", "Pips,"], ["", " off by "], ["code", "default"], ["", ". Second line."]])
        self.assertEqual(n["New"][1], [["", "See "], ["", "here"], ["", "."]])
        self.assertEqual(n["Fixed"][0], [["", "<script>alert(1)</script>"]])     # text, the page escapes it

    def test_skipped_betas_are_all_there(self):
        rel = U.slim_releases([gh("v2.0.0", pre=False), gh("v2.0.0-beta.26"), gh("v2.0.0-beta.25"), gh("v2.0.0-beta.24")])
        vs = lambda a, b: [n["version"] for n in U.notes_between(rel, a, b)]
        self.assertEqual(vs("2.0.0-beta.24", "2.0.0-beta.26"), ["2.0.0-beta.26", "2.0.0-beta.25"])
        self.assertEqual(vs("2.0.0-beta.24", "2.0.0"), ["2.0.0"])


class Server(http.server.BaseHTTPRequestHandler):
    blob, cut, redirect, ranges, slow = EXE, None, None, [], 0

    def log_message(self, *a):
        pass

    def do_GET(self):
        s = Server
        if s.redirect:
            self.send_response(302)
            self.send_header("Location", s.redirect)
            self.end_headers()
            return
        m = re.match(r"bytes=(\d+)-", self.headers.get("Range") or "")
        at = int(m[1]) if m else 0
        s.ranges.append(at)
        self.send_response(206 if at else 200)
        if at:
            self.send_header("Content-Range", f"bytes {at}-{len(s.blob) - 1}/{len(s.blob)}")
        self.send_header("Content-Length", str(len(s.blob) - at))
        self.end_headers()
        end = s.cut or len(s.blob)
        try:
            for i in range(at, end, 65536):
                self.wfile.write(s.blob[i:min(end, i + 65536)])
                time.sleep(s.slow)
        except OSError:
            pass


class Base(unittest.TestCase):
    def setUp(self):
        self.srv = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Server)
        threading.Thread(target=self.srv.serve_forever, args=(.02,), daemon=True).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)
        Server.blob, Server.cut, Server.redirect, Server.ranges, Server.slow = EXE, None, None, [], 0
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dir = d.name
        root = f"http://127.0.0.1:{self.srv.server_port}/"
        for k, v in (("SCHEME", "http"), ("HOSTS", frozenset({"127.0.0.1"})), ("DOWNLOAD_PREFIX", root)):
            p = mock.patch.object(U, k, v)
            p.start()
            self.addCleanup(p.stop)


class DownloadTests(Base):
    def get(self, tick=lambda n: None):
        a = U.slim_releases([gh("v2.0.0")])[0]["asset"]
        self.part = os.path.join(self.dir, "x.part")
        U.download(a, self.part, tick)
        return U.sha256_file(self.part)

    def test_whole(self):
        self.assertEqual(self.get(), SHA)

    def test_cut_off_then_resumed(self):
        Server.cut = 300000
        with self.assertRaises(U.UpdateError) as e:
            self.get()
        self.assertEqual(e.exception.code, "offline")
        have = os.path.getsize(self.part)
        self.assertGreater(have, 0)
        Server.cut = None
        self.assertEqual(self.get(), SHA)
        self.assertEqual(Server.ranges, [0, have])

    def test_cancelled_keeps_what_is_there(self):
        def tick(n):
            if n > 200000:
                raise U.Cancelled()
        with self.assertRaises(U.Cancelled):
            self.get(tick)
        self.assertEqual(self.get(), SHA)
        self.assertGreater(Server.ranges[1], 200000)

    def test_too_long(self):
        Server.blob = EXE + b"more" * 200000
        with self.assertRaises(U.UpdateError) as e:
            self.get()
        self.assertEqual(e.exception.code, "damaged")
        self.assertFalse(os.path.exists(self.part))

    def test_redirect_elsewhere_refused(self):
        for to in ("http://localhost:1/x", "https://127.0.0.1/x", "file:///c:/x"):
            Server.redirect = to
            with self.assertRaises((U.UpdateError, OSError)):
                self.get()
            self.assertFalse(os.path.exists(self.part))

    def test_disk_full(self):
        with mock.patch.object(U.shutil, "disk_usage", return_value=mock.Mock(free=1000)):
            with self.assertRaises(U.UpdateError) as e:
                self.get()
        self.assertEqual(e.exception.code, "space")

    def test_certificates_are_checked(self):
        import ssl
        real, seen = ssl.create_default_context, []
        with mock.patch.object(U.ssl, "create_default_context", side_effect=lambda: seen.append(real()) or seen[-1]):
            self.get()
        self.assertEqual(seen[0].verify_mode, ssl.CERT_REQUIRED)
        self.assertTrue(seen[0].check_hostname)


class SwapTests(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory(prefix="with space ")
        self.addCleanup(d.cleanup)
        self.dir, self.exe = d.name, os.path.join(d.name, "CSR.exe")
        self.write("CSR.exe", b"old")
        self.write("staged", b"new")
        self.sw = U.Swap(self.exe)

    def write(self, n, b):
        with open(os.path.join(self.dir, n), "wb") as fh:
            fh.write(b)

    def read(self, p):
        with open(p, "rb") as fh:
            return fh.read()

    def test_there_and_back(self):
        self.write("CSR-previous.exe", b"older")
        self.sw.place(os.path.join(self.dir, "staged"), hashlib.sha256(b"new").hexdigest())
        self.sw.forward()
        self.assertEqual((self.read(self.exe), self.read(self.sw.prev)), (b"new", b"old"))
        self.assertFalse(os.path.exists(self.sw.new))
        self.sw.back()
        self.assertEqual(self.read(self.exe), b"old")
        self.assertEqual(sorted(os.listdir(self.dir)), ["CSR.exe", "staged"])

    def test_a_changed_copy_is_refused(self):
        with self.assertRaises(U.UpdateError):
            self.sw.place(os.path.join(self.dir, "staged"), SHA)
        self.assertFalse(os.path.exists(self.sw.new))
        self.assertEqual(self.read(self.exe), b"old")

    def test_data_goes_back(self):
        self.write("csr_archive.json", b"1")
        U.backup_data(self.dir)
        self.write("csr_archive.json", b"2")
        self.write("csr_prefs.json", b"kept")
        U.restore_data(self.dir)
        self.assertEqual(self.read(os.path.join(self.dir, "csr_archive.json")), b"1")
        self.assertEqual(self.read(os.path.join(self.dir, "csr_prefs.json")), b"kept")

    @unittest.skipUnless(os.name == "nt", "Windows events")
    def test_helper_swaps_and_undoes(self):
        token, sha = "ab" * 16, hashlib.sha256(b"new").hexdigest()
        staged, code = os.path.join(self.dir, "staged"), []
        ev = U.Events(token, create=True)
        self.addCleanup(ev.close)
        t = threading.Thread(target=lambda: code.append(U.apply_update(self.exe, staged, sha, token)))
        t.start()
        self.assertEqual(ev.wait(("ready",), 5), "ready")
        self.assertEqual(self.read(self.exe), b"old")            # nothing before "go"
        ev.set("go")
        self.assertEqual(ev.wait(("swapped",), 5), "swapped")
        self.assertEqual(self.read(self.exe), b"new")
        ev.set("undo")
        self.assertEqual(ev.wait(("undone",), 5), "undone")
        t.join(5)
        self.assertEqual((self.read(self.exe), code), (b"old", [0]))

    @unittest.skipUnless(os.name == "nt", "Windows events")
    def test_helper_refuses_bad_input(self):
        staged, sha = os.path.join(self.dir, "staged"), hashlib.sha256(b"new").hexdigest()
        self.assertEqual(U.apply_update(self.exe, "staged", sha, "ab" * 16), 2)
        self.assertEqual(U.apply_update(self.exe, staged, "zz", "ab" * 16), 2)
        self.assertEqual(U.apply_update(self.exe, staged, sha, "../x"), 2)
        ev = U.Events("cd" * 16, create=True)
        self.addCleanup(ev.close)
        self.assertEqual(U.apply_update(self.exe, staged, SHA, "cd" * 16), 3)
        self.assertEqual(self.read(self.exe), b"old")


class Host:
    port = base_port = 1

    def __init__(self):
        self.cfg, self.block, self.page, self.logs = {}, None, 0.0, []

    def config(self):
        return self.cfg

    def save_config(self, **kv):
        self.cfg.update(kv)
        return self.cfg

    def blocked(self):
        return self.block

    def last_page(self):
        return self.page

    def log(self, t):
        self.logs.append(t)


class UpdaterTests(Base):
    def setUp(self):
        super().setUp()
        self.host, self.clock = Host(), 1_000_000.0
        self.exe = os.path.join(self.dir, "CSR.exe")
        with open(self.exe, "wb") as fh:
            fh.write(b"old")
        self.data = os.path.join(self.dir, "CSR-data")
        os.makedirs(self.data)
        self.rel = [gh("v2.0.0-beta.27"), gh("v2.0.0-beta.26")]
        self.installs, self.selftests = [], []
        for k, v in (("fetch_releases", lambda: U.slim_releases(self.rel)),
                     ("run_self_test", lambda *a: self.selftests.append(a))):
            p = mock.patch.object(U, k, v)
            p.start()
            self.addCleanup(p.stop)
        self.make()

    def make(self, version="2.0.0-beta.26"):
        self.u = U.Updater(self.host, version, self.data, self.exe, now=lambda: self.clock)
        self.u._install = lambda v, *a: self.installs.append(v)
        self.u.check(force=True)
        return self.u

    def done(self):
        self.u.thread.join(20)
        self.assertFalse(self.u.thread.is_alive())
        return self.u.st["phase"]

    def test_state_for_the_page(self):
        s = self.u.state()
        self.assertEqual((s["mode"], s["betas"], s["phase"]), ("ask", True, "idle"))
        self.assertEqual((s["target"]["version"], s["target"]["can"], s["target"]["admin"], s["target"]["count"]),
                         ("2.0.0-beta.27", True, False, 1))
        json.dumps(s)

    def test_one_click(self):
        self.assertTrue(self.u.start())
        self.done()
        self.assertEqual(self.installs, ["2.0.0-beta.27"])
        self.assertEqual(len(self.selftests), 1)

    def test_wrong_hash_never_runs(self):
        Server.blob = EXE[:-1] + b"x"
        self.u.start()
        self.assertEqual((self.done(), self.u.st["error"]), ("failed", "damaged"))
        self.assertEqual((self.installs, self.selftests), ([], []))
        self.assertEqual(os.listdir(self.u.dir), [])

    def test_self_test_failure_changes_nothing(self):
        with mock.patch.object(U, "run_self_test", side_effect=U.UpdateError("selftest")):
            self.u.start()
            self.assertEqual((self.done(), self.u.st["error"]), ("failed", "selftest"))
        self.assertEqual(self.installs, [])
        self.assertEqual(self.host.cfg["updates"]["skip"], ["2.0.0-beta.27"])

    def test_no_asset_or_no_exe_can_not_start(self):
        self.rel = [gh("v2.0.0-beta.27", digest=None)]
        self.clock += U.GAP_S
        self.u.check(force=True)
        self.assertFalse(self.u.state()["target"]["can"])
        self.assertFalse(self.u.start())

    def test_game_running_queues_and_starts_10_minutes_after(self):
        self.host.block = "game"
        self.assertTrue(self.u.start())
        self.assertEqual(self.u.st["phase"], "queued")
        self.u.tick()
        self.make()                                   # CSR restarted in between
        self.assertEqual(self.u.st["phase"], "queued")
        self.u.tick()
        self.host.block = None
        self.clock += 500
        self.u.tick()
        self.assertEqual(self.u.st["phase"], "queued")
        self.clock += 200
        self.u.tick()
        self.done()
        self.assertEqual(self.installs, ["2.0.0-beta.27"])

    def test_game_started_during_the_download(self):
        Server.slow = .08
        self.u.start()
        time.sleep(.2)
        self.host.block = "game"
        with mock.patch.object(U.time, "monotonic", side_effect=lambda t=time.monotonic: t() + 100 * time.time()):
            self.assertEqual(self.done(), "queued")
        self.assertEqual(self.installs, [])

    def test_cancel(self):
        Server.slow = .08
        self.u.start()
        time.sleep(.3)
        self.assertTrue(self.u.cancel())
        self.assertEqual(self.done(), "idle")
        self.assertEqual(self.installs, [])
        self.assertTrue(any(f.endswith(".part") for f in os.listdir(self.u.dir)))

    def test_scan_is_waited_for(self):
        self.host.block = "scan"
        self.u.start()
        end = time.time() + 5
        while self.u.st["waiting"] != "scan" and time.time() < end:
            time.sleep(.05)
        self.assertEqual((self.u.st["waiting"], self.installs), ("scan", []))
        self.host.block = None
        self.done()
        self.assertEqual(self.installs, ["2.0.0-beta.27"])

    def auto(self):
        self.assertTrue(self.u.set_settings({"mode": "auto"}))

    def test_ask_does_nothing_by_itself(self):
        self.clock += 9999
        self.u.tick()
        self.assertIsNone(self.u.thread)

    def test_automatic_waits_for_the_page_to_close(self):
        self.auto()
        self.u.tick()
        self.assertIsNone(self.u.thread)              # just started
        self.clock += 500
        self.host.page = self.clock
        self.u.tick()
        self.assertEqual(self.done(), "ready")
        self.assertEqual(self.installs, [])
        self.u.tick()
        self.assertEqual(self.u.st["phase"], "ready")
        self.clock += 601
        self.u.tick()
        self.done()
        self.assertEqual(self.installs, ["2.0.0-beta.27"])

    def test_automatic_not_while_playing(self):
        self.auto()
        self.host.block = "recording"
        self.clock += 9999
        self.u.tick()
        self.host.block = None
        self.clock += 300
        self.u.tick()
        self.assertIsNone(self.u.thread)

    def test_automatic_leaves_a_failed_version_alone(self):
        self.auto()
        self.host.cfg["updates"]["skip"] = ["2.0.0-beta.27"]
        self.clock += 9999
        self.u.tick()
        self.assertIsNone(self.u.thread)
        self.rel.insert(0, gh("v2.0.0-beta.28"))
        self.clock += U.CHECK_S
        self.u.tick()
        self.done()
        self.assertEqual(self.installs, ["2.0.0-beta.28"])

    def test_automatic_never_asks_for_admin_rights(self):
        self.auto()
        self.u._can_write = False
        self.clock += 9999
        self.u.tick()
        self.assertEqual(self.done(), "ready")
        self.clock += 9999
        self.u.tick()
        self.assertEqual(self.u.st["phase"], "ready")
        self.assertEqual(self.installs, [])

    def test_ready_moves_on_to_a_newer_version(self):
        self.auto()
        self.clock += 9999
        self.host.page = self.clock
        self.u.tick()
        self.assertEqual(self.done(), "ready")
        self.rel.insert(0, gh("v2.0.0-beta.28"))
        self.clock += U.CHECK_S
        self.host.page = self.clock
        self.u.tick()
        self.assertEqual(self.done(), "ready")
        self.assertEqual(self.u.st["target"], "2.0.0-beta.28")
        self.assertEqual(os.listdir(self.u.dir), ["CSR-2.0.0-beta.28.exe"])

    def test_settings(self):
        for bad in (None, {}, {"mode": "x"}, {"betas": 1}, {"mode": "ask", "skip": []}):
            self.assertFalse(self.u.set_settings(bad))
        self.assertTrue(self.u.set_settings({"mode": "off"}))
        self.assertIs(self.host.cfg["check_updates"], False)
        self.assertIsNone(self.u.state()["target"])
        self.assertTrue(self.u.set_settings({"mode": "ask", "betas": False}))
        self.assertIs(self.host.cfg["check_updates"], True)
        self.assertIsNone(self.u.state()["target"])          # betas only on the list

    def test_the_old_off_switch_still_counts(self):
        self.host.cfg["check_updates"] = False
        self.assertEqual(self.u.mode(), "off")
        with mock.patch.object(U, "fetch_releases", side_effect=AssertionError):
            self.clock += 9 * U.CHECK_S
            self.u.tick()

    def test_checks_at_the_start_and_every_hour(self):
        new = lambda: U.Updater(self.host, "2.0.0-beta.26", self.data, self.exe, now=lambda: self.clock)      # noqa: E731, make() forces a check
        with mock.patch.object(U, "fetch_releases", return_value=[]) as get:
            self.clock += U.GAP_S
            self.u.check(force=True)
            for wait, calls in ((U.CHECK_S - 1, 1), (1, 2), (60, 2)):
                self.clock += wait
                self.u.check()
                self.assertEqual(get.call_count, calls)
            u = new()                             # started again a minute after the last check: not again
            u.check()
            self.assertEqual(get.call_count, 2)
            self.clock += U.START_S
            u.check()                             # same run: once an hour
            self.assertEqual(get.call_count, 2)
            new().check()                         # the next start asks
            self.assertEqual(get.call_count, 3)

    def test_by_hand_not_twice_within_seconds(self):
        with mock.patch.object(U, "fetch_releases", return_value=[]) as get:
            for wait, calls in ((1, 0), (U.GAP_S - 1, 1), (1, 1), (U.GAP_S, 2)):
                self.clock += wait
                self.assertTrue(self.u.check(force=True))
                self.assertEqual(get.call_count, calls)
        self.clock += U.GAP_S
        with mock.patch.object(U, "fetch_releases", side_effect=U.urllib.error.HTTPError("x", 403, "limit", {}, None)) as get:
            self.assertEqual([self.u.check(force=True), self.u.check(force=True)], [False, False])     # no "all good" for the second
            self.assertEqual(get.call_count, 1)
        self.clock += U.GAP_S
        with mock.patch.object(U, "fetch_releases", side_effect=OSError("down")):
            self.assertFalse(self.u.check(force=True))
        self.assertTrue(self.u.check(force=True))               # back online: no wait

    def test_update_takes_the_newest(self):
        """27 was found, 28 came out since: one click brings 28"""
        self.rel.insert(0, gh("v2.0.0-beta.28"))
        self.assertTrue(self.u.start())                 # checked a moment ago
        self.done()
        self.u._phase("idle")
        self.clock += U.FRESH_S
        self.assertTrue(self.u.start())
        self.done()
        self.assertEqual(self.installs, ["2.0.0-beta.27", "2.0.0-beta.28"])

    def test_update_does_not_wait_for_github(self):
        gate = threading.Event()
        self.addCleanup(gate.set)
        for how in (dict(side_effect=OSError("down")), dict(side_effect=lambda: gate.wait(20) and [])):
            self.clock += U.FRESH_S
            self.u._phase("idle")
            with mock.patch.object(U, "fetch_releases", **how) as get, mock.patch.object(U, "FRESH_WAIT_S", .1):
                t = time.monotonic()
                self.assertTrue(self.u.start())
                self.assertLess(time.monotonic() - t, 2)
                self.assertEqual(get.call_count, 1)
            self.done()
        self.assertEqual(self.installs, ["2.0.0-beta.27"] * 2)
        self.assertFalse(self.u.state()["check_error"])

    def test_checks_off_and_looked_by_hand(self):
        self.u.set_settings({"mode": "off"})
        self.assertIsNone(self.u.state()["target"])
        self.assertFalse(self.u.start())
        self.clock += U.GAP_S
        self.u.check(force=True)                        # Update Now of the shop prices
        self.assertIsNone(self.u.state()["target"])
        self.assertTrue(self.u.check_now())
        s = self.u.state()
        self.assertEqual((s["mode"], s["off"], s["target"]["version"]), ("off", True, "2.0.0-beta.27"))
        self.clock += 9 * U.QUIET_S
        with mock.patch.object(U, "fetch_releases") as get:
            self.u.tick()
        self.assertEqual((get.call_count, self.installs), (0, []))      # still nothing by itself
        self.assertTrue(self.u.start())
        self.done()
        self.assertEqual((self.installs, self.u.mode()), (["2.0.0-beta.27"], "off"))
        self.u.set_settings({"mode": "off"})
        self.assertIsNone(self.u.state()["target"])

    def test_a_failure_belongs_to_its_version(self):
        """27 did not start on this PC, then 28 came out: the page must not say that of 28"""
        self.u._phase("failed", target="2.0.0-beta.27", error="selftest")
        self.clock += U.GAP_S
        self.u.check(force=True)
        self.assertEqual(self.u.st["phase"], "failed")
        self.clock += U.GAP_S
        self.rel.insert(0, gh("v2.0.0-beta.28"))
        self.u.check(force=True)
        self.assertEqual((self.u.st["phase"], self.u.state()["target"]["version"]), ("idle", "2.0.0-beta.28"))

    def test_restart_now_asks_nothing(self):
        self.clock += U.FRESH_S
        self.u._phase("ready", target="2.0.0-beta.27")
        with mock.patch.object(U, "fetch_releases") as get:
            self.u.start()
            self.done()
        self.assertEqual(get.call_count, 0)

    def test_a_list_that_comes_during_an_update_is_left(self):
        """or the page would show 28 while 27 is loading"""
        self.clock += U.GAP_S
        self.rel.insert(0, gh("v2.0.0-beta.28"))
        self.u.thread = mock.Mock(is_alive=lambda: True)
        self.assertTrue(self.u.check(force=True))
        self.assertEqual(self.u.state()["target"]["version"], "2.0.0-beta.27")

    def test_a_failed_check_waits(self):
        """the tick comes every 30 s: 5 minutes after the first failure, then twice as long, up to an hour"""
        u = U.Updater(self.host, "2.0.0-beta.26", self.data, self.exe, now=lambda: self.clock)
        self.clock += U.CHECK_S
        with mock.patch.object(U, "fetch_releases", side_effect=OSError("down")) as get:
            at = []
            for i in range(4 * 120):
                n = get.call_count
                u.check()
                at += [i * 30] if get.call_count > n else []
                self.clock += 30
            self.assertFalse(u.check(force=True))       # by hand at any time
            self.assertEqual(get.call_count, len(at) + 1)
        self.assertEqual(at[:5], [0, 300, 900, 2100, 4500])
        self.assertTrue(all(b - a == 3600 for a, b in zip(at[4:], at[5:])))

    def test_over_githubs_limit(self):
        e = U.urllib.error.HTTPError("x", 403, "rate limit exceeded", {"X-RateLimit-Remaining": "0", "X-RateLimit-Reset": str(int(time.time()) + 1200)}, None)
        u = U.Updater(self.host, "2.0.0-beta.26", self.data, self.exe, now=lambda: self.clock)
        self.clock += U.CHECK_S
        with mock.patch.object(U, "fetch_releases", side_effect=e) as get:
            u.check()
            for step, calls in ((1100, 1), (150, 2)):
                self.clock += step
                u.check()
                self.assertEqual(get.call_count, calls)

    def test_test_copies_do_not_ask(self):
        u = U.Updater(self.host, "2.0.0-beta.26", self.data, self.exe, now=lambda: self.clock)
        with mock.patch.object(U, "fetch_releases", return_value=[]) as get, mock.patch.dict(os.environ, {"CSR_NO_UPDATE_CHECK": "1"}):
            u.check()
            self.assertEqual(get.call_count, 0)

    def test_failed_check_keeps_the_last_list(self):
        with mock.patch.object(U, "fetch_releases", side_effect=OSError("down")):
            self.clock += U.GAP_S
            self.assertFalse(self.u.check(force=True))
        self.assertTrue(self.u.state()["check_error"])
        self.assertEqual(self.u.state()["target"]["version"], "2.0.0-beta.27")

    def test_result_shows_once(self):
        self.u._write_result(**{"from": "2.0.0-beta.26", "to": "2.0.0-beta.27", "auto": True})
        u = self.make("2.0.0-beta.27")
        self.assertTrue(u.state()["result"]["ok"])
        self.assertEqual([n["version"] for n in u.news()], ["2.0.0-beta.27"])
        self.assertEqual((u.take_news(), u.take_news()), ("2.0.0-beta.27", None))
        self.assertIsNone(self.make("2.0.0-beta.27").take_news())
        self.u.seen()
        self.assertIsNone(self.make("2.0.0-beta.27").state()["result"])

    def test_csr_and_kestrel_under_added(self):
        n = U.parse_notes("### Added\n**CSR**\n- **A:** a\n\n**Kestrel**\n- **B:** b\n\n### Fixed\n- **C:** c")
        self.assertEqual({k: len(v) for k, v in n.items()}, {"New in CSR": 1, "New in Kestrel": 1, "Fixed": 1})

    def test_the_last_news_stay_reachable(self):
        rel = [{"tag": "v" + v, "prerelease": True, "draft": False, "body": "### Fixed\n- **X:** " + v} for v in ("2.0.0-beta.38", "2.0.0-beta.39", "2.0.0-beta.41", "2.0.0-beta.42")]
        self.make("2.0.0-beta.41")
        self.u.releases = rel
        self.assertEqual([n["version"] for n in self.u.news()], ["2.0.0-beta.41"])             # replaced by hand: its own notes
        self.u._write_result(**{"from": "2.0.0-beta.38", "to": "2.0.0-beta.41", "auto": False})
        self.make("2.0.0-beta.41")
        self.u.releases = rel
        self.u.seen()
        self.assertIsNone(self.u.result)
        for _ in range(2):
            self.assertEqual([n["version"] for n in self.u.news()], ["2.0.0-beta.41", "2.0.0-beta.39"])
            self.make("2.0.0-beta.41")
            self.u.releases = rel
        self.make("2.0.0-beta.42")              # the next one, put there by hand
        self.u.releases = rel
        self.assertEqual([n["version"] for n in self.u.news()], ["2.0.0-beta.42"])

    def test_every_version_with_its_notes(self):
        rel = [{"tag": "v" + v, "prerelease": "beta" in v, "draft": False, "body": "### Fixed\n- **X:** " + v} for v in
               ("1.12.0", "2.0.0-beta.1", "2.0.0-beta.2", "2.0.0-beta.3", "2.0.0-beta.4")]
        rel.append({"tag": "v2.0.0-beta.9", "prerelease": True, "draft": True, "body": ""})
        h = U.history(rel, "2.0.0-beta.2", "2.0.0-beta.4")
        self.assertEqual([(n["version"], n["state"], n["open"]) for n in h], [("2.0.0-beta.4", "new", True), ("2.0.0-beta.3", "new", True),
                         ("2.0.0-beta.2", "installed", False), ("2.0.0-beta.1", "", False), ("1.12.0", "", False)])
        self.assertEqual([(n["version"], n["open"]) for n in U.history(rel, "2.0.0-beta.4", None, {"2.0.0-beta.4", "2.0.0-beta.3"})][:3],
                         [("2.0.0-beta.4", True), ("2.0.0-beta.3", True), ("2.0.0-beta.2", False)])      # what came with the last update
        self.assertEqual([n["version"] for n in U.history(rel, "1.12.0")], ["1.12.0"])                   # no betas for who has none
        self.assertEqual(U.history(None, "1.12.0"), [])
        many = [{"tag": f"v2.0.0-beta.{i}", "prerelease": True, "body": ""} for i in range(1, 99)]
        self.assertEqual(len(U.history(many, "2.0.0-beta.98")), U.HISTORY)

    def test_the_versions_ask_github_for_nothing(self):
        self.make("2.0.0-beta.41")
        self.u.releases = [{"tag": "v2.0.0-beta.41", "prerelease": True, "body": "### Fixed\n- **X:** a"}]
        with unittest.mock.patch.object(U, "fetch_releases", side_effect=AssertionError):
            self.assertEqual([n["state"] for n in self.u.history()], ["installed"])

    def test_undone_result(self):
        self.u._write_result(**{"from": "2.0.0-beta.26", "to": "2.0.0-beta.27", "error": "nostart"})
        r = self.make().state()["result"]
        self.assertEqual((r["ok"], r["error"]), (False, "nostart"))


@unittest.skipUnless(os.name == "nt", "Windows prompt")
class PromptTests(unittest.TestCase):
    def test_refused_prompt_leaves_everything(self):
        """Windows answers 1223 when the user says no."""
        with tempfile.TemporaryDirectory() as d:
            host, exe = Host(), os.path.join(d, "CSR.exe")
            for f in ("CSR.exe", "staged.exe"):
                with open(os.path.join(d, f), "wb") as fh:
                    fh.write(b"old")
            u = U.Updater(host, "2.0.0-beta.26", d, exe)
            u._can_write = False
            u._swap_and_watch = mock.Mock(side_effect=AssertionError)
            with mock.patch.object(U, "run_elevated", side_effect=U.UpdateError("declined", "1223")) as p:
                with self.assertRaises(U.UpdateError) as e:
                    u._install("2.0.0-beta.27", os.path.join(d, "staged.exe"), SHA, False)
            self.assertEqual(e.exception.code, "declined")
            self.assertEqual(p.call_args[0][1][0], "--apply-update")
            self.assertEqual(sorted(os.listdir(d)), ["CSR.exe", "staged.exe"])


if __name__ == "__main__":
    unittest.main()
