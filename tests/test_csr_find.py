"""One search field for every page, and "/" puts the cursor into it."""
import json
import os
import re
import shutil
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import sc_csr_loadouts  # noqa: E402
import sc_csr_steel  # noqa: E402

JS = sc_csr_steel.STEEL_JS


class Find(unittest.TestCase):
    def test_every_search_is_the_same_field(self):
        """no page draws its own search input"""
        for f in sorted(os.listdir(ROOT)):
            if re.match(r"sc_csr_\w+\.py$", f):
                with open(os.path.join(ROOT, f), encoding="utf-8") as fh:
                    n = len(re.findall(r'type="search"', fh.read()))
                self.assertEqual(n, 1 if f == "sc_csr_steel.py" else 0, f)
        self.assertNotIn("icon('search')", sc_csr_loadouts.LOADOUTS_JS)     # one magnifier, not two

    @unittest.skipUnless(shutil.which("node"), "needs node")
    def test_the_slash(self):
        line = JS[JS.index("document.addEventListener('keydown',e=>{ if(e.key!=='/'"):]
        line = line[:line.index("\ndocument.addEventListener", 10)]
        code = """let F, busy=null, at=''; const field=(n,seen)=>({getClientRects:()=>seen?[1]:[],focus(){ at=n; },select(){}});
globalThis.document={addEventListener:(k,f)=>{ F=f; },querySelector:()=>busy,querySelectorAll:()=>[field('hidden',0),field('page',1)]};
""" + line + """
const go=(k,tag,o)=>{ at=''; let p=0; F({key:k,target:{tagName:tag||'BODY'},preventDefault(){ p=1; },...o}); return [at,p]; };
const a=[go('/'),go('/','INPUT'),go('x'),go('/','BODY',{ctrlKey:true})]; busy={}; a.push(go('/')); process.stdout.write(JSON.stringify(a));"""
        r = subprocess.run(["node", "-"], input=code, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(json.loads(r.stdout or "0"), [["page", 1], ["", 0], ["", 0], ["", 0], ["", 0]], r.stderr[-500:])


if __name__ == "__main__":
    unittest.main()
