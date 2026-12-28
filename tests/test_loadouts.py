"""Saved loadouts: what is kept, what is refused, and that nothing gets lost."""
import json
import os
import sys
import tempfile
import unittest
import zipfile
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT]
import sc_loadouts as L  # noqa: E402


def lo(i="aaaaaa", t=1, **k):
    return dict({"id": i, "name": "Mine", "kind": "ship", "of": "aegs_gladius", "changed": t, "items": {"hardpoint_gun_nose/hardpoint_class_2": {"c": "klwe_laserrepeater_s3"}}}, **k)


class Kept(unittest.TestCase):
    def test_unknown_fields_stay(self):
        a = lo(look={"paint": "x"}, items={"p": {"c": "x", "craft": {"q": 812}}})
        self.assertEqual(L.one(a), a)

    def test_refused(self):
        for bad in (None, [], lo("A"), lo("../../x"), lo(kind="tank"), lo(of=""), lo(kind="person"), lo(items=[]), lo(t=float("nan")), lo(t=True), lo(of="a b"), lo(junk="x" * L.BIG)):
            self.assertIsNone(L.one(bad), bad)

    def test_bad_slots_go_the_rest_stays(self):
        self.assertEqual(L.one(lo(items={"a": {"c": "ok"}, "b": "x", "c": {"c": "<b>"}, "d": {}, "e": {"c": ""}}))["items"], {"a": {"c": "ok"}, "e": {"c": ""}})

    def test_name(self):
        self.assertEqual([L.one(lo(name=n))["name"] for n in ("  a \n b ", "", None, "x" * 99)], ["a b", "Loadout", "Loadout", "x" * L.NAME_MAX])

    def test_merge_keeps_the_later_change(self):
        d = L.merge({"loadouts": [lo(t=5, name="new"), lo("bbbbbb", 1)]}, {"loadouts": [lo(t=2, name="old"), lo("cccccc", 9)]})
        self.assertEqual([(x["id"], x["name"]) for x in d["loadouts"]], [("cccccc", "Mine"), ("aaaaaa", "new"), ("bbbbbb", "Mine")])
        for junk in (None, [], "x", {"loadouts": 3}):
            self.assertEqual(L.merge(d, junk), d)


class File(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.TemporaryDirectory()
        self.p = os.path.join(self.dir.name, L.FILE)
        self.t = 100
        self.s = L.Store(lambda: self.p, lambda: self.t)

    def tearDown(self):
        self.dir.cleanup()

    def test_save_change_remove(self):
        self.assertTrue(self.s.act({"do": "save", "loadout": lo()})["ok"])
        self.t = 200
        self.assertTrue(self.s.act({"do": "save", "loadout": lo("bbbbbb")})["ok"])
        self.t = 300
        self.assertTrue(self.s.act({"do": "save", "loadout": lo(name="Again")})["ok"])
        again = L.Store(lambda: self.p).data()["loadouts"]
        self.assertEqual([(x["name"], x["changed"]) for x in again], [("Again", 300), ("Mine", 200)])
        self.assertTrue(self.s.act({"do": "remove", "id": "aaaaaa"})["ok"])
        self.assertEqual([x["id"] for x in L.Store(lambda: self.p).data()["loadouts"]], ["bbbbbb"])

    def test_bad_requests_change_nothing(self):
        self.s.act({"do": "save", "loadout": lo()})
        for b in (None, [], {}, {"do": "save"}, {"do": "save", "loadout": {"id": 1}}, {"do": "x"}):
            self.assertFalse(self.s.act(b)["ok"])
        self.assertEqual(len(self.s.data()["loadouts"]), 1)

    def test_a_full_list_says_so(self):
        self.s._write({"v": 1, "loadouts": [lo("id%06d" % i, i) for i in range(L.MOST)]})
        self.assertIn("No more", self.s.act({"do": "save", "loadout": lo()})["error"])
        self.assertTrue(self.s.act({"do": "save", "loadout": lo("id000003")})["ok"])

    def test_a_broken_file_is_kept_aside(self):
        with open(self.p, "w") as fh:
            fh.write("{oops")
        self.assertEqual(self.s.data()["loadouts"], [])
        self.assertTrue(os.path.exists(self.p + ".bad"))

    def test_no_folder(self):
        r = L.Store(lambda: None).act({"do": "save", "loadout": lo()})
        self.assertEqual((r["ok"], r["error"][:9]), (False, "Not saved"))

    def test_backup_comes_back(self):
        self.s.act({"do": "save", "loadout": lo()})
        saved = json.loads(json.dumps(self.s.data()))
        self.s.act({"do": "remove", "id": "aaaaaa"})
        self.s.take(saved)
        self.assertEqual(len(self.s.data()["loadouts"]), 1)


class Backup(unittest.TestCase):
    def test_kept_before_an_update(self):
        import sc_update
        self.assertIn(L.FILE, sc_update.BACKUP_FILES)

    def test_in_the_export_and_back(self):
        import sc_stats
        with tempfile.TemporaryDirectory() as d, mock.patch.object(sc_stats, "_LOADOUTS", L.Store(lambda: os.path.join(d, L.FILE))) as s, mock.patch.object(sc_stats, "_APP_DIR", d):
            s.act({"do": "save", "loadout": lo()})
            self.assertEqual(sc_stats.app_dir(), d)
            z, _ = sc_stats.export_zip_file(root=os.path.join(d, "telemetry"), archive_file=os.path.join(d, "none.json"))
            try:
                s.act({"do": "remove", "id": "aaaaaa"})
                sc_stats.import_zip_file(z, root=os.path.join(d, "telemetry"), archive_file=os.path.join(d, "csr_archive.json"))
            finally:
                os.remove(z)
            self.assertEqual([x["id"] for x in s.data()["loadouts"]], ["aaaaaa"])


class Worn(unittest.TestCase):
    def test_ports(self):
        self.assertEqual(L.worn({"Armor_Torso": "RSI_Core_01", "wep_stocked_3": "behr_rifle", "optics_attach": "x", "Armor_Legs": None, "hand": "y"}), {"core": {"c": "rsi_core_01"}, "p": {"c": "behr_rifle"}})
        self.assertEqual(L.worn(None), {})


if __name__ == "__main__":
    unittest.main()
