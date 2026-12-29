"""The squad on Kestrel: what of you goes out, up or down, when it ends by itself, codes off the clipboard, and two CSRs over a real relay."""
import os
import sys
import threading
import json
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, "relay"))
import csr_relay  # noqa: E402
import sc_squad  # noqa: E402
import sc_squad_live as sl  # noqa: E402
import sc_stats  # noqa: E402

KEY = "test-relay-key-0123456789"
CODE = "7K3QF-9XW2M"
SNAP = {"actor": {"state": {"locomotion": "ON_FOOT", "crew_role": "NONE", "uec_balance": 5}, "vitals": {"health": {"current": 62.4, "max": 100.0},
        "oxygen": {"current": .94, "max": 1.0}, "heart_rate": 141.2}}}
LOG = {"me": "Pilot_A", "seq": 5, "server": {"shard": "s1"}, "party": {"in": False}, "injuries": {"la": "sev"}, "spare": [5, 2],
       "loadout": {"weapon_attach_hand_right": "behr_rifle_ballistic_01", "wep_stocked_3": "behr_rifle_ballistic_01", "wep_sidearm": "klwe_pistol_energy_01",
                   "medPen_attach_1": "crlf_consumable_healing_01", "oxyPen_attach_1": "crlf_consumable_healing_01", "oxyPen_attach_2": "Default", "grenade_attach_1": "ksar_gren_frag_01"}}
GROUND = {"x": 600.0, "y": 0.5, "z": 800.0, "body": "Nyx I", "t": 995.0, "id": "s1"}


class CodeTests(unittest.TestCase):
    def test_out_of_a_chat_line(self):
        for text in ("CSR Squad 7K3QF-9XW2M", "join 7k3qf-9xw2m please", "7K3QF9XW2M", "\n 7K3QF-9XW2M\n", "Hello world and then 7K3QF-9XW2M."):
            self.assertEqual(sl.find_code(text), CODE, text)

    def test_nothing_else(self):
        for text in (None, "", "Coordinates: x: 12345 y: 67890", "greenhouse", "https://host#aaaaaaaaaaaaaaaaaaaaaaaa", "a7K3QF-9XW2Mb", "7K3QF-9XW2", "12345-67890-12345"):
            self.assertIsNone(sl.find_code(text), text)


class LifeTests(unittest.TestCase):
    def run_(self, *steps):
        life, out = sl.Life(), []
        for t, hp, *ev in steps:
            out.append(life.step([{"t": x, "type": k} for x, k in ev], None if hp is None else {"health": {"current": hp}}, t))
        return out

    def test_down_and_revived(self):
        self.assertEqual(self.run_((1, 100), (2, 0), (3, 0), (4, 20), (5, 25), (6, 30)), ["up", "down", "down", "down", "down", "up"])

    def test_events(self):
        self.assertEqual(self.run_((1, 100), (2, 40, (2, "ACTOR_DOWNED")), (3, 0, (2, "ACTOR_DOWNED"), (3, "ACTOR_DEAD")), (4, 100, (4, "ACTOR_RESPAWN"))),
                         ["up", "down", "dead", "up"])

    def test_old_events_and_an_empty_start_say_nothing(self):
        self.assertEqual(self.run_((10, None, (1, "ACTOR_DEAD")), (11, 0, (1, "ACTOR_DEAD"))), [None, None])

    def test_vitals_gone_while_down(self):
        self.assertEqual(self.run_((1, 100), (2, 0), (3, None), (9, None)), ["up", "down", "down", "dead"])


