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
import build_facets  # noqa: E402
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
    def test_classes_with_the_same_numbers_share_a_row(self):
        got = sc_csr_items.payload({"orig_890jump": ("890", ""), "orig_890jump_hijacked": ("890", ""), "aegs_gladius": ("Gladius", ""), "aegs_gladius_pir": ("Gladius", "")})
        self.assertEqual(sorted(got["ships"]), ["aegs_gladius", "aegs_gladius_pir", "orig_890jump"])       # an edition stays, for the choice
        self.assertEqual((got["edOf"]["aegs_gladius_pir"], [e[1] for e in got["eds"]["aegs_gladius"]]), ("aegs_gladius", ["Standard", "Pirate"]))
        self.assertNotIn("drak_corsair", got["eds"])

    def test_editions(self):
        d = sc_csr_items.SPECS.d
        E = {e[0]: (b, e) for b, L in d["editions"].items() for e in L[1:]}
        self.assertEqual(len(E), sum(len(L) - 1 for L in d["editions"].values()))                          # each belongs to one ship
        for c, (b, e) in E.items():
            self.assertIn(c, d["ships"])
            self.assertNotIn(b, E)
            self.assertTrue(e[1] and e[1] != "Standard", c)
            A, B = ({p[0] for p in d["ships"][x]["load"]} for x in (b, c))
            self.assertGreater(len(A & B) / len(A | B), .3, c)                                              # really the same ship
        for L in d["editions"].values():
            self.assertEqual((L[0][1:], len({e[1] for e in L})), (["Standard", ""], len(L)))
        self.assertEqual(sorted(e[1] for e in d["editions"]["drak_corsair"]), ["Executive Hangar, Military", "Executive Hangar, Stealth", "Standard"])
        self.assertFalse([c for c in E if any(w in c for w in ("_ai", "hijacked", "test", "unmanned", "dead"))])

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


