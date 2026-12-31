"""MAIN on a phone held upright: two rows of keys, none lost, the lower row never changes."""

import json
import os
import shutil
import subprocess
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import sc_slate_phone  # noqa: E402
import sc_slate_row  # noqa: E402
from tests.test_slate_row import ALL  # noqa: E402

NODE = shutil.which("node")
KEYS = list(dict.fromkeys(ALL + ["cm:decoy", "cm:noise"]))


@unittest.skipUnless(NODE, "needs node")
class Phone(unittest.TestCase):
    def split(self, cases):
        js = sc_slate_row.ROW_MODEL_JS + sc_slate_phone.PHONE_MODEL_JS + "process.stdout.write(JSON.stringify(" + json.dumps(cases) + ".map(([L,m])=>{const x=rowPhone(L.map(a=>[a]),m);return {row:x.row.map(q=>q&&q[0]),more:x.more.map(q=>q[0])}})))"
        r = subprocess.run([NODE, "-e", js], capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)

    def test_no_key_is_lost_and_none_is_new(self):
        cases = [([k for k in KEYS if k != gone], m) for m in ("flight", "fight", "landed") for gone in [None] + KEYS]
        for (keys, m), got in zip(cases, self.split(cases)):
            self.assertEqual(sorted(k for k in got["row"] + got["more"] if k), sorted(keys), m)
            self.assertEqual(len(got["row"]), 7)

    def test_the_lower_row_stays(self):
        for got in self.split([(KEYS, m) for m in ("flight", "fight", "landed")]):
            self.assertEqual(got["row"][4:], ["press:mm-nav", "press:mm-scm", "op:GUNS"])

    def test_fight_with_and_without_ejection(self):
        a, b = self.split([(KEYS, "fight"), ([k for k in KEYS if k != "guard:eject"], "fight")])
        self.assertEqual(a["row"][:4], ["cm:decoy", "cm:noise", "pg:p", "guard:eject"])
        self.assertEqual(b["row"][:4], ["cm:decoy", "cm:noise", "pg:p", "op:SCAN"])
        self.assertIn("guard:destr", a["more"])


if __name__ == "__main__":
    unittest.main()
