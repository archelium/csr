"""The Blueprints page: what the board shows, what one blueprint shows, and that filters stay. Its logic, run in Node."""
import json
import os
import re
import shutil
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_csr_bp  # noqa: E402
import sc_csr_pages  # noqa: E402
import sc_csr_steel  # noqa: E402
import sc_stats  # noqa: E402

NODE = shutil.which("node")
FAC = "Acme"
# dbg, title, giver, standing index, standing, rep, gain, gains, once, systems, url, more
MIS = [["easy", "Clear Out", FAC, 0, "Neutral", 0, 100, [[FAC, 100]], True, ["Nyx"], ""],
       ["hard", "Raid the Base", FAC, 1, "Junior", 500, 200, [[FAC, 200]], True, ["Pyro"], ""],
       ["hard2", "Raid the Base", FAC, 1, "Junior", 500, 200, [[FAC, 200]], True, ["Stanton"], ""],
       ["gone", "Old Job", FAC, 0, "Neutral", 0, 50, [[FAC, 50]], True, ["Nyx"], "", {"nr": 1}],
       ["guild", "Guild Job", FAC, 1, "Junior", 500, 50, [[FAC, 50]], True, ["Nyx"], "", {"also": [["Guild", "Member", 900]]}]]


def bp(key, name, cat, kind, uses=(), start=0):
    return [key, name, key.lower(), cat, kind, start, 1, [[i, 1] for i in uses], -1]


ROWS = [bp("H", "Ridge Helmet", "Armor", "Heavy \u00b7 Helmet", [0]), bp("C", "Ridge Core", "Armor", "Heavy \u00b7 Core", [0]),
        bp("H2", "Vale Helmet", "Armor", "Light \u00b7 Helmet"), bp("C2", "Vale Core", "Armor", "Light \u00b7 Core"),
        bp("B", "Ridge Backpack", "Armor", "Heavy \u00b7 Backpack", [1, 2]),
        bp("G1", "Bolt I Cannon", "Ship weapons", "Laser cannon \u00b7 S1", [1, 2]), bp("G2", "Bolt II Cannon", "Ship weapons", "Laser cannon \u00b7 S2", [3]),
        bp("K1", "Frost", "Ship components", "Cooler \u00b7 S1", [0, 1, 2]), bp("K2", "Storm", "Ship components", "Cooler \u00b7 S2", [4]),
        bp("P", "P9 \"Red\" Pistol", "FPS weapons", "Ballistic Pistol"), bp("P0", "P9 Pistol", "FPS weapons", "Ballistic Pistol", [0]),
        bp("S", "Starter Mag", "Magazines & batteries", "Magazine", start=1)]
SETS = [["Vale", "Armor", "Light", [[0, "H2", "Vale Helmet"], [1, "C2", "Vale Core"]]], ["Ridge", "Armor", "Heavy", [[0, "H", "Ridge Helmet"], [1, "C", "Ridge Core"]]]]
FAMS = [["Bolt Cannon", "Laser cannon", [[1, "G1", "Bolt I Cannon"], [2, "G2", "Bolt II Cannon"]]]]
# row, rep to go, faction, rep runs, missing, pool, runs
PATH = {"H": [0, 0, FAC, 0, 3, 4, 2], "C": [0, 0, FAC, 0, 3, 4, 2], "K1": [0, 0, FAC, 0, 3, 4, 2], "P0": [0, 0, FAC, 0, 3, 4, 2], "B": [1, 400, FAC, 4, 3, 3, 6],
        "G1": [1, 400, FAC, 4, 3, 3, 6], "G2": [3, 0, FAC, 0, 1, 1, 1], "K2": [4, 900, "Guild", 13, 1, 1, 14]}
