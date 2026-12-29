"""The bottom of the menu: Kestrel, Alerts and Settings, and one menu behind the name with the rest."""
import re
import unittest

import sc_csr_steel
import sc_stats


class Foot(unittest.TestCase):
    PAGE = sc_csr_steel.FRAME_HTML

    def test_everything_the_old_icons_did_is_there_once(self):
        for i in ("navKestrel", "bellBtn", "bellBadge", "dataBtn", "scopeBtn", "acctList", "refreshBtn", "themeBtn", "themeIc", "themeTx",
                  "issuesLnk", "aboutBtn", "aboutVer", "smState", "smBody", "smActs", "gen", "mainHint", "hintSet", "hintNo"):
            self.assertEqual(self.PAGE.count(f'id="{i}"'), 1, i)

    def test_every_row_has_a_name(self):
        for m in re.finditer(r'<(?:button|a) class="(?:am|s-i|s-kes)[^"]*"[^>]*>(.*?)</(?:button|a)>', self.PAGE, re.S):
            self.assertTrue(re.sub(r"<[^>]+>|&\w+;", "", m[1]).strip(), m[0][:120])

    def test_accounts_are_folded(self):
        with open(sc_stats.__file__, encoding="utf-8") as fh:
            src = fh.read()
        a = src[src.index("let acctOpen=false"):src.index("// ---- first-run")]
        self.assertIn("(acctOpen?`<div class=\"am-x\">", a)          # the list is only there when it was opened
        self.assertIn("if(!on&&acctOpen) acctFold(false)", src)       # and folds with the menu
        self.assertRegex(sc_csr_steel.STEEL_CSS if hasattr(sc_csr_steel, "STEEL_CSS") else open(sc_csr_steel.__file__, encoding="utf-8").read(), r"\.am-l\{max-height:")

    def test_the_script_asks_for_no_part_that_is_gone(self):
        with open(sc_stats.__file__, encoding="utf-8") as fh:
            src = fh.read()
        for gone in ("#statusBtn", "#statusMenu", "#statusTx", "#chanSel", "#acctSel", "#mainBtn", "statusMenu("):
            self.assertNotIn(gone, src, gone)
        for ic in re.findall(r'data-ic="(\w+)"', self.PAGE):
            self.assertRegex(src, rf"\n  {ic}:_SVG", ic)


if __name__ == "__main__":
    unittest.main()
