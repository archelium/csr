"""Kestrel's job keys (sc_slate_jobs): which slot a key takes, at most two in one, when a choice closes, what may be sent."""
import json
import os
import re
import shutil
import subprocess
import sys
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_live_files  # noqa: E402
import sc_slate  # noqa: E402
import sc_slate_jobs as J  # noqa: E402
import sc_slate_main  # noqa: E402
import sc_stats  # noqa: E402

NODE = shutil.which("node")
NEW = {"v_enter_remote_turret_1", "v_enter_remote_turret_2", "v_enter_remote_turret_3", "v_toggle_docking_request",
       "v_atc_loading_area_request", "v_toggle_mining_laser_type", "v_mining_use_permanent_modifier",
       "v_mining_use_consumable1", "v_mining_use_consumable2", "v_mining_use_consumable3", "v_jettison_volatile_cargo",
       "v_salvage_focus_all_heads", "v_salvage_focus_left", "v_salvage_focus_right", "v_salvage_focus_fracture",
       "v_salvage_focus_disintegrate", "v_salvage_increase_beam_spacing", "v_salvage_decrease_beam_spacing",
       "v_salvage_cycle_modifiers_focused"}
PROSPECTOR = "qt gear ping doors locks lights atc hail coupled pgp destr"
VULTURE = "qt gear vtol ping doors locks lights atc hail coupled pgp destr"


def node(expr):
    r = subprocess.run([NODE, "-e", "const module={exports:{}};" + J.JOBS_MODEL_JS + "process.stdout.write(JSON.stringify(%s))" % expr],
                       capture_output=True, text=True, encoding="utf-8", timeout=30)
    if r.returncode:
        raise AssertionError(r.stderr)
    return json.loads(r.stdout)


@unittest.skipUnless(NODE, "node not installed")
class DeckTests(unittest.TestCase):
    def deck(self, ids, ops, mode, turrets=0):
        d = {"master": True, "ops": ops, "list": [{"id": i} for i in ids.split()]}
        return node("jbDeck(%s,%s)" % (json.dumps(d), json.dumps({"mode": mode, "turrets": turrets, "room": 12})))

    def ids(self, *a, **k):
        return [b["id"] for b in self.deck(*a, **k)["list"]]

    def test_the_deck_never_changes_its_slots_with_the_mode(self):
        for ids, job, mode in ((PROSPECTOR, "MINING", "mining"), (VULTURE, "SALVAGE", "salvage")):
            ops = [job, "GUNS", "SCAN"]
            a, b = self.ids(ids, ops, "scanning"), self.ids(ids, ops, mode)
            self.assertEqual(len(a), 10)                    # and NAV/SCM and GUNS/SCAN
            self.assertEqual(len(a), len(b))
            stay = ["job-" + job, "qt", "gear", "ping", "pgp", "destr"]
            self.assertEqual([a.index(i) for i in stay], [b.index(i) for i in stay])

    def test_mining(self):
        self.assertEqual(self.ids(PROSPECTOR, ["MINING", "GUNS", "SCAN"], "mining"),
                         ["job-MINING", "qt", "gear", "ping", "m-1+m-2", "m-3+lights", "m-jett", "m-laser+m-beam", "pgp", "destr"])

    def test_salvage(self):
        self.assertEqual(self.ids(VULTURE, ["SALVAGE", "GUNS", "SCAN"], "salvage"),
                         ["job-SALVAGE", "qt", "gear", "s-left+s-right", "ping", "s-all+s-mod", "s-nar+s-wid", "s-frac+s-dis", "pgp", "destr"])

    def test_two_keys_in_a_slot_at_most(self):
        for ids, ops, mode in ((PROSPECTOR, ["MINING", "GUNS", "SCAN"], "mining"), (VULTURE, ["SALVAGE", "GUNS", "SCAN"], "salvage"),
                               (VULTURE, ["GUNS", "SCAN"], "combat")):
            d = self.deck(ids, ops, mode)
            self.assertLessEqual(len(d["ops"]), 2)
            for b in d["list"]:
                self.assertLessEqual(len(b.get("pair", [])), 2)

    def test_turrets(self):
        self.assertIn("turrets", self.ids(VULTURE, ["SCAN"], "combat", 3))
        self.assertIn("turrets", self.ids(VULTURE, ["SCAN"], "combat", 2))
        one = self.ids(VULTURE, ["SCAN"], "combat", 1)      # one turret: the key enters it
        self.assertIn("tur1", one)
        self.assertNotIn("turrets", one)
        none = self.ids(VULTURE, ["SCAN"], "combat")
        self.assertFalse({"tur1", "turrets"} & set(none))

    def test_a_full_deck_stays_within_its_slots(self):
        full = "qt gear wings vtol ping doors locks lights atc hail coupled pgp eject destr"
        for t in (0, 1, 3):
            self.assertLessEqual(len(self.ids(full, ["GUNS", "SCAN"], "combat", t)) + 2, 12)


