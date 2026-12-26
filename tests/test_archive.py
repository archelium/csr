"""The career archive survives a cut-short save, and the scan workers end with CSR."""
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import sc_stats  # noqa: E402


def sess(n):
    t = "2026-11-%02dT10:00:00" % n
    return {"_src": "Game Build(1) %d Nov 26.log" % n, "start": t, "fp": [t, "x", n], "_pv": 99, "channel": "LIVE"}


class ArchiveTests(unittest.TestCase):
    def setUp(self):
        d = tempfile.TemporaryDirectory()
        self.addCleanup(d.cleanup)
        self.dir, self.path = d.name, os.path.join(d.name, "csr_archive.json")
        self.events = []
        for name, v in (("archive_path", lambda: self.path), ("_push_event", lambda *a: self.events.append(a)),
                        ("_ARCHIVE_UNREAD", False), ("cerr", lambda *a: None), ("cwarn", lambda *a: None)):
            p = mock.patch.object(sc_stats, name, v)
            p.start()
            self.addCleanup(p.stop)

    def newer(self, sessions):
        with open(self.path, "w", encoding="utf-8") as fh:
            json.dump({"v": sc_stats.ARCHIVE_VERSION + 1, "sessions": sessions, "extra": 1}, fh)
        with open(self.path, encoding="utf-8") as fh:
            return fh.read()

    def test_a_newer_archive_is_read_but_never_written(self):
        before = self.newer([sess(1), sess(2)])
        self.assertEqual(self.srcs(), [1, 2])
        self.assertFalse(sc_stats.save_archive([sess(3)]))
        self.assertEqual(sc_stats.import_archive_file([sess(4)]), (0, 2))
        with open(self.path, encoding="utf-8") as fh:
            self.assertEqual(fh.read(), before)
        self.assertEqual(os.listdir(self.dir), ["csr_archive.json"])      # not treated as damaged

    def test_a_newer_archive_of_another_shape(self):
        self.newer({"a": 1})
        self.assertEqual(sc_stats.load_archive(), [])
        self.assertFalse(sc_stats.save_archive([sess(3)]))

    def srcs(self):
        return sorted(s["fp"][2] for s in sc_stats.load_archive())

    def cut(self, part):
        with open(self.path, encoding="utf-8") as fh:
            t = fh.read()
        with open(self.path, "w", encoding="utf-8") as fh:
            fh.write(t[:int(len(t) * part)])

    def damaged(self):
        return [f for f in os.listdir(self.dir) if ".damaged-" in f]

    def test_round_trip_and_backup(self):
        self.assertEqual(sc_stats.load_archive(), [])
        self.assertTrue(sc_stats.save_archive([sess(1)]))
        self.assertTrue(sc_stats.save_archive([sess(1), sess(2)]))
        self.assertEqual(self.srcs(), [1, 2])
        self.assertEqual(sorted(os.listdir(self.dir)), ["csr_archive.json", "csr_archive.json.bak"])
        self.assertEqual(self.events, [])

    def test_a_failed_save_leaves_the_old_file(self):
        sc_stats.save_archive([sess(1), sess(2)])
        self.assertFalse(sc_stats.save_archive([sess(3), {"bad": object()}]))
        self.assertEqual(self.srcs(), [1, 2])
        self.assertEqual([f for f in os.listdir(self.dir) if "tmp" in f], [])

    def test_cut_short_without_backup_keeps_the_whole_sessions(self):
        sc_stats.save_archive([sess(n) for n in range(1, 11)])
        self.cut(.75)
        got = self.srcs()
        self.assertGreaterEqual(len(got), 6)
        self.assertEqual(got, list(range(1, len(got) + 1)))
        self.assertEqual(len(self.damaged()), 1)
        self.assertEqual(self.events[0][2], "Career History Repaired")
        self.assertEqual(self.srcs(), got)              # repaired on file, no second alert
        self.assertEqual(len(self.events), 1)

    def test_cut_short_with_backup_loses_nothing(self):
        sc_stats.save_archive([sess(n) for n in range(1, 11)])
        sc_stats.save_archive([sess(n) for n in range(1, 11)])
        self.cut(.3)
        self.assertEqual(self.srcs(), list(range(1, 11)))

    def test_empty_file(self):
        open(self.path, "w").close()
        self.assertEqual(self.srcs(), [])
        self.assertEqual(self.events[0][2], "Career History Damaged")
        self.assertEqual(len(self.damaged()), 1)

    def test_missing_file_comes_back_from_the_backup(self):
        sc_stats.save_archive([sess(1)])
        sc_stats.save_archive([sess(1), sess(2)])
        os.remove(self.path)
        self.assertEqual(self.srcs(), [1])

    def test_a_file_windows_wont_open_is_never_overwritten(self):
        sc_stats.save_archive([sess(1), sess(2)])
        real = sc_stats._read_archive_file

        def locked(p):
            if p == self.path:
                raise PermissionError(13, "in use")
            return real(p)
        with mock.patch.object(sc_stats, "_read_archive_file", locked), mock.patch.object(sc_stats.time, "sleep", lambda s: None):
            sc_stats.load_archive()
            self.assertFalse(sc_stats.save_archive([sess(9)]))
            self.assertEqual(sc_stats.import_archive_file([sess(9)])[0], 0)
        self.assertEqual(self.srcs(), [1, 2])
        self.assertTrue(sc_stats.save_archive([sess(1), sess(2), sess(3)]))


BUSY = """
import sys, os, time, threading, multiprocessing
sys.path.insert(0, %r)
import sc_stats
def slow(p): time.sleep(60)
sc_stats.scan_log = slow
if __name__ == '__main__':
    threading.Thread(target=sc_stats._parse_logs, args=([str(i) for i in range(30)], print), daemon=True).start()
    while len(multiprocessing.active_children()) < 2: time.sleep(.05)
    time.sleep(1.5)
    print(' '.join(str(p.pid) for p in multiprocessing.active_children()), flush=True)
    if sys.argv[1] == 'stop': sc_stats.stop_scan_workers(); os._exit(0)
    time.sleep(60)
"""


@unittest.skipUnless(os.name == "nt", "Windows only")
class WorkerTests(unittest.TestCase):
    def left(self, how):
        with tempfile.TemporaryDirectory() as d:
            f = os.path.join(d, "busy.py")
            with open(f, "w", encoding="utf-8") as fh:
                fh.write(BUSY % ROOT)
            p = subprocess.Popen([sys.executable, f, how], stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True)
            pids = p.stdout.readline().split()
            self.assertGreaterEqual(len(pids), 2)
            if how == "kill":
                p.kill()
            p.wait(20)
            p.stdout.close()
            for _ in range(40):
                out = subprocess.run(["tasklist", "/fo", "csv", "/nh"], capture_output=True, text=True).stdout
                alive = [x for x in pids if '"%s"' % x in out]
                if not alive:
                    break
                time.sleep(.1)
            return alive

    def test_none_left_after_closing(self):
        self.assertEqual(self.left("stop"), [])

    def test_none_left_after_a_kill(self):
        self.assertEqual(self.left("kill"), [])


if __name__ == "__main__":
    unittest.main()
