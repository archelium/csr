"""The look away from the Overview (sc_csr_lean.py) and the typeface that is part of the page (sc_font.py)."""
import base64
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import sc_csr_lean  # noqa: E402
import sc_csr_pages  # noqa: E402
import sc_csr_steel  # noqa: E402
import sc_font  # noqa: E402
import sc_stats  # noqa: E402

CSS = re.sub(r"/\*.*?\*/", "", sc_csr_lean.LEAN_CSS, flags=re.S)


def top_rules(css):
    """[selector, body] of the rules that stand in no other one."""
    out, depth, start, sel = [], 0, 0, ""
    for i, c in enumerate(css):
        if c == "{":
            if not depth:
                sel, start = css[start:i].strip(), i + 1
            depth += 1
        elif c == "}":
            depth -= 1
            if not depth:
                out.append((sel, css[start:i]))
                start = i + 1
    return out, depth


class Look(unittest.TestCase):
    def test_braces_close(self):
        self.assertEqual(top_rules(CSS)[1], 0)

    def test_no_shadow_token_is_none(self):
        # the windows put these in a list of shadows, a "none" in it drops the whole list
        for name in ("drop", "edge", "hds", "gos", "well", "btns", "slots"):
            values = re.findall(r"--%s:([^;]+);" % name, CSS)
            self.assertEqual(len(values), 2, name)
            self.assertNotIn("none", values, name)

    def test_overview_keeps_its_look(self):
        rules = top_rules(CSS)[0]
        self.assertEqual([b for s, b in rules if s == ".s-ov"], ["zoom:var(--z,1);height:calc(100vh/var(--z,1))"])
        self.assertIn('class="s-ov"', sc_csr_pages.PAGES_JS)
        # a rule for a shared part outside .s-page would reach the Overview
        for sel, _ in rules:
            for part in (".s-hd", ".s-sec", ".s-plate", ".s-seg", ".s-coin", ".s-cols", ".s-tile"):
                self.assertFalse(sel.startswith(part), sel)
        for sel in (":root,.s-ov{", ':root[data-theme="light"],:root[data-theme="light"] .s-ov{'):
            self.assertIn(sel, sc_csr_steel.STEEL_CSS)

    def test_accent_comes_from_the_tokens(self):
        self.assertIsNone(re.search(r"#b9622f|#dd9468|#77371a", CSS))

    def test_loaded_after_the_pages(self):
        page = sc_stats.render_html({})
        self.assertGreater(page.index("Open Lines: tokens"), page.index("==== ships ===="))


class Typeface(unittest.TestCase):
    def test_is_in_the_page_once(self):
        page = sc_stats.render_html({})
        self.assertEqual(page.count("@font-face{font-family:'Hanken Grotesk'"), 1)
        self.assertEqual(base64.b64decode(sc_font.WOFF2)[:4], b"wOF2")

    def test_first_in_the_list(self):
        self.assertIn('--font-display:"Hanken Grotesk",', sc_csr_steel.STEEL_CSS)

    def test_nothing_from_the_web(self):
        self.assertNotIn("fonts.g", sc_stats.render_html({}))

    def test_licence_goes_with_it(self):
        self.assertIn("SIL Open Font License, Version 1.1", sc_font.__doc__)
        for name in ("DISCLAIMER.md",):
            with open(os.path.join(ROOT, name), encoding="utf-8") as fh:
                self.assertIn("Hanken Grotesk", fh.read())
        self.assertIn("Hanken Grotesk", sc_stats.HTML_TEMPLATE)

    def test_packed_into_the_exe(self):
        with open(os.path.join(ROOT, "csr.spec"), encoding="utf-8") as fh:
            spec = fh.read()
        for name in ("sc_font", "sc_csr_lean"):
            self.assertIn('"%s"' % name, spec)
        self.assertIn('"HankenGrotesk-OFL.txt"', spec)
        with open(os.path.join(ROOT, "HankenGrotesk-OFL.txt"), encoding="utf-8") as fh:
            self.assertIn("Hanken Grotesk Project Authors", fh.read())

    def test_new_pages_get_the_look(self):
        for part in (".s-bstage", ".s-mtop", ".hd-bar", ".tr-r", ".pay-r", ".s-spot"):
            self.assertIn(part, CSS)


if __name__ == "__main__":
    unittest.main()
