"""The support file (sc_support.py): nothing personal gets out, and it holds what the page showed."""
import io
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
import zipfile
from unittest import mock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import sc_squad  # noqa: E402
import sc_csr_support as W  # noqa: E402
import sc_support as S  # noqa: E402

NAMES, SECRETS, USERS = ["StarPilot77", "Bo"], ["hunter2pass", "Qm9vS2V5X3Bob25lXzEyMzQ1Ng"], ["Marlene", "MARLENE-PC"]
CODE = "7K3QF-9ZT2M"
LOG = r"""[CSR] > 18:01:02 Kestrel key v_set_scan_mode: OK
      citizens on record: StarPilot77 (12), OldFriend (3), Bo (1)
      LIVE · NeverSeenName: 12.5 h over 3 sessions
[CSR] ! profile fetch failed: https://robertsspaceindustries.com/citizens/SomeoneElse 404
[CSR] x could not save config: [Errno 13] 'C:\\Users\\Marlene\\AppData\\Local\\CSR\\csr_config.json'
      dossier written -> C:\Users\Marlene Q Public\AppData\Local\CSR\CSR.html
[CSR] > file D:/home/marlene/x.txt on MARLENE-PC
[CSR] OK tablet at http://192.168.178.23:7890/live?k=Qm9vS2V5X3Bob25lXzEyMzQ1Ng
[CSR] > peer 84.12.250.7, v6 fe80::1ff:fe23:4567:890a and 2001:db8:85a3:0:0:8a2e:370:7334
[CSR] ! uplink https://relay.privat-server.example#AbCdEfGhIjKlMnOpQrSt12 failed
[CSR] ! invite 7K3QF-9ZT2M relay.privat-server.example#AbCdEfGhIjKlMnOpQrSt12
[CSR] ! passphrase=hunter2pass refused, passphrase: "otherPass99"
[CSR] > mail to marlene@example.org, player id 200146297631
[CSR] > token 9f86d081884c7d659a2feaa0c55ad015a3bf4f1b2b0b822cd15d6c15b0f00a08
[CSR] > starpilot77_backup.zip read by Bo"""
GONE = ["starpilot77", "oldfriend", "neverseenname", "someoneelse", "marlene", "public", "192.168", "84.12", "fe80", "2001:db8", "8a2e", "privat-server",
        "abcdefghijkl", "7k3qf", "9zt2m", "hunter2", "otherpass", "qm9vs2v5", "example.org", "200146297631", "9f86d081", "by bo"]


class Cleaning(unittest.TestCase):
    def test_nothing_personal_survives(self):
        out = S.clean(LOG, NAMES, SECRETS, USERS)
        self.assertEqual([g for g in GONE if g in out.lower()], [])
        self.assertEqual(len(out.splitlines()), len(LOG.splitlines()))

    def test_without_knowing_anything(self):
        # a first scan that failed: CSR knows no account and no key yet
        out = S.clean(LOG).lower()
        for g in ("oldfriend", "neverseenname", "someoneelse", "users\\marlene", "public", "192.168", "84.12", "fe80", "2001:db8", "privat-server", "abcdefgh",
                  "7k3qf", "hunter2", "otherpass", "qm9vs2v5", "example.org", "200146297631", "9f86d081"):
            self.assertNotIn(g, out)

    def test_real_codes_and_links(self):
        for _ in range(200):
            c = sc_squad.new_code()
            if any(x.isdigit() for x in c):
                self.assertNotIn(c, S.clean("joined " + c + " now"))

    def test_what_helps_stays(self):
        for t in ("[CSR] > 18:01:02 Kestrel key v_set_scan_mode: OK", "game 5.0.205.51942, change 13486822", "http://127.0.0.1:7878/", "2.0.0-beta.45",
                  "ship asad_rifle_energy_01_tint02 not found", "https://github.com/archelium/csr/releases", "18:57:58 state: connected", "Windows 11, build 26300",
                  "TypeError: Cannot read properties of undefined (reading 'x') (sc_slate_main.js:606)"):
            self.assertEqual(S.clean(t, NAMES, SECRETS, USERS), t)


