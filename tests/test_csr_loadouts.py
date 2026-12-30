"""The Loadouts page: its own rules, run in Node on the real specs."""
import html.parser
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT]
import sc_csr_editions  # noqa: E402
import sc_csr_filters  # noqa: E402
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
    code = sc_csr_items.ITEMS_MODEL_JS + sc_csr_filters.FILTERS_MODEL_JS + sc_csr_loadouts.LOADOUTS_MODEL_JS + sc_csr_editions.EDITIONS_MODEL_JS + SETUP + "process.stdout.write(JSON.stringify((()=>{" + js + "})()))"
    with tempfile.TemporaryDirectory() as d:            # too long for a command line
        p = os.path.join(d, "m.js")
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(code)
        r = subprocess.run([NODE, p], input=P, capture_output=True, text=True, encoding="utf-8", timeout=60)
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

    def test_slots_that_come_empty(self):
        """A slot the ship is sold without can be filled. The nose of the Idris takes its two S10 guns, the torpedo launcher and nothing else of that size."""
        got = node("""const id='hardpoint_nose_railgun', L=ship('aegs_idris_p'), s=slot(L,id), M=slot(ship('aegs_idris_m'),id), names=q=>loChoices(D,q).map(r=>r.c).sort(), put=loPut(D,L,[s],'hrst_laserbeam_bespoke');
          return [s.cur,s.shut,names(s),names(M),loFits(s,D.spec('behr_laserrepeater_s10')),slot(put,id).bad,loPut(D,put,[slot(put,id)],'').items];""")
        two = ["hrst_laserbeam_bespoke", "klwe_massdriver_s10", "mrck_s10_aegs_idris_nose_s12_torpedo"]
        self.assertEqual(got, ["", False, two, two, False, False, {}])
        got = node("""return ['rsi_aurora_mr','argo_raft','cnou_mustang_alpha','xian_nox_kue','aegs_eclipse','anvl_gladiator'].map(c=>loSlots(D,ship(c)).filter(s=>!s.stock&&!s.shut).map(s=>[s.kind,s.ids.length,s.hi,loChoices(D,s).length>2]));""")
        gun = [["gun", 1, 1, True]] * 2
        self.assertEqual(got, [gun, gun, gun, gun, [["missile", 3, 9, True]], [["missile", 4, 5, True]]])

    def test_the_torpedo_launcher_in_the_nose_of_the_idris(self):
        got = node("""const id='hardpoint_nose_railgun', T='mrck_s10_aegs_idris_nose_s12_torpedo', st=L=>Object.fromEntries(loStats(D,L).map(r=>[r.k,r.v])), R=[]; for(const c of ['aegs_idris_p','aegs_idris_m']){ const A=ship(c), L=loPut(D,A,[slot(A,id)],T), m=loSlots(D,L).filter(s=>s.id.startsWith(id+'/')), F=loPut(D,L,m,'misl_s12_ir_behr_executor'), B=loMounts(loSlots(D,F)).find(g=>g.L.some(l=>l.s.id===id)).L[0];
            R.push([slot(L,id).bad,m.map(s=>[s.kind,s.ids.length,s.lo,s.cur]),loChoices(D,m[0]).length,st(F).carried-st(L).carried,st(L).burst<=st(A).burst,B.m.length,loSlots(D,F).some(s=>s.bad),Object.keys(loPut(D,F,[slot(F,id)],'klwe_massdriver_s10').items).length,...[A,L].map(q=>loMounts(loSlots(D,q)).find(g=>g.L.some(l=>l.s.id===id)).n)]); }
          const L=ship('aegs_idris_p',{[id]:{c:'mrck_s10_rsi_polaris_torpedo'}}); return [R,slot(L,id).bad,D.by[T].n];""")
        one = [False, [["missile", 20, 12, "misl_s12_cs_taln_calamity"]], 6, 0, True, 1, False]          # it comes loaded, another kind is as many
        self.assertEqual(got, [[one + [1, "Nose Guns", "Nose Torpedoes"], one + [0, "Nose Guns", "Nose Torpedoes"]], True, 'HMF-T12 "Hammerfall" Torpedo Launcher'])        # another launcher of that size stays out

    def test_all_alike(self):
        self.assertEqual(node(f"const S=loSlots(D,ship('aegs_gladius')); return loAlike(S,S.find(s=>s.id==='{NOSE}')).length;"), 3)

    def test_unknown_part_is_said_and_not_counted(self):
        self.assertEqual(node(f"""const L=ship('aegs_gladius',{{'{NOSE}':{{c:'gone_gun_s3'}}}}), E=ship('aegs_gladius',{{'{NOSE}':{{c:''}}}}); return [slot(L,'{NOSE}').bad,flat(L)['Peak Damage per Second']===flat(E)['Peak Damage per Second']];"""), [True, True])

    def test_a_crafted_part_keeps_its_fields(self):
        self.assertEqual(node(f"""const c='klwe_laserrepeater_s3', L=ship('aegs_gladius',{{'{NOSE}':{{c,craft:{{q:900}}}}}}); return loPut(D,L,[slot(L,'{NOSE}')],c).items['{NOSE}'].craft;"""), {"q": 900})


