"""The filters of the Catalog and of Loadouts, run in Node on the real list."""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.join(ROOT, "tests")]
import test_csr_loadouts as L  # noqa: E402

# the rows of a kind, what they say, and the choices as {group: {word: hits}}
OF = """for(const r of D.list) r.m=D.makers[r.m]||''; for(const c in D.ships){ const [n,m,x]=D.ships[c]; if(!D.edOf[c]||D.edOf[c]===c) D.list.push({c,n,m,x,sk:[],k:'ship'}); }
const rows=k=>D.list.filter(r=>k==='armor'?FL_PIECE[r.k]:r.k===k), read=k=>rows(k).map(r=>flRead(D,k,r)), left=(k,c)=>rows(k).filter(r=>flPass(flRead(D,k,r),c));
const opts=(k,c)=>Object.fromEntries(flOptions(k,read(k),c).map(([g,O])=>[g[0],Object.fromEntries(O.map(q=>[q[0],q[1]]))]));
"""


def node(js):
    return L.node(OF + js)


@unittest.skipUnless(L.NODE, "needs node")
class Model(unittest.TestCase):
    def test_what_the_user_asked_for(self):
        a, t, g, s, w, m = node("return ['armor','attachment','gun','ship','weapon','missile'].map(k=>opts(k))")
        self.assertEqual(list(a["weight"])[:4], ["Light", "Medium", "Heavy", "Super Heavy"])
        self.assertEqual(list(a["piece"]), ["Helmet", "Core", "Arms", "Legs", "Undersuit", "Backpack"])
        self.assertEqual(list(t["size"]), ["S1", "S2", "S3"])
        self.assertEqual(list(t["slot"]), ["Optic", "Barrel", "Underbarrel"])
        self.assertEqual(list(t["zoom"]), ["1x", "2x", "3x", "4x", "8x", "16x"])
        self.assertTrue({"Cannon", "Repeater", "Gatling", "Scattergun"} <= set(g["type"]))
        self.assertEqual(list(m["size"])[:3] + list(m["size"])[-1:], ["S1", "S2", "S3", "S12"])      # by number
        self.assertEqual(list(g["size"]), [f"S{n}" for n in range(1, 10)])          # one gun of S8 and of S9, still a choice
        self.assertEqual(list(s["size"]), ["Small", "Medium", "Large", "Capital"])
        self.assertEqual(list(s["kind"]), ["Ship", "Snub", "Ground Vehicle"])
        self.assertTrue({"Pistol", "SMG", "LMG", "Shotgun", "Sniper Rifle"} <= set(w["type"]))

    def test_a_single_hit_has_no_button(self):
        bad = node("return Object.keys(FL_GROUPS).flatMap(k=>Object.entries(opts(k)).flatMap(([g,O])=>Object.entries(O).filter(([w,n])=>n<2&&!['Super Heavy','S8','S9'].includes(w)).map(q=>[k,g,...q])))")
        self.assertEqual(bad, [])
        self.assertEqual(node("return opts('helmet').weight['Super Heavy']"), 1)

    def test_the_number_is_what_a_click_leaves(self):
        """with a filter set, every number on a button is the length of the list after it alone is chosen in its group"""
        bad = node("""const B=[]; for(const [k,c] of [['gun',{size:['S3'],type:['Cannon']}],['armor',{weight:['Heavy']}],['attachment',{slot:['Optic'],size:['S1','S2']}],['ship',{size:['Medium']}]])
          for(const [g,O] of Object.entries(opts(k,c))) for(const [w,n] of Object.entries(O)){ const m=left(k,{...c,[g]:[w]}).length; if(m!==n) B.push([k,g,w,n,m]); } return B""")
        self.assertEqual(bad, [])

    def test_words_add_up_and_groups_narrow(self):
        a, b, both, two = node("return [{size:['S3']},{size:['S4']},{size:['S3','S4']},{size:['S3','S4'],type:['Cannon']}].map(c=>left('gun',c).length)")
        self.assertEqual(both, a + b)
        self.assertTrue(0 < two < both)

    def test_a_chosen_word_stays_when_nothing_is_left(self):
        got = node("return opts('attachment',{slot:['Barrel'],zoom:['4x']})")
        self.assertEqual(got["zoom"]["4x"], 0)

    def test_only_types_of_the_slot(self):
        got = node("return opts('attachment',{slot:['Underbarrel']})")
        self.assertEqual(set(got["type"]), {"Flashlight", "Laser Pointer"})
        self.assertNotIn("zoom", got)

    def test_one_choice_per_maker(self):
        """other spellings of a maker are the same choice, a part by two makers is found under both"""
        got, made, both = node("return [Object.keys(FL_GROUPS).flatMap(k=>Object.keys(opts(k).maker||{})),D.makers,flMaker('Vanduul / Esperia')]")
        self.assertEqual(both, ["Vanduul", "Esperia"])
        old, new = node("return [Object.keys(FL_MADE),Object.values(FL_MADE)]")
        self.assertEqual(set(got) & set(old), set())
        self.assertEqual((set(old) | set(new)) - set(made), set())        # every spelling is one the game has
        self.assertEqual(len({m.lower() for m in got}), len(set(got)))
        rsi = node("return ['RSI','Roberts Space Industries'].map(m=>rows('gun').concat(rows('quantum'),rows('power')).filter(r=>r.m===m).length).concat(['gun','quantum','power'].map(k=>left(k,{maker:['Roberts Space Industries']}).length).reduce((a,b)=>a+b))")
        self.assertGreaterEqual(rsi[2], rsi[0] + rsi[1])
        self.assertGreater(rsi[0], 0)

    def test_vehicles_have_no_size(self):
        self.assertEqual(node("return left('ship',{kind:['Ground Vehicle'],size:['Small','Medium','Large','Capital']}).length"), 0)

    def test_buttons_or_menus(self):
        got = node("const f=(was,w,r,key='a')=>flMenus(was,key,w,()=>r), m={key:'a',w:900,menus:true}, b={key:'a',w:900,menus:false}; return [f(null,900,2),f(null,900,3),f(m,900,1),f(m,912,1),f(m,1100,1),f(m,900,1,'b'),f(b,900,3),f(null,0,9),f(m,0,9)]")
        self.assertEqual(got, [False, True, True, True, False, False, True, False, False])

    def test_nothing_known_nothing_shown(self):
        self.assertEqual(node("return [flOptions('gun',[]),flOptions('nothing',[]),flPass({},{size:['S1']}),flSet({size:[]})]"), [[], [], True, False])


