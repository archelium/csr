"""Per-contract accepted / done / failed counts. 4.x HUD says "Contract Complete: <title>",
5.0 shows only the title, so done and failed come from <EndMission> by mission id."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_stats  # noqa: E402

DAY = "2026-12-21"
ME = "archelium"
A = "34c90fec-c59f-4d87-8ab5-fe9551f40d43"
B = "8a7f00e3-6fff-44e0-81e0-1aa554c9df87"


def line(hms, body):
    return f"<{DAY}T{hms}Z> {body}\n"


def notif(hms, text, mid, n=1):
    return line(hms, f'[Notice] <SHUDEvent_OnNotification> Added notification "{text}" [{n}] to queue. '
                     f"New queue size: 1, MissionId: [{mid}], ObjectiveId: [] "
                     "[Team_CoreGameplayFeatures][Missions][Comms]")


def end(hms, mid, ctype):
    return line(hms, f"[Notice] <EndMission> Ending mission for player. MissionId[{mid}] Player[{ME}] "
                     f"PlayerId[1] CompletionType[{ctype}] Reason[Mission Ended] [Team_MissionFeatures][Missions]")


def scan(text):
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "Game.log")
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(line("10:00:00.000", "Log started")
                     + line("10:00:01.000", f"[Notice] <Legacy login response> Handle[{ME}] login ok")
                     + text + line("11:00:00.000", "end"))
        return sc_stats.scan_log(p)


TITLE = "Return Stolen Goods to Owner <EM4>[175 Rep] [BP]</EM4>: "


class ContractCountTests(unittest.TestCase):
    def test_50_completion_without_prefix_counts_as_done(self):
        r = scan(notif("10:01:00.000", "Contract Accepted:  " + TITLE, A)
                 + end("10:30:00.000", A, "Complete")
                 + notif("10:30:00.004", TITLE, A, 34))
        self.assertEqual(r["contracts_acc"], {"Return Stolen Goods to Owner": 1})
        self.assertEqual(r["contracts_done"], {"Return Stolen Goods to Owner": 1})
        self.assertEqual(r["contracts_failed"], {})

    def test_50_completion_accepted_in_an_earlier_log(self):
        r = scan(end("10:30:00.000", A, "Complete") + notif("10:30:00.004", TITLE, A, 34))
        self.assertEqual(r["contracts_done"], {"Return Stolen Goods to Owner": 1})

    def test_50_fail_counts_as_failed(self):
        r = scan(notif("10:01:00.000", "Contract Accepted:  Need a Hauler: ", B)
                 + end("10:20:00.000", B, "Fail"))
        self.assertEqual(r["contracts_failed"], {"Need a Hauler": 1})
        self.assertEqual(r["contracts_done"], {})

    def test_4x_prefixed_notice_is_not_counted_twice(self):
        r = scan(notif("10:01:00.000", "Contract Accepted:  Need a Hauler: ", B)
                 + end("10:20:00.000", B, "Complete")
                 + notif("10:20:00.004", "Contract Complete:  Need a Hauler: ", B))
        self.assertEqual(r["contracts_done"], {"Need a Hauler": 1})

    def test_abandon_counts_neither(self):
        r = scan(notif("10:01:00.000", "Contract Accepted:  Need a Hauler: ", B)
                 + end("10:20:00.000", B, "Abandon"))
        self.assertEqual(r["contracts_done"], {})
        self.assertEqual(r["contracts_failed"], {})

    def test_objective_notice_after_end_is_not_a_title(self):
        r = scan(end("10:20:00.000", B, "Complete")
                 + notif("10:20:00.002", "Objective Complete: Deliver Lockbox: ", B))
        self.assertEqual(r["contracts_done"], {})


if __name__ == "__main__":
    unittest.main()
