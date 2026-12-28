"""Reading the logs leaves the PC usable: few processes, at the lowest priority."""
import concurrent.futures as cf
import ctypes
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_stats  # noqa: E402


def _priority():
    k = ctypes.WinDLL("kernel32")
    k.GetCurrentProcess.restype = ctypes.c_void_p
    return k.GetPriorityClass(ctypes.c_void_p(k.GetCurrentProcess()))


class Load(unittest.TestCase):
    def test_how_many(self):
        for cpus, game, n in ((16, False, 4), (32, False, 4), (8, False, 2), (4, False, 2), (None, False, 2), (32, True, 2), (32, None, 4)):
            with mock.patch.object(os, "cpu_count", return_value=cpus), mock.patch.object(sc_stats, "_sc_process_running", return_value=game):
                self.assertEqual(sc_stats._scan_workers(), n, (cpus, game))

    @unittest.skipUnless(os.name == "nt", "Windows only")
    def test_a_worker_runs_at_idle_priority_and_the_app_does_not(self):
        before = _priority()
        with cf.ProcessPoolExecutor(max_workers=1, initializer=sc_stats._scan_worker_start) as ex:
            self.assertEqual(ex.submit(_priority).result(60), 0x40)
        self.assertEqual(_priority(), before)


if __name__ == "__main__":
    unittest.main()
