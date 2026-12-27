"""The reputation floor counts one amount per faction and contract, the lowest listed."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_stats  # noqa: E402


class RepFloorTests(unittest.TestCase):
    def floor(self, done, rows):
        mis = mock.Mock(ok=True, rows=rows, factions={"Red Wind": {"l": [["Rookie", 0], ["Junior", 800]]}})
        idx = {r[0]: i for i, r in enumerate(rows)}
        with mock.patch.object(sc_stats, "MIS", mis), mock.patch.object(sc_stats, "_mis_match", idx.get), \
                mock.patch.object(sc_stats, "_mis_family", lambda c: None):
            return {r[0]: r[1:] for r in sc_stats._rep_payload(done)["rep_floor"]}

    def test_several_amounts_count_once(self):
        rows = [["haul", "Haul", "Red Wind", 0, "", 0, 1000, [["Red Wind", 1000], ["Red Wind", 50], ["CFP", 20]]]]
        got = self.floor({"haul": 3}, rows)
        self.assertEqual(got["Red Wind"], [150, 3, "Rookie", "Junior", 650])
        self.assertEqual(got["CFP"][0], 60)

    def test_single_amount(self):
        rows = [["a", "A", "Red Wind", 0, "", 0, 100, [["Red Wind", 100]]], ["b", "B", "Red Wind", 0, "", 0, 40, []]]
        self.assertEqual(self.floor({"a": 2, "b": 1}, rows)["Red Wind"][0], 240)


    def test_only_contracts_since_the_wipe(self):
        from datetime import datetime
        s = lambda patch, day, n: {"patch": patch, "start": datetime(2026, 5, day), "contracts_cls": {"a": n}}
        rows = [["a", "A", "Red Wind", 0, "", 0, 100, [["Red Wind", 100]]]]
        mis = mock.Mock(ok=True, rows=rows, factions={"Red Wind": {"l": [["Rookie", 0], ["Junior", 800]]}})
        with mock.patch.object(sc_stats, "MIS", mis), mock.patch.object(sc_stats, "_mis_match", {"a": 0}.get):
            got = sc_stats._rep_since_wipe([s("4.7", 1, 50), s("4.8", 10, 2), s("5.0", 20, 1), s("PTU-x", 2, 9), s("PTU-x", 25, 4)])
            self.assertEqual(got[0][:3], ["Red Wind", 700, 7])
            self.assertEqual(sc_stats._rep_since_wipe([s("4.7", 1, 50)]), [])


if __name__ == "__main__":
    unittest.main()
