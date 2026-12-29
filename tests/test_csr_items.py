"""The Catalog: what /api/specs sends, and the page's own rules, run in Node."""
import gzip
import json
import os
import shutil
import subprocess
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tests"), os.path.join(ROOT, "tools")]
import build_concepts  # noqa: E402
import sc_csr_items  # noqa: E402
import sc_specs  # noqa: E402
import sc_stats  # noqa: E402

NODE = shutil.which("node")
P = sc_csr_items.payload({"aegs_gladius": ("Gladius", "Aegis"), "aegs_gladius_pir": ("Gladius", "Aegis"), "drak_corsair": ("Corsair", "Drake")})


def node(js):
    r = subprocess.run([NODE, "-e", sc_csr_items.ITEMS_MODEL_JS + "\nconst D=JSON.parse(require('fs').readFileSync(0,'utf8')), of=c=>D.of[c]?D.specs[D.of[c][0]]:(r=>r&&D.specs[r[5]])(D.rows.find(r=>r[0]===c));process.stdout.write(JSON.stringify(" + js + "))"],
                       input=json.dumps(P), capture_output=True, text=True, encoding="utf-8", timeout=60)
    if r.returncode:
        raise AssertionError(r.stderr[-1500:])
    return json.loads(r.stdout)


class Answer(unittest.TestCase):
    def test_editions_with_the_same_numbers_share_a_row(self):
        self.assertEqual(list(P["ships"]), ["aegs_gladius", "drak_corsair"])

    def test_rows(self):
        by = {r[0]: r for r in P["rows"]}
        self.assertEqual(by["shld_godi_s01_allstop_scitem"][1:5][0::2], ["AllStop", "Military"])
        self.assertGreater(len(by["behr_rifle_ballistic_01"][6]), 5)            # its skins
        self.assertEqual([r[1] for r in P["rows"] if "PLACEHOLDER" in r[1] or not r[1]], [])
        self.assertFalse(any(P["specs"][r[5]]["k"] == "mount" for r in P["rows"]))

    def test_sent_packed_once_and_not_again(self):
        sc_csr_items._GZ.clear()
        code, body, _, head = sc_csr_items.answer(lambda: {"aegs_gladius": ("Gladius", "")})
        self.assertEqual((code, head["Content-Encoding"]), (200, "gzip"))
        self.assertIn("aegs_gladius", json.loads(gzip.decompress(body))["ships"])
        self.assertEqual(sc_csr_items.answer(lambda: 1 / 0, head["ETag"])[0], 304)
        sc_csr_items._GZ.clear()

    def test_without_the_file(self):
        was, sc_csr_items.SPECS = sc_csr_items.SPECS, sc_specs.Specs(lambda: "nope.json")
        try:
            self.assertEqual(sc_csr_items.answer(lambda: {})[0], 404)
        finally:
            sc_csr_items.SPECS = was

    def test_ship_names_come_without_the_matrix(self):
        class Ships:
            ok, game = True, {"aegs_redeemer": {"name": "Redeemer", "man": "Aegis Dynamics"}, "aegs_gladius": {}}

            @staticmethod
            def display(cls):
                return {"drak_corsair": ("Corsair", "Drake", 1)}.get(cls, (cls.replace("_", " "), "", None))      # what the matrix says without a record
        with mock.patch.object(sc_stats, "SHIPS", Ships):
            got = sc_stats.spec_ships()
        self.assertEqual({k: got.get(k) for k in ("aegs_redeemer", "drak_corsair", "aegs_sabre")}, {"aegs_redeemer": ("Redeemer", "Aegis Dynamics"), "drak_corsair": ("Corsair", "Drake"), "aegs_sabre": None})
        self.assertEqual(got["aegs_sabre_firebird_collector_milt"], ("Sabre Firebird Wikelo War Special", "Aegis Dynamics"))        # in the game's files only


