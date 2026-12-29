"""The place on every page: steps through the screens, what is put back, and a start of CSR that begins anew."""
import json
import os
import re
import shutil
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import sc_csr_where  # noqa: E402
import sc_stats  # noqa: E402

NODE = shutil.which("node")


def node(js):
    r = subprocess.run([NODE, "-"], input=sc_csr_where.WHERE_MODEL_JS + "process.stdout.write(JSON.stringify((()=>{" + js + "})()))",
                       capture_output=True, text=True, encoding="utf-8", timeout=60)
    if r.returncode:
        raise AssertionError(r.stderr[-1500:])
    return json.loads(r.stdout)


@unittest.skipUnless(NODE, "needs node")
class Steps(unittest.TestCase):
    def test_forward_and_back(self):
        a = node("""let S={L:[],i:-1}; const go=n=>{ const r=whStep(S.L,S.i,n); S={L:r.L,i:r.i}; return r.go; };
          return [go('list'),go('item'),go('item'),go('list'),S.i,go('other'),S.L];""")
        self.assertEqual(a, ["push", "push", "", "back", 0, "push", ["list", "other"]])

    def test_what_is_put_back(self):
        a = node("""const had={look:'a',at:{page:[40,0]},row:'[x]'}; return [whKeep(had,'a',false),whKeep(had,'b',false),whKeep(had,'a',true),whKeep(undefined,'a',false)]""")
        self.assertEqual(a[0], {"look": "a", "at": {"page": [40, 0]}, "row": "[x]"})      # the same look: everything
        self.assertEqual(a[1]["at"], {})                                                     # another filter starts at its top
        self.assertEqual(a[2], {"look": "a", "at": {}, "row": None})                         # an item opened anew starts at its top
        self.assertEqual(a[3]["at"], {})


class Built(unittest.TestCase):
    def test_every_page_it_names_exists(self):
        src = ""
        for f in ("sc_stats.py", "sc_csr_pages.py"):
            with open(os.path.join(ROOT, f), encoding="utf-8") as fh:
                src += fh.read()
        for name in re.findall(r"^  (\w+):\{at:", sc_csr_where.WHERE_JS, re.M):
            self.assertRegex(src, r"\b%s\s*:\s*\{" % name, name)

    def test_a_start_of_csr_has_its_own_mark(self):
        self.assertRegex(sc_stats.RUN, r"^[0-9a-f]{9,}$")

    def test_it_calls_nothing_that_is_missing(self):
        """Every function of the pages it uses is there: a missing one would only show on a reload."""
        src = ""
        for name in os.listdir(ROOT):
            if re.match(r"sc_(stats|csr_\w+)\.py$", name):
                with open(os.path.join(ROOT, name), encoding="utf-8") as fh:
                    src += fh.read()
        for fn in set(re.findall(r"(?<![\w.$])([a-z]\w+)\(", sc_csr_where.WHERE_JS)) - {"if", "for", "function", "catch", "return", "typeof", "setTimeout", "clearTimeout", "addEventListener", "at", "put", "on", "look", "detail"}:
            self.assertRegex(src, r"(function %s\(|\b%s ?= ?(async )?(\(|\w+ ?=>))" % (fn, fn), fn)

    def test_nothing_wipes_the_step(self):
        for name in sorted(os.listdir(ROOT)):
            if re.match(r"sc_(stats|csr_\w+)\.py$", name) and name != "sc_csr_where.py":
                with open(os.path.join(ROOT, name), encoding="utf-8") as fh:
                    self.assertNotRegex(fh.read(), r"history\.(replaceState|pushState)\(null", name)


if __name__ == "__main__":
    unittest.main()
