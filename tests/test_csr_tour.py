"""The tour: its steps point at real parts of the page, and new installs are not asked twice."""
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import sc_csr_steel
import sc_csr_tour
import sc_stats

STEPS = re.findall(r"\['(\w+)','([^']+)','([^']+)',\[([^\n]*?)\]\]", sc_csr_tour.TOUR_JS)


class Tour(unittest.TestCase):
    def test_seven_steps(self):
        self.assertEqual([s[1] for s in STEPS],
                         ["What\\u2019s Next", "Blueprints", "Mission Plan", "Loadouts", "Record", "Kestrel K-7", "Alerts and Settings"])

    def test_every_target_exists(self):
        nav = re.search(r"const NAV=(.*?);\n", sc_csr_steel.STEEL_JS).group(1)
        for page, title, _text, targets in STEPS:
            self.assertIn("'%s'" % page, nav, title)
            for q in re.findall(r"'([^']+)'", targets):
                if q.startswith("#nav-"):
                    self.assertIn("%s:[" % q[5:], sc_csr_steel.STEEL_JS, title)      # the open pages of a group
                elif q.startswith("#"):
                    self.assertIn('id="%s"' % q[1:], sc_csr_steel.FRAME_HTML, title)
                else:
                    self.assertIn("'%s'" % re.search(r"data-(?:sec|fold)=(\w+)", q).group(1), nav, title)

    def test_short(self):
        for _page, title, text, _targets in STEPS:
            self.assertLessEqual(len(re.findall(r"\.(?:\s|$)", text)), 2, title)
            self.assertLess(len(text), 110, title)

    def test_menu_row_below_known_issues(self):
        f = sc_csr_steel.FRAME_HTML
        self.assertLess(f.index('id="issuesLnk"'), f.index('id="tourBtn"'))
        self.assertLess(f.index('id="tourBtn"'), f.index('id="aboutBtn"'))

    def test_page_has_it_once(self):
        with open(os.path.join(ROOT, "sc_stats.py"), encoding="utf-8") as fh:
            src = fh.read()
        self.assertEqual(sc_csr_tour.TOUR_JS.count("null/*__TOUR__*/"), 1)
        self.assertEqual(src.count("sc_csr_tour.TOUR_JS"), 1)
        self.assertEqual(src.count("sc_csr_tour.TOUR_CSS"), 1)
        self.assertIn("compass:", sc_stats.HTML_TEMPLATE)

    def test_no_name_twice_in_the_script(self):
        """The page is one script: a second let or const with the same name stops all of it."""
        names = re.findall(r"^(?:const|let|function) (\w+)", sc_csr_tour.TOUR_JS, re.M)
        rest = sc_stats.HTML_TEMPLATE
        for mod in ("sc_csr_steel", "sc_csr_pages", "sc_csr_bp", "sc_csr_next", "sc_csr_pages2", "sc_csr_pay", "sc_csr_space",
                    "sc_csr_places", "sc_csr_spots", "sc_csr_site", "sc_csr_weather", "sc_csr_mine", "sc_csr_hold", "sc_csr_trades",
                    "sc_csr_items", "sc_csr_loadouts", "sc_csr_show"):
            with open(os.path.join(ROOT, mod + ".py"), encoding="utf-8") as fh:
                rest += fh.read()
        for n in names:
            self.assertIsNone(re.search(r"^(?:const|let|function) (?:[^\n;]*?[,{] ?)?%s\b" % n, rest, re.M), n)


if __name__ == "__main__":
    unittest.main()