class Concepts(unittest.TestCase):
    """Ships that are announced and not in the game."""
    def test_the_list(self):
        d, ships = sc_csr_items.concepts(), sc_csr_items.SPECS.d["ships"]
        self.assertRegex(d["fetched"], r"^20\d\d-\d\d-\d\d$")
        self.assertGreater(len(d["ships"]), 20)
        for k, x in d["ships"].items():
            self.assertNotIn(k, ships)
            self.assertIn(x["state"], ("In Concept", "In Production"), k)
            self.assertTrue(x["maker"] and x["role"] and x["url"].startswith("https://robertsspaceindustries.com/"), k)
            self.assertEqual([c for c in x.get("loaner", []) if c not in ships], [], k)
            self.assertFalse(set(x) - {"name", "maker", "role", "size", "dim", "crew", "scu", "state", "loaner", "url"}, k)      # no combat numbers
        self.assertEqual(d["ships"]["anvl_odin"]["loaner"], ["aegs_idris_p"])

    def test_every_one_has_a_picture(self):
        with open(os.path.join(ROOT, "sc_assets.json"), encoding="utf-8") as fh:
            items = json.load(fh)["items"]
        for size in ("concept-480", "concept-1600"):
            self.assertEqual(set(items[size]), set(sc_csr_items.concepts()["ships"]))

    def test_one_that_came_into_the_game_has_no_page_left(self):
        self.assertNotIn("anvl_odin", sc_csr_items.concepts(ships={"anvl_odin": 1})["ships"])
        self.assertEqual(sc_csr_items.concepts("nope.json"), {"fetched": "", "ships": {}})

    def test_the_builder(self):
        x = {"name": " Odin ", "manufacturer": {"name": "Anvil Aerospace", "code": "ANVL"}, "focus": "Medium Repair / Medium Refuel", "size": "capital", "length": "752", "beam": 222, "height": None,
             "min_crew": 33, "max_crew": 65, "cargocapacity": 0, "url": "/pledge/ships/odin/Odin"}
        got = build_concepts.ship(x, "| productionstate = Active production\n", ["Idris-P", "Nowhere"], {})
        self.assertEqual(got, {"name": "Odin", "maker": "Anvil Aerospace", "role": "Medium Repair, Medium Refuel", "size": "Capital", "crew": [33, 65], "state": "In Production", "loaner": ["aegs_idris_p"], "url": "https://robertsspaceindustries.com/pledge/ships/odin/Odin"})
        self.assertEqual([build_concepts.state(t) for t in (None, "| productionstate = Active for Squadron 42", "| productionstate = Long term production")], ["In Concept"] * 3)
        self.assertEqual(build_concepts.key("RSI", "Zeus Mk II MR"), "rsi_zeus_mk_ii_mr")
        self.assertTrue(build_concepts.in_game("Javelin", "AEGS", {"aegs_javelin": 1}, {}))

    @unittest.skipUnless(NODE, "needs node")
    def test_page_and_list(self):
        import test_csr_loadouts as L
        got = L.page("section='items'; IT.sel='anvl_odin'; secItems(); const a=html(); IT.d.by.anvl_odin.m=EVIL; IT.d.by.anvl_odin.x={...IT.d.by.anvl_odin.x,url:'javascript:alert(1)',role:EVIL}; secItems(); const b=html(); IT.sel=null; IT.kind='soon'; secItems(); const c=El('#itT').innerHTML; return [a,b,c,itRows().length,IT.d.list.filter(r=>r.k==='ship').some(r=>r.c==='anvl_odin')];")
        self.assertIn("k=concept&c=anvl_odin&s=1600", got[0])
        self.assertIn('data-item="aegs_idris_p"', got[0])
        self.assertNotIn("Build Loadout", got[0])
        for h in got[1:3]:
            self.assertNotIn("<img src=x", h)
            self.assertNotIn("javascript:", h)
        self.assertIn("In Production", got[2])
        self.assertEqual(got[3:], [len(sc_csr_items.concepts()["ships"]), False])


