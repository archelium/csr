"""Rep is counted since the wipe with 4.8. Contracts from before 5.0 count on the old steps and the rank they
make carries over. A contract counts one amount per faction, the lowest listed."""
import json
import os
import sys
import unittest
from datetime import datetime
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_rep  # noqa: E402
import sc_stats  # noqa: E402

FACTIONS = {"Red Wind": {"l": [["Rookie", 0], ["Junior", 800]]}, "CFP": {"l": [["Neutral", 0]]}}
OLD = {"ladders": {"Red Wind": [["Rookie", 0], ["Junior", 1500]]}, "rows": {"a": [["Red Wind", 1000]]}}


def session(patch, day, done):
    return {"patch": patch, "start": datetime(2026, 5, day), "contracts_cls": done}


class RepFloorTests(unittest.TestCase):
    def known(self, sessions, rows, family=lambda c: None):
        mis = mock.Mock(ok=True, rows=rows, factions=FACTIONS)
        idx = {r[0]: i for i, r in enumerate(rows)}
        with mock.patch.object(sc_stats, "MIS", mis), mock.patch.object(sc_stats, "_mis_match", idx.get), \
                mock.patch.object(sc_stats, "_mis_family", family), mock.patch.dict(sc_rep._OLD, OLD, clear=True):
            return dict(sc_stats.known_rep(sessions))

    def test_several_amounts_count_once(self):
        rows = [["haul", "Haul", "Red Wind", 0, "", 0, 1000, [["Red Wind", 1000], ["Red Wind", 50], ["CFP", 20]]]]
        self.assertEqual(self.known([session("5.0", 1, {"haul": 3})], rows), {"Red Wind": 150, "CFP": 60})

    def test_single_amount(self):
        rows = [["a", "A", "Red Wind", 0, "", 0, 100, [["Red Wind", 100]]], ["b", "B", "Red Wind", 0, "", 0, 40, []]]
        self.assertEqual(self.known([session("5.0", 1, {"a": 2, "b": 1})], rows)["Red Wind"], 240)

    def test_a_generated_contract_counts_as_its_family(self):
        rows = [["a", "A", "Red Wind", 0, "", 0, 100, [["Red Wind", 100]]]]
        self.assertEqual(self.known([session("5.0", 1, {"a_ore": 2})], rows, {"a_ore": 0}.get), {"Red Wind": 200})

    def test_only_contracts_since_the_wipe(self):
        rows = [["a", "A", "Red Wind", 0, "", 0, 100, [["Red Wind", 100]]]]
        s = lambda patch, day, n: session(patch, day, {"a": n})
        plays = [s("4.7", 1, 50), s("4.8", 10, 2), s("5.0", 20, 1), s("PTU-x", 2, 9), s("PTU-x", 25, 4)]
        # 4.8: 2,000 made Junior, 800 today. 5.0 on top: 5 x 100. Before 4.8 nothing counts
        self.assertEqual(self.known(plays, rows), {"Red Wind": 1300})
        self.assertEqual(self.known(plays[:2], rows), {"Red Wind": 800})
        self.assertEqual(self.known(plays[2:3], rows), {"Red Wind": 100})
        self.assertEqual(self.known(plays[:1], rows), {})


class ConvertTests(unittest.TestCase):
    OLD = [["Hostile", -1], ["Neutral", 0], ["Jr. Contractor", 800], ["Contractor", 2200]]
    NEW = [["Applicant", 0], ["Jr. Contractor", 350], ["Contractor", 750], ["Sr. Contractor", 1650]]

    def test_the_rank_carries_over(self):
        got = [sc_rep.convert(v, self.OLD, self.NEW) for v in (0, 799, 800, 2199, 2200, 90000)]
        self.assertEqual(got, [0, 0, 350, 350, 750, 750])
        self.assertEqual(sc_rep.convert(900, [["A", 0], ["B", 500]], [["X", 0], ["Y", 60]]), 60)     # renamed: by place
        self.assertEqual(sc_rep.convert(900, [], self.NEW), 0)

    def test_contracts_the_old_list_lacks_count_by_their_giver(self):
        """2026-12-27: 136 refuels for the United Wayfarers Club and 114 hauls gave nothing."""
        rows = {"refueling_nyx_hard": [["Wayfarers", 200]], "refueling_decoy_nyx": [["Wayfarers", 100]],
                "haulcargo_atob_stanton4": [["Covalex", 50]], "haulcargo_atob_x": [["Red Wind", 200]]}
        ladder = {"l": [["Rookie", 0], ["Junior", 300], ["Member", 900]]}
        old = {"ladders": {"Wayfarers": ladder["l"], "Covalex": ladder["l"]}, "rows": rows}
        facs = {"Wayfarers": ladder, "Covalex": ladder, "Red Wind": ladder}
        with mock.patch.object(sc_rep, "_OLD", old):
            done = {"Refueling_Multi_Pyro_Super": 3, "HaulCargo_SingleToMulti4_Ore_Tin": 6, "Iasi_Salvage_Small": 9}
            self.assertEqual(sc_rep.carried(done, facs), ({"Wayfarers": 300}, {"Wayfarers": 3}))       # two firms haul: whose?
            givers = {"haulcargo_singletomulti4_ore_tin": "Covalex"}
            self.assertEqual(sc_rep.carried(done, facs, givers), ({"Wayfarers": 300, "Covalex": 300}, {"Wayfarers": 3, "Covalex": 6}))
            self.assertIsNone(sc_rep.gave("Iasi_Salvage_Small", givers))

    def test_the_shipped_list(self):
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
