"""Disconnect alerts skip the game's own menu channel closing on load-in (cause=30076, remote <local>)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_stats  # noqa: E402

# LIVE 5.0 Game.log, 2026-12-22, the second it joined a server
LOCAL = ('<2026-12-22T14:03:10.239Z> [Notice] <Channel Disconnected> cause=30076 reason="DisconnectLight" '
         'frame=2829 isRemote=0 viewState=eCVS_InGame map="megamap" gamerules="SC_Frontend" hostType="Replicant" '
         'remoteAddr=<local>:12300 localAddr=<local>:16 connection={1, 0}\n'
         '<2026-12-22T14:03:10.245Z> [Notice] <Channel Process Disconnection> cause=30076 reason="DisconnectLight" '
         'frame=2829 isRemote=0 map="megamap" gamerules="SC_Frontend" hostType="GameClient" '
         'remoteAddr=<local>:16 localAddr=<local>:12300 connection={2, 0}\n')
SERVER = ('<2026-12-22T15:10:00.000Z> [Notice] <Channel Disconnected> cause=30024 '
          'reason="Back-end services are unresponsive" frame=9 isRemote=1 remoteAddr=34.62.138.194:64320 '
          'localAddr=0.0.0.0:64090\n')
TIMEOUT = ('<2026-12-23T16:52:11.000Z> [Notice] <Channel Process Disconnection> cause=30000 '
           'reason="CNetChannel::InactivityTimerCallback connection has timed out (timeSinceRecv 30.000006 > '
           'net_inactivitytimeout 30.000000)" frame=287684 isRemote=0 map="megamap" gamerules="SC_Default" '
           'hostType="Replicant" remoteAddr=34.21.67.80:64329 localAddr=0.0.0.0:64090\n')


class LocalDisconnectTests(unittest.TestCase):
    def setUp(self):
        with sc_stats._WATCH["lock"]:
            self._saved = list(sc_stats._WATCH["events"])
            sc_stats._WATCH["events"].clear()
        self.addCleanup(self._restore)

    def _restore(self):
        with sc_stats._WATCH["lock"]:
            sc_stats._WATCH["events"][:] = self._saved

    def net(self):
        return [e for e in sc_stats._WATCH["events"] if e["kind"] == "net"]

    def test_menu_channel_close_raises_nothing(self):
        sc_stats._scan_chunk(LOCAL, "LIVE")
        self.assertEqual(self.net(), [])

    def test_server_disconnect_still_raises(self):
        sc_stats._scan_chunk(LOCAL + SERVER, "LIVE")
        self.assertEqual([e["code"] for e in self.net()], ["30024"])

    def test_timeout_does_not_blame_the_server(self):
        # LIVE 5.0 HOTFIX, 2026-12-23: the player's own WAN had dropped
        sc_stats._scan_chunk(LOCAL + TIMEOUT, "LIVE")
        ev = self.net()
        self.assertEqual([e["code"] for e in ev], ["30000"])
        self.assertEqual(ev[0]["detail"], "No data from the server for 30 s. Could be the server or "
                                          "your connection. Code 30000.")

    def test_server_fault_still_says_so(self):
        sc_stats._scan_chunk(SERVER, "LIVE")
        self.assertIn("server-side fault", self.net()[0]["detail"])


if __name__ == "__main__":
    unittest.main()