@unittest.skipUnless(NODE, "needs node")
class Page(unittest.TestCase):
    def test_same_peak_damage_as_python(self):
        S = sc_csr_items.SPECS
        got = node("D.rows.map(r=>[r[0],itDps(D.specs[r[5]])])")
        for c, v in got:
            want = S.dps(S.of(c))
            self.assertAlmostEqual(v or 0, want or 0, 3, c)

    def test_a_ship(self):
        f = dict(node("itShipFacts(D.ships.aegs_gladius[2],of)"))
        self.assertEqual({r[0]: r[1] for r in f["Defense"]}, {"Shield": "7,414", "Armor": "3,036", "Hull, Body": "2,350"})
        self.assertEqual({r[0]: r[1] for r in f["Power"]}, {"Power Made": "16", "Parts at Full Use": "18", "Coolant Made": "68"})
        self.assertEqual([r[:2] for r in f["Firepower, All Guns"]], [["Peak Damage per Second", "4,035"]])

    def test_no_empty_or_broken_value_anywhere(self):
        bad = node("D.rows.flatMap(r=>itFacts(D.specs[r[5]]).flatMap(s=>s[1].filter(x=>!x[0]||/NaN|undefined|null/.test(String(x[0])+x[1])).map(x=>[r[0],s[0],x])))")
        self.assertEqual(bad, [])

    def test_every_kind_has_a_place(self):
        self.assertEqual(node("[...new Set(D.rows.map(r=>itKind(D.specs[r[5]])))].filter(k=>!IT_KINDS.some(q=>q[0]===k))"), [])
        self.assertEqual(node("['rpod_s1_hrst_6x_s1','rpod_s3_fski_9x_s3','rsi_constellation_taurus_tractor_beam'].map(c=>itKind(of(c)))"), ["gun", "gun", "util"])

    def test_every_list_can_be_filled(self):
        """every column of every row, also a rocket pod without firing modes"""
        bad = node("(()=>{const B=[];for(const r of D.rows){const x=D.specs[r[5]],k=itKind(x);try{for(const c of itCols(k)) c[1](x)}catch(e){B.push(r[0]+' '+k)}}return B})()")
        self.assertEqual(bad, [])

    def test_a_set_of_armor(self):
        """a piece is worn with the rest of its set and always with an undersuit"""
        got = node("itWear(itSets(D.rows.map(r=>({c:r[0],n:r[1],sk:r[6],x:D.specs[r[5]]}))),'core','kap_combat_heavy_core_01_01_01','Monolith Core')")
        self.assertEqual(got, ["cds_undersuit_01_01_01", "kap_combat_heavy_legs_01_01_01", "kap_combat_heavy_arms_01_01_01", "kap_combat_heavy_core_01_01_01", "kap_combat_heavy_helmet_01_01_01", "kap_combat_heavy_backpack_01_01_01"])
        self.assertEqual(node("itWear({},'undersuit','u','x')"), ["u"])
        self.assertEqual(node("itWear({},'helmet','h','Odd Helmet')"), ["cds_undersuit_01_01_01", "h"])

    def test_slots(self):
        self.assertEqual(node("itFits(D.ships,of('behr_lasercannon_s3'),of)").pop(0), ["aegs_gladius", 3])

    def test_an_announced_ship(self):
        x = sc_csr_items.concepts()["ships"]["anvl_odin"]
        self.assertEqual(node(f"itSoonFacts({json.dumps(x)}).map(r=>r.slice(0,2))"), [["Status", "In Concept"], ["Role", "Battlecruiser"], ["Size", "Capital"], ["Length", "752"], ["Width", "222"], ["Height", "213"], ["Crew", "33 to 65"], ["Cargo", "6,000"]])
        self.assertEqual(node("itSoonFacts({state:'In Concept',crew:[1]}).map(r=>r[1])"), ["In Concept", "1"])         # nothing announced, no line

    def test_sorting_puts_missing_values_last(self):
        rows = "[{n:'b',x:{v:2}},{n:'a',x:{}},{n:'c',x:{v:9}}]"
        self.assertEqual(node(f"[true,false].map(up=>itSort({rows},['V',x=>x.v],up).map(r=>r.n).join(''))"), ["bca", "cba"])


if __name__ == "__main__":
    unittest.main()
