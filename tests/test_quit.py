"""Quitting CSR asks first, in the menu and from the tray icon."""
import os
import re
import unittest
from unittest import mock

import sc_stats


class Page(unittest.TestCase):
    def test_the_menu_asks_and_only_the_dialog_quits(self):
        with open(sc_stats.__file__, encoding="utf-8") as fh:
            src = fh.read()
        self.assertIn("sb.onclick=quitAsk", src)
        self.assertEqual(len(re.findall(r"\bcsrShutdown\b", src)), 2)       # the function and the answer
        self.assertRegex(src, r"function quitAsk\(\)\{[^\n]*sureAsk\(\{at:\$\('#scopeBtn'\),t:'Quit CSR\?'[^\n]*\},csrShutdown\); \}")


@unittest.skipUnless(os.name == "nt", "Windows only")
class Tray(unittest.TestCase):
    def setUp(self):
        import csr_tray
        self.m = csr_tray

    def quit_item(self, answer):
        done = []
        with mock.patch.object(self.m, "Tray") as T, mock.patch.object(self.m, "ask", return_value=answer), \
                mock.patch.dict(sc_stats.TRAY), mock.patch.object(sc_stats, "_EVENT_HOOKS", []):
            sc_stats.start_tray("http://127.0.0.1/", None, lambda: done.append(1))
            dict(i for i in T.call_args[0][1] if i)["Quit CSR"]()
        return done

    def test_no_keeps_csr_running(self):
        self.assertEqual(self.quit_item(False), [])

    def test_yes_quits(self):
        self.assertEqual(self.quit_item(True), [1])

    def test_answers(self):
        with mock.patch.object(self.m, "user32") as u:
            for code, want in ((6, True), (7, False), (0, True)):
                u.MessageBoxW.return_value = code
                self.assertIs(self.m.ask("CSR", "?"), want)

    def test_one_window_at_a_time(self):
        with self.m._asking, mock.patch.object(self.m, "user32") as u:
            self.assertFalse(self.m.ask("CSR", "?"))
            u.MessageBoxW.assert_not_called()


if __name__ == "__main__":
    unittest.main()
