"""The look of the pages (sc_csr_lean.py) and the typeface that is part of the page (sc_font.py)."""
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
import sc_update_ui  # noqa: E402
import sc_csr_about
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


class VersionLine(unittest.TestCase):
    """the last line of the menu: its longest text fits, in the narrow menu too"""
    CSS = sc_update_ui.UPDATE_CSS

    def rem(self, sel, prop, css):
        return float(re.search(re.escape(sel) + r"\{[^}]*?\b" + prop + r":(?:0 |[\d.]+rem )?([\d.]+)rem", css).group(1))

    def test_the_texts_fit(self):
        try:
            import io
            from PIL import ImageFont
        except ImportError:
            self.skipTest("no Pillow")
        font = ImageFont.truetype(io.BytesIO(base64.b64decode(re.search(r"base64,([^)\"']+)", sc_font.FACE).group(1))), 100)
        font.set_variation_by_axes([500])
        size, menu = self.rem(".upl", "font-size", self.CSS), self.rem(".s-nav", "width", CSS)
        room = menu - 2 * self.rem(".upl.on", "margin", self.CSS) - 2 * self.rem(".upl.on", "padding", self.CSS) - .1
        dot = .42 + self.rem(".upl", "gap", self.CSS)
        for text, more in (("Updates After You Play", 0), ("Update to beta.148", dot), ("Update to 2.10.12", dot), ("CSR Does Not Answer", dot), ("Downloading100 %", .5), ("Ready to Install", dot), ("Windows Prompt", 0)):
            self.assertLess(font.getlength(text) / 100 * size + more, room, text)
        self.assertLess(font.getlength("CSR 2.0.0-beta.148") / 100 * size, menu - 2 * 1.35)
        self.assertLess(font.getlength("beta.148") / 100 * .72, 3.6)


class Look(unittest.TestCase):
    def test_braces_close(self):
        self.assertEqual(top_rules(CSS)[1], 0)

    def test_no_shadow_token_is_none(self):
        # the windows put these in a list of shadows, a "none" in it drops the whole list
        for name in ("drop", "edge", "hds", "gos", "well", "btns", "slots"):
            values = re.findall(r"--%s:([^;]+);" % name, CSS)
            self.assertEqual(len(values), 2, name)
            self.assertNotIn("none", values, name)

    def test_overview_is_a_page_like_the_others(self):
        self.assertIn('class="s-page s-over"', sc_csr_pages.PAGES_JS)
        page = sc_stats.render_html({})
        # its own size and its raised tokens are gone
        for old in (".s-ov{", ".s-ov ", 'class="s-ov"', "lookSize", "--z:", "var(--z", ".s-band"):
            self.assertNotIn(old, page, old)
        # one gray for the hours behind the ships, in both themes
        self.assertEqual(re.findall(r"--num:([^;]+);", CSS), ["#46505a", "#b9c3cc"])
        # a rule for a shared part outside .s-page would reach the windows
        for sel, _ in top_rules(CSS)[0]:
            for part in (".s-hd", ".s-sec", ".s-plate", ".s-seg", ".s-coin", ".s-cols", ".s-tile"):
                self.assertFalse(sel.startswith(part), sel)

    def test_accent_comes_from_the_tokens(self):
        self.assertIsNone(re.search(r"#b9622f|#dd9468|#77371a", CSS))

    def test_loaded_after_the_pages(self):
        page = sc_stats.render_html({})
        self.assertGreater(page.index("flat cards: tokens"), page.index("==== ships ===="))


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
        self.assertIn("Hanken Grotesk", sc_csr_about.ABOUT_HTML)

    def test_packed_into_the_exe(self):
        with open(os.path.join(ROOT, "csr.spec"), encoding="utf-8") as fh:
            spec = fh.read()
        for name in ("sc_font", "sc_csr_lean"):
            self.assertIn('"%s"' % name, spec)
        self.assertIn('"HankenGrotesk-OFL.txt"', spec)
        with open(os.path.join(ROOT, "HankenGrotesk-OFL.txt"), encoding="utf-8") as fh:
            self.assertIn("Hanken Grotesk Project Authors", fh.read())

    def test_selected_glows(self):
        accent = re.search(r"--accent:#(\w{6});", sc_csr_steel.STEEL_CSS)[1]
        self.assertIn("--shine:rgba(%d,%d,%d," % tuple(int(accent[i:i + 2], 16) for i in (0, 2, 4)), CSS)
        for sel in (".s-sel{", ".s-facs .s-sel{", ".s-i.on{", ".s-seg>.on{", '.s-railt [aria-pressed="true"]{', '.s-gtabs [aria-pressed="true"]{',
                    '.s-typ[aria-pressed="true"]{', ".hd-st button.on{", '.set-tabs button[aria-selected="true"]{'):
            body = CSS[CSS.index(sel) + len(sel):].split("}")[0]
            self.assertRegex(body, r"--(sel|selt|shine)\b", sel)

    def test_new_tokens_are_not_in_the_old_styles(self):
        # the old light theme sets its own ones with more weight, one of the same name would win
        old = sc_stats.HTML_TEMPLATE
        for name in ("--shine", "--shine2", "--sel", "--selt", "--in", "--gp", "--card", "--l1", "--l2", "--l3", "--menu", "--one"):
            self.assertNotIn(name + ":", old, name)

    def test_every_section_is_a_card(self):
        self.assertIn(".s-plate,.s-sec,.s-bstage{position:relative;border-radius:3px;background:var(--card);box-shadow:inset 0 0 0 1px var(--l1)}", CSS)

    def test_new_pages_get_the_look(self):
        for part in (".s-bstage", ".s-mtop", ".hd-bar", ".tr-r", ".pay-r", ".s-spot", ".it-w", ".s-wx"):
            self.assertIn(part, CSS)


if __name__ == "__main__":
    unittest.main()
