"""The three steps to a tablet: what each state of the game, the access and the devices says, and which button is there."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_csr_connect as K  # noqa: E402
import sc_stats  # noqa: E402

NODE = shutil.which("node")
URL = "http://192.168.1.20:7890/live?k=x"
OFF = {"line": False, "line50": False, "game": None, "applied": False, "service": None}
ON = dict(OFF, line=True, line50=True, applied=True)


@unittest.skipUnless(NODE, "needs node")
class Steps(unittest.TestCase):
    def steps(self, ch=ON, rec=None, phone=False, url=URL, why=None, devices=0, more=False, channels=None):
        st = {"settings": {"phone": phone}, "recorder": rec or {"state": "idle"}, "channels": {"LIVE": ch} if channels is None else channels,
              "phone": {"url": url if phone else None, "why": why, "devices": devices}}
        r = subprocess.run([NODE, "-"], input=K.CONNECT_MODEL_JS + f"process.stdout.write(JSON.stringify(kcSteps({json.dumps(st)},'LIVE',{json.dumps(more)})))",
                           capture_output=True, text=True, encoding="utf-8", timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr[-600:])
        d = json.loads(r.stdout)
        self.assertLessEqual(sum(bool(x.get("b") and len(x["b"]) > 2) for x in d["steps"]), 1)         # one main button at most
        return d

    def look(self, **kw):
        d = self.steps(**kw)
        return [x["st"] for x in d["steps"]], [x["b"][1] if x.get("b") else None for x in d["steps"]], d["code"]

    def test_the_way_from_nothing(self):
        self.assertEqual(self.look(ch=OFF), (["now", "todo", "todo"], ["data", None, None], False))
        self.assertEqual(self.look(), (["done", "now", "todo"], [None, "tablet", None], False))
        self.assertEqual(self.look(phone=True), (["done", "done", "now"], [None, None, None], True))
        self.assertEqual(self.look(phone=True, devices=1), (["done", "done", "done"], [None, None, "more"], False))

    def test_access_on_but_game_data_off(self):
        self.assertEqual(self.look(ch=OFF, phone=True), (["now", "done", "todo"], ["data", None, None], True))      # the code is there, its number isn't lit

    def test_a_second_tablet(self):
        d = self.steps(phone=True, devices=1, more=True)
        self.assertTrue(d["code"])
        self.assertEqual(self.steps(phone=True, devices=2)["steps"][2]["s"], "2 Devices Connected")

    def test_the_game_runs(self):
        one = lambda **kw: self.steps(**kw)["steps"][0]
        off = {"state": "off", "reason": "port", "why": "free"}
        self.assertEqual(one(ch=dict(ON, applied=False), rec=off)["s"], "Restart Star Citizen once.")
        self.assertEqual(one(rec=off)["st"], "wait")
        self.assertEqual(one(rec={"state": "live", "channel": "LIVE"})["s"], "On, Connected")
        self.assertIn("Options, Comms", one(rec=dict(off, reason="pass"))["s"])
        self.assertIn("sends none", one(ch=dict(ON, service=False), rec=off)["s"])
        # none of them holds up the tablet
        self.assertEqual(self.look(ch=dict(ON, applied=False), rec=off), (["wait", "now", "todo"], [None, "tablet", None], False))

    def test_the_lines_in_user_cfg(self):
        """the question names what enable_user_cfg() adds"""
        self.assertEqual((self.steps(ch=OFF)["lines"], self.steps(ch=dict(OFF, line=True))["lines"]), (2, 1))
        for have, n in (("", 2), (sc_stats.TLM_CFG_LINE + "\n", 1)):
            with tempfile.TemporaryDirectory() as d:
                with open(os.path.join(d, "user.cfg"), "w") as fh:
                    fh.write("r_x = 1\n" + have)
                self.assertTrue(sc_stats.enable_user_cfg(d)[0])
                with open(os.path.join(d, "user.cfg")) as fh:
                    self.assertEqual(len([x for x in fh.read().split("\n") if x.strip()]), 1 + bool(have) + n)
                self.assertTrue(os.path.isfile(os.path.join(d, "user.cfg.csr-bak")))
        self.assertIn("sureAsk({t:'Change user.cfg?'", K.CONNECT_JS)

    def test_the_port(self):
        rec = {"state": "off", "reason": "port", "why": "reserved"}
        d = self.steps(rec=rec)
        self.assertTrue(d["steps"][0]["cmd"])
        self.assertEqual(self.look(rec=rec), (["bad", "now", "todo"], ["copy", "tablet", None], False))
        self.assertIn("Another program", self.steps(rec=dict(rec, why="used"))["steps"][0]["s"])

    def test_no_network_and_no_port(self):
        self.assertEqual(self.look(phone=True, url="http://127.0.0.1:7890/live?k=x"), (["done", "wait", "todo"], [None, "again", None], False))
        self.assertEqual(self.look(phone=True, url=None, why="ports"), (["done", "bad", "todo"], [None, "tablet", None], False))

    def test_no_game_on_this_pc(self):
        self.assertEqual(self.look(channels={}), (["bad", "now", "todo"], [None, "tablet", None], False))
        self.assertEqual(self.steps(channels={"PTU": OFF})["lab"], "PTU")


class Server(unittest.TestCase):
    def test_a_device_counts_while_it_asks(self):
        with mock.patch.dict(sc_stats._PHONE, srv=object(), dev={"192.168.1.5": 100.0, "192.168.1.6": 70.0}), mock.patch.object(sc_stats.time, "monotonic", lambda: 101.0):
            self.assertEqual(sc_stats.phone_devices(), 1)
        with mock.patch.dict(sc_stats._PHONE, srv=None, dev={"192.168.1.5": 100.0}), mock.patch.object(sc_stats.time, "monotonic", lambda: 101.0):
            self.assertEqual(sc_stats.phone_devices(), 0)             # access was turned off

    def test_the_page_has_it(self):
        t = sc_stats.HTML_TEMPLATE
        self.assertIn("/*__CONNECT_JS__*/", t)
        self.assertIn('id="tlmPortCmd"', t)                              # the command comes from there
        self.assertNotIn("Turn On Tablet", t)


if __name__ == "__main__":
    unittest.main()
