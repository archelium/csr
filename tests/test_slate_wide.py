"""Kestrel on a bar like the Xeneon Edge: which screens get it, how the page is scaled, where the cards go."""
import json
import os
import re
import shutil
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_slate  # noqa: E402
import sc_slate_wide  # noqa: E402

NODE = shutil.which("node")


def node(src):
    r = subprocess.run([NODE, "-e", src], capture_output=True, text=True, encoding="utf-8", timeout=30)
    if r.returncode:
        raise AssertionError(r.stderr)
    return json.loads(r.stdout)


@unittest.skipUnless(NODE, "node not installed")
class BarTests(unittest.TestCase):
    def bars(self, sizes):
        return node("const module={exports:{}};" + sc_slate_wide.WIDE_MODEL_JS +
                    "process.stdout.write(JSON.stringify(%s.map(([w,h])=>isBar(w,h))))" % json.dumps(sizes))

    def test_bars(self):
        s = [[2560, 720], [720, 2560], [2048, 576], [1707, 480], [1707, 390], [2560, 632], [1920, 480]]
        self.assertEqual(self.bars(s), [True] * len(s))

    def test_tablets_monitors_and_phones_are_not(self):
        s = [[1408, 838], [1408, 938], [838, 1210], [1280, 800], [1024, 768], [1920, 1080], [2560, 1440], [3440, 1440],
             [5120, 1440], [844, 390], [390, 844], [932, 430], [360, 780], [344, 882], [0, 0]]
        self.assertEqual(self.bars(s), [False] * len(s))


@unittest.skipUnless(NODE, "node not installed")
class LayoutTests(unittest.TestCase):
    """layout() with a stand-in page"""

    def layout(self, w, h):
        html = sc_slate.slate_html()
        body = re.search(r"const TMIN=.*?(?=\nconst GEARCAT|\n/\* ---- loadout)", html, re.S).group(0)
        body = body[:body.index("function layout(){")] + body[body.index("function layout(){"):]
        return node("const module={exports:{}};" + sc_slate_wide.WIDE_MODEL_JS +
                    "const innerWidth=%d,innerHeight=%d;let phone,tablet;const cls={};" % (w, h) +
                    "const L={toggle:(c,v)=>{cls[c]=!!v},remove(){},add(){}},st={setProperty(){},removeProperty(){}};"
                    "const app={classList:L,style:st,dataset:{},offsetWidth:innerWidth,offsetHeight:innerHeight};"
                    "const document={body:{classList:L},querySelector:()=>null};" + body +
                    ";layout();const e={style:{}};overBox(e,10,20,300,150);"
                    "process.stdout.write(JSON.stringify({cls,z:pageZ,w:st.width||'',h:st.height||'',box:e.style}))")

    def test_edge_landscape_fills_the_screen(self):
        r = self.layout(2560, 720)
        self.assertTrue(r["cls"]["wide"])
        self.assertFalse(r["cls"]["phone"] or r["cls"]["tall"] or r["cls"]["portrait"])
        self.assertAlmostEqual(r["z"], 720 / 520, 3)
        self.assertEqual((r["w"], r["h"]), ("1849px", "520px"))

    def test_edge_portrait(self):
        r = self.layout(720, 2560)
        self.assertTrue(r["cls"]["tall"] and r["cls"]["portrait"])
        self.assertFalse(r["cls"]["wide"])
        self.assertAlmostEqual(r["z"], 720 / 520, 3)

    def test_ipad_is_drawn_as_it_is(self):
        for w, h in ((1408, 838), (1408, 938), (838, 1210)):
            r = self.layout(w, h)
            self.assertEqual((r["z"], r["w"], r["cls"]["wide"], r["cls"]["tall"]), (1, "", False, False), (w, h))
            self.assertEqual(r["box"]["transform"], "")
            self.assertEqual((r["box"]["width"], r["box"]["height"]), ("300px", "150px"))

    def test_cards_scale_with_the_page(self):
        r = self.layout(2560, 720)
        self.assertEqual((r["box"]["left"], r["box"]["top"]), ("10px", "20px"))
        self.assertAlmostEqual(float(r["box"]["width"][:-2]) * r["z"], 300, 3)
        self.assertIn("scale(1.38", r["box"]["transform"])

    def test_phone_held_sideways(self):
        self.assertTrue(self.layout(844, 390)["cls"]["phland"])
        self.assertFalse(self.layout(390, 844)["cls"]["phland"])
        self.assertFalse(self.layout(2560, 720)["cls"]["phland"])


class PageTests(unittest.TestCase):
    def test_rules_only_touch_the_bar_and_the_sideways_phone(self):
        css = re.sub(r"/\*.*?\*/", "", sc_slate_wide.WIDE_CSS, flags=re.S)
        for sel in re.findall(r"([^{}]+)\{", css):
            self.assertRegex(sel, r"\.wide|\.tall|\.phland|^\s*\.phl,\.phr$", sel)

    def test_popup_ignores_the_map_drawer_in_combat_view(self):
        self.assertIn("classList.contains('cview')?D:", sc_slate.slate_html())


if __name__ == "__main__":
    unittest.main()
