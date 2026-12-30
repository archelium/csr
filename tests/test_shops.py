"""Where to get an item: tools/build_shops.py, /api/shops and the card on the page of an item."""
import datetime
import gzip
import json
import os
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tests"), os.path.join(ROOT, "tools")]
import build_shops as B  # noqa: E402
import sc_csr_shops as S  # noqa: E402
import test_csr_loadouts as L  # noqa: E402

DAY = datetime.date(2030, 1, 20)
SPECS = {"specs": [{"k": "gun"}], "of": {"gun_a": [0, "Gun A"], "gun_b": [0, "Gun B"]}, "ships": {"acme_one": {}, "acme_one_gold": {}}, "also": {}, "editions": {"acme_one": [["acme_one", "Standard", ""], ["acme_one_gold", "Gold", ""]]}}


def stamp(day):
    return int(datetime.datetime(2030, 1, day, 12).timestamp())


def uex(**kw):
    end = lambda i, name, **k: dict({"id": i, "name": name, "is_available_live": 1, "is_player_owned": 0, "star_system_name": "Pyro", "space_station_name": "Rest (Pyro)"}, **k)
    price = lambda i, p, uuid="", name="", day=20: {"id_terminal": i, "price_buy": p, "item_uuid": uuid, "item_name": name, "date_modified": stamp(day)}
    return dict({"terminals_item": [end(1, "Guns - Rest"), end(2, "Guns - Rest"), end(3, "Closed - Rest", is_available_live=0), end(4, "Arms - City", city_name="City")], "terminals_vehicle_buy": [end(9, "Cars - Rest")],
                 "items_prices_all": [price(1, 50, "id-a"), price(2, 40, "id-a", day=10), price(3, 1, "id-a"), price(4, 45, "id-a"), price(4, 7, "", "gun b"), price(1, 9, "id-other", "Gun B"), price(1, 0, "id-a")],
                 "vehicles": [{"id": 5, "uuid": "", "name": "One"}, {"id": 6, "uuid": "", "name": "Nobody's"}],
                 "vehicles_purchases_prices_all": [{"id_vehicle": 5, "id_terminal": 9, "price_buy": 900, "date_modified": stamp(19)}, {"id_vehicle": 6, "id_terminal": 9, "price_buy": 1, "date_modified": stamp(19)}],
                 "game_versions": {"live": "9.9"}}, **kw)