@unittest.skipUnless(NODE, "needs node")
class Modules(unittest.TestCase):
    PUT = "const put=(L,id,c)=>loPut(D,L,[slot(L,id)],c), st=L=>Object.fromEntries(loStats(D,L).map(r=>[r.k,r.v])), kinds=L=>loSlots(D,L).filter(s=>s.id.includes('/')).map(s=>[s.id,s.kind,s.cur]); "

    def test_the_slots(self):
        got = node("return Object.fromEntries(['glsn_shiv','argo_mpuv_base','rsi_aurora_mk2','aegs_retaliator','rsi_galaxy','rsi_apollo_triage'].map(c=>[c,loSlots(D,ship(c)).filter(s=>s.kind==='module').map(s=>[s.n,loChoices(D,s).length,s.empty])]))")
        self.assertEqual(got, {"glsn_shiv": [["Back", 3, True], ["Front", 3, True], ["Rear Left", 3, True], ["Rear Right", 3, True]], "argo_mpuv_base": [["", 3, True]], "rsi_aurora_mk2": [["", 2, True]],
                               "aegs_retaliator": [["Front", 3, False], ["Rear", 3, False]], "rsi_galaxy": [["", 3, False]], "rsi_apollo_triage": [["Left", 3, False], ["Right", 3, False]]})

    def test_every_choice_goes_in_and_out(self):
        self.assertEqual(node(self.PUT + """const bad=[]; let n=0; for(const c in D.ships) for(const s of loSlots(D,ship(c)).filter(s=>s.opts)) for(const r of loChoices(D,s)){ n++; const L=put(ship(c),s.id,r.c), S=loSlots(D,L), q=S.find(x=>x.id===s.id);
          if(q.cur!==r.c||S.some(x=>x.bad)||new Set(S.map(x=>x.id)).size!==S.length||!r.n) bad.push([c,s.id,r.c]); if(loStats(D,L).some(x=>!Number.isFinite(x.v))) bad.push([c,r.c,'number']); if(Object.keys(put(L,s.id,s.stock).items).length) bad.push([c,'back']); }
          return [n>90,bad.slice(0,5)];"""), [True, []])

    def test_a_missile_module_brings_its_slots(self):
        got = node(self.PUT + """const A=ship('rsi_aurora_mk2'), L=put(A,'hardpoint_module','rsi_aurora_mk2_module_missile'), a=st(A), b=st(L), K=kinds(L).filter(k=>k[0].startsWith('hardpoint_module/')); const M=put(L,'hardpoint_module/missile_01_rack/missile_01_attach',''), c=st(M);
          return [K.filter(k=>k[1]==='rack').length,K.filter(k=>k[1]==='missile').length,K.filter(k=>k[1]==='shield').length,b.carried-(a.carried||0),b.shield>a.shield,b.kg-a.kg>9,c.carried-b.carried,Object.keys(put(M,'hardpoint_module','').items),loBrings(D,'rsi_aurora_mk2_module_missile')];""")
        self.assertEqual(got, [8, 8, 1, 8, True, True, -1, [], "8x S2 Missile, 1x S1 Shield"])

    def test_cargo(self):
        self.assertEqual(node(self.PUT + """return [['rsi_aurora_mk2','hardpoint_module','rsi_aurora_mk2_module_cargo'],['argo_mpuv_base','hardpoint_module','argo_mpuv_module_1t_cargogrid'],['rsi_galaxy','hardpoint_module','rsi_galaxy_module_cargo'],['aegs_retaliator','hardpoint_front_module','aegs_retaliator_module_front_cargo']].map(([c,p,m])=>[st(ship(c)).scu,st(put(ship(c),p,m)).scu]).concat([[st(ship('anvl_hornet_f7c')).scu===undefined,st(ship('aegs_gladius')).scu===undefined]]);"""),
                         [[2, 8], [0, 16], [64, 576], [0, 36], [True, True]])        # the box of the Hornets has no size in the files

    def test_medical_beds(self):
        self.assertEqual(node(self.PUT + "const A=ship('rsi_apollo_triage'), L=put(A,'hardpoint_modular_room_left','rsi_apollo_module_left_tier_1'), f=x=>[x.bed1,x.bed2,x.bed3]; return [f(st(A)),f(st(L))];"), [[0, 0, 6], [1, 0, 3]])

    def test_torpedoes_of_a_launcher_the_ship_is_not_sold_with(self):
        """they reach the 3D view too, and leave with the launcher"""
        got = node(self.PUT + """const N='hardpoint_nose_railgun', A=ship('aegs_idris_p'), B=put(A,N,'mrck_s10_aegs_idris_nose_s12_torpedo'), C=put(B,N+'/missile_01_attach','misl_s12_cs_behr_executor'), hung=L=>Object.entries(loHung(D,L)).filter(([k,v])=>k.startsWith(N)&&v), E=put(C,N,'klwe_massdriver_s10');
          return [hung(A).length,hung(B).length,hung(C).length,hung(E),hung(C).filter(q=>q[1]==='misl_s12_cs_behr_executor').length];""")
        self.assertEqual(got, [0, 21, 21, [["hardpoint_nose_railgun", "klwe_massdriver_s10"]], 20])

    def test_the_launcher_of_the_idris_comes_loaded(self):
        """20 torpedoes as in the game's record, counted with everything else the ship carries, gone with the launcher"""
        got = node(self.PUT + """const N='hardpoint_nose_railgun', boom=c=>itSum(D.spec(c).boom), R=[]; for(const c of ['aegs_idris_p','aegs_idris_m']){ const A=ship(c), B=put(A,N,'mrck_s10_aegs_idris_nose_s12_torpedo'), T=loSlots(D,B).filter(s=>s.kind==='missile'&&s.id.startsWith(N+'/')), v=(L,k)=>(loStats(D,L).find(r=>r.k===k)||{}).v||0,
            sum=L=>loSlots(D,L).filter(s=>s.kind==='missile'&&s.cur).reduce((a,s)=>a+s.ids.length*boom(s.cur),0), E=loPut(D,B,T,''), F=put(B,N,'');
            R.push([T.length,T[0].ids.length,T[0].cur,v(B,'carried')-v(A,'carried'),sum(B)-sum(A)===20*boom(T[0].cur),v(E,'carried')-v(A,'carried'),v(F,'carried')-v(A,'carried'),Object.keys(B.items).length,loSlots(D,B).some(s=>s.bad)]); } return R;""")
        self.assertEqual(got, [[1, 20, "misl_s12_cs_taln_calamity", 20, True, 0, 0, 1, False]] * 2)

    def test_a_removed_turret_takes_its_guns_along(self):
        got = node(self.PUT + """const A=ship('anvl_hornet_f7cm_mk2'), T='hardpoint_weapon_center', C=put(A,T,'umnt_anvl_s5_cap_mk2'), G=loHung(D,C), B=put(A,T,'anvl_hornet_f7a_ball_turret'), g=T+'/hardpoint_weapon_S3_left', H=put(B,g,'klwe_laserrepeater_s3');
          return [kinds(C).filter(k=>k[0].startsWith(T+'/')).length,st(C).burst<st(A).burst,st(C).kg<st(A).kg-2,G[T],Object.entries(G).filter(([k,v])=>k.startsWith(T+'/')&&v).length,slot(B,g).cur,st(H).burst>st(B).burst,loHung(D,H)[g],loTags(loSlots(D,B)).length>0,slot(B,g).n];""")
        self.assertEqual(got, [0, True, True, "umnt_anvl_s5_cap_mk2", 0, "", True, "klwe_laserrepeater_s3", True, "S3 Left"])

    def test_the_nose_of_the_hornets(self):
        got = node(self.PUT + """const T=(c,n)=>loSlots(D,ship(c)).filter(s=>s.opts&&s.n===n).map(s=>[s.word,s.cur,s.opts.length,s.empty])[0], A=ship('anvl_hornet_f7c_mk2'), N='hardpoint_weapon_nose', L=put(A,N,'anvl_hornet_f7c_mk2_nose_turret'), g=N+'/hardpoint_weapon_S1_left', M=put(L,g,'klwe_laserrepeater_s2');
          return [T('anvl_hornet_f7c','Nose'),T('anvl_hornet_f7c_mk2','Nose'),T('anvl_hornet_f7a_mk2','Nose'),T('anvl_hornet_f7a_mk2','Center')[0],T('anvl_hornet_f7cm','Center'),kinds(L).filter(k=>k[0].startsWith(N)).length,st(M).burst>st(A).burst,loHung(D,M)[g]];""")
        self.assertEqual(got, [["Turret", "", 1, True], ["Turret", "", 1, True], ["Turret", "anvl_hornet_f7a_nose_turret", 2, True], "Module", ["Turret", "anvl_hornet_f7c_ball_turret", 2, True], 2, True, "klwe_laserrepeater_s2"])

    def test_torpedoes_go_into_an_ordnance_module(self):
        self.assertEqual(node(self.PUT + """const L=put(ship('aegs_retaliator'),'hardpoint_front_module','aegs_retaliator_module_front_bomber'), s=loSlots(D,L).find(q=>q.kind==='missile'&&q.id.startsWith('hardpoint_front_module/')), R=loChoices(D,s), M=put(L,s.id,R[0].c); return [s.ids.length,s.cur,R.every(r=>r.x.s===9),st(M).carried-st(L).carried,loSlots(D,M).some(q=>q.bad)];"""), [4, "", True, 4, False])

    def test_a_part_that_is_no_module_and_a_slot_that_only_swaps(self):
        self.assertEqual(node("return [slot(ship('rsi_galaxy',{hardpoint_module:{c:'klwe_laserrepeater_s3'}}),'hardpoint_module').bad,slot(ship('rsi_galaxy',{hardpoint_module:{c:''}}),'hardpoint_module').bad,slot(ship('argo_mpuv_base'),'hardpoint_module').bad]"), [True, True, False])

    def test_the_same_in_another_version(self):
        self.assertEqual(node(self.PUT + "const L=put(put(ship('rsi_aurora_mk2'),'hardpoint_module','rsi_aurora_mk2_module_missile'),'hardpoint_module/hardpoint_shield_generator_back',''); return [loVersion(D,D,L),loVersion(D,D,ship('glsn_shiv'))]"), [{"gone": [], "moved": [], "stock": [], "slots": []}] * 2)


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