STUB = """
const fmt=n=>Number(n).toLocaleString('en-US'),esc=s=>String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/"/g,'&quot;'),attrEsc=esc,MON=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'];
const EV={},document={addEventListener:(k,f,c)=>{(EV[k]=EV[k]||[]).push(f);},querySelectorAll:()=>[],querySelector:()=>null,activeElement:null,documentElement:{dataset:{}},body:{}},addEventListener=()=>{},location={protocol:'file:',hash:''},navigator={},CSS={escape:s=>s},scrollY=0,scrollTo=()=>{};
const EL={}; const el=k=>EL[k]=EL[k]||{innerHTML:'',value:'',focus(){},setSelectionRange(){}}; const $=k=>['#content','#bpQ','#bpTabs','#bpBoard','#nav'].includes(k)?el(k):null;
let section='blueprints',currentAccount='me',currentChannel='LIVE',current='all',PREFS={pins:{me:PINS},owned:{}};
const isEra=()=>false,inEra=()=>false,view=()=>({}),modal=()=>{},gotoSec=s=>{section=s;secBlueprints();},prefGet=k=>PREFS[k]||(PREFS[k]={}),prefSet=()=>{};
const payOf=i=>i===0?[28000]:null;
const PL=(have,need)=>({have,done:1,now:'',next:'Junior',need,runs:[[0,100,100,4,['Nyx']]],from:[]});
const ACC={career:{blueprints:OWNED},csr:{plan:{rep:{Acme:PL(100,500),Guild:PL(0,900)},path:PATH,counted:[1,1]}},order:[]};
const innerWidth=1440, getComputedStyle=()=>({fontSize:'16px'});
const A=()=>ACC, DATA={ch:{LIVE:{acct:{me:ACC}}},missions:{rows:MIS,factions:{Acme:{l:[['Neutral',0],['Junior',500],['Senior',2000]]},Guild:{l:[['Applicant',0],['Member',900]]}},version:'5.0'},bp_catalog:{rows:ROWS,sets:SETS,fams:FAMS,meta:{K1:['','A','Icebox Inc.']},version:'5.0'}};
const SECTIONS={blueprints:{fn:()=>secBlueprints(),title:'Blueprints'}};
"""


