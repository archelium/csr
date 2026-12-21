"""Telemetry auth: the passphrase from user.cfg goes out as a Bearer header."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_telemetry  # noqa: E402


class PassphraseTests(unittest.TestCase):
    def test_read_passphrase(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIsNone(sc_telemetry.read_passphrase(tmp))
            with open(os.path.join(tmp, "user.cfg"), "w", encoding="utf-8") as fh:
                fh.write("g_language = english\nserver.game.telemetry.passphrase = Secret-123\n")
            self.assertEqual(sc_telemetry.read_passphrase(tmp), "Secret-123")
        self.assertIsNone(sc_telemetry.read_passphrase(None))

    def test_bearer_header_sent_only_with_passphrase(self):
        with_pass = sc_telemetry._request_headers("127.0.0.1:2942", sc_telemetry.STREAM_PATH, "abc")
        self.assertIn(b"authorization", with_pass)
        self.assertIn(b"Bearer abc", with_pass)
        without = sc_telemetry._request_headers("127.0.0.1:2942", sc_telemetry.STREAM_PATH)
        self.assertNotIn(b"authorization", without)


if __name__ == "__main__":
    unittest.main()