@unittest.skipUnless(NODE, "needs node")
class Numbers(unittest.TestCase):
    """What a swap changes, worked out by hand from the records."""
    def test_energy_gun(self):
        g = node("return loGun(D.spec('klwe_laserrepeater_s3'))")           # 117.64 x 750 / min, 75 shots, 15 / s back after 0.74 s
        self.assertAlmostEqual(g["burst"], 1470.5, 1)
        self.assertAlmostEqual(g["on"], 6, 3)
        self.assertAlmostEqual(g["off"], .74 + 5, 3)
        self.assertAlmostEqual(g["steady"], 75 * 117.64 / 11.74, 1)

    def test_ballistic_gun(self):
        g = node("return loGun(D.spec('gats_ballisticgatling_s3'))")        # 0.512 heat a shot of 100, 1600 / min, 2.61 s off, 4314 rounds
        self.assertAlmostEqual(g["on"], 196 * 60 / 1600, 3)
        self.assertEqual(g["off"], 2.61)
        self.assertAlmostEqual(g["steady"] / g["burst"], 7.35 / (7.35 + 2.61), 3)
        self.assertAlmostEqual(g["ammo"], 4314 * 60 / 1600, 2)

    def test_a_slow_energy_gun_reloads_between_shots(self):
        x = {"k": "gun", "dmg": {"e": 100}, "modes": [{"m": "single", "rpm": 60, "x": 1}], "cap": 10, "regen": 1, "wait": .5}
        g = node(f"return [loGun({json.dumps(x)}),loGun({json.dumps(dict(x, regen=5))})]")
        self.assertAlmostEqual(g[0]["on"], 20)                             # half a shot comes back between two
        self.assertEqual((g[1]["steady"], g[1]["on"]), (100, None))          # never empty

    def test_no_sum_for_pellets_and_bursts(self):
        self.assertEqual(node("return ['HRST_LaserScatterGun_S3'.toLowerCase()].map(c=>loGun(D.spec(c)))"), [None])

    def test_never_more_than_the_peak(self):
        self.assertEqual(node("return D.list.filter(r=>r.x.k==='gun').map(r=>[r.c,loGun(r.x)]).filter(g=>g[1]&&!(g[1].steady>0&&g[1].steady<=g[1].burst*1.0001))"), [])

    def test_every_ship_has_whole_numbers_and_agrees_with_its_page(self):
        self.assertEqual(node("""const bad=[], K={burst:'Peak Damage per Second',shield:'Shield',make:'Power Made',use:'Parts at Full Use',cool:'Coolant Made'};
          for(const c in D.ships){ const R=loStats(D,ship(c)), f=flat(ship(c)), ids=new Set(); for(const r of R){ if(!Number.isFinite(r.v)||ids.has(r.k)) bad.push([c,r.k,r.v]); ids.add(r.k); } for(const k in K){ const r=R.find(q=>q.k===k); if(r&&Math.abs(r.v-(f[K[k]]||0))>1e-6) bad.push([c,k]); } } return bad.slice(0,9);"""), [])

    def test_gladius_by_hand(self):
        r = {x["k"]: x for x in node("return loStats(D,ship('aegs_gladius'))")}
        self.assertEqual((r["shield"]["v"], round(r["regen"]["v"], 1), r["down"]["v"]), (7414, 1565.2, 16.1))
        self.assertEqual((r["make"]["v"], r["use"]["v"], r["left"]["v"], r["cool"]["v"]), (16, 18, -2, 68))
        self.assertEqual((r["speed"]["v"], r["spool"]["v"], r["wait"]["v"]), (161.4109, 4.4, 11.9))
        self.assertAlmostEqual(r["jump"]["v"], 50000 / 161.4109 + 161.4109 / 22.0455, 2)
        self.assertAlmostEqual(r["range"]["v"], .6 / .00498, 1)
        self.assertTrue(all(r[k].get("calc") for k in ("steady", "em", "ir", "jump", "range", "left", "kg")))

    def test_try_before_you_buy(self):
        got = node(f"""const L=ship('aegs_gladius'), s=slot(L,'{NOSE}'), t=loTry(D,L,[s],'klwe_laserrepeater_s3'), M=loPut(D,L,[s],'klwe_laserrepeater_s3'); return [t.now,loMoved(loStats(D,L),loStats(D,M)),loTry(D,M,[slot(M,s.id)],s.stock).stock,L.items];""")
        self.assertEqual(got[0], got[1])
        self.assertAlmostEqual(got[0]["burst"]["d"], 1470.5 - 1094.4, 1)
        self.assertEqual(got[2:], [{}, {}])                                  # back to stock moves nothing, trying changed nothing

    def test_good_and_bad(self):
        self.assertEqual(node("return [{d:1},{d:-1},{d:1,low:1},{d:-1,low:1},{d:5,low:0}].map(loGood)"), [1, -1, -1, 1, 0])

    def test_an_empty_ship_part(self):
        r = {x["k"]: x["v"] for x in node("const L=ship('aegs_gladius'); return loStats(D,loPut(D,L,loSlots(D,L).filter(s=>['shield','gun','quantum'].includes(s.kind)&&!s.shut),''))")}
        self.assertEqual((r["burst"], r["shield"], "speed" in r, "down" in r), (0, 0, False, False))


