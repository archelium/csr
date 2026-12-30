"""Loadouts: changes wait for Save, nothing is lost and nothing is saved on its own. The page's own functions in Node."""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT, os.path.dirname(os.path.abspath(__file__))]
import test_csr_loadouts as T  # noqa: E402

# a browser's storage, a server that answers, and what was asked
START = r"""
const STORE={}; globalThis.localStorage={getItem:k=>STORE[k]??null,setItem(k,v){ STORE[k]=String(v); },removeItem(k){ delete STORE[k]; }};
const SENT=[]; let ANSWER={ok:true}; globalThis.FETCH=(u,o)=>{ if(o&&o.body) SENT.push(JSON.parse(o.body)); return Promise.resolve({json:()=>Promise.resolve(ANSWER)}); };
const ASKED=[]; sureAsk=(o,run,no,alt)=>{ ASKED.push({o,run,no,alt}); }; const NAMED=[]; loAskName=(t,n,go,no)=>{ NAMED.push({t,n,go,no}); };
HG.paints.anvl_asgard={}; HG.paints.orig_m80={}; const later=()=>new Promise(r=>setImmediate(()=>setImmediate(r))), text=()=>loStateText();
const G='hardpoint_weapon_top_left_1/hardpoint_class_2', gun=i=>{ HG.pick=G; HG.who=''; const s=loSlots(IT.d,loKnown(LO.cur)).find(s=>s.id===G), C=loChoices(IT.d,s).filter(r=>r.c!==s.stock); hgPut(C[i||0].c); };
const OLD={id:'savedone',name:'Night Run',kind:'ship',of:'anvl_asgard',game:'4.8',changed:5,items:{},look:{}};
"""


def page(js):
    # the page declares them as functions, the test puts its own in their place
    return T.page(START + js)


