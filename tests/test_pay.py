"""What a contract paid: the log's contract ends and the balance out of the telemetry, put together."""
import json
import os
import shutil
import subprocess
import sys
import unittest
from datetime import datetime, timedelta

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_pay  # noqa: E402
import sc_slate_paid  # noqa: E402
import sc_stats  # noqa: E402
import sc_tlm_stats  # noqa: E402

A, B, C = ("%08d-1111-4111-8111-111111111111" % n for n in (1, 2, 3))
START = datetime(2026, 12, 27, 20, 0, 0)


def note(text, mid):
    return f'<SHUDEvent_OnNotification> Added notification "{text}: " [145] to queue. New queue size: 1, MissionId: [{mid}], ObjectiveId: []'


def end(mid, how="Complete"):
    return f"<EndMission> Ending mission for player. MissionId[{mid}] Player[x] PlayerId[1] CompletionType[{how}] Reason[Mission Ended]"


def log(*lines):
    e = sc_pay.EndLog()
    for sec, text in lines:
        if any(k in text for k in sc_pay.MARKS):
            e.feed(text, sec)
    return e.result(0, lambda a, b: b - a)


def session(pay, ups=(), start=START, dur=7200):
    s = {"start": start, "dur": dur, "pay": pay}
    if ups is not None:
        s["_rises"] = [(start + timedelta(seconds=t), v) for t, v in ups]
    return s


def rows(*sessions):
    return [r for s in sc_pay.join(list(sessions)) for r in s.get("_pay", ())]


class LogTests(unittest.TestCase):
    def test_open_end_class_and_title(self):
        got = log((10, note("Contract Accepted:  Cease and Desist - (Some Name) &lt;x".replace("&lt;x", "<EM4>[50 Rep]</EM4>"), A)),
                  (11, f"<CLocalMissionPhaseMarker::CreateMarker> x missionId [{A}], generator name [Eckhart], contract [CB_MG_L_Eckhart_KillHVT_E]"),
                  (400, end(A)))
        self.assertEqual(got["open"], {A[:13]: [10, "Cease and Desist"]})
        self.assertEqual((got["end"], got["cls"]), ({A[:13]: [400, 1]}, {A[:13]: "CB_MG_L_Eckhart_KillHVT_E"}))

    def test_a_contract_from_an_older_log_takes_its_bare_title(self):
        got = log((400, end(A)), (401, note("Generator Strike", A)))
        self.assertEqual(got["title"], {A[:13]: "Generator Strike"})

    def test_abandoned_isnt_complete_and_an_empty_log_keeps_nothing(self):
        self.assertEqual(log((5, end(A, "Abandon")))["end"], {A[:13]: [5, 0]})
        self.assertEqual(log((5, "<Something> else")), {})

    def test_scan_log_leaves_out_versions_without_a_balance(self):
        self.assertLess(sc_stats.patch_key("4.9"), sc_pay.SINCE)
        self.assertGreaterEqual(sc_stats.patch_key("4.10"), sc_pay.SINCE)
        self.assertGreaterEqual(sc_stats.patch_key("5.0"), sc_pay.SINCE)


class PairTests(unittest.TestCase):
    def test_a_rise_belongs_to_the_nearest_end(self):
        self.assertEqual(sc_pay.pair([(100, "a"), (105, "b")], [(101, 5), (106, 7)]), [(["a"], 5), (["b"], 7)])

    def test_two_at_once_share_one_sum(self):
        self.assertEqual(sc_pay.pair([(100, "a"), (101, "b")], [(101, 5), (102, 7)]), [(["a", "b"], 12)])

    def test_too_far_off_or_a_sale(self):
        self.assertEqual(sc_pay.pair([(100, "a")], [(120, 5), (90, 5)]), [])
        self.assertEqual(sc_pay.pair([(100, "a")], [(101, 5)], [99]), [])


