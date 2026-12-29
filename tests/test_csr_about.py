"""About in the settings window: the notices stay word for word, the page comes last, the mark rests out of sight."""
import os
import re
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

import sc_csr_about
import sc_stats

TEXT = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", sc_csr_about.ABOUT_HTML))


class About(unittest.TestCase):
    def test_notices_word_for_word(self):
        for t in ("CSR is an unofficial, fan-made tool. It is not affiliated with, endorsed, sponsored, or approved by Cloud Imperium "
                  "Games (CIG) or Roberts Space Industries (RSI). “Star Citizen”, “Squadron 42”, and related names, logos and imagery "
                  "are trademarks of Cloud Imperium Rights LLC. All ship names, artwork and game data belong to their respective owners "
                  "and are shown here for informational, non-commercial use.",
                  "CSR runs on your computer. It reads your Star Citizen logs and your public RSI profile. No analytics, no tracking. "
                  "Your profile, pictures, 3D models and new versions are downloaded. None of your data is sent anywhere, with one "
                  "exception you turn on yourself: a squad shares your position and status with its members, encrypted.",
                  "Ships, places, contracts and blueprints: the game files. Pictures: the game files and the Star Citizen Wiki. "
                  "Profile and orgs: your public RSI pages.",
                  "Typeface: Hanken Grotesk, &copy; 2021 The Hanken Grotesk Project Authors, SIL Open Font License 1.1.",
                  "Provided “as is”, without warranty of any kind. Some figures are read from log text and may be approximate."):
            self.assertIn(t, TEXT)

    def test_last_tab_and_no_old_window(self):
        page = sc_stats.HTML_TEMPLATE
        self.assertEqual(re.findall(r'data-set="(\w+)"', page)[-1], "about")
        self.assertEqual(page.count("<!--__ABOUT__-->"), 1)
        self.assertNotIn("aboutModal", page)
        self.assertIn("setOpen('about')", page)

    def test_version_line(self):
        self.assertIn("Version 2.0.0-beta.43, Beta<", sc_csr_about.html("2.0.0-beta.43"))
        self.assertIn("Version 2.0.0<", sc_csr_about.html("2.0.0"))

    def test_links(self):
        for u in ("https://archelium.com", "https://github.com/archelium/csr", "KNOWN_ISSUES.md", "mailto:", "blob/main/LICENSE", "https://openfontlicense.org"):
            self.assertIn(u, sc_csr_about.ABOUT_HTML)


if __name__ == "__main__":
    unittest.main()
