"""The update dialog in the dashboard page, and the exe's two hidden switches."""
import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import sc_csr_about
import sc_stats  # noqa: E402
import sc_update  # noqa: E402
import sc_update_ui as UI  # noqa: E402


class PageTests(unittest.TestCase):
    def test_every_state_has_a_text(self):
        """Each phase and error the updater can report is known to the page."""
        with open(sc_update.__file__, encoding="utf-8") as fh:
            src = fh.read()
        errors = set(re.findall(r'UpdateError\(\s*"(\w+)"', src)) | {"nostart", "declined", "blocked", "files"}
        for e in errors - {"game"}:
            self.assertRegex(UI.UPDATE_JS, r"\b%s:\(\)=>" % e)
        for p in sc_update.RUNNING + ("queued", "ready", "failed"):
            self.assertIn("'%s'" % p, UI.UPDATE_JS)

    def test_notes_are_escaped(self):
        self.assertIn("esc(t)", re.search(r"const text=.*", UI.UPDATE_JS)[0])
        self.assertNotIn("innerHTML=n.", UI.UPDATE_JS)

    def test_template_has_both_places(self):
        self.assertEqual(sc_stats.HTML_TEMPLATE.count("/*__UPDATE_CSS__*/"), 1)
        self.assertEqual(sc_stats.HTML_TEMPLATE.count("/*__UPDATE_JS__*/"), 1)

    def test_a_foreign_page_can_not_start_an_update(self):
        h = {"Host": "127.0.0.1:7878", "Origin": "https://evil.example"}
        self.assertFalse(sc_stats.local_request_ok("POST", h, 7878))


class SettingsTests(unittest.TestCase):
    """The Settings window: every section has its tab, every control is still there."""
    PAGE = sc_stats.HTML_TEMPLATE.replace("<!--__ABOUT__-->", sc_csr_about.html("2.0.0"))
    WINDOW = PAGE[PAGE.index('<div class="modal-back" id="dataModal">'):PAGE.index('<div class="kpop" id="kModal"')]

    def section(self, name):
        return re.search(r'<section class="set-p" id="set-%s".*?</section>' % name, self.WINDOW, re.S)[0]

    def test_a_section_for_every_tab(self):
        tabs = re.findall(r'data-set="(\w+)"', self.WINDOW)
        self.assertEqual(tabs, ["updates", "transfer", "online", "downloads", "telemetry", "kestrel", "about"])
        self.assertEqual(re.findall(r'<section class="set-p" id="set-(\w+)"', self.WINDOW), tabs)

    def test_controls_are_in_their_section(self):
        for name, ids in {"transfer": "dmExport dmExportTlm dmLogsBtn dmHint dmPasteToggle dmPastePath dmPasteGo dmImportBtn dmFile dmMsg",
                          "online": "olWhen olBtn olPrices olAgain",
                          "downloads": "dlUsed dlFree dlBar dlRows dlMsg mdlOn mdl3d dlLimit dlDays dlPause dlAll",
                          "telemetry": "tlmChannels tlmRec tlmRecord tlmDetail tlmKeep tlmMax tlmGroups tlmDisk tlmDeleteAll tlmUnmatched tlmErr",
                          "kestrel": "tlmPhone tlmPhoneBox tlmQr tlmUrl tlmNewLink tlmReadName tlmReadClip tlmPowerKeys kesErr"}.items():
            part = self.section(name)
            for i in ids.split():
                self.assertIn('id="%s"' % i, part)
                self.assertEqual(self.PAGE.count('id="%s"' % i), 1, i)
        self.assertIn("querySelector('#set-updates').append", UI.UPDATE_JS)

    def test_links_name_a_section_that_exists(self):
        links = re.findall(r"setOpen\('(\w+)'\)", self.PAGE)
        self.assertIn("telemetry", links)
        self.assertIn("kestrel", links)
        for name in links:
            self.assertIn('id="set-%s"' % name, self.WINDOW)

    def test_the_old_name_is_gone(self):
        self.assertNotRegex(self.PAGE + UI.UPDATE_JS, r"(?i)backup (&amp;|&|and) transfer")

    def test_no_element_switches_the_scrollbar_rule_off(self):
        css = self.PAGE + UI.UPDATE_CSS
        self.assertNotRegex(css, r"scrollbar-width:(?!none)")
        self.assertNotIn("scrollbar-color", css)


class LogTests(unittest.TestCase):
    def test_the_old_csr_lets_go_of_the_log(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "csr.log")
            out, err = sys.stdout, sys.stderr
            sys.stdout = sys.stderr = open(path, "w", encoding="utf-8")
            try:
                with mock.patch.dict(sc_stats._LOG, path=path), mock.patch.object(sc_stats, "app_dir", lambda: d):
                    print("before")
                    sc_stats.leave_log()
                    os.replace(path, path + ".1")          # what the new one does first
                    print("after")
                    sys.stdout.close()
            finally:
                sys.stdout, sys.stderr = out, err
            with open(path + ".1", encoding="utf-8") as fh:
                self.assertEqual(fh.read(), "before\n")
            with open(os.path.join(d, "update.log"), encoding="utf-8") as fh:
                self.assertEqual(fh.read(), "after\n")


class SwitchTests(unittest.TestCase):
    def test_self_test_writes_the_version_and_no_data(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "o.json")
            r = subprocess.run([sys.executable, os.path.join(ROOT, "sc_stats.py"), "--self-test", out], cwd=d, timeout=60)
            self.assertEqual(r.returncode, 0)
            with open(out, encoding="utf-8") as fh:
                self.assertEqual(json.load(fh), {"version": sc_stats.CSR_VERSION})
            self.assertEqual(os.listdir(d), ["o.json"])

    def test_apply_update_only_in_the_exe(self):
        r = subprocess.run([sys.executable, os.path.join(ROOT, "sc_stats.py"), "--apply-update", "a", "b", "c"], timeout=60)
        self.assertEqual(r.returncode, 2)


if __name__ == "__main__":
    unittest.main()