@unittest.skipUnless(NODE, "needs node")
class Versions(unittest.TestCase):
    OLD = "const O={...D,specs:D.specs.slice(),of:{...D.of},ships:{...D.ships}}; O.spec=c=>O.of[c]?O.specs[O.of[c][0]]:undefined; "

    def test_the_same_version(self):
        self.assertEqual(node("return loVersion(D,D,ship('aegs_gladius'))"), {"gone": [], "moved": [], "stock": [], "slots": []})

    def test_a_part_with_other_numbers(self):
        m = node(self.OLD + "const n=O.of['klwe_laserrepeater_s3'][0]; O.specs[n]={...O.specs[n],regen:20}; const v=loVersion(O,D,ship('aegs_gladius')); return v.moved.map(m=>[m.c,m.n,m.fields,m.was.regen,m.now.regen])")
        self.assertEqual(m, [["klwe_laserrepeater_s3", 2, ["regen"], 20, 15]])

    def test_a_part_that_is_gone(self):
        g = node(self.OLD + f"delete O.of['behr_lasercannon_s3']; const L=ship('aegs_gladius',{{'{NOSE}':{{c:'behr_lasercannon_s3'}}}}); return loVersion(D,O,L).gone.map(g=>[g.s.id,g.c])")
        self.assertEqual(g, [[NOSE, "behr_lasercannon_s3"]])

    def test_other_stock_parts(self):
        s = node(self.OLD + f"const g=O.ships['aegs_gladius'], x={{...g[2],load:g[2].load.map(p=>p[0]==='{NOSE}'?[p[0],'klwe_laserrepeater_s3',3,3]:p)}}; O.ships['aegs_gladius']=[g[0],g[1],x]; return [loVersion(D,O,ship('aegs_gladius')).stock.map(q=>[q.s.id,q.was,q.c]),loVersion(D,O,ship('aegs_gladius',{{'{NOSE}':{{c:'behr_lasercannon_s3'}}}})).stock]")
        self.assertEqual(s, [[[NOSE, "gats_ballisticgatling_s3", "klwe_laserrepeater_s3"]], []])       # what you picked yourself doesn't move

    def test_a_ship_that_is_not_there(self):
        self.assertTrue(node(self.OLD + "delete O.ships['aegs_gladius']; return loVersion(D,O,ship('aegs_gladius')).ship"))


