"""MAIN's keys in one row: fixed places, the four of the moment, nothing lost behind MORE."""

import json
import os
import shutil
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import sc_slate_row  # noqa: E402

NODE = shutil.which("node")
#: everything the deck of a ship can hold: flat, as the row gets it
ALL = ["press:mm-nav", "press:mm-scm", "op:GUNS", "op:SCAN", "press:qt", "press:gear", "press:wings", "press:doors", "press:locks", "press:ping", "auto", "press:lights",
       "press:atc", "pick:more", "press:coupled", "pg:p", "guard:eject", "guard:destr"]


@unittest.skipUnless(NODE, "needs node")
class Row(unittest.TestCase):
    def js(self, expr):
        r = subprocess.run([NODE, "-e", sc_slate_row.ROW_MODEL_JS + "process.stdout.write(JSON.stringify(" + expr + "))"], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def split(self, keys, moment="flight", n=10):
        got = self.js("(()=>{const x=rowSplit(%s.map(a=>[a]),%s,%d);return {row:x.row.map(q=>q&&q[0]),more:x.more.map(q=>q[0])}})()" % (json.dumps(keys), json.dumps(moment), n))
        return got["row"], got["more"]

    def test_no_key_is_lost_and_none_is_new(self):
        for moment in ("flight", "fight", "landed"):
            for n in (9, 10):
                for gone in [None] + ALL:
                    keys = [k for k in ALL if k != gone]
                    row, more = self.split(keys, moment, n)
                    self.assertEqual(sorted(k for k in row + more if k), sorted(keys), (moment, n, gone))
                    self.assertEqual(len(row), n - 1)

    def test_the_six_places_are_the_same_in_every_moment(self):
        for moment in ("flight", "fight", "landed"):
            row, _ = self.split(ALL, moment)
            self.assertEqual(row[:4] + row[8:], ["press:mm-nav", "press:mm-scm", "op:SCAN", "op:GUNS", "guard:eject"])
        self.assertEqual(self.split(ALL)[0][4:8], ["press:qt", "press:gear", "press:ping", "press:atc"])
        self.assertEqual(self.split(ALL, "landed")[0][4:8], ["press:doors", "press:gear", "press:locks", "press:atc"])

    def test_a_ship_without_ejection_keeps_the_place_empty(self):
        row, more = self.split([k for k in ALL if k != "guard:eject"])
        self.assertIsNone(row[8])
        self.assertIn("guard:destr", more)

    def test_a_vehicle_with_few_keys_has_them_all_in_the_row(self):
        self.assertEqual(self.split(["press:doors", "press:locks", "press:lights"]), (["press:doors", "press:locks", "press:lights"], []))

    def test_keys_never_change_under_a_finger(self):
        got = self.js("(()=>{const S={m:null},o=[];o.push(rowMoment(S,'flight',false,1000));o.push(rowMoment(S,'fight',true,2000));o.push(rowMoment(S,'fight',false,2300));o.push(rowMoment(S,'fight',false,2600));o.push(S.free);return o})()")
        self.assertEqual(got, ["flight", "flight", "flight", "fight", 3200])

    def test_self_destruct_keeps_more_open_until_the_second_tap(self):
        self.assertEqual(self.js("[rowStays('guard:destr',true),rowStays('guard:destr',false),rowStays('press:lights',true)]"), [True, False, False])

    def test_ten_keys_on_every_ipad_but_the_smallest(self):
        """The glass, how it is drawn (frame at least 1180 x 740, 101 for the tabs and the edges) and what the row makes of it."""
        for w, h, want in ((1210, 834, "mid"), (1210, 740, "mid"), (1180, 820, "mid"), (1194, 834, "mid"), (1080, 810, "mid"), (1366, 1024, "full"), (1408, 937, "full"),
                           (1366, 620, "full"), (1024, 768, "small"), (1024, 690, "small")):
            z = min(1, w / 1180, h / 740)
            mn = round(w / z) - 101
            self.assertEqual(self.js("rowFit(%d,%f)" % (mn, z)), want, (w, h))
            if want != "small":
                self.assertGreaterEqual((mn - 321 - 12 - 9 * 5) / 10 * z, 44, (w, h))


if __name__ == "__main__":
    unittest.main()
