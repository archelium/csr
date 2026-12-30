"""The update dialog in the dashboard page, and the exe's two hidden switches."""
import json
import os
import shutil
import re
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
import sc_csr_about
import sc_csr_sounds  # noqa: E402
import sc_stats  # noqa: E402
import sc_update  # noqa: E402
import sc_update_ui as UI  # noqa: E402


class PageTests(unittest.TestCase):
    def test_every_state_has_a_text(self):
        """Each phase and error the updater can report is known to the page."""
        with open(sc_update.__file__, encoding="utf-8") as fh:
            src = fh.read()
        errors = set(re.findall(r'UpdateError\(\s*"(\w+)"', src)) | {"nostart", "declined", "blocked", "files"}
        for e in errors - {"game"}:
            self.assertRegex(UI.UPDATE_JS, r"\b%s:\['" % e)
        for p in sc_update.RUNNING + ("queued", "ready", "failed"):
            self.assertIn("'%s'" % p, UI.UPDATE_JS)

    def test_notes_are_escaped(self):
        self.assertIn("esc(t)", re.search(r"const text=.*", UI.UPDATE_JS)[0])
        self.assertNotIn("innerHTML=n.", UI.UPDATE_JS)

    def test_template_has_both_places(self):
        self.assertEqual(sc_stats.HTML_TEMPLATE.count("/*__UPDATE_CSS__*/"), 1)
        self.assertEqual(sc_stats.HTML_TEMPLATE.count("/*__UPDATE_JS__*/"), 1)

    def test_a_foreign_page_can_not_start_an_update(self):
        h = {"Host": "127.0.0.1:7878", "Origin": "https://evil.example"}
        self.assertFalse(sc_stats.local_request_ok("POST", h, 7878))


STUB = r"""
const E={}, mk=k=>E[k]=E[k]||{k,textContent:'',innerHTML:'',className:'',value:'',hidden:false,disabled:false,style:{},dataset:{},firstChild:{},scrollTop:0,classList:{toggle(){},contains:()=>false},setAttribute(a,v){ this['@'+a]=v; },querySelector:q=>mk(k+' '+q),querySelectorAll:()=>[mk(k+' 0'),mk(k+' 1')],append(){},focus(){}};
const document={createElement:()=>mk('sec'),querySelector:mk}, window={}, $=mk, _SVG=x=>x, MON=['Jan','Feb','Mar','Apr','May','Jun','Jul','Aug','Sep','Oct','Nov','Dec'], SERVED=true, esc=x=>String(x), attrEsc=esc, plural=(n,w)=>n+' '+w+(n===1?'':'s');
let notifUnread=0;
const localStorage={getItem:()=>null,setItem(){}}, setOpen=()=>OPENED.push(1), OPENED=[], ALERTS=[], NOTIF=[], renderBell=()=>{}, notifAdd=e=>{ ALERTS.push(e.id); NOTIF.unshift(e); notifUnread++; }, setStatus=()=>{}, setInterval=()=>1, clearInterval=()=>{}, fetch=()=>new Promise(()=>{}), CSS={escape:x=>x};
"""
T = {"version": "2.0.0-beta.48", "date": "2026-12-31", "size": 13400000, "beta": True, "count": 2, "can": True, "admin": False, "url": "x"}
BASE = {"current": "2.0.0-beta.47", "mode": "ask", "betas": True, "off": False, "checked": 1798600000, "check_error": False, "target": None, "phase": "idle",
        "error": None, "got": 0, "speed": 0, "waiting": None, "game": False, "result": None}


