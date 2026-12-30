"""Names in Kestrel's lists: the first word goes only where the name doesn't fit."""
import os
import shutil
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT]
import sc_live_files  # noqa: E402

NODE = shutil.which("node")


@unittest.skipUnless(NODE, "needs node")
class Names(unittest.TestCase):
    def name(self, n):
        js = sc_live_files._main()
        fn = js[js.index("const fitN="):].split("\n")[0]
        code = "const esc=x=>String(x).replace(/&/g,'&amp;').replace(/\"/g,'&quot;');" + fn + "process.stdout.write(fitN(%r))" % n
        return subprocess.run([NODE, "-e", code], capture_output=True, text=True, encoding="utf-8", timeout=30, check=True).stdout

    def test_the_whole_name_is_there(self):
        h = self.name("Liberated Stronghold Illyana")
        self.assertIn("<i>Liberated </i><i>Stronghold Illyana</i>", h)
        self.assertIn('title="Liberated Stronghold Illyana"', h)

    def test_others_stay_as_they_are(self):
        self.assertEqual(self.name("Shubin FOB QMY-383"), "Shubin FOB QMY-383")
        self.assertEqual(self.name("Liberated"), "Liberated")

    def test_a_short_death_card_keeps_the_time(self):
        import sc_slate_died
        import sc_slate_main
        self.assertIn(".fn.end{flex-wrap:wrap;align-content:flex-start}", sc_slate_main.MAIN_CSS)
        self.assertRegex(sc_slate_died.DIED_JS, r'class="fn end"><i>\$\{esc\(c\.ago\)\}')


if __name__ == "__main__":
    unittest.main()
