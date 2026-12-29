"""Party positions: the code, Windows' AES-GCM, what goes out, what comes in, and a squad over a real relay."""
import base64
import functools
import json
import os
import sys
import threading
import unittest
import unittest.mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "relay"))
import csr_relay  # noqa: E402
import sc_squad as sq  # noqa: E402

KEY = "test-relay-key-0123456789"
CODE = "7K3QF-9XW2M"
ME = {"name": "Pilot_A", "body": "Nyx I", "x": 512.3456, "y": -700.1, "z": 480.25, "age": 1.4, "shard": "pub_euw1b_1"}
FULL = dict(ME, full=True, st="up", hp=62.4, o2=98, hr=141, injuries={"la": "sev", "t": "min"}, hand="behr_rifle_ballistic_02_civilian_lr01",
            primary="behr_rifle_ballistic_02_civilian_lr01", secondary="behr_sniper_ballistic_01", sidearm="klwe_pistol_energy_01",
            mags=[5, 2], med=2, oxy=0, throw=1, seat="foot")


class CodeTests(unittest.TestCase):
    def test_new_codes_are_valid_and_differ(self):
        codes = {sq.new_code() for _ in range(200)}
        self.assertEqual(len(codes), 200)
        self.assertTrue(all(sq.clean_code(c) == c for c in codes))

    def test_typed_by_hand(self):
        self.assertEqual(sq.clean_code(" 7k3qf 9xw2m "), CODE)
        self.assertEqual(sq.clean_code("OIL00-00000"), "01100-00000")
        for bad in ("", None, 5, "7K3QF", CODE + "A", "7K3QF-9XW2U"):
            self.assertIsNone(sq.clean_code(bad))

    def test_keys(self):
        room, key = sq.keys_of(CODE)
        self.assertEqual((room, key), sq.keys_of(CODE))
        self.assertRegex(room, r"^[0-9a-f]{32}$")
        self.assertEqual(len(key), 32)
        self.assertNotIn(room, key.hex())
        self.assertNotEqual(room, sq.keys_of("7K3QF-9XW2N")[0])


class AesTests(unittest.TestCase):
    def test_nist_vectors(self):
        """The GCM specification's test cases 14 and 16, AES-256."""
        a = sq.Aes(bytes(32))
        self.addCleanup(a.close)
        self.assertEqual(a.seal(bytes(12), bytes(16), b"").hex(),
                         "cea7403d4d606b6e074ec5d3baf39d18" "d0d1c8a799996bf0265b98b5d48ab919")
        k = bytes.fromhex("feffe9928665731c6d6a8f9467308308" * 2)
        b = sq.Aes(k)
        self.addCleanup(b.close)
        text = bytes.fromhex("d9313225f88406e5a55909c5aff5269a86a7a9531534f7da2e4c303d8a318a721c3c0c95956809532fcf0e2449a6b525"
                             "b16aedf5aa0de657ba637b39")
        aad = bytes.fromhex("feedfacedeadbeeffeedfacedeadbeefabaddad2")
        out = b.seal(bytes.fromhex("cafebabefacedbaddecaf888"), text, aad)
        self.assertEqual(out.hex(), "522dc1f099567d07f47f37a32a84427d643a8cdcbfe5c0c97598a2bd2555d1aa8cb08e48590dbb3da7b08b1056828838"
                                    "c5f61e6393ba7a0abcc9f662" "76fc6ece0f4e1768cddf8853bb2d551b")
        self.assertEqual(b.open(bytes.fromhex("cafebabefacedbaddecaf888"), out, aad), text)

    def test_any_change_is_refused(self):
        a = sq.Aes(b"k" * 32)
        self.addCleanup(a.close)
        s = a.seal(b"n" * 12, b"hello", b"aad")
        self.assertEqual(a.open(b"n" * 12, s, b"aad"), b"hello")
        for i in range(len(s)):
            self.assertIsNone(a.open(b"n" * 12, s[:i] + bytes([s[i] ^ 1]) + s[i + 1:], b"aad"))
        self.assertIsNone(a.open(b"n" * 12, s, b"other"))
        self.assertIsNone(a.open(b"m" * 12, s, b"aad"))
        self.assertIsNone(a.open(b"n" * 12, b"short", b"aad"))