@unittest.skipUnless(NODE, "needs node")
class Hangar(unittest.TestCase):
    """What stands around the ship, the table to choose from, the value cards."""

    def test_every_slot_has_one_tag(self):
        self.assertEqual(node("""const bad=[]; let most=0; for(const c in D.ships){ const S=loSlots(D,ship(c)), T=loBoxes(S), A=T.flatMap(t=>[...t.S,...t.m]).map(s=>s.id); if(A.length!==S.length||new Set(A).size!==new Set(S.map(s=>s.id)).size) bad.push(c); const G=loMounts(S); for(const f of [true,false]) if(loColumns(G,f).flat().length!==G.length) bad.push(c); most=Math.max(most,T.length); } return [bad,most<60];"""), [[], True])

    def test_every_place_has_a_name(self):
        """On every ship: a name for every mount, one of its own, and no two places alike on it. Nothing of the game's slot names shows through."""
        got = node("""const O=[]; for(const c in D.ships){ const G=loMounts(loSlots(D,ship(c))); O.push([c,G.map(g=>[g.n,g.L.map(l=>l.at)])]); } return O;""")
        self.assertGreater(len(got), 250)
        for ship, mounts in got:
            names = [n for n, _at in mounts]
            self.assertEqual(len(set(names)), len(names), ship)
            for n, at in mounts:
                self.assertRegex(n, r"^[A-Z][a-z]+( ([A-Z][a-z]+|\d+))*$", ship)
                self.assertNotRegex(n, r"(?i)hardpoint|class|weapon|pdc|attach|itemport|mount|\bgun\b", ship)
                if len(at) > 1:
                    self.assertEqual(len(set(at)), len(at), (ship, n, at))
                    for a in at:
                        self.assertRegex(a, r"^([A-Z][a-z]*|\d+)( ([A-Z][a-z]*|\d+))*$", (ship, n))
                        self.assertNotRegex(a, r"(?i)hardpoint|class|weapon|turret|attach|itemport", (ship, n))

    def test_the_mounts_of_the_asgard(self):
        a = node("return loMounts(loSlots(D,ship('anvl_asgard'))).map(g=>[g.n,g.fix,g.L.map(l=>l.at)])")
        self.assertEqual({n: at for n, _f, at in a}, {"Pilot Turret": ["Left", "Right"], "Top Missiles": [""], "Bottom Turret": ["Left", "Right"],
                                                      "Door Guns": ["Left", "Right"], "Top Guns": ["Left 1", "Left 2", "Right 1", "Right 2"]})
        self.assertEqual([n for n, f, _at in a if f], ["Door Guns"])

    def test_left_and_a_second_left(self):
        a = node("return loMounts(loSlots(D,ship('orig_890jump'))).find(g=>g.n==='Missiles').L.map(l=>l.at)")
        self.assertEqual(a, ["Left", "Left 2", "Right", "Right 2"])

    def test_remote_and_manned_are_told_apart(self):
        names = node("return [...new Set(Object.keys(D.ships).flatMap(c=>loMounts(loSlots(D,ship(c))).map(g=>g.n)))]")
        self.assertIn("Manned Rear Turret", names)
        self.assertIn("Remote Rear Turret", names)

    def test_missiles_stand_with_their_rack(self):
        self.assertEqual(node(f"""const t=loTags(loSlots(D,ship('aegs_gladius'))).find(q=>q.s.id==='{RACK}'); return [t.S.length,t.m.map(s=>s.kind)];"""), [1, ["missile"]])

    def test_a_changed_gun_leaves_its_group(self):
        a, b = node("""const L=ship('aegs_idris_p'), T=loTags(loSlots(D,L)).filter(t=>t.s.kind==='gun'), g=T.find(t=>t.S.length>1&&!t.s.shut), M=loPut(D,L,[g.S[0]],''), U=loTags(loSlots(D,M)).filter(t=>t.s.kind==='gun'); return [T.length,U.length];""")
        self.assertEqual(b, a + 1)

    def test_the_table_and_the_cards(self):
        got = node("""const bad=[]; for(const s of loSlots(D,ship('orig_m80'))) for(const c of loCols(s.kind)) if(typeof c[0]!=='string'||typeof c[1]!=='function') bad.push(s.kind);
          const R=loStats(D,ship('orig_m80')), C=loCards(R,'quantum'); return [bad,C[0][0],loCards(R)[0][0],C.reduce((a,c)=>a+c[1].length,0)===R.length,C.some(c=>c[0]==='Mass')];""")
        self.assertEqual(got, [[], "Quantum Travel", "Firepower", True, False])

    def test_what_the_model_cannot_show(self):
        got = node("""const F='hardpoint_weapon_frontleft/hardpoint_class_2', L=ship('orig_m80',{[F]:{c:'behr_lasercannon_s5'},hardpoint_missile_rack_left:{c:'mrck_s04_behr_single_s04'}}), S=loSlots(D,L), at=S.filter(s=>s.kind==='gun').map(s=>s.id.toUpperCase()), n=c=>c;
          return [loUnseen(loSlots(D,ship('orig_m80')),at,[],n),loUnseen(S,at,[],n),loUnseen(S,at,[F],n)[0],loUnseen(loSlots(D,ship('orig_m80')),at.slice(1),[],n)];""")
        self.assertEqual(got[0], [])
        self.assertIn("mrck_s04_behr_single_s04", got[1])
        self.assertNotIn("behr_lasercannon_s5", got[1])
        self.assertEqual(got[2:], ["behr_lasercannon_s5", ["klwe_laserrepeater_s5"]])

    def test_news_of_another_version(self):
        got = node("""const g=D.of['behr_lasercannon_s5'][0], E={...D,specs:[...D.specs,{...D.specs[g],dmg:{e:700}}]}; E.spec=c=>c==='behr_lasercannon_s5'?E.specs[E.specs.length-1]:D.spec(c);
          const L=ship('orig_m80',{'hardpoint_weapon_frontleft/hardpoint_class_2':{c:'behr_lasercannon_s5'}}); return [loNews(loVersion(D,D,L),c=>c),loNews(loVersion(D,E,L),c=>c).map(r=>[r[0],r[1],r[3]])];""")
        self.assertEqual(got, [[], [["behr_lasercannon_s5", "Damage", "700"]]])


