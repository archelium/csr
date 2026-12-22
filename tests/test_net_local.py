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


if __name__ == "__main__":
    unittest.main()
