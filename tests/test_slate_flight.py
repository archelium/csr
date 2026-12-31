"""MAIN in flight: the boost arc and when the line under the map is one line."""

import json
import os
import shutil
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import sc_slate_flight  # noqa: E402

NODE = shutil.which("node")


@unittest.skipUnless(NODE, "needs node")
class Flight(unittest.TestCase):
    def js(self, expr):
        r = subprocess.run([NODE, "-e", sc_slate_flight.FLIGHT_MODEL_JS + "process.stdout.write(JSON.stringify(" + expr + "))"], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_both_ends_of_the_arc_run_to_the_middle(self):
        for v, off in ((60, -20), (100, 0), (0, -50), (10, -45)):
            b = self.js("flBoost({reserves:%d})" % v)
            self.assertEqual((b["dash"], b["off"], b["full"]), ("%d 100" % v, off, v == 100))

    def test_low_goes_by_the_game_and_no_boost_is_no_arc(self):
        self.assertTrue(self.js("flBoost({reserves:20,critical:true})")["low"])
        self.assertFalse(self.js("flBoost({reserves:20})")["low"])
        self.assertEqual(self.js("[flBoost(null),flBoost({reserves:null})]"), [None, None])

    def test_one_line_only_for_a_plain_contract_without_a_squad(self):
        self.assertEqual(self.js("[flLine({plain:true}),flLine({plain:true,squad:true}),flLine({plain:false})]"), [True, False, False])

    def test_the_column_has_every_name_the_numbers_go_to(self):
        for i in ("sl", "sn", "su", "sg", "lim", "gear", "md", "hz", "jump", "bg", "ng2", "sys", "env"):
            self.assertIn('id="%s"' % i, sc_slate_flight.FLIGHT_JS)

    def test_the_lamps_and_the_place_of_g_stay_in_a_fight(self):
        css = sc_slate_flight.FLIGHT_CSS
        self.assertNotRegex(css, r"\.rwf[^{}]*#ann[^{}]*\{display:none")
        self.assertIn(".rwl .gg{visibility:hidden}", css)        # hidden, not gone: nothing below it moves


if __name__ == "__main__":
    unittest.main()
