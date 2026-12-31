"""What's Next: the five steps to one tracked blueprint, and the way there after Track. The page's logic, run in Node."""
import json
import os
import re
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_csr_bp  # noqa: E402
import sc_csr_next  # noqa: E402
import sc_csr_pages  # noqa: E402
import sc_csr_placedata  # noqa: E402
import sc_csr_places  # noqa: E402
import sc_csr_steel  # noqa: E402
import sc_stats  # noqa: E402
from tests.test_csr_bp import FAMS, MIS, NODE, PATH, ROWS, SETS, STUB  # noqa: E402

HERE = os.path.dirname(sc_csr_next.__file__)
RECIPES = {"m": [["Iron", 0], ["Tin", 0]], "r": [[660, [[0, 2, "Frame", 0], [1, 1, "Case", 0]]]]}


@unittest.skipUnless(NODE, "node not installed")
class Steps(unittest.TestCase):
    def js(self, body, owned=("H",), pins=(), acc=None):
        own = [[next(r[1] for r in ROWS if r[0] == k), "", "", "2026-05-01", "", "", k] for k in owned]
        mis = json.loads(json.dumps(MIS))
        mis[1].append({"cat": "Mercenary"})
        rows = [r[:8] + [0] for r in ROWS]
        steel = sc_csr_steel.STEEL_JS
        plan = sc_csr_places.PLACES_JS
        plan = plan[plan.index("function planLook(d){"):plan.index("const lockSvg=")]
        data = "const PINS=%s,OWNED=%s,PATH=%s,MIS=%s,ROWS=%s,SETS=%s,FAMS=%s;" % tuple(json.dumps(x) for x in (list(pins), own, PATH, mis, rows, SETS, FAMS))
        code = data + STUB.replace("version:'5.0'}};", "version:'5.0',recipes:%s}};" % json.dumps(RECIPES)).replace("title:'Blueprints'}};", "title:'Blueprints'},next:{fn:()=>secNext(),title:'Next'},plan:{fn:()=>{},title:'Plan'}};") + """
const setInterval=()=>0,sessionStorage={getItem:k=>EL['ss'+k]||null,setItem:(k,v)=>{EL['ss'+k]=v}},mineShort=()=>'Clio, 3 More',mineHead=()=>'',mineAmt=t=>amtText(t.v,t.piece),mineBtn=r=>'<button type="button" class="s-btn s-minego" data-mine="'+r[0]+'">Where to Mine</button>';
const mineRecipe=r=>{ const c=recipeOf(r); return c?c[1].map(([m,v])=>({n:RCP().m[m][0],piece:0,v})):[]; }; const PLV={look:null}; let planned=null; const planFor=i=>{planned=i;};
""" + steel[steel.index("const SIL="):] + "\n" + sc_csr_pages.PAGES_JS + sc_csr_bp.BP_JS + sc_csr_next.NEXT_JS + plan + """
MISN=%s; const text=h=>h.replace(/<[^>]+>/g,' ').replace(/\\s+/g,' ').trim(), steps=k=>nxPlan(bpRow(k)).map(s=>[s.h,s.ok,!!s.now,text(s.t),text(s.m||''),text(s.b||'')]);
const click=d=>{ const t={dataset:d,closest:q=>{ const k=q.split(',').map(x=>/\\[data-([a-z]+)(?:="([^"]*)")?\\]/.exec(x)).find(m=>m&&m[1] in d&&(m[2]==null||m[2]===d[m[1]])); return k?t:null; }}; (EV.click||[]).forEach(f=>f({target:t,preventDefault(){}})); };
console.log(JSON.stringify((()=>{""" % json.dumps({"acc": acc or []}) + body + "})()));process.exit(0);"
        r = subprocess.run([NODE, "-"], input=code, capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr[-900:])
        return json.loads(r.stdout)

    def test_open_contract(self):
        s = self.js("return steps('C')", pins=["C"])
        self.assertEqual([(x[0], x[1], x[2]) for x in s], [("Accept the Contract", False, True), ("Get the Blueprint", False, False), ("Gather Materials", False, False), ("Craft It", False, False)])
        self.assertEqual(s[0][3:], ["Clear Out", "Nyx, Acme", "Contract&ensp;\u203a"])          # no category known, so no path
        self.assertEqual(s[3][3:5], ["Item Fabricator", "Craft Time 11 min"])
        self.assertEqual(s[3][5], "")                                                       # nothing to craft before you own it

    def test_missing_standing_comes_first(self):
        s = self.js("return steps('B')", pins=["B"])
        self.assertEqual(s[0][:4], ["Standing", False, True, "Junior, Acme"])
        self.assertIn("400 Rep to Go", s[0][4])
        self.assertIn("4 Runs of Clear Out", s[0][4])
        self.assertEqual(s[1][4], "mobiGlas, Contracts, Mercenary, Pyro, Stanton, Acme")

    def test_accepted_by_class_or_title(self):
        for acc in ([[1, "Raid the Base"]], [[2, "Raid the Base"]], [[None, "Raid the Base"]]):
            s = self.js("return steps('B')", pins=["B"], acc=acc)
            self.assertEqual([x[1] for x in s], [True, True, False, False, False], acc)
            self.assertTrue(s[2][2])
            self.assertEqual(s[2][5], "Mission Plan")
        self.assertFalse(self.js("return steps('B')", pins=["B"], acc=[[3, "Old Job"], [None, "Other"]])[1][1])
        self.assertEqual(self.js("return steps('K1')", pins=["K1"], acc=[[1, "Raid the Base"]])[1][3], "Raid the Base")     # the one you took, not the best one

    def test_owned_starts_at_the_materials(self):
        s = self.js("return steps('H')", pins=["H"])
        self.assertEqual([x[0] for x in s if x[2]], ["Gather Materials"])
        self.assertEqual(s[-1][5], "Crafted")
        s = self.js("PREFS.gathered={me:{Iron:2,Tin:1}}; return steps('H')", pins=["H"])
        self.assertEqual([x[0] for x in s if x[2]], ["Craft It"])
        self.assertIn("From the Start", self.js("return steps('S')", pins=["S"])[0][3])

    def test_no_source(self):
        self.assertEqual(self.js("return steps('H2')", pins=["H2"])[0][:4], ["Contract", False, True, "No Known Contract"])
        off = self.js("return steps('G2')", pins=["G2"])[0]
        self.assertEqual((off[3], off[4], off[5]), ("Not in Game Now", "Old Job, Acme", "Contract&ensp;\u203a"))

    def test_the_one_you_tracked_is_in_front(self):
        self.assertEqual(self.js("const a=nxLead()[0]; bpToggle('B'); const b=nxLead()[0]; click({next:'C'}); return [a,b,nxLead()[0],section]", pins=["C", "K1"]), ["C", "B", "C", "next"])
        self.assertEqual(self.js("nxFront('K1'); NX.key=null; NX.acc=''; return nxLead()[0]", pins=["C", "K1"]), "K1")      # after a reload
        self.assertEqual(self.js("return nxLead()[0]", pins=["G2", "H2", "H"]), "H")
        self.assertIsNone(self.js("return nxLead()"))

    def test_crafted_and_undo(self):
        got = self.js("section='next'; const o=[]; click({craft:'H'}); o.push(bpPins().slice(),steps('H').every(s=>s[1]),steps('H').pop()[5],nxShown()[0]); click({uncraft:''}); o.push(bpPins().slice(),steps('H').pop()[3]); return o", pins=["C", "H", "K1"])
        self.assertEqual(got, [["C", "K1"], True, "Undo Next Blueprint", "H", ["C", "H", "K1"], "Item Fabricator"])
        self.assertEqual(self.js("section='next'; click({craft:'H'}); return steps('H').pop()[5]", pins=["H"]), "Undo Add Blueprint")

    def test_undo_keeps_what_was_tracked_since(self):
        self.assertEqual(self.js("section='next'; click({craft:'H'}); bpPinsSet(['K1',...bpPins()]); click({uncraft:''}); return bpPins()", pins=["C", "H"]), ["C", "H", "K1"])

    def test_nothing_tracked_still_helps(self):
        html = self.js("secNext(); return EL['#content'].innerHTML")
        for s in ('id="nxQ"', ">Contract Available<", 'data-track="C"', 'data-bpgrp="comp"', "Accepted Missions", "Closest to the Next Standing"):
            self.assertIn(s, html)
        self.assertEqual(self.js("nxFind('cooler'); return [section,BP.q,BP.key]"), ["blueprints", "cooler", None])

    def test_open_now_tiles_open_their_blueprint(self):
        """2026-12-30: their click was only known on the Blueprints page, on What's Next they did nothing"""
        html = self.js("secNext(); return EL['#content'].innerHTML")
        self.assertIn('data-bp="C"', html)
        self.assertNotIn("data-pick=", html)
        self.assertEqual(self.js("click({bp:'C'}); return [section,BP.key]"), ["blueprints", "C"])

    def test_buttons_land_on_the_contract(self):
        got = self.js("click({way:'1',waykey:'K1'}); const h=EL['#content'].innerHTML; return [section,BP.key,BP.way,/<b class=\"t\">Raid the Base/.test(h),/s-ctr s-sel\" data-way=\"1\"/.test(h)]", pins=["K1"])
        self.assertEqual(got, ["blueprints", "K1", 1, True, True])
        self.assertEqual(self.js("click({planfor:'2'}); return planned"), 2)

    def test_the_step_in_the_game_has_no_main_button(self):
        b = self.js("return nxPlan(bpRow('C')).map(s=>[s.h,s.now,/s-btn p/.test(s.b||'')])")
        self.assertEqual([x for x in b if x[0] == "Accept the Contract"], [["Accept the Contract", True, False]])

    def test_whats_next_stands_beside_track_from_the_start(self):
        off, on = self.js("PREFS.pins.me=[]; BP.key='C'; const a=bpDetail(); PREFS.pins.me=['C']; return [a,bpDetail()]")
        self.assertNotIn("data-next", off)                                                    # no key that does nothing
        self.assertRegex(on, r'class="s-btn s p" data-next="C">.*data-track="C"')               # before Track, that one stays where it was

    def test_track_leads_on(self):
        tile, page, off, none = self.js("return [bpMarkTile(bpRow('C')),(BP.key='C',bpDetail()),(BP.key='G2',bpDetail()),bpMarkTile(bpRow('G2'))]", pins=["C", "G2"])
        self.assertIn('data-next="C"', tile)
        self.assertIn('aria-pressed="true"', tile)
        self.assertIn('class="s-btn s p" data-next="C"', page)
        self.assertNotIn("data-next", off + none)                                          # nothing can be next
        self.assertNotIn('data-next=', off)
        self.assertNotIn("data-next", self.js("return bpMarkTile(bpRow('C'))"))

    def test_mission_plan_says_what_it_has(self):
        d = {"names": {"a": "Raid the Base", "b": "Clear Out"}, "cls": {"a": "hard"}, "stops": [{"mids": ["x"]}, {"mids": ["a", "x"]}, {"mids": ["a"]}]}
        got = self.js("const d=%s; return [1,0,3].map(i=>{ PLV.look=i; const q=planLook(d); return [q.t,q.at,q.s]; })" % json.dumps(d))
        self.assertEqual(got, [["Raid the Base", [1, 2], "Stops 2, 3"], ["Clear Out", [], "No Known Place"], ["Old Job", [], "Not Accepted Yet"]])