@unittest.skipUnless(L.NODE, "needs node")
class Page(unittest.TestCase):
    SETUP = "section='items'; IT.sel=null; globalThis.shipsOf=()=>({list:[]}); const n=()=>(El('#itT').innerHTML.match(/<tr data-item/g)||[]).length, bar=()=>El('#itF').innerHTML; "

    def test_catalog(self):
        got = L.page(self.SETUP + "IT.kind='gun'; secItems(); const a=[n(),bar()]; FL.s['items gun']={size:['S3'],type:['Cannon']}; itTable(); const b=[n(),bar()]; IT.q='m5a'; itTable(); const c=[n(),bar(),El('#itFind').placeholder]; FL.s={}; itTable(); const d=n(); IT.q='shield'; itTable(); const e=[n(),bar()]; IT.q='a'; itTable(); return [a,b,c,d,e,n(),bar()]")
        (n0, b0), (n1, b1), (n2, b2, hint), n3, (n4, b4), n5, mixed = got
        self.assertNotIn("Reset", b0)
        self.assertIn(f"{n1} of {n0}", b1)
        self.assertIn('data-flw="S3" aria-pressed="true"', b1)
        self.assertEqual((n2, hint), (1, "Search in Ship Guns"))
        self.assertGreaterEqual(n3, n2)
        self.assertGreater(n4, 0)                # the title of a kind finds its things, with their filters
        self.assertIn("data-fl", b4)
        self.assertGreater(n5, n4)
        self.assertEqual(mixed, "")              # several kinds, nothing to filter by

    def test_menus_have_the_same_choices(self):
        got = L.page(self.SETUP + "IT.kind='gun'; FL.s['items gun']={size:['S3'],type:['Cannon']}; El('#itF').id='itF'; secItems(); const on=FL.on.itF, words=h=>[...h.matchAll(/data-fl=\"(\\w+)\" data-flw=\"([^\"]+)\" aria-pressed=\"(\\w+)\"[^>]*>(?:<u><.u><span class=.s-cutoff.>)?[^<]*(?:<.span>)?<small>(\\d+)/g)].map(m=>m.slice(1).join()); FL.open='maker'; const a=words(flHtml(on.L,on.n,on.all,true,false)), b=on.L.flatMap(([g])=>{ FL.open=g[0]; return words(flHtml(on.L,on.n,on.all,true,true)); }); FL.open=''; return [a,b,flHtml(on.L,on.n,on.all,true,true)]")
        self.assertGreater(len(got[0]), 15)
        self.assertEqual(sorted(got[0]), sorted(got[1]))
        self.assertIn("<b>Cannon</b>", got[2])            # chosen, and said in the closed menu

    def test_all_armor(self):
        got = L.page(self.SETUP + "IT.kind='armor'; FL.s['items armor']={weight:['Super Heavy']}; secItems(); return [n(),El('#itT').innerHTML]")
        self.assertEqual(got[0], 2)              # BUL-H4: the helmet, and the suit with its other look
        self.assertIn(">Piece<", got[1])
        self.assertIn("<small>Helmet</small>", got[1])

    def test_a_name_stays_text(self):
        got = L.page(self.SETUP + "IT.kind='gun'; for(const r of IT.d.list) if(r.k==='gun') r.m=EVIL; FL.open='maker'; FL.s['items gun']={maker:[EVIL]}; secItems(); return bar()")
        self.assertIn("&lt;img src=x", got)
        self.assertNotIn("<img src=x", got)

    def test_ships_of_loadouts(self):
        got = L.page("section='loadouts'; globalThis.shipsOf=()=>({list:[]}); LO.at=Date.now(); LO.cmp=null; LO.list=[{id:'a1',name:'Mine',kind:'ship',of:'aegs_gladius',items:{}}]; FL.s['lo ship']={size:['Capital']}; const n=()=>{ loBody(); const h=El('#loBody').innerHTML; return [(h.match(/data-loship/g)||[]).length,h.indexOf('data-loc')>h.indexOf('data-loship'),!!El('#loF').innerHTML]; }; LO.every=true; const a=n(); LO.every=false; return [a,n()]")
        self.assertTrue(0 < got[0][0] < 12)
        self.assertEqual(got[0][1:], [False, True])              # the filters, and no card per loadout below the ships
        self.assertGreater(got[1][0], 100)                       # without All Ships there are no filters
        self.assertEqual(got[1][1:], [False, False])

    def test_places_are_kept_apart(self):
        got = L.page("FL.s={'items gun':{size:['S3']},'lo ship':{size:['Small']},'items ship':{size:[]}}; const a=flKept('items'); flPut('items',{'items armor':{weight:['Light']}}); return [a,FL.s]")
        self.assertEqual(got, [{"items gun": {"size": ["S3"]}}, {"lo ship": {"size": ["Small"]}, "items armor": {"weight": ["Light"]}}])


if __name__ == "__main__":
    unittest.main()
