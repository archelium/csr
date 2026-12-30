"""Nothing is deleted, cleared or replaced without a yes."""
import json
import os
import re
import shutil
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import sc_csr_sure  # noqa: E402

# the least of a browser: elements with a class list, listeners on the window
STUB = r"""
const L={}, IDS={}; let CLOCK=1000; Date.now=()=>CLOCK;
globalThis.addEventListener=(k,f)=>{ (L[k]=L[k]||[]).push(f); };
const timers=[]; globalThis.setTimeout=(f)=>{ timers.push(f); return timers.length; }; globalThis.clearTimeout=i=>{ if(i) timers[i-1]=null; };
class E{ constructor(id){ this.id=id; this.c=new Set(); this.h=''; this.a={}; this.l={}; this.isConnected=true; const c=this.c; this.classList={add:x=>c.add(x),remove:x=>c.delete(x),contains:x=>c.has(x)}; }
  set innerHTML(v){ this.h=v; for(const m of v.matchAll(/id="(\w+)"/g)) IDS[m[1]]=new E(m[1]); } get innerHTML(){ return this.h; }
  set textContent(v){ this.h=v; } get textContent(){ return this.h; }
  addEventListener(k,f){ this.l[k]=f; } focus(){ document.activeElement=this; for(const f of L.focusin||[]) f({target:this}); }
  getAttribute(k){ return this.a[k]??null; } setAttribute(k,v){ this.a[k]=v; } removeAttribute(k){ delete this.a[k]; } contains(x){ return x===this; } closest(q){ return q==='#'+this.id?this:null; } }
globalThis.document={activeElement:null,createElement:()=>new E(''),body:{append(m){ IDS[m.id]=m; }}};
const $=q=>IDS[q.slice(1)]||null, esc=s=>String(s).replace(/&/g,'&amp;').replace(/</g,'&lt;');
const key=(k,o={})=>{ const r={key:k,...o,p:0,s:0,preventDefault(){ this.p=1; },stopImmediatePropagation(){ this.s=1; }}; for(const f of L.keydown) f(r); return [r.p,r.s]; };
const press=id=>IDS.sureModal.l.click({target:IDS[id],stopPropagation(){}}), up=()=>IDS.sureModal.c.has('on'), at=()=>document.activeElement.id;
const B=new E('b'); B.h='<svg></svg>'; B.a['aria-label']='Remove Gun'; const done=[]; B.focus();
const ask=o=>sureAsk({t:'Delete Loadout?',n:'Mine',go:'Delete',...o},()=>done.push('yes'),()=>done.push('no'));
"""


