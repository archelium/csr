"""Rep is counted since the last wipe and one amount per faction and contract, the lowest listed."""
import os
import sys
import unittest
from datetime import datetime
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_stats  # noqa: E402

FACTIONS = {"Red Wind": {"l": [["Rookie", 0], ["Junior", 800]]}, "CFP": {"l": [["Neutral", 0]]}}


def session(patch, day, done):
    return {"patch": patch, "start": datetime(2026, 5, day), "contracts_cls": done}


class RepFloorTests(unittest.TestCase):
    def known(self, sessions, rows, family=lambda c: None):
        mis = mock.Mock(ok=True, rows=rows, factions=FACTIONS)
        idx = {r[0]: i for i, r in enumerate(rows)}
        with mock.patch.object(sc_stats, "MIS", mis), mock.patch.object(sc_stats, "_mis_match", idx.get), \
                mock.patch.object(sc_stats, "_mis_family", family):
            return dict(sc_stats.known_rep(sessions))

    def test_several_amounts_count_once(self):
        rows = [["haul", "Haul", "Red Wind", 0, "", 0, 1000, [["Red Wind", 1000], ["Red Wind", 50], ["CFP", 20]]]]
        self.assertEqual(self.known([session("4.8", 1, {"haul": 3})], rows), {"Red Wind": 150, "CFP": 60})

    def test_single_amount(self):
        rows = [["a", "A", "Red Wind", 0, "", 0, 100, [["Red Wind", 100]]], ["b", "B", "Red Wind", 0, "", 0, 40, []]]
        self.assertEqual(self.known([session("4.8", 1, {"a": 2, "b": 1})], rows)["Red Wind"], 240)

    def test_a_generated_contract_counts_as_its_family(self):
        rows = [["a", "A", "Red Wind", 0, "", 0, 100, [["Red Wind", 100]]]]
        self.assertEqual(self.known([session("4.8", 1, {"a_ore": 2})], rows, {"a_ore": 0}.get), {"Red Wind": 200})

    def test_only_contracts_since_the_wipe(self):
        rows = [["a", "A", "Red Wind", 0, "", 0, 100, [["Red Wind", 100]]]]
        s = lambda patch, day, n: session(patch, day, {"a": n})
        got = self.known([s("4.7", 1, 50), s("4.8", 10, 2), s("5.0", 20, 1), s("PTU-x", 2, 9), s("PTU-x", 25, 4)], rows)
        self.assertEqual(got, {"Red Wind": 700})
        self.assertEqual(self.known([s("4.7", 1, 50)], rows), {})


if __name__ == "__main__":
    unittest.main()