EVIL = '<img src=x onerror=alert(1)>" onfocus=evil() x="\'><b>'
PAGE = r"""
const box={}, El=k=>box[k]=box[k]||{innerHTML:'',style:{setProperty(){}},dataset:{},setAttribute(){},classList:{add(){},remove(){},toggle(){},contains:()=>false},append(o){ El('#content').innerHTML+=o.innerHTML; },querySelector:q=>El(q),querySelectorAll:()=>[],addEventListener(){},focus(){},remove(){},insertAdjacentHTML(){},closest:()=>null,getBoundingClientRect:()=>({left:0,right:0,top:0,bottom:0,width:0,height:0})};
globalThis.document={addEventListener(){},querySelectorAll:()=>[],querySelector:El,createElement:()=>El('new'+Math.random()),activeElement:null,hidden:false}; globalThis.addEventListener=()=>{}; globalThis.setInterval=()=>0; globalThis.location={protocol:'http:'}; globalThis.localStorage={getItem:()=>null,setItem(){}}; globalThis.CSS={escape:s=>s};
const $=El, NAV={}, SECTIONS={loadouts:{title:'Loadouts'}}; let section='loadouts'; const redraw=()=>{}, render=()=>{}, gotoSec=()=>{}, scrollToY=()=>{}, copyText=()=>{}, ownKey=()=>'archie', shipsOf=()=>({list:globalThis.FLOWN||[]}), bpAll=()=>[], hrs=String, fmt=String, wikiURL=String, icon=k=>`<svg data-i="${k}"></svg>`, fetch=(...a)=>globalThis.FETCH?globalThis.FETCH(...a):new Promise(()=>{});
"""


class Handlers(html.parser.HTMLParser):
    """Every on... attribute in a piece of HTML."""

    def __init__(self):
        super().__init__()
        self.on = set()

    def handle_starttag(self, tag, attrs):
        self.on |= {v for k, v in attrs if k.startswith("on")}


def page(js):
    """The page's own functions on a stand-in for the browser: what they write into it."""
    import sc_csr_cards
    import sc_csr_shops
    import sc_csr_show
    import sc_csr_steel
    import sc_csr_sure
    with open(os.path.join(ROOT, "sc_stats.py"), encoding="utf-8") as fh:
        src = fh.read()
    pick = [re.search(r"^function esc\(s\).*$", src, re.M)[0], re.search(r"^const attrEsc=.*$", src, re.M)[0]]
    st = sc_csr_steel.STEEL_JS
    pick += [re.search(p, st, re.M | re.S)[0] for p in (r"^const SIL=\{.*?\};$", r"^const PIC_V=.*?^function slotHtml", r"^const secBox=.*?$", r"^const findBox=.*?$", r"^const fsBtn=.*?$", r"^const backLink=.*?$", r"^const pageName=.*?$", r"^const backName=.*?$", r"^const noneBox=.*?$", r"^const pageHead=.*?$", r"^const headBox=.*?$")]
    pick[3] = pick[3].rsplit("function slotHtml", 1)[0]
    code = PAGE + "\n".join(pick) + "\nconst plural=(n,w)=>n+' '+w;\n" + sc_csr_sure.SURE_JS + sc_csr_items.script() + sc_csr_cards.script() + sc_csr_shops.SHOPS_JS + sc_csr_filters.script() + sc_csr_show.script() + sc_csr_loadouts.script()
    run = "globalThis.currentChannel='LIVE'; globalThis.currentAccount='Pilot';\n" + code + "\nconst RAW=JSON.parse(require('fs').readFileSync(0,'utf8'));(async()=>{ IT.d=itRead(RAW); LO.list=[]; const EVIL=" + json.dumps(EVIL) + "; const html=()=>El('#content').innerHTML+El('#loBody').innerHTML+El('#hgLow').innerHTML+El('#hgT').innerHTML+El('#hgGot').innerHTML; " + js + "})().then(r=>process.stdout.write(JSON.stringify(r)),e=>{ console.error(e.stack); process.exit(1); });"
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "p.js")
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(run)
        r = subprocess.run([NODE, p], input=P, capture_output=True, text=True, encoding="utf-8", timeout=60)
    if r.returncode:
        raise AssertionError(r.stderr[-1500:])
    return json.loads(r.stdout)


