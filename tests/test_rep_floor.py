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
        old = {"ladders": {"Red Wind": [["Rookie", 0], ["Junior", 1500]]}, "rows": {"a": [["Red Wind", 1000]]}}
        with mock.patch.object(sc_stats, "MIS", mis), mock.patch.object(sc_stats, "_mis_match", {"a": 0}.get), \
                mock.patch.dict(sc_stats.sc_rep._OLD, old, clear=True):
            plays = [s("4.7", 1, 50), s("4.8", 10, 2), s("5.0", 20, 1), s("PTU-x", 2, 9), s("PTU-x", 25, 4)]
            # 4.8: 2,000 made Junior, 800 today. 5.0 on top: 5 x 100. Before 4.8 nothing counts
            self.assertEqual(sc_stats._rep_since_wipe(plays)[0][:4], ["Red Wind", 1300, 7, "Junior"])
            self.assertEqual(sc_stats._rep_since_wipe(plays[:2])[0][:3], ["Red Wind", 800, 2])
            self.assertEqual(sc_stats._rep_since_wipe(plays[2:3])[0][:3], ["Red Wind", 100, 1])
            self.assertEqual(sc_stats._rep_since_wipe(plays[:1]), [])


class ConvertTests(unittest.TestCase):
    OLD = [["Hostile", -1], ["Neutral", 0], ["Jr. Contractor", 800], ["Contractor", 2200]]
    NEW = [["Applicant", 0], ["Jr. Contractor", 350], ["Contractor", 750], ["Sr. Contractor", 1650]]

    def test_the_rank_carries_over(self):
        from sc_rep import convert
        got = [convert(v, self.OLD, self.NEW) for v in (0, 799, 800, 2199, 2200, 90000)]
        self.assertEqual(got, [0, 0, 350, 350, 750, 750])
        self.assertEqual(convert(900, [["A", 0], ["B", 500]], [["X", 0], ["Y", 60]]), 60)     # renamed: by place
        self.assertEqual(convert(900, [], self.NEW), 0)

    def test_the_shipped_list(self):
        import json
        import sc_rep
        with open(os.path.join(os.path.dirname(sc_rep.__file__), "sc_missions.json"), encoding="utf-8") as fh:
            facs = json.load(fh)["factions"]
        d = sc_rep.old_list()
        self.assertGreater(len(d["rows"]), 800)
        self.assertEqual(sc_rep.carried({"nobody_knows_this_one": 5}, facs), ({}, {}))
        cls = next(k for k, v in d["rows"].items() if v[0][0] == "Foxwell Enforcement")
        rep, n = sc_rep.carried({cls: 1000}, facs)
        self.assertEqual((rep["Foxwell Enforcement"] > 750, n["Foxwell Enforcement"]), (True, 1000))


if __name__ == "__main__":
    unittest.main()
