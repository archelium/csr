"""A test copy of CSR shows that it is one, the installed one never does."""
import os
import sys
import unittest
from unittest import mock

import sc_csr_steel
import sc_stats
import sc_test_mark as T

PAGES = (sc_stats.FIRST_HTML, sc_stats.BOOT_HTML, sc_stats.ONBOARD_HTML, sc_stats.LIVE_HTML)


class Pages(unittest.TestCase):
    def test_normal(self):
        with mock.patch.dict(os.environ):
            os.environ.pop("CSR_TEST", None)
            for p in PAGES:
                self.assertNotIn("<title>TEST", p())
                self.assertNotIn(T.HEAD, p())
                self.assertNotIn(T.PLATE, p())
            self.assertEqual(T.page("<title>CSR</title>"), "<title>CSR</title>")

    def test_test_copy(self):
        with mock.patch.dict(os.environ, CSR_TEST="1"):
            for p in PAGES:
                self.assertEqual(p().count("<title>TEST \u00b7 "), 1)
            h = T.page("<title>CSR</title>" + sc_csr_steel.ICON)
        self.assertIn("window.CSR_TEST=1", h)
        self.assertIn("%23d4009a", h)
        self.assertEqual(h.count("</svg>"), 1)

    def test_kestrels_name_plate(self):
        with mock.patch.dict(os.environ, CSR_TEST="1"):
            h = sc_stats.LIVE_HTML()
        self.assertIn('<b>KESTREL</b><i class="tst">TEST</i>', h)
        self.assertIn(T.PLATE + "</head>", h)

    def test_a_page_without_an_icon(self):
        with mock.patch.dict(os.environ, CSR_TEST="1"):
            self.assertTrue(T.page("<title>K</title><svg></svg>").endswith("<svg></svg>"))


@unittest.skipUnless(os.name == "nt", "Windows only")
class Tray(unittest.TestCase):
    def tray(self, **env):
        import csr_tray
        with mock.patch.dict(os.environ), mock.patch.object(csr_tray, "Tray") as t, \
                mock.patch.dict(sc_stats.TRAY), mock.patch.object(sc_stats, "_EVENT_HOOKS", []):
            os.environ.pop("CSR_TEST", None)
            os.environ.update(env)
            sc_stats.start_tray("http://127.0.0.1:7881/", None, None)
            sc_stats.tray_tip("CSR \u00b7 scanning your logs")
            return t.call_args, t.return_value.set_tip.call_args[0][0]

    def test_normal(self):
        c, tip = self.tray()
        self.assertTrue(c[0][1][0][0].startswith("!Open"))
        self.assertIn("Start with Windows", [i[0] for i in c[0][1] if i])
        self.assertTrue(c[1]["ico_path"].endswith("csr.ico"))
        self.assertEqual((c[1]["own"], tip), (False, "CSR \u00b7 scanning your logs"))

    def test_test_copy(self):
        c, tip = self.tray(CSR_TEST="1")
        want = "CSR TEST, port 7881, " + T.folder()
        self.assertEqual((c[0][0], c[0][1][0][0], tip), (want, want, want))
        self.assertNotIn("Start with Windows", [i[0] for i in c[0][1] if i])
        self.assertTrue(c[1]["own"] and os.path.isfile(c[1]["ico_path"]))

    def test_the_autostart_entry_is_the_installed_ones(self):
        """the registry is a stand-in here, this never touches the real entry"""
        reg = mock.MagicMock()
        reg.QueryValueEx.return_value = ("other", 1)
        with mock.patch.dict(sys.modules, winreg=reg), mock.patch.dict(os.environ, CSR_TEST="1"):
            self.assertIsNone(sc_stats.autostart_state())       # None: Settings has no switch
            self.assertFalse(sc_stats.set_autostart(True))
            self.assertFalse(sc_stats.set_autostart(False))
            self.assertEqual(reg.mock_calls, [])
            os.environ.pop("CSR_TEST")
            self.assertIs(sc_stats.autostart_state(), False)
            self.assertTrue(sc_stats.set_autostart(True))
            reg.SetValueEx.assert_called_once()


if __name__ == "__main__":
    unittest.main()
