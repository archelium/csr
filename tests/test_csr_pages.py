"""The redesigned pages: their data, their markup and the player's own rep."""
import json
import os
import re
import sys
import tempfile
import unittest
from datetime import datetime
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_csr_data  # noqa: E402
import sc_csr_pages  # noqa: E402
import sc_csr_steel  # noqa: E402
import sc_plan  # noqa: E402
import sc_rep  # noqa: E402
import sc_stats  # noqa: E402

ROWS = [["acme_easy", "Bounty: [TargetName]", "Acme", 0, "Neutral", 0, 60, [["Acme", 60], ["Acme", 100]], True, ["Nyx"], ""],
        ["acme_hard", "Hard One", "Acme", 1, "Junior", 500, 200, [["Acme", 200]], True, ["Pyro"], ""]]
FACTIONS = {"Acme": {"c": 9000, "l": [["Hostile", -1], ["Neutral", 0], ["Junior", 500], ["Senior", 2000]]}}
BPS = [{"k": "A", "n": "Alpha", "c": "alpha", "d": False, "u": [["acme_easy", 1.0, "x"], ["acme_hard", 1.0, "x"]]},
       {"k": "B", "n": "Beta", "c": "beta", "d": False, "u": [["acme_hard", 1.0, "x"]]}]


def catalogs():
    mis = mock.Mock(ok=True, rows=ROWS, factions=FACTIONS, version="4.10.3-LIVE")
    return mock.patch.multiple(sc_stats, MIS=mis, BPS=mock.Mock(ok=True, rows=BPS), _mis_match={r[0]: i for i, r in enumerate(ROWS)}.get,
                               _mis_family=lambda c: None)


def ses(patch, day, **kw):
    return dict({"patch": patch, "start": datetime(2026, 5, day, 12), "handle": "Pilot", "channel": "LIVE", "dur": 3600}, **kw)


class PlanBlock(unittest.TestCase):
    def test_rep_counts_since_the_wipe_and_paths_follow_it(self):
        with catalogs():
            p = sc_csr_data.plan(sc_stats, [ses("4.7", 1, contracts_cls={"acme_easy": 90}),
                                            ses("5.0", 5, contracts_cls={"acme_easy": 5, "gone": 2})])
        r = p["rep"]["Acme"]
        self.assertEqual((r["have"], r["now"], r["next"], r["gap"], r["done"]), (300, "Neutral", "Junior", 200, 5))
        self.assertEqual(p["counted"], [5, 7])
        self.assertEqual(r["from"], [["Bounty", 5, 60, 100, 300]])
        self.assertEqual(r["runs"], [[0, 60, 100, 4, ["Nyx"]]])
        self.assertEqual(p["path"]["A"][:4], [0, 0, "Acme", 0])
        self.assertEqual(p["path"]["B"][:4], [1, 200, "Acme", 4])

    def test_a_rank_from_before_50_is_one_line(self):
        old = {"ladders": {"Acme": [["Neutral", 0], ["Junior", 800]]}, "rows": {"acme_easy": [["Acme", 100]]}}
        with catalogs(), mock.patch.dict(sc_rep._OLD, old, clear=True):
            p = sc_csr_data.plan(sc_stats, [ses("4.8", 5, contracts_cls={"acme_easy": 9}), ses("5.0", 6, contracts_cls={"acme_easy": 1})])
        r = p["rep"]["Acme"]
        self.assertEqual((r["have"], r["now"], r["done"], p["counted"]), (560, "Junior", 10, [10, 10]))
        self.assertEqual(r["from"], [["Before 5.0", 9, None, None, 500], ["Bounty", 1, 60, 100, 60]])

    def test_every_standing_must_be_met(self):
        row = ["g", "Guild Job", "Acme", 1, "Junior", 500, 50, [["Acme", 50], ["Guild", 20]], True, [], "", {"also": [["Guild", "Member", 900]]}]
        facs = dict(FACTIONS, Guild={"l": [["Applicant", 0], ["Member", 900]]})
        self.assertEqual(sc_plan.gates(row, facs), [["Acme", "Junior", 500], ["Guild", "Member", 900]])
        self.assertEqual(sc_plan.contract_gap(row, facs, {"Acme": 600}), (900, "Guild"))
        self.assertEqual(sc_plan.contract_gap(row, facs, {"Acme": 600, "Guild": 900})[0], 0)
        easy = ["e", "Easy", "Guild", 0, "Applicant", 0, 100, [["Guild", 100], ["Acme", 50]], False, [], "", {}]
        path = sc_plan.blueprint_path("B", [{"k": "B", "n": "Beta", "u": [["g", 1.0, ""]]}], [row, easy], facs, {})
        self.assertEqual((path["gap"], path["faction"], path["rep_runs"]), (500, "Acme", 19))      # 10 runs for one, 9 for the other

    def test_titles_without_placeholders(self):
        t = lambda title, dbg="x_KillThem_Nyx", standing="": sc_plan.title_of([dbg, title, "", None, standing])
        self.assertEqual(t("Hunt Bounty: [TargetName] | [Danger]"), "Hunt Bounty")
        self.assertEqual(t("[ReputationRank] Rank - [CargoGradeToken] Cargo Haul", "Haul_BulkGrade", "Master"), "Master Rank - Bulk Cargo Haul")
        self.assertEqual(t("Stop Rival Attack at [Location]"), "Stop Rival Attack")
        self.assertEqual(t("[TargetName] Can't Escape"), "Target Can't Escape")
        self.assertEqual((t("[Contractor]"), t("[Title]", "NB_R_Local"), t("<= UNINITIALIZED =>")), ("Kill Them", "", ""))

    def test_own_entry_opens_the_contract(self):
        with catalogs():
            p = sc_csr_data.plan(sc_stats, [ses("4.8", 5)], {"Acme": {"rep": 700, "counted": 0, "at": None}})
        self.assertEqual((p["rep"]["Acme"]["source"], p["path"]["B"][1]), ("entry", 0))

    def test_standings_count_a_blueprint_once(self):
        got = sc_plan.standings(BPS, ROWS, FACTIONS)["Acme"]
        self.assertEqual(got, [["Neutral", 0, 1, ["A"]], ["Junior", 500, 1, ["B"]], ["Senior", 2000, 0, []]])

    def test_without_the_mission_data(self):
        with mock.patch.object(sc_stats, "MIS", mock.Mock(ok=False)):
            self.assertIsNone(sc_csr_data.plan(sc_stats, [ses("4.8", 1)]))
            self.assertIsNone(sc_csr_data.shared(sc_stats))