class Build(unittest.TestCase):
    def test_shops(self):
        d = B.shops(uex(), DAY, SPECS, {"id-a": "gun_a", "id-other": "something"}, {"acme_one": "One", "acme_one_gold": "One"})
        shop = lambda c: [(d["shops"][n], p, old) for n, p, old in d["items"][c]]
        self.assertEqual(shop("gun_a"), [(["Guns", "Rest", "Pyro"], 40, 10), (["Arms", "City", "Pyro"], 45, 0)])        # cheapest first, a shop once, no closed one
        self.assertEqual(shop("gun_b"), [(["Arms", "City", "Pyro"], 7, 0)])                                             # by name only without an id
        self.assertEqual(shop("acme_one"), [(["Cars", "Rest", "Pyro"], 900, 1)])
        self.assertEqual((sorted(d["items"]), d["patch"], d["date"], d["from"]), (["acme_one", "gun_a", "gun_b"], "9.9", "2030-01-20", "UEX"))

    def test_cornerstone(self):
        row = lambda i, p, n="x": {"ItemId": i, "name": n, "price": p}
        rows = [{"location": "Stanton - ArcCorp - Area18 - Plaza - Centermass", "rows": [row("id-a", 100), row("id-other", 5), row("id-s", 900.0, "One (Buy)")]},
                {"location": "Stanton - CRU-L5 - Galleria - Guns", "rows": [row("id-a", 90)]}, {"location": "Pyro > Nyx Jump Point - Nyx Gateway - Shops - SHOP", "rows": [row("id-a", 7)]},
                {"location": "Pyro - Rest - Vantage Rentals", "rows": [row("id-s", 20)]}, {"location": "Pyro - Rest - Bar", "rows": None}]
        d = B.cstone(rows, DAY, "9.9", SPECS, {"id-a": "gun_a", "id-s": "acme_one"})
        shop = lambda c: [(d["shops"][n], p, old) for n, p, old in d["items"][c]]
        self.assertEqual(shop("gun_a"), [(["Guns", "CRU-L5", "Stanton"], 90, None), (["Centermass", "Area18", "Stanton"], 100, None)])      # 7 is left from an old version
        self.assertEqual((shop("acme_one"), d["from"]), ([(["Centermass", "Area18", "Stanton"], 900, None)], "Cornerstone"))               # not the rent
        self.assertEqual(B.spot("Nyx - Nyx I - People's Station - Central Hub- shelf"), ["Shelf", "People's Station", "Nyx"])

    def test_a_contract_gives_and_does_not_ask(self):
        with tempfile.TemporaryDirectory() as t:
            os.makedirs(os.path.join(t, "contracts"))
            for name, tag, i in (("thecollector", "ItemAwardEntityClass", "1"), ("thecollector_x", "HaulingOrder_EntityClass", "2"), ("other", "ContractResult_Item", "1")):
                with open(os.path.join(t, "contracts", name + ".xml"), "w", encoding="utf-8") as fh:
                    fh.write(f'<R><{tag} entityClass="{i}"/></R>')
            self.assertEqual(B.rewards(t, {"1": "gun_a", "2": "gun_b"}), {"gun_a": ["Contract", "Wikelo"]})

    def test_the_mark_for_loot(self):
        with tempfile.TemporaryDirectory() as t:
            f = os.path.join(t, "Gun_A.xml")
            for tags, want in ((B.LOOT, True), ("00000000-0000-0000-0000-000000000000", False)):
                with open(f, "w", encoding="utf-8") as fh:
                    fh.write(f'<E __ref="11111111-1111-1111-1111-111111111111"><tags><Reference value="{tags}"/></tags><Components></Components></E>')
                self.assertEqual(B.head(f), ("gun_a", "11111111-1111-1111-1111-111111111111", want))


class Shipped(unittest.TestCase):
    def test_files(self):
        with open(os.path.join(ROOT, "sc_specs.json"), encoding="utf-8") as fh:
            d = json.load(fh)
        p, known = S.payload(), set(d["of"]) | set(d["ships"])
        self.assertLessEqual(set(p["loot"]) | set(p["gives"]) | set(p["items"]), known)
        self.assertGreater(len(p["loot"]), 2000)
        self.assertEqual(p["gives"]["argo_atls_ikti"], ["Wikelo"])
        for rows in p["items"].values():
            self.assertEqual([r[1] for r in rows], sorted(r[1] for r in rows))
            self.assertTrue(all(0 <= r[0] < len(p["shops"]) and r[1] > 0 and (r[2] is None or r[2] >= 0) for r in rows))

    def answer(self, *files):
        read = S._read
        with mock.patch.object(S, "_GZ", {}), mock.patch.object(S, "_read", lambda n, *k: {} if n in files else read(n, *k)), \
                mock.patch.object(S, "PRICES", S.sc_prices.Prices("none" if "sc_shops.json" in files else S.PRICES.own)):
            code, body, _, head = S.answer()
            self.assertEqual((code, S.answer(head["ETag"])[0]), (200, 304))
            return json.loads(gzip.decompress(body))

    def test_a_shop_has_its_place(self):
        import sc_csr_placedata
        p = S.payload()
        rows = sc_csr_placedata._FILE["rows"]
        at = {(s[1], s[2]): rows[i]["name"] if i >= 0 else None for s, i in zip(p["shops"], p["at"])}
        self.assertEqual(len(p["at"]), len(p["shops"]))
        self.assertLess(sum(v is None for v in at.values()), len(at) * .05)
        self.assertRegex(at["ARC-L1", "Stanton"], r"^ARC-L1 .*Station$")        # the station, not the point in space
        self.assertEqual(S.spots([["Shop", "Nowhere at All", "Stanton"], ["Shop", "Levski", "Stanton"], ["Shop", "Levski", "Nyx"]])[:2], [-1, -1])
        self.assertEqual(rows[S.spots([["Shop", "Levski", "Nyx"]])[0]]["name"], "Levski")

    def test_without_the_prices(self):
        d = self.answer("sc_shops.json")
        self.assertEqual((d["items"], d["shops"], d["from"]), ({}, [], ""))
        self.assertTrue(d["loot"])
        self.assertEqual(self.answer("sc_shops.json", "sc_sources.json")["loot"], [])


