"""Trial: the server name read off the join popup."""
import os
import shutil
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import sc_livelog  # noqa: E402
import sc_screen as s  # noqa: E402
import sc_stats  # noqa: E402

QUIT = "<2026-12-24T16:31:09.674Z> [Notice] <[EALobby] EALobbyQuit> [EALobby][CEALobby::RequestQuitLobby] x Requesting QuitLobby"
JOIN = ("<2026-12-24T16:31:17.976Z> [Notice] <Join PU> address[136.0.0.62] port[64363] "
        "shard[pub_use1b_13459838_130] locationId[-28] [Team_GameServices][GIM][Matchmaking]")


class Eye:
    ready = True
    closed = 0

    def __init__(self, *pages):
        self.pages, self.grow = list(pages), []

    def read(self, w, h, raw, grow=1):
        self.grow.append((w, h, grow))
        return self.pages.pop(0)

    def close(self):
        Eye.closed += 1


class NameTests(unittest.TestCase):
    def test_name(self):
        L = lambda *t: [(x, [0, 0, 1, 1]) for x in t]
        self.assertEqual(s.name_in(L("GAME SERVER QUEUE", "Connecting to responsive_vacuum.")), "responsive_vacuum")
        self.assertEqual(s.name_in(L("Connecting to Observative sysadmin,")), "observative_sysadmin")
        self.assertEqual(s.name_in(L("GAME SERVER QUEUE", "Connecting to ecstatic_milky_way.", "Please wait")), "ecstatic_milky_way")
        self.assertEqual(s.name_in(L("Connecting to ecstatic milky way")), "ecstatic_milky_way")
        self.assertEqual(s.name_in(L("Connecting to responsive_vacuum", "Position in queue")), "responsive_vacuum")
        for bad in ("Connecting to resp", "Connecting to re _v", "Your current position in the queue is 362.", ""):
            self.assertIsNone(s.name_in(L(bad)), bad)

    def test_look(self):
        win, pic = lambda: (100, 50, 2560, 1440), lambda *a: b"\x20" * (a[4] * a[5] * 4)
        shots = []
        shot = lambda *a: shots.append(a) or pic(*a)
        eye = Eye([("GAME SERVER QUEUE", [510, 284, 165, 16])], [("Connecting to responsive_vacuum.", [0, 0, 9, 9])])
        self.assertEqual(s.look(eye, win, shot), ("name", "responsive_vacuum"))
        self.assertEqual(shots[0], (100, 50, 2560, 1440, 1280, 720))
        x, y, w, h = shots[1][:4]
        self.assertTrue(100 < x < 1120 and 50 < y < 650 and x + w <= 2660 and y + h <= 1490)
        self.assertEqual(eye.grow[1][2], 2)
        self.assertEqual(s.look(Eye([("MENU", [0, 0, 1, 1])]), win, pic)[0], "none")
        self.assertEqual(s.look(Eye(), lambda: None, None)[0], "away")
        self.assertEqual(s.look(Eye(), win, lambda *a: bytes(a[4] * a[5] * 4))[0], "black")