class MeTests(unittest.TestCase):
    def test_full_status(self):
        me = sl.about_me(SNAP, LOG, GROUND, {"head": 41, "id": "s1", "body": "Nyx I", "t": 998}, "up", True, 1000)
        m = sc_squad.unpack(sc_squad.pack(1, me))
        self.assertEqual((m["name"], m["body"], m["at"], m["age"], m["look"]), ("Pilot_A", "Nyx I", (600.0, .5, 800.0), 5.0, 41))
        s = m["status"]
        self.assertEqual((s["st"], s["hp"], s["o2"], s["hr"], s["injuries"], s["mags"], s["med"], s["oxy"], s["throw"], s["seat"], s["ship"]),
                         ("up", 62, 94, 141, {"la": "sev"}, [5, 2], 2, 0, 1, "foot", None))
        self.assertEqual((s["hand"], s["sidearm"], s["secondary"]), ("behr_rifle_ballistic_01", "klwe_pistol_energy_01", None))

    def test_in_a_ship_the_way_it_points(self):
        snap = {"actor": {"state": {"locomotion": "SEATED", "crew_role": "CREW"}}, "vehicle": {"state": {"class_name": "DRAK_Cutlass_Black", "flight": {"instruments": {"heading": 218.6}}}}}
        me = sl.about_me(snap, LOG, dict(GROUND), dict(GROUND, head=10), "up", True, GROUND["t"] + 1)
        self.assertEqual((me["ship"], me["role"], me["look"]), ("DRAK_Cutlass_Black", "crew", 218.6))
        self.assertNotIn("ship", sl.about_me(snap, LOG, dict(GROUND), dict(GROUND, head=10), "up", False, GROUND["t"] + 1))

    def test_position_only(self):
        me = sl.about_me(SNAP, LOG, GROUND, None, "down", False, 1000)
        self.assertEqual(set(me), {"name", "shard", "full", "body", "x", "y", "z", "age", "place"})
        self.assertIsNone(sc_squad.unpack(sc_squad.pack(1, me))["status"])

    def test_a_position_of_another_server_or_an_old_one_stays_here(self):
        for g, t in ((dict(GROUND, id="s2"), 1000), (GROUND, 2000), (None, 1000)):
            self.assertNotIn("body", sl.about_me(SNAP, LOG, g, None, "up", True, t))
        self.assertNotIn("look", sl.about_me(SNAP, LOG, GROUND, {"head": 41, "id": "s1", "body": "Nyx I", "t": 900}, "up", True, 1000))

    def test_empty(self):
        me = sl.about_me(None, {}, None, None, None, True, 1)
        self.assertEqual(sc_squad.unpack(sc_squad.pack(1, me))["name"], "UNKNOWN")


class Case(unittest.TestCase):
    def setUp(self):
        self.srv = csr_relay.Server(("127.0.0.1", 0), KEY)
        threading.Thread(target=self.srv.serve_forever, kwargs={"poll_interval": .05}, daemon=True).start()
        self.addCleanup(self.srv.server_close)
        self.addCleanup(self.srv.shutdown)
        self.link = f"http://127.0.0.1:{self.srv.server_address[1]}#{KEY}"

    def csr(self, name, clip="", link=True):
        import types
        box = types.SimpleNamespace(log=dict(LOG, me=name, party={"in": False}), clip=clip, full=True, now=1000.0, runs=True, saves=True, link=self.link if link else None,
                                    reader=types.SimpleNamespace(ground=dict(GROUND), facing=None))
        k = sl.Keeper(lambda: box.link, lambda: {"snapshot": SNAP, "events": []}, lambda: box.log, lambda: box.reader, lambda: box.runs, lambda: box.full,
                      lambda on: setattr(box, "full", on), lambda: box.clip, lambda t: setattr(box, "clip", t) or True, now=lambda: box.now,
                      set_link=lambda v: setattr(box, "link", v) if box.saves else None)
        k.box = box
        self.addCleanup(k.close)
        return k

    def wait(self, test, secs=6):
        for _ in range(int(secs / .05)):
            if test():
                return True
            threading.Event().wait(.05)
        return False