class Facets(unittest.TestCase):
    """The words to filter by."""
    def test_words_of_the_texts(self):
        f = build_facets.facet
        self.assertEqual(f("gun", "", r"Item Type: Ballistic Gatling Turret\nSize: 2", ""), {"t": "Gatling", "d": "Ballistic"})
        self.assertEqual(f("gun", "'WRATH' Cannon", "Item Type: Plasma Canon", ""), {"t": "Cannon", "d": "Plasma"})
        self.assertEqual(f("gun", "Snapper S2 Repeater", "", ""), {"t": "Repeater"})
        self.assertEqual([f("weapon", "", rf"Item Type: SMG\nClass: {c}", "").get("d") for c in ("Energy\xa0(Laser)", "Laser", "Ballistic", "Gadget")], ["Laser", "Laser", "Ballistic", None])
        self.assertEqual(f("attachment", "", r"Type: Telescopic\nMagnification: 1.5x - 4x", "IronSight"), {"t": "Telescopic", "m": [1.5, 4]})
        self.assertEqual([f("armor", "", t, "Heavy").get("t") for t in ("Item Type: Super Heavy Armor", "Item Type: Light Backpack", "Item Type: Racing Flight Suit", "")], ["Super Heavy", "Light", "Racing Flight Suit", "Heavy"])
        self.assertEqual(f("armor", "", "", "UNDEFINED"), {})

    def test_the_shipped_list(self):
        d = sc_csr_items.SPECS.d
        got = sc_csr_items.facets(d, d["ships"])
        self.assertEqual(set(got["about"]), set(d["ships"]))
        self.assertTrue(all(s["size"] and s["role"] for s in got["about"].values()))
        w = [c for c, r in d["of"].items() if d["specs"][r[0]]["k"] == "weapon" and len(r) > 1]
        self.assertGreater(sum("t" in got["facets"][got["facet"][c]] for c in w if c in got["facet"]), .97 * len(w))
        self.assertLess(len({got["facets"][got["facet"][c]].get("t") for c in w if c in got["facet"]}), 25)

    @unittest.skipUnless(NODE, "needs node")
    def test_in_the_page(self):
        self.assertEqual(node("[itFacet(D,'behr_rifle_ballistic_01'),itFacet(D,'aegs_gladius'),itFacet(D,'nothing'),itFacet({},'x')]"), [{"t": "Assault Rifle", "d": "Ballistic"}, {"size": 2, "role": "Light Fighter", "career": "Combat"}, {}, {}])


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
    def test_edition_page(self):
        import test_csr_loadouts as L
        got = L.page("section='items'; El('.it-r.s-sel').closest=()=>({offsetTop:0}); const go=c=>{ IT.sel=c; secItems(); return html(); }; const a=go('drak_corsair'), b=go('drak_corsair_pyam_exec'), t=go('rsi_constellation_taurus_collector_military'), g=go('drak_golem_ox'); IT.sel=null; IT.kind='ship'; secItems(); const all=itRows(), l=El('#itT').innerHTML; IT.q='wikelo corsair'; const none=itRows().length; IT.q='corsair exec'; itTable(); const h=El('#itT').innerHTML; IT.q='corsair'; itTable(); return [a,b,t,g,all.filter(r=>/corsair/.test(r.c)).map(r=>r.c),none,h,El('#itT').innerHTML,IT.d.by.drak_corsair_pyam_exec.k];")
        self.assertIn('value="drak_corsair" selected', got[0])
        self.assertNotIn("Other Than Standard", got[0])
        self.assertIn('value="drak_corsair_pyam_exec" selected', got[1])
        self.assertIn("Other Than Standard", got[1])
        self.assertIn("k=ship&c=drak_corsair_pyam_exec", got[1])
        self.assertRegex(got[2], r'<span>Hydrogen</span><b class="it-mv"><small>19 \u2192</small> 33')
        self.assertNotIn("itEd", got[3])
        self.assertEqual(got[4:6], [["drak_corsair"], 0])
        self.assertRegex(got[6], r'data-item="drak_corsair_(pyam_exec|exec_stealthindustrial)"')
        self.assertIn('data-item="drak_corsair"', got[7])
        self.assertEqual(got[8], "ship")

    @unittest.skipUnless(NODE, "needs node")
    def test_looks_with_another_model(self):
        import test_csr_loadouts as L
        got = L.page("section='items'; El('.it-r.s-sel').closest=()=>({offsetTop:0}); const go=c=>{ IT.sel=c; secItems(); return html(); }; return [go('behr_rifle_ballistic_02_civilian'),go('ksar_smg_energy_01_cc17'),IT.d.by.ksar_smg_energy_01_cc17.c,itSameModel(IT.d,'ksar_smg_energy_01','ksar_smg_energy_01_cc17'),itSameModel(IT.d,'gmni_rifle_ballistic_01','gmni_rifle_ballistic_01_collector01')];")
        self.assertIn("Same Specs, Other Model", got[1])
        self.assertEqual(got[2:], ["ksar_smg_energy_01", False, True])

    @unittest.skipUnless(NODE, "needs node")
    def test_search_shows_the_look(self):
        import test_csr_loadouts as L
        got = L.page("section='items'; IT.sel=null; const find=q=>{ IT.q=q; secItems(); itTable(); return El('#itT').innerHTML; }; return [find('warden keystone'),find('warden backpack'),find('battalion first legion tyrant'),IT.d.by.vgl_combat_heavy_backpack_01_03_01.c,find('first legion').match(/<tr data-item/g).length]")
        self.assertRegex(got[0], r'data-item="vgl_combat_heavy_backpack_01_03_01".*?title="Warden Backpack Keystone">Warden Backpack Keystone')
        self.assertRegex(got[1], r'data-item="vgl_backpack_heavy_01_01_01".*?>Warden Backpack ')
        self.assertIn("Battalion Core First Legion Tyrant", got[2])
        self.assertEqual(got[2].count("data-item"), 3)              # core, arms and legs, each once
        self.assertEqual(got[3], "vgl_backpack_heavy_01_01_01")
        self.assertEqual(got[4], sum(1 if "First Legion" in r[1] and 2 * n >= len(r[6]) else n + ("First Legion" in r[1]) for r in P["rows"] for n in [sum("First Legion" in s[1] for s in r[6])]))     # each look, one row where most of it is that

    def test_no_two_ships_with_one_name(self):
        """Editions stand on the page of their ship, all others need a name of their own."""
        with mock.patch.object(sc_stats, "SHIPS", sc_stats.sc_names.ShipIndex(cache=os.path.join(ROOT, "sc_ship_matrix.json"))):
            self.assertTrue(sc_stats.SHIPS.load(allow_fetch=False))
            got = sc_stats.spec_ships()
        other, seen = {e[0] for L in sc_csr_items.SPECS.d["editions"].values() for e in L[1:]}, {}
        for c, (n, _) in got.items():
            if c not in other:
                seen.setdefault(n, []).append(c)
        self.assertEqual({n: L for n, L in seen.items() if len(L) > 1}, {})
        self.assertEqual([got[c][0] for c in ("orig_600i", "orig_600i_touring", "vncl_glaive", "espr_glaive")], ["600i Explorer", "600i Touring", "Vanduul Glaive", "Glaive"])

    @unittest.skipUnless(NODE, "needs node")
    def test_the_nose_guns_of_an_idris(self):
        import test_csr_loadouts as L
        got = L.page("section='items'; IT.sel=null; IT.kind='gun'; secItems(); itTable(); const a=El('#itT').innerHTML; const other=IT.d.list.filter(r=>r.x.own).map(r=>r.c).sort(), s={kind:'gun',lo:10,hi:10}; return [a,other,loFits(s,IT.d.by.klwe_massdriver_s10.x),itUnit('1','segments'),itUnit('2','segments'),itUnit(1,'m'),flOptions('gun',itRows().map(r=>flRead(IT.d,'gun',r,0)))[0][1].map(w=>w[0])];")
        self.assertIn('data-item="klwe_massdriver_s10"', got[0])
        self.assertEqual(got[1], ["hrst_laserbeam_bespoke", "klwe_massdriver_s10", "mrck_s10_aegs_idris_nose_s12_torpedo"])
        self.assertEqual(got[6], [f"S{n}" for n in range(1, 11)])
        self.assertEqual(got[2:6], [False, "segment", "segments", "m"])          # no other slot of that size offers them

    @unittest.skipUnless(NODE, "needs node")
    def test_a_suit_with_fixed_tools(self):
        import test_csr_loadouts as L
        got = L.page("section='items'; El('.it-r.s-sel').closest=()=>({offsetTop:0}); const go=c=>{ IT.sel=c; secItems(); return html(); }; return [go('argo_atls_geo'),go('aegs_gladius')]")
        self.assertIn("Lawson Mining Laser", got[0])
        self.assertIn("Running", got[0])
        self.assertNotIn("Build Loadout", got[0])               # nothing on it can be changed
        self.assertIn("Build Loadout", got[1])

    @unittest.skipUnless(NODE, "needs node")
    def test_every_piece_is_found_by_its_name(self):
        lost = node("(()=>{ const L=D.rows.map(([c,n,m,cl,g,i,sk])=>({c,n,m:D.makers[m]||'',cl,sk})); return L.flatMap(r=>[[r.c,r.n],...r.sk].filter(([c,n])=>{ const q=n.trim().toLowerCase().split(/\\s+/), F=itFound(r,q); return !F.some(f=>f===r?q.every(w=>(r.n+' '+r.m+' '+r.cl).toLowerCase().includes(w)):f.c===c); })); })()")
        self.assertEqual(lost, [])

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
        self.assertEqual(node("['volt_rifle_energy_01','klwe_smg_energy_01','none_shotgun_ballistic_01','apar_hmg_ballistic_01','grin_tractor_01','kegr_fire_extinguisher_01','banu_melee_01','behr_gren_frag_01'].map(c=>itKind(of(c),c))"),
                         ["weapon"] * 4 + ["tool"] * 4)          # no damage in the files doesn't make a rifle a tool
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

    def test_a_set_is_filled(self):
        """by the numbering where the helmet has another name, by the plain set where a color has no other parts"""
        S = "const L=itSets(D.rows.map(r=>({c:r[0],n:r[1],sk:r[6],x:D.specs[r[5]]}))),N={};for(const r of D.rows)for(const [c,n] of [[r[0],r[1]],...r[6]])N[c]=n;"
        got = node("(()=>{" + S + """return [['helmet','qrt_specialist_medium_helmet_01_05_01'],['core','kap_combat_heavy_core_01_01_01']].map(([s,c])=>itWear(L,s,c,N[c]).map(c=>N[c]))})()""")
        self.assertEqual(got[0][1:5], ["Artimex Legs", "Artimex Arms", "Artimex Core", "Artimex Helmet Ultimatum"])
        other = node("(()=>{" + S + """const c=Object.keys(N).find(c=>N[c]==='ORC-mkV Core Black');return itWear(L,'core',c,N[c]).map(c=>N[c])})()""")
        self.assertIn("G-2 Helmet Black", other)
        few = node("(()=>{" + S + """let all=0,few=0;for(const r of D.rows){const x=D.specs[r[5]];if(x.k!=='armor'||!['legs','arms','core','helmet'].includes(x.slot))continue;for(const [c,n] of [[r[0],r[1]],...r[6]]){all++;const q=itWear(L,x.slot,c,n);if(!q.includes(c))return 'lost '+c;if(q.filter(c=>c!=='cds_undersuit_01_01_01'&&!/backpack/.test(c)).length<4)few++}}return [all,few]})()""")
        self.assertGreater(few[0], 2000)
        self.assertLess(few[1], 300)          # 1,303 before: single helmets and jackets have no set in the game

    def test_what_the_set_is_called(self):
        S = "const L=itSets(D.rows.map(r=>({c:r[0],n:r[1],sk:r[6],x:D.specs[r[5]]}))),W={};for(const r of D.rows){const s=D.specs[r[5]].slot;if(D.specs[r[5]].k==='armor'&&s!=='undersuit')for(const [c,n] of [[r[0],r[1]],...r[6]])W[n]=itSetWord(L,s,c,n)}"
        got = node("(()=>{" + S + """return ['Monde Core','Strata Helmet Onyx','ADP-mk4 Core Resolute','Deadhead Helmet','Fieldsbury Dark Bear Helmet','Carnifex Armor Core'].map(n=>W[n])})()""")
        self.assertEqual(got[:5], ["Full Set", "Full Set, Mixed Looks", "Full Set, Mixed Looks", "", ""])
        words = node("(()=>{" + S + """const T={};for(const n in W)T[W[n]]=(T[W[n]]||0)+1;return T})()""")
        self.assertGreater(words["Full Set"], 1500)
        self.assertIn("Set, 2 of 4 Parts", words)
        self.assertNotIn("Set, 4 of 4 Parts", words)

    def test_a_version_keeps_its_own_numbers(self):
        """one row for the type, but its Redshift stands another climate than the plain one: the page gets both"""
        n = {s[1]: (r, s[0]) for r in P["rows"] for s in [r[:2]] + r[6]}
        a, b = n["Morozov-SH Helmet"], n["Morozov-SH Helmet Redshift"]
        self.assertIs(a[0], b[0])
        self.assertEqual((P["specs"][a[0][5]]["temp"], P["specs"][P["of"][b[1]][0]]["temp"]), ([-90, 115], [-97, 121]))

    def test_parts_of_an_edition(self):
        a = "{load:[['g1','a'],['g2','a'],['old','b'],['e','']]}"
        b = "{load:[['g1','c'],['g2','c'],['new','b'],['e','d']]}"
        self.assertEqual(node(f"itEdParts({a},{b},c=>({{k:c==='b'?'shield':'gun'}}))"), [["a", "c", 2], ["", "d", 1]])        # a renamed slot is no difference
        self.assertEqual(node("itEdMoved([['Fuel',[['H','19'],['Q','7']]]],[['Fuel',[['H','33'],['Q','7'],['X','1']]]])"), {"Fuel|H": "19", "Fuel|X": ""})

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
