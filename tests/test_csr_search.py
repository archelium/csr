"""The search over everything: what it finds for a word, how it stays still while lists load, and what the page does with it."""
import gzip
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import sc_csr_search as S  # noqa: E402

NODE = shutil.which("node")
with gzip.open(os.path.join(ROOT, "tests", "fixtures", "search_index.json.gz"), "rt", encoding="utf-8") as fh:
    #: [[group, name, text, hidden words, one of your own, with a site plan]]: the names of the game in 5.0, your own things are made up
    NAMES = json.load(fh)


def node(code, data=None):
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "t.js")
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(code)
        r = subprocess.run([NODE, p], input=json.dumps(data), capture_output=True, text=True, encoding="utf-8", timeout=60)
    if r.returncode:
        raise AssertionError(r.stderr[-1500:])
    return json.loads(r.stdout)


MODEL = S.SEARCH_MODEL_JS + """
const E=JSON.parse(require('fs').readFileSync(0,'utf8')), L=(E||[]).map((e,i)=>fsEntry({g:e[0],n:e[1],s:e[2],k:e[3],mine:e[4],plan:e[5],id:i}));
const short=F=>[F.best?F.best.e.g+': '+F.best.e.n:null,Object.fromEntries(F.G.map(g=>[g.g,g.n])),F.typo,F.G.map(g=>g.g)];
const say=v=>process.stdout.write(JSON.stringify(v));
"""