class KeeperTests(Case):
    def test_nothing_without_a_relay(self):
        k = self.csr("A", link=False)
        self.assertEqual(k.state(), {"on": False, "full": True, "uplink": False})
        self.assertEqual(k.do({"do": "create"})["status"], "NO_RELAY")

    def test_two_csrs_over_the_clipboard(self):
        a, b = self.csr("Pilot_A"), self.csr("Pilot_B")
        self.assertEqual(a.state(), {"on": False, "full": True, "uplink": True})
        self.assertTrue(a.do({"do": "create"})["ok"])
        self.assertEqual(a.do({"do": "create"})["status"], "ON")
        self.assertTrue(a.do({"do": "copy"})["ok"])
        self.assertRegex(a.box.clip, r"^CSR Squad \w{5}-\w{5} http://127\.0\.0\.1:\d+#" + KEY + r"\.[0-9a-f]{4}$")
        b.box.clip = a.box.clip                                     # over their chat
        code = b.do({"do": "paste"})["code"]
        self.assertTrue(b.do({"do": "join", "code": code})["ok"])
        self.assertTrue(self.wait(lambda: a.state()["members"] and b.state()["members"]))
        (m,) = a.state()["members"]
        self.assertEqual((m["name"], m["shard"], m["status"]["hp"], m["link"]), ("Pilot_B", "same", 62, "live"))
        self.assertIn("behr_rifle_ballistic_01", a.classes())
        r = a.do({"do": "mark", "kind": "go", "to": m["n"]})
        self.assertTrue(r["ok"])
        self.assertTrue(self.wait(lambda: any(q["forYou"] or q["you"] == "there" for q in b.state()["marks"])))
        self.assertTrue(b.do({"do": "share", "full": False})["ok"])
        self.assertTrue(self.wait(lambda: a.state()["members"][0]["status"] is None))
        self.assertTrue(b.do({"do": "leave"})["ok"])
        self.assertEqual(b.state(), {"on": False, "full": False, "uplink": True})
        self.assertTrue(self.wait(lambda: not a.state()["members"]))

    def test_paste_gives_nothing_but_a_code(self):
        for clip, status in (("my password", "NO_CODE"), ("", "NO_CODE"), (None, "BUSY")):
            r = self.csr("A", clip).do({"do": "paste"})
            self.assertEqual((r["ok"], r["status"]), (False, status))
            self.assertNotIn("password", str(r))

    def test_odd_requests(self):
        k = self.csr("A")
        for body in (None, [], "x", {}, {"do": 5}, {"do": "nope"}, {"do": "share", "full": "yes"}):
            self.assertEqual(k.do(body)["status"], "BAD", body)
        for do in ("leave", "copy", "mark", "unmark", "answer"):
            self.assertEqual(k.do({"do": do})["status"], "OFF")
        self.assertEqual(k.do({"do": "join", "code": "nope"})["status"], "BAD_CODE")
        k.do({"do": "create"})
        for body in ({"kind": "go", "x": 1}, {"kind": "go", "x": "a", "y": 1, "z": 1, "body": "Nyx I"}, {"kind": "bomb", "x": 1, "y": 1, "z": 1, "body": "Nyx I"},
                     {"kind": "go", "x": 1, "y": 1, "z": 1, "body": "Earth"}, {"kind": "go", "x": 1, "y": 1, "z": 1, "body": ["a"]}, {"kind": ["go"]}, {"kind": "go", "to": "1"}, {"kind": "go", "to": 9}):
            self.assertEqual(k.do(dict(body, do="mark"))["status"], "BAD", body)
        self.assertEqual(k.do({"do": "answer", "ref": None, "says": None})["status"], "GONE")
        k.box.reader = None
        self.assertEqual(k.do({"do": "mark", "kind": "loot"})["status"], "NO_PLACE")

    def test_no_name_yet(self):
        k = self.csr(None)
        self.assertEqual(k.do({"do": "create"})["status"], "NO_NAME")

    def test_leaving_the_party_ends_it(self):
        k = self.csr("A")
        k.do({"do": "create"})
        k.me()
        self.assertTrue(k.state()["on"])                            # no party at all is fine
        k.box.log["party"] = {"in": True}
        k.me()
        k.box.log.update(party={"in": False}, seq=1)                # the game was started again
        k.me()
        self.assertTrue(k.state()["on"])
        k.box.log.update(party={"in": True}, seq=8)
        k.me()
        k.box.log.update(party={"in": False}, seq=9)
        k.me()
        self.assertFalse(k.state()["on"])

    def test_a_closed_game_ends_it_after_a_while(self):
        k = self.csr("A")
        k.do({"do": "create"})
        k.box.runs = False
        k.me()
        k.box.now += sl.CLOSED_S - 1
        k.me()
        self.assertTrue(k.state()["on"])
        k.box.runs = True                                           # it had crashed
        k.me()
        k.box.runs = False
        k.box.now += 5
        k.me()
        k.box.now += sl.CLOSED_S + 1
        k.me()
        self.assertFalse(k.state()["on"])