class JoinTests(unittest.TestCase):
    def test_pay_and_time(self):
        r = rows(session({"open": {"a": [0, "One"]}, "end": {"a": [600, 1]}}, [(601, 9000)]))
        self.assertEqual([(x["pay"], x["s"], x["names"]) for x in r], [(9000, 600, [["One", None]])])

    def test_failed_contracts_get_nothing(self):
        self.assertEqual(rows(session({"open": {"a": [0, "One"]}, "end": {"a": [600, 0]}}, [(601, 9000)])), [])

    def test_a_minute_is_split_between_open_contracts(self):
        r = rows(session({"open": {"a": [0, "One"], "b": [300, "Two"]}, "end": {"a": [600, 1], "b": [900, 1]}}, [(601, 10), (901, 20)]))
        self.assertEqual([x["s"] for x in r], [450, 450])

    def test_time_between_sessions_doesnt_count(self):
        first = session({"open": {"a": [3000, "One"]}}, None, dur=3600)
        second = session({"open": {"a": [60, "One"]}, "end": {"a": [660, 1]}}, [(660, 50)], start=START + timedelta(days=1))
        self.assertEqual([x["s"] for x in rows(first, second)], [1200])

    def test_unknown_start_has_pay_but_no_time(self):
        self.assertEqual([(x["pay"], x["s"]) for x in rows(session({"end": {"a": [600, 1]}}, [(600, 50)]))], [(50, None)])

    def test_sessions_without_telemetry_stay_the_same_objects(self):
        L = [session({"open": {"a": [0, "One"]}, "end": {"a": [600, 1]}}, None)]
        self.assertIs(sc_pay.join(L)[0], L[0])


class ViewTests(unittest.TestCase):
    name = staticmethod(lambda title, cls: (title, "Giver", None))

    def many(self, title, n, pay, secs, at=0):
        return [{"at": f"2026-12-2{k}T10:0{at}:00", "ids": [f"{title}{k}"], "pay": pay, "names": [[title, None]], "s": secs, "from": None, "to": 0} for k in range(n)]

    def test_fewer_than_three_runs_are_never_ranked_above_the_others(self):
        v = sc_pay.view(self.many("Slow", 3, 1000, 3600) + self.many("Once", 1, 99999, 60) + self.many("Fast", 3, 5000, 3600), self.name)
        self.assertEqual([(k["n"], k["ok"]) for k in v["kinds"]], [("Fast", True), ("Slow", True), ("Once", False)])

    def test_range_middle_and_rounding(self):
        L = self.many("A", 3, 100, 600)
        L[0]["pay"], L[2]["pay"] = 50, 123456
        k = sc_pay.view(L, self.name)["kinds"][0]
        self.assertEqual((k["pay"], k["lo"], k["hi"], k["ph"]), (100, 50, 123456, 247000))

    def test_paid_together_stays_out_of_the_averages(self):
        two = {"at": "2026-12-27T10:00:00", "ids": ["a", "b"], "pay": 88500, "names": [["A", None], ["B", None]], "s": 600, "from": 0, "to": 600}
        v = sc_pay.view([two], self.name)
        self.assertEqual((v["kinds"], v["both"]["n"], v["both"]["pay"], v["n"]), ([], ["A", "B"], 88500, 2))

    def test_trip_needs_contracts_that_were_open_together(self):
        mk = lambda n, a, b: {"at": f"2026-12-27T10:{b // 60:02d}:00", "ids": [n], "pay": 1000, "names": [[n, None]], "s": b - a, "from": a, "to": b}
        v = sc_pay.view([mk("a", 0, 1200), mk("b", 60, 1260), mk("c", 1300, 1500)], self.name)
        self.assertEqual([r["n"][0] for r in v["trip"]["rows"]], ["a", "b"])
        self.assertEqual((v["trip"]["pay"], v["trip"]["min"]), (2000, 21))
        self.assertIsNone(sc_pay.view([mk("a", 0, 600), mk("b", 700, 1200)], self.name)["trip"])

    def test_nothing(self):
        self.assertIsNone(sc_pay.view([], self.name))


