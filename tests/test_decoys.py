"""DECOY and NOISE in a made-up ship: it takes the keys like the game does. No key ever leaves this test."""
import json
import os
import shutil
import subprocess
import sys
import threading
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_decoys as D  # noqa: E402
import sc_keys  # noqa: E402
import sc_slate_row  # noqa: E402

H, J, RALT, LALT = (sc_keys.SCAN[k] for k in ("h", "j", "ralt", "lalt"))
NODE = shutil.which("node")


class Ship:
    """burst: what the ship is set to. front: () -> bool. fail: the send that Windows refuses."""

    def __init__(self, burst=1, decoy=48, noise=5, number=None, cls="AEGS_Gladius", on=True, front=None, fail=None):
        self.burst, self.n, self.cls = burst, {"DECOY": decoy, "NOISE": noise}, cls
        self.t, self.down, self.sent, self.due, self.launches = 0.0, [], [], [], []
        self.cfg = {"power_keys": on, "decoys": {"": number} if number else None}
        self.front, self.fail, self.dead = front or (lambda: True), fail, False
        self.keys = sc_keys.Keys(front=lambda: self.front(), send=self.send, sleep=self.sleep, bring=lambda: False)
        self.d = D.Decoys(lambda: self.cfg, self.save, lambda: ("LIVE", ""), self.keys, self.snap, lambda: self.t)

    def save(self, ch):
        self.cfg.update(ch)
        return self.cfg

    def sleep(self, s):
        self.t += s
        while self.due and self.due[0][0] <= self.t:
            k = self.due.pop(0)[1]
            self.n[k] = max(0, self.n[k] - 1)

    def snap(self):
        return {"vehicle": {"state": {"class_name": self.cls}}, "weapons": {"countermeasures": [{"type": k, **({"amount": v} if v else {})} for k, v in self.n.items()]}}

    def send(self, c, up):
        self.sent.append((c, up))
        if self.fail == len(self.sent) and not up:
            return False
        if up:
            if c in self.down:
                self.down.remove(c)
            return True
        self.down.append(c)
        if self.dead:
            return True
        if c == H and RALT in self.down:
            self.burst += 1
        elif c == H and LALT in self.down:
            self.burst = max(1, self.burst - 1)
        elif c in (H, J):
            kind, n = ("DECOY", self.burst) if c == H else ("NOISE", 1)
            self.launches.append(n)
            self.due += [(self.t + .3 + .19 * i, kind) for i in range(n)]
        return True


class Launches(unittest.TestCase):
    def test_the_first_tap_learns_the_burst_and_every_one_after_it_fits(self):
        s = Ship(burst=7, number=3)
        self.assertEqual(s.d.do({"decoy": 1}), {"ok": True, "status": "OK", "want": 3, "launched": 7})
        self.assertEqual((s.burst, s.d.burst), (3, 3))              # corrected right after it
        self.assertEqual(s.d.do({"decoy": 1})["launched"], 3)
        self.assertEqual((s.launches, s.n["DECOY"], s.down), ([7, 3], 38, []))

    def test_a_new_number_sets_the_ship_at_once_and_launches_nothing(self):
        s = Ship(burst=3, number=3)
        s.d.do({"decoy": 1})
        for n in (5, 2, 10, 1):
            self.assertEqual(s.d.do({"set": n})["status"], "OK")
            self.assertEqual(s.burst, n)
        self.assertEqual((s.launches, s.down), ([3], []))
        self.assertEqual(s.d.do({"decoy": 1})["launched"], 1)

    def test_before_the_first_launch_only_the_number_is_kept(self):
        s = Ship(burst=4)
        self.assertEqual(s.d.do({"set": 6}), {"ok": True, "status": "OK", "n": 6})
        self.assertEqual((s.sent, s.d.state()["n"]), ([], 6))

    def test_never_more_than_are_left(self):
        s = Ship(burst=5, decoy=7, number=5)
        s.d.do({"decoy": 1})
        r = s.d.do({"decoy": 1})
        self.assertEqual((r["want"], r["launched"], s.launches, s.n["DECOY"]), (2, 2, [5, 2], 0))
        self.assertEqual(s.d.do({"decoy": 1})["status"], "NONE_LEFT")
        self.assertEqual(len(s.launches), 2)

    def test_changed_by_hand_shows_and_is_corrected(self):
        s = Ship(burst=3, number=3)
        s.d.do({"decoy": 1})
        s.burst = 1
        self.assertEqual(s.d.do({"decoy": 1})["launched"], 1)
        self.assertEqual(s.d.do({"decoy": 1})["launched"], 3)

    def test_nothing_came(self):
        s = Ship(number=3)
        s.dead = True
        self.assertEqual((s.d.do({"decoy": 1})["launched"], s.d.burst), (0, None))

    def test_noise_is_one_tap_one_launch(self):
        s = Ship(burst=6, number=6)
        self.assertEqual(s.d.do({"noise": 1}), {"ok": True, "status": "OK", "want": 1, "launched": 1})
        self.assertEqual([c for c, up in s.sent], [J, J])

    def test_the_number_is_kept_per_ship(self):
        s = Ship()
        s.d.do({"set": 5})
        s.cls = "ANVL_Hornet"
        self.assertEqual(s.d.state()["n"], D.FIRST)
        s.d.do({"set": 2})
        s.cls = "AEGS_Gladius"
        self.assertEqual((s.d.state()["n"], s.cfg["decoys"]), (5, {"AEGS_Gladius": 5, "ANVL_Hornet": 2}))


