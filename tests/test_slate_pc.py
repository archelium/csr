"""Kestrel in a window on a PC: readable, and nothing changes on a tablet, a phone or a bar."""
import json
import os
import re
import shutil
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [ROOT]
import sc_live_files  # noqa: E402
import sc_slate  # noqa: E402
import sc_slate_pc as P  # noqa: E402

NODE = shutil.which("node")


@unittest.skipUnless(NODE, "needs node")
class Window(unittest.TestCase):
    def test_every_size(self):
        sizes = [(1920, 945), (1366, 640), (1280, 640), (1280, 720), (1100, 700), (960, 945), (700, 900), (1366, 600)]
        js = P.PC_MODEL_JS + "process.stdout.write(JSON.stringify(" + json.dumps(sizes) + ".map(q=>pcWindow(q[0],q[1],[1180,740],[740,1180]))))"
        got = json.loads(subprocess.run([NODE, "-e", js], capture_output=True, text=True, timeout=30, check=True).stdout)
        for (w, h), g in zip(sizes, got):
            need = (740, 1180) if g["port"] else (1180, 740)
            self.assertGreaterEqual(g["tf"] * g["ds"], 11.1, (w, h))                          # what a font measures on screen
            self.assertLessEqual(g["w"] * g["ds"], w + 1, (w, h))                             # never sideways
            self.assertGreaterEqual((g["w"] + 1, g["h"]), need, (w, h))
        self.assertEqual([g["port"] for g in got], [False, False, False, False, False, True, True, False])
        self.assertLess(max(g["tf"] for g in got if g["ds"] >= .86), P.LIFT)
        self.assertEqual((got[0]["ds"], got[0]["tf"]), (1, 12))
        self.assertLessEqual(got[1]["h"] * got[1]["ds"], 641)                                 # 1366 x 640 needs no scrolling
        flat = json.loads(subprocess.run([NODE, "-e", P.PC_MODEL_JS + "process.stdout.write(JSON.stringify(pcWindow(1366,620,[1180,740],[740,1180])))"], capture_output=True, text=True, timeout=30, check=True).stdout)
        self.assertLessEqual(flat["h"] * flat["ds"], 620.5)                                   # nor does 1366 x 620, the key row is whole
        self.assertLess(flat["tf"], P.LIFT)


class Css(unittest.TestCase):
    def test_small_fonts_get_a_limit(self):
        self.assertEqual(P.readable("a{font-size:9px}b{font-size:14px}c{font:700 10.5px/1 var(--ff)}d{font:15px/1.3 x}e{width:9px}"),
                         "a{font-size:max(9px,var(--tf,0px))}b{font-size:14px}c{font:700 max(10.5px,var(--tf,0px))/1 var(--ff)}d{font:15px/1.3 x}e{width:9px}")

    def test_no_small_font_without_it_on_the_page(self):
        for css in (re.search(r"<style>(.*?)</style>", sc_slate.slate_html(), re.S)[1], json.loads(re.search(r'const M3_CSS=("(?:[^"\\]|\\.)*")', sc_live_files._main())[1])):
            self.assertEqual([m[0] for m in re.finditer(r"font(?:-size)?:\s*(?:[\w.]+\s+)*(\d*\.?\d+)px", css) if float(m[1]) < P.LIFT], [])

    def test_only_a_window_sets_it(self):
        self.assertIn("matchMedia('(pointer:fine)')", sc_slate.slate_html())
        self.assertIn("if(!win)app.style.removeProperty('--tf')", sc_slate.slate_html())


if __name__ == "__main__":
    unittest.main()
