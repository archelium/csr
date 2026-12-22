"""Telemetry auth on 5.0: the passphrase comes from the game profile (user.cfg as fallback),
goes out as a Bearer header, and a refusal from the game ends the call with its gRPC status."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_telemetry  # noqa: E402


def write_profile(channel_dir, enabled="1", passphrase="FromProfile-17ch", actions="0", profile="default"):
    d = os.path.join(channel_dir, "USER", "client", "0", "Profiles", profile)
    os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, "attributes.xml"), "w", encoding="utf-8") as fh:
        fh.write('<Attributes Version="1">\n'
                 ' <Attr name="AudioMasterVolume" value="0.8"/>\n'
                 f' <Attr name="GameTelemetryEnabled" value="{enabled}"/>\n'
                 f' <Attr name="GameTelemetryPassphrase" value="{passphrase}"/>\n'
                 f' <Attr name="GameTelemetryTriggerActions" value="{actions}"/>\n'
                 '</Attributes>\n')


def write_cfg(channel_dir, text):
    with open(os.path.join(channel_dir, "user.cfg"), "w", encoding="utf-8") as fh:
        fh.write(text)


class PassphraseTests(unittest.TestCase):
    def test_none_without_profile_or_cfg(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertIsNone(sc_telemetry.read_passphrase(tmp))
        self.assertIsNone(sc_telemetry.read_passphrase(None))

    def test_profile_passphrase(self):
        with tempfile.TemporaryDirectory() as tmp:
            write_profile(tmp)
            self.assertEqual(sc_telemetry.read_passphrase(tmp), "FromProfile-17ch")

    def test_profile_wins_over_user_cfg(self):
        with tempfile.TemporaryDirectory() as tmp:
            write_profile(tmp)
            write_cfg(tmp, "server.game.telemetry.passphrase = FromCfg\n")
            self.assertEqual(sc_telemetry.read_passphrase(tmp), "FromProfile-17ch")

    def test_user_cfg_fallback(self):
        with tempfile.TemporaryDirectory() as tmp:
            write_profile(tmp, passphrase="")
            write_cfg(tmp, "g_language = english\nserver.game.telemetry.passphrase = Secret-123\n")
            self.assertEqual(sc_telemetry.read_passphrase(tmp), "Secret-123")

    def test_xml_escapes_decoded(self):
        with tempfile.TemporaryDirectory() as tmp:
            write_profile(tmp, passphrase="a&amp;b&lt;c&quot;d")
            self.assertEqual(sc_telemetry.read_passphrase(tmp), 'a&b<c"d')

    def test_read_profile_flags(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(sc_telemetry.read_profile(tmp),
                             {"enabled": None, "actions": None, "passphrase": None})
            write_profile(tmp, enabled="0", passphrase="", actions="1")
            self.assertEqual(sc_telemetry.read_profile(tmp),
                             {"enabled": False, "actions": True, "passphrase": None})

    def test_read_profile_missing_switch_is_off(self):
        # LIVE 5.0.205 drops GameTelemetryTriggerActions from attributes.xml when it's switched off
        with tempfile.TemporaryDirectory() as tmp:
            d = os.path.join(tmp, "USER", "client", "0", "Profiles", "default")
            os.makedirs(d)
            with open(os.path.join(d, "attributes.xml"), "w", encoding="utf-8") as fh:
                fh.write('<Attr name="GameTelemetryEnabled" value="1"/>\n')
            r = sc_telemetry.read_profile(tmp)
            self.assertIs(r["enabled"], True)
            self.assertIs(r["actions"], False)

    def test_bearer_header_sent_only_with_passphrase(self):
        with_pass = sc_telemetry._request_headers("127.0.0.1:2942", sc_telemetry.STREAM_PATH, "abc")
        self.assertIn(b"authorization", with_pass)
        self.assertIn(b"Bearer abc", with_pass)
        without = sc_telemetry._request_headers("127.0.0.1:2942", sc_telemetry.STREAM_PATH)
        self.assertNotIn(b"authorization", without)


class GrpcStatusTests(unittest.TestCase):
    # Trailers as LIVE 5.0.205 sent them to a call without the passphrase (2026-12-21).
    REFUSED = (b"@\x0ccontent-type\x10application/grpc@\x0bgrpc-status\x0216@\x0cgrpc-messageQ"
               b"Missing or wrong telemetry passphrase. Send 'authorization: Bearer <passphrase>'.")

    def test_status_from_trailers(self):
        self.assertEqual(sc_telemetry.grpc_status(self.REFUSED), 16)
        self.assertEqual(sc_telemetry.grpc_status(b"@\x0bgrpc-status\x0214"), 14)
        self.assertIsNone(sc_telemetry.grpc_status(b"\x88"))

    def test_refusal_is_a_status_error(self):
        e = sc_telemetry.GrpcStatusError(16, "x")
        self.assertIsInstance(e, ConnectionError)
        self.assertTrue(e.refused)
        self.assertTrue(sc_telemetry.GrpcStatusError(14, "x").refused)
        self.assertFalse(sc_telemetry.GrpcStatusError(13, "x").refused)


if __name__ == "__main__":
    unittest.main()
