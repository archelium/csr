"""MAIN on a tablet lying down: the card of a place goes down to the keys, the pinned contract ends where the map ends, AUTO and MANUAL."""
import json
import os
import re
import shutil
import subprocess
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import sc_csr_search  # noqa: E402
import sc_slate  # noqa: E402
import sc_slate_hold  # noqa: E402
import sc_slate_k2 as K2  # noqa: E402
import sc_slate_main  # noqa: E402
import sc_slate_mini as M  # noqa: E402
import sc_slate_surf  # noqa: E402

NODE = shutil.which("node")


def run(src, ask):
    r = subprocess.run([NODE, "-"], input=src + f"\nprocess.stdout.write(JSON.stringify({ask})??'null')", capture_output=True, text=True, encoding="utf-8", timeout=30)
    if r.returncode:
        raise AssertionError(r.stderr[-800:])
    return json.loads(r.stdout)


@unittest.skipUnless(NODE, "node not installed")
class Column(unittest.TestCase):
    def extra(self, col2, other="false", kind="col"):
        # the picture over YOU (404) and the contract (112 high), 5 between them
        return run(M.MINI_MODEL_JS, f"mbExtra('{kind}',[0,0,{409 + col2},637],[409,642,{col2},112],{other})")

    def test_down_to_the_keys_on_a_large_tablet(self):
        self.assertEqual(self.extra(580), {"e": 117, "w": 333})
        self.assertEqual(self.extra(535), {"e": 117, "w": 288})

    def test_the_narrow_contract_measures_the_same(self):
        got = run(M.MINI_MODEL_JS, "mbExtra('col',[0,0,989,637],[409,642,333,112],false)")
        self.assertEqual(got, {"e": 117, "w": 333})

    def test_a_small_tablet_and_the_other_layouts_keep_theirs(self):
        self.assertIsNone(self.extra(365))                 # the contract would be 118 wide
        self.assertIsNone(self.extra(580, "true"))
        self.assertIsNone(self.extra(580, kind="two"))
        self.assertIsNone(self.extra(580, kind="card"))


@unittest.skipUnless(NODE, "node not installed")
class Light(unittest.TestCase):
    def lit(self, **q):
        o = dict({"changed": True, "force": False, "known": True, "peek": False, "was": False}, **q)
        return run(M.MINI_MODEL_JS, f"miniSelf({json.dumps(o)})")

    def test_only_when_kestrel_did_it(self):
        self.assertTrue(self.lit())
        self.assertFalse(self.lit(changed=False))
        self.assertFalse(self.lit(force=True))              # a key
        self.assertFalse(self.lit(known=False))             # the first picture
        self.assertFalse(self.lit(peek=True))               # COMBAT VIEW or a 3D map opened
        self.assertFalse(self.lit(was=True))                # and closed
        self.assertTrue(self.lit(peek=True, was=True))

    def test_two_seconds(self):
        self.assertIn("remove('hdlt')},2000)", M.MINI_JS)
        self.assertIn("hdl 2s", M.MINI_CSS + sc_slate_hold.HOLD_CSS)


@unittest.skipUnless(NODE, "node not installed")
class Tap(unittest.TestCase):
    SRC = re.search(r"function surfHit\(.*?\n", sc_slate_surf.SURF_JS)[0]
    L = [["Fort", 100, 100, [110, 90, 190, 115]], ["Depot", 130, 60, None], ["@l1", 104, 108, None]]

    def at(self, x, y, r=20):
        return run(self.SRC, f"surfHit({json.dumps(self.L)},{x},{y},{r})")

    def test_the_marker_or_its_name(self):
        self.assertEqual(self.at(99, 98), "Fort")
        self.assertEqual(self.at(180, 112), "Fort")        # the end of the name
        self.assertEqual(self.at(104, 109), "@l1")         # the nearest of two
        self.assertEqual(self.at(135, 65), "Depot")

    def test_beside_it_is_nothing(self):
        self.assertIsNone(self.at(300, 300))