@unittest.skipUnless(NODE, "needs node")
class Markup(unittest.TestCase):
    """A name, a part, a paint, a version from somebody else's code stay text everywhere."""
    BAD = "{id:'evil0001',name:EVIL,kind:'ship',of:'orig_m80',game:'5.0-'+EVIL,changed:1,look:{paint:EVIL},items:{'hardpoint_weapon_frontleft/hardpoint_class_2':{c:EVIL},hardpoint_missile_rack_left:{c:EVIL}}}"

    def clean(self, js):
        for i, h in enumerate(page("const B=" + self.BAD + ", P={base:'orig_m80',look:'Default',paints:[['Default',''],[EVIL,EVIL]],pics:[]}; HG.paints.orig_m80=P; LO.list=[B,{...B,id:'evil0002',name:'Other '+EVIL,items:{},look:{}}]; LO.cur=B;" + js)):
            self.assertGreater(len(h), 200, i)
            self.assertIn("&lt;img src=x", h, i)
            self.assertNotIn("<img src=x", h, i)
            seen = Handlers()
            seen.feed(h)
            self.assertLessEqual(seen.on, {"picOk(this)", "this.remove()", "hgMore()"}, i)

    def test_head_and_tags(self):
        self.clean("LO.view='one'; loPage(); return [html()];")

    def test_every_open_slot_and_the_paints(self):
        self.clean("LO.view='one'; const R=[]; for(const p of ['hardpoint_weapon_frontleft/hardpoint_class_2','hardpoint_missile_rack_left','paint']){ HG.pick=p; loPage(); R.push(html()); } return R;")

    def test_modules(self):
        got = page("LO.cur={id:'mod00001',name:'M',kind:'ship',of:'rsi_aurora_mk2',game:'5.0',changed:1,look:{},items:{hardpoint_module:{c:'rsi_aurora_mk2_module_missile'}}}; LO.view='one'; HG.paints.rsi_aurora_mk2={}; HG.pick='hardpoint_module'; loPage(); const a=html(); HG.pick='hardpoint_module/missile_01_rack'; loPage(); const b=html(); LO.cur={...LO.cur,of:'rsi_galaxy',items:{}}; HG.paints.rsi_galaxy={}; HG.pick='hardpoint_module'; loPage(); return [a,b,html()];")
        self.assertIn("Aurora Mk II TS Module", got[0])
        self.assertIn("8x S2 Missile, 1x S1 Shield", got[0])
        self.assertIn('data-looff=""', got[0])
        self.assertIn("S2 Missile Racks", got[1])
        self.assertNotIn('data-looff=""', got[2])           # the Galaxy only swaps

    SHIP = "HG.paints.orig_m80={}; LO.cur={id:'a',name:'M80',kind:'ship',of:'orig_m80',game:'5.0',changed:1,look:{},items:{}}; LO.list=[LO.cur]; LO.view='one'; const G='hardpoint_weapon_frontleft/hardpoint_class_2', at=id=>(LO.cur.items[id]||{}).c; "

    def test_remove_and_undo(self):
        a = page(self.SHIP + "loOut(G,true); const off=LO.cur.items, said=LO.say.text, h=html(); loUndo(); return [off,said,h,LO.cur.items,LO.hist.length];")
        self.assertTrue(a[0] and all(v == {"c": ""} for v in a[0].values()))
        self.assertTrue(a[1].endswith(" Removed"))
        self.assertIn("Empty Slot", a[2])
        self.assertIn('data-lo="undone"', a[2])
        self.assertEqual(a[3:], [{}, 0])

    def test_one_part_back_to_stock(self):
        a = page(self.SHIP + "const c=loChoices(IT.d,loSlots(IT.d,LO.cur).find(s=>s.id===G)).find(r=>r.c!==loSlots(IT.d,LO.cur).find(s=>s.id===G).stock).c; HG.pick=G; HG.who=''; hgPut(c); const one=at(G); loOut(G,false); return [c,one,LO.cur.items,LO.hist.length];")
        self.assertEqual(a[0], a[1])
        self.assertEqual(a[2:], [{}, 2])

    ASGARD = "HG.paints.anvl_asgard={}; LO.cur={id:'a',name:'A',kind:'ship',of:'anvl_asgard',game:'5.0',look:{},items:{}}; LO.list=[LO.cur]; LO.view='one'; const P=k=>`hardpoint_weapon_top_${k}/hardpoint_class_2`, S=()=>loSlots(IT.d,LO.cur), GUNS=loChoices(IT.d,S().find(s=>s.id===P('left_1'))).map(r=>r.c), put=(k,i,w)=>{ HG.pick=P(k); HG.who=w||''; hgPut(GUNS[i]); }; "

    def test_three_guns_on_three_places(self):
        a = page(self.ASGARD + "const other=GUNS.findIndex(c=>c!==S().find(s=>s.id===P('left_1')).stock); put('left_1',other); put('right_1',other+1<GUNS.length&&GUNS[other+1]!==S()[0].stock?other+1:other+2); const I=Object.keys(LO.cur.items); HG.who='tag'; loPage(); return [I,html()];")
        self.assertEqual(sorted(a[0]), ["hardpoint_weapon_top_left_1/hardpoint_class_2", "hardpoint_weapon_top_right_1/hardpoint_class_2"])
        self.assertIn("4 Slots, 3 Different Guns", a[1])
        self.assertIn("Top Guns 4", a[1])
        self.assertIn("All 6", a[1])
        self.assertRegex(a[1], r"Door Guns</b> 2x [^<]*</span>Built In")

    def test_all_of_a_mount_and_one_back(self):
        a = page(self.ASGARD + "const i=GUNS.findIndex(c=>c!==S().find(s=>s.id===P('left_1')).stock); put('left_1',i,'tag'); const all=Object.keys(LO.cur.items).length; loOut(P('left_2'),false); const one=Object.keys(LO.cur.items).length; loOut(P('left_1'),true); return [all,one,LO.cur.items[P('left_1')].c,Object.keys(LO.cur.items).length,LO.say.text];")
        self.assertEqual(a[:4], [4, 3, "", 3])
        self.assertTrue(a[4].endswith(" Removed") and not a[4].startswith(("2x", "4x")))

    GOLEM = "for(const c of ['drak_golem','drak_golem_battaglia','anvl_lightning_f8c']) HG.paints[c]={}; LO.cur={id:'a',name:'G',kind:'ship',of:'drak_golem',game:'5.0',look:{},items:{}}; LO.list=[LO.cur]; LO.view='one'; "

    def test_the_edition_stands_beside_the_name(self):
        a = page(self.GOLEM + "loPage(); const g=html(); const one=Object.keys(IT.d.ships).find(c=>!IT.d.edOf[c]&&IT.d.ships[c][2].load.length); LO.cur={...LO.cur,of:one}; HG.paints[one]={}; loPage(); return [g,html()];")
        self.assertIn('id="hgEd"', a[0])
        self.assertRegex(a[0], r'<option value="drak_golem" selected>Standard</option>')
        self.assertIn("Wikelo Work Special", a[0])
        self.assertNotIn('id="hgEd"', a[1])                 # one edition, no choice

    def test_another_edition_and_undo(self):
        a = page(self.GOLEM + "await hgEdition('drak_golem_battaglia'); const of=LO.cur.of, h=html(), n=LO.hist.length; loUndo(); return [of,h,n,LO.cur.of,LO.cur.name];")
        self.assertEqual([a[0], a[2], a[3], a[4]], ["drak_golem_battaglia", 1, "drak_golem", "G"])
        self.assertRegex(a[1], r'<option value="drak_golem_battaglia" selected>')

    def test_editions_are_one_ship(self):
        a = page(self.GOLEM + "const go=()=>{ loBody(); return El('#loBody').innerHTML; }; LO.list=[]; LO.find='golem'; const g=go(); LO.find='golem alliance'; const w=go(); LO.list=[LO.cur]; return [g,w,!!hgMine({kind:'ship',of:'drak_golem_teach'}),loFamily('drak_golem_teach'),loFamily('orig_m80')];")
        self.assertEqual(a[0].count("data-loship="), a[0].count('data-loship="drak_golem"') + a[0].count('data-loship="drak_golem_ox"'))
        self.assertIn('data-loship="drak_golem_battaglia"', a[1])
        self.assertEqual(a[2:], [True, "drak_golem", "orig_m80"])

    def test_compare_two_editions(self):
        h = page(self.GOLEM + "LO.list=[LO.cur,{...LO.cur,id:'b',name:'H',of:'drak_golem_battaglia'}]; LO.cmp=['a','b']; loCompare(); return html();")
        self.assertRegex(h, r"<td>Edition</td><td class=\"r\">Standard</td>")
        self.assertIn("<td>Quantum Drive", h)
        self.assertNotIn("<td></td>", h)

    def test_a_code_says_its_edition(self):
        h = page("return hgFacts({name:'N',kind:'ship',of:'drak_golem_battaglia',items:{},look:{}},[])+' '.repeat(9);")
        self.assertIn("<span>Edition</span><b>Alliance</b>", h)

    def test_many_places_are_one_line_a_mount(self):
        a = page("HG.paints.aegs_idris_p={}; LO.cur={id:'a',name:'I',kind:'ship',of:'aegs_idris_p',game:'5.0',look:{},items:{}}; LO.view='one'; loPage(); const shut=html(); HG.open=loMounts(loSlots(IT.d,LO.cur)).find(g=>g.n==='Front Turret').key; loPage(); return [shut,html()];")
        self.assertEqual(a[0].count("data-at=") - a[0].count("data-loopen="), 2)        # the railgun and the point defense stand alone
        self.assertEqual(a[1].count('class="gl '), a[0].count('class="gl ') + 2)

    def test_large_numbers_stay_in_their_column(self):
        self.assertEqual(page("return [hgNum(8448000),hgNum(60270000,1),hgNum(-60270000,1),hgNum(9.5,1)]"), ["8,448,000", "+60.3 M", "\u221260.3 M", "+9.5"])

    def test_what_must_stay_has_no_x(self):
        h = page(self.SHIP + "loPage(); return [html()];")[0]
        for box in h.split('<div class="hx ')[1:]:
            self.assertFalse(re.search(r"Power Plant|Cooler|Quantum Drive|Radar|Life Support", box) and "data-looff" in box, box[:300])
        cut = page("HG.paints.drak_cutlass_black={}; LO.cur={id:'a',name:'C',kind:'ship',of:'drak_cutlass_black',game:'5.0',look:{},items:{}}; LO.view='one'; loPage(); return html();")
        self.assertRegex(cut, r'<div class="hx fx[^>]*><button[^>]*disabled>.*?data-i="lock"')

    def test_the_start_page(self):
        a = page("LO.list=[{id:'a',name:'Night Run',kind:'ship',of:'orig_m80',items:{}}]; const go=()=>{ loBody(); return El('#loBody').innerHTML; }; LO.find='night'; const n=go(); LO.find='m80'; const m=go(); LO.find='zzz'; return [n,m,go()];")
        self.assertIn("Night Run", a[0])
        self.assertNotIn("data-loship", a[0])
        self.assertIn('data-loship="orig_m80"', a[1])
        self.assertIn("1 Loadout", a[1])                    # behind its ship
        self.assertIn("Nothing Found", a[2])

    def test_list_and_compare(self):
        self.clean("LO.pop='orig_m80'; loList(); const a=html(); LO.cmp=['evil0001','evil0002']; loCompare(); return [a,html()];")

    def test_gear_list_shows_the_look_and_keeps_a_saved_one(self):
        got = page("globalThis.requestAnimationFrame=()=>{}; LO.cur={id:'a',name:'A',kind:'person',of:'',items:{core:{c:'basl_combat_heavy_core_01_01_01'},backpack:{c:'vgl_combat_heavy_backpack_01_03_01'}}}; LO.list=[LO.cur]; LO.view='one'; loPage(); const s=loSlots(IT.d,LO.cur).find(q=>q.id==='backpack'), find=q=>{ LO.q=q; loRows(s); return El('#loK').innerHTML; }; return [loTitle(s.cur),find('warden backpack'),find('first legion tyrant'),s.bad||null];")
        self.assertEqual((got[0], got[3]), ("Warden Backpack Keystone", None))
        self.assertEqual(got[1].count("data-loput"), 1)
        self.assertIn('data-loput="vgl_combat_heavy_backpack_01_03_01"', got[1])        # the one that is worn
        self.assertRegex(got[2], r'data-loput="vgl_combat_heavy_backpack_01_17_01".*Warden Backpack First Legion Tyrant')

    def test_code_window(self):
        self.clean("return [hgFacts(B,[[EVIL,EVIL]])];")
        self.clean("return [hgFacts({...B,kind:'person',of:''},[])+' '.repeat(200)];")

    def test_other_version(self):
        self.clean("HG.alt=itRead(JSON.parse(JSON.stringify(RAW))); HG.v='ptu'; IT.d.other='5-'+EVIL; HG.alt.version='5-'+EVIL; LO.view='one'; loPage(); return [html()];")

    def test_gear(self):
        self.clean("LO.cur={...B,kind:'person',of:'',items:{core:{c:EVIL}}}; LO.list=[LO.cur]; LO.view='one'; loPage(); const a=html(); LO.pop='gear'; loList(); return [a,html()];")


if __name__ == "__main__":
    unittest.main()
