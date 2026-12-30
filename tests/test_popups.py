"""The keyboard in CSR's popups: Tab stays inside, Escape closes from anywhere, the focus goes back."""
import json
import re
import shutil
import subprocess
import unittest
from unittest import mock

import sc_stats
import sc_update_ui

T = sc_stats.HTML_TEMPLATE
STUB = """
let shut=[], doc={}, on='rkModal';
const el=n=>({n,disabled:false,tabIndex:0,isConnected:true,getClientRects:()=>[1],focus(){ document.activeElement=this; }});
const A=el('a'),B=el('b'),C=el('c'),OUT=el('out');
const cl={rkModal:new Set(),ownModal:new Set(),refreshModal:new Set(),sup:new Set()};
const box=id=>({id,contains:x=>[A,B,C].includes(x),querySelectorAll:()=>[A,B,C],
  classList:{contains:()=>cl[id].has('on'),toggle:(c,v)=>v?cl[id].add('on'):cl[id].delete('on')}});
const M={rkModal:box('rkModal'),ownModal:box('ownModal'),refreshModal:box('refreshModal'),sup:box('sup')};
const MENU=el('menu'), SUPC={click(){ shut.push('sup'); }};
const document={activeElement:null,body:{},addEventListener(){}};
const getComputedStyle=()=>({visibility:'visible'});
const hgShut=()=>{ shut.push('hg'); };
const $=s=>{ if(s==='.hg-o') return M.hg||null; if(s==='#scopeBtn') return MENU; if(s==='#supC') return SUPC; const m=/^#(\\w+)(\\.on)?$/.exec(s); if(!m||!M[m[1]]) return null; return m[2]&&!cl[m[1]].has('on')?null:M[m[1]]; };
const rkCancel=()=>{ shut.push('rk'); modal('rkModal',false); };
const key=(k,s)=>{ let p=0; popKey({key:k,shiftKey:!!s,preventDefault(){ p=1; },stopPropagation(){}}); return [p,document.activeElement.n]; };
"""


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class PopupKeys(unittest.TestCase):
    def run_js(self, js):
        code = re.search(r"function modal\(id,on\)\{.*?document\.addEventListener\('keydown',popKey,true\);", T, re.S).group(0)
        r = subprocess.run(["node", "-"], input=STUB + code + "\nconsole.log(JSON.stringify((()=>{" + js + "})()));",
                           capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_tab_goes_around_inside(self):
        self.assertEqual(self.run_js("""OUT.focus(); modal('rkModal',true); const r=[key('Tab')];
          r.push(key('Tab')); C.focus(); r.push(key('Tab')); r.push(key('Tab',1)); return r;"""),
                         [[1, "a"], [0, "a"], [1, "a"], [1, "c"]])

    def test_escape_from_outside_closes_and_gives_the_focus_back(self):
        self.assertEqual(self.run_js("OUT.focus(); modal('rkModal',true); document.activeElement=document.body; return [key('Escape'),shut,cl.rkModal.size];"),
                         [[1, "out"], ["rk"], 0])
        self.assertEqual(self.run_js("OUT.focus(); modal('ownModal',true); A.focus(); return [key('Escape'),cl.ownModal.size];"),
                         [[1, "out"], 0])

    def test_escape_closes_a_box_of_loadouts_from_outside(self):
        self.assertEqual(self.run_js("M.hg={...box('rkModal'),id:'',className:'hg-o'}; document.activeElement=OUT; return [key('Escape'),shut];"),
                         [[1, "out"], ["hg"]])

    def test_refresh_data_and_the_support_file(self):
        self.assertEqual(self.run_js("""OUT.getClientRects=()=>[]; OUT.focus(); modal('refreshModal',true); document.activeElement=document.body;
          const r=[key('Tab')]; r.push(key('Escape'),cl.refreshModal.size); return r;"""), [[1, "a"], [1, "menu"], 0])
        self.assertEqual(self.run_js("cl.sup.add('on'); document.activeElement=OUT; return [key('Escape'),shut];"), [[1, "out"], ["sup"]])

    def test_nothing_happens_without_a_popup(self):
        self.assertEqual(self.run_js("OUT.focus(); return [key('Tab'),key('Escape')];"), [[0, "out"], [0, "out"]])


class NoName(unittest.TestCase):
    def test_none_is_no_player(self):
        with mock.patch.multiple(sc_stats, _KNOWN_HANDLES={"none", "unknown", "halden"}, archive_path=lambda: "nowhere",
                                 load_prefs=lambda: {"main": {}}, _sc_process_running=lambda: True, _CHANNEL_DIRS={}):
            self.assertEqual(sc_stats.support_info({}, {})["names"] & {"none", "unknown", "halden"}, {"halden"})


class Wired(unittest.TestCase):
    def test_update_window_and_alerts(self):
        self.assertIn("popFocus('uBack',true)", sc_update_ui.UPDATE_JS)
        self.assertIn("popFocus('uBack',false)", sc_update_ui.UPDATE_JS)
        self.assertRegex(T, r"e\.key==='Escape'&&\$\('#bellMenu'\)\.classList\.contains\('on'\)")


if __name__ == "__main__":
    unittest.main()
