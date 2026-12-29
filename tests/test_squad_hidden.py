"""Without an uplink Kestrel has the SQUAD tab and nothing else of it: no row, no key, no sound, no grid, no request."""
import json
import os
import re
import shutil
import subprocess
import sys
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import sc_slate_plan  # noqa: E402
import sc_slate_walk  # noqa: E402
import sc_slate_squad as Q  # noqa: E402
import sc_slate_squad_nav as N  # noqa: E402
import sc_squad  # noqa: E402
import sc_squad_live  # noqa: E402

NODE = shutil.which("node")
# the page's own names the squad uses. What it asks for or makes is counted
WORLD = r"""
const log={fetch:0,made:0,shadow:0,toast:0};globalThis.window=globalThis;globalThis.setInterval=()=>0;globalThis.requestAnimationFrame=()=>0;globalThis.CustomEvent=class{};
const node=()=>{const c=new Set();return new Proxy(Object.assign(function(){},{childNodes:[{nodeType:3,data:'PPL'}],style:{setProperty(){}},dataset:{},classList:{toggle(k,on){on?c.add(k):c.delete(k)},contains:k=>c.has(k),add(){},remove(){}}}),
 {get:(t,k)=>['childNodes','style','dataset','classList'].includes(k)||Object.hasOwn(t,k)&&!['length','name','prototype'].includes(k)?t[k]:k==='attachShadow'?()=>{log.shadow++;return node()}:k==='outerHTML'||k==='className'||k==='textContent'?'':k==='parentNode'||k==='firstChild'?null:k==='querySelectorAll'?()=>[]:k===Symbol.toPrimitive?()=>'':node(),apply:()=>node()})};
const PG={};globalThis.document={hidden:false,body:node(),addEventListener(){},getElementById:i=>PG['#'+i]=PG['#'+i]||node(),querySelector:s=>PG[s]=PG[s]||node(),querySelectorAll:()=>[],createElement:()=>{log.made++;return node()},createElementNS:()=>{log.made++;return node()}};
globalThis.fetch=()=>{log.fetch++;return new Promise(()=>{})};const api=p=>p,toast=()=>{log.toast++},soon=()=>{},go=()=>{},put=()=>{},cls=()=>{},hide=()=>{},ic=()=>'',esc=x=>x,mmss=x=>x,comp8=()=>'',wr=x=>x,kmT=x=>x,LC=['','',''],lv=()=>0,VIT=()=>({}),R2=1,
 spotSend=()=>{log.fetch++},shipN=x=>x,itemName=x=>x,SPOTS={},M3_CSS='',MADE={},RTC=node(),Q=s=>MADE[s]||null,RT=node(),app=node(),phone=false,SC=null,S={life:'ok',br:null,route:null},A={U:[0,0]},$=s=>document.querySelector(s),$$=()=>[],drawMap=()=>{},
 MODEL={squad:null,live:true,log:{server:{ground:{x:600,y:0,z:0,body:'Nyx I',age:1,t:5}},party:{in:true,members:['Vess']}}};
"""


@unittest.skipUnless(NODE, "node not installed")
class PageTests(unittest.TestCase):
    def page(self, before=""):
        src = WORLD + Q.SQUAD_MODEL_JS + "{" + Q.SQUAD_JS + N.SQUAD_NAV_JS + before + r"""
          const made0=log.made;for(let i=0;i<20;i++)squadTick();const foot=squadMain(true),seat=squadMain(false),keys=squadKeys().length,pick=squadPick();
          process.stdout.write(JSON.stringify({log:{...log,made:log.made-made0},label:SPL.data,tab:PPL.classList.contains('sqon'),nav:NPG.classList.contains('navsq'),cue:window.K7SQCUE,foot:!!foot,seat:!!seat,keys,pick,errors:window.SLATE_ERRORS||[]}))}"""
        r = subprocess.run([NODE, "-"], input=src, capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr[-900:])
        return json.loads(r.stdout)

    def test_only_the_tab_without_an_uplink(self):
        r = self.page("MODEL.squad={on:false,full:true,uplink:false};MADE['#spr']=node();")
        self.assertEqual({k: r[k] for k in r if k != "log"}, {"label": "SQUAD", "tab": True, "nav": False, "cue": None, "foot": False, "seat": False, "keys": 0, "pick": None, "errors": []})
        self.assertEqual((r["log"]["fetch"], r["log"]["toast"], r["log"]["shadow"]), (0, 0, 1))

    def test_an_older_csr_that_knows_no_squad(self):
        r = self.page()
        self.assertEqual((r["label"], r["tab"], r["log"]), ("PPL", False, {"fetch": 0, "made": 0, "shadow": 0, "toast": 0}))

    def test_the_grid_only_comes_with_a_squad_or_your_own_ship(self):
        """[squad, distance of your parked ship]. Your ship's grid asks nobody anything"""
        src = WORLD + "let foot=false,away=null;const K7SHIP=new Proxy({near:()=>away},{get:(o,k)=>o[k]||(()=>null)});" + sc_slate_walk.WALK_JS + sc_slate_plan.PLAN_JS.replace("function planShow(){", "function planShow(){return;") \
            + "process.stdout.write(JSON.stringify([[null,null],[{on:false},null],[{on:true},null],[null,.24]].map(([q,d])=>{away=d;MODEL.squad=q;LP.at=LP.d=null;planPoll();return LP.at&&!!LP.at.grid}).concat([log.fetch])))"
        r = subprocess.run([NODE, "-"], input=src, capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr[-900:])
        self.assertEqual(json.loads(r.stdout), [None, None, True, True, 0])


class PcTests(unittest.TestCase):
    def test_an_invite_in_the_uplink_field(self):
        import sc_stats
        ok, text = sc_stats.validate_tlm_settings({"relay": "CSR Squad AAAA2-BBBB3 host.example#key.ab12"})
        self.assertEqual((ok, text), (False, "That's a squad invite. Paste it on Kestrel's SQUAD tab."))
        self.assertIn("https://host#key", sc_stats.validate_tlm_settings({"relay": "host.example"})[1])

    def test_no_connection_and_no_clipboard_without_a_relay(self):
        """whatever the page sends: no squad is made, no address is asked, the clipboard is only read for PASTE"""
        made, clip = [], mock.Mock(return_value=None)
        k = sc_squad_live.Keeper(lambda: None, dict, lambda: {"me": "Sable"}, lambda: None, lambda: True, lambda: True, lambda on: None, clip, clip, make=lambda *a: made.append(a))
        with mock.patch("socket.socket", side_effect=AssertionError("asked an address")), mock.patch("socket.create_connection", side_effect=AssertionError("asked an address")):
            for _ in range(3):
                self.assertEqual(k.state(), {"on": False, "full": True, "uplink": False})
            for body in ({"do": "create"}, {"do": "join", "code": sc_squad.new_code()}, {"do": "mark", "kind": "go"}, {"do": "copy"}, {"do": "leave"}, {"do": "accept", "ask": "x"}, {}):
                self.assertFalse(k.do(body)["ok"])
            k.close()
        self.assertEqual((made, clip.call_count, k.classes(), k.squad), ([], 0, set(), None))

    def test_the_setting_is_empty_at_first(self):
        with open(os.path.join(ROOT, "sc_stats.py"), encoding="utf-8") as fh:
            self.assertRegex(re.search(r"TLM_DEFAULTS = \{.*?\}", fh.read(), re.S).group(0), r'"relay": None')


if __name__ == "__main__":
    unittest.main()
