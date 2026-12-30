"""Randomize: three suggestions out of the real list, run in Node."""
import json
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tests")]
import sc_csr_random  # noqa: E402
import sc_csr_shops  # noqa: E402
import test_csr_loadouts as L  # noqa: E402

with open(os.path.join(ROOT, "sc_blueprints.json"), encoding="utf-8") as fh:
    PRINTS = [r["c"] for r in json.load(fh)["rows"] if r.get("c")]
W = {k: v for k, v in sc_csr_shops.payload().items() if k in ("loot", "gives", "items")}
HEAD = sc_csr_random.RANDOM_MODEL_JS + f"""
for(const r of D.list) if(typeof r.m==='number') r.m=D.makers[r.m]||'';
const K=rnKnown(D,{json.dumps(W)},{json.dumps(PRINTS)}), GEAR={{kind:'person',of:'',items:{{}}}}, both=['armor','weapons'], all=['guns','components','paint'], P=[['Default','Factory Paint'],['Red','Red'],['Blue','Blue']];
const roll=(L,o,seed)=>rnThree(D,L,{{known:K,lock:[],paints:P,base:'Default',...o}},rnDice(seed)), at=(L,id)=>(loSlots(D,L).find(s=>s.id===id)||{{}}).cur||'', made=c=>flMaker((D.by[c]||{{}}).m);
"""


def node(js):
    return L.node(HEAD + js)


@unittest.skipUnless(L.NODE, "needs node")
class Gear(unittest.TestCase):
    def test_everything_fits_and_can_be_got(self):
        n, bad, short = node("""const bad=[]; let n=0, short=0;
          for(const style of ['maker','any']) for(let i=0;i<40;i++){ const R=roll(GEAR,{style,change:both},i); if(R.length!==3) short++; for(const {L} of R) for(const s of loSlots(D,L)) if(s.cur){ n++; if(s.bad||s.shut||(s.kind!=='attachment'&&!K.has(s.cur))) bad.push([style,i,s.id,s.cur]); } }
          return [n,bad.slice(0,5),short]""")
        self.assertGreater(n, 1500)
        self.assertEqual((bad, short), ([], 0))

    def test_a_whole_outfit(self):
        full = node("""return [...Array(30).keys()].flatMap(i=>roll(GEAR,{style:'maker',change:both},i)).map(({L})=>['undersuit','core','legs','arms','helmet','p'].every(id=>at(L,id)))""")
        self.assertGreater(sum(full), .9 * len(full))

    def test_one_maker(self):
        makers, bad, same = node("""const bad=[]; let same=0; for(let i=0;i<40;i++){ const R=roll(GEAR,{style:'maker',change:both},i); if(new Set(R.map(r=>r.maker)).size!==3) same++; for(const {L,maker} of R) for(const id of ['core','legs','arms','helmet']) if(!made(at(L,id)).includes(maker)) bad.push([i,maker,id,at(L,id)]); }
          return [rnMakers(D,GEAR,{known:K,lock:[]}),bad.slice(0,5),same]""")
        self.assertGreater(len(makers), 5)
        self.assertIn("Clark Defense Systems", makers)
        self.assertEqual((bad, same), ([], 0))

    def test_a_lock_stays_and_still_fits(self):
        bad, n = node("""const bad=[]; let n=0; for(let i=0;i<40;i++){ const F=roll(GEAR,{style:'any',change:both},i)[0].L; for(const lock of [['core'],['backpack'],['p'],['helmet','a']]) for(const {L} of roll(F,{style:i%2?'any':'maker',change:both,lock},i+500)){ n++;
            for(const id of lock) if(at(L,id)!==at(F,id)) bad.push([i,id]); for(const s of loSlots(D,L)) if(s.cur&&(s.bad||s.shut)) bad.push([i,lock,s.id,s.cur]); } } return [bad.slice(0,5),n]""")
        self.assertEqual(bad, [])
        self.assertGreater(n, 400)

    def test_only_what_is_chosen(self):
        got = node("""const F=roll(GEAR,{style:'any',change:both},3)[0].L, A=roll(F,{style:'any',change:['armor'],lock:['p','s','a']},4), G=roll(F,{style:'maker',change:['weapons']},4), body=['undersuit','core','legs','arms','helmet','backpack'];
          return [A.every(r=>['p','s','a'].every(id=>at(r.L,id)===at(F,id))),G.length,G.every(r=>body.every(id=>at(r.L,id)===at(F,id))),roll(GEAR,{style:'any',change:['weapons']},1).length,roll(F,{style:'any',change:[]},1).length]""")
        self.assertEqual(got, [True, 3, True, 0, 0])           # without a suit nothing holds a weapon