@unittest.skipUnless(NODE, "node not installed")
class Page(unittest.TestCase):
    def js(self, body, owned=("H",), pins=()):
        own = [[next(r[1] for r in ROWS if r[0] == k), "", "", "2026-05-0%d" % (i + 1), "", "", k] for i, k in enumerate(owned)]
        data = "const PINS=%s,OWNED=%s,PATH=%s,MIS=%s,ROWS=%s,SETS=%s,FAMS=%s;" % tuple(json.dumps(x) for x in (list(pins), own, PATH, MIS, ROWS, SETS, FAMS))
        code = data + STUB + sc_csr_steel.STEEL_JS[sc_csr_steel.STEEL_JS.index("const SIL="):] + sc_csr_pages.PAGES_JS + sc_csr_bp.BP_JS + """
const keys=h=>[...h.matchAll(/data-(?:pick|mark)="([^"]+)"/g)].map(m=>m[1]), heads=h=>[...h.matchAll(/<h3>(.*?)<span>/g)].map(m=>m[1]), text=h=>h.replace(/<[^>]+>/g,' ').replace(/\\s+/g,' ');
const show=o=>{ bpReset(); Object.assign(BP,{key:null,had:null,tab:''},o); return BP.key?bpDetail():bpBoard(); };
const click=d=>{ const t={dataset:d,closest:q=>{ const k=q.split(',').map(x=>/\\[data-([a-z]+)(?:="([^"]*)")?\\]/.exec(x)).find(m=>m&&m[1] in d&&(m[2]==null||m[2]===d[m[1]])); return k?t:null; }}; (EV.click||[]).forEach(f=>f({target:t,preventDefault(){}})); };
console.log(JSON.stringify((()=>{""" + body + "})()));process.exit(0);"
        r = subprocess.run([NODE, "-"], input=code, capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr[-900:])
        return json.loads(r.stdout)

    def test_the_page_opens_on_the_collection(self):
        key, html = self.js("secBlueprints(); return [BP.key,EL['#content'].innerHTML]", pins=["C"])
        self.assertIsNone(key)
        self.assertIn('id="bpBoard"', html)
        self.assertNotIn("data-bpback", html)
        self.assertLess(html.index("s-rail"), html.index("s-gtabs"))        # the tracked ones on top

    def test_where_each_one_stands(self):
        got = self.js("return Object.fromEntries(bpAll().map(r=>[r[0],bpAt(r)]))")
        self.assertEqual(got, {"H": "own", "C": "open", "H2": "none", "C2": "none", "B": "rep", "G1": "rep", "G2": "off", "K1": "open", "K2": "rep", "P": "none", "P0": "open", "S": "own"})

    def test_all_groups_show_their_best(self):
        html = self.js("return show({})")
        self.assertEqual(self.js("return heads(show({}))"), ["Armor", "Ship Components", "FPS Weapons", "Ship Weapons", "Magazines &amp; Gear"])
        self.assertEqual(html.count(">Show All<"), 5)
        self.assertIn("All 12", html)

    def test_sets_you_began_come_first(self):
        html = self.js("return show({grp:'armour'})")
        self.assertLess(html.index("Ridge</b>"), html.index("Vale</b>"))
        self.assertIn("1 of 2", html)
        self.assertEqual(self.js("return heads(show({grp:'armour'}))"), ["Single Backpacks"])

    def test_filters_narrow_together(self):
        n = "return %s.map(o=>keys(show(o)))"
        got = self.js(n % "[{grp:'comp'},{grp:'comp',size:'2'},{grp:'comp',type:'Cooler',mode:'open'},{mode:'open',grp:'fps'},{mode:'owned'}]")
        self.assertEqual(got, [["K1", "K2"], ["K2"], ["K1"], ["P0"], ["H"]])

    def test_the_ones_everyone_starts_with_are_not_counted(self):
        t = self.js("return [text(show({})),text(bpTabs()),bpGot()]")
        self.assertIn("Unlocked 1 Missing 10 Contract Available 3", t[0])
        self.assertIn("All Blueprints 1 of 12", t[1])
        self.assertEqual(t[2], 1)

    def test_a_card_keeps_its_other_pieces(self):
        html = self.js("return show({grp:'armour',mode:'open'})")
        self.assertEqual(html.count("s-dimmed"), 1)                         # the helmet you have
        self.assertNotIn("Vale", html)

    def test_search_by_name_maker_and_contract(self):
        got = self.js("return [show({q:'ridge'}),show({q:'icebox'}),show({q:'raid'}),show({q:'cooler clear'})].map(h=>[heads(h),keys(h)])")
        self.assertEqual(got[0], [[], ["H", "C", "B"]])
        self.assertEqual(got[1], [[], ["K1"]])
        self.assertEqual(got[2], [["Raid the Base"], ["B", "G1", "K1"]])
        self.assertEqual(got[3], [[], ["K1"]])

    def test_a_search_outside_the_group_says_where_it_is(self):
        html = self.js("return show({q:'frost',grp:'armour'})")
        self.assertIn("Nothing in Armor", html)
        self.assertIn("All Groups, 1 Found", html)
        self.assertIn("Nothing Matches", self.js("return show({q:'zzz'})"))

    def test_back_leads_to_the_page_it_was_opened_from(self):
        """What's Next, All 8 Contracts: the way back said All Blueprints, 2026-12-30"""
        got = self.js("""SECTIONS.next={title:'Next'}; const link=()=>/class="s-back"[^>]*>([^<]*)</.exec(EL['#content'].innerHTML)[1].slice(2);
          section='next'; click({bp:'K1'}); const a=link(); click({pick:'C'}); const b=link(); click({bpback:''}); const went=section;
          section='blueprints'; BP.key=null; secBlueprints(); click({pick:'K1'}); const c=link(); return [a,b,went,c];""")
        self.assertEqual(got, ["Next", "Next", "next", "All Blueprints"])

    def test_yours_by_day_or_by_name(self):
        got = self.js("const f=by=>{ BP.by=by; return keys(show({mode:'owned'})); }; const a=f('new'),b=f('name'); BP.by='new'; return [a,b,[...b].sort((x,y)=>bpRow(x)[1].localeCompare(bpRow(y)[1]))]", owned=("H", "C", "K1"))
        self.assertEqual(got[0], ["K1", "C", "H"])          # the last one first
        self.assertEqual(got[1], got[2])

    def test_a_long_list_of_contracts_says_its_order(self):
        self.assertEqual(self.js("return [bpCount(4),bpCount(16),bpCount(125)]"), ["4", "16, Open First", "125, Open First"])

    def test_back_keeps_search_and_filters(self):
        got = self.js("Object.assign(BP,{q:'cooler',grp:'comp',mode:'missing',size:'1'}); secBlueprints(); click({pick:'K1'}); const a=[BP.key,EL['#content'].innerHTML.includes('Search Results')]; click({bpback:''}); return [a,BP.key,BP.q,BP.grp,BP.mode,BP.size]")
        self.assertEqual(got, [["K1", True], None, "cooler", "comp", "missing", "1"])

    def test_reset(self):
        got = self.js("Object.assign(BP,{q:'x',grp:'comp',mode:'open',type:'Cooler',size:'1'}); const a=bpFiltered(); click({bpreset:''}); return [a,bpFiltered(),!bpBoard().includes('data-bpreset'),EL['#bpQ'].value]")
        self.assertEqual(got, [True, False, True, ""])

    def test_the_menu_leads_back_to_the_collection(self):
        got = self.js("Object.assign(BP,{key:'K1',grp:'comp'}); click({sec:'blueprints'}); const a=[BP.key,BP.grp]; BP.key='K1'; click({goto:'blueprints'}); return [a,[BP.key,BP.grp]]")
        self.assertEqual(got, [[None, "comp"], [None, None]])

    def test_another_group_drops_type_and_size(self):
        self.assertEqual(self.js("Object.assign(BP,{grp:'comp',type:'Cooler',size:'1'}); click({grp:'sw'}); return [BP.grp,BP.type,BP.size]"), ["sw", "", ""])

    def test_nothing_moves_while_marking(self):
        a, b = self.js("const had=new Set(['H']), f=()=>keys(show({grp:'armour',mode:'missing',had})); const a=f(); PREFS.owned.me={C:'2026-12-28'}; return [a,f()]")
        self.assertEqual(a, b)
        self.assertIn("C", a)

    def test_proven_ones_cant_be_unmarked(self):
        html = self.js("return show({grp:'armour',had:new Set(['H'])})")
        self.assertRegex(html, r'aria-checked="true" disabled title="Ridge Helmet"')

    def test_strip(self):
        track, none = self.js("const a=bpRail(); PREFS.pins.me=[]; return [a,bpRail()].map(h=>[keys(h),text(h)])", pins=["G2", "B", "C", "H"])
        self.assertEqual(track[0], ["C", "B", "G2", "H"])                   # available, rep to go, not in game now, owned
        self.assertNotIn("Available 3", track[1])                           # that is a filter of the collection
        self.assertEqual(none, [[], ""])                                    # nothing tracked, no strip

    def test_one_word_for_what_you_can_get(self):
        for name in ("sc_csr_bp.py", "sc_csr_next.py", "sc_csr_pages.py"):
            with open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), name), encoding="utf-8") as fh:
                self.assertNotRegex(fh.read(), r"Open Now|Open to You", name)

    def test_a_missing_one(self):
        html = self.js("return show({key:'B'})")
        t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", html))
        self.assertLess(t.index("Clear Out"), t.index("Raid the Base"))     # rep first, then the contract
        for s in ("4 Runs", "Until Junior", "400 Rep to Go", "Runs, Average 2", "In the Same Pool", "+200"):
            self.assertIn(s, t)
        self.assertNotIn("Your Rep Came From", t)

    def test_what_a_contract_paid(self):
        t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", self.js("return show({key:'C'})")))
        self.assertIn("aUEC 28,000", t)
        self.assertNotIn("aUEC", self.js("return show({key:'G1'})"))

    def test_an_owned_one_has_no_path(self):
        html = self.js("return show({key:'H'})")
        self.assertNotIn("How to Get It", html)
        self.assertIn("Unlocked, May 1", html)
        self.assertIn("Still Missing in Its Pool", html)
        self.assertEqual(self.js("return keys(bpDetail(Object.assign(BP,{key:'H'})))").count("H"), 2)     # ladder and set, not in the pool

    def test_no_contract_and_not_in_game(self):
        none, off = self.js("return [show({key:'H2'}),show({key:'G2'})]")
        self.assertIn("No Contract Gives This", none)
        self.assertIn("No Known Source", none)
        self.assertNotIn("No Known Contract", none)
        self.assertNotIn("data-next=", none)
        self.assertGreaterEqual(off.count("Not in Game Now"), 2)

    def test_the_tracked_strip_is_only_on_the_collection(self):
        # tracking one must not push its own page down
        one, all_ = self.js("BP.key='C';secBlueprints();const a=EL['#content'].innerHTML;BP.key=null;secBlueprints();return [a,EL['#content'].innerHTML]", pins=["C"])
        self.assertNotIn("s-rail", one)
        self.assertIn("s-rail", all_)

    def test_a_group_without_a_hit_shows_one_zero(self):
        t = self.js("BP.q='frost';return bpTabs().split('</button>').map(x=>[/s-nil/.test(x),text(x).trim()])")
        self.assertIn([True, "Armor 0"], [[a, b] for a, b in t])
        self.assertTrue(any(not a and b.endswith("0 of 1") for a, b in t))
        self.assertFalse(any("of 0" in b for _, b in t))

    def test_marking_says_what_to_click(self):
        on, off = self.js("return [text(show({had:new Set()})),text(show({}))]")
        self.assertIn("Click What You Have Unlocked", on)
        self.assertNotIn("Collection", on)
        self.assertNotIn("Click What You Have Unlocked", off)

    def test_the_same_contract_stands_once_with_both_systems(self):
        got = self.js("return bpWays(bpRow('G1')).map(c=>[c.t,c.sys,c.gap])")
        self.assertEqual(got, [["Raid the Base", ["Pyro", "Stanton"], 400]])

    def test_every_standing_shows(self):
        t = self.js("return text(show({key:'K2'}))")
        self.assertIn("Junior , Acme", t)
        self.assertIn("Member , Guild", t)

    def test_one_word_for_each_state_and_green_only_for_yours(self):
        # "Available" alone was read as ready to craft
        got = self.js("return ['H','C','B','H2','G2','S'].map(k=>bpStatus(bpRow(k)))")
        self.assertEqual(got, [["s-ok", "Unlocked"], ["s-key", "Contract Available"], ["", "400 Rep to Go"], ["", "No Known Source"], ["", "Not in Game Now"], ["s-ok", "Unlocked"]])
        for js in (sc_csr_bp.BP_JS, sc_csr_pages.PAGES_JS):
            self.assertNotRegex(js, r"Owned['<`]|I Have It")

    def test_from_the_start(self):
        t = self.js("return text(show({key:'S'}))")
        self.assertIn("Unlocked From the Start", t)
        self.assertNotIn("Mark Unlocked", t)


class Markup(unittest.TestCase):
    def test_styles_keep_to_their_own_classes(self):
        css = re.sub(r"/\*.*?\*/", "", sc_csr_bp.BP_CSS, flags=re.S)
        for sel in re.findall(r"(?:^|\})\s*([^{}@]+)\{", css):
            for one in re.split(r",(?![^(]*\))", sel):
                self.assertRegex(one.strip(), r"^\.s-", one)

    def test_no_colors_of_its_own(self):
        self.assertEqual(re.findall(r"#[0-9a-fA-F]{3,6}\b", sc_csr_bp.BP_CSS), [])

    def test_it_is_in_the_page_and_the_exe(self):
        self.assertIn("/*__STEEL_JS__*/", sc_stats.HTML_TEMPLATE)
        with open(os.path.join(os.path.dirname(sc_csr_bp.__file__), "csr.spec"), encoding="utf-8") as fh:
            self.assertIn('"sc_csr_bp"', fh.read())

    def test_wording(self):
        js = re.sub(r"//.*", "", sc_csr_bp.BP_JS).lower()
        for word in ("guaranteed", "at least", "at most"):
            self.assertNotIn(word, js)


if __name__ == "__main__":
    unittest.main()