class File(unittest.TestCase):
    def setUp(self):
        S._ERRORS.clear()
        S._KEYS.clear()
        self.d = tempfile.TemporaryDirectory()
        self.addCleanup(self.d.cleanup)
        with open(os.path.join(self.d.name, "csr.log"), "w", encoding="utf-8") as fh:
            fh.write(LOG)
        self.info = {"version": "2.0.0-beta.45", "folder": self.d.name, "channels": {}, "names": NAMES, "secrets": SECRETS, "users": USERS, "error": "scan of C:\\Users\\Marlene failed",
                     "config": {"tlm": {"record": True, "phone_key": SECRETS[1], "relay": "https://relay.example#AbCdEfGhIjKlMnOpQrSt12", "brand_new": "surprise"},
                                "updates": {"mode": "ask"}, "live_path": "D:\\Games", "brand_new": "surprise"},
                     "telemetry": {"state": "off", "reason": "refused", "brand_new": "surprise"}, "options": {"LIVE": {"game": True, "actions": False, "brand_new": "surprise"}}}

    def texts(self, page=None):
        return {p["id"]: p["x"] for p in S.preview(self.info, page)["parts"]}

    def test_only_listed_settings_and_state(self):
        t = self.texts()
        self.assertIn("Record telemetry: On", t["settings"])
        self.assertIn("LIVE: Game Telemetry On, Actions Off", t["telemetry"])
        everything = "\n".join(t.values())
        for g in GONE + ["surprise", "brand_new", "phone_key", "relay", "live_path"]:
            self.assertNotIn(g, everything.lower())

    def test_keys_and_errors(self):
        S.note_key("v_set_guns_mode", "OK")
        S.note_key("v_invoke_ping", "OK")
        S.note_key("v_lights", "RATE_LIMITED")
        S.note_key("v_invoke_ping", "FAILED", "no")
        for _ in range(3):
            self.assertTrue(S.note_error({"page": "kestrel", "m": "TypeError: x\n of StarPilot77", "f": "http://192.168.1.9:7890/live?k=abc", "l": 12}))
        for bad in (None, [], {}, {"m": 5}, {"m": " "}):
            self.assertFalse(S.note_error(bad))
        t = self.texts()
        self.assertEqual(len(t["keys"].splitlines()), 2)
        self.assertIn("v_set_guns_mode: OK", t["keys"])
        self.assertIn("Kestrel: TypeError: x of [Player]", t["errors"])
        self.assertIn("3 times", t["errors"])
        self.assertNotIn("192.168", t["errors"])
        for i in range(200):
            S.note_error({"m": "e%d" % i})
            S.note_key("v_lights", "OK")
        self.assertEqual((len(S._ERRORS), len(S._KEYS)), (S.MOST, S.MOST))

    def test_saves_what_was_shown(self):
        p = S.preview(self.info)
        with open(os.path.join(self.d.name, "csr.log"), "a", encoding="utf-8") as fh:
            fh.write("\nlater line")
        z = zipfile.ZipFile(io.BytesIO(S.save({"id": p["id"], "parts": ["pc", "log", "nonsense"], "note": " GUNS did nothing "})))
        self.assertEqual(z.namelist(), ["what-happened.txt", "csr-and-pc.txt", "csr-log.txt"])
        self.assertEqual(z.read("what-happened.txt").decode(), "GUNS did nothing\n")
        self.assertEqual(z.read("csr-log.txt").decode().strip(), next(x["x"] for x in p["parts"] if x["id"] == "log"))
        self.assertIsNone(S.save({"id": p["id"] - 1, "parts": ["pc"]}))
        for bad in (None, [], {}):
            self.assertIsNone(S.save(bad))

    def test_name_and_browser(self):
        self.assertRegex(S.file_name("2.0.0-beta.45"), r"^csr-support-2\.0\.0-beta\.45-\d{4}-\d\d-\d\d\.zip$")
        ua = "Mozilla/5.0 (Windows NT 10.0) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/143.0.0.0 Safari/537.36"
        self.assertIn("Browser: Chrome 143", self.texts({"ua": ua, "sw": 2560, "sh": 1440, "dpr": 1.25})["pc"])
        self.assertIn("Browser: Edge 143", self.texts({"ua": ua + " Edg/143.0.0.0"})["pc"])
        self.assertIn("Screen: 0 x 0", self.texts({"sw": "<b>", "ua": 5})["pc"])

    def test_port_is_never_taken_from_a_running_game(self):
        def look():
            self.fail("looked while the game runs")
        self.assertEqual(S.port_state(False, True, "", look), "Not checked, the game is running")
        self.assertEqual(S.port_state(False, None, "", look), "Not checked, the game is running")
        self.assertEqual(S.port_state(False, True, "reserved", look), "Reserved by Windows")
        self.assertEqual(S.port_state(True, True, "", look), "In use, CSR is connected")
        self.assertEqual(S.port_state(False, False, "", lambda: "free"), "Free")

    def test_long_log_keeps_its_end(self):
        with open(os.path.join(self.d.name, "csr.log"), "w", encoding="utf-8") as fh:
            fh.write("first\n" + "x y\n" * 200_000 + "last")
        t = self.texts()["log"]
        self.assertTrue(t.startswith("...") and t.endswith("last"))
        self.assertLess(len(t), S.LOG_MAX + 10)