class MessageTests(unittest.TestCase):
    def test_only_these_fields_go_out(self):
        raw = sq.pack(7, dict(ME, wallet=123, ship="Corsair"))
        self.assertEqual(set(json.loads(raw)), {"v", "q", "n", "s", "b", "p", "a"})
        self.assertNotIn(b"euw1b", raw)
        m = sq.unpack(raw)
        self.assertEqual((m["name"], m["body"], m["at"], m["age"], m["status"]), ("Pilot_A", "Nyx I", (512.3456, -700.1, 480.25), 1.4, None))

    def test_same_size_whatever_is_in_it(self):
        self.assertEqual({len(sq.pack(1, ME)), len(sq.pack(2 ** 40, {})), len(sq.pack(3, {}, True)),
                          len(sq.pack(9, dict(FULL, name="Ü" * 40, ship="x" * 60, role="y" * 60)))}, {sq.PAD})

    def test_position_only_never_carries_health(self):
        raw = sq.pack(1, dict(FULL, full=False))
        self.assertNotIn("f", json.loads(raw))
        self.assertNotIn(b"behr", raw)

    def test_where_you_look(self):
        self.assertEqual([sq.unpack(sq.pack(1, dict(ME, look=v)))["look"] for v in (0, 359.7, 41.2, None)], [0, 0, 41, None])
        self.assertIsNone(sq.unpack(sq.pack(1, {"look": 5}))["look"])               # no position, no direction
        self.assertIsNone(sq.unpack(json.dumps(dict(json.loads(sq.pack(1, ME)), d=360)))["look"])

    def test_full_status(self):
        raw = sq.pack(1, dict(FULL, wallet=5))
        self.assertEqual(set(json.loads(raw)["f"]), {"h", "hp", "o", "hr", "i", "g", "g1", "g2", "g3", "m", "md", "ox", "th", "w"})
        s = sq.unpack(raw)["status"]
        self.assertEqual({k: s[k] for k in FULL if k in s}, {**{k: FULL[k] for k in FULL if k in s}, "hp": 62})
        self.assertEqual((s["ship"], s["role"]), (None, None))

    def test_too_long_drops_guns_and_never_the_place(self):
        long = dict(FULL, name="Ü" * 30, **{k: k[0] * 40 for k in ("hand", "primary", "secondary", "sidearm", "ship", "role")})
        m = sq.unpack(sq.pack(2 ** 40, long))
        self.assertEqual((m["at"], m["status"]["hp"], m["status"]["mags"]), ((512.3456, -700.1, 480.25), 62, [5, 2]))
        self.assertIsNotNone(m["status"]["hand"])

    def test_a_later_version_with_more_fields_is_still_read(self):
        q = json.loads(sq.pack(1, FULL))
        q.update(zz={"new": [1]})
        q["f"].update(armor="heavy", hp=55)
        m = sq.unpack(json.dumps(q).ljust(600))
        self.assertEqual((m["name"], m["status"]["hp"]), ("Pilot_A", 55))

    def test_odd_status_costs_only_that_value(self):
        q = json.loads(sq.pack(1, FULL))
        for k, bad, key, out in (("hp", 101, "hp", None), ("hp", "9", "hp", None), ("i", "9", "injuries", {}), ("m", [1, 2], "mags", None),
                                 ("m", [True, 0], "mags", None), ("g", "<b>", "hand", None), ("h", "flying", "st", None), ("w", 3, "seat", None)):
            s = sq.unpack(json.dumps(dict(q, f=dict(q["f"], **{k: bad}))))["status"]
            self.assertEqual((s[key], s["o2"]), (out, 98), k)

    def test_odd_messages(self):
        good = json.loads(sq.pack(1, ME))
        for change in ({"v": 2}, {"q": 0}, {"q": "1"}, {"q": 2 ** 60}):
            self.assertIsNone(sq.unpack(json.dumps(dict(good, **change))))
        for raw in (b"", b"[]", b"nope", b"[" * 5000, b"\xff\xfe"):
            self.assertIsNone(sq.unpack(raw))
        for change in ({"p": [1, 2]}, {"p": [1, 2, float("nan")]}, {"p": [1e9, 0, 0]}, {"b": "Earth"}, {"b": ["Nyx I"]}, {"a": -1},
                       {"p": [True, 1, 1]}, {"p": [10 ** 400, 1, 1]}):
            self.assertIsNone(sq.unpack(json.dumps(dict(good, **change)))["at"], change)
        self.assertEqual(sq.unpack(json.dumps(dict(good, n="<img src=x>\n&")))["name"], "img srcx")