class ReaderTests(unittest.TestCase):
    def setUp(self):
        self.dir = tempfile.mkdtemp()
        self.addCleanup(shutil.rmtree, self.dir, True)
        self.path = os.path.join(self.dir, "n.json")

    def run_join(self, looks, on=True):
        """The menu's lobby is left at 100, the join comes after the last look."""
        st = {"joining": 100, "server": None}
        looks, said, Eye.closed = list(looks), [], 0

        def look(eye):
            r = looks.pop(0)
            if not looks:
                st.update(joining=None, server={"shard": "pub_a_1", "t": 110})
            return r
        r = s.Reader(lambda: on, lambda: st, s.Names(self.path), said.append, Eye, look, lambda x: None, lambda: 101)
        return r.step(), r, said

    def test_most_read_name_wins_and_is_kept(self):
        did, r, said = self.run_join([("none", None), ("name", "a_b"), ("name", "good_name"), ("blur", None), ("name", "good_name")])
        self.assertTrue(did)
        self.assertEqual(s.Names(self.path).map, {"pub_a_1": "good_name"})
        self.assertIn("2 of 3", said[-1])
        self.assertEqual(Eye.closed, 1)
        self.assertFalse(r.step())              # the same join isn't read twice

    def test_nothing_read(self):
        _, r, said = self.run_join([("black", None), ("away", None)])
        self.assertEqual(r.names.map, {})
        self.assertIn("not read", said[-1])

    def test_off_never_looks(self):
        did, r, said = self.run_join([("name", "a_b")], on=False)
        self.assertFalse(did)
        self.assertEqual((said, Eye.closed), ([], 0))

    def test_one_bad_answer_does_not_end_it(self):
        st = {"joining": 100, "server": None}
        steps = [ValueError("x"), OSError("gone"), ("name", "good_name"), ("name", "good_name")]

        def look(eye):
            r = steps.pop(0)
            if not steps:
                st.update(joining=None, server={"shard": "pub_a_1", "t": 110})
            if isinstance(r, Exception):
                raise r
            return r
        r = s.Reader(lambda: True, lambda: st, s.Names(self.path), lambda t: None, Eye, look, lambda x: None, lambda: 101)
        r.step()
        self.assertEqual(r.names.map, {"pub_a_1": "good_name"})

    def test_control_characters_in_the_answer(self):
        self.assertEqual(s.lines_of(b'{"l":[{"t":"Connecting\x0bto a_b\x01","r":[1,2,3,4]}]}\r\n'),
                         [("Connecting to a_b ", [1, 2, 3, 4])])

    def test_broken_file(self):
        with open(self.path, "w") as fh:
            fh.write("[1")
        n = s.Names(self.path)
        self.assertEqual(n.map, {})
        n.put("a", "x_y", 0)
        self.assertEqual(s.Names(self.path).map, {"a": "x_y"})
        with open(self.path + ".damaged-0") as fh:
            self.assertEqual(fh.read(), "[1")       # put aside, not overwritten

    def test_one_odd_entry(self):
        with open(self.path, "w") as fh:
            fh.write('{"a": "x_y", "b": 5}')
        n = s.Names(self.path)
        self.assertEqual(n.map, {"a": "x_y"})
        n.put("c", "z_z", 0)
        self.assertEqual(s.Names(self.path).map, {"a": "x_y", "c": "z_z"})
        self.assertTrue(os.path.exists(self.path + ".damaged-0"))

    def test_names_have_a_history(self):
        n = s.Names(self.path)
        for t, name in ((0, "x_y"), (60, "x_y"), (120, "new_name")):
            n.put("a", name, t)
        n = s.Names(self.path)
        self.assertEqual(n.map, {"a": "new_name"})
        self.assertEqual(n.log["a"], [
            {"name": "x_y", "first": "1970-01-01T00:00:00Z", "last": "1970-01-01T00:01:00Z", "n": 2},
            {"name": "new_name", "first": "1970-01-01T00:02:00Z", "last": "1970-01-01T00:02:00Z", "n": 1}])
        n.put("a", "x_y", 180)                      # back again: it is the current one, both stay
        n = s.Names(self.path)
        self.assertEqual((n.map["a"], [(q["name"], q["n"]) for q in n.log["a"]]), ("x_y", [("new_name", 1), ("x_y", 3)]))

    def test_old_file(self):
        with open(self.path, "w") as fh:
            fh.write('{"a": "x_y", "b": "z_z"}')
        n = s.Names(self.path)
        self.assertEqual(n.map, {"a": "x_y", "b": "z_z"})
        self.assertIsNone(n.log["a"][0]["first"])
        n.put("a", "x_y", 0)
        n.put("b", "other_name", 0)
        n = s.Names(self.path)
        self.assertEqual(n.log["a"], [{"name": "x_y", "first": "1970-01-01T00:00:00Z", "last": "1970-01-01T00:00:00Z", "n": 2}])
        self.assertEqual(n.log["b"][0], {"name": "z_z", "first": None, "last": None, "n": 1})
        self.assertEqual(n.map["b"], "other_name")

    def test_the_longest_unseen_go_first(self):
        n = s.Names(self.path)
        n.KEEP = 2
        for k in "abac":
            n.put(k, "x_y", 0)
        self.assertEqual(list(s.Names(self.path).map), ["a", "c"])