class InviteTests(Case):
    """An invite brings the uplink along. It is saved, and its server asked anything, only after a yes on Kestrel"""
    OTHER = "https://uplink.example.com#" + "k" * 32

    def invite(self):
        a = self.csr("Pilot_A")
        a.do({"do": "create"})
        a.do({"do": "copy"})
        return a, a.box.clip

    def quiet(self, k, body):
        """The answer, and that nobody was connected to for it."""
        with mock.patch("socket.socket.connect", side_effect=AssertionError("asked a server")), mock.patch("socket.create_connection", side_effect=AssertionError("asked a server")):
            return k.do(body)

    def test_a_friend_without_an_uplink_says_yes(self):
        a, line = self.invite()
        b = self.csr("Pilot_B", clip="join here: " + line + " cu", link=False)
        ask = self.quiet(b, {"do": "paste"})
        self.assertEqual({k: ask[k] for k in ("status", "host", "replaces")}, {"status": "ASK", "host": self.link[7:].split("#")[0], "replaces": None})
        self.assertNotIn(KEY, json.dumps(ask))
        self.assertIsNone(b.box.link)
        self.assertIsNone(b.squad)
        r = b.do({"do": "accept", "ask": ask["ask"]})
        self.assertTrue(r["ok"])
        self.assertNotIn(KEY, json.dumps([r, b.state()]))
        self.assertEqual(b.box.link, self.link)
        self.assertTrue(self.wait(lambda: a.state()["members"] and b.state()["members"]))
        # the next time the short code is enough, the old short line too
        code = b.squad.code
        b.do({"do": "leave"})
        for text in (code, "CSR Squad " + code, line):
            b.box.clip = text
            self.assertEqual(self.quiet(b, {"do": "paste"}), {"ok": True, "status": "OK", "code": code})

    def test_no_means_no(self):
        _, line = self.invite()
        b = self.csr("Pilot_B", clip=line, link=False)
        ask = self.quiet(b, {"do": "paste"})["ask"]
        self.assertTrue(self.quiet(b, {"do": "decline", "ask": ask})["ok"])
        self.assertEqual(self.quiet(b, {"do": "accept", "ask": ask})["status"], "LATE")
        self.assertEqual((b.box.link, b.squad, b.state()["uplink"]), (None, None, False))

    def test_only_the_question_on_the_page_can_be_answered(self):
        _, line = self.invite()
        b = self.csr("Pilot_B", clip=line, link=False)
        first = self.quiet(b, {"do": "paste"})["ask"]
        for body in ({"do": "accept"}, {"do": "accept", "ask": None}):
            self.assertEqual(self.quiet(b, body)["status"], "LATE")
        self.assertEqual(self.quiet(b, {"do": "accept", "ask": first})["status"], "LATE")       # a wrong answer ends the question
        ask = self.quiet(b, {"do": "paste"})["ask"]
        self.assertNotEqual(ask, first)
        b.box.now += sl.ASK_S + 1
        self.assertEqual(self.quiet(b, {"do": "accept", "ask": ask})["status"], "LATE")
        self.assertIsNone(b.box.link)

    def test_another_uplink_is_asked_about_again(self):
        b = self.csr("Pilot_B", clip=sl.sc_squad.invite("7K3QF-9XW2M", self.OTHER))
        ask = self.quiet(b, {"do": "paste"})
        self.assertEqual((ask["status"], ask["host"], ask["replaces"]), ("ASK", "uplink.example.com", self.link[7:].split("#")[0]))
        self.quiet(b, {"do": "decline", "ask": ask["ask"]})
        self.assertEqual(b.box.link, self.link)
        # the same host with a new key is another one too: that is how a changed key gets around
        new = self.link + "x"
        b.box.clip = sl.sc_squad.invite("7K3QF-9XW2M", new)
        ask = self.quiet(b, {"do": "paste"})
        self.assertEqual((ask["status"], ask["host"]), ("ASK", ask["replaces"]))

    def test_a_short_code_needs_an_uplink(self):
        b = self.csr("Pilot_B", clip="CSR Squad 7K3QF-9XW2M", link=False)
        self.assertEqual(self.quiet(b, {"do": "paste"})["status"], "NO_UPLINK")
        self.assertEqual(self.quiet(b, {"do": "create"})["status"], "NO_RELAY")

    def test_broken_and_foreign_texts(self):
        good = sl.sc_squad.invite("7K3QF-9XW2M", self.OTHER)
        head, key = good.split("#")
        said = {
            good[:-1]: "BROKEN", good[:-9]: "BROKEN", good.replace("kkk", "kk", 1): "BROKEN", head + "#" + key.rpartition(".")[0]: "BROKEN",
            good.replace("uplink.example", "evil.example"): "BROKEN",
            "CSR Squad 7K3QF-9XW2M user:pw@uplink.example.com#" + key: "BROKEN", "CSR Squad 7K3QF-9XW2M uplink.example.com/x?y#" + key: "BROKEN",
            "CSR Squad 7K3QF-9XW2M javascript:alert(1)#" + key: "BROKEN",
            "": "NO_CODE", "hello": "NO_CODE", self.OTHER: "NO_CODE", "7K3QF-9XW2M": "NO_UPLINK", "CSR Squad 7K3QF-9XW2M see #general": "NO_UPLINK"}
        b = self.csr("Pilot_B", link=False)
        for text, status in said.items():
            b.box.clip = text
            r = self.quiet(b, {"do": "paste"})
            self.assertEqual(r["status"], status, text)
            self.assertFalse("k" * 8 in json.dumps(r) or "7K3QF" in json.dumps(r))
        for bad in ("http://uplink.example.com#" + "k" * 32, "https://a@uplink.example.com#" + "k" * 32, "https://uplink.example.com:99999#" + "k" * 32,
                    "https://uplink..example.com#" + "k" * 32, "https://uplink.example.com#short", "https://uplink.example.com#" + "k" * 129, "https://upl\u0456nk.example.com#" + "k" * 32,
                    "https://uplink.exa\nmple.com#" + "k" * 32, "https://-uplink.example.com#" + "k" * 32, None, 5):
            self.assertIsNone(sl.sc_squad.parse_link(bad), bad)
        self.assertEqual(sl.sc_squad.link_host("https://Uplink.Example.com:8443/#" + "k" * 32), "uplink.example.com:8443")

    def test_saved_but_not_on_a_server_yet(self):
        _, line = self.invite()
        b = self.csr(None, clip=line, link=False)
        r = b.do({"do": "accept", "ask": self.quiet(b, {"do": "paste"})["ask"]})
        self.assertEqual((r["ok"], r["status"], r["squad"]["uplink"]), (False, "NO_NAME", True))
        self.assertEqual(r["code"], sl.find_code(line))

    def test_a_config_that_cannot_be_saved(self):
        _, line = self.invite()
        b = self.csr("Pilot_B", clip=line, link=False)
        b.box.saves = False
        self.assertEqual(self.quiet(b, {"do": "accept", "ask": self.quiet(b, {"do": "paste"})["ask"]})["status"], "NOT_SAVED")


