"""The Loadouts page: its own rules, run in Node on the real specs."""
import json
import os
import shutil
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT]
import sc_csr_items  # noqa: E402
import sc_csr_loadouts  # noqa: E402

NODE = shutil.which("node")
SETUP = """
const D=JSON.parse(require('fs').readFileSync(0,'utf8')); D.by={}; D.list=[];
for(const [c,n,m,cl,g,i,sk] of D.rows){ const r={c,n,m,cl,g,x:D.specs[i],sk,k:itKind(D.specs[i])}; if(!r.x.own) D.list.push(r); D.by[c]=r; sk.forEach(s=>{ D.by[s[0]]=r; }); }
for(const c in D.of) if(!D.by[c]&&D.of[c][1]) D.by[c]={c,n:D.of[c][1],x:D.specs[D.of[c][0]],sk:[],k:itKind(D.specs[D.of[c][0]])};
D.spec=c=>D.of[c]?D.specs[D.of[c][0]]:D.by[c]&&D.by[c].x;
const ship=(of,items={})=>({kind:'ship',of,items}), me=(items={})=>({kind:'person',of:'',items:Object.fromEntries(Object.entries(items).map(([k,c])=>[k,{c}]))}), slot=(L,id)=>loSlots(D,L).find(s=>s.id===id), flat=L=>Object.fromEntries(loSums(D,L).flatMap(([t,R])=>R.map(r=>[r[0],r[1]])));
"""
P = json.dumps(sc_csr_items.payload({c: (c, "") for c in sc_csr_items.SPECS.d["ships"]}))
RACK = "hardpoint_missilerack_left_wing_outer"
NOSE = "hardpoint_gun_nose/hardpoint_class_2"


def node(js):
    r = subprocess.run([NODE, "-e", sc_csr_items.ITEMS_MODEL_JS + sc_csr_loadouts.LOADOUTS_MODEL_JS + SETUP + "process.stdout.write(JSON.stringify((()=>{" + js + "})()))"], input=P, capture_output=True, text=True, encoding="utf-8", timeout=60)
    if r.returncode:
        raise AssertionError(r.stderr[-1500:])
    return json.loads(r.stdout)