class OwnRep(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.dir.cleanup)
        for p in (mock.patch.object(sc_stats, "_APP_DIR", self.dir.name), catalogs(), mock.patch.dict(sc_stats._PLAN_NOW, clear=True)):
            p.start()
            self.addCleanup(p.stop)

    def save(self, rep, **kw):
        return sc_stats.save_own_rep(dict({"channel": "LIVE", "account": "Pilot", "faction": "Acme", "rep": rep}, **kw),
                                     [ses("5.0", 5, contracts_cls={"acme_easy": 5}), ses("5.0", 6, channel="PTU")])

    def test_saved_with_what_was_counted_then(self):
        got = self.save("1,650")
        self.assertTrue(got["ok"])
        self.assertEqual((got["plan"]["rep"]["Acme"]["have"], got["plan"]["rep"]["Acme"]["now"]), (1650, "Junior"))
        self.assertEqual(sc_plan.own_rep(sc_stats.load_config(), "Pilot")["Acme"]["counted"], 300)
        self.assertIs(sc_stats._PLAN_NOW["LIVE|Pilot"], got["plan"])

    def test_empty_removes_it(self):
        self.save("1650")
        self.assertEqual(self.save("")["plan"]["rep"]["Acme"]["have"], 300)
        self.assertEqual(sc_plan.own_rep(sc_stats.load_config(), "Pilot"), {})

    def test_ptu_is_kept_apart(self):
        self.save("1650", channel="PTU")
        self.assertEqual(sc_plan.own_rep(sc_stats.load_config(), "Pilot"), {})
        self.assertEqual(sc_plan.own_rep(sc_stats.load_config(), "PTU/Pilot")["Acme"]["rep"], 1650)

    def test_other_settings_are_kept(self):
        sc_stats.update_config(other=1, rep_own={"Second": {"Acme": {"rep": 5}}})
        self.save("1650")
        cfg = sc_stats.load_config()
        self.assertEqual((cfg["other"], sorted(cfg["rep_own"])), (1, ["Pilot", "Second"]))

    def test_refused(self):
        for bad in ({"rep": "x"}, {"rep": 5, "faction": "Nobody"}, {"rep": 5, "account": "Stranger"}, {"rep": 5, "account": None}):
            got = self.save(**bad)
            self.assertFalse(got["ok"], bad)
            self.assertTrue(got["error"].endswith("."))