class PopTests(unittest.TestCase):
    def test_counts(self):
        one = lambda t: s.pop_in([("FPS 58", [0, 0, 1, 1]), (t, [0, 0, 1, 1])])
        self.assertEqual(one("pop. [shard 29, srv 3]"), (29, 3))
        self.assertEqual(one("s O, pop. [shard 42, srv 3)"), (42, 3))   # the real display, 2026-12-25
        self.assertEqual(one("pop. [shard 2O1, sry 1l]"), (201, 11))
        self.assertEqual(one("pop. [shard 221, srv 31"), (221, 3))      # the bracket read as a 1
        self.assertEqual(one("pop. [shard 221, srv 31]"), (221, 31))
        for bad in ("pop. [shard 3, srv 29]", "pub_euw1b_13459838_050", "shard 130", "pop. [shard 0, srv 0]"):
            self.assertIsNone(one(bad), bad)

    def reader(self, looks, st, on=True):
        clock = [1000.0]
        r = s.Reader(lambda: on, lambda: st, None, self.said.append, Eye, None, lambda x: None, lambda: clock[0],
                     lambda eye, strip, near=(): (looks.pop(0) + (None,))[:4])
        return r, clock

    def setUp(self):
        self.said, Eye.closed = [], 0

    def test_two_looks_must_agree(self):
        st = {"server": {"shard": "pub_a_1", "t": 1}, "joining": None}
        r, clock = self.reader([("none", [], None), ("text", [(99, 3)], None), ("text", [], None), ("text", [(45, 3), (45, 3)], None),
                                ("text", [(45, 3)], None)], st)
        self.assertEqual(r.step_pop(), "none")
        self.assertIsNone(r.step_pop())             # every 2 s
        for k in range(3):
            clock[0] += 2
            r.step_pop()
            self.assertIsNone(r.pop)                # 99 once, 45 once
        clock[0] += 2
        r.step_pop()
        self.assertEqual(r.pop, {"id": "pub_a_1", "shard": 45, "srv": 3, "t": 1008.0})
        st["joining"] = 5
        clock[0] += 2
        r.step_pop()
        self.assertEqual((r.eye, Eye.closed), (None, 1))

    def test_position(self):
        at = lambda *q: [(t, [0, y, 9, 14]) for t, y in q]
        sys, root = "Zone: SolarSystem_990401166073 Pos: ", "Zone: Root Pos: "
        n = "-13413267.6707km -23297693.0070km -35.2057km"
        want = (-13.413267, -23.297693, -0.000035)
        self.assertEqual(s.pos_in(at((sys + n, 71), (root + n, 90))), (want, True))
        self.assertEqual(s.pos_in(at((sys + "km", 71), ("Zone: Root Pos.", 90), ("  -13413267.6707km -23297693.0070km -35%2057km", 91))), (want, False))
        # near a planet its own zone comes first, alone it is no position
        self.assertIsNone(s.pos_in(at(("Zone: OOC_Nyx_1 Pos: 812.1km -300.2km 551.0km", 60))))
        self.assertIsNone(s.pos_in(at(("Pos: -2.18m 8.14m -0.12m", 50))))

    def test_knows_whether_the_display_is_on(self):
        st = {"server": {"shard": "a", "t": 1}, "joining": None}
        n, t = ("none", [], None), ("text", [(45, 3)], None)
        r, clock = self.reader([("away", [], None), n, n, n, t, n, ("away", [], None), n, n], st)
        got = []
        for _ in range(9):
            r.step_pop()
            got.append(r.shown)
            clock[0] += 2
        self.assertEqual(got, [None, None, None, False, True, True, True, True, False])

    def test_one_unsure_position_waits_for_a_second(self):
        st = {"server": {"shard": "a", "t": 1}, "joining": None}
        p = lambda x, sure: ("text", [], ((x, -23.3, 0.0), sure))
        r, clock = self.reader([p(13.4, False), p(-13.4, False), p(-13.401, False), p(5.0, True)], st)
        got = []
        for _ in range(4):
            r.step_pop()
            got.append(r.pos and r.pos["x"])
            clock[0] += 2
        self.assertEqual(got, [None, None, -13.401, 5.0])

    def test_video_memory(self):
        one = lambda t: s.mem_in([("FPS 58", [0, 0, 1, 1]), (t, [0, 50, 1, 1])])
        self.assertEqual(one("VRAM(MB): 8372 / 15277"), (8372, 15277))     # the real display, 2026-12-25
        self.assertEqual(one("VRAM(MB): 8O72 / l5277"), (8072, 15277))
        self.assertEqual(s.mem_in([("/ 15277", [90, 50, 40, 12]), ("VRAM(MB): 8372", [0, 51, 80, 11]), ("GI: Off", [0, 30, 9, 12])]), (8372, 15277))
        self.assertEqual(one("2676 / 8188"), (2676, 8188))                 # the label lost
        self.assertIsNone(one("VRAM(MB): 1229 / 1228"))                    # 12282 without its last digit
        for bad in ("Working Set (OS): 6.69 GiB Committed (OS): 33.32 GiB", "VRAM(MB): 8372", "VRAM(MB): 99372 / 15277", "RL: entities: 32227"):
            self.assertIsNone(one(bad), bad)

    def test_video_memory_row(self):
        at = lambda t, y: (t, [0, y - 7, 90, 14])
        self.assertAlmostEqual(s.mem_row([at("Session: af8e", 153), at("RL: entities: 32227", 282)]), 419, delta=1)    # the real display
        self.assertIsNone(s.mem_row([at("Session: af8e", 153)]))

    def test_video_memory_needs_a_second_look(self):
        t = lambda *m: ("text", [], None, m or None)
        r, clock = self.reader([t(3372, 15277), t(8372, 15277), t(), t(8391, 15277), t(8390, 16277)],
                               {"server": {"shard": "a", "t": 1}, "joining": None})
        got = []
        for _ in range(5):
            r.step_pop()
            got.append(r.mem and r.mem["used"])
            clock[0] += 5
        self.assertEqual(got, [None, None, None, 8391, 8391])
        self.assertEqual(r.mem, {"used": 8391, "total": 15277, "t": 1015.0})

    def test_agreed(self):
        self.assertIsNone(s.agreed([[(45, 3), (45, 3)]]))
        self.assertIsNone(s.agreed([[(45, 3)], [(99, 3)], [(45, 3)], [(99, 3)]]))
        self.assertEqual(s.agreed([[(45, 3)], [(99, 3)], [(45, 3)]]), (45, 3))

    def test_strip_keeps_text_and_drops_what_moves(self):
        w, h = 320, 60
        def pic(lamp):
            v = bytearray(w * h * 4)
            for x in [310, lamp]:
                v[(30 * w + x) * 4:(30 * w + x) * 4 + 4] = b"\xf0" * 4
            return bytes(v)
        st = s.Strip()
        for k, lamp in enumerate((200, 210, 220)):
            st.add(pic(lamp), w, h, 30, k)
        pw, ph, raw = st.picture(130)
        self.assertEqual((pw, ph, len(raw)), (348, 68, 348 * 68 * 4))
        self.assertEqual([k for k in range(0, len(raw), 4) if raw[k] == 0], [((24 + 10) * pw + 24 + 290) * 4])

    def test_off(self):
        r, _ = self.reader([], {"server": {"shard": "a"}}, on=False)
        self.assertIsNone(r.step_pop())
        self.assertIsNone(r.eye)


