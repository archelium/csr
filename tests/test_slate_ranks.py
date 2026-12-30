"""Kestrel while ranks are read off mobiGlas: what it shows and when it goes."""
import json
import os
import shutil
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_slate  # noqa: E402
import sc_slate_ranks  # noqa: E402

NODE = shutil.which("node")


@unittest.skipUnless(NODE, "needs node")
class View(unittest.TestCase):
    def js(self, body):
        r = subprocess.run([NODE, "-"], input=sc_slate_ranks.RANKS_MODEL_JS + "console.log(JSON.stringify((()=>{" + body + "})()))", capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr[-600:])
        return json.loads(r.stdout)

    def test_progress_and_what_is_missing(self):
        v = self.js("return ranksView({state:'page',n:15,of:18,here:{name:'Red Wind',have:'Standing',miss:'Hauling'},half:[{name:'Red Wind'},{name:'Foxwell'}],left:['Rayari','Vaughn']},0,0)")
        self.assertEqual(v, {"n": 15, "of": 18, "st": "READING", "w": False, "box": {"name": "RED WIND", "big": "SCROLL DOWN", "small": "HAULING IS MISSING", "or": "", "c": "", "key": ""}, "half": ["FOXWELL"], "seen": [], "left": ["RAYARI", "VAUGHN"], "all": False})

    def test_a_sign_for_every_page(self):
        got = self.js("""const r=(now,help,x)=>{ const v=ranksView({state:'page',n:2,of:3,half:[],left:[],seen:['Shubin'],now,help,...x},0,0).box; return v&&[v.name,v.big,v.small,v.or,v.c,v.key]; }, C={name:'Covalex',ok:false}, h=(why,failed)=>({busy:false,why,failed:failed||''});
          return [r(C),r({name:'Covalex',ok:true}),r(null),r(C,h('bars')),r(C,h('scroll')),r(C,{busy:true}),r(C,h('ranks','none')),r(C,h('bars','unsure')),r(null,h('faction')),r(C,null,{n:3}),r({name:'Covalex',ok:true},null,{n:3})]""")
        self.assertEqual(got, [["COVALEX", "KEEP OPEN", "", "", "h", ""], ["COVALEX", "READ, NEXT ONE", "", "", "g", ""], None, ["COVALEX", "KEEP OPEN", "BARS NOT SEEN", "", "h", "on"],
                               ["COVALEX", "KEEP OPEN", "SCROLL TO THE BARS", "", "h", "on"], ["COVALEX", "READING, KEEP OPEN", "", "", "h", "busy"],
                               ["COVALEX", "NOT READ", "RANKS NOT SEEN", "OR TYPE THE REP IN CSR", "", "on"], ["COVALEX", "NOT SURE", "TYPE THE REP IN CSR", "", "", "on"],
                               ["", "NO FACTION SEEN", "OPEN ONE IN REP", "", "h", "on"], ["COVALEX", "KEEP OPEN", "", "", "h", ""], ["", "ALL READ", "", "", "h", ""]])

    def test_the_key_asks_csr_and_nothing_else(self):
        self.assertEqual(sc_slate_ranks.RANKS_JS.count("fetch("), 1)
        self.assertIn("fetch(api('/api/telemetry/rep')", sc_slate_ranks.RANKS_JS)
        self.assertIn("#k2rk .k button{width:100%;height:60px", sc_slate_ranks.RANKS_CSS)

    def test_only_while_mobiglas_is_up(self):
        got = self.js("const r=s=>({state:s,n:2,of:2,half:[],left:[]}); return [ranksView(null,0,0),ranksView(r('away'),9000,0),ranksView(r('away'),5000,0).st,ranksView(r('glas'),9e9,0).st,ranksView(r('page'),9e9,0).all]")
        self.assertEqual(got, [None, None, "GAME NOT IN FRONT", "OPEN REP", True])

    def test_it_is_in_the_page_under_the_warnings(self):
        page = sc_slate.slate_html()
        self.assertIn("k2rk", page)
        self.assertIn("ranksTick(p&&p.ranks)", page)
        self.assertIn("z-index:47", sc_slate_ranks.RANKS_CSS)


if __name__ == "__main__":
    unittest.main()
