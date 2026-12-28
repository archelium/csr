"""What places offer: the list from the game's files, on CSR's Places and in Kestrel's list."""
import json
import os
import shutil
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_csr_data  # noqa: E402
import sc_csr_placedata  # noqa: E402
import sc_services  # noqa: E402
import sc_slate_nav  # noqa: E402

NODE = shutil.which("node")
ALL = [(s, b, n, c) for s, bodies in sc_services.SERVICES.items() for b, rows in bodies.items() for n, c in rows.items()]


class Data(unittest.TestCase):
    def test_every_one_is_a_place_of_the_list(self):
        known = {(p["sys"], p["body"] or "", p["name"]) for p in sc_csr_data.catalog().rows}
        self.assertGreater(len(ALL), 200)
        self.assertEqual([x[:3] for x in ALL if x[:3] not in known], [])
        self.assertEqual({k for x in ALL for k in x[3]} - set("fHmrtgpwave"), set())

    def test_some_that_are_known(self):
        by = {(s, n): c for s, _b, n, c in ALL}
        self.assertIn("H", by["stanton", "New Babbage"])
        self.assertIn("r", by["nyx", "Stanton Gateway"])
        self.assertNotIn("r", by["nyx", "Levski"])      # not in the game's files. Out until someone saw it in the game

    def test_the_page_gets_them(self):
        d = sc_csr_placedata.places(sc_csr_data.catalog())
        self.assertEqual(len(d["v"]), len(ALL))
        i = next(i for i, p in enumerate(d["p"]) if p[0] == "New Babbage")
        self.assertIn("H", d["v"][i])


@unittest.skipUnless(NODE, "node not installed")
class List(unittest.TestCase):
    def run_js(self, body):
        import sc_slate
        html = sc_slate.slate_html()
        i = html.index("const STARMAP=")
        js = html[i:html.index("\n", i)] + """
const lName=n=>{const m=/^([A-Z]{3}\\d?)[- ]L([1-5])\\b/.exec(n||'');return m?m[1]+'-L'+m[2]:null},gm=(a,b)=>Math.hypot(a[3]-b[3],a[4]-b[4]);
const ent=(s,n)=>(STARMAP[s]||[]).find(r=>r[0]===n);let HERE={sys:'nyx',name:'Nyx I'},MISSIONS=[];function hereRow(){return ent(HERE.sys,HERE.name)}
""" + sc_slate_nav.NAV_JS + "\nconsole.log(JSON.stringify((()=>{" + body + "})()))"
        r = subprocess.run([NODE, "-"], input=js, capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr[-800:])
        return json.loads(r.stdout)

    def test_jumps_by_distance(self):
        self.assertEqual(self.run_js("return nvServices('r',[]).map(r=>r.n)"), ["Stanton Gateway", "Pyro Gateway"])
        d = self.run_js("return nvServices('f',[]).map(r=>r.d)")
        self.assertEqual(d, sorted(d))

    def test_a_hospital_is_medical(self):
        self.assertIn("Levski", self.run_js("return nvServices('m',[]).map(r=>r.n)"))

    def test_places_on_the_ground_come_first(self):
        got = self.run_js("HERE={sys:'stanton',name:'microTech'};return nvServices('f',[['Shubin Mill GYR-728',1],['Calhoun Pass Emergency Shelter',12],['Clear View Emergency Shelter',40],['Nuiqsut Emergency Shelter',50]])")
        self.assertEqual([r["n"] for r in got[:2]], ["Calhoun Pass Emergency Shelter", "Clear View Emergency Shelter"])
        self.assertNotIn("km", got[2])

    def test_an_unknown_position_is_not_an_empty_system(self):
        import sc_slate_main
        fn = next(l for l in sc_slate_main.MAIN_JS.splitlines() if l.startswith("function svList("))
        js = ("const S={svc:'f',nopos:1},PL={near:[]},MODEL={flight:{}},nvDrive=()=>null,esc=x=>x,shortN=x=>x;" + fn
              + ";hereRow=()=>AT;return svList(4)")
        self.assertIn("Position unknown", self.run_js(js.replace("AT", "null")))
        self.assertIn("Stanton Gateway", self.run_js(js.replace("AT", "ent('nyx','Nyx I')")))

    def test_every_station_in_space_is_found_on_kestrels_map(self):
        miss = self.run_js("""const out=[];for(const s in SVCS){HERE={sys:s,name:STARMAP[s].find(r=>r[1]==='planet')[0]};const got=new Set(nvServices('f',[]).map(r=>r.n));
 for(const n of """ + json.dumps({s: [n for n, c in b.get("", {}).items() if "f" in c] for s, b in sc_services.SERVICES.items()}) + """[s])if(!got.has(n)&&!got.has(lName(n)))out.push(s+' '+n)}return out""")
        self.assertEqual(miss, [])


if __name__ == "__main__":
    unittest.main()
