"""Game actions (TriggerGameAction): the request bytes, the game's answer, refusals, and
CSR's own allowlist of what Kestrel may send."""
import os
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from tests.tlm_helpers import enc_field  # noqa: E402
import sc_telemetry as tlm  # noqa: E402
import sc_stats  # noqa: E402


def reply(status, message=""):
    b = enc_field(1, 0, status)
    if message:
        b += enc_field(2, 2, message.encode())
    return b


class FakeCall:
    """Stands in for GrpcStream: yields one reply, or raises."""
    made = []

    def __init__(self, host, port, path, request=b"", timeout=5.0, read_timeout=None, passphrase=None):
        FakeCall.made.append({"path": path, "request": request, "passphrase": passphrase})

    def messages(self):
        r = FakeCall.result
        if isinstance(r, Exception):
            raise r
        yield r

    def close(self):
        pass


class TriggerTests(unittest.TestCase):
    def setUp(self):
        FakeCall.made = []

    def run_trigger(self, result, name="v_lights", hold_ms=0):
        FakeCall.result = result
        with mock.patch.object(tlm, "GrpcStream", FakeCall), \
                mock.patch.object(tlm, "read_passphrase", lambda d: "pp"):
            return tlm.trigger_action("C:/LIVE", name, hold_ms)

    def test_request_bytes(self):
        self.assertEqual(tlm.trigger_request("v_lights"), b"\x0a\x08v_lights")
        self.assertEqual(tlm.trigger_request("v_invoke_ping", 600), b"\x0a\x0dv_invoke_ping\x10\xd8\x04")

    def test_ok(self):
        r = self.run_trigger(reply(1))
        self.assertEqual(r, {"status": "OK", "message": ""})
        self.assertEqual(FakeCall.made[0]["path"], tlm.TRIGGER_PATH)
        self.assertEqual(FakeCall.made[0]["passphrase"], "pp")

    def test_game_statuses(self):
        self.assertEqual(self.run_trigger(reply(4, "too fast"))["status"], "RATE_LIMITED")
        self.assertEqual(self.run_trigger(reply(7))["status"], "FILTERED")
        self.assertEqual(self.run_trigger(reply(2))["status"], "UNKNOWN_ACTION")

    def test_refused_passphrase(self):
        r = self.run_trigger(tlm.GrpcStatusError(16, "Missing or wrong telemetry passphrase."))
        self.assertEqual(r["status"], "REFUSED")

    def test_other_grpc_error_keeps_the_game_text(self):
        r = self.run_trigger(tlm.GrpcStatusError(9, "Trigger actions are disabled"))
        self.assertEqual(r["status"], "ERROR")
        self.assertEqual(r["code"], 9)
        self.assertIn("disabled", r["message"])

    def test_game_not_running(self):
        def refuse(*a, **k):
            raise ConnectionRefusedError("refused")
        with mock.patch.object(tlm, "GrpcStream", refuse):
            self.assertEqual(tlm.trigger_action("C:/LIVE", "v_lights")["status"], "OFFLINE")


class SlateActionTests(unittest.TestCase):
    def setUp(self):
        sc_stats._ACTION_LAST.clear()
        self.sent = []
        p1 = mock.patch.object(sc_stats, "tlm_channel_now", lambda: ("LIVE", "C:/LIVE"))
        p2 = mock.patch.object(sc_telemetry_mod(), "trigger_action",
                               lambda d, n, h=0: self.sent.append(n) or {"status": "OK", "message": ""})
        for p in (p1, p2):
            p.start()
            self.addCleanup(p.stop)

    def test_allowed_action_is_sent(self):
        r = sc_stats.slate_action({"action": "v_toggle_landing_system"})
        self.assertTrue(r["ok"])
        self.assertEqual(self.sent, ["v_toggle_landing_system"])

    def test_only_deck_actions(self):
        for bad in ("v_salvage_toggle_gimbal_mode", "v_attack1_group1", "v_jettison_cargo", "", None, 5, "v_lights\n"):
            r = sc_stats.slate_action({"action": bad})
            self.assertFalse(r["ok"])
            self.assertEqual(r["status"], "NOT_ALLOWED")
        self.assertEqual(self.sent, [])

    def test_deck_set_matches_decisions(self):
        A = sc_stats.SLATE_ACTIONS
        for a in ("v_self_destruct", "v_eject", "v_emergency_exit", "v_transform_cycle", "mobiglas",
                  "v_starmap", "toggleEquipHelmet", "toggle_flashlight", "visor_wipe", "emote_wave"):
            self.assertIn(a, A)
        for a in ("v_set_missile_mode", "v_exit", "v_master_mode_set_stealth"):   # the game doesn't allow these
            self.assertNotIn(a, A)

    def test_double_tap_is_dropped(self):
        sc_stats.slate_action({"action": "v_lights"})
        r = sc_stats.slate_action({"action": "v_lights"})
        self.assertEqual(r["status"], "RATE_LIMITED")
        self.assertEqual(self.sent, ["v_lights"])

    def test_failed_with_actions_off_in_profile(self):
        # LIVE 5.0.205 with Game Telemetry Actions off: status FAILED, no text
        with mock.patch.object(sc_telemetry_mod(), "trigger_action", lambda d, n, h=0: {"status": "FAILED", "message": ""}), \
                mock.patch.object(sc_telemetry_mod(), "read_profile", lambda d: {"enabled": True, "actions": False, "passphrase": "x"}):
            self.assertEqual(sc_stats.slate_action({"action": "v_lights"})["status"], "ACTIONS_OFF")
        sc_stats._ACTION_LAST.clear()
        with mock.patch.object(sc_telemetry_mod(), "trigger_action", lambda d, n, h=0: {"status": "FAILED", "message": ""}), \
                mock.patch.object(sc_telemetry_mod(), "read_profile", lambda d: {"enabled": True, "actions": True, "passphrase": "x"}):
            self.assertEqual(sc_stats.slate_action({"action": "v_lights"})["status"], "FAILED")

    def test_no_game(self):
        with mock.patch.object(sc_stats, "tlm_channel_now", lambda: None):
            self.assertEqual(sc_stats.slate_action({"action": "v_lights"})["status"], "NO_GAME")


def sc_telemetry_mod():
    return sc_stats.sc_telemetry


if __name__ == "__main__":
    unittest.main()
