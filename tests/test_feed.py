"""FEED: who the log names, where you were, which contract a blueprint came from, the seven filters and their counts."""
import json
import os
import shutil
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_feed  # noqa: E402
import sc_livelog  # noqa: E402
import sc_slate  # noqa: E402
import sc_slate_feed  # noqa: E402

NODE = shutil.which("node")


def at(sec):
    return f"<2026-12-27T16:{sec // 60:02d}:{sec % 60:02d}.000Z> "


def note(sec, text, n, mid="00000000-0000-0000-0000-000000000000"):
    return (at(sec) + f'[Notice] <SHUDEvent_OnNotification> Added notification "{text}: " [{n}] to queue. New queue size: 1, '
            f"MissionId: [{mid}], ObjectiveId: [] [Team_CoreGameplayFeatures][Missions][Comms]")


def lost(sec, killer="Pilot_X", cls="AEGS_Gladius", level=2, reason="Combat"):
    return (at(sec) + f"[Notice] <Vehicle Destroyed> Vehicle '{cls}_{sec}' [{900000 + sec}] class '{cls}' (owner player [5], driver [0]) "
            f"destroyed: reason [{reason}] level [1] -> [{level}] at x killer '{killer}' [55]")


class LogTests(unittest.TestCase):
    def setUp(self):
        self.s = sc_livelog.LogState()

    def feed(self, *lines):
        for ln in lines:
            for part in ln.split("\n"):
                self.s.feed(part)

    def test_a_blueprint_names_the_contract_right_before_it(self):
        a, b = "a1111111-0000-0000-0000-000000000001", "b1111111-0000-0000-0000-000000000001"
        self.feed(note(1, "Contract Accepted: Guard the Client [BP]*", 1, a), note(2, "Contract Accepted: Carry a Box", 2, b),
                  note(100, "Contract Complete: Guard the Client [BP]*", 3, a), note(102, "Received Blueprint: Veil", 4),
                  note(103, "Received Blueprint: Havoc Scattergun", 5),
                  note(200, "Contract Complete: Carry a Box", 6, b), note(201, "Received Blueprint: Arclight Pistol", 7),
                  note(230, "Received Blueprint: P4-AR Rifle", 8))
        got = [(r["n"], r["from"]) for r in self.s.state()["bps"]]
        self.assertEqual([n for n, _ in got], ["Veil", "Havoc Scattergun", "Arclight Pistol", "P4-AR Rifle"])
        self.assertTrue(got[0][1].startswith("Guard the Client") and got[1][1] == got[0][1])
        self.assertEqual([f for _, f in got[2:]], [None, None])         # a contract without [BP], and none near

    def end(self, sec, mid, how="Complete"):
        return at(sec) + f"[Notice] <EndMission> Ending mission for player. MissionId[{mid}] Player[Me] PlayerId[1] CompletionType[{how}] Reason[Mission Ended] [Team_MissionFeatures][Missions]"

    def test_a_contract_that_ends_with_its_bare_title(self):
        """SC 5.0: no "Contract Complete:" in front, the end is in the line before, seen 2026-12-28"""
        a, b, c = (f"{x}1111111-0000-0000-0000-000000000001" for x in "abc")
        T = "Destroyed Hopes <EM4>[50 Rep]</EM4>"
        for order in (0, 1):
            self.setUp()
            for n, (mid, how) in enumerate(((a, "Complete"), (b, "Fail"))):
                two = [self.end(50 + n, mid, how), note(50 + n, T, 20 + n, mid)]
                self.feed(note(1 + n, "Contract Accepted:  " + T, 1 + n, mid), *(two[::-1] if order else two))
            got = [(n["text"], n["group"]) for n in self.s.state()["notices"]]
            self.assertEqual(got[1::2], [("Contract Complete: Destroyed Hopes", "msn"), ("Contract Failed: Destroyed Hopes", "msn")])
            self.assertEqual([x["status"] for x in self.s.state()["contracts"]], ["complete", "failed"])
        self.feed(note(60, "Destroyed Hopes", 30), note(61, "Destroyed Hopes", 31, c))       # not that contract's: as it came
        self.assertEqual([n["group"] for n in self.s.state()["notices"]][-2:], ["alert", "alert"])

    def test_the_games_placeholder_is_no_notice(self):
        self.feed(note(1, "Downloading: <= UNINITIALIZED =>", 1))
        self.assertEqual(self.s.state()["notices"], [])

    def test_one_receipt_counts_once(self):
        ln = note(5, "Received Blueprint: Veil", 9)
        self.feed(ln, ln)
        self.assertEqual(len(self.s.state()["bps"]), 1)
        self.assertIn("Received Blueprint: Veil", [n["text"] for n in self.s.state()["notices"]][0])

    def test_money_sent_is_told_from_money_offered(self):
        self.s._asks("x", ["Pilot_A wants to send you 5,000 aUEC"], 10)
        self.s._asks("x", ["Pilot_B wants to send you 100 aUEC"], 11)
        self.s._asks("x", ["Pilot_A has sent you"], 12)
        said = {p["n"]: p["what"] for p in sc_feed.people(self.s.state())}
        self.assertEqual(said, {"Pilot_A": "Sent you 5,000 aUEC", "Pilot_B": "Offered you 100 aUEC"})