class WiringTests(unittest.TestCase):
    def test_log_marks_the_join(self):
        st = sc_livelog.LogState()
        self.assertIsNone(st.state()["joining"])
        st.feed(QUIT)
        self.assertTrue(st.state()["joining"])
        st.feed(JOIN)
        self.assertIsNone(st.state()["joining"])
        self.assertEqual(st.state()["server"]["shard"], "pub_use1b_13459838_130")

    def test_off_by_default(self):
        self.assertIs(sc_stats.TLM_DEFAULTS["read_name"], True)
        self.assertEqual(sc_stats.validate_tlm_settings({"read_name": True}), (True, {"read_name": True}))
        self.assertFalse(sc_stats.validate_tlm_settings({"read_name": 1})[0])


class GroundTests(unittest.TestCase):
    """The planet's own zone line, as Windows reads it over a forest (New Hamlet, 2026-12-25)."""

    def test_reads_the_line_in_pieces(self):
        box = lambda x, y: [x, y, 90, 24]        # noqa: E731
        self.assertEqual(s.ground_in([("-703.6111km", box(700, 101)), ("Pos: -704.2521km", box(300, 99)), ("--146. 1492km", box(520, 104))]),
                         [(-704, -146, -703)])
        # the region's line and the star system's are something else
        self.assertEqual(s.ground_in([("Zone: sector Pos: -49.3358km 100.3219km -3211.60m", box(0, 0)),
                                              ("Zone: Root Pos: 6468627.1675km -3794323.9131km -703.6111km", box(0, 60))]), [])

    def test_two_pictures_have_to_agree(self):
        v = (-704, -146, -703)
        self.assertIsNone(s.vote_ground([(200, v), (200, v)]))
        self.assertEqual(s.vote_ground([(200, v), (190, (-704, -146, -704))]), (-704, -146, -704))
        self.assertIsNone(s.vote_ground([(200, v), (190, (-104, -746, -703)), (180, (-704, -746, -103))]))

    def test_a_lost_minus_comes_back(self):
        self.assertEqual(s.vote_ground([(180, (704, -146, -703)), (190, (704, 146, -703)), (200, (-704, -146, -703))]), (-704, -146, -703))

    def test_white_text_only(self):
        px = bytes((255, 255, 255, 0)) + bytes((90, 200, 230, 0)) + bytes((210, 205, 220, 0)) + bytes((10, 10, 10, 0))
        w, h, out = s.text_only(px * 40, 4, 40, 200, top=30, bottom=31, wide=4)
        row = out[(12 * w + 12) * 4:(12 * w + 16) * 4]
        self.assertEqual(list(row[0::4]), [0, 255, 0, 255])
        self.assertEqual(len(out), w * h * 4)


if __name__ == "__main__":
    unittest.main()
