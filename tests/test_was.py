"""Variants that became one ship with modules: the MPUV Cargo, Personnel and Tractor are the MPUV now. One row, the old names still lead there,
nothing the player has under them is lost or rewritten."""
import json
import os
import shutil
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tests")]
import sc_csr_items  # noqa: E402
import sc_csr_shops  # noqa: E402
import sc_loadcode  # noqa: E402
import test_csr_loadouts as T  # noqa: E402

D = sc_csr_items.SPECS.d
SHIP, SLOT = "argo_mpuv_base", "hardpoint_module"
CARGO, PEOPLE, TRACTOR = ("argo_mpuv_module_" + m for m in ("1c_cargopod", "1p_passengerpod", "1t_cargogrid"))
OLD = {"argo_mpuv": CARGO, "argo_mpuv_2951_bis": CARGO, "argo_mpuv_transport": PEOPLE, "argo_mpuv_tractor": TRACTOR}


class Data(unittest.TestCase):
    def test_every_old_name_has_its_module(self):
        self.assertEqual({c: (w[0], w[1]) for c, w in D["was"].items()}, {c: (SHIP, {SLOT: m}) for c, m in OLD.items()})
        self.assertFalse(set(D["was"]) & set(D["also"]))                # else the shops would sell the old ones as the new
        self.assertEqual(D["also"]["argo_mpuv_1t"], SHIP)

    def test_one_ship_on_the_page_the_old_records_stay_for_the_logs(self):
        out = json.loads(T.P)["ships"]
        self.assertEqual([c for c in out if "mpuv" in c], [SHIP])
        self.assertEqual({c for c in D["ships"] if "mpuv" in c}, {SHIP, "argo_mpuv", "argo_mpuv_transport"})

    def test_a_code_of_an_old_one(self):
        d, out = sc_loadcode.read(sc_loadcode.write({"kind": "ship", "of": "argo_mpuv_transport", "name": "Taxi", "items": {"hardpoint_powerplant": {"c": "powr_lplt_s00_radix_scitem"}}}), D)
        self.assertEqual((d["of"], d["items"], out), (SHIP, {SLOT: {"c": PEOPLE}, "hardpoint_powerplant": {"c": "powr_lplt_s00_radix_scitem"}}, []))

    def test_prices(self):
        items = sc_csr_shops.payload()["items"]
        self.assertEqual(items[SHIP][0][1], 395010)
        self.assertNotIn(items["argo_mpuv"][0][1], [r[1] for r in items[SHIP]])
        self.assertNotIn(items["argo_mpuv_transport"][0][1], [r[1] for r in items[SHIP]])
        self.assertTrue(all(items[m] for m in (CARGO, PEOPLE, TRACTOR)))


@unittest.skipUnless(shutil.which("node"), "needs node")
class Page(unittest.TestCase):
    def test_the_old_names_lead_to_the_one_ship(self):
        got = T.page("""const M=IT.d.list.filter(r=>r.k==='ship'&&/mpuv/.test(r.c)), find=q=>IT.d.list.filter(r=>r.k==='ship').flatMap(r=>itFound(r,q.split(' '))).map(r=>r.n);
          return [M.map(r=>r.c),['ARGO_MPUV','ARGO_MPUV_Transport','argo_mpuv_tractor','ARGO_MPUV_1T','argo_mpuv_2951_bis','argo_mpuv_pu_ai_civ_lorville','aegs_gladius'].map(itCls),['mpuv cargo','mpuv personnel','mpuv tractor','mpuv','argo personnel'].map(find)];""")
        self.assertEqual(got, [[SHIP], [SHIP] * 6 + ["aegs_gladius"], [[got[2][0][0]]] * 5])

    def test_the_price_is_its_own(self):
        shops = json.dumps(sc_csr_shops.payload())
        self.assertEqual(T.page(f"WG.d={shops}; WG.loot=new Set(); return [shopLow(IT.d.by.{SHIP}),wgRows('{SHIP}').filter(r=>r[0]==='shop').map(r=>r[3])];"), [395010, [395010, 415800]])

    def test_a_saved_loadout_opens_with_its_module(self):
        got = T.page("""const L={id:'abcdef1',kind:'ship',of:'argo_mpuv_transport',name:'Taxi',look:{paint:'P'},log:{of:'argo_mpuv_transport',s:{}},items:{hardpoint_powerplant:{c:'powr_lplt_s00_radix_scitem'},hardpoint_cooler_right:{c:''}}}, was=JSON.stringify(L), N=loNow(IT.d,L), me={kind:'person',of:'',items:{}}, g={kind:'ship',of:'aegs_gladius',items:{}};
          const own=loNow(IT.d,{...L,of:'argo_mpuv',items:{hardpoint_module:{c:'argo_mpuv_module_1t_cargogrid'}}});
          return [N,JSON.stringify(L)===was,loSlots(IT.d,N).some(s=>s.bad),loNow(IT.d,N)===N,loNow(IT.d,me)===me,loNow(IT.d,g)===g,loNow({},L)===L,own.items];""")
        self.assertEqual(got[0], {"id": "abcdef1", "kind": "ship", "of": SHIP, "name": "Taxi", "look": {"paint": "P"}, "log": {"of": SHIP, "s": {}},
                                  "items": {SLOT: {"c": PEOPLE}, "hardpoint_powerplant": {"c": "powr_lplt_s00_radix_scitem"}}})
        self.assertEqual(got[1:], [True, False, True, True, True, True, {SLOT: {"c": TRACTOR}}])

    def test_the_list_from_the_disk(self):
        got = T.page("""const sent=[]; globalThis.FETCH=async(u,o)=>{ sent.push([u,(o||{}).method||'GET']); return {ok:true,json:async()=>({loadouts:[{id:'abcdef1',kind:'ship',of:'argo_mpuv',name:'Box',items:{}}],ships:[{id:'s1',acct:'a',of:'argo_mpuv',name:'Box',nums:[1]}],known:{a:[{n:1,of:'argo_mpuv_transport',at:'2026-12-01T10:00',slots:{}}]}})}; };
          await loGet(); return [LO.list.map(L=>[L.of,L.items]),LO.ships.map(s=>[s.of,s.nums]),LO.known.a.map(k=>k.of),sent];""")
        self.assertEqual(got, [[[SHIP, {SLOT: {"c": CARGO}}]], [[SHIP, [1]]], [SHIP], [["/api/loadouts", "GET"]]])     # read, nothing written

    def test_hours_of_all_of_them(self):
        got = T.page("""globalThis.FLOWN=[{n:'MPUV Cargo',c:'ARGO_MPUV',h:3},{n:'Gladius',c:'AEGS_Gladius',h:9},{n:'MPUV Personnel',c:'ARGO_MPUV_Transport',h:2}];
          const f=itFlown('argo_mpuv_base'), g=itFlown('aegs_gladius'); return [f.h,f.all.map(s=>[s.n,s.h]),g.h,g.all===undefined,itFlown('aegs_sabre')===undefined];""")
        self.assertEqual(got, [5, [["MPUV Cargo", 3], ["MPUV Personnel", 2]], 9, True, True])


if __name__ == "__main__":
    unittest.main()
