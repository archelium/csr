"""Blueprints marked as owned by hand: kept per account, only added to what the logs prove, and the import list."""
import json
import os
import sys
import tempfile
import unittest
import zipfile
from datetime import datetime
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_csr_data  # noqa: E402
import sc_owned  # noqa: E402
import sc_stats  # noqa: E402
from tests.test_csr_pages import BPS, FACTIONS, ROWS, ses  # noqa: E402

BP3 = BPS + [{"k": "C", "n": "Gamma", "c": "gamma", "d": False, "u": [["acme_hard", 1.0, "x"]]},
             {"k": "D1", "n": "Twin", "c": "twin_a", "d": False, "u": []}, {"k": "D2", "n": "Twin", "c": "twin_b", "d": False, "u": []}]
NAMES = {"Alpha": "A", "Beta": "B", "Gamma": "C", "Twin": "D1"}


class Marks(unittest.TestCase):
    def test_only_known_and_unproven_ones_are_marked(self):
        got = sc_owned.change({}, "me", ["A", "B", "gone"], [], {"A", "B"}, {"A"}, "2026-12-28")
        self.assertEqual(got, {"me": {"B": "2026-12-28"}})

    def test_undo_leaves_other_accounts_alone(self):
        was = {"me": {"B": "2026-12-01"}, "PTU/me": {"B": "2026-12-02"}}
        self.assertEqual(sc_owned.change(was, "me", [], ["B"], {"B"}, set(), "2026-12-28"), {"PTU/me": {"B": "2026-12-02"}})
        self.assertEqual(was["me"], {"B": "2026-12-01"})

    def test_a_second_mark_keeps_the_day(self):
        self.assertEqual(sc_owned.change({"me": {"B": "2026-12-01"}}, "me", ["B"], [], {"B"}, set(), "2026-12-28")["me"], {"B": "2026-12-01"})

    def test_merge_adds_and_drops_junk(self):
        got = sc_owned.merge({"a": {"X": "2026-12-05"}}, {"a": {"X": "2026-12-01", "Y": "2026-12-03", "Z": 4}, "b": "no", "c": {"Q": "soon"}})
        self.assertEqual(got, {"a": {"X": "2026-12-01", "Y": "2026-12-03"}})
        self.assertEqual(sc_owned.clean(["x"]), {})


class Lists(unittest.TestCase):
    def test_a_plain_list(self):
        self.assertEqual(sc_owned.names("\ufeffAlpha\r\n- Beta\n* Gamma\n\n 3. Delta \n4) Alpha\n"), ["Alpha", "Beta", "Gamma", "Delta"])

    def test_quotes_inside_a_name_stay(self):
        self.assertEqual(sc_owned.names('"Alpha",\nAtzkav "Mirage" Sniper Rifle\n5CA \'Akura\''), ["Alpha", 'Atzkav "Mirage" Sniper Rifle', "5CA 'Akura'"])

    def test_a_number_that_is_part_of_the_name_stays(self):
        self.assertEqual(sc_owned.names("7SA 'Concord'\n325a\n-1 Repeater"), ["7SA 'Concord'", "325a", "-1 Repeater"])

    def test_empty_boxes_are_not_owned(self):
        self.assertEqual(sc_owned.names("- [x] Alpha\n- [ ] Beta\n[X] Gamma\n\u2610 Delta\n\u2611 Eta\n[] Zeta"), ["Alpha", "Gamma", "Eta"])

    def test_one_line(self):
        self.assertEqual(sc_owned.names("Alpha; Beta;Gamma"), ["Alpha", "Beta", "Gamma"])

    def test_match(self):
        got = sc_owned.match("Alpha\nBeta\nNope", NAMES.get, {"B"})
        self.assertEqual(got, {"new": ["A"], "have": 1, "unknown": ["Nope"]})