@unittest.skipUnless(NODE, "needs node")
class Finds(unittest.TestCase):
    #: word, what stands on top, hits by group. The table of SEARCH.md
    EXAMPLES = [
        ("gladius", "Your Ships: Gladius", {"Your Ships": 1, "Loadouts": 1, "Catalog": 1}),
        ("lorville", "Places: Lorville", {"Places": 1}),
        ("karna", "Catalog: Karna Rifle", {"Catalog": 2, "Blueprints": 7}),
        ("site plan", "Pages and Settings: Places With Site Plan", {"Pages and Settings": 1, "Places": 1595}),
        ("quantum", "Pages and Settings: Quantum Drives", {"Pages and Settings": 2, "Contracts": 3, "Blueprints": 57, "Catalog": 57}),
        ("sound", "Pages and Settings: Sounds", {"Pages and Settings": 1}),
        ("goring", "Places: Liberated Fort Goring", {"Places": 1}),
        ("hold", "Catalog: Holdstrong", {"Catalog": 9, "Blueprints": 2, "Pages and Settings": 1, "Factions": 1, "Contracts": 28, "Places": 19}),
        ("fr-76", "Blueprints: FR-76", {"Blueprints": 1, "Catalog": 1}),
        ("fr76", "Blueprints: FR-76", {"Blueprints": 1, "Catalog": 1}),
        ("lorvile", "Places: Lorville", {"Places": 1}),
        ("foxwell", "Factions: Foxwell Enforcement", {"Factions": 2, "Contracts": 63}),
        ("downloads", "Pages and Settings: Downloads", {"Pages and Settings": 1, "Contracts": 1}),
        ("levski", "Places: Levski", {"Places": 1, "Blueprints": 5}),
        ("tablet", "Pages and Settings: Connect a Tablet", {"Pages and Settings": 2}),
        ("backup", "Pages and Settings: Backup and Import", {"Pages and Settings": 1, "Contracts": 3}),
        ("fort", "Your Ships: Fortune", {"Your Ships": 1, "Catalog": 10, "Blueprints": 3, "Places": 21, "Contracts": 2}),
        ("zzzz", None, {}),
        ("hurston", "Places: Hurston", None),
        ("microtech", "Places: microTech", None),
        ("daymar", "Places: Daymar", None),
        ("pyro", "Places: Pyro", None),
        ("nyx i", "Places: Nyx I", None),
        ("kanra", "Catalog: Karna Rifle", None),
        ("galdius", "Your Ships: Gladius", None),
        ("levksi", "Places: Levski", None),
        ("sarbe", "Catalog: Sabre", None),
    ]

    @classmethod
    def setUpClass(cls):
        cls.got = dict(zip([w for w, *_ in cls.EXAMPLES], node(MODEL + "say(%s.map(w=>short(fsFind(L,w))));" % json.dumps([w for w, *_ in cls.EXAMPLES]), NAMES))) if NODE else {}

    def test_the_examples(self):
        for word, best, groups in self.EXAMPLES:
            with self.subTest(word):
                self.assertEqual(self.got[word][0], best)
                if groups is not None:
                    self.assertEqual(self.got[word][1], groups)

    def test_only_a_slip_is_called_one(self):
        self.assertEqual([w for w in self.got if self.got[w][2]], ["lorvile", "kanra", "galdius", "levksi", "sarbe"])

    def test_capitals_quotes_and_dashes_do_not_count(self):
        self.assertEqual(node(S.SEARCH_MODEL_JS + "process.stdout.write(JSON.stringify(['FR-76','fr 76','Karna \\u201cValor\\u201d Rifle','What\\u2019s Next',' Caf\\u00e9 ',null].map(fsNorm)))"),
                         ["fr 76", "fr 76", "karna valor rifle", "whats next", "cafe", ""])

    def test_looks_are_one_row(self):
        got = node(MODEL + "const F=fsFind(L,'karna'),g=F.G.find(g=>g.g==='Blueprints'); say(g.R.map(r=>[r.e.n,r.more]));", NAMES)
        self.assertEqual(got, [["Karna Rifle", 5], ["Karna Rifle Battery (35 cap)", 0]])

    def test_a_look_of_its_own_name(self):
        """a paint or a look opens itself, unless its thing was found too"""
        rows = "[{g:'Catalog',n:'Karna Rifle',id:'a',f:'a'},{g:'Catalog',n:'Karna \"Fate\" Rifle',id:'b',f:'a',look:'a'},{g:'Catalog',n:'Karna \"Valor\" Rifle',id:'c',f:'a',look:'a'}].map(fsEntry)"
        got = node(S.SEARCH_MODEL_JS + f"const R={rows},f=w=>{{ const F=fsFind(R,w); return F.G.map(g=>[g.n,g.R.map(r=>[r.e.id,r.more])]); }}; process.stdout.write(JSON.stringify([f('karna'),f('fate')]));")
        self.assertEqual(got, [[[1, [["a", 2]]]], [[1, [["b", 0]]]]])

    def test_a_name_of_before(self):
        got = node(S.SEARCH_MODEL_JS + "const R=[{g:'Catalog',n:'MPUV',id:'m',old:['MPUV Cargo','MPUV Personnel']},{g:'Places',n:'Cargo Center MPUV Bay',id:'p'}].map(fsEntry); process.stdout.write(JSON.stringify(['mpuv cargo','MPUV-Personnel'].map(w=>fsFind(R,w).best.e.id)));")
        self.assertEqual(got, ["m", "m"])

    def test_a_slip(self):
        got = node(S.SEARCH_MODEL_JS + "process.stdout.write(JSON.stringify([['kanra','karna',1],['sarbe','sabre',1],['abcd','badc',1],['abcd','badc',2],['lorvile','lorville',1],['fort','port',1],['fort','part',1]].map(a=>fsNear(...a))))")
        self.assertEqual(got, [True, True, False, True, True, True, False])

    def test_a_slip_means_the_whole_name_first(self):
        got = node(S.SEARCH_MODEL_JS + "const R=[{g:'Blueprints',n:'Strata Legs Levski Edition',id:'b',mine:1},{g:'Places',n:'Levski',id:'p'}].map(fsEntry); process.stdout.write(JSON.stringify(fsFind(R,'levksi').best.e.id));")
        self.assertEqual(got, "p")

    def test_nothing_is_guessed_before_every_list_is_there(self):
        got = node(MODEL + "const some=L.filter(o=>o.g!=='Places'); say([fsFind(some,'lorvile',true).n,fsFind(some,'gladius',true).n]);", NAMES)
        self.assertEqual(got, [0, 3])


@unittest.skipUnless(NODE, "needs node")
class Still(unittest.TestCase):
    """What is on the screen stays while the rest joins"""

    def test_the_chosen_row_and_the_order_stay(self):
        got = node(MODEL + "const some=L.filter(o=>!['Places','Catalog'].includes(o.g)), A=fsFind(some,'fort',true), B=fsFind(L,'fort'), K=fsKeep(B,A); say([short(A),short(B),short(K)]);", NAMES)
        first, plain, kept = got
        self.assertEqual(kept[0], first[0])
        self.assertEqual(kept[3][:len(first[3])], first[3])                 # new ones go below
        self.assertEqual(sorted(kept[3]), sorted(plain[3]))
        self.assertEqual(kept[1], plain[1])

    def test_nothing_there_before_nothing_to_keep(self):
        got = node(MODEL + "const A=fsFind(L.filter(o=>o.g!=='Places'),'lorville',true), B=fsKeep(fsFind(L,'lorville'),A); say([A.n,short(B)[0]]);", NAMES)
        self.assertEqual(got, [0, "Places: Lorville"])