class Guards(unittest.TestCase):
    def test_other_window_switch_off_and_bad_bodies(self):
        self.assertEqual(Ship(front=lambda: False).d.do({"decoy": 1})["status"], "NOT_IN_FRONT")
        self.assertEqual(Ship(on=False).d.do({"decoy": 1})["status"], "OFF")
        for b in (None, {}, {"set": 0}, {"set": 11}, {"set": True}, {"set": "3"}, {"x": 1}):
            s = Ship()
            self.assertEqual((s.d.do(b)["status"], s.sent), ("NOT_ALLOWED", []), b)

    def test_every_key_comes_up_when_the_window_goes_or_windows_refuses(self):
        for cut in range(1, 24):
            for how in ("front", "fail"):
                s = Ship(burst=2, number=2)
                s.d.do({"decoy": 1})
                s.sent.clear()
                if how == "front":
                    s.front = lambda s=s, cut=cut: len(s.sent) < cut
                else:
                    s.fail = cut
                s.d.do({"set": 8})
                s.d.do({"decoy": 1})
                self.assertEqual((s.down, s.keys.busy.locked()), ([], False), (how, cut))

    def test_one_run_at_a_time(self):
        s = Ship()
        s.keys.busy.acquire()
        self.assertEqual((s.d.do({"decoy": 1})["status"], s.sent), ("BUSY", []))

    def test_a_second_tap_ends_the_count_of_the_first(self):
        s = Ship(burst=3, number=3)
        s.d.do({"decoy": 1})
        real, again = s.sleep, []

        def sleep(x):
            real(x)
            if len(s.launches) == 2 and not again and not s.keys.busy.locked():
                again.append(1)
                again.append(s.d.do({"decoy": 1}))
        s.keys.sleep = sleep
        self.assertIsNone(s.d.do({"decoy": 1})["launched"])
        self.assertEqual((s.launches, s.d.burst is None or s.d.burst == 3 or s.burst == s.d.burst), ([3, 3, 3], True))

    def test_the_players_own_keys(self):
        with mock.patch.dict(sc_keys.DEFAULTS, {D.KEYS["launch"]: "np_1"}):
            s = Ship(number=1)
            s.d.do({"decoy": 1})
            self.assertEqual(s.sent[0][0], sc_keys.SCAN["np_1"])
        with mock.patch.dict(sc_keys.DEFAULTS, {D.KEYS["noise"]: ""}):
            self.assertEqual(Ship().d.do({"noise": 1})["status"], "NO_KEY")


@unittest.skipUnless(NODE, "needs node")
class Page(unittest.TestCase):
    def test_the_lines_and_the_fight_row(self):
        js = sc_slate_row.ROW_MODEL_JS + """const K=['press:mm-nav','press:mm-scm','op:GUNS','op:SCAN','press:qt','press:gear','press:coupled','pg:p','press:ping','press:atc','guard:eject','cm:decoy','cm:noise'].map(a=>[a,,,,,,a==='op:GUNS']),
          X=rowSplit(K,'fight',10),a=q=>q&&q[0],s=(w,l)=>cmSays({want:w,launched:l});
          console.log(JSON.stringify([X.row.map(a),X.more.map(a).filter(q=>/qt|ping/.test(q)),cmLine(48,3),cmLine(5,null),cmLine(null,3),[s(3,3),s(3,2),s(3,7),s(3,0),s(3,null)]]))"""
        r = subprocess.run([NODE, "-"], input=js, capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        row, more, a, b, c, say = json.loads(r.stdout)
        self.assertEqual(row, ["press:mm-nav", "press:mm-scm", "op:SCAN", "op:GUNS", "cm:decoy", "cm:noise", "pg:p", "press:coupled", "guard:eject"])
        self.assertEqual((row[-1], more), ("guard:eject", ["press:qt", "press:ping"]))
        self.assertEqual((a, b, c), ("x3 \u00b7 48 left", "5 left", "x3 \u00b7 \u2014"))
        self.assertEqual(say, ["3 launched", "2 of 3", "7, set 3", "none launched", "launched"])


if __name__ == "__main__":
    unittest.main()