@unittest.skipUnless(L.NODE, "needs node")
class Ship(unittest.TestCase):
    SHIP = "const S={kind:'ship',of:'aegs_gladius',items:{},look:{}}; "

    def test_every_ship(self):
        bad, none = node("""const bad=[], none=[]; for(const c in D.ships){ const S={kind:'ship',of:c,items:{},look:{}}, stock=new Map(loSlots(D,S).map(s=>[s.id,s.cur])), R=roll(S,{change:all},7); if(!R.length) none.push(c);
            for(const {L} of R) for(const s of loSlots(D,L)){ if(s.bad||s.shut&&stock.has(s.id)&&s.cur!==stock.get(s.id)) bad.push([c,s.id,s.cur]); if(s.cur!==stock.get(s.id)&&(!K.has(s.cur)||!['gun','shield','power','cooler','quantum','radar'].includes(s.kind))) bad.push([c,s.id,s.kind,s.cur]); } }
          return [bad.slice(0,6),none.length]""")
        self.assertEqual((bad, none), ([], 0))

    def test_alike_slots_get_the_same(self):
        self.assertEqual(node(self.SHIP + """return [...Array(20).keys()].flatMap(i=>roll(S,{change:['guns','components']},i)).filter(({L})=>{ const T=loSlots(D,L); return T.some(s=>!s.shut&&s.kind!=='rack'&&loAlike(T,s).some(q=>q.cur!==s.cur)); }).length"""), 0)

    def test_parts_of_the_choice_and_locks(self):
        got = node(self.SHIP + """const G=loSlots(D,S).filter(s=>s.kind==='gun'), kinds=R=>[...new Set(R.flatMap(({L})=>loSlots(D,L).filter(s=>s.cur!==s.stock).map(s=>s.kind)))].sort(), one=roll(S,{change:['guns'],lock:[G[0].id]},2);
          return [kinds(roll(S,{change:['guns']},2)),kinds(roll(S,{change:['components']},2)).includes('gun'),one.every(({L})=>at(L,G[0].id)===G[0].cur&&at(L,G[1].id)!==G[1].cur),roll(S,{change:['paint']},2).map(r=>r.L.look.paint).sort(),roll(S,{change:['paint'],lock:['paint']},2).length]""")
        self.assertEqual(got, [["gun"], False, True, ["Blue", "Red"], 0])

    def test_back_to_the_factory_paint(self):
        got = node(self.SHIP + "return roll({...S,look:{paint:'Red'}},{change:['paint']},5).map(r=>r.L.look.paint||null)")
        self.assertEqual(sorted(got, key=str), ["Blue", None])

    def test_the_loadout_itself_stays_and_a_seed_repeats(self):
        got = node(self.SHIP + "const a=JSON.stringify(S), x=JSON.stringify(roll(S,{change:all},9)), y=JSON.stringify(roll(S,{change:all},9)), z=JSON.stringify(roll(S,{change:all},10)); return [JSON.stringify(S)===a,x===y,x!==z]")
        self.assertEqual(got, [True, True, True])

    def test_a_later_lock_goes_into_every_suggestion(self):
        got = node(self.SHIP + """const R=roll(S,{change:all},4), g=loSlots(D,S).find(s=>s.kind==='gun').id, L=R[0].L, o={lock:[g,'paint']}, N=rnWith(D,L,R[1].L,o); return [at(N,g)===at(L,g),(N.look||{}).paint===(L.look||{}).paint,at(R[1].L,g)!==at(L,g),rnWith(D,L,R[1].L,{lock:[]})===R[1].L]""")
        self.assertEqual(got, [True, True, True, True])
        bad = node("""const F=roll(GEAR,{style:'any',change:both},3), bad=[]; for(let i=0;i<30;i++){ const R=roll(GEAR,{style:'any',change:both},i); for(const lock of [['backpack'],['p'],['core']]){ const N=rnWith(D,R[0].L,R[1].L,{lock}); if(N) for(const s of loSlots(D,N)) if(s.cur&&(s.bad||s.shut)) bad.push([i,lock,s.id]); } } return bad.slice(0,3)""")
        self.assertEqual(bad, [])

    def test_what_a_ship_offers(self):
        self.assertEqual(node(self.SHIP + "return [rnParts(D,S,3).map(p=>p[0]),rnParts(D,S,1).map(p=>p[0]),rnParts(D,GEAR,0).map(p=>p[0])]"), [["guns", "components", "paint"], ["guns", "components"], ["armor", "weapons"]])