@unittest.skipUnless(NODE, "needs node")
class Ahead(unittest.TestCase):
    def test_only_while_the_page_rests_and_the_game_is_closed(self):
        """hurston typed at once had armor on top, the places came later, 2026-12-30"""
        ok = "{served:true,hidden:false,on:false,game:false,now:9000,touched:5000}"
        got = node(S.SEARCH_MODEL_JS + f"const ok={ok}; process.stdout.write(JSON.stringify([{{}},{{served:false}},{{hidden:true}},{{on:true}},{{game:true}},{{game:null}},{{game:undefined}},{{touched:5001}}].map(o=>fsMay({{...ok,...o}}))));")
        self.assertEqual(got, [True] + [False] * 7)


@unittest.skipUnless(NODE, "needs node")
class Marks(unittest.TestCase):
    ESC = "const esc=s=>s.replace(/&/g,'&amp;').replace(/</g,'&lt;').replace(/>/g,'&gt;');"

    def mark(self, *a):
        return node(S.SEARCH_MODEL_JS + self.ESC + "process.stdout.write(JSON.stringify(%s.map(a=>fsMark(a[0],a[1],esc))));" % json.dumps(a))

    def test_the_words_at_their_start(self):
        self.assertEqual(self.mark(["Liberated Fort Goring", "fort goring"], ["Comfort Fort", "fort"], ["FR-76", "fr 76"], ["Karna", ""], ["Fortfort", "fort for"]),
                         ["Liberated <em>Fort</em> <em>Goring</em>", "Comfort <em>Fort</em>", "<em>FR</em>-<em>76</em>", "Karna", "<em>Fort</em>fort"])

    def test_a_name_from_a_code_stays_text(self):
        got = self.mark(["<img src=x onerror=alert(1)>", "img"], ["a<b>&c", "b"])
        for h in got:
            self.assertNotRegex(re.sub(r"</?em>", "", h), r"[<>]")


class Page(unittest.TestCase):
    """What the page itself does"""

    @unittest.skipUnless(NODE, "needs node")
    def test_the_whole_page_is_one_script(self):
        """no name twice, nothing cut off: every part of the page together"""
        import sc_stats
        src = sc_stats.build_html({}) if hasattr(sc_stats, "build_html") else sc_stats.HTML_TEMPLATE
        with open(os.path.join(ROOT, "sc_stats.py"), encoding="utf-8") as fh:
            line = next(x for x in fh if '.replace("/*__STEEL_JS__*/"' in x)
        parts = eval(line.strip()[len('.replace("/*__STEEL_JS__*/", '):].rstrip().rstrip(")") + ")" * 1, vars(sc_stats))       # noqa: S307, our own line
        self.assertIn("function fsOpen", parts)
        with tempfile.TemporaryDirectory() as d:
            p = os.path.join(d, "p.js")
            with open(p, "w", encoding="utf-8") as fh:
                fh.write(parts)
            r = subprocess.run([NODE, "--check", p], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr[:900])

    def test_every_page_and_tab_can_be_found(self):
        import sc_csr_steel
        nav = [k for k in re.findall(r"'([a-z]+)'", re.search(r"const NAV=(.*?);\n", sc_csr_steel.STEEL_JS)[1] + re.search(r"const NAV_FOLD=(.*?);\n", sc_csr_steel.STEEL_JS)[1]) if k not in ("career", "pc")] + ["legacy"]
        self.assertEqual(len(nav), 18)
        words = re.search(r"const FS_PAGE=\{(.*?)\};", S.SEARCH_JS)[1]
        for k in nav:
            self.assertRegex(words, r"\b%s:'" % k)
        with open(os.path.join(ROOT, "sc_stats.py"), encoding="utf-8") as fh:
            tabs = re.findall(r'data-set="(\w+)"', fh.read())
        self.assertTrue(tabs)
        for k in tabs + ["sounds"]:
            self.assertRegex(re.search(r"const FS_SET=\{(.*?)\};", S.SEARCH_JS)[1], r"\b%s:'" % k)

    def test_nothing_is_sent_anywhere(self):
        """what you typed and opened stays in this browser"""
        self.assertNotIn("fetch(", S.SEARCH_JS)
        self.assertIn("localStorage.setItem(FS_KEY", S.SEARCH_JS)

    def test_no_color_of_its_own(self):
        self.assertNotRegex(S.SEARCH_CSS, r"#[0-9a-f]{3,8}\b|rgba?\(")


if __name__ == "__main__":
    unittest.main()