@unittest.skipUnless(T.NODE, "needs node")
class Saving(unittest.TestCase):
    def test_a_ship_left_untouched_is_neither_saved_nor_kept(self):
        self.assertEqual(page("loNew('ship','anvl_asgard'); loPage(); return [loDirty(),text(),SENT.length,Object.keys(STORE).length,loHold(()=>{}),LO.list.length];"), [False, "", 0, 0, False, 0])

    def test_a_change_waits_for_save_and_is_kept(self):
        a = page("loNew('ship','anvl_asgard'); gun(); const id=LO.cur.id; return [loDirty(),text(),SENT.length,loKept()[id].items[G].c===LO.cur.items[G].c,LO.list.length];")
        self.assertEqual(a, [True, "1 Change Not Saved", 0, True, 0])

    def test_back_to_what_it_was_is_no_change(self):
        self.assertEqual(page("LO.list=[OLD]; loOpen('savedone'); gun(); const on=loDirty(); loUndo(); return [on,loDirty(),text(),Object.keys(loKept()).length];"), [True, False, "", 0])

    def test_the_first_save_asks_for_a_name(self):
        a = page("loNew('ship','anvl_asgard'); gun(); loSaveGo(); const q=NAMED[0], n=SENT.length; q.go('Bunker Runs'); await later(); return [q.n,n,SENT[0].do,SENT[0].loadout.name,LO.list.length,loDirty(),Object.keys(loKept()).length];")
        self.assertEqual(a, ["anvl_asgard", 0, "save", "Bunker Runs", 1, False, 0])

    def test_a_named_one_and_a_saved_one_are_saved_right_away(self):
        self.assertEqual(page("loNew('ship','anvl_asgard'); LO.cur={...LO.cur,name:'Mine'}; loTouch(); loSaveGo(); await later(); gun(); loSaveGo(); await later(); return [NAMED.length,SENT.length,loDirty()];"), [0, 2, False])

    def test_not_saved_stays_kept_and_says_so(self):
        a = page("LO.list=[OLD]; loOpen('savedone'); gun(); ANSWER={ok:false,error:'Not saved. The file could not be written.'}; let went=0, no=0; loSaveGo(()=>went++,()=>no++); await later(); return [went,no,loDirty(),LO.err,!!loKept().savedone];")
        self.assertEqual(a, [0, 1, True, "Not saved. The file could not be written.", True])

    def test_what_changes_during_the_save_stays_unsaved(self):
        self.assertEqual(page("LO.list=[OLD]; loOpen('savedone'); gun(0); const p=loSave(); gun(1); await p; return [loDirty(),!!loKept().savedone,LO.list[0].items[G].c===LO.cur.items[G].c];"), [True, True, False])

    def test_leaving_asks_save_discard_or_cancel(self):
        a = page("LO.list=[OLD]; let went=0, no=0; const go=()=>went++; loOpen('savedone'); gun(); const h=loHold(go,()=>no++), q=ASKED[0]; q.no(); const c=[went,no,loDirty()]; q.alt(); const d=[went,loDirty(),Object.keys(loKept()).length,LO.cur.items]; gun(); loHold(go); ASKED[1].run(); await later(); return [h,q.o.t,q.o.n,q.o.go,q.o.mid,c,d,[went,loDirty(),SENT.length]];")
        self.assertEqual(a, [True, "Save Changes?", "Night Run", "Save", "Discard", [0, 1, True], [1, False, 0, {}], [2, False, 1]])

    def test_a_new_one_is_gone_after_discard(self):
        self.assertEqual(page("loNew('ship','anvl_asgard'); gun(); loDiscard(); return [LO.view,LO.cur,Object.keys(loKept()).length,LO.list.length];"), ["", None, 0, 0])

    def test_after_a_crash_it_is_still_there(self):
        a = page("LO.list=[OLD]; loOpen('savedone'); gun(); const c=LO.cur.items[G].c; loNew('ship','anvl_asgard'); gun(1); const id=LO.cur.id; Object.assign(LO,{cur:null,view:''}); LO.pop='anvl_asgard'; loBody(); const h=El('#loBody').innerHTML.split('lo-pop')[1]; loOpen('savedone'); const s=[LO.cur.items[G].c===c,text()]; loOpen(id); return [h.split('Not Saved').length-1,s,text(),loDirty(),h.includes('data-loc=\"'+id)];")
        self.assertEqual(a, [2, [True, "1 Change Not Saved"], "Not Saved", True, True])

    def test_an_old_loadout_is_not_a_change(self):
        self.assertEqual(page("LO.list=[{...OLD,extra:{x:1}}]; loOpen('savedone'); const a=loDirty(); gun(); await loSave(); return [a,SENT[0].loadout.extra];"), [False, {"x": 1}])

    def test_a_copy_takes_the_changes_and_leaves_the_original(self):
        a = page("LO.list=[OLD]; loOpen('savedone'); gun(); const L={...LO.cur,id:hgId(),name:'Night Run 2'}; loForget(LO.cur.id); loUse(L,''); loTouch(); return [text(),Object.keys(loKept()).length,!!loKept().savedone,LO.list[0].items];")
        self.assertEqual(a, ["Not Saved", 1, False, {}])

    def test_what_is_kept_is_checked(self):
        bad = "{a:{id:'a',kind:'ship'},okay01:{id:'okay01',kind:'person',name:'G',of:'',items:{core:{c:'x'}}},wrong1:{id:'other',kind:'ship',name:'n',of:'x',items:{}},items1:{id:'items1',kind:'person',name:'n',of:'',items:{core:null}}}"
        self.assertEqual(page(f"return [Object.keys(loSane({bad})),loSane(null),loSane([1])];"), [["okay01"], {}, {}])
        self.assertEqual(page("STORE[LO_KEEP]='{broken'; return loKept();"), {})

    def test_how_many_changes(self):
        a = page("const A={name:'A',kind:'ship',of:'anvl_asgard',items:{},look:{}}, P=loSlots(IT.d,A).find(s=>s.ids.length>1&&!s.shut), B={...A,name:'B',look:{paint:'x'},items:Object.fromEntries(P.ids.map(i=>[i,{c:''}]))}; return [loDiff(IT.d,A,A),loDiff(IT.d,A,B),loDiff(IT.d,B,A)];")
        self.assertEqual(a, [0, 3, 3])

    def test_rename_from_the_list(self):
        self.assertEqual(page("LO.at=Date.now(); LO.list=[OLD]; loRename('savedone'); NAMED[0].go('Day Run'); await later(); return [NAMED[0].n,SENT[0].loadout.name,LO.list[0].name,Object.keys(loKept()).length];"), ["Night Run", "Day Run", "Day Run", 0])


