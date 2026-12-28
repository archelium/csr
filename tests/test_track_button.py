"""The Track button says what a click does, and shows its state."""
import os
import re
import shutil
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_csr_pages  # noqa: E402


@unittest.skipUnless(shutil.which("node"), "node not installed")
class Track(unittest.TestCase):
    def test_it_is_a_toggle(self):
        js = re.search(r"const PIN_SVG=.*?\nconst trackBtn=.*?\n", sc_csr_pages.PAGES_JS, re.S).group(0)
        out = subprocess.run(["node", "-e", "const esc=String,bpPins=()=>['a'];" + js + "console.log(trackBtn('a'));console.log(trackBtn('b'))"],
                             capture_output=True, text=True, encoding="utf-8").stdout.split("\n")
        self.assertRegex(out[0], r'class="[^"]*s-tgl on".*</svg>Untrack</button>')
        self.assertRegex(out[1], r'class="[^"]*s-tgl ".*</svg>Track</button>')


if __name__ == "__main__":
    unittest.main()