class PeopleTests(unittest.TestCase):
    def kill(self, who, t, **k):
        return dict({"t": t, "cls": "AEGS_Gladius", "level": 2, "reason": "Combat", "killer": who, "npc": False, "by_me": False, "mine": False}, **k)

    def ask(self, kind, who, t, what=None):
        return {"kind": kind, "who": who, "what": what, "t": t, "open": False}

    def test_one_row_each_with_the_last_thing_they_did(self):
        log = {"me": "Me", "kills": [self.kill("Ann", 10), self.kill("ann", 30, mine=True), self.kill("Me", 40, by_me=True), self.kill("X", 41, npc=True),
                                     self.kill("DRAK_Cutlass_Black_1234567", 42), self.kill("unknown", 43), self.kill("Cy", 45, reason="Collision"), self.kill(None, 44)],
               "asks": [self.ask("friend", "Bob", 50), self.ask("party", "Ann", 20), self.ask("contract", None, 60, "Title"), self.ask("party", "ME", 70)]}
        self.assertEqual([(p["n"], p["k"], p["t"]) for p in sc_feed.people(log)], [("Bob", "friend", 50), ("ann", "kill", 30)])

    def test_empty(self):
        self.assertEqual(sc_feed.people({}), [])
        self.assertEqual(sc_feed.people({"kills": None, "asks": None}), [])


class PlaceTests(unittest.TestCase):
    def test_only_fresh_entries_get_your_place_and_keep_it(self):
        p, log = sc_feed.Places(), lambda: {"kills": [{"t": 100, "cls": "a", "killer": "x"}, {"t": 900, "cls": "b", "killer": "x"}], "asks": []}
        a = log()
        p.step(a, "New Hamlet", 905)
        self.assertEqual([k["place"] for k in a["kills"]], [None, "New Hamlet"])
        b = log()
        p.step(b, "Levski", 2000)
        self.assertEqual([k["place"] for k in b["kills"]], [None, "New Hamlet"])

    def test_no_place_known(self):
        p, a = sc_feed.Places(), {"kills": [{"t": 100, "cls": "a", "killer": "x"}]}
        p.step(a, None, 101)
        self.assertIsNone(a["kills"][0]["place"])

    def test_place_of(self):
        h = lambda *n: {"actor": {"state": {"location": {"hierarchy": [{"display_name": x} for x in n]}}}}
        self.assertEqual(sc_feed.place_of(h("Nyx System", "Nyx I", "")), "Nyx I")
        for none in (None, {}, {"actor": None}, h()):
            self.assertIsNone(sc_feed.place_of(none))


class PageTests(unittest.TestCase):
    @unittest.skipUnless(NODE, "needs node")
    def test_filters(self):
        src = "const module={exports:{}};" + sc_slate_feed.FEED_MODEL_JS + r"""
        const M=module.exports,e=(g,t,f)=>['12:00','i',g,t,false,'',f||'',1];
        const feed=[e('alert','Hostile'),e('msn','a'),e('money','Awarded 5 aUEC'),e('bp','Received Blueprint: Veil','bp'),e('people','Bob Friend Request: Add to Friends?'),
          e('people','Friend Added'),e('zone','z'),e('ship','s'),e('ship','c','chan'),e('something new','x')];
        const K=[{by_me:true},{by_me:true,mine:true},{killer:'x'},{reason:'Collision'}];
        console.log(JSON.stringify({c:M.feedCounts(feed,K,[{n:'bob'}],[{}]),t:M.feedTally(K),tabs:Object.values(M.FEED_TABS).map(x=>x[0]),
          all:['tip','alert','msn','money','people','ship','zone','SHIP LOST','CONNECTION','RADIATION','CRIME STAT','CONTRACT','bp'].map(M.feedTab)}))"""
        got = json.loads(subprocess.run([NODE, "-e", src], capture_output=True, text=True, encoding="utf-8", check=True).stdout)
        self.assertEqual(got["c"], {"all": 13, "combat": 5, "people": 2, "missions": 1, "rewards": 2, "zones": 1, "system": 2})
        self.assertEqual(got["t"], {"you": 1, "other": 1, "crash": 1})
        self.assertEqual(got["tabs"], ["ALL", "COMBAT", "PEOPLE", "MISSIONS", "REWARDS", "ZONES", "SYSTEM"])
        self.assertEqual(got["all"], ["system", "combat", "missions", "rewards", "people", "system", "zones", "combat", "system", "system", "combat", "missions", "rewards"])

    def test_every_notice_group_of_the_log_has_a_filter(self):
        for g, _ in sc_livelog.GROUPS:
            self.assertIn(f"'{g}'", sc_slate_feed.FEED_MODEL_JS)

    def test_groups_by_how_a_notice_starts(self):
        for text, group in (("New Objective: Neutralize all hostiles", "msn"), ("Contract Complete: Destroyed Hopes", "msn"), ("Hostile Ship Detected", "alert"),
                            ("Received Blueprint: Reward Rifle", "bp"), ("Awarded 5 aUEC", "money")):
            self.assertEqual(sc_livelog.group_of(text), group, text)

    def test_silhouettes_cover_what_the_picker_returns(self):
        import re
        names = set(re.findall(r"'([a-z]+)'", re.sub(r"cat===?'[^']+'|/[^/]+/", "", sc_slate_feed._PICK)))
        self.assertLessEqual(names - {"toLowerCase"}, set(sc_slate_feed.SILS))
        self.assertIn("SILS=", sc_slate.slate_html())


if __name__ == "__main__":
    unittest.main()