@unittest.skipUnless(T.NODE, "needs node")
class Start(unittest.TestCase):
    def test_from_another_page_it_opens_what_you_have(self):
        """Loadouts on a ship's page: a new one without any, the only one at once, else the popup with yours. An edition belongs to its ship"""
        a = page("LO.list=[]; await loShip('anvl_asgard'); const n=[LO.view,(LO.cur||{}).of,LO.pop||'']; Object.assign(LO,{list:[OLD],view:'',cur:null}); await loShip(OLD.of); n.push(LO.view,LO.cur.id); Object.assign(LO,{list:[OLD,{...OLD,id:'savedtwo',name:'Two'}],view:'',cur:null}); await loShip(OLD.of); return [n,LO.view,LO.cur,LO.pop===loFamily(OLD.of),El('#loBody').innerHTML.includes('lo-pop')];")
        self.assertEqual(a, [["one", "anvl_asgard", "", "one", "savedone"], "", None, True, True])

    TWO = "LO.list=[OLD,{...OLD,id:'savedtwo',name:'Two',changed:9},{id:'gearsone',name:'Suit',kind:'person',of:'',items:{},changed:3}]; const go=()=>{ loBody(); return El('#loBody').innerHTML; }; "

    def test_every_ship_stands_there_once(self):
        a = page(self.TWO + "const h=go(); LO.every=true; return [h,go()];")
        for h in a:
            self.assertEqual(h.count('data-loship="anvl_asgard"'), 1)
            self.assertNotIn("data-loc=", h)                # no card per loadout
        self.assertIn("2 Loadout", a[0])
        self.assertEqual(a[0].count('data-loship="gear"'), 1)
        self.assertLess(a[0].index('data-loship="anvl_asgard"'), a[0].index('data-loship="gear"'))

    def test_the_popup_has_the_newest_first(self):
        h = page(self.TWO + "LO.pop='anvl_asgard'; const h=go(); LO.popm='savedone'; return [h,go()];")
        menu = h[0].split('class="lo-pop"')[1]
        self.assertLess(menu.index('data-loc="savedtwo"'), menu.index('data-loc="savedone"'))
        self.assertIn('data-lofresh="anvl_asgard"', menu)
        self.assertNotIn("data-lodel", menu)
        self.assertIn('data-lodel="savedone"', h[1])
        self.assertIn('data-loname="savedone"', h[1])
        self.assertNotIn('data-lodel="savedtwo"', h[1])

    def test_the_gear_works_the_same_way(self):
        a = page(self.TWO + "LO.pop='gear'; const h=go(); LO.worn={core:{c:Object.keys(IT.d.by).find(c=>IT.d.by[c].x&&IT.d.by[c].x.k==='armor')}}; return [h,go()];")
        self.assertIn('data-loc="gearsone"', a[0])
        self.assertIn('data-lofresh="gear"', a[0])
        self.assertNotIn('data-lo="worn"', a[0])
        self.assertIn('data-lo="worn"', a[1])

    def test_a_name_is_found_and_opens_directly(self):
        a = page(self.TWO + "LO.list.push({...OLD,id:'plainone',name:IT.d.by.anvl_asgard.n+' 2'}); LO.find='night'; const n=go(); LO.find=IT.d.by.anvl_asgard.n.toLowerCase(); const s=go(); LO.find='zzz'; return [n,s,go()];")
        self.assertIn('data-loc="savedone"', a[0])
        self.assertNotIn("data-loship", a[0])
        self.assertIn('data-loship="anvl_asgard"', a[1])
        self.assertNotIn('data-loc="plainone"', a[1])       # it only has the ship's name, it is behind the ship
        self.assertIn("Nothing Found", a[2])

    def test_compare_two_with_the_same_popup(self):
        a = page(self.TWO + "LO.cmp=[]; const all=go(); LO.pop='anvl_asgard'; LO.cmp=['savedone']; return [all,go()];")
        self.assertIn('data-loship="gear"', a[0])
        self.assertNotIn('data-loship="gear"', a[1])        # a ship was picked first
        self.assertIn('aria-pressed="true"', a[1])
        self.assertNotIn("data-lofresh", a[1])
        self.assertNotIn("data-lomenu", a[1])

    def test_a_ship_that_is_gone_keeps_its_card(self):
        h = page("LO.list=[{...OLD,of:'xxxx_gone',name:'Old Friend'}]; loBody(); return El('#loBody').innerHTML;")
        self.assertIn('data-loship="xxxx_gone"', h)
        self.assertIn("Old Friend", h)

    def test_names_stay_text(self):
        h = page("LO.list=[{...OLD,name:EVIL}]; LO.pop='anvl_asgard'; LO.popm='savedone'; loBody(); const a=El('#loBody').innerHTML; LO.pop=''; LO.find='onerror'; loBody(); return [a,El('#loBody').innerHTML];")
        for x in h:
            self.assertIn("&lt;img src=x", x)
            self.assertNotIn("<img src=x", x)


