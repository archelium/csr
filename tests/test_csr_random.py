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


if __name__ == "__main__":
    unittest.main()