class IndexTests(unittest.TestCase):
    def test_rises_skip_a_balance_the_stream_left_out(self):
        r = sc_pay.Rises()
        for t, v in ((0, 100), (1, None), (2, 100), (3, 50), (4, 80.0), (5, True)):
            r.step(t, v)
        self.assertEqual(r.rows, [[4, 30]])

    def test_entries_with_and_without_rises(self):
        self.assertEqual(sc_pay.rises({"started": START.isoformat(), "rises": [[5, 30]]}), [(START + timedelta(seconds=5), 30)])
        curve = [[START.isoformat(), 100], [(START + timedelta(seconds=9)).isoformat(), 150]]
        self.assertEqual(sc_pay.rises({"sum": {"uec_series": curve}}), [(START + timedelta(seconds=9), 50)])
        self.assertEqual(sc_pay.rises({"sum": {"uec_series": curve * 100}}), [])
        self.assertEqual(sc_pay.rises({"started": None, "rises": [[1, 2]]}), [])

    def test_import_checks_rises(self):
        e = {"file": "20261227-214318.jsonl.gz", "v": 6}
        self.assertEqual(sc_stats._clean_entry(dict(e, rises=[[1, 2]]))["rises"], [[1, 2]])
        self.assertNotIn("rises", sc_stats._clean_entry(dict(e, rises=[["x", 2]])))

    def test_a_summary_has_the_new_key_only_with_the_wallet_on(self):
        self.assertNotIn("rises", sc_tlm_stats._add_rises({"v": 4, "groups": ["flight"]}, "nowhere"))


class LiveTests(unittest.TestCase):
    def run_steps(self, steps):
        live, out = sc_pay.Live(), []
        for now, bal, cons in steps:
            out.append(live.step(now, bal, cons))
        return out

    def con(self, mid, end_at, name="Ferret Out Someone <EM4>[400 Rep]</EM4>", rep=400, t=1000):
        return {"mid": mid, "name": name, "status": "complete", "end": end_at, "t": t, "rep": rep}

    def test_card(self):
        c = self.con("m", 1600)
        got = self.run_steps([(1590, 100, []), (1600, 100, [c]), (1601, 45975, [c]), (1620, 45975, [c]), (1640, 45975, [c])])
        self.assertEqual(got[:2], [None, None])
        self.assertEqual({k: got[2][k] for k in ("names", "pay", "rep", "min")}, {"names": ["Ferret Out Someone"], "pay": 45875, "rep": 400, "min": 10})
        self.assertEqual(got[3]["age"], 19)
        self.assertIsNone(got[4])

    def test_balance_first_then_the_log(self):
        c = self.con("m", 1600)
        self.assertEqual(self.run_steps([(1599, 0, []), (1600, 500, []), (1601, 500, [c])])[-1]["pay"], 500)

    def test_the_first_balance_and_a_gap_are_not_pay(self):
        c = self.con("m", 1600)
        self.assertIsNone(self.run_steps([(1601, 500, [c])])[-1])
        self.assertIsNone(self.run_steps([(1590, 5, []), (1595, None, []), (1601, 500, [c])])[-1])

    def test_a_contract_pays_once(self):
        c = self.con("m", 1600)
        got = self.run_steps([(1600, 0, [c]), (1601, 10, [c]), (1604, 30, [c])])
        self.assertEqual(got[-1]["pay"], 10)


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class CardTests(unittest.TestCase):
    def draw(self, paid, live=True):
        js = sc_slate_paid.PAID_JS + ";const MODEL=" + json.dumps({"live": live, "paid": paid}) + \
            ";console.log(paid3(n=>'',v=>v.toLocaleString('en-US'),s=>s))"
        return subprocess.run(["node", "-e", js], capture_output=True, text=True, encoding="utf-8", timeout=30, check=True).stdout.strip()

    def test_card_and_nothing(self):
        got = self.draw({"names": ["Ferret Out"], "pay": 45875, "rep": 400, "min": 68})
        for x in ("CONTRACT PAID", "1 h 8 min", "45,875", "+400", "Ferret Out"):
            self.assertIn(x, got)
        self.assertIn("2 CONTRACTS PAID", self.draw({"names": ["A", "B"], "pay": 5, "rep": None, "min": None}))
        self.assertEqual((self.draw(None), self.draw({"names": ["A"], "pay": 5}, live=False)), ("", ""))


if __name__ == "__main__":
    unittest.main()