@unittest.skipUnless(T.NODE, "needs node")
class Bars(unittest.TestCase):
    def test_short_only_when_worse_than_stock(self):
        self.assertEqual(page("return [loPower(5,5),loPower(-1,5),loPower(-16,-16),loPower(-2,-4),loPower(-5,-4),loPower(0,3)].map(p=>[p.t,p.w]);"),
                         [["5 Left", False], ["1 Short", True], ["As Stock", False], ["Better Than Stock", False], ["5 Short", True], ["0 Left", False]])

    def test_no_ship_is_warned_about_its_stock_parts(self):
        a = page("return Object.keys(IT.d.ships).filter(of=>{ const R=loStats(IT.d,{kind:'ship',of,items:{}}), h=loBars(R,R); return /class=\"w\"|s-bad|NaN|undefined|null/.test(h); });")
        self.assertEqual(a, [])

    def test_every_number_is_still_there(self):
        a = page("LO.more=true; LO.cur={...OLD}; LO.base=loKey(LO.cur); LO.view='one'; HG.pick=''; loPage(); const h=El('#hgLow').innerHTML; return loStats(IT.d,LO.cur).map(r=>r.n).filter(n=>!h.includes(`>${n}</span>`)).concat(loCards(loStats(IT.d,LO.cur)).map(c=>c[0]).filter(t=>!h.includes(t.replace('&','&'))));")
        self.assertEqual(a, [])


@unittest.skipUnless(T.NODE, "needs node")
class Steps(unittest.TestCase):
    ME = "LO.at=Date.now(); globalThis.requestAnimationFrame=()=>{}; loNew('person'); const S=()=>loSlots(IT.d,LO.cur), low=()=>{ LO.view='one'; loPage(); return El('#content').innerHTML; }; "

    def test_where_each_step_starts(self):
        a = page(self.ME + "const f=k=>gsFirst(S(),k), e=GS.map(g=>f(g[0])); LO.cur=gsPut(IT.d,LO.cur,gsSets(IT.d)[0]); return [e,GS.map(g=>f(g[0]))];")
        self.assertEqual(a[0], [None, "undersuit", None, None, None])
        self.assertEqual(a[1][:3], [None, "undersuit", "p"])

    def test_every_set_goes_on_whole(self):
        a = page(self.ME + "const R=gsSets(IT.d), E={kind:'person',of:'',items:{}}; return [R.length,R.filter(s=>{ const N=gsPut(IT.d,E,s); return !gsWorn(N,s)||loSlots(IT.d,N).some(q=>q.bad)||Object.keys(N.items).length!==Object.keys(s.p).length; }).map(s=>s.n),R.filter(s=>new Set(['helmet','core','arms','legs'].map(k=>IT.d.by[s.p[k]].m)).size>1).map(s=>s.n)];")
        self.assertGreater(a[0], 200)
        self.assertEqual(a[1], [])
        self.assertEqual(a[2], [])                          # one maker for all four pieces

    def test_a_set_keeps_what_it_does_not_bring(self):
        a = page(self.ME + "const R=gsSets(IT.d), s=R.find(s=>!s.p.undersuit), u=loChoices(IT.d,S().find(q=>q.id==='undersuit'))[0].c; LO.cur=loPut(IT.d,LO.cur,[S().find(q=>q.id==='undersuit')],u); return gsPut(IT.d,LO.cur,s).items.undersuit.c===u;")
        self.assertTrue(a)

    def test_empty_slots_say_their_name_and_what_they_wait_for(self):
        h = page(self.ME + "return low();")
        for n in ("Helmet", "Core", "Primary", "Sidearm"):
            self.assertIn(f'title="{n}">{n}</span>', h)
        self.assertIn("Needs a Core or an Undersuit", h)
        self.assertNotIn("Empty Slot", h)
        self.assertEqual(h.count("data-logs="), 7)          # five steps, Whole Set, the next one
        self.assertIn("Skip to Undersuit", h)

    def test_a_step_stays_open_when_something_is_put_on(self):
        a = page(self.ME + "low(); const b=GSV.at; loStep(gsPut(IT.d,LO.cur,gsSets(IT.d)[0])); return [b,GSV.at];")
        self.assertEqual(a, ["armor", "armor"])

    def test_a_filled_loadout_opens_with_its_numbers(self):
        a = page(self.ME + "LO.cur=gsPut(IT.d,LO.cur,gsSets(IT.d)[0]); GSV.at=''; const n=low(); GSV.at='armor'; return [n,low()];")
        self.assertIn("Damage Reduction", a[0])
        self.assertIn("Next: Undersuit", a[1])


if __name__ == "__main__":
    unittest.main()