@unittest.skipUnless(NODE, "needs node")
class Ship(unittest.TestCase):
    def test_every_ship_adds_up_like_its_page(self):
        """Peak damage, shield, power, coolant of all ships, stock, against the Catalog's sums. No slot of a stock ship is wrong."""
        self.assertEqual(node("""const bad=[], num=v=>v==null?0:+String(v).replace(/,/g,'');
          for(const c in D.ships){ const L=ship(c), f=flat(L), g=Object.fromEntries(itShipFacts(D.ships[c][2],D.spec).flatMap(([t,R])=>R.map(r=>[r[0],r[1]])));
            for(const k of ['Peak Damage per Second','Shield','Power Made','Parts at Full Use','Coolant Made']) if(Math.abs(num(g[k])-Math.round(f[k]||0))>1) bad.push([c,k,g[k],f[k]]);
            for(const s of loSlots(D,L)) if(s.bad||s.cur!==s.stock) bad.push([c,s.id]); }
          return bad;"""), [])

    def test_everything_offered_fits_and_can_be_put_in(self):
        self.assertEqual(node("""const bad=[]; let n=0;
          for(const c in D.ships) for(const s of loSlots(D,ship(c))){ if(s.shut) continue; for(const r of loChoices(D,s).slice(0,3)){ n++; const L=loPut(D,ship(c),[s],r.c), q=slot(L,s.id); if(!q||q.cur!==r.c||q.bad) bad.push([c,s.id,r.c]); if(JSON.stringify(flat(L)).includes('null,null')) bad.push([c,'NaN']); } }
          return [n>3000,bad.slice(0,5)];"""), [True, []])

    def test_a_gun_changes_the_damage(self):
        a, b, back = node(f"""const s=slot(ship('aegs_gladius'),'{NOSE}'), L=loPut(D,ship('aegs_gladius'),[s],'klwe_laserrepeater_s3'); return [flat(ship('aegs_gladius'))['Peak Damage per Second'],flat(L)['Peak Damage per Second'],loPut(D,L,[slot(L,s.id)],s.stock).items];""")
        self.assertNotEqual(a, b)
        self.assertEqual(back, {})            # back to stock leaves nothing behind

    def test_only_the_right_size_and_type(self):
        got = node(f"""const s=slot(ship('aegs_gladius'),'{NOSE}'), G=loChoices(D,s); return [[...new Set(G.map(r=>r.x.s))],G.some(r=>r.x.own||r.x.t),loFits(s,D.spec('klwe_laserrepeater_s2')),loFits({{...s,shut:true}},D.spec('klwe_laserrepeater_s3'))];""")
        self.assertEqual(got, [[3], False, False, False])

    def test_a_new_rack_brings_its_own_slots(self):
        got = node(f"""let L=ship('aegs_gladius'); const M=l=>loSlots(D,l).filter(s=>s.kind==='missile'&&s.ids[0].startsWith('{RACK}/')).map(s=>[s.ids.length,s.hi,s.cur]);
          const a=M(L), r=slot(L,'{RACK}'); L=loPut(D,L,loSlots(D,L).filter(s=>s.ids[0].startsWith('{RACK}/')),'misl_s02_cs_fski_tempest'); const b=M(L); L=loPut(D,L,[r],'mrck_s03_behr_single_s03'); const c=M(L), kept=Object.keys(L.items); L=loPut(D,L,[slot(L,'{RACK}')],''); return [a,b,c,kept,M(L)];""")
        self.assertEqual(got, [[[2, 2, "misl_s02_ir_fski_ignite"]], [[2, 2, "misl_s02_cs_fski_tempest"]], [[1, 3, ""]], [RACK], []])

    def test_rack_types_stay_apart(self):
        self.assertEqual(node("""const bad=[]; for(const c in D.ships) for(const s of loSlots(D,ship(c))) if(s.kind==='missile'&&!s.shut) for(const r of loChoices(D,s)) if(r.c!==s.stock&&!s.t.split('|').includes(r.x.t||'')) bad.push([c,s.id,r.c]); return bad.slice(0,5);"""), [])

    def test_slot_names(self):
        self.assertEqual(node("return ['hardpoint_shieldgenerator_frontleft','hardpoint_turret_backtopright/hardpoint_class_2','hardpoint_gun_left_wing','hardpoint_remoteturret_rear/turret_left','hardpoint_shield_generator_l','hardpoint_Generator02','hardpoint_quantumdrive'].map(loLabel);"),
                         ["Front Left", "Turret Back Top Right", "Left Wing", "Remote Turret Rear, Turret Left", "Left", "02", ""])

    def test_all_alike(self):
        self.assertEqual(node(f"const S=loSlots(D,ship('aegs_gladius')); return loAlike(S,S.find(s=>s.id==='{NOSE}')).length;"), 3)

    def test_unknown_part_is_said_and_not_counted(self):
        self.assertEqual(node(f"""const L=ship('aegs_gladius',{{'{NOSE}':{{c:'gone_gun_s3'}}}}), E=ship('aegs_gladius',{{'{NOSE}':{{c:''}}}}); return [slot(L,'{NOSE}').bad,flat(L)['Peak Damage per Second']===flat(E)['Peak Damage per Second']];"""), [True, True])

    def test_a_crafted_part_keeps_its_fields(self):
        self.assertEqual(node(f"""const c='klwe_laserrepeater_s3', L=ship('aegs_gladius',{{'{NOSE}':{{c,craft:{{q:900}}}}}}); return loPut(D,L,[slot(L,'{NOSE}')],c).items['{NOSE}'].craft;"""), {"q": 900})