@unittest.skipUnless(NODE, "node not installed")
class ChoiceTests(unittest.TestCase):
    def stay(self, was=(), **now):
        a = {"t": 0, "seat": "pilot", "ship": "RSI_Galaxy", "sd": False, "ma": False, "crit": list(was)}
        return node("jbStay(%s,%s)" % (json.dumps(a), json.dumps({**a, "t": 1000, **now})))

    def test_stays_open(self):
        self.assertTrue(self.stay())
        self.assertFalse(self.stay(t=8000))

    def test_closes_when_the_deck_is_needed(self):
        for now in ({"sd": True}, {"ma": True}, {"seat": "gunner"}, {"seat": "foot"}, {"ship": "ARGO_MOLE"}, {"crit": ["hull"]}, {"crit": ["misl"]}):
            self.assertFalse(self.stay(**now), now)

    def test_an_old_alert_doesnt_block_it(self):
        self.assertTrue(self.stay(was=["qt"], crit=["qt"]))
        self.assertTrue(self.stay(was=["qt"], crit=[]))
        self.assertFalse(self.stay(was=["qt"], crit=["qt", "hull"]))

    def test_nav_has_no_guns_mode(self):
        # 2026-12-29: in NAV the game goes between quantum and scan mode, GUNS did nothing and left the player in SCAN
        self.assertEqual(node("['GUNS','SCAN','MINING'].map(o=>[jbOp(o,'nav'),jbOp(o,'scm'),jbOp(o,null)])"),
                         [["QT", "GUNS", "GUNS"], ["SCAN"] * 3, ["MINING"] * 3])
        self.assertIn("QT:['v_set_quantum_mode','quantum_navigation']", sc_slate.SLATE_JS)
        self.assertIn("D.ops.map(q=>{const o=jbOp(q,STATE.master)", sc_slate_main.MAIN_JS)
        self.assertIn("v_set_quantum_mode", sc_stats.SLATE_ACTIONS)

    def test_no_taps_while_the_deck_changes(self):
        self.assertEqual(node("[jbFresh(1000,1000),jbFresh(1000,1299),jbFresh(1000,1300)]"), [True, True, False])
        self.assertIn("jbFresh(DKT,performance.now())&&e.target.closest('#deck')", sc_slate_main.MAIN_JS)


class ActionTests(unittest.TestCase):
    def test_exactly_these_actions(self):
        acts = set(re.findall(r"'(v_[a-z_0-9]+)'", J.JOBS_JS))
        self.assertEqual(acts, NEW)
        self.assertEqual(len(NEW), 19)
        self.assertEqual(NEW - sc_stats.SLATE_ACTIONS, set())

    def test_nothing_else_gets_through(self):
        got = {a for a in sc_stats.SLATE_ACTIONS if re.search(r"mining|salvage|turret|jettison|dock|loading", a)}
        self.assertEqual(got - {"v_set_mining_mode", "v_set_salvage_mode"}, NEW)
        self.assertEqual(len(sc_stats.SLATE_ACTIONS), 93 + 19)
        sent = []
        with mock.patch.object(sc_stats, "_ACTION_LAST", {}):
            for bad in ("v_salvage_toggle_gimbal_mode", "v_salvage_reset_gimbal", "v_salvage_cycle_modifiers_left", "v_enter_remote_turret_4",
                        "v_mining_use_consumable4", "v_toggle_all_portlocks", "v_set_refuel_mode", "v_scanning_trigger_scan"):
                sent.append(sc_stats.slate_action({"action": bad})["status"])
        self.assertEqual(set(sent), {"NOT_ALLOWED"})

    def test_jettison_has_a_cover(self):
        self.assertRegex(J.JOBS_JS, r"BTN\['m-jett'\]=\{[^}]*kind:'guard'")

    def test_in_the_page(self):
        html = sc_slate.slate_html()
        self.assertIn("function jbDeck", html)
        for k in J.JOBS_SYMBOLS:
            self.assertEqual(html.count('id="%s"' % k), 1)
        self.assertIn("#deck.pk", sc_live_files._main())


if __name__ == "__main__":
    unittest.main()
