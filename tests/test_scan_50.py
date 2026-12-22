"""5.0 LIVE Game.log changes for the career scan: no Handle[...] login line, so the handle
comes from the connection's nickname, and <LoginCompleted> counts as normal logging."""
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_stats  # noqa: E402

DAY = "2026-12-21"


def line(hms, body):
    return f"<{DAY}T{hms}Z> {body}\n"


LOGIN_50 = line("02:42:32.849", "[Notice] <LoginCompleted> LoginCompleted message [Team_GameServices][Login]")
CONNECT_50 = line("02:42:38.680", '[Notice] <Expect Incoming Connection> session=bbb6f0570609c0ea '
                                  'node_id=00000000-0000-0000-0000-00000052964e nickname="TestPilot" '
                                  'playerGEID=204821712526 [Team_Network][Network][Gateway]')
LOGIN_410 = line("02:42:32.849", "[Notice] <Legacy login response> [CIG-net] User Login Success - "
                                 "Handle[OldName] - Time[282978703] [Team_GameServices][Login]")


def scan(text):
    with tempfile.TemporaryDirectory() as d:
        p = os.path.join(d, "Game.log")
        with open(p, "w", encoding="utf-8") as fh:
            fh.write(line("02:40:00.000", "Log started") + text + line("03:30:00.000", "end"))
        return sc_stats.scan_log(p)


class Scan50Tests(unittest.TestCase):
    def test_handle_from_connection_nickname(self):
        self.assertEqual(scan(LOGIN_50 + CONNECT_50)["handle"], "TestPilot")

    def test_login_line_wins_over_nickname(self):
        self.assertEqual(scan(LOGIN_410 + CONNECT_50)["handle"], "OldName")

    def test_login_completed_is_normal_logging(self):
        # 50 min, no gameplay: without a login line this used to read as a reduced-logging build
        self.assertFalse(scan(LOGIN_50 + CONNECT_50)["limited"])
        self.assertTrue(scan(CONNECT_50)["limited"])


class Deaths50Tests(unittest.TestCase):
    def test_50_deaths_from_telemetry(self):
        s = {"patch": "5.0", "deaths": 0, "_tlm": {"n_dead": 2}}
        self.assertEqual(sc_stats._session_deaths(s), 2)

    def test_log_deaths_win(self):
        self.assertEqual(sc_stats._session_deaths({"patch": "5.0", "deaths": 1, "_tlm": {"n_dead": 3}}), 1)

    def test_older_patch_never_takes_telemetry(self):
        self.assertEqual(sc_stats._session_deaths({"patch": "4.10", "deaths": 0, "_tlm": {"n_dead": 3}}), 0)

    def test_no_recording(self):
        self.assertEqual(sc_stats._session_deaths({"patch": "5.0", "deaths": 0}), 0)
        self.assertEqual(sc_stats._session_deaths({"patch": None, "deaths": 0}), 0)


if __name__ == "__main__":
    unittest.main()
