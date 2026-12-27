"""The 5.0 blueprint catalogue built from the game files must not be swapped back for the
wiki API's older 4.10 data, by the weekly refresh or by a stale copy in the data folder."""
import importlib.util
import io
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_names  # noqa: E402
import sc_stats  # noqa: E402

GAME = {"version": "5.0.205-LIVE.13468618", "fetched": "2026-12-22", "source": "game files",
        "rows": [{"k": "BP_CRAFT_asad_rifle_energy_01", "n": "Model-K2 Rifle", "c": "asad_rifle_energy_01",
                  "d": False, "m": 0, "g": "abcd1234", "u": []}]}
API_410 = {"data": [{"key": "BP_CRAFT_x", "output_name": "Old Thing", "output_class": "old_thing",
                     "game_version": "4.10.3-LIVE.13165946", "category_uuid": "11112222"}],
           "meta": {"last_page": 1}}


def tool():
    spec = importlib.util.spec_from_file_location("bcg", os.path.join(os.path.dirname(sc_stats.__file__), "tools", "build_catalogs_game.py"))
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    return m


class StarStringsTests(unittest.TestCase):
    TEXT = ("\ufeffPlain_Title=Nothing here\n"
            "Shubin_Desc=Dig.\\n<EM4>Multiple Blueprint Pools</EM4>\\n<EM4>Pool 1</EM4>\\n- Venture Arms\\n- SnowBlind (Cooler)\\n\\n<EM4>Debug Name(s):</EM4> Shubin_Dig\n"
            "Shared_Desc=Go.\\n<EM4>Potential Blueprints</EM4>\\n- Karna Rifle\\n\\n<EM4>Debug Name(s):</EM4> Job_A, Job_B\n"
            "Pays_Desc=Rep only.\\n- a list\\n<EM4>Debug Name(s):</EM4> Job_C\n")

    def setUp(self):
        self.t = tool()
        with tempfile.NamedTemporaryFile("w", suffix=".ini", delete=False, encoding="utf-8") as fh:
            fh.write(self.TEXT)
        self.addCleanup(os.remove, fh.name)
        self.texts = self.t.starstrings(fh.name)

    def test_texts(self):
        self.assertEqual(self.texts, [(["Shubin_Dig"], ["Venture Arms", "SnowBlind (Cooler)"]), (["Job_A", "Job_B"], ["Karna Rifle"])])

    def test_only_a_text_of_one_contract_adds(self):
        rows = [["Shubin_Dig", "Dig"], ["Job_A", "A"], ["Job_B", "B"]]
        bp = [{"n": "Venture Arms", "u": [], "m": 0}, {"n": "SnowBlind", "u": [["Shubin_Dig", 1.0, "Dig"]], "m": 1}, {"n": "Karna Rifle", "u": [["Job_A", 1.0, "A"]], "m": 1}]
        self.assertEqual(self.t.add_missing(rows, bp, self.texts), 1)
        self.assertEqual([b["u"] for b in bp], [[["Shubin_Dig", 1.0, "Dig"]], [["Shubin_Dig", 1.0, "Dig"]], [["Job_A", 1.0, "A"]]])


class BlueprintGameTests(unittest.TestCase):
    def setUp(self):
        self.td = tempfile.TemporaryDirectory()
        self.addCleanup(self.td.cleanup)

    def write(self, name, data):
        p = os.path.join(self.td.name, name)
        with open(p, "w", encoding="utf-8") as fh:
            json.dump(data, fh)
        return p

    def test_game_version_order(self):
        self.assertGreater(sc_names._game_ver("5.0.205-LIVE.1"), sc_names._game_ver("4.10.3-LIVE.2"))
        self.assertEqual(sc_names._game_ver(None), ())

    def test_refresh_keeps_newer_game_catalogue(self):
        idx = sc_names.BlueprintIndex(cache=self.write("bp.json", GAME))
        idx.load(allow_fetch=False)
        with mock.patch.object(sc_names.urllib.request, "urlopen",
                               return_value=io.BytesIO(json.dumps(API_410).encode())):
            idx._fetch()
        self.assertEqual(idx.version, GAME["version"])
        self.assertEqual(idx.rows[0]["n"], "Model-K2 Rifle")

    def test_data_folder_copy_replaced_by_newer_game_version(self):
        old = dict(GAME, version="4.10.3-LIVE.13165946", fetched="2026-12-22", rows=[])
        app = os.path.join(self.td.name, "app")
        res = os.path.join(self.td.name, "res")
        os.makedirs(app)
        os.makedirs(res)
        with open(os.path.join(app, "sc_blueprints.json"), "w", encoding="utf-8") as fh:
            json.dump(old, fh)
        with open(os.path.join(res, "sc_blueprints.json"), "w", encoding="utf-8") as fh:
            json.dump(GAME, fh)
        with mock.patch.object(sc_stats, "app_dir", return_value=app), \
                mock.patch.object(sc_stats, "resource_dir", return_value=res):
            p = sc_stats.cache_file("sc_blueprints.json")
        with open(p, encoding="utf-8") as fh:
            self.assertEqual(json.load(fh)["version"], GAME["version"])


if __name__ == "__main__":
    unittest.main()
