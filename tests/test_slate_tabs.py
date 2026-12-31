"""Kestrel's four tabs: what is shown, where the old ones lead, and when a page over MAIN closes."""
import json
import os
import re
import shutil
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_live_files  # noqa: E402
import sc_slate  # noqa: E402
import sc_slate_tabs  # noqa: E402

NODE = shutil.which("node")


def run(body):
    r = subprocess.run([NODE, "-"], input=sc_slate_tabs.TABS_MODEL_JS + "console.log(JSON.stringify((()=>{" + body + "})()))", capture_output=True, text=True, encoding="utf-8", timeout=30)
    if r.returncode:
        raise AssertionError(r.stderr)
    return json.loads(r.stdout)


class TabsTests(unittest.TestCase):
    def test_four_tabs_and_the_old_ones_still_lead_somewhere(self):
        html = sc_slate.slate_html()
        nav = html[html.index('id="bezel"'):html.index("</nav>")]
        self.assertEqual(re.findall(r'data-p="(\w+)"', nav), ["ship", "msn", "feed", "nav", "ppl", "sys", "you"])
        self.assertIn("CONTRACTS<", nav)        # the name of the app in mobiGlas
        self.assertNotIn("JOBS<", nav)
        self.assertIn("#t-main", nav)
        self.assertIn("MAP<", nav)
        for gone in ("NAV<", "MSN<"):
            self.assertNotIn(gone, nav)
        for p in ('.osb[data-p="sys"]', '.osb[data-p="you"]', '#app#app:not(.phone) .osb[data-p="nav"]'):
            self.assertIn(p, sc_slate_tabs.TABS_CSS.split("display:none")[0])

    def test_power_and_health_open_their_pages(self):
        src = sc_live_files._main()
        self.assertIn("'go:sys'", src)
        self.assertIn('data-a="go:you"', src)
        self.assertIn(".opc{", src)

    @unittest.skipUnless(NODE, "needs node")
    def test_a_new_warning_closes_the_page_an_old_one_does_not(self):
        r = run("""const o=[],go=(page,was,L)=>{const s={page,was};return L.map(d=>subStep(s,d))};
            return [go('sys',false,[false,true,true]),go('you',true,[true,false,true]),go(null,false,[true])]""")
        self.assertEqual(r, [[False, True, False], [False, False, True], [False]])

    @unittest.skipUnless(NODE, "needs node")
    def test_the_note_is_for_people_who_had_kestrel_before(self):
        self.assertEqual(run("return [[],['k7.hold'],['csr.awake'],['k7.hold','k7.tabs4'],['other']].map(tabsNote)"), [False, True, True, False, False])


if __name__ == "__main__":
    unittest.main()
