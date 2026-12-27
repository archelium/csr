"""Off a server: which state is shown, how a visit is read from Game.log, what is kept."""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_livelog  # noqa: E402
import sc_off  # noqa: E402

NET = ('<%s> [Notice] <Channel %s> cause=%s reason="x" frame=1 isRemote=1 map="megamap" gamerules="%s" hostType="Replicant" '
       'remoteAddr=%s localAddr=0.0.0.0:1')
SHARD = "pub_euw1b_13459838_140"


def at(s):
    return "2026-12-26T02:%02d:%02d.000Z" % (s // 60, s % 60)


def menu(s):
    return "<%s> Requesting game mode Frontend_Main/SC_Frontend" % at(s)


def join(s, shard=SHARD):
    return "<%s> [Notice] <Join PU> address[1.2.3.4] port[5] shard[%s] locationId[1]" % (at(s), shard)


def loaded(s, secs=37.2, what="Nyx"):
    return "<%s> Loading screen for %s : SC_Frontend closed after %s seconds" % (at(s), what, secs)


def drop(s, code, how="Disconnected"):
    return NET % (at(s), how, code, "SC_Default", "1.2.3.4:5")


def local(s):
    return NET % (at(s), "Disconnected", "30076", "SC_Frontend", "<local>")


def log(*lines):
    st = sc_livelog.LogState()
    for ln in lines:
        st.feed(ln)
    return st


def live(state, shard=None, actor=None, mode=None):
    snap = {"game": {"state": state, "game_mode": mode, "debug": {"shard_id": shard or "local_shard"}}}
    if actor:
        snap["actor"] = actor
    return {"state": "live", "snapshot": snap}


T0 = sc_livelog.line_time(join(100))
ACTOR = {"state": {"location": {"hierarchy": [{"id": "NyxSolarSystem", "display_name": "Nyx System"},
                                              {"id": "x", "display_name": "Stanton Gateway"}]}}}


class LogTests(unittest.TestCase):
    def test_phases_of_a_visit(self):
        st = log(menu(5))
        self.assertEqual(st.state()["play"]["phase"], "menu")
        self.assertIsNone(st.state()["play"]["end"])
        st.feed(join(100)), st.feed(local(100))
        self.assertEqual((st.state()["play"]["phase"], st.state()["play"]["visit"]), ("join", None))
        st.feed(loaded(140))
        p = st.state()["play"]
        self.assertEqual((p["phase"], p["visit"]["shard"], p["visit"]["t0"], p["loads"]), ("in", SHARD, T0, [[T0 + 40, 37.2]]))
        st.feed(drop(300, "30016")), st.feed(menu(300))
        p = st.state()["play"]
        self.assertEqual((p["phase"], p["visit"]["t1"], p["visit"]["code"]), ("menu", T0 + 200, "30016"))
        self.assertFalse(sc_off.lost(p["end"]))

    def test_a_timeout_only_logs_the_second_line(self):         # LIVE 5.0, 2026-12-21
        p = log(menu(5), join(100), loaded(140), drop(300, "30000", "Process Disconnection"), menu(300)).state()["play"]
        self.assertEqual(p["end"], {"code": "30000", "t": T0 + 200, "join": False})
        self.assertTrue(sc_off.lost(p["end"]))

    def test_a_failed_join_keeps_the_visit_before(self):        # LIVE 5.0, 2026-12-24: 41070 after 720 s
        p = log(menu(5), join(100), loaded(140), drop(300, "30016"), menu(300), join(320, "pub_b"),
                drop(900, "41070", "Process Disconnection"), menu(900)).state()["play"]
        self.assertEqual((p["end"]["code"], p["end"]["join"], p["visit"]["shard"]), ("41070", True, SHARD))

    def test_the_menu_after_an_arena_match_is_no_lost_connection(self):
        p = log(join(100), loaded(140), drop(300, "30000"), menu(300), loaded(400, 9, "EA_Map_Mode"), menu(500)).state()["play"]
        self.assertFalse(sc_off.lost(p["end"]))
        self.assertEqual(p["visit"]["t1"], T0 + 200)

    def test_what_happened_on_the_visit(self):
        st = log(join(100), loaded(140))
        st._notice("Contract Accepted: Clear It", T0 + 50, mid="a-1")
        st.feed("<x> <EndMission> Ending mission for player. MissionId[a-1] CompletionType[Complete]", T0 + 90)      # comes first in 5.0
        st._notice("Contract Complete: Clear It", T0 + 90, mid="a-1")
        st._notice("Contract Complete: Clear It", T0 + 91, mid="a-1")       # said twice, counted once
        v = st.state()["play"]["visit"]
        self.assertEqual([(e["k"], e["n"], e["t"]) for e in v["ev"]], [("done", "Clear It", T0 + 90)])
        self.assertEqual(v["n"], {"done": 1, "kill": 0, "death": 0, "bp": 0})
        st.feed(drop(300, "30016")), st.feed(menu(300))
        st._notice("Contract Failed: Clear It", T0 + 260, mid="a-1")
        self.assertEqual(len(st.state()["play"]["visit"]["ev"]), 1)         # the menu adds nothing


class DecideTests(unittest.TestCase):
    def test_states(self):
        now = 1000
        for want, tlm, play in (
                (None, live("IN_GAME", SHARD, ACTOR), {"phase": "in"}),
                (None, live("IN_GAME", SHARD), {"phase": "in"}),                    # respawn: no actor for seconds
                (None, live("IN_GAME"), {"phase": "in"}),                           # Arena Commander
                ("menu", live("FRONT_END"), {"phase": "menu", "end": None}),
                ("menu", live("FRONT_END", SHARD, ACTOR), {"phase": "in"}),         # leaving, the actor is still there
                ("menu", live("LOADING"), {"phase": "menu"}),
                ("join", live("LOADING"), {"phase": "join"}),
                ("join", live("LOADING", SHARD, ACTOR), {"phase": "in"}),
                ("join", live("LOADING"), {"phase": "in"}),                         # no debug info: the log is seconds ahead
                ("lost", live("FRONT_END"), {"phase": "menu", "end": {"code": "30000", "t": 990}}),
                ("lost", live("LOADING"), {"phase": "menu", "end": {"code": "41070", "t": 990, "join": True}}),
                ("menu", live("FRONT_END"), {"phase": "menu", "end": {"code": "30000", "t": 100}}),
                ("menu", live("FRONT_END"), {"phase": "menu", "end": {"code": "30016", "t": 990}}),
                ("closed", {"state": "idle", "snapshot": {"actor": ACTOR}}, {"phase": "quit"}),
                ("nodata", {"state": "waiting", "snapshot": {"actor": ACTOR}}, {"phase": "in"}),
                (None, {"state": "live", "snapshot": {"actor": ACTOR}}, None),      # 4.10 sends no game block
                (None, {"state": "live", "snapshot": {"x": 1}}, None),
                ("join", {"state": "live", "snapshot": {"x": 1}}, {"phase": "join"})):
            self.assertEqual(sc_off.decide(tlm, play, now), want, (tlm, play))


class KeeperTests(unittest.TestCase):
    def setUp(self):
        td = tempfile.TemporaryDirectory()
        self.addCleanup(td.cleanup)
        self.file = os.path.join(td.name, sc_off.FILE)
        self.now = T0 + 60
        self.k = self.keeper()

    def keeper(self):
        return sc_off.Keeper(lambda: self.file, lambda: self.now)

    def test_a_short_gap_in_play_shows_nothing(self):
        st = log(join(100), loaded(140)).state()
        self.assertIsNone(self.k.step(live("IN_GAME", SHARD, ACTOR), st))
        for _ in range(7):
            self.now += 2
            self.assertIsNone(self.k.step({"state": "waiting", "snapshot": {}}, st))
        self.assertIsNone(self.k.step(live("IN_GAME", SHARD, ACTOR), st))
        self.now += 14
        self.assertIsNone(self.k.step({"state": "waiting", "snapshot": {}}, st))        # counted from the new gap
        self.now += 15
        self.assertEqual(self.k.step({"state": "waiting", "snapshot": {}}, st)["st"], "nodata")

    def test_no_data_from_the_start(self):
        self.assertEqual(self.k.step({"state": "off", "reason": "port", "snapshot": {}}, log(menu(5)).state())["reason"], "port")
        k = self.keeper()
        self.assertIsNone(k.step({"state": "waiting", "snapshot": {}}, log(join(100), loaded(140)).state()))  # CSR just started

    def test_last_visit_outlives_the_game(self):
        st = log(join(100), loaded(140))
        st._notice("Contract Accepted: Clear It", T0 + 50, mid="a-1")
        self.k.step(live("IN_GAME", SHARD, ACTOR), st.state())
        self.now += 100
        self.k.step(live("IN_GAME", SHARD, ACTOR), st.state())
        k = self.keeper()                                   # crash: a new CSR, a new Game.log
        self.now += 500
        off = k.step(live("FRONT_END"), log(menu(700)).state(), names={SHARD: "calm_seas"})
        last = off["last"]
        self.assertEqual((off["st"], last["shard"], last["name"], last["t1"]), ("menu", SHARD, "calm_seas", T0 + 160))
        self.assertEqual(last["place"], {"n": "Stanton Gateway", "sys": "nyx", "t": T0 + 160})
        self.assertEqual([c["n"] for c in last["open"]], ["Clear It"])

    def test_join_names_the_new_server_only(self):
        st = log(join(100), loaded(140), drop(300, "30016"), menu(300))
        self.now = T0 + 230
        self.k.step(live("FRONT_END"), st.state())
        off = self.k.step(live("LOADING"), st.state())
        self.assertEqual((off["st"], off["shard"]), ("menu", None))
        st.feed(join(330, "pub_use1b_1_020"))
        self.now = T0 + 234
        off = self.k.step(live("LOADING"), st.state(), names={SHARD: "old", "pub_use1b_1_020": "new"})
        self.assertEqual((off["st"], off["shard"], off["name"], off["age"]), ("join", "pub_use1b_1_020", "new", 4))
        self.assertEqual(off["last"]["shard"], SHARD)
        st.feed(loaded(370))
        self.now = T0 + 272
        off = self.k.step(live("LOADING"), st.state())
        self.assertEqual((off["st"], off["shard"], off["age"]), ("join", "pub_use1b_1_020", 42))

    def test_lost_names_the_cause_then_becomes_the_menu(self):
        st = log(join(100), loaded(140), drop(300, "30000", "Process Disconnection"), menu(300)).state()
        self.now = T0 + 210
        off = self.k.step(live("FRONT_END"), st)
        self.assertEqual((off["st"], off["cause"], off["age"], off["last"]["cause"]), ("lost", "Timed Out", 10, "Timed Out"))
        self.now += sc_off.LOST_S
        off = self.k.step(live("FRONT_END"), st)
        self.assertEqual((off["st"], off["cause"], off["last"]["cause"]), ("menu", None, "Timed Out"))

    def test_closed_counts_from_the_last_line_of_the_log(self):
        st = log(join(100), loaded(140)).state()            # ended by a crash, no line about it
        self.now = T0 + 1000
        off = self.k.step({"state": "idle", "snapshot": {}}, st, written=T0 + 400)
        self.assertEqual((off["st"], off["age"], off["last"]["t1"]), ("closed", 600, T0 + 400))

    def test_load_range(self):
        self.assertIsNone(sc_off.typical([30, 40]))
        self.assertEqual(sc_off.typical([30 + i for i in range(20)]), [32, 47])
        self.k.seed([{"loads": [["menu", 3.0], ["Nyx", 40.0]]}, {}, {"loads": [["Stanton", 50.0], ["Pyro", 60.0], ["Arena Commander", 9.0]]}],
                    ("Stanton", "Pyro", "Nyx"))
        self.assertEqual(self.k.step(live("FRONT_END"), log(menu(5)).state())["load"], [40, 60])

    def test_a_broken_file_is_no_problem(self):
        for txt in ("", "[]", '{"last": 5, "loads": {}}', '{"last": {"t0": 1}, "loads": [3, [1, 2]]}'):
            with open(self.file, "w") as fh:
                fh.write(txt)
            self.assertIsNone(self.keeper().step(live("FRONT_END"), log(menu(5)).state())["last"])
        self.assertIsNone(sc_off.Keeper().step(None, None)["last"])

    def test_answer_is_plain_json(self):
        st = log(join(100), loaded(140), drop(300, "30028"), menu(300)).state()
        self.now = T0 + 201
        json.dumps(self.k.step(live("FRONT_END"), st))


if __name__ == "__main__":
    unittest.main()