@unittest.skipUnless(NODE, "node not installed")
class Alert(unittest.TestCase):
    """at 288 and 333 pixels the words have 158 and 203"""
    TEXTS = """(()=>{const G=Object.keys(K2_GROUPS),L=[];for(const a of G)for(const b of G)for(const c of G)for(const x of[{sec:120},{sec:120,hit:1},{sec:9,fall:1}]){const q=k2Broke([a,b,c],x);if(q)L.push(alShort(q.text))}
for(const[k,v,r]of[['hull',30,-9.5],['shields',80,-12.5],['hp',50,-2.5],['water',9,-.001],['side',5,0],['helm',1,0]])L.push(alShort(k2CardText(k,v,r)));return[...new Set(L)]})()"""

    def texts(self):
        return run(K2.K2_MODEL_JS.replace("module.exports", "globalThis.M1") + M.MINI_MODEL_JS, self.TEXTS) + [
            "99.9 REM/s \u00b7 suit limit in ~59m 59s", "120 REM/s \u00b7 helmet required", "0.5 REM/s \u00b7 suit rating unknown", "RATED \u2212225 TO \u2212100 \u00b0C", "AIR NOT BREATHABLE",
            "Magda MIN \u2212118 \u00b0C \u00b7 SUIT LIMIT \u2212100 \u00b0C", "microTech MIN \u2212225 \u00b0C \u00b7 SUIT LIMIT \u2212100 \u00b0C"]

    def test_what_is_left_out(self):
        ask = "[alShort('SHIELDS, WEAPONS FAILURE \u00b7 POSSIBLE DISTORTION \u00b7 12 s'),alShort('\u22129.5 %/s \u00b7 FAILURE IN 3 s'),alShort(null)]"
        self.assertEqual(run(M.MINI_MODEL_JS, ask), ["SHIELDS, WEAPONS \u00b7 POSSIBLE DISTORTION", "\u22129.5 %/s \u00b7 FAILURE IN 3 s", ""])

    def test_two_lines_at_most(self):
        try:
            from PIL import ImageFont
            font = lambda px, w: (lambda f: (f.set_variation_by_axes([w, 100]), f)[1])(ImageFont.truetype("C:/Windows/Fonts/bahnschrift.ttf", px * 4))
            small, head = font(12, 600), font(14, 700)
        except (ImportError, OSError):
            self.skipTest("no Pillow or no Bahnschrift")
        for room in (158, 203):
            for t in self.texts():
                n, line = 1, ""
                for word in t.split(" "):
                    q = (line + " " + word).strip()
                    if small.getlength(q) / 4 > room:
                        n, line = n + 1, word
                    else:
                        line = q
                self.assertLessEqual(n, 2, f"{room}: {t}")
        for t in ("POWER PLANT FAILURE", "THRUSTERS FAILURE"):        # with a key under it the head has one line
            self.assertLess(head.getlength(t) / 4, 158, t)


class Words(unittest.TestCase):
    def test_auto_and_manual_everywhere(self):
        html = sc_slate.slate_html()
        self.assertIn('aria-label="Layout"><button type="button" data-hd="0">AUTO</button><button type="button" data-hd="1">MANUAL</button>', html)
        self.assertRegex(html, r'class="hdl long"[^>]*>LAYOUT<')          # where the bar is too short it goes first
        for js in (html, M.MINI_JS):
            self.assertNotRegex(js, r"'HOLD':'AUTO'|>HOLD<")
        self.assertIn("'k7.hold'", sc_slate_hold.HOLD_JS)                 # the player's setting survives
        self.assertRegex(sc_csr_search.SEARCH_JS, r"kestrel:'[^']*hold manual layout")


class Page(unittest.TestCase):
    def test_the_close_key(self):
        self.assertRegex(M.MINI_CSS, r"\.cx\{[^}]*width:44px;height:44px")
        self.assertIn("if(k==='cx'){S.sel=null;return true}", M.MINI_JS)  # nothing about the route
        self.assertIn("if(MODEL.live&&!x)h=", M.MINI_JS)                  # the lists are there again without the card

    def test_the_menus_stay_over_the_picture(self):
        self.assertIn("(MB.on?scP:Q('#sc')).getBoundingClientRect()", sc_slate_main.MAIN_JS)


if __name__ == "__main__":
    unittest.main()