@unittest.skipUnless(L.NODE, "needs node")
class Page(unittest.TestCase):
    """The panel, on the page's own functions."""
    HEAD = f"""globalThis.CSS={{escape:s=>s}}; WG.d={{loot:[],gives:{{}},items:{{}}}}; WG.p=Promise.resolve(WG.d); RN.known=rnKnown(IT.d,{json.dumps(W)},{json.dumps(PRINTS)}); RN.of=WG.d; section='loadouts';
      const low=()=>El('#hgLow').innerHTML, open=async(kind,of)=>{{ LO.list=[]; loUse({{id:'abcdef01',name:'Mine',kind,of:of||'',items:{{}}}}); LO.view='one'; if(of) HG.paints[of]={{look:'Default',paints:[['Default','Default'],['Red','Red Livery'],['Blue','Blue Livery']],pics:[]}}; await rnOpen(); }}; """

    def test_a_ship(self):
        got = L.page(self.HEAD + "await open('ship','aegs_gladius'); const h=low(), n=(h.match(/data-rnw=/g)||[]).length, shown=(h.match(/>Shown</g)||[]).length, items=Object.keys(LO.cur.items).length, dirty=loDirty(), saved=LO.list.length; await 0; return [n,shown,items>0,dirty,saved,/Roll Again/.test(h),/Style/.test(h),/Paint</.test(h)]")
        self.assertEqual(got, [3, 1, True, True, 0, True, False, True])

    def test_back_one_and_undo(self):
        got = L.page(self.HEAD + "await open('ship','aegs_gladius'); const a=JSON.stringify(LO.cur.items); rnRoll(); const b=JSON.stringify(LO.cur.items); rnBack(); const c=JSON.stringify(LO.cur.items); rnBack(); const d=Object.keys(LO.cur.items).length; loUndo(); return [a!==b,a===c,d,JSON.stringify(LO.cur.items)===a,RN.rolls.length]")
        self.assertEqual(got, [True, True, 0, True, 0])

    def test_gear(self):
        got = L.page(self.HEAD + "await open('person'); const h=El('#content').innerHTML, m=RN.rolls[0].three.map(t=>t.maker), at=k=>(LO.cur.items[k]||{}).c; RN.lock.add('core'); const c=at('core'); for(let i=0;i<4;i++) rnRoll(); return [new Set(m).size,/Style/.test(h),/One Maker/.test(h),h.includes(esc(m[0])),at('core')===c]")
        self.assertEqual(got, [3, True, True, True, True])

    def test_titles_tell_them_apart(self):
        head = self.HEAD + "const T=()=>[...El('#hgLow').innerHTML.matchAll(/<h2 class=.s-cutoff. title=\"([^\"]*)/g)].map(m=>m[1]), G=()=>[...El('#content').innerHTML.matchAll(/<h2 class=.s-cutoff. title=\"([^\"]*)/g)].map(m=>m[1]); "
        got = L.page(head + "await open('ship','aegs_gladius'); RN.lock.add('paint'); const n=[]; for(let i=0;i<12;i++){ rnRoll(); n.push(new Set(T()).size); } return [Math.min(...n)>1,T().includes('Factory Paint')]")
        self.assertEqual(got, [True, False])
        got = L.page(head + "await open('person'); RN.style='any'; const n=[]; for(let i=0;i<12;i++){ rnRoll(); n.push(new Set(G()).size); } RN.lock.add('core'); for(let i=0;i<12;i++){ rnRoll(); n.push(new Set(G()).size); } return Math.min(...n)>1")
        self.assertTrue(got)

    def test_no_half_sum_of_damage(self):
        got = L.page(self.HEAD + "await open('ship','aegs_gladius'); const D=loD(), bad=[]; let no=0; for(let i=0;i<40;i++){ rnRoll(); for(const g of RN.rolls[RN.rolls.length-1].three){ const q=rnSay(D,g.L,'',rnO(D,g.L)), all=loSlots(D,g.L).filter(s=>s.kind==='gun'&&s.cur).every(s=>itDps(D.spec(s.cur))!=null); if(!all) no++; if(all!==/\\/s$/.test(q.r)) bad.push(q.r); } } return [bad.length,no>0]")
        self.assertEqual(got, [0, True])

    def test_another_loadout_starts_without_it(self):
        got = L.page(self.HEAD + "await open('ship','aegs_gladius'); const a=rnOn(); loUse({id:'abcdef02',name:'Other',kind:'ship',of:'aegs_gladius',items:{}}); const b=rnOn(); loDraw(); return [a,b,/Roll Again/.test(low())]")
        self.assertEqual(got, [True, False, False])

    def test_names_stay_text(self):
        h = L.page(self.HEAD + "for(const r of IT.d.list){ r.n=EVIL; r.m=EVIL; r.sk=r.sk.map(q=>[q[0],EVIL]); } HG.paints.aegs_gladius=null; await open('ship','aegs_gladius'); HG.paints.aegs_gladius.paints=[['Default',''],[EVIL,EVIL]]; rnRoll(); const a=low(); await open('person'); return a+El('#content').innerHTML")
        self.assertIn("Roll Again", h)
        p = L.Handlers()
        p.feed(h)
        self.assertLessEqual(p.on, {"picOk(this)", "this.remove()"})


class Shipped(unittest.TestCase):
    def test_in_the_exe_and_without_colors_of_its_own(self):
        with open(os.path.join(ROOT, "csr.spec"), encoding="utf-8") as fh:
            self.assertIn('"sc_csr_random"', fh.read())
        self.assertNotRegex(sc_csr_random.RANDOM_CSS, r"#[0-9a-fA-F]{3,8}\b")


if __name__ == "__main__":
    unittest.main()
