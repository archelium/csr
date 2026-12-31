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
        self.assertEqual(v, {"n": 15, "of": 18, "st": "READING", "w": False, "box": {"name": "RED WIND", "big": "SCROLL DOWN", "small": "HAULING IS MISSING", "or": "", "c": "", "key": ""}, "half": ["FOXWELL"], "seen": [], "left": ["RAYARI", "VAUGHN"], "all": False, "save": None})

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

    def test_save_is_there_from_the_first_faction_on(self):
        got = self.js("""const r=(x,now)=>{ const v=ranksView({state:'page',on:true,n:20,of:20,new:20,save:true,half:[],left:[],now:{name:'Covalex',ok:true},...x},now||0,0); return v&&[v.box&&v.box.big,v.box&&v.box.small,v.save]; };
          return [r({}),r({state:'away'},9e9),r({n:1,new:1}),r({n:12,new:12,state:'away'},9e9),r({new:0}),r({new:0,state:'away'},9e9),r({save:false}),r({on:false,state:'off'}),r({half:[{name:'Red Wind'}]})[2]]""")
        whole = ["ALL READ", "NOT SAVED YET", {"t": "SAVE", "main": True}]
        self.assertEqual(got, [whole, whole, ["READ, NEXT ONE", "", {"t": "SAVE 1 FACTION", "main": False}], None, ["ALL READ", "", None], None,
                               ["ALL READ", "NOT SAVED YET", None], None, {"t": "SAVE 20 FACTIONS", "main": False}])

    def test_the_card_when_the_panel_is_gone(self):
        got = self.js("return [ranksCard(null,0),ranksCard({new:0},0),ranksCard({new:12,save:true},0),ranksCard({new:12,save:true},12),ranksCard({new:1,save:false},12)]")
        self.assertEqual(got, [None, None, {"t": "REP OF 12 FACTIONS NOT SAVED", "small": "", "save": True}, None, {"t": "REP OF 1 FACTION NOT SAVED", "small": "SAVE IT IN CSR", "save": False}])

    def test_after_a_key(self):
        got = self.js("""return [{ok:true,did:'saved',n:20,held:[]},{ok:true,did:'saved',n:0,held:[{name:'Bolt',needs:'Senior'}]},{ok:true,did:'undone',n:0,held:[]},{ok:false,error:'Not saved.'},{ok:false}].map(a=>{ const d=ranksDone(a,'save'); return [d.n,d.t,d.small,d.held,d.keys.map(k=>k.slice(0,2).join(':'))]; })""")
        self.assertEqual(got, [[20, "FACTIONS SAVED", "", [], ["UNDO:undo", "CLOSE:"]], [0, "FACTIONS SAVED", "1 NOT SAVED", [["BOLT NOT SAVED", "A CONTRACT NEEDS SENIOR"]], ["SAVE ANYWAY:anyway", "CLOSE:"]],
                               [None, "NOT SAVED", "REP IS AS BEFORE", [], ["SAVE AGAIN:save", "CLOSE:"]], [None, "NOT SAVED", "THE SETTINGS FILE COULD NOT BE WRITTEN", [], ["CLOSE:", "TRY AGAIN:save"]],
                               [None, "NOT SAVED", "CSR DOES NOT ANSWER", [], ["CLOSE:", "TRY AGAIN:save"]]])

    def test_a_row_that_cannot_be_stored_is_named(self):
        d = self.js("return ranksDone({ok:true,did:'saved',n:19,held:[],out:[{name:'Covalex',why:\"CSR can't save rep below 0.\"}]},'save')")
        self.assertEqual((d["n"], d["held"], [k[0] for k in d["keys"]]), (19, [["COVALEX NOT SAVED", "CSR CAN'T SAVE REP BELOW 0"]], ["UNDO", "CLOSE"]))

    def test_tapped_through(self):
        """the whole way on the tablet: all read, SAVE, UNDO, CLOSE, and the card once the panel is hidden"""
        code = """const EL={},SENT=[],esc=s=>String(s),api=u=>u; let answer={ok:true,did:'saved',n:20,held:[]};
          const document={getElementById:i=>EL[i]||null,createElement:()=>({setAttribute(){},addEventListener(n,f){this.tap=f;}}),body:{append(e){EL[e.id]=e;}}};
          const fetch=async(u,o)=>{ SENT.push([u,JSON.parse(o.body)]); return {json:async()=>answer}; };
          """ + sc_slate_ranks.RANKS_MODEL_JS + sc_slate_ranks.RANKS_JS + """
          const up=i=>EL[i]&&!EL[i].hidden?EL[i].innerHTML.replace(/<[^>]+>/g,' ').replace(/\\s+/g,' ').trim():null, tap=async(i,data)=>{ EL[i].tap({target:{closest:()=>({dataset:data})}}); await new Promise(r=>setTimeout(r,5)); };
          (async()=>{ const r={state:'away',on:true,n:20,of:20,new:20,save:true,half:[],left:[]}, out=[]; ranksTick(r); out.push(up('k2rk')); await tap('k2rk',{}); out.push(up('k2rk'),up('k2ru')); await tap('k2ru',{do:'save'}); ranksTick(null); out.push(up('k2rk'),up('k2ru'));
            answer={ok:true,did:'undone',n:0,held:[]}; await tap('k2rk',{do:'undo'}); ranksTick(null); out.push(up('k2rk')); await tap('k2rk',{}); ranksTick(null); out.push(up('k2rk')); ranksTick({...r,on:false}); out.push(up('k2ru')); await tap('k2ru',{put:''}); out.push(up('k2ru')); ranksTick({...r,state:'page'}); await tap('k2rk',{do:'save'}); ranksTick({...r,state:'page'}); out.push(up('k2rk')); ranksTick({...r,on:false}); ranksTick({...r,state:'page',n:3,new:3}); out.push(up('k2rk')); console.log(JSON.stringify([out,SENT])); })();"""
        r = subprocess.run([NODE, "-"], input=code, capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr[-900:])
        out, sent = json.loads(r.stdout)
        self.assertEqual(out, ["REP HIDE 20 OF 20 ALL READ NOT SAVED YET SAVE", None, "REP OF 20 FACTIONS NOT SAVED SAVE ×", "REP 20 FACTIONS SAVED UNDO CLOSE", None,
                               "REP NOT SAVED REP IS AS BEFORE SAVE AGAIN CLOSE", None, "REP OF 20 FACTIONS NOT SAVED SAVE ×", None,
                               "REP NOT SAVED REP IS AS BEFORE SAVE AGAIN CLOSE",       # an answer from before the key takes nothing away
                               "REP READING HIDE 3 OF 20 SAVE 3 FACTIONS"])             # a new reading replaces the old result
        self.assertEqual(sent, [["/api/telemetry/rep", {"do": "save"}], ["/api/telemetry/rep", {"do": "undo"}], ["/api/telemetry/rep", {"do": "save"}]])

    def test_it_is_in_the_page_under_the_warnings(self):
        page = sc_slate.slate_html()
        self.assertIn("k2rk", page)
        self.assertIn("ranksTick(p&&p.ranks)", page)
        self.assertIn("z-index:47", sc_slate_ranks.RANKS_CSS)


if __name__ == "__main__":
    unittest.main()
