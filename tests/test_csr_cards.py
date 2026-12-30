"""The card view of the Catalog: the same rows as the list."""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tests")]
import sc_csr_cards  # noqa: E402
import test_csr_loadouts as L  # noqa: E402


@unittest.skipUnless(L.NODE, "needs node")
class Cards(unittest.TestCase):
    SETUP = """section='items'; IT.sel=null; globalThis.shipsOf=()=>({list:[]}); El('#itF').id='itF'; globalThis.window=globalThis; const rows=()=>[...El('#itT').innerHTML.matchAll(/data-item="([^"]+)"/g)].map(m=>m[1]), seen=()=>El('#itT').innerHTML;
      const both=(k,f)=>{ IT.kind=k; IT.sort=null; IT.q=''; if(f) f(); CD.on={}; secItems(); const a=rows(); CD.on={[k]:1,all:1}; itTable(); return [a,rows()]; }; """

    def test_the_same_rows_in_the_same_order(self):
        for kind, n in (("ship", 200), ("armor", 430), ("gun", 100), ("weapon", 40), ("soon", 20), ("life", 5)):
            a, b = L.page(self.SETUP + f"return both('{kind}')")
            self.assertEqual(a, b, kind)
            self.assertGreater(len(a), n, kind)
        a, b = L.page(self.SETUP + "return both('gun',()=>{ FL.s['items gun']={size:['S3']}; IT.sort=2; IT.up=true; })")
        self.assertEqual(a, b)
        a, b = L.page(self.SETUP + "return both('gun',()=>{ IT.q='shield'; })")
        self.assertEqual(a, b)
        self.assertTrue(a)

    def test_the_value_is_the_one_it_is_sorted_by(self):
        got = L.page(self.SETUP + "both('weapon'); const a=seen(); IT.sort=3; IT.up=false; itTable(); const b=seen(); IT.sort=-1; itTable(); return [a,b,seen()]")
        self.assertIn("<small>Peak Damage</small>", got[0])
        self.assertIn("<small>Magazine</small>", got[1])
        self.assertIn("<small>Peak Damage</small>", got[2])
        self.assertIn('data-cds="descending"><button type="button" data-itc="3"', got[1])
        self.assertIn("width:100.0%", got[1])

    def test_pictures_wait_until_they_are_near(self):
        a, s = L.page(self.SETUP + "both('armor'); const a=seen(); both('ship'); return [a,seen()]")
        self.assertGreater(a.count("<img"), 400)
        self.assertEqual((a.count("data-src="), a.count(" src=")), (a.count("<img"), 0))       # cdNear() asks for them
        self.assertIn("&s=960", a)
        self.assertNotIn("&s=960", s)              # ships don't have that size

    def test_a_kind_remembers_its_view(self):
        self.assertEqual(L.page(self.SETUP + "CD.on={gun:1}; const v=k=>{ IT.kind=k; IT.sort=null; secItems(); return seen().includes('cd-g'); }; return [v('gun'),v('ship'),v('gun')]"), [True, False, True])
        self.assertEqual(L.page(self.SETUP + "const g=globalThis.localStorage.getItem; const r=['nonsense','[1]','null','{\"gun\":1}'].map(x=>{ CD.on=null; globalThis.localStorage.getItem=()=>x; return cdOn('gun'); }); return r"), [False, False, False, True])

    def test_names_stay_text(self):
        h = L.page(self.SETUP + "for(const r of IT.d.list) if(r.k==='gun'){ r.n=EVIL; r.m=EVIL; } both('gun'); return seen()")
        self.assertNotIn("<img src=x", h)
        p = L.Handlers()
        p.feed(h)
        self.assertLessEqual(p.on, {"picOk(this)", "this.remove()"})

    def test_bars(self):
        self.assertEqual(L.page("return [cdBar(5,[5,10,0]),cdBar(-90,[-90,-45,10],1),cdBar(10,[-90,-45,10],1),cdBar(0,[-50,50]),cdBar(null,[1]),cdBar(10,[-10,0,10]),cdHead('Boost, m/s'),cdHead('Magazine')]"),
                         [.5, 1, 0, 0, 0, 1, ["Boost", "m/s"], ["Magazine", ""]])


class Shipped(unittest.TestCase):
    def test_in_the_exe_and_without_colors_of_its_own(self):
        with open(os.path.join(ROOT, "csr.spec"), encoding="utf-8") as fh:
            self.assertIn('"sc_csr_cards"', fh.read())
        self.assertNotRegex(sc_csr_cards.CARDS_CSS, r"#[0-9a-fA-F]{3,8}\b")


if __name__ == "__main__":
    unittest.main()