class Server(unittest.TestCase):
    def setUp(self):
        self.old, sc_stats._APP_DIR = sc_stats._APP_DIR, tempfile.mkdtemp()
        sessions = [ses("5.0", 5, blueprints={"Alpha": 1})]
        info = lambda n: (n, "", "", NAMES.get(n, ""), "", "")
        for p in (mock.patch.multiple(sc_stats, MIS=mock.Mock(ok=True, rows=ROWS, factions=FACTIONS), BPS=mock.Mock(ok=True, rows=BP3), blueprint_info=info,
                                      _mis_match={r[0]: i for i, r in enumerate(ROWS)}.get, _mis_family=lambda c: None,
                                      load_archive=lambda: sessions, _PLAN_NOW={}),):
            p.start()
            self.addCleanup(p.stop)

    def tearDown(self):
        sc_stats._APP_DIR = self.old

    def post(self, **kw):
        return sc_stats.save_owned(dict({"channel": "LIVE", "account": "Pilot"}, **kw))

    def test_a_mark_changes_pools_and_is_kept(self):
        before = sc_csr_data.plan(sc_stats, sc_stats.load_archive())["path"]["B"]
        res = self.post(on=["C"])
        self.assertTrue(res["ok"])
        self.assertEqual((before[4], res["plan"]["path"]["B"][4]), (2, 1))          # B and C were missing, now only B
        self.assertEqual(list(sc_stats.load_prefs()["owned"]["Pilot"]), ["C"])
        self.assertEqual(sc_stats._PLAN_NOW["LIVE|Pilot"], res["plan"])
        self.assertEqual(self.post(off=["C"])["plan"]["path"]["B"][4], 2)
        self.assertEqual(sc_stats.load_prefs()["owned"], {})

    def test_what_the_logs_prove_takes_no_mark(self):
        self.assertEqual(self.post(on=["A"])["owned"], {})
        self.assertIn("A", sc_csr_data.owned_keys(sc_stats, sc_stats.load_archive()))
        self.post(off=["A"])
        self.assertIn("A", sc_csr_data.owned_keys(sc_stats, sc_stats.load_archive()))

    def test_own_rep_keeps_the_marks_in_the_plan(self):
        self.post(on=["C"])
        self.assertEqual(sc_stats.save_own_rep({"channel": "LIVE", "account": "Pilot", "faction": "Acme", "rep": "600"})["plan"]["path"]["B"][4], 1)

    def test_a_page_with_old_pins_does_not_write_over_marks(self):
        self.post(on=["C"])
        prefs = sc_stats.load_prefs()
        prefs["pins"] = {"Pilot": ["B"]}
        sc_stats.save_prefs(prefs)
        self.assertEqual(list(sc_stats.load_prefs()["owned"]["Pilot"]), ["C"])

    def test_refused(self):
        self.assertEqual(self.post(account="Nobody")["error"], "No account.")
        self.assertEqual(sc_stats.save_owned([1])["error"], "No account.")
        self.assertTrue(self.post(on="C", off=[3])["ok"])
        self.assertEqual(sc_stats.load_prefs()["owned"], {})

    def test_list_is_checked_and_nothing_saved(self):
        ask = lambda t: sc_stats.check_owned_list({"channel": "LIVE", "account": "Pilot", "text": t})
        self.post(on=["B"])
        self.assertEqual(ask("Alpha\nBeta\nGamma\nTwin\nNope"), {"ok": True, "new": ["C"], "have": 2, "unknown": ["Twin", "Nope"]})
        self.assertEqual(list(sc_stats.load_prefs()["owned"]["Pilot"]), ["B"])
        self.assertFalse(ask("  \n")["ok"])
        self.assertIn("isn't supported", ask('[{"key": "x", "isDone": true}]')["error"])

    def test_marks_travel_with_the_archive(self):
        self.post(on=["C"])
        self.assertEqual(list(sc_stats._archive_object()["prefs"]["owned"]["Pilot"]), ["C"])
        path = os.path.join(sc_stats._APP_DIR, "b.zip")
        with zipfile.ZipFile(path, "w") as z:
            z.writestr("CSR-archive-2026-12-28.json", json.dumps({"sessions": [], "prefs": {"owned": {"Pilot": {"B": "2026-01-02"}}}}))
        with mock.patch.object(sc_stats, "import_archive_file", return_value=(0, 1)), mock.patch.object(sc_stats, "import_telemetry", return_value=0):
            sc_stats.import_zip_file(path)
        self.assertEqual(sorted(sc_stats.load_prefs()["owned"]["Pilot"]), ["B", "C"])

    def test_the_day_is_today(self):
        self.assertEqual(self.post(on=["C"])["owned"]["C"], datetime.now().date().isoformat())


if __name__ == "__main__":
    unittest.main()
