"""The menu: three groups by purpose, two of them fold. What is open stays open, a page inside a closed one opens it."""
import json
import os
import re
import shutil
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import sc_csr_pages2  # noqa: E402
import sc_csr_search  # noqa: E402
import sc_csr_steel  # noqa: E402
import sc_stats  # noqa: E402

NODE = shutil.which("node")
JS = sc_csr_steel.STEEL_JS
MENU = JS[JS.index("const NAV="):JS.index("$('#navKestrel').onclick")]
TITLES = dict(re.findall(r"(\w+):\{title:'([^']+)'", sc_stats.HTML_TEMPLATE[sc_stats.HTML_TEMPLATE.index("const SECTIONS = {"):]))
STUB = """
const STORE=%s, localStorage={getItem:k=>k in STORE?STORE[k]:null,setItem:(k,v)=>{STORE[k]=v;}}, esc=s=>String(s).replace(/&/g,'&amp;');
const box=()=>({innerHTML:'',contains:()=>false,querySelector:()=>null,scrollIntoView(){},getBoundingClientRect:()=>({bottom:0}),classList:{toggle(){}},addEventListener(){}}), EL={}, $=k=>EL[k]=EL[k]||box(), document={activeElement:null,documentElement:{}}, addEventListener=()=>{}, getComputedStyle=()=>({fontSize:'16px'});
const SECTIONS=Object.fromEntries(Object.entries(%s).map(([k,title])=>[k,{title}])); let section='overview'; const gotoSec=s=>{section=s;renderNav();}, navLive=()=>{};
"""
TAIL = """
const html=()=>EL['#nav'].innerHTML, open=()=>[...html().matchAll(/data-fold="(\\w+)" aria-expanded="(\\w+)"/g)].filter(m=>m[2]==='true').map(m=>m[1]), lit=()=>[...html().matchAll(/s-i [^"]*\\bon" data-sec="(\\w+)"/g)].map(m=>m[1]);
const tap=k=>$('#nav').onclick({target:{closest:q=>q==='[data-fold]'?{dataset:{fold:k}}:null}});
"""


@unittest.skipUnless(NODE, "node not installed")
class Menu(unittest.TestCase):
    def js(self, body, store=None):
        code = STUB % (json.dumps(store or {}), json.dumps(TITLES)) + MENU + TAIL + "renderNav();console.log(JSON.stringify((()=>{" + body + "})()))"
        r = subprocess.run([NODE, "-"], input=code, capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr[-900:])
        return json.loads(r.stdout)

    def test_the_groups_in_order(self):
        text = self.js("return html().replace(/<svg.*?<\\/svg>/g,'').split(/<[^>]+>/).filter(Boolean)")
        self.assertEqual([t.replace("\\u2019", "\u2019") for t in text],
                         ["Overview", "Play", "What\u2019s Next", "Blueprints", "Reputation", "Mission Plan", "Places", "Ships and Gear", "Your Ships", "Loadouts", "Catalog", "Record",
                          "Career", "Missions", "Flight &amp; Travel", "Combat", "Economy", "Activity", "Orgs &amp; Profile", "Game and PC", "Stability", "Your Machine"])

    def test_every_page_stands_once(self):
        pages = self.js("return NAV_PAGES")
        self.assertEqual(len(pages), len(set(pages)))
        self.assertEqual(set(pages), set(TITLES) - {"ship", "mine", "travel", "legacy"})      # parts of another page

    def test_both_are_closed_at_first(self):
        self.assertEqual(self.js("return open()"), [])

    def test_what_was_open_stays_open(self):
        self.assertEqual(self.js("tap('pc');return [open(),STORE.csr_menu]"), [["pc"], '{"pc":true}'])
        self.assertEqual(self.js("return open()", {"csr_menu": '{"career":true,"pc":false}'}), ["career"])
        self.assertEqual(self.js("return open()", {"csr_menu": "broken"}), [])

    def test_a_page_opens_its_group_and_is_lit(self):
        self.assertEqual(self.js("gotoSec('stability');return [open(),lit()]"), [["pc"], ["stability"]])
        self.assertEqual(self.js("gotoSec('combat');gotoSec('overview');return [open(),lit()]"), [["career"], ["overview"]])

    def test_it_can_be_closed_on_its_own_page(self):
        got = self.js("gotoSec('combat');tap('career');const a=open();renderNav();return [a,open(),/s-i in\" data-fold=\"career\"/.test(html())]")
        self.assertEqual(got, [[], [], True])

    def test_the_watch_dot_is_always_there(self):
        self.assertEqual(self.js("const n=()=>html().split('id=\"navLive\"').length-1,a=n();tap('pc');return [a,n()]"), [1, 1])

    def test_a_ship_belongs_to_your_ships(self):
        self.assertEqual(self.js("gotoSec('ship');const a=lit();gotoSec('mine');return [a,lit()]"), [["ships"], ["next"]])


class Legacy(unittest.TestCase):
    def test_it_is_a_tab_of_combat(self):
        self.assertEqual(TITLES["legacy"], "Legacy Combat")
        self.assertIn("alias:'combat'", re.search(r"\n  legacy:\{.*", sc_stats.HTML_TEMPLATE)[0])
        self.assertIn("['legacy','Legacy',", re.search(r"function secCombat.*", sc_csr_pages2.PAGES2_JS)[0])
        self.assertIn("'legacy','mine'", sc_csr_search.SEARCH_JS)       # still found by its name


class Hint(unittest.TestCase):
    def test_says_where_things_went(self):
        f = re.search(r"function menuMoved\(on\)\{.*?\n\}", sc_stats.HTML_TEMPLATE, re.S)[0]
        for t in ("Your statistics are under Career.", "Stability and Your Machine are under Game and PC.", "Legacy Combat is a tab of Combat.", "'csr.menu.50'", "USED_BEFORE"):
            self.assertIn(t, f)


if __name__ == "__main__":
    unittest.main()