class GoodbyeTests(Case):
    """However a squad ends for one member, the others are told: nobody is left standing on their maps"""

    def two(self):
        a, b = self.csr("Pilot_A"), self.csr("Pilot_B")
        code = a.do({"do": "create"})["squad"]["code"]
        self.assertTrue(b.do({"do": "join", "code": code})["ok"])
        self.assertTrue(self.wait(lambda: a.state()["members"] and b.state()["members"]))
        return a, b

    def gone(self, a, b):
        self.assertTrue(self.wait(lambda: not a.state()["members"]), "the others weren't told")
        self.assertTrue(a.state()["on"])
        self.assertFalse(b.state()["on"])

    def test_left_the_party(self):
        a, b = self.two()
        b.box.log["party"] = {"in": True}
        self.assertTrue(self.wait(lambda: b.party))
        b.box.log["party"] = {"in": False}
        self.gone(a, b)

    def test_the_game_stays_closed(self):
        a, b = self.two()
        b.box.runs = False
        self.assertTrue(self.wait(lambda: b.closed))
        b.box.now += sl.CLOSED_S + 1
        self.gone(a, b)

    def test_twelve_hours(self):
        a, b = self.two()
        b.squad.t0 -= sl.sc_squad.LONGEST_S
        self.gone(a, b)

    def test_csr_closes(self):
        a, b = self.two()
        b.close()
        self.gone(a, b)

    def test_a_lost_goodbye_is_said_again(self):
        a, b = self.two()
        q = b.squad
        post, lost = q._post, []

        def bad(sealed):
            if q.stop.is_set() and not lost:
                lost.append(1)
                raise ConnectionResetError
            return post(sealed)
        q._post = bad
        b.do({"do": "leave"})
        self.assertTrue(self.wait(lambda: not a.state()["members"]))
        self.assertEqual(lost, [1])