@unittest.skipUnless(shutil.which("node"), "node is not installed")
class Window(unittest.TestCase):
    def js(self, code):
        r = subprocess.run(["node", "-"], input=STUB + sc_csr_sure.SURE_JS + "\nconsole.log(JSON.stringify((()=>{" + code + "})()));", capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr[-900:])
        return json.loads(r.stdout)

    def test_cancel_has_the_focus_and_nothing_runs_before_a_yes(self):
        self.assertEqual(self.js("ask(); const a=[up(),at(),done.length]; press('sureGo'); return [...a,up(),at(),done];"), [True, "sureNo", 0, False, "b", ["yes"]])

    def test_cancel_the_backdrop_and_escape_keep_it(self):
        self.assertEqual(self.js("ask(); press('sureNo'); ask(); press('sureModal'); ask(); const k=key('Escape'); return [done,k,up(),at()];"), [["no", "no", "no"], [1, 1], False, "b"])

    def test_tab_stays_inside_and_other_keys_stay_out_of_the_page(self):
        self.assertEqual(self.js("ask(); const r=[]; for(let i=0;i<3;i++){ key('Tab'); r.push(at()); } return [r,key('Delete'),key('Enter',{repeat:true})];"), [["sureGo", "sureNo", "sureGo"], [0, 1], [1, 1]])

    def test_three_buttons(self):
        ask3 = "const ask3=()=>sureAsk({t:'Save Changes?',n:'Mine',go:'Save',mid:'Discard'},()=>done.push('save'),()=>done.push('stay'),()=>done.push('discard')); "
        self.assertEqual(self.js(ask3 + "ask3(); const r=[at()]; for(let i=0;i<3;i++){ key('Tab'); r.push(at()); } key('Tab',{shiftKey:true}); r.push(at()); press('sureMid'); ask3(); press('sureGo'); ask3(); key('Escape'); return [r,done,at()];"),
                         [["sureNo", "sureMid", "sureGo", "sureNo", "sureGo"], ["discard", "save", "stay"], "b"])
        self.assertEqual(self.js(ask3 + "ask3(); press('sureNo'); ask(); const h=$('#sureMid').hidden; key('Tab'); return [h,at(),SURE.mid];"), [True, "sureGo", None])

    def test_what_it_says(self):
        self.assertEqual(self.js("ask({n:'<b>x',lost:1}); return [$('#sureT').h,$('#sureB').h,$('#sureGo').h];"),
                         ["Delete Loadout?", "<p class=\"nm\">&lt;b>x</p><p>This can't be undone.</p>", "Delete"])

    def test_the_answer_counts_once(self):
        self.assertEqual(self.js("ask(); press('sureGo'); press('sureGo'); return done;"), ["yes"])

    def test_a_part_asks_in_its_place(self):
        go = "const go=()=>sureTwice(B,'Remove?',()=>done.push('off')); go(); "
        self.assertEqual(self.js(go + "const a=[B.h,B.a['aria-label'],done.length]; CLOCK+=900; go(); return [a,B.h,B.a['aria-label'],done];"), [["Remove?", "Remove? Remove Gun", 0], "<svg></svg>", "Remove Gun", ["off"]])
        self.assertEqual(self.js(go + "CLOCK+=90; go(); return [B.h,done];"), ["Remove?", []])          # a double click is one click

    def test_anything_else_cancels_it(self):
        go = "const O=new E('o'), T=()=>timers.filter(Boolean).pop()(), go=()=>{ B.focus(); sureTwice(B,'Remove?',()=>done.push('off')); CLOCK+=900; };"
        for what in ("L.pointerdown[0]({target:O})", "O.focus()", "key('Escape')", "key('a')", "T()"):
            self.assertEqual(self.js(go + f"go(); {what}; const h=B.h; go(); return [h,B.h,done];"), ["<svg></svg>", "Remove?", []], what)
        self.assertEqual(self.js(go + "go(); const k=key('Delete',{repeat:true}); return [k,done,B.h];"), [[1, 1], [], "Remove?"])


class Everywhere(unittest.TestCase):
    """every request that takes something away stands behind a question"""
    PLACES = {"sc_csr_places.py": ["do:'remove'", "do:'unset'", "do:'shortest'"], "sc_csr_spots.py": ["do:'remove'"], "sc_csr_shiplog.py": ["do:'unship'"],
              "sc_csr_downloads.py": ["dlPost('remove'", "dlSet(c,true)"], "sc_csr_pages2.py": ["'/api/settings-apply'", "'/api/settings-revert'"],
              "sc_stats.py": ["tlmPost('/api/telemetry/delete-all'", "tlmPost('/api/telemetry/new-link'", "tlmSave({relay:null})"]}

    def src(self, name):
        with open(os.path.join(ROOT, name), encoding="utf-8") as fh:
            return fh.read()

    def test_the_requests(self):
        for name, L in self.PLACES.items():
            s = self.src(name)
            for w in L:
                hits = [m.start() for m in re.finditer(re.escape(w), s)]
                self.assertTrue(hits, (name, w))
                for at in hits:
                    self.assertIn("sureAsk(", s[max(0, at - 330):at], (name, w))

    def test_loadouts(self):
        s = self.src("sc_csr_loadouts.py")
        self.assertEqual(len(re.findall(r"loDrop\(", s)), 2)                 # the function and the answer
        self.assertEqual(len(re.findall(r"loOut\([^)]*,(?:true|false)\)", s)), len(re.findall(r"sureTwice\(b,[^\n]*loOut\(", s)))
        self.assertIn("()=>loDrop(id)", s)


if __name__ == "__main__":
    unittest.main()