@unittest.skipUnless(shutil.which("node"), "needs node")
class StateTests(unittest.TestCase):
    """what the menu's line, the status and the main button say in every state"""
    def show(self, **u):
        code = STUB + UI.UPDATE_JS + "\nwindow.renderUpdates(" + json.dumps(dict(BASE, **u)) + ");" + \
            "const t=k=>E[k]||{}; process.stdout.write(JSON.stringify([t('#verLine').innerHTML.replace(/<span class=\"sm\">.*?<\\/span>|<[^>]*>/g,' ').trim().replace(/ +/g,' '),t('sec .up-s span').textContent,t('sec .up-go').hidden?'':t('sec .up-go').textContent,t('sec .up-v').textContent,t('sec .up-w').innerHTML,ALERTS,OPENED.length]));"
        r = subprocess.run(["node", "-"], input=code, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.returncode, 0, r.stderr[-900:])
        return json.loads(r.stdout)

    def test_nothing_waits(self):
        self.assertEqual(self.show(), ["CSR 2.0.0-beta.47", "Up to Date", "Check Now", "beta.47", "", [], 0])
        self.assertEqual(self.show(off=True, mode="off")[:2], ["CSR 2.0.0-beta.47", "Checks Are Off"])
        self.assertEqual(self.show(check_error=True)[1], "GitHub Did Not Answer")
        self.assertEqual(self.show(checked=None)[1], "Not Checked Yet")
        code = STUB + UI.UPDATE_JS + "\nwindow.renderUpdates(" + json.dumps(dict(BASE, checked=None)) + "); process.stdout.write(JSON.stringify([E['sec .up-s span'].textContent,E['sec .up-m'].innerHTML]));"
        r = subprocess.run(["node", "-"], input=code, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(r.stdout.count("Not Checked Yet"), 1, r.stdout + r.stderr[-600:])
        self.assertEqual(self.show(current="2.0.0")[::3][:2], ["CSR 2.0.0", "2.0.0"])

    def test_one_waits(self):
        self.assertEqual(self.show(target=T), ["Update to beta.48", "Update Available", "Update", "beta.48", "", ["update-2.0.0-beta.48"], 0])
        self.assertEqual(self.show(target=T, game=True)[2], "Update After Playing")
        self.assertEqual(self.show(target=dict(T, can=False))[2], "Download From GitHub")

    OK52 = {"ok": True, "from": "2.0.0-beta.45", "to": "2.0.0-beta.47"}

    def test_a_result_does_not_hide_the_next_update(self):
        """2026-12-30: "Updated" stood there with Check Now while the next version was found already"""
        a = self.show(target=T, result=self.OK52)
        self.assertEqual(a[:4] + a[5:], ["Update to beta.48", "Update Available", "Update", "beta.48", ["update-2.0.0-beta.48"], 1])
        bad = {"ok": False, "from": "2.0.0-beta.47", "to": "2.0.0-beta.47.1", "error": "nostart"}
        a = self.show(target=T, result=bad)                 # that one failed, this one is another
        self.assertEqual(a[:4] + a[5:], ["Update to beta.48", "Update Available", "Update", "beta.48", ["update-2.0.0-beta.48"], 1])
        a = self.show(target=T, result=dict(bad, to=T["version"]))
        self.assertEqual((a[1], a[5]), ("Update Failed", []))

    def test_check_now_says_what_it_found(self):
        """answer: what CSR says after the click"""
        def click(now, **after):
            u = dict(BASE, **now)
            code = STUB.replace("fetch=()=>new Promise(()=>{})", "fetch=()=>({then:f=>{ const v=f({json:()=>ANSWER}); return {then:g=>{ const w=g(v); return {then:h=>{ h(w); return {catch(){}}; },catch(){}}; }}; }})") + \
                "const ANSWER=" + json.dumps({"ok": True, "updates": dict(u, **after)}) + ";" + UI.UPDATE_JS + "\nwindow.renderUpdates(" + json.dumps(u) + ");" + \
                "(E['sec .up-c'].hidden?E['sec .up-go']:E['sec .up-c button']).onclick();" + \
                "process.stdout.write(JSON.stringify([E['sec .up-s span'].textContent,E['sec .up-m'].innerHTML,(E['sec .up-c span']||{}).textContent,E['sec .up-go'].textContent]));"
            r = subprocess.run(["node", "-"], input=code, capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(r.returncode, 0, r.stderr[-900:])
            return json.loads(r.stdout)
        for now in ({}, {"result": self.OK52}):
            self.assertRegex(click(now)[1], r"No Newer Version Found, \d\d:\d\d$")
            a = click(now, target=T)
            self.assertEqual((a[0], a[3]), ("Update Available", "Update"))
            self.assertNotIn("No Newer", a[1] + a[2])
        self.assertRegex(click({"target": T})[2], r"^No Newer Version Found, ")
        self.assertNotIn("No Newer", click({"target": T}, target=dict(T, version="2.0.0-beta.49"))[2])
        off = {"off": True, "mode": "off"}
        self.assertEqual(click(off, target=T)[::3], ["Update Available", "Update"])         # off: CSR doesn't look by itself, the player may
        self.assertRegex(click(off)[1], "No Newer Version Found")

    def test_check_again(self):
        """beside the last check while an update is known and nothing runs. The big button stays Update"""
        def again(js="", **u):
            code = STUB + UI.UPDATE_JS + "\nwindow.renderUpdates(" + json.dumps(dict(BASE, **u)) + ");" + js + \
                "process.stdout.write(JSON.stringify([!E['sec .up-c'].hidden,(E['sec .up-c span']||{}).textContent,E['sec .up-go'].textContent,!!E['sec .up-go'].disabled]));"
            r = subprocess.run(["node", "-"], input=code, capture_output=True, text=True, encoding="utf-8")
            self.assertEqual(r.returncode, 0, r.stderr[-900:])
            return json.loads(r.stdout)
        a = again(target=T)
        self.assertTrue(a[0] and a[1].startswith("Last Check "), a)
        self.assertEqual(a[2:], ["Update", False])
        self.assertEqual(again("E['sec .up-c button'].onclick();", target=T)[1:], ["Checking", "Update", False])
        self.assertEqual(again("E['sec .up-go'].onclick();", target=T)[2:], ["Update", True])        # one click is enough
        for u in (dict(target=T, game=True), dict(target=dict(T, can=False)), dict(target=T, phase="failed", error="offline")):
            self.assertTrue(again(**u)[0], u)
        for u in ({}, *(dict(target=T, phase=p) for p in ("download", "verify", "prompt", "install", "restart", "queued", "ready"))):
            self.assertFalse(again(**u)[0], u)

    def test_the_alert_is_read_with_the_page(self):
        code = STUB + UI.UPDATE_JS + "\nwindow.renderUpdates(" + json.dumps(dict(BASE, target=T)) + "); notifAdd({id:'crash',kind:'crash'}); const a=notifUnread; window.updShow(); process.stdout.write(JSON.stringify([a,notifUnread,NOTIF.map(e=>e.kind)]));"
        r = subprocess.run(["node", "-"], input=code, capture_output=True, text=True, encoding="utf-8")
        self.assertEqual(json.loads(r.stdout or "0"), [2, 1, ["crash", "update"]], r.stderr[-600:])     # the crash stays new

    def test_it_runs(self):
        for phase, line, st, button in (("download", "Downloading 62 %", "Downloading", "Cancel"), ("verify", "Updating", "Checking the Download", "Cancel"),
                                        ("prompt", "Windows Prompt", "Waiting for Your Answer", "Cancel"), ("install", "Updating", "Installing", ""),
                                        ("restart", "Restarting", "Restarting", ""), ("queued", "After You Play", "Waiting for the Game to Close", "Cancel"),
                                        ("ready", "Ready to Install", "Ready to Install", "Restart Now")):
            a = self.show(target=T, phase=phase, got=8300000, speed=4100000)
            self.assertEqual(a[:3] + a[5:], [line, st, button, [], 0], phase)

    def test_it_failed(self):
        errors = re.findall(r"^  (\w+):\['(?:done|fail)", UI.UPDATE_JS, re.M)
        self.assertEqual(len(errors), 8)
        for e in errors:
            a = self.show(target=T, phase="failed", error=e)
            self.assertEqual(a[:4], ["Update Failed", "Update Failed", "Try Again", "beta.47"], e)
            self.assertNotRegex(a[4], r"\bbeta(?!\.)|undefined")
        a = self.show(target=T, result={"ok": False, "from": "2.0.0-beta.47", "to": "2.0.0-beta.48", "error": "nostart"})
        self.assertIn("beta.48 did not start", a[4])
        self.assertEqual(a[6], 1)                           # opens once by itself

    def test_it_is_done(self):
        a = self.show(result={"ok": True, "from": "2.0.0-beta.45", "to": "2.0.0-beta.47"})
        self.assertEqual(a[:4] + a[6:], ["CSR 2.0.0-beta.47", "Updated", "Check Now", "beta.47", 1])


class HiddenButton(unittest.TestCase):
    def test_a_hidden_button_is_gone(self):
        """Cancel stood there while CSR.exe was being replaced: .s-btn sets its own display"""
        import sc_csr_steel
        self.assertIn(".s-btn[hidden]{display:none!important}", sc_csr_steel.STEEL_CSS)
        self.assertIn("g.hidden=!v.b", UI.UPDATE_JS)


class NewVersionTests(unittest.TestCase):
    def test_a_version_that_arrives_stands_on_top(self):
        """the window was open and scrolled: the list goes back to its top, to the notes of the new one"""
        self.assertRegex(UI.UPDATE_JS, r"const came=log\.some\(n=>n\.state==='new'&&!had\.has\(n\.version\)\);.*if\(came\) q\('\.up-n'\)\.scrollTop=0;")
        rel = [{"tag": "v2.0.0-beta.%d" % n, "prerelease": True, "body": "### Fixed\n- x\n"} for n in (47, 46, 48)]
        got = [(v["version"], v["state"], v["open"]) for v in sc_update.history(rel, "2.0.0-beta.47", "2.0.0-beta.48")]
        self.assertEqual(got, [("2.0.0-beta.48", "new", True), ("2.0.0-beta.47", "installed", False), ("2.0.0-beta.46", "", False)])


class SettingsTests(unittest.TestCase):
    """The Settings window: every section has its tab, every control is still there."""
    PAGE = sc_stats.HTML_TEMPLATE.replace("<!--__SOUNDS__-->", sc_csr_sounds.SOUNDS_HTML).replace("<!--__ABOUT__-->", sc_csr_about.html("2.0.0"))
    WINDOW = PAGE[PAGE.index('<div class="modal-back" id="dataModal">'):PAGE.index('<div class="kpop" id="kModal"')]

    def section(self, name):
        return re.search(r'<section class="set-p" id="set-%s".*?</section>' % name, self.WINDOW, re.S)[0]

    def test_a_section_for_every_tab(self):
        tabs = re.findall(r'data-set="(\w+)"', self.WINDOW)
        self.assertEqual(tabs, ["updates", "transfer", "online", "downloads", "telemetry", "kestrel", "sounds", "about"])
        self.assertEqual(re.findall(r'<section class="set-p" id="set-(\w+)"', self.WINDOW), tabs)

    def test_controls_are_in_their_section(self):
        for name, ids in {"transfer": "dmExport dmExportTlm dmLogsBtn dmHint dmPasteToggle dmPastePath dmPasteGo dmImportBtn dmFile dmMsg",
                          "online": "olWhen olBtn olPrices olAgain",
                          "downloads": "dlUsed dlFree dlBar dlRows dlMsg mdlOn mdl3d dlLimit dlDays dlPause dlAll",
                          "telemetry": "tlmChannels tlmRec tlmRecord tlmDetail tlmKeep tlmMax tlmGroups tlmDisk tlmDeleteAll tlmUnmatched tlmErr",
                          "kestrel": "tlmPhone tlmPhoneBox tlmQr tlmUrl tlmNewLink tlmReadName tlmReadClip tlmPowerKeys kesErr"}.items():
            part = self.section(name)
            for i in ids.split():
                self.assertIn('id="%s"' % i, part)
                self.assertEqual(self.PAGE.count('id="%s"' % i), 1, i)
        self.assertIn("querySelector('#set-updates').append", UI.UPDATE_JS)

    def test_links_name_a_section_that_exists(self):
        links = re.findall(r"setOpen\('(\w+)'\)", self.PAGE)
        self.assertIn("telemetry", links)
        self.assertIn("kestrel", links)
        for name in links:
            self.assertIn('id="set-%s"' % name, self.WINDOW)

    def test_the_old_name_is_gone(self):
        self.assertNotRegex(self.PAGE + UI.UPDATE_JS, r"(?i)backup (&amp;|&|and) transfer")

    def test_no_element_switches_the_scrollbar_rule_off(self):
        css = self.PAGE + UI.UPDATE_CSS
        self.assertNotRegex(css, r"scrollbar-width:(?!none)")
        self.assertNotIn("scrollbar-color", css)


class LogTests(unittest.TestCase):
    def test_the_old_csr_lets_go_of_the_log(self):
        with tempfile.TemporaryDirectory() as d:
            path = os.path.join(d, "csr.log")
            out, err = sys.stdout, sys.stderr
            sys.stdout = sys.stderr = open(path, "w", encoding="utf-8")
            try:
                with mock.patch.dict(sc_stats._LOG, path=path), mock.patch.object(sc_stats, "app_dir", lambda: d):
                    print("before")
                    sc_stats.leave_log()
                    os.replace(path, path + ".1")          # what the new one does first
                    print("after")
                    sys.stdout.close()
            finally:
                sys.stdout, sys.stderr = out, err
            with open(path + ".1", encoding="utf-8") as fh:
                self.assertEqual(fh.read(), "before\n")
            with open(os.path.join(d, "update.log"), encoding="utf-8") as fh:
                self.assertEqual(fh.read(), "after\n")


class SwitchTests(unittest.TestCase):
    def test_self_test_writes_the_version_and_no_data(self):
        with tempfile.TemporaryDirectory() as d:
            out = os.path.join(d, "o.json")
            r = subprocess.run([sys.executable, os.path.join(ROOT, "sc_stats.py"), "--self-test", out], cwd=d, timeout=60)
            self.assertEqual(r.returncode, 0)
            with open(out, encoding="utf-8") as fh:
                self.assertEqual(json.load(fh), {"version": sc_stats.CSR_VERSION})
            self.assertEqual(os.listdir(d), ["o.json"])

    def test_apply_update_only_in_the_exe(self):
        r = subprocess.run([sys.executable, os.path.join(ROOT, "sc_stats.py"), "--apply-update", "a", "b", "c"], timeout=60)
        self.assertEqual(r.returncode, 2)


if __name__ == "__main__":
    unittest.main()