@unittest.skipUnless(NODE, "needs node")
class Person(unittest.TestCase):
    def test_weapons_need_something_to_hang_on(self):
        self.assertEqual(node("""const s=L=>['p','s','a','backpack'].map(k=>!slot(L,k).shut); const core=w=>D.list.find(r=>r.k==='core'&&r.x.w===w&&r.x.hold).c, legs=D.list.find(r=>r.k==='legs'&&r.x.hold).c;
          return [s(me()),s(me({legs})),s(me({core:core('H')})),s(me({core:core('L')}))];"""), [[False] * 4, [False, False, True, False], [True, True, False, True], [True, False, False, True]])

    def test_backpack_fits_the_core(self):
        """The slot sizes and the game's own text say the same."""
        self.assertEqual(node("""const bad=[]; for(const w of 'LMH'){ const core=D.list.find(r=>r.k==='core'&&r.x.w===w&&r.x.hold).c, s=slot(me({core}),'backpack'); for(const r of D.list) if(r.k==='backpack'&&r.x.cores&&loFits(s,r.x)!==r.x.cores.includes(w)) bad.push([w,r.c]); } return bad;"""), [])

    def test_weapon_slots(self):
        got = node("""const core=D.list.find(r=>r.k==='core'&&r.x.w==='H'&&r.x.hold).c, legs=D.list.find(r=>r.k==='legs'&&r.x.hold).c, T=k=>[...new Set(loChoices(D,slot(me({core,legs}),k)).map(r=>r.x.t))].sort(); return [T('p'),T('s'),T('a')];""")
        self.assertEqual(got, [["Large", "Medium"], ["Gadget", "Medium"], ["Gadget", "Small"]])

    def test_best_first(self):
        self.assertEqual(node("""const core=D.list.find(r=>r.k==='core'&&r.x.w==='H'&&r.x.hold).c, bad=[]; for(const [L,k] of [[me({core}),'p'],[me({core}),'s'],[me({core}),'helmet'],[ship('aegs_gladius'),'hardpoint_gun_nose/hardpoint_class_2']]){ const s=slot(L,k), v=loChoices(D,s).map(r=>k==='helmet'?r.x.cut&&r.x.cut.p:itDps(r.x)).filter(Boolean); if(v.length<5||v.some((x,i)=>i&&x>v[i-1])) bad.push([k,v.slice(0,9)]); } return bad;"""), [])

    def test_attachments_match_the_weapon(self):
        self.assertEqual(node("""const core=D.list.find(r=>r.k==='core'&&r.x.w==='H'&&r.x.hold).c, bad=[]; let n=0; for(const r of D.list.filter(r=>r.k==='weapon'&&r.x.t==='Medium')){ const L=me({core,p:r.c}); for(const s of loSlots(D,L).filter(s=>s.kind==='attachment')){ if(s.bad) bad.push([r.c,s.id]); for(const a of loChoices(D,s)){ n++; if(!loFits(s,a.x)&&a.c!==s.stock) bad.push([r.c,a.c]); } } }
          const ball=slot(me({core,p:'behr_rifle_ballistic_01'}),'p/b'); return [n>1000,bad.slice(0,4),loChoices(D,ball).some(a=>a.x.ammo==='e')];"""), [True, [], False])

    def test_a_new_weapon_drops_the_old_ones_attachments(self):
        self.assertEqual(node("""const core=D.list.find(r=>r.k==='core'&&r.x.w==='H'&&r.x.hold).c; let L=me({core,p:'behr_rifle_ballistic_01'}); const o=slot(L,'p/o'); L=loPut(D,L,[o],loChoices(D,o)[0].c); const a=Object.keys(L.items).length; L=loPut(D,L,[slot(L,'p')],'klwe_rifle_energy_01'); return [a,Object.keys(L.items)];"""), [3, ["core", "p"]])

    def test_sums(self):
        got = node("""const core=D.list.find(r=>r.k==='core'&&r.x.w==='H'&&r.x.hold).c; return [flat(me()),flat(me({core,p:'behr_rifle_ballistic_01'})),D.spec(core).kg,D.spec('behr_rifle_ballistic_01').kg];""")
        self.assertEqual(got[0], {})
        self.assertEqual((got[1]["Armor"], got[1]["Weapons"]), (got[2], got[3]))
        self.assertGreater(got[1]["Core"], 10)


if __name__ == "__main__":
    unittest.main()
