"""The edition a loadout is for: its two functions, run in Node on the real specs."""
import json
import os
import shutil
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tests")]
import sc_csr_editions  # noqa: E402
import sc_csr_items  # noqa: E402
import sc_loadcode  # noqa: E402
import sc_specs  # noqa: E402
import test_csr_loadouts as T  # noqa: E402

HERE = "" if "loEdition" in getattr(T.sc_csr_loadouts, "script", str)() else sc_csr_editions.EDITIONS_MODEL_JS
GUN = "hardpoint_gun_nose/hardpoint_class_2"


def node(js):
    """Function declarations inside a function are fine, so the file can come with the test's own code."""
    return T.node(HERE.replace("if(typeof module", "if(0&&typeof module") + js)


@unittest.skipUnless(shutil.which("node"), "needs node")
class Editions(unittest.TestCase):
    def test_the_list(self):
        got = node("return [loEditions(D,ship('drak_golem')),loEditions(D,ship('drak_golem_teach')).filter(e=>e.on),loEditions(D,ship('drak_golem_ox')),loEditions(D,me()),loEditions({...D,eds:{},edOf:{}},ship('drak_golem'))]")
        self.assertEqual([(e["n"], e["from"], e["on"]) for e in got[0]], [("Standard", "", True), ("Alliance", "People's Alliance", False), ("Teach's Special", "Teach's Ship Shop", False), ("Wikelo Work Special", "Wikelo", False)])
        self.assertEqual([e["c"] for e in got[1]], ["drak_golem_teach"])
        self.assertEqual(got[2:], [[], [], []])

    def test_picks_stay_where_they_fit(self):
        got = node(f"""const L={{...ship('aegs_gladius',{{'{GUN}':{{c:'behr_lasercannon_s3',craft:{{q:900}}}},hardpoint_nowhere:{{c:'behr_lasercannon_s3'}}}}),id:'x',name:'Mine'}}, N=loEdition(D,L,'aegs_gladius_valiant',null);
          return [N.of,N.id,N.name,N.items,loSlots(D,N).some(s=>s.bad)];""")
        self.assertEqual(got, ["aegs_gladius_valiant", "x", "Mine", {GUN: {"c": "behr_lasercannon_s3", "craft": {"q": 900}}}, False])

    def test_what_is_stock_there_is_no_pick(self):
        self.assertEqual(node("""const bad=[]; let n=0; for(const b in D.eds) for(const [c] of D.eds[b].slice(1)){ const A=new Map(loSlots(D,ship(b)).map(s=>[s.id,s])), I={};
            for(const s of loSlots(D,ship(c))){ const a=A.get(s.id); if(a&&!a.shut&&!s.shut&&!s.opts&&s.stock&&a.stock!==s.stock&&s.ids.length===1&&s.kind!=='missile'){ I[s.id]={c:s.stock}; n++; } }
            if(Object.keys(loEdition(D,ship(b,I),c,null).items).length) bad.push(c); } return [n>150,bad];"""), [True, []])

    def test_the_loadout_it_gets_is_never_changed(self):
        self.assertEqual(node("""const deep=o=>{ Object.values(o).forEach(v=>v&&typeof v==='object'&&deep(v)); return Object.freeze(o); }, bad=[];
          for(const b in D.eds) for(const [c] of D.eds[b]){ const I={}; for(const s of loSlots(D,ship(b))) if(!s.shut) I[s.id]={c:''}; const L=deep({...ship(b,I),look:{paint:'P'}}), was=JSON.stringify(L);
            for(const t of [null,[],['P']]){ const N=loEdition(D,L,c,t); if(N===L||N.items===L.items||JSON.stringify(L)!==was||N.of!==c) bad.push(c); for(const k in N.items) if(N.items[k]===L.items[k]) bad.push([c,k]); } }
          const L=deep(ship('aegs_gladius',{x:{c:''}})), N=loEdition(D,L,'no_such_ship',null); if(N===L||N.of!=='aegs_gladius') bad.push('unknown'); return bad.slice(0,5);"""), [])

    def test_a_dropped_rack_takes_its_missiles_along(self):
        got = node("""const E={...D,ships:{...D.ships}}, R='hardpoint_missilerack_left_wing_outer', M=R+'/missile_01_attach', [n,m,x]=D.ships.aegs_gladius_valiant, put=(I,f)=>{ E.ships.aegs_gladius_valiant=[n,m,{...x,load:f(D.ships.aegs_gladius[2].load)}]; return Object.keys(loEdition(E,ship('aegs_gladius',I),'aegs_gladius_valiant',null).items); };
          const I={[R]:{c:'mrck_s03_behr_single_s03'},[M]:{c:''},[R+'x']:{c:''}}, one=D.racks.mrck_s03_behr_single_s03[0][0], J={[R]:{c:'mrck_s03_behr_single_s03'},[R+'/'+one]:{c:Object.keys(D.of).find(c=>/^misl_s03/.test(c)&&D.spec(c)&&!D.spec(c).t)}};
          return [put(J,l=>l).length,put(I,l=>l.map(p=>p[0]===R?[R,'mrck_s03_behr_single_s03',3,3]:p)),put(J,l=>l.map(p=>p[0]===R?[R,p[1],1,1]:p)),put(J,l=>l.filter(p=>!p[0].startsWith(R)))];""")
        self.assertEqual(got, [2, [], [], []])            # stays, stock there, too big, no such slot

    def test_modules_go_along(self):
        got = node("""const T='hardpoint_weapon_center', g=T+'/hardpoint_weapon_S3_left', L=ship('anvl_hornet_f7cm_mk2',{[T]:{c:'anvl_hornet_f7a_ball_turret'},[g]:{c:'klwe_laserrepeater_s3'}}), A=loEdition(D,L,'anvl_hornet_f7_mk2_collector_mod',null);
          const P='hardpoint_modular_room_left', B=ship('rsi_apollo_triage',{[P]:{c:'rsi_apollo_module_left_tier_2'}}), C=ship('rsi_apollo_triage',{[P]:{c:'rsi_apollo_module_left_tier_1'}}), W='rsi_apollo_triage_collector_stealth'; return [Object.keys(A.items),loSlots(D,A).some(s=>s.bad),loEdition(D,B,W,null).items,loEdition(D,C,W,null).items];""")
        self.assertEqual(got, [["hardpoint_weapon_center", "hardpoint_weapon_center/hardpoint_weapon_S3_left"], False, {}, {"hardpoint_modular_room_left": {"c": "rsi_apollo_module_left_tier_1"}}])

    def test_paint(self):
        got = node("const L={...ship('drak_corsair'),look:{paint:'Paint_A',other:1}}, f=t=>loEdition(D,L,'drak_corsair_pyam_exec',t).look; return [f(null),f(['Paint_A']),f([]),loEdition(D,ship('drak_corsair'),'drak_corsair_pyam_exec',[]).look===undefined];")
        self.assertEqual(got, [{"paint": "Paint_A", "other": 1}] * 2 + [{"other": 1}, True])

    def test_nothing_wrong_after_any_change(self):
        """every edition from every other one, with the first choice in every open slot"""
        self.assertEqual(node("""const bad=[]; let n=0; for(const b in D.eds) for(const [a] of D.eds[b]){ const I={}; for(const s of loSlots(D,ship(a))) if(!s.shut&&s.kind!=='missile'){ const r=loChoices(D,s).find(r=>r.c!==s.stock); if(r) s.ids.forEach(i=>{ I[i]={c:r.c}; }); }
            for(const [c] of D.eds[b]){ n++; const N=loEdition(D,ship(a,I),c,null), S=loSlots(D,N), ids=new Set(S.flatMap(s=>s.ids)); if(S.some(s=>s.bad)||Object.keys(N.items).some(k=>!ids.has(k))) bad.push([a,c]); } } return [n>200,bad.slice(0,5)];"""), [True, []])


class Data(unittest.TestCase):
    def test_both_fields_are_always_there(self):
        for d in ({"specs": [], "of": {}, "ships": {}}, {"specs": [], "of": {}, "ships": {"a_b": {"load": []}}, "editions": {"a_b": [["a_b", "Standard", ""], ["a_b_teach", "T", ""]]}}):
            s = sc_specs.Specs(lambda: "")
            s._d = d
            p = sc_csr_items.payload({"a_b": ("B", "A")}, s)
            self.assertEqual((p["eds"], p["edOf"]), ({}, {}))            # an edition this version lacks is left out

    def test_a_code_keeps_the_edition(self):
        specs = sc_csr_items.SPECS.d
        for c in [e[0] for L in specs["editions"].values() for e in L]:
            self.assertEqual(sc_loadcode.read(sc_loadcode.write({"kind": "ship", "of": c, "name": "x", "items": {}}), specs)[0]["of"], c)


if __name__ == "__main__":
    unittest.main()