class Pages(unittest.TestCase):
    def test_window_is_on_every_page_that_offers_it(self):
        import sc_stats
        for page in (sc_stats.render_html({}), sc_stats.BOOT_HTML(), sc_stats.ONBOARD_HTML(), sc_stats.FIRST_HTML()):
            self.assertEqual(page.count('<div id="sup"'), 1)
            self.assertIn("CSRSupport.open()", page)
            self.assertNotIn("__CSR_CONTACT__", page)
        self.assertIn("page:P", sc_stats.LIVE_HTML())
        self.assertIn("P='kestrel'", sc_stats.LIVE_HTML())
        self.assertNotIn('<div id="sup"', sc_stats.LIVE_HTML())        # Kestrel only reports its errors

    def test_scripts_are_valid(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node not installed")
        for js in (W.ERRORS_JS, re.search(r"<script>(.*)</script>", W.WINDOW_HTML, re.S).group(1)):
            r = subprocess.run([node, "--check", "-"], input=js, capture_output=True, text=True, encoding="utf-8", timeout=30)
            self.assertEqual(r.returncode, 0, r.stderr)

    def test_errors_are_told_once(self):
        node = shutil.which("node")
        if not node:
            self.skipTest("node not installed")
        js = """const L={},got=[];globalThis.window=globalThis;globalThis.addEventListener=(n,f)=>L[n]=f;globalThis.fetch=(u,o)=>{got.push([u,JSON.parse(o.body)]);return Promise.resolve()};
var api=u=>u+'?k=1';""" + W.ERRORS_JS + """
for(let i=0;i<5;i++)L.error({message:'boom',filename:'http://h/live/main.js?k=secret',lineno:7});(window.SLATE_ERRORS=window.SLATE_ERRORS||[]).push('main x\\n at y');
L.unhandledrejection({reason:new TypeError('late')});for(let i=0;i<60;i++)L.error({message:'e'+i});
process.stdout.write(JSON.stringify([got.length,got.slice(0,3),window.SLATE_ERRORS]))"""
        r = subprocess.run([node, "-e", js], capture_output=True, text=True, encoding="utf-8", timeout=30)
        n, first, kept = json.loads(r.stdout or self.fail(r.stderr))
        self.assertEqual(n, 20)
        self.assertEqual(first[0], ["/api/support/error?k=1", {"page": "__PAGE__", "m": "boom", "f": "main.js", "l": 7}])
        self.assertEqual((first[1][1]["m"], first[2][1]["m"]), ("main x", "TypeError: late"))
        self.assertEqual(len(kept), 1)

    def test_party_and_squad_are_taken_out(self):
        import sc_stats
        log = {"me": "StarPilot77", "party": {"members": ["WingMate_9"], "leader": "BossLady"}, "asks": [{"who": "Inviter-X"}, {"who": None}],
               "kills": [{"killer": "PirateJoe"}, {}]}
        names, codes = sc_stats.support_people(log, {"code": CODE, "members": [{"name": "SquadGuy"}, {"name": None}]})
        S._ERRORS.clear()
        S.note_error({"page": "kestrel", "m": "TypeError: SquadGuy, WingMate_9, BossLady, Inviter-X, PirateJoe, StarPilot77 in 7k3qf9zt2m", "f": "main.js", "l": 1})
        with tempfile.TemporaryDirectory() as d:
            x = "\n".join(p["x"] for p in S.report({"version": "1", "folder": d, "names": names, "secrets": codes})).lower()
        for g in ("squadguy", "wingmate", "bosslady", "inviter", "piratejoe", "starpilot", "7k3qf"):
            self.assertNotIn(g, x)
        self.assertIn("typeerror", x)
        self.assertEqual(sc_stats.support_people(None, None), ([], []))

    def test_a_closed_page_is_no_error_in_the_log(self):
        import sc_stats
        for e, told in ((ConnectionResetError(), 0), (BrokenPipeError(), 0), (ValueError(), 1)):
            with mock.patch.object(sc_stats.http.server.ThreadingHTTPServer, "handle_error") as up:
                try:
                    raise e
                except Exception:
                    sc_stats._Server.handle_error(object.__new__(sc_stats._Server), None, None)
            self.assertEqual(up.call_count, told, e)

    def test_keys_are_noted_with_the_answer(self):
        import sc_stats
        S._KEYS.clear()
        with mock.patch.object(sc_stats, "_ACTION_LAST", {}), mock.patch.object(sc_stats, "tlm_channel_now", lambda: None):
            self.assertEqual(sc_stats.slate_action({"action": "v_lights"})["status"], "NO_GAME")
            for bad in (None, {}, {"action": "rm"}):
                sc_stats.slate_action(bad)
        self.assertEqual([k[1:3] for k in S._KEYS], [("v_lights", "NO_GAME")])


if __name__ == "__main__":
    unittest.main()