class Missions(unittest.TestCase):
    CAT = sc_plan.Catalog({"Nyx I": {"sys": "Nyx", "r": 1000}}, {"Nyx I": [
        ["Covalex Center R1YW67", "facility", "Lab", 1e6, 0, 0, "Lone Ridge", ""], ["Tango Storage", "facility", "Store", 0, 1e6, 0, "New Hamlet", ""]]}, {})

    def test_stops_without_site_codes(self):
        state = {"contracts": [{"mid": "m", "name": "Haul", "status": "active", "objectives": [
            {"id": "pickup_1", "text": "Collect Quartz from Tango Storage", "state": "active"},
            {"id": "dropoff_1", "text": "Deliver Quartz to Covalex Center R1YW67", "state": "active"}]},
            {"mid": "n", "name": "Lost One", "status": "active", "objectives": []}]}
        got = sc_csr_data.missions(sc_stats, state, "Tango Storage", self.CAT)
        self.assertEqual((got["n"], got["placed"], got["body"], got["open"]), (2, 1, "Nyx I", ["Lost One"]))
        self.assertEqual([(s["name"], s["task"]) for s in got["stops"]], [("Tango Storage", "Pick Up Quartz"), ("Covalex Center", "Deliver Quartz")])
        self.assertEqual(got["start"], "Tango Storage")
        json.dumps(got)

    def test_no_catalog_lists_the_titles(self):
        with mock.patch.object(sc_csr_data, "catalog", return_value=None):
            got = sc_csr_data.missions(sc_stats, {"contracts": [{"mid": "m", "name": "Haul", "status": "active", "objectives": []}]})
        self.assertEqual((got["stops"], got["open"]), ([], ["Haul"]))


class Hours(unittest.TestCase):
    def test_aboard_where_it_is_logged_else_the_seat(self):
        self.assertEqual(sc_csr_data.patch_hours({"seat": 2, "aboard": None}), 2)
        self.assertEqual(sc_csr_data.patch_hours({"seat": 2, "aboard": 5}), 5)
        self.assertEqual(sc_csr_data.patch_hours({"seat": 2, "aboard": 1}), 2)      # a patch that logs it only near its end


class Markup(unittest.TestCase):
    PAGE = sc_csr_steel.FRAME_HTML + sc_csr_steel.STEEL_JS + sc_csr_pages.PAGES_JS

    def test_blueprints_are_never_guaranteed(self):
        self.assertNotIn("guaranteed", (self.PAGE + sc_stats.HTML_TEMPLATE).lower())

    def test_counted_rep_is_called_minimum_rep(self):
        for word in ("at least", "at most", "floors"):
            self.assertNotIn(word, re.sub(r"//.*", "", sc_csr_pages.PAGES_JS).lower())
        self.assertIn("Minimum Rep", sc_csr_pages.PAGES_JS)

    def test_every_picture_goes_through_the_helper(self):
        self.assertEqual(self.PAGE.count("/api/pic"), 1 + 1)      # picSrc() and the comment above it

    def test_accent_is_set_in_the_tokens_only(self):
        for name in ("#b9622f", "#dd9468", "#77371a"):
            self.assertEqual((sc_csr_steel.STEEL_CSS + sc_csr_pages.PAGES_CSS + self.PAGE).count(name), 1, name)

    def test_new_styles_keep_to_their_own_classes(self):
        css = re.sub(r"/\*.*?\*/", "", sc_csr_pages.PAGES_CSS, flags=re.S)
        for sel in re.findall(r"(?:^|\})\s*([^{}@]+)\{", css):
            for one in re.split(r",(?![^(]*\))", sel):
                self.assertRegex(one.strip(), r"^(?:button|div)?\.s-", one)

    def test_attachments_are_no_ship_weapons(self):
        self.assertEqual(sc_stats._bp_classify("klwe_optics_rdot_x1_s1", "RD-1")[0], "Weapon attachments")
        self.assertEqual(sc_stats._bp_classify("amrs_lasercannon_s1", "Omnisky III")[0], "Ship weapons")


if __name__ == "__main__":
    unittest.main()