class Paid(unittest.TestCase):
    def test_last_purchase_apiece(self):
        ses = lambda day, qty, spend, *shops: {"start": datetime.datetime(2030, 1, day, 9), "item_qty": qty, "item_spend": spend, "shops": {s: 1 for s in shops}}
        got = S.paid([ses(9, {"Gun_A": 2}, {"Gun_A": 90.0}, "s1", "s2"), ses(3, {"Gun_A": 1, "Old_Ship": 1}, {"Gun_A": 60.0, "Old_Ship": 5000.0}, "s1"), ses(4, {"gun_b": 1}, {"gun_b": 0}), {"start": None}], str.upper, {"old_ship": "ship"})
        self.assertEqual(got, {"gun_a": ["2030-01-09", 45, ""], "ship": ["2030-01-03", 5000, "S1"]})     # two shops that day: none is named


@unittest.skipUnless(L.NODE, "needs node")
class Card(unittest.TestCase):
    DATA = {"loot": ["b"], "gives": {"c": ["Wikelo"], "d": ["Contract"]}, "shops": [["Guns", "Rest", "Pyro"], ["<b>", "City", "Nyx"]], "items": {"a": [[0, 40, 10], [1, 50, 0]], "a2": [[1, 30, 0]]}, "from": "UEX", "date": "2030-01-20"}

    def run_js(self, body, data=None):
        return L.page("globalThis.A=()=>({career:{}}); globalThis.currentChannel='LIVE'; globalThis.currentAccount='Pilot'; globalThis.dayShort=s=>['Jan'][s.slice(5,7)-1]+' '+(+s.slice(8,10)); globalThis.bpHas=b=>b[0]==='K'; globalThis.bpStatus=b=>bpHas(b)?['s-ok','Unlocked']:['s-key','Contract Available']; globalThis.dayLong=s=>dayShort(s)+', '+s.slice(0,4); WG.who=currentChannel+'|'+currentAccount; WG.d=%s; WG.loot=new Set(WG.d.loot); %s" % (json.dumps(data or self.DATA), body))

    def test_four_cases(self):
        a, b, c, d, n, own = self.run_js("const bp=[['K','Gun Print','E']]; return [wgHtml('a',[],''),wgHtml('b',[],''),wgHtml('c',[],''),wgHtml('e',bp,''),wgHtml('x',[],''),wgHtml('x',[],'',1)];")
        self.assertRegex(a, r"Guns.*Rest, Pyro.*<b>40</b> aUEC.*Jan 10.*Prices From UEX, Jan 20, 2030")
        self.assertIn("&lt;b&gt;", a)
        self.assertRegex(b, r"Loot.*Possible")
        self.assertRegex(a, r"</div><small class=.wg-f.>Prices From [^<]*</small></section>$")          # below the list, not in what scrolls
        self.assertNotIn("Prices From", b)
        self.assertIn("Wikelo", c)
        self.assertRegex(d, r'data-bp="K".*Blueprint.*Gun Print')
        self.assertIn("Not Known", n)
        self.assertEqual(own, "")                       # a part of one ship nothing is found for
        self.assertNotIn("Only", a + b + c + d + n)

    def test_many_shops(self):
        some, all_ = self.run_js("WG.d.items.m=Array.from({length:9},(_,i)=>[i%2,100+i,0]); WG.paid={m:['2030-01-05',77,'']}; return [wgHtml('m',[],'',0),wgHtml('m',[],'',0,true)];")
        self.assertRegex(some, r"<b>104</b>.*4 More Shop.*You Paid")             # five of them, the rest behind a button
        self.assertNotIn("<b>105</b>", some)
        self.assertRegex(all_, r"<b>108</b>.*You Paid")
        self.assertNotIn("More Shop", all_)

    def test_nearest_or_by_price(self):
        """148 shops for one item: the one in your system could be number 90"""
        at = """SECTIONS.places={}; globalThis.kmText=d=>d+' km'; globalThis.PLC={}; WG.d.at=[0,1]; WG.d.items.m=Array.from({length:9},(_,i)=>[i%2,100+i,0]); WG_BY.near=true; const km=[null,7]; """
        near, unknown, few = self.run_js(at + "globalThis.plMe=()=>({n:'Levski',km:i=>km[i]}); const a=wgHtml('m',[],''); globalThis.plMe=()=>null; const b=wgHtml('m',[],''); return [a,b,wgHtml('a',[],'')];")
        self.assertRegex(near, r"From Levski.*City, Nyx, 7 km.*<b>101</b>.*<b>103</b>.*Rest, Pyro, Other System")
        self.assertRegex(near, r'data-wgby="near" class="on"')
        self.assertRegex(unknown, r'data-wgby="price" class="on".*Your Position Is Not Known.*<b>100</b>.*<b>101</b>')
        self.assertNotIn("data-wgby", few)              # two shops need no order

    def test_you_paid(self):
        a, b = self.run_js("WG.paid={x:['2030-01-05',77,''],a:['2030-01-06',41,'Guns']}; return [wgHtml('x',[],''),wgHtml('a',[],'')];")
        self.assertRegex(a, r"You Paid.*<b>77</b> aUEC.*Jan 5, 2030")
        self.assertNotIn("Not Known", a)
        self.assertRegex(b, r"<b>40</b>.*You Paid.*Guns.*<b>41</b>")

    def test_a_price_without_a_day(self):
        h = self.run_js("WG.d.items.n=[[0,40,null]]; return wgHtml('n',[],'');")
        self.assertRegex(h, r"<b>40</b> aUEC<small class=.s-r.></small>.*Prices From UEX, Jan 20, 2030")

    def test_lowest_price_of_a_row(self):
        self.assertEqual(self.run_js("return [shopLow({c:'a',sk:[['a2','x']]}),shopLow({c:'b',sk:[]}),shopHas({c:'a'}),shopHas({c:'b'}),(WG.d=null,shopLow({c:'a'}))];"), [30, None, True, False, None])

    LIST = """section='items'; IT.sel=null; IT.kind='gun'; const A=IT.d.list.filter(r=>r.k==='gun'), one=A[0], two=A[1]; WG.d.items={[one.c]:[[0,900,0]],[two.c]:[[0,200,0],[1,300,0]]};
      const list=()=>{ secItems(); itTable(); return El('#itT').innerHTML; }; """

    def test_price_in_the_list(self):
        with_, sort, low, none, waits = self.run_js(self.LIST + """const a=list(); IT.sort=IT.cols.length-1; IT.up=true; const b=itSort(A,IT.cols[IT.sort],true).slice(0,3).map(r=>shopLow(r));
          const c=itLow('gun',IT.cols[IT.sort][0]); IT.sort=null; WG.d.items={}; const d=list(); WG.d=null; return [a,b,c,d,list()];""")
        self.assertIn("Price, aUEC", with_)
        self.assertIn(">900<", with_)
        self.assertEqual((sort, low), ([200, 900, None], True))         # cheapest first, no shop last
        self.assertNotIn("Price, aUEC", none + waits)

    def test_filter_for_sale(self):
        some, none, waits, soon = self.run_js(self.LIST + """const f=()=>flOptions('gun',A.map(r=>flRead(IT.d,'gun',r,0))).filter(q=>q[0][0]==='sale').flatMap(q=>q[1].map(w=>w.slice(0,2))), n=A.length;
          const a=f().map(([w,k])=>[w,w==='For Sale'?k:n-k]); WG.d.items={}; const b=f(); WG.d=null; return [a,b,f(),flGroups('soon').some(g=>g[0]==='sale')];""")
        self.assertEqual(some, [["For Sale", 2], ["No Shop Known", 2]])
        self.assertEqual((none, waits, soon), ([], [], False))          # no choice where there is only one


if __name__ == "__main__":
    unittest.main()
