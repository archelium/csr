"""Rep is counted since the wipe with 4.8. Contracts from before 5.0 count on the old steps and the rank they
make carries over. A contract counts one amount per faction, the lowest listed."""
import json
import os
import sys
import unittest
from datetime import datetime
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_plan  # noqa: E402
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


class SquadTests(unittest.TestCase):
    """5.0 divides a contract's rep between everybody in it"""
    A, B = "9109fa92-9b1f-4c89-804b-0c255a711de8", "bce7b4a4-16c9-4fc4-97ee-e47ac66a9bca"
    ROWS = [["a", "A", "Red Wind", 0, "", 0, 175, [["Red Wind", 175]]]]

    def log(self, *lines):
        q = sc_plan.SquadLog()
        for x in lines:
            if any(k in x for k in sc_plan.SQUAD_MARKS):
                q.feed("<2026-12-29T14:56:59.474Z> [Notice] " + x)
        return q.result()

    def share(self, i, who): return f"<MissionShared> Received share push message: ownerId[{who}] - missionId[{i}] [Team_GameServices][Missions]"
    def move(self, what, i, who): return f"<Player{what}> Received Player{what} push message for: mission_id {i} - player_id {who} [Team_GameServices][Missions]"
    def near(self, who, on=True): return f"<CPartyMarkerComponent RWES> {'Streamed in' if on else 'Streaming out'} party marker id 77. TrackedEntityId: {who} [Team_GameServices]"
    def end(self, i, how="Complete"): return f"<EndMission> Ending mission for player. MissionId[{i}] Player[Pilot] PlayerId[1] CompletionType[{how}] Reason[Mission Ended]"

    def test_people_in_a_contract(self):
        A, B = self.A, self.B
        self.assertEqual(self.log(self.near(5), self.end(A)), {})                                    # a party around you, the contract is yours alone
        self.assertEqual(self.log(self.share(A, 2), self.end(A)), {A[:13]: 2})
        self.assertEqual(self.log(self.share(A, 2), self.move("Joined", A, 3), self.near(2), self.near(4), self.end(A)), {A[:13]: 4})
        self.assertEqual(self.log(self.move("Joined", A, 3), self.move("Joined", A, 4), self.move("Left", A, 3), self.end(A)), {A[:13]: 3})
        self.assertEqual(self.log(self.move("Joined", A, 3), self.near(4), self.near(4, False), self.end(A), self.end(B)), {A[:13]: 2})
        self.assertEqual(self.log(self.share(A, 1), self.end(A)), {})                                # shared by you, nobody came
        self.assertEqual(self.log(self.share(A, 2), self.end(A, "Abandon")), {})

    def play(self, day, *done):
        """done: (id, seconds, people)"""
        return dict(session("5.0", day, {"a": len(done)}), pay={"cls": {i: "a_12" for i, _, _ in done}, "end": {i: [t, 1] for i, t, _ in done}}, squad={i: n for i, _, n in done if n > 1})

    def test_only_your_part_counts(self):
        s = self.play(20, ("x", 60, 1), ("y", 600, 4), ("z", 900, 2))
        self.assertEqual(RepFloorTests.known(self, [s], self.ROWS), {"Red Wind": 175 + 43 + 87})
        self.assertEqual([(t.minute, c, n) for t, c, n in sc_plan.finished([s])], [(1, "a", 1), (10, "a", 4), (15, "a", 2)])
        self.assertEqual(len(sc_plan.finished([dict(s, contracts_cls={"a": 5})])), 5)                # two without an end on file

    def test_a_share_in_the_older_log(self):
        """you rejoin, the contract goes on in the next log"""
        self.assertEqual(self.log(self.share(self.A, 2), self.move("Joined", self.A, 3)), {self.A[:13]: 3})
        old = dict(session("5.0", 19, {}), squad={"x": 3})
        self.assertEqual([n for *_, n in sc_plan.finished([old, self.play(20, ("x", 60, 1))])], [3])

    def test_after_a_reading_only_what_was_finished_later(self):
        log = sc_plan.earned(sc_plan.finished([self.play(20, ("x", 60, 1), ("y", 600, 5))]), self.ROWS, {"a": 0}.get)
        k = sc_plan.KnownRep({"Red Wind": 210}, None, log)
        own = lambda at, counted: {"Red Wind": {"rep": 20, "counted": counted, "at": at, "read": True}}
        self.assertEqual(sc_plan.rep_have("Red Wind", k, own("2026-05-20T00:05:00", 9999)), (55, "entry"))     # CSR had counted too much then
        self.assertEqual(sc_plan.rep_have("Red Wind", k, own("2026-05-20T00:30:00", 0)), (20, "entry"))        # or not read the log yet
        self.assertEqual(sc_plan.rep_have("Red Wind", k, own(None, 200)), (30, "entry"))

    def test_a_hyphen_belongs_to_the_class(self):
        self.assertEqual(sc_stats.CONTRACT_RE.search("contract [CB_MG_G_Eckhart_Locate-KillHVT_H], x").group(1), "CB_MG_G_Eckhart_Locate-KillHVT_H")
        self.assertEqual(sc_stats.CONTRACT_RE.search("contract [Haul_Tin_12]").group(1), "Haul_Tin")

    def test_only_logs_since_5_0_are_read_again(self):
        s = lambda v, patch: {"_pv": v, "_src": f"{v}{patch}.log", "patch": patch}
        got = sc_stats._reuse_map([s(38, "4.10"), s(38, "5.0"), s(38, "PTU-x"), s(37, "4.8"), s(sc_stats.PARSER_VERSION, "5.0")])
        self.assertEqual({k[0] for k in got}, {"384.10.log", f"{sc_stats.PARSER_VERSION}5.0.log"})


class ConvertTests(unittest.TestCase):
    OLD = [["Hostile", -1], ["Neutral", 0], ["Jr. Contractor", 800], ["Contractor", 2200]]
    NEW = [["Applicant", 0], ["Jr. Contractor", 350], ["Contractor", 750], ["Sr. Contractor", 1650]]

    def test_the_rank_carries_over(self):
        got = [sc_rep.convert(v, self.OLD, self.NEW) for v in (0, 799, 800, 2199, 2200, 90000)]
        self.assertEqual(got, [0, 0, 350, 350, 750, 750])
        self.assertEqual(sc_rep.convert(900, [["A", 0], ["B", 500]], [["X", 0], ["Y", 60]]), 0)      # another career: nothing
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