class LinkTests(unittest.TestCase):
    def test_links(self):
        self.assertEqual(sq.parse_link(f"https://relay.example.com#{KEY}"), (True, "relay.example.com", None, KEY))
        self.assertEqual(sq.parse_link(f"http://127.0.0.1:8787/#{KEY}"), (False, "127.0.0.1", 8787, KEY))
        for bad in (None, "", "relay.example.com", f"http://relay.example.com#{KEY}", "https://relay.example.com", "https://a.b#short",
                    f"https://u:p@a.b#{KEY}", f"https://a.b/x#{KEY}", f"https://a.b:99999#{KEY}", f"ftp://a.b#{KEY}"):
            self.assertIsNone(sq.parse_link(bad), bad)


@unittest.mock.patch.object(sq, "keys_of", functools.lru_cache(sq.keys_of))         # slow on purpose, once per code is enough here
class SquadTests(unittest.TestCase):
    def setUp(self):
        self.t = 1000.0
        self.srv = csr_relay.Server(("127.0.0.1", 0), KEY, csr_relay.Rooms(now=lambda: self.t))
        threading.Thread(target=self.srv.serve_forever, kwargs={"poll_interval": .05}, daemon=True).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)

    def join(self, name="Pilot_A", code=CODE, key=KEY, **more):
        me = dict(ME, name=name, **more)
        s = sq.Squad(f"http://127.0.0.1:{self.srv.server_address[1]}#{key}", code, lambda: me, now=lambda: self.t)
        s.me = me
        self.addCleanup(s.aes.close)
        self.addCleanup(s._drop)
        return s

    def go(self, *squads, s=1.0):
        self.t += s
        for q in squads:
            q.step()

    def test_two_see_each_other(self):
        a, b = self.join("Pilot_A"), self.join("Pilot_B", x=512.4)
        self.go(a, b, a)
        self.assertIsNone(a.error)
        (m,) = a.state()["members"]
        self.assertEqual((m["name"], m["n"], m["x"], m["link"], m["shard"]), ("Pilot_B", 1, 512.4, "live", "same"))
        self.assertAlmostEqual(m["age"], 1.4, 1)

    def test_other_code_sees_nothing(self):
        a, b = self.join(), self.join("Pilot_B", code="7K3QF-9XW2N")
        self.go(a, b, a)
        self.assertEqual(a.state()["members"], [])

    def test_other_server(self):
        a, b, c = self.join(), self.join("Pilot_B", shard="pub_use1b_2"), self.join("Pilot_C", shard=None)
        self.go(a, b, c, a)
        self.assertEqual([m["shard"] for m in a.state()["members"]], ["other", None])

    def test_quiet_member_goes_stale_lost_and_away(self):
        a, b = self.join(), self.join("Pilot_B")
        self.go(a, b, a)
        seen = []
        for wait in (3, 7, 60, 600):
            self.go(a, s=wait)
            seen.append([(m["link"], m["x"]) for m in a.state()["members"]])
        self.assertEqual(seen, [[("live", 512.3456)], [("stale", 512.3456)], [("lost", 512.3456)], []])

    def test_connected_without_position(self):
        a, b = self.join(), self.join("Pilot_B", body=None)
        self.go(a, b, a)
        (m,) = a.state()["members"]
        self.assertEqual((m["x"], m["body"], m["link"]), (None, None, "live"))

    def test_downed(self):
        a, b = self.join(), self.join("Pilot_B", full=True, st="down")
        self.go(a, b, a)
        self.assertEqual(a.state()["members"][0]["status"]["st"], "down")

    def test_leaving_is_seen_at_once_and_a_replay_does_not_bring_it_back(self):
        a, b = self.join(), self.join("Pilot_B")
        self.go(a, b)
        old = {b.id: [0, b.seal(b.me)]}
        self.go(a)
        self.assertEqual(len(a.state()["members"]), 1)
        b._post(b.seal({}, True))
        self.go(a)
        self.assertEqual(a.state()["members"], [])
        a.take(old, self.t)
        self.assertEqual(a.state()["members"], [])

    def test_replay_and_swapped_senders_are_dropped(self):
        a, b, c = self.join(), self.join("Pilot_B"), self.join("Pilot_C")
        first, second = b.seal(b.me), b.seal(dict(b.me, x=100.0))
        a.take({b.id: [0, second]}, self.t)
        a.take({b.id: [0, first]}, self.t)
        self.assertEqual(a.state()["members"][0]["x"], 100.0)
        a.take({c.id: [0, first]}, self.t)          # b's message under c's name
        self.assertEqual(len(a.state()["members"]), 1)

    def test_garbage_from_the_relay(self):
        a, b = self.join(), self.join("Pilot_B")
        good = b.seal(b.me)
        bad = {"x": [0, good], b.id: "text", "0" * 16: [0, "!!"], "1" * 16: [0, base64.b64encode(b"z" * 284).decode()], "2" * 16: [],
               "3" * 16: None, a.id: [0, a.seal(a.me)]}
        a.take(bad, self.t)
        self.assertEqual(a.state()["members"], [])
        a.take({b.id: [-5, good]}, self.t)
        self.assertEqual(a.state()["members"], [])

    def test_same_number_after_a_restart(self):
        a, b, c = self.join(), self.join("Pilot_B"), self.join("Pilot_C")
        self.go(a, b, c, a)
        n = {m["name"]: m["n"] for m in a.state()["members"]}
        b2 = self.join("Pilot_B")
        self.go(c, b2, a, s=5)
        self.assertEqual({m["name"]: m["n"] for m in a.state()["members"]}, n)

    def test_errors_say_what_is_wrong(self):
        a = self.join(key="wrong-relay-key-000000000")
        self.go(a)
        self.assertEqual(a.error, "Uplink key is wrong.")
        a = self.join()
        a.link = (False, "127.0.0.1", 9, KEY)
        self.go(a)
        self.assertEqual(a.error, "No connection to the uplink.")
        with self.assertRaises(ValueError):
            sq.Squad("nope", CODE, dict)
        with self.assertRaises(ValueError):
            sq.Squad(f"https://a.b#{KEY}", "nope", dict)

    def test_the_relay_never_holds_a_name_or_a_place(self):
        a = self.join("Pilot_A")
        self.go(a)
        held = repr(self.srv.rooms.rooms)
        raw = base64.b64decode(next(iter(self.srv.rooms.rooms[a.room].values()))[1])
        for secret in ("Pilot_A", "Nyx", "512.3", CODE, CODE.replace("-", "")):
            self.assertNotIn(secret, held)
            self.assertNotIn(secret.encode(), raw)

    def test_an_order_and_its_answer(self):
        a, b, c = self.join(), self.join("Pilot_B", x=512.4), self.join("Pilot_C")
        self.go(a, b, c, a)
        n = next(m["n"] for m in a.state()["members"] if m["name"] == "Pilot_B")
        ref = a.mark("go", "Nyx I", (512.5, -700.1, 480.25), n, "check the roof")
        self.go(a, b, c)
        (m,) = b.state()["marks"]
        self.assertEqual((m["ref"], m["kind"], m["note"], m["x"], m["forYou"], m["by"]), (ref, "go", "check the roof", 512.5, True, 1))
        (m,) = c.state()["marks"]
        self.assertEqual((m["forYou"], m["to"]), (False, next(q["n"] for q in c.state()["members"] if q["name"] == "Pilot_B")))
        self.assertTrue(b.answer(ref, "yes"))
        self.go(b, a)
        self.assertEqual(a.state()["marks"][0]["answers"], [{"n": n, "says": "yes"}])
        b.me["x"] = 512.499                                       # there
        self.go(b, a)
        self.assertEqual(a.state()["marks"][0]["answers"], [{"n": n, "says": "there"}])
        self.assertFalse(b.state()["marks"][0]["forYou"])
        self.assertTrue(a.unmark(ref))
        self.go(a, b)
        self.assertEqual(b.state()["marks"], [])

    def test_who_comes_late_gets_the_markers_too(self):
        a = self.join()
        a.mark("loot", "Nyx I", (512.4, -700.1, 480.25))
        self.go(a, s=30)
        b = self.join("Pilot_B")
        self.go(a, b)
        self.assertEqual([(m["kind"], m["age"]) for m in b.state()["marks"]], [("loot", 31.0)])

    def test_markers_of_another_server_stay_out(self):
        a, b = self.join(), self.join("Pilot_B", shard="pub_use1b_2")
        a.mark("enemy", "Nyx I", (512.4, -700.1, 480.25))
        self.go(b, a, b)
        self.assertEqual(b.state()["marks"], [])

    def test_the_relay_takes_the_largest_message(self):
        a, b = self.join(), self.join("Pilot_B")
        a.me.update(FULL, name="W" * 40, **{k: k[0] * 40 for k in ("hand", "primary", "secondary", "sidearm", "ship", "role")})
        self.go(b, a)
        for i in range(5):
            a.mark("weapon", "Nyx I", (512.4 + i, -700.1234, 480.25), 1, "n" * 20)
        a.marks.mine = {f"abcdef:{i}": ["yes", self.t] for i in range(100000, 100008)}
        self.go(a, b)
        self.assertIsNone(a.error)
        self.assertEqual(len(b.state()["marks"]), 5)
        self.assertEqual(b.state()["members"][0]["status"]["mags"], [5, 2])

    def test_thread_starts_and_says_goodbye(self):
        a = sq.Squad(f"http://127.0.0.1:{self.srv.server_address[1]}#{KEY}", CODE, lambda: ME)
        b = self.join("Pilot_B")
        a.start()
        for _ in range(100):
            if a.trip is not None:
                break
            threading.Event().wait(.02)
        self.go(b)
        self.assertEqual(len(b.state()["members"]), 1)
        a.leave(wait=5)
        self.assertFalse(a.state()["on"])
        self.go(b)
        self.assertEqual(b.state()["members"], [])