class Data(unittest.TestCase):
    def test_accepted_missions_name_their_row(self):
        p = {"names": {"a": "One", "b": "Two"}, "cls": {"a": "x"}}
        self.assertEqual(sc_csr_placedata.accepted(p, {"x": 7}.get), [[7, "One"], [None, "Two"]])
        self.assertEqual(sc_csr_placedata.accepted({}), [])

    def test_categories_are_the_games_names(self):
        with open(os.path.join(HERE, "sc_missions.json"), encoding="utf-8") as fh:
            rows = json.load(fh)["rows"]
        cats = {r[11]["cat"] for r in rows if "cat" in r[11]}
        self.assertIn("Mercenary", cats)
        self.assertEqual([c for c in cats if not c[0].isupper()], [])
        self.assertGreater(sum("cat" in r[11] for r in rows if r[8]), 790)

    def test_a_list_changed_on_the_same_day_is_newer(self):
        import tempfile
        with tempfile.TemporaryDirectory() as d:
            for name, head in (("a", '{"version":"5.0","fetched":"2026-12-28","rows":['), ("b", '{"version":"5.0","fetched":"2026-12-28","rev":2,"rows":['), ("c", '{"fetched": "2026-12-29"')):
                with open(os.path.join(d, name), "w", encoding="utf-8") as fh:
                    fh.write(head)
            a, b, c = (sc_stats._cache_fetched(os.path.join(d, x)) for x in "abc")
        self.assertTrue(a < b < c)

    def test_styles_keep_to_their_own_classes(self):
        for sel in re.findall(r"(?:^|\})\s*([^{}@]+)\{", sc_csr_next.NEXT_CSS):
            for one in re.split(r",(?![^(]*\))", sel):
                self.assertRegex(one.strip(), r"^\.s-", one)
        self.assertEqual(re.findall(r"#[0-9a-fA-F]{3,6}\b", sc_csr_next.NEXT_CSS), [])

    def test_it_is_in_the_exe(self):
        with open(os.path.join(HERE, "csr.spec"), encoding="utf-8") as fh:
            self.assertIn('"sc_csr_next"', fh.read())


if __name__ == "__main__":
    unittest.main()