class SettingsTests(unittest.TestCase):
    def test_the_relay_link(self):
        self.assertEqual(sc_stats.validate_tlm_settings({"relay": f" https://relay.example.com#{KEY} "}), (True, {"relay": f"https://relay.example.com#{KEY}"}))
        for off in (None, "", "  "):
            self.assertEqual(sc_stats.validate_tlm_settings({"relay": off}), (True, {"relay": None}))
        for bad in ("nope", 5, f"http://relay.example.com#{KEY}", ["x"]):
            self.assertFalse(sc_stats.validate_tlm_settings({"relay": bad})[0], bad)

    def test_an_uplink_out_of_an_invite_is_still_there_after_a_restart(self):
        import sc_stats
        with tempfile.TemporaryDirectory() as tmp, mock.patch.object(sc_stats, "config_path", lambda: os.path.join(tmp, "csr_config.json")):
            link = "https://uplink.example.com#" + "k" * 32
            text = sl.sc_squad.invite("7K3QF-9XW2M", link)

            def csr():          # as start_squad() makes it
                return sl.Keeper(lambda: sc_stats.tlm_settings().get("relay"), dict, dict, lambda: None, lambda: None, lambda: True, lambda on: None, lambda: text, lambda t: True,
                                 set_link=lambda v: sc_stats.save_tlm_settings({"relay": v}))
            k = csr()
            self.assertFalse(k.state()["uplink"])
            k.do({"do": "accept", "ask": k.do({"do": "paste"})["ask"]})
            k = csr()
            self.assertTrue(k.state()["uplink"])
            self.assertEqual(k.do({"do": "paste"}), {"ok": True, "status": "OK", "code": "7K3QF-9XW2M"})
            self.assertEqual(sc_stats.tlm_public(sc_stats.tlm_settings())["relay_host"], "uplink.example.com")

    def test_no_key_leaves_with_the_settings(self):
        out = sc_stats.tlm_public({"relay": f"https://relay.example.com#{KEY}", "phone_key": "secret", "record": True})
        self.assertEqual(out, {"record": True, "relay_host": "relay.example.com"})
        self.assertIsNone(sc_stats.tlm_public({})["relay_host"])


if __name__ == "__main__":
    unittest.main()