class RetryTests(unittest.TestCase):
    """The tries after a lost connection, on a made-up clock: soon at first, each member at its own moment, never more than usual"""

    def tries(self, lost, status=None):
        """The times of all tries in `lost` seconds without an answer, or with this one"""
        clock, at = [0.0], []
        s = sq.Squad("http://127.0.0.1:9#" + KEY, "7K3QF9XW2M", lambda: {}, now=lambda: clock[0], ctx=object())

        class Wake:
            is_set = staticmethod(lambda: False)

            @staticmethod
            def wait(sec):
                clock[0] += sec

        def post(sealed):
            at.append(clock[0])
            if clock[0] >= lost:
                s.stop.set()
                return 200, b'{"m":{}}'
            if status:
                return status, b"{}"
            raise OSError("lost")
        s.wake, s._post, s._bye = Wake, post, lambda: None
        s._run()
        return at

    def test_a_short_loss_is_over_soon(self):
        for lost in (3, 10, 60):
            for _ in range(5):
                self.assertLess(self.tries(lost)[-1] - lost, sq.RETRY_SOON[1])

    def test_never_more_often_than_a_connected_member(self):
        at = self.tries(110)
        self.assertGreaterEqual(min(b - a for a, b in zip(at, at[1:])), sq.SEND_S)
        self.assertLess(len(at), 110 / 1.4)

    def test_sixteen_do_not_come_back_together(self):
        back = [self.tries(10)[-1] for _ in range(16)]
        self.assertGreater(max(back) - min(back), .5)

    def test_a_long_loss_costs_less_and_less(self):
        at = [t for t in self.tries(900) if t > 200]
        self.assertGreater(min(b - a for a, b in zip(at, at[1:])), 10)

    def test_a_relay_that_refuses_is_left_alone(self):
        for status in (403, 409, 429, 503):
            at = self.tries(120, status)
            self.assertLess(len(at), 15, status)

    def test_a_proxy_whose_relay_is_away_is_tried_soon(self):
        self.assertLess(self.tries(10, 502)[-1] - 10, sq.RETRY_SOON[1])


class BlockedTests(unittest.TestCase):
    def test_a_refusal_of_the_relay_is_told_from_one_on_the_way(self):
        q = sq.Squad("http://127.0.0.1:9#" + "k" * 24, sq.new_code(), dict)
        for raw, said in ((b"{}", "Uplink key is wrong."), (b"error code: 1010", "Blocked on the way to the uplink.")):
            q._post = lambda sealed: (403, raw)
            q.step()
            self.assertEqual(q.error, said)
        q.aes.close()


if __name__ == "__main__":
    unittest.main()
